# wind-hub FIND-AC/AD/AE/AF/AG/AH 独立复测报告

- 执行：Claude（独立静态检查、测试执行、真实 INT/E2E、故障注入、证据归档、裁决）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`d3596c64a0637add3ba436d7d2f90d8c0b7238b5`（`git rev-parse` 复核一致、工作树起始干净）
- 验收基线：`9cd6510ce42db5a7c992439fc6f3c59a6ac8d74b`
- 审查范围：28 提交 / 16 文件（含 src/commander、src/core、deploy、tests）
- 证据：`docs/audit/find_ac_ad_ae_af_ag_ah_retest_20261212_evidence/`
- 执行边界：未修改生产逻辑、测试逻辑、Fixture 语义、`docs/design/` 冻结设计；仅做极小机械格式修复（8 文件：8×W293+1×I001+8 format，逐项记录）；未新建分支/PR/合并 main

## 0. 缺陷裁决摘要

| ID | 级别 | 裁决 | 内容 |
|---|---|---|---|
| **FIND-AC** | P1 | **PASS（闭合）** | ADS 控制权限三段式整改成立：①`typed_domain._writable` ADS 有效 Symbol → 写能力（协议语义层）；②Commander `point_writable` 以 **G2 控制映射 target_point_id 白名单**收口（`_ads_control_points`，映射缺失/畸形/停用即拒，不放行任意 Symbol）；③`ListPoints.writable` 与准入同源。**真实 TC-004[ads] 全链 PASS**（DCEMS d10003 发令→G1 ADS 腿 Modbus 写→Commander 登记 SUCCEEDED→G2 ADS 写→DG APPLIED/effective_step→DCEMS 物理反馈重采集 450kW，xmod-004-ads.json）；测量点 active_power 不可控制 ✓；Modbus(coil/holding)/IEC104(C_*) 规则不退化 ✓（typed_domain 契约测试绿） |
| **FIND-AD** | P2 | **PASS（机制）/测试仍红（FIND-AJ）** | 真实发行 schema 三协议世界供给工具 `prepare_control_world.py` 落地：发行 Seed→2.1.0 迁移后供给 twins/local-DG/G2 路由，实际状态 FK=0/integrity ok/56 触发器/三协议任务齐 ✓；但夹具计数断言（FIND-AJ）与工具假阴性（FIND-AI）使两用例仍红 |
| **FIND-AE** | P2 | **PASS（机制）/测试仍红（FIND-AI）** | 迁移前置正确接入（`rehearse(source, design, copy)`→2.1.0→`align_dcems_seed.apply`→世界→供给），五服务 DTO 闭包/Hash/发行哈希不变全过（wx3_supply_chain.log）；`test_real_release_schema_on_disposable_copy` 被 FIND-AI 卡死 |
| **FIND-AF** | P3 | **PASS（闭合）** | **真实冻结触发器下幂等成立**：`provision` 二次执行逻辑态全等（task_gateway/task_commander/task_delivery/inst_device/ext/pt_member/pt_point_ext/inst_sink_ext/task_data_generator 九表逐行相等），冲突配置被冻结 UNIQUE 直接拒行（`UNIQUE constraint failed: task_gateway.gateway_id,task_gateway.listen_host,task_gateway.listen_port`） |
| **FIND-AG** | P3 | **PASS（fail-closed 面）/真实围栏 BLOCKED** | 默认未配置权威=继续 fail-closed ✓；配置不完整/缺证书/角色分离（recovery 权限不与控制权限复合）四类拒绝均有单测+活体取证（cli/gateway 双 `PERMISSION_DENIED: caller lacks permission`）。**真实独立隔离权威不存在于本环境**（无 mTLS 证明方服务）→ 真实持续 Fencing/epoch/旧 I/O 隔离证据链=**BLOCKED**（不以 Mock 宣称） |
| **FIND-AH** | P3 | **FAIL（部分整改，新 FIND-AL）** | `build_release._prepare_release_seed` 端点对齐**覆盖不全**：仅修 `gateway:gw-g1-wtg`（双字段）+`gateway-sim:gw-wtg-sim01`（仅 simulation）；**残余**：`gateway-sim:gw-ppc-sim01` 仍 `data-generator:50061`（退役端口）+`commander:50052`、`gateway-sim:gw-wtg-sim01` target 仍 `commander:50052`——任务判据「不再使用退役的 50061 端口」不成立；测试仅断言 2 任务 3 字段故自身绿（覆盖缺口） |
| **FIND-AI** | P2（新） | 缺陷（工具） | `prepare_control_world.py:259` `PRAGMA integrity_check` 结果比较 `fetchone() != ("ok",)` 在其自设的 `row_factory=sqlite3.Row` 下**恒真**（sqlite3.Row 与 tuple 不相等，CPython 实证）→ `supply_control_world` 任何输入必抛「isolated real PLC world failed integrity_check」（实测真实状态 integrity=ok/fk=0 的假阴性）→ `test_real_release_schema_on_disposable_copy` 提交即红。修法：`fetchone()[0] != "ok"` 或 `tuple(row)` → 交 ChatGPT |
| **FIND-AJ** | P2（新） | 缺陷（测试） | `test_control_wiring_supply.py:306` 断言 `COUNT(inst_dev_ext_modbus)==3`，实际=夹具 1（WTG_SIM01）+供给克隆 3（DCEMS_G1_*）=**4** → 提交即红（算术失配）→ 交 ChatGPT |
| **FIND-AK** | P2（新） | 缺陷（测试/产品消息） | `test_missing_simulation_binding…` 期望 `match="endpoint and token reference"`，`provision` 现抛 `"G2 simulation token reference is required"`（消息重构未同步测试 regex，功能本体正常拒绝）→ 提交即红 → 交 ChatGPT |
| 执行披露 | — | 机械格式 | 区间引入 8 文件 format 漂移 + 8×W293 + 1×I001（基线对比全为新增），机械修复后 ruff format 全绿、ruff check 仅余 F841（`wtg_source=next(...)` 无默认，有副作用守卫语义，非纯机械→**登记不改**，同 N802 先例） |

