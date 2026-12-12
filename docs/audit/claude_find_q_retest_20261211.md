# wind-hub FIND-Q 独立复测报告

- 执行：Claude（独立审查、静态检查、模块回归、真实 INT、取证）
- 日期：2026-12-11
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`8871f70f5e8ac0fafb229bbb691ba6b11765ce8c`（fetch 后与远端一致、工作树起始干净）
- 基线报告：`docs/audit/claude_find_o_retest_20261211.md`
- 审查范围：`94a1520a2..8871f70f5`（12 提交/6 文件 +353/−83）
- 证据：`docs/audit/find_q_retest_20261211_evidence/`

## 1. 第一阶段：静态审查

### 1.1 生产变更（2 文件）

**`src/data_generator/application/runtime.py`**（+98/−25）：

| 核查点 | 结论 |
|---|---|
| 多活动 Generation | ✓ `self._active`/`_task` 单例 → `_tasks: dict[str, Task]` + `_target_owners: dict[OutputTarget, str]` + `_device_owners: dict[str, str]` |
| 目标键级所有权 | ✓ `_target_owners` 以 `(gateway_id, variable_id)` 为键（`OutputTarget`），符合 DG 设计 v2_26 §1395 |
| Device 级所有权 | ✓ `_device_owners` 独立占有表，§1394"一个 Device 任一时刻最多关联一个活动 Generation" |
| StartGeneration 原子全量拒绝 | ✓ 全程持 `self._lock`：检查（冲突目标键集+冲突 Device 集）→`writer.claim`（组内全成或全回滚）→登记占有；任一冲突即拒并在消息中**返回冲突键**（§554"有任一冲突则全量拒绝…返回冲突目标键"） |
| StopGeneration 只停指定 Generation | ✓ `stop()` 仅取 `self._tasks[generation_id]`；`shutdown()` 遍历全部 |
| 未收敛 I/O 保留占有 | ✓ `_reconcile_locked` 仅在 task done **且** `not _blocked` 时释放占有；未收敛（`_blocked`）保持 STOPPING/FAILED 且占有不释放（§554"StopGeneration 仅在未收敛 I/O 已安全结束或可信隔离后释放占用"） |
| 旧单例假设残留 | ✓ 全仓检索：DG 包内无残留 `_active`/`_task` 单例调用方；他服务（watchdog/collector/EM）的 `self._task` 为各自无关单例 |

**`src/data_generator/application/output_coordinator.py`**（+107/−30）：

| 核查点 | 结论 |
|---|---|
| 按 Generation 独立持有/续约租约 | ✓ `_claims/_renewers/_rollback_tasks/_lost_leases` 全部改键 `(gateway_id, owner_id)`（owner=generation_id）；`claim()` 按代际登记 `(owner, token, names, endpoint)`，续约用**本代际自己的 token** |
| 同 Gateway 不同目标独立 Lease Token | ✓ 两代际在同 Gateway 各持各的 `response.token`（测试 `test_disjoint_generation_claims_share_gateway_without_token_overwrite` 实证互不覆盖） |
| 不借用其他 Generation 令牌 | ✓ `send`/`_send_chunk` 以 `batch.source_id`（=generation_id，`runtime.py:737` 绑定）查 `(gateway, owner)` 租约；无租约或变量集超出 `claim[2]` → `LEASE_NOT_HELD` 全量拒绝 |
| UNKNOWN/LEASE_LOST/超时安全隔离 | ✓ LEASE_LOST=Gateway 已围栏→确定性释放；UNKNOWN/超时/取消/无效 ACK → `_uncertain_claims`（代际级）+`_unsafe`（网关级）**双层保守隔离**，隔离期直返 `TARGET_QUARANTINED` 不盲目重发；clear rejection 才解除 |
| 释放围栏 | ✓ `release()` 仅释放本代际键；`LEASE_LOST` 视为"旧 token 已被围栏"安全闭合；未释放成功保持 unsafe 由 `_retry_failed_release` 独立重试 |

