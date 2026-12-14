from pathlib import Path

import pytest

from xms_dns._parsers import parse_domain_list, parse_zone_records

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def zone_html() -> str:
    return (FIXTURES / "zone-example.html").read_text()


@pytest.fixture
def dashboard_html() -> str:
    return (FIXTURES / "dashboard.html").read_text()


def test_parse_domain_list(dashboard_html: str) -> None:
    domains = parse_domain_list(dashboard_html)
    assert len(domains) >= 2
    assert domains == sorted(domains, key=lambda item: item.domain.lower())

    example = next(item for item in domains if item.domain == "example.tld")
    assert example.modality == "SERVICIOS"
    assert example.nic_renewal == "2027-07-06"
    assert example.status == "Activo"

    smlk = next(item for item in domains if item.domain == "smlk.es")
    assert smlk.modality == "DNS"
    assert smlk.status == "Activo"


def test_parse_zone_records(zone_html: str) -> None:
    records = parse_zone_records(zone_html, "example.tld")
    assert len(records) >= 40

    apex_a = [r for r in records if r.host == "@" and r.type == "A"]
    assert len(apex_a) == 1
    assert apex_a[0].reg_id == "335617"

    home_watcher = next(r for r in records if r.host == "home-watcher")
    assert home_watcher.type == "CNAME"
    assert home_watcher.value == "ip5.example.tld."
    assert home_watcher.reg_id == "420299"


def test_parse_zone_records_all_have_reg_id(zone_html: str) -> None:
    records = parse_zone_records(zone_html, "example.tld")
    assert all(record.reg_id for record in records)
