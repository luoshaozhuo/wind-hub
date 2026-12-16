# wind-hub RQ34 最终定向独立复测（2026-12-16）

**正式 CTRL-01、CTRL-07 均首发通过。历史物理覆盖仍为 235/548，真实采集丢失原因 UNKNOWN。** 本次结果仅覆盖设计 v2_22 修订 3 的定向范围。未证实新增生产故障，亦未证明生产就绪。最终裁决归 ChatGPT。

## 基线与方法

SOURCE_SHA_VERIFIED PASS。luoshaozhuo/wind-hub 原分支 fix/release-qualification-20261212 的验收前远端 HEAD 与本地均为 ef7c001f5958c7cfbf3e30c11402f3858d9775c7，Tree f20cb61bf8c844f1e765ca5d338120a0f069dc32。其父为设计 648968b5b5e749930039ba3834b7a524f64b9df5，再前为 RQ33 审计 1da05d46bdde3a34c07f3a31e6652fc59a095e88。七个文件含一份设计、一份 manifest 示例和五个测试相关 Python 文件。src、deploy、third_party 零差异。未修改生产、设计、测试、历史或供应方文件。

[脱敏证据](rq34_incremental_acceptance_20261216_evidence/) 含 SHA256SUMS、source.txt、image.txt、首发日志及 XML。时间均为 UTC。仅执行两项真实系统测试。其余已通过专项保留 PREVIOUSLY_VERIFIED，未重建故障栈。未执行其他真实专项。

| 项目 | 结果 | 依据 |
|---|---|---|
| STATIC_CHECK | PASS | Python 3.12.16，五个文件 Ruff check 与 format --check，示例 JSON 解析及 git diff --check |
| TEST_COLLECTION | PASS | 3374 项，collect.txt.gz |
| TC_LEDGER | PASS | 模块与 nodeid 两套合计 47/47，ledger.xml |
| DIRECT_REGRESSION | PASS | 52/52，test_joint_evidence、independent_observation、Storage 对账单测，reg.xml |
| STEADY_WIND_SUPPLY | PASS | supply.txt、ident.txt、cases.json、各 manifest-summary.json |

用目标 SHA 构建镜像，OCI revision 与目标一致。执行 `python -m tests.support.prepare_control_e2e_supply --output steady.db --vendor-output steady.json --reactive-unit kvar --steady-wind`，另生成无恒风开关的对照。逐表比较后，仅 data-generator:control-10 场景风况及描述有变化。wind_speed_mean=10.0，turbulence_intensity=0.0，wind_direction=0.0。标准 Seed、Vendor 源文件未改，输出 Vendor 配置与默认工况相同。隔离地址调整后与 RQ33 配置同样仅该场景有差异，FK 通过。沿用 RQ33 映射、凭据来源、反馈 SQL 和单位。两栈串行、新签发、独立 Generation。ident.txt 依次为运行名、签发原件 SHA256 和运行配置 Hash。两个运行 WTG_CTRL001 的 856、207 步风速均为 10 m/s。已停止专属栈。

## 物理采集覆盖

RQ31 证据 181 项校验一致。每组执行 `python -m tests.e2e.reconcile <目录> --seconds 0.02 --relative 0.005`，完整输出见 history。另从 rows.json 与 target.json 逐值按 IEEE FLOAT32 重算唯一配对及统计。下表时差为 Collector sample_time 减 DG source_time，单位 ms。末列为在另一侧完全找不到相同 FLOAT32 值的样本数，仍受严格窗口限制。

