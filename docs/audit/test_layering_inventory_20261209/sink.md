# Sink Service 测试符合性审查

**审查日期**: 2026-12-09
**审查范围**: tests/sink_service/ 全部测试（232 nodeid / 25 个含测试的文件）
**审查依据**: Sink_Service_软件设计_v2_29 §10 (SINK-TC-01~04, RE-01~12) + ai_shared/rules/testing.md

---

## 总体统计

| 项目 | 数量 |
|------|------|
| 含测试文件 | 25 |
| 总 nodeid | 232 |
| 实际 Scope: unit | ~178 (76.7%) |
| 实际 Scope: module | ~54 (23.3%) |
| 实际 Scope: cross_module / e2e | 0 |
| 使用真实外部服务 | ~30 nodeid |
| 使用 mock/fake 替身 | ~202 nodeid |
| 证据 IMPLEMENTED | ~160 |
| 证据 PARTIAL | ~55 |
| 证据 MISSING | ~17 (TC-03/04 缺口) |

### 处置分布

| 处置 | 文件级 | 说明 |
|------|--------|------|
| 保留 | 15 | 逻辑正确、断言充分 |
| 迁移 | 3 | marker 归属错误需重标记 |
| 修复 | 4 | marker 缺失/错误、断言缺陷 |
| 补充 | 5 | TC/RE 覆盖缺口需新增测试 |
| 删除 | 0 | 无完全废弃测试 |

### 问题类别命中

| 类别 | 命中数 | 关键文件 |
|------|--------|----------|
| 1 归属错误 | 6 文件 | history_error/output_policy/fault_matrix/realtime_cache/kafka 系列 |
| 2 违反冻结设计 | 1 | test_kafka_wire_b3_bytes (nonfinite 测试) |
| 3 未覆盖 TC/RE | 8 缺口 | TC-02/TC-03/TC-04/RE-02/RE-11/RE-12 |
| 4 断言不足 | 2 | nonfinite 测试、real_link 覆盖窄 |
| 5 Mock 冒充真实确认 | 4 文件 | kafka 系列全部用 fake producer |
| 6 无执行证据计入验收 | ~55 nodeid | kafka fake 系列不可作 Kafka ACK 证据 |
| 7 同一 TC 重复计数 | 1 组 | kafka_wire 三文件编码覆盖重叠 |
| 8 废弃测试 | 0 | — |
| 9 Marker 不一致 | 6 文件 | 见详细表 |
| 10 CI 选择问题 | 2 | mock/real 混排、performance 标记无效 |

---

## 详细审查表

### 1. test_realtime_real_link.py

| 字段 | 内容 |
|------|------|
| **nodeid** | `test_realtime_batch_lands_in_real_redis_through_real_nats` ×1 |
| **文件** | tests/sink_service/test_realtime_real_link.py |
| **被测模块** | CurrentSinkRealtime (realtime_runtime) |
| **当前 marker** | module / functional / real_service / docker |
| **实际 Scope** | module（Sink + 第三方 NATS/Redis = module） |
| **Fixture** | 真实 NATS (127.0.0.1:4222) + 真实 Redis (127.0.0.1:16379)；RedisTestClient 独立 RESP 客户端 |
| **Mock 对象** | 无 |
| **实际断言** | 通过真实 NATS 发布 SampleBatch 后，独立 RESP 客户端在真实 Redis 的正确 key 上读到 value=42.0 |
| **设计判据** | SINK-TC-01（实时派发到 Redis）/ RE-02（真实协议出口之一） |
| **处置** | **保留** — 真实链路证据完整，NATS 发布→Redis 落地用独立客户端核对 |
| **证据状态** | IMPLEMENTED |

**备注**: 仅覆盖 1 个值/1 个 key/1 个设备。SINK-TC-01 要求坏质量/过期不伪造有效值、未知确认不重试旧值覆盖新值等语义，本文件仅验证 happy path，故障语义由 test_realtime_outlet_faults (mock_service) 和 test_redis_ttl 补充。

---

### 2. test_worker_process_ipc.py

| 字段 | 内容 |
|------|------|
| **nodeid** | `test_two_worker_roles_are_independent_os_processes`, `test_ipc_request_correlation_and_generation_fence`, `test_worker_exit_is_confirmed_before_release` ×3 |
| **文件** | tests/sink_service/test_worker_process_ipc.py |
| **被测模块** | SinkDataWorker (worker_process) |
| **当前 marker** | module / reliability |
| **实际 Scope** | module（真实 spawn 多进程 + IPC 管道，无外部业务模块参与） |
| **Fixture** | 真实 multiprocessing spawn 子进程；Pipe IPC |
| **Mock 对象** | 无（monkeypatch 设环境变量指向 tmp 目录） |
| **实际断言** | 两个 worker 是独立 PID 且异于父进程；IPC 请求关联 request_id；旧代际命令被拒（stale）；超长 request_id fail-closed；SHUTDOWN 后 join 确认退出、PID 不再存活 |
| **设计判据** | SINK-TC-03（配置代际围栏、STOP 语义）/ RE-08 |
| **处置** | **保留** — 真实进程证据，覆盖 PID 分离、代际围栏、确认退出 |
| **证据状态** | IMPLEMENTED |

