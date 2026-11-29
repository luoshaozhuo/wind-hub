# wind-hub D5 最终容量与代码收口复测（2026-11-29）

## 1. 独立裁决

**D5：PASS（本报告容量与代码收口范围）。PRODUCTION_READINESS：NOT_RUN。** Storage 30 台正式 60/600 秒通过；100/300 台扩展边界单独成立。Sink 在真实三进程、双通道同时运行、200 批/s/通道下通过 600 秒标定；300 批/s参考负载未运行。硬件、全协议、三等级及其他生产资格未因此获得 PASS。

| 裁决项 | 结果 | 依据 |
|---|---|---|
| STATIC_GATES | **PASS** | Ruff、format 1127 文件、mypy 492 文件；4359 测试收集零错误。 |
| STORAGE_CAPACITY_30_60S | **PASS** | 稳态 299.997 行/s，18000 行完整，lag/buffer 无持续增长。 |
| STORAGE_CAPACITY_30_600S | **PASS** | 稳态 299.998 行/s，180000 行、9000 万点完整，UNKNOWN=0。 |
| STORAGE_EXPANSION_100_300 | **PASS（边界测量）** | 100 台稳定；300 台为超载边界。扩展不阻断 30 台设计目标。 |
| SINK_DUAL_CHANNEL_600S | **PASS（200 批/s/通道）** | 真实 Realtime+Reliable 600s，可靠身份 120000/120000，最终积压 0。 |
| SINK_ACK_DLQ_SAFETY | **PASS** | 本轮 DLQ=0；生产代码自 11/11 JetStream + 4/4 DLQ System 验收后未变。 |
| CODE_CLEANUP | **PASS** | 200ms/Builder 撤销实现无现行残留；DLQ 高低边界与相等通过。 |
| D5 | **PASS（限定范围）** | 所有本轮强制容量与可靠性门禁有真实证据；参考负载差距保留。 |
| PRODUCTION_READINESS | **NOT_RUN** | 未执行完整生产资格，不报告 READY_FOR_PRODUCTION。 |

未创建分支/PR、未合并 main、未 force push；未开展性能参数网格或新增生产优化。所有容量负载串行执行。

## 2. Git、规则与环境

- 分支：`feat/storage-wide-table-completion-20261125`。
- 实际测试 HEAD：**`9fab585cfffe56fc484bb3a1498b32374b583894`**，fetch 后本地/upstream 一致，初始工作树干净。
- 已读取仓库规则、Storage v1_14、Sink v1_80 §14.5.3 及最近 D5 容量、合批、Builder、DLQ 报告。
- 环境：Python 3.11.16 / WSL2；TDengine 3.3.6.13、taos-ws-py 0.7.1、Kafka 3.9.1、NATS 2.10、aiokafka 0.14.0。
- 原始证据：[d5_final_capacity_20261129_evidence](d5_final_capacity_20261129_evidence/)，命令见 `commands.txt`；Storage 汇总为 `storage_summary.json`，双通道逐秒样本和最终 JSON 均保留。

## 3. Storage 新容量口径核验

新断言使用发布期 10%–90% 的 `GetStorageStats` 持久化增量，分别检查稳态速率、Kafka lag 与 buffer OLS 斜率；最终行数/回读、UNKNOWN、Schema conflict 和 blocked partition 独立检查。停止发布后的排空时间不再进入稳态吞吐分母。100/300 台是扩展边界，不与 30 台 P3 目标混用。

| 工况 | 发布行/s | 稳态持久化行/s | lag 斜率行/s | buffer 斜率行/s | 独立排空 s | CPU% / RSS MiB | 裁决 |
|---|---:|---:|---:|---:|---:|---|---|
| 30 / 60s | 299.979 | 299.997 | −0.007 | −0.033 | 2.506 | 54.75 / 135.44 | PASS |
| **30 / 600s** | 299.999 | **299.998** | **+0.009** | **−0.001** | **2.018** | 46.18 / 148.86 | **PASS** |
| 100 / 60s | 999.951 | 1037.298 | −4.563 | −5.301 | 4.814 | 76.02 / 217.77 | 稳定扩展 |
| 300 / 60s | 2999.758 | 1196.686 | **+1792.794** | −123.316 | 101.142 | 92.25 / 320.46 | **超载边界** |

- 30/600：180000 行、90000000 点全部按逐设备半开窗口计数闭合；首末行各 500 个 FLOAT 值和 GOOD 质量逐点回读，blocked=[]、UNKNOWN=0、Schema conflict=0。
- Kafka acks=all、幂等发布；30/600 ACK P95/P99=6.672/7.009ms。CPU 为单 Storage OS 进程，不是整机。
- 300 台 buffer 负斜率是有界背压，不能掩盖 Kafka lag 持续增长；最终完整追平也不把该负载判为稳定。
- 未执行 100/300 台 600 秒，因为它们是扩展边界，不是本轮正式 30 台资格的替代物。

### FLOAT Fixture 修正

首个 600 秒在 cycle 5999 发现输入 `5999000.25` 超出 FLOAT 精确范围，实际返回 `5999000.0`。测试现以 `struct.pack/unpack` 计算声明 float32 的精确期望，再执行相同的逐点相等断言。原始失败保存在 `storage_30_600_float_fixture_failure/`；修正后完整 600 秒重跑通过，不是放宽值校验。

