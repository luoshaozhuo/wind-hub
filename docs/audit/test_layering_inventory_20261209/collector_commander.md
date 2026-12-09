# tests/collector 与 tests/commander 测试符合性审查记录

- 审查 SHA：`0ef4629b3`（feat/frozen-design-implementation-20261207，工作树干净）
- 审查方式：只读静态审查 + 一次全量执行取证（2026-01-09 会话内）。
  执行结果：**332 collected → 331 passed / 1 failed**（`tests/collector/performance/test_batch_throughput.py::test_kafka_v3_encode_and_storage_validation_baseline`，
  `TypeError: encode_kafka_wide() missing 1 required keyword-only argument: 'point_types'`）。
  本表“证据状态”指测试实现对设计判据的覆盖实现度（IMPLEMENTED/PARTIAL/MISSING），
  不是运行 PASS 台账；skip/xfail：两树内 0 个。
- 体量：tests/collector 17 个测试文件 121 nodeid；tests/commander 14 个测试文件 211 nodeid；合计 332。
- 判据源：`docs/design/Collector_软件设计_v2_27.md` §10（TC-01～04）、`docs/design/Commander_软件设计_v2_26.md` §10（TC-01～04）；
  Scope 重判按任务规则：unit=纯逻辑 / module=完整业务模块（上下游契约替身可）/ cross_module=≥2 真实业务模块 / e2e=完整真实链路；
  模块自身 JetStream 原生 ACK、SQLite 账本/审计、工业协议真实收发须真实证据不得 mock 自证。
- Marker 基线：`tests/conftest.py` 按目录补 scope（tests/collector|commander→module）与 objective
  （performance/ 目录→performance、reliability/ 目录→reliability、否则 functional）；`tests/commander/conftest.py`
  另按文件名/函数名词表补 reliability/security/场景 marker。故“声明缺失”多被推断掩盖，仍按问题类别 9 记录。

---

# 一、tests/collector（17 文件 / 121 nodeid）

## 1.1 acquisition/test_acquisition_runtime.py（19 nodeid，963 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_poll_starts_and_stops_with_owned_session`、`test_stale_callback_during_recovery_never_promotes_running[2 参数]`、`test_transient_isolation_with_healthy_io_still_promotes_running`、`test_stop_intent_does_not_start_protocol_session`、`test_unsettled_read_is_not_overlapped_by_reconnect`、`test_device_reconfigure_replaces_only_changed_worker`、`test_subscribe_mode_owns_remote_notification_handle`、`test_listen_mode_owns_local_listener_handle`、`test_active_read_falls_back_to_serial_read_one`、`test_interrogation_requires_protocol_capability`、`test_health_timeout_never_reopens_unsettled_session`、`test_long_unsettled_health_probe_never_reopens_session`、`test_one_device_factory_failure_does_not_disrupt_other_devices`、`test_blocked_device_does_not_block_other_incremental_updates`、`test_timed_out_active_rpc_keeps_device_session_owned`、`test_failed_device_close_preserves_old_worker_for_retry`、`test_connection_failure_publishes_bad_cycle_without_crashing_supervisor` 等（共 19） |
| 文件 | `/home/luosh/wind-hub/tests/collector/acquisition/test_acquisition_runtime.py` |
| 被测模块 | `collector.application.acquisition`（CollectorAcquisition/DeviceWorker/DevicePlan）+ core ProtocolPort 契约 |
| 当前 marker | `pytestmark=[module, mock_service]`（无 objective，靠 conftest 补 functional） |
| 实际 Scope | **unit～module 边界**：DeviceWorker/CollectorAcquisition 单模块全逻辑，上下游均为类内 Fake，无任何真实服务 → 按规则重判 **module**（契约替身）成立，但其中纯状态机片段（stale callback、isolated 判定）实为 unit 级；整文件归 module 可接受 |
| Fixture | 无共享 fixture；每测试自建 `FakeDriver`/`FakePublisher`/Device/PointTable |
| Mock 对象 | FakeDriver（ProtocolPort：connect/close/health/read_many/read_one/subscribe/listen/interrogate）、FakePublisher（发布接收）、FakeSubscription/FakeListener、时间直连 datetime.now |
| 实际断言 | 会话归属（connects/opens 计数）、worker 状态机（RUNNING/STOPPED/ISOLATED/FAULTED）、STOP 意图不建会话、未收敛读不被重连叠加、仅变更设备被替换、SUBSCRIBE/LISTEN 句柄起停归属、串行 read_one 回退、总召能力缺失 ValueError、健康探测超时不重开会话、坏周期发布 BAD 质量且不崩 supervisor |
| 设计判据 | TC-01（SC-001/002 会话与任务意图）、TC-04（SC-002 STOP 不复活、旧 I/O 不竞争、隔离）；COL-UR01-E01/E02、UR02-E02、UR03-E01（BAD 周期）、UR07-E02 的**替身级**证据 |
| 处置 | **保留**（模块内状态机证据充分、断言与名称匹配好）。缺口不在此文件而在真实对端——不需迁移 |
| 证据状态 | PARTIAL（对 TC-01 判据“真实协议读回与 SampleBatch 一致/身份保真”仅替身级；对 TC-04“STOP 不复活/不重叠会话”为 IMPLEMENTED 级逻辑证据） |

## 1.2 acquisition/test_metrics_emitter.py（3 nodeid，45 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_fixed_window_reports_only_observed_counts`、`test_runtime_events_drop_oldest_at_capacity`、`test_invalid_telemetry_limits_are_rejected` |
| 被测模块 | `collector.application.telemetry.CollectorTelemetry` |
| 当前 marker | `module`（无 objective） |
| 实际 Scope | **unit**（纯逻辑、零 I/O）——marker `module` 错标 |
| Fixture/Mock | 无 |
| 实际断言 | 固定窗口只报观测计数、事件环容量淘汰 oldest、非法上限 ValueError |
| 设计判据 | TC-03（MET-E02 限界丢弃并计数；MET-E01 禁伪造零的部分） |
| 处置 | **保留** + marker 修为 `unit`+`functional` |
| 证据状态 | IMPLEMENTED（指标窗口子域） |

## 1.3 acquisition/test_switch_task_state.py（5 nodeid，401 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_unchanged_device_keeps_driver_and_task_intent`、`test_point_table_change_replaces_session_without_mixing_identity`、`test_stale_stable_worker_is_restarted_after_reload`、`test_switch_reuses_an_inflight_stop_instead_of_doubling_it`、`test_failed_runtime_policy_rolls_back_the_acquisition_plan` |
| 被测模块 | `collector.application.acquisition` 热切换/重载路径 |
| 当前 marker | `[module, mock_service]` |
| 实际 Scope | module（替身驱动的完整切换逻辑） |
| Fixture/Mock | FakeDriver（含 SlowCloseDriver）、自建 Device/PointTable |
| 实际断言 | 未变设备保留 driver/意图；点表变更换 worker 且身份不混（pt_id 分离）；失败 reload 后停死 worker 被重启；在途 stop 被复用不双关；coupled policy 失败回滚旧 plan/旧 driver 存活 |
| 设计判据 | TC-02（同 Hash 不重建句柄/任务意图保留、失败保留旧态、UR06-E02 在途 I/O 不混版本）；TC-04（旧代不污染） |
| 处置 | **保留** |
| 证据状态 | PARTIAL（组件级；缺经正式 ReloadConfig 入口的四态出口证据） |

## 1.4 acquisition/test_telemetry.py（7 nodeid，105 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_cumulative_and_observed_window_are_distinct`、`test_empty_window_omits_unobserved_metrics`、`test_event_capacity_and_time_filter`、`test_rejects_negative_counter_and_invalid_capacity`、`test_metrics_enabled_gates_window_metrics_too`、`test_gauge_freshness_uses_the_configured_staleness_bound`、`test_reconfigure_retunes_gauge_staleness_without_restart` |
| 被测模块 | `collector.application.telemetry.CollectorTelemetry` |
| 当前 marker | `module`（无 objective） |
| 实际 Scope | **unit**（monkeypatch time.monotonic） |
| Mock | monkeypatch `time.monotonic` |
| 实际断言 | 累计 vs 观测窗口分离；**空窗口省略未观测指标（无样本不伪 0）**；事件容量/过滤/未来 since 为空；非法计数/容量拒绝；metrics_enabled 同时闸窗口；gauge 新鲜度按配置上限；重配置热调 staleness |
| 设计判据 | TC-03 核心判据“分子分母/窗口可信、无样本不伪 0”（MET-E01/E02 部分） |
| 处置 | **保留** + marker 修为 `unit`+`functional` |
| 证据状态 | IMPLEMENTED（指标语义子域） |

