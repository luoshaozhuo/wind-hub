# AR280 独立审查与短场复测

2026-12-28，北京时间。**不建议申请正式验收**。SYSTEM_GATE 与 RELEASE_GATE 均为 NOT_RUN。没有运行容量、压力、基准、长稳或 600 秒主场，没有替换既有审批与门禁判定。没有现场授权。

## 候选与边界

- 唯一分支 feat/system-implementation-20261218。起点 19f1a25a5aa06db642bd6bcf7b038b959ca998b7。完整提交、Tree、父提交见 [chain](AR280_independent_evidence/chain)。4724f63 冻结设计 14 路径，b703104 实现 141 路径，合计 9 A、139 M、7 D，见 paths.tsv。设计摘要复查通过，DCEMS 源码未变。AR270 实时调度、G1、Storage 夹具修正保留。
- 首轮、十机原场用 b703104。f3dbd2f 修复 Web，覆盖 webgroup、webfast、浏览器、离线项目及第一批模块测试。089f9e5 仅修复陈旧测试，覆盖 final、真实三协议、CTRL 和缺一台使能的十机反例。a052f3e 修复 EM 分配，覆盖 bound 和两个独立复验项目。提交之前的 before / after 等为相应工作树，不视为新的冻结 SHA。镜像以各场 images 为准，现场授权材料不入库。
- 起始远端 b703104。16:13:45 本机远端跟踪引用出现 update by push，16:16:40 ls-remote 读到 089f9e5。执行记录未调用推送，无法判定触发者，不改写远端。后续交付仅作本地提交。
- [证据目录](AR280_independent_evidence/) 的 runs.tsv 为命令、返回码、pytest 总秒数、解析节点数、日志摘要。attempts.tsv 为命令、节点、结果、XML 秒数，缺值用短横线。nodes.tsv 记录首末命令和结论、次数。按原 nodeid 去重，改名旧节点保留原失败。工具报错、前端和独立脚本不混入 pytest。首轮显式命令只有组时长。shellerror 和 promote1 是包装脚本的函数导出与非零返回处理错误，已纠正，不是产品结论。
- Windows 与现场环境不在此次验证内。Linux Python 3.12.16。复现先设 PYTHONPATH=src:.，运行 python scripts/dev.py test impact --base 19f1a25a5aa06db642bd6bcf7b038b959ca998b7、test fast --jobs 3。先看清单，integration 按 protocol、manual、station、sink-offline-exit 分组加 --affected --base 同一基线 --jobs 3。ten-device 混入容量节点，按 attempts.tsv 的 tenlocal 仅运行九个非容量项。未运行聚合入口。test failed 三次对直接 pytest 无匹配，均另行精确复测。
- 变更文件显式 Ruff 和格式首轮命中排除的生成桩，遵循项目排除规则重检通过。RPC 生成核验、mypy src 602 文件、前端类型、ESLint、Prettier、构建、指定四文件 Vitest 16 项通过。真实 HTTPS 浏览器 1 项覆盖登录、导航和偏好。生产门禁未运行。

## 反例与处置

1. Web 试验详情被放入独立读取路径，external 等待时 State 缺少 cancelled。撤权复核测试超时。删除该路径的错误分类，保留锁与撤权复核。可运行 python -m pytest tests/contracts/test_web_preferences.py::test_remote_read_rechecks_revocation。原反例和后续 30 项通过。
2. 两项跨模块测试仍断言已删除的反馈窗口、导入已删除模块。改按协议终态和缺失单条 DG 事实检验，保留缺证反例。原 test_feedback_read_failure_is_local_to_one_command 由 test_missing_model_observation_is_local_to_one_command 接替。另有 nats-py 2.16 与锁定 2.17 差异造成晚 PONG 失败，校验锁文件后使用 2.17 wheel。三项 Redis 首跳过，补二进制缺 liblzf，补库后三项通过。独立真实 NATS 和 Redis 服务四项通过。
3. 十机只使能前九台时，旧版分配仍包含 WTG_SIM10，安全复核拒绝整批，预热和主窗均零命令。分配流共 6550 个设备轴条目，日志 DENOM 0。随后显式关闭第十台两轴也不恢复。最小反例 python -m pytest tests/energy_manager/test_p0_regressions.py -k 'joint_cycle and disabled'。修复前未使能 P 仍分配 27，修复后分配前按轴排除并按实测扣除贡献，保留手动、未决隔离与发送前二次复核。未更改控制律、保护或验收条件。设备状态 participating 表示现场权限与调度策略，不能单独判断软件使能，须联查 allocations.reason 和实际请求。未模拟全部通信故障类型。

