# wind-hub FIND-W / FIND-X2 / FIND-AB 整改后独立复测报告

- 执行：Claude（独立测试与复测负责人：静态门禁、真实供给、身份终验、真实控制闭环、非回归与故障恢复、取证、裁决）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`cf39a4d5b351b6d7ebb5d61b21368ae0e9d882c7`（`git rev-parse` 复核一致、工作树起始干净）
- 验收基线：`9e19ac9186172cbb4d7ee3ac9b176ca8dcde99c8`
- 审查范围：32 提交 / 11 文件 +1036/−71（全部在 `tests/`，生产代码与 docs/design 零改动）
- 证据：`docs/audit/find_w_x2_ab_retest_20261212_evidence/`
- 执行边界：未修改任何生产逻辑、测试逻辑、Fixture 语义与冻结设计；仅对整改区间引入的 8 项机械格式问题按既定权限做机械修复并逐项记录（见 §1）；未创建 PR/分支/合并 main

## 0. 缺陷裁决摘要

| ID | 级别 | 裁决 | 内容 |
|---|---|---|---|
| **FIND-W** | P1 | **PASS（闭合）** | 非 Modbus PLC 控制闭环首次真实贯通：`TargetMapping.target_device_id` 解耦 + 每腿独立 Modbus 接口设备（DCEMS_G1_MODBUS/IEC104/ADS）在冻结 UNIQUE 下落地；**TC-004[modbus] 与 TC-004[iec104] 双双 PASS**（DCEMS 发令→G1 写→Commander 登记 SUCCEEDED/CONFIRMED_SUCCESS→G2 执行→DG APPLIED/effective_step=6→DCEMS 物理反馈 450kW 重采集）。TC-004[ads] 断于独立新缺陷 FIND-AC，不属本机制 |
| **FIND-AB** | P2 | **PASS（闭合）** | `prepare_control_wiring` 对冻结 schema（UNIQUE(gateway_id,device_id)+UNIQUE(gateway_id,listen_host,listen_port)+56 触发器）可执行：发行副本→受控迁移 2.1.0→DCEMS 49 点对齐（0 变更幂等收敛）→三接口供给全链 `ISOLATED_CONTROL_WIRING_READY`；幂等/冲突拒绝见 §3.7（幂等复跑在触发器下 FAIL，记 FIND-AF） |
| **FIND-X2** | P2 | **PASS（闭合）** | 请求身份五点终验全过（§4）：成对令牌三方同值（G1 出站=Commander 入站=测试查询，且≠CLI）；G1 目标端点 commander:53052==Commander 实监听；GetDevice 返回当前修订；SubmitCommand/GetRequestResult 同一 Gateway 调用者命名空间（未用 CLI 绕过）；陈旧 Hash 预检拦截实证 |
| FIND-AA | P2 | **PASS（闭合）** | `test_fence_operator_recovery.py` 8/8 绿（签名错配已修）；本轮活体复演操作员恢复链（RECOVERED_ARCHIVE×3、停机证明、精确令牌、forensic 归档）见 §7 |
| FIND-V2 | P2 | **PASS（闭合）** | INT-001[ads] 两轮全 PASS（观测窗无瞬态）；mixed 并发含 ADS PASS |
| **FIND-AC** | **P1** | **缺陷（产品）** | `core/configuration/typed_domain.py:40` `_writable()` 对 **ADS 恒返回 False**（modbus 按 coil/holding、iec104 按 C_*，ADS 落入兜底），而 Core 设计 §8.1.2.2 明确 ADS「单点和 Sum 读写」。后果：Commander `config_manager.authorized()` 拒绝一切 ADS 目标命令（`PERMISSION_DENIED: command device/point/config reference is not authorized`，G1 侧 `forward REJECTED reason=` 事件 41 次落证），ADS 驱动 writable 集恒空。**TC-004[ads] 被此阻断**。缺失契约：ADS 写语义标记（pt_point_ext_ads 无写权限字段供 `_writable` 取键）→ 交 ChatGPT |
| FIND-AD | P2 | 缺陷（测试） | `test_control_wiring_supply.py` `config_db` 夹具两条 G2 行共享 `(gateway-g2,127.0.0.1,18000)`，撞自建 `UNIQUE(gateway_id,listen_host,listen_port)` → **5 用例建库即 ERROR（提交即红）**；夹具补 UNIQUE 提高保真后自身数据未跟上 → 交 ChatGPT |
| FIND-AE | P2 | 缺陷（测试） | `test_real_release_schema_on_disposable_copy` 提交即红：①`align_dcems_seed.apply` 要求 meta_db_version=2.1.0，发行 Seed 仍 1.0.0（工具测试 `test_shipped_seed_is_canonical` 早已 strict-xfail 声明「受控迁移发布前不可绿」），测试未先跑 `rehearse_configuration_schema`；②即便迁移后，`provision()` 需三协议仿真世界行（WTG_I104_SIM/WTG_ADS_SIM+G2 行），发行 Seed 不含 → 测试夹具世界与发行世界混同 → 交 ChatGPT |
| FIND-AF | P3 | 缺陷（工具） | `prepare_control_wiring` 幂等复跑在冻结触发器下失败：`_prepare_g1_point_table` 的 `INSERT OR IGNORE INTO pt_member` 撞 `pt_member_insert_guard` RAISE(ABORT)「duplicate business point in table」（OR IGNORE 不抑制触发器 ABORT）；夹具无触发器故 `test_three_independent_g1_interfaces` 的二次 provision 断言为假绿 → 交 ChatGPT |
| FIND-AG | P3 | 缺陷（装配） | Commander `RecoverDeviceControl` 在生产装配中永不可用：`main.py:108` `CommanderRpc(boundary)` 未注入 `IsolationAuthorityClient`（authority=None → 「independent isolation attestation verifier is not configured」），且无任何 caller 持有 `recover` 权限；journal 恢复的 blocked 设备设计上要求外部隔离权威围栏（CMD-UR 恢复路径），部署契约（compose/env）亦无该权威端点 → journal-uncertain 设备永久拒绝新写 → 交 ChatGPT（设计裁定+装配补齐） |
| FIND-AH | P3 | 缺陷（发行 Seed） | 发行 D10 控制接线 `simulation.endpoint` 为 `data-generator:50061`（退役 farm-a 实例端口），活动 DG 服务监听 53061（serv_data_generator）；G2 提交经 DNS 解析后连接被拒（`simulation submit failed: AioRpcError`→WRITE_UNKNOWN）。`provision()` 只统一 Commander 端点不修 DG 端点 → 交 ChatGPT |
| 执行披露 | — | 机械格式 | 整改区间引入 8 项机械问题（2×I001 导入序 + 6 文件 format 漂移；基线 worktree 对比零失败证明全部为区间新增），按既定权限机械修复（7 文件 +176/−156，纯格式/导入序），修复后 ruff check/format 双清零，逐项留痕于 §1 |
| 执行披露 | — | 世界供给 | TC-004 隔离世界（测试自备 /tmp 副本）经 4 个供给 epoch 收敛：发现并修正①DG 场景须 local（恒需求）模式模型（PPC 模式拒收设定值 `PPC owns this device setpoint`）②DG 端点 50061→53061 ③反馈点 float32/watt 契约（w_to_kw 要求 W 源；发行 kW/int32 业务点遮蔽 twin 类型）④DG 录制目录宿主挂载+权限。全部为测试供给工件/运行态配置，生产/测试逻辑零改动；epoch-1 的 WRITE_UNKNOWN 不确定性随作废供给作废（该写被 DG INPUT_REJECTED 拒收、未达 PLC） |

