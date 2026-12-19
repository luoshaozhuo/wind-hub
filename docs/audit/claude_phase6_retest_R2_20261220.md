# wind-hub 第六阶段 R2 独立复测

**不通过。暂不建议进入第七阶段，不具备生产资格。** 可复现的风险包括 EE 新消费组启动失败和分析结果归档完整性缺口。跨模块、真实多机及现场资格尚未闭合。未创建分支、PR、强推或合并。

## 冻结版本与证据

luoshaozhuo/wind-hub · feat/system-implementation-20261218

| 版本 | 源码 SHA | Tree |
| --- | --- | --- |
| main | c9d68caadc9e10cd6f7cf89ff286603972f6179c | 5bb912968af513a0473762bbc11543fb12e5d2f4 |
| 初验基准 | 0e96c1af0307feee3dc06744c7b8ebb40abe4b97 | d0a3a8e28312f3e6252be28e8b46c4cb0a8977bd |
| 初验审计 | 04e364fb9aef65fafbf49cd1f1a9c9423acb12de | 16721d535af31528e6fb504a494c832cade95e57 |
| R1 被测 | 23393276aff0afd60419d195151ddbd54b2fb455 | 60bd43e4f6af5bb5fb80e14689fd3e12d221b3aa |
| R1 审计 | be598198f8178bf8e9cd4a60ad3a829efe996987 | 4a82673d0203ff2f776f8c5e5ba7954355a2905a |
| 数值与复制 | 179757af001c222a8df3861555454a99926feb3c | 664f444c37fa72709e37b35be54bf548c90eae77 |
| 消息边界 | 11b006d659f79d8a3a2ad51e6c8862a2b5f7c654 | a531ca324f9f7b321190976e86ab5a1e117192cf |
| Web | e8e530b606ab7039808915aa5c951ecb9f2368d8 | d971c9210b7d59d93233a3ec47444edb0b8480f7 |
| R2 候选 | f29266361651ad37fa7c7314fcb8e1d505dead9f | 013622790c5925a86e29d1bdd218135c16505c70 |
| 适配器与部署夹具 | f7e8db3eea1510473a38c7b9e2848f23e4dfc316 | 6118701549d01e4dabddf2639a0ab12eece268ff |
| 最终被测 | bde274e1530a583e371effc633f8242418ba05cc | 27269e1542a1ab16663bd3ef1b575a1708cf354f |

最终轮命令起止 2026-12-19T22:44:46 至 2026-12-20T00:33:20，UTC+8。审计提交和远端回读单列于交付反馈。

[同名证据目录](./claude_phase6_retest_R2_20261220_evidence/) 下用 sha256sum -c sha256.txt 核验。commits.txt 和 logs.zip 记录逐提交文件与 Diff，drivers.zip 为独立脚本，browser.zip 为截图。junit.zip 为捕获的原始脱敏 XML，junit.tsv 逐套计数，issues.tsv 列出各轮失败、错误、阻塞及跳过的节点和原因。未提交工作库、身份文件、网络 Trace 或外部业务数据。门禁表退出码为所属外层命令退出码。标志 BLOCKED 的用例与普通断言失败分别计数。

## 最终轮正式门禁

