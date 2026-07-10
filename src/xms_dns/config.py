from __future__ import annotations

import os
from pathlib import Path

from xms_dns.paths import config_file

# Only non-secret settings belong in the config file.
CONFIG_KEYS = (
    "XMS_BASE_URL",
    "XMS_LOGIN",
)


def parse_config_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}

    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key not in CONFIG_KEYS:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


def load_config(config_path: Path | None = None) -> None:
    """Apply config file values only for keys not already set in the environment."""
    path = config_path or config_file()
    for key, value in parse_config_file(path).items():
        if key not in os.environ and value:
            os.environ[key] = value
