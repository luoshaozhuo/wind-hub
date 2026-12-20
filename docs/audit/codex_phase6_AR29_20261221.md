# wind-hub 第六阶段 AR29 独立复测报告

执行日期 2026-12-20 至 2026-12-21（香港）。**不通过，不建议进入第七阶段或发布。** 主要依据为命令回查持全局锁、Sink 真实重投测试失败、唯一收集约束冲突、独立签署缺失以及多机和实栈资格不足。禁止把本报告当作合并批准。

## 1. 对象、依据及保管

- feat/system-implementation-20261218。被测与写入父基线均为 c6db3cb5578253714fc1d8182505b62577ad17e5，Tree c0b1aa8e019aef1993bffc40359b7d964a31dc70。main 及共同祖先 c9d68caadc9e10cd6f7cf89ff286603972f6179c。R4 被测 3b96cf4d190b2e47816b092852e006d0512365ec，审计 fd38df2d8a60dc330c8ffb5fdbb77e457f16a4b6。R4 审计后七提交、122 文件，+3490/-1913，11 份设计。完整历史，历史 SQLite blob 729ea51d06ab3d67c4deea145cad55e889149af6。R2/R3/R4 原清单在引用前复验通过。逐提交差异见 raw.zip 的 pre/history.diff、pre/version、pre/baseline.log 和 pre/R2、R3、R4 日志。审计自身 SHA 及 Tree 由远端回执列出。
- 使用独立 detached 工作树。wind-hub Python 3.12.16。env、锁文件、pip check、Ruff、格式、存根、mypy、Import Linter、RPC、结构、wheel 安装和导入通过。预检初次缺候选导入路径导致 Import Linter 找不到 web_server，mypy 报 typings/pyarrow.pyi:21。加入候选 src 与根目录，重新无增量检查 584 个文件通过。wheelbytes.log 比对 101 个变动源码或资源的源码、wheel 和安装后字节。仓库技能提到的 env --frontend 在该版不支持，前端直接按 package.json 检查。初次 npm 选中 Windows 路径，随后 Linux 安装遇到 ENOTEMPTY，保留异常记录，待进程结束后用 Linux Node 24 和全新 npm ci 重做。未改生产、设计、部署库、门禁或候选测试。隔离副本的测试适配未合入候选。
- 依据总体 v2.9 第5章、模板 v1.19 §2.3、跨模块 v2.24 第5章及各模块开发视图与 TC。仓内未定位单独的验收报告模板、符号体系或建模规范全文，沿用历史审计结构。未据此签署全部设计符合性。pre/design.tsv、pre/symbols.tsv、pre/imports.tsv 为检索定位，静态命中本身不构成验收。
- [审计资料](codex_phase6_AR29_20261221_evidence/) 以 sha256.txt 核验发布文件，index.tsv 按归档路径记录受控原件与脱敏副本的两个摘要。用 sha256sum -c sha256.txt 复核后，按 index.tsv 的 archive/member 提取原件副本。原始批次 /tmp/wind-hub-ar29.0Hni3Xdv，外部驱动和诊断 /tmp/ar29.7qmAP2EB，仅限本机有权限人员核验，临时目录有回收风险。日志中的绝对路径只描述执行时的环境。归档按需隐藏本机用户名、主机、地址、容器身份和凭据字段。原始文件不重写。两个独立回执不由归档哈希替代。
- commands.tsv 对应运行时间、标签、命令与输出，正式门禁合并 stdout/stderr。各模块原命令、cwd、日志和退出码在 formal.zip 各 bundle 中。JUnit 见 junit.zip，探针见 drivers.zip，故障注入与复跑见 diagnostic.zip、raw.zip，浏览器截图见 browser.zip。早期探测、手工检查和被打断的首次 npm 没有完整计时，不当作通过证据。驱动中的 D 与 E 在专项时指 pre，正式门禁环境见 tools/formenv。保护原件时未将历史环境配置、密钥、数据库、镜像或第三方二进制打包。

## 2. 两份台账与设计审查

