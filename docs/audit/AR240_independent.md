# AR240 第六阶段独立审查、定向修复与准出复核

**保留第六阶段，禁止生产准入。** 两个主场真实跑完，各有完整执行与回读样本。A 出现命令未知及停机未决，B 主场命令链通过但内部专项、十机和故障恢复没有通过。正式系统与发布均失败。补签无法消除这些失败。

## 候选、权限与复核边界

仓库 luoshaozhuo/wind-hub 唯一分支 feat/system-implementation-20261218。初始工作树干净，GitHub 远端与本地一致。[提交、Tree、首父及说明](AR240_independent_evidence/versions.txt)覆盖 AR230 至最终被测提交。[冻结后差异](AR240_independent_evidence/changes.txt)列出 59 个文件。AR232 先冻结 18 份设计，之后未改设计、控制律、阈值、厂商源码或历史证据。

|对象|提交|Tree|
|---|---|---|
|最终被测|e9bfccbe2d167b1d814fbed7127a6cab38088ad5|516350b06f5313d4727308b5612bc7b0d54f6b97|
|AR239|f1c299254ca0ce7ee4f47c6ae1e114275455de67|289dd028c0386fb4a10ed6d2c3792692f8904ebd|
|AR238|ca3197a2ac1405b5ac2a2a7a9cb9598ca4b7637f|f27397af6ccc1494af09cf60d7438ccfd827b8d0|
|AR232|8920a76f29e21b893a409c77a0db6fb4e5bf7595|f8e259b20b060c42ccb6a2c543e903eafc83b01c|
|AR230|d91c1c69c0d77825119e1512d824f0faad13e217|bd0077f190527ed083cc5e9e8c738cdb015e37a4|

AR239 只新增委托，SHA256 为 e188a2aad9d6c0f5672e77ea7e666c398a17a2630faeb378fa2bab149c9730ea。审计提交直接基于最终被测 SHA，只含报告和证据。用下列方式取得审计对象，避免自引用。REMOTE_VERIFIED 在推送后以独立 Git 对象回读和文件比较单独裁决。

```bash
git log -1 --format='%H %T %P' --diff-filter=A -- docs/audit/AR240_independent.md
git diff --exit-code 8920a76 HEAD -- docs/design third_party/dc-ems
cd docs/audit/AR240_independent_evidence
sha256sum -c SHA256SUMS
python -B verify.py
python -B windows.py
```

AR230 公开索引复验成功，受限包 zstd 检验通过，SHA256 为 8625991ac713aa4aa824de6aad509b08731f83b2761272309bf459ebc26b3ce9。对原件做离线关联，未清 owner、重投或解除围栏。原始厂商包存在两项摘要与清单不一致，调试只使用独立副本及此前隔离清单，未向原件写回。该身份差异仍需资产方确认。调试人员只获模拟反馈核对授权，无现场审批权、独立签署身份或可信模块清单。

## 任务依赖、去重与预算

北京时间 2026-12-27 18:53:03 开始，目标 28 日 00:53:03 前。Ubuntu，i5-13600KF，20 逻辑线程，123 GiB 内存，起始可用约 226 GB。Conda Python 3.12.16，Node 24.24.0，npm 11.21.0，Docker 29.10.2。仅一个服务端 ID。环境摘要见 environment.sha256。未取得独立可信的历史诊断输入闭包，未重复运行全量 gate_regression。影响范围由部署种子、共享契约、控制装配、Sink 数据面及真实适配器共同确定。

|时间或阶段|实际操作与依赖|
|---|---|
|18:53–19:08|远端核对、基线读取、预览、前端与初始 A。修复与场站重新生成并行，保留旧场，最终候选约 19:09 获得共享网络|
|19:08–19:37|最终 A、B 串行。厂商 plant_control 与现场固定子网互斥。A 启动至释放约 807 秒，B 约 891 秒，含取证、排空和重启|
|19:37–20:23|内部组合、八次故障、冷启动、单模式、单机、十机及离线退出，供给和取证分离|
|20:23:43–21:20:35|system --part all 一次，技术与正式共用本次执行。跨模块 553.78 秒，E2E 2744.88 秒，安全 110.50 秒|
|21:20:35–21:21:19|等待厂商退出并隔离发布环境，约 44 秒|
|21:21:19–21:47:05|release --part all 一次，独占容量由 backend-full 直接产生，无并行施压。发布不加载系统旁路或外部统计插件，仅保留厂商供给与原生节点记录|
|21:47 后|补查未进入主体的 CTRL-05/06、DLQ 目录和接纳边界，另做单一 Kafka 故障归因，核账与归档|

