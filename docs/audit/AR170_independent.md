# AR170 第六阶段独立复核

**暂不准入生产，暂不进入第七阶段。** 本文中的“物理”指三协议接入的 Data Generator 机组模型。未接入现场风机或真实 TwinCAT。所有数据文件名相对于 [证据目录](AR170_independent_evidence/)。

## 1. 范围、版本和复核方法

分支 `feat/system-implementation-20261218`。远端初始 343c8cbd450f7265978c9cc1118c334558bf4604，树 b3c3fd760d15e0ed21d3614b271fc47e7b3d080e。对照 AR160 证据和 03aa1c11d 冻结设计，检查 cf5483b0c 至 AR169 的配置、协议、服务、工具、测试和实际启动路径。设计未改。生产复测基线 af42cc05af6656ab18533f86f7f1d1de9058ea22，树 4b219da560ff053af347cada2cc6d4a97a6d916d。5439f349dbb2f61b76ac65e2cafdf3c4403502c8 仅修改 Kafka 重启测试，树 1046232e6dc0e7d0a6b38bff14c1462d310833f3。后续仅增加审计材料。提交树详见版本清单，包含报告的提交由后继回执绑定。

证据根目录 A、B 为 T05 修复前样本，rerun 为修复后独立运行。按场次读取，禁止合并成一次通过。复算时在相应目录执行以下命令，每个场次使用新的空目录，B 替换 A。

```bash
cat A.zst.* > A.tar.zst
sha256sum -c A.outer
mkdir A
tar --zstd -xf A.tar.zst -C A
(cd A && sha256sum -c members.sha256 && python rows.py .)
python methods/verify_metrics.txt A
```

最后一步在证据根目录执行，参数指向实际还原目录。原始业务行通过内容表和顺序索引无损恢复，按各时点原文件哈希检查。原始账号、密码、许可、私钥、镜像和敏感服务日志均不上传。

## 2. 独立审查和配置

- 单一 Collector 的采集任务决定采集身份，分发绑定决定消费路径。移除本地 Outbox 后，可靠责任从 JetStream 接收开始。发布前内存、队列淘汰、进程崩溃和回执未知仍须区别统计。旧的 Collector 设计文字仍提到 Outbox，按 AR161 冻结结论执行。
- 有序值帧由采集任务、型号、点表和质量位图解释。复查 tests/cross_module/test_ordered_acquisition.py 和 tests/scripts/test_stage_dcems.py，另从 21 个真实帧各构造 9 项反例，覆盖长度 1 至 17 的位图、尾位、缺失值、类型和非有限值。详见 checks/negative 和 methods/negative.py.txt。没有将新帧降级为旧 JSON 读取。
- 原始 2.3.0 部署库只读，独立迁移得到 5 个启用采集任务、11 个启用分发任务。验证 SQLite 完整性、外键、冲突拒绝与事务回滚。旧 EE 引用未重绑时拒绝发布。checks/configcheck 记录冲突和不可变保护。混合模型、历史解析、退役及配置 CRUD 的自动测试以 nodes.tsv 为准。未完成所有历史任务跨版本带载切换及 Web、CLI 全矩阵的真实联测。
- **部署缺陷**。deploy/compose.yaml 第 46、91、110 行仍挂载原始样本且声明双实例。直接使用默认部署不能复现本报告的统一任务拓扑。应另行提供独立的迁移、引用重绑、发布及回滚入口，再从空卷启动验收。未覆盖原库或全局替换旧拓扑。
- 两套独立 2.4.0 配置各含 7 个统一任务、7 个实时分发、14 个协议及业务历史分发、3 个风机评价分发。非风机 4 台保留实时及历史采集，未将其作为风机 EE 输入。工程量映射包含有功、无功单位换算、风速和故障。两套控制源互斥。复用目录为本机 ~/.local/share/wind-hub/AR170-20261226 下的 dcems 和 em，须成套使用并核对 SHA256SUMS。

```bash
source ai_shared/agent_config/activate-env.sh
python3 scripts/dev.py env
PYTHONPATH=src python scripts/deployment/compile_tasks.py deploy/windhub_configuration.sqlite3 "$tmp/configuration-2.4.sqlite3"
PYTHONPATH=src python scripts/deployment/stage_dcems.py --local "$tmp/vendor"
python -m tests.support.functional_worlds dcems "$tmp/a" --ordered
python -m tests.support.functional_worlds em "$tmp/b" --ordered
python -m pytest tests --collect-only -q
python3 scripts/dev.py python scripts/ci_gate.py release --evidence-dir "$tmp/release"
python3 scripts/dev.py python scripts/ci_gate.py system
python -m pytest tests -m 'reliability and not hardware and not performance and not soak' -q
```

