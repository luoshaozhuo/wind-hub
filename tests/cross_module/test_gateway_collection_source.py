"""使用配置事务内三套 G1 映射和同一采集源验证快速通道。"""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.outbound.dispatch import Limits
from collector.infrastructure.adapters.outbound.redis_sender import RedisSender
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from contracts.redis_frame import Block, Frame
from core.application.runtime_config_model import ConfigSource
from core.infrastructure.redis_wire import _redis_command
from industrial_gateway.infrastructure.redis_input import GatewayInput
from industrial_gateway.infrastructure.runtime import GatewayRuntime
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from tests.support.functional_worlds import prepare

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.redis,
]


@pytest.mark.asyncio
async def test_g1_source_deadline(tmp_path: Path, redis_service: str) -> None:
    root = tmp_path / "g1"
    prepare(root, manager=False)
    db = ConfigurationReader(root / "configuration.sqlite3")
    service = db.get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g1")
    runtime = GatewayRuntime(build_gateway_runtime(ConfigSource(service.config_hash, service)))
    collector = db.get_runtime_config(pb.SERVICE_COLLECTOR, "collector")
    sender = RedisSender(
        collector, collector.collector.redis_targets[0], Limits(), CollectorTelemetry()
    )
    host, port = redis_service.rsplit(":", 1)
    prefix = uuid4().hex
    r, w = await asyncio.open_connection(host, int(port))
    try:
        assert len(service.gateway.inputs) == 3
        for source in service.gateway.inputs:
            source.redis.hostname = host
            source.redis.port = int(port)
            for param in source.redis.target_parameters:
                if param.column == "key_prefix":
                    param.value.string_value = prefix
            gateway = GatewayInput(runtime, source, service.config_hash)
            try:
                for slot in sender.slots:
                    layout = slot.layout
                    d = layout.d
                    if d.task != source.mapping.collector_task_id:
                        continue
                    now = datetime.now(UTC)
                    at = int(now.timestamp() * 1000000)
                    values = tuple(
                        {"d": 1000.0, "?": True, "q": 1, "Q": 1, "s": "x"}[c] for c in d.types
                    )
                    frame = Frame(
                        d.task,
                        d.farm,
                        d.collector,
                        d.task,
                        d.device,
                        d.table,
                        d.level,
                        (),
                        Block(layout.schema, values, at, at, at // 1000 + 500, None),
                    )
                    w.write(
                        _redis_command(
                            "SET",
                            frame.key(prefix),
                            layout.encode(frame),
                            "PXAT",
                            str(at // 1000 + 500),
                        )
                    )
                    assert await r.readline() == b"+OK\r\n"
                await gateway.poll()
                rows = [gateway.store.read(name) for _, name, _, _ in gateway.targets]
                assert rows and all(row.version == 1 for row in rows)
                await gateway.poll()
                for row in rows:
                    assert gateway.store.read(row.variable_id) == row
                    assert row.updated_at and row.stale(
                        row.updated_at + timedelta(milliseconds=500), None
                    )
            finally:
                gateway.reader.close()
    finally:
        w.close()
        await w.wait_closed()
