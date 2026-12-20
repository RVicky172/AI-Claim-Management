"""Which websites may call, what errors look like, and what is logged."""

import logging
from collections.abc import Iterator

import pytest
from eventkit.logs import setup_logging

from claims_api import claims

from .conftest import BODY, WEBSITE, Api, Postgres, log_lines

TRACE = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    yield
    logging.basicConfig(handlers=[], force=True)


@pytest.mark.parametrize(("origin", "may"), [(WEBSITE, True), ("http://example.com", False)])
async def test_only_our_website_may_call(api: Api, origin: str, may: bool) -> None:
    ask = {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type,idempotency-key",
    }
    asked = await api.client.options("/v1/claims", headers=ask)
    assert (asked.headers.get("access-control-allow-origin") == origin) is may
    answered = await api.client.get("/health/live", headers={"Origin": origin})
    assert (answered.headers.get("access-control-allow-origin") == origin) is may


async def test_unexpected_error_hides_the_details(
    api: Api, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    setup_logging("claims-api")

    async def fail(*_: object) -> None:
        raise RuntimeError("internal detail")

    monkeypatch.setattr(claims, "create_claim", fail)
    headers = {**api.headers("claimant"), "Origin": WEBSITE, "traceparent": TRACE}
    headers["Idempotency-Key"] = "0f0a3f57-6f0c-4d0e-9a55-3f1f1c6d1a01"
    response = await api.client.post("/v1/claims", json=BODY, headers=headers)
    assert (response.status_code, response.json()["code"]) == (500, "INTERNAL_ERROR")
    assert "internal detail" not in response.text
    assert response.json()["trace_id"] == TRACE.split("-")[1]
    assert response.headers["access-control-allow-origin"] == WEBSITE  # or the website could not read the error
    lines = log_lines(capsys.readouterr().out)
    assert "internal detail" in next(line for line in lines if line["message"] == "unexpected_error")["stack_trace"]


async def test_database_down_is_a_clear_answer(api: Api, postgres: Postgres) -> None:
    await postgres.stop()
    try:
        response = await api.create("claimant")
    finally:
        await postgres.start()
    assert (response.status_code, response.json()["code"]) == (503, "DATABASE_UNAVAILABLE")


@pytest.mark.parametrize(("method", "path", "status"), [("GET", "/nothing", 404), ("DELETE", "/v1/claims", 405)])
async def test_framework_errors_have_the_same_form(api: Api, method: str, path: str, status: int) -> None:
    assert (await api.client.request(method, path)).status_code == status


async def test_one_line_per_request_without_private_data(api: Api, capsys: pytest.CaptureFixture[str]) -> None:
    setup_logging("claims-api")
    headers = api.headers("claimant")
    created = await api.create("claimant", provider_name="Sample Private Clinic")
    await api.create("claimant", provider_name="Sample Private Clinic", amount_cents=0)
    await api.client.get(created.headers["Location"], headers={**headers, "traceparent": TRACE})
    await api.client.get("/v1/claims/private-text-in-address", headers=headers)
    await api.client.get("/private-address")

    output = capsys.readouterr().out
    lines = [line for line in log_lines(output) if line["message"] == "request"]
    assert [(line["method"], line["route"], line["status"]) for line in lines] == [
        ("POST", "/v1/claims", 201),
        ("POST", "/v1/claims", 422),
        ("GET", "/v1/claims/{claim_id}", 200),
        ("GET", "/v1/claims/{claim_id}", 404),
        ("GET", "unknown", 404),
    ]
    claim_id = created.json()["claim"]["claim_id"]
    assert [line.get("claim_id") for line in lines] == [claim_id, None, claim_id, None, None]
    assert lines[2]["trace_id"] == TRACE.split("-")[1]
    assert all(line["duration_ms"] >= 0 and line["trace_id"] for line in lines)
    for private in ("Private", "private", "Secret", "photo.png", "eyJ"):
        assert private not in output
