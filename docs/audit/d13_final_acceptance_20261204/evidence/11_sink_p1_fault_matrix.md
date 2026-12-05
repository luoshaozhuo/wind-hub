# 11. Sink 实时交付 P1 故障场景矩阵验收

日期：2026-12-04
分支：`refactor/r4-r6-cleanup-closure-20261203`
范围：仅新增 `tests/`（2 个新文件 + 1 处测试夹具修复），生产代码 `src/` 零改动。

## 0. 被关闭的 P1 现象与根因链

**原始 P1**：Redis 与 G1 实时出口停止更新，而 Kafka Reliable 链路继续运行；只有重启 Sink 才恢复。

**根因链**（由 `git log` 中的修复提交反推并以当前代码证实）：

1. **无界原生写入**：`RealtimeEngine._run`（`src/sink_service/application/realtime.py:344`）等待单目标写入；修复前 `_SerializedTarget.write_batch` 直接 `await self._writer.write_batch(...)` 无超时，Redis/G1 任一原生写挂起即永久卡死该 Delivery 的串行输出（`realtime.py:252` "At most one serial output cycle"），两个实时出口同时停止，Kafka Reliable 独立运行（`src/sink_service/infrastructure/runtime.py:37-67`）不受影响 → 与 P1 现象完全吻合。修复提交 `607bccd7e`（quarantine unsettled realtime target writes）。
2. **死调度器不可见**：调度 Task 异常退出无人观察，只能靠"什么都没更新"的人工发现。同提交补 `delivery_state`/`delivery_error`/`status` 过滤与 `RealtimeEngine._on_task_finished`。
3. **停止/取消吞掉在途 I/O**：shutdown 取消可能丢弃已提交未确认的原生写，或在未结算时关闭原生会话。修复提交 `37e724e02`（retain native I/O ownership on shutdown cancellation）。

**当前代码中的关闭证据**：

| 根因 | 关闭机制 | 代码位置 |
|---|---|---|
| 无界写挂起 | `_SerializedTarget` 预算 `max(2.0, timeout_ms/1000*4)`；超时返回 `TARGET_IO_UNSETTLED` 并把原生操作关入 `_unsettled`；UNKNOWN 结算前拒绝后续写入 | `realtime_runtime.py:54-56, 78-98` |
| 调度器死循环不可见 | `_on_task_finished` 三种终止形态写 `last_error`；`running` 只认活 Task；`delivery_state` 映射 FAILED；`status.delivery_ids` 过滤死循环 | `realtime.py:227-235, 98-100`；`realtime_runtime.py:380-401` |
| 取消/停止吞 I/O | `write_batch` 取消时保留 `_unsettled` 所有权并重抛；`close()` 先 shield 等待在途写结算、容忍已结算失败、拒绝释放仍被隔离的原生会话 | `realtime_runtime.py:61-76, 95-98` |
| 只能重启 Sink | engine `stop()/start()` 两段式重启；`stop_delivery/start_delivery` 可单独复活一个 Delivery，无需重启进程 | `realtime.py:219-249`；`realtime_runtime.py:353-378` |

## 1. 执行结果

| 项 | 结果 |
|---|---|
| 新增测试 | **25**（`test_realtime_fault_matrix.py` 16 + `test_realtime_outlet_faults.py` 9） |
| `tests/sink_service/` 全量 | **201 passed**（176 既有含 2 个夹具修复转绿 + 25 新增） |
| `ruff check tests/sink_service` | PASS |
| `ruff format --check tests/sink_service` | PASS（22 files already formatted，无既有漂移） |
| `mypy src/sink_service --strict` | **Success: no issues found in 29 source files** |
| 新测试稳定性 | delivery 目录重复 40+ 次全绿；早期出现过 1 次（≈1/25）时序 flake，已对 3 处测试放宽时序余量（语义断言不变：60/50 ms 新鲜度窗 → 200 ms / 轮询等待），此后 30+ 次连续全绿 |

**既有基线修复（唯一允许的 tests/ 改动）**：基线 `tests/sink_service` 为 174 passed / 2 failed
（`test_modbus_target_wiring.py` 两用例在 `realtime_runtime.py:275` 抛 `KeyError: 'write_timeout_ms'`）。
冻结配置契约 `Configuration_Service_软件设计_v1_38.md:747-756`（`inst_sink_ext_modbus.write_timeout_ms INTEGER NOT NULL DEFAULT 2000`）与生产代码一致，是测试夹具 `tests/sink_service/modbus/modbus_dto.py` 缺该列（陈旧夹具）。已补 `field("write_timeout_ms", 2000)`，两用例转绿。非生产缺陷。

