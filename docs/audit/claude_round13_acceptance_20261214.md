# wind-hub 第十三轮集中独立审查与复测报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `b8795d4cb4f3025c8bf5041efda5cd18824513f3`（父 `f96f12dac…`、Tree `2b2c4177…` 核验一致；**10 文件 +696/-60** ✓；冻结设计/生产逻辑/门禁/覆盖台账/种子/历史证据零改动）
- **重绑定被测 SHA** `4f260af28c679eae6033514665afcbe6c417318d`（机械修复：E501 断言拆两行+ruff format，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；无 PR/合并/发布/强推/现场操作
- 证据：`docs/audit/round13_acceptance_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq13-b8795d4/`

## 1. 基础检查

| 项 | 结果 |
|---|---|
| SHA/Tree/父/10 文件 +696/-60 | 一致 |
| env / generate_rpc --check / 双 Seed | PASS / PASS / PASS |
| `ci_gate fast --part backend-static` | 首发红（E501+format）→机械修复后 **7/7 PASS**（mypy 398 文件、import-linter 23 契约） |
| `pytest tests --collect-only` | **3235** |
| 两套 TC 台账 pytest | **均 PASS** |
| **74 账目** | **74 = 21 已核销 + 53 OPEN** ✓；21 键逐项一致（19+CLI-TC-03+CORE-TC-03=十二轮建议两键）；无遗漏/偷换/拆并；新增 nodeid 正式归属全数在册（tc_nodeid PASS） |

## 2. 重点复测（变更集 122 passed 首发；重点 ×20 全绿）

| 面 | 结论 |
|---|---|
| **CLI 单端点诊断（TCP 授权）** | 隔离回环环境实测：授权名单、文件权限、符号链接、非法参数、越权**零连接**、拒绝、超时、资源释放全断言绿（test_network_commands 100 行）；新增授权方式与 v2_26 §10.2.6 一致；**CLI-TC-06 部分实现、未整体核销**（见 §4） |
| **CLI Watch** | 独立子进程（child.poll()）、真实管道背压有界（4≤sent<2048）、SIGINT→退出码 130、远端取消（Channel 关闭）、Gap 保真（lost_count=2 无伪数据）、断流零自动重订、显式恢复；子进程/线程/Channel/任务零残留断言 ✓ |
| **六模块 Common** | 真实 CLI 入口逐模块九项 RPC（registration_exposes_all_nine_common_rpcs+active_hash×6）；四态 Reload、活动 Hash、保旧代、鉴权拒、诊断副作用、慢消费收敛（无伪造丢帧：previous==len-1）、重新订阅 ✓ |
| **Collector** | 真实 Modbus 对端+NATS+SampleBatch：九断言逐点对账（寄存器/raw_payload_hex/值/质量/时标/身份）+写计数 0；专属 RPC 面（ListTasks/GetTask/ListPoints/GetPoint/ListDevices/GetDevice/GetPublishingStatus/Diagnose/Watch）在册；旧 revision 拒绝断言绿。注：Modbus 拒绝不顶替 IEC104 成功路径（分列） |
| **Gateway** | 正式 gRPC 租约（ClaimTargets/UpdateVariables）、并发读一致性（read==snapshot、write_events=0）、分页、逐点结果、过期令牌拒、四项越权拒零副作用；拒绝与授权成功路径分列裁决 ✓ |
| **Storage** | 正式 AsyncStorageTasks+SQLite MetadataStore：QUEUED/RUNNING/SUCCEEDED/FAILED、请求幂等（MetadataConflictError）、参数冲突、所有者隔离（owner_id="other"→None）、产物文件落盘、失败清理（artifact 空+目录空）、重开后记录持久 ✓ |

## 3. 回归与门禁

