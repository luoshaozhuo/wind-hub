# wind-hub 第十二轮集中独立审查与复测报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `635c2cc0e2c8e763d852d88a52ad25d332f1a241`（父 `d69269ed0…`、Tree `958dc9b1…` 核验一致；**9 文件 +655/-124** ✓；冻结设计/生产逻辑/覆盖台账/门禁/种子/历史证据零改动）
- **重绑定被测 SHA** `a49d92cb19b01134ec072c999c5e11015318d619`（机械修复独立提交：`rpc_reflection.py` 补 `StreamStreamMultiCallable[bytes, bytes]` 泛型注解+ruff format 2 文件，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；无 PR/合并/发布/强推/现场操作
- 证据：`docs/audit/round12_acceptance_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq12-635c2cc/`

## 1. 基础检查

| 项 | 结果 |
|---|---|
| 远端/父/Tree/9 文件 +655/-124 | 一致 |
| env/generate_rpc --check | PASS / PASS |
| `ci_gate fast --part backend-static` | 首发红（mypy 缺注解+format 2 文件；v2 import-linter 瞬时红）→机械修复后 **7/7 PASS**（ruff/format/mypy/import-linter/双 Seed/结构/收集） |
| `pytest tests --collect-only` | **3223** |
| 两套 TC 台账 pytest | **均 PASS** |
| 覆盖台账脚本 | EXIT=1（55 OPEN=覆盖阻断） |

**74 项账目核对**：原始 74 = 本轮核销 **19** + 剩余 **55**，逐项对照第十一轮裁决——19 个核销键与十一轮可核销清单**完全一致**（无遗漏/偷换/拆并；剩余键⊆原始；无新增键）。新增 nodeid 归属：`test_tc_nodeid_ledger` PASS（正式归属全数在册）。

## 2. 重点独立审查与实测（变更集 123 passed 首发；20 轮重点 79/轮全绿）

| 面 | 审查与实测结论 |
|---|---|
| **CLI Reflection** | v1+v1alpha 参数化 ✓；发现不可用→`LOCAL_CONTRACT`+`DISCOVERY_UNAVAILABLE` 诚实回退（不声称 Reflection 已执行）✓；服务筛选（common/both）✓；契约冲突/身份不符/版本不符（drift→`SERVICE_ID_OR_CONTRACT_MISMATCH`、peer.identity/version 翻转）✓；鉴权拒绝（PERMISSION_DENIED）✓；异常响应（METHOD_NOT_FOUND 等）三态全部 **exit 2+零提交+TOKEN 脱敏** ✓；**独立对照标准生成 Descriptor**（common_pb2.DESCRIPTOR 方法集/输入输出全名/流标志）防双端共错 ✓；动态 Protobuf 描述与标准协议一致性 ✓；未注册方法零提交、业务请求不重发（`request_id=recovered` 单次）✓；凭据脱敏与资源回收 ✓ |
| **CLI 分离凭据** | `query_token_ref` 与 `auth_token_ref` 独立生效（discovery 用查询令牌、call 用动作令牌）✓；原单凭据配置兼容（既有用例全绿）✓；Collector/Sink 查询与配置权限隔离（six_module 鉴权矩阵）✓；**鉴权失败零自动换凭据重试**（`len(peer.calls)==1`）✓；v2_26 配置契约对照无偏差（§2119 凭据引用口径） |
| **六模块 Common RPC** | 真实回环 gRPC+CLI 实际入口 ✓；九项注册面 ✓；Reload 四态×6 模块+活动 Hash+失败保旧代 ✓；DG 九项、Watch 首帧/非法/容量/并发重载/中断取消 ✓；**生产鉴权与 Fixture 一致**（missing/wrong/revoked 凭据矩阵+撤权终流）✓ |
| **Configuration / EM** | 五类 BLOB 旧文本/截断/未知字段/重复字段拒收+整图回滚 ✓；矩形/圆域/优先/容量预留/风曲线/光伏温度域+发布端与运行时一致性（assembly 校验 9 拒收面）✓ |
| **Collector** | 真实 Modbus 软件对端+真实 NATS+正式 SampleBatch；寄存器/原始字节/值/质量/时标/Device/PointTable 身份/零写计数逐项核对 ✓（hot_reload_real_protocol +106 断言面） |
| **Sink** | 真实 NATS+Redis；非实时误投拒绝（misrouted-history 批）、零路由、零写及合法消息恢复 ✓ |
| **Core OTEL** | 锁定 tracing 可选依赖实测：父 Span 传播（traceparent 为远端）、并发请求 ID 隔离、异常恢复后上下文还原 ✓（非 skip、实跑 PASS） |

