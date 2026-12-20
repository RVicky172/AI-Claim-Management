"""What the website does, in a few functions, for the end-to-end tests."""

import json
import subprocess
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = "http://127.0.0.1:8080"
TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".png": "image/png"}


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


def send_file(upload: dict, content: bytes) -> None:
    request = urllib.request.Request(upload["url"], data=content, method=upload["method"], headers=upload["headers"])
    with urllib.request.urlopen(request, timeout=10) as response:
        assert response.status == 200


def draft_of_sample(user: dict[str, str], folder: Path) -> str:
    """Create the claim of a sample and send its files. Returns the claim ID."""
    sample = json.loads((folder / "claim.json").read_text(encoding="utf-8"))
    files = [folder / name for name in sample["documents"]]
    documents = [{"filename": f.name, "content_type": TYPES[f.suffix], "size_bytes": f.stat().st_size} for f in files]
    headers = {**user, "Idempotency-Key": str(uuid.uuid4())}
    status, created = call("POST", f"{API}/v1/claims", {**sample["claim"], "documents": documents}, headers)
    assert status == 201, created
    for file, upload in zip(files, created["uploads"], strict=True):
        send_file(upload, file.read_bytes())
    return created["claim"]["claim_id"]


def submit(user: dict[str, str], claim_id: str, **headers: str) -> tuple[int, dict]:
    return call("POST", f"{API}/v1/claims/{claim_id}/submit", headers={**user, **headers})


def compose(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", "compose", *arguments], cwd=ROOT, capture_output=True, text=True, timeout=120, check=True
    )
    return result.stdout
