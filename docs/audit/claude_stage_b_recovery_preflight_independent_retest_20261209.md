# wind-hub 阶段 B 联合恢复预检与剩余 P1 独立复测

- 执行：Claude（独立复测方，静态审查/测试/真实 Adapter/故障注入/小范围修复）
- 日期：2026-12-09
- 分支：`feat/frozen-design-implementation-20261207`
- 起始 HEAD：`4ee6f704a4e1a8ce2ec9956294f35fa2441e6ca3`
- ChatGPT 交付 HEAD：`be58ccbbd05578ae61de91439638bdbb57e76e36`（六提交，单文件 `src/storage_service/infrastructure/instance_recovery_preflight.py`，360 行）
- 复测后工作树：含本轮三处生产小修复与三个新测试文件（见 §4/§5），随本报告一并提交

```ini
FROZEN_DESIGN_UNCHANGED = YES

RECOVERY_PREFLIGHT = PASS
KAFKA_CHECKPOINT_VALIDATION = PASS
FARM_ISOLATION = PASS

STORAGE_BACKUP_RECOVERY_CLOSURE = NOT_RUN
STORAGE_IDENTITY_HARD_BOUND = PASS
STORAGE_LONG_TERM_CAPACITY = FAIL

SINK_ACCEPTANCE = YES
STORAGE_ACCEPTANCE = NO

P0_OPEN = 1
P1_OPEN = 2
P2_OPEN = 5
P3_OPEN = 4

READY_FOR_B8 = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. 新增预检交付经独立测试实证后判定 **PASS**——但前提是本轮修复了 **两个 P0 功能性死路**（F-1 采集路径必崩、F-2 真实备份必崩）与 **一个 P1 闭包比对缺陷**（F-3 任何真实恢复集必被拒）。交付原状（`be58ccbbd`）的联合恢复证据链三个入口全部不可用，详见 §3/§4。
2. **P1-A 保持 OPEN**：预检通过≠恢复通过；六项强制证据中 TDengine 隔离恢复、恢复失败原子性、独立物理数据读回、恢复后受控激活四项在生产代码中缺失（§7）。
3. **P1-B 保持 OPEN**：在冻结 Kafka JSON v3 与现有身份账本契约下**不存在可证明安全的不可重放视界**，自动删除历史身份不安全（§8）。

---

## 1. 范围、环境与 Docker 协议记录

### 1.1 交付差异

`git diff 4ee6f704a..be58ccbbd`：仅新增
`src/storage_service/infrastructure/instance_recovery_preflight.py`（360 行），
无冻结设计、SQLite Schema、RPC/配置契约改动。六个提交：

| 提交 | 内容 |
|---|---|
| `d4e34cd88` | 实例账本/Farm 工件/Kafka 位点证据 fail-closed 校验 |
| `a1f812ac0` | Checkpoint 载荷形状与 End Offset 边界校验 |
| `ccdf9f9e6` | 只读稳定 Kafka 位点采集（不 commit） |
| `25fd88572` | 操作员 CLI（capture-kafka / preflight + 实时复核） |
| `0300235d1` | Checkpoint 必须匹配批准的 Consumer Group |
| `be58ccbbd` | 联合恢复证据交叉核对不可变语义 Pin |

### 1.2 Docker 前后清理（强制协议）

- 测试前容器清单：**空**（`docker ps -a` 0 条）；镜像 0 个；网络仅默认 bridge/host/none。
  环境无任何非 wind-hub 容器，判定为专用测试环境，可执行全局清理。
- 前置清理：`docker container prune`（0 回收）；容器清单复核为空；无残留网络；
  本轮持久化测试目录：`/home/luosh/wind-hub-testdata/stage_b_preflight_20261209/`。
- 测试期间容器生命周期全部归属 r5 独立 project（`wind-hub-r5-*`，测试自清理 `down -v`）
  与单个证据补证容器 `stage-b-redis-probe`（redis:7-alpine，Sink 回归用）。
- 测试后：先收集全部测试输出/证据，再删除全部容器（`stage-b-redis-probe` 已删，
  `container prune` 0 回收），网络复核无残留，**最终容器清单为空**。
- 默认保留镜像（tdengine/tdengine:3.3.6.13、apache/kafka:3.9.1、nats:2.10-alpine、
  redis:7-alpine）与宿主机持久数据；未清理任何 Volume（r5 栈 `down -v` 只作用于其自建匿名卷）。

### 1.3 真实工具链

- 真实 Kafka 3.9.1（KRaft）、TDengine 3.3.6.13（taosAdapter REST）、NATS 2.10、Redis 7：
  由 `tests/fixtures/services/r5_stack.py` 独立 project 动态端口启动。
- **真实 taosdump 3.3.6.13**：宿主机无 taosdump；从 `tdengine/tdengine:3.3.6.13` 镜像提取
  `/usr/local/taos/{bin,driver}` 至本轮测试目录，`taosdump --version` 实证
  `3.3.6.13 / Linux-x64 2025-06-28` 可在宿主运行，经 `PATH`/`LD_LIBRARY_PATH` 注入后
  驱动**生产 `NativeTDengineBackup.backup()` 原样执行**（PTY 受控密码流程未做任何替代）。

---

## 2. 冻结设计校验

```text
git diff --stat 4ee6f704a..HEAD -- docs/design/   → 0
git status --short docs/design/                    → 0
```

**FROZEN_DESIGN_UNCHANGED = YES**。审查中引用的冻结依据：

- `Storage_Service_软件设计_v2_18.md` §1.1.5 / STO-UR05-E02：恢复时数据或元数据不一致
  → **隔离恢复、禁止半套历史可见、完成数据库与闭包联合核验**（`STO-SC-009-E02`）；
- 同设计 §8.10.1.6 双向 Wire 契约（L1581/L1585）：`schema_version=3`、
  `record_id = "rec_" + SHA-256(紧凑 JSON [3,batch_id,data_level,wind_farm_id,device_id,
  device_config_id,point_table_id])`、**同 record_id 不同内容阻断 Partition**、
  相同内容重放只允许安全幂等覆盖；
- STO-UR03-E01：未持久成功的批次不得 Kafka ACK、不推进连续 Offset。

被审代码未修改任何冻结文档、Schema、RPC/配置契约（`instance_recovery_preflight.py`
为纯新增操作员工具，不进入 gRPC/Wire 面）。

---

## 3. 逐文件审查：`src/storage_service/infrastructure/instance_recovery_preflight.py`

### 3.1 任务 §3 检查矩阵

| 检查项 | 裁决 | 证据/说明 |
|---|---|---|
| 模块职责与目录位置符合冻结设计 | PASS | 操作员离线证据核验工具，与同层 `instance_ledger_backup.py` 同性质；不进 RPC/生产写路径；import-linter 22 契约 KEPT |
| 无隐式恢复/Commit/Seek/写入副作用 | PASS（修复后） | 静态守卫 `test_module_source_contains_no_restore_or_offset_write_paths`；真实采集前后 Group 已提交位点逐分区一致（nodeid 见 §5）；只写证据文件（0o600/O_EXCL/O_NOFOLLOW） |
| Checkpoint 必须匹配批准的 Consumer Group | PASS | `expected_group_id` 空/不符均拒绝；`_read_checkpoint` 严格键集 |
| Topic/Partition/Beginning/Committed/End 合法 | PASS | `KafkaPartitionEvidence.parse` 严格键集、`type(...) is not int`（bool 亦拒）、`beginning ≤ committed ≤ end` |
| 两次读取不一致拒绝 | PASS | `observe()` 双读全字段相等比较；真实位点漂移注入实证拒绝（§6.3） |
| 缺失或重复 Partition 拒绝 | PASS（有边界注记） | 重复：`_read_checkpoint` 拒；缺失：身份/Blocked 分区缺失拒；全量分区集缺失只能由 `--verify-bootstrap` 实时复核兜底（离线无 broker 不可判），已在 §10 P3-3 注记 |
| Blocked Partition 的 Offset 不得被越过 | PASS | `committed_next_offset > blocked_offset` 拒；`==` 边界合法（被阻断记录未越过） |
| 历史身份记录不得指向不存在的 Partition | PASS | 身份分区∉Checkpoint 拒 |
| 身份预约不得超出 End Offset | PASS | `max_reserved >= end_offset` 拒；`end-1` 边界合法 |
| Farm 备份范围与实例账本一致 | PASS | Farm 集合相等、`--farm` 重复拒绝、跨 Farm 冒充因 database 身份不符拒 |
| 历史绑定/物理 Schema/语义 Pin 一致 | PASS（修复后） | 三方闭包比对；F-3 修复后与 manifest 语义对齐（§4） |
| 备份工件 Hash、权限与路径校验 | PASS（P2 注记） | 账本工件：sha/size/0o077/严格目录内容/符号链接全拒；Farm 工件：文件级 sha/size、自含 manifest 摘要、文件闭包、路径穿越/符号链接拒——但 **Farm 工件无权限位校验**（§10 P2-3） |
| 错误/取消路径释放 Kafka/SQLite | PASS（P3 注记） | `try/finally` 停 consumer/关 admin；`closing()` 管 SQLite；CancelledError 经 finally 正常传播；`write_kafka_checkpoint` 失败自清；`consumer.start()` 在 try 外（P3-3） |
| CLI 参数/输出/异常处理 | PASS（P2 注记） | argparse 子命令、`parser.error`、JSON/sha 输出；异常以 traceback 直出（§10 P2-5） |
| PREFLIGHT_ONLY 不得当恢复成功 | PASS | `result="PREFLIGHT_ONLY"`、`restoration_authorized=False`、键集精确断言、CLI 输出同断言、模块 docstring 明示 |

### 3.2 本轮发现的生产缺陷（均属交付原状，已按小范围修复，见 §4）

| # | 级别 | 缺陷 | 复现 |
|---|---|---|---|
| F-1 | **P0** | `observe_kafka_checkpoint` 对同步方法 `AIOKafkaConsumer.partitions_for_topic`（aiokafka 0.14 返回 `set\|None`）使用 `await`，**每次调用必然 `TypeError`，capture-kafka / --verify-bootstrap 全部死路** | `await c.partitions_for_topic("t")` → `TypeError: object NoneType can't be used in 'await' expression`（无 broker 最小复现已录）；真实 Kafka 测试修复前 4 失败 |
| F-2 | **P0** | `MetadataStore.list_ready_wide_tables` 要求 identity_json 为 **6** 元字符串数组，而唯一写入方 `TDengineBackend`（DDL 与校验两路径）一律写 **5** 元 `(wind_farm_id, device_id, point_table_id, data_level, fingerprint)`；**任何真实数据的 `NativeTDengineBackup.backup()` 必在登记枚举处 `MetadataConflictError` 崩溃**（写后即崩，回读 6 处全部红） | 真实摄取→生产备份：`MetadataConflictError: wide subtable full identity is incomplete`（修复前实测） |
| F-3 | **P1** | `verify_recovery_set` 的物理 Schema 闭包比对把 `storage_objects` **全部行**（含 database/stable 溯源行）与 manifest `wide_schema_ownership`（仅子表行，`list_ready_wide_tables` 的 `table_name <> ''` 语义）直接相等比较——**任何真实账本×真实工件必 `Farm physical schema closure mismatch`** | 真实三方证据集修复前实测被拒 |
| F-4 | P2 | `verify_manifest` 校验后二次独立读取 `storage_manifest.json`（L172），二次读取内容**未复核 manifest 自摘要**即参与闭包比对；且 `KeyError/FileNotFoundError/JSONDecodeError` 以原始异常逸出（fail-closed 但错误分类不统一，CLI 报 traceback） | 静态审查 |
| F-5 | P2 | Farm 工件无权限位校验（实例账本有 `0o077` 检查）；taosdump 生成物默认 umask 权限、操作员元数据文件为 0o600——权限策略未定义 | 静态对照 `verify_manifest` vs `verify_instance_ledger` |
| F-6 | P2 | 未确认前缀检查只覆盖**有身份行**的分区：`GROUP BY` 循环对零预约分区不设防，`committed>0 ∧ 无任何 kafka_record_identities` 不拒（单实例下=消费了未预约记录；多成员分区归属场景下可能是刻意容忍，需设计裁定） | 代码走查；测试只证明有预约越界被拒 |
| F-7 | P2 | CLI 预期失败态以裸 traceback 输出，非操作员友好错误 | 实测 |
| F-8 | P3 | 孤儿 `storage_objects`（其 Farm 无 `device_binding_pins`）不参与任何闭包比对；绑定的 `point_table_id ∈ semantic_pins` 引用完整性未查 | 静态审查 |
| F-9 | P3 | `write_kafka_checkpoint` 无父目录 fsync；`--verify-bootstrap` 用有序元组比较，手写 checkpoint 非规范序会被误拒（capture 产出恒为规范序） | 静态审查 |
| F-10 | P3 | `observe()` 的 Kafka 采集在第二个 `observe()` 返回后、写文件前仍留有自然竞态窗口——由 `--verify-bootstrap` 实时复核作为最终闸门（模块 docstring 已声明该边界） | 设计边界注记 |