## 1. 静态与模块门禁

| 项 | 结果 |
|---|---|
| HEAD 核验 | **PASS**：d3596c64a==目标；OCI `org.opencontainers.image.revision`==live `git rev-parse`（attest 签发实证） |
| ruff check | 基线 0 → 区间 10 错 → 机械修复后 **1（F841 登记）** |
| ruff format | 基线 0 → 区间 8 文件漂移 → 机械修复后 **0**（824 files） |
| mypy strict | **0**（397 files） |
| lint-imports / compileall | 23 kept / PASS |
| 收集 | **3066** RC=0 |
| 重点六文件 | core typed_domain / ADS 授权 / 恢复权威接线 / deployment 脚本 / request_recovery_real_sqlite：**全绿**；test_control_wiring_supply **3F**（FIND-AI/J/K） |
| 模块回归 | core+commander+industrial_gateway+configuration_service+data_generator+sink_service+contracts：**1834P / 1 xfail / 3F**（3F 同上，无其他失败） |

## 2. FIND-AC 验证明细（§2 判据逐项）

| 判据 | 结果 | 证据 |
|---|---|---|
| ADS `active_power_setpoint` 有效授权下允许控制 | ✓ | TC-004[ads] 全链 PASS；`test_ads_control_authorization` 绿 |
| ADS 测量点 `active_power` 不可被 Commander 控制 | ✓ | 白名单仅含控制映射 target_point_id；负例断言绿 |
| 缺 Symbol / 缺控制映射 / 错误设备身份 / 旧修订 → 拒 | ✓ | typed_domain 缺 symbol→READ；config_manager 映射缺失/畸形/停用→ValueError fail-closed；`authorized` 首查 `spec.config_reference != revision` |
| `ListPoints.writable` 与准入一致 | ✓ | `point_writable` 单一来源（HEAD 提交 d3596c64a 专测镜像断言） |
| Modbus/IEC104 写规则不退化 | ✓ | coil/holding、C_* 契约测试绿；TC-004[modbus/iec104] 全链 PASS |