## 1. 静态与模块

| 项 | 结果 |
|---|---|
| 源码 SHA | **PASS**：HEAD=cf39a4d5b=目标；OCI 镜像 `org.opencontainers.image.revision` 标签与 live `git rev-parse` 一致（attest_manifest 六次签发全验） |
| ruff check | 基线 0 → 区间引入 2×I001（test_xmod_tc_004_real / test_control_hash_preflight）→ 机械修复后 **0** |
| ruff format | 基线 0（821 files）→ 区间引入 6 文件漂移（conftest×2、prepare_control_wiring、test_dcems_control、test_control_hash_preflight、test_control_wiring_supply）→ 机械修复后 **0** |
| mypy strict | **0**（397 files） |
| lint-imports / compileall | 23 kept / PASS |
| 收集 | **3051** RC=0 |
| 模块回归 | industrial_gateway+sink_service+configuration_service+commander+data_generator+core+contracts：**1816P / 1 xfail（已登记 strict）/ 1F+5E**（全部为 FIND-AD/FIND-AE 提交即红，无新增失败） |

## 2. FIND-W / FIND-AB 真实供给（run wx2-rc01）

程序（隔离副本全在 /tmp，发行 SQLite 与 Vendor 原件零触碰）：
1. `rehearse_configuration_schema` 发行 Seed → Schema 2.1.0 隔离副本（49 表/22 视图）；
2. `align_dcems_seed --apply` DCEMS 49 点 Vendor 契约对齐（**0 变更收敛=幂等**；验签 49 点）；
3. 世界供给（证据脚本 `wx2_world_supply.py`）：三协议物理 PLC twin（WTG_SIM01/WTG_I104_SIM/WTG_ADS_SIM）、local 模式 DG 场景（wind-plant-modbus/iec104/ads）、G2 任务、float32/watt 反馈点集；
4. `prepare_control_wiring --isolated-db … --int-draft … --output-draft …` → `ISOLATED_CONTROL_WIRING_READY`。

