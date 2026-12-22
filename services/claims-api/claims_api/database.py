"""Tables and queries. After changing a table: alembic revision --autogenerate -m "what changed" """

from collections.abc import Callable, Collection
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from eventkit.events import Event
from eventkit.handling import first_time
from eventkit.tables import add_tables
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    Row,
    Select,
    SmallInteger,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    and_,
    func,
    or_,
    select,
    text,
    update,
)
from sqlalchemy import insert as plain_insert
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.sql.elements import ColumnElement

from claims_api.results import GROUP, Change, Saved
from claims_api.rules import ClaimStatus, ClaimType, object_name
from claims_api.stuck import Stuck

metadata = MetaData(
    naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "ck": "%(constraint_name)s",
    }
)
_Time = DateTime(timezone=True)


def _one_of(column: str, values: type[ClaimStatus] | type[ClaimType]) -> str:
    return f"{column} IN ({', '.join(repr(str(v)) for v in values)})"


claims = Table(
    "claims",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("claimant_id", Text, nullable=False),
    Column("claim_type", Text, nullable=False),
    Column("provider_name", Text, nullable=False),
    Column("service_date", Date, nullable=False),
    Column("amount_cents", BigInteger, nullable=False),
    Column("currency", Text, nullable=False),
    Column("description", Text),
    Column("status", Text, nullable=False),
    Column("idempotency_key", Uuid, nullable=False),
    Column("request_hash", Text, nullable=False),
    Column("created_at", _Time, nullable=False),
    Column("submitted_at", _Time),
    # The outcome as the claimant's Decision, with every reason code and the adjudication_id. Null until decided.
    Column("decision", JSONB(none_as_null=True)),
    Column("assessment", JSONB(none_as_null=True)),  # what AI pre-adjudication reported, as received; for staff only
    UniqueConstraint("claimant_id", "idempotency_key"),
    CheckConstraint(_one_of("status", ClaimStatus), name="ck_claims_status"),
    CheckConstraint(_one_of("claim_type", ClaimType), name="ck_claims_claim_type"),
    CheckConstraint("amount_cents > 0", name="ck_claims_amount"),
    CheckConstraint("(status IN ('DRAFT', 'SUBMITTED')) = (decision IS NULL)", name="ck_claims_decision"),
    CheckConstraint("assessment IS NULL OR jsonb_typeof(assessment) = 'object'", name="ck_claims_assessment"),
)
Index("ix_claims_list", claims.c.claimant_id, claims.c.created_at.desc(), claims.c.id)
# For the stuck-claim check. Small, because claims leave this status quickly.
Index("ix_claims_waiting", claims.c.submitted_at, postgresql_where=text("status = 'SUBMITTED'"))

documents = Table(
    "documents",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("claim_id", Uuid, ForeignKey("claims.id"), nullable=False, index=True),
    Column("position", SmallInteger, nullable=False),
    Column("filename", Text, nullable=False),
    Column("content_type", Text, nullable=False),
    Column("size_bytes", BigInteger, nullable=False),
    Column("object_name", Text, nullable=False, unique=True),
    Column("generation", BigInteger),
)

claim_history = Table(
    "claim_history",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("claim_id", Uuid, ForeignKey("claims.id"), nullable=False, index=True),
    Column("status", Text, nullable=False),
    Column("actor", Text, nullable=False),
    Column("note", Text),
    Column("at", _Time, nullable=False),
)

# One human review per claim (023). Rows are only ever added: nothing updates or deletes them.
claim_reviews = Table(
    "claim_reviews",
    metadata,
    Column("id", Uuid, primary_key=True),  # the review_id of claim.reviewed.v1
    Column("claim_id", Uuid, ForeignKey("claims.id"), nullable=False, unique=True),
    Column("adjudicator_id", Text, nullable=False),
    Column("previous_outcome", Text, nullable=False),
    Column("previous_decision", JSONB, nullable=False),  # the automatic decision as it was, every reason code
    Column("outcome", Text, nullable=False),
    Column("approved_amount_cents", BigInteger, nullable=False),
    Column("note", Text, nullable=False),
    Column("ai_feedback", JSONB(none_as_null=True)),
    Column("reviewed_at", _Time, nullable=False),
    CheckConstraint("outcome IN ('APPROVED', 'REJECTED')", name="ck_claim_reviews_outcome"),
    CheckConstraint(
        "previous_outcome IN ('APPROVED', 'REJECTED', 'NEEDS_REVIEW')", name="ck_claim_reviews_previous_outcome"
    ),
    CheckConstraint(
        "(outcome = 'APPROVED') = (approved_amount_cents > 0) AND approved_amount_cents >= 0",
        name="ck_claim_reviews_amount",
    ),
    CheckConstraint("ai_feedback IS NULL OR jsonb_typeof(ai_feedback) = 'object'", name="ck_claim_reviews_feedback"),
)
# For the staff list: one status, oldest first.
Index("ix_claims_review", claims.c.status, claims.c.submitted_at, claims.c.id)

