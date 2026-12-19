# wind-hub 第六阶段 R1 独立复测

**不放行。第六阶段仍在进行，暂不建议进入第七阶段，不具备生产资格。** 主要阻塞包括业务层消息边界、疲劳损伤错误归档、部署域归属、Web 契约漂移、模块未全部准入及缺少隔离全链证据。未创建分支、PR、强推或合并。

## 冻结基准

luoshaozhuo/wind-hub · feat/system-implementation-20261218

| 版本 | 提交 SHA | Tree SHA |
| --- | --- | --- |
| main | c9d68caadc9e10cd6f7cf89ff286603972f6179c | 5bb912968af513a0473762bbc11543fb12e5d2f4 |
| 首轮基准 | 0e96c1af0307feee3dc06744c7b8ebb40abe4b97 | d0a3a8e28312f3e6252be28e8b46c4cb0a8977bd |
| 首轮最终被测 | fc3016193ca2bac7f2d24cca08500bf424c24a04 | 8ee225a70ce3e2a29920b147f55ee8a76a1023ac |
| 首轮审计 | 04e364fb9aef65fafbf49cd1f1a9c9423acb12de | 16721d535af31528e6fb504a494c832cade95e57 |
| R1 时标、偏好、溢出 | 1e55f4bdbfa381daf3e826da0305a4aae4d0b22f | 6e68fdd64a8780cb1369cade15e935b678bef981 |
| R1 部署 | a43fb6b421768ef010b4e8a83826ee11155d3b14 | 4236da873627d9e08206f2014eeeb5f39afcb1b5 |
| R1 依赖及类型 | 3d6862632d22d0c9956f6c111b7e9565644c07e3 | d1198db3b02ca94c0e293f968de4f02f80952f01 |
| R1 静态整改及候选 | 4be8d6af00597688899b47e83e6bac3a47fcc126 | b00f80b825923170816856d059f6bbc57aabb9ab |
| 本轮测试补充 | 5aa88cadf976d1e5b7dbff769b69f71a4ae8c8d2 | e1ea65c593217d5bde3debdbe253221ebb4e0628 |
| 本轮最终被测 | 23393276aff0afd60419d195151ddbd54b2fb455 | 60bd43e4f6af5bb5fb80e14689fd3e12d221b3aa |

审计提交独立生成。SHA、Tree 和远端回读见交付反馈，也可按本报告路径查询 Git 提交记录。

首个容量基线开始 2026-12-19 19:05:25。最终冻结轮采集自 2026-12-19 19:24:15 至 2026-12-19 20:22:28，UTC+8。主机墙钟有漂移，性能指标取各测试自身计时。

[证据目录](./claude_phase6_retest_R1_20261219_evidence/) 的 prior-commands、final-commands 依次记录开始和结束 Unix 秒、退出码、日志名、命令。多词参数按一个参数传递，具体引号见 drivers.zip。logs.zip 内 final/ 对应 23393276a，其余为前序诊断。逐提交 Diff、原始 R1 总 Diff、模块记录及容量 JSON 同包。junit.zip 保留可捕获 XML，部分 gate 临时 XML 在回收前未能复制，正式统计以 gates.tsv 和对应日志为准。junit.tsv 另按 BLOCKED 前缀区分失败。browser.zip 为最终截图，未收录工作数据库、密钥、身份凭据和原始网络 Trace。用 sha256sum -c sha256.txt 核验。

**轮次隔离。** 原始 k64 及 diag64/128/256 是 4be8d6af。首版浏览器测试提交 5aa88cadf 使用旧路径，导致结构检查失败，停止该轮模块调度。正在收尾的 Contracts 因源码变更拒绝生成记录，该轮不计。对应 Web 联网构建也已停止。将目录移动至检查器允许的 tests/e2e/web，更新三份配置，未放宽检查。此后重新构建并执行 12 个 module、system 和 release。首版 EE 负载、部分静态和 JUnit 共享了预跑文件名，不作最终证据。复现要在仓库根设置 PYTHONPATH 包含 src 和根目录，浏览器 NODE_PATH 指向 src/web_admin/node_modules。命令中 A 是本轮临时根，D 为其 final 子目录，O 指向上轮工具目录。使用同名驱动和临时文件路径替换。

## 最终冻结轮门禁