**观察（非缺陷，记录）**：`_unsafe` 仍为网关级（任一代际 I/O 不确定即隔离整个 Gateway，成功写后解除）——保守方向（fail-closed），极端情况下同 Gateway 的其他代际会被连带暂缓；符合"同设备不得无授权双主站并发写入"的安全优先语义，观察后续实测是否需要细化。

### 1.2 测试变更（4 文件）与 FIND-P

- 新 `tests/data_generator/scenarios/test_generation_target_ownership.py`（+168）：四判据——
  ①三代际目标/Device 不相交并发运行+独立停止+重启；②同目标键冲突**原子全量拒绝**
  （`_target_owners` 归属断言）；③同 Device 不同目标互斥（"device ownership retained"）；
  ④未收敛输出保留目标/Device 占有（settle 后方可再启动）。
- `test_output_backpressure.py`（+57）/`test_gateway_writer_token.py`（±2）：同 Gateway
  双代际独立 token、外来 batch `LEASE_NOT_HELD`、停止一代际不影响另一代际。
- `test_service_status_diagnostics.py`（+4）：**FIND-P 闭合**——`_reliable_engine` 桩补
  `dlq_invalid_batches_total/filtered_ack_*/rejected_batches_total` 四字段（与 §1.3 预测
  的最小修复一致）。

### 1.3 机械格式修复（逐文件记录，无语义改动）

| 文件 | 修复 |
|---|---|
| `src/data_generator/application/runtime.py` | E501：冲突消息 f-string 折行为两段连接（消息文本不变）+ ruff format 归一 |
| `src/data_generator/application/output_coordinator.py` | ruff format 归一 |
| `tests/data_generator/scenarios/test_generation_target_ownership.py` | I001 导入排序（`ruff check --fix`）+ ruff format 归一 |

## 2. 静态门禁与收集

| 项 | 结果 |
|---|---|
| ruff check | 0（All checks passed，修复后） |
| ruff format | 0（812 files formatted，修复后） |
| mypy | 0（396 files） |
| lint-imports | 23 kept / 0 broken |
| compileall | PASS |
| structure | PASS（294 test files） |
| 收集 | **3009**（+5）RC=0 |

## 3. 第二阶段：模块回归

| 批次 | 结果 |
|---|---|
| `tests/data_generator` + `tests/contracts`（DG 全量+契约/proto 生成） | **505 passed** |
| `tests/industrial_gateway` + sink 诊断/reliable metrics | **163 passed** |
| Phase-2 场景定点（4 所有权用例 + FIND-P 套件） | **10 passed** |

Phase-2 特别验证逐项：

| 场景 | 证据 |
|---|---|
| 三代际并发启动（不相交） | `test_disjoint_targets_and_devices_run_and_stop_independently`（`len(runtime._tasks)==3`） |
| 相同目标键冲突全量拒绝 | `test_conflicting_target_rejected_atomically` |
| 相同 Device 冲突 | `test_same_device_with_distinct_targets_is_exclusive` |
| 同 Gateway 不同目标独立租约/令牌 | `test_disjoint_generation_claims_share_gateway_without_token_overwrite` |
| 停止一代际不影响其他 | 同上两用例（stop first → others SUCCESS） |
| 不借用其他 Generation 令牌 | 外来 owner batch → `LEASE_NOT_HELD` |
| 故障/取消/超时/未收敛安全释放 | `test_unsettled_generation_keeps_target_and_device_ownership` + `test_logical_timeout_is_unknown_and_quarantines_gateway` 等背压矩阵 |
| FIND-P 恢复 | `tests/sink_service/test_service_status_diagnostics.py` 全绿 |

## 4. 第三阶段：真实 INT（run 20261211-fq01）

### 4.1 供给与签发（run 20261211-fq01）

- OCI `windhub-int:8871f70f5` 以 `deploy/Dockerfile` 重建并传 `WIND_HUB_SOURCE_SHA`
  （`org.opencontainers.image.revision`==`8871f70f5e8ac0fafb229bbb691ba6b11765ce8c`
  == 目标 HEAD）。
