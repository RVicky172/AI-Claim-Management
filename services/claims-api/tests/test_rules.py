"""Limits of a new claim, on both sides."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from claims_api.claims import NewClaim
from claims_api.rules import is_future

MIB = 1024 * 1024


def file(**change: Any) -> dict[str, Any]:
    return {"filename": "invoice.pdf", "content_type": "application/pdf", "size_bytes": 1538, **change}


def claim(**change: Any) -> dict[str, Any]:
    return {
        "claim_type": "DENTAL",
        "provider_name": "Sample Dental Clinic",
        "service_date": "2026-01-15",
        "amount_cents": 18000,
        "documents": [file()],
        **change,
    }


@pytest.mark.parametrize(
    "change",
    [
        {"claim_type": "MEDICAL"},
        {"provider_name": "ab"},
        {"provider_name": "x" * 120},
        {"amount_cents": 1},
        {"amount_cents": 10_000_000},
        {"description": "x" * 500},
        {"documents": [file()] * 3},
        {"documents": [file(size_bytes=1)]},
        {"documents": [file(size_bytes=5 * MIB), file(size_bytes=5 * MIB)]},
        {"documents": [file(content_type="image/png"), file(content_type="image/jpeg")]},
        {"documents": [file(filename="x" * 120)]},
        {"service_date": datetime.now(UTC).date().isoformat()},
    ],
)
def test_accepted(change: dict[str, Any]) -> None:
    NewClaim.model_validate(claim(**change))


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"claim_type": "PET"}, "claim_type"),
        ({"provider_name": "x"}, "provider_name"),
        ({"provider_name": "x" * 121}, "provider_name"),
        ({"provider_name": "     "}, "provider_name"),
        ({"provider_name": "Sample\x00Clinic"}, "provider_name"),
        ({"amount_cents": 0}, "amount_cents"),
        ({"amount_cents": -1}, "amount_cents"),
        ({"amount_cents": 10_000_001}, "amount_cents"),
        ({"amount_cents": 10.5}, "amount_cents"),
        ({"amount_cents": "100"}, "amount_cents"),
        ({"amount_cents": True}, "amount_cents"),
        ({"description": "x" * 501}, "description"),
        ({"service_date": (datetime.now(UTC).date() + timedelta(days=2)).isoformat()}, "service_date"),
        ({"service_date": "2026-02-30"}, "service_date"),
        ({"service_date": 1766225730}, "service_date"),
        ({"documents": []}, "documents"),
        ({"documents": [file()] * 4}, "documents"),
        ({"documents": [file(size_bytes=5 * MIB), file(size_bytes=5 * MIB), file(size_bytes=1)]}, "documents"),
        ({"documents": [file(size_bytes=5 * MIB + 1)]}, "documents.0.size_bytes"),
        ({"documents": [file(size_bytes=0)]}, "documents.0.size_bytes"),
        ({"documents": [file(), file(content_type="text/html")]}, "documents.1.content_type"),
        ({"documents": [file(filename="")]}, "documents.0.filename"),
        ({"documents": [file(url="x")]}, "documents.0.url"),
        ({"status": "APPROVED"}, "status"),
        ({"claimant_id": "somebody-else"}, "claimant_id"),
    ],
)
def test_refused(change: dict[str, Any], field: str) -> None:
    with pytest.raises(ValidationError) as caught:
        NewClaim.model_validate(claim(**change))
    assert [".".join(map(str, e["loc"])) for e in caught.value.errors()] == [field]


@pytest.mark.parametrize("field", ["claim_type", "provider_name", "service_date", "amount_cents", "documents"])
def test_required(field: str) -> None:
    data = claim()
    del data[field]
    with pytest.raises(ValidationError):
        NewClaim.model_validate(data)


def test_all_wrong_fields_are_reported_at_once() -> None:
    with pytest.raises(ValidationError) as caught:
        NewClaim.model_validate(claim(amount_cents=0, service_date="2999-01-01", documents=[]))
    assert {e["loc"][0] for e in caught.value.errors()} == {"amount_cents", "service_date", "documents"}


@pytest.mark.parametrize(
    ("now", "future"),
    [
        ("2026-12-20T09:59:59+00:00", True),  # 21 December begins first at UTC+14, which is 10:00 UTC
        ("2026-12-20T10:00:00+00:00", False),
        ("2026-12-20T23:00:00-11:00", False),
    ],
)
def test_a_day_is_future_until_it_begins_somewhere(now: str, future: bool) -> None:
    assert is_future(date(2026, 12, 21), datetime.fromisoformat(now)) is future