tmp 为独立临时目录。methods 中保留试验编排和分析脚本快照，包含运行当时的临时路径。实际使用私有挂载命名空间和配套 TDengine 客户端库。前端在 src/web_admin 执行 gates/frontend 中各 npm run 脚本。

## 3. 回归、修复和限制

- gates/suites 记录各次 JUnit 结果。nodes.tsv 按完整参数化节点去重，保留每次观测，最近一次实际执行决定该项结果，未执行者区分正式阻断和跳过。共 3687 项，累计 3591 通过、95 阻断、1 未运行，详见 nonpasses.tsv。该数覆盖多次针对性复测，不能作为单一版本完整通过率。
- 最终生产代码 release 的 backend-full 为 3101 通过、64 跳过、38 正式阻断，415 未选中。Reliability 477 通过、31 阻断。System 跨模块 83 通过、47 阻断，端到端 2 通过、48 阻断，安全 168 通过。缺少有效 WIND_HUB_INT_MANIFEST、D12 正式清单和授权现场输入。仓库测试示例不能充当签署文件。TwinCAT 硬件项未运行。
- Ruff、格式、mypy、严格类型、导入边界、RPC 一致性通过。前端 API、类型构建、ESLint、格式、Vitest 76 文件 264 项、Playwright mock 和真实后端各一项通过。性能组 70 项及后续 Collector 3 项分别记录，容量运行不替代两套业务验证。
- 4b2ec47b5 扩展有序配置、捕获和控制测试。be41f3a76 修正过期台账、DLQ 游标隔离和 1024 真实窗口测试数据。e1b81c990 区分限时排空中的未发送与未确认，未延长生产超时。旧 TD 原生库缺失通过隔离补齐，ADS 端口碰撞后独立复测。均保留失败记录。
- af42cc05a 修复唯一生产改动。控制链可确认但上游 T05 缺失，发布前取时、成功后登记，未加入未知结果自动重投。见 checks/t05red、t05green 和 133 项专项。5439f349d 修复测试竞态，Kafka 刚重启时两分区读空，随后六读均为 2、1。仅全空时继续等待，保持 90 秒期限和精确断言，部分缺失立即失败，确保消费者关闭。两次独立复测通过。

## 4. 采集和性能

control/results 的纯调度、模拟驱动各 7 路，每路 6000 个槽位，模拟驱动每路仅一个点。control/standalone 使用真实仿真设备和协议驱动，独立 600 秒，每台 6000 条、零跳过，最大间隔 101.988 ms。control/intervals 按设备列出间隔及读取 P50、P95、P99、最大值。control/summary 为没有 EM 控制的完整消息链路，195 点，42000 帧，未见坏点，最大间隔 125.266 ms。主机与容器时钟探针有独立卡顿记录，不能将探针掉点直接算成采集漏槽。详见 clock.json 及 peer.json。

checks/bench 的各列依次为设备、点数、旧新字节数、旧新编码和旧新解码微秒。使用同一批样本，解码结果逐点比对。92 点真实帧从 28438 降至 2838 字节，编码从 231.09 降至 131.45 微秒，解码从 848.00 降至 751.85 微秒。500 点合成帧从 136349 降至 4560 字节，编码从 1156.90 降至 126.89 微秒，解码从 4068.70 降至 3041.93 微秒。没有覆盖旧架构全服务在同机同负载下的网络和落库对照。新帧压缩收益不能外推为 Kafka、TDengine 或整机等比例提速。

*.quality.tsv 以 BEGIN 固定切分 6000 个 100 ms 槽，另核对相同时间戳和同槽冲突。*.latency 中 record_ms 为 Kafka 消息时间减采集时间，包含毫秒精度误差，不能充当确认时间。publish_return_ms 为发布调用至返回。*.metrics 中 fresh 为查询返回时距各子表最新样本的时间，约两秒轮询，包含采样相位，不能据此宣称逐点落库耗时。cgroup 写字节只覆盖采集容器，主机磁盘变化包含其他负载。本轮未获得逐帧编码、完整队列深度序列、全量网络字节及写入参数矩阵。未以调优代替业务验收。

## 5. 故障、未决责任和安全边界

