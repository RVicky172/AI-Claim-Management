import asyncio
import json
from pathlib import Path

import pytest
from eventkit.logs import setup_logging

from adjudicator.service import run


async def test_reports_ready_then_stops_cleanly(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("adjudicator")
    stop, ready = asyncio.Event(), tmp_path / "ready"
    async with asyncio.timeout(5):
        task = asyncio.create_task(run(stop, ready))
        while not ready.exists():  # noqa: ASYNC110 - the file is the real signal
            await asyncio.sleep(0)
        stop.set()
        await task
    assert not ready.exists()
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [line["message"] for line in lines] == ["ready", "stopped"]
    assert all(line["service"] == "adjudicator" and line["severity"] == "INFO" for line in lines)
