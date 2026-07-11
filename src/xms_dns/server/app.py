from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, Request

from xms_dns.config import load_config
from xms_dns.server.access_log import AccessLogMiddleware
from xms_dns.server.checkip import checkip_response
from xms_dns.server.dyndns2 import dyndns2_response
from xms_dns.server.health import health_response

app = FastAPI(title="xms-dns-server", docs_url=None, redoc_url=None)
app.add_middleware(AccessLogMiddleware)


@app.on_event("startup")
def _load_config() -> None:
    load_config()


@app.get("/health")
def health():
    return health_response()


@app.get("/nic/update")
def nic_update(
    request: Request,
    hostname: Optional[str] = None,
    myip: Optional[str] = None,
    type: Optional[str] = None,
    txt: Optional[str] = None,
    value: Optional[str] = None,
):
    return dyndns2_response(
        request,
        hostname=hostname,
        myip=myip,
        record_type=type,
        txt=txt,
        value=value,
    )


@app.get("/checkip")
def checkip_root(request: Request, format: Optional[str] = None):
    return checkip_response(request, format=format)


@app.get("/checkip/{field}")
def checkip_field(request: Request, field: str):
    return checkip_response(request, field=field)
