"""Tests of claims-api."""

from claims_api.settings import Settings

# Settings for tests that reach neither database nor storage.
LOCAL = Settings(
    "postgresql+asyncpg://x/x",
    "demo",
    ("http://localhost:5173",),
    "documents",
    "http://127.0.0.1:1",
    "http://127.0.0.1:4443",
)
