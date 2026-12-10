"""Tests for fail-closed settings validation."""

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError as PydanticValidationError

from popcorn_dock.api.app import create_app
from popcorn_dock.config.settings import Settings

DATABASE_URL = "postgresql+psycopg_async://user:password@127.0.0.1:5432/test_db"


def test_missing_required_secrets_fail_validation() -> None:
    with pytest.raises(PydanticValidationError) as error:
        Settings(_env_file=None, database_url=DATABASE_URL)

    missing_fields = {str(item["loc"][0]) for item in error.value.errors()}
    assert missing_fields == {"api_auth_token", "credentials_encryption_key"}


def test_app_startup_rejects_placeholder_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_AUTH_TOKEN", "replace-with-a-long-placeholder-token-value")
    monkeypatch.setenv("CREDENTIALS_ENCRYPTION_KEY", "replace-with-fernet-base64-key")
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    with pytest.raises(PydanticValidationError):
        create_app()


def test_placeholder_or_short_api_token_is_rejected() -> None:
    placeholder = "replace-with-a-long-placeholder-token-value"
    short_value = "too-short"
    whitespace_value = "a" * 32 + " "
    with pytest.raises(PydanticValidationError, match="generated token"):
        Settings(
            _env_file=None,
            api_auth_token=placeholder,
            credentials_encryption_key=Fernet.generate_key().decode("ascii"),
            database_url=DATABASE_URL,
        )

    with pytest.raises(PydanticValidationError, match="generated token"):
        Settings(
            _env_file=None,
            api_auth_token=whitespace_value,
            credentials_encryption_key=Fernet.generate_key().decode("ascii"),
            database_url=DATABASE_URL,
        )

    with pytest.raises(PydanticValidationError, match="generated token"):
        Settings(
            _env_file=None,
            api_auth_token=short_value,
            credentials_encryption_key=Fernet.generate_key().decode("ascii"),
            database_url=DATABASE_URL,
        )


def test_invalid_fernet_key_is_rejected_without_echoing_input() -> None:
    invalid_key = "this-is-not-a-fernet-key"
    with pytest.raises(PydanticValidationError) as error:
        Settings(
            _env_file=None,
            api_auth_token="a" * 64,
            credentials_encryption_key=invalid_key,
            database_url=DATABASE_URL,
        )

    assert invalid_key not in str(error.value)


def test_production_settings_require_json_logs_and_disable_debug() -> None:
    key = Fernet.generate_key().decode("ascii")
    with pytest.raises(PydanticValidationError, match="APP_DEBUG must be false"):
        Settings(
            _env_file=None,
            app_env="production",
            app_debug=True,
            app_log_format="json",
            api_auth_token="a" * 64,
            credentials_encryption_key=key,
            database_url=DATABASE_URL,
        )

    with pytest.raises(PydanticValidationError, match="APP_LOG_FORMAT must be json"):
        Settings(
            _env_file=None,
            app_env="production",
            api_auth_token="a" * 64,
            credentials_encryption_key=key,
            database_url=DATABASE_URL,
        )


def test_invalid_database_url_and_non_loopback_test_host_are_rejected() -> None:
    key = Fernet.generate_key().decode("ascii")
    non_loopback_host = ".".join(("0", "0", "0", "0"))
    with pytest.raises(PydanticValidationError, match="PostgreSQL connection URL"):
        Settings(
            _env_file=None,
            api_auth_token="a" * 64,
            credentials_encryption_key=key,
            database_url="https://database.example.test",
        )

    with pytest.raises(PydanticValidationError, match="APP_HOST must bind to loopback"):
        Settings(
            _env_file=None,
            app_host=non_loopback_host,
            api_auth_token="a" * 64,
            credentials_encryption_key=key,
            database_url=DATABASE_URL,
        )
