# wind-hub 第六阶段 AR09 独立审查与 R3 复测

2026-12-20 · luoshaozhuo/wind-hub · feat/system-implementation-20261218

**本轮不通过。** 15 模块中 9 个门禁 YES，6 个 NO。系统和 Release 均退出 1。独立审查还发现已获脚本准入的 Configuration 存在职责混杂。不能据此进入下一阶段、合并或发布。最终资格留待 ChatGPT 裁决。

## 冻结、范围及证据

|版本|提交|Tree|
|---|---|---|
|main 及共同祖先|c9d68caadc9e10cd6f7cf89ff286603972f6179c|5bb912968af513a0473762bbc11543fb12e5d2f4|
|R2 被测|bde274e1530a583e371effc633f8242418ba05cc|27269e1542a1ab16663bd3ef1b575a1708cf354f|
|R2 审计|dd0d64a7874635255dc8ddbeed0198cdc7c9774a|37c5dd00f18285bdb2108bc0631c03320314e132|
|AR00|e3a1073c43e192c14a86049a7a8b2302643b86e7|fe09e4fd6991327f292fa0df9f52369c4e88b1ad|
|原候选和最终被测|cb2ca46e71658b6bf22f732d9ceeaa3b615e1f23|e6c8ae32b506a4aac6264109f2c9a390dda13d5c|

审计提交独立于被测提交。其 SHA 和 Tree 由交付回执给出，可用 git log -1 --format="%H %T" -- 本报告路径核对。写回自身哈希会改变提交。无测试树变更，未重冻。远端两分支首尾核验见 chain.log 和 cleanup.log。非浅仓库。R2 同名报告、原驱动和失败节点对照前已重算清单。历史 e4a2236685a4faa95aba5f1c4cbf8dd1fc8e9444 的 deploy/windhub_configuration.sqlite3 取 Git 对象 729ea51d06ab3d67c4deea145cad55e889149af6，未替换工作库。

R2 审计至候选 211 文件 +3626/-2490。AR00 先动 CLI 中断、EE Kafka、Web 计算和 rainflow 类型。AR01 至 AR07 七次提交相对 AR00 共 208 文件 +3512/-2461。commits.txt、chain.log、drivers.zip 中的 ar00.diff 和 ar.diff 给出逐提交、移动和增量。旧 boundary.py 直接读取已移走的 continuous.py 失败，mapped.py 按 Git 改名重查 23 项。未借历史运行结果填补新结果。

同名 _evidence 目录中，results 逐行给出起止 Unix 秒、退出码、标识和命令，标识对应 logs.zip 根目录同名 .log。drivers.zip 存外部探针及包装脚本，原始驱动与探索用脚本以 results 调用为准。junit.zip 保留临时 reports 和正式 release 两套 XML，重复副本不重复计数。account.tsv 按阶段列出选择、通过、失败、错误、阻塞、跳过、取消选择和外层退出码。issues.tsv 保留原始 JUnit error/failure，带 BLOCKED 的 setup 错误在统计时单列。selection.tsv 关联 3471 个节点和标记，transitions.tsv 逐阶段对照 R2。browser.zip 为合成数据截图。三个模块的 review.json 和 14 个原件位于 logs.zip 对应子目录，verification.log 复验版本、路径、摘要及汇总。sha256.txt 覆盖交付证据文件。

## 环境与候选

wind-hub Conda、Python 3.12.16，先运行 dev.py env。environment、lock、dependencies、freshinstall、extras_*、pipcheck、ruff、format、mypy、typings、imports、rpc、structure、collect、arch 日志均可追溯。架构测试 9/9。独立 wheel 安装后 -I 检查两份 SQL 建表 16/15、89 路由、CLI 和计算导入通过，见 packaged。npm ci、check:api、类型、Lint、格式、Vitest 245/245 和生产构建通过。默认、Mock、真实 Playwright 分别 2/2、1/1、1/1，无报告跳过。未把四条路径扩大为全业务通过。

