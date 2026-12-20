"""Error answers in RFC 9457 format, and one log line per request."""

import logging
import time
from collections.abc import Mapping
from typing import Any

import asyncpg
from eventkit.tracing import current_trace_id, use_trace
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger(__name__)

CHECK_INPUT = "Please check your input"
DATABASE_DOWN = (
    OperationalError,
    InterfaceError,
    PoolTimeoutError,
    OSError,  # connection refused; includes TimeoutError
    asyncpg.PostgresConnectionError,
    asyncpg.CannotConnectNowError,
)


class Problem(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        title: str,
        *,
        errors: list[dict[str, str]] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status, self.code, self.title, self.errors, self.headers = status, code, title, errors, headers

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
        return JSONResponse(content, self.status, self.headers, media_type="application/problem+json")


def not_found() -> Problem:
    return Problem(404, "NOT_FOUND", "Not found")


def database_unavailable() -> Problem:
    return Problem(503, "DATABASE_UNAVAILABLE", "Please try again in a moment")


def storage_unavailable() -> Problem:
    return Problem(503, "STORAGE_UNAVAILABLE", "Please try again in a moment")


def invalid_field(field: str, message: str) -> Problem:
    return Problem(422, "VALIDATION_FAILED", CHECK_INPUT, errors=[{"field": field, "message": message}])


def documents_missing(errors: list[dict[str, str]]) -> Problem:
    return Problem(409, "DOCUMENTS_MISSING", "Some documents have not been uploaded yet", errors=errors)


def documents_wrong(errors: list[dict[str, str]]) -> Problem:
    title = "Some files are not what they were declared to be. Please start a new claim."
    return Problem(422, "DOCUMENT_CONTENT_MISMATCH", title, errors=errors)


def add_error_answers(app: FastAPI) -> None:
    @app.exception_handler(Problem)
    async def problem(_: Request, error: Problem) -> JSONResponse:
        return error.response()

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        problems = error.errors()
        if any(p["loc"][0] == "path" for p in problems):
            return not_found().response()  # for example an ID that is not a UUID
        # Field and reason only. The value is not repeated.
        fields = [
            {
                "field": ".".join(str(part) for part in p["loc"][1:]) or "body",
                "message": p["msg"].removeprefix("Value error, "),
            }
            for p in problems
        ]
        return Problem(422, "VALIDATION_FAILED", CHECK_INPUT, errors=fields).response()

    @app.exception_handler(HTTPException)
    async def http(_: Request, error: HTTPException) -> JSONResponse:
        if error.status_code == 404:
            return not_found().response()
        if error.status_code == 405:
            return Problem(405, "METHOD_NOT_ALLOWED", "Method not allowed", headers=error.headers).response()
        return Problem(error.status_code, "REQUEST_REFUSED", "The request was refused").response()


class UnexpectedErrors:
    """Turns everything nobody expected into an answer without internal details. The details go to the log."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        answering = False

        async def note(message: Message) -> None:
            nonlocal answering
            answering = True
            await send(message)

        try:
            await self.app(scope, receive, note)
        except Exception as error:
            if answering or scope["type"] != "http":
                raise
            if isinstance(error, DATABASE_DOWN):
                log.error("database_unavailable", extra={"error_type": type(error).__name__})
                problem = database_unavailable()
            else:
                log.exception("unexpected_error")
                problem = Problem(500, "INTERNAL_ERROR", "Something went wrong")
            await problem.response()(scope, receive, send)


class RequestLog:
    """Continues the caller's trace and writes one line per request. Never the address: it could hold private data."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started, status = time.perf_counter(), 500

        async def note(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        traceparent = next((v.decode("latin-1") for k, v in scope["headers"] if k == b"traceparent"), None)
        with use_trace(traceparent):
            try:
                await self.app(scope, receive, note)
            finally:
                fields = {
                    "method": scope["method"],
                    "route": getattr(scope.get("route"), "path", "unknown"),
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }
                if claim_id := scope.get("claim_id"):
                    fields["claim_id"] = claim_id
                log.info("request", extra=fields)
