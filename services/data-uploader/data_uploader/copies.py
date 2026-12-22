"""Copies the documents of a claim from the claims bucket into our own, inside Cloud Storage, without a download."""

import asyncio
import logging
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Protocol
from uuid import UUID

from eventkit.events import DependencyUnavailable, PermanentError
from google.api_core.exceptions import NotFound, PreconditionFailed
from google.auth.credentials import AnonymousCredentials
from google.cloud import storage

from data_uploader.messages import Document

COPY_SECONDS = 30.0  # for all documents of a claim, at most 10 MB

log = logging.getLogger(__name__)


class DocumentMissing(Exception):
    """The version named in the event does not exist."""


class Copies(Protocol):
    async def copy(self, claim_id: UUID, documents: Sequence[Document]) -> list[Document]: ...


class DocumentCopies:
    def __init__(self, source: str, target: str, project: str, emulator: str | None = None, client: Any = None) -> None:
        """`client` replaces Google in tests."""
        if client is None and emulator:
            client = storage.Client(project, AnonymousCredentials(), client_options={"api_endpoint": emulator})
        self._client = client or storage.Client(project)
        self._source, self._target = self._client.bucket(source), self._client.bucket(target)
        self._source_prefix, self._target_name = f"gs://{source}/", target
        # Own threads: hanging storage must not use up the shared ones.
        self._threads = ThreadPoolExecutor(3, "copies")

    def close(self) -> None:
        self._threads.shutdown(wait=False, cancel_futures=True)
        self._client.close()

    async def copy(self, claim_id: UUID, documents: Sequence[Document]) -> list[Document]:
        """The same documents with the addresses of their copies. Repeating it makes no second copy."""
        if any(not d.uri.startswith(self._source_prefix) for d in documents):
            raise PermanentError("documents: not in the claims bucket")
        run = asyncio.get_running_loop().run_in_executor
        try:
            async with asyncio.timeout(COPY_SECONDS):
                return list(await asyncio.gather(*[run(self._threads, self._copy, claim_id, d) for d in documents]))
        except DocumentMissing:
            raise
        except Exception as error:
            # Storage is away, or our rights are wrong: both concern every claim, so the consumer waits. Only the
            # kind of error is told, because its text can contain an address.
            log.error("storage_unavailable", extra={"error_type": type(error).__name__})
            raise DependencyUnavailable(f"Documents cannot be copied: {type(error).__name__}") from None

    def _copy(self, claim_id: UUID, document: Document) -> Document:
        name = f"claims/{claim_id}/{document.document_id}"
        options: dict[str, Any] = {"timeout": 10, "retry": None}
        copied = self._target.get_blob(name, **options)
        if copied is None:
            generation = int(document.generation)
            original = self._source.blob(document.uri.removeprefix(self._source_prefix), generation=generation)
            try:
                copied = self._source.copy_blob(
                    original, self._target, name, source_generation=generation, if_generation_match=0, **options
                )
            except PreconditionFailed:  # another instance was quicker
                copied = self._target.get_blob(name, **options)
            except NotFound as error:
                if "bucket" in str(error).lower():
                    raise  # the bucket is missing, not the document
                raise DocumentMissing from None
        return document.model_copy(
            update={"uri": f"gs://{self._target_name}/{name}", "generation": str(copied.generation)}
        )
