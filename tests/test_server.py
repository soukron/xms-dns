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


def test_dyndns2_badauth_logs_warning(client: TestClient, caplog, monkeypatch):
    import logging

    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    caplog.set_level(logging.WARNING, logger="uvicorn")
    client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "myip": "203.0.113.10"},
        headers={"X-Forwarded-For": "198.51.100.20"},
    )
    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert record.levelname == "WARNING"
    assert "198.51.100.20:" in record.message
    assert "GET /nic/update?" in record.message
    assert "200 OK" in record.message
    assert "(badauth" in record.message
    assert "missing Authorization header" in record.message


def test_dyndns2_good_logs_info(client: TestClient, caplog):
    import logging

    caplog.set_level(logging.INFO, logger="uvicorn")
    client.get(
        "/nic/update",
        params={"hostname": "home.example.test", "myip": "203.0.113.10"},
        headers=_auth_header(),
    )
    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert record.levelname == "INFO"
    assert "GET /nic/update?" in record.message
    assert "200 OK" in record.message
    assert "(good" in record.message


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


def test_checkip_logs_access_line(client: TestClient, monkeypatch, caplog):
    import logging

    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    caplog.set_level(logging.INFO, logger="uvicorn")
    response = client.get("/checkip", headers={"X-Forwarded-For": "198.51.100.20"})
    assert response.text == "198.51.100.20"
    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert "GET /checkip (ip=198.51.100.20) HTTP/1.1" in record.message
    assert "198.51.100.20:" in record.message
    assert "200 OK" in record.message


def test_checkip_ifconfig_paths(client: TestClient, monkeypatch):
    headers = {
        "X-Forwarded-For": "198.51.100.20",
        "User-Agent": "curl/8.0",
        "Accept-Language": "es-ES",
        "Accept-Encoding": "gzip",
        "Accept": "text/plain",
        "Accept-Charset": "utf-8",
    }
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")

    assert client.get("/checkip/ip", headers=headers).text == "198.51.100.20"
    assert client.get("/checkip/ua", headers=headers).text == "curl/8.0"
    assert client.get("/checkip/lang", headers=headers).text == "es-ES"
    assert client.get("/checkip/forwarded", headers=headers).text == "198.51.100.20"

    all_text = client.get("/checkip/all", headers=headers).text
    assert "ip_addr: 198.51.100.20\n" in all_text
    assert "user_agent: curl/8.0\n" in all_text
    assert "referer: \n" in all_text

    all_json = client.get("/checkip/all.json", headers=headers).json()
    assert all_json["ip_addr"] == "198.51.100.20"
    assert all_json["user_agent"] == "curl/8.0"
    assert "referer" not in all_json
    assert "keep_alive" not in all_json


def test_checkip_html_in_browser(client: TestClient, monkeypatch):
    monkeypatch.setenv("XMS_TRUST_PROXY", "1")
    response = client.get(
        "/checkip",
        headers={
            "X-Forwarded-For": "198.51.100.20",
            "User-Agent": "Mozilla/5.0",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert 'id="info_table"' in response.text
    assert 'id="ip_address"' in response.text
    assert "What Is My IP Address?" in response.text
    assert "198.51.100.20" in response.text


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
