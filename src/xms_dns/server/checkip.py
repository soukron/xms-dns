from __future__ import annotations

import ipaddress
import json
import logging
import os

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response

FIELD_ALIASES = {
    "ip": "ip_addr",
    "ua": "user_agent",
    "lang": "language",
    "encoding": "encoding",
    "mime": "mime",
    "charset": "charset",
    "forwarded": "forwarded",
}


def _trust_proxy() -> bool:
    return os.environ.get("XMS_TRUST_PROXY", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _forwarded_header_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        candidate = forwarded.split(",")[0].strip()
        if _is_valid_ipv4(candidate) or _is_valid_ipv6(candidate):
            return candidate

    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip and (_is_valid_ipv4(real_ip) or _is_valid_ipv6(real_ip)):
        return real_ip
    return None


def client_remote_addr(request: Request) -> str:
    """Client address for access logs (real IP when behind a trusted proxy)."""
    client = request.client
    port = client.port if client else None
    if _trust_proxy():
        forwarded_ip = _forwarded_header_ip(request)
        if forwarded_ip:
            return f"{forwarded_ip}:{port}" if port else forwarded_ip
    if client:
        return f"{client.host}:{client.port}"
    return "-"


def client_ipv4(request: Request) -> str | None:
    if _trust_proxy():
        forwarded_ip = _forwarded_header_ip(request)
        if forwarded_ip and _is_valid_ipv4(forwarded_ip):
            return forwarded_ip

    if request.client is None:
        return None
    candidate = request.client.host
    if _is_valid_ipv4(candidate):
        return candidate
    return None


def client_ipv6(request: Request) -> str | None:
    if _trust_proxy():
        forwarded_ip = _forwarded_header_ip(request)
        if forwarded_ip and _is_valid_ipv6(forwarded_ip):
            return str(ipaddress.IPv6Address(forwarded_ip))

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


def collect_checkip_info(request: Request) -> dict[str, str]:
    client = request.client
    return {
        "ip_addr": client_ip(request) or "",
        "remote_host": "",
        "user_agent": request.headers.get("user-agent", ""),
        "port": str(client.port) if client else "",
        "language": request.headers.get("accept-language", ""),
        "referer": request.headers.get("referer", ""),
        "connection": request.headers.get("connection", ""),
        "keep_alive": "",
        "method": request.method,
        "encoding": request.headers.get("accept-encoding", ""),
        "mime": request.headers.get("accept", ""),
        "charset": request.headers.get("accept-charset", ""),
        "via": request.headers.get("via", ""),
        "forwarded": request.headers.get("x-forwarded-for", ""),
    }


def _display_all_value(key: str, value: str) -> str:
    if key == "remote_host" and not value:
        return "unavailable"
    return value


def checkip_info_for_json(info: dict[str, str]) -> dict[str, str]:
    """JSON omits keys with no value (ifconfig.me behaviour)."""
    return {key: value for key, value in info.items() if value}


def _format_all_text(info: dict[str, str]) -> str:
    return (
        "\n".join(
            f"{key}: {_display_all_value(key, value)}" for key, value in info.items()
        )
        + "\n"
    )


def _public_base_url(request: Request) -> str:
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("host") or request.url.netloc
    path = request.url.path.rstrip("/") or ""
    if path.endswith("/checkip"):
        path = path[: -len("/checkip")]
    return f"{scheme}://{host}{path}"


def wants_html(request: Request) -> bool:
    """True when the client prefers an HTML page (typical browser navigation)."""
    accept = request.headers.get("accept", "").lower()
    if "text/html" not in accept:
        return False
    if accept.strip() == "*/*":
        return False
    return True


def _set_access_log(request: Request, *, field: str | None, info: dict[str, str]) -> None:
    if field in {None, "", "ip"}:
        ip = info["ip_addr"]
        if ip:
            request.state.access_log_suffix = f"ip={ip}"
            request.state.access_log_level = logging.INFO
        else:
            request.state.access_log_suffix = "ip=unavailable"
            request.state.access_log_level = logging.WARNING
        return

    suffix_field = field or "ip"
    request.state.access_log_suffix = f"field={suffix_field}"
    request.state.access_log_level = logging.INFO


def checkip_response(
    request: Request,
    *,
    field: str | None = None,
    format: str | None = None,
) -> Response:
    normalized_field = (field or "").strip("/").lower()
    info = collect_checkip_info(request)
    _set_access_log(request, field=normalized_field or None, info=info)

    if normalized_field in {"", "ip"}:
        ip = info["ip_addr"]
        if format == "pfsense":
            if not ip:
                return PlainTextResponse("911", status_code=200)
            return PlainTextResponse(f"ip={ip}", status_code=200)
        if wants_html(request):
            from xms_dns.server.checkip_page import render_checkip_html

            return HTMLResponse(render_checkip_html(info, _public_base_url(request)))
        if not ip:
            return PlainTextResponse("911", status_code=200)
        return PlainTextResponse(ip, status_code=200)

    if normalized_field == "all":
        return PlainTextResponse(_format_all_text(info), status_code=200)

    if normalized_field == "all.json":
        return JSONResponse(checkip_info_for_json(info))

    mapped = FIELD_ALIASES.get(normalized_field)
    if mapped is None:
        return PlainTextResponse("404", status_code=404)

    return PlainTextResponse(info[mapped], status_code=200)
