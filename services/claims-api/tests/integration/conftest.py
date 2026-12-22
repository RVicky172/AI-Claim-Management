"""The API against a real PostgreSQL, with Firebase's real token check and a key made here."""

import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import time
from collections.abc import AsyncIterator, Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import google.auth.credentials
import httpx
import pytest
import yaml
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi import FastAPI
from firebase_admin import credentials
from google.auth import crypt, jwt
from jsonschema import Draft202012Validator
from sqlalchemy import text
from testcontainers.core.container import DockerContainer

from claims_api.main import create_app
from claims_api.settings import Settings

# Sets a status directly, with a decision exactly when the status needs one (ck_claims_decision). No id: every claim.
SET_STATUS = text(
    """
    UPDATE claims SET status = CAST(:status AS text),
        decision = CASE WHEN CAST(:status AS text) IN ('DRAFT', 'SUBMITTED') THEN NULL ELSE jsonb_build_object(
            'approved_amount_cents', 0, 'reason_codes', jsonb_build_array('DETAILS_MISMATCH'),
            'summary', 'A person will check your claim.', 'decided_by', 'SYSTEM',
            'decided_at', '2026-12-21T10:15:00+00:00', 'adjudication_id', '9a1b2c3d-4e5f-4a6b-8c7d-0e1f2a3b4c5d') END
    WHERE CAST(:id AS uuid) IS NULL OR id = CAST(:id AS uuid)
    """
)

SERVICE = Path(__file__).resolve().parents[2]
CONTRACT = yaml.safe_load((SERVICE.parents[1] / "shared/contracts/openapi/claims-api.v1.yaml").read_text("utf-8"))
PROJECT = "demo-claims"
WEBSITE = "http://localhost:5173"
BUCKET = "documents"

BODY: dict[str, Any] = {
    "claim_type": "DENTAL",
    "provider_name": "Sample Dental Clinic",
    "service_date": "2026-01-15",
    "amount_cents": 18000,
    "description": "Secret description",
    "documents": [
        {"filename": "private-name.pdf", "content_type": "application/pdf", "size_bytes": 1538},
        {"filename": "photo.png", "content_type": "image/png", "size_bytes": 99},
    ],
}


def alembic(url: str, *arguments: str) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=SERVICE,
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


@dataclass
class Postgres:
    container: Any
    url: str

    async def stop(self) -> None:
        await asyncio.to_thread(self.container.get_wrapped_container().stop, timeout=10)

    async def start(self) -> None:
        await asyncio.to_thread(self.container.get_wrapped_container().start)
        await asyncio.to_thread(self.wait)

    def wait(self) -> None:
        end = time.monotonic() + 60
        while self.container.exec(["pg_isready", "-h", "127.0.0.1", "-U", "postgres"]).exit_code != 0:
            assert time.monotonic() < end
            time.sleep(0.2)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="session")
def postgres() -> Iterator[Postgres]:
    port = free_port()
    container = DockerContainer("postgres:16-alpine").with_bind_ports(5432, port).with_env("POSTGRES_PASSWORD", "test")
    with container:
        database = Postgres(container, f"postgresql+asyncpg://postgres:test@127.0.0.1:{port}/postgres")
        database.wait()
        alembic(database.url, "upgrade", "head")
        yield database


@dataclass
class Storage:
    """The storage stand-in, the same image as in compose.yaml."""

    container: Any
    url: str

    async def pause(self) -> None:
        """Connections are still accepted, but nobody answers."""
        await asyncio.to_thread(self.container.get_wrapped_container().pause)

    async def resume(self) -> None:
        await asyncio.to_thread(self.container.get_wrapped_container().unpause)


@pytest.fixture(scope="session")
def storage() -> Iterator[Storage]:
    port = free_port()
    compose = yaml.safe_load((SERVICE.parents[1] / "compose.yaml").read_text("utf-8"))
    image = compose["services"]["storage-emulator"]["image"]
    command = f"-scheme=http -port=4443 -backend=memory -public-host=127.0.0.1:{port}"
    url = f"http://127.0.0.1:{port}"
    with DockerContainer(image).with_bind_ports(4443, port).with_command(command) as container:
        end = time.monotonic() + 60
        while True:
            try:
                httpx.post(f"{url}/storage/v1/b", json={"name": BUCKET}, timeout=2).raise_for_status()
                break
            except httpx.TransportError:
                assert time.monotonic() < end
                time.sleep(0.1)
        yield Storage(container, url)


class NoIdentity(credentials.Base):  # type: ignore[misc]
    def get_credential(self) -> Any:
        return google.auth.credentials.AnonymousCredentials()


