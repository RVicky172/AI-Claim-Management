"""Users and their access (044): the rules, the record, and what happens if a step fails."""

import logging
from collections.abc import AsyncIterator, Collection
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncEngine

from claims_api import users
from claims_api.auth import Caller, Role
from claims_api.errors import Problem
from claims_api.firebase import Directory, DirectoryUnavailable, EmailInUse, Person
from claims_api.rules import ClaimType
from claims_api.users import Access, AccessChange, UserCreate, UserCreated, UserDetails

from .test_reviews import fits

ADMIN = Caller("admin-001", Role.ADMIN, frozenset())
START = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)
CLAIMANT = Access(role=Role.CLAIMANT, claim_types=[])
DENTAL = Access(role=Role.ADJUDICATOR, claim_types=[ClaimType.DENTAL])
BOTH = Access(role=Role.ADJUDICATOR, claim_types=[ClaimType.MEDICAL, ClaimType.DENTAL])
NO_GROUP = Access(role=Role.ADJUDICATOR, claim_types=[])
AN_ADMIN = Access(role=Role.ADMIN, claim_types=[])


class World:
    """Firebase and the tables of the record, in memory. `log` has every step in order; `broken` fails by name."""

    def __init__(self, access: Access = CLAIMANT) -> None:
        self.people = {
            "admin-001": Person("admin-001", "admin@example.com", Role.ADMIN, frozenset(), None, {}),
            "person-1": Person(
                "person-1", "alex.sample@example.com", access.role, frozenset(access.claim_types), START, {"theme": "x"}
            ),
        }
        self.records: list[dict[str, Any]] = []
        self.ended: dict[str, datetime] = {}
        self.log: list[str] = []
        self.broken: dict[str, Exception] = {}
        self.applies_but_fails = False
        self.locked = False
        self.time = START

    def clock(self) -> datetime:
        self.time += timedelta(seconds=1)
        return self.time

    def _step(self, name: str) -> None:
        self.log.append(name)
        if name in self.broken:
            raise self.broken[name]

    # Firebase

    async def find(self, user_id: str) -> Person | None:
        self._step("find")
        return self.people.get(user_id)

    async def email_known(self, email: str) -> bool:
        return any(p.email == email for p in self.people.values())

    async def emails(self, user_ids: Collection[str]) -> dict[str, str]:
        return {i: self.people[i].email or "" for i in user_ids if i in self.people}

    async def create(self, user_id: str, email: str, password: str) -> None:
        assert self.locked
        self._step("create")
        self.people[user_id] = Person(user_id, email, Role.CLAIMANT, frozenset(), None, {})

    async def set_access(self, person_id: str, role: Role, types: Collection[ClaimType], other: dict[str, Any]) -> None:
        assert self.locked
        before = self.people[person_id]
        after = Person(person_id, before.email, role, frozenset(types), before.last_sign_in_at, other)
        if self.applies_but_fails:
            self.people[person_id] = after
        self._step("set_access")
        self.people[person_id] = after

    async def end_sessions(self, user_id: str) -> None:
        self._step("end_sessions")

    # The database

    @asynccontextmanager
    async def connect(self) -> AsyncIterator["World"]:
        yield self

    async def commit(self) -> None:
        self.log.append("commit")

    async def rollback(self) -> None: ...

    async def invalidate(self) -> None: ...

    async def execute(self, statement: Any) -> Any:
        dialect: Any = postgresql.dialect
        compiled = statement.compile(dialect=dialect())
        sql, params = str(compiled), dict(compiled.params)
        if "pg_advisory_lock" in sql or "pg_advisory_unlock" in sql:
            self.locked = "pg_advisory_lock" in sql
        elif sql.startswith("INSERT INTO access_changes"):
            self.records.append({"id": len(self.records) + 1, **params})
            self.log.append("record STARTED")
            return SimpleNamespace(one=lambda: SimpleNamespace(id=len(self.records)))
        elif sql.startswith("UPDATE access_changes"):
            next(r for r in self.records if r["id"] == params["id_1"]).update(status=params["status"])
            self.log.append(f"record {params['status']}")
        elif sql.startswith("INSERT INTO access_ended"):
            self.ended[params["user_id"]] = params["ended_at"]
            self.log.append("ended")
        elif sql.startswith("SELECT access_changes.status"):
            mine = [r["status"] for r in self.records if r["user_id"] == params["user_id_1"]]
            return SimpleNamespace(scalar_one_or_none=lambda: mine[-1] if mine else None)
        else:
            assert "ORDER BY access_changes.id DESC" in sql
            rows = [SimpleNamespace(**r) for r in reversed(self.records) if r["user_id"] == params["user_id_1"]]
            return SimpleNamespace(all=lambda: rows)
        return None

    # What the tests do

    async def change(self, new: Access, expected: Access | None = None, user_id: str = "person-1") -> UserDetails:
        person = self.people.get(user_id)
        seen = expected or (Access.of(person) if person else CLAIMANT)
        wanted = AccessChange(role=new.role, claim_types=new.claim_types, expected=seen)
        engine, directory = cast(AsyncEngine, self), cast(Directory, self)
        return await users.change_access(engine, directory, ADMIN, user_id, wanted, self.clock)

    async def add(self, email: str = "new@example.com", access: Access = DENTAL) -> UserCreated:
        wanted = UserCreate(email=email, role=access.role, claim_types=access.claim_types)
        return await users.create_user(cast(AsyncEngine, self), cast(Directory, self), ADMIN, wanted, self.clock)

    def statuses(self) -> list[str]:
        return [record["status"] for record in self.records]


