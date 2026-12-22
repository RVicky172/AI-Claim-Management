"""The agent's steps: what each one gets, the one repeat, the comparison, the trace. Nothing leaves this computer."""

import asyncio
import json
from typing import Any

import langsmith
import langsmith.utils
import pytest
from jsonschema import Draft202012Validator

from ai_pre_adjudication.compare import Claimed, compare
from ai_pre_adjudication.documents import Document
from ai_pre_adjudication.facts import Compared, Facts, Reading, Seen, to_facts
from tests.conftest import SAMPLES, Bucket, client, pdf
from tests.test_facts import SEEN

URL = "/v1/assessments"
CLAIM = {
    "provider_name": "SAMPLE dental-clinic",
    "service_date": "2026-12-06",
    "amount_cents": 118050,
    "currency": "USD",
    "submitted_at": "2026-12-20T10:15:30Z",
}
GOOD = Reading(Seen.model_validate(SEEN), 1200, 150)
WRONG = Reading(None, 1200, 7)


class Scripted:
    model, prompt_version = "m", "v1"

    def __init__(self, *answers: Reading) -> None:
        self.answers, self.given = list(answers), list[tuple[Any, ...]]()
        self.traced: list[bool | str] = []

    async def read(self, *given: Any) -> Reading:
        self.given.append(given)
        self.traced.append(langsmith.utils.tracing_is_enabled())
        return self.answers.pop(0)


async def test_the_steps_and_what_they_report(bucket: Bucket, contract: dict[str, Any]) -> None:
    async with client(bucket, Scripted(GOOD)) as api:
        answer = (await api.post(URL, json={**bucket.request(pdf()), "claim": CLAIM})).json()
    schema = {**contract["components"]["schemas"]["Assessment"], "components": contract["components"]}
    assert [e.message for e in Draft202012Validator(schema).iter_errors(answer)] == []
    trace = [(s["step"], s["attempt"], s["result"], s["input_tokens"], s["output_tokens"]) for s in answer["trace"]]
    assert trace == [
        ("load", 1, "OK", None, None),
        ("extract", 1, "OK", 1200, 150),
        ("check", 1, "OK", None, None),
        ("compare", 1, "OK", None, None),
        ("report", 1, "OK", None, None),
    ]
    assert "Sample" not in json.dumps(answer["trace"])
    assert [c["agrees"] for c in answer["comparison"]] == [True] * 4


async def test_the_reader_never_sees_what_the_claimant_said(bucket: Bucket) -> None:
    reader = Scripted(GOOD)
    async with client(bucket, reader) as api:
        await api.post(URL, json={**bucket.request(pdf()), "claim": {**CLAIM, "provider_name": "MARKER"}})
    [(claim_type, documents, deadline)] = reader.given
    assert (claim_type, [type(d) for d in documents]) == ("DENTAL", [Document])
    assert isinstance(deadline, float)


async def test_without_a_claim_nothing_is_compared(bucket: Bucket) -> None:
    async with client(bucket, Scripted(GOOD)) as api:
        response = await api.post(URL, json=bucket.request(pdf()))
    assert (response.status_code, response.json()["comparison"]) == (200, [])


async def test_a_wrong_form_is_asked_for_once_more(bucket: Bucket) -> None:
    async with client(bucket, Scripted(WRONG, GOOD)) as api:
        answer = (await api.post(URL, json=bucket.request(pdf()))).json()
    steps = [(s["step"], s["attempt"], s["result"]) for s in answer["trace"]]
    assert steps[1:5] == [("extract", 1, "OK"), ("check", 1, "WRONG_FORM"), ("extract", 2, "OK"), ("check", 2, "OK")]
    reader = Scripted(WRONG, WRONG, GOOD)
    async with client(bucket, reader) as api:
        response = await api.post(URL, json=bucket.request(pdf()))
    assert (response.status_code, response.json()["code"], len(reader.given)) == (503, "MODEL_UNAVAILABLE", 2)


