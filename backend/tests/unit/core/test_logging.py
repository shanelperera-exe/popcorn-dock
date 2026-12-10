"""Tests for structured-log secret redaction."""

import json
from typing import cast

import pytest
import structlog
from structlog.types import EventDict

from popcorn_dock.core.logging import configure_logging, redact_sensitive_data


def test_sensitive_fields_nested_headers_and_url_parameters_are_redacted() -> None:
    event = cast(
        EventDict,
        {
            "api_auth_token": "top-secret-token",
            "headers": {"Authorization": "Bearer header-secret"},
            "details": (
                [{"smtp_password": "mail-secret", "safe": "visible"}],
                {"api_key": "tuple-secret"},
            ),
            "url": "https://user:pass@example.test/?api_key=url-secret&page=2",
            "message": (
                "request failed with credential=inline-secret; "
                "database=postgresql+psycopg_async://user:dsn-secret@db.test/db; "
                'password="space separated secret"'
            ),
        },
    )

    redacted = redact_sensitive_data(object(), "info", event)
    serialized = json.dumps(redacted)

    for secret in (
        "top-secret-token",
        "header-secret",
        "mail-secret",
        "tuple-secret",
        "user:pass",
        "url-secret",
        "inline-secret",
        "dsn-secret",
        "space separated secret",
    ):
        assert secret not in serialized
    assert "visible" in serialized
    assert "page=2" in serialized


def test_json_renderer_emits_structured_output_without_secret_values(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging("INFO", "json")
    log_value = "json-secret"
    structlog.get_logger("test").info("credential check", api_auth_token=log_value)

    output = capsys.readouterr().out
    assert "json-secret" not in output
    assert "[REDACTED]" in output
