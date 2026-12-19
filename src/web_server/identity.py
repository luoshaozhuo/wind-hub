"""账号、授权范围与服务端会话。"""

import hashlib
import hmac
import json
import secrets
import sqlite3
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .routes import Protected
from .store import digest, encode, now, page, require

router = APIRouter(route_class=Protected)
ADMIN = "管理员"
ROLES = (ADMIN, "运维人员", "只读用户")
COOKIE = "__Host-windhub"


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Login(Form):
    id: str = Field(min_length=1, max_length=128)
    password: SecretStr = Field(max_length=256)


class Edit(Form):
    confirmation_id: str | None = None
    version: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=128)
    password: SecretStr | None = Field(default=None, min_length=12, max_length=256)
    phone: str | None = None
    email: str | None = None
    role: Literal["管理员", "运维人员", "只读用户"] | None = None
    enabled: bool | None = None
    farm_ids: list[str] | None = None


class Preferences(Form):
    farm_id: str | None = Field(default=None, min_length=1)
    language: str | None = Field(default=None, pattern=r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$")
    layout: int | None = Field(default=None, ge=0, le=4)
    theme: Literal["light", "dark"] | None = None


def password_hash(password: str, salt: str = "") -> str:
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=3, maxmem=64 * 1024**2
    )
    return salt + "." + key.hex()


def initialize(db: sqlite3.Connection, password: str) -> None:
    if db.execute("SELECT 1 FROM account").fetchone():
        return
    if len(password) < 12:
        raise ValueError("首次启动需要至少十二位的管理员密码")
    with db:
        db.executemany("INSERT INTO role VALUES(?,?)", [(role, role) for role in ROLES])
        db.execute(
            "INSERT INTO account VALUES('admin','管理员',?,'','',1,1)", (password_hash(password),)
        )
        db.execute("INSERT INTO domain_grant VALUES('admin',?,'web')", (ADMIN,))


def user(db: sqlite3.Connection, uid: str) -> dict[str, Any]:
    row = db.execute(
        "SELECT id,name,phone,email,enabled,version,role_id AS role FROM account "
        "JOIN domain_grant ON user_id=id WHERE id=? AND domain='web'",
        (uid,),
    ).fetchone()
    require(row, 404, "账号不存在")
    farms = [
        r[0]
        for r in db.execute(
            "SELECT farm_id FROM grant_scope WHERE user_id=? ORDER BY farm_id", (uid,)
        )
    ]
    return {**row, "enabled": bool(row["enabled"]), "farm_ids": farms}


def admin(r: Request) -> bool:
    return bool(r.state.actor == "admin" and r.state.user["role"] == ADMIN)


def authorize(r: Request, farm: str, action: str = "read") -> None:
    require(farm and (admin(r) or farm in r.state.user["farm_ids"]), 403, "风场未授权")
    r.state.farm = farm
    if action != "read" and r.state.user["role"] != ADMIN:
        allowed = r.app.state.config.get("permissions", {}).get(r.state.user["role"], [])
        require(action in allowed, 403, "未授权操作")


def csrf(r: Request, token: str) -> str:
    return hmac.digest(r.app.state.secret, token.encode(), "sha256").hex()


def authenticate(r: Request) -> None:
    token = r.cookies.get(COOKIE, "")
    db = r.app.state.db
    sid = digest(token.encode())
    row = db.execute(
        "SELECT * FROM session WHERE token_hash=? AND revoked_ms IS NULL "
        "AND expires_ms>? AND last_ms>?",
        (sid, now(), now() - 1800000),
    ).fetchone()
    require(row, 401, "请重新登录")
    r.state.actor = row["user_id"]
    r.state.user = user(db, r.state.actor)
    r.state.sid = sid
    require(r.state.user["enabled"], 401, "账号已停用")
    if r.method != "GET":
        require(
            hmac.compare_digest(
                row["csrf_hash"], digest(r.headers.get("X-CSRF-Token", "").encode())
            ),
            403,
            "防伪凭据无效",
        )
    db.execute("UPDATE session SET last_ms=? WHERE token_hash=?", (now(), sid))


def preferences(r: Request) -> dict[str, Any]:
    row = r.app.state.db.execute(
        "SELECT farm_id,settings FROM preference WHERE user_id=?", (r.state.actor,)
    ).fetchone()
    if not row:
        return {}
    return {**json.loads(row[1]), "farm_id": row[0]}


def info(r: Request, response: Response, token: str) -> dict[str, Any]:
    response.headers["X-CSRF-Token"] = csrf(r, token)
    return {
        "current": user(r.app.state.db, r.state.actor),
        "preferences": preferences(r),
        "label": "Wind Hub",
        "passwordRequired": True,
    }


@router.post("/sessions")
def login(r: Request, response: Response, form: Login) -> dict[str, Any]:
    db = r.app.state.db
    failures = db.execute(
        "SELECT count(*) FROM audit WHERE action='POST /api/v1/sessions' "
        "AND result='失败' AND at_ms>?",
        (now() - 60000,),
    ).fetchone()[0]
    require(failures < 30, 429, "登录失败次数过多")
    account = db.execute("SELECT * FROM account WHERE id=?", (form.id,)).fetchone()
    stored = account["password_hash"] if account else "0" * 32
    candidate = password_hash(form.password.get_secret_value(), stored.split(".")[0])
    require(
        hmac.compare_digest(candidate, stored) and account and account["enabled"],
        401,
        "账号或密码错误",
    )
    r.state.actor = form.id
    token = secrets.token_urlsafe(32)
    db.execute(
        "UPDATE session SET revoked_ms=? WHERE token_hash=?",
        (now(), digest(r.cookies.get(COOKIE, "").encode())),
    )
    db.execute(
        "INSERT INTO session VALUES(?,?,?,?,?,NULL)",
        (digest(token.encode()), form.id, digest(csrf(r, token).encode()), now() + 28800000, now()),
    )
    response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="strict")
    return info(r, response, token)


