# wind-hub D5 Storage 有界合批独立复测（2026-11-28）

## 1. 裁决总览

**D5：BLOCKED。PRODUCTION_READINESS：BLOCKED。** 跨 Poll 有界等待显著增加每 Partition 合批量，并降低 30/100 台 CPU，但 30/100 台端到端吞吐没有改善，300 台仅取得 11.07% 端到端和 6.87% 稳态增益，仍远低于 2850 行/s。未满足设计书建议的“至少 20% 吞吐或同吞吐显著资源下降”正式纳入条件，不建议保留固定 200ms 等待作为容量整改结论。

| 裁决项 | 结果 | 依据 |
|---|---|---|
| STATIC_GATES | **PASS** | 最终 Ruff、format、mypy 全通过；初始 1 处生产格式漂移已修复。 |
| STORAGE_BATCH_CORRECTNESS | **PASS** | 连续跨 Poll、三 Partition FIFO、非连续 Offset、行/字节预算、低流量与异常释放测试通过。 |
| STORAGE_GENERATION_FENCING | **PASS** | Generation、rebalance、seek、回退及旧 owner 防护通过。 |
| STORAGE_OFFSET_SAFETY | **PASS** | 真实 commit 失败重放通过；未确认数据不提前提交，六组完整回读。 |
| STORAGE_SHUTDOWN | **PASS** | 合批等待期间 STOP 唤醒并 Flush；队列和真实资源释放通过。 |
| STORAGE_CAPACITY_30 | **FAIL** | 279.56 行/s < 285；低负载端到端未改善。 |
| STORAGE_CAPACITY_100 | **FAIL** | 916.92 行/s < 950；对照 928.65，未改善。 |
| STORAGE_CAPACITY_300 | **FAIL** | 1264.69 行/s < 2850；lag 斜率 +1758.20 行/s。 |
| STORAGE_PERFORMANCE_GAIN | **FAIL** | 300 台端到端 +11.07%、稳态 +6.87%；不达至少 20% 的继续条件。 |
| SINK_BOTTLENECK_DIAGNOSIS | **PASS（诊断）** | native 96.63% 对应 submit+confirm 等待；Builder 时点口径和结构优化边界已查明。 |
| D5 | **BLOCKED** | 可靠性通过，但合批收益和三档容量未达要求。 |
| PRODUCTION_READINESS | **BLOCKED** | 不得报告 READY_FOR_PRODUCTION。 |

未降低门槛、未新增 skip/xfail、未改变正式契约、未增加生产实例、未开展参数网格搜索、未修改 Durable ACK 契约。300 台未触发 600 秒长测，因为前置结构收益条件未满足。

## 2. Git、规范、环境和证据

- Repository：`luoshaozhuo/wind-hub`；Branch：`feat/storage-wide-table-completion-20261125`。
- 本轮测试 HEAD：**`a0e30d553b1946293ff1e2965e0e71d6a057eb14`**。
- 对照 SHA：**`461fb566357ef92f150f4d85a993d8d3d1a20b48`**。
- 生产 diff 仅 `kafka_consumer.py`：QueueEmpty 后等待后续 Poll，单组合批截止 `min(batch_wait_ms, 200ms)`，原有 partition owner、offset 连续性和行/字节预算不变。
- 初次 fetch 两次 GnuTLS -110、HTTP/1.1 一次超时；本地 HEAD 与缓存 upstream 均为预期 SHA。交付前 fetch 已成功，原文见 `fetch_initial.log`、`fetch_final.log`。
- 已读取 `routing.md`、`coding.md`、`testing.md`、两份指定审计报告、`Storage_Service_软件设计_v1_14.md`、`Sink_Service_软件设计_v1_80.md` 和本轮完整生产 diff。仓库未找到《报告模板.md》，本报告按任务指定裁决项组织，未虚构模板路径。
- Python 3.11.16 / WSL2；TDengine 3.3.6.13、taos-ws-py 0.7.1、Kafka 3.9.1、aiokafka 0.14.0。正式用例均为单 Storage、三 Kafka partitions、500 点、10Hz、600 周期、writer_count=2、producer in-flight=128。
- 原始证据：[d5_batch_coalescing_retest_20261128_evidence](d5_batch_coalescing_retest_20261128_evidence/)；`commands.txt` 为复现命令，`comparison_summary.json` 为六组完整统计，`environment.log` 为环境。

## 3. 静态、单元组件与真实 Integration

