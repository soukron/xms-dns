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
        domain="gmbros.net",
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
    args = parser.parse_args(["list", "gmbros.net"])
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
            "domain": "gmbros.net",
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
    args = parser.parse_args(["-o", "yaml", "list", "gmbros.net"])
    assert args.output == "yaml"

    args = parser.parse_args(["--output", "csv", "domains"])
    assert args.output == "csv"
