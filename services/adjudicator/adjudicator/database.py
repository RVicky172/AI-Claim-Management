"""Tables and short transactions. After changing a table: alembic revision --autogenerate"""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from eventkit.events import Event, PermanentError
from eventkit.handling import first_time
from eventkit.outbox import add_event
from eventkit.tables import add_tables
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    MetaData,
    Select,
    Table,
    Text,
    Uuid,
    func,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, insert
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from adjudicator.adjudication import Conclude, Known, State
from adjudicator.feedback import GROUP as FEEDBACK_GROUP
from adjudicator.feedback import Kept
from adjudicator.messages import ADJUDICATED, Claim, Report, Reviewed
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
    Column("source_event_id", Uuid, nullable=False),  # of whichever event came first
    Column("claim", JSONB(none_as_null=True)),  # null until claim.submitted.v1 is here
    Column("assessment", JSONB(none_as_null=True)),  # the facts of AI pre-adjudication as received; never changed
    Column("assessment_failure", Text),  # why the AI found nothing
    Column("assessment_received_at", _Time),  # null until claim.pre-adjudicated.v1 is here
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
# A person's feedback on the AI result of one claim (023). Only ever added; `adjudications` is never changed by it.
assessment_feedback = Table(
    "assessment_feedback",
    metadata,
    Column("review_id", Uuid, primary_key=True),
    Column("claim_id", Uuid, ForeignKey("adjudications.claim_id"), nullable=False, unique=True),
    Column("adjudicator_id", Text, nullable=False),
    Column("previous_outcome", Text, nullable=False),
    Column("outcome", Text, nullable=False),
    Column("verdict", Text),  # null: there was no AI result to judge
    Column("corrections", JSONB(none_as_null=True)),
    Column("comment", Text),
    Column("reviewed_at", _Time, nullable=False),
    Column("received_at", _Time, nullable=False, server_default=func.now()),
    CheckConstraint("verdict IN ('CORRECT', 'PARTLY_CORRECT', 'INCORRECT')", name="ck_assessment_feedback_verdict"),
    CheckConstraint("(verdict IS NULL) = (corrections IS NULL)", name="ck_assessment_feedback_judged"),
)
add_tables(metadata)


def accuracy() -> Select[Any, Any, Any, int]:
    """docs/systems/adjudication/README.md 4.12: how often the AI was judged right, per model and prompt version."""
    return (
        select(
            adjudications.c.model,
            adjudications.c.prompt_version,
            assessment_feedback.c.verdict,
            func.count().label("reviews"),
        )
        .join_from(adjudications, assessment_feedback, adjudications.c.claim_id == assessment_feedback.c.claim_id)
        .where(assessment_feedback.c.verdict.is_not(None))
        .group_by(adjudications.c.model, adjudications.c.prompt_version, assessment_feedback.c.verdict)
    )


def create_engine(url: str) -> AsyncEngine:
    return create_async_engine(
        url,
        pool_size=2,  # the share of one instance, LLD 4.4; each consumer holds one for a short transaction only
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

    async def keep_claim(self, claim: Claim, event_id: UUID, conclude: Conclude) -> Decision | State:
        return await self._keep(claim.claim_id, event_id, conclude, {"claim": claim.model_dump(mode="json")}, "claim")

    async def keep_report(self, report: Report, event_id: UUID, conclude: Conclude) -> Decision | State:
        facts = report.assessment
        values = {
            "assessment": facts,
            "model": facts["model"] if facts else None,
            "prompt_version": facts["prompt_version"] if facts else None,
            "assessment_failure": report.failure_code,
            "assessment_received_at": func.now(),
        }
        return await self._keep(report.claim_id, event_id, conclude, values, "assessment_received_at")

    async def _keep(
        self, claim_id: UUID, event_id: UUID, conclude: Conclude, values: dict[str, Any], mark: str
    ) -> Decision | State:
        """`mark` is the column that says whether this kind of event was kept before."""
        async with self._engine.begin() as connection:
            await connection.execute(
                insert(adjudications)
                .values(id=uuid4(), claim_id=claim_id, source_event_id=event_id)
                .on_conflict_do_nothing(index_elements=["claim_id"])
            )
            # The other consumer, or a second instance, waits here and then sees what we saved.
            locked = select(adjudications).where(adjudications.c.claim_id == claim_id).with_for_update()
            row = (await connection.execute(locked)).one()
            if row.outcome is not None:
                return State.DECIDED_BEFORE
            if getattr(row, mark) is None:
                this_row = adjudications.c.id == row.id
                row = (
                    await connection.execute(
                        update(adjudications).where(this_row).values(values).returning(*adjudications.c)
                    )
                ).one()
            claim = None if row.claim is None else Claim.of(row.claim)
            concluded = conclude(Known(row.id, claim, row.assessment_received_at is not None, row.assessment))
            if concluded is None:
                return State.WAITING
            decision, event = concluded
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
            await add_event(connection, ADJUDICATED, str(claim_id), event)
        return decision

    async def keep(self, event: Event, reviewed: Reviewed) -> Kept:
        """The Store of feedback.py."""
        feedback = reviewed.feedback()
        async with self._engine.begin() as connection:
            if not await first_time(connection, FEEDBACK_GROUP, event):
                return Kept.REPEATED
            found = (
                await connection.execute(
                    select(adjudications.c.id).where(adjudications.c.claim_id == reviewed.claim_id)
                )
            ).scalar_one_or_none()
            if found is None:  # only possible after a fault; the event can be replayed once it is fixed
                raise PermanentError("No adjudication for this claim")
            await connection.execute(
                insert(assessment_feedback)
                .values(
                    review_id=reviewed.review_id,
                    claim_id=reviewed.claim_id,
                    adjudicator_id=reviewed.adjudicator_id,
                    previous_outcome=reviewed.previous_outcome,
                    outcome=reviewed.outcome,
                    verdict=None if feedback is None else feedback["verdict"],
                    corrections=None if feedback is None else feedback["corrections"],
                    comment=None if feedback is None else feedback.get("comment"),
                    reviewed_at=reviewed.reviewed_at,
                )
                .on_conflict_do_nothing(index_elements=["claim_id"])
            )
        return Kept.SAVED