| 检查 | 结果 | 证据 |
|---|---|---|
| Ruff check | PASS | `static_final.log` |
| Ruff format --check | PASS，87 文件 | 同上 |
| mypy src/storage_service | PASS，38 文件 | 同上 |
| Storage 单元+组件 | **300/300** | `storage_unit_component_final.log/.xml` |
| Kafka 合批专项 | **28/28** | `kafka_coalescing_unit.log/.xml` |
| 真实 Kafka commit/replay 定向 | **1/1** | `kafka_real_replay.log/.xml` |
| Storage 真实 Integration | **28/28** | `storage_integration_final.log/.xml` |
| Integration 既有 skip | 80 | 全部为 `enable isolated D2 probe explicitly`，不是本轮新增，不计为通过 |

初始 `ruff format --check` 检出本轮 `kafka_consumer.py` 一处换行漂移，已仅格式化。初始 Integration 为 27 passed / 1 failed / 80 skipped，失败原文为：

```text
E           assert [0] == [0, 0]
E             Right contains one more item: 0
FAILED test_kafka_real.py::test_commit_timeout_replay_restart_and_rebalance_recovery
```

该测试在 broker offset 已可见后立即断言重放调用数，未等待重放可观测点。已增加 5 秒有界等待，仍严格断言 `[0,0]`；定向及最终全套均通过。未放宽生产或测试契约。

### 3.1 十项重点正确性映射

1. **单 Partition 连续 Offset 跨 Poll**：既有 queued suffix 测试及新增低流量 200ms 有界 Flush 通过。
2. **三 Partition 独立有序**：将并行测试加强为三个 Partition，实测 maximum_active=3，各自 offset 顺序及 commit 正确。
3. **Generation/rebalance/seek/回退**：旧 owner、replacement generation、retry rewind、permit 后 cursor 复核通过。
4. **非连续 Offset**：新增 0→2 间隔测试，不错误合并，只提交连续前缀 next=1，buffer 最终归零。
5. **行数/字节上限**：既有 batch budget、100-row backpressure、物理行/字节预算测试通过。
6. **等待期间 STOP**：新增 QueueEmpty 等待中的 STOP，<1s 完成、 admitted row 持久化并 commit。
7. **空队列/低流量**：单行在 0.15–1.0s 实测窗口内完成，验证 200ms 有界而非无限等待。
8. **取消、异常和队列释放**：dispatcher failure、取消传播、buffer/byte 归零、consumer close 通过。
9. **TDengine 部分成功/UNKNOWN/断连**：真实多表 Integration 的 UNKNOWN fencing、连接隔离和重放通过。
10. **Kafka commit 失败及重放**：真实 pause、commit timeout、broker restart、第二成员 rebalance 通过。

六组容量前后对照均 `fully_persisted=true`、blocked=[]、UNKNOWN=0、schema conflict=0；逐设备 count 完整，首末行各 500 个值和 GOOD 质量独立回读通过。

## 4. 同环境前后容量对照

### 4.1 测量方法和干扰控制

对照 worktree 固定 461fb5663，仅覆盖与本轮完全相同的容量 Fixture 和测试专用 `sitecustomize` 探针；服务生产源码分别来自各自 worktree。探针记录真实 `getmany`、`_resolve`、Schema Resolve、Writer Permit 和 `_flush`，不修改生产模块文件。

初版探针每行同步 JSONL 写入，原始 300 台被人为压至约 210 行/s，已停止并判为无效。第二版去掉逐行 I/O，但强制停止不执行 atexit，Decode 未落盘，也全部重跑。一次串行循环还将不同轮次 append 到同一 Probe，已隔离为 `*_mixed` 并逐项独立重跑，未从混合文件选择性截取。最终版 Decode/Schema 每秒批量冲刷原始耗时数组，Poll/Flush 逐条记录。`*_intrusive`、`*_no_durations`、`*_mixed` 仅作方法学反证，**不参与任何前后收益计算**；前两类的原始探针 gzip 保留。最终六组均满足 Decode 数=Flush 行数=预期发布行数（18000/60000/180000）。

所有有效前后对均为串行 60 秒发布、相同 topic 分区数、正式配置和完整回读，不选择性使用最好一轮。

### 4.2 吞吐、积压与资源

