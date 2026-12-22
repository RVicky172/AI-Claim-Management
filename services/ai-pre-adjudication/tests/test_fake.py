"""The prepared answers belong to the sample files. What they lead to is tested by the adjudicator, from facts.json."""

import json
from hashlib import sha256

import pytest

from ai_pre_adjudication.documents import Document
from ai_pre_adjudication.facts import Facts, to_facts
from ai_pre_adjudication.fake import ANSWERS, FakeReader
from tests.conftest import SAMPLES

CLAIMS = {p.parent.name: json.loads(p.read_text("utf-8")) for p in sorted(SAMPLES.glob("*/claim.json"))}
READ = [name for name, claim in CLAIMS.items() if claim["expected"]["stage"] == "adjudication"]


async def read(*files: bytes) -> Facts:
    seen = (await FakeReader().read("DENTAL", [Document("application/pdf", data) for data in files], 0)).seen
    assert seen
    return to_facts(seen, "fake", "none")


def files_of(name: str) -> list[bytes]:
    return [(SAMPLES / name / file).read_bytes() for file in CLAIMS[name]["documents"]]


@pytest.mark.parametrize("name", READ)
@pytest.mark.parametrize("turn", [1, -1])
async def test_samples_give_the_facts_written_beside_them(name: str, turn: int) -> None:
    facts = await read(*files_of(name)[::turn])
    assert facts.model_dump(mode="json", exclude={"comparison", "trace"}) == json.loads(
        (SAMPLES / name / "facts.json").read_text("utf-8")
    )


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
