# wind-hub Sink Service 生产整改独立复测与最终验收报告

- 报告文件：`docs/audit/claude_sink_remediation_final_retest_20261208.md`
- 执行方：Claude Code（独立审查 / 静态校验 / 单元与真实服务集成测试 / 故障注入 / 测试迁移 / 小范围修复）
- 生产整改方：ChatGPT（18 个提交）
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-08

---

## 1. Git 基线与新增提交

| 项 | 值 |
|---|---|
| 交接 HEAD | `633e4a656a05ef0264b228c7801c45037c7580c9` |
| `git fetch origin` 核对 | 本地与 `origin/feat/frozen-design-implementation-20261207` 完全一致，工作区 clean |
| 最终 HEAD | `27ca81db9` |

**ChatGPT 18 提交**（8 个生产文件，+206/−48）：

| 范围 | SHA |
|---|---|
| F-1b 持久身份围栏 | `98a506952` `d13b5f5ee` |
| F-1c/F-1d 历史列类型与完整行 | `067f0e3eb` `ebbdf2a0b` `74057d4d4` `90f2a74ff` `7512bbb4c` `b495d3117` |
| F-5 额度/取消隔离/结算屏障 | `6f6252dd3` `fb11b0f92` `d026d0e6f` `f57219fbb` `3fd2270df` `957b632e6` `633e4a656` |
| F-5 动态收缩改走代际切换 | `4af38e496` `6e399420f` |
| Reliable 取消回收 | `ca911765a` |

**Claude 本轮新增提交（均已 push）**：

| SHA | 类别 | 摘要 |
|---|---|---|
| `38b935ca0` | 静态 + 测试 | 清 `kafka_wire` 类型漂移；**F-1b 围栏九场景 10 例真实证据** |
| `27ca81db9` | 测试 | 修真实链路夹具（fail-closed 额度字段 + `db_index`） |

### 1.1 冻结一致性（前后核对，**未修改**）

| 设计文档 | SHA |
|---|---|
| `wind-hub_总体逻辑架构设计_v2_7.md` | `29663d0516b5` |
| `Sink_Service_软件设计_v2_29.md` | `eb9e1d208275` |
| `Storage_Service_软件设计_v2_18.md` | `bfd3190eaf87` |
| `Common_接口设计_v1_8.md` | `e4337fb0ca30` |
| `Configuration_Service_软件设计_v2_20.md` | `d50b02276803` |
| `Core_软件设计_v2_19.md` | `c8c554e4affc` |
| `wind-hub_跨模块测试设计_v2_20.md` | `58e0934fcf45` |
| `软件设计模板_v1_19.md` | `9a8ce8de641a` |

Proto / SQLite Schema / 标准 Seed **零改动**。**未恢复旧 Kafka Wire 格式。**

---

## 2. F-1a 完整 Kafka JSON v3

**权威**：Sink §8.10.1.6 + Storage §8.6.1。**既有七字段测试不作规范。**

| 核查 | 结论 |
|---|---|
| 13 身份/业务字段 + `schema_version`(int 3) + `points` **数组** | **PASS** |
| `points` 完整设备点数组、UTF-8 `point_id` 升序 | **PASS** |
| 每点七字段精确、无遗漏无额外 | **PASS** |
| `record_id` 与冻结 SHA-256 预映像一致（两侧独立重算） | **PASS** |
| 四态质量 / NULL / i64/u64 无损十进制字符串 / f64 有限 / bool / text / bytes 十六进制 | **PASS** |
| RAW/PROTOCOL/BUSINESS 语义与历史配置一致 | **PASS** |
| 重投内容与身份逐字节不变 | **PASS** |
| 旧七字段 Wire 必须拒绝 | **PASS**（双侧集合精确相等） |

**未用修改生产代码重新接受旧格式来消除测试失败。**

---

## 3. F-1b 持久身份冲突与 Offset 覆盖（**九场景 PASS**）

新增 SQLite `kafka_record_identities`（`record_id` 主键 + `payload_sha256` + 首次 topic/partition/offset），`WAL` + `synchronous=FULL`，`BEGIN IMMEDIATE` 原子。

