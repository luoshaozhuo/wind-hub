# AR270 第六阶段独立审查与准出复核

**维持第六阶段，禁止生产放行。** 三机 A、B 真实主窗均超过 600 秒。B 主窗 1800 条命令取得独立同值反馈，A 有 225 个未采点和 EE 历史失败。十机双通道仍能复现预热未决和空主窗，可靠历史在离线退出后有 26440 条责任未在冷读中命中。局部修复未使系统达到准出条件。

## 1　候选和审查边界

唯一分支 luoshaozhuo/wind-hub 的 feat/system-implementation-20261218。开始时本地干净，远端、Tree、单父链与委托一致。委托文件 SHA256 为 d159c121468e12eeb33535586f446d345ec22a80d4c8ddbcefeeb01cfce800e1。AR269 到委托仅增加该文件。见 [版本](AR270_independent_evidence/versions)、[变更](AR270_independent_evidence/changes) 和三个 build 日志。历史设计子树为 1afeaa54c36d2cdf07efb41a90cc308a69053e58。

|候选|Tree|用于裁决的范围|
|---|---|---|
|26431ab5d8ba934c1aa09161ef7dde2d203dbf32|2feebfc6aeabd941ee9a052ef4ba0b12b18004be|初审、三机 A/B、故障专项和十机原序、诊断|
|b90a232497998c556a569bf519da13c7ef1a0a0d|0cbf9ad1289f056be00567fb81f2d8722c581d20|Sink 多批实时调度、修后十机、三次内部触发及首轮定向系统节点|
|58ccf87a67df285332c8c5927210f719c8260c4c|e463fbd5f0d1f749f9a274f44b682dbd96d79b0b|仅修复控制和 Storage 测试供给，复测受影响节点|

没有跨版本拼接业务窗。第一处改动只改变单次候选超过 500 点的实时输出调度，三机总点数 298，可靠历史路径独立。第二处仅作用于测试。镜像以 build.log、buildfix.log、buildfix2.log 及各场 images 为准。调试挂载的对照单列。未改冻结设计、厂商代码或原包、控制律、保护和门槛。一个 Docker Engine，独立项目和数据目录，固定网络和厂商实例串行。使用隔离厂商副本、本地已有演练清单及调试许可，未赋予生产权限，未验证跨引擎。既有演练清单和仓库厂商清单存在差异，不据此证明原包可直接部署。

历史受限包 AR260-private.tar.zst 的 SHA256 核对为 91d84f5daed328ff59ff15977e3d95f47de9440fdd5cd071d46abfaf555bcbe7。复核 286 项公开摘要、历史 verify、checks、windows 和时钟修复。previous 下从原件重新派生五组十机及离线退出记录，prior_check 记录一致性。旧日志缺少的逐调用耗时不能推算成实测。

## 2　三机主窗、工业输入和评价

用 station_bundle 独立生成预览，按设备、寄存器、方向、倍率和读写权限核查后再批准演练配置。review.log 记录三机 15/6、十机 50/20 的前后摘要。A/B 的 configuration.json 保存绑定和配置指纹。DG 经 G2、IEC104 与 Modbus 现场输入、Collector、JetStream、Sink 到 G1 Modbus 或 Redis，控制经 Commander、G2 到模型。独立采集、Kafka、Storage、TDengine 与 EE 分账。未将独立厂商手动节点作为自动调度。协议观测见 protocol、registers、inputs、g1 和 feedback。采集按左闭右开 100 ms 窗口，所有执行步留存，补算步不充当已发送帧。