输入 55 项 SHA256 为 34c60c973513f3aa84825f9d4b86a297dd5467180fc03144ceb2a568a70ba8fe，48 项为 6831ab834a333831b991d940660d607ff5fdcae94f6e31fee2a97aa7f42eaf7c。只读副本校验原始字节，前表处置 40/12/2/1。逐行核对候选和树，保留原列值及次序。两表双向主键差集、重复、空裁决、空证据均零。CLI-TC-06 在 findings 和 cli_tc 各保留一行。同一事实在责任表和追踪表交叉引用，不能作为两个独立签署。定位及下列事实的逐项剩余条件分别见 [55 行](codex_phase6_AR29_20261221_evidence/AR29_55.tsv) 与 [48 行](codex_phase6_AR29_20261221_evidence/AR29_checks.tsv)。

- 55 项中 1 通过、47 受限、5 失败、2 阻塞。失败 WS-06、WS-12、SINK-02、SINK-06、OTHER-04，阻塞 DEP-05/06。CFG-07 只认可进程内保证，1024 项淘汰和冷启动会重新执行，跨进程强幂等没有授予。旧探针的 HTTPException 字段及缺 pending 操作行分别在 confirmation、confirm 失败，适配后 confirmed 使用实际业务原因映射及两条 pending 操作记录，五种不匹配拒绝，两连接并发仅一成功。
- 48 项中 3 通过、26 受限、10 失败、8 阻塞、1 未执行。ARCH-01/09/13/15 失败，其余受限。DEC-01 通过，02/07 阻塞，03/05 失败，04/06 受限。EE 独立 TC-01～08 受限、09 阻塞，正式脚本仍登记八项缺口，只有 TC-05 未列缺口。两种口径分开。
- 560 个文件未发现即时导入环，7 条纯类型导入、7 条即时及 31 条延迟跨模块边。三次入口导入顺序检查成功。OpenAPI 摘要与 R4 同为 c421f13227567a57a8b7c026d5bb29ffa286bc5579e4bec965fe107d340f9a6a。部署、proto 和 SQL 路径直接差异为空。R4 与候选两次事件比较仅结果随机 ID 不同。配置策略持久层将限值、信号和评价约束委托给独立规则，SQL 引用查询与协议解码可以保留。计价千组有理数对照，20.0/20.1 秒、1 ms 重叠与相接对照见 extra4、window、rules。分析域的数值库延迟导入按计算职责评价。Web 对命令的归属 SQL、远端调度和结果核实仍位于 HTTP 入站，超出模板和 Web Server 设计第880行规定的边界。

## 3. 独立信任与门禁反例

单一执行端未获得独立预批、可验证的签署者、受控输出或第二信任渠道。四份评审 JSON 是不完整的拒绝记录，29 项中 0 项可信通过。见 formal/reviews/missing.tsv。未伪造正向 JUnit 或 attestation.json。两正式信任变量从未设置。第一摘要预期及实际均 MISSING，第二摘要预期 MISSING。15 模块全部写完后对 modules.json 原始字节计算的本地值为 c9494a701997440a705dbfe6e21a5d5c4fde0dc2634976a82e385a3211496557，仅标记 UNTRUSTED_DIAGNOSTIC。系统执行前后重算相符。四项状态与各模块日志回放一致。15 组 bundle 均核对，Storage 有一个失败阶段无回执。首次外部复核程序因此中断，第二次明确核对缺件、失败状态和计数冲突后继续，没有补造。见 readback.err、readback2.log、after.log。

- GATE-01 在独立负例目录对实际 pytest 输出进行协议级转换，局部控制 PASS。固定诊断索引时换绑、无关内容、跨项、调序、缺摘要、空输出和非零退出均被拒；明确失败仍为 FAIL。重算本地索引时无关命令、无关输出、缺显式计数字段可被接受。预批准命令是否切题不能由本地摘要自证。未将这组测试当作 Deployment 业务签署。
- GATE-02 真实 core 测试副本改变计数、节点名、日志、回执、命令、退出码或删件被拒。所有局部材料一起重写时阶段可接受。第二摘要缺失、错误、互换均拒绝。即使本地替换为裸清单后重算，也没有产生整体准入。见 pre/neg.log、stage.log、manifest.log。以上仅在隔离负例进程作用域内模拟摘要，未做受信审批的端到端验证。
- GATE-03 正式退出 1。scripts/ci_gate.py:249 在 Release 自动执行第二次全收集，与先行 collection 冲突。两份均为 3485，键和分类相同，6 个顺序位置不同，见 order.tsv。scripts/gate_nodes.py:57 的唯一性检查拒绝，原 nodes.tsv 为空。另在外部目录只复制首次收集和全部执行记录运行相同脚本，仍因真实失败返回 1，输出与独立核算 3485 项完全相同。正式目录没有删改。

