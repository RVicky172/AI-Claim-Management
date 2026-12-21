"""Claim states and limits. No database, no network."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from enum import Enum, StrEnum
from typing import Any, Literal, assert_never
from uuid import UUID

PROVIDER_NAME = (2, 120)
DESCRIPTION_MAX = 500
AMOUNT_CENTS_MAX = 10_000_000
DOCUMENTS_MAX = 3
FILENAME_MAX = 120
FILE_BYTES_MAX = 5 * 1024 * 1024
TOTAL_BYTES_MAX = 10 * 1024 * 1024
STUCK_LIST_MAX = 100  # claims named by one stuck-claim check; the rest are only counted

FIRST_TIME_ZONE = timezone(timedelta(hours=14))  # where every day begins


class ClaimType(StrEnum):
    MEDICAL = "MEDICAL"
    DENTAL = "DENTAL"
    OPTICAL = "OPTICAL"


class ClaimStatus(StrEnum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ContentType(StrEnum):
    PDF = "application/pdf"
    JPEG = "image/jpeg"
    PNG = "image/png"


FIRST_BYTES = {
    ContentType.PDF: b"%PDF-",
    ContentType.PNG: b"\x89PNG\r\n\x1a\n",
    ContentType.JPEG: b"\xff\xd8\xff",
}


@dataclass(frozen=True)
class StoredFile:
    """What Cloud Storage says about a file. `generation` is its exact version."""

    size_bytes: int
    content_type: str
    generation: int
    first_bytes: bytes


def is_as_declared(content_type: ContentType, size_bytes: int, stored: StoredFile) -> bool:
    return (
        stored.size_bytes == size_bytes
        and stored.content_type == content_type
        and stored.first_bytes.startswith(FIRST_BYTES[content_type])
    )


def is_future(day: date, now: datetime) -> bool:
    """True if the day has not begun anywhere on Earth, so nobody is refused because of their time zone."""
    return day > now.astimezone(FIRST_TIME_ZONE).date()


def object_name(claim_id: UUID, document_id: UUID) -> str:
    """Where a document is stored. The name of the user's file is only in the database."""
    return f"claims/{claim_id}/{document_id}"


class Outcome(StrEnum):
    """What the adjudicator decided. Each is also the claim's new status."""

    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class ReasonCode(StrEnum):
    ALL_CHECKS_PASSED = "ALL_CHECKS_PASSED"
    SERVICE_DATE_TOO_OLD = "SERVICE_DATE_TOO_OLD"
    AMOUNT_EXCEEDS_INVOICE = "AMOUNT_EXCEEDS_INVOICE"
    ASSESSMENT_UNAVAILABLE = "ASSESSMENT_UNAVAILABLE"
    SUSPICIOUS_CONTENT = "SUSPICIOUS_CONTENT"
    NO_VALID_INVOICE = "NO_VALID_INVOICE"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    DETAILS_MISMATCH = "DETAILS_MISMATCH"
    ABOVE_AUTO_APPROVAL_LIMIT = "ABOVE_AUTO_APPROVAL_LIMIT"


class OnOutcome(Enum):
    SAVE = "save"
    IGNORE = "ignore"  # decided already, or by a person
    FAULT = "fault"  # unknown claim or draft: the event goes to the dead letters


def on_outcome(status: ClaimStatus | None) -> OnOutcome:
    """What an outcome does to a claim in this status (None: no such claim). A decision is never overwritten."""
    match status:
        case None | ClaimStatus.DRAFT:
            return OnOutcome.FAULT
        case ClaimStatus.SUBMITTED:
            return OnOutcome.SAVE
        case ClaimStatus.NEEDS_REVIEW | ClaimStatus.APPROVED | ClaimStatus.REJECTED:
            return OnOutcome.IGNORE
        case _:
            assert_never(status)


HIDDEN_FROM_CLAIMANT = ReasonCode.SUSPICIOUS_CONTENT


def for_claimant(codes: list[str]) -> list[str]:
    """The reason codes a claimant may see: a suspicion is for staff only."""
    return [code for code in codes if code != HIDDEN_FROM_CLAIMANT]


# Human review (023): docs/systems/adjudication/README.md 4.12

NOTE = (3, 500)  # length of a reviewer's note
COMMENT_MAX = 500  # length of the comment on the AI
CORRECTIONS_MAX = 10

