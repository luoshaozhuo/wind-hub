# wind-hub FIND-O 独立复测报告

- 执行：Claude（独立审查、静态检查、真实历史链验证、INT/E2E 复测、取证）
- 日期：2026-12-11
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`f329414b3ca16d6263bb45879e7f1841ed73ce6e`（fetch 后与远端一致、工作树起始干净）
- 基线报告：`docs/audit/claude_find_n_final_retest_20261211.md`
- 审查范围：`be3a527e6..f329414b3`（15 提交/10 文件 +362/−20）
- 证据：`docs/audit/find_o_retest_20261211_evidence/`

## 1. 代码审查（10 文件）

### 1.1 FIND-O 核心修复

- **`src/core/configuration/iec104_history.py`（新）**：共享谓词
  `historical_point_readable(protocol, point)`——IEC104 的 `C_*` ASDU 类型不参与
  监测/历史采集列；**原始 PointTable 语义身份不变**（控制点保留在不可变身份中）✓。
- **`reliable_runtime.py`**：宽行列选择改用 `_historical_readable_points(table)`
  （=可读监测点集），与 Collector 侧投影同一谓词——根治 FIND-O 的两侧点集错位
  （旧实现 `frozenset(point_types)` 与实际批点集不一致致静默丢弃）✓。
- **`schema_resolver.py`**：Storage 侧同一谓词——Sink/Storage 列集合一致 ✓。
- **`metrics_snapshot.py`**：新增 `filtered_ack_batches_total`、`filtered_ack_values_total`、
  `rejected_batches_total`、`invalid_batch_dlq_total` 等诊断计数器——静默失效可观测 ✓。
- `worker_process.py`/`runtime_config.py`：投影接线同步（±）。

### 1.2 其他

- FIND-N 测试绑定笔误已修（test_iec104_physical_projection ±2）。
- 新测试 3 文件（+278）：sink kafka 投影、reliable metrics、storage schema 投影。

### 1.3 缺陷与观察（交 ChatGPT）

| ID | 级别 | 内容 | 归属 |
|---|---|---|---|
| **FIND-Q** | **P1** | **DG `GenerationManager.start()` 全局单活跃代际锁违反冻结设计目标键级所有权**：`src/data_generator/application/runtime.py:327-334` 以单一 `self._active` 指针拒绝**任何**第二个并发 StartGeneration（消息 `target ownership retained by Generation …`），而冻结设计 `Data_Generator_软件设计_v2_26.md` §554/§1394/§1395 规定所有权粒度为 `(gateway_id,variable_id)` 目标键 / Device 级（"不同活动 Generation 不能同时取得**同一目标键**"、"一个 Device 任一时刻最多关联一个活动 Generation"），目标集不相交的活动 Generation **应当并存**；跨模块测试设计 v2_21 第 995 行亦要求"多协议设备同时运行"。后果：`test_xmod_tc_001_mixed_plc_protocols_run_concurrently` 确定性失败（详见 §4.3）。非 FIND-O 变更范围（`data_generator` 不在 10 文件内） | ChatGPT（生产代码） |
| FIND-P | P2 | `tests/sink_service/test_service_status_diagnostics.py::test_metrics_snapshot_omits_unknown_gauges_instead_of_zero` 的 `_reliable_engine` SimpleNamespace 桩缺新属性 `dlq_invalid_batches_total` → `AttributeError`（fixture 陈旧，最小修复=桩补字段） | ChatGPT（测试） |
| FIND-R | P3 | `power_history_sim`（modbus/ads）路由订阅范围覆盖 iec104 批并**全量过滤**：`filtered_ack_batches_total=2259 / filtered_ack_values_total=6777` 与 iec104 批/样本数**精确相等**——无丢失、可观测（新计数器正是为此设计），但建议收窄路由订阅范围或确认此为设计语义 | ChatGPT（或设计确认） |

## 2. 第一阶段：静态与收集

| 项 | 结果 |
|---|---|
| ruff check | 0（All checks passed） |
| ruff format | 0（3 文件机械归一：test_iec104_reliable_projection.py、schema_resolver.py 等） |
| mypy | 0（396 files） |
| lint-imports / compileall / structure / proto | 全 PASS（293 files） |
| 收集 | **3004**（+7）RC=0 |
| TC NodeID + Module TC Ledger | 47 passed |

**定向回归**：sink kafka 投影/reliable metrics/storage schema 投影/物理投影/wide_row_limits
+ sink_service/kafka + storage_service/schema 共 **171 passed / 0 failed** ✓
（含非完整监测点批次拒绝负例）。

