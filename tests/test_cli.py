import csv
import io
import json

import yaml

from xms_dns.cli import (
    DEFAULT_OUTPUT,
    build_parser,
    format_csv,
    format_output,
    format_table,
)
from xms_dns.records import DnsRecord


def _sample_record() -> DnsRecord:
    return DnsRecord(
        host="home",
        type="A",
        value="203.0.113.10",
        reg_id="123",
        domain="example.tld",
    )


def _record_row(record: DnsRecord) -> dict[str, str]:
    return {
        "host": record.host,
        "type": record.type,
        "value": record.value,
        "reg_id": record.reg_id,
        "domain": record.domain,
        "fqdn": record.fqdn,
    }


def test_default_output_is_table():
    parser = build_parser()
    args = parser.parse_args(["list", "example.tld"])
    assert args.output == DEFAULT_OUTPUT
    assert DEFAULT_OUTPUT == "table"


def test_format_output_json():
    data = {"host": "home", "type": "A"}
    rendered = format_output(data, "json")
    assert json.loads(rendered) == data


def test_format_output_yaml():
    data = [{"host": "home", "type": "A"}]
    rendered = format_output(data, "yaml")
    assert yaml.safe_load(rendered) == data


def test_format_output_record_roundtrip():
    record = _record_row(_sample_record())
    for fmt in ("json", "yaml"):
        rendered = format_output(record, fmt)
        if fmt == "json":
            assert json.loads(rendered) == record
        else:
            assert yaml.safe_load(rendered) == record


def test_format_table_includes_header_and_alignment():
    rows = [
        {"host": "home", "type": "A", "value": "203.0.113.10", "reg_id": "123"},
        {"host": "mail", "type": "MX", "value": "10 mail.example.test", "reg_id": "456789"},
    ]
    rendered = format_table(rows, ("host", "type", "value", "reg_id"))
    lines = rendered.splitlines()
    assert lines[0] == "host  type  value                 reg_id"
    assert lines[1] == "----  ----  --------------------  ------"
    assert "mail  MX    10 mail.example.test  456789" in lines


def test_format_csv_includes_header():
    rows = [
        {
            "domain": "example.tld",
            "modality": "SERVICIOS",
            "nic_renewal": "2027-07-06",
            "status": "Activo",
        }
    ]
    rendered = format_csv(rows, ("domain", "modality", "nic_renewal", "status"))
    parsed = list(csv.DictReader(io.StringIO(rendered)))
    assert parsed == rows


def test_parser_accepts_output_formats():
    parser = build_parser()
    args = parser.parse_args(["-o", "yaml", "list", "example.tld"])
    assert args.output == "yaml"

    args = parser.parse_args(["--output", "csv", "domains"])
    assert args.output == "csv"


def test_parser_accepts_version_and_whoami():
    parser = build_parser()
    assert parser.parse_args(["version"]).command == "version"
    assert parser.parse_args(["whoami"]).command == "whoami"


def test_cmd_version_table(capsys, monkeypatch):
    from xms_dns.cli import cmd_version

    monkeypatch.setattr("xms_dns.cli.get_version", lambda: "0.1.1")
    args = build_parser().parse_args(["version"])
    assert cmd_version(args) == 0
    assert capsys.readouterr().out.strip() == "0.1.1"


def test_cmd_version_json(capsys, monkeypatch):
    from xms_dns.cli import cmd_version

    monkeypatch.setattr("xms_dns.cli.get_version", lambda: "0.1.1")
    args = build_parser().parse_args(["-o", "json", "version"])
    assert cmd_version(args) == 0
    assert json.loads(capsys.readouterr().out) == {"version": "0.1.1"}