|主窗|A DCEMS|B EM|
|---|---:|---:|
|DG 代次|792028e8-94d5-4eb0-aa27-8cf0610d8bde|3661e0b3-855f-400b-94e3-5a6abab61dc7|
|秒|600.005894|600.004715|
|模型步 / 仅执行步|12000 / 27|12000 / 11|
|无模型步的采集窗 / 多步窗|2 / 5989|0 / 5994|
|采集槽 / 重复|60000 / 0|60000 / 0|
|好点 / 未采|1787775 / 225|1788000 / 0|
|协议历史 / 业务历史 / 评价|60000 / 60000 / 18000|60000 / 60000 / 18000|
|主窗命令 / DG 安装 / 原始寄存器匹配|1695 / 1695 / 1695|1800 / 1800 / 1800|
|生效步设定值一致 / 同步反馈值一致|1695 / 1679|1800 / 1800|
|独立确认 / 被后继取代|987 / 708|1800 / 0|
|迟到 / 未决 / 反馈超时|0 / 0 / 0|0 / 0 / 0|
|主窗归档配对|1695|1800|
|含预热收尾的控制归档键|3600|309706|

A 的 G1 全段 1800 个请求按身份匹配。主窗 16 条设定值与同一步反馈有差异，另有 16 条命令落在仅执行步，两项不能据数量相等互相归因。后继覆盖不算确认。窗口、停机、排空和重启清单见 summary.json，控制归档按实例和序号检查，B 包含 EM 305674 和 Commander 4032。A 的 3 个异常槽在 UTC 04:20:36.81 附近，三台各 75 点，完整行数未能保证质量。

A 600 个同期记录有两次调度切换边界读数不一致。第 174.757 至 178.757 秒的五个 1050/1650 样本均在最近 100 ms 内有 PFR 已投入、事件 2、目标 1650 kW 的现场证据。AGC 原值保留，生效目标由 PFR 接管。不能将全部瞬态偏差一概解释为 PFR。B 主窗 AGC、AVC、PFR、INR、PVR 分别观察到 2722、2862、195、80、135 条模式记录。另有三次独立 115 秒内部工况，各 348 条成功。inside 中 AGC 1050–1800、AVC −300 至 300，内部惯量、频率和电压响应见 interpret.log、grid 与 targets。可观察重叠触发及退出后恢复，尚不能证明所有正反向抢占、继承、断源及闭锁组合。未以电功率变化替代命令级证明。

|EE 起点（秒）|A 在线 / 重算|B 在线 / 重算|
|---|---|---|
|1|5 / PARTIAL（1/2），含截断|6 / 6|
|85|1，历史质量失败|9，含截断|
|170|0 / 0|9 / 9|
|250|7，含截断|6，含 3 个方向冲突|
|310|7 / 7|6 / 6，含 3 个方向冲突|
|380|空|3|
|420|0 / 0|3 / 3|

A 的历史任务在 85 秒段遇到 actual、target、wind 无效，首轮持久化链未完成。B 非空复算结果一致仍有 INCOMPLETE。ee.tsv 中 list、persist、delete 及再查按调用保留，不能将每次列举累加为独立事件。windows.py 重建各 3180 个四点槽，A 85 秒段有 12 个未采点。A 170、380、420 空窗无法凭空集相等排除漏事件。

## 3　十机可靠性与控制安全

AR260 预热请求 9c45dc4a01f74e428c639575960f8b55 的 02、05、06、10 有功点均确认，无功点均 WRITE_TIMEOUT / UNKNOWN，原 DG 四项均 APPLIED。按 EXECUTING 到批次回填 COMPLETED 为 500.8–501.2 ms，业务过期还余 318.3–318.6 ms。这是同机串行共享写预算用尽，不能把批次回填时刻解读为第一帧的应答时刻。queued_executor.py 在同机批次外建立写截止，shield 后独立收束，超过预算仍需保留迟到任务和目标责任。许可、日志/SQLite FULL、物理 I/O 和关闭均可能占用时间，历史资料不足以精确切分。原主窗有 11280 个分配记录、113 个 IN_FLIGHT、2 个 SAFETY_BLOCKED，无 submit。重启也有四机未决拒绝。未解除围栏或按 NOT_FOUND 重试。

