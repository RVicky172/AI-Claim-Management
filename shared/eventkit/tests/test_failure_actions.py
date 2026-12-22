"""Requests of an admin (044): carried out once, by the service that failed, and always answered."""

import json
from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from eventkit.events import Event, PermanentError
from eventkit.failure_actions import REQUESTED, FailureActions
from eventkit.failures import CHANGED

from .recording import AT, Engine, row

EXAMPLE = Path(__file__).resolve().parents[2] / f"contracts/events/examples/{REQUESTED}.json"
FIRST = [("event",)]  # the event was not processed before


def request(**changes: Any) -> Event:
    event = Event.parse(EXAMPLE.read_bytes())
    return event.model_copy(update={"data": event.data | changes})


async def handle(engine: Engine, event: Event) -> None:
    owned = ["adjudicator", "ai-results"]
    await FailureActions(cast(AsyncEngine, engine), "adjudicator-actions", owned).handle(event)


def reported(engine: Engine) -> list[str]:
    return [e["data"]["status"] for e in engine.sent(CHANGED)]


async def test_a_replay_gives_fresh_attempts_and_says_who_and_why() -> None:
    engine = Engine(FIRST, [row()], [row(status="WAITING", next_attempt_at=AT)])
    await handle(engine, request())
    assert "FOR UPDATE" in engine.sql[1]
    values = engine.params[2]
    assert (values["status"], values["retries"]) == ("WAITING", 0)
    assert (values["handled_by"], values["note"]) == ("sample-admin-001", "Fixed in the new version")
    assert (reported(engine), engine.committed) == (["WAITING"], 1)


@pytest.mark.parametrize("status", ["DEAD", "WAITING"])
async def test_a_discard_ends_it(status: str) -> None:
    engine = Engine(FIRST, [row(status=status)], [row(status="DISCARDED")])
    await handle(engine, request(action="DISCARD"))
    assert (engine.params[2]["status"], reported(engine)) == ("DISCARDED", ["DISCARDED"])


@pytest.mark.parametrize(
    ("action", "status"),
    [("REPLAY", "WAITING"), ("REPLAY", "RESOLVED"), ("REPLAY", "DISCARDED"), ("DISCARD", "RESOLVED")],
)
async def test_too_late_changes_nothing_but_is_answered(action: str, status: str) -> None:
    engine = Engine(FIRST, [row(status=status)], [row(status=status)])
    await handle(engine, request(action=action))
    assert set(engine.params[2]) == {"id_1"}  # only the time of the report
    assert reported(engine) == [status]


async def test_the_same_request_twice_does_nothing_the_second_time() -> None:
    engine = Engine([])
    await handle(engine, request())
    assert (len(engine.sql), reported(engine)) == (1, [])


async def test_requests_for_other_services_are_skipped() -> None:
    engine = Engine()
    await handle(engine, request(consumer_group="data-uploader"))
    assert engine.sql == []


@pytest.mark.parametrize("found", [[], [row(consumer_group="ai-results")]])
async def test_an_unknown_failure_is_an_error_somebody_sees(found: list[Any]) -> None:
    engine = Engine(FIRST, found)
    with pytest.raises(PermanentError, match="No such"):
        await handle(engine, request())
    assert engine.committed == 0


@pytest.mark.parametrize("change", [{"action": "EDIT"}, {"note": ""}, {"note": "x" * 501}, {"failure_id": "secret"}])
async def test_a_wrong_request_is_refused_without_repeating_its_values(change: dict[str, Any]) -> None:
    with pytest.raises(PermanentError) as caught:
        await handle(Engine(), request(**change))
    assert str(caught.value) == f"Wrong fields: {next(iter(change))}"


async def test_another_kind_of_event_is_refused() -> None:
    with pytest.raises(PermanentError, match="Not failed-event"):
        await handle(Engine(), Event.new("t", json.loads(EXAMPLE.read_text(encoding="utf-8"))["data"]))
