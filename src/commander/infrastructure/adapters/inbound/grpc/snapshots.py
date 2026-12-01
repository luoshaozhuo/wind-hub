"""Read-only selected Commander configuration snapshots."""

from __future__ import annotations

import asyncio
import fcntl
import hashlib
import os
import re
from pathlib import Path
from uuid import uuid4

import yaml

from commander.application.service_lifecycle import CommanderService
from commander.infrastructure.config.service_settings import load_service_settings
from contracts import common_pb2
from core.application.errors import ConfigError
from core.configuration.immutable import plain_document
from core.configuration.shared_documents import SharedConfigPaths, SharedDocumentLoader


def snapshot_revision(files: dict[str, bytes]) -> str:
    """Stable digest for a read-only disk snapshot."""
    digest = hashlib.sha256()
    for key, content in sorted(files.items()):
        digest.update(key.encode("utf-8"))
        digest.update(bytes((0,)))
        digest.update(str(len(content)).encode("ascii"))
        digest.update(bytes((0,)))
        digest.update(content)
    return digest.hexdigest()


def _sole_catalog(templates_root: Path, prefix: str) -> Path:
    """Resolve the unique pinned versioned catalog, failing closed on ambiguity."""
    matches = tuple(templates_root.glob(f"{prefix}_v*.yaml"))
    if len(matches) != 1 or matches[0].is_symlink():
        raise ConfigError(f"{prefix}: exactly one pinned catalog is required")
    return matches[0]