# Changing access


@pytest.mark.parametrize("new", [DENTAL, NO_GROUP, AN_ADMIN])
async def test_somebody_else_gets_a_new_access(new: Access) -> None:
    world = World()
    after = await world.change(new)
    assert (after.role, after.claim_types, after.own) == (new.role, new.claim_types, False)
    assert world.people["person-1"].other_claims == {"theme": "x"}  # nothing else in the token gets lost
    fits("UserDetails", after.model_dump(mode="json"))


async def test_the_record_says_who_whom_old_new_and_when() -> None:
    world = World(DENTAL)
    after = await world.change(BOTH)
    (record,) = after.changes
    assert (record.changed_by, record.old, record.new, record.status) == ("admin@example.com", DENTAL, BOTH, "DONE")
    assert record.at == START + timedelta(seconds=1)
    assert world.records[0]["user_id"] == "person-1"
    await world.change(CLAIMANT)
    details = await users.read_user(cast(AsyncEngine, world), cast(Directory, world), ADMIN, "person-1")
    assert [r.new for r in details.changes] == [CLAIMANT, BOTH]  # newest first


async def test_nobody_changes_their_own_access() -> None:
    world = World()
    with pytest.raises(Problem) as caught:
        await world.change(CLAIMANT, user_id="admin-001")
    assert (caught.value.status, caught.value.code, world.log) == (403, "OWN_ACCESS", [])
    details = await users.read_user(cast(AsyncEngine, world), cast(Directory, world), ADMIN, "admin-001")
    assert details.own


async def test_an_admin_who_lost_the_role_meanwhile_changes_nothing() -> None:
    """Two admins who take the role from each other: the second one is no longer admin. One always remains."""
    world = World(AN_ADMIN)
    world.people["admin-001"] = Person("admin-001", "admin@example.com", Role.CLAIMANT, frozenset(), None, {})
    for attempt in (world.change(CLAIMANT), world.add()):
        with pytest.raises(Problem) as caught:
            await attempt
        assert caught.value.status == 403
    assert (world.people["person-1"].role, world.records) == (Role.ADMIN, [])


