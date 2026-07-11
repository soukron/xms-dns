from __future__ import annotations

import os

import httpx
from fastapi.responses import JSONResponse, Response

from xms_dns._browser import browser_headers
from xms_dns.client import DEFAULT_BASE_URL

DEFAULT_HEALTH_TIMEOUT = 5.0


def xms_base_url() -> str:
    return os.environ.get("XMS_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def health_timeout() -> float:
    raw = os.environ.get("XMS_HEALTH_TIMEOUT", "").strip()
    if not raw:
        return DEFAULT_HEALTH_TIMEOUT
    return float(raw)


def _is_reachable_response(response: httpx.Response) -> bool:
    # XMS base URL often responds 302 to the login page; that still means it is up.
    return response.status_code < 400


def probe_xms(
    base_url: str | None = None,
    *,
    timeout: float | None = None,
    client: httpx.Client | None = None,
) -> tuple[bool, str | None]:
    """Return (reachable, error_message).

    Treats HTTP 2xx and 3xx as reachable without following redirects.
    """
    url = (base_url or xms_base_url()).rstrip("/")
    probe_timeout = timeout if timeout is not None else health_timeout()
    owns_client = client is None
    http = client or httpx.Client(
        timeout=probe_timeout,
        follow_redirects=False,
        http2=False,
        headers=browser_headers(url),
    )
    last_error: str | None = None
    try:
        for method_name in ("get", "head"):
            method = getattr(http, method_name, None)
            if method is None:
                continue
            try:
                response = method(url)
            except httpx.RequestError as exc:
                last_error = str(exc)
                continue
            if _is_reachable_response(response):
                return True, None
            last_error = f"HTTP {response.status_code}"
        return False, last_error or "unreachable"
    finally:
        if owns_client:
            http.close()


def health_response() -> Response:
    base_url = xms_base_url()
    reachable, error = probe_xms(base_url)
    body: dict[str, object] = {
        "status": "ok" if reachable else "unavailable",
        "xms_base_url": base_url,
        "xms_reachable": reachable,
    }
    if error:
        body["xms_error"] = error
    status_code = 200 if reachable else 503
    return JSONResponse(body, status_code=status_code)
