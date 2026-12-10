"""FastAPI application factory and cross-cutting HTTP policy."""

from collections.abc import Mapping
from typing import cast
from uuid import UUID, uuid4

import structlog
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import RequestResponseEndpoint

from popcorn_dock.api.dependencies import require_api_auth
from popcorn_dock.api.v1.router import router as v1_router
from popcorn_dock.config.settings import Settings
from popcorn_dock.core.exceptions import (
    ApplicationError,
    AuthenticationError,
    InternalApplicationError,
)
from popcorn_dock.core.logging import configure_logging

logger = structlog.get_logger(__name__)

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
_API_CONTENT_SECURITY_POLICY = "default-src 'none'; frame-ancestors 'none'"
_HTTP_ERROR_MESSAGES = {
    400: ("BAD_REQUEST", "The request could not be completed."),
    401: ("AUTHENTICATION_FAILED", "Authentication credentials are invalid."),
    403: ("FORBIDDEN", "You are not permitted to perform this action."),
    404: ("NOT_FOUND", "The requested resource was not found."),
    405: ("METHOD_NOT_ALLOWED", "The requested method is not allowed."),
    429: ("RATE_LIMIT_EXCEEDED", "Too many requests."),
}


def _request_id(request: Request) -> str:
    value = getattr(request.state, "request_id", None)
    return value if isinstance(value, str) else "unknown"


def _error_response(
    request: Request,
    *,
    status_code: int,
    error_code: str,
    message: str,
    details: Mapping[str, object] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    settings: Settings = request.app.state.settings
    api_prefix = settings.app_api_prefix
    is_api_request = request.url.path == api_prefix or request.url.path.startswith(f"{api_prefix}/")
    content: dict[str, object] = {
        "error": {
            "code": error_code,
            "message": message,
            "details": dict(details) if details is not None else {},
            "request_id": _request_id(request),
        }
    }
    response_headers = {
        **_SECURITY_HEADERS,
        "X-Request-ID": _request_id(request),
    }
    if is_api_request:
        response_headers["Content-Security-Policy"] = _API_CONTENT_SECURITY_POLICY
        response_headers["Cache-Control"] = "no-store"
    if headers is not None:
        response_headers.update(headers)
    return JSONResponse(status_code=status_code, content=content, headers=response_headers)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the API with validated settings and secure defaults."""

    runtime_settings = settings if settings is not None else Settings()
    configure_logging(runtime_settings.app_log_level, runtime_settings.app_log_format)

    is_development = runtime_settings.app_env == "development"
    api_prefix = runtime_settings.app_api_prefix
    app = FastAPI(
        title=runtime_settings.app_name,
        debug=runtime_settings.app_debug,
        docs_url="/docs" if is_development else None,
        redoc_url=None,
        openapi_url=f"{api_prefix}/openapi.json" if is_development else None,
        dependencies=[Depends(require_api_auth)],
    )
    app.state.settings = runtime_settings
    app.include_router(v1_router, prefix=api_prefix)

    @app.middleware("http")
    async def request_and_security_headers(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        incoming_id = request.headers.get("X-Request-ID")
        try:
            request_id = str(UUID(incoming_id)) if incoming_id is not None else f"req_{uuid4().hex}"
        except ValueError:
            request_id = f"req_{uuid4().hex}"

        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.clear_contextvars()

        response.headers["X-Request-ID"] = request_id
        for header, value in _SECURITY_HEADERS.items():
            response.headers[header] = value
        if request.url.path == api_prefix or request.url.path.startswith(f"{api_prefix}/"):
            response.headers["Content-Security-Policy"] = _API_CONTENT_SECURITY_POLICY
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ApplicationError)
    async def handle_application_error(request: Request, exc: ApplicationError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, AuthenticationError) else None
        return _error_response(
            request,
            status_code=exc.status_code,
            error_code=exc.error_code,
            message=exc.public_message,
            details=exc.details,
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        fields: list[dict[str, str]] = []
        for error in exc.errors():
            location = cast(tuple[object, ...], error.get("loc", ()))
            fields.append(
                {
                    "field": ".".join(str(part) for part in location),
                    "message": str(error.get("msg", "Invalid input")),
                    "type": str(error.get("type", "value_error")),
                }
            )
        return _error_response(
            request,
            status_code=422,
            error_code="VALIDATION_ERROR",
            message="The request could not be validated.",
            details={"fields": fields},
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        error_code, message = _HTTP_ERROR_MESSAGES.get(
            exc.status_code,
            ("HTTP_ERROR", "The request could not be completed."),
        )
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return _error_response(
            request,
            status_code=exc.status_code,
            error_code=error_code,
            message=message,
            headers=headers,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "api.unhandled_exception",
            request_id=_request_id(request),
            exception_type=type(exc).__name__,
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        error = InternalApplicationError()
        return _error_response(
            request,
            status_code=error.status_code,
            error_code=error.error_code,
            message=error.public_message,
        )

    return app
