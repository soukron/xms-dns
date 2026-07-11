from __future__ import annotations

import copy
import os


def main() -> int:
    import logging.config

    import uvicorn

    from xms_dns.server.app import app

    log_config = copy.deepcopy(uvicorn.config.LOGGING_CONFIG)
    log_config["loggers"]["uvicorn.access"]["level"] = "INFO"
    log_config["handlers"]["access"]["level"] = "INFO"

    host = os.environ.get("XMS_SERVER_HOST", "127.0.0.1")
    port = int(os.environ.get("XMS_SERVER_PORT", "8080"))
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
        access_log=False,
        log_config=log_config,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
