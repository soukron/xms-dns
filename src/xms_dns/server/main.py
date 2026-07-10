from __future__ import annotations

import os


def main() -> int:
    import uvicorn

    from xms_dns.server.app import app

    host = os.environ.get("XMS_SERVER_HOST", "127.0.0.1")
    port = int(os.environ.get("XMS_SERVER_PORT", "8080"))
    uvicorn.run(app, host=host, port=port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
