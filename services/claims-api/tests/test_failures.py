"""Failed events on the admin page (044). The SQL as PostgreSQL gets it, answers from a script."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import pytest
from eventkit.events import Event, PermanentError
from eventkit.failure_actions import REQUESTED
from eventkit.failures import CHANGED
from jsonschema import Draft202012Validator
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine

from claims_api import failures
from claims_api.auth import Caller, Role
from claims_api.claims import make_cursor
from claims_api.errors import Problem
from claims_api.failures import FailureAction, FailureReports

from .test_database import Engine
from .test_reviews import fits

EVENTS = Path(__file__).resolve().parents[3] / "shared/contracts/events"
EXAMPLE = Event.parse((EVENTS / f"examples/{CHANGED}.json").read_bytes())
FAILURE, CLAIM = UUID("5e0a7c1d-2b3f-4a6e-9c8d-1f2e3d4c5b6a"), UUID("7b1c2f9e-4f5d-4c43-8f0a-0c6a0c1d2e3f")
AT = datetime(2026, 12, 20, 12, 5, tzinfo=UTC)
ADMIN = Caller("admin-001", Role.ADMIN, frozenset())
INSERT, UPDATE, HISTORY = "INSERT INTO failure_reports", "UPDATE failure_reports", "INSERT INTO failure_history"


def row(**changes: Any) -> SimpleNamespace:
    values = {
        "id": FAILURE,
        "consumer_group": "adjudicator",
        "source_topic": "claim.submitted.v1",
        "claim_id": CLAIM,
        "status": "DEAD",
        "error_type": "PermanentError",
        "error_message": "unknown claim type",
        "attempts": 1,
        "failed_at": AT,
        "changed_at": AT,
        "next_attempt_at": None,
        "requested_action": None,
    }
    return SimpleNamespace(**values | changes)


def entry(event: str, **changes: Any) -> SimpleNamespace:
    return SimpleNamespace(**{"event": event, "at": AT, "by": None, "note": None, "error_type": None} | changes)


async def report(engine: Engine, **changes: Any) -> None:
    changes = {"changed_at": (AT + timedelta(minutes=1)).isoformat()} | changes
    event = EXAMPLE.model_copy(update={"data": EXAMPLE.data | changes})
    await FailureReports(cast(AsyncEngine, engine)).handle(event)


def did(engine: Engine, start: str) -> list[dict[str, Any]]:
    return [p for sql, p in zip(engine.sql, engine.params, strict=True) if sql.startswith(start)]


# What services report


async def test_a_new_failure_is_kept_with_its_claim() -> None:
    engine = Engine(None)
    await report(engine)
    (saved,), (history,) = did(engine, INSERT), did(engine, HISTORY)
    assert (saved["id"], saved["claim_id"], saved["status"]) == (FAILURE, CLAIM, "DEAD")
    assert (history["event"], history["error_type"], history["by"]) == ("FAILED", "PermanentError", None)
    assert engine.committed


@pytest.mark.parametrize(
    "changes",
    [{"key": "not an id"}, {"key": None}, {"source_topic": "failed-event.action-requested.v1", "key": str(FAILURE)}],
)
async def test_no_claim_is_invented(changes: dict[str, Any]) -> None:
    engine = Engine(None)
    await report(engine, **changes)
    assert did(engine, INSERT)[0]["claim_id"] is None


@pytest.mark.parametrize(
    ("before", "new", "event"),
    [
        (row(), {"status": "WAITING", "handled_by": "admin-001", "note": "fixed"}, "REPLAYED"),
        (row(status="WAITING"), {"status": "WAITING", "attempts": 2}, "TRIED_AGAIN"),
        (row(status="WAITING"), {"status": "RESOLVED", "attempts": 2}, "SOLVED"),
        (row(status="WAITING"), {"status": "DEAD", "attempts": 2}, "FAILED"),
        (row(), {"status": "DISCARDED", "handled_by": "admin-001", "note": "test"}, "DISCARDED"),
        (row(requested_action="REPLAY"), {}, None),
    ],
)
async def test_each_report_updates_the_state_and_adds_to_the_history(
    before: Any, new: dict[str, Any], event: str | None
) -> None:
    engine = Engine(before)
    await report(engine, **new)
    assert "FOR UPDATE" in engine.sql[0]
    (saved,) = did(engine, UPDATE)
    assert (saved["status"], saved["requested_action"]) == (new.get("status", "DEAD"), None)
    history = did(engine, HISTORY)
    assert [h["event"] for h in history] == ([event] if event else [])
    if event in ("REPLAYED", "DISCARDED"):
        assert (history[0]["by"], history[0]["note"]) == (new["handled_by"], new["note"])


@pytest.mark.parametrize("minutes", [0, -1])
async def test_a_repeated_or_overtaken_report_changes_nothing(minutes: int) -> None:
    engine = Engine(row())
    await report(engine, status="WAITING", changed_at=(AT + timedelta(minutes=minutes)).isoformat())
    assert len(engine.sql) == 1


async def test_a_report_of_the_wrong_form_is_dead_without_repeating_its_values() -> None:
    with pytest.raises(PermanentError) as caught:
        await report(Engine(), status="LOST", failure_id="secret")
    assert str(caught.value) == "Wrong fields: failure_id, status"
    with pytest.raises(PermanentError, match="Not failed-event"):
        await FailureReports(cast(AsyncEngine, Engine())).handle(Event.new("t", {}))


# The page


@pytest.mark.parametrize(
    ("status", "requested", "state"),
    [
        ("DEAD", None, "OPEN"),
        ("DEAD", "DISCARD", "OPEN"),
        ("DEAD", "REPLAY", "REPLAYED"),
        ("WAITING", None, "REPLAYED"),
        ("RESOLVED", None, "SOLVED"),
        ("DISCARDED", None, "DISCARDED"),
    ],
)
async def test_the_state_on_the_page(status: str, requested: str | None, state: str) -> None:
    engine = Engine(row(status=status, requested_action=requested), [entry("FAILED", error_type="X")])
    details = await failures.read_failure(cast(AsyncEngine, engine), FAILURE)
    assert (details.state, details.requested, details.service) == (state, requested, "adjudicator")
    fits("FailureDetails", details.model_dump(mode="json"))


async def test_one_failure_shows_the_error_and_who_did_what() -> None:
    history = [
        entry("FAILED", error_type="X"),
        entry("REPLAYED", by="admin-001", note="fixed"),
        entry("DISCARDED", by="Al"),
    ]
    details = await failures.read_failure(cast(AsyncEngine, Engine(row(), history)), FAILURE)
    assert (details.error_message, details.claim_id) == ("unknown claim type", CLAIM)
    assert details.people() == {"admin-001", "Al"}
    named = details.with_names({"admin-001": "admin@example.com"})
    assert [h.by for h in named.history] == [None, "admin@example.com", "Al"]  # "Al" used the command
    with pytest.raises(Problem) as caught:
        await failures.read_failure(cast(AsyncEngine, Engine(None)), FAILURE)
    assert caught.value.status == 404


async def test_the_list_is_newest_first_filtered_and_paged() -> None:
    rows = [row(), row(id=UUID(int=2), consumer_group="unknown", claim_id=None), row(id=UUID(int=3))]
    engine = Engine(rows)
    cursor = make_cursor(AT, FAILURE)
    page = await failures.list_failures(cast(AsyncEngine, engine), "adjudicator", "OPEN", CLAIM, 2, cursor)
    (sql,), (params,) = engine.sql, engine.params
    assert "ORDER BY failure_reports.failed_at DESC, failure_reports.id" in sql
    for part in ("consumer_group IN", "claim_id =", "failed_at <=", "IS DISTINCT FROM", "status ="):
        assert part in sql
    assert params["consumer_group_1"] == ["adjudicator", "ai-results", "ai-feedback", "adjudicator-actions"]
    assert params["param_1"] == 3  # one more, to know whether there is another page
    assert ([i.service for i in page.items], page.next_cursor) == (
        ["adjudicator", "unknown"],
        make_cursor(AT, UUID(int=2)),
    )
    fits("FailurePage", page.model_dump(mode="json"))


async def test_without_filters_everything_is_listed() -> None:
    engine = Engine([])
    page = await failures.list_failures(cast(AsyncEngine, engine), None, None, None, 20, None)
    assert ("WHERE" in engine.sql[0], page.items, page.next_cursor) == (False, [], None)


# Asking for a replay


async def ask(engine: Engine, action: str = "REPLAY") -> failures.FailureDetails:
    wanted = FailureAction.model_validate({"action": action, "note": " Fixed "})
    return await failures.request_action(cast(AsyncEngine, engine), ADMIN, FAILURE, wanted, AT)


@pytest.mark.parametrize("action", ["REPLAY", "DISCARD"])
async def test_a_request_is_noted_and_sent_together(action: str) -> None:
    engine = Engine(row(), None, None, None, row(requested_action=action), [entry(f"{action}_REQUESTED")])
    details = await ask(engine, action)
    assert "FOR UPDATE" in engine.sql[0]
    assert did(engine, UPDATE)[0]["requested_action"] == action
    (history,) = did(engine, HISTORY)
    assert (history["event"], history["by"], history["note"]) == (f"{action}_REQUESTED", "admin-001", "Fixed")
    (outbox,) = did(engine, "INSERT INTO outbox")
    schema = json.loads((EVENTS / f"{REQUESTED}.schema.json").read_text(encoding="utf-8"))
    assert list(Draft202012Validator(schema).iter_errors(outbox["payload"])) == []
    assert (outbox["topic"], outbox["key"]) == (REQUESTED, str(FAILURE))
    assert outbox["payload"]["data"]["consumer_group"] == "adjudicator"
    assert (details.requested, engine.committed) == (action, True)


@pytest.mark.parametrize(
    "now",
    [
        row(requested_action="REPLAY"),
        row(requested_action="DISCARD"),
        row(status="WAITING"),
        row(status="RESOLVED"),
        row(status="DISCARDED"),
    ],
)
async def test_only_an_open_failure_and_only_once(now: Any) -> None:
    engine = Engine(now)
    with pytest.raises(Problem) as caught:
        await ask(engine)
    assert (caught.value.status, caught.value.code, len(engine.sql)) == (409, "NOT_OPEN", 1)


async def test_an_unknown_failure_is_not_found() -> None:
    with pytest.raises(Problem) as caught:
        await ask(Engine(None))
    assert caught.value.status == 404


@pytest.mark.parametrize(
    "wrong",
    [
        {"action": "REPLAY"},
        {"action": "REPLAY", "note": "  "},
        {"action": "REPLAY", "note": "x" * 501},
        {"action": "REPLAY", "note": "a\x00b"},
        {"action": "EDIT", "note": "x"},
    ],
)
def test_a_note_is_required(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        FailureAction.model_validate(wrong)
