from __future__ import annotations

import pytest

from xms_dns.auth_cache import server_auth_cache_file
from xms_dns.exceptions import AuthError
from xms_dns.server.session import ServerSession
from tests.mock_xms import make_mock_client


def _make_session(http_client, **kwargs) -> ServerSession:
    from xms_dns.client import XmsClient

    return ServerSession(
        login="admin#example.test",
        password="test-password",
        base_url="https://xms.test",
        client_factory=lambda **client_kwargs: XmsClient(http_client=http_client, **client_kwargs),
        **kwargs,
    )


def test_server_session_uses_per_user_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("XMS_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("XMS_LOGIN", raising=False)

    http_client, panel = make_mock_client()
    session = _make_session(http_client)
    try:
        record, changed = session.upsert_a("example.tld", "dyndns-test", "203.0.113.10")
        assert changed is True
        assert record.value == "203.0.113.10"
        cache_path = server_auth_cache_file("https://xms.test", "admin#example.test")
        assert cache_path.is_file()

        login_posts = [e for e in panel.request_log if e[0] == "POST" and e[2].get("Login")]
        assert len(login_posts) == 1

        panel.request_log.clear()
        session2 = _make_session(http_client)
        try:
            record2, changed2 = session2.upsert_a("example.tld", "dyndns-test", "203.0.113.10")
            assert changed2 is False
            assert record2.value == "203.0.113.10"
            login_posts = [e for e in panel.request_log if e[0] == "POST" and e[2].get("Login")]
            assert login_posts == []
        finally:
            session2.close()
    finally:
        session.close()


def test_server_session_relogin_on_auth_error(tmp_path, monkeypatch):
    monkeypatch.setenv("XMS_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("XMS_LOGIN", raising=False)

    http_client, panel = make_mock_client()
    session = _make_session(http_client)
    attempts = {"count": 0}
    original = session._upsert_record_once

    def flaky_upsert(domain: str, host: str, rtype: str, value: str):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise AuthError("Session expired")
        return original(domain, host, rtype, value)

    session._upsert_record_once = flaky_upsert  # type: ignore[method-assign]
    try:
        record, changed = session.upsert_a("example.tld", "dyndns-test", "203.0.113.10")
        assert changed is True
        assert record.value == "203.0.113.10"
        assert attempts["count"] == 2
        login_posts = [e for e in panel.request_log if e[0] == "POST" and e[2].get("Login")]
        assert len(login_posts) == 2
    finally:
        session.close()