| 执行项 | 退出码 | 选中 | 通过 | 失败 | 错误 | 阻塞 | 跳过 | 裁决 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| module-test[cli] | 1 | 84 | 84 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[cli] | 1 | 8 | 8 | 0 | 0 | 0 | 0 | PASS |
| module-test[collector] | 0 | 147 | 147 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[collector] | 0 | 14 | 14 | 0 | 0 | 0 | 0 | PASS |
| module-test[commander] | 0 | 229 | 229 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[commander] | 0 | 31 | 31 | 0 | 0 | 0 | 0 | PASS |
| module-test[configuration_service] | 0 | 106 | 106 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[configuration_service] | 0 | 1 | 1 | 0 | 0 | 0 | 0 | PASS |
| module-test[contracts] | 0 | 335 | 335 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[contracts] | 0 | 50 | 50 | 0 | 0 | 0 | 0 | PASS |
| module-test[core] | 0 | 579 | 579 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[core] | 0 | 79 | 79 | 0 | 0 | 0 | 0 | PASS |
| module-test[data_generator] | 0 | 257 | 257 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[data_generator] | 0 | 15 | 15 | 0 | 0 | 0 | 0 | PASS |
| module-test[energy_evaluator] | 1 | 16 | 15 | 1 | 0 | 0 | 0 | FAIL |
| module-adapter[energy_evaluator] | 1 | 1 | 0 | 1 | 0 | 0 | 0 | FAIL |
| module-test[energy_manager] | 0 | 161 | 161 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[energy_manager] | 0 | 19 | 19 | 0 | 0 | 0 | 0 | PASS |
| module-test[industrial_gateway] | 0 | 186 | 186 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[industrial_gateway] | 0 | 37 | 37 | 0 | 0 | 0 | 0 | PASS |
| module-test[sink_service] | 0 | 336 | 336 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[sink_service] | 0 | 20 | 20 | 0 | 0 | 0 | 0 | PASS |
| module-test[storage_service] | 0 | 536 | 536 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[storage_service] | 0 | 158 | 158 | 0 | 0 | 0 | 0 | PASS |
| cross-module-test | 1 | 78 | 31 | 0 | 0 | 47 | 0 | BLOCKED |
| full-chain-e2e | 1 | 50 | 2 | 0 | 0 | 48 | 0 | BLOCKED |
| system-safety | 1 | 166 | 166 | 0 | 0 | 0 | 0 | PASS |
| backend-full | 1 | 3036 | 2997 | 1 | 0 | 38 | 0 | FAIL |
| e2e-matrix-contract | 1 | 17 | 17 | 0 | 0 | 0 | 0 | PASS |

| 模块 | 设计 | 静态 | 测试 | 适配器 | 准入 |
| --- | --- | --- | --- | --- | --- |
| storage_service | PASS | PASS | PASS | PASS | YES |
| sink_service | PASS | PASS | PASS | PASS | YES |
| cli | BLOCKED | PASS | PASS | PASS | NO |
| commander | PASS | PASS | PASS | PASS | YES |
| energy_manager | PASS | PASS | PASS | PASS | YES |
| collector | PASS | PASS | PASS | PASS | YES |
| industrial_gateway | PASS | PASS | PASS | PASS | YES |
| data_generator | PASS | PASS | PASS | PASS | YES |
| contracts | PASS | PASS | PASS | PASS | YES |
| configuration_service | PASS | PASS | PASS | PASS | YES |
| energy_evaluator | BLOCKED | PASS | FAIL | FAIL | NO |
| core | PASS | PASS | PASS | PASS | YES |

## 最终轮独立测试

| 执行入口 | 退出码 | 选中 | 通过 | 失败 | 错误 | 阻塞 | 跳过 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| rerun/arch.xml | 0 | 5 | 5 | 0 | 0 | 0 | 0 |
| rerun/cross.xml | 0 | 2 | 2 | 0 | 0 | 0 | 0 |
| rerun/deploy.xml | 1 | 113 | 112 | 1 | 0 | 0 | 0 |
| rerun/deploy_again.xml | 0 | 113 | 113 | 0 | 0 | 0 | 0 |
| rerun/ee.xml | 1 | 16 | 15 | 1 | 0 | 0 | 0 |
| rerun/em.xml | 0 | 19 | 19 | 0 | 0 | 0 | 0 |
| rerun/k64.xml | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| rerun/pref.xml | 0 | 14 | 14 | 0 | 0 | 0 | 0 |
| rerun/unit.xml | 0 | 765 | 765 | 0 | 0 | 0 | 0 |
| rerun/watch1.xml | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| rerun/watch2.xml | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| rerun/watch3.xml | 0 | 1 | 1 | 0 | 0 | 0 | 0 |

## 范围与复现

首轮和 R1 是基准。首先 fetch，工作区干净，远端、HEAD 及指定 R2 Tree 一致。R1 校验清单验证通过后解出 drivers.zip。chain.log 对照委托逐次核验父节点、Tree 和清单，R2 净变更 84 文件，+10578 / −5526。完整差异和逐提交差异在 logs.zip。设计书、部署库及 ci_gate.py 未改。未将开发侧结果或历史清单计入复测。

