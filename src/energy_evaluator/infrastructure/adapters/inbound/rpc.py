"""EE 专用 RPC。由受信令牌映射身份，逐次校验方法、风场和对象。"""

import asyncio
import hmac
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

import grpc

from contracts import energy_evaluator_pb2 as pb
from contracts import energy_evaluator_pb2_grpc as wire
from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.application.use_cases.tasks import now_ms
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError
from energy_evaluator.infrastructure.adapters.outbound.queries import Queries, authorized_window

type Context = grpc.aio.ServicerContext[Any, Any]


@dataclass(frozen=True)
class Access:
    """身份由部署端绑定。采用结果与普通复核权限分离。"""

    grant: Grant
    methods: frozenset[str]
    evidence: frozenset[str] = field(default_factory=frozenset)
    adopt: bool = False


class Replay(Protocol):
    """重算独立于调用方等待生命周期。"""

    def start(
        self, req: pb.ReplayRequest, access: Access, *, recheck: Callable[[], None]
    ) -> pb.ReplayStatus: ...
    def get(self, key: pb.ReplayKey, access: Access) -> pb.ReplayStatus: ...


class EvaluationRpc(wire.EnergyEvaluatorServiceServicer):
    def __init__(
        self, tasks: Tasks, credentials: Mapping[str, Access], replay: Replay | None = None
    ) -> None:
        self.tasks = tasks
        self.queries = Queries(tasks.ledger)
        self.credentials = credentials
        self.replay = replay

    def _token(self, context: Context) -> str:
        supplied = [v for k, v in context.invocation_metadata() or () if k == "authorization"]
        if (
            len(supplied) != 1
            or not isinstance(supplied[0], str)
            or not supplied[0].startswith("Bearer ")
        ):
            raise PermissionError
        token = supplied[0][7:]
        if not token.isascii() or len(token) < 32:
            raise PermissionError
        return token

    def _access(self, token: str, method: str) -> Access:
        for secret, access in self.credentials.items():
            if (
                hmac.compare_digest(token, secret)
                and method in access.methods
                and access.grant.farm == self.tasks.config.farm_id
            ):
                return access
        raise PermissionError

    async def _run[T](
        self, context: Context, name: str, work: Callable[[Access, Callable[[], None]], T]
    ) -> T:
        try:
            token = self._token(context)
            access = self._access(token, name)

            def recheck() -> None:
                if self._access(token, name) != access:
                    raise PermissionError

            result = await asyncio.to_thread(work, access, recheck)
            recheck()
            return result
        except PermissionError:
            await context.abort(grpc.StatusCode.PERMISSION_DENIED, "身份或对象权限不足")
        except ConflictError:
            await context.abort(grpc.StatusCode.ABORTED, "请求、游标或结果基准冲突")
        except KeyError:
            await context.abort(grpc.StatusCode.NOT_FOUND, "未找到结果")
        except (ValueError, OverflowError):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "评价请求无效")
        except RuntimeError:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, "评价依赖未就绪")
        except sqlite3.Error:
            await context.abort(grpc.StatusCode.INTERNAL, "评价结果库操作失败")
        raise AssertionError("abort must terminate RPC")

    async def ListEvents(  # noqa: N802
        self, request: pb.EventQuery, context: Context
    ) -> pb.EventPage:
        return await self._run(
            context, "ListEvents", lambda a, _: self.queries.page(request, a.grant)
        )

    async def GetEvent(  # noqa: N802
        self, request: pb.EventKey, context: Context
    ) -> pb.EventDetail:
        return await self._run(
            context, "GetEvent", lambda a, _: self.queries.detail(request, a.grant)
        )

    async def GetStatistics(  # noqa: N802
        self, request: pb.StatisticsQuery, context: Context
    ) -> pb.Statistics:
        return await self._run(
            context, "GetStatistics", lambda a, _: self.queries.statistics(request, a.grant)
        )

    async def ReviewEvent(  # noqa: N802
        self, request: pb.ReviewRequest, context: Context
    ) -> pb.ReviewRecord:
        def review(access: Access, recheck: Callable[[], None]) -> pb.ReviewRecord:
            with self.tasks.ledger.lock:
                self.queries.detail(request.key, access.grant)
                if not set(request.evidence_refs) <= access.evidence:
                    raise PermissionError
                recheck()
                return self.tasks.ledger.review(
                    request, actor=access.grant.actor, adopt=access.adopt, at=now_ms()
                )

        return await self._run(context, "ReviewEvent", review)

    async def SetTaskState(  # noqa: N802
        self, request: pb.TaskAction, context: Context
    ) -> pb.TaskState:
        def apply(access: Access, recheck: Callable[[], None]) -> pb.TaskState:
            with self.tasks.ledger.lock:
                recheck()
                return self.tasks.apply(request, access.grant)

        return await self._run(context, "SetTaskState", apply)

    async def GetTaskState(  # noqa: N802
        self, request: pb.TaskKey, context: Context
    ) -> pb.TaskState:
        return await self._run(
            context, "GetTaskState", lambda a, _: self.tasks.get(request, a.grant)
        )

    async def StartReplay(  # noqa: N802
        self, request: pb.ReplayRequest, context: Context
    ) -> pb.ReplayStatus:
        def start(access: Access, recheck: Callable[[], None]) -> pb.ReplayStatus:
            authorized_window(access.grant, request.scope)
            if not set(request.evidence_refs) <= access.evidence:
                raise PermissionError
            if self.replay is None:
                raise RuntimeError
            return self.replay.start(request, access, recheck=recheck)

        return await self._run(context, "StartReplay", start)

    async def GetReplay(  # noqa: N802
        self, request: pb.ReplayKey, context: Context
    ) -> pb.ReplayStatus:
        def get(access: Access, _: Callable[[], None]) -> pb.ReplayStatus:
            if request.farm_id != access.grant.farm:
                raise PermissionError
            if self.replay is None:
                raise RuntimeError
            return self.replay.get(request, access)

        return await self._run(context, "GetReplay", get)
