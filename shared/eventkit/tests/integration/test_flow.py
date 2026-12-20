"""The whole way: saved in a transaction, through Kafka, to a handler."""

import json
import logging
from pathlib import Path

import pytest

from eventkit.events import Event
from eventkit.logs import setup_logging
from eventkit.outbox import add_event
from eventkit.tracing import current_trace_id, use_trace

from .conftest import Bench, until

EXAMPLE = Path(__file__).resolve().parents[4] / "shared/contracts/events/examples/claim.submitted.v1.json"
log = logging.getLogger("test")


async def test_contract_example_arrives_unchanged_with_its_trace(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    example = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    received: list[tuple[Event, str | None]] = []

    async def handle(event: Event) -> None:
        log.info("received")
        received.append((event, current_trace_id()))

    setup_logging("sample")
    try:
        with use_trace(None) as traceparent:
            async with bench.engine.begin() as connection:
                await add_event(connection, bench.topic, "key", Event.model_validate(example))
            log.info("saved")
        async with bench.relaying(), bench.consuming(handle):
            await until(lambda: received)
    finally:
        logging.basicConfig(handlers=[], force=True)

    event, trace_id = received[0]
    assert event.payload() == example
    assert trace_id == traceparent.split("-")[1]
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    traces = {line["message"]: line.get("trace_id") for line in lines}
    assert traces["saved"] == traces["received"] == trace_id
    assert next(line for line in lines if line["message"] == "received")["event_id"] == example["event_id"]
