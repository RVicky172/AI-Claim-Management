"""The nine rules that decide a claim, see docs/systems/adjudication/README.md 4.6. No input or output here."""

import unicodedata
from dataclasses import dataclass
from datetime import UTC
from enum import StrEnum

from adjudicator.messages import Claim, Facts


class Outcome(StrEnum):
    APPROVED   =   "APPROVED"
    REJECTED   =   "REJECTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class Reason(StrEnum):
    SERVICE_DATE_TOO_OLD = "SERVICE_DATE_TOO_OLD"
    ASSESSMENT_UNAVAILABLE = "ASSESSMENT_UNAVAILABLE"
    SUSPICIOUS_CONTENT = "SUSPICIOUS_CONTENT"
    NO_VALID_INVOICE = "NO_VALID_INVOICE"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    DETAILS_MISMATCH = "DETAILS_MISMATCH"
    AMOUNT_EXCEEDS_INVOICE = "AMOUNT_EXCEEDS_INVOICE"
    ABOVE_AUTO_APPROVAL_LIMIT = "ABOVE_AUTO_APPROVAL_LIMIT"
    ALL_CHECKS_PASSED = "ALL_CHECKS_PASSED"


@dataclass(frozen=True)
class Limits:
    window_days: int = 180
    min_confidence: float = 0.80
    auto_approval_cents: int = 100_000


@dataclass(frozen=True)
class Decision:
    outcome: Outcome
    reason: Reason
    approved_cents: int = 0


# What the claimant reads. Never add words from the documents or the AI, and no hint of a suspicion.
_TEXTS = {
    Reason.ALL_CHECKS_PASSED: "Your claim matches the invoice and has been approved.",
    Reason.SERVICE_DATE_TOO_OLD: "The treatment was too long ago. Claims must be submitted within {days} days.",
    Reason.AMOUNT_EXCEEDS_INVOICE: "You claimed more than the total of the invoice.",
    Reason.NO_VALID_INVOICE: "We could not find one clear invoice in your documents. A person will check your claim.",
    Reason.LOW_CONFIDENCE: "Your documents are hard to read. A person will check your claim.",
    Reason.DETAILS_MISMATCH: "The details on the invoice differ from your claim. A person will check your claim.",
    Reason.ABOVE_AUTO_APPROVAL_LIMIT: "Claims of this amount are always checked by a person.",
    Reason.ASSESSMENT_UNAVAILABLE: "We could not check your documents automatically. A person will check your claim.",
    Reason.SUSPICIOUS_CONTENT: "A person will check your claim.",
}


def text_for(reason: Reason, limits: Limits) -> str:
    return _TEXTS[reason].format(days=limits.window_days)


def too_old(claim: Claim, limits: Limits) -> bool:
    """Rule 1. Also asked before the AI pre-adjudication service, to save that call."""
    return (claim.submitted_at.astimezone(UTC).date() - claim.service_date).days > limits.window_days


def decide(claim: Claim, facts: Facts | None, limits: Limits) -> Decision:
    """The first rule that matches decides. `facts` is None if the AI pre-adjudication service gave no usable answer."""
    if too_old(claim, limits):
        return Decision(Outcome.REJECTED, Reason.SERVICE_DATE_TOO_OLD)
    if facts is None:
        return Decision(Outcome.NEEDS_REVIEW, Reason.ASSESSMENT_UNAVAILABLE)
    if facts.suspicious_content:
        return Decision(Outcome.NEEDS_REVIEW, Reason.SUSPICIOUS_CONTENT)
    if not facts.has_valid_invoice or facts.invoice_total_cents is None:
        return Decision(Outcome.NEEDS_REVIEW, Reason.NO_VALID_INVOICE)
    if facts.confidence < limits.min_confidence:
        return Decision(Outcome.NEEDS_REVIEW, Reason.LOW_CONFIDENCE)
    if not _details_match(claim, facts):
        return Decision(Outcome.NEEDS_REVIEW, Reason.DETAILS_MISMATCH)
    if claim.amount_cents > facts.invoice_total_cents:
        return Decision(Outcome.REJECTED, Reason.AMOUNT_EXCEEDS_INVOICE)
    if claim.amount_cents > limits.auto_approval_cents:
        return Decision(Outcome.NEEDS_REVIEW, Reason.ABOVE_AUTO_APPROVAL_LIMIT)
    return Decision(Outcome.APPROVED, Reason.ALL_CHECKS_PASSED, claim.amount_cents)


def _details_match(claim: Claim, facts: Facts) -> bool:
    name = _bare(claim.provider_name)
    return (
        name != ""
        and name == _bare(facts.provider_name or "")
        and facts.service_date == claim.service_date
        and facts.currency == claim.currency
        and facts.line_items != []  # nothing to check the total with
        and sum(item.amount_cents for item in facts.line_items) == facts.invoice_total_cents
    )


def _bare(name: str) -> str:
    """Without upper case, punctuation (category P) and spaces (Z, or line breaks and tabs)."""
    kept = (c for c in unicodedata.normalize("NFC", name) if unicodedata.category(c)[0] not in "PZ" and not c.isspace())
    return "".join(kept).casefold()
