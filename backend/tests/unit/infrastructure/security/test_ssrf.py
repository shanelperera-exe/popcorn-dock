"""Tests for the external URL SSRF guard."""

import socket
from collections.abc import Sequence

import pytest

from popcorn_dock.core.exceptions import ExternalURLValidationError
from popcorn_dock.infrastructure.security.ssrf import validate_external_url


def resolve_public(_: str) -> Sequence[str]:
    return ("93.184.216.34",)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "[::1]",
        "[fe80::1]",
        "224.0.0.1",
        "[::ffff:127.0.0.1]",
    ],
)
def test_private_loopback_link_local_and_multicast_addresses_are_rejected(address: str) -> None:
    with pytest.raises(ExternalURLValidationError):
        validate_external_url(f"https://{address}/resource")


def test_public_dns_target_is_accepted() -> None:
    url = "https://metadata.example.test/v1"
    assert validate_external_url(url, resolver=resolve_public) == url


def test_default_resolver_accepts_public_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_getaddrinfo(
        hostname: str,
        port: None,
        *,
        type: int,
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        assert hostname == "resolved.example.test"
        assert port is None
        assert type == socket.SOCK_STREAM
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)

    assert validate_external_url("https://resolved.example.test") == "https://resolved.example.test"


def test_default_resolver_fails_closed_on_dns_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def failed_getaddrinfo(
        hostname: str,
        port: None,
        *,
        type: int,
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        raise socket.gaierror("name resolution failed")

    monkeypatch.setattr(socket, "getaddrinfo", failed_getaddrinfo)

    with pytest.raises(ExternalURLValidationError):
        validate_external_url("https://unresolved.example.test")


def test_all_dns_answers_must_be_public() -> None:
    def mixed_resolution(_: str) -> Sequence[str]:
        return ("93.184.216.34", "10.0.0.4")

    with pytest.raises(ExternalURLValidationError):
        validate_external_url("https://mixed.example.test", resolver=mixed_resolution)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.test",
        "file:///etc/passwd",
        "https://user:password@example.test",
        "https://example.test:99999",
        "https://",
        "https://.",
        " https://example.test",
    ],
)
def test_unsafe_syntax_and_schemes_are_rejected(url: str) -> None:
    with pytest.raises(ExternalURLValidationError):
        validate_external_url(url, resolver=resolve_public)


def test_http_requires_explicit_opt_in_but_still_checks_address() -> None:
    url = "http://example.test/resource"
    assert validate_external_url(url, allow_http=True, resolver=resolve_public) == url

    with pytest.raises(ExternalURLValidationError):
        validate_external_url(url, allow_http=True, resolver=lambda _: ("127.0.0.1",))


def test_non_ip_dns_answers_and_scoped_addresses_are_rejected() -> None:
    with pytest.raises(ExternalURLValidationError):
        validate_external_url("https://invalid.example.test", resolver=lambda _: ("not-an-ip",))

    with pytest.raises(ExternalURLValidationError):
        validate_external_url(
            "https://[2001:4860:4860::8888%25eth0]",
            resolver=resolve_public,
        )


def test_dns_failure_and_empty_resolution_fail_closed() -> None:
    with pytest.raises(ExternalURLValidationError):
        validate_external_url("https://unresolved.example.test", resolver=lambda _: ())

    def broken_resolver(_: str) -> Sequence[str]:
        raise ExternalURLValidationError()

    with pytest.raises(ExternalURLValidationError):
        validate_external_url("https://unresolved.example.test", resolver=broken_resolver)