- 全新隔离栈（3 compose 项目 + 专属网络 + 14 容器）；`prepare_iec104_history_supply`
  产出可靠任务/历史路由（**对草稿零改写**——我的草稿生成器已直接输出可靠主题，
  供给工具确认幂等）。
- 活栈确定性推导（`historical_point_readable` 投影 + `WideSchema.build`）与草稿
  **零差异**（`excluded=['active_power_setpoint']`，qindex=0）；Manifest 签发
  `INT_SOURCE_SHA=8871f70f5…`、`INT_CONFIG_HASH=45b5035b…`（sign.log）。

### 4.2 供给时序故障与恢复（执行面，如实记录）

首轮战役 INT-003×3 以 `904 Database not exist` 快速失败——诊断为**供给脚本时序缺陷**
（我的工具链）：`setup_stack.sh` 在业务栈启动**之后**才创建 JetStream 流与 Kafka 主题：

1. Sink 可靠面冷启动遇 `NotFoundError: stream not found` → fail-closed 且**无重试**
   （`reliable_runtime.py:225`），可靠交付路由（power_history_sim/int_i104_history）
   全部未装配 → 历史链断（storage persisted_rows=0）。
2. 重启 sink 被跨重启围栏守卫拒绝（`previous I/O not released`）：残留 Boot-1 的
   `phase:"active"` 围栏标记（其 worker 死于流查询、**从未触及原生 I/O**，日志实证）；
   设计规定 active 证据"永不静默清除"（`_recover_safe_fences_locked` 仅接受
   reserved/clean）→ 操作方证实无在途 I/O 后清理该单一陈旧标记，重启即恢复。
3. 恢复后历史链全通：库自动创建、`int_i104_history` delivered 1233 行（received
   3699=3 点/行）、四计数器全 0、7 稳定表×1234 行（收口快照 evidence_probe.txt）。

移交（见 §6）：**FIND-S**（P2，生产健壮性）：可靠面对启动期流缺失无有界重试；
active 围栏期刊的恢复仅靠操作方手工清除、无 CLI 入口。

### 4.3 Phase-3 正式结果

**战役1**（冷链）：mixed 越过 FIND-Q 旧断点（三代际并发启动**全部受理**、各自完成
观测），但败于后置采样窗断言（line 246，spread 108.7s>30s）；INT-003×3 败于 §4.2
冷启动（DB 未建）。

**战役2**（历史链恢复后，严格串行）：

| 用例 | 结果 | 耗时 | 证据 |
|---|---|---|---|
| INT-003[modbus] | **PASS** | 68.78s（×3） | 历史出口真值×{Kafka→Storage RPC, TDengine SQL} 双物理读回不退化 |
| INT-003[iec104] | **PASS** | 同上 | 同上 |
| INT-003[ads] | **PASS** | 同上 | 同上 |
| **mixed 三协议并发** | **PASS** | 28.74s | 三代际并发起停、同窗观测、三独立 batch_id、设备/主题/Redis 键互不别名 |
| 租约生命周期探针 | **PASS** | — | 见 §4.4 |

mixed 采样窗波动定性（FIND-R，P2 测试健壮性）：三代际**源侧并发实证**——录制首样本
04:53:25.561/562/563（**1.2ms 离散**）；战役1 的 108s 离散来自 ADS 锯齿动力学下
"同一真值行同时匹配 Redis+GI 末批"的时序运气（1s 窗波动均值 1.06、最大 5.47，容差
0.001/0.5%）——观测窗断言并非源侧并发性的完备代理；战役2 同判据 28.74s 达标。
两轮 1 fail/1 pass 如实并列，交 ChatGPT 评估观测器鲁棒性。

### 4.4 租约与所有权真实 INT 证据（lease_probe.py）

