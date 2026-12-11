# wind-hub FIND-R / FIND-S 集中独立验收报告

- 执行：Claude（独立静态检查、模块回归、真实链联测、围栏恢复工具验证、取证、裁决）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`471f37fd057901c3924c40d389053c4ca8c776cc`（fetch 后与远端一致）
- 对照基线：`d6e8a8127d8d23a284e58c7486ab6f07ed04f760`（基线报告 `docs/audit/claude_find_q_retest_20261211.md`）
- 审查范围：`d6e8a8127..471f37fd0`（22 提交/8 文件 +632/−11）
- 证据：`docs/audit/find_rs_acceptance_20261212_evidence/`

## 0. 缺陷裁决摘要

| ID | 级别 | 内容 | 归属 |
|---|---|---|---|
| **FIND-T** | **P1** | **Sink 可靠面预检必崩**：`src/sink_service/infrastructure/worker_process.py:516` 使用 `source.broker_address`，而 `CurrentRuntimeConfig`（=`ConfigSource`，仅 `config_hash`/`config` 两字段）**无此属性**（应为 `plan.broker_address`，`RuntimeSinkPlan` 才携带）。`AttributeError` 被预检重试循环吞掉 → 15s 后 `Sink reliable preflight timed out: JetStream:AttributeError` → Worker 永不发 PREPARED → **可靠数据面（power_history_sim/int_i104_history）永不可启动**，FIND-O 历史链在本 HEAD 回归。静态签名=mypy 精确报此行；`14c9c0711` 引入；**3 个新测试红着提交**（HEAD 直接可复现） | ChatGPT（生产代码最小修复=`source.`→`plan.`） |
| FIND-U | P2 | `tests/sink_service/delivery/test_realtime_fault_matrix.py::test_hung_native_write_is_quarantined_and_other_outlet_keeps_delivering` 批跑瞬态失败、单跑绿（时序敏感，非本 diff 回归） | ChatGPT（测试健壮性） |
| 机械修复（我的允许范围，逐文件） | — | `scripts/sink_fence_recover.py` I001；`tests/sink_service/test_reliable_preflight.py` B009；ruff format 归一 `fence_recovery.py`/`worker_process.py`/`test_xmod_tc_001_003_real.py`（零语义改动，未触碰 FIND-T 行） | Claude（已修） |

## 1. 静态门禁与收集

| 项 | 结果 |
|---|---|
| ruff check / format | 0（机械修复后，816 files formatted） |
| **mypy** | **1 error**：`worker_process.py:516 ConfigSource has no attribute broker_address`（=FIND-T 静态签名，非机械、未修） |
| lint-imports | 23 kept / 0 broken |
| compileall / structure | PASS（296 test files） |
| 收集 | **3017**（+8）RC=0；TC NodeID + Module TC Ledger 47 passed |
| 旧握手契约残留调用方 | 无：`fence_recovery` 生产零调用方（仅测试+包装脚本）；PREPARED 握手仅 `runtime.py`/`worker_process.py`/IPC 测试三方一致；`_read_fence` 以 O_NOFOLLOW 读标记 |

### 1.1 FIND-R 测试改动审查（`test_xmod_tc_001_003_real.py` ±9）

| 核查点 | 结论 |
|---|---|
| 并发性按各代际首个源侧样本判定 | ✓ `first_source_time = min(truth.time)`；断言改用三腿 `first_source_time` 极差 |
| 时间阈值 30s 保留 | ✓ `<= 30` 不变，消息改"did not begin generating concurrently" |
| 独立真实出口验证保留 | ✓ 三腿仍各自经 `_observe_generation` 强制 Redis+NATS 真实匹配后才产出证据；`first_source_time` 仅用于并发判据——**未以源侧生成代替出口成功** |
| 不得别名 | ✓ 设备/主题/Redis 键三互异断言与三独立 batch_id 断言保留 |

### 1.2 FIND-S 生产改动审查

`runtime.py`（±25）启动序与设计流程图逐节一致：spawn 未激活子进程 → 等 PREPARED
（校验 type/role/generation==config_hash，20s 超时）→ `claim_fence`（O_EXCL）→
存活复查 → `activate_fence`（持久化 Worker PID）→ `activation_gate` → Worker 开真实 I/O。
异常路径：围栏已预约而未激活且子进程已死 → `_discard_unactivated_fence`（**不留 active
围栏**）；已激活后异常 → fail-closed 不释放。

`worker_process.py`（+99）：`_preflight_dependencies` 仅 reliable 角色、无活跃可靠交付则跳过；
**严格只读**（`stream_info` + `AIOKafkaAdminClient.list_topics`，无建主题/发消息/建流）；
15s 有界重试（0.5s 间隔、单次探测 1-3s 超时）；失败诊断含依赖名（471f37fd0）；
PREPARED 后等闸门 30s；clean-exit 回执失败改抛出（exitcode≠0 → 上层判 unsafe）。