| 项目 | 退出码 | 选中 | 通过 | 失败 | 错误 | 阻塞 | 跳过 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| module-test[cli] | 1 | 84 | 84 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[cli] | 1 | 8 | 8 | 0 | 0 | 0 | 0 | PASS |
| module-test[collector] | 0 | 147 | 147 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[collector] | 0 | 14 | 14 | 0 | 0 | 0 | 0 | PASS |
| module-test[commander] | 0 | 229 | 229 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[commander] | 0 | 31 | 31 | 0 | 0 | 0 | 0 | PASS |
| module-test[configuration_service] | 1 | 106 | 106 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[configuration_service] | 1 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_RUN |
| module-test[contracts] | 0 | 335 | 335 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[contracts] | 0 | 50 | 50 | 0 | 0 | 0 | 0 | PASS |
| module-test[core] | 0 | 578 | 578 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[core] | 0 | 79 | 79 | 0 | 0 | 0 | 0 | PASS |
| module-test[data_generator] | 0 | 257 | 257 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[data_generator] | 0 | 15 | 15 | 0 | 0 | 0 | 0 | PASS |
| module-test[energy_evaluator] | 1 | 15 | 15 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[energy_evaluator] | 1 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_RUN |
| module-test[energy_manager] | 0 | 161 | 161 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[energy_manager] | 0 | 19 | 19 | 0 | 0 | 0 | 0 | PASS |
| module-test[industrial_gateway] | 0 | 186 | 186 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[industrial_gateway] | 0 | 37 | 37 | 0 | 0 | 0 | 0 | PASS |
| module-test[sink_service] | 0 | 336 | 336 | 0 | 0 | 0 | 0 | PASS |
| module-adapter[sink_service] | 0 | 20 | 20 | 0 | 0 | 0 | 0 | PASS |
| module-test[storage_service] | 1 | 536 | 423 | 0 | 0 | 0 | 113 | BLOCKED |
| module-adapter[storage_service] | 1 | 158 | 63 | 0 | 0 | 0 | 95 | BLOCKED |
| cross-module-test | 1 | 78 | 31 | 0 | 0 | 47 | 0 | BLOCKED |
| full-chain-e2e | 1 | 50 | 2 | 0 | 0 | 48 | 0 | BLOCKED |
| system-safety | 1 | 166 | 148 | 0 | 0 | 0 | 18 | BLOCKED |
| backend-full | 1 | 3035 | 2936 | 0 | 0 | 38 | 61 | BLOCKED |
| e2e-matrix-contract | 1 | 17 | 17 | 0 | 0 | 0 | 0 | PASS |

上表退出码对应外层门禁进程，逐项状态由执行器给出。零选中不授予真实适配器通过。

| 模块 | 设计 | 静态 | 测试 | 适配器 | 准入 |
| --- | --- | --- | --- | --- | --- |
| storage_service | PASS | PASS | BLOCKED | BLOCKED | NO |
| sink_service | PASS | PASS | PASS | PASS | YES |
| cli | BLOCKED | PASS | PASS | PASS | NO |
| commander | PASS | PASS | PASS | PASS | YES |
| energy_manager | PASS | PASS | PASS | PASS | YES |
| collector | PASS | PASS | PASS | PASS | YES |
| industrial_gateway | PASS | PASS | PASS | PASS | YES |
| data_generator | PASS | PASS | PASS | PASS | YES |
| contracts | PASS | PASS | PASS | PASS | YES |
| configuration_service | PASS | PASS | PASS | NOT_RUN | NO |
| energy_evaluator | BLOCKED | PASS | PASS | NOT_RUN | NO |
| core | PASS | PASS | PASS | PASS | YES |

## 其他独立检查

| 执行入口 | 退出码 | 选中 | 通过 | 失败 | 错误 | 阻塞 | 跳过 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| final/arch.xml | 0 | 4 | 4 | 0 | 0 | 0 | 0 |
| final/cross.xml | 0 | 2 | 2 | 0 | 0 | 0 | 0 |
| final/d2.xml | 0 | 80 | 80 | 0 | 0 | 0 | 0 |
| final/deploy.xml | 0 | 113 | 113 | 0 | 0 | 0 | 0 |
| final/ee.xml | 0 | 15 | 15 | 0 | 0 | 0 | 0 |
| final/em.xml | 0 | 19 | 19 | 0 | 0 | 0 | 0 |
| final/k64.xml | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| final/pref.xml | 0 | 14 | 14 | 0 | 0 | 0 | 0 |
| final/unit.xml | 0 | 765 | 765 | 0 | 0 | 0 | 0 |

