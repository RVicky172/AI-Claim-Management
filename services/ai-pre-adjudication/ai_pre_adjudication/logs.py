"""One JSON object per line, as in the other services, and the trace that links them. Never log document text."""

import json
import logging
import os
import re
import secrets
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

_STANDARD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}
_TRACE = re.compile(r"00-(?!0{32})([0-9a-f]{32})-(?!0{16})[0-9a-f]{16}-[0-9a-f]{2}")

# Fields of every line of the current request. The middleware sets a new dictionary, a route may add to it.
request_fields: ContextVar[dict[str, Any] | None] = ContextVar("request_fields", default=None)


def trace_id_from(traceparent: str) -> str:
    """Continues the caller's trace. Starts a new one if the value is missing or wrong."""
    match = _TRACE.fullmatch(traceparent)
    return match[1] if match else secrets.token_hex(16)


def current_trace_id() -> str | None:
    return (request_fields.get() or {}).get("trace_id")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "severity": record.levelname,
            "service": "ai-pre-adjudication",
            "logger": record.name,
            "message": record.getMessage(),
        }
        line |= request_fields.get() or {}
        if (trace_id := current_trace_id()) and (project := os.environ.get("GCP_PROJECT")):
            line["logging.googleapis.com/trace"] = f"projects/{project}/traces/{trace_id}"
        line |= {key: value for key, value in vars(record).items() if key not in _STANDARD}
        if record.exc_info:
            line["stack_trace"] = self.formatException(record.exc_info)
        return json.dumps(line, default=str)


def setup_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.WARNING, handlers=[handler], force=True)
    logging.getLogger("ai_pre_adjudication").setLevel(logging.INFO)
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    # These could quote the documents or the model's answer.
    for name in ("pypdf", "google_genai"):
        logging.getLogger(name).setLevel(logging.CRITICAL)
