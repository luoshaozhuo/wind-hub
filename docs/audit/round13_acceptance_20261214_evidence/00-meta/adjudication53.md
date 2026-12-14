| # | 原始 Key | 准确 nodeid | 实际执行结果 | 证据位置 | 已满足判据 | 尚缺具体判据 | 可否核销 | 责任归属 |
|---|---|---|---|---|---|---|---|---|
| 1 | CFG-TC-02/EM-model-matrix | test_energy_manager_assembly | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_energy_manager_assembly 新增圆域、风光模型、优化器权重和 PFR 边界。物理模型双向边界已复测，优化器和 PFR 仍需运行时对账。 | NO | B. 缺测试编码 |
| 2 | CFG-TC-03/legacy-em-blob | test_legacy_blob_never_replaces_typed_snapshot | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | test_legacy_blob_never_replaces_typed_snapshot（参数化多类）：插入旧式 BLOB→ValueError(noncanonical/invalid typed) 拒收、assemble 期望快照=回滚原状；已实跑绿 | YES | A. 可核销 |
| 3 | CFG-TC-03/ownership-alias-gap | — | 无专属 nodeid | — | 维持十二轮 | 物理端点共享额度不可按 Topic 拆分。跨目标无可信映射的 hostname/IP 别名仍未识别。 | NO | B. 缺测试编码 |
| 4 | COL-TC-01/protocol-readback-reconcile | test_real_modbus_registers_match_nats_sample_batch | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | test_real_modbus_registers_match_nats_sample_batch 9 断言：寄存器/NATS 逐点对账、raw_payload_hex、值近似、质量/时标同源、Device/PointTable 身份、写计数=0 | YES | A. 可核销 |
| 5 | COL-TC-02/common-rpc-surface | test_real_modbus_registers_match_nats_sample_batch | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_real_modbus_registers_match_nats_sample_batch 十一项待复测，InterrogateDevice 在 Modbus 上仅验证拒绝。 | NO | B. 缺测试编码 |
| 6 | COL-TC-03/diagnose-egress | test_real_modbus_registers_match_nats_sample_batch | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | 零写与读回已证；缺 Diagnose RPC 分段证据（网络/协议/读取/发布四段）的行为断言 | NO | B. 缺测试编码 |
| 7 | COL-TC-03/watch-egress | test_watch_first_frame_change_and_illegal_requests; test_slow_status_reader_converges_without_fabricated_gap | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | test_watch_first_frame_change_and_illegal_requests + test_slow_status_reader_converges_without_fabricated_gap 13 断言：强类型/首帧/Gap 保真（previous==len-1 零伪造丢帧）/取消/慢消费收敛 | YES | A. 可核销 |
| 8 | COL-TC-04/sigterm-drain | — | 无专属 nodeid | — | 维持十二轮 | SIGTERM 在途采集、NATS drain 和原生 I/O 须在独立进程注入并核对退出证据。 | NO | D. 仅缺外部环境 |
| 9 | COL-TC-04/UR07-E01-E02 | — | 无专属 nodeid | — | 维持十二轮 | 冷启动重试已补，仍需恢复后服务可用性和故障关闭记录。 | NO | B. 缺测试编码 |
| 10 | CMD-TC-01/cold-start-not-ready | test_unavailable_startup | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_unavailable_startup 核对配置不可达，未确认控制权的运行态仍需验证。 | NO | B. 缺测试编码 |
| 11 | CMD-TC-01/late-write | — | 无专属 nodeid | — | 维持十二轮 | F-08 需独立 Gateway、DG、Commander 进程及迟到写真实对账。 | NO | D. 仅缺外部环境 |
| 12 | CMD-TC-01/sigterm-native-io | — | 无专属 nodeid | — | 维持十二轮 | SIGTERM 在途写须独立协议对端、进程与原生 I/O 退出证据。 | NO | D. 仅缺外部环境 |
| 13 | CMD-TC-02/real-protocol-write-proof | — | 无专属 nodeid | — | 维持十二轮 | 需以独立软件对端核对三协议写次数、顺序及重复请求零新增写。 | NO | D. 仅缺外部环境 |
| 14 | CMD-TC-02/writer-exclusion | — | 无专属 nodeid | — | 维持十二轮 | 实例交替期间须证明旧写排除及单写者独占。 | NO | D. 仅缺外部环境 |
| 15 | CMD-TC-03/query-rpc-surface | test_commander_query_pages_match_cli_without_command_submission | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_commander_query_pages_match_cli_without_command_submission 核对分页、可写点、修订，结果各态和工业写计数仍缺。 | NO | B. 缺测试编码 |
| 16 | CMD-TC-04 | — | 无专属 nodeid | — | 维持十二轮 | Common 四态已有受控配置源测试，仍缺真实点表切换、FIFO 竞争和旧命令解释。 | NO | B. 缺测试编码 |
| 17 | SINK-TC-01/RE-02-gateway-real-g1 | test_sink_gateway_leases | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_sink_gateway_leases 使用正式 Sink 和 Gateway RPC 及受控监听器，独立 G1 进程仍需验证。 | NO | B. 缺测试编码 |
| 18 | SINK-TC-01/redis-quality-coverage | test_realtime_batch_lands_in_real_redis_through_real_nats | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | test_realtime_batch_lands_in_real_redis_through_real_nats：误投批拒绝+零路由(routed_values_total=0)+零写(redis 无键)+合法消息恢复；坏/不确定质量读回由 test_redis_ttl[bad]/[uncertain] 覆盖 | YES | A. 可核销 |
| 19 | SINK-TC-02/jetstream-durable | — | 无专属 nodeid | — | 维持十二轮 | 已有 Durable 重投与 ACK 及分片，完整 Engine 消费仍缺。 | NO | B. 缺测试编码 |
| 20 | SINK-TC-02/kafka-acks-all | test_kafka_storage_commit | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_kafka_storage_commit 覆盖真实 KafkaOutput 确认，单副本不能证明多副本故障下 ISR 行为。 | NO | D. 仅缺外部环境 |
| 21 | SINK-TC-03/reload-states | — | 无专属 nodeid | — | 维持十二轮 | Common 四态和活动 Hash 已登记，仍缺真实交付资源切换与旧代关闭。 | NO | B. 缺测试编码 |
| 22 | SINK-TC-03/UR07-E01-E02 | test_unavailable_startup | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_unavailable_startup 核对无配置重试，未知交付重启后幂等恢复仍缺。 | NO | B. 缺测试编码 |
| 23 | SINK-TC-03/watchdog-stop | — | 无专属 nodeid | — | 维持十二轮 | Engine 调度停止有证据，Watchdog 周期内 STOP 持久性仍缺。 | NO | B. 缺测试编码 |
| 24 | STO-TC-002-01/cold-repin-readback | — | 无专属 nodeid | — | 维持十二轮 | 离线恢复链可重读历史值，冷启动重 pin 仍需逐版本旧行对照。 | NO | B. 缺测试编码 |
| 25 | STO-TC-004-01/window-and-export-job | test_range_limit_and_farm_cursor_rejected_before_io; test_export_job_durable_terminal_state_and_cleanup | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | test_range_limit_and_farm_cursor_rejected_before_io（时间窗）+ test_export_job_durable_terminal_state_and_cleanup 15 断言：QUEUED/RUNNING/SUCCEEDED/FAILED、幂等冲突拒绝、所有者隔离、失败清理、成功产物落盘 | YES | A. 可核销 |
| 26 | STO-TC-004-01/sql-grpc-reconcile | — | 无专属 nodeid | — | 维持十二轮 | 真实 SQL 与正式 gRPC 跨页、导出文件仍需按全字段和行序对账。 | NO | D. 仅缺外部环境 |
| 27 | STO-TC-005-01/sql-reference | test_wide_aggregate | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_wide_aggregate 增补 SQLite 四种聚合独立参考和布尔拒绝，仍需 TDengine 高精度对账。 | NO | B. 缺测试编码 |
| 28 | STO-TC-006-01/backup-restore | test_full_offline_recovery_chain_a_to_e; test_instance_ledger_backup | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_full_offline_recovery_chain_a_to_e 和 test_instance_ledger_backup 已存在，须真实 taosdump、隔离卷与目标库。 | NO | D. 仅缺外部环境 |
| 29 | STO-TC-006-01/recovery-time-baseline | — | 无专属 nodeid | — | 维持十二轮 | 已记录重启到隔离及正确读回，仍缺故障注入至检测、完整离线恢复耗时。 | NO | B. 缺测试编码 |
| 30 | STO-TC-007-01/p3-workload | test_formal_600s_capacity_30x500x10hz | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_formal_600s_capacity_30x500x10hz 已有真实负载，须核对持续速率、积压与提交边界。 | NO | D. 仅缺外部环境 |
| 31 | STO-TC-009-01/hash-resource-consistency | — | 无专属 nodeid | — | 维持十二轮 | Common 四态及 restart 决策已有，真实资源与在途代际一致性仍缺。 | NO | B. 缺测试编码 |
| 32 | STO-TC-011-01/performance-distribution | test_wide_active_query_metrics | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_wide_active_query_metrics 增补排队取消和超时回收，仍缺真实分页、聚合、导出分位数。 | NO | B. 缺测试编码 |
| 33 | GW-TC-01/grpc-inbound-chain | test_sink_gateway_leases | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | test_sink_gateway_leases：ClaimTargets/UpdateVariables 正式 gRPC、STOP 下租约、失效令牌拒、零写事件、读一致性快照断言（read==snapshot、write_events=0） | YES | A. 可核销 |
| 34 | GW-TC-02/protocol-to-commander-chain | — | 无专属 nodeid | — | 维持十二轮 | 已有 Modbus 路由与写事件，仍须真实 Commander 提交和结果对账。 | NO | D. 仅缺外部环境 |
| 35 | GW-TC-02/fc15-16-per-point | test_repeated_multi_writes_emit_per_point_events | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_repeated_multi_writes_emit_per_point_events 已有 FC15/16 同值重写，缺逐点非原子转发结果。 | NO | B. 缺测试编码 |
| 36 | GW-TC-03/reload-states | — | 无专属 nodeid | — | 维持十二轮 | 已有 Common 四态，真实 Reload 后租约失效、未变 View 复用与旧事件不重发仍待验。 | NO | B. 缺测试编码 |
| 37 | GW-TC-03/process-watchdog | — | 无专属 nodeid | — | 维持十二轮 | 独立进程重启、看门狗、配置连续变化下旧租约拒绝仍需实测。 | NO | D. 仅缺外部环境 |
| 38 | GW-TC-04/rpc-watch-diagnose | test_sink_lease_partial_update_and_stale_generation | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_sink_lease_partial_update_and_stale_generation 含四项拒绝路径，授权成功路径与诊断零写仍需核证。 | NO | B. 缺测试编码 |
| 39 | DG-TC-01/scale-workloads | test_fleet_model_keeps_inputs_local_across_steps | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_fleet_model_keeps_inputs_local_across_steps 覆盖 30/100/300 台模型计算，未证明整链吞吐。 | NO | B. 缺测试编码 |
| 40 | DG-TC-01/ack-not-consumption | — | 无专属 nodeid | — | 维持十二轮 | Gateway ACK 与下游观测须按同一源序列分别记录，不接受中间 ACK 代替下游。 | NO | D. 仅缺外部环境 |
| 41 | DG-TC-03/lifecycle-suite | — | 无专属 nodeid | — | 维持十二轮 | Common 四态及启动失败已有，模型积分态、租约失效和 STOP 不复活仍缺。 | NO | B. 缺测试编码 |
| 42 | DG-TC-04/watch-and-zero-side-effect | test_slow_status_reader_converges_without_fabricated_gap | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_slow_status_reader_converges_without_fabricated_gap 待核证，诊断前后模型状态仍需对照。 | NO | B. 缺测试编码 |
| 43 | EM-TC-01/pq-joint-feasibility | — | 无专属 nodeid | — | 维持十二轮 | 已补 87→90 kW 余量重分配；现有联合校核不含独立输出平滑器，仍需整周期联验。 | NO | B. 缺测试编码 |
| 44 | EM-TC-01/fast-mode-limit | — | 无专属 nodeid | — | 维持十二轮 | 已补 PFR 一分钟、十分钟变化量及同源重放；独立快速模式时延限值仍需实测。 | NO | B. 缺测试编码 |
| 45 | EM-TC-03/backpressure-gap-association | test_watch_revoke | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_watch_revoke 增补周期、输入、中间量、P/Q、执行结果关联和 Gap，仍需完整运行时周期来源。 | NO | B. 缺测试编码 |
| 46 | EM-TC-04 | test_reload_preserves_active_generation_across_rejected_candidates | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_reload_preserves_active_generation_across_rejected_candidates 核对四态、旧配置与 Hash，仍需在途和滤波积分延续。 | NO | B. 缺测试编码 |
| 47 | CLI-TC-02/real-container-lifecycle | — | 无专属 nodeid | — | 维持十二轮 | 受管容器真实身份、DNS 换址、Restore 与活动配置隔离须在部署环境验证。 | NO | D. 仅缺外部环境 |
| 48 | CLI-TC-04/remaining | — | 无专属 nodeid | — | 维持十二轮 | 已补真实 Commander 查询，仍需在授权软件环境联调单次提交与断线零重发。 | NO | B. 缺测试编码 |
| 49 | CLI-TC-05/remaining | test_cli_common_active_hash_and_authorized_reload | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | test_cli_common_active_hash_and_authorized_reload×6 模块+test_registration_exposes_all_nine_common_rpcs：真实 CLI 入口九项 RPC 逐模块、四态 Reload、活动 Hash、保旧代、鉴权拒 | YES | A. 可核销 |
| 50 | CLI-TC-06 | test_network_commands | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | 部分实现：单端点 TCP 授权名单/文件权限/符号链接/越权零连接已编码并测；§10.2.6 剩余=有限网段探测、UR05-E01~E03 异常与恢复全流程（生产+测试） | NO | C. 缺生产编码 |
| 51 | CLI-TC-07/remaining | test_watch_slow_cli_process_interrupt_and_explicit_recovery | 已实跑（本轮变更集/20 轮/模块轮绿） | junit/10-changed-tests.xml、20-key-*.xml | 见复核 | test_watch_slow_cli_process_interrupt_and_explicit_recovery 15 断言：独立子进程、管道背压有界(4≤sent<2048)、SIGINT→130、TOKEN 脱敏、远端取消、Gap lost_count 保真、断流零自动重订、显式恢复 | YES | A. 可核销 |
| 52 | COMMON-TC-01/diagnose-behavior | — | 无专属 nodeid | — | 维持十二轮 | Collector 已补 NATS 分段，全部模块只读诊断副作用仍须分别举证。 | NO | B. 缺测试编码 |
| 53 | COMMON-TC-03/extended-watch-runtime | test_six_module_common_rpc; test_watch_revoke | 部分实跑 | junit/10、20、21 系列 | 维持十二轮 | test_six_module_common_rpc 与 test_watch_revoke 已有超限和精确 Gap，扩展主题仍需逐模块核验。 | NO | B. 缺测试编码 |
