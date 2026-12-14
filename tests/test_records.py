from __future__ import annotations

from xms_dns.records import normalize_record_value


def test_normalize_cname_appends_trailing_dot() -> None:
    assert normalize_record_value("CNAME", "ingress-1.example.tld") == "ingress-1.example.tld."
    assert normalize_record_value("cname", " ingress-1.example.tld ") == "ingress-1.example.tld."


def test_normalize_cname_keeps_trailing_dot() -> None:
    assert normalize_record_value("CNAME", "ingress-1.example.tld.") == "ingress-1.example.tld."


def test_normalize_other_types_unchanged() -> None:
    assert normalize_record_value("A", "203.0.113.10") == "203.0.113.10"
    assert normalize_record_value("TXT", "v=spf1 ~all") == "v=spf1 ~all"
    assert normalize_record_value("AAAA", "2001:db8::1") == "2001:db8::1"
