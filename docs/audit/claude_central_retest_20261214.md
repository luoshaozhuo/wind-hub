# wind-hub 第十轮集中独立审查与复测报告（20261214）

- 仓库 `luoshaozhuo/wind-hub`，分支 `fix/release-qualification-20261212`
- **目标 SHA** `d9c92fab51463135569c5b3bdbf89a312a24ad13`（父 `1dd8098bd…`、Tree `e0d8d44f…` 核验一致；36 文件 +1613/-157 ✓；工作区起始干净）
- **重绑定被测 SHA** `bbc9800d140432ee1d1b242324ac40c19ab8701a`（机械修复独立提交：ruff format/E501 显示宽度拆串/F811 解释性 noqa，14 文件 +217/-124，零语义变更；775 字面量 ast 值等价、74 行台账输出逐行一致后提交推送）
- **报告 SHA**（本报告提交）与证据：`docs/audit/central_retest_20261214_evidence/`（脱敏）+ 隔离目录 `/home/luosh/wind-hub-evidence/rq10-d9c92fab/`（每批命令/起止/退出码/首发与复测 JUnit/stdout/stderr 齐全）
- 环境：**wind-hub Conda Python 3.12.16**（miniconda312 根；PYTHONPATH=$PWD/src:$PWD）；禁项全守（无 PR/合并/发布/强推/现场/硬件/改时钟/生产凭据/共享资源清理）；未改生产逻辑/冻结设计/规范/环境脚本/门禁/台账/种子/历史证据（唯一测试侧改动=上述机械修复）

## 1. activate-env.sh 复核（子 shell 六项）

双根并存（miniconda312/miniconda3）✓；正常激活取 **miniconda312 wind-hub 3.12.16** ✓；重复 source 幂等 ✓；单根（仅 312）可用 ✓；单根错误版本（仅 3.11）明确拒绝（`Python 3.12.x Conda environment not found`）✓；根缺失同样拒绝 ✓；SessionStart 经 `CLAUDE_ENV_FILE` 登记且 settings.json 挂接 ✓。环境异常未阻塞任何可行测试（改用合规 3.12 根显式激活执行）。

## 2. 静态与基础检查（每条独立记录）

| 项 | 首发 | 机械修复后（bbc9800d1） |
|---|---|---|
| `dev.py env` / `generate_rpc --check` | PASS / PASS | — |
| `git diff --check 1dd8098bd HEAD` | 0 | 0 |
| `ci_gate fast --part backend-static` | **FAIL**（ruff 52：E501×49 显示宽度超宽/I001/F811×2；format 14 文件） | **PASS 7/7**（含双 Seed/ruff/format/mypy/import-linter） |
| `pytest tests --collect-only` | **3206** | 3206 |
| `pytest tests/scripts/ci/test_module_tc_ledger.py -q` | PASS | PASS |
| `tests/scripts/ci/test_module_tc_ledger.py`（脚本） | **EXIT=1=覆盖阻断**，74 OPEN | EXIT=1，74 行输出逐行一致 |
| `tests.support.qualification_preflight` | — | INPUT_CHECK=**BLOCKED**（taosdump/双 manifest/INT evidence 目录/TDengine 实例六项） |

注：`test_module_tc_ledger` 脚本非零=**覆盖阻断**，与 pytest 台账结构检查（`test_tc_nodeid_ledger`，见 §5 缺陷 1）分开报告。Ruff 口径实测=显示宽度（CJK=2 列）；台账长串经 tokenize 切分为隐式拼接，775 字符串字面量 ast 逐值等价、74 行台账内容 diff 零变化；F811 为 pytest 夹具注册导入与参数注入同名（带解释 noqa）。

## 3. 覆盖台账 74 行对照（V22/P42/E10）

父版 74 key 与本轮 74 key **完全同集**：无遗漏、无偷换、无拆分、无合并（仅父版 0/仅本轮 0）；74 条描述全数增强（补验证入口/缺口/责任/解除条件）。分类 **V=22**（存在针对性验证入口，22 项引用 nodeid 全部可收集=0 缺失）、**P=42**（部分缺口）、**E=10**（依赖隔离联测）。分类为待独立验证假设，未按字母判 PASS；V 项本轮多已在 §4 动态实测（引用 nodeid 明细见表）。74 项=待核实覆盖缺口，非 74 个生产缺陷。完整对照表：