## 1.5 configuration/test_current_runtime_config.py（1 nodeid，20 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_collector_plan_requires_complete_configuration_dto` |
| 被测模块 | `collector.infrastructure.runtime_config.collector_plan` |
| 当前 marker | `module` |
| 实际 Scope | **unit** |
| 实际断言 | 仅断言不完整 DTO 抛 `ValueError("Collector service or Farm is missing")`（1 例，覆盖 1 个异常分支） |
| 设计判据 | TC-02 非法 DTO 拒绝（COL-UR06-E01 极小子集） |
| 处置 | **补充**（同一 plan 校验入口缺合法 DTO 放行、Hash/身份、点表关联非法等分支）+ 保留本例 |
| 证据状态 | PARTIAL（1 分支） |

## 1.6 configuration/test_rpc_authorization.py（5 nodeid，259 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_production_scope_map_requires_config_role_for_reload`、`test_anonymous_common_calls_are_rejected_without_side_effects`、`test_query_role_cannot_reach_control_or_config_scope`、`test_config_role_is_accepted_for_reload`、`test_unlisted_rpc_scope_is_denied` |
| 被测模块 | `collector.infrastructure.adapters.inbound.grpc.service` + `core.infrastructure.rpc_auth` |
| 当前 marker | `[module, asyncio, mock_service]` |
| 实际 Scope | **module**（真实 grpc.aio loopback 服务 + 真实 token 鉴权链；配置副作用由 `_RecordingIntent` 替身记录） |
| Fixture | `_serve`：真 gRPC server、monkeypatch `WIND_HUB_COLLECTOR_*_TOKEN` |
| Mock | `_RecordingIntent`（配置应用替身）；FakeContext 仅在 scope-map 纯测中 |
| 实际断言 | scope map 三角色边界；匿名 UNAUTHENTICATED 且零副作用；query 角色不能 Reload/StartTask；config 角色 Reload 受理；scope map 未列 RPC 即使合法 token 也 PERMISSION_DENIED |
| 设计判据 | TC-02（SC-007 权限、拒绝无副作用、COL-UR05-E01 部分） |
| 处置 | **保留** |
| 证据状态 | IMPLEMENTED（鉴权子域；Common 九项完整 RPC 行为不在此） |

## 1.7 configuration/test_rpc_bounds.py（5 nodeid，214 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_interrogation_timeout_defaults_to_worker_limit`、`test_explicit_interrogation_timeout_is_capped`、`test_protocol_error_maps_to_declared_grpc_status`、`test_capabilities_advertise_every_registered_method`、`test_invalid_pagination_token_is_invalid_argument` |
| 被测模块 | CollectorCommonService / CollectorRpcService（gRPC 层边界） |
| 当前 marker | `[module, asyncio]` |
| 实际 Scope | **unit～module**：服务对象直呼 + FakeContext/cast 桩 worker，无真实传输 → 重判 **unit**（消息边界/映射纯逻辑）偏多；capabilities 例涉及服务装配 |
| Mock | `_FakeContext`、`_SlowInterrogationWorker`、`_FailingReadWorker`、`_TaskManager`/`_IntentAcquisition` |
| 实际断言 | 总召超时默认/显式封顶→`UNKNOWN/TIMEOUT_UNCONFIRMED`+缺失点清单；ProtocolError→声明的 gRPC 状态；GetCapabilities 广告 20 个注册方法全集；坏分页 cursor→INVALID_ARGUMENT 而非 UNKNOWN |
| 设计判据 | TC-02/03（SC-007 可选字段/超时、UR05-E02 取消与真实状态区分的“结果未知不冒充”侧、MET/DIAG 方法可发现性） |
| 处置 | **保留**（断言扎实）；补充项：Watch 流、Diagnose 分段、GetMetrics 出口行为 |
| 证据状态 | PARTIAL |

## 1.8 configuration/test_static_signature.py（4 nodeid，112 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_permission_columns_are_not_restart_requiring`、`test_publish_and_metrics_parameters_are_not_restart_requiring`、`test_identity_change_is_restart_requiring`、`test_transport_mode_change_is_restart_requiring` |
| 被测模块 | `collector.main._static_signature` |
| 当前 marker | `module` |
| 实际 Scope | **unit** |
| 实际断言 | 权限/容量/TTL/指标列翻转不进静态签名；身份与 delivery_mode 切换进签名（→RESTART_REQUIRED 依据） |
| 设计判据 | TC-02（静态字段变化需重启、专属十一项中的配置生效分类）；TC-04 资源不安全需重启 |
| 处置 | **保留** + marker 修为 `unit` |
| 证据状态 | IMPLEMENTED（静态签名子域） |

## 1.9 configuration/test_wide_row_limits.py（7 nodeid，195 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_valid_boundary_plan_is_accepted`、`test_start_plan_exceeding_max_samples_is_rejected`、`test_stop_plan_exceeding_max_samples_is_rejected`、`test_start_plan_exceeding_max_bytes_is_rejected`、`test_stop_plan_exceeding_max_bytes_is_rejected`、`test_partial_point_group_wide_row_is_rejected`、`test_runtime_payload_above_the_static_floor_is_wholly_rejected_and_not_persisted` |
| 被测模块 | `collector.infrastructure.runtime_config.collector_plan` + `collector.application.batch_builder` |
| 当前 marker | `[module, functional]` |
| 实际 Scope | **unit**（纯校验） |
| 实际断言 | 样本/字节双上限边界放行与拒绝（START/STOP 双侧）；点组过滤破坏完整物理点表→拒绝；运行期超静态字节下限的 pack 整事件拒绝不拆分（末例含“不持久化”承诺，断言止于 `pytest.raises`，未直接验证 outbox 为空） |
| 设计判据 | TC-02 非法计划拒绝（COL-UR03-E02 身份/失配、UR04-E02 有界）；TC-01“完整拒绝” |
| 处置 | **保留**；末例可加 outbox 空断言（类别 4 轻微） |
| 证据状态 | IMPLEMENTED（限界子域） |

## 1.10 performance/test_batch_throughput.py（4 nodeid，256 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_batch_encode_decode_throughput_baseline[2 参数]`、`test_kafka_v3_encode_and_storage_validation_baseline`、`test_publisher_pipeline_throughput_with_fake_transport` |
| 被测模块 | BatchBuilder/CollectorPublisher 编解码与发布管线；**第 2 例实际被测=sink_service.encode_kafka_wide + storage_service.WideRecord** |
| 当前 marker | `[performance, load]`（无 scope，conftest 补 module；load 为辅助） |
| 实际 Scope | **unit/微基准**（Fake NATS，无真实链路）——与“性能非功能验收”所需的 30/100 台×500 点×10 Hz 拓扑相差甚远 |
| Fixture/Mock | `_FakeNats`/`_FakeJetStream`（monkeypatch `publisher_module.nats.connect`） |
| 实际断言 | 编解码吞吐 baseline（record_property 上报分位数，不设阈值——符合 testing.md §6）；kafka_v3 编码+存储校验值对账；管线吞吐 fake 传输下 delivered/dropped==0 |
| 设计判据 | 非功能表 10-9 的**微基准占位**；真实漏率/积压/CPU/RSS/恢复时间均无 |
| 处置 | **修复 + 迁移**：① `test_kafka_v3_encode_and_storage_validation_baseline` 当前 **FAIL**（`encode_kafka_wide()` 新增必填 `point_types`，测试未随契约更新——类别 2/8）；且归属错误（类别 1：sink/storage 编解码测试位于 collector 性能目录）→ 迁往 `tests/sink_service/` 或 `tests/cross_module/` 并按新契约修参；② 其余 2 例保留为 baseline 微基准，明确不计入非功能达标 |
| 证据状态 | PARTIAL（微基准）；`test_kafka_v3...` = **MISSING/陈旧**（无法执行） |

## 1.11 publishing/test_batch_builder.py（8 nodeid，190 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_split_order_unique_identities_and_update_site`、`test_empty_duplicate_and_oversized_single_sample_are_bounded`、`test_nonpositive_sample_limit_is_rejected[2]`、`test_nonpositive_byte_limit_is_rejected`、`test_realtime_staleness_and_reliable_identity_fields`、`test_task_identity_is_not_derived_from_device_identity`、`test_invalid_task_identity_fails_closed` |
| 被测模块 | `collector.application.batch_builder.BatchBuilder` |
| 当前 marker | **无 pytestmark**（conftest 推断 module+functional） |
| 实际 Scope | **unit** |
| Mock | 无（纯构造） |
| 实际断言 | 分批顺序/唯一 sample_id/更新 site；空/重复/超大单样本有界；limit 非正拒绝；realtime max_staleness 与 reliable 身份字段分离；task_id≠device_id、无效任务身份 fail-closed |
| 设计判据 | TC-01（SampleBatch 身份/质量/完整批次、UR03-E02 身份不混） |
| 处置 | **保留** + 补显式 `unit`/`functional` marker |
| 证据状态 | IMPLEMENTED |