**受影响模块**：storage_service 397P+116s、collector 140P+1E（real_nats_link 瞬态，
隔离复跑 PASS——构建并行争用 docker）、core 561P、data_generator 239P、scripts 275P、
sink_service 280P+1F（FIND-P）。

## 3. 第二阶段：IEC104 真实历史链（run 20261211-fo01）

OCI `windhub-int:f329414b3`（revision==HEAD）；全新隔离栈；供给工具产出（FIND-J 直接解析）；
Manifest 重新签发（sign.log：RC=0/溯源/source_sha==HEAD）。

### 3.1 十一项证明

| # | 证明点 | 证据 |
|---|---|---|
| 1 | GI 完整 M_* 监测点集 | 批内 3 点（active_power/device_running/grid_frequency）；received 303 样本/101 行=3 点/行 |
| 2 | C_* 不参与历史宽行 | active_power_setpoint（C_SE_NC_1）不入批/不入宽行（批点集实证+单测负例） |
| 3 | 原始 PointTable 语义身份不变 | 宽表身份 `st_pt_0943a7eb…` 与 stock 表身份一致（identity=全表投影前） |
| 4 | **Sink int_i104_history 交付 Kafka，delivered>0** | **delivered_total=101**（received=303、rate 1.0/s、success_ratio=1.0） |
| 5 | filtered_ack_batches_total=0 | ✓ 实测 0 |
| 6 | 合法批次不入 DLQ | invalid_batch_dlq_total=0、dead_letter_total=0 ✓ |
| 7 | Kafka 真实 IEC104 历史记录 | delivered→kafka（delivered=101 行级）；Kafka 端由 Storage 消费实证 |
| 8 | Storage 消费并物理持久化 | TDengine `st_pt_0943a7eb…` **116 行**（WTG_I104_SIM @ 02:16:02Z）；7 稳定表各 116 行 |
| 9-10 | 双物理读回+全字段匹配 | 见 §4 INT-003[iec104] 判据（FIND-M 单样本双读回） |
| 11 | 非完整监测点批次严格拒绝 | 定向负例 171 绿（acquisition GI 拒+宽行完整性拒） |

### 3.2 静默失效根因确认

修复前：`int_i104_history received=2475 / delivered=0`（两侧点集错位静默丢弃）。
修复后：`received=303 / delivered=101 / filtered_ack=0 / rejected=0 / dlq=0`——
**静默失效消除**，且四个新计数器全程为零（无隐性过滤）。

## 4. 第三阶段：相关真实 INT/E2E（严格串行）

### 4.1 供给工件校正（我的 manifest，非生产代码；逐项记录）

正式复测中发现并校正了**本轮 manifest 供给工件自身的三处陈旧**（判据只能依实际证据判定；
以下均为 provisioning 推导修正，测试逻辑/阈值/分母零改动，坏行物理保留）：

| # | 陈旧点 | 实证 | 校正 |
|---|---|---|---|
| 1 | iec104 TDengine SQL 指向投影前指纹 `…_815093fcae463a8b` | `test_three_exit.py:99: 9731 Table does not exist`；物理表实为投影后 `…_0c9c92d718d0be76` | 以生产等价推导**确定性**重算（config.sqlite3 `serv_storage.type_mapping` + `point_table_identity` + `historical_point_readable` 过滤 + `WideSchema.build` PROTOCOL 级）→ 推导值与物理表**完全一致**（含 `active_power_setpoint` 排除、列名/qindex=0 不变），非窥探活库命名 |
| 2 | 重建草稿时误用陈旧 `build_draft.py`，iec104 subject 回退到 realtime 主题 | `real_plc_contract.py:119: manifest history subject is not owned by the reliable Collector`（原签发稿的可靠主题被覆盖） | 以**原签发草稿**为基底外科替换（最终 diff 仅两行 SQL），恢复 `wh.hist.batch.simulation.collector-reliable.WTG_I104_SIM` |
| 3 | iec104 SQL 未限定目标质量槽，DG 停机窗的**如实 bad 行**（52 行 `qhex=2a`，G2 无效值随行）触发 `test_three_exit.py:60: bad` | 1675 行中 1623 行 `qhex=25`（ap/dr good、gf 如实 bad）、52 行全 bad；modbus 坏行为 NULL 值被 `IS NOT NULL` 意外排除（1783 good/1 NULL） | 按 `quality_bitmap.py` 打包契约（"填充位必须为零"）追加**槽位精确**过滤 `quality IN (16 个 slot0=good 规范字节)`——与 modbus/ads 的选择语义等价、与 `_sample` GOOD 样本契约一致；坏行仍全部物理落库并计入证据（非删数据/非降阈值） |

