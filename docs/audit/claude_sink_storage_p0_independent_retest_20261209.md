# wind-hub Sink/Storage P0 独立复测与验收报告

- 任务：对 ChatGPT 的 Sink/Storage P0 生产整改（OutputQuota/原生 I/O、`.owner` 三进程安全恢复、Storage 水位/SQLite 故障、TDengine/Offset）进行独立代码审查、静态检查、模块测试、故障注入及设计符合性验收。
- 执行者：Claude（独立验收视角，两轮独立判断：设计符合性深审 → 代码与测试实证，交叉核对）。
- 报告日期：2026-12-09。

---

## 1. Git HEAD

```ini
START_HEAD = 3927aa8535c7925f6c5afb8b4759ff0a3ae0e6bb   # = origin/feat/frozen-design-implementation-20261207，起始工作树干净
FINAL_HEAD = deda35cbc   # 本报告入库提交（docs(audit)）为其直接后继；推送后以 origin tip 为准
BASE       = 3ab7a302955fdc881af802d92dc80bc07cbeb7ff   # 整改区间起点（35 个整改提交）
```

本轮新增提交（逻辑分组）：

| 提交 | 内容 |
|---|---|
| `afd0cd2c4` | fix(test): 闭合 12 项陈旧失败（夹具必填字段/停止语义断言/IPC 新签名） |
| `e10ad411d` | fix(sink): Redis 预写期可证明失败改判确定性（小范围生产修复，见 §13 N-1） |
| `152de0ffb` | test(sink): OutputQuota 所有权矩阵 + `.owner` 14 场景故障注入矩阵 |
| `deda35cbc` | test(storage): write_started 竞态分类 + 容量重试覆盖 + 陈旧期望更新 |
| 本报告提交 | docs(audit)：本报告 |

## 2. 冻结设计 Blob SHA 前后对比

`git diff 3ab7a3029..HEAD -- docs/design` 为空；本轮（含 35 个整改提交与 Claude 提交）**未修改任何冻结设计文件**。设计基准：软件设计模板 v1_19（§2.8/第 10 章）、Sink_Service v2_29、Storage_Service v2_18、总体逻辑架构 v2_7、Common v1_8、Configuration_Service v2_20（§15 DDL）、Core v2_19、跨模块测试设计 v2_20（仅责任归属）。

## 3. 生产差异逐文件审查（BASE..3927aa853，10 文件 +604/−94；调用方全量核对）

| 文件 | 变更 | 审查结论 |
|---|---|---|
| sink/application/output_quota.py | settle 对 cancelled/exception/native_unknown 一律端点隔离且不释放 permit；`require_safe_shutdown` 问责 | **符合**设计图 4-5（未终局不释放）；隔离粒度为物理端点（共享端点全部 Sink ID 冻结）✓ |
| sink/application/realtime.py | `BatchOutcome.native_unknown` 字段 | **符合**；正常返回不得掩盖 UNKNOWN 的载体 |
| sink/adapters/outbound/realtime_adapters.py | Redis 失败 outcome 标 native_unknown；Kafka 提交/确认不确定标 native_unknown（确定性容量超限/RecordTooLarge 除外） | 分类方向**符合**；但预写期失败被统一判 UNKNOWN（见 §13 N-1，已修复） |
| sink/infrastructure/runtime.py | `.owner` JSON 归属日志：O_EXCL 预约→spawn→持久化 PID→激活闸门；reserved/clean 可回收、active/unknown 粘性；flock 串行；O_NOFOLLOW；boot/PID-namespace/start-tick 身份；历史目标观察；exitcode 0=干净放行 | **符合**状态机与 §6.2 安全判据；14 场景实测通过（§6） |
| sink/infrastructure/worker_process.py | 激活闸门（30s 超时防孤儿）、clean receipt（校验 worker_pid/start-tick 后转 clean）、退出码语义 | **符合**；回执仅在 `_worker_loop` 的 finally 完成 I/O 收敛后写入 |
| storage/application/ingestion_contract.py | `WriteNotStartedError(WriteUnconfirmedError)` | **符合** §8.1 分类要求 |
| storage/application/wide_ingestion.py | uncertain 过滤排除 SchemaConflict/NotStarted；不确定→`TDENGINE_WIDE_IO_UNKNOWN` 隔离 | **符合** TD07"UNKNOWN 隔离"；确定性冲突保留（62c7f9e76） |
| storage/.../kafka_consumer.py | 重试任务化+立即逻辑回卷+暂停+预取围栏；seek 失败重排；撤销/STOP 取消重试；容量/SQLite 可重试；`recovering` 含重试门 | **符合** §8.2.1/2/3/5/7/10；旧"重试耗尽即抛"（击穿进程）已消除 |
| storage/.../metadata_store.py | `IdentityCapacityUnavailableError`；水位检查移入 `_mutex` | **符合** §7.1/2（容量≠身份冲突）；A-3 保守估计见 §13 |
| storage/.../tdengine_backend.py | `write_started` Event 竞态分类；UNKNOWN 表围栏改抛 `WriteUnconfirmedError`（非永久 Schema 冲突） | **符合** §8.1（事件仅对已完成线程可信；超时/取消一律围栏）与 §8.2.8 |

