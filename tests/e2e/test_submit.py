"""From the form to Kafka (feature 012), also while Kafka or the worker is down."""

import json
import statistics
import subprocess
import time
import urllib.request
import uuid

import pytest
from claims_client import API, ROOT, call, compose, draft_of_sample, submit
from confluent_kafka import Consumer, TopicPartition

TOPIC = "claim.submitted.v1"
SAMPLES = sorted(p.parent for p in (ROOT / "tests/samples").glob("*/claim.json"))
APPROVE = ROOT / "tests/samples/01-dental-approve"


class Events:
    """Everything that arrives in the topic from now on."""

    def __init__(self) -> None:
        self._consumer = Consumer(
            {"bootstrap.servers": "127.0.0.1:9092", "group.id": f"test-{uuid.uuid4()}", "log_level": 2}
        )
        places = [TopicPartition(TOPIC, partition) for partition in range(3)]
        for place in places:
            place.offset = self._consumer.get_watermark_offsets(place, timeout=10)[1]
        self._consumer.assign(places)
        self.found = []

    def wait_for(self, claim_ids: list[str], seconds: float) -> None:
        end = time.monotonic() + seconds
        while not set(claim_ids) <= {key for key, _, _ in self.found}:
            assert time.monotonic() < end, (
                f"missing after {seconds} s: {set(claim_ids) - {k for k, _, _ in self.found}}"
            )
            message = self._consumer.poll(0.2)
            if message is not None and message.error() is None:
                headers = {name: value.decode() for name, value in message.headers() or []}
                self.found.append((message.key().decode(), json.loads(message.value()), headers))


def running_since(service: str) -> str:
    container = compose("ps", "--quiet", service).strip()
    command = ["docker", "inspect", "--format", "{{.State.StartedAt}}", container]
    return subprocess.run(command, capture_output=True, text=True, timeout=30, check=True).stdout


@pytest.fixture
def events():
    return Events()


def test_event_arrives_in_time_with_the_trace_of_the_request(users, events):
    claim_id = draft_of_sample(users["claimant"], APPROVE)
    trace = uuid.uuid4().hex
    status, claim = submit(users["claimant"], claim_id, traceparent=f"00-{trace}-00f067aa0ba902b7-01")
    assert (status, claim["status"]) == (202, "SUBMITTED")
    events.wait_for([claim_id], 5)
    _, event, headers = next(e for e in events.found if e[0] == claim_id)
    assert event["event_type"] == TOPIC
    assert event["data"]["claim_id"] == claim_id
    assert headers["traceparent"].split("-")[1] == trace


@pytest.mark.parametrize("folder", SAMPLES, ids=lambda p: p.name)
def test_samples_are_accepted_or_refused_as_expected(users, folder):
    expected = json.loads((folder / "claim.json").read_text(encoding="utf-8"))["expected"]
    status, answer = submit(users["claimant"], draft_of_sample(users["claimant"], folder))
    if expected["stage"] == "submit":
        assert (status, [answer["code"]]) == (422, expected["reason_codes"])
    else:
        assert (status, answer["status"]) == (202, "SUBMITTED")
        for document in answer["documents"]:
            path = f"/v1/claims/{answer['claim_id']}/documents/{document['document_id']}/download-url"
            status, link = call("GET", API + path, headers=users["claimant"])
            assert status == 200
            with urllib.request.urlopen(link["url"], timeout=10) as file:
                assert file.read() == (folder / document["filename"]).read_bytes()
        listed = call("GET", f"{API}/v1/claims?limit=1", headers=users["claimant"])[1]["items"]
        assert listed == [answer]


def test_submitting_is_fast(users):
    times = []
    for _ in range(30):
        claim_id = draft_of_sample(users["claimant"], ROOT / "tests/samples/05-medical-high-value")
        started = time.perf_counter()
        assert submit(users["claimant"], claim_id)[0] == 202
        times.append(time.perf_counter() - started)
    p95 = round(statistics.quantiles(times, n=20)[-1] * 1000)
    print(f"p95 of submitting 3 documents: {p95} ms")
    assert p95 < 200


def test_nothing_is_lost_while_the_worker_is_stopped(users, events):
    compose("stop", "claims-worker")
    try:
        claim_id = draft_of_sample(users["claimant"], APPROVE)
        assert submit(users["claimant"], claim_id)[0] == 202
    finally:
        compose("up", "--wait", "--no-build", "claims-worker")
    events.wait_for([claim_id], 10)


def test_nothing_is_lost_while_kafka_is_stopped(users, events):
    claim_ids = [draft_of_sample(users["claimant"], APPROVE) for _ in range(3)]
    before = running_since("claims-worker")
    compose("stop", "kafka")
    try:
        for claim_id in claim_ids:
            started = time.monotonic()
            assert submit(users["claimant"], claim_id)[0] == 202
            assert time.monotonic() - started < 1
        assert call("GET", f"{API}/health/ready")[0] == 200
        time.sleep(8)  # long enough for the worker to try and fail
    finally:
        compose("start", "--wait", "kafka")
    events.wait_for(claim_ids, 60)
    assert running_since("claims-worker") == before  # it recovered without a restart


def test_worker_stops_in_time_while_it_cannot_send(users, events):
    claim_id = draft_of_sample(users["claimant"], APPROVE)
    compose("stop", "kafka")
    try:
        assert submit(users["claimant"], claim_id)[0] == 202
        time.sleep(2)  # the worker is now trying to send
        started = time.monotonic()
        compose("stop", "claims-worker")
        took = time.monotonic() - started
        state = json.loads(compose("ps", "--all", "--format", "json", "claims-worker"))
    finally:
        compose("start", "--wait", "kafka")
        compose("up", "--wait", "--no-build", "claims-worker")
    print(f"stopped after {took:.1f} s")
    assert took < 10
    assert state["ExitCode"] == 0  # by itself, not killed
    events.wait_for([claim_id], 10)
