"""Validation for externally supplied URLs to reduce SSRF risk."""

import ipaddress
import socket
from collections.abc import Callable, Sequence
from typing import cast
from urllib.parse import urlsplit

from popcorn_dock.core.exceptions import ExternalURLValidationError

Resolver = Callable[[str], Sequence[str]]


def _resolve_addresses(hostname: str) -> Sequence[str]:
    try:
        results = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ExternalURLValidationError() from exc
    return tuple(dict.fromkeys(cast(str, result[4][0]) for result in results))


def _is_public_address(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value.split("%", maxsplit=1)[0])
    except ValueError:
        return False

    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped

    return (
        address.is_global
        and not address.is_private
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_multicast
        and not address.is_reserved
        and not address.is_unspecified
    )


def validate_external_url(
    value: str,
    *,
    allow_http: bool = False,
    resolver: Resolver = _resolve_addresses,
) -> str:
    """Return a URL only when its scheme, authority, and resolved IPs are safe."""

    # TODO(security): Validate redirect hops and bind outbound connections to checked addresses.
    if not value or any(ord(character) <= 32 or ord(character) == 127 for character in value):
        raise ExternalURLValidationError()

    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ExternalURLValidationError() from exc

    allowed_schemes = {"https"}
    if allow_http:
        allowed_schemes.add("http")

    if (
        parsed.scheme.casefold() not in allowed_schemes
        or hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or "%" in hostname
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise ExternalURLValidationError()

    hostname = hostname.rstrip(".")
    if not hostname:
        raise ExternalURLValidationError()

    addresses: Sequence[str]
    try:
        ipaddress.ip_address(hostname.split("%", maxsplit=1)[0])
        addresses = (hostname,)
    except ValueError:
        addresses = resolver(hostname)

    if not addresses or any(not _is_public_address(address) for address in addresses):
        raise ExternalURLValidationError()

    return value