AR233 的按节点记时和合并系统裁决生效。按 AR230 技术轮估计节约 66 分 59 秒，避开重复 Storage 与 EE 长矩阵约 95 分 45 秒及 22 分 22 秒。为历史耗时估算，未计作本轮成绩。10 路左右并行定向执行时 ADS 固定端口冲突，原节点与额外强杀各失败一次，分开各复跑 1 次通过。额外三协议强杀 15 项中首次 14 过 1 败，保留最差记录。首次单机导出器误查不存在的第 2、3 台，改用实际单机清单从同一实例重读，未重启主窗。

## 独立修复及风险

[修复与失败摘要](AR240_independent_evidence/fixes.txt)并列修复前反例及回归。提交 e9bfccbe 在普通历史快照上做三处修复。

1. 文件同步期间可能超时，提交前重新核实截止，防止迟到替换或删除旧文件。系统调用本身仍可能超时。
2. 满盘等保存失败时，剩余项枚举不得推进已有预读游标。保护尚未消费的数据，不承诺跨崩溃恰好一次。
3. 热缩容按实际占用计入未加载、临时与隔离文件。真实 17 任务配置中原先可缩到合计占用以下，修复后等额允许、下缩拒绝。保留残留文件意味着可能需要人工核实磁盘占用。

两条新反例修复前均失败，关联回归 24 过，另有真实库缩容反例和最终 A/B。未更改可靠性分母或生产写入算法。AR234、238 的普通缓存与严格责任不能混用。AR235 改善装配，AR236 收紧自动反馈，AR237 增加事件取证，但均不能替代最终场景结果。

## 配置与现场输入

[逐点核验程序](AR240_independent_evidence/review.py)及 review.log 保存新目录先预览再审核的过程。三机 A 15 点、B 6 点，Device、input 100/102/104/106/108、W、var、惯量目标及两个状态分别核对。B 仅前两点。初始禁用，实际审核摘要分别为 d4d9a0105df50cad6786bed68842b24a0fb1b8ce334f7994c1265145836bb8d1 和 d4f0f89312190a5b754f6c4d2d242e5e92c31898ec64c385790a5ad1b324361c。交换摘要被拒。单机、十机、三内部模式组合与单模式分别生成并核对。现场预览见 field.json，远控、初始控制与生产准入关闭，feedback 为空。现场许可和全部角色撤销路径未取得完备证明。

A/B 的 configuration.json 区分候选与挂载 SQLite 文件摘要，服务运行参数差异只允许配置服务绑定及本地路径等白名单。各运行角色回读同一生效摘要。最终业务镜像 sha256:36759538164586e5c7cc24fde99e74fb1644152c9d42cafdf332016cb3cd9cae。镜像、配置和门禁供给分见 A、B、supply.tsv，禁止跨场复用许可。

两场均由 DG 现场装置经 G2，AGC01、AVC01、SUB01 经 IEC104，其余经 Modbus，Collector → JetStream → Sink → G1 Modbus 或 Redis → DCEMS 或 EM → Commander → G2 → DG。反馈由现场只读点独立采集，后接 Kafka、Storage、TDengine 和 EE。管理接口用于启停、许可与投入。CTRL 专项单独列账。预控制 12000 步 × 298 输出同源摘要 7cf3ed89be7e28b481f0753de7ffe96c4812699bebfe1932830223115e584855。受控后分别按实际代次重算。

## 主场量化

|项目|A 真实 DCEMS|B EnergyManager|
|---|---:|---:|
|单代次实测秒|600.005695|600.005015|
|DG 代次|e0318529-fa5a-497a-ba2b-5f5ee944edc0|d119b804-9735-48ac-b288-3fe9d57a655c|
|采集槽、非良好槽|60000、0|60000、0|
|主窗实际步、仅执行步、空窗、多步窗|12000、32、0、5985|12000、261、1、5805|
|历史业务、协议、评价 Kafka 键|60000、60000、18000|60000、60000、18000|
|命令、实际安装、安装越期|1293、1256、0|1800、1800、0|
|确认、被取代、不可用、无反馈事件|1245、1、20、27|1800、0、0、0|
|成功、未知、已过期、失败、中断|1246、22、22、2、1|1800、0、0、0|
|必要归档产出及确认|Commander 2678|Commander 4032，EM 306064|