async def test_a_change_based_on_old_values_is_refused() -> None:
    world = World(DENTAL)
    with pytest.raises(Problem) as caught:
        await world.change(AN_ADMIN, expected=CLAIMANT)
    assert (caught.value.status, caught.value.code, world.records) == (409, "ACCESS_CHANGED", [])


async def test_the_same_access_again_stores_nothing() -> None:
    world = World(DENTAL)
    assert (await world.change(DENTAL)).changes == []
    assert "set_access" not in world.log


async def test_an_unknown_person_is_not_found() -> None:
    with pytest.raises(Problem) as caught:
        await World().change(DENTAL, user_id="nobody")
    assert caught.value.status == 404


# Ending sessions


@pytest.mark.parametrize(
    ("old", "new", "ends"),
    [
        (CLAIMANT, DENTAL, False),
        (CLAIMANT, AN_ADMIN, False),
        (NO_GROUP, DENTAL, False),
        (DENTAL, BOTH, False),
        (BOTH, DENTAL, True),
        (DENTAL, CLAIMANT, True),
        (DENTAL, AN_ADMIN, True),  # may no longer decide
        (AN_ADMIN, BOTH, True),
        (AN_ADMIN, CLAIMANT, True),
    ],
)
async def test_only_lost_access_ends_sessions(old: Access, new: Access, ends: bool) -> None:
    world = World(old)
    await world.change(new)
    assert (world.log.count("ended"), "end_sessions" in world.log) == ((2, True) if ends else (0, False))


async def test_the_order_of_a_change() -> None:
    """Old sessions end before the change, and once more after it: somebody may have signed in between."""
    world = World(DENTAL)
    await world.change(CLAIMANT)
    steps = [step for step in world.log if step != "find"]
    assert steps[1:-1] == [
        "record STARTED",
        "ended",
        "commit",
        "set_access",
        "end_sessions",
        "ended",
        "record DONE",
        "commit",
    ]
    assert world.ended["person-1"] == START + timedelta(seconds=2)
    assert not world.locked


# Failures


async def test_a_change_that_failed_is_recorded_as_failed() -> None:
    world = World()
    world.broken["set_access"] = DirectoryUnavailable("x")
    with pytest.raises(Problem) as caught:
        await world.change(DENTAL)
    assert (caught.value.status, world.statuses(), world.locked) == (503, ["FAILED"], False)


async def test_a_change_whose_answer_was_lost_is_done() -> None:
    world = World()
    world.broken["set_access"], world.applies_but_fails = DirectoryUnavailable("x"), True
    assert (await world.change(DENTAL)).role is Role.ADJUDICATOR
    assert world.statuses() == ["DONE"]


async def test_after_a_crash_saving_again_repeats_the_change_and_ends_sessions() -> None:
    world = World(DENTAL)
    world.broken["set_access"] = KeyboardInterrupt()  # type: ignore[assignment]
    with pytest.raises(KeyboardInterrupt):
        await world.change(CLAIMANT)
    assert (world.statuses(), world.locked) == (["STARTED"], False)
    del world.broken["set_access"]
    # The role may have been changed before the crash: then the page shows the new access, and saves the same again.
    world.people["person-1"] = Person("person-1", "x@example.com", Role.CLAIMANT, frozenset(), None, {})
    world.ended.clear()
    await world.change(CLAIMANT)
    assert (world.statuses(), "person-1" in world.ended) == (["STARTED", "DONE"], True)


async def test_no_answer_from_firebase_changes_nothing() -> None:
    world = World()
    world.broken["find"] = DirectoryUnavailable("x")
    with pytest.raises(Problem) as caught:
        await world.change(DENTAL)
    assert (caught.value.status, caught.value.code, world.records) == (503, "USERS_UNAVAILABLE", [])


async def test_sessions_end_for_us_even_if_firebase_cannot_end_them() -> None:
    world = World(DENTAL)
    world.broken["end_sessions"] = DirectoryUnavailable("x")
    await world.change(CLAIMANT)
    assert (world.statuses(), world.log.count("ended")) == (["DONE"], 2)


