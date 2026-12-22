"""Joining the two events of a claim, with a store in memory. The SQL itself is checked by hand and in 045."""

import json
import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import permutations
from typing import Any
from uuid import UUID, uuid4

import pytest
from eventkit.events import Event, PermanentError
from eventkit.logs import setup_logging

from adjudicator.adjudication import Adjudication, Conclude, Known, State
from adjudicator.messages import ADJUDICATED, PRE_ADJUDICATED, SUBMITTED, Claim, Report
from adjudicator.rules import Decision, Limits, Outcome, Reason
from tests.conftest import CLAIM, FACTS, event_schema
from tests.conftest import SUBMITTED as EXAMPLE

ADJUDICATED_SCHEMA = event_schema("claim.adjudicated.v1")
NOW = datetime(2026, 12, 21, 9, 30, tzinfo=UTC)


class Memory:
    """Behaves like database.py: each part is kept once, an outcome only once, outcome and event together."""

    def __init__(self) -> None:
        self.rows: dict[UUID, Known] = {}
        self.decided: dict[UUID, Decision] = {}
        self.events: list[Event] = []
        self.crash = False

    async def keep_claim(self, claim: Claim, event_id: UUID, conclude: Conclude) -> Decision | State:
        return self._keep(claim.claim_id, conclude, lambda k: replace(k, claim=k.claim or claim))

    async def keep_report(self, report: Report, event_id: UUID, conclude: Conclude) -> Decision | State:
        def add(known: Known) -> Known:
            return known if known.reported else replace(known, reported=True, facts=report.assessment)

        return self._keep(report.claim_id, conclude, add)

    def _keep(self, claim_id: UUID, conclude: Conclude, add: Callable[[Known], Known]) -> Decision | State:
        if claim_id in self.decided:
            return State.DECIDED_BEFORE
        known = add(self.rows.get(claim_id, Known(uuid4(), None, False, None)))
        concluded = conclude(known)
        if self.crash:
            raise ConnectionError("the service stopped")
        self.rows[claim_id] = known
        if concluded is None:
            return State.WAITING
        self.decided[claim_id] = concluded[0]
        self.events.append(concluded[1])
        return concluded[0]


def submitted(days_ago: int = 14, **change: Any) -> Event:
    day = CLAIM.submitted_at.date() - timedelta(days=days_ago)
    return Event.new(SUBMITTED, {**EXAMPLE["data"], "service_date": day.isoformat(), **change})


def reported(facts: dict[str, Any] | None = FACTS, **change: Any) -> Event:
    data = {
        "claim_id": str(CLAIM.claim_id),
        "run_id": str(uuid4()),
        "status": "UNAVAILABLE" if facts is None else "COMPLETED",
        "failure_code": "AGENT_UNAVAILABLE" if facts is None else None,
        "assessment": facts,
        "completed_at": "2026-12-20T10:15:40Z",
    }
    return Event.new(PRE_ADJUDICATED, {**data, **change})


async def handle(store: Memory, *events: Event) -> None:
    adjudication = Adjudication(store, Limits(), now=lambda: NOW)
    for event in events:
        await (adjudication.reported if event.event_type == PRE_ADJUDICATED else adjudication.submitted)(event)


@pytest.mark.parametrize("order", [1, -1], ids=["claim first", "report first"])
async def test_a_claim_is_decided_when_both_events_are_here(order: int) -> None:
    store, received = Memory(), {**FACTS, "unknown": {"kept": True}}
    first, second = [submitted(), reported(received)][::order]
    await handle(store, first)
    assert (store.decided, store.events) == ({}, [])
    await handle(store, second)
    [event] = store.events
    assert ADJUDICATED_SCHEMA.is_valid(event.payload())
    assert event.event_type == ADJUDICATED
    assert (event.data["outcome"], event.data["reason_codes"]) == ("APPROVED", ["ALL_CHECKS_PASSED"])
    assert event.data["approved_amount_cents"] == CLAIM.amount_cents
    assert event.data["assessment"] == received
    assert event.data["decided_at"] == "2026-12-21T09:30:00Z"