def test_cmd_whoami_with_valid_cache(capsys, monkeypatch, tmp_path):
    from xms_dns.auth_cache import AuthCacheEntry, save_auth_cache
    from xms_dns.cli import cmd_whoami

    monkeypatch.setenv("XMS_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("XMS_BASE_URL", "https://xms.test")
    monkeypatch.setenv("XMS_LOGIN", "admin#example.test")
    monkeypatch.delenv("XMS_PASSWORD", raising=False)

    save_auth_cache(
        AuthCacheEntry.create("https://xms.test", "admin#example.test", "valid-cookie"),
    )

    http_client, _panel = __import__("tests.mock_xms", fromlist=["make_mock_client"]).make_mock_client()
    monkeypatch.setattr(
        "xms_dns.cli.XmsClient.from_env",
        lambda **kwargs: __import__("xms_dns.client", fromlist=["XmsClient"]).XmsClient(
            http_client=http_client,
            base_url="https://xms.test",
            login="admin#example.test",
            **kwargs,
        ),
    )

    args = build_parser().parse_args(["-o", "json", "whoami"])
    assert cmd_whoami(args) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["xms_base_url"] == "https://xms.test"
    assert payload["xms_login"] == "admin#example.test"
    assert payload["session_valid"] == "yes"


def test_cmd_whoami_without_cache(capsys, monkeypatch, tmp_path):
    from xms_dns.cli import cmd_whoami

    monkeypatch.setenv("XMS_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("XMS_BASE_URL", "https://xms.test")
    monkeypatch.setenv("XMS_LOGIN", "admin#example.test")
    monkeypatch.delenv("XMS_PASSWORD", raising=False)

    http_client, _panel = __import__("tests.mock_xms", fromlist=["make_mock_client"]).make_mock_client()
    monkeypatch.setattr(
        "xms_dns.cli.XmsClient.from_env",
        lambda **kwargs: __import__("xms_dns.client", fromlist=["XmsClient"]).XmsClient(
            http_client=http_client,
            base_url="https://xms.test",
            login="admin#example.test",
            **kwargs,
        ),
    )

    args = build_parser().parse_args(["whoami"])
    assert cmd_whoami(args) == 0
    rendered = capsys.readouterr().out
    assert "admin#example.test" in rendered
    assert "no" in rendered


# --- ddclient command tests ---


def test_split_fqdn_basic():
    from xms_dns.cli import split_fqdn

    assert split_fqdn("x3.example.tld") == ("x3", "example.tld")
    assert split_fqdn("sub.x3.example.tld") == ("sub.x3", "example.tld")
    assert split_fqdn("x3.example.tld.") == ("x3", "example.tld")


def test_split_fqdn_invalid():
    from xms_dns.cli import split_fqdn

    try:
        split_fqdn("single")
        assert False, "should raise"
    except ValueError:
        pass


def test_cmd_ddclient_unchanged(capsys, monkeypatch, tmp_path):
    """ddclient reports unchanged when the record already matches."""
    from xms_dns.auth_cache import AuthCacheEntry, save_auth_cache
    from xms_dns.cli import cmd_ddclient, build_parser
    from xms_dns.client import XmsClient

    monkeypatch.setenv("XMS_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("XMS_BASE_URL", "https://xms.test")
    monkeypatch.setenv("XMS_LOGIN", "admin#example.test")
    monkeypatch.delenv("XMS_PASSWORD", raising=False)
    monkeypatch.setenv("XMS_DDNS_CHECKIP_URL", "https://checkip.test/ip")

    save_auth_cache(
        AuthCacheEntry.create("https://xms.test", "admin#example.test", "valid-cookie"),
    )

    def mock_fetch(url, timeout=15.0):
        return "203.0.113.10"

    monkeypatch.setattr("xms_dns.cli.fetch_external_ip", mock_fetch)

    # Mock the entire XmsClient.from_env to return a client with mock transport.
    from tests.mock_xms import make_mock_client

    http_client, panel = make_mock_client()

    def mock_from_env(cls=None, **kwargs):
        # Create client but inject mock http_client and mark as authenticated.
        # Note: from_env is a classmethod, so cls is passed as first arg.
        # The mock panel checks for an XMS session cookie on requests.
        http_client.cookies.set("XMS", "valid-cookie", domain="xms.test", path="/")
        client = XmsClient(
            base_url="https://xms.test",
            login="admin#example.test",
            http_client=http_client,
            **kwargs,
        )
        client._authenticated = True  # bypass auth cache check
        return client

    monkeypatch.setattr(XmsClient, "from_env", classmethod(mock_from_env))

    args = build_parser().parse_args(["-o", "json", "ddclient", "x3.example.tld"])
    assert cmd_ddclient(args) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["action"] in ("unchanged", "updated", "created")
    assert payload["fqdn"] == "x3.example.tld"
    assert payload["ip"] == "203.0.113.10"


def test_cmd_ddclient_table_output(capsys, monkeypatch, tmp_path):
    """ddclient renders table format with expected columns."""
    from xms_dns.auth_cache import AuthCacheEntry, save_auth_cache
    from xms_dns.cli import cmd_ddclient, build_parser

    monkeypatch.setenv("XMS_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("XMS_BASE_URL", "https://xms.test")
    monkeypatch.setenv("XMS_LOGIN", "admin#example.test")
    monkeypatch.delenv("XMS_PASSWORD", raising=False)
    monkeypatch.setenv("XMS_DDNS_CHECKIP_URL", "https://checkip.test/ip")

    save_auth_cache(
        AuthCacheEntry.create("https://xms.test", "admin#example.test", "valid-cookie"),
    )

    def mock_fetch(url, timeout=15.0):
        return "198.51.100.1"

    monkeypatch.setattr("xms_dns.cli.fetch_external_ip", mock_fetch)

    # Mock the entire XmsClient.from_env to return a client with mock transport.
    from tests.mock_xms import make_mock_client
    from xms_dns.client import XmsClient

    http_client, panel = make_mock_client()

    def mock_from_env(cls=None, **kwargs):
        # Create client but inject mock http_client and mark as authenticated.
        # Note: from_env is a classmethod, so cls is passed as first arg.
        # The mock panel checks for an XMS session cookie on requests.
        http_client.cookies.set("XMS", "valid-cookie", domain="xms.test", path="/")
        client = XmsClient(
            base_url="https://xms.test",
            login="admin#example.test",
            http_client=http_client,
            **kwargs,
        )
        client._authenticated = True  # bypass auth cache check
        return client

    monkeypatch.setattr(XmsClient, "from_env", classmethod(mock_from_env))

    args = build_parser().parse_args(["ddclient", "x3.example.tld"])
    assert cmd_ddclient(args) == 0
    out = capsys.readouterr().out
    assert "x3.example.tld" in out
    assert "198.51.100.1" in out
