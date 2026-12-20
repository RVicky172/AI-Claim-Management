"""AC-3: the running system. Start it first: docker compose up --build --wait"""

import json
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def get(url: str) -> tuple[int, str]:
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.status, response.read().decode()


def compose(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", "compose", *arguments], cwd=ROOT, capture_output=True, text=True, timeout=60, check=True
    )
    return result.stdout


@pytest.mark.parametrize("port", [8080, 8090])
def test_apis_are_live(port):
    status, body = get(f"http://127.0.0.1:{port}/health/live")
    assert (status, json.loads(body)) == (200, {"status": "ok"})


def test_web_page_has_its_title():
    status, body = get("http://127.0.0.1:5173/")
    assert status == 200
    assert "<title>Claims Reimbursement</title>" in body


def test_adjudicator_stops_quickly_and_cleanly():
    try:
        started = time.monotonic()
        compose("stop", "adjudicator")
        assert time.monotonic() - started < 10
        state = json.loads(compose("ps", "--all", "--format", "json", "adjudicator"))
        assert state["ExitCode"] == 0
        logs = compose("logs", "--no-log-prefix", "--tail", "2", "adjudicator").splitlines()
        assert [json.loads(line)["message"] for line in logs] == ["ready", "stopped"]
    finally:
        compose("up", "--wait", "--no-build", "adjudicator")
