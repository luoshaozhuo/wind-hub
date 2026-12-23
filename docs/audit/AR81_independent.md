# 第六阶段 AR81 独立审查与集中复测

2026-12-23，上海时间。**功能未就绪，系统验收失败，发布受阻，生产和第七阶段均不放行。** 双场景各有独立 600 秒观测，六组协议设备均超过 300 ms。两次 TDengine 重启后，历史分区 3 保留了未决责任，未自动恢复。Kafka 离线时停 Sink 触发强杀，重启后两个数据面仍不可用。未签发正式门禁或审批。

[逐项裁决](AR81_independent_evidence/matrix.tsv) · [当前问题](AR81_independent_evidence/findings.tsv) · [跨轮问题](AR81_independent_evidence/issues.tsv) · [节点](AR81_independent_evidence/nodes.tsv) · [原件索引](AR81_independent_evidence/index.tsv) · [主包](AR81_independent_evidence/raw.zip) · [A 原件](AR81_independent_evidence/raw-A.zip) · [B 原件](AR81_independent_evidence/raw-B.zip)

## 候选及审查边界

GitHub、工作树 HEAD 和被测提交均为 `5ae0c2920ff537fe85e6a1257dfd6c91d3fbe4cd`，Tree `57e539f5869530c16a3f29215a717487ae7a771c`。父提交 `51ebf6635b70f9c13269d3f7e6d7a0fd5737bf11`，Tree `06f24060e0d27b3a16ad79c84b90240b028794bd`。委托只新增 AR81_functional.txt。main 为 c9d68caa。4f385d85 至 38b5afcc 增加 29 件审计文件。38b5afcc 至委托共 10 次提交，60 文件，+4536 / −623。未见本地与远端候选分叉，所查分支最近 600 个提交内未发现候选两树异 SHA。原分支不变。没有测试修复提交，未改产品、种子、冻结设计、测试、门禁及授权。报告提交由包含本文件的 Git 提交确定。

受传输大小限制，三个 ZIP 可独立解压至同一目录。index.tsv 的 archive 列指定所在包，共 419 项。Bfeedback.tsv 和 Bpoints.tsv 的末列空值用短横线标示。以下 raw、out、scripts 和项目路径均相对压缩包。raw/versions、raw/change.tsv、images2、verify、supply、db 记录提交、清单、镜像及供给。首次环境检查未激活，按仓库脚本激活后为 Python 3.12.16。后端按候选 Dockerfile 构建。Web 下载 Python 依赖超时，使用同 Dockerfile 和锁文件基线 e52a2675 的本地镜像 site-packages 及 pip check，当前提交前端重新构建。两个镜像各 584 个 Python 文件逐件比对通过。该环境不具备独立发行构建资格。

AR45 文件摘要、AR52 / 61 / 71 文件摘要及包内 191 / 364 / 267 项逐一校验，见 raw/prior45 和 raw/prior。AR71 的 28 项摘要及原包 a04252ee…e3b0 符合。历史脱敏前原件不可逆查。matrix.tsv 保留 93 / 101 / 116 项各轮值及当前证据范围。carry.tsv 延续 103 条、19 项及 9 个缺口，legacy.tsv 保留 AR44 十六项和 AR45 四项遗留。没有逐项实证的旧条目不升级。

## 两个独立业务窗口

均重新执行 functional_worlds，经两份 Compose 在独占 internal 网络、独立数据库、结果卷及消费域运行。先进行 NATS 审计，再经授权 RPC 设置 control_mode 和 remote_control_enabled，核对执行回执与三个任务 RUNNING。停控后停止任务。三机反馈键独立，Modbus 实时模式回读为 1。缺少三协议两个模式变量持续逐点遥测，不能据执行回执推定全程状态。

|范围|项目|起止|墙钟|首个可定位的采样异常|
|---|---|---|---:|---|
|B|ar8155044678|14:37:11.218352 至 14:47:53.028148|641.810 s|Modbus 在 +83.472 s 显式缺采。首个超限间隔终点为 IEC104 +440.898 s|
|A 软件链|ar8110b24754|14:57:30.804062 至 15:08:10.123290|639.319 s|许可在启动前阻塞，软件窗首个超限终点为 IEC104 +1.417 s|
|A 补充诊断|ar81f7946db7|见 raw/D 的 DIAG_BEGIN、FAULT、RECOVERED|分段|第二次断连停 Sink 后 137。未拼入 A|

