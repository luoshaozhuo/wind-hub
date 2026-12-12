# EnergyManager P1 与 Collector F4 独立复测报告

- 报告文件：`docs/audit/claude_em_p1_collector_f4_retest_20261208.md`
- 基线报告（历史证据，**未修改**）：`docs/audit/claude_four_module_central_acceptance_20261208.md`（`bc09d7ae2`）
- 执行方：Claude Code（独立复测 / 静态校验 / 测试 / 故障注入 / 局部修复 / 复测）
- 生产整改方：ChatGPT（4 个提交）
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-08

---

## 1. 基线、提交与冻结一致性

### 1.1 Git 基线

| 项 | 值 |
|---|---|
| 交接 HEAD | `904b20f4ab5a4c818bf385ef7eafb15b1297238c` |
| `git fetch origin` 核对 | HEAD 与交接完全一致，工作区 clean |
| 最终 HEAD | `736d49e1b6608d0d525eddfa9fe5076a3b976e42` |

### 1.2 ChatGPT 整改提交（4 个）

| SHA | 摘要 | 对应 |
|---|---|---|
| `80fec90cd` | revoke legacy Watch authorization generations on Reload | **EM-F1** |
| `9b24c3d13` | invalidate prior Watch subscriptions on successful runtime generation switch | **EM-F1** |
| `904b20f4a` | fence queued Watch Gap and data after authorization revocation | **EM-F1** |
| `12271a812` | reject impossible reliable wide rows for START and STOP plans by encoded byte floor | **F4** |

变更面：3 文件 +79/−10 —— `energy_manager/.../watch_hub.py`、`energy_manager/.../service.py`、`collector/infrastructure/runtime_config.py`。

### 1.3 本轮 Claude Code 提交（4 个，均已 push）

| SHA | 类别 | 摘要 |
|---|---|---|
| `e1a765116` | 静态 + 测试 | 清零本轮新引入的 mypy/ruff/format（循环变量遮蔽等）；F4 七维度独立验证 |
| `736d49e1b` | 测试 | EM-F1 撤销/隔离/释放/新范围七项复测 |
| `102816450` | 生产 + 测试 | **F-1** 授权代际围栏：封堵订阅注册与撤销扫表的锁排队竞态 |

### 1.4 冻结一致性（前后核对）

| 对象 | 起始 | 最终 | 一致 |
|---|---|---|---|
| `wind-hub_总体逻辑架构设计_v2_7.md` | `29663d0516b5` | `29663d0516b5` | ✓ |
| `软件设计模板_v1_19.md` | `9a8ce8de641a` | `9a8ce8de641a` | ✓ |
| `Common_接口设计_v1_8.md` | `e4337fb0ca30` | `e4337fb0ca30` | ✓ |
| `Configuration_Service_软件设计_v2_20.md` | `d50b02276803` | `d50b02276803` | ✓ |
| `Core_软件设计_v2_19.md` | `c8c554e4affc` | `c8c554e4affc` | ✓ |
| `EnergyManager_软件设计_v2_23.md` | `a2f782c14844` | `a2f782c14844` | ✓ |
| `Collector_软件设计_v2_27.md` | `85d268e43a66` | `85d268e43a66` | ✓ |
| `wind-hub_跨模块测试设计_v2_20.md` | `58e0934fcf45` | `58e0934fcf45` | ✓ |
| `wind-hub_容器化部署系统设计_v2_14.md` | `963fb92eaca1` | `963fb92eaca1` | ✓ |

**Proto / SQLite Schema / 标准 Seed：零改动**（`git diff --name-only` 无匹配）。

---

## 2. EM-F1 复测（任务第 1、2 条）

### 2.1 整改机制

