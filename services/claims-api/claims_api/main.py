"""Starts the API: python -m claims_api.main"""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from eventkit.logs import setup_logging
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from claims_api.auth import TokenVerifier
from claims_api.database import create_engine
from claims_api.errors import RequestLog, UnexpectedErrors, add_error_answers
from claims_api.firebase import Directory
from claims_api.routes import router
from claims_api.settings import Settings
from claims_api.storage import DocumentStorage


def create_app(settings: Settings, credential: Any = None) -> FastAPI:
    """`credential` replaces the Google identity of the machine, for tests."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        app.state.storage.close()
        await app.state.engine.dispose()

    app = FastAPI(title="Claims API", version="1.0.0", lifespan=lifespan)
    app.state.engine = create_engine(settings.database_url)  # connects when first used
    app.state.verifier = TokenVerifier(settings.project, credential)
    app.state.directory = Directory(app.state.verifier.app)
    app.state.storage = DocumentStorage(settings)
    app.include_router(router)
    add_error_answers(app)
    # The last one added sees the request first.
    app.add_middleware(UnexpectedErrors)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        expose_headers=["Location"],
        max_age=600,
    )
    app.add_middleware(RequestLog)
    return app


def main() -> None:
    setup_logging("claims-api")
    app = create_app(Settings.from_env())
    # log_config=None: uvicorn writes through our JSON logs. RequestLog replaces its access log.
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_config=None, access_log=False)


if __name__ == "__main__":
    main()
