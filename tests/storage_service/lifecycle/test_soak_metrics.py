"""长稳采样使用真实 Common RPC，不启动外部中间件。"""

import asyncio
from unittest.mock import MagicMock

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as rpc
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.infrastructure.service import StorageCommonService
from tests.e2e.test_soak import _interval, _metrics

pytestmark = [pytest.mark.unit, pytest.mark.functional]


async def test_storage_snapshot_and_rates(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证默认快照、非零窗口拒绝、实际间隔和重启边界。"""
    monkeypatch.setenv("WIND_HUB_INT_SOAK", "x" * 32)
    metrics = StorageRuntimeMetrics()
    server = grpc.aio.server()
    service = StorageCommonService("storage", MagicMock(), MagicMock(), metrics, MagicMock())
    rpc.add_CommonServiceServicer_to_server(service, server)
    port = server.add_insecure_port("127.0.0.1:0")
    endpoint = {"endpoint": f"127.0.0.1:{port}", "token_env": "WIND_HUB_INT_SOAK"}
    await server.start()
    try:
        first = await asyncio.to_thread(_metrics, endpoint, storage=True)
        metrics.record_wide_persisted(rows=30, points_per_row=500)
        metrics.record_confirmed_records(4)
        metrics.change_buffer(rows=2, byte_count=64)
        last = await asyncio.to_thread(_metrics, endpoint, storage=True)
        details = last["metric_details"]
        assert len({m["sampled_at"] for m in details.values()}) == 1
        assert details["persisted_points"]["unit"] == "points"
        assert details["buffer_bytes"]["unit"] == "bytes"
        assert last["metrics"]["buffer_bytes"] == 64
        last["monotonic_s"] = first["monotonic_s"] + 2.5
        result = _interval(first, last)
        assert result["per_second"]["persisted_points"] == 6000
        assert result["delta"]["confirmed_records"] == 4
        assert "buffer_rows" not in result["delta"]
        assert "error" in _interval(first, dict(last, instance="other"))
        assert "error" in _interval(last, dict(first, monotonic_s=last["monotonic_s"] + 1))
        async with grpc.aio.insecure_channel(endpoint["endpoint"]) as channel:
            client = rpc.CommonServiceStub(channel)
            assert (
                len((await client.GetMetrics(common.GetMetricsRequest(scope="service"))).metrics)
                == 7
            )
            for request in (
                common.GetMetricsRequest(window_ms=60000),
                common.GetMetricsRequest(scope="farm"),
            ):
                with pytest.raises(grpc.aio.AioRpcError) as exc:
                    await client.GetMetrics(request)
                assert exc.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    finally:
        await server.stop(None)
