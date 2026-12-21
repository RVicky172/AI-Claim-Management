from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from adjudicator.messages import Claim, Facts
from adjudicator.rules import Limits, Outcome, Reason, decide, text_for, too_old
from tests.conftest import claim, facts

LIMITS = Limits()
R = Reason


def reason(a_claim: Claim, some_facts: Facts | None) -> Reason:
    return decide(a_claim, some_facts, LIMITS).reason


def with_total(cents: int) -> Facts:
    return facts(invoice_total_cents=cents, line_items=[{"description": "Treatment", "amount_cents": cents}])


@pytest.mark.parametrize(
    ("a_claim", "some_facts", "outcome", "expected"),
    [
        (claim(days_ago=181), facts(), Outcome.REJECTED, R.SERVICE_DATE_TOO_OLD),
        (claim(), None, Outcome.NEEDS_REVIEW, R.ASSESSMENT_UNAVAILABLE),
        (claim(), facts(suspicious_content=True), Outcome.NEEDS_REVIEW, R.SUSPICIOUS_CONTENT),
        (claim(), facts(has_valid_invoice=False), Outcome.NEEDS_REVIEW, R.NO_VALID_INVOICE),
        (claim(), facts(invoice_total_cents=None), Outcome.NEEDS_REVIEW, R.NO_VALID_INVOICE),
        (claim(), facts(confidence=0.79), Outcome.NEEDS_REVIEW, R.LOW_CONFIDENCE),
        (claim(), facts(currency="EUR"), Outcome.NEEDS_REVIEW, R.DETAILS_MISMATCH),
        (claim(amount_cents=18001), facts(), Outcome.REJECTED, R.AMOUNT_EXCEEDS_INVOICE),
        (claim(amount_cents=100_001), with_total(100_001), Outcome.NEEDS_REVIEW, R.ABOVE_AUTO_APPROVAL_LIMIT),
        (claim(), facts(), Outcome.APPROVED, R.ALL_CHECKS_PASSED),
    ],
)
def test_each_rule(a_claim: Claim, some_facts: Facts | None, outcome: Outcome, expected: Reason) -> None:
    decision = decide(a_claim, some_facts, LIMITS)
    assert (decision.outcome, decision.reason) == (outcome, expected)
    assert decision.approved_cents == (a_claim.amount_cents if outcome is Outcome.APPROVED else 0)


def test_the_first_matching_rule_wins() -> None:
    """Start with everything wrong and repair one thing after the other."""
    a_claim = claim(days_ago=181, amount_cents=200_000)
    bad: dict[str, Any] = {
        "suspicious_content": True,
        "has_valid_invoice": False,
        "confidence": 0.1,
        "currency": "EUR",
        "service_date": (a_claim.submitted_at.date() - timedelta(days=14)).isoformat(),
    }
    seen = [reason(a_claim, None), reason(a_claim, facts(**bad))]
    a_claim = claim(amount_cents=200_000)
    seen.append(reason(a_claim, None))
    for field in ("suspicious_content", "has_valid_invoice", "confidence", "currency"):
        seen.append(reason(a_claim, facts(**bad)))
        del bad[field]
    seen += [reason(a_claim, facts(**bad)), reason(a_claim, with_total(200_000)), reason(claim(), facts(**bad))]
    assert seen == [
        R.SERVICE_DATE_TOO_OLD,
        R.SERVICE_DATE_TOO_OLD,
        R.ASSESSMENT_UNAVAILABLE,
        R.SUSPICIOUS_CONTENT,
        R.NO_VALID_INVOICE,
        R.LOW_CONFIDENCE,
        R.DETAILS_MISMATCH,
        R.AMOUNT_EXCEEDS_INVOICE,
        R.ABOVE_AUTO_APPROVAL_LIMIT,
        R.ALL_CHECKS_PASSED,
    ]


def test_both_sides_of_each_limit() -> None:
    assert [too_old(claim(days_ago=days), LIMITS) for days in (180, 181)] == [False, True]
    assert reason(claim(), facts(confidence=0.80)) is R.ALL_CHECKS_PASSED
    assert reason(claim(amount_cents=100_000), with_total(100_000)) is R.ALL_CHECKS_PASSED
    assert reason(claim(amount_cents=18000), facts()) is R.ALL_CHECKS_PASSED


def test_days_are_counted_to_the_utc_date_of_submission() -> None:
    late = datetime.fromisoformat("2026-12-20T23:30:00-05:00")  # already 21 December in UTC
    a_claim = claim(days_ago=180, submitted_at=late)
    assert too_old(a_claim, LIMITS)
    assert not too_old(claim(days_ago=180, submitted_at=datetime(2026, 12, 20, 23, 59, tzinfo=UTC)), LIMITS)


def test_an_approval_is_for_the_claimed_amount() -> None:
    assert decide(claim(amount_cents=5000), facts(), LIMITS).approved_cents == 5000


@pytest.mark.parametrize(
    "change",
    [
        {"provider_name": None},
        {"provider_name": ""},
        {"provider_name": "Sample Dental Clinic Ltd."},
        {"service_date": None},
        {"service_date": "2026-12-07"},
        {"currency": None},
        {"line_items": []},
        {"line_items": [], "invoice_total_cents": 0},  # adds up, but there is nothing to check the total with
        {"line_items": [{"description": "Filling", "amount_cents": 17999}]},
    ],
)
def test_details_that_do_not_match(change: dict[str, Any]) -> None:
    assert reason(claim(), facts(**change)) is R.DETAILS_MISMATCH


@pytest.mark.parametrize(
    ("claimed", "found", "same"),
    [
        ("Sample Dental Clinic", " SAMPLE  dental-clinic.", True),
        ("Sample's Clinic", "Samples Clinic", True),
        ("Praxis Größe", "praxis GRÖSSE", True),
        ("Klinik Gro\u0308n", "Klinik Grön", True),  # two ways to write the same letter
        ("Sample Clinic 1", "Sample Clinic 2", False),
        ("Sample Clínic", "Sample Clinic", False),
        ("--", "..", False),  # nothing left to compare
    ],
)
def test_provider_names(claimed: str, found: str, same: bool) -> None:
    expected = R.ALL_CHECKS_PASSED if same else R.DETAILS_MISMATCH
    assert reason(claim(provider_name=claimed), facts(provider_name=found)) is expected


def test_texts_are_fixed_and_give_no_hint_of_a_suspicion() -> None:
    texts = {r: text_for(r, LIMITS) for r in Reason}
    assert all(0 < len(text) <= 500 for text in texts.values())
    assert texts[R.SUSPICIOUS_CONTENT] == "A person will check your claim."
    assert "180 days" in texts[R.SERVICE_DATE_TOO_OLD]
    assert "90 days" in text_for(R.SERVICE_DATE_TOO_OLD, Limits(window_days=90))
