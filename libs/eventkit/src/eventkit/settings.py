"""Settings. Moving from local Kafka to Google's Managed Kafka changes only environment variables."""

import base64
import json
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC
from typing import Any, Self


@dataclass(frozen=True)
class Settings:
    bootstrap: str
    auth: str = "none"  # or "google"

    # Receiving. All times in seconds.
    quick_delays: tuple[float, ...] = (0.5, 2.0)  # between the first attempts
    retry_delays: tuple[float, ...] = (60, 300, 1800)  # for events set aside
    retry_poll: float = 5.0
    retry_lease: float = 600.0  # longer than the slowest handler; after a crash the event is free again
    pause_first: float = 1.0  # waiting for a dependency: 1, 2, 4 ... 30
    pause_longest: float = 30.0
    stop_grace: float = 5.0  # time for the current handler to finish; Cloud Run allows 10 in total
    session_timeout: float = 15.0  # after a crash, Kafka gives the events to another instance after this time

    # Sending
    outbox_poll: float = 0.5
    send_timeout: float = 5.0

    extra: Mapping[str, Any] = field(default_factory=dict)  # more settings for librdkafka

    def __post_init__(self) -> None:
        if not self.bootstrap:
            raise ValueError("KAFKA_BOOTSTRAP is not set")
        if self.auth not in ("none", "google"):
            raise ValueError(f"KAFKA_AUTH must be 'none' or 'google', not {self.auth!r}")

    @classmethod
    def from_env(cls, environment: Mapping[str, str] = os.environ) -> Self:
        return cls(bootstrap=environment.get("KAFKA_BOOTSTRAP", ""), auth=environment.get("KAFKA_AUTH", "none"))

    def connection(self) -> dict[str, Any]:
        """What producers and consumers have in common."""
        config: dict[str, Any] = {"bootstrap.servers": self.bootstrap, "reconnect.backoff.max.ms": 2000, **self.extra}
        if self.auth == "google":
            config |= {
                "security.protocol": "SASL_SSL",
                "sasl.mechanisms": "OAUTHBEARER",
                "oauth_cb": google_token_provider(),
            }
        return config


def google_token_provider() -> Callable[[str], tuple[str, float]]:
    """Return the function the Kafka client calls whenever it needs a new token. It runs outside the event loop."""
    import google.auth
    import google.auth.transport.requests

    credentials: Any
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])

    def provide(_: str) -> tuple[str, float]:
        credentials.refresh(google.auth.transport.requests.Request())
        expires = credentials.expiry.replace(tzinfo=UTC).timestamp()  # google-auth gives UTC without saying so
        principal = os.environ.get("GOOGLE_MANAGED_KAFKA_AUTH_PRINCIPAL")
        principal = principal or getattr(credentials, "service_account_email", None)
        if not principal:
            raise ValueError("Set GOOGLE_MANAGED_KAFKA_AUTH_PRINCIPAL to the email address of the signed-in identity")
        return google_kafka_token(credentials.token, principal, expires, time.time()), expires

    return provide


def google_kafka_token(access_token: str, principal: str, expires: float, now: float) -> str:
    """Wrap a Google access token the way Managed Kafka expects it.

    Source: github.com/googleapis/managedkafka, kafka-auth-local-server
    """
    header = json.dumps({"typ": "JWT", "alg": "GOOG_OAUTH2_TOKEN"})
    body = json.dumps({"exp": expires, "iss": "Google", "iat": now, "sub": principal})
    return ".".join(
        base64.urlsafe_b64encode(part.encode()).decode().rstrip("=") for part in (header, body, access_token)
    )