## 范围与环境

首次 fetch 后工作区干净，远端和本地均为 R1 指定版本。四次生产提交依次修改 3、3、16、38 个路径（有交叠，精确逐提交清单见 commits.txt），累计 55 文件、2552 行增加、1397 行删除。检查了完整 Diff，设计、部署库、ci_gate.py 未变化。架构测试的允许区扩大，另有 Deployment 测试变更。上轮 sha256.txt 全部核对通过。上轮 tested 和 finalcandidate 对应 99d62c343，last 和 lastcandidate 对应 fc3016193。旧镜像 ID 仅用于核对历史，未作为 R1 镜像复用。04e364fb9 是上轮报告，独立于被测提交。详见 prior-prior.log。

此次仅改测试与测试基础设施。c8419d17d 的父提交保留旧浏览器栈，但依赖已删除的 functional_config、旧版 Web 后端及旧接口。恢复三套执行入口，真实模式在临时目录以 HTTPS 启动构建后的 SPA 与当前 Web Server，使用只读来源生成测试工作库。就绪检查使用 /health/ready，额外检查 /openapi.json 保持关闭。设备、Collector、Commander 集成单独裁决，未恢复旧三进程与浏览器联动。恢复离线 API 导出和双文件只读检查，未执行写入正式契约的生成命令。新增偏好参数、合并、清空、幂等和 CSRF 断言。冻结后未修改仓库测试及生产文件。

- wind-hub Conda 3.12.16 通过环境检查。基于该解释器新建独立 venv，Poetry 2.5.1 从锁文件安装。最初包装命令 PATH 中有空格，安装未执行，空环境 pip check 不计。修正后重装，先取 dev 和名为 all 的 extra，再补全所有 extras。Poetry 锁校验通过，存在元数据弃用提示。临时插件只用于导出。Node 由本机已有环境提供，Chromium 运行库使用本地 Conda 路径补齐。
- 原 Conda 和全 extras 新环境均通过 Ruff、格式、mypy --no-incremental src、26 个 import-linter 契约、RPC 生成比对及 typings Ruff。实际格式范围 952 个文件，mypy 477 个源文件。干净安装仅指定 --extras all 时 mypy 缺 11 处 OpenTelemetry 导入，pyproject.toml 第 57–63 行将 tracing 独立列出。使用 --all-extras 后复测通过。此处属于既有依赖组合差异。生产 Dockerfile 第 17 行的 --only main --extras all 导出中未带八个 Web 科学包。tracing.py 在启用 OTLP 时需要可选依赖，应按目标部署另测。
- dev、deploy/web.Dockerfile 和干净环境八项版本一致。interfaces.log 和 jobs_final.log 验证了实际调用。声明是使用子集，不能解释为库的完整签名。sklearn/linear_model.pyi 对任意 ArrayLike 固定预测 dtype，实测字符串标签返回字符串、float32 回归返回 float32，当前生产分别为整数标签和 float64。xlsxwriter.Worksheet、statsmodels.api.RegressionResults 等辅助类型并非都可以按声明路径从运行库导入，建议改用私有结构协议。PyArrow 行类型允许异构值，未放宽全局 mypy。Ruff 通过不能消除上述类型精度风险。
- 单独收集 3465 项。测试基准、重试、探针、模块、适配器与 Release 的选中集有交集，不加总。结果以各轮自己的退出码及 JUnit 为准。整套模块按串行顺序调度，构建和进程内探针有时间交叠。容量原始用例单独运行。额外 EE 负载与部分其他检查并行，不作为独占主机容量承诺。

## 独立缺陷裁决

### P0-01　FAIL

架构测试 4 项通过。对 04e364fb9 以旧允许区重算得到 23 处，boundaries.log 首 23 行逐文件列明新位置，后续为动态导入、别名及消息方法扫描。没有直接使用生成模块的新增 domain/application 文件。仍有以下语义边界问题。

