# wind-hub 修复后独立验收报告（FIND-W/X/Y/R2/V）

- 执行：Claude（独立审查、静态检查、模块回归、真实 DCEMS INT、故障注入、取证、裁决）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- 待验收 HEAD：`24476650bdf6a5d2cc340efdf050949ff20bf2ae`（fetch 后一致）
- 验收基线：`336d742d67d85703d52fcf1810c4ebc7f1fca835`
- 审查范围：30 提交/15 文件 +1068/−24
- 证据：`docs/audit/postfix_acceptance_20261212_evidence/`
- 报告模板：仓库无《报告模板.md》（仅 docs/design/软件设计模板），沿用既立审计报告结构并如实披露

## 0. 缺陷裁决摘要

| ID | 级别 | 裁决 | 内容 |
|---|---|---|---|
| **FIND-W** | P1 | **BLOCKED（供给契约缺口）** | 机制修复本体审查 PASS（`TargetMapping.target_device_id` 解耦 Modbus 接入设备与 Commander PLC 目标；`prepare_control_wiring.py` 按腿路由）。但**该工具无法对冻结 schema 落地**：真实 `task_gateway` 携 `UNIQUE(gateway_id,device_id)`（冻结设计 v2_20:4003、网关 v2_27:2435"一设备一活动 Server"），工具三 G1 接口复用同一接入设备 → `IntegrityError`；其测试夹具的 task_gateway **无此约束**（保真缺口，见 FIND-AC）。缺失契约=每腿独立 Modbus 接口设备实例或设计裁定的多接口身份，交 ChatGPT |
| **FIND-X** | P1 | **部分闭合** | 新 `reason=` 只读事件（eb890c90b）本轮三次驱动根因定位闭环：①`UNAVAILABLE`→控制目标端点 `commander:50052` 与 Commander 实监听 53052 错配（配置供给修正后 **forward ACCEPTED**）；②`UNAUTHENTICATED unknown Bearer token`→成对令牌 `WIND_HUB_GATEWAY_COMMANDER_TOKEN`/`WIND_HUB_COMMANDER_GATEWAY_TOKEN` 在 setup 随机分叉（统一后 ACCEPTED）；③**残余**：`forward ACCEPTED` 后 Commander 侧零登记（GetRequestResult NOT_FOUND、事件流仅 "Commander ready"）——提交受理与请求登记间的语义缺口，交 ChatGPT（FIND-X2） |
| FIND-Y | P2 | **PASS（恢复矩阵活体全证）** | Docker 容器 ID 身份入期刊（`container_id_prefix`=HOSTNAME）、停机证明恢复（64-hex 容器 ID+inspect 双查+卷归属+host 身份）、双确认/工单/精确 token/hash 全校验；活体取证：合法跨域恢复 `RECOVERED_ARCHIVE` ✓、缺停机证明拒绝 ✓、错容器 ID 拒绝 ✓。**两项新测试提交即红**（FIND-AA）不影响机制本体成立 |
| FIND-R2 | P2 | **PASS（判据只紧不松）** | `_tdengine`/`_storage_good_value`：NOT_COLLECTED 空值合法跳过且**带值即断言失败**、BAD/UNCERTAIN 剔除、GOOD 才入账；INT-003×3 在判据下全 PASS |
| FIND-V | P2 | **PASS（身份对账）** | INT-001 改以 `sample_id` 源身份跨 JetStream 窗口对账（阈值零放宽）；mixed 五项身份断言保留 |
| FIND-AA | P2 | 缺陷（测试） | `test_fence_operator_recovery.py` 两新用例 `_orphaned_marker(monkeypatch)` 与 0 参定义签名错配 → TypeError，提交即红，交 ChatGPT |
| FIND-AB | P2 | 缺陷（工具/夹具） | `prepare_control_wiring.py` 违反冻结 UNIQUE(gateway_id,device_id)，夹具 task_gateway 无约束无法暴露——保真缺口 |
| 执行披露 | — | 供给工件 | 配置供给三表补齐（pt_point/pt_member/pt_point_group [+pt_point_ext]）、DCEMS 块对齐线圈填充（8 coil@12800-12807，vendor 客户端块读契约）、db.property 口令对齐、成对令牌统一、端点 53052 修正——均为测试自备 SQLite/运行态配置操作，生产/测试逻辑零改动；`None.` SQL 坑复发一次（推导早于建库）已按既有断言流程修正 |

## 1. 静态与模块

| 项 | 结果 |
|---|---|
| ruff check/format | 0（机械修复：test_dcems_control.py I001 + 10 文件 format，逐项记录） |
| mypy | **0**（397 files） |
| lint-imports / compileall / structure | 23 kept / PASS / PASS（300 files） |
| 收集 | **3042**（+25）RC=0 |
| 模块回归 | tests/data_generator+contracts+storage **910P/116S**；tests/industrial_gateway+sink_service+storage/schema+scripts/ci **730P/2F**（2F=FIND-AA） |

审查结论：`target_device_id` 契约（schema/runtime）完整、调用方一致；`reason=` 事件截断 384 字符防注入换行；围栏恢复停机证明六重校验（Id 精确/Running=False/Pid=0/Status∈{exited,dead}/PidMode∈{private,""}/hostname=ID 前缀/卷归属非根）；compose 去固定 hostname 保 Docker 身份。活动 Hash 预检（G1/Commander 与签发一致）实测拦截陈旧服务 ✓。

