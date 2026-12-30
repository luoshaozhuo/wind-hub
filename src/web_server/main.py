"""单进程 Web 服务入口。反向代理负责 TLS 及来源转发。"""

import argparse
import json
import os
from pathlib import Path

import uvicorn

from core.infrastructure.record_runtime import producing
from web_server.bootstrap import create_app


@producing("web-server")
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    config = json.loads(args.config.read_bytes())
    uvicorn.run(
        create_app(config),
        host=config.get("host", "127.0.0.1"),
        port=config.get("port", 8080),
        limit_concurrency=config.get("max_inflight", 64),
        access_log=False,
    )


if __name__ == "__main__":
    main()
