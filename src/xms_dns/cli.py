"""Command-line interface for xms-dns."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from typing import Any, Sequence

import yaml

from xms_dns.client import XmsClient
from xms_dns.config import load_config
from xms_dns.credentials import resolve_config, resolve_login_credentials
from xms_dns.exceptions import XmsError
from xms_dns.records import DnsRecord, DomainInfo, parse_ipv4
from xms_dns.version import get_version

OUTPUT_FORMATS = ("table", "csv", "json", "yaml")
DEFAULT_OUTPUT = "table"

RECORD_COLUMNS = ("host", "type", "value", "reg_id")
RECORD_DETAIL_COLUMNS = ("action", *RECORD_COLUMNS, "domain", "fqdn")
DOMAIN_COLUMNS = ("domain", "modality", "nic_renewal", "status")
DELETE_COLUMNS = ("action", "domain", "host", "type")
LOGIN_COLUMNS = ("action", "base_url", "login")
WHOAMI_COLUMNS = ("xms_base_url", "xms_login", "session_valid")
DDCLIENT_COLUMNS = ("action", "fqdn", "ip", "record", "changed")

DEFAULT_CHECKIP_URL = "https://ifconfig.me/ip"


def _record_to_dict(record: DnsRecord) -> dict[str, str]:
    return {
        "host": record.host,
        "type": record.type,
        "value": record.value,
        "reg_id": record.reg_id,
        "domain": record.domain,
        "fqdn": record.fqdn,
    }


def format_table(rows: Sequence[dict[str, str]], columns: Sequence[str]) -> str:
    if not columns:
        return ""

    widths = {
        column: len(column)
        for column in columns
    }
    for row in rows:
        for column in columns:
            widths[column] = max(widths[column], len(str(row.get(column, ""))))

    def render_row(cells: Sequence[str]) -> str:
        return "  ".join(
            str(cell).ljust(widths[column])
            for cell, column in zip(cells, columns)
        )

    lines = [
        render_row(columns),
        render_row("-" * widths[column] for column in columns),
    ]
    for row in rows:
        lines.append(render_row(str(row.get(column, "")) for column in columns))
    return "\n".join(lines) + "\n"


def format_csv(rows: Sequence[dict[str, str]], columns: Sequence[str]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(columns), extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def format_output(data: Any, output_format: str) -> str:
    if output_format == "json":
        return json.dumps(data, indent=2) + "\n"
    if output_format == "yaml":
        return yaml.dump(
            data,
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False,
        )
    raise ValueError(f"unsupported structured output format: {output_format}")


def _emit_rows(
    rows: Sequence[dict[str, str]],
    columns: Sequence[str],
    output_format: str,
) -> None:
    if output_format == "table":
        print(format_table(rows, columns), end="")
        return
    if output_format == "csv":
        print(format_csv(rows, columns), end="")
        return
    if output_format in {"json", "yaml"}:
        payload: Any = rows[0] if len(rows) == 1 else list(rows)
        print(format_output(payload, output_format), end="")
        return
    raise ValueError(f"unsupported output format: {output_format}")


def print_records(records: list[DnsRecord], output_format: str) -> None:
    rows = [_record_to_dict(record) for record in records]
    if output_format in {"json", "yaml"}:
        print(format_output(rows, output_format), end="")
        return
    _emit_rows(rows, RECORD_COLUMNS, output_format)


def _domain_to_dict(domain: DomainInfo) -> dict[str, str]:
    return {
        "domain": domain.domain,
        "modality": domain.modality,
        "nic_renewal": domain.nic_renewal,
        "status": domain.status,
    }


def print_domains(domains: list[DomainInfo], output_format: str) -> None:
    rows = [_domain_to_dict(domain) for domain in domains]
    if output_format in {"json", "yaml"}:
        print(format_output(rows, output_format), end="")
        return
    _emit_rows(rows, DOMAIN_COLUMNS, output_format)


def print_record_action(action: str, record: DnsRecord, output_format: str) -> None:
    row = {"action": action, **_record_to_dict(record)}
    if output_format in {"json", "yaml"}:
        print(format_output(row, output_format), end="")
        return
    _emit_rows([row], RECORD_DETAIL_COLUMNS, output_format)


def print_delete(domain: str, host: str, rtype: str, output_format: str) -> None:
    row = {
        "action": "deleted",
        "domain": domain,
        "host": host,
        "type": rtype.upper(),
    }
    if output_format in {"json", "yaml"}:
        print(format_output(row, output_format), end="")
        return
    _emit_rows([row], DELETE_COLUMNS, output_format)


def print_login(base_url: str, login: str, output_format: str) -> None:
    row = {
        "action": "logged_in",
        "base_url": base_url,
        "login": login,
    }
    if output_format in {"json", "yaml"}:
        print(format_output(row, output_format), end="")
        return
    _emit_rows([row], LOGIN_COLUMNS, output_format)


def print_version(version: str, output_format: str) -> None:
    if output_format == "table":
        print(version)
        return
    print(format_output({"version": version}, output_format), end="")


def print_whoami(
    base_url: str,
    login: str,
    session_valid: bool,
    output_format: str,
) -> None:
    row = {
        "xms_base_url": base_url,
        "xms_login": login,
        "session_valid": "yes" if session_valid else "no",
    }
    if output_format in {"json", "yaml"}:
        print(format_output(row, output_format), end="")
        return
    _emit_rows([row], WHOAMI_COLUMNS, output_format)


def split_fqdn(fqdn: str) -> tuple[str, str]:
    """Split ``host.example.tld`` into host ``host`` and domain ``example.tld``.

    The trailing dot of a fully-qualified name is optional.
    """
    parts = fqdn.strip().rstrip(".").split(".")
    if len(parts) < 2:
        raise ValueError(f"not a fully-qualified domain name: {fqdn}")
    if len(parts) == 2:
        return parts[0], parts[1]
    return ".".join(parts[:-2]), ".".join(parts[-2:])


def fetch_external_ip(checkip_url: str, timeout: float = 15.0) -> str:
    """Fetch the public IPv4 from a checkip endpoint (plain text body)."""
    import httpx

    response = httpx.get(
        checkip_url,
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": "xms-dns-ddclient/1.0"},
    )
    response.raise_for_status()
    return parse_ipv4(response.text)


def cmd_ddclient(args: argparse.Namespace) -> int:
    """Update an A record to the current external IP (idempotent)."""
    fqdn = args.fqdn
    host, domain = split_fqdn(fqdn)
    checkip_url = os.environ.get("XMS_DDNS_CHECKIP_URL", DEFAULT_CHECKIP_URL)

    ip = fetch_external_ip(checkip_url)

    # Same auth flow as the rest of the commands: cached session (xms-dns login).
    with XmsClient.from_env(**_client_options(args)) as client:
        # dyndns2-style: compare before upsert to avoid delete+create when unchanged
        existing = client._find_record(domain, host, "A", required=False)
        changed = existing is None or existing.value != ip
        if not changed:
            action = "unchanged"
            record = existing
        else:
            record = client.upsert_record(domain, host, "A", ip)
            action = "updated" if existing is not None else "created"
        print_ddclient(action, fqdn, ip, record, changed, args.output)
    return 0


def print_ddclient(
    action: str,
    fqdn: str,
    ip: str,
    record: DnsRecord,
    changed: bool,
    output_format: str,
) -> None:
    row = {
        "action": action,
        "fqdn": fqdn,
        "ip": ip,
        "record": f"{record.host} {record.type} {record.value}",
        "changed": "yes" if changed else "no",
    }
    if output_format in {"json", "yaml"}:
        print(format_output(row, output_format), end="")
        return
    _emit_rows([row], DDCLIENT_COLUMNS, output_format)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage DNS records via XMS panel")
    parser.add_argument(
        "-o",
        "--output",
        choices=OUTPUT_FORMATS,
        default=DEFAULT_OUTPUT,
        help="Output format (default: table)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Log HTTP requests to stderr",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Log HTTP requests and responses to stderr",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("login", help="Authenticate and save session to auth cache")
    sub.add_parser("version", help="Show installed package version")
    sub.add_parser("whoami", help="Show loaded config and cached session status")
    sub.add_parser("domains", help="List account domains")

    list_parser = sub.add_parser("list", help="List DNS records for a domain")
    list_parser.add_argument("domain", help="Domain name, e.g. example.tld")
    list_parser.add_argument("--type", help="Filter by record type")

    create_parser = sub.add_parser("create", help="Create a DNS record")
    create_parser.add_argument("domain")
    create_parser.add_argument("host", help="Record host (@ for apex)")
    create_parser.add_argument("type", help="Record type, e.g. A")
    create_parser.add_argument("value", help="Record value")

    delete_parser = sub.add_parser("delete", help="Delete a DNS record")
    delete_parser.add_argument("domain")
    delete_parser.add_argument("host")
    delete_parser.add_argument("type")

    upsert_parser = sub.add_parser("upsert", help="Create or update a DNS record")
    upsert_parser.add_argument("domain")
    upsert_parser.add_argument("host")
    upsert_parser.add_argument("type")
    upsert_parser.add_argument("value")

    ddclient_parser = sub.add_parser(
        "ddclient",
        help="Update an A record to the current external IP (dyndns-style)",
    )
    ddclient_parser.add_argument(
        "fqdn",
        help="Fully-qualified domain name, e.g. host.example.tld",
    )

    return parser


def _client_options(args: argparse.Namespace) -> dict:
    return {
        "verbose": args.verbose,
        "debug": args.debug,
    }


def cmd_login(args: argparse.Namespace) -> int:
    base_url, login, password = resolve_login_credentials()
    with XmsClient(
        base_url=base_url,
        login=login,
        password=password,
        **_client_options(args),
    ) as client:
        client.authenticate()
    print_login(base_url, login, args.output)
    return 0


def cmd_version(args: argparse.Namespace) -> int:
    print_version(get_version(), args.output)
    return 0


def cmd_whoami(args: argparse.Namespace) -> int:
    config_base_url, config_login = resolve_config()
    with XmsClient.from_env(**_client_options(args)) as client:
        login = config_login or client.login
        session_valid = client.validate_cached_session()
        print_whoami(client.base_url or config_base_url, login, session_valid, args.output)
    return 0


def main(argv: list[str] | None = None) -> int:
    load_config()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "login":
        try:
            return cmd_login(args)
        except XmsError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

    if args.command == "version":
        return cmd_version(args)

    if args.command == "whoami":
        try:
            return cmd_whoami(args)
        except XmsError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

    if args.command == "ddclient":
        try:
            return cmd_ddclient(args)
        except (XmsError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

    try:
        with XmsClient.from_env(**_client_options(args)) as client:
            if args.command == "domains":
                print_domains(client.list_domains(), args.output)
                return 0

            if args.command == "list":
                records = client.list_records(args.domain)
                if args.type:
                    records = [r for r in records if r.type == args.type.upper()]
                print_records(records, args.output)
                return 0

            if args.command == "create":
                record = client.create_record(args.domain, args.host, args.type, args.value)
                print_record_action("created", record, args.output)
                return 0

            if args.command == "delete":
                client.delete_record(args.domain, args.host, args.type)
                print_delete(args.domain, args.host, args.type, args.output)
                return 0

            if args.command == "upsert":
                record = client.upsert_record(args.domain, args.host, args.type, args.value)
                print_record_action("upserted", record, args.output)
                return 0

    except XmsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    parser.error(f"unknown command: {args.command}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