# Every change of somebody's access (044, AR-6). Only its status is ever updated; nothing deletes a row.
access_changes = Table(
    "access_changes",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("changed_by", Text, nullable=False),
    Column("user_id", Text, nullable=False),
    Column("old_role", Text),  # null: the user was created
    Column("old_claim_types", JSONB(none_as_null=True)),
    Column("new_role", Text, nullable=False),
    Column("new_claim_types", JSONB, nullable=False),
    Column("status", Text, nullable=False),  # STARTED if the service stopped before it knew the result
    Column("created_at", _Time, nullable=False),
    Column("completed_at", _Time),
    CheckConstraint("status IN ('STARTED', 'DONE', 'FAILED')", name="ck_access_changes_status"),
    CheckConstraint("changed_by <> user_id", name="ck_access_changes_not_own"),
    Index("ix_access_changes_user", "user_id", "id"),
)

# Staff tokens of these people count only if they signed in after this time.
access_ended = Table(
    "access_ended",
    metadata,
    Column("user_id", Text, primary_key=True),
    Column("ended_at", _Time, nullable=False),
)

# The newest state of each failed event of any service, as reported by failed-event.changed.v1. The working record is
# `failed_events` in the database of the service that failed.
failure_reports = Table(
    "failure_reports",
    metadata,
    Column("id", Uuid, primary_key=True),  # the failure_id
    Column("consumer_group", Text, nullable=False),
    Column("source_topic", Text, nullable=False),
    Column("claim_id", Uuid),
    Column("status", Text, nullable=False),
    Column("error_type", Text, nullable=False),
    Column("error_message", Text, nullable=False),
    Column("attempts", Integer, nullable=False),
    Column("failed_at", _Time, nullable=False),
    Column("changed_at", _Time, nullable=False),
    Column("next_attempt_at", _Time),
    Column("requested_action", Text),  # asked for on the admin page, no newer report yet
    CheckConstraint("status IN ('WAITING', 'DEAD', 'RESOLVED', 'DISCARDED')", name="ck_failure_reports_status"),
    CheckConstraint("requested_action IN ('REPLAY', 'DISCARD')", name="ck_failure_reports_requested"),
    Index("ix_failure_reports_claim_id", "claim_id"),
)
Index("ix_failure_reports_list", failure_reports.c.failed_at.desc(), failure_reports.c.id)

failure_history = Table(
    "failure_history",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("failure_id", Uuid, ForeignKey("failure_reports.id"), nullable=False, index=True),
    Column("event", Text, nullable=False),
    Column("at", _Time, nullable=False),
    Column("by", Text),
    Column("note", Text),
    Column("error_type", Text),
)

add_tables(metadata)


def create_engine(url: str, connections: int = 4) -> AsyncEngine:
    return create_async_engine(
        url,
        pool_size=connections,  # the share of one instance, LLD 4.4
        max_overflow=0,
        pool_timeout=10,
        pool_pre_ping=True,  # recovers by itself after the database was away
        hide_parameters=True,  # no private values in error texts
        connect_args={"timeout": 10, "command_timeout": 10},
    )


async def insert_claim(connection: AsyncConnection, values: dict[str, Any]) -> bool:
    """False if this user already used the key. Waits if the other request is still being saved."""
    result = await connection.execute(
        insert(claims)
        .values(**values)
        .on_conflict_do_nothing(index_elements=["claimant_id", "idempotency_key"])
        .returning(claims.c.id)
    )
    return result.first() is not None


async def insert_documents(connection: AsyncConnection, claim_id: UUID, files: list[dict[str, Any]]) -> None:
    rows = []
    for position, file in enumerate(files):
        document_id = uuid4()
        place = {"id": document_id, "claim_id": claim_id, "position": position}
        rows.append({**file, **place, "object_name": object_name(claim_id, document_id)})
    await connection.execute(plain_insert(documents), rows)