调用方核对：`sink_plan`/`quota_config`/`worker_output_quota`、`main.py` 消费任务监督、`grpc_server` 管理面均随差异同步；无未处理调用点。

## 4. Sink OutputQuota 结论（任务 §5）

新增 `tests/sink_service/delivery/test_output_quota_ownership.py`（12 例）+ 适配器分类修复后逐项裁决：

| # | 验证点 | 裁决 | 证据 |
|---|---|---|---|
| 1 | 正常成功释放 permit | PASS | `test_success_releases_permit` |
| 2 | 确定性失败与 UNKNOWN 正确区分 | **FAIL→修复后 PASS** | 发现 N-1（预写期误判）；修复 `e10ad411d` + `test_deterministic_failure_releases_permit` |
| 3 | 异常/超时/OSError/CancelledError 不提前释放 | PASS | `test_exceptional_native_completion_quarantines`×3、`test_cancelled_native_task_quarantines` |
| 4 | `native_unknown=True` 传递到 OutputQuota | PASS | `test_native_unknown_quarantines_endpoint_and_retains_permit` |
| 5 | Redis 丢失 ACK 不当确认失败 | PASS | send/recv 期异常→native_unknown（代码审查）+ 预写期修复不削弱该语义 |
| 6 | Kafka ACK 不确定不放行竞争写入 | PASS | 提交/确认不确定标 native_unknown（realtime_adapters）+ 端点隔离 |
| 7 | 共享端点其他 Sink ID 同时隔离 | PASS | `test_shared_endpoint_isolates_every_sink_id` |
| 8 | STOP/Reload/进程退出不绕过未决 I/O | PASS | `test_require_safe_shutdown_refuses_while_in_flight` + `test_caller_cancel_does_not_ack_or_close_unsettled_work`（stop 吸收取消并排空） |
| 9 | 正常返回不得掩盖真实 UNKNOWN | PASS | `test_normal_return_outcome_cannot_mask_unknown` |
| 10 | 未决 Future/Task/连接/permit 生命周期一致 | PASS | `_settle_group` 中止→cancel 结算传导隔离；`require_safe_shutdown` 问责（代码审查+矩阵） |

四缺陷模式：①已释放但 I/O 可能完成——不存在（仅安全终局释放）；②已返回失败但旧 Future 后续完成——`_settle_group` finally 取消未结算结果；③隔离后他 Delivery 绕写——准入即拒（含排队唤醒 `test_queued_admission_wakes_into_quarantine_not_io`）；④确定性误判永久阻断——**曾存在（N-1）已修复**。

## 5. Sink `.owner` 14 场景矩阵（任务 §6.1）

新增 `tests/sink_service/test_owner_marker_matrix.py`（15 例全绿），对真实 SinkRuntime 归属状态机逐场景裁决：