第一个测试提交修改三处。停机容器新判据会提前拦下固定的 collector-realtime，导致指定 R2 的部署套件 112/113。Docker 上已有多个外部停机项目，未删除或启动。临时迁移种子中同步改写 Collector 主键及两个引用表，校验外键，保持真实 Docker、Configuration gRPC 和原异常断言。Configuration 的六种运行 DTO 测试原已连接真实 SQLite 和 gRPC，补充 real_service 标记。增加 EE 真实 Kafka 消费组回归，检查两次启动的 Broker 偏移、账本、批次峰值和两项 PASS 事件。未改生产、协议、正式设计、授权、部署库及准入阈值。

第二次冻结原因是 Storage 离线恢复夹具。f7e8db3ee 完成 12 组模块测试，Storage 正式测试 536 项、适配器 158 项均有 5 项失败，零跳过。专用 TDengine 加私有挂载解决了原有跳过，却暴露临时测试库只改模块地址、未更新基础设施绑定。seedtrial 初次尝试因缺少 volume 及已绑定端点禁止直接修改而失败。seed2 使用临时副本，通过启动保护和完整离线恢复两项。第一组调度在 Storage 结束后停止，不采集旧版 System 或 Release。外层进程退出码未写入 first-commands，Storage 结果见 first-refreeze.log、原始 GATE RESULT 和两份 XML。bde274e15 仅在临时库同一事务中取出两条绑定，更新 Kafka 及 TDengine 登记，再重建绑定并断言冲突为空。通过已有触发器同步端点，未关闭校验。随后重新安装、构建、执行全套门禁。

证据包的 candidate-commands、first-commands、final-commands 依次记录 Unix 起止秒、退出码、标签和执行命令，日志以标签命名。**目录 final/ 沿用 R1 驱动压缩包命名，属于 R2 初测及提交前调试**，其中 fixturecheck 是临时脚本编辑导致的收集错误，fixture2 为修复后调试，trial、trial2 是新测试提交前的两次诊断。frozen/ 对应 f7e8db3ee，rerun/ 才是最终被测 bde274e15。预跑容量诊断 64、256 超时，128 通过。初测 lock、install 退出 127 后改用本地 Poetry 模块，初次 lock 日志另存 lock0。独立探针不计为正式门禁。测试集之间有重叠，不能合计。

复现使用仓库根为当前目录，PYTHONPATH 包含 src 与仓库根，NODE_PATH 为 src/web_admin/node_modules。A 是独立临时目录，D 指向 A/rerun，O 指向工具缓存（run 记录执行包装，Poetry、Node、taosdump 需按机器位置配置）。D 的 master.sh 调度，retest.sh、schedule.sh、g2.sh 依次编排新环境与静态、容量与跨模块、模块与系统和发布。probes.sh 执行补充检查。build.sh 执行构建。单个探针按命令表运行。对照旧 EE 需先 git archive be598198f src/energy_evaluator tests/energy_evaluator 到 A/old。实际运行采用独立容器名称和受限回环地址，复现应在专用环境检查端口及资源归属。未使用现场硬件，未执行生产控制和额外长稳。

## 静态和收集

- **PASS_WITH_LIMITATIONS**。wind-hub Conda Python 3.12.16，dev.py env、poetry check --lock、pip check 均通过。以同一解释器创建独立 venv 后从锁文件 --all-extras 安装。两套环境均完成 Ruff、typings Ruff、格式（955 文件）、mypy --no-incremental src（480 文件）、26 个 import-linter 契约及 generate_rpc.py --check。完整收集 3467 项。独立 unit 765 项通过。frozen/ 的初次 trace 早于收集，trace2 在收集后成功。rerun/ 的 trace 在收集后一次完成。
- 八个依赖版本见 types_probe.log，生产主依赖导出见 production.log。类型声明覆盖已用子集，既有 sklearn 预测 dtype 和辅助类型导入精度风险未消除。八个科学包在 Web 镜像层安装。数据库完整性和外键见 db.tsv。design.tsv 的 4682 个条目包含章节和重复引用，rest.tsv 与 rpc.tsv 为定位索引，不能当作逐条语义通过。
- 仅对本次可核验的接口和行为签署专项结果。未完成对所有设计条款、硬件协议、业务故障组合及页面操作的完整证明。

## 缺陷和独立裁决

### P0-01　FAIL

