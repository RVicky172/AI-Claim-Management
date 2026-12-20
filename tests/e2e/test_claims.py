"""Sign-in and draft claims with the five local users (feature 010)."""

import json
import statistics
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
API = "http://127.0.0.1:8080"
SAMPLE = ROOT / "tests/samples/01-dental-approve"


def call(method: str, url: str, body: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})}
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


@pytest.fixture(scope="module")
def users() -> dict[str, dict[str, str]]:
    """Authorization header of each local user, by the first part of the email address."""
    found = {}
    for user in json.loads((ROOT / ".local/users.json").read_text(encoding="utf-8")):
        status, answer = call(
            "POST",
            "http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=local",
            {"email": user["email"], "password": user["password"], "returnSecureToken": True},
        )
        assert status == 200
        found[user["email"].split("@")[0]] = {"Authorization": f"Bearer {answer['idToken']}"}
    return found


def body() -> dict:
    file = SAMPLE / "invoice.pdf"
    return {
        "claim_type": "DENTAL",
        "provider_name": "Sample Dental Clinic",
        "service_date": "2026-12-06",
        "amount_cents": 18000,
        "documents": [
            {"filename": file.name, "content_type": "application/pdf", "size_bytes": file.stat().st_size},
        ],
    }


def create(user: dict[str, str]) -> dict:
    status, answer = call("POST", f"{API}/v1/claims", body(), {**user, "Idempotency-Key": str(uuid.uuid4())})
    assert status == 201, answer
    return answer["claim"]


def test_every_user_can_save_a_draft_that_only_they_can_read(users):
    assert len(users) == 5
    for name, user in users.items():
        claim_id = create(user)["claim_id"]
        answers = {other: call("GET", f"{API}/v1/claims/{claim_id}", headers=h)[0] for other, h in users.items()}
        assert answers == {other: 200 if other == name else 404 for other in users}


def test_sign_in_is_required():
    assert call("POST", f"{API}/v1/claims", body())[0] == 401


def test_database_is_ready():
    assert call("GET", f"{API}/health/ready")[0] == 200


def test_creating_and_reading_are_fast(users):
    user, times = users["claimant"], {"create": [], "read": []}
    for _ in range(50):
        started = time.perf_counter()
        claim_id = create(user)["claim_id"]
        times["create"].append(time.perf_counter() - started)
        started = time.perf_counter()
        assert call("GET", f"{API}/v1/claims/{claim_id}", headers=user)[0] == 200
        times["read"].append(time.perf_counter() - started)
    p95 = {name: round(statistics.quantiles(values, n=20)[-1] * 1000) for name, values in times.items()}
    print(f"p95 in ms: {p95}")
    assert max(p95.values()) < 100
