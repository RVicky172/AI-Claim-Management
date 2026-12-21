"""Fetches the files of one claim and counts their pages."""

import asyncio
import io
import logging
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Protocol

from google.api_core.exceptions import NotFound, RequestRangeNotSatisfiable
from google.auth.credentials import AnonymousCredentials
from google.cloud import storage
from pypdf import PdfReader

from ai_pre_adjudication.errors import Problem, storage_unavailable, wrong_document
from ai_pre_adjudication.settings import Settings

MAX_BYTES = 5 * 1024 * 1024  # the API accepts no larger file
MAX_PAGES = 20
DOWNLOAD_SECONDS = 8
COUNT_SECONDS = 3

log = logging.getLogger(__name__)


class Reference(Protocol):
    uri: str
    generation: str
    content_type: Any


@dataclass(frozen=True)
class Document:
    content_type: str
    data: bytes = field(repr=False)


class DocumentStore:
    def __init__(self, settings: Settings, client: Any = None) -> None:
        if client is None and settings.storage_emulator:
            options = {"api_endpoint": settings.storage_emulator}
            client = storage.Client(settings.project, AnonymousCredentials(), client_options=options)
        self._client = client or storage.Client(settings.project)
        self._bucket = self._client.bucket(settings.documents_bucket)
        self._prefix = f"gs://{settings.documents_bucket}/"
        # Own threads: hanging storage or a strange PDF must not use up the shared ones.
        self._threads = ThreadPoolExecutor(4, "documents")

    def close(self) -> None:
        self._threads.shutdown(wait=False, cancel_futures=True)
        self._client.close()

    async def fetch(self, references: Sequence[Reference]) -> list[Document]:
        """All files, each in exactly the requested version. Raises a Problem if one cannot be used."""
        for place, reference in enumerate(references):
            if not reference.uri.removeprefix(self._prefix) or not reference.uri.startswith(self._prefix):
                fields = [{"field": f"documents.{place}.uri", "message": "Not in our bucket"}]
                raise Problem(422, "VALIDATION_FAILED", "The request is not valid", fields)
        documents = await self._download(references)
        pages = await asyncio.gather(*[self._pages(place, document) for place, document in enumerate(documents)])
        if sum(pages) > MAX_PAGES:
            raise Problem(422, "TOO_MANY_PAGES", f"The documents have more than {MAX_PAGES} pages")
        return documents

    async def _download(self, references: Sequence[Reference]) -> list[Document]:
        run = asyncio.get_running_loop().run_in_executor
        try:
            async with asyncio.timeout(DOWNLOAD_SECONDS):
                files = await asyncio.gather(*[run(self._threads, self._load, r) for r in references])
        except Exception as error:
            # Only the kind of error: its text can contain the address.
            log.error("storage_unavailable", extra={"error_type": type(error).__name__})
            raise storage_unavailable() from None
        for place, data in enumerate(files):
            if data is None:
                raise wrong_document(place, "DOCUMENT_NOT_FOUND", "This version of the file does not exist")
            if not 0 < len(data) <= MAX_BYTES:
                raise wrong_document(place, "DOCUMENT_UNREADABLE", "Empty, or larger than 5 MB")
        return [Document(str(r.content_type), data) for r, data in zip(references, files, strict=True) if data]

    def _load(self, reference: Reference) -> bytes | None:
        blob = self._bucket.blob(reference.uri.removeprefix(self._prefix), generation=int(reference.generation))
        try:
            # One byte more than allowed is enough to see that a file is too large. Part of a file has no checksum.
            data: bytes = blob.download_as_bytes(end=MAX_BYTES, checksum=None, timeout=DOWNLOAD_SECONDS, retry=None)
        except NotFound:
            return None
        except RequestRangeNotSatisfiable:
            return b""  # an empty file has no first byte
        return data

    async def _pages(self, place: int, document: Document) -> int:
        if document.content_type != "application/pdf":
            return 1
        try:
            async with asyncio.timeout(COUNT_SECONDS):
                pages = await asyncio.get_running_loop().run_in_executor(self._threads, _count, document.data)
        except Exception:  # damaged, encrypted, or made to keep us busy
            pages = 0
        if not pages:
            raise wrong_document(place, "DOCUMENT_UNREADABLE", "Not a readable PDF file")
        return pages


def _count(data: bytes) -> int:
    return len(PdfReader(io.BytesIO(data)).pages)