架构 5/5。新增方法名检查只检查八个文件的九个属性名。运行时探针 runtime.py 取得 Timing、Event、Outcome、Action，均为本地对象。旧版与新版分别运行同一重启样例，compare.log 显示两个事件的字段仅随机 result_id 不同。连续窗口、历史回放和任务状态有专项用例，缺少结算跨月、金额、缺口和所有失败重启的逐字段等价证明。

首轮 23 文件的逐文件行号和导入扫描在 boundary.log。按职责分组如下。

|原文件|裁决|
|---|---|
|EE main.py、service.py|装配、注册、载入配置，允许|
|EE inbound/business.py、common.py、rpc.py|业务行解码与服务边界，允许|
|EE outbound/conditions.py、execution.py、history.py、ledger.py、queries.py|条件编译、执行订阅、历史与账本、查询投影可在适配层转换。ledger.py:99–140 的 Fact.detail 仍是 rpc.EventDetail|
|EE continuous.py、tracking.py、tasks.py|计算输出和状态已分离。新增 events.py 是本地数据类，plans.py 和 inbound/tasks.py 完成编译及回执转换|
|EE ingestion.py、replay.py|ingestion.py:161–162 和 replay.py:310 从已转换 Fact.detail.summary.window 读取消息时间，仍有适配结果回流。建议先用本地 Outcome 确定批次区间再转换|
|Web rpc.py、stream.py|动态导入及流式订阅为传输用途|
|Web history.py、monitor.py、observations.py、replicate.py|未恢复直接生成模块导入，复制另测|
|Web energy.py、policies.py|已改用投影。config_codec.py:295–339 还做审批启用状态判断、审核人和时标赋值及 SQL 写入，超出纯格式转换。应由审批服务决定状态与变更，转换器负责编码|

另外 core/infrastructure/runtime_config.py:136 的 runtime_kind 封装了 WhichOneof，但 Commander application/config_manager.py:33–42 和 Storage application/runtime_config.py:28–48 仍从 source.config 直接取生成的分支、任务、设备及点表并据此执行筛选和校验。建议在进入 application 前构造独立本地模型，覆盖别名和间接数据流。此处按委托的语义边界裁决，架构测试本身仍为 PASS。

### P1-01　PASS_WITH_LIMITATIONS

EM runtime_service 19/19，原场景和三次时标探针通过。800 kW 目标、500 kW 测量、reference 与 deadband_target 及未来、过期、坏质量检查见 named 和 timing1–3。未放宽时标判据。真实现场下发反馈未取得资格。

### P1-02　PASS_WITH_LIMITATIONS

偏好 14/14。Mock 与真实服务分别运行 mock、isolation、recovery 及真实 HTTPS 浏览器。覆盖合并、主题、语言、布局、非法类型及范围、CSRF、幂等、选场与清空、重启持久化和用户隔离。未完整核验全部布局、角色与跨场页面操作。

### P1-03　FAIL

jobs_final 对 14 种算法从冻结 dataset 经 HTTP 计划和作业、Arrow 子进程、结果库、Arrow 文件、XLSX 对照。中位数 63.5，1e250 触发失败且无成功文件。数据集预置到临时库，未连接实际场站。worker_check、calculations、numeric_boundaries 保留边界、超时取消和回收结果。material 原样通过，1e307 与 1e-307 的有限组合得到 0.064。inject.py 另测斜率 3、4、5，正负零、结果上溢和下溢均拒绝。未新增材料物理经验阈值。

**归档完整性缺陷**。129 个样本在 0 和 1000 kN·m 间交替，独立预期 64 个完整循环、损伤 0.064。测试在真实计算返回后单改指标或单改谱均被拒绝。将两者同时翻倍，返回 128 个循环、损伤 0.128，仍通过数据库、Arrow 和 XLSX 完整性检查并成功归档，最终独立断言失败。src/web_server/analysis.py:317–327 调用 compute.py:39–52，仅用返回谱复算展示值，缺少与冻结输入独立对账。此为受控错误输出注入，未观察到正常任务自动产生该错误。建议从冻结输入独立复核谱、循环计数和原始精度损伤。常量、分数循环、错位、缺材与所有曲线热图未全部完成逐点独立核算。

### P1-04　PASS_WITH_LIMITATIONS，双引擎 BLOCKED

