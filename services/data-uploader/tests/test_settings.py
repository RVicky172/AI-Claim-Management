import pytest

from data_uploader.settings import Settings

LOCAL = {
    "DATABASE_URL": "postgresql+asyncpg://x",
    "AI_PRE_ADJUDICATION_URL": "http://ai-pre-adjudication:8080/",
    "AI_PRE_ADJUDICATION_AUTH": "none",
    "GCP_PROJECT": "demo-claims",
    "SOURCE_BUCKET": "claims-documents",
    "DOCUMENTS_BUCKET": "data-uploader-documents",
    "BIGQUERY_DATASET": "pre_adjudication",
    "STORAGE_EMULATOR_HOST": "http://storage-emulator:4443",
    "BIGQUERY_EMULATOR_URL": "http://bigquery-emulator:9050",
}
CLOUD = {
    **{name: value for name, value in LOCAL.items() if "EMULATOR" not in name},
    "AI_PRE_ADJUDICATION_URL": "https://ai-pre-adjudication.example.com",
    "AI_PRE_ADJUDICATION_AUTH": "google",
}


@pytest.mark.parametrize("name", LOCAL)
def test_every_local_setting_is_needed(name: str) -> None:
    with pytest.raises(ValueError, match=name):
        Settings.from_env({**LOCAL, name: ""})


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"AI_PRE_ADJUDICATION_URL": "http://x"}, "https"),
        ({"AI_PRE_ADJUDICATION_AUTH": "Google"}, "AI_PRE_ADJUDICATION_AUTH"),
        ({"STORAGE_EMULATOR_HOST": "http://x"}, "STORAGE_EMULATOR_HOST"),
        ({"BIGQUERY_EMULATOR_URL": "http://x"}, "BIGQUERY_EMULATOR_URL"),
        ({"DOCUMENTS_BUCKET": "claims-documents"}, "different buckets"),
    ],
)
def test_it_does_not_start_with_wrong_cloud_settings(change: dict[str, str], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Settings.from_env({**CLOUD, **change})


def test_good_settings() -> None:
    local, cloud = Settings.from_env(LOCAL), Settings.from_env(CLOUD)
    assert (local.google, local.bigquery_url) == (False, "http://bigquery-emulator:9050")
    assert (cloud.google, cloud.bigquery_url) == (True, "https://bigquery.googleapis.com")
    assert cloud.storage_emulator is None


def test_nothing_of_the_claims_system_is_needed() -> None:
    """AC-2: all details come from the event."""
    assert not [f for f in Settings.__dataclass_fields__ if "claims" in f]
