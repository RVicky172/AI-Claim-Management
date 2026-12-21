"""Claim states and limits. No database, no network."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from enum import Enum, StrEnum
from typing import assert_never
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
