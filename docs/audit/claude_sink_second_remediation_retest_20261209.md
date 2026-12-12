# wind-hub Sink/Storage 第二轮生产整改独立复测与验收报告

- 报告文件：`docs/audit/claude_sink_second_remediation_retest_20261209.md`
- 执行方：Claude Code（独立审查 / 静态校验 / 测试 / 故障注入 / 测试迁移 / 小范围修复）
- 生产整改方：ChatGPT（18 个提交）
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-09

---

## 1. Git 基线与提交

| 项 | 值 |
|---|---|
| 上一轮验收 HEAD | `6e4434b224087b37d5a83381eaa023feceb52884` |
| 本轮整改 HEAD | `8d6fb82f48bf4aa286b47be15a4fec6290d89dbe` |
| `git fetch origin` 核对 | 本地与远端一致，工作区 clean |
| 最终 HEAD | `7674ce255` |

**ChatGPT 18 提交（7 生产文件，+237/−96）**：

| 范围 | SHA |
|---|---|
| F-1c-1 历史类型 | `841d1fab9` `da9b315c3` |
| F-1c-2 历史闭包永久错误 | `06818a9ac` |
| F-5-1/2/4 状态真实性 | `06013226f` `e9701358f` |
| **F-5-3 持久 fencing** | `ac65c80a0` `139cd4125` `aa2454eea` `c07b47f21` `cd82e13a2` `dca7b0b07` |
| F-1b 批事务 + 精确冲突 offset | `89b7d2052` `facf3458c` `d260b28a2` `9647c4303` |
| 其余 | `9013c9e75` `471f538e4` `8d6fb82f4` |

**Claude 本轮新增（均已 push）**：

| SHA | 摘要 |
|---|---|
| `5945387ea` | 清类型漂移（`state()` 变量遮蔽）；**测试迁移到批量 fence API**（36 红→0） |
| `7674ce255` | 永久归档态进 DLQ 终局、瞬时 I/O 不误判（B-1）+ 10 例回归 |

### 冻结设计 Blob SHA（前后一致，**未修改**）

`29663d0516b5` / `eb9e1d208275` / `bfd3190eaf87` / `e4337fb0ca30` / `d50b02276803` / `c8c554e4affc` / `58e0934fcf45` / `9a8ce8de641a` —— 八份全部不变。Proto / Schema / Seed 零改动。**未恢复旧 Kafka Wire。**

---

## 2. 上轮六项 P1 逐项关闭证据

| P1 | 结论 | 证据 |
|---|---|---|
| **F-1c-1** PROTOCOL/BUSINESS 历史类型 | **关闭** | `reliable_runtime.py:363-372`：BUSINESS→`point.dtype`；PROTOCOL/RAW→`normalize_protocol_scalar_type(protocol, point.raw_dtype).value`；类型向量仅取自 `binding.point_table`（不可变历史闭包）。**九场景全 PASS**：ADS 归一表、Modbus/IEC104 归一、int64/u64 边界无损、float32 溢出写前拒（`struct.pack` OverflowError→ValueError→DLQ）、历史闭包匹配、当前配置不得替换历史类型。物理列绑定链完整（TypeMapping 扩宽→WideSchema→`bind_wide_row` 严格值-列→STMT2→读回按 `sql_type` 分派） |
| **F-1c-2** 历史闭包永久错误 | **部分关闭** | `06818a9ac` 把 `FileNotFoundError`/`DecodeError`/`ValueError` 归入 ValueError→持久 DLQ。**十场景 8 项 PASS**。剩余 **B-1 已由 Claude 修复**（`IsADirectoryError`/`NotADirectoryError`/`PermissionError` 三个永久 OSError 子类补入捕获面，瞬时 I/O 故障仍留 NAK 路径）；**B-2 未关**（见下） |
| **F-5-1/2/4** 状态真实性 | **关闭** | 三处均实证：`self._started=False` 移到 `require_safe_shutdown` 成功之后；`state()` 新序 `_shutdown_failed→FAILED` / 未起停+`unsettled_for_sink`→`STOPPING` / 才 `STOPPED`；`unsettled_for_sink` 按**物理端点**判定，覆盖同端点其他 Sink ID；SHUTDOWN 失败发 FAILED 帧 + 非零退出。**矩阵 8/8 主路径 PASS** |
| **F-5-3** 持久物理所有权 fencing | **未关闭（P0）** | 见 §3 |
| **F-1b-1** 围栏无界增长 | **未关闭（P1）** | 见 §5 |
| **F-5 动态缩容** | **语义等价成立** | 代际切换满足五项：在途 I/O 不被取消（shield 等待）、新代在旧代安全收敛前零写入、不超新限额、失败保留旧 Hash、无双重写所有者。实现比行 1833 更强（全量排空） |