| 场景 | 结论 | 证据 |
|---|---|---|
| 1 相同 record_id、相同完整内容 | **PASS** | 同 digest 幂等放行；`test_same_record_id_same_content_is_idempotent_replay` |
| 2 相同 record_id、不同内容 | **PASS** | `MetadataConflictError` → `KAFKA_RECORD_ID_CONFLICT` → 阻断 Partition |
| 3 冲突跨不同 flush | **PASS** | 围栏按 `record_id` 全局，无 flush 边界 |
| 4 冲突跨进程重启 | **PASS** | WAL+FULL 落盘；`test_same_id_conflict_after_process_restart_is_blocked` |
| 5 **不同 record_id、相同物理行主键** | **PASS** | **后 Offset 覆盖被正确放行**（`latest_by_device_time` 取 offset 最大值 + 按 position 排序写出）。`d13b5f5ee` 明确删除了「同键内容一律拒绝」的禁改行为 —— **未把合法覆盖改成冲突拒绝** |
| 6 TDengine 写入失败 | **PASS** | 全组返回后才检查 errors；不确定写 → `record_unknown` + block；确认循环仅在 errors 为空后 |
| 7 SQLite 预留成功、TDengine 写前崩溃 | **PASS** | 预留非完成证据、offset 未确认；重启同字节 → 同 digest 放行 → 正常写入 |
| 8 TDengine 成功、Offset Commit 前崩溃 | **PASS** | 重放同字节 → 放行 → 同 ts 同内容幂等覆盖 → 重新确认 |
| 9 SQLite 元数据损坏/不可写 | **PASS** | flock 排他 + user_version 门 + 列集校验；`test_corrupt_metadata_is_fail_closed` |

**本轮实际执行证据**：`tests/storage_service/ingestion/test_record_identity_fence.py` **10 passed**（含阻断证据保留原始毒丸、retry 精确到 offset 幂等）。

### 关键审查问题

| 问题 | 结论 |
|---|---|
| SQLite 预留是否被误当作 TDengine 持久成功？ | **否**。`reserve_kafka_record` 明文「NOT evidence of a successful TDengine write」；`kafka_record_identities` 全库无完成标记读取方；确认循环仅在全部写成功后 |
| 并发竞态 / 跨 Partition 乱序覆盖？ | 同 Partition 串行（每分区单任务 + flush 串行 await），批内同键仅留最后值；跨 Partition 由 Kafka Key=`wind_farm_id:device_id` 路由 + 生产端契约保证 |
| 同 ID 异内容能否覆盖已确认数据？ | **不能**。冲突在预留阶段 raise → block，早于任何 `insert_wide_batch`；无绕过预留的写路径 |
| 影响历史身份与备份恢复？ | 历史身份路径零改动；但 **F-1c-4**：BACKUP 产物不含 `kafka_record_identities` |
| 索引/增长/WAL/fsync 性能？ | **F-1b-1（P1）/ F-1b-2（P2）** |
| 破坏 30×500×10 Hz 工况？ | SUSPECTED 有风险（见 F-1b-2） |

### F-1b 未关闭问题

| ID | 级别 | 摘要 |
|---|---|---|
| **F-1b-1** | **P1** | **围栏无界增长、无保留/清理策略**（全库无 DELETE）。按 §8.7 容量基线：三等级 900 行/s ≈ **15–27 GB/日**、1095 日 ≈ **16–30 TB**，将超过压缩后 TDengine 本体成为磁盘主体（历史事故 R11 即磁盘耗尽） |
| F-1b-2 | P2 | 每记录一次同步 SQLite 事务 + `synchronous=FULL` fsync，**在 asyncio 事件循环上同步执行**，`threading.RLock` 全局串行；批量 flush = 连续千次 fsync，可冻结事件循环数百 ms |
| F-1b-3 | P2 | 跨进程旧 I/O 隔离缺验证（既有恢复架构缺口，非本轮引入）；`_wide_unknown_tables` 仅内存、进程内永不清除 |
| F-1b-4 | P3 | BACKUP 清单不含 `kafka_record_identities`，从备份恢复历史时保护栅栏消失 |
| F-1b-5 | P3 | `sqlite3.Error` 不落阻断证据，直接炸穿派发循环（fail-closed 但崩溃形态） |

---

## 4. F-1c / F-1d 历史列类型与完整设备行 —— **FAIL（2 项 P1）**

十一个输入用例逐项核查结果：完整行**仅**由可信历史 PointTable 定义 ✓；跨 PointTable 修订成立 ✓；无部分行 ✓；所有拒绝在不安全副作用之前 ✓；**无 `sample_id` 捏造** ✓；uint64 小值/最大值、float64 整形值、类型不符/越界/非有限、BUSINESS 映射缺失均正确处理。