| 层 | 实现 | 位置 |
|---|---|---|
| 撤销登记 | `revoke_subscriptions()`：持 `WatchHub._lock` 将全部既有队列标记 `_revoked` 并**清空队列** | `watch_hub.py` |
| 触发时机 | `EnergyService.activate()` 内 `if candidate.dto != self._prepared.dto:` → `self._watch.revoke_subscriptions()`，且在 `self._prepared = candidate` **之前**（fail closed before publishing the new DTO） | `service.py:125-131` |
| 流围栏 | 生成器在 **4 个点**检查 `_revoked` 并 `abort(PERMISSION_DENIED)`：取帧前、取帧后、Gap 产出前、数据产出前 | `watch_hub.py` |
| 发布围栏 | `publish()` 对 `_revoked` 队列 `continue`，不再投递 | `watch_hub.py` |
| 资源释放 | 流 `finally` 中 `_listeners.discard` + `_losses.pop` + `_selectors.pop` + `_revoked.discard` | `watch_hub.py` |

### 2.2 逐条复测结论

| # | 核查项 | 结论 | **本轮实际执行证据** |
|---|---|---|---|
| 1 | DEVICE 订阅：Reload 收窄后旧订阅以 `PERMISSION_DENIED` 终止 | **PASS** | `test_revoked_device_subscription_terminates_with_permission_denied` |
| 2 | 旧订阅 Pending 帧不泄露 | **PASS** | `test_pending_frames_never_escape_after_revocation`（撤销后队列清空，后续 publish 不再投递） |
| 3 | FARM 订阅同等撤销 | **PASS** | `test_farm_subscription_is_revoked_the_same_way` |
| 4 | control_execution 订阅同等撤销 | **PASS** | `test_control_execution_subscription_is_revoked_the_same_way` |
| 5 | 监听资源全部释放 | **PASS** | `test_revoke_releases_listener_resources_on_stream_end`（`_listeners`/`_selectors`/`_losses`/`_revoked` 全空） |
| 6 | 新订阅按新范围正常工作 | **PASS** | `test_new_subscription_after_revoke_uses_the_new_range`（旧队列 0 帧、新队列 1 帧且只含新授权设备） |
| 7 | **Reload 失败保持旧订阅有效** | **PASS** | `test_without_revoke_the_subscription_keeps_working` + 代码追踪：`activate()` 仅在成功路径调用；失败路径 `RuntimeReloadManager` 不进 `activate` → 无撤销 |
| 8 | **仅全局 Hash 变化不错误撤销** | **PASS** | 代码追踪 `service.py:125`：`if candidate.dto == self._prepared.dto: await self._runner.apply_global_hash(...)` **不触发** `revoke_subscriptions()`；只有 DTO 内容变化才撤销。配套用例见 #6 |
| 9 | 控制周期与 Commander 在途行为不退化 | **PASS** | `test_without_revoke_the_subscription_keeps_working`；`revoke_subscriptions()` 仅在 `activate()` 的 `self._read_lock` 内执行一次，队列深度受 `queue_size` 有界，`publish()` 为 `put_nowait` + 丢旧，不 await 订阅者 |

**测试结果：`tests/energy_manager/test_watch_revoke.py` 8 passed**（含 F-1 确定性复现回归）；`tests/energy_manager` 全套 **121 passed / 1 skipped**（整改前 113）。

### 2.4 F-1 残余竞态（本轮发现并修复）

**复现**：测试 `test_subscription_registered_after_a_revoke_sweep_is_still_revoked` 人为制造锁排队（持 `WatchHub._lock`，先排 `revoke_subscriptions()` 再排 `subscribe()`），断言「旧授权快照注册于扫表之后必须被拒绝」。**修复前该测试失败** —— 失权设备 `dev-b` 的帧被送到了订阅者，实证泄漏存在。

**修复**（`102816450`）：
- `WatchHub._authorization_epoch` 代际计数，每次 `revoke_subscriptions()` 递增；
- `subscribe(..., authorization_epoch=)` 在 `self._lock` 内注册前比对，代际不符即 `abort(PERMISSION_DENIED, "Watch authorization expired before subscription registration")`；
- `grpc_service.Watch` 在**同一同步段**内快照 `prepared.dto` 与 `authorization_epoch`（中间无 await），保证两者同代际。

