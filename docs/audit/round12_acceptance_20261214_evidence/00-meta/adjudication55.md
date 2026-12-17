| # | 原始 Key | 实际 nodeid | 实跑结果/证据 | 满足全部判据 | 尚缺具体行为 | 可否核销 | 属性 |
|---|---|---|---|---|---|---|---|
| 1 | CORE-TC-03/http-correlation | — | — (—) | 是 | HTTP 并发关联和异常恢复已覆盖，父 Span 传播待 tracing 环境复测。（复核：父 Span 传播已由 test_http_traceparent_is_remote… 实测（锁定 tracing 依赖）） | YES | 测试实现 |
| 2 | CFG-TC-02/EM-model-matrix | test_energy_manager_assembly | test_energy_manager_assembly=PASS (20-key-1.xml) | 否 | test_energy_manager_assembly 新增圆域、风光模型、优化器权重和 PFR 边界。物理模型双向边界待复测，优化器和 PFR 仍需运行时对账。 | NO | 测试实现 |
| 3 | CFG-TC-03/legacy-em-blob | — | — (—) | 否 | 五类 BLOB 的旧文本、截断、未知字段拒绝及回滚后重装配待复测。 | NO | 测试实现 |
| 4 | CFG-TC-03/ownership-alias-gap | — | — (—) | 否 | 物理端点共享额度不可按 Topic 拆分。跨目标无可信映射的 hostname/IP 别名仍未识别。 | NO | 测试实现 |
| 5 | COL-TC-01/protocol-readback-reconcile | test_collector_hot_reload_real_protocol | test_collector_hot_reload_real_protocol=PASS (20-key-1.xml) | 否 | test_collector_hot_reload_real_protocol 独立读寄存器核对值、原始字节、身份、质量和时标，NATS SampleBatch 对账待复测。 | NO | 测试实现 |
| 6 | COL-TC-02/common-rpc-surface | — | — (—) | 否 | Common 查询和控制鉴权已有用例，仍需逐一执行专属十一项及核对副作用。 | NO | 测试实现 |
| 7 | COL-TC-03/diagnose-egress | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent=PASS (22-changed-tests.xml) | 否 | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent 核对 NATS 分段和任务意图，设备读与编码及写计数待联测。 | NO | 测试实现 |
| 8 | COL-TC-03/watch-egress | test_watch_first_frame_change_and_illegal_requests | test_watch_first_frame_change_and_illegal_requests=PASS (20-key-1.xml) | 否 | test_watch_first_frame_change_and_illegal_requests 已有强类型和取消，仍缺 Collector 慢消费 Gap。 | NO | 测试实现 |
| 9 | COL-TC-04/sigterm-drain | — | — (—) | 否 | SIGTERM 在途采集、NATS drain 和原生 I/O 须在独立进程注入并核对退出证据。 | NO | 环境供给 |
| 10 | COL-TC-04/UR07-E01-E02 | — | — (—) | 否 | 冷启动重试已补，仍需恢复后服务可用性和故障关闭记录。 | NO | 测试实现 |
| 11 | CMD-TC-01/cold-start-not-ready | test_unavailable_startup | test_unavailable_startup=PASS (31-modules-1.xml) | 否 | test_unavailable_startup 核对配置不可达，未确认控制权的运行态仍需验证。 | NO | 测试实现 |
| 12 | CMD-TC-01/late-write | — | — (—) | 否 | F-08 需独立 Gateway、DG、Commander 进程及迟到写真实对账。 | NO | 环境供给 |
| 13 | CMD-TC-01/sigterm-native-io | — | — (—) | 否 | SIGTERM 在途写须独立协议对端、进程与原生 I/O 退出证据。 | NO | 环境供给 |
| 14 | CMD-TC-02/real-protocol-write-proof | — | — (—) | 否 | 需以独立软件对端核对三协议写次数、顺序及重复请求零新增写。 | NO | 环境供给 |
| 15 | CMD-TC-02/writer-exclusion | — | — (—) | 否 | 实例交替期间须证明旧写排除及单写者独占。 | NO | 环境供给 |
| 16 | CMD-TC-03/query-rpc-surface | test_commander_query_pages_match_cli_without_command_submission | test_commander_query_pages_match_cli_without_command_submission=ERROR (31-modules-1.xml) | 否 | test_commander_query_pages_match_cli_without_command_submission 核对分页、可写点、修订，结果各态和工业写计数仍缺。 | NO | 测试实现 |
| 17 | CMD-TC-04 | — | — (—) | 否 | Common 四态已有受控配置源测试，仍缺真实点表切换、FIFO 竞争和旧命令解释。 | NO | 测试实现 |
| 18 | SINK-TC-01/RE-02-gateway-real-g1 | test_sink_gateway_leases | test_sink_gateway_leases=PASS (31-modules-1.xml) | 否 | test_sink_gateway_leases 使用正式 Sink 和 Gateway RPC 及受控监听器，独立 G1 进程仍需验证。 | NO | 测试实现 |
| 19 | SINK-TC-01/redis-quality-coverage | — | — (—) | 否 | 真实 NATS 非实时消息误投、Redis 零写和合法恢复待复测。 | NO | 测试实现 |
| 20 | SINK-TC-02/jetstream-durable | — | — (—) | 否 | 已有 Durable 重投与 ACK 及分片，完整 Engine 消费仍缺。 | NO | 测试实现 |
| 21 | SINK-TC-02/kafka-acks-all | test_kafka_storage_commit | test_kafka_storage_commit=PASS (11-kafka-storage.xml) | 否 | test_kafka_storage_commit 覆盖真实 KafkaOutput 确认，单副本不能证明多副本故障下 ISR 行为。 | NO | 环境供给 |
| 22 | SINK-TC-03/reload-states | — | — (—) | 否 | Common 四态和活动 Hash 已登记，仍缺真实交付资源切换与旧代关闭。 | NO | 测试实现 |
| 23 | SINK-TC-03/UR07-E01-E02 | test_unavailable_startup | test_unavailable_startup=PASS (31-modules-1.xml) | 否 | test_unavailable_startup 核对无配置重试，未知交付重启后幂等恢复仍缺。 | NO | 测试实现 |
| 24 | SINK-TC-03/watchdog-stop | — | — (—) | 否 | Engine 调度停止有证据，Watchdog 周期内 STOP 持久性仍缺。 | NO | 测试实现 |
| 25 | STO-TC-002-01/cold-repin-readback | — | — (—) | 否 | 离线恢复链可重读历史值，冷启动重 pin 仍需逐版本旧行对照。 | NO | 测试实现 |
| 26 | STO-TC-004-01/window-and-export-job | test_range_limit_and_farm_cursor_rejected_before_io | test_range_limit_and_farm_cursor_rejected_before_io=PASS (31-modules-1.xml) | 否 | test_range_limit_and_farm_cursor_rejected_before_io 已补时间窗；导出受理、终态和失败清理仍缺。 | NO | 测试实现 |
| 27 | STO-TC-004-01/sql-grpc-reconcile | — | — (—) | 否 | 真实 SQL 与正式 gRPC 跨页、导出文件仍需按全字段和行序对账。 | NO | 环境供给 |
| 28 | STO-TC-005-01/sql-reference | test_wide_aggregate | test_wide_aggregate=PASS (31-modules-1.xml) | 否 | test_wide_aggregate 增补 SQLite 四种聚合独立参考和布尔拒绝，仍需 TDengine 高精度对账。 | NO | 测试实现 |
| 29 | STO-TC-006-01/backup-restore | test_full_offline_recovery_chain_a_to_e; test_instance_ledger_backup | test_full_offline_recovery_chain_a_to_e=SKIP; test_instance_ledger_backup=PASS (22-changed-tests.xml, 30-selector-9.xml) | 否 | test_full_offline_recovery_chain_a_to_e 和 test_instance_ledger_backup 已存在，须真实 taosdump、隔离卷与目标库。 | NO | 环境供给 |
| 30 | STO-TC-006-01/recovery-time-baseline | — | — (—) | 否 | 已记录重启到隔离及正确读回，仍缺故障注入至检测、完整离线恢复耗时。 | NO | 测试实现 |
| 31 | STO-TC-007-01/p3-workload | test_formal_600s_capacity_30x500x10hz | test_formal_600s_capacity_30x500x10hz=SKIP (22-changed-tests.xml) | 否 | test_formal_600s_capacity_30x500x10hz 已有真实负载，须核对持续速率、积压与提交边界。 | NO | 环境供给 |
| 32 | STO-TC-009-01/hash-resource-consistency | — | — (—) | 否 | Common 四态及 restart 决策已有，真实资源与在途代际一致性仍缺。 | NO | 测试实现 |
| 33 | STO-TC-011-01/performance-distribution | test_wide_active_query_metrics | test_wide_active_query_metrics=PASS (31-modules-1.xml) | 否 | test_wide_active_query_metrics 增补排队取消和超时回收，仍缺真实分页、聚合、导出分位数。 | NO | 测试实现 |
| 34 | GW-TC-01/grpc-inbound-chain | test_sink_gateway_leases | test_sink_gateway_leases=PASS (31-modules-1.xml) | 否 | test_sink_gateway_leases 覆盖 STOP 下租约和失效令牌及零写事件，尚缺并发读一致性证据。 | NO | 测试实现 |
| 35 | GW-TC-02/protocol-to-commander-chain | — | — (—) | 否 | 已有 Modbus 路由与写事件，仍须真实 Commander 提交和结果对账。 | NO | 环境供给 |
| 36 | GW-TC-02/fc15-16-per-point | test_repeated_multi_writes_emit_per_point_events | test_repeated_multi_writes_emit_per_point_events=PASS (backend-full.xml) | 否 | test_repeated_multi_writes_emit_per_point_events 已有 FC15/16 同值重写，缺逐点非原子转发结果。 | NO | 测试实现 |
| 37 | GW-TC-03/reload-states | — | — (—) | 否 | 已有 Common 四态，真实 Reload 后租约失效、未变 View 复用与旧事件不重发仍待验。 | NO | 测试实现 |
| 38 | GW-TC-03/process-watchdog | — | — (—) | 否 | 独立进程重启、看门狗、配置连续变化下旧租约拒绝仍需实测。 | NO | 环境供给 |
| 39 | GW-TC-04/rpc-watch-diagnose | — | — (—) | 否 | Common 查询和注入 RPC 已有，仍缺专属十项全覆盖、慢消费及诊断零写。 | NO | 测试实现 |
| 40 | DG-TC-01/scale-workloads | test_fleet_model_keeps_inputs_local_across_steps | test_fleet_model_keeps_inputs_local_across_steps=PASS (22-changed-tests.xml) | 否 | test_fleet_model_keeps_inputs_local_across_steps 覆盖 30/100/300 台模型计算，未证明整链吞吐。 | NO | 测试实现 |
| 41 | DG-TC-01/ack-not-consumption | — | — (—) | 否 | Gateway ACK 与下游观测须按同一源序列分别记录，不接受中间 ACK 代替下游。 | NO | 环境供给 |
| 42 | DG-TC-03/lifecycle-suite | — | — (—) | 否 | Common 四态及启动失败已有，模型积分态、租约失效和 STOP 不复活仍缺。 | NO | 测试实现 |
| 43 | DG-TC-04/watch-and-zero-side-effect | — | — (—) | 否 | Common 首帧变化、取消、撤权已有，仍需慢客户端和诊断前后模型状态对照。 | NO | 测试实现 |
| 44 | EM-TC-01/pq-joint-feasibility | — | — (—) | 否 | 已补 87→90 kW 余量重分配；现有联合校核不含独立输出平滑器，仍需整周期联验。 | NO | 测试实现 |
| 45 | EM-TC-01/fast-mode-limit | — | — (—) | 否 | 已补 PFR 一分钟、十分钟变化量及同源重放；独立快速模式时延限值仍需实测。 | NO | 测试实现 |
| 46 | EM-TC-03/backpressure-gap-association | test_watch_revoke | test_watch_revoke=PASS (31-modules-1.xml) | 否 | test_watch_revoke 增补周期、输入、中间量、P/Q、执行结果关联和 Gap，仍需完整运行时周期来源。 | NO | 测试实现 |
| 47 | EM-TC-04 | test_reload_preserves_active_generation_across_rejected_candidates | test_reload_preserves_active_generation_across_rejected_candidates=PASS (31-modules-1.xml) | 否 | test_reload_preserves_active_generation_across_rejected_candidates 核对四态、旧配置与 Hash，仍需在途和滤波积分延续。 | NO | 测试实现 |
| 48 | CLI-TC-02/real-container-lifecycle | — | — (—) | 否 | 受管容器真实身份、DNS 换址、Restore 与活动配置隔离须在部署环境验证。 | NO | 环境供给 |
| 49 | CLI-TC-03/remaining | — | — (—) | 是 | 远端 Reflection 与本地回退已编码，待独立验证服务筛选、契约冲突及拒绝语义。（复核：服务筛选/契约冲突/拒绝语义/标准 DESCRIPTOR 对照均已测（v1+v1alpha）） | YES | 测试实现 |
| 50 | CLI-TC-04/remaining | — | — (—) | 否 | 已补真实 Commander 查询，仍需在授权软件环境联调单次提交与断线零重发。 | NO | 测试实现 |
| 51 | CLI-TC-05/remaining | — | — (—) | 否 | CLI 六模块四态和 DG 九项待独立复测，其他模块九项仍须逐一对账。 | NO | 测试实现 |
| 52 | CLI-TC-06 | — | — (—) | 否 | CLI v2_26 §10.2.6 要求受限探测，缺授权入口与越权零流量、取消验证。（复核：§10.2.6 冻结判据明确：缺受限探测授权入口（生产），越权零流量/取消验证（测试）随之缺） | NO | 生产实现 |
| 53 | CLI-TC-07/remaining | — | — (—) | 否 | 已补中断后远端流清理，仍缺独立进程慢消费资源界限。 | NO | 测试实现 |
| 54 | COMMON-TC-01/diagnose-behavior | — | — (—) | 否 | Collector 已补 NATS 分段，全部模块只读诊断副作用仍须分别举证。 | NO | 测试实现 |
| 55 | COMMON-TC-03/extended-watch-runtime | test_six_module_common_rpc; test_watch_revoke | test_six_module_common_rpc=PASS; test_watch_revoke=PASS (20-key-1.xml, 31-modules-1.xml) | 否 | test_six_module_common_rpc 与 test_watch_revoke 已有超限和精确 Gap，扩展主题仍需逐模块核验。 | NO | 测试实现 |
