"""Handling one claim, with a store in memory and a pretended AI pre-adjudication.

The SQL itself is checked by hand and in 045.
"""

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from eventkit.events import DependencyUnavailable, Event, PermanentError
from eventkit.logs import setup_logging

from adjudicator.adjudication import Adjudication, Conclude, Saved
from adjudicator.messages import ADJUDICATED, SUBMITTED, Claim
from adjudicator.rules import Decision, Limits, Outcome, Reason
from tests.conftest import CLAIM, FACTS, event_schema
from tests.conftest import SUBMITTED as EXAMPLE

ADJUDICATED_SCHEMA = event_schema("claim.adjudicated.v1")
NOW = datetime(2026, 12, 21, 9, 30, tzinfo=UTC)


class Memory:
    """Behaves like database.py: facts are kept once, an outcome only once, outcome and event together."""

    def __init__(self) -> None:
        self.facts: dict[UUID, dict[str, Any]] = {}
        self.decided: dict[UUID, Decision] = {}
        self.events: list[Event] = []
        self.steps: list[str] = []
        self.crash_before_finish = False

    async def open(self, claim_id: UUID, event_id: UUID) -> Saved:
        self.steps.append("open")
        return Saved(claim_id in self.decided, json.loads(json.dumps(self.facts.get(claim_id))))

    async def keep_facts(self, claim_id: UUID, facts: dict[str, Any]) -> None:
        self.steps.append("keep_facts")
        self.facts.setdefault(claim_id, json.loads(json.dumps(facts)))

    async def finish(self, claim: Claim, conclude: Conclude) -> Decision | None:
        self.steps.append("finish")
        if self.crash_before_finish:
            raise ConnectionError("the service stopped")
        if claim.claim_id in self.decided:
            return None
        decision, event = conclude(self.facts.get(claim.claim_id), uuid4())
        self.decided[claim.claim_id] = decision
        self.events.append(event)
        return decision


class FakePreAdjudication:
    def __init__(self, *answers: dict[str, Any] | None | Exception) -> None:
        self.answers, self.asked = list(answers), 0

    async def ask(self, claim: Claim) -> dict[str, Any] | None:
        self.asked += 1
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class NeverAsk:
    async def ask(self, claim: Claim) -> dict[str, Any] | None:
        pytest.fail("the AI pre-adjudication service was asked")


def submitted(days_ago: int = 14, **change: Any) -> Event:
    day = CLAIM.submitted_at.date() - timedelta(days=days_ago)
    return Event.new(SUBMITTED, {**EXAMPLE["data"], "service_date": day.isoformat(), **change})


def handler(store: Memory, pre_adjudication: Any) -> Callable[[Event], Any]:
    return Adjudication(store, pre_adjudication, Limits(), now=lambda: NOW).handle


async def test_a_clear_claim_is_approved_with_the_facts_as_received() -> None:
    store, received = Memory(), {**FACTS, "unknown": {"kept": True}}
    pre_adjudication = FakePreAdjudication(received)
    await handler(store, pre_adjudication)(submitted())
    assert store.steps == ["open", "keep_facts", "finish"]
    assert store.facts[CLAIM.claim_id] == received
    (event,) = store.events
    assert ADJUDICATED_SCHEMA.is_valid(event.payload())
    assert event.event_type == ADJUDICATED
    assert (event.data["outcome"], event.data["reason_codes"]) == ("APPROVED", ["ALL_CHECKS_PASSED"])
    assert event.data["approved_amount_cents"] == CLAIM.amount_cents
    assert event.data["assessment"] == received
    assert event.data["decided_at"] == "2026-12-21T09:30:00Z"


async def test_a_claim_too_old_never_reaches_ai_pre_adjudication() -> None:
    store = Memory()
    await handler(store, NeverAsk())(submitted(days_ago=181))
    assert store.steps == ["open", "finish"]
    (event,) = store.events
    assert (event.data["outcome"], event.data["reason_codes"]) == ("REJECTED", ["SERVICE_DATE_TOO_OLD"])
    assert event.data["assessment"] is None
    assert ADJUDICATED_SCHEMA.is_valid(event.payload())


