"""The list of one's own claims, page by page."""

import base64
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import event, text

from claims_api import claims
from claims_api.auth import Caller, Role
from claims_api.claims import NewClaim

from .conftest import BODY, Api

START = datetime(2026, 12, 1, 8, tzinfo=UTC)


async def save(api: Api, user: str, count: int, *, first: int = 0, at_once: int = 1) -> list[str]:
    """Claims one minute apart, `at_once` of them with the same time. Returns the IDs, newest first."""
    caller, saved = Caller(user, Role.CLAIMANT, frozenset()), []
    for number in range(first, first + count):
        time = START + timedelta(minutes=number // at_once)
        claim, _ = await claims.create_claim(api.app.state.engine, caller, uuid4(), NewClaim(**BODY), time)
        saved.append((-time.timestamp(), claim.claim_id))
    return [str(claim_id) for _, claim_id in sorted(saved)]


async def pages(api: Api, user: str, **query: Any) -> list[list[str]]:
    found: list[list[str]] = []
    cursor: dict[str, str] = {}
    while len(found) < 10:  # so that a mistake cannot turn pages for ever
        answer = await api.list_claims(user, **query, **cursor)
        assert answer.status_code == 200
        found.append([c["claim_id"] for c in answer.json()["items"]])
        if answer.json()["next_cursor"] is None:
            return found
        cursor = {"cursor": answer.json()["next_cursor"]}
    raise AssertionError("the list does not end")


async def test_own_claims_in_every_status_as_when_read_alone(api: Api) -> None:
    mine = await save(api, "claimant", 5)
    await save(api, "claimant2", 2)
    async with api.app.state.engine.begin() as connection:
        for claim_id, status in zip(mine, ["DRAFT", "SUBMITTED", "NEEDS_REVIEW", "APPROVED", "REJECTED"], strict=True):
            change = text("UPDATE claims SET status = :status WHERE id = CAST(:id AS uuid)")
            await connection.execute(change, {"status": status, "id": claim_id})
    items = (await api.list_claims("claimant")).json()["items"]
    assert [c["claim_id"] for c in items] == mine
    assert len({c["status"] for c in items}) == 5
    for item in items:
        alone = await api.client.get(f"/v1/claims/{item['claim_id']}", headers=api.headers("claimant"))
        assert alone.json() == item


async def test_nothing_yet(api: Api) -> None:
    assert (await api.list_claims("claimant")).json() == {"items": [], "next_cursor": None}


@pytest.mark.parametrize("at_once", [1, 7, 45])
async def test_every_claim_once(api: Api, at_once: int) -> None:
    mine = await save(api, "claimant", 45, at_once=at_once)
    found = await pages(api, "claimant")
    assert [len(page) for page in found] == [20, 20, 5]
    assert sum(found, []) == mine


async def test_exactly_full_last_page(api: Api) -> None:
    await save(api, "claimant", 4)
    assert [len(page) for page in await pages(api, "claimant", limit=2)] == [2, 2]


async def test_new_claim_does_not_move_the_next_page(api: Api) -> None:
    mine = await save(api, "claimant", 6)
    first = (await api.list_claims("claimant", limit=3)).json()
    await save(api, "claimant", 2, first=100)
    second = (await api.list_claims("claimant", limit=3, cursor=first["next_cursor"])).json()
    assert [c["claim_id"] for c in first["items"] + second["items"]] == mine


@pytest.mark.parametrize(("limit", "good"), [(1, True), (50, True), (0, False), (51, False), ("many", False)])
async def test_limit(api: Api, limit: object, good: bool) -> None:
    await save(api, "claimant", 2)
    answer = await api.list_claims("claimant", limit=limit)
    assert answer.status_code == (200 if good else 422)
    if not good:
        assert [e["field"] for e in answer.json()["errors"]] == ["limit"]


def encoded(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode()).decode()


@pytest.mark.parametrize(
    "cursor",
    [
        "",
        "invented",
        "ü",
        "%00",
        encoded("2026-12-01T08:00:00+00:00"),
        encoded(f"yesterday {uuid4()}"),
        encoded(f"2026-12-01T08:00:00 {uuid4()}"),  # no time zone
        encoded(f"0001-01-01T00:00:00+14:00 {uuid4()}"),  # before the first possible time
        encoded("2026-12-01T08:00:00+00:00 ' OR 1=1"),
        encoded(f"2026-12-01T08:00:00+00:00 {uuid4()}") + "x",
        "A" * 5000,
    ],
)
async def test_damaged_cursor(api: Api, cursor: str) -> None:
    answer = await api.list_claims("claimant", cursor=cursor)
    assert answer.status_code == 422
    assert [e["field"] for e in answer.json()["errors"]] == ["cursor"]


async def test_staff_and_borrowed_cursors_show_only_own_claims(api: Api) -> None:
    await save(api, "claimant", 5)
    own = await save(api, "adjudicator", 1)
    cursor = (await api.list_claims("claimant", limit=1)).json()["next_cursor"]
    assert (await api.list_claims("claimant2", cursor=cursor)).json()["items"] == []
    for user, role, expected in (("adjudicator", "adjudicator", own), ("admin", "admin", [])):
        headers = api.headers(user, role=role, claim_types=["MEDICAL", "DENTAL", "OPTICAL"])
        answer = await api.client.get("/v1/claims", headers=headers)
        assert [c["claim_id"] for c in answer.json()["items"]] == expected
    assert (await api.client.get("/v1/claims")).status_code == 401


async def test_long_pages_need_no_more_queries(api: Api) -> None:
    await save(api, "claimant", 50)
    queries: list[str] = []
    engine = api.app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", lambda *a: queries.append(a[2]))
    counts = []
    for limit in (1, 50):
        queries.clear()
        assert len((await api.list_claims("claimant", limit=limit)).json()["items"]) == limit
        counts.append(len(queries))
    assert counts == [3, 3]