最终轮部署回归首次 112/113，test_watch_slow_cli_process_interrupt_and_explicit_recovery 在 SIGINT 后实际退出 0，预期 130。原阈值独立重跑三次通过，deploy_again 整组 113/113。没有排除流结束与信号之间的竞争。infra、managed 对本机真实引擎验证基础设施、冲突、过期计划及两个独立 Redis 实例。初建 created/no，显式启动 running/always 且 PING，逐个停止 exited/no，ID 未变。没有重启共享 Docker。default 是唯一可用受信引擎，desktop-linux 为 Windows 管道。没有发起外部 SSH。

domain、owners、bind 在模拟登记和端点上验证三台主机含未选主机、伪造地址、重复登记与角色、无标签、重复 SERVICE_ID、停止态和错误归属、无快照及登记变化 503、过期数据隐藏摘要且不可管理。实测本地文件替换、内容变化和符号链接。模拟端点验证超时、错误引擎和不可核验地址拒绝，主机密钥严格检查仍开启。frozen/ 中 fault 首次因临时 Compose 文件已回收失败，fault2 重建独立输入，通过真实 module_action 分组与 SQLite 回执路径，模拟第二主机 RuntimeError 和 SystemExit。operation 读取依次得到 completed、unknown、blocked，未验证的重试 409，权限变化 403、异用户 404，循环主机依赖被拒。未模拟进程强杀。未实证远程文件漂移、两管理进程跨主机互斥、恢复时序和现场资源。service.py:807 的本机 flock 不足以证明跨机排他。

### P1-05　原用例 PASS，128 诊断 FAIL

独立发布器未启动 Storage。300 × 600 × 500，单分区、幂等、acks=all、默认 64 在途，180000 行全部确认，4 个样本 2000 点。计时 29.410299 秒，6120.30 行/秒，ACK P95/P99 4.876/6.411 ms。点数组预编码在分母之外。三档加探针的结果独立记录。64、256 全量通过，4985.693、4757.308 行/秒，ACK P95/P99 为 6.830/10.034、6.865/10.939 ms。128 在 167484 次 send 后出现 KafkaTimeoutError，调用数不能充当 ACK 数。最长等待 40.009 秒，wait_drain 1195539 次，单次最长 45.58 ms。事件循环最大延迟约 3.01 秒。19/20/19 次 JMX 采样中请求队列深度均为 0，Produce 排队 P99 最大 1 ms，峰值分别为 4/3/5 ms，未观测到 ISR 收缩或副本不足。128 数据另见 jmx128stats.log。前一个测试版本在 256 超时，不可相互补足。详见 broker、broker_stats、jmx、metrics 及 observed、isolated。客户端队列竞争有证据，不能单凭此排除宿主调度、探针开销和 Broker 瞬时压力。未调整超时或阈值。另跑真实跨模块 Kafka 与 TDengine 对账和 ISR 恢复 2/2。

### P1-06　PASS_WITH_LIMITATIONS

原 farmcheck 的两个来源均返回 201。farm.py 原有初始化错误，farmcopy 在成功分支引用未导入 digest，farmreverse 仍断言失败后摘要不变。三份原日志保留。forward 和 reverse 分别验证两种顺序，普通场 10 台、simulation 5 台全部重新编号并禁用。simulation 的两个共享出口保留，网关出口及 task_gateway 标识重新分配，扩展指向新场，依赖集合一致。HTTP 摘要、重试、旧摘要 409、外键和 SQLite 序列化后反序列化通过。只用临时工作库。正式导入接口、所有回滚及跨场授权组合尚未完整覆盖。

### 新增 P1-07　FAIL，EE 新消费组无法启动

在独立 Kafka 单分区写入五条业务记录，以原始生产 Consumer 启动全新组。未收到预期的偏移 5，抛出 NoOffsetForPartitionError，无法进入预定的重启恢复步骤。提交前两次预跑、冻结专项及正式模块与适配器均复现。见 tests/energy_evaluator/test_ingest.py::test_kafka_group_recovers_pending_window。infrastructure/adapters/inbound/kafka.py:28–38 使用 auto_offset_reset=none，分配回调在多次异步查询后才 seek。aiokafka fetcher.py:941–953 对没有位置和提交点的分区登记错误。需确认分配和拉取时序，保证本地检查点、Broker 保留区间和新组首位置完成校验后才拉取。不能自动跳到最新位置或清除历史提交。该错误直接阻止 EE 真实网络链验收。

