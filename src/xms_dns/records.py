from __future__ import annotations

from dataclasses import dataclass

import ipaddress


class InvalidHostnameError(ValueError):
    """Raised when an FQDN cannot be parsed."""


SUPPORTED_RECORD_TYPES = frozenset({"A", "AAAA", "TXT"})


def normalize_record_type(value: str | None) -> str:
    if not value:
        return "A"
    rtype = value.strip().upper()
    if rtype not in SUPPORTED_RECORD_TYPES:
        raise InvalidHostnameError(f"Unsupported record type: {value}")
    return rtype


def normalize_record_value(rtype: str, value: str) -> str:
    """Normalize record values before create/upsert.

    CNAME targets must be absolute FQDNs ending with a trailing dot.
    If the caller omits it, append one; if already present, leave as-is.
    """
    normalized = value.strip()
    if rtype.strip().upper() == "CNAME" and normalized and not normalized.endswith("."):
        return f"{normalized}."
    return normalized


def parse_ipv4(value: str | None) -> str:
    if not value:
        raise InvalidHostnameError("Missing IP address")
    try:
        return str(ipaddress.IPv4Address(value.strip()))
    except ipaddress.AddressValueError as exc:
        raise InvalidHostnameError("Invalid IP address") from exc


def parse_ipv6(value: str | None) -> str:
    if not value:
        raise InvalidHostnameError("Missing IP address")
    try:
        return str(ipaddress.IPv6Address(value.strip()))
    except ipaddress.AddressValueError as exc:
        raise InvalidHostnameError("Invalid IP address") from exc


def parse_txt(value: str | None) -> str:
    if value is None or not value.strip():
        raise InvalidHostnameError("Missing TXT value")
    return value.strip()


def detect_record_type_from_ip(value: str) -> str:
    try:
        ipaddress.IPv6Address(value.strip())
        return "AAAA"
    except ipaddress.AddressValueError:
        pass
    try:
        ipaddress.IPv4Address(value.strip())
        return "A"
    except ipaddress.AddressValueError as exc:
        raise InvalidHostnameError("Invalid IP address") from exc


def parse_fqdn(fqdn: str) -> tuple[str, str]:
    """Split an FQDN into XMS (domain, host) parts."""
    normalized = fqdn.strip().lower().rstrip(".")
    if not normalized or " " in normalized or "/" in normalized:
        raise InvalidHostnameError("Invalid hostname")

    parts = normalized.split(".")
    if len(parts) < 2:
        raise InvalidHostnameError("Invalid hostname")

    domain = ".".join(parts[-2:])
    host_parts = parts[:-2]
    if not host_parts:
        return domain, "@"
    return domain, ".".join(host_parts)


@dataclass(frozen=True)
class DomainInfo:
    domain: str
    modality: str = ""
    nic_renewal: str = ""
    status: str = ""


@dataclass(frozen=True)
class DnsRecord:
    host: str
    type: str
    value: str
    reg_id: str
    domain: str

    @property
    def fqdn(self) -> str:
        if self.host in ("@", ""):
            return self.domain
        return f"{self.host}.{self.domain}"
