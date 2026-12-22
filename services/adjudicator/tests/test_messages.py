import copy
import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from eventkit.events import PermanentError

from adjudicator.messages import Claim, InvalidFacts, Report, Reviewed, adjudicated, parse_facts
from adjudicator.rules import Limits, Outcome, Reason, decide, text_for
from tests.conftest import CLAIM, CONTRACTS, FACTS, SUBMITTED, claim, event_schema, facts, facts_schema

SUBMITTED_SCHEMA, ADJUDICATED_SCHEMA = event_schema("claim.submitted.v1"), event_schema("claim.adjudicated.v1")
FACTS_SCHEMA = facts_schema()
DATA, DOCUMENT = SUBMITTED["data"], SUBMITTED["data"]["documents"][0]


def changed(original: dict[str, Any], **change: Any) -> dict[str, Any]:
    """Without a field if its new value is `...`."""
    return {k: v for k, v in {**copy.deepcopy(original), **change}.items() if v is not ...}


WRONG_CLAIMS = [
    *(changed(DATA, **{field: ...}) for field in DATA),
    *(changed(DATA, documents=[changed(DOCUMENT, **{field: ...})]) for field in DOCUMENT),
    changed(DATA, claim_id="7"),
    changed(DATA, claimant_id="x" * 129),
    changed(DATA, claim_type="VISION"),
    changed(DATA, provider_name="X"),
    changed(DATA, provider_name="X" * 121),
    changed(DATA, service_date="2026-13-01"),
    changed(DATA, service_date="2026-12-06T00:00:00"),
    changed(DATA, service_date="1765000000"),
    changed(DATA, amount_cents=0),
    changed(DATA, amount_cents=10_000_001),
    changed(DATA, amount_cents="18000"),
    changed(DATA, amount_cents=True),
    changed(DATA, currency="EUR"),
    changed(DATA, submitted_at="2026-12-20T10:15:30"),
    changed(DATA, submitted_at="yesterday"),
    changed(DATA, documents=[]),
    changed(DATA, documents=[DOCUMENT] * 4),
    changed(DATA, documents=[changed(DOCUMENT, uri="https://example.com/x")]),
    changed(DATA, documents=[changed(DOCUMENT, generation="latest")]),
    changed(DATA, documents=[changed(DOCUMENT, content_type="text/plain")]),
    changed(DATA, documents=[changed(DOCUMENT, size_bytes=5_242_881)]),
]


@pytest.mark.parametrize("data", WRONG_CLAIMS)
def test_a_claim_that_breaks_the_contract_is_refused(data: dict[str, Any]) -> None:
    assert not SUBMITTED_SCHEMA.is_valid({**SUBMITTED, "data": data})
    with pytest.raises(PermanentError):
        Claim.of(data)


def test_the_example_and_unknown_fields_are_accepted() -> None:
    assert SUBMITTED_SCHEMA.is_valid(SUBMITTED)
    assert Claim.of({**DATA, "new": 1, "documents": [{**DOCUMENT, "new": 1}]}) == CLAIM


def test_error_texts_name_the_field_but_not_the_value() -> None:
    with pytest.raises(PermanentError) as caught:
        Claim.of(changed(DATA, provider_name="Secret" * 50, documents=[changed(DOCUMENT, uri="gs://secret")]))
    assert "provider_name" in str(caught.value) and "documents.0.uri" in str(caught.value)
    assert "secret" not in str(caught.value).lower()
    assert caught.value.__cause__ is None and caught.value.__suppress_context__


WRONG_FACTS = [
    *(changed(FACTS, **{field: ...}) for field in FACTS),
    changed(FACTS, confidence=1.01),
    changed(FACTS, confidence=-0.01),
    changed(FACTS, confidence="0.9"),
    changed(FACTS, has_valid_invoice="yes"),
    changed(FACTS, invoice_total_cents=-1),
    changed(FACTS, invoice_total_cents=180.5),
    changed(FACTS, service_date="6 December"),
    changed(FACTS, line_items=[{"description": "Filling"}]),
    changed(FACTS, notes="x" * 1001),
]