原补测 58 批 1158 点、104 次超时，后三机 87 次。P、P2、Q 分别 30、55、33 次。原 18 点批 83e50970474745d192556c88472450db 两轴的 WTG_SIM10 在 EM 分配中已经为 NULL，未送交 Commander。本轮 trialtenc 也有一批 18 点、两个 NULL。不能归为 20 点完整送达。

|115 秒独立窗口|主窗批数 / 点|反馈超时|结论|
|---|---:|---:|---|
|trialten|2 / 40|12|后三机各 4|
|trialtenc|28 / 558|142|08、09、10 分别 36、54、52|
|trialtenrev|2 / 40|12|对调 Commander 遍历仍集中在后三机|
|trialtenp / trialtenq|1 / 10，2 / 20|3，6|均缺周期|
|trialtenfix|58 / 1150|54|57 批 20 点及 1 批 10 点，归档另有端口失败|
|trialtenfp / trialtenfq|55 / 550，46 / 460|6，11|仍有超时|
|trialtenrepeat|0 / 0|不可判通过|预热后未决，主窗无送交|

各场保留 all、timing、cycles、join、samples、match、g2 与 delays 中实际取得的数据。trialtenrev、trialtenerr 是隔离诊断。trialteniso 未实际提高预算、trialtendiag 未有效加载诊断，都只作重复，trialtenfour 提高 CPU 后仍无主窗。单通道首次切代被拒，后用新项目。trialtenerr 捕获农场测量缺失与采样时间未递增。trialtenfix 的 Storage 51110 绑定失败，缺 EM timing 时不从 Commander 反推分配。

原调度固定按键分批，第一批 I/O 期间后批旧值被新值替代，发送前检查拒绝旧对象，持续替换会使后批饥饿。反序没有迁移热点，trialtenc 的 142 次均未在反馈窗观察到目标 SET。红例 c-1 未进入发送集合。b90a232 仅对超过 500 项的批次优先选择最久未确认的键，保留发送前身份、时效、只发最新、同龄稳定排序及原截止。修后双通道有 46 次窗内未观测 SET、8 次 SET 后未观测读，P 为 5+1，Q 为 9+2。热点分散，缺样仍存在。各运行分母和归档条件不同，不计算修复成功率。MGET 证明读取请求，不能证明每键返回值。日志未覆盖每次单调时钟、许可查库、分区队列内部耗时，未把未观测归为确定丢失。

**重要反例**　trialtenrepeat 预热 40 点，DG 有 33 APPLIED、2 UNKNOWN、1 EXPIRED、4 无对应安装记录。Commander 有两条 WRITE_UNKNOWN，三条 DEADLINE_EXCEEDED，一条 BATCH_ABORTED_NOT_SENT。主窗 7580 个分配、74 个 IN_FLIGHT、22 个 SAFETY_BLOCKED。WTG_SIM06 无功命令 wh2-12798a7e2337677366cf9c24-52568e06a7d4fca1ec9fbd21c8fb8073 在 UTC 05:57:14.287274 发出，.304088 完成，截止 .311059，DG 第 134 步 EXPIRED，.410653 的好质量零值却满足 Commander 同值反馈。独立采样成立，不能证明该命令已安装，也未发现该条过期实际执行。保留分层状态，禁止用模拟器查询替代 PLC 反馈。需决定同值目标是否要求现场提供执行序号及如何区分状态达到与请求执行。未调整写预算或保护逻辑。

## 4　可靠退出和故障恢复

|事件|逐键冷读|解释|
|---|---|---|
|AR260 离线退出|15887 / 42692，未命中 26805|按源键和等级重建，旧日志明确未干净退出|
|本轮 Kafka 离线启动|16646 / 16646|启动恢复窗口无缺键或重复|
|本轮运行中离线退出、重启与强杀|15926 / 42366，未命中 26440|未干净退出，仍有未决，FAIL|
|独立八切点|60000 源、120000 历史与 18000 评价|冷读键数、相位和重复核对成立，源 ACK 观测不全|