---

### 3. test_history_error_classification.py

| 字段 | 内容 |
|------|------|
| **nodeid** | `test_permanent_history_states_are_routed_to_the_dlq_terminal[error0..5]` ×6 + `test_transient_io_faults_are_not_misclassified_as_corrupt_history[error0..2]` ×3 + `test_permanent_and_transient_os_errors_are_distinct` ×1 = **10** |
| **文件** | tests/sink_service/test_history_error_classification.py |
| **被测模块** | CurrentReliableDeliveryRuntime._encode_kafka_wide（异常分类逻辑） |
| **当前 marker** | module / functional |
| **实际 Scope** | **unit**（纯逻辑测试：object.__new__ 构造 runtime + _FailingArchive stub，无外部服务） |
| **Fixture** | tmp 目录环境变量 |
| **Mock 对象** | _FailingArchive（替代真实语义归档） |
| **实际断言** | FileNotFoundError/IsADirectoryError/NotADirectoryError/PermissionError/DecodeError/ValueError → 被分类为永久（ValueError "historical semantic binding"）；OSError/BlockingIOError/ChildProcessError → 原样抛出（不误判为永久） |
| **设计判据** | SINK-TC-02（DLQ 终局分类）/ 冻结设计 §8.6 |
| **处置** | **迁移**（marker 修正为 unit）+ **保留**（逻辑断言充分） |
| **证据状态** | IMPLEMENTED（纯逻辑） |

**问题**: 归属错误 (类别1)。标记为 module 但纯 unit 测试。功能上正确——永久/瞬时分类边界清晰。

---

### 4. test_p1_idempotence_and_redis_db.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 幂等矩阵 ×6 + null/illegal ×5 + absent + acks + redis_db_index + db_index_valid = **15**（其中 redis_db_index 为 async 真实 Redis） |
| **文件** | tests/sink_service/test_p1_idempotence_and_redis_db.py |
| **被测模块** | SinkDataWorker 配置校验 + RedisOutput (realtime_adapters) |
| **当前 marker** | module / functional |
| **实际 Scope** | unit（配置校验）+ module（Redis 真实写入）→ 混合，整体按 module 计 |
| **Fixture** | 真实 Redis (127.0.0.1:16379) + RedisTestClient |
| **Mock 对象** | 配置校验部分无 mock；Redis 测试无 mock |
| **实际断言** | enable_idempotence 严格拒绝错误值 (0/False/2/-1/None/"1"/1.0/{}/[])；缺省被拒；acks 必须为 "all"；db_index=3 真实写入 DB 3 且 DB 0 无该键 |
| **设计判据** | SINK-TC-02（幂等/acks=all）/ SINK-TC-01（Redis db_index 隔离）/ RE-03~04 |
| **处置** | **保留** — 配置验证矩阵完整；Redis 隔离真实证据 |
| **证据状态** | IMPLEMENTED |

---

### 5. delivery/test_capacity_audit_shutdown.py

| 字段 | 内容 |
|------|------|
| **nodeid** | `test_stop_waits_for_source_task_before_closing_broker_resources`, `test_caller_cancel_does_not_ack_or_close_unsettled_work` ×2 |
| **文件** | tests/sink_service/delivery/test_capacity_audit_shutdown.py |
| **被测模块** | CurrentReliableDeliveryRuntime.stop() 关闭序列 |
| **当前 marker** | module / **asyncio**（缺 objective marker） |
| **实际 Scope** | **unit**（object.__new__ + _Adapter/_Client stub，纯逻辑） |
| **Fixture** | 无 |
| **Mock 对象** | _Adapter, _Client（替代 Kafka adapter 和 NATS client） |
| **实际断言** | stop() 等待源任务完成后才关闭 broker 资源；调用方 cancel 不 ACK 也不关闭未结算工作 |
| **设计判据** | SINK-TC-02（未结算不 ACK）/ RE-06（可信 ACK 前不得确认） |
| **处置** | **修复**（marker：加 functional objective；scope 改 unit）+ **保留** |
| **证据状态** | IMPLEMENTED（纯逻辑） |

**问题**: Marker 不一致 (类别9)。`asyncio` 不是合法 objective marker（objective 仅限 functional/reliability/performance）。

---

### 6. delivery/test_current_config_scalar.py