---

## 4. 小范围修复记录（Claude 权限内，均已真实回归实证）

| # | 文件 | 修复 | 验证 |
|---|---|---|---|
| F-1 | `instance_recovery_preflight.py` | 分区发现改用公共只读 `AIOKafkaAdminClient.describe_topics`（真机探测确认返回结构：存在=`error_code:0`+partitions，缺失=`error_code:3`）；移除错误的 `await` | 真实 Kafka 6/6 绿（修复前 4 红）；`ruff/mypy` 绿 |
| F-2 | `adapters/outbound/metadata_store.py` | `list_ready_wide_tables` 的 arity 期望 6→5，并注释写方权威（DDL/校验双路径均 5 元；改写方会破坏既有库的重新登记，唯一安全方向是改读方） | 真实备份链路贯通（修复前必崩）；Storage 327 回归绿 |
| F-3 | `instance_recovery_preflight.py` | 闭包比对仅取 `table_name <> ''` 的子表行（与 manifest 语义一致）；未确认状态扫描仍覆盖全部行 | 真实三方证据集通过；新增回归 `test_provenance_rows_are_not_manifest_entries_but_still_guarded`（库/超表行不参与比对、CREATING 行仍全局拒绝） |
| 格式 | 三个涉及文件 | `ruff check/format` 收敛（含交付文件 I001 导入序） | `ruff check/format --check` 绿 |

