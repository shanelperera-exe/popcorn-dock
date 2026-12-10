"""Shared deterministic fixtures for backend tests."""

from collections.abc import AsyncIterator

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI

from popcorn_dock.api.app import create_app
from popcorn_dock.config.settings import Settings

_SETTINGS_ENVIRONMENT_VARIABLES = (
    "APP_NAME",
    "APP_ENV",
    "APP_DEBUG",
    "APP_HOST",
    "APP_PORT",
    "APP_API_PREFIX",
    "APP_LOG_LEVEL",
    "APP_LOG_FORMAT",
    "API_AUTH_TOKEN",
    "CREDENTIALS_ENCRYPTION_KEY",
    "CREDENTIALS_ENCRYPTION_KEY_VERSION",
    "DATABASE_URL",
)


@pytest.fixture(autouse=True)
def isolate_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _SETTINGS_ENVIRONMENT_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="testing",
        app_host="127.0.0.1",
        api_auth_token="a" * 64,
        credentials_encryption_key=Fernet.generate_key().decode("ascii"),
        database_url="postgresql+psycopg_async://user:password@127.0.0.1:5432/test_db",
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client
