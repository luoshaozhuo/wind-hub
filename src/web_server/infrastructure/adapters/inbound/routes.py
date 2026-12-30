"""HTTP 操作防重及审计。"""

import asyncio
import hashlib
import hmac
import json
import logging
import secrets
import sqlite3
import time
from collections.abc import Callable, Coroutine
from contextlib import suppress
from typing import Any

from fastapi import HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from core.application import records
from core.configuration.run_records import identity
from web_server.application.use_cases.operations import begin_operation
from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.infrastructure.persistence.operations import replay, reserve
from web_server.infrastructure.persistence.store import audit as append_audit
from web_server.infrastructure.persistence.store import encode

LOG = logging.getLogger(__name__)


HTTP_STATUS = {
    Reason.INVALID: 400,
    Reason.SESSION: 401,
    Reason.FORBIDDEN: 403,
    Reason.MISSING: 404,
    Reason.CONFLICT: 409,
    Reason.EXPIRED: 410,
    Reason.PRECONDITION: 412,
    Reason.TOO_LARGE: 413,
    Reason.BUSY: 429,
    Reason.INTERNAL: 500,
    Reason.INVALID_RECEIPT: 502,
    Reason.UNAVAILABLE: 503,
    Reason.TIMEOUT: 504,
}


async def bounded_body(r: Request) -> bytes:
    limit = r.app.state.config.get("upload_limit_mib", 256) * 1024**2
    if r.url.path != "/api/project/imports":
        limit = min(limit, 4 * 1024**2)
    chunks = bytearray()
    async for part in r.stream():
        require(len(chunks) + len(part) <= limit, Reason.TOO_LARGE, "请求过大")
        chunks.extend(part)
    r._body = bytes(chunks)
    return r._body


def audit(r: Request, result: str) -> None:
    started = time.time_ns() // 1000
    began = time.monotonic_ns()
    append_audit(
        r.app.state.db,
        result,
        actor=r.state.actor,
        farm=r.state.farm,
        operation=r.state.op,
        method=r.method,
        path=r.url.path,
        source=r.client.host if r.client else "",
    )

    if records.enabled():
        records.capture(
            lambda target: target.submit(
                started,
                (
                    identity(r.state.actor),
                    identity(r.method, 31),
                    identity(r.url.path),
                    hashlib.sha256(str(r.state.op).encode()).digest(),
                    identity(result, 8),
                    (time.monotonic_ns() - began) // 1000,
                ),
            )
        )


def begin(r: Request, body: bytes) -> Response | None:
    from web_server.infrastructure.adapters.inbound import access as identity

    state = r.app.state
    db = state.db
    login = r.method == "POST" and r.url.path == "/api/sessions"
    if r.method != "GET":
        require(r.headers.get("origin") == state.config["origin"], Reason.FORBIDDEN, "请求来源无效")
    if not login:
        identity.authenticate(r)
    if r.method == "GET" or login:
        return None
    op = r.headers.get("Idempotency-Key", "")
    r.state.op = op
    action = r.method + " " + r.url.path
    scope = [r.state.actor, r.state.sid, action, r.url.query, r.headers.get("if-match")]
    if r.headers.get("content-type", "").split(";")[0] == "application/json" and body:
        body = encode(json.loads(body))
    fingerprint = hmac.digest(state.secret, encode(scope) + body, "sha256").hex()
    access = encode([r.state.user["role"], r.state.user["farm_ids"]])
    reply, r.state.farm = begin_operation(
        op,
        action,
        r.url.query,
        lambda: replay(db, op, r.state.actor, fingerprint, access),
        lambda target: reserve(db, op, r.state.actor, action, target, fingerprint, access),
        lambda: json.loads(body),
    )
    if reply is not None:
        saved = json.loads(reply)
        if saved.get("sqlite"):
            from web_server.infrastructure.adapters.inbound.backup import download

            require(identity.admin(r), Reason.FORBIDDEN)
            state.project.check(saved["sqlite"])
            return download(state.project, saved["code"])
        return JSONResponse(saved["data"], status_code=saved["code"], headers=saved["headers"])
    r.state.new_operation = True
    return None


