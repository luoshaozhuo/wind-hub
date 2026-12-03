# 模块域 TC → pytest nodeid 精确映射（R2，2026-12-03）

nodeid 基线：`11_nodeids_r2.txt`（2059 项，HEAD 06e78ab22 + 测试侧修复）。
规则：nodeid 逐字来自冻结清单，经函数体/断言核实；无实现记 MISSING，不虚构；一测多 TC 注明不重复计数。

（本文件为三组独立映射审查的合并结果；统计与缺口清单见文末。）

---

# A 组：Commander / Configuration / industrial_gateway

## Commander（Commander_软件设计_v1_67.md，CMD-TC-001-01..009-01）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| CMD-TC-001-01 | 12 | PARTIAL | tests/commander/component/test_auth.py::test_missing_authorization_metadata_is_unauthenticated 等（auth 5+spec 7） | 缺：未知设备拒绝、越界点/命令范围拒绝 |
| CMD-TC-002-01 | 5 | IMPLEMENTED | tests/commander/component/test_queued_executor.py::test_fifo_order_within_one_device_and_parallel_devices 等 | 同设备 FIFO/跨设备并行/仅写目标设备 |
| CMD-TC-003-01 | 8 | PARTIAL | tests/commander/component/test_recovery_repository.py::test_idempotent_old_epoch_cannot_authorize_a_new_release 等 | **设计矛盾**：设计 L406"同 ID 幂等返回已有结果"被 test_event_repository.py::test_each_submission_creates_fresh_request_per_rr02 与 test_queued_executor.py::test_repeated_submission_executes_twice_per_rr02 反向钉死（RR02=每次提交新请求并再次执行）；Gateway 侧 test_simulation_controller.py 却实现同 ID 幂等+异内容冲突——两侧行为不一致，须裁定 |
| CMD-TC-004-01 | 70 | IMPLEMENTED | tests/commander/component/test_gateway_simulation_session.py::test_applied_only_after_pending_polling 等（session 19+state 46+executor 4+1） | ACK≠APPLIED、超时=UNKNOWN、状态机全迁移 |
| CMD-TC-005-01 | 17 | IMPLEMENTED | tests/commander/component/test_event_repository.py::test_recovery_survives_process_restart_with_real_reopen 等 | 真实 SQLite 重启恢复、T1 原子、保守 UNKNOWN |
| CMD-TC-006-01 | 12 | PARTIAL | tests/commander/component/test_r1f1_control_safety.py::test_isolate_with_local_session_closes_and_unblocks_without_regression 等 | 缺：控制执行期间 Configuration 断开恢复 |
| CMD-TC-007-01 | 1 | PARTIAL | tests/commander/component/test_queued_executor.py::test_quiesce_drains_device_then_rejects_with_reloading_error | 缺：ReloadConfig RPC 串行化与四态返回值族 |
| CMD-TC-008-01 | 6 | IMPLEMENTED | tests/commander/component/test_queued_executor.py::test_batch_over_limit_rejected_before_persistence 等 | 超限拒绝/排队超时/容量预留/fail-closed |
| CMD-TC-009-01 | 10 | IMPLEMENTED | tests/commander/component/test_audit_delivery.py::test_publishes_in_event_seq_order_and_marks_outbox 等 | Outbox 顺序/至少一次/断线恢复（传输为受控替身） |

## Configuration（Configuration_Service_软件设计_v1_35.md，CFG-TC-001-01..008-01）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| CFG-TC-001-01 | 8 | IMPLEMENTED | tests/current_configuration/test_current_seed_initialization.py::test_initialization_publishes_valid_complete_seed 等 | 种子一致性/FK/integrity/并发初始化原子；缺错误版本反例 |
| CFG-TC-002-01 | 2 | PARTIAL | tests/current_configuration/test_current_sqlite_grpc.py::test_source_resource_crud_and_revision_cas_over_actual_grpc 等 | 缺：非法批次整事务回滚、并发写、坏资源 |
| CFG-TC-003-01 | 0 | **MISSING** | — | GetServiceRuntimeConfig 正向组装/跨事务一致性/同 revision 同 hash 零测试 |
| CFG-TC-004-01 | 1 | IMPLEMENTED | tests/current_configuration/test_current_sqlite_grpc.py::test_admin_bearer_is_required_for_management_rpcs | 管理 RPC 无/错 token→UNAUTHENTICATED |
| CFG-TC-005-01 | 3 | PARTIAL | test_database_export_restore_roundtrip_via_real_rpc 等 | 缺：坏 schema 版本备份、中断恢复不得替换活动库 |
| CFG-TC-006-01 | 4 | PARTIAL | test_missing_seed_never_creates_live_database 等 | 缺：业务侧 Configuration 不可达冷启动对账（跨模块） |
| CFG-TC-007-01 | 6 | IMPLEMENTED | tests/contracts/test_current_rpc_surface.py::test_configuration_servicers_implement_every_declared_method 等 | 精确 RPC 面+不注册业务 Reload |
| CFG-TC-008-01 | 3 | PARTIAL | test_configuration_read_rpc_does_not_change_database_revision 等 | 缺：Restore 后运行模块生效配置不动态观测 |