def key_and_certificate() -> tuple[Any, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    private = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    return (
        crypt.RSASigner.from_string(private, key_id="test"),
        certificate.public_bytes(serialization.Encoding.PEM).decode(),
    )


type MakeToken = Callable[..., str]


@pytest.fixture(scope="session")
def keys() -> tuple[Any, str]:
    return key_and_certificate()


@pytest.fixture
def token(keys: tuple[Any, str], monkeypatch: pytest.MonkeyPatch) -> MakeToken:
    """Make a token like Firebase's: token("user", role="admin"). `signer` replaces the key."""
    monkeypatch.delenv("FIREBASE_AUTH_EMULATOR_HOST", raising=False)
    monkeypatch.setattr("google.oauth2.id_token._fetch_certs", lambda request, url: {"test": keys[1]})

    def make(user: str, signer: Any = None, **content: Any) -> str:
        now = int(time.time())
        payload = {
            "iss": f"https://securetoken.google.com/{PROJECT}",
            "aud": PROJECT,
            "sub": user,
            "iat": now - 10,
            "exp": now + 3600,
            "auth_time": now - 10,
            "email": "private@example.com",
            **content,
        }
        encoded: bytes = jwt.encode(signer or keys[0], payload)
        return encoded.decode()

    return make


async def matches_contract(response: httpx.Response) -> None:
    """Every answer in these tests is compared with the contract."""
    await response.aread()
    if response.request.method == "OPTIONS":
        return
    path = response.request.url.path
    template = re.sub("^/v1/claims/[^/]+", "/v1/claims/{claim_id}", path)
    template = re.sub("/documents/[^/]+", "/documents/{document_id}", template)
    operation = CONTRACT["paths"].get(template, {}).get(response.request.method.lower(), {})
    documented = operation.get("responses", {}).get(str(response.status_code))
    if response.status_code >= 400:
        assert response.headers["content-type"] == "application/problem+json"
        assert documented or not operation or response.status_code == 500, f"{path} {response.status_code}"
        schema = {"$ref": "#/components/schemas/Problem"}
    else:
        assert documented, f"{response.request.method} {path} {response.status_code} is not in the contract"
        schema = documented.get("content", {}).get("application/json", {}).get("schema", {})
    validator = Draft202012Validator(
        {**schema, "components": CONTRACT["components"]}, format_checker=Draft202012Validator.FORMAT_CHECKER
    )
    assert [e.message for e in validator.iter_errors(response.json())] == []


@pytest.fixture
async def app(postgres: Postgres, storage: Storage, token: MakeToken) -> AsyncIterator[FastAPI]:
    settings = Settings(postgres.url, PROJECT, (WEBSITE,), BUCKET, storage.url, storage.url)
    app = create_app(settings, NoIdentity())
    async with app.state.engine.begin() as connection:
        await connection.execute(text("TRUNCATE claims, documents, claim_history, claim_reviews, outbox"))
    yield app
    app.state.storage.close()
    await app.state.engine.dispose()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    hooks: Any = {"response": [matches_contract]}
    async with httpx.AsyncClient(transport=transport, base_url="http://test", event_hooks=hooks) as client:
        yield client


FIRST_BYTES = {"application/pdf": b"%PDF-1.7\n", "image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff\xe0"}


async def send_file(upload: dict[str, Any], content: bytes | None = None, **headers: str) -> None:
    """What the browser does. Without `content`, a file of the declared size that starts as it should."""
    if content is None:
        size = int(upload["headers"]["x-goog-content-length-range"].split(",")[0])
        content = FIRST_BYTES[upload["headers"]["Content-Type"]].ljust(size, b"x")[:size]
    async with httpx.AsyncClient() as browser:
        sent = {**upload["headers"], **headers}
        response = await browser.request(upload["method"], upload["url"], content=content, headers=sent)
    assert response.status_code == 200


@dataclass
class Api:
    client: httpx.AsyncClient
    app: FastAPI
    token: MakeToken

    def headers(self, user: str, **content: Any) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token(user, **content)}"}

    async def create(self, user: str, key: object = None, **change: Any) -> httpx.Response:
        headers = {**self.headers(user), "Idempotency-Key": str(key or uuid4())}
        return await self.client.post("/v1/claims", json={**BODY, **change}, headers=headers)

    async def renew(self, user: str, claim_id: object, **content: Any) -> httpx.Response:
        return await self.client.post(f"/v1/claims/{claim_id}/upload-urls", headers=self.headers(user, **content))

    async def submit(self, user: str, claim_id: object, **content: Any) -> httpx.Response:
        headers = self.headers(user, **content)
        return await self.client.post(f"/v1/claims/{claim_id}/submit", headers=headers)

    async def list_claims(self, user: str, **query: Any) -> httpx.Response:
        return await self.client.get("/v1/claims", params=query, headers=self.headers(user))

    async def open_document(self, user: str, claim_id: object, document_id: object, **content: Any) -> httpx.Response:
        address = f"/v1/claims/{claim_id}/documents/{document_id}/download-url"
        return await self.client.get(address, headers=self.headers(user, **content))

    async def ready_draft(self, user: str = "claimant", **change: Any) -> dict[str, Any]:
        """A draft whose files have all arrived."""
        created: dict[str, Any] = (await self.create(user, **change)).json()
        for upload in created["uploads"]:
            await send_file(upload)
        claim: dict[str, Any] = created["claim"]
        return claim

    async def rows(self, query: str) -> list[Any]:
        async with self.app.state.engine.connect() as connection:
            return list((await connection.execute(text(query))).all())

    async def count(self, table: str) -> int:
        async with self.app.state.engine.connect() as connection:
            return int((await connection.execute(text(f"SELECT count(*) FROM {table}"))).scalar())


@pytest.fixture
def api(client: httpx.AsyncClient, app: FastAPI, token: MakeToken) -> Api:
    return Api(client, app, token)


def log_lines(output: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in output.splitlines()]
