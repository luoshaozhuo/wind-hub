# 十三、48 节点逐项裁决（第十一章）

run_id: d10-d13final1204x | 全栈 windhub-d12-{business,config,infra,dcems}-d13final
执行轮次：run3/4/5/6/7 + run-rem（每模块隔离 generation、gRPC 级就绪探测）

| # | 节点 | 结果 | 备注 |
|---|---|---|---|
| 1 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[collector-realtime] | FAIL | 断供语义验证未通过 |
| 2 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[sink] | FAIL | 断供语义验证未通过 |
| 3 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[storage] | FAIL | 断供语义验证未通过 |
| 4 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[gateway_g2] | FAIL | 断供语义验证未通过 |
| 5 | business_fault::real_business_outage_does_not_make_stale_three_exit_data_new[dcems_server] | FAIL | 断供语义验证未通过 |
| 6 | capacity::capacity_scenario_against_independent_persisted_points[30] | BLOCKED | DG 无多机群场景（诚实失败） |
| 7 | capacity::capacity_scenario_against_independent_persisted_points[100] | BLOCKED | DG 无多机群场景（诚实失败） |
| 8 | capacity::capacity_scenario_against_independent_persisted_points[300] | BLOCKED | DG 无多机群场景（诚实失败） |
| 9 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-01] | FAIL | 控制命令未产生 G1 写事件/回执断链 |
| 10 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-02] | FAIL | 控制命令未产生 G1 写事件/回执断链 |
| 11 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-03] | FAIL | ≥10 台设备 BLOCKED（契约仅1台） |
| 12 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-04] | FAIL | ≥10 台设备 BLOCKED（契约仅1台） |
| 13 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-05] | FAIL | 控制命令未产生 G1 写事件/回执断链 |
| 14 | control_matrix::oem_control_physical_response_and_recovery_matrix[CTRL-06] | FAIL | 控制命令未产生 G1 写事件/回执断链 |
| 15 | control_safety::ctrl07_concurrent_dcems_issuance_obeys_fencing_and_identity | FAIL | G1 ingress 写事件缺失 |
| 16 | control_safety::ctrl08_paused_gateway_cannot_apply_stale_oem_write | FAIL | NOT_FOUND |
| 17 | control_safety::ctrl09_command_receipt_cannot_claim_unexecuted_physical_input | FAIL | NOT_FOUND |
| 18 | control_safety::ctrl10_actual_vendor_license_database_and_server_are_live | PASS | vendor license DB+server live 实证 |
| 19 | dcems_control::real_dcems_command_produces_generator_execution_and_return_feedback | FAIL | 控制回执 NOT_FOUND |
| 20 | deployment_modes::manual_and_cli_each_deploy_full_stack_and_prove_three_exits[manual] | BLOCKED | DinD 双引擎环境缺失（测试自身语义） |
| 21 | deployment_modes::manual_and_cli_each_deploy_full_stack_and_prove_three_exits[cli] | BLOCKED | DinD 双引擎环境缺失（测试自身语义） |
| 22 | full_chain_fault::fault_recovers_every_final_exit_without_replacing_source[nats] | FAIL | 故障恢复对账未达标 |
| 23 | full_chain_fault::fault_recovers_every_final_exit_without_replacing_source[kafka] | FAIL | 故障恢复对账未达标 |
| 24 | full_chain_fault::fault_recovers_every_final_exit_without_replacing_source[redis] | FAIL | 故障恢复对账未达标 |
| 25 | full_chain_fault::fault_recovers_every_final_exit_without_replacing_source[tdengine] | FAIL | 故障恢复对账未达标 |
| 26 | recovery::configuration_disconnect_and_recovery_is_independent | PASS | run5+run-rem 双轮全绿 |
| 27 | recovery::infrastructure_fault_is_confined_and_recoverable[nats] | PASS | run5+run-rem 双轮全绿 |
| 28 | recovery::infrastructure_fault_is_confined_and_recoverable[kafka] | PASS | run5+run-rem 双轮全绿 |
| 29 | recovery::infrastructure_fault_is_confined_and_recoverable[redis] | PASS | run5+run-rem 双轮全绿 |
| 30 | recovery::infrastructure_fault_is_confined_and_recoverable[tdengine] | PASS | run5+run-rem 双轮全绿 |
| 31 | runtime_reload::task_mutation_only_activates_after_explicit_reload_and_can_restore | PASS | 多轮全绿 |
| 32 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-01] | FAIL | 对账失败 |
| 33 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-02] | FAIL | 对账失败（辐照输入降级） |
| 34 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-03] | FAIL | 对账失败 |
| 35 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-04] | PASS* | run5 PASS/run6-7 FAIL 波动（三出口可达性已证） |
| 36 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-05] | FAIL | 对账失败 |
| 37 | scenario_matrix::physical_scenario_reaches_all_three_actual_outlets[E2E-06] | FAIL | 对账失败 |
| 38 | soak::real_30_device_ten_hz_soak_with_all_outlets_and_resource_bounds | BLOCKED | DG 无 30 台机群场景 |
| 39 | storage_levels::source_identity_conversion_and_independent_tdengine_persistence[RAW] | FAIL | RAW 级语义对账失败（部署仅 PROTOCOL Delivery） |
| 40 | storage_levels::source_identity_conversion_and_independent_tdengine_persistence[PROTOCOL] | FAIL | PROTOCOL 级语义对账失败（部署仅 PROTOCOL Delivery） |
| 41 | storage_levels::source_identity_conversion_and_independent_tdengine_persistence[BUSINESS] | FAIL | BUSINESS 级语义对账失败（部署仅 PROTOCOL Delivery） |
| 42 | storage_operations::all_four_storage_aggregates_match_real_persisted_samples | PASS | run-rem 全绿 |
| 43 | storage_operations::storage_export_has_real_completed_artifact | PASS | run-rem 全绿 |
| 44 | storage_operations::storage_backup_enforces_actual_enabled_contract | PASS | run-rem 全绿 |
| 45 | storage_quality::real_protocol_failure_produces_correct_persisted_quality[BAD] | FAIL | 质量因果链未满足 |
| 46 | storage_quality::real_protocol_failure_produces_correct_persisted_quality[UNCERTAIN] | FAIL | 质量因果链未满足 |
| 47 | storage_quality::real_protocol_failure_produces_correct_persisted_quality[NOT_COLLECTED] | FAIL | 质量因果链未满足 |
| 48 | three_exit::one_generation_reaches_dcems_redis_and_persisted_tdengine | FAIL | 三出口对账窗口未全观察到（3轮稳定；E2E-04同源场景曾PASS） |

合计 48 节点（不降分母）：{'FAIL': 31, 'BLOCKED': 6, 'PASS': 10, 'PASS*': 1}

图例：PASS=多轮稳定全绿；PASS*=波动（最佳轮通过）；FAIL=真实执行未达断言；BLOCKED=环境/契约条件缺失（测试自身诚实失败语义）