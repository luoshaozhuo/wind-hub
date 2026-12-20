"""HTTP 操作防重及审计。"""

import asyncio
import hmac
import json
import logging
import secrets
import sqlite3
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from web_server.infrastructure.persistence.store import audit, encode, now, require

LOG = logging.getLogger(__name__)


async def bounded_body(r: Request) -> bytes:
    limit = r.app.state.config.get("upload_limit_mib", 256) * 1024**2
    if r.url.path != "/api/v1/project/imports":
        limit = min(limit, 4 * 1024**2)
    chunks = bytearray()
    async for part in r.stream():
        require(len(chunks) + len(part) <= limit, 413, "请求过大")
        chunks.extend(part)
    r._body = bytes(chunks)
    return r._body


def begin(r: Request, body: bytes) -> Response | None:
    from web_server.infrastructure.adapters.inbound import access as identity

    state = r.app.state
    db = state.db
    login = r.method == "POST" and r.url.path == "/api/v1/sessions"
    if r.method != "GET":
        require(r.headers.get("origin") == state.config["origin"], 403, "请求来源无效")
    if not login:
        identity.authenticate(r)
    if r.method == "GET" or login:
        return None
    op = r.headers.get("Idempotency-Key", "")
    require(0 < len(op) <= 128)
    r.state.op = op
    action = r.method + " " + r.url.path
    scope = [r.state.actor, r.state.sid, action, r.url.query, r.headers.get("if-match")]
    if r.headers.get("content-type", "").split(";")[0] == "application/json" and body:
        body = encode(json.loads(body))
    fingerprint = hmac.digest(state.secret, encode(scope) + body, "sha256").hex()
    old = db.execute("SELECT * FROM operation WHERE domain='web' AND id=?", (op,)).fetchone()
    if old:
        require(old["fingerprint"] == fingerprint, 409, "操作编号冲突")
        if old["reply"]:
            saved = json.loads(old["reply"])
            if saved.get("sqlite"):
                from web_server.infrastructure.adapters.inbound.backup import download

                require(identity.admin(r), 403)
                state.project.check(saved["sqlite"])
                return download(state.project, saved["code"])
            return JSONResponse(saved["data"], status_code=saved["code"], headers=saved["headers"])
        require(False, 409, "需核查原操作结果，请勿重复提交")
    if r.url.path in {"/api/v1/trials", "/api/v1/replays", "/api/v1/commands"}:
        data = json.loads(body)
        require(isinstance(data, dict) and isinstance(data.get("farm_id"), str))
        r.state.farm = data["farm_id"]
    db.execute(
        "INSERT INTO operation VALUES('web',?,?,?,?,?,'pending',?,NULL)",
        (op, r.state.actor, action, r.state.farm or r.url.query, fingerprint, now()),
    )
    db.execute(
        "INSERT INTO operation_item VALUES('web',?,'access',?,?,NULL,'bound',?)",
        (op, r.state.actor, op, encode([r.state.user["role"], r.state.user["farm_ids"]])),
    )
    db.commit()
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


class Protected(APIRoute):
    """在路由解析后、业务处理前完成认证与持久化意图。"""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def execute(r: Request) -> Response:
            state = r.app.state
            r.state.actor = "anonymous"
            r.state.op = r.state.farm = None
            r.state.new_operation = False
            trace = secrets.token_hex(16)
            try:
                async with asyncio.timeout(30):
                    body = await bounded_body(r)
            except (TimeoutError, HTTPException) as exc:
                code = exc.status_code if isinstance(exc, HTTPException) else 408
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
                    if r.method == "GET" and r.url.path in {
                        "/api/v1/sessions/current",
                        "/api/v1/users",
                        "/api/v1/roles",
                    }:
                        snapshot(r)
                        state.db.commit()
                        await scope.aclose()
                        detached = True
                    response = prior if prior is not None else await handler(r)
                    if not detached:
                        finish(r, response)
                except Exception as exc:
                    if not detached:
                        state.db.rollback()
                        state.business.rollback()
                    code, message = 500, "处理失败，请核查操作记录"
                    if isinstance(exc, HTTPException):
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
                                        "unknown" if code >= 500 else "failed",
                                        encode(
                                            {"code": code, "data": {"error": error}, "headers": {}}
                                        ),
                                        r.state.op,
                                    ),
                                )
                            audit(r, "待核对" if code >= 500 else "失败")
                response.headers["Cache-Control"] = "no-store"
                response.headers["X-Trace-Id"] = trace
                return response

        return execute
