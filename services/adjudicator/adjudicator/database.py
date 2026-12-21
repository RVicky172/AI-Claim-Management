"""Table and the three short transactions of plan §1. After changing a table: alembic revision --autogenerate"""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from eventkit.outbox import add_event
from eventkit.tables import add_tables
from sqlalchemy import BigInteger, CheckConstraint, Column, DateTime, MetaData, Table, Text, Uuid, func, select, update
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, insert
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from adjudicator.adjudication import Conclude, Saved
from adjudicator.messages import ADJUDICATED, Claim
from adjudicator.rules import Decision, Outcome, Reason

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


def _one_of(column: str, values: type[Outcome] | type[Reason]) -> str:
    return f"{column} IN ({', '.join(repr(str(v)) for v in values)})"


adjudications = Table(
    "adjudications",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("claim_id", Uuid, nullable=False, unique=True),  # one outcome per claim, also with two instances
    Column("source_event_id", Uuid, nullable=False),
    Column("assessment", JSONB(none_as_null=True)),  # the AI agent's answer as received; never changed
    Column("model", Text),
    Column("prompt_version", Text),
    Column("outcome", Text),  # null while in progress
    Column("reason_codes", ARRAY(Text)),
    Column("approved_amount_cents", BigInteger),
    Column("created_at", _Time, nullable=False, server_default=func.now()),
    Column("decided_at", _Time),
    CheckConstraint(_one_of("outcome", Outcome), name="ck_adjudications_outcome"),
    CheckConstraint(
        "(outcome IS NULL) = (reason_codes IS NULL) AND (outcome IS NULL) = (decided_at IS NULL)",
        name="ck_adjudications_decided",
    ),
    CheckConstraint(
        "COALESCE(outcome = 'APPROVED', false) = (approved_amount_cents IS NOT NULL) AND approved_amount_cents > 0",
        name="ck_adjudications_amount",
    ),
    CheckConstraint(
        "(assessment IS NULL) = (model IS NULL) AND (assessment IS NULL) = (prompt_version IS NULL)",
        name="ck_adjudications_assessment",
    ),
)
add_tables(metadata)


def create_engine(url: str) -> AsyncEngine:
    return create_async_engine(
        url,
        pool_size=2,  # the share of one instance, LLD 4.4; no connection is held while the AI agent works
        max_overflow=0,
        pool_timeout=10,
        pool_pre_ping=True,  # recovers by itself after the database was away
        hide_parameters=True,  # no private values in error texts
        connect_args={"timeout": 10, "command_timeout": 10},
    )


class Database:
    """The Store of adjudication.py."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def open(self, claim_id: UUID, event_id: UUID) -> Saved:
        async with self._engine.begin() as connection:
            await connection.execute(
                insert(adjudications)
                .values(id=uuid4(), claim_id=claim_id, source_event_id=event_id)
                .on_conflict_do_nothing(index_elements=["claim_id"])
            )
            row = (
                await connection.execute(
                    select(adjudications.c.outcome, adjudications.c.assessment).where(
                        adjudications.c.claim_id == claim_id
                    )
                )
            ).one()
        return Saved(row.outcome is not None, row.assessment)

    async def keep_facts(self, claim_id: UUID, facts: dict[str, Any]) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(
                update(adjudications)
                .where(
                    adjudications.c.claim_id == claim_id,
                    adjudications.c.assessment.is_(None),
                    adjudications.c.outcome.is_(None),
                )
                .values(assessment=facts, model=facts["model"], prompt_version=facts["prompt_version"])
            )

    async def finish(self, claim: Claim, conclude: Conclude) -> Decision | None:
        async with self._engine.begin() as connection:
            row = (
                await connection.execute(
                    select(adjudications.c.id, adjudications.c.outcome, adjudications.c.assessment)
                    .where(adjudications.c.claim_id == claim.claim_id)
                    .with_for_update()  # a second instance waits here, then finds the outcome
                )
            ).one()
            if row.outcome is not None:
                return None
            decision, event = conclude(row.assessment, row.id)
            await connection.execute(
                update(adjudications)
                .where(adjudications.c.id == row.id)
                .values(
                    outcome=str(decision.outcome),
                    reason_codes=[str(decision.reason)],
                    approved_amount_cents=decision.approved_cents or None,
                    decided_at=datetime.fromisoformat(event.data["decided_at"]),
                )
            )
            await add_event(connection, ADJUDICATED, str(claim.claim_id), event)
        return decision