## 1.12 publishing/test_batch_builder_wide.py（3 nodeid，73 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_reliable_full_cycle_preserves_original_timestamp_and_missing_points`、`test_empty_reliable_cycle_is_complete_not_collected_batch`、`test_reliable_device_cycle_never_splits` |
| 被测模块 | BatchBuilder 宽行/Reliable 全周期打包（SampleBatch v4） |
| 当前 marker | **无 pytestmark** |
| 实际 Scope | **unit** |
| 实际断言 | schema_version=4、device_config_id、source_time/raw_payload_hex 保真、缺测点 `not_collected`+value None、空周期完整 not_collected、设备周期不拆 |
| 设计判据 | TC-01（质量/时间保真、缺测不伪 GOOD） |
| 处置 | **保留** + 补 marker |
| 证据状态 | IMPLEMENTED |

## 1.13 publishing/test_publisher.py（14 nodeid，434 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_constructor_validates_delivery_servers_limits_and_staleness`、`test_realtime_source_batch_becomes_one_nats_publish`、`test_reliable_uses_jetstream_with_stable_nats_msg_id`、`test_reliable_retry_keeps_original_batch_identity`、`test_realtime_backpressure_drops_without_raising`、`test_reliable_enqueue_timeout_is_failure_not_silent_drop`、`test_reliable_split_rejection_never_publishes_accepted_prefix`、`test_reliable_oversized_rejection_preserves_other_queued_events`、`test_reliable_split_waits_for_space_for_the_complete_event`、`test_reliable_concurrent_publishers_and_stop_drain_complete_events`、`test_realtime_expired_batch_is_dropped_and_counted`、`test_duplicate_point_id_rejected_before_queueing`、`test_oversized_source_event_is_split_into_multiple_batches`、`test_stop_releases_connection` |
| 被测模块 | `collector.infrastructure.adapters.outbound.publisher.CollectorPublisher` |
| 当前 marker | `[module, mock_service, overload]` |
| 实际 Scope | module（发布模块全逻辑）；**可靠性 ACK 证据为替身级** |
| Fixture/Mock | `fake_nats` fixture：FakeNatsClient/FakeJetStream（monkeypatch nats.connect），可注入 fail_next |
| 实际断言 | subject 形态；Nats-Msg-Id 稳定重投（3 次同 ID 同 payload）；背压丢弃计数；enqueue 超时计失败不静默；拆分拒绝不发布已收前缀；超限拒绝不伤他事件；整事件等空位；过期丢弃计数；重复 point_id 拒绝；拆分多批；stop drain+close |
| 设计判据 | TC-01/04（发布身份、背压、UNKNOWN 不虚报、UR04-E01/E02）；**“JetStream PubAck 确认语义”按 §10.1 须真实 Broker——本文件全部为 Fake 自证** |
| 处置 | **保留**（逻辑测试合格、mock_service 标注诚实）；但**不得**据此判定 TC-01/04 的真实 ACK 判据——须补真实 JetStream 测试（见缺口）。类别 5 风险在“验收是否误计”，测试自身无冒充 |
| 证据状态 | PARTIAL（替身级 ACK/重放） |

## 1.14 publishing/test_publisher_empty_cycle.py（2 nodeid，71 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_reliable_empty_cycle_is_packed_as_not_collected`、`test_realtime_empty_cycle_produces_no_batch` |
| 被测模块 | CollectorPublisher 空周期语义 |
| 当前 marker | **无 pytestmark** |
| 实际 Scope | **unit～module**（空周期打包纯逻辑，直调 publisher）→ module 可 |
| 实际断言 | reliable 空周期→全点 not_collected；realtime 空周期不产批 |
| 设计判据 | TC-01 缺测保真（UR03-E01“不假定零是有效数据”侧） |
| 处置 | **保留** + 补 marker |
| 证据状态 | IMPLEMENTED |

## 1.15 publishing/test_publisher_hot_reload.py（8 nodeid，300 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_capacity_growth_admits_more_batches_without_restart`、`test_shrink_below_queued_batches_is_rejected_and_keeps_old_policy`、`test_shrink_below_pending_transport_limits_is_rejected`、`test_sample_limit_change_takes_effect_on_new_batches`、`test_staleness_change_takes_effect_on_new_batches`、`test_enqueue_timeout_change_takes_effect_on_admission`、`test_shrink_cannot_strand_a_reliable_batch_packed_before_admission`、`test_pending_mirror_preserves_queue_join_accounting` |
| 被测模块 | CollectorPublisher 热更参数（容量/TTL/超时） |
| 当前 marker | `[module, mock_service]` |
| 实际 Scope | module |
| Mock | Fake NATS 同 test_publisher |
| 实际断言 | 增容放行；缩容拒绝保留旧策略与已入队批；样本上限/ staleness/enqueue 超时热生效于新批/准入；shrink 不搁浅已打包 reliable 批（落 outbox 后可 recover）；pending 视图不破坏 join 记账 |
| 设计判据 | TC-02（热更只影响新对象、不破坏已受理）；TC-04（已提交 outbox 不丢） |
| 处置 | **保留** |
| 证据状态 | IMPLEMENTED（发布器热更子域） |

## 1.16 publishing/test_publisher_sample_evidence.py（3 nodeid，155 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_evidence_keeps_latest_sample_per_device_and_point`、`test_evidence_is_bounded_and_diagnostics_filter_by_device`、`test_evidence_starts_empty_and_ignores_unrelated_devices` |
| 被测模块 | CollectorPublisher 末样本证据环（诊断用） |
| 当前 marker | `module`（无 mock_service 标注，但实际注入 `_FakeConnection`） |
| 实际 Scope | module |
| Mock | `_FakeConnection` 直接塞 `publisher._connection`（私有注入） |
| 实际断言 | 每设备+点保留最新、_EVIDENCE_HISTORY 环形淘汰、_EVIDENCE_MAX_KEYS 有界、按设备过滤、空初始 |
| 设计判据 | TC-03 诊断证据来源（SC-005“分段证据有来源”的样本侧） |
| 处置 | **保留** + 补 `mock_service` 标注 |
| 证据状态 | PARTIAL（证据环子域；Diagnose 出口本身未测） |

## 1.17 publishing/test_reliable_outbox.py（23 nodeid，544 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_append_persists_before_acceptance_and_recover_round_trips`、`test_whole_acquisition_event_is_atomic`、`test_acknowledge_retires_only_the_confirmed_batch`、`test_duplicate_batch_id_is_rejected_by_unique_constraint`、`test_acknowledge_of_unknown_batch_is_not_silent`、`test_capacity_must_be_positive`、`test_symlinked_outbox_path_is_refused`、`test_close_releases_the_database_handle`、`test_restart_replays_every_unacknowledged_batch`、`test_recover_fails_closed_on_identity_mismatch`、`test_recover_fails_closed_on_corrupt_body`、`test_recover_rejects_non_reliable_mode_rows`、`test_recover_rejects_over_capacity_journal`、`test_append_rolls_back_the_whole_event_on_mid_event_failure`、`test_disk_full_on_append_leaves_journal_consistent`、`test_accepted_event_is_durable_before_publication`、`test_puback_retires_the_durable_row`、`test_restart_replays_and_publishes_exactly_once`、`test_replayed_batch_keeps_original_identity`、`test_queue_capacity_matches_outbox_capacity`、`test_closing_publisher_rejects_new_admission`、`test_cancelled_publisher_task_leaves_outbox_intact`、`test_stop_timeout_keeps_batches_durable` |
| 被测模块 | `collector.infrastructure.adapters.outbound.reliable_outbox.ReliableOutbox` + publisher 可靠通路 |
| 当前 marker | `[module, mock_service]` |
| 实际 Scope | module（**真实 SQLite 账本** + Fake NATS 传输）——SQLite 部分符合“账本必须真实”；JetStream ACK 部分为替身 |
| Fixture/Mock | tmp_path 真 SQLite 文件；Fake NATS（monkeypatch）；DB proxy 注入单次 executemany 失败；磁盘满模拟 |
| 实际断言 | 提交先持久后受理；整采集事件原子；ACK 只退认领批；batch_id 唯一约束；未知 ACK 非静默；容量/symlink 拒绝；重启重放全部未确认批；身份/损坏体/非 reliable 行 fail-closed；超容量拒绝；中途失败整事件回滚；磁盘满后一致；**PubAck 后删除、重放保持原 batch_id/Nats-Msg-Id**；stop 超时保持久 |
| 设计判据 | TC-01（PubAck 前强杀重发同 batch_id/身份）、TC-04（已提交记录不丢不改 ID、仅 PubAck 后删除、UR04-E02 有界） |
| 处置 | **保留**（真实 SQLite 证据强）。类别 5 判定：PubAck/重放语义由 FakeJetStream 自证——测试文档已声明 mock_service，不冒充；但 TC-01 的“真实 JetStream PubAck”判据**不能**由本文件关闭，须补真实 Broker 测试 |
| 证据状态 | PARTIAL（账本 IMPLEMENTED；ACK 联动 PARTIAL/替身） |