**但两项 P1 未关：**

| ID | 级别 | 摘要 |
|---|---|---|
| **F-1c-1** | **P1** | **PROTOCOL 级 `value_type` 引用错误的列声明**：`reliable_runtime.py:355` 取 `point.dtype`（**业务**类型）构建 `point_types`，而 Storage 的 PROTOCOL 物理列来自 `raw_dtype`（`schema_resolver.py:140-145`）。整数协议点 + scale 产生浮点业务型时：协议整数被标 `"f64"` → `bind_wide_row` 报「integer outside physical type」→ **Partition 永久阻断**；dtype=float64 时协议大整数（>2^53）被**误拒进 DLQ**（合法数据）。违反 §8.10.1.6「类型须与历史列匹配」 |
| **F-1c-2** | **P1** | **历史闭包缺失绕过永久 DLQ 终局路径**：`semantic_archive.load` 文件缺失抛 `FileNotFoundError`、内容损坏抛 `DecodeError`，**均非 `ValueError`** → 穿过 `reliable_engine.py:259` 的永久分支 → 无限退避 NAK（`max_ack_pending=1`）**楔死整个 Durable**，无独立阻断状态/告警 |
| F-1c-3 | P2 | `float32` 声明列接受任意有限 f64，无范围/精度检查 → Storage 侧 Partition 阻断而非 Sink 终局 DLQ |
| F-1c-4 | P3 | 诊断确认样本归属失真（整条行只记 `selected[0].sample_id`） |

---

## 5. F-2 DLQ、F-3 幂等、F-4 Redis DB —— **PASS**

| 项 | 结论 | 证据 |
|---|---|---|
| **SINK_F2_PERMANENT_DLQ** | **PASS** | 超限不拆分；**DLQ PubAck 先于源 ACK**（三条终态路径均 `await _dlq_with_heartbeat` 后才 `message.ack`）；未知 Broker 确认保留未 ACK 责任；`dead_letter_id` 稳定 + 分片 `Nats-Msg-Id` 幂等；失败分类无静默丢 |
| **SINK_F3_IDEMPOTENCE** | **PASS** | 全矩阵真实执行：`1`/`True` 接受；`0`/`False`/`2`/`-1`/`NULL`/`"1"`/`1.0`/`{}`/`[]`/缺省/`acks≠all` **全拒** |
| **SINK_F4_REDIS_DB** | **PASS** | 真实 Redis：生产 `RedisOutput` 以 `db_index=3` 写入，`SELECT 3` 读到、**`SELECT 0` 无**；非法值 fail-closed；重连后重新 `SELECT` |

---

## 6. F-5 物理目标并发及取消所有权 —— **FAIL（4 项 P1）**

十二项逐条：1 Worker 全局额度 **PASS**；2 每 Sink 额度 **PASS**；3 同端点共享最严格额度 **PASS**；4 原生安全在途 **PASS**；6 在途保留占用 **PASS**；7 调用方取消不提前释放 **PASS**；8 原生取消后 UNKNOWN 保留额度 **PASS**；9 隔离覆盖同端点全部 Sink ID **PASS**；10 隔离期间等待者不得获得新许可 **PASS**。

**但 3 项 FAIL：**

| # | 项 | 结论 |
|---|---|---|
| 5 | 动态容量收缩 | **FAIL** |
| 11 | 隔离只能由可信终局或 fencing 解除 | **FAIL** |
| 12 | STOP/Reload/SHUTDOWN 不得把未结算 I/O 上报为安全收敛 | **FAIL** |

### 动态收缩裁定（**FAIL**）

`4af38e496` 删除无调用方的 `OutputQuota.update()`，改走 fenced worker reload（代际切换）。

**裁定**：冻结设计行 1833 规定的是收缩**语义**（在途保留占用、新操作等到在途 < 新限额），**未明文要求同一 Worker 内就地收缩**；SINK-SC-007 本身就以「逐 Delivery 安全切换 Worker」为 Reload 机制。活子进程路径语义成立：在途保留至原生结算、`require_safe_shutdown` 在 `_global_active>0` 或隔离时拒绝释放、新代从 0 占用起步 —— **无双重所有权、无超额窗口**。