## 4. Sink 真实双通道 600 秒

### 4.1 测试真实性与负载

现有 R14 是 Reliable-only，未冒充双通道。新增 `test_dual_channel_capacity.py`：

- 同一 Sink Main + Realtime + Reliable 三进程，30 个 Reliable Delivery 与一个 Realtime Delivery；
- 30 台同时输入，Realtime 100 点/批、Reliable 500 点/批；4 个独立编码进程；
- Reliable 使用真实 JetStream PubAck，Realtime 使用 NATS flush；Publisher 实测两通道均约 200 批/s，供数不是计划值；
- 独立观察 Kafka offset/全量身份、Redis 最新值、JetStream ConsumerInfo、/proc 和授权 gRPC；
- JetStream history 接受 32GiB/900s 的测试滚动容量配置，Kafka 4 partitions；未增加 Sink 生产实例。

| 指标 | 60s 短筛 | **600s 正式** |
|---|---:|---:|
| 目标批/s/通道 | 200 | 200 |
| Publisher 实测 RT/Reliable 批/s | 200.007/200.007 | 199.999/199.999 |
| Reliable 稳态确认批/s | 199.944 | **200.284** |
| Reliable 稳态确认值/s | 99971.93 | **100141.83** |
| Reliable 最终身份 | 12000/12000 | **120000/120000** |
| Reliable 重复 / DLQ | 0/0 | 0/0 |
| Reliable backlog 斜率批/s | +0.069 | +0.604（低于 2% 容差） |
| Reliable final pending | 0 | **0** |
| 独立排空 s | 未单列（final pending=0） | **0.0024** |
| Realtime 确认写入值/s（含周期重写） | 29855.01 | **30032.52** |
| Realtime 覆盖/过期合计 | 123700（10.31%） | 1122000（9.35%） |
| Realtime 写失败 / 30 设备最新键 | 0/完整 | **0/完整** |
| CPU（Main+Workers）/RSS 峰值 | 197.28%/256.38MiB | **197.05%/259.96MiB** |
| RT/Reliable event-loop P99 最大 ms | 12.96/74.31 | 15.34/100.83 |
| gRPC 失败 / Worker 重生 | 0/否 | **0/否** |

300 批/s/通道为参考负载，本轮实际稳定验收为 **200 批/s/通道，参考达成率 66.67%**。没有执行 300 双通道 600 秒，因此不能声称 300 稳定，也不能把 200 称为理论最大值；只能称为本轮已验证稳定容量。

Realtime `delivered_total` 是目标周期写入次数，可能大于唯一输入值；`dropped_total` 包含未确认旧值被覆盖及过期等，不等于可靠数据丢失。报告单独列出，不以 Reliable 的零缺失口径误判 Realtime 最新值语义。

### 4.2 Fixture 迭代保留

- `sink_dual_60_overwrite_assertion/`：初版错误要求 Realtime dropped=0；代码证实 dropped 含合法覆盖，现保留原始计数/比例并继续要求写失败=0、最新键完整。
- `sink_dual_600_missing_drain/`：初版发布后立即 STOP，1841 批未结清；现加入最长 120 秒有界排空并单独记录，稳态吞吐分母不变。
- `sink_dual_600_redis_after_audit/`：全量 Kafka 审计后才读 Redis，60s TTL 到期；现先读 Realtime 最新键，再做慢速全量 Kafka 审计，TTL 语义未修改。

上述均为测试观测/契约修正，失败原文和样本保留，没有删除可靠性检查。最终 600 秒 pytest **1/1 PASS**。

## 5. Sink ACK/DLQ 与代码收口

`git diff d3a0da10b..9fab585cf -- src/sink_service` 为空；因此沿用同一生产代码的真实 JetStream 11/11 与 DLQ System 4/4 证据，本轮双通道另实测 DLQ=0、零重复、完整身份和审计 consumer socket 关闭。

- Builder 提前结算文件与 d22fc7e8 原实现一致；200ms Storage consumer 与 461fb5663 原实现一致。
- 删除了一项只适用于已撤销实现的“低流量至少等待 150ms”测试；初始失败和原因保留。非连续 Offset、STOP、Generation、重试等测试全部保留。
- DLQ 注释由“容量/保留期≥配置”清理为“精确一致”。新增高于/低于容量及保留期四个拒绝用例；相等启动仍通过，专项 **8/8**。
- 最终回归：Sink **434/434**、Storage **299/299**；全仓静态与收集均通过。

## 6. 未执行与最终边界

- 300 批/s/通道 Sink 双通道 600 秒：NOT_RUN；参考差距明确保留。
- Storage 100/300 台 600 秒：NOT_RUN；扩展超载不阻断 30 台目标。
- 三等级同时、1000 台、真实 PLC、全协议、完整生产部署和其他生产资格：NOT_RUN。
- 因此 `D5=PASS` 只覆盖本报告列出的容量与代码收口，`PRODUCTION_READINESS=NOT_RUN`，不得扩大为 READY_FOR_PRODUCTION。
