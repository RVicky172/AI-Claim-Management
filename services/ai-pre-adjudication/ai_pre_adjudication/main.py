"""Starts the API: python -m ai_pre_adjudication.main"""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal, Protocol
from uuid import UUID

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel, Field, StringConstraints

from ai_pre_adjudication.documents import Document, DocumentStore
from ai_pre_adjudication.errors import RequestLog, add_error_answers, model_unavailable
from ai_pre_adjudication.facts import Facts, Seen, to_facts
from ai_pre_adjudication.fake import FakeReader
from ai_pre_adjudication.logs import request_fields, setup_logging
from ai_pre_adjudication.settings import Settings

REQUEST_SECONDS = 38.0  # the contract promises 40, and the adjudicator waits 45


class Reader(Protocol):
    model: str
    prompt_version: str

    async def read(self, claim_type: str, documents: list[Document], deadline: float) -> Seen: ...


class DocumentReference(BaseModel):
    document_id: UUID
    uri: Annotated[str, StringConstraints(pattern="^gs://", max_length=1100)]
    generation: Annotated[str, StringConstraints(pattern="^[0-9]{1,20}$")]
    content_type: Literal["application/pdf", "image/jpeg", "image/png"]


class AssessmentRequest(BaseModel):
    claim_id: UUID
    claim_type: Literal["MEDICAL", "DENTAL", "OPTICAL"]
    documents: list[DocumentReference] = Field(min_length=1, max_length=3)


def choose_reader(settings: Settings) -> Reader:
    if settings.provider == "fake":
        return FakeReader()
    from ai_pre_adjudication.gemini import GeminiReader  # loading Google's library takes a second

    return GeminiReader(settings)


def create_app(settings: Settings, reader: Reader | None = None, store: DocumentStore | None = None) -> FastAPI:
    """`reader` and `store` can be replaced in tests."""
    reader, store = reader or choose_reader(settings), store or DocumentStore(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        store.close()

    app = FastAPI(title="AI Pre-Adjudication API", version="1.0.0", lifespan=lifespan)

    @app.get("/health/live", operation_id="live", tags=["operations"])
    async def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/assessments", operation_id="assessDocuments")
    async def assess(request: AssessmentRequest) -> Facts:
        (request_fields.get() or {})["claim_id"] = str(request.claim_id)
        deadline = asyncio.get_running_loop().time() + REQUEST_SECONDS
        try:
            async with asyncio.timeout_at(deadline):
                documents = await store.fetch(request.documents)
                seen = await reader.read(request.claim_type, documents, deadline)
        except TimeoutError:
            raise model_unavailable() from None
        return to_facts(seen, reader.model, reader.prompt_version)

    add_error_answers(app)
    app.add_middleware(RequestLog)
    return app


def main() -> None:
    setup_logging()
    app = create_app(Settings.from_env())
    # log_config=None: uvicorn writes through our JSON logs. RequestLog replaces its access log.
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_config=None, access_log=False)


if __name__ == "__main__":
    main()
