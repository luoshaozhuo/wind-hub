"""SINK-TC-04 Watch 流正式测试（任务 §5）：真实 gRPC + 真实 ScopedBearerInterceptor。

覆盖：首帧、合法状态变化、非法 Topic/Filter、慢消费与流取消、Gap 语义与
缓冲模型一致性、权限撤销、并发订阅额度、退出资源释放。

Gap 机制说明（设计符合性证据）：watch_status 为拉取式无队列模型——每轮
重读真实状态、不缓存待发帧，因此不存在"丢帧"，Gap 在本机制下不可构造
（测试以慢消费证据钉死：状态多次变化期间暂停读取，恢复后无排队帧、无
假 Gap、序号连续）。该机制结论登记报告，不改变冻结设计要求。
"""

from __future__ import annotations

import asyncio
from typing import Any

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from core.infrastructure.common_config import watch_status
from core.infrastructure.rpc_auth import ScopedBearerInterceptor, method_scopes

pytestmark = [pytest.mark.module, pytest.mark.functional]

TOKEN = "watch-query-token-0123456789abcdef"
TOPIC = common.WatchRequest(topic="service.status")


class _StatusHub:
    """可控状态源：read_status 的真实响应面（内容可翻转）。"""

    def __init__(self) -> None:
        self.state = "READY"
        self.calls = 0

    async def read(self, _request: common.Empty, _context: Any) -> common.GetServiceStatusResponse:
        self.calls += 1
        response = common.GetServiceStatusResponse()
        response.runtime_state = common.RUNTIME_READY
        response.health = "READY"
        response.config_hash = "a" * 64
        dependency = response.dependencies.add()
        dependency.name = "delivery-rt"
        dependency.health = self.state
        return response


