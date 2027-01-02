"""Application Gateway output coordination with bounded I/O and UNKNOWN isolation."""

from __future__ import annotations

import asyncio
import math
import time
from collections import defaultdict, deque
from collections.abc import Sequence
from typing import Any

from data_generator.application.ports.gateway_rpc import (
    Columns,
    GatewayCallError,
    GatewayRpcPort,
    GatewayVariableResult,
)
from data_generator.domain.model import (
    DataBatch,
    DeliveryResult,
    DeviceFrame,
    GeneratorError,
    OutputTarget,
    Scalar,
)
from data_generator.domain.scenario import Scenario

_CATALOG_WORKERS = 8
_CLEAR_REJECTION_CODES = frozenset(
    {"INVALID_ARGUMENT", "NOT_FOUND", "PERMISSION_DENIED", "UNAUTHENTICATED", "FAILED_PRECONDITION"}
)


class GatewayOutputCoordinator:
    """Serialize each Gateway independently and hold its permit until native completion."""

    def __init__(
        self,
        rpc: GatewayRpcPort,
        timeout: float = 3.0,
        max_points: int = 1000,
        max_inflight: int = 1,
    ) -> None:
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Gateway timeout must be positive and finite")
        if max_points <= 0 or max_inflight <= 0:
            raise ValueError("Gateway resource bounds must be positive")
        self._timeout = timeout
        self._rpc = rpc
        self._max_points = max_points
        # 表 4-2 的配额按逻辑 Gateway 分配，共用 RPC 地址也不共享许可。
        # 只有持租约的目标能申请许可，总在途数受活动 Gateway 数和单目标配额约束。
        self._available: defaultdict[str, asyncio.BoundedSemaphore] = defaultdict(
            lambda: asyncio.BoundedSemaphore(max_inflight)
        )
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._pending: set[asyncio.Future[Any]] = set()
        self._unsettled: dict[str, asyncio.Future[Any]] = {}
        self._settled_callbacks: set[str] = set()
        self._unsafe: set[str] = set()
        self._lost_leases: set[tuple[str, str]] = set()
        self._uncertain_claims: set[tuple[str, str]] = set()
        self.rpc_durations: deque[tuple[float, str, float]] = deque(maxlen=4096)
        self.last_native_results: dict[OutputTarget, DeliveryResult] = {}
        self.native_started: dict[str, int] = defaultdict(int)
        self._clean: dict[
            tuple[str, str], tuple[tuple[GatewayVariableResult, ...], tuple[DeliveryResult, ...]]
        ] = {}
        self._claims: dict[tuple[str, str], tuple[str, str, tuple[str, ...], str]] = {}
        self._renewers: dict[tuple[str, str], asyncio.Task[None]] = {}
        self._rollback_tasks: dict[tuple[str, str], asyncio.Task[None]] = {}
        self._lease_ms = min(60000, max(10000, math.ceil(timeout * 6000)))

    @property
    def unsafe_gateways(self) -> frozenset[str]:
        """Quarantined Gateway IDs for which completion cannot prove safe release."""
        return frozenset(self._unsafe)

    @property
    def unsettled_gateways(self) -> frozenset[str]:
        """Native calls still in progress, including those that timed out logically."""
        return frozenset(
            name
            for name, task in self._unsettled.items()
            if not task.done() or name not in self._settled_callbacks
        )

    async def wait_settled(self, gateway_ids: frozenset[str], timeout: float) -> bool:
        """Wait no longer than the stop deadline; do not cancel native calls."""
        tasks = [
            task
            for name, task in self._unsettled.items()
            if name in gateway_ids and not task.done()
        ]
        if tasks:
            _, pending = await asyncio.wait(tasks, timeout=timeout)
            if pending:
                return False
        # A completed native RPC can be fenced by a serialized Gateway RELEASE,
        # even if its business result was UNKNOWN. Never replay that batch.
        return not bool(gateway_ids.intersection(self.unsettled_gateways))

    async def validate(self, scenario: Scenario) -> None:
        """Read the real Gateway catalog; never send data before target validation."""
        expected: dict[str, dict[str, str]] = defaultdict(dict)
        for mapping in scenario.mappings:
            key = (mapping.device_id, mapping.point_id)
            expected[mapping.target.gateway_id][mapping.target.variable_id] = str(
                scenario.points[key]["data_type"]
            )

        async def check(gateway_id: str, expected_types: dict[str, str]) -> None:
            endpoint = scenario.gateways[gateway_id]
            found: set[str] = set()
            token = ""
            for _ in range(100):
                try:
                    response = await asyncio.wait_for(
                        self._rpc.list_variables(endpoint, gateway_id, token, self._timeout),
                        timeout=self._timeout,
                    )
                except (GatewayCallError, TimeoutError) as exc:
                    raise GeneratorError(
                        f"Gateway {gateway_id} variable preflight failed: "
                        f"{str(exc) or type(exc).__name__}"
                    ) from exc
                for item in response.variables:
                    required = expected_types.get(item.variable_id)
                    if required is None:
                        continue
                    if item.variable_id in found:
                        raise GeneratorError(
                            f"Gateway {gateway_id} repeated target {item.variable_id}"
                        )
                    if not item.writable or item.data_type != required:
                        raise GeneratorError(
                            f"Gateway {gateway_id} target {item.variable_id}: "
                            f"expected writable {required}, found {item.data_type}"
                        )
                    found.add(item.variable_id)
                token = response.next_token
                if not token:
                    break
            else:
                raise GeneratorError(f"Gateway {gateway_id} catalog page limit")
            missing = set(expected_types) - found
            if missing:
                raise GeneratorError(f"Gateway {gateway_id} missing targets: {sorted(missing)}")

        # 多个逻辑网关共用同一 RPC 服务。只在工作协程领取目录后启动单页计时。
        pending = iter(expected.items())

        async def worker() -> None:
            for name, points in pending:
                await check(name, points)

        workers = [
            asyncio.create_task(worker()) for _ in range(min(len(expected), _CATALOG_WORKERS))
        ]
        try:
            await asyncio.gather(*workers)
        finally:
            for task in workers:
                task.cancel()
            await asyncio.gather(*workers, return_exceptions=True)

    def has_claims(self, owner_id: str) -> bool:
        """Never release in-process ownership while a Gateway still holds our claim."""
        return any(claim[0] == owner_id for claim in self._claims.values())

    async def claim(self, scenario: Scenario, owner_id: str) -> None:
        """Acquire all Gateway groups or roll back every acknowledged group."""
        acquired: list[tuple[str, str]] = []
        by_gateway: dict[str, list[str]] = defaultdict(list)
        for mapping in scenario.mappings:
            by_gateway[mapping.target.gateway_id].append(mapping.target.variable_id)
        try:
            for gateway_id in sorted(scenario.gateways):
                names = tuple(sorted(by_gateway[gateway_id]))
                if not names:
                    continue
                endpoint = scenario.gateways[gateway_id]
                try:
                    response = await asyncio.wait_for(
                        self._rpc.claim(
                            endpoint,
                            gateway_id,
                            owner_id,
                            names,
                            "ACQUIRE",
                            "",
                            self._lease_ms,
                            self._timeout,
                        ),
                        timeout=self._timeout,
                    )
                except (GatewayCallError, TimeoutError) as exc:
                    raise GeneratorError(
                        f"Gateway {gateway_id} target lease acquisition unavailable"
                    ) from exc
                if not response.accepted:
                    raise GeneratorError(
                        f"target ownership conflict {gateway_id}: {response.error_code}"
                    )
                key = (gateway_id, owner_id)
                self._lost_leases.discard(key)
                self._uncertain_claims.discard(key)
                self._claims[key] = (
                    owner_id,
                    response.token,
                    names,
                    endpoint,
                )
                acquired.append(key)
                # Start renewal immediately: acquiring later Gateway groups
                # must not let an earlier reservation expire.
                self._renewers[key] = asyncio.create_task(self._renew(key))
        except BaseException:
            # Cancellation cannot cancel cleanup of an already acquired lease.
            # A task owns each rollback until the Gateway proves it fenced.
            for key in acquired:
                self._unsafe.add(key[0])
                if key not in self._rollback_tasks:
                    task = asyncio.create_task(self._retry_failed_release(key))
                    self._rollback_tasks[key] = task

                    def _forget_rollback(
                        finished: asyncio.Task[None],
                        claim_key: tuple[str, str] = key,
                    ) -> None:
                        if self._rollback_tasks.get(claim_key) is finished:
                            self._rollback_tasks.pop(claim_key)

                    task.add_done_callback(_forget_rollback)
            raise

    async def _retry_failed_release(self, key: tuple[str, str]) -> None:
        """Independently retry an acknowledged acquisition after startup failure."""
        for _ in range(3):
            if key not in self._claims:
                return
            if key[0] not in self.unsettled_gateways:
                try:
                    if await self._release_one(key):
                        return
                except (GatewayCallError, TimeoutError, OSError, RuntimeError):
                    self._unsafe.add(key[0])
            await asyncio.sleep(self._timeout)

    async def _renew(self, key: tuple[str, str]) -> None:
        gateway_id = key[0]
        try:
            while key in self._claims:
                await asyncio.sleep(self._lease_ms / 3000)
                claim = self._claims.get(key)
                if claim is None:
                    return
                owner_id, token, names, endpoint = claim
                try:
                    reply = await asyncio.wait_for(
                        self._rpc.claim(
                            endpoint,
                            gateway_id,
                            owner_id,
                            names,
                            "RENEW",
                            token,
                            self._lease_ms,
                            self._timeout,
                        ),
                        timeout=self._timeout,
                    )
                    if not reply.accepted:
                        self._lost_leases.add(key)
                        self._uncertain_claims.add(key)
                        self._unsafe.add(gateway_id)
                        return
                    # Read-only lease renewal is a controlled re-probe. It
                    # does not replay an earlier UNKNOWN variable update.
                    if gateway_id not in self.unsettled_gateways:
                        self._uncertain_claims.discard(key)
                        self._unsafe.discard(gateway_id)
                except (GatewayCallError, TimeoutError):
                    self._uncertain_claims.add(key)
                    self._unsafe.add(gateway_id)
                    # A transient network fault can recover before lease expiry.
                    # Later renewal is fenced by the Gateway's live token.
                    continue
        except asyncio.CancelledError:
            raise

    async def _release_one(self, key: tuple[str, str]) -> bool:
        gateway_id = key[0]
        claim = self._claims.get(key)
        if claim is None:
            return True
        renewer = self._renewers.pop(key, None)
        if renewer is not None:
            renewer.cancel()
            await asyncio.gather(renewer, return_exceptions=True)
        owner_id, token, names, endpoint = claim
        if gateway_id in self.unsettled_gateways:
            self._unsafe.add(gateway_id)
            return False
        try:
            reply = await asyncio.wait_for(
                self._rpc.claim(
                    endpoint, gateway_id, owner_id, names, "RELEASE", token, 0, self._timeout
                ),
                timeout=self._timeout,
            )
        except (GatewayCallError, TimeoutError):
            self._unsafe.add(gateway_id)
            return False
        if not reply.accepted:
            if reply.error_code == "LEASE_LOST":
                # Old token is definitively fenced by the Gateway.
                self._clean.pop(key, None)
                self._claims.pop(key, None)
                self._uncertain_claims.discard(key)
                self._unsafe.discard(gateway_id)
                return True
            self._unsafe.add(gateway_id)
            return False
        self._clean.pop(key, None)
        self._claims.pop(key, None)
        self._uncertain_claims.discard(key)
        self._unsafe.discard(gateway_id)
        return True

    async def release(self, scenario: Scenario, owner_id: str) -> bool:
        """Release only after source and native I/O settle; fail closed."""
        success = True
        for gateway_id in sorted(scenario.gateways):
            key = (gateway_id, owner_id)
            if key in self._claims:
                success = await self._release_one(key) and success
        return success

    async def send(
        self, scenario: Scenario, batch: DataBatch | DeviceFrame
    ) -> list[DeliveryResult]:
        if (
            isinstance(batch, DeviceFrame)
            and scenario.direct_gateway
            and batch.names == scenario.direct_names
            and batch.device_id == scenario.mappings[0].device_id
            and len(batch.values) <= self._max_points
        ):
            return await self._send_one(
                scenario,
                scenario.direct_gateway,
                (),
                batch.source_id,
                columns=Columns(scenario.direct_ids, batch.values),
            )
        values = {(point.device_id, point.point_id): point.value for point in batch.points}
        groups: dict[str, list[tuple[OutputTarget, Scalar]]] = defaultdict(list)
        priority: set[str] = set()
        for key, target in scenario.output_routes:
            if key in values:
                groups[target.gateway_id].append((target, values[key]))
                if key[0] in batch.updated_devices:
                    priority.add(target.gateway_id)

        async def group(
            gateway_id: str, entries: list[tuple[OutputTarget, Scalar]]
        ) -> list[DeliveryResult]:
            if len(entries) <= self._max_points:
                return await self._send_one(scenario, gateway_id, entries, batch.source_id)
            outcomes: list[DeliveryResult] = []
            for offset in range(0, len(entries), self._max_points):
                outcomes.extend(
                    await self._send_one(
                        scenario,
                        gateway_id,
                        entries[offset : offset + self._max_points],
                        batch.source_id,
                    )
                )
            return outcomes

        # 新安装输入的设备优先发起独立请求，整批仍全部等待并按原顺序结算。
        order = sorted(groups, key=lambda gateway_id: gateway_id not in priority)
        # gRPC aio 会另行调度序列化。分次让出事件循环，避免首个请求
        # 等待其余网关全部构造完消息；不等待前一网关的应答。
        tasks: dict[str, asyncio.Task[list[DeliveryResult]]] = {}
        async with asyncio.TaskGroup() as requests:
            for gateway_id in order:
                if tasks:
                    await asyncio.sleep(0)
                tasks[gateway_id] = requests.create_task(group(gateway_id, groups[gateway_id]))
        return [outcome for key in groups for outcome in tasks[key].result()]

    async def _send_one(
        self,
        scenario: Scenario,
        gateway_id: str,
        entries: Sequence[tuple[OutputTarget, Scalar]],
        owner_id: str,
        *,
        columns: Columns | None = None,
    ) -> list[DeliveryResult]:
        # 多个来源共享同一 Gateway 时，排队等待同样受背压时限约束。
        targets = (
            scenario.direct_targets
            if columns is not None
            else tuple(target for target, _ in entries)
        )
        lock = self._locks[gateway_id]
        try:
            await asyncio.wait_for(lock.acquire(), timeout=self._timeout)
        except TimeoutError:
            return [DeliveryResult(target, "FAILED", "BACKPRESSURE_TIMEOUT") for target in targets]
        try:
            claim_key = (gateway_id, owner_id)
            claim = self._claims.get(claim_key)
            if (
                claim is None
                or not (columns is not None and columns.names == claim[2])
                and not {target.variable_id for target in targets} <= set(claim[2])
            ):
                return [DeliveryResult(target, "FAILED", "LEASE_NOT_HELD") for target in targets]
            if claim_key in self._lost_leases:
                return [DeliveryResult(target, "FAILED", "LEASE_LOST") for target in targets]
            if claim_key in self._uncertain_claims or gateway_id in self._unsafe:
                return [
                    DeliveryResult(target, "FAILED", "TARGET_QUARANTINED") for target in targets
                ]
            prior = self._unsettled.get(gateway_id)
            if prior is not None and (
                not prior.done() or gateway_id not in self._settled_callbacks
            ):
                return [DeliveryResult(target, "FAILED", "TARGET_BUSY") for target in targets]
            self._unsettled.pop(gateway_id, None)
            self._settled_callbacks.discard(gateway_id)
            permits = self._available[gateway_id]
            try:
                await asyncio.wait_for(permits.acquire(), timeout=self._timeout)
            except TimeoutError:
                return [
                    DeliveryResult(target, "FAILED", "BACKPRESSURE_TIMEOUT") for target in targets
                ]
            try:
                endpoint = scenario.gateways[gateway_id]
                started = time.monotonic()
                task = asyncio.create_task(
                    self._rpc.update(
                        endpoint,
                        gateway_id,
                        claim[1],
                        columns
                        if columns is not None
                        else tuple((target.variable_id, value) for target, value in entries),
                        self._timeout * 2,
                    )
                )
            except BaseException:
                permits.release()
                raise
            self.native_started[gateway_id] += 1
            self._unsettled[gateway_id] = task
            self._pending.add(task)

            settled: list[DeliveryResult] = []

            def on_complete(completed: asyncio.Future[Any]) -> None:
                self._pending.discard(completed)
                permits.release()
                self.rpc_durations.append(
                    (time.monotonic(), gateway_id, (time.monotonic() - started) * 1000)
                )
                try:
                    reply = completed.result()
                except GatewayCallError as error:
                    self._clean.pop(claim_key, None)
                    confirmed_rejection = error.status in _CLEAR_REJECTION_CODES
                    fenced = error.status == "FAILED_PRECONDITION"
                    if confirmed_rejection and not fenced:
                        self._uncertain_claims.discard(claim_key)
                        self._unsafe.discard(gateway_id)
                    else:
                        self._uncertain_claims.add(claim_key)
                        self._unsafe.add(gateway_id)
                    for target in targets:
                        self.last_native_results[target] = DeliveryResult(
                            target,
                            "FAILED" if confirmed_rejection else "UNKNOWN",
                            "LEASE_LOST" if fenced else error.status,
                        )
                except BaseException:
                    self._clean.pop(claim_key, None)
                    self._uncertain_claims.add(claim_key)
                    self._unsafe.add(gateway_id)
                    for target in targets:
                        self.last_native_results[target] = DeliveryResult(
                            target,
                            "UNKNOWN",
                            "NATIVE_CALL_UNSETTLED",
                        )
                else:
                    cached = self._clean.get(claim_key)
                    if (
                        cached is not None
                        and cached[0] is reply
                        and len(targets) == len(cached[1])
                        and all(
                            t is prior.target for t, prior in zip(targets, cached[1], strict=True)
                        )
                    ):
                        settled.extend(cached[1])
                        self._uncertain_claims.discard(claim_key)
                        self._unsafe.discard(gateway_id)
                        self._settled_callbacks.add(gateway_id)
                        return
                    self._clean.pop(claim_key, None)
                    received = {item.variable_id: item for item in reply}
                    names = {target.variable_id for target in targets}
                    valid = len(received) == len(reply) and received.keys() == names
                    if valid:
                        self._uncertain_claims.discard(claim_key)
                        self._unsafe.discard(gateway_id)
                    else:
                        self._uncertain_claims.add(claim_key)
                        self._unsafe.add(gateway_id)
                    for target in targets:
                        item = received.get(target.variable_id) if valid else None
                        if item is None:
                            result = DeliveryResult(target, "UNKNOWN", "INVALID_ACK")
                        elif not item.success:
                            result = DeliveryResult(target, "FAILED", item.error_code, item.message)
                        else:
                            # 本次逐项确认成功后才复用不可变的空诊断结果。
                            previous = self.last_native_results.get(target)
                            result = (
                                previous
                                if previous is not None
                                and previous.state == "SUCCESS"
                                and not previous.error_code
                                and not previous.message
                                else DeliveryResult(target, "SUCCESS")
                            )
                            if item.error_code or item.message:
                                self.last_native_results[target] = DeliveryResult(
                                    target, "SUCCESS", item.error_code, item.message
                                )
                                settled.append(result)
                                continue
                        self.last_native_results[target] = result
                        settled.append(result)
                    if valid and all(
                        item.success and not item.error_code and not item.message for item in reply
                    ):
                        self._clean[claim_key] = (reply, tuple(settled))
                self._settled_callbacks.add(gateway_id)

            if task.done():
                # 立即完成的任务不会在 shield 中挂起，必须先结算再读取应答。
                on_complete(task)
            else:
                task.add_done_callback(on_complete)
            try:
                await asyncio.wait_for(asyncio.shield(task), self._timeout)
            except GatewayCallError as error:
                code = error.status
                if code in _CLEAR_REJECTION_CODES:
                    if code == "FAILED_PRECONDITION":
                        self._uncertain_claims.add(claim_key)
                        self._unsafe.add(gateway_id)
                    return [
                        DeliveryResult(
                            target,
                            "FAILED",
                            "LEASE_LOST" if code == "FAILED_PRECONDITION" else str(code),
                            str(error),
                        )
                        for target in targets
                    ]
                self._uncertain_claims.add(claim_key)
                self._unsafe.add(gateway_id)
                return [DeliveryResult(target, "UNKNOWN", str(code)) for target in targets]
            except TimeoutError:
                self._uncertain_claims.add(claim_key)
                self._unsafe.add(gateway_id)
                return [DeliveryResult(target, "UNKNOWN", "RPC_TIMEOUT") for target in targets]
            except asyncio.CancelledError:
                self._uncertain_claims.add(claim_key)
                self._unsafe.add(gateway_id)
                raise

            # 原生完成回调先于 shield 唤醒，正常返回和迟到确认共用一次 ACK 校验。
            if len(settled) != len(targets):
                self._uncertain_claims.add(claim_key)
                self._unsafe.add(gateway_id)
                return [DeliveryResult(target, "UNKNOWN", "INVALID_ACK") for target in targets]
            return settled
        finally:
            lock.release()

    async def drain(self) -> None:
        """Await the native call objects; unsafe results remain isolated."""
        if self._pending:
            await asyncio.gather(*tuple(self._pending), return_exceptions=True)

    async def close(self) -> bool:
        """Bound shutdown; an unresolved native call is never reported as confirmed."""
        settled = True
        if self._pending:
            try:
                await asyncio.wait_for(
                    asyncio.shield(asyncio.gather(*tuple(self._pending), return_exceptions=True)),
                    timeout=self._timeout * 2,
                )
            except TimeoutError:
                settled = False
                self._unsafe.update(self.unsettled_gateways)
        for renewer in self._renewers.values():
            renewer.cancel()
        if self._renewers:
            await asyncio.gather(*self._renewers.values(), return_exceptions=True)
        self._renewers.clear()
        for task in self._rollback_tasks.values():
            task.cancel()
        if self._rollback_tasks:
            await asyncio.gather(*tuple(self._rollback_tasks.values()), return_exceptions=True)
        self._rollback_tasks.clear()
        if self._claims:
            settled = False
        await self._rpc.close()
        return settled and not self._unsafe
