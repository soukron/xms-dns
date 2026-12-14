#!/usr/bin/env python3
"""Manual smoke test against the live XMS panel.

Requires explicit opt-in to avoid accidental hits to the real panel:
  XMS_LIVE=1 python scripts/smoke_test.py

Run `xms-dns login` first, or set XMS_PASSWORD for this script to log in.
"""

from __future__ import annotations

import os
import sys

from xms_dns import XmsClient
from xms_dns.config import load_config
from xms_dns.credentials import resolve_login_credentials

DOMAIN = os.environ.get("XMS_SMOKE_DOMAIN", "example.tld")
HOST = os.environ.get("XMS_SMOKE_HOST", "dyndns-test")
IP1 = os.environ.get("XMS_SMOKE_IP1", "1.2.3.4")
IP2 = os.environ.get("XMS_SMOKE_IP2", "5.6.7.8")


def main() -> int:
    load_config()

    if os.environ.get("XMS_LIVE") != "1":
        print(
            "Refusing to contact the live XMS panel.\n"
            "Run with: XMS_LIVE=1 python scripts/smoke_test.py",
            file=sys.stderr,
        )
        return 2

    print(f"Smoke test on {HOST}.{DOMAIN}")

    with XmsClient.from_env() as client:
        try:
            client.ensure_session()
        except Exception:
            base_url, login, password = resolve_login_credentials()
            client.base_url = base_url.rstrip("/")
            client.login = login
            client.password = password
            client._client.base_url = base_url.rstrip("/")
            client.authenticate()

        domains = client.list_domains()
        print(f"domains ({len(domains)}): {', '.join(item.domain for item in domains[:5])}...")
        assert any(item.domain == DOMAIN for item in domains), f"{DOMAIN} not in account"

        print(f"upsert {HOST} A -> {IP1}")
        record = client.upsert_record(DOMAIN, HOST, "A", IP1)
        print(f"  -> {record.host} {record.type} {record.value} ({record.reg_id})")

        print(f"upsert {HOST} A -> {IP2} (delete+create)")
        record = client.upsert_record(DOMAIN, HOST, "A", IP2)
        print(f"  -> {record.host} {record.type} {record.value} ({record.reg_id})")

        print(f"upsert {HOST} A -> {IP2} (no-op)")
        record = client.upsert_record(DOMAIN, HOST, "A", IP2)
        assert record.value == IP2

        print(f"delete {HOST} A")
        client.delete_record(DOMAIN, HOST, "A")
        print("done")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"smoke test failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
