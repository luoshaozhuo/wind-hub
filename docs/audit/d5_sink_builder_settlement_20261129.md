# wind-hub D5 Sink Kafka Builder 提前结算独立复测（2026-11-29）

## 1. 最终裁决

**建议撤销本轮按请求提前结算实现。** 第一轮仅 +4.04%，第二轮 −1.02%，无可重复的显著吞吐或资源收益。Builder 结算正确性专项通过，但真实 JetStream 验证另发现一个既有 Kafka 永久非法子集未进入 DLQ 的生产缺陷。600 秒和双通道正式容量标定按前置条件 **NOT_RUN**；D5 与 PRODUCTION_READINESS 保持 **BLOCKED**。

| 裁决项 | 结果 | 依据 |
|---|---|---|
| STATIC_GATES | **PASS** | 最终 Ruff、format 113 文件、mypy 51 文件通过。 |
| STORAGE_COALESCING_REVERT | **PASS** | 当前 Kafka consumer 与 461fb5663 的优化前实现字节一致，200ms 分支完全移除。 |
| SINK_BUILDER_SETTLEMENT | **PASS** | 新增提前/跨 Builder 测试及既有计数、索引、Stripe、失败测试通过。 |
| SINK_OFFSET_AND_ACK_SAFETY | **FAIL** | 真实 JetStream 9/10；Kafka 点级子集 ValueError 持续 NAK，不进入 DLQ。 |
| SINK_UNKNOWN_AND_CANCEL | **PASS** | UNKNOWN 不冒充成功；取消、超时、close/restart、Future 所有权测试通过。 |
| SINK_CAPACITY_GAIN | **FAIL** | 两轮 +4.04% / −1.02%，收益不可重复，建议撤销。 |
| SINK_SUSTAINED_CAPACITY | **NOT_RUN** | 前置收益条件未满足，未启动 600s；双通道标定也未执行。 |
| D5 | **BLOCKED** | 收益不足且真实 ACK/DLQ 缺陷未关闭。 |
| PRODUCTION_READINESS | **BLOCKED** | 不得报告 READY_FOR_PRODUCTION。 |

未创建分支或 PR、未合并 main、未 force push；未放宽断言、未新增 skip/xfail、未改变 Durable 契约。生产结构缺陷交 ChatGPT。

## 2. Git、规则与环境

- 分支：`feat/storage-wide-table-completion-20261125`。
- 实测 HEAD：**`e9b7b19a000b474fc7d0e280af712ff1c83d915c`**，fetch 后本地/upstream 一致且初始工作树干净。
- 对照：**`d22fc7e89c4ce289190d62fb144a3749e6e833c0`**。
- 本轮 Sink diff 仅 `realtime_adapters.py::_settle_group`：按源请求统计 owned Builder，单个请求的全部 Builder 终局后立即 `set_result`；取消仍把未完成结果取消，UNKNOWN 不变。
- Storage 撤销证明：`storage_revert.diff` 为空且 exit=0，当前文件与 461fb5663 完全一致；不是只删除常量或注释。
- 已读取仓库规则、D5 两份最新报告、Sink v1_80 §10.7–10.9 与 §14.5.3。
- 环境：Python 3.11.16 / WSL2、Kafka 3.9.1、NATS 2.10、aiokafka 0.14.0；真实集成使用 nats-server 2.10.29（从既有 pin 的 `nats:2.10-alpine` 镜像提取）。
- 证据目录：[d5_sink_builder_settlement_20261129_evidence](d5_sink_builder_settlement_20261129_evidence/)，命令见 `commands.txt`，四轮完整结果见 `ab_summary.json`。

## 3. 正确性与真实 Integration

| 范围 | 结果 | 证据 |
|---|---|---|
| Sink 单元+组件 | **432/432** | `sink_unit_component_final.log/.xml` |
| Kafka Builder/Stripe/计数专项 | **28/28** | `builder_unit.log/.xml` |
| 真实 Kafka 并发与 partition/restart System | **9/9** | `kafka_real_system.log/.xml` |
| 真实 JetStream ACK/DLQ/恢复 | **9 passed / 1 failed** | `reliable_real_nats.log/.xml` |

新增两项关键测试：

1. 早期完整请求在无关 Builder 仍阻塞时完成，其他请求保持 pending；
2. 一个请求跨两个 Builder，首个确认时不得完成；第二个 Broker 拒绝后只保留已确认索引，成功/失败 attempts=1/1，延迟权重为实际 Record 数。

既有覆盖同时闭合：单 Builder 多源请求、跨 Builder 索引、部分提交失败、共享确认失败、同 Stripe 串行、不同设备/分区并发、调用方取消、close 等待、重启、UNKNOWN、JetStream 只有目标终局后 ACK。

### 3.1 真实发现的 Fixture 问题与生产缺陷

真实 NATS 文件最初因 `WINDHUB_NATS_SERVER_BIN` 未设置而 10 skip，未计为 PASS。补齐二进制后，7 个用例因 SampleBatch 缺少现行必填 `device_config_id`、`sample_time` 失败；Fixture 已补齐。

旧“合法点级零匹配”用例与现行 Kafka 完整设备行契约冲突。点级子集在 `select_reliable()` 明确抛 ValueError；现行配置也禁止 Reliable 非 Kafka 目标。用例已迁移为“Kafka 点级子集必须 DLQ 后才 ACK”，并将 `_settled()` 加强为已有真实投递且 pending/ACK pending 均归零，排除未投递假 settled。

