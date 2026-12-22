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
    limits: Limits = Limits()

    @classmethod
    def from_env(cls, environment: Mapping[str, str] = os.environ) -> Self:
        if not environment.get("DATABASE_URL"):
            raise ValueError("Not set: DATABASE_URL")
        days = _number(environment, "CLAIM_WINDOW_DAYS", int, Limits.window_days, at_least=1)
        confidence = _number(environment, "MIN_CONFIDENCE", float, Limits.min_confidence, at_most=1)
        cents = _number(environment, "AUTO_APPROVAL_LIMIT_CENTS", int, Limits.auto_approval_cents)
        return cls(environment["DATABASE_URL"], Limits(days, confidence, cents))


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