B 先保留未开任务拒绝，重启 EM 后执行 AGC。真实三模型经 G2、双 Collector、Core / JetStream、Sink、Redis、Kafka、Storage、TDengine、EE、Commander 和 EM 运行，含 CLI 及实际浏览器。A 不启动 Vendor，不使用 EM。G1 三个计量端口 15021 至 15023 均返回有效 Modbus 帧和变化数值。后段读回 0，Redis 及 Kafka 有功也见 0，尚未确定模型变化原因。无本机合法授权及受控清单，DCEMS 读写、实际闭环及其持续时间均未验证。

### 采集及分发

固定使用各自 BEGIN 后 600 秒左闭右开，按原始微秒统计。每点 6000 槽。下表为风机有功，缺数为 6000 减唯一时标，空桶按相对起点 100 ms 另算。有效为 good。六组有功均无重复时标、坏值或倒序。显式缺采包含在唯一数内。详见 Apoints.tsv、Bpoints.tsv、raw/A 和 raw/B 的 SIGNAL、VAL、ROW。仅枚举实际观测点，未凭观察证明所有配置必需点都出现。

|窗|协议|唯一|有效|缺数|空桶|显式缺采|间隔 P50 / P95 / P99 / 最大，ms|
|---|---|---:|---:|---:|---:|---:|---|
|B|Modbus|5984|5977|16|28|7|99.981 / 100.934 / 109.269 / 523.357|
|B|ADS|5988|5988|12|95|0|99.994 / 102.636 / 107.358 / 495.703|
|B|IEC104|5987|5986|13|17|1|100.002 / 101.104 / 101.855 / 451.302|
|A|Modbus|5994|5986|6|25|8|99.991 / 100.742 / 101.202 / 435.829|
|A|ADS|5993|5991|7|70|2|99.997 / 102.515 / 104.438 / 429.286|
|A|IEC104|5994|5992|6|18|2|100.005 / 101.063 / 101.624 / 427.271|

B 从 JS 核出三机 89 / 13 / 12 个点标识，A 为 81 / 3 / 3。不能直接把 B 的 89 个标识认作 88 点原工况完全覆盖。AR75 的 publisher._admit 合并完整事件、重验界限并等待独立线程的 FULL 事务。实测可靠侧三机已采集的接纳 P99 最高 B 79.253 ms、A 100.940 ms，持久化 P99 最高 B 45.611 ms、A 57.705 ms。统计时段不同，分位数不能相加。metrics.tsv 有调度、读取、打包、接纳、确认和计数器快照，未还原每个槽的完整关键路径。B 首次大间隔与修复浏览器环境时间重叠，A 启动初期也超限，无法单独归因于 SQLite、内存或协议。

独立消费者只读 Kafka 记录，按主题、分区、base_offset 加序位核有序 value SHA256。另从 WH_HISTORY 独立收件，核 Nats-Msg-Id、正文 batch_id、设备、流序号和 PubAck。按 reliable_runtime.py:200 的 delivery_id 哈希查三路 AckSync。power_history_sim 和 business_history_sim 分别在 windhub-history 保留 protocol 与 business，evaluation_sim 进入 windhub-evaluation 的 business。可靠确认和历史落库分别判断。

|范围|流序号闭区间|批数|三路摘要匹配|年龄超过 1 s / 30 s / 60 s|最大年龄|
|---|---|---:|---:|---|---:|
|B|2879–44792|41914|125742|90 / 0 / 0|1.331010 s|
|A|1270–43226|41957|125871|7 / 7 / 0|30.195194 s|
|补充单次 Kafka 重启至首次恢复观察|2110–5448|3339|10017|8334 / 75 / 0|31.482144 s|