class ConfigSnapshots:
    """Read-only disk/runtime snapshots without exposing service secrets."""

    def __init__(self, service: CommanderService, service_config: Path) -> None:
        self._service = service
        self._service_config = service_config.resolve(strict=True)
        if load_service_settings(self._service_config) != service.config_manager.active_settings:
            raise RuntimeError(
                "Commander service YAML changed during startup; restart before serving RPC"
            )
        self._startup_service_content = self._service_config.read_bytes()
        self._root = self._service_config.parent.parent
        self._lock = asyncio.Lock()

    def _relative(self, path: Path) -> str:
        target = path.resolve()
        if not target.is_relative_to(self._root):
            raise ValueError(f"configuration path outside snapshot root: {path}")
        return target.relative_to(self._root).as_posix()

    def _target(self, name: str) -> Path:
        target = (self._root / name).resolve(strict=True)
        if not target.is_relative_to(self._root):
            raise ValueError(f"snapshot name outside root: {name}")
        return target

    def _collect(self) -> dict[str, bytes]:
        """Read service and referenced files in one cooperative shared-lock scope."""
        fd = os.open(self._root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH)
            return self._collect_locked()
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _collect_locked(self) -> dict[str, bytes]:
        settings = load_service_settings(self._service_config)
        paths = (
            self._service_config,
            settings.devices_path,
            _sole_catalog(settings.templates_root, "units_standard"),
            _sole_catalog(settings.templates_root, "business_points_standard"),
        )
        files = {self._relative(path): path.read_bytes() for path in paths}
        documents = SharedDocumentLoader(
            SharedConfigPaths(
                instances=settings.devices_path.parent,
                templates=settings.templates_root,
                devices_file=settings.devices_path,
                load_site=False,
                coordination_root=self._root,
            )
        ).load()
        for definition in documents.devices.values():
            templates = definition.templates
            for item in (
                templates.model,
                templates.protocol,
                templates.point_table,
                *templates.inherited_tables,
            ):
                files[self._relative(item.path)] = item.path.read_bytes()
        refreshed = {name: self._target(name).read_bytes() for name in files}
        if files != refreshed:
            raise RuntimeError("configuration files changed while building disk snapshot")
        verify = SharedDocumentLoader(
            SharedConfigPaths(
                instances=settings.devices_path.parent,
                templates=settings.templates_root,
                devices_file=settings.devices_path,
                load_site=False,
                coordination_root=self._root,
            )
        ).load()
        if documents.revision != verify.revision:
            raise RuntimeError("configuration references changed during disk snapshot")
        return files

    def _runtime_files(self) -> dict[str, bytes]:
        """Serialize effective accepted configuration, including partial device reloads.

        This is a normalized runtime representation rather than original YAML
        formatting; it never substitutes current disk bytes for old bindings.
        """
        manager = self._service.config_manager
        documents = manager.documents
        settings = manager.active_settings
        devices: dict[str, dict[str, object]] = {}
        for device_id, definition in sorted(documents.devices.items()):
            model = definition.templates.model.reference
            item: dict[str, object] = {
                "model": {"id": model.template_id, "version": model.file_version},
                "endpoint": plain_document(definition.endpoint),
                "enabled": definition.enabled,
            }
            if definition.name is not None:
                item["name"] = definition.name
            if definition.protocol_options:
                item["overrides"] = {
                    "protocol_options": plain_document(definition.protocol_options)
                }
            devices[device_id] = item
        files = {
            self._runtime_relative(self._service_config): self._startup_service_content,
            self._runtime_relative(settings.devices_path): yaml.safe_dump(
                {
                    "schema_version": 1,
                    "file_version": documents.devices_file_version,
                    "devices": devices,
                },
                sort_keys=False,
            ).encode("utf-8"),
            self._runtime_relative(
                _sole_catalog(settings.templates_root, "units_standard")
            ): yaml.safe_dump(plain_document(documents.units), sort_keys=False).encode("utf-8"),
            self._runtime_relative(
                _sole_catalog(settings.templates_root, "business_points_standard")
            ): yaml.safe_dump(plain_document(documents.business_points), sort_keys=False).encode(
                "utf-8"
            ),
        }
        for definition in documents.devices.values():
            templates = definition.templates
            for template in (
                templates.model,
                templates.protocol,
                templates.point_table,
                *templates.inherited_tables,
            ):
                files[self._runtime_relative(template.path)] = yaml.safe_dump(
                    plain_document(template.document), sort_keys=False
                ).encode("utf-8")
        return files

    def _runtime_relative(self, path: Path) -> str:
        """Serialize only documents retained by the effective runtime generation.

        Partial device reloads can retain old templates and activate new ones.
        The two generations must be addressed by their original relative
        configuration paths without allowing arbitrary cache-file reads.
        """
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
            raise ValueError("runtime configuration contains a symlink")
        target = path.resolve(strict=True)
        if target.is_relative_to(self._root):
            return target.relative_to(self._root).as_posix()

        manager = self._service.config_manager
        documents = manager.documents
        permitted: set[Path] = {
            manager.active_settings.devices_path.resolve(strict=True),
            _sole_catalog(manager.active_settings.templates_root, "units_standard").resolve(
                strict=True
            ),
            _sole_catalog(
                manager.active_settings.templates_root, "business_points_standard"
            ).resolve(strict=True),
        }
        for definition in documents.devices.values():
            templates = definition.templates
            for item in (
                templates.model,
                templates.protocol,
                templates.point_table,
                *templates.inherited_tables,
            ):
                permitted.add(item.path.resolve(strict=True))
        if target not in permitted:
            raise ValueError(f"configuration path outside effective runtime: {path}")

        # A verified bundle is stored under cache/version/revision/configs.
        # Only sibling generations under the same cache root are eligible.
        cache_root = self._root
        if self._root.name == "configs" and len(self._root.parents) >= 3:
            cache_root = self._root.parents[2]
        for root in target.parents:
            if root.name != "configs" or not root.is_relative_to(cache_root):
                continue
            generation = root.parent
            if not re.fullmatch(r"[a-f0-9]{64}", generation.name):
                continue
            if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", generation.parent.name):
                continue
            if generation.parent.parent != cache_root:
                continue
            relative = target.relative_to(root)
            if relative.parts and relative.parts[0] in {"instances", "templates"}:
                return relative.as_posix()
        raise ValueError(f"configuration path outside active snapshot root: {path}")

    @staticmethod
    def _file(name: str, content: bytes) -> common_pb2.SnapshotFile:
        return common_pb2.SnapshotFile(
            relative_path=name,
            content=content,
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
        )

    async def get(
        self, request: common_pb2.GetConfigSnapshotRequest
    ) -> common_pb2.GetConfigSnapshotResponse:
        async with self._lock:
            if request.scope == common_pb2.SNAPSHOT_SCOPE_CANDIDATE:
                raise ValueError("Configuration Repository owns candidate snapshots")
            if request.scope not in (
                common_pb2.SNAPSHOT_SCOPE_DISK,
                common_pb2.SNAPSHOT_SCOPE_RUNTIME,
            ):
                raise ValueError("unsupported snapshot scope")
            if request.scope == common_pb2.SNAPSHOT_SCOPE_RUNTIME:
                files = self._runtime_files()
                revision = self._service.config_manager.revision
            else:
                # File hashing and reference closure validation may block on I/O.
                files = await asyncio.to_thread(self._collect)
                revision = snapshot_revision(files)
            response = common_pb2.GetConfigSnapshotResponse(
                snapshot_id=str(uuid4()),
                revision=revision,
                files=[self._file(name, content) for name, content in sorted(files.items())],
            )
            if request.scope == common_pb2.SNAPSHOT_SCOPE_RUNTIME:
                manager = self._service.config_manager
                blocked = manager.blocked_devices()
                response.apply_results.extend(
                    common_pb2.ApplicationResult(
                        object_id=str(device_id),
                        status="BLOCKED" if str(device_id) in blocked else "APPLIED",
                        message=manager.device_revision(str(device_id)) or "",
                    )
                    for device_id in sorted(manager.snapshot.site.devices)
                )
                if blocked:
                    response.validation.append(
                        common_pb2.ValidationIssue(
                            path=self._runtime_relative(manager.active_settings.devices_path),
                            code="MIXED_EFFECTIVE_REVISION",
                            message=(
                                "Runtime files are normalized from retained per-device "
                                "bindings; blocked devices have not applied disk changes"
                            ),
                        )
                    )
            return response