| # | 模块 | Key | 类 | 本轮核对结论（已有用例/缺口/责任/解除条件） |
|---|---|---|---|---|
| 1 | core | CORE-TC-03/http-correlation | P | HTTP 并发关联、异常恢复见 test_http_context，尚缺 OpenTelemetry 父 Span 传播。 |
| 2 | core | CORE-TC-04/ST-27-watchdog-cache | V | test_watchdog_reconnect_preserves_modbus_read_plan 检查独立会话、静态读计划和点表代次。 |
| 3 | configuration_service | CFG-TC-01/bootstrap-validation | V | test_bootstrap_rejects_foreign_identity 与 test_bootstrap_rejects_alias_and_does_not_fallback_on_dns_failure 覆盖身份、地址和建连失败。 |
| 4 | configuration_service | CFG-TC-02/hash-recompute-and-views | V | test_snapshot_consistency 独立复算正式 View 全集，并在 DTO 组装后、Hash 计算前提交 WAL 写事务。 |
| 5 | configuration_service | CFG-TC-02/runtime-config-positive-dto | V | test_runtime_dtos_match_the_same_database_revision 逐类核对实际 gRPC、身份、分支及 Hash。 |
| 6 | configuration_service | CFG-TC-02/EM-model-matrix | V | test_energy_manager_assembly 新增圆域、风光模型、优化器权重和 PFR 边界。需复核与运行时一致性。 |
| 7 | configuration_service | CFG-TC-03/legacy-em-blob | V | test_mode_rejects_unknown_or_duplicate_wire_fields 覆盖未知字段和重复序列化。 |
| 8 | configuration_service | CFG-TC-03/ownership-alias-gap | P | 物理端点共享额度不可按 Topic 拆分。跨目标无可信映射的 hostname/IP 别名仍未识别。 |
| 9 | configuration_service | CFG-TC-04/restore-effect | V | test_xmod_tc_002_configuration_reload 对照 Restore 前后活动资源、Hash 和显式 Reload。 |
| 10 | collector | COL-TC-01/protocol-readback-reconcile | P | test_collector_hot_reload_real_protocol 独立读寄存器核对值、原始字节、身份、质量和时标，仍需对账 NATS SampleBatch。 |
| 11 | collector | COL-TC-02/reload-remaining-states | V | test_reload_four_states_are_reported_accurately[collector] 走正式 RPC 和受控配置源，实际 Modbus 会话切换另验。 |
| 12 | collector | COL-TC-02/common-rpc-surface | P | Common 查询和控制鉴权已有用例，仍需逐一执行专属十一项及核对副作用。 |
| 13 | collector | COL-TC-03/diagnose-egress | P | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent 核对 NATS 分段和任务意图，设备读与编码及写计数待联测。 |
| 14 | collector | COL-TC-03/watch-egress | P | test_watch_first_frame_change_and_illegal_requests 已有强类型和取消，仍缺 Collector 慢消费 Gap。 |
| 15 | collector | COL-TC-03/metrics-egress | V | test_telemetry_cursor_and_diagnosis_do_not_mutate_intent 核对单位、窗口、游标快照及过滤条件绑定。 |
| 16 | collector | COL-TC-04/cold-start-not-ready | V | test_no_business_server_before_configuration[collector] 观察配置中断重试与取消，禁止提前建服。 |
| 17 | collector | COL-TC-04/sigterm-drain | E | SIGTERM 在途采集、NATS drain 和原生 I/O 须在独立进程注入并核对退出证据。 |
| 18 | collector | COL-TC-04/UR07-E01-E02 | P | 冷启动重试已补，仍需恢复后服务可用性和故障关闭记录。 |
| 19 | commander | CMD-TC-01/cold-start-not-ready | P | test_unavailable_startup 核对配置不可达，未确认控制权的运行态仍需验证。 |
| 20 | commander | CMD-TC-01/late-write | E | F-08 需独立 Gateway、DG、Commander 进程及迟到写真实对账。 |
| 21 | commander | CMD-TC-01/sigterm-native-io | E | SIGTERM 在途写须独立协议对端、进程与原生 I/O 退出证据。 |
| 22 | commander | CMD-TC-02/real-protocol-write-proof | E | 需以独立软件对端核对三协议写次数、顺序及重复请求零新增写。 |
| 23 | commander | CMD-TC-02/audit-jetstream-ack | V | test_commander_audit_replay_has_one_persisted_event 跨连接重投、独立读回及错误 PubAck 拒绝。 |
| 24 | commander | CMD-TC-02/writer-exclusion | E | 实例交替期间须证明旧写排除及单写者独占。 |
| 25 | commander | CMD-TC-03/query-rpc-surface | P | test_commander_query_pages_match_cli_without_command_submission 核对分页、可写点、修订，结果各态和工业写计数仍缺。 |
| 26 | commander | CMD-TC-04 | P | Common 四态已有受控配置源测试，仍缺真实点表切换、FIFO 竞争和旧命令解释。 |
| 27 | sink_service | SINK-TC-01/RE-02-gateway-real-g1 | P | test_sink_gateway_leases 使用正式 Sink 和 Gateway RPC 及受控监听器，独立 G1 进程仍需验证。 |
| 28 | sink_service | SINK-TC-01/update-variables-no-commander | V | test_sink_lease_partial_update_and_stale_generation 捕获误转发并核对写事件队列。 |
| 29 | sink_service | SINK-TC-01/redis-quality-coverage | P | test_redis_ttl 新增坏质量和不确定质量读回，仍缺非实时调度入口。 |
| 30 | sink_service | SINK-TC-02/jetstream-durable | P | 已有 Durable 重投与 ACK 及分片，完整 Engine 消费仍缺。 |
| 31 | sink_service | SINK-TC-02/kafka-acks-all | P | test_kafka_storage_commit 覆盖真实 KafkaOutput 确认，单副本不能证明多副本故障下 ISR 行为。 |
| 32 | sink_service | SINK-TC-02/dlq-persist | V | test_dead_letter_survives_dedicated_broker_restart 独占容器重启后核对分片、摘要、源 ACK。 |
| 33 | sink_service | SINK-TC-02/consume-not-tdengine | V | test_kafka_storage_commit 暂停原生 DML，分别核对生产确认和消费位点。 |
| 34 | sink_service | SINK-TC-03/reload-states | P | Common 四态和活动 Hash 已登记，仍缺真实交付资源切换与旧代关闭。 |
| 35 | sink_service | SINK-TC-03/UR07-E01-E02 | P | test_unavailable_startup 核对无配置重试，未知交付重启后幂等恢复仍缺。 |
| 36 | sink_service | SINK-TC-03/watchdog-stop | P | Engine 调度停止有证据，Watchdog 周期内 STOP 持久性仍缺。 |
| 37 | storage_service | STO-TC-001-01/combined-chain | V | test_kafka_storage_commit 在 DML 前阻断，恢复后对账 Kafka 提交位点、SQL 行数及每行 500 个点。 |
| 38 | storage_service | STO-TC-002-01/cold-repin-readback | P | 离线恢复链可重读历史值，冷启动重 pin 仍需逐版本旧行对照。 |
| 39 | storage_service | STO-TC-003-01/kafka-ack-link | V | test_kafka_storage_commit 串联 KafkaOutput、KafkaStorageConsumer、WideIngestion 与 TDengine。 |
| 40 | storage_service | STO-TC-004-01/window-and-export-job | P | test_range_limit_and_farm_cursor_rejected_before_io 已补时间窗；导出受理、终态和失败清理仍缺。 |
| 41 | storage_service | STO-TC-004-01/sql-grpc-reconcile | E | 真实 SQL 与正式 gRPC 跨页、导出文件仍需按全字段和行序对账。 |
| 42 | storage_service | STO-TC-005-01/sql-reference | P | test_wide_aggregate 增补 SQLite 四种聚合独立参考和布尔拒绝，仍需 TDengine 高精度对账。 |
| 43 | storage_service | STO-TC-006-01/backup-restore | V | test_full_offline_recovery_chain_a_to_e 和 test_instance_ledger_backup 已存在，须真实 taosdump、隔离卷与目标库。 |
| 44 | storage_service | STO-TC-006-01/recovery-time-baseline | P | 已记录重启到隔离及正确读回，仍缺故障注入至检测、完整离线恢复耗时。 |
| 45 | storage_service | STO-TC-007-01/p3-workload | P | test_formal_600s_capacity_30x500x10hz 已有真实负载，须核对持续速率、积压与提交边界。 |
| 46 | storage_service | STO-TC-008-01/read-isolation | V | test_kafka_storage_commit 用相同设备及时标、不同场值独立读回，并拒绝跨场游标。 |
| 47 | storage_service | STO-TC-009-01/hash-resource-consistency | P | Common 四态及 restart 决策已有，真实资源与在途代际一致性仍缺。 |
| 48 | storage_service | STO-TC-010-01/recovery-time | V | test_commit_timeout_replay_restart_and_rebalance_recovery 增补真实 Broker 停止到后续位点提交计时。 |
| 49 | storage_service | STO-TC-011-01/performance-distribution | P | test_wide_active_query_metrics 增补排队取消和超时回收，仍缺真实分页、聚合、导出分位数。 |
| 50 | industrial_gateway | GW-TC-01/grpc-inbound-chain | P | test_sink_gateway_leases 覆盖 STOP 下租约和失效令牌及零写事件，尚缺并发读一致性证据。 |
| 51 | industrial_gateway | GW-TC-01/partial-update-rpc | V | test_sink_lease_partial_update_and_stale_generation 逐点错误保留成功项。 |
| 52 | industrial_gateway | GW-TC-02/protocol-to-commander-chain | E | 已有 Modbus 路由与写事件，仍须真实 Commander 提交和结果对账。 |
| 53 | industrial_gateway | GW-TC-02/fc15-16-per-point | P | test_repeated_multi_writes_emit_per_point_events 已有 FC15/16 同值重写，缺逐点非原子转发结果。 |
| 54 | industrial_gateway | GW-TC-03/reload-states | P | 已有 Common 四态，真实 Reload 后租约失效、未变 View 复用与旧事件不重发仍待验。 |
| 55 | industrial_gateway | GW-TC-03/process-watchdog | E | 独立进程重启、看门狗、配置连续变化下旧租约拒绝仍需实测。 |
| 56 | industrial_gateway | GW-TC-04/rpc-watch-diagnose | P | Common 查询和注入 RPC 已有，仍缺专属十项全覆盖、慢消费及诊断零写。 |
| 57 | data_generator | DG-TC-01/scale-workloads | P | test_fleet_model_keeps_inputs_local_across_steps 覆盖 30/100/300 台模型计算，未证明整链吞吐。 |
| 58 | data_generator | DG-TC-01/ack-not-consumption | E | Gateway ACK 与下游观测须按同一源序列分别记录，不接受中间 ACK 代替下游。 |
| 59 | data_generator | DG-TC-03/lifecycle-suite | P | Common 四态及启动失败已有，模型积分态、租约失效和 STOP 不复活仍缺。 |
| 60 | data_generator | DG-TC-04/watch-and-zero-side-effect | P | Common 首帧变化、取消、撤权已有，仍需慢客户端和诊断前后模型状态对照。 |
| 61 | energy_manager | EM-TC-01/pq-joint-feasibility | P | 已补 87→90 kW 余量重分配；现有联合校核不含独立输出平滑器，仍需整周期联验。 |
| 62 | energy_manager | EM-TC-01/fast-mode-limit | P | 已补 PFR 一分钟、十分钟变化量及同源重放；独立快速模式时延限值仍需实测。 |
| 63 | energy_manager | EM-TC-03/backpressure-gap-association | P | test_watch_revoke 增补周期、输入、中间量、P/Q、执行结果关联和 Gap，仍需完整运行时周期来源。 |
| 64 | energy_manager | EM-TC-04 | P | test_reload_preserves_active_generation_across_rejected_candidates 核对四态、旧配置与 Hash，仍需在途和滤波积分延续。 |
| 65 | cli | CLI-TC-01/safety-cancel-consistency | V | test_rpc_commands 增补鉴权失败零提交、Shell 一致性和中断后对端取消。 |
| 66 | cli | CLI-TC-02/real-container-lifecycle | E | 受管容器真实身份、DNS 换址、Restore 与活动配置隔离须在部署环境验证。 |
| 67 | cli | CLI-TC-03/remaining | P | 当前 CLI 只支持本地正式描述与能力声明，远端 Reflection 未实现，不能算通过。 |
| 68 | cli | CLI-TC-04/remaining | P | 已补真实 Commander 查询，仍需在授权软件环境联调单次提交与断线零重发。 |
| 69 | cli | CLI-TC-05/remaining | P | CLI Common 查询与 Common 直连四态分别已有，仍缺 CLI 跨模块九项及四态完整调用。 |
| 70 | cli | CLI-TC-06 | P | 缺受限探测入口和范围授权、越权零流量及取消验证。 |
| 71 | cli | CLI-TC-07/remaining | P | 已补中断后远端流清理，仍缺独立进程慢消费资源界限。 |
| 72 | contracts | COMMON-TC-01/metrics-events-semantics | V | test_metrics_absence_is_distinct_from_a_measured_zero_and_event_cursor 覆盖缺失、零值、单位、窗口及游标。 |
| 73 | contracts | COMMON-TC-01/diagnose-behavior | P | Collector 已补 NATS 分段，全部模块只读诊断副作用仍须分别举证。 |
| 74 | contracts | COMMON-TC-03/extended-watch-runtime | P | test_six_module_common_rpc 与 test_watch_revoke 已有超限和精确 Gap，扩展主题仍需逐模块核验。 |

