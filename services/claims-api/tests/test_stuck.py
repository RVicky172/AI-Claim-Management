"""Claims waiting too long for their outcome are reported, never changed. Time is pretended: no test waits."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from eventkit.logs import setup_logging

from claims_api.stuck import Stuck, StuckCheck

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
STANDARD = {"time", "severity", "service", "logger", "message"}


class Finder:
    def __init__(self, stuck: list[Stuck], total: int | None = None, fail: bool = False) -> None:
        self.stuck, self.total, self.fail = stuck, len(stuck) if total is None else total, fail
        self.asked: list[tuple[datetime, int]] = []

    async def __call__(self, before: datetime, limit: int) -> tuple[list[Stuck], int]:
        self.asked.append((before, limit))
        if self.fail:
            raise ConnectionRefusedError("database away: secret-host:5432")
        return self.stuck[:limit], self.total


def check(find: Finder, sleep: Any = None) -> StuckCheck:
    return StuckCheck(find, timedelta(minutes=15), timedelta(minutes=5), now=lambda: NOW, sleep=sleep or asyncio.sleep)


def logged(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


async def test_each_stuck_claim_gets_one_line_with_id_and_minutes_only(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-worker")
    first, second = uuid4(), uuid4()
    find = Finder([Stuck(first, NOW - timedelta(minutes=95, seconds=59)), Stuck(second, NOW - timedelta(minutes=16))])
    await check(find).check_once()
    assert find.asked == [(NOW - timedelta(minutes=15), 100)]
    lines = logged(capsys)
    assert [(line["severity"], line["message"]) for line in lines] == [("WARNING", "claim_stuck")] * 2
    assert [{k: v for k, v in line.items() if k not in STANDARD} for line in lines] == [
        {"claim_id": str(first), "minutes_waiting": 95},
        {"claim_id": str(second), "minutes_waiting": 16},
    ]


async def test_nothing_stuck_writes_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-worker")
    await check(Finder([])).check_once()
    assert logged(capsys) == []


async def test_at_most_100_lines_and_then_how_many_more(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-worker")
    many = [Stuck(UUID(int=i), NOW - timedelta(hours=1)) for i in range(100)]
    await check(Finder(many, total=250)).check_once()
    lines = logged(capsys)
    assert len(lines) == 101
    assert {line["message"] for line in lines[:100]} == {"claim_stuck"}
    assert lines[100]["message"] == "claims_stuck_not_listed"
    assert lines[100]["severity"] == "WARNING"
    assert {k: v for k, v in lines[100].items() if k not in STANDARD} == {"count": 150}


async def test_a_failed_check_is_logged_without_details(capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-worker")
    await check(Finder([], fail=True)).check_once()
    [line] = logged(capsys)
    assert (line["severity"], line["message"], line["error_type"]) == (
        "WARNING",
        "stuck_check_failed",
        "ConnectionRefusedError",
    )
    assert "secret-host" not in json.dumps(line)


async def test_checks_at_start_and_after_every_interval_until_stopped() -> None:
    stop, find, slept = asyncio.Event(), Finder([], fail=True), list[float]()

    async def sleep(seconds: float) -> None:
        slept.append(seconds)
        if len(slept) == 3:
            stop.set()

    await asyncio.wait_for(check(find, sleep).run(stop), 1)
    assert len(find.asked) == 3  # a failure does not end the check
    assert slept == [300, 300, 300]


async def test_a_stop_ends_the_wait_at_once() -> None:
    stop = asyncio.Event()

    async def forever(_: float) -> None:
        stop.set()
        await asyncio.Event().wait()

    await asyncio.wait_for(check(Finder([]), forever).run(stop), 1)