| 字段 | 内容 |
|------|------|
| **nodeid** | `test_sink_grpc_concurrency_decodes_sqlite_uint64` + `test_sink_grpc_concurrency_rejects_invalid_or_ambiguous_values[fields0..5]` ×6 = **7** |
| **文件** | tests/sink_service/delivery/test_current_config_scalar.py |
| **被测模块** | sink_service.main._max_active_rpcs |
| **当前 marker** | **module**（缺 objective marker） |
| **实际 Scope** | **unit**（纯配置解码函数） |
| **Fixture** | 无 |
| **Mock 对象** | 无 |
| **实际断言** | uint64_value=64 正确解码；空/字符串/bool/0/513/多值全部 ValueError |
| **设计判据** | SINK-TC-03（配置解码边界） |
| **处置** | **修复**（marker 加 functional；scope 改 unit） |
| **证据状态** | IMPLEMENTED |

**问题**: Marker 不一致 (类别9) + 归属错误 (类别1)。

---

### 7. delivery/test_output_policy.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 14 tests（constructor / foreign_source / stale / out_of_order / conflicting_task / cache_capacity / change_detection / periodic / on_change / heartbeat / chunk_500 / writer_failure / evidence_bounded / evidence_fanout）|
| **文件** | tests/sink_service/delivery/test_output_policy.py |
| **被测模块** | RealtimeEngine (application/realtime) |
| **当前 marker** | module / reliability |
| **实际 Scope** | **unit**（生产 RealtimeEngine + RecordingWriter 纯进程内替身，无外部服务） |
| **Fixture** | 无 |
| **Mock 对象** | RecordingWriter（BatchWriter port 替身） |
| **实际断言** | 策略参数校验拒绝；外来来源忽略不计数；过期样本丢弃；乱序/重复丢弃；task 冲突隔离；容量拒绝但保留点接受更新；absolute/relative 阈值变化检测；periodic 定时发射；on_change 阈值内静默；change_with_heartbeat 重发；500 点分批；写失败重试后交付；确认证据有界 + 扇出保全 |
| **设计判据** | SINK-TC-01（策略派发）/ RE-01 |
| **处置** | **保留**（策略逻辑断言全面）+ **迁移**（scope 标注改 unit） |
| **证据状态** | IMPLEMENTED（逻辑层） |

**问题**: 归属错误 (类别1)。标记 module 但纯 unit。RecordingWriter 是进程内替身，不是真实 Redis/Modbus/Gateway。

---

### 8. delivery/test_realtime_fault_matrix.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 17 tests（hung_write / slow_writer / cancelled_write / close_waits / close_refuses_quarantine / cancelled_scheduler / failing_outlets / expired_cache / fresh_sample / preserve_upstream / on_task_finished / invalid_latency / scheduler_death / dead_delivery / stop_restart / stop_budget / sustained_offers）|
| **文件** | tests/sink_service/delivery/test_realtime_fault_matrix.py |
| **被测模块** | RealtimeEngine + _SerializedTarget (realtime_runtime) |
| **当前 marker** | module / reliability / fault_injection |
| **实际 Scope** | **unit**（生产引擎 + 手写 fake writers at BatchWriter port；无外部服务） |
| **Fixture** | 无 |
| **Mock 对象** | RecordingWriter, HangingWriter, SlowWriter, CountingTarget, RaisingWriter, FailClosedWriter, InvalidLatencyWriter, ExplodingLatencyWriter |
| **实际断言** | 挂起写被隔离且其他出口继续交付；慢写串行且每样本结算一次；取消保留 I/O 所有权；close 等待在途写且容忍失败；隔离会话 close 拒绝释放；调度器取消不伪造确认；故障出口不阻塞健康出口；TTL 过期清扫；max_age 钳制；preserve_upstream 保留原 staleness；task 完成报告；无效延迟不杀调度器；调度器死亡可报告可恢复；STOP 释放任务无泄漏；STOP 有界完成；持续确认 |
| **设计判据** | SINK-TC-01（故障矩阵）/ RE-01 |
| **处置** | **保留**（P1 故障矩阵覆盖全面）+ **迁移**（scope 改 unit） |
| **证据状态** | IMPLEMENTED（逻辑层） |

**问题**: 归属错误 (类别1)。所有 writer 均为替身，不构成真实出口故障证据。

---

### 9. delivery/test_realtime_outlet_faults.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 9 tests（redis_timeout / redis_drop / redis_refused / gateway_transport / gateway_timeout / gateway_mismatch / gateway_partial / lease_expiry / lease_outage）|
| **文件** | tests/sink_service/delivery/test_realtime_outlet_faults.py |
| **被测模块** | RedisOutput + GatewayOutput (realtime_adapters, gateway) |
| **当前 marker** | module / reliability / fault_injection / **mock_service** |
| **实际 Scope** | module（生产 adapter 通过真实 TCP/gRPC 对端交互） |
| **Fixture** | 真实 TCP socket (RespPeer scripted peer) + 真实 gRPC server (FakeGateway servicer) |
| **Mock 对象** | RespPeer（scripted RESP peer，手写 TCP 服务器）；FakeGateway（gRPC servicer 替身 G1） |
| **实际断言** | Redis 超时/断连/拒绝连接→error outcome 且可恢复；Gateway transport 失败 fail-closed 无盲重试；写超时标记 lease 不健康；结果不匹配围栏 lease；部分失败结算但不确认；lease 过期拒绝写入且重新获取重建出口；lease 中断保留新鲜样本、过期样本丢弃并计数 |
| **设计判据** | SINK-TC-01（Redis/Gateway 出口故障）/ RE-02（三出口真实协议） |
| **处置** | **保留**（adapter 层故障矩阵）+ **补充**（需真实 Gateway G1 lease 测试） |
| **证据状态** | **PARTIAL**（生产 adapter 用真实 TCP/gRPC 通信，但对端是 scripted peer 而非真实 Redis/G1） |