| 断言 | 证据 |
|---|---|
| 三个不相交 Generation 并发启动 | `CONCURRENT_START ×3 accepted=True`（三独立 generation_id） |
| 停止一个不影响其他 | `STOP_ONE iec104=True` 后 modbus/ads 仍 `actual_state: RUNNING` 且各持本代际 `generation_id`（GetDevice 实证） |
| 停止后可再启动共存 | `RESTART iec104 accepted=True`（新代际）与 modbus/ads 并存 |
| 资源/租约完整释放 | `STOP_ALL ×3=True` → `RELEASE_VERIFY ×3 True`（全新启动受理=占有已释放）→ `CLEAN_STOP ×3 True` |
| 目标键/Device 级拒绝语义（模块+实况） | 冲突消息返回完整冲突键清单（`target ownership retained: [(gateway,variable)…]`、`device ownership retained`）——§3 定点用例 + 探针拒绝实证 |

### 4.5 缺陷与移交（交 ChatGPT）

| ID | 级别 | 内容 | 归属 |
|---|---|---|---|
| FIND-R | P2 | mixed 采样窗断言对观测匹配时序敏感：ADS 锯齿动力学下"同一真值行同时匹配 Redis+GI 末批"为运气事件（战役1 108.7s 失败 / 战役2 28.74s 通过；源侧并发 1.2ms 实证无恙）。测试侧 `_matching` 同行多端点判据+30s 窗对快变动力学不鲁棒 | ChatGPT（测试健壮性评估） |
| FIND-S | P2 | Sink 可靠面启动期对 JetStream 流存在性无有界重试（流晚建即永久 fail-closed）；`phase:"active"` 围栏期刊跨重启拒绝自动恢复且无 CLI 操作入口（本轮经日志证实 worker 无原生 I/O 后手工清除恢复） | ChatGPT（生产健壮性/运维路径） |

## 5. 清理与冻结核验

本轮 run 20261211-fq01 资源：提交前 run 范围容器/网络/卷 grep 复核均 NONE
（cleanup.log，CLEANUP_DONE），不影响其他环境；`docs/design/` 零改动。
发行 SQLite `deploy/windhub_configuration.sqlite3` SHA256 `36315622…`、
Vendor JSON `third_party/dc-ems/app/server/data.json` SHA256 `45622fbd…` 双核验不变。
工作树=报告+证据目录+3 文件机械格式修复（§1.3 逐文件记录：runtime.py E501/format、
output_coordinator.py format、test_generation_target_ownership.py I001+format）。

## 6. 最终裁决

```ini
STATIC_CHECK = PASS
DG_MODULE_REGRESSION = PASS
GATEWAY_LEASE_REGRESSION = PASS
SINK_FIND_P = PASS
FIND_Q_CONCURRENT_START = PASS
FIND_Q_TARGET_OWNERSHIP = PASS
FIND_Q_DEVICE_OWNERSHIP = PASS
FIND_Q_SAFE_SETTLEMENT = PASS
MIXED_PROTOCOL_INT = PASS_WITH_LIMITATIONS
FROZEN_DESIGN_UNCHANGED = PASS
CLEANUP = PASS
READY_FOR_FINAL_E2E = YES_WITH_LIMITATIONS
```

**裁决要点**：**FIND-Q 完全闭合**——全局单活跃锁已按冻结设计 §554/§1394/§1395 改为
目标键级 + Device 级双占有（原子全量拒绝含冲突键清单）；租约按 `(gateway, owner)`
独立持有/续约/释放，外来代际令牌 `LEASE_NOT_HELD`，未收敛 I/O 保留占有，UNKNOWN/
LEASE_LOST/超时双层保守隔离。真实 INT 实证：三代际 1.2ms 内并发起动、mixed PASS、
停一余二持续、重启共存、全停后占有/租约完整释放可再启动。FIND-P 闭合（fixture 最小
修复）。残余（不阻断进终验，交 ChatGPT）：FIND-R（mixed 观测窗时序敏感性，1 fail/
1 pass 如实并列）、FIND-S（可靠面启动期流依赖无重试 + active 围栏操作方恢复路径）。
DCEMS=NOT_RUN（本轮聚焦 FIND-Q 未部署）。