## 协议与业务

- 原十机预热 3 批 60 条，主窗 60 秒 30 批 600 条。单代次，无 UNKNOWN。每条用请求、命令、设备端口、事务、寄存器、浮点字节及接纳至完成间隔配对 FC16 和应答，另查模型。6000 个机组样本每个 75 点 GOOD。此场未订阅 EM 分配流，无法据发令推断所有内部分配。三机与十机审核摘要见 bindings.txt。模拟读回仅供调试核账。
- CTRL-07 真实两请求两回执同一步，最终一次模型写，17 条反馈。CTRL-08 暂停期间四个目标帧，接口超时，恢复后目标请求和回执均零，保留历史，核查 1054 条步记录。partial.py 补充不同点、部分覆盖、离散队列与跨步，站点用例另验后继过期不复活。ADS、Modbus 实际 XMOD-TC-004 通过。gateway.jsonl 是旁路观测，多次后台提交和拒绝须按目标请求区分。
- Commander 旧反馈实现和窗口测试已撤，原结果轮询不再决定成功。写前授权、互斥、截止、幂等、原生收束仍须成立。core 94 项及进程测试覆盖故障、错配、迟到与强杀的部分组合，未证实每种协议所有切点。没有用 DG、同值遥测或 500 ms 命中率代替应答。
- 自动站五模式均为 REDIS，试验表为空。require_manual 需要 GRPC 来源、明确退自动、设备授权等条件，未切换来源冒充合法授权。已测人工操作回执、撤权、重启先停后启、试验恢复和订阅隔离。没有完成真实 EM 人工及试验、页面关闭重开、服务重启与换配置的组合实操。保留未验证。

## Sink 可靠责任与 EE

独立三机项目。离线前两次暂停 NATS。Kafka 中断、正常停机、离线重启、恢复、第二次中断和 SIGKILL 后重启均保留时间线 cold.txt（纳秒、JS 总数、非计时显式消费者积压）。退出码 0，16 份非空 bin 快照按头部绑定、长度、逐记录校验和复读。正常退出日志出现 1 条未确认、history loss unknown 及 Unclosed AIOKafkaProducer。worker_process.py 有交接时提前返回，跳过通常的 worker.stop，不能据此证明 Producer 正常关闭。可靠引擎仅在内存积压为空且允许回放时预读磁盘快照，观察窗中先有新积压，第二次强杀后两个平面均报 previous I/O not released。未清除 owner、重放未知项或操作 AR270 原 26440 项。不能把 730 的 replayed 计数当作旧快照恢复。

|JS 源序号 × 出口分层|项数|结论|
|---|---:|---|
|ACK 且 Kafka 唯一命中|12884|Kafka 载荷 SHA、record_id、位置与 Storage 元数据相符，TDengine 设备、层、微秒键逐项相符|
|ACK 且无 Kafka，首停 UNSENT|2732|快照存在，仅为可恢复候选，需先证明绑定和释放条件|
|ACK 且无 Kafka，首停 UNCONFIRMED|1|GRID_SIM01，序号 4238，未决，不擅自投递|
|ACK 且无 Kafka，未见首停快照|8485|未证明持久交接，需查强杀前内存与后续代次|
|未见 ACK 也无 Kafka|8264|与停场 JS 积压一致，保留来源责任|