| # | 场景 | 期望（冻结状态机） | 裁决 | 证据 |
|---|---|---|---|---|
| 1 | Main 预约前崩溃 | 无残留，全角色干净 | PASS | `test_01_no_reservation_leaves_every_role_clean` |
| 2 | 部分 `.owner` 创建失败 | 只回滚自建路径，外来归属不动，角色不中毒 | PASS | `test_02_partial_reservation_rolls_back_only_own_paths` |
| 3 | 预约后、spawn 前崩溃 | reserved+所有者死亡→安全回收 | PASS | `test_03_reserved_owner_death_is_recoverable` |
| 4 | spawn 后、PID 持久化前崩溃 | 同上（闸门未开零 I/O；孤儿子进程 30s 超时退出） | PASS | `test_04_spawned_but_unpersisted_reservation_is_recoverable` |
| 5 | PID 持久化后、激活前崩溃 | active 无法自证未激活→拒绝抢占 | PASS | `test_05_unactivated_active_marker_is_never_auto_reclaimed` |
| 6 | 激活并执行 I/O 后异常退出 | 无干净回执=UNKNOWN，粘性 | PASS | `test_06_abnormal_exit_stays_unknown` |
| 7 | worker 正常关闭且 I/O 收敛 | clean 双死→可回收 | PASS | `test_07_clean_receipt_survives_main_crash_and_is_recoverable` |
| 8 | Main 在 clean receipt 前后崩溃 | 前=场景 6；后=场景 7 | PASS | `test_06`/`test_07`/`test_08_clean_receipt_roundtrip_on_live_worker` |
| 9 | Main 与 worker 均退出后恢复 | 同 7 | PASS | `test_07` |
| 10 | PID 复用/namespace/容器重建 | start-tick 识别复用可回收；跨 boot/namespace 证据拒绝 | PASS | `test_10_reused_pid_with_stale_start_tick_is_recoverable`、`test_10b_foreign_boot_or_namespace_evidence_is_never_reclaimed` |
| 11 | 两个 Main 并发预约/恢复 | O_EXCL+flock 恰一成功 | PASS | `test_11_concurrent_reservation_is_exclusive` |
| 12 | 旧格式/损坏/权限/符号链接 | 一律不静默清理 | PASS | `test_12_legacy_corrupt_and_symlink_evidence_is_never_cleared` |
| 13 | Reload 前后物理目标变化 | 历史目标证据纳入同 Service 回收 | PASS | `test_13_historical_target_markers_are_observed_after_reload` |
| 14 | 单 worker 故障隔离 | 故障角色禁用，他角色与管理面可用 | PASS | `test_14_one_unsafe_role_does_not_block_the_other_role` |

§6.2 核心安全判据逐项：PID 退出仅在 reserved（零 I/O）与 clean（回执+双死）采信 ✓；RESERVED 误判竞态由 O_EXCL+flock+token 校验封堵 ✓；部分提交回滚仅删自建路径 ✓；写入中崩溃不自动回收（active 粘性） ✓；flock 覆盖预约/回收/释放 ✓；`.owner` 释放前 token/身份再校验（`_release_fence`） ✓；clean receipt 绑定 worker_pid/start-tick（`test_09`） ✓；正常重启可恢复、UNKNOWN 拒绝抢占 ✓；Main 管理面独立于角色故障 ✓。**未使用 TTL/PID 不存在即清/删文件/清 UNKNOWN 的作弊路径。**

## 6. Storage 水位/SQLite 故障矩阵（任务 §7）

| # | 验证点 | 裁决 | 证据 |
|---|---|---|---|
| 1 | 磁盘不足产生可重试错误 | PASS | `test_low_disk_space_is_rejected_without_committing_offsets`（`IdentityCapacityUnavailableError`） |
| 2 | 水位不足≠身份永久冲突 | PASS | `test_capacity_exhaustion_is_not_a_permanent_identity_conflict` |
| 3 | 不产生错误 DLQ/永久阻断 | PASS | `test_capacity_and_sqlite_errors_retry_without_durable_block` |
| 4 | 不提交未确认 Offset | PASS | 同上（commits 空、前缀保留） |
| 5 | 不导致进程退出 | PASS | 消费者重试化（旧"耗尽即抛"消除）+ 同上 |
| 6 | gRPC 管理面可用 | PASS | 重试路径不经管理面（代码审查）+ `recovering` 语义门 |
| 7 | 其他健康 Partition 继续 | PASS | `test_ingestion_block_does_not_pause_other_partition` 等分区隔离组 |
| 8 | 容量恢复后原记录重执行 | PASS | `test_low_disk_space...`（恢复后同记录预留成功）+ 前缀重放组 |
| 9 | SQLite busy/locked/IO 有界退避 | PASS | `test_retry_backoff_growth_is_bounded_and_never_raises`、`test_capacity_and_sqlite_errors...` |
| 10 | 事务中途异常不遗留部分预约 | PASS | `reserve_kafka_records` 单事务（BEGIN IMMEDIATE）代码审查 + `test_record_identity_fence` 组 |
| 11 | 资源释放/重试/背压计量一致 | PASS | `_retry_tasks` 生命周期（撤销/STOP 取消）、`change_buffer` 记账（代码审查） |
| 12 | 撤销/重平衡/STOP 无旧代际提交 | PASS | `test_rebalance_*`、`test_old_generation_failure_cannot_restore_retry_counter`、`test_stop_during_backoff_*` |

