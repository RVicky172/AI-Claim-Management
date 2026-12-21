"""Environment variables, checked once at start. A missing or wrong one stops the program."""

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Self

from adjudicator.rules import Limits


@dataclass(frozen=True)
class Settings:
    """Without those of Kafka, which eventkit reads."""

    database_url: str
    pre_adjudication_url: str
    pre_adjudication_auth: str  # "google": send a Google-signed token; "none": local only
    limits: Limits = Limits()

    @classmethod
    def from_env(cls, environment: Mapping[str, str] = os.environ) -> Self:
        if missing := [name for name in ("DATABASE_URL", "AI_PRE_ADJUDICATION_URL") if not environment.get(name)]:
            raise ValueError(f"Not set: {', '.join(missing)}")
        url, auth = environment["AI_PRE_ADJUDICATION_URL"].rstrip("/"), environment.get("AI_PRE_ADJUDICATION_AUTH", "")
        if auth not in ("none", "google"):  # no default: a cloud deployment must not forget it
            raise ValueError("AI_PRE_ADJUDICATION_AUTH must be none or google")
        if not url.startswith(("http://", "https://")):
            raise ValueError("AI_PRE_ADJUDICATION_URL must start with http:// or https://")
        if auth == "google" and not url.startswith("https://"):
            raise ValueError("AI_PRE_ADJUDICATION_URL must start with https://, or the token could be read on the way")
        days = _number(environment, "CLAIM_WINDOW_DAYS", int, Limits.window_days, at_least=1)
        confidence = _number(environment, "MIN_CONFIDENCE", float, Limits.min_confidence, at_most=1)
        cents = _number(environment, "AUTO_APPROVAL_LIMIT_CENTS", int, Limits.auto_approval_cents)
        return cls(environment["DATABASE_URL"], url, auth, Limits(days, confidence, cents))


def _number[N: (int, float)](
    environment: Mapping[str, str],
    name: str,
    kind: Callable[[str], N],
    default: N,
    at_least: float = 0,
    at_most: float = 1_000_000_000,
) -> N:
    if name not in environment:
        return default
    try:
        value = kind(environment[name])
    except ValueError:
        raise ValueError(f"{name} is not a valid number") from None
    if not at_least <= value <= at_most:  # also refuses NaN
        raise ValueError(f"{name} must be from {at_least} to {at_most}")
    return value