修复边界：未扩展实现、未改契约/Schema/设计、未动恢复编排（§7 缺口保留给 ChatGPT）。

---

## 5. 测试台账（TC→pytest nodeid）

### 5.1 新增独立测试（本轮设计，56 nodeid）

判据源：`Storage_Service_软件设计_v2_18.md` STO-UC-04/STO-SC-009（STO-TC-009-01、
STO-UR05-E01/E02）、STO-SC-003/006/010 的重放围栏约束，及任务书 §3/§4 清单。

| 文件 | 数量 | marker | TC 映射 |
|---|---|---|---|
| `tests/storage_service/lifecycle/test_instance_recovery_preflight.py` | 49 | `module/functional/safety` | STO-TC-009-01（STO-SC-009-E01/E02）、STO-UR05-E01/E02 |
| `tests/storage_service/lifecycle/test_instance_recovery_preflight_real.py` | 6 | `module/functional/real_service/docker/kafka/fault_injection/recovery` | STO-TC-009-01、STO-SC-003-E01 位点不越界 |
| `tests/storage_service/lifecycle/test_instance_recovery_preflight_tdengine.py` | 1（八阶段断言组） | `module/functional/real_service/docker/kafka/fault_injection/recovery` | STO-TC-009-01 联合恢复证据闭包 |

