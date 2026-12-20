"""Upload addresses, checked with Google's published V4 signing rules and not with the library that made them."""

import base64
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from urllib.parse import parse_qsl, quote, urlsplit
from uuid import UUID, uuid4

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from google.auth.credentials import AnonymousCredentials

from claims_api.rules import ContentType
from claims_api.settings import Settings
from claims_api.storage import CloudSigner, DocumentStorage, LocalSigner, Upload

from . import LOCAL
from .test_auth import ENVIRONMENT

CLAIM = uuid4()


@dataclass
class File:
    document_id: UUID
    content_type: ContentType = ContentType.PDF
    size_bytes: int = 1538
    filename: str = "private-name.pdf"


def is_signed(signer: LocalSigner, url: str, method: str, headers: dict[str, str]) -> bool:
    """What Cloud Storage does when the request arrives."""
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    signature = bytes.fromhex(query.pop("X-Goog-Signature"))
    sent = {name.lower(): value for name, value in headers.items()} | {"host": parts.netloc}
    request = [
        method,
        parts.path,
        "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in sorted(query.items())),
        "".join(f"{name}:{value}\n" for name, value in sorted(sent.items())),
        ";".join(sorted(sent)),
        "UNSIGNED-PAYLOAD",
    ]
    digest = hashlib.sha256("\n".join(request).encode()).hexdigest()
    scope = query["X-Goog-Credential"].split("/", 1)[1]
    text = "\n".join(["GOOG4-RSA-SHA256", query["X-Goog-Date"], scope, digest])
    try:
        signer.key.public_key().verify(signature, text.encode(), padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        return False
    return True


@pytest.fixture
def documents() -> DocumentStorage:
    return DocumentStorage(LOCAL)


def sign(documents: DocumentStorage) -> tuple[Upload, LocalSigner]:
    assert isinstance(documents.signer, LocalSigner)
    return documents.sign_upload(CLAIM, File(uuid4())), documents.signer


def test_signature_fixes_object_method_type_size_and_create_once(documents: DocumentStorage) -> None:
    upload, signer = sign(documents)
    assert upload.headers == {
        "Content-Type": "application/pdf",
        "x-goog-content-length-range": "1538,1538",
        "x-goog-if-generation-match": "0",
    }
    assert is_signed(signer, upload.url, upload.method, upload.headers)

    other_object = upload.url.replace(str(upload.document_id), str(uuid4()))
    assert not is_signed(signer, other_object, upload.method, upload.headers)
    assert not is_signed(signer, upload.url, "GET", upload.headers)
    for name, value in {
        "Content-Type": "image/png",
        "x-goog-content-length-range": "1,5242880",
        "x-goog-if-generation-match": "1",
    }.items():
        assert not is_signed(signer, upload.url, upload.method, {**upload.headers, name: value})
        without = {k: v for k, v in upload.headers.items() if k != name}
        assert not is_signed(signer, upload.url, upload.method, without)


def test_valid_for_ten_minutes(documents: DocumentStorage) -> None:
    before = datetime.now(UTC)
    upload, signer = sign(documents)
    assert dict(parse_qsl(urlsplit(upload.url).query))["X-Goog-Expires"] == "600"
    late = upload.expires_at - before - timedelta(minutes=10)
    assert timedelta(seconds=-1) <= late <= timedelta(seconds=1)
    longer = upload.url.replace("X-Goog-Expires=600", "X-Goog-Expires=6000")
    assert not is_signed(signer, longer, upload.method, upload.headers)


def test_address_holds_only_ids(documents: DocumentStorage) -> None:
    upload, _ = sign(documents)
    parts = urlsplit(upload.url)
    assert f"{parts.scheme}://{parts.netloc}" == LOCAL.storage_public_url
    assert parts.path == f"/documents/claims/{CLAIM}/{upload.document_id}"
    assert "private" not in upload.url


async def test_download_shows_one_version_of_one_file_for_five_minutes(documents: DocumentStorage) -> None:
    signer = documents.signer
    assert isinstance(signer, LocalSigner)
    name, before = f"claims/{CLAIM}/{uuid4()}", datetime.now(UTC)
    url, expires_at = await documents.sign_download(name, 1797757947961735, 'Rechnung "ü"\n.pdf')
    assert timedelta(seconds=-1) <= expires_at - before - timedelta(minutes=5) <= timedelta(seconds=1)
    assert urlsplit(url).path == f"/documents/{name}"
    query = dict(parse_qsl(urlsplit(url).query))
    assert query["generation"] == "1797757947961735"
    assert query["response-content-disposition"] == "inline; filename*=UTF-8''Rechnung%20%22%C3%BC%22%0A.pdf"

    assert is_signed(signer, url, "GET", {})
    assert not is_signed(signer, url, "PUT", {})
    for old, new in {
        name: f"claims/{CLAIM}/{uuid4()}",
        "generation=1797757947961735": "generation=1",
        "X-Goog-Expires=300": "X-Goog-Expires=3000",
        "inline": "attachment",
    }.items():
        assert old in url
        assert not is_signed(signer, url.replace(old, new), "GET", {})


class Identity:
    """Like the identity of a Cloud Run service: its name is known after the first token."""

    service_account_email = "default"
    universe_domain = "googleapis.com"

    def refresh(self, request: Any) -> None:
        self.service_account_email = "sa-claims-api@example.com"

    def before_request(self, request: Any, method: str, url: str, headers: dict[str, str]) -> None:
        headers["authorization"] = "Bearer token"


def test_in_the_cloud_google_signs(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[dict[str, Any]] = []

    def google(**request: Any) -> Any:
        asked.append(request)
        answer = {"signedBlob": base64.b64encode(b"signed").decode()}
        return SimpleNamespace(status=200, data=json.dumps(answer).encode())

    signer = CloudSigner(Identity(), google)
    monkeypatch.setattr("google.auth.default", lambda scopes: (AnonymousCredentials(), "demo"))
    cloud = DocumentStorage(Settings.from_env({**ENVIRONMENT, "K_SERVICE": "claims-api"}))
    assert isinstance(cloud.signer, CloudSigner)
    cloud.signer = signer
    upload = cloud.sign_upload(CLAIM, File(uuid4()))
    assert upload.url.startswith(f"https://storage.googleapis.com/documents/claims/{CLAIM}/")
    assert upload.url.endswith(f"X-Goog-Signature={b'signed'.hex()}")
    assert "sa-claims-api%40example.com" in upload.url
    assert "/sa-claims-api@example.com:signBlob" in asked[0]["url"]


@pytest.mark.parametrize("name", ["STORAGE_EMULATOR_HOST", "STORAGE_PUBLIC_URL"])
def test_local_storage_is_refused_on_cloud_run(name: str) -> None:
    local = {**ENVIRONMENT, "STORAGE_EMULATOR_HOST": "http://x", "STORAGE_PUBLIC_URL": "http://x"}
    assert Settings.from_env(local).storage_emulator == "http://x"
    with pytest.raises(ValueError, match="never"):
        Settings.from_env({**ENVIRONMENT, name: "http://x", "K_SERVICE": "claims-api"})
    with pytest.raises(ValueError, match="both"):
        Settings.from_env({**ENVIRONMENT, name: "http://x"})


def test_every_start_makes_another_key() -> None:
    keys = {LocalSigner().key.public_key().public_numbers().n for _ in range(2)}
    assert len(keys) == 2