**冷启动与恢复的对照**。frozen/ 的 warm 异步上下文写法有误，修正后的 warm2 对独立新栈先手动消费真实前五条记录，写入生产账本并提交组偏移 5。关闭后用生产 Consumer 恢复，只消费余下四条，峰值 3，账本与组均达 9，两条事件都是 PASS。未向失败的新组补写位置。

**TC-06 网络专项 PASS_WITH_LIMITATIONS**。netload.py 使用独立 Kafka 实例、30 个分区，预置每分区一条已消费和持久化的记录作为启动条件，计数不含这 30 条。30 台软件设备各 10 个业务点，10 Hz，单调时钟 600.237 秒。180000 行、180 万点，30 个分区的 Broker 和 Ledger 全部到 6001。生产消费者单批峰值 30（上限 32），发布完成数减已处理数的最大采样差 31 条，后者含 Broker 在途和未消费记录。生成 8970 个事件，观察窗结束至事务提交 P99 170.49 ms。未观测到丢行或批次超限，未测出最大容量。预热时有 Broker 选主及协调器重试，见原日志。另一次直接 Ingestion 试验 180000 行、8970 事件，P99 146.33 ms，墙钟相对单调时钟漂移 66.70 秒，使用起始 UTC 映射单调计时。两组均无页面和 Storage 查询。测试与其他门禁部分并行，不能作为独占主机性能承诺。

EE 九项定位见 final-ee_map.tsv。window.py 验证 20.0 秒不入选、20.1 秒入选，闰年二月交界、固定金额 1.23、无价金额空和无测量时能量指标为空。未完整验证所有规则的跨月去重和恢复。CLI_软件设计_v2_27.md §10.2.6 要求受限批量场景，src/cli/network_commands.py:69 仅提供单端点 tcp。CLI 测试 84、适配器 8 通过，正式 CLI-TC-06 仍 BLOCKED。未扩展网络探测能力。

## Web 及镜像

**Web PASS_WITH_LIMITATIONS**。e4a2236685a4faa95aba5f1c4cbf8dd1fc8e9444 已 fetch。npm ci、vue-tsc、check:api、format:check、lint、test、build、三套 Playwright 均通过。Vitest 74 文件 245 项，无夹具跳过。Playwright 默认 2、Mock 1、真实 HTTPS 1。并发采用仓库原值，未延长测试超时。就绪探针 /health/ready，生产 /openapi.json 关闭。32 条路径，桌面 4 个尺寸 × 2 个主题共 256 条宽度记录，16 条出现 canvas，移动 32 条访问，断网恢复另见 mobile。路由可达不能证明页面所有字段、图表、接口错误状态或授权操作已实现。

R1 的 18 个格式问题当前检查已消除。e8e530b60 包含实际接口和 Mock 分离改动。src/api/resource.ts 从生成类型约束路径，method 和泛型响应尚非逐路径强绑定。api/client.ts:69 起的 assertPreview 阻止非测试非 mock 的预览发包，mocks/preview.d.ts 为旧类型。部分模块仍导入预览类型。未发现所测真实登录和偏好请求回落预览，未覆盖所有旧入口。REST 路径索引不等于逐方法和 DTO 等价性。

最终轮原 build_candidate.py 一次通过。镜像 sha256:cbfebb9f3cbd29e1b23c282fd3d31d01ee5f1b5a35af3553cb24f97716c2f0df。官方 Web Dockerfile 联网安装在下载依赖阶段超时，退出 124，BLOCKED。临时 web-local.Dockerfile 只把 pip 来源切换为本地固定版 wheel，镜像 sha256:6ebcbda6150b7c1d8fb67a27647ef6479aa237bb7de2e2e15e39a62334e31e30。两镜像 revision 均为最终被测。实际 Web 容器两次启动就绪和 UI 返回 200，匿名项目 401，停止 0。

## 正式模块、系统与发布结论

