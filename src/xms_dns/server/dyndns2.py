from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from fastapi import Request
from fastapi.responses import PlainTextResponse

from xms_dns.exceptions import AuthError, OperationError, RecordNotFoundError, XmsError
from xms_dns.records import (
    InvalidHostnameError,
    detect_record_type_from_ip,
    normalize_record_type,
    parse_fqdn,
    parse_ipv4,
    parse_ipv6,
    parse_txt,
)
from xms_dns.server.checkip import client_ipv4, client_ipv6
from xms_dns.server.session import ServerSession


class DyndnsResult(str, Enum):
    GOOD = "good"
    NOCHG = "nochg"
    BADAUTH = "badauth"
    NOTFQDN = "notfqdn"
    NOHOST = "nohost"
    ERROR = "911"


@dataclass(frozen=True)
class DyndnsResponse:
    result: DyndnsResult
    value: str = ""

    @property
    def body(self) -> str:
        if self.result in {DyndnsResult.GOOD, DyndnsResult.NOCHG}:
            return f"{self.result.value} {self.value}"
        return self.result.value


def _resolve_update(
    *,
    record_type: str | None,
    myip: str | None,
    txt: str | None,
    value: str | None,
    request: Request,
) -> tuple[str, str]:
    explicit_type = record_type.strip().upper() if record_type else None
    if explicit_type:
        rtype = normalize_record_type(explicit_type)
    elif myip:
        rtype = detect_record_type_from_ip(myip)
    else:
        rtype = "A"

    if rtype == "TXT":
        record_value = parse_txt(txt if txt is not None else value)
    elif rtype == "AAAA":
        record_value = parse_ipv6(myip or client_ipv6(request))
    else:
        record_value = parse_ipv4(myip or client_ipv4(request))

    return rtype, record_value


def dyndns2_response(
    request: Request,
    *,
    hostname: str | None,
    myip: str | None,
    record_type: str | None = None,
    txt: str | None = None,
    value: str | None = None,
    session_factory: type[ServerSession] | None = None,
) -> PlainTextResponse:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("basic "):
        return PlainTextResponse(DyndnsResponse(DyndnsResult.BADAUTH).body, status_code=200)

    import base64

    try:
        decoded = base64.b64decode(auth.split(" ", 1)[1]).decode("utf-8")
        login, password = decoded.split(":", 1)
    except (IndexError, UnicodeDecodeError, ValueError):
        return PlainTextResponse(DyndnsResponse(DyndnsResult.BADAUTH).body, status_code=200)

    if not hostname:
        return PlainTextResponse(DyndnsResponse(DyndnsResult.NOTFQDN).body, status_code=200)

    try:
        domain, host = parse_fqdn(hostname)
        rtype, record_value = _resolve_update(
            record_type=record_type,
            myip=myip,
            txt=txt,
            value=value,
            request=request,
        )
    except InvalidHostnameError:
        return PlainTextResponse(DyndnsResponse(DyndnsResult.NOTFQDN).body, status_code=200)

    session = (session_factory or ServerSession)(login=login, password=password)
    try:
        record, changed = session.upsert_record(domain, host, rtype, record_value)
    except AuthError:
        return PlainTextResponse(DyndnsResponse(DyndnsResult.BADAUTH).body, status_code=200)
    except (RecordNotFoundError, OperationError):
        return PlainTextResponse(DyndnsResponse(DyndnsResult.NOHOST).body, status_code=200)
    except XmsError:
        return PlainTextResponse(DyndnsResponse(DyndnsResult.ERROR).body, status_code=200)
    finally:
        session.close()

    result = DyndnsResult.GOOD if changed else DyndnsResult.NOCHG
    return PlainTextResponse(
        DyndnsResponse(result, record.value).body,
        status_code=200,
    )