REVIEWED_SUMMARY = {
    Outcome.APPROVED: "A person checked your claim and approved it.",
    Outcome.REJECTED: "A person checked your claim and rejected it.",
}


class OnReview(Enum):
    SAVE = "save"
    NOT_DECIDED = "not_decided"  # still waiting for the automatic outcome
    ALREADY_REVIEWED = "already_reviewed"  # one human review per claim


def on_review(status: ClaimStatus, reviewed: bool) -> OnReview:
    if status in (ClaimStatus.DRAFT, ClaimStatus.SUBMITTED):
        return OnReview.NOT_DECIDED
    return OnReview.ALREADY_REVIEWED if reviewed else OnReview.SAVE


def may_decide(can_decide: bool, status: ClaimStatus, reviewed: bool) -> bool:
    """For showing the form. `can_decide`: the caller has the permission review:decide."""
    return can_decide and on_review(status, reviewed) is OnReview.SAVE


def history_by(actor: str, claimant_id: str) -> Literal["CLAIMANT", "SYSTEM", "STAFF"]:
    """Who changed a claim, without saying which person."""
    if actor == "system":
        return "SYSTEM"
    return "CLAIMANT" if actor == claimant_id else "STAFF"


class Verdict(StrEnum):
    CORRECT = "CORRECT"
    PARTLY_CORRECT = "PARTLY_CORRECT"
    INCORRECT = "INCORRECT"


def _is_bool(value: object) -> bool:
    return isinstance(value, bool)


def _is_provider(value: object) -> bool:
    return (
        isinstance(value, str)
        and PROVIDER_NAME[0] <= len(value) <= PROVIDER_NAME[1]
        and not any(ord(c) < 32 for c in value)
    )


def _is_day(value: object) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value, re.ASCII):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_cents(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_currency(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Z]{3}", value, re.ASCII) is not None


# Each field the AI reports, what a right value looks like, and whether "none" is a right value.
CORRECTABLE: dict[str, tuple[Callable[[object], bool], bool, str]] = {
    "has_valid_invoice": (_is_bool, False, "Must be true or false"),
    "suspicious_content": (_is_bool, False, "Must be true or false"),
    "provider_name": (_is_provider, True, "Must be a name of 2 to 120 characters, or null"),
    "service_date": (_is_day, True, "Must be a date like 2026-12-31, or null"),
    "invoice_total_cents": (_is_cents, True, "Must be a whole number of cents, 0 or more, or null"),
    "currency": (_is_currency, True, "Must be three capital letters such as USD, or null"),
}

Problems = list[dict[str, str]]


def check_feedback(verdict: Verdict, corrections: list[dict[str, Any]]) -> Problems:
    """What the reviewer says about the AI. The value given is never repeated in a message."""
    place = "ai_feedback.corrections"
    if verdict is Verdict.CORRECT and corrections:
        return [{"field": place, "message": "Must be empty when the AI was correct"}]
    if verdict is not Verdict.CORRECT and not 1 <= len(corrections) <= CORRECTIONS_MAX:
        return [{"field": place, "message": f"Give 1 to {CORRECTIONS_MAX} corrections"}]
    problems: Problems = []
    seen: set[str] = set()
    for i, correction in enumerate(corrections):
        field, value = correction["field"], correction["correct_value"]
        if field in seen:
            problems.append({"field": f"{place}.{i}.field", "message": "Each field at most once"})
            continue
        seen.add(field)
        is_right, may_be_none, message = CORRECTABLE[field]
        if not (value is None and may_be_none) and not is_right(value):
            problems.append({"field": f"{place}.{i}.correct_value", "message": message})
    return problems


def check_decision(
    claimed_cents: int,
    has_assessment: bool,
    *,
    outcome: Outcome,
    approved_amount_cents: int | None,
    has_feedback: bool,
) -> Problems:
    """The parts of a decision that depend on the claim."""
    problems: Problems = []
    amount = "approved_amount_cents"
    if outcome is Outcome.APPROVED:
        if approved_amount_cents is None or not 1 <= approved_amount_cents <= claimed_cents:
            problems.append({"field": amount, "message": "Give an amount from 1 cent up to the claimed amount"})
    elif approved_amount_cents is not None:
        problems.append({"field": amount, "message": "Leave out for a rejection"})
    if has_feedback != has_assessment:
        message = "Required when there is an AI result" if has_assessment else "Leave out: there is no AI result"
        problems.append({"field": "ai_feedback", "message": message})
    return problems