**问题**: Mock 冒充真实确认 (类别5)。Gateway lease 语义用 FakeGateway 验证——lease 授予/续期/过期是 G1 侧行为，FakeGateway 的 ClaimTargets 是硬编码返回，无法证明真实 G1 的 lease 语义。RespPeer 虽用真实 RESP 协议但非真实 Redis，Redis 一致性行为（Lua 脚本原子性、TTL 精度）未验证。**该文件 marker mock_service 正确标注了真实性。**

---

### 10. kafka/test_kafka_attempt_counters.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 5 tests（success_builders / single_builder / confirm_rejection / send_batch_rejection / disconnected）|
| **文件** | tests/sink_service/kafka/test_kafka_attempt_counters.py |
| **被测模块** | KafkaOutput 尝试计数逻辑 |
| **当前 marker** | module / reliability / **kafka** |
| **实际 Scope** | **unit**（fake producer 纯进程内测试） |
| **Fixture** | 无 |
| **Mock 对象** | _FakeProducer, _FakeBuilder, _FakeConfirmation, _FakeClient, _FakeCluster（完整 aiokafka 替身） |
| **实际断言** | successful_attempts 按 Builder Future 计不按 Record；单 Builder 一次成功=1 attempt；确认拒绝计 failed_attempts=3/successful=0；send_batch 拒绝计 1 failed；未连接保持 0/0 |
| **设计判据** | SINK-TC-02（Kafka ACK 计数） |
| **处置** | **保留**（计数逻辑正确）+ **修复**（marker：加 mock_service；kafka marker 保留但明确是 mock） |
| **证据状态** | **PARTIAL**（fake producer 确认≠真实 broker ACK） |

**问题**: Mock 冒充真实确认 (类别5) + Marker 不一致 (类别9)。标记 kafka 但完全 mock。**不能作为真实 Kafka ACK=all 证据计入验收。**

---

### 11. kafka/test_kafka_device_stripes.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 7 tests（bounded_stripes / distinct_overlap / hash_collision / send_failure / close_reopen / without_open / ordered_dict）|
| **文件** | tests/sink_service/kafka/test_kafka_device_stripes.py |
| **被测模块** | KafkaOutput 设备锁 stripe 并发 |
| **当前 marker** | module / reliability |
| **实际 Scope** | **unit**（fake _BatchProducer） |
| **Fixture** | 无 |
| **Mock 对象** | _BatchProducer, _BatchBuilder, _Future, _Client, _Cluster（完整替身） |
| **实际断言** | 128 个 stripe 有界；不同分区并行且各自完全结算；hash 碰撞串行无损坏；send 失败报 error 无假成功；close/reopen 无未确认 Future；未 open fail-closed；partition cache 是 OrderedDict |
| **设计判据** | SINK-TC-02（Kafka 并发语义） |
| **处置** | **保留** + **修复**（scope 改 unit） |
| **证据状态** | **PARTIAL**（fake producer） |

**问题**: 归属错误 (类别1) + Mock 冒充 (类别5)。

---

### 12. kafka/test_kafka_encoded_batch.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 15（含 parametrize 2） |
| **文件** | tests/sink_service/kafka/test_kafka_encoded_batch.py |
| **被测模块** | KafkaOutput.write_encoded_batch（B2 BatchBuilder 路径） |
| **当前 marker** | module / reliability |
| **实际 Scope** | **unit**（fake producer） |
| **Fixture** | 无 |
| **Mock 对象** | _FakeProducer + 全套替身 |
| **实际断言** | 预编码 bytes 原样上线；分区解析失败零提交；metadata 失效不清空在途 Future；send_batch 失败 fail-closed；确认拒绝不当成功；未 open 报错；同 stripe 串行/异分区并行；同分区合并；共享确认失败双方不计成功；部分提交保留已确认前缀；分区派发不等先前确认；取消/关闭保留共享确认所有权；分区 wave 按需 coalescing |
| **设计判据** | SINK-TC-02（Kafka 编码投递契约） |
| **处置** | **保留**（B2 契约覆盖全面）+ **修复**（scope 改 unit） |
| **证据状态** | **PARTIAL**（fake producer） |

**问题**: 同上。