---

## 3. F-5.3 持久 fencing —— **FAIL（含 1 项 P0）**

**纪律重申**：任务明令「不能因为存在 `.owner` 文件就直接判定物理 fencing PASS」「不允许以本地文件存在替代可信物理 fencing」。本轮严格遵守。

### 3.1 测试矩阵（13 行）

| 场景 | 结论 |
|---|---|
| 正常启动：先取得可信所有权再创建原生写入者 | **PASS**（`runtime.py:190-191` claim 先于 `process.start()`） |
| 正常停止：安全收敛后才释放 | **PASS**（SHUTDOWN ack → `join(5)` → `exitcode==0` 才 `_release_fence`） |
| Worker SIGKILL：保留 UNKNOWN 所有权 | **PASS**（`_mark_unsafe` + 禁止 relaunch） |
| Main SIGKILL：新 Main 不得冒险接管 | **PASS（否定向）/ 系统级 FAIL**（残留 fence 永久阻断，见 F-2） |
| Main 正常重启：不得绕过历史未决 I/O | **PASS** |
| Reload 期间旧 Worker 死亡 | **PASS**（`_mark_unsafe` + `RestartRequiredError` 中止） |
| 启动握手失败 | **PASS**（fence 保留） |
| fencing 文件损坏 | **PASS**（仅判 `exists()`，损坏即阻断，fail-closed） |
| fencing 目录权限异常 | **PASS（安全）/ 缺口（可用性）** |
| fencing 文件删除失败 | **PASS**（`unlink` 失败 → `_mark_unsafe`） |
| 同端点多 Sink ID 不得双写所有者 | **PASS（进程内）/ FAIL（跨实例）** |
| 两个 Main 同时启动 | **PASS（同文件系统）/ FAIL（跨容器）** |
| Worker 退出码 0 不得证明远端 I/O 已结算 | **PASS**（ack + exitcode 双门；但 ack 为进程内自报） |

### 3.2 八个设计缺口问题 —— 逐条回答

