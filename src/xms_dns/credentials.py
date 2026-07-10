from __future__ import annotations

import os
import sys
from getpass import getpass

from xms_dns.client import DEFAULT_BASE_URL
from xms_dns.config import config_file, parse_config_file
from xms_dns.exceptions import AuthError

CONFIG_KEYS = ("XMS_BASE_URL", "XMS_LOGIN")


def _file_values() -> dict[str, str]:
    return parse_config_file(config_file())


def resolve_setting(key: str, label: str, default: str = "") -> str:
    """Resolve a setting from env, then config file, then interactive prompt."""
    value = os.environ.get(key, "").strip()
    if value:
        return value

    file_value = _file_values().get(key, "").strip()
    if file_value:
        return file_value

    if sys.stdin.isatty():
        prompt = label
        if default:
            prompt += f" [{default}]"
        prompt += ": "
        entered = input(prompt).strip()
        return entered or default

    if default:
        return default
    raise AuthError(f"{key} is required (set env, config, or run interactively)")


def resolve_password() -> str:
    """Password only from env or interactive prompt — never from config file."""
    value = os.environ.get("XMS_PASSWORD", "").strip()
    if value:
        return value
    if sys.stdin.isatty():
        return getpass("Password: ")
    raise AuthError("XMS_PASSWORD is required (set env or run interactively)")


def resolve_login_credentials() -> tuple[str, str, str]:
    base_url = resolve_setting("XMS_BASE_URL", "XMS URL", DEFAULT_BASE_URL)
    login = resolve_setting("XMS_LOGIN", "Login")
    password = resolve_password()
    return base_url, login, password


def resolve_config() -> tuple[str, str]:
    """Resolve non-secret settings already loaded from env and config file."""
    file_values = _file_values()
    base_url = (
        os.environ.get("XMS_BASE_URL", "").strip()
        or file_values.get("XMS_BASE_URL", "").strip()
        or DEFAULT_BASE_URL
    ).rstrip("/")
    login = os.environ.get("XMS_LOGIN", "").strip() or file_values.get("XMS_LOGIN", "").strip()
    return base_url, login
