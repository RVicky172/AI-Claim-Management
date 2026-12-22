"""The endpoint with pretended storage."""

import asyncio
import json
import logging
import threading
from typing import Any

import httpx
import pytest
from jsonschema import Draft202012Validator

import ai_pre_adjudication.documents
import ai_pre_adjudication.main
from ai_pre_adjudication.documents import Document
from ai_pre_adjudication.facts import Reading, Seen
from ai_pre_adjudication.logs import setup_logging
from tests.conftest import CLAIM_ID, SAMPLES, Bucket, client, pdf
from tests.test_facts import SEEN

URL = "/v1/assessments"
TRACE = "0af7651916cd43dd8448eb211c80319c"
HEADERS = {"traceparent": f"00-{TRACE}-b7ad6b7169203331-01"}
INVOICE = (SAMPLES / "01-dental-approve/invoice.pdf").read_bytes()


class Scripted:
    """A reader that reports a fixed result, after an optional wait."""

    model, prompt_version = "m", "v1"

    def __init__(self, wait: float = 0, **changes: Any) -> None:
        self.wait, self.seen, self.calls = wait, Seen.model_validate({**SEEN, **changes}), 0

    async def read(self, claim_type: str, documents: list[Document], deadline: float) -> Reading:
        self.calls += 1
        await asyncio.sleep(self.wait)
        return Reading(self.seen)


def check(contract: dict[str, Any], name: str, response: httpx.Response) -> None:
    schema = {**contract["components"]["schemas"][name], "components": contract["components"]}
    validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
    assert [e.message for e in validator.iter_errors(response.json())] == []


async def test_facts_in_the_form_of_the_contract(bucket: Bucket, contract: dict[str, Any]) -> None:
    async with client(bucket) as api:
        response = await api.post(URL, json=bucket.request(INVOICE))
    assert response.status_code == 200
    check(contract, "Assessment", response)
    assert response.json()["invoice_total_cents"] == 18000
    assert bucket.downloads == [("claims/x/0", 5)]


@pytest.mark.parametrize(
    "change",
    [
        {"uri": "gs://other-bucket/claims/x/0"},
        {"uri": "gs://claims-documents-2/x"},
        {"uri": "gs://claims-documents/"},
        {"uri": "https://example.com/x"},
        {"generation": "latest"},
        {"content_type": "text/html"},
    ],
)
async def test_a_wrong_request_downloads_nothing(
    bucket: Bucket, contract: dict[str, Any], change: dict[str, str]
) -> None:
    body = bucket.request(INVOICE)
    body["documents"][0] |= change
    async with client(bucket) as api:
        response = await api.post(URL, json=body, headers=HEADERS)
    assert (response.status_code, response.json()["code"]) == (422, "VALIDATION_FAILED")
    assert response.json()["errors"][0]["field"] == f"documents.0.{next(iter(change))}"
    assert response.json()["trace_id"] == TRACE
    check(contract, "Problem", response)
    assert bucket.downloads == []


@pytest.mark.parametrize(
    ("file", "status", "code"),
    [
        (pdf(19), 200, None),
        (pdf(20), 422, "TOO_MANY_PAGES"),
        (b"%PDF-1.7 broken", 422, "DOCUMENT_UNREADABLE"),
        (b"", 422, "DOCUMENT_UNREADABLE"),
        (b"%PDF" + b"x" * 5 * 1024 * 1024, 422, "DOCUMENT_UNREADABLE"),
        (None, 422, "DOCUMENT_NOT_FOUND"),
        (ConnectionError("gs://secret"), 503, "STORAGE_UNAVAILABLE"),
    ],
    ids=["20 pages", "21 pages", "broken", "empty", "too large", "missing", "storage down"],
)
async def test_what_can_be_wrong_with_the_second_file(
    bucket: Bucket, contract: dict[str, Any], file: Any, status: int, code: str | None
) -> None:
    reader, body = Scripted(), bucket.request(INVOICE, b"replaced below")
    bucket.files["claims/x/1", 5] = file
    if file is None:
        del bucket.files["claims/x/1", 5]
    async with client(bucket, reader) as api:
        response = await api.post(URL, json=body)
    assert (response.status_code, response.json().get("code")) == (status, code)
    assert reader.calls == (status == 200)
    if code:
        check(contract, "Problem", response)
    if status == 422 and code != "TOO_MANY_PAGES":
        assert response.json()["errors"][0]["field"] == "documents.1"


async def test_the_whole_request_has_a_time_limit(bucket: Bucket, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_pre_adjudication.main, "REQUEST_SECONDS", 0.05)
    async with client(bucket, Scripted(wait=5)) as api:
        response = await api.post(URL, json=bucket.request(INVOICE))
    assert (response.status_code, response.json()["code"]) == (503, "MODEL_UNAVAILABLE")


async def test_a_slow_request_holds_nobody_up(bucket: Bucket, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_pre_adjudication.documents, "DOWNLOAD_SECONDS", 0.3)
    body, go_on = bucket.request(INVOICE), threading.Event()

    def hang() -> bytes:
        go_on.wait(5)
        return b""

    bucket.files["slow", 5] = hang
    slow = {**body, "documents": [{**body["documents"][0], "uri": "gs://claims-documents/slow"}]}
    async with client(bucket) as api:
        waiting = asyncio.create_task(api.post(URL, json=slow))
        await asyncio.sleep(0.02)
        assert (await api.get("/health/live")).json() == {"status": "ok"}
        assert (await api.post(URL, json=body)).status_code == 200
        assert not waiting.done()
        assert (await waiting).json()["code"] == "STORAGE_UNAVAILABLE"
    go_on.set()


async def test_logs_hold_no_text_from_documents(bucket: Bucket, capsys: pytest.CaptureFixture[str]) -> None:
    class Broken(Scripted):
        async def read(self, claim_type: str, documents: list[Document], deadline: float) -> Reading:
            raise RuntimeError("SECRET from an error")

    before = logging.getLogger().handlers[:]
    setup_logging()
    body = bucket.request(pdf(1, Title="SECRET title"))
    async with client(bucket, Scripted(provider_name="SECRET", notes="SECRET")) as api:
        assert (await api.post(URL, json=body, headers=HEADERS)).status_code == 200
    async with client(bucket, Broken()) as api:
        response = await api.post(URL, json=body)
    bucket.files["claims/x/0", 5] = b"%PDF-1.7 SECRET SECRET"
    async with client(bucket) as api:
        await api.post(URL, json=body)
    logging.getLogger().handlers = before

    assert (response.status_code, response.json()["code"]) == (500, "INTERNAL_ERROR")
    out = capsys.readouterr()
    assert "SECRET" not in out.out + out.err
    assert "gs://" not in out.out
    lines = [json.loads(line) for line in out.out.splitlines()]
    first = lines[0]
    assert (first["claim_id"], first["trace_id"], first["status"]) == (CLAIM_ID, TRACE, 200)
    assert [line["status"] for line in lines if line["message"] == "request"] == [200, 500, 422]