---

# 二、tests/commander（14 文件 / 211 nodeid）

> 共享设施：`tests/commander/conftest.py` 提供真实 SQLite 唯一 writer 线程装配
> （sqlite_writer/repository/buffer/persistence/control）——**生产同模型真实账本**，合规。
> `component_helpers.FakeSession` 为协议会话替身；`seed_events.py` 直写真实仓储播种。

## 2.1 admission/test_auth.py（32 nodeid，204 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_known_identity_returns_caller_id_when_scope_granted`、`test_missing_authorization_metadata_is_unauthenticated`、`test_unregistered_token_is_unauthenticated`、`test_authenticated_but_scope_missing_is_permission_denied`、`test_duplicate_authorization_headers_are_rejected`、`test_exception_to_grpc_status_mapping[6 参数]`、`test_unknown_exception_maps_to_internal`、`test_page_canonical_windows[4 参数]`、`test_page_rejects_boundary_violations[5 参数]`、`test_scalar_value_five_kinds_decode[5 参数]`、`test_scalar_value_unset_and_bytes_rejected` 等（32 含参数组） |
| 被测模块 | `commander.infrastructure.adapters.inbound.grpc.server` 的 `_Authorized`/`_page`/`_scalar` 辅助 |
| 当前 marker | `[module, security]`（无 objective；security 为辅助） |
| 实际 Scope | **unit**（FakeContext + 纯函数；无传输无服务） |
| Mock | FakeContext（abort 记录） |
| 实际断言 | 身份→caller_id 映射；缺失/陌生/重复 authorization→UNAUTHENTICATED；缺 scope→PERMISSION_DENIED；异常→gRPC 状态映射表；分页窗口规范化与边界拒绝；标量五类型解码、unset/bytes 拒绝 |
| 设计判据 | TC-02（鉴权拒绝）、TC-03（分页/标量契约、UR05/UR06 异常）辅助子域 |
| 处置 | **保留** + marker 修为 `unit`+`functional` |
| 证据状态 | IMPLEMENTED（helper 子域） |

## 2.2 admission/test_request_idempotency_real_sqlite.py（13 nodeid，276 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_same_caller_same_id_same_content_executes_once`、`test_same_id_different_content_raises_conflict`、`test_fingerprint_distinguishes_scalar_target_and_revision[多参数]`、`test_fingerprint_distinguishes_expiry`、`test_fingerprint_distinguishes_command_order`、`test_request_id_namespace_isolated_per_caller`、`test_concurrent_same_id_distinct_callers_both_admitted`、`test_blank_and_oversized_request_id_rejected_before_persistence`、`test_persistence_outage_fails_admission_without_field_io` |
| 被测模块 | CommandControl/QueuedExecutor/BufferedJournal/PersistenceWorker/EventRepository 幂等受理链 |
| 当前 marker | `module` |
| 实际 Scope | **module**（真实 SQLite + 线程 writer；协议为 FakeSession 替身） |
| Fixture | `idem_stack`：真 EventRepository+PersistenceWorker+QueuedExecutor；FakeSession 记录现场写次数 |
| Mock | FakeSession（协议写替身）；持久化故障经 repository 替身类注入 |
| 实际断言 | 同 caller+id+指纹执行一次（写计数 1）；异指纹 FileExistsError 冲突不覆盖；指纹含标量/目标/revision/expiry/顺序；caller 命名空间隔离；并发同 id 异 caller 双受理；空白/129 字节 id 受理门前拒；持久化门禁超时 fail-closed 零现场写、INTERRUPTED/NOT_SENT/PERSISTENCE_TIMEOUT |
| 设计判据 | TC-02 核心（同 caller+request_id 不重复写、受理≠执行、SQLite 故障可恢复）；RR-01/RR-02 |
| 处置 | **保留**（真实 SQLite 幂等强证据） |
| 证据状态 | IMPLEMENTED（模块级；真实协议写次数证明属真实联合扩展缺口） |

## 2.3 audit/test_audit_delivery.py（7 nodeid，278 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_publishes_in_event_seq_order_and_marks_outbox`、`test_transport_failure_retries_same_event_and_records_attempts`、`test_stop_returns_false_when_publisher_still_in_io`、`test_persistent_failure_during_shutdown_returns_false_and_keeps_pending`、`test_tail_events_inserted_during_stop_are_drained`、`test_transient_outage_recovers_within_stop_budget`、`test_invalid_backoff_construction_rejected` |
| 被测模块 | `commander.application.audit.AuditDelivery` + 真实 EventRepository outbox |
| 当前 marker | `module`（conftest 按文件名补 reliability） |
| 实际 Scope | module（真实 SQLite outbox；**发布传输为 ScriptedTransport 替身**） |
| Mock | `ScriptedTransport`（模拟 NATS 抖动/hang/持续失败） |
| 实际断言 | 按 event_seq 序发布并标 outbox；失败重试同 event 且 attempts 记账；发布在途 stop→False；停机持续失败保 PENDING；stop 时尾部事件排空；短暂中断在预算内恢复排空；非法 backoff 拒绝 |
| 设计判据 | TC-01/TC-02（审计 Outbox 重投不重控、故障可恢复）；UR08-E01..E04 部分 |
| 处置 | **保留**。但名称/文档模拟“jetstream unavailable”“NATS 短暂中断”而传输是脚本替身且**未标 mock_service**——补标注；真实 JetStream ACK/重复投递证据缺失（见缺口） |
| 证据状态 | PARTIAL |

## 2.4 audit/test_audit_health.py（1 nodeid，71 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_consecutive_failure_is_unhealthy_then_recovers` |
| 被测模块 | AuditDelivery 健康面 |
| 当前 marker | `module` |
| 实际 Scope | module |
| Mock | 脚本 transport |
| 实际断言 | 连续失败→healthy False 但 operational True（降级非死亡）；恢复后 published≥1 且 journal 标记 |
| 设计判据 | TC-01（健康/降级可观察） |
| 处置 | **保留** |
| 证据状态 | IMPLEMENTED（窄子域） |

## 2.5 audit/test_event_repository.py（16 nodeid，448 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_accept_persists_batch_with_shared_request_and_ordered_seq`、`test_rejects_empty_batch_and_blank_caller`、`test_full_lifecycle_events_and_terminal_once`、`test_illegal_transition_rolls_back_and_keeps_repository_usable`、`test_recover_all_unfinished_commands_are_conservatively_unknown`、`test_recovery_survives_process_restart_with_real_reopen`、`test_each_submission_creates_fresh_request_per_rr02`、`test_append_events_upserts_receive_seq_on_fresh_database`、`test_outbox_pending_mark_and_failure_attempts`、`test_cleanup_keeps_unpublished_or_unfinished_requests`、`test_buffered_admission_reserves_terminal_event_capacity`、`test_flock_rejects_second_process_owner`、`test_pragmas_and_schema_on_real_database_file`、`test_metrics_report_accepted_and_terminal_counts`、`test_command_control_maps_service_boundaries`、`test_control_accept_times_out_fail_closed_when_writer_blocked` |
| 被测模块 | `commander.infrastructure.persistence.event_repository` + BufferedJournal + CommandControl |
| 当前 marker | `module`（conftest 补 reliability） |
| 实际 Scope | module（真实 SQLite 文件/PRAGMA/flock） |
| Mock | 无（repo 级纯真实；ControlMapping 用真 worker） |
| 实际断言 | 批量受理共享 request 有序 seq；空批/空 caller 拒；全生命周期终态一次；非法转移整批回滚后库可用；**未完成一律保守 UNKNOWN/UNKNOWN 绝不 NOT_SENT**；真关库重开恢复；RR-02 每提交新 request；receive_seq 首写 upsert 重启不归零；outbox PENDING/attempts；清理保未发布/未完成；flock 第二进程拒绝；**真实 WAL/FULL PRAGMA 与 schema**；指标口径；T1 writer 阻塞受理超时 fail-closed |
| 设计判据 | TC-01（旧账本 UNKNOWN 冷启动恢复、不自动重发）、TC-02（受理事务、RR-02）、TC-04（已受理不丢）；v1_22 §9.5 保守裁决 |
| 处置 | **保留**（本树最强真实账本证据组） |
| 证据状态 | IMPLEMENTED |

