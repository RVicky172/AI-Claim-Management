import pytest

from adjudicator.rules import Limits
from adjudicator.settings import Settings

LOCAL = {
    "DATABASE_URL": "postgresql+asyncpg://x",
    "AI_PRE_ADJUDICATION_URL": "http://ai-pre-adjudication:8080/",
    "AI_PRE_ADJUDICATION_AUTH": "none",
}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"DATABASE_URL": ""}, "DATABASE_URL"),
        ({"AI_PRE_ADJUDICATION_URL": ""}, "AI_PRE_ADJUDICATION_URL"),
        ({"AI_PRE_ADJUDICATION_URL": "ai-pre-adjudication:8080"}, "AI_PRE_ADJUDICATION_URL"),
        ({"AI_PRE_ADJUDICATION_AUTH": ""}, "AI_PRE_ADJUDICATION_AUTH"),
        ({"AI_PRE_ADJUDICATION_AUTH": "Google"}, "AI_PRE_ADJUDICATION_AUTH"),
        ({"AI_PRE_ADJUDICATION_AUTH": "google"}, "https"),
        ({"CLAIM_WINDOW_DAYS": "0"}, "CLAIM_WINDOW_DAYS"),
        ({"CLAIM_WINDOW_DAYS": "half a year"}, "CLAIM_WINDOW_DAYS"),
        ({"MIN_CONFIDENCE": "80"}, "MIN_CONFIDENCE"),
        ({"MIN_CONFIDENCE": "-0.1"}, "MIN_CONFIDENCE"),
        ({"MIN_CONFIDENCE": "nan"}, "MIN_CONFIDENCE"),
        ({"MIN_CONFIDENCE": ""}, "MIN_CONFIDENCE"),
        ({"AUTO_APPROVAL_LIMIT_CENTS": "-1"}, "AUTO_APPROVAL_LIMIT_CENTS"),
        ({"AUTO_APPROVAL_LIMIT_CENTS": "1000.00"}, "AUTO_APPROVAL_LIMIT_CENTS"),
    ],
)
def test_it_does_not_start_with_wrong_settings(change: dict[str, str], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Settings.from_env({**LOCAL, **change})


def test_the_old_names_are_not_read() -> None:
    """The service was renamed in feature 005; a stale setting must stop the adjudicator, not be used quietly."""
    former = "AI_" + "AGENT_"  # spelled in parts, so the repository's old-name check stays strict
    old = {"DATABASE_URL": "postgresql+asyncpg://x", former + "URL": "http://x:8080", former + "AUTH": "none"}
    with pytest.raises(ValueError, match="AI_PRE_ADJUDICATION_URL"):
        Settings.from_env(old)


def test_defaults() -> None:
    settings = Settings.from_env(LOCAL)
    assert settings == Settings(
        "postgresql+asyncpg://x", "http://ai-pre-adjudication:8080", "none", Limits(180, 0.80, 100_000)
    )


def test_changed_limits() -> None:
    change = {"CLAIM_WINDOW_DAYS": "90", "MIN_CONFIDENCE": "0.9", "AUTO_APPROVAL_LIMIT_CENTS": "0"}
    assert Settings.from_env({**LOCAL, **change}).limits == Limits(90, 0.9, 0)
