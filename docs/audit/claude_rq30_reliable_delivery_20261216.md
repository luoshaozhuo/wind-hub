# wind-hub RQ30 可靠投递专项独立复测（2026-12-16）

## 身份与范围

分支 fix/release-qualification-20261212。启动时远端与本地均为 ce407e3a480d855ef0daa9d3e179f05265edcd06。直接父链 5b07ad3ecda0444b915bed0622af8c846d478387 → 36745b0f657f01d21d0a071ffc69e65bf0ce5e4b → ce407e3a480d855ef0daa9d3e179f05265edcd06。核对两份修订设计、17 文件变更及二进制库结构。Python 3.12.16。只运行指定专项。未改生产代码、设计、历史证据和判据。

证据根目录 [rq30_reliable_delivery_20261216_evidence](rq30_reliable_delivery_20261216_evidence/)。src.txt 为差异清单，testsrc.txt 为 detached 测试树的额外窗口记录、在线观察及停源后采样。未改变原断言和原截止时间。methods 下为外部观测脚本快照，依赖未入库的隔离凭据和 manifest。时间为 UTC 或 Unix 秒，速率使用单调时钟。首发输出保留，清理终端控制符、主机个人路径和行尾空格，大文件 gzip。

## 静态与环境

- SOURCE_SHA_VERIFIED、STATIC_CHECK、TEST_COLLECTION、TC_LEDGER 均 PASS。static.txt 保留入口缺 --part，gate.txt 保留 import-linter 找不到 core，设置 PYTHONPATH=src:. 后 python scripts/ci_gate.py fast --part backend-static 通过，含 test-structure 和种子校验。收集 3348，双台账 47 通过，直接回归 385 通过，1 条 JUnit record_property 警告。见 gate2.txt、collect.txt.gz、ledger.xml、reg.xml。包含 Sink、可靠窗口、真实 DLQ、拉取配置、wire/wide、Kafka Storage commit、Configuration schema 和 runtime_config。
- SQLITE_RUNTIME_CONFIG PASS。rehearse_configuration_schema 校验 integrity/FK，49 表、22 视图、56 trigger。标准库重新生成 kvar 十机配置和各栈独立副本。核对通用 DTO 字段、读取、校验、调用方及夹具。未发现生效的旧单条上限，测试中的 1 用于旧游标。active.txt 中活动配置及签发 hash 一致，按 power_history_sim 实例化复核。pull_max_messages 1024、pull_max_bytes 16777216、pull_max_wait_ms 100、replay_max_rate_per_second 900、retry_base_ms 1000、retry_max_ms 10000、write_timeout_ms 2000，AckWait 30 s。WH_HISTORY File/Limits/Old 20 GiB，WH_DLQ File/Limits/New 1 GiB，两者均 2592000 s。
- build、build2 的联网取包停滞后中断。用锁定 requirements 预取 wheel，临时 Dockerfile 仅改为离线安装并保留哈希检查。build3、image.txt 记录 windhub-int:ce407e3a480d 和 sha256:1f15d367569482a6ebd9d329c9f6c973a515e268dd9d9447073d6244001d7266。各栈独立卷及项目、测试许可和真实签发，串行复用本轮专属的管理、设备和控制网络，见各 manifest-summary.json。故障前要求同一 Generation 四出口共同样本，7 秒注入，恢复后核对新样本。未清队列、跳消息或重置消费组。

## 吞吐和追赶

| 指标 | 结果 |
|---|---|
| STEADY_INPUT_RATE | MEASURED 17894 / 120.0003 s = 149.12 条/s，流净增约 2.684 MB/s |
| STEADY_ACK_RATE | MEASURED ACK floor 增加 17883，149.02 条/s，RQ29 约 48 条/s |
| STEADY_BACKLOG_TREND | PASS pending 首尾 0、峰值 19，在途 4 → 15。首次独立稳态约 149.74 条/s，未见持续积压 |
| REPLAY_RATE | MEASURED 恢复采样 33→35，(60052−52577)/9.939 = 752.1 条/s，含新流量，净消化约 602 条/s |
| BACKLOG_DRAIN_SECONDS | MEASURED 约 10 秒内回到在线基线。5 秒尚有 2093 pending，10 秒为 0，仍在途 11 |
| KAFKA_AUTOMATIC_RECOVERY | PASS 40 秒暂停期间源新增 6000，Sink StartedAt 不变，RestartCount 0，末尾 pending 0、在途 1 |