|原文件，相对 src|复核|
|---|---|
|energy_evaluator/main.py|装配与服务注册，允许|
|EE adapters/inbound/business.py、common.py、rpc.py|分别进行来源映射、通用服务、业务 RPC 适配，允许|
|EE adapters/outbound/conditions.py、execution.py、history.py、ledger.py、queries.py|条件配置编译、执行订阅、历史读取、快照序列化、查询 DTO 属于适配职责。查询中也包含授权及分页逻辑，建议把范围策略与消息解包分开|
|EE infrastructure/service.py、ingestion.py、replay.py|运行配置装配、快照恢复、回放查询和状态持久化有适配用途。ingestion.py:182–224 封窗也构造事件，需分离|
|EE infrastructure/continuous.py、tracking.py、tasks.py|**FAIL**。continuous.py:211–235 在计算覆盖率和裁决的同一方法组装 rpc.EventDetail。tracking.py:157 将窗口计算输出直接写进消息。tasks.py:31、62、89–115 将 rpc.TaskState 作为内部可变任务状态和回执。整段 infrastructure 放行会掩盖这些耦合|
|Web rpc.py、stream.py|rpc.py:39、62 动态选择消息和存根。stream.py:27、159、270 解包观察流和订阅，传输用途成立|
|Web history.py、monitor.py、observations.py、replicate.py|直接引用已清除。监控及复制改用快照、身份转换及二进制重映射，保留跨配置模块私有接口依赖风险|
|Web energy.py、policies.py|**FAIL**。config_codec.py:8–10 原名再导出生成类型。energy.py:7、151、158–185 继续访问 HasField、WhichOneof。policies.py:32、95 直接做消息分支和序列化。config_codec 的快照解包及引用重写可保留，外层应取得本地业务对象|

另有既有间接访问，commander/application/config_manager.py:34 和 storage_service/application/runtime_config.py:29 通过 CurrentRuntimeConfig.config 调用 WhichOneof。建议缩小允许区，在适配层双向转换，由测试检查导入链及数据类型传播。未放宽断言。测试通过无法证明每个策略、复制引用、游标空值和恢复冲突分支都有独立业务断言。

### P1-01　PASS_WITH_LIMITATIONS

EM runtime_service 全部 19 项通过。原场景及重复探针见 em、timing1–3、named。800 kW 目标、500 kW 实测时 reference 与 deadband_target 均 GOOD、valid，计算与发布基准差值均 0 微秒。周期先等待试验 tick，再读取时标。Sample 独立拒绝未来 1 微秒、超龄和 BAD。未修改时间容差。真实控制设备反馈和试验故障全组合待验证。

### P1-02　PASS_WITH_LIMITATIONS

真实服务 14 项偏好测试通过。Mock 独立请求 20 次。两侧覆盖浅深色、zh-CN、0–4、空对象、未知字段、夹带 farm_id、null、布尔与越界，另测 CSRF、操作号复用和 PUT 清空。isolation 使用含两个风场的测试库，管理员和无授权只读用户设置不同偏好，重登、重启、管理库逐账号回读一致，越权选场返回 403。recovery 记录换载荷 409。页面端真实登录后通过同会话请求写入和读回，并做主题切换。未对每个布局逐像素或完整角色矩阵签字。

### P1-03　FAIL

原始 calculations.py 和 workers.py 保留。worker_check 接受明确 error 并要求无 metrics，验证超时、取消及子进程回收。jobs_final.py 使用 HTTPS TestClient 登录，将独立生成的冻结 dataset 直接置入临时库，后续走真实 HTTP 计划、提交、查询、Arrow 子进程、结果表、Arrow 下载、XLSX 导出及摘要校验。未把预置 dataset 视为真实 Storage 输入。首两次驱动对混淆矩阵误按标量解析、给载荷附加了多余 power 列，保留失败日志，按正确数据形态重新执行全部 14 项。中位数 63.5，1e250 标准差任务失败且无归档，谱峰 0.125 Hz、雨流 64、损伤 0.064 均正确。stress 记录时间错位、常量、缺样、非有限风速、极端输入等。

**新的生产代码边界缺陷。** 运行 material.py，129 点在 0 和 1000 kN·m 交替，slope=3、section_modulus_m3=1e307、reference_mpa=1e-307、reference_cycles=1000。所有值有限且为正。Decimal 计算 64 × (1000 / (1000 × 1e307 × 1e-307))³ / 1000 为 0.064，实际返回 0，数据库、Arrow、XLSX 均作为成功处理。compute.py:204–214 的 Python 浮点乘法先溢出为无穷大，再参与除法得到有限零值，最终 isfinite 无法识别。应检查材料物理范围和中间值，并增加成功归档前的数值一致性验证。极端输入用于边界诊断，未证明现场材料出现该量级。直接调用算法传无限参考周期也返回 0，HTTP 编码禁止非有限 JSON，单独区分。

