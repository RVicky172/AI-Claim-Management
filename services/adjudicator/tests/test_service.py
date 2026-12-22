"""Start and stop. What the consumer and the relay do is tested in eventkit."""

import asyncio
import json
import socket
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from eventkit.events import Event
from eventkit.logs import setup_logging
from eventkit.settings import Settings

from adjudicator import __main__, service
from adjudicator.database import create_engine

KAFKA = Settings("127.0.0.1:1")


async def nothing(_: Event) -> None: ...


async def report(_: Event) -> None: ...


async def no_feedback(_: Event) -> None: ...


class Part:
    """Stands in for EventConsumer and OutboxRelay."""

    made: list[tuple[str, tuple[Any, ...]]]
    seen: list[bool]
    joined: dict[str, Callable[[], None]]
    ready: Path
    broken = ""

    def __init__(self, *arguments: Any, on_joined: Callable[[], None] | None = None) -> None:
        self.name = "consumer" if len(arguments) > 2 else "relay"
        Part.made.append((self.name, arguments))
        if on_joined:
            Part.joined[arguments[2]] = on_joined

    async def run(self, stop: asyncio.Event) -> None:
        if Part.broken == self.name:
            raise RuntimeError("broken")
        await stop.wait()
        Part.seen.append(Part.ready.exists())


@pytest.fixture
def parts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> type[Part]:
    Part.made, Part.seen, Part.joined, Part.ready, Part.broken = [], [], {}, tmp_path / "ready", ""
    monkeypatch.setattr(service, "EventConsumer", Part)
    monkeypatch.setattr(service, "OutboxRelay", Part)
    return Part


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


async def test_ready_only_while_running(parts: type[Part], capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("adjudicator")
    stop = asyncio.Event()
    async with asyncio.timeout(5):
        task = asyncio.create_task(
            service.run(
                stop, create_engine("postgresql+asyncpg://x/x"), KAFKA, nothing, report, no_feedback, parts.ready
            )
        )
        while not parts.ready.exists():  # noqa: ASYNC110 - the file is the real signal
            await asyncio.sleep(0)
        stop.set()
        await task
    assert (parts.seen, parts.ready.exists()) == ([True] * 5, False)
    consumers = [arguments[2:] for name, arguments in parts.made if name == "consumer"]
    owned = {"adjudicator", "ai-results", "ai-feedback", "adjudicator-actions"}
    actions = consumers.pop()
    assert (actions[:2], actions[3]) == (
        ("adjudicator-actions", ["failed-event.action-requested.v1"]),
        "claims.dead-letter.v1",
    )
    assert actions[2].__self__._owned == owned
    assert consumers == [
        ("adjudicator", ["claim.submitted.v1"], nothing, "claims.dead-letter.v1"),
        ("ai-results", ["claim.pre-adjudicated.v1"], report, "claims.dead-letter.v1"),
        ("ai-feedback", ["claim.reviewed.v1"], no_feedback, "claims.dead-letter.v1"),
    ]
    assert [name for name, _ in parts.made].count("relay") == 1
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [line["message"] for line in lines] == ["ready", "stopped"]


async def test_port_opens_when_all_consumers_have_their_place(parts: type[Part], port: int) -> None:
    stop = asyncio.Event()
    async with asyncio.timeout(5):
        task = asyncio.create_task(
            service.run(
                stop, create_engine("postgresql+asyncpg://x/x"), KAFKA, nothing, report, no_feedback, parts.ready
            )
        )
        while len(parts.joined) < 4:  # noqa: ASYNC110 - the parts are made in the task
            await asyncio.sleep(0)
        parts.joined["adjudicator"]()
        parts.joined["ai-results"]()
        parts.joined["adjudicator-actions"]()
        assert not await is_open(port)
        parts.joined["ai-feedback"]()
        while not await is_open(port):  # noqa: ASYNC110 - a port sends no signal
            await asyncio.sleep(0.01)
        stop.set()
        await task
    assert not await is_open(port)


@pytest.mark.parametrize("broken", ["consumer", "relay"])
async def test_ends_if_a_part_fails(parts: type[Part], broken: str) -> None:
    parts.broken = broken
    with pytest.raises(ExceptionGroup):
        async with asyncio.timeout(5):
            await service.run(
                asyncio.Event(),
                create_engine("postgresql+asyncpg://x/x"),
                KAFKA,
                nothing,
                report,
                no_feedback,
                parts.ready,
            )
    assert not parts.ready.exists()


def test_a_missing_setting_stops_it_at_start(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DATABASE_URL",):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(__main__, "setup_logging", lambda _: None)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        asyncio.run(__main__.main())
