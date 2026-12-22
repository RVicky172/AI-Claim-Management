"""AC-3: the running system. Start it first: docker compose up --build --wait"""

import json
import time
import urllib.request

import pytest
from claims_client import compose


def get(url: str) -> tuple[int, str]:
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.status, response.read().decode()


@pytest.mark.parametrize("port", [8080, 8090])
def test_apis_are_live(port):
    status, body = get(f"http://127.0.0.1:{port}/health/live")
    assert (status, json.loads(body)) == (200, {"status": "ok"})


def test_web_page_has_its_title():
    status, body = get("http://127.0.0.1:5173/")
    assert status == 200
    assert "<title>Claims Reimbursement</title>" in body


@pytest.mark.parametrize("worker", ["adjudicator", "claims-worker", "data-uploader"])
def test_worker_stops_quickly_and_cleanly(worker):
    try:
        started = time.monotonic()
        compose("stop", worker)
        assert time.monotonic() - started < 10
        state = json.loads(compose("ps", "--all", "--format", "json", worker))
        assert state["ExitCode"] == 0
        lines = [json.loads(line) for line in compose("logs", "--no-log-prefix", worker).splitlines()]
        ours = [line["message"] for line in lines if line["logger"] != "eventkit.kafka"]  # the Kafka library also logs
        assert "ready" in ours  # problems in between are fine: the worker survives a restart of the database
        assert ours[-1] == "stopped"
    finally:
        compose("up", "--wait", "--no-build", worker)
