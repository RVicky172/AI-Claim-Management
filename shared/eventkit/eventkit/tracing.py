"""Carries the W3C `traceparent` value, so that one request can be followed through all services."""

import re
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_FORMAT = re.compile(r"00-(?!0{32})[0-9a-f]{32}-(?!0{16})[0-9a-f]{16}-[0-9a-f]{2}")
_current: ContextVar[str | None] = ContextVar("traceparent", default=None)


def new_traceparent() -> str:
    return f"00-{secrets.token_hex(16)}-{secrets.token_hex(8)}-01"


def current_traceparent() -> str | None:
    return _current.get()


def current_trace_id() -> str | None:
    value = _current.get()
    return value.split("-")[1] if value else None


@contextmanager
def use_trace(traceparent: str | None) -> Iterator[str]:
    """Continue the given trace. Starts a new one if the value is missing or wrong."""
    value = traceparent if traceparent and _FORMAT.fullmatch(traceparent) else new_traceparent()
    token = _current.set(value)
    try:
        yield value
    finally:
        _current.reset(token)
