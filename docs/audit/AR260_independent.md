# AR260 第六阶段独立复测与准出裁决

**继续第六阶段。** 正式系统与发布均失败。主场 A 已消除本轮窗口内的 UNKNOWN，B 三机写入和反馈逐笔一致，但十机、厂商独立控制节点、离线退出及三出口仍有失败。不得凭主场结果开放现场控制。

## 1　候选、证据及审批

唯一分支为 luoshaozhuo/wind-hub 的 feat/system-implementation-20261218。开始时工作树干净。GitHub 回读 AR259 与附件一致，委托原文件 SHA256 为 9fa9cb70d6ded49fb25170d0f40bdac11ff9bc8584b2377c57d9a2cd9e45d262。完整单父链及差异范围见 [versions](AR260_independent_evidence/versions.txt) 和 [changes](AR260_independent_evidence/changes.txt)。AR252 的 docs/design 树为 5e532fcfed33d55feb4c4903444dc0adae718e7c，AR258 根树为 6fbfa8579210786b015c9569b725b1684ec71b00，AR259 只新增委托。冻结后设计与 DCEMS 未修改。

|绑定|提交|Tree|适用范围|
|---|---|---|---|
|正式被测|89b547d463cc3b1a16c3bf3f3c0044d543961ea4|d3355796ca7ae679357603769ead172644b355a4|独立业务、系统、发布、节点台账|
|最终定向被测|cef1a15d8ae3ff3628f360fae4e2c5d74c4bf03b|cfbbdcf340b6d3a48fcfd8c5f53dc4e315816f27|仅修改测试，2 项定向复测通过，正式待复验|

本轮审计提交直接基于第二行。不得将两行结果合并签发。远端回执在提交后单列。业务镜像以首行源码构建，ID 为 sha256:e5ea70c6b04ef6519256b9d5657a2cc533be69c1173904ce7777ea30e862927e。容器角色和配置见 supply.tsv、A/B 的 images 与 configuration.json。预检机器为 Ubuntu，20 逻辑线程、123 GiB，起始可用磁盘约 145 GiB。Conda Python 3.12.16，镜像和测试环境 nats-py 2.17.0。environment.txt 为原门禁环境，effective.txt 另含旁置依赖。每批使用可写语义目录。无可信独立预批及同候选 modules.json，未代签或编造 manifest。仅一个 Docker Engine，manual 和 CLI 独立部署不具备两端条件。

AR250 的 262 项公开摘要、verify、checks、windows 和原始包 SHA256 均复核。私包权限 0600，流式检查 3056 个普通文件、488 个目录等条目，无越界路径或链接。未执行包内代码。复算见 AR250-public.log、previous.log、private.log、prior.sha256、AR250-A.tsv.gz、recount.log。旧轮 A 的 22 条 UNKNOWN 包括 21 条无功，DG 安装 8、过期 14。派发时剩余预算为 9.56–57.632 ms，中位 20.975 ms，同轮成功样本中位 1841.253 ms。已证实派发余量小，不能将耗时全部归给 SQLite 合并锁。旧轮十机 20 条超时、5 次一次调频覆盖、8 次所有权相关失败以及普通历史 15895 命中、26531 未命中均保留旧状态。未改 owner、清围栏、补发或结算。

## 2　去重、成本及门禁

北京时间 12 月 28 日 08:20:04 开始，六小时目标为 14:20:04。按上一轮系统 53 分钟、发布 26 分钟及结账 35 分钟估算，最晚约 12:26 启动系统。实际 09:40:53 至 10:42:39，10:43:22 至 11:09:42 发布，批次间隔 43 秒。未先跑同一套 execution 或单独重复容量，以本轮耗时估算避免约 72 分钟。普通组并行，固定网络、厂商、协议端口和独占基准串行。首场因缺临时 bind.yaml 在厂商部署前停止，补齐本地回环映射后才开始完整窗口。Storage 初筛范围过宽，意外选入宽表专项，已终止本轮进程及其专属容器，rc 143，无完整结果，不作为通过。脚本部署初筛零选择 rc 5。见 schedule.tsv、calendar、runs.tsv、timings.tsv。取证和运行日志以 UTC 为主。

