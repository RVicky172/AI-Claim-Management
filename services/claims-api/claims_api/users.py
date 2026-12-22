"""Who may do what: list people, create them and change their access (044). See docs/shared/03-users-and-access.md 7.4.

Firebase and the database cannot share a transaction. So each change is recorded before it is made and completed after,
one change at a time. A record that stays STARTED says that nobody knows; saving again repeats the change.
"""

import logging
import re
import secrets
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, field_validator
from pydantic_core.core_schema import ValidationInfo
from sqlalchemy import Row, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from claims_api.auth import Caller, Role
from claims_api.database import access_changes, access_ended
from claims_api.errors import Problem, not_found
from claims_api.firebase import Directory, DirectoryUnavailable, EmailInUse, Person
from claims_api.rules import ClaimType

ONE_AT_A_TIME = 44_000_001  # the name of the lock in PostgreSQL
SHOWN_CHANGES = 100

log = logging.getLogger(__name__)

type Clock = Callable[[], datetime]


class Access(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    role: Role
    claim_types: list[ClaimType]

    @field_validator("claim_types")
    @classmethod
    def _only_for_adjudicators(cls, types: list[ClaimType], info: ValidationInfo) -> list[ClaimType]:
        if types and info.data.get("role") not in (Role.ADJUDICATOR, None):
            raise ValueError("Only an adjudicator has groups")
        return [t for t in ClaimType if t in types]  # each once, always in the same order

    @classmethod
    def of(cls, person: Person) -> "Access":
        return cls(role=person.role, claim_types=list(person.claim_types))


class AccessChange(Access):
    expected: Access

    def wanted(self) -> Access:
        return Access(role=self.role, claim_types=self.claim_types)


def _email(value: str) -> str:
    if not re.fullmatch(r"[\x21-\x3f\x41-\x7e]+@[a-z0-9-]+(\.[a-z0-9-]+)+", value):
        raise ValueError("Enter an email address")
    return value


class UserCreate(Access):
    email: Annotated[
        str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254), AfterValidator(_email)
    ]

    def wanted(self) -> Access:
        return Access(role=self.role, claim_types=self.claim_types)


class User(BaseModel):
    user_id: str
    email: str | None
    role: Role
    claim_types: list[ClaimType]
    last_sign_in_at: datetime | None

    @classmethod
    def fields(cls, person: Person) -> dict[str, Any]:
        access = Access.of(person)
        return {
            "user_id": person.user_id,
            "email": person.email,
            "role": access.role,
            "claim_types": access.claim_types,
            "last_sign_in_at": person.last_sign_in_at,
        }


class UserPage(BaseModel):
    items: list[User]
    next_cursor: str | None


class UserCreated(BaseModel):
    user: User
    first_password: str
    access_set: bool


class AccessRecord(BaseModel):
    changed_by: str
    old: Access | None
    new: Access
    status: Literal["DONE", "FAILED", "STARTED"]
    at: datetime


class UserDetails(User):
    own: bool
    changes: list[AccessRecord]


def takes_away(old: Access, new: Access) -> bool:
    """Whether somebody loses a right as staff. What a claimant may do is not checked for ended sessions."""
    if old.role is Role.CLAIMANT:
        return False
    return old.role != new.role or not set(old.claim_types) <= set(new.claim_types)


def unavailable() -> Problem:
    return Problem(503, "USERS_UNAVAILABLE", "Please try again in a moment")


async def list_users(directory: Directory, cursor: str | None) -> UserPage:
    try:
        people, following = await directory.page(cursor)
    except DirectoryUnavailable as error:
        raise _logged(error) from None
    return UserPage(items=[User(**User.fields(person)) for person in people], next_cursor=following)


async def read_user(engine: AsyncEngine, directory: Directory, caller: Caller, user_id: str) -> UserDetails:
    person = await _find(directory, user_id)
    if person is None:
        raise not_found()
    return await _details(engine, directory, caller, person)


