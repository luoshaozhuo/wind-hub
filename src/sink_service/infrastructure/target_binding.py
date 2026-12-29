"""Kafka 目标代次绑定。"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import uuid
from contextlib import suppress
from pathlib import Path
from typing import Any

from sink_service.infrastructure.ownership import OwnershipJournal


def _publish(path: Path, data: dict[str, Any]) -> None:
    """同目录原子发布，未完成的临时文件不能成为接管凭据。"""
    temp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    try:
        fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf8") as stream:
            json.dump(data, stream, sort_keys=True, separators=(",", ":"))
            stream.flush()
            # 只变更新建的私有临时文件。旧围栏、证据和挂载目录一律不改权限。
            owner = path.parent.stat()
            if os.geteuid() != owner.st_uid:
                os.fchown(stream.fileno(), owner.st_uid, owner.st_gid)
            os.fchmod(stream.fileno(), 0o600)
            os.fsync(stream.fileno())
        with suppress(FileExistsError):
            os.link(temp, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temp.unlink(missing_ok=True)


def _target_file(directory: Path, service: str, sink: str) -> Path:
    key = hashlib.sha256(json.dumps([service, sink]).encode()).hexdigest()
    return directory / (key + ".target.json")


def _saved_target_binding(directory: Path, service: str, sink: str, topic: str) -> tuple[str, str]:
    """核对目标文件权限与持久绑定。"""
    path = _target_file(directory, service, sink)
    meta = path.lstat()
    if (
        not stat.S_ISREG(meta.st_mode)
        or meta.st_uid != directory.stat().st_uid
        or meta.st_mode & 0o077
    ):
        raise RuntimeError("persisted Kafka generation mismatch")
    row = OwnershipJournal.read_fence(path)
    cluster, target = row.get("cluster_id"), row.get("topic_id")
    if (
        not isinstance(cluster, str)
        or not cluster.strip()
        or not isinstance(target, str)
        or not target.strip()
        or row
        != {
            "service": service,
            "sink": sink,
            "topic": topic,
            "cluster_id": cluster,
            "topic_id": target,
        }
    ):
        raise RuntimeError("persisted Kafka generation mismatch")
    return cluster, target


def verify_target_binding(
    directory: Path, service: str, sink: str, topic: str, epoch: tuple[str, str]
) -> None:
    """首次可信部署只创建一次，任何后继进程均须核对原目标。"""
    expected = {
        "service": service,
        "sink": sink,
        "topic": topic,
        "cluster_id": epoch[0],
        "topic_id": epoch[1],
    }
    if not all(isinstance(v, str) and v.strip() for v in expected.values()):
        raise ValueError("incomplete Kafka identity")
    path = _target_file(directory, service, sink)
    if not path.exists():
        _publish(path, expected)
    if _saved_target_binding(directory, service, sink, topic) != epoch:
        raise RuntimeError("persisted Kafka generation mismatch")