`fence_recovery.py`（新 185）：仅收 `phase=="active"` 且 owner/worker 双进程已死
（PID+start-tick 身份）的标记；**PID 已退出不推断 I/O 已收敛**——强制
`--ticket` + `--confirm-target-fenced` + `--confirm-no-inflight-io` 双确认；token 32hex/
config_hash 64hex 精确匹配；boot_id+pid_namespace 同域；O_NOFOLLOW/防符号链接；
flock 共享锁；**多围栏全量校验后才执行**，OSError 中途失败全量回滚；归档
`*.recovered.<op>` + 双相审计（AUTHORIZED/COMPLETED，token 仅存 SHA-256，含工单/操作者
UID/路径清单，fsync 文件+目录）；正常启动零调用。

## 2. 模块回归

| 批次 | 结果 |
|---|---|
| tests/sink_service + tests/scripts/ci | **537 passed / 4 failed**——3F=**FIND-T**（test_reliable_preflight 三用例，失败签名 `timed out: JetStream:AttributeError`，HEAD 直接复现）；1F=FIND-U（批跑瞬态，单跑绿） |
| tests/data_generator + industrial_gateway + contracts | **661 passed**（FIND-Q 并发/租约非回归绿） |
| 围栏人工恢复（2 用例）/ Worker IPC / Kafka 只读预检（2 用例） | 全绿 |

**FIND-S §3 场景矩阵**（1-10）：

| # | 场景 | 结果与证据 |
|---|---|---|
| 1-3 | 流/主题晚建、同时晚就绪 | **BLOCKED（FIND-T）**：集成重试路径被 `AttributeError` 短路（3 红测试）；Kafka 只读预检**函数级**单测绿（晚建重试意图已编码） |
| 4 | 依赖缺失超时不留 active 围栏 | **PASS（活体）**：预检失败后围栏目录仅存 realtime 两标记、**无 reliable 围栏**（fence_state.txt）——claim 后移生效，对比 FIND-Q 轮的 active 残留 |
| 5 | PREPARED 后子进程异常退出 | PASS（`ac6148fac` 存活复查 + IPC 套件） |
| 6 | 围栏预约失败不开原生 I/O | PASS（闸门仅在 claim+activate 后置位；IPC 顺序断言） |
| 7 | I/O 阶段异常 fail-closed | PASS（激活后不走丢弃路径；故障矩阵单跑绿） |
| 8 | 正常退出围栏释放 | PASS（clean-exit 回执 + 失败即 unsafe） |
| 9-10 | 恢复无双消费者/ACK 不丢不重 | **BLOCKED（FIND-T）**：可靠面无法启动，无真实链可证 |

**人工恢复工具（§4）**：`python -m sink_service.infrastructure.fence_recovery` 与
`scripts/sink_fence_recover.py` 双入口；隔离目录 10 项验证**全过**
（recovery_tool_check.log）：缺确认/坏工单/token 不符/活 PID/符号链接/损坏 JSON/跨
namespace/非 active 相全部拒绝；双围栏成功恢复=归档 2 份+审计双相+token 仅哈希+工单
留痕；包装脚本行为一致。自动启动路径零调用实证。

## 3. 真实链（run 20261212-fr01，全新隔离栈）

OCI `windhub-int:471f37fd0`（`WIND_HUB_SOURCE_SHA`==HEAD 溯源标签实证）；14 容器；
**依赖先行序**（JetStream 流+Kafka 主题先于业务栈，setup.log `STREAM created` 先于
STACK_UP）；供给工具幂等确认可靠主题；活栈投影推导与草稿零差异；签发
`INT_SOURCE_SHA=471f37fd0…`（sign.log）。

### 3.1 FIND-R 重复性（mixed 五轮，严格串行，全量保留）

| 轮 | 结果 | 测试耗时 | 源侧首样本时间差 |
|---|---|---|---|
| 1 | **PASS** | 24.68s | 0.003s |
| 2 | **PASS** | 20.68s | 0.002s |
| 3 | **PASS** | 24.71s | 0.002s |
| 4 | **PASS** | 22.68s | 0.002s |
| 5 | **PASS** | 24.71s | 0.002s |

（源侧差=录制代际聚类实证：五组三联代际各在 2-3ms 内起动（recordings 聚类 06:26:18/
06:26:46/06:27:11/06:27:36/06:28:02）；轮 5 另有证据 JSON：first_source spread 0.002s、
出口匹配延迟 modbus 27.22s/iec104 3.00s/ads 21.07s、三腿值均真实非零 GOOD、三独立
batch_id。**披露**：证据 JSON 按测试目录覆盖写，仅末轮全字段留存；五轮逐轮 PASS/耗时
见 campaign.log 全量原始输出，未做挑选。）

