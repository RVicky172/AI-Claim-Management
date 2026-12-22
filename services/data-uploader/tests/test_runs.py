"""Handling one claim, with a store in memory, pretended storage and a pretended agent."""

import json
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from eventkit.events import DependencyUnavailable, Event, PermanentError
from eventkit.logs import setup_logging

from data_uploader.copies import DocumentMissing
from data_uploader.messages import SUBMITTED, Claim, Document, Result
from data_uploader.runs import Opened, Runs
from tests.conftest import ANSWER, CLAIM, COPIES, FACTS, event_schema
from tests.conftest import SUBMITTED as EXAMPLE

SCHEMA = event_schema("claim.pre-adjudicated.v1")
NOW = datetime(2026, 12, 22, 9, 30, tzinfo=UTC)
FOUND = Result(assessment=FACTS, comparison=ANSWER["comparison"], trace=ANSWER["trace"])


class Memory:
    """Behaves like database.py: one run per claim, finished once, result and event together."""

    def __init__(self) -> None:
        self.runs: dict[UUID, UUID] = {}
        self.results: dict[UUID, tuple[list[Document], Result]] = {}
        self.events: list[Event] = []
        self.crash = False

    async def open(self, claim: Claim, event_id: UUID) -> Opened:
        run_id = self.runs.setdefault(claim.claim_id, uuid4())
        return Opened(run_id, run_id in self.results)

    async def finish(self, run_id: UUID, copies: list[Document], result: Result, now: datetime, event: Event) -> bool:
        if self.crash:
            raise ConnectionError("the service stopped")
        if run_id in self.results:
            return False
        self.results[run_id] = copies, result
        self.events.append(event)
        return True


class Steps:
    """Storage and agent. An exception among the answers is raised."""

    def __init__(self, *answers: Result | Exception, copy: Exception | None = None) -> None:
        self.answers, self.copy_error, self.steps = list(answers), copy, list[str]()
        self.asked: list[tuple[Claim, Sequence[Document]]] = []

    async def copy(self, claim_id: UUID, documents: Sequence[Document]) -> list[Document]:
        self.steps.append("copy")
        if self.copy_error:
            raise self.copy_error
        return COPIES

    async def ask(self, claim: Claim, copies: Sequence[Document]) -> Result:
        self.steps.append("ask")
        self.asked.append((claim, copies))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def submitted(**change: Any) -> Event:
    return Event.new(SUBMITTED, {**EXAMPLE["data"], **change})


async def handle(store: Memory, steps: Steps, event: Event) -> None:
    await Runs(store, steps, steps, now=lambda: NOW).handle(event)


async def test_a_claim_is_copied_asked_about_and_reported() -> None:
    store, steps = Memory(), Steps(FOUND)
    await handle(store, steps, submitted())
    assert steps.steps == ["copy", "ask"]
    assert steps.asked == [(CLAIM, COPIES)]  # the agent gets the copies, not the originals
    [event] = store.events
    assert SCHEMA.is_valid(event.payload())
    assert event.data == {
        "claim_id": str(CLAIM.claim_id),
        "run_id": str(store.runs[CLAIM.claim_id]),
        "status": "COMPLETED",
        "failure_code": None,
        "assessment": FACTS,
        "completed_at": "2026-12-22T09:30:00Z",
    }
    assert store.results[store.runs[CLAIM.claim_id]] == (COPIES, FOUND)


@pytest.mark.parametrize("again", ["same event", "another event"])
async def test_a_finished_run_is_left_alone(again: str) -> None:
    store, first = Memory(), submitted()
    await handle(store, Steps(FOUND), first)
    steps = Steps()
    await handle(store, steps, first if again == "same event" else submitted())
    assert (steps.steps, len(store.events)) == ([], 1)


async def test_a_stop_before_saving_repeats_the_run_and_reports_once() -> None:
    store, event = Memory(), submitted()
    store.crash = True
    with pytest.raises(ConnectionError):
        await handle(store, Steps(FOUND), event)
    assert store.events == []
    store.crash = False
    await handle(store, Steps(FOUND), event)
    assert (len(store.runs), len(store.events)) == (1, 1)


async def test_when_another_instance_finishes_first_nothing_is_reported_twice() -> None:
    store, event = Memory(), submitted()

    class Slow(Steps):
        async def ask(self, claim: Claim, copies: Sequence[Document]) -> Result:
            await handle(store, Steps(FOUND), event)
            return Result("AGENT_UNAVAILABLE")

    await handle(store, Slow(), event)
    assert [e.data["status"] for e in store.events] == ["COMPLETED"]


async def test_without_a_usable_answer_the_reason_is_reported() -> None:
    store = Memory()
    await handle(store, Steps(Result("AGENT_UNAVAILABLE")), submitted())
    [event] = store.events
    assert (event.data["status"], event.data["failure_code"]) == ("UNAVAILABLE", "AGENT_UNAVAILABLE")
    assert event.data["assessment"] is None


async def test_a_missing_document_is_reported_without_asking() -> None:
    store, steps = Memory(), Steps(copy=DocumentMissing())
    await handle(store, steps, submitted())
    assert steps.steps == ["copy"]
    assert store.events[0].data["failure_code"] == "DOCUMENT_NOT_FOUND"


@pytest.mark.parametrize(
    "steps",
    [Steps(copy=DependencyUnavailable("x")), Steps(DependencyUnavailable("HTTP 403"))],
    ids=["storage", "agent"],
)
async def test_what_concerns_every_claim_makes_the_consumer_wait(steps: Steps) -> None:
    store = Memory()
    with pytest.raises(DependencyUnavailable):
        await handle(store, steps, submitted())
    assert (store.events, store.results) == ([], {})


@pytest.mark.parametrize("event", [submitted(amount_cents=0), Event.new("claim.reviewed.v1", EXAMPLE["data"])])
async def test_an_event_that_breaks_the_contract_is_dead(event: Event) -> None:
    store = Memory()
    with pytest.raises(PermanentError):
        await handle(store, Steps(), event)
    assert store.runs == {}


async def test_logs_say_what_happened_and_nothing_private(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("data-uploader", logging.DEBUG)
    marker = "MARKER"
    found = Result(assessment={**FACTS, "notes": marker, "provider_name": marker})
    await handle(Memory(), Steps(found), submitted(provider_name=f"{marker} Clinic", claimant_id=marker))
    output = capsys.readouterr().out
    assert marker not in output and "gs://" not in output
    [finished] = [line for line in map(json.loads, output.splitlines()) if line["message"] == "run_finished"]
    assert (finished["claim_id"], finished["status"]) == (str(CLAIM.claim_id), "COMPLETED")
