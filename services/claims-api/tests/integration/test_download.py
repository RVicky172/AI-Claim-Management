"""Who may open a document, and what happens if the address cannot be signed."""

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

from .conftest import Api

STAFF: dict[str, dict[str, Any]] = {
    "all groups": {"role": "adjudicator", "claim_types": ["MEDICAL", "DENTAL", "OPTICAL"]},
    "dental": {"role": "adjudicator", "claim_types": ["DENTAL"]},
    "medical": {"role": "adjudicator", "claim_types": ["MEDICAL"]},
    "no groups": {"role": "adjudicator"},
    "admin": {"role": "admin"},
    "claimant with groups": {"claim_types": ["DENTAL"]},
}


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    yield
    logging.basicConfig(handlers=[], force=True)


async def submitted(api: Api, user: str = "claimant", **change: Any) -> tuple[str, str]:
    """IDs of a submitted dental claim and its first document."""
    claim = await api.ready_draft(user, **change)
    assert (await api.submit(user, claim["claim_id"])).status_code == 202
    return claim["claim_id"], claim["documents"][0]["document_id"]


async def test_owner_opens_the_file_that_was_sent(api: Api) -> None:
    claim_id, document_id = await submitted(api)
    answer = await api.open_document("claimant", claim_id, document_id)
    assert answer.status_code == 200
    async with httpx.AsyncClient() as browser:
        file = await browser.get(answer.json()["url"])
    assert (file.status_code, len(file.content), file.content[:5]) == (200, 1538, b"%PDF-")


@pytest.mark.parametrize(
    ("who", "may"),
    [
        ("all groups", True),
        ("dental", True),
        ("medical", False),
        ("no groups", False),
        ("admin", True),
        ("claimant with groups", False),
    ],
)
async def test_staff_open_submitted_claims_they_review(api: Api, who: str, may: bool) -> None:
    claim_id, document_id = await submitted(api)
    assert (await api.open_document("somebody", claim_id, document_id, **STAFF[who])).status_code == (
        200 if may else 404
    )
    draft = await api.ready_draft()
    refused = await api.open_document("somebody", draft["claim_id"], draft["documents"][0]["document_id"], **STAFF[who])
    assert refused.status_code == 404


async def test_adjudicator_opens_own_claim_of_any_type(api: Api) -> None:
    claim_id, document_id = await submitted(api, "adjudicator")
    assert (await api.open_document("adjudicator", claim_id, document_id, **STAFF["medical"])).status_code == 200


async def test_every_reason_for_not_found_looks_the_same(api: Api) -> None:
    claim_id, document_id = await submitted(api)
    other_claim, other_document = await submitted(api)
    answers = [
        await api.open_document("claimant2", claim_id, document_id),
        await api.open_document("claimant", uuid4(), document_id),
        await api.open_document("claimant", claim_id, uuid4()),
        await api.open_document("claimant", claim_id, other_document),
        await api.open_document("claimant", other_claim, document_id),
        await api.open_document("claimant", claim_id, "not-an-id"),
    ]
    problems = [{k: v for k, v in a.json().items() if k != "trace_id"} for a in answers]
    assert {a.status_code for a in answers} == {404}
    assert all(p == problems[0] for p in problems)
    address = f"/v1/claims/{claim_id}/documents/{document_id}/download-url"
    assert (await api.client.get(address)).status_code == 401


async def test_owner_waits_until_the_claim_is_submitted(api: Api) -> None:
    draft = await api.ready_draft()
    claim_id, document_id = draft["claim_id"], draft["documents"][0]["document_id"]
    refused = await api.open_document("claimant", claim_id, document_id)
    assert (refused.status_code, refused.json()["code"]) == (409, "CLAIM_NOT_SUBMITTED")
    await api.submit("claimant", claim_id)
    assert (await api.open_document("claimant", claim_id, document_id)).status_code == 200


async def test_hanging_signature_stops_nothing_else(
    api: Api, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    setup_logging("claims-api")
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(5))  # as on a machine with one CPU
    claim_id, document_id = await submitted(api)

    def hang(message: bytes) -> bytes:
        time.sleep(4.5)
        raise RuntimeError("private detail")

    with monkeypatch.context() as broken:
        broken.setattr(api.app.state.storage.signer, "sign_bytes", hang)
        started = time.monotonic()
        waiting = [asyncio.create_task(api.open_document("claimant", claim_id, document_id)) for _ in range(10)]
        await asyncio.sleep(0.5)
        reading = time.monotonic()
        assert len((await api.list_claims("claimant")).json()["items"]) == 1
        assert time.monotonic() - reading < 1
        assert not any(task.done() for task in waiting)
        answers = await asyncio.gather(*waiting)
        assert time.monotonic() - started < 5
    assert {(a.status_code, a.json()["code"]) for a in answers} == {(503, "STORAGE_UNAVAILABLE")}
    await asyncio.sleep(1)  # the hanging threads end
    good = await api.open_document("claimant", claim_id, document_id)
    assert good.status_code == 200
    cursor = (await api.list_claims("claimant", limit=1, cursor="private-cursor")).status_code
    assert cursor == 422

    output = capsys.readouterr().out
    for private in ("private", "X-Goog", "photo.png"):
        assert private not in output + "".join(a.text for a in answers)
