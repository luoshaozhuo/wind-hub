# wind-hub 第六阶段独立验收

**结论为不放行。** 不建议进入第七阶段或生产发布。EM 观测有效性、Web 偏好、计算溢出及多主机部署仍需开发侧处理，静态门禁失败，真实全链闭环尚未证实。

## 基准与证据

- 仓库 luoshaozhuo/wind-hub，分支 feat/system-implementation-20261218。执行者为 Codex，文件名按委托保留。
- 首次 fetch 后本地与远端均为 0e96c1af0307feee3dc06744c7b8ebb40abe4b97，Tree 为 d0a3a8e28312f3e6252be28e8b46c4cb0a8977bd，main 为 c9d68caadc9e10cd6f7cf89ff286603972f6179c，初始工作区干净。
- 最终被测提交 fc3016193ca2bac7f2d24cca08500bf424c24a04，Tree 为 8ee225a70ce3e2a29920b147f55ee8a76a1023ac。测试和静态修复见 revisions.txt。报告提交独立，提交号由本文件最后一次 git log 确定。推送和远端回读在报告提交后单列。
- 证据采集时段按 UTC+8 从 2026-12-19 17:29:35 至 2026-12-19 18:15:48，约 46.2 分钟，起点取首批静态命令记录，未计前置核源。
- [证据目录](./claude_phase6_independent_20261219_evidence/) 中 results 各列为开始、结束 Unix 秒、退出码、日志名和命令。logs.zip 中相应 .log 是经脱敏的输出。命令按空格记录，pytest 的 -m 表达式为一个参数。drivers.zip 为辅助复现脚本，依赖仓库根目录、D 临时路径、PYTHONPATH 与 NODE_PATH。junit.zip、junit.tsv 保留独立轮次。浏览器原图在 browser.zip。
- 原始静态输出先于格式修复留存。第一次包装脚本错误记录了时间命令退出码，未采信这些状态，修正后复跑，见 rpc.2、lint.2、format.2 等。裸 mypy 未指定目标，正式门禁按 mypy src。首次收集因路径和缺包退出，设置 PYTHONPATH 并安装锁定的 transitions 0.9.3、python-jsonlogic 0.2.0 后基准收集 3447 项，最终 3454 项。Poetry 锁检查通过，Web 镜像另有科学计算依赖。
- **轮次限制**。初轮 suite、release 和早期部分模块与修复交叠，部分 Docker 栈并发，导致默认地址池用尽和瞬时 inspect 失败。它们只作诊断，不能视为冻结基准全量验收。modules.json 的 12 份记录均绑定 99d62c343。最终提交仅调整两个部署测试，系统门禁引用前一个测试提交的模块清单，不能充当最终 SHA 的准入证据。最终 Release 独立执行，未合并不同轮次统计。未修改设计、生产逻辑或门禁标准。

## 裁决

