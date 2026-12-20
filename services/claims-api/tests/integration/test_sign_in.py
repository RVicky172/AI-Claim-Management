"""Firebase's real check. The local emulator accepts expired and changed tokens, so it cannot prove this."""

import time

import httpx
import pytest

from .conftest import BODY, Api, MakeToken, key_and_certificate

ADDRESSES = [("POST", "/v1/claims"), ("GET", "/v1/claims/7b1c2f9e-4f5d-4c43-8f0a-0c6a0c1d2e3f")]


def bad_headers(token: MakeToken) -> dict[str, dict[str, str]]:
    other_key, _ = key_and_certificate()
    valid = token("u")
    header, body, signature = valid.split(".")
    other_body = token("u", role="admin").split(".")[1]
    tokens = {
        "damaged": valid[:-20],
        "not a token": "abc",
        "expired": token("u", iat=int(time.time()) - 7200, exp=int(time.time()) - 3600),
        "other project": token("u", aud="another-project"),
        "other issuer": token("u", iss="https://example.com"),
        "other key": token("u", signer=other_key),
        "changed role": f"{header}.{other_body}.{signature}",
        "no signature": f"{header}.{body}.",
        "no user": token(""),
    }
    return {
        "nothing": {},
        "no bearer": {"Authorization": valid},
        "empty bearer": {"Authorization": "Bearer "},
        "other scheme": {"Authorization": "Basic dTpw"},
        **{name: {"Authorization": f"Bearer {value}"} for name, value in tokens.items()},
    }


@pytest.mark.parametrize(("method", "path"), ADDRESSES)
async def test_bad_tokens_get_one_and_the_same_answer(api: Api, method: str, path: str) -> None:
    answers: dict[str, tuple[int, str]] = {}
    for name, headers in bad_headers(api.token).items():
        response: httpx.Response = await api.client.request(
            method, path, json=BODY if method == "POST" else None, headers={**headers, "Idempotency-Key": "x"}
        )
        problem = response.json()
        problem.pop("trace_id")
        answers[name] = (response.status_code, str(problem))
    assert {status for status, _ in answers.values()} == {401}, answers
    assert len({text for _, text in answers.values()}) == 1
    assert await api.count("claims") == 0


async def test_valid_token_is_accepted(api: Api) -> None:
    assert (await api.create("u")).status_code == 201
