"""Application exceptions with safe, stable API representations."""

from collections.abc import Mapping
from typing import ClassVar


class ApplicationError(Exception):
    """Base for expected application failures safe to describe to API clients."""

    status_code: ClassVar[int] = 500
    error_code: ClassVar[str] = "INTERNAL_SERVER_ERROR"
    default_message: ClassVar[str] = "An unexpected error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: Mapping[str, object] | None = None,
    ) -> None:
        self.public_message = message if message is not None else self.default_message
        self.details = dict(details) if details is not None else {}
        super().__init__(self.public_message)


class ValidationError(ApplicationError):
    status_code = 422
    error_code = "VALIDATION_ERROR"
    default_message = "The request could not be validated."


class AuthenticationError(ApplicationError):
    status_code = 401
    error_code = "AUTHENTICATION_FAILED"
    default_message = "Authentication credentials are invalid."


class AuthorizationError(ApplicationError):
    status_code = 403
    error_code = "FORBIDDEN"
    default_message = "You are not permitted to perform this action."


class NotFoundError(ApplicationError):
    status_code = 404
    error_code = "NOT_FOUND"
    default_message = "The requested resource was not found."


class ConflictError(ApplicationError):
    status_code = 409
    error_code = "CONFLICT"
    default_message = "The request conflicts with the current resource state."


class RateLimitExceededError(ApplicationError):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"
    default_message = "Too many requests."


class ExternalIntegrationError(ApplicationError):
    status_code = 502
    error_code = "EXTERNAL_INTEGRATION_ERROR"
    default_message = "An external service could not complete the request."


class ExternalTimeoutError(ExternalIntegrationError):
    status_code = 504
    error_code = "EXTERNAL_TIMEOUT"
    default_message = "An external service timed out."


class ProviderAuthError(ExternalIntegrationError):
    status_code = 422
    error_code = "PROVIDER_AUTHENTICATION_FAILED"
    default_message = "The provider rejected the configured credentials."


class DomainRuleViolationError(ApplicationError):
    status_code = 400
    error_code = "DOMAIN_RULE_VIOLATION"
    default_message = "The request violates a business rule."


class InternalApplicationError(ApplicationError):
    status_code = 500
    error_code = "INTERNAL_SERVER_ERROR"
    default_message = "An unexpected error occurred."


class ExternalURLValidationError(ValidationError):
    error_code = "INVALID_EXTERNAL_URL"
    default_message = "The external URL is not permitted."


class CredentialDecryptionError(InternalApplicationError):
    error_code = "CREDENTIAL_DECRYPTION_FAILED"
    default_message = "The stored credential could not be decrypted."