## 4. 正式结果与首败

详见 modules.tsv、gates.tsv、invocations.tsv、issues.tsv、transitions.tsv、changes.tsv、mixed.tsv、414.tsv、omitted.tsv。raw_errors 包含环境阻塞的 pytest 错误，blocked_including_skips 包含跳过，列不可相加。脚本准入 7/15，独立完整准入 0/15。系统、发布退出码均为 1。系统跨模块 31/78、全链 2/50、安全 166/166，阻塞 47、48、0。Release 后端 3014/3054，失败 2、阻塞 38、未选 364，矩阵 17/17。性能 69/69 退出 0，有界可靠性 427/436 阻塞 9 退出 1。

完整执行并集有 3484 个软件节点，未知节点、软件未执行均零，另一个 ADS 现场节点未授权。独立最坏值为 3293 通过、84 失败、107 阻塞、1 硬件未执行，94 个节点有混合结果。R4→本轮有 3272 项保持通过，95 项保持阻塞，硬件 1 项保持未执行。新增 6 项均通过，无删除。15 项由失败转通过，84 项新增失败为 Storage 82、Sink 2，新增阻塞为 Storage 11、Commander 1。Release 仍漏原 414 项，无新增。316 个 reliability 中 284 通过、32 阻塞；其余 98 个中 19 通过、52 失败、26 阻塞、1 硬件未执行。其他批次不能补签 Release。

## 5. 问题、最小复现及关闭条件

|编号及级别|类别和复现|实际、影响及责任|
|---|---|---|
|AR29-01 P1|生产与架构，WS-06/12。重放 pre/cmdlock.py、cmdlock2.py，与 actual2.py 对照|runtime.py:406–418 在远端 GetServiceInfo 期间仍持有 routes.py:173 的全局锁。两个样例均阻塞会话至少500 ms，受控远端不可用后命令503、会话200。真实摘要的任务读取已能并发完成。Web 方应把归属查询、回执和远端编排下沉用例，锁外等待后复核授权、版本，并重验取消。|
|AR29-02 P1|测试，SINK-02/06。test_jetstream_dlq_real.py:180 跳过构造器|两项重投与丢确认在主测、适配器、Release 均失败，缺 _io。生产 reliable_runtime.py:102 有注入。仅隔离测试副本调用 ReliableDeliveryEngine 初始化，原断言 4/4。测试方审查 pre/fixture.diff 并正式冻结后整套复跑，不能推断生产 ACK 已错。|
|AR29-03 P1|环境，OTHER-04。参考 portchange.sh、launcher.diff|R4 端口49665首败的15项本轮正式全过。同栈五端口同时保留，100组均可在释放后重绑。审计端新建 TDengine 使用动态映射，重启对照10793变10796；宿主路径缺 taosdump。主测490/536，3失败、33错误、11跳过；适配器65/158，2失败、80错误、11跳过。固定端口及同源3.3.6.13工具后独立诊断536/536、158/158。测试方须预检工具及重启后端口稳定性，从新证据根复验。|
|AR29-04 P1|门禁，GATE-03。按委托单独收集，再执行 release --part all 和 gate_nodes.py|正式两次收集导致全量核账报错。请门禁维护方明确唯一生产者，保留对未知节点与混版拒绝，回归上述顺序。|
|AR29-05 P2|证据，Storage tests-0.xml|同一测试调用失败及 teardown 错误产生两个 testcase，声明536而实际537。_stage_nodes 拒绝，缺 tests-0.receipt.json。应显式归档失败阶段原始事件和缺件原因，维持失败裁决。|
|AR29-06 P1|环境，Commander audit/test_real_jetstream.py|主测托管 NATS 15秒未可达，228/229，跳过1项；适配器31/31。测试平台核实容器就绪、发布端口与连接时间线，重跑两阶段。|
|AR29-07 P1|环境与授权，GATE-01/02、DEC-07|受信回执均缺。项目负责人提供独立复核席及不可由执行端改写的记录，预批并验证全部29项、四份清单和两摘要后重新执行。|
|AR29-08 P1|功能，CLI-TC-06|tests/scripts/ci/test_module_tc_ledger.py:710 明列批量能力未实现。产品方按正式范围另行处理；现场访问另行授权。|
|AR29-09 P1|环境，ENV-01|首个正式镜像构建成功，审计工作树 umask 077 导致非 root 启动读取 windhub_entrypoint.py 失败。按同一 Git 归档644重建后 web2～web8 下载依赖超时。环境方恢复正式源，复验镜像、资源与重启。|
|AR29-10 P1|环境，P1-04、ENV-02/03|缺双管理机、受信双引擎与本批 DC-EMS 许可、独立配置和实栈清单。需环境方授权，分别验收双机、INT、D12、现场 ADS。|
|AR29-11 P2|环境与部署，DEP-01/02|本地首轮批量 docker inspect 返回非零，未确认具体消失的资源。更换为本轮镜像引用后新实例重跑成功。部署方应复核资源变化下预检拒绝和重新验证，不能盲重试。|