迁移后暴露生产缺陷：

```text
FAILED test_kafka_point_subset_requires_dlq_before_ack
E AssertionError: timed out waiting for Kafka point subset DLQ-acked ...
WARNING Reliable Delivery dz failed; source batch remains unacknowledged: ValueError
（持续重复 NAK/重投）
```

`reliable_policy.py:45-50` 抛出完整行选择 ValueError，但 `reliable_engine.py:391-439` 仅按一般异常重试，没有走永久 DLQ。该缺陷不是本轮 Builder diff 引入，但违反“永久非法消息 DLQ 持久 PubAck 后才 ACK”的设计，故 ACK 安全项 FAIL。未擅自修改生产状态机。

## 4. 同环境 A/B 短测

四轮均使用真实三进程 Sink、JetStream/Kafka，30 台 × 10Hz × 500 点、目标 300 批/s，p4/c16、Builder=131072B、linger=10ms、4 个独立发布编码进程。顺序为 after→before→before→after。原实现 worktree 固定 d22fc7e89，仅覆盖相同 R14 Fixture 和锁探针。

| 轮次 | 版本 | 稳态确认批/s | 完整设备行/s | 确认值/s | 积压斜率批/s | 同步 records/Builder | CPU% | RSS MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | before | 208.27 | 208.27 | 104135 | +91.391 | 3.721 | 63.8 | 247.9 |
| 1 | after | **216.68** | 216.68 | 108340 | +82.815 | 3.828 | 65.8 | 248.1 |
| 2 | before | **216.66** | 216.66 | 108330 | +83.637 | 3.814 | 65.0 | 247.7 |
| 2 | after | 214.44 | 214.44 | 107220 | +85.682 | 3.668 | 64.6 | 247.8 |

第一轮吞吐 +4.04%，第二轮 −1.02%；Builder 密度没有一致提升。四轮均发布/审计 18000 个独立身份，重复=0、DLQ=0、最终 drained/zero_loss/identity_closed=true。停止后的排空不计入稳态吞吐。

### 4.1 阶段耗时、设备锁与延迟

| 轮次 | 版本 | submit ms | confirm ms | native ms | global/physical ms | 锁持有均值 ms | 锁 P95/P99 ms |
|---|---|---:|---:|---:|---|---:|---|
| 1 | before | 30.647 | 36.693 | 70.701 | 9.191/10.960 | 68.656 | 107.24/119.57 |
| 1 | after | 30.921 | 33.980 | 68.190 | 9.491/10.406 | 66.297 | 105.06/117.44 |
| 2 | before | 29.820 | 35.146 | 68.336 | 8.270/10.897 | 67.176 | 104.16/117.63 |
| 2 | after | 30.773 | 34.900 | 69.119 | 8.989/10.304 | 67.485 | 105.97/117.71 |

锁持有为测试探针对正常完成调用的“整个 `write_encoded_batch` 时间 − 已生产上报的锁等待”，每秒批量写盘；取消路径不以该方法近似，由既有专项测试覆盖。样本量每轮约 1.8 万，原始值在各 `probe.jsonl`。

事件循环 lag P99 最大：第一轮 before/after=79.44/78.79ms，第二轮=75.03/85.98ms；没有一致改善。写窗口 P99 最大第一轮 104.29/102.22ms，gRPC 探针均正常。容量窗口没有独立 UNKNOWN counter，故 UNKNOWN=0 不是直接实测声明；UNKNOWN/取消安全性以单元、组件和真实故障集成结果为准。

### 4.2 既有测试阈值与设计差异

R14 保持 `R14_MIN_SUSTAINED_FRACTION=1`，四轮均因原有精确门槛 exit 1，未修改。设计 §14.5.3 明确 300 批/s 是参考负载，不能仅因未达到该数字判整个软件不合格；本报告的 `SINK_CAPACITY_GAIN=FAIL` 指**优化收益假说不成立**，不是把参考吞吐未达成直接等同软件 FAIL。

真正的持续容量必须在超载轮之外另测低于边界的稳定轮次，并同时运行 Realtime+Reliable ≥600s。本轮因收益不可重复而未启动，故没有声称稳定容量边界或双通道 PASS。

## 5. 收益与生产建议

1. **撤销本轮提前结算实现。** 68 行生产 diff 没有可重复的显著吞吐、CPU、RSS 或事件环收益，不值得扩大状态复杂度。
2. **ChatGPT 优先修复永久选择错误的 DLQ 分类。** 需要区分“完整设备行不允许点级子集”的永久非法输入与暂时 I/O，确保 DLQ PubAck 是唯一允许源 ACK 的终局，补真实 NAK→DLQ→ACK 和重启证据。
3. 后续 Kafka 性能工作应先直接测量 Broker Future、同分区 drain 与 Publisher 内部等待，不再围绕几个百分点的确认归并波动扩展实现。

## 6. 最终结论

Builder 按请求提前结算的功能语义大体正确，但性能收益不可重复，建议撤销；真实 JetStream 永久非法输入处理存在独立生产阻断。SINK_SUSTAINED_CAPACITY 与双通道 600s 为 NOT_RUN，D5 和 PRODUCTION_READINESS 均为 **BLOCKED**。