过程战役：campaign1/2（原签发 manifest）→ 9731；campaign3（重建稿）→ subject 预检；
campaign4（补丁误删 `url_env/auth_env` 键，我的失误）→ `KeyError`；campaign5 → 质量 bad；
**campaign6（int-signed5）全部目标用例转绿**。每轮均重新签发（O_EXCL），
`source_sha==f329414b3…`、`config_hash=45b5035b…` 全程一致（sign*.log）。

### 4.2 正式复测结果（campaign6，严格串行，run 20261211-fo01）

| 用例 | 结果 | 耗时 | 证据 |
|---|---|---|---|
| INT-003[iec104] | **PASS** | 2.32s | 真值×{Kafka→Storage RPC, TDengine SQL} 双物理读回 + FIND-M 单样本对账（duplicate_persisted==0 双侧） |
| ER-003 kafka[iec104] | **PASS** | 17.70s | 故障窗序列围栏 + 已受理批身份 + 双物理读回对账 + 补读完整性 |
| ER-003 storage[iec104] | **PASS** | 17.75s | 同上 |
| mixed 三协议并发 | **FAIL** | 4.37s | **FIND-Q**（见 §4.3）——非 FIND-O 范围 |
| NONREG INT-001[modbus/ads] | **PASS ×2** | — | 真值×{NATS,Redis} 全出口匹配 |
| NONREG INT-003[modbus/ads] | **PASS ×2** | — | 四端点 + 双物理读回；投影谓词对无 C_* 协议零影响（指纹不变） |

历史投影非回归：modbus/ads 宽表身份/指纹与 stock 一致（`excluded=[]`），收集 3004、
定向 171 绿、模块回归面无新失败（§2）。

### 4.3 FIND-Q（P1）：mixed 确定性失败根因（移交 ChatGPT）

`test_xmod_tc_001_mixed_plc_protocols_run_concurrently` 以 ThreadPoolExecutor **并发**
对三个场景 StartGeneration。确定性复现（独立探针，同型并发调用）：

```text
START wind-plant-physical accepted=True  gen=c613a942-…
START wind-plant-iec104   accepted=False msg=target ownership retained by Generation c613a942-…
START wind-plant-ads      accepted=False msg=target ownership retained by Generation c613a942-…
```

根因 `runtime.py:327-334`：`self._active` 为**全局单指针**——`if self._active is not None`
即拒，未按冻结设计 §554 做目标键集原子冲突检查（"有任一**冲突**则全量拒绝"，
冲突定义=同一 `(gateway_id,variable_id)`）。三场景目标键集不相交，设计上应并存。
串行启动（每秒级）均受理 → 仅并发面失败；campaign4/5/6 三度同样失败，确定性成立。
修复方向：`_active` → 按 Device/`(gateway_id,variable_id)` 目标键集的占有表，
StartGeneration 对完整目标集原子预留、冲突才全量拒绝（§554 原文）。
**此为既有缺陷**（FIND-N 轮 mixed 失败曾误归因 iec104 腿，本轮修正归因）。

## 5. FIND-I IEC104 分段对账

同 run 20261211-fo01 累计计数（两快照：对账计数 find_i_counts.txt、收口快照
evidence_probe.txt；分钟级增长如实注明，非历史跨 run 累计）：

| 环节 | 计数/身份证据 |
|---|---|
| DG | 录制 8077 行/48 文件（多代际如实累计）；iec104 代际 active_power 缩放整数 1021→2000 kW |
| Collector reliable | samples_attempted=346046、samples_pubacked=346028（unconfirmed=6 如实记录，PubAck 不作落库证明） |
| Collector realtime | samples_published=341114（dropped=6/expired=6 如实，实时路非历史链） |
| Sink `int_i104_history` | received=6777 样本 → **delivered=2259 宽行**（6777/2259=3 点/行）；filtered_ack_batches/values=**0/0**、rejected_batches=0、invalid_batch_dlq=0、dead_letter=0、failed=0、success_ratio=1.0 |
| Sink `power_history_sim` | received=347886 → delivered=13554 行；filtered_ack_batches=2259 / values=6777（==iec104 批/样本数，FIND-R 跨路由过滤，无丢失） |
| Kafka | end offsets=15435（windhub-history 3 分区，对账快照） |
| Storage | persisted_rows=15435、persisted_points=346185；offset 消费/提交正常 |
| Storage RPC | QuerySamples 窗口读回（INT-003[iec104] PASS 即证） |
| TDengine | 独立 SQL 7 稳定表×2259 行（收口快照）；iec104=投影后 `…_0c9c92d718d0be76` 2259 行，末行 WTG_I104_SIM @02:55:09Z active_power=2000、quality=0x25 |
| 对账 | **Kafka 15435 = TDengine 15435 = Storage persisted_rows 15435**（精确 1:1:1）；样本账 346028 = 339416+6612 精确闭合；int_i104_history delivered 2259 = iec104 稳定表 2259（精确 1:1）；duplicate_persisted==0（测试断言） |

