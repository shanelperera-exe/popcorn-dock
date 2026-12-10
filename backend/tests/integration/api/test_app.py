"""Integration tests for API startup, authentication, and error responses."""

import httpx
import pytest
from fastapi import FastAPI

from popcorn_dock.api.app import create_app
from popcorn_dock.config.settings import Settings
from popcorn_dock.core.exceptions import ConflictError


async def test_liveness_is_public_minimal_and_has_security_headers(
    app: FastAPI,
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"
    assert (
        response.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"
    )
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Request-ID"].startswith("req_")


async def test_malformed_request_id_is_replaced(client: httpx.AsyncClient) -> None:
    response = await client.get(
        "/api/v1/health/live",
        headers={"X-Request-ID": "not-a-uuid"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"].startswith("req_")


async def test_development_openapi_is_available_without_api_auth(
    settings: Settings,
) -> None:
    development_settings = settings.model_copy(update={"app_env": "development"})
    app = create_app(development_settings)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/openapi.json")

    assert response.status_code == 200
    assert "/api/v1/health/live" in response.json()["paths"]


async def test_protected_api_route_rejects_missing_and_invalid_tokens(
    app: FastAPI,
    settings: Settings,
    client: httpx.AsyncClient,
) -> None:
    @app.get("/api/v1/protected")
    async def protected() -> dict[str, str]:
        return {"status": "ok"}

    for headers in ({}, {"Authorization": "Bearer invalid-token"}):
        response = await client.get("/api/v1/protected", headers=headers)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
        assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"
        assert response.json()["error"]["request_id"]

    response = await client.get(
        "/api/v1/protected",
        headers={"Authorization": f"Bearer {settings.api_auth_token.get_secret_value()}"},
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_application_error_uses_safe_error_envelope(
    app: FastAPI,
    settings: Settings,
    client: httpx.AsyncClient,
) -> None:
    @app.get("/api/v1/conflict")
    async def conflict() -> None:
        raise ConflictError()

    response = await client.get(
        "/api/v1/conflict",
        headers={"Authorization": f"Bearer {settings.api_auth_token.get_secret_value()}"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"
    assert response.json()["error"]["message"] == ConflictError.default_message
    assert response.json()["error"]["details"] == {}
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


async def test_request_validation_does_not_echo_invalid_input(
    app: FastAPI,
    settings: Settings,
    client: httpx.AsyncClient,
) -> None:
    @app.get("/api/v1/validate")
    async def validate(count: int) -> dict[str, int]:
        return {"count": count}

    response = await client.get(
        "/api/v1/validate?count=api_auth_token%3Dnever-echo-this",
        headers={"Authorization": f"Bearer {settings.api_auth_token.get_secret_value()}"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["details"]["fields"][0]["field"] == "query.count"
    assert "never-echo-this" not in response.text


async def test_unexpected_error_is_returned_as_generic_internal_error(
    app: FastAPI,
    settings: Settings,
    client: httpx.AsyncClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    @app.get("/api/v1/failure")
    async def failure() -> None:
        raise RuntimeError("api_auth_token=log-secret must not be emitted")

    response = await client.get(
        "/api/v1/failure",
        headers={"Authorization": f"Bearer {settings.api_auth_token.get_secret_value()}"},
    )

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert response.json()["error"]["message"] == "An unexpected error occurred."
    assert "internal detail must not reach the API client" not in response.text
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"
    captured = capsys.readouterr()
    assert "log-secret" not in captured.out + captured.err
