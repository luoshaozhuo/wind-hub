# wind-hub DCEMS Scoped Integration — Sink 生命周期最终复测（2026-11-30）

> 验证 output_pool / realtime_delivery 生产修订，完成静态、Sink 专项、T04 F1F2F3 与 T05-D 各三轮稳定性复测及 T03～T05 全量回归。
> **不创建 PR、不合并 main、不 rebase / force push、不改第三方 DCEMS 发布包。**

## 1. Git 基线

| 项目 | 值 |
|---|---|
| 分支 | `integrate/dcems-scoped-20261129`（本地与 origin 一致） |
| 任务目标 HEAD | `059771efe832df6452574b43b6bdb1bb4b144b56` |
| **测试源码 SHA = 最终 HEAD** | **`ff8dbcc0e5be17990e640a063a2e006132654757`**（= 目标 + 1 个测试侧状态机回归提交 `ff8dbcc0`，见 §2.3） |
| origin/main | `141ac2b78b83d2fbf49da71147358e7393d165cd`（fetch 后未变化） |
| 工作树 | 仅本报告与证据（`run/` 为 gitignore 运行区） |

全部 live（T04 三轮、T05-D 三轮、T03/T04/T05 全量）均在 `ff8dbcc0` 下实际执行。

## 2. 生产修订审查

### 2.1 `output_pool.py` / `realtime_delivery.py` — **PASS**

| 检查项 | 结论 |
|---|---|
| ① 共享物理 Gateway 停一不因兄弟在途触发 unsafe | ✅ `_SinkOutput.tasks` 记录本 Sink 自有写；`release()` 只检查 `current.tasks`；新增单测 `test_release_of_one_owner_does_not_fence_sibling_inflight_writes` 实证：兄弟 gated 写在途时释放 sink1 成功、`physical.unsafe` 保持 False、兄弟写继续完成 |
| ② 共享配额不失效 | ✅ 全局/Sink 信号量仅在 `_finish` 按获取/释放配对归还；兄弟 release 不触碰配额；`physical.references` 仅在本 Sink 引用归零时递减（单测断言 `references==1→0`） |
| ③ 本 Sink 自有未完成/取消任务仍触发栅栏 | ✅ 未完成：`current.tasks` 非空 → `unsafe=True` → raise；取消：`_finish` 走 cancelled 分支置 `physical.unsafe`（`unsafe` 为指向共享对象的 property+setter）→ 后续 release 拒绝 |
| ④ 超时不提前释放物理连接 | ✅ `settle()` 包 `asyncio.wait_for(…, io_wait_timeout_ms)`；`TimeoutError` → `ConfigurationError("…ownership retained")`，**在 `pool.release` 之前抛出**；单测断言超时后 `release_calls==0`、`_stopping` 保留、engine/writer 所有权保留 |
| ⑤ STOP 失败后再 START 先清旧资源 | ✅ `start()` 见 `_stopping` 先 `await self.stop()` 补完清理再 `acquire`；单测断言 `release==1 → acquire==2 → 再 stop release==2`，计数平衡 |
| ⑥ 无重复引用释放/重复注册/泄漏 | ✅ `release()` 的 `del _entries` + `physical.references -= 1` 位于栅栏之后（失败不减）；重试路径恰好一次；`ingress.remove` 对缺失 id 幂等；新单测覆盖"再次 STOP 不重复释放" |
| ⑦ 并发 STOP/START、取消、超时不假成功 | ✅ 状态变更均在 registry `_lock` 内串行；超时/栅栏一律 raise（`FAILED`/`STOPPING` 可查询），单测断言超时后 `inspect()` 非假 RUNNING→STOPPED；既有 `test_output_pool_cancel_races.py` 覆盖取消竞态 |
| ⑧ 不以延长等待/放宽断言掩盖 | ✅ 本轮 diff 未触碰任何 live 测试、编排脚本或等待时长；新单测用 `asyncio.wait_for(..., timeout=1/2)` 紧约束，无新增 sleep |

调用方核对：`release/acquire` 仅由 `realtime_delivery.py`、`reliable_runtime.py`（Kafka 路径，同一语义受益）调用；`_QuotaWriter._finish` 为唯一任务归还点；无废弃接口残留（`conversions`/`tasks` 均为新增字段，旧签名调用方全部存在且兼容）。

### 2.2 `test_output_pool_cancel_races.py` — **PASS**

