"""Tests for constant-time bearer-token verification."""

import pytest
from pydantic import SecretStr

from popcorn_dock.core.exceptions import AuthenticationError
from popcorn_dock.infrastructure.security.auth import verify_bearer_token


def test_bearer_token_verification_is_case_insensitive_for_scheme() -> None:
    verify_bearer_token("bEaReR expected-token", SecretStr("expected-token"))


@pytest.mark.parametrize(
    "authorization",
    [None, "", "Basic expected-token", "Bearer", "Bearer one two"],
)
def test_missing_or_malformed_authorization_is_rejected(
    authorization: str | None,
) -> None:
    with pytest.raises(AuthenticationError):
        verify_bearer_token(authorization, SecretStr("expected-token"))