async def test_no_second_call_without_enough_time(bucket: Bucket, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ai_pre_adjudication.main.REQUEST_SECONDS", 9.0)
    reader = Scripted(WRONG, GOOD)
    async with client(bucket, reader) as api:
        assert (await api.post(URL, json=bucket.request(pdf()))).status_code == 503
    assert len(reader.given) == 1


async def test_nothing_is_sent_to_a_tracing_service(bucket: Bucket, monkeypatch: pytest.MonkeyPatch) -> None:
    """LangGraph brings LangSmith, which reports every step to an outside service if these variables say so."""
    # LANGCHAIN_TRACING, without V2, is not here: LangChain refuses to run with it, so nothing is sent then either.
    for name in ("LANGSMITH_TRACING", "LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2"):
        monkeypatch.setenv(name, "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "x")
    made: list[object] = []
    monkeypatch.setattr(langsmith.Client, "__init__", lambda self, *_, **__: made.append(self))
    langsmith.utils.get_env_var.cache_clear()  # type: ignore[attr-defined]
    try:
        assert langsmith.utils.tracing_is_enabled()  # outside our graph the variables do work
        reader = Scripted(GOOD)
        async with client(bucket, reader) as api:
            assert (await api.post(URL, json=bucket.request(pdf()))).status_code == 200
    finally:
        monkeypatch.undo()
        langsmith.utils.get_env_var.cache_clear()  # type: ignore[attr-defined]
    assert (reader.traced, made) == ([False], [])


def facts(**change: Any) -> Facts:
    return to_facts(Seen.model_validate({**SEEN, **change}), "m", "v1")


@pytest.mark.parametrize(
    ("claimed", "found", "field", "agrees"),
    [
        ({"provider_name": "Other Clinic"}, {}, "provider_name", False),
        ({}, {"provider_name": None}, "provider_name", False),
        ({"provider_name": "--"}, {"provider_name": "!"}, "provider_name", False),
        ({"service_date": "2026-12-07"}, {}, "service_date", False),
        ({"amount_cents": 118049}, {}, "amount_cents", True),
        ({"amount_cents": 118051}, {}, "amount_cents", False),
        ({}, {"invoice_total": None}, "amount_cents", False),
        ({}, {"currency": "EUR"}, "currency", False),
        ({}, {"currency": None}, "currency", False),
    ],
)
def test_comparison(claimed: dict[str, Any], found: dict[str, Any], field: str, agrees: bool) -> None:
    result: dict[str, Compared] = {
        c.field: c for c in compare(Claimed.model_validate({**CLAIM, **claimed}), facts(**found))
    }
    assert list(result) == ["provider_name", "service_date", "amount_cents", "currency"]
    assert result[field].agrees is agrees
    assert all(c.agrees for name, c in result.items() if name != field)


async def test_all_samples_give_the_facts_they_gave_before(bucket: Bucket) -> None:
    async def one(name: str) -> None:
        sample = json.loads((SAMPLES / name / "claim.json").read_text("utf-8"))
        own = Bucket()
        body = own.request(*[(SAMPLES / name / file).read_bytes() for file in sample["documents"]])
        for reference, file in zip(body["documents"], sample["documents"], strict=True):
            kinds = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}
            reference["content_type"] = kinds[file.rsplit(".", 1)[1]]
        async with client(own) as api:
            answer = (await api.post(URL, json=body)).json()
        expected = json.loads((SAMPLES / name / "facts.json").read_text("utf-8"))
        ignored = {"comparison", "trace", "model", "prompt_version"}
        assert {k: v for k, v in answer.items() if k not in ignored} == {
            k: v for k, v in expected.items() if k not in ignored
        }, name

    names = sorted(p.parent.name for p in SAMPLES.glob("*/facts.json"))
    assert len(names) == 7
    await asyncio.gather(*map(one, names))
