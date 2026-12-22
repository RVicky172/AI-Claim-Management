"""Start and stop of claims-worker. What relay and consumer do is tested in eventkit."""

import asyncio
import socket
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from eventkit.settings import Settings

from claims_api import worker
from claims_api.database import create_engine
from claims_api.settings import WorkerSettings

KAFKA = Settings("127.0.0.1:1")
SETTINGS = WorkerSettings("postgresql+asyncpg://x/x")
PARTS = ("OutboxRelay", "EventConsumer", "StuckCheck")


def part(running: list[str], name: str, fails: bool = False, ready: Path | None = None) -> type:
    class Part:
        def __init__(self, *arguments: Any, on_joined: Callable[[], None] | None = None) -> None:
            if on_joined:
                joined.append(on_joined)
            self.arguments = arguments
            made[name] = arguments
            consumers.append(arguments)

        async def run(self, stop: asyncio.Event) -> None:
            if fails:
                raise RuntimeError("broken")
            running.append(name)
            await stop.wait()
            running.append(f"{name} saw ready={ready.exists() if ready else None}")  # noqa: ASYNC240

    return Part


made: dict[str, tuple[Any, ...]] = {}
consumers: list[tuple[Any, ...]] = []
joined: list[Callable[[], None]] = []


@pytest.fixture
def port(monkeypatch: pytest.MonkeyPatch) -> int:
    """A free READY_PORT, and a database that answers."""

    async def answers(_: Any) -> bool:
        return True

    monkeypatch.setattr("eventkit.ready.database_answers", answers)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        number = int(free.getsockname()[1])
    monkeypatch.setenv("READY_PORT", str(number))
    return number


async def is_open(port: int) -> bool:
    try:
        async with asyncio.timeout(0.2):  # Windows takes 2 s to refuse a closed port
            _, writer = await asyncio.open_connection("127.0.0.1", port)
    except OSError:
        return False
    writer.close()
    return True


def start(stop: asyncio.Event, ready: Path) -> Any:
    return worker.run(stop, create_engine(SETTINGS.database_url), KAFKA, SETTINGS, ready)


def test_ready_only_while_all_parts_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    ready, running = tmp_path / "ready", list[str]()
    for name in PARTS:
        monkeypatch.setattr(worker, name, part(running, name, ready=ready))

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(start(stop, ready))
        async with asyncio.timeout(5):
            while len(running) < 5 or not ready.exists():  # noqa: ASYNC110, ASYNC240
                await asyncio.sleep(0.01)
            stop.set()
            await task

    asyncio.run(scenario())
    parts = [*PARTS, "EventConsumer", "EventConsumer"]
    assert sorted(running) == sorted([*parts, *(f"{name} saw ready=True" for name in parts)])
    assert not ready.exists()


def test_port_opens_when_all_consumers_have_their_place(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, port: int
) -> None:
    running = list[str]()
    joined.clear()
    for name in PARTS:
        monkeypatch.setattr(worker, name, part(running, name))

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(start(stop, tmp_path / "ready"))
        async with asyncio.timeout(5):
            while len(running) < 5:  # noqa: ASYNC110 - the parts start in the task
                await asyncio.sleep(0.01)
            assert not await is_open(port)
            first, second, third = joined
            first()
            second()
            assert not await is_open(port)
            third()
            while not await is_open(port):  # noqa: ASYNC110 - a port sends no signal
                await asyncio.sleep(0.01)
            stop.set()
            await task
        assert not await is_open(port)

    asyncio.run(scenario())


def test_outcomes_are_consumed_and_stuck_claims_checked_as_set(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    consumers.clear()
    for name in PARTS:
        monkeypatch.setattr(worker, name, part([], name, fails=name == "OutboxRelay"))
    with pytest.raises(ExceptionGroup):
        asyncio.run(start(asyncio.Event(), tmp_path / "ready"))
    found = [arguments for arguments in consumers if len(arguments) == 6]
    assert all((arguments[1], arguments[5]) == (KAFKA, "claims.dead-letter.v1") for arguments in found)
    assert [(group, topics, handler.__self__.__class__.__name__) for _, _, group, topics, handler, _ in found] == [
        ("claims-results", ["claim.adjudicated.v1"], "Results"),
        ("failed-event-list", ["failed-event.changed.v1"], "FailureReports"),
        ("claims-worker-actions", ["failed-event.action-requested.v1"], "FailureActions"),
    ]
    assert found[2][4].__self__._owned == {"claims-results", "claims-worker-actions"}
    _, after, every = made["StuckCheck"]
    assert (after.total_seconds(), every.total_seconds()) == (15 * 60, 5 * 60)


@pytest.mark.parametrize("failing", PARTS)
def test_ends_if_a_part_fails(failing: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in PARTS:
        monkeypatch.setattr(worker, name, part([], name, fails=name == failing))
    with pytest.raises(ExceptionGroup):
        asyncio.run(start(asyncio.Event(), tmp_path / "ready"))
    assert not (tmp_path / "ready").exists()


def test_database_address_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(worker, "setup_logging", lambda _: None)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        asyncio.run(worker.main())


def test_an_invalid_setting_stops_the_start(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", SETTINGS.database_url)
    monkeypatch.setenv("STUCK_CHECK_MINUTES", "0")
    monkeypatch.setattr(worker, "setup_logging", lambda _: None)
    with pytest.raises(ValueError, match="STUCK_CHECK_MINUTES"):
        asyncio.run(worker.main())
