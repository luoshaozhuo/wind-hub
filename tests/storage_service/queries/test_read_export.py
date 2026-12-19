"""真实 gRPC 下载已落盘的 Storage 导出，验证流结束、身份和摘要边界。"""

import hashlib
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import grpc
import pytest

from contracts import storage_service_pb2 as pb
from contracts import storage_service_pb2_grpc as rpc
from storage_service.application.tasks import AsyncStorageTasks
from storage_service.infrastructure.adapters.inbound.grpc_server import StorageServicer
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from tests.storage_service.config_factory import build_storage_config

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.mark.asyncio
async def test_download(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    token = uuid4().hex
    owner = "WIND_HUB_STORAGE_OPERATOR_TOKEN"
    monkeypatch.setenv(owner, token)
    readonly = uuid4().hex
    monkeypatch.setenv("WIND_HUB_STORAGE_EE_TOKEN", readonly)
    monkeypatch.setenv("WIND_HUB_STORAGE_EE_FARM_ID", "farm-a")
    base = build_storage_config()
    cfg = base.model_copy(update={"export": base.export.model_copy(update={"root": tmp_path})})
    metadata = (("authorization", "Bearer " + token),)
    database = tmp_path / "tasks.db"
    with MetadataStore(database) as store:

        def completed(
            content: bytes, kind: str = "EXPORT", identity: str = owner
        ) -> pb.ExportReadRequest:
            task = uuid4().hex
            artifact = task + ".csv"
            (tmp_path / artifact).write_bytes(content)
            store.register_task(
                task_id=task,
                request_id=task,
                request_sha256="0" * 64,
                kind=kind,
                wind_farm_id="farm-a",
                owner_id=identity,
            )
            store.set_task_state(task, state="RUNNING")
            store.set_task_state(
                task,
                state="SUCCEEDED",
                artifact_id=artifact,
                size_bytes=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
            )
            return pb.ExportReadRequest(task_id=task, artifact_id=artifact, wind_farm_id="farm-a")

        jobs = AsyncStorageTasks(config=cfg, metadata=store, grouped_history=None, backup=None)
        service = StorageServicer(
            backend=None,
            config=cfg,
            metadata=store,
            wide_query=None,
            wide_aggregation=None,
            grouped_query=None,
            jobs=jobs,
            point_tables=None,
            consumer=None,
            cursor_secret=b"x" * 32,
            config_status=lambda: "",
            metrics=None,
        )
        server = grpc.aio.server()
        rpc.add_StorageServiceServicer_to_server(service, server)
        port = server.add_insecure_port("127.0.0.1:0")
        await server.start()
        try:
            async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
                client = rpc.StorageServiceStub(channel)

                async def read(request: pb.ExportReadRequest) -> bytes:
                    data = bytearray()
                    async for block in client.ReadExport(request, metadata=metadata, timeout=5):
                        assert block.offset == len(data) and 0 < len(block.data) <= 1048576
                        data.extend(block.data)
                    return bytes(data)

                async def reject(request: pb.ExportReadRequest, status: grpc.StatusCode) -> None:
                    with pytest.raises(grpc.aio.AioRpcError) as error:
                        await client.ReadExport(request, metadata=metadata, timeout=5).read()
                    assert error.value.code() == status

                ee = (("authorization", "Bearer " + readonly),)
                for farm, level in [
                    ("farm-a", pb.STORAGE_DATA_LEVEL_PROTOCOL),
                    ("farm-b", pb.STORAGE_DATA_LEVEL_BUSINESS),
                ]:
                    selector = pb.StorageFilter(wind_farm_id=farm, data_level=level)
                    with pytest.raises(grpc.aio.AioRpcError) as error:
                        await client.QuerySamples(
                            pb.QuerySamplesRequest(filter=selector), metadata=ee, timeout=5
                        )
                    assert error.value.code() == grpc.StatusCode.PERMISSION_DENIED
                with pytest.raises(grpc.aio.AioRpcError) as denied:
                    await client.ReadExport(completed(b"secret"), metadata=ee, timeout=5).read()
                assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
                with pytest.raises(grpc.aio.AioRpcError) as duplicate:
                    await client.ReadExport(
                        completed(b"secret"), metadata=ee + metadata, timeout=5
                    ).read()
                assert duplicate.value.code() == grpc.StatusCode.UNAUTHENTICATED
                assert await read(completed(b"")) == b""
                body = b"x" * (1048576 + 11)
                request = completed(body)
                assert await read(request) == body
                assert await read(request) == body
                await reject(completed(b"backup", "BACKUP"), grpc.StatusCode.NOT_FOUND)
                await reject(completed(b"other", identity="other"), grpc.StatusCode.NOT_FOUND)
                request.wind_farm_id = "farm-b"
                await reject(request, grpc.StatusCode.PERMISSION_DENIED)
                request.wind_farm_id = "farm-a"
                artifact = tmp_path / request.artifact_id
                artifact.write_bytes(b"z" * len(body))
                await reject(request, grpc.StatusCode.DATA_LOSS)
                request.artifact_id = "../tasks.db"
                await reject(request, grpc.StatusCode.NOT_FOUND)
                expired = completed(b"expired")
                with sqlite3.connect(database) as db:
                    db.execute(
                        "UPDATE tasks SET finished_at=? WHERE task_id=?",
                        ((datetime.now(UTC) - timedelta(hours=1)).isoformat(), expired.task_id),
                    )
                await reject(expired, grpc.StatusCode.FAILED_PRECONDITION)
                monkeypatch.delenv(owner)
                await reject(request, grpc.StatusCode.UNAUTHENTICATED)
        finally:
            await server.stop(0)