```ini
SOURCE_SHA_VERIFIED = YES
REMOTE_HEAD_VERIFIED = YES
WORKTREE_VERIFIED = YES
FROZEN_DESIGN_UNCHANGED = YES
PRODUCTION_SEMANTICS_UNCHANGED = YES
TEST_COVERAGE_GAPS = YES
REMAINING_P0 = YES
REMAINING_P1 = YES
REMAINING_P2 = YES
REMAINING_PRODUCTION_DEFECTS = YES
ENVIRONMENT_BLOCKERS = YES
ALL_MODULES_ACCEPTED = NO
READY_FOR_PHASE_7 = NO
PRODUCTION_READY_RECOMMENDATION = NO
MERGE_EXECUTED = NO
PR_CREATED = NO
PYTHON_312 = PASS
DEPENDENCY_LOCK = PASS
RPC_GENERATION = PASS
IMPORT_LINTER = PASS
TEST_STRUCTURE = PASS
TEST_COLLECTION = PASS
WEB_APP_BUILD = PASS
WEB_APP_UNIT = PASS
RUFF_CHECK = FAIL
RUFF_FORMAT = FAIL
MYPY_STRICT = FAIL
STATIC_CHECK = FAIL
CONTRACT_CONSISTENCY = FAIL
CORE = FAIL
CONTRACTS = FAIL
ENERGY_MANAGER = FAIL
WEB_SERVER = FAIL
WEB_APP = FAIL
WEB_APP_MOCK_E2E = FAIL
WEB_APP_REAL_E2E = FAIL
MOCK_SERVER_CONTRACT = FAIL
PERFORMANCE_BASELINE = FAIL
SYSTEM_GATE = FAIL
RELEASE_GATE = FAIL
DEPLOYMENT = FAIL
ENVIRONMENT_READY = BLOCKED
REAL_MULTI_PROTOCOL = BLOCKED
REAL_CONTROL_LOOP = BLOCKED
REAL_EM_TRIAL = BLOCKED
REAL_EE_EVALUATION = BLOCKED
REAL_E2E = BLOCKED
DATABASE_SCHEMA = PASS_WITH_LIMITATIONS
DATABASE_INTEGRITY = PASS_WITH_LIMITATIONS
DESIGN_TRACEABILITY = PASS_WITH_LIMITATIONS
COMMON = PASS_WITH_LIMITATIONS
CONFIGURATION_SERVICE = PASS_WITH_LIMITATIONS
COLLECTOR = PASS_WITH_LIMITATIONS
SINK_SERVICE = PASS_WITH_LIMITATIONS
STORAGE_SERVICE = PASS_WITH_LIMITATIONS
COMMANDER = PASS_WITH_LIMITATIONS
ENERGY_EVALUATOR = PASS_WITH_LIMITATIONS
INDUSTRIAL_GATEWAY = PASS_WITH_LIMITATIONS
DATA_GENERATOR = PASS_WITH_LIMITATIONS
CLI = PASS_WITH_LIMITATIONS
WEB_APP_VISUAL_REVIEW = PASS_WITH_LIMITATIONS
REAL_ADAPTER = PASS_WITH_LIMITATIONS
REAL_INTEGRATION = PASS_WITH_LIMITATIONS
REAL_STORAGE = PASS_WITH_LIMITATIONS
REAL_DEPLOYMENT = PASS_WITH_LIMITATIONS
FAULT_INJECTION = PASS_WITH_LIMITATIONS
RESTART_RECOVERY = PASS_WITH_LIMITATIONS
DATA_INTEGRITY = PASS_WITH_LIMITATIONS
AUTHORIZATION_ISOLATION = PASS_WITH_LIMITATIONS
RESOURCE_CLEANUP = PASS_WITH_LIMITATIONS
```

功能抽测与模块准入分开裁决，所有模块的正式 MODULE_ACCEPTANCE 均为 NO。RUFF_FORMAT 为仓库根口径，src tests scripts 格式复查通过。环境阻断与结果未知不计通过。

## 测试统计

|类别|选中|通过|失败|错误|跳过|阻塞|结论|
|---|---:|---:|---:|---:|---:|---:|---|
|Backend Unit|765|765|0|0|0|0|PASS|
|Deployment|29|29|0|0|0|0|PASS|
|Web Server 偏好|3|1|2|0|0|0|FAIL|
|Performance|69|16|1|0|52|0|FAIL|
|Reliability|435|426|0|0|0|9|BLOCKED|
|D2 首轮|81|47|1|33|0|0|FAIL|
|D2 固定端口|33|33|0|0|0|0|PASS|
|独立容量复测|1|0|1|0|0|0|FAIL|
|Release Backend|3024|2921|4|0|61|38|FAIL|
|Release Matrix|17|17|0|0|0|0|PASS|
|12 模块门禁测试分项|2959|2820|8|15|116|0|FAIL|
|Real Adapter 子集|431|329|3|1|98|0|FAIL|
|cross-module-test|78|30|1|0|0|47|FAIL|
|full-chain-e2e|50|2|0|0|0|48|BLOCKED|
|system-safety|166|148|0|0|18|0|BLOCKED|
|Web App Unit|245|245|0|0|0|0|PASS|
|Web App Mock E2E|0|0|0|0|0|0|FAIL，入口无测试|
|Web App Real E2E|0|0|0|0|0|0|FAIL，编排器缺失|