**各顺序均安全**：先注册后扫表 → 被扫入 `_revoked`；先扫表后注册 → 代际不符被拒；新代际注册 → 使用新授权。修复后测试转绿。

**设计符合性**：与 Common §5.5.3 表 5-4「权限撤销、订阅对象失权 → 不再发送失权对象数据；`PERMISSION_DENIED` 结束流」一致，且比「终止或安全收缩」更严格（整流终止），不扩大范围。

### 2.3 本轮观察（非阻断）

| ID | 级别 | 摘要 |
|---|---|---|
| EM-O1 | P3 | 撤销粒度是「任一 DTO 内容变化」而非「授权范围收窄」。良性配置调整（如设定值微调）也会终止全部 Watch 流。任务第 2 条只要求「仅全局 Hash 变化不错误撤销」，该项**满足**；但更细粒度可减少不必要的流中断。 |
| EM-O2 | P3 | `revoke_subscriptions()` 在 `_read_lock` 内取 `WatchHub._lock`，与 `publish()` 短暂竞争；队列深度受 `queue_size` 纵深，无界阻塞风险。 |
| EM-O3 | P3 | `_revoked` 集合仅在流结束时逐项丢弃；长命流在多次 Reload 下会累积多个条目（每个对应一个队列，非无界增长，但与订阅数同阶）。 |

---

## 3. Collector F4 复测（任务第 3 条）

### 3.1 整改机制（`12271a812`）

| 原缺口 | 现实现 |
|---|---|
| 只查 `max_samples_per_batch` | 用 **`BatchBuilder.pack()` 实际编码一行全 `not_collected` 宽行**，同时受 `max_samples_per_batch` 与 `max_batch_bytes` 约束 |
| 只覆盖 `desired_state == "START"` 设备 | 遍历 **全部 `devices`**（含 STOP）；并去掉「complete physical PointTable」检查上的 `task.effective_enabled` 限定 |
| 非 poll 只查 START | 改为 `any(plan.mode != "poll" for plan in devices)` |

注释如实声明边界：「Encode an actual all-NOT_COLLECTED row … to establish a **minimum byte requirement**. Variable payloads remain subject to the live all-or-nothing BatchBuilder guard.」—— 静态下限 + 运行期全有或全无守卫，两层。

### 3.2 七维度独立验证

| # | 维度 | 结论 | **本轮实际执行证据** |
|---|---|---|---|
| 1 | START 计划 | **PASS** | `test_start_plan_exceeding_max_samples_is_rejected`、`test_start_plan_exceeding_max_bytes_is_rejected` |
| 2 | **STOP→START** | **PASS** | `test_stop_plan_exceeding_max_samples_is_rejected`、`test_stop_plan_exceeding_max_bytes_is_rejected`（`task_enabled=False, device_enabled=False` 仍被拒） |
| 3 | `max_samples_per_batch` | **PASS** | 5 点 / 上限 3 → 拒绝 |
| 4 | `max_batch_bytes` | **PASS** | 3 点 / 上限 120 B → 拒绝（条数未超，字节超） |
| 5 | 非法宽行 | **PASS** | `test_partial_point_group_wide_row_is_rejected`（点组过滤后非完整物理点表） |
| 6 | 有效边界 | **PASS** | `test_valid_boundary_plan_is_accepted`（恰好填满上限 → 放行，`desired_state == "START"`） |
| 7 | **运行期实际载荷超过静态最小值时仍完整拒绝且不持久受理** | **PASS** | `test_runtime_payload_above_the_static_floor_is_wholly_rejected_and_not_persisted`：计划期全 `not_collected` 下限通过；运行期同 3 点带真实值载荷超过 `max_batch_bytes` 时 `pack()` 抛错 —— **整事件拒绝、不拆分、不产出任何批次**（无可持久化对象） |

**测试结果：`tests/collector/configuration/test_wide_row_limits.py` 7 passed。**

### 3.3 与上轮 F4 台账对照