|裁决|实测|
|---|---|
|静态检查 PASS|结构、两套种子、Ruff、格式、mypy、导入约束及收集通过|
|模块准入 BLOCKED|CLI、deployment、energy_evaluator、web_admin、web_server 设计检查阻断。无本轮全模块签署及架构认可|
|TECHNICAL_SYSTEM_EXECUTION FAIL|跨模块 169/174，E2E 31/50、11 败、8 阻塞，安全 168/168|
|SYSTEM_GATE FAIL|392 项中 368 通过、16 失败、8 阻塞。模块与架构亦未满足|
|RELEASE_GATE FAIL|后端 3401/3405，矩阵契约 22/22。两项反馈时钟断言、TC-004 Modbus 和 IEC104 失败，ADS 本轮发布通过但系统轮失败|
|SOFTWARE_FUNCTIONAL_READY、PHASE6_EXIT、PHASE7_ENTRY、PRODUCTION_READY|均为 NO|

原门禁 [nodes](AR260_independent_evidence/nodes.tsv) 按 nodeid 和参数去重。3927 项，3811 实际执行，4134 次记录，323 项重复。最差 3787 通过、16 失败、8 阻塞，末次 3788 通过、15 失败、8 阻塞。另 115 未跑、1 项 TwinCAT 范围外，gate_nodes.json 保留原始差集。未跑含前轮未跑的 77 项、Modbus 两文件 25 项及存储身份围栏 13 项，不引用旧通过填补。本次收集与开发机同为 3927。相对 3952，消失 44 个旧 nodeid，其中事件仓储 11、旧模拟会话 30、契约矩阵 3，新增 19，净减 25。旧接口移除、参数组合改变与用例替换均按完整名称记录，不能当成等量覆盖。详见 delta.tsv。

各表顺序为通过、失败、阻塞。原 95 项 73/14/8，issues26 为 8/10/8，issues28 为 8/12/8，issues29 为 13/8/8。AR250 原 17 败及 7 阻塞的 [issues24](AR260_independent_evidence/issues24.tsv) 为 10/6/8。原 5 个 TC-001/003 及混合所有权失败本轮未重现，CTRL-05/06 直接完成，04 转为缺批准。另有 10 个原通过节点失败。96 项历史比较见 comparison.tsv，35 通过、44 部分、13 失败、2 阻塞、2 范围外。项目状态只覆盖表中证据对应的子能力。

## 3　配置和工业主场

先逐点核对 station_bundle 预览及禁用状态，再对隔离调试库确认实际摘要。三机 A 每机只读 input 100/102/104/106/108 对应 W、var、惯量目标 W、惯量模式和无功闭锁，15 条。B 仅前两项，6 条。另核 1、10 机及单项和组合内部触发。核算见 review.py、review.log、configuration.json、寄存器和样本表。该授权仅限调试。未将生成配置视作现场批准。两套预控制模型逐步比较 12000×298 项相同，摘要见 step.log。

调度输入由 DG 模拟，G2 经 IEC104 提供 AGC01、AVC01、SUB01，Modbus 提供 FAST01、并网点、风机、光储。Collector 经 JetStream 和 Sink，A 通过 G1 Modbus 进入厂商，B 通过 Redis 进入 EM。Commander 经 G2 的工业写入到 DG，现场独立采集反馈再核 Kafka、Storage、TDengine 和 EE。管理接口只作合法运维、启停与取证。未用 API 或人工 Redis 写入替代调度。DG 执行查询只用于停机审计。

|主窗|A 真实 DCEMS|B EM|
|---|---:|---:|
|单代连续秒数|600.006090731|600.004739193|
|底层实际步、仅执行步|12000、25|12000、15|
|十源各 6000 个半开槽|60000|60000|
|解码点、非 GOOD、重复|1788000、0、0|1788000、0、0|
|Kafka 业务、协议、评价|60000、60000、18000|60000、60000、18000|
|写成功、安装、观察到的越期安装|1707、1707、0|1800、1800、0|
|CONFIRMED、SUPERSEDED|1415、292|1800、0|
|TIMEOUT、UNAVAILABLE、写 UNKNOWN|0、0、0|0、0、0|

A 所有 292 条覆盖均找到同配置同址后继，结束旧观察时不足 500 ms，后继派发不早于覆盖事件。13 条与后继同一模型步。最长连续覆盖 9，确认率 82.89%。A 原始安装步末读值匹配 1705/1707。第 7030 步 WTG_SIM02 和第 7168 步 WTG_SIM01 都有同址两次无功命令，步末保留后值。按实际值方向统计为平坦 1538、同向 168、反向 1，反向项是第 7030 步的前一条命令。前值的独立物理持续效果未证，不能将覆盖算确认。含预热和收尾的 1812 条 A 命令最短派发余量为 1878.201 ms。B 1800 条主窗原值、安装和反馈均相符。两场重启历史无缺键和冲突，详见 summary、detail、independent、timeline、protocol、registers、execution 和 feedback。主场数据完整，A 业务部分通过，B 三机正常主窗通过。全套业务准入均未满足。