def finish(r: Request, response: Response) -> None:
    db = r.app.state.db
    if r.state.new_operation:
        saved = None
        if response.media_type == "application/json":
            headers = {k: v for k, v in response.headers.items() if k in {"location", "etag"}}
            saved = encode(
                {
                    "code": response.status_code,
                    "data": json.loads(bytes(response.body)),
                    "headers": headers,
                }
            )
        elif response.media_type == "application/vnd.sqlite3":
            saved = encode(
                {
                    "code": response.status_code,
                    "sqlite": response.headers["etag"].strip('"'),
                    "data": {"base_digest": response.headers["etag"].strip('"')},
                }
            )
        db.execute(
            "UPDATE operation SET state=?,reply=? " "WHERE domain='web' AND id=?",
            ("accepted" if response.status_code == 202 else "done", saved, r.state.op),
        )
    if r.method != "GET" or any(k in r.url.path for k in ("/exports", "/files/", "/backup")):
        audit(r, "待核对" if response.status_code == 202 else "成功")
    db.commit()


async def run_locked(
    r: Request, handler: Callable[[Request], Coroutine[Any, Any, Response]]
) -> Response:
    """取消请求不能让事务清理早于同步处理线程归还共享锁。"""
    from anyio import CancelScope

    r.state.cancelled = False
    task = asyncio.create_task(handler(r))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        r.state.cancelled = True
        # 正在执行的远端动作不能假定已撤销。等处理线程停止使用连接再回滚。
        with CancelScope(shield=True):
            while not task.done():
                with suppress(asyncio.CancelledError, Exception):
                    await asyncio.shield(task)
            if not task.cancelled():
                task.exception()
        raise


