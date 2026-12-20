"""Cloud Storage: addresses for sending and opening files, and facts about them. Whole files never pass through."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any, Literal, Protocol
from urllib.parse import parse_qs, quote, urlsplit
from uuid import UUID

import google.auth
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from google.auth import iam
from google.auth.credentials import AnonymousCredentials, Signing
from google.auth.transport.requests import Request
from google.cloud import storage

from claims_api.errors import storage_unavailable
from claims_api.rules import StoredFile, object_name
from claims_api.settings import Settings

UPLOAD_VALID_FOR = timedelta(minutes=10)
DOWNLOAD_VALID_FOR = timedelta(minutes=5)
CALL_SECONDS = 3  # one network call
LOOK_AT_BYTES = 16  # of each file, enough to recognise its type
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
        async with self._limited() as run:
            arrived = {} if is_new else await run(self._arrived, claim_id)
            missing = [f for f in files if object_name(claim_id, f.document_id) not in arrived]
            return list(await asyncio.gather(*[run(self.sign_upload, claim_id, f) for f in missing]))

    async def sign_download(self, name: str, generation: int, filename: str) -> tuple[str, datetime]:
        """Address that shows exactly this version of the file in the browser, and when it stops working."""
        async with self._limited() as run:
            url: str = await run(self._sign_download, name, generation, filename)
        return url, _expiry(url)

    def _sign_download(self, name: str, generation: int, filename: str) -> str:
        url: str = self._bucket.blob(name).generate_signed_url(
            version="v4",
            method="GET",
            expiration=DOWNLOAD_VALID_FOR,
            generation=generation,
            response_disposition=f"inline; filename*=UTF-8''{quote(filename, safe='')}",
            credentials=self.signer,
            api_access_endpoint=self._public_url,
        )
        return url

    async def look_at(self, claim_id: UUID, files: Iterable[File]) -> dict[UUID, StoredFile]:
        """Facts about each file. One that has not arrived is missing in the answer."""
        async with self._limited() as run:
            arrived = await run(self._arrived, claim_id)
            names = {f.document_id: object_name(claim_id, f.document_id) for f in files}
            there = {document_id: arrived[name] for document_id, name in names.items() if name in arrived}
            facts = await asyncio.gather(*[run(self._facts, blob) for blob in there.values()])
            return dict(zip(there, facts, strict=True))

    @asynccontextmanager
    async def _limited(self) -> AsyncIterator[Callable[..., Awaitable[Any]]]:
        """Gives a function that runs calls in the storage threads. Any failure or delay becomes the same answer."""
        try:
            async with asyncio.timeout(REQUEST_SECONDS):
                yield partial(asyncio.get_running_loop().run_in_executor, self._threads)
        except Exception as error:
            # Only the kind of error: its text can contain the address.
            log.error("storage_unavailable", extra={"error": type(error).__name__})
            raise storage_unavailable() from None

    def _arrived(self, claim_id: UUID) -> dict[str, storage.Blob]:
        found = self._client.list_blobs(self._bucket, prefix=f"claims/{claim_id}/", timeout=CALL_SECONDS, retry=None)
        return {blob.name: blob for blob in found}

    def _facts(self, blob: storage.Blob) -> StoredFile:
        first = b""
        if blob.size:  # asking for the first bytes of an empty file is an error
            exact = self._bucket.blob(blob.name, generation=blob.generation)
            first = exact.download_as_bytes(
                start=0, end=LOOK_AT_BYTES - 1, timeout=CALL_SECONDS, retry=None, checksum=None
            )
        return StoredFile(blob.size, blob.content_type, int(blob.generation), first)

    def address(self, name: str) -> str:
        return f"gs://{self._bucket.name}/{name}"

    def sign_upload(self, claim_id: UUID, file: File) -> Upload:
        content_type = str(file.content_type)
        headers = {
            "x-goog-content-length-range": f"{file.size_bytes},{file.size_bytes}",
            "x-goog-if-generation-match": "0",  # create once, never replace
        }
        url: str = self._bucket.blob(object_name(claim_id, file.document_id)).generate_signed_url(
            version="v4",
            method="PUT",
            expiration=UPLOAD_VALID_FOR,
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