新增用例 +52 行：共享物理目标下兄弟在途写时释放单 Sink 的完整时序断言（见上表①②）；既有取消栅栏用例保持。

### 2.3 测试侧小范围修复（`ff8dbcc0`，Claude）

新增 `tests/sink_service/unit/test_realtime_delivery_stop_start.py`（3 用例，见 §3 针对性回归"结算超时"组）并同步纳入 scoped 审计允许清单（`audit_scoped_integration.py` / `test_audit_scoped_integration.py`）。未改任何生产代码、未放宽断言、未加 sleep。

## 3. 静态检查与 Sink 专项

| 命令 | 结果 |
|---|---|
| `ruff check src tests` | **5 errors**（`storage_service` 3 文件）；origin/main 同命令逐文件复现 1+1+3 → **`BASELINE_UNRELATED`**（`static/ruff-baseline-repro.txt`） |
| `ruff format --check src tests` | **6 文件**待格式化；origin/main 同命令全部 `REFORMAT(main)` → **`BASELINE_UNRELATED`**；本轮修改/新增 4 文件全绿 |
| `mypy src` | **PASS**：483 files, 0 issues |
| `lint-imports` | **PASS**：22 kept, 0 broken |
| 专项选择集（cancel_races + conversion + 审计门禁） | **PASS：32 passed** |
| `pytest tests/sink_service/unit` | 83 failed / **446 passed**；失败集合与 origin/main **逐条相同（comm 差集=0，新增=0）** → `BASELINE_UNRELATED`（main 同命令 83 failed/424 passed） |
| `pytest tests/sink_service/component` | 46 failed / 24 passed；与 main **逐条相同** → `BASELINE_UNRELATED` |

**针对性状态机回归（本轮新增/重点，全部通过）**：

| 场景 | 覆盖 | 结果 |
|---|---|---|
| 兄弟 Delivery 持续写入期间停止单个 Delivery | `test_release_of_one_owner_does_not_fence_sibling_inflight_writes` + 三轮 live F3/D | PASS |
| I/O 结算超时后再次停止、再次启动 | `test_settle_timeout_retains_ownership_without_release`、`test_retry_stop_after_timeout_releases_exactly_once`、`test_start_after_failed_stop_cleans_up_then_restarts` | **3 passed** |
| 非法转换样本与正常样本混合写入 | `test_partial_batch_never_marks_invalid_sample_delivered` 等 conversion 18 用例 | PASS |
| STOP/START 后其余九机保持 GOOD/CURRENT | T04 F3（三轮）+ T05-D 断连测试（三轮） | PASS |

失败追溯：本轮无新增失败需追溯生产代码；存量失败全部为 main 基线（证据 `static/baseline-unrelated.txt`）。

## 4. T04 F1/F2/F3 三轮稳定性 — **PASS**

全新隔离环境连续三轮（每轮独立 root/卷/证据，编排 `run_t04_final_regression.sh --run`，`tested-sha=ff8dbcc0`）：

| 轮次 | `--check` | live（十机九测点/FC03/FC04/单机有功无功/鉴权越限/断连） | F1F2F3 | skip | STOP→START 轮换（`dcems_wtg01`） |
|---|---|---|---|---|---|
| 1 | 7 passed | **13 passed** | **2 passed** | 0 | `STOPPED(desired=STOP,last_error="")` → `RUNNING(desired=START)` |
| 2 | 7 passed | **13 passed** | **2 passed** | 0 | 同上，无 FAILED |
| 3 | 7 passed | **13 passed** | **2 passed** | 0 | 同上，无 FAILED |

- F1：`fault_status 0/1 → int01_to_bool → device_fault_active → DCEMS f/t`（测试内断言全过）。
- F2：三轮 STOP/START 均 `last_error=""`，恢复 CURRENT。
- F3：该机 BAD/STALE、其余九机 GOOD/CURRENT（pytest 断言），转换日志无级联异常。
- 每轮归档：`delivery-transitions.txt`（0.5s 粒度状态机）、`sink.log`（`Realtime Delivery started/stopped` 行）、pytest 原始日志、`t04-nine-point-reconciliation.json` 等 Gateway 测量证据。
- 证据：`evidence/t04-stability/round{1,2,3}/` + `scope-status.txt=T04_F1F2F3_STABILITY_3R_PASS`。

**`T04_F1F2F3_STABILITY_3R = PASS`**（三轮全过，未以部分成功充数）

## 5. T05-D 三轮稳定性 — **PASS**