真实场景优先：容量/SQLite 组以真实 `statvfs` 注入与真实 SQLite 文件执行（非虚构成功回调）。

## 7. Storage TDengine/Offset 故障矩阵（任务 §8）

### 8.1 原生写入状态分类

| 状态类 | 裁决 | 证据 |
|---|---|---|
| 确认未进入 STMT2（可安全重试） | PASS | `test_prestart_failure_is_retryable_and_keeps_tables_unfenced`（`WriteNotStartedError`） |
| 已执行且确认成功 | PASS | `test_multi_device_statement_prepared_once_per_connection` 等 |
| 确定性 Schema/数据冲突（保留） | PASS | `test_unknown_multidevice...` 邻近用例 + 62c7f9e76 语义 |
| 已执行但结果 UNKNOWN | PASS | `test_unknown_multidevice_write_fences_every_table`（全部物理表围栏） |
| 超时/取消时后台线程仍可能执行 | PASS | `test_timeout_without_start_event_still_fences_tables`、`test_cancellation_always_fences_even_without_start_event`——**事件未置位不作为未写入证明** |

`WriteNotStartedError` 判定严谨性：仅对**已完成线程投递**的非超时异常且事件未置位判定未启动（线程终结即事件可信）；超时/取消一律围栏。观察项（N-4）：ValueError 预写失败保守走围栏（安全方向，精度让步）。

### 8.2 Offset 与分区隔离

| # | 验证点 | 裁决 | 证据 |
|---|---|---|---|
| 1 | 部分写成功未提交→从原始未提交前缀恢复 | PASS | `test_retry_rewinds_to_original_uncommitted_prefix_not_batch_end`（回卷至 5 不跳 5/6） |
| 2 | 不跳过中间 Offset | PASS | 同上（语义更新为 §8.2.1/2 口径） |
| 3 | getmany 预取后故障分区退避不消费后续 | PASS | `tp in self._retry_tasks` 围栏 + `test_prefetched_batch_*` 组 |
| 4 | 健康分区不受故障分区影响 | PASS | `test_three_partition_fifo_with_cross_partition_parallelism`、`test_ingestion_block_does_not_pause_other_partition` |
| 5 | Retry Task 不在撤销/STOP 后复活旧 owner | PASS | 撤销/STOP 取消重试任务 + generation/state 守卫（`test_stop_during_backoff_wakes_without_rewind_after_reassignment`） |
| 6 | generation/epoch 变化无旧代提交 | PASS | `test_rebalance_during_processing_blocks_old_commit_and_seek` 等 |
| 7 | Seek/Resume 失败不永久挂起 | PASS | 失败→`_retry_unconfirmed` 重排（代码审查）+ `test_retry_rejected_by_durable_evidence_does_not_resume` |
| 8 | UNKNOWN 表≠永久 Schema 冲突 | PASS | 3927aa853 语义 + `test_unknown_multidevice_write_fences_every_table`（期望类更新为 WriteUnconfirmedError） |
| 9 | 无可信收敛证据不并发重放 | PASS | 表级围栏拒绝后续写 + 分区阻断 |
| 10 | 持续故障不击穿进程/管理面 | PASS | 有界退避永续重试（`test_retry_backoff_growth_is_bounded_and_never_raises`） |

原生 UNKNOWN 永不安全解消的情形保持围栏并登记（设计符合性问题），**未清除围栏实现自动恢复**。

## 8. 静态检查与退出码

| 命令 | 退出码 | 结果 | 定性 |
|---|---:|---|---|
| `ruff check .` | 1 | 76 errors | **基线 UNRELATED**：全部在 src/energy_manager（71）与 deploy（5），P2 轮已登记；本轮 10 个改动文件与新增测试 `ruff check`/`ruff format` 全绿 |
| `ruff format --check .` | 1 | 46 files | 基线 UNRELATED（energy_manager/deploy/commander/data_generator）；`tests src/sink_service src/storage_service` = 436 files 全格式化 |
| `mypy src` | 1 | 58 errors/11 文件 | 基线 UNRELATED（energy_manager 44、windhub_entrypoint 6、configuration_service 6）；`mypy src/sink_service src/storage_service` = Success 0 |
| `lint-imports` | 0 | 22 kept, 0 broken | PASS |
| `compileall src tests` | 0 | — | PASS |
| `generate_rpc.py --check` | 0 | — | PASS |
| `check_test_structure.py` | 0 | 259 测试文件 | PASS |
| `pytest --collect-only -q` | 0 | 2581 collected | PASS |

