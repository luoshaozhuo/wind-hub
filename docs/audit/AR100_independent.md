# AR100 第六阶段独立审查与集中复测

2026-12-24 · feat/system-implementation-20261218

**功能验收未通过，系统和发布门禁失败，不能进入第七阶段。** B 实测有缺采，最长可核正常区间 413.419 秒。A 软件链 124.447 秒，厂商实控 0 秒。两场均没有满足连续 600 秒和完整尾批要求。断连停机复现强退，两次确证未写的受控恢复成功，另有两个项目必须继续隔离。

[逐项裁决](AR100_independent_evidence/verdicts.txt) · [127 项矩阵](AR100_independent_evidence/matrix.tsv) · [缺陷及关闭条件](AR100_independent_evidence/findings.tsv) · [逐节点](AR100_independent_evidence/nodes.tsv) · [包内索引](AR100_independent_evidence/index.tsv) · [摘要](AR100_independent_evidence/sha256.txt)

## 版本、授权与方法

初始远端与本地候选 75560f0d6db92e6268eb37dffa462e734bb68c7f，Tree 74cc5fa61134407375fe3e07200d33f89ff1aa94。远端 main 为 c9d68caadc9e10cd6f7cf89ff286603972f6179c，本地 main 滞后，未操作 main。对 d44d49c8 的七次交付涉及 34 文件，新增 1502 行、删除 93 行。逐提交 SHA 和树见 [versions](AR100_independent_evidence/versions.tsv)。审计提交以 git log -1 --format=%H -- docs/audit/AR100_independent.md 回读，避免自引用。

|提交|改动、失败首件和回归|业务取证|
|---|---|---|
|9c1cb77c1|Sink 对空对象、字符串和残缺记录拒绝审批。before → after 21 通过|B|
|305a88268|Kafka 取证从同一 describe_topics 快照枚举分区。capture_before → kprobe、capturetest 8 通过|B2、A、A2、D、D2、D3|
|9afb59f9b|真实 DLQ 夹具补初始化。dlq_before → fixture_after 2 通过，bound_dlq 22 通过|仅测试|
|7018bfb36cc8b6fdd98118fa50d857cf44c5f21c|两夹具类型和分片非空检查。final_mypy → typed_dlq 4 通过、bound_mypy 590 文件通过|C、G、H、最终门禁|

最终被测 Tree a9566ca9ec385f6ec6a17787ff1365243ca4eefb。四项均为自修自验，需独立审批。生产实现自首修保持一致，未在最后一版重开完整资格窗。未改冻结设计、授权或控制策略。仅本机隔离仿真，不接现场，不代签许可或外部证明。详见 authorization.tsv。

主包 main.zip 下 raw/ 存同名执行输出，顶层含操作与分析脚本、boundjunit 和 boundledger。各窗口包按项目号存旁路记录、监测、日志及可用截图。commands.tsv 为记录器捕获的执行，窗口内部命令、实例、时钟、真实挂载见 raw/窗口名，非所有交互式检查都有独立计时。脚本为归档时版本，首轮 Web 摘要、后补 G1 路由、故障操作身份和统计截止修正以各次日志为准。未纳入数据库、许可、私密环境及凭据。校验可在 docs/audit 下执行 sha256sum -c AR100_independent_evidence/sha256.txt，再以主包 verify.py 验证包内外集合和内容。

Python 3.12.16 wind-hub。初次工作目录残留退役目录，结构检查受影响，保留现场，改用 git archive 干净导出。标准构建在 pip 阶段中止。核对依赖、契约、部署及前端差异后复用本机 wh91audit 基础镜像覆盖变更源码，校验容器文件摘要和 OCI 版本。见 raw/locks、lockdiff、images、imagebound、run.sha、web.sha 和两个 dockerfile。该路径仍需全新构建验证。B2/C 加载配置 85d2deaa126e4c6ced268365f1d085a4c3df38520eca17434f364a3e68c6a180，A2/D3/G/H 为 5d3b9db9a2a39cc9919207b3c8d27b57f42911217a15b18177df05c704005dd3。

## 审查与测试分母

AR93/94 核对 owner、进程起始时钟、可靠快照和授权恢复。AR99 保留未知责任，但快照输入曾可空结算，首修收紧。load_matches 追加台账的跨代保留和旧匹配回收边界仍需按配置、源身份及生命周期复核。操作标志本身无法证明工单事实。AR95 的 commander/main.py 在 stop 返回未决时抛错，finally 等待归档最多 8 秒。仅读原代次回执仍须验证故障时持久责任。AR96 分配上下限与实测分开，AR97 追踪缺口与各实例序列，AR98 旁路工具分区误报已修。变更及设计定位见 raw/change.tsv、denominator.tsv、reverse.tsv。2716 条历史定位和重点反查、92 个 API 位置只提供追溯，尚未逐条完成设计语义验签。

