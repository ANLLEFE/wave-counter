from pathlib import Path
from unittest import TestCase

import pytest

from wavecounter.config import LogLevel, Settings


def test_defaults_and_overrides() -> None:
    checks = TestCase()
    checks.assertEqual(Settings.from_env({}), Settings())
    checks.assertEqual(
        Settings.from_env(
            {"WAVECOUNTER_LOG_LEVEL": " warning ", "WAVECOUNTER_EXPOSE_OPENAPI": "TRUE"}
        ),
        Settings(log_level=LogLevel.WARNING, expose_openapi=True),
    )


@pytest.mark.parametrize("name", ["WAVECOUNTER_LOG_LEVEL", "WAVECOUNTER_EXPOSE_OPENAPI"])
def test_invalid_configuration_does_not_echo_values(name: str) -> None:
    invalid_value = "private-value"
    with pytest.raises(ValueError, match=name) as error:
        Settings.from_env({name: invalid_value})
    TestCase().assertNotIn(invalid_value, str(error.value))


def test_database_configuration_overrides() -> None:
    settings = Settings.from_env(
        {
            "WAVECOUNTER_DATABASE_PATH": "secrets/local.sqlite3",
            "WAVECOUNTER_DATABASE_BUSY_TIMEOUT_MS": "250",
        }
    )
    TestCase().assertEqual(settings.database_path, Path("secrets/local.sqlite3"))
    TestCase().assertEqual(settings.database_busy_timeout_ms, 250)


@pytest.mark.parametrize("value", ["0", "5001", "bad-input"])
def test_database_busy_timeout_is_bounded(value: str) -> None:
    with pytest.raises(ValueError, match="WAVECOUNTER_DATABASE_BUSY_TIMEOUT_MS"):
        Settings.from_env({"WAVECOUNTER_DATABASE_BUSY_TIMEOUT_MS": value})


@pytest.mark.parametrize("value", ["", ":memory:", "file:sample?mode=memory"])
def test_database_requires_a_persistent_file(value: str) -> None:
    with pytest.raises(ValueError, match="WAVECOUNTER_DATABASE_PATH"):
        Settings.from_env({"WAVECOUNTER_DATABASE_PATH": value})