async def _details(engine: AsyncEngine, directory: Directory, caller: Caller, person: Person) -> UserDetails:
    query = (
        select(access_changes)
        .where(access_changes.c.user_id == person.user_id)
        .order_by(access_changes.c.id.desc())
        .limit(SHOWN_CHANGES)
    )
    async with engine.connect() as connection:
        rows = (await connection.execute(query)).all()
    emails = await directory.emails({row.changed_by for row in rows})
    return UserDetails(
        **User.fields(person),
        own=person.user_id == caller.user_id,
        changes=[
            AccessRecord(
                changed_by=emails.get(row.changed_by, row.changed_by),
                old=None if row.old_role is None else Access(role=row.old_role, claim_types=row.old_claim_types),
                new=Access(role=row.new_role, claim_types=row.new_claim_types),
                status=row.status,
                at=row.created_at,
            )
            for row in rows
        ],
    )


async def change_access(
    engine: AsyncEngine, directory: Directory, caller: Caller, user_id: str, change: AccessChange, clock: Clock
) -> UserDetails:
    if user_id == caller.user_id:
        raise Problem(403, "OWN_ACCESS", "You cannot change your own access")
    new = change.wanted()
    async with _one_at_a_time(engine) as connection:
        await _still_admin(directory, caller)
        person = await _find(directory, user_id)
        if person is None:
            raise not_found()
        old = Access.of(person)
        if old != change.expected:
            raise Problem(409, "ACCESS_CHANGED", "Somebody else has changed this person's access meanwhile")
        unknown = await _last_is_unknown(connection, user_id)
        if old != new or unknown:
            await _change(connection, directory, caller, person, new, takes_away(old, new) or unknown, clock)
            person = await _find(directory, user_id) or person
    return await _details(engine, directory, caller, person)


async def _change(
    connection: AsyncConnection,
    directory: Directory,
    caller: Caller,
    person: Person,
    new: Access,
    ends_sessions: bool,
    clock: Clock,
) -> None:
    user_id = person.user_id
    started = clock()
    record = await _start(connection, caller, user_id, Access.of(person), new, started)
    if ends_sessions:
        await _end_access(connection, user_id, started)
    await connection.commit()
    if not await _set_access(directory, person, new):
        await _complete(connection, record, "FAILED", clock())
        raise unavailable()
    if ends_sessions:
        try:
            await directory.end_sessions(user_id)
        except DirectoryUnavailable as error:
            # Not needed for our own endpoints: they ask the database, below.
            log.warning("sessions_not_ended", extra={"user_id": user_id, "error_type": str(error)})
        await _end_access(connection, user_id, clock())  # also who signed in between the two steps, with the old access
    await _complete(connection, record, "DONE", clock())
    log.info("access_changed", extra={"user_id": user_id, "by": caller.user_id, "role": str(new.role)})


async def _set_access(directory: Directory, person: Person, new: Access) -> bool:
    """False if it was certainly not changed. If nobody can tell, the record stays STARTED."""
    try:
        await directory.set_access(person.user_id, new.role, new.claim_types, person.other_claims)
    except DirectoryUnavailable as error:
        _logged(error)
        now = await _find(directory, person.user_id)  # raises if there is still no answer
        return now is not None and Access.of(now) == new
    return True