## 4. 增量测试与集中执行（E=隔离证据目录，首发保全）

| 批次 | 结果 | 退出码 |
|---|---|---|
| 跨模块四用例**分别**执行：test_sink_gateway_leases / test_kafka_storage_commit / configuration_runtime/test_unavailable_startup / test_xmod_tc_002_configuration_reload | **1/1/6/2 = 10 passed 全绿**（未因他项缺 manifest 整体跳过） | 0×4 |
| 变更测试文件全集（31 文件批） | **329 passed / 6 skipped（NOT_RUN：/etc/hosts mount --bind 需 root，隔离挂载不可用）/ 28 errors（全 `BLOCKED: WIND_HUB_INT_MANIFEST…` fail-closed）** | 1 |
| 选择器 ×20 独立进程（上轮七选择器+新 wal_frames/pfr_/流取消/xmod_tc_002/Gateway leases，21 项/轮） | **20/20 全绿** | 0×20 |
| 相关模块 ×3（energy_manager/configuration_service/cross_module/commander/storage-queries） | 3× **546 passed / 47 errors（INT manifest）/ 0 failed** | 1×3 |
| 真实 NATS `test_fixed_window_metrics_message_is_delivered_over_real_nats` ×30 | **30/30 全绿**（`next_msg(timeout=20)` 未放宽、SUB/flush/连接清理随轮核对、未动系统时钟；上轮 flake 本轮未复现） | 0×30 |
| release --part backend --evidence-dir | 九阶段 PASS（含双 Seed、e2e-matrix 17/17）；backend-full **FAIL：1 failed（台账结构，见 §5）** / 2703 passed / 38 errors（INT manifest）/ 64 skip | 1 |
| performance --output | **MEASURED/BLOCKED**（17 executed passed，52 skip，无 SLA） | 1 |
| soak --output | **BLOCKED**（409 passed，9 errors INT manifest，0 真失败） | 1 |
| tests/cross_module（INT） | **14 passed / 47 errors**（无 manifest 用例较上轮 6→14 增加 ✓；有副作用工况未触发） | 1 |
| tests/e2e（D12） | **2 passed / 47 errors**（D12 manifest fail-closed） | 1 |