---

### 13. kafka/test_kafka_wide.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 16（含 parametrize 5） |
| **文件** | tests/sink_service/kafka/test_kafka_wide.py |
| **被测模块** | encode_kafka_wide / encode_kafka_wide_key (kafka_wire) |
| **当前 marker** | **无**（缺全部 marker） |
| **实际 Scope** | **unit**（纯编码逻辑） |
| **Fixture** | 无 |
| **Mock 对象** | 无 |
| **实际断言** | 14 字段信封完整；record_id 哈希正确；点值含 value_type 映射；partial record 拒绝；mixed time 拒绝；raw 需原始字节；business 保留源 point_id + 业务身份；非双射拒绝；key 仅含 wind_farm:device；非规范 hex 拒绝；超长 raw 拒绝；unpinned device_config 拒绝；时间戳不匹配拒绝 |
| **设计判据** | SINK-TC-02（Kafka 线协议编码） |
| **处置** | **修复**（补 module + functional marker） |
| **证据状态** | IMPLEMENTED |

**问题**: Marker 不一致 (类别9)。缺全部 marker。

---

### 14. kafka/test_kafka_wire_b3_bytes.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 10（含 parametrize 3+3） |
| **文件** | tests/sink_service/kafka/test_kafka_wire_b3_bytes.py |
| **被测模块** | encode_kafka_wide 大小/排序/确定性 |
| **当前 marker** | **module**（缺 objective marker） |
| **实际 Scope** | **unit**（纯编码 + WideRecord round-trip） |
| **Fixture** | 无 |
| **Mock 对象** | 无 |
| **实际断言** | 1/500/1024 点形成完整 wide record；子集拒绝；空行拒绝；重复编码确定性；Unicode UTF-8 非 ASCII 转义 |
| **设计判据** | SINK-TC-02（Kafka 线协议完整性） |
| **处置** | **保留** + **修复**（补 functional marker） |
| **证据状态** | IMPLEMENTED |

**问题** (类别2 违反冻结设计 + 类别4 断言不足):
- `test_nonfinite_values_are_rejected_at_sample_boundary` 仅测试 `json.dumps(allow_nan=False)` 的 Python 内建行为，**不是** Sink 的实际边界。无论 Sink 代码如何，此测试永远通过。断言对象错误。

---

### 15. kafka/test_kafka_wire_parity.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 55+（18 values × 3 times = 54 parametrize + 5 非参数化） |
| **文件** | tests/sink_service/kafka/test_kafka_wire_parity.py |
| **被测模块** | encode_kafka_wide 独立参考实现比对 |
| **当前 marker** | **module**（缺 objective marker） |
| **实际 Scope** | **unit**（纯编码比对） |
| **Fixture** | 无 |
| **Mock 对象** | 无 |
| **实际断言** | 14 字段信封 + record_id 哈希 + 值类型映射（i64/f64/bool/text/None）+ 时间戳 UTC 归一化 全部与独立参考实现字节级一致；PROTOCOL 拒绝 business 投影；raw 需原始字节；business 需完整投影；business 用业务身份；非法 payload 拒绝 |
| **设计判据** | SINK-TC-02（Kafka 线协议字节级正确性） |
| **处置** | **保留**（独立参考比对是强证据）+ **修复**（补 functional marker） |
| **证据状态** | IMPLEMENTED |

**问题**: Marker 不一致 (类别9)。编码覆盖与 test_kafka_wide 部分重叠 (类别7)——但 purpose 不同（parity 独立参考 vs wide 编码器行为），可接受。

---

### 16. modbus/test_modbus_lifecycle.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 3 tests（open_failure_rollback / close_release_port / repeated_open） |
| **文件** | tests/sink_service/modbus/test_modbus_lifecycle.py |
| **被测模块** | ModbusOutput 生命周期 |
| **当前 marker** | module / reliability / modbus |
| **实际 Scope** | module（真实 ModbusOutput 服务器 + socket） |
| **Fixture** | 真实 socket（free_port + holder） |
| **Mock 对象** | 无 |
| **实际断言** | open 失败回滚无半启动服务器；close 释放监听端口；重复 open 仅绑定一次 |
| **设计判据** | SINK-TC-01（Modbus 出口）/ RE-12（资源收敛） |
| **处置** | **保留** |
| **证据状态** | IMPLEMENTED |

---

### 17. modbus/test_modbus_output.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 10 tests |
| **文件** | tests/sink_service/modbus/test_modbus_output.py |
| **被测模块** | ModbusOutput 完整输出语义 |
| **当前 marker** | module / functional / modbus |
| **实际 Scope** | module（真实 Modbus TCP 服务器 + AsyncModbusTcpClient 独立客户端） |
| **Fixture** | 真实 pymodbus TCP 服务器 + 真实 AsyncModbusTcpClient |
| **Mock 对象** | 无 |
| **实际断言** | float32be 字序/质量码/寄存器映射；错误 unit/未映射/客户端写被拒；实时更新替换旧值；重复确认仅在镜像可读时；乱序不回滚；同时间冲突拒绝；过期镜像不可读；到达即过期不交付；非法质量/非有限值不损坏镜像；未映射点拒绝 |
| **设计判据** | SINK-TC-01（Modbus 完整输出语义）/ RE-02 |
| **处置** | **保留** — 真实 Modbus 协议行为验证，独立客户端核对 |
| **证据状态** | IMPLEMENTED |

