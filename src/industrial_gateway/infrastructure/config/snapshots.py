"""Read-only Gateway configuration snapshots selected by Configuration Repository."""

from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from core.infrastructure.config import parse_yaml
from core.infrastructure.configuration_repository import DeploymentObserver
from industrial_gateway.application.runtime import ApplicationResult
from industrial_gateway.infrastructure.config.resolution import ResolvedGateway, load_gateway
from industrial_gateway.infrastructure.config.schema import service_path
from industrial_gateway.infrastructure.runtime import GatewayRuntime


@dataclass(frozen=True, slots=True)
class SnapshotFile:
    relative_path: str
    content: bytes
    size_bytes: int
    sha256: str


@dataclass(frozen=True, slots=True)
class SnapshotView:
    snapshot_id: str
    revision: str
    files: tuple[SnapshotFile, ...]
    application_id: str
    apply_results: tuple[ApplicationResult, ...]
    last_error: str


class ConfigSnapshots:
    """Expose read-only selected Service snapshots; Repository owns publication."""

    def __init__(
        self,
        runtime: GatewayRuntime,
        service_file: Path,
        project_root: Path,
    ) -> None:
        self.runtime = runtime
        self.root = project_root.resolve(strict=True)
        self.path = service_path(self.root, service_file)
        self.relative_path = self.path.relative_to(self.root).as_posix()
        self.lock = asyncio.Lock()
        self.runtime_content = self.path.read_bytes()
        self.runtime_revision = runtime.config.revision
        self.observer: DeploymentObserver | None = None
        self.last_error = ""
        self.last_application = ""
        self.last_results: list[ApplicationResult] = []

    def disk(self) -> tuple[ResolvedGateway, bytes]:
        content = self.path.read_bytes()
        document = parse_yaml(content.decode("utf-8"))
        config = load_gateway(
            self.path,
            project_root=self.root,
            candidate_document=document,
        )
        return config, content

    def snapshot_file(self, content: bytes) -> SnapshotFile:
        return SnapshotFile(
            relative_path=self.relative_path,
            content=content,
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
        )

    async def get(self, scope: int, candidate_id: str) -> SnapshotView:
        """Return a consistent Service file for the selected scope."""
        async with self.lock:
            return self._get_locked(scope, candidate_id)

    def _get_locked(self, scope: int, candidate_id: str) -> SnapshotView:
        if scope in {0, 1}:
            config, content = self.disk()
            revision = config.revision
        elif scope == 2:
            content = self.runtime_content
            revision = self.runtime_revision
        elif scope == 3:
            raise ValueError("Configuration Repository owns candidate snapshots")
        else:
            raise ValueError("unknown snapshot scope")
        return SnapshotView(
            snapshot_id=candidate_id or uuid4().hex,
            revision=revision,
            files=(self.snapshot_file(content),),
            application_id=self.last_application,
            apply_results=tuple(self.last_results),
            last_error=self.last_error,
        )

