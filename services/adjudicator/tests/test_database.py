"""The feedback table and its one transaction (023). Real PostgreSQL: `alembic check` and the counts wait for 045."""

import re
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest
from eventkit.events import Event, PermanentError
from sqlalchemy import CheckConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.schema import CreateTable

from adjudicator.adjudication import Adjudication, State
from adjudicator.database import Database, accuracy, assessment_feedback
from adjudicator.feedback import Kept
from adjudicator.messages import Claim, Report, Reviewed
from adjudicator.rules import Decision, Limits
from tests.conftest import CONTRACTS

MIGRATION = Path(__file__).resolve().parents[1] / "migrations/versions/0002_feedback.py"
EXAMPLE = __import__("json").loads((CONTRACTS / "events/examples/claim.reviewed.v1.json").read_text("utf-8"))
REVIEWED = Reviewed.of(EXAMPLE["data"])
EVENT = Event.model_validate(EXAMPLE)
DIALECT = postgresql.dialect()  # type: ignore[no-untyped-call]
CHECKS = {
    "ck_assessment_feedback_verdict": "verdict IN ('CORRECT', 'PARTLY_CORRECT', 'INCORRECT')",
    "ck_assessment_feedback_judged": "(verdict IS NULL) = (corrections IS NULL)",
}


class Answer:
    def __init__(self, value: object) -> None:
        self.value = value

    def first(self) -> object:
        return self.value

    def one(self) -> object:
        return self.value

    def scalar_one_or_none(self) -> object:
        return self.value

    def __iter__(self) -> Iterator[object]:
        return iter(cast(list[object], self.value or []))


class Engine:
    """Records each statement as PostgreSQL would get it, and answers from a script."""

    def __init__(self, *answers: object) -> None:
        self.answers, self.sql, self.params = list(answers), list[str](), list[dict[str, Any]]()
        self.committed = False

    @asynccontextmanager
    async def begin(self) -> AsyncIterator["Engine"]:
        yield self  # an exception leaves the block: the real one rolls back
        self.committed = True

    async def execute(self, statement: Any) -> Answer:
        compiled = statement.compile(dialect=DIALECT)
        self.sql.append(" ".join(str(compiled).split()))
        self.params.append(dict(compiled.params))
        return Answer(self.answers.pop(0) if self.answers else None)


def test_the_feedback_table() -> None:
    table = " ".join(str(CreateTable(assessment_feedback).compile(dialect=DIALECT)).split())
    for column in (
        "review_id UUID NOT NULL",
        "claim_id UUID NOT NULL",
        "adjudicator_id TEXT NOT NULL",
        "previous_outcome TEXT NOT NULL",
        "outcome TEXT NOT NULL",
        "verdict TEXT,",
        "corrections JSONB,",
        "comment TEXT,",
        "reviewed_at TIMESTAMP WITH TIME ZONE NOT NULL",
        "received_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL",
        "CONSTRAINT pk_assessment_feedback PRIMARY KEY (review_id)",
        "CONSTRAINT uq_assessment_feedback_claim_id UNIQUE (claim_id)",
        "CONSTRAINT fk_assessment_feedback_claim_id FOREIGN KEY(claim_id) REFERENCES adjudications (claim_id)",
    ):
        assert column in table
    found = {c.name: str(c.sqltext) for c in assessment_feedback.constraints if isinstance(c, CheckConstraint)}
    assert found == CHECKS


def test_the_migration_says_the_same() -> None:
    def flat(text: str) -> str:  # compared without spaces and trailing commas, so formatting does not matter
        return re.sub(r",\)", ")", re.sub(r"\s+", "", text))

    migration = flat(MIGRATION.read_text(encoding="utf-8"))
    assert flat('revision: str = "0002"') in migration
    assert flat('down_revision: str | None = "0001"') in migration
    for name, sql in CHECKS.items():
        assert flat(f'sa.CheckConstraint("{sql}", name=op.f("{name}"))') in migration
    assert flat('sa.UniqueConstraint("claim_id", name=op.f("uq_assessment_feedback_claim_id"))') in migration
    assert flat('sa.ForeignKeyConstraint(["claim_id"], ["adjudications.claim_id"]') in migration


async def keep(engine: Engine, reviewed: Reviewed = REVIEWED) -> Kept:
    return await Database(cast(AsyncEngine, engine)).keep(EVENT, reviewed)


async def test_feedback_is_kept_in_one_transaction_beside_the_adjudication() -> None:
    engine = Engine((EVENT.event_id,), uuid4())
    assert await keep(engine) is Kept.SAVED
    first, look, save = engine.sql
    assert first.startswith("INSERT INTO processed_events")
    assert look == "SELECT adjudications.id FROM adjudications WHERE adjudications.claim_id = %(claim_id_1)s::UUID"
    assert save.startswith("INSERT INTO assessment_feedback")
    assert save.endswith("ON CONFLICT (claim_id) DO NOTHING")
    assert engine.params[2] == {
        "review_id": REVIEWED.review_id,
        "claim_id": REVIEWED.claim_id,
        "adjudicator_id": "sample-adjudicator-001",
        "previous_outcome": "NEEDS_REVIEW",
        "outcome": "APPROVED",
        "verdict": "PARTLY_CORRECT",
        "corrections": [{"field": "service_date", "correct_value": "2026-12-06"}],
        "comment": "The AI read the invoice date instead of the treatment date.",
        "reviewed_at": REVIEWED.reviewed_at,
    }
    assert not any(sql.startswith(("UPDATE adjudications", "DELETE")) for sql in engine.sql)  # the AI result stays
    assert engine.committed