**本轮新增静态问题 = 0**（曾有 4 文件格式漂移+1 UP035 由整改引入，已在本轮清零）。

## 9. 完整模块回归结果（`pytest tests/<m> -m "not hardware"`）

| 套件 | passed | failed | skipped | 说明 |
|---|---:|---:|---:|---|
| tests/sink_service | **259** | 0 | 0 | 232 既有 + 27 新增矩阵；12 项陈旧失败全部闭合 |
| tests/storage_service | **287** | 0 | 80 | 8 项回归（整改语义变更）全部按新契约闭合；80 skip=TDengine probe/capacity/restart 显式环境开关（NOT_RUN，不计 PASS） |

## 10. 真实 Adapter 验证结果

| 项 | 结果 | 证据 |
|---|---|---|
| 真实 TDengine 3.3.6.13（STMT2/WAL/宽表） | **PASS**（28 实测；52 容量/重启开关项 NOT_RUN） | `test_tdengine_wide_probe` 以 `WIND_HUB_TEST_TDENGINE_WIDE_PROBE=1` 对 127.0.0.1:16041 实测（含 TD08 NULL 覆盖回读） |
| 真实 Kafka Broker（消费/提交/重平衡/重放） | PASS | `test_kafka_real`、`test_kafka_retry` docker 组随 storage 287 全量执行 |
| 真实 TDengine 批写（多表/STMT2/重放边界） | PASS | `test_backend_multitable_real`、`test_missing_wide_table_real` docker 组 |
| 真实 NATS→Redis 实时出口 | PASS | `test_realtime_real_link`（sink 259 内实测） |
| 真实 JetStream Durable→Kafka 可靠出口 | PASS | `test_p1_idempotence_and_redis_db`/kafka 组随全量执行 |
| 双真实 Sink 实例竞争物理目标 | NOT_RUN | 需双实例部署（P2 报告已登记的独立环境项） |

## 11. Fixture 12 项失败复测

全部 12 项复现并闭合（`afd0cd2c4`），定性为**测试/Fixture 缺陷**（夹具与正式契约不一致），未发现生产行为错误：

| 失败 | 根因 | 修复 |
|---|---|---|
| test_modbus_target_wiring ×10、test_dead_delivery_reports_failed… | 夹具 `service_parameters` 缺必填 `max_inflight_global`/`max_inflight_per_sink`（Configuration §15 DDL NOT NULL 无默认；`worker_output_quota` fail-closed 正确） | `modbus_dto` 补必填字段 |
| test_redis_realtime_dispatch…、（同组） | redis 目标参数重建缺必填 `db_index`（NOT NULL DEFAULT 0） | 重建点补字段 |
| test_caller_cancel_does_not_ack_or_close_unsettled_work | **陈旧断言**：期望 stop() 可被取消传播；冻结语义为"外部取消≠原生终局，排空不可绕过"（图 4-5） | 断言改写为更强口径（取消被吸收、资源仅在排空后收敛） |
| test_worker_process_ipc ×3 | `sink_worker_entry` 新签名（activation_gate/marker_paths）未跟进；闸门对象生命周期（GC 回收信号量致子进程 SemLock 重建失败） | 传新参+注册表保活 |

## 12. 原 Claude P0/P1/P2 缺陷状态变化（P2 报告 `claude_sink_third_remediation_retest_20261209.md`）