# Creating


@pytest.mark.parametrize("access", [CLAIMANT, DENTAL, BOTH, NO_GROUP, AN_ADMIN])
async def test_a_user_of_every_role(access: Access) -> None:
    world = World()
    created = await world.add(access=access)
    person = world.people[created.user.user_id]
    assert (person.email, Access.of(person), created.access_set) == ("new@example.com", access, True)
    assert (created.user.role, created.user.claim_types) == (access.role, access.claim_types)
    assert (world.records[0]["old_role"], world.statuses()) == (None, ["DONE"])
    fits("UserCreated", created.model_dump(mode="json"))
    details = await users.read_user(cast(AsyncEngine, world), cast(Directory, world), ADMIN, person.user_id)
    assert details.changes[0].old is None
    fits("UserDetails", details.model_dump(mode="json"))


async def test_the_password_is_random_and_neither_stored_nor_logged(caplog: pytest.LogCaptureFixture) -> None:
    world = World()
    with caplog.at_level(logging.DEBUG):
        first, second = await world.add("a@example.com"), await world.add("b@example.com")
    assert first.first_password != second.first_password
    assert len(first.first_password) >= 20
    everything = repr(world.records) + repr([r.__dict__ for r in caplog.records])
    assert first.first_password not in everything
    assert "example.com" not in everything


async def test_upper_and_lower_case_are_the_same_address() -> None:
    world = World()
    with pytest.raises(Problem) as caught:
        await world.add(" ALEX.Sample@example.com ")
    assert (caught.value.status, caught.value.code) == (409, "EMAIL_IN_USE")
    assert (len(world.people), world.records) == (2, [])


async def test_an_address_taken_at_the_same_moment() -> None:
    world = World()
    world.broken["create"] = EmailInUse()
    with pytest.raises(Problem) as caught:
        await world.add()
    assert (caught.value.status, world.statuses()) == (409, ["FAILED"])


async def test_without_the_role_the_person_is_a_claimant_and_the_admin_learns_the_password() -> None:
    world = World()
    world.broken["set_access"] = DirectoryUnavailable("x")
    created = await world.add()
    assert (created.access_set, created.user.role, world.statuses()) == (False, Role.CLAIMANT, ["FAILED"])
    assert created.first_password


async def test_an_account_that_could_not_be_created() -> None:
    world = World()
    world.broken["create"] = DirectoryUnavailable("x")
    with pytest.raises(Problem) as caught:
        await world.add()
    assert (caught.value.status, world.statuses(), len(world.people)) == (503, ["FAILED"], 2)


@pytest.mark.parametrize(
    "email", ["", "x", "a@b", "a b@example.com", "a@example.com\n.x", "a@@example.com", f"{'a' * 250}@example.com"]
)
def test_an_invalid_address_is_refused(email: str) -> None:
    with pytest.raises(ValidationError):
        UserCreate(email=email, role=Role.CLAIMANT, claim_types=[])


@pytest.mark.parametrize(
    "wrong",
    [
        {"role": "claimant", "claim_types": ["DENTAL"]},
        {"role": "admin", "claim_types": ["DENTAL"]},
        {"role": "root", "claim_types": []},
        {"role": "adjudicator", "claim_types": ["PET"]},
        {"role": "adjudicator"},
        {"role": "adjudicator", "claim_types": [], "more": 1},
    ],
)
def test_wrong_access_is_refused(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Access.model_validate(wrong)
    with pytest.raises(ValidationError):
        UserCreate.model_validate({**wrong, "email": "a@example.com"})


def test_groups_count_once_and_have_one_order() -> None:
    types = [ClaimType.OPTICAL, ClaimType.MEDICAL, ClaimType.OPTICAL]
    assert Access(role=Role.ADJUDICATOR, claim_types=types).claim_types == [ClaimType.MEDICAL, ClaimType.OPTICAL]
