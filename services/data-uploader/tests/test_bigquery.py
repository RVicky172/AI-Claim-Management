"""Rows for BigQuery, with a pretended BigQuery. The tables are those of infra/bigquery/."""

import asyncio
import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest

from data_uploader import bigquery
from data_uploader.bigquery import Export, FinishedRun, NotSent, run_row, step_rows
from tests.conftest import ANSWER, CLAIM, COPIES, FACTS, ROOT, SUBMITTED

START = datetime(2026, 12, 22, 9, 30, tzinfo=UTC)
TABLES = {
    name: json.loads((ROOT / f"infra/bigquery/{name}.json").read_text("utf-8")) for name in ("runs", "agent_steps")
}


def finished(**change: Any) -> FinishedRun:
    run = FinishedRun(
        run_id=uuid4(),
        claim=CLAIM.model_dump(mode="json"),
        copies=[copy.model_dump(mode="json") for copy in COPIES],
        status="COMPLETED",
        failure_code=None,
        assessment=FACTS,
        comparison=ANSWER["comparison"],
        trace=ANSWER["trace"],
        started_at=START,
        completed_at=START + timedelta(seconds=2),
    )
    return replace(run, **change)


UNAVAILABLE: dict[str, Any] = {
    "status": "UNAVAILABLE",
    "failure_code": "AGENT_UNAVAILABLE",
    "assessment": None,
    "comparison": [],
    "trace": [],
}


class Google:
    """Accepts rows like BigQuery. `refuse`: run IDs whose row in `runs` is refused inside a 200 answer."""

    def __init__(self) -> None:
        self.rows: dict[str, list[tuple[str, dict[str, Any]]]] = {"runs": [], "agent_steps": []}
        self.status, self.refuse, self.headers = 200, set[str](), list[httpx.Headers]()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.headers.append(request.headers)
        assert request.url.path.startswith("/bigquery/v2/projects/p/datasets/d/tables/")
        table, body = request.url.path.split("/")[-2], json.loads(request.content)
        if self.status != 200:
            return httpx.Response(self.status, json={"error": "SECRET"})
        assert body["skipInvalidRows"] is True
        errors = []
        for index, row in enumerate(body["rows"]):
            if table == "runs" and row["json"]["run_id"] in self.refuse:
                errors.append(
                    {"index": index, "errors": [{"location": "notes", "message": "SECRET", "reason": "invalid"}]}
                )
            else:
                self.rows[table].append((row["insertId"], row["json"]))
        return httpx.Response(200, json={"insertErrors": errors} if errors else {})


class Memory:
    def __init__(self, *runs: FinishedRun) -> None:
        self.waiting = list(runs)
        self.crash = False

    async def not_exported(self, limit: int) -> list[FinishedRun]:
        return self.waiting[:limit]

    async def exported(self, run_ids: Sequence[UUID]) -> None:
        if self.crash:
            raise ConnectionError("the service stopped")
        self.waiting = [run for run in self.waiting if run.run_id not in run_ids]


def export(store: Memory, google: Google, **options: Any) -> Export:
    client = httpx.AsyncClient(transport=httpx.MockTransport(google))
    return Export(store, client, "https://bigquery.test", "p.d", options.get("token"))


def fits(schema: list[dict[str, Any]], row: dict[str, Any]) -> None:
    columns = {column["name"]: column for column in schema}
    assert set(row) == set(columns)
    for name, column in columns.items():
        assert row[name] is not None or column["mode"] == "NULLABLE", name
        if column["type"] == "RECORD":
            for inner in row[name]:
                assert set(inner) == {field["name"] for field in column["fields"]}, name