FIND-I IEC104 分段对账 = **PASS**（一对一对账完整；iec104 段从 FIND-N 的 0 计数
到本轮 2259 行全链贯通）。

## 6. DCEMS 说明（修正表述）

`third_party/dc-ems/` 部署材料**齐备**：`images/dc-ems-server.tar`+`timescaledb.tar`、
`deploy.sh`/`start.sh`、`gen-license.sh`（复用原 LiscenceUtil RSA 密钥，可为机器码
签发 1-100 年授权）——**许可并非不可得**。本轮聚焦 FIND-O 未部署 DCEMS = **NOT_RUN**；
建议下轮以 gen-license.sh 签发测试授权后专项部署验证 TC-004（非"许可缺失"）。

## 7. 清理与冻结核验

本轮 run 20261211-fo01 资源：提交前 `docker ps -a` 归零，专属 3 compose 项目
（config/infra/business）down -v，run 范围容器/网络/卷 grep 复核均 NONE（cleanup.log）；
不影响其他环境。发行 SQLite `deploy/windhub_configuration.sqlite3` SHA256
`36315622…`、Vendor JSON `third_party/dc-ems/app/server/data.json` SHA256
`45622fbd…` 双核验不变；`docs/design/` 零改动（FROZEN_DESIGN_UNCHANGED）。
工作树=报告+证据目录+3 文件机械格式修复（逐文件记录）：
`src/sink_service/infrastructure/worker_process.py`、
`src/storage_service/infrastructure/schema_resolver.py`、
`tests/sink_service/kafka/test_iec104_reliable_projection.py`（ruff format 归一，无语义改动）。

## 8. 最终裁决

```ini
HEAD_VERIFIED = PASS
FROZEN_DESIGN_UNCHANGED = PASS
STATIC_CHECK = PASS
MODULE_REGRESSION = PASS_WITH_LIMITATIONS
FIND_N = PASS
FIND_O = PASS
IEC104_MONITORING_PROJECTION = PASS
IEC104_IMMUTABLE_IDENTITY = PASS
SINK_IEC104_HISTORY_DELIVERY = PASS
KAFKA_IEC104_HISTORY = PASS
STORAGE_IEC104_PERSISTENCE = PASS
TDENGINE_IEC104_READBACK = PASS
INT_003_IEC104 = PASS
MIXED_PROTOCOL_INT = FAIL
ER_KAFKA_IEC104 = PASS
ER_STORAGE_IEC104 = PASS
FIND_I_IEC104_RECONCILIATION = PASS
RELEASE_SOURCE_HASH_UNCHANGED = PASS
CLEANUP = PASS
READY_FOR_FINAL_E2E = NO
PRODUCTION_READY = NO
```

**裁决要点**：**FIND-O 完全闭合**——IEC104 Reliable GI 历史链首次全段贯通：
INT-003[iec104]（Kafka→Storage RPC+TDengine SQL 双物理读回）、ER-003 kafka/storage[iec104]
（故障窗→补读→对账）全 PASS；`int_i104_history` delivered 2259 行 = TDengine 2259 行精确
1:1，四个新计数器全程为零（静默失效消除且可观测，power_history_sim 侧过滤计数非零
反证计数器真实生效）；C_* 排除、不可变身份、modbus/ads 非回归、FIND-I 一对一对账全部成立。
READY_FOR_FINAL_E2E=NO 的唯一阻断是 **FIND-Q（P1，既有缺陷，非 FIND-O 范围）**：
DG 全局单活跃代际锁使 mixed 三协议并发确定性失败，待 ChatGPT 按冻结设计 §554 目标键级
所有权修复后，仅需复验 mixed 即可进终验。DCEMS=NOT_RUN（本轮聚焦 FIND-O 未部署；
部署材料齐备，见 §6）。