async def test_a_review_without_feedback_is_kept_without_a_verdict() -> None:
    engine = Engine((EVENT.event_id,), uuid4())
    await keep(engine, Reviewed.of({**EXAMPLE["data"], "ai_feedback": None}))
    assert (engine.params[2]["verdict"], engine.params[2]["corrections"], engine.params[2]["comment"]) == (
        None,
        None,
        None,
    )


async def test_the_same_event_again_keeps_nothing_new() -> None:
    engine = Engine(None)
    assert await keep(engine) is Kept.REPEATED
    assert len(engine.sql) == 1


async def test_feedback_for_a_claim_never_decided_here_is_dead() -> None:
    engine = Engine((EVENT.event_id,), None)
    with pytest.raises(PermanentError):
        await keep(engine)
    assert len(engine.sql) == 2
    assert not engine.committed  # the processed event is rolled back with it


def test_the_accuracy_query_of_lld_4_12() -> None:
    sql = " ".join(str(accuracy().compile(dialect=DIALECT)).split())
    assert sql == (
        "SELECT adjudications.model, adjudications.prompt_version, assessment_feedback.verdict, count(*) AS reviews"
        " FROM adjudications JOIN assessment_feedback ON adjudications.claim_id = assessment_feedback.claim_id"
        " WHERE assessment_feedback.verdict IS NOT NULL"
        " GROUP BY adjudications.model, adjudications.prompt_version, assessment_feedback.verdict"
    )


# 024: the claim and the AI's report arrive as two events and meet in one row.
def example(name: str) -> dict[str, Any]:
    data: dict[str, Any] = __import__("json").loads((CONTRACTS / f"events/examples/{name}.json").read_text("utf-8"))
    return data["data"]  # type: ignore[no-any-return]


CLAIM = Claim.of(example("claim.submitted.v1"))
REPORT = Report.of({**example("claim.pre-adjudicated.v1"), "claim_id": str(CLAIM.claim_id)})
NOW = datetime(2026, 12, 22, 9, 30, tzinfo=UTC)


def row(**changes: Any) -> SimpleNamespace:
    empty = {"outcome": None, "claim": None, "assessment": None, "assessment_received_at": None}
    return SimpleNamespace(**{"id": uuid4(), **empty, **changes})


SAVED_CLAIM = {"claim": CLAIM.model_dump(mode="json")}
SAVED_REPORT = {"assessment": REPORT.assessment, "assessment_received_at": NOW}


def adjudication(engine: Engine) -> Adjudication:
    return Adjudication(Database(cast(AsyncEngine, engine)), Limits(), lambda: NOW)


async def test_the_first_event_is_kept_and_nothing_is_decided() -> None:
    engine = Engine(None, row(), row(**SAVED_REPORT))
    decided = await Database(cast(AsyncEngine, engine)).keep_report(REPORT, uuid4(), adjudication(engine)._conclude)
    assert decided is State.WAITING
    add, lock, keep_it = engine.sql
    assert add.endswith("ON CONFLICT (claim_id) DO NOTHING")
    assert lock.endswith("FOR UPDATE")  # the consumer of the other event waits here
    assert keep_it.startswith("UPDATE adjudications SET assessment=")
    assert engine.committed


async def test_the_second_event_decides_and_sends_in_the_same_transaction() -> None:
    engine = Engine(None, row(**SAVED_REPORT), row(**SAVED_REPORT, **SAVED_CLAIM))
    decided = await Database(cast(AsyncEngine, engine)).keep_claim(CLAIM, uuid4(), adjudication(engine)._conclude)
    assert isinstance(decided, Decision)
    decide, send = engine.sql[3:]
    assert decide.startswith("UPDATE adjudications SET outcome=")
    assert send.startswith("INSERT INTO outbox")
    assert (engine.params[4]["topic"], engine.params[4]["key"]) == ("claim.adjudicated.v1", str(CLAIM.claim_id))


async def test_a_repeated_report_never_replaces_the_first() -> None:
    engine = Engine(None, row(**SAVED_REPORT))
    decided = await Database(cast(AsyncEngine, engine)).keep_report(REPORT, uuid4(), adjudication(engine)._conclude)
    assert decided is State.WAITING
    assert len(engine.sql) == 2


async def test_after_the_outcome_nothing_changes() -> None:
    engine = Engine(None, row(outcome="APPROVED"))
    decided = await Database(cast(AsyncEngine, engine)).keep_report(REPORT, uuid4(), adjudication(engine)._conclude)
    assert decided is State.DECIDED_BEFORE
    assert len(engine.sql) == 2