| RQ31 组 | 严格匹配 / DG | 有效采集 | 唯一配对 | 超出 ±20 ms | 最小 / 中位 / 最大 | 未配 DG / 采集 | 对侧无值 DG / 采集 |
|---|---:|---:|---:|---:|---|---:|---:|
| collector-realtime | 51 / 73 | 72 | 72 | 21 | 16.786 / 18.494 / 726.080 | 1 / 0 | 1 / 0 |
| dcemsserver | 0 / 72 | 72 | 72 | 72 | 24.315 / 25.546 / 30.579 | 0 / 0 | 0 / 0 |
| gatewayg2 | 0 / 42 | 0 | 0 | 0 | — / — / — | 42 / 0 | 42 / 0 |
| kafka | 41 / 73 | 73 | 45 | 27 | -23.482 / -11.763 / 88.547 | 28 / 28 | 14 / 0 |
| nats | 0 / 72 | 72 | 71 | 71 | 36.068 / 38.122 / 39.904 | 1 / 1 | 1 / 1 |
| redis | 0 / 72 | 72 | 68 | 68 | 38.480 / 40.128 / 49.067 | 4 / 4 | 2 / 0 |
| storage | 72 / 72 | 72 | 72 | 0 | 0.592 / 3.127 / 12.961 | 0 / 0 | 0 / 0 |
| tdengine | 71 / 72 | 73 | 72 | 1 | 10.659 / 13.287 / 27.834 | 0 / 1 | 0 / 1 |
| 总计 | 235 / 548 | 506 | 472 | 260 | — | 76 / 34 | 60 / 2 |

**PHYSICAL_SAMPLING_DIAGNOSIS 已完成，原严格覆盖 FAIL。** 唯一等值诊断和原时间加数值容差匹配是两种统计，不能相加或替代。独立计算见 timing.txt、phase.txt 和 methods。

- src/data_generator/application/runtime.py:529–543、629–634、661–677 在模型步推进后打点，记录 source_time，批次 produced_at 另取时间，先录制再发送给 Gateway。录制时间早于实际寄存器可读时间。
- src/collector/application/acquisition.py:385–426、518 在轮询开始记录 cycle_time，读取后将其作为 sample_time。src/core/infrastructure/protocol/modbus/driver.py:340–342、475–500 在读响应完成时打接收时标。collector/application/batch_builder.py:60–62 分别写入采样、来源及接收时刻。历史有效点的协议 source_time 与 receive_time 一致，均不能直接当成 DG 物理时刻。
- DCEMS 和 NATS 的唯一配对整体偏后。Kafka 有 27 对采样时标早于 DG，但所有唯一配对的读完成时标均不早于 DG。读取跨过物理更新可产生负差。Collector 最大正差 726.080 ms，不能全部归为固定相位差。Collector 与 NATS 各一个窗口末端 DG 值可在窗外找到，仍不计入。
- Kafka 14 个、Redis 2 个 DG 值分别对应两个采集值，合计 16 个 DG、32 个采集样本存在歧义。未认领重复值。Kafka 另有 14 个、Redis 另有 2 个 DG 样本在窗口内找不到等值采集。这些现象可能涉及读取重复快照或跨步，不能仅凭等值断定具体遗漏步骤。
- gatewayg2 故障证据记录 08:12:57.826517 至 08:13:05.023608 网关中断，42 个 DG 点对应零有效采集。可证实注入期间采集不可用，无法从留存证据逐步证明所有点曾可供读取。NATS、TDengine 各有一个有效采集值未在窗口内找到等值 DG 样本。没有足够证据将其认定为数值损坏。
- CONFIRMED_ACQUISITION_LOSS 为 UNKNOWN。可确认严格覆盖缺口及故障不可用窗口。要确认额外的生产采集遗漏或错误，需要同一步的 G2 寄存器更新、读请求与响应、采集周期和质量记录。没有依据放宽容差或改动生产时标、可靠投递、Storage。

## CTRL-01 正式四阶段

CTRL_01_OVERALL PASS，首发 86.29 秒。Generation 98e83b27-9c21-43b2-94f0-8d6de33cf498。前三阶段沿用 90 秒反馈期限和全通道判据，均 SUCCEEDED、结算完成，DG 实际设定见 ctrl01/physical.jsonl.gz。原始执行和反馈见 ctrl01/CTRL-01-*-execution.json、*-feedback.json 和 ctrl-01-real-control.json。

