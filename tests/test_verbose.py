from __future__ import annotations

import io

import pytest

from xms_dns.client import XmsClient
from tests.mock_xms import make_mock_client


@pytest.fixture
def log_stream() -> io.StringIO:
    return io.StringIO()


def _client(log_stream: io.StringIO, *, verbose: bool = False, debug: bool = False) -> XmsClient:
    http_client, _ = make_mock_client()
    client = XmsClient(
        base_url="https://xms.test",
        login="admin#example.test",
        password="test-password",
        upsert_delay=0,
        http_client=http_client,
        use_auth_cache=False,
        verbose=verbose,
        debug=debug,
        log_stream=log_stream,
    )
    client.authenticate()
    return client


def test_verbose_logs_requests(log_stream: io.StringIO) -> None:
    client = _client(log_stream, verbose=True)
    client.list_records("example.tld")

    output = log_stream.getvalue()
    assert ">>> GET" in output
    assert "Operacion=Modificar+zona" in output or "Operacion=Modificar%20zona" in output
    assert "<<< body:" not in output


def test_debug_logs_requests_and_responses(log_stream: io.StringIO) -> None:
    client = _client(log_stream, debug=True)
    client.list_records("example.tld")

    output = log_stream.getvalue()
    assert ">>> GET" in output
    assert "Operacion=Modificar" in output
    assert "<<< 200 GET" in output
    assert "<<< body:" in output
    assert "bytes total)" in output or "home-watcher" in output


def test_verbose_redacts_password_on_login(log_stream: io.StringIO) -> None:
    http_client, _ = make_mock_client()
    client = XmsClient(
        base_url="https://xms.test",
        login="admin#example.test",
        password="test-password",
        http_client=http_client,
        use_auth_cache=False,
        verbose=True,
        log_stream=log_stream,
    )
    client.authenticate()

    output = log_stream.getvalue()
    assert "test-password" not in output
    assert "Passwd=" in output
    assert "***" in output or "%2A%2A%2A" in output


def test_default_mode_logs_nothing(log_stream: io.StringIO) -> None:
    client = _client(log_stream, verbose=False, debug=False)
    client.list_records("example.tld")
    assert log_stream.getvalue() == ""
