"""单进程 Web 服务入口。反向代理负责 TLS 及来源转发。"""

import argparse
import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI

from . import identity
from .store import database, require


def create_app(config: dict) -> FastAPI:
    from . import energy, events, governance, history, monitor, policies, project, publication, runtime, stream

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state = app.state
        state.config = config
        state.lock = asyncio.Lock()
        state.history = {}
        state.monitors = {}
        origin = urlsplit(config["origin"])
        require(origin.scheme == "https" and origin.netloc and not origin.path)
        dirs = [Path(config[k + "_dir"]).resolve() for k in
                ("work", "audit", "business", "artifact", "backup", "staging")]
        require(all(a != b and a not in b.parents and b not in a.parents
                    for i, a in enumerate(dirs) for b in dirs[i+1:]))
        for path in dirs:
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        state.secret = Path(config["identity_secret_ref"]).read_bytes().strip()
        require(len(state.secret) >= 32)
        state.db = database(dirs[1], "management")
        state.business = database(dirs[2], "business")
        state.business.execute(
            "CREATE TABLE IF NOT EXISTS history_export(id TEXT PRIMARY KEY,farm TEXT NOT NULL,"
            "owner TEXT NOT NULL,snapshot TEXT NOT NULL,samples BLOB,created INTEGER NOT NULL,report BLOB) STRICT")
        state.business.execute(
            "CREATE TABLE IF NOT EXISTS monitor_sample(farm TEXT,device TEXT,at INTEGER,version TEXT,"
            "signals BLOB NOT NULL,roles BLOB NOT NULL,PRIMARY KEY(farm,device,at)) STRICT")
        workers = []
        try:
            identity.initialize(state.db, os.environ.pop("WINDHUB_INITIAL_PASSWORD", ""))
            state.project = project.Workspace(config)
            workers = [asyncio.create_task(monitor.monitor(state, farm, settings))
                       for farm, settings in config.get("monitoring", {}).items()]
            yield
        finally:
            for worker in workers:
                worker.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            state.db.close()
            state.business.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    for module in (identity, governance, project, policies, energy, runtime, history, publication, stream, events, monitor):
        app.include_router(module.router, prefix="/api/v1")

    return app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    config = json.loads(args.config.read_bytes())
    uvicorn.run(create_app(config), host=config.get("host", "127.0.0.1"),
                port=config.get("port", 8080), limit_concurrency=config.get("max_inflight", 64),
                access_log=False)


if __name__ == "__main__":
    main()