| 阶段 | 结果 | DG 步及设定 | 原始 SQL 换算后最近五样本，四舍五入 |
|---|---|---|---|
| CTRL_01_ACTIVE_POWER | PASS | 6，450000 W | 451116、450403、450150、450055、450028 W，均在 405000～495000 W |
| CTRL_01_ZERO_POWER | PASS | 225，0 W | 31401、11197、3939、1241、433 W，下降超过 150000 W |
| CTRL_01_REACTIVE_POWER | PASS | 446，−200000 var | −198652、−199851、−199980、−199995、−199999 var，基线 0，下降超过 150000 var |
| CTRL_01_RANGE_REJECTION | PASS | 未新增设定 | 4500 kW 返回业务码 400，原文“有功设定值超出范围: 0-2000.0” |

12:45:25.016900 发起越界负例。ctrl01/CTRL-01-rejection.json、vendor.log 证实拒绝。G1 历史锚点保留，新增目标请求 0，覆盖 30 秒观察期的第 525～854 步共 330 步连续，有功设定保持 0 W。下游限幅 NOT_RUN，不能由入口拒绝推出其能力。RQ33 湍流首发三点超过 495000 W 的 FAIL 仍保留。恒风结果只证明确定性跟踪，未推翻历史工况。物理序列含风速、桨距、转矩、转速、功率与设定值。

## CTRL-07 同设备并发

CTRL_07_OVERALL PASS，首发 21.45 秒。单独栈，签发 feedback_timeout_s=60。pytest 启动前已在本轮 evidence_dir 启动 Commander 只读旁路观察，events.jsonl 与独立结束快照一致。并发调用开始先后与受理顺序不同，以受理顺序验 FIFO。以下时刻为 12:46:53 内秒小数。

| 请求 / 命令前缀 | ACCEPTED | EXECUTING | SUCCEEDED | Commander W | DG 步 / W |
|---|---|---|---|---:|---|
| 1d3d392d / 23785c22 | .258860 | .314621 | .497504 | 250000 | 6 / 250000 |
| 2a72114b / 493893b9 | .314118 | .497957 | .563996 | 100000 | 7 / 100000 |

CTRL_07_FIFO 与 CTRL_07_PHYSICAL_EXECUTION 均 PASS。两条身份独立，事件各一次，均 CONFIRMED_SUCCESS 且 io_settled，第二条在首条结算后 0.453 ms 开始执行。逐步核对 DG 录制，未见交叠或重复。

CTRL_07_FEEDBACK PASS。末条物理执行 12:46:53.508898，之后取得 19 个不同时间 SQL 样本，最新 12:47:14.951 为 100215.63 W，距末条执行 21.442 秒，落在 50000～350000 W 内。仅认末条反馈。test_control_safety.py:221–241 排除早于或等于末条执行的反馈，拒绝同时间异值并在查询后重查期限。另用独立函数负例验证过期、冲突、超期均被拒绝，见 negative.txt。正式链路均为真实服务。详见 ctrl07/ctrl07-execution.json、ctrl07-feedback.json、ctrl07-fencing.json、events.jsonl 和 physical.jsonl。

## 剩余问题及裁决建议

| 项目 | 建议 |
|---|---|
| REMAINING_PRODUCTION_DEFECTS | UNKNOWN。未确认新增生产缺陷。采集缺口、湍流跟踪是否会造成实际生产故障仍缺证据，暂不建议据此修改生产代码 |
| REMAINING_TEST_DEFECTS | 本次未发现新缺陷。RQ33 反馈首查问题在本轮通过。历史严格覆盖仍失败，尚不能归为测试错误 |
| READY_FOR_MERGE | 暂缓，建议先确认物理覆盖缺口及历史遗留项的风险处置 |
| READY_FOR_RELEASE | NO，历史 CTRL-03 入口缺失、CTRL-02/04 延期、CTRL-05/06 仅测量及下游限幅能力仍未闭合 |
| PRODUCTION_READY | NO，证据不足以确认生产就绪 |

上述为建议，未新增发布门禁。未执行合并或发布。