## 2.6 audit/test_persistence_service_health.py（2 nodeid，192 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_persistence_worker_death_is_degraded`、`test_stop_reports_persistence_queue_when_drain_times_out` |
| 被测模块 | `commander.application.service_lifecycle.CommanderService` + PersistenceWorker 健康/停机 |
| 当前 marker | `module` |
| 实际 Scope | module（真 SQLite journal + 真 CommanderService 装配） |
| Mock | `_MemoryTransport`（审计传输）、`_FixedConfigManager`（配置管理器）、`_AppendFailsRepository`/`_AppendKillsWorkerRepository`（故障注入子类，方法级注入） |
| 实际断言 | worker 死亡→DEGRADED→stop 报 `__persistence_queue__`→FAILED；排空超时同样如实报告 |
| 设计判据 | TC-01（生命周期状态真实、停机残留显式报告不伪装 STOPPED） |
| 处置 | **保留** |
| 证据状态 | IMPLEMENTED（持久化健康子域） |

## 2.7 audit/test_recovery_repository.py（8 nodeid，242 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_recovery_block_survives_unknown_restart_cleanup_and_successful_decision`、`test_upgrade_rebuilds_blocks_from_unknown_before_history_cleanup`、`test_token_uniqueness_and_epoch_monotonicity_are_enforced`、`test_idempotent_old_epoch_cannot_authorize_a_new_release`、`test_same_request_epoch_renewal_preserves_immutable_decision_and_outbox`、`test_newer_decision_blocks_old_request_even_with_renewed_epoch`、`test_recovery_outbox_has_reserved_slot_metrics_and_no_raw_attestation`、`test_sqlite_insert_failure_rolls_back_decision_and_outbox` |
| 被测模块 | EventRepository 恢复封锁/RecoverDeviceControl 账本（fencing token/epoch/digest） |
| 当前 marker | `module`（**conftest 未把它计入 reliability 文件表**，objective 推断 functional——与内容不符） |
| 实际 Scope | module（真实 SQLite） |
| Mock | 无 |
| 实际断言 | UNKNOWN 封锁在清理/重启后仍存，成功裁决后保；升级重建封锁；token 唯一+epoch 单调；旧 epoch 幂等不可授权新释放；同请求续期不改裁决与 outbox；更新裁决挡旧请求；outbox 不存 attestation 原文只存 digest、预留槽位指标；插入失败整笔回滚 |
| 设计判据 | TC-01（RecoverDeviceControl 需独立证明——账本侧实施证据）、TC-02（未获独立隔离证明不解除 BLOCKED 的存储侧） |
| 处置 | **保留**；objective marker 修为 `reliability`；服务级“独立证明方调用→解除”链路需补充测试 |
| 证据状态 | PARTIAL（账本 IMPLEMENTED，入口链 MISSING） |

## 2.8 audit/test_sqlite_writer_concurrency.py（26 nodeid，1136 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_concurrent_accepts_across_devices_all_durable_and_settled`、`test_transient_sqlite_outage_blocks_admission_until_commit_then_settles_in_order`、`test_buffer_transition_batch_atomic_when_one_member_illegal`、`test_repository_append_events_atomic_rollback_on_invalid_event`、`test_memory_t2_is_recorded_before_any_native_write`、`test_persistent_sqlite_outage_rejects_admission_without_field_io`、`test_queue_timer_racing_t2_reaches_terminal_then_durable`、`test_close_settles_memory_terminals_then_drain_makes_them_durable`、`test_repeated_accepts_under_worker_flush_preserve_fifo`、`test_terminal_outcome_mapping_consistent_for_all_settlement_paths`、`test_serial_batch_mixed_confirmed_outcomes_recorded_per_point`、`test_serial_batch_midpoint_exception_keeps_earlier_confirmed_evidence`、`test_serial_batch_failure_matrix_per_point_adjudication[参数]`、`test_serial_batch_returned_unknown_matrix[参数]`、`test_serial_batch_write_timeout_stops_unstarted_suffix_and_preserves_unknown`、`test_serial_batch_returned_unknown_outcome_suffix_is_not_sent`、`test_recover_without_t2_evidence_is_conservatively_unknown`、`test_crash_before_flush_loses_volatile_events_without_replay`、`test_invalid_buffer_and_worker_configuration_rejected`、`test_persistent_sqlite_outage_fails_admission_closed_without_field_io`、`test_batch_threshold_flushes_back_to_back_without_interval_wait`、`test_worker_unexpected_exit_is_visible_and_stop_reports_false`、`test_stop_interrupts_coalescing_window_without_waiting_interval` |
| 被测模块 | BufferedJournal→PersistenceWorker→EventRepository write-behind 全链 + QueuedExecutor 批量裁决 |
| 当前 marker | `module`（conftest 补 reliability） |
| 实际 Scope | module（真实 SQLite+唯一 writer 线程） |
| Mock | FakeSession（可脚本化 outcome/延迟/异常）、故障 repository 代理 |
| 实际断言 | 并发受理全落盘结算；SQLite 抖动阻塞受理至 COMMIT 后按序；T2 批原子；append 原子回滚；**内存 T2 先于任何现场写**；长期故障拒受理零现场写、内存有界；队列计时 vs T2 竞态唯一终态；停机内存终结后排空无残留；FIFO/全局额度在落盘压力下保持；EXPIRED/FAILED 映射一致；串行批量逐点裁决矩阵（成功/拒绝/异常/UNKNOWN/超时后缀 NOT_SENT/不触达）；无 T2 证据保守 UNKNOWN；T1 门禁下崩溃不重放不重发；批阈值连排；worker 意外退出可见；stop 打断合并窗口 |
| 设计判据 | TC-02（FIFO、受理事务、UNKNOWN 不重发、逐项终态）、TC-01（在途责任）、TC-04（崩溃恢复）；CMD-UR02/UR03/UR08 多数 E01/E02 |
| 处置 | **保留**（覆盖矩阵质量高） |
| 证据状态 | PARTIAL→IMPLEMENTED（模块裁决语义）；真实协议侧写次数/FIFO 证明为缺口 |

## 2.9 execution/test_gateway_simulation_session.py（21 nodeid，382 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_applied_only_after_pending_polling`、`test_immediate_applied_needs_no_polling`、`test_rejected_is_confirmed_failure`、`test_unknown_execution_never_settles_success`、`test_get_gateway_rpc_errors_are_classified_without_execute[参数]`、`test_execute_rpc_errors_are_classified_without_retry[参数]`、`test_query_rpc_errors_are_unknown_after_acceptance[参数]`、`test_confirmation_timeout_is_unknown_without_resubmission`、`test_execute_response_request_id_mismatch_is_unknown`、`test_query_response_request_id_mismatch_is_unknown`、`test_replay_keeps_single_command_identity`、`test_raw_writes_are_refused` |
| 被测模块 | `commander.infrastructure.adapters.outbound.gateway.GatewaySimulationSession` |
| 当前 marker | `[module, real_service]` |
| 实际 Scope | **module**（真实 grpc.aio loopback + 真实 Bearer 校验；**Gateway 业务对端为 ScriptedGatewayService 替身**） |
| Fixture | `_start`：真 gRPC server + reserve_port + patch token env |
| Mock | `ScriptedGatewayService`（脚本化 PENDING/APPLIED/REJECTED/错误注入） |
| 实际断言 | 仅 APPLIED 结算 CONFIRMED_SUCCESS；REJECTED→CONFIRMED_FAILURE；执行/查询 UNKNOWN 不虚报成功；GetGateway/Execute/Query 错误分类且不重试/不执行；确认超时 UNKNOWN 且 execute 恰 1 次（不盲重发）；request_id 不匹配→UNKNOWN；重放保持单一身份；裸 write 拒绝 |
| 设计判据 | TC-02（持久受理≠物理反馈、UNKNOWN 不重发）、TC-01（旧 UNKNOWN 不自动重发）——**仿真 Gateway 契约闭环** |
| 处置 | **保留**，但**修正真实性标注与表述**（类别 5/9 边缘）：`real_service` 仅对传输/鉴权成立，业务反馈是脚本；若验收台账把它计为“真实设备 APPLIED 反馈/物理写”即违规。建议保留 module+real_service（传输）并显式注记 contract double，或加 `mock_service` 不进真实对端证据 |
| 证据状态 | PARTIAL（仿真契约 IMPLEMENTED；真实协议对端 MISSING） |

