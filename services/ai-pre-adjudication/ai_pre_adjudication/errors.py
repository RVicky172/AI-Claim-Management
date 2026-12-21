"""Problem answers (RFC 9457), and one log line per request."""

import logging
import time
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ai_pre_adjudication.logs import current_trace_id, request_fields, trace_id_from

log = logging.getLogger(__name__)


class Problem(Exception):
    """422 means: repeating does not help. 429 and 503 mean: try again later."""

    def __init__(self, status: int, code: str, title: str, errors: list[dict[str, str]] | None = None) -> None:
        super().__init__(code)
        self.status, self.code, self.title, self.errors = status, code, title, errors

    def response(self) -> JSONResponse:
        content: dict[str, Any] = {
            "type": "about:blank",
            "title": self.title,
            "status": self.status,
            "code": self.code,
            "trace_id": current_trace_id(),
        }
        if self.errors:
            content["errors"] = self.errors
        return JSONResponse(content, self.status, media_type="application/problem+json")


def wrong_document(place: int, code: str, message: str) -> Problem:
    return Problem(422, code, "A document cannot be used", [{"field": f"documents.{place}", "message": message}])


def storage_unavailable() -> Problem:
    return Problem(503, "STORAGE_UNAVAILABLE", "Documents are not available at the moment")


def model_unavailable() -> Problem:
    return Problem(503, "MODEL_UNAVAILABLE", "The model is not available at the moment")


def add_error_answers(app: FastAPI) -> None:
    @app.exception_handler(Problem)
    async def problem(_: Request, error: Problem) -> JSONResponse:
        return error.response()

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        # Field and reason only. The value is not repeated.
        fields = [
            {"field": ".".join(str(part) for part in p["loc"][1:]) or "body", "message": p["msg"]}
            for p in error.errors()
        ]
        return Problem(422, "VALIDATION_FAILED", "The request is not valid", fields).response()

    @app.exception_handler(HTTPException)
    async def http(_: Request, error: HTTPException) -> JSONResponse:
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(error.status_code, "REQUEST_REFUSED")
        return Problem(error.status_code, code, "The request was refused").response()


class RequestLog:
    """Continues the caller's trace, writes one line per request, and hides the details of unexpected errors."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started, status = time.perf_counter(), 0

        async def note(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        traceparent = next((v.decode("latin-1") for k, v in scope["headers"] if k == b"traceparent"), "")
        token = request_fields.set({"trace_id": trace_id_from(traceparent)})
        try:
            await self.app(scope, receive, note)
        except Exception as error:
            # The kind and place of the error only: its text could quote a document.
            place = error.__traceback__
            while place and place.tb_next:
                place = place.tb_next
            where = f"{place.tb_frame.f_code.co_filename}:{place.tb_lineno}" if place else ""
            log.error("unexpected_error", extra={"error_type": type(error).__name__, "where": where})
            if not status:
                await Problem(500, "INTERNAL_ERROR", "Something went wrong").response()(scope, receive, note)
        finally:
            fields = {
                "method": scope["method"],
                "route": getattr(scope.get("route"), "path", "unknown"),
                "status": status,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
            log.info("request", extra=fields)
            request_fields.reset(token)
