"""模块正式 TC → pytest nodeid 追溯存在性门禁，执行状态另行记录。

This is the module-scope TC ↔ nodeid traceability ledger (design chapter 10
per-module formal test cases). It only guards *existence and traceability*:
every formal TC must either keep collected pytest entrypoints in this tree
(LEDGER) or stay registered as a coverage gap (GAPS / MODULE_TC_GAPS with a
readable condition subset key). Execution status (PASS/BLOCKED/NOT_RUN) is
tracked in independent acceptance reports — this file never asserts execution
results. Module-scope tests must not impersonate cross-module (XMOD) or E2E
claims; those live in test_tc_nodeid_ledger.py.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]

ROOT = Path(__file__).resolve().parents[3]

# 与 scripts/ci_gate.py MODULE_SUITES 的键一致的 11 个模块。
EXPECTED_MODULES: tuple[str, ...] = (
    "core",
    "configuration_service",
    "collector",
    "commander",
    "sink_service",
    "storage_service",
    "industrial_gateway",
    "data_generator",
    "energy_manager",
    "cli",
    "contracts",
)

# 每模块设计正式 TC 全集（设计第 10 章）；登记须不重不漏。
FORMAL_TCS: dict[str, tuple[str, ...]] = {
    "core": ("CORE-TC-01", "CORE-TC-02", "CORE-TC-03", "CORE-TC-04"),
    "configuration_service": ("CFG-TC-01", "CFG-TC-02", "CFG-TC-03", "CFG-TC-04"),
    "collector": ("COL-TC-01", "COL-TC-02", "COL-TC-03", "COL-TC-04"),
    "commander": ("CMD-TC-01", "CMD-TC-02", "CMD-TC-03", "CMD-TC-04"),
    "sink_service": ("SINK-TC-01", "SINK-TC-02", "SINK-TC-03", "SINK-TC-04"),
    "storage_service": (
        "STO-TC-001-01",
        "STO-TC-002-01",
        "STO-TC-003-01",
        "STO-TC-004-01",
        "STO-TC-005-01",
        "STO-TC-006-01",
        "STO-TC-007-01",
        "STO-TC-008-01",
        "STO-TC-009-01",
        "STO-TC-010-01",
        "STO-TC-011-01",
    ),
    "industrial_gateway": ("GW-TC-01", "GW-TC-02", "GW-TC-03", "GW-TC-04"),
    "data_generator": ("DG-TC-01", "DG-TC-02", "DG-TC-03", "DG-TC-04"),
    "energy_manager": ("EM-TC-01", "EM-TC-02", "EM-TC-03", "EM-TC-04", "EM-TC-05"),
    "cli": (
        "CLI-TC-01",
        "CLI-TC-02",
        "CLI-TC-03",
        "CLI-TC-04",
        "CLI-TC-05",
        "CLI-TC-06",
        "CLI-TC-07",
    ),
    "contracts": ("COMMON-TC-01", "COMMON-TC-02", "COMMON-TC-03"),
}

# 模块 → 正式 TC → 代表性收集 nodeid（每 TC 1～6 个；真实生产代码驱动优先，
# 禁止纯 mock 自证作为唯一代表）。PARTIAL 的 TC 仍进 LEDGER，未覆盖工况登记
# 在 MODULE_TC_GAPS（键用 "TC/工况子集" 可读标识）。
MODULE_TC_LEDGER: dict[str, dict[str, tuple[str, ...]]] = {
    # --- core：CORE-TC-01 共享配置/领域对象/语义身份；TC-02 三工业协议真实
    # 通信与诊断；TC-03 横切观测非侵入；TC-04 并发/重连/更新/退出收敛 ---
    "core": {
        "CORE-TC-01": (
            "tests/core/configuration/test_runtime_hash.py::test_configuration_hash_is_authoritati"
            "ve",
            "tests/core/configuration/test_shared_domain_and_typed_domain.py"
            "::test_runtime_domain_builds_reference_closure",
            "tests/core/configuration/test_shared_domain_and_typed_domain.py"
            "::test_conflicting_canonical_unit_metadata_rejected",
            "tests/core/domain/test_point.py::test_point_table_keys_must_match_points",
            "tests/core/domain/test_protocol_types.py::test_reject_unrecognized_protocol_types[mod"
            "bus-REAL]",
            "tests/core/domain/test_unit_conversion.py::test_rpm_converts_to_radians_per_second",
        ),
        "CORE-TC-02": (
            "tests/core/protocol/modbus/test_integration.py::test_modbus_read_one_and_native_group"
            "ed_read",
            "tests/core/protocol/ads/test_integration.py::test_real_ads_server_single_read_write_a"
            "nd_batch",
            "tests/core/protocol/iec104/test_integration.py::test_iec104_active_read_and_interroga"
            "tion",
            "tests/core/diagnostic/test_protocol_diag.py::test_check_with_point_records_value_with"
            "out_write",
            "tests/core/protocol/modbus/test_st_26_53_54_point_table_update.py"
            "::test_st_53_success_result_exposes_full_contract_fields_and_generation",
            "tests/core/protocol/iec104/test_st_47_iec104_interrogation.py"
            "::test_st_47_partial_interrogation_times_out_without_false_completion",
        ),
        "CORE-TC-03": (
            "tests/core/lifecycle/test_st_30_observability_assembly.py"
            "::test_st_30_toggle_changes_wrapper_not_business_behavior",
            "tests/core/lifecycle/test_st_30_observability_assembly.py"
            "::test_st_30_exporter_failure_does_not_mutate_protocol_outcome",
            "tests/core/lifecycle/test_observability_registry.py"
            "::test_concurrent_assembly_reuses_handle_and_releases_leases",
            "tests/core/lifecycle/test_grpc_correlation.py::test_unary_unary_binds_metadata_reques"
            "t_id",
        ),
        "CORE-TC-04": (
            "tests/core/lifecycle/test_watchdog.py::test_unhealthy_check_reconnects_once_and_runs_"
            "callback",
            "tests/core/lifecycle/test_watchdog.py::test_st23_failed_reconnect_uses_bounded_expone"
            "ntial_backoff",
            "tests/core/lifecycle/test_executor.py::test_conflicting_workers_raises_and_keeps_old_"
            "pool",
            "tests/core/lifecycle/test_runtime_reload.py::test_same_config_hash_is_unchanged_witho"
            "ut_rebuilding",
            "tests/core/lifecycle/test_runtime_reload.py::test_activation_failure_discards_candida"
            "te_without_switching",
            "tests/core/lifecycle/test_async_log_shutdown.py::test_concurrent_stop_closes_targets_"
            "once",
        ),
    },
    # --- configuration_service：CFG-TC-01 启动/服务健康/自身配置；TC-02 查询
    # 当前完整类型化业务配置；TC-03 原子维护配置资源；TC-04 检查/备份/恢复 ---
    "configuration_service": {
        "CFG-TC-01": (
            "tests/configuration_service/resources/test_current_sqlite_grpc.py::test_bootstrap_rel"
            "oad_keeps_last_valid_config",
            "tests/configuration_service/schema/test_current_seed_initialization.py"
            "::test_invalid_seed_never_exposes_partial_live_database",
            "tests/configuration_service/schema/test_current_seed_initialization.py"
            "::test_startup_rejects_legacy_database_without_migration",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_shipped_database_info_and_check_via_real_rpc",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_admin_bearer_is_required_for_management_rpcs",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_common_get_config_reload_watch_bootstrap_semantics",
        ),
        "CFG-TC-02": (
            "tests/configuration_service/resources/test_current_sqlite_grpc.py::test_all_view_sche"
            "mas_over_grpc",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_source_resource_crud_and_hash_evolution_over_actual_grpc",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_view_content_change_moves_the_global_hash_via_real_grpc",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_configuration_read_rpc_does_not_change_global_hash",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_configuration_rejects_nonexistent_runtime_identity_via_real_rpc",
            "tests/configuration_service/runtime_config/test_energy_manager_assembly.py"
            "::test_valid_service_assembles_full_typed_snapshot",
        ),
        "CFG-TC-03": (
            "tests/configuration_service/resources/test_current_sqlite_grpc.py::test_concurrent_mu"
            "tation_replay_and_lock_conflict",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_update_resources_is_all_or_nothing_over_actual_grpc",
            "tests/configuration_service/resources/test_restore_mutation_safety.py"
            "::test_nonfinite_real_mutation_rejected_atomically",
            "tests/configuration_service/runtime_config/test_energy_manager_assembly.py"
            "::test_invalid_energy_manager_graph_rolls_back_the_whole_update",
            "tests/configuration_service/resources/test_sink_physical_ownership.py"
            "::test_two_services_on_the_same_redis_endpoint_are_rejected",
            "tests/configuration_service/resources/test_sink_gateway_task_identity.py"
            "::test_sink_gateway_target_rejects_cross_farm_task",
        ),
        "CFG-TC-04": (
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_database_export_restore_roundtrip_via_real_rpc",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py"
            "::test_database_restore_rejects_invalid_stream_without_mutation",
            "tests/configuration_service/resources/test_restore_concurrency.py"
            "::test_swap_serializes_reads_between_old_and_new_database",
            "tests/configuration_service/resources/test_restore_concurrency.py"
            "::test_concurrent_restores_leave_one_complete_database",
            "tests/configuration_service/resources/test_restore_mutation_safety.py"
            "::test_restore_post_replace_verification_failure_rolls_back",
        ),
    },
    # --- collector：COL-TC-01 真实设备连接采集发布；TC-02 任务与配置安全管理；
    # TC-03 诊断与运行指标；TC-04 故障隔离与生命周期恢复 ---
    "collector": {
        "COL-TC-01": (
            "tests/collector/acquisition/test_acquisition_runtime.py"
            "::test_poll_starts_and_stops_with_owned_session",
            "tests/collector/publishing/test_batch_builder.py"
            "::test_split_order_unique_identities_and_update_site",
            "tests/collector/publishing/test_publisher.py"
            "::test_reliable_uses_jetstream_with_stable_nats_msg_id",
            "tests/collector/publishing/test_reliable_outbox.py"
            "::test_restart_replays_and_publishes_exactly_once",
            "tests/collector/publishing/test_batch_nats_real_link.py"
            "::test_reliable_source_puback_is_observed_in_real_jetstream",
            "tests/collector/publishing/test_batch_nats_real_link.py"
            "::test_jetstream_message_identity_deduplicates_real_publication",
        ),
        "COL-TC-02": (
            "tests/collector/configuration/test_collector_hot_reload_real_protocol.py"
            "::test_point_table_change_is_applied_against_a_real_modbus_peer",
            "tests/collector/configuration/test_collector_hot_reload_real_protocol.py"
            "::test_unchanged_plan_keeps_the_live_real_session",
            "tests/collector/acquisition/test_switch_task_state.py"
            "::test_point_table_change_replaces_session_without_mixing_identity",
            "tests/collector/configuration/test_static_signature.py"
            "::test_identity_change_is_restart_requiring",
            "tests/collector/configuration/test_rpc_authorization.py"
            "::test_query_role_cannot_reach_control_or_config_scope",
            "tests/collector/configuration/test_wide_row_limits.py"
            "::test_runtime_payload_above_the_static_floor_is_wholly_rejected_and_not_persisted",
        ),
        "COL-TC-03": (
            "tests/collector/acquisition/test_telemetry.py"
            "::test_empty_window_omits_unobserved_metrics",
            "tests/collector/acquisition/test_telemetry.py"
            "::test_cumulative_and_observed_window_are_distinct",
            "tests/collector/acquisition/test_metrics_emitter.py"
            "::test_fixed_window_reports_only_observed_counts",
            "tests/collector/publishing/test_metrics_nats_real_link.py"
            "::test_fixed_window_metrics_message_is_delivered_over_real_nats",
            "tests/collector/publishing/test_publisher_sample_evidence.py"
            "::test_evidence_is_bounded_and_diagnostics_filter_by_device",
        ),
        "COL-TC-04": (
            "tests/collector/acquisition/test_acquisition_runtime.py"
            "::test_stop_intent_does_not_start_protocol_session",
            "tests/collector/acquisition/test_acquisition_runtime.py"
            "::test_health_timeout_never_reopens_unsettled_session",
            "tests/collector/acquisition/test_switch_task_state.py"
            "::test_failed_runtime_policy_rolls_back_the_acquisition_plan",
            "tests/collector/publishing/test_reliable_outbox.py::test_whole_acquisition_event_is_a"
            "tomic",
            "tests/collector/publishing/test_batch_pipeline_load.py"
            "::test_realtime_30_devices_10hz_load_counts_close_and_tasks_released",
            "tests/collector/publishing/test_batch_pipeline_load.py"
            "::test_reliable_30_devices_load_has_no_silent_loss",
        ),
    },
    # --- commander：CMD-TC-01 生命周期与在途责任；TC-02 安全受理执行审计；
    # TC-03 查询设备/变量/命令状态；TC-04 安全更新配置确认生效 ---
    "commander": {
        "CMD-TC-01": (
            "tests/commander/audit/test_event_repository.py"
            "::test_recover_all_unfinished_commands_are_conservatively_unknown",
            "tests/commander/audit/test_event_repository.py"
            "::test_recovery_survives_process_restart_with_real_reopen",
            "tests/commander/audit/test_persistence_service_health.py"
            "::test_stop_reports_persistence_queue_when_drain_times_out",
            "tests/commander/execution/test_r1f1_control_safety.py"
            "::test_close_during_durable_admission_terminalizes_accepted_commands",
            "tests/commander/audit/test_recovery_repository.py"
            "::test_unknown_retained_until_settlement_and_audit",
            "tests/commander/execution/test_gateway_simulation_session.py"
            "::test_kill_during_gateway_write_and_reconcile",
        ),
        "CMD-TC-02": (
            "tests/commander/admission/test_request_idempotency_real_sqlite.py"
            "::test_same_caller_same_id_same_content_executes_once",
            "tests/commander/admission/test_request_idempotency_real_sqlite.py"
            "::test_persistence_outage_fails_admission_without_field_io",
            "tests/commander/execution/test_queued_executor.py"
            "::test_fifo_order_within_one_device_and_parallel_devices",
            "tests/commander/execution/test_queued_executor.py"
            "::test_write_timeout_marks_unknown_blocks_device_and_retains_permit",
            "tests/commander/audit/test_sqlite_writer_concurrency.py"
            "::test_memory_t2_is_recorded_before_any_native_write",
            "tests/commander/audit/test_audit_delivery.py"
            "::test_publishes_in_event_seq_order_and_marks_outbox",
        ),
        "CMD-TC-03": (
            "tests/commander/execution/test_unknown_settlement.py"
            "::test_recovered_unknown_becomes_io_settled_only_after_release",
            "tests/commander/execution/test_unknown_settlement.py"
            "::test_blocked_recovered_device_rejects_new_control_until_released",
            "tests/commander/admission/test_auth.py::test_scalar_value_unset_and_bytes_rejected",
        ),
    },
    # --- sink_service：SINK-TC-01 实时派发 Redis/Modbus/Gateway；TC-02 可靠
    # 历史交付/确认/故障恢复；TC-03 配置与 Delivery 生命周期；TC-04 指标与诊断 ---
    "sink_service": {
        "SINK-TC-01": (
            "tests/sink_service/test_realtime_real_link.py"
            "::test_realtime_batch_lands_in_real_redis_through_real_nats",
            "tests/sink_service/redis/test_redis_ttl.py"
            "::test_older_sample_cannot_roll_back_the_value",
            "tests/sink_service/modbus/test_modbus_output.py"
            "::test_float32be_word_order_quality_codes_and_register_mapping",
            "tests/sink_service/modbus/test_modbus_output.py"
            "::test_out_of_order_sample_never_rolls_back_the_image",
            "tests/sink_service/delivery/test_output_policy.py::test_stale_sample_is_dropped",
            "tests/sink_service/delivery/test_realtime_outlet_faults.py"
            "::test_lease_expiry_rejects_writes_and_reacquire_rebuilds_the_outlet",
        ),
        "SINK-TC-02": (
            "tests/sink_service/delivery/test_jetstream_dlq_real.py::test_durable_redelivery_retai"
            "ns_one_complete_dlq_batch",
            "tests/sink_service/kafka/test_kafka_wide.py::test_one_device_record_with_complete_poi"
            "nts",
            "tests/sink_service/kafka/test_kafka_wire_parity.py"
            "::test_wide_wire_has_the_frozen_fourteen_member_envelope",
            "tests/sink_service/delivery/test_capacity_audit_shutdown.py"
            "::test_caller_cancel_does_not_ack_or_close_unsettled_work",
            "tests/sink_service/test_history_error_classification.py"
            "::test_permanent_and_transient_os_errors_are_distinct",
        ),
        "SINK-TC-03": (
            "tests/sink_service/test_worker_process_ipc.py"
            "::test_ipc_request_correlation_and_generation_fence",
            "tests/sink_service/test_worker_process_ipc.py::test_worker_exit_is_confirmed_before_r"
            "elease",
            "tests/sink_service/modbus/test_modbus_target_wiring.py"
            "::test_modbus_delivery_from_runtime_dto_starts_a_real_server",
            "tests/sink_service/delivery/test_current_config_scalar.py"
            "::test_sink_grpc_concurrency_decodes_sqlite_uint64",
        ),
        "SINK-TC-04": (
            "tests/sink_service/test_service_status_diagnostics.py"
            "::test_metrics_snapshot_omits_unknown_gauges_instead_of_zero",
            "tests/sink_service/test_service_status_diagnostics.py"
            "::test_replay_starvation_alarm_latches_once_and_clears_on_progress",
            "tests/sink_service/test_service_status_diagnostics.py"
            "::test_diagnose_is_read_only_and_labels_unproven_target_not_run",
            "tests/sink_service/test_watch_stream.py"
            "::test_watch_first_frame_carries_current_status",
            "tests/sink_service/test_watch_stream.py"
            "::test_slow_consumer_sees_contiguous_frames_without_false_gaps",
            "tests/sink_service/test_watch_stream.py"
            "::test_permission_revocation_aborts_stream_on_next_frame",
        ),
    },
    # --- storage_service：STO-TC-001-01～011-01 ---
    "storage_service": {
        "STO-TC-001-01": (
            "tests/storage_service/ingestion/test_wide_record.py"
            "::test_record_is_one_complete_device_row_in_physical_column_order",
            "tests/storage_service/ingestion/test_record_identity_fence.py"
            "::test_same_record_id_different_content_blocks",
            "tests/storage_service/ingestion/test_wide_ingestion.py"
            "::test_conflicting_duplicate_record_id_blocks_without_commit",
            "tests/storage_service/ingestion/test_kafka_real.py"
            "::test_commit_timeout_replay_restart_and_rebalance_recovery",
        ),
        "STO-TC-002-01": (
            "tests/storage_service/schema/test_semantic_repin.py"
            "::test_repin_retains_old_and_new_semantic_device_versions",
            "tests/storage_service/schema/test_wide_schema.py"
            "::test_semantic_identity_and_type_changes_produce_distinct_table_families",
            "tests/storage_service/schema/test_wide_ddl.py"
            "::test_subtable_identity_includes_data_level_and_schema_fingerprint[business-3]",
            "tests/storage_service/ingestion/test_missing_wide_table_real.py"
            "::test_registered_schema_fingerprint_mismatch_is_schema_conflict[plain]",
        ),
        "STO-TC-003-01": (
            "tests/storage_service/ingestion/test_backend_multitable_real.py"
            "::test_same_family_multi_device_single_execute_with_complete_rows_and_tags",
            "tests/storage_service/ingestion/test_backend_multitable_real.py"
            "::test_partial_success_after_real_execute_is_unknown_and_not_committed",
            "tests/storage_service/ingestion/test_backend_multitable_real.py"
            "::test_execute_timeout_fences_all_tables_without_offset_and_cleans_connection",
        ),
        "STO-TC-004-01": (
            "tests/storage_service/queries/test_wide_query_service.py"
            "::test_wide_history_query_pages_without_duplicate_timestamps",
            "tests/storage_service/quality/test_wide_quality_filter.py"
            "::test_filtered_pages_do_not_skip_first_qualifying_lookahead",
            "tests/storage_service/queries/test_wide_export.py"
            "::test_grouped_export_quota_failure_cannot_publish_partial_artifact",
            "tests/storage_service/ingestion/test_no_legacy_history_paths.py"
            "::test_servicer_exposes_grouped_samples_and_no_legacy_point_query",
        ),
        "STO-TC-005-01": (
            "tests/storage_service/queries/test_wide_aggregate.py"
            "::test_signed_bigint_min_preserves_negative_64_bit_boundary",
            "tests/storage_service/queries/test_wide_aggregate.py"
            "::test_exact_uint64_max_preserved_across_window",
            "tests/storage_service/queries/test_wide_aggregate.py"
            "::test_large_unsigned_avg_rejects_lossy_float_result",
            "tests/storage_service/queries/test_wide_aggregate.py"
            "::test_bad_uncertain_and_not_collected_are_excluded_from_good_count",
            "tests/storage_service/queries/test_d5_explicit_quality_aggregate.py"
            "::test_explicit_non_good_quality_participates_in_aggregate[count-1-2]",
        ),
        "STO-TC-006-01": (
            "tests/storage_service/replay/test_replay_visibility.py"
            "::test_query_discards_result_when_replay_starts_midread",
            "tests/storage_service/replay/test_kafka_replay_gate.py"
            "::test_empty_assignment_does_not_expose_history_as_ready",
            "tests/storage_service/replay/test_kafka_retry.py"
            "::test_commit_timeout_replays_original_cursor",
        ),
        "STO-TC-007-01": (
            "tests/storage_service/ingestion/test_storage_capacity_publisher.py"
            "::test_storage_capacity_publisher",
            "tests/storage_service/ingestion/test_tdengine_wide_probe.py"
            "::test_td01_single_table_native_baseline",
        ),
        "STO-TC-008-01": (
            "tests/storage_service/ingestion/test_backend_multitable_real.py"
            "::test_farm_schema_and_data_level_never_share_one_execute",
        ),
        "STO-TC-009-01": (
            "tests/storage_service/lifecycle/test_reload_restart_decision.py"
            "::test_storage_reload_restart_decision[hash-False]",
            "tests/storage_service/lifecycle/test_reload_restart_decision.py"
            "::test_storage_reload_restart_decision[farm-True]",
        ),
        "STO-TC-010-01": (
            "tests/storage_service/replay/test_partition_offsets.py"
            "::test_revoked_generation_cannot_confirm_or_mutate_replacement",
            "tests/storage_service/replay/test_kafka_retry.py"
            "::test_rebalance_during_processing_blocks_old_commit_and_seek",
            "tests/storage_service/ingestion/test_kafka_real.py"
            "::test_commit_timeout_replay_restart_and_rebalance_recovery",
        ),
        "STO-TC-011-01": (
            "tests/storage_service/queries/test_wide_active_query_metrics.py"
            "::test_wide_query_reports_inflight_and_releases_slot",
        ),
    },
    # --- industrial_gateway：GW-TC-01 协议服务与设备状态可见；TC-02 现场工业
    # 指令安全转发；TC-03 实例生命周期与配置；TC-04 诊断监视指标 ---
    "industrial_gateway": {
        "GW-TC-01": (
            "tests/industrial_gateway/modbus/test_modbus_server_interop.py"
            "::test_read_write_areas_and_batch",
            "tests/industrial_gateway/modbus/test_modbus_server_interop.py"
            "::test_write_authorization_is_enforced",
            "tests/industrial_gateway/ads/test_ads_server_interop.py"
            "::test_ads_independent_process_wire_and_reconnect",
            "tests/industrial_gateway/iec104/test_iec104_server_interop.py"
            "::test_gi_reports_quality_until_genuine_value",
            "tests/industrial_gateway/variables/test_variable_store.py"
            "::test_update_many_reports_per_item_results_and_keeps_successes",
            "tests/industrial_gateway/variables/test_variable_leases.py"
            "::test_batch_preflight_blocks_all_values_before_mutation",
        ),
        "GW-TC-02": (
            "tests/industrial_gateway/modbus/test_modbus_server_interop.py::test_repeated_multi_wr"
            "ites_emit_per_point_events",
            "tests/industrial_gateway/variables/test_forwarder.py"
            "::test_rejected_is_distinct_from_unknown_and_not_retried",
            "tests/industrial_gateway/variables/test_forwarder.py"
            "::test_settlement_uncertain_rpc_failure_stays_unknown[StatusCode.UNAVAILABLE]",
            "tests/industrial_gateway/lifecycle/test_generator_rpc_client.py"
            "::test_get_execution_whitelists_states_and_validates_echoed_request_id",
            "tests/industrial_gateway/control/test_simulation_controller.py"
            "::test_accepted_then_pending_then_applied_evidence_promotion",
            "tests/industrial_gateway/iec104/test_iec104_server_interop.py"
            "::test_direct_command_ack_is_capture_not_physical_completion",
        ),
        "GW-TC-03": (
            "tests/industrial_gateway/lifecycle/test_server_lifecycle.py"
            "::test_stop_desired_never_recovers",
            "tests/industrial_gateway/lifecycle/test_server_lifecycle.py"
            "::test_failure_then_recovery_with_released_resources",
            "tests/industrial_gateway/control/test_token_security_schema.py"
            "::test_disabled_control_rejects_active_mappings",
        ),
        "GW-TC-04": (
            "tests/industrial_gateway/lifecycle/test_observability.py"
            "::test_snapshot_exposes_nine_named_metrics_with_units",
            "tests/industrial_gateway/lifecycle/test_observability.py"
            "::test_events_are_bounded_filtered_and_paginated",
        ),
    },
    # --- data_generator：DG-TC-01 持续生成发布；TC-02 历史回放；TC-03 配置/任务/
    # 生命周期；TC-04 诊断监视 ---
    "data_generator": {
        "DG-TC-01": (
            "tests/data_generator/models/test_bess.py::test_energy_bookkeeping_per_step_conservati"
            "on",
            "tests/data_generator/models/test_turbine.py"
            "::test_electrical_energy_balance_active_plus_losses_equals_shaft",
            "tests/data_generator/scenarios/test_batch_contract.py::test_empty_batch_is_rejected",
            "tests/data_generator/control/test_gateway_writer_token.py"
            "::test_authenticated_gateway_lease_and_update",
            "tests/data_generator/scenarios/test_output_backpressure.py"
            "::test_logical_timeout_is_unknown_and_quarantines_gateway",
        ),
        "DG-TC-02": (
            "tests/data_generator/replay/test_replay_schedule.py::test_unsorted_and_empty_replay_p"
            "reserves_source_events",
            "tests/data_generator/replay/test_history_reader.py"
            "::test_shipped_demo_csv_reads_three_records_in_order",
            "tests/data_generator/replay/test_history_reader.py"
            "::test_unmapped_point_and_bad_value_rejected",
            "tests/data_generator/replay/test_replay_schedule.py"
            "::test_equal_timestamps_ordered_by_source_line",
            "tests/data_generator/replay/test_replay_schedule.py"
            "::test_deadline_scales_elapsed_source_time_by_speed",
        ),
        "DG-TC-03": (
            "tests/data_generator/scenarios/test_pure_generator_settings.py"
            "::test_settings_derive_from_plan_without_configuration_transport",
        ),
        "DG-TC-04": (
            "tests/data_generator/models/test_metrics.py"
            "::test_empty_window_emits_no_percentile_series_not_zero_p99",
            "tests/data_generator/scenarios/test_proto_descriptor.py"
            "::test_common_service_has_nine_frozen_methods",
        ),
    },
    # --- energy_manager：EM-TC-01 电厂自动功率控制；TC-02 远程控制与服务管理；
    # TC-03 控制数据监视；TC-04 配置变更与安全生效；TC-05 启动/关闭/故障恢复 ---
    "energy_manager": {
        "EM-TC-01": (
            "tests/energy_manager/test_domain_control.py::test_pi_pid_anti_windup",
            "tests/energy_manager/test_allocation_algorithms.py"
            "::test_design_example_equal_increment_matches_frozen_numbers",
            "tests/energy_manager/test_allocation_algorithms.py"
            "::test_design_example_smoothing_residual_and_redispatch",
            "tests/energy_manager/test_optimization_objectives.py"
            "::test_min_squared_adjustment_matches_water_level_solution",
            "tests/energy_manager/test_p0_regressions.py"
            "::test_p0_w02_w03_partial_participation_filters_weights_and_keeps_contribution",
            "tests/energy_manager/test_signal_pipeline.py::test_lowpass_matches_first_order_formul"
            "a",
        ),
        "EM-TC-02": (
            "tests/energy_manager/test_runtime_service.py"
            "::test_real_grpc_control_watch_and_scope_separation",
            "tests/energy_manager/test_runtime_service.py"
            "::test_remote_enable_and_target_with_valid_measurements",
        ),
        "EM-TC-03": (
            "tests/energy_manager/test_watch_isolation.py"
            "::test_device_subscription_keeps_only_authorized_devices",
            "tests/energy_manager/test_watch_isolation.py::test_farm_statistics_never_crosses_farm"
            "s",
            "tests/energy_manager/test_watch_revoke.py"
            "::test_revoked_device_subscription_terminates_with_permission_denied",
            "tests/energy_manager/test_watch_revoke.py"
            "::test_revoke_releases_listener_resources_on_stream_end",
        ),
        "EM-TC-05": (
            "tests/energy_manager/test_runtime_service.py::test_process_death_before_receipt",
            "tests/energy_manager/test_runtime_service.py"
            "::test_configuration_unavailable_then_recovery_assembles",
            "tests/energy_manager/test_runtime_service.py"
            "::test_incomplete_physical_model_fails_closed",
            "tests/energy_manager/test_runtime_service.py"
            "::test_dependency_outage_is_visible_and_shutdown_converges",
            "tests/energy_manager/test_runtime_service.py"
            "::test_unknown_batch_survives_restart_until_complete_settlement[False]",
            "tests/energy_manager/test_runtime_service.py"
            "::test_unknown_batch_survives_restart_until_complete_settlement[True]",
        ),
    },
    # --- cli：CLI-TC-01 进入 CLI 并执行命令；TC-02 管理业务容器与服务配置；
    # TC-03～07 剩余工况见 GAPS ---
    "cli": {
        "CLI-TC-01": (
            "tests/cli/deployment/test_cli_interactive.py::test_single_command_help_is_available",
            "tests/cli/deployment/test_cli_interactive.py"
            "::test_interactive_nested_help_uses_real_parameter_schema",
            "tests/cli/deployment/test_cli_interactive.py"
            "::test_interactive_malformed_quote_does_not_execute",
            "tests/cli/deployment/test_cli_interactive.py::test_interactive_exit[exit]",
        ),
        "CLI-TC-02": (
            "tests/cli/deployment/test_current_cli_contract.py"
            "::test_service_compose_rejects_nonbusiness_and_unsafe_actions[up-configuration]",
            "tests/cli/deployment/test_current_cli_contract.py"
            "::test_deploy_all_selects_only_services_present_in_compose",
            "tests/cli/deployment/test_current_cli_contract.py"
            "::test_deploy_rejects_gateway_role_crossed_industrial_networks",
            "tests/cli/deployment/test_current_cli_contract.py"
            "::test_restore_rejects_symlink_backup_before_rpc",
        ),
        "CLI-TC-03": ("tests/cli/deployment/test_rpc_commands.py::test_interfaces",),
        "CLI-TC-04": ("tests/cli/deployment/test_rpc_commands.py::test_submit_once",),
        "CLI-TC-05": ("tests/cli/deployment/test_rpc_commands.py::test_common_call",),
        "CLI-TC-07": ("tests/cli/deployment/test_rpc_commands.py::test_watch_gap",),
    },
    # --- contracts：COMMON-TC-01 服务发现/指标/事件/诊断；TC-02 生效配置查询与
    # 安全加载；TC-03 Watch 订阅与状态交叉验证 ---
    "contracts": {
        "COMMON-TC-01": (
            "tests/contracts/test_six_module_common_rpc.py"
            "::test_registration_exposes_all_nine_common_rpcs[collector]",
            "tests/contracts/test_service_matrix.py::test_rpc_total_is_72",
            "tests/contracts/test_service_matrix.py"
            "::test_rpc_name_io_types_and_streaming[windhub.common.v1.CommonService.GetMetrics]",
            "tests/contracts/test_message_semantics.py"
            "::test_diagnose_response_expresses_stage_evidence_time_source_limits",
        ),
        "COMMON-TC-02": (
            "tests/contracts/test_service_matrix.py::test_rpc_total_is_72",
            "tests/contracts/test_six_module_common_rpc.py"
            "::test_get_config_is_typed_and_agrees_with_status[collector]",
            "tests/contracts/test_six_module_common_rpc.py"
            "::test_reload_four_states_are_reported_accurately[commander]",
            "tests/contracts/test_current_rpc_surface.py"
            "::test_get_config_returns_typed_any_and_global_hash",
            "tests/contracts/test_current_rpc_surface.py"
            "::test_reload_config_lives_only_on_common_service",
        ),
        "COMMON-TC-03": (
            "tests/contracts/test_six_module_common_rpc.py"
            "::test_watch_first_frame_change_and_illegal_requests[collector]",
            "tests/contracts/test_six_module_common_rpc.py::test_watch_capacity_is_bounded",
            "tests/contracts/test_six_module_common_rpc.py::test_concurrent_reload_while_watching",
            "tests/contracts/test_six_module_common_rpc.py"
            "::test_revoked_credentials_end_the_watch_stream[commander]",
            "tests/contracts/test_current_rpc_surface.py"
            "::test_watch_frame_carries_sequence_hash_gap_and_any_payload",
        ),
    },
}

# 保留集中验收 74 个原始工况标识。V 已定位验证入口，P 仍有缺项，E 需隔离联测。
# 三类均为 OPEN。仅在独立复测证据与候选 SHA 对齐后才可逐项核销。
MODULE_TC_GAPS: dict[str, dict[str, str]] = {
    "core": {
        "CORE-TC-03/http-correlation": (
            "P HTTP 并发关联、异常恢复见 test_http_context，尚缺 OpenTelemetry 父 Span 传播。"
        ),
        "CORE-TC-04/ST-27-watchdog-cache": (
            "V test_watchdog_reconnect_preserves_modbus_read_plan 检查独立会话、"
            "静态读计划和点表代次。"
        ),
    },
    "configuration_service": {
        "CFG-TC-01/bootstrap-validation": (
            "V test_bootstrap_rejects_foreign_identity 与 test_bootstrap_rejects_alias_and_does_no"
            "t_fallback_on_dns_failure 覆盖身份、地址和建连失败。"
        ),
        "CFG-TC-02/hash-recompute-and-views": (
            "V test_snapshot_consistency 独立复算正式 View 全集，并在 DTO 组装后、"
            "Hash 计算前提交 WAL 写事务。"
        ),
        "CFG-TC-02/runtime-config-positive-dto": (
            "V test_runtime_dtos_match_the_same_database_revision 逐类核对实际 gRPC、身份、"
            "分支及 Hash。"
        ),
        "CFG-TC-02/EM-model-matrix": (
            "V test_energy_manager_assembly 新增圆域、风光模型、优化器权重和 PFR 边界。"
            "需复核与运行时一致性。"
        ),
        "CFG-TC-03/legacy-em-blob": (
            "V test_mode_rejects_unknown_or_duplicate_wire_fields 覆盖未知字段和重复序列化。"
        ),
        "CFG-TC-03/ownership-alias-gap": (
            "P 物理端点共享额度不可按 Topic 拆分。跨目标无可信映射的 hostname/IP 别名仍未识别。"
        ),
        "CFG-TC-04/restore-effect": (
            "V test_xmod_tc_002_configuration_reload 对照 Restore 前后活动资源、"
            "Hash 和显式 Reload。"
        ),
    },
    "collector": {
        "COL-TC-01/protocol-readback-reconcile": (
            "P test_collector_hot_reload_real_protocol 独立读寄存器核对值、原始字节、身份、"
            "质量和时标，仍需对账 NATS SampleBatch。"
        ),
        "COL-TC-02/reload-remaining-states": (
            "V test_reload_four_states_are_reported_accurately[collector] 走正式 RPC 和受控配置源"
            "，实际 Modbus 会话切换另验。"
        ),
        "COL-TC-02/common-rpc-surface": (
            "P Common 查询和控制鉴权已有用例，仍需逐一执行专属十一项及核对副作用。"
        ),
        "COL-TC-03/diagnose-egress": (
            "P test_telemetry_cursor_and_diagnosis_do_not_mutate_intent 核对 NATS 分段和任务意图，"
            "设备读与编码及写计数待联测。"
        ),
        "COL-TC-03/watch-egress": (
            "P test_watch_first_frame_change_and_illegal_requests 已有强类型和取消，"
            "仍缺 Collector 慢消费 Gap。"
        ),
        "COL-TC-03/metrics-egress": (
            "V test_telemetry_cursor_and_diagnosis_do_not_mutate_intent 核对单位、窗口、"
            "游标快照及过滤条件绑定。"
        ),
        "COL-TC-04/cold-start-not-ready": (
            "V test_no_business_server_before_configuration[collector] 观察配置中断重试与取消，"
            "禁止提前建服。"
        ),
        "COL-TC-04/sigterm-drain": (
            "E SIGTERM 在途采集、NATS drain 和原生 I/O 须在独立进程注入并核对退出证据。"
        ),
        "COL-TC-04/UR07-E01-E02": ("P 冷启动重试已补，仍需恢复后服务可用性和故障关闭记录。"),
    },
    "commander": {
        "CMD-TC-01/cold-start-not-ready": (
            "P test_unavailable_startup 核对配置不可达，未确认控制权的运行态仍需验证。"
        ),
        "CMD-TC-01/late-write": ("E F-08 需独立 Gateway、DG、Commander 进程及迟到写真实对账。"),
        "CMD-TC-01/sigterm-native-io": (
            "E SIGTERM 在途写须独立协议对端、进程与原生 I/O 退出证据。"
        ),
        "CMD-TC-02/real-protocol-write-proof": (
            "E 需以独立软件对端核对三协议写次数、顺序及重复请求零新增写。"
        ),
        "CMD-TC-02/audit-jetstream-ack": (
            "V test_commander_audit_replay_has_one_persisted_event 跨连接重投、"
            "独立读回及错误 PubAck 拒绝。"
        ),
        "CMD-TC-02/writer-exclusion": ("E 实例交替期间须证明旧写排除及单写者独占。"),
        "CMD-TC-03/query-rpc-surface": (
            "P test_commander_query_pages_match_cli_without_command_submission 核对分页、可写点、"
            "修订，结果各态和工业写计数仍缺。"
        ),
        "CMD-TC-04": ("P Common 四态已有受控配置源测试，仍缺真实点表切换、FIFO 竞争和旧命令解释。"),
    },
    "sink_service": {
        "SINK-TC-01/RE-02-gateway-real-g1": (
            "P test_sink_gateway_leases 使用正式 Sink 和 Gateway RPC 及受控监听器，"
            "独立 G1 进程仍需验证。"
        ),
        "SINK-TC-01/update-variables-no-commander": (
            "V test_sink_lease_partial_update_and_stale_generation 捕获误转发并核对写事件队列。"
        ),
        "SINK-TC-01/redis-quality-coverage": (
            "P test_redis_ttl 新增坏质量和不确定质量读回，仍缺非实时调度入口。"
        ),
        "SINK-TC-02/jetstream-durable": (
            "P 已有 Durable 重投与 ACK 及分片，完整 Engine 消费仍缺。"
        ),
        "SINK-TC-02/kafka-acks-all": (
            "P test_kafka_storage_commit 覆盖真实 KafkaOutput 确认，"
            "单副本不能证明多副本故障下 ISR 行为。"
        ),
        "SINK-TC-02/dlq-persist": (
            "V test_dead_letter_survives_dedicated_broker_restart 独占容器重启后核对分片、摘要、"
            "源 ACK。"
        ),
        "SINK-TC-02/consume-not-tdengine": (
            "V test_kafka_storage_commit 暂停原生 DML，分别核对生产确认和消费位点。"
        ),
        "SINK-TC-03/reload-states": (
            "P Common 四态和活动 Hash 已登记，仍缺真实交付资源切换与旧代关闭。"
        ),
        "SINK-TC-03/UR07-E01-E02": (
            "P test_unavailable_startup 核对无配置重试，未知交付重启后幂等恢复仍缺。"
        ),
        "SINK-TC-03/watchdog-stop": ("P Engine 调度停止有证据，Watchdog 周期内 STOP 持久性仍缺。"),
    },
    "storage_service": {
        "STO-TC-001-01/combined-chain": (
            "V test_kafka_storage_commit 在 DML 前阻断，恢复后对账 Kafka 提交位点、"
            "SQL 行数及每行 500 个点。"
        ),
        "STO-TC-002-01/cold-repin-readback": (
            "P 离线恢复链可重读历史值，冷启动重 pin 仍需逐版本旧行对照。"
        ),
        "STO-TC-003-01/kafka-ack-link": (
            "V test_kafka_storage_commit 串联 KafkaOutput、KafkaStorageConsumer、"
            "WideIngestion 与 TDengine。"
        ),
        "STO-TC-004-01/window-and-export-job": (
            "P test_range_limit_and_farm_cursor_rejected_before_io 已补时间窗；导出受理、"
            "终态和失败清理仍缺。"
        ),
        "STO-TC-004-01/sql-grpc-reconcile": (
            "E 真实 SQL 与正式 gRPC 跨页、导出文件仍需按全字段和行序对账。"
        ),
        "STO-TC-005-01/sql-reference": (
            "P test_wide_aggregate 增补 SQLite 四种聚合独立参考和布尔拒绝，"
            "仍需 TDengine 高精度对账。"
        ),
        "STO-TC-006-01/backup-restore": (
            "V test_full_offline_recovery_chain_a_to_e 和 test_instance_ledger_backup 已存在，"
            "须真实 taosdump、隔离卷与目标库。"
        ),
        "STO-TC-006-01/recovery-time-baseline": (
            "P 已记录重启到隔离及正确读回，仍缺故障注入至检测、完整离线恢复耗时。"
        ),
        "STO-TC-007-01/p3-workload": (
            "P test_formal_600s_capacity_30x500x10hz 已有真实负载，须核对持续速率、积压与提交边界。"
        ),
        "STO-TC-008-01/read-isolation": (
            "V test_kafka_storage_commit 用相同设备及时标、不同场值独立读回，并拒绝跨场游标。"
        ),
        "STO-TC-009-01/hash-resource-consistency": (
            "P Common 四态及 restart 决策已有，真实资源与在途代际一致性仍缺。"
        ),
        "STO-TC-010-01/recovery-time": (
            "V test_commit_timeout_replay_restart_and_rebalance_recovery 增补真实 Broker 停止到后"
            "续位点提交计时。"
        ),
        "STO-TC-011-01/performance-distribution": (
            "P test_wide_active_query_metrics 增补排队取消和超时回收，仍缺真实分页、聚合、"
            "导出分位数。"
        ),
    },
    "industrial_gateway": {
        "GW-TC-01/grpc-inbound-chain": (
            "P test_sink_gateway_leases 覆盖 STOP 下租约和失效令牌及零写事件，"
            "尚缺并发读一致性证据。"
        ),
        "GW-TC-01/partial-update-rpc": (
            "V test_sink_lease_partial_update_and_stale_generation 逐点错误保留成功项。"
        ),
        "GW-TC-02/protocol-to-commander-chain": (
            "E 已有 Modbus 路由与写事件，仍须真实 Commander 提交和结果对账。"
        ),
        "GW-TC-02/fc15-16-per-point": (
            "P test_repeated_multi_writes_emit_per_point_events 已有 FC15/16 同值重写，"
            "缺逐点非原子转发结果。"
        ),
        "GW-TC-03/reload-states": (
            "P 已有 Common 四态，真实 Reload 后租约失效、未变 View 复用与旧事件不重发仍待验。"
        ),
        "GW-TC-03/process-watchdog": ("E 独立进程重启、看门狗、配置连续变化下旧租约拒绝仍需实测。"),
        "GW-TC-04/rpc-watch-diagnose": (
            "P Common 查询和注入 RPC 已有，仍缺专属十项全覆盖、慢消费及诊断零写。"
        ),
    },
    "data_generator": {
        "DG-TC-01/scale-workloads": (
            "P test_fleet_model_keeps_inputs_local_across_steps 覆盖 30/100/300 台模型计算，"
            "未证明整链吞吐。"
        ),
        "DG-TC-01/ack-not-consumption": (
            "E Gateway ACK 与下游观测须按同一源序列分别记录，不接受中间 ACK 代替下游。"
        ),
        "DG-TC-03/lifecycle-suite": (
            "P Common 四态及启动失败已有，模型积分态、租约失效和 STOP 不复活仍缺。"
        ),
        "DG-TC-04/watch-and-zero-side-effect": (
            "P Common 首帧变化、取消、撤权已有，仍需慢客户端和诊断前后模型状态对照。"
        ),
    },
    "energy_manager": {
        "EM-TC-01/pq-joint-feasibility": (
            "P 已补 87→90 kW 余量重分配；现有联合校核不含独立输出平滑器，仍需整周期联验。"
        ),
        "EM-TC-01/fast-mode-limit": (
            "P 已补 PFR 一分钟、十分钟变化量及同源重放；独立快速模式时延限值仍需实测。"
        ),
        "EM-TC-03/backpressure-gap-association": (
            "P test_watch_revoke 增补周期、输入、中间量、P/Q、执行结果关联和 Gap，"
            "仍需完整运行时周期来源。"
        ),
        "EM-TC-04": (
            "P test_reload_preserves_active_generation_across_rejected_candidates 核对四态、"
            "旧配置与 Hash，仍需在途和滤波积分延续。"
        ),
    },
    "cli": {
        "CLI-TC-01/safety-cancel-consistency": (
            "V test_rpc_commands 增补鉴权失败零提交、Shell 一致性和中断后对端取消。"
        ),
        "CLI-TC-02/real-container-lifecycle": (
            "E 受管容器真实身份、DNS 换址、Restore 与活动配置隔离须在部署环境验证。"
        ),
        "CLI-TC-03/remaining": (
            "P 当前 CLI 只支持本地正式描述与能力声明，远端 Reflection 未实现，不能算通过。"
        ),
        "CLI-TC-04/remaining": (
            "P 已补真实 Commander 查询，仍需在授权软件环境联调单次提交与断线零重发。"
        ),
        "CLI-TC-05/remaining": (
            "P CLI Common 查询与 Common 直连四态分别已有，仍缺 CLI 跨模块九项及四态完整调用。"
        ),
        "CLI-TC-06": ("P 缺受限探测入口和范围授权、越权零流量及取消验证。"),
        "CLI-TC-07/remaining": ("P 已补中断后远端流清理，仍缺独立进程慢消费资源界限。"),
    },
    "contracts": {
        "COMMON-TC-01/metrics-events-semantics": (
            "V test_metrics_absence_is_distinct_from_a_measured_zero_and_event_cursor 覆盖缺失、"
            "零值、单位、窗口及游标。"
        ),
        "COMMON-TC-01/diagnose-behavior": (
            "P Collector 已补 NATS 分段，全部模块只读诊断副作用仍须分别举证。"
        ),
        "COMMON-TC-03/extended-watch-runtime": (
            "P test_six_module_common_rpc 与 test_watch_revoke 已有超限和精确 Gap，"
            "扩展主题仍需逐模块核验。"
        ),
    },
}

# 模块 → TC → 覆盖文件（文件级覆盖矩阵；每文件须贡献 ≥1 个收集 nodeid）。
MODULE_TC_FILES: dict[str, dict[str, tuple[str, ...]]] = {
    "core": {
        "CORE-TC-01": (
            "tests/core/configuration/test_runtime_hash.py",
            "tests/core/configuration/test_shared_domain_and_typed_domain.py",
            "tests/core/domain/test_device.py",
            "tests/core/domain/test_point.py",
            "tests/core/domain/test_protocol_types.py",
            "tests/core/domain/test_unit_conversion.py",
        ),
        "CORE-TC-02": (
            "tests/core/protocol/modbus/test_integration.py",
            "tests/core/protocol/ads/test_integration.py",
            "tests/core/protocol/iec104/test_integration.py",
            "tests/core/diagnostic/test_protocol_diag.py",
            "tests/core/protocol/modbus/test_st_26_53_54_point_table_update.py",
            "tests/core/protocol/iec104/test_st_47_iec104_interrogation.py",
        ),
        "CORE-TC-03": (
            "tests/core/lifecycle/test_http_context.py",
            "tests/core/lifecycle/test_st_30_observability_assembly.py",
            "tests/core/lifecycle/test_observability_registry.py",
            "tests/core/lifecycle/test_grpc_correlation.py",
        ),
        "CORE-TC-04": (
            "tests/collector/configuration/test_collector_hot_reload_real_protocol.py",
            "tests/core/lifecycle/test_watchdog.py",
            "tests/core/lifecycle/test_executor.py",
            "tests/core/lifecycle/test_runtime_reload.py",
            "tests/core/lifecycle/test_async_log_shutdown.py",
        ),
    },
    "configuration_service": {
        "CFG-TC-01": (
            "tests/core/configuration/test_runtime_hash.py",
            "tests/configuration_service/schema/test_current_seed_initialization.py",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py",
        ),
        "CFG-TC-02": (
            "tests/configuration_service/runtime_config/test_snapshot_consistency.py",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py",
            "tests/configuration_service/runtime_config/test_energy_manager_assembly.py",
        ),
        "CFG-TC-03": (
            "tests/configuration_service/resources/test_current_sqlite_grpc.py",
            "tests/configuration_service/resources/test_restore_mutation_safety.py",
            "tests/configuration_service/resources/test_sink_physical_ownership.py",
            "tests/configuration_service/resources/test_sink_gateway_task_identity.py",
        ),
        "CFG-TC-04": (
            "tests/cross_module/configuration_runtime/test_xmod_tc_002_configuration_reload.py",
            "tests/configuration_service/resources/test_current_sqlite_grpc.py",
            "tests/configuration_service/resources/test_restore_concurrency.py",
            "tests/configuration_service/resources/test_restore_mutation_safety.py",
        ),
    },
    "collector": {
        "COL-TC-01": (
            "tests/collector/acquisition/test_acquisition_runtime.py",
            "tests/collector/publishing/test_batch_builder.py",
            "tests/collector/publishing/test_publisher.py",
            "tests/collector/publishing/test_reliable_outbox.py",
            "tests/collector/publishing/test_batch_nats_real_link.py",
        ),
        "COL-TC-02": (
            "tests/collector/configuration/test_collector_hot_reload_real_protocol.py",
            "tests/collector/acquisition/test_switch_task_state.py",
            "tests/collector/configuration/test_static_signature.py",
            "tests/collector/configuration/test_rpc_authorization.py",
            "tests/collector/configuration/test_wide_row_limits.py",
        ),
        "COL-TC-03": (
            "tests/collector/acquisition/test_telemetry.py",
            "tests/collector/acquisition/test_metrics_emitter.py",
            "tests/collector/publishing/test_metrics_nats_real_link.py",
            "tests/collector/publishing/test_publisher_sample_evidence.py",
        ),
        "COL-TC-04": (
            "tests/cross_module/configuration_runtime/test_unavailable_startup.py",
            "tests/collector/acquisition/test_acquisition_runtime.py",
            "tests/collector/acquisition/test_switch_task_state.py",
            "tests/collector/publishing/test_reliable_outbox.py",
            "tests/collector/publishing/test_batch_pipeline_load.py",
        ),
    },
    "commander": {
        "CMD-TC-01": (
            "tests/cross_module/configuration_runtime/test_unavailable_startup.py",
            "tests/commander/audit/test_event_repository.py",
            "tests/commander/audit/test_persistence_service_health.py",
            "tests/commander/execution/test_r1f1_control_safety.py",
            "tests/commander/audit/test_recovery_repository.py",
            "tests/commander/execution/test_gateway_simulation_session.py",
        ),
        "CMD-TC-02": (
            "tests/commander/audit/test_real_jetstream.py",
            "tests/commander/admission/test_request_idempotency_real_sqlite.py",
            "tests/commander/execution/test_queued_executor.py",
            "tests/commander/audit/test_sqlite_writer_concurrency.py",
            "tests/commander/audit/test_audit_delivery.py",
        ),
        "CMD-TC-03": (
            "tests/cross_module/common_rpc/test_common_real.py",
            "tests/commander/execution/test_unknown_settlement.py",
            "tests/commander/admission/test_auth.py",
        ),
    },
    "sink_service": {
        "SINK-TC-01": (
            "tests/cross_module/test_sink_gateway_leases.py",
            "tests/sink_service/test_realtime_real_link.py",
            "tests/sink_service/redis/test_redis_ttl.py",
            "tests/sink_service/modbus/test_modbus_output.py",
            "tests/sink_service/delivery/test_output_policy.py",
            "tests/sink_service/delivery/test_realtime_outlet_faults.py",
        ),
        "SINK-TC-02": (
            "tests/cross_module/test_kafka_storage_commit.py",
            "tests/sink_service/delivery/test_jetstream_dlq_real.py",
            "tests/sink_service/kafka/test_kafka_wide.py",
            "tests/sink_service/kafka/test_kafka_wire_parity.py",
            "tests/sink_service/delivery/test_capacity_audit_shutdown.py",
            "tests/sink_service/test_history_error_classification.py",
        ),
        "SINK-TC-03": (
            "tests/cross_module/configuration_runtime/test_unavailable_startup.py",
            "tests/sink_service/test_worker_process_ipc.py",
            "tests/sink_service/modbus/test_modbus_target_wiring.py",
            "tests/sink_service/delivery/test_current_config_scalar.py",
        ),
    },
    "storage_service": {
        "STO-TC-001-01": (
            "tests/cross_module/test_kafka_storage_commit.py",
            "tests/storage_service/ingestion/test_wide_record.py",
            "tests/storage_service/ingestion/test_record_identity_fence.py",
            "tests/storage_service/ingestion/test_wide_ingestion.py",
            "tests/storage_service/ingestion/test_kafka_real.py",
        ),
        "STO-TC-002-01": (
            "tests/storage_service/schema/test_semantic_repin.py",
            "tests/storage_service/schema/test_wide_schema.py",
            "tests/storage_service/schema/test_wide_ddl.py",
            "tests/storage_service/ingestion/test_missing_wide_table_real.py",
        ),
        "STO-TC-003-01": (
            "tests/cross_module/test_kafka_storage_commit.py",
            "tests/storage_service/ingestion/test_backend_multitable_real.py",
        ),
        "STO-TC-004-01": (
            "tests/storage_service/queries/test_wide_query_service.py",
            "tests/storage_service/quality/test_wide_quality_filter.py",
            "tests/storage_service/queries/test_wide_export.py",
            "tests/storage_service/ingestion/test_no_legacy_history_paths.py",
        ),
        "STO-TC-005-01": (
            "tests/storage_service/queries/test_wide_aggregate.py",
            "tests/storage_service/queries/test_d5_explicit_quality_aggregate.py",
        ),
        "STO-TC-006-01": (
            "tests/storage_service/lifecycle/test_offline_recovery_chain_real.py",
            "tests/storage_service/replay/test_replay_visibility.py",
            "tests/storage_service/replay/test_kafka_replay_gate.py",
            "tests/storage_service/replay/test_kafka_retry.py",
        ),
        "STO-TC-007-01": (
            "tests/storage_service/lifecycle/test_offline_recovery_chain_real.py",
            "tests/storage_service/ingestion/test_storage_capacity_publisher.py",
            "tests/storage_service/ingestion/test_tdengine_wide_probe.py",
        ),
        "STO-TC-008-01": (
            "tests/cross_module/test_kafka_storage_commit.py",
            "tests/storage_service/ingestion/test_backend_multitable_real.py",
        ),
        "STO-TC-009-01": ("tests/storage_service/lifecycle/test_reload_restart_decision.py",),
        "STO-TC-010-01": (
            "tests/storage_service/replay/test_partition_offsets.py",
            "tests/storage_service/replay/test_kafka_retry.py",
            "tests/storage_service/ingestion/test_kafka_real.py",
        ),
        "STO-TC-011-01": ("tests/storage_service/queries/test_wide_active_query_metrics.py",),
    },
    "industrial_gateway": {
        "GW-TC-01": (
            "tests/cross_module/test_sink_gateway_leases.py",
            "tests/industrial_gateway/modbus/test_modbus_server_interop.py",
            "tests/industrial_gateway/ads/test_ads_server_interop.py",
            "tests/industrial_gateway/iec104/test_iec104_server_interop.py",
            "tests/industrial_gateway/variables/test_variable_store.py",
            "tests/industrial_gateway/variables/test_variable_leases.py",
        ),
        "GW-TC-02": (
            "tests/industrial_gateway/variables/test_forwarder.py",
            "tests/industrial_gateway/lifecycle/test_generator_rpc_client.py",
            "tests/industrial_gateway/control/test_simulation_controller.py",
            "tests/industrial_gateway/iec104/test_iec104_server_interop.py",
        ),
        "GW-TC-03": (
            "tests/industrial_gateway/lifecycle/test_server_lifecycle.py",
            "tests/industrial_gateway/control/test_token_security_schema.py",
        ),
        "GW-TC-04": ("tests/industrial_gateway/lifecycle/test_observability.py",),
    },
    "data_generator": {
        "DG-TC-01": (
            "tests/data_generator/models/test_bess.py",
            "tests/data_generator/models/test_turbine.py",
            "tests/data_generator/scenarios/test_batch_contract.py",
            "tests/data_generator/control/test_gateway_writer_token.py",
            "tests/data_generator/scenarios/test_output_backpressure.py",
        ),
        "DG-TC-02": (
            "tests/data_generator/replay/test_history_reader.py",
            "tests/data_generator/replay/test_replay_schedule.py",
        ),
        "DG-TC-03": ("tests/data_generator/scenarios/test_pure_generator_settings.py",),
        "DG-TC-04": (
            "tests/data_generator/models/test_metrics.py",
            "tests/data_generator/scenarios/test_proto_descriptor.py",
        ),
    },
    "energy_manager": {
        "EM-TC-01": (
            "tests/energy_manager/test_allocation_algorithms.py",
            "tests/energy_manager/test_domain_control.py",
            "tests/energy_manager/test_optimization_objectives.py",
            "tests/energy_manager/test_p0_regressions.py",
            "tests/energy_manager/test_signal_pipeline.py",
        ),
        "EM-TC-02": ("tests/energy_manager/test_runtime_service.py",),
        "EM-TC-03": (
            "tests/energy_manager/test_watch_isolation.py",
            "tests/energy_manager/test_watch_revoke.py",
        ),
        "EM-TC-05": (
            "tests/energy_manager/test_runtime_service.py",
            "tests/energy_manager/test_fixed_slots.py",
        ),
    },
    "cli": {
        "CLI-TC-01": ("tests/cli/deployment/test_cli_interactive.py",),
        "CLI-TC-02": ("tests/cli/deployment/test_current_cli_contract.py",),
        "CLI-TC-03": ("tests/cli/deployment/test_rpc_commands.py",),
        "CLI-TC-04": (
            "tests/cross_module/common_rpc/test_common_real.py",
            "tests/cli/deployment/test_rpc_commands.py",
        ),
        "CLI-TC-05": ("tests/cli/deployment/test_rpc_commands.py",),
        "CLI-TC-07": ("tests/cli/deployment/test_rpc_commands.py",),
    },
    "contracts": {
        "COMMON-TC-01": (
            "tests/contracts/test_six_module_common_rpc.py",
            "tests/contracts/test_service_matrix.py",
            "tests/contracts/test_message_semantics.py",
        ),
        "COMMON-TC-02": (
            "tests/contracts/test_six_module_common_rpc.py",
            "tests/contracts/test_current_rpc_surface.py",
        ),
        "COMMON-TC-03": (
            "tests/contracts/test_six_module_common_rpc.py",
            "tests/contracts/test_current_rpc_surface.py",
        ),
    },
}


def _collected() -> set[str]:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=300,
    )
    return {
        line.strip()
        for line in result.stdout.splitlines()
        if line.startswith("tests/") and "::" in line
    }


@pytest.fixture(scope="module")
def collected() -> set[str]:
    return _collected()


@pytest.mark.parametrize("module", sorted(FORMAL_TCS))
def test_module_tc_entrypoints(module: str, collected: set[str]) -> None:
    """LEDGER 中全部 nodeid 必须真实被 pytest 树收集。"""
    missing = {
        tc: [node for node in nodes if node not in collected]
        for tc, nodes in MODULE_TC_LEDGER[module].items()
        if nodes
    }
    missing = {tc: nodes for tc, nodes in missing.items() if nodes}
    assert not missing, f"{module}: TC entrypoints drifted from the pytest tree: {missing}"
    oversized = {
        tc: len(nodes) for tc, nodes in MODULE_TC_LEDGER[module].items() if not 1 <= len(nodes) <= 6
    }
    assert not oversized, f"{module}: each TC must give 1-6 representative nodeids: {oversized}"


@pytest.mark.parametrize("module", sorted(FORMAL_TCS))
def test_module_tc_files_collect(module: str, collected: set[str]) -> None:
    """文件级覆盖矩阵中每个文件须存在且至少贡献 1 个收集 nodeid。"""
    problems: list[str] = []
    for tc, files in MODULE_TC_FILES[module].items():
        for file_path in files:
            if not (ROOT / file_path).is_file():
                problems.append(f"{tc}: {file_path} (file missing)")
            elif not any(node.startswith(f"{file_path}::") for node in collected):
                problems.append(f"{tc}: {file_path} (no collected nodeid)")
    assert not problems, f"{module}: TC coverage files invalid: {problems}"


@pytest.mark.parametrize("module", sorted(FORMAL_TCS))
def test_gap_tcs_are_not_falsely_claimed(module: str) -> None:
    """同一 TC 不得既声称已实现又登记为全缺；PARTIAL 子集标识天然不冲突。"""
    overlap = set(MODULE_TC_GAPS[module]) & set(MODULE_TC_LEDGER[module])
    assert not overlap, f"{module}: TC cannot be claimed and gapped at once: {overlap}"


@pytest.mark.parametrize("module", sorted(FORMAL_TCS))
def test_every_module_has_complete_tc_registry(module: str) -> None:
    """11 个模块键齐全；每模块正式 TC 全部登记，不重不漏。"""
    assert set(FORMAL_TCS) == set(EXPECTED_MODULES), "FORMAL_TCS module keys drifted"
    assert set(MODULE_TC_LEDGER) == set(EXPECTED_MODULES), "LEDGER module keys drifted"
    assert set(MODULE_TC_GAPS) == set(EXPECTED_MODULES), "GAPS module keys drifted"
    assert set(MODULE_TC_FILES) == set(EXPECTED_MODULES), "FILES module keys drifted"

    formal = FORMAL_TCS[module]
    ledger = MODULE_TC_LEDGER[module]
    gaps = MODULE_TC_GAPS[module]
    for tc in formal:
        claimed = tc in ledger
        gapped = tc in gaps or any(key.startswith(f"{tc}/") for key in gaps)
        assert claimed or gapped, f"{module}: {tc} registered in neither LEDGER nor GAPS"
        assert not (claimed and tc in gaps), f"{module}: {tc} double-registered as claim and gap"
    stray_ledger = sorted(key for key in ledger if key not in formal)
    stray_gaps = sorted(key for key in gaps if key.split("/", 1)[0] not in formal)
    assert not stray_ledger, f"{module}: LEDGER keys outside formal TCs: {stray_ledger}"
    assert not stray_gaps, f"{module}: GAPS keys outside formal TCs: {stray_gaps}"
    file_matrix = MODULE_TC_FILES[module]
    stray_file_keys = sorted(key for key in file_matrix if key not in formal)
    assert not stray_file_keys, f"{module}: FILES keys outside formal TCs: {stray_file_keys}"
    empty_file_sets = sorted(key for key, files in file_matrix.items() if not files)
    assert not empty_file_sets, f"{module}: FILES entries without any file: {empty_file_sets}"


if __name__ == "__main__":
    # 独立于 pytest 的台账结构检查，仅对当前候选列出未覆盖工况。
    modules = sys.argv[1:] or list(EXPECTED_MODULES)
    missing = [
        (module, key, detail)
        for module in modules
        for key, detail in MODULE_TC_GAPS[module].items()
    ]
    for module, key, detail in missing:
        print(f"BLOCKED: {module} {key}: {detail}")
    print(f"OPEN_COVERAGE_ITEMS={len(missing)}")
    raise SystemExit(int(bool(missing)))
