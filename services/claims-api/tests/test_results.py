"""The form of claim.adjudicated.v1: what the JSON schema refuses is a dead event, what it allows is read."""

import json
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from eventkit.events import Event, PermanentError
from jsonschema import Draft202012Validator

from claims_api.results import read
from claims_api.rules import Outcome, ReasonCode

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