async def mark_submitted(connection: AsyncConnection, claim_id: UUID, at: datetime) -> bool:
    """False if the claim is no longer a draft: another request was faster."""
    result = await connection.execute(
        update(claims)
        .where(claims.c.id == claim_id, claims.c.status == ClaimStatus.DRAFT)
        .values(status=ClaimStatus.SUBMITTED, submitted_at=at)
        .returning(claims.c.id)
    )
    return result.first() is not None


async def save_generations(connection: AsyncConnection, generations: dict[UUID, int]) -> None:
    """Remember which version of each file was checked."""
    for document_id, generation in generations.items():
        await connection.execute(update(documents).where(documents.c.id == document_id).values(generation=generation))


async def add_history(
    connection: AsyncConnection, claim_id: UUID, status: ClaimStatus, actor: str, at: datetime, note: str | None = None
) -> None:
    await connection.execute(
        plain_insert(claim_history).values(claim_id=claim_id, status=status, actor=actor, at=at, note=note)
    )


async def find_by_key(connection: AsyncConnection, claimant_id: str, key: UUID) -> tuple[UUID, str]:
    """ID and request hash of the claim saved with this key."""
    query = select(claims.c.id, claims.c.request_hash).where(
        claims.c.claimant_id == claimant_id, claims.c.idempotency_key == key
    )
    row = (await connection.execute(query)).one()
    return row.id, row.request_hash


async def find_own_claim(connection: AsyncConnection, claimant_id: str, claim_id: UUID) -> Row[Any] | None:
    query = select(claims).where(claims.c.id == claim_id, claims.c.claimant_id == claimant_id)
    return (await connection.execute(query)).first()


async def list_own_claims(
    connection: AsyncConnection, claimant_id: str, limit: int, after: tuple[datetime, UUID] | None
) -> list[Row[Any]]:
    """Newest first, starting behind the claim with this time and ID. ix_claims_list has the same order."""
    query = select(claims).where(claims.c.claimant_id == claimant_id)
    if after:
        time, claim_id = after
        query = query.where(claims.c.created_at <= time, or_(claims.c.created_at < time, claims.c.id > claim_id))
    query = query.order_by(claims.c.created_at.desc(), claims.c.id).limit(limit)
    return list((await connection.execute(query)).all())


async def find_details(
    connection: AsyncConnection, claim_ids: list[UUID]
) -> tuple[dict[UUID, list[Row[Any]]], dict[UUID, list[Row[Any]]]]:
    """Documents and history of these claims, with one query each."""
    files: dict[UUID, list[Row[Any]]] = {claim_id: [] for claim_id in claim_ids}
    history: dict[UUID, list[Row[Any]]] = {claim_id: [] for claim_id in claim_ids}
    for row in await connection.execute(
        select(documents).where(documents.c.claim_id.in_(claim_ids)).order_by(documents.c.position)
    ):
        files[row.claim_id].append(row)
    for row in await connection.execute(
        select(claim_history).where(claim_history.c.claim_id.in_(claim_ids)).order_by(claim_history.c.id)
    ):
        history[row.claim_id].append(row)
    return files, history


def staff_may_see(user_id: str, reviews: Collection[ClaimType]) -> ColumnElement[bool]:
    """The claims of others a staff member may see: submitted, of a type they review, never their own (D-029).

    Every staff query uses this, so anything else is "not found". No types: an empty IN, false for every row.
    """
    return and_(
        claims.c.status != ClaimStatus.DRAFT,
        claims.c.claim_type.in_(sorted(reviews, key=list(ClaimType).index)),
        claims.c.claimant_id != user_id,
    )


async def find_document(
    connection: AsyncConnection, user_id: str, reviews: Collection[ClaimType] | None, claim_id: UUID, document_id: UUID
) -> Row[Any] | None:
    """A document this person may open: a claimant (`reviews` is None) their own, staff of claims they review."""
    may_open = claims.c.claimant_id == user_id if reviews is None else staff_may_see(user_id, reviews)
    query: Select[Any] = (
        select(claims.c.status, documents.c.filename, documents.c.object_name, documents.c.generation)
        .join_from(documents, claims)
        .where(documents.c.id == document_id, claims.c.id == claim_id)
        .where(may_open)
    )
    return (await connection.execute(query)).first()


def _staff_select(user_id: str, reviews: Collection[ClaimType]) -> Select[Any]:
    """Claims staff may see, each with `reviewed`: whether a person has reviewed it."""
    reviewed = claim_reviews.c.id.is_not(None).label("reviewed")
    return (
        select(claims, reviewed)
        .outerjoin(claim_reviews, claim_reviews.c.claim_id == claims.c.id)
        .where(staff_may_see(user_id, reviews))
    )


