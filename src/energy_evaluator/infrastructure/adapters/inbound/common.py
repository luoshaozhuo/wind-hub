"""EE 公共接口只发布进程事实，业务结果由专用接口查询。"""

import asyncio
import shutil
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import grpc

from contracts import common_pb2 as pb
from contracts import common_pb2_grpc as wire
from core.infrastructure.common_config import active_config, reload_config, watch_status
from core.infrastructure.common_runtime import ProcessIdentity, effective_status, timestamp
from energy_evaluator.infrastructure.adapters.inbound.rpc import Context
from energy_evaluator.infrastructure.service import Service


class Common(wire.CommonServiceServicer):
    def __init__(self, service: Service, identity: ProcessIdentity, methods: set[str]) -> None:
        self.service = service
        self.identity = identity
        self.methods = methods
        self.slots = asyncio.Semaphore(64)

    async def GetServiceInfo(  # noqa: N802
        self, request: pb.Empty, context: Context
    ) -> pb.GetServiceInfoResponse:
        return self.identity.as_response()

    async def GetServiceStatus(  # noqa: N802
        self, request: pb.Empty, context: Context
    ) -> pb.GetServiceStatusResponse:
        status = effective_status(self.service.manager, self.service.state)
        status.dependencies.add(
            name=self.service.tasks.config.options.storage_id,
            dependency_type="Storage",
            health="FAILED"
            if self.service.failed
            else "READY"
            if self.service.tasks.ready
            else "WAITING",
            observed_at=status.observed_at,
        )
        return status

    async def GetCapabilities(  # noqa: N802
        self, request: pb.Empty, context: Context
    ) -> pb.GetCapabilitiesResponse:
        names = {m.name for m in pb.DESCRIPTOR.services_by_name["CommonService"].methods}
        return pb.GetCapabilitiesResponse(
            rpc_names=sorted(names | self.methods),
            features=[
                "watch:service.status",
                "tracking:1",
                "continuous:1",
                "local_results",
                *(
                    ["em_execution"]
                    if self.service.tasks.config.options.HasField("energy_manager_id")
                    else []
                ),
                *(["storage_replay"] if "StartReplay" in self.methods else []),
            ],
        )

    async def GetMetrics(  # noqa: N802
        self, request: pb.GetMetricsRequest, context: Context
    ) -> pb.GetMetricsResponse:
        if request.window_ms or request.scope not in ("", "service"):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "仅支持当前实例指标")
        response = pb.GetMetricsResponse()
        scanner = self.service.scanner
        path = Path(self.service.tasks.config.options.result_path)
        free = (await asyncio.to_thread(shutil.disk_usage, path.parent)).free
        now = timestamp(datetime.now(UTC))

        def operations() -> dict[str, int]:
            ledger = self.service.tasks.ledger
            with ledger.lock:
                return dict(
                    ledger.db.execute(
                        "SELECT state,count(*) FROM ee_operation WHERE state IN "
                        "('RUNNING','QUEUED','PAUSED') GROUP BY state"
                    )
                )

        counts = await asyncio.to_thread(operations)
        for name, value, unit in (
            ("operations_queued", counts.get("QUEUED", 0), "operation"),
            ("operations_running", counts.get("RUNNING", 0), "operation"),
            ("operations_paused", counts.get("PAUSED", 0), "operation"),
            ("processed", scanner.processed if scanner else 0, "record"),
            ("fetch_peak", scanner.peak if scanner else 0, "record"),
            ("disk_free", free, "byte"),
            (
                "running",
                sum(s.state == "RUNNING" for s in self.service.tasks.states.values()),
                "task",
            ),
        ):
            response.metrics.add(name=name, value=value, unit=unit, sampled_at=now)
        return response

    async def GetEvents(  # noqa: N802
        self, request: pb.GetEventsRequest, context: Context
    ) -> pb.GetEventsResponse:
        if request.page_size > 500:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "分页上限 500")
        rows = [
            e
            for e in reversed(tuple(self.service.events))
            if (not request.filter or request.filter == e.error_code)
            and (
                not request.HasField("from_time")
                or request.from_time.ToNanoseconds() <= e.timestamp.ToNanoseconds()
            )
            and (
                not request.HasField("to_time")
                or request.to_time.ToNanoseconds() > e.timestamp.ToNanoseconds()
            )
        ]
        if request.page_token:
            ids = [e.event_id for e in rows]
            if request.page_token not in ids:
                await context.abort(grpc.StatusCode.ABORTED, "事件游标失效")
            rows = rows[ids.index(request.page_token) + 1 :]
        page = rows[: request.page_size or 100]
        return pb.GetEventsResponse(
            events=page, next_page_token=page[-1].event_id if len(page) < len(rows) else ""
        )

    async def Diagnose(  # noqa: N802
        self, request: pb.DiagnoseRequest, context: Context
    ) -> pb.DiagnoseResponse:
        if request.target_id not in ("", self.identity.service_id) or set(request.stages) - {
            "business",
            "ledger",
        }:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "未知诊断对象或阶段")
        result = pb.DiagnoseResponse(overall_status="PASS")

        def check() -> bool:
            ledger = self.service.tasks.ledger
            with ledger.lock:
                return bool(ledger.db.execute("PRAGMA quick_check").fetchone()[0] == "ok")

        for stage in request.stages or ["business", "ledger"]:
            ok = (
                self.service.state == pb.RUNTIME_READY
                if stage == "business"
                else await asyncio.wait_for(
                    asyncio.to_thread(check), (request.timeout_ms or 5000) / 1000
                )
            )
            if not ok:
                result.overall_status = "FAIL"
            result.stages.add(
                stage=stage,
                status="PASS" if ok else "FAIL",
                source=self.identity.service_id,
                observed_at=timestamp(datetime.now(UTC)),
            )
        return result

    async def GetConfig(  # noqa: N802
        self, request: pb.Empty, context: Context
    ) -> pb.GetConfigResponse:
        return active_config(self.service.manager)

    async def ReloadConfig(  # noqa: N802
        self, request: pb.ReloadConfigRequest, context: Context
    ) -> pb.ReloadConfigResponse:
        return await reload_config(self.service.manager, request, context)

    async def Watch(  # noqa: N802
        self, request: pb.WatchRequest, context: Context
    ) -> AsyncIterator[pb.WatchFrame]:
        async for frame in watch_status(
            request,
            context,
            runtime_instance_id=self.identity.runtime_instance_id,
            read_status=self.GetServiceStatus,
            slots=self.slots,
        ):
            yield frame
