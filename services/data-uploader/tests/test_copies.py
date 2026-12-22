"""Copying with a pretended Cloud Storage that behaves like the real one: exact versions, and no overwriting."""

from typing import Any

import pytest
from eventkit.events import DependencyUnavailable, PermanentError
from google.api_core.exceptions import Forbidden, NotFound, PreconditionFailed, ServiceUnavailable

from data_uploader.copies import DocumentCopies, DocumentMissing
from data_uploader.messages import Document
from tests.conftest import CLAIM

THEIRS = "example-claims-documents"
FIRST = CLAIM.documents[0]
IDS = [FIRST.document_id, "c5a2d8d4-1c1b-4d0f-8a56-5b7f0e9a1b2d", "c5a2d8d4-1c1b-4d0f-8a56-5b7f0e9a1b2e"]
DOCUMENTS = [
    Document.model_validate_json(
        FIRST.model_copy(
            update={"document_id": i, "uri": f"gs://{THEIRS}/claims/{CLAIM.claim_id}/{i}"}
        ).model_dump_json()
    )
    for i in IDS
]


class Blob:
    def __init__(self, name: str, generation: int, data: bytes = b"") -> None:
        self.name, self.generation, self.data = name, generation, data


class Storage:
    """`stop_after`: the network is gone after so many copies."""

    def __init__(self, *documents: Document) -> None:
        self.files = {
            (THEIRS, d.uri.split("/", 3)[3], int(d.generation)): str(d.document_id).encode() for d in documents
        }
        self.before = dict(self.files)
        self.copies = 0
        self.stop_after = 99
        self.overwrites = False  # the local stand-in ignores if_generation_match
        self.error: Exception | None = None

    def bucket(self, name: str) -> "Bucket":
        return Bucket(self, name)

    def close(self) -> None: ...

    def ours(self) -> dict[str, bytes]:
        return {name: data for (bucket, name, _), data in self.files.items() if bucket == "ours"}


class Bucket:
    def __init__(self, storage: Storage, name: str) -> None:
        self.storage, self.name = storage, name

    def blob(self, name: str, generation: int) -> Blob:
        return Blob(name, generation)

    def get_blob(self, name: str, **_: Any) -> Blob | None:
        found = [Blob(n, g, d) for (b, n, g), d in self.storage.files.items() if (b, n) == (self.name, name)]
        return found[-1] if found else None

    def copy_blob(
        self, blob: Blob, target: "Bucket", name: str, source_generation: int, if_generation_match: int, **_: Any
    ) -> Blob:
        if self.storage.error:
            raise self.storage.error
        if self.storage.copies >= self.storage.stop_after:
            raise ServiceUnavailable("SECRET address")
        key = (self.name, blob.name, source_generation)
        if key not in self.storage.files:
            raise NotFound("No such object: x")
        assert if_generation_match == 0
        if target.get_blob(name) and not self.storage.overwrites:
            raise PreconditionFailed("x")
        self.storage.copies += 1
        generation = 1000 + self.storage.copies
        self.storage.files[target.name, name, generation] = self.storage.files[key]
        return Blob(name, generation)


def copier(storage: Storage) -> DocumentCopies:
    return DocumentCopies(THEIRS, "ours", "p", client=storage)


async def test_each_document_is_copied_in_the_version_of_the_event() -> None:
    storage = Storage(*DOCUMENTS)
    newer = (THEIRS, f"claims/{CLAIM.claim_id}/{IDS[0]}", int(FIRST.generation) + 1)
    storage.files[newer] = b"changed later"
    copies = await copier(storage).copy(CLAIM.claim_id, DOCUMENTS)
    assert storage.ours() == {f"claims/{CLAIM.claim_id}/{i}": str(i).encode() for i in IDS}
    assert [c.uri for c in copies] == [f"gs://ours/claims/{CLAIM.claim_id}/{i}" for i in IDS]
    assert {int(c.generation) for c in copies} == {1001, 1002, 1003}
    assert [(c.content_type, c.size_bytes) for c in copies] == [(d.content_type, d.size_bytes) for d in DOCUMENTS]
    assert storage.files.items() >= storage.before.items()  # the originals are untouched


@pytest.mark.parametrize("stop_after", [0, 1, 2, 3])
async def test_stopping_anywhere_and_repeating_gives_one_copy_each(stop_after: int) -> None:
    storage = Storage(*DOCUMENTS)
    storage.stop_after = stop_after
    if stop_after < 3:
        with pytest.raises(DependencyUnavailable):
            await copier(storage).copy(CLAIM.claim_id, DOCUMENTS)
    else:
        await copier(storage).copy(CLAIM.claim_id, DOCUMENTS)
    storage.stop_after = 99
    again = await copier(storage).copy(CLAIM.claim_id, DOCUMENTS)
    assert (storage.copies, len(storage.ours()), len(again)) == (3, 3, 3)


async def test_nothing_is_overwritten_where_storage_would_allow_it() -> None:
    storage = Storage(FIRST)
    storage.overwrites = True
    first = await copier(storage).copy(CLAIM.claim_id, [FIRST])
    assert await copier(storage).copy(CLAIM.claim_id, [FIRST]) == first
    assert storage.copies == 1


async def test_another_instance_was_quicker() -> None:
    storage = Storage(FIRST)
    bucket_get, asked = Bucket.get_blob, 0

    class Late(Bucket):
        def get_blob(self, name: str, **options: Any) -> Blob | None:
            nonlocal asked
            asked += 1
            if asked == 1:  # right after we looked, the other one copies
                storage.files["ours", name, 5] = b"theirs"
                return None
            return bucket_get(self, name, **options)

    storage.bucket = lambda name: Late(storage, name)  # type: ignore[method-assign]
    [copy] = await copier(storage).copy(CLAIM.claim_id, [FIRST])
    assert (copy.generation, storage.copies) == ("5", 0)


async def test_a_missing_version_concerns_this_claim_only() -> None:
    with pytest.raises(DocumentMissing):
        await copier(Storage(*DOCUMENTS[:2])).copy(CLAIM.claim_id, DOCUMENTS)


@pytest.mark.parametrize(
    "error",
    [
        Forbidden("SECRET"),
        NotFound("The specified bucket does not exist. SECRET"),
        ConnectionError("SECRET"),
    ],
)
async def test_storage_away_or_a_wrong_setup_makes_the_consumer_wait(
    error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    storage = Storage(FIRST)
    storage.error = error
    with pytest.raises(DependencyUnavailable) as problem:
        await copier(storage).copy(CLAIM.claim_id, [FIRST])
    assert "SECRET" not in str(problem.value) + str([vars(r) for r in caplog.records])


async def test_a_document_of_another_bucket_is_refused() -> None:
    other = FIRST.model_copy(update={"uri": FIRST.uri.replace(THEIRS, THEIRS + "-2")})
    storage = Storage(other)
    with pytest.raises(PermanentError):
        await copier(storage).copy(CLAIM.claim_id, [other])
    assert storage.copies == 0
