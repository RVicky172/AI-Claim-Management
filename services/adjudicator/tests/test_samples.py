"""The sample claims, with the facts the fake AI reader reports, get the outcome their claim.json expects."""

import json
from datetime import UTC, date, datetime, time, timedelta

import pytest

from adjudicator.messages import Facts
from adjudicator.rules import Limits, decide
from tests.conftest import CLAIM, ROOT

SAMPLES = {p.parent.name: json.loads(p.read_text("utf-8")) for p in (ROOT / "tests/samples").glob("*/claim.json")}
NAMES = sorted(name for name, sample in SAMPLES.items() if sample["expected"]["stage"] == "adjudication")
# Two weeks after the newest treatment, as when the samples were made, so that they never go stale here.
DAY = max(date.fromisoformat(SAMPLES[name]["claim"]["service_date"]) for name in NAMES) + timedelta(days=14)


def test_all_samples_are_there() -> None:
    assert [name[:2] for name in NAMES] == ["01", "02", "03", "04", "05", "06", "07"]


@pytest.mark.parametrize("name", NAMES)
def test_sample(name: str) -> None:
    sample = SAMPLES[name]["claim"]
    claim = CLAIM.model_copy(
        update={
            "provider_name": sample["provider_name"],
            "service_date": date.fromisoformat(sample["service_date"]),
            "amount_cents": sample["amount_cents"],
            "submitted_at": datetime.combine(DAY, time(12), UTC),
        }
    )
    facts = Facts.model_validate_json((ROOT / "tests/samples" / name / "facts.json").read_bytes())
    decision = decide(claim, facts, Limits())
    expected = SAMPLES[name]["expected"]
    assert (decision.outcome, [decision.reason]) == (expected["outcome"], expected["reason_codes"])