@router.get("/sessions/current")
def current(r: Request, response: Response) -> dict[str, Any]:
    return info(r, response, r.cookies[COOKIE])


@router.delete("/sessions/current")
def logout(r: Request, response: Response) -> dict[str, Any]:
    r.app.state.db.execute(
        "UPDATE session SET revoked_ms=? WHERE token_hash=?", (now(), r.state.sid)
    )
    response.delete_cookie(COOKIE, secure=True, httponly=True)
    return {"current": None, "passwordRequired": True, "label": ""}


@router.put("/sessions/current/farm")
@router.patch("/sessions/current/preferences")
def preference(r: Request, form: Preferences) -> dict[str, Any]:
    fields = form.model_fields_set
    if r.method == "PUT":
        require(fields == {"farm_id"})
    else:
        require(bool(fields) and fields <= {"theme", "language", "layout"})
        require(all(getattr(form, field) is not None for field in fields))
    if form.farm_id:
        authorize(r, form.farm_id)
        require(form.farm_id in r.app.state.project.farms(), 404, "风场不存在")
    data = preferences(r) | form.model_dump(exclude_unset=True)
    farm = data.pop("farm_id", None)
    r.app.state.db.execute(
        "INSERT OR REPLACE INTO preference VALUES(?,?,?)", (r.state.actor, farm, encode(data))
    )
    return preferences(r)


@router.get("/users")
def users(r: Request) -> dict[str, Any]:
    require(admin(r), 403)
    db = r.app.state.db
    return page(r, [user(db, row[0]) for row in db.execute("SELECT id FROM account ORDER BY id")])


@router.post("/users", status_code=201)
def create(r: Request, form: Edit) -> dict[str, Any]:
    require(admin(r), 403)
    if not form.name or not form.password or form.role != "只读用户" or form.farm_ids:
        raise HTTPException(400, "新账户必须为未授权的只读用户")
    db = r.app.state.db
    uid = secrets.token_hex(12)
    db.execute(
        "INSERT INTO account VALUES(?,?,?,?,?,?,1)",
        (
            uid,
            form.name,
            password_hash(form.password.get_secret_value()),
            form.phone or "",
            form.email or "",
            form.enabled is not False,
        ),
    )
    grants(r, uid, form.role, form.farm_ids or [])
    return user(db, uid)


def grants(r: Request, uid: str, role: str, farms: list[str]) -> None:
    db = r.app.state.db
    require(set(farms) <= set(r.app.state.project.farms()))
    db.execute("DELETE FROM grant_scope WHERE user_id=?", (uid,))
    db.execute("DELETE FROM domain_grant WHERE user_id=?", (uid,))
    db.execute("INSERT INTO domain_grant VALUES(?,?,'web')", (uid, role))
    db.executemany("INSERT INTO grant_scope VALUES(?,?,?)", [(uid, role, f) for f in farms])
    db.execute("DELETE FROM preference WHERE user_id=?", (uid,))


@router.patch("/users/{uid}")
def update(r: Request, uid: str, form: Edit) -> dict[str, Any]:
    require(not (form.model_fields_set & {"role", "farm_ids"}))
    return modify(r, uid, form)


class Roles(Form):
    version: int
    role_ids: list[Literal["管理员", "运维人员", "只读用户"]] = Field(min_length=1, max_length=1)
    farm_ids: list[str]
    confirmation_id: str


@router.get("/roles")
def roles(r: Request) -> dict[str, Any]:
    require(admin(r), 403)
    return page(r, [{"id": k, "name": k} for k in ROLES])


@router.put("/users/{uid}/roles")
def assign(r: Request, uid: str, form: Roles) -> dict[str, Any]:
    from .governance import consume

    require(admin(r) and form.role_ids[0] in ROLES, 403)
    consume(r, "users.roles", form.model_dump(), uid)
    return modify(r, uid, Edit(role=form.role_ids[0], version=form.version, farm_ids=form.farm_ids))


def modify(r: Request, uid: str, form: Edit) -> dict[str, Any]:
    db = r.app.state.db
    privileged = form.model_fields_set & {"enabled", "role", "farm_ids"}
    require(admin(r) or (uid == r.state.actor and not privileged), 403)
    require(not privileged or uid != r.state.actor, 403)
    old = user(db, uid)
    require(form.version == old["version"], 409, "账号版本已变化")
    values = form.model_dump(exclude_unset=True)
    require(all(v is not None for v in values.values()))
    if form.enabled is False:
        from .governance import consume

        consume(r, "users.disable", form.model_dump(exclude_unset=True), uid)
    if privileged:
        grants(r, uid, form.role or old["role"], values.get("farm_ids", old["farm_ids"]))
    if privileged or form.password:
        db.execute("UPDATE session SET revoked_ms=? WHERE user_id=?", (now(), uid))
    data = old | values
    secret = password_hash(form.password.get_secret_value()) if form.password else None
    db.execute(
        "UPDATE account SET "
        "name=?,phone=?,email=?,enabled=?,password_hash=coalesce(?,password_hash),"
        "version=version+1 WHERE id=?",
        (data["name"], data["phone"], data["email"], data["enabled"], secret, uid),
    )
    return user(db, uid)
