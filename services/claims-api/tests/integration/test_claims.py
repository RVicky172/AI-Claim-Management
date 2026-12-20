import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from claims_api import database

from .conftest import BODY, Api


async def test_created_claim_can_be_read_again(api: Api) -> None:
    created = await api.create("claimant")
    assert created.status_code == 201
    claim = created.json()["claim"]
    assert claim["status"] == "DRAFT"
    assert [h["status"] for h in claim["history"]] == ["DRAFT"]
    assert {k: claim[k] for k in BODY if k != "documents"} == {k: v for k, v in BODY.items() if k != "documents"}
    assert [{k: v for k, v in d.items() if k != "document_id"} for d in claim["documents"]] == BODY["documents"]

    read = await api.client.get(created.headers["Location"], headers=api.headers("claimant"))
    assert (read.status_code, read.json()) == (200, claim)


async def test_owner_and_history_come_from_the_token(api: Api) -> None:
    await api.create("claimant")
    async with api.app.state.engine.connect() as connection:
        query = (
            "SELECT c.claimant_id, h.actor, h.at = c.created_at FROM claims c JOIN claim_history h ON h.claim_id = c.id"
        )
        assert (await connection.execute(text(query))).all() == [("claimant", "claimant", True)]
        names = (await connection.execute(text("SELECT object_name, claim_id, id FROM documents"))).all()
    assert all(name == f"claims/{claim}/{document}" for name, claim, document in names)


async def test_nobody_else_learns_that_a_draft_exists(api: Api) -> None:
    address = (await api.create("claimant")).headers["Location"]
    others = [
        api.headers("claimant2"),
        api.headers("adjudicator", role="adjudicator", claim_types=["MEDICAL", "DENTAL", "OPTICAL"]),
        api.headers("admin", role="admin"),
    ]
    answers = [await api.client.get(address, headers=h) for h in others]
    answers.append(await api.client.get(f"/v1/claims/{uuid4()}", headers=api.headers("claimant")))
    answers.append(await api.client.get("/v1/claims/not-an-id", headers=api.headers("claimant")))
    problems = [{k: v for k, v in a.json().items() if k != "trace_id"} for a in answers]
    assert {a.status_code for a in answers} == {404}
    assert all(p == problems[0] for p in problems)


async def test_wrong_fields_are_named_and_nothing_is_saved(api: Api) -> None:
    response = await api.create("claimant", amount_cents=0, provider_name=" ", surprise=1)
    assert response.status_code == 422
    assert {e["field"] for e in response.json()["errors"]} == {"amount_cents", "provider_name", "surprise"}
    assert await api.count("claims") == 0


async def test_ten_clicks_at_once_make_one_claim(api: Api) -> None:
    key = uuid4()
    answers = await asyncio.gather(*[api.create("claimant", key) for _ in range(10)])
    assert {a.status_code for a in answers} == {201}
    answers.append(await api.create("claimant", key))
    assert all(a.json()["claim"] == answers[0].json()["claim"] for a in answers)
    assert all(len(a.json()["uploads"]) == 2 for a in answers)
    assert [await api.count(t) for t in ("claims", "documents", "claim_history")] == [1, 2, 1]


async def test_key_with_other_content_is_refused(api: Api) -> None:
    key = uuid4()
    await api.create("claimant", key)
    response = await api.create("claimant", key, amount_cents=1)
    assert (response.status_code, response.json()["code"]) == (409, "IDEMPOTENCY_KEY_REUSED")
    assert await api.count("claims") == 1


async def test_same_key_of_another_user_is_independent(api: Api) -> None:
    key = uuid4()
    first, second = await api.create("claimant", key), await api.create("claimant2", key)
    assert first.json()["claim"]["claim_id"] != second.json()["claim"]["claim_id"]


@pytest.mark.parametrize("key", [{}, {"Idempotency-Key": "not-a-uuid"}])
async def test_key_is_required(api: Api, key: dict[str, str]) -> None:
    response = await api.client.post("/v1/claims", json=BODY, headers={**api.headers("claimant"), **key})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"].lower() == "idempotency-key"


async def test_all_or_nothing(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fail(connection: AsyncConnection, *_: object) -> None:
        raise RuntimeError("crash after claim and documents were written")

    monkeypatch.setattr(database, "add_history", fail)
    assert (await api.create("claimant")).status_code == 500
    assert [await api.count(t) for t in ("claims", "documents", "claim_history")] == [0, 0, 0]