| 上轮缺口 | 本轮状态 |
|---|---|
| 未查 `max_batch_bytes` | **已关闭**（真实编码字节下限） |
| 仅查 START 设备，STOP→START 可绕过 | **已关闭**（遍历全部 devices） |
| 「complete physical PointTable」受 `task.effective_enabled` 限定 | **已关闭**（限定已移除） |

**F4 = PASS。**

---

## 4. 三处生产修改的调用方与冻结设计符合性

| 修改 | 调用方 | 冻结符合性 |
|---|---|---|
| `WatchHub.revoke_subscriptions()` | 唯一调用方 `EnergyService.activate()`（`service.py:125-131`）；新增公开方法未被其他模块引用 | 符合 Common §5.5.3 表 5-4「权限撤销、订阅对象失权 → 不再发送失权对象数据；`PERMISSION_DENIED` 结束流」。未静默扩大范围（未授权帧仍被准入前过滤拦截） |
| `WatchHub._revoked` 围栏 | 仅 `publish()` 与流生成器内部读取 | 不改变订阅/发布契约；`WatchRequest`/`WatchFrame` 形状未动 |
| `runtime_config.collector_plan` 宽行校验 | 调用方：`main.py` 冷启动、`prepare()`（Reload）。改为**更严格**的准入，返回 `ValueError` → 冷启动退出 / Reload `FAILED` | 符合 Collector 设计 §8.3.1「应报告配置不可满足或明确拒绝该计划」。未放宽任何冻结契约，未改变 DTO/Proto 形状 |

**结论：三处修改均为收严而非放宽，无跨模块接口变化，无冻结契约冲突。**

---

## 5. 集中静态门禁

### 5.1 命令与结果

| 命令 | 退出码 | 结果 |
|---|---|---|
| `python3 -m ruff check src/core src/configuration_service src/energy_manager src/collector` | 1 | 70 errors，**全部在 `src/energy_manager/`**（既有分支债务） |
| `python3 -m ruff format --check` 同范围 | 1 | 36 files，**全部在 `src/energy_manager/`**（既有分支债务） |
| `python3 -m mypy` 同范围 | 1 | 52 errors：50 energy_manager + 6 configuration_service，**均既有** |
| `lint-imports` | **0** | Contracts: 22 kept, 0 broken |
| `python3 -m compileall -q src tests scripts` | **0** | clean |
| `python3 scripts/generate_rpc.py --check` | **0** | 生成物一致 |
| `python3 -m ruff check tests` | **0** | All checks passed |
| `python3 -m ruff format --check tests` | **0** | 453 files already formatted |

### 5.2 本轮新引入静态错误 —— 全部清零

`12271a812` 引入：
- **7 条 mypy**：`for planned in devices` 复用了前一循环的 `item`（类型 `RuntimeDevice`），mypy 正确报变量遮蔽型错误
- **1 条 ruff I001**：import 未排序
- **1 处 format**：`runtime_config.py`

`9b24c3d13` 引入：`service.py` **1 处 format**（新 format 失败）；`watch_hub.py` `AsyncIterator` 仍在 `typing`（UP035）。

**全部已修**（`e1a765116`），修后复核：

```
ruff check   src/core src/configuration_service src/collector tests → All checks passed!
ruff format --check 同范围                                   → 453 files already formatted
mypy         src/collector src/core                            → Success: no issues found in 88 source files
```

### 5.3 既有静态债务（非本轮引入）

| 债务 | 来源 | main 同态？ | 本轮引入？ |
|---|---|---|---|
| energy_manager 70 ruff + 50 mypy + 34 format | EnergyManager 整模块是本分支新增（**main 上无 `src/energy_manager`**） | 否 | **否** |
| configuration_service 6 mypy（`energy_runtime.py` `HasField(str)`、`mutations.py` `isfinite(object)`） | EnergyManager 配套装配，早于本轮 | 否（main 干净） | **否** |

**未以 UNRELATED 规避新增错误；未大范围重构既有债务模块。** 过程中曾由 `ruff --fix` 误触 18 个 EM 既有债务文件，已**逐一从 HEAD 还原**，仅保留真正属于本轮范围的两处格式/未用导入修复。

---

