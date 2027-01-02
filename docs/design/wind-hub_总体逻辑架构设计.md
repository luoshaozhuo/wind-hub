<h1 class="title">wind-hub 总体逻辑架构设计</h1>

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
table td li {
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

## 目录

- 1. 设计定位与系统边界
- 2. 系统架构和角色
- 3. 数据与控制通路
  - 3.1 连续控制和历史责任
  - 3.2 业务时标与交付边界
  - 3.3 控制边界与证据责任
  - 3.4 统一运行记录
  - 3.5 数据通路与失效影响
- 4. 统一配置模型和数据访问
- 5. 通用业务进程生命周期与接口
  - 5.1 分层职责与状态所有权
  - 5.2 Ports & Adapters 适用原则与依赖方向
  - 5.3 Ports & Adapters 目录规范
  - 5.4 公共组件复用与配置边界
  - 5.5 统一接口契约与代码组织
  - 5.6 模块设计书的落实要求
  - 5.7 运行状态、故障隔离与恢复边界
- 6. 共性机制与模块责任
  - 6.1 强制适用矩阵
  - 6.2 时钟、相位与业务截止
  - 6.3 配置代次、快照与执行资源
  - 6.4 实时设备帧与失效传播
  - 6.5 交付责任与背压
  - 6.6 资源与观测口径
- 7. 命名规则
  - 7.1 通用标识符与文件
  - 7.2 函数、类与接口
  - 7.3 字段、常量与计量单位
  - 7.4 测试及契约命名
- 8. 实时系统资源确定性保障方案
  - 8.1 适用性判定与使用指引
  - 8.2 资源预算与责任划分
  - 8.3 内存、数据组织、计算与垃圾回收
  - 8.4 任务调度、队列、通信与故障隔离
  - 8.5 连接生命周期与安全复用
  - 8.6 运行监测与超限处置
  - 8.7 共载下的调度与责任边界

# 1. 设计定位与系统边界

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

系统以唯一现行契约交付。文件、接口、服务、变量和自定义载荷使用业务名称。运行服务禁止按软件代次选择解码、迁移或启动路径。保留外部标准、依赖约束、配置发布身份、不可变任务历史及审计证据。空卷从原生种子原子初始化。非空库先验证结构、约束、完整性、外键和任务绑定，失败保持原件并拒绝启动。恢复使用同一契约下成组核验的副本。

每台设备每周期只采集一次。分组确定设备范围，型号确定协议及点表。采集任务限定组、型号、点集和周期。一个采集任务可关联多个分发任务。

采集任务对授权目标直接提交 Redis 实时设备帧。G1、独立 Modbus 出口及其他实时读者按映射读取。历史经 JetStream 独立投递，Sink 按分发任务投影并写入 Kafka。获准的旁路观测经 `wh.live.batch.{task_id}.{device_id}` 发送，不占用历史确认窗口。

默认部署在独立卷中启动 2.4 任务库和一个统一采集实例。控制写入、独立反馈与并网点响应分别判定，不能以任一项推导其余两项。运行中未决交付按原代际逐条核对，原始记录和围栏保留至正式结算。

设备与组为多对多关系。每个风场按设备实例排除并发采集。一个组按型号选设备，一个型号使用一份完整可读点表，按最快业务需求采集一次。多个分发任务独立选择点组、数据等级、目标和采样周期倍数。可靠和实时出口均从同一有序帧取数。历史重放沿用原任务、时标及列序。

wind-hub 负责工业设备数据采集、分发、存储、控制指令执行、电厂功率控制、运行评价与 Web 管理。Configuration 是运行配置的数据权威；

《Common 接口设计》与各模块正式设计书是跨模块 RPC 与消息的设计权威，`src/contracts/` 仅为后续代码实现位置；

Core 提供协议与基础技术能力。各运行模块独立进程、按统一 OCI 镜像选择角色；Core 和 Contracts 不独立运行。

**部署能力边界（适用范围）**：仅支持单实例运行：每个逻辑 Service ID 在一个受控部署域内同时最多一个运行实例，不承诺跨主机自动故障切换、主备自动选主、双活共同写入或多实例动态扩缩容。

若需跨主机人工迁移，应先通过独立于失联实例的手段确认旧实例已停止或被隔离，完成持久化数据及 Kafka 位点校验后，再由 Deployment 在目标主机重新启动；

不能因 NATS 失联、Consumer Group 为空、进程不可见或本地锁释放推定旧主机已隔离。无法确认隔离则拒绝接管。

<p class="table-caption">表 1-1 系统边界及规范归属</p>

| 对象 | 职责 | 规范来源 |
|---|---|---|
| 总体设计 | 模块边界、依赖方向、数据/控制链、源码与测试归属 | 本文 |
| Common 接口 | `CommonService`、通用消息、字段及错误语义 | 《Common 接口设计》，不以现存 Proto 源码反推设计 |
| 专用业务接口 | 模块专用 RPC、输入输出及业务行为 | 所属模块设计的需求、业务规则与独立推导的专用接口契约 |
| Configuration | SQLite 源表、运行配置装配和配置管理 | Configuration 设计 |
| Core | 工业协议 Client、通信与通用技术能力 | Core 设计 |
| 部署 | Compose、Ubuntu 环境、镜像及工业网络 | 容器化部署设计 |
| 完整联测 | 真实跨模块路径、依赖和证据 | 系统集成与生产验收测试设计第 14 章 |

---

**控制执行与验证边界。** Commander 负责写入和协议应答，业务发起方负责确有必要的状态验证。Collector 提供独立采集，EM 使用实时测量闭环，EE 使用 Storage 历史评价。测试侧可独立核对模型执行，生产控制禁止依赖模型查询。

# 2. 系统架构和角色

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

**现场设备边界。** 现场配置以设备端点、协议参数和点表为准。Collector 与 Commander 以各自的会话直连，现场要核实设备支持的连接数及并发语义。

EM 直接经 Commander 调节，DCEMS 通过 G1 接入，两者按控制权互斥。设备仿真仅在联调环境部署。换用 G2 时只切换端点及对应点表，严禁引入第二条业务写入通道。

两场共用现场源模型。调试时由 Data Generator 经 G2 代替现场装置，Collector 将实时快照写入 Redis，将可靠帧发布至 JetStream。DCEMS 经 G1 的 Modbus 读取，EM 读取同源实时分发。控制经 Commander 返回设备。执行截止覆盖安装，控制证据完整性独立裁决，禁止以直接注入业务目标代替现场链路。

**控制权归属**

控制权按场景独占。DCEMS 经同一 G1 读写，EM 读取三机与共用并网点。跨主机调用绑定场站、运行实例和授权身份。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
COL["Collector"]
EM["EnergyManager"]
EE["EnergyEvaluator"]
    U["运维 / CLI"] --> CF["Configuration"]
    CF -.->|"类型化运行配置查询"| COL
    CF -.->|"类型化运行配置查询"| EM
    CF -.->|"评价规则与绑定"| EE
    W["Web Server"] -->|"发布工作库"| CF
    W -->|"授权试验"| EM
    W -->|"查询、删除与重算"| EE
    U -->|"Common 查询 / 配置生效"| EM
```

<p class="figure-caption">图 2-1 系统组成与依赖 · 配置与业务入口</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    subgraph B["业务模块集合"]
        COL["Collector"]
        SINK["Sink"]
        ST["Storage"]
        EM["EnergyManager"]
        EE["EnergyEvaluator"]
        CMD["Commander"]
        GW["Industrial Gateway"]
        DG["Data Generator"]
    end
    CT["Contracts：公共与专用契约"] -.-> COL
    CT -.-> EM
    CORE["Core：工业协议和基础能力"] -.-> COL
    CORE -.-> CMD
```

<p class="figure-caption">图 2-2 系统组成与依赖 · 模块集合与公共依赖</p>

<p class="table-caption">表 2-1 模块职责与边界</p>

| 模块 | 核心职责 | 不承担 |
|---|---|---|
| Configuration | 唯一正式运行配置源、受控 CRUD、类型化运行配置 | 业务控制与业务容器启停 |
| CLI | 配置维护、业务容器启停与服务管理 | 直接修改业务内部状态、管理 Configuration 容器 |
| Collector | 工业协议采样、质量标记、Redis 直写、JetStream 可靠发布 | 现场控制决策、TDengine 直接写入 |
| Sink | 按采集任务订阅并独立交付 Kafka，独立 Modbus Server 读取 Redis | 将 Kafka ACK 解释为 Storage 持久化 |
| Storage | Kafka 消费、TDengine 宽表持久化、查询与导出 | 使用当前点表重解释历史数据 |
| **Web Server** | 会话、项目、部署、监控、告警故障、录波、运营分析、治理与审计 | 替代运行配置权威、持有控制权、直接写现场 |
| **EnergyEvaluator** | 单实例、可选。连续评价、试验评分、复算、考核与追溯证据 | 下发指令、改动控制参数、替代调度结算 |
| **EnergyManager** | AGC/AVC/PFR/INR/PVR 控制目标、设备状态与能力、功率分配、控制周期及结果关联 | 自行执行工业协议写入、替代 Commander 的 Fencing/幂等 |
| Commander | 指令准入、幂等、Fencing、整批执行摘要、路由及执行结果 | 把受理视为设备物理响应成功 |
| Industrial Gateway | 现场协议 Server 与变量空间、G1/G2 工业网络桥接 | 代替 Commander 做控制授权决策 |
| Data Generator | 风光储模型及仿真激励、反馈 | 绕过采集链伪造业务数据 |
| Core / Contracts | 可复用协议能力 / 跨模块消息契约 | 独立容器、业务持久化或业务流程编排 |

外部系统包括真实 PLC/设备、DCEMS、Redis、NATS/JetStream、Kafka、TDengine 和 Docker/工业网络。EnergyManager 与 DCEMS 可以分别产生控制需求，但均必须经过受控下发路径，不直接写入现场执行通道。

---

# 3. 数据与控制通路

**适用模块。** Collector、Core、Contracts、Industrial Gateway、Sink、Storage、EnergyManager、EnergyEvaluator、Commander、Web Server、Data Generator。

控制链使用现有计划槽、设备和通道核对分配及受理，协议回执与现场执行单独核对。历史链按出口确认责任转移，评价链按实际样本和事件观察窗判定。各链路独立验收。

**标准场站的调度与控制边界。** 标准交付应尽量减少现场配置。两种场景均覆盖工业调度输入、软件设定、故障恢复、真实性及性能要求。下列通路同时约束配置、实现、发行与验收。

<p class="table-caption">表 3-1 数据与控制通路</p>

| 场景 | 上游与控制目标 | 下游控制及独立反馈 |
|---|---|---|
| 第三方 DCEMS | 设备 → Collector → Redis → G1 → DCEMS。DCEMS 作为 Modbus TCP 客户端读取全部已配置输入 | DCEMS 写 G1 → Commander → 被控设备。实测状态经重新采集返回 G1 |
| 自研 EM | EM 从 Redis 读取采集帧并按冻结映射换算。软件设定与内部计算按模式独立选择 | EM → Commander → 被控设备。实测状态经重新采集返回 Redis |
| 其他第三方 EMS | 按其协议角色与 G1 能力建立独立映射，逐型号验证读写方向 | 沿用 Commander 授权、幂等、围栏和未知结果处理 |

联调时由 Data Generator 与 G2 同时提供上游装置和受控设备。现场替换为相应真实设备，控制系统不直接读取模拟器内部变量。

两条业务链保留 Kafka、Storage 和 EE 旁路。DCEMS 默认交付不引入厂商专用 Redis 编码，不依赖厂商 Web API 下发外部目标。对同一设备、通道和时段只授予一个有效控制来源。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    DG["Data Generator"] --> R2["Redis 仿真区"] --> G2["源 G2 / 协议采集入口"]
    G2 --> COL["Collector"]
    COL --> N["JetStream"]
    N --> SI["Sink"]
    COL --> R["Redis"]
    R --> G1["Gateway G1"]
    SI --> K["Kafka"]
    K --> ST["Storage"] --> TD["TDengine"]
```

<p class="figure-caption">图 3-1 数据、控制与观测通路 · 采集、三路分发与历史归档</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
G2["源 G2 /<br/>协议采集入口"]
R["Redis"]
G1["Gateway G1"]
WEB["Web Server"]
    R -.->|"互锁与反馈"| CM
    WEB -->|"授权操作"| CM
    G1 --> DC["DCEMS"]
    R --> EM["Energy<br/>Manager"]
    CFG["Configuration"] -.-> EM
    DC -->|"工业协议控<br/>制需求"| G1
    G1 -->|"受控指令入口"| CM["Commander"]
    EM -->|"gRPC 指令"| CM
    CM -->|"仿真执行"| G2
    CM -->|"现场设备驱动"| PLC["PLC / 设备"]
```

<p class="figure-caption">图 3-2 数据、控制与观测通路 · 控制、互锁与设备执行</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
R["Redis"]
ST["Storage"]
EM["EnergyManager"]
CM["Commander"]
    ST -->|"按时间范围读取业务测量"| EE["EnergyEvaluator"]
    EM -.->|"只读控制观测"| EE
    EE -->|"结果与证据"| WEB["Web Server"]
    R -.->|"实时只读"| WEB
    EM -.->|"输入、计算和输出"| ST
    CM -.->|"实际发送和反馈"| ST
    ST -.->|"历史与缺口"| WEB
```

<p class="figure-caption">图 3-3 数据、控制与观测通路 · 观测、评价与查询</p>

<p class="table-caption">表 3-2 业务通路与可观察完成条件</p>

| 通路 | 关键路径 | 完成证据 |
|---|---|---|
| 实时数据 | 设备/G2 → Collector → Redis | 独立读取实际值、源时间与质量 |
| DCEMS 数据输入 | 共用采集链 → Redis → G1 → DCEMS | DCEMS 真实工业协议读取 |
| 可靠历史 | 共用采集链 → JetStream → Sink → Kafka → Storage → TDengine | Storage RPC／SQL 读回持久数据 |
| DCEMS 控制 | DCEMS → G1 → Commander → G2 或现场设备 | 请求状态、执行结果、设备反馈分别验证 |
| 在线评价 | Sink → Kafka → Storage → EE | 按实测时标核对完整性，缺证不判达标 |
| **EnergyManager 控制** | Redis 设备状态 + Configuration 配置 + 上位控制目标 → EnergyManager → Commander → G2 或现场设备 | 控制周期、逐机设定值、请求执行状态及后续测量反馈 |

**在线评价与历史补算。** EE 统一通过 Storage.QuerySamples 获取指定时间范围的业务测量。分发关系用于确认设备和点表。

EE 不订阅 Kafka，不配置采样周期。在线与历史均检查实际间隔稳定性、质量和窗口覆盖。Storage 不可用时保留进度并等待补查。

Redis 最新值不能证明连续覆盖。控制归属按同版本控制归档核实，缺证时明确不可复算范围。

**主动试验。** Web Server 将经授权的请求交给 EM。EM 独占试验执行、控制权核验、边界检查、中止和恢复，执行仍经过 Commander。EE 只评估输入、观察结果和比较参数。EE 失联不得阻塞生产周期。EM 独立检查工况与控制边界，所需输入不足时不准进入下一轮。浏览器退出不承担任何现场恢复职责。

**状态不得混淆：** NATS/Kafka ACK不等于最终持久化；Commander 受理不等于执行成功不等于设备实际功率达到目标；配置提交不等于配置生效。EnergyManager 订阅数据须关联完整设备状态、周期中间量、逐机设定值及 Commander 请求结果。

## 3.1 连续控制和历史责任

**适用模块。** Collector、Core、Contracts、Industrial Gateway、Sink、Storage、EnergyManager、EnergyEvaluator、Commander、Web Server、Data Generator。

**采集双通道。** Collector 从同一采集帧独立提交 Redis 最新快照和 JetStream 可靠 FIFO。G1、EM、Web Server 与独立 Modbus 出口只读授权采集帧。Redis 写入不依赖 Sink。可靠发送默认每秒启动一轮，缓存默认 15 分钟，配额、发送、确认和故障恢复相互隔离。15 分钟是可配置容量估算基准，满额拒收单列告警，所有已受理数据须守恒。Collector 按目标建立持久连接池，按设备稳定分配，默认比例 0.5。Configuration 分别验证物理采集源写权和各分发视图读权。EM、Commander 安全联锁按实际设备和列编译获准视图，缺失或歧义时拒绝启用。重试不得让同源后帧越过未确认前帧。受控停机期间，持有未决数据的进程须保持排空能力。

**连续控制和历史责任。** EM 维护最新候选，Commander 按授权与设备顺序接纳、派发并产生追溯时标，Core 按互操作约定关联真实协议应答。

业务状态由发起模块核验。绝对设定可覆盖未发旧目标。离散、增量、脉冲及保护操作不适用。历史 UNKNOWN 与后续控制资格分开判定，未证明隔离时不自动解锁。

普通历史停拉后限时排空，未确认消息由原 Durable 按保留策略重投。强制重启允许损失在途普通历史，须独立核算缺口，不放宽正常运行、控制或必要审计要求。

**周期控制分工。** EM 根据 Collector 的有效采样判断通信可用性，按控制权和设备约束分配。静态绑定随配置准备，运行期每批携带预期修订。Commander 对实际受理和写入负责。普通目标刷新下槽生效，安全撤权和快动作优先，禁止以旧在线状态掩盖已知失效。

**时效责任。** 每个采集任务按协议配置选择周期读取、监听或订阅。可靠发布策略不得改变现场协议行为。Redis 断链不阻塞采集和可靠发布，JetStream 故障不阻塞实时更新。Gateway 或 Web 重读不得重置有效期，控制末端复核独立反馈。

## 3.2 业务时标与交付边界

**适用模块。** Collector、Core、Contracts、Industrial Gateway、Sink、Storage、EnergyManager、EnergyEvaluator、Commander、Web Server、Data Generator。

采集时刻和质量随原始数据传递。其余业务时标进入 `wh.records` 对应任务的有序载荷。控制证据、授权审计和试验样本保持各自的身份及确认条件。运行记录关闭、超时或丢失均不得改变控制结果。

历史交付以不可变的 `delivery_id` 解释设备索引、采样语义及物理列。启动前编译配置，后台验证新增定义并原子换代。在途批次持有原代引用。实时缓存、可靠历史和运行记录分别限制内存、并发及在途等待。

每次实际下游调用、控制周期、批量命令请求、模型步、完整评价和 Web 业务操作各形成一条可选记录。子项只存必要的定长字段或有界数组。内部阶段、设备、轴和测点不独立计条。

## 3.3 控制边界与证据责任

**适用模块。** EnergyManager、Commander、Industrial Gateway、Collector、Data Generator、EnergyEvaluator、Core。

Commander 执行现场控制，Industrial Gateway 转换协议和转发，Collector 采集、标记质量并按交付契约发布，Data Generator 仅提供调试和验收用模拟设备。

四者均不维护本地业务历史，Commander 和模拟源可提交可选运行记录。业务证据由测试端按请求身份、设备、控制轴和实际时标独立关联。运行日志、故障计数与健康状态只服务于当前运行。

EM 生产控制周期为 200 ms，最高控制频率为 5 Hz。外部 DCEMS 自主发令，按实际有效写请求核对 G1、Commander 和 G2，不按 EM 计划计槽。采集支持 5 Hz 和 10 Hz，与控制独立调度；10 Hz 采集不增加控制槽。实时输入有效期为 500 ms。场景 B 由 EM 直接调用 Commander。现场发帧期限、协议应答和模拟器安装期限独立判定。协议未携带绝对时间时，不推造上游时间戳，不延长现有期限。断线只重建连接，不重发未知或过期控制。

Commander 不维护事件流、发件箱和业务历史，DG 不承担控制历史归档、恢复或全步可靠交付。按计划分母逐条区分未发帧、无协议确认、未接收、待安装、输出被覆盖、更新后未采到、窗外反馈和其他异常。

连续有功、无功绝对设定按设备和控制轴评价。保留全量计划、受理、协议写、执行和独立回读的差集。逐笔同值命中只用于诊断，按系统验收设计的时间窗与样本独占规则计算，不以覆盖后的同值证明执行。

模式、使能、复位、脉冲和要求逐次确认的设备按动作逐条核对状态或事件。独立反馈必须来自有效设定值测点，不能使用写寄存器回显。执行证据不足单列，禁止推定成功。

被覆盖不算命中，也不得直接推定现场执行失败。外部测试端记录协议帧、短期查询和独立样本，不能用写入回显替代。

## 3.4 统一运行记录

**适用模块。** Configuration、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Core、Contracts。

<p class="table-caption">表 3-3 统一运行记录</p>

| Input | Output |
|---|---|
| 模块只读数据及配置快照 | 可选的二进制运行记录 |

原始采集、安全保护和业务交付独立。记录默认关闭，任何异常仅影响记录自身。

### 3.4.1 记录契约和恢复

**适用模块。** Configuration、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Core、Contracts。

业务进程只提交不可变快照。Core 后台线程运行独立事件循环，向 JetStream 批量发布。Sink 独立转发到 Kafka，Storage 按模块建表并解码查询。Collector 保留原始数据链路，Gateway 和 Storage 不生成运行记录。时标随业务记录交付。

<p class="table-caption">表 3-4 统一运行记录</p>

| 顺序 | 字段 | 类型及约束 |
|---|---|---|
| 1 | `start_time` | TIMESTAMP，UTC 微秒 |
| 2 | `record_id` | BIGINT，复合主键第二列，重试不变 |
| 3–5 | `module_id`、`task_id`、`schema_id` | SMALLINT、INT、INT |
| 6 | `config_id` | BIGINT，引用不可变实例映射 |
| 7 | `finish_time` | TIMESTAMP，UTC 微秒 |
| 8 | payload | VARBINARY(60000)，两端校验 |

头部按小端顺序编码，批内按长度分帧。字段按布局排列，B、i、I、q、d 分别表示无符号八位、有符号和无符号三十二位、有符号六十四位、双精度。

数组按行展开，按维度上限限制长度，空值位图与数值分开，稀疏对象按设备位置标识。不得降精度或重复发送名称。设备调整只改变配置身份，字段调整改变布局。

跨进程按计算身份、设备位置、轴及请求顺序关联，协议侧仅按实际事务和时间推断并标明置信度。系统时钟与单调耗时分别保存。

默认保留 600 秒，单批至多 128 条、256 KiB，在途最多两批，不主动等待凑批。任务显式限定条数和字节数，先到为准。溢出淘汰最旧等待项，过龄和无效项分别计数，代理异常限时退避。停机有界排空，未确认项原子替换保存，恢复按原身份重送有效记录。损坏、不可写和后台异常告警，断电允许丢失。禁止将交接文件作为控制输入。

主线程只交接数值、字节串和由它们构成的不可变元组。编码协程与两个发送协程共用后台事件循环。快照、编码中、待发、在途共用条数和内存预算，快照按布局最大元素数保守预留，编码完成改按实际长度加对象开销计费。编码失败仅计数。两个发送协程均退避时，编码协程继续压紧等待队列。停机按原身份在后台编码剩余快照，业务线程只做有界等待。

## 3.5 数据通路与失效影响

**适用模块。** Collector、Core、Contracts、Industrial Gateway、Sink、Storage、EnergyManager、EnergyEvaluator、Commander、Web Server、Data Generator。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
A["Collector 采集帧"] --> B["Sink 分发"]
 A --> C["Redis 实时输入"]
 B --> D["Kafka 历史"]
 D --> E["Storage"]
 C --> F["EnergyManager"]
 F --> G["Commander"]
 G --> H["工业协议设备"]
 E --> I["EnergyEvaluator 历史核查"]
```

<p class="figure-caption">图 3-4 数据通路与失效影响</p>

<p class="table-caption">表 3-5 数据通路与失效影响</p>

| 数据 | 责任边界 | 异常时必须检查 |
| --- | --- | --- |
| 实时测量 | 采集、分发、控制读取 | 到期拒用，禁止填零或延长有效期 |
| 业务历史 | 按分发目标确认并按位点落库 | 不得把入队当成持久化，不得以停源排空证明稳态 |
| 可选运行记录 | 生产开关与落库开关独立 | 有界丢弃并计数，不承担控制保护 |
| 控制安全状态 | Commander 保护请求身份与未结写入 | 未知不自动重发，未收束不解除隔离 |
| 运行日志 | 模块报告运行故障 | 日志不能作为命令生效凭据 |

图示场景 B 的主要通路。场景 A 的控制入口为 DCEMS 经 G1 到 Commander。诊断消息与可选运行记录独立于控制返回路径。

---

# 4. 统一配置模型和数据访问

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    DB[("SQLite：meta / pt / dev / inst / serv / task")] --> CF["Configuration"]
    CF -->|"一次一致性查询"| CFG["类型化 RuntimeConfig"]
    CFG --> COL["Collector / Sink / Storage / Gateway / Commander / DG"]
    CFG --> EM["EnergyManager"]
    CFG --> EE["EnergyEvaluator"]
    CLI["CLI / Web Server"] -->|"受控整库发布"| CF
    CLI -->|"Common.ReloadConfig"| SVC["目标业务 Service"]
    SVC -->|"重新查询"| CF
```

<p class="figure-caption">图 4-1 配置持久权威与运行态生效</p>

<p class="table-caption">表 4-1 配置主题及约束</p>

| 主题 | 主要对象 | 不变量 |
|---|---|---|
| `meta_`、`pt_` | 协议、数据类型、单位、点表及业务映射 | 原始点与业务点的确定性映射 |
| `dev_`、`inst_` | Farm、设备型号、实例、目标端点 | 身份及跨 Farm 引用可校验 |
| `serv_`、`task_` | 服务及任务参数、启用状态 | 期望 enabled 与实际 READY 分离 |
| RuntimeConfig | 每服务一次查询得到的配置闭包 | 单次事务一致、内容摘要稳定、类型化 |
| Web 工作库 | 镜像内置只读原始库，独立卷存工作副本 | 本地草稿与备份不参与线上配置授权。发布后由 Configuration 返回正式摘要 |
| 评价与试验 | 依据、规则、对象、测点、试验方案和运行依赖 | 评价结果与范围操作归 EE，试验执行事实归 EM，审计与发布回执归 Web Server |
| EnergyManager 配置 | 电厂控制模式、设备能力参数、Commander/Redis 依赖、周期参数 | 配置由统一权威提供，不在模块内部建立第二持久源 |

Web Server 是独立引导的管理入口，复用 Deployment，与 CLI 平级。基础配置编辑、初始化部署及本机诊断可先于 Configuration 开始。

其工作库文件摘要与正式业务 View 摘要分栏记录。整库发布、通知 Reload、读取各实例生效记录分步确认。Web Server 不作为 Configuration 下发的业务任务，也不通过 Common 暴露浏览器接口。

业务服务以 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 引导；自身持有最后成功生效的内存配置。

Configuration 不主动管理业务进程，不将 SQLite 直接暴露给业务模块。`config_hash` 是全部正式业务 View 数据的全局 Hash；

任一业务 View 改变均可能导致所有未 Reload 模块的 Hash 与权威值不一致。配置更新不自动表示业务资源已经切换。

<p class="table-caption">表 4-2 Configuration 服务寻址约束</p>

| 项目 | 统一规则 |
|---|---|
| 固定 hostname | `configuration`；每个独立部署的管理网络内唯一 |
| 客户端地址 | `CONFIGURATION_ENDPOINT=configuration:50051`；端口默认 50051，若部署调整端口则服务与所有客户端统一调整，hostname 不变 |
| 网络责任 | 部署环境提供名称解析与可达性；容器通过共享管理网络 DNS 名称或别名，非容器通过受控名称解析；禁止硬编码配置服务 IP |
| 启动与 Reload | 均通过上述逻辑地址建立或复用 gRPC Channel，获取权威配置；连接失效时按有界超时及退避重新解析并重连，不缓存固定 IP 作为备用地址 |
| 失败处理 | 冷启动未取得有效配置不得 READY，按生命周期等待重试；Reload 失败保留最后成功生效的配置及 Hash，不报告应用成功 |
| 配置边界 | 引导地址在配置查询之前可用，不依赖待查询的 SQLite View；本规则不限制现场设备工业协议地址 |

**数据所有权与可用性。** Web Server 采用模块化单体。交互请求、常驻监控和批处理共享授权与领域接口。分析在限额进程池执行，子进程只收不可变输入，无现场凭据。

页面关闭不停止告警与录波，Web 停机不停止 EE、EM 或 Commander。Web 通过独立只读账号读取 Collector 的 Redis 采集帧，历史只经 Storage 查询。

禁止抢占 Sink 消费游标、从缓存反写生产或使控制周期等待页面、分析和历史归档。

<p class="table-caption">表 4-3 持久对象与唯一写入方</p>

| 物理边界 | 写入方与持久事实 | 读取及恢复依据 |
|---|---|---|
| Configuration DB | Configuration 接收整库，校验正式规则、角色、设备、逻辑资源和任务 | 权威 View 快照，业务方只读类型化闭包 |
| Original DB、Working DB | 镜像构建生成只读原件，Web Project 独占工作副本 | 仅首次缺失复制，损坏隔离。新建追加，复制重映射，上传只换工作副本 |
| Web Management DB | Web 保存身份、授权、会话、偏好、工作区、部署发布、审计与操作回执 | 恢复撤销会话，核查实际部署与各实例加载状态 |
| Web Business DB | Web 保存事件、确认、状态区间、统计、质量、录波索引与分析任务 | 恢复开放事件，按真实覆盖补算，保留原规则及缺口 |
| EE Results DB | EE 保存单表评价结果、历史操作、未决窗口和分区检查点 | 结果和进度同事务，重放去重，缺 Storage 仍能读摘要 |
| EM Runtime DB、Commander DB | EM 保存试验与控制决策，Commander 单独保存请求、执行与幂等事实 | 仅经各自接口对账。失去执行证明时禁止自动重发 |
| TDengine | Storage 写历史测点与控制过程 | 按原始时标、配置和实际覆盖查询，归档失败单列缺口 |
| 业务文件卷 | 生成方独占录波、分析及导出文件 | 临时写入、同步、原子改名后登记摘要，缺文件返回证据缺失 |
| Redis | Collector 写实时区，Web 写自身缓存区 | 分区授权、限量过期。缓存失效重建，实时源失效按控制安全条件退出 |

**物理资源和依赖。** 按实例、逻辑资源、消费者授权三层解析连接。Redis 实例可共享，逻辑库共用内存、淘汰策略和故障域。

控制输入与缓存共实例时必须限制缓存写入总量和速率、预留实时峰值、禁止淘汰生产键，无法保障即独立部署。不同库仍用不同前缀及独立 ACL，禁全库清理。

Kafka 区分 Topic 与消费组，NATS 区分账号、Subject、Stream 和消费者，TDengine 区分库和表。

名称按模块既定规则生成，依赖引用不传递写权限。EM 与 Web 引用同一实时目标，校对实例、库、前缀、映射和配置摘要，错配拒绝使用。

**恢复协议。** 每个 SQLite 文件独占卷内路径，所有者在独占迁移锁内校验应用标识和版本，启用外键、忙等待上限与本地 WAL。

仅全新卷可创建空库，已有卷缺文件或版本超前进入只读诊断。升级前用在线备份接口生成一致副本，记录版本、摘要、实例、配置、文件清单和水位。

隔离副本顺序迁移，核对外键、完整性、行数、唯一约束和抽样回读，停写排空后切换，失败保留原卷。恢复先隔离外部写，核实备份水位以后未决副作用，再恢复消费；

不得跨库回滚现场。跨库关联固定项目、风场、对象、配置摘要与源事件标识，保留当时名称单位，禁止跨库外键、级联删除及分布式事务。跨库操作先持久化意图，再按幂等键查证补记，未决可见。

**容量与验收。** 运行卷必须声明字节配额、保留天数、备份周期和恢复目标。默认每日备份、保留七份，使用率 80% 告警、90% 暂停新增大文件并触发分批清理。

按完成时间先删过期且无引用的结果，保护未结、未决、冻结、复核与审计保全数据。空间不足不得提前删证据。关键写无法落盘时拒绝相关新操作，保留安全退出能力。

以工作库替换、缓存耗尽、归档断开、恢复旧快照及进程重启验证各独立库摘要、控制周期、未决记录和权限隔离。

---

# 5. 通用业务进程生命周期与接口

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant O as Docker / CLI
    participant S as Business Service
    participant C as Configuration
    O->>S: 进程启动
    S->>S: 通过 configuration<br/>hostname 建立或恢<br/>复连接
    S->>C: GetServiceRuntimeConfig
    C-->>S: 类型化配置、全局<br/>config_hash
    S->>S: 校验及初始化
    O->>S: Common.GetServiceStatus
    S-->>O: STARTING / READY /<br/>DEGRADED /<br/>DISABLED / FAILED<br/>/ STOPPING
    O->>C: RestoreDatabase
    C-->>O: 业务配置 View<br/>已提交并更新全局<br/>Hash
    O->>S: Common.ReloadConfig
    S->>S: 复用有效连接或重新<br/>解析 hostname<br/>并重连
    S->>C: GetServiceRuntimeConfig
    C-->>S: 最新完整配置
    S-->>O: APPLIED /<br/>UNCHANGED /<br/>FAILED /<br/>RESTART_REQUIRED
    O->>S: Common.GetConfig
    S-->>O: 当前实际生效配置
```

<p class="figure-caption">图 5-1 服务启动、配置提交与实际生效</p>

等待配置属于内部启动阶段，对外映射 `RUNTIME_STARTING`。配置提交、Reload 结果、Docker Running、Common READY 与业务执行完成是不同事实。无法安全热切换时返回 `RESTART_REQUIRED`；失败保留旧生效配置，不自动重启。无可用配置时不得报告 READY。

**切换与退出。** Configuration 和 Deployment 先冻结变更并校验新配置，Collector 停止旧代新准入，旧 FIFO、在途请求、JetStream 待确认消息与 Sink 未决交付逐项对账。未清零时保留原流、消费者及凭据，禁止重建同名消费者或切换解释规则。旧写者撤权后才启用新写者。回退重走同一流程，禁止同键双写、删除历史任务或复活已退役定义。

## 5.1 分层职责与状态所有权

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

**控制与恢复约束。** Commander 统一使用现场协议客户端。G1 接收外部调度，G2 以 PLC 协议接收受控写，只有模拟设备内部与 DG 交互。逐笔诊断在同地址新写前关闭前次观察。连续跟踪独立计时，同值刷新不重置异常计时。旧命令不得跨代重放。

配置服务和评价服务共用随软件包发布的纯函数模块 `evaluation_rules.py`，统一核验依据有效期、目标范围、采样关系和计量要求。两端传入本地不可变字段。Contracts 仅做条件树结构检查和字段解码。共享模块不连接数据库、不依赖任何运行服务，不增加进程。实际计算、计价和复核仍属于评价服务。

以状态所有者和业务决策确定层次。配置编辑与服务端共用配置规则，进程缓存不提供跨重启保证。契约库仅定义传输和结构约束，计量与结算归评价领域。部署共享库不依赖 CLI，区分本机协调与跨管理机排他。JetStream 按消息确认，Kafka 按分区连续前缀提交。技术层不得替代领域决定审批、授权、价格、状态或重试。

<p class="table-caption">表 5-1 模块内职责</p>

| 层次 | 职责 | 禁止行为 |
|---|---|---|
| Domain | 领域对象、规则、不变量 | 直接调用网络、数据库及 RPC |
| Application | 用例、任务编排、配置安全切换 | 依赖具体外部适配器实现 |
| Infrastructure | RPC、协议、消息与持久化 Adapter | 反向定义业务授权与算法规则 |
| Bootstrap | 依赖装配、服务启动与退出 | 承载业务决策 |

## 5.2 Ports & Adapters 适用原则与依赖方向

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

按业务规则、外部依赖和状态所有权确定架构。Configuration Service、Commander、Sink Service、Storage Service、Industrial Gateway、EnergyManager、EnergyEvaluator 按端口与适配器组织。

Collector、Data Generator 和 Deployment 按同一方向裁剪。Deployment 是共享库，CLI 与 Web Server 调用同一公共接口，不启动额外进程。

Web Server 在模块化单体内按能力划分领域、用例与适配器。Core 按公共能力组织，Contracts 维护传输契约，CLI 使用命令模式，Web App 按 Vue 功能组件组织。

业务对象不得持有生成的消息或从通用配置包装中取回协议分支。消息与本地模型的转换在适配器完成。配置工作库读写复用 Configuration 公开的离线接口，服务未启动时也应可用。业务进程间的操作必须走正式契约。跨模块调用不得依赖私有实现。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    IN["Infrastructure / Inbound Adapter"] --> UC["Application / Use Cases"]
    UC --> DO["Domain / Entities & Services"]
    UC --> PO["Application / Ports"]
    OUT["Infrastructure / Outbound Adapter"] -.->|"implements"| PO
    BO["Bootstrap"] -.->|"wires"| IN
    BO -.->|"wires"| OUT
```

<p class="figure-caption">图 5-2 Ports & Adapters 依赖方向</p>

适用于明确采用该架构的业务模块（包括 EnergyManager）；Core、Contracts、CLI 和工具脚本不因本图强制采用相同结构。只建立实际需要的目录，不制造空抽象。

## 5.3 Ports & Adapters 目录规范

**适用模块。** Configuration、Commander、Sink、Storage、Industrial Gateway、EnergyManager、EnergyEvaluator；Collector、Data Generator、Deployment 按第 5.2 节裁剪。

采用 Port–Adapter 的模块以《软件设计模板.md》第 2.3 节为标准目录及裁剪依据，本章只负责架构适用范围和依赖方向。模块开发视图给出实际目录与源码责任，不制造空目录、兼容层或第二套目录规范。Core、CLI、Contracts 等不强制采用该架构。

## 5.4 公共组件复用与配置边界

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

<p class="table-caption">表 5-2 公共能力归属</p>

| 公共能力 | 责任归属 | 模块责任 |
|---|---|---|
| 工业协议与通用技术 | `src/core/` | 通过明确的协议/技术适配调用 |
| RPC 和消息类型 | `src/contracts/` | 实现接口、映射业务对象 |
| 配置持久化和装配 | Configuration | 校验、读取、应用最后生效配置 |
| 控制安全、功率算法及业务状态 | 对应业务模块 | 不上移为无业务语义的公共代码 |

## 5.5 统一接口契约与代码组织

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

<p class="table-caption">表 5-3 接口规范和实现责任</p>

| 对象 | 唯一规范位置 | 模块中允许定义的内容 |
|---|---|---|
| Common RPC 及公共消息 | 《Common 接口设计》 | 各公共响应字段的真实数据来源、取值规则及诊断范围 |
| 模块专用 RPC | 模块正式设计书 | 依据需求独立推导的专用输入输出、状态机、业务错误和副作用 |
| Protobuf 生成物 | `src/contracts/` | 通过统一生成的消息、Stub 和 Servicer 实现接口 |
| 构建与验收 | Contracts 测试及各模块测试 | 契约编译/编号一致性、真实返回值和业务状态验证 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    CO["Common 接口设计"] --> CP["src/contracts/common.proto"]
    MO["模块设计"] --> MP["src/contracts/<module>.proto"]
    CP -->|"import contracts/common.proto"| MP
    CP --> GEN["统一 Protobuf 生成"]
    MP --> GEN
    GEN --> SRC["src/contracts/ 生成代码"]
    SRC --> IMPL["各模块 gRPC Adapter"]
```

<p class="figure-caption">图 5-3 公共与专用接口单一权威及生成关系</p>

`common.proto` 不反向导入任何业务 Proto。模块专用 Proto 通过 `import "contracts/common.proto";` 引用 `windhub.common` 类型。Protobuf 源码及自动生成代码均归属 `src/contracts/`，不得在业务模块复制、重定义或手工修改生成物。**正式设计先于源码**：接口必要性、消息字段、类型与业务语义必须由总体架构、Common、Configuration 和模块业务需求推导；现有 `.proto` 只能用于实施差异分析，不能作为设计正确性的依据。调整接口设计应记录后续需同步的调用方、测试和生成结果，不因实现复杂度削减设计契约。

通用接口以《Common 接口设计》为权威，共九项 RPC：GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose、GetConfig、ReloadConfig、Watch。

业务模块实现适用接口；配置加载结果不代替 Configuration 数据权威。配置变更入口由具有权限的管理方调用，不向业务端开放配置 CRUD。

**身份和职责。** Configuration 从采集任务取所属采集服务、设备组、型号和点表快照。采集任务标识在配置域内唯一，语义变更新建任务。下游按授权预装任务和设备集合。分发任务只引用来源任务，采集服务和设备组由来源派生。历史目录保留冻结的分发标识、设备序列、列和单位，严禁用当前配置重解释。不同配置域必须隔离 Redis 命名空间和消息账户。

## 5.6 模块设计书的落实要求

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

模块规定业务能力、专用 RPC 和 Common 返回值来源。工业数据和控制交互按数据流、用例、应用端口、适配器逐层关联。验收映射见《系统集成与生产验收测试设计》第 6 章。

各模块按第 8 章逐条判定实时性和共享资源约束，并在相关技术专题中列明适用路径、预算、超限处置及验证依据。

---

## 5.7 运行状态、故障隔离与恢复边界

**适用模块。** Configuration、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Core、Deployment、CLI。

运行意图、进程存活、业务就绪和数据完整性分别判定。以下为行为分类，沿用现行状态接口，不新增平行状态枚举。故障优先隔离到设备、任务或物理目标。安全联锁和停机请求优先于重连、回放及配置切换。

冷启动先验证配置、授权、唯一持有者与关键依赖。具备当前业务能力即可就绪，历史未排空不阻止新任务。运行中依赖失效进入局部降级，限流和退避不得拖慢健康路径。探测成功后先用新数据核实业务恢复，再限速清理积压。反复失联即暂停回放。停止时先停止接纳，按共同截止时间收束在途操作，释放资源。强杀不得假定退出钩子执行。

- 实时遥测只保留新鲜的最新值。失效数据必须可辨，禁止重启后恢复成有效控制输入。
- 普通历史按 Delivery 独立结算。入队不解除来源责任。选中数据在同代 Kafka 主题的 Broker 明确确认后即完成交付。逐条异步发送普通 JetStream ACK，不等待服务端回执，发送失败计数后释放本地记录。已验证的零匹配直接确认，非法输入须完整持久交付 DLQ 后确认。超限、超龄、依赖异常和未决写均不得冒充过滤成功。 Storage 在实际落库后推进连续位点。
- 控制命令、联锁、执行证据、专用诊断归档、配置事务及审计保留各自严格规则。未知副作用先核实，禁止从历史回放触发写设备。已持久化的 Kafka 记录仍须按原契约完整处理。
- 通用库只提供资源、截止时间与诊断能力。模块按自身责任决定缓存与恢复，禁止全系统复制退出文件机制。

**替换原则。** 同步替换生产调用、配置源、运行视图、生成物、部署默认值、运维入口、测试与判据。只保留一套现行实现，不设置模式开关、旧格式读取、隐式迁移或别名。已有历史任务、现场协议标识、数据解释所需身份和未决证据必须保留。旧审计结论不得按新设计回写。

# 6. 共性机制与模块责任

## 6.1 强制适用矩阵

服务集合包括 Configuration、DG、Gateway、Collector、Commander、Sink、Storage、EM、EE 和 Web Server。实时组包括 DG、Gateway、Collector、Commander 和 EM。下表按业务路径生效，条件列仅在所列功能启用时生效。未列出的模块不承担该行责任。Core 与 Common 提供实现和契约，不作为独立进程。

<p class="table-caption">表 6-1 共性机制、执行主体与边界</p>

| 目的与依据 | 强制模块 | 条件适用 | 不适用或可选项 |
|---|---|---|---|
| 依赖单向化 5.2 | Configuration、Commander、Gateway、Sink、Storage、EM、EE | DG、Collector、Deployment 按端口裁剪，Web Server 按业务能力分层 | CLI 命令、Web App 组件、Core 与契约库各自组织 |
| 异步任务收敛 5.7、8.4 | 服务集合 | CLI 长订阅、Web App 页面订阅在退出时取消 | 同步库不接管调用者的循环 |
| 固定周期 6.2 | DG、Gateway、Collector、EM | EE 在线推进、Sink 周期输出按各自计划 | 外部发令、主动通知不强加采样槽 |
| 隔离后台工作 8.4 | 实时组、Sink | EE 回放、Storage 查询、Web Server 导出与在线业务共载时 | 独立离线转换可同步 |
| 区分时标与耗时 6.2 | 服务集合、Core | CLI、Web App 呈现跨服务时间时使用 UTC 来源 | 浏览器本地时钟不可裁决控制超时 |
| 布局和对象复用 6.3 | 实时组、Sink、Storage、EE | Web Server 高频订阅 | 配置编辑不持有运行缓冲 |
| 批量编解码 6.3 | DG、Gateway、Collector、Sink、Storage、EE | EM 批读，Web Server 批查 | 单条离散控制不拼批等候 |
| 循环与 GC 6.3 | 实时组、Sink | Storage、EE、Web Server 高频 Python 任务 | 不约束线程外部库、浏览器和数据库引擎 |
| 实时帧 6.4 | DG、Collector、Gateway、Core | EM 输入、Commander 联锁、Web Server 查询、Sink 独立出口按授权读取 | EE 生产评价走 Storage |
| 质量与截止 6.4 | 实时组 | Sink、Web Server、Web App 展示或转发实时量时 | 历史查询不续鲜 |
| 双通道 6.4、6.5 | Collector、Gateway、Sink、Storage | Web Server 同时展示当前与历史时分源 | DG 快照无可靠归档责任 |
| 顺序与确认 6.5 | Collector、Sink、Storage | EE 持久化评价结果时独立确认 | Redis 最新值不核销历史 |
| 业务幂等 6.5 | Sink、Storage、EE | Commander、DG 对有副作用请求按控制身份去重 | 同值新采样保留 |
| 背压 6.5、8.2 | 服务集合 | CLI、Web App 订阅或流式导出时限制驻留量 | 一次性调用不强制建队列 |
| 控制权限和时限 6.2 | Gateway、EM、Commander、DG | Web Server、CLI 受权操作时传递原身份与期限 | Web App 不直连 PLC |
| 会话与连接 8.5 | 服务集合、Core | CLI 流式调用、Web App 长连接 | 无状态转换不建池 |
| 运行记录 3.4、6.6 | 实时组、Sink、Storage、EE | Configuration、Web Server、CLI 接入记录生产端时 | Web App 不持有消息账户 |
| 资源约束 8.2、6.6 | Deployment、服务集合 | CLI 渲染、Web Server 管理、Web App 展示资源时 | 外部 PLC 资源不受容器管理 |
| 启停恢复 5.7 | 服务集合 | CLI、Web Server 编排时遵守依赖顺序 | Deployment 随调用者结束 |
| 受保护调用 5.5 | 服务集合、CLI | Web App 经 Web Server 登录态访问 | 本地纯函数不持有令牌 |
| 配置代次 4、6.3 | Configuration、Deployment、服务集合 | CLI、Web App 编辑时携带基准身份 | 已归档数据使用原布局 |

## 6.2 时钟、相位与业务截止

用单调时钟确定基准 $t_0$。周期 $T$ 内共有 $N$ 个均匀错峰设备，按稳定身份排序，序号 $i$ 从零开始。$k$ 为槽号，$t_{i,k}$ 为计划时刻，$t_{i,k}^{\mathrm{act}}$ 为实际唤醒时刻。相位向下取整至纳秒。

$$
t_{i,k}=t_0+kT+\frac{iT}{N},\qquad
\Delta t_{i,k}=t_{i,k}^{\mathrm{act}}-t_{i,k}.
$$

配置、连接和常驻任务就绪后仅首次用 UTC 对齐。同步批共用基准和槽号，采用零设备偏移。跨进程先计算全局相位再分片。迟到按原基准选槽，超期计缺，不以完成时刻重置起点。

<p class="table-caption">表 6-2 周期输入、输出与未决处理</p>

| 路径 | 触发与输出 | 迟到、未决与恢复 |
|---|---|---|
| DG 模型和供数 | 默认 100 ms，同一步共享生成时标 | 只补必要状态演进，按设备覆盖未发快照，在途保持不可变 |
| Gateway 读源 | 默认 100 ms，批读后逐设备安装 | 迟到跳过过期轮，独立检查截止。无效或恢复后 500 ms 内完成通信切换 |
| Collector 主动采集 | 默认 100 ms，取任务周期。10 Hz 首槽基准偏移四分之一周期 | 未读槽不补造，保留计划身份、实际接收时标和质量 |
| EM 连续控制 | 200 ms 内完成计算与提交 | 必需输入无效则当前周期停发。上一批未决不阻塞新批，过期即弃 |
| Commander 执行 | 从受理到协议实际发出严格小于 100 ms，且早于原命令截止 | 协议发出前再校验，结果未知按原身份隔离，禁止自动补发 |
| 离散操作 | 事件驱动，写前保全安全责任 | 未决阻止冲突操作，重启恢复责任，不重放动作 |
| 可靠历史 | 按发布周期调度已受理帧 | 可延后投递，不可越序、覆盖或按实时截止抛弃 |
| 运行记录 | 异步成批发送 | 满载计丢弃，主业务不等待 |

DCEMS 自主发令。采集、计算、协议写出和独立反馈各有独立起止点。协议回执不代表物理执行，独立反馈的 100 ms 匹配窗口只用于诊断。

## 6.3 配置代次、快照与执行资源

<p class="table-caption">表 6-3 资源所有权与释放条件</p>

| 阶段 | 持有者与输入 | 输出与约束 |
|---|---|---|
| 构建 | 配置消费者读取完整 DTO、Hash 和权限 | 编译类型、偏移、映射、读计划、常量与批布局。冲突拒绝整代 |
| 激活 | 运行管理器预热连接，建立常驻任务 | 单次切换可见引用。失败保留活动配置，旧回调只结算原代 |
| 周期 | 设备任务独占可变工作区 | 同序列批量编解码，固定布局不逐点查名。跨任务传不可变快照 |
| 在途 | 发送、读取或持久化任务借用缓冲 | 最后一个借用者完成或取消并收敛后方可复用。超时不等于释放 |
| 切换 | 原代停止受理并等待在途退出 | 布局或权限变更重建索引、连接和缓存。不可安全切换则拒绝热装载 |
| 退出 | 服务取消周期生产，保留可靠排空任务 | 收拢任务、释放会话和写权、关闭线程。未决责任显式返回 |

Python 服务以 asyncio 为基础。Linux 下 G2 和 Collector 可用已安装且兼容驱动的 uvloop，依赖不可用时用标准循环。线程隔离阻塞库，进程用于可独立分片的持续计算，分片共享既定 CPU 总额。锁内仅交换状态，不跨网络、文件或数据库等待。

仅在单线程启动且尚未装入可重配对象时允许冻结稳定对象。大批初始化后的全代回收安排在受理前。运行期保持自动 GC，按单服务分配速率、长尾和堆增长调整阈值，错开维护。常驻内存增长时检查引用、缓存和未决任务，禁止以停用 GC 隐藏泄漏。

## 6.4 实时设备帧与失效传播

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    D["DG"] -->|"原子快照"| S["Redis 仿真区"]
    S --> G["G2"]
    G -->|"工业协议"| C["Collector"]
    P["现场 PLC"] -->|"工业协议"| C
    C --> R["Redis 采集区"]
    R --> A["G1、EM 与授权读者"]
    C --> J["JetStream"]
    J --> K["Sink"]
    K --> F["Kafka"]
    F --> T["Storage 与 TDengine"]
    T --> E["EE"]
```

<p class="figure-caption">图 6-1 测量与可靠历史的数据流</p>

<p class="table-caption">表 6-4 两类实时帧的身份与原子边界</p>

| 属性 | DG → G2 | Collector → 授权读者 |
|---|---|---|
| 空间 | 默认 redis:6379、DB 2、前缀 wh:dg | 资源授权指定实例、逻辑库、前缀。风场与采集者由配置域约束 |
| 键 | 前缀、转义风场、转义 Server 以冒号连接 | 前缀、转义采集任务、转义设备以冒号连接，分发不重复写 |
| 载荷 | MessagePack 顺序为 owner、sequence、stamp_us、names、values | 设备头、布局身份、时间、值和质量，由 contracts.redis_frame 定义 |
| 写权 | 目标集合原子认领，令牌、递增序号和时标联合判定 | 服务写授权与会话代次限定，设备门控合并质量 |
| 确认 | Lua 成功回复才计提交，断链未知单列 | 流水写入不逐帧等待回执，不将套接字发送等同独立可读 |
| 重启 | 无竞争时恢复写权，异主拒绝，等新帧 | 重建授权和会话，恢复脚本，只提交仍有效的新帧 |

原始生成或采样时刻为 $t_{\mathrm{s}}$，判断时刻为 $t$，均采用 UTC。有效读还要求身份、布局、来源和质量均合格。

$$
0\le t-t_{\mathrm{s}}<500\,\mathrm{ms}.
$$

绝对到期时间随设备更新原子提交。未来、倒退、乱序、重放和过期帧均不得续鲜。同值新采样按新身份处理。读失败不延长截止，过期、缺源或无效质量不得输出 GOOD。管理面和健康设备继续服务，人工 STOP 优先于自动恢复。

## 6.5 交付责任与背压

<p class="table-caption">表 6-5 责任转移与恢复</p>

| 状态 | 判定 | 未完成时的所有者 |
|---|---|---|
| 已接收 | 取得输入字节或请求 | 接收端负责校验，尚可拒收 |
| 已受理 | 身份合法且已占用有界容量 | 受理端保留原始身份，不能静默淘汰 |
| 已提交 | 目标完成约定写入 | 发送端在取得有效回执前保留未知责任 |
| 已确认 | 匹配原请求的有效确认到达 | 本跳释放容量，不代表下游完成 |
| 已完成 | 业务终点满足持久化或执行条件 | 保留业务幂等身份及终态 |

每队列同时限制数量、字节、在途和等待时间。实时快照按设备保最新，可靠队列满时显式拒收新输入。停止受理后继续排空。内存缓存不保证进程强杀或掉电恢复。

<p class="table-caption">表 6-6 历史交付边界</p>

| 模块 | 输入与输出 | 确认与异常 |
|---|---|---|
| Collector | 设备采样 → wh.hist.batch.{task_id}.{device_id} | 默认缓存 15 分钟，默认每秒发布。同主题仅一帧未确认，PubAck 核销 |
| Sink | 可靠帧 → Kafka 历史投影 | 同设备保序，跨设备有界并发。所需投影全部成功或冲突持久隔离后方可确认源 |
| Storage | 分区记录 → TDengine | 原设备与采样时标幂等，持久化后只推进连续完成前缀 |
| EE | 分设备历史水位 → 事件 | 以业务身份去重，未越过尾部水位不得声明完整 |

回执不明、去重索引淘汰或进程重启允许重复交付。同身份异内容不可按重复成功处理。慢消费者隔离并暴露最老未决年龄，持续积压时限制准入，不能扩大缓存替代处理能力。

## 6.6 资源与观测口径

**供数边界。** Data Generator 与工业网关承担独立设备仿真及控制响应。每台设备的模型、气象源、命令状态和反馈单独维护，字段由真实业务映射决定。Collector 通过生产协议适配器独立连接 PLC。独立随机协议源仅在隔离网络承担信道与存储负载，不能提供物理响应证据。Configuration 与 Deployment 负责隔离设备地址、服务身份和配置代次。两类供数均不得直写业务末端。

<p class="table-caption">表 6-7 资源管理与指标语义</p>

| 对象 | 统计边界 | 超限与不可用 |
|---|---|---|
| CPU | 保持各实例原配额，记录使用量、限流与周期预算 | 单核饱和先批量、错峰、复用，再按独立设备分片。优先保护安全执行 |
| 内存 | 全部容器不设内存硬上限及配套交换限制。监测 RSS、匿名页、文件缓存、交换、OOM、GC | 应用预算独立有效。优先限制查询和后台工作，可靠满载拒收 |
| 记录 | 生产者写入实例、代次、UTC 与业务身份，独立任务按数量、字节及时间批送 | 失败计数，禁止阻塞业务或代替业务确认 |
| 累计量 | 同一实例同一代次、计数不回退且单调时间推进才计算差分 | 重启或缺样重建基准，禁止补零 |
| 瞬时与窗口量 | 队深取当前值，窗口按统一边界汇总原样本 | 未上报显示不可用，不沿用上一代快照 |
| 链路 | 分列计划、实际采样、入队、发布、接收、处理、确认、持久化 | 各阶段独立计量，保留业务身份，不能跨层相减推定丢失 |

# 7. 命名规则

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App、数据库及生成工具。

**控制术语。** 自动发电控制 AGC、自动电压控制 AVC、一次调频 PFR、一次调压 PVR、惯量响应 INR、频率变化率 RoCoF。

生产源码、接口、业务点、配置、页面、测试及运维文档共用这组概念。程序标识按语言约定表达同一缩写，Python 业务标识采用 `agc`、`avc`、`pfr`、`pvr`、`inr`、`rocof`。

厂商原名仅存在于外部契约、映射和对应验证中。数值字段明确物理量、方向和单位。区分动作、投入、许可、选中、闭锁及实际执行，不把 FFR 等不同语义批量改名为 PFR。

**命名。** 采集帧使用 task_id 和 device_id，分发定义引用 collector_task_id，历史任务使用 delivery_id。时间字段显式区分秒、毫秒和微秒。传输标识按 Common 契约编码，不得拼接未转义的 Redis 分隔符。

## 7.1 通用标识符与文件

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App、数据库及生成工具。

<p class="table-caption">表 7-1 标识符与文件命名</p>

| 对象 | 规则 | 示例 |
|---|---|---|
| Python 包、目录 | 小写 `snake_case`，以职责命名 | `collector`、`energy_manager`、`sink_service` |
| Python 源文件 | 小写 `snake_case.py`，一文件一明确责任 | `runtime_config.py`、`control_cycle.py` |
| 类与数据类 | `PascalCase`，名词或名词短语 | `DeviceState`、`ControlCycleResult` |
| 枚举类 | `PascalCase`；成员 `UPPER_SNAKE_CASE` | `RuntimeState.READY` |
| 内部函数、方法、变量 | `snake_case`，动词/名词区分 | `calculate_target`、`device_id` |
| 常量 | `UPPER_SNAKE_CASE`，含单位时明确后缀 | `MAX_BATCH_BYTES` |
| 私有对象 | 单前导 `_`，不得以私有前缀替代权限控制 | `_pending_requests` |
| 接口及抽象端口 | `PascalCase` + 责任清楚的 `Port`/`Protocol` 后缀 | `CommandExecutionPort` |
| 接口实现/适配器 | 以协议及职责命名，不使用模糊 `Manager` | `RedisStateAdapter` |
| 项目源代码 | 生产源码只在根目录 `src/`；不另建 `deploy/src/` | `src/contracts/` |

Python 标识符不用历史设计阶段版本后缀（如 `current_main`、`v2_server`）；只有正式公开线协议包、Schema 或对外版本字段可以携带必要的版本身份。

## 7.2 函数、类与接口

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App、数据库及生成工具。

<p class="table-caption">表 7-2 函数动词与明确语义</p>

| 动词 | 操作语义 | 示例 |
|---|---|---|
| `get` / `list` / `find` | 按唯一标识取单项 / 列出集合 / 条件查找 | `get_device`、`list_devices`、`find_point` |
| `read` / `load` / `parse` | 读取外部值 / 装配为可用对象 / 解析语法 | `read_points`、`load_config`、`parse_payload` |
| `validate` / `resolve` | 校验不变量 / 解析引用与默认值 | `validate_target`、`resolve_device` |
| `calculate` / `compute` / `convert` | 数值计算 / 派生结果 / 类型单位转换 | `calculate_allocation`、`convert_unit` |
| `set` / `update` / `apply` | 设置意图 / 更新已有状态 / 生效操作 | `set_control_target`、`apply_config` |
| `create` / `build` / `commit` | 创建有身份对象 / 组装数据 / 持久提交 | `create_task`、`build_snapshot`、`commit_changes` |
| `start` / `stop` / `close` | 业务运行/停止与资源关闭分别表达 | `start_task`、`stop_task`、`close_connection` |
| `send` / `publish` / `deliver` | 传输 / 向 Broker 发布 / 完成业务交付 | `send_command`、`publish_batch`、`deliver_samples` |
| `is` / `has` / `can` / `should` | 正向布尔判定 | `is_ready`、`can_dispatch` |

<p class="table-caption">表 7-3 类与接口职责后缀</p>

| 后缀 | 责任 | 示例 |
|---|---|---|
| `Port` | Application 定义的外部依赖抽象 | `ConfigurationPort` |
| `Adapter` | Infrastructure 对端口的具体实现 | `ModbusReadAdapter` |
| `Client` / `Server` | 外部网络调用或入站协议服务 | `CommanderClient`、`GrpcServer` |
| `Repository` | 领域持久化数据访问抽象 | `EventRepository` |
| `Registry` | 受控实例登记及查找 | `TaskRegistry` |
| `Service` | 明确的领域或应用服务 | `AllocationService` |
| `Policy` | 无外部 I/O 的业务约束和策略 | `RetryPolicy` |
| `Request` / `Response` / `Result` | 有方向的请求、应答与操作结果 | `ControlRequest`、`ControlResult` |

避免 `Helper`、`Utils`、`Manager` 等含义模糊的新增公共类型；已有正式外部 API 命名以线协议稳定性为准，不因内部命名规则随意破坏兼容。

## 7.3 字段、常量与计量单位

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App、数据库及生成工具。

<p class="table-caption">表 7-4 字段与单位命名</p>

| 类型 | 规则 | 示例 |
|---|---|---|
| 标识符 | 使用对象名加 `_id` | `farm_id`、`request_id`、`cycle_id` |
| 状态 | 意图和实况分别命名 | `desired_state`、`actual_state` |
| 时间点 | `_at` 后缀，明确时区/时钟源 | `sampled_at`、`created_at` |
| 持续时间 | `_ms` / `_seconds` 后缀；接口统一单位 | `timeout_ms`、`elapsed_seconds` |
| 字节大小 | `_bytes` 后缀 | `max_batch_bytes` |
| 数量与计数 | `_count` 后缀；明确对象 | `pending_count` |
| 速率 | `_per_second` 或单位后缀 | `samples_per_second` |
| 版本 | 区分数据库 Schema 版本与全局业务配置内容 Hash | `schema_version`、`config_hash` |
| 质量和有效性 | 不使用数值 0 代替未知或缺失 | `quality`、`is_valid` |
| 物理量 | 代码字段与设计公式符号建立一一对应表，字段写明量纲 | `p_set_kw`、`q_set_kvar` |

同一字段跨模块保持相同含义、单位、枚举及缺失语义。常量优先采用业务名加量纲，禁止只使用 `LIMIT`、`TIMEOUT` 等不明确标识符。

## 7.4 测试及契约命名

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App、数据库及生成工具。

<p class="table-caption">表 7-5 接口和生成文件命名</p>

| 对象 | 规则 | 示例 |
|---|---|---|
| Proto 源文件 | 全部在 `src/contracts/`；公共为 `common.proto` | `src/contracts/energy_manager.proto` |
| 模块专用 Proto | `import "contracts/common.proto";` 复用公共消息 | `windhub.common.Empty` |
| 生成代码 | 统一位于 `src/contracts/`，保留生成器命名 | `common_pb2.py` |
| RPC / Message | `PascalCase`，RPC 以动作命名 | `GetServiceStatus`、`SetControlTargetRequest` |
| Proto 字段 | `snake_case`；同义字段保持同名同单位 | `request_id`、`config_hash` |
| 用例与测试身份 | `UR`、`UC`、`SC`、`TC` 各有稳定编号 | `EM-UC-001`、`EM-TC-001-01` |

变更公共接口或命名时同步核对所有调用方、Protobuf 编译与生成代码、测试、配置及文档；不得保留无使用者的冗余实现和兼容别名。

# 8. 实时系统资源确定性保障方案

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

控制和采集有明确的时间要求。即使平均负载较低，一次全量垃圾回收、一次慢应答或一批历史补写也可能使多台设备同时错过期限。本章规定如何限制资源占用、控制等待时间、隔离故障并验证恢复。设备安全、控制授权、数据质量和已接纳的交付责任优先于吞吐量。

## 8.1 适用性判定与使用指引

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App。

**按业务路径逐项判定。** 设计负责人先列出周期任务、输入输出、外部连接、后台工作和共享资源。表 8-1 任一行成立，该路径及可能阻塞它的共享组件必须遵守本章。多行命中时合并要求。使用频率低、功能默认关闭或工作在后台，均不能单独作为豁免依据。

<p class="table-caption">表 8-1 强制适用条件与设计责任</p>

| 可识别的特征 | 必须明确的约束 | 重点条款 |
|---|---|---|
| 有固定周期、发送截止、输入有效期或最大允许中断时间 | 计时起点、各段预算、超期动作和恢复条件 | 8.2、8.4、8.6 |
| 能改变设备状态、输出设定值、切换控制权限或解除联锁 | 写权限、唯一执行者、顺序、未知结果及禁止重放范围 | 8.4、8.5 |
| 持续接收数据，生产速度可能超过处理速度，或断链后需要排空 | 容量、保留期、满载处置、确认及恢复责任 | 8.2～8.4 |
| 对逐点、逐帧或逐周期数据反复分配、复制、编码、排序或扫描，成本随规模增长 | 最大规模、内存布局、复用方式、单次工作量和回收开销 | 8.2、8.3 |
| 持有长连接、订阅、设备会话、异步回调或可跨周期存活的在途操作 | 资源归属、失效判定、关闭顺序和迟到结果处理 | 8.4、8.5 |
| 与上述路径共用事件循环、进程堆、线程池、锁、连接池、磁盘或配额，可能挤占关键资源 | 竞争点、隔离措施、过载降级及对主业务的影响 | 8.2～8.6 |

命中条件的路径都要按 8.6 明确监测口径。表中重点条款用于定位设计内容。模块只采用与风险对应的措施，无须统一引入内存池、独立进程或额外连接。完全独立且资源有界的离线工具、静态页面和低频管理操作可在模块设计书中简述不适用理由。新增常驻任务、改变额定规模、共享方式或恢复策略时重新判定。

<p class="table-caption">表 8-2 现有模块的应用指引</p>

| 模块或角色 | 必须覆盖的路径 | 边界 |
|---|---|---|
| EnergyManager、Commander | 周期计算、输入读取、提交、设备排队、写入及结果查询 | 区分全场周期和单设备事务，迟到结果只结算原命令 |
| Collector、Industrial Gateway | 周期采集、订阅、协议监听、请求处理、转发及变量更新 | G1、G2 共用网关实现和会话规则，按配置验证不同转发目标 |
| Data Generator、EnergyEvaluator | 在线模型步进、输入安装、输出、在线评价及与之共载的历史复算 | 仿真负载须可控，设备安装和并网响应分别取证 |
| Sink Service、Storage Service | 订阅消费、实时出口、可靠交付、归档、查询竞争、追赶及停机 | 各出口独立核算，历史排空不得耗尽实时资源 |
| Core 及各宿主中的公共组件 | 协议驱动、运行记录、时序诊断、公共调度和缓冲 | 公共组件声明资源开销，宿主按实例汇总并承担整体验证 |
| Configuration、Deployment、Web Server、Web App、CLI | 命中表 8-1 的配置切换、启停、控制入口、持续订阅、大查询或导出 | 只约束实际涉及的路径，普通页面和一次性操作逐项判定 |

例如，Web 查询入口即使每天只调用一次，只要大查询可能占满归档写入使用的连接池，就必须限制并发和单页工作量，验证查询期间的写入与消费心跳。若该操作不持有设备会话，无须实现设备重连。

## 8.2 资源预算与责任划分

**适用模块。** Configuration、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Core、Deployment、CLI、Web App。

模块设计书在相关技术专题中为每条适用路径填写表 8-3 所列内容，沿用第 5 章的状态所有权和第 6 章的运行、用例及测试编号。复用公共组件时引用其约束，并填写本模块的实际参数和共享范围。

<p class="table-caption">表 8-3 模块设计书必填内容</p>

| 项目 | 设计时填写 | 运行时观察 |
|---|---|---|
| 负载与归属 | 入口、出口、责任模块、风场、设备数、点数、频率、突发量、故障持续时间 | 计划分母、有效配置、实际负载和进程配额 |
| 时间预算 | 源时标、周期、绝对截止、各段最大等待、重试范围、过期动作 | 从源到可见或完成的逐笔时间线，单独列队列与在途时间 |
| 空间预算 | 单项最大尺寸、槽数、字节、保留时长、临时副本、在途及恢复峰值 | 各阶段水位、进程驻留内存、垃圾回收停顿和超限次数 |
| 并发与隔离 | 常驻任务、连接、线程、锁、外部配额上限及共享对象 | 故障期间的排队、限流、健康设备时延及恢复后的资源释放 |
| 数据责任 | 可覆盖、可淘汰、必须确认和禁止重放的对象，确认方与恢复依据 | 逐项核对接纳、完成、拒绝、淘汰、未决与恢复结果 |

预算覆盖正常运行、冷启动、重连、积压恢复和配置交接。按进程核算同时存活的全部实例及新旧资源重叠峰值。同一数据的多个实际副本分别计费，共享存储按实际占用计费。时限来自现行控制、采集和交付契约，禁止将每段超时重新设为完整端到端预算。尚无批准数值的指标按 6.5 测量并报告边界。

例如，EnergyManager 按 200 ms 控制周期运行时，须分别核算输入读取、计算、提交及结果查询。500 ms 输入有效期从源时标计算，不能作为每次通信的可用等待时间。输入过期按现行缺值规则处理。Commander 的同设备后续事务只使用其自身剩余授权时间，前一事务应答迟到不得延长该期限。

## 8.3 内存、数据组织、计算与垃圾回收

**周期负载分散。** Collector 对同一计划中等周期的主动轮询按稳定身份均匀分相。Core 提供首槽对齐，Collector 维持单调时钟绝对槽，启动、重连和配置切换均不得形成集中追补。一个 Collector 实例由一个异步采集进程执行。定时器唤醒后复核单调时钟，提前唤醒则重新等待，获取设备锁后只启动仍开放的槽。Redis 连接探测也应分相。Gateway、Commander 和 EnergyManager 的控制窗口、安全联锁和独立反馈时限不随采集相位顺延。

**时效关键路径的强制约束。** Collector、EnergyManager、Industrial Gateway、Commander 以及被调用的 Core、Contracts 共同执行。EM 控制周期 200 ms，采集可达 10 Hz，实时有效期自采样起 500 ms，Commander 受理至协议实际发出须严格小于 100 ms 并满足更早的命令截止时间，独立回采仅用于观测反馈延迟。以下要求适用于正常高频路径，协议事务、诊断、故障隔离、可靠核销和跨线程所有权转移分别验证。

| 编号 | 设计与检查要求 |
|---|---|
| H01 | 协议适配器直接写列，不得逐点生成样本 DTO。Collector 观测包装和直接调用使用同一入口 |
| H02 | 固定周期工作使用常驻任务，不得逐帧或逐设备周期创建业务 Task。独立可取消的在途工业事务限制并发及生命周期 |
| H03 | 两路布局、类型、值及顺序相同时共享一次编码的连续数值区。不得反解可靠帧再投影 |
| H04 | 预编译映射、布局及转换器，按配置代更新并回收 |
| H05 | 热路径不读取配置文件、配置库或配置 RPC |
| H06 | Collector 正常完整实时帧不请求、等待、异步读取或核销单帧回执。常驻探测独立验证会话与写权 |
| H07 | 定长反复使用的缓冲及工作区预分配，异步批次有界移交，禁止提前覆盖或跨代复用 |
| H08 | 内部时标用整数或带时区时刻，禁止高频格式化再解析。文本限定在外部接口 |
| H09 | 实时快照失败不补发，控制过期不执行，未决可靠数据不得丢弃 |
| H10 | 运行期保持自动回收。控制和供数都按原始截止判定 |
| H11 | 分列事件循环停顿、回收、缺槽、背压及独立可读时刻 |
| H12 | 超预算时先隔离后台任务，控制权限和可靠确认条件不变 |

Core 与 Collector 之间的连续设备采集采用按冻结点序组织的列缓冲。协议适配器直接填写值、质量、源时标、接收时标和必要的原始字节。Collector 在同一次采集中从这些列分别生成可靠载荷与实时视图。两路共享协议解码结果，禁止生成逐点样本对象后再拆列，禁止为实时投影反解刚生成的可靠帧。诊断、主动单读和外部接口仍按各自契约交付。

**适用模块。** Collector、Core、Contracts、Industrial Gateway、Sink、Storage、EnergyManager、EnergyEvaluator、Commander、Web Server、Data Generator、Configuration。

**采集与分发。** Collector、Gateway、EM、Web Server、Commander 联锁和独立 Modbus 读取路径按采集任务和设备解释 Redis。Sink、Storage、EE 对历史输出保留独立分发契约。启动或配置代切换时预加载授权范围内全部 Schema，预编译物理键、主题、布局、提取位置、类型、单位和质量转换器。正常周期禁止重复查配置库、配置 RPC、读配置文件或重建转换器。旧代最后一个读者退出后才释放资源。配置未命中须拒绝并报告，禁止临时猜测。

**工作区所有权。** Collector 在一个采集周期内校验来源、顺序、类型、时标和质量。连续同型数值只打包一次，Redis 与 JetStream 复用编码结果。混合类型、局部缺测、独立时标和异常质量有明确处理路径。Gateway 按设备更新，校验所有权及版本，遥测写入不得覆盖控制变量。速率、分配、回收暂停及版本一致性由模块和联合测试共同验证。

**启动与热更新。** 需要冻结启动对象的独立进程，在启动运行记录线程、事件循环和外部连接前执行一次。保持自动回收开启，禁止将后续配置代冻结为常驻对象。验证时同时覆盖启用和停用运行记录，观察线程退出和旧配置代释放。

**内存管理。** 对额定规模已知、反复使用且分配成本影响周期的缓冲区，按配置在启动或切换阶段预分配并循环复用。可采用固定槽位、环形缓冲区或有界对象池。区分实际分配的存储、预算预留和队列条数上限。声明队列容量不能证明已分配并复用载荷空间。可变长度数据明确单项上限和超限处置，禁止在满载时无限扩容。

**数据组织。** 高频数据优先使用连续存储、紧凑标量、批量读写和原位编码。配置期确定字段布局、索引、单位、类型与空值表示，保留源时标、质量、设备身份和有效精度。跨异步边界交接不可变快照或转移缓冲区所有权。最后一个读者释放前不得覆盖槽位。归还时清除旧长度、有效标志、引用和代次，防止短帧读取长帧残留。

**计算。** 稳定映射预计算，变化数据按需增量更新。缓存随配置身份失效。查重、排序、分页、清理与历史恢复限制单次工作量，避免每个新样本都遍历全部历史。增量状态丢失、写入结果不明或发生乱序时，按权威数据恢复并复核，不能跳过幂等与冲突检查。

**垃圾回收。** 同时观察存活对象数量、引用层级、分配速率、回收暂停和事件循环调度间隔。积压时应尽早在后台将多层明细整理为紧凑表示，限制每次处理的条数或耗时。不得靠关闭垃圾回收、延长控制期限或清空未确认数据掩盖停顿。驻留内存稳定也须验证最长停顿。

## 8.4 任务调度、队列、通信与故障隔离

**跨模块时序责任。** Core 和 Collector 仅用 UTC 对齐首槽，周期推进使用单调时钟。协议首个有效接收时刻、采样时刻、发布时刻和独立读端可见时刻分别保留。Collector、Gateway、Commander、EnergyManager 和 Web Server 按各自职责检查来源、代次和时效，禁止用后到时刻刷新旧数据。设备级锁只保护同一会话。等待锁后复核连接、配置与健康状态，主动诊断不得由历史成功值代答。

**可靠数据责任。** Collector、Sink 和 Storage 必须区分受理、发送、代理确认、持久化和消费位点提交。一个设备的确认等待不应串行化全部设备。跨设备调度须有界，同主题保持顺序。在途和缓冲责任按实际核销释放。设备与任务身份、采样时标、值、质量和数据等级随链路保持可追溯。Storage 查询可晚于实时链路，最终水位和持久化结果必须一致。

**适用模块。** Configuration、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Core、Web App、CLI。

**双通道隔离。** Collector 常驻设备任务直接提交实时快照，正常路径不逐帧建任务或等回执。仅通信层负责连接、健康检测和异常处理。可靠通道由常驻发布任务负责，发送与核销各自按数量或持续时间让行。队满显式拒收并记录缺口，已受理可靠消息仅在有效确认或可靠转移后释放。正常停机逾期不得签署成功。

**任务调度。** 周期任务采用单调时钟安排执行，保留源时标供跨模块关联。高频工作优先使用常驻任务和受限并发。查询、编码、落盘和重试不得占住下一控制周期。跨设备并行须服从全局及物理目标配额，同一连接按协议事务能力排序。禁止通过交换有功和无功写入顺序转移超期风险。

**队列管理。** 对可积压数据同时核算条数、字节和年龄。暂存、编码、待发、在途和恢复阶段共用已声明的总预算。空间耗尽时按表 8-4 处置。消费者恢复后限制补发速率，保证新任务仍能取得资源。

<p class="table-caption">表 8-4 不同数据的过载及恢复规则</p>

| 数据类别 | 过载时 | 恢复时 |
|---|---|---|
| 连续绝对设定值 | 仅允许按设备、控制轴及授权范围覆盖尚未发送的可替换目标，逐笔保留处置结果 | 重新校验当前目标和剩余期限，禁止补发过期目标 |
| 离散动作、增量、脉冲及联锁 | 按契约串行、拒绝或安全停止，禁止合并或静默丢弃 | 核实已交付动作的结果，禁止盲目重试 |
| 实时测量 | 按源时标和质量规则选择有效数据，过期明确缺值 | 新鲜输入到达后重新判定资格，禁止刷新旧值寿命 |
| 可靠历史及必要审计 | 按交付契约限流、停止接纳或保留未确认责任 | 从可信位点恢复，落库及确认顺序不得倒置 |
| 可选运行记录 | 按任务限制容量、过龄、淘汰和告警，不得阻塞业务线程 | 按原身份移交和去重，禁止用恢复数据驱动控制 |

**通信优化。** 健康连接按 8.5 复用。协议及设备支持且不改变动作语义时，才可合并请求或批量传输。批次受条数、字节和剩余时间限制，不为凑批错过期限。写入前再次核验授权、目标、代次与截止时间。已送达但结果不明的写入保留 `UNKNOWN`，禁止自动重发。

**资源隔离与故障降级。** 优先按设备、任务和物理目标隔离。业务路径只做有界快照和交接，辅助通道自行异步编码、批量发送、退避和恢复。独立协程仍可能共享事件循环，独立线程仍可能共享进程堆。出现共同停顿时，在总配额内调整分片和任务隔离。故障期间优先限制诊断、导出和历史追赶，保留必要保护、授权与确认能力。

## 8.5 连接生命周期与安全复用

**适用模块。** Configuration、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Core、CLI、Deployment、Web App。

**同一有效运行代次内可复用健康连接，模块重启或会话换代必须断开旧连接，禁止跨代复用。** 每个物理连接有明确持有者。设备身份、端点、协议、授权、点表映射和事务状态必须与当前任务一致。正常空闲按协议保活。复用前检查会话、未决事务和剩余期限，不能仅凭套接字仍打开判定可用。

<p class="table-caption">表 8-5 会话失效与恢复顺序</p>

| 阶段 | 强制动作 |
|---|---|
| 判定失效 | 模块或设备任务重启、相关配置替换、连接异常、事务状态失去可信关联或监听停顿达到保护阈值时，先撤销受影响会话的接纳与发送资格 |
| 停止旧会话 | 停止旧生产者、订阅和重连任务，关闭受影响的旧 TCP 连接。监听器换代时同时关闭旧监听和已接入会话，拒绝旧代待接入连接 |
| 处置在途与积压 | 清理旧接收残帧、解析状态及未执行队列，逐项结算。已交付写保留原身份和期限，断开连接不能证明设备没有执行 |
| 释放并重建 | 核实旧资源释放、唯一持有者和期望运行状态。未能证明安全隔离时禁止替代。重新建立连接、授权和订阅，按协议完成初始化后才恢复业务 |
| 处理迟到结果 | 按原连接代次及事务身份核对，迟到回执只可结算原事务。旧回调不得更新新缓存、释放新槽位或触发设备写入 |

Industrial Gateway 的 G1、G2 是同一套代码的不同配置角色，共用监听、会话失效与恢复机制。G1 验证向 Commander 转发，G2 验证向 Data Generator 提交。

两者均需覆盖已有连接、待接入连接、排队请求和等待写锁的请求。Modbus TCP 控制监听沿用网关设计规定的停顿阈值，在接入、收包、出队及取得写锁后复核有效性。禁止单靠定时任务先于网络回调执行来保证隔离。

连接关闭无法撤回对端已接收的写入，也无法识别客户端在新连接上重新提交的旧业务意图。具备来源身份和签发时标时按原契约核验。工业协议未携带这些字段时，记录可验证边界，不推造远端期限。命令发帧、设备执行、独立反馈和并网响应分别取证。

**连接故障。** Redis 读者按目标、凭据、逻辑库和配置代复用连接，串行配对请求与响应。超时、取消、协议错误和授权改变时废弃连接，禁止将迟到回复配给新请求。无应答写连接必须独立验证授权、脚本和写入能力。发送字节与实际可读分别统计。

## 8.6 运行监测与超限处置

**适用模块。** Configuration、Deployment、Core、Contracts、CLI、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Web App、测试工具。

各模块按 6.5、6.6 保留计划分母、逐项差集、观测窗口和配置身份。按设备、控制轴、任务和物理目标统计中位数、P95、P99、最大值及最长连续异常。分别记录源采样、入队、出队、取得配额、实际发帧、应答、执行和可见时刻。端到端耗时由同一事件直接计算，禁止相加各段分位数。时钟不可比时标明不确定区间。

<p class="table-caption">表 8-6 验证场景与通过依据</p>

| 适用场景 | 必须检查的结果 |
|---|---|
| 冷启动、额定连续运行及突发负载 | 计划槽、时延、资源峰值及稳态增长符合已批准预算，未以剔除失败样本改善统计 |
| 记录关闭、正常、阻塞、满队与恢复 | 同负载正反顺序对照，核对业务期限、内存、回收暂停、队列水位和淘汰账。单独标明时序诊断模式 |
| 慢应答、断链、确认丢失及部分成功 | 健康设备仍可运行，过期不发，未知不重发，逐项结果和独立证据一致 |
| 进程重启、设备任务重启、监听停顿与配置切换 | 旧连接、待接入请求、半帧、迟到回调和旧缓存均不能污染新代，资源归属唯一 |
| 历史追赶、正常停机和异常退出 | 记录各通道积压、净消化速率、未决责任、退出码及恢复差集，未越过未确认位点 |

控制共用资源出现长尾时，应对齐同周期各设备和各轴的排队、发帧与应答，关联事件循环停顿、垃圾回收起止、处理器限流及下游服务时间。时间重叠仅提供定位线索。超期命令始终拒绝执行。

服务公开资源预算、超限行为、恢复条件及当前责任水位。

## 8.7 共载下的调度与责任边界

**跨模块运行证据。** Commander、工业网关、EM、DG、Collector 和 EE 分别对本环节的原始事实负责。观察器按场站、运行代、设备和点位分组，保留计划身份、原始事件时刻和首次观察时刻。协议没有携带命令标识时，值和时间仅提供候选关联。一个物理事件不得核销多笔请求。不得在控制或采集任务内执行跨服务对账。

**故障域与核账责任。** Deployment 在联调环境中为 DG 和 G2 配置独立的仿真 Redis 实例。业务 Redis 停止时，设备侧供数应独立持续。逻辑库、键前缀不能隔离实例停机。真实 PLC 无仿真服务依赖。Configuration Service 负责设备、点位及读写方向的一致性，实例地址属于部署配置。

DG 保留执行步和分发结果。G2 负责快照安装和实际协议响应。Collector 按计划槽记录采集、异常品质和可靠受理。Sink 与 Storage 按批次、样本身份及源时标核对传递、提交与最终读回。分别统计物理供数缺口、无效采集、已受理缺口和证据缺失。各层不得借用其他层的成功状态。

**控制时序。** EM、Commander、G2、Collector 和评价消费者分别保留控制轴、受理、写入、模型安装、分发返回、网关取帧与安装、协议请求与响应、实际采样、首次可读及终态。设备无原生关联号时以会话、事务、点位、时序和值建立候选，歧义单列。同值、覆盖、迟到与严格命中均保留原分母。独立反馈自受理起采用左闭右开的 100 ms 窗，控制周期 200 ms，正常采集周期 100 ms，实时帧绝对有效期 500 ms。

**时标与责任。** DG 负责记录模型生效步和实际分发，G2 区分输入受理、安装与协议可读，Collector 保留实际采样时标，实时消费者记录首次可读。统一按运行代、设备、轴、请求和点位追溯。协议不带命令身份时只能给出时间和值关联的候选。控制执行、独立反馈、实时业务恢复、历史保存和评价覆盖分别判定，任何一项缺证不得由另一项替代。

**故障观测。** 故障前须证明实际业务值变化及读写方向。恢复后按同代新源复证，禁止把历史行首次出现的时刻当作源时刻。记录源端、通信、持久化和观察器各自的截止点。失去记录、观察器断开与业务无响应分别归因。

**适用模块。** Configuration、Collector、Sink、Storage、Industrial Gateway、Data Generator、Commander、EnergyManager、EnergyEvaluator、Web Server、Core、Deployment。

高频服务按同一单调时钟度量周期唤醒、连续同步计算、队列驻留、驱动调用和确认。协程调用可能同步返回。消费循环按处理预算主动让出，恢复后复核代次和停止状态。分片不改变事务边界，已观察、已持久化和已提交分别记账。通过按分区连续位点合并确认来减少往返，任何合并都不得跨过未决责任。

同一统计窗口只扫描一次，窗口计数与进程累计计数分开。多设备共用时间边界。总体分位数按全体样本计算。正常批次优先使用计数器，默认日志不得逐批同步输出成功详情。超时、拒绝、状态改变、授权故障仍留证。

**资源隔离。** 控制调度、实时供数与可靠归档分别记录排队和执行耗时。批量归档、历史查询及诊断输出不得占用下一控制槽。资源分配依据部署环境实测，不在业务代码中绑定处理器编号。

---
