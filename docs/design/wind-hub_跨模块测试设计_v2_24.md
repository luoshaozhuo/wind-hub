<h1 class="title">wind-hub 跨模块测试设计</h1>

<p class="subtitle">v2_24 · 20261221 · wind-hub 跨模块测试设计</p>

<style>
body {
  font-family: "Microsoft YaHei";
  font-size: 16px;
  line-height: 1.75;
  color: #24292f;
}
.title {
  font-family: "Microsoft YaHei";
  font-size: 32px;
  line-height: 1.30;
  font-weight: 700;
  text-align: center;
}
.subtitle {
  font-family: "Microsoft YaHei";
  font-size: 18px;
  line-height: 1.50;
  font-weight: 400;
  text-align: center;
}
h1 {
  font-family: "Microsoft YaHei";
  font-size: 28px;
  line-height: 1.40;
  font-weight: 700;
}
h2 {
  font-family: "Microsoft YaHei";
  font-size: 22px;
  line-height: 1.40;
  font-weight: 700;
}
h3 {
  font-family: "Microsoft YaHei";
  font-size: 18px;
  line-height: 1.50;
  font-weight: 700;
}
h4 {
  font-family: "Microsoft YaHei";
  font-size: 16px;
  line-height: 1.50;
  font-weight: 700;
}
p, li {
  font-family: "Microsoft YaHei";
  font-size: 16px;
  line-height: 1.75;
}
.figure-caption,
.formula-caption {
  font-family: "Microsoft YaHei";
  font-size: 14px;
  line-height: 1.50;
  font-weight: 600;
  text-align: center;
  margin: 0.65em 0 0.35em 0;
}
.table-caption {
  font-family: "Microsoft YaHei";
  font-size: 13px;
  line-height: 1.40;
  font-weight: 500;
  text-align: center;
  margin: 0.65em 0 0.35em 0;
}
.mermaid,
.mermaid text,
.mermaid .label {
  font-family: "Microsoft YaHei" !important;
  font-size: 14px !important;
  line-height: 1.20;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-family: "Microsoft YaHei";
  font-size: 13px;
  line-height: 1.45;
}
table th,
table th p,
table th li {
  font-family: "Microsoft YaHei";
  font-size: 13px;
  line-height: 1.40;
  font-weight: 600;
}
table td,
table td p,
table td li,
table td strong,
table td b {
  font-family: "Microsoft YaHei";
  font-size: 13px;
  line-height: 1.45;
  font-weight: 400;
}
table th,
table td {
  padding: 0.40em 0.60em;
  vertical-align: top;
}
code, pre {
  font-family: "Cascadia Code";
  font-size: 14px;
  line-height: 1.50;
}
p code, li code, td code {
  color: #24292f;
  background: #f3f4f6;
  padding: 0.08em 0.28em;
  border-radius: 3px;
}
pre {
  color: #c9d1d9;
  background: #0d1117;
  padding: 1em;
  border-radius: 6px;
  overflow-x: auto;
}
pre code {
  color: inherit;
  background: transparent;
  padding: 0;
}
.hljs-comment, .hljs-quote,
.token.comment, .token.prolog, .token.doctype, .token.cdata {
  color: #8b949e;
  font-style: italic;
}
.hljs-keyword, .hljs-selector-tag, .hljs-literal,
.token.keyword, .token.boolean { color: #ff7b72; }
.hljs-string, .hljs-doctag, .hljs-regexp,
.token.string, .token.char, .token.regex { color: #a5d6ff; }
.hljs-number, .token.number { color: #79c0ff; }
.hljs-title, .hljs-function, .token.function { color: #d2a8ff; }
.hljs-title.class_, .hljs-type, .hljs-built_in,
.token.class-name, .token.builtin { color: #ffa657; }
.hljs-variable, .hljs-attr, .hljs-property,
.token.variable, .token.property, .token.attr-name { color: #7ee787; }
.hljs-operator, .hljs-punctuation,
.token.operator, .token.punctuation { color: #c9d1d9; }
</style>

---


**分册使用说明。** 本文为[系统验收测试设计 v3.0](wind-hub_系统验收测试设计_v3_0.md)的必测用例分册。沿用原路径和全部编号。总册第3～15章补充本分册，最终资格取两册全部适用条件的交集。原文涉及的单轮、增量、延期和能力探索只限定对应试验，不削减最终验收分母。

**文档定位：** 本文件是 wind-hub **唯一全链路联合测试设计**，同时覆盖 Data Generator、Gateway、Collector、NATS/JetStream、Sink、Redis、Kafka、Storage、TDengine 、EM、EE、Web Server 和第三方 DCEMS 的真实数据、评价与控制闭环。

**核心测试方式**：先完成模块独立验收，再完成真实分段集成（INT），最后完成完整 E2E 和联合系统验收。现场控制对象为 PLC；开发期间由 **Gateway G2 + Data Generator 共同模拟 PLC**。PLC 侧必须覆盖 Modbus TCP、IEC 104、ADS 多工业协议源与控制执行。Sink 有三条并行支路：① 经 **同一个 Modbus Gateway G1** 向 DCEMS 提供测量并接收 DCEMS 的 Modbus 写控制，G1 再转发给 Commander；② 经 Redis 向 EnergyManager 提供数据，EM 经正式内部接口向 Commander 提交控制；③ Kafka 业务值供 EE 独立消费，同一 Kafka 集群可另由 Storage 消费并写入 TDengine。DCEMS 和 EM 是替代控制方案，不相互串联；Commander 的最终对象均为 PLC。不得将独立局部实验拼接为一次全链路 PASS。

本文件定义全链路联合测试场景、观测边界和通过条件。执行以当轮真实源码 SHA、镜像摘要、SQLite 当前配置、Docker 网络/容器、合法 DCEMS 镜像及许可为依据；各场景执行与验证采用与被测业务实现相互独立的观测工具和参考数据。第三方 Vendor 源码与发布镜像不可修改。



**全链路真实容器门禁（强制）：**所有参与跨模块与完整 E2E 的 wind-hub 进程（Configuration、DG、G1/G2、Collector、Sink、Storage、Commander、EnergyManager、EnergyEvaluator、Web Server、CLI）均由真实 OCI 镜像启动；NATS/JetStream、Kafka、Redis、TDengine 必须启动其真实第三方服务容器；涉及 DCEMS 的场景必须启动未修改的真实 DCEMS Server 及必要依赖容器，具备合法许可证和真实工业协议接口。测试观察者可以使用独立协议/数据库客户端读取、抓包及对账，但不得作为任何被测业务服务或最终业务消费者的替身。完整链路禁止 Mock/Fake/Stub、内存替身、伪 Server、直接写中间件/终端旁路、替代 DCEMS 算法或模拟控制结果；分段跨模块测试同样禁止以测试替身替换任何参与的实际模块及第三方服务。Unit Test 使用替身的结果不得计入跨模块或 E2E PASS。缺少真实镜像、许可、依赖、配置、工业网络或可观测终端时必须如实 BLOCKED/NOT_RUN，保留验收分母。

## 目录

- 1. 全链路测试范围与强制要求
  - 1.1 三个强制末端
    - 1.1.1 PLC 设备边界与两条控制方案
  - 1.2 全链路统一测试约束
    - 1.2.1 EnergyManager 控制闭环的独立强制验收
  - 1.3 跨模块与系统验收的责任边界
  - 1.4 强制真实容器门禁
  - 1.5 系统级测试原始需求与异常门禁
- 2. 联合测试用例与业务场景
  - 2.1 Level 0 系统上下文图
  - 2.2 完整业务用例及场景
    - 2.2.1 XMOD-UC-001 G2→Collector→NATS→Sink
    - 2.2.2 XMOD-UC-002 Configuration→业务服务显式 Reload
    - 2.2.3 XMOD-UC-003 Sink→Kafka→Storage→TDengine
    - 2.2.4 XMOD-UC-004 G1→Commander→G2→DG
    - 2.2.5 E2E-UC-001 DG 同源 DCEMS/Redis/TDengine 三出口
    - 2.2.6 E2E-UC-002 DCEMS AGC/AVC/PFR 控制与反馈
    - 2.2.7 E2E-UC-003 真实容器安装与 CLI/Compose 等价
    - 2.2.8 E2E-UC-004 全链共同负载能力测量
    - 2.2.9 E2E-UC-005 全链故障与长稳
    - 2.2.10 E2E-UC-006 EnergyManager 真实控制闭环
    - 2.2.11 E2E-UC-007 双控制路径授权与隔离
    - 2.2.12 E2E-UC-008 在线评价与试验管理
  - 2.3 EnergyManager与DCEMS场景追溯
- 3. 数据与控制闭环
  - 3.1 三个出口的统一数据流
  - 3.2 反向控制路径
  - 3.3 EnergyManager 控制闭环与真实边界
- 4. 跨模块协作测试
  - 4.1 跨模块分段测试矩阵
  - 4.2 先分后总测试执行约束
- 5. 测试执行与证据工程
  - 5.1 测试执行与职责
  - 5.2 测试实现与数据映射
  - 5.3 独立证据采集
- 6. 真实容器环境与启动
  - 6.1 运行资源
  - 6.2 网络与隔离
  - 6.3 生命周期与状态验收
  - 6.4 资源启动及独立验收责任
- 7. 接口契约互操作验收
  - 7.1 Common与专用接口互操作
  - 7.2 CLI与Configuration接口测试
- 8. 专项测试与测量方法
  - 8.1 独立真值
  - 8.2 三出口统一对账
  - 8.3 独立观察与反例测试
  - 8.4 基于实测的容量与可靠性基线
  - 8.5 业务场景与测试 ID
  - 8.6 E2E 专项验证与验收条件
  - 8.7 测试设计与实现映射证据
  - 8.8 多采样率及可靠性组合
  - 8.9 DCEMS 功能级验收矩阵与故障验证
  - 8.10 EnergyManager 故障与性能量化
  - 8.11 PLC 多工业协议覆盖
- 9. 测试配置与环境基线
  - 9.1 配置单一权威与生效语义
  - 9.2 运行前锁定的真实配置
- 10. 测试用例与准入裁决
  - 10.1 数据全链路场景
  - 10.2 用例测试与验收
    - 10.2.1 XMOD-TC-001-01 G2→Collector→NATS→Sink
    - 10.2.2 XMOD-TC-002-01 Configuration→业务服务显式 Reload
    - 10.2.3 XMOD-TC-003-01 Sink→Kafka→Storage→TDengine
    - 10.2.4 XMOD-TC-004-01 G1→Commander→G2→DG
    - 10.2.5 E2E-TC-001-01 DG 同源 DCEMS/Redis/TDengine 三出口
    - 10.2.6 E2E-TC-002-01 DCEMS AGC/AVC/PFR 控制与反馈
    - 10.2.7 E2E-TC-003-01 真实容器安装与 CLI/Compose 等价
    - 10.2.8 E2E-TC-004-01 全链共同负载能力测量
    - 10.2.9 E2E-TC-005-01 全链故障与长稳
    - 10.2.10 E2E-TC-006-01 EnergyManager 真实控制闭环
    - 10.2.11 E2E-TC-007-01 双控制路径授权与隔离
    - 10.2.12 E2E-TC-008-01 在线评价与试验管理
  - 10.3 DCEMS 控制闭环测试矩阵
  - 10.4 Storage 专项全链路验证
  - 10.5 Redis 专项全链路验证
  - 10.6 完整链路验收边界及阻断处理
  - 10.7 Storage 真实落地专项矩阵
  - 10.8 DCEMS 工业协议接口与模型能力验收
  - 10.9 EnergyManager 真实控制全链路专项验收
  - 10.10 证据分母与状态
  - 10.11 全链路及生产准入条件
    - 10.11.1 EnergyManager 验收裁决与完整性
    - 10.11.2 全套生产代码准入最终裁决
  - 10.12 系统级需求—用例—场景—测试双向追溯
  - 10.13 统一验收分母与故障判据

# 1. 全链路测试范围与强制要求

**跨模块配置一致性验收。** Configuration 在同一 SQLite 读事务中对全部正式业务 View 规范化计算唯一全局 `config_hash`。测试必须验证：不同 Service 在同一配置快照下取得相同 Hash；任意正式业务 View 数据变化导致全局 Hash 正确变化；整库 Restore 后新 Hash 与 View 内容一致；配置加载失败/需重启时模块保留原活动 Hash；显式 Reload 成功后模块上报新 Hash；CLI `config status` 的 SYNCED/OUTDATED/UNKNOWN 判定正确；跨无关业务 View 的变更也按全局 Hash 判定 OUTDATED。仅数据库 Schema 版本 `meta_db_version.version` 承担结构兼容性，禁止使用 `meta_config_revision`、配置 CAS 及模块专属 Hash。配置更新不自动 Reload。需检查旧契约 `config_revision` 字段迁移、Proto 保留字段号与原有业务级 expected_revision 的区分。

**软件范围。** 实体设备资格另行报告。三个出口、两条控制方案、三种设备协议与真实第三方依赖按总册第3章执行，软件未验证的分支不得转列硬件。

## 1.1 三个强制末端

<p class="table-caption">表 1-1 三个强制末端</p>

| 末端 | 必须贯通的整条实际链路 | 最终证明 |
|---|---|---|
| FL-DCEMS | Data Generator → 源 Gateway Task → Collector → NATS → Sink → Gateway1 → **DCEMS** | DCEMS 真实工业协议消费、实际设备/场站值与源真值一致；控制场景返回 DG 物理反馈 |
| FL-REDIS | Data Generator → 源 Gateway Task → Collector → NATS → Sink → **Redis** | Redis 独立客户端读回正确设备/点、值、时间与覆盖规则 |
| FL-TD | Data Generator → 源 Gateway Task → Collector → NATS/JetStream → Sink → Kafka → Storage → **TDengine** | TDengine 独立 SQL + Storage 正式查询读回物理持久化数据，含等级、质量、时间、身份和可靠确认 |

这三项不是三个只测尾端的局部 Integration 测试，**都必须包含同一个真实源以及完整公共上游**。三条数据末端均按当前 Compose 的业务服务选择集纳入统一 E2E 验收，不能用 DCEMS 实测结果代替 Redis/TDengine，也不能用 Kafka ACK 代替最终 TDengine 持久化。

### 1.1.1 PLC 设备边界与两条控制方案

**生产边界**：Collector 从真实 PLC 的工业协议点采集，Commander 面向真实 PLC 下发指令。现场协议范围为 Modbus TCP、IEC 60870-5-104（IEC 104）和 ADS；逐协议读、写能力分别以冻结设计及真实实现为准。

**开发测试边界**：**G2 + DG 共同构成模拟 PLC**，G2 承担工业协议服务端/映射，DG 承担设备动力学模型、状态更新和执行反馈。G2 或 DG 单独成功、协议 ACK 成功，不等于 PLC 已执行；必须将控制请求发送至 G2，经 DG 状态变化，并通过 G2→Collector 再次采样证明闭环。

**第三方边界**：DCEMS 的输入、输出均经**同一 Modbus Gateway G1**。Sink→G1 写入测量；DCEMS 通过 Modbus 读 G1 测量并将控制目标写回 G1；G1 转换并经正式接口提交 Commander。不存在 DCEMS→Commander 直接调用。G1 的场站 Modbus 接口不随 PLC 的 Modbus/IEC 104/ADS 协议变化而改变。

**内部方案**：EM 通过 Sink→Redis 获取实时测量与设备状态，经正式控制接口直接向 Commander 提交目标。DCEMS 和 EM 均受同一 Commander 授权、幂等、Fencing 和 UNKNOWN 约束；同设备不得无授权双主站并发写入。**Storage 仅是 Sink 的下游存储支路**，不处于能量控制路径。

<p class="table-caption">表 1-2 设备角色、协议与执行结果证据</p>

| 角色 | 生产环境 | 开发测试环境 | 实际可验证的终局 |
|---|---|---|---|
| PLC/工业协议源 | 现场 PLC：Modbus TCP、IEC 104、ADS | G2 工业协议接口 + DG 模型 | 源样本、执行后的 DG 状态及再次真实采集 |
| DCEMS 控制适配 | 同一个 G1 Modbus 接口 | 同一个 G1 Modbus 接口 | DCEMS 实际 Modbus 读/写、G1→Commander 受理与拒绝 |
| EM 控制适配 | Sink→Redis→EM | 同一路径 | EM 周期输入、目标、Commander 请求及设备反馈 |
| 存储 | Sink→Kafka→Storage→TDengine | 真实服务容器 | SQL 实际持久化、身份、时间、质量、查询一致性 |

## 1.2 全链路统一测试约束

1. 不使用测试程序直接写 Redis、Kafka、TDengine 或 Gateway1 的最终值来冒充全链路；正常测试激励仅作用于 DG 模型或真实外部源。
2. 每轮设置唯一 run_id、设备/测点集合、时间窗口和可辨认的阶跃/波形。保存源记录、实际 Collector 样本、Sink 转发和三个末端独立读回，保证每条 PASS 可以回溯到**同一次源激励**。
3. DCEMS 控制必须由其真实 Server/算法产生，再经真实工业协议写入，不能由测试客户端替代。Gateway 受理/协议 ACK 不等于模型最终执行。
4. 采用同一个 Configuration SQLite 当前配置；不再使用 YAML 版本闭包、Publish、Candidate、Bundle、配置广播和本地 Snapshot。独立启动 Configuration，CLI 不能启停/Reload Configuration。
5. 所有 wind-hub 服务在 Docker 容器中，业务服务仅以 SERVICE_ID 和 CONFIGURATION_ENDPOINT 冷启动。测试同时验证手动 Docker/Compose 和 CLI 部署等价性，CLI --all 排除 Configuration。
6. DCEMS 原始源码和镜像不可变；需要合法授权和隔离数据库。缺镜像/许可/真实功能时明确 BLOCKED，不能修改 Vendor 让测试“通过”。
7. 三末端必须分别有完整源到末端证据及报告；若任一必测出口未通过，**FULL_CHAIN_PASS=NO**。

### 1.2.1 EnergyManager 控制闭环的独立强制验收

**强制执行边界：**EnergyManager 必须从统一 OCI 发行镜像真实启动，Common 九项 RPC 与六项专用 Unary 接口均须由其真实服务注册并通过授权校验。任何服务、协议适配、运行环境或真实对端不具备时，对相应完整闭环标记 BLOCKED/NOT_RUN，不得用测试替身降低必测范围。

在三个原有**数据末端**之外，新增 `FL-EM-CTRL` 控制闭环：Data Generator → G2 → Collector → NATS → Sink → Redis → EnergyManager → Commander → Gateway G2 → Data Generator/设备反馈。该链路不取代原有 FL-DCEMS、FL-REDIS、FL-TD，也不能以仅验证 EnergyManager 算法输出代替真实执行结果。EnergyManager、DCEMS 可以分别发起控制需求，所有设备写入均受 Commander 权限、幂等、Fencing 和未知状态约束。

<p class="table-caption">表 1-3 EnergyManager 控制闭环的独立强制验收（强制分支、前置数据与业务目标）</p>

| 强制分支 | 前置数据与业务目标 | 验收权威 |
|---|---|---|
| FL-EM-CTRL | Redis 的实际设备状态、Config 有效闭包、AGC/AVC/PFR/INR/PVR 合法目标 | EnergyManager 逐轮数据、Commander 逐条请求结果、G2/DG 模型或设备的独立测量反馈 |
| FL-EM-COEXIST | EnergyManager 与 DCEMS 控制通路同时存在 | 两路控制请求的设备级权限、冲突仲裁、状态与审计，不允许绕过 Commander |
| FL-EE | 实际采集经 Sink 与 Kafka 进入 EE，Web 经授权读取 | 分区位点、原始测量、规则快照、事件与试验执行证据可关联 |

不支持相关模式或真实外部输入时，应根据冻结能力/配置记录 NOT_APPLICABLE 或 BLOCKED，不得用 Mock 调用虚构通过。

## 1.3 跨模块与系统验收的责任边界

**统一规则的权威来源是《软件设计模板》第 2.8 节，模块独立测试与验收由各模块软件设计第 10 章规定。** 本文仅定义 `tests/cross_module/` 与 `tests/e2e/` 中真实业务模块协作、故障恢复、容量与系统生产准入条件，不再承担通用模块验收规则的制定。

各业务模块的 unit/module 用例在其生产装配、公开接口、资源安全和本模块 Adapter 真实协议能力范围内独立验收；允许对上下游**其他业务模块**使用严格遵守冻结接口契约的替身，其他模块或完整系统尚未就绪不得单独阻断模块通过及下一模块开发。模块 TC 与本文件的系统 TC 各自登记独立分母、nodeid、范围 marker 和执行证据，禁止通过跨模块 PASS 抵消单模块缺陷，或通过模块 Fake 证据宣称跨模块 PASS。

**本文件执行门禁**：顺序为模块独立→分段 INT→三项业务 E2E→同源联合 E2E→系统可靠性/容量/部署。分段 cross_module 必须真实运行所有被验证的业务模块和必经中间件；完整 E2E 必须真实运行源至末端及两条控制闭环（控制权按设备独占分时验证）。测试观察者可使用独立工业协议客户端、数据库查询与抓包工具，但不能替代受测业务模块，也不得直接向中间存储写入伪造上游结果。分段 PASS 只证明指定协作契约，不能推定完整 E2E PASS；全部必要模块及系统门禁通过才可能批准生产部署。

**验收归属示例**：EnergyManager 的 EM 的 TC-01～05 仅归 `tests/energy_manager/`，可使用 Configuration/Redis/Commander/设备契约替身；真实 Commander→Gateway→设备控制反馈归本文件相应分段或 E2E 用例。Sink 的 Kafka Producer→Broker 交付确认属于 Sink 模块 Adapter 验收，Sink→Storage→TDengine 真实联合落库属于本文件；同一模块的多实例资源所有权属于其模块设计责任，跨 Configuration/CLI/多服务的部署治理另依各模块责任和系统级验收判定。

## 1.4 强制真实容器门禁

正式完整链路用例采用 `NO_MOCK_FULL_CHAIN` 门禁：真实 DG→G2→Collector→NATS/JetStream→Sink 产生同源刺激；Sink 同时写入 Redis、经 G1 Modbus 到 DCEMS、经 Kafka/Storage 到 TDengine；DCEMS 真实 Vendor 控制经 G1→Commander→G2 到 DG；EnergyManager 读取同一真实采集链到 Redis 的状态，生成独立逐机 P/Q 经 Commander→G2 到 DG。两套控制闭环分别验证 DG 物理变化重新通过公共采集链和三个出口读回。进程/容器清单、镜像摘要、工业网络抓包、源 run_id/sequence 与末端读回缺失时一律不能判 PASS。Mock/Fake/Stub、直接注入 Redis/Kafka/Modbus、模拟 Vendor 控制均不可替代其中任一环节。

分段跨模块测试同样禁止以Mock、Fake、Stub、测试内存Broker或伪Vendor Server替换任何必经被测服务；Unit Test替身证据不得计入Cross-module/E2E PASS。


## 1.5 系统级测试原始需求与异常门禁

<p class="table-caption">表 1-4 系统级原始需求索引</p>

| 需求 ID | 目标 | 输入与运行前置 | 输出、异常与恢复的独立验收 |
|---|---|---|---|
| XMOD-UR-01 | 全部参与链路必须真实启动 | 实际 wind-hub 业务镜像及 NATS/Redis/Kafka/TDengine 与 DCEMS Vendor Server/依赖容器、授权和工业网络 | 全部参与容器镜像ID/进程与依赖READY、独立真实观测；缺失任何必经组件 BLOCKED，不允许Mock/Fake/Stub、Lite Broker、旁路写入 |
| XMOD-UR-02 | 同源三数据出口对账 | 同一DG run_id、设备/点、采样时标和Golden Data | DCEMS真实工业消费、Redis独立读回、Kafka→Storage→TDengine独立SQL与正式查询一致；任一出口缺失FULL_CHAIN_PASS=NO |
| XMOD-UR-03 | 真实 DCEMS 工业控制闭环 | 合法 Vendor Server 算法/操作、G1工业协议、Commander与G2设备模型 | 真实控制发令、授权、I/O执行及DG物理反馈重新采集；协议ACK或客户端代替发令不得PASS |
| XMOD-UR-04 | EnergyManager控制闭环 | 采集链→Redis真实状态、有效控制目标及正式授权 | 周期、逐机P/Q、Commander状态、G2/DG物理反馈及下一次采样可关联；UNKNOWN不可盲重发 |
| XMOD-UR-05 | DCEMS与EnergyManager控制权隔离 | 两个真实控制系统及Commander正式设备权限/Fencing | 无权或旧请求拒绝且设备无副作用；未定义同时授权时不得两主站写同设备 |
| XMOD-UR-06 | 配置与部署生效一致性 | 唯一Configuration数据库/全局View Hash、CLI、Docker Compose与各业务服务 | 容器真实READY与活动Hash可核；Restore不自动Reload，合法显式Reload原子生效；Configuration独立于CLI生命周期 |
| XMOD-UR-07 | 故障恢复与可靠交付 | 运行中真实网关、消息、数据库、配置和控制依赖的故障注入 | 不伪新、不静默丢可靠消息、不越权控制；恢复后在新采样窗口独立核对三出口、控制及持久化 |
| XMOD-UR-08 | 真实共同负载能力测量 | 正式批准设备/点/频率工况、真实全链资源/统计窗口 | 测吞吐、P50/P95/P99、CPU/RSS、积压、错误与安全约束，实测上限及不确定性；不预设无依据的性能达标 |
| XMOD-UR-09 | 公共及专属RPC真服务互操作 | 全部适用 Common 九项、Configuration和模块专属接口、真实授权请求 | 真实Descriptor及业务输出、Watch首帧/推送/Gap/取消、错误/超时与配置Hash一致；缺接口NOT_IMPLEMENTED并阻断相关E2E |
| XMOD-UR-10 | 评价与管理隔离 | 实际控制、独立消费、工作库发布、Web 会话 | 实测结果可复算、管理与控制权限不串用、缺口可见且生产控制未受阻 |

上述每项需求均要求真实容器、真实通信及独立测量证据；异常阻断项修复后，应以新的真实刺激和完整链路重新验证恢复，不得通过测试替身转成 PASS。

# 2. 联合测试用例与业务场景

## 2.1 Level 0 系统上下文图

总册表12-1的系统任务按原用例关联，沿用本章异常与恢复要求。

本测试系统以全部必经真实业务服务与第三方容器为被测对象，仅对Data Generator模型或授权外部源注入真实激励，使用独立协议客户端和数据库客户端采集最终证据，不承担任何被测模块业务职责。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  OP["独立测试执行者"] -->|"真实启动、激励、故障注入"| SYS["0 跨模块联合测试"]
  IN["真实OCI镜像、配置及许可"] --> SYS
  SYS -->|"实际Docker/Compose容器"| RUN["wind-hub/中间件/DCEMS"]
  SYS -->|"独立观测"| OUT["DCEMS、Redis、TDengine与设备反馈"]
  SYS -->|"可复核结果"| REPORT["验收报告"]
```

<p class="figure-caption">图 2-1 跨模块测试系统Level 0上下文图</p>

## 2.2 完整业务用例及场景

<p class="table-caption">表 2-1 正式UC/SC/TC索引</p>

| UC | 目标 | 系统级 UR | SC | TC |
|---|---|---|---|
| XMOD-UC-001 | G2→Collector→NATS→Sink | XMOD-UR-01、XMOD-UR-02 | XMOD-SC-001 | XMOD-TC-001-01 |
| XMOD-UC-002 | Configuration→业务服务显式 Reload | XMOD-UR-01、XMOD-UR-06、XMOD-UR-09 | XMOD-SC-002 | XMOD-TC-002-01 |
| XMOD-UC-003 | Sink→Kafka→Storage→TDengine | XMOD-UR-01、XMOD-UR-02、XMOD-UR-07 | XMOD-SC-003 | XMOD-TC-003-01 |
| XMOD-UC-004 | G1→Commander→G2→DG | XMOD-UR-01、XMOD-UR-03 | XMOD-SC-004 | XMOD-TC-004-01 |
| E2E-UC-001 | DG 同源 DCEMS/Redis/TDengine 三出口 | XMOD-UR-01、XMOD-UR-02 | E2E-SC-001 | E2E-TC-001-01 |
| E2E-UC-002 | DCEMS AGC/AVC/PFR 控制与反馈 | XMOD-UR-01、XMOD-UR-03 | E2E-SC-002 | E2E-TC-002-01 |
| E2E-UC-003 | 真实容器安装与 CLI/Compose 等价 | XMOD-UR-01、XMOD-UR-06、XMOD-UR-09 | E2E-SC-003 | E2E-TC-003-01 |
| E2E-UC-004 | 全链共同负载能力测量 | XMOD-UR-01、XMOD-UR-08 | E2E-SC-004 | E2E-TC-004-01 |
| E2E-UC-005 | 全链故障与长稳 | XMOD-UR-01、XMOD-UR-07 | E2E-SC-005 | E2E-TC-005-01 |
| E2E-UC-006 | EnergyManager 真实控制闭环 | XMOD-UR-01、XMOD-UR-04、XMOD-UR-09 | E2E-SC-006 | E2E-TC-006-01 |
| E2E-UC-007 | 双控制路径授权与隔离 | XMOD-UR-01、XMOD-UR-05 | E2E-SC-007 | E2E-TC-007-01 |
| E2E-UC-008 | 在线评价与试验管理 | XMOD-UR-10 | E2E-SC-008 | E2E-TC-008-01 |

### 2.2.1 XMOD-UC-001 G2→Collector→NATS→Sink

<p class="table-caption">表 2-2 XMOD-UC-001 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | XMOD-UC-001；XMOD-SC-001（XMOD-SC-001-N 正常、XMOD-SC-001-E 异常、XMOD-SC-001-R 恢复）；XMOD-TC-001-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-02 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 固定 G2 场景/已启用双通道；真实 G2、Collector、NATS、Sink，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | DG 发采样事件，经 G2/Collector 到 Sink |
| 异常及恢复 | 失联、不合法质量不得编造 GOOD/丢失可靠 ACK；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | 设备/质量/时间/批次身份一致 |
| 测试环境/映射证据 | cross_module/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.2 XMOD-UC-002 Configuration→业务服务显式 Reload

<p class="table-caption">表 2-3 XMOD-UC-002 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | XMOD-UC-002；XMOD-SC-002（XMOD-SC-002-N 正常、XMOD-SC-002-E 异常、XMOD-SC-002-R 恢复）；XMOD-TC-002-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-06、XMOD-UR-09 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 整库合法恢复、相同/变化全局 View Hash、无关服务 View 变化、非法文件；Configuration + 业务服务，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | RestoreDatabase 后显式调用业务 ReloadConfig，查询 GetConfig |
| 异常及恢复 | 不自动 Reload，失败不可半生效；Hash 不可读取时 UNKNOWN；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | Configuration 全局 Hash 和模块实际生效全局 Hash 可独立读取；SYNCED/OUTDATED/UNKNOWN 可复验 |
| 测试环境/映射证据 | cross_module/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.3 XMOD-UC-003 Sink→Kafka→Storage→TDengine

<p class="table-caption">表 2-4 XMOD-UC-003 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | XMOD-UC-003；XMOD-SC-003（XMOD-SC-003-N 正常、XMOD-SC-003-E 异常、XMOD-SC-003-R 恢复）；XMOD-TC-003-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-02、XMOD-UR-07 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 可靠消息、混合设备、数据库故障；真实 Kafka、TDengine、Sink、Storage，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | 交付可靠消息并注入消费和持久化故障 |
| 异常及恢复 | 持久化前不可 ACK，失效 pin 不得错误重放；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | Kafka ACK/offset 与物理行完整性关联 |
| 测试环境/映射证据 | cross_module/reliability。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.4 XMOD-UC-004 G1→Commander→G2→DG

<p class="table-caption">表 2-5 XMOD-UC-004 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | XMOD-UC-004；XMOD-SC-004（XMOD-SC-004-N 正常、XMOD-SC-004-E 异常、XMOD-SC-004-R 恢复）；XMOD-TC-004-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-03 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 有效控制、旧 Fencing、错误设备身份；真实 G1、Commander、G2、DG，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | 写入 G1 控制，经 Commander 追踪 G2 到 DG |
| 异常及恢复 | 旧授权/错设备不能执行；仅 ACK 不可成功；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | 请求状态与物理模型反馈一致 |
| 测试环境/映射证据 | cross_module/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.5 E2E-UC-001 DG 同源 DCEMS/Redis/TDengine 三出口

<p class="table-caption">表 2-6 E2E-UC-001 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | E2E-UC-001；E2E-SC-001（E2E-SC-001-N 正常、E2E-SC-001-E 异常、E2E-SC-001-R 恢复）；E2E-TC-001-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-02 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 真实单源 run_id 与全部启用出口；全链 Compose、真实 Vendor 许可，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | 同源刺激并独立从三个末端读回 |
| 异常及恢复 | 任何末端不新鲜/断链/旁路不计 PASS；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | 数据身份、值、质量、因果可独立对账 |
| 测试环境/映射证据 | e2e/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.6 E2E-UC-002 DCEMS AGC/AVC/PFR 控制与反馈

<p class="table-caption">表 2-7 E2E-UC-002 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | E2E-UC-002；E2E-SC-002（E2E-SC-002-N 正常、E2E-SC-002-E 异常、E2E-SC-002-R 恢复）；E2E-TC-002-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-03 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 真实 Vendor 算法与可控制物理源；合法 Vendor、G1/G2、Commander、DG，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | Vendor 产生控制→G1→Commander→G2→DG |
| 异常及恢复 | 未授权/无物理反馈不能伪造控制闭环；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | 执行状态、目标量与后续物理真值一致 |
| 测试环境/映射证据 | e2e/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.7 E2E-UC-003 真实容器安装与 CLI/Compose 等价

<p class="table-caption">表 2-8 E2E-UC-003 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | E2E-UC-003；E2E-SC-003（E2E-SC-003-N 正常、E2E-SC-003-E 异常、E2E-SC-003-R 恢复）；E2E-TC-003-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-06、XMOD-UR-09 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 独立 Configuration、镜像 digest、真实网络；真实 Docker/隔离 Project、工业网络，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | 先后执行手动 Compose 和 CLI 部署 |
| 异常及恢复 | 不能误启停 Vendor/Configuration 或删除外部资源；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | 同样容器集、hash 与最终出口读回 |
| 测试环境/映射证据 | e2e/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.8 E2E-UC-004 全链共同负载能力测量

<p class="table-caption">表 2-9 E2E-UC-004 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | E2E-UC-004；E2E-SC-004（E2E-SC-004-N 正常、E2E-SC-004-E 异常、E2E-SC-004-R 恢复）；E2E-TC-004-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-08 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 30/100/300 台、500 点、10 Hz；全链真实三出口与容量监测，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | 固定实测工况持续采样并观察全部出口 |
| 异常及恢复 | 超载不能伪造能力达标或丢失已受理可靠消息；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | 吞吐/时延/CPU/RSS/积压能力曲线和数据对账 |
| 测试环境/映射证据 | e2e/performance。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.9 E2E-UC-005 全链故障与长稳

<p class="table-caption">表 2-10 E2E-UC-005 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | E2E-UC-005；E2E-SC-005（E2E-SC-005-N 正常、E2E-SC-005-E 异常、E2E-SC-005-R 恢复）；E2E-TC-005-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-07 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 网络、进程和中间件故障与持续采样；真实隔离 Stack、故障注入许可，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | 逐项注入故障并进行连续长稳观测 |
| 异常及恢复 | 错控制、旧值伪新、可靠消息静默丢失必须 FAIL；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | 故障/恢复时序、三出口新鲜度、完整性和资源轨迹 |
| 测试环境/映射证据 | e2e/reliability。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.10 E2E-UC-006 EnergyManager 真实控制闭环

<p class="table-caption">表 2-11 E2E-UC-006 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | E2E-UC-006；E2E-SC-006（E2E-SC-006-N 正常、E2E-SC-006-E 异常、E2E-SC-006-R 恢复）；E2E-TC-006-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-04、XMOD-UR-09 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | DG 经采集链与 Redis 到 EM；有效目标及设备状态；真实 EM、Redis、Commander、G2、DG，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | EM 分配→Commander→G2→DG→再次采集 |
| 异常及恢复 | 失效输入、无权、UNKNOWN、Reload 失败不得产生不安全命令；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | 周期 ID、逐机设定值、request_id、实际 P/Q、下一采样窗 |
| 测试环境/映射证据 | e2e/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.11 E2E-UC-007 双控制路径授权与隔离

<p class="table-caption">表 2-12 E2E-UC-007 完整业务用例</p>

| 字段 | 设计要求与验收 |
|---|---|
| 用例、场景、测试 | E2E-UC-007；E2E-SC-007（E2E-SC-007-N 正常、E2E-SC-007-E 异常、E2E-SC-007-R 恢复）；E2E-TC-007-01 |
| 对应系统需求 | XMOD-UR-01、XMOD-UR-05 |
| 参与者和触发 | 独立测试执行者，在隔离Docker环境按授权计划实际启动、激励、故障注入 |
| 前置条件和输入 | 正式设备授权归属、两侧真实请求；真实 DCEMS/依赖容器、EnergyManager、Commander、G1/G2、DG，所有必经组件真实启动并经健康/业务检查 |
| 正常业务流程 | 分别验证授权控制，再注入无权及旧 Fencing 请求 |
| 异常及恢复 | 未定义并行控制授权时禁止同设备同时写入；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐 |
| 输出和验收 | Commander 授权账本、两侧命令、Gateway 抓包、DG 真实反馈 |
| 测试环境/映射证据 | e2e/reliability。逐分支登记真实调用、独立观测及可复现的测试标识 |


### 2.2.12 E2E-UC-008 在线评价与试验管理

**XMOD-UR-10。** 管理员在隔离环境通过 Web 发布经过验证的方案。授权调试员经 EM 试验，评价员在 EE 查询自然及试验事件，审核员独立复核。覆盖 EM 的 TC-02、TC-03、TC-05、EE 与 Web Server 的 TC-01 至 TC-09。按 E2E-TC-008-01 的正常、异常、恢复分支逐项对账。控制以 G2 与 DG 的真实协议反馈为准，评分不能替代执行证据。

## 2.3 EnergyManager与DCEMS场景追溯

各真实测试场景由一个或多个 EnergyManager 需求支撑，但不得用模拟输入替代真实依赖。此表的编号是跨模块测试用例编号，不改变冻结 EnergyManager 本身的 UR/SC/TC 定义；跨系统验收必须进一步关联冻结文档的稳定 SC 分支。

<p class="table-caption">表 2-13 EnergyManager 与 DCEMS 控制场景追溯（端到端目标、正常场景）</p>

| 端到端目标 | 正常场景 | 异常/边界/恢复场景 | 独立观察点 | 通过条件 |
|---|---|---|---|---|
| 实时设备状态输入 | EM-E2E-01（有效设备状态） | 缺测、过期、坏质量、时间回退 | DG 源值、Collector 采样、Redis 独立读回、EnergyManager 控制周期快照 | 标识/单位/源时标/质量不变；无效输入不产生不安全指令 |
| 有功/无功目标及设备分配 | EM-E2E-02、03、04 | P/Q 不可行域、设备能力变化、事件优先级变化 | EnergyManager 逐设备 P/Q 计算记录、Commander 请求、设备独立测量 | 约束保持，未满足目标显式报告，不凭空产生功率 |
| 命令提交与真实执行 | EM-E2E-05、06 | Commander 超时、G2 未终结 I/O、UNKNOWN | Commander request_id、command_id、Fencing 代际、DG 实际响应 | ACCEPTED、APPLIED/FAILED/UNKNOWN、物理反馈严格区分 |
| 配置及运行管理 | EM-E2E-07、08 | 旧/新配置切换、未授权、慢订阅、订阅 Gap | 全局 View config_hash、GetConfig、ReloadConfig、订阅数据 | 原子生效且无旧新混用，拒绝无副作用，缺口显式 |
| 性能可靠性与双路径控制 | EM-E2E-09、10 | 长时负载、DCEMS 与 EM 同设备并行请求 | 两侧真请求、Commander 审计账本、Gateway 和 DG 反馈 | 安全不变量必达标；无可信性能目标时按规定限时探索并报告最高已验证规模 |

针对每一个第三章 UR 异常，正式执行矩阵应追溯到冻结 EnergyManager 的具体 SC-E 分支，再由本表的一项或多项 EM-E2E 场景承担跨模块证明。不能把一条全链路 TC 的主路径 PASS 等同于该 UC 所有异常 PASS；数据末端 FL-DCEMS、FL-REDIS、FL-TD 与控制 FL-EM-CTRL 分别保留分母。


# 3. 数据与控制闭环

## 3.1 三个出口的统一数据流

所有页面和命令触发的业务须关联下游回执、执行结果及独立回读。控制路径不得将查询、受理或协议成功充当设备反馈。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  subgraph PLC["开发环境模拟 PLC：Gateway G2 + Data Generator"]
    G2["G2：Modbus TCP / IEC 104 / ADS"]
    DG["DG：物理模型与执行反馈"]
    G2 <--> DG
  end
  G2 -->|"实际工业协议采集"| COL["Collector"]
  COL --> N["NATS / JetStream"]
  N --> S["Sink"]
  S -->|"测量值"| G1["同一个 Modbus Gateway G1"]
  G1 <-->|"Modbus 测量读取与控制写入"| DC["DCEMS"]
  G1 -->|"控制请求转发"| CMD["Commander"]
  S --> R["Redis"]
  R --> EM["EnergyManager"]
  EM -->|"内部控制接口"| CMD
  S --> K["Kafka"]
  K --> STO["Storage Service"]
  STO --> TD[("TDengine")]
  CMD -->|"PLC 工业协议控制"| G2
```

<p class="figure-caption">图 3-1 三条 Sink 出口、两种并行控制器及统一 PLC 边界</p>

图中 G2+DG 是**一个模拟 PLC**；在生产环境应整体替换为现场真实 PLC，而非在现场 PLC 前额外增加 G2。DCEMS 和 G1 的 Modbus 读写必须为同一业务接口，DCEMS 不直接调用 Commander。Storage 只承担历史存储职责。完整 E2E 必须保留单一 run_id 的三出口对账和真实控制反馈。

## 3.2 反向控制路径

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant PLC as 模拟PLC（G2+DG）
  participant CS as Collector/NATS/Sink
  participant G1 as 唯一 Modbus G1
  participant DC as DCEMS
  participant CMD as Commander
  PLC->>CS: 多协议设备测量
  CS->>G1: 实际测量输出
  DC->>G1: Modbus 读测量
  G1-->>DC: 实际状态
  DC->>G1: Modbus 写控制目标
  G1->>CMD: 正式控制请求转发
  CMD->>PLC: 经 G2 执行 DG 模型
  PLC-->>CS: 新设备状态再次采样
  CS->>G1: 状态反馈
  DC->>G1: 再次 Modbus 读取
  G1-->>DC: 物理反馈
```

<p class="figure-caption">图 3-2 DCEMS 唯一 G1 读写、Commander→PLC 执行与真实再采集</p>

COMMANDER→PLC 是正式逻辑目标，在开发测试中具体是 Commander→G2→DG，禁止 Commander 直接绕过 G2 修改 DG。控制协议 ACK、Commander ACCEPTED、DG 模型执行与再次采集均须分别留证；任何一步不得单独宣称完整闭环。

## 3.3 EnergyManager 控制闭环与真实边界

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  subgraph PLC["模拟 PLC"]
    G2["Gateway G2"]
    DG["Data Generator"]
    G2 <--> DG
  end
  G2 --> C["Collector"] --> N["NATS/JetStream"] --> S["Sink"]
  S --> R[("Redis")] --> EM["EnergyManager"]
  EM --> CMD["Commander"]
  CMD --> G2
  S --> G1["同一个 Modbus G1"]
  G1 <-->|"测量读 / 控制写"| DC["DCEMS"]
  G1 --> CMD
```

<p class="figure-caption">图 3-3 DCEMS 与 EnergyManager 两条替代控制方案</p>

EnergyManager 的真实输入必须来自公共采集链经 Sink 写入的 Redis，指令通过正式内部接口进入 Commander。DCEMS 的真实输入和输出均是同一个 G1 的 Modbus 接口，G1 负责转换转发。对相同 PLC 工况分别执行两套控制闭环，保留各自能力、输入、命令及物理反馈；策略不同不得强行要求所有数值输出相同。双主站并存场景只验证明确授权下的切换、隔离与越权拒绝。

# 4. 跨模块协作测试

1. **准备**：冻结源码 SHA、镜像 digest、运行配置摘要、PointTable、协议地址/字序/单位、设备身份、DCEMS 合法镜像与许可、源 Golden Data、三个出口的最终读回方式；标明测试分母和不可用项。
2. **启动**：独立启动 Configuration、全部必需的真实第三方中间件容器及真实 DCEMS Server/依赖容器；CLI 或手动启动 DG、相关 Gateway Task、Collector、Sink、Storage、Commander 和 EnergyManager；等待全部必测控制服务和 Task 的真实健康就绪，不用 sleep 代替 READY。两控制服务可在隔离设备或不同测试阶段分别执行，不能把部署同时存在解释为同设备同时拥有控制权。
3. **统一激励**：一次改变 DG 模型输入，例如风机风速 10→12 m/s，记录 run_id、每个设备/点的源值、时间和生成序列。禁止三个出口分别注入不同“Golden”消息。
4. **逐跳采证**：记录源工业协议值、Collector SampleBatch、NATS/JetStream PubAck、Sink Delivery 及各目标内部指标，建立源到末端的可追踪链。
5. **三个末端读回**：用 DCEMS 实际工业采集与 Server/Admin/数据库观察、独立 Redis Client 读回、TDengine 独立 SQL + Storage 正式查询分别校验一致性。Kafka ACK 只是中途证据。
6. **控制闭环**：分别运行真实 DCEMS Server 工业协议控制闭环及真实 EnergyManager（Redis 实测输入→目标与逐机 P/Q→Commander→G2→DG→再次采集）控制闭环。逐跳记录目标、执行、物理状态、再次反馈。两控制器同设备的冲突场景仅在核实正式授权边界后执行；无并行授权契约时必须隔离运行，验证无权请求拒绝，禁止双主站同时写设备。
7. **故障/重启**：在整条链仍运行时注入 NATS、Gateway1、DCEMS、Redis、Kafka、Storage、TDengine、Configuration 故障，记录各末端的实际失效与恢复，不把其他出口的成功代替故障出口。
8. **裁决**：分别裁决三条数据出口、DCEMS 实际控制闭环、FL-EM-CTRL 及 FL-EM-COEXIST 权限隔离场景；提供物理反馈、SHA、真实命令、证据路径、PASS/FAIL/BLOCKED/NOT_RUN。
9. **清理**：仅停止本轮受管业务容器，默认不删独立 Configuration、存储卷、DCEMS 用户镜像和授权文件；残留业务状态按隔离测试方案清理。

## 4.1 跨模块分段测试矩阵

先分后总：先完成所有必要真实模块组合的分段集成（INT），再执行完整业务 E2E；INT 复用配置、设备真值、容器和协议观测工具，不替代任何完整 E2E。

<p class="table-caption">表 4-1 分段集成执行组与正式 TC 追溯</p>

| INT | 真实路径 | 重点断言 | 既有正式 TC |
|---|---|---|---|
| INT-01 | G2+DG 模拟 PLC→Collector | Modbus/IEC104/ADS 真采集、身份、质量、时间 | XMOD-TC-001-01 |
| INT-02 | Collector→NATS/JetStream→Sink | SampleBatch、实时/可靠交付、异常与恢复 | XMOD-TC-001-01 |
| INT-03 | Sink→同一 Modbus G1↔DCEMS | Vendor 实际 Modbus 测量读取和寄存器映射 | XMOD-TC-004-01、E2E-TC-002 组 |
| INT-04 | Sink→Redis→EM | 真实输入、质量、时标、周期状态 | E2E-TC-006 组 |
| INT-05 | Sink→Kafka→Storage→TDengine | 记录身份、Offset、持久化和历史查询 | XMOD-TC-003-01 |
| INT-06 | DCEMS→同一 G1→Commander | Modbus 控制写入、G1 转换、Commander 受理与拒绝 | XMOD-TC-004-01 |
| INT-07 | EM→Commander | 逐机 P/Q、授权、命令和 UNKNOWN | E2E-TC-006 组 |
| INT-08 | Commander→G2+DG 模拟 PLC | 三协议真实写、DG 执行、反馈再采集 | XMOD-TC-004-01、E2E-TC-006 组 |
| INT-09 | Configuration→各业务 Service / CLI | 全局 Hash、DTO、Reload、真实部署 | XMOD-TC-002-01 |
| INT-10 | DCEMS、EM、G1、Commander、模拟 PLC | 受控切换、失权、同设备控制冲突及 Fencing | E2E-TC-007 组 |
| INT-11 | 各公共/专用 RPC 提供方 | 真实 Descriptor、九项 Common、权限和错误 | 第 7 章及相关正式 TC |
| INT-12 | Sink → Kafka → EE，Storage 可并行消费 | 业务值、独立消费组、重复投递、缺口和同版本复算 | E2E-TC-008-01 |
| INT-13 | Web Server → Configuration、Deployment、EM、EE | 工作库隔离、计划和启动、授权、试验与评价可追踪 | E2E-TC-008-01 |

本表 INT 编号为执行组，不新增或替换正式 TC ID；一个 TC 可能跨多个分段，全部分段与正常/异常/恢复独立断言完成后才可以给该 TC 判 PASS。不得减少第 10 章已有正式用例分母。

## 4.2 先分后总测试执行约束

表4-1与总册表5-1共同构成 INT-01～26。新增分段逐项独立裁决，保留本表的全部参数化组合。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  A["模块独立验收（各模块设计书）"] --> B["准备统一真实容器与 G2+DG 模拟 PLC"]
  B --> C["分段 INT：采集、三数据支路、两控制入口、PLC 执行"]
  C --> D{"全部必要 INT 通过？"}
  D -->|"否"| R["归因、修复及定向复测"]
  R --> C
  D -->|"是"| E["完整业务 E2E：DCEMS、EM、Storage"]
  E --> F["同源联合 E2E、控制权切换与隔离"]
  F --> G["故障恢复、600 秒全链容量、部署验收"]
  G --> H["证据归档、统一清理任务容器"]
```

<p class="figure-caption">图 4-1 分段集成、完整业务闭环、联合系统验收</p>

容器生命周期以整个测试任务为单位：开始前清理本轮任务自有容器及网络，统一创建真实依赖，INT/E2E 复用，故障场景仅操作必要受管组件，结束保存日志与数据证据后清理；不触碰其他项目或生产数据。不能把 Storage-only 600 秒测试、分段测试或协议 ACK 冒充三出口完整 E2E。

# 5. 测试执行与证据工程

## 5.1 测试执行与职责

评审项不得重复使用相同报告或原始输出。模块全部执行后，独立复核人核对每一阶段原始日志、执行回执及节点明细，通过独立渠道固定最终模块清单原始字节的 SHA256，并由受信执行环境设置 WIND_GATE_MANIFEST_SHA256。System Gate 在读取清单时验证固定摘要，缺失、变更或无法解析均不准入。禁止由待验包自行提供受信摘要。正式重跑须保留第一次失败及其环境证据。

独立复核人在受控执行端核对预先批准的命令和节点、原始输出、退出码及 JUnit 后，在评审清单同目录封存 `attestation.json`。顶层包含 `SOURCE_SHA` 与 `runs`。每个 `模块.项名` 对应记录包含 `command`、`expected_nodes`、`executed_nodes`、`report_sha256`、`output`、`output_sha256`、`exit`。两组节点分别取自批准计划与实际执行，输出为非空原件的相对路径。复核人经独立渠道提供索引摘要 `WIND_GATE_ATTESTATION_SHA256`，模块与系统回读期间保持不变。缺少独立凭据不签署，禁止从待审目录自行采信摘要。摘要只能绑定复核过的内容，不能替代独立判断。

模块执行器另存阶段回执，绑定候选、模块、命令、退出码、日志及报告摘要和逐节点身份。回读时重新核对节点、声明计数与实际结果。变更节点、修改计数、伪造完整自洽附件及缺少原件均不得通过。

正式运行在干净工作树外新建证据根目录。设置 `WIND_GATE_SOURCE` 为候选完整 SHA，`WIND_GATE_NODES` 指向根目录下专用的空节点目录。模块完整执行使用同一 `--record`，每个模块只登记一次。重新执行须新建证据根目录，保留失败原件。系统通过 `--modules-manifest` 回读，发布门禁保留两个 JUnit。全部完成后用 `python scripts/gate_nodes.py "$WIND_GATE_NODES" "$WIND_GATE_SOURCE"` 逐节点对账，不得根据单一门禁授予发布资格。

独立评审清单在证据根目录内，包含 `SOURCE_SHA`、`module` 与各评审项。Deployment、Web Server、Web Admin 使用 `--review`。系统在模块清单同目录读取 `architecture.json`，模块名为 `architecture`，逐项覆盖 ARCH-01 至 ARCH-15。各项分别记录 `result`、`command`、`nodes`、`evidence`、`sha256`。附件为评审者签署的单项 JUnit，根元素 `testsuite` 的 `name` 为模块名、点号和项名，`source` 与 `command` 对应候选及命令，直接子元素 `testcase` 的名称按序对应节点。原始日志、业务对账数据与独立意见须另存供人工复核，机检无法证明评审者身份或业务结论。

按同一候选先收集全部节点，分别保存模块、适配器、系统和发布结果。以完整节点标识取并集，重复结果按失败、阻塞、通过的优先级归并，未运行硬件单列。不得用契约矩阵替代实栈。分别注入 JetStream 非连续成功和 Kafka 分区缺口，核查逐条确认与连续提交。独立检查职责归属、事务、并发、恢复与行为等价。系统准入回读各模块命令、退出码、测试原件及独立评审，重算全部裁决。裸汇总、候选漂移、缺件、附件复用或错配均不得通过，明确失败保留失败。

1. 校验源码 HEAD、已生成 Proto、实际 Compose、同一 OCI 镜像 digest、Configuration SQLite `meta_db_version.version=2.3.0`（设计目标，实际版本以迁移后的受控 Seed 和 SQLite 元数据核验）、点表、设备映射、合法 DCEMS 镜像/许可与网络。
2. 运维独立启动 Configuration 与选定基础设施，确认 READY；手动或 CLI 启动实际需要的业务容器；记录真实 Info/Status 和各启用 Task。
3. 初始化独立观察者并固定单次源激励和全部三个末端的测试分母；在没有终点旁路写入的前提下运行真实主链。
4. 逐设备/逐点同步抓取公共链、DCEMS、Redis 和 TDengine 的最终结果，独立数值与时序对账。
5. 真实 DCEMS Server 发出控制，观测 Commander→模型执行→实际反馈再读取；测试 AGC/AVC/PFR/惯量实际启用功能。
6. 在全链运行时故障注入、Reload、重启与容量测量，分别观察三末端；禁止将分段测试成功代替整条链通过。
7. 独立生成 PASS/FAIL/BLOCKED/NOT_RUN，以及详细命令、哈希、日志、时序抓包和失败追踪；清理仅本次受管资源，保留持久数据库和 Vendor 授权。

## 5.2 测试实现与数据映射

以第 8.7 节的规则建立当前提交的双向用例映射，按参数化实例保存原始收集清单。

按总体设计完整性规则，缺实现的测试必须在最终追溯矩阵标为 `MISSING`，部分覆盖标为 `PARTIAL` 且写明缺少的断言、依赖或业务边界；只在实际已收集、断言充分时标为 `IMPLEMENTED`。静态测试函数候选不能代替精确参数化 nodeid，跨模块测试不能用不同范围的类似测试抵销缺失。

以下编号沿用 AR10 清单。每行按编号顺序列出检查对象。评审人逐项记录设计位置、源码路径、入口、原始证据和结论。仅移动文件或通过导入检查不能证明职责已经分离。

<p class="table-caption">表 5-1 架构整改逐项取证范围</p>

| 编号 | 按序检查的职责 | 关键反例或对账要求 |
| --- | --- | --- |
| WS-01 至 WS-06 | 身份授权、幂等事务、工作库切换、监控恢复、告警状态、命令回执 | 撤权重放、切库中断、断线补读、越限回差、迟到回执 |
| WS-07 至 WS-13 | 部署编排、分析作业、配置发布、确认单消费、HTTP 异常隔离、锁与取消、Arrow 传输 | 二次确认、并发消费、取消后副作用未知、冻结输入与库表及导出一致 |
| CFG-01 至 CFG-07 | 请求解码、策略规则、运行配置装配、EM 配置、EE 配置、离线接口、重启幂等 | 非法请求无写入，装配失败回滚，离线与在线一致，分别记录进程内和重启后的行为 |
| CMD-01 至 CMD-07 | 接纳幂等、设备调度、执行协调、终态判断、在途许可、未知结果隔离、会话管理 | 并发重复接纳、单设备顺序、跨设备进展、断连后的许可与隔离证据 |
| SINK-01 至 SINK-06 | 引擎初始化、适配器端口、进程监督、实时调度、结果类型、逐条确认 | 初始化中断、旧代迟到、部分成功、分区提交缺口与逐消息确认 |
| DEP-01 至 DEP-06 | 子进程、预检端口、计划生成、服务归属、多机失败恢复、互斥范围 | 外部实例保护、远端漂移、第二台中断、同机与跨管理机并发分别取证 |
| EE-01 至 EE-07 | 计费账期、窗口提交、结果复核、权限统计、回放取证、任务意图、服务生命周期 | 价窗相接和重叠、冷启动与再均衡、并发复核、撤权、回放游标和重启 |
| OTHER-01 至 OTHER-09 | Core 公共能力、Contracts 共享校验、Collector 切换、Storage 位点与查询、Gateway 租约、仿真场景、EM 协调、CLI 命令、Web App 页面 | 核对依赖方向，注入代次变化、超时、切场和取消，对比同输入下的输出、位点和资源释放 |

## 5.3 独立证据采集

ARCH-11～15 依次核对状态所有权、事务边界、并发资源、兼容与废弃实现、规则归属。ARCH-01～15 的逐项判据见总册表8-1，签署方式见总册第15章。

同一源码版本分别登记十二个原有模块、Deployment、Web Server 和 Web App。Web App 使用原生构建、组件及浏览器验证。Deployment 与 Web Server 分别提供真实引擎和真实服务证据。缺少任一模块的完整证据时不得签发系统准入。

架构复核依次检查分层方向（ARCH-01）、跨模块调用（ARCH-02）、直接与间接协议对象（ARCH-03）、领域技术依赖（ARCH-04）、应用对具体适配器的依赖（ARCH-05）、运行时循环（ARCH-06）、公共接口（ARCH-07）、源码责任（ARCH-08）、准入覆盖（ARCH-09）和行为等价（ARCH-10）。静态扫描须结合运行时类型、请求响应、持久化结果、重放和故障注入。对同一输入比对事件时间、状态、金额、控制时序、确认位置及失败恢复。随机标识只允许按关联关系归一化，不得忽略业务差异。

每次全链运行必须保存 source_sha、image_digest、run_id、全局 config_hash、Farm/Service/Task、设备/测点、激励开始/结束时间、原始源记录、三个最终出口的采样窗口、各末端预期和实测、容差、运行时健康、请求级控制执行证据、测试命令及证据路径。DCEMS 增加 Vendor 镜像摘要/DB 种子哈希/有效授权状态（不提交许可密钥）、算法模式及控制目标；Storage 增加 Kafka offset、宽表查询和独立 SQL；Redis 增加键/TTL/最新值。


# 6. 真实容器环境与启动

## 6.1 运行资源

逐个完成总册表4-1独立部署，再执行本章联合环境启动。独立部署、单机联合、双引擎和跨管理机互斥分别留证。

Configuration 由运维独立通过 docker run/compose 启动，检查 SQLite `meta_db_version.version`（以 Configuration 正式设计的 `2.3.0` Schema 与发行 Seed 实测值为准）、DB 完整性和 Common READY。CLI 自身独立容器，可使用 docker run --rm -it 或 docker exec -it；业务由手动 docker run/compose 或 CLI deploy up / deploy up --all 创建。--all 仅包含当前 Compose 的业务服务选择集选中的业务容器，不含 Configuration、CLI、基础设施或已注释的可选服务。各容器共用固定 digest 的 wind-hub 镜像，第三方和中间件用各自镜像。

所有业务模块经 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 获取 `GetServiceRuntimeConfig`，同一 SQLite 读事务的当前配置决定 Farm/Service/Task 的期望启用状态和 Broker/设备/点表资源。业务 Service 保留一份有效内存配置。配置变更后 CLI 显式调用目标 `CommonService.ReloadConfig`，返回 APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED；配置摘要相同返回 UNCHANGED。Configuration 仅支持通过授权 Common.ReloadConfig 重载自身 Bootstrap，不因此重载业务 View 或下游业务进程；数据库恢复也不会自动 Reload 其他业务服务。

## 6.2 网络与隔离

配置与管理 gRPC 走共享 bridge 网络和 Docker DNS，Gateway2 源 Task 使用 device_field，Gateway1→DCEMS 输出 Task 使用 plant_control；二者均同时接管理 bridge。DCEMS 联测使用真实可达的工业网络/地址，不能将 bridge 内部变量读取当成 DCEMS 真实消费。NATS/Kafka/Redis/TDengine 使用隔离环境内真实第三方服务容器（可由测试独立 Project 管理，也可连接明确授权的真实外部容器）；不得以 Mock 服务、容器未启动的端口替身或单机内存模拟代替；测试不得误创建、删除或覆盖受控外部资源。DCEMS 镜像/许可/数据库独立，第三方测试环境与已有生产资产分离。

## 6.3 生命周期与状态验收

`GetServiceInfo` 返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id；`GetServiceStatus` 返回实际 runtime_state/health/dependencies 和**已生效**的 全局 config_hash/config_loaded_at/last_reload_result。Docker Running 不能替代 READY。Config 冷启动不可用时业务进程不 READY；运行中断连不销毁已生效配置。禁用 Farm 只停止新的采集/控制/派发，不能丢失已在可靠队列中的已接受历史消息。

## 6.4 资源启动及独立验收责任

<p class="table-caption">表 6-1 联测环境真实运行资源与就绪判据</p>

| 资源 | 真实启动及配置责任 | 独立观测证据 |
|---|---|---|
| Configuration | 运维独立容器；正式 SQLite `meta_db_version.version=2.3.0` 且实际 Seed/DB 元数据、完整性、持久卷 UID/GID 与配置身份经验证 | 当前全局 config_hash、Common READY、数据库校验；不兼容 Seed 拒绝并保留证据 |
| CLI | 独立 CLI 容器，可交互或单命令 | 命令退出码、配置操作与实际 Docker 状态 |
| Generator/G1/G2/Collector/Sink/Commander/Storage | 从同一构建 SHA 的 wind-hub 镜像按角色运行 | 进程/Task、gRPC、真实协议及业务健康 |
| NATS/JetStream、Kafka、Redis、TDengine | 按真实第三方 OCI 镜像分别启动中间件容器，隔离真实卷与网络；不得以内存 Broker、Mock、Lite 替代 | 各容器镜像 ID、健康、Broker/Offset、独立 Redis/TDengine 客户端读回 |
| DCEMS | 启动未修改的真实 Vendor Server 容器及必需的数据库/配套容器，使用合法许可、独立数据；不能以模拟 Vendor 进程取代 | Vendor 镜像 ID、容器与进程健康、真实算法输出、工业协议读写及物理反馈；缺失则 BLOCKED |
| EnergyManager | 正式配置、真实 Redis/Commander 依赖及 wind-hub 实际镜像 | 控制周期、P/Q 下发、Watch、设备反馈、故障恢复均可独立观察 |
| 测试观察者 | 与被测业务实现独立的协议客户端及数据库客户端 | Golden Data、抓包、SQL 和时序对账 |


# 7. 接口契约互操作验收

本设计不提供新的入站RPC/Proto；正式Common、Configuration与各模块软件设计是接口权威。本章规定真实服务的RPC注册、鉴权、错误以及观察验收。

## 7.1 Common与专用接口互操作

以总册索引的 HTTP、RPC、CLI 和菜单入口分别对照服务注册及实际调用。未经登记的预览端点不得替代正式接口。

本节以最新冻结的 Common、Configuration、Core、总体架构和各模块正式设计为权威，九项公共 RPC 包含 `Watch`，不能把仅有八项 Unary 的目标测试冒充完整覆盖。工业协议客户端和真正工业 Server 是不同技术能力；部署缺少真实协议 Server 时标明阻塞，不以 mock Session 代替独立读回。CLI/Compose 切换配置时必须区分 Configuration 的全部业务 View Hash、各模块最后成功生效 Hash 和业务设备级 expected_revision。

本场景依据最新冻结 Common 接口设计验证**九项公共 RPC**（八项 Unary、一项 Watch Server Streaming）及模块专属 RPC 的正式行为；验收以真实服务注册、Descriptor、授权请求和业务结果为依据。缺失接口记录 `NOT_IMPLEMENTED` 设计—实现差异，实际场景 `BLOCKED/NOT_RUN`，不得以旧版或私有 RPC 替代。

<p class="table-caption">表 7-1 跨模块公共接口及生命周期验收矩阵</p>

| 用例 | 参与真实服务 | 输入/故障 | 可观察验收判据 | 实际执行裁决 |
|---|---|---|---|---|
| E2E-COMMON-01 | Collector、Sink、Storage、Commander、Gateway G1/G2、Data Generator、Configuration、EnergyManager（按适用性） | 九项 Common RPC 参数化探测（含 Watch `service.status`） | 服务身份、真实依赖、能力、指标、事件、诊断、配置查询与安全 Reload 语义一致；能力不冒报 | 设计验收要求；真实运行结果另行记录 |
| E2E-COMMON-02 | CLI → Configuration → 各业务服务 | 整库 Restore→全局 View Hash→显式 Reload→GetConfig→GetServiceStatus | 不自动 Reload；同一快照各 Service Hash 相同，失败保留旧 Hash；全局 Hash 与活动 Hash 比较正确 | 真实 GetConfig 应返回最后成功生效配置；接口缺失则记录 NOT_IMPLEMENTED 并阻断 |
| E2E-COMMON-03 | 任一业务服务及 CLI | 错误身份、越权、超时、非法请求、不可热切换 | gRPC 状态及返回值符合 Common 统一错误语义；无越权副作用 | 设计验收要求；真实运行结果另行记录 |
| E2E-COMMON-04 | 进程管理器与业务服务 | 启停、重启、在途操作、配置不合法、依赖失联 | 幂等生命周期、真实 READY、恢复无非法重复执行；服务状态与实际生效全局 config_hash 一致 | 设计验收要求；真实运行结果另行记录 |
| E2E-COMMON-05 | Collector → Sink → Redis/Modbus/Kafka → Storage/TDengine，Gateway ↔ DCEMS ↔ Commander ↔ G2 ↔ DG | 真实数据和控制路径执行 | 三出口、工业协议控制闭环和真实持久化均有独立物证；无 Mock/Fake/Stub 冒充 E2E | 依外部环境及真实执行证据裁定 |
| E2E-COMMON-06 | 所有独立 CommonService，包括 Configuration、Commander、Collector、Sink、Storage、Gateway G1/G2、DG、EnergyManager（按部署实际范围） | Watch(service.status)：首次快照、状态变化、错误 Topic/Filter、未授权、慢消费、Gap、取消与进程重启 | `WatchFrame` 强类型 `GetServiceStatusResponse`、实例内单调序号、显式缺口、取消后连接/队列资源释放；不触发业务读写或提交控制 | 按真实RPC/Stream逐模块核验；未执行不得判PASS |
| E2E-COMMON-07 | Configuration → CLI → 所有业务模块 | 仅修改无关 Service 的正式 View、同 Hash Reload、异 Hash Reload 失败、Restore 后逐服务 GetConfig/Status | 同一数据库快照计算全局 Hash；独立时点读取应记录各自读取时标及对应 Hash，不要求跨时点必然相等；未受影响 Service 可更新活动全局 Hash 摘要但不得重建无关业务资源；FAILED/RESTART_REQUIRED 保留旧生效 Hash；Restore 不自动通知 | 按正式契约检查真实服务；未执行不得判PASS |
| E2E-COMMON-08 | Core、Collector、Commander、Gateway G1/G2、Sink、DG | ADS/Modbus TCP/IEC104 客户端驱动与 Gateway/Sink Server 能力互操作；在途旧 I/O 取消/超时及安全隔离 | Core 为宿主库不独立启进程；客户端固定 pyads/pymodbus/hat-drivers；Server 不用客户端库冒充服务端；超时不直接释放未收敛 I/O | 独立协议对端/容器逐能力核验，缺失时 BLOCKED/NOT_RUN |

上述测试的需求来源为各正式模块设计的《软件需求》与《用例视图》章节；实施时按最新版本需求 ID 重新生成逐模块参数矩阵，不得继续引用已废弃的 UR 编号。覆盖率分母以实际定义的正常、边界、异常与恢复分支计算，并记录源码 SHA、目标 Schema 版本、全局 config_hash、pytest nodeid 及独立可复查证据。

**跨模块追溯一致性门禁：** 以各最新模块设计《用例视图》的正式 UC/SC 标识为唯一分母，逐条建立 `跨模块测试 ID → 源模块 UC → 场景及异常分支 → 实际协议/数据观察点 → pytest nodeid → 证据与裁决` 的双向映射。共同链路成功不能推导单模块全部 UC PASS，且同一个异常可由多条跨模块场景覆盖但不得重复计入实际完成量。涉及未实现接口、配置 Schema/DTO 未迁移、无真实 ADS/IEC104 Server、无授权 DCEMS 运行环境时，记录 BLOCKED/NOT_RUN 和根因；不得编造单模块 UC 编号、替换独立观察点或遗漏异常。

## 7.2 CLI与Configuration接口测试

统一覆盖 Configuration 的 `GetServiceRuntimeConfig`、View 查询与有授权的源表 Get/List/UpdateResources CRUD、GetDatabaseInfo/Check/Export/Restore、Common 九项 RPC（GetServiceInfo/GetServiceStatus/GetCapabilities/GetMetrics/GetEvents/Diagnose/GetConfig/ReloadConfig/Watch）、CLI `deploy up <services>` / `deploy up --all` / `service reload` 等已定义目标；所有模块的正式业务 RPC 应按 Proto 自动枚举并覆盖正常/错误路径。


# 8. 专项测试与测量方法

## 8.1 独立真值

源数据以 DG Recording、冻结 CSV/模型初值和独立协议观察共同形成；物理模型正确性以独立参数、边界及物理守恒/能力不变量确认。点表值和工业协议由独立的地址、字序、类型、单位和缩放规则校验；不能复制被测输出作为预期值。整数、布尔、枚举精确比较，浮点按协议量化和物理模型分别设置容差。

## 8.2 三出口统一对账

每条真实源记录保存 run_id、farm_id、device_id、point_id、sequence、source_time、value、quality、采样时点表映射身份和读取窗口；沿 Collector、NATS、Sink、Gateway1、Redis、Kafka、Storage、TDengine、DCEMS 记录对应点与可确定的事件相关性。Modbus 不携带 request_id 时采用隔离目标、唯一阶跃/数值、抓包事务号、时钟窗及正式执行日志关联；无法排除歧义时 BLOCKED，不用最近相同值冒充因果。

## 8.3 独立观察与反例测试

<p class="table-caption">表 8-1 独立观察与反例测试</p>

| 观察处 | 强制证据 |
|---|---|
| DG、源工业协议 | 真值记录、模型步与设备点、协议抓包 |
| Collector/NATS | 正式 SampleBatch 和 JetStream PubAck、质量/时间/设备 |
| Sink | Realtime/Reliable Delivery、ACK/DLQ、失败重试 |
| Gateway1/DCEMS | 工业读写、实际算法消费、控制生成、请求执行及反馈 |
| Redis | 独立客户端完整读回 |
| Kafka/Storage/TDengine | 实际 Kafka 记录、Consumer offset、正式 Storage RPC 与独立 TDengine SQL |
| Commander/Gateway/DG | request_id/command_id、Fencing、真实执行结果与物理反馈 |

反例至少包括：交换两设备/两地址、反转无功方向、错误 CDAB 字序、在 Sink 旁路直接写终点、旧值伪新、协议 ACK 未执行、Kafka ACK 未入库、目标值回读未产生物理响应、工业输出回环为源。如果测试脚本不能识别其中任何构造反例，对应断言不能判 PASS。

全链路持续运行时分别注入 Configuration 中断、NATS/JetStream 断连、Sink/Collector 重启、Gateway1/DCEMS 工业连接断开、Redis 中断、Kafka/Storage/TDengine 故障、Commander 命令 UNKNOWN、多 Farm 禁用等，记录每一个最终出口在故障发生前、中、后的实际读回。允许 Realtime 最新值覆盖，不允许将已由可靠队列受理的数据无条件丢弃或提前确认；Kafka ACK 不等于 TDengine 成功。Configuration DB 文件 Restore 不自动 Reload，当前有效业务配置仍继续，显式 Reload 后才采用新配置。

性能至少记录三出口贯通场景的源生成速率、采集窗口、消息/s、批/s、TDengine 行/s、CPU/RSS、积压及 P50/P95/P99，DCEMS 测量新鲜度及控制执行/物理反馈时延单独量化。控制链中任何不安全的双写、错设备执行、失效值当新值、Fencing 失效必须 FAIL。

## 8.4 基于实测的容量与可靠性基线

总册第9、13章规定生产目标冻结和专项复验。能力测量成功只能证明该工况的实测能力。

三出口容量、恢复和长稳的正式设计不强制所有环境使用同一套预设数值阈值。首先根据真实业务规模开展能力测量，收集源采样有效率、可靠消息完整率、端到端 P50/P95/P99、Kafka/JetStream 积压、TDengine 物理行数、CPU/RSS、故障检测与恢复轨迹，再用测得的能力曲线与实际运行需求共同形成可复测的目标。性能验收与能力测量分开报告。

<p class="table-caption">表 8-2 基于实测的容量与可靠性基线</p>

| 测试 ID | 测量工况 | 必须记录的观测项及判断 |
|---|---|---|
| E2E-TC-004-01 | 30 台×500 点×10 Hz；60 s 基线窗口 | 理论源速率 150000 点/s；真实三出口持续运行、源/末端关联、吞吐与积压曲线；原已批准的 99% 源覆盖与 120 s 排空条件仅适用于对应原始验收工况 |
| E2E-TC-004-01（100 台工况） | 100 台×500 点×10 Hz；现有 60 s 测量窗口 | 理论源速率 500000 点/s；记录扩展时吞吐、延迟、资源和瓶颈；原已批准的 99% 源覆盖与 180 s 排空条件在对应工况的复测中不得擅自变更 |
| E2E-TC-004-01（300 台工况） | 300 台×500 点×10 Hz 的超载探索 | 理论源速率 1500000 点/s；记录背压、积压、资源、丢弃/拒绝、恢复及性能拐点，不要求宣称生产承载能力 |
| E2E-TC-005-01 | 30 台×500 点×10 Hz；现有 600 s 长稳窗口 | 每 30 s 观察三出口新鲜度、消费/写入、资源变化、积压与错误；识别持续增长、停滞与回收行为，按实际测量建立长稳基线 |
| E2E-TC-005-01（故障注入） | NATS/Kafka/Redis/TDengine 等逐一注入故障 | 记录实际故障时长、检测、退避、重连、排空与数据一致性；原已批准的 7 s 故障注入、30 s 恢复观察作为对应工况的固定可比条件 |

**故障窗口排空。** E2E-TC-005-01（故障注入） 在停止激励后、采集仍持续时，固定各主题分区的 Kafka 末端下一偏移量（已提交下一偏移量加观测滞后量）。在原 120 s 排空期限内，故障前后分区集合须完整一致，各分区经代理确认的提交位置达到该水位，持久化确认覆盖该水位之前的记录，无阻塞或未完成重放。持续输入下另记全局滞后和缓冲是否同时归零。固定水位仅证明对应 Kafka 前缀已排空，不能替代物理源窗口对账、上游可靠消息对账或原时间与数值容差。

固定水位首次在期限内达标时，保存观测时刻、各分区进度及耗时。物理源对账独立计时取证，不回写先前的排空结论。另记最终快照、重放和阻塞，不得以首次达标掩盖后续回退。DG 物理步与可靠采集按原时间、质量及数值容差一一匹配。另按采集身份核对 JetStream、Kafka 和持久化样本。无有效采集时标明缺口，不能计算为交付成功。故障窗口丢失、时钟偏差和已接受消息丢失分列，保留原批准的物理覆盖率门槛。

源采样覆盖率与已接受可靠消息的完整率是两个独立指标。实时最新值允许按设计覆盖；可靠消息不得提前 ACK、静默丢弃或因故障重放产生错误业务行为。既有 manifest 的 `REPLACE_APPROVED_*` 只是未配置参数，不可作为数值证据；能力测量允许在安全边界内不设置任意 CPU/RSS 上限，但应保留完整曲线。若用于特定版本的已冻结验收，则仍必须提供该版本原批准阈值，不能用新的“测量有效”取代旧版的 PASS。

## 8.5 业务场景与测试 ID

<p class="table-caption">表 8-3 业务场景与测试 ID</p>

| 场景 | 设计用例 | 测试 ID | 目标 |
| --- | --- | --- | --- |
| E2E-01..05 | E2E-UC-001 | E2E-TC-001-01 | functional |
| E2E-06 | E2E-UC-001 | E2E-TC-001-01 | functional |
| 三出口独立对账 | E2E-UC-001 | E2E-TC-001-01 | functional |
| E2E-07 | E2E-UC-005 | E2E-TC-005-01 | reliability |
| E2E-08 | E2E-UC-001 | E2E-TC-001-01 | functional |
| E2E-09 | E2E-UC-003 | E2E-TC-003-01 | functional |
| E2E-10 | E2E-UC-004 | E2E-TC-004-01 | performance |
| 长稳 | E2E-UC-005 | E2E-TC-005-01 | reliability |
| CTRL-01..06 | E2E-UC-002 | E2E-TC-002-01 | functional |
| CTRL-07..09 | E2E-UC-002 | E2E-TC-002-01 | reliability |
| CTRL-10 | E2E-UC-002 | E2E-TC-002-01 | functional |
| EM-E2E-01～04、08 | E2E-UC-006 | E2E-TC-006-01 | functional |
| EM-E2E-05～07 | E2E-UC-006 | E2E-TC-006-01 | reliability |
| EM-E2E-09 | E2E-UC-006 | E2E-TC-006-01 | performance |
| EM-E2E-10 | E2E-UC-007 | E2E-TC-007-01 | reliability |

表内测试 ID 指向第 10.2 节定义的完整用例。专项场景独立取证，按所属用例汇总。


## 8.6 E2E 专项验证与验收条件

专项输入按第 10.2 节的所属用例执行，每个分支均需独立的观察点。

<p class="table-caption">表 8-4 E2E 专项验证与验收条件</p>

| 设计 UC | TC | 范围/目标 | 关键验收 |
| --- | --- | --- | --- |
| E2E-UC-001 | E2E-TC-001-01 | `e2e/functional` | raw/protocol/business 三层身份与实际物理持久化一致 |
| E2E-UC-001 | E2E-TC-001-01 | `e2e/functional` | 四种聚合对真实样本可核验 |
| E2E-UC-001 | E2E-TC-001-01 | `e2e/functional` | 实际导出工件完整 |
| E2E-UC-001 | E2E-TC-001-01 | `e2e/functional` | 备份能力与当前启用配置一致 |
| E2E-UC-005 | E2E-TC-005-01 | `e2e/reliability` | 真实协议故障质量传递至 TDengine |
| E2E-UC-005 | E2E-TC-005-01 | `e2e/reliability` | 故障期间不得将过期三出口数据伪装新值 |
| E2E-UC-002 | E2E-TC-002-01 | `e2e/functional` | Vendor 命令到物理 DG 反馈全链 |
| E2E-UC-005 | E2E-TC-005-01 | `e2e/reliability` | Configuration 断联不伪装业务 READY |
| E2E-UC-005 | E2E-TC-005-01 | `e2e/reliability` | NATS/Kafka/Redis/TDengine 各独立故障分支 |
| E2E-UC-001 | E2E-TC-001-01 | `unit/functional` | 只验证独立对账算法，不能替代实系统运行 |
| E2E-UC-003 | E2E-TC-003-01 | `unit/functional` | 仅校验矩阵完整性和禁止假 PASS |

质量类型、故障服务和数据等级分别作为测试参数，逐一保留实际执行记录。静态检查或对账算法单元测试不能替代真实链路。


## 8.7 测试设计与实现映射证据

每项测试从需求、场景及异常分支追溯到当前提交实际收集的参数化测试标识。反查无需求归属的用例，核对范围与目标分类。执行证据保存在独立报告中。

按总体设计完整性规则，缺实现的测试必须在最终追溯矩阵标为 `MISSING`，部分覆盖标为 `PARTIAL` 且写明缺少的断言、依赖或业务边界；只在实际已收集、断言充分时标为 `IMPLEMENTED`。静态测试函数候选不能代替精确参数化 nodeid，跨模块测试不能用不同范围的类似测试抵销缺失。

## 8.8 多采样率及可靠性组合

<p class="table-caption">表 8-5 仿真模型步长与 Collector 采集周期实验</p>

| 模型步长 | Collector 周期 | 应记录的行为 |
|---|---|---|
| 50 ms | 50 ms | 源时序、采样偏差、有效覆盖与 Realtime 新鲜度 |
| 50 ms | 100 ms | 实际采样时刻、Reliable 接纳批数与最终持久行数 |
| 50 ms | 200 ms | 下游不要求包含全部物理积分步 |
| 50 ms | 1000 ms | 最新值覆盖、TTL 失效和低频采集 |
| 100 ms | 50 ms | 连续采样可能重复读取同一模型步，须按真实身份判断 |
| 100 ms | 100 ms | 同周期工况下实测抖动、失采、队列积压和恢复 |

以上仅是候选实验组合，须先由 RuntimeConfig 和实际实现验证周期合法。可靠消息完整率与源物理步覆盖率分开统计，不能用简单的整数倍下采样模拟真实协议采集。


## 8.9 DCEMS 功能级验收矩阵与故障验证

按各控制功能分别验证现场输入、算法实际消费、输出写入、执行与反馈，保留独立参考值和设备级证据。

<p class="table-caption">表 8-6 AGC 详细子场景</p>

| ID | 激励 | 验收重点 |
|---|---|---|
| E2E-06-A | 可行目标上升 | 独立计算各机分配或允许集合；跟踪总目标且每台不越界 |
| E2E-06-B | 可行目标下降 | 降功率方向、速率、稳定误差及设备约束 |
| E2E-06-C | 高于总可用功率或低于允许下界 | 依据算法限幅或拒绝；不可达目标不误判为跟踪失败，也不能无限追踪 |
| E2E-06-D | 一台机组禁控/故障，目标仍可达 | 禁控机无非法写；其他机组按实际剩余能力再分配 |
| E2E-06-E | 无效调度、失效测量或关闭 AGC | 不执行无效目标；保持、降级或安全退出依冻结规则裁决 |
| E2E-06-F | 目标快速变更及恢复 | 顺序、最终有效目标、速率限制及重新稳定；无旧指令迟到覆盖 |

<p class="table-caption">表 8-7 不可相互替代的独立证据</p>

| 功能 | 必测独立结论 | 不足以证明的证据 |
|---|---|---|
| 单机有功/无功 | 设定正确、模型限制、实际反馈、非目标不动 | 控制写 ACK、写点同址回读 |
| 启停/复位 | 状态机合法转换、实际运行变化、非法状态拒绝 | 线圈读回 1 |
| AGC | 真实工业调度目标、独立分配约束、全场可达目标跟踪 | 仅全场功率终值相近 |
| AVC | 电压或无功目标来源明确、分配方向、能力曲线及反馈正确 | `emsAvcFeedback` 有任意变化 |
| 调频/惯量 | 频率及变化率激励、死区/阈值、响应方向与退出 | 一次功率短时波动 |
| Admin | 浏览器真实操作、服务端状态及工业控制效果 | 页面能加载或单次 API 200 |

<p class="table-caption">表 8-8 功能覆盖率分母</p>

| 覆盖维度 | 固定分母 | PASS 要求 |
|---|---|---|
| 外部测量 | 当前启用的全部设备 × 实际外部读映射（含别名） | 100% 独立逐点对账及必要动态/边界场景 |
| 控制通道 | 全部启用设备 × 实际写点 | 100% INT-06 与对应真实 Server E2E 均通过 |
| 全场功能 | 全部批准的算法模式、正负边界及失效分支 | 100% 必测子用例通过 |
| 工业协议 | 全部启用外部协议及实际使用功能码/地址类型 | 100% 正常及非法边界覆盖 |
| Admin | 启用页面/功能/角色及关键操作 | 100% 必测项真实浏览器通过 |
| 故障 | 表 8-9 每个故障位置 × 必测运行阶段 | 100% 失效及恢复断言通过 |

<p class="table-caption">表 8-9 故障注入与恢复场景</p>

| ID | 故障 | 失效及恢复必须验证 |
|---|---|---|
| F-01 | DG 停止或源注入中断，GW2/GW1 仍在线 | 识别数据过期；不得以持续 TCP 成功判为新鲜；恢复后新值可见 |
| F-02 | GW2 停止、单设备端口断链 | 受影响设备失效，其他设备按契约继续；恢复无串台 |
| F-03 | Collector 停止、采样异常 | 下游陈旧识别；不伪造新样本；恢复实际新数据 |
| F-04 | NATS 不可用、断连、恢复 | 依实时通道覆盖/恢复语义验证；无无界积压或旧数据误当新值 |
| F-05 | Sink 停止或失去注入租约 | GW1 不伪造新鲜数据；恢复取得合法租约且不触发控制 |
| F-06 | GW1 停止或 DCEMS 与 GW1 断链 | DCEMS 通信状态、控制抑制及重连正确；恢复后重新读取并执行 |
| F-07 | Commander 明确拒绝、不可用 | 不宣称执行；DG 无意外状态变化；新命令在恢复后正确执行 |
| F-08 | Commander/GW2/DG 执行后响应丢失、超时或进程异常退出 | 原请求只查不重发，区分 UNKNOWN 与明确拒绝。旧写未收敛时拒绝冲突命令，收敛后按当前条件验证新请求 |
| F-09 | DG 模型输入拒绝或执行阶段失败 | 协议 ACK 不等于执行成功；实际反馈不伪造；恢复后合法输入生效 |
| F-10 | DCEMS Server 重启、数据库短时断连 | 实际 Manager、采集、历史、控制及 Admin 恢复；无旧指令重放 |
| F-11 | Admin 网络断开、会话过期、WS 断连 | 页面标识失效或明确错误；恢复后重新同步；不重复提交人工命令 |
| F-12 | 恒定 watch 点与真正数据冻结 | 区分两类场景，核查历史 30 s 监视重连行为；不通过随机扰动掩盖问题 |
| F-13 | 错误 token、权限、地址、unit、非法值及只读写 | 明确拒绝或按冻结契约处置，未授权调用无实际执行；管理口不暴露 |
| F-14 | Configuration 不可用或部分服务未激活新版本 | 不将目标版本冒充活动版本；混合版本不引起错误路由；恢复后验证一致闭包 |
| F-15 | 连续高频控制、队列满、重复及乱序 | 按既有有界队列和执行语义裁决，拒绝不执行，无过期目标覆盖或循环 |
| F-16 | 外部 Redis 禁用且网络禁止连接；测试监测实际连接 | 所有必测工业协议场景继续运行；无 SCADA Redis 请求；内部依赖不误禁用 |
| F-17 | 测量与命令共址并发、部分寄存器写入 | 不产生撕裂的有效输入或伪反馈；依实际协议契约拒绝或原子处理 |

故障类测试应同时记录注入时刻、持续时间、恢复窗口、控制请求身份、模型执行状态与三出口读回。AGC 的可行/不可行目标、单机限值、负载分配、禁控设备和调度失效必须分开裁决；AVC、PFR、惯量及 Admin 的功能结果不能彼此代替。性能目标按批准的正式运行工况执行，旧文档候选阈值不得自动升级为验收门限。执行前固定分母及独立预期 Oracle，BLOCKED/NOT_RUN 不从分母扣除。

## 8.10 EnergyManager 故障与性能量化

<p class="table-caption">表 8-10 EnergyManager 故障与性能量化（分类、工况）</p>

| 分类 | 工况 | 核验要求 | 裁决 |
|---|---|---|---|
| 已批准硬约束 | 控制周期、授权、设备 P/Q 可行性及实际指令限制 | 按 EnergyManager 冻结要求逐轮判定，不因超载放宽安全不变量 | TARGET_PASS/TARGET_FAIL |
| 能力探索 | 增加设备数、周期并发、输入更新速率及订阅连接 | 在事先确定的合理时间预算内测量最高持续合格负载及首次失效档位，不强行编造吞吐目标 | MEASURED |
| 故障恢复 | Redis/Commander/Configuration/G2 断连、旧配置和在途命令 | 分别记录故障检测、拒绝、不安全动作数量（应为零）及恢复时延；安全状态优先 | 按安全不变量判定并报告实测 |
| 共同控制 | DCEMS 与 EnergyManager 同时发命令 | Commander 的设备权限与 Fencing 不可被双输入路径突破 | TARGET_PASS/TARGET_FAIL |

若没有探测到上限，明确写“未触及上限”；不能把最高测试负载描述为物理上限。各项统计在整个真实控制链路运行期间收集，不以孤立算法 benchmark 代替。


## 8.11 PLC 多工业协议覆盖

**PLC 侧协议与 DCEMS 场站接口属于不同边界**。现场 PLC 及开发测试 G2+DG 模拟器需要覆盖 Modbus TCP、IEC 104、ADS；DCEMS 与唯一 G1 之间始终使用 Modbus。协议覆盖为强制真实测试维度，不得因某一协议当前实现未完成而删减对应验收项。

<p class="table-caption">表 8-11 PLC 工业协议与三业务 E2E 的覆盖矩阵</p>

| PLC 协议 | 真实采集 | Sink 三出口 | Commander 控制执行与反馈 | DCEMS 全闭环 | EM 全闭环 | 故障恢复 |
|---|---|---|---|---|---|---|
| Modbus TCP | 必测 | 必测 | 必测 | 必测 | 必测 | 必测 |
| IEC 104 | 必测 | 必测 | 必测 | 必测（G1↔DCEMS 仍为 Modbus） | 必测 | 必测 |
| ADS | 必测 | 必测 | 必测 | 必测（G1↔DCEMS 仍为 Modbus） | 必测 | 必测 |

每个协议至少覆盖连接、设备/点表身份、类型/字节序/单位、质量/时标、真实写入、超时/断线/重连、权限和 UNKNOWN、DG 状态真实变化与反馈再采集。还必须覆盖多协议设备同时运行时的采集任务、地址空间、设备身份及命令互不干扰。各协议的实际读/写能力先与相关冻结模块设计及生产 Adapter 对照；无法实现的场景标记 BLOCKED/NOT_RUN 和对应代码缺口，不得以测试客户端或协议 ACK 虚构 PASS。

ADS 对端可使用独立运行的工业网关 ADS 服务进程。必须通过真实 ADS/AMS 网络报文和独立读回验证，进程存活或端口可达不足以通过。覆盖读写、通知注册与取消、断线及重连。网关缺少某项能力时应使用具备该能力的独立软件对端补测，缺证据的项目单列阻断。不得用进程内替身代替真实通信。TwinCAT PLC 实机兼容性不纳入本轮软件验收分母，未测不计 PASS。

F-08 在隔离的软件环境中分别注入写前崩溃、写后回执丢失和延迟写，实际终止并重启进程。关联调用身份、请求 ID、命令 ID、协议帧、对端写入次数及审计。确认未发送时为 `NOT_SENT`，无法确定时为 `UNKNOWN`。核对重复查询和重启均不增加旧写次数，旧写未收敛时拒绝冲突请求，收敛后以新 ID 验证新命令仅执行一次。EnergyManager 分支须核对新周期输入及重新计算结果。不得以外部授权回执代替在途写入检查。

协议变体参数化到 XMOD-TC-001-01、XMOD-TC-004-01、E2E-TC-001、E2E-TC-002 和 E2E-TC-006 等适用用例；原有正式 TC 不删除，实际参数化 nodeid、源模型记录、真实协议证据、Commander 审计及独立读回均分别登记分母和结论。

# 9. 测试配置与环境基线

## 9.1 配置单一权威与生效语义

正式验收前同时锁定总册表9-1。若缺少目标值，应在能力测量后另行批准并重新执行生产验收。

Configuration使用独立Bootstrap，SQLite `meta_db_version.version=2.3.0`表示Schema兼容性。全部正式业务View唯一全局`config_hash`；业务Service冷启动或显式Reload获得完整类型化DTO并独立记录最后成功生效Hash。恢复数据库不隐式触发下游Reload。Configuration自身的授权Common.ReloadConfig仅重载自身Bootstrap。

## 9.2 运行前锁定的真实配置

| 配置类别 | 权威及执行前核验 |
|---|---|
| 管理DNS | 固定`configuration`，默认`configuration:50051`，不可回退固定IP；换IP必须重新解析 |
| 业务组件 | 统一受控wind-hub OCI镜像、Service/Task/设备/点表正式配置、真实健康和权限 |
| 中间件 | NATS/JetStream、Kafka、Redis、TDengine均为真实服务容器；隔离卷及独立客户端读回 |
| Vendor | DCEMS真实未修改的Server和必要配套容器、合法许可证、真实工业协议和独立数据 |
| 工业网络 | G2现场`device_field`、G1场站`plant_control`、共享管理Bridge，真实协议身份、地址及方向 |
| 测试基线 | 每轮run_id、源激励、Golden Data、三个末端、两种控制路径、故障窗口与分母执行前冻结 |


# 10. 测试用例与准入裁决

## 10.1 数据全链路场景

<p class="table-caption">表 10-1 数据全链路场景</p>

| ID | 源激励及跨模块运行 | DCEMS 末端 | Redis 末端 | TDengine 末端 |
|---|---|---|---|---|
| E2E-01 | 多风机不同风速与可用功率，10→12 m/s 阶跃 | 按真实协议读数与实际算法消费 | 独立最新值/时标读回 | 正式查询与独立 SQL 历史数据 |
| E2E-02 | PV 辐照/温度阶跃（实际启用时） | 设备及站控映射一致 | 值与覆盖规则 | RAW/PROTOCOL/BUSINESS 适用等级 |
| E2E-03 | BESS 充放电、SOC、无功正负 | 方向、能力边界与标识 | 实际最新值、时间和质量 | 全过程存储、质量与时序 |
| E2E-04 | GRID/PPC 电压、频率、并网点 P/Q | DCEMS 模式/有效位及输入更新 | 独立观测、无旧值冒充 | 物理数据与聚合 |
| E2E-05 | 固定种子随机和 CSV 重放 | 按实际采集窗及源序列对齐 | 最新值可重复 | 消费序列、去重和宽表行可追溯 |
| E2E-06 | 10 Hz 等多采样率/多设备并行 | 新鲜度、协议周期、串台 | 采样覆盖与 TTL | 数据点/s、宽表行/s、ACK/Offset |
| E2E-07 | 对完整链路注入断网/崩溃/恢复 | 失效判断、真实重新消费 | 失效与恢复、最新值 | 重试/恢复不丢可靠数据 |
| E2E-08 | Farm/Service/Task enable/disable、显式 Reload | 不产生新错误控制、旧配置失败回退 | 可见正确启停效果 | 不丢在途消息、历史可读 |
| E2E-09 | 系统一键部署与手动部署各完整运行一次 | 独立 Config 就绪、真实全链读回 | 真实读回 | 真实落地 |
| E2E-10 | 容量/长稳下全链路持续运行 | 测量/控制完成与反馈时延 | 延迟/覆盖/内存 | 吞吐、积压、offset 与持久化 |

同一轮源 run_id 必须至少一次完整贯穿三项启用出口；E2E-02～04 对不适用的设备类型只能在执行前根据实际当前 Compose 的业务服务选择集和已批准范围标明 NOT_APPLICABLE，不能在失败后降低验收分母。

## 10.2 用例测试与验收

11项完整跨模块与E2E用例均使用真实启动的业务和第三方容器，其正常、异常、恢复分支分别记载独立证据；不得将下游直写、Mock、Fake、Stub、替代Vendor Server的测试或单模块函数测试计为本章TC通过。

### 10.2.1 XMOD-TC-001-01 G2→Collector→NATS→Sink

<p class="table-caption">表 10-2 XMOD-TC-001-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | XMOD-TC-001-01；XMOD-UC-001；XMOD-SC-001-N、XMOD-SC-001-E、XMOD-SC-001-R；XMOD-UR-01、XMOD-UR-02 |
| 测试范围与环境 | cross_module/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 固定 G2 场景/已启用双通道；真实 G2、Collector、NATS、Sink，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | DG 发采样事件，经 G2/Collector 到 Sink；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 设备/质量/时间/批次身份一致；异常及恢复：失联、不合法质量不得编造 GOOD/丢失可靠 ACK；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.2 XMOD-TC-002-01 Configuration→业务服务显式 Reload

<p class="table-caption">表 10-3 XMOD-TC-002-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | XMOD-TC-002-01；XMOD-UC-002；XMOD-SC-002-N、XMOD-SC-002-E、XMOD-SC-002-R；XMOD-UR-01、XMOD-UR-06、XMOD-UR-09 |
| 测试范围与环境 | cross_module/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 整库合法恢复、相同/变化全局 View Hash、无关服务 View 变化、非法文件；Configuration + 业务服务，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | RestoreDatabase 后显式调用业务 ReloadConfig，查询 GetConfig；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | Configuration 全局 Hash 和模块实际生效全局 Hash 可独立读取；SYNCED/OUTDATED/UNKNOWN 可复验；异常及恢复：不自动 Reload，失败不可半生效；Hash 不可读取时 UNKNOWN；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.3 XMOD-TC-003-01 Sink→Kafka→Storage→TDengine

<p class="table-caption">表 10-4 XMOD-TC-003-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | XMOD-TC-003-01；XMOD-UC-003；XMOD-SC-003-N、XMOD-SC-003-E、XMOD-SC-003-R；XMOD-UR-01、XMOD-UR-02、XMOD-UR-07 |
| 测试范围与环境 | cross_module/reliability。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 可靠消息、混合设备、数据库故障；真实 Kafka、TDengine、Sink、Storage，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | 交付可靠消息并注入消费和持久化故障；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | Kafka ACK/offset 与物理行完整性关联；异常及恢复：持久化前不可 ACK，失效 pin 不得错误重放；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.4 XMOD-TC-004-01 G1→Commander→G2→DG

<p class="table-caption">表 10-5 XMOD-TC-004-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | XMOD-TC-004-01；XMOD-UC-004；XMOD-SC-004-N、XMOD-SC-004-E、XMOD-SC-004-R；XMOD-UR-01、XMOD-UR-03 |
| 测试范围与环境 | cross_module/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 有效控制、旧 Fencing、错误设备身份；真实 G1、Commander、G2、DG，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | 写入 G1 控制，经 Commander 追踪 G2 到 DG；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 请求状态与物理模型反馈一致；异常及恢复：旧授权/错设备不能执行；仅 ACK 不可成功；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.5 E2E-TC-001-01 DG 同源 DCEMS/Redis/TDengine 三出口

<p class="table-caption">表 10-6 E2E-TC-001-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-001-01；E2E-UC-001；E2E-SC-001-N、E2E-SC-001-E、E2E-SC-001-R；XMOD-UR-01、XMOD-UR-02 |
| 测试范围与环境 | e2e/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 真实单源 run_id 与全部启用出口；全链 Compose、真实 Vendor 许可，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | 同源刺激并独立从三个末端读回；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 数据身份、值、质量、因果可独立对账；异常及恢复：任何末端不新鲜/断链/旁路不计 PASS；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.6 E2E-TC-002-01 DCEMS AGC/AVC/PFR 控制与反馈

<p class="table-caption">表 10-7 E2E-TC-002-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-002-01；E2E-UC-002；E2E-SC-002-N、E2E-SC-002-E、E2E-SC-002-R；XMOD-UR-01、XMOD-UR-03 |
| 测试范围与环境 | e2e/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 真实 Vendor 算法与可控制物理源；合法 Vendor、G1/G2、Commander、DG，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | Vendor 产生控制→G1→Commander→G2→DG；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 执行状态、目标量与后续物理真值一致；异常及恢复：未授权/无物理反馈不能伪造控制闭环；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.7 E2E-TC-003-01 真实容器安装与 CLI/Compose 等价

<p class="table-caption">表 10-8 E2E-TC-003-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-003-01；E2E-UC-003；E2E-SC-003-N、E2E-SC-003-E、E2E-SC-003-R；XMOD-UR-01、XMOD-UR-06、XMOD-UR-09 |
| 测试范围与环境 | e2e/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 独立 Configuration、镜像 digest、真实网络；真实 Docker/隔离 Project、工业网络，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | 先后执行手动 Compose 和 CLI 部署；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 同样容器集、hash 与最终出口读回；异常及恢复：不能误启停 Vendor/Configuration 或删除外部资源；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.8 E2E-TC-004-01 全链共同负载能力测量

<p class="table-caption">表 10-9 E2E-TC-004-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-004-01；E2E-UC-004；E2E-SC-004-N、E2E-SC-004-E、E2E-SC-004-R；XMOD-UR-01、XMOD-UR-08 |
| 测试范围与环境 | e2e/performance。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 30/100/300 台、500 点、10 Hz；全链真实三出口与容量监测，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | 固定实测工况持续采样并观察全部出口；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 吞吐/时延/CPU/RSS/积压能力曲线和数据对账；异常及恢复：超载不能伪造能力达标或丢失已受理可靠消息；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.9 E2E-TC-005-01 全链故障与长稳

<p class="table-caption">表 10-10 E2E-TC-005-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-005-01；E2E-UC-005；E2E-SC-005-N、E2E-SC-005-E、E2E-SC-005-R；XMOD-UR-01、XMOD-UR-07 |
| 测试范围与环境 | e2e/reliability。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 网络、进程和中间件故障与持续采样；真实隔离 Stack、故障注入许可，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | 逐项注入故障并进行连续长稳观测；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 故障/恢复时序、三出口新鲜度、完整性和资源轨迹；异常及恢复：错控制、旧值伪新、可靠消息静默丢失必须 FAIL；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.10 E2E-TC-006-01 EnergyManager 真实控制闭环

<p class="table-caption">表 10-11 E2E-TC-006-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-006-01；E2E-UC-006；E2E-SC-006-N、E2E-SC-006-E、E2E-SC-006-R；XMOD-UR-01、XMOD-UR-04、XMOD-UR-09 |
| 测试范围与环境 | e2e/functional。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | DG 经采集链与 Redis 到 EM；有效目标及设备状态；真实 EM、Redis、Commander、G2、DG，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | EM 分配→Commander→G2→DG→再次采集；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 周期 ID、逐机设定值、request_id、实际 P/Q、下一采样窗；异常及恢复：失效输入、无权、UNKNOWN、Reload 失败不得产生不安全命令；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.11 E2E-TC-007-01 双控制路径授权与隔离

<p class="table-caption">表 10-12 E2E-TC-007-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-007-01；E2E-UC-007；E2E-SC-007-N、E2E-SC-007-E、E2E-SC-007-R；XMOD-UR-01、XMOD-UR-05 |
| 测试范围与环境 | e2e/reliability。逐分支登记真实调用、独立观测及可复现的测试标识 |
| 前置条件 | 正式设备授权归属、两侧真实请求；真实 DCEMS/依赖容器、EnergyManager、Commander、G1/G2、DG，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 工况与输入 | 同一run_id和源数据窗口下运行正常业务、边界、非法或失效输入及故障解除后的恢复分支 |
| 执行与观测 | 分别验证授权控制，再注入无权及旧 Fencing 请求；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | Commander 授权账本、两侧命令、Gateway 抓包、DG 真实反馈；异常及恢复：未定义并行控制授权时禁止同设备同时写入；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |
| 证据要求 | 镜像ID、Docker Project与网络、实际请求/响应、抓包、运行配置Hash、源及终端读回、故障注入/恢复时标、pytest nodeid和独立报告；未运行时NOT_RUN |

### 10.2.12 E2E-TC-008-01 在线评价与试验管理

**环境与输入。** 使用同一构建的真实服务、独立工作卷和项目。G2/DG 提供可复现实测源，经 Collector、JetStream、Sink、Kafka business Delivery 送达 EE。实时生产输入仍按 Redis 路径送达 EM。Web 经 HTTPS 发起授权操作。按实际生成信号和采样时间独立复算，不向中间件直接注入评价结论。

1. **E2E-SC-008-N。** 空工作卷首次初始化，逐表核对协议、单位、点及点表的主键与行数。追加风场，分别保存、发布、通知和核对。单项及全部部署验证停止状态，显式启动后验证任务。执行单机、群组、重复和参数扫描，核对每轮控制权、退出恢复和评价版本。以 EM、Commander、设备反馈和浏览器四方证据对齐时序。
2. **E2E-SC-008-E。** 同一设备分别施加保持恰好 20 秒和超过 20 秒的真实采样序列，另测无响应、质量缺失、跨月窗口和重叠条款。核对候选排除、合同判定、未稳定与数据不足的区别。断开 Storage、重启 EE、切断 Watch、撤销权限、制造失效发布基准和确认前掉线。验证无重复试验、无伪造发令时间、跨场泄露为零。无 EE 时生产周期仍继续。
3. **E2E-SC-008-R。** 恢复服务后核对分区前缀、原始样本标识、持久事件键与重复数。比较已保存的原判、同版重算及异版差异。没有历史证据的区间必须保留缺口。复核争用只允许一个后继。通过不依赖 EM 的第三方实测目标和反馈重复在线评价。

**裁决。** 同一 run_id 下保留输入时标与质量、配置版本、分区范围、响应指标的独立预期、误差边界、浏览器回执、台账、审计和原始库前后摘要。正式全链场景在隔离可控时钟环境跨账期，禁止改动生产时钟。实际时间分辨率不足的场景列为未验证。任一越权、重复控制、事件重复计费、未经证实的合格或重启重发均判失败。

## 10.3 DCEMS 控制闭环测试矩阵

<p class="table-caption">表 10-13 DCEMS 控制闭环测试矩阵</p>

| ID | 必测真实控制 | 最终独立断言 |
|---|---|---|
| CTRL-01 | 单设备有功上/下、零、限幅；无功正/负/零 | DCEMS 真实发令，目标设备执行与 P/Q 反馈，非目标设备不动作 |
| CTRL-02 | 启停/复位、模式切换、变化速率和惯量设定 | 真实工业写点、设备状态改变及后续物理响应 |
| CTRL-03 | 场站 AGC 目标阶跃、不可达目标、故障/禁控机组 | 独立按机组能力验证总功率、分配、速率、稳定误差、真实反馈 |
| CTRL-04 | 场站 AVC/无功及电压模式 | 方向、无功能力约束、并网点响应与模式实际生效 |
| CTRL-05 | 一次调频 PFR：死区内、边界、高低频与恢复 | 响应方向/幅值/限值、时延和退出，无旧命令继续执行 |
| CTRL-06 | 惯量响应：频率斜率正负、阈值/恢复 | 对频率变化率而非仅频率绝对值验证响应和退出 |
| CTRL-07 | 并发控制与多机异质约束 | 控制器所有权/仲裁、Fencing、幂等/顺序，无双控制、错设备和旧命令覆盖 |
| CTRL-08 | Gateway1/DCEMS 断链、陈旧测量与非法/缺失映射 | 不伪新、不虚报命令 APPLIED、不用 Redis/API 绕过工业协议 |
| CTRL-09 | 仅 ACK 但未执行、超时 UNKNOWN、反馈点缺失 | 请求级结果及物理反馈；缺真实执行证据必须 BLOCKED |
| CTRL-10 | DCEMS Server、数据库、许可、Admin/Web/API/WS | 真实 Manager/算法与采集线程在运行、真实展示和必要操作成功 |

DCEMS 的真实控制发送者必须来自 Vendor Server 的实际算法/操作路径，测试客户端写协议只能作为前置诊断，不能替代控制 E2E。已知 Vendor 自身的功能缺口如影响实际场景，应作为限制和证据登记，不能修改第三方源码绕过。

## 10.4 Storage 专项全链路验证

必须在 DG→Collector→Sink→Kafka→Storage→TDengine 的真实路径下验证 RAW/PROTOCOL/BUSINESS 三等级、PointTable 映射变更和采样时结构身份、GOOD/BAD/UNCERTAIN/NOT_COLLECTED、NULL、64 位 MIN/MAX、COUNT/AVG 精度约束、历史查询/聚合、去重、重放及 ACK 前物理持久化。不构造假 Kafka 消息来替代 E2E。30 台×500 点×10 Hz 目标和 100/300 台扩展均以本轮实测为准，旧容量报告只能作参考。

**控制增量验收边界。** CTRL-01 按对应物理量选择响应通道，同时保留全部反馈约束。CTRL-03 先确认场站入口与成员范围，不得将单机写入当成场级分配。CTRL-02、04 在本次增量范围内延期，保留完整用例，不能登记为通过。CTRL-05、06 仅在签发清单显式指定 MEASURED 时测量扰动、同一步频率及变化率和现场功率反馈，逐阶段留存，不能据此认定调频或惯量闭环达标。正式资格模式仍要求批准的判据。

**单机跟踪和越界。** 恒风工况单独签发，固定风速和风向，关闭湍流，仅验证确定性跟踪，保留各阶段原功率区间、样本数和期限。原湍流工况单列报告。对于 DCEMS 的 0～2000 kW 有功入口，显式签发的 4500 kW 越界负例必须返回指定范围错误，保留 G1 历史锚点，观察窗内无目标写入且 DG 连续步设定不变。应答拒绝不证明下游限幅执行，原下游限幅试验仍需单独证明。

**物理时标诊断。** 按单点窗口内唯一且一一对应的 Modbus FLOAT32 值报告采样时刻与 DG 时刻之差。重复数值不认领，诊断不得替换原覆盖率或更改时间容差。

**CTRL-07 同设备并发。** 两次合法独立请求逐一关联 G1、Commander 与 DG。按 Commander 受理顺序核对同设备 FIFO，前条结算不得晚于后条开始执行，逐条以独立 DG 录制核实请求身份、实际目标、执行步与该步设定值。两次快速写入可能落在同一上位机采样周期，末条执行后在签发的期限内另核对 DCEMS 实测有功反馈范围。不得用一次回采证明两条指令各自稳态跟踪。禁止重复、倒序及执行重叠，不对整个窗口施加只允许成功一条的限制。

**CTRL-08 暂停恢复。** 隔离栈须有本次暂停期间发往目标 G1 的真实目标写入证据。客户端超时、明确失败和成功应答单列，均不能证明控制执行。不得重发不确定请求。须保留连续事件锚点和目标路由，恢复后积压目标写入、Commander 提交及 DG 执行均为零。独立核对物理步与恢复后新指令，缺少真实发包证据时阻断。断链期间不要求 DCEMS 返回成功。

## 10.5 Redis 专项全链路验证

必须在 DG→Collector→NATS→Sink→Redis 的真实路径下验证：正确的业务点身份、时间、质量、最新值覆盖、TTL/过期、设备隔离、多采样率、重启恢复和输出目标停用；不能直接向 Redis 写测试数据并将其作为全链路 PASS。可选其他 Sink 出口仅做单独诊断，不增加本轮第四个终点。

## 10.6 完整链路验收边界及阻断处理

完整 E2E 必须使用实际同源生成数据与真实工业控制。每个规定场景的验收分母在测试执行前冻结：源 DG/G2、Collector、NATS/JetStream、Sink、Redis、G1/Modbus、Kafka/Storage/TDengine 以及要求 DCEMS 控制反馈的 Commander/G2/DG 逐跳验证；源身份、点表及协议地址、过程时标、Ack/Offset、终端读回、命令实际状态和物理反馈需有独立证据。

DCEMS 许可、网络或第三方实际消费者不可用时，**涉及该真实消费者的完整场景标记 BLOCKED**，不得用替代客户端、直接写消息队列或缩减三出口分母取得 PASS。Storage 历史重映射、Gateway Sink 目标身份冲突、部署环境与质量故障注入均以正式负面测试覆盖；任何失败、跳过及未执行应保留在分母和验收报告中，不能把阶段性历史结果写为当前设计通过结论。

## 10.7 Storage 真实落地专项矩阵

<p class="table-caption">表 10-14 Storage 最终落库、查询与恢复验证</p>

| ID | 完整链路下的实际事件 | 独立验收判据 |
|---|---|---|
| ST-E2E-01 | 首次可靠设备记录写入 | Database、Supertable、Subtable 按规范创建；SQL 与 QuerySamples 一致 |
| ST-E2E-02 | 三等级分别交付并归档 | RAW/PROTOCOL/BUSINESS 身份、值、质量分别核验，不合并负载分母 |
| ST-E2E-03 | int/uint/float/bool/text/bytes 和 NULL | 类型、数值、质量位及微秒时标保真 |
| ST-E2E-04 | 重复消费与同键不同值 | 幂等、按 Offset 顺序完整覆盖、NULL 不丢 |
| ST-E2E-05 | Kafka/TDengine 故障与 Storage 重启 | 未确认写入回读核验，Offset 连续且无错误跳过 |
| ST-E2E-06 | 不同 PointTable 历史数据 | 旧数据解释保持固定，不由当前配置覆盖 |
| ST-E2E-07 | 分页、过滤、统计与导出 | 半开时窗、Quality、分组和最终文件可独立复核 |
| ST-E2E-08 | 阻断分区和任务恢复 | 权限、状态、错误分类、expected_offset 防跳过 |

这些 Storage 专项条目细化原有三数据出口 E2E 的历史验收工况，不降低历史 48 个测试收集节点的可比性。历史 48 节点是既有代码测试快照，**不构成完整系统的全部正式验收分母**：还必须纳入 EnergyManager、双控制通路隔离、Common 九项 RPC 等目标工况，逐一建立实际 pytest nodeid 后重新计算完整分母；不能用历史节点数量抵销新增用例。


## 10.8 DCEMS 工业协议接口与模型能力验收

各场景按工业协议映射逐点确认输入、实际消费者和独立模型反馈。缺少投入证据时保留适用场景并说明阻断原因。

<p class="table-caption">表 10-15 功能级外部输入</p>

| 功能 | 必须核实的外部输入 | 候选协议设备 | 验证要求 |
| --- | --- | --- | --- |
| AGC | 调度有功目标、有效/使能、模式 | 调度或站控装置 | 逐点证明指令进入目标算法 |
| AVC | 无功/电压目标、有效/模式、并网点电压和无功 | 调度、升压站 | 按控制模式核对目标单位和有效位 |
| 一次调频 | 电网频率、调频使能/目标、测量功率 | 电网、独立调频装置 | 验证频率源、动作方向和贡献量 |
| 惯量响应 | 频率及变化率、使能、目标和限值 | 电网或调频装置 | 区分外部输入和内部计算 |
| 升压站 | 并网点有功、无功、电压、电流、频率 | 升压站 | 核对站控地址、倍率与测量边界 |
| 光伏/储能 | 状态、功率、SOC 与控制 | 对应设备 | 按实际设备能力明确适用范围及证据 |

<p class="table-caption">表 10-16 工业协议数据源到消费者</p>

| 功能 | 源头与工业协议注入点 | DCEMS 内部实际消费者 | 验收条件 |
| --- | --- | --- | --- |
| 单机遥测 | GW1 Modbus HR/DI，DCEMS `edgeServers` + `edgeaddrset` | 风机实例、全场聚合 | 当前 DB 种子逐点匹配，独立协议抓包和变量状态对账 |
| 单机遥控 | DCEMS `EdgeManager.control` → GW1 Modbus | GW1 写事件 → Commander → GW2 → DG | 每种功能码及每个控制地址均具备真实响应和拒绝证据 |
| AGC 外部目标 | GW1 的调度设备采集点 | `emsGridDispatchAct` 与 `ActPowerFun` | 证明 Getter→全场变量更新→算法动作，并检查数据失效 |
| AVC 外部目标 | GW1 调度设备采集点 | `emsGridDispatchReact` 与无功算法 | 同上，且单位及符号方向明确 |
| 并网点测量 | GW1 站控设备采集点 | `SyzDevice` 或全场测量变量 | 独立测量进入指定算法而不只是缓存 |
| 调频与惯量 | GW1 电网/调频设备采集点 | `FreActPowerFun`、惯量算法输入 | 频率/变化率/模式/使能/目标各自确定唯一真实生产者 |

<p class="table-caption">表 10-17 仿真模型能力及独立真值</p>

| DCEMS 需求 | 推荐验证对象 | 需要的 DG 可写输入/真值 | 独立判据 |
| --- | --- | --- | --- |
| 风机瞬时有功、无功 | WTG | 实际功率/无功输出、时间戳 | 依据时间戳比对模型输出及采集换算 |
| 三叶片角度/转矩/转速 | WTG | 三角度、转矩与转速真值 | 核对叶片索引、方向及单位 |
| 有功限额、无功限额 | WTG | `INPUT` 可写限值及动态执行状态 | 确认真实可写点、限额变化与执行反馈 |
| 启停、复位、控制模式 | WTG | 模型事件/状态机与受理回执 | 命令边沿与模型状态迁移分别核验 |
| 十秒/六十秒均值与累计电量 | WTG/测量投影 | 明确采样窗口、积分规则及开机累计 | 以独立窗口和积分结果为准 |
| 电网频率/电压 | GRID | 外部受控频率/电压、变化率真值 | 测量时标与受控扰动起点可关联 |
| 并网点全场有功/无功 | GRID/厂站汇聚 | 多机聚合及损耗规则 | 按并网点口径扣除同一边界损耗 |
| AGC/AVC 指令源 | 测试侧调度装置投影 | 可重复的调度阶跃与模式切换 | 设备级目标可沿真实链路追踪 |
| 一次调频/惯量激励 | GRID/调频投影 | 频率阶跃或斜率、响应持续时间 | 事件时窗内保留未干预基准及反馈 |

<p class="table-caption">表 10-18 测量与控制双向映射字段</p>

| 矩阵 | 必备字段 |
|---|---|
| 测量矩阵 | DCEMS deviceId/varPath、GW1 点身份/地址、Sink 源/目标、Collector 点身份、GW2 点身份、DG 模型变量、类型、单位、缩放、字序、采样周期、容差、证据 |
| 控制矩阵 | DCEMS deviceId/varPath、GW1 写点及功能码、Commander 目标设备/点、GW2 执行目标、DG 可写变量、合法范围、执行状态、反馈点、超时、证据 |

验收时逐项建立“源设备实例/工业地址 → G1 变量 → DCEMS 协议读取端 → 业务变量消费者 → 控制/测量效果”的实际证据链。历史表中的 A/B/C/D 能力判断只用于确定核验任务，不能将待验证的模型能力宣称已实现。与当前数据模型不一致的历史文件名及地址一律不作为配置依据。对一对多协议别名，须在 DCEMS 协议视图处理，不修改风电侧业务点唯一性。

## 10.9 EnergyManager 真实控制全链路专项验收

以下为正式目标测试场景；每条用例要求真实进程、真实通信及设备/模型最终反馈。只测试目标计算函数或使用外部替身执行 EnergyManager 模块内链路的结果，仅作为单模块证据。真实分段互操作按第 4 章及第 7 章执行，不代替本节完整链路。

<p class="table-caption">表 10-19 EnergyManager 真实控制全链路专项验收（用例 ID、测试输入与主要工况）</p>

| 用例 ID | 测试输入与主要工况 | 核心断言 | 必备独立证据 |
|---|---|---|---|
| EM-E2E-01 | DG/G2 产生多设备正常、坏质量、过期和缺测输入 | Collector→NATS→Sink→Redis→EnergyManager 真实贯通；坏质量/过期不得参与有效控制 | 独立源样本、Redis 读回、EM 周期输入记录 |
| EM-E2E-02 | AGC 目标与多个不同可用容量的设备 | 有功逐机分配约束正确，Commander 逐项执行与 DG 实际响应关联 | 周期 ID、逐机 P 设定、request_id、模型反馈 |
| EM-E2E-03 | AVC 目标及功率因数/无功边界 | 无功逐机分配符合设备能力并独立执行确认 | Q 目标、约束计算、Commander 结果及 Q 测量 |
| EM-E2E-04 | AGC/AVC 同时运行并加入适用的 PFR/INR/PVR 事件 | P/Q 同时满足可行域，模式优先级、事件结束和设备级提交仲裁正确 | 输入事件标识、控制周期、P/Q 目标及结果 |
| EM-E2E-05 | 能力动态下降、控制权收回、设备断连 | 不发不安全新命令，已在途和 UNKNOWN 状态得到保守处理 | 设备状态、闭锁事件、Commander 历史及实际写入数 |
| EM-E2E-06 | Commander 响应超时或中断、G2 I/O 未终结 | 不盲目更换 request_id 重放，不把 ACCEPTED 当物理达标 | 请求查询、Fencing、设备实际变化与审计 |
| EM-E2E-07 | CLI 更新 Configuration，显式 Reload EnergyManager | 候选与实际生效配置区分；旧周期/新周期无混用，失败保留旧配置 | SQLite 全部正式业务 View 的全局 config_hash、GetConfig、周期快照及 Reload 结果 |
| EM-E2E-08 | CLI 遥控使能、遥调目标及订阅控制数据 | Common 九项 RPC（八项 Unary、一项 Watch）及 EM 六项专用 Unary RPC 的权限、结果、逐设备完整业务 Topic 订阅一致 | CLI/RPC、订阅记录、拒绝原因与时标 |
| EM-E2E-09 | 真实多设备长时控制、订阅客户端慢消费及负载递增 | 固定业务周期硬约束不破坏，报告可持续设备数、时延 P50/P95/P99、CPU/RSS、积压、失败边界 | 负载阶梯、完整窗口原始指标及真实反馈 |
| EM-E2E-10 | DCEMS 与 EnergyManager 发起同设备并发控制需求 | 双通道冲突不绕过 Commander，逐项权限与最终执行状态可追溯 | 两侧真实请求、Commander 请求账本、Gateway/DG 反馈 |

专用验收必须保留全部适用模式、异常和恢复场景；不因当前代码缺少实现或测试文件而从正式测试分母中删除。完整 E2E 不允许 Mock 替代任何必经业务模块、DCEMS 或底层工业协议路径。

<p class="table-caption">表 10-20 EnergyManager 模块用例对应的真实跨模块验收责任</p>

| 源模块用例 | 本文既有测试归属 | 必须取得的真实互操作证据 |
|---|---|---|
| EM-UC-01 / TC-01 | INT-09、E2E-TC-006-01、EM-E2E-01～06 | Configuration 类型化模型与映射、真实采集到 Redis 的输入、逐机 P/Q、Commander 实际请求与 G2/DG 独立反馈；能力不足、过期、失权、P/Q 冲突与 UNKNOWN 不产生非法写入 |
| EM-UC-02 / TC-02 | E2E-TC-006-01、EM-E2E-08、第 7 章 | CLI 到真实 RPC 的使能、目标及鉴权；合法请求与执行关联，非法或重复请求无额外写入 |
| EM-UC-03 / TC-03 | E2E-TC-006-01、EM-E2E-08～09 | 真实周期输入、中间量、分配、执行结果和设备状态关联；慢消费、Gap、取消不阻塞实际控制 |
| EM-UC-04 / TC-04 | XMOD-TC-002-01、EM-E2E-07 | 真实 Configuration 同事务 DTO/Hash、显式 Reload 四态、在途请求与配置切换仲裁；失败保留旧生效配置 |
| EM-UC-05 / TC-05 | INT-09、E2E-TC-005-01、E2E-TC-006-01、EM-E2E-05～06、09 | 真实依赖断连、恢复、重启及历史在途请求查询；无盲目重发，重新取得有效输入和授权后恢复控制 |

以上为既有场景的责任映射，不增加重复 TC 或改变模块 UC/SC 分母。实际执行矩阵按第 2.3 节追溯适用的 SC 正常、异常和恢复分支，并分别记录真实服务、接口、时标、请求 ID、独立读回及裁决。纯算法或本模块内部异常保留在独立模块验收，不要求为其另造跨模块用例。

## 10.10 证据分母与状态

**验收门禁与设计证据边界：** 本文档定义的是目标验证条件，静态修订或 Descriptor 对照不等于测试执行。先通过各模块的最小 UC 工况，再判定跨模块分段与全链路；测试框架标记按总体设计第 6.3 节的维度分类，所有 Marker 与 pytest nodeid 以实际收集的测试源码 SHA、nodeid 和正式设计需求为准。对新增的 Watch / 配置 Hash / 工业协议互操作工况，若生产接口或真实依赖尚未具备，则保留 NOT_IMPLEMENTED（能力差异）与 BLOCKED/NOT_RUN（执行裁决），不得登记 PASS。

所有启用设备×实际点表和协议映射、三条数据出口、DCEMS 与 EnergyManager 的必测控制闭环、双控制通路权限隔离、故障位置和恢复场景均在执行前固定分母。FAIL/BLOCKED/NOT_RUN 不得因输出简化而从分母移除。未部署的可选设备功能只有在运行前明确获批时才记 NOT_APPLICABLE。

## 10.11 全链路及生产准入条件

<p class="table-caption">表 10-21 完整全链路验收裁决条件</p>

| 裁决项 | 完整通过条件 |
|---|---|
| COMMON_PATH | DG→工业源→Collector→NATS/JetStream→Sink 的真实公共链 PASS |
| FL-DCEMS | **公共链+Sink→Gateway1→DCEMS**，实际消费、工业读写和启用的控制闭环 PASS |
| FL-REDIS | **公共链+Sink→Redis**，独立 Redis Client 全量读回 PASS |
| FL-TD | **公共链+Sink→Kafka→Storage→TDengine**，独立 SQL/Storage 查询、物理数据和可靠确认 PASS |
| FL-EM-CTRL | **公共链+Redis→EnergyManager→Commander→G2→DG→再次采集**，逐机 P/Q、执行及物理反馈实际 PASS |
| FL-EM-COEXIST | 正式权限下两路控制通路隔离、无权/旧 Fencing 请求拒绝并有独立证据；未确认并行授权不得同设备双主站 |
| FL-EE | INT-12、INT-13 与 E2E-TC-008-01 分支齐全，线上、重算、审计与隔离证据相符 |
| CONFIG_LIFECYCLE | 独立 Config、两引导参数、Info/Status、Reload、Restore 不联动均 PASS |
| RESILIENCE | 三出口实际全链故障隔离与可靠数据不丢失 PASS |
| CAPACITY | 完成真实共同负载下的能力测量；当存在正式冻结的生产能力目标时，再独立裁决是否达标 |

**FULL_CHAIN_PASS=YES** 必须以上所有必测项目（含 FL-EM-CTRL、FL-EM-COEXIST、FL-EE）实际执行且 PASS，同时所有必测模块 UC、Common 九项及适用的 Watch 业务 Topic 均有可核验的原始证据；仅发布设计文档不得计为 PASS。**任何单独 INT 或单出口 PASS，均不能作为 FULL_CHAIN_PASS**。若 Gateway1 工业输出与 DCEMS 的真实协议接口尚未实现、第三方镜像/许可缺失，FL-DCEMS BLOCKED 且 FULL_CHAIN_PASS=NO；不能通过修改 Vendor、模拟 DCEMS 或切到 Gateway2 绕过阻断。

不得因为“DCEMS 独立文档删除”就降低原先已有的 AGC、AVC、PFR、惯量、设备级控制、Server/Admin 或其他安全判据。真实 Vendor 因构建/协议实现缺口导致的控制功能限制应清楚记录每项限制与相应 BLOCKED。



### 10.11.1 EnergyManager 验收裁决与完整性

对 EM-E2E-01～10 十项场景分别报告 PASS、FAIL、BLOCKED、NOT_RUN 和 NOT_APPLICABLE；配置、硬件或许可未具备时不以模拟值补齐完整链路。所有控制路径要求独立观测设备/模型反馈，满足安全不变量优先于性能探索。验收记录需包含输入时间窗口、真实容器版本、全局 config_hash、命令 request_id 与故障注入证据。

全链路验收报告除原三数据出口外必须单列 `FL-EM-CTRL` 、`FL-EM-COEXIST` 和 `FL-EE`。分别记录场景总数、PASS/FAIL/BLOCKED/NOT_APPLICABLE 各自分母、执行版本、环境及真实独立证据。任何必须场景因容器缺失、许可证、接口未实现或配置缺口导致无法执行，必须如实标记 BLOCKED；不能将“未执行”计为通过，也不以 DCEMS 现存已知服务缺陷自动否定 wind-hub 自身通过的已完成子项。

针对两个控制分支分别判断：计算目标正确、Commander 真实接收与执行、G2/设备有可观测反馈、异常闭锁与恢复安全。总体设计仅确认两套控制需求均经 Commander，没有赋予同设备无条件双主站控制权。必须按实际设备授权验证，未定义安全并发授权时只允许分别运行并验证无权请求拒绝，不能凭测试设计引入新的仲裁协议。没有真实设备/模型反馈时不能裁决完整控制闭环通过。



### 10.11.2 全套生产代码准入最终裁决

<p class="table-caption">表 10-22 设计冻结、测试执行与生产准入裁决</p>

| 裁决 | 必备依据 | 未满足时的结论 |
|---|---|---|
| DESIGN_FROZEN | 最新 Common、总体逻辑架构、Configuration、Core、软件设计模板以及各模块正式冻结设计无冲突；图形、公式和 UR/UC/SC/异常追溯完成实际核验 | DESIGN_NOT_FROZEN；不能用提交记录代替验证 |
| MODULE_ACCEPTED | 所有适用模块正式设计 UC/SC/异常/TC（按参与模块的正式需求与用例清单确定分母）均有正常、边界、异常、恢复的真实执行证据 | MODULE_ACCEPTED=NO，历史 UC/TC 不重复计入正式 UC 分母 |
| COMMON_ACCEPTED | 所有适用业务服务的 Common 九项 RPC 及 Watch 首次快照、推送、Gap、取消、授权及专用 RPC 完成真实测试 | COMMON_ACCEPTED=NO |
| FULL_CHAIN_PASS | 三条真实数据出口、DCEMS 控制闭环、FL-EM-CTRL、FL-EM-COEXIST、故障和性能安全场景全部真实 PASS | FULL_CHAIN_PASS=NO；FAIL/BLOCKED/NOT_RUN 不得删减分母 |
| PRODUCTION_ENTRY | DESIGN_FROZEN、MODULE_ACCEPTED、COMMON_ACCEPTED、FULL_CHAIN_PASS 均满足，独立复审证据与候选生产制品版本一致 | PRODUCTION_ENTRY=DENIED |

<p class="table-caption">表 10-23 生产准入证据索引</p>

| 证据组 | 可复核内容 | 验收归属 |
|---|---|---|
| 版本和制品 | Git SHA、镜像 digest、Proto Descriptor、部署 Manifest、Schema 与配置全局 Hash | 公共契约和部署 |
| 需求与模块 | 所有参与模块 UC/SC/异常/恢复的完整分母、验收主表、实际 pytest nodeid 和执行记录 | 各模块正式《测试与验收》章节 |
| DCEMS 控制 | Vendor 许可和真实镜像、工业抓包、G1→Commander→G2、DG 物理状态与反馈再采集 | FL-DCEMS |
| EnergyManager 控制 | Redis 真实输入、周期状态、逐机 P/Q、Commander 请求 ID、DG 物理真值与再次采集 | FL-EM-CTRL |
| 控制权冲突 | 正式控制权配置、两侧真实请求、Commander 权限与 Fencing 账本、无越权写入 | FL-EM-COEXIST |
| 存储与可靠性 | Kafka/JetStream 确认、TDengine 独立查询、UNKNOWN/断链/重启恢复和时间证据 | FL-TD / RESILIENCE |
| 性能与容量 | 固定工况、阈值、P50/P95/P99、吞吐/积压、闭环时延、安全约束和原始测量 | CAPACITY |

设计冻结仅批准据此开展生产代码实现和独立验收，不能自动批准生产投入。只有同一候选版本的全部必要实际证据经过独立复核，方可记 `PRODUCTION_ENTRY=ALLOWED`；否则必须记 `PRODUCTION_ENTRY=DENIED`。DCEMS 外部缺陷与 wind-hub 缺陷需独立归责，但不得以外部缺陷使相应真实闭环获得 PASS；未定义同设备双主站授权时禁止同时写入，控制方案须按正式配置隔离验证，同时保留越权拒绝场景。

## 10.12 系统级需求—用例—场景—测试双向追溯

表10-22须与总册表14-1联合判定。原分段、三出口、完整控制、评价、入口和运行专项均须通过。临时延期的 CTRL-02、04 仍是完整生产必测项。

<p class="table-caption">表 10-24 系统级UR—UC—SC—TC追溯矩阵</p>

| 系统级 UR | 适用完整 UC | SC（含正常/异常/恢复） | 独立 TC | 必备证据 |
|---|---|---|---|---|
| XMOD-UR-01 | XMOD-UC-001、XMOD-UC-002、XMOD-UC-003、XMOD-UC-004、E2E-UC-001、E2E-UC-002、E2E-UC-003、E2E-UC-004、E2E-UC-005、E2E-UC-006、E2E-UC-007 | XMOD-SC-001、XMOD-SC-002、XMOD-SC-003、XMOD-SC-004、E2E-SC-001、E2E-SC-002、E2E-SC-003、E2E-SC-004、E2E-SC-005、E2E-SC-006、E2E-SC-007（各-N/-E/-R） | XMOD-TC-001-01、XMOD-TC-002-01、XMOD-TC-003-01、XMOD-TC-004-01、E2E-TC-001-01、E2E-TC-002-01、E2E-TC-003-01、E2E-TC-004-01、E2E-TC-005-01、E2E-TC-006-01、E2E-TC-007-01 | 全部参与容器镜像ID/进程与依赖READY、独立真实观测；缺失任何必经组件 BLOCKED，不允许Mock/Fake/Stub、Lite Broker、旁路写入 |
| XMOD-UR-02 | XMOD-UC-001、XMOD-UC-003、E2E-UC-001 | XMOD-SC-001、XMOD-SC-003、E2E-SC-001（各-N/-E/-R） | XMOD-TC-001-01、XMOD-TC-003-01、E2E-TC-001-01 | DCEMS真实工业消费、Redis独立读回、Kafka→Storage→TDengine独立SQL与正式查询一致；任一出口缺失FULL_CHAIN_PASS=NO |
| XMOD-UR-03 | XMOD-UC-004、E2E-UC-002 | XMOD-SC-004、E2E-SC-002（各-N/-E/-R） | XMOD-TC-004-01、E2E-TC-002-01 | 真实控制发令、授权、I/O执行及DG物理反馈重新采集；协议ACK或客户端代替发令不得PASS |
| XMOD-UR-04 | E2E-UC-006 | E2E-SC-006（各-N/-E/-R） | E2E-TC-006-01 | 周期、逐机P/Q、Commander状态、G2/DG物理反馈及下一次采样可关联；UNKNOWN不可盲重发 |
| XMOD-UR-05 | E2E-UC-007 | E2E-SC-007（各-N/-E/-R） | E2E-TC-007-01 | 无权或旧请求拒绝且设备无副作用；未定义同时授权时不得两主站写同设备 |
| XMOD-UR-06 | XMOD-UC-002、E2E-UC-003 | XMOD-SC-002、E2E-SC-003（各-N/-E/-R） | XMOD-TC-002-01、E2E-TC-003-01 | 容器真实READY与活动Hash可核；Restore不自动Reload，合法显式Reload原子生效；Configuration独立于CLI生命周期 |
| XMOD-UR-07 | XMOD-UC-003、E2E-UC-005 | XMOD-SC-003、E2E-SC-005（各-N/-E/-R） | XMOD-TC-003-01、E2E-TC-005-01 | 不伪新、不静默丢可靠消息、不越权控制；恢复后在新采样窗口独立核对三出口、控制及持久化 |
| XMOD-UR-08 | E2E-UC-004 | E2E-SC-004（各-N/-E/-R） | E2E-TC-004-01 | 测吞吐、P50/P95/P99、CPU/RSS、积压、错误与安全约束，实测上限及不确定性；不预设无依据的性能达标 |
| XMOD-UR-09 | XMOD-UC-002、E2E-UC-003、E2E-UC-006 | XMOD-SC-002、E2E-SC-003、E2E-SC-006（各-N/-E/-R） | XMOD-TC-002-01、E2E-TC-003-01、E2E-TC-006-01 | 真实Descriptor及业务输出、Watch首帧/推送/Gap/取消、错误/超时与配置Hash一致；缺接口NOT_IMPLEMENTED并阻断相关E2E |
| XMOD-UR-10 | E2E-UC-008 | E2E-SC-008-N、E2E-SC-008-E、E2E-SC-008-R | E2E-TC-008-01 | 控制与评价隔离、身份可追踪，缺失不冒充达标 |

每项UC和TC必须至少属于一个正式系统需求，系统需求的正常、异常、恢复覆盖须从真实运行输入和独立观测反向校核；未实现接口或第三方容器缺失时保持BLOCKED/NOT_RUN，不因复用相同场景而减少必测分母。

## 10.13 统一验收分母与故障判据

<p class="table-caption">表 10-25 模块、INT、业务 E2E 和联合 E2E 验收责任</p>

| 层级 | 范围 | 独立 PASS 判据 |
|---|---|---|
| Module | 各模块设计书内 TC | 本模块独立逻辑和规定真实 Adapter 通过；外部模块可使用契约替身 |
| INT | 表 4-1 分段及必要协议参数 | 全部参与本段的真实服务、真实协议与异常/恢复证据；不替代完整 E2E |
| E2E-DCEMS | 模拟 PLC→Collector→Sink→同一 G1↔DCEMS→G1→Commander→模拟 PLC | Vendor 实际算法/Modbus 控制写入、G1 正式转发、Commander 终局、DG 真实状态及再采集 |
| E2E-EM | 模拟 PLC→Collector→Sink→Redis→EM→Commander→模拟 PLC | Redis 真实源输入、EM 实际周期/目标、Commander 终局、DG 执行及再采集 |
| E2E-STORAGE | 模拟 PLC→Collector→Sink→Kafka→Storage→TDengine | Kafka 身份/位点、TDengine 独立 SQL、Storage 正式查询及质量/时间完整性 |
| E2E-EE | 实测业务值、EM 控制观测、EE 与 Web | FL-EE 的真实链路、无 Storage 分支及独立证据齐全 |
| E2E-JOINT | 一次源激励，同窗三个数据末端；两控制方案按正式设备授权切换 | 单一 run_id 与时间窗口、各出口独立对账、两路控制请求与物理反馈、越权拒绝 |
| E2E-OPS | 安全、故障、长稳、容量与部署 | 三出口全链 600 秒、每 30 秒指标、资源/积压曲线、真实容器与工业协议证据 |

第 4 章的 INT 分段与第 10 章完整用例分别统计。每个适用协议组合保留独立执行标识、真实环境和裁决。未执行、依赖受阻与明确不适用分别登记，禁止用单个默认协议的结果覆盖其他协议。

**故障与身份判据。** 不同 Bootstrap 子集可能指向同一 Kafka 集群，按真实集群标识和消费组核实唯一性。跨主机迁移须独立验证旧实例已隔离。注入 TDengine 原生连接挂起与 SIGTERM，核对退出时限、资源回收及位点安全。单独 Storage 吞吐量不能替代三出口同窗实测。

**页面与服务联合验收。** 以 Web App 表 3-1 和第 9 章为操作范围，表内路径相对 /api/v1，逐项实例化 Web Server 表 7-1、7-2 的全部方法。对同一输入分别捕获 Mock 与正式响应的状态、字段、空值、权限、分页、错误和下载头，动态 ID 按关联关系核对。浏览器本地筛选、切换、缩放、返回、草稿比较及取消确认断言零远程写入。每个远程变更均覆盖确认、重复提交、并发基准过期、失权、写后断链、回读和恢复。预留页面只验证提示与零副作用。

<p class="table-caption">表 10-26 Web 操作与系统验收矩阵</p>

| 编号与入口 | 操作及契约 | 依据、故障与恢复判据 |
|---|---|---|
| WEB-01 设备总览 | /monitor、/devices/{id}、/observations、/samples，筛选、详情、趋势、事件定位 | Web TC-06；断流、撤权、重连，区分全场与筛选统计，源时标不变 |
| WEB-02 告警与故障 | /alarms、/faults、确认、录波与文件下载 | Web TC-06；触发、抑制、先恢复后确认、重启和规则换版，开放事件唯一，缺失证据可见 |
| WEB-03 全场与单机控制 | /energy、使能、目标、解除、/commands 及结果 | EM TC-01、TC-02，Commander TC-02；拒绝互锁失效，核对实际发送、超时未决与独立反馈 |
| WEB-04 控制参数 | /project/resources/{kind}、/project/changes，节点、批量角色、全局参数、差异、保存 | Web TC-01、TC-02；上游缺失禁用，单位、角色、批改和引用全量回滚 |
| WEB-05 运行调试 | 试验管理、单机及群控响应、时序、参数整定和记录；/trials、中止、轮次、/control/history | Web TC-04、EM TC-02、TC-03；扫描重复、全组准入、失联恢复、五阶段缺口及跨实例时钟 |
| WEB-06 运行评价 | 总览、响应、持续、性能、考核归因、规则；/evaluations、/statistics、复核、/replays、项目变更 | EE TC-01 至 TC-05；无页面持续消费，跨价段、封顶、豁免、原判保留，缺 Storage 可查不可虚构复盘 |
| WEB-07 实时与历史工作台 | /observations、/samples、/exports 和下载 | Web TC-06、Storage TC-03；不同主机无共享卷，验证 ReadExport 分块完整性、多页快照、过期、跨场拒绝及缺口 |
| WEB-08 六类分析工具 | /analysis/plans、任务启动、查进度、取消和导出 | Web TC-06；频谱峰值、分位、辨识残差、相关滞后、判别回归误差、聚类与降维分别对照已知输入 |
| WEB-09 六类主题 | 同一分析接口选择异常识别、故障归因、对比验证、工况分组及载荷谱、模型偏差、疲劳损伤 | Web TC-06；核对异常区间、候选顺序、同窗、分箱、残差、循环计数，缺 S-N 禁止报损伤 |
| WEB-10 应用部署、链路、服务配置 | /deployment、计划、单项及全部部署、启动、停止、项目变更 | Web TC-03；外部不可写、资源冲突、管理入口独立、部署后停止，重启策略与实际状态一致 |
| WEB-11 项目设定与关系图 | 风场切换、新建、复制、字典、批改、角色审核、导入、备份、发布、通知、核验 | Web TC-01、TC-02；损坏不覆盖，替换工作库对其余各库无写，摘要冲突零提交 |
| WEB-12 五类任务及评价任务 | /admin/runtime/tasks 读、启动、停止、核查 | Web TC-03；按源表与实例定位，停止排队项不重放，执行中等待，未决隔离 |
| WEB-13 系统诊断 | /diagnostics、/logs，主机、端口、协议、运行日志 | Web TC-03、TC-05；只读与操作分权，部分失败可查，脱敏可复核 |
| WEB-14 数据治理 | /assets、/quality、/lineage、/audit，资产、质量、血缘、数据审计 | Web TC-06；区分配置与实存、真实 ACK 与持久回读，证据不足不连线 |
| WEB-15 用户与操作审计 | /users、/roles、授权、启停、/audit 查询详情与导出 | Web TC-05；撤权后会话、订阅和文件同时失效，审计不可写时阻止特权动作 |
| WEB-16 全局入口 | /sessions 登录退出、个人资料、偏好、选场、主题、帮助和 AI 示例 | Web TC-05；本地帮助与示例无现场调用，退出清空缓存，不能借偏好提升权限 |

**契约反例。** 对已审核的控制点变更协议地址、量纲或位义，验证审批摘要失配时禁止启用。Commander 请求省略 running、批量项省略受限操作键、停止与出队竞态分别核验无误停、无旁路且无重复执行。逐一提交六类终态和迟到反馈，重复终态必须被拒绝，未知结果不得被反馈改写。跨风场用同一重算请求键，核对 EE 回执不串场。两个复核人以同一现行结果选择不同候选，只允许一次选择成功。Web 审计归档后重启，再写首条核验前驱摘要与序号延续。

**存储故障验收。** 用隔离库完成旧版导入、触发器正反例、空与非空 View、规范摘要重算、独立卷备份及恢复。分别在事务提交前后终止写者，检查告警、试验、评价检查点、命令幂等、审计与文件索引。不允许恢复旧备份引起重复设备写入。共享 Redis 下对页面、分析和录波分别施加配额压力，验证生产键、数据新鲜度和控制周期。归档不可用时核对缺口且控制不等待。证据必须保留输入快照、版本、时间源、实际回读和每个失败分支的恢复结果。
