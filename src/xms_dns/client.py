from __future__ import annotations

import os
import re
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TextIO, Union

import httpx

try:
    from typing import Self
except ImportError:
    from typing_extensions import Self

from xms_dns._browser import BROWSER_USER_AGENT, browser_headers, form_post_headers
from xms_dns._parsers import ensure_authenticated, parse_domain_list, parse_zone_records
from xms_dns._http_log import emit_http_log, format_request, format_response
from xms_dns.auth_cache import AuthCacheEntry, clear_auth_cache, load_auth_cache, save_auth_cache
from xms_dns.exceptions import AuthError, OperationError, RecordNotFoundError
from xms_dns.records import DnsRecord, DomainInfo, normalize_record_value

DEFAULT_BASE_URL = "https://xms.digitalvalue.es"
DEFAULT_CONNECTION = "siempre"
DEFAULT_UPSERT_DELAY = 0.5
SESSION_REQUIRED_MSG = "Not logged in. Run: xms-dns login"
SESSION_EXPIRED_MSG = "Session expired. Run: xms-dns login"
XMS_COOKIE_RE = re.compile(r"XMS=([^;]+)", re.IGNORECASE)
DOMAIN_LIST_PARAMS: list[tuple[str, str]] = [
    ("Operacion", "Dominios"),
    ("MAXLINEAS", "0"),
    ("MAXLINEAS", "30"),
]
QueryParams = Union[Mapping[str, str], Sequence[tuple[str, str]]]


