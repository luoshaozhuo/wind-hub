"""EE 专用 RPC。由受信令牌映射身份，逐次校验方法、风场和对象。"""

import asyncio
import hmac
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

import grpc

from contracts import energy_evaluator_pb2 as pb
from contracts import energy_evaluator_pb2_grpc as wire
from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError
from energy_evaluator.infrastructure.adapters.outbound.queries import Queries

type Context = grpc.aio.ServicerContext[Any, Any]


@dataclass(frozen=True)
class Access:
    """身份由部署端绑定，写权限按方法分离。"""

    grant: Grant
    methods: frozenset[str]


class Replay(Protocol):
    def submit(
        self, method: str, request: pb.RangeRequest, access: Access, recheck: Callable[[], None]
    ) -> pb.Operation: ...
    def get(self, key: pb.OperationKey, access: Access, cancel: bool = False) -> pb.Operation: ...
    def listing(self, req: pb.OperationQuery, access: Access) -> pb.OperationPage: ...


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
        except OverflowError:
            await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "操作队列或范围超限")
        except ValueError:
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

    def _operations(self) -> Replay:
        if not self.replay:
            raise RuntimeError("操作调度器未就绪")
        return self.replay

    async def StartReplay(self, request: pb.RangeRequest, context: Context) -> pb.Operation:  # noqa: N802
        return await self._run(
            context,
            "StartReplay",
            lambda a, check: self._operations().submit("StartReplay", request, a, check),
        )

    async def DeleteResults(self, request: pb.RangeRequest, context: Context) -> pb.Operation:  # noqa: N802
        return await self._run(
            context,
            "DeleteResults",
            lambda a, check: self._operations().submit("DeleteResults", request, a, check),
        )

    async def GetOperation(self, request: pb.OperationKey, context: Context) -> pb.Operation:  # noqa: N802
        return await self._run(
            context, "GetOperation", lambda a, check: self._operations().get(request, a)
        )

    async def ListOperations(  # noqa: N802
        self, request: pb.OperationQuery, context: Context
    ) -> pb.OperationPage:  # noqa: N802
        return await self._run(
            context, "ListOperations", lambda a, check: self._operations().listing(request, a)
        )

    async def CancelOperation(self, request: pb.OperationKey, context: Context) -> pb.Operation:  # noqa: N802
        return await self._run(
            context, "CancelOperation", lambda a, check: self._operations().get(request, a, True)
        )