重点项动态实测：EM 配置装配/快照一致性/域与 Watch 撤销、PFR 限幅同源重放（`test_pfr_replay_uses_original_input_and_both_time_windows`，1/10 分钟边界与跨事件重置在册）、Configuration 哈希/引导身份/无回退/Restore 后仅显式 Reload 切换、WAL 帧备份（wal_frames）×20、流取消双用例（watch slot/query slot）×20、Gateway 租约×20、真实 JetStream PubAck/错误 Stream 拒绝、Redis 坏质量/过期（Redis TTL 新用例含 [bad]/[uncertain]）、DLQ 分片重投、真实 Modbus 逐点读回与 Watchdog 读计划保持、Collector 指标翻页、Kafka→Storage 提交顺序（`test_kafka_storage_commit` 1 passed）。**TDengine 宽表全链（KafkaOutput→WideIngestion→TDengine→600s 容量/离线恢复 A-E/实例账本/真实 Kafka 重启）**依赖 taosdump+TDengine 实例授权（预检缺项）→ **BLOCKED**，未以单项替代全链；单副本证据不证 ISR 故障已记录。

## 5. 缺陷与移交（集中交回 ChatGPT）

| # | 级别 | 类型 | 内容与最小复现 | 影响/解除 |
|---|---|---|---|---|
| 1 | P2 | **测试/台账结构缺陷（新增）** | `tests/scripts/ci/test_tc_nodeid_ledger.py::test_every_formal_test_belongs_to_a_claimed_tc` FAIL：3 个新 nodeid 未登记 TC 台账——`test_common_real.py::test_commander_query_pages_match_cli_without_command_submission`、`test_redis_ttl.py::test_redis_preserves_non_good_quality[bad]`、`[uncertain]`；复现：`python -m pytest tests/scripts/ci/test_tc_nodeid_ledger.py` | backend-full 因此判 FAIL；需补台账登记（**禁自行改台账**） |
| 2 | P3 | 静态债（已由本轮机械修复闭合） | 52 条 ruff（E501 显示宽度/I001/F811×2）+14 文件 format | bbc9800d1 已修；建议 ChatGPT 复核拆串与 noqa |
| 3 | 记录 | 环境工具债 | `activate-env.sh` 双根逻辑本轮改由仓库更新（312 优先）✓；TDengine 实例/taosdump/双 manifest 供给仍缺 | 授权隔离机集中供给后重跑预检 |
| 4 | 历史 | NATS flake | 上轮 1/3 超时；本轮重写用例后 30/30 绿 | NATS_FLAKY 本轮 PASS，历史留档 |