again-samples.jsonl 为 43 次约 5 秒采样，again-windows.jsonl 按 NEXT 汇总，tap2.log.gz 为数值协议观测。首次 probe 的旁路订阅晚开始约 16 秒，Storage RPC 阻塞采样，独立解暂停后脚本重复 unpause 报错，见 probe.err 和 watch.log。复测仅把旁路 RPC 超时改为 1 秒。暂停时 25..32 次 Storage DEADLINE_EXCEEDED，Kafka 不可读处留空。Kafka 四列为分区、组提交、日志尾、lag。稳态日志尾增量均值约 149.16/s，目标点 TDengine 约 9.95 行/s，Sink 平均 1.286 核，稳态进程 RSS 近似和 257624..260260 KiB，追赶采样达 281696，结束 259176。未做长稳。

Kafka 日志尾为写入代理量，非每个 Future 的确认时间。Sink 成功计数和源 ACK 佐证，未直接暴露的逐 5 秒 Producer submit/confirm、retry 和 UNKNOWN 计数 BLOCKED。保留故障日志 7 次确认超时、原始 ACK/NAK/WPI、分区与 DLQ 采样，不能把缺失值当 0。流量余量仅供参考。

ids.json 从 JetStream 4611..65283 直接读取 batch_id 和设备，与无消费组的 Kafka 三分区只读扫描匹配 60673/60673，无重复或 record_id 冲突。durable2.log 对第二次区间 WTG_CTRL001 目标点直接 SQL 和 Storage RPC 各 2098 条，时间、质量、float32 对称差 0。原始十进制显示差 1500。不能外推所有点均已落盘。

## 设计与源码审查

位置相对 src/sink_service。DESIGN_CONSISTENCY 为 MEASURED，窗口内契约与跨窗迟到分开裁决。

| 条目 | 核查及结果 |
|---|---|
| 1–2 | infrastructure/reliable_runtime.py:248–320、application/reliable_engine.py:363–409。每 Delivery 一个 Durable，取窗后等本窗结算才再次 NEXT，进程未设历史积压队列。超时丢失响应仍可能留下 Broker 责任。 |
| 3–5 | BOUNDED_PULL PASS（窗口上限）。infrastructure/adapters/inbound/reliable_message.py:44–90，独立 inbox，NEXT batch/max_bytes/expires(ns)，默认 Broker 95 ms，客户端 100 ms。满数、字节受限且已有结果的 409、408、局部超时返回已收项，空超时再拉。其他 409 和断开抛错退避。已有部分结果再遇异常的路径未逐型注入。 |
| 6 | application/reliable_engine.py:138–182,285–335 绑定历史语义、投影和分组，设备 key、128 stripe 锁与共享物理额度。批内按拉取顺序。跨窗源序见下。 |
| 7–10 | KAFKA_ASYNC_BATCH、PARTIAL_ACK PASS。infrastructure/adapters/outbound/realtime_adapters.py:432–510,555–686 按分区聚合和拆 Builder，保留每请求原索引切片。独立真 Broker 限 2400 字节，1700/3000/1700 三批仅中间报 PERMANENT_KAFKA_RECORD_TOO_LARGE，适配器只返回 (0,2)，独立读回 offset 0/1 对应 a/c，见 partial.log。engine:207–284 只对已交付或合法终态执行独立 ack_sync，未以整批成功替代。窗口测试另验证混合确认及相邻未确认项。 |
| 11 | UNKNOWN_OWNERSHIP PASS（已测路径）。engine:207–225 超时 KAFKA_CONFIRM_UNKNOWN 后 shield 原任务。runtime:335–377 与 application/output_quota.py:89–126 保留所有权。term.log 暂停 Kafka 时 pending 450、在途 19，SIGTERM 后进程退出，显式重启后原 Durable 创建时间不变，floor 68971→77519，pending 0。未把显式重启算作自动恢复。真实 Reload 与取消全排列 NOT_RUN。 |
| 12 | ACK_WAIT_RENEWAL PASS。engine:116–126 每 AckWait/3 续约未完成项。tap2 中 22 条有 66 次 WPI。另在真流调用生产 _renew，1024 条持有 6.2 秒超过三轮 2 秒租期，无重投。代理丢弃最后 ACK 请求，TimeoutError 后同序号同载荷重投一次，floor 1024。相反，Broker 收到 ACK、客户端未订阅回执时未再重投，见 lease.log、race.log。 |
| 13 | DLQ_POLICY PASS。engine:127–182,230–284 先等死信 PubAck，确定性超大逐条隔离，零匹配经验证后结算。small.log 满流 ServiceUnavailableError 10077。reg.xml 含真实 DLQ 阻塞不早 ACK、丢 PubAck、Broker 重启。 |
| 14 | engine:294–301,375–389 对重投或消息年龄超过 5 秒的条数折算下次拉取时间。每 8 条 sleep(0) 让出调度，无逐条限速等待。 |
| 15–16 | DURABLE_MIGRATION、DISCARD_OLD PASS。runtime:248–320,555–596 原位更新再读。独立 1400 B 流接受 12 条，只保留 10..12，1..9 计缺口。SOURCE_CAPACITY_RISK 和 SOURCE_RETENTION_RISK 均触发。旧 Durable 创建时间不变、未确认 1、floor 0，额度 1→1024，10 重投后只确认保留的 3 条。 |
| 17 | engine:285–335,390–409 结束心跳并释放局部引用。短窗 RSS 回落，不能据此排除长期泄漏。 |
| 18 | long.log 独立真 Broker 暂停 120 秒，KafkaOutput 加 OutputQuota、幂等 Producer、超时 2000 ms。Error 7 RequestTimedOutError、NodeNotReadyError 期间每 20 秒检查持有额度 1，无 quarantine，123.559 秒原写成功，后续写成功。若原生 Future 永不收敛，shield 仍会挡住下窗，若返回 native_unknown，额度隔离需权威 fencing。未证明任意故障都自动恢复。 |