### P1-04　FAIL，真实双引擎 BLOCKED

Deployment §8.4.12 要求按域核对角色与实例、保留失联状态及逐项回执。CLI 与脚本部署测试共 113 项通过。infra.py 绑定实际 default 引擎 ID，在仅含基础设施的计划中验证冲突端口、错误引擎、重复选择、外部实例、过期摘要均被拒。managed.py 单机两个固定摘要 Redis 实例，创建时 created/no，显式启动后 running/always、PING 成功，停止一台另一台不受影响，最终均 exited/no，ID 不变。未重启共享 Docker。

domain.py 使用模拟计划与引擎，检查三台登记含未选主机、伪造地址、重复主机、上下文、引擎与角色、旧摘要、非管理员。web_server/deployment.py:149–150 区分管理可达和观测未检查。未核实第二台受信任独立引擎，本机另一个上下文是 Windows 命名管道，不将别名或未授权环境视为第二台机器。

- deployment/service.py:118–174 仅列 Compose 标签容器。跨主机停止的同标识会拒绝，同机其他项目已停容器的同 SERVICE_ID 在模拟中放行。需明确存量归属再允许安装。
- service.py:586–588 检查的是管理进程文件系统，缺少目标主机路径及只读文件内容的独立核验。685 的 flock 也不能证明跨管理机互斥。建议对已授权引擎做受限路径检查和域级归属协调。
- web_server/deployment.py:96–110 同步查询，失联时不能从这条路径取得末次状态与重试时间。351–400 批量动作从绑定筛选并排除 Configuration，失败时只提供已完成主机文本，无法据此证明全部依赖、每个实例和阻断项可追踪。需补受控分阶段部署、失败回执和安全重试。未验证物理主机资源、启动就绪及跨主机故障迁移保护。

### P1-05　原用例 PASS，最终三档 PASS，候选 256 曾 FAIL，历史超时归因未闭合

4be8d6af 在途 64 原参数通过，见 prior-original.json。最终冻结版本再次独立执行，300 × 600 × 500、单分区、acks=all、幂等。180000 行全部确认，抽查 4 个完整样本 2000 点。计时 28.842810 秒，6240.72 行/秒，高于 2850，ACK P95/P99 为 4.836/6.000 ms。分母来自测试第 152–213 行，点数组预编码在计时外，包含发送、等待和停止。发布器没有启动 Storage。另跑 cross 两项真实 Kafka / TDengine 测试，验证确认、物理行、重放与 ISR 恢复。

首组诊断只绑定 4be8d6af。diag.py 对在途 64、128、256 依次采集序列化、入队、wait_drain、客户端发送、事件循环和 send_and_wait 的样本数、累积秒、P95/P99、最大值。64、128 通过，最长入队约 33.29、37.08 秒。256 在 40.01 秒超时，148194 次 send 调用并非全量确认。2409746 次 wait_drain、单次最长 0.030 秒，客户端 send 最长 0.058 秒。aiokafka 0.14.0 message_accumulator.py:391–429 的循环会扣除每次等待，出现排队者反复竞争、个别请求耗尽预算的现象。高并发探针会产生额外开销，累积并发等待不能作为墙钟。resources.log 为 Docker CPU、内存、块设备、网络及部分 ISR 日志。该组没有完整的 Broker 请求队列和逐时 ISR 指标，不能排除资源影响。建议在相同配额下追踪每个批次及排队顺序，对照无探针原用例，保留全部阈值。

最终冻结版本另用 broker.py 和 JMX 采集。按 64、128、256 顺序，三档均完成，速率分别为 6228.56、5724.848、4981.676 行/秒，ACK P95 为 4.573、6.707、6.662 ms，P99 为 6.168、9.684、9.604 ms。生产者 send 最长等待 28.885、31.426、36.109 秒，wait_drain 次数为 462806、1285322、2929472。15、16、19 次采样观察到的队列深度均为零，Produce 请求排队时间 P99 的最大值分别为 0、1、1 ms，最大排队时间分别为 1、3、11 ms。未观察到 ISR 收缩及副本不足。回收时监控连接断开。详见 metrics.log、jmx 系列日志和 observed。客户端排队竞争是较强线索，离散采样不能排除瞬时积压，也不能解释此前全部超时。