每场十源各 6000 槽，无批次重复，窗口与重启后的历史对账缺失及冲突均为零。逐点质量位覆盖 1788000 项，values.tsv.gz 每场独立保留 810000 个选定点值，均 GOOD，无重复。没有对全部 1788000 个值逐出口逐字节证明。按左闭右开 100 ms 归集，补算只记模型执行。B 的一空窗没有用均值补齐。命令级检查见 commands、execution、feedback、registers、protocol、steps 各压缩台账。A/B 分别有 1256/1800 次安装匹配原始设定，A 的合成反馈匹配 1238 次，惯量优先下不能把合成量当原始设定。两场安装身份无重复，无反向安装记录。未对每包 gRPC 截止元数据及所有配置切换强杀组合取得独立证明。

A 终态 UNKNOWN 中 10 条确已安装、10 条 DG EXPIRED，另 2 条 DG 未知。前 20 条自动反馈均 UNAVAILABLE。AR230 的 5 条同值假确认逐条见 prior-expired.tsv，本轮未重现。已确认均核对发送之后、不早于完成、设备、质量和原始值。B 的 6 条反馈在窗后独立核验。A 停机 WTG_SIM01 存在未决 I/O，Commander 退出 1，保留责任。修复前 A 另见 initial，1397 条命令、10 个非良好槽，第 170 秒回放遇到无效输入，未并入本轮结论。

A/B 必要归档逐实例序号核对停机前后存储及 RPC 导出，无缺键、冲突、重复和丢弃。B EM 峰值及最大批次 273，未触达 512 上限，停机 outstanding 为零。restart.k 只读取诊断 control_trace，不能用它证明必要归档的 Kafka ACK。两场全角色计时检查因 EE 无完整生产结束行而失败，不能用必要归档通过替代。组合故障 Sink 计时另有 2 条未确认。

## 调度、恢复及评价

A 的 adoption.tsv.gz 包含逐秒 600 组，电网来源枚举 1，与集控分开。1050 kW 的 89 组全部采用 1050，发送值有 84 组 1050、5 组 1650，说明采用值不能直接等同机组分配。其他时段有两组调度与采用变更错位。无功 0、±180、±300 的 600 组输入和采用一致。没有证据把所有差异唯一归因于限幅、优先级或调节周期。

|控制|现场观测与裁决|
|---|---|
|AGC|A 有功 583 次安装。B 2723 个目标事件。单机主窗 116 次安装并确认，D12 单机另有 DEVICE_REJECTED，不能跨配置互抵|
|AVC|A 无功 677 条中安装 642，B 2863 个目标事件。无功闭锁没有独立写命令，闭锁执行未证|
|PFR|B 外部 195、组合 296 个目标事件。内部单场选中 70，主窗所有模式共 348 次确认安装。increment、模式 1、k_agc_set 0，基线 100 加 15 为 115，非法模式 0 拒绝|
|INR|A 惯量目标 21 条安装 19，模式 12 条全安装。B 外部 80、组合 7，内部单场选中 3，主窗所有模式共 348 次确认安装|
|PVR|B 外部 135、组合 110。刚性电源单场有 140 个原始越阈步、34 个选中事件。预热 6 条中 3 条写未知，主窗未再受理，触发与实际退出闭环未证|

控制模式事件数不等于独立请求数。B 组合 1722 次实际安装，1716 确认、6 超时。五模式均有选择记录，内部原始频率、RoCoF、电压和步号见各场输入台账，未完整证明每个滤波基线、抢占、继承、断源与恢复组合。启停写点和无功闭锁不能由功率值替代。无物理精度标定要求。

十机双通道一次接纳 20 点，预热即出现 8 成功、9 WRITE_TIMEOUT、3 未发送。未知中 3 已安装、1 过期、5 安装未知，停机仍有未决责任，主窗受理数零。十机有功单通道主窗 570 条中 566 确认、4 超时，无功单通道主窗 410 全确认，窗后另有 3 超时。真实 SQLite 组件试验中 19 点上限拒绝且未接纳任何项。initial/point_assumption.py 初检错误地把 pending 也按点数计，两例未抛异常。复查 Commander 等待队列按批次计，独立 pending 测试用第二个请求验证设备和全局上限。配置发布还会保守拒绝 global=19、per_device=1。配置预检与运行时单位差异需记录，未放宽生产校验。

