"""The handler of claim.reviewed.v1 (023), with a store in memory."""

import json
from typing import Any

import pytest
from eventkit.events import Event, PermanentError
from eventkit.logs import setup_logging

from adjudicator.feedback import Feedback, Kept
from adjudicator.messages import Reviewed
from tests.conftest import CONTRACTS

EXAMPLE = json.loads((CONTRACTS / "events/examples/claim.reviewed.v1.json").read_text("utf-8"))
MARKER = "Marker4821"


class MemoryStore:
    def __init__(self, known: bool = True) -> None:
        self.known, self.rows, self.events = known, dict[str, Reviewed](), set[str]()

    async def keep(self, event: Event, reviewed: Reviewed) -> Kept:
        if str(event.event_id) in self.events:
            return Kept.REPEATED
        if not self.known:
            raise PermanentError("No adjudication for this claim")
        self.events.add(str(event.event_id))
        self.rows.setdefault(str(reviewed.claim_id), reviewed)
        return Kept.SAVED


def event(**change: Any) -> Event:
    return Event.model_validate({**EXAMPLE, "data": {**EXAMPLE["data"], **change}})


def logged(out: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in out.splitlines()]


async def test_feedback_is_kept_once(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("adjudicator")
    store, same = MemoryStore(), event()
    await Feedback(store).handle(same)
    await Feedback(store).handle(same)
    assert list(store.rows) == [EXAMPLE["data"]["claim_id"]]
    lines = logged(capsys.readouterr().out)
    assert [line["message"] for line in lines] == ["feedback_saved", "event_already_processed"]
    assert lines[0]["verdict"] == "PARTLY_CORRECT"
    assert (lines[0]["claim_id"], lines[0]["review_id"]) == (EXAMPLE["data"]["claim_id"], EXAMPLE["data"]["review_id"])


async def test_a_review_without_feedback_is_kept(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("adjudicator")
    store = MemoryStore()
    await Feedback(store).handle(event(ai_feedback=None))
    assert store.rows[EXAMPLE["data"]["claim_id"]].ai_feedback is None
    assert logged(capsys.readouterr().out)[0]["verdict"] is None


async def test_a_claim_never_decided_here_is_dead() -> None:
    with pytest.raises(PermanentError):
        await Feedback(MemoryStore(known=False)).handle(event())


async def test_a_wrong_event_is_dead_and_names_no_value() -> None:
    with pytest.raises(PermanentError) as caught:
        await Feedback(MemoryStore()).handle(event(outcome=f"MAYBE {MARKER}"))
    assert MARKER not in str(caught.value)
    with pytest.raises(PermanentError):
        await Feedback(MemoryStore()).handle(Event.new("claim.adjudicated.v1", EXAMPLE["data"]))


async def test_the_log_holds_ids_and_verdict_only(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("adjudicator")
    feedback = {
        "verdict": "INCORRECT",
        "corrections": [{"field": "provider_name", "correct_value": f"Clinic {MARKER}"}],
        "comment": f"Comment {MARKER}",
    }
    await Feedback(MemoryStore()).handle(
        event(ai_feedback=feedback, adjudicator_id=f"staff-{MARKER}", approved_amount_cents=123457)
    )
    [line] = logged(capsys.readouterr().out)
    text = json.dumps(line)
    for secret in (MARKER, "123457"):
        assert secret not in text