offline.log 中停机时观测计数 4278，恢复供数后仍增长，最后记录 27278。停机前历史 pending 2875。17 个 delivery 停机时 adapter_called=True 且 flight=1，日志保留 17 个 unknown、未关闭 producer 和非零退出。这个数量不能外推为 26440 次已发。先前已确认、确定未交付、已交给客户端但终态不明、其后阻塞的新数据须分开。旧、新运行都缺少可逐键证明全部 ACK 和后验代次的依据。新所有者不得据缓存或进程退出接管，保持失败关闭。不能据冷读缺失判定永久丢失。实时旧值不参与可靠回放。

micro 的 before、split、prefix、joint、reply、post 记录真实 Broker 配合受控切点。提交前 native 0、源未确认；分批冻结和首批后停止各冷读 1、余 1 未确认；合批同一原生提交冷读 2、余 0。reply 和 post 在放行前已冷读原值、Future 未结算，最终单次尝试。应用侧切点不等价于真实链路逐包丢弃。快照失败、跨停机拉取和 ACK、重复和未知恢复仅按 nodes 中实际用例计，不宣称所有真实断网排列均已覆盖。

inside 连续 600.0065 秒，NATS 两次 700/700 槽，Kafka 730/720，Redis 700/710，TDengine 710/710。逐次分母、历史两级、相位和起止见 cold/summary.json、inside/outages。观测端有 NATS TimeoutError，采用独立冷读，132000 个值精确相符。源 ACK 观察计数 0、1、2、3 分别 11、7、41988、17994，不能把冷读命中升级为全量确认。该场另有 1710 条控制成功，未与 B 主窗合计。

## 5　G1/G2、Commander 与独立控制

原演练库 gateway:gw-g1-wtg 的物理设备为 DCEMS_G1_MODBUS，ctrlActPow 指向 WTG_SIM01 的 sim_active_power_setpoint__wtg_sim，倍率 1000。配置同时声明 commander 目标和 simulation。runtime.py 的 record_write 优先进入 _write_input，许可检查失败。permit.log 保存 77 对调用点与错误。原请求 25b7acf5ab4a4b4893bbf08c5f850914 只有写入事件，精确查询 NOT_FOUND。不能由另一网关的成功或同秒的转发事件推断该请求的 T1。58ccf87a 仅在三种隔离控制夹具校验已启用的 Commander 目标后去除 G1 错配 simulation，保留 G2 许可。未改运行时安全规则。生产配置导入仍需防止同类歧义。

- Modbus 的 1b068752b3e44537bd9e5f2a66f954e1 取得独立 DG 步和物理回采。真实 DCEMS 写回与 CTRL-09 通过。
- IEC104 与 ADS 在共享运行中分别对 23f59593b2434ae8804b0516965d458d 和 335772babda246ccb9e8f1b5e2be520c 报接纳前 FAILED_PRECONDITION。单独新项目 ADS 通过。IEC104 单独新请求 f228055be6f74eb7a1d736e1fdefac89 是 WRITE_TIMEOUT、UNKNOWN、io_settled=false。初轮亦有 started=1 completed=0、500 ms 后 native_done=False 和设备不可用记录，见 initial-delays.log。未证实每次拒绝均来自相同旧目标，不解除责任。
- g1check.py 按网关、请求和节点列出 WRITE、SUBMITTING、ACCEPTED、REJECTED 和查询结果。旁路扫描包含其他设备背景事件和重复读取的历史事件，不能跨节点累加。DISABLED、UNMAPPED、转发器不可用、无转发记录、未接纳、NOT_FOUND、UNKNOWN 分别处理。G1 记录不替代 Commander 持久化回执。手动发令只在独立隔离节点用于核查控制安全。
- CTRL-07 两个请求分别为 75f1a29026de49d99956a7a89a30c3d0、31353fc32d444eaeb0e5ead231fe1811。FIFO 核验通过后，实际安装顺序 250、450 kW，独立实测 50 条最低 380508.64 W，末值 443706.48 W，未满足事前固定 247500–252500 W。并发下末指令不一定是提交数组末项。没有重排请求、事后改变验收范围或把同一回采算作两笔执行。
- CTRL-08 联跑期间抓到暂停中 4 个 450 kW 目标帧，API 超时。恢复后同址有 9 个 2000 kW 帧、9 个成功及 APPLIED，1054 个 DG 步保持 2000000 W。严格零同址请求判据失败，未看到 450 kW 陈旧目标实际安装。不能删除同址异值流量获得通过。
- 独立 SQLite 边界探针用 50、500、2000 ms 各测截止前 1 ms、等于、晚 1 ms，结果分别为 SUPERSEDED、TIMEOUT、TIMEOUT。默认 500，非法配置三项拒绝。另测同/异址、过期等待者、同一授权读者批读、旧配置、写入失败、重启未决、认证作用域及人工释放后等待反馈。T1 事务提交在入队之前，旧目标查询和释放继续受所有权约束。节点级结果见 nodes.tsv，未把模拟测试等同真实 PLC 的所有慢读、崩溃及人为抢占排列。