合计 16183 个源批次，32366 项。目标未命中 19482，重复 0。未证明永久损失数量、所有物理列值相等或实时旧值在各重启切点均未复用。日志中 AckSync 成立仅表明来源已确认。旧 owner 与强杀责任处置超出授权。

EE 旧 Kafka 消费入口、ingest 和原容量测试已删除。storage_scan、history、ledger、queries、response 等覆盖无事件与缺数、跨窗、多阶跃、迟到及重算。kafka_delivery_id 仍用于解析存储绑定，未见 EE 运行时 Kafka 消费者。未引用旧容量成绩。离线场三任务运行中返回空事件，历史复算两次在上下文发现 14 秒间隙，不能证明零事件。缺使能场遇到 Storage 身份空间预留保护，复算 RPC 失败，另一次 IEC104 补采也止于 Storage 就绪前。独立临时文件系统复验保留 5% 安全预留规则，九机参与场历史仍出现 4.5 秒间隙，超过 300 ms。真实浏览器后端没有接到这些调试场的事件库。EvaluationTrace.vue 前后 30000 ms 和 markArea 已查，未取得真实统计至窗口、事件、原始曲线、结果下钻截图，不判通过。

## AR270 旧问题与新口径

A 在 UTC 04:20:36.811 附近三个机组 skipped=0，唤醒延迟 0.469–0.511 ms。G2 侧三路事务 0x3481 功能码 04 请求与响应分别间隔约 99.2–99.4 ms，单轮总读取 121.759、124.065、124.118 ms。均超出 100 ms 采集槽，整槽各 75 点未采。已定位到读取阶段，底层同步迟延具体诱因未定。ar270.tsv 仅保留时间、端口和协议头，不据历史行数填补 GOOD。B 的 DIRECTION_CONFLICT 由 (target−old) × delta ≤ 0 触发，须结合真实有效基准与质量，未构造工况消除旧判。旧反馈超时不再是 Commander 成功条件，业务达到与仿真观测仍各自核算。旧场未决责任与门禁原判保留。

## 最终十机复验

a052f3e8d70d9cf5fee2832d8e5616312403848d，Tree 5c88915d640602b57aa56a9d8305481de36d9a6b。两套同一 EM 配置文件 SHA256 b8ee9b74fe11c78023d4bffe6bdb181ebf4e0cf3c55ed2d21e0a93b4b563a7ff。镜像 sha256:a7df6b548503011896e2f082b5de65c5dd4419840706fcc20fd4913f5898a750。各自独立启动，主窗各 60 秒，不拼接。

|场景|预热三批|主窗三十批|逐帧及质量|
|---|---|---|---|
|blocked，10 号机显式退出双轴|54 成功|540 成功|594 对全部匹配，10 号机零写入。6000 槽中 5992 全好，8 槽未采|
|healthy，十台使能|57 成功、1 UNKNOWN、2 未发送|600 成功|657 对在终态前匹配，另有一对迟到，6000 槽全好|

healthy 是运行目录名，不代表结论。WTG_SIM04 Q 第 4 号事务发送于 UTC 08:20:01.772234001，Commander 在 .778561 判 UNKNOWN，G2 侧 .792674141 发应答，晚 14.113 ms。DG 在步 237 应用，保留原终态。该设备 P 应答至 Q 发出之间约 431 ms，尚不能定位到单个内部调用。另两项为 WTG_SIM01 和 07 的 Q，在同批 P 后预算耗尽，BATCH_ABORTED_NOT_SENT，无对应写。未发现同身份重发，后续按新身份核对。保留 500 ms 原生写预算，不恢复旧反馈判据。