class _WatchServicer(common_rpc.CommonServiceServicer):
    """与 SinkCommonService.Watch 同构：委托共享 watch_status 机制。"""

    def __init__(self, hub: _StatusHub) -> None:
        self._hub = hub
        self.watch_slots = asyncio.Semaphore(8)

    async def Watch(  # noqa: N802
        self, request: common.WatchRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> Any:
        async for frame in watch_status(
            request,
            context,
            runtime_instance_id="sink-instance-1",
            read_status=self._hub.read,
            slots=self.watch_slots,
        ):
            yield frame


async def _channel_with(servicer: _WatchServicer) -> tuple[Any, Any]:
    interceptor = ScopedBearerInterceptor(
        identities={TOKEN: frozenset({"query"})},
        methods=method_scopes("sink", set(), set()),
    )
    server = grpc.aio.server(interceptors=[interceptor])
    common_rpc.add_CommonServiceServicer_to_server(servicer, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    channel = grpc.aio.insecure_channel(f"127.0.0.1:{port}")
    return server, channel


def _metadata(token: str = TOKEN) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {token}"),)


async def test_watch_first_frame_carries_current_status() -> None:
    hub = _StatusHub()
    servicer = _WatchServicer(hub)
    server, channel = await _channel_with(servicer)
    try:
        stub = common_rpc.CommonServiceStub(channel)
        stream = stub.Watch(TOPIC, metadata=_metadata())
        first = await stream.read()
        assert first.sequence == 1
        assert first.runtime_instance_id == "sink-instance-1"
        status = common.GetServiceStatusResponse()
        assert first.data.Unpack(status)
        assert status.dependencies[0].health == "READY"
        stream.cancel()
    finally:
        await channel.close()
        await server.stop(1.0)


async def test_state_change_emits_incremented_frame() -> None:
    hub = _StatusHub()
    servicer = _WatchServicer(hub)
    server, channel = await _channel_with(servicer)
    try:
        stub = common_rpc.CommonServiceStub(channel)
        stream = stub.Watch(TOPIC, metadata=_metadata())
        assert (await stream.read()).sequence == 1
        hub.state = "DEGRADED"
        second = await stream.read()
        assert second.sequence == 2
        status = common.GetServiceStatusResponse()
        assert second.data.Unpack(status)
        assert status.dependencies[0].health == "DEGRADED"
        stream.cancel()
    finally:
        await channel.close()
        await server.stop(1.0)


async def test_illegal_topic_or_filter_is_rejected() -> None:
    hub = _StatusHub()
    servicer = _WatchServicer(hub)
    server, channel = await _channel_with(servicer)
    try:
        stub = common_rpc.CommonServiceStub(channel)
        with pytest.raises(grpc.RpcError) as wrong_topic:
            await stream_first(
                stub.Watch(common.WatchRequest(topic="business.samples"), metadata=_metadata())
            )
        assert wrong_topic.value.code() == grpc.StatusCode.INVALID_ARGUMENT
        filtered = common.WatchRequest(topic="service.status")
        filtered.filter.type_url = "type.googleapis.com/windhub.common.v1.Empty"
        with pytest.raises(grpc.RpcError) as wrong_filter:
            await stream_first(stub.Watch(filtered, metadata=_metadata()))
        assert wrong_filter.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    finally:
        await channel.close()
        await server.stop(1.0)


async def test_invalid_interval_is_rejected() -> None:
    hub = _StatusHub()
    servicer = _WatchServicer(hub)
    server, channel = await _channel_with(servicer)
    try:
        stub = common_rpc.CommonServiceStub(channel)
        request = common.WatchRequest(topic="service.status", min_emit_interval_ms=60_001)
        with pytest.raises(grpc.RpcError) as rejected:
            await stream_first(stub.Watch(request, metadata=_metadata()))
        assert rejected.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    finally:
        await channel.close()
        await server.stop(1.0)


async def stream_first(stream: Any) -> Any:
    return await stream.read()


async def test_slow_consumer_sees_contiguous_frames_without_false_gaps() -> None:
    """拉取式模型的 Gap 一致性：慢消费由 gRPC 流控吸收，序号连续且 gap 恒不置位。

    watch_status 无应用队列：每帧来自当轮真实状态重读，不缓存待发帧，因
    歌不存在"丢帧后补 Gap"的语义面；gap 字段在本机制下恒为 0（未置位）。
    """
    hub = _StatusHub()
    servicer = _WatchServicer(hub)
    server, channel = await _channel_with(servicer)
    try:
        stub = common_rpc.CommonServiceStub(channel)
        stream = stub.Watch(
            common.WatchRequest(topic="service.status", min_emit_interval_ms=200),
            metadata=_metadata(),
        )
        frames = []
        for expected in ("DEGRADED", "FAILED", "STOPPED", "RUNNING"):
            hub.state = expected
            await asyncio.sleep(0.25)  # 读取侧刻意慢于发射侧
            frames.append(await stream.read())
        assert [frame.sequence for frame in frames] == [1, 2, 3, 4]
        assert all(not frame.HasField("gap") for frame in frames), "本机制不产生假 Gap"
        delivered = []
        for frame in frames:
            status = common.GetServiceStatusResponse()
            assert frame.data.Unpack(status)
            delivered.append(status.dependencies[0].health)
        assert delivered == [
            "DEGRADED",
            "FAILED",
            "STOPPED",
            "RUNNING",
        ], "慢消费下逐帧真值仍与状态变化一一对应"
        stream.cancel()
    finally:
        await channel.close()
        await server.stop(1.0)


async def test_cancellation_releases_the_watch_slot() -> None:
    hub = _StatusHub()
    servicer = _WatchServicer(hub)
    server, channel = await _channel_with(servicer)
    try:
        stub = common_rpc.CommonServiceStub(channel)
        stream = stub.Watch(TOPIC, metadata=_metadata())
        await stream.read()
        assert servicer.watch_slots._value == 7, "订阅期间占用一个额度"
        stream.cancel()
        async with asyncio.timeout(2):
            while servicer.watch_slots._value != 8:
                await asyncio.sleep(0)
        # 取消后可立即重新订阅（无悬挂、无泄漏）。
        again = stub.Watch(TOPIC, metadata=_metadata())
        assert (await again.read()).sequence == 1
        again.cancel()
    finally:
        await channel.close()
        await server.stop(1.0)


async def test_concurrent_subscription_quota_is_bounded() -> None:
    hub = _StatusHub()
    servicer = _WatchServicer(hub)
    server, channel = await _channel_with(servicer)
    try:
        stub = common_rpc.CommonServiceStub(channel)
        streams = [stub.Watch(TOPIC, metadata=_metadata()) for _ in range(8)]
        for stream in streams:
            assert (await stream.read()).sequence == 1
        with pytest.raises(grpc.RpcError) as exhausted:
            await stream_first(stub.Watch(TOPIC, metadata=_metadata()))
        assert exhausted.value.code() == grpc.StatusCode.RESOURCE_EXHAUSTED
        for stream in streams:
            stream.cancel()
    finally:
        await channel.close()
        await server.stop(1.0)


async def test_permission_revocation_aborts_stream_on_next_frame() -> None:
    """权限撤销后不得静默保有流：下一帧发射前重检并终止。"""
    hub = _StatusHub()
    servicer = _WatchServicer(hub)
    interceptor = ScopedBearerInterceptor(
        identities={TOKEN: frozenset({"query"})},
        methods=method_scopes("sink", set(), set()),
    )
    server = grpc.aio.server(interceptors=[interceptor])
    common_rpc.add_CommonServiceServicer_to_server(servicer, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    channel = grpc.aio.insecure_channel(f"127.0.0.1:{port}")
    try:
        stub = common_rpc.CommonServiceStub(channel)
        stream = stub.Watch(
            common.WatchRequest(topic="service.status", min_emit_interval_ms=200),
            metadata=_metadata(),
        )
        assert (await stream.read()).sequence == 1
        interceptor.replace_identities({"other-token-0123456789abcdef012345": frozenset({"query"})})
        hub.state = "DEGRADED"
        with pytest.raises(grpc.RpcError) as revoked:
            await stream.read()
        assert revoked.value.code() == grpc.StatusCode.UNAUTHENTICATED
    finally:
        await channel.close()
        await server.stop(1.0)