@pytest.mark.parametrize("data", WRONG_FACTS)
def test_facts_that_break_the_contract_are_refused(data: dict[str, Any]) -> None:
    assert not FACTS_SCHEMA.is_valid(data)
    with pytest.raises(InvalidFacts):
        parse_facts(json.dumps(data).encode())


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"<html>",
        b"[]",
        b"\xff",
        b"[" * 100_000,
        json.dumps({**FACTS, "confidence": float("nan")}).encode(),
        json.dumps({**FACTS, "new": float("inf")}).encode(),
        json.dumps({**FACTS, "new": 0}).replace('"new": 0', '"new": 1e999').encode(),
        json.dumps({**FACTS, "notes": "a\x00b"}).encode(),
        json.dumps({**FACTS, "notes": "\ud800"}).encode(),
        json.dumps({**FACTS, "new": [{"\x00": 1}]}).encode(),
    ],
)
def test_answers_the_database_could_not_store_are_refused(body: bytes) -> None:
    with pytest.raises(InvalidFacts) as caught:
        parse_facts(body)
    assert caught.value.__cause__ is None


def test_facts_are_kept_as_received() -> None:
    received = {**FACTS, "new": {"a": [1, 2.5, None]}}
    assert FACTS_SCHEMA.is_valid(FACTS)
    assert parse_facts(json.dumps(received).encode()) == received


NOW = datetime(2026, 12, 20, 10, 16, tzinfo=UTC)
CASES = [
    (claim(days_ago=181), None),
    (claim(), None),
    (claim(), {"suspicious_content": True}),
    (claim(), {"has_valid_invoice": False, "provider_name": None, "service_date": None, "invoice_total_cents": None}),
    (claim(), {"confidence": 0.5}),
    (claim(), {"currency": "EUR"}),
    (claim(amount_cents=20000), {}),
    (
        claim(amount_cents=200_000),
        {"invoice_total_cents": 200_000, "line_items": [{"description": "Surgery", "amount_cents": 200_000}]},
    ),
    (claim(), {}),
]


def test_the_event_fits_the_contract_for_every_reason() -> None:
    reasons = set()
    for a_claim, change in CASES:
        received = None if change is None else {**FACTS, **change}
        decision = decide(a_claim, None if change is None else facts(**change), Limits())
        identity = uuid4()
        event = adjudicated(a_claim, decision, text_for(decision.reason, Limits()), received, identity, NOW)
        ADJUDICATED_SCHEMA.validate(event.payload())
        data = event.payload()["data"]
        assert (data["claim_id"], data["adjudication_id"]) == (str(a_claim.claim_id), str(identity))
        assert (data["outcome"], data["reason_codes"]) == (decision.outcome, [decision.reason])
        assert data["approved_amount_cents"] == (18000 if decision.outcome is Outcome.APPROVED else 0)
        assert data["assessment"] == received
        assert data["decided_at"] == "2026-12-20T10:16:00Z"
        reasons.add(decision.reason)
    assert reasons == set(Reason)


# 024: claim.pre-adjudicated.v1, the report of the AI

REPORT_SCHEMA = event_schema("claim.pre-adjudicated.v1")
REPORT_EVENT = json.loads((CONTRACTS / "events/examples/claim.pre-adjudicated.v1.json").read_text("utf-8"))
REPORT = REPORT_EVENT["data"]
NOTHING = changed(REPORT, status="UNAVAILABLE", failure_code="AGENT_UNAVAILABLE", assessment=None)


@pytest.mark.parametrize("data", [REPORT, NOTHING, {**REPORT, "later": 1}])
def test_a_report_that_fits_the_contract_is_read(data: dict[str, Any]) -> None:
    assert REPORT_SCHEMA.is_valid({**REPORT_EVENT, "data": data})
    assert Report.of(data).assessment == data["assessment"]


@pytest.mark.parametrize(
    "data",
    [
        *(changed(REPORT, **{field: ...}) for field in REPORT),
        changed(REPORT, status="DONE"),
        changed(REPORT, assessment=None),
        changed(REPORT, failure_code="AGENT_UNAVAILABLE"),
        changed(REPORT, assessment=changed(REPORT["assessment"], model=...)),
        changed(REPORT, assessment=changed(REPORT["assessment"], confidence=2)),
        changed(NOTHING, assessment=REPORT["assessment"]),
        changed(NOTHING, failure_code=None),
    ],
)
def test_a_report_that_breaks_the_contract_is_dead(data: dict[str, Any]) -> None:
    assert not REPORT_SCHEMA.is_valid({**REPORT_EVENT, "data": data})
    with pytest.raises(PermanentError):
        Report.of(data)


# 023: claim.reviewed.v1, the feedback of a person on the AI

