"""总设 v1_42 §9.4: formal TC IDs must stay traceable to collected pytest nodeids.

This is the automated TC ↔ nodeid reconciliation ledger. It fails whenever a
formal test case loses its test entrypoint, or when a formal evidence file
grows a test that no TC claims. Execution status (PASS/BLOCKED) is tracked
elsewhere — this gate guards existence and traceability only. A TC without
real chain evidence must stay in DESIGN_TC_GAPS; module-scope evidence is
never allowed to impersonate a cross-module TC claim.
"""

from __future__ import annotations

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]

# TC ID -> every collected nodeid that must exist for that TC.
LEDGER: dict[str, tuple[str, ...]] = {
    # Supplementary module evidence in formal files, separate from full-chain claims.
    "CFG-TC-02": (
        "tests/energy_manager/test_runtime_service.py"
        "::test_published_optimizer_and_pfr_match_runtime",
    ),
    "COL-TC-02": (
        "tests/collector/configuration/test_iec104_rpc.py"
        "::test_authorized_interrogation_returns_exact_station_samples",
    ),
    "GW-TC-02": (
        "tests/commander/execution/test_protocol_process.py"
        "::test_gateway_modbus_to_commander_and_independent_readback",
        "tests/industrial_gateway/variables/test_forwarder.py"
        "::test_fc15_fc16_forward_each_point_independently",
    ),
    "CMD-TC-01": (
        "tests/commander/execution/test_protocol_process.py"
        "::test_sigterm_inflight_and_exclusive_writer_handoff",
        "tests/commander/execution/test_protocol_process.py"
        "::test_late_native_write_after_kill_cannot_be_replayed",
        "tests/data_generator/models/test_late_command_process.py"
        "::test_commander_kill_before_physical_step",
        "tests/commander/safety/test_persistence_service_health.py"
        "::test_cold_native_route_without_gateway",
    ),
    "CLI-TC-04": (
        "tests/commander/execution/test_cli_receipt.py"
        "::test_cli_receipt_loss_and_result_queries_never_resubmit",
    ),
    "GW-TC-03": (
        "tests/cross_module/test_sink_gateway_leases.py"
        "::test_independent_g1_watchdog_and_previous_process_lease",
        "tests/industrial_gateway/lifecycle/test_reload_diagnostics.py"
        "::test_reload_replaces_only_changed_view_and_fences_its_lease",
    ),
    "COMMON-TC-01": (
        "tests/contracts/test_six_module_common_rpc.py"
        "::test_diagnose_uses_only_read_operations[commander]",
        "tests/contracts/test_six_module_common_rpc.py"
        "::test_diagnose_uses_only_read_operations[storage]",
        "tests/contracts/test_six_module_common_rpc.py"
        "::test_diagnose_uses_only_read_operations[sink]",
    ),
    "GW-TC-04": (
        "tests/industrial_gateway/lifecycle/test_reload_diagnostics.py"
        "::test_no_simulation_permit_rpc",
        "tests/industrial_gateway/lifecycle/test_reload_diagnostics.py"
        "::test_reload_replaces_only_changed_view_and_fences_its_lease",
    ),
    "SINK-TC-03": (
        "tests/sink_service/modbus/test_modbus_output.py"
        "::test_mixed_batch_preserves_confirmed_and_rejected_indexes",
        "tests/cross_module/test_kafka_storage_commit.py"
        "::test_sink_ack_precedes_storage_commit_and_physical_readback",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_duplicate_confirms_while_identity_conflict_is_settled",
        "tests/sink_service/modbus/test_modbus_output.py"
        "::test_rebuild_unknown_image_after_output_restart",
        "tests/sink_service/delivery/test_jetstream_dlq_real.py"
        "::test_restart_after_lost_dlq_confirmation_is_idempotent",
        "tests/cross_module/configuration_runtime/test_unavailable_startup.py"
        "::test_configuration_recovery_serves_pinned_hash_until_sigterm[sink_service]",
        "tests/sink_service/delivery/test_jetstream_dlq_real.py"
        "::test_unavailable_dlq_retains_invalid_source",
        "tests/sink_service/test_realtime_real_link.py"
        "::test_supervised_stop_reload_and_diagnose_preserve_delivery_ownership",
    ),
    "EM-TC-03": (
        "tests/energy_manager/test_runtime_service.py"
        "::test_declared_watch_farm_snapshot_is_filtered_and_scoped",
        "tests/energy_manager/test_watch_revoke.py"
        "::test_registration_failure_releases_watch_capacity",
        "tests/energy_manager/test_watch_revoke.py"
        "::test_avc_deadband_allocation_and_settled_execution",
        "tests/energy_manager/test_runtime_service.py"
        "::test_remote_enable_and_target_with_valid_measurements",
    ),
    "CLI-TC-06": (
        "tests/cli/deployment/test_network_commands.py"
        "::test_cancelled_local_diagnostic_releases_resources_and_rechecks_grant",
        "tests/cli/deployment/test_network_commands.py::test_unauthorized_targets_never_open_a_socket",
        "tests/cli/deployment/test_network_commands.py::test_authorized_loopback_connect_then_refusal",
        "tests/cli/deployment/test_network_commands.py::test_timeout_cancels_pending_connector",
        "tests/cli/deployment/test_network_commands.py::test_registered_service_health",
        *(
            "tests/cli/deployment/test_network_commands.py"
            f"::test_health_refuses_out_of_policy_batch_before_io[options{index}]"
            for index in range(4)
        ),
    ),
    "CMD-TC-03": (
        "tests/commander/execution/test_cli_receipt.py"
        "::test_cli_receipt_loss_and_result_queries_never_resubmit",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_commander_query_pages_match_cli_without_command_submission",
    ),
    "SINK-TC-01": (
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_unknown_requires_server_fence_before_next_sample",
        "tests/cross_module/test_sink_gateway_leases.py"
        "::test_independent_g1_watchdog_and_previous_process_lease",
        "tests/sink_service/redis/test_redis_ttl.py::test_redis_preserves_non_good_quality[bad]",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_redis_preserves_non_good_quality[uncertain]",
    ),
    "CMD-TC-04": (
        "tests/commander/admission/test_ads_control_authorization.py"
        "::test_route_change_requires_restart_and_preserves_original_command",
    ),
    "CFG-TC-03": (
        "tests/configuration_service/resources/test_sink_physical_ownership.py"
        "::test_unmapped_name_has_no_invented_ip_identity",
        "tests/configuration_service/resources/test_sink_physical_ownership.py"
        "::test_equivalent_physical_addresses_conflict_across_owners",
    ),
    "COL-TC-04": (
        "tests/collector/configuration/test_collector_hot_reload_real_protocol.py"
        "::test_sigterm_drains_admitted_modbus_cycle",
        "tests/collector/configuration/test_collector_hot_reload_real_protocol.py"
        "::test_sigterm_with_unanswered_native_read",
        "tests/cross_module/configuration_runtime/test_unavailable_startup.py"
        "::test_configuration_recovery_serves_pinned_hash_until_sigterm[collector]",
    ),
    "SINK-TC-02": (
        "tests/sink_service/delivery/test_jetstream_dlq_real.py"
        "::test_restart_after_lost_dlq_confirmation_is_idempotent",
        "tests/cross_module/test_kafka_storage_commit.py"
        "::test_kafka_all_requires_full_isr_and_recovers",
        "tests/sink_service/delivery/test_jetstream_dlq_real.py"
        "::test_unavailable_dlq_retains_invalid_source",
    ),
    "DG-TC-03": (
        "tests/data_generator/models/test_iec104_physical_projection.py"
        "::test_physical_generation_state_does_not_cross_stop",
        "tests/data_generator/scenarios/test_generation_target_ownership.py"
        "::test_fleet_runtime_stops_on_lost_lease_and_requires_explicit_restart[30]",
        "tests/data_generator/scenarios/test_generation_target_ownership.py"
        "::test_fleet_runtime_stops_on_lost_lease_and_requires_explicit_restart[100]",
        "tests/data_generator/scenarios/test_generation_target_ownership.py"
        "::test_fleet_runtime_stops_on_lost_lease_and_requires_explicit_restart[300]",
    ),
    "DG-TC-01": (
        "tests/cross_module/test_sink_gateway_leases.py"
        "::test_generator_ack_and_independent_modbus_observation",
        "tests/data_generator/scenarios/test_generation_target_ownership.py"
        "::test_fleet_runtime_stops_on_lost_lease_and_requires_explicit_restart[30]",
        "tests/data_generator/scenarios/test_generation_target_ownership.py"
        "::test_fleet_runtime_stops_on_lost_lease_and_requires_explicit_restart[100]",
        "tests/data_generator/scenarios/test_generation_target_ownership.py"
        "::test_fleet_runtime_stops_on_lost_lease_and_requires_explicit_restart[300]",
    ),
    "EM-TC-01": (
        "tests/energy_manager/test_domain_control.py"
        "::test_fast_mode_first_step_and_calculation_latency[pfr]",
        "tests/energy_manager/test_domain_control.py"
        "::test_fast_mode_first_step_and_calculation_latency[inr]",
        "tests/energy_manager/test_p0_regressions.py"
        "::test_joint_cycle_preserves_pending_filter_and_integral_across_hash_change[False]",
        "tests/energy_manager/test_p0_regressions.py"
        "::test_joint_cycle_preserves_pending_filter_and_integral_across_hash_change[True]",
    ),
    "EM-TC-04": (
        "tests/energy_manager/test_p0_regressions.py"
        "::test_joint_cycle_preserves_pending_filter_and_integral_across_hash_change[False]",
        "tests/energy_manager/test_p0_regressions.py"
        "::test_joint_cycle_preserves_pending_filter_and_integral_across_hash_change[True]",
    ),
    "COMMON-TC-03": (
        "tests/energy_manager/test_runtime_service.py"
        "::test_declared_watch_farm_snapshot_is_filtered_and_scoped",
    ),
    "STO-TC-004-01": (
        "tests/storage_service/ingestion/test_missing_wide_table_real.py"
        "::test_sql_rpc_export_repin_and_latency_distribution",
    ),
    "STO-TC-005-01": (
        "tests/storage_service/ingestion/test_missing_wide_table_real.py"
        "::test_sql_rpc_export_repin_and_latency_distribution",
    ),
    "STO-TC-009-01": (
        "tests/storage_service/ingestion/test_missing_wide_table_real.py"
        "::test_sql_rpc_export_repin_and_latency_distribution",
    ),
    "STO-TC-011-01": (
        "tests/storage_service/ingestion/test_missing_wide_table_real.py"
        "::test_sql_rpc_export_repin_and_latency_distribution",
    ),
    "CMD-TC-02": (
        "tests/commander/execution/test_protocol_process.py"
        "::test_sigterm_inflight_and_exclusive_writer_handoff",
        "tests/commander/execution/test_protocol_process.py"
        "::test_native_write_order_and_request_replay[modbus]",
        "tests/commander/execution/test_protocol_process.py"
        "::test_native_write_order_and_request_replay[ads]",
        "tests/commander/execution/test_protocol_process.py"
        "::test_native_write_order_and_request_replay[iec104]",
    ),
    # --- XMOD domain (cross-module segments and chains) ---
    # Real three-protocol INT entrypoints; execution remains BLOCKED without a live stack.
    "XMOD-TC-001-01": (
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_001_nats_outage_and_source_driven_recovery[modbus]",
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_001_nats_outage_and_source_driven_recovery[iec104]",
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_001_nats_outage_and_source_driven_recovery[ads]",
        "tests/cross_module/test_xmod_tc_001_003_real.py"
        "::test_xmod_tc_001_real_plc_collector_nats_sink[modbus]",
        "tests/cross_module/test_xmod_tc_001_003_real.py"
        "::test_xmod_tc_001_real_plc_collector_nats_sink[iec104]",
        "tests/cross_module/test_xmod_tc_001_003_real.py"
        "::test_xmod_tc_001_real_plc_collector_nats_sink[ads]",
        "tests/cross_module/test_xmod_tc_001_003_real.py"
        "::test_xmod_tc_001_mixed_plc_protocols_run_concurrently",
    ),
    "XMOD-TC-003-01": (
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_003_storage_backpressure_and_replay[kafka-modbus]",
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_003_storage_backpressure_and_replay[kafka-iec104]",
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_003_storage_backpressure_and_replay[kafka-ads]",
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_003_storage_backpressure_and_replay[storage-modbus]",
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_003_storage_backpressure_and_replay[storage-iec104]",
        "tests/cross_module/test_xmod_fault_recovery_real.py"
        "::test_xmod_003_storage_backpressure_and_replay[storage-ads]",
        "tests/cross_module/test_xmod_tc_001_003_real.py"
        "::test_xmod_tc_003_real_sink_kafka_storage_tdengine[modbus]",
        "tests/cross_module/test_xmod_tc_001_003_real.py"
        "::test_xmod_tc_003_real_sink_kafka_storage_tdengine[iec104]",
        "tests/cross_module/test_xmod_tc_001_003_real.py"
        "::test_xmod_tc_003_real_sink_kafka_storage_tdengine[ads]",
    ),
    "XMOD-TC-004-01": (
        "tests/cross_module/test_xmod_tc_004_real.py"
        "::test_xmod_tc_004_vendor_gateway_commander_real_plc[modbus]",
        "tests/cross_module/test_xmod_tc_004_real.py"
        "::test_xmod_tc_004_vendor_gateway_commander_real_plc[iec104]",
        "tests/cross_module/test_xmod_tc_004_real.py"
        "::test_xmod_tc_004_vendor_gateway_commander_real_plc[ads]",
    ),
    "XMOD-TC-002-01": (
        "tests/cross_module/configuration_runtime/test_xmod_tc_002_configuration_reload.py"
        "::test_configuration_mutation_activates_only_after_explicit_reload",
        "tests/cross_module/configuration_runtime/test_xmod_tc_002_configuration_reload.py"
        "::test_restart_required_error_maps_to_restart_outcome",
    ),
    # --- E2E scenarios and three exits ---
    "E2E-TC-001-01": (
        "tests/e2e/test_scenario_matrix.py"
        "::test_physical_scenario_reaches_all_three_actual_outlets[E2E-01]",
    ),
    "E2E-TC-001-02": (
        "tests/e2e/test_scenario_matrix.py"
        "::test_physical_scenario_reaches_all_three_actual_outlets[E2E-02]",
    ),
    "E2E-TC-001-03": (
        "tests/e2e/test_scenario_matrix.py"
        "::test_physical_scenario_reaches_all_three_actual_outlets[E2E-03]",
    ),
    "E2E-TC-001-04": (
        "tests/e2e/test_scenario_matrix.py"
        "::test_physical_scenario_reaches_all_three_actual_outlets[E2E-04]",
    ),
    "E2E-TC-001-05": (
        "tests/e2e/test_scenario_matrix.py"
        "::test_physical_scenario_reaches_all_three_actual_outlets[E2E-05]",
    ),
    "E2E-TC-001-06": (
        "tests/e2e/test_scenario_matrix.py"
        "::test_physical_scenario_reaches_all_three_actual_outlets[E2E-06]",
    ),
    "E2E-TC-001-07": (
        "tests/e2e/test_three_exit.py"
        "::test_one_generation_reaches_dcems_redis_and_persisted_tdengine",
    ),
    "E2E-TC-001-08": (
        "tests/e2e/test_runtime_reload.py"
        "::test_cross_module_reload_lifecycle_covers_all_four_states",
    ),
    # INT-11: actual isolated Common nine-RPC and negative-path interoperability.
    "E2E-COMMON-01": (
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[configuration]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[collector]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[sink]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[storage]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[commander]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[gateway_g1]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[gateway_g2]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[generator]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_nine_methods_and_watch_first_frame[energy_manager]",
    ),
    "E2E-COMMON-03": (
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[configuration]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[collector]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[sink]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[storage]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[commander]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[gateway_g1]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[gateway_g2]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[generator]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_unauthorized_config[energy_manager]",
    ),
    # 表 7-1 跨模块公共接口及生命周期验收矩阵
    "E2E-COMMON-02": (
        "tests/e2e/test_runtime_reload.py"
        "::test_cross_module_reload_lifecycle_covers_all_four_states",
    ),
    "E2E-COMMON-06": (
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[configuration]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[collector]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[sink]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[storage]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[commander]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[gateway_g1]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[gateway_g2]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[generator]",
        "tests/cross_module/common_rpc/test_common_real.py"
        "::test_int11_common_rejects_invalid_watch_topic[energy_manager]",
        "tests/e2e/test_runtime_reload.py::test_watch_first_frame_carries_effective_status",
    ),
    "E2E-TC-001-09": (
        "tests/e2e/test_storage_levels.py" "::test_three_levels_share_physical_sample_times",
        "tests/e2e/test_storage_levels.py"
        "::test_source_identity_conversion_and_independent_tdengine_persistence[RAW]",
        "tests/e2e/test_storage_levels.py"
        "::test_source_identity_conversion_and_independent_tdengine_persistence[PROTOCOL]",
        "tests/e2e/test_storage_levels.py"
        "::test_source_identity_conversion_and_independent_tdengine_persistence[BUSINESS]",
    ),
    "E2E-TC-001-10": (
        "tests/e2e/test_storage_operations.py"
        "::test_all_four_storage_aggregates_match_real_persisted_samples",
    ),
    "E2E-TC-001-11": (
        "tests/storage_service/queries/test_reconcile_unit.py"
        "::test_identical_truth_and_rows_have_full_coverage",
        "tests/storage_service/queries/test_reconcile_unit.py"
        "::test_one_persisted_sample_cannot_satisfy_three_source_records",
        "tests/storage_service/queries/test_reconcile_unit.py"
        "::test_storage_duplicates_cannot_inflate_coverage",
    ),
    "E2E-TC-001-12": (
        "tests/e2e/test_storage_operations.py::test_storage_export_has_real_completed_artifact",
    ),
    "E2E-TC-001-13": (
        "tests/e2e/test_storage_operations.py"
        "::test_storage_backup_enforces_actual_enabled_contract",
    ),
    # --- E2E control matrix ---
    "E2E-TC-002-01": (
        "tests/e2e/test_control_matrix.py"
        "::test_oem_control_physical_response_and_recovery_matrix[CTRL-01]",
    ),
    "E2E-TC-002-02": (
        "tests/e2e/test_control_matrix.py"
        "::test_oem_control_physical_response_and_recovery_matrix[CTRL-02]",
    ),
    "E2E-TC-002-03": (
        "tests/e2e/test_control_matrix.py"
        "::test_oem_control_physical_response_and_recovery_matrix[CTRL-03]",
    ),
    "E2E-TC-002-04": (
        "tests/e2e/test_control_matrix.py"
        "::test_oem_control_physical_response_and_recovery_matrix[CTRL-04]",
    ),
    "E2E-TC-002-05": (
        "tests/e2e/test_control_matrix.py"
        "::test_oem_control_physical_response_and_recovery_matrix[CTRL-05]",
    ),
    "E2E-TC-002-06": (
        "tests/e2e/test_control_matrix.py"
        "::test_oem_control_physical_response_and_recovery_matrix[CTRL-06]",
    ),
    "E2E-TC-002-07": (
        "tests/e2e/test_control_safety.py"
        "::test_ctrl07_concurrent_dcems_issuance_obeys_fencing_and_identity",
    ),
    "E2E-TC-002-08": (
        "tests/e2e/test_control_safety.py::test_ctrl08_paused_gateway_cannot_apply_stale_oem_write",
    ),
    "E2E-TC-002-09": (
        "tests/e2e/test_control_safety.py"
        "::test_ctrl09_command_receipt_cannot_claim_unexecuted_physical_input",
    ),
    "E2E-TC-002-10": (
        "tests/e2e/test_control_safety.py"
        "::test_ctrl10_actual_vendor_license_database_and_server_are_live",
        "tests/contracts/test_dcems_vendor_contract.py"
        "::test_oem_device_control_addresses_have_not_drifted",
    ),
    "E2E-TC-002-11": (
        "tests/e2e/test_dcems_control.py"
        "::test_real_dcems_command_produces_generator_execution_and_return_feedback",
    ),
    # --- E2E deployment and matrix integrity ---
    "E2E-TC-003-01": (
        "tests/e2e/test_deployment_modes.py"
        "::test_each_mode_deploys_full_stack_and_prove_three_exits[manual]",
    ),
    "E2E-TC-003-02": (
        "tests/e2e/test_deployment_modes.py"
        "::test_each_mode_deploys_full_stack_and_prove_three_exits[cli]",
        "tests/e2e/test_deployment_modes.py"
        "::test_each_mode_deploys_full_stack_and_prove_three_exits[web]",
    ),
    "E2E-TC-003-03": (
        "tests/contracts/test_d10_matrix_contract.py"
        "::test_all_e2e_and_control_cases_have_real_test_entrypoints",
    ),
    # --- E2E capacity and reliability ---
    "E2E-TC-004-01": (
        "tests/e2e/test_capacity.py"
        "::test_capacity_scenario_against_independent_persisted_points[30]",
    ),
    "E2E-TC-004-02": (
        "tests/e2e/test_capacity.py"
        "::test_capacity_scenario_against_independent_persisted_points[100]",
    ),
    "E2E-TC-004-03": (
        "tests/e2e/test_capacity.py"
        "::test_capacity_scenario_against_independent_persisted_points[300]",
    ),
    "E2E-TC-005-01": (
        "tests/e2e/test_soak.py"
        "::test_real_30_device_ten_hz_soak_with_all_outlets_and_resource_bounds",
    ),
    "E2E-TC-005-02": (
        "tests/e2e/test_full_chain_fault.py"
        "::test_fault_recovers_every_final_exit_without_replacing_source[nats]",
        "tests/e2e/test_full_chain_fault.py"
        "::test_fault_recovers_every_final_exit_without_replacing_source[kafka]",
        "tests/e2e/test_full_chain_fault.py"
        "::test_fault_recovers_every_final_exit_without_replacing_source[redis]",
        "tests/e2e/test_full_chain_fault.py"
        "::test_fault_recovers_every_final_exit_without_replacing_source[tdengine]",
    ),
    "E2E-TC-005-03": (
        "tests/e2e/test_storage_quality.py"
        "::test_real_protocol_failure_produces_correct_persisted_quality[BAD]",
        "tests/e2e/test_storage_quality.py"
        "::test_real_protocol_failure_produces_correct_persisted_quality[UNCERTAIN]",
        "tests/e2e/test_storage_quality.py"
        "::test_real_protocol_failure_produces_correct_persisted_quality[NOT_COLLECTED]",
    ),
    "E2E-TC-005-04": (
        "tests/e2e/test_business_fault.py"
        "::test_real_business_outage_does_not_make_stale_three_exit_data_new[collector]",
        "tests/e2e/test_business_fault.py"
        "::test_real_business_outage_does_not_make_stale_three_exit_data_new[sink]",
        "tests/e2e/test_business_fault.py"
        "::test_real_business_outage_does_not_make_stale_three_exit_data_new[storage]",
        "tests/e2e/test_business_fault.py"
        "::test_real_business_outage_does_not_make_stale_three_exit_data_new[gateway_g2]",
        "tests/e2e/test_business_fault.py"
        "::test_real_business_outage_does_not_make_stale_three_exit_data_new[dcems_server]",
    ),
    "E2E-TC-005-05": (
        "tests/e2e/test_recovery.py::test_configuration_disconnect_and_recovery_is_independent",
    ),
    "E2E-TC-005-06": (
        "tests/e2e/test_recovery.py::test_infrastructure_fault_is_confined_and_recoverable[nats]",
        "tests/e2e/test_recovery.py::test_infrastructure_fault_is_confined_and_recoverable[kafka]",
        "tests/e2e/test_recovery.py::test_infrastructure_fault_is_confined_and_recoverable[redis]",
        "tests/e2e/test_recovery.py"
        "::test_infrastructure_fault_is_confined_and_recoverable[tdengine]",
    ),
    "E2E-TC-006-01": (
        "tests/e2e/test_energy_manager_loop.py"
        "::test_energy_manager_agc_reaches_generator_and_returns",
    ),
    # --- Storage/Redis specialty items (测设 §7.3 / §7.4) ---
    "S-1": (
        "tests/e2e/test_storage_levels.py"
        "::test_source_identity_conversion_and_independent_tdengine_persistence[RAW]",
    ),
    "S-2": (
        "tests/core/protocol/modbus/test_st_26_53_54_point_table_update.py"
        "::test_st_53_success_result_exposes_full_contract_fields_and_generation",
    ),
    "S-3": (
        "tests/e2e/test_storage_quality.py"
        "::test_real_protocol_failure_produces_correct_persisted_quality[BAD]",
    ),
    "S-4": (
        "tests/storage_service/quality/test_wide_quality_filter.py"
        "::test_filtered_query_preserves_null_with_independent_good_quality",
    ),
    "S-5": (
        "tests/storage_service/queries/test_wide_aggregate.py"
        "::test_signed_bigint_min_preserves_negative_64_bit_boundary",
        "tests/storage_service/queries/test_wide_aggregate.py"
        "::test_exact_uint64_max_preserved_across_window",
    ),
    "S-6": (
        "tests/storage_service/queries/test_wide_aggregate.py"
        "::test_large_unsigned_avg_rejects_lossy_float_result",
    ),
    "S-7": (
        "tests/storage_service/queries/test_wide_query_service.py"
        "::test_wide_history_query_pages_without_duplicate_timestamps",
    ),
    "S-8": (
        "tests/collector/publishing/test_batch_nats_real_link.py"
        "::test_jetstream_message_identity_deduplicates_real_publication",
    ),
    "S-9": (
        "tests/storage_service/replay/test_kafka_retry.py"
        "::test_retry_backoff_growth_is_bounded_and_never_raises",
    ),
    "S-10": (
        "tests/e2e/test_three_exit.py"
        "::test_one_generation_reaches_dcems_redis_and_persisted_tdengine",
    ),
    "R-1": (
        "tests/e2e/test_three_exit.py"
        "::test_one_generation_reaches_dcems_redis_and_persisted_tdengine",
    ),
    "R-2": (
        "tests/e2e/test_three_exit.py"
        "::test_one_generation_reaches_dcems_redis_and_persisted_tdengine",
    ),
    "R-3": (
        "tests/e2e/test_storage_quality.py"
        "::test_real_protocol_failure_produces_correct_persisted_quality[UNCERTAIN]",
    ),
    "R-4": (
        "tests/e2e/test_scenario_matrix.py"
        "::test_physical_scenario_reaches_all_three_actual_outlets[E2E-01]",
    ),
    "R-5": (
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_cancelled_redis_reply_cannot_confirm_next_conflict",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_invalidations_expire_value_but_keep_order_across_writers",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_missing_cannot_inherit_a_different_point_table",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_missing_retains_measurement_and_fences_delayed_recovery",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_mixed_batch_fences_only_affected_point",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_nonfinite_value_rejects_entire_redis_batch[-inf]",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_nonfinite_value_rejects_entire_redis_batch[inf]",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_nonfinite_value_rejects_entire_redis_batch[nan]",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_null_with_good_flag_cannot_be_a_valid_measurement",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_quality_fence_expires_without_duplicate_renewal",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_quota_delay_refreshes_sample_without_extending_expiry",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_redis_payload_preserves_scalar[-9223372036854775808]",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_redis_payload_preserves_scalar[1.2e-25]",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_redis_payload_preserves_scalar[18446744073709551615]",
        "tests/sink_service/redis/test_redis_ttl.py" "::test_redis_payload_preserves_scalar[True]",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_redis_payload_preserves_scalar[\\u98ce\\u673a\\n\\u6d4b\\u70b9]",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_staleness_window_sets_absolute_expiry_and_the_key_expires",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_sample_without_staleness_keeps_the_key_permanent",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_stale_on_arrival_sample_never_creates_the_key",
        "tests/sink_service/redis/test_redis_ttl.py::test_expired_key_accepts_a_fresh_sample",
        "tests/sink_service/redis/test_redis_ttl.py::test_older_sample_cannot_roll_back_the_value",
        "tests/sink_service/redis/test_redis_ttl.py"
        "::test_duplicate_confirms_while_identity_conflict_is_settled",
    ),
    "R-6": (
        "tests/sink_service/redis/test_realtime_cache.py"
        "::test_ingress_filters_source_device_and_point_and_negative_caches",
    ),
    "R-7": (
        "tests/e2e/test_scenario_matrix.py"
        "::test_physical_scenario_reaches_all_three_actual_outlets[E2E-06]",
    ),
    "R-8": (
        "tests/e2e/test_recovery.py::test_infrastructure_fault_is_confined_and_recoverable[redis]",
    ),
    "R-9": (
        "tests/e2e/test_runtime_reload.py"
        "::test_cross_module_reload_lifecycle_covers_all_four_states",
    ),
    # --- §8.3 constructed counterexamples ---
    "COUNTER-SWAP": (
        "tests/cross_module/independent_observation/test_constructed_counterexamples.py"
        "::test_swapped_device_identity_is_rejected_before_routing",
    ),
    "COUNTER-WORD-ORDER": (
        "tests/cross_module/independent_observation/test_constructed_counterexamples.py"
        "::test_wrong_word_order_and_swapped_address_payload_cannot_match_truth",
    ),
    "COUNTER-BYPASS": (
        "tests/cross_module/independent_observation/test_constructed_counterexamples.py"
        "::test_bypass_write_without_source_records_never_counts_as_output",
    ),
    "COUNTER-LOOPBACK": (
        "tests/cross_module/independent_observation/test_constructed_counterexamples.py"
        "::test_output_looped_back_as_source_cannot_replace_independent_truth",
    ),
}