**测试风格**：pytest + asyncio(auto)；手写 stub/fake 注入 `BatchWriter` 端口（无 mock.patch）；`RedisOutput`/`GatewayOutput` 为生产适配器，对端为脚本化 RESP TCP peer / 手写 gRPC Servicer（真回环传输、假对端，标 `mock_service`）；全部确定性（事件驱动 + ≤0.25 s tick，无长 sleep、无 xfail/skip）。

## 2. 场景矩阵

图例：新 = 本次新增测试；既有 = 已有测试覆盖（给出引用）。

### 场景 1 Writer 长时间挂起（slow writer）— PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_hung_native_write_is_quarantined_and_other_outlet_keeps_delivering` | 挂起写在预算（2.0 s）内返回 `TARGET_IO_UNSETTLED`；调度器持续循环（target 调用计数递增）且 `running` 保持 True；挂起期间第二个出口正常确认；UNKNOWN 期间原生写恰 1 次（不风暴）；结算后重试恰好确认 1 次（`delivered_total==1`、`write_success_total==1`、`dropped_total==0`、`failed_total==0`、证据恰 1 条） | `realtime_runtime.py:55, 78-98`；`realtime.py:251-387, 103-118` |
| 新 `test_slow_writer_delays_its_own_cycles_but_settles_every_sample_once` | 慢于周期（100 ms vs 20 ms）的写入不重叠（`max_active==1` 单串行 owner）、每样本恰好确认一次、3 键证据齐全 | `realtime.py:252, 359-377` |
| 既有 `test_realtime_cache.py` 5-8（饱和合并/恢复/STOP 不多写） | 心跳合并与事件路径 | `realtime.py:251-287` |

### 场景 2 Redis 超时和断联 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_redis_write_timeout_settles_nothing_then_recovers_on_reconnect` | 生产 `RedisOutput` 对静默对端按 `write_timeout_ms` 超时返回 **零确认** 结果（delivered/settled 皆空，"脚本可能已执行"不伪造确认）；死会话拆除后下次写自动重连恢复 | `realtime_adapters.py:151-162, 250-257, 84-124` |
| 新 `test_redis_dropped_connection_returns_error_outcome_and_recovers` | 断联返回非空 error 结果（"unexpected Redis batch response"）不抛异常；重连恢复 | `realtime_adapters.py:158-159, 250-257` |
| 新 `test_redis_connect_refusal_is_retried_until_the_endpoint_returns` | 引擎 + 真 `RedisOutput`：连接拒绝异常被 `_run` 捕获（`last_error` 非空、`running` True、不死锁），30 ms 周期持续重试，端点恢复后确认 `refused-1` | `realtime.py:355-358, 251-287`；`realtime_runtime.py:89-90` |
| 既有 `test_output_policy.py::test_writer_failure_is_retried_and_then_delivered` | writer 抛异常重试后交付、`failed_total==0`（抛异常的尝试中断周期不计数） | `realtime.py:355-358` |

**"Kafka Reliable 链路不受影响"**：结构性证据——Reliable 是独立运行时/独立任务/独立 broker 资源（`runtime.py:37-67, 92-107`；`reliable_runtime.py:58-291`），与实时 writer 无共享锁或状态；实时故障被限制在各自 engine 的 `_run` except 内不外溢事件循环。行为证据——场景 6 的三出口并行测试中健康出口（代表 reliable 侧输出 owner）在故障全程持续确认。

### 场景 3 G1 gRPC 超时和断联 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_gateway_transport_failure_fails_closed_without_blind_retry` | 生产 `GatewayOutput` 对传输中断返回 `GATEWAY_UPDATE_UNKNOWN`（partial side effects 不盲目重试），置 `_unhealthy`；后续写 fail-closed `GATEWAY_LEASE_UNAVAILABLE`，RPC 恰 1 次 | `gateway.py:204-220, 155-158` |
| 新 `test_gateway_write_timeout_marks_the_lease_unhealthy` | gRPC deadline（`timeout=self._timeout`）→ `GATEWAY_UPDATE_UNKNOWN` + lease 置 unhealthy | `gateway.py:204-211` |
| 新 `test_gateway_result_mismatch_fences_the_lease` | 响应变量集与请求不符 → `GATEWAY_RESULT_MISMATCH` + 围栏（unhealthy） | `gateway.py:221-230` |
| 新 `test_gateway_partial_failure_settles_without_confirming_the_sample` | 部分变量失败：`settled==(0,)` 但 `delivered==()`（不确认）、`failed_attempts==1`、`GATEWAY_PARTIAL` | `gateway.py:232-257` |

