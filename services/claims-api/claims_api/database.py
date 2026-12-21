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
    Column("assessment", JSONB(none_as_null=True)),  # what the AI agent reported, as received; for staff only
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
    connection: AsyncConnection, claim_id: UUID, status: ClaimStatus, actor: str, at: datetime
) -> None:
    await connection.execute(plain_insert(claim_history).values(claim_id=claim_id, status=status, actor=actor, at=at))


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


async def find_document(
    connection: AsyncConnection, user_id: str, reviews: Collection[ClaimType], claim_id: UUID, document_id: UUID
) -> Row[Any] | None:
    """A document this person may open: of their own claim, or of a submitted claim of a type they review."""
    may_review = and_(claims.c.status != ClaimStatus.DRAFT, claims.c.claim_type.in_(reviews))
    query: Select[Any] = (
        select(claims.c.status, documents.c.filename, documents.c.object_name, documents.c.generation)
        .join_from(documents, claims)
        .where(documents.c.id == document_id, claims.c.id == claim_id)
        .where(or_(claims.c.claimant_id == user_id, may_review))
    )
    return (await connection.execute(query)).first()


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
