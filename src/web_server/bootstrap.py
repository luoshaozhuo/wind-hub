"""服务装配与资源生命周期。"""

import asyncio
import os
import sqlite3
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.inbound import identity
from web_server.infrastructure.adapters.outbound import observations
from web_server.infrastructure.monitoring import monitor as run_monitor
from web_server.infrastructure.persistence import archive as archive_store
from web_server.infrastructure.persistence.store import database
from web_server.infrastructure.persistence.workspace import Workspace


def create_app(config: dict[str, Any]) -> FastAPI:
    from web_server.infrastructure.adapters.inbound import (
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
    from web_server.infrastructure.adapters.outbound.worker import worker as run_analysis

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
        from web_server.infrastructure.persistence.store import initialize

        initialize(state.db, state.business)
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
            state.project = Workspace(config, state.db)
            for farm, settings in config.get("monitoring", {}).items():
                if not settings.get("farm_statistics"):
                    continue
                managed = [t for t in config["bindings"][farm] if t["service"] == "energy_manager"]
                require(len(managed) == 1 and settings.get("station_device"), Reason.PRECONDITION)
                threading.Thread(
                    target=stream.farm_feed, args=(state, farm, managed[0], stopped), daemon=True
                ).start()
            workers = [
                asyncio.create_task(run_monitor(state, farm, settings))
                for farm, settings in config.get("monitoring", {}).items()
            ]
            workers.append(asyncio.create_task(archive_store.cleanup(state)))
            workers.extend(
                asyncio.create_task(observations.watch(state, farm))
                for farm in config.get("monitoring", {})
            )
            workers.extend(
                asyncio.create_task(run_analysis(state))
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