核验（`wx2_verify_supply.log` 全 PASS）：
1. **G1 三有效 Task 绑定三独立接口设备全 Modbus** ✓（gateway:gw-g1-wtg/-ads/-iec104 ↔ DCEMS_G1_MODBUS/ADS/IEC104；端点统一 commander:53052）
2. **dcems_g1_interface_modbus=49 Vendor+8 FC1 填充** ✓（coil 12800-12807 精确）
3. **G2 物理点表未污染** ✓（填充点仅存接口表=0 外溢；native 集 32/4/2 不变）
4. **ADS/IEC104 独立 Sink Delivery 接线** ✓（int-dcems-meter-{ads,iec104}→emsPowAct/w_to_kw→gateway:gw-g1-wtg-*；运行态实测两腿 emsPowAct GOOD/CURRENT 且 DCEMS 重采集）
5. **Commander 目标=物理 PLC** ✓（WTG_SIM01/WTG_I104_SIM/WTG_ADS_SIM 路由；DTO 无 DCEMS_G1_* 别名）
6. **FK/UNIQUE/Trigger/DTO/Hash** ✓（fk=0、integrity ok、56 触发器、五服务运行 DTO 闭合、全局 Hash 一致）
7. **重复供给/冲突**：冲突拒绝 ✓（schema UNIQUE 直接拒行 + Commander 路由冲突触发器拒 + 工具校验层）；**幂等复跑 FAIL**（FIND-AF）

## 3. FIND-X2 请求身份终验

| 判据 | 结果 |
|---|---|
| G1 出站 == Commander 入站 Gateway 令牌 == 测试查询令牌 | ✓（容器 env 实测 `hmac.compare_digest` 双等；`_require_control_token_pair` 绿） |
| 与 CLI 令牌不同 | ✓（gateway_query_token_env ≠ token_env 断言绿） |
| G1 目标端点 == Commander 实监听 | ✓（`_require_modbus_g1_control_mapping` 端口对账绿，commander:53052） |
| GetDevice 返回当前配置修订 | ✓（device.revision == 8c4f…/effe… 当前 Hash） |
| SubmitCommand 与 GetRequestResult 同一 Gateway 调用者身份 | ✓（全程 gateway_query_token_env 查询；未用 CLI 绕过；请求登记/终态可见） |
| 陈旧配置预检 | ✓（`_require_active_control_hash` 实测拦截；重启后重签流程固化） |

## 4. 真实控制闭环（全新隔离 OCI 栈 + 真实第三方 DCEMS）

- 栈：windhub-int:cf39a4d5b（rev 标签==HEAD）；config/infra/business 三 compose 项目 + **真实 DCEMS 两容器**（dc-ems-server:1.1.4-583d5da + dc-ems-timescaledb）；三风机模板 d10001/2/3↔PLC1/2/3:15021/2/3（DEPLOY_DATA_JSON 契约注入，Vendor 原件哈希 45622fbd… 不变）；两段式授权（机器码→gen-license.sh 10 年→ems_config 写入→重启）；`/api/login` 真实认证（admin，TLS 经 JKS 导出 PEM 建立信任，未关校验）
- 供给先行：WH_HISTORY/WH_DLQ/COMMAND_AUDIT 三流 + windhub-history 主题先于业务栈；全部业务服务在供给完成后启动

