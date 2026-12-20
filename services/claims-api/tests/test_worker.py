"""Start and stop of claims-worker. What the relay does is tested in eventkit."""

import asyncio
from pathlib import Path

import pytest
from eventkit.settings import Settings

from claims_api import worker
from claims_api.database import create_engine

KAFKA = Settings("127.0.0.1:1")


def test_ready_only_while_running(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    ready = tmp_path / "ready"
    states = []

    class Relay:
        def __init__(self, *_: object) -> None: ...

        async def run(self, stop: asyncio.Event) -> None:
            await stop.wait()
            states.append(ready.exists())

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(worker.run(stop, create_engine("postgresql+asyncpg://x/x"), KAFKA, ready))
        async with asyncio.timeout(5):
            while not ready.exists():  # noqa: ASYNC110, ASYNC240
                await asyncio.sleep(0.01)
            stop.set()
            await task

    monkeypatch.setattr(worker, "OutboxRelay", Relay)
    asyncio.run(scenario())
    assert states == [True]
    assert not ready.exists()


def test_ends_if_a_part_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    class Relay:
        def __init__(self, *_: object) -> None: ...

        async def run(self, stop: asyncio.Event) -> None:
            raise RuntimeError("broken")

    monkeypatch.setattr(worker, "OutboxRelay", Relay)
    with pytest.raises(ExceptionGroup):
        asyncio.run(worker.run(asyncio.Event(), create_engine("postgresql+asyncpg://x/x"), KAFKA, tmp_path / "ready"))
    assert not (tmp_path / "ready").exists()


def test_database_address_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(worker, "setup_logging", lambda _: None)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        asyncio.run(worker.main())
