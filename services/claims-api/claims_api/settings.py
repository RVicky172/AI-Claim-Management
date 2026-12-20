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

    @classmethod
    def from_env(cls, environment: Mapping[str, str] = os.environ) -> Self:
        missing = [n for n in ("DATABASE_URL", "GCP_PROJECT", "ALLOWED_ORIGINS") if not environment.get(n)]
        if missing:
            raise ValueError(f"Not set: {', '.join(missing)}")
        if "FIREBASE_AUTH_EMULATOR_HOST" in environment and "K_SERVICE" in environment:
            # The emulator accepts tokens without a signature. Cloud Run always sets K_SERVICE.
            raise ValueError(
                "FIREBASE_AUTH_EMULATOR_HOST must never be set on Cloud Run: anyone could sign in as anyone"
            )
        origins = tuple(origin.strip() for origin in environment["ALLOWED_ORIGINS"].split(","))
        if "*" in origins:
            raise ValueError("ALLOWED_ORIGINS must name each website")
        return cls(environment["DATABASE_URL"], environment["GCP_PROJECT"], origins)