**"Redis 出口隔离不受影响"**：场景 6 测试 + 每 target 独立 `_SerializedTarget`（独立锁/预算，`realtime_runtime.py:174-278`）。

### 场景 4 Lease 过期及恢复 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_lease_expiry_rejects_writes_and_reacquire_rebuilds_the_outlet` | RENEW 被拒 → `_renew` 清 token 置 unhealthy（fail-closed，零盲写，`update_calls==1`）；`close()+open()` 重新 ACQUIRE（第 2 次 ACQUIRE）后交付恢复 | `gateway.py:100-117, 155-158, 61-81, 119-134` |
| 新 `test_lease_outage_retains_fresh_samples_and_drops_stale_with_accounting` | **明确的丢弃/保留语义**：断租期间新鲜样本保留在 `_latest` 持续重试（不丢），超期样本被新鲜度扫描显式驱逐且 `dropped_total==1` 记账；租约恢复后仅"keep"被确认 | `realtime.py:289-324, 289-300` |

### 场景 5 Native I/O 取消与实际结算 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_cancelled_target_write_retains_native_io_ownership` | 取消不是负 ACK：在途原生操作 shield 幸存并入 `_unsettled`；UNKNOWN 期间拒绝后续写；结算后所有权排空、新写恢复 | `realtime_runtime.py:95-98, 81-88` |
| 新 `test_close_waits_for_in_flight_native_write_and_survives_its_failure` | `close()` 先等在途写结算（50 ms 后仍未关原生资源），已结算失败也干净关闭（`37e724e02` 语义） | `realtime_runtime.py:61-76` |
| 新 `test_close_refuses_to_release_a_quarantined_native_session` | 原生写永不结算时 `close()` 在预算后抛 `TimeoutError`（隔离仍持原生会话，不伪造释放）；结算后二次 close 干净 | `realtime_runtime.py:68-71` |
| 新 `test_cancelled_scheduler_reports_itself_and_keeps_counters_consistent` | 外部取消调度 Task → `last_error=="Realtime scheduler was cancelled unexpectedly"`；`confirmed_samples==()`、`delivered_total==0`、`dropped_total==0`（不虚报确认、不虚报丢弃） | `realtime.py:227-231, 359-377` |
| 既有 `test_output_policy.py::test_stop_during_pending_change_writes_nothing_extra` | STOP 期间在途变更不补写 | `realtime.py:237-249` |

### 场景 6 单出口失败对其他出口的隔离 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_failing_outlets_never_stall_the_healthy_outlets` | 抛异常出口（Redis 风格）+ fail-closed 出口（Gateway 风格）+ 健康出口并行：健康出口持续确认、`last_error==""`；故障出口调度器仍活、错误证据各自隔离 | `realtime_runtime.py:174-278`（每 target 独立 writer/锁）；`realtime.py:89, 355-358`（错误状态 per-engine） |

### 场景 7 实时缓存 TTL 与时间新鲜度 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_expired_cached_sample_is_evicted_by_the_sweep_and_counted` | 入缓存后过期的样本被 `_run` 扫描在任何写之前驱逐、`dropped_total==1` 记账、writer 零写入、证据为空 | `realtime.py:289-300` |
| 新 `test_fresh_sample_enters_latest_and_engine_max_age_clamps_staleness` | 新鲜样本进入 `_latest`；engine `max_age_ms` 对上游 `max_staleness_ms` 取 min 作用于入缓存新鲜度与线上 TTL（`max_staleness_ms==200` 被钳制） | `realtime.py:129-136, 326-341` |
| 新 `test_preserve_upstream_sample_keeps_original_staleness_on_the_wire` | `preserve_upstream_sample=True` 保持上游 TTL（5000）不钳制 | `realtime.py:336-341` |
| 既有 `test_output_policy.py::test_stale_sample_is_dropped` | 到达即过期被 `_fresh` 拒绝、`dropped_total` 增长 | `realtime.py:129-136, 179-181` |

