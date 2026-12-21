"""The tables as PostgreSQL will see them, and migrations that say the same. Real PostgreSQL: `alembic check` (T040)."""

import re
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from eventkit.events import Event, PermanentError
from sqlalchemy import CheckConstraint, Index
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.schema import CreateIndex, CreateTable

from claims_api.database import Database, claim_reviews, claims
from claims_api.results import Change, Saved
from claims_api.rules import ClaimStatus
from claims_api.stuck import Stuck

MIGRATION = Path(__file__).resolve().parents[1] / "migrations/versions/0002_outcomes.py"


def check(name: str) -> str:
    found = [c for c in claims.constraints if isinstance(c, CheckConstraint) and c.name == name]
    assert len(found) == 1, name
    return str(found[0].sqltext)


def index(name: str) -> Index:
    return next(i for i in claims.indexes if i.name == name)


def test_a_claim_has_room_for_its_decision_and_the_ai_report() -> None:
    table = str(CreateTable(claims).compile(dialect=postgresql.dialect()))
    assert "decision JSONB," in table
    assert "assessment JSONB," in table


def test_only_a_decided_claim_has_a_decision() -> None:
    assert check("ck_claims_decision") == "(status IN ('DRAFT', 'SUBMITTED')) = (decision IS NULL)"


def test_the_ai_report_is_an_object_or_nothing() -> None:
    assert check("ck_claims_assessment") == "assessment IS NULL OR jsonb_typeof(assessment) = 'object'"


def test_waiting_claims_are_found_by_a_small_index() -> None:
    statement = str(CreateIndex(index("ix_claims_waiting")).compile(dialect=postgresql.dialect()))
    assert statement == "CREATE INDEX ix_claims_waiting ON claims (submitted_at) WHERE status = 'SUBMITTED'"


def test_the_migration_says_the_same() -> None:
    migration = MIGRATION.read_text(encoding="utf-8")
    assert 'revision: str = "0002"' in migration
    assert 'down_revision: str | None = "0001"' in migration
    for name in ("ck_claims_decision", "ck_claims_assessment"):
        assert f'"{check(name)}"' in migration
        assert f'op.f("{name}")' in migration
    assert '"ix_claims_waiting", "claims", ["submitted_at"]' in migration
    assert "postgresql_where=sa.text(\"status = 'SUBMITTED'\")" in migration


class Answer:
    def __init__(self, value: object) -> None:
        self.value = value

    def first(self) -> object:
        return self.value

    def scalar_one_or_none(self) -> object:
        return self.value

    def all(self) -> object:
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

    @asynccontextmanager
    async def connect(self) -> AsyncIterator["Engine"]:
        yield self

    async def execute(self, statement: Any) -> Answer:
        compiled = statement.compile(dialect=postgresql.dialect())
        self.sql.append(" ".join(str(compiled).split()))
        self.params.append(dict(compiled.params))
        answer = self.answers.pop(0) if self.answers else None
        if isinstance(answer, BaseException):
            raise answer  # as PostgreSQL would refuse the statement
        return Answer(answer)


CLAIM = UUID("3f2b8a5e-1c4d-4e8f-9a6b-7c5d4e3f2a1b")
AT = datetime(2026, 12, 21, 10, 15, tzinfo=UTC)
CHANGE = Change(ClaimStatus.APPROVED, {"summary": "x"}, {"model": "m"}, AT)
EVENT = Event.new("claim.adjudicated.v1", {})


async def save(engine: Engine, change: Change | None = CHANGE) -> tuple[Saved, ClaimStatus | None]:
    seen: list[ClaimStatus | None] = []

    def apply(status: ClaimStatus | None) -> Change | None:
        seen.append(status)
        return change

    result = await Database(cast(AsyncEngine, engine)).save(EVENT, CLAIM, apply)
    engine.seen = seen  # type: ignore[attr-defined]
    return result


async def test_an_outcome_is_saved_in_one_transaction() -> None:
    engine = Engine((EVENT.event_id,), "SUBMITTED", (CLAIM,))
    assert await save(engine) == (Saved.SAVED, ClaimStatus.APPROVED)
    assert engine.seen == [ClaimStatus.SUBMITTED]  # type: ignore[attr-defined]
    first, lock, change, history = engine.sql
    assert first.startswith("INSERT INTO processed_events")
    assert "ON CONFLICT DO NOTHING" in first
    assert lock == ("SELECT claims.status FROM claims WHERE claims.id = %(id_1)s::UUID FOR UPDATE")
    assert change == (
        "UPDATE claims SET status=%(status)s::VARCHAR, decision=%(decision)s::JSONB, assessment=%(assessment)s::JSONB"
        " WHERE claims.id = %(id_1)s::UUID AND claims.status = %(status_1)s::VARCHAR RETURNING claims.id"
    )
    assert engine.params[2]["status_1"] == "SUBMITTED"
    assert history.startswith("INSERT INTO claim_history")
    assert {k: engine.params[3][k] for k in ("status", "actor", "at")} == {
        "status": "APPROVED",
        "actor": "system",
        "at": AT,
    }
    assert engine.committed


async def test_a_repeated_event_reads_nothing_more() -> None:
    engine = Engine(None)
    assert await save(engine) == (Saved.REPEATED, None)
    assert len(engine.sql) == 1
    assert engine.seen == []  # type: ignore[attr-defined]