## 2.10 execution/test_queued_executor.py（21 nodeid，550 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_happy_path_persists_all_boundaries_and_writes_one`、`test_fifo_order_within_one_device_and_parallel_devices`、`test_batch_points_coalesce_into_single_write_many`、`test_driver_without_write_many_falls_back_to_write_one`、`test_batch_over_limit_rejected_before_persistence`、`test_queue_timeout_expires_waiter_without_field_write`、`test_expired_before_t2_when_connect_outlasts_deadline`、`test_connect_failure_confirmed_not_sent_and_session_removed`、`test_write_timeout_marks_unknown_blocks_device_and_retains_permit`、`test_write_exception_blocks_device_and_unknown_outcome`、`test_device_rejection_is_confirmed_failure_not_unknown`、`test_admission_cancel_after_t1_settles_interrupted_without_field_write`、`test_repeated_submission_executes_twice_per_rr02`、`test_same_caller_request_id_retry_returns_accepted_without_second_execution`、`test_same_request_id_with_different_content_is_conflict`、`test_close_keeps_hanging_native_workers_blocked`、`test_accept_after_close_is_rejected`、`test_unconverged_connect_timeout_is_unknown`、`test_quiesce_drains_device_then_rejects_with_reloading_error`、`test_same_request_id_across_callers_are_independent`、`test_global_pending_distinguishes_callers_with_same_request_id` |
| 被测模块 | `commander.application.queued_executor.QueuedExecutor` + CommandControl（真实 SQLite 装配） |
| 当前 marker | `module` |
| 实际 Scope | module（真实账本 + FakeSession） |
| Mock | FakeSession 及派生 OrderSession/HangingSession/SlowConnect |
| 实际断言 | 正常路径边界持久+单写+会话回收；同设备 FIFO/跨设备并行；WRITE_MANY 合并与无能力回退；超限受理前拒；排队/连接过期 NOT_SENT 无现场写；连接失败 FAILED/NOT_SENT；写超时/异常 UNKNOWN+设备封锁+许可保留；设备拒绝 CONFIRMED_FAILURE 非 UNKNOWN；T1 后取消 INTERRUPTED 零写；RR-02 重复提交执行两次 vs 同 id 幂等；关闭后悬挂原生保持封锁、受理拒；quiesce 排空后 ReloadingError |
| 设计判据 | TC-02 主体（FIFO、UNKNOWN 不重发、幂等、受理≠执行）、TC-01（停机在途责任） |
| 处置 | **保留** |
| 证据状态 | PARTIAL（模块裁决 IMPLEMENTED；真实写次数/FIFO 需协议对端补证） |

## 2.11 execution/test_r1f1_control_safety.py（12 nodeid，508 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_internal_deadline_stops_suffix_when_timeout_callback_delayed`、`test_dispatcher_cancel_during_inflight_write_suffix_never_sent`、`test_native_write_exception_marks_current_unknown_suffix_not_sent`、`test_write_many_timeout_marks_whole_batch_unknown_without_resend`、`test_close_with_hung_fifo_head_terminalizes_all_queued_followers`、`test_close_during_durable_admission_terminalizes_accepted_commands`、`test_close_admission_lock_timeout_still_terminalizes_queue_and_reports_failure`、`test_close_racing_queue_expiry_produces_exactly_one_terminal_outcome`、`test_recovered_blocked_device_rejects_new_control_at_admission`、`test_isolate_without_local_session_fails_closed_and_keeps_block`、`test_isolate_with_local_session_closes_and_unblocks_without_regression`、`test_isolate_session_close_failure_keeps_block_and_allows_retry` |
| 被测模块 | QueuedExecutor 停机/超时/隔离安全边界 |
| 当前 marker | `module` |
| 实际 Scope | module（真实 SQLite control + FakeSession） |
| Mock | GatedSession/FirstGateSession/ManyHangSession/FakeSession；monkeypatch time 偏移 |
| 实际断言 | 内部截止即使超时回调未调度也停后缀；取消/异常当前 UNKNOWN 后缀 NOT_SENT；WRITE_MANY 超时整批 UNKNOWN 不重发；悬挂队首终局化后续且显式残留报告；受理挂起停机零入队；admission lock 超时仍终局化；停机 vs 过期竞态唯一终态；恢复封锁设备受理即拒；**无本地 Session 的 isolate fail-closed 不伪造证据（不新建再关闭）**；有会话物理关闭后解除；关闭失败保持封锁可重试 |
| 设计判据 | TC-02（未获独立隔离证明不解除 BLOCKED——本地语义侧）、TC-01（停机清理真实） |
| 处置 | **保留**（“不伪造隔离证据”断言是本树防 mock 冒充的正例） |
| 证据状态 | PARTIAL（本地语义 IMPLEMENTED；外部证明方/跨进程 fencing 为缺口） |

## 2.12 execution/test_unknown_settlement.py（5 nodeid，90 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_recovered_unknown_becomes_io_settled_only_after_release`、`test_settled_evidence_eviction_is_conservative`、`test_connect_uncertainty_requires_settled_evidence`、`test_release_requires_registered_and_blocked_device`、`test_blocked_recovered_device_rejects_new_control_until_released` |
| 被测模块 | QueuedExecutor.io_settled/释放语义 |
| 当前 marker | `module` |
| 实际 Scope | module（用 control 真账本+FakeSession） |
| 实际断言 | 恢复 UNKNOWN 不等于落定，释放（登记+fencing 后）才 io_settled；10 万证据窗淘汰后回退未落定；CONNECT_* 不确定码与 UNKNOWN 同等；无登记不可释放；释放前拒新控制 |
| 设计判据 | TC-03（io_settled 与 UNKNOWN 独立）、TC-02（封锁解除条件） |
| 处置 | **保留** |
| 证据状态 | IMPLEMENTED（判定语义子域） |

## 2.13 reliability/test_request_recovery_real_sqlite.py（1 nodeid，122 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_unfinished_commands_recover_conservatively_after_reopen` |
| 被测模块 | EventRepository.recover 保守裁决 |
| 当前 marker | `[reliability, module]` |
| 实际 Scope | module（真实 SQLite 重开） |
| 实际断言 | 仅 ACCEPTED 与 EXECUTING 无 T3 两形态重开均 UNKNOWN/UNKNOWN；已 SUCCEEDED 不动；recover 幂等 |
| 设计判据 | TC-01（崩溃重启旧 UNKNOWN 责任）；v1_22 §9.5 |
| 处置 | **保留**；与 test_event_repository 恢复用例、test_sqlite_writer_concurrency 恢复用例存在**同判据重复**（类别 7：验收勿三重计数） |
| 证据状态 | IMPLEMENTED |

## 2.14 routing/test_command_state.py（46 nodeid，172 行）

| 字段 | 内容 |
|---|---|
| nodeid | `test_command_state_members_match_design_enum`、`test_legal_transitions[15 参数]`、`test_terminal_states_have_no_outgoing_transitions[4 参数]`、`test_illegal_transitions_rejected[7 参数]`、`test_terminal_state_requires_matching_outcome[6 参数]`、`test_non_terminal_transitions_must_not_carry_terminal_outcome`、`test_spec_accepts_scalar_values`、`test_spec_rejects_non_scalar_values[5 参数]`、`test_spec_rejects_nan_and_infinity`、`test_spec_rejects_blank_identity_fields`、`test_spec_rejects_naive_expiry`、`test_spec_allows_missing_expiry` |
| 被测模块 | `commander.domain.command` 状态机 + CommandSpec 校验 |
| 当前 marker | `module`（**实际 unit**；conftest 文件名表又给它补 reliability objective，与 root 推断链叠加后= reliability——目标标注混乱但不双挂） |
| 实际 Scope | **unit**（纯逻辑） |
| 实际断言 | 枚举与设计一致；合法转移 validate_transition（隐式不抛——15 参数体**无显式 assert**，类别 4 轻微）；终态无出边；非法转移拒；终态 outcome 匹配；非终态不带终局 outcome；标量收/非标量 NaN/inf/空身份/naive 过期拒 |
| 设计判据 | TC-02 状态机基线（终态唯一、UNKNOWN 语义基础） |
| 处置 | **保留** + 修为 `unit`；`test_legal_transitions` 可加显式断言消息 |
| 证据状态 | IMPLEMENTED |

---

# 三、TC 覆盖矩阵与缺口（按 TC 判据含“全部 UR 异常”分母）

## 3.1 Collector（§10.2）