| # | 问题 | 回答 |
|---|---|---|
| 1 | `service_id + role` 键能否覆盖共享同一物理端点的多 Service 实例？ | **不能。** 键为 `sha256(service_id:role)`，每容器独立卷 → 两实例两把互不相认的锁 → **同端点双写**。Configuration/CLI 无端点冲突校验 |
| 2 | 单独本地文件是否足以作为进程外可信 fencing？ | **不足。** 文件与 writer 同主机同信任域，同权限进程可 `rm`；worker 写入路径**从不读取**该文件 |
| 3 | `O_EXCL` + fsync 异常重启是否安全？ | 对单实例同卷互斥够用；对所有权证明不够（对另一实例/容器零约束，文件内容从不回读校验） |
| 4 | 能否被删文件、改工作目录、卷丢失绕过？ | **能，且是完全绕过。** `rm` / `volume rm` / 恢复旧快照卷 / 把 `WIND_HUB_SINK_FENCE_DIR` 指向空目录均绕过。无防篡改 |
| 5 | 新增本地持久状态是否符合总体部署设计？ | 位置合规（`sink-data` 持久卷），但**无任何冻结设计文档授权 `.owner` fence 机制本身**；设计只说「外部 fencing」可作解除依据 |
| 6 | 正常重启是否可能被残留 fence 永久阻断？ | **能，已确认，且是 crash-loop。** `_release_fence` 只能由本进程 claim 后调用 → 新 Main 永远无法清除残留文件；`RestartRequiredError` 不在 `start()`/`main()` 捕获元组 → 整个服务崩溃 → `restart: unless-stopped` → **无限 crash-loop**。唯一逃生 = 人工删文件 = 设计明令禁止的冒险接管 |
| 7 | 是否存在经验证的可信解除机制？ | **不存在。** 两处释放点均依赖 worker **自报** SHUTDOWN ack（进程内记账）；`_quarantined_endpoints` 至今**只增不减**，迟到 broker 确认未接入；无运维释放命令、无 runbook |
| 8 | 是否过度设计？有无更简单实现？ | 文件解决了一个真问题（`daemon=False` worker 可活过 Main），但 O_EXCL+fsync+权限堆的是**本地防篡改**，威胁模型毫发无损；设计真正要求的协议侧写入点 fencing（Kafka `transactional_id`/epoch）与可信解除路径反而缺席 |

### 3.3 缺陷

| ID | 级别 | 摘要 |
|---|---|---|
| **F-1** | **P0** | **跨实例/跨进程物理所有权不可证。** fence 键含每实例 `service_id` + 每容器独立卷 → 两实例共享同一 Kafka/Redis/Modbus 端点时各自 claim、各自写。Kafka **无 `transactional_id`/epoch**（`realtime_adapters.py:342-348`），Redis/Modbus 无任何仲裁；仅 Gateway 目标有真实外部租约。违反行 563「只有可靠的 I/O 终止证据或外部 fencing 可以解除隔离」与行 566 单一活动写所有者 |
| **F-2** | **P1** | **残留 fence = 永久 crash-loop + 冒险逃生。** 无解除机制；唯一出路是任务禁止的「删文件冒险接管」。幻影所有者变体：claim 与 spawn 之间崩溃留下零 I/O 标记，同样永锁 |
| **F-3** | **P1** | **fence 是 spawn 期建议，不是写入点强制**（worker 从不读取）；`unlink()` 无 `missing_ok`，外部删除**存活** fence 会让后续干净停机也永久中毒 |
| F-4 | P2 | 「可信解除」实为自报（进程内 permit 记账）；异常结算的 native task 释放额度且不隔离 |
| F-5 | P2 | 单角色残留 fence 击落整个服务（含健康角色与 gRPC 控制面），违背自身隔离意图 |
| F-6 | P2 | `_drain_role_set` 的 SHUTDOWN 超时不记 `_mark_unsafe`，记账不一致 |
| F-7 | P3 | 目录 fsync 耐久性依赖 Docker 存储驱动（SUSPECTED） |
| F-8 | P3 | fence 文件内容（`config_hash`）从不回读校验，撕裂写不可识别 |

**六个 fencing 提交零测试**（全仓 grep `_claim_fence|_release_fence|_mark_unsafe` 仅命中 `runtime.py` 自身）—— 矩阵 13 行当前只能代码追迹。

---

## 4. F-5 状态真实性与 OutputQuota

**上轮 3 项 P1 全部实证关闭**（见 §2）。矩阵 8/8 主路径 PASS。

**OutputQuota 十项**：全局/每 Sink/共享端点额度、UNKNOWN 保留额度、多 Sink ID 隔离传播、取消回调竞态、结算屏障、隔离唤醒、**原生 I/O 前即时复核隔离**（`guarded_operation` 检查与调用同步无让出）、STOP/Reload/SHUTDOWN 不丢所有权 —— 全部成立。**但直接契约测试仍为零**（全仓无任何文件导入 `OutputQuota`/`require_safe_shutdown`/`unsettled_for_sink`）。