| 批次 | 结果 |
|---|---|
| 变更测试 8 文件 | **122 passed**（首发） |
| 重点 ×20（async/并发/进程/真实服务） | **20/20 全绿**（75 项/轮） |
| 相关模块 ×3 | 3× **1934 passed / 116 skipped / 0 真失败**（47 errors 全 INT manifest fail-closed） |
| **release 门禁** | 九阶段 PASS；backend-full **真实失败 0 / 环境阻断 38 / skip 64**（2733 passed）；GATE RESULT=FAIL=BLOCKED fail-closed 语义 |
| performance | **MEASURED/BLOCKED**（17 executed passed / 52 skip，无 SLA） |
| soak | **BLOCKED**（409 passed / 9 环境阻断） |
| 真实 INT/D12 | **BLOCKED**（供给缺；INT 14+47 / D12 2+47 fail-closed；未借历史/替身/中间 ACK） |

## 4. 53 项 OPEN 五类重裁（按源码+断言+JUnit 逐项，禁复制台账文本/正则自动裁决）

九个重点键逐一读取引用测试源码与断言后裁决（详见附表“已满足/尚缺判据”列）：**8 项建议核销**（legacy-em-blob 五类拒收回滚、protocol-readback 九断言对账、watch-egress 强类型/首帧/零伪 Gap/取消、redis-quality 误投零写+坏质量读回、window-and-export-job 全生命周期、grpc-inbound-chain 租约+并发读、CLI-TC-05 九项×四态、CLI-TC-07 子进程/SIGINT/Gap 保真/显式恢复）；**1 项仍缺测试**（COL-TC-03/diagnose-egress：零写已证，缺 Diagnose 四段证据断言）。CLI-TC-06 归 **C 缺生产编码**（部分实现：单端点授权已测；剩余=网段探测、UR05-E01~E03 与恢复全流程）。

**五类合计：A 可核销 8 / B 缺测试编码 31 / C 缺生产编码 1 / D 仅缺外部环境 13 / E 设计冲突 0 = 53**。完整逐项表见附表（每行含 Key/nodeid/执行结果/证据/已满足判据/尚缺判据/可否核销/责任归属）。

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

## 5. 总账（被测 SHA 4f260af28 = b8795d4 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
TC_NODEID_LEDGER = PASS
CLOSED_21_VERIFIED = PASS          # 74=21+53，21 键逐项一致
CLI_TCP_AUTHORIZATION = PASS       # 授权名单/权限/符号链接/越权零连接/拒绝/超时/回收
CLI_WATCH_PROCESS = PASS           # 子进程/背压/SIGINT/130/远端取消/Gap 保真/零重订/显式恢复/零残留
CLI_COMMON_NINE_RPC = PASS         # 九项×6 模块×四态×鉴权×慢消费零伪 Gap
COLLECTOR_RPC_DIAGNOSTICS = PASS_WITH_LIMITATIONS  # 寄存器对账/健康/点读/编码/零写/启停/旧 rev 拒；Diagnose 四段证据缺=B 项
GATEWAY_CONCURRENT_READ = PASS
STORAGE_EXPORT_LIFECYCLE = PASS
COVERAGE_REMAINING = 45_OPEN       # 53 中 8 项建议核销→有效 45（B31+C1+D13）
REAL_INT = BLOCKED
REAL_D12 = BLOCKED
RELEASE_GATE = FAIL_BLOCKED_SEMANTICS  # 真实失败 0；环境阻断 38；skip 64
PERFORMANCE = MEASURED/BLOCKED
SOAK = BLOCKED
READY_FOR_MERGE = NO
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

## 6. 移交（集中交回 ChatGPT）

- **B 缺测试编码 31 项**：含 COL-TC-03/diagnose-egress（Diagnose 四段证据断言）等，逐项见表。
- **C 缺生产编码 1 项**：CLI-TC-06 剩余（有限网段探测、UR05-E01~E03 异常与恢复全流程）。
- **D 仅缺外部环境 13 项**：taosdump/TDengine 实例/多副本 Kafka/root 挂载/部署容器/独立进程注入。
- 建议台账销项 8 项（A 类）。**合并由 ChatGPT 裁决**。

## 7. 证据索引

`docs/audit/round13_acceptance_20261214_evidence/`：`00-meta/`（53 行五类表）、`01-static/`、`02-key-areas/`、`03-regression/`、`04-gates/`。原始 JUnit/日志归档 `rq13-b8795d4/`。
