# wind-hub FIND-AI/AJ/AK/AL 定向独立复测报告

- 执行：Claude（独立测试、取证、裁决）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 SHA：`dec8aeee566a31281c297b8aafbf05a11fdd7e68`（`git rev-parse` 复核一致、工作树起始干净）
- 基线：`865d679e82c70b9f0ac2bbece00d6f1a21c9d2fb`
- 审查范围：5 提交 / 4 文件（`scripts/deployment/align_dcems_seed.py` + 3 测试文件；**src/ 与 docs/design 零改动**）
- 证据：`docs/audit/find_ai_aj_ak_al_retest_20261212_evidence/`
- 执行边界：未修改生产逻辑、测试语义、Fixture 或冻结设计；仅 3 文件机械格式修复（区间新增 format 漂移）；未创建 PR/合并 main

## 0. 裁决摘要

| ID | 裁决 | 依据 |
|---|---|---|
| **FIND-AI** | **PASS（闭合）** | `supply_control_world` 在 `row_factory=sqlite3.Row` 下**干净退出**（严格模式实测 STEP3 clean exit，无任何容忍）；`fetchone()[0]` 标量比较修正有效；`test_real_release_schema_on_disposable_copy` 绿 |
| **FIND-AJ** | **PASS（闭合）** | 断言对齐实际供给面（四条 Modbus 扩展=夹具 1+克隆 3）；`test_three_independent_g1_interfaces_and_real_feedback` 绿 |
| **FIND-AK** | **PASS（闭合）** | 拒绝消息与测试 regex 对齐；`test_missing_simulation_binding_requires_explicit_test_credentials` 绿 |
| **FIND-AL** | **PASS（闭合）** | 三任务**全字段**对齐+全种子零违规+二遍 noop+负向 fail-closed（详见 §3） |
| 执行披露 | 机械格式 | 区间新增 3 文件 format 漂移已极小修复（format 后重点测试复跑仍 18/18）；F841（`prepare_control_world.py:41` 有副作用 `next()` 守卫）为区间前遗留登记项，未触碰 |

## 1. 静态与模块门禁

| 项 | 结果 |
|---|---|
| 环境/HEAD | **PASS**（`dev.py env` RESULT: PASS；HEAD==dec8aeee5） |
| ruff check | 1（F841 登记，区间前遗留）——区间新增 0 |
| ruff format | **0**（824 files；区间新增 3 文件漂移机械修复后清零） |
| mypy strict | **0**（397 files） |
| lint-imports / compileall | 23 kept / RC=0 |
| 收集 | **3069** RC=0 |
| 重点两文件 | `test_control_wiring_supply.py` + `test_deployment_scripts.py`：**18/18 PASS**（上轮 3F 全绿） |
| 受影响回归 | Configuration+Gateway+Commander+Core：**1037P / 1 xfail / 0F** |

## 2. FIND-AI/J/K 真实种子链（wx4_supply_chain.log）

未修改发行 SQLite → 2.1.0 迁移（rehearse）→ DCEMS 对齐（3 项含端点对齐）→ 三协议世界供给（**严格 clean exit**）→ 控制供给 → 五服务 DTO 闭包：

| 判据 | 结果 |
|---|---|
| 全链可执行（含 `supply_control_world` 干净退出） | **PASS** |
| 56 触发器 / FK / UNIQUE / integrity 不变 | **PASS** |
| 二次供给九表逻辑态全等 | **PASS**（task_gateway/task_commander/task_delivery/inst_device/inst_dev_ext_modbus/pt_member/pt_point_ext_modbus/inst_sink_ext_gateway/task_data_generator） |
| 冲突配置拒绝 | **PASS**（`UNIQUE constraint failed: task_gateway.gateway_id,task_gateway.listen_host,task_gateway.listen_port`） |
| 五服务 DTO 闭包+统一全局 Hash | **PASS**（8e8b7938…） |
| 发行原件哈希不变 | **PASS** |

## 3. FIND-AL 发行端点（wx4_release_endpoints.log）

`build_release` 全新输出 Seed（输入=未修改发行 Seed）：

| 任务 | simulation.endpoint | target.endpoint | 退役端口 |
|---|---|---|---|
| `gateway:gw-g1-wtg` | data-generator:53061 **OK** | commander:53052 **OK** | 无 |
| `gateway-sim:gw-wtg-sim01` | data-generator:53061 **OK** | commander:53052 **OK** | 无 |
| `gateway-sim:gw-ppc-sim01` | data-generator:53061 **OK** | commander:53052 **OK** | 无 |

- 全种子扫描：**0 违规**（无任何 50061/50052 残留）
- 发行构建幂等 + 二次对齐 noop + 输出字节稳定：**PASS**
- 发行 SQLite（36315622…）/Vendor（45622fbd…）哈希不变：**PASS**
- 负向（真实发行副本上独立复现）：
  - 缺 PPC Task → `ValueError: required D10 control task is missing: gateway-sim:gw-ppc-sim01` ✓ fail-closed
  - 非 Commander 绑定（target.kind=none）→ `ValueError: D10 Task is not bound to Commander: gateway-sim:gw-ppc-sim01` ✓ fail-closed
  - 已存在输出拒绝覆盖（sentinel 完好）✓

## 4. 非回归范围说明

区间 **src/ 零改动、docs/design 零改动**（4 文件=1 工具+3 测试）——无真实业务契约变化，按指令以定向测试为主（重点 18/18、受影响模块 1037 全绿、供给链/发行端点全链独立复现）。**此前 TC-004 三协议与 D12 的独立验收证据保留于 SHA d3596c64a**（报告 `claude_find_ac_ad_ae_af_ag_ah_retest_20261212.md`），本报告不将其冒充为当前 SHA 的新执行；由于两区间 src/ 均零改动，该证据对当前运行时代码仍然有效（如实标注 SHA 归属）。FIND-AG 真实外部隔离权威维持 **BLOCKED**（环境无证明方，不改判）。

## 5. 最终裁决

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS_WITH_LIMITATIONS
MYPY = PASS
TEST_COLLECTION = PASS
FIND_AI = PASS
FIND_AJ = PASS
FIND_AK = PASS
FIND_AL = PASS
REAL_SEED_SCHEMA_REGRESSION = PASS
SUPPLY_IDEMPOTENCY = PASS
RELEASE_ENDPOINTS = PASS
FROZEN_DESIGN_UNCHANGED = PASS
RELEASE_ARTIFACTS_UNCHANGED = PASS
READY_FOR_FINAL_ACCEPTANCE = YES
PRODUCTION_READY = NO
```

**要点**：
1. **四缺陷全部闭合**：FIND-AI 工具假阴性修正（严格 clean exit 实证）、FIND-AJ/AK 提交即红消除（18/18）、FIND-AL 端点对齐全覆盖（三任务全字段+全种子零违规+双负向 fail-closed）。
2. STATIC_CHECK=PASS_WITH_LIMITATIONS 仅因区间前遗留 F841 登记项（有副作用守卫，非纯机械，按 N802 先例不改）。
3. READY_FOR_FINAL_ACCEPTANCE=**YES**；PRODUCTION_READY=**NO** 的唯一持票项为 **FIND-AG 真实外部隔离权威环境证明缺失（BLOCKED，按指令不得改判）**——fail-closed 面完整，待部署真实 mTLS 证明方后补验持续 Fencing/epoch/审计链。