选中数仅指各命令内部。模块、Adapter、Unit、System、Reliability、D2 和 Release 有重叠，禁止跨行相加。故障注入分布在上述各套件，未另行累计。JUnit 按 BLOCKED 前缀区分环境错误，模块计数保留原始门禁分类。D2 存在测试体和清理阶段分别报告的情况。

|模块|测试通过/选中|Adapter 通过/选中|设计台账|模块测试|Adapter|
|---|---:|---:|---|---|---|
|cli|82/84|8/8|BLOCKED|FAIL|PASS|
|collector|147/147|14/14|PASS|PASS|PASS|
|commander|228/229|30/31|PASS|FAIL|FAIL|
|configuration_service|106/106|0/0|PASS|PASS|NOT_RUN|
|contracts|322/324|50/50|PASS|FAIL|PASS|
|core|577/578|79/79|PASS|FAIL|PASS|
|data_generator|257/257|15/15|PASS|PASS|PASS|
|energy_evaluator|15/15|0/0|BLOCKED|PASS|NOT_RUN|
|energy_manager|160/161|17/19|PASS|FAIL|FAIL|
|industrial_gateway|186/186|37/37|PASS|PASS|PASS|
|sink_service|321/336|20/20|PASS|FAIL|PASS|
|storage_service|419/536|59/158|PASS|FAIL|FAIL|

## 已修复及补充测试

下列变更均不改变生产业务语义。各次测试结果独立，表中列出的复测不覆盖原失败记录。

|编号|问题、文件与修复|提交|复测证据|
|---|---|---|---|
|T1|测试将 mock-admin 改成只读角色，仍保留管理员 ID。src/web_admin/tests/preferences.spec.ts 改用独立 viewer|25c2193fe|prefs、vitest。原断言全部保留|
|T2|首次读取就替换 Hash 会提前触发 DTO 不一致。tests/cli/deployment/test_b8_deployment_preflight.py 从第二次读取注入漂移|25c2193fe|drift、retries。并发容器消失时预检另有失败|
|T3|tests/contracts/test_web_preferences.py 增加登录、真实 SQLite、单字段写入及回读|802f04c7b|prefverify。1 通过，2 失败，保留生产问题|
|T4|Ruff 格式化 src 下 51 个文件，对每个文件比较无位置属性的 AST|ddb1e264f|ast、finalfmt。保留历史审计文件原貌|
|T5|tests/configuration_service/resources/test_current_sqlite_grpc.py 补齐 EE 跟踪模型参数和三个真实测点|3df7c2736|eeconfig、verifyconfiguration_service。保留单位错误和非业务级别拒绝|
|T6|tests/core/configuration/test_runtime_hash.py 补测试域、独立凭据与结果卷。tests/scripts/ci/test_module_tc_ledger.py 补 EE 九项用例，显式保留缺口|99d62c343|coreee 7 通过，ledger 48 通过，EE 覆盖门禁仍阻断|
|T7|tests/scripts/deployment/test_compose_project_isolation.py、test_deployment_scripts.py 按独立 Web profile 检查只读挂载和引导命令，增加发行输入 web.example.json|fc3016193|deploycheck、deployment|

## 生产问题与设计差异

源码定位使用 fc3016193。同一问题仅计一次。开发侧负责业务修复，独立复测应重跑下列最小复现和受影响的全链路。