## industrial_gateway（industrial_gateway_软件设计_v1_62.md，GW-TC-001-01..012-01）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| GW-TC-001-01 | 6 | PARTIAL | tests/industrial_gateway/test_variable_leases.py::test_claim_fences_unleased_writer_and_allows_owner 等 | 缺：G1/G2 双角色实际工业接口互访隔离 |
| GW-TC-002-01 | 6 | IMPLEMENTED | tests/industrial_gateway/integration/test_ads_server_interop.py::test_symbol_and_handle_read_write 等 | 真实 pyads 互操作 |
| GW-TC-003-01 | 8 | IMPLEMENTED | tests/industrial_gateway/integration/test_iec104_server_interop.py::test_gi_reports_quality_until_genuine_value 等 | 真实 hat 互操作 |
| GW-TC-004-01 | 16 | IMPLEMENTED | tests/industrial_gateway/integration/test_modbus_server_interop.py::test_read_write_areas_and_batch 等（+test_modbus_codec 8） | 真实 pymodbus 互操作 |
| GW-TC-005-01 | 12 | IMPLEMENTED | tests/industrial_gateway/component/test_forwarder.py::test_accepted_same_value_twice_with_distinct_command_ids 等 | 捕获转发/错设备隔离/FIFO |
| GW-TC-006-01 | 14 | IMPLEMENTED | test_unit_isolation_and_reconnect_release、test_malformed_frame_closes_connection_only 等 | 并发/坏帧/资源释放 |
| GW-TC-007-01 | 31 | PARTIAL | tests/industrial_gateway/unit/test_variable_store.py（21）+test_variable_leases.py（10） | 缺：真实 gRPC UpdateVariables/ReadVariables 端点级测试 |
| GW-TC-008-01 | 5 | PARTIAL | test_read_write_areas_and_batch、test_reject_partial_command_and_overlaps 等 | 缺：FC15/16 跨多控制点独立 Commander 提交次数断言 |
| GW-TC-009-01 | 2 | IMPLEMENTED | test_select_before_execute_lifetime_and_stale_rejection 等 | Select 零捕获+单次 Execute 捕获实证 |
| GW-TC-010-01 | 31 | IMPLEMENTED | tests/industrial_gateway/component/test_forwarder.py REJECTED/UNKNOWN 分类矩阵（21）+simulation_controller（9）+1 | 仅 ACK=捕获非物理完成 |
| GW-TC-011-01 | 6 | PARTIAL | test_renew_and_release_require_the_authenticated_principal 等 | 缺："G2 伪装厂站入口"角色越权、Farm 级分隔 |
| GW-TC-012-01 | 4 | PARTIAL | test_update_many_reports_per_item_results_and_keeps_successes 等 | 缺："并发订阅"无对应 RPC 与测试（TC 谓词与现 gRPC 面不匹配，须修订 TC 或补接口） |