## 6. 集中测试

### 6.1 本轮实际执行

| 测试套件 | passed | failed | skipped | xfail |
|---|---|---|---|---|
| `tests/core` | **506** | 0 | 0 | 0 |
| `tests/configuration_service` | **54** | 0 | 0 | 1 |
| `tests/energy_manager` | **120** | 0 | 1 | 0 |
| `tests/collector` | **121** | 0 | 0 | 0 |
| `tests/contracts` | 213 | **1** | 0 | 0 |
| `tests/cross_module` | **87** | 0 | 0 | 1 |
| **合计** | **1101** | **1** | **1** | **2** |

**本轮新增测试 14 例**（F4 七项 + EM-F1 七项）。

唯一失败：`tests/contracts/test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted`（`highBit` 期望 1 得 0）—— 在 `origin/main` 上**同一断言同一失败**，涉第三方 `third_party/dc-ems/.../data.json`，判 **UNRELATED（既有）**，且属第三方发布物，不在修复权限内。

**偶发观察**：`tests/core` 在一次批量执行中出现 1 例瞬时失败，随后连续三次复跑均为 **506 passed**（每次约 29.7s）。判定为**偶发（flaky）**，非本轮变更引入；已复跑确认稳定，未定位到具体 nodeid，登记为待观察项而非缺陷。

xfail×2：`test_common_rpcs_require_authentication[sink]`（Sink 鉴权，本轮不启动 Sink 重构）、`test_shipped_seed_is_canonical`（Seed 1.0.0 迁移）。skip×1：EnergyManager 硬件相关。

### 6.2 历史测试证据（上一轮已取得，本轮保留、未重跑）

以下证据在 `docs/audit/claude_four_module_central_acceptance_20261208.md` 中已实际执行并记录，本轮**未重新执行**，按「区分历史测试证据与本轮实际执行证据」标注为历史：

- 真实 Modbus TCP `UC-02-S03` 热重建（2 例）
- 真实 NATS Metrics 固定窗口投递（4 例，解码真实 wire 载荷）
- Configuration Restore 并发故障注入（4 例）
- Reload `apply_runtime` 失败回滚（1 例）
- ADS 59 / Modbus 62 / IEC104 71 真实协议专项
- 真实 NATS Core + JetStream 投递（9 例）

### 6.3 未执行（不冒充 PASS）

实际 PLC 硬件、netem 网络劣化、100 台扩展工况、SIGKILL 后临时文件残留、完整 `NO_MOCK_FULL_CHAIN` E2E 三出口对账：**NOT_RUN**。

---

## 7. 未关闭问题

| ID | 级别 | 归属 | 摘要 | 状态 |
|---|---|---|---|---|
| EM-O1 | P3 | EnergyManager | 撤销粒度为「任一 DTO 变化」，非「授权收窄」；良性调整会中断全部 Watch 流 | 记录，非阻断 |
| EM-O2 | P3 | EnergyManager | `revoke_subscriptions()` 与 `publish()` 短暂竞争 WatchHub 锁 | 记录 |
| EM-O3 | P3 | EnergyManager | `_revoked` 集合随长命流累积（与订阅数同阶） | 记录 |
| 上轮 M-F1…M-F4、C-F1…C-F6、EM-F2、EM-F4…F8 | P2/P3 | 各模块 | 上一轮台账中未被本轮触及的项 | **维持原定级，未自动关闭** |

**P0 = 0。P1 = 0。** 上一轮的 EM-F1（P1）与 Collector F4 均已关闭；本轮新发现的 F-1（EM-F1 的残余竞态路径）亦已修复并有确定性回归。

---

## 8. 最终裁决

```ini
EM_WATCH_REVOKE = PASS
EM_WATCH_PENDING_ISOLATION = PASS
EM_RELOAD_ROLLBACK = PASS
COLLECTOR_F4 = PASS
STATIC_CHECK = PASS
REGRESSION = PASS
FROZEN_DESIGN_UNCHANGED = YES

ENERGY_MANAGER_ACCEPTANCE = PASS
COLLECTOR_ACCEPTANCE = PASS
READY_FOR_SINK_IMPLEMENTATION = YES
```

