"""Environment variables, checked once at start. A missing or wrong one stops the program."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self

NEEDED = (
    "DATABASE_URL",
    "AI_PRE_ADJUDICATION_URL",
    "GCP_PROJECT",
    "SOURCE_BUCKET",
    "DOCUMENTS_BUCKET",
    "BIGQUERY_DATASET",
)


@dataclass(frozen=True)
class Settings:
    """Without those of Kafka, which eventkit reads."""

    database_url: str
    pre_adjudication_url: str
    google: bool  # sign in to the agent and BigQuery with our Google identity; False: local only
    project: str
    source_bucket: str
    documents_bucket: str
    dataset: str
    storage_emulator: str | None = None
    bigquery_url: str = "https://bigquery.googleapis.com"

    @classmethod
    def from_env(cls, environment: Mapping[str, str] = os.environ) -> Self:
        if missing := [name for name in NEEDED if not environment.get(name)]:
            raise ValueError(f"Not set: {', '.join(missing)}")
        url, auth = environment["AI_PRE_ADJUDICATION_URL"].rstrip("/"), environment.get("AI_PRE_ADJUDICATION_AUTH", "")
        if auth not in ("none", "google"):  # no default: a cloud deployment must not forget it
            raise ValueError("AI_PRE_ADJUDICATION_AUTH must be none or google")
        if not url.startswith(("http://", "https://")):
            raise ValueError("AI_PRE_ADJUDICATION_URL must start with http:// or https://")
        if auth == "google" and not url.startswith("https://"):
            raise ValueError("AI_PRE_ADJUDICATION_URL must start with https://, or the token could be read on the way")
        if environment["SOURCE_BUCKET"] == environment["DOCUMENTS_BUCKET"]:
            raise ValueError("SOURCE_BUCKET and DOCUMENTS_BUCKET must be different buckets")
        emulators = {name: environment.get(name) for name in ("STORAGE_EMULATOR_HOST", "BIGQUERY_EMULATOR_URL")}
        for name, value in emulators.items():
            if auth == "google" and value:
                raise ValueError(f"{name} must never be set on Google Cloud")
            if auth == "none" and not value:
                raise ValueError(f"Not set: {name}")
        return cls(
            environment["DATABASE_URL"],
            url,
            auth == "google",
            environment["GCP_PROJECT"],
            environment["SOURCE_BUCKET"],
            environment["DOCUMENTS_BUCKET"],
            environment["BIGQUERY_DATASET"],
            emulators["STORAGE_EMULATOR_HOST"],
            (emulators["BIGQUERY_EMULATOR_URL"] or cls.bigquery_url).rstrip("/"),
        )
