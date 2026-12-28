"""使用临时管理库、正式认证与部署路由，限定单机业务项目。"""

import os
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import yaml


@contextmanager
def web_session(
    entry: dict[str, Any], env: dict[str, str], services: tuple[str, ...]
) -> Iterator[Any]:
    from fastapi.testclient import TestClient

    from deployment.service import validate_project
    from web_server.bootstrap import create_app

    project = entry["business_project"]
    assert project.endswith("-web")
    origin = "https://127.0.0.1"
    with TemporaryDirectory() as root, patch.dict(os.environ, env, clear=True):
        validate_project(project)
        base = Path(root)
        secret = base / "identity"
        secret.write_bytes(secrets.token_bytes(48))
        password = secrets.token_urlsafe(32)
        os.environ["WINDHUB_INITIAL_PASSWORD"] = password
        doc = yaml.safe_load(Path(entry["compose_file"]).read_bytes())
        node = {"hostname": "local", "address": "127.0.0.1", "services": list(services)}
        registered = {
            "images": [doc["services"][k]["image"] for k in services],
            "topology": [node],
            "hostname": "local",
            "address": "127.0.0.1",
            "project": project,
            "limits": entry["limits"],
            "engine_id": entry["engine_id"],
            "configuration_endpoint": entry["configuration"]["endpoint"],
            "compose_file": entry["compose_file"],
            "compose": {"nodes": [node], "doc": doc},
        }
        config = {
            k + "_dir": str(base / k)
            for k in ("work", "audit", "business", "artifact", "backup", "staging")
        }
        app = create_app(
            {
                **config,
                "original_path": str(
                    Path(__file__).resolve().parents[2]
                    / "src/web_admin/release-baseline/original_db.sqlite3"
                ),
                "origin": origin,
                "identity_secret_ref": str(secret),
                "deployment": {project: registered},
            }
        )
        with TestClient(app, base_url=origin, headers={"Origin": origin}) as client:
            response = client.post("/api/sessions", json={"id": "admin", "password": password})
            response.raise_for_status()
            client.headers["X-CSRF-Token"] = response.headers["X-CSRF-Token"]
            yield client


def start_web(client: Any, entry: dict[str, Any], service: str) -> list[str]:
    ids = []
    project = entry["business_project"]
    for action, expected in (("install", "not-installed"), ("start", "stopped")):
        snapshot = client.get("/api/deployment", params={"farm_id": project})
        snapshot.raise_for_status()
        view = snapshot.json()
        assert view["farm_id"] == project and view.get("stale") is not True
        (unit,) = [item for item in view["units"] if item["id"] == service]
        assert unit["runtime"] == expected and unit["hostId"] == "local"
        role = view["compose"]["doc"]["services"][service].get("x-wind-hub-role", service)
        target = {"id": service, "address": "127.0.0.1", "hostname": "local", "role": role}
        key = uuid4().hex
        response = client.post(
            "/api/deployment/actions",
            json={
                "farm_id": project,
                "action": action,
                "targets": [target],
                "plan_digest": view["plan_digest"],
            },
            headers={"Idempotency-Key": key},
        )
        response.raise_for_status()
        result = response.json()
        assert result["operation_id"] == key and result["action"] == action
        (item,) = result["items"]
        assert item["id"] == service and item["state"] == "completed"
        ids.append(key)
    return ids
