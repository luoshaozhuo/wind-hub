# wind-hub D5 Sink DLQ 生产缺陷独立复测（2026-11-29）

## 1. 裁决

本轮 DLQ 修复范围 **D5=PASS**。永久非法 Kafka 选择在真实 JetStream 中进入 DLQ，持久 PubAck 后才 ACK；DLQ 故障、容量耗尽、恢复、Durable 重启、暂时 I/O、UNKNOWN 和取消均通过。600 秒容量与生产就绪资格本轮 **NOT_RUN**，不据此宣称 READY_FOR_PRODUCTION。

| 裁决项 | 结果 | 依据 |
|---|---|---|
| STATIC_GATES | **PASS** | Ruff、format 112 文件、mypy 51 文件通过。 |
| SINK_BUILDER_REVERT | **PASS** | KafkaOutput 与 d22fc7e8 原实现字节一致。 |
| SINK_INVALID_SELECTION_DLQ | **PASS** | Kafka 点级子集进入 DLQ，零目标写入，DLQ 后源 ACK。 |
| SINK_DLQ_PUBACK_BEFORE_SOURCE_ACK | **PASS** | 非法批/非法选择均在真实 DLQ PubAck 后才结清源消息。 |
| SINK_DLQ_FAILURE_RETRY | **PASS** | DLQ 不可用、容量耗尽、PubAck 失败不 ACK，恢复后重投终局。 |
| SINK_DURABLE_RESTART_RECOVERY | **PASS** | STOP/重启保留 Durable 身份与未确认责任。 |
| SINK_TRANSIENT_IO_RETRY | **PASS** | 暂时 Kafka 错误和 UNKNOWN 不被误判永久非法，恢复后交付。 |
| SINK_ACK_SAFETY | **PASS** | 真实 JetStream 11/11、DLQ System 4/4，零 skip。 |
| D5 | **PASS（仅本轮 DLQ 范围）** | 600s 容量、双通道与生产资格未重新验收。 |

未创建分支/PR、未合并 main、未 force push；未放宽断言、未新增 skip/xfail，未运行新一轮性能测试。

## 2. Git 与实际范围

- 分支：`feat/storage-wide-table-completion-20261125`。
- 任务目标 SHA：`df3bdd7114935ad37fedd932abbb4d8e1c335eec`。
- fetch 后实际 HEAD：**`28cdc0d43f1c9d9b9ab6ecdd6b6e055af39ed811`**，本地与 upstream 一致，工作树初始干净。
- 远端已包含目标修复及后续 `141702695`（DLQ 容量/保留期精确匹配）、`28cdc0d43`（设计勘误）。未回退远端，实际验收最新 HEAD。
- `builder_revert.diff` 为空，`git diff --exit-code d22fc7e8..HEAD -- realtime_adapters.py` 返回 0，证明 Builder 提前结算完整撤销。
- 生产修复：`reliable_engine.py` 捕获永久非法完整行选择 ValueError，调用 `_dlq_with_heartbeat`；只有 DLQ 成功才返回终局。DLQ 失败继续外抛，由既有 NAK/重试路径保留源责任。
- 后续修复要求 Broker DLQ `max_bytes/max_age` 与 Service 配置精确相等，防止运行时保留契约静默漂移。
- 证据：[d5_sink_dlq_retest_20261129_evidence](d5_sink_dlq_retest_20261129_evidence/)，命令见 `commands.txt`。

## 3. 静态与回归结果

| 范围 | 结果 | 证据 |
|---|---|---|
| Ruff / format / mypy | PASS | `static_final.log` |
| Sink 单元+组件 | **430/430** | `sink_unit_component_final.log/.xml` |
| 真实 JetStream Integration | **11/11，0 skip** | `real_nats_final.log/.xml` |
| 真实 DLQ 容量/恢复 System | **4/4** | `dlq_recovery_system.log/.xml` |
| 非法选择与合法零匹配定向 | **2/2** | `selection_targeted.log` |
| DLQ/容量/Builder 定向回归 | PASS | `targeted_unit.log/.xml` |

真实服务端为 nats-server **2.10.29**，来自既有 pin 的 `nats:2.10-alpine` 镜像。每个 Integration 用例使用独立真实进程和文件存储；未以 mock Broker 或 skip 替代。

## 4. 九项重点验证

1. **Kafka 点级子集非法选择**：`test_kafka_point_subset_requires_dlq_before_ack` 通过；目标写入 0，DLQ 非法批计数 1，源 ACK 1。
2. **PubAck 后才源 ACK**：非法 JSON 由两个 Durable 分别产生 DLQ 证据，真实 Consumer 结清；永久选择走同一持久路径。
3. **DLQ 不可用/容量耗尽/PubAck 失败**：删除 DLQ Stream 时源消息持续未确认并发生真实重投；`test_dlq_recovery.py` 证明容量满导致 PubAck 失败时源不 ACK、旧 DLQ 证据不覆盖。
4. **DLQ 恢复**：重建 DLQ 后，同一未确认消息完成持久 DLQ 和源 ACK。
5. **STOP/重启**：同名 Durable 重绑保留未确认责任，已确认与未确认 Delivery 不混淆。
6. **合法来源零匹配**：新增多设备范围 Delivery，收到权限外设备批后正常跳过并 ACK，无目标写入、无 DLQ。该场景与 Kafka 点级非法子集严格区分。
7. **暂时 Kafka I/O**：失败/UNKNOWN 模式只重试，不误判永久非法；恢复后目标确认和源 ACK 完成。
8. **UNKNOWN、部分成功、取消**：既有独立 ACK、共享池、UNKNOWN settle、取消/close/Future 所有权测试全部通过。
9. **DLQ 可追溯记录**：新增断言逐项核对 `delivery_id`、`consumer`、`source_stream`、正数 `source_sequence`、subject、PERMANENT 分类、原始 payload Base64 解码和 SHA-256；记录含可复原原始载荷。

## 5. 测试契约迁移与失败原文

本轮未修改生产文件，仅做真实 Fixture/断言迁移：

- Builder 撤销后，同步移除上轮仅适用于提前结算的两项测试；其余 Kafka Builder 契约保持。
- 4 个 subject seam Fixture 从旧的 2GiB/24h 改为当前配置的精确 1GiB/86400s，避免在到达目标 Durable 校验前被新 DLQ 容量守卫拒绝。
- 组件测试由“ValueError 外抛”迁移为“调用 DLQ、无部分写入、rejected+1”。
- 非法批的 `dlq_invalid_batches_total=1` 与逐点 `dlq_total` 分开；不再错误要求二者都为 1。
- `_settled()` 必须观察到真实投递后才允许 pending=0 判 settled，排除未投递竞态。

初测保留：单元组件曾 6 failed / 426 passed；真实 NATS 曾 9 passed / 1 failed，失败为 `dlq_total` 口径断言，而不是 DLQ 未持久化。最终全套均通过。各初始日志与最终日志均保留，不选择性删除失败。

## 6. 最终结论

目标任务中的 DLQ 生产缺陷已在最新 HEAD 上关闭，所有指定可靠性门禁 **PASS**。本轮没有新的生产缺陷，也没有生产结构修改。600 秒容量、双通道稳定容量和生产就绪资格仍为 **NOT_RUN/待独立验收**；D5 的 PASS 仅适用于本轮 DLQ 修复范围。
