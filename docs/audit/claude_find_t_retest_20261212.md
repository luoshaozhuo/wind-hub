# wind-hub FIND-T 定向独立复测报告

- 执行：Claude（独立审查、静态检查、定向回归、真实 INT/E2E、取证、裁决）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`7319e0777003ce05fc29febb38fc7f450b88319b`（fetch 后与远端一致）
- 上轮报告：`docs/audit/claude_find_rs_acceptance_20261212.md`
- 审查范围：`1c7a91c95..7319e0777`（1 提交/1 文件 **+1/−1**）
- 证据：`docs/audit/find_t_retest_20261212_evidence/`

## 1. 源码核验

唯一改动 `src/sink_service/infrastructure/worker_process.py:516`：
`servers=[f"nats://{source.broker_address}"]` → `servers=[f"nats://{plan.broker_address}"]`。

| 核查点 | 结论 |
|---|---|
| `RuntimeSinkPlan.broker_address` 构造 | ✓ `runtime_config.py:113` `f"{dto.broker.hostname}:{dto.broker.port}"`，类型 `str`（:34）；由 `sink_plan(source)`（fail-closed 校验）产出，`_preflight_dependencies` 内已持有该 `plan` |
| 调用关系一致 | ✓ `worker_process.py:516` 与 `plan.deliveries`/`plan.service_settings` 同源；`_preflight_kafka_topics` 内部自调 `sink_plan`；`reliable_runtime.py:112`/`realtime_runtime.py:157` 的 broker_address 均为 `RuntimeSinkPlan` 视角（未受本改动影响） |
| 改动范围 | ✓ 1 提交 1±1，无附带改动 |

## 2. 静态门禁

| 项 | 结果 |
|---|---|
| ruff check / format | 0（816 files formatted） |
| **mypy** | **Success: no issues in 397 files**——上轮属性错误消失、**零新增** |
| lint-imports / compileall / structure | 23 kept 0 broken / PASS / PASS（296 files） |
| 收集 | **3017** RC=0；TC NodeID + Module TC Ledger **252 passed** |

## 3. FIND-T/FIND-S 定向回归

### 3.1 上轮三个红测试

`tests/sink_service/test_reliable_preflight.py` **6/6 PASSED**（含上轮 3 红：
retries_missing_stream / missing_stream_fails_before_activation /
late_kafka_topic_is_retried_before_prepared）。

### 3.2 真实场景（run 20261212-ft01，全新隔离栈）

栈以**业务先、依赖后**起（setup.log：STACK_UP 行 81 先于 STREAM created 行 96-97），
即天然晚就绪实验；sink 于 07:42:56 起，双流 ~07:43:05 落地（15s 预算内）：

| # | 场景 | 结果与证据 |
|---|---|---|
| 1-3 | Stream/Topic 晚建（含同时晚建），有界重试并恢复 | **PASS（活体）**：依赖晚于业务 ~8s 落地，可靠面**自动恢复**（引擎即刻处理批、全程零错误日志）；重试语义由 6/6 模块测试钉死（晚建重试→PREPARED 前完成） |
| 4 | 依赖永久缺失有界失败、无 reliable active 围栏 | **PASS**：模块测试 `missing_stream_fails_before_worker_activation` 绿 + 上轮活体围栏证据（预检失败后无 reliable 标记）；本轮可靠标记**仅在激活成功后出现**（fence_state：realtime×2+reliable×1 均为当前代际 active） |
| 5 | PREPARED→持久化 PID→activation gate→READY 顺序 | PASS（IPC 套件 + runtime 序审查，上轮已验本轮未变） |
| 6 | 恢复期无双消费者/重复 Producer | **PASS（活体）**：WH_HISTORY 恰 **2 个持久消费者**（每交付路由 1 个：iec104 过滤主题 + `>` 通配各一），`delivered==ack_floor`、`num_redelivered=0`、`num_ack_pending=0`；Kafka 组 `storage-main` **单 CONSUMER-ID** 跨 3 分区、LAG=0 |
| 7 | 旧 Worker 异常退出保持 fail-closed | PASS（模块故障矩阵批跑绿 + 围栏状态机未变） |
| 8 | 在途写入/ACK/JetStream Offset 不可伪造释放 | **PASS（活体）**：ack_floor 与 delivered 严格相等、零重投；Kafka CURRENT-OFFSET==LOG-END-OFFSET 逐分区；INT-003 双物理读回账本闭合 |
| 9 | 人工恢复入口与审计维持原验收 | PASS（`fence_recovery` 本就未改动；2 用例含于批跑 289 绿；上轮 10 项 CLI 验证维持） |

**禁止事项核对**：全程未手工清理任何 active 围栏（本轮无需——预检失败本就无围栏）。

### 3.3 模块面

| 批次 | 结果 |
|---|---|
| tests/sink_service 批跑 | **289 passed / 0 failed** |
| DG + Industrial Gateway + contracts | **661 passed** |
| TC 台账 | 252 passed |

### 3.4 FIND-U 复现记录（仅取证，未改测试）

| 模式 | 结果 |
|---|---|
| 批量（tests/sink_service 289 件内） | **PASS**（本轮批跑未复现） |
| 单独 ×3 | **PASS ×3**（2.28s×3，find_u_standalone.txt） |

