import asyncio
import json
import logging
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import google.auth.exceptions
import httpx
import pytest
from eventkit.events import DependencyUnavailable
from eventkit.tracing import use_trace

from adjudicator.pre_adjudication import LARGEST_ANSWER, PreAdjudication, google_token
from tests.conftest import CLAIM, FACTS, pre_adjudication_schema

GOOD = httpx.Response(200, json=FACTS)
REQUEST_SCHEMA = pre_adjudication_schema(
    "paths", "/v1/assessments", "post", "requestBody", "content", "application/json", "schema"
)
type Answer = httpx.Response | Exception


class Network:
    """Pretended AI pre-adjudication service: gives the prepared answers one after the other."""

    def __init__(self, *answers: Answer, token: Callable[[], str] | None = None, timeout: float = 5) -> None:
        self.answers, self.requests, self.waits = list(answers), list[httpx.Request](), list[float]()
        client = httpx.AsyncClient(transport=httpx.MockTransport(self._answer))
        self.pre_adjudication = PreAdjudication(
            client, "http://pre-adjudication", token, sleep=self._sleep, jitter=lambda: 1.0, attempt_seconds=timeout
        )

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def _sleep(self, seconds: float) -> None:
        self.waits.append(seconds)


def status(code: int) -> httpx.Response:
    return httpx.Response(code, json={"type": "about:blank", "title": "x", "status": code, "code": "X"})


async def test_the_request() -> None:
    network = Network(GOOD)
    with use_trace("00-" + "a" * 32 + "-" + "b" * 16 + "-01"):
        assert await network.pre_adjudication.ask(CLAIM) == FACTS
    (request,) = network.requests
    body = json.loads(request.content)
    REQUEST_SCHEMA.validate(body)
    assert (request.method, str(request.url)) == ("POST", "http://pre-adjudication/v1/assessments")
    assert request.headers["traceparent"] == "00-" + "a" * 32 + "-" + "b" * 16 + "-01"
    assert "authorization" not in request.headers
    assert set(body) == {"claim_id", "claim_type", "documents"}
    assert set(body["documents"][0]) == {"document_id", "uri", "generation", "content_type"}
    assert body["documents"][0]["generation"] == CLAIM.documents[0].generation


@pytest.mark.parametrize(
    "problem", [status(429), status(500), status(502), status(503), httpx.ConnectError("x"), httpx.ReadError("x")]
)
async def test_trying_again(problem: Answer) -> None:
    network = Network(problem, problem, GOOD)
    assert await network.pre_adjudication.ask(CLAIM) == FACTS
    assert network.waits == [2, 8]
    network = Network(*[problem] * 4)
    assert await network.pre_adjudication.ask(CLAIM) is None
    assert (len(network.requests), network.waits) == (3, [2, 8])


async def test_no_answer_in_time_is_tried_again() -> None:
    calls = 0

    async def hang(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        await asyncio.Event().wait()
        raise AssertionError

    async def no_wait(_: float) -> None:
        pass

    client = httpx.AsyncClient(transport=httpx.MockTransport(hang))
    pre_adjudication = PreAdjudication(client, "http://pre-adjudication", None, sleep=no_wait, attempt_seconds=0.01)
    async with asyncio.timeout(5):
        assert await pre_adjudication.ask(CLAIM) is None
    assert calls == 3


def test_waiting_times() -> None:
    pre_adjudication = PreAdjudication(httpx.AsyncClient(), "http://pre-adjudication", None)
    assert pre_adjudication.attempt_seconds == 45
    assert all(0.8 <= pre_adjudication.jitter() <= 1.2 for _ in range(100))


@pytest.mark.parametrize(
    "answer",
    [
        status(422),
        httpx.Response(200, content=b"<html>"),
        httpx.Response(200, json={**FACTS, "confidence": 2}),
        httpx.Response(200, content=b" " * LARGEST_ANSWER + json.dumps(FACTS).encode()),
    ],
)
async def test_giving_up_at_once(answer: httpx.Response) -> None:
    network = Network(answer)
    assert await network.pre_adjudication.ask(CLAIM) is None
    assert (len(network.requests), network.waits) == (1, [])


@pytest.mark.parametrize("code", [401, 403, 404])
async def test_a_wrong_setup_pauses_the_consumer(code: int) -> None:
    with pytest.raises(DependencyUnavailable, match=str(code)):
        await Network(status(code)).pre_adjudication.ask(CLAIM)


@pytest.mark.parametrize("code", [204, 302, 400])
async def test_an_unexpected_answer_concerns_only_this_claim(code: int) -> None:
    with pytest.raises(RuntimeError, match=str(code)):
        await Network(status(code)).pre_adjudication.ask(CLAIM)


async def test_the_token_is_sent() -> None:
    network = Network(status(503), GOOD, token=lambda: "a-token")
    await network.pre_adjudication.ask(CLAIM)
    assert [r.headers["authorization"] for r in network.requests] == ["Bearer a-token"] * 2


async def test_without_a_token_the_consumer_pauses() -> None:
    def fail() -> str:
        raise google.auth.exceptions.DefaultCredentialsError("x")

    network = Network(GOOD, token=fail)
    with pytest.raises(DependencyUnavailable, match="token"):
        await network.pre_adjudication.ask(CLAIM)
    assert network.requests == []


def test_a_google_token_is_kept_while_it_is_valid(monkeypatch: pytest.MonkeyPatch) -> None:
    made: list[Any] = []

    def credentials(audience: str, request: Any) -> Any:
        def refresh(_: Any) -> None:
            made[-1].valid, made[-1].token = True, f"token {len(refreshed)}"
            refreshed.append(audience)

        made.append(SimpleNamespace(valid=False, token=None, refresh=refresh))
        return made[-1]

    refreshed: list[str] = []
    monkeypatch.setattr("google.oauth2.id_token.fetch_id_token_credentials", credentials)
    token = google_token("https://pre-adjudication")
    assert [token(), token()] == ["token 0", "token 0"]
    made[0].valid = False
    assert token() == "token 1"
    assert (len(made), refreshed) == (1, ["https://pre-adjudication"] * 2)


async def test_logs_name_the_problem_and_nothing_private(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="adjudicator")
    secret = {**FACTS, "notes": "SECRET", "confidence": 7}
    await Network(status(503), httpx.ConnectError("SECRET"), httpx.Response(200, json=secret)).pre_adjudication.ask(
        CLAIM
    )
    records = [r for r in caplog.records if r.name.startswith("adjudicator")]
    assert len(records) == 3
    assert "SECRET" not in str([vars(r) for r in records])