## 6　Storage、D12 与供给

物理点 WTG_SIM01 / sim_active_power__wtg_sim，单位 W，倍率 1、偏置 0，质量位图索引 66。不同等级按物理 schema 解出实际表和列。原 SQL 与 RPC 在覆盖均达 100/100 后严格集合不相等。同一行双查询发现两级直接 REST 各只有 47/100 数值完全一致，而 binary32 位模式各 100/100 一致。仅将数值列在 SELECT 中 CAST AS DOUBLE 后各 100/100，与 RPC 一致。反向对照同一新窗口直读各 56/100，位模式仍各 100/100。58ccf87a 未改 RAW、存储、断言或容差。见 sql/、sql.log、sqlcheck.py。保留早期失败和测试编写时误用 WTG_SIM01 作为 G1 设备的失败，纠正为两种实际设备身份后再做红绿复测。

D12 NATS 首次因 UTC 06:23:47.752 的 DCEMS 坏质量中断。独立新项目 NATS 与首轮 TDengine 均在各自事前相位核对 71/71，重复和偏网格均 0，故障内各 142 个执行步且无补算。phases.tsv 复核最近非补算步与相位，最大差 11.848 和 9.871 ms，保留 20 ms。逐槽源值仅用于复算时序，原断言检查 RPC 实际值，未保存全部故障 RPC 原行。NATS 与 TDengine 的 DCEMS、Redis、TDengine、RPC 观察数分别为 9/53/119/120 和 1/18/29/30。全局仍有背景流量，按前缀排空，不能解释为全站静止。未重复已通过的 RAW 与聚合。

CTRL-02、03、04 缺可核实的厂商工况和能力绑定，不能从 01、05、06 借用。E2E-02、03 的光伏和储能虽有模型，三机厂商清单没有对应实际端点，05 缺带来源和摘要的 CSV。手工、CLI 和 Web 缺 WIND_HUB_D12_DEPLOYMENT_MODES_DRAFT 所需独立部署材料和各自受控的完整验证栈。未虚构授权或复用同一场三次。前端构建与真实 Playwright 登录、导航和偏好操作通过 1 项，不抵扣部署阻塞。单引擎隔离、挂载与清理按实际执行项目核对，未证明全部失败清理路径。

### 独立项目复测与裁决补充

CTRL-08 单独项目再次取得暂停期 4 帧、API 超时、恢复后目标请求 0、1054 步均 2000000 W，节点末次通过。联跑失败仍须隔离背景发令解释。CTRL-07 单独新项目代次 46407f4e-ea7c-4dc3-adae-f4846ed14119 更早失败。6bf741cf4f1548a89e4d05cb4e63c956 和 02ae2c4a954140e09e34f5485047c0cf 两个请求均 SUCCEEDED 且 I/O 已收束，却共同报告 effective_step=9。见 targeted10/ctrl07-execution.json。两次协议完成未保证跨模型步先后。应在不放宽 FIFO 和截止的条件下明确模型安装与逐步确认契约。仅改实测范围无法解决此错误。真实 DCEMS 独立写回记录另有 9 个反馈样本。