代表 nodeid（完整清单可 `--collect-only` 复核）：

```text
# 正常路径与 PREFLIGHT_ONLY 语义
test_preflight_accepts_consistent_recovery_set_and_never_authorizes_restore
test_preflight_accepts_multiple_farms_with_exact_scopes
test_blocked_boundary_committed_at_blocked_offset_is_allowed
test_reservation_at_last_existing_offset_is_allowed
test_cli_preflight_prints_only_preflight_only_json

# Checkpoint 载荷与边界（16 参数化）
test_checkpoint_rejects_malformed_payload_shapes[missing-key|extra-key|bad-format|bad-scope|
  empty-group|empty-partitions|non-dict-partition|duplicate-partition|partition-missing-field|
  partition-extra-field|negative-offset|bool-offset|string-partition|empty-topic|
  beginning-after-committed|committed-after-end]
test_checkpoint_must_match_the_approved_consumer_group
test_checkpoint_file_must_be_a_regular_file

# §4 异常场景
test_identity_partition_missing_from_checkpoint_is_rejected
test_blocked_partition_missing_from_checkpoint_is_rejected
test_blocked_prefix_must_not_be_crossed
test_identity_reservation_beyond_log_end_is_rejected
test_committed_position_beyond_reserved_identities_is_rejected
test_unconfirmed_physical_schema_reservation_is_rejected
test_provenance_rows_are_not_manifest_entries_but_still_guarded

# Farm 隔离与三方一致性
test_missing_or_extra_farm_archives_are_rejected
test_cross_farm_archive_mixing_is_rejected
test_semantic_pin_drift_is_rejected
test_historical_binding_closure_mismatch_is_rejected
test_physical_schema_closure_mismatch_is_rejected
test_symlink_farm_scope_is_untrusted

# 工件篡改/部分损坏（§4.8/§4.10）
test_tampered_or_partial_farm_artifacts_fail_closed[payload-tamper|payload-missing|
  stray-file|manifest-missing|manifest-truncated]
test_tampered_instance_ledger_artifacts_fail_closed[hash|permissions|extra-file]
test_write_checkpoint_creates_restricted_exclusive_file
test_write_checkpoint_failure_leaves_no_partial_file
test_module_source_contains_no_restore_or_offset_write_paths

# 真实 Kafka（test_instance_recovery_preflight_real.py）
test_capture_reads_stable_committed_positions_without_side_effects
test_capture_rejects_group_without_committed_prefix
test_capture_rejects_missing_topic
test_capture_rejects_invalid_inputs
test_capture_rejects_positions_changing_during_capture
test_cli_capture_kafka_writes_evidence_and_live_recheck_detects_drift

# 真实 TDengine 三方联合（test_instance_recovery_preflight_tdengine.py）
test_genuine_three_evidence_joint_preflight_and_tamper_rejection
```

