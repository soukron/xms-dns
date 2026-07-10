from __future__ import annotations

import sys
from typing import TextIO
from urllib.parse import parse_qsl, urlencode

import httpx

SENSITIVE_KEYS = {"passwd", "password", "token", "secret"}
REDACTED = "***"
MAX_DEBUG_BODY = 4000


def _redact_form_body(body: str) -> str:
    pairs = parse_qsl(body, keep_blank_values=True)
    redacted = [
        (key, REDACTED if key.lower() in SENSITIVE_KEYS else value)
        for key, value in pairs
    ]
    return urlencode(redacted)


def format_request(request: httpx.Request) -> str:
    lines = [f">>> {request.method} {request.url}"]
    content_type = request.headers.get("content-type", "")
    if request.content:
        body = request.content.decode("utf-8", errors="replace")
        if "application/x-www-form-urlencoded" in content_type:
            body = _redact_form_body(body)
        lines.append(f">>> body: {body}")
    cookie = request.headers.get("cookie")
    if cookie:
        lines.append(f">>> cookie: {cookie}")
    return "\n".join(lines)


def format_response(response: httpx.Response) -> str:
    lines = [f"<<< {response.status_code} {response.request.method} {response.request.url}"]
    body = response.text
    if len(body) > MAX_DEBUG_BODY:
        body = body[:MAX_DEBUG_BODY] + f"\n... ({len(response.text)} bytes total)"
    lines.append(f"<<< body:\n{body}")
    return "\n".join(lines)


def emit_http_log(message: str, stream: TextIO | None = None) -> None:
    target = stream or sys.stderr
    print(message, file=target)