| 原编号/子项 | 严重性 | 原状态 | 现状态 | 证据 |
|---|---|---|---|---|
| P0 CONFIG_STATIC_OWNER_UNIQUENESS（hostname 别名/Kafka 重叠/集群身份/Restore 校验） | P0(P1/P2) | OPEN | **OPEN** | 本轮无 configuration_service 变更；维持 Configuration 模块责任 |
| P0 CLI_DEPLOYMENT_OWNER_GATE（TOCTOU 等） | P0 | OPEN | **OPEN** | 本轮无 CLI 变更；维持 CLI 模块责任 |
| P0 跨域/跨主机治理 | P0 | OPEN | **OPEN** | 系统级责任（任务 §6 明示不作为 Sink 模块验收前提） |
| P0 RUNTIME_SINGLE_WRITER/CROSS_CONTAINER/PHYSICAL_IO_FENCING（Sink 局部） | P0 | OPEN | **关闭**（模块内） | OutputQuota 矩阵 + `.owner` 矩阵 + 双 Main 互斥；跨主机分项仍随系统级项 |
| P1 N1~N6（`.owner` 安全恢复六子项） | P1×6 | OPEN | **关闭** | 42df81f0f/f70914df7/0d0888328/a20f278bf 等 + 14 场景矩阵 |
| P1 A-1（水位拒绝致进程崩溃） | P1 | OPEN | **关闭** | `IdentityCapacityUnavailableError`+消费者重试化，进程不再死亡 |
| P1 SQLite 异常退避 | P1 | OPEN | **关闭** | sqlite3.Error 入重试类 + 有界退避 |
| P1 TDengine 暂态→永久阻断 | P1 | OPEN | **关闭** | WriteNotStarted/WriteUnconfirmed 分类 + 3927aa853 |
| P1 OutputQuota 未决 I/O 提前释放 | P1 | OPEN | **关闭** | settle 隔离语义 + 矩阵 |
| P1 Storage 备份遗漏身份围栏 | P1 | OPEN | **OPEN** | 本轮无 backup 变更（taosdump manifest 仍缺 kafka_record_identities/blocked_partitions） |
| P1 Storage 身份容量（水位≠容量有界） | P1 | OPEN | **OPEN** | 串行化已修（A-2 关），容量有界性/阈值实证仍缺 |
| P2 N7（历史目标证据不可见） | P2 | OPEN | **关闭** | bb557f731 + `test_13` |
| P2 N8（部分认领三方簿记） | P2 | OPEN | **关闭** | 回滚语义 + `test_02` |
| P2 N9（标记无 PID 不可审计） | P2 | OPEN | **关闭** | 标记含 pid/start/boot/ns |
| P2 A-2（并发突破预算） | P2 | OPEN | **关闭** | 水位检查入 `_mutex` |
| P2 A-3（statvfs TOCTOU 估算） | P2 | OPEN | **OPEN**（已文档化为保守估算，非预留） | 代码注释明示；预留机制仍缺 |
| P2 A-4（阈值零实证） | P2 | OPEN | **OPEN** | 512B/64MB/5% 仍无测量支撑 |
| P2 A-5（无告警/指标/runbook） | P2 | OPEN | **OPEN** | 未变更 |
| P2 replay_starvation_alarm 死配置 | P2 | OPEN | **OPEN** | 未变更 |

## 13. 本轮新增缺陷及严重性

| # | 缺陷 | 严重性 | 状态 |
|---|---|---|---|
| N-1 | Redis 适配器把连接建立失败/本地编码失败/超限拒绝统一判 native UNKNOWN → OutputQuota 永久隔离端点（确定性失败误判 UNKNOWN，任务 §5 缺陷模式 4） | **P1** | **已修复**（`e10ad411d`）+ 回归测试 |
| N-2 | `_discard_unactivated_fence` 直接 unlink 自有路径、未像 `_release_fence` 那样再校验 token（理论性误删窗口：需第三方先删再伪造同名文件） | P2 | 记录，建议 ChatGPT 补 token 校验 |
| N-3 | `_process_partition_inner` 残余逸出路径：schema 处理器内 `block_partition` 抛 `MetadataConflictError` 不被捕获、防御性 RuntimeError/ValueError 可杀死调度循环（击穿面收窄至"构造上不应发生"类） | P2 | 记录，建议补一层分类 |
| N-4 | `WriteNotStartedError` 排除 ValueError：预写 ValueError 保守走围栏（安全方向，精度让步） | P3 | 记录（设计符合性说明） |

其余遗留（Vendor data.json 争议、发行 Seed 1.0.0、EnergyManager 静态债、`test_current_*` 命名、Gateway §10.6 目录冲突）**独立记录，未混入 Sink/Storage P0 裁决**（沿 P2 报告登记状态）。

## 14. 设计符合性逐项结论（两轮交叉核对）