### 5.2 P1-B 复核所引既有 nodeid（本轮 327 回归内全绿）

```text
tests/storage_service/ingestion/test_identity_capacity_bound.py::
  test_hard_page_budget_rejects_growth_with_retryable_error
  test_budget_is_reapplied_after_metadata_reopen
  test_hard_limit_coexists_with_other_metadata_writes_and_backup
  test_soft_watermark_stays_distinct_from_hard_page_limit
tests/storage_service/ingestion/test_record_identity_fence.py::
  test_same_record_id_same_content_is_idempotent_replay
  test_same_record_id_different_content_blocks
  test_same_id_conflict_across_different_flushes_is_blocked
  test_same_id_conflict_after_process_restart_is_blocked
  test_different_record_id_same_physical_key_is_not_a_conflict
  test_sqlite_reservation_is_not_evidence_of_tdengine_write
  test_reserved_before_crash_is_safe_on_restart
  test_corrupt_metadata_is_fail_closed
  test_blocked_partition_retains_the_original_poison_record
  test_retry_request_unlocks_only_the_exact_offset
  test_low_disk_space_is_rejected_without_committing_offsets
tests/storage_service/lifecycle/test_instance_ledger_backup.py::（8，账本工件闭包/恢复回路/WAL 纳入）
tests/storage_service/ingestion/test_kafka_real.py::test_commit_timeout_replay_restart_and_rebalance_recovery
tests/storage_service/ingestion/test_backend_multitable_real.py::
  test_partial_success_after_real_execute_is_unknown_and_not_committed
  test_execute_timeout_fences_all_tables_without_offset_and_cleans_connection
```

---

## 6. 故障注入与真实运行证据

### 6.1 真实三方证据链（nodeid `..._tdengine.py::test_genuine_three_evidence_joint_preflight_and_tamper_rejection`）

八阶段一次通过：

1. 生产语义闭包：真实 `RuntimePointTable/RuntimeDevice` 内容身份
   （`point_table_identity`/`device_config_identity`）+ `SemanticBindingArchive.pin`；
2. 生产摄取：`WideIngestionService`→`TDengineBackend` 在真实 TDengine 3.3.6.13 建库建表、
   `accepted_records == 1`、READY 登记、`kafka_record_identities` 预约；
3. **生产备份**：`NativeTDengineBackup.backup()` 原样执行（真实 taosdump 3.3.6.13、PTY
   受控密码、`_verify_backup` 全文件哈希），产出 Farm 工件（size>0、64 位摘要）；
4. 真实 SQLite 实例账本工件（`backup_instance_ledger`）；
5. 真实 Kafka Checkpoint（3 条生产、Group 显式提交 next=1、`observe` 双读一致、
   `write_kafka_checkpoint` 0o600）；
6. `verify_recovery_set` → **`PREFLIGHT_ONLY` / `restoration_authorized=False`**；
7. CLI `preflight` 子命令同恢复集端到端 → exit 0 + `PREFLIGHT_ONLY` JSON；
8. 真实工件篡改（avro 追加字节 / semantic-bindings 追加字节 / 追加未列文件）三类
   **全部 fail-closed**；复原后再次校验幂等通过。

### 6.2 真实 Kafka 位点采集（6/6 绿）

- 双读稳定：两分区（committed 3/2、end 5/3）字段级一致；再次采集结果字典全等（幂等）；
- 无副作用实证：采集前后 Group 已提交位点 `{0:3, 1:2}` 不变（无 commit/seek/订阅入组）；
- 无已提交前缀的新 Group → `no provable committed prefix` 拒；
- 不存在 Topic → 拒；空/重复输入 → 建连前拒；
- CLI `capture-kafka`：exit 0、输出 64 位 sha256、证据文件 0o600。

