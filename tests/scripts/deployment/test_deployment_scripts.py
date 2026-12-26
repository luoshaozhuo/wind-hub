"""Offline deployment and release contracts for the current Compose-based layout."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest
import yaml

from scripts.deployment.align_dcems_seed import _align_control_endpoints

ROOT = Path(__file__).resolve().parents[3]
DEPLOY = ROOT / "deploy"
pytestmark = pytest.mark.module


def _release_module():
    spec = importlib.util.spec_from_file_location(
        "windhub_build_release", DEPLOY / "build_release.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_release_inputs_match_shipped_compose_and_configuration() -> None:
    module = _release_module()
    required = {
        "compose.yaml",
        "configuration.yaml",
        "cli.yaml",
        "env.example",
        "windhub_configuration.sqlite3",
        "USAGE.txt",
        "web.example.json",
    }
    assert set(module._FILES) == required
    for name in required:
        path = DEPLOY / name
        assert path.is_file() and not path.is_symlink(), name
        assert path.stat().st_size > 0, name
        assert module._file_digest(path) == hashlib.sha256(path.read_bytes()).hexdigest()

    document = yaml.safe_load((DEPLOY / "compose.yaml").read_text(encoding="utf-8"))
    assert {
        "configuration",
        "cli",
        "gateway-g1",
        "gateway-g2",
        "data-generator",
        "commander",
        "storage",
        "sink",
        "collector-reliable",
        "web-server",
    } <= set(document["services"])
    assert "configuration" in document["services"]["configuration"]["profiles"]
    assert "management" in document["services"]["cli"]["profiles"]
    commander_env = document["services"]["commander"]["environment"]
    assert not any(name.startswith("WIND_HUB_COMMANDER_RECOVERY_") for name in commander_env)
    assert "WIND_HUB_COMMANDER_RECOVERY_" not in (DEPLOY / "env.example").read_text()


def test_configuration_sqlite_seed_and_cli_endpoint_are_consistent() -> None:
    configuration = yaml.safe_load((DEPLOY / "configuration.yaml").read_text(encoding="utf-8"))
    cli = yaml.safe_load((DEPLOY / "cli.yaml").read_text(encoding="utf-8"))
    compose = yaml.safe_load((DEPLOY / "compose.yaml").read_text(encoding="utf-8"))
    assert configuration["database"]["seed_path"] == "/app/bootstrap/windhub_configuration.sqlite3"
    assert configuration["database"]["sqlite_path"] != configuration["database"]["seed_path"]
    endpoint = f"configuration:{configuration['grpc']['port']}"
    assert cli["configuration"]["endpoint"] == endpoint
    third_party = {"nats", "kafka", "redis", "tdengine"}
    assert third_party <= set(compose["services"])
    for name, service in compose["services"].items():
        if name in {"configuration", "cli"} | third_party:
            continue
        if name == "web-server":
            web = json.loads((DEPLOY / "web.example.json").read_text())
            assert service["command"] == [
                "serve",
                "web-server",
                "--config",
                "/run/windhub/web.json",
            ]
            assert "./web-secrets:/run/windhub:ro" in service["volumes"]
            assert (
                web["original_path"]
                == "/opt/wind-hub/src/web_admin/release-baseline/original_db.sqlite3"
            )
            assert web["port"] == 8080
        else:
            assert service["environment"]["CONFIGURATION_ENDPOINT"] == endpoint
    assert compose["services"]["cli"]["environment"]["CONFIGURATION_ENDPOINT"] == endpoint


def test_release_rejects_unpinned_image_without_docker(tmp_path: Path) -> None:
    module = _release_module()
    with pytest.raises(ValueError, match="pinned"):
        module.build_release("wind-hub:latest", tmp_path / "release", ubuntu_packages=None)
    assert not (tmp_path / "release").exists()


def test_release_does_not_embed_third_party_images_or_secrets() -> None:
    module = _release_module()
    assert set(module._FILES).isdisjoint({"docker-compose.r5.yml", ".env", "credentials.yaml"})
    assert not any("third_party" in name for name in module._FILES)
    assert not any("secret" in name for name in module._FILES)


def test_release_seed_is_migrated_on_private_copy_without_modifying_source(
    tmp_path: Path,
) -> None:
    """The release input must be Schema 2.5 with validated standard/DCEMS mappings."""
    import sqlite3

    source = DEPLOY / "windhub_configuration.sqlite3"
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    output = tmp_path / "release-seed.sqlite3"
    _release_module()._prepare_release_seed(source, output)
    with sqlite3.connect(f"file:{output.resolve()}?mode=ro", uri=True) as db:
        assert db.execute("SELECT version FROM meta_db_version").fetchall() == [("2.5.0",)]
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        dg = db.execute(
            "SELECT hostname,port FROM serv_data_generator WHERE id='data-generator'"
        ).fetchone()
        commander = db.execute(
            "SELECT hostname,port FROM serv_commander WHERE id='commander-main'"
        ).fetchone()
        assert dg is not None and commander is not None
        expected_tasks = {
            "gateway:gw-g1-wtg",
            "gateway-sim:gw-wtg-sim01",
            "gateway-sim:gw-ppc-sim01",
        }
        observed_tasks: set[str] = set()
        for task_id, raw in db.execute("SELECT id,control FROM task_gateway ORDER BY id"):
            if task_id not in expected_tasks:
                continue
            observed_tasks.add(task_id)
            control = json.loads(raw)
            assert control["simulation"]["endpoint"] == f"{dg[0]}:{dg[1]}", task_id
            assert control["target"]["kind"] == "commander", task_id
            assert control["target"]["endpoint"] == f"{commander[0]}:{commander[1]}", task_id
        assert observed_tasks == expected_tasks
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original_hash
    assert hashlib.sha256(output.read_bytes()).hexdigest() != original_hash


def test_release_seed_rejects_existing_destination_without_altering_it(
    tmp_path: Path,
) -> None:
    source = DEPLOY / "windhub_configuration.sqlite3"
    output = tmp_path / "existing.sqlite3"
    output.write_bytes(b"sentinel")
    with pytest.raises(FileExistsError, match="overwrite"):
        _release_module()._prepare_release_seed(source, output)
    assert output.read_bytes() == b"sentinel"


def test_release_seed_rejects_invalid_schema_without_publishing(
    tmp_path: Path,
) -> None:
    import sqlite3

    source = tmp_path / "corrupt.sqlite3"
    with sqlite3.connect(source) as db:
        db.execute("CREATE TABLE meta_db_version (version TEXT NOT NULL)")
        db.execute("INSERT INTO meta_db_version (version) VALUES ('unsupported')")
    output = tmp_path / "target.sqlite3"
    with pytest.raises(ValueError, match="unsupported release Seed Schema"):
        _release_module()._prepare_release_seed(source, output)
    assert not output.exists()


def _isolated_endpoint_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.executescript(
        """
        CREATE TABLE serv_data_generator(id TEXT PRIMARY KEY,hostname TEXT,port INTEGER);
        CREATE TABLE serv_commander(id TEXT PRIMARY KEY,hostname TEXT,port INTEGER);
        CREATE TABLE task_gateway(id TEXT PRIMARY KEY,control TEXT);
        INSERT INTO serv_data_generator VALUES ('data-generator','data-generator',53061);
        INSERT INTO serv_commander VALUES ('commander-main','commander',53052);
        """
    )
    for name in (
        "gateway:gw-g1-wtg",
        "gateway-sim:gw-wtg-sim01",
        "gateway-sim:gw-ppc-sim01",
    ):
        db.execute(
            "INSERT INTO task_gateway(id,control) VALUES (?,?)",
            (
                name,
                json.dumps(
                    {
                        "simulation": {"endpoint": "data-generator:50061", "scenario_id": name},
                        "target": {"kind": "commander", "endpoint": "commander:50052"},
                    }
                ),
            ),
        )
    db.execute(
        "INSERT INTO task_gateway(id,control) VALUES (?,?)",
        ("unrelated", json.dumps({"enabled": False, "target": {"kind": "none"}})),
    )
    return db


def test_d10_endpoints_are_fully_aligned_and_second_pass_is_noop() -> None:
    with _isolated_endpoint_db() as db:
        assert _align_control_endpoints(db) == 3
        for task_id, payload in db.execute(
            "SELECT id,control FROM task_gateway WHERE id!='unrelated' ORDER BY id"
        ):
            control = json.loads(payload)
            assert control["simulation"]["endpoint"] == "data-generator:53061", task_id
            assert control["target"]["endpoint"] == "commander:53052", task_id
        assert _align_control_endpoints(db) == 0
        unrelated = db.execute("SELECT control FROM task_gateway WHERE id='unrelated'").fetchone()
        assert unrelated is not None
        assert json.loads(unrelated[0]) == {"enabled": False, "target": {"kind": "none"}}


def test_d10_endpoint_alignment_fails_closed_if_ppc_task_missing() -> None:
    with _isolated_endpoint_db() as db:
        db.execute("DELETE FROM task_gateway WHERE id='gateway-sim:gw-ppc-sim01'")
        with pytest.raises(ValueError, match="required D10 control task is missing"):
            _align_control_endpoints(db)


def test_d10_endpoint_alignment_rejects_non_commander_binding() -> None:
    with _isolated_endpoint_db() as db:
        task_id = "gateway-sim:gw-ppc-sim01"
        row = db.execute("SELECT control FROM task_gateway WHERE id=?", (task_id,)).fetchone()
        assert row is not None
        control = json.loads(row[0])
        control["target"]["kind"] = "none"
        db.execute(
            "UPDATE task_gateway SET control=? WHERE id=?",
            (json.dumps(control), task_id),
        )
        with pytest.raises(ValueError, match="not bound to Commander"):
            _align_control_endpoints(db)


def test_release_builder_upgrades_only_private_legacy_copy(tmp_path: Path) -> None:
    """从现行 Seed 构造旧版表集合，保留旧版离线升级路径的实际覆盖。"""
    source = tmp_path / "legacy.sqlite3"
    source.write_bytes((DEPLOY / "windhub_configuration.sqlite3").read_bytes())
    with sqlite3.connect(source) as db:
        for table in (
            "task_evaluation",
            "serv_evaluation_rule",
            "serv_evaluation_basis",
            "serv_energy_evaluator",
            "serv_domain_policy",
            "serv_energy_trial",
        ):
            db.execute(f"DROP VIEW {table}_view")
            db.execute(f"DROP TABLE {table}")
        ddl = db.execute("SELECT sql FROM sqlite_schema WHERE name='meta_db_version'").fetchone()[0]
        db.execute("DROP TABLE meta_db_version")
        db.execute(ddl.replace("2.3.0", "2.1.0"))
        db.execute("INSERT INTO meta_db_version VALUES ('2.1.0')")
    before = source.read_bytes()
    output = tmp_path / "upgraded.sqlite3"
    _release_module()._prepare_release_seed(source, output)
    assert source.read_bytes() == before
    with sqlite3.connect(output) as db:
        assert db.execute("SELECT version FROM meta_db_version").fetchall() == [("2.5.0",)]
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM sqlite_schema WHERE type='trigger'").fetchone() == (
            64,
        )


def test_functional_overlays_only_extend_deployed_services() -> None:
    """阻止叠加配置复活已移除且没有镜像的服务。"""
    services = yaml.safe_load((DEPLOY / "compose.yaml").read_text())["services"]
    for path in (ROOT / "tests/support").glob("functional*.compose.yaml"):
        overrides = yaml.safe_load(path.read_text())["services"]
        assert set(overrides) <= set(services), path