**动态缩容裁定**：**语义等价成立**。代际切换满足五项安全性质，且「全量排空→再启用新代」是行 1833「新操作等到在途 < 新限额」的更强形式。**不因「未就地收缩」判 FAIL。**

新发现：

| ID | 级别 | 摘要 |
|---|---|---|
| D-1 | P2 | 失败 STOP 的半停止态报 `DEGRADED`，应报 `STOPPING/FAILED`（`realtime_runtime.py:466-478` 先于 `_active_deliveries` 检查返回） |
| D-2 | P2 | 崩溃后永久 fence 楔死数据面，与行 2201「确认旧 PID 终止后按期望状态恢复」及 SINK-SC-009 冲突，且无配套 fencing 工具 |
| D-3/D-4/D-5/D-6 | P3 | 一角色不安全冻结全部命令；`actual_state` 用六态外的 `UNKNOWN`；SHUTDOWN 双帧毒化 IPC 关联；fence 路径以可变 `service_id` 为键 |

---

## 5. F-1b Storage 身份围栏与批量事务

**九场景 / 十四场景均 PASS**（本轮 Claude 补 10 例真实 SQLite WAL+FULL 围栏证据）。批量事务**整批原子**：任一冲突/异常 ROLLBACK，不做部分预留；`d260b28a2` 修复了重复 ID 会指认首条的缺陷，现返回精确冲突下标。

**`asyncio.to_thread()` 取消语义专项**（任务点名）：线程跑完完整事务，五个风险点**全部安全** —— 写所有权不提前释放（预约层不持有 TDengine/Kafka 租约）、事务结果可由重放恢复、与下次 Flush 竞态安全（同一 RLock 串行）、与关库竞态安全（close 持同一锁）、Kafka Offset 不会越过未完成写（全组持久化后才 confirm）。

### F-1b-1 容量分析（**P1，未关闭**）

**本轮实测**（20 000 行，WAL+FULL）：

| 指标 | 实测 |
|---|---|
| 单行空间（含主键索引） | **250.5 B** |
| 批量事务吞吐 | **508 752 行/s**（20 000 行 39.3 ms）—— F-1b-2 性能问题已由批量解决 |

| 速率 | 日增长 | 30 日 | 1 年 | 3 年 |
|---|---|---|---|---|
| 300 行/s（单等级） | 6.5 GB/日 | 195 GB | 2.4 TB | **7.1 TB** |
| 900 行/s（三等级） | **19.5 GB/日** | 584 GB | 7.1 TB | **21.3 TB** |

`kafka_record_identities` 全库**无 DELETE/保留期/归档**。3 年 7–21 TB 将超过压缩后 TDengine 本体（历史事故 R11 即磁盘耗尽）。

**推荐整改方案（须 ChatGPT 实施，本轮未擅自加 DELETE）**：
1. **保留期护栏**：仅当记录早于 `Kafka retention + 最大重放窗口` 才可清理，且清理须可验证（滚动哈希链或归档计数）；
2. **紧凑化**：`first_topic/partition/offset` 仅为诊断用途，可拆出或压缩；`record_id` 为定长 64 hex，可改 BLOB 存 32 字节（省约 35%）；
3. **分区化**：按 `record_id` 前缀哈希分表，使清理为整表 DROP；
4. **可验证归档**：清理时写入删除证明（范围 + 累计哈希），审计可复算；
5. **损坏恢复**：`kafka_record_identities` 无校验和，损坏不可检测 —— 应加页校验或备份清单纳入（**F-1b-4**：BACKUP 清单至今不含该表）。

**F-1b 其余未关**：C-1（`sqlite3.Error` 族无有界退避直达进程退出）、C-2（瞬时/UNKNOWN TDengine 写失败被升级为永久 Partition 阻断）、B-2（`replay_starvation_alarm_seconds` 死配置，Durable 饿死无告警）。

---

## 6. 集中静态检查