INT 构建前三次外层 240 秒超时。未改 deploy/Dockerfile 的 intfull 随后成功，fullintimage 记录实际 ID 和源码标签。正式 Web 构建 official 超时，webfull、webfull2、webfull3 均在 files.pythonhosted.org 下载超时。fullwebimage 只有空行，tlsfull、containerfull 因无镜像失败。**环境阻塞**，建议为正式构建提供稳定的制品源并原样重跑。补充路径 intlocal、wheelimage、boundweb 使用本地 wheels，最后一组以正式业务镜像为基础，见 boundimage、boundtls、boundcontainer。只读容器内实际读取 DDL、执行建表、加载计算模块、CLI 退出 0，验证本机临时证书的 TLS 代理转发就绪 200、匿名 401、OpenAPI 404、登录和授权项目 200，停机退出 0。TLS 在代理终止。未证明正式 Web 镜像可发布。

## 15 模块追溯

下表按设计第 5 章开发视图行号定位，Common 取第 4 章，Web App 取页面验收条款。入口相对 src。每行的原始日志为 mod_模块名.log，样例节点见同名 XML 或前端日志。两组计数分别为主测和适配器通过/选择，互有重叠。design.tsv 是 4683 行条款索引，含未定位项，自动匹配只作检索。rest.tsv、rpc.tsv、db.tsv 分别定位 HTTP、RPC 与数据库。脚本 YES 只表明既定选择通过。

|模块|需求与设计行|入口|主测及适配器|样例节点|门禁及独立结论|
|---|---|---|---|---|---|
|core|公共协议 1585|core/__init__.py|583/583、79/79|tests/core/architecture/test_core_layers.py::test_application_does_not_own_config_domain_model|YES · 脚本范围通过|
|configuration_service|变更与准入 1199|configuration_service/offline.py|106/106、1/1|tests/configuration_service/resources/test_b8_ownership_and_restore_safety.py::test_check_db_accepts_shipped_seed_and_rejects_tampered|YES · 职责不合规|
|collector|采集计划 1926|collector/main.py|147/147、14/14|tests/collector/acquisition/test_acquisition_runtime.py::test_active_read_falls_back_to_serial_read_one|YES · 实机未验|
|commander|命令与恢复 1939|commander/main.py|229/229、31/31|tests/commander/admission/test_ads_control_authorization.py::test_ads_missing_gateway_allowlist_fails_before_admission|YES · 组装投影通过，现场未验|
|sink_service|可靠写入 2209|sink_service/main.py|336/336、20/20|tests/sink_service/delivery/test_capacity_audit_shutdown.py::test_caller_cancel_does_not_ack_or_close_unsettled_work|YES · send_batch 小样本通过|
|storage_service|位置及容量 984|storage_service/main.py|536/536、157/158|tests/storage_service/ingestion/test_backend_multitable_real.py::test_concurrent_connections_never_share_cached_statement|NO · 发布器超时|
|industrial_gateway|网关状态机 1550|industrial_gateway/main.py|186/186、37/37|tests/industrial_gateway/ads/test_ads_server_interop.py::test_ads_independent_process_wire_and_reconnect|YES · 实机未验|
|data_generator|时槽仿真 1683|data_generator/main.py|257/257、15/15|tests/data_generator/control/test_gateway_writer_token.py::test_authenticated_gateway_lease_and_update|YES · 软件样本通过|
|energy_manager|控制与回退 2060|energy_manager/main.py|161/161、19/19|tests/energy_manager/test_allocation_algorithms.py::test_algorithm_failure_yields_no_valid_candidate|YES · 实际闭环未验|
|energy_evaluator|结算与恢复 810|energy_evaluator/main.py|16/16、1/1|tests/energy_evaluator/test_common.py::test_process_common|NO · 覆盖台账阻塞|
|cli|Watch 与探测 1815|cli/main.py|84/84、8/8|tests/cli/deployment/test_b8_deployment_preflight.py::test_compose_duplicate_service_ids_rejected_even_for_partial_selection|NO · TC-06 未实现完整|
|contracts|Common 契约 445|contracts/common.proto|335/335、50/50|tests/contracts/test_common_self_diagnosis.py::test_collector_self_diagnosis_observes_broker_without_device_lookup|YES · 生成和矩阵通过|
|deployment|部署互斥 968|deployment/service.py|113/113、8/8|tests/cli/deployment/test_b8_deployment_preflight.py::test_compose_duplicate_service_ids_rejected_even_for_partial_selection|NO · 双机阻塞|
|web_server|授权与归档 870|web_server/bootstrap.py|14/14、1/1|tests/contracts/test_web_preferences.py::test_display_preference[settings0]|NO · 架构不合规，正式镜像阻塞|
|web_admin|工作流与图表 4083|web_admin/src/main.ts|245/245、4/4|tests/e2e/web/mock.spec.ts:3|NO · 角色和图表覆盖不足|

