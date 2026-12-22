"""Tells Cloud Run that a worker is connected. A worker has no address, so it opens a port inside its container."""

import asyncio
import contextlib
import logging
import os
from collections.abc import Iterable, Mapping
from typing import Self

from sqlalchemy.ext.asyncio import AsyncEngine

from eventkit.handling import database_answers

log = logging.getLogger(__name__)

PAUSE = 1.0  # seconds between two questions to the database


class Ready:
    """Opens READY_PORT once every named part has reported and the database answers. Without the setting: nothing.

    The port says that the worker has started well, not that it is healthy now: it stays open until the worker stops.
    """

    def __init__(self, port: int | None, engine: AsyncEngine, parts: Iterable[str]) -> None:
        self._port, self._engine = port, engine
        self._parts = frozenset(parts)
        self._missing = set(self._parts)
        self._all_done = asyncio.Event()

    @classmethod
    def from_env(cls, engine: AsyncEngine, parts: Iterable[str], environment: Mapping[str, str] = os.environ) -> Self:
        value = environment.get("READY_PORT", "")
        if value and not (value.isdecimal() and 0 < int(value) < 65536):
            raise ValueError(f"READY_PORT must be a port number, not {value!r}")
        return cls(int(value) if value else None, engine, parts)

    def done(self, part: str) -> None:
        """Report a part. Call it from the event loop."""
        if part not in self._parts:
            raise ValueError(f"unknown part {part!r}")
        self._missing.discard(part)
        if not self._missing:
            self._all_done.set()

    async def run(self, stop: asyncio.Event) -> None:
        if self._port is None:
            return
        waiting = asyncio.create_task(self._connected())
        stopping = asyncio.create_task(stop.wait())
        try:
            await asyncio.wait({waiting, stopping}, return_when=asyncio.FIRST_COMPLETED)
            if stop.is_set():
                return
            await waiting  # raises what went wrong, if anything did
            async with await asyncio.start_server(_hang_up, "0.0.0.0", self._port):
                log.info("connected", extra={"port": self._port})
                await stopping
        finally:
            for task in (waiting, stopping):
                task.cancel()
            await asyncio.wait({waiting, stopping})

    async def _connected(self) -> None:
        await self._all_done.wait()
        while not await database_answers(self._engine):  # noqa: ASYNC110 - the database sends no signal
            await asyncio.sleep(PAUSE)


async def _hang_up(_: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Cloud Run only wants to see that the port is open."""
    writer.close()
    with contextlib.suppress(OSError):
        await writer.wait_closed()