async def test_an_ignored_outcome_keeps_the_claim() -> None:
    engine = Engine((EVENT.event_id,), "APPROVED")
    assert await save(engine, None) == (Saved.IGNORED, ClaimStatus.APPROVED)
    assert len(engine.sql) == 2
    assert engine.committed  # the event is remembered


async def test_an_unknown_claim_is_given_as_none_and_a_fault_keeps_nothing() -> None:
    engine = Engine((EVENT.event_id,), None)

    def apply(status: ClaimStatus | None) -> Change | None:
        assert status is None
        raise PermanentError("Unknown claim")

    with pytest.raises(PermanentError):
        await Database(cast(AsyncEngine, engine)).save(EVENT, uuid4(), apply)
    assert not engine.committed


async def test_a_claim_that_changed_under_the_lock_is_an_error() -> None:
    engine = Engine((EVENT.event_id,), "SUBMITTED", None)
    with pytest.raises(RuntimeError):
        await save(engine)
    assert not engine.committed


async def test_stuck_claims_are_found_with_one_read_only_query() -> None:
    other = uuid4()
    rows = [
        SimpleNamespace(id=CLAIM, submitted_at=AT, total=250),
        SimpleNamespace(id=other, submitted_at=AT, total=250),
    ]
    engine = Engine(rows)
    found = await Database(cast(AsyncEngine, engine)).find_stuck(AT, 100)
    assert found == ([Stuck(CLAIM, AT), Stuck(other, AT)], 250)
    [sql] = engine.sql
    assert sql == (
        "SELECT claims.id, claims.submitted_at, count(*) OVER () AS total FROM claims"
        " WHERE claims.status = %(status_1)s::VARCHAR"
        " AND claims.submitted_at < %(submitted_at_1)s::TIMESTAMP WITH TIME ZONE"
        " ORDER BY claims.submitted_at LIMIT %(param_1)s::INTEGER"
    )
    assert (engine.params[0]["status_1"], engine.params[0]["submitted_at_1"], engine.params[0]["param_1"]) == (
        "SUBMITTED",
        AT,
        100,
    )
    assert not engine.committed  # read only: no transaction was begun


async def test_no_stuck_claim_is_a_total_of_zero() -> None:
    assert await Database(cast(AsyncEngine, Engine([]))).find_stuck(AT, 100) == ([], 0)


# 023: human review

REVIEWS_MIGRATION = Path(__file__).resolve().parents[1] / "migrations/versions/0003_reviews.py"
REVIEW_CHECKS = {
    "ck_claim_reviews_outcome": "outcome IN ('APPROVED', 'REJECTED')",
    "ck_claim_reviews_previous_outcome": "previous_outcome IN ('APPROVED', 'REJECTED', 'NEEDS_REVIEW')",
    "ck_claim_reviews_amount": "(outcome = 'APPROVED') = (approved_amount_cents > 0) AND approved_amount_cents >= 0",
    "ck_claim_reviews_feedback": "ai_feedback IS NULL OR jsonb_typeof(ai_feedback) = 'object'",
}


def test_one_review_per_claim_with_everything_a_person_decided() -> None:
    table = " ".join(str(CreateTable(claim_reviews).compile(dialect=postgresql.dialect())).split())
    for column in (
        "id UUID NOT NULL",
        "claim_id UUID NOT NULL",
        "adjudicator_id TEXT NOT NULL",
        "previous_outcome TEXT NOT NULL",
        "previous_decision JSONB NOT NULL",
        "outcome TEXT NOT NULL",
        "approved_amount_cents BIGINT NOT NULL",
        "note TEXT NOT NULL",
        "ai_feedback JSONB,",
        "reviewed_at TIMESTAMP WITH TIME ZONE NOT NULL",
        "CONSTRAINT uq_claim_reviews_claim_id UNIQUE (claim_id)",
        "CONSTRAINT fk_claim_reviews_claim_id FOREIGN KEY(claim_id) REFERENCES claims (id)",
    ):
        assert column in table
    found = {c.name: str(c.sqltext) for c in claim_reviews.constraints if isinstance(c, CheckConstraint)}
    assert found == REVIEW_CHECKS


def test_the_staff_list_has_its_index() -> None:
    statement = str(CreateIndex(index("ix_claims_review")).compile(dialect=postgresql.dialect()))
    assert statement == "CREATE INDEX ix_claims_review ON claims (status, submitted_at, id)"


def test_the_reviews_migration_says_the_same() -> None:
    def flat(text: str) -> str:  # compared without spaces and trailing commas, so formatting does not matter
        return re.sub(r",\)", ")", re.sub(r"\s+", "", text))

    migration = flat(REVIEWS_MIGRATION.read_text(encoding="utf-8"))
    assert flat('revision: str = "0003"') in migration
    assert flat('down_revision: str | None = "0002"') in migration
    for name, sql in REVIEW_CHECKS.items():
        assert flat(f'sa.CheckConstraint("{sql}", name=op.f("{name}"))') in migration
    assert flat('sa.UniqueConstraint("claim_id", name=op.f("uq_claim_reviews_claim_id"))') in migration
    assert flat('"ix_claims_review", "claims", ["status", "submitted_at", "id"]') in migration
