# Sink 只读诊断证据（D5 合批复测）

范围：`461fb5663..a0e30d553` 无 Sink 生产 diff；复用 D5 同一实现的 600 秒真实运行证据，不修改 Durable 契约，不新增负载。

## native 65ms 与 Kafka 时间

D5 600 秒：global=11.456ms、physical=8.359ms、native=65.265ms、submit=35.664ms、confirm=27.401ms。

```text
submit + confirm = 63.065ms = native 的 96.63%
native 残差 = 2.200ms
```

代码对应：native 从适配器任务创建前计到结果返回（`src/sink_service/application/output_pool.py:171-193`）；请求入队记录 enqueued_at（`realtime_adapters.py:433-439`）；submit 是入队至相关 Builder 的 send_batch 返回（`:506-526`）；confirm 是最后 submit 后至整个确认组结算（`:577-611`）。因此 63.065ms **不是纯 Broker RTT**：submit 含排队、linger、Builder 构造和前序 Builder 等待，confirm 含 Broker Future 及同组其他 Builder/请求结算。现有指标不能把残差或各项继续伪拆成纯锁、纯 API、纯 Broker。

## 串行等待与 Builder

- `max_ack_pending=1`、ACK 后才下一次 fetch 是明确设计契约（`reliable_engine.py:318-399`、Sink 设计 §10.8）；30 个设备 Delivery 仍并行，不能把全局瓶颈归因于单设备 fetch(1)。
- 600 秒终局名义值：166987 records / 36280 builders = **4.603 records/builder**，即 2301.36 points/builder。
- 但 physical_builder_count 取持续期最后样本，confirmed rows 在停止后读取，时点不同。最后同步样本为 135846 / 36280 = **3.744 records/builder**（1872.19 points/builder）。精确全程 Builder 密度未闭合，不能把 4.603 当严格同步均值。
- 平均 Record 约 9.855KB，131072B Builder 理论约 13.3 条，当前并未被字节上限填满。

明确可优化但不改 Durable 的方向：当前 `_submit_group()` 提交完整 wave 后才 `_settle_group()`，后者顺序 await 并等全组结束才统一设置请求结果（`realtime_adapters.py:487-493,565-613`）。可按 Builder 提交后立即跟踪确认，原请求跨 Builder 时等待其全部 Future，让已完整确认的原请求尽早释放 Device stripe、quota 并源 ACK；仍须保持分区写入顺序、UNKNOWN 所有权和源消息终局规则。不能靠并行同分区 send_batch：aiokafka `add_batch()` 已等待前批 drain（`message_accumulator.py:567-599`）。linger 可评估目标记录数/字节数+最早截止唤醒，但需要 A/B，不承诺收益。

## 提高 max_ack_pending 的迁移面

只改 Durable 配置无效：创建/绑定硬要求 1（`reliable_runtime.py:326-357`），fetch 固定 1（`:412-419`），max_inflight_per_delivery/replay_max_inflight 也强制 1（`service_policy.py:54-79`），Writer 拒绝重入且 Device 锁持有至 Kafka 终局。

未来若版本化为 N，必须同时实现：按 stream sequence 的有界有序窗口和 FETCHED/SUBMITTED/CONFIRMED/DLQ/ACKED 状态；只 ACK 连续终局前缀；fetch credit；逐消息 AckWait 续约；前序 UNKNOWN/失败阻断冲突重试；STOP/Reload 收敛全窗口；DLQ PubAck 后才源 ACK；重启承担 N 条责任并保持 at-least-once。需新增乱序 Future、头失败、ACK 丢失、全窗口 heartbeat、背压与恢复测试，不能简单放宽现有 num_ack_pending=1 断言。

现有 Durable 配置不匹配会拒绝绑定。迁移须 STOP、排空/登记在途与 backlog、保留 Durable 身份和 ACK 位置、受控 update 并回读；过滤 Subject 变化走独立新 Durable，禁止删旧积压（Sink 设计 §10.9.3）。