async def test_every_order_with_repeats_gives_one_outcome() -> None:
    claim, report = submitted(), reported()
    for order in permutations([claim, claim, report, report]):
        store = Memory()
        await handle(store, *order)
        assert (len(store.events), store.decided[CLAIM.claim_id].outcome) == (1, Outcome.APPROVED)


async def test_a_claim_too_old_does_not_wait_for_the_ai() -> None:
    store = Memory()
    await handle(store, submitted(days_ago=181))
    [event] = store.events
    assert (event.data["outcome"], event.data["reason_codes"]) == ("REJECTED", ["SERVICE_DATE_TOO_OLD"])
    assert event.data["assessment"] is None
    assert ADJUDICATED_SCHEMA.is_valid(event.payload())
    await handle(store, reported())  # the late report changes nothing
    assert len(store.events) == 1


async def test_without_usable_facts_a_person_decides() -> None:
    store = Memory()
    await handle(store, submitted(), reported(None))
    assert store.decided[CLAIM.claim_id] == Decision(Outcome.NEEDS_REVIEW, Reason.ASSESSMENT_UNAVAILABLE)
    assert store.events[0].data["assessment"] is None


async def test_the_first_report_counts() -> None:
    store = Memory()
    await handle(store, reported({**FACTS, "confidence": 0.5}), reported(FACTS), submitted())
    assert store.decided[CLAIM.claim_id].reason is Reason.LOW_CONFIDENCE


async def test_the_amount_comes_from_the_claim_never_from_the_ai() -> None:
    """A report cannot smuggle in another amount, provider or date to be paid."""
    store = Memory()
    await handle(store, submitted(), reported(amount_cents=999_999, claim={"amount_cents": 999_999}))
    assert store.events[0].data["approved_amount_cents"] == CLAIM.amount_cents


async def test_a_stop_before_saving_loses_nothing() -> None:
    store, claim, report = Memory(), submitted(), reported()
    await handle(store, claim)
    store.crash = True
    with pytest.raises(ConnectionError):
        await handle(store, report)
    store.crash = False
    await handle(store, report)
    assert len(store.events) == 1


@pytest.mark.parametrize("event", [submitted(amount_cents=0), reported(status="DONE")])
async def test_an_event_that_breaks_the_contract_is_dead(event: Event) -> None:
    store = Memory()
    with pytest.raises(PermanentError):
        await handle(store, event)
    assert store.rows == {}


async def test_an_event_of_another_type_is_dead() -> None:
    adjudication = Adjudication(Memory(), Limits())
    with pytest.raises(PermanentError):
        await adjudication.submitted(reported())
    with pytest.raises(PermanentError):
        await adjudication.reported(submitted())


async def test_logs_say_what_happened_and_nothing_private(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("adjudicator", logging.DEBUG)  # inside the test: pytest resets logging after the setup phase
    marker = "MARKER"
    item = {"description": marker, "amount_cents": 18000}
    facts = {**FACTS, "provider_name": f"Other {marker}", "notes": marker, "line_items": [item]}
    store, claim = Memory(), submitted(provider_name=f"{marker} Clinic", claimant_id=marker)
    await handle(store, claim, reported(facts), claim)
    with pytest.raises(PermanentError):
        await handle(Memory(), submitted(provider_name=marker * 50))
    output = capsys.readouterr().out
    assert marker not in output and "gs://" not in output
    lines = [json.loads(line) for line in output.splitlines()]
    assert [line["message"] for line in lines] == ["claim_waiting", "claim_decided", "claim_already_decided"]
    assert {line["claim_id"] for line in lines} == {str(CLAIM.claim_id)}
    assert (lines[1]["outcome"], lines[1]["reason_code"]) == ("NEEDS_REVIEW", "DETAILS_MISMATCH")
