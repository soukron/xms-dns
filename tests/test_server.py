from __future__ import annotations

import base64
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from xms_dns.records import DnsRecord, InvalidHostnameError, parse_fqdn
from xms_dns.server.app import app


@dataclass
class FakeRecord:
    value: str


class FakeServerSession:
    instances: list["FakeServerSession"] = []
    next_result: tuple[FakeRecord, bool] = (FakeRecord("203.0.113.10"), True)
    raise_error: Exception | None = None

    def __init__(self, *, login: str, password: str, **kwargs) -> None:
        self.login = login
        self.password = password
        FakeServerSession.instances.append(self)

    def close(self) -> None:
        return None

    def upsert_record(
        self,
        domain: str,
        host: str,
        rtype: str,
        value: str,
    ) -> tuple[DnsRecord, bool]:
        if self.raise_error is not None:
            raise self.raise_error
        record, changed = FakeServerSession.next_result
        return (
            DnsRecord(
                host=host,
                type=rtype.upper(),
                value=record.value if rtype.upper() != "TXT" else value,
                reg_id="1",
                domain=domain,
            ),
            changed,
        )

    def upsert_a(self, domain: str, host: str, ip: str) -> tuple[DnsRecord, bool]:
        return self.upsert_record(domain, host, "A", ip)


@pytest.fixture
def client(monkeypatch):
    FakeServerSession.instances = []
    FakeServerSession.next_result = (FakeRecord("203.0.113.10"), True)
    FakeServerSession.raise_error = None
    monkeypatch.setattr("xms_dns.server.dyndns2.ServerSession", FakeServerSession)
    return TestClient(app)


def _auth_header(login: str = "admin#example.test", password: str = "secret") -> dict[str, str]:
    token = base64.b64encode(f"{login}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_parse_fqdn_subdomain():
    assert parse_fqdn("home.example.test") == ("example.test", "home")


def test_parse_fqdn_apex():
    assert parse_fqdn("example.test") == ("example.test", "@")


def test_parse_fqdn_invalid():
    with pytest.raises(InvalidHostnameError):
        parse_fqdn("invalid")


def test_dyndns2_good(client: TestClient):
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "myip": "203.0.113.10"},
        headers=_auth_header(),
    )
    assert response.status_code == 200
    assert response.text == "good 203.0.113.10"


def test_dyndns2_nochg(client: TestClient):
    FakeServerSession.next_result = (FakeRecord("203.0.113.10"), False)
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "myip": "203.0.113.10"},
        headers=_auth_header(),
    )
    assert response.text == "nochg 203.0.113.10"


def test_dyndns2_badauth(client: TestClient):
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "myip": "203.0.113.10"},
    )
    assert response.text == "badauth"


def test_dyndns2_notfqdn(client: TestClient):
    response = client.get(
        "/nic/update",
        params={"hostname": "invalid", "myip": "203.0.113.10"},
        headers=_auth_header(),
    )
    assert response.text == "notfqdn"


def test_dyndns2_uses_client_ip(client: TestClient):
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test"},
        headers={**_auth_header(), "X-Forwarded-For": "198.51.100.20"},
    )
    assert response.text == "notfqdn"


def test_dyndns2_uses_client_ip_with_trust_proxy(client: TestClient, monkeypatch):
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test"},
        headers={**_auth_header(), "X-Forwarded-For": "198.51.100.20"},
    )
    assert response.text == "good 203.0.113.10"


def test_checkip(client: TestClient):
    response = client.get("/checkip")
    assert response.status_code == 200
    assert response.text


def test_checkip_pfsense(client: TestClient, monkeypatch):
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    response = client.get(
        "/checkip",
        params={"format": "pfsense"},
        headers={"X-Forwarded-For": "198.51.100.20"},
    )
    assert response.text == "ip=198.51.100.20"


def test_dyndns2_xms_auth_error(client: TestClient):
    from xms_dns.exceptions import AuthError

    FakeServerSession.raise_error = AuthError("Invalid credentials")
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "myip": "203.0.113.10"},
        headers=_auth_header(),
    )
    assert response.text == "badauth"


def test_dyndns2_aaaa_good(client: TestClient):
    FakeServerSession.next_result = (FakeRecord("2001:db8::1"), True)
    response = client.get(
        "/nic/update",
        params={
            "hostname": "home.example.test",
            "myip": "2001:db8::1",
            "type": "AAAA",
        },
        headers=_auth_header(),
    )
    assert response.status_code == 200
    assert response.text == "good 2001:db8::1"
    assert FakeServerSession.instances[-1].login == "admin#example.test"


def test_dyndns2_aaaa_auto_detect(client: TestClient):
    FakeServerSession.next_result = (FakeRecord("2001:db8::1"), True)
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "myip": "2001:db8::1"},
        headers=_auth_header(),
    )
    assert response.text == "good 2001:db8::1"


def test_dyndns2_txt_good(client: TestClient):
    response = client.get(
        "/nic/update",
        params={
            "hostname": "home.example.test",
            "type": "TXT",
            "txt": "v=spf1 include:example.test ~all",
        },
        headers=_auth_header(),
    )
    assert response.text == "good v=spf1 include:example.test ~all"


def test_dyndns2_txt_missing_value(client: TestClient):
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "type": "TXT"},
        headers=_auth_header(),
    )
    assert response.text == "notfqdn"


def test_dyndns2_unsupported_type(client: TestClient):
    response = client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "type": "MX", "myip": "203.0.113.10"},
        headers=_auth_header(),
    )
    assert response.text == "notfqdn"