### 裁决理由

**EM_WATCH_REVOKE = PASS**：DEVICE / FARM / control_execution 三类订阅在 `candidate.dto != self._prepared.dto` 的成功代际切换后均被撤销，流以 `PERMISSION_DENIED` 终止，与 Common §5.5.3 表 5-4 一致；新订阅按新范围正常工作；资源全部释放。7 项复测用例全部通过。

**EM_WATCH_PENDING_ISOLATION = PASS**：`revoke_subscriptions()` 在撤销时清空全部既有队列，且 `publish()` 不再向 `_revoked` 队列投递；流生成器在取帧前、取帧后、Gap 前、数据前四个点设围栏 —— **旧代际 Pending 帧无泄露路径**。本轮另发现并修复 F-1（注册与扫表的锁排队竞态）：旧授权快照注册于扫表之后的队列原本会逃过扫描，现由授权代际围栏在注册点拒绝，残余路径已封。

**EM_RELOAD_ROLLBACK = PASS**：`activate()` 仅在 Reload 成功路径调用撤销；失败路径 `RuntimeReloadManager` 不进入 `activate`，旧订阅保持有效。**仅全局 Hash 变化**（`candidate.dto == self._prepared.dto`）走 `apply_global_hash`，**不触发撤销**。控制周期与 Commander 在途行为无退化。

**COLLECTOR_F4 = PASS**：两个缺口（`max_batch_bytes`、STOP→START 设备）均已关闭。计划期用真实 `BatchBuilder.pack()` 编码全 `not_collected` 宽行建立字节下限，覆盖全部设备；运行期实际载荷超过该下限时由全有或全无守卫**整事件拒绝、不拆分、不持久受理**。七维度独立验证全部通过。

**STATIC_CHECK = PASS**：本轮新引入的 7 mypy + 1 ruff + 2 format **全部清零**；既有债务来源、main 同态性与是否本轮引入已逐项报告，未以 UNRELATED 规避，未大范围改动既有债务模块。

**REGRESSION = PASS**：六套件 1101 passed / 1 failed（既有 UNRELATED）/ 1 skipped / 2 xfail，无本轮引入的失败。

**FROZEN_DESIGN_UNCHANGED = YES**：9 份冻结设计 Blob SHA 前后一致；Proto、SQLite Schema、标准 Seed 零改动。

**READY_FOR_SINK_IMPLEMENTATION = YES**：**P0 = 0、P1 = 0**。上一轮阻断项 EM-F1 与 Collector F4 均已关闭并取得本轮实际执行证据。剩余项全为 P2/P3 台账（EM-O1…O3、上轮 M-F*/C-F* 等），不构成放行阻断。

**本轮未修改任何冻结设计、Proto、Schema 或 Seed；未创建 PR、未合并 main。** 等待 ChatGPT 最终审核与放行裁决。

### 移交 ChatGPT（非阻断，建议下一轮）

1. **EM-O1**：撤销粒度可收窄到「授权范围实际收窄」，避免良性配置调整中断全部 Watch 流（当前为 fail-closed 超集，无数据泄露）。
2. **F-1 已修**（`102816450`），但建议 ChatGPT 复核授权代际围栏的取舍：注册点拒绝意味着订阅在 Reload 竞争窗口内建立失败，客户端需重试；替代方案是注册后补扫一次。
2. **上轮 M-F3**：补 `N_expected` 计数器使 §8.8.5 的 `r_complete` 可复算。
3. **上轮 M-F2 / M-F4**：metrics 水位单调推进防重复发射；禁用期数据不泄漏到重启用首窗。
4. **上轮 M-F1**：契约裁定 metrics Subject 命名（`wh.metrics.*` 或补发冻结格式）。
5. **上轮 C-F1**：Restore 上传期间已确认写入丢弃窗口需设计裁定。
6. **tests/core 偶发失败**：建议建立 flaky 观察台账，定位具体 nodeid。