# Formal evidence files: every collected test inside these must be claimed.
FORMAL_FILES = (
    "tests/cli/deployment/test_network_commands.py",
    "tests/e2e/",
    "tests/cross_module/independent_observation/",
    "tests/cross_module/configuration_runtime/test_xmod_tc_002_configuration_reload.py",
    "tests/cross_module/common_rpc/test_common_real.py",
    "tests/cross_module/test_xmod_tc_001_003_real.py",
    "tests/cross_module/test_xmod_fault_recovery_real.py",
    "tests/cross_module/test_xmod_tc_004_real.py",
    "tests/sink_service/redis/test_redis_ttl.py",
)

# All XMOD-001/002/003/004 now have formal entrypoints; execution status remains
# separately evidenced, never inferred from collection alone.
DESIGN_TC_GAPS: frozenset[str] = frozenset()


def test_every_formal_tc_keeps_its_collected_entrypoints(collected: set[str]) -> None:
    missing = {
        tc: [node for node in nodes if node not in collected] for tc, nodes in LEDGER.items()
    }
    missing = {tc: nodes for tc, nodes in missing.items() if nodes}
    assert not missing, f"TC entrypoints drifted from the pytest tree: {missing}"


def test_every_formal_test_belongs_to_a_claimed_tc(collected: set[str]) -> None:
    claimed = {node for nodes in LEDGER.values() for node in nodes}
    orphans = sorted(
        node for node in collected if node.startswith(FORMAL_FILES) and node not in claimed
    )
    assert not orphans, f"formal tests without a TC claim: {orphans}"


def test_declared_gap_tcs_stay_unclaimed() -> None:
    """缺口 TC 只能保持登记，不得被非链路测试重新冒名认领。"""
    overlap = DESIGN_TC_GAPS & set(LEDGER)
    assert not overlap, f"gap TCs must not be claimed until real evidence exists: {overlap}"
