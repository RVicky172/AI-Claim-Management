"""A database that records each statement as PostgreSQL would get it, and answers from a script."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from sqlalchemy.dialects import postgresql

FAILURE = UUID("5e0a7c1d-2b3f-4a6e-9c8d-1f2e3d4c5b6a")
AT = datetime(2026, 12, 22, 10, 0, tzinfo=UTC)


def row(**changes: Any) -> SimpleNamespace:
    """A row of failed_events."""
    values = {
        "id": FAILURE,
        "consumer_group": "adjudicator",
        "topic": "claim.submitted.v1",
        "partition": 0,
        "offset": 7,
        "key": b"claim-1",
        "payload": b'{"provider_name": "Sample Medical Clinic"}',
        "headers": [],
        "error_type": "PermanentError",
        "error_message": "unknown claim type",
        "attempts": 1,
        "retries": 0,
        "status": "DEAD",
        "next_attempt_at": None,
        "first_failed_at": AT,
        "updated_at": AT,
        "handled_by": None,
        "note": None,
    }
    return SimpleNamespace(**values | changes)


class Answer:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def first(self) -> Any:
        return self._rows[0] if self._rows else None

    def one(self) -> Any:
        (only,) = self._rows
        return only

    def all(self) -> list[Any]:
        return self._rows


class Engine:
    def __init__(self, *answers: list[Any]) -> None:
        self.answers, self.sql, self.params = list(answers), list[str](), list[dict[str, Any]]()
        self.committed = 0

    @asynccontextmanager
    async def begin(self) -> AsyncIterator["Engine"]:
        yield self
        self.committed += 1

    async def execute(self, statement: Any) -> Answer:
        dialect: Any = postgresql.dialect  # its constructor has no types
        compiled = statement.compile(dialect=dialect())
        self.sql.append(" ".join(str(compiled).split()))
        self.params.append(dict(compiled.params))
        if self.sql[-1].startswith("INSERT INTO outbox"):
            return Answer([])
        return Answer(self.answers.pop(0) if self.answers else [])

    def sent(self, topic: str) -> list[dict[str, Any]]:
        """What was added to the outbox for this topic."""
        return [
            p["payload"]
            for s, p in zip(self.sql, self.params, strict=True)
            if "INTO outbox" in s and p["topic"] == topic
        ]
