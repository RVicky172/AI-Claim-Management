"""Environment variables, checked once at start. A missing or dangerous one stops the program."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True)
class Settings:
    database_url: str
    project: str
    allowed_origins: tuple[str, ...]
    documents_bucket: str
    # Local only: how this service, and how the browser, reach the storage stand-in.
    storage_emulator: str | None = None
    storage_public_url: str | None = None

    @classmethod
    def from_env(cls, environment: Mapping[str, str] = os.environ) -> Self:
        needed = ("DATABASE_URL", "GCP_PROJECT", "ALLOWED_ORIGINS", "DOCUMENTS_BUCKET")
        missing = [n for n in needed if not environment.get(n)]
        if missing:
            raise ValueError(f"Not set: {', '.join(missing)}")
        if "FIREBASE_AUTH_EMULATOR_HOST" in environment and "K_SERVICE" in environment:
            # The emulator accepts tokens without a signature. Cloud Run always sets K_SERVICE.
            raise ValueError(
                "FIREBASE_AUTH_EMULATOR_HOST must never be set on Cloud Run: anyone could sign in as anyone"
            )
        emulator, public_url = environment.get("STORAGE_EMULATOR_HOST"), environment.get("STORAGE_PUBLIC_URL")
        if (emulator or public_url) and "K_SERVICE" in environment:
            raise ValueError("STORAGE_EMULATOR_HOST and STORAGE_PUBLIC_URL must never be set on Cloud Run")
        if bool(emulator) != bool(public_url):
            raise ValueError("Set both STORAGE_EMULATOR_HOST and STORAGE_PUBLIC_URL, or neither")
        origins = tuple(origin.strip() for origin in environment["ALLOWED_ORIGINS"].split(","))
        if "*" in origins:
            raise ValueError("ALLOWED_ORIGINS must name each website")
        return cls(
            environment["DATABASE_URL"],
            environment["GCP_PROJECT"],
            origins,
            environment["DOCUMENTS_BUCKET"],
            emulator or None,
            public_url or None,
        )