A 厂商 600 个秒样本均取电网，WTG_SIM01 运行位为 1。598 个有功同秒采用，24.544 和 449.544 秒两个过渡样本下一秒跟上，无功 600 同秒一致。90 组 1050 kW 中 85 组发送 1050，174.544–178.544 秒 5 组在 PFR 事件 2 激活时发送 1650。厂商一次调频日志与采用表、实际点值分列在 A/pfr.log、adoption.tsv.gz、station.log。未证实全部厂商逐机限幅、调节和分配算式。

B 的 AGC、AVC、PFR、INR、PVR 分通道计数为 2724、2864、195、80、135。AGC 与 PFR 往返 3 次，PFR 与 INR 往返 1 次，AVC 与 PVR 往返 2 次，内部组合 PFR 与 INR 往返 4 次。单模式 PFR、INR、刚性电源 PVR 主窗确认 342、342、348。单机 114 确认。组合故障主窗 1728 安装，1722 确认、6 超时。五模式触发退出有证据，全部优先级、继承、失源和异常抢占总体 PARTIAL。

十机双通道首轮只在预热接纳两批共 40 点，32 确认、4 超时、4 写 UNKNOWN 但 DG 已安装。WTG_SIM02/05/06/10 有未决 I/O，主窗空，首轮失败。新项目换代 3 秒后再投入，主窗 58 个请求中 57 批各 20 点，1 批 18 点未见 WTG_SIM10。1158 条写入均成功并有安装记录，1054 确认，104 超时。41 批全部 20 项确认。缺两点的请求没有上游 20 点全量接纳凭证，不能断言拆批，也不能把 18 项放大为 20。首轮单有功主窗 570 条中 540 确认，窗后 3 条写未知。新项目复核 580 条，525 确认、55 超时。单无功主窗 390 条，357 确认、33 超时。较 AR250 双通道 20 次超时，本轮反馈仍不可靠。真实安装与采样经 pair 系列脚本交叉核查，预热和收尾分列。补测仅改变投运顺序，使用原业务镜像，未将补测并入正式门禁。

## 4　执行与观察边界

91 个 RPC 声明。工业网关新增 PrepareProtocolWrite，旧执行及结果接口已移除。普通 PLC 不应查询 DG。模拟路径按设备、点、修订、到期时间和原始值绑定许可，float32 按线值比较。准备许可本身无模型安装。网关收到帧时按目标取出一次许可，错误值也会消耗许可。普通 Modbus 报文没有 Commander 请求 ID，网络中若有迟到的旧同值帧，仅凭目标和值不能证明其来源。此为未证安全边界，不能据此开放现场写入或忽略旧 owner。未完成全部错接线、跨配置旧监听与重放反例的真实容器逐项重建。

写入与反馈分开。按 AR252 同址下一次实际发送之前结束旧观察，未等后继确认。旧测试仅把派发时间前移三秒，成功应答时间仍为当前时刻，旧断言要求 TIMEOUT。系统与发布两轮都实际返回 CONFIRMED。修复仅修改 tests/cross_module/test_functional_worlds.py，分别保留延迟应答后新样本确认、应答前历史样本拒绝、成功应答也已超期必为 TIMEOUT、坏质量拒绝。原断言未删除。两个参数分支在修复后通过，Ruff 和格式通过。修复只影响测试时钟，无生产代码、许可或设计改动。见 fix.txt、fixnodes.json、logs/diagnostics.log 和 logs/postfix.log。未追加第二轮正式门禁。

timebounds.py 以真实 SQLite 仓储核查 50、500、2000 ms 各自前 1 ms、相等及后 1 ms，另测 5 个非法值。14 项通过，含 499/500/501 ms。门禁外另有 15 项边界及强杀、6 项批量正反例，不加进正式节点分母。队列的同机有序、跨机重叠、单点合并与容量检查见节点台账。19 点拒绝与 20 点整体接纳不保证每台 PLC 同时安装。未全证所有手工/自动相互切换、慢 Redis、取消与日志交界、慢连接及三协议每个强杀切点。截止和实际反馈、Commander 恢复均 PARTIAL。