**备注**: 这是 Sink 测试中真实协议验证最完整的文件之一。

---

### 18. modbus/test_modbus_target_wiring.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 13（含 parametrize 3+3） |
| **文件** | tests/sink_service/modbus/test_modbus_target_wiring.py |
| **被测模块** | Runtime DTO → ModbusOutput/RedisOutput/GatewayOutput 装配与契约 |
| **当前 marker** | module / functional / modbus |
| **实际 Scope** | module（DTO 装配 + 部分真实 Modbus 客户端验证） |
| **Fixture** | 真实 ModbusOutput + AsyncModbusTcpClient（仅首测试） |
| **Mock 对象** | 无（但多数测试只验证构造函数行为） |
| **实际断言** | DTO 装配正确启动真实服务器；共享 writer 仅构造一次；wire 契约违规拒绝（value_encoding/quality_encoding/quality_codes）；必须显式 quality_register_start；寄存器范围重叠/越界拒绝；无启用源点拒绝；不支持 target_type 拒绝；Redis/Gateway 派发不变；reliable Kafka 解析不变 + realtime Kafka 拒绝 |
| **设计判据** | SINK-TC-03（配置生命周期）/ SINK-TC-01（出口装配） |
| **处置** | **保留** |
| **证据状态** | IMPLEMENTED |

---

### 19. redis/test_realtime_cache.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 8 tests |
| **文件** | tests/sink_service/redis/test_realtime_cache.py |
| **被测模块** | NatsRealtimeIngress 路由/缓存 + RealtimeEngine 调度合并 |
| **当前 marker** | module / **performance** |
| **实际 Scope** | **unit**（FakeEngine + RecordingWriter/BlockingWriter，无真实 NATS/Redis） |
| **Fixture** | 无 |
| **Mock 对象** | FakeEngine, RecordingWriter, BlockingWriter, _FakeSubscription, _Msg |
| **实际断言** | 单/多 Delivery 扇出路由；源/设备/点过滤 + 负缓存；LRU 16384 容量 FIFO 淘汰；remove/热更新无陈旧路由；隔离变更保持低延迟即时路径；持续饱和合并到心跳 tick；恢复后回到即时触发；STOP 期间 pending 不多写 |
| **设计判据** | SINK-TC-01（路由/缓存）/ 性能合并策略 |
| **处置** | **保留**（路由/合并逻辑断言全面）+ **迁移**（scope 改 unit）+ **修复**（performance marker 不准确——无实际性能测量，应改 functional 或删 performance） |
| **证据状态** | **PARTIAL**（纯逻辑，无真实 NATS 消费确认、无真实 Redis 写入） |

**问题**:
- 归属错误 (类别1)：module 标注但纯 unit
- Marker 不一致 (类别9)：performance marker 但无性能测量（无吞吐/延迟基准）
- 500 点批量契约在注释中提到 "test_stage3_redis_batch_contract.py" 但该文件不存在于 tests/sink_service/（可能在 system tests）

---

### 20. redis/test_redis_ttl.py

| 字段 | 内容 |
|------|------|
| **nodeid** | 6 tests |
| **文件** | tests/sink_service/redis/test_redis_ttl.py |
| **被测模块** | RedisOutput TTL/过期/时序语义 |
| **当前 marker** | module / functional / redis / real_service |
| **实际 Scope** | module（真实 Redis + 生产 RedisOutput + 独立 RedisTestClient） |
| **Fixture** | 真实 Redis (redis_service session fixture) |
| **Mock 对象** | 无 |
| **实际断言** | staleness 窗口设置绝对过期且键过期；无 staleness 永久保留；到达即过期不创建键；过期键接受新样本；旧样本不回滚值；重复确认 + 身份冲突结算 |
| **设计判据** | SINK-TC-01 / RE-01（TTL/覆盖语义） |
| **处置** | **保留** — 真实 Redis 证据完整 |
| **证据状态** | IMPLEMENTED |

---

## TC/RE 覆盖缺口分析

### SINK-TC-01（实时派发到 Redis/Modbus/Gateway）