### 6.3 故障注入台账

| 注入 | 手段 | 结果 |
|---|---|---|
| §4.9 采集期间位点变化 | 子类化真实 consumer，第一次 `committed()` 返回后用第二真实客户端推进同一 Group 位点（broker 真实状态变化） | 第二次读取≠第一次 → `changed during capture` 拒；事后读回实证位点确已推进 |
| §4.9 采集后漂移（CLI） | CLI capture 后真实推进位点，跑 `preflight --verify-bootstrap` | `live Kafka offsets differ` 拒（exit≠0） |
| §4.8 工件篡改 | avro/semantic binding 字节篡改、未列文件、payload 缺失、manifest 截断/缺失 | 全部 RuntimeError fail-closed（离线矩阵 5+3 项 + 真实工件 3 项） |
| §4.8 账本篡改 | 摘要篡改、权限 0o644、多余文件 | 全部拒 |
| §4.10 进程中断痕迹 | `os.fsync` 注入失败、manifest 截断 | 写入器失败零残留（目标文件不存在）；部分工件拒 |
| §4.5 未确认前缀 | committed=7 > max_reserved+1=5；CREATING 登记行 | 全部拒 |
| §4.5 Blocked 前缀 | committed=4 > blocked=3；Blocked 分区缺失；边界 committed==blocked | 越过/缺失拒，边界合法放行 |
| §4.4/4.6 Offset/身份越界 | reservation==end、committed>end、bool/负数/字符串 offset、重复分区 | 全部拒（16 参数化） |

### 6.4 回归与门禁汇总

| 门禁 | 结果 | 分类 |
|---|---|---|
| `ruff check src tests` | 67 错全部在 `src/energy_manager/`（本轮文件 0） | 既有全仓静态债务 |
| `ruff format --check src tests` | 37 文件不达标（energy_manager 等，本轮文件全 formatted） | 既有全仓静态债务（main 历史基线） |
| `mypy src`（CI 同口径） | 58 错 / 11 文件（energy_manager/configuration_service/windhub_entrypoint），storage 0 | 既有全仓静态债务 |
| `mypy`（本轮四文件定向） | 0 | 本轮新增 0 |
| import-linter | **22 kept / 0 broken** | PASS |
| compileall | exit 0 | PASS |
| Proto 一致性 `generate_rpc.py --check` | 生成物与入库零 diff | PASS |
| 测试结构 `check_test_structure.py` | PASS（266 文件规范目录） | PASS |
| Storage 模块回归（非真实组） | **327 passed / 0 failed**（113 real_service 组另行） | PASS |
| Storage 真实组（lifecycle 含三方联合） | **81 passed**（49+6+1+26 既有） | PASS |
| Sink 必要回归 | 267/268（离线单跑）→ **268/268**（补真实 Redis:16379 后） | 1 项为已知 marker 漂移（`test_redis_db_index_selects_the_configured_logical_database` 标 `module/functional` 却需真实 Redis，无 real_service 标记；实证纯环境依赖，UNRELATED，属移交 ChatGPT 的“db_index 夹具漂移”类） |
| NOT_RUN 显式登记 | taosdump 宿主缺失时测试按 `NOT_RUN:` skip（本轮经提取工具链转为真跑）；硬件/netem 非本轮范围 | 不计 PASS |

skipped/xfail/NOT_RUN 未计入任何 PASS。

---

## 7. P1-A 联合恢复缺口评估（任务 §4 特别要求）

**原则：预检通过不代表真实恢复通过。** 逐项判定当前生产代码距完整联合恢复编排的距离：

| 强制证据 | 状态 | 依据 |
|---|---|---|
| Kafka 恢复位点一致性 | **已有证据** | 采集双读+Group 身份+边界校验+实时复核（§6.2/§6.3）；但仅是“证据正确”，非编排 |
| SQLite 身份账本隔离恢复 | **部分已有** | `backup_instance_ledger`/`verify_instance_ledger` + 真实恢复回路（七表完整、重放围栏延续、WAL 纳入）既有 nodeid 实证；无与 TDengine/Kafka 的原子编排 |
| TDengine 隔离恢复 | **缺失** | 无 taosdump 恢复编排、无隔离环境 provisioning、无“禁止半套历史可见”的成套执行器（STO-UR05-E02） |
| 恢复失败原子性 | **缺失** | 无任何编排即无原子性/回滚/断点语义（半套恢复的可见性控制缺失） |
| 独立物理数据读回 | **缺失** | 无恢复后物理行独立校验流程（设计 STO-SC-006“核对最终物理行”未落码） |
| 恢复后的受控服务激活 | **缺失** | 无激活闸门/受控放量入口 |