async def test_without_a_usable_answer_a_person_decides() -> None:
    store = Memory()
    await handler(store, FakePreAdjudication(None))(submitted())
    assert store.steps == ["open", "finish"]
    assert store.facts == {}
    assert store.decided[CLAIM.claim_id] == Decision(Outcome.NEEDS_REVIEW, Reason.ASSESSMENT_UNAVAILABLE)
    assert store.events[0].data["assessment"] is None


@pytest.mark.parametrize("again", ["same event", "another event"])
async def test_a_decided_claim_is_left_alone(again: str) -> None:
    store, pre_adjudication = Memory(), FakePreAdjudication(FACTS)
    first = submitted()
    await handler(store, pre_adjudication)(first)
    await handler(store, NeverAsk())(first if again == "same event" else submitted())
    assert (pre_adjudication.asked, len(store.events)) == (1, 1)
    assert store.steps[3:] == ["open"]


async def test_saved_facts_are_used_after_a_stop() -> None:
    store, event = Memory(), submitted()
    store.crash_before_finish = True
    with pytest.raises(ConnectionError):
        await handler(store, FakePreAdjudication(FACTS))(event)
    store.crash_before_finish = False
    await handler(store, NeverAsk())(event)
    assert store.events[0].data["assessment"] == FACTS
    assert store.decided[CLAIM.claim_id].reason is Reason.ALL_CHECKS_PASSED


async def test_the_saved_facts_decide_when_another_instance_was_first() -> None:
    """The other instance saved its facts between our open and keep_facts; ours are not kept or used."""
    store = Memory()
    theirs, ours = {**FACTS, "confidence": 0.5}, FACTS
    real_open = store.open

    async def open_while_another_saves(claim_id: UUID, event_id: UUID) -> Saved:
        saved = await real_open(claim_id, event_id)
        store.facts[claim_id] = theirs
        return saved

    store.open = open_while_another_saves  # type: ignore[method-assign]
    await handler(store, FakePreAdjudication(ours))(submitted())
    assert store.facts[CLAIM.claim_id] == theirs
    assert store.decided[CLAIM.claim_id].reason is Reason.LOW_CONFIDENCE
    assert store.events[0].data["assessment"] == theirs


async def test_a_wrong_setup_decides_nothing() -> None:
    store = Memory()
    with pytest.raises(DependencyUnavailable):
        await handler(store, FakePreAdjudication(DependencyUnavailable("HTTP 403")))(submitted())
    assert (store.decided, store.events, store.steps) == ({}, [], ["open"])


@pytest.mark.parametrize(
    "event",
    [
        Event.new(SUBMITTED, {**EXAMPLE["data"], "amount_cents": 0}),
        Event.new(ADJUDICATED, EXAMPLE["data"]),
    ],
)
async def test_an_event_that_breaks_the_contract_is_dead(event: Event) -> None:
    store = Memory()
    with pytest.raises(PermanentError):
        await handler(store, NeverAsk())(event)
    assert store.steps == []


async def test_logs_say_what_happened_and_nothing_private(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("adjudicator", logging.DEBUG)  # inside the test: pytest resets logging after the setup phase
    marker = "MARKER"
    item = {"description": marker, "amount_cents": 18000}
    facts = {**FACTS, "provider_name": f"Other {marker}", "notes": marker, "line_items": [item]}
    event = submitted(provider_name=f"{marker} Clinic", claimant_id=marker)
    store = Memory()
    await handler(store, FakePreAdjudication(facts))(event)
    await handler(store, NeverAsk())(event)
    with pytest.raises(PermanentError):
        await handler(Memory(), NeverAsk())(submitted(provider_name=marker * 50))
    output = capsys.readouterr().out
    assert marker not in output
    assert "gs://" not in output
    lines = [json.loads(line) for line in output.splitlines()]
    (decided,) = [line for line in lines if line["message"] == "claim_decided"]
    assert decided["claim_id"] == str(CLAIM.claim_id)
    assert (decided["outcome"], decided["reason_code"]) == ("NEEDS_REVIEW", "DETAILS_MISMATCH")
    assert decided["duration_ms"] >= 0
    (again,) = [line for line in lines if line["message"] == "claim_already_decided"]
    assert again["claim_id"] == str(CLAIM.claim_id)
