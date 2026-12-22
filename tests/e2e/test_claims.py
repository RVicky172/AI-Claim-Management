"""Sign-in, draft claims (feature 010) and sending the documents (011) with the local users."""

import statistics
import time
import urllib.request
import uuid

import pytest
from claims_client import API, ROOT, TYPES, call, send_file

SAMPLE = ROOT / "tests/samples/01-dental-approve"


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


def create(user: dict[str, str], documents: list[dict] | None = None) -> dict:
    claim = body() if documents is None else {**body(), "documents": documents}
    status, answer = call("POST", f"{API}/v1/claims", claim, {**user, "Idempotency-Key": str(uuid.uuid4())})
    assert status == 201, answer
    return answer["claim"]


def test_only_claimants_can_save_a_draft_and_only_they_can_read_it(users):
    assert len(users) == 5
    for name, user in users.items():
        if not name.startswith("claimant"):
            headers = {**user, "Idempotency-Key": str(uuid.uuid4())}
            assert call("POST", f"{API}/v1/claims", body(), headers)[0] == 403
            continue
        claim_id = create(user)["claim_id"]
        answers = {other: call("GET", f"{API}/v1/claims/{claim_id}", headers=h)[0] for other, h in users.items()}
        assert answers == {other: 200 if other == name else 404 for other in users}


def test_sign_in_is_required():
    assert call("POST", f"{API}/v1/claims", body())[0] == 401


def test_database_is_ready():
    assert call("GET", f"{API}/health/ready")[0] == 200


SAMPLES = [f for f in sorted((ROOT / "tests/samples").glob("*/*")) if f.suffix in TYPES]


@pytest.mark.parametrize("file", SAMPLES, ids=lambda f: f"{f.parent.name}/{f.name}")
def test_browser_sends_a_sample_file_to_storage(users, file):
    content = file.read_bytes()
    document = {"filename": file.name, "content_type": TYPES[file.suffix], "size_bytes": len(content)}
    headers = {**users["claimant"], "Idempotency-Key": str(uuid.uuid4())}
    status, created = call("POST", f"{API}/v1/claims", {**body(), "documents": [document]}, headers)
    assert status == 201, created
    claim_id, upload = created["claim"]["claim_id"], created["uploads"][0]

    ask = {
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": upload["method"],
        "Access-Control-Request-Headers": ",".join(sorted(h.lower() for h in upload["headers"])),
    }
    with urllib.request.urlopen(urllib.request.Request(upload["url"], method="OPTIONS", headers=ask), timeout=10) as r:
        assert r.headers["Access-Control-Allow-Origin"] in ("*", ask["Origin"])
        allowed = r.headers["Access-Control-Allow-Headers"].lower()
        assert all(header.lower() in allowed for header in upload["headers"])
    send_file(upload, content)

    name = f"claims%2F{claim_id}%2F{upload['document_id']}"
    stored = f"http://127.0.0.1:4443/storage/v1/b/claims-documents/o/{name}?alt=media"
    with urllib.request.urlopen(stored, timeout=10) as r:
        assert r.read() == content
    renewed = call("POST", f"{API}/v1/claims/{claim_id}/upload-urls", headers=users["claimant"])
    assert renewed == (200, {"uploads": []})


def test_claim_requests_are_fast(users):
    user, times = users["claimant"], {"create": [], "read": [], "renew": []}
    file = body()["documents"][0]
    for _ in range(50):
        started = time.perf_counter()
        claim_id = create(user, [file] * 3)["claim_id"]
        times["create"].append(time.perf_counter() - started)
        started = time.perf_counter()
        assert call("GET", f"{API}/v1/claims/{claim_id}", headers=user)[0] == 200
        times["read"].append(time.perf_counter() - started)
        started = time.perf_counter()
        status, answer = call("POST", f"{API}/v1/claims/{claim_id}/upload-urls", headers=user)
        times["renew"].append(time.perf_counter() - started)
        assert (status, len(answer["uploads"])) == (200, 3)
    p95 = {name: round(statistics.quantiles(values, n=20)[-1] * 1000) for name, values in times.items()}
    print(f"p95 in ms: {p95}")
    assert p95["read"] < 100
    assert max(p95.values()) < 150