CTRL-01、09、10 通过。02、03 无批准输入，04 缺批准且实际先被目标占用阻断。05、06 系统轮 setup 均 RESOURCE_BUSY，新隔离实例分别进入主体，仍未见 high_frequency 和 rising_rocof 的 GRID 响应。07 的 Commander JetStream 取得 8 条事件，2 接纳、2 执行、2 完成、1 连接、1 反馈。DG 步 7 与 9 分别安装 250、450 kW，最终独立回读未满足范围断言。见 formal-gate.tsv。

CTRL-08 见 formal/stamp.jsonl 与 windows.log。暂停期间同事务 454 的 450 kW FC16 请求 4 帧，恢复后未见同值写帧。9 条恢复后同目标请求与端口 41088 的 2000 kW 帧最近时差 0.080–0.551 ms，对应 DG 生效步均为 2000000 W。全部 1053 步保持该值。没有旧 450 kW 实际安装证据。最近时差仍不能证明每笔 G1 至 G2 截止和来源身份，正式同目标断言失败，未豁免。

EE 以 1、170、310、420 秒起的四个 106 秒窗口对账。每窗三机共 3180 组风速、实发、原设定和需求反馈，四项质量均好。A 在线事件 7、0、7、0，重算数量与内容相符。170、420 秒各仅 3 种原设定，未生成可评事件，不能由空结果推导通过。另有 4 PASS、8 NOT_APPLICABLE、2 INCOMPLETE，后者均为 TRUNCATED。B 在线 9、9、6、3，回放差异零，其中 9 PASS、15 NOT_APPLICABLE，310 秒三台 DIRECTION_CONFLICT 均 INCOMPLETE。未出现独立业务 FAIL 事件。故障中断后的全部 EE 重算、每个事件消失的触发原因和跨服务重启一致性未证。

## 普通历史与严格责任

prior-faults.tsv、phases.tsv 和 faults.tsv 区分旧轮与本轮。AR230 两轮 Kafka 均 0/71，独立复算相位到最近非补算 DG 点，分别 71/71 超过 20 ms。AR230 技术 TDengine 63/72，9 个缺口不能归于超过该时差，正式 71/71。Redis 原 70/70、71/71。AR240 正式 Kafka 持久化 71 槽，缺槽、重复、偏格均零，但 71 个最近来源时差 20.062–21.223 ms，严格匹配仍为 0/71。TDengine 71/71，NATS 与 Redis 在 BAD 质量断言失败，未形成相同最终对账表。未降低匹配门槛。

组合场连续 600.0046 秒，NATS、Kafka、Redis、TDengine 各暂停约 7 秒两次。源 60000 槽，无坏质量或重复。共 138000 目标责任，评价 18000 齐全。窗后首次读 Kafka 的业务、协议缺 8239、7926。停源排空后 TDengine 仍缺 5887、5621，原卷冷启动后 Kafka 与 TDengine 同样缺失。实有 108492 条历史键无身份冲突。132000 项工业输入与冷读值对比 113052 相等，18948 不等或缺失。缺失目标分布在 240–450 秒区间的七个非风机源，对应 11508 条均观察到两个源 ACK。该确认仅代表本地处置。故障切点可能交叠，缺少逐次丢弃内部原因，不能仅凭时段归责 Kafka。逐条见 cold/responsibility.tsv.gz，MISSING 保留在分母中。

AR230 旧窗末 9514 待拉取加 6203 待确认等于 15717，停源后归零。AR240 窗末 0 加 37，停源后归零。并不代表缺失目标已补齐。offline 独立诊断中 NATS 双中断后再停止 Kafka，优雅停机出现 UNSETTLED 原生任务未停止，未生成有效历史快照。重启与强杀后发现 previous I/O not released，最终待处理合计 33860，不能自行清理围栏。原生收束、持久责任、允许的强杀损失须分别解决，未定量证明每项丢失字节、重复读下游幂等及所有换代行为。

