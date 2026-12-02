"""Validate private deployment service endpoints without inventing fixed IP addresses."""

from __future__ import annotations

import ipaddress
import re


_DNS_LABEL = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")


def validate_service_endpoint(endpoint: str) -> tuple[str, int]:
    """Accept a Docker DNS name or a loopback host with an explicit TCP port.

    Reject URL schemes, userinfo, path components, wildcards, and public IPs.
    Industrial device endpoints use separate contracts and are not validated here.
    """
    if not isinstance(endpoint, str) or not endpoint:
        raise ValueError("service endpoint is required")
    host, separator, port_text = endpoint.rpartition(":")
    if (
        not separator
        or not port_text.isascii()
        or not port_text.isdecimal()
        or not 1 <= int(port_text) <= 65535
    ):
        raise ValueError("service endpoint must contain a valid TCP port")
    if host.startswith("[") and host.endswith("]"):
        if host != "[::1]":
            raise ValueError("only IPv6 loopback is accepted as an IP literal")
        return host, int(port_text)
    if not host or any(character in host for character in "/@[]%?\\"):
        raise ValueError("invalid service host")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if len(host) > 253 or not all(
            _DNS_LABEL.fullmatch(label) is not None for label in host.split(".")
        ):
            raise ValueError("invalid internal service DNS hostname") from None
    else:
        if not address.is_loopback:
            raise ValueError("service IP literals must be loopback; use Docker DNS")
    return host, int(port_text)
