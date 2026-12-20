"""Upload addresses, with a storage stand-in that can hang."""

import asyncio
import logging
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import httpx
import pytest
from eventkit.logs import setup_logging
from sqlalchemy import text

from .conftest import Api, Storage

THREE = [
    {"filename": "private-a.pdf", "content_type": "application/pdf", "size_bytes": 5},
    {"filename": "private-b.png", "content_type": "image/png", "size_bytes": 6},
    {"filename": "private-c.jpg", "content_type": "image/jpeg", "size_bytes": 7},
]


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    yield
    logging.basicConfig(handlers=[], force=True)


async def send(upload: dict[str, Any]) -> None:
    """What the browser does."""
    size = int(upload["headers"]["x-goog-content-length-range"].split(",")[0])
    async with httpx.AsyncClient() as browser:
        response = await browser.request(
            upload["method"], upload["url"], content=b"x" * size, headers=upload["headers"]
        )
    assert response.status_code == 200


def ids(items: list[dict[str, Any]]) -> list[str]:
    return [item["document_id"] for item in items]


async def set_status(api: Api, status: str) -> None:
    async with api.app.state.engine.begin() as connection:
        await connection.execute(text("UPDATE claims SET status = :status"), {"status": status})


@pytest.mark.parametrize("count", [1, 2, 3])
async def test_one_address_per_document_in_order(api: Api, count: int) -> None:
    answer = (await api.create("claimant", documents=THREE[:count])).json()
    documents, uploads = answer["claim"]["documents"], answer["uploads"]
    assert len(uploads) == count
    assert ids(uploads) == ids(documents)
    assert [u["headers"]["Content-Type"] for u in uploads] == [d["content_type"] for d in documents]
    assert [u["headers"]["x-goog-content-length-range"] for u in uploads] == ["5,5", "6,6", "7,7"][:count]


async def test_only_missing_files_get_new_addresses(api: Api) -> None:
    key = uuid4()
    created = (await api.create("claimant", key, documents=THREE)).json()
    claim_id, uploads = created["claim"]["claim_id"], created["uploads"]
    await send(uploads[1])

    renewed = await api.renew("claimant", claim_id)
    assert renewed.status_code == 200
    assert ids(renewed.json()["uploads"]) == ids([uploads[0], uploads[2]])
    repeated = (await api.create("claimant", key, documents=THREE)).json()
    assert repeated["claim"] == created["claim"]
    assert ids(repeated["uploads"]) == ids([uploads[0], uploads[2]])

    for upload in renewed.json()["uploads"]:
        await send(upload)
    assert (await api.renew("claimant", claim_id)).json() == {"uploads": []}
    assert (await api.create("claimant", key, documents=THREE)).json()["uploads"] == []


@pytest.mark.parametrize("status", ["SUBMITTED", "NEEDS_REVIEW", "APPROVED", "REJECTED"])
async def test_no_addresses_after_submitting(api: Api, status: str) -> None:
    key = uuid4()
    claim_id = (await api.create("claimant", key)).json()["claim"]["claim_id"]
    await set_status(api, status)
    refused = await api.renew("claimant", claim_id)
    assert (refused.status_code, refused.json()["code"]) == (409, "CLAIM_NOT_DRAFT")
    repeated = await api.create("claimant", key)
    assert (repeated.status_code, repeated.json()["uploads"]) == (201, [])


async def test_only_the_owner_gets_addresses(api: Api) -> None:
    claim_id = (await api.create("claimant")).json()["claim"]["claim_id"]
    answers = [
        await api.renew("claimant2", claim_id),
        await api.renew("adjudicator", claim_id, role="adjudicator", claim_types=["MEDICAL", "DENTAL", "OPTICAL"]),
        await api.renew("admin", claim_id, role="admin"),
        await api.renew("claimant", uuid4()),
        await api.renew("claimant", "not-an-id"),
    ]
    problems = [{k: v for k, v in a.json().items() if k != "trace_id"} for a in answers]
    assert {a.status_code for a in answers} == {404}
    assert all(p == problems[0] for p in problems)
    assert (await api.client.post(f"/v1/claims/{claim_id}/upload-urls")).status_code == 401


async def test_draft_is_kept_if_signing_fails(
    api: Api, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    setup_logging("claims-api")

    def fail(message: bytes) -> bytes:
        raise RuntimeError(f"private detail {message.decode()}")

    key = uuid4()
    with monkeypatch.context() as broken:
        broken.setattr(api.app.state.storage.signer, "sign_bytes", fail)
        failed = await api.create("claimant", key)
    assert (failed.status_code, failed.json()["code"]) == (503, "STORAGE_UNAVAILABLE")
    assert await api.count("claims") == 1
    again = await api.create("claimant", key)
    assert (again.status_code, len(again.json()["uploads"])) == (201, 2)
    assert await api.count("claims") == 1

    output = capsys.readouterr().out
    assert '"error": "RuntimeError"' in output
    for private in ("private", "X-Goog", "GOOG4", "photo.png"):
        assert private not in output + failed.text


async def test_hanging_storage_stops_nothing_else(
    api: Api, storage: Storage, capsys: pytest.CaptureFixture[str]
) -> None:
    setup_logging("claims-api")
    # As on a machine with one CPU. Checking a sign-in token uses these threads too.
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(5))
    created = await api.create("claimant")
    address, claim_id = created.headers["Location"], created.json()["claim"]["claim_id"]
    assert (await api.renew("claimant", claim_id)).status_code == 200  # opens the connection

    await storage.pause()
    try:
        started = time.monotonic()
        waiting = [asyncio.create_task(api.renew("claimant", claim_id)) for _ in range(10)]
        await asyncio.sleep(0.5)
        reading = time.monotonic()
        assert (await api.client.get(address, headers=api.headers("claimant"))).status_code == 200
        assert time.monotonic() - reading < 1
        assert (await api.client.get("/health/ready")).status_code == 200
        assert not any(task.done() for task in waiting)
        answers = await asyncio.gather(*waiting)
        assert time.monotonic() - started < 5
    finally:
        await storage.resume()
    assert {(a.status_code, a.json()["code"]) for a in answers} == {(503, "STORAGE_UNAVAILABLE")}

    end = time.monotonic() + 10
    while (await api.renew("claimant", claim_id)).status_code != 200:
        assert time.monotonic() < end
        await asyncio.sleep(0.2)
    output = capsys.readouterr().out
    for private in ("X-Goog", "127.0.0.1", "private-name", "photo.png"):
        assert private not in output + "".join(a.text for a in answers)