A 组统计（29 TC）：IMPLEMENTED 15 / PARTIAL 13 / MISSING 1。
候选排除说明：tests/src/system/st/* 与 tests/src/component/test_ads/test_subscription.py 被测为 core.infrastructure.protocol 采集侧客户端驱动，与 Gateway Server 侧 TC 谓词不重合，评估后不映射（非遗漏）。

---

# B 组：CLI / Collector / Core / Contracts

## CLI（CLI_软件设计_v1_66.md，CLI-TC-001-01..009-01）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| CLI-TC-001-01 | 0 | **MISSING** | — | 配置 CRUD/CAS 零实现（范围外疑似 tests/current_configuration） |
| CLI-TC-002-01 | 9 | PARTIAL | tests/deploy/test_current_cli_contract.py::test_deploy_all_selects_only_services_present_in_compose 等 | 缺：显式合法服务正向启动、真实容器对账 |
| CLI-TC-003-01 | 0 | **MISSING** | — | Reload 四类返回语义零实现（范围外疑似 test_runtime_reload.py） |
| CLI-TC-004-01 | 0 | **MISSING** | — | 断依赖 status/info/diagnose 零实现；CLI 现命令面无 diagnose 子命令，设计-实现差异待裁定 |
| CLI-TC-005-01 | 3 | PARTIAL | test_compose_project_isolation.py::test_configuration_not_in_default_business_project 等（与 002 共用） | 缺：清理前后资源清单对账、Vendor/持久库保留实证 |
| CLI-TC-006-01 | 3 | PARTIAL | test_restore_rejects_invalid_backup_before_rpc[-empty] 等 | 缺：db-info/check/export 零测试、正向 restore |
| CLI-TC-007-01 | 11 | PARTIAL | test_service_compose_rejects_nonbusiness_and_unsafe_actions（10 参数化）等 | 缺：service up/stop/status 正向执行 |
| CLI-TC-008-01 | 0 | **MISSING** | — | Configuration 不可达→失败退出且无副作用零实现 |
| CLI-TC-009-01 | 14 | PARTIAL | （全部与其他 TC 共用节点） | 缺：错误类别→稳定退出码数值映射（现仅 !=0） |

## Collector（Collector_软件设计_v1_56.md，COL-TC-001-01..011-01）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| COL-TC-001-01 | 5 | PARTIAL | tests/collector/component/test_acquisition_runtime.py::test_poll_starts_and_stops_with_owned_session 等 | 缺：多设备周期窗口真值核对、越界分支 |
| COL-TC-002-01 | 10 | PARTIAL | test_connection_failure_publishes_bad_cycle_without_crashing_supervisor 等 | 缺：UNCERTAIN 分支完全无 |
| COL-TC-003-01 | 18 | IMPLEMENTED | tests/collector/unit/test_batch_builder_wide.py::test_reliable_device_cycle_never_splits 等 | 拆批/唯一身份/超限双侧全覆盖 |
| COL-TC-004-01 | 17 | IMPLEMENTED | tests/src/integration/test_batch_nats_real_link.py 3 项 + publisher/outbox 14 | 双通道/PubAck/真实 JetStream |
| COL-TC-005-01 | 5 | PARTIAL | test_device_reconfigure_replaces_only_changed_worker 等 | 缺：显式 Reload 全链路四态 |
| COL-TC-006-01 | 12 | PARTIAL | test_reliable_outbox.py::test_restart_replays_every_unacknowledged_batch 等 | 缺：30×500×10 Hz 工况/能力曲线 |
| COL-TC-007-01 | 1 | PARTIAL | tests/collector/unit/test_current_runtime_config.py::test_collector_plan_requires_complete_configuration_dto | 缺：配置服务不可达分支 |
| COL-TC-008-01 | 8 | PARTIAL | test_stop_timeout_keeps_batches_durable 等 | 缺：真实 SIGTERM 信号级终局观察 |
| COL-TC-009-01 | 7 | PARTIAL | tests/collector/component/test_rpc_bounds.py 3 项等 | 缺：读取×超时质量区分矩阵格 |
| COL-TC-010-01 | 11 | IMPLEMENTED | tests/collector/unit/test_publisher_sample_evidence.py 等 | 累计/窗口/证据有界/背压分计 |
| COL-TC-011-01 | 0 | **MISSING** | — | 真实 Collector 吞吐/资源能力测量零实现（tests/src/performance 为 Fake NATS 近似，不满足谓词） |

## Core（Core_软件设计_v1_54.md，CORE-TC-001-01..010-01）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| CORE-TC-001-01 | 15 | PARTIAL | tests/core/domain/test_unit_conversion.py 等 | 缺：维度不兼容/溢出拒绝、反向换算 |
| CORE-TC-002-01 | 150 | IMPLEMENTED | tests/core/protocol/{ads,iec104,modbus} 三协议族 | 编解码/严格服务器/拒绝分支全覆盖 |
| CORE-TC-003-01 | 96 | PARTIAL | tests/core/diagnostic/test_network.py 等 | 缺：Common RPC 半边（Info/Status/ReloadConfig gRPC 状态） |
| CORE-TC-004-01 | 40 | PARTIAL | tests/core/application/test_watchdog.py 等 | 缺：并发断网、句柄计数级断言 |
| CORE-TC-005-01 | 20 | IMPLEMENTED | tests/core/architecture/test_core_layers.py 等 | AST 扫描直接实现依赖图约束 |
| CORE-TC-006-01 | 6 | PARTIAL | test_connected_point_table_update_reuses_locks_and_changes_mapping 等 | 覆盖点表热更新；ReloadConfig 主语义在范围外 e2e |
| CORE-TC-007-01 | 0 | **MISSING** | — | 引导参数 SERVICE_ID/CONFIGURATION_ENDPOINT 校验拒启零实现 |
| CORE-TC-008-01 | 15 | PARTIAL | tests/core/diagnostic/test_protocol_diag.py 等 | 缺：GetServiceInfo 字段、READY 门控 |
| CORE-TC-009-01 | 8 | PARTIAL | tests/core/component/crosscutting/test_observability_registry.py 等 | 缺：SIGTERM 信号路径 |
| CORE-TC-010-01 | 13 | PARTIAL | tests/core/protocol/iec104/test_codec.py::test_quality_mapping 等 | 缺：NOT_COLLECTED（core 枚举无此值）、跨 DTO 往返 |

## Contracts（Contracts_软件设计_v1_55.md，CTR-TC-001-01..010-01）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| CTR-TC-001-01 | 86 | IMPLEMENTED | tests/contracts/test_generation.py 等 | 生成漂移/字段号/接口/枚举冻结全绿 |
| CTR-TC-002-01 | 56 | IMPLEMENTED（含 BROKEN×27/假绿×4） | tests/src/unit/test_contracts/test_sample_batch.py 等 | **BROKEN 实证**：夹具旧格式 ID（point_table_wtg_sim_v1.0.0）vs 生产 sample_batch.py 强制 pt_/dev_[0-9a-f]{64}，_batch() 构造 45 测全红 |
| CTR-TC-003-01 | 0 | **MISSING** | — | Common 查询状态行为零实现 |
| CTR-TC-004-01 | 0 | **MISSING** | — | GetServiceRuntimeConfig 一致性/config_hash 零实现（与 CFG-TC-003 同缺口） |
| CTR-TC-005-01 | 2 | PARTIAL | test_command_submit_and_result_fields 等 | 缺：真实提交→终局→物理回读行为链 |
| CTR-TC-006-01 | 4 | PARTIAL | test_common_status_enums_frozen 等 | 缺：ReloadConfig 行为分支 |
| CTR-TC-007-01 | 4 | PARTIAL | test_revision_fields_present_on_all_mutating_requests 等 | 缺：CAS 冲突行为、幂等重复写 |
| CTR-TC-008-01 | 3 | PARTIAL | test_database_backup_restore_messages_express_design_outputs 等 | 缺：真实传输/截断流行为 |
| CTR-TC-009-01 | 0 | **MISSING** | — | 管理员 Bearer 权限行为零实现 |
| CTR-TC-010-01 | 2 | PARTIAL | test_list_requests_and_responses_carry_pagination_contract 等 | 缺：跨页无遗漏、伪造 token 拒绝 |

B 组统计（40 TC）：IMPLEMENTED 7 / PARTIAL 24 / MISSING 9。
运行期损坏台账（B 组新增）：tests/src/unit/test_contracts/test_sample_batch.py 45 红（身份哈希契约漂移，含 4 假绿实例）。

---

# C 组：Data Generator / Sink / Storage / 部署

## Data Generator（DG-TC-001-01..010-01，候选 205）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| DG-TC-001-01 | 55 | IMPLEMENTED（BROKEN×83 含同族） | tests/src/unit/test_physical_models/test_bess.py::test_soc_is_bounded_by_configured_interval 等 | **BROKEN 根因**：conftest 依赖已删除的 deploy/config_roots/sim-a（6b04ce24c） |
| DG-TC-002-01 | 50 | PARTIAL | tests/data_generator/unit/test_random_model.py::test_same_seed_device_point_step_is_deterministic 等 | 缺阶跃连锁响应与统一调度时标单调 |
| DG-TC-003-01 | 19 | PARTIAL | test_gateway_writer_token.py::test_authenticated_gateway_lease_and_update 等 | **核心"真值与 G2 协议口读回一致"零实现** |
| DG-TC-004-01 | 18 | PARTIAL | test_grpc_authorization.py 4 测+test_input_bounds.py 等 | 缺授权下发→读回闭环 |
| DG-TC-005-01 | 17 | PARTIAL | test_replay_schedule.py 3 测+test_history_reader.py 2 测 | 缺 Recording 写→停→逐状态比对 |
| DG-TC-006-01 | 5 | PARTIAL | test_output_backpressure.py 3 测等 | 缺恢复后时间步与业务状态最终一致 |
| DG-TC-007-01 | 23 | IMPLEMENTED（BROKEN 同族） | test_grid.py/test_ppc.py 5+18 | 分配/守恒/钳位齐 |
| DG-TC-008-01 | 0 | **MISSING** | — | 场景切换积分态不重置零测试 |
| DG-TC-009-01 | 0 | **MISSING** | — | 冷启动/Reload 四态零测试 |
| DG-TC-010-01 | 8 | PARTIAL | test_output_backpressure.py::test_global_inflight_saturation_causes_bounded_backpressure 等 | 缺 30/100/300 台输出率/CPU/RSS 曲线 |

## Sink（SNK-TC-001-01..009-01，候选 184）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| SNK-TC-001-01 | 4 | PARTIAL | test_realtime_cache.py::test_ingress_routes_single_and_multi_delivery_fanout 等 | 缺 Reliable 消费派发与真实 NATS |
| SNK-TC-002-01 | 0 | **MISSING** | — | G1 写入+独立协议客户端读回零测试 |
| SNK-TC-003-01 | 0 | **MISSING** | — | Redis 键/值/TTL/质量零测试（docstring 承诺文件不在树中） |
| SNK-TC-004-01 | 106 | PARTIAL | test_kafka_wire_parity.py 61 项等 | 缺真实 broker 延迟拒绝 ACK 与源 JetStream 耦合断言 |
| SNK-TC-005-01 | 9 | PARTIAL | test_kafka_encoded_batch.py 2 测等 | 缺 DLQ 持久化全链 |
| SNK-TC-006-01 | 8 | PARTIAL | tests/src/performance/test_batch_throughput.py 3 测等 | 缺真实出口能力曲线与 CPU/RSS |
| SNK-TC-007-01 | 1 | PARTIAL | test_realtime_cache.py 热更新（与 001 共用） | 缺 ReloadConfig 四态/在途批次 |
| SNK-TC-008-01 | 3 | PARTIAL | test_capacity_audit_shutdown.py 2 测等 | 缺真实 SIGTERM 显式断言 |
| SNK-TC-009-01 | 12 | PARTIAL | test_output_policy.py 3 测等 | **多 JetStream Durable 独立结算零测试** |

## Storage（STO-TC-001-01..011-01，候选 337）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| STO-TC-001-01 | 33 | PARTIAL（BROKEN×10） | test_wide_record.py::test_unknown_point_is_rejected 等 | 缺无注册 pin 写路径拒绝专用用例 |
| STO-TC-002-01 | 33 | PARTIAL（BROKEN×18） | test_wide_schema.py::test_version_and_type_changes_produce_distinct_table_families 等 | 缺冷启动→换点表→新旧历史并读时序 |
| STO-TC-003-01 | 37 | **IMPLEMENTED**（BROKEN×23） | test_backend_multitable_real.py::test_partial_success_after_real_execute_is_unknown_and_not_committed 等 | 部分失败不提交主体齐 |
| STO-TC-004-01 | 73 | PARTIAL（BROKEN×55） | test_wide_query_service.py 等 | 缺超大窗口拒绝触发 |
| STO-TC-005-01 | 39 | PARTIAL（BROKEN×18） | test_wide_aggregate.py::test_exact_uint64_max_preserved_across_window 等 | 缺非数值聚合拒绝触发 |
| STO-TC-006-01 | 19 | PARTIAL（BROKEN×4） | test_replay_visibility.py 等 | 缺备份恢复读回 |
| STO-TC-007-01 | 73 | PARTIAL | test_tdengine_wide_probe.py 容量矩阵 40 参数项等（运行完好） | 缺全链 30×500×10Hz 积压曲线 |
| STO-TC-008-01 | 1 | **IMPLEMENTED** | test_backend_multitable_real.py::test_farm_schema_and_data_level_never_share_one_execute | 多 Farm 交叉+独立观测（断言已抽查） |
| STO-TC-009-01 | 0 | **MISSING** | — | RESTART_REQUIRED/ReloadConfig 零测试 |
| STO-TC-010-01 | 9 | PARTIAL | test_partition_offsets.py 2 测等 | 缺跨进程旧 owner 物理拒绝 |
| STO-TC-011-01 | 9 | PARTIAL（BROKEN×2） | test_tdengine_timeouts.py 3 测等 | 缺查询响应分布实测曲线 |

## 部署（DEP-TC-001-01..008-01，候选 149）

| TC | 节点数 | 状态 | 代表 nodeid | 备注 |
|---|---|---|---|---|
| DEP-TC-001-01 | 2 | PARTIAL | tests/deploy/test_deployment_scripts.py 2 测 | 缺真实 Ubuntu 安装 |
| DEP-TC-002-01 | 1 | PARTIAL | tests/contract/test_full_chain_deployment_contract.py::test_full_chain_gateway_network_roles_are_distinct | 缺真实 macvlan 越权拒绝 |
| DEP-TC-003-01 | 12 | PARTIAL | test_long_run_candidate_preflight.py 等 | 缺真实引擎启动 |
| DEP-TC-004-01 | 4 | PARTIAL | test_current_cli_contract.py 4 测 | 缺真实双模式容器级对比 |
| DEP-TC-005-01 | 14 | PARTIAL | test_current_cli_contract.py 5 测等 | 缺真实升级/恢复成功路径 |
| DEP-TC-006-01 | 5 | PARTIAL | test_deployment_scripts.py 4 测等 | **"deploy 构建上下文拒绝"与"deploy/src 重复源码拒绝"生产守卫+测试双缺** |
| DEP-TC-007-01 | 0 | **MISSING** | — | DCEMS/Vendor 许可范围内零实现（范围外 test_dcems_* 为 e2e 粒度） |
| DEP-TC-008-01 | 2 | PARTIAL | test_deploy_rejects_runtime_endpoint_drift_before_network 等 | 缺真实回滚 |

C 组统计（38 TC）：IMPLEMENTED 4 / PARTIAL 28 / MISSING 6；映射 nodeid 去重 ≈681；BROKEN ≈213（STO 130 WideSchema 漂移 + DG 83 夹具源删除）。

---

# 总统计（全部域）

| 域 | TC | IMPLEMENTED | PARTIAL | MISSING |
|---|---|---|---|---|
| 模块 A 组（CMD/CFG/GW） | 29 | 15 | 13 | 1 |
| 模块 B 组（CLI/COL/CORE/CTR） | 40 | 7 | 24 | 9 |
| 模块 C 组（DG/SNK/STO/DEP） | 38 | 4 | 28 | 6 |
| E2E（含范围展开 001-01..13/002-01..11/003-01..03/004-01..03/005-01..06） | 36 | 36 | 0 | 0 |
| XMOD | 4 | 0 | 3 | 4（整链） |
| **合计** | **147** | **62** | **68** | **20** |

运行期 BROKEN 台账（存在且已映射、执行红，收集正常）：
1. WideSchema.build(point_table_version=) 漂移：tests/storage_service 约 17 文件/~30 调用点（STO 130 节点）——现行签名仅 point_table_id/data_level/points/max_row_bytes 且 point_table_id 须 pt_[0-9a-f]{64}；
2. tests/src/unit/test_contracts/test_sample_batch.py：45 红（夹具旧格式 ID vs 生产 sample_batch.py 强制 pt_/dev_[0-9a-f]{64}），另 4 假绿实例；
3. tests/src/unit/test_physical_models/（conftest）：83 红（deploy/config_roots/sim-a 已在 6b04ce24c 删除）；
4. tests/storage_service/integration/test_backend_multitable_real.py、test_missing_wide_table_real.py：SemanticBinding/register_semantic_pins 契约迁移债（本轮收集修复后暴露）。