全新隔离环境连续三轮（独立 root、`dcems-t05` 项目卷每轮重建，AGC 模式拉栈 + readiness 门后执行 D 套件）：

| 轮次 | 单机过期隔离 | Gateway 断连隔离恢复 | 物理切出跳闸+Generation 恢复 | skip | `dcems_wtg02` 转换 |
|---|---|---|---|---|---|
| 1 | PASSED | PASSED | PASSED（**3 passed**） | 0 | `RUNNING → STOPPED(STOP,"") → RUNNING(START)` |
| 2 | PASSED | PASSED | PASSED（**3 passed**） | 0 | 同上 |
| 3 | PASSED | PASSED | PASSED（**3 passed**） | 0 | 同上 |

- 共享 Gateway 输出池无错误栅栏、无 `last_error`、无九机级联污染（其余九机 GOOD/CURRENT 由测试断言）。
- 证据：`evidence/t05d-stability/round{1..3}/`（转换、sink.log、pytest 原始日志）+ `scope-status.txt=T05_D_RECOVERY_3R_PASS`。

**`T05_D_RECOVERY_3R = PASS`**（三轮全过）

## 6. T03～T05 全量回归（`ff8dbcc0`）

| 门禁 | 结果 | 实测数据 |
|---|---|---|
| **T03_REGRESSION** | **PASS** | Server **6 passed** + Chain/Physics **4 passed**、0 skip、`READY web=True tables='26'`、GenLicense 172 位 |
| **T04_REGRESSION** | **PASS** | `--check` 7、就绪 `tables=10 rows=10 frames=690`、live **13 passed**、F1F2F3 **2 passed**、0 skip |
| **T05_AGC** | **PASS** | target **900 kW** → plant **959.30 kW**（±150 内），10×FC16@41557、`automatic_control_verified=true`（`evidence/t05-full/key/factory-agc.json`） |
| **T05_AVC** | **PASS** | target **200 kvar** → plant **200.0 kvar**，10×FC16@41555，`automatic_control_verified=true`；`avc_feedback_p5=NOT_VERIFIED_VENDOR_OPEN`（P-5 保留） |
| **T05_PFR** | **PASS** | Proface 证明 + `15491` 就绪；industrial target **950 kW** → plant **923.67 kW**（±150 内），10×FC16+10 命令，`pfr_control_verified=true`、`mode_restored_to_false=true` |
| **T05_D_RECOVERY** | **PASS** | reliability **2 passed** + physical fault **1 passed**（全量轮内），与 §5 三轮互证 |

数值、十机、协议写入（FC16 地址/命令计数）、命令确认（`commands` 10×CONFIRMED/DG applied）与物理响应（plant 反馈）均取自 `factory-*.json` 与 pytest 断言，非仅服务启动。
`FREQUENCY_TO_TARGET = NOT_VERIFIED`（`frequency_to_target_algorithm_verified=false`；Hz→kW 属上游频率控制器，未冒充已验证）。

## 7. 合并范围与最终审查

```text
git fetch origin main            → 141ac2b7（未变化）
audit_scoped_integration         → SCOPE_INTACT 807（scoped 783 + 共享 13 + 关联测试 11，rejected=[]）
git merge-tree origin/main HEAD  → exit 0，无冲突标记
```

- 允许清单内共享生产 13 = 8 原共享 + **Sink conversion 3**（config/realtime_runtime/gateway）+ **output_pool + realtime_delivery**；共享测试 11（含 conversion、cancel_races、stop-start 状态机三个 Sink 单测）。
- Sink 改动仅 conversion + output_pool + realtime_delivery 最小集；`reliable_runtime.py`、`config_io.py` 仍被审计列为 out-of-scope（`test_audit_scoped_integration` 断言拒绝）。
- 无 Storage/Kafka 独立整改：`git diff origin/main...HEAD -- src/storage_service configs/templates/sinks` 为空。
- 第三方零修改：`third_party/` diff 为空，`sha256sum -c MANIFEST.sha256` **133 项全 OK**。
- Git 无合并冲突；main 无未核验变化。

## 8. 资源清理 — **PASS**

| 资源 | 状态 |
|---|---|
| compose 容器/网络 | 0 残留（仅保留既有共享 `dcems-t05-nats@14222`） |
| 项目卷 | 按精确 `com.docker.compose.project` 标签删除 25 个，`docker volume ls \| grep dcems` 为空 |
| 业务端口 | 18453/520xx/151xx/152xx/153xx/154xx/521xx/14223 全部释放 |
| 本轮 T03 NATS `14223` | 容器已删除 |
| 业务进程 | 无残留 |