| 命令 | 退出码 | 结果 |
|---|---|---|
| `ruff check src/sink_service src/storage_service` | **0** | All checks passed |
| `ruff format --check` 同范围 | **0** | 97 files already formatted |
| `mypy src/sink_service src/storage_service` | **0** | Success: 71 files |
| `lint-imports` | 0 | 22 kept, 0 broken |
| `compileall` / `generate_rpc --check` | 0 | clean |
| `ruff check/format tests` | 0 | clean |

本轮引入的 2 mypy（`state()` 变量遮蔽）+ 1 ruff + 4 format **已全部清零**，未用 `noqa`/`type: ignore` 掩盖。

---

## 7. 测试计数

| 套件 | passed | failed | skipped | xfail |
|---|---|---|---|---|
| `tests/core` | **506** | 0 | 0 | 0 |
| `tests/configuration_service` | **54** | 0 | 0 | 1 |
| `tests/contracts` | 213 | **1** | 0 | 0 |
| `tests/cross_module` | **87** | 0 | 0 | 1 |
| `tests/storage_service` + `tests/sink_service/kafka` | **400** | 0 | 80 | 0 |
| **本轮新增** | **20** | 0 | 0 | 0 |

**上轮 400-pass 基线已核对并保持**（迁移后基线被本轮生产改动打破 36 例，Claude 已迁移到批量 fence API 恢复）。新增 20 例 = 围栏九场景 10 + 异常分类 10。

唯一失败 `test_dcems_vendor_contract.py` 为 `origin/main` 同态第三方 OEM，**UNRELATED**。一处 `test_missing_wide_table_real` 在并发负载下偶发，单独跑 14 全绿 —— flaky 非回归。**未新增任何 skip/xfail。**

---

## 8. 真实服务与 NOT_RUN

**本轮实际执行**：真实 SQLite（WAL+FULL）围栏九场景、真实批量事务吞吐实测、真实 NATS→Redis 链路、真实 Redis `db_index` 隔离、幂等矩阵。

**NOT_RUN（不冒充 PASS）**：
- **Kafka→TDengine 真实读回**（上次遗留项，本轮仍未补齐）
- SampleBatch→JetStream→Sink→Kafka→Storage→TDengine→独立读回 **完整端到端**
- 30 台 × 500 点 × 10 Hz 目标工况（批量事务吞吐 50 万行/s 远超需求，但端到端未实测）
- 跨实例双 Main、fencing 断电/卷丢失、崩溃中途写竞争

---

## 9. 六视图设计符合性

| 视图 | 结论 |
|---|---|
| 功能 | **PASS**（F-1c-1/2 修复，九/十场景实证） |
| 模块 | **PASS** |
| 运行 | **FAIL**（F-1 P0 跨实例双写、F-2 crash-loop） |
| 数据 | **PARTIAL**（身份/类型/Offset 全 PASS；容量 F-1b-1 P1） |
| 接口 | **PASS** |
| 物理 | **FAIL**（物理所有权不可证 —— 本地文件 ≠ 外部 fencing） |

---

## 10. 最终裁决

```ini
SINK_F1_KAFKA_STORAGE_CONTRACT = PASS
SINK_F2_PERMANENT_DLQ = PASS
SINK_F3_IDEMPOTENCE = PASS
SINK_F4_REDIS_DB = PASS
SINK_F5_PHYSICAL_QUOTA = FAIL

SINK_THREE_PROCESS = PASS
SINK_IPC_SAFETY = PASS
SINK_RELOAD_ATOMICITY = PASS
SINK_RESOURCE_OWNERSHIP = FAIL
SINK_COMMON_RPC = PASS

STORAGE_RECORD_IDENTITY = PASS
STORAGE_IDENTITY_CAPACITY = FAIL
STORAGE_BATCH_TRANSACTION = PASS

SINK_DESIGN_COMPLIANCE = FAIL

STATIC_CHECK = PASS
MODULE_TEST = PASS
REAL_INTEGRATION = PASS

P0_OPEN = 1
P1_OPEN = 2
P2_OPEN = 8

FROZEN_DESIGN_UNCHANGED = YES

SINK_ACCEPTANCE = NO
READY_FOR_COMMANDER_IMPLEMENTATION = NO
READY_FOR_PRODUCTION_DEPLOYMENT = NO
```