- 历史 AR160 冷备只在副本上启动。28 项源消息按序号可读，业务 7、协议 7、评价 14，Kafka 对应记录 0。目标代际可核对，源消费者创建时刻与持久化证据不一致，首项差 90 微秒。保留原件，缺独立结算证据的流程拒绝恢复。见 checks/cold.result、recover.result。
- faults 中 FH、FN、FM2 分别在原生写入后返回前、写前、混合位置中断。各 21 项，实查目标存在 21、0、18 项，混合另 3 项缺失。逐键证据区分采集批次与分发记录。人工注入和只读核对不代表已获正式恢复批准。
- R 演练包含 NATS 停启、采集进程强杀再启动、Kafka 断开恢复、Sink 重启。第二次 Kafka 中断期间停止 Sink，17 个可靠任务各留 1 条待定，恢复后进程存在但责任围栏未放行。逐条源及目标代际可核对，未找到匹配目标记录。见 faults/pending、readback、js.last、disrupt.log。17 项和原 28 项分开保留，未重投、改写责任、清游标或解除围栏。四份私有备份的哈希见 faults/cold.sha。
- Commander 实际执行次数按命令 ID 对齐 G1 或 EM 回执和模型 APPLIED，再查归档及后继样本。相同目标下测量不变有可能合理。变化也可能由风况引起，不能靠变化量单独证明控制效果。完整的真实崩溃时点矩阵、现场执行器、正式恢复签署仍缺，不能用单元用例或正常停机替代。

## 6. 修复前基准

两场均为七设备、195 点、42000 源帧、102000 分发。DCEMS 独立登录并经 G1 确认 290 次，模型执行 290 次，重复 0。287 项具备 dispatch 与 feedback，另 3 项零无功只有 dispatch。发电机转速始终为零。首个 EE 窗口为空，后续 7 项含 6 PASS、1 不适用。窗口末追溯差 227，排空后 168733 条一致。首轮归档核验漏传 G1 日志，补传复核结果见 A.trace。

EM 确认及模型执行各 675，重复 0。有功 540 项后继变化、537 项可关联后续输入，无功 135 项均有后继值、42 项变化。首个 EE 窗口 12 项含 3 PASS、9 不适用。排空后 137027 条追溯一致。虽然 chain 报告零问题，逐项 lineage 存在 T05 缺口，故单独修复并复测。原始证据提交 27d5be413、abf9bd1be，远端重建见 checks/readback-before。

## 7. 最终 DCEMS + EE 场景 A

通过本机 build.sh 关联的 LOCAL.sha256 独立验证 server 与 timescaledb 镜像。独立暂存发行目录，原厂 MANIFEST 保持不动。仅在暂存环境隔离网络、限制本机端口，按机器码使用已有 gen-license.sh 签发一年许可。核对镜像、容器、网络、挂载，管理端真实登录 HTTP 200。未运行 EM 代替厂商控制。两次场景通过独立项目和数据卷串行运行，避免固定网段冲突。业务、控制、采集、查询和 EE 在场内并发。

- 600 秒，七台各 6000 个唯一槽位，最大间隔 109.657 ms。源 42000 条，协议及业务历史各 42000，评价 18000。84,000 个记录 ID 逐项核对 Kafka 摘要、分区位点与 Storage 身份表，TD 子表按设备、层级、微秒核对，窗口、停止、排空、重启均无差。此项不等同所有点值逐字节对照。采集进程平均 0.122 核，峰值 104.1 MiB。
- 厂商场站有功历史读到 1500、2250、1200 kW。场站无功 120、240 请求返回成功，未独立证实厂商自动分配。两轮单机 P、Q 指令，独立查询每机 638 行，通信状态全真，无功峰值 60、70、80 kvar。发电机转速均零。原模拟机组有 generator_speed，两个协议孪生点表只有风速，不能用风速冒充转速。需补齐三机单位和来源并复测。
- G1 成功 275 项，模型 ADS 94、IEC104 92、Modbus 89，各执行一次。224 项有功、51 项无功都有后继量测，分别 224、47 项变化。273 项独立反馈确认，2 项 TIMEOUT。rerun/command-events、overlap、A.motion.tsv 和原始 commander 日志定位到 IEC104 的 20000 W 随后被 500000 W 替换，ADS 的 0 var 被 80000 var 替换。相邻模型生效间隔分别 50.4 和 49.5 ms，采集可见旧值，但最新值读取在超时前未确认旧目标，日志为 value_mismatch。operations.py 按时窗匹配，control_archive.py 过滤无时间和值的反馈，故两条仅有 dispatch。建议明确相邻指令覆盖语义、留存超时原因，再按小于和大于 100 ms 的间隔回归。禁止合成反馈或延长时限。
- 初始 106 秒在线窗口为空，保留试算、取消和持久重算结果。另取起点后 170 秒的固定窗口，在线 7 项，5 PASS、2 NOT_APPLICABLE。重算、删除、恢复为 7、0、7。事件身份和指标一致，仅结果键、批次、来源、计算时间变化。
- 窗口末 155881 条诊断尚差 255，停止、排空、重启均 166533 对 166533。归档 RPC 复核返回 0。区分在途诊断、业务历史及指令超时。重启对象为 Storage，未完成厂商整栈带状态断电恢复。