## 3. FIND-AD/AE/AF 验证明细（§3 判据逐项）

独立副本链（wx3_supply_chain.log，输入=未修改发行 SQLite）：
1. Schema 1.0.0→2.1.0 正式迁移 ✓（`rehearse(source,design,copy)`，target 2.1.0）
2. DCEMS 49 点 Seed 对齐 ✓（`align_dcems_seed.apply`，二次执行 0→0 幂等）
3. `prepare_control_world` 三协议世界供给 ✓（实际态 integrity ok/FK 0；**工具出口被 FIND-AI 假阴性阻断**）
4. `prepare_control_wiring` 控制+测量路由 ✓
5. **二次供给幂等** ✓（九表逻辑态全等）+ **冲突拒绝** ✓（冻结 UNIQUE 拒行）
- 56 触发器 / FK / UNIQUE / 三协议 G1(3 接口)+G2 Task / DG 场景（wind-plant-modbus/iec104/ads）/ 五服务 DTO 闭包（统一全局 Hash）：**全 PASS**
- 发行原件哈希不变 ✓；真实发行 Schema 全程未使用简化夹具替代 ✓

## 4. FIND-AH 验证明细（§4 判据逐项）

`build_release` 新输出 Seed（wx3_release_endpoints.log）：
- G1→Commander=当前 `serv_commander` 端点：**部分**（gw-g1-wtg ✓，gw-wtg-sim01/gw-ppc-sim01 残留 50052）
- G1/G2→DG=当前 `serv_data_generator` 端点：**部分**（gw-g1-wtg/gw-wtg-sim01/twins ✓，gw-ppc-sim01 残留 50061）
- 不再使用退役 50061：**FAIL**（gw-ppc-sim01）
- 发行原件及 Vendor 哈希不变 ✓；重复 Seed 对齐幂等 ✓（0→0 且输出种子字节稳定）

## 5. FIND-AG 验证明细（§5 判据逐项）

- 默认未配置外部权威 → fail-closed 继续 ✓（单测 `test_recovery_disabled_by_default_and_partial_configuration_rejected`）
- 配置不完整 / 证书缺失 / 操作令牌冲突 → 拒绝 ✓（三单测绿；env 契约声明无默认值、mTLS 只读挂载）
- 恢复角色不得获得普通控制权限 ✓（权限复合单测+活体双拒取证）
- 真实独立隔离权威 mTLS/Bearer/持续 Fencing/epoch/审计链：**BLOCKED**（环境无真实外部证明方；按指令不以 Mock 宣称 PASS）

## 6. 真实非回归（全新隔离栈 windhub-int:d3596c64a + 真实 DCEMS）

| 用例 | 结果 |
|---|---|
| TC-004[modbus] | **PASS ×2**（首发+八容器重启恢复后复跑） |
| TC-004[iec104] | **PASS ×2** |
| **TC-004[ads]** | **PASS ×2**（三协议控制闭环首次全通） |
| D12 `test_dcems_control` | **PASS**（正式 D12 manifest：镜像摘要/项目族/run_id d10-/成对令牌/Hash 对账全过；dcems-real-control.json） |
| DG_APPLIED / DCEMS_REAL_FEEDBACK | **PASS ×3 腿**（effective_step>0；d_d10001/2/3 450kW±2% 重采集） |
| INT-001[modbus/iec104/ads] | **PASS ×3** |
| INT-003[modbus/iec104/ads] | **PASS ×3**（Kafka→Storage RPC+TDengine SQL 双物理读回+reconcile 对账） |
| mixed 三协议并发 | **PASS** |
| FIND-I Kafka/TDengine/Storage 对账 | **PASS**（reconcile_persisted 匹配/零重复持久化随 INT-003 绿） |
| Generation 租约矩阵 | **PASS**（三并发→停一余二→全停释放→可再启） |
| NATS/Kafka/Storage/Gateway/Commander/Sink/DG 重启矩阵 | **PASS_WITH_LIMITATIONS**：八容器重启后数据面存活；sink 按设计 fail-closed（前代 I/O 未释放）→ **操作员合法恢复**（停机证明+64hex 容器 ID+精确 32hex 令牌+工单+confirmations → RECOVERED_ARCHIVE×3 forensic 归档）→ 双面 READY、反馈回流 → TC-004×3 复跑全 PASS |
| active 围栏 | **未删除**（仅 fence_recovery 合法归档路径，留痕） |
| NO_UNSETTLED_IO / OWNERSHIP_AND_LEASE_RELEASE | **PASS**（终态零未结算；租约/围栏释放全链留痕） |