### 阻断原因

**P0 = 1**：**F-1 跨实例/跨进程物理所有权不可证** —— `.owner` 文件键含每实例 `service_id` + 每容器独立卷，两个 Service 实例共享同一物理端点时各自 claim、各自写；Kafka 无 `transactional_id`/epoch，Redis/Modbus 无仲裁。任务纪律明令「不允许以本地文件存在替代可信物理 fencing」「若无法证明跨实例/跨进程外部所有权安全，必须判 FAIL」。

**P1 = 2**：
- **F-2** 残留 fence 永久 crash-loop，唯一逃生是设计禁止的删文件冒险接管；
- **F-3** fence 是 spawn 期建议而非写入点强制，`unlink()` 缺 `missing_ok` 使外部删除存活 fence 后连干净停机都永久中毒。

**P1 = 1（数据容量）**：**F-1b-1** `kafka_record_identities` 无界增长，实测 250.5 B/行、900 行/s → 3 年 **21.3 TB**，超 TDengine 本体。已给出整改方案但**未擅自加未经证明安全的 DELETE**。

**P2 = 8**：B-2 饥饿告警死配置、C-1 `sqlite3.Error` 无退避、C-2 瞬时写失败升级为永久阻断、D-1 失败 STOP 报 DEGRADED、D-2 崩溃后永久 fence 楔死（与行 2201 冲突）、F-4 自报式解除、F-5 单角色击落全服务、F-6 SHUTDOWN 超时丢记账。

### 达标面（可作复测基线）

F-1a Kafka v3 主形状、**F-1c-1 历史类型九场景**、F-1c-2 主体（含 B-1 已修）、**F-1b 身份围栏九/十四场景**、批量事务 `to_thread` 取消安全、F-2 DLQ 五项、F-3 幂等矩阵、F-4 Redis 隔离、**F-5 状态真实性矩阵 8/8**、**动态缩容语义等价**、三进程/IPC/Reload 原子性。

### 移交 ChatGPT（按优先级）

1. **F-1（P0）**：`.owner` 文件不得作为物理 fencing 验收依据。需部署侧机械强制（Configuration/CLI 拒绝跨实例同物理端点）或协议侧写入点 fencing（Kafka `transactional_id`/epoch；Redis/Modbus 显式声明「仅静态归属」并纳入部署门禁）。
2. **F-2 / F-3（P1）**：建立可信解除路径（迟到 broker 确认接入 + 外部 fencing + 显式运维释放命令记录证据）；`unlink()` 补 `missing_ok`；`RestartRequiredError` 纳入 `start()`/`main()` 分级处理。
3. **F-1b-1（P1）**：按 §5 推荐方案制定保留期/紧凑化/分区化/可验证归档，并把 `kafka_record_identities` 纳入 BACKUP 清单。
4. **B-2 / C-1 / C-2 / D-1 / D-2**：接通 `replay_starvation_alarm_seconds` 告警；`sqlite3.Error` 族有界退避；瞬时 TDengine 写失败不得升级为永久阻断；失败 STOP 报 STOPPING；崩溃后按行 2201 恢复或补齐 fencing 工具链。
5. **补 fencing 与 OutputQuota 契约测试**（两组核心组件目前零直接覆盖）。

**未修改冻结设计、Proto、Schema 或 Seed；未恢复旧 Wire；未擅自添加未经证明安全的 DELETE；未创建 PR；未合并 main；未启动 Commander。**

**Claude 的 PASS 是独立验收建议，最终放行与是否进入 Commander 由 ChatGPT 审核裁决。**