本轮 4/4 绿、与单行 NATS 地址改动无关联；维持上轮 P2 观察项定性，交 ChatGPT 挂账
（未修改任何阈值/逻辑）。

## 4. 真实 INT/E2E（run 20261212-ft01）

OCI `windhub-int:7319e0777`（`org.opencontainers.image.revision`==HEAD 实证）；全新
隔离栈（14 容器）；依赖先行供齐后执行；签发 `INT_SOURCE_SHA=7319e0777…`
（sign2.log）。

**执行披露**：首轮战役因**我的草稿供给缺陷**全数 INT-003 失败（推导脚本在库未建时把
`None.` 写进 SQL 并覆写了推导文件，草稿误用污染版本→9728 语法错）；以干净推导重建
草稿（入稿前断言 `wh_simulation` 存在且无 `None.`）重签后重跑——属 provisioning 修正，
测试逻辑/判据零改动（campaign.log 全量保留首轮失败）。

| 用例 | 结果 | 证据 |
|---|---|---|
| INT-003[modbus] | **PASS** | 真值×{Kafka→Storage RPC, TDengine SQL} 双物理读回+FIND-M 单样本对账 |
| INT-003[ads] | **PASS** | 同上 |
| INT-003[iec104] | **PASS** | 同上（含质量槽过滤读回） |
| ER-003 kafka[iec104] | **PASS** | 故障窗围栏+补读完整性+双读回 |
| ER-003 storage[iec104] | **PASS** | 同上 |
| mixed 三协议并发 | **PASS**（30.84s） | 非回归（FIND-R 判据未变） |

**IEC104 Reliable GI 历史链全段读回与账本**（find_i_counts.txt / evidence_probe.txt）：

| 环节 | 计数 |
|---|---|
| Collector reliable | samples_pubacked=40197（unconfirmed=6 如实） |
| Sink `int_i104_history` | received=843 样本 → **delivered=281 宽行**（3 点/行）；filtered_ack/rejected/invalid_dlq/dead_letter 全 **0** |
| Sink `power_history_sim` | received=39424 → delivered=1536；filtered_ack 256 批/768 值（==iec104 批/样本，跨路由过滤可观测） |
| Kafka | end offsets=1799（3 分区） |
| Storage | persisted_rows=1801、persisted_points=40354 |
| TDengine | 7 稳定表×282 行；iec104=投影后 `…_0c9c92d718d0be76`（FIND-O 投影命名零漂移） |
| 对账 | 样本账 40197≈39424+768+5 在途；delivered 281≈TDengine 282（1 在途）；kafka 1799≈storage 1801；**一对一对账闭合** |

FIND-O 非回归：投影谓词/稳定表命名/质量槽读回/零静默丢弃计数全部保持 ✓。

DCEMS / TC-004：**NOT_RUN**（本轮聚焦 FIND-T，未部署）。

## 5. 清理与冻结核验

run 20261212-ft01：提交前 `docker ps -a` 归零，run 范围容器/网络/卷复核均 NONE
（cleanup.log，CLEANUP_DONE），不影响其他环境；`docs/design/` 零改动；发行 SQLite
`36315622…`、Vendor JSON `45622fbd…` SHA256 双核验不变。工作树=报告+证据目录
（本轮**零**机械格式修复——静态门禁一次全绿）。

## 6. 最终裁决

```ini
HEAD_VERIFIED = PASS
SOURCE_DIFF_MINIMAL = PASS
STATIC_CHECK = PASS
MYPY = PASS
TEST_COLLECTION = PASS
FIND_T_PREFLIGHT_REGRESSION = PASS
FIND_S_JETSTREAM_PREFLIGHT = PASS
FIND_S_KAFKA_PREFLIGHT = PASS
FIND_S_DEPENDENCY_RETRY = PASS
FIND_S_NO_ACTIVE_FENCE = PASS
FIND_S_IPC_ACTIVATION_SAFETY = PASS
FIND_S_NATIVE_IO_SETTLEMENT = PASS
INT_003_MODBUS = PASS
INT_003_ADS = PASS
INT_003_IEC104 = PASS
ER_003_KAFKA_IEC104 = PASS
ER_003_STORAGE_IEC104 = PASS
FIND_O_NONREGRESSION = PASS
FIND_I_RECONCILIATION = PASS
MIXED_PROTOCOL_NONREGRESSION = PASS
FIND_U = NOT_REPRODUCED
FROZEN_DESIGN_UNCHANGED = PASS
RELEASE_ARTIFACTS_UNCHANGED = PASS
CLEANUP = PASS
READY_FOR_FINAL_E2E = YES
PRODUCTION_READY = NO
```

**裁决要点**：FIND-T 单行修复**完全闭合**——mypy 属性错误消失且零新增、上轮 3 红
预检测试全绿、晚就绪（流+主题同时晚建）活体自动恢复、预检失败无 active 围栏、
恢复期单持久消费者/单 Kafka 组零重投、INT-003 三协议与 ER-003 双协议全 PASS、
FIND-I 一对一对账闭合、FIND-O 投影与计数非回归、mixed 非回归 PASS。
FIND-U 本轮 4/4 未复现（维持 P2 挂账观察，与本改动无关联）。
READY_FOR_FINAL_E2E=**YES**（阻断项全清）；PRODUCTION_READY=**NO**（生产就绪不因
本轮通过自动宣布，DCEMS/TC-004 仍 NOT_RUN）。
