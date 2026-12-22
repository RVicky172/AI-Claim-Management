from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml
from google.api_core.exceptions import NotFound
from pypdf import PdfWriter

from ai_pre_adjudication.documents import DocumentStore
from ai_pre_adjudication.graph import Reader
from ai_pre_adjudication.main import create_app
from ai_pre_adjudication.settings import Settings

ROOT = Path(__file__).resolve().parents[3]
SAMPLES = ROOT / "tests/samples"
SETTINGS = Settings("fake", "claims-documents", "demo-claims")
CLAIM_ID = "7b1c2f9e-4f5d-4c43-8f0a-0c6a0c1d2e3f"


def pdf(pages: int = 1, **info: str) -> bytes:
    writer, out = PdfWriter(), BytesIO()
    for _ in range(pages):
        writer.add_blank_page(100, 100)
    writer.add_metadata({f"/{key}": value for key, value in info.items()})
    writer.write(out)
    return out.getvalue()


class Bucket:
    """A pretended storage client: files by name and version."""

    def __init__(self) -> None:
        self.files: dict[tuple[str, int], bytes | Exception | Callable[[], bytes]] = {}
        self.downloads: list[tuple[str, int]] = []

    def bucket(self, name: str) -> "Bucket":
        assert name == "claims-documents"
        return self

    def close(self) -> None: ...

    def blob(self, name: str, generation: int) -> Any:
        bucket = self

        class Blob:
            def download_as_bytes(self, end: int, **_: Any) -> bytes:
                bucket.downloads.append((name, generation))
                found = bucket.files.get((name, generation), NotFound("no such file"))
                if isinstance(found, Exception):
                    raise found
                return (found if isinstance(found, bytes) else found())[: end + 1]

        return Blob()

    def request(self, *files: bytes, content_type: str = "application/pdf") -> dict[str, Any]:
        """Stores the files and returns the request that asks about them."""
        for place, data in enumerate(files):
            self.files[f"claims/x/{place}", 5] = data
        document = {"document_id": CLAIM_ID, "generation": "5", "content_type": content_type}
        return {
            "claim_id": CLAIM_ID,
            "claim_type": "DENTAL",
            "documents": [{**document, "uri": f"gs://claims-documents/claims/x/{i}"} for i in range(len(files))],
        }


@pytest.fixture
def bucket() -> Bucket:
    return Bucket()


def client(bucket: Bucket, reader: Reader | None = None) -> httpx.AsyncClient:
    app = create_app(SETTINGS, reader, DocumentStore(SETTINGS, bucket))
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture(scope="session")
def contract() -> dict[str, Any]:
    text = (ROOT / "shared/contracts/openapi/ai-pre-adjudication.v1.yaml").read_text(encoding="utf-8")
    document: dict[str, Any] = yaml.safe_load(text)
    return document