补充隔离实验只暂停 Kafka 两次，消除前序 NATS 断连。13353 个源键、26706 个普通历史目标全部单份写入，TDengine 元数据全部匹配。2 秒采样峰值 2773 条、4308025 字节，第二次恢复后约 66.75 秒首次采到积压为零，replayed 3231，overflow、unknown、expired 均为 0。故不能把组合缺口直接解释成孤立 Kafka 暂停造成。该补测独立于 System 和 Release。

另一路先停止 Kafka，再启动 Sink。离线观测 2033 个源批次，普通历史待拉与待确认合计 4。恢复并停源后最后一次停机前采样仍有 4398 条，优雅退出后 Kafka 的 8323 个源批次、16646 个历史键均单份。Storage 首启因 Kafka 不可达而关闭，记录 Unclosed AIOKafkaConsumer，恢复 Kafka 后手工启动原 Storage 容器，重读元数据齐全，未证明自动恢复。见 offstart 目录。两项新增实验受限原件另存 AR240-extra.tar.zst。

## 门禁与历史台账

[节点台账](AR240_independent_evidence/nodes.tsv)按完整 nodeid 去重。每次执行及事件摘要见 timings.tsv、runs.tsv、run-commands.tsv 和 events.tsv.gz，缺口见 impact.tsv。3915 收集，3833 执行，4158 条执行记录，325 个节点重复。同候选最差 3804 PASS、22 FAIL、7 BLOCKED，最新 3807 PASS、19 FAIL、7 BLOCKED。另有 81 NOT_RUN 和 1 OUT_OF_SCOPE。未跑为 52 个未改变的宽表极限探针、1 个 EE 长参数矩阵、28 个未影响核心专项。硬件项排除。gate_nodes 原件列出缺失，无未知节点。不能据此宣称全量绿灯。前端、附加强杀、组件反例、修复前记录和真实场次独立列账。

|裁决|结果与依据|
|---|---|
|静态检查|PASS。结构、两套种子、Ruff、格式、mypy 和依赖边界通过|
|模块准入|BLOCKED。CLI、deployment、energy_evaluator、web_admin、web_server 设计检查均受阻，架构复核未签，未发起无权签发的全模块批次|
|Web / CLI|PARTIAL。修复前同一前端 286 项与浏览器 2+1+1 过，原始库、默认库和部署库检查及映射专项见日志。未独立证明全部多厂商编辑、五项热参数发布、重启回退和失效角色矩阵。CLI 批量网段及工业端口检查仍有缺口，双引擎部署受阻|
|TECHNICAL_SYSTEM_EXECUTION|FAIL。跨模块 171 过，System Safety 168 过，E2E 50 中 24 过、19 失败含 3 setup、7 受阻|
|SYSTEM_GATE|FAIL。业务失败，ALL_MODULES_ACCEPTED 为 NO，ARCHITECTURE_REVIEW 为 BLOCKED|
|RELEASE_GATE|FAIL。3407 后端节点 3405 过、2 败，矩阵契约 17 过。DLQ 夹具跨文件调用 _worker 未继承另一模块 autouse 环境目录，/app 无创建权限。使用 WIND_HUB_SINK_SEMANTICS_DIR 指向本次隔离目录，两条专项均通过。未第二次执行发布，未将补测替换原裁决|
|Storage 独占|PASS。30×500×10 Hz×600 秒，180000 条、90000000 点、299.915788 条/秒，排空 0.973544 秒，最终提交、确认与落盘均 180000，未知、冲突、缓冲为零|
|同期三出口|FAIL。30 台至少一个出口为空，100/300 台 RPC 拒绝连接。容量配置有四个 Sink 实时子进程报 Gateway mapping outside delivery source scope。长稳未取得同期四路证据。不同故障不能归并为 TDengine 极限问题|
|配置恢复与存储|FAIL。配置和 Storage 不在最终失败列表，Collector NATS READY 仍 DEGRADED/3，applied_hash 290460b49b4cdd26c8e5d063042b542f2567ad191397d130f612417cae9c3600。其余角色逐时摘要未齐。RAW 表不存在 9731，PROTOCOL、BUSINESS 未取得独立物理匹配，NOT_COLLECTED 未证|
|SOFTWARE_FUNCTIONAL_READY / PHASE6_EXIT / PHASE7_ENTRY / PRODUCTION_READY|均为 NO|

