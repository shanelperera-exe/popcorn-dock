"""Bearer-token verification for the personal-use API."""

import hmac

from pydantic import SecretStr

from popcorn_dock.core.exceptions import AuthenticationError


def verify_bearer_token(authorization: str | None, expected_token: SecretStr) -> None:
    """Reject missing, malformed, or invalid bearer credentials without leaking them."""

    if authorization is None:
        raise AuthenticationError()

    parts = authorization.split()
    if len(parts) != 2 or parts[0].casefold() != "bearer":
        raise AuthenticationError()

    provided = parts[1].encode("utf-8")
    expected = expected_token.get_secret_value().encode("utf-8")
    if not hmac.compare_digest(provided, expected):
        raise AuthenticationError()
