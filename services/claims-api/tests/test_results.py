"""The form of claim.adjudicated.v1: what the JSON schema refuses is a dead event, what it allows is read."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from eventkit.events import Event, PermanentError
from eventkit.logs import setup_logging
from jsonschema import Draft202012Validator

from claims_api.results import Change, Results, Saved, read
from claims_api.rules import ClaimStatus, Outcome, ReasonCode

SCHEMA = json.loads(
    (Path(__file__).resolve().parents[3] / "shared/contracts/events/claim.adjudicated.v1.schema.json").read_text(
        encoding="utf-8"
    )
)
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=Draft202012Validator.FORMAT_CHECKER)
CLAIM_ID = UUID("3f2b8a5e-1c4d-4e8f-9a6b-7c5d4e3f2a1b")
MARKER = "Marker-7Q9-private"


def assessment(**change: Any) -> dict[str, Any]:
    return {
        "has_valid_invoice": True,
        "provider_name": "Sample Dental Clinic",
        "service_date": "2026-11-02",
        "line_items": [{"description": "Cleaning", "amount_cents": 18000}],
        "invoice_total_cents": 18000,
        "currency": "USD",
        "suspicious_content": False,
        "confidence": 0.93,
        "notes": "Clear invoice.",
        "model": "fake-reader",
        "prompt_version": "1",
        **change,
    }


def data(**change: Any) -> dict[str, Any]:
    return {
        "claim_id": str(CLAIM_ID),
        "adjudication_id": "9a1b2c3d-4e5f-4a6b-8c7d-0e1f2a3b4c5d",
        "outcome": "APPROVED",
        "approved_amount_cents": 18000,
        "currency": "USD",
        "reason_codes": ["ALL_CHECKS_PASSED"],
        "summary": "Your claim is approved.",
        "decided_at": "2026-12-21T10:15:00Z",
        "assessment": assessment(),
        **change,
    }


def event(body: dict[str, Any], event_type: str = "claim.adjudicated.v1") -> Event:
    return Event.parse(
        json.dumps(
            {
                "event_id": "0b1c2d3e-4f5a-4b6c-8d7e-9f0a1b2c3d4e",
                "event_type": event_type,
                "occurred_at": "2026-12-21T10:15:01Z",
                "data": body,
            }
        ).encode()
    )


def allowed(body: dict[str, Any]) -> bool:
    return bool(VALIDATOR.is_valid(event(body).payload()))


def test_the_codes_are_those_of_the_event() -> None:
    codes = SCHEMA["properties"]["data"]["properties"]["reason_codes"]["items"]["enum"]
    assert [code.value for code in ReasonCode] == codes


VALID = [
    *(data(outcome=outcome, approved_amount_cents=0) for outcome in ("REJECTED", "NEEDS_REVIEW")),
    *(
        data(reason_codes=[code])
        for code in SCHEMA["properties"]["data"]["properties"]["reason_codes"]["items"]["enum"]
    ),
    data(reason_codes=["LOW_CONFIDENCE", "DETAILS_MISMATCH"]),
    data(assessment=None),
    {k: v for k, v in data().items() if k != "assessment"},
    data(extra="ignored", assessment=assessment(extra={"kept": [1, 2]})),
    data(
        assessment={
            k: v for k, v in assessment().items() if k in ("has_valid_invoice", "confidence", "model", "prompt_version")
        }
    ),
    data(assessment=assessment(confidence=1, service_date=None, provider_name=None, invoice_total_cents=None)),
    data(summary="x" * 500, decided_at="2026-12-21T11:15:00+01:00"),
]


@pytest.mark.parametrize("body", VALID)
def test_a_valid_event_is_read(body: dict[str, Any]) -> None:
    assert allowed(body)
    outcome, raw = read(event(body))
    assert outcome.claim_id == CLAIM_ID
    assert outcome.outcome is Outcome(body["outcome"])
    assert [str(code) for code in outcome.reason_codes] == body["reason_codes"]
    assert outcome.decided_at.utcoffset() is not None
    # The AI report is kept exactly as received, extra fields included.
    assert raw == body.get("assessment")


def without(name: str) -> dict[str, Any]:
    return {k: v for k, v in data().items() if k != name}


WRONG = {
    "claim_id": data(claim_id=MARKER),
    "missing claim_id": without("claim_id"),
    "adjudication_id": data(adjudication_id=MARKER),
    "outcome": data(outcome=MARKER),
    "lower-case outcome": data(outcome="approved"),
    "negative amount": data(approved_amount_cents=-1),
    "amount as text": data(approved_amount_cents="18000"),
    "amount with a fraction": data(approved_amount_cents=1.5),
    "currency": data(currency=MARKER),
    "code": data(reason_codes=[MARKER]),
    "no codes": data(reason_codes=[]),
    "codes not a list": data(reason_codes="ALL_CHECKS_PASSED"),
    "summary too long": data(summary=MARKER * 30),
    "missing summary": without("summary"),
    "decided_at without zone": data(decided_at="2026-12-21T10:15:00"),
    "decided_at": data(decided_at=MARKER),
    "assessment not an object": data(assessment=[MARKER]),
    "assessment missing model": data(assessment={k: v for k, v in assessment().items() if k != "model"}),
    "assessment confidence": data(assessment=assessment(confidence=1.5)),
    "assessment valid flag": data(assessment=assessment(has_valid_invoice=MARKER)),
    "assessment service_date": data(assessment=assessment(service_date=MARKER)),
    "assessment line item": data(assessment=assessment(line_items=[{"description": MARKER}])),
    "assessment total": data(assessment=assessment(invoice_total_cents=-1)),
    "assessment notes": data(assessment=assessment(notes=MARKER * 60)),
}


@pytest.mark.parametrize("body", WRONG.values(), ids=WRONG.keys())
def test_a_wrong_event_is_dead_and_the_text_names_fields_only(body: dict[str, Any]) -> None:
    assert not allowed(body)
    with pytest.raises(PermanentError) as error:
        read(event(body))
    assert MARKER not in str(error.value)
    assert "Sample" not in str(error.value)


def test_another_event_type_is_dead() -> None:
    with pytest.raises(PermanentError, match="claim.adjudicated.v1"):
        read(event(data(), event_type="claim.submitted.v1"))


@pytest.mark.parametrize("value", ["a\x00b", "\ud800"])
def test_an_ai_report_that_cannot_be_stored_is_dead(value: str) -> None:
    body = data(assessment=assessment(notes=value, extra={value: 1}))
    with pytest.raises(PermanentError, match="cannot be stored"):
        read(Event.model_validate({**event(data()).payload(), "data": body}))


class MemoryStore:
    """Database.save in memory: the changes of one call are kept only when every step succeeded."""

    def __init__(self, status: ClaimStatus | None, fail_at_history: bool = False) -> None:
        self.status, self.fail_at_history = status, fail_at_history
        self.decision: dict[str, Any] | None = None
        self.assessment: dict[str, Any] | None = None
        self.history: list[tuple[ClaimStatus, str, datetime]] = []
        self.processed: set[UUID] = set()
        self.claim_ids: list[UUID] = []

    async def save(
        self, event: Event, claim_id: UUID, apply: Callable[[ClaimStatus | None], Change | None]
    ) -> tuple[Saved, ClaimStatus | None]:
        self.claim_ids.append(claim_id)
        if event.event_id in self.processed:
            return Saved.REPEATED, None
        change = apply(self.status)
        if change is None:
            self.processed.add(event.event_id)
            return Saved.IGNORED, self.status
        history = [*self.history, (change.status, "system", change.at)]
        if self.fail_at_history:
            raise RuntimeError("the database went away")
        self.status, self.decision, self.assessment, self.history = (
            change.status,
            change.decision,
            change.assessment,
            history,
        )
        self.processed.add(event.event_id)
        return Saved.SAVED, change.status


def logged(out: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in out.splitlines()]


@pytest.mark.parametrize("outcome", ["APPROVED", "REJECTED", "NEEDS_REVIEW"])
async def test_a_submitted_claim_gets_its_outcome(outcome: str) -> None:
    store = MemoryStore(ClaimStatus.SUBMITTED)
    report = assessment(extra={"kept": True})
    await Results(store).handle(event(data(outcome=outcome, assessment=report)))
    assert store.claim_ids == [CLAIM_ID]
    assert store.status is ClaimStatus(outcome)
    assert store.decision == {
        "approved_amount_cents": 18000,
        "reason_codes": ["ALL_CHECKS_PASSED"],
        "summary": "Your claim is approved.",
        "decided_by": "SYSTEM",
        "decided_at": "2026-12-21T10:15:00+00:00",
        "adjudication_id": "9a1b2c3d-4e5f-4a6b-8c7d-0e1f2a3b4c5d",
    }
    assert store.assessment == report
    assert store.history == [(ClaimStatus(outcome), "system", datetime(2026, 12, 21, 10, 15, tzinfo=UTC))]


async def test_every_reason_code_is_kept_and_no_ai_report_is_none() -> None:
    store = MemoryStore(ClaimStatus.SUBMITTED)
    codes = ["SUSPICIOUS_CONTENT", "LOW_CONFIDENCE"]
    await Results(store).handle(event(data(outcome="NEEDS_REVIEW", reason_codes=codes, assessment=None)))
    assert store.decision is not None
    assert store.decision["reason_codes"] == codes
    assert store.assessment is None


async def test_the_same_event_twice_changes_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-worker")
    store, same = MemoryStore(ClaimStatus.SUBMITTED), event(data())
    await Results(store).handle(same)
    await Results(store).handle(same)
    assert len(store.history) == 1
    assert [line["message"] for line in logged(capsys.readouterr().out)] == ["outcome_saved", "event_already_processed"]


@pytest.mark.parametrize("status", [ClaimStatus.NEEDS_REVIEW, ClaimStatus.APPROVED, ClaimStatus.REJECTED])
async def test_a_decided_claim_is_never_overwritten(status: ClaimStatus, capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-worker")
    store = MemoryStore(status)
    await Results(store).handle(event(data(outcome="REJECTED", approved_amount_cents=0)))
    assert (store.status, store.decision, store.history) == (status, None, [])
    [line] = logged(capsys.readouterr().out)
    assert line["severity"] == "WARNING"
    assert line["message"] == "outcome_ignored"
    assert (line["claim_id"], line["event_id"], line["status"]) == (
        str(CLAIM_ID),
        "0b1c2d3e-4f5a-4b6c-8d7e-9f0a1b2c3d4e",
        str(status),
    )


@pytest.mark.parametrize("status", [None, ClaimStatus.DRAFT])
async def test_an_unknown_claim_or_a_draft_is_a_fault(status: ClaimStatus | None) -> None:
    store = MemoryStore(status)
    with pytest.raises(PermanentError):
        await Results(store).handle(event(data()))
    assert (store.status, store.decision, store.history, store.processed) == (status, None, [], set())


async def test_nothing_is_saved_when_a_step_fails() -> None:
    store = MemoryStore(ClaimStatus.SUBMITTED, fail_at_history=True)
    with pytest.raises(RuntimeError):
        await Results(store).handle(event(data()))
    assert (store.status, store.decision, store.assessment, store.history, store.processed) == (
        ClaimStatus.SUBMITTED,
        None,
        None,
        [],
        set(),
    )


async def test_a_wrong_event_reaches_no_claim() -> None:
    store = MemoryStore(ClaimStatus.SUBMITTED)
    with pytest.raises(PermanentError):
        await Results(store).handle(event(data(reason_codes=[])))
    assert store.claim_ids == []


async def test_the_log_holds_ids_and_outcome_only(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-worker")
    body = data(
        approved_amount_cents=987654,
        summary=f"Summary {MARKER}",
        assessment=assessment(notes=f"Note {MARKER}", provider_name=f"Clinic {MARKER}"),
        claimant_id=f"claimant-{MARKER}",
    )
    await Results(MemoryStore(ClaimStatus.SUBMITTED)).handle(event(body))
    out = capsys.readouterr().out
    [line] = logged(out)
    assert line["message"] == "outcome_saved"
    assert (line["claim_id"], line["outcome"]) == (str(CLAIM_ID), "APPROVED")
    assert MARKER not in out
    assert "987654" not in out
