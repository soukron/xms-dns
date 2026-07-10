from __future__ import annotations


def get_version() -> str:
    try:
        from xms_dns._version import __version__

        return __version__
    except ImportError:
        pass

    try:
        from importlib.metadata import version

        return version("xms-dns")
    except Exception:
        return "unknown"
