from __future__ import annotations

import json

from fastapi import Request

from xms_dns.server.checkip import (
    checkip_response,
    client_ipv4,
    client_remote_addr,
    collect_checkip_info,
)


def _request(headers: dict[str, str] | None = None) -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/checkip",
        "headers": [
            (key.lower().encode(), value.encode())
            for key, value in (headers or {}).items()
        ],
        "client": ("172.22.0.1", 58582),
        "http_version": "1.1",
    }
    return Request(scope)


def test_client_remote_addr_uses_direct_client(monkeypatch):
    monkeypatch.delenv("XMS_TRUST_PROXY", raising=False)
    assert client_remote_addr(_request()) == "172.22.0.1:58582"


def test_client_remote_addr_uses_forwarded_for(monkeypatch):
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    request = _request({"X-Forwarded-For": "170.253.60.198, 172.22.0.1"})
    assert client_remote_addr(request) == "170.253.60.198:58582"
    assert client_ipv4(request) == "170.253.60.198"


def test_client_remote_addr_uses_real_ip_fallback(monkeypatch):
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    request = _request({"X-Real-Ip": "170.253.60.198"})
    assert client_remote_addr(request) == "170.253.60.198:58582"


def test_collect_checkip_info(monkeypatch):
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    request = _request(
        {
            "X-Forwarded-For": "198.51.100.20",
            "User-Agent": "curl/8.0",
            "Accept-Language": "es-ES,es;q=0.9",
            "Accept-Encoding": "gzip",
            "Accept": "text/plain",
            "Accept-Charset": "utf-8",
            "Via": "1.1 traefik",
        }
    )
    info = collect_checkip_info(request)
    assert info["ip_addr"] == "198.51.100.20"
    assert info["user_agent"] == "curl/8.0"
    assert info["language"] == "es-ES,es;q=0.9"
    assert info["encoding"] == "gzip"
    assert info["mime"] == "text/plain"
    assert info["charset"] == "utf-8"
    assert info["via"] == "1.1 traefik"
    assert info["forwarded"] == "198.51.100.20"
    assert info["remote_host"] == "unavailable"
    assert info["method"] == "GET"
    assert info["port"] == "58582"


def test_checkip_subpaths(monkeypatch):
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    request = _request(
        {
            "X-Forwarded-For": "198.51.100.20",
            "User-Agent": "curl/8.0",
            "Accept-Language": "es-ES",
            "Accept-Encoding": "gzip",
            "Accept": "text/plain",
            "Accept-Charset": "utf-8",
        }
    )

    assert checkip_response(request).body.decode() == "198.51.100.20"
    assert checkip_response(request, field="ip").body.decode() == "198.51.100.20"
    assert checkip_response(request, field="ua").body.decode() == "curl/8.0"
    assert checkip_response(request, field="lang").body.decode() == "es-ES"
    assert checkip_response(request, field="encoding").body.decode() == "gzip"
    assert checkip_response(request, field="mime").body.decode() == "text/plain"
    assert checkip_response(request, field="charset").body.decode() == "utf-8"
    assert checkip_response(request, field="forwarded").body.decode() == "198.51.100.20"


def test_checkip_all_and_all_json(monkeypatch):
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    request = _request({"X-Forwarded-For": "198.51.100.20", "User-Agent": "curl/8.0"})

    all_text = checkip_response(request, field="all").body.decode()
    assert "ip_addr: 198.51.100.20\n" in all_text
    assert "user_agent: curl/8.0\n" in all_text

    all_json = json.loads(checkip_response(request, field="all.json").body.decode())
    assert all_json["ip_addr"] == "198.51.100.20"
    assert all_json["user_agent"] == "curl/8.0"


def test_checkip_unknown_field():
    response = checkip_response(_request(), field="unknown")
    assert response.status_code == 404
    assert response.body.decode() == "404"
