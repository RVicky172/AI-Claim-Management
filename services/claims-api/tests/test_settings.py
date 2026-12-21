"""claims-worker's settings: a wrong value stops it at start and names the setting."""

import pytest

from claims_api.settings import WorkerSettings

ENVIRONMENT = {"DATABASE_URL": "postgresql+asyncpg://claims@db/claims"}


def test_defaults() -> None:
    settings = WorkerSettings.from_env(ENVIRONMENT)
    assert settings == WorkerSettings(ENVIRONMENT["DATABASE_URL"], stuck_after_minutes=15, stuck_check_minutes=5)


def test_empty_means_the_default() -> None:
    settings = WorkerSettings.from_env({**ENVIRONMENT, "STUCK_AFTER_MINUTES": "", "STUCK_CHECK_MINUTES": ""})
    assert (settings.stuck_after_minutes, settings.stuck_check_minutes) == (15, 5)


def test_values_are_read() -> None:
    environment = {**ENVIRONMENT, "STUCK_AFTER_MINUTES": "1", "STUCK_CHECK_MINUTES": " 30 "}
    settings = WorkerSettings.from_env(environment)
    assert (settings.stuck_after_minutes, settings.stuck_check_minutes) == (1, 30)


def test_the_database_is_needed() -> None:
    with pytest.raises(ValueError, match="DATABASE_URL"):
        WorkerSettings.from_env({})


@pytest.mark.parametrize("name", ["STUCK_AFTER_MINUTES", "STUCK_CHECK_MINUTES"])
@pytest.mark.parametrize("value", ["0", "-1", "abc", "1.5", "²"])
def test_a_wrong_number_stops_the_start(name: str, value: str) -> None:
    with pytest.raises(ValueError, match=f"^{name} must be a whole number of 1 or more$"):
        WorkerSettings.from_env({**ENVIRONMENT, name: value})