async def create_user(
    engine: AsyncEngine, directory: Directory, caller: Caller, wanted: UserCreate, clock: Clock
) -> UserCreated:
    new, user_id, password = wanted.wanted(), uuid4().hex, secrets.token_urlsafe(18)
    in_use = Problem(409, "EMAIL_IN_USE", "Somebody with this email address already exists")
    async with _one_at_a_time(engine) as connection:
        await _still_admin(directory, caller)
        try:
            if await directory.email_known(wanted.email):
                raise in_use
        except DirectoryUnavailable as error:
            raise _logged(error) from None
        record = await _start(connection, caller, user_id, None, new, clock())
        await connection.commit()
        try:
            await directory.create(user_id, wanted.email, password)
        except EmailInUse:
            await _complete(connection, record, "FAILED", clock())
            raise in_use from None
        except DirectoryUnavailable as error:
            _logged(error)
            if await _find(directory, user_id) is None:
                await _complete(connection, record, "FAILED", clock())
                raise unavailable() from None
        person = Person(user_id, wanted.email, Role.CLAIMANT, frozenset(), None, {})
        try:
            access_set = await _set_access(directory, person, new)
            await _complete(connection, record, "DONE" if access_set else "FAILED", clock())
        except Problem:  # unknown. The account exists, and this is the only chance to show its password.
            access_set = False
    log.info("user_created", extra={"user_id": user_id, "by": caller.user_id, "access_set": access_set})
    if access_set:
        person = Person(user_id, wanted.email, new.role, frozenset(new.claim_types), None, {})
    return UserCreated(user=User(**User.fields(person)), first_password=password, access_set=access_set)


@asynccontextmanager
async def _one_at_a_time(engine: AsyncEngine) -> AsyncIterator[AsyncConnection]:
    """One change of access at a time, on all instances. Waits up to the 10 seconds of the connection's own limit."""
    async with engine.connect() as connection:
        await connection.execute(select(func.pg_advisory_lock(ONE_AT_A_TIME)))
        await connection.commit()
        try:
            yield connection
        finally:
            try:
                await connection.rollback()  # whatever an error left open
                await connection.execute(select(func.pg_advisory_unlock(ONE_AT_A_TIME)))
                await connection.commit()
            except Exception:
                await connection.invalidate()  # closing the connection also gives the lock back
                raise


async def _still_admin(directory: Directory, caller: Caller) -> None:
    """The token may be an hour old. As the caller stays admin and cannot change themselves, one always remains."""
    me = await _find(directory, caller.user_id)
    if me is None or me.role is not Role.ADMIN:
        raise Problem(403, "FORBIDDEN", "You do not have access to this")


async def _find(directory: Directory, user_id: str) -> Person | None:
    try:
        return await directory.find(user_id)
    except DirectoryUnavailable as error:
        raise _logged(error) from None


def _logged(error: DirectoryUnavailable) -> Problem:
    log.warning("users_unavailable", extra={"error_type": str(error)})
    return unavailable()


async def _last_is_unknown(connection: AsyncConnection, user_id: str) -> bool:
    query = (
        select(access_changes.c.status)
        .where(access_changes.c.user_id == user_id)
        .order_by(access_changes.c.id.desc())
        .limit(1)
    )
    return (await connection.execute(query)).scalar_one_or_none() == "STARTED"


async def _start(
    connection: AsyncConnection, caller: Caller, user_id: str, old: Access | None, new: Access, at: datetime
) -> Row[Any]:
    result = await connection.execute(
        insert(access_changes)
        .values(
            changed_by=caller.user_id,
            user_id=user_id,
            old_role=old and str(old.role),
            old_claim_types=old and [str(t) for t in old.claim_types],
            new_role=str(new.role),
            new_claim_types=[str(t) for t in new.claim_types],
            status="STARTED",
            created_at=at,
        )
        .returning(access_changes.c.id)
    )
    return result.one()


async def _complete(connection: AsyncConnection, record: Row[Any], status: str, at: datetime) -> None:
    await connection.execute(
        update(access_changes).where(access_changes.c.id == record.id).values(status=status, completed_at=at)
    )
    await connection.commit()


async def _end_access(connection: AsyncConnection, user_id: str, at: datetime) -> None:
    await connection.execute(
        upsert(access_ended)
        .values(user_id=user_id, ended_at=at)
        .on_conflict_do_update(index_elements=["user_id"], set_={"ended_at": at})
    )