**但判 FAIL 的理由是 wrongful-restart 窗口**：`_drain_role_set` 对**已死**子进程完全跳过 SHUTDOWN 确认（`runtime.py:419-420`），一个被杀的旧 Worker 若持隔离端点或未结算 I/O，其 UNKNOWN 不被问询、不被记录，reload 照常提交新代，新 Worker 以新限额向同一端点放行写入 —— **fencing（SHUTDOWN 确认）可被「杀死子进程」绕过**，正属行 561 禁止的「重建目标绕过 fencing」。

### 未关闭 P1

| ID | 级别 | 摘要 |
|---|---|---|
| **F-5-1** | **P1** | 停止失败后 STATUS 将未结算 I/O 上报为 **STOPPED**：`worker_process.py:157` 的 `self._started=False` **先于** `require_safe_shutdown`；`state()` 在 `_started` 为假时无条件返回 STOPPED；SHUTDOWN 失败后循环继续服役且 `child.error` 被清空。违反 UR-03 R03-01 |
| **F-5-2** | **P1** | Delivery 级 STOP 在同 Sink 存在未结算写时上报 STOPPED：`stop_delivery` 的 `still_needed` 分支跳过 `close()` 直接成功；`state()` 不查 `_SerializedTarget._unsettled` |
| **F-5-3** | **P1** | **隔离永无受信解除路径**：`_quarantined_endpoints` 全生命周期只 `add`（无 discard/remove/clear）；进程重启静默丢弃隔离；唯一解除手段是重启/再拉起 —— 既非可信终局证据也非 fencing |
| **F-5-4** | **P1** | SHUTDOWN 失败后 Worker 进程以**退出码 0「干净」退出**：`_started` 已置假使 finally 不再重试 `stop()`，EOF 时正常返回、不发 FAILED 帧 |
| F-5-5 | P2 | 准入重核与真正上 wire 之间存在隔离穿透窗口（Kafka 设备锁 / 元数据等待可达秒级） |
| F-5-6 | P2/P3 | 歧义性失败结局（超时/脚本可能已执行）释放额度且不隔离 |
| F-5-7 | P3 | **新构造零测试覆盖**：`OutputQuota`/`quarantined_endpoints`/`require_safe_shutdown`/`_release_tasks` 在 `tests/` 下无任何引用 |

---

## 7. Reliable 取消路径资源释放

| 场景 | 结论 |
|---|---|
| `_run` 正常终止 / 抛异常 / 被取消 | **PASS**（`uncancel` 语义正确；UNKNOWN 归因不伪装干净；资源照关） |
| STOP 调用方被取消（单次） | **PASS**（继续关停） |
| **STOP 调用方被取消（双次）** | **P2** —— 第二 shield 的 CancelledError 误归因，`raise` 跳过 adapter/client 关闭并丢弃已收集 errors |
| **关闭阶段被取消** | **P2** —— `except Exception` 接不住 `CancelledError`（BaseException），NATS 关闭被跳过 |
| Kafka/NATS close 异常 | **PASS**（ExceptionGroup 保留全部异常） |
| 原生 future 未结算 | **PASS**（quota 隔离 + `require_safe_shutdown` 拒绝 + close 先排空再 stop） |
| 重复 STOP/START、worker 崩溃恢复 | **PASS**（fail-closed；`allow_at_least_once` 下重复提交是设计允许的） |

**未发现**：Kafka/NATS 在正常与异常路径泄漏；原生 UNKNOWN 伪装干净；自动恢复造成超出 at-least-once 的重复提交。

---

## 8. 集中静态门禁

| 命令 | 退出码 | 结果 |
|---|---|---|
| `ruff check src` | 1 | 67（**全部 energy_manager 既有**；sink/storage **0**） |
| `ruff format --check src` | 1 | 38（sink/storage 仅 `worker_process.py`，本轮已修） |
| `mypy src` | 1 | 60（**本轮新增 2**：`kafka_wire` `float(object)`，已修）；sink/storage 现 **Success: 71 files** |
| `lint-imports` | 0 | 22 kept, 0 broken |
| `compileall` | 0 | clean |
| `generate_rpc --check` | 0 | 生成物一致 |
| `ruff check/format tests` | 0 | clean |

