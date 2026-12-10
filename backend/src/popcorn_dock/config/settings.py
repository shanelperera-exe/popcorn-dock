"""Typed application settings loaded from the process environment."""

from typing import Literal, Self
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnvironment = Literal["development", "testing", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LogFormat = Literal["console", "json"]


class Settings(BaseSettings):
    """Validated runtime settings; secrets have no application defaults."""

    model_config = SettingsConfigDict(
        case_sensitive=False,
        env_file=None,
        extra="ignore",
        hide_input_in_errors=True,
        validate_default=True,
    )

    app_name: str = "popcorn-dock"
    app_env: AppEnvironment = "development"
    app_debug: bool = False
    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8000, ge=1, le=65535)
    app_api_prefix: str = "/api/v1"
    app_log_level: LogLevel = "INFO"
    app_log_format: LogFormat = "console"

    api_auth_token: SecretStr
    credentials_encryption_key: SecretStr
    credentials_encryption_key_version: int = Field(default=1, ge=1)
    database_url: SecretStr

    @field_validator("api_auth_token")
    @classmethod
    def validate_api_auth_token(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value()
        if (
            token.startswith("replace-with-")
            or len(token) < 32
            or not token.isascii()
            or any(character.isspace() for character in token)
        ):
            raise ValueError("API_AUTH_TOKEN must be a generated token of at least 32 characters")
        return value

    @field_validator("credentials_encryption_key")
    @classmethod
    def validate_credentials_encryption_key(cls, value: SecretStr) -> SecretStr:
        key = value.get_secret_value()
        if key.startswith("replace-with-"):
            raise ValueError("CREDENTIALS_ENCRYPTION_KEY must be a generated Fernet key")

        try:
            Fernet(key.encode("ascii"))
        except (UnicodeEncodeError, ValueError) as exc:
            raise ValueError("CREDENTIALS_ENCRYPTION_KEY must be a valid Fernet key") from exc

        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        connection_url = value.get_secret_value()
        scheme, separator, authority_and_path = connection_url.partition("://")
        if not separator:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL")

        try:
            parsed = urlsplit(f"https://{authority_and_path}")
            port = parsed.port
        except ValueError as exc:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL") from exc

        if (
            scheme not in {"postgresql", "postgresql+psycopg", "postgresql+psycopg_async"}
            or parsed.hostname is None
            or parsed.path in {"", "/"}
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL")
        return value

    @field_validator("app_api_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        if not value.startswith("/") or value.endswith("/") or "//" in value:
            raise ValueError("APP_API_PREFIX must be an absolute path without a trailing slash")
        return value

    @model_validator(mode="after")
    def validate_environment_settings(self) -> Self:
        if self.app_env in {"development", "testing"} and self.app_host not in {
            "127.0.0.1",
            "::1",
            "localhost",
        }:
            raise ValueError("APP_HOST must bind to loopback in development and testing")
        if self.app_env in {"staging", "production"}:
            if self.app_debug:
                raise ValueError("APP_DEBUG must be false outside development and testing")
            if self.app_log_format != "json":
                raise ValueError("APP_LOG_FORMAT must be json in staging and production")
        return self
