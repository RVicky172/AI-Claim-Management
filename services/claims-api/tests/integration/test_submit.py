"""Submitting: file checks, one transaction, one event."""

import asyncio
import json
import logging
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import pytest
from eventkit.logs import setup_logging
from jsonschema import Draft202012Validator
from sqlalchemy import text

from claims_api import claims, database

from .conftest import BUCKET, SERVICE, Api, Storage, log_lines, send_file

THREE = [
    {"filename": "private-a.pdf", "content_type": "application/pdf", "size_bytes": 100},
    {"filename": "private-b.png", "content_type": "image/png", "size_bytes": 101},
    {"filename": "private-c.jpg", "content_type": "image/jpeg", "size_bytes": 102},
]
EVENT = json.loads((SERVICE.parents[1] / "shared/contracts/events/claim.submitted.v1.schema.json").read_text("utf-8"))


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    yield
    logging.basicConfig(handlers=[], force=True)


async def assert_still_a_draft(api: Api, claim: dict[str, Any]) -> None:
    read = await api.client.get(f"/v1/claims/{claim['claim_id']}", headers=api.headers("claimant"))
    assert read.json() == claim
    assert await api.count("outbox") == 0
    assert await api.rows("SELECT 1 FROM documents WHERE generation IS NOT NULL") == []