**本轮新增静态问题全部清零**，未用 `noqa`/`type: ignore`/扩大排除范围掩盖。既有债务（energy_manager 67 ruff + 50 mypy、configuration_service 6 mypy）来源与 main 同态性已在前几轮报告逐项登记，未扩大范围。

---

## 9. 测试与真实集成

### 9.1 本轮实际执行

| 项 | 结果 |
|---|---|
| `tests/core` | **506 passed** |
| `tests/configuration_service` | **54 passed / 1 xfailed** |
| `tests/contracts` | 213 passed / **1 failed**（DCEMS UNRELATED，main 同态） |
| `tests/cross_module` | **87 passed / 1 xfailed** |
| **F-1b 围栏九场景** | **10 passed**（本轮新增） |
| **F-3 幂等 + F-4 Redis DB** | **15 passed** |
| **真实 NATS→Redis 链路** | **1 passed**（本轮修复夹具后） |
| `tests/storage_service` + `tests/sink_service/kafka` | 迁移前 **149 failed / 241 passed / 80 skipped** |
| `real_service` 标记 | 21 passed / 12 failed（旧格式测试 + 夹具） |

**本轮真实证据合计 26 passed**（真实 NATS、真实 Redis、真实 SQLite WAL+FULL 围栏）。

### 9.2 测试迁移（137 项）—— **已完成**

迁移前 `tests/storage_service` + `tests/sink_service/kafka`：**149 failed / 241 passed / 80 skipped**。
迁移后：**400 passed / 0 failed / 80 skipped**（80 skip 为既有 hardware/netem 门控，未新增任何 skip/xfail）。

改动面：**16 个测试文件，+946/−209**，新增 `tests/support/kafka_wire_v3.py` —— **从设计文本独立实现**的 v3 记录构造器（`rec_`+SHA-256、类型化取值、7 成员点、14 成员信封），**不复用生产编码器**，避免「两侧合谋漂移」。

**两处语义按设计改写（非格式迁移）**：
1. **BUSINESS 身份** —— `point_id` 保持源物理 ID，业务身份进 `business_point_id`/`unit`。
2. **重复处理按设计一分为三**（`test_wide_ingestion.py`）：
   - `test_identical_duplicate_record_replays_idempotently` —— 相同内容幂等重放；
   - `test_conflicting_duplicate_record_id_blocks_without_commit` —— **同 record_id 异内容 → 阻断 Partition，不提交 offset**；
   - `test_different_record_id_same_row_key_last_kafka_offset_wins` —— **不同 record_id 同物理键 → 后 Offset 覆盖**（设计允许，未被改成拒绝）。
   真实 TDengine 侧 `test_same_device_timestamp_last_kafka_offset_overwrites_complete_row` 保留覆盖语义（distinct `batch_id` → distinct `record_id`）。

**迁移后剩余失败：0。未发现生产缺口。**

### 9.3 NOT_RUN（不冒充 PASS）

- SampleBatch→JetStream→Sink→Kafka→Storage→TDengine→独立读回 **完整端到端**（Kafka→TDengine 读回为代码可追踪，无新 v3 形状的真实读回+身份核对）
- 真实 JetStream/Kafka 故障注入（DLQ 顺序、Kafka UNKNOWN）为代码追踪证据
- 30 台 × 500 点 × 10 Hz 目标工况（F-1b-2 的 fsync 阻塞风险需实测）
- 跨进程旧 I/O 隔离、崩溃中途写竞争（F-1b-3）

---

## 10. 六视图设计符合性

| 视图 | 结论 |
|---|---|
| 功能（UR/UC/SC/异常/追溯） | **FAIL** —— F-1c-1 类型标签、F-1c-2 DLQ 终局路径缺失 |
| 模块（分层/Port-Adapter/职责） | **PASS** |
| 运行（三进程/并发/Reload/恢复） | **FAIL** —— F-5-3 隔离无解除、F-5-4 干净退出、动态收缩 wrongful-restart |
| 数据（完整行/历史身份/幂等/Offset） | **PARTIAL** —— 九场景 PASS，但 F-1b-1 围栏无界增长 |
| 接口（Common/Sink RPC/Configuration/Storage） | **PASS** |
| 物理（进程/连接/资源所有权/部署） | **FAIL** —— F-5-1/2/4 未结算 I/O 上报为收敛 |

---

## 11. 最终裁决