[历次 95 项](AR240_independent_evidence/previous95.tsv)本轮 69 过、19 败、7 受阻。旧 28 项中 4 过、17 败、7 受阻。[AR230 的 26 个问题](AR240_independent_evidence/issues26.tsv)中，17 败转为 2 过、15 败，9 受阻转为 2 败、7 受阻。ADS 真实跨模块和 TDengine 故障恢复转绿。CTRL-04 与 07 从受阻变为失败，Redis 故障及 E2E-01 从通过变为 BAD。96 项按原名逐行裁决见 comparison.tsv。原因、证据摘要与阶段见 causes.tsv、formal-gate.tsv、release-gate.tsv。历史诊断引用不补本轮缺证。

## 最小剩余工作

|类|事实与后续动作|
|---|---|
|A 生产与运行|重点排查复合中断后普通历史责任消失、退出原生收束、命令未决及设备拒绝、配置恢复、三出口与存储映射。缺少唯一代码根因的只列失败边界。应先逐键串起 ACK、入队、丢弃、目标确认，再处理控制占用和恢复。预计需要跨模块整改，现有证据不支持重写整套系统|
|B 设计|现有 20 ms 与全样本门槛继续有效。等待队列按批次、发布预检按点的差别需设计方澄清，若要变更单位或同目标断言必须另走冻结流程。当前拒绝准出无需用户作设计选择|
|C 测试供给|补齐经批准 CTRL-02/03/04、E2E-02/03/05，包括光储及 CSV 完整输入。把 DLQ 目录隔离放入正式环境，保留失败证据。CTRL-08 补逐连接身份及截止，区分相同设备与相同值|
|D 环境|需要第二个真正独立的 Docker 服务端。ADS 固定端口互斥。核对厂商资产差异|
|E 审批|需要授权审查人、预批、架构与模块证据签署，以及历史责任的合法处置。此前不结算旧 owner|
|F 优化|保留本轮耗时与环境摘要，下轮按变更影响启动，容量只独占一次。增加实时排队峰值、丢弃原因和快照耗时观测|
|G 范围外|TwinCAT 真机、物理精度标定、已取消兼容与 TDengine 极限调优|

先处理能稳定复现的失败，预估定位与修复至少数个工程日，无法据此承诺上线日期。修复后双场约半小时，组合故障与冷读约 16 分钟，系统与发布约 83 分钟，另计专项与真实审批等待。未获批准不进入下一阶段。

## 复现与证据

在受限副本将 R 设为 final、E 设为旧证据、O 设为新输出、D 设为本轮主场目录。使用受限包中对应的环境与场站路径，复算不操作历史 owner。下列复现命令用于新隔离目录或只读复算，正式门禁须先恢复同等厂商供给、端口隔离、WIND_GATE_SOURCE、WIND_GATE_NODES、WIND_GATE_ENVIRONMENT_FILE，禁止将旧清单用作签署。

```bash
python -m scripts.deployment.station_bundle "$ROOT/preview" --count 3 --simulate-remote
# 逐项核对实际点表与两份摘要，审核权仅限调试副本
python -m scripts.deployment.station_bundle "$ROOT/run" --count 3 --simulate-remote --review-feedback "$DCEMS_DIGEST" "$EM_DIGEST"
python scripts/ci_gate.py system --part all
python scripts/ci_gate.py release --part all --evidence-dir "$ROOT/release-ev"
python scripts/gate_nodes.py "$WIND_GATE_NODES" "$WIND_GATE_SOURCE"
for s in A B; do
  for check in analyze detail witness feedback protocol registers keys; do
    python "$check.py" "$D/$s" "$O/$s"
  done
done
python points.py "$D" "$O"
python extra_summary.py "$R" "$O"
python reconcile.py "$R/inside" "$O/cold"
python phase.py "$R" "$OLD_FINAL" "$O"
python ledger.py "$R" "$E" "$O" "$WIND_GATE_SOURCE"
python report.py "$R" "$O" "$WIND_GATE_SOURCE"
```

公开证据只保留模拟值、时序、标识、结果和摘要。受限包位于本机 ~/.local/share/wind-hub/AR240，权限 0600，见 local.sha256。SHA256SUMS 和 verify.py 复核文件、槽、执行、归档和已发现损失。验证程序成功表示可以复现这些结论，包含失败结论。