正式 CTRL-01、05、06、08、10 通过。05 的高频样本为 50.2 Hz，06 按 50 ms 分别测得 4、−8 和 0.5 Hz/s。05、06 有各自实测文件，qualified=false，未冒充签署。02/03/04 缺批准输入。07、09 和 DCEMS 实际控制测试均未取得预期请求终态，查询 NOT_FOUND，G1 对应转发列表为空。07 只有执行旁证，无完整 JetStream 受理和 FEEDBACK 序列，不能复用上轮。08 旁路见事务 275 的 4 帧 450，模型 1053 项均为 2000000 W。恢复后请求清单为空，不把无请求当作新旧相同指令全链身份已经验证。TC-004 的 IEC104、ADS 系统轮另见 G1 REJECTED/FAILED_PRECONDITION。D12 期间有命令点及配置授权拒绝、设备不可用、ADS 和 IEC104 的未决 I/O。不能从聚合日志推断每个请求均由同一错误引起。

## 5　历史、缓存及存储

- 最早执行 Kafka 离线退出短反例。运行中离线后优雅退出仍出现 UNSETTLED，可靠原生任务未在截止前全部收束。重启拒绝旧 I/O，二次离线强杀后实时侧也受阻。21346 个源批与两级出口形成 42692 条责任，15887 命中，26805 未命中。停源显式积压 27604，范围不同，不相减。AR256 的 2 秒期限只包围提交前连接及元数据读取，不能保证已交付原生任务和后验代次查询在退出前完成。没有逐任务栈证据把本次未决唯一定位到其中某个 await。不能强制取消、跳过代次检查或覆盖快照。独立离线启动在 Kafka 恢复后 16786 条均唯一命中。见 offline、offline-td、offstart 及 extra-check.log。
- 另一独立连续组合场在 240 秒附近开始，NATS、Kafka、Redis、TDengine 各断两次。源槽 60000 唯一，两级历史各 60000、评价 18000 全部命中。冷热共同键无缺失或载荷改变，冷读多 25375 项含停源前增量。专项输入 132000 点匹配。8 槽没有 AckSync 日志、2 槽仅一行，冷启后 18 个显式消费者未决合计零。目标回读和上游 ACK 各自核账。峰值 pending 2844，使用 4420741 字节，峰值至再次观察到零为 66.08 秒。replayed 3281，末次 unknown、overflow、expired 均零。未全证每种磁盘故障、写超龄、预读卡住、消息数与字节告警的实机反例。缓存退出与重放 FAIL，历史责任 BLOCKED。
- D12 四个独立故障均按事前相位有 71 槽。Kafka、Redis 分别 71/71。NATS 0/71，实际相位差 23.663–24.760 ms。TDengine 4/71，差 19.839–20.985 ms，其中 67 槽超出 20 ms。四组均查询到 71 条，不能把超时距写成永久缺失。未平移相位。证据见 faults.tsv、phases.tsv。组合场逐键完整不能抵消冻结时距判据。
- 三组 DG 原始记录按设备重建，30/100/300 台均每台 500 个不同点，分别观察到 10005000、5750000、2550000 点，页内未见重复。见 capacity-devices.tsv。设备数正确仍不能证明实发持续 10 Hz。三组正式窗口 Redis 计数均零，TDengine 分别 1/0/0，厂商 4/1/4。没有逐台全出口同源命中的证据，不能以一台代理全场。长稳也失败。配置恢复节点通过，无法从该结果反推所有历史 DEGRADED/3 已根除。RAW、NOT_COLLECTED 通过，PROTOCOL、BUSINESS 的物理身份、值、时标、质量联合校验失败。固定已落库窗口的 COUNT/MIN/MAX/AVG 通过。
- 正式 Storage 独占基准仅随发布执行一次。30 台、500 点、10 Hz、600 秒。生产、确认、持久化、提交各 180000 条，共 90000000 点，稳态 299.999874 条/秒，排空 1.401 秒，冲突、未知和末缓冲均为零。单项 PASS。
- A 的 Commander 3624 条，B 的 EM 305861、Commander 4032，控制存储键核对无缺。B 的 EM 峰值排队 273，排空日志当时 outstanding 为 69，最终确认 305861、丢弃零。控制归档与诊断计时见各自 archive.log。未重复不受影响的大流量专项，不把本次峰值称为 512 条极限批量验证。
- EE 1、170、310、420 秒起始窗口，A 在线 4/0/4/0，B 为 6/9/3/3，持久重放差异均零。A 的 170、420 秒三机无超过 100 kW 的设定跃变，空窗不算有效合格。B 的 310 秒有 3 条方向冲突 INCOMPLETE。追加 85、250、380 秒窗口，A 在线 2/4/0，B 为 9/3/3，每窗 3180 组三机输入，追加非持久试算完成不代表评价合格。故障后全部在线与历史事件逐值闭合未证，EE PARTIAL。