1. **功能/UR→UC→SC→TC**：SINK-TC-01/02/03 的 P0 域判据（未终局不释放、幂等边界、STOP 不复活、四态 Reload 保持）与 STO-TC-001/003/006/010 的 P0 域判据（不越 UNKNOWN 提交、前缀恢复、围栏）经深审+实证成立；**SINK-TC-04（指标/诊断）仍无测试（P2 台账缺口，未豁免）**。
2. **物理视图/进程责任**：三进程所有权（Main 预约/激活闸门、worker 回执、进程身份）符合 Sink v2_29 §4.4/图 4-5；14 场景矩阵实证。
3. **接口/配置契约**：`max_inflight_*`/`db_index` 必填性与 Configuration §15 DDL 一致（12 项失败定性由此闭合）；未擅自调整 Proto/Wire。
4. **生命周期/Reload/STOP/恢复**：stop 吸收取消完成排空、exitcode 0 语义、启动期未决可重试/运行期 UNKNOWN 粘性、历史目标回收——符合状态机与"禁止自动清理 UNKNOWN"。
5. **安全/资源所有权/并发**：O_EXCL+flock+token+start-tick/boot/namespace 身份、端点级配额隔离、准入竞态窗口收窄——无 TTL/删文件式作弊。
6. **Common/Configuration/Core 协调**：recovered/`recovering` 语义与管理面可用性一致；Core 库未被绕过。

## 15. 最终模块验收与下一阶段裁决

```ini
FROZEN_DESIGN_UNCHANGED = YES

SINK_OUTPUT_QUOTA = PASS
SINK_OWNER_RECOVERY = PASS
SINK_MULTI_INSTANCE_SAFETY = PASS
SINK_THREE_PROCESS = PASS
SINK_IPC = PASS
SINK_RELOAD = PASS

STORAGE_CAPACITY_FAILURE = PASS
STORAGE_SQLITE_RETRY = PASS
STORAGE_TDENGINE_UNKNOWN = PASS
STORAGE_OFFSET_SAFETY = PASS
STORAGE_PARTITION_ISOLATION = PASS

STATIC_CHECK = PASS   # 本轮新增静态问题=0；energy_manager/deploy 基线债独立登记（UNRELATED）
SINK_MODULE_TEST = PASS   # 259/259
STORAGE_MODULE_TEST = PASS   # 287 passed / 0 failed（80 显式开关项 NOT_RUN 不计 PASS）
REAL_ADAPTER_TEST = PASS   # TDengine 28 实测 + Kafka/NATS/Redis 真实组随全量绿；双实例竞争 NOT_RUN

P0_OPEN = 1   # 静态归属/CLI TOCTOU/跨主机三处系统级分项（Sink 局部已闭）
P1_OPEN = 2   # Storage 备份身份围栏；Storage 身份容量有界性
P2_OPEN = 4   # A-3 估算 TOCTOU、A-4 阈值实证、A-5 告警指标、replay 饿死告警

SINK_ACCEPTANCE = NO
STORAGE_ACCEPTANCE = NO
READY_FOR_COMMANDER_IMPLEMENTATION = YES
READY_FOR_PRODUCTION_DEPLOYMENT = NO
```

**裁决说明（禁止"代码已提交"代替"验收通过"）**：
- P0 的 Sink 局部（运行时单写者、物理 I/O 围栏、`.owner` 状态机）本轮**以真实状态机+故障注入实证关闭**；OutputQuota 十项验证点在 N-1 修复后全部通过。
- `SINK_ACCEPTANCE = NO`：SINK-TC-04（指标与诊断）正式 TC 仍零测试，任务 §10 明示"正式 TC 缺口不能豁免"；P0/P1 域本身已全部裁决。
- `STORAGE_ACCEPTANCE = NO`：两项 P1 仍 OPEN（备份身份围栏遗漏、身份容量有界性），属模块自身 P1，不得豁免。
- `READY_FOR_COMMANDER_IMPLEMENTATION = YES`：阻断性的所有权安全缺陷（P0 Sink 局部）已实证关闭，Commander 模块开发不受其他模块验收状态阻断（模板 §2.8 双门禁）；上列 OPEN 项作为并行整改条件跟踪。
- `READY_FOR_PRODUCTION_DEPLOYMENT = NO`：系统级 P0 分项、2 项 P1、4 项 P2 与 TC 缺口未清。

---
附：矩阵测试实现为 `tests/sink_service/delivery/test_output_quota_ownership.py`（12）、`tests/sink_service/test_owner_marker_matrix.py`（15）、`tests/storage_service/ingestion/test_wide_backend_multitable.py`（+4）、`tests/storage_service/replay/test_kafka_retry.py`（+1 重写 5）。
