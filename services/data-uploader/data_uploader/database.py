"""Table and short transactions. After changing a table: alembic revision --autogenerate"""

from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from eventkit.events import Event
from eventkit.outbox import add_event
from eventkit.tables import add_tables
from sqlalchemy import CheckConstraint, Column, DateTime, Index, MetaData, Table, Text, Uuid, func, select, text, update
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from data_uploader.bigquery import FinishedRun
from data_uploader.messages import PRE_ADJUDICATED, Claim, Document, Result
from data_uploader.runs import Opened

metadata = MetaData(
    naming_convention={
        "pk": "pk_%(table_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "ck": "%(constraint_name)s",
    }
)
_Time = DateTime(timezone=True)

runs = Table(
    "runs",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("claim_id", Uuid, nullable=False, unique=True),  # one run per claim, also with two instances
    Column("source_event_id", Uuid, nullable=False),
    Column("claim", JSONB, nullable=False),  # as submitted, without the claimant
    Column("copies", JSONB(none_as_null=True)),  # the documents in our own bucket
    Column("status", Text),  # null while in progress
    Column("failure_code", Text),
    Column("assessment", JSONB(none_as_null=True)),
    Column("comparison", JSONB(none_as_null=True)),
    Column("trace", JSONB(none_as_null=True)),
    Column("started_at", _Time, nullable=False, server_default=func.now()),
    Column("completed_at", _Time),
    Column("exported_at", _Time),  # null until BigQuery has it
    CheckConstraint("status IN ('COMPLETED', 'UNAVAILABLE')", name="ck_runs_status"),
    CheckConstraint("(status IS NULL) = (completed_at IS NULL)", name="ck_runs_completed"),
    CheckConstraint(
        "COALESCE(status = 'COMPLETED', false) = (assessment IS NOT NULL)"
        " AND COALESCE(status = 'UNAVAILABLE', false) = (failure_code IS NOT NULL)",
        name="ck_runs_result",
    ),
    Index(
        "ix_runs_not_exported",
        "completed_at",
        postgresql_where=text("exported_at IS NULL AND completed_at IS NOT NULL"),
    ),
)
add_tables(metadata)


def create_engine(url: str) -> AsyncEngine:
    return create_async_engine(
        url,
        pool_size=4,  # the database is ours alone; none is held while the AI works
        max_overflow=0,
        pool_timeout=10,
        pool_pre_ping=True,  # recovers by itself after the database was away
        hide_parameters=True,  # no private values in error texts
        connect_args={"timeout": 10, "command_timeout": 10},
    )


class Database:
    """The Store of runs.py and of bigquery.py."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def open(self, claim: Claim, event_id: UUID) -> Opened:
        async with self._engine.begin() as connection:
            await connection.execute(
                insert(runs)
                .values(
                    id=uuid4(), claim_id=claim.claim_id, source_event_id=event_id, claim=claim.model_dump(mode="json")
                )
                .on_conflict_do_nothing(index_elements=["claim_id"])
            )
            row = (
                await connection.execute(select(runs.c.id, runs.c.status).where(runs.c.claim_id == claim.claim_id))
            ).one()
        return Opened(row.id, row.status is not None)

    async def finish(self, run_id: UUID, copies: list[Document], result: Result, now: datetime, event: Event) -> bool:
        async with self._engine.begin() as connection:
            saved = await connection.execute(
                update(runs)
                .where(runs.c.id == run_id, runs.c.status.is_(None))  # a second instance waits here, then finds none
                .values(
                    copies=[copy.model_dump(mode="json") for copy in copies],
                    status=result.status,
                    failure_code=result.failure,
                    assessment=result.assessment,
                    comparison=result.comparison,
                    trace=result.trace,
                    completed_at=now,
                )
                .returning(runs.c.id)
            )
            if saved.first() is None:
                return False
            await add_event(connection, PRE_ADJUDICATED, event.data["claim_id"], event)
        return True

    async def not_exported(self, limit: int) -> list[FinishedRun]:
        async with self._engine.connect() as connection:
            rows = await connection.execute(
                select(runs)
                .where(runs.c.exported_at.is_(None), runs.c.completed_at.is_not(None))
                .order_by(runs.c.completed_at)
                .limit(limit)
            )
            return [_finished(row) for row in rows]

    async def exported(self, run_ids: Sequence[UUID]) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(update(runs).where(runs.c.id.in_(run_ids)).values(exported_at=func.now()))


def _finished(row: Any) -> FinishedRun:
    return FinishedRun(
        run_id=row.id,
        claim=row.claim,
        copies=row.copies,
        status=row.status,
        failure_code=row.failure_code,
        assessment=row.assessment,
        comparison=row.comparison,
        trace=row.trace,
        started_at=row.started_at,
        completed_at=row.completed_at,
    )
