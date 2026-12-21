import pytest

from adjudicator.rules import Limits
from adjudicator.settings import Settings

LOCAL = {"DATABASE_URL": "postgresql+asyncpg://x", "AI_AGENT_URL": "http://ai-agent:8080/", "AI_AGENT_AUTH": "none"}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"DATABASE_URL": ""}, "DATABASE_URL"),
        ({"AI_AGENT_URL": ""}, "AI_AGENT_URL"),
        ({"AI_AGENT_URL": "ai-agent:8080"}, "AI_AGENT_URL"),
        ({"AI_AGENT_AUTH": ""}, "AI_AGENT_AUTH"),
        ({"AI_AGENT_AUTH": "Google"}, "AI_AGENT_AUTH"),
        ({"AI_AGENT_AUTH": "google"}, "https"),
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


def test_defaults() -> None:
    settings = Settings.from_env(LOCAL)
    assert settings == Settings("postgresql+asyncpg://x", "http://ai-agent:8080", "none", Limits(180, 0.80, 100_000))


def test_changed_limits() -> None:
    change = {"CLAIM_WINDOW_DAYS": "90", "MIN_CONFIDENCE": "0.9", "AUTO_APPROVAL_LIMIT_CENTS": "0"}
    assert Settings.from_env({**LOCAL, **change}).limits == Limits(90, 0.9, 0)