|编号|级别和归属|设计要求与证据|实际影响和建议|
|---|---|---|---|
|P0-01|正式发布阻塞，架构边界与静态检查|Core 架构测试、仓库 coding.md。verifycore、releasefinal|23 个 Python 文件违反现有 pb2 引用区限制，另有 Ruff 和 mypy 错误。逐项审查传输边界及类型，不整体放宽白名单|
|P1-01|PRODUCTION_DEFECT，EM|EnergyManager v2.26 FR-06、UR-05。cycle_runner.py 294、303、325、405–417，observations.py 73–77|有效中间量标成无效，可能误导监控和历史分析。统一周期时间基准，保留防未来时标校验|
|P1-02|PRODUCTION_DEFECT，Web Server|Web Server v1.2 第 990 行。identity.py 44、193，Mock preferences.ts|显示偏好 language、layout 无法保存。补齐请求模型、字段白名单、范围、持久化和回读|
|P1-03|PRODUCTION_DEFECT，分析计算|Web Server v1.2 第 1215 行，compute.py 35、75，analysis.py 314|极端有限输入可产生字符串 inf。应校验物理范围及派生指标有限性，明确标示不可计算|
|P2-01|TEST_INFRASTRUCTURE_DEFECT，Web|package.json、playwright*.config.ts|check:api 脚本、tests/web_admin/e2e 及真实编排器缺失。按实际接口恢复生成源及测试入口，真实探针改用 /health/ready|
|P2-02|代码规范|webformatcheck、finalallfmt|Web 18 个文件格式不符，仓库根还有历史审计脚本。原始历史证据不改写|

### 最小复现与风险界限

- P0-01。在仓库根设置 `PYTHONPATH="$PWD/src:$PWD"`，执行 `python3 -m pytest -q tests/core/architecture/test_rpc_boundary.py::test_pb2_only_in_allowed_zones`。预期空列表，首个差异为 web_server/observations.py。再执行 `ruff check src tests scripts` 和 `mypy src`。该项按正式发布阻塞分级，未证明会发生错误下发。合法传输适配器与业务层需逐文件裁决。
- P1-01。执行 `python3 -m pytest -q tests/energy_manager/test_runtime_service.py::test_remote_enable_and_target_with_valid_measurements`，查看第 811 行。目标 800 kW、测量 500 kW，计算有效，reference 或 deadband_target 却报告 source_quality_or_age。timing.py 透传原 fill_sample 并记录差值，两个中间量均为 −42.439 微秒。执行引擎使用稍后的时间，发布却沿用更早的时间。device.py 56 要求年龄非负。只证实观测错误，未据此断定执行器误动。
- P1-02。执行 `python3 -m pytest -q tests/contracts/test_web_preferences.py`。复制原始工作库，经 HTTPS TestClient 登录，携带会话、防伪头和唯一操作号 PATCH /api/v1/sessions/current/preferences。theme=dark 返回 200 且读回正确，language=zh-CN 和 layout=0 各返回 WEB_400。Mock 接受二者。未扩大角色授权。
- P1-03。执行证据中的 workers.py。128 个样本值 0–127 的中位数应为 63.5。仅把末值换成 1e250 后，真实 Arrow 子进程返回标准差字符串 inf。numerical 日志还显示 regress、anomaly、bias、compare、fatigue 的溢出。该输入用于探测数值边界，未经真实风场回放。需防止无效结果被作为有效报告持久化。

## 独立专项检查

**Web 与数据库。** db.tsv 中三个只读文件均有 59 张表，integrity_check 为 ok，外键差错为零。真实 HTTP 服务使用临时管理、工作、业务、制品、备份、暂存目录及随机测试身份。健康检查、登录和项目读取成功。未授权用户清单和无权风场选择均返回 403，注销后会话返回 401。相同操作重复返回 200，换载荷返回 409。服务重启后偏好保留，损坏活动工作副本后检测到 fault。按 Web Server 第 831 行，管理能力可用时 ready 仍应返回 200。没有据此推断发布回滚、跨库事务、跨场全矩阵或正式部署成功。

