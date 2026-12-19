"""单进程 Web 服务入口。反向代理负责 TLS 及来源转发。"""

import argparse
import asyncio
import json
import os
import sqlite3
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles

from . import artifacts, identity, observations
from .store import database, now, require


def create_app(config: dict[str, Any]) -> FastAPI:
    from . import (
        analysis,
        deployment,
        energy,
        events,
        governance,
        history,
        monitor,
        operations,
        policies,
        project,
        publication,
        runtime,
        stream,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        state = app.state
        state.config = config
        state.lock = asyncio.Lock()
        state.history = {}
        state.monitors = {}
        state.energy_feeds = {}
        stopped = threading.Event()
        state.validation = {}
        state.last_deployment = {}
        origin = urlsplit(config["origin"])
        require(origin.scheme == "https" and origin.netloc and not origin.path)
        dirs = [
            Path(config[k + "_dir"]).resolve()
            for k in ("work", "audit", "business", "artifact", "backup", "staging")
        ]
        require(
            all(
                a != b and a not in b.parents and b not in a.parents
                for i, a in enumerate(dirs)
                for b in dirs[i + 1 :]
            )
        )
        for path in dirs:
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        state.secret = Path(config["identity_secret_ref"]).read_bytes().strip()
        require(len(state.secret) >= 32)
        state.db = database(dirs[1], "management")
        state.business = database(dirs[2], "business")
        state.business.execute(
            "CREATE TABLE IF NOT EXISTS history_export(id TEXT PRIMARY KEY,farm TEXT NOT NULL,"
            "owner TEXT NOT NULL,snapshot TEXT NOT NULL,samples "
            "BLOB,created INTEGER NOT NULL,report BLOB) STRICT"
        )
        state.business.execute(
            "CREATE TABLE IF NOT EXISTS monitor_sample(farm TEXT,device "
            "TEXT,at INTEGER,version TEXT,"
            "signals BLOB NOT NULL,roles BLOB NOT NULL,PRIMARY KEY(farm,device,at)) STRICT"
        )
        state.business.execute(
            "CREATE TABLE IF NOT EXISTS dataset(version TEXT,owner TEXT,farm TEXT,selection BLOB,"
            "data BLOB,expires INTEGER,PRIMARY KEY(version,owner)) STRICT"
        )
        with state.business as db:
            db.execute(
                "UPDATE analysis_job SET state='failed',ended_ms=? "
                "WHERE state IN ('pending','running')",
                (now(),),
            )
        state.db.execute(
            "CREATE TABLE IF NOT EXISTS diagnostic(id TEXT PRIMARY KEY,farm TEXT,owner TEXT,"
            "expires INTEGER,data BLOB NOT NULL) STRICT"
        )
        state.db.execute(
            "CREATE TABLE IF NOT EXISTS control_draft(farm TEXT,base "
            "TEXT,revision INTEGER,groups_json BLOB,"
            "actor TEXT,op TEXT,PRIMARY KEY(farm,base)) STRICT"
        )
        require(
            1 <= config.get("queue_limit", 16) <= 1024
            and 1 <= config.get("compute_workers", 2) <= 16
        )
        state.queue = asyncio.Queue(maxsize=config.get("queue_limit", 16))
        workers = []
        try:
            password = os.environ.pop("WINDHUB_INITIAL_PASSWORD", "")
            if (
                config.get("initial_password_ref")
                and not state.db.execute("SELECT 1 FROM account").fetchone()
            ):
                password = Path(config["initial_password_ref"]).read_text().rstrip("\r\n")
            identity.initialize(state.db, password)
            del password
            state.project = project.Workspace(config, state.db)
            for farm, settings in config.get("monitoring", {}).items():
                if not settings.get("farm_statistics"):
                    continue
                managed = [t for t in config["bindings"][farm] if t["service"] == "energy_manager"]
                require(len(managed) == 1 and settings.get("station_device"), 412)
                threading.Thread(
                    target=stream.farm_feed, args=(state, farm, managed[0], stopped), daemon=True
                ).start()
            workers = [
                asyncio.create_task(monitor.monitor(state, farm, settings))
                for farm, settings in config.get("monitoring", {}).items()
            ]
            workers.append(asyncio.create_task(artifacts.cleanup(state)))
            workers.extend(
                asyncio.create_task(observations.watch(state, farm))
                for farm in config.get("monitoring", {})
            )
            workers.extend(
                asyncio.create_task(analysis.worker(state))
                for _ in range(config.get("compute_workers", 2))
            )
            yield
        finally:
            stopped.set()
            for worker in workers:
                worker.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            state.db.close()
            state.business.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    for module in (
        identity,
        governance,
        project,
        policies,
        energy,
        runtime,
        history,
        publication,
        stream,
        events,
        monitor,
        analysis,
        deployment,
        operations,
    ):
        app.include_router(module.router, prefix="/api/v1")

    @app.get("/health/live")
    async def live() -> Response:
        return Response(status_code=200)

    @app.get("/health/ready")
    def ready() -> Response:
        if not hasattr(app.state, "project"):
            return Response(status_code=503)
        # 独立读取已提交状态，避免下游 RPC 或部署持锁期间误报管理服务失联。
        path = Path(config["audit_dir"]).resolve() / "management.sqlite3"
        try:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
                admin = db.execute("SELECT enabled FROM account WHERE id='admin'").fetchone()
                db.execute("SELECT seq FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
        except sqlite3.Error:
            return Response(status_code=503)
        return Response(status_code=200 if admin == (1,) else 503)

    if config.get("static_dir"):
        app.mount("/", StaticFiles(directory=config["static_dir"], html=True))

    return app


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