### 场景 8 调度 Task 异常退出的状态报告 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_on_task_finished_reports_failed_cancelled_and_unexpected_exits` | 三形态全覆盖："Realtime scheduler terminated: …" / "…cancelled unexpectedly" / "…exited without STOP"；STOP 后正常退出不置错误 | `realtime.py:227-235` |
| 新 `test_scheduler_death_is_reported_and_operator_can_restart_the_loop` | **真实死亡路径**（非法 adapter 结果 → LatencyWindow 抛 ValueError 杀死 `_run`）→ `last_error` 上报、`running` False；`stop()+start()` 操作员级恢复（无需重启 Sink） | `realtime.py:374-377`（死亡点）、`latency_window.py:42-43`、`realtime.py:227-235, 237-249, 219-225` |
| 新 `test_dead_delivery_reports_failed_and_never_appears_active` | `CurrentSinkRealtime` 层：死调度器 → `delivery_state=="FAILED"`（非 RUNNING）、`status.delivery_ids` 不含死循环、`delivery_error` 暴露证据 | `realtime_runtime.py:394-401, 380-392, 403-406` |

### 场景 9 停止、重启和资源释放 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_stop_releases_the_scheduler_task_and_start_restarts_without_leaks` | stop 后 `_task is None`、原 Task done、`running` False、stop 后 offer 拒收不计数；stop 幂等；start 重启新 Task 并恢复交付；收尾 `asyncio.all_tasks()` 回到基线（零任务泄漏） | `realtime.py:237-249, 169-170, 219-225` |
| 新 `test_stop_completes_within_the_target_budget_while_native_write_hangs` | 挂起写期间 STOP 由 target 预算界住（实测 <3.5 s，预算 2.0 s），不永久挂死 | `realtime_runtime.py:55, 78-98`；`realtime.py:237-249` |
| 既有 `test_capacity_audit_shutdown.py` ×2 | Reliable 侧 stop 顺序与取消不 ACK 语义 | `reliable_runtime.py:280-284` |

### 场景 10 运行期间的持续真实数据更新 — PASS

| 测试 | 断言要点 | 代码路径 |
|---|---|---|
| 新 `test_sustained_offers_keep_confirming_across_ticks` | 5 波 ×20 点持续 offer，每个观察窗 `delivered_total` 严格递增、零丢弃零错误；收尾 `confirmed_samples` 恰 20 键（每（设备、点位）一条）且全部为最新波次 `w4-*` 证据 | `realtime.py:251-287`（周期调度）、`103-118`（证据面） |

## 3. P1 根因是否关闭：**已关闭**（模块级证据充分）

判定依据：

1. **挂起写不再能停摆出口**——预算 + 隔离 + UNKNOWN 结算门（`realtime_runtime.py:78-98`）由场景 1/5/9 实测；
2. **死调度器必留证据且可恢复**——`_on_task_finished`/`delivery_state`/`status`（`realtime.py:227-235`；`realtime_runtime.py:380-401`）由场景 8 实测；恢复不需要重启 Sink（场景 8/9 实测 `stop()+start()` / `stop_delivery+start_delivery`）；
3. **取消/停止不吞在途 I/O**——所有权保留 + close 结算先于释放 + 隔离会话拒绝 close（`realtime_runtime.py:61-98`）由场景 5 实测；
4. **出口间、实时与 Reliable 间隔离**——结构（独立运行时/独立 target writer）+ 行为（场景 2/6）双重证据；
5. **TTL/丢弃/保留语义有明确记账**——场景 4/7。

残余风险仅在真实部署端到端（真实 Redis/G1/DCEMS、systemd 级重启）未在本矩阵重放，属 e2e/hardware 范畴，不在本任务分母内。

## 4. 缺陷清单（不改 src/，移交裁决）

### P2-1 `RedisOutput` 内部超时的错误证据为空，`on_change` 策略下失去重试标记

- 现象：适配器内部超时（`write_timeout_ms`）以 `str(TimeoutError())` 即空串作为 `BatchOutcome.error` 返回（`realtime_adapters.py:257` `return BatchOutcome((), (), error=str(exc))`；`asyncio` 超时异常默认无消息）。引擎侧 `if outcome.error:`（`realtime.py:379-381`）判空为假 → 不置 `_retry_pending`、`last_error` 无证据。
- 影响：`periodic`/`change_with_heartbeat` 策略按 tick 自愈（不受影响）；纯 `on_change` 策略下超时的变更要等**下一次变更**才被重试（数据仍在 `_latest` 不丢，但交付延迟不受控），且诊断面丢失超时证据。外层 `_SerializedTarget` 仅在 >预算（≥2 s）时兜底 `TARGET_IO_UNSETTLED`，不覆盖适配器自身短超时。
- 复现：`test_realtime_outlet_faults.py::test_redis_write_timeout_settles_nothing_then_recovers_on_reconnect` 的第一段——脚本 peer 挂起 + `timeout_ms=100` → `write_batch` 返回 `error == ""`（delivered/settled 为空，断言只按"零确认"契约校验，未冻结空串行为）。
- 建议：`error=str(exc) or exc.__class__.__name__` 一类的非空兜底；等级 P2（现有部署策略可自愈、非数据丢失）。