**浏览器。** 使用 Chromium、真实 Uvicorn TLS 和测试库副本，另跑 Vite Mock。32 条路径均执行桌面和移动端导航，移动端刷新并离线、恢复探测。四种桌面尺寸 1366×768、1536×864、1920×1080、2560×1440 各覆盖两种主题，共 256 个宽度检查，未见整页横向溢出。离线核对的是浏览器传输状态，不能证明所有业务写入重试都幂等。设备监控六页及运营效益六页显示未接入，页面设计表列为预留。真实监控、能量和探索依赖缺失时可观察 412 或 503，Mock 画面不能替代真实数据。legacy.log 记录旧接口关键词、TypeScript 导入图与实际请求次数。动态路由和类型引用需人工辨别，未发现请求不等于代码不可达。未逐按钮完成增删改、乱序、跨账号和多风场操作。

**计算及资源。** numerical 使用 Web 镜像固定版本，14 个分支均通过确定性数值抽查。1 Hz 正弦峰值 0.125 Hz，谱积分 0.5，ARX 系数 2、0.5、3，相关滞后 2 秒，雨流计数 64，Miner 损伤 0.064。另测缺点、常量、非有限值和极端值。worker 中超时和取消收敛，结束仅剩驱动任务，无遗留子进程。pinned 和 recovery 记录三个端点各 100 次局部延迟、峰值 RSS、文件描述符、线程及库大小。属于进程内基线，不代表生产吞吐量。未逐算法完成现场样本与页面、导出文件的全链对账。

**覆盖矩阵。** design.tsv 对 17 份设计的章节和可提取编号建立索引。入口是模块级候选，函数同名匹配只供定位。未建立语义证据的行保留 BLOCKED。rest.tsv 对照设计表与运行时注册，路径变量统一为 {}。rpc.tsv 列出 90 个 RPC 声明与同名函数，不能证明每个服务实例均已注册或具备完整实现。模块台账、逐用例结果和专项复现共同构成证据。未找到独立的《Python代码规范.md》或强制审计模板，按仓库规则和任务第 22 节记录。

### Deployment v1.1 专项

**P1-04 · DESIGN_CONFLICT。** Deployment 第 1230 行要求同一部署域多主机间核对身份唯一性。Web Server 的 `src/web_server/deployment.py` 在 inspect 里要求每个节点的主机名、地址均等于单一配置，并限制引擎集合只有一个。save 第 144 行进一步要求节点数为 1。静态复现可沿 POST /deployment/plans 跟踪包含两台不同主机的计划，即使基础摘要正确也会在节点数校验处拒绝。该限制不满足多主机需求。建议由开发侧补齐跨主机预检、唯一性和逐主机回执，再用两台隔离引擎验证。inspect 第 100 行附近还将观测和管理可达性均固定为 reachable，实际仅核对 Docker 身份。SSH、Ping 和资源采样保留未知。应分别提供观测链路证据或返回未检查。

CLI 和 Web 分别在 src/cli/main.py 27 和 src/web_server/deployment.py 23、46、164 引用 deployment.service。managed.py 在临时目录直接创建 DeploymentSettings，未读取 CLI 引导。首次使用只含基础设施的清单被拒，加入未选中的业务角色再测试。并发轮次的 docker ps 与 inspect 之间有临时容器消失，调用安全失败。单独复测见 managed3。官方 Web 镜像首轮依赖下载超时，使用本地固定版本包辅助构建后，正式 Dockerfile 重试成功。officialweb 中两次启动均 ready 200、UI 200、匿名项目读取 401，显式停止退出码 0。单容器启动不能证明整套业务编排合格。

### 证据边界与未验证项目