### 源序边界

首次稳态，WTG_CTRL002/003/004 在分区 2 的 offset 6023/6025/6027 分别出现序号 18081→13589、18082→13590、18083→13591。tap.log.gz 中 13589..13591 首次在 1797403522.58 出现，约 31 秒后重投才 ACK。单独对 BoundedPull 注入首个响应延迟 140 ms，第一窗空，下一窗先读 A-2，再重投 A-1。超时后退订 inbox，Broker 已发而应用未收到的尾部可留至 AckWait。该机制可复现，无法还原首次调度的确切时延。Sink 设计 §8.6 明确允许重投迟到，故不直接判为新增生产缺陷。建议记录客户端超时与 Broker 未决差额，增加临界时延测试，若要求跨重投严格单调需先裁决序义，不能靠累计 ACK 跳过迟到项。

## 故障矩阵

每行 first.xml 给出原测试首发。源覆盖使用故障实际起止、完整 DG 真值分母、20 ms 和 0.5% 一对一比对。TD/RPC 列依次为窗口内两路行数、原十进制对称差、按 float32 对称差。身份列为截至只读快照的 Kafka 去重匹配数 / JS 批次数。重复和逆序均按该快照。缓冲和 lag 为测试尾部同次 Storage 采样，业务用例的尾采仅供诊断，未新增通过条件。末两列取后续 final.jsonl 末次样本。JS 为 pending、ack_pending、ACK floor 减去对账末序号。P0..2 为各分区 committed_next_offset 减去独立扫描时 Kafka 末端。正差说明旧窗口已越过，不能替代原断言。停止 Generation 后 Collector 仍有新输入。

| 故障 | 首发 | 源覆盖 | TD RPC 原差 位差 | 身份 | 重复 逆序 | buffer lag | JS | P0 P1 P2 |
|---|---|---|---|---|---|---|---|---|
| nats | FAIL | 71/71 | 72 72 118 0 | 27247/27247 | 0 0 | 0 1 | 0 4 1686 | 449 191 322 |
| kafka | FAIL | 72/72 | 72 72 122 0 | 26470/26470 | 0 0 | 22 24 | 0 18 1600 | 435 187 310 |
| redis | FAIL | 0/72 | 72 72 120 0 | 45027/45027 | 0 0 | 5 6 | 0 9 2260 | 542 232 384 |
| tdengine | FAIL | 72/72 | 72 72 116 0 | 26178/26178 | 0 0 | 17 2 | 0 21 1564 | 411 178 292 |
| sink | PASS | 72/72 | 72 72 116 0 | 26370/26370 | 0 0 | 0 2 | 1 24 1257 | 410 174 289 |
| collector-realtime | PASS | 0/72 | 72 72 116 0 | 27006/27006 | 0 0 | 25 2 | 0 17 1633 | 436 187 313 |
| storage | PASS | 71/72 | 72 72 120 0 | 24642/24642 | 0 0 | 15 1 | 0 9 1262 | 365 156 261 |
| gatewayg2 | PASS | 0/42 | 0 0 0 0 | 24174/24174 | 0 0 | 0 2 | 7 25 1464 | 412 176 294 |
| dcemsserver | PASS | 71/72 | 72 72 116 0 | 24671/24671 | 0 0 | 0 2 | 1 11 1155 | 340 144 233 |