**模块 FAIL，准入 10/12**。Configuration 106 项和 1 项真实 gRPC 适配器全部通过。Storage 536 和 158 全部通过。原模块跳过 113、适配器跳过 95 逐项转为 PASS。使用单独的私有 PID 与挂载命名空间，确保测试挂载与 /etc/hosts 不影响宿主，启用独立标记的 TDengine 宽表、重启及容量用例。正式 600 秒用例见 logs.zip 的 rerun/storage_module.json 和 storage_pytest-224.json。30 台设备 × 500 点 × 10 Hz，生产、确认、持久化、提交均为 180000 行，共 90000000 点，冲突、未知、缓冲为零。模块稳态写入 299.996 行/秒，适配器 300.000 行/秒。日志中 20 秒探针的 NOT_RUN 字段只描述该探针。未获得三出口证据。

EE 和 CLI 未准入。EE 16 项中 15 通过，新增 Kafka 测试失败，单独适配器也失败。CLI 独立门禁 84 和 8 全部通过，但设计覆盖未闭合。Common 随 Core 与各服务验证。正式枚举外的部署、Web Server 与 App 分开记录。正式 XML 回收前捕获了 23/24 份模块测试及适配器 XML，EM 适配器以 mod_energy_manager.log 中的 19/19 为准。reports/release 与 gate 两处 XML 是同一执行的副本。

**System FAIL**。跨模块 78 项中 31 通过，47 项保持 BLOCKED。完整 E2E 50 项中 2 通过，48 项保持 BLOCKED。安全 166 全部通过，原 18 个跳过逐项恢复。INT 和 D12 均 BLOCKED。未提供可验证的专用运行端点与身份、清单及场站授权，未从模板推断绑定，没有复用历史环境或把既有 dc-ems 当作测试系统。真实硬件 PLC 为 NOT_RUN。模拟协议、软件 ADS 与真实硬件资格分别处理。独立设备回执、未知控制结果不重发、完整试验回退、故障录波和三出口端到端仍不能签字。

**Release FAIL**。后端 3036 项，2997 通过，1 失败，38 阻塞，0 跳过，矩阵另一组 17/17。final-transitions.tsv 逐节点列出 R1 的全部 61 个跳过转为通过、38 个 INT 阻塞仍阻塞、两例停机归属参数改名和新增的架构检查。正式 Release 仅选 functional 且排除硬件等路径。新增 EE 消费组测试属于 reliability，在模块与适配器中执行，不能从 Release 统计中推断其通过。

**CLI Watch 失败**。tests/cli/deployment/test_rpc_commands.py:314–343 在真实管道背压时向子进程发送 SIGINT，Release 再次得到退出 0 而非 130，未能继续证明该次远端取消及手工恢复。src/cli/rpc_commands.py:179 只在捕获 KeyboardInterrupt 时显式返回 130。尚不能区分管道读取、RPC 正常结束和中断处理的竞争，不能单凭单项通过消除失败。建议采集信号到达、流结束、取消及进程退出的单调时序，保持超时、背压和退出断言。

### 剩余工作和权限边界

1. 先修复 EE 首次分配和损伤错误归档，消除业务层消息引用，补齐 CLI Watch 的退出和取消诊断。生产修复需要另行安排，本轮没有改动业务语义。
2. 补齐 EE 九项未闭合判据和 CLI-TC-06。Web 仍有预览专用接口，未证明所有页面都有业务后端。旧路由隔离与 Mock 成功不能保证全部真实交互、图表和权限。EM 的限定回归通过，真实控制及试验闭环尚缺证据。
3. 提供两台受信且明确授权的引擎、隔离 INT/D12 及现场授权后，验证跨机排他、只读文件、失联和恢复、全量反馈及无重复控制。受测范围内未见授权失效导致的跨场写入，未排除全部越权、数据丢失、重复下发、错反馈或跨库污染。
4. 复跑官方 Web 镜像联网构建及同一冻结版本的全部正式门禁。当前所有未解决项继续阻止放行。只回收本轮资源，cleanup.log 记录按源标签和镜像 ID 核对后的清理。既有服务未停止，无全局清理。

|决策|结果|
|---|---|
|正式设计、部署库和生产语义保持不变|PASS|
|Python 环境、锁、RPC 生成、数据库完整性、测试结构与收集|PASS|
|设计全量追踪、真实多机、INT、D12|BLOCKED|
|模块、System、Release|FAIL|
|进入第七阶段、生产发布建议|均为 NO|
|创建 PR、合并、强推|均为 NO|

最终合并判断留给 ChatGPT。