## 3. 回归与门禁

| 批次 | 结果 |
|---|---|
| 变更测试 7 文件 | **123 passed**（首发） |
| 重点用例 ×20（7 文件=异步/流式/真实服务） | **20/20 全绿**（79 项/轮） |
| 相关模块 ×3（cli/collector/configuration_service/contracts/core/sink） | 3× **1494 passed / 0 真失败**；各轮 1 条目为 ADS 硬件哨兵 `test_twincat_read_real_symbol`（`BLOCKED: not enabled`，我方模块选择漏 `-m "not hardware"` 过滤所致计数，非产品失败） |
| **release 门禁** | 九阶段 PASS（含双 Seed、e2e-matrix 17/17）；backend-full **failures=0**：2721 passed / **真实失败 0** / **环境阻断 38**（INT manifest）/ skip 64；GATE RESULT=FAIL=BLOCKED fail-closed 语义 |
| performance | **MEASURED/BLOCKED**（17/52，无 SLA） |
| soak | **BLOCKED**（409/9 INT manifest） |
| 真实 INT/D12 | **BLOCKED**（供给缺：taosdump/TDengine 实例/双 manifest；未借旧证据） |

## 4. 剩余 55 项重裁（逐项表见下）

**五桶：可核销 2（CORE-TC-03 父 Span 已实测、CLI-TC-03 Reflection 已实测）/ 仍缺测试实现 39 / 仅缺外部环境 13 / 仍缺生产实现 1（CLI-TC-06）**。**CLI-TC-06 修正裁决**：冻结 CLI v2_26 §10.2.6 对 TC-06 有完整验收判据（只读受限探测/零越界流量/有界资源/Ctrl+C 收敛/UR05 异常/恢复）——**不是设计未定义**，正确属性=缺授权探测入口的**生产实现**+随之的测试实现，验收范围不变。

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

## 5. 总账（被测 SHA a49d92cb1 = 635c2cc + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS                # 修复后 7/7（含双 Seed）
TC_NODEID_LEDGER = PASS            # 两套台账 pytest 绿
CLOSED_19_VERIFIED = PASS          # 19 键与十一轮清单逐一对齐，零偷换拆并
CLI_REFLECTION = PASS              # v1/v1alpha/回退/筛选/冲突/拒绝/异常/标准对照/零提交/脱敏
CLI_AUTH_SEPARATION = PASS         # 双凭据独立/兼容/隔离/零自动重试/契约无偏差
CLI_COMMON_MATRIX = PASS           # 九项×四态×Watch×鉴权矩阵×CLI 入口
EM_MODEL_CONSISTENCY = PASS        # BLOB 拒收/回滚+模型域+发布-运行时一致
COLLECTOR_NATS_RECONCILIATION = PASS
SINK_REDIS_REJECTION = PASS
OTEL_PARENT_PROPAGATION = PASS     # 锁定 tracing 依赖实跑
COVERAGE_REMAINING = 53_OPEN       # 台账 55 中 2 项本轮可核销→有效剩余 53（39 测试缺+13 外部缺+1 生产缺）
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

- **生产实现**：CLI-TC-06 受限本地网络探测授权入口（§10.2.6 判据不变）。
- **测试实现 39 项**：见表逐项缺口（OTel 之外的诊断副作用举证、专属 RPC 全覆盖、慢消费界限、平滑器联验、跨模块九项/四态 CLI 完整调用、恢复耗时基线等）。
- **环境供给 13 项**：taosdump/TDengine 实例/多副本 Kafka/root 挂载/部署容器环境/独立进程注入。
- 本轮可核销 2 项（CORE-TC-03、CLI-TC-03）建议下轮台账销项。**合并由 ChatGPT 裁决**。

## 7. 证据索引

`docs/audit/round12_acceptance_20261214_evidence/`：`00-meta/`（55 行重裁表）、`01-static/`、`02-key-areas/`、`03-regression/`、`04-gates/`。原始 JUnit/日志归档 `rq12-635c2cc/`。