class Protected(APIRoute):
    """在路由解析后、业务处理前完成认证与持久化意图。"""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def execute(r: Request) -> Response:
            state = r.app.state
            r.state.actor = "anonymous"
            r.state.op = r.state.farm = None
            r.state.new_operation = False
            r.state.uncertain = False
            trace = secrets.token_hex(16)
            try:
                async with asyncio.timeout(30):
                    body = await bounded_body(r)
            except (TimeoutError, RejectedError) as exc:
                code = HTTP_STATUS[exc.reason] if isinstance(exc, RejectedError) else 408
                return JSONResponse(
                    {
                        "error": {
                            "code": f"WEB_{code}",
                            "message": "请求过大或超时",
                            "trace_id": trace,
                        }
                    },
                    status_code=code,
                )
            from contextlib import AsyncExitStack, nullcontext

            from web_server.infrastructure.adapters.inbound.access import snapshot

            detached = False
            async with AsyncExitStack() as scope:
                await scope.enter_async_context(state.lock)
                try:
                    prior = begin(r, body)
                    if r.method == "GET":
                        # 鉴权刷新会话时间。只提交该短事务，业务处理尚未开始。
                        state.db.commit()
                    local_snapshot = r.method == "GET" and r.url.path in {
                        "/api/sessions/current",
                        "/api/users",
                        "/api/roles",
                    }
                    if local_snapshot:
                        snapshot(r)
                    # 纯下游读不使用共享连接，离开事务后再等待网络。
                    remote_read = r.method == "GET" and self.path in {
                        "/api/admin/runtime/tasks",
                        "/api/coverage",
                        "/api/control/history",
                        "/api/trials",
                        "/api/trials/{trial}/rounds",
                        "/api/evaluations",
                        "/api/evaluations/{key}",
                        "/api/evaluation-operations/{key}",
                        "/api/evaluation-operations",
                        "/api/evaluation-tasks",
                        "/api/statistics",
                    }
                    runtime_read = remote_read and self.path == "/api/admin/runtime/tasks"
                    if runtime_read:
                        r.state.work_path = state.project.path
                        r.state.farm = r.query_params.get("farm", "")
                    if local_snapshot or remote_read:
                        identity = (r.state.actor, r.state.sid, r.state.user)
                        version = generation(r) if remote_read else None
                        await scope.aclose()
                        detached = True
                    if prior is not None:
                        response = prior
                    elif detached:
                        response = await handler(r)
                    else:
                        response = await run_locked(r, handler)
                    if detached:
                        # 本地快照在锁外编码期间也可能被注销或撤权。
                        from web_server.infrastructure.adapters.inbound.access import (
                            authenticate,
                            authorize,
                        )

                        async with state.lock:
                            with state.db:
                                authenticate(r)
                                require(
                                    identity == (r.state.actor, r.state.sid, r.state.user),
                                    Reason.FORBIDDEN,
                                )
                                if remote_read:
                                    authorize(r, r.state.farm)
                                    require(version == generation(r), Reason.CONFLICT)
                                if runtime_read:
                                    require(
                                        state.project.path == r.state.work_path,
                                        Reason.CONFLICT,
                                        "工作库已切换",
                                    )
                                    state.project.check(r.query_params.get("hash", ""))
                    if not detached:
                        finish(r, response)
                except asyncio.CancelledError:
                    if not detached:
                        state.db.rollback()
                        state.business.rollback()
                        if r.state.new_operation:
                            with state.db:
                                state.db.execute(
                                    "UPDATE operation SET state='unknown' "
                                    "WHERE domain='web' AND id=? AND state='pending'",
                                    (r.state.op,),
                                )
                                audit(r, "待核对")
                    raise
                except Exception as exc:
                    if not detached:
                        state.db.rollback()
                        state.business.rollback()
                    code, message = 500, "处理失败，请核查操作记录"
                    if isinstance(exc, RejectedError):
                        code, message = HTTP_STATUS[exc.reason], exc.detail
                    elif isinstance(exc, HTTPException):
                        code, message = exc.status_code, str(exc.detail)
                    elif isinstance(exc, sqlite3.IntegrityError):
                        code, message = 409, "数据约束冲突"
                    elif isinstance(exc, ValueError | KeyError | RequestValidationError):
                        code, message = 400, "请求字段或配置内容无效"
                    else:
                        LOG.error("trace=%s error=%s", trace, type(exc).__name__)
                    error = {
                        "code": f"WEB_{code}",
                        "message": message,
                        "trace_id": trace,
                        "details": {},
                    }
                    response = JSONResponse({"error": error}, status_code=code)
                    async with state.lock if detached else nullcontext():
                        with state.db:
                            if r.state.new_operation:
                                state.db.execute(
                                    "UPDATE operation SET state=?,reply=? "
                                    "WHERE domain='web' AND id=?",
                                    (
                                        "unknown" if code >= 500 or r.state.uncertain else "failed",
                                        encode(
                                            {"code": code, "data": {"error": error}, "headers": {}}
                                        ),
                                        r.state.op,
                                    ),
                                )
                            audit(r, "待核对" if code >= 500 or r.state.uncertain else "失败")
                response.headers["Cache-Control"] = "no-store"
                response.headers["X-Trace-Id"] = trace
                return response

        return execute


def generation(r: Request) -> int:
    """取当前工作库代次，识别切换后又切回原路径的情况。"""
    row = r.app.state.db.execute("SELECT generation FROM workspace WHERE id='work'").fetchone()
    return int(row[0])


def external[T](r: Request, send: Callable[[], T]) -> T:
    """仅同步路由的工作线程可用。远端等待期间不占用管理连接。"""
    from anyio import CancelScope, from_thread

    from web_server.infrastructure.adapters.inbound.access import authenticate

    async def exchange() -> T:
        state = r.app.state

        require(not state.db.in_transaction and not state.business.in_transaction, Reason.INTERNAL)
        require(not r.state.cancelled, Reason.CONFLICT, "请求已取消")
        version = generation(r)
        before = (r.state.actor, r.state.sid, r.state.user)
        state.lock.release()
        try:
            return await asyncio.to_thread(send)
        finally:
            with CancelScope(shield=True):
                await state.lock.acquire()
            # 下游异常也可能进入缓存回退路径，必须先确认会话及工作库仍有效。
            r.state.uncertain = True
            require(not r.state.cancelled, Reason.CONFLICT, "请求已取消")
            with state.db:
                authenticate(r)
                require(
                    before == (r.state.actor, r.state.sid, r.state.user),
                    Reason.FORBIDDEN,
                    "授权发生变化",
                )
                require(generation(r) == version, Reason.CONFLICT, "工作库已切换")
            r.state.uncertain = False

    return from_thread.run(exchange)
