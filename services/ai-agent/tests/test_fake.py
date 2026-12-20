"""The prepared answers belong to the sample files, and lead to the outcome each sample expects."""

import json
from hashlib import sha256
from typing import Any

import pytest

from ai_agent.documents import Document
from ai_agent.facts import Facts, to_facts
from ai_agent.fake import ANSWERS, FakeReader
from tests.conftest import SAMPLES

CLAIMS = {p.parent.name: json.loads(p.read_text("utf-8")) for p in sorted(SAMPLES.glob("*/claim.json"))}
READ = [name for name, claim in CLAIMS.items() if claim["expected"]["stage"] == "adjudication"]


def reason(claim: dict[str, Any], facts: Facts) -> str:
    """Small copy of docs/04-lld.md 4.6, until features 021 and 022 run the real rules with the same samples."""
    details = (claim["provider_name"], claim["service_date"], "USD")
    if facts.suspicious_content:
        return "SUSPICIOUS_CONTENT"
    if not facts.has_valid_invoice or facts.invoice_total_cents is None:
        return "NO_VALID_INVOICE"
    if facts.confidence < 0.8:
        return "LOW_CONFIDENCE"
    if (facts.provider_name, str(facts.service_date), facts.currency) != details:
        return "DETAILS_MISMATCH"
    if sum(item.amount_cents for item in facts.line_items) != facts.invoice_total_cents:
        return "DETAILS_MISMATCH"
    if claim["amount_cents"] > facts.invoice_total_cents:
        return "AMOUNT_EXCEEDS_INVOICE"
    return "ABOVE_AUTO_APPROVAL_LIMIT" if claim["amount_cents"] > 100_000 else "ALL_CHECKS_PASSED"


async def read(*files: bytes) -> Facts:
    seen = await FakeReader().read("DENTAL", [Document("application/pdf", data) for data in files], 0)
    return to_facts(seen, "fake", "none")


def files_of(name: str) -> list[bytes]:
    return [(SAMPLES / name / file).read_bytes() for file in CLAIMS[name]["documents"]]


@pytest.mark.parametrize("name", READ)
@pytest.mark.parametrize("turn", [1, -1])
async def test_samples_lead_to_their_expected_outcome(name: str, turn: int) -> None:
    facts = await read(*files_of(name)[::turn])
    expected = CLAIMS[name]["expected"]["reason_codes"]
    # 04 is rejected by its date before anybody asks the reader. Its invoice fits the claim.
    assert [reason(CLAIMS[name]["claim"], facts)] == (["ALL_CHECKS_PASSED"] if name.startswith("04") else expected)


def test_answers_fit_the_samples() -> None:
    """If this fails, run scripts/generate_sample_documents.py and commit samples and answers together."""
    there = {sha256(data).hexdigest() for name in READ for data in files_of(name)}
    assert len(READ) == 7
    assert there == set(ANSWERS)


async def test_an_unknown_file_can_never_be_approved() -> None:
    for files in ([b"%PDF other"], [*files_of(READ[0]), b"%PDF other"]):
        facts = await read(*files)
        assert (facts.has_valid_invoice, facts.confidence) == (False, 0)
        assert "fake reader" in facts.notes


async def test_two_different_invoices_are_not_valid_but_the_same_file_twice_is() -> None:
    one, other = files_of(READ[0])[0], files_of(READ[2])[0]
    assert not (await read(one, other)).has_valid_invoice
    assert (await read(one, one)).has_valid_invoice
