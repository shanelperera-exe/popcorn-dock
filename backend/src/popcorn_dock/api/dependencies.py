"""FastAPI dependencies for request authentication."""

from typing import Annotated

from fastapi import Header, Request

from popcorn_dock.config.settings import Settings
from popcorn_dock.infrastructure.security.auth import verify_bearer_token


async def require_api_auth(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Require the configured bearer token on every versioned API route."""

    settings: Settings = request.app.state.settings
    api_prefix = settings.app_api_prefix
    request_path = request.url.path
    if not (request_path == api_prefix or request_path.startswith(f"{api_prefix}/")):
        return

    if request.method == "GET" and request_path == f"{api_prefix}/health/live":
        return

    if (
        settings.app_env == "development"
        and request.method == "GET"
        and request_path == f"{api_prefix}/openapi.json"
    ):
        return

    verify_bearer_token(authorization, settings.api_auth_token)