|编号|范围|障碍、尝试和下一步|
|---|---|---|
|ENV-01|INT 和 D12|已构建候选镜像并运行系统门禁。WIND_HUB_INT_MANIFEST、WIND_HUB_D12_MANIFEST 未提供，示例只有占位端点，缺少绑定候选版本的隔离实栈、设备接线、外部系统和授权。不得借用已有 dc-ems 实例。应先在专用环境完成部署及清单核验，再运行 system --part all|
|ENV-02|归档、恢复|容器可用，但单独归档文件系统和私有挂载命名空间不可用。补齐同版 taosdump 及 libtaos、libtaosnative、libtaosws 后，dumptime 两项和 dumpretry 一项均通过。挂载相关场景需要有隔离挂载能力的测试机|
|ENV-03|真实设备|未连接授权 ADS/TwinCAT PLC，不触发现场写入。多协议并发、控制动作和设备回读不能签字|
|ENV-04|Docker 与可靠性|多套并发 Compose 耗尽默认地址池。无全局清理。stopretry、retrycmd、retrysink、kafkareplay、broker 在资源可用时通过。CLI 慢流 SIGINT 和 EM 依赖中断分别见 sig、emoutage。初轮失败保留，不将复测合成绿灯|
|ENV-05|D2|默认跳过的宽表实验另起可销毁 3.3.6.13 实例，taos-ws-py 0.7.1。动态端口重启后连接拒绝，改用专属固定端口重跑第 48 至 80 项。原轮清理错误与测试体失败会各有 JUnit 记录|
|GAP-01|门禁入口|scripts/dev.py env 不支持 --frontend。已直接核对 npm 工具和执行各脚本。仓库 Playwright 的三个入口仍失败，真实配置还等待已关闭的 /openapi.json。恢复正式测试编排及 API 契约校验后需全量重跑|
|GAP-02|审查深度|未逐项核验全部设计条款、RPC 业务语义、故障组合、跨库污染、所有 UI 按钮及资源指标。未产生完整生产验收签字。原始额外脚本记录了未逐项匹配的条款，后续按设计书补齐|

### 端到端业务场景

|场景|可用证据|未完成的判据|
|---|---|---|
|01 初始部署|候选镜像、独立 Web 与部署预检|全栈首装和重启|
|02 采集持久化|Collector 模块与单独 Kafka 恢复|设备到持久化逐条对账|
|03 正常控制|EM 真实 gRPC 失败复现|授权至现场反馈闭环|
|04 EM 试验|EM 模块及故障测试|完整在线试验与安全中止|
|05 EE 评价|EE 模块 15 项及 Configuration DTO|持续运行、复核、归档和重算闭环|
|06 告警与录波|浏览器空态与错误态|设备故障触发到文件独立核对|
|07 配置恢复|Hash 漂移、工作库损坏、重启|多服务版本一致性和回滚|
|08 多协议|Gateway、Collector 的真实适配器子集|混合现场协议同时运行|
|09 多场权限|隔离账号拒绝与注销|跨场数据、控制和长连接撤权矩阵|
|10 共享设施|独立受管服务和冲突检查|多风场及第三方同类共享实例完整隔离|

### 15 项结论