async def list_for_staff(
    connection: AsyncConnection,
    user_id: str,
    reviews: Collection[ClaimType],
    status: ClaimStatus | None,
    limit: int,
    after: tuple[datetime, UUID] | None,
) -> list[Row[Any]]:
    """Oldest submitted first, starting behind the claim with this time and ID. ix_claims_review has this order."""
    query = _staff_select(user_id, reviews)
    if status is not None:
        query = query.where(claims.c.status == status)
    if after:
        time, claim_id = after
        query = query.where(claims.c.submitted_at >= time, or_(claims.c.submitted_at > time, claims.c.id > claim_id))
    query = query.order_by(claims.c.submitted_at, claims.c.id).limit(limit)
    return list((await connection.execute(query)).all())


async def find_for_staff(
    connection: AsyncConnection, user_id: str, reviews: Collection[ClaimType], claim_id: UUID, *, lock: bool = False
) -> Row[Any] | None:
    """One claim staff may see. `lock`: hold the claim's row until the transaction ends."""
    query = _staff_select(user_id, reviews).where(claims.c.id == claim_id)
    if lock:
        query = query.with_for_update(of=claims)  # the review side of the join may be empty and cannot be locked
    return (await connection.execute(query)).first()


async def save_review(
    connection: AsyncConnection, before: ClaimStatus, decision: dict[str, Any], review: dict[str, Any]
) -> None:
    """The person's outcome on the claim, and the review beside it. Raises IntegrityError if a review exists."""
    updated = await connection.execute(
        update(claims)
        .where(claims.c.id == review["claim_id"], claims.c.status == before)
        .values(status=review["outcome"], decision=decision)
        .returning(claims.c.id)
    )
    if updated.first() is None:
        raise RuntimeError("The claim changed while it was locked")
    await connection.execute(plain_insert(claim_reviews).values(**review))


async def find_review(connection: AsyncConnection, claim_id: UUID) -> Row[Any] | None:
    return (await connection.execute(select(claim_reviews).where(claim_reviews.c.claim_id == claim_id))).first()


async def session_ended_at(connection: AsyncConnection, user_id: str) -> datetime | None:
    """Sessions of this person from before this time no longer give access as staff."""
    query = select(access_ended.c.ended_at).where(access_ended.c.user_id == user_id)
    return (await connection.execute(query)).scalar_one_or_none()


class Database:
    """The Store of results.py."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def save(
        self, event: Event, claim_id: UUID, apply: Callable[[ClaimStatus | None], Change | None]
    ) -> tuple[Saved, ClaimStatus | None]:
        async with self._engine.begin() as connection:
            if not await first_time(connection, GROUP, event):
                return Saved.REPEATED, None
            # The lock keeps a person's review (023) and a crossing event from changing the claim meanwhile.
            found = (
                await connection.execute(select(claims.c.status).where(claims.c.id == claim_id).with_for_update())
            ).scalar_one_or_none()
            status = None if found is None else ClaimStatus(found)
            change = apply(status)  # an exception rolls everything back, the processed event included
            if change is None:
                return Saved.IGNORED, status
            updated = await connection.execute(
                update(claims)
                .where(claims.c.id == claim_id, claims.c.status == ClaimStatus.SUBMITTED)
                .values(status=change.status, decision=change.decision, assessment=change.assessment)
                .returning(claims.c.id)
            )
            if updated.first() is None:
                raise RuntimeError("The claim changed while it was locked")
            await add_history(connection, claim_id, change.status, "system", change.at)
            return Saved.SAVED, change.status

    async def find_stuck(self, before: datetime, limit: int) -> tuple[list[Stuck], int]:
        """The oldest claims SUBMITTED before this time, and how many there are in all. Uses ix_claims_waiting.

        The window count is computed before LIMIT, so one query gives both.
        """
        query = (
            select(claims.c.id, claims.c.submitted_at, func.count().over().label("total"))
            .where(claims.c.status == ClaimStatus.SUBMITTED, claims.c.submitted_at < before)
            .order_by(claims.c.submitted_at)
            .limit(limit)
        )
        async with self._engine.connect() as connection:  # held for this one query only
            rows = (await connection.execute(query)).all()
        return [Stuck(row.id, row.submitted_at) for row in rows], rows[0].total if rows else 0
