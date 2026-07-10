from __future__ import annotations

import os

from xms_dns.auth_cache import (
    clear_auth_cache,
    server_auth_cache_file,
    server_login_lock,
)
from xms_dns.client import DEFAULT_BASE_URL, XmsClient
from xms_dns.exceptions import AuthError
from xms_dns.records import DnsRecord


class ServerSession:
    """XMS session for one dyndns2 client (Basic auth credentials)."""

    def __init__(
        self,
        *,
        login: str,
        password: str,
        base_url: str | None = None,
        client_factory: type[XmsClient] = XmsClient,
    ) -> None:
        self.login = login
        self.password = password
        self.base_url = (base_url or os.environ.get("XMS_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        self._cache_path = server_auth_cache_file(self.base_url, self.login)
        self._client = client_factory(
            base_url=self.base_url,
            login=self.login,
            password=self.password,
            use_auth_cache=True,
            auth_cache_path=self._cache_path,
        )

    def close(self) -> None:
        self._client.close()

    def _authenticate(self) -> None:
        with server_login_lock(self.base_url, self.login):
            if self._client._try_restore_auth_cache():
                return
            self._client.authenticate()

    def _ensure_authenticated(self) -> None:
        if self._client._authenticated:
            return
        if self._client._try_restore_auth_cache():
            return
        self._authenticate()

    def upsert_record(
        self,
        domain: str,
        host: str,
        rtype: str,
        value: str,
    ) -> tuple[DnsRecord, bool]:
        self._ensure_authenticated()
        try:
            return self._upsert_record_once(domain, host, rtype, value)
        except AuthError:
            clear_auth_cache(self._cache_path)
            self._client._authenticated = False
            self._authenticate()
            return self._upsert_record_once(domain, host, rtype, value)

    def upsert_a(self, domain: str, host: str, ip: str) -> tuple[DnsRecord, bool]:
        return self.upsert_record(domain, host, "A", ip)

    def _upsert_record_once(
        self,
        domain: str,
        host: str,
        rtype: str,
        value: str,
    ) -> tuple[DnsRecord, bool]:
        rtype = rtype.upper()
        existing = self._client._find_record(domain, host, rtype, required=False)
        if existing is not None and existing.value == value:
            return existing, False
        record = self._client.upsert_record(domain, host, rtype, value)
        return record, True
