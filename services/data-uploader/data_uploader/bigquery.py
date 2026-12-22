"""Sends finished runs to BigQuery, from our own database. BigQuery may be away: claims are decided without it.

A crash can send a run twice. The view `results` counts it once.
"""

import asyncio
import contextlib
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

import httpx

log = logging.getLogger(__name__)

BATCH = 50
POLL = 2.0  # seconds; after failures 4, 8 ... 60
LONGEST_PAUSE = 60.0
SEND_SECONDS = 20.0

FACTS = (
    "has_valid_invoice",
    "provider_name",
    "service_date",
    "invoice_total_cents",
    "currency",
    "suspicious_content",
    "confidence",
    "notes",
    "model",
    "prompt_version",
)


@dataclass(frozen=True)
class FinishedRun:
    run_id: UUID
    claim: dict[str, Any]
    copies: list[dict[str, Any]]
    status: str
    failure_code: str | None
    assessment: dict[str, Any] | None
    comparison: list[dict[str, Any]]
    trace: list[dict[str, Any]]
    started_at: datetime
    completed_at: datetime


class Store(Protocol):
    async def not_exported(self, limit: int) -> list[FinishedRun]: ...

    async def exported(self, run_ids: Sequence[UUID]) -> None: ...


class NotSent(Exception):
    """BigQuery did not take the rows. Its text holds no values."""


def run_row(run: FinishedRun) -> dict[str, Any]:
    """infra/bigquery/runs.json. Every column is named here, so nothing private gets in by accident."""
    claim, facts = run.claim, run.assessment or {}
    return {
        "run_id": str(run.run_id),
        "claim_id": claim["claim_id"],
        "claim_type": claim["claim_type"],
        "claimed_provider_name": claim["provider_name"],
        "claimed_service_date": claim["service_date"],
        "claimed_amount_cents": claim["amount_cents"],
        "claimed_currency": claim["currency"],
        "submitted_at": claim["submitted_at"],
        "status": run.status,
        "failure_code": run.failure_code,
        **{name: facts.get(name) for name in FACTS},
        "line_items": _only(facts.get("line_items", []), "description", "amount_cents"),
        "comparison": _only(run.comparison, "field", "claimed", "found", "agrees"),
        "documents": _only(run.copies, "document_id", "uri", "generation", "content_type", "size_bytes"),
        "started_at": run.started_at.isoformat(),
        "completed_at": run.completed_at.isoformat(),
    }


def step_rows(run: FinishedRun) -> list[dict[str, Any]]:
    """infra/bigquery/agent_steps.json"""
    common = {
        "run_id": str(run.run_id),
        "claim_id": run.claim["claim_id"],
        "completed_at": run.completed_at.isoformat(),
    }
    columns = ("step", "attempt", "result", "duration_ms", "input_tokens", "output_tokens")
    return [{**common, "position": i, **step} for i, step in enumerate(_only(run.trace, *columns), 1)]


def _only(rows: list[dict[str, Any]], *names: str) -> list[dict[str, Any]]:
    return [{name: row.get(name) for name in names} for row in rows]


class Export:
    """`token` returns the value for the Authorization header; it may block. None: no token, local only."""

    def __init__(
        self, store: Store, client: httpx.AsyncClient, url: str, dataset: str, token: Callable[[], str] | None
    ) -> None:
        """`dataset` is project.dataset."""
        project, name = dataset.split(".")
        self._store, self._client, self._token = store, client, token
        self._tables = f"{url}/bigquery/v2/projects/{project}/datasets/{name}/tables"

    async def run(self, stop: asyncio.Event) -> None:
        failures = 0
        while not stop.is_set():
            try:
                found, sent = await self.send_batch()
                failures = failures + 1 if sent < found else 0
                if found == BATCH and not failures:
                    continue  # there is probably more
            except Exception as error:
                # Nothing is lost: the runs stay in our database. So this never stops the service.
                failures += 1
                problem = str(error) if isinstance(error, NotSent) else ""
                log.warning("bigquery_unavailable", extra={"error_type": type(error).__name__, "problem": problem})
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), min(POLL * 2 ** min(failures, 10), LONGEST_PAUSE))

    async def send_batch(self) -> tuple[int, int]:
        """Returns how many runs were found and how many BigQuery has now."""
        found = await self._store.not_exported(BATCH)
        if not found:
            return 0, 0
        steps = [(run.run_id, row) for run in found for row in step_rows(run)]
        refused = await self._insert("agent_steps", [(i, f"{i}-{row['position']}", row) for i, row in steps])
        # Runs last: a run that is visible has its steps.
        refused |= await self._insert("runs", [(r.run_id, str(r.run_id), run_row(r)) for r in found])
        sent = [run.run_id for run in found if run.run_id not in refused]
        if sent:
            await self._store.exported(sent)
            log.info("bigquery_sent", extra={"count": len(sent)})
        return len(found), len(sent)

    async def _insert(self, table: str, rows: list[tuple[UUID, str, dict[str, Any]]]) -> set[UUID]:
        """The runs with a row that BigQuery refuses. The other rows are stored."""
        if not rows:
            return set()
        body = {"skipInvalidRows": True, "rows": [{"insertId": key, "json": row} for _, key, row in rows]}
        headers = {}
        async with asyncio.timeout(SEND_SECONDS):
            if self._token is not None:
                headers["Authorization"] = f"Bearer {await asyncio.to_thread(self._token)}"
            response = await self._client.post(
                f"{self._tables}/{table}/insertAll", json=body, headers=headers, timeout=None
            )
        if response.status_code != 200:
            raise NotSent(f"{table}: HTTP {response.status_code}")
        errors = response.json().get("insertErrors", [])  # reported inside an answer that says 200
        if errors:
            # `location` is the name of a column. The message could quote a value.
            columns = sorted({str(e.get("location", "")) for error in errors for e in error.get("errors", [])})
            log.error("bigquery_rows_refused", extra={"table": table, "count": len(errors), "columns": columns})
        return {rows[int(error.get("index", 0))][0] for error in errors} if errors else set()


def google_token() -> Callable[[], str]:
    """A token of our own identity that may only add rows. Renewed shortly before it ends."""
    import google.auth
    import google.auth.transport.requests

    request: Any = google.auth.transport.requests.Request()
    credentials: Any = None

    def token() -> str:
        nonlocal credentials
        if credentials is None:
            credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/bigquery.insertdata"])
        if not credentials.valid:
            credentials.refresh(request)
        return str(credentials.token)

    return token
