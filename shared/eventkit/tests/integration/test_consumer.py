import asyncio
import dataclasses
import subprocess
import sys
import textwrap
import time

from sqlalchemy import text

from eventkit.events import DependencyUnavailable, Event
from eventkit.handling import first_time

from .conftest import Bench, Server, payload, until


def events(count: int) -> list[Event]:
    return [Event.new("thing.happened.v1", {"n": n}) for n in range(count)]


async def test_finished_events_are_not_repeated_after_a_restart(bench: Bench) -> None:
    seen: list[int] = []

    async def handle(event: Event) -> None:
        seen.append(event.data["n"])

    bench.send(*map(payload, events(5)))
    async with bench.consuming(handle):
        await until(lambda: len(seen) == 5)
    bench.send(payload(Event.new("t", {"n": 99})))
    async with bench.consuming(handle):
        await until(lambda: 99 in seen)
    assert seen == [0, 1, 2, 3, 4, 99]


async def test_process_killed_while_handling_gets_the_event_again(bench: Bench) -> None:
    bench.send(*map(payload, events(2)))
    program = f"""
        import asyncio
        from sqlalchemy.ext.asyncio import create_async_engine
        from eventkit.consumer import EventConsumer
        from eventkit.settings import Settings

        async def handle(event):
            if event.data["n"] == 0:
                return
            await asyncio.sleep(3)  # long enough for the first event to be committed
            print("handling", flush=True)
            await asyncio.sleep(60)

        engine = create_async_engine({bench.engine.url.render_as_string(hide_password=False)!r})
        settings = Settings({bench.settings.bootstrap!r}, session_timeout=6)
        consumer = EventConsumer(engine, settings, "group", [{bench.topic!r}], handle, {bench.dead!r})
        asyncio.run(consumer.run(asyncio.Event()))
    """
    process = subprocess.Popen(  # noqa: ASYNC220 - starting it is quick
        [sys.executable, "-c", textwrap.dedent(program)], stdout=subprocess.PIPE, text=True
    )
    try:
        assert process.stdout is not None
        assert await asyncio.wait_for(asyncio.to_thread(process.stdout.readline), 30) == "handling\n"
    finally:
        process.kill()
        process.wait()

    seen: list[int] = []

    async def handle(event: Event) -> None:
        seen.append(event.data["n"])

    async with bench.consuming(handle):
        await until(lambda: seen, 30)
    assert seen == [1]


async def test_slow_handler_keeps_its_partition(bench: Bench) -> None:
    """Longer than Kafka's limit between two polls. Without polling the event would be delivered again."""
    seen: list[int] = []

    async def handle(event: Event) -> None:
        seen.append(event.data["n"])
        if event.data["n"] == 0:
            await asyncio.sleep(9)

    settings = dataclasses.replace(bench.settings, extra={"max.poll.interval.ms": 6000})
    bench.send(*map(payload, events(3)))
    async with bench.consuming(handle, settings):
        await until(lambda: len(seen) >= 3, 30)
        await asyncio.sleep(1)
    assert seen == [0, 1, 2]


async def test_events_wait_while_the_database_is_down(bench: Bench, postgres: Server) -> None:
    bench.send(*map(payload, events(5)))
    tried: list[int] = []

    async def handle(event: Event) -> None:
        tried.append(event.data["n"])
        async with bench.engine.begin() as connection:
            await connection.execute(text("INSERT INTO things VALUES (:id)"), {"id": str(event.data["n"])})

    await postgres.stop()
    try:
        async with bench.consuming(handle):
            await until(lambda: len(tried) >= 4, 60)
            assert set(tried) == {0}  # the same event again and again, none skipped
            await postgres.start()
            await until(lambda: len(set(tried)) == 5, 60)
            await until(lambda: bench.rows("SELECT 1 FROM things HAVING count(DISTINCT id) = 5"))
    finally:
        await postgres.start()
    assert await bench.rows("SELECT 1 FROM failed_events") == []


async def test_other_dependency_down_pauses_too(bench: Bench) -> None:
    bench.send(*map(payload, events(2)))
    done: list[int] = []
    tries = 0

    async def handle(event: Event) -> None:
        nonlocal tries
        tries += 1
        if tries <= 5:  # more than the quick attempts
            raise DependencyUnavailable("sign-in server")
        done.append(event.data["n"])

    async with bench.consuming(handle):
        await until(lambda: done == [0, 1])
    assert await bench.rows("SELECT 1 FROM failed_events") == []


async def test_same_event_twice_changes_data_once(bench: Bench) -> None:
    event, last = Event.new("t", {"n": 1}), Event.new("t", {"n": 2})
    seen: list[int] = []

    async def handle(event: Event) -> None:
        async with bench.engine.begin() as connection:
            if await first_time(connection, "group", event):
                await connection.execute(text("INSERT INTO things VALUES ('x')"))
        seen.append(event.data["n"])

    bench.send(payload(event), payload(event), payload(last))
    async with bench.consuming(handle):
        await until(lambda: seen == [1, 1, 2])
    assert (await bench.rows("SELECT count(*) FROM things"))[0][0] == 2


async def test_stops_in_time_even_if_the_handler_hangs(bench: Bench) -> None:
    started = asyncio.Event()

    async def handle(event: Event) -> None:
        started.set()
        await asyncio.sleep(60)

    bench.send(payload(events(1)[0]))
    async with bench.consuming(handle) as stop:
        await asyncio.wait_for(started.wait(), 20)
        stop.set()
        begin = time.monotonic()
    assert time.monotonic() - begin < 10

    again: list[Event] = []

    async def record(event: Event) -> None:
        again.append(event)

    async with bench.consuming(record):
        await until(lambda: again)


async def test_stops_in_time_while_kafka_is_down(bench: Bench, kafka: Server) -> None:
    seen: list[Event] = []

    async def handle(event: Event) -> None:
        seen.append(event)

    bench.send(payload(events(1)[0]))
    try:
        async with bench.consuming(handle) as stop:
            await until(lambda: seen)
            await kafka.stop()
            stop.set()
            begin = time.monotonic()
        assert time.monotonic() - begin < 10
    finally:
        await kafka.start()


async def test_two_instances_share_the_work(bench: Bench) -> None:
    """An instance that joins while another is busy must not make events disappear."""
    seen: list[int] = []

    async def handle(event: Event) -> None:
        await asyncio.sleep(0.3)
        seen.append(event.data["n"])

    bench.send(*map(payload, events(15)))
    async with bench.consuming(handle):
        await until(lambda: len(seen) >= 3)
        async with bench.consuming(handle):
            await until(lambda: len(set(seen)) == 15, 40)
