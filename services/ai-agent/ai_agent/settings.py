"""Environment variables, checked once at start. A missing or dangerous one stops the program."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True)
class Settings:
    provider: str
    documents_bucket: str
    project: str
    model: str = ""
    storage_emulator: str | None = None  # local only

    @classmethod
    def from_env(cls, environment: Mapping[str, str] = os.environ) -> Self:
        provider = environment.get("AI_PROVIDER", "")
        if provider not in ("fake", "gemini"):  # no default: nobody should use the fake reader without knowing
            raise ValueError("AI_PROVIDER must be fake or gemini")
        needed = ["DOCUMENTS_BUCKET", "GCP_PROJECT", *(["AI_MODEL"] if provider == "gemini" else [])]
        if missing := [name for name in needed if not environment.get(name)]:
            raise ValueError(f"Not set: {', '.join(missing)}")
        emulator = environment.get("STORAGE_EMULATOR_HOST")
        if emulator and "K_SERVICE" in environment:  # Cloud Run always sets K_SERVICE
            raise ValueError("STORAGE_EMULATOR_HOST must never be set on Cloud Run")
        return cls(
            provider,
            environment["DOCUMENTS_BUCKET"],
            environment["GCP_PROJECT"],
            environment.get("AI_MODEL", ""),
            emulator or None,
        )
