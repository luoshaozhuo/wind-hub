# wind-hub 阶段 B 剩余生产整改集中独立复测报告

- 任务：独立审查 Storage 备份与容量整改（P1-A/P1-B）、补齐 SINK-TC-04、复核模块验收剩余缺口并裁决能否正式进入 B8。
- 执行者：Claude（独立复测视角）。
- 报告日期：2026-12-09。

---

## 1. Git HEAD 与提交差异

```ini
START_HEAD  = c041d383cbeee067da4042af99bc1c5105ee5f8c   # 起点
DELIVERY_HEAD = d95e096206609ee9a619e1663af9a47b0233109a  # ChatGPT 交付（= 远端）
FINAL_HEAD  = 3702271cd   # 本报告入库提交（docs(audit)）为其直接后继；推送后以 origin tip 为准
```

交付差异（6 提交 / 2 文件 +200/−0）：

| 提交 | 内容 |
|---|---|
| `9df9b8db5` | feat(storage): 受限实例级恢复账本工件（新增 instance_ledger_backup.py） |
| `db31afd6c` | feat(storage): 离线账本备份与校验 CLI |
| `e2cf6cd5b` | fix(storage): 身份预约前施加 SQLite 页硬预算 |
| `79635bf17` | fix(storage): 重开数据库时重新施加硬预算 |
| `b0585be66` | fix(storage): 显式关闭离线快照与校验句柄 |
| `d95e09620` | style(storage): 布局归一 |

Claude 本轮提交：

| 提交 | 内容 |
|---|---|
| `ef6d15d54` | fix(storage): 工件自包含化+校验幂等（新缺陷 N-5，见 §7） |
| `dfd43b3d6` | test(storage): 真实备份/恢复闭包与硬上限证据（16 例） |
| `3702271cd` | test(sink,storage): SINK-TC-04 Watch 流测试+台账对账+S-9 修复 |

## 2. 冻结设计 Blob 校验

`git diff c041d383c..HEAD -- docs/design` 为空；**冻结设计零修改**。审查基准：软件设计模板 §2.8、总体逻辑架构、Common v1_8（Watch/Gap）、Configuration §15 DDL、Sink v2_29、Storage v2_18、跨模块测试设计、Python 代码规范。

## 3. 逐生产文件审查结论

### 3.1 `instance_ledger_backup.py`（新增 182 行）—— 实现质量高，发现 1 处闭包级缺陷（已修）

| 任务 §3 验证点 | 裁决 | 证据 |
|---|---|---|
| 1. 活动时独占锁冲突失败 | PASS | 锁约定与 MetadataStore 一致（`<db>.lock`+flock EX\|NB）；`test_backup_refuses_while_store_holds_the_exclusive_lock` |
| 2. 停止后 WAL 提交帧一致性纳入 | PASS（修复后） | `test_backup_includes_committed_wal_frames_after_unclean_stop`（真实 os._exit 残留 WAL）；见 N-5 |
| 3. kafka_record_identities 完整保留 | PASS | 真实恢复回路（§6） |
| 4. blocked_partitions 及原始证据完整 | PASS | 恢复后 `get_blocked_partition` 返回 (offset, reason)，payload BLOB 原样保留 |
| 5. 历史 Schema/语义绑定/任务状态保留 | PASS | 七表行数进 manifest+校验；恢复后 `_counts` 逐表相等 |
| 6. 单 Farm taosdump 不暴露全实例账本 | PASS | tdengine_backup 无 instance_ledger/metadata_ledger 引用（回归守卫 `test_farm_scoped_backup_never_carries_the_instance_ledger`） |
| 7. 独立工件严格 instance scope | PASS | manifest `scope:"instance"`、独立受限根强制、无 Farm 字段 |
| 8. 非法权限/符号链接/损坏/Hash/Schema 拒绝 | PASS | 5 参数化篡改用例 + 目的地存在/符号链接拒绝 |
| 9. 失败不留可误认成功的工件 | PASS | 注入 `_check_schema` 失败 → 整目录回收 |
| 10. 仅有 SQLite 备份≠完整恢复成功 | 部分 | 模块 docstring 明确禁止独立恢复；**但无联合恢复编排**（§7 裁决） |

