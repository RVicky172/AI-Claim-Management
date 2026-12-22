"""The port that tells Cloud Run that a worker is connected. No Docker needed."""

import asyncio
import contextlib
import socket
from collections.abc import AsyncIterator, Callable
from typing import Any, cast

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from eventkit import consumer, ready
from eventkit.consumer import EventConsumer
from eventkit.events import Event
from eventkit.ready import Ready
from eventkit.settings import Settings

ENGINE = cast(AsyncEngine, None)  # never used: the tests replace what asks the database


@pytest.fixture
def port() -> int:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        return int(free.getsockname()[1])


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch) -> dict[str, bool]:
    state = {"answers": True}

    async def answers(_: AsyncEngine) -> bool:
        return state["answers"]

    monkeypatch.setattr(ready, "database_answers", answers)
    monkeypatch.setattr(ready, "PAUSE", 0.01)
    return state


async def is_open(port: int) -> bool:
    try:
        async with asyncio.timeout(0.2):  # Windows takes 2 s to refuse a closed port; an open one answers at once
            _, writer = await asyncio.open_connection("127.0.0.1", port)
    except OSError:  # TimeoutError is one too
        return False
    writer.close()
    return True


async def opens(port: int) -> bool:
    with contextlib.suppress(TimeoutError):
        async with asyncio.timeout(3):
            while not await is_open(port):  # noqa: ASYNC110 - a port sends no signal
                await asyncio.sleep(0.01)
            return True
    return False


async def stays_closed(port: int) -> bool:
    await asyncio.sleep(0.05)
    return not await is_open(port)


@contextlib.asynccontextmanager
async def running(tested: Ready) -> AsyncIterator[asyncio.Event]:
    stop = asyncio.Event()
    task = asyncio.create_task(tested.run(stop))
    try:
        yield stop
    finally:
        stop.set()
        await asyncio.wait_for(task, 3)


async def test_opens_only_after_every_part_and_the_database(port: int, database: dict[str, bool]) -> None:
    tested = Ready(port, ENGINE, ["first", "second"])
    async with running(tested):
        tested.done("first")
        tested.done("first")  # the same part twice is not two parts
        assert await stays_closed(port), "the database answers, but a part is missing"
        database["answers"] = False
        tested.done("second")
        assert await stays_closed(port), "every part is there, but the database is missing"
        database["answers"] = True
        assert await opens(port)
        assert await is_open(port), "it must stay open for more than one check"


async def test_closes_at_stop(port: int, database: dict[str, bool]) -> None:
    tested = Ready(port, ENGINE, ["only"])
    async with running(tested):
        tested.done("only")
        assert await opens(port)
    assert not await is_open(port)


@pytest.mark.parametrize("reported", [False, True])
async def test_stop_ends_the_waiting(port: int, database: dict[str, bool], reported: bool) -> None:
    database["answers"] = False
    tested = Ready(port, ENGINE, ["only"])
    async with running(tested):
        if reported:
            tested.done("only")
        assert await stays_closed(port)
    assert not await is_open(port)


async def test_without_the_setting_nothing_happens(monkeypatch: pytest.MonkeyPatch) -> None:
    async def refuse(*_: Any, **__: Any) -> None:
        raise AssertionError("a port was opened")

    monkeypatch.setattr(asyncio, "start_server", refuse)
    tested = Ready.from_env(ENGINE, ["only"], {})
    tested.done("only")
    await asyncio.wait_for(tested.run(asyncio.Event()), 1)


def test_an_unknown_part_is_a_mistake() -> None:
    with pytest.raises(ValueError, match="typo"):
        Ready(None, ENGINE, ["only"]).done("typo")


@pytest.mark.parametrize("value", ["x", "0", "70000"])
def test_a_wrong_port_is_refused(value: str) -> None:
    with pytest.raises(ValueError, match="READY_PORT"):
        Ready.from_env(ENGINE, ["only"], {"READY_PORT": value})


class FakeKafka:
    """Gives the consumer its place at the third poll, then again, as Kafka does when the group changes."""

    def __init__(self, _: dict[str, Any]) -> None:
        self.polls = 0

    def subscribe(self, _: list[str], on_assign: Callable[..., None]) -> None:
        self.on_assign = on_assign

    def poll(self, _: float) -> None:
        self.polls += 1
        if self.polls in (3, 5):
            self.on_assign(self, [])  # no partition is a place too: another instance has them all

    def assign(self, _: list[Any]) -> None: ...

    def close(self) -> None: ...


async def test_consumer_reports_once_when_it_has_its_place(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[FakeKafka] = []

    def create(config: dict[str, Any]) -> FakeKafka:
        created.append(FakeKafka(config))
        return created[0]

    async def idle(stop: asyncio.Event) -> None:
        await stop.wait()

    async def handle(_: Event) -> None: ...

    monkeypatch.setattr(consumer, "Consumer", create)
    reports: list[int] = []
    tested = EventConsumer(
        ENGINE,
        Settings("unused"),
        "group",
        ["topic"],
        handle,
        "dead",
        on_joined=lambda: reports.append(created[0].polls),
    )
    monkeypatch.setattr(tested._retrier, "run", idle)
    stop = asyncio.Event()
    task = asyncio.create_task(tested.run(stop))
    async with asyncio.timeout(3):
        while not created or created[0].polls < 7:  # noqa: ASYNC110 - polls happen in another thread
            await asyncio.sleep(0.01)
    stop.set()
    await task
    assert reports == [3]
