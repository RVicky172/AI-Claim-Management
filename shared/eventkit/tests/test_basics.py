"""Settings, events, traces and logs. No Docker needed."""

import base64
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from eventkit import failures
from eventkit.events import Event, InvalidEvent
from eventkit.handling import describe
from eventkit.logs import JsonFormatter, log_fields
from eventkit.settings import Settings, google_kafka_token
from eventkit.tracing import current_trace_id, new_traceparent, use_trace

TRACE = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"


def test_local_settings() -> None:
    config = Settings.from_env({"KAFKA_BOOTSTRAP": "kafka:19092"}).connection()
    assert config["bootstrap.servers"] == "kafka:19092"
    assert "security.protocol" not in config


def test_google_settings_need_only_other_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    class Credentials:
        token = "access-token"
        service_account_email = "robot@example.com"
        expiry = (datetime.now(UTC) + timedelta(hours=1)).replace(tzinfo=None)  # as google-auth does

        def refresh(self, _: Any) -> None:
            pass

    monkeypatch.delenv("GOOGLE_MANAGED_KAFKA_AUTH_PRINCIPAL", raising=False)
    monkeypatch.setattr("google.auth.default", lambda scopes: (Credentials(), "demo"))
    config = Settings.from_env({"KAFKA_BOOTSTRAP": "example.com:9092", "KAFKA_AUTH": "google"}).connection()
    assert (config["security.protocol"], config["sasl.mechanisms"]) == ("SASL_SSL", "OAUTHBEARER")
    token, expires = config["oauth_cb"]("")
    assert 3500 < expires - datetime.now(UTC).timestamp() < 3700
    body = token.split(".")[1]
    assert json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))["sub"] == "robot@example.com"


def test_google_token_format() -> None:
    parts = google_kafka_token("ya29.sample", "robot@example.com", expires=200.0, now=100.0).split(".")
    header, body, access = (base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)).decode() for p in parts)
    assert json.loads(header) == {"typ": "JWT", "alg": "GOOG_OAUTH2_TOKEN"}
    assert json.loads(body) == {"exp": 200.0, "iss": "Google", "iat": 100.0, "sub": "robot@example.com"}
    assert access == "ya29.sample"
    assert not any("=" in part for part in parts)


@pytest.mark.parametrize("environment", [{}, {"KAFKA_BOOTSTRAP": "x", "KAFKA_AUTH": "aws"}])
def test_wrong_settings_are_refused(environment: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="KAFKA_"):
        Settings.from_env(environment)


def test_event_survives_a_round_trip() -> None:
    event = Event.new("thing.happened.v1", {"n": 1, "text": "é"})
    assert Event.parse(json.dumps(event.payload()).encode()) == event


def test_unknown_fields_are_ignored() -> None:
    payload = {**Event.new("thing.happened.v1", {}).payload(), "added_later": True}
    Event.parse(json.dumps(payload).encode())


@pytest.mark.parametrize("value", [b"", b"not json", b"[]", b"{}", b"\xff\xfe", b"[" * 200_000, b'{"event_id": "x"}'])
def test_bad_messages_are_invalid_events(value: bytes) -> None:
    with pytest.raises(InvalidEvent):
        Event.parse(value)


def test_invalid_event_message_does_not_repeat_values() -> None:
    with pytest.raises(InvalidEvent) as caught:
        Event.parse(b'{"event_id": "private-value", "event_type": "t", "occurred_at": "x", "data": {}}')
    assert "event_id" in str(caught.value)
    assert "private-value" not in str(caught.value)


def test_error_text_can_always_be_stored() -> None:
    kind, message = describe(ValueError("a\x00b\ud800" + "x" * 1000))
    assert (kind, len(message)) == ("ValueError", 500)
    assert "\x00" not in message
    message.encode("utf-8")


@pytest.mark.parametrize(
    "wrong", [None, "", "nonsense", TRACE + "x", TRACE.replace("4bf92f3577b34da6a3ce929d0e0e4736", "0" * 32)]
)
def test_missing_or_wrong_trace_starts_a_new_one(wrong: str | None) -> None:
    with use_trace(wrong) as value:
        assert value != wrong
        assert len(current_trace_id() or "") == 32
    assert current_trace_id() is None


def test_log_line(monkeypatch: pytest.MonkeyPatch) -> None:
    record = logging.makeLogRecord({"name": "x", "levelname": "WARNING", "msg": "two\nlines", "order": 7})
    with use_trace(TRACE), log_fields(place="here"):
        text = JsonFormatter("sample", "demo").format(record)
    assert "\n" not in text
    line = json.loads(text)
    assert (line["severity"], line["service"], line["message"]) == ("WARNING", "sample", "two\nlines")
    assert (line["order"], line["place"]) == (7, "here")
    assert line["trace_id"] == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert line["logging.googleapis.com/trace"] == "projects/demo/traces/4bf92f3577b34da6a3ce929d0e0e4736"


def test_new_traces_differ() -> None:
    assert new_traceparent() != new_traceparent()


@pytest.mark.parametrize(
    "arguments",
    [
        ["replay", "--by", "a", "--note", "b"],
        ["discard", "0f0a3f57-6f0c-4d0e-9a55-3f1f1c6d1a01"],
        ["replay", "--all-dead"],
    ],
)
def test_command_needs_an_event_and_who_and_why(arguments: list[str]) -> None:
    with pytest.raises(SystemExit):
        failures.main(arguments)