## 7. 最终裁决

```ini
HEAD_VERIFIED = PASS
STATIC_CHECK = PASS_WITH_LIMITATIONS
MYPY = PASS
TEST_COLLECTION = PASS
FROZEN_DESIGN_UNCHANGED = PASS

FIND_AC = PASS
FIND_AD = PASS_WITH_LIMITATIONS
FIND_AE = PASS_WITH_LIMITATIONS
FIND_AF = PASS
FIND_AG = PASS_WITH_LIMITATIONS
FIND_AH = FAIL

TC_004_MODBUS = PASS
TC_004_ADS = PASS
TC_004_IEC104 = PASS
D12_DCEMS_CONTROL = PASS
DG_APPLIED = PASS
DCEMS_REAL_FEEDBACK = PASS

REAL_SEED_SCHEMA_REGRESSION = FAIL
SUPPLY_IDEMPOTENCY = PASS
RELEASE_ENDPOINTS = FAIL
INT_001_ALL_PROTOCOLS = PASS
INT_003_ALL_PROTOCOLS = PASS
MIXED_PROTOCOL_CONCURRENCY = PASS
FIND_I_RECONCILIATION = PASS
FAULT_RECOVERY = PASS_WITH_LIMITATIONS
NO_UNSETTLED_IO = PASS
OWNERSHIP_AND_LEASE_RELEASE = PASS

RELEASE_ARTIFACTS_UNCHANGED = PASS
CLEANUP = PASS
SYSTEM_P0_CLOSED = YES
SYSTEM_P1_CLOSED = NO
PRODUCTION_READY = NO
```

**要点**：
1. **FIND-AC 闭合且 TC-004 三协议控制闭环首次全通**（含 ADS），D12、INT-001/003、mixed、FIND-I 全绿；FIND-AF 幂等在真实冻结触发器下成立；FIND-AG fail-closed 面完整。
2. **REAL_SEED_SCHEMA_REGRESSION=FAIL / RELEASE_ENDPOINTS=FAIL** 的直接来源是三个提交即红测试（FIND-AI/AJ/AK）与端点对齐覆盖缺口（FIND-AL，即 FIND-AH 残余）：
   - FIND-AI（P2 工具）：`prepare_control_world.py:259` Row-vs-tuple 恒真比较 → 世界供给工具永败；
   - FIND-AJ（P2 测试）：ext 行数 4≠3 算术失配；
   - FIND-AK（P2）：拒绝消息重构未同步测试 regex；
   - FIND-AL（P2）：`_prepare_release_seed` 仅对齐 2 任务 3 字段，gw-ppc-sim01 仍用退役 50061。
3. FIND-AG 的真实围栏验证=**BLOCKED**（无真实外部证明方，不以 Mock 充数）。
4. 修复后最小复验面：FIND-AI 比较修正后 `test_real_release_schema_on_disposable_copy` 单测；FIND-AJ/AK 两单测；FIND-AL 全任务全字段端点对齐后 §4 复验；如部署真实隔离权威则补 §5 mTLS/持续 Fencing 段。