## 8. Commander 物理边界专项

新增真实 Modbus 独立进程观察。单命令写前、写事务期间、现场确认后返回执行器之前强杀，分别观察 0、1、1 次写入。每次先等待 ACCEPTED 已持久化，重开日志均为 UNKNOWN 且设备被围栏保护，重交同一请求返回原身份，再次核对设备写入次数不增加。SIGTERM 在途写和独占写者交接用例观察 1 次。真实从站丢弃回执测试为 1 次且 UNKNOWN。Modbus、ADS、IEC104 正常写入各两条并重交，物理记录各两条。断连、重连、同身份和冲突身份、撤销和续期的其他证据见节点表。未将 Modbus 的强杀计数推广到 ADS、IEC104 或真实电站。

## 9. 最终 EnergyManager + EE 场景 B

EM 服务经实际 gRPC 接收目标并经过 Commander、Gateway、模型和采集返回。每段 15 次续期，TTL 5 秒，最后撤销确认。每组 135 次物理执行，两轮 AGC 合计 270 次，其他各 135 次。三机各 225 次，共 675 次，重复 0，反馈 CONFIRMED 675，无未决命令和到期空隙。下表为逐段尾部 50 个并网点样本均值，单位为 kW，AVC 为 kvar。

|模式|请求|末段实测|
|---|---|---|
|AGC 第一次|1500 / 2250 / 1200|1417.24 / 2207.56 / 1261.97|
|AGC 第二次|1500 / 2250 / 1200|1404.06 / 2184.23 / 1208.19|
|AVC|300 / -300 / 0|300.16 / -299.99 / -0.17|
|一次调频 PFR|1500 / 2250 / 1200|1497.04 / 2068.08 / 1230.18|
|惯量响应 INR|1500 / 2250 / 1200|1443.19 / 2517.22 / 1165.68|

PFR、INR 采用 p_pfr_kw、p_inr_kw 外部绝对功率目标。未施加频率阶跃和频率变化率扰动，未验证自主触发或厂商内部算法。INR 第二段均值高于目标 267.22 kW。建议结合可用功率、限幅、测量时刻和模型动态逐周期复核，再依据正式指标验收。本轮未调整算法或另定合格线。

初始窗口 12 项，3 PASS、9 NOT_APPLICABLE。Playwright 选中 ADS 任务并在隔离范围内完成试算、重算、删除及恢复，4、0、4，试算不改原值。CLI 三机 12 条，其中同一 ADS 任务 4 条与 Web 一致。三机再做持久重算、删除、恢复为 12、0、12，直接对照最初在线清单，业务和指标完全一致，变化字段为 key、batch_id、source、computed_at。偏移 170 秒的第二窗口在线、重算均空，保留该窗口所有结果，未用空集相等证明闭环。见 rerun/online-original、first-window、B.eeverified、EE。

B 场景 600 秒，195 点，42000 源帧，102000 分发，7 台各 6000 槽，最大间隔 120.537 ms。采集进程平均 0.122 核，峰值 101.21 MiB。与 A 相同方法核对 84000 个历史键，四个时点无差异。追溯窗口末 149193 条中尚差 285，停止、排空、Storage 重启后 160745 条一致。两场 recon 返回 2 是窗口末快照差异，未忽略。跨分区导出顺序可能变化，按键核对。

675 项 chain 无问题，逐条 lineage 的 issues 为空，T05 缺失已消除。按模型 G04 至下一条同轴生效的区间核查，有功 540 项均有量测变化，无功 135 项有后继量测、44 项变化。依据后续 EM 快照引用的样本身份，AGC 270、AVC 135、PFR 135、INR 132 项可关联后续输入。INR 最后三机各一项有量测，未见后续命令输入证据。不可将其算为再次采纳。

## 10. 结论、整改及复用