raw/previous 复核 AR91、81、71、61、52 分包分别 965、419、267、364、191 个成员。保留 issues、carry、legacy、findings 原列和各自历史关闭条件。没有据摘要或映射批量销项。0183a416 的迟到 PONG 和 35d806dd 的 STMT2 部分成功、读回失联、完整精确结算均在本轮节点通过。历史生产环境、九项覆盖及正式审批缺口仍按原责任追踪。

最终 bound_release 种子、354 个文件结构、Ruff、1082 文件格式、mypy、26 个架构契约、收集通过。bound_rpc、bound_api、bound_js 退出零。前端独立执行类型、ESLint、格式、构建、Vitest 75 文件 258 例及 Playwright 真实和 Mock 各 1 例通过，见 vue 至 pwmock。前端源码未变，Mock 仅计工具回归。早期 frontend_env 参数不支持，bound_safety/xmod/e2e 初次环境路径不符，修正后以 safety2/xmod2/e2e2 为准。

|执行|结果|
|---|---|
|后端|3061 通过、64 跳过、38 INT 夹具错误归阻断，387 未选|
|矩阵契约、可靠性|17 通过，441 通过及 9 阻断|
|安全、跨模块、端到端|150/41/2 通过，18/47/48 未过，详见节点记录|
|补充|真实 TDengine 28、私有专项 3、light 24，supplement 18 通过 1 跳过|
|按 nodeid 去重|3617 = 3450 PASS + 96 BLOCKED + 15 SKIPPED + 56 NOT_RUN，最终无断言失败节点|

nodes100.py 保留多次来源，失败优先，其次实际通过、阻断、跳过、未跑。未运行含 52 个宽表探针、ADS 硬件、背压及两项容量。缺 WIND_HUB_INT_MANIFEST 和 WIND_HUB_D12_MANIFEST，不能用临时世界替代正式环境。bound_ready 要求模块验收及架构复核，当前未满足。八类性能任务见 deferred.tsv。

## 窗口与资源

串行执行，TDengine 768 MiB，未并行重负载或运行 taosdump。宿主 7531 MiB，Swap 2048 MiB。lastB 监测线程以 KiB 计，可用内存低于 1050000、SwapFree 低于 786432 且可用低于 2100000、SwapFree 低于 196608 且可用低于 2400000、full avg10 超 4 或连续两次超 2、四采样连续换出使空闲下降超 131072、可用低于 1800000 且骤降超 500000、单容器 anon 超 690 MiB 均触发保护。未调低阈值。监测随停机有缺口，未观测新增 OOM kill，不能判定无泄漏。原始 stats 含 PSI、换页、CPU 节流、磁盘计数，汇总见 resources、containers、peaks、timeline、shutdown。

B 首窗 118.714 秒，分区取证与 Web 摘要首件失败。B2 从 1798068892.948535 至最后确认 413.419 秒，换页急升，full 峰值 6.53，Kafka 峰值 715.8 MiB。A 首次保护未开窗，A2 从 1798069471.316251 至 124.447 秒，SwapFree 571696 降至 431676 KiB。均提前停机。后续专项仅在压力恢复后独立开展。没有可转用的充足授权环境，须另行连续完成两窗及尾批。

|正常区间|源批/三层 Kafka|三机逐点时标和质量|最大记录年龄|
|---|---|---|---|
|B2|28944 / 86832|Modbus 89 点各 4134，7 次缺采。ADS 13 点、104 12 点各 4135，均 2 次缺采|1.487804 秒，280 条超 1 秒|
|A2|8715 / 26145|81、3、3 点各 1245，均 good|0.585848 秒|

按 BEGIN 至最后 WINDOW 半开区间，见 raw/normalB2、normalA2 和各 batch、age、points 表。逐设备批号、PubAck、三路单次 AckSync、两主题三层、位点及内容摘要匹配。保护退出未取得完整 JEND/KEND/END，不覆盖尾批。B2 三协议最大间隔 214218、163751、154527 微秒。23:35:55.251545 UTC 的 89 点同缺，唤醒 1.111 ms、读取 126.374 ms、接纳 30.704 ms，已跨槽。尚无法分离宿主调度、协议及事件循环贡献。需逐槽重测并补协议缩放、Redis、TDengine、EE 全点实值与单位核对。

## 两场业务

B2 首轮 45 个五秒目标，每两秒换新，各阶跃 15 个，受理无空窗。137 帧 device_control、68 帧 control_execution，69 条命令三机各 23 条 EM 和模型 APPLIED。B2control 的空字段表示该窗未取齐 Commander 审计。B2cycles 的 138 个分配行未见越上下限，2250 kW 阶段剩余功率最高 1092.52 kW。按最后一次受理禁用截断目标，1500、2250、1200 三段最后五秒 GRID 均值分别 1330.16、1438.29、1106.36 kW，最大绝对误差 279.17、934.61、206.70 kW。以 raw/gridcorrect 和 B2grid 为准，agcB2 保留原到期口径。可用能力与跟踪误差仍需分解。重复试验受保护打断，撤控 RPC UNAVAILABLE，已停控停进程，末命令未独立结算。Q 只读，AVC 和正式试验无授权。

