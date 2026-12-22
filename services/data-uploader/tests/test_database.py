"""The statements PostgreSQL would get. Real PostgreSQL: `alembic check` by hand, the rest waits for 045."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

from sqlalchemy import CheckConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncEngine

from data_uploader.database import Database, runs
from data_uploader.messages import Result, pre_adjudicated
from tests.conftest import CLAIM, COPIES, FACTS

DIALECT = postgresql.dialect()  # type: ignore[no-untyped-call]
MIGRATION = Path(__file__).resolve().parents[1] / "migrations/versions/0001_runs.py"
NOW = datetime(2026, 12, 22, 9, 30, tzinfo=UTC)
RUN = uuid4()


class Engine:
    """Records each statement, and answers from a script."""

    def __init__(self, *answers: object) -> None:
        self.answers, self.sql, self.params = list(answers), list[str](), list[dict[str, Any]]()
        self.commits = 0

    @asynccontextmanager
    async def begin(self) -> AsyncIterator["Engine"]:
        yield self
        self.commits += 1

    async def execute(self, statement: Any) -> Any:
        compiled = statement.compile(dialect=DIALECT)
        self.sql.append(" ".join(str(compiled).split()))
        self.params.append(dict(compiled.params))
        answer = self.answers.pop(0) if self.answers else None
        return SimpleNamespace(first=lambda: answer, one=lambda: answer)


def database(engine: Engine) -> Database:
    return Database(cast(AsyncEngine, engine))


async def finish(engine: Engine, result: Result) -> bool:
    event = pre_adjudicated(CLAIM.claim_id, RUN, result, NOW)
    return await database(engine).finish(RUN, COPIES, result, NOW, event)


async def test_open_adds_a_run_once_and_without_the_claimant() -> None:
    engine = Engine(None, SimpleNamespace(id=RUN, status="COMPLETED"))
    opened = await database(engine).open(CLAIM, uuid4())
    assert (opened.run_id, opened.finished, engine.commits) == (RUN, True, 1)
    assert engine.sql[0].endswith("ON CONFLICT (claim_id) DO NOTHING")
    assert "claimant_id" not in engine.params[0]["claim"]


async def test_result_and_event_are_saved_in_one_transaction() -> None:
    engine = Engine((RUN,))
    assert await finish(engine, Result(assessment=FACTS))
    save, event = engine.sql
    assert save.startswith("UPDATE runs SET") and "runs.status IS NULL" in save
    assert event.startswith("INSERT INTO outbox")
    assert (engine.params[1]["topic"], engine.params[1]["key"]) == ("claim.pre-adjudicated.v1", str(CLAIM.claim_id))
    assert engine.commits == 1


async def test_a_run_finished_before_sends_nothing() -> None:
    engine = Engine(None)
    assert not await finish(engine, Result("AGENT_UNAVAILABLE"))
    assert len(engine.sql) == 1


def test_the_migration_makes_the_same_table() -> None:
    migration = re.sub(r"\s+", " ", MIGRATION.read_text("utf-8")).replace('" "', "")
    assert [c.name for c in runs.columns if f'sa.Column("{c.name}"' not in migration] == []
    checks = [c for c in runs.constraints if isinstance(c, CheckConstraint)]
    assert len(checks) == 3
    assert [c.name for c in checks if f'"{c.sqltext}"' not in migration or str(c.name) not in migration] == []
