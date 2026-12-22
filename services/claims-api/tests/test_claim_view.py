"""The claimant sees the decision, without the suspicion, and never the AI report."""

import json
from collections.abc import Iterator
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

from claims_api.claims import Claim, Decision, claimant_history, decision_for_claimant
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


STAFF_ONLY = {"assessment", "review", "previous_reason_codes", "may_decide", "actor", "note", "reviewed"}


def reachable(document: dict[str, Any], value: Any, seen: set[str]) -> Iterator[Any]:
    """Every schema an answer can contain, following $ref."""
    if isinstance(value, dict):
        if (ref := value.get("$ref")) and ref not in seen:
            seen.add(ref)
            yield from reachable(document, document["components"]["schemas"][ref.rsplit("/", 1)[1]], seen)
        yield value
        for inner in value.values():
            yield from reachable(document, inner, seen)
    elif isinstance(value, list):
        for inner in value:
            yield from reachable(document, inner, seen)


def test_no_claimant_answer_has_room_for_staff_details() -> None:
    assert not STAFF_ONLY & names(Claim.model_json_schema())
    document = create_app(LOCAL).openapi()
    claimant_paths = [
        item for path, item in document["paths"].items() if not path.startswith(("/v1/reviews", "/v1/admin"))
    ]
    found = {name for schema in reachable(document, claimant_paths, set()) for name in names(schema)}
    assert "decision" in found  # the walk reaches the claim
    assert not STAFF_ONLY & found
    assert "assessment" in json.dumps(document)  # staff answers do have it


# 023: after a person reviewed the claim

REVIEWED = {
    "approved_amount_cents": 200000,
    "reason_codes": [],
    "summary": "A person checked your claim and approved it.",
    "decided_by": "ADJUDICATOR",
    "decided_at": "2026-12-21T11:00:00+00:00",
    "review_id": "5d4c3b2a-1f0e-4d9c-8b7a-6f5e4d3c2b1a",
}


def test_a_reviewed_claim_shows_the_persons_outcome_and_nothing_about_the_review() -> None:
    decision = decision_for_claimant(REVIEWED)
    assert decision is not None
    assert (decision.reason_codes, decision.summary, decision.decided_by, decision.approved_amount_cents) == (
        [],
        "A person checked your claim and approved it.",
        "ADJUDICATOR",
        200000,
    )
    shown = claim(decision).model_dump(mode="json")
    assert "review_id" not in shown["decision"]
    assert not STAFF_ONLY & names(shown)


def test_the_history_says_staff_and_never_who() -> None:
    row = SimpleNamespace(claimant_id="sample-user-001")
    steps = [
        SimpleNamespace(status="SUBMITTED", actor="sample-user-001", note=None, at=datetime(2026, 12, 21, tzinfo=UTC)),
        SimpleNamespace(status="NEEDS_REVIEW", actor="system", note=None, at=datetime(2026, 12, 21, 1, tzinfo=UTC)),
        SimpleNamespace(
            status="APPROVED", actor="staff-001", note="Called the clinic.", at=datetime(2026, 12, 21, 2, tzinfo=UTC)
        ),
    ]
    history = claimant_history(cast(Any, row), cast(Any, steps))
    shown = [entry.model_dump(mode="json") for entry in history]
    assert [entry["by"] for entry in shown] == ["CLAIMANT", "SYSTEM", "STAFF"]
    assert "staff-001" not in json.dumps(shown)
    assert "Called the clinic." not in json.dumps(shown)