## 架构裁决及最小复核路径

依据总体逻辑架构 5.1～5.6（408～484 行）、软件设计模板 2.3（493 行起）、跨模块测试设计 739 行。对照 imports.tsv、archscan、mapped、projection、runtime、compare 和 negatives。以下路径从 src 起算。

|编号|判断|复核依据|
|---|---|---|
|ARCH-01 分层|不通过|Web、Configuration 和 EE 规则位置见下。静态准入不能识别函数内部的决策归属。|
|ARCH-02 跨模块|抽查符合|516 个非生成 Python 文件，3 条立即、29 条延迟跨模块边。启动分派、configuration_service.offline、deployment.service 和 history.py 117/254 调用公开出口。未见直接导入其他模块私有实现的证据。|
|ARCH-03 协议对象|限定通过|projection.py、runtime.py 检查真实响应投影和 EE 传递对象。六条 TYPE_CHECKING 导入未记为执行依赖。未覆盖全部动态分支。|
|ARCH-04 领域技术依赖|不通过|web_server/domain/services/compute.py 282～298 在脚本入口处理 PyArrow 和标准流。扫描的 runtime 在此受 __main__ 限制，只在子进程执行。将传输编解码移至 worker，纯数值计算可保留。|
|ARCH-05 应用适配器|静态范围符合|imports.tsv 未出现应用层直接导入 infrastructure 的 app-edge。运行期所有注入路径未穷尽。|
|ARCH-06 环|限定通过|archscan.py 立即导入图拓扑排序通过。延迟、动态调用、子进程和类型边分别核查，不能据此排除全部条件环。|
|ARCH-07 公共接口|限定通过|AR00 和候选排序 OpenAPI SHA256 同为 c421f13227567a57a8b7c026d5bb29ffa286bc5579e4bec965fe107d340f9a6a。src/contracts 和 proto 未变，两份 SQL 100% 移动。结构一致未涵盖所有错误语义。|
|ARCH-08 源码责任|不通过|入口已移动，旧探针须按改名映射。Web 入站、配置写入、计费和部署职责仍需拆分。|
|ARCH-09 准入覆盖|不通过|review_negative.py 复现摘要可信度缺口，Release 漏选可靠性用例，设计账本仍有缺项。|
|ARCH-10 行为等价|未闭合|同输入两条评价事件仅 result_id 不同，保留原值及关联顺序。未完成全量控制时序、金额、故障恢复及跨系统对账。|

**架构整改建议**

- Web 的 infrastructure/adapters/inbound/project.py 76～105 把可写表和 SQL 修改放在一起，identity.py 185～238 决定角色、范围和撤权，monitor.py 274～411 处理告警状态与数据库，runtime.py 392 起复核命令、写 pending、发 RPC 并绑定回执。沿命令路径可见远端调用在本地写入后执行，需要补齐远端失败后核对用例。routes.py 147、182、196 与 bootstrap.py 的全局锁和审计应明确临界区及取消时的事务边界。保留表单、身份提取、HTTP 映射和技术互斥，把业务授权和工作流移入用例，SQL 下沉到持久化。未用锁的存在推断已发生死锁。
- configuration_service/infrastructure/persistence/mutations.py 33～103、domain_policy.py 74～198 同时解析协议、读取 SQL、判定信号用途和跨资源约束。字段解码和仓储查询可以保留，领域校验应接收本地值，避免离线编辑与在线修改分叉。
- energy_evaluator/infrastructure/adapters/inbound/plans.py 35～112 对阈值、账期、分段电价作业务解释。配置提取、单位和格式转换可留在入口，分段和结算边界应由领域规则复用。
- deployment/service.py 57、149、260、514～527 仍涉及 subprocess、锁和配置 RPC。公共 facade 及其向 application/use_cases/lifecycle 的委派可保留。建议引擎和配置访问通过端口注入，便于证明互斥及异常恢复。此项为职责风险，未判定实际双机故障。

## 专项及缺陷

