"""Start and stop. What the consumer and the relay do is tested in eventkit."""

import asyncio
import json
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


async def no_feedback(_: Event) -> None: ...


class Part:
    """Stands in for EventConsumer and OutboxRelay."""

    made: list[tuple[str, tuple[Any, ...]]]
    seen: list[bool]
    ready: Path
    broken = ""

    def __init__(self, *arguments: Any) -> None:
        self.name = "consumer" if len(arguments) > 2 else "relay"
        Part.made.append((self.name, arguments))

    async def run(self, stop: asyncio.Event) -> None:
        if Part.broken == self.name:
            raise RuntimeError("broken")
        await stop.wait()
        Part.seen.append(Part.ready.exists())


@pytest.fixture
def parts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> type[Part]:
    Part.made, Part.seen, Part.ready, Part.broken = [], [], tmp_path / "ready", ""
    monkeypatch.setattr(service, "EventConsumer", Part)
    monkeypatch.setattr(service, "OutboxRelay", Part)
    return Part


async def test_ready_only_while_running(parts: type[Part], capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("adjudicator")
    stop = asyncio.Event()
    async with asyncio.timeout(5):
        task = asyncio.create_task(
            service.run(stop, create_engine("postgresql+asyncpg://x/x"), KAFKA, nothing, no_feedback, parts.ready)
        )
        while not parts.ready.exists():  # noqa: ASYNC110 - the file is the real signal
            await asyncio.sleep(0)
        stop.set()
        await task
    assert (parts.seen, parts.ready.exists()) == ([True, True, True], False)
    consumers = [arguments[2:] for name, arguments in parts.made if name == "consumer"]
    assert consumers == [
        ("adjudicator", ["claim.submitted.v1"], nothing, "claims.dead-letter.v1"),
        ("ai-feedback", ["claim.reviewed.v1"], no_feedback, "claims.dead-letter.v1"),
    ]
    assert [name for name, _ in parts.made].count("relay") == 1
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [line["message"] for line in lines] == ["ready", "stopped"]


@pytest.mark.parametrize("broken", ["consumer", "relay"])
async def test_ends_if_a_part_fails(parts: type[Part], broken: str) -> None:
    parts.broken = broken
    with pytest.raises(ExceptionGroup):
        async with asyncio.timeout(5):
            await service.run(
                asyncio.Event(), create_engine("postgresql+asyncpg://x/x"), KAFKA, nothing, no_feedback, parts.ready
            )
    assert not parts.ready.exists()


def test_a_missing_setting_stops_it_at_start(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DATABASE_URL", "AI_PRE_ADJUDICATION_URL", "AI_PRE_ADJUDICATION_AUTH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(__main__, "setup_logging", lambda _: None)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        asyncio.run(__main__.main())