## 6　剩余问题与授权边界

|类|定位、风险和下一步|
|---|---|
|A 生产|运行中 Kafka 离线退出未能安全释放，旧责任保留。十机观察超时、旧 I/O、独立厂商请求未落到可查终态、NATS/TDengine 时距失败、三出口与 PROTOCOL/BUSINESS 物理核对失败。优先补原生发送和释放时间线、G1 到接纳逐请求关联、跨页和查询端时标。没有证据将以上归于一个错误。|
|B 设计|没有证据要求改变控制律、保护阈值或 20 ms 判据。若要求在非可信工业网络中按普通帧确认请求级身份，需明确外部写入围栏和身份绑定方案。不能依赖同值和地址做安全证明。|
|C 测试及供给|旧反馈断言已修复。CTRL-02/03/04 与 E2E-02/03/05 仍缺批准场景。核对实际输入后才能按启停、光伏、储能、CSV 等逐项闭合。未签发示例。|
|D 环境|仅一个独立 Docker Engine，第二服务端未提供。未用别名替代。临时映射文件缺失已在隔离目录补齐，未改部署原库。|
|E 审批|缺独立预批、模块清单、架构审查。CLI 批量检查、EE 矩阵及 Web、deployment 覆盖缺口见 modules.tsv 和 logs。现场预览两场 feedback 为空、远控和初始控制关闭，交换摘要被拒。Web 跨角色编辑、发布回退和 CLI 两端实操未完全验证，不能据此准入。|
|F 优化|正式 Storage 单项达标。性能优化不替代功能及恢复。|
|G 范围外|现场 TwinCAT、物理精度标定、恢复已取消的兼容、TDengine 极限调优。|

未完成的专项包括逐请求 SQLite 锁与实际线上提交分段计时、所有物理故障点强杀、所有非正常磁盘情形的真实损失字节及告警、每个容量出口的逐台新鲜值、完整 Web 现场操作与 CPU/RSS/线程和尾延迟全阶段对照。缺证保留未证。已知失败足以否决准出，但不足以宣称所有生产根因已穷尽。仅实施具有唯一根因的测试修复。其余涉及生产授权、隔离和物理写入安全，不作无证据的放宽。下一轮仍需定向工程整改。按本轮实际调度，修复后双场、组合故障、正式两门禁与核账至少约 2.5 小时，十机和独立审批另计。

## 7　复算与档案

在仓库根执行以下只读复算。原始运行脚本需要受限数据目录和隔离部署，不能从公开证据生成真实许可。

```bash
cd docs/audit/AR260_independent_evidence
sha256sum -c SHA256SUMS
python -B verify.py
python -B checks.py
python -B windows.py
python -B recount.py ../AR250_independent_evidence
cd ../../..
python -m scripts.deployment.station_evidence docs/audit/AR260_independent_evidence/A
python -m scripts.deployment.station_evidence docs/audit/AR260_independent_evidence/B
python -m pytest -q tests/cross_module/test_functional_worlds.py -k automatic_feedback
python -m pytest -q docs/audit/AR260_independent_evidence/timebounds.py
```

正式命令以 AR259 的 WIND_GATE_SOURCE、WIND_GATE_NODES、WIND_GATE_ENVIRONMENT_FILE 与独立语义目录运行。实际仅各一次 system --part all 和 release --part all，未传伪清单。发布隔离系统观测插件，保留外部厂商供给。原始日志由 gates.log 摘要关联。

```bash
python scripts/ci_gate.py system --part all
python scripts/ci_gate.py release --part all --evidence-dir "$ROOT/release-ev"
python scripts/gate_nodes.py "$WIND_GATE_NODES" "$WIND_GATE_SOURCE"
```

受限原件位于 `~/.local/share/wind-hub/AR260/AR260-private.tar.zst`，权限 0600。SHA256 见 local.sha256。公开清单不含凭据、厂商镜像和配置库转储。REMOTE_VERIFIED 在独立对象库逐文件回读后由交付回执给出。