BUSINESS_FAULT PASS 5/5，FULL_CHAIN_FAULT FAIL 0/4。九栈共匹配 251785/251785 批，未见重复或同一 batch_id 对应不同 record_id。DCEMS 窗口的单条未匹配真值为 07:27:56.015691 UTC，最近行晚 88.055 ms。各栈 check-*-window.json 的 nearest 依次为源时间、源值、最近持久化时间、值、质量、时间差秒。最近行只用于诊断。Collector、Storage、G2、DCEMS 重注入为取得同窗证据。所有本轮容器已停止。

### 判定及最小建议

- FULL_CHAIN_FAULT FAIL。NATS、Kafka、TDengine 首发均在 tests/e2e/test_full_chain_fault.py:296（观测树 310）报 AssertionError，未同时满足 :71 的 buffer=0、所有 lag=0、无阻塞和无回放。三项覆盖率均 100%，达到原 90% 门槛。各快照后的 ACK floor 和分区位置继续推进，证据支持持续输入下全局瞬时清零未成立，未见 RQ29 式单调积压。保留原失败，建议测试侧记录停源时上游发布位置及逐分区水位，明确区分停 DG 与停 Collector，任何判据修改另行审批。
- REDIS_RECOVERY FAIL，RQ29 已知疑点复现。tests/e2e/test_full_chain_fault.py:111–161 超时，pytest.fail，1485 条源真值，DCEMS 145、Redis 0、TDengine 1492、Storage RPC 1494 条新数据，除 Redis 外均匹配。redis/status.log 显示 PONG，GET 增长，EVAL 352、SET 86906 停止，ems_power_sim 输入继续增加、投递停在 86906，键为空，明确报 physical Sink endpoint has UNKNOWN native I/O。src/sink_service/infrastructure/adapters/outbound/realtime_adapters.py:259–305 写后异常返回 native_unknown，application/output_quota.py:63–74,105–120 隔离物理端点。符合观测，未捕获第一条底层异常的具体类型。建议在确认旧连接及未决写已安全终止后提供权威 fencing、重建连接和 CAS 身份复核，禁止超时即释放所有权。此路径独立于历史 Kafka 链。
- PERSISTENCE_RECONCILIATION FAIL（完整真值口径）。tests/e2e/reconcile.py:43–79 与 src/collector/application/acquisition.py:385,424–426 对照，轮询周期取本地 UTC，与 DG 产生时间存在相位差。Redis 最近时间差 37.276..60.953 ms、Collector 22.426..26.752 ms，数值均落在容差内，不能将两者的 0/72 解释为 Kafka 丢失。Storage 单条未匹配发生在 07:20:03.391498 UTC，最近行早 94.451 ms。G2 暂停时 42 条源样本，两路持久化窗口内均为 0，gatewayg2/collector-errors.log 有两条 No response received after 0 retries，恢复后出现新样本。建议在采集侧关联真实周期、原始质量和发布时间，按真实采集边界定位缺口，保留完整分母和 20 ms。业务故障测试没有新增覆盖率门槛。
- NEW_PRODUCTION_DEFECTS 未确认新增。Redis 为历史未闭合，重投迟到、原生写永久未决仍需裁决。NEW_TEST_DEFECTS 未确认新增，现有全局排空与独立时钟口径存在判定风险。首轮观测脚本重复解暂停已单列。Sink 栈部署首遇 Docker 默认地址池耗尽，移除仅本轮已停项目的空网络后继续，见 sink/start-first.log，未删除卷或旧证据。
- REMAINING_GAPS 包括逐 Future 时间序列、非目标点全面持久化、任意时长断连与所有取消组合，以及上述覆盖和恢复差异。READY_FOR_MERGE、READY_FOR_RELEASE、PRODUCTION_READY 均 NO。建议阻止放行，最终裁决归 ChatGPT。