class XmsClient:
    """HTTP client for XMS DNS zone management."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        login: str | None = None,
        password: str | None = None,
        upsert_delay: float = DEFAULT_UPSERT_DELAY,
        timeout: float = 30.0,
        http_client: httpx.Client | None = None,
        use_auth_cache: bool = True,
        auth_cache_path: Path | None = None,
        verbose: bool = False,
        debug: bool = False,
        log_stream: TextIO | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.login = login or os.environ.get("XMS_LOGIN", "")
        self.password = password or os.environ.get("XMS_PASSWORD", "")
        self.upsert_delay = upsert_delay
        self.use_auth_cache = use_auth_cache
        self._auth_cache_path = auth_cache_path
        self.verbose = verbose or debug
        self.debug = debug
        self._log_stream = log_stream
        self._owns_client = http_client is None
        user_agent = os.environ.get("XMS_USER_AGENT", BROWSER_USER_AGENT)
        default_headers = browser_headers(self.base_url)
        default_headers["User-Agent"] = user_agent
        self._client = http_client or httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            follow_redirects=True,
            headers=default_headers,
            http2=False,
        )
        if http_client is not None:
            for key, value in default_headers.items():
                self._client.headers[key] = value
        self._authenticated = False

    @classmethod
    def from_env(
        cls,
        *,
        verbose: bool = False,
        debug: bool = False,
        log_stream: TextIO | None = None,
    ) -> Self:
        base_url = os.environ.get("XMS_BASE_URL", DEFAULT_BASE_URL)
        login = os.environ.get("XMS_LOGIN", "")
        client = cls(
            base_url=base_url,
            login=login,
            verbose=verbose,
            debug=debug,
            log_stream=log_stream,
        )
        if not client.login:
            entry = load_auth_cache(base_url=client.base_url, login=None)
            if entry is not None:
                client.login = entry.login
        return client

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def authenticate(self) -> None:
        """Authenticate with credentials and persist the session cookie.

        Used by ``xms-dns login`` only. Operational commands never call this.
        """
        if not self.login or not self.password:
            raise AuthError("Login and password are required")

        self._http_get({})
        response = self._http_post(
            {
                "Login": self.login,
                "Passwd": self.password,
                "conexion": DEFAULT_CONNECTION,
                "EmailRecordatorio": "",
            }
        )
        if "Debe identificarse para poder utilizar este servicio" in response.text:
            raise AuthError("Invalid credentials")

        self._apply_session_cookie(response)
        self._authenticated = True

    def _log_request(self, request: httpx.Request) -> None:
        if not self.verbose:
            return
        emit_http_log(format_request(request), self._log_stream)

    def _log_response(self, response: httpx.Response) -> None:
        if not self.debug:
            return
        emit_http_log(format_response(response), self._log_stream)

    def _http_get(
        self,
        params: QueryParams,
        *,
        ensure_auth: bool = False,
    ) -> httpx.Response:
        if ensure_auth:
            self.ensure_session()
        request = self._client.build_request("GET", "/cgi-bin/xms3.cgi", params=params)
        self._log_request(request)
        response = self._client.send(request)
        self._log_response(response)
        response.raise_for_status()
        return response

    def _http_post(
        self,
        data: dict[str, str],
        *,
        ensure_auth: bool = False,
    ) -> httpx.Response:
        if ensure_auth:
            self.ensure_session()
        request = self._client.build_request("POST", "/cgi-bin/xms3.cgi", data=data, headers=form_post_headers(self.base_url))
        self._log_request(request)
        response = self._client.send(request)
        self._log_response(response)
        response.raise_for_status()
        return response

    def _response_html(self, response: httpx.Response) -> str:
        html = response.text
        if "Debe identificarse para poder utilizar este servicio" in html:
            self._invalidate_session()
            raise AuthError(SESSION_EXPIRED_MSG)
        ensure_authenticated(html)
        return html

    def ensure_session(self) -> None:
        """Restore a cached session from disk; never sends credentials or HTTP."""
        if self._authenticated:
            return
        if self._try_restore_auth_cache():
            return
        raise AuthError(SESSION_REQUIRED_MSG)

    def validate_cached_session(self) -> bool:
        """Return whether the cached session can perform an authenticated request."""
        if not self._authenticated and not self._try_restore_auth_cache():
            return False
        try:
            self.list_domains()
            return True
        except AuthError:
            return False

    def _try_restore_auth_cache(self) -> bool:
        if not self.use_auth_cache:
            return False

        entry = load_auth_cache(
            self._auth_cache_path,
            base_url=self.base_url,
            login=self.login or None,
        )
        if entry is None:
            return False

        if not self.login:
            self.login = entry.login

        host = httpx.URL(self.base_url).host
        if not host:
            return False

        self._client.cookies.clear()
        self._client.cookies.set("XMS", entry.cookie_value, domain=host, path="/")
        self._authenticated = True
        return True

    def _invalidate_session(self) -> None:
        self._authenticated = False
        clear_auth_cache(self._auth_cache_path)

    def _apply_session_cookie(self, response: httpx.Response) -> None:
        """XMS returns Set-Cookie with a malformed path; httpx will not resend it."""
        set_cookie = response.headers.get("set-cookie", "")
        match = XMS_COOKIE_RE.search(set_cookie)
        if not match:
            return

        host = httpx.URL(self.base_url).host
        if not host:
            return

        self._client.cookies.clear()
        self._client.cookies.set("XMS", match.group(1), domain=host, path="/")
        if self.use_auth_cache and self.login:
            save_auth_cache(
                AuthCacheEntry.create(
                    base_url=self.base_url,
                    login=self.login,
                    cookie_value=match.group(1),
                ),
                self._auth_cache_path,
            )

    def _get(self, params: QueryParams) -> str:
        response = self._http_get(params, ensure_auth=True)
        return self._response_html(response)

    def _post(self, data: dict[str, str]) -> str:
        response = self._http_post(data, ensure_auth=True)
        return self._response_html(response)

    def list_domains(self) -> list[DomainInfo]:
        """List account domains (one GET to the Dominios page)."""
        html = self._get(DOMAIN_LIST_PARAMS)
        return parse_domain_list(html)

    def list_records(self, domain: str) -> list[DnsRecord]:
        html = self._get(
            {
                "Operacion": "Modificar zona",
                "OPD": "DNS",
                "INLINE": "consultardominio",
                "Dominio": domain,
            }
        )
        return parse_zone_records(html, domain)

    def create_record(
        self,
        domain: str,
        host: str,
        rtype: str,
        value: str,
    ) -> DnsRecord:
        rtype = rtype.upper()
        value = normalize_record_value(rtype, value)
        html = self._post(
            {
                "nomdns": host,
                "tipo": rtype,
                "destino": value,
                "Operacion": "Insertar registro zona",
                "INLINE": "consultardominio",
                "Dominio": domain,
                "OPD": "DNS",
            }
        )
        records = parse_zone_records(html, domain)
        for record in records:
            if record.host == host and record.type == rtype and record.value == value:
                return record
        for record in records:
            if record.host == host and record.type == rtype:
                return record
        raise OperationError(f"Record {host} {rtype} was not found after create")

    def delete_record_by_id(self, domain: str, reg_id: str) -> None:
        self._get(
            {
                "Operacion": "Borrar registro zona",
                "REGDNS": reg_id,
                "OPD": "DNS",
                "INLINE": "consultardominio",
                "Dominio": domain,
            }
        )

    def delete_record(self, domain: str, host: str, rtype: str) -> None:
        record = self._find_record(domain, host, rtype)
        if record.reg_id:
            self.delete_record_by_id(domain, record.reg_id)
            return
        raise OperationError(f"Record {host} {rtype} has no REGDNS id")

    def upsert_record(
        self,
        domain: str,
        host: str,
        rtype: str,
        value: str,
    ) -> DnsRecord:
        rtype = rtype.upper()
        value = normalize_record_value(rtype, value)
        existing = self._find_record(domain, host, rtype, required=False)
        if existing is None:
            return self.create_record(domain, host, rtype, value)
        if existing.value == value:
            return existing
        if not existing.reg_id:
            raise OperationError(f"Record {host} {rtype} has no REGDNS id for update")
        self.delete_record_by_id(domain, existing.reg_id)
        if self.upsert_delay > 0:
            time.sleep(self.upsert_delay)
        return self.create_record(domain, host, rtype, value)

    def _find_record(
        self,
        domain: str,
        host: str,
        rtype: str,
        *,
        required: bool = True,
    ) -> DnsRecord | None:
        rtype = rtype.upper()
        for record in self.list_records(domain):
            if record.host == host and record.type == rtype:
                return record
        if required:
            raise RecordNotFoundError(f"Record {host} {rtype} not found in {domain}")
        return None