**N-5（本轮新发现，P1，已修复 `ef6d15d54`）**：收尾校验以普通 `mode=ro` 打开 WAL 模式副本会产生 `-wal/-shm` 侧文件——二次校验必失败（不可幂等）；且若源 WAL 未被检查点进副本，sha256 将不覆盖全部已提交行（恢复数据缺失风险）。修复：副本转出 WAL（帧收编入基文件）后哈希；校验用 `immutable=1` 只读。修复后 `verify` 两次幂等、工件目录恒为 2 文件（roundtrip 用例内钉死）。

### 3.2 `metadata_store.py` 硬预算（+18 行）—— 实现正确

- 首次 reserve（`_mutex` 内、BEGIN IMMEDIATE 前）施加 `PRAGMA max_page_count = max(current, (容量/5)/page_size)` 并验证生效；失败抛 `IdentityCapacityUnavailableError`（fail-closed）。
- close 复位标志 → 重开重新施加（79635bf17）✓ 任务 §4.8。
- 注释明确"紧急准入天花板，不是清除重放/UNKNOWN 证据的许可" ✓ 与禁止项一致。

## 4. 静态检查原始结果

| 命令 | 退出码 | 结果 | 分类 |
|---|---:|---|---|
| `ruff check src/sink_service src/storage_service tests` | 0 | All checks passed | 本轮范围全绿 |
| `ruff format --check src/sink_service src/storage_service tests` | 0 | 441 files formatted | 全绿 |
| `mypy src/sink_service src/storage_service` | 0 | Success（72 文件） | 全绿 |
| `ruff check .`（全局） | 1 | 77 errors | **基线 UNRELATED**：energy_manager/deploy（P2 轮登记） |
| `ruff format --check .`（全局） | 1 | 46 files | 基线 UNRELATED |
| `mypy src`（全局） | 1 | 58 errors/11 文件 | 基线 UNRELATED（energy_manager 44、windhub_entrypoint 6、configuration_service 6） |
| `lint-imports` | 0 | 22 kept, 0 broken | PASS |
| `compileall src tests` | 0 | — | PASS |
| `generate_rpc.py --check` | 0 | — | PASS |
| `check_test_structure.py` | 0 | 263 测试文件 | PASS |
| `pytest --collect-only -q` | 0 | 2615 collected | PASS |

本轮新增静态问题已全部清零；既有全仓债务独立分类、未混淆。

## 5. Sink/Storage 模块测试（`pytest tests/<m> -m "not hardware"`）

| 套件 | passed | failed | skipped | 说明 |
|---|---:|---:|---:|---|
| tests/sink_service | **275** | 0 | 0 | +8 Watch 流；`.owner` 17 例/OutputQuota 12 例/状态诊断 6 例零回归 |
| tests/storage_service | **305** | 0 | 80 | +12 备份闭包 +4 硬容量 +1 SQLITE_FULL 变体；80 skip=显式环境开关（NOT_RUN 不计 PASS） |
| tests/scripts/ci（双台账） | 180 | 0 | 0 | 含 S-9 修复与 SINK-TC-04 入账 |

## 6. 真实 Adapter 与故障注入证据

| 项 | 结果 | 证据 |
|---|---|---|
| 真实 TDengine 3.3.6.13 | **PASS**（28 实测 / 52 开关 NOT_RUN） | probe 全量（WAL/STMT2/NULL 覆盖） |
| 真实 Kafka（消费/提交/重平衡/重放/隔离） | PASS | storage 305 含 docker 真实组 |
| 真实 NATS→Redis / JetStream→Kafka | PASS | sink 275 含 real-link 组 |
| 真实 SQLite 备份/恢复故障注入 | PASS | os._exit WAL 残留、锁冲突、篡改五态、失败回收、真实恢复回路 |
| 真实 SQLite 页上限故障注入 | PASS | 等效可靠注入（真实 max_page_count+真实 SQLITE_FULL）：硬拒绝、守恒回滚、重开重施、增长≤3797 页实测 |
| 双真实 Sink 实例竞争 | NOT_RUN | 需双实例部署环境 |

## 7. P1-A / P1-B 独立裁决

### 7.1 P1-A Storage 备份恢复闭包