| 工况 | 版本 | 发布行/s | 稳态持久化行/s | 端到端行/s | 排空 s | lag 斜率行/s | 峰值 lag | CPU 单核% | RSS MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 | before | 299.984 | 300.018 | 279.768 | 4.336 | −0.016 | 639 | 56.7 | 137.63 |
| 30 | after | 299.984 | 298.837 | **279.563** | 4.383 | +0.457 | 710 | **31.0** | 138.98 |
| 100 | before | 999.879 | 1040.737 | 928.649 | 4.605 | −6.483 | 3841 | 75.4 | 222.68 |
| 100 | after | 999.874 | 1013.171 | **916.921** | 5.431 | +1.877 | 3370 | **59.5** | 213.62 |
| 300 | before | 2999.850 | 1192.710 | 1138.810 | 98.061 | +1841.849 | 116609 | 88.9 | 318.36 |
| 300 | after | 2999.818 | 1274.555 | **1264.692** | 82.320 | **+1758.197** | 112710 | 91.8 | 333.86 |

- 30：端到端 −0.07%，CPU −45.3%；低负载资源改善明显，但容量门禁和排空尾差未改善。
- 100：端到端 −1.26%、稳态 −2.65%，CPU −21.1%；不能把合批量增加当作吞吐提升。
- 300：端到端 **+11.07%**、稳态 **+6.87%**、排空 −16.05%，但 CPU +3.3%、RSS +4.9%，lag 仍持续快速增长。最终追平不等于持续容量通过。

### 4.3 Flush 批量分布与 Poll

| 工况 | 版本 | Flush 次数 | 平均行 | P50/P95/P99 | 最大行 | Poll 次数 | Poll 平均记录 |
|---|---|---:|---:|---|---:|---:|---:|
| 30 | before | 13488 | 1.33 | 1/2/2 | 206 | 13709 | 1.31 |
| 30 | after | 690 | **26.09** | 25/31/85 | 208 | 11867 | 1.52 |
| 100 | before | 2005 | 29.93 | 26/46/145 | 292 | 2547 | 23.56 |
| 100 | after | 453 | **132.45** | 124/166/193 | 255 | 10919 | 5.50 |
| 300 | before | 2770 | 64.98 | 57/115/119 | 283 | 1447 | 124.41 |
| 300 | after | 1486 | **121.13** | 113/152/447 | 459 | 1506 | 119.53 |

300 台逐 Partition Flush：

| 版本 | Partition | 次数 | 平均 | P50/P95/P99 |
|---|---|---:|---:|---|
| before | 0 | 899 | 64.74 | 57/116/120 |
| before | 1 | 826 | 65.38 | 57/115/118 |
| before | 2 | 1045 | 64.88 | 57/114/118 |
| after | 0 | 495 | 117.58 | 113/157/227 |
| after | 1 | 475 | 113.68 | 113/118/144 |
| after | 2 | 516 | 131.40 | 113/228/453 |

固定等待确实减少了 Flush 次数并增大批量，但 Poll 次数并未在 300 台下降，30/100 台还因空/小 Poll 增加；它没有消除逐 Record 处理成本。

### 4.4 Decode、Resolve、Permit、Flush 与 STMT2

以下为均值；P95/P99 和全部原始数组见 `comparison_summary.json`。Decode 是 `_resolve` 总耗时，包含 JSON 解码、完整行转换/校验，并嵌套 Schema Resolve，不能再把二者相加当成独立总时长。

| 300 台版本 | Decode ms/行 | P50/P95/P99 | Resolve ms | Permit ms | Flush ms |
|---|---:|---|---:|---:|---:|
| before | 0.2862 | 0.2573/0.3561/0.5079 | 0.0227 | 19.47 | 107.77 |
| after | **0.3130** | 0.2578/0.3473/0.4984 | 0.0493 | **34.76** | **178.68** |

- 200ms 等待直接反映为 Flush 和 Writer Permit 等待上升；Decode P50 基本不变，均值受启动/调度离群值影响。
- 3000 行/s 时，after Decode 均值本身约需 **0.939 个核/秒**，还没有计入 STMT2、Kafka 和提交；即使合批免费，也不足以支撑 2850 行/s 的余量。
- STMT2 完整 256-write 窗口：before 平均 65.26 行/62.82 设备，Columns/Bind/Execute=24.62/9.10/10.48ms；after 平均 113.49 行/99.58 设备，44.91/12.11/15.09ms。
- 每次调用耗时随批量增大，但每行 STMT2 三阶段合计仅从约 0.677ms 降至 0.635ms，约 6%；这与稳态增益同量级，不是数量级解禁。

30 台 Decode 均值从 0.622 升至 0.687ms，主要受首次 Schema 初始化和调度离群值影响，P50 为 0.372→0.263ms；因此不宣称低流量 Decode 本身退化，但固定 200ms 的 Flush 延迟是真实新增等待。

## 5. 收益裁决和下一结构瓶颈