| TC | 现有覆盖（代表 nodeid） | 缺口（含 UR 异常分母） | 总评 |
|---|---|---|---|
| TC-01 真实设备连接采集发布 | 会话归属/三模式/回退（acquisition 19）；SampleBatch 身份质量（batch_builder* 8+3）；发布/重投身份（publisher 14）；outbox 提交/重放/ACK 删除（outbox 23）；BAD 周期（connection_failure_publishes_bad_cycle） | **真实协议读回 vs SampleBatch 逐点对账、质量/时间/设备身份对源保真 = MISSING（无任何协议 Server/仿真设备用例；conftest 的 modbus_server/iec104_server 未被两树使用）**；真实 JetStream PubAck/丢 ACK/背压 = MISSING（全部 Fake）；PubAck 前强杀→同 batch_id 重发仅有替身级（test_restart_replays…）；UR01-E01/E02 协议级拒绝与恢复=MISSING；UR03-E01 仅 BAD 周期替身级；UR03-E02 点表失配协议级=MISSING；UR04-E01 真实 ACK 未确认=MISSING | **PARTIAL（逻辑实现完整、真实两端证据缺）** |
| TC-02 任务与配置安全管理 | 任务意图 vs 会话（stop_intent、switch 5）；失败保留旧 plan；静态签名 4；宽行计划拒绝 7；鉴权 5；边界 5 | **同 Hash→UNCHANGED、其他 Service 变化→APPLIED 不重建句柄（经正式 ReloadConfig 出口）= MISSING**（仅组件级替代）；四态（UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED）出口证据=MISSING；Common 九项+专属十一项逐项行为=PARTIAL（仅 scope/capabilities）；UR02-E01 禁用任务拒绝=MISSING；UR05-E02 远端取消语义=MISSING；UR06-E01 全局 Hash 不可得=MISSING | **PARTIAL** |
| TC-03 诊断与运行指标 | telemetry 7+3（空窗口不伪 0、窗口/累计分离、gauge 新鲜度、事件容量）；证据环 3；capabilities 含 Diagnose/Watch/GetMetrics 名 | **Diagnose 分段证据（网络/协议/读取/发布）与只读零写证明=MISSING**；GetMetrics/GetEvents 经正式 gRPC 出口=MISSING；**Watch 强类型/首帧/Gap/取消/订阅无副作用=MISSING**；UR05-DIAG-E01/E02=MISSING；MET-E02 仅事件环丢弃计数 PARTIAL | **PARTIAL（指标内核好，出口与诊断缺）** |
| TC-04 故障隔离与生命周期恢复 | 未收敛不重连、健康超时隔离、STOP 不复活、stale callback；outbox 原子/重放/fail-closed/symlink；点表切换身份不混 | **无有效配置冷启动不 READY=MISSING**；SIGTERM/强杀在途采集+NATS drain+原生 I/O 收敛=MISSING（仅 publisher.stop 级）；Watchdog 竞态全貌=PARTIAL；重启不混旧代=PARTIAL（worker 级）；UR07-E01/E02 服务级启动关闭恢复=MISSING | **PARTIAL** |
| 非功能 30/100 台×500 点×10 Hz | 2 个 fake 微基准（encode/decode、管线）；1 个当前 FAIL | 拓扑负载、漏率/质量分布、JetStream 积压、CPU/RSS/线程、恢复时间、P50/P95/P99 全链=MISSING | **MISSING（除微基准）** |

## 3.2 Commander（§10.2）

| TC | 现有覆盖 | 缺口（含 UR 异常分母） | 总评 |
|---|---|---|---|
| TC-01 生命周期与在途责任 | 保守 UNKNOWN 恢复（repo 3 处+reliability 1）；崩溃不重放；persistence worker 死亡 DEGRADED；停机终局化/残留显式（r1f1 8）；恢复封锁账本（recovery_repository 8） | **无合法配置冷启动不 READY=MISSING**；未确认控制权不 READY=MISSING（服务级）；SIGTERM 在协议写进行中的真实原生 I/O 清理=PARTIAL（FakeSession close 记账）；日志/审计/Session 清理完整性=PARTIAL；**RecoverDeviceControl 独立证明方完整流程（外部证明→授权解除→非法证明拒绝）=PARTIAL**（账本有、服务入口无）；UR01-E01..E08 逐条映射=缺表 | **PARTIAL** |
| TC-02 安全受理执行审计 | 幂等指纹全矩阵（真实 SQLite 13）；FIFO/并行/合并/回退（executor 21）；串行批量裁决矩阵（concurrency 26）；T1 先持久、T2 先于写；故障 fail-closed 零写；审计 outbox 顺序/重试/停机排空（audit 7+1） | **独立 ADS/Modbus/IEC104 对端真实写次数与 FIFO 证明=MISSING**；真实 JetStream 审计 ACK/重复投递=MISSING（ScriptedTransport）；Fencing 现场侧=MISSING（账本侧有）；批量 SubmitCommands 正式 RPC 入口级=PARTIAL（executor 直调） | **PARTIAL（模块裁决强、真实两端缺）** |
| TC-03 查询设备/变量/命令/状态 | `_page/_scalar` 契约（auth 32）；repo 查询/指标（event_repository）；io_settled 独立（unknown_settlement 5） | **分页设备/可写点正式 RPC、GetCommandResult/GetRequestResult 全态、GetConfig/GetServiceStatus 活动 Hash、Watch 首帧/Gap/取消、查询前后工业写计数为零 = 基本全部 MISSING**；UR05/UR06 E01..E04 分母缺 | **MISSING（除 helper/语义碎片）** |
| TC-04 安全更新配置确认生效 | 基本无（仅 quiesce 后 ReloadingError 一例沾边；conftest 死表中的 test_hot_reload 不存在） | **四态 ReloadConfig、活动 Hash 更新、旧命令不被新点表重解释、失败保留旧态/RESTART_REQUIRED、在途 FIFO 与 Reload 竞争 = MISSING**；UR07-E01..E04 全缺 | **MISSING** |
| 非功能 100 台×10 Hz×10 点、FIFO 并发、P95/P99 | 无 performance 测试文件（死表中的 test_performance 不存在） | 全部 MISSING | **MISSING** |

---

# 四、必查问题类别台账

## 1 归属错误
- **P1** `tests/collector/performance/test_batch_throughput.py::test_kafka_v3_encode_and_storage_validation_baseline`：被测为 `sink_service.encode_kafka_wide` + `storage_service.WideRecord`，却计入 collector 性能集（亦使 collector 测试依赖 sink/storage 源）。→ 迁 tests/sink_service 或 cross_module。
- 轻微：`routing/test_command_state.py` 纯领域状态机与 `configuration/test_rpc_bounds.py` 纯映射测试以 module 计入模块集（重判 unit；计数口径上 unit/module 分层失真）。

## 2 违反冻结设计
- `test_kafka_v3_encode_and_storage_validation_baseline` 与现行 `encode_kafka_wide(point_types=…)` 契约不一致，**当前 FAIL**（曾随“新增必填 point_types”契约变更未同步——测试侧陈旧而非生产缺陷）。
- 设计 §10.1 明文“NATS/JetStream 的实际发布、PubAck、可靠重放与确认须使用真实 Broker 验证”“工业协议对端使用独立真实协议 Server”：两树**零**真实 NATS / 零协议 Server 测试，若模块验收按现状计 PASS 即违反冻结验收要求（测试实现缺口而非单测错误）。
- `test_gateway_simulation_session` 标 `real_service` 且文档称“真实 … Gateway 上的 APPLIED 确认闭环”，实际 APPLIED/REJECTED 由脚本产生——表述越界（须注明 contract double）。

## 3 未覆盖 TC/SC/异常分支（缺口清单）
- COL：ReloadConfig 四态出口、Diagnose 分段、Watch 全部语义、无配置冷启动不 READY、SIGTERM drain、真实协议对账、真实 JetStream ACK、UR01/03/05/06/07 多数 E01/E02、非功能全谱。
- CMD：TC-03 查询面几乎全缺、TC-04 全缺、无配置/无控制权不 READY、RecoverDeviceControl 服务入口、真实协议写次数、真实审计 ACK、非功能全谱；CMD-UR01/05/06/07 的 E01..E04 分母无逐条测试映射。
- 注意：每 TC 判据含“全部 UR 异常”分母，现有测试多为设计内自选分支，未见按 UR 异常表逐条对账的测试映射（两设计 §10.4 表 10-11/10-7 均要求）。

## 4 断言不足（名称承诺>断言）
- `test_legal_transitions`（15 参数）：`validate_transition(...)` 隐式不抛，无显式断言/消息。
- `test_runtime_payload_above_the_static_floor_is_wholly_rejected_and_not_persisted`：“不持久化”未直接断言（仅 raises）。
- `test_interrogation_requires_protocol_capability` 等 raises 型可用 match 信息承载语义，可接受；上两条建议补。