**结论：六项强制证据缺四项，STORAGE_BACKUP_RECOVERY_CLOSURE = NOT_RUN，P1-A 保持 OPEN。**
预检交付是必要非充分环节；其输出 `restoration_authorized=False` 与模块文档
（“Physical restoration … is NOT made atomic merely by successfully running this preflight”）
与本裁决一致。

整改输入（不擅自扩展实现）：以 `instance_recovery_preflight` 的输出工件为入口，
编排顺序按上轮已给边界 taosdump→账本→Kafka 位点校验，补隔离环境、失败原子性
（成套可见或整组回滚）、独立读回与激活闸门；四项证据齐后可集中复检快速放行。

---

## 8. P1-B 长期身份容量与不可重放视界分析（任务 §5）

### 8.1 三层裁决（沿用严格分层）

| 层 | 裁决 | 本轮证据 |
|---|---|---|
| 磁盘安全有界性 | **PASS** | `max_page_count` 硬预算/SQLITE_FULL 拒绝/失败整体回滚/重开重施（`test_identity_capacity_bound.py` 4 项本轮回归绿）；磁盘不足拒绝且不提交位点（`test_low_disk_space_is_rejected_without_committing_offsets`） |
| 历史重放安全（当前） | PASS | 同 ID 同内容幂等、异值冲突阻断、跨 flush/重启后冲突仍阻断（`test_record_identity_fence.py` 10 项绿）；未确认 Offset 不提交（`test_partial_success_after_real_execute_is_unknown_and_not_committed`） |
| 长期持续写入可用性 | **FAIL** | 无安全回收机制：硬预算触顶后身份写入永久 SQLITE_FULL 直至人工介入；按任务书禁 TTL/简单阈值/压缩替代证明 |

### 8.2 核心判断：是否存在可证明安全的不可重放视界？

**结论：在冻结 Kafka JSON v3 与现有 Storage 身份账本契约下，不存在可证明安全的不可重放视界。**

论证链：

1. **record_id 是公开输入的确定性函数**（冻结设计 v2_18 §8.10.1.6）：
   `rec_ = SHA-256([3,batch_id,data_level,wind_farm_id,device_id,device_config_id,point_table_id])`。
   派生材料全部随消息明文携带，**任何未来的重发布者都能精确重算任意历史 record_id**。
2. **冲突检测保证是无时限的**：“同 record_id 不同内容……阻断 Partition”（L1571/L1585）
   未附任何窗口/过期条款。该保证唯一依赖 `kafka_record_identities` 的
   `record_id → payload_sha256` 映射（`reserve_kafka_records` 的异值冲突返回即其执行点）。
3. **重放源不可界**：Kafka retention 只约束日志，不约束生产者重发布；至少一次语义的
   Sink 崩溃重投、历史 topic 从备份/镜像恢复、故障演练回灌都会重新引入旧记录；
   旧 record_id + 新内容的伪造/损坏记录没有任何 offset、时间或代际特征可资区分。
4. 因此**任何删除映射的动作都会永久打开绕过窗口**：旧 record_id 异值重发将被当作
   全新记录受理（幂等围栏失效、同键后到覆盖直接改写历史行），且**无法审计**。
   TTL、Offset 阈值、DB 压缩都无法构造安全性——这是语义性结论，非实现性结论。

### 8.3 任务书四项评估

1. **独立持久身份归档是否可行：可行，且是唯一不触契约的路线。**
   将全量 `record_id → payload_sha256` 迁入追加型归档（密集低成本存储 + 查找索引），
   热路径 SQLite 只保留窗口内数据；**每次 reserve 必须查归档**（含冲突判断），归档
   纳入恢复证据集（`verify_instance_ledger` 族扩展校验）。代价：reserve 路径一次
   归档查找、恢复集变大、增长问题被转移而未消失（但可承受）；收益：冻结保证一字不改。
   落地约束：归档与账本的原子交接（窗口滑出时刻不得有查询缝隙）、崩溃一致性、
   归档自身的完整性校验（可复用现有 manifest/摘要手法）。