| 子项 | 覆盖 | 证据 | 缺口 |
|------|------|------|------|
| Redis 实时派发 | ✅ | real_link + redis_ttl + p1_redis_db | happy path 覆盖窄（1 值/1 键） |
| Modbus 实时派发 | ✅ | modbus_output (10 tests, 真实协议) | 完整 |
| Gateway 实时派发 | ⚠️ | outlet_faults (FakeGateway) | **无真实 G1 ClaimTargets lease 测试** |
| 坏质量/过期不伪造有效值 | ⚠️ | modbus_output + redis_ttl | Redis 非实时路径未测 |
| 未知确认不重试旧值覆盖新值 | ⚠️ | modbus_output (out_of_order) | Redis/Gateway 路径未专门测 |
| Gateway 目标须有效 ClaimTargets lease | ⚠️ | outlet_faults (FakeGateway lease) | **FakeGateway lease 硬编码返回 accepted=True，非真实 G1 行为** |
| UpdateVariables 不转发 Commander | ❌ | — | **完全缺失** |
| RE-01 TTL/覆盖 | ✅ | redis_ttl (6 tests) | 完整 |
| RE-02 三出口真实协议 | ⚠️ | Redis ✅ / Modbus ✅ / Gateway ❌ | **Gateway 需真实 G1** |

### SINK-TC-02（可靠历史交付/确认/故障恢复）

| 子项 | 覆盖 | 证据 | 缺口 |
|------|------|------|------|
| 真实 JetStream Durable 消费 | ❌ | — | **完全缺失——无任何 JetStream Durable 测试** |
| 真实 Kafka acks=all ACK | ❌ | — | **全部用 fake producer，无真实 broker ACK 证据** |
| 可信 Kafka ACK 前不得提前确认 | ⚠️ | capacity_audit_shutdown (stub) | 逻辑正确但无真实链路验证 |
| 重复投递显式幂等 | ⚠️ | p1_idempotence (配置层) | 运行时重复投递幂等未测 |
| DLQ 无法持久化不得虚报交付 | ❌ | — | **DLQ 写入/持久化完全缺失** |
| 消费者成功≠TDengine 入库 | ❌ | — | **完全缺失** |
| RE-03~07 | ⚠️ | 编码层覆盖强 (wire_parity 54+ params) | 运行时链路弱 |

### SINK-TC-03（配置与 Delivery 生命周期）

| 子项 | 覆盖 | 证据 | 缺口 |
|------|------|------|------|
| 同 Hash UNCHANGED | ❌ | — | **完全缺失** |
| 可安全切换 APPLIED | ❌ | — | **完全缺失** |
| 失败/需重启保留旧活动配置和 Hash | ❌ | — | **完全缺失** |
| STOP 不被 Watchdog 复活 | ⚠️ | test_stop_releases… | 仅 Engine 层 STOP，非 Watchdog 层 |
| SINK-UR07-E01 无配置不 READY | ❌ | — | **完全缺失** |
| SINK-UR07-E02 停止时未知交付幂等恢复 | ❌ | — | **完全缺失** |
| RE-08 | ⚠️ | IPC 代际围栏覆盖 | 配置切换/恢复缺失 |

### SINK-TC-04（指标与诊断）

| 子项 | 覆盖 | 证据 | 缺口 |
|------|------|------|------|
| 无数据不造 0 | ❌ | — | **完全缺失** |
| Broker ACK 与目标最终消费分层 | ❌ | — | **完全缺失** |
| Watch 强类型首帧/Gap/取消 | ❌ | — | **完全缺失** |
| 诊断不触发业务写 | ❌ | — | **完全缺失** |
| RE-09/10 | ❌ | — | **整体缺失** |

### RE-11（性能）

| 子项 | 覆盖 | 证据 | 缺口 |
|------|------|------|------|
| 30 台×10Hz 双通道负载 | ❌ | — | **完全缺失** |
| offered/received/accepted/delivered 分开计量 | ⚠️ | output_policy 有计数器断言 | 无实际负载验证 |
| 600 批/s、180000 值/s | ❌ | — | **完全缺失** |

### RE-12（资源收敛）

| 子项 | 覆盖 | 证据 | 缺口 |
|------|------|------|------|
| 进程/socket/task 收敛 | ⚠️ | modbus_lifecycle + fault_matrix (stop_restart) | 部分覆盖 |
| 内存/句柄收敛 | ❌ | — | **缺失** |

---

## 问题类别详细清单

### 类别 1: 归属错误 (6 文件)

| 文件 | 标记 | 实际 | 建议 |
|------|------|------|------|
| test_history_error_classification | module | unit | 改 unit |
| delivery/test_output_policy | module | unit | 改 unit |
| delivery/test_realtime_fault_matrix | module | unit | 改 unit |
| redis/test_realtime_cache | module | unit | 改 unit |
| kafka/test_kafka_attempt_counters | module | unit | 改 unit |
| kafka/test_kafka_device_stripes | module | unit | 改 unit |
| kafka/test_kafka_encoded_batch | module | unit | 改 unit |

### 类别 2: 违反冻结设计 (1)