```ini
SINK_F1_KAFKA_STORAGE_CONTRACT = FAIL
SINK_F2_PERMANENT_DLQ = PASS
SINK_F3_IDEMPOTENCE = PASS
SINK_F4_REDIS_DB = PASS
SINK_F5_PHYSICAL_QUOTA = FAIL

SINK_THREE_PROCESS = PASS
SINK_IPC_SAFETY = PASS
SINK_RELOAD_ATOMICITY = PASS
SINK_RESOURCE_OWNERSHIP = FAIL
SINK_COMMON_RPC = PASS

SINK_DESIGN_COMPLIANCE = FAIL
STATIC_CHECK = PASS
MODULE_TEST = PASS
REAL_INTEGRATION = PASS

FROZEN_DESIGN_UNCHANGED = YES

SINK_ACCEPTANCE = NO
READY_FOR_COMMANDER_IMPLEMENTATION = NO
READY_FOR_PRODUCTION_DEPLOYMENT = NO
```

### 阻断原因（P0=0，P1=6）

1. **F-1c-1（数据身份）**：PROTOCOL 级 `value_type` 引用业务 dtype 而非协议列声明 `raw_dtype` → 合法协议数据被 Partition 永久阻断或误拒进 DLQ。违反 §8.10.1.6「类型须与历史列匹配」。
2. **F-1c-2（数据身份/可用性）**：历史闭包缺失/损坏抛非 `ValueError` → 绕过永久 DLQ 终局路径 → 无限 NAK **楔死整个 Durable**。
3. **F-1b-1（数据身份/容量）**：`kafka_record_identities` 无界增长无保留策略，15–27 GB/日、16–30 TB/年，超过 TDengine 本体（R11 磁盘耗尽事故同类）。
4. **F-5-1 / F-5-2（物理所有权）**：未结算 I/O 被上报为 STOPPED（worker 级与 Delivery 级），违反 UR-03 R03-01。
5. **F-5-3（物理所有权）**：隔离永无受信解除路径，且进程重启静默丢弃隔离 + 死子进程绕过 fencing 的 wrongful-restart 窗口。
6. **F-5-4（物理所有权）**：SHUTDOWN 失败后 Worker 以退出码 0「干净」退出，未结算 I/O 呈现为安全收敛。

**动态收缩裁定：FAIL** —— 但**不是**因为「未就地收缩」（代际切换语义等价且无双重所有权/超额窗口），而是因为 `_drain_role_set` 对死子进程跳过 SHUTDOWN 确认，fencing 可被杀死子进程绕过（行 561 明令禁止）。

**达标面**（可作为复测基线）：F-1a Kafka v3 主形状、**F-1b 九场景**（含「不同 record_id 后 Offset 覆盖」正确保留）、F-2 DLQ 五项、F-3 幂等矩阵、F-4 Redis 逻辑库隔离、三进程/IPC/Reload 原子性/Common RPC。

**Claude 的 PASS 是独立验收建议，最终放行由 ChatGPT 审核裁决。**

### 移交 ChatGPT（按优先级）

1. **F-1c-1**：PROTOCOL 级 `point_types` 改用 `normalize_protocol_scalar_type(protocol, point.raw_dtype)`；BUSINESS 保留 `point.dtype`。
2. **F-5-3**：为 `quarantined_endpoints` 建立受信解除路径（迟到 broker 确认接入 + 外部 fencing），并持久化隔离状态跨重启；`_drain_role_set` 对死子进程须走显式 UNKNOWN 记账而非跳过。
3. **F-5-1 / F-5-2 / F-5-4**：`state()` 在未结算时不得报 STOPPED；SHUTDOWN 失败不得干净退出（须发 FAILED 帧并以非零码退出）。
4. **F-1c-2**：`FileNotFoundError`/`DecodeError` 归入永久不可解释身份 → DLQ 终局或显式 blocked 状态，消除无限 NAK。
5. **F-1b-1**：为 `kafka_record_identities` 制定保留期/清理/归档方案（≥ Kafka retention + 最大重放窗口）。
6. **F-1b-2**：围栏事务合并/移出事件循环（否则 30×500×10 Hz 工况有冻结风险）。
7. **测试迁移**（137 项）完成后复测；补 `OutputQuota`/隔离/屏障的契约测试（F-5-7）。

**未修改冻结设计、Proto、Schema 或 Seed；未恢复旧 Wire 格式；未创建 PR；未合并 main；未启动 Commander。**