2. **是否需要改变存储契约或部署配置：只有缩界才需要，且必须两者一起动。**
   若不做归档而要删行，必须让 record_id 携带可过期语义（如代际/epoch、生效窗），
   即 **Kafka Wire v3→v4 契约变更 + 全部生产者/消费者迁移 + 账本契约联动**；
   仅部署配置（TTL/compaction）**无法**产生安全性，明确否定。
3. **是否必须获得设计变更授权：必须。**
   任何自动删除策略都在实质修改“同 record_id 不同内容阻断”这一冻结保证的时效范围，
   属设计变更（`Storage_Service_软件设计`/`Common_接口设计` 双侧），须正式授权后实施；
   归档路线（保留保证、只加存储层）为**增量**能力，不改契约，但仍应备案为容量方案。
4. **如何避免重复发布的旧 record_id 绕过冲突检测：唯一手段是保留映射的可查询性。**
   因为 record_id 不含内容哈希（公式只覆盖身份字段），冲突检测只能靠
   `record_id → payload_sha256` 全量对照；映射一旦不可查（删除且无归档），
   异值重发即绕过且无痕。故：**在归档落地前不得删除任何身份行**；归档落地后
   删除仅限“已迁入归档且归档可查”的行，且 reserve 必须先查归档再写账本。
   反例警示：按 `first_offset` 阈值删除（“已提交过去很久”）恰好会被
   “旧 record_id 新 offset 重发”直接穿过——重发记录的 offset 是新的。

---

## 9. 终极目标对齐

《wind-hub_跨模块测试设计 v2_20》全部正式测试与 `PRODUCTION_READY=YES` 尚未达成：
本轮关闭的是恢复预检环节（RECOVERY_PREFLIGHT/KAFKA_CHECKPOINT_VALIDATION/FARM_ISOLATION），
仍由 P1-A（联合恢复编排四证据）与 P1-B（安全回收/归档）阻断；另有系统级 P0 分项
（Configuration 静态归属 / CLI TOCTOU / 跨主机围栏，沿既有归属，非 Storage 局部）。

## 10. 剩余缺陷台账

| # | 级别 | 内容 | 状态 |
|---|---|---|---|
| P0 系统级分项（Configuration 静态归属 / CLI TOCTOU / 跨主机） | P0 | OPEN（系统级责任，维持原归属） |
| P1-A 联合恢复编排四证据（§7） | P1 | **OPEN** |
| P1-B 长期安全回收/归档（§8） | P1 | **OPEN** |
| F-1/F-2 采集与备份死路 | P0×2 | **本轮关闭**（真实回归实证） |
| F-3 闭包比对缺陷 | P1 | **本轮关闭**（真实回归+专项回归） |
| F-4 manifest 二次读取 TOCTOU + 异常分类 | P2 | OPEN（建议：以 `verify_manifest` 返回值参与比对或复算自摘要；统一转 `RecoveryPreflightError`） |
| F-5 Farm 工件权限校验缺失 | P2 | OPEN（建议：仅对操作员元数据文件（manifest/semantic-bindings）要求 ≤0o600，taosdump 生成物不动，避免破坏真实工件） |
| F-6 零预约分区未确认前缀漏检 | P2 | OPEN（需设计裁定多成员分区归属语义后补检查） |
| F-7 CLI 裸 traceback | P2 | OPEN（建议 `main()` 收敛为 stderr 一行错误 + 非零退出） |
| F-8 孤儿登记行/Pin 引用完整性 | P2* | OPEN（*合并记 P2-5 计数外，见 §11 注） |
| F-9/F-10 写入器 fsync、bootstrap 比较序、竞态窗口 | P3 | 记录 |
| F-11 taosdump 在进程 CWD 落 `dump_result.txt` 运行日志（真实备份实测，污染服务工作目录） | P3 | 记录（建议 backup() 以 `cwd=` 隔离到工件目录或清理） |
| N-6 硬预算不随卷容量重估 | P3 | 记录（上轮遗留） |

计数口径：P2_OPEN=5（F-4、F-5、F-6、F-7、F-8）；P3_OPEN=4（F-9、F-10、F-11、N-6）。

## 11. 整改建议（按优先级）

1. **ChatGPT 侧（重大生产整改）**：P1-A 联合恢复编排四证据（§7 边界已给）；
   P1-B 身份归档（§8.3-1，禁 TTL）；系统级 P0 分项。
2. **建议同步处理**：F-4/F-5（恢复证据完整性收敛）、F-6（设计裁定后补零预约分区检查）。
3. **可随手**：F-7 CLI 错误面、F-9/F-10。