### P1-06　FAIL，带 Gateway Sink 的风场复制

Web_Server_软件设计_v1_2.md 第 967 行和 Web_App_页面设计规范_v1_2.md 第 3931 行对应的复制流程，在临时工作库内以管理员登录，使用当前摘要 If-Match 和新操作号向 POST /api/v1/admin/farms 提交以 simulation 为来源的复制，预期 201，实际 WEB_400，摘要未变化。farmcheck.py 普通来源复制的 10 个设备全部换号并禁用，幂等和过期摘要 409 验证通过，另测 EE 策略与标识映射。复制 simulation 后风场总数断言失败。farmreverse.py 交换顺序仍失败。farmcopy.py 直接进入 project.edit，得到 Gateway Sink target must belong to the same Farm as its Delivery。targetcopy 与 baselinecopy 分别使用本轮代码和 04e364fb9 的 Web Server 配合当前 Configuration 校验器，均复现。对照只替换 Web 目录，不能视作旧版全栈重测。farm、farmbaseline 分别因探针初始化和旧版导入错误作废。

src/web_server/replicate.py 第 11–46、60–64、67–100 行的归属映射缺少 inst_sink 和 inst_sink_ext_gateway，task_delivery 仅重映射 source_device_id，仍引用旧场网关。src/configuration_service/mutations.py 第 145–154 行阻止提交。建议分配新网关 Sink 标识，复制扩展并映射 gateway_id 和 Delivery 的 sink_id，仅复用可共享的非网关出口。保留现有跨场校验与回滚。未发现此次失败造成跨场写入。

## 镜像与运行边界

最终版本的集成构建在 grpcio 下载停滞、TAOS 下载超时后，第三次通过原 build_candidate.py。镜像为 sha256:87be1fcd0d765d162ea4007be4fc95780f6177d4c19ef1f6666676c5aa32b0f0。Web 前两次缺前置基础镜像，随后六次联网构建超时退出 124。临时 web-local.Dockerfile 仅将 pip 来源替换为本地固定版本 wheel，生成 sha256:ed2e464a5e7ad5dfe8cd182438bd492bc94ee87a1d8ebb4bc3d85fbb3c5da0dc。localimages.log 记录两者源码标签。webdocker_local.log 两次启动就绪及页面均为 200，匿名项目请求 401，两次停止退出 0。Web 官方联网构建 BLOCKED。仅有 default 本地引擎可用，desktop-linux 指向 Windows 管道，不作为第二台受信引擎。

## Storage 独立补测与回收

d2.sh 使用独立标记的 tdengine/tdengine:3.3.6.13，端口绑定 127.0.0.1:16471。开启宽表、容量和重启测试，test_tdengine_wide_probe.py 选中 80、通过 80，退出 0，507.45 秒，53 条警告保留于 d2.log。逐例见 junit.zip 中 final/d2.xml。该组补测不覆盖或改写 Storage 正式模块跳过项。运行后按容器 ID 回收实例和匿名卷。核对镜像 ID 后删除本轮三个构建标签。cleanup.log 记录回收后运行的两个既有 dc-ems 容器。未执行全局清理或重启宿主 Docker。

## 模块、系统和补充证据

**模块门禁 FAIL。** 8/12 准入。Core、Collector、Commander、Sink、工业网关、Data Generator、EM、Contracts 均为 YES。Configuration 的 106 项模块测试通过，real_service 选择为空。EE 有 15 项通过，适配器未选中且九项 TC 存在缺口。CLI-TC-06 的网段和工业端口批量检查未闭合。Storage 两轮分别跳过 113 和 95 项，按门禁阻塞。模块枚举外的 Deployment、Web Server 与 Web App 另测，Common 随 Core 及各服务用例覆盖。未执行无授权现场写入或额外无人值守长稳。

**System FAIL。** 跨模块 78 项中 31 通过、47 阻塞。完整 E2E 50 项中 2 通过、48 阻塞。安全 166 项中 148 通过、18 跳过。首轮 Sink 恢复失败在此次 System 未重现。INT、D12 均为 BLOCKED。未提供 WIND_HUB_INT_MANIFEST、WIND_HUB_D12_MANIFEST。attest_manifest.py 需要手动建成的隔离实栈、真实运行身份及 Configuration 摘要，模板中的占位端点和凭据引用无法证明接线。未将既有 dc-ems 当作测试资源。模拟 Modbus、ADS、IEC104 的服务测试不代表硬件 PLC 资格，硬件项 NOT_RUN。未完成真实源到全部三出口、独立设备反馈、未知控制结果不重发和完整异常恢复对账，生产控制与数据完整性均不能签字。

