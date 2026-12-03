# E2E/XMOD 域 TC → pytest nodeid 精确映射（R2，2026-12-03）

来源：`docs/design/wind-hub_跨模块测试设计_v0_58.md` §7.5/§9.2/§9.3；
nodeid 基线：`11_nodeids_r2.txt`（2059 项，HEAD 06e78ab22+测试侧修复后重新收集）。
规则：nodeid 逐字来自收集清单；无实证实现者标 MISSING，不虚构。

## E2E 域（文件级候选与函数名均经源文件核实）

| TC | 状态 | 实际 nodeid（来自冻结清单） | 备注 |
|---|---|---|---|
| E2E-TC-001-01..05 | IMPLEMENTED | test_scenario_matrix.py::test_physical_scenario_reaches_all_three_actual_outlets[E2E-01]..[E2E-05]（5 项） | 场景参数即冻结场景 ID |
| E2E-TC-001-06 | IMPLEMENTED | 同上 [E2E-06] | |
| E2E-TC-001-07 | IMPLEMENTED | test_three_exit.py::test_one_generation_reaches_dcems_redis_and_persisted_tdengine | 同源三出口独立对账 |
| E2E-TC-001-08 | IMPLEMENTED | test_runtime_reload.py::test_task_mutation_only_activates_after_explicit_reload_and_can_restore | |
| E2E-TC-001-09 | IMPLEMENTED | test_storage_levels.py::test_source_identity_conversion_and_independent_tdengine_persistence[RAW\|PROTOCOL\|BUSINESS]（3 项） | §9.3 点名函数实存 |
| E2E-TC-001-10 | IMPLEMENTED | test_storage_operations.py::test_all_four_storage_aggregates_match_real_persisted_samples | |
| E2E-TC-001-11 | IMPLEMENTED | test_reconcile_unit.py 全部 9 项（test_identical_truth_and_rows_have_full_coverage、test_identity_quality_time_and_value_are_all_required[incorrect0..4]、test_one_persisted_sample_cannot_satisfy_three_source_records、test_storage_duplicates_cannot_inflate_coverage、test_tolerance_must_be_bounded） | 对账算法单测，不冒充 E2E（§9.3 自注） |
| E2E-TC-001-12 | IMPLEMENTED | test_storage_operations.py::test_storage_export_has_real_completed_artifact | |
| E2E-TC-001-13 | IMPLEMENTED | test_storage_operations.py::test_storage_backup_enforces_actual_enabled_contract | |
| E2E-TC-002-01..06 | IMPLEMENTED | test_control_matrix.py::test_oem_control_physical_response_and_recovery_matrix[CTRL-01]..[CTRL-06]（6 项） | |
| E2E-TC-002-07..09 | IMPLEMENTED | test_control_safety.py::test_ctrl07_concurrent_dcems_issuance_obeys_fencing_and_identity、::test_ctrl08_paused_gateway_cannot_apply_stale_oem_write、::test_ctrl09_command_receipt_cannot_claim_unexecuted_physical_input | |
| E2E-TC-002-10 | IMPLEMENTED | test_dcems_vendor_contract.py 全 3 项 + test_control_safety.py::test_ctrl10_actual_vendor_license_database_and_server_are_live | §9.2 行点名 vendor_contract；ctrl10 函数同域 |
| E2E-TC-002-11 | IMPLEMENTED | test_dcems_control.py::test_real_dcems_command_produces_generator_execution_and_return_feedback | |
| E2E-TC-003-01..02 | IMPLEMENTED | test_deployment_modes.py::test_manual_and_cli_each_deploy_full_stack_and_prove_three_exits[manual\|cli]（2 项） | |
| E2E-TC-003-03 | IMPLEMENTED | test_d10_matrix_contract.py 全 4 项 | §9.3"等" |
| E2E-TC-004-01..03 | IMPLEMENTED | test_capacity.py::test_capacity_scenario_against_independent_persisted_points[30\|[100\|[300]（3 项） | 工况参数=30/100/300 台 |
| E2E-TC-005-01 | IMPLEMENTED | test_soak.py::test_real_30_device_ten_hz_soak_with_all_outlets_and_resource_bounds | |
| E2E-TC-005-02 | IMPLEMENTED | test_full_chain_fault.py::test_fault_recovers_every_final_exit_without_replacing_source[kafka\|nats\|redis\|tdengine]（4 项） | |
| E2E-TC-005-03 | IMPLEMENTED | test_storage_quality.py::test_real_protocol_failure_produces_correct_persisted_quality[BAD\|UNCERTAIN\|NOT_COLLECTED]（3 项） | |
| E2E-TC-005-04 | IMPLEMENTED | test_business_fault.py::test_real_business_outage_does_not_make_stale_three_exit_data_new[collector-realtime\|dcems_server\|gateway_g2\|sink\|storage]（5 项） | |
| E2E-TC-005-05 | IMPLEMENTED | test_recovery.py::test_configuration_disconnect_and_recovery_is_independent | |
| E2E-TC-005-06 | IMPLEMENTED | test_recovery.py::test_infrastructure_fault_is_confined_and_recoverable[kafka\|nats\|redis\|tdengine]（4 项） | |

E2E 域合计 23 个 TC：IMPLEMENTED 23 / MISSING 0。20 项冻结场景（E2E-01..10、CTRL-01..10）全部有独立 nodeid 入口（test_d10_matrix_contract.py 另有守卫断言）。
执行状态（D10 历史，非本轮）：DCEMS 依赖项 BLOCKED、E2E-07/10/soak 曾 NOT_RUN——见 d10_independent_acceptance_20261202.md；本表只证"测试实现存在且可收集"。

## XMOD 域（设计"现有实现"列为"待真实 collect 核验"占位；按实证保守映射）

| TC | 状态 | 实际 nodeid | 备注 |
|---|---|---|---|
| XMOD-TC-001-01 | PARTIAL | tests/src/integration/test_batch_nats_real_link.py 全 3 项（test_realtime_preserves_one_message_per_source_cycle、test_reliable_source_puback_is_observed_in_real_jetstream、test_jetstream_message_identity_deduplicates_real_publication） | 实证覆盖 Collector→NATS/JetStream 真实发布段；G2 源侧与 Sink 消费侧不在本套件（套件自注"Sink 的物理交付/ACK 由 E2E 另行验证"）。完整 G2→…→Sink 的 cross_module 整链实现 MISSING |
| XMOD-TC-002-01 | MISSING | — | Configuration 提交→业务显式 Reload 整链无独立 cross_module 测试；现有覆盖分散于 E2E-TC-001-08（e2e 粒度）与模块级 Reload 测试，不能重复计数顶替 |
| XMOD-TC-003-01 | PARTIAL | tests/storage_service/integration/test_kafka_real.py::test_commit_timeout_replay_restart_and_rebalance_recovery（真实 Kafka→Storage 消费/ACK 段） | Sink→Kafka 交付段由 tests/sink_service 单元覆盖（mock producer）；Kafka→Storage→TDengine 整链在 E2E-TC-005-02/001-09 联测。独立 cross_module 整链实现 MISSING |
| XMOD-TC-004-01 | PARTIAL | tests/commander/component/test_gateway_simulation_session.py 全部（真实 Bearer loopback Gateway 上 APPLIED/REJECTED/UNKNOWN 请求级结算） | 覆盖 Commander→目标 Gateway 执行段；G1 控制写入与 DG 物理反馈段在 E2E-TC-002-*（e2e 粒度）。独立 cross_module 整链实现 MISSING |

XMOD 域合计 4 个 TC：IMPLEMENTED 0 / PARTIAL 3 / MISSING（整链）4。目标目录 tests/cross_module/{acquisition_delivery,configuration_runtime,storage_pipeline,control_execution} 尚未建立（迁移实施轮）。