| 子项 | 状态 |
|---|---|
| 实例级离线账本工件（备份/校验/防篡改/失败回收） | **关闭**（PASS，真实证据 §3.1/§6；N-5 修复后自包含+幂等） |
| 跨 Farm 隔离 | **关闭**（farm taosdump 无泄漏回归守卫；实例工件严格 instance scope、独立受限根） |
| 授权安全 | **关闭**（0600/独立根/仅操作员文件系统入口、无 gRPC 下载面） |
| **联合恢复编排**（TDengine dump + 账本 + Kafka Offset 一致性恢复流程） | **未关闭**：无编排实现、无联合恢复一致性证据；docstring"Never restore this ledger independently"仅为文字约束 |
| **真实联合恢复证据** | **NOT_RUN**（需要 TDengine+Kafka+账本三方同场恢复环境） |

**明确裁决（任务 §3 三问）**：
1. 现有离线账本工件**足够支持账本级**冻结要求（七表完整、围栏延续、防篡改），但**不足以构成完整恢复闭包**——账本工件自身即声明不得独立恢复。
2. **仍缺联合恢复编排与一致性证据**：taosdump、实例账本、Kafka 恢复位点三者的一致性编排（恢复次序、位点校验、失败原子性）不存在；按任务书"没有真实恢复证据，不得关闭 P1-A"，**P1-A 保持 OPEN**。
3. 跨 Farm 授权/范围问题**已消除**（回归守卫+scope 标记+路径约束）。

### 7.2 P1-B 身份容量有界性

严格区分三层：

| 层 | 裁决 | 证据 |
|---|---|---|
| 磁盘安全有界性 | **PASS** | `max_page_count` 硬预算真实生效（预算无法施加即 fail-closed）、SQLITE_FULL 达界拒绝、文件增长实测≤预算、失败批次整体回滚、既有身份/阻断零自动清除、重开重施 |
| 长期持续写入可用性 | **FAIL（缺长期回收机制）** | 硬预算只是安全背压：持续写入终将触顶，此后身份写入永久 SQLITE_FULL 直至人工介入；无基于"不可重放视界"的回收/归档机制 |
| 历史重放安全 | PASS（当前） | 身份记录不因容量被清除（禁 TTL 实证）；恢复后幂等围栏延续 |

按任务书"若硬限制只能保证安全背压，但缺少长期安全回收机制，应保留对应缺陷"：**P1-B 保持 OPEN**（回收机制整改建议沿阶段 B 预检 §7.2：清理唯一依据=可证明的不可重放视界，禁 TTL；事务化、与 reserve 互斥、不与在途重放竞态；并以增长/清理曲线实测证实）。

观察（P3）：硬预算在**首次 reserve** 时按当时卷容量钉死，文件系统扩容/缩容需重开数据库才重估（N-6）。

## 8. SINK-TC-04 覆盖完整性裁决

**SINK-TC-04 = PASS**（14 nodeid 入台账，判据逐项）：

| 判据 | 证据 |
|---|---|
| 无数据不造 0 / 无 P99 分母不报零 | `test_metrics_snapshot_omits_unknown_gauges_instead_of_zero` |
| 未就绪如实报 0 | `test_metrics_snapshot_before_first_capture_is_honestly_not_ready` |
| UNKNOWN backlog 不伪装为零、不误报饿死 | `test_unknown_backlog_never_triggers_starvation_alarm` |
| 饿死告警锁存/单次日志/恢复清除 | `test_replay_starvation_alarm_latches_once_and_clears_on_progress` |
| 状态面 DEGRADED 暴露 | `test_starvation_alarm_surfaces_as_degraded_in_status` |
| 诊断只读、Broker ACK≠目标最终消费 | `test_diagnose_is_read_only_and_labels_unproven_target_not_run` |
| Watch 首帧/状态变化 | `test_watch_first_frame_carries_current_status`、`test_state_change_emits_incremented_frame` |
| 非法 Topic/Filter/间隔 | `test_illegal_topic_or_filter_is_rejected`、`test_invalid_interval_is_rejected` |
| 慢消费与 Gap 语义一致性 | `test_slow_consumer_sees_contiguous_frames_without_false_gaps`——拉取式无队列模型：序号严格连续、`gap` 字段恒不置位、逐帧真值与状态变化一一对应；Gap 帧在本机制下不可构造（无丢帧面），机制说明入档，**不改冻结设计要求** |
| 权限撤销 | `test_permission_revocation_aborts_stream_on_next_frame`（真实拦截器每帧重检、撤销后下一帧 UNAUTHENTICATED） |
| 并发订阅额度 | `test_concurrent_subscription_quota_is_bounded`（8 额度、第 9 路 RESOURCE_EXHAUSTED） |
| 取消/退出资源释放 | `test_cancellation_releases_the_watch_slot`（额度归还、可重订阅） |