未测项（审查不代替实测）：TDengine 宽表全链与 600s 容量/恢复 A-E、真实 INT/D12 全链（无 manifest/许可）、F-08 全链多源关联中断、真实进程崩溃恢复（vs 进程内重建）、受限网络探测（CLI-TC-06）。

## 6. 总账（被测 SHA bbc9800d1 = d9c92fab5 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS       # d9c92fab5 基线一致；机械修复独立提交重绑定 bbc9800d1
STATIC_CHECK = PASS              # 修复后 7/7；修复前红=机械债（首发留档）
NATS_FLAKY = PASS                # 30/30（20s 限制未放宽）；上轮 flake 留档
EM_CONFIGURATION = PASS          # 装配/快照/域/Watch/PFR 重放动态实测绿
PFR_REPLAY = PASS                # 同源重放/双时间窗/事件边界（20 轮+模块 3 轮绿）
COVERAGE_74 = PASS_WITH_FINDINGS # 74=74 同键、V22/P42/E10、V nodeid 全可收集；新增 3 孤儿 nodeid=缺陷 1
REAL_INT = BLOCKED               # manifest/供给/许可缺；14 无 manifest 用例绿不顶替
REAL_D12 = BLOCKED
F08 = PASS_WITH_LIMITATIONS      # 定向（kill_during_gateway 等）20 轮绿；全链缺 INT 世界
ADS_SOFTWARE = PASS              # independent_process_wire ×20 绿
RELEASE_GATE = FAIL              # 1 真失败=台账结构缺陷 1；其余 2703 绿/0 误判
PERFORMANCE = MEASURED/BLOCKED
SOAK = BLOCKED
READY_FOR_MERGE = NO
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

## 7. 三项建议（合并由 ChatGPT 裁决）

- **代码合并**：条件建议——增量（能量配置/PFR/跨模块用例）动态实测全绿、机械修复后静态全绿；**先补缺陷 1 的 3 条台账登记**再并。
- **发布资格**：NO（release 门禁 1 真失败、perf/soak BLOCKED、供给缺）。
- **生产资格**：NO（真实 INT/D12 未闭环、TDengine 全链与 F-08 全链未测）。

## 8. 证据索引

`docs/audit/central_retest_20261214_evidence/`：`00-meta/`（含 74 行对照表 table74.md 与台账全文）、`01-activate-env/`、`02-static/`（含机械修复前后对照）、`03-cross-module/`、`04-changed-tests/`、`05-repeats/`（20 轮+3 轮+NATS 30 轮）、`06-gates/`、`07-int-d12/`、`08-preflight/`。原始 JUnit 与逐批 meta 留存隔离目录 `rq10-d9c92fab/`。
