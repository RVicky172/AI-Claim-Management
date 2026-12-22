"""Which changes of failed events are reported for the admin page (044). Real PostgreSQL and Kafka: integration/."""

import json
from pathlib import Path
from typing import Any, cast

import jsonschema
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from eventkit import failures
from eventkit.failures import CHANGED, LIST_GROUP, FailedEventRetrier, Source
from eventkit.handling import Result
from eventkit.settings import Settings

from .recording import AT, FAILURE, Engine, row

EVENTS = Path(__file__).resolve().parents[2] / "contracts/events"
SCHEMA = json.loads((EVENTS / f"{CHANGED}.schema.json").read_text(encoding="utf-8"))
KAFKA = Settings("127.0.0.1:1")
DEAD_LETTER = "claims.dead-letter.v1"


def engine(*answers: list[Any]) -> tuple[Engine, AsyncEngine]:
    recording = Engine(*answers)
    return recording, cast(AsyncEngine, recording)


async def store(recording: AsyncEngine, dead: bool, group: str = "adjudicator") -> None:
    source = Source(group, "claim.submitted.v1", 0, 7, AT, b"claim-1", b"{}", [])
    await failures.store_failure(
        recording, KAFKA, source, ValueError("x"), attempts=1, dead=dead, dead_letter_topic=DEAD_LETTER
    )


async def record(recording: AsyncEngine, before: Any, result: Result, error: Exception | None = None) -> None:
    async def nothing(_: Any) -> None: ...

    await FailedEventRetrier(recording, KAFKA, "adjudicator", nothing, DEAD_LETTER)._record(before, result, error)


async def test_a_dead_event_is_reported_completely_but_without_its_content() -> None:
    recording, database = engine([row()])
    await store(database, dead=True)
    (event,) = recording.sent(CHANGED)
    jsonschema.validate(event, SCHEMA, format_checker=jsonschema.FormatChecker())
    data = event["data"]
    assert (data["failure_id"], data["status"], data["key"]) == (str(FAILURE), "DEAD", "claim-1")
    assert data["error"] == {"type": "PermanentError", "message": "unknown claim type"}
    assert "Sample Medical Clinic" not in json.dumps(event)
    assert recording.params[-1]["key"] == str(FAILURE)  # all reports about one failure stay in order
    assert (len(recording.sent(DEAD_LETTER)), recording.committed) == (1, 1)


async def test_an_event_that_will_be_tried_again_is_not_reported() -> None:
    recording, database = engine([row(status="WAITING", next_attempt_at=AT)])
    await store(database, dead=False)
    assert recording.sent(CHANGED) == []
    recording, database = engine([row(status="RESOLVED")])
    await record(database, row(status="WAITING", next_attempt_at=AT), Result.DONE)
    assert recording.sent(CHANGED) == []


async def test_a_failure_while_saving_reports_is_never_reported() -> None:
    recording, database = engine([row(consumer_group=LIST_GROUP)])
    await store(database, dead=True, group=LIST_GROUP)
    assert (recording.sent(CHANGED), len(recording.sent(DEAD_LETTER))) == ([], 1)


@pytest.mark.parametrize(
    ("result", "error", "after"),
    [
        (Result.DONE, None, "RESOLVED"),
        (Result.FAILED, ValueError("again"), "WAITING"),
        (Result.PERMANENT, ValueError("again"), "DEAD"),
    ],
)
async def test_every_attempt_after_a_replay_is_reported(result: Result, error: Exception | None, after: str) -> None:
    replayed = {"handled_by": "admin-1", "note": "fixed", "next_attempt_at": AT}
    recording, database = engine([row(status=after, **replayed)])
    await record(database, row(status="WAITING", **replayed), result, error)
    assert [e["data"]["status"] for e in recording.sent(CHANGED)] == [after]
    assert recording.params[0]["status"] == after


async def test_waiting_for_a_dependency_is_not_an_attempt() -> None:
    before = row(status="WAITING", handled_by="admin-1", next_attempt_at=AT)
    recording, database = engine([before])
    await record(database, before, Result.UNAVAILABLE, ValueError("down"))
    assert recording.sent(CHANGED) == []


async def test_the_commands_report_too() -> None:
    rows = [row(status="WAITING", next_attempt_at=AT, handled_by="Alex Sample", note="fixed")] * 2
    recording, database = engine(rows)
    assert await failures.replay(database, None, "Alex Sample", "fixed") == 2
    assert [e["data"]["handled_by"] for e in recording.sent(CHANGED)] == ["Alex Sample"] * 2
    assert "clock_timestamp()" in recording.sql[0]  # the later change has the later time
    recording, database = engine([row(status="DISCARDED")])
    assert await failures.discard(database, FAILURE, "Alex Sample", "test data") == 1
    assert [e["data"]["status"] for e in recording.sent(CHANGED)] == ["DISCARDED"]
    assert recording.committed == 1


async def test_nothing_found_reports_nothing() -> None:
    recording, database = engine([])
    assert await failures.discard(database, FAILURE, "Alex Sample", "x") == 0
    assert recording.sent(CHANGED) == []