## 9. 最终验收表

| 门禁 | 裁决 |
|---|---|
| STATIC_GATES | **BASELINE_UNRELATED**（ruff 5+6 项 origin/main 同命令复现；mypy/lint/专项全绿；未伪报 PASS） |
| SINK_OUTPUT_POOL_REVIEW | **PASS**（§2.1 八项全过） |
| SINK_STOP_START_STATE_MACHINE | **PASS**（超时保留所有权、重试恰释放一次、失败后 START 先清理；3 个新状态机单测 + 三轮 live 互证） |
| SINK_COMPONENT_REGRESSION | **PASS**（零新增失败；46 failed 与 main 逐条相同 → `BASELINE_UNRELATED`） |
| SINK_CONVERSION_REGRESSION | **PASS**（conversion 18 单测 + T04 F1 三轮端到端） |
| T03_REGRESSION | **PASS**（6+4，0 skip） |
| T04_REGRESSION | **PASS**（13+2，0 skip） |
| T04_F1F2F3_STABILITY_3R | **PASS**（3/3 轮全绿，逐轮转换/日志/测量证据归档） |
| T05_AGC | **PASS**（900 → 959.30 kW） |
| T05_AVC | **PASS**（200 → 200.0 kvar） |
| T05_PFR | **PASS**（950 → 923.67 kW，模式退出） |
| T05_D_RECOVERY_3R | **PASS**（3/3 轮 ×3 用例全绿） |
| RESOURCE_CLEANUP | **PASS** |
| VENDOR_IMMUTABILITY | **PASS** |
| SCOPE_ISOLATION | **PASS**（SCOPE_INTACT 807） |
| MAIN_MERGE_COMPATIBILITY | **PASS**（merge-tree 无冲突、main 未变、范围未扩大） |
| **READY_TO_MERGE** | **YES** |

### 剩余阻断

**无。** P-5/P-6 继续作为厂商缺陷保留（AVC 反馈语义 `NOT_VERIFIED_VENDOR_OPEN`）；`FREQUENCY_TO_TARGET=NOT_VERIFIED` 属上游频率控制器范围；`BASELINE_UNRELATED` 的 ruff/sink unit/component 存量失败为 main 既有债务，附独立复现证据，不构成本候选回归。

## 10. 交付

| 项 | 位置 |
|---|---|
| 本报告 | `docs/audit/dcems_sink_lifecycle_final_20261130.md` |
| 脱敏证据 | `docs/audit/dcems_sink_lifecycle_final_20261130_evidence/`（165 文件 / 1.3M，`static/ t03/ t04-full/ t04-stability/ t05d-stability/ t05-full/ merge/`；已扫描无令牌与授权码） |
| 测试源码 SHA = 最终 HEAD | `ff8dbcc0e5be17990e640a063a2e006132654757` |
| 任务目标 HEAD | `059771efe832df6452574b43b6bdb1bb4b144b56` |

## 11. 给 ChatGPT 的最终返回

1. **测试 SHA / 最终 HEAD**：`ff8dbcc0e5be17990e640a063a2e006132654757`（目标 `059771ef` + Claude 测试侧状态机回归 `ff8dbcc0`）
2. **生产修订审查**：output_pool / realtime_delivery **PASS**（八项检查全过，含超时不提前释放、失败后 START 先清理、无重复释放）
3. **三轮稳定性**：T04 F1F2F3 **3/3 PASS**；T05-D **3/3 PASS**（逐轮 STOP/START 转换、sink.log、测量与原始 pytest 归档）
4. **全量回归**：T03 6+4、T04 13+2、AGC 959.30/900kW、AVC 200.0/200kvar、PFR 923.67/950kW、D（2+1）全绿，0 skip
5. **静态**：mypy/lint/专项绿；ruff 5+6 与 sink unit 83/component 46 为 `BASELINE_UNRELATED`（origin/main 同命令复现，新增失败=0）
6. **范围**：`SCOPE_INTACT 807`、merge-tree 无冲突、第三方零修改、main 未变
7. **剩余阻断**：无；P-5/P-6 厂商缺陷与 `FREQUENCY_TO_TARGET=NOT_VERIFIED` 按原边界保留
8. **裁决**：**`READY_TO_MERGE = YES`**；未创建 PR、未合并 main、未 rebase/force push；最终合并由 ChatGPT 决定
