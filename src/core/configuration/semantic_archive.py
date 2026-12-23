"""Write-once semantic bindings required to interpret historical NATS/Kafka points.

This is durable business provenance, not a Configuration Snapshot, Bundle or
fallback runtime configuration. Each entry has an exact Device/PointTable ID.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from contracts import configuration_pb2 as pb
from core.configuration.semantic_identity import (
    device_config_identity,
    point_table_identity,
)


@dataclass(frozen=True, slots=True)
class SemanticBinding:
    device: pb.RuntimeDevice
    point_table: pb.RuntimePointTable
    device_config_id: str
    point_table_id: str


def _serialized(device: pb.RuntimeDevice, table: pb.RuntimePointTable) -> bytes:
    d = device.SerializeToString(deterministic=True)
    t = table.SerializeToString(deterministic=True)
    return len(d).to_bytes(4, "big") + d + len(t).to_bytes(4, "big") + t


def _deserialize(data: bytes) -> SemanticBinding:
    if len(data) < 8:
        raise ValueError("incomplete immutable semantic binding")
    size = int.from_bytes(data[:4], "big")
    start = 4 + size
    if not 0 < size < 8 * 1024 * 1024 or start + 4 > len(data):
        raise ValueError("invalid semantic Device size")
    table_size = int.from_bytes(data[start : start + 4], "big")
    if not 0 < table_size < 32 * 1024 * 1024 or start + 4 + table_size != len(data):
        raise ValueError("invalid semantic PointTable size")
    device = pb.RuntimeDevice.FromString(data[4:start])
    table = pb.RuntimePointTable.FromString(data[start + 4 :])
    return SemanticBinding(
        device=device,
        point_table=table,
        device_config_id=device_config_identity(device, table),
        point_table_id=point_table_identity(table),
    )


@lru_cache(maxsize=16)
def _verified_ids(data: bytes) -> tuple[str, str]:
    """只缓存按原始字节核验的身份，文件被替换后必须重新验证。"""
    item = _deserialize(data)
    return item.device_config_id, item.point_table_id


class SemanticBindingArchive:
    """Store and resolve source-validated exact semantic pins across restarts."""

    def __init__(self, directory: Path) -> None:
        if not directory.is_absolute():
            raise ValueError("semantic history directory must be absolute")
        self._directory = directory

    def _filename(self, device_config_id: str) -> Path:
        if (
            not device_config_id.startswith("dev_")
            or len(device_config_id) != 68
            or any(ch not in "0123456789abcdef" for ch in device_config_id[4:])
        ):
            raise ValueError("invalid immutable Device semantic ID")
        return self._directory / (device_config_id + ".binding")

    def binding_path(self, device_config_id: str) -> Path:
        """Return a verified historical binding path for native backup copying."""
        path = self._filename(device_config_id)
        if path.is_symlink() or not path.is_file():
            raise ValueError("semantic binding is missing or unsafe")
        return path

    def pin(self, device: pb.RuntimeDevice, table: pb.RuntimePointTable) -> SemanticBinding:
        """Durably pin only after the full source closure has been validated."""
        binding = _deserialize(_serialized(device, table))
        path = self._filename(binding.device_config_id)
        content = _serialized(device, table)
        self._directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if path.is_symlink():
            raise ValueError("semantic archive entry is a symlink")
        if path.exists():
            if path.read_bytes() != content:
                raise ValueError("immutable semantic archive binding differs")
            return binding
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=self._directory, prefix=".semantic-", delete=False
            ) as target:
                temp_path = Path(target.name)
                target.write(content)
                target.flush()
                os.fsync(target.fileno())
            try:
                os.link(temp_path, path)
            except FileExistsError as exc:
                if path.is_symlink() or path.read_bytes() != content:
                    raise ValueError("historical semantic archive collision") from exc
            directory_fd = os.open(self._directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
        return binding

    def load_device(self, device_config_id: str) -> SemanticBinding:
        """Recover exact history by immutable Device content ID without a live DTO."""
        path = self._filename(device_config_id)
        if path.is_symlink():
            raise ValueError("semantic archive entry is a symlink")
        data = path.read_bytes()
        if len(data) <= 256 * 1024:
            device_id, table_id = _verified_ids(data)
            boundary = 4 + int.from_bytes(data[:4], "big")
            binding = SemanticBinding(
                pb.RuntimeDevice.FromString(data[4:boundary]),
                pb.RuntimePointTable.FromString(data[boundary + 4 :]),
                device_id,
                table_id,
            )
        else:
            binding = _deserialize(data)
        if binding.device_config_id != device_config_id:
            raise ValueError("stored Device semantic content hash mismatch")
        return binding

    def load(self, device_config_id: str, point_table_id: str) -> SemanticBinding:
        """Fail closed if source names an unknown or conflicting historical pin."""
        binding = self.load_device(device_config_id)
        if binding.point_table_id != point_table_id:
            raise ValueError("historical Device/PointTable semantic IDs differ")
        return binding