## 9. 全部剩余缺陷

| # | 缺陷 | 级别 | 状态 |
|---|---|---|---|
| P0 系统级分项（Configuration 静态归属 / CLI TOCTOU / 跨主机） | P0 | OPEN（系统级责任，维持原归属） |
| P1-A 联合恢复编排与真实联合恢复证据 | P1 | **OPEN**（账本工件子项已闭，见 §7.1） |
| P1-B 长期容量回收机制 | P1 | **OPEN**（磁盘安全子项已闭，见 §7.2） |
| N-5 工件自包含/校验幂等缺陷 | P1 | **关闭**（ef6d15d54 + 幂等断言） |
| P2 A-3 statvfs 估算 TOCTOU | P2 | OPEN（预留机制缺失） |
| P2 A-4 阈值零实证 | P2 | OPEN（512B/64MB/5%/20% 预算系数仍无生产依据；本轮实测仅证明机制生效） |
| P2 A-5 磁盘/WAL 量表与 runbook | P2 | 部分关闭（容量压力事件+饿死告警已观测） |
| N-6 硬预算不随卷容量变化重估 | P3 | 记录 |
| N-4（上轮）ValueError 预写保守围栏 | P3 | 记录 |
| 台账 S-9 词条漂移（上轮改名未同步） | — | **关闭**（3702271cd） |

P0_OPEN = 1｜P1_OPEN = 2｜P2_OPEN = 3

## 10. 是否具备正式进入 B8 的条件

```ini
FROZEN_DESIGN_UNCHANGED            = YES

STORAGE_INSTANCE_LEDGER_BACKUP     = PASS
STORAGE_BACKUP_RECOVERY_CLOSURE    = NOT_RUN   # 联合恢复编排与真实联合恢复证据缺失
STORAGE_IDENTITY_HARD_BOUND        = PASS
STORAGE_LONG_TERM_CAPACITY         = FAIL      # 缺长期安全回收机制（按任务书保留缺陷）

SINK_TC_04                         = PASS
SINK_MODULE_TEST                   = PASS   # 275/275
STORAGE_MODULE_TEST                = PASS   # 305 passed / 0 failed（80 开关项 NOT_RUN）
REAL_ADAPTER_TEST                  = PASS   # TDengine 28 实测 + Kafka/NATS/Redis 真实组

P0_OPEN = 1
P1_OPEN = 2
P2_OPEN = 3

SINK_ACCEPTANCE                    = YES
STORAGE_ACCEPTANCE                 = NO
READY_FOR_B8                       = NO
READY_FOR_PRODUCTION_DEPLOYMENT    = NO
```

**裁决说明**：
- **SINK_ACCEPTANCE = YES**：SINK-TC-04 全判据闭合（14 nodeid 入账、watch-stream 缺口收掉），四个正式 TC 均有真实证据；模块 275/275 全绿、真实 Adapter 齐。残余条件级登记项（RE-02 真实 G1 租约、真实 Durable 链等）按台账 GAPS 继续跟踪，不构成整 TC 缺口。
- **STORAGE_ACCEPTANCE = NO**：P1-A（联合恢复闭包）与 P1-B（长期容量回收）按任务书不可豁免。
- **READY_FOR_B8 = NO**：阻断项即上两条 P1；其整改输入已在 §7 给出（联合恢复编排边界：恢复次序 taosdump→账本→Kafka 位点校验、失败原子性、真实三方联合恢复演练；回收机制边界：不可重放视界、禁 TTL、事务互斥、增长/清理曲线实测）。两项关闭后可集中复检快速放行。
- 按任务书"只允许根据真实证据填写 PASS"：所有 PASS 均有 §5/§6 实测或 §3 逐点测试支撑；NOT_RUN/FAIL 如实标注，未以 SKIP 冒充。