**P0-01 · 原阻断路径局部消除。** projection.xml 的 test_projection 从真实 gRPC 取得配置，在 CommanderInput、Storage tuple 递归检查 2483、58 个对象，未见 Message，错配类型被拒。test_approval 检查启用项、长度错误和正常批次。policies.py 70～89 在编辑事务内提取输入、调用 approve 后生成持久化对象。EE ingestion.py 158～179 在转换前由 batch.advance 形成区间，replay.py 304～331 取原事件 start_ms/end_ms，未从返回消息反推。runtime 15 通过、1 未选。race.xml 在真实 SQLite 上注入回复编码错误，复核与选用回滚。并发两请求一成功一冲突，重复返回相同，撤权拒绝。该注入只证明 Ledger 路径，Web 审批全链路序列化失败及撤权竞态仍缺证。建议加入正式用例。

**P1-01 · EM 限定通过。** timing1～3 记录 test_remote_enable_and_target_with_valid_measurements 周期、原样本和发布时间，未来 1 微秒、过期或坏质量拒绝。mod_energy_manager0.xml 中 test_rate_limit_clamps_per_elapsed_and_rejects_time_travel、test_device_override_and_release_wait_for_feedback_across_restart 两参数、test_trial_replay_recovery_and_snapshot_cursor 通过。未核实物理控制器回退。

**P1-02、06 · Web 局部通过。** pref、mock、isolation 核对主题、409、用户范围 403、两次启动及不同用户偏好。forward、reverse、farmcheck 在无 Configuration 进程的临时工作库完成普通和 simulation 双向复制，核对 10/5 台、禁用、共享引用、网关、外键、摘要变化、同键重放 201、新键冲突 409。原库无 Git 差异。desktop 256 组尺寸、mobile 32 页和 108 张图仅覆盖样本。预览接口全面隔离、全角色并发读写、请求取消、审计回滚和图表逐点及断点尚未闭合。建议补跨用户和中断操作的浏览器断言。

**P1-03 · 指定归档缺陷未复现。** material、physical、inject、numeric_boundaries、worker_check、jobs_final 保留 HTTP、数据库和导出证据。Decimal 基准 0.064，斜率 3/4/5 通过，127/128/129 个半循环得到 0.0635/0.064/0.0645。正常 Arrow 元数据及 XLSX 文本与结果核对。自然边界含极端有限值、非有限输入、上溢及下溢。人工注入分别改变指标、谱和同时翻倍至 0.128，三次均失败，无成功结果或文件引用，artifact、staging 的文件摘要集合不变。未穷举所有浮点输入。

**P1-04 · 环境阻塞。** contexts 只确认 default 和 desktop-linux，未取得两台独立可信 SSH 引擎。infra、managed 用单引擎两个合成 Redis 实例核验冲突、外部选择保护、旧计划、安装后停止、显式启停。bind、owners 和 fault2 为模拟或受控输入。RuntimeError 与 SystemExit 均保留 a completed、b unknown、c blocked，未再验证重试 409。缺真实跨管理机互斥、漂移、外部归属及进程硬退出，不能认可双机恢复。

**P1-05 · 发布器稳定性失败。** 单分区、幂等、acks=all、300×600×500，k64 首次独立发布 180000 行、严格样本 4，5235.71 行/秒，ACK P99 8.34 ms，超过 2850 行/秒。对照 64/128 分别 4980.78/4773.42 行/秒，P99 11.814/16.187 ms，256 等待排空超时，无完整确认。见 isolated、observed、broker*.log、broker_stats*、jmx* 和 metrics。资源记录含生产者 rusage 和 Broker Docker stats，未形成独立主机磁盘瓶颈归因。

最小复现为 storage_service 模块 all 内 real_service 组的 tests/storage_service/ingestion/test_storage_capacity_publisher.py::test_storage_capacity_publisher，默认 64 在 batch.wait_drain 后抛 KafkaTimeoutError。主组通过，适配器组 157/158。R2 同组通过。独立驱动未启动 Storage，现有证据无法将原因归于生产 Sink 或 Broker。建议开发方在同一隔离配额下对齐队列、事件循环、磁盘和 ACK 时间，保留阈值。rebalance.py 另经生产 KafkaOutput 观测 send_batch 并读回 9 条原字节。cross.xml 两例通过。三份 storage_pytest-250、251、269.json 分属模块、适配器、Release，30 台×500 点×10 Hz×600 秒各生产、确认、持久化、提交 180000 行，90000000 点，冲突和未知均零。未替代 D12 三出口。