@pytest.mark.parametrize("change", [{}, UNAVAILABLE], ids=["completed", "unavailable"])
async def test_a_run_and_its_steps_become_rows_of_the_tables(change: dict[str, Any]) -> None:
    run, google = finished(**change), Google()
    store = Memory(run)
    assert await export(store, google).send_batch() == (1, 1)
    [(key, row)] = google.rows["runs"]
    fits(TABLES["runs"], row)
    assert (key, row["claimed_amount_cents"], row["status"]) == (str(run.run_id), 18000, run.status)
    assert row["confidence"] == (None if change else 0.97)
    steps = [step for _, step in google.rows["agent_steps"]]
    for step in steps:
        fits(TABLES["agent_steps"], step)
    assert [(s["position"], s["step"], s["input_tokens"]) for s in steps] == (
        [] if change else [(1, "load", None), (2, "extract", 1200)]
    )
    assert store.waiting == []


def test_no_column_can_hold_who_the_claimant_is() -> None:
    private = ("claimant", "email", "user", "file_name", "description_of", "text")
    names = [column["name"] for schema in TABLES.values() for column in schema]
    assert [n for n in names if any(word in n for word in private)] == []
    # Even if our database held more than it does, only the named columns leave it.
    claim = {**CLAIM.model_dump(mode="json"), "claimant_id": "MARKER", "description": "MARKER", "file_name": "MARKER"}
    run = finished(
        claim=claim, assessment={**FACTS, "raw_text": "MARKER"}, trace=[{**ANSWER["trace"][0], "x": "MARKER"}]
    )
    assert "MARKER" not in json.dumps([run_row(run), *step_rows(run)])
    assert SUBMITTED["data"]["claimant_id"] not in json.dumps(run_row(run))


async def test_a_repeat_has_the_same_keys() -> None:
    store, google = Memory(finished()), Google()
    store.crash = True
    with pytest.raises(ConnectionError):
        await export(store, google).send_batch()
    store.crash = False
    await export(store, google).send_batch()
    for rows in google.rows.values():
        keys = [key for key, _ in rows]
        assert keys[: len(keys) // 2] == keys[len(keys) // 2 :]
        assert len(set(keys)) == len(keys) // 2


async def test_a_refused_row_waits_and_the_others_are_stored(caplog: pytest.LogCaptureFixture) -> None:
    bad, good = finished(), finished()
    store, google = Memory(bad, good), Google()
    google.refuse = {str(bad.run_id)}
    assert await export(store, google).send_batch() == (2, 1)
    assert store.waiting == [bad]
    [record] = [r for r in caplog.records if r.message == "bigquery_rows_refused"]
    assert (vars(record)["columns"], "SECRET" in str(vars(record))) == (["notes"], False)


@pytest.mark.parametrize("status", [401, 403, 404, 500, 503])
async def test_nothing_is_marked_while_bigquery_does_not_answer(status: int) -> None:
    store, google = Memory(finished()), Google()
    google.status = status
    with pytest.raises(NotSent, match=str(status)):
        await export(store, google).send_batch()
    assert len(store.waiting) == 1


async def test_the_loop_survives_failures_and_sends_later(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(bigquery, "POLL", 0.001)
    monkeypatch.setattr(bigquery, "LONGEST_PAUSE", 0.002)
    store, google, stop = Memory(finished()), Google(), asyncio.Event()
    google.status = 503
    async with asyncio.timeout(5):
        task = asyncio.create_task(export(store, google).run(stop))
        while not [r for r in caplog.records if r.message == "bigquery_unavailable"]:  # noqa: ASYNC110
            await asyncio.sleep(0)
        assert not task.done() and store.waiting
        google.status = 200
        while store.waiting:  # noqa: ASYNC110 - the store is the real signal
            await asyncio.sleep(0)
        stop.set()
        await task
    assert "SECRET" not in str([vars(r) for r in caplog.records])


async def test_the_token_is_sent() -> None:
    google = Google()
    await export(Memory(finished()), google, token=lambda: "a-token").send_batch()
    assert {h["authorization"] for h in google.headers} == {"Bearer a-token"}
    google = Google()
    await export(Memory(finished()), google).send_batch()
    assert not any("authorization" in h for h in google.headers)
