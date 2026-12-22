import json
from datetime import UTC, datetime
from typing import Any, get_args
from uuid import uuid4

import pytest
from eventkit.events import PermanentError

from data_uploader.messages import Claim, Failure, InvalidAnswer, Result, parse_answer, pre_adjudicated
from tests.conftest import ANSWER, CLAIM, FACTS, SUBMITTED, event_schema, pre_adjudication_schema

SCHEMA = event_schema("claim.pre-adjudicated.v1")
NOW = datetime(2026, 12, 22, 9, 30, tzinfo=UTC)
FAILURES = get_args(Failure.__value__)


def test_a_submitted_claim_is_read_without_the_claimant() -> None:
    assert "claimant_id" not in Claim.model_fields
    assert "sample-user" not in CLAIM.model_dump_json()
    assert Claim.of({**SUBMITTED["data"], "new_field": 1}) == CLAIM


@pytest.mark.parametrize(
    "change", [{"amount_cents": 0}, {"documents": []}, {"service_date": "soon"}, {"provider_name": "a\x00b"}]
)
def test_a_claim_that_breaks_the_contract_is_dead(change: dict[str, Any]) -> None:
    with pytest.raises(PermanentError):
        Claim.of({**SUBMITTED["data"], **change})


def test_the_answer_is_taken_apart() -> None:
    result = parse_answer(json.dumps({**ANSWER, "later": [1]}).encode())
    assert result == Result(assessment={**FACTS, "later": [1]}, comparison=ANSWER["comparison"], trace=ANSWER["trace"])
    old = parse_answer(json.dumps(FACTS).encode())  # both parts are optional in the contract
    assert (old.assessment, old.comparison, old.trace) == (FACTS, [], [])


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        json.dumps({**ANSWER, "notes": "SECRET\x00"}).encode(),
        json.dumps({**ANSWER, "confidence": 2}).encode(),
    ],
)
def test_an_unusable_answer(body: bytes) -> None:
    with pytest.raises(InvalidAnswer) as problem:
        parse_answer(body)
    assert "SECRET" not in str(problem.value)


def test_the_answer_used_here_fits_the_contract() -> None:
    assert list(pre_adjudication_schema("components", "schemas", "Assessment").iter_errors(ANSWER)) == []


@pytest.mark.parametrize("result", [Result(assessment=FACTS), *[Result(failure) for failure in FAILURES]])
def test_the_event_fits_the_contract(result: Result) -> None:
    event = pre_adjudicated(CLAIM.claim_id, uuid4(), result, NOW)
    assert [e.message for e in SCHEMA.iter_errors(event.payload())] == []
    assert event.data["completed_at"] == "2026-12-22T09:30:00Z"
    assert (event.data["status"] == "COMPLETED") is (result.failure is None)


def test_every_failure_of_the_contract_is_known() -> None:
    schema: Any = SCHEMA.schema
    allowed = schema["properties"]["data"]["properties"]["failure_code"]["enum"]
    assert {None, *FAILURES} == set(allowed)
