from __future__ import annotations

import os
from pathlib import Path


def config_dir() -> Path:
    return Path(os.environ.get("XMS_CONFIG_DIR", Path.home() / ".config" / "xms-dns"))


def cache_dir() -> Path:
    return Path(os.environ.get("XMS_CACHE_DIR", Path.home() / ".cache" / "xms-dns"))


def config_file() -> Path:
    return config_dir() / "config"


def auth_cache_file() -> Path:
    return cache_dir() / "auth.cache"


def server_cache_dir() -> Path:
    return cache_dir() / "server"
