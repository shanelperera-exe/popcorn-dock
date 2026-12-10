"""Structured logging setup with recursive sensitive-data redaction."""

import logging
import re
import sys
from collections.abc import Mapping
from urllib.parse import unquote

import structlog
from structlog.types import EventDict, Processor

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_PARTS = (
    "password",
    "token",
    "secret",
    "authorization",
    "cookie",
    "credential",
    "api_key",
    "apikey",
    "access_key",
    "private_key",
    "database_url",
    "dsn",
)
_QUERY_PARAMETER = re.compile(r"(?P<prefix>[?&])(?P<key>[^=&#\s]+)=(?P<value>[^&#\s]*)")
_URL_USER_INFO = re.compile(r"(?i)([a-z][a-z0-9+._-]*://)[^\s/@]+@")
_INLINE_BEARER = re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,;]+")
_SECRET_ASSIGNMENT = re.compile(
    r"""(?i)((?:password|token|secret|api[_-]?key|authorization|credential)\s*[:=]\s*)"""
    r"""(?:"[^"]*"|'[^']*'|[^\s,;&]+)"""
)

_LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


def _is_sensitive_key(key: str) -> bool:
    normalized_key = key.casefold().replace("-", "_")
    return any(part in normalized_key for part in _SENSITIVE_KEY_PARTS)


def _redact_text(value: str) -> str:
    def redact_query_parameter(match: re.Match[str]) -> str:
        key = unquote(match.group("key")).casefold().replace("-", "_")
        if _is_sensitive_key(key):
            return f"{match.group('prefix')}{match.group('key')}={REDACTED}"
        return match.group(0)

    redacted = _QUERY_PARAMETER.sub(redact_query_parameter, value)
    redacted = _URL_USER_INFO.sub(r"\1[REDACTED]@", redacted)
    redacted = _INLINE_BEARER.sub(rf"\1{REDACTED}", redacted)
    return _SECRET_ASSIGNMENT.sub(rf"\1{REDACTED}", redacted)


def _redact_value(value: object, key: str | None = None) -> object:
    if key is not None and _is_sensitive_key(key):
        return REDACTED
    if isinstance(value, Mapping):
        return {
            str(nested_key): _redact_value(nested_value, str(nested_key))
            for nested_key, nested_value in value.items()
        }
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact_value(item) for item in value)
    if isinstance(value, str):
        return _redact_text(value)
    return value


def redact_sensitive_data(
    logger: object,
    method_name: str,
    event_dict: EventDict,
) -> EventDict:
    """Redact secret-bearing fields and sensitive URL query parameters."""

    for key, value in tuple(event_dict.items()):
        event_dict[key] = _redact_value(value, key)
    return event_dict


def configure_logging(log_level: str, log_format: str) -> None:
    """Configure structlog once the validated runtime settings are available."""

    renderer: Processor
    if log_format == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            redact_sensitive_data,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(_LOG_LEVELS[log_level]),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )
