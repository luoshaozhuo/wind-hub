# wind-hub RQ31 最终增量独立复测（2026-12-16）

## 身份与范围

SOURCE_SHA_VERIFIED PASS。fix/release-qualification-20261212 启动远端与本地 HEAD 一致。1df329e140fe006e046d2ae6a801d2dff92fbdfb → 0a4cb96cdf9cb3151b0925b98d22c0533fa8b865 → 16558f83975f38502a56d82378ac94e797af713a。两次提交合计 20 文件，生产变更为 OutputQuota、RedisOutput、_SerializedTarget 和 Kafka Consumer。以目标 detached 工作树签发、执行；台账补记仅在原工作分支。复用 RQ30 离线 wheel 缓存和哈希校验构建方法，候选 windhub-int:16558f83975f，OCI revision 为上述被测 SHA，镜像 sha256:279fb009e71b94f7793ba3c42aa631b2b6b06b7385067eaea1d08fb0f46e6357。重新生成 kvar D12 库与 RQ30 生成库 SHA256 均为 98d68b89d6e66613ec5af2e75079566b189768fae78d62a086f5453c82f36463，使用同源已调整地址配置副本。串行复用本机验收专属网络，各栈独立容器、卷、许可及签发摘要。未使用外部设备或共享数据库。

证据目录 [rq31_incremental_acceptance_20261216_evidence](rq31_incremental_acceptance_20261216_evidence/)。按栈保留首次 JUnit、失败文本、观测、脱敏配置及 SHA256SUMS。大文件 gzip，时间 UTC 或 Unix 秒。参考 RQ29 continuation 及 RQ30 的原始证据。仓库未找到同名 Python代码规范.md、报告模板.md，沿用 AGENTS 路由、coding/testing 和上一轮报告结构。

PREVIOUSLY_VERIFIED 包括 INT-001..004 已通过部分、EM、DCEMS 主控制闭环、CTRL-09/10、场景矩阵、三出口、运行时 Reload、配置恢复、RQ30 可靠吞吐及 Sink 业务故障、P3 600 秒、Storage 备份恢复。SOAK、CLI-TC-06、全开发回归、100% 覆盖专项 NOT_RUN。

## 基础与直接回归

- Python 3.12.16。STATIC_CHECK PASS，两次 backend-static 均通过。TEST_COLLECTION PASS 3357。TC_LEDGER 首发 46 通过、1 失败，tests/scripts/ci/test_tc_nodeid_ledger.py 的正式用例登记缺 test_unknown_requires_server_fence_before_next_sample。按 Redis 最新值 SINK-TC-01 补入 nodeid 后 47 PASS。见 ledger、ledger2。
- DIRECT_REGRESSION PASS，reg.xml 120 项，extra.xml 50 项通过、1 个 Docker 地址池耗尽的 setup error，释放两个已停 RQ30 空测试网络，单独重试非零 DB 项通过（db.xml），共 171 个不同用例。含 test_joint_evidence、独立观测、reconcile、Redis、配额、实时出口、窗口与 Kafka retry。环境准备首次缺 configuration_service，补 PYTHONPATH=src:.。
- STORAGE_COMMIT_PROGRESS PASS。src/storage_service/infrastructure/adapters/outbound/kafka_consumer.py:431–456 只在 commit 返回并校验当前 assignment 对象、generation 和实际归属后更新，异常走旧游标重试。:781–815 在 end_offsets 两侧比对分配对象，重分配丢弃快照。覆盖未返回、失败、成功和重平衡。注意接口的 confirmed 为 committed−1，两字段有同源性，另用直接 TD 查询验证。
- RELIABLE_LATE_REDELIVERY PASS。test_reliable_window.py 全部 9 项，包括真实 JetStream 的 NEXT 限制、Durable 升级和满窗独立 ACK。迟到 inbox 用例为受控调度。首个 Redis 栈旧序号迟到 1 次，见 redis/ids.json 的 order_examples，未丢失、无重复，不宣称重投全局单调。

## Redis 专项

REDIS_SESSION_FENCING、REDIS_AUTOMATIC_RECOVERY、REDIS_D12_RECOVERY 均 PASS（自动恢复维度）。

- src/sink_service/infrastructure/adapters/outbound/realtime_adapters.py:35–68,87–159,263–322。AUTH、SELECT 后 SET 随机令牌并等 +OK，Lua 先比对并续期，最后一个会话键不参与业务 CAS。真实脚本已执行后丢弃应答，未返回成功，换令牌后旧脚本 STALE_SESSION，后续新值成功。绝对 TTL、质量、身份冲突和非零库用例通过。会话辅助键可由宽泛扫描看到，业务读取按精确键验证。
- application/output_quota.py:53–78,91–159 与 infrastructure/realtime_runtime.py:70–118。原任务在 UNKNOWN 后持有物理额度，恢复期间阻止同端点其他 Sink 新准入，fence 异常进入隔离，取消调用方不会撤销原生所有权。auth.log 真 Redis 认证并选 DB 3，DB 0 不含会话键。中断后取消调用、关闭超时、认证不可用时 active/recovering 均保持 1，恢复认证后为 0。没有用新客户端替换被测写入器。
- real.log 首先连续 10 次写入，暂停 7、35、7、7 秒。7 秒中断的原写返回 TimeoutError，35 秒观察到 TARGET_IO_UNSETTLED。各次 docker unpause 返回后约 0.0011、0.202、0.0013、0.0009 秒确认新值，均换令牌。此为客户端检查间隔，非服务 SLA。
- D12 07:54:08.462211–07:54:15.662034。redis/diag.jsonl 投递计数 104694 暂停，07:54:17.554 已到 107912，失败数 0→1，末次 312503。四出口匹配源时标 07:54:18.155081，距恢复 2.493 秒，Redis 新读数 27。不是精确首个写入时标。Sink RestartCount=0。业务栈无逐请求配额或可归因的 UNKNOWN 异常日志，配额数值来自独立实测。

## 固定水位与三段对账

FULL_CHAIN_FAULT_4 FAIL，原断言 1/4。BUSINESS_PERSISTENCE_RECONCILIATION 未完全闭合，原恢复 4/4 PASS。RQ30 缺少新水位及完整逐点身份，故仅重注入四项业务故障。四出口共同真值基线先于注入。全链保持 7 s 暂停、30 s 在线恢复、120 s 截止，实际窗口含 Docker 操作开销。业务按修订脚本观察。覆盖率不改，原 20 ms、0.5% 一对一比对。

| 栈 | 原结果 | DG→可靠采集及原持久化 | JS→Kafka 全批 | Kafka→TD 目标点 | 冻结下一偏移 P0/P1/P2 | 首次观测达标 s | 文件 prefix / 全局空闲 |
|---|---|---:|---:|---:|---|---:|---|
| Redis | FAIL | 0/72 | 24873/24873 | 72/72 | 3484/1517/2497 | 0.0344 | 否 / 否 |
| NATS | FAIL | 0/72 | 24830/24830 | 72/72 | 3409/1465/2430 | 0.0400 | 否 / 否 |
| Kafka | FAIL | 41/73 | 24288/24288 | 73/73 | 3608/1548/2562 | 0.0458 | 否 / 否 |
| TDengine | PASS | 71/72 | 8219/8219 | 73/73 | 3777/1626/2624 | 0.0615 | 是 / 否 |
| Collector realtime | PASS | 52/73 | 22799/22799 | 72/72 | 2191/953/1422 | 0.1299 | 否 / 否 |
| Storage | PASS | 72/72 | 4607/4607 | 72/72 | 2058/897/1476 | 0.0861 | 是 / 否 |
| G2 | PASS | 0/42 | 20747/20747 | 无有效样本 | 2048/889/1465 | 0.1278 | 否 / 否 |
| DCEMS | PASS | 0/72 | 22666/22666 | 72/72 | 2000/858/1423 | 0.1041 | 否 / 否 |

### 失败定位

1. FIXED_WATERMARK_DRAIN 独立实测 8/8 达标，原文件只有 2/8 标记 true。tests/e2e/test_full_chain_fault.py:74–100,282–308,342 和 test_business_fault.py:138–179 仅冻结一次 committed+lag。确认 windhub-history 三分区完整，逐分区 committed≥目标、confirmed≥目标−1，无阻塞偏移、阻塞原因和 replay。见各栈 *-storage.jsonl 或 trace.jsonl、summary.json、frozen/tail。表内时长为冻结后第一次观测满足的时间差，并非精确到达时刻。
2. CONFIRMED_TEST_DEFECTS。未达到物理覆盖时继续等待，循环以“当前前缀满足且尚未超时”覆盖 drained。到期后前缀即使满足也记录 false。Redis、NATS、Kafka 在 assert drained 报 AssertionError，掩盖随后应失败的 90% 物理覆盖。业务用例记录负值但不因补充覆盖断言失败。最小建议独立记录首次期限内达标及最终状态，保留所有原门槛、所有权和阻塞校验，单独报告覆盖。此次未改测试逻辑，未将失败改判通过。
3. DG_TO_COLLECTOR_COVERAGE 为 MEASURED 236/548。tests/e2e/reconcile.py:26–80 对应物理时间、身份、质量和值。src/collector/application/acquisition.py:385,424–426 采用采集周期本地时标。Redis/NATS/Kafka/Collector/DCEMS 最近时间差绝对值中位分别约 40.16/38.16/19.59/18.50/25.55 ms，最近值在容差内。时间错位足以造成不匹配，未证明全部未匹配真值都曾被采集。建议关联 DG 步、采集周期和样本 ID，不扩大容差。按原 ±2 s 查询余量仅用于候选行，完整 DG 分母不变。Collector 若严格裁掉窗口外采集时标则为 51/73。各 check-*.json 保存两端最近时间、值、质量和差秒。G2 暂停时无该设备目标批，gatewayg2/collector-errors.log 两次 No response received after 0 retries，缺口在可靠流前。建议保留断链期间采集失败与恢复边界，不用期间其他设备的完整投递抵扣。
4. JETSTREAM_TO_KAFKA_COVERAGE PASS 153029/153029。直接读取 WH_HISTORY 快照，按 batch_id、设备与 Kafka 无组只读三分区扫描匹配，重复及身份冲突均为 0。KAFKA_TO_STORAGE_COVERAGE PASS（观测范围），WTG_CTRL001 有功点窗口内 506 个 GOOD 样本均按 sample_id、值、时间、质量在 Kafka 匹配，直接 SQL、Storage RPC 时间和 float32 值、质量一致，未见质量拒绝或查询差异。G2 空窗不算成功交付。只验证指定点，未声称所有设备所有列落盘。见 points.json[.gz]、target.json、rows.json、ids.json 及分区轨迹。未清队列、未重置组偏移。

## 控制矩阵

依据跨模块测试设计 v2_22 CTRL-01..08、修订后的 manifest.example.json 及 RQ29 实际签发参数。隔离草案控制字段与 RQ29 签发清单相同，仅在 CTRL-01 q_negative 将 emsPowReact 排到首列，保留两列原判据，避免 test_control_matrix.py:426–434 取有功作为无功响应。preflight.json 列出 Vendor、十台 G1/G2 路由和参数。ctrlActPow、ctrlReActPow 输入按 kW/kVar 转 W/var，比例 1000，回采 SQL 亦从各自原单位换算一次。d10001..010 分别查询十张表。test_joint_evidence 已验证跨查询聚合、时间去重、最后 N 条全判、旧样本排除及方向阈值。UP/DOWN 只读 minimum_delta，LIMITED 只读 maximum_delta，RECOVER 只读 maximum_recovery_error。原始 JUnit 六项均红，其中四项按显式 BLOCKED 原因分类。

| 案例 | 结果 | 首发定位、实际现象及建议 |
|---|---|---|
| CTRL-01 | FAIL | ctrl/first.log，test_control_matrix.py:415→229。首阶段 450 kW API 200、命令结算并通过 DG 执行检查，最新五个有功约 452299、503568、466639、465464、675822 W，第二和第五越出 405000..495000。无功 5 点合格。已有充分 SQL 样本，需检查模型设定跟踪和扰动，未确定生产缺陷。后续阶段 NOT_RUN。 |
| CTRL-02 | BLOCKED | :330、test_dcems_control.py:239，CTRL-02-routes.json。Vendor 目录有 ctrlStart、emsActCtrlMode、emsActPowerChangeRate、emsActPowerSetInertia，四项 G1 映射计数均 0，G2 也仅有 P/Q。需补真实路由。src/data_generator/application/model/inputs.py:22–30 有 control_mode，未见独立启停、斜率、惯量控制输入，不能以 P/Q 替代。 |
| CTRL-03 | FAIL | :415→229，ctrl/first.log。十台实际设备各有 5 条，但 Vendor API 只写 d10001 的 450，其他机组约 1.9 MW，未见十机分配。d10001 也有 387102、325187 W 越界。需确认实际场级 AGC 入口、分配模式和成员，不能根据单机 API 判定 Vendor 不具备 AGC。 |
| CTRL-04 | BLOCKED | :330，CTRL-04-routes.json。ctrlReActPow 可达，电压模式使用的 emsActCtrlMode 无对应路由，DG 未见专用电压设定输入，尚需真实 AVC 模式及独立设备反馈实证。 |
| CTRL-05 | BLOCKED | :332→247。low_frequency、high_frequency、boundary 未签发 minimum_delta。deadband 独立同一步 GRID_SIM01 为 50 Hz、0 Hz/s。 |
| CTRL-06 | BLOCKED | 同上。falling_rocof、threshold 缺 minimum_delta。rising_rocof 独立同一步实测 50.2 Hz、+2 Hz/s。 |

CTRL-05/06 均在阈值预检退出。ctrl/grid.jsonl 为隔离 DG 首阶段独立取证，未声称通过完整 PFR 或惯量响应。补齐批准阈值和实际 Vendor 频率/ROCOF 接入证明后再验。没有临时设定响应或替代反馈。

### CTRL-07 FIFO 与仲裁

FAIL。tests/e2e/test_control_safety.py:209，原 max_applied=1，实际 2。ctrl07 下 trace.jsonl、vendor.log、ctrl07-execution.json、events.jsonl 为完整证据。下表均为 UTC 08:24，ID 用前缀，完整值见原件。

| kW | API 开始→返回 | Vendor 接收 | G1 ingress | request → command | Commander 受理→执行→结算 | DG 步 |
|---|---|---|---|---|---|---|
| 250 | 09.943466→09.968422 | 09.960627 | 09.965320 | 111012d0 → 279094db | 09.968876→10.034601→10.164854 | 5 |
| 100 | 09.943083→09.972022 | 09.968089 | 09.969595 | 1b735a27 → ff2d3da8 | 10.034433→10.167718→10.228703 | 6 |

客户端调用重叠，Vendor 同一 worker 先处理 250 再处理 100，均返回 200。两次独立受理，均 SUCCEEDED / CONFIRMED_SUCCESS、io_settled=true。第二条执行晚于第一条安全结算 2.864 ms。符合 Commander 设计 §4.4.1–2、src/commander/application/queued_executor.py:210,588 的同设备 FIFO。没有发现重复执行或并发 I/O 证据。FIFO 不含二选一淘汰语义，需明确互斥仲裁应由哪层负责及准入条件，保留原断言。

### CTRL-08 陈旧写入

FAIL。tests/e2e/test_control_safety.py:289–376，post-outage write on the tested G1 target。依据 ctrl08/pause.log、trace.jsonl、vendor.log、stamp.jsonl、ctrl08-ingress.json 和 events.jsonl，UTC 时序如下。

- Docker 08:24:56.643411 暂停 G1。客户端 08:24:56.700218 唯一一次 450 kW API，Vendor 56.714421 接收。客户端 08:25:13.475227 TIMEOUT，未再发令。Vendor 08:25:14.485 记录事务 64 的 WriteRegistersRequest TimeoutException，Configure.java:513，随后自己的 WEB-RETURN 记录 200/控制成功，不能当成客户端收到成功或设备已执行。
- 首次测试旁路观察器权限不足见 timing.err。CTRL-07 依靠 Vendor、G1、Commander 和 DG 时标。CTRL-08 在专属 Vendor 测试容器网络内仅读取发往本栈 G1 15021 的目标写入摘要，未存整包。08:24:56.718949、08:25:02.483335、06.484011、10.484127 共四次 FC16，地址 41557、事务 64、值 43e10000。两个连接各有两次，连接内 TCP 序号各增加 17。四次都早于恢复，支持一次请求的协议层重试，不能用 TCP 同序号重传解释。未见恢复后新写或独立周期发令证据。
- 08:25:20.475263 请求恢复、20.562565 Docker unpause、20.573789 完成。G1 入口发生于实际解冻后、恢复调用返回前。历史锚点保留，94 条其他及目标写事件中仅 4 条命中该控制点。以下为 08:25 分内秒数，完整标识见原始回执。

| G1 入口 | request → command | forward ACCEPTED | 确认结算 | DG APPLIED 步 |
|---|---|---:|---:|---:|
| 20.562585 | 1a766911 → efb73e13 | 20.626860 | 20.691604 | 226 |
| 20.562804 | d39fe70b → a5fe35b3 | 20.691813 | 20.818931 | 227 |
| 20.565261 | 4c1f4538 → 5e112566 | 20.821854 | 20.888968 | 228 |
| 20.565382 | afb9211d → 39417962 | 20.878845 | 21.006232 | 229 |

四条均独立受理并成功执行。src/industrial_gateway/application/runtime.py:163–180 每次协议写产生新 UUID 和本地 observed_at。首次发送与重试形成的待处理写在解冻后被当作新请求。证据支持 Vendor 侧重复发送、G1 恢复后逐次转发，未见同一 G1 请求重复转发或 Commander 重放。发送侧与 G1 没有共同端到端 ID，不能逐帧指定 UUID，Vendor 内部重试策略未取到。建议对控制源与网关约定可验证的发令有效期及幂等身份，恢复时拒收无法证明新鲜的积压控制，Vendor 应区分超时与成功。不能仅按同值或事务号去重。

## 裁决建议

- CONFIRMED_PRODUCTION_DEFECTS：确认 CTRL-08 的跨系统陈旧控制实际执行。未将来源归为某个单独组件的重复执行缺陷，未发现本次 Redis 或 Storage 变更引入的确定丢失。CTRL-07 原判据失败仍待仲裁。
- CONFIRMED_TEST_DEFECTS：上述水位达标状态被覆盖及 TC 登记遗漏。只修复台账。SIMULATION_GAPS、VENDOR_LIMITATIONS 见 CTRL-02..06、08，配置缺少路由不能证明 Vendor 本身不支持。未改 Vendor、生产、设计、阈值和历史证据。本轮容器已停。
- READY_FOR_MERGE、READY_FOR_RELEASE、PRODUCTION_READY 均 NO。最终合并裁决归 ChatGPT。