raw/reverseAck 反查上述区间无流序号缺口，逐批均有三条落在对应层级的 Kafka 记录。raw/orderA、orderB、orderD 和 out/*order.tsv 逐路核对，确认日志均早于对应 Sink AckSync。B 有 18、A 有 14 条的 Kafka 确认日志先于发布端 PubAck 日志。两者为不同进程观察代理回执，不能据此推定先后违反协议。逐批 consumer sequence 仅有采样快照，源端入流前的漏采、日志范围以外的死信及未确认项未获全程证明。

年龄用 Kafka 记录毫秒时标减采样微秒，非 ACK 时间。A 的历史业务流 15152–15157 和 26952 全部是第二次投递。对应 07:00:49.663870 和 07:03:38.205630 UTC 附近 wh_b326… 消费者出现 local pull deadline，accepted 分别 8 和 20，pending 均 0。reliable_message.py:77–128 在截止后仅接管已排队且仍在额度内的消息，再退订。需追踪迟到响应和退订竞态，尚不能证明哪个响应在何处丢失。1 秒只用于筛查，逐笔见 out/*slow.tsv。不能将缺少 60 秒聚集当作时效通过。

### 故障和退出

B 顺序为 G2、可靠 Collector、Sink、Kafka、TDengine。A 为 EE、Storage、G2、Sink、TDengine。G2 重启后经仿真 RPC 停止旧模型、重启并重设模式。两窗健康 Sink 停机 3.243 / 1.817 秒，退出 0。A 后段实时采集器日志有 ADS 1861，退出码 0，未核清全部半帧和订阅回收。A 的 EE 与 Storage 独立停机 0.929 / 0.784 秒，重启后有消费。见 shutdown.tsv。B 的首代与第二代 EM 已分开核末序。

B Kafka 重启后部分分区一度老化，约 59 秒后八个末端年龄均低于 0.16 秒，三路 pending 为 0，EE 部分分区仍有积压。随后 TDengine 重启时 STMT2 在 execute 后收到 0xE002，Storage 的分区 3 提交停在 61827，末次 lag 4498。A 单独重启数据库也见未决执行，分区 3 停在 55187，末次 lag 8905，其他分区仍推进。A 的 PV 查询另有 FAILED_PRECONDITION。证据见 ar8155044678/storage.stream、ar8110b24754/storage.restart 和两窗 PREFIX。tdengine_backend.py:699–735 的异常转换与 wide_ingestion.py:232–259 的隔离保护了未知写，尚不能证明实际写入或恢复。未手工越过阻断。A 脚本循环变量已指向 Kafka，错误打印 KAFKA_UNRECOVERED，实际无 Kafka FAULT，该标签作废。

补充项目从新库验证 A 的 Kafka 故障。首次停止 Kafka 后 47.796 秒出现恢复观察，三路 pending 为 7 / 7 / 21，后续 0 / 9 / 23，未证明完全排空。再次停 Kafka，存在原生确认在途时 docker stop -t 30 停 Sink。30.340 秒后 137，OOMKilled=false。重启后 realtime 与 reliable 均报 previous I/O not released。末次 Kafka 组 lag 均 0 而数据年龄约 129.77 秒，三路积压 9176 / 9190 / 9162。不能把组追平当成恢复。runtime.py:395–425 单个 SHUTDOWN 等待可达 30 秒，还需 join 和后续角色清理，realtime_adapters.py:449–465 等待原生确认，ownership.py:237 拒绝旧责任未解除的实例。应在原预算内协调停机顺序、未决结果追踪及受控恢复，禁止通过清锁、盲重试或延长验收时间掩盖失败。缺少强杀时的逐线程栈，未锁定唯一阻塞 Future。

## 控制、评价和应用

B 的并网点 GRID_SIM01 按脚本调用起点加 5 秒就近取 Kafka 实功，1500、2250、1200 kW 对应 3768.124、1193.182、1147.086 kW，延长 1500 时约 1320.913 kW。详见 Bcontrol.tsv。目标有效期、分配限幅、风况及实际授权生效时刻影响可达性，不能用脚本调用起点独立判定精度或 5 秒达标。普通 AGC 三机各 4 个 CONFIRMED 反馈，operation_id 为空。Bfeedback.tsv 给出 command_id、真实反馈值及时标。raw/supply 显示原配置只启用 AGC 且无试验计划，raw/negativeB 记录越权和 AVC 未配置拒绝。未强建试验身份，没有正式试验、AVC 成功或未知命令丢回执的闭环证明。

首轮实时查询覆盖移动，第二代 EM 曾显示 25 个跨页缺号。停控排空后，QueryControl 500 条分页与独立 TDengine 遍历均为 4081、98168、24 条，分别对应两代 EM 与 Commander。raw/bizB 汇总发端 final、逐序 stored 及 FULLSEQ，合计 102273，缺号、重复及错误 evidence_id 均为 0。不能将这一结果推广到跨用户、过期游标、重复与冲突回执。两代 EM 的日志跟随有时间重叠，按实例及序号归并。

EE 原库 schema 3。raw/B 中 SCHEMA、RESULT、ONLINE、TICK、OPDB 记录查询、事件 JSON、算法、依据、配置、微秒时标、样本及操作。B 首组三机按 Modbus / ADS / IEC104 顺序为 221 / 221 / 220 点。独立从 Kafka 提取事件前 1 秒至结束的实功，左界按前值保持，按事件方向计算首次超过 1000 W 的时间，三个事件均在起点越带，延迟代理 0 s，与在线和重算值相符。该核算复用了事件方向和边界，未独立重建事件检出。未复现 6.8 秒原条件，不能把单指标合格推广为并网点稳定跟踪。A 正常窗检查点推进，在线结果为空，不能单凭空结果判定消费失败。

执行试算、重算、删除、边界、重复、取消和队列操作。按 OPDB 去重快照，B 完成 15、取消 17、部分成功 1，A 完成 3、取消 14、失败 10，含历史时标不连续及质量或边界不足。不可用 HTTP 202 代替操作完成。长重算期间每窗三组共 255 个按秒读库样本。B / A 最慢有效水位年龄 P99 为 25.573 / 1.092 s，最大 26.573 / 1.102 s，读库耗时最大 6.35 / 1.91 ms。排除无水位的 -1。相邻读数无法检测秒内停顿，且无直接写锁时长、持续新事件和无重算同负载对照。B 分区 lag 一度数百，未签在线隔离。真实迟到补证、跨代配置、长操作中断续跑、持续缺证五类输入及跨账期仍未完整覆盖。

两窗使用本轮生成的登录凭据、本地 TLS、真实 Chromium、Web Server 与后端。Admin 任务页能读出 tracking-sim、ee-main、tracking、evaluation_sim、三台设备及启用状态。页面提示缺少任务操作能力、授权或可信修订，尚不能判定是哪一项。未完成全候选编辑、发布、加载及启停。B 首次选到无事件 BESS，第二次选 ADS，实际进入全场、仿真实例、WTG_ADS_SIM、事件分析。显示 221 / 221，工作库与事件摘要未匹配，只能按当前测点对照。检查近一年、半年、月、周，未证明精确时段、分页导出、所有祖先回退和原始曲线。短日期显示省略年，跨年同日端点在下钻后显示相同月日时分秒，见 EvaluationPage.vue:323、462–463，建议显示年份避免误读。A 有任务无结果。两窗执行三项评价写 API、只读跨场和用户管理拒绝、注销后 401，Collector 页面与 CLI 状态和修订一致。未把 Mock 或页面 API 调用当成全部交互与撤权实证。

## 设计与生产代码复核

|整改|本次复核|剩余要求|
|---|---|---|
|AR72|历史三包按索引重算摘要，保留旧失败及每条原责任|未复核到所有脱敏前原件|
|AR73|Kafka 业务时限与原生确认分离，_await_confirmation 保留原生责任，单独重启后观察到恢复|无主与未知边界、所有迟返、重试及端点独立性未完整证明|
|AR74|未知端点暂停拉取，异常退出不自动解除旧责任|D 的强杀和重启失败仍阻断签发|
|AR75|独立线程事务与按批清理有定向测试|两窗真实最大间隔仍不合格，尚缺全槽与断电对齐|
|AR76|EE Kafka 首抛与清理异常并存，握手代次重建 positions。驱动执行后异常转入未知路径|两个现场隔离均须原件结算；不能把隔离等同自动恢复|
|AR77|execution.py 要求唯一匹配、试验字段成对及请求周期，history.py 拒绝多 dispatch 和身份冲突|普通控制已回读，正式试验未获供给|
|AR78|pyarrow 声明、CLI 参数实例、干净树结构复验|原工作区退役目录仍在，未删除用户文件|
|AR79|任务入口、分析层级与空结果有无头 Chromium 浏览器证据|缺全工作库发布、权限、历史操作和曲线对照|
|AR80|采集与 Sink 逐批日志生效，独立读回已核对，原缺证 10 项 Docker 节点通过|缺全部故障窗口连续序号和终态证明|

按系统设计 §15 从 18 份文档（含模板）、Proto、生成 OpenAPI 提取正文、表格、RPC 与 92 个 HTTP 操作，见 raw/denominator.tsv。历史 2716 行反查中，2539 行原文定位，另 177 行按 AR78 的当前行重新取原文，HTTP 方法及规范化路径对照。raw/reverse.tsv 保留旧要求及当前内容，包含 32 命令、69 菜单、74 HTTP 及两项其他差异。历史快照只作反查。尚未逐一完成人工全文语义核读、全部 60 文件逐行审计、每个引用的历史原件复演、UC/SC 分支至 nodeid 的双向断言证明和 177 行全部权限与行为复验。不能据机械读取、命名或命中率宣告设计符合。

## 环境、资源与采证偏差

主机 MemTotal 7712412 KiB，Swap 2097152 KiB。B / A / 补测共 230 / 224 / 67 次主机采样，最低可用 2623568 KiB，按总量减可用计峰值约 4.85 GiB，Swap 采样峰值 1065956 KiB。三项目工作集最高 Kafka 682.0 MiB、TDengine 660.1 MiB，保持 768 MiB 上限。CPU、节流、anon、PSI、pswp、磁盘及重启见项目 stats、peaks.tsv、resources.tsv 和 raw/monitor。采样期有换页，B 的 full avg10 最高 1.28。未见三个场景的 OOMKilled，137 与显式停机超时一致。D2 专用容器按测试主动 kill，单独计。采样间隙、内核日志覆盖和单进程 RSS 有限，不能排除泄漏。未执行 taosdump 及八类高资源专项。

独立采证脚本来自 AR71 包内 diag，并按本次需求修改。脚本和标准输入保存在 scripts 与各项目 inputs。B 用 plus_em、after_em、auto_em 对应启动和阶段逻辑，A 使用 plus.py、after、auto2，补测使用 diagnostic.py、short。启动脚本部分逻辑在窗口内补充，包内为最终留存版本。初次镜像清单模板缺 Labels，改用 images2。系统缺少 Chromium 和共享库，下载浏览器成功但安装命令在 FFmpeg 阶段超时。临时解包并核对三个系统包摘要后，重新启动隔离 Web 实例并在真实场景重跑，首次失败保留。A 的错误故障标签见 81-T。上述均为外部环境或独立脚本调整，无仓库修复提交。

初版命令记录器取时间时覆盖了返回值，commands.tsv 对受影响的早期行标记 UNKNOWN，并按原输出和后续重跑分别取证。项目子命令在 raw/A、raw/B、raw/D 中有时间、参数及返回码，部分临时只读检查、依赖安装及交互脚本变更没有逐条记录。测试脚本整体退出 0 不覆盖内部失败。包内原始日志已脱敏，未保留可用密钥、凭据文件、证书、完整在线数据库或可重新挂载的现场卷。

## 测试分母与收尾

按干净导出树收集的 3585 个 pytest nodeid 去重，3418 通过，167 未执行，最终无失败、错误或仍跳过的已选节点。未执行分布为 Storage 68、e2e 50、cross_module 47、core 1、EE 1。逐项范围见 nodes.tsv，包含外部环境、现场设备、离线工具及专项测试缺口。各轮重复节点不累加。Storage 首次 18 项跳过，私有挂载后通过。另三项离线恢复因 PID 1 挂载命名空间不可读跳过，在隔离的 PID、proc 和挂载环境重跑，15:48:32 三项通过。D2 专用端口 45933 的 28 项通过。真实 NATS 重启、EE 崩溃和消费组恢复用例的通过仅限相应用例。

模块首轮 R5 和 stage-b-adm 的 TDengine 夹具未显式限额，Docker 显示主机上限，分别观测到 716.2 和 187.6 MiB。发现后更新运行实例，在临时导出树 Compose 和专用启动包装中限制为 768 MiB，15:40:53 至 15:46:01 重跑 14 和 20 项均通过。见 raw/limits、monitor、monitor2、rerun_r5、rerun_admission。模块监测 209 个采样点，最低可用 2925004 KiB，已用 Swap 峰值 1067076 KiB。收尾 vmstat 的 oom_kill 为 0，磁盘可用 924 GiB。本轮项目容器、网络、卷、临时凭据和两个构建镜像已清理，原有其他项目资源保留，见 raw/purge 和 raw/cleanup。

工作区结构检查因已有目录返回 1，保留原目录。候选干净树结构、Ruff、格式、mypy、架构依赖、API 和 Proto 检查通过。另有 80 项台账及 CLI 相关测试通过。Web 类型、ESLint、Prettier、Vitest 75 文件 257 项及 Vite 构建通过，Playwright 真实及模拟路径各 1 项通过。见 raw/clean_*、workspace_structure、ledger、vue2、eslint2、prettier2、vitest2、build2、pwreal、pwmock。测试复跑始终使用同一候选产品代码。

## 整改次序

1. 先修复 81-03 和 81-04。保留执行未知时的写入隔离，补齐可审计的核实、结算和恢复路径。验证停机预算内退出、重启接管及积压清零，逐分区核对无丢失、无重复。
2. 同级处理 81-01 和 81-02。逐槽关联调度、读点、持久化与确认时间，复现拉取消费者超时与重投，按原点规模重跑两个独立窗口。
3. 对 81-05 做有无历史操作的对照，补齐 EE、控制、Admin 和权限的真实断言。取得合法许可、环境清单和独立审批后再验现场及正式试验。补齐设计双向映射后逐项更新遗留裁决，八类专项另排资源。
