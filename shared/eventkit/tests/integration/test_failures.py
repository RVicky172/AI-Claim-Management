import asyncio
import base64
import dataclasses
import json
import time
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from eventkit import failures
from eventkit.events import Event, PermanentError

from .conftest import Bench, payload, until

SCHEMA = Path(__file__).resolve().parents[4] / "shared/contracts/events/claims.dead-letter.v1.schema.json"


async def accept(_: Event) -> None:
    pass


async def command(bench: Bench, monkeypatch: pytest.MonkeyPatch, *arguments: str) -> int:
    monkeypatch.setenv("DATABASE_URL", bench.engine.url.render_as_string(hide_password=False))
    return await asyncio.to_thread(failures.main, list(arguments))


async def failed(bench: Bench) -> Any:
    rows = await bench.rows("SELECT * FROM failed_events")
    return rows[0] if rows else None


async def test_invalid_message_is_dead_at_once_and_the_next_is_handled(bench: Bench) -> None:
    seen: list[Event] = []

    async def handle(event: Event) -> None:
        seen.append(event)

    broken = b"not json \x00\xff"
    bench.send(broken, payload(Event.new("t", {})), headers={"odd": b"\xff"})
    async with bench.consuming(handle), bench.relaying():
        await until(lambda: seen)
        copy = json.loads((await bench.read(bench.dead, 1))[0].value())

    row = await failed(bench)
    assert (row.status, row.error_type, row.error_message) == ("DEAD", "InvalidEvent", "Not valid JSON")
    assert (bytes(row.payload), row.topic, row.partition, row.offset) == (broken, bench.topic, 0, 0)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(copy, schema, format_checker=jsonschema.FormatChecker())
    assert base64.b64decode(copy["payload_base64"]) == broken
    assert copy["failure_id"] == str(row.id)


async def test_large_broken_message_does_not_block_the_outbox(bench: Bench) -> None:
    bench.send(b"x" * 990_000)
    async with bench.consuming(accept), bench.relaying():
        copy = json.loads((await bench.read(bench.dead, 1))[0].value())
    assert len(base64.b64decode(copy["payload_base64"])) == failures.LARGEST_COPY
    assert len((await failed(bench)).payload) == 990_000


async def test_permanent_error_is_not_tried_again(bench: Bench) -> None:
    calls = 0

    async def handle(_: Event) -> None:
        nonlocal calls
        calls += 1
        raise PermanentError("the order does not exist")

    bench.send(payload(Event.new("t", {})))
    async with bench.consuming(handle):
        await until(lambda: failed(bench))
        await asyncio.sleep(1)
    assert calls == 1
    assert (await failed(bench)).status == "DEAD"


async def test_failing_event_is_set_aside_retried_and_finally_dead(bench: Bench) -> None:
    calls: list[float] = []
    good: list[float] = []

    async def handle(event: Event) -> None:
        if event.data["bad"]:
            calls.append(time.monotonic())
            raise RuntimeError("a bug")
        good.append(time.monotonic())

    bench.send(payload(Event.new("t", {"bad": True})), payload(Event.new("t", {"bad": False})))
    async with bench.consuming(handle):
        await until(lambda: good)
        assert good[0] - calls[0] < 10
        assert len([c for c in calls if c < good[0]]) == 3
        row = await until(lambda: bench.rows("SELECT * FROM failed_events WHERE status = 'DEAD'"))
    assert len(calls) == 6  # three quick ones and three delayed ones
    assert (row[0].attempts, row[0].error_message) == (6, "a bug")
    assert (await bench.rows("SELECT count(*) FROM outbox"))[0][0] == 1


async def test_delays_grow_as_configured(bench: Bench) -> None:
    async def handle(_: Event) -> None:
        raise RuntimeError("a bug")

    settings = dataclasses.replace(bench.settings, retry_delays=(60, 300, 1800))
    bench.send(payload(Event.new("t", {})))
    async with bench.consuming(handle, settings):
        for expected in settings.retry_delays:
            query = f"SELECT 1 FROM failed_events WHERE next_attempt_at - updated_at = interval '{expected} seconds'"
            await until(lambda query=query: bench.rows(query))
            async with bench.engine.begin() as connection:
                await connection.exec_driver_sql("UPDATE failed_events SET next_attempt_at = now()")
        await until(lambda: bench.rows("SELECT 1 FROM failed_events WHERE status = 'DEAD'"))


async def test_event_recovers_by_itself(bench: Bench) -> None:
    calls = 0

    async def handle(_: Event) -> None:
        nonlocal calls
        calls += 1
        if calls < 5:
            raise RuntimeError("not yet")

    bench.send(payload(Event.new("t", {})))
    async with bench.consuming(handle):
        await until(lambda: bench.rows("SELECT 1 FROM failed_events WHERE status = 'RESOLVED'"))
    assert calls == 5


async def test_list_replay_and_discard(
    bench: Bench, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fixed = False
    seen: list[int] = []

    async def handle(event: Event) -> None:
        if not fixed:
            raise PermanentError("a bug")
        seen.append(event.data["n"])

    async def status(failure_id: str) -> Any:
        return (await bench.rows(f"SELECT * FROM failed_events WHERE id = '{failure_id}'"))[0]

    bench.send(*(payload(Event.new("t", {"n": n})) for n in range(3)))
    async with bench.consuming(handle):
        await until(lambda: bench.rows("SELECT 1 FROM failed_events HAVING count(*) = 3"))
        first, second, third = [str(r.id) for r in await bench.rows('SELECT id FROM failed_events ORDER BY "offset"')]
        assert await command(bench, monkeypatch, "list") == 0
        output = capsys.readouterr().out
        assert all(failure_id in output for failure_id in (first, second, third))
        assert "3 failed event(s)" in output

        fixed = True
        assert await command(bench, monkeypatch, "replay", first, "--by", "alex", "--note", "fixed") == 0
        await until(lambda: seen == [0])
        assert await command(bench, monkeypatch, "discard", second, "--by", "alex", "--note", "test data") == 0
        assert await command(bench, monkeypatch, "replay", "--all-dead", "--by", "alex", "--note", "rest") == 0
        await until(lambda: seen == [0, 2])
        await until(lambda: bench.rows("SELECT 1 FROM failed_events WHERE status = 'RESOLVED' HAVING count(*) = 2"))

    row = await status(first)
    assert (row.handled_by, row.note) == ("alex", "fixed")
    assert (await status(second)).status == "DISCARDED"
    assert await command(bench, monkeypatch, "discard", second, "--by", "a", "--note", "b") == 1


async def test_result_is_ignored_if_a_person_acted_meanwhile(bench: Bench) -> None:
    handling, go_on = asyncio.Event(), asyncio.Event()
    calls = 0

    async def handle(_: Event) -> None:
        nonlocal calls
        calls += 1
        if calls > 3:
            handling.set()
            await go_on.wait()
        raise RuntimeError("a bug")

    bench.send(payload(Event.new("t", {})))
    async with bench.consuming(handle):
        await asyncio.wait_for(handling.wait(), 20)
        row = await failed(bench)
        assert await failures.discard(bench.engine, row.id, "alex", "not needed") == 1
        go_on.set()
        await asyncio.sleep(1)
    assert (await failed(bench)).status == "DISCARDED"
