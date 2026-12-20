"""Cloud Storage: upload addresses, and which documents have arrived. File bytes never pass through this service."""

import asyncio
import logging
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any, Literal, Protocol
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import google.auth
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from google.auth import iam
from google.auth.credentials import AnonymousCredentials, Signing
from google.auth.transport.requests import Request
from google.cloud import storage

from claims_api.errors import storage_unavailable
from claims_api.rules import object_name
from claims_api.settings import Settings

VALID_FOR = timedelta(minutes=10)
CALL_SECONDS = 3  # one network call
REQUEST_SECONDS = 4  # all calls for one request, waiting for a thread included

log = logging.getLogger(__name__)


class File(Protocol):
    document_id: UUID
    content_type: Any
    size_bytes: int


@dataclass(frozen=True)
class Upload:
    """How the browser sends one file. Whoever has the address may use it: never log it."""

    document_id: UUID
    method: Literal["PUT"]
    url: str
    headers: dict[str, str]
    expires_at: datetime


class LocalSigner(Signing):
    """Local only: a key made at start and never saved. The storage stand-in does not check it."""

    signer_email = "local@example.com"
    signer = None

    def __init__(self) -> None:
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def sign_bytes(self, message: bytes) -> bytes:
        return self.key.sign(message, padding.PKCS1v15(), hashes.SHA256())


class CloudSigner(Signing):
    """Google signs as the identity of this service, so there is no key."""

    signer = None

    def __init__(self, identity: Any, request: Callable[..., Any]) -> None:
        self._identity, self._request = identity, request

    @property
    def signer_email(self) -> str:
        if self._identity.service_account_email == "default":  # the real name comes with the first token
            self._identity.refresh(self._request)
        return str(self._identity.service_account_email)

    def sign_bytes(self, message: bytes) -> bytes:
        signature: bytes = iam.Signer(self._request, self._identity, self.signer_email).sign(message)
        return signature


class DocumentStorage:
    def __init__(self, settings: Settings) -> None:
        self.signer: Signing
        if settings.storage_emulator:
            self.signer = LocalSigner()
            identity: Any = AnonymousCredentials()
            options = {"api_endpoint": settings.storage_emulator}
        else:
            identity, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            self.signer = CloudSigner(identity, partial(Request(), timeout=CALL_SECONDS))
            options = None
        self._public_url = settings.storage_public_url or "https://storage.googleapis.com"
        self._client = storage.Client(settings.project, identity, client_options=options)
        self._bucket = self._client.bucket(settings.documents_bucket)
        # Own threads: hanging storage must not use up the shared ones, which also check sign-in tokens.
        self._threads = ThreadPoolExecutor(4, "storage")

    def close(self) -> None:
        self._threads.shutdown(wait=False, cancel_futures=True)
        self._client.close()

    async def missing_uploads(self, claim_id: UUID, files: Iterable[File], *, is_new: bool = False) -> list[Upload]:
        """One address for each file that has not arrived. A new claim has no files, so storage is not asked."""
        run = partial(asyncio.get_running_loop().run_in_executor, self._threads)
        try:
            async with asyncio.timeout(REQUEST_SECONDS):
                arrived = set() if is_new else await run(self._arrived, claim_id)
                missing = [f for f in files if object_name(claim_id, f.document_id) not in arrived]
                return list(await asyncio.gather(*[run(self.sign_upload, claim_id, f) for f in missing]))
        except Exception as error:
            # Only the kind of error: its text can contain the address.
            log.error("storage_unavailable", extra={"error": type(error).__name__})
            raise storage_unavailable() from None

    def _arrived(self, claim_id: UUID) -> set[str]:
        found = self._client.list_blobs(self._bucket, prefix=f"claims/{claim_id}/", timeout=CALL_SECONDS, retry=None)
        return {blob.name for blob in found}

    def sign_upload(self, claim_id: UUID, file: File) -> Upload:
        content_type = str(file.content_type)
        headers = {
            "x-goog-content-length-range": f"{file.size_bytes},{file.size_bytes}",
            "x-goog-if-generation-match": "0",  # create once, never replace
        }
        url: str = self._bucket.blob(object_name(claim_id, file.document_id)).generate_signed_url(
            version="v4",
            method="PUT",
            expiration=VALID_FOR,
            content_type=content_type,
            headers=dict(headers),  # the library adds Host to what it receives
            credentials=self.signer,
            api_access_endpoint=self._public_url,
        )
        return Upload(file.document_id, "PUT", url, {"Content-Type": content_type, **headers}, _expiry(url))


def _expiry(url: str) -> datetime:
    """Read from the address itself, so that the two cannot differ."""
    signed = parse_qs(urlsplit(url).query)
    start = datetime.strptime(signed["X-Goog-Date"][0], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    return start + timedelta(seconds=int(signed["X-Goog-Expires"][0]))
