"""Claim states and limits. No database, no network."""

from datetime import date, datetime, timedelta, timezone
from enum import StrEnum

PROVIDER_NAME = (2, 120)
DESCRIPTION_MAX = 500
AMOUNT_CENTS_MAX = 10_000_000
DOCUMENTS_MAX = 3
FILENAME_MAX = 120
FILE_BYTES_MAX = 5 * 1024 * 1024
TOTAL_BYTES_MAX = 10 * 1024 * 1024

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


def is_future(day: date, now: datetime) -> bool:
    """True if the day has not begun anywhere on Earth, so nobody is refused because of their time zone."""
    return day > now.astimezone(FIRST_TIME_ZONE).date()
