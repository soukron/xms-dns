from __future__ import annotations

import ipaddress
import os

from fastapi import Request
from fastapi.responses import PlainTextResponse


def _trust_proxy() -> bool:
    return os.environ.get("XMS_TRUST_PROXY", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def client_ipv4(request: Request) -> str | None:
    if _trust_proxy():
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            candidate = forwarded.split(",")[0].strip()
            if _is_valid_ipv4(candidate):
                return candidate

    if request.client is None:
        return None
    candidate = request.client.host
    if _is_valid_ipv4(candidate):
        return candidate
    return None


def client_ipv6(request: Request) -> str | None:
    if _trust_proxy():
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            candidate = forwarded.split(",")[0].strip()
            if _is_valid_ipv6(candidate):
                return str(ipaddress.IPv6Address(candidate))

    if request.client is None:
        return None
    candidate = request.client.host
    if _is_valid_ipv6(candidate):
        return str(ipaddress.IPv6Address(candidate))
    return None


def client_ip(request: Request) -> str | None:
    return client_ipv4(request)


def _is_valid_ipv4(value: str) -> bool:
    try:
        ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError:
        return False
    return True


def _is_valid_ipv6(value: str) -> bool:
    try:
        ipaddress.IPv6Address(value)
    except ipaddress.AddressValueError:
        return False
    return True


def checkip_response(request: Request, *, format: str | None = None) -> PlainTextResponse:
    ip = client_ip(request)
    if ip is None:
        return PlainTextResponse("911", status_code=200)

    if format == "pfsense":
        body = f"ip={ip}"
    else:
        body = ip
    return PlainTextResponse(body, status_code=200)
