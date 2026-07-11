from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from xms_dns.server.app import app
from xms_dns.server import health as health_module


@pytest.fixture
def client():
    return TestClient(app)


def test_probe_xms_reachable_on_head_success():
    class FakeClient:
        def head(self, url: str) -> httpx.Response:
            assert url == "https://xms.test"
            return httpx.Response(200, request=httpx.Request("HEAD", url))

        def close(self) -> None:
            return None

    ok, error = health_module.probe_xms("https://xms.test", client=FakeClient())
    assert ok is True
    assert error is None


def test_probe_xms_accepts_redirect_without_following():
    class FakeClient:
        def head(self, url: str) -> httpx.Response:
            return httpx.Response(
                302,
                headers={"Location": "/login"},
                request=httpx.Request("HEAD", url),
            )

        def close(self) -> None:
            return None

    ok, error = health_module.probe_xms("https://xms.test", client=FakeClient())
    assert ok is True
    assert error is None


def test_probe_xms_falls_back_to_get_when_head_fails():
    class FakeClient:
        def head(self, url: str) -> httpx.Response:
            raise httpx.ConnectError("head failed", request=httpx.Request("HEAD", url))

        def get(self, url: str) -> httpx.Response:
            assert url == "https://xms.test"
            return httpx.Response(302, request=httpx.Request("GET", url))

        def close(self) -> None:
            return None

    ok, error = health_module.probe_xms("https://xms.test", client=FakeClient())
    assert ok is True
    assert error is None


def test_probe_xms_unreachable():
    class FakeClient:
        def head(self, url: str) -> httpx.Response:
            raise httpx.ConnectError("head failed", request=httpx.Request("HEAD", url))

        def get(self, url: str) -> httpx.Response:
            raise httpx.ConnectError("get failed", request=httpx.Request("GET", url))

        def close(self) -> None:
            return None

    ok, error = health_module.probe_xms("https://xms.test", client=FakeClient())
    assert ok is False
    assert "failed" in (error or "")


def test_probe_xms_http_error_status():
    class FakeClient:
        def head(self, url: str) -> httpx.Response:
            return httpx.Response(503, request=httpx.Request("HEAD", url))

        def get(self, url: str) -> httpx.Response:
            return httpx.Response(503, request=httpx.Request("GET", url))

        def close(self) -> None:
            return None

    ok, error = health_module.probe_xms("https://xms.test", client=FakeClient())
    assert ok is False
    assert error == "HTTP 503"


def test_health_ok(client: TestClient, monkeypatch):
    monkeypatch.setenv("XMS_BASE_URL", "https://xms.test")
    monkeypatch.setattr(health_module, "probe_xms", lambda base_url: (True, None))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "xms_base_url": "https://xms.test",
        "xms_reachable": True,
    }


def test_health_unavailable(client: TestClient, monkeypatch):
    monkeypatch.setenv("XMS_BASE_URL", "https://xms.test")
    monkeypatch.setattr(
        health_module,
        "probe_xms",
        lambda base_url: (False, "ConnectError: connection refused"),
    )

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "xms_base_url": "https://xms.test",
        "xms_reachable": False,
        "xms_error": "ConnectError: connection refused",
    }