| 环节 | 结果 | 证据 |
|---|---|---|
| 1. 真实 DCEMS 发令 | **PASS** | `/api/config/setParam {d10001_ctrlActPow:450}` → "控制成功"（d10002/d10003 同） |
| 2. G1 Modbus 写入 | **PASS** | `protocol write event <request_id>` ×3 腿落证 |
| 3. Commander 权威登记 | **PASS** | request SUCCEEDED、command CONFIRMED_SUCCESS、io_settled=true（**FIND-X2 闭合**） |
| 4. G2 执行 | **PASS** | command_id 经 G2 simulation submit 入 DG |
| 5. DG APPLIED | **PASS** | GetInputExecution(APPLIED)、effective_step=6>0 |
| 6. DCEMS 物理反馈 | **PASS** | `data.d_d10001/d_d10002.ems_pow_act`≈450kW（±2%），feedback_count 4848/4888 行 |
| **TC-004[modbus]** | **PASS**（×2：首发+故障恢复后） | xmod-004-modbus.json |
| **TC-004[iec104]** | **PASS**（×2） | xmod-004-iec104.json（非 Modbus PLC 控制闭环首次贯通） |
| TC-004[ads] | **FAIL** | 断于环节 3 登记准入（FIND-AC：ADS 写授权）；41 条 `forward REJECTED reason=…not authorized` 落证 |
| **D12_DCEMS_CONTROL** | **PASS** | `tests/e2e/test_dcems_control.py` 1 passed 54.51s（正式 D12 manifest：六 E2E 场景/CTRL-01..10/全角色镜像摘要/服务清单/成对令牌/Hash 对账全过；dcems-real-control.json） |
| 负向（错误身份/陈旧 Hash/冲突写/错误反馈点/PPC 越权输入） | **PASS** | UNAUTHENTICATED/PERMISSION_DENIED/UNIQUE 拒/`measured power, not a setpoint`/`PPC owns this device setpoint` 全拒 |

判据纪律：HTTP 200、Modbus ACK、`forward ACCEPTED` 均未单独作为闭环 PASS；六环节逐一以独立物理证据落账。

## 5. 非回归与故障恢复

| 用例 | 结果 |
|---|---|
| INT-001[modbus/iec104/ads] | **PASS ×3**（真值×{Redis,NATS} 全出口匹配） |
| mixed 三协议并发 | **PASS**（82.94s 含三协议同窗） |
| INT-003[modbus/iec104/ads] | **PASS ×3**（Kafka→Storage RPC + TDengine SQL 双物理读回 + reconcile_persisted 对账） |
| FIND-I 历史账本 | **PASS**（reconcile_persisted 匹配/零重复持久化断言随 INT-003 绿；JetStream 48656 / Kafka 48501 在途账可观测） |
| Generation 租约矩阵 | **PASS**（三并发→停一余二 RUNNING→全停释放→可再启） |
| 七容器重启（NATS/Kafka/Storage/Sink/G1/G2/Commander） | **PASS_WITH_LIMITATIONS**：数据面存活（WH 48656/Kafka 48501）；sink 按设计 fail-closed（前代 I/O 未释放）→ **操作员合法恢复**（停机证明+完整容器 ID+精确令牌+工单+confirmations → RECOVERED_ARCHIVE×3 forensic 归档，非删围栏）→ 双面 READY、反馈回流（emsPowAct GOOD）→ **TC-004[modbus]+[iec104] 恢复后复跑双 PASS** |
| 手工删围栏使测试通过 | **未发生**（恢复仅经 fence_recovery 合法路径，归档留痕） |

## 6. 最终裁决

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
TEST_COLLECTION = PASS
FROZEN_DESIGN_UNCHANGED = PASS
REAL_SEED_SCHEMA_REGRESSION = FAIL

FIND_W = PASS
FIND_AB = PASS
FIND_X2 = PASS
FIND_AA = PASS
FIND_V2 = PASS

TC_004_MODBUS = PASS
TC_004_ADS = FAIL
TC_004_IEC104 = PASS
D12_DCEMS_CONTROL = PASS
DG_INPUT_APPLIED = PASS
DCEMS_REAL_FEEDBACK = PASS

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
1. **FIND-W/FIND-AB/FIND-X2/FIND-AA/FIND-V2 全部闭合**；DCEMS 控制闭环（含非 Modbus IEC104 PLC 腿）与 D12 正式验收首次全链真实贯通（六环节独立物理证据）。
2. **PRODUCTION_READY=NO** 的分类：产品缺陷=**FIND-AC**（P1：ADS 写授权恒拒，TC-004[ads] 阻断；设计 §8.1.2.2 与实现矛盾）+ FIND-AG（P3 装配：恢复权威未接线）+ FIND-AH（P3：发行 D10 端点陈旧）；测试缺陷=**FIND-AD/FIND-AE**（P2 提交即红，含 REAL_SEED_SCHEMA_REGRESSION=FAIL 的直接来源）+ FIND-AF（P3 工具幂等假绿）。
3. 修复后最小复验面：FIND-AC 写语义标记落地后 TC-004[ads] 单腿；FIND-AD/AE 两红测试修复后四文件复跑；FIND-AF 幂等（`INSERT OR IGNORE`→触发器感知）后 item7 复验。