十机全投入场三个 EE 任务查询为 WAITING。复算首机尾部水位 1798446040811168，所需 1798446055000000，缺尾部。continuity.tsv 按时间集合对照，十机主窗源 6000 槽，Kafka business / protocol 截取时分别 2831 / 2830，TDengine 较早读取分别 2817 / 2815。取证时刻不同，不判差值永久丢失。不以完整控制回执推断下游评价完整。

## 复算说明

- 在证据目录运行 sha256sum -c SHA256SUMS 和 python verify.py，检查已公开的配对、时间、报文、责任统计与节点。partial.py 需要项目环境。完整受限工作目录作为参数传给 ledger.py、cold.py，单场目录给 ten.py、slots.py、allocate.py，frames 文件给 wire.py。仅在独立副本中再生成，避免覆盖归档。
- commands.tsv 依次为阶段、请求、命令、设备、点、值、接纳与终态时间、状态、结果、DG 执行、步、代次。paired.tsv 依次为命令、服务端与客户端口、地址、事务、单元功能地址数量、发收时间。allocation.tsv 按发布序号、快照、周期、配置、轴、设备、现场参与、分配原因、设定记录。分配节拍与发令节拍不同，未将每次分配都算成写入。quality.tsv 的 g 为 GOOD，n 为未采。
- offline/records 按批次、源序号、设备、纳秒、阶段、点数、等级、命中数排列。ack 按序号、等级、ACK 次数、目标次数排列。snapshot 按批次、设备、等级、状态、载荷摘要、该出口命中数排列。kafka 保留 Kafka 分区位置、摘要、记录标识和样本时间。

## IEC104 裁决与未决事项

最终 iproof 使用 a052f3e 的全新项目，实际摘要见 proof-images。iwire 因存储未就绪、iline 因取证脚本传入描述对象而未进入目标写，两次均保留。修正脚本取容器名并检查项目归属后，iproof 独立复现初次失败。iec104.tsv 中 C_SE_NC_1，CA=1、IOA=2001、选择和执行位正确，选择及执行均收到正 ACT_CON，执行应答约 12.68 ms，无 ACT_TERM。Commander 08:25:53.227909 UTC 报 WRITE_TIMEOUT、UNKNOWN、io_settled=false。三项服务端互操作测试确认当前行为。

tests/cross_module/prepare_control_world.py 对该设定点配置 select_execute 与 act_term，industrial_gateway 的 IEC104 server._command 只发 ACT_CON。Core 按点配置等待终止，结果不明符合保护要求。不能调低确认阶段以使断言通过。需要明确模拟服务端可依据何种已验证执行事实发终止，或另行批准只支持 ACT_CON 的设备配置及同址未结清规则。禁止拿排队、同值、HTTP 或 DG 旁证冒充协议终止。建议先解决此契约与 Sink 断点责任问题，再按原时间限制复核预热迟到、EE 上下文和真实人工操作。

## 节点结论

658 个原始 pytest ID 首次 649 通过、6 失败、3 跳过，末次 656 通过、2 失败。两个失败是 IEC104 与被替换且保留原判的旧反馈测试。替代节点已过。最终 SHA 单独定向集合 bound 626/626，不能解释为全部节点均在该 SHA 通过。另有独立模型脚本和前端结果。没有对所有 155 路径给出逐行无缺陷保证。没有覆盖所有真实单机故障、三协议全切点、业务手动控制及 EE 连续恢复，不可提交生产准入或宣布第六阶段完成。

本机受限包位于 ~/.local/share/wind-hub/AR280/AR280-private.tar.zst，权限 0600，458659596 字节，SHA256 为 51477c22ce59e087144f86c069a75a9189c7d9e9b9271c458bc204b28f03fdaf。已通过 zstd 完整性校验。排除厂商镜像。原始临时卷与未决现场保留，不作历史清理。运行 cold.py 等再生成脚本前，请把脚本复制到独立输出目录。公开复算直接使用 verify.py。
