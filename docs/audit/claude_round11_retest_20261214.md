# wind-hub 第十一轮定向复测报告（20261214）

- 分支 `fix/release-qualification-20261212`，**目标 SHA** `6978cd71b07322f85d545c96f9505b8cdc502de5`（父 `72f8f860a…` 核验一致；**差异仅 1 文件 +11 行** ✓；Tree 核对一致；冻结区域/生产代码/设计书/覆盖台账/门禁零改动）
- **重绑定被测 SHA** `69c5e96f7f9f7df794d9d823a8a44c65b565f1e0`（机械格式修复独立提交：ruff format 合并长串行 1 文件 1±/2-，零语义变更；随后三项验证全绿）
- 报告与脱敏证据：`docs/audit/round11_retest_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq11-6978cd7/`
- 环境：wind-hub Conda Python 3.12.16（miniconda312）；无 PR/合并/现场/硬件/改时钟

## 1. 基线与 P2 缺陷复核

| 项 | 结果 |
|---|---|
| 远端/父/Tree/1 文件 +11 | 全部一致 |
| 修复内容 | `test_tc_nodeid_ledger.py` LEDGER 补登记 CMD-TC-03（test_commander_query_pages_match_cli_without_command_submission）与 SINK-TC-01（test_redis_preserves_non_good_quality[bad]/[uncertain]）；**门禁逻辑未削弱**（`assert not orphans` 原样，仅增 claims；覆盖台账 test_module_tc_ledger.py 零改动） |
| `pytest tests/scripts/ci/test_tc_nodeid_ledger.py` | **PASS**（3 孤儿全部正确归属） |
| `pytest tests/scripts/ci/test_module_tc_ledger.py` | **PASS** |
| `ci_gate fast --part backend-static` | 首发 ruff-format 红（新增行格式）→ 机械修复后 **7/7 PASS** |

## 2. 74 项逐项重裁（基于第十轮 JUnit 实跑证据，非仅收集）

裁决口径：**V22/P42/E10 为待验证假设，未按字母判 PASS**；每项核对实际 nodeid、第十轮 JUnit 执行结果（PASS/SKIP/ERROR）、证据文件、剩余判据。凡引用用例 SKIP 或判据明列未闭者不核销。修正四行自动初裁（EM-model-matrix 一致性复核未闭→测试缺；kafka-acks-all 多副本 ISR→外部；backup-restore/600s 容量 SKIP→外部；metrics-events 五项全覆盖→可核销）。

**五桶终裁：已完整覆盖可核销 19 / 仍缺测试实现 40 / 仅缺外部环境 13 / 仍缺生产实现 1（CLI 远端 Reflection）/ 设计范围待裁定 1（CLI-TC-06 受限探测）= 74**。完整对照表：

