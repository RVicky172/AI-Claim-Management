import asyncio
import json
import time

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from eventkit.events import Event
from eventkit.outbox import LARGEST_PAYLOAD, OutboxRelay, add_event

from .conftest import Bench, Server, until


async def save(bench: Bench, count: int) -> set[str]:
    events = [Event.new("thing.happened.v1", {"n": n}) for n in range(count)]
    async with bench.engine.begin() as connection:
        for event in events:
            await add_event(connection, bench.topic, "key", event)
    return {str(event.event_id) for event in events}


def ids(messages: list[object]) -> list[str]:
    return [json.loads(message.value())["event_id"] for message in messages]  # type: ignore[attr-defined]


async def test_committed_event_is_sent_quickly_and_rolled_back_one_never(bench: Bench) -> None:
    async with bench.relaying():
        with pytest.raises(RuntimeError):
            async with bench.engine.begin() as connection:
                await add_event(connection, bench.topic, "key", Event.new("thing.happened.v1", {}))
                raise RuntimeError("something else failed")
        saved = await save(bench, 1)
        started = time.monotonic()
        await until(lambda: bench.rows("SELECT 1 FROM outbox WHERE sent_at IS NOT NULL"), 5)
        assert time.monotonic() - started < 2
        messages = await bench.read(bench.topic, 1, more=2)
    assert ids(messages) == list(saved)
    assert messages[0].key() == b"key"


async def test_nothing_is_lost_while_kafka_is_down(bench: Bench, kafka: Server) -> None:
    longest = 0.0

    async def measure_event_loop() -> None:
        nonlocal longest
        while True:
            before = time.monotonic()
            await asyncio.sleep(0.01)
            longest = max(longest, time.monotonic() - before - 0.01)

    measuring = asyncio.create_task(measure_event_loop())
    async with bench.relaying():
        await kafka.stop()
        try:
            saved = await save(bench, 20)
            await until(lambda: bench.rows("SELECT count(*) FROM outbox WHERE sent_at IS NULL HAVING count(*) = 20"))
        finally:
            await kafka.start()
        started = time.monotonic()
        await until(lambda: bench.rows("SELECT 1 FROM outbox HAVING count(sent_at) = 20"), 60)
        assert time.monotonic() - started < 30
        assert set(ids(await bench.read(bench.topic, 20))) == saved
    measuring.cancel()
    print(f"event loop blocked for at most {longest * 1000:.0f} ms")
    assert longest < 0.1


async def test_crash_after_sending_sends_again(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = await save(bench, 1)
    original = AsyncConnection.execute

    async def crash_on_update(self: AsyncConnection, statement: object, *args: object, **kwargs: object) -> object:
        if str(statement).startswith("UPDATE outbox"):
            raise RuntimeError("crash")
        return await original(self, statement, *args, **kwargs)  # type: ignore[call-overload]

    monkeypatch.setattr(AsyncConnection, "execute", crash_on_update)
    with pytest.raises(RuntimeError, match="crash"):
        await OutboxRelay(bench.engine, bench.settings)._send_batch()
    monkeypatch.undo()
    assert await bench.rows("SELECT 1 FROM outbox WHERE sent_at IS NULL")

    async with bench.relaying():
        assert ids(await bench.read(bench.topic, 2)) == list(saved) * 2


async def test_two_senders_send_everything_once(bench: Bench) -> None:
    async with bench.relaying(), bench.relaying():
        saved = await save(bench, 200)
        found = ids(await bench.read(bench.topic, 200, more=2))
    assert len(found) == 200
    assert set(found) == saved


async def test_too_large_event_is_refused_before_it_can_block_the_outbox(bench: Bench) -> None:
    async with bench.engine.begin() as connection:
        with pytest.raises(ValueError, match="at most"):
            await add_event(connection, bench.topic, "key", Event.new("t", {"x": "x" * LARGEST_PAYLOAD}))
        assert (await connection.execute(text("SELECT count(*) FROM outbox"))).scalar() == 0