**建议撤销固定 200ms 等待作为正式容量优化，不进入 600 秒验收。**理由不是可靠性失败，而是：

1. 30/100 台吞吐没有收益，正式门禁仍失败；
2. 300 台收益只有 6.87% 稳态 / 11.07% 端到端，低于设计书至少 20% 的建议；
3. 新增 Flush/Permit 等待，300 台 CPU/RSS 未改善；
4. 下一个已实测瓶颈是逐 Record Decode/校验与调度，单纯等待积累更多行不能消除该成本。

后续交 ChatGPT：优先降低每行 JSON/完整行转换与重复校验成本，保留 partition FIFO、Generation fencing 和连续 offset；如继续研究合批，应采用有数据驱动的有界唤醒而非机械等待，并先证明至少 20% 同口径收益和低负载延迟可接受。本轮未尝试 50/100ms 等候选，因为 200ms 已证明主要约束不在“等得不够久”，继续网格搜索缺少依据。

## 6. Sink 专项诊断

本轮无 Sink 生产 diff，复用 D5 同实现 600 秒真实运行证据，未修改 Durable。

### 6.1 native 65ms 中有多少是 Kafka 时间

```text
submit + confirm = 35.664 + 27.401 = 63.065ms
占 native 65.265ms 的 96.63%；残差 2.200ms
```

但这 63.065ms **不是纯 Kafka API/Broker 时间**。submit 从请求入队计到相关 Builder 的 `send_batch()` 返回，包含排队、linger、Builder 构造及前序 Builder 等待；confirm 包含 Broker Future 和同组其他 Builder/请求结算。现有指标不能继续伪拆成纯锁、纯 API、纯 Broker RTT。global/physical/native=11.456/8.359/65.265ms；reliable write=95.848ms。

### 6.2 串行等待和实际 Builder 批量

`max_ack_pending=1`、ACK 后下一 fetch 是明确设计契约，但 30 个设备 Delivery 并行，不能把全局容量瓶颈简单归因于 `fetch(batch=1)`。

- 终局名义比：166987 records / 36280 builders = **4.603 records/builder**（2301.36 points）。
- 最后同步样本比：135846 / 36280 = **3.744 records/builder**（1872.19 points）。
- 主 JSON 的 builder 是持续期最后样本，confirmed rows 是停止后的 offset，时点不同，故精确全程密度未闭合。平均 Record 约 9.855KB，131072B Builder 理论约 13.3 条，当前不是被字节上限填满。

明确的不必要等待：完整 wave submit 完才 settle，settle 又顺序等待并等全组结束后统一设置请求结果，早确认设备会多余持有 stripe/quota/源 ACK。可在不改变 Durable 的前提下按 Builder 跟踪 Future，原请求跨 Builder 时等待其全部 Future，完整确认后尽早结算；仍须保持分区顺序、UNKNOWN 所有权和恢复安全。不能靠并行同分区 `send_batch()`，aiokafka 已串行等待前批 drain。

### 6.3 提高 Durable 未确认上限的契约面

仅改配置无效：Durable 创建/绑定、fetch、`max_inflight_per_delivery`、`replay_max_inflight` 和单 Writer 重入防护都固定为 1。若未来改为 N，需同时实现：

- 按 stream sequence 的有界有序窗口和 FETCHED/SUBMITTED/CONFIRMED/DLQ/ACKED 状态，仅 ACK 连续终局前缀；
- fetch credit、逐消息 AckWait 续约、前序 UNKNOWN/失败阻断冲突重试；
- STOP/Reload 收敛全窗口，DLQ PubAck 后才源 ACK，重启承担 N 条责任并保持 at-least-once；
- 乱序 Future、头失败、ACK 丢失、全窗口 heartbeat、背压和恢复测试，不能简单放宽现有 `num_ack_pending=1` 断言；
- 离线 STOP、排空/登记在途与 backlog、保留 Durable 身份和 ACK 位置、受控 update 回读；过滤 Subject 变化走独立新 Durable，禁止删除旧积压。

详细文件行号见 `sink_diagnosis.md`。该诊断 PASS 不代表 Sink 容量或生产资格通过。

## 7. 最终结论

跨 Poll 有界等待的**合批行为有效、可靠性未回归**，但**容量收益不足**。30/100 台仅资源下降，300 台吞吐仍不足目标一半且 lag 持续增加。`STORAGE_PERFORMANCE_GAIN=FAIL`，建议撤销固定 200ms 参数，下一步转向逐 Record Decode/校验和 Sink 确认组过早归并等待。D5 与 PRODUCTION_READINESS 均保持 **BLOCKED**。