| # | 模块 | Key | 类 | 实际 nodeid | 执行结果 | 证据位置 | 尚缺判据 | 五桶裁决 | 可否核销 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | core | CORE-TC-03/http-correlation | P | test_http_context | test_http_context=PASS | backend-full.xml | HTTP 并发关联、异常恢复见 test_http_context，尚缺 OpenTelemetry 父 Span 传播。 | 仍缺测试实现 | NO |
| 2 | core | CORE-TC-04/ST-27-watchdog-cache | V | test_watchdog_reconnect_preserves_modbus_read_plan | test_watchdog_reconnect_preserves_modbus_read_plan=PASS | backend-full.xml | test_watchdog_reconnect_preserves_modbus_read_plan 检查独立会话、静态读计划和点表代次。 | 已完整覆盖可核销 | YES |
| 3 | configuration_service | CFG-TC-01/bootstrap-validation | V | test_bootstrap_rejects_foreign_identity; test_bootstrap_rejects_alias_and_does_not_fallback_on_dns_failure | test_bootstrap_rejects_foreign_identity=PASS; test_bootstrap_rejects_alias_and_does_not_fallback_on_dns_failure=PASS | backend-full.xml | test_bootstrap_rejects_foreign_identity 与 test_bootstrap_rejects_alias_and_does_not_fallback_on_dns_failure 覆盖身份、地址和建连失败。 | 已完整覆盖可核销 | YES |
| 4 | configuration_service | CFG-TC-02/hash-recompute-and-views | V | test_snapshot_consistency | test_snapshot_consistency=PASS | backend-full.xml | test_snapshot_consistency 独立复算正式 View 全集，并在 DTO 组装后、Hash 计算前提交 WAL 写事务。 | 已完整覆盖可核销 | YES |
| 5 | configuration_service | CFG-TC-02/runtime-config-positive-dto | V | test_runtime_dtos_match_the_same_database_revision | test_runtime_dtos_match_the_same_database_revision=PASS | backend-full.xml | test_runtime_dtos_match_the_same_database_revision 逐类核对实际 gRPC、身份、分支及 Hash。 | 已完整覆盖可核销 | YES |
| 6 | configuration_service | CFG-TC-02/EM-model-matrix | V | test_energy_manager_assembly | test_energy_manager_assembly=PASS | backend-full.xml | test_energy_manager_assembly 新增圆域、风光模型、优化器权重和 PFR 边界。需复核与运行时一致性。（复核：需与运行时接受域一致性复核未闭） | 仍缺测试实现 | NO |
| 7 | configuration_service | CFG-TC-03/legacy-em-blob | V | test_mode_rejects_unknown_or_duplicate_wire_fields | test_mode_rejects_unknown_or_duplicate_wire_fields=PASS | backend-full.xml | test_mode_rejects_unknown_or_duplicate_wire_fields 覆盖未知字段和重复序列化。 | 仍缺测试实现 | NO |
| 8 | configuration_service | CFG-TC-03/ownership-alias-gap | P | — | — | — | 物理端点共享额度不可按 Topic 拆分。跨目标无可信映射的 hostname/IP 别名仍未识别。 | 仍缺测试实现 | NO |
| 9 | configuration_service | CFG-TC-04/restore-effect | V | test_xmod_tc_002_configuration_reload | test_xmod_tc_002_configuration_reload=PASS | backend-full.xml | test_xmod_tc_002_configuration_reload 对照 Restore 前后活动资源、Hash 和显式 Reload。 | 已完整覆盖可核销 | YES |
| 10 | collector | COL-TC-01/protocol-readback-reconcile | P | test_collector_hot_reload_real_protocol | test_collector_hot_reload_real_protocol=PASS | backend-full.xml | test_collector_hot_reload_real_protocol 独立读寄存器核对值、原始字节、身份、质量和时标，仍需对账 NATS SampleBatch。 | 仍缺测试实现 | NO |
| 11 | collector | COL-TC-02/reload-remaining-states | V | test_reload_four_states_are_reported_accurately | test_reload_four_states_are_reported_accurately=PASS | backend-full.xml | test_reload_four_states_are_reported_accurately[collector] 走正式 RPC 和受控配置源，实际 Modbus 会话切换另验。 | 已完整覆盖可核销 | YES |
| 12 | collector | COL-TC-02/common-rpc-surface | P | — | — | — | Common 查询和控制鉴权已有用例，仍需逐一执行专属十一项及核对副作用。 | 仍缺测试实现 | NO |
| 13 | collector | COL-TC-03/diagnose-egress | P | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent=PASS | backend-full.xml | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent 核对 NATS 分段和任务意图，设备读与编码及写计数待联测。 | 仍缺测试实现 | NO |
| 14 | collector | COL-TC-03/watch-egress | P | test_watch_first_frame_change_and_illegal_requests | test_watch_first_frame_change_and_illegal_requests=PASS | backend-full.xml | test_watch_first_frame_change_and_illegal_requests 已有强类型和取消，仍缺 Collector 慢消费 Gap。 | 仍缺测试实现 | NO |
| 15 | collector | COL-TC-03/metrics-egress | V | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent=PASS | backend-full.xml | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent 核对单位、窗口、游标快照及过滤条件绑定。 | 已完整覆盖可核销 | YES |
| 16 | collector | COL-TC-04/cold-start-not-ready | V | test_no_business_server_before_configuration | test_no_business_server_before_configuration=PASS | soak.xml | test_no_business_server_before_configuration[collector] 观察配置中断重试与取消，禁止提前建服。 | 已完整覆盖可核销 | YES |
| 17 | collector | COL-TC-04/sigterm-drain | E | — | — | — | SIGTERM 在途采集、NATS drain 和原生 I/O 须在独立进程注入并核对退出证据。 | 仅缺外部环境 | NO |
| 18 | collector | COL-TC-04/UR07-E01-E02 | P | — | — | — | 冷启动重试已补，仍需恢复后服务可用性和故障关闭记录。 | 仍缺测试实现 | NO |
| 19 | commander | CMD-TC-01/cold-start-not-ready | P | test_unavailable_startup | test_unavailable_startup=PASS | soak.xml | test_unavailable_startup 核对配置不可达，未确认控制权的运行态仍需验证。 | 仍缺测试实现 | NO |
| 20 | commander | CMD-TC-01/late-write | E | — | — | — | F-08 需独立 Gateway、DG、Commander 进程及迟到写真实对账。 | 仅缺外部环境 | NO |
| 21 | commander | CMD-TC-01/sigterm-native-io | E | — | — | — | SIGTERM 在途写须独立协议对端、进程与原生 I/O 退出证据。 | 仅缺外部环境 | NO |
| 22 | commander | CMD-TC-02/real-protocol-write-proof | E | — | — | — | 需以独立软件对端核对三协议写次数、顺序及重复请求零新增写。 | 仅缺外部环境 | NO |
| 23 | commander | CMD-TC-02/audit-jetstream-ack | V | test_commander_audit_replay_has_one_persisted_event | test_commander_audit_replay_has_one_persisted_event=PASS | soak.xml | test_commander_audit_replay_has_one_persisted_event 跨连接重投、独立读回及错误 PubAck 拒绝。 | 已完整覆盖可核销 | YES |
| 24 | commander | CMD-TC-02/writer-exclusion | E | — | — | — | 实例交替期间须证明旧写排除及单写者独占。 | 仅缺外部环境 | NO |
| 25 | commander | CMD-TC-03/query-rpc-surface | P | test_commander_query_pages_match_cli_without_command_submission | test_commander_query_pages_match_cli_without_command_submission=ERROR/BLOCKED | backend-full.xml | test_commander_query_pages_match_cli_without_command_submission 核对分页、可写点、修订，结果各态和工业写计数仍缺。 | 仍缺测试实现 | NO |
| 26 | commander | CMD-TC-04 | P | — | — | — | Common 四态已有受控配置源测试，仍缺真实点表切换、FIFO 竞争和旧命令解释。 | 仍缺测试实现 | NO |
| 27 | sink_service | SINK-TC-01/RE-02-gateway-real-g1 | P | test_sink_gateway_leases | test_sink_gateway_leases=PASS | backend-full.xml | test_sink_gateway_leases 使用正式 Sink 和 Gateway RPC 及受控监听器，独立 G1 进程仍需验证。 | 仍缺测试实现 | NO |
| 28 | sink_service | SINK-TC-01/update-variables-no-commander | V | test_sink_lease_partial_update_and_stale_generation | test_sink_lease_partial_update_and_stale_generation=PASS | backend-full.xml | test_sink_lease_partial_update_and_stale_generation 捕获误转发并核对写事件队列。 | 已完整覆盖可核销 | YES |
| 29 | sink_service | SINK-TC-01/redis-quality-coverage | P | test_redis_ttl | test_redis_ttl=PASS | backend-full.xml | test_redis_ttl 新增坏质量和不确定质量读回，仍缺非实时调度入口。 | 仍缺测试实现 | NO |
| 30 | sink_service | SINK-TC-02/jetstream-durable | P | — | — | — | 已有 Durable 重投与 ACK 及分片，完整 Engine 消费仍缺。 | 仍缺测试实现 | NO |
| 31 | sink_service | SINK-TC-02/kafka-acks-all | P | test_kafka_storage_commit | test_kafka_storage_commit=PASS | soak.xml | test_kafka_storage_commit 覆盖真实 KafkaOutput 确认，单副本不能证明多副本故障下 ISR 行为。（复核：单副本真实 ACK 在册；多副本 ISR 故障注入需多 broker 环境） | 仅缺外部环境 | NO |
| 32 | sink_service | SINK-TC-02/dlq-persist | V | test_dead_letter_survives_dedicated_broker_restart | test_dead_letter_survives_dedicated_broker_restart=PASS | backend-full.xml | test_dead_letter_survives_dedicated_broker_restart 独占容器重启后核对分片、摘要、源 ACK。 | 已完整覆盖可核销 | YES |
| 33 | sink_service | SINK-TC-02/consume-not-tdengine | V | test_kafka_storage_commit | test_kafka_storage_commit=PASS | soak.xml | test_kafka_storage_commit 暂停原生 DML，分别核对生产确认和消费位点。 | 已完整覆盖可核销 | YES |
| 34 | sink_service | SINK-TC-03/reload-states | P | — | — | — | Common 四态和活动 Hash 已登记，仍缺真实交付资源切换与旧代关闭。 | 仍缺测试实现 | NO |
| 35 | sink_service | SINK-TC-03/UR07-E01-E02 | P | test_unavailable_startup | test_unavailable_startup=PASS | soak.xml | test_unavailable_startup 核对无配置重试，未知交付重启后幂等恢复仍缺。 | 仍缺测试实现 | NO |
| 36 | sink_service | SINK-TC-03/watchdog-stop | P | — | — | — | Engine 调度停止有证据，Watchdog 周期内 STOP 持久性仍缺。 | 仍缺测试实现 | NO |
| 37 | storage_service | STO-TC-001-01/combined-chain | V | test_kafka_storage_commit | test_kafka_storage_commit=PASS | soak.xml | test_kafka_storage_commit 在 DML 前阻断，恢复后对账 Kafka 提交位点、SQL 行数及每行 500 个点。 | 已完整覆盖可核销 | YES |
| 38 | storage_service | STO-TC-002-01/cold-repin-readback | P | — | — | — | 离线恢复链可重读历史值，冷启动重 pin 仍需逐版本旧行对照。 | 仍缺测试实现 | NO |
| 39 | storage_service | STO-TC-003-01/kafka-ack-link | V | test_kafka_storage_commit | test_kafka_storage_commit=PASS | soak.xml | test_kafka_storage_commit 串联 KafkaOutput、KafkaStorageConsumer、WideIngestion 与 TDengine。 | 已完整覆盖可核销 | YES |
| 40 | storage_service | STO-TC-004-01/window-and-export-job | P | test_range_limit_and_farm_cursor_rejected_before_io | test_range_limit_and_farm_cursor_rejected_before_io=PASS | backend-full.xml | test_range_limit_and_farm_cursor_rejected_before_io 已补时间窗；导出受理、终态和失败清理仍缺。 | 仍缺测试实现 | NO |
| 41 | storage_service | STO-TC-004-01/sql-grpc-reconcile | E | — | — | — | 真实 SQL 与正式 gRPC 跨页、导出文件仍需按全字段和行序对账。 | 仅缺外部环境 | NO |
| 42 | storage_service | STO-TC-005-01/sql-reference | P | test_wide_aggregate | test_wide_aggregate=PASS | backend-full.xml | test_wide_aggregate 增补 SQLite 四种聚合独立参考和布尔拒绝，仍需 TDengine 高精度对账。 | 仍缺测试实现 | NO |
| 43 | storage_service | STO-TC-006-01/backup-restore | V | test_full_offline_recovery_chain_a_to_e; test_instance_ledger_backup | test_full_offline_recovery_chain_a_to_e=SKIP; test_instance_ledger_backup=PASS | backend-full.xml | test_full_offline_recovery_chain_a_to_e 和 test_instance_ledger_backup 已存在，须真实 taosdump、隔离卷与目标库。（复核：用例在册；执行需真实 taosdump/隔离卷/root 挂载（十轮 SKIP 实证）） | 仅缺外部环境 | NO |
| 44 | storage_service | STO-TC-006-01/recovery-time-baseline | P | — | — | — | 已记录重启到隔离及正确读回，仍缺故障注入至检测、完整离线恢复耗时。 | 仍缺测试实现 | NO |
| 45 | storage_service | STO-TC-007-01/p3-workload | P | test_formal_600s_capacity_30x500x10hz | test_formal_600s_capacity_30x500x10hz=SKIP | backend-full.xml | test_formal_600s_capacity_30x500x10hz 已有真实负载，须核对持续速率、积压与提交边界。（复核：600s 容量用例在册；执行需 TDengine 容量实例（十轮 SKIP 实证）） | 仅缺外部环境 | NO |
| 46 | storage_service | STO-TC-008-01/read-isolation | V | test_kafka_storage_commit | test_kafka_storage_commit=PASS | soak.xml | test_kafka_storage_commit 用相同设备及时标、不同场值独立读回，并拒绝跨场游标。 | 已完整覆盖可核销 | YES |
| 47 | storage_service | STO-TC-009-01/hash-resource-consistency | P | — | — | — | Common 四态及 restart 决策已有，真实资源与在途代际一致性仍缺。 | 仍缺测试实现 | NO |
| 48 | storage_service | STO-TC-010-01/recovery-time | V | test_commit_timeout_replay_restart_and_rebalance_recovery | test_commit_timeout_replay_restart_and_rebalance_recovery=PASS | backend-full.xml | test_commit_timeout_replay_restart_and_rebalance_recovery 增补真实 Broker 停止到后续位点提交计时。（复核：真实 Broker 停止→位点提交计时实测 PASS） | 已完整覆盖可核销 | YES |
| 49 | storage_service | STO-TC-011-01/performance-distribution | P | test_wide_active_query_metrics | test_wide_active_query_metrics=PASS | backend-full.xml | test_wide_active_query_metrics 增补排队取消和超时回收，仍缺真实分页、聚合、导出分位数。 | 仍缺测试实现 | NO |
| 50 | industrial_gateway | GW-TC-01/grpc-inbound-chain | P | test_sink_gateway_leases | test_sink_gateway_leases=PASS | backend-full.xml | test_sink_gateway_leases 覆盖 STOP 下租约和失效令牌及零写事件，尚缺并发读一致性证据。 | 仍缺测试实现 | NO |
| 51 | industrial_gateway | GW-TC-01/partial-update-rpc | V | test_sink_lease_partial_update_and_stale_generation | test_sink_lease_partial_update_and_stale_generation=PASS | backend-full.xml | test_sink_lease_partial_update_and_stale_generation 逐点错误保留成功项。 | 已完整覆盖可核销 | YES |
| 52 | industrial_gateway | GW-TC-02/protocol-to-commander-chain | E | — | — | — | 已有 Modbus 路由与写事件，仍须真实 Commander 提交和结果对账。 | 仅缺外部环境 | NO |
| 53 | industrial_gateway | GW-TC-02/fc15-16-per-point | P | test_repeated_multi_writes_emit_per_point_events | test_repeated_multi_writes_emit_per_point_events=PASS | backend-full.xml | test_repeated_multi_writes_emit_per_point_events 已有 FC15/16 同值重写，缺逐点非原子转发结果。 | 仍缺测试实现 | NO |
| 54 | industrial_gateway | GW-TC-03/reload-states | P | — | — | — | 已有 Common 四态，真实 Reload 后租约失效、未变 View 复用与旧事件不重发仍待验。 | 仍缺测试实现 | NO |
| 55 | industrial_gateway | GW-TC-03/process-watchdog | E | — | — | — | 独立进程重启、看门狗、配置连续变化下旧租约拒绝仍需实测。 | 仅缺外部环境 | NO |
| 56 | industrial_gateway | GW-TC-04/rpc-watch-diagnose | P | — | — | — | Common 查询和注入 RPC 已有，仍缺专属十项全覆盖、慢消费及诊断零写。 | 仍缺测试实现 | NO |
| 57 | data_generator | DG-TC-01/scale-workloads | P | test_fleet_model_keeps_inputs_local_across_steps | test_fleet_model_keeps_inputs_local_across_steps=PASS | backend-full.xml | test_fleet_model_keeps_inputs_local_across_steps 覆盖 30/100/300 台模型计算，未证明整链吞吐。 | 仍缺测试实现 | NO |
| 58 | data_generator | DG-TC-01/ack-not-consumption | E | — | — | — | Gateway ACK 与下游观测须按同一源序列分别记录，不接受中间 ACK 代替下游。 | 仅缺外部环境 | NO |
| 59 | data_generator | DG-TC-03/lifecycle-suite | P | — | — | — | Common 四态及启动失败已有，模型积分态、租约失效和 STOP 不复活仍缺。 | 仍缺测试实现 | NO |
| 60 | data_generator | DG-TC-04/watch-and-zero-side-effect | P | — | — | — | Common 首帧变化、取消、撤权已有，仍需慢客户端和诊断前后模型状态对照。 | 仍缺测试实现 | NO |
| 61 | energy_manager | EM-TC-01/pq-joint-feasibility | P | — | — | — | 已补 87→90 kW 余量重分配；现有联合校核不含独立输出平滑器，仍需整周期联验。 | 仍缺测试实现 | NO |
| 62 | energy_manager | EM-TC-01/fast-mode-limit | P | — | — | — | 已补 PFR 一分钟、十分钟变化量及同源重放；独立快速模式时延限值仍需实测。 | 仍缺测试实现 | NO |
| 63 | energy_manager | EM-TC-03/backpressure-gap-association | P | test_watch_revoke | test_watch_revoke=PASS | backend-full.xml | test_watch_revoke 增补周期、输入、中间量、P/Q、执行结果关联和 Gap，仍需完整运行时周期来源。 | 仍缺测试实现 | NO |
| 64 | energy_manager | EM-TC-04 | P | test_reload_preserves_active_generation_across_rejected_candidates | test_reload_preserves_active_generation_across_rejected_candidates=PASS | backend-full.xml | test_reload_preserves_active_generation_across_rejected_candidates 核对四态、旧配置与 Hash，仍需在途和滤波积分延续。 | 仍缺测试实现 | NO |
| 65 | cli | CLI-TC-01/safety-cancel-consistency | V | test_rpc_commands | test_rpc_commands=PASS | backend-full.xml | test_rpc_commands 增补鉴权失败零提交、Shell 一致性和中断后对端取消。 | 已完整覆盖可核销 | YES |
| 66 | cli | CLI-TC-02/real-container-lifecycle | E | — | — | — | 受管容器真实身份、DNS 换址、Restore 与活动配置隔离须在部署环境验证。 | 仅缺外部环境 | NO |
| 67 | cli | CLI-TC-03/remaining | P | — | — | — | 当前 CLI 只支持本地正式描述与能力声明，远端 Reflection 未实现，不能算通过。 | 仍缺生产实现 | NO |
| 68 | cli | CLI-TC-04/remaining | P | — | — | — | 已补真实 Commander 查询，仍需在授权软件环境联调单次提交与断线零重发。 | 仍缺测试实现 | NO |
| 69 | cli | CLI-TC-05/remaining | P | — | — | — | CLI Common 查询与 Common 直连四态分别已有，仍缺 CLI 跨模块九项及四态完整调用。 | 仍缺测试实现 | NO |
| 70 | cli | CLI-TC-06 | P | — | — | — | 缺受限探测入口和范围授权、越权零流量及取消验证。 | 设计范围待裁定 | NO |
| 71 | cli | CLI-TC-07/remaining | P | — | — | — | 已补中断后远端流清理，仍缺独立进程慢消费资源界限。 | 仍缺测试实现 | NO |
| 72 | contracts | COMMON-TC-01/metrics-events-semantics | V | test_metrics_absence_is_distinct_from_a_measured_zero_and_event_cursor | test_metrics_absence_is_distinct_from_a_measured_zero_and_event_cursor=PASS | backend-full.xml | test_metrics_absence_is_distinct_from_a_measured_zero_and_event_cursor 覆盖缺失、零值、单位、窗口及游标。（复核：缺失/零值/单位/窗口/游标全覆盖且 PASS） | 已完整覆盖可核销 | YES |
| 73 | contracts | COMMON-TC-01/diagnose-behavior | P | — | — | — | Collector 已补 NATS 分段，全部模块只读诊断副作用仍须分别举证。 | 仍缺测试实现 | NO |
| 74 | contracts | COMMON-TC-03/extended-watch-runtime | P | test_six_module_common_rpc; test_watch_revoke | test_six_module_common_rpc=PASS; test_watch_revoke=PASS | backend-full.xml | test_six_module_common_rpc 与 test_watch_revoke 已有超限和精确 Gap，扩展主题仍需逐模块核验。 | 仍缺测试实现 | NO |