async def test_submitted_claim_and_its_event(api: Api) -> None:
    claim = await api.ready_draft(documents=THREE)
    answer = await api.submit("claimant", claim["claim_id"])
    assert answer.status_code == 202
    submitted = answer.json()
    assert submitted["status"] == "SUBMITTED"
    assert [h["status"] for h in submitted["history"]] == ["DRAFT", "SUBMITTED"]
    assert submitted["history"][1]["at"] == submitted["submitted_at"]
    changed = ("status", "history", "submitted_at")
    assert {k: v for k, v in submitted.items() if k not in changed} == {
        k: v for k, v in claim.items() if k not in changed
    }
    read = await api.client.get(f"/v1/claims/{claim['claim_id']}", headers=api.headers("claimant"))
    assert read.json() == submitted

    [(topic, key, event)] = await api.rows("SELECT topic, key, payload FROM outbox")
    assert (topic, key) == ("claim.submitted.v1", claim["claim_id"])
    Draft202012Validator(EVENT, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(event)
    data = event["data"]
    assert data["claimant_id"] == "claimant"
    assert {k: data[k] for k in ("claim_type", "provider_name", "service_date", "amount_cents", "currency")} == {
        k: claim[k] for k in ("claim_type", "provider_name", "service_date", "amount_cents", "currency")
    }
    files = await api.rows("SELECT id, generation, object_name FROM documents ORDER BY position")
    assert [(d["document_id"], d["generation"], d["uri"]) for d in data["documents"]] == [
        (str(f.id), str(f.generation), f"gs://{BUCKET}/{f.object_name}") for f in files
    ]
    for private in ("Secret description", "private-", "@"):
        assert private not in json.dumps(event)
    assert (await api.rows("SELECT actor FROM claim_history ORDER BY id"))[1].actor == "claimant"


async def test_event_names_the_version_in_storage(api: Api) -> None:
    claim = await api.ready_draft()
    await api.submit("claimant", claim["claim_id"])
    bucket = api.app.state.storage._bucket
    for file in await api.rows("SELECT object_name, generation FROM documents"):
        assert file.generation == bucket.get_blob(file.object_name).generation


async def test_ten_clicks_submit_once(api: Api) -> None:
    claim_id = (await api.ready_draft())["claim_id"]
    answers = await asyncio.gather(*[api.submit("claimant", claim_id) for _ in range(10)])
    answers.append(await api.submit("claimant", claim_id))
    assert {a.status_code for a in answers} == {202}
    assert all(a.json() == answers[0].json() for a in answers)
    assert [await api.count(t) for t in ("outbox", "claim_history")] == [1, 2]


@pytest.mark.parametrize("status", ["NEEDS_REVIEW", "APPROVED", "REJECTED"])
async def test_decided_claim_stays_as_it_is(api: Api, storage: Storage, status: str) -> None:
    claim_id = (await api.create("claimant")).json()["claim"]["claim_id"]  # no files: storage must not matter
    async with api.app.state.engine.begin() as connection:
        await connection.execute(text("UPDATE claims SET status = :status"), {"status": status})
    answer = await api.submit("claimant", claim_id)
    assert (answer.status_code, answer.json()["status"]) == (202, status)
    assert [await api.count(t) for t in ("outbox", "claim_history")] == [0, 1]


async def test_only_the_owner_may_submit(api: Api) -> None:
    claim = await api.ready_draft()
    claim_id = claim["claim_id"]
    answers = [
        await api.submit("claimant2", claim_id),
        await api.submit("adjudicator", claim_id, role="adjudicator", claim_types=["MEDICAL", "DENTAL", "OPTICAL"]),
        await api.submit("admin", claim_id, role="admin"),
        await api.submit("claimant", uuid4()),
        await api.submit("claimant", "not-an-id"),
    ]
    problems = [{k: v for k, v in a.json().items() if k != "trace_id"} for a in answers]
    assert {a.status_code for a in answers} == {404}
    assert all(p == problems[0] for p in problems)
    assert (await api.client.post(f"/v1/claims/{claim_id}/submit")).status_code == 401
    await assert_still_a_draft(api, claim)


async def test_missing_file_is_named_and_can_follow(api: Api) -> None:
    created = (await api.create("claimant", documents=THREE)).json()
    claim, uploads = created["claim"], created["uploads"]
    await send_file(uploads[0])
    await send_file(uploads[2])
    refused = await api.submit("claimant", claim["claim_id"])
    assert (refused.status_code, refused.json()["code"]) == (409, "DOCUMENTS_MISSING")
    assert [e["field"] for e in refused.json()["errors"]] == ["documents.1"]
    await assert_still_a_draft(api, claim)
    await send_file(uploads[1])
    assert (await api.submit("claimant", claim["claim_id"])).status_code == 202


async def test_every_wrong_file_is_named(api: Api) -> None:
    """The stand-in lets wrong files in. The real storage refuses a wrong size or type, but never looks inside."""
    created = (await api.create("claimant", documents=THREE)).json()
    claim, uploads = created["claim"], created["uploads"]
    await send_file(uploads[0], b"just text".ljust(100))
    await send_file(uploads[1])
    await send_file(uploads[2], b"\xff\xd8\xff")  # right start, wrong size
    refused = await api.submit("claimant", claim["claim_id"])
    assert (refused.status_code, refused.json()["code"]) == (422, "DOCUMENT_CONTENT_MISMATCH")
    assert [e["field"] for e in refused.json()["errors"]] == ["documents.0", "documents.2"]
    assert "new claim" in refused.json()["title"]
    await assert_still_a_draft(api, claim)


async def test_empty_file_and_other_stored_type_are_wrong(api: Api) -> None:
    created = (await api.create("claimant", documents=THREE[:2])).json()
    await send_file(created["uploads"][0], b"")
    await send_file(created["uploads"][1], None, **{"Content-Type": "image/jpeg"})
    refused = await api.submit("claimant", created["claim"]["claim_id"])
    assert refused.status_code == 422
    assert [e["field"] for e in refused.json()["errors"]] == ["documents.0", "documents.1"]


async def test_only_the_first_bytes_are_read(api: Api) -> None:
    claim = await api.ready_draft(documents=[{**THREE[0], "size_bytes": 5 * 1024 * 1024}, THREE[1]])
    read: list[tuple[int, int]] = []

    def note(response: Any, **_: Any) -> None:
        if "alt=media" in response.url:
            read.append((response.status_code, int(response.headers["Content-Length"])))

    api.app.state.storage._client._http.hooks["response"].append(note)
    assert (await api.submit("claimant", claim["claim_id"])).status_code == 202
    assert read == [(206, 16), (206, 16)]


@pytest.mark.parametrize(
    ("module", "name"),
    [
        (database, "mark_submitted"),
        (database, "save_generations"),
        (database, "add_history"),
        (claims, "add_event"),
    ],
)
async def test_all_or_nothing(api: Api, monkeypatch: pytest.MonkeyPatch, module: Any, name: str) -> None:
    claim = await api.ready_draft()
    original: Callable[..., Any] = getattr(module, name)

    async def write_then_crash(*arguments: Any) -> None:
        await original(*arguments)
        raise RuntimeError("crash right after this write")

    with monkeypatch.context() as broken:
        broken.setattr(module, name, write_then_crash)
        assert (await api.submit("claimant", claim["claim_id"])).status_code == 500
    await assert_still_a_draft(api, claim)
    assert (await api.submit("claimant", claim["claim_id"])).status_code == 202


async def test_hanging_storage_keeps_the_draft(api: Api, storage: Storage) -> None:
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(5))  # as on a machine with one CPU
    claim = await api.ready_draft()
    claim_id = claim["claim_id"]
    await storage.pause()
    try:
        started = time.monotonic()
        waiting = [asyncio.create_task(api.submit("claimant", claim_id)) for _ in range(10)]
        await asyncio.sleep(0.5)
        reading = time.monotonic()
        await assert_still_a_draft(api, claim)
        assert time.monotonic() - reading < 1
        assert not any(task.done() for task in waiting)
        answers = await asyncio.gather(*waiting)
        assert time.monotonic() - started < 5
    finally:
        await storage.resume()
    assert {(a.status_code, a.json()["code"]) for a in answers} == {(503, "STORAGE_UNAVAILABLE")}
    await assert_still_a_draft(api, claim)
    end = time.monotonic() + 10
    while (await api.submit("claimant", claim_id)).status_code != 202:
        assert time.monotonic() < end
        await asyncio.sleep(0.2)


async def test_log_has_the_claim_id_but_nothing_private(api: Api, capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-api")
    private_clinic: dict[str, Any] = {"documents": THREE, "provider_name": "Sample Private Clinic"}
    good = await api.ready_draft(**private_clinic)
    bad = (await api.create("claimant", **private_clinic)).json()
    for upload in bad["uploads"]:
        await send_file(upload, b"text")
    empty = (await api.create("claimant", **private_clinic)).json()
    claim_ids = [good["claim_id"], bad["claim"]["claim_id"], empty["claim"]["claim_id"]]
    answers = [await api.submit("claimant", claim_id) for claim_id in claim_ids]
    assert [a.status_code for a in answers] == [202, 422, 409]
    output = capsys.readouterr().out
    lines = [line for line in log_lines(output) if line.get("route") == "/v1/claims/{claim_id}/submit"]
    assert [(line["claim_id"], line["status"]) for line in lines] == list(zip(claim_ids, [202, 422, 409], strict=True))
    for private in ("private-", "Private", "Secret", "X-Goog"):
        assert private not in output + answers[1].text + answers[2].text
