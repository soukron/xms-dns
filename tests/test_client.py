from __future__ import annotations

import pytest

from xms_dns import XmsClient
from xms_dns.client import SESSION_REQUIRED_MSG
from xms_dns.exceptions import AuthError, RecordNotFoundError
from tests.mock_xms import FakeXmsPanel, make_mock_client


@pytest.fixture
def mock_client() -> tuple[XmsClient, FakeXmsPanel]:
    http_client, panel = make_mock_client()
    client = XmsClient(
        base_url="https://xms.test",
        login="admin#example.test",
        password="test-password",
        upsert_delay=0,
        http_client=http_client,
        use_auth_cache=False,
    )
    client.authenticate()
    return client, panel


def test_login_and_list_domains(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, panel = mock_client
    before = len(panel.request_log)
    domains = client.list_domains()
    example = next(item for item in domains if item.domain == "example.tld")
    assert example.modality == "SERVICIOS"
    assert example.status == "Activo"
    assert any(item.domain == "smlk.es" for item in domains)

    login_posts = [
        entry for entry in panel.request_log if entry[0] == "POST" and entry[2].get("Login")
    ]
    assert len(login_posts) == 1

    dominios_gets = [
        entry
        for entry in panel.request_log[before:]
        if entry[0] == "GET" and entry[2].get("Operacion") == "Dominios"
    ]
    assert len(dominios_gets) == 1


def test_list_domains_makes_single_http_call() -> None:
    http_client, panel = make_mock_client()
    client = XmsClient(
        base_url="https://xms.test",
        login="admin#example.test",
        password="test-password",
        http_client=http_client,
        use_auth_cache=False,
    )
    client.authenticate()
    panel.request_log.clear()
    client.list_domains()
    assert len(panel.request_log) == 1
    method, _path, params = panel.request_log[0]
    assert method == "GET"
    assert params.get("Operacion") == "Dominios"


def test_ensure_session_without_login_raises() -> None:
    http_client, _ = make_mock_client()
    client = XmsClient(
        base_url="https://xms.test",
        http_client=http_client,
        use_auth_cache=False,
    )
    with pytest.raises(AuthError, match=SESSION_REQUIRED_MSG):
        client.list_domains()


def test_list_records(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, _ = mock_client
    records = client.list_records("example.tld")
    assert len(records) >= 40
    assert any(record.host == "home-watcher" for record in records)


def test_create_cname_appends_trailing_dot(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, panel = mock_client
    record = client.create_record(
        "example.tld", "scrob", "CNAME", "ingress-1.example.tld"
    )
    assert record.value == "ingress-1.example.tld."
    assert panel.dynamic_records["scrob:CNAME"].value == "ingress-1.example.tld."


def test_create_cname_keeps_existing_trailing_dot(
    mock_client: tuple[XmsClient, FakeXmsPanel],
) -> None:
    client, panel = mock_client
    record = client.create_record(
        "example.tld", "scrob", "CNAME", "ingress-1.example.tld."
    )
    assert record.value == "ingress-1.example.tld."
    assert panel.dynamic_records["scrob:CNAME"].value == "ingress-1.example.tld."


def test_upsert_cname_appends_trailing_dot(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, panel = mock_client
    record = client.upsert_record(
        "example.tld", "scrob", "CNAME", "ingress-1.example.tld"
    )
    assert record.value == "ingress-1.example.tld."
    before = len(panel.request_log)
    again = client.upsert_record(
        "example.tld", "scrob", "CNAME", "ingress-1.example.tld"
    )
    assert again.value == "ingress-1.example.tld."
    assert again.reg_id == record.reg_id
    # only zone list (find), no delete+create
    assert len(panel.request_log) == before + 1


def test_create_record(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, panel = mock_client
    record = client.create_record("example.tld", "dyndns-test", "A", "1.2.3.4")
    assert record.host == "dyndns-test"
    assert record.type == "A"
    assert record.value == "1.2.3.4"
    assert record.reg_id == "900000"
    assert "dyndns-test:A" in panel.dynamic_records


def test_upsert_create_then_update(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, panel = mock_client

    created = client.upsert_record("example.tld", "dyndns-test", "A", "1.2.3.4")
    assert created.value == "1.2.3.4"
    assert created.reg_id == "900000"

    updated = client.upsert_record("example.tld", "dyndns-test", "A", "5.6.7.8")
    assert updated.value == "5.6.7.8"
    assert updated.reg_id == "900001"
    assert len(panel.dynamic_records) == 1

    delete_ops = [
        entry
        for entry in panel.request_log
        if entry[2].get("Operacion") == "Borrar registro zona"
    ]
    assert len(delete_ops) == 1


def test_upsert_noop_when_same_value(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, panel = mock_client
    first = client.upsert_record("example.tld", "dyndns-test", "A", "1.2.3.4")
    before = len(panel.request_log)
    second = client.upsert_record("example.tld", "dyndns-test", "A", "1.2.3.4")
    assert second.reg_id == first.reg_id
    assert len(panel.request_log) == before + 1


def test_delete_record(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, panel = mock_client
    client.create_record("example.tld", "dyndns-test", "A", "1.2.3.4")
    client.delete_record("example.tld", "dyndns-test", "A")
    assert "dyndns-test:A" not in panel.dynamic_records


def test_delete_missing_record_raises(mock_client: tuple[XmsClient, FakeXmsPanel]) -> None:
    client, _ = mock_client
    with pytest.raises(RecordNotFoundError):
        client.delete_record("example.tld", "missing-host", "A")


def test_invalid_credentials() -> None:
    http_client, panel = make_mock_client()
    client = XmsClient(
        base_url="https://xms.test",
        login="admin#example.test",
        password="wrong-password",
        http_client=http_client,
        use_auth_cache=False,
    )
    with pytest.raises(AuthError):
        client.authenticate()
    assert panel.authenticated is False