1. 未确认所有接口都有业务实现。static_scan.log 发现 Sink 四个抽象方法，均能定位到 reliable_runtime.py 379、384、468、555 的实现，不按空实现计。EE 的 _effective 返回 SQL 表达式，也不是伪造数据。
2. 存在运行接入缺口。Web 单主机路径无法执行多主机计划。部分功能必须依赖外部部署，尚未形成实链证据。
3. Mock 能处理 language 和 layout，真实服务返回 400。真实 Server 本身已成功运行。
4. 已证实 EM 错误有效性反馈。Kafka ACK 超时不等于数据已丢失。去重、重放及误下发风险尚未全部排除。
5. 本次受限账号用例未观察到越权，无法推及所有风场、授权变更和控制通道。
6. 文件级检查未发现外键错误，管理、业务与工作库全流程无污染尚未证明。
7. EM 未达到正式要求，至少 FR-06 有可复现差异。
8. EE 暂不能验收。未收集到 real_service 子集，九项正式 TC 仍有未覆盖条件。
9. Deployment 可独立调用，单域多主机和真实业务首次启动条件未全部满足。
10. Web App 通过构建和 Vitest，正式 E2E、偏好及全交互验收未通过。
11. 全部关键模块没有齐备的真实集成证据。Configuration 有实际 gRPC 证据，但单独 real_service 选择为空。
12. 待补多主机、偏好、数值边界、真实联调、正式 Web 门禁及 EE 覆盖。CLI-TC-06 台账仍报告批量诊断缺口，需与当前实现逐项复核。
13. 生产开发侧处理 P0-01 边界归属及 P1-01 至 P1-04，联合定位 P1-05，测试侧保留回归并恢复正式测试编排。
14. 不建议进入第七阶段。
15. 最小剩余工作为消除生产差异与静态阻塞，在独立资源上重验容量和故障恢复，补齐两份真实清单、现场授权和归档环境，完成未核条款与交互对账，在同一冻结提交重跑全套门禁。

### 复测数值与剩余工作

- 最终 Release 选中 3024 项。2921 通过、4 失败、38 阻塞、61 跳过。四个失败为 P0-01、P1-01 和 P1-02 两个参数。17 个矩阵契约通过。正式静态范围 Ruff 199 项、mypy src 345 项，扩至 src tests 的 mypy 1357 项，仓库根 Ruff 386 项。所有错误明细在 logs.zip 的 releasefinal、finalmypy、finallint2。
- System 的 Sink 配置恢复用例期望子进程在 SIGTERM 后返回 0，实得 1。单独复测 sinkstartup 通过，记录为间歇失败，需保留进程日志追踪。系统准入仍为 NO。按实际执行器，Release 未包含前端命令，前端检查单独列示。
- 存储首轮 80 个宽表实例有 47 个通过，重启后原端口拒绝连接。因重启用例本身与清理分别报错，JUnit 首轮有 81 条。固定端口 33 项均通过，不能等同单轮 80 项通过。40 组原生容量矩阵在并发环境下观测到约 871 至 11500 行/秒，按批次、并发和数据库配置分列在 d2metrics.tsv。此吞吐不能替代发布器 ACK 验收。
- 固定依赖下 TestClient 对 ready、当前会话、项目的 P99 分别为 3.279、2.755、8.618 ms。页面巡检结果只表示已检查尺寸与采样行为，不承诺视觉细节完全一致。

**P1-05 · 性能验收失败，归因待定。** Storage 的 tests/storage_service/ingestion/test_storage_capacity_publisher.py 使用 300 设备、600 周期、500 点、单分区全副本确认。按原参数单独执行 `python3 -m pytest -q tests/storage_service/ingestion/test_storage_capacity_publisher.py` 仍在 aiokafka 消息累积器抛出 KafkaTimeoutError，未取得全量 ACK，无法证明第 254 行要求的每秒 2850 行。此测试不启动 Storage，不能直接归因到 Storage 持久化。应分别记录 Broker 请求时延、队列与生产者批次耗时，保持容量阈值和确认要求。

### 最后复测和清理

managed3 在单机上用两个固定摘要的 Redis 实例复测通过。冲突端口被拒，创建后均为 created 且禁用自动重启。显式启动后均为 running、always，PING 均成功。停止第一台后第二台保持运行，再停止第二台后两者均为 exited、no。全程实例 ID 不变。这证明了受测基础设施的独立启停行为，多主机和真实业务角色仍待验收。

清理了本轮隔离容器、网络和五个核对过 ID 的镜像标签，保留既有 dc-ems、构建缓存及本地临时证据，见 cleanup.log。wind-hub 环境除前述锁定依赖外还补装了 numpy、polars、pyarrow、rainflow、scikit-learn、statsmodels、xlsxwriter。固定版本复测另用临时依赖目录。仓库锁文件未改。