**EE　PASS_WITH_LIMITATIONS。** 逐项见 final-ee_map.tsv。独立 ee_monotonic.py 使用软件生成的 Kafka v3 业务行，30 台设备，每台 10 点，10 Hz 运行 6000 个采样周期，共 180000 行、180 万点。每台设备分配独立分区号，直接调用生产 Ingestion.consume，经窗口计算和 SQLite Ledger 事务，30 个检查点各为 6000，产生 8970 个事件。无页面、无 Storage 连接。首轮 ee_load 的 UTC 墙钟延迟不可采信。复测发现墙钟相对单调时钟增加 66.70 秒，改用起始 UTC 与单调时钟映射，窗口末端到提交 P99 为 135.13 ms，单次 consume P99 为 1.16 ms。此处没有 Kafka Broker 消费组和网络队列，不验证其队列峰值、溢出或丢包。重启及查询由 test_ingest、test_common 等测试分别验证。未补虚假的全覆盖台账。

**Web　FAIL。** npm ci、ESLint、vue-tsc、Vitest 74 文件 245 项、生产构建通过。默认 Playwright 两项验证会话中断、隐藏数据及重试，Mock 一项含 32 个路径，真实 HTTPS 一项含登录、真实偏好写入和 32 个路径，均通过。页面用主内容区标题和宽度断言。desktop 核验两种主题和四个桌面尺寸，共 256 个宽度记录，未发现整页溢出，16 条记录观察到 canvas。mobile 有 32 条移动路径和恢复 200。页面路径可进入不证明每个图表数据准确。健康部署、设备及分析绑定不全，能观察到 412/503。未逐项覆盖每个按钮、业务数据源、故障乱序、强制撤权和完整多风场矩阵。dev.py env --frontend 不受支持，改直接执行 npm 脚本。

Prettier 报 18 个既有文件。check:api 比较当前 FastAPI 离线生成结果，openapi.json 与 schema.d.ts 均漂移。首版独立路径比对为旧 44、运行时 82、字面相同 3，包含参数名的差异，不能把差集直接解释为缺失接口。此后仅移动测试目录，最终版本独立 check:api 仍失败。应逐个迁移调用方并明确遗留接口退役范围，再评审正式契约。未改动生产 OpenAPI 配置。

**设计和数据。** design.tsv 仅按章节与可提取编号建立定位索引，存在候选引用及多次出现的同一条款。rest.tsv 归一化路径参数，rpc.tsv 索引 90 个方法，不能由同名方法推断已完整实现。三份库只读检查均为 59 张表、完整性 ok、外键差错 0。未发现受测账号越权。跨库污染、控制副作用和并发发布恢复仍缺完整排除证据。未完成全量逐条语义审查、全套真实多机、每个工业协议和厂商端的端到端闭环。

## 发布与裁决

**Release FAIL。** 23393276a 的后端门禁选中 3035，2936 通过、0 断言失败、38 阻塞、61 跳过。全部阻塞源于 WIND_HUB_INT_MANIFEST 缺失。矩阵契约另有 17 项通过。标准种子、DCEMS 种子、测试结构、Ruff、格式、mypy、import-linter 和收集通过。仓库 Release 实际命令未包含 npm，Web 独立记录。上轮四个红例均通过，但架构断言的判定范围已变，未据此消除 P0。全量收集 3465 项，较上轮多 11 个偏好测试实例。

- 生产问题和设计冲突包括 EE 及 Web 消息边界、极端材料计算、部署远程路径及归属核验。优先修复数值归档和跨域预检，再收紧架构检查。未改变生产代码或正式验收条件。
- 测试与环境问题包括旧浏览器目录、遗留生成器、Poetry extra 差异、Web 格式及契约漂移、未选中的真实适配器、隔离环境和硬件缺口。三套浏览器已能实际执行，未声称完整覆盖工业控制 UI。
- 仍有未接入、预留或依赖实际服务的页面。未确认全部接口都具有完整业务实现。受测真实服务可运行，不能由 Mock 成功推导全系统可用。个别授权和数据库检查通过不排除跨场越权和跨库污染，未证明完整链路零丢失、零重复或控制结果可靠。
- 第七阶段和生产资格均为 NO。最小剩余工作为处理以上生产问题，修复 Web 契约与格式，补齐 Configuration、EE、CLI 和 Storage 未准入项，提供两台受信引擎、专属实栈与现场授权，独立核验三出口及控制反馈并在同一冻结版本重跑全部门禁。硬件资格独立，未因缺失硬件扩大软件门禁。合并决定留给后续裁决。

