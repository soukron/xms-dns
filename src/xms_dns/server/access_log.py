from __future__ import annotations

import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from xms_dns.server.checkip import client_remote_addr

access_logger = logging.getLogger("uvicorn")


class AccessLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        client_addr = client_remote_addr(request)
        path = request.url.path
        if request.url.query:
            path = f"{path}?{request.url.query}"
        suffix = getattr(request.state, "access_log_suffix", None)
        if suffix:
            path = f"{path} ({suffix})"
        http_version = request.scope.get("http_version", "1.1")
        level = getattr(request.state, "access_log_level", logging.INFO)
        message = (
            f'{client_addr} - "{request.method} {path} HTTP/{http_version}" '
            f"{response.status_code} OK"
        )
        access_logger.log(level, message)
        return response
