from __future__ import annotations

import hashlib
import json
import os
import threading
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from xms_dns.paths import auth_cache_file, server_cache_dir

_login_locks: dict[str, threading.Lock] = {}
_login_locks_guard = threading.Lock()


@dataclass
class AuthCacheEntry:
    base_url: str
    login: str
    cookie_value: str
    saved_at: str

    @classmethod
    def create(cls, base_url: str, login: str, cookie_value: str) -> AuthCacheEntry:
        return cls(
            base_url=base_url,
            login=login,
            cookie_value=cookie_value,
            saved_at=datetime.now(timezone.utc).isoformat(),
        )


def server_auth_cache_key(base_url: str, login: str) -> str:
    payload = f"{base_url.rstrip('/')}\0{login}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def server_auth_cache_file(base_url: str, login: str) -> Path:
    return server_cache_dir() / f"{server_auth_cache_key(base_url, login)}.cache"


@contextmanager
def server_login_lock(base_url: str, login: str):
    key = server_auth_cache_key(base_url, login)
    with _login_locks_guard:
        lock = _login_locks.setdefault(key, threading.Lock())
    lock.acquire()
    try:
        yield
    finally:
        lock.release()


def load_auth_cache(
    cache_file: Path | None = None,
    *,
    base_url: str,
    login: str | None,
) -> AuthCacheEntry | None:
    path = cache_file or auth_cache_file()
    if os.environ.get("XMS_NO_AUTH_CACHE") == "1":
        return None
    if not path.is_file():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        entry = AuthCacheEntry(**data)
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return None

    if entry.base_url.rstrip("/") != base_url.rstrip("/"):
        return None
    if login is not None and entry.login != login:
        return None
    if not entry.cookie_value:
        return None
    return entry


def save_auth_cache(
    entry: AuthCacheEntry,
    cache_file: Path | None = None,
) -> None:
    if os.environ.get("XMS_NO_AUTH_CACHE") == "1":
        return

    path = cache_file or auth_cache_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(entry), indent=2) + "\n", encoding="utf-8")
    path.chmod(0o600)


def clear_auth_cache(cache_file: Path | None = None) -> None:
    path = cache_file or auth_cache_file()
    if path.is_file():
        path.unlink()