### P2-2 引擎对 adapter 结果的延迟字段防御深度不一致，可致调度器死亡（潜伏）

- 现象：`_run` 对 `delivered/settled` 索引非法抛 RuntimeError 且被 try 捕获自愈（`realtime.py:349-358`），但结果处理段（`realtime.py:359-377`）在 try 之外——`successful_latencies_ms` 含负值会经 `LatencyWindow._bin` 抛 ValueError（`latency_window.py:42-43`）**杀死调度 Task**；`successful_latency_weights` 元组形状错误同理（解包异常）。
- 影响：单个非法 adapter 结果停摆一个 Delivery 出口，需 `stop()+start()` 恢复（P1 的"报告+可恢复"兜底已生效，故不构成 P1 复发）。**潜伏**：全部在役适配器产生的延迟均非负（`realtime_adapters.py:223, 846-847`；`gateway.py:244, 255`），无现实触发路径。
- 复现：`test_realtime_fault_matrix.py::test_scheduler_death_is_reported_and_operator_can_restart_the_loop`——stub 返回 `successful_latencies_ms=(-1.0,)` → `last_error=="Realtime scheduler terminated: write latency must be finite and nonnegative"`。
- 建议：把延迟/权重校验收进既有 adapter 结果校验 try 内（与索引校验同级）；等级 P2（潜伏 + 已有报告与恢复路径）。

### 观察（非缺陷）

- `RealtimeEngine.start()` 对"已死但未 stop"的调度器静默 no-op（`realtime.py:220` `if self._task is not None: return`）；恢复必须先 `stop()`。属两段式所有权设计（"cannot start twice"），`delivery_state` 保持 FAILED 可见，不计缺陷。
- 场景 4 的 lease 重建在 writer 层为 `close()+open()`（`gateway.py:61-81`）；`CurrentSinkRealtime` 不在运行中自动重开 writer（全量 stop/start 承担），属明确的运维语义而非缺陷。

## 5. 新增测试清单（25）

`tests/sink_service/delivery/test_realtime_fault_matrix.py`（16）：
1. test_hung_native_write_is_quarantined_and_other_outlet_keeps_delivering
2. test_slow_writer_delays_its_own_cycles_but_settles_every_sample_once
3. test_cancelled_target_write_retains_native_io_ownership
4. test_close_waits_for_in_flight_native_write_and_survives_its_failure
5. test_close_refuses_to_release_a_quarantined_native_session
6. test_cancelled_scheduler_reports_itself_and_keeps_counters_consistent
7. test_failing_outlets_never_stall_the_healthy_outlets
8. test_expired_cached_sample_is_evicted_by_the_sweep_and_counted
9. test_fresh_sample_enters_latest_and_engine_max_age_clamps_staleness
10. test_preserve_upstream_sample_keeps_original_staleness_on_the_wire
11. test_on_task_finished_reports_failed_cancelled_and_unexpected_exits
12. test_scheduler_death_is_reported_and_operator_can_restart_the_loop
13. test_dead_delivery_reports_failed_and_never_appears_active
14. test_stop_releases_the_scheduler_task_and_start_restarts_without_leaks
15. test_stop_completes_within_the_target_budget_while_native_write_hangs
16. test_sustained_offers_keep_confirming_across_ticks

`tests/sink_service/delivery/test_realtime_outlet_faults.py`（9）：
17. test_redis_write_timeout_settles_nothing_then_recovers_on_reconnect
18. test_redis_dropped_connection_returns_error_outcome_and_recovers
19. test_redis_connect_refusal_is_retried_until_the_endpoint_returns
20. test_gateway_transport_failure_fails_closed_without_blind_retry
21. test_gateway_write_timeout_marks_the_lease_unhealthy
22. test_gateway_result_mismatch_fences_the_lease
23. test_gateway_partial_failure_settles_without_confirming_the_sample
24. test_lease_expiry_rejects_writes_and_reacquire_rebuilds_the_outlet
25. test_lease_outage_retains_fresh_samples_and_drops_stale_with_accounting

夹具修复：`tests/sink_service/modbus/modbus_dto.py`（补 `write_timeout_ms` 扩展列，转绿 2 个既有 modbus 接线测试）。
