import pytest

from ai_pre_adjudication.settings import Settings

FAKE = {"AI_PROVIDER": "fake", "DOCUMENTS_BUCKET": "b", "GCP_PROJECT": "p"}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"AI_PROVIDER": ""}, "AI_PROVIDER"),
        ({"AI_PROVIDER": "Gemini"}, "AI_PROVIDER"),
        ({"AI_PROVIDER": "gemini"}, "AI_MODEL"),
        ({"DOCUMENTS_BUCKET": ""}, "DOCUMENTS_BUCKET"),
        ({"STORAGE_EMULATOR_HOST": "http://x", "K_SERVICE": "ai-pre-adjudication"}, "Cloud Run"),
    ],
)
def test_it_does_not_start_with_wrong_settings(change: dict[str, str], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Settings.from_env({**FAKE, **change})


def test_right_settings() -> None:
    assert Settings.from_env(FAKE) == Settings("fake", "b", "p")
    assert Settings.from_env({**FAKE, "AI_PROVIDER": "gemini", "AI_MODEL": "m"}).model == "m"
