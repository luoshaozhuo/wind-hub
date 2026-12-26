"""在临时库验证发布、加载及回退再发布。进程间调用以本地数据库传输替代。"""

import json
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI, Request

from configuration_service.infrastructure.persistence.backup import DatabaseTransfer
from contracts import configuration_pb2 as pb
from scripts.deployment.station_bundle import build
from web_server.domain.exceptions import RejectedError
from web_server.infrastructure.adapters.inbound import governance, project, publication
from web_server.infrastructure.adapters.inbound.forms import Check
from web_server.infrastructure.adapters.outbound import publication as transport
from web_server.infrastructure.persistence.store import database, digest
from web_server.infrastructure.persistence.workspace import Workspace, business_hash

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


@pytest.mark.parametrize("mode", ["dcems", "em"])
@pytest.mark.asyncio
async def test_publication_cycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    build(tmp_path / "bundle", count=1)
    original = tmp_path / "bundle" / "candidate" / mode / "configuration.sqlite3"
    live = tmp_path / "live.sqlite3"
    shutil.copyfile(original, live)
    previous = business_hash(live)
    transfer = DatabaseTransfer(live, RLock())
    config: dict[str, Any] = {
        "original_path": original,
        "bindings": {
            "simulation": [
                {"service": "configuration", "id": "config", "endpoint": "test"},
                {"service": "collector", "id": "collector", "endpoint": "test"},
            ]
        },
    }
    for k in ("work_dir", "staging_dir", "backup_dir"):
        config[k] = tmp_path / k
        config[k].mkdir()
    db = database(tmp_path, "management")
    db.execute("INSERT INTO account VALUES('admin','admin','unused',NULL,NULL,1,1)")
    db.execute("INSERT INTO session VALUES('session','admin','csrf',9999999999999,0,NULL)")
    workspace = Workspace(config, db)
    base = digest(workspace.path.read_bytes())
    with workspace.edit(base, "admin") as candidate:
        candidate.execute("UPDATE dev_farm SET name='测试变更' WHERE id='simulation'")
    base = digest(workspace.path.read_bytes())
    assert business_hash(workspace.path) != previous
    app = FastAPI()
    app.state.project = workspace
    app.state.config = config
    app.state.db = db
    payload: dict[str, Any] = {}

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": json.dumps(payload).encode()}

    req = Request(
        {"type": "http", "app": app, "headers": [(b"content-type", b"application/json")]}, receive
    )
    req.state.actor = "admin"
    req.state.user = {"role": "管理员"}
    req.state.sid = "session"
    req.state.uncertain = False

    def confirm(action: str, values: dict[str, Any]) -> dict[str, Any]:
        req.state.op = action + str(db.total_changes)
        db.execute(
            "INSERT INTO operation VALUES('web',?,'admin',?,'','','pending',0,NULL)",
            (req.state.op, action),
        )
        result = governance.confirm(req, Check(action=action, payload=values))
        return {**values, "confirmation_id": result["confirmation_id"]}

    @contextmanager
    def connection(target: object, method: str) -> Iterator[tuple[Any, Any, tuple[()]]]:
        if method == "RestoreDatabase":
            yield lambda blocks, **kwargs: transfer.restore(blocks), pb.DatabaseChunk, ()
        else:
            assert method == "ExportDatabase"
            yield lambda request, **kwargs: transfer.export(), dict, ()

    loaded = previous

    def call(target: object, method: str, *args: object, **kwargs: object) -> Any:
        nonlocal loaded
        if method == "ReloadConfig":
            loaded = business_hash(live)
        return SimpleNamespace(config_hash=loaded, runtime_state=2, health="READY", result=1)

    monkeypatch.setattr(publication, "external", lambda request, send: send())
    monkeypatch.setattr(publication, "check_database", lambda target: business_hash(live))
    monkeypatch.setattr(
        publication, "instance_info", lambda target: SimpleNamespace(runtime_instance_id="test")
    )
    monkeypatch.setattr(publication, "call", call)
    monkeypatch.setattr(transport, "connection", connection)
    monkeypatch.setattr(transport, "check_database", lambda target: business_hash(live))
    monkeypatch.setattr(transport, "instance_info", lambda target: None)

    def publish_reload(base: str) -> str:
        info = {"farm_id": "simulation", "base_digest": base}
        request = confirm(
            "publications.create",
            {**info, "expected_digest": business_hash(live), "target_ids": ["config"]},
        )
        result = publication.publish(req, request)
        key = str(result["publication_id"])
        assert business_hash(live) == business_hash(workspace.path)
        assert loaded != business_hash(live)
        with pytest.raises(RejectedError):
            publication.publish(req, request)
        request = confirm(
            "publications.reload", {**info, "expected_digest": base, "target_ids": ["collector"]}
        )
        receipt = publication.reload_services(req, key, request)
        assert receipt["items"] == [{"id": "collector", "state": "completed"}]
        assert publication.status(req, key, "simulation", base)["notifiedId"] == base
        return key

    first = publish_reload(base)
    state = publication.status(req, "current", "simulation", base)
    payload.update(source="rollback", base_digest=base, publication_id=first, farm_id="simulation")
    staged = await project.stage(req)
    assert staged["candidate_digest"] == state["rollback_digest"]
    values = {k: staged[k] for k in ("import_id", "base_digest", "candidate_digest")}
    form = project.Import(**confirm("project.import", values))
    old = workspace.backups / (first + ".before.sqlite3")
    valid = old.read_bytes()
    old.write_bytes(b"damaged")
    with pytest.raises(RejectedError):
        project.replace(req, form)
    old.write_bytes(valid)
    req.state.actor = "operator"
    with pytest.raises(RejectedError):
        publication.rollback_bytes(req, "simulation", first, base, observe=False)
    req.state.actor = "admin"
    with monkeypatch.context() as change:
        change.setattr(publication, "check_database", lambda target: "0" * 64)
        with pytest.raises(RejectedError):
            project.replace(req, form)
    assert digest(workspace.path.read_bytes()) == base
    with pytest.raises(RejectedError):
        publication.rollback_bytes(req, "simulation", "../bad", base, observe=False)
    after = project.replace(req, form)
    assert business_hash(workspace.path) == previous != business_hash(live)
    with pytest.raises(RejectedError):
        project.replace(req, form)
    second = publish_reload(after["base_digest"])
    assert second != first and loaded == business_hash(live) == previous
    with pytest.raises(RejectedError):
        publication.rollback_bytes(req, "simulation", first, after["base_digest"], observe=False)
    db.close()
