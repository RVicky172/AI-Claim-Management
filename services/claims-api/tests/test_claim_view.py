"""The claimant sees the decision, without the suspicion, and never the AI report."""

import json
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

from claims_api.claims import Claim, Decision, decision_for_claimant
from claims_api.main import create_app
from claims_api.rules import ClaimStatus, ClaimType

from . import LOCAL

STORED = {
    "approved_amount_cents": 18000,
    "reason_codes": ["ALL_CHECKS_PASSED"],
    "summary": "Your claim is approved.",
    "decided_by": "SYSTEM",
    "decided_at": "2026-12-21T10:15:00+00:00",
    "adjudication_id": "9a1b2c3d-4e5f-4a6b-8c7d-0e1f2a3b4c5d",
}


def claim(decision: Decision | None) -> Claim:
    return Claim(
        claim_id=uuid4(),
        status=ClaimStatus.APPROVED if decision else ClaimStatus.SUBMITTED,
        claim_type=ClaimType.DENTAL,
        provider_name="Sample Dental Clinic",
        service_date=date(2026, 11, 2),
        amount_cents=18000,
        currency="USD",
        description=None,
        created_at=datetime(2026, 12, 21, tzinfo=UTC),
        submitted_at=None,
        documents=[],
        history=[],
        decision=decision,
    )


def test_a_stored_decision_becomes_the_claimants() -> None:
    decision = decision_for_claimant(STORED)
    assert decision == Decision(
        approved_amount_cents=18000,
        reason_codes=["ALL_CHECKS_PASSED"],
        summary="Your claim is approved.",
        decided_by="SYSTEM",
        decided_at=datetime(2026, 12, 21, 10, 15, tzinfo=UTC),
    )
    shown = claim(decision).model_dump(mode="json")["decision"]
    assert "adjudication_id" not in shown


def test_the_suspicion_is_left_out() -> None:
    stored = {**STORED, "reason_codes": ["SUSPICIOUS_CONTENT"], "summary": "A person will check your claim."}
    decision = decision_for_claimant(stored)
    assert decision is not None
    assert decision.reason_codes == []
    assert decision.summary == "A person will check your claim."


def test_no_decision_yet_is_left_out() -> None:
    assert decision_for_claimant(None) is None
    assert "decision" not in claim(None).model_dump(mode="json")


def names(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {name for inner in value.values() for name in names(inner)}
    if isinstance(value, list):
        return {name for inner in value for name in names(inner)}
    return set()


def test_no_claimant_answer_has_room_for_the_ai_report() -> None:
    assert "assessment" not in names(Claim.model_json_schema())
    assert "assessment" not in json.dumps(create_app(LOCAL).openapi())
