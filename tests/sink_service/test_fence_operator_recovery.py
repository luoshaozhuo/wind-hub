"""FIND-S operator recovery remains explicit, audited and fail-closed."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from sink_service.infrastructure.fence_recovery import recover_operator_active_fences
from tests.sink_service.test_owner_marker_matrix import (
    _dead_identity,
    _fence_dir,
    _live_start,
    _marker,
    _paths,
    _runtime,
)

pytestmark = [pytest.mark.module, pytest.mark.reliability]

_TOKEN = "1" * 32
_HASH = "a" * 64


@pytest.fixture(autouse=True)
def _isolated_fence_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    semantics = tmp_path / "semantics"
    semantics.mkdir()
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(semantics))


def _recover(*, token: str = _TOKEN, acknowledged: bool = True) -> tuple[Path, ...]:
    return recover_operator_active_fences(
        _fence_dir(),
        service_id=_runtime().plan.service_id,
        role="realtime",
        expected_token=token,
        expected_config_hash=_HASH,
        ticket="INC-20261211-001",
        confirm_target_fenced=acknowledged,
        confirm_no_inflight_io=acknowledged,
    )


def test_operator_cannot_clear_live_or_unattested_active_ownership() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    worker_pid, worker_start = _dead_identity()
    _marker(
        path,
        phase="active",
        token=_TOKEN,
        owner_pid=os.getpid(),
        owner_start=_live_start(),
        worker_pid=worker_pid,
        worker_start=worker_start,
    )
    with pytest.raises(ValueError, match="attestations"):
        _recover(acknowledged=False)
    with pytest.raises(RuntimeError, match="cannot be safely reclaimed"):
        _recover()
    assert path.exists()


def test_operator_recovery_requires_exact_token_and_keeps_forensic_archive() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    owner_pid, owner_start = _dead_identity()
    worker_pid, worker_start = _dead_identity()
    _marker(
        path,
        phase="active",
        token=_TOKEN,
        owner_pid=owner_pid,
        owner_start=owner_start,
        worker_pid=worker_pid,
        worker_start=worker_start,
    )
    with pytest.raises(RuntimeError, match="cannot be safely reclaimed"):
        _recover(token="2" * 32)
    assert path.exists()
    archived = _recover()
    assert len(archived) == 1
    assert archived[0].exists()
    assert not path.exists()
    original = json.loads(archived[0].read_text(encoding="utf-8"))
    assert original["token"] == _TOKEN
    audit = [
        json.loads(line)
        for line in (_fence_dir() / "operator-recovery.audit.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [entry["phase"] for entry in audit] == ["AUTHORIZED", "COMPLETED"]
    assert all(entry["ticket"] == "INC-20261211-001" for entry in audit)


def _orphaned_marker() -> Path:
    runtime = _runtime()
    path = _paths(runtime)[0]
    owner_pid, owner_start = _dead_identity()
    worker_pid, worker_start = _dead_identity()
    _marker(
        path,
        phase="active",
        token=_TOKEN,
        owner_pid=owner_pid,
        owner_start=owner_start,
        worker_pid=worker_pid,
        worker_start=worker_start,
        namespace="pid:[old-container]",
    )
    record = json.loads(path.read_text(encoding="utf-8"))
    record["container_id_prefix"] = "a" * 12
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def _docker_inspect_stub(
    monkeypatch: pytest.MonkeyPatch, *, running: bool = False, mounted: bool = True
) -> None:
    def inspect(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        command = args[0]
        assert isinstance(command, list)
        assert command == ["docker", "inspect", "--format", "{{json .}}", "a" * 64]
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps(
                {
                    "Id": "a" * 64,
                    "State": {
                        "Running": running,
                        "Pid": 42 if running else 0,
                        "Status": "running" if running else "exited",
                    },
                    "HostConfig": {"PidMode": ""},
                    "Config": {"Hostname": "a" * 12},
                    "Mounts": [
                        {"Source": str(_fence_dir().parent)}
                        if mounted
                        else {"Source": str(Path.cwd())}
                    ],
                }
            ),
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", inspect)


def test_cross_namespace_operator_requires_stopped_docker_witness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _orphaned_marker()
    with pytest.raises(RuntimeError, match="stopped Docker owner proof"):
        _recover()
    assert path.exists()
    _docker_inspect_stub(monkeypatch, running=True)
    with pytest.raises(RuntimeError, match="remains active"):
        recover_operator_active_fences(
            _fence_dir(),
            service_id=_runtime().plan.service_id,
            role="realtime",
            expected_token=_TOKEN,
            expected_config_hash=_HASH,
            ticket="INC-20261211-001",
            confirm_target_fenced=True,
            confirm_no_inflight_io=True,
            stopped_container_id="a" * 64,
        )
    assert path.exists()


def test_stopped_owner_can_be_archived_only_with_exact_cross_namespace_proof(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _orphaned_marker()
    _docker_inspect_stub(monkeypatch)
    archived = recover_operator_active_fences(
        _fence_dir(),
        service_id=_runtime().plan.service_id,
        role="realtime",
        expected_token=_TOKEN,
        expected_config_hash=_HASH,
        ticket="INC-20261211-001",
        confirm_target_fenced=True,
        confirm_no_inflight_io=True,
        stopped_container_id="a" * 64,
    )
    assert len(archived) == 1
    assert not path.exists()
    assert archived[0].exists()
    audit = [
        json.loads(line)
        for line in (_fence_dir() / "operator-recovery.audit.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [entry["phase"] for entry in audit] == ["AUTHORIZED", "COMPLETED"]
    assert all(entry["cross_namespace"] is True for entry in audit)


def test_cross_namespace_recovery_rejects_unbound_owner_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _orphaned_marker()
    record = json.loads(path.read_text(encoding="utf-8"))
    record.pop("container_id_prefix")
    path.write_text(json.dumps(record), encoding="utf-8")
    _docker_inspect_stub(monkeypatch)
    with pytest.raises(RuntimeError, match="cannot be safely reclaimed"):
        recover_operator_active_fences(
            _fence_dir(),
            service_id=_runtime().plan.service_id,
            role="realtime",
            expected_token=_TOKEN,
            expected_config_hash=_HASH,
            ticket="INC-20261211-001",
            confirm_target_fenced=True,
            confirm_no_inflight_io=True,
            stopped_container_id="a" * 64,
        )
    assert path.exists()


def test_cross_namespace_proof_must_match_fence_mount(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _orphaned_marker()
    _docker_inspect_stub(monkeypatch, mounted=False)
    with pytest.raises(RuntimeError, match="mounted volume"):
        recover_operator_active_fences(
            _fence_dir(),
            service_id=_runtime().plan.service_id,
            role="realtime",
            expected_token=_TOKEN,
            expected_config_hash=_HASH,
            ticket="INC-20261211-001",
            confirm_target_fenced=True,
            confirm_no_inflight_io=True,
            stopped_container_id="a" * 64,
        )
    assert path.exists()


def test_owner_marker_records_only_verifiable_docker_hostname(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = _runtime()
    monkeypatch.setenv("HOSTNAME", "b" * 12)
    runtime.journal.claim_fence("realtime", runtime.source)
    owner = json.loads(_paths(runtime)[0].read_text(encoding="utf-8"))
    assert owner["container_id_prefix"] == "b" * 12


def test_deployment_must_not_override_sink_container_identity() -> None:
    source = Path(__file__).resolve().parents[2] / "deploy" / "compose.yaml"
    compose = source.read_text(encoding="utf-8")
    sink_section = compose.split("\n  sink:\n", 1)[1].split("\n  storage:\n", 1)[0]
    assert "hostname:" not in sink_section


def test_reliable_operator_cannot_release_with_stale_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hashlib import sha256

    from sink_service.infrastructure.recovery_window import save_window

    runtime = _runtime()
    path = _paths(runtime)[0]
    pid, start = _dead_identity()
    _marker(
        path,
        phase="active",
        role="reliable",
        token=_TOKEN,
        owner_pid=pid,
        owner_start=start,
        worker_pid=pid,
        worker_start=start,
    )
    proof = tmp_path / "evidence.json"

    def recover() -> tuple[Path, ...]:
        return recover_operator_active_fences(
            _fence_dir(),
            service_id=runtime.plan.service_id,
            role="reliable",
            expected_token=_TOKEN,
            expected_config_hash=_HASH,
            ticket="INC-20261224-001",
            confirm_target_fenced=True,
            confirm_no_inflight_io=True,
            settlement_evidence=proof,
        )

    with pytest.raises(FileNotFoundError):
        recover()
    snapshot = save_window(path, [])
    evidence = {"ticket": "INC-20261224-001", "window_sha256": "stale", "decisions": []}
    proof.write_text(json.dumps(evidence))
    with pytest.raises(ValueError, match="incomplete or stale"):
        recover()
    assert path.exists()
    evidence["window_sha256"] = sha256(snapshot.read_bytes()).hexdigest()
    proof.write_text(json.dumps(evidence))
    uid = path.stat().st_uid
    with monkeypatch.context() as changed:
        changed.setattr(os, "geteuid", lambda: uid + 1)
        with pytest.raises(PermissionError, match="service UID"):
            recover()
    assert path.exists() and not list(_fence_dir().glob("*.settled.json"))
    archived = recover()
    ledger = next(_fence_dir().glob("*.settled.json")).stat()
    assert ledger.st_uid == uid and ledger.st_mode & 0o777 == 0o600
    assert archived[0].exists() and not path.exists()
    assert (_fence_dir() / f"{_TOKEN}.decisions.json").is_file()


@pytest.mark.parametrize(
    "records", [[], {}, "", [{"sequence": 1, "durable": "d", "stream": "s", "config_hash": _HASH}]]
)
def test_invalid_window_cannot_authorize_recovery(tmp_path: Path, records: object) -> None:
    """损坏清单不能当作空窗口或完整源责任。"""
    from hashlib import sha256

    from sink_service.infrastructure.recovery_window import approve_window

    snapshot = tmp_path / f"{_TOKEN}.pending.json"
    snapshot.write_text(
        json.dumps(
            {
                "service_id": "s",
                "config_hash": _HASH,
                "owner_sha256": sha256(_TOKEN.encode()).hexdigest(),
                "records": records,
            }
        )
    )
    proof = tmp_path / "proof.json"
    decisions = (
        [
            {
                "record": row,
                "state": "NOT_WRITTEN",
                "confirmed_not_written": True,
                "reference": "fixture",
            }
            for row in records
        ]
        if isinstance(records, list)
        else []
    )
    proof.write_text(
        json.dumps(
            {
                "ticket": "test",
                "window_sha256": sha256(snapshot.read_bytes()).hexdigest(),
                "decisions": decisions,
            }
        )
    )
    with pytest.raises(ValueError, match="invalid reliable"):
        approve_window(tmp_path, "s", _TOKEN, _HASH, proof, "test")
    assert not list(tmp_path.glob("*.settled.json"))


@pytest.mark.parametrize(
    ("sequence", "epoch"),
    [(True, "s/d"), (1.0, "s/d"), (1, "s/d"), (1, None), (1, ""), (1, "None/d"), (1, "s/None")],
)
def test_decision_requires_exact_sequence_type(
    tmp_path: Path, sequence: object, epoch: str | None
) -> None:
    """结算要求源流和 Durable 代次完整，且证明中的序号为原整数。"""
    from hashlib import sha256

    from sink_service.infrastructure.recovery_window import approve_window

    row = {
        "delivery": "history",
        "durable": "d",
        "stream": "s",
        "config_hash": _HASH,
        "sink": "k",
        "topic": "t",
        "cluster_id": "cluster",
        "topic_id": "topic-id",
        "batch_id": "b",
        "record_id": "r",
        "sha256": "a" * 64,
        "sequence": 1,
    }
    if epoch is not None:
        row["source_epoch"] = epoch
    snapshot = tmp_path / f"{_TOKEN}.pending.json"
    snapshot.write_text(
        json.dumps(
            {
                "service_id": "s",
                "config_hash": _HASH,
                "owner_sha256": sha256(_TOKEN.encode()).hexdigest(),
                "record_count": 1,
                "records": [row],
            }
        )
    )
    proof = tmp_path / "proof.json"
    decision = {
        "record": {**row, "sequence": sequence},
        "state": "NOT_WRITTEN",
        "confirmed_not_written": True,
        "reference": "fixture",
    }
    proof.write_text(
        json.dumps(
            {
                "ticket": "test",
                "window_sha256": sha256(snapshot.read_bytes()).hexdigest(),
                "decisions": [decision],
            }
        )
    )
    if epoch == "s/d" and type(sequence) is int:
        assert approve_window(tmp_path, "s", _TOKEN, _HASH, proof, "test")
        return
    with pytest.raises(ValueError, match="record identity|source epoch"):
        approve_window(tmp_path, "s", _TOKEN, _HASH, proof, "test")
    assert not list(tmp_path.glob("*.settled.json"))
    assert not list(tmp_path.glob("*.decisions.json"))


def test_mixed_operator_recovery_keeps_owner_until_all_decisions(tmp_path: Path) -> None:
    """正式入口分次核验，不允许未知责任放行或覆盖已证实位置。"""
    from hashlib import sha256

    from sink_service.infrastructure.recovery_window import load_matches, save_window

    runtime = _runtime()
    marker = _paths(runtime)[0]
    pid, start = _dead_identity()
    _marker(
        marker,
        phase="active",
        role="reliable",
        token=_TOKEN,
        owner_pid=pid,
        owner_start=start,
        worker_pid=pid,
        worker_start=start,
    )
    records = [
        {
            "delivery": "history",
            "durable": "d",
            "stream": "s",
            "config_hash": _HASH,
            "sink": "k",
            "topic": "t",
            "cluster_id": "cluster",
            "topic_id": "topic-id",
            "batch_id": f"b{i}",
            "record_id": f"r{i}",
            "sha256": sha256(str(i).encode()).hexdigest(),
            "sequence": i,
            "source_epoch": "stream/durable",
        }
        for i in (1, 2)
    ]
    snapshot = save_window(marker, records)
    ticket = "INC-20261224-002"
    decisions: list[dict[str, object]] = [
        {
            "record": records[0],
            "state": "MATCHED",
            "partition": 1,
            "offset": 0,
            "reference": "readback",
        },
        {"record": records[1], "state": "UNKNOWN", "reference": "investigating"},
    ]
    proof = tmp_path / "proof.json"
    service = runtime.plan.service_id

    def recover() -> tuple[Path, ...]:
        proof.write_text(
            json.dumps(
                {
                    "window_sha256": sha256(snapshot.read_bytes()).hexdigest(),
                    "ticket": ticket,
                    "decisions": decisions,
                }
            )
        )
        return recover_operator_active_fences(
            _fence_dir(),
            service_id=service,
            role="reliable",
            expected_token=_TOKEN,
            expected_config_hash=_HASH,
            ticket=ticket,
            confirm_target_fenced=True,
            confirm_no_inflight_io=True,
            settlement_evidence=proof,
        )

    with pytest.raises(ValueError, match="unknown reliable"):
        recover()
    assert marker.exists() and not load_matches(_fence_dir(), service)
    decisions[1].update(state="NOT_WRITTEN", confirmed_not_written=True, reference="independent")
    decisions[0]["offset"] = 1
    with pytest.raises(ValueError, match="conflicting reliable"):
        recover()
    assert marker.exists() and not load_matches(_fence_dir(), service)
    decisions[0]["offset"] = 0
    assert recover()[0].exists() and not marker.exists()
    ledger = load_matches(_fence_dir(), service)
    assert {k: v["state"] for k, v in ledger.items()} == {
        "d/s/1": "MATCHED",
        "d/s/2": "NOT_WRITTEN",
    }


@pytest.mark.parametrize("field", ["cluster_id", "topic_id"])
def test_legacy_window_never_infers_kafka_generation(field):
    from sink_service.infrastructure.recovery_window import _validate_source

    row = {
        "delivery": "delivery",
        "durable": "consumer",
        "stream": "s",
        "config_hash": _HASH,
        "sink": "k",
        "topic": "t",
        "cluster_id": "cluster",
        "topic_id": "topic-id",
        "batch_id": "b",
        "record_id": "r",
        "sha256": "a" * 64,
        "source_epoch": "s/d",
    }
    _validate_source(row)
    del row[field]
    with pytest.raises(ValueError, match="invalid reliable record"):
        _validate_source(row)


def test_consumer_epoch_drift_cannot_authorize_mixed_window():
    from sink_service.infrastructure.recovery_window import _validate_positions

    row = {
        "delivery": "history",
        "durable": "d",
        "stream": "s",
        "config_hash": _HASH,
        "sink": "k",
        "topic": "t",
        "cluster_id": "cluster",
        "topic_id": "topic-id",
        "batch_id": "b",
        "record_id": "r",
        "sha256": "a" * 64,
        "state": "NOT_WRITTEN",
        "source_epoch": "stream/12:31:58.337581",
    }
    matches = {"d/s/1": dict(row, sequence=1), "d/s/2": dict(row, sequence=2)}
    _validate_positions(matches)
    matches["d/s/2"]["source_epoch"] = "stream/12:31:58.337671"
    with pytest.raises(ValueError, match="mixed JetStream"):
        _validate_positions(matches)