## 3. 执行与门禁（第十轮 JUnit 复用 + 本轮增量）

- 增量验证组三项全绿（§1）；机械修复后 ruff check/format/mypy/import-linter 全绿。
- **backend release 门禁重跑**：九阶段 PASS（含双 Seed、e2e-matrix 17/17）；backend-full **failures: 0（无真失败确认）**，2704 passed / 38 errors（全 `BLOCKED: WIND_HUB_INT_MANIFEST…` fail-closed）/ 64 skip；GATE RESULT=FAIL 系 BLOCKED fail-closed 语义（skip/xfail/阻断不判 PASS），**非真失败**。
- 本轮按指令未重复无供给条件的 INT/D12 与长稳测试（预检缺项同十轮：taosdump/TDengine 实例六项/双 manifest）。

## 4. 总账（被测 SHA 69c5e96f7 = 6978cd7 + 机械格式）

```ini
SOURCE_SHA_VERIFIED = PASS        # 1 文件 +11 一致；机械修复独立提交重绑定
P2_ORPHAN_NODEIDS = PASS          # 3 孤儿正确归属，门禁逻辑未削弱
STATIC_CHECK = PASS               # 修复后 7/7
TC_LEDGER_PYTEST = PASS           # tc_nodeid/module_tc 两台账检查绿
COVERAGE_74 = RE_ADJUDICATED      # 可核销 19 / 测试缺 40 / 外部缺 13 / 生产缺 1 / 设计待裁 1
RELEASE_GATE = PASS_NO_REAL_FAILURE  # failures=0；FAIL 判决=BLOCKED 语义（38 INT/64 skip）
READY_FOR_MERGE = NO              # 74 中仍有 55 项未核销；PRODUCTION_READY 未 YES
READY_FOR_RELEASE = NO            # 门禁 BLOCKED 未清、外部供给缺
PRODUCTION_READY = NO
```

## 5. 移交与建议

- 仍缺生产实现 1：CLI 远端 Reflection（CLI-TC-03）——交回 ChatGPT 实现。
- 设计范围待裁定 1：CLI-TC-06 受限网络探测入口与范围授权——设计裁定。
- 仍缺测试实现 40：明细见表（每行含具体缺口），随各模块增量逐步闭合。
- 仅缺外部环境 13：授权隔离机供给 taosdump/TDengine 实例/多副本 Kafka/root 挂载/部署环境后重测。
- 代码合并建议：条件可并（P2 已闭、静态全绿、无真失败）；**合并由 ChatGPT 裁决**；发布/生产资格维持 NO。

## 6. 证据索引

`docs/audit/round11_retest_20261214_evidence/`：`00-meta/`（74 行终裁表 adjudication-final2.md）、`01-verify/`（三命令×2 轮）、`02-release-gate/`、`03-static/`。第十轮 JUnit 原件（regression/changed-tests/selectors/modules/backend-full 等）复用路径见表内证据列，归档于 `rq10-d9c92fab/`。