## 6. 专项与资格

固定用例 Kafka 单分区、幂等、acks=all、300×600×500，180000 行，四份样本，含排空 5269.25 行/秒，高于 2850。历史驱动重放 KafkaTimeoutError。64/128/256 在途对照分别 3590.30、4471.48、3359.93 行/秒。pre/diag*.log 记录请求耗时、排队和事件循环样本，broker_stats* 记录代理资源；未将客户端调用时间解释为端到端 ACK 延迟。Sink 生产 send_batch 九条逐字节一致。Storage 三轮各 600 秒，30×500×10 Hz，生产、持久、确认和提交各180000，9000万点，积压、冲突、未知为零。见 formal/storage_pytest-333、334、352.json。原始容量指标不覆盖完整门禁失败。

EE 无预置提交的新组恢复、两分区再平衡和进程硬退分开执行。hard.py 在 Ledger 6、Broker 5 时退出76，重启只处理剩余3条，最终9与两个PASS事件。assignment 是模拟。原12.5 Hz驱动末端空样本 StatisticsError 保留，80 ms入口与100 ms绑定不一致，不能归为生产算法失败。固定频率档位、每轮延迟见 load.tsv，原始数组在 raw.zip。并行负载未独占，不能签署容量上限。CLI Watch 默认及继承忽略信号的慢管道及显式恢复通过。疲劳基准0.064，指标、谱或同步0.128拒绝，失败无新增成功产物。pre/physical.log、jobs_final.log 为受控注入与正常导出对照。

Web 前端独立 Vitest 245/245，三套 Playwright 2/2、1/1、1/1，桌面移动真实浏览抽测；不代表全部图表、角色、取消与回滚均获验。离线依赖诊断镜像 TLS 代理下健康200、匿名401、登录200、OpenAPI 404，管理与业务SQL、CLI、计算入口和两次启动另见 tlsdiag、restartdiag。不得折算为正式镜像。Deployment 在一个引擎用两个独立实例确认安装后停止和显式启停。RuntimeError、SystemExit 注入逐主机记录 completed、unknown、blocked，再试409。缺少真实多机互斥凭据。DC-EMS 管理员授权流程见 third_party/dc-ems/README.md:24–34，未用现存栈或自行签发。现场硬件未操作。软件模拟、实栈与硬件均未获完整资格。

## 7. 移交

开发方处理命令回执职责、CLI 能力及门禁收集冲突。测试方提交夹具修正，按稳定端口、同版工具及就绪预检重新冻结和复测。环境方提供可信签署、正式镜像源、独立引擎和本批外部资源。仅清理经身份确认的本轮容器和镜像，不全局清理。原三个委托附件保留未跟踪状态。审计提交不修改候选、main 或业务资源，最终资格及合并由项目负责人裁决。