## 首轮判据复核表

源码、设计与工作区项针对 R1 候选到本轮最终被测的变化。模块项沿用门禁准入，独立缺陷仍按上文裁决。风险项 FAIL 表示问题仍存在，BLOCKED 表示所需条件未具备。硬件 PLC 为 NOT_RUN。未另行认定 P2 等级。

```ini
SOURCE_SHA_VERIFIED = PASS
REMOTE_HEAD_VERIFIED = PASS
WORKTREE_VERIFIED = PASS
FROZEN_DESIGN_UNCHANGED = PASS
PRODUCTION_SEMANTICS_UNCHANGED = PASS
ENVIRONMENT_READY = PASS_WITH_LIMITATIONS
PYTHON_312 = PASS
DEPENDENCY_LOCK = PASS
RPC_GENERATION = PASS
DATABASE_SCHEMA = PASS_WITH_LIMITATIONS
DATABASE_INTEGRITY = PASS
RUFF_CHECK = PASS
RUFF_FORMAT = PASS
MYPY_STRICT = PASS
IMPORT_LINTER = PASS
TEST_STRUCTURE = PASS
TEST_COLLECTION = PASS
STATIC_CHECK = PASS_WITH_LIMITATIONS
DESIGN_TRACEABILITY = PASS_WITH_LIMITATIONS
CONTRACT_CONSISTENCY = FAIL
ALL_MODULES_ACCEPTED = FAIL
CORE = PASS
COMMON = PASS_WITH_LIMITATIONS
CONTRACTS = PASS
CONFIGURATION_SERVICE = BLOCKED
COLLECTOR = PASS
SINK_SERVICE = PASS
STORAGE_SERVICE = BLOCKED
COMMANDER = PASS
ENERGY_MANAGER = PASS
ENERGY_EVALUATOR = FAIL
INDUSTRIAL_GATEWAY = PASS
DATA_GENERATOR = PASS
DEPLOYMENT = FAIL
CLI = FAIL
WEB_SERVER = FAIL
WEB_APP = FAIL
WEB_APP_BUILD = PASS
WEB_APP_UNIT = PASS
WEB_APP_MOCK_E2E = PASS_WITH_LIMITATIONS
WEB_APP_REAL_E2E = PASS_WITH_LIMITATIONS
WEB_APP_VISUAL_REVIEW = PASS_WITH_LIMITATIONS
MOCK_SERVER_CONTRACT = PASS_WITH_LIMITATIONS
REAL_ADAPTER = PASS_WITH_LIMITATIONS
REAL_INTEGRATION = BLOCKED
REAL_MULTI_PROTOCOL = BLOCKED
REAL_CONTROL_LOOP = BLOCKED
REAL_EM_TRIAL = BLOCKED
REAL_EE_EVALUATION = BLOCKED
REAL_STORAGE = PASS_WITH_LIMITATIONS
REAL_DEPLOYMENT = BLOCKED
REAL_E2E = BLOCKED
FAULT_INJECTION = PASS_WITH_LIMITATIONS
RESTART_RECOVERY = PASS_WITH_LIMITATIONS
DATA_INTEGRITY = FAIL
AUTHORIZATION_ISOLATION = PASS_WITH_LIMITATIONS
PERFORMANCE_BASELINE = PASS_WITH_LIMITATIONS
RESOURCE_CLEANUP = PASS
TEST_COVERAGE_GAPS = FAIL
REMAINING_P0 = FAIL
REMAINING_P1 = FAIL
REMAINING_P2 = NOT_RUN
REMAINING_PRODUCTION_DEFECTS = FAIL
ENVIRONMENT_BLOCKERS = BLOCKED
SYSTEM_GATE = FAIL
RELEASE_GATE = FAIL
READY_FOR_PHASE_7 = FAIL
PRODUCTION_READY_RECOMMENDATION = FAIL
MERGE_EXECUTED = NO
PR_CREATED = NO
```