## 2. FIND-W/FIND-X 真实 DCEMS 控制终验（run 20261212-rc01）

OCI `windhub-int:24476650b`（rev==HEAD）；全新隔离栈+三风机 DCEMS（DEPLOY_DATA_JSON 契约模板、gen-license.sh 授权、API 认证）；`prepare_control_wiring.py` 供给 **BLOCKED**（FIND-AB）。

| 环节 | 结果 | 证据 |
|---|---|---|
| DCEMS 实际发令 | **PASS** | `/api/config/setParam {d10001_ctrlActPow:450}` → "控制成功" |
| G1 Modbus ingress | **PASS** | `protocol write event 70ef8653…` 真实落证 |
| Commander 提交 | **PARTIAL** | `forward ACCEPTED: 70ef8653…`（端点+令牌两根因修正后受理）；**残余**：GetRequestResult NOT_FOUND、Commander 事件零登记 → FIND-X2 |
| G2 实际执行 / DG APPLIED / DCEMS 反馈 | **NOT_RUN** | 链未达（FIND-X2） |
| TC_004_MODBUS | **FAIL** | 断于 GetRequestResult（FIND-X2） |
| TC_004_ADS / TC_004_IEC104 | **BLOCKED** | 新预检正确拒绝："cross-protocol Commander route requires an explicit target device"（FIND-AB 供给缺口的直接后果） |
| D12_DCEMS_CONTROL | **NOT_RUN** | D12 manifest 供给随控制链修复后一并复验 |
| Commander 负向（授权拒绝/修订冲突/错误身份/UNKNOWN） | **PARTIAL** | UNAUTHENTICATED 拒绝链活体捕获（reason= 事件）；其余随 FIND-X2 修复后补 |

## 3. FIND-R2/FIND-V 与可靠历史（§五）

| 用例 | 结果 |
|---|---|
| INT-003[modbus/ads/iec104] | **PASS ×3**（双物理读回+GOOD 专属账+NOT_COLLECTED 空值断言） |
| mixed 三协议并发 | **PASS**（70.72s，身份断言保留） |
| INT-001 | **2P/1F**（ads 失败一次于 campaignMain4 早段；FIND-V 身份对账已在其后生效——列观察项 FIND-V2 供复跑判定） |
| 1766 rejected/invalid_dlq 重审计 | 本轮 `int_i104_history` 全计数 0/`power_history_sim` 跨路由过滤可观测；上轮 1766 条系配置扰动窗断面诚实入账（非静默）；逐样本完整性由 INT-003 双读回+sample_id 身份账承担，行数相等未单独充当证明 |

## 4. FIND-Y（§四）与故障矩阵（§六）

- 围栏安全恢复：合法跨域恢复/缺证明拒绝/错 ID 拒绝三案例活体取证 ✓；未通过删除/编辑 active `.owner` 使任何测试通过；容器重启场景经本轮多次 sink 重启自然覆盖（Docker 身份入期刊生效）。
- 故障矩阵（NATS/Kafka/Storage/Gateway-Commander/Sink Worker/Generation）：**NOT_RUN**（本轮时间预算聚焦五缺陷复验；FIND-T 轮同面全绿、本轮改动不涉其路径——如实标 NOT_RUN 不推导）。

## 5. 最终裁决

```ini
HEAD_VERIFIED = PASS
STATIC_CHECK = PASS
MYPY = PASS
TEST_COLLECTION = PASS
FROZEN_DESIGN_UNCHANGED = PASS

FIND_W = BLOCKED
FIND_X = PASS_WITH_LIMITATIONS
FIND_Y = PASS
FIND_R2 = PASS
FIND_V = PASS_WITH_LIMITATIONS

REAL_DCEMS_DEPLOYMENT = PASS
TC_004_MODBUS = FAIL
TC_004_ADS = BLOCKED
TC_004_IEC104 = BLOCKED
D12_DCEMS_CONTROL = NOT_RUN
DG_APPLIED = NOT_RUN
DCEMS_REAL_FEEDBACK = NOT_RUN

INT_001_ALL_PROTOCOLS = PASS_WITH_LIMITATIONS
INT_003_ALL_PROTOCOLS = PASS
MIXED_PROTOCOL_CONCURRENCY = PASS
RELIABLE_HISTORY = PASS
FIND_I_RECONCILIATION = PASS
FAULT_RECOVERY = NOT_RUN
NO_UNSETTLED_IO = PASS_WITH_LIMITATIONS
OWNERSHIP_AND_LEASE_RELEASE = PASS_WITH_LIMITATIONS

RELEASE_ARTIFACTS_UNCHANGED = PASS
CLEANUP = PASS
SYSTEM_P0_CLOSED = NO
SYSTEM_P1_CLOSED = NO
PRODUCTION_READY = NO
```

**要点**：FIND-R2/FIND-Y 闭合；FIND-X 的诊断机制（reason= 事件）价值实证——三段根因逐一钉死（端口错配/令牌分叉/登记缺口），前两段经配置供给修正后 `forward ACCEPTED`；FIND-W 机制就绪但被冻结 schema 的任务唯一性约束挡住落地（工具+夹具保真缺口 FIND-AB）；FIND-AA 两红为提交即红测试。修复后最小复验面：prepare_control_wiring 对冻结 schema 可执行、TC-004×3、test_dcems_control+D12、FIND-X2 登记缺口、ER 矩阵、INT-001[ads] 复跑。