## 5 Mock/Fake 冒充真实确认
- **结构性缺口**：模块自身 JetStream ACK 证据全替身（collector publisher/outbox 的 PubAck→删除、exactly-once 重放；commander AuditDelivery 的“NATS 中断/恢复”）；工业协议“现场零写/写次数”全部由 FakeSession.one_calls 推断；Gateway APPLIED 由脚本产生。测试自身多数带 `mock_service` 或类名诚实（FakeSession/ScriptedTransport），**风险在验收台账误计为真实确认**。
- 正例：`test_r1f1_control_safety::test_isolate_without_local_session_fails_closed_and_keeps_block` 显式拒绝“新建 Session 后立即关闭”伪造证据；`test_recovery_repository` 拒绝 outbox 存 attestation 原文。
- 违规候选标注：`test_audit_delivery`/`test_audit_health` 模拟 NATS 故障却无 `mock_service` 标记；`test_gateway_simulation_session` 的 `real_service` 须限定于传输层。

## 6 无执行证据计入验收
- 本次全量执行 331/332 绿、1 FAIL（kafka_v3 基线）；两树 0 skip/0 xfail。任何将该 FAIL 基线计为通过的历史台账须修正。
- performance marker 测试默认不进快门禁（`pyproject` 注明由 scripts/ci_gate.py 单独触发）；非功能达标判定不得以“微基准存在”替代执行证据。
- 本审查为静态+一次执行取证；不等同独立验收执行记录。

## 7 同 TC 重复计数
- “保守 UNKNOWN 恢复”同时存在于 `test_event_repository`（2 例）、`test_sqlite_writer_concurrency`（2 例）、`test_request_recovery_real_sqlite`（1 例）——同一判据 5 例，验收勿多计。
- 幂等（同 caller+request_id）在 `test_request_idempotency_real_sqlite`（3 例）与 `test_queued_executor`（3 例）双覆盖（互补视角，但 TC-02 计数应合并）。
- 串行批量逐点裁决在 `test_sqlite_writer_concurrency`（4 矩阵例）与 `test_r1f1_control_safety`（4 例）互补重叠。

## 8 废弃测试/fixture
- `tests/commander/conftest.py` marker 归属表引用 **15+ 个不存在文件**（test_hot_reload、test_sqlite、test_nats_jetstream_real、test_audit_shutdown_real、test_modbus_real_link、test_service_e2e_real_stack、test_lifecycle、test_control_flow、test_concurrency、test_crash_recovery、test_capacity、test_field_protocol、test_grpc、test_common_service、test_commander_service、test_performance）——旧目录布局遗留死表，且暗示 TC-04/真实链路测试曾规划或已丢失。
- 文件名 `test_r1f1_control_safety` 带历史轮次名（R1-F1），内容仍现行有效——建议改名但不必删。
- collector conftest 声明退役 v2 app_factory 故意缺席——正常。

## 9 marker 不一致
- 3 文件零 pytestmark：`test_batch_builder.py`、`test_batch_builder_wide.py`、`test_publisher_empty_cycle.py`（靠 conftest 推断）。
- 几乎全部文件缺显式 objective（functional/reliability）；`tests/commander/conftest.py` 关键词表给 test_command_state/test_event_repository 等补 reliability，却漏 `test_recovery_repository`（同性质得 functional）——目标维度不一致。
- scope 错标/缺失：`test_batch_throughput` 无 scope；纯逻辑文件标 module（telemetry/metrics_emitter/static_signature/command_state/auth/rpc_bounds/wide_row/current_runtime_config/batch_builder*）。
- `test_publisher_sample_evidence` 用 `_FakeConnection` 无 mock_service；`test_gateway_simulation_session` real_service 口径需限定；conftest 按函数名关键词（fail/multi/happy…）自动补场景 marker 较粗糙（如名字含 "fail" 即 exception）。
- 每测试恰一 Scope 一 Objective 在**推断后**机械成立，显式声明面不达标。

## 10 CI 选择问题（仅记录）
- `scripts/ci_scope.py`：tests/collector/ 与两服务 inbound/grpc 归 PR target；publisher.py/batch_builder.py 有专线映射；performance marker 需 ci_gate 单独触发。
- commander 无 performance 目录/文件，CI 性能选择器对该模块永远空转（与非功能缺口一致）。

---

# 五、处置分布与结论

## 5.1 处置分布（按测试文件/文件内分组，共 31 个测试文件 + 2 共享 helper）

| 处置 | 对象 |
|---|---|
| 保留（或保留+补 marker/微修断言） | collector：acquisition_runtime、metrics_emitter、switch_task_state、telemetry、rpc_authorization、rpc_bounds、static_signature、wide_row_limits、batch_builder、batch_builder_wide、publisher、publisher_empty_cycle、publisher_hot_reload、publisher_sample_evidence、reliable_outbox；commander：auth、request_idempotency、audit_delivery、audit_health、event_repository、persistence_service_health、recovery_repository、sqlite_writer_concurrency、queued_executor、r1f1_control_safety、unknown_settlement、request_recovery、command_state、gateway_simulation_session（保留但修标注） |
| 修复 | `test_batch_throughput::test_kafka_v3_encode_and_storage_validation_baseline`（契约参数 `point_types`）；`test_gateway_simulation_session` 真实性标注/文档表述；`test_legal_transitions` 显式断言；runtime_payload 例补“不持久化”断言；commander conftest 死 marker 表 |
| 迁移 | `test_kafka_v3_encode_and_storage_validation_baseline` → tests/sink_service 或 tests/cross_module |
| 补充（TC 缺口） | 真实协议 Server 对端全组（COL TC-01/04、CMD TC-02）；真实 JetStream PubAck/重放全组；Diagnose/Watch 全组（COL TC-03）；ReloadConfig 四态全组（COL TC-02、CMD TC-04）；Commander 查询面全组（TC-03）；无配置/无控制权冷启动（两 TC-01）；SIGTERM drain；RecoverDeviceControl 服务入口；两模块非功能负载组 |
| 删除 | 无必须删除的测试；删除 conftest 死文件表条目属修复 |

## 5.2 关键发现 TOP（可定位）
1. **`tests/collector/performance/test_batch_throughput.py:163`** — 唯一 FAIL：`encode_kafka_wide() missing 'point_types'`，陈旧契约+归属错误（sink/storage 编解码在 collector）。
2. **真实性结构性缺口** — 两树 0 真实 NATS / 0 协议 Server（`tests/conftest.py` 的 modbus_server/iec104_server 与 nats_service 夹具无人使用）；JetStream ACK 与现场写次数全部替身自证，直接顶撞 §10.1 冻结要求。
3. **Commander TC-04 全缺** — ReloadConfig 四态/活动 Hash/旧命令绑定零测试；conftest 死表中的 `test_hot_reload` 佐证遗失。
4. **Commander TC-03 基本全缺** — 查询/Watch/GetConfig 出口零测试，仅 `_page/_scalar` helper 与 io_settled 语义。
5. **Collector TC-03 出口缺** — 指标内核（空窗口不伪 0 等）扎实，但 Diagnose 分段/Watch/GetMetrics 出口与零写证明为零。
6. **`tests/commander/conftest.py` 死 marker 表**（15+ 不存在文件）+ 按函数名关键词自动补标——marker 治理债。
7. **`test_gateway_simulation_session` real_service 口径** — 传输真实、业务反馈脚本；若计物理反馈证据即属 mock 冒充（类别 5 边缘）。
8. **恢复/幂等判据多文件重复** — 同 TC 判据 5 处实现，验收计数须去重（类别 7）。
9. **纯逻辑测试批量标 module** — Scope 维度失真（类别 9/1），影响 unit/module 分层统计。
10. **非功能全谱缺失** — 两模块 §10.3 负载工况均无对应测试（仅 2 个 fake 微基准 + 1 FAIL）。

## 5.3 总判
- 测试**逻辑实现质量总体较高**（真实 SQLite 账本/审计、保守 UNKNOWN、fail-closed 零写、批量裁决矩阵、指标空窗口语义等均为实打实断言；0 skip/0 xfail；331/332 可执行绿）。
- 但按冻结设计 §10 的**模块独立验收强制边界**（真实协议对端、真实 JetStream PubAck、TC 含全部 UR 异常分母）衡量，tests/collector 与 tests/commander 均为 **PARTIAL**：TC-01/02 逻辑面强、真实证据面缺；COL TC-03 出口缺、CMD TC-03/04 基本缺；非功能缺失。
- 若以现状计入 MODULE_ACCEPTANCE PASS，将同时触发类别 2（违反 §10.1 真实性）、类别 5（替身自证被计真实确认）、类别 6（1 个 FAIL 项）风险；建议以本表“补充”清单作为下一轮测试实现范围。