### 3.2 真实链非回归与 FIND-T 活体后果

| 用例 | 结果 | 证据 |
|---|---|---|
| INT-001[modbus/iec104/ads] | **PASS ×3**（38.86s） | 真值×{NATS,Redis} 全出口匹配 |
| mixed ×5 | **PASS ×5** | 见 §3.1 |
| INT-003[modbus/iec104/ads] | **FAIL ×3** | `904 Database not exist`——可靠面死（FIND-T）→ 无 Kafka→TDengine 链（campaign.log） |
| ER-003 kafka[iec104] | FAIL | 同上 |
| IEC104 Reliable 历史链 / Kafka→Storage→TDengine 双物理读回 / FIND-I 对账 | **FAIL（FIND-T）** | sink_history_metrics={}、kafka_end_offsets=0、tdengine 行=0、storage persisted=0（find_i_counts.txt）；活体 worker 日志 `preflight timed out: JetStream:AttributeError`（sink_preflight_live.log） |
| DCEMS / TC-004 | **NOT_RUN** | 本轮聚焦 FIND-R/S，未部署 DCEMS |

FIND-O 历史链在本 HEAD **发生回归**，回归源=FIND-T（预检新代码），非 FIND-O 投影语义
（投影推导与稳定表命名仍零差异）。

## 4. 清理与冻结核验

run 20261212-fr01：提交前 `docker ps -a` 归零，run 范围容器/网络/卷复核均 NONE
（cleanup.log，CLEANUP_DONE），不影响其他环境；`docs/design/` 零改动；发行 SQLite
`36315622…`、Vendor JSON `45622fbd…` SHA256 双核验不变。工作树=报告+证据目录+
5 文件机械格式修复（§0 表逐文件记录）。隔离恢复验证目录 `/tmp/fq-recovery-test`
仅含合成标记，未触碰任何运行中围栏。

## 5. 最终裁决

```ini
HEAD_VERIFIED = PASS
STATIC_CHECK = FAIL
TEST_COLLECTION = PASS
SINK_MODULE_REGRESSION = FAIL
DG_GATEWAY_NONREGRESSION = PASS
FIND_R_CONCURRENCY_OBSERVER = PASS
MIXED_INT_REPEATABILITY = PASS
FIND_S_JETSTREAM_PREFLIGHT = FAIL
FIND_S_KAFKA_PREFLIGHT = PASS
FIND_S_DEPENDENCY_RETRY = FAIL
FIND_S_NO_ACTIVE_FENCE_ON_PREFLIGHT_FAILURE = PASS
FIND_S_IPC_ACTIVATION_SAFETY = PASS
FIND_S_OPERATOR_RECOVERY = PASS
FIND_S_AUDIT_SAFETY = PASS
FIND_S_NATIVE_IO_SETTLEMENT = PASS_WITH_LIMITATIONS
INT_001_ALL_PROTOCOLS = PASS
INT_003_ALL_PROTOCOLS = FAIL
FIND_O_NONREGRESSION = FAIL
FIND_I_RECONCILIATION = FAIL
FROZEN_DESIGN_UNCHANGED = PASS
RELEASE_ARTIFACTS_UNCHANGED = PASS
CLEANUP = PASS
READY_FOR_FINAL_E2E = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. **FIND-R 达标**——并发判据已改为源侧首样本时间（阈值 30s 保留、出口验证未放松、
   别名断言保留），mixed 五轮串行 **5/5 PASS**（源侧差 2-3ms×5 轮），重复性成立。
2. **FIND-S 部分达标**——启动序/预检握手/激活闸门/围栏安全/人工恢复/审计安全在代码审查、
   模块测试与隔离工具验证层面成立；预检失败**不留 active 围栏**获活体实证；但
   **FIND-T（P1）使 JetStream 预检与依赖重试在运行时必败**，场景 1-3、9-10 无法获得
   真实链证据，故 FIND_S_JETSTREAM_PREFLIGHT / FIND_S_DEPENDENCY_RETRY = FAIL、
   NATIVE_IO_SETTLEMENT = PASS_WITH_LIMITATIONS。
3. **FIND-T 一行修复**（`worker_process.py:516` `source.`→`plan.`）后需复验：预检三红
   测试、场景 1-3/9-10、INT-003×3、IEC104 历史链、FIND-I 对账、FIND-O 非回归。
4. 限制如实列出：FIND-U（批跑瞬态）、证据 JSON 仅末轮全字段、DCEMS NOT_RUN。
5. READY_FOR_FINAL_E2E=NO（FIND-T 阻断历史链）；PRODUCTION_READY=NO。
