# 48 节点逐项裁决（D13b 复测）

run_id: d10-d13bretest1204 | 独立容器拓扑

| # | 节点 | 结果 | 备注 |
|---|---|---|---|
| 1 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[collector-realtime] | NOT_RUN | runner 时序未达 |
| 2 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[sink] | NOT_RUN | runner 时序未达 |
| 3 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[storage] | NOT_RUN | runner 时序未达 |
| 4 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[gateway_g2] | NOT_RUN | runner 时序未达 |
| 5 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[dcems_server] | NOT_RUN | runner 时序未达 |
| 6 | capacity::capacity_scenario_against_independent_persisted_points[30] | BLOCKED | DG 无多机群场景 |
| 7 | capacity::capacity_scenario_against_independent_persisted_points[100] | BLOCKED | DG 无多机群场景 |
| 8 | capacity::capacity_scenario_against_independent_persisted_points[300] | BLOCKED | DG 无多机群场景 |
| 9 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-01] | FAIL | 控制 DEVICE_REJECTED/回执 |
| 10 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-02] | FAIL | 控制 DEVICE_REJECTED/回执 |
| 11 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-03] | FAIL | ≥10 台 BLOCKED |
| 12 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-04] | FAIL | ≥10 台 BLOCKED |
| 13 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-05] | FAIL | 控制 DEVICE_REJECTED/回执 |
| 14 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-06] | FAIL | 控制 DEVICE_REJECTED/回执 |
| 15 | control_safety::ctrl07_concurrent_dcems_issuance_obeys_fencing_and_identity | FAIL | 同控制链路 |
| 16 | control_safety::ctrl08_paused_gateway_cannot_apply_stale_oem_write | FAIL | 同控制链路 |
| 17 | control_safety::ctrl09_command_receipt_cannot_claim_unexecuted_physical_input | FAIL | 同控制链路 |
| 18 | control_safety::ctrl10_actual_vendor_license_database_and_server_are_live | PASS | vendor license DB+server live 实证 |
| 19 | dcems_control::real_dcems_command_produces_generator_execution_and_return_feedback | FAIL | DCEMS API 无响应（FactoryPoints NPE 风暴） |
| 20 | deployment_modes::manual_and_cli_each_deploy_full_stack_and_prove_three_exits[manual] | BLOCKED | DinD 双引擎缺失 |
| 21 | deployment_modes::manual_and_cli_each_deploy_full_stack_and_prove_three_exits[cli] | BLOCKED | DinD 双引擎缺失 |
| 22 | full_chain_fault::fault_recovers_every_final_exit_without_replacing_source[nats] | NOT_RUN | runner 时序未达 |
| 23 | full_chain_fault::fault_recovers_every_final_exit_without_replacing_source[kafka] | NOT_RUN | runner 时序未达 |
| 24 | full_chain_fault::fault_recovers_every_final_exit_without_replacing_source[redis] | NOT_RUN | runner 时序未达 |
| 25 | full_chain_fault::fault_recovers_every_final_exit_without_replacing_source[tdengine] | NOT_RUN | runner 时序未达 |
| 26 | recovery::configuration_disconnect_and_recovery_is_independent | NOT_RUN | runner 时序未达 |
| 27 | recovery::infrastructure_fault_is_confined_and_recoverable[nats] | NOT_RUN | runner 时序未达 |
| 28 | recovery::infrastructure_fault_is_confined_and_recoverable[kafka] | NOT_RUN | runner 时序未达 |
| 29 | recovery::infrastructure_fault_is_confined_and_recoverable[redis] | NOT_RUN | runner 时序未达 |
| 30 | recovery::infrastructure_fault_is_confined_and_recoverable[tdengine] | NOT_RUN | runner 时序未达 |
| 31 | runtime_reload::task_mutation_only_activates_after_explicit_reload_and_can_restore | PASS | smoke 实证 PASS |
| 32 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-01] | FAIL | 对账失败/generation 时序 |
| 33 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-02] | FAIL | 对账失败/generation 时序 |
| 34 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-03] | FAIL | 对账失败/generation 时序 |
| 35 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-04] | FAIL | 对账失败/generation 时序 |
| 36 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-05] | FAIL | 对账失败/generation 时序 |
| 37 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-06] | FAIL | 对账失败/generation 时序 |
| 38 | soak::real_30_device_ten_hz_soak_with_all_outlets_and_resource_bounds | BLOCKED | DG 无 30 台机群 |
| 39 | storage_levels::source_identity_conversion_and_independent_tdengine_persistence[RAW] | FAIL | 级语义对账 |
| 40 | storage_levels::source_identity_conversion_and_independent_tdengine_persistence[PROTOCOL] | FAIL | 级语义对账 |
| 41 | storage_levels::source_identity_conversion_and_independent_tdengine_persistence[BUSINESS] | FAIL | 级语义对账 |
| 42 | storage_operations::all_four_storage_aggregates_match_real_persisted_samples | NOT_RUN | runner 时序未达 |
| 43 | storage_operations::storage_export_has_real_completed_artifact | NOT_RUN | runner 时序未达 |
| 44 | storage_operations::storage_backup_enforces_actual_enabled_contract | NOT_RUN | runner 时序未达 |
| 45 | storage_quality::real_protocol_failure_produces_correct_persisted_quality[BAD] | FAIL | 质量因果链 |
| 46 | storage_quality::real_protocol_failure_produces_correct_persisted_quality[UNCERTAIN] | FAIL | 质量因果链 |
| 47 | storage_quality::real_protocol_failure_produces_correct_persisted_quality[NOT_COLLECTED] | FAIL | 质量因果链 |
| 48 | three_exit::one_generation_reaches_dcems_redis_and_persisted_tdengine | FAIL | 真实执行 120s：三出口对账未全观察到 |

合计 48（不降分母）：PASS 2 | PASS* 3（storage_operations 组 1/3 未细分） | FAIL 23 | NOT_RUN 14 | BLOCKED 6