A2 在隔离 plant 网络验证 G1 15021/15022/15023 动态测量、三机任务与模式、浏览器导航，ONLINE 为空。vendorcheck 清单通过，三机数据摘要 7e443fe1d33f6a59d212f9bf442beccaa0570257b73c5fa6358a4c0a8824f998。用户只允许复用有效许可，未找到可复用载体，未签发或启动厂商。厂商挂载、登录、每机 500/750 kW 共六组、自动控制及对应 EE 全部未验。

B2 真实 CLI 与浏览器覆盖 Admin、四层导航、快捷范围、参考曲线、CSV、查询身份拒绝和任务身份操作。首次 business_hash 未通过项目摘要校验，改用项目文件摘要。106 秒试算缺 actual、target、wind 等输入。备份后独立 11 秒非空段三机试算完成且记录未变，覆盖删三写三，删除后零行，再算恢复三行。ee.jsonl 和 raw/summary 核到样本 220、221、220，两次历史结果仅 key、batch_id、computed_at 变化，在线比较另有 source 差异。范围外、首缺全链归因、晚到、跨年跨版本、取消冲突和断点未全证。截图早窗中文字体缺失，C 临时补字体，末尾 CLI 因 Collector 已停触发 IndexError。仍须独立完成配置编辑发布、导航返回、多图导出及逐角色撤权对照。

## 控制安全与恢复

C 专项 45 目标、135/69 两类帧。Ccontrol 按原命令关联三机各 23 次 CONFIRMED_SUCCESS、反馈 SUCCEEDED 和同代 APPLIED。停控后 EE 只读导出，raw/verifyC 核到 Commander 6c92f94c8ce74055897f114d894856c5 共 138 条，EM bdad612728844025b807df56df411e5a 共 18103 条。另一 Storage 查询按五对象分页，逐实例从 1 起无重复空洞，导出重排后确定性 protobuf 全字段摘要与第二查询一致，见 raw/digestC。两次读取无法排除生产端漏产。未复现 B4 p-241 三机 WRITE_UNKNOWN，不能用成功命令推断迟返、持久隔离、换代、撤权和重启安全。须逐台验证原 request_id 和 Generation 只读查询、未决退出非零且责任跨重启保留。

D 复现 Kafka 独立重启恢复，断连中 SIGTERM 约 19.61 秒强退 1。首次测试工单操作使用 root，0600 台账使 UID 65532 拒读。已纠正本轮文件属主并核对内容摘要，见 raw/fixuid。新 active owner 缺快照，三路各剩 1456+2，ar100e8349df3 保留停止隔离。D2 网络冲突，原件保留。

D3 在新项目以服务 UID 核实旧容器完整 ID、PID、挂载、配置、原始窗口和源序号。先排空再隔离 Kafka，源消息晚于停写边界。两次断连停机均超时退出 1，TEST-ar1009183ca26-1 和 -2 各六项确证 NOT_WRITTEN，经正式入口恢复。4832 → 6262、7139 → 8604 后三路归零，年龄恢复，最终双角色正常退出。raw/jD3、kfinal、settled.tsv 和 raw/reconD 核 9494 源批、28482 三层记录、12 条恢复摘要均命中，未见丢失或重复。此前 jD1/jD2 容器名错误，保留首件。

H 暂停 Kafka，TERM 后核 worker 身份并冻结模拟确认丢失，恢复 Broker。强杀后旧快照 18 条，源末序 2214，Broker 6024 条。Kafka 停止返回 143 导致脚本断言中断，未调用恢复。随后只读卷 Hread 查到 6 条摘要位置，另 12 条无确证，禁止推断未写。ar100eff3dec5 保留停止隔离。两处保留项目均不得清卷、删除围栏或盲重试。仍需独立外证、完整 MATCHED 只确认路径、混合责任、迟返及 native_unknown 分窗。受控恢复无法满足原 19 秒排空与 30 秒宽限内优雅停机判据。

G 顺次重启 Sink、NATS、TDengine、EE、G2，退出分别为 0、0、143、0、0，均观察到 RESUMED，条件为三路积压低于 100 且年龄低于 1 秒。末段仍见 104 连接异常和 ADS 超时。仍须按写入阶段核实 TDengine 未知分支、旧代拒绝和全服务停机。每项阻断的责任、证据与再验要求见 findings.tsv 和历史原列，未取证项不予签发。
