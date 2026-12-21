"""Asks AI pre-adjudication what the documents of a claim say (shared/contracts/openapi/ai-pre-adjudication.v1.yaml)."""

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable
from typing import Any

import google.auth.exceptions
import httpx
from eventkit.events import DependencyUnavailable
from eventkit.tracing import current_traceparent

from adjudicator.messages import Claim, InvalidFacts, parse_facts

log = logging.getLogger(__name__)

WAITS = (2.0, 8.0)  # seconds between the three attempts
ATTEMPT_SECONDS = 45.0  # the service promises an answer within 40
TOKEN_SECONDS = 10.0
LARGEST_ANSWER = 500_000  # bytes; with the facts inside, our own event must stay below Kafka's limit


class _TryAgain(Exception):
    """Quota reached, or the service is down for the moment."""


def _about_one() -> float:
    return random.uniform(0.8, 1.2)  # so that several instances do not ask again at the same moment


class PreAdjudication:
    """`token` returns the value for the Authorization header; it may block. None: no token, local only."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        url: str,
        token: Callable[[], str] | None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        jitter: Callable[[], float] = _about_one,
        attempt_seconds: float = ATTEMPT_SECONDS,
    ) -> None:
        self._client, self._url, self._token, self._sleep = client, url, token, sleep
        self.jitter, self.attempt_seconds = jitter, attempt_seconds

    async def ask(self, claim: Claim) -> dict[str, Any] | None:
        """The facts as received. None if there is no usable answer, so that a person has to look at the claim.

        Raises DependencyUnavailable if our own setup is wrong: then every claim would fail, so the consumer waits.
        """
        for wait in (*WAITS, None):
            try:
                return await self._ask_once(claim)
            except _TryAgain as problem:
                log.warning(
                    "ai_pre_adjudication_unavailable", extra={"problem": str(problem), "last_attempt": wait is None}
                )
            except InvalidFacts as problem:
                log.warning("ai_pre_adjudication_answer_unusable", extra={"problem": str(problem)})
                return None
            if wait is not None:
                await self._sleep(wait * self.jitter())
        return None

    async def _ask_once(self, claim: Claim) -> dict[str, Any]:
        headers = await self._headers()
        # Never the claimed amount, date or provider: the service could repeat them instead of reading.
        question = claim.model_dump(
            mode="json",
            include={
                "claim_id": True,
                "claim_type": True,
                "documents": {"__all__": {"document_id", "uri", "generation", "content_type"}},
            },
        )
        try:
            async with (
                asyncio.timeout(self.attempt_seconds),
                self._client.stream(
                    "POST", f"{self._url}/v1/assessments", json=question, headers=headers, timeout=None
                ) as response,
            ):
                _check(response.status_code)
                body = b""
                async for part in response.aiter_bytes():
                    body += part
                    if len(body) > LARGEST_ANSWER:
                        raise InvalidFacts("too large")
        except (httpx.RequestError, TimeoutError) as error:
            raise _TryAgain(type(error).__name__) from None
        return parse_facts(body)

    async def _headers(self) -> dict[str, str]:
        headers = {}
        if traceparent := current_traceparent():
            headers["traceparent"] = traceparent
        if self._token is not None:
            try:
                async with asyncio.timeout(TOKEN_SECONDS):
                    headers["Authorization"] = f"Bearer {await asyncio.to_thread(self._token)}"
            except (google.auth.exceptions.GoogleAuthError, TimeoutError) as error:
                raise DependencyUnavailable(
                    f"No Google token for the AI pre-adjudication service: {type(error).__name__}"
                ) from None
        return headers


def _check(status: int) -> None:
    if status == 200:
        return
    if status == 429 or status >= 500:
        raise _TryAgain(f"HTTP {status}")
    if status == 422:
        raise InvalidFacts("HTTP 422")
    if status in (401, 403, 404):
        raise DependencyUnavailable(
            f"The AI pre-adjudication service refuses us with HTTP {status}. Check its address and our permission."
        )
    raise RuntimeError(f"Unexpected answer of the AI pre-adjudication service: HTTP {status}")


def google_token(audience: str) -> Callable[[], str]:
    """Returns a function that gives a Google-signed token, and gets a new one shortly before the old one ends."""
    import google.auth.transport.requests
    import google.oauth2.id_token

    request: Any = google.auth.transport.requests.Request()
    credentials: Any = None

    def token() -> str:
        nonlocal credentials
        if credentials is None:
            credentials = google.oauth2.id_token.fetch_id_token_credentials(audience, request=request)
        if not credentials.valid:
            credentials.refresh(request)
        return str(credentials.token)

    return token