REVIEWED_SCHEMA = event_schema("claim.reviewed.v1")
REVIEWED_EVENT = json.loads((CONTRACTS / "events/examples/claim.reviewed.v1.json").read_text("utf-8"))
REVIEW = REVIEWED_EVENT["data"]
FEEDBACK = REVIEW["ai_feedback"]


def fix(field: str, value: Any) -> dict[str, Any]:
    return {"field": field, "correct_value": value}


GOOD_REVIEWS = [
    REVIEW,
    changed(REVIEW, ai_feedback=None),
    changed(REVIEW, outcome="REJECTED", approved_amount_cents=0),
    changed(REVIEW, previous_outcome="APPROVED"),
    changed(REVIEW, ai_feedback={"verdict": "CORRECT", "corrections": []}),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, verdict="INCORRECT", comment=...)),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, comment="x" * 500)),
    *(
        changed(REVIEW, ai_feedback=changed(FEEDBACK, corrections=[fix(field, value)]))
        for field, value in [
            ("has_valid_invoice", False),
            ("provider_name", "Sample Medical Clinic"),
            ("provider_name", None),
            ("invoice_total_cents", 18000),
            ("currency", "USD"),
            ("suspicious_content", True),
        ]
    ),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, corrections=[fix("currency", "USD")] * 10)),
    {**REVIEW, "later_field": 1, "ai_feedback": {**FEEDBACK, "later_field": 1}},
]
WRONG_REVIEWS = [
    *(changed(REVIEW, **{field: ...}) for field in REVIEW),
    changed(REVIEW, claim_id="7"),
    changed(REVIEW, review_id="7"),
    changed(REVIEW, adjudicator_id="x" * 129),
    changed(REVIEW, previous_outcome="SUBMITTED"),
    changed(REVIEW, outcome="NEEDS_REVIEW"),
    changed(REVIEW, approved_amount_cents=-1),
    changed(REVIEW, approved_amount_cents="18000"),
    changed(REVIEW, approved_amount_cents=True),
    changed(REVIEW, reviewed_at="2026-12-20T11:02:00"),
    changed(REVIEW, ai_feedback="CORRECT"),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, verdict=...)),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, corrections=...)),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, verdict="MAYBE")),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, comment="x" * 501)),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, corrections=[fix("currency", "USD")] * 11)),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, corrections=[fix("model", "x")])),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, corrections=[fix("currency", 1.5)])),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, corrections=[fix("currency", ["USD"])])),
    changed(REVIEW, ai_feedback=changed(FEEDBACK, corrections=[{"field": "currency"}])),
]


@pytest.mark.parametrize("data", GOOD_REVIEWS)
def test_a_review_that_fits_the_contract_is_read(data: dict[str, Any]) -> None:
    assert REVIEWED_SCHEMA.is_valid({**REVIEWED_EVENT, "data": data})
    reviewed = Reviewed.of(data)
    assert str(reviewed.claim_id) == data["claim_id"]


@pytest.mark.parametrize("data", WRONG_REVIEWS)
def test_a_review_that_breaks_the_contract_is_refused(data: dict[str, Any]) -> None:
    assert not REVIEWED_SCHEMA.is_valid({**REVIEWED_EVENT, "data": data})
    with pytest.raises(PermanentError):
        Reviewed.of(data)


def test_a_review_with_texts_postgresql_cannot_store_is_refused() -> None:
    with pytest.raises(PermanentError):
        Reviewed.of(changed(REVIEW, ai_feedback=changed(FEEDBACK, comment="a\x00b")))


def test_review_errors_name_the_field_but_not_the_value() -> None:
    with pytest.raises(PermanentError) as caught:
        Reviewed.of(changed(REVIEW, adjudicator_id="Secret" * 30, ai_feedback=changed(FEEDBACK, comment="Secret" * 90)))
    assert "adjudicator_id" in str(caught.value) and "ai_feedback.comment" in str(caught.value)
    assert "secret" not in str(caught.value).lower()


def test_the_feedback_is_kept_as_sent() -> None:
    assert Reviewed.of(REVIEW).feedback() == FEEDBACK
    assert Reviewed.of(changed(REVIEW, ai_feedback=None)).feedback() is None


def test_a_correction_to_nothing_keeps_its_null() -> None:
    feedback = {"verdict": "PARTLY_CORRECT", "corrections": [fix("provider_name", None)]}
    assert Reviewed.of(changed(REVIEW, ai_feedback=feedback)).feedback() == feedback