| 文件 | 测试 | 问题 |
|------|------|------|
| test_kafka_wire_b3_bytes | test_nonfinite_values_are_rejected_at_sample_boundary | 仅测 `json.dumps(allow_nan=False)` 的 Python 内建行为，非 Sink 边界行为。断言对象错误，无论 Sink 代码如何都通过。 |

### 类别 3: 未覆盖 TC/RE (8 缺口)

1. **SINK-TC-02**: 无真实 JetStream Durable 消费链路测试
2. **SINK-TC-02**: 无真实 Kafka broker acks=all ACK 证据
3. **SINK-TC-02**: 无 DLQ 持久化验证
4. **SINK-TC-03**: 无配置 UNCHANGED/APPLIED 切换测试
5. **SINK-TC-03**: 无 SINK-UR07-E01/E02 测试
6. **SINK-TC-04**: 整体缺失（指标/诊断 4 个子项全空）
7. **RE-11**: 无性能负载测试
8. **RE-02**: Gateway 目标无真实 G1 lease 测试

### 类别 4: 断言不足 (2)

| 文件 | 测试 | 问题 |
|------|------|------|
| test_kafka_wire_b3_bytes | test_nonfinite_values | 断言 json.dumps 而非 Sink 行为 |
| test_realtime_real_link | (整个文件) | 仅 1 值/1 键 happy path，SINK-TC-01 多种子语义未验证 |

### 类别 5: Mock 冒充真实确认 (4 文件)

| 文件 | Mock 对象 | 冒充对象 | 影响 |
|------|-----------|----------|------|
| kafka/test_kafka_attempt_counters | _FakeProducer | Kafka broker ACK | 不能作 ACK=all 证据 |
| kafka/test_kafka_device_stripes | _BatchProducer | Kafka broker | 不能作并发交付证据 |
| kafka/test_kafka_encoded_batch | _FakeProducer | Kafka broker ACK | 不能作编码交付证据 |
| delivery/test_realtime_outlet_faults | FakeGateway | G1 Gateway lease | lease 语义非真实 G1 行为 |

### 类别 6: 无执行证据计入验收 (~55 nodeid)

kafka/ 目录下 attempt_counters + device_stripes + encoded_batch 共 27 个 nodeid 全部用 fake producer。若计入 SINK-TC-02 的 Kafka ACK 证据则违反规则。

test_realtime_cache (8 nodeid) 纯 FakeEngine，无真实 NATS 消费确认证据。

### 类别 7: 同一 TC 重复计数 (1 组)

test_kafka_wide (16) + test_kafka_wire_b3_bytes (10) + test_kafka_wire_parity (55+) = **81 nodeid** 都在验证 encode_kafka_wide 的编码正确性。虽然各有侧重（wide=编码器行为 / b3=完整性+确定性 / parity=独立参考字节比对），但对 SINK-TC-02 编码层的覆盖远超需求，而运行时链路（JetStream→Kafka ACK）为零。

### 类别 8: 废弃测试 (0)

未发现明显废弃测试。

### 类别 9: Marker 不一致 (6 文件)

| 文件 | 问题 |
|------|------|
| test_kafka_wide | 无任何 marker |
| test_kafka_wire_b3_bytes | 缺 objective marker |
| test_kafka_wire_parity | 缺 objective marker |
| delivery/test_capacity_audit_shutdown | asyncio 非合法 objective marker |
| delivery/test_current_config_scalar | 缺 objective marker |
| kafka/test_kafka_attempt_counters | 标 kafka 但全 mock，应加 mock_service |
| redis/test_realtime_cache | 标 performance 但无性能测量 |

### 类别 10: CI 选择问题 (2，仅记录)

1. tests/sink_service/ 下 mock_service 和 real_service 测试混排在同一目录/文件夹，CI 无法按真实性分离选择
2. test_realtime_cache 标 performance 会在 performance CI gate 中被选中执行，但其内容是纯逻辑测试，非真正性能验证

---

## 处置建议汇总

### 优先级 P0（补充测试覆盖缺口）

1. **SINK-TC-02 JetStream Durable→Kafka 真实链路**: 需新增真实 NATS JetStream Durable 消费 + 真实 Kafka producer acks=all 的集成测试
2. **SINK-TC-02 DLQ 持久化验证**: 需新增 DLQ 写入/持久化测试
3. **SINK-TC-03 配置生命周期**: UNCHANGED/APPLIED 切换 + SINK-UR07-E01/E02
4. **SINK-TC-04 指标与诊断**: 4 个子项全部缺失

### 优先级 P1（修复现有测试）

1. **test_kafka_wire_b3_bytes nonfinite 测试**: 重写为测试 Sink 实际的 nonfinite 拒绝边界
2. **Marker 修复**: 6 文件补/改 marker
3. **kafka 系列加 mock_service**: 明确标注不可作真实 ACK 证据

### 优先级 P2（迁移/整理）

1. 7 文件 scope 标注从 module 改 unit
2. 编码测试 81 nodeid 评估是否需精简（覆盖充分但不阻断）