**P1-07 · 冷启动原失败消除，EE 整体阻塞。** cold.xml 原样执行 tests/energy_evaluator/test_ingest.py::test_kafka_group_recovers_pending_window，全新组无预提交，0→5、重启 5→9，Broker 与 Ledger 一致，两事件。rebalance.log 双分区、两消费者，业务流量在分区 0，成员加入分拆后受控打断本地事务与提交之间，位置 6/5，接管至 9，共处理 9 条，两条 PASS。assignment 是模拟边界，缺失检查点但组已有提交、越界均拒绝，本地有效时优先本地，撤销取消旧拉取，等待分配时可停止。未覆盖所有监听器内部停机交错。

netload 真实 Kafka 冷组，30 分区、软件生成 30 台各 10 点、10 Hz 持续 600 秒，处理 180000 条，8970 个事件，批次峰值 32，最大积压估计 386，窗口结束到提交 P99 703.36 ms。仅一次基线，未完成设计 10.3 逐级三次试验。ee_map.tsv 逐项列 TC-01～09。window 探针检查 20.0/20.1 秒及跨月。尚缺完整版本边界、跨条款并集、丢回执及跨对象合格率、外部中断组合、动态撤权零下游和逐请求对账。mod_energy_evaluator.log 中九项设计台账仍阻塞，外部探针未改台账。

**CLI · Watch 本轮通过，CLI-TC-06 仍阻塞。** SIG_DFL 和 SIG_IGN 分别运行 test_watch_slow_cli_process_interrupt_and_explicit_recovery，真实慢管道检查退出 130、远端关闭、无自动重订、显式恢复及输出无凭据。signals 受控模拟底层吞掉中断后正常结束，收到信号仍 130，自然结束 0。模块组和 Release 同节点均通过。tests/scripts/ci/test_module_tc_ledger.py 706 登记的网段及工业端口批量检查仍缺，未接触现场网络。

## 门禁、差异及资格

- 门禁缺陷见 negatives.log 和 review_negative.py。scripts/ci_gate.py 450～500 能拒绝缺件、错 SHA、摘要变化及原值 FAIL 却汇总 YES。无关文本、跨项复用、对调附件和无原件支持的全 PASS 汇总可被接受。影响是错误准入。建议系统验收回读原件、绑定条目与命令节点、复算汇总并保留人工审阅。未修改判据。
- system 退出 1。跨模块 78 中 31 通过、47 阻塞，全链路 50 中 2 通过、48 阻塞，安全 166 全过。以上无其他失败、错误或跳过。help_cross_module 和 help_e2e 说明签验工具仅观察已部署环境。无获准完整隔离栈、供应商前置条件和实机授权，两个清单变量空缺。未实际建成 INT/D12 全栈，未证明服务身份、配置、控制反馈、协议值链、三出口、资源及恢复。不得用软件模拟、单机或既有业务环境签字。
- Release 退出 1。后端 3040 中 3002 通过、38 阻塞、0 失败、0 其他错误、0 跳过，另有 364 项由标记取消选择。矩阵 17/17。相对全收集，两组并集未选 414 项，包含路径排除。458 个 reliability 标记中 316 个未入 Release。EE 冷组属于其中，不能算作发布通过。建议显式登记发布选择缺口。
- R2 3467 到 R3 3471 无测试 ID 删除或移动。新增 test_rpc_boundary.py 内 adapter_data_flow_boundaries、business_dependency_direction、component_entry_points、service_import_cycles 四项。deltafinal.log 与 transitions.tsv 记录 EE 冷组两次失败转通过、CLI Watch 发布失败转通过、Storage 适配器发布器通过转失败。系统和后端阻塞节点不变。新增 Deployment 和 Web 评审入口，R2 EM 适配器缺 XML 的位置标 NO_XML，未推断为新增节点。
- 软件隔离验证部分通过，双机、真实硬件、完整现场及发布资格均未取得。cleanup.log 记录按 ID 和标签核对后删除本轮四个镜像标签，容器由各驱动退出清理。未清理共享构建缓存，未操作其他业务栈。未新建分支、发起 PR 或合并。
