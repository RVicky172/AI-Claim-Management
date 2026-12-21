"""Rules of a human review: who may decide, when, and what a decision must contain. No database."""

from typing import Any

import pytest

from claims_api.rules import (
    REVIEWED_SUMMARY,
    ClaimStatus,
    OnReview,
    Outcome,
    Verdict,
    check_decision,
    check_feedback,
    history_by,
    may_decide,
    on_review,
)

DECIDED = [ClaimStatus.NEEDS_REVIEW, ClaimStatus.APPROVED, ClaimStatus.REJECTED]


# T020 — when a claim can be decided


@pytest.mark.parametrize("status", DECIDED)
def test_a_decided_claim_without_a_review_can_be_reviewed(status: ClaimStatus) -> None:
    assert on_review(status, reviewed=False) is OnReview.SAVE


@pytest.mark.parametrize("status", list(ClaimStatus))
def test_a_reviewed_claim_is_never_reviewed_again(status: ClaimStatus) -> None:
    expected = (
        OnReview.NOT_DECIDED if status in (ClaimStatus.DRAFT, ClaimStatus.SUBMITTED) else OnReview.ALREADY_REVIEWED
    )
    assert on_review(status, reviewed=True) is expected


@pytest.mark.parametrize("status", [ClaimStatus.DRAFT, ClaimStatus.SUBMITTED])
def test_a_claim_without_an_outcome_cannot_be_reviewed(status: ClaimStatus) -> None:
    assert on_review(status, reviewed=False) is OnReview.NOT_DECIDED


@pytest.mark.parametrize("status", list(ClaimStatus))
@pytest.mark.parametrize("reviewed", [False, True])
@pytest.mark.parametrize("can_decide", [False, True])
def test_may_decide_only_with_the_permission_and_when_a_review_is_possible(
    status: ClaimStatus, reviewed: bool, can_decide: bool
) -> None:
    expected = can_decide and status in DECIDED and not reviewed
    assert may_decide(can_decide, status, reviewed) is expected


def test_who_changed_a_claim_as_the_claimant_sees_it() -> None:
    assert history_by("system", "sample-user-001") == "SYSTEM"
    assert history_by("sample-user-001", "sample-user-001") == "CLAIMANT"
    assert history_by("sample-user-002", "sample-user-001") == "STAFF"


def test_the_claimant_reads_a_fixed_text_after_a_review() -> None:
    assert REVIEWED_SUMMARY == {
        Outcome.APPROVED: "A person checked your claim and approved it.",
        Outcome.REJECTED: "A person checked your claim and rejected it.",
    }


# T021 — what a decision must contain


def fix(field: str, value: Any) -> dict[str, Any]:
    return {"field": field, "correct_value": value}


def fields(problems: list[dict[str, str]]) -> list[str]:
    return [p["field"] for p in problems]


def test_correct_has_no_corrections() -> None:
    assert check_feedback(Verdict.CORRECT, []) == []
    assert fields(check_feedback(Verdict.CORRECT, [fix("currency", "USD")])) == ["ai_feedback.corrections"]


@pytest.mark.parametrize("verdict", [Verdict.PARTLY_CORRECT, Verdict.INCORRECT])
def test_partly_correct_and_incorrect_need_one_to_ten_corrections(verdict: Verdict) -> None:
    assert fields(check_feedback(verdict, [])) == ["ai_feedback.corrections"]
    assert check_feedback(verdict, [fix("currency", "USD")]) == []
    every_field = [fix(field, values[0]) for field, values in GOOD.items()]
    assert check_feedback(verdict, every_field) == []  # six fields: at most one each, so never more than ten
    eleven = every_field + [fix("currency", "USD")] * 5
    assert fields(check_feedback(verdict, eleven)) == ["ai_feedback.corrections"]  # only the count, not each repeat


def test_a_field_is_corrected_at_most_once() -> None:
    problems = check_feedback(Verdict.INCORRECT, [fix("currency", "USD"), fix("currency", "EUR")])
    assert fields(problems) == ["ai_feedback.corrections.1.field"]


GOOD: dict[str, list[Any]] = {
    "has_valid_invoice": [True, False],
    "suspicious_content": [True, False],
    "provider_name": ["Sample Medical Clinic", "ab", "x" * 120, None],
    "service_date": ["2026-11-02", None],
    "invoice_total_cents": [0, 1, 250000, None],
    "currency": ["USD", "EUR", None],
}
BAD: dict[str, list[Any]] = {
    "has_valid_invoice": [None, "true", 1, 0],
    "suspicious_content": [None, "false", 0],
    "provider_name": ["a", "x" * 121, 5, True, "Sample\x00Clinic"],
    "service_date": ["2026-13-01", "2026-2-1", "02.11.2026", 20261102, True],
    "invoice_total_cents": [-1, 1.5, "100", True],
    "currency": ["usd", "US", "USDX", 840, True],
}


@pytest.mark.parametrize(("field", "value"), [(f, v) for f, values in GOOD.items() for v in values])
def test_a_value_of_the_right_kind_is_accepted(field: str, value: Any) -> None:
    assert check_feedback(Verdict.PARTLY_CORRECT, [fix(field, value)]) == []


@pytest.mark.parametrize(("field", "value"), [(f, v) for f, values in BAD.items() for v in values])
def test_a_value_of_the_wrong_kind_is_refused_at_its_place(field: str, value: Any) -> None:
    other = "suspicious_content" if field == "has_valid_invoice" else "has_valid_invoice"
    problems = check_feedback(Verdict.PARTLY_CORRECT, [fix(other, True), fix(field, value)])
    assert fields(problems) == ["ai_feedback.corrections.1.correct_value"]
    assert repr(value) not in problems[0]["message"]  # the value is not repeated


def decision(**change: Any) -> dict[str, Any]:
    return {"outcome": Outcome.APPROVED, "approved_amount_cents": 18000, "has_feedback": True, **change}


def test_an_approval_up_to_the_claimed_amount() -> None:
    assert check_decision(18000, True, **decision()) == []
    assert check_decision(18000, True, **decision(approved_amount_cents=1)) == []
    assert fields(check_decision(18000, True, **decision(approved_amount_cents=18001))) == ["approved_amount_cents"]
    assert fields(check_decision(18000, True, **decision(approved_amount_cents=0))) == ["approved_amount_cents"]


def test_an_approval_needs_an_amount_and_a_rejection_has_none() -> None:
    assert fields(check_decision(18000, True, **decision(approved_amount_cents=None))) == ["approved_amount_cents"]
    rejection = decision(outcome=Outcome.REJECTED, approved_amount_cents=None)
    assert check_decision(18000, True, **rejection) == []
    rejection["approved_amount_cents"] = 100
    assert fields(check_decision(18000, True, **rejection)) == ["approved_amount_cents"]


def test_feedback_exactly_when_there_is_an_ai_result() -> None:
    assert fields(check_decision(18000, True, **decision(has_feedback=False))) == ["ai_feedback"]
    assert fields(check_decision(18000, False, **decision(has_feedback=True))) == ["ai_feedback"]
    assert check_decision(18000, False, **decision(has_feedback=False)) == []