## 7　复算、交付与决策

[节点台账](AR270_independent_evidence/nodes.tsv) 对 735 个选中节点记录 819 次可归属结果。最差 712 PASS、14 FAIL、9 BLOCKED，末次 724 PASS、2 FAIL、9 BLOCKED。12 个节点曾失败后通过，包括反例、共享环境重测、测试夹具修复，以及审查回放首次缺少 environment.txt 后复测。未选 3117，明确范围外 114，均不计通过。台账合并历史与本轮收集名称，全部 allow 节点都有结果。早期编写夹具的试运行、SQLite 边界探针、真实 UI 和自建业务场次单列，不重复计入 pytest。静态检查 603 个源文件类型检查、Ruff 和 1148 个文件格式检查通过，以执行时版本为准。[耗时](AR270_independent_evidence/durations.tsv) 记录主窗和各 pytest 进程，不能把并发耗时相加当墙钟。

[AR260 原 24 项](AR270_independent_evidence/prior24.tsv) 末次 10 通过、2 失败、8 阻塞、4 容量相关范围外。新增 Web 部署阻塞。历史 Storage 正式容量 PASS 仅引用 AR260，历史全链容量失败维持原记录。未启动任何容量、长稳或性能场次。审查 ci_gate、gate_nodes、gate_review、gate_capture 后因正式入口含排除内容，未执行或改造正式入口，未签署。工程建议如下。

1. 优先解决同一步双命令、同值回读与安装语义、IEC104 已提交未决和十机预算，保留迟到 I/O 和历史目标所有权。需确定在现场无法提供执行序号时的证明能力及调度策略。不得用延长门槛替代整改。
2. Sink 需把原生提交终态、代次和旧责任恢复逐键闭合。保留未知围栏，另行安排受控处置。三机 A 的质量缺口、方向冲突及空窗仍需采集与评价联合复核。需要跨模块整改，当前证据不足以决定全面重写。
3. 补齐受控的工况、厂商映射、CSV 与三种部署材料后，按原门槛验证。缺签署不阻止技术测试。暂不建议批准任何生产操作。

|裁决|结果|
|---|---|
|TECHNICAL_SYSTEM_EXECUTION|FAIL，存在真实失败、受阻和未覆盖组合|
|SYSTEM_GATE|NOT_RUN|
|RELEASE_GATE|NOT_RUN|
|SOFTWARE_FUNCTIONAL_READY|NO|
|PHASE6_EXIT|NO|
|PHASE7_ENTRY|NO|
|PRODUCTION_READY|NO|
|REMOTE_VERIFIED|提交时待验证，以推送后从 GitHub 新对象库逐文件回读结果为准|

受限归档为 ~/.local/share/wind-hub/AR270/AR270-private.tar.zst，目录 0700、文件 0600，4274988553 字节，SHA256 为 5ebaad44238850463681134bd4353fb1e35650d98714a8f0431768caf1c01993。已做 zstd 完整性检查。旧包和厂商镜像不重复归档。公开证据不含访问凭据和原始厂商目录。公开脚本中从工作目录采集原件的部分依赖受限资料，以下核对可直接在脱敏证据目录使用 Python 3.12 执行。boundary.py 另需仓库测试环境。

```bash
set -eo pipefail
cd docs/audit/AR270_independent_evidence
sha256sum -c SHA256SUMS
python -B verify.py
python -B interpret.py | cmp - interpret.log
python -B windows.py | cmp - windows.log
python -B g1check.py | cmp - g1check.log
python -B outage.py | cmp - outage.log
python -B sqlcheck.py sql | cmp - sql.log
```