|编号|类别与复现|影响与下一步|
|---|---|---|
|01|生产默认部署沿用 2.3 双实例|补 2.4 空卷部署、升级回滚及引用重绑全流程，逐服务核对配置哈希|
|02|生产 T05 漏记，修复前逐条缺失|af42cc05a 后 675 条无缺口，保留故障时不盲重投策略|
|03|DCEMS 快速覆盖值，独立反馈超时两次|控制协议成功和物理执行均已观察。评审覆盖、失败状态归档及保留采样序列的契约|
|04|转速来源不全，厂商自动 Q 未证实，外部调频目标偏差|按协议补齐真实信号，隔离注入频率阶跃与斜率，依冻结指标验证四种模式|
|05|EE 初始或第二窗口为空|保留空窗口，逐事件检查规则适用性、来源供数、任务换代及边界。不将 NOT_APPLICABLE 计作通过|
|06|可靠责任围栏、消费者代际不一致|对 28 与 17 项分别出具独立恢复证明，履行审批再恢复，注入组与正式责任分开|
|07|测试环境与测试缺陷|原生库隔离、Kafka 位点就绪、DLQ 及断言修复。强杀试验最初误要求 UNKNOWN 重启后围栏为空，已断言准确设备集合。FAILED 路径测试残留后台任务已清理，248 项复测无销毁告警|
|08|证据与外部条件|补有效 INT、D12 签署清单、隔离现场、TwinCAT 实机及恢复审批。补 ADS、IEC104 强杀矩阵与整栈恢复，再运行正式门禁|

启动输入和实际运行库分别保存于两个场景目录及各自 runtime 子目录。运行库只在 serv_configuration 的 port、backup_root、bind_host、max_concurrent_queries、sqlite_path 有启动适配差异。按 methods/live.py.txt 逐表核对，服务内哈希一致。运行哈希前缀分别为 508605e7c037、bb98df6e0b4a。迁移原件、镜像、构建脚本、私有冷备和校验单均保留。

最终测试代码提交 67e1f72282ed9884636ef6cba02159b50180ac18，树 06a1acfbe9c1425556db93de48831f7cd4431a19。与 af42cc05a 的 src、deploy、冻结设计无差异。新增 68db8517f 的两个强杀节点后重新收集并计入去重总数。正式门禁原始统计保持当时版本。

两场应用服务均正常退出，无 OOM，Kafka 与 TDengine 容器退出码为 143。B 的 675 次均有 dispatch、feedback、output，重启归档阶段集合一致。两场 RPC 复核通过。最终诊断按键一致，整体追溯仍保留控制超时与末端输入未证实的限制。额外容量场次 test_formal_600s_capacity_30x500x10hz 实际执行 644.779 秒通过，与 20 秒短探针分开记录。测试清场按原始空卷基线、创建时刻和只读内容核对 236 组 TDengine 匿名卷，共 708 个，逐名清理。Docker 容器、卷恢复为零，保留原 21 个镜像和构建缓存。未全局清理。

## 11. 最终裁决

PASS 仅指上述配置和实测范围。正式门禁脚本返回失败，根因缺验收材料，按 BLOCKED 登记。两个 FAIL 为默认部署无法直接启动目标拓扑、DCEMS 两项缺独立反馈归档。机器清单见 verdict.json。

- **PASS**　SOURCE_SHA_VERIFIED、FROZEN_DESIGN_UNCHANGED、STATIC_CHECK、FRONTEND_FULL、CONFIGURATION_MIGRATION、TASK_INCREMENTAL_STORAGE、TASK_DELIVERY_BINDING、UNIFIED_COLLECTOR、COLLECTOR_OUTBOX_REMOVED、ORDERED_FRAME、QUALITY_BITMAP、SINGLE_PUBLISH_FANOUT、COLLECTOR_600S、COLLECTION_10HZ、REALTIME_DELIVERY、KAFKA_PERSISTENCE、STORAGE_DRAIN
- **PARTIAL**　DESIGN_IMPLEMENTATION_CONSISTENCY、HISTORICAL_TASK_RESOLUTION、RELIABLE_DELIVERY、SINK_RELIABLE_RECOVERY、STORAGE_CORRECTNESS、STORAGE_REALTIME、TRACE_FINAL_RECONCILIATION、COMMANDER_CONTROL_SAFETY、COMMANDER_CRASH_RECOVERY、EE_ONLINE、EE_HISTORY_RECALCULATION、DCEMS_EE_BUSINESS_CLOSED_LOOP、EM_EE_BUSINESS_CLOSED_LOOP、GRACEFUL_SHUTDOWN、WEB_CLI_CONFIGURATION、FUNCTIONAL_READY
- **BLOCKED**　BACKEND_FULL、SINK_FORMAL_RECOVERY、SYSTEM_GATE、RELEASE_GATE、PRODUCTION_READY、READY_FOR_PHASE_7
- **FAIL**　CONTROL_ARCHIVE_COMPLETENESS、INDEPENDENT_DEPLOYMENT
