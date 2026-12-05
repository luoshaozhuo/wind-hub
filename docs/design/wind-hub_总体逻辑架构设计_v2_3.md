<h1 class="title">wind-hub 总体逻辑架构设计</h1>

<p class="subtitle">v2_3 · 20261205 · 总体逻辑架构设计</p>

<style>
body { font-family: "Microsoft YaHei"; font-size: 16px; line-height: 1.75; color: #24292f; }
.title { font-family: "Microsoft YaHei"; font-size: 32px; line-height: 1.30; font-weight: 700; text-align: center; }
.subtitle { font-family: "Microsoft YaHei"; font-size: 18px; line-height: 1.50; font-weight: 400; text-align: center; }
h1 { font-family: "Microsoft YaHei"; font-size: 28px; line-height: 1.40; font-weight: 700; text-align: left; }
h2 { font-family: "Microsoft YaHei"; font-size: 22px; line-height: 1.40; font-weight: 700; }
h3 { font-family: "Microsoft YaHei"; font-size: 18px; line-height: 1.50; font-weight: 700; }
h4 { font-family: "Microsoft YaHei"; font-size: 16px; line-height: 1.50; font-weight: 700; }
p, li { font-family: "Microsoft YaHei"; font-size: 16px; line-height: 1.75; }
.figure-caption, .formula-caption { font-family: "Microsoft YaHei"; font-size: 14px; line-height: 1.50; font-weight: 600; text-align: center; margin: 0.65em 0 0.35em; }
.table-caption { font-family: "Microsoft YaHei"; font-size: 13px; line-height: 1.40; font-weight: 500; text-align: center; margin: 0.65em 0 0.35em; }
.mermaid, .mermaid text, .mermaid .label { font-family: "Microsoft YaHei" !important; font-size: 14px !important; line-height: 1.20; }
table { width: 100%; border-collapse: collapse; font-family: "Microsoft YaHei"; font-size: 13px; line-height: 1.45; }
table th, table th p, table th li { font-family: "Microsoft YaHei"; font-size: 13px; line-height: 1.40; font-weight: 600; }
table td, table td p, table td li { font-family: "Microsoft YaHei"; font-size: 13px; line-height: 1.45; font-weight: 400; }
table th, table td { padding: 0.40em 0.60em; vertical-align: top; }
code, pre { font-family: "Cascadia Code"; font-size: 14px; line-height: 1.50; }
p code, li code, td code { color: #24292f; background: #f3f4f6; padding: 0.08em 0.28em; border-radius: 3px; }
pre { color: #c9d1d9; background: #0d1117; padding: 1em; border-radius: 6px; overflow-x: auto; }
pre code { color: inherit; background: transparent; }
.hljs-comment, .hljs-quote, .token.comment, .token.prolog, .token.doctype, .token.cdata { color: #8b949e; font-style: italic; }
.hljs-keyword, .hljs-selector-tag, .hljs-literal, .token.keyword, .token.boolean { color: #ff7b72; }
.hljs-string, .hljs-doctag, .hljs-regexp, .token.string, .token.char, .token.regex { color: #a5d6ff; }
.hljs-number, .token.number { color: #79c0ff; }
.hljs-title, .hljs-function, .token.function { color: #d2a8ff; }
.hljs-title.class_, .hljs-type, .hljs-built_in, .token.class-name, .token.builtin { color: #ffa657; }
.hljs-variable, .hljs-attr, .hljs-property, .token.variable, .token.property, .token.attr-name { color: #7ee787; }
.hljs-operator, .hljs-punctuation, .token.operator, .token.punctuation { color: #c9d1d9; }
</style>

---

## 目录

- 1. 文档约定
  - 1.1 字体约定
  - 1.2 绘图约定
  - 1.3 公式约定
  - 1.4 代码约定
- 2. 设计定位与系统边界
- 3. 系统架构和角色
- 4. 数据与控制通路
- 5. 统一配置模型和数据访问
- 6. 通用业务进程生命周期与接口
  - 6.1 分层职责与状态所有权
  - 6.2 Ports & Adapters 适用原则与依赖方向
  - 6.3 Ports & Adapters 参考目录结构
  - 6.4 公共组件复用与配置边界
  - 6.5 统一接口契约与代码组织
  - 6.6 模块设计书的落实要求
- 7. 测试与验收
  - 7.1 设计与验收追溯
  - 7.2 用例与验收条件
  - 7.3 测试分类、目录与责任
  - 7.4 功能验收
  - 7.5 性能与可靠性量化及能力探索
  - 7.6 执行证据与验收裁决
  - 7.7 自动一致性门禁
- 8. 命名规则
  - 8.1 通用标识符与文件
  - 8.2 函数、类与接口
  - 8.3 字段、常量与计量单位
  - 8.4 测试及契约命名

# 1. 文档约定

本章是全文的固定排版与表达规范。文档修订、补充和派生版本均应遵守本章，不再根据个人习惯调整字体、字号、行距、图题、表题、公式或代码样式。

本文开头的 `<style>...</style>` 是 HTML `style` 元素，其中包含内部 CSS 样式表，本文简称为 **CSS 样式块**。第 1.1～1.4 节规定目标样式；CSS 样式块通过 `h1`、`h2`、`p`、`table`、`th`、`td`、`pre`、`code` 等选择器，将规范应用到 Markdown 渲染后生成的 HTML 元素。

## 1.1 字体约定

<p class="table-caption">表 1-1 文档字体与排版规范</p>

| 文档元素 | 字体 | 字号 | 行间距/行高 | 字重 | 对齐方式 |
|---|---|---:|---:|---:|---|
| 文档标题 | Microsoft YaHei | 32 px | 1.30 | 700 | 居中 |
| 文档副标题 | Microsoft YaHei | 18 px | 1.50 | 400 | 居中 |
| 一级标题 | Microsoft YaHei | 28 px | 1.40 | 700 | 左对齐 |
| 二级标题 | Microsoft YaHei | 22 px | 1.40 | 700 | 左对齐 |
| 三级标题 | Microsoft YaHei | 18 px | 1.50 | 700 | 左对齐 |
| 四级标题 | Microsoft YaHei | 16 px | 1.50 | 700 | 左对齐 |
| 正文 | Microsoft YaHei | 16 px | 1.75 | 400 | 左对齐 |
| 图题 | Microsoft YaHei | 14 px | 1.50 | 600 | 居中 |
| 图内文字 | Microsoft YaHei | 14 px | 1.20 | 400 | 按图形布局 |
| 表题 | Microsoft YaHei | 13 px | 1.40 | 500 | 居中 |
| 表头 | Microsoft YaHei | 13 px | 1.40 | 600 | 左对齐 |
| 表格正文 | Microsoft YaHei | 13 px | 1.45 | 400 | 左对齐 |
| 公式题 | Microsoft YaHei | 14 px | 1.50 | 600 | 居中 |
| 代码文字 | Cascadia Code | 14 px | 1.50 | 400 | 左对齐 |

以上规范已经通过本文开头的 CSS 样式块固定。其中，正文为 `16 px`；表题、表头和表格正文均为 `13 px`。表头字重为 `600`，低于标题字重；表格正文行高为 `1.45`，因此表格在字号、字重和行距上均明显弱于正文。英文业务对象、数据库对象和程序标识符仍按所在文本元素的字号排版，但使用行内代码形式，例如 `Asset`、`Connection`、`task_id`。

## 1.2 绘图约定

1. 上下文图、第 0 层及更深层 DFD、总体流程图和关系流程图统一使用 Mermaid。
2. 每一个 Mermaid 图都必须在 Mermaid 代码块第一行加入初始化配置，统一只设置 `useMaxWidth: true`。初始化配置格式为：

```text
%%{init: {"<Mermaid 图类型配置域>": {"useMaxWidth": true}}}%%
```

其中 `<Mermaid 图类型配置域>` 必须根据实际 Mermaid 图类型替换，不得固定写成 `flowchart`，也不得使用与实际图类型不匹配的配置域。

<p class="table-caption">表 1-2 Mermaid 图类型与初始化配置</p>

| Mermaid 图类型 | 图声明 | 第一行初始化配置 |
|---|---|---|
| Flowchart | `flowchart TB/LR/...` | `%%{init: {"flowchart": {"useMaxWidth": true}}}%%` |
| Sequence Diagram | `sequenceDiagram` | `%%{init: {"sequence": {"useMaxWidth": true}}}%%` |
| State Diagram | `stateDiagram-v2` | `%%{init: {"state": {"useMaxWidth": true}}}%%` |
| Class Diagram | `classDiagram` | `%%{init: {"class": {"useMaxWidth": true}}}%%` |
| ER Diagram | `erDiagram` | `%%{init: {"er": {"useMaxWidth": true}}}%%` |

若后续使用其他 Mermaid 图类型，也必须遵守同一规则：

```text
实际图类型
    ↓
确定该图类型对应的 Mermaid 配置域
    ↓
第一行写入：
%%{init: {"对应配置域": {"useMaxWidth": true}}}%%
```

不得额外加入 `wrap` 等非统一配置；如确有特殊需要，应在对应图的局部设计说明中单独论证。

3. 每张图必须有图编号和图题，编号采用“章节号-本章图序号”，例如“图 7-2”。
4. 图题必须使用普通图题样式，不得使用 Markdown 标题。统一写法为：

```html
<p class="figure-caption">图 7-2 图题</p>
```

## 1.3 公式约定

1. 行内公式使用单美元符号，例如 `$E_1$`。
2. 独立公式使用双美元符号，例如：

```text
$$
\mathrm{Entity}=E_1\land(E_2\lor E_3\lor E_4)\land E_5
$$
```

3. 正式公式不得放入代码块。
4. 不使用 `\[` 与 `\]` 作为公式定界符。
5. 变量下标统一写成 `E_1`、`R_1`；逻辑“与”和“或”统一写成 `\land` 和 `\lor`。
6. 公式必须使用 LaTeX，不使用普通文本模拟数学符号。
7. 需要编号的公式使用“式（章节号-本章公式序号）”，式题采用普通公式题样式：

```html
<p class="formula-caption">式（8-1）实体判断逻辑</p>
```

## 1.4 代码约定

1. 多行代码必须使用带语言标识的围栏代码块，例如 `python`、`sql`、`json`、`yaml`、`mermaid` 或 `text`。
2. 单个标识符、字段名、命令和短代码使用行内代码，例如 `PRIMARY KEY`、`Connection`。
3. 伪代码必须明确标记为 `text` 或在正文中说明“以下为伪代码”；不得使读者误认为它可以直接运行。
4. 代码块统一使用深色背景，颜色为 `#0D1117`；普通代码文字颜色为 `#C9D1D9`。
5. 语法高亮统一采用表 1-3 的配色。Markdown 渲染器应使用 Highlight.js 或 Prism 可识别的语言标识；渲染器不支持高亮时，至少保留代码背景色和普通代码文字颜色。

<p class="table-caption">表 1-3 代码语法高亮配色</p>

| 语法元素 | 颜色 | 十六进制 |
|---|---|---|
| 代码背景 | 深黑蓝 | `#0D1117` |
| 普通文字、运算符和标点 | 浅灰 | `#C9D1D9` |
| 注释 | 灰色 | `#8B949E` |
| 关键字和布尔值 | 红色 | `#FF7B72` |
| 字符串和正则表达式 | 浅蓝 | `#A5D6FF` |
| 数值 | 蓝色 | `#79C0FF` |
| 函数名 | 紫色 | `#D2A8FF` |
| 类型、类名和内置对象 | 橙色 | `#FFA657` |
| 变量、属性和字段 | 绿色 | `#7EE787` |

---

# 2. 设计定位与系统边界

wind-hub 负责工业设备数据采集、分发、存储、控制指令执行和电厂功率控制。Configuration 是配置权威；Contracts 是跨模块 RPC 与消息契约权威；Core 提供协议与基础技术能力。各运行模块独立进程、按统一 OCI 镜像选择角色；Core 和 Contracts 不独立运行。

<p class="table-caption">表 2-1 系统边界及规范归属</p>

| 对象 | 职责 | 规范来源 |
|---|---|---|
| 总体设计 | 模块边界、依赖方向、数据/控制链、源码与测试归属 | 本文 |
| Common 接口 | `CommonService`、通用消息、字段及错误语义 | 《Common 接口设计》与 `src/contracts/common.proto` |
| 专用业务接口 | 模块专用 RPC、输入输出及业务行为 | 所属模块设计与 `src/contracts/<module>.proto` |
| Configuration | SQLite 源表、运行配置装配和配置管理 | Configuration 设计 |
| Core | 工业协议 Client、通信与通用技术能力 | Core 设计 |
| 部署 | Compose、Ubuntu 环境、镜像及工业网络 | 容器化部署设计 |
| 完整联测 | 真实跨模块路径、依赖和证据 | 跨模块测试设计及本文第 9 章 |

---

# 3. 系统架构和角色

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    U["运维 / CLI"] --> CF["Configuration"]
    CF -.->|"类型化运行配置查询"| COL
    CF -.->|"类型化运行配置查询"| EM
    subgraph B["业务模块集群"]
        COL["Collector"]
        SINK["Sink"]
        ST["Storage"]
        EM["EnergyManager"]
        CMD["Commander"]
        GW["Industrial Gateway"]
        DG["Data Generator"]
    end
    CT["Contracts：公共与专用契约"] -.-> COL
    CT -.-> EM
    CORE["Core：工业协议和基础能力"] -.-> COL
    CORE -.-> CMD
    U -->|"Common 查询 / 配置生效"| EM
```

<p class="figure-caption">图 3-1 wind-hub 模块组成与统一依赖</p>

<p class="table-caption">表 3-1 模块职责与边界</p>

| 模块 | 核心职责 | 不承担 |
|---|---|---|
| Configuration | 唯一 SQLite 配置源、受控 CRUD、类型化运行配置 | 业务控制与业务容器启停 |
| CLI | 配置维护、业务容器启停与服务管理 | 直接修改业务内部状态、管理 Configuration 容器 |
| Collector | 工业协议采样、质量标记、NATS 发布 | 现场控制决策、TDengine 直接写入 |
| Sink | NATS 消费；Redis、Gateway G1、Kafka 三路交付 | 将 Kafka ACK 解释为 Storage 持久化 |
| Storage | Kafka 消费、TDengine 宽表持久化、查询与导出 | 使用当前点表重解释历史数据 |
| **EnergyManager** | AGC/AVC/PFR/INR/PVR 控制目标、设备状态与能力、功率分配、控制周期及结果关联 | 自行执行工业协议写入、替代 Commander 的 Fencing/幂等 |
| Commander | 指令准入、幂等、Fencing、审计、路由及执行结果 | 把受理视为设备物理响应成功 |
| Industrial Gateway | 现场协议 Server 与变量空间、G1/G2 工业网络桥接 | 代替 Commander 做控制授权决策 |
| Data Generator | 风光储模型及仿真激励、反馈 | 绕过采集链伪造业务数据 |
| Core / Contracts | 可复用协议能力 / 跨模块消息契约 | 独立容器、业务持久化或业务流程编排 |

外部系统包括真实 PLC/设备、DCEMS、Redis、NATS/JetStream、Kafka、TDengine 和 Docker/工业网络。EnergyManager 与 DCEMS 可以分别产生控制需求，但均必须经过受控下发路径，不直接写入现场执行通道。

---

# 4. 数据与控制通路

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    DG["Data Generator / 现场设备"] --> G2["源 G2 / 协议采集入口"]
    G2 --> COL["Collector"]
    COL --> N["NATS Core / JetStream"]
    N --> SI["Sink"]
    SI --> R["Redis"]
    SI --> G1["Gateway G1"]
    SI --> K["Kafka"]
    K --> ST["Storage"] --> TD["TDengine"]
    G1 --> DC["DCEMS"]
    R --> EM["EnergyManager"]
    CFG["Configuration"] -.-> EM
    DC -->|"工业协议控制需求"| G1
    G1 -->|"受控指令入口"| CM["Commander"]
    EM -->|"gRPC 指令"| CM
    CM -->|"仿真执行"| G2
    CM -->|"现场设备驱动"| PLC["PLC / 设备"]
```

<p class="figure-caption">图 4-1 统一数据三出口及两类控制需求路径</p>

<p class="table-caption">表 4-1 业务通路与可观察完成条件</p>

| 通路 | 关键路径 | 完成证据 |
|---|---|---|
| 实时数据 | 设备/G2 → Collector → NATS → Sink → Redis | 独立读取实际值、源时间与质量 |
| DCEMS 数据输入 | 共用采集链 → Sink → G1 → DCEMS | DCEMS 真实工业协议读取 |
| 可靠历史 | 共用采集链 → JetStream → Sink → Kafka → Storage → TDengine | Storage RPC／SQL 读回持久数据 |
| DCEMS 控制 | DCEMS → G1 → Commander → G2 或现场设备 | 请求状态、执行结果、设备反馈分别验证 |
| **EnergyManager 控制** | Redis 设备状态 + Configuration 配置 + 上位控制目标 → EnergyManager → Commander → G2 或现场设备 | 控制周期、逐机设定值、请求执行状态及后续测量反馈 |

**状态不得混淆：** NATS/Kafka ACK ≠ 最终持久化；Commander 受理 ≠ 执行成功 ≠ 设备实际功率达到目标；配置提交 ≠ 配置生效。EnergyManager 订阅数据须关联完整设备状态、周期中间量、逐机设定值及 Commander 请求结果。

---

# 5. 统一配置模型和数据访问

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    DB[("SQLite：meta / pt / dev / inst / serv / task")] --> CF["Configuration"]
    CF -->|"一次一致性查询"| CFG["类型化 RuntimeConfig"]
    CFG --> COL["Collector / Sink / Storage / Gateway / Commander / DG"]
    CFG --> EM["EnergyManager"]
    CLI["CLI"] -->|"受控变更、CAS"| CF
    CLI -->|"Common.ReloadConfig"| SVC["目标业务 Service"]
    SVC -->|"重新查询"| CF
```

<p class="figure-caption">图 5-1 配置持久权威与运行态生效</p>

<p class="table-caption">表 5-1 配置主题及约束</p>

| 主题 | 主要对象 | 不变量 |
|---|---|---|
| `meta_`、`pt_` | 协议、数据类型、单位、点表及业务映射 | 原始点与业务点的确定性映射 |
| `dev_`、`inst_` | Farm、设备型号、实例、目标端点 | 身份及跨 Farm 引用可校验 |
| `serv_`、`task_` | 服务及任务参数、启用状态 | 期望 enabled 与实际 READY 分离 |
| RuntimeConfig | 每服务一次查询得到的配置闭包 | 单次事务一致、内容摘要稳定、类型化 |
| EnergyManager 配置 | 电厂控制模式、设备能力参数、Commander/Redis 依赖、周期参数 | 配置由统一权威提供，不在模块内部建立第二持久源 |

业务服务以 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 引导；自身持有最后成功生效的内存配置。Configuration 不主动管理业务进程，不将 SQLite 直接暴露给业务模块。无关服务配置变化不应使本服务的 `config_hash` 改变。配置更新不自动表示业务资源已经切换。

---

# 6. 通用业务进程生命周期与接口

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant O as Docker / CLI
    participant S as Business Service
    participant C as Configuration
    O->>S: 进程启动
    S->>C: GetServiceRuntimeConfig
    C-->>S: 类型化配置、revision、hash
    S->>S: 校验及初始化
    O->>S: Common.GetServiceStatus
    S-->>O: READY / DEGRADED / FAILED
    O->>C: UpdateResources
    C-->>O: 事务修订已提交
    O->>S: Common.ReloadConfig
    S->>C: GetServiceRuntimeConfig
    C-->>S: 最新完整配置
    S-->>O: APPLIED / UNCHANGED / FAILED / RESTART_REQUIRED
    O->>S: Common.GetConfig
    S-->>O: 当前实际生效配置
```

<p class="figure-caption">图 6-1 服务启动、配置提交与实际生效</p>

配置提交、Reload 结果、Docker Running、Common READY 与业务执行完成是不同事实。无法安全热切换时返回 `RESTART_REQUIRED`；失败保留旧生效配置，不自动重启。无可用配置时不得报告 READY。

## 6.1 分层职责与状态所有权

<p class="table-caption">表 6-1 模块内职责</p>

| 层次 | 职责 | 禁止行为 |
|---|---|---|
| Domain | 领域对象、规则、不变量 | 直接调用网络、数据库及 RPC |
| Application | 用例、任务编排、配置安全切换 | 依赖具体外部适配器实现 |
| Infrastructure | RPC、协议、消息与持久化 Adapter | 反向定义业务授权与算法规则 |
| Bootstrap | 依赖装配、服务启动与退出 | 承载业务决策 |

## 6.2 Ports & Adapters 适用原则与依赖方向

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

<p class="figure-caption">图 6-2 Ports & Adapters 依赖方向</p>

适用于明确采用该架构的业务模块（包括 EnergyManager）；Core、Contracts、CLI 和工具脚本不因本图强制采用相同结构。只建立实际需要的目录，不制造空抽象。

## 6.3 Ports & Adapters 参考目录结构

```text
src/<module>/
├── domain/
│   ├── entities/
│   ├── value_objects/
│   ├── services/
│   ├── events/             # 按需
│   └── exceptions.py       # 按需
├── application/
│   ├── use_cases/
│   ├── services/
│   ├── ports/
│   └── dto/                # 按需
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/
│   │   └── outbound/
│   ├── persistence/        # 按需
│   └── config/
├── bootstrap.py
└── main.py                 # 适用时
```

## 6.4 公共组件复用与配置边界

<p class="table-caption">表 6-2 公共能力归属</p>

| 公共能力 | 责任归属 | 模块责任 |
|---|---|---|
| 工业协议与通用技术 | `src/core/` | 通过明确的协议/技术适配调用 |
| RPC 和消息类型 | `src/contracts/` | 实现接口、映射业务对象 |
| 配置持久化和装配 | Configuration | 校验、读取、应用最后生效配置 |
| 控制安全、功率算法及业务状态 | 对应业务模块 | 不上移为无业务语义的公共代码 |

## 6.5 统一接口契约与代码组织

<p class="table-caption">表 6-3 接口规范和实现责任</p>

| 对象 | 唯一规范位置 | 模块中允许定义的内容 |
|---|---|---|
| Common RPC 及公共消息 | 《Common 接口设计》、`src/contracts/common.proto` | 各公共响应字段的真实数据来源、取值规则及诊断范围 |
| 模块专用 RPC | 该模块设计、`src/contracts/<module>.proto` | 专用输入输出、状态机、业务错误和副作用 |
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

<p class="figure-caption">图 6-3 公共与专用接口单一权威及生成关系</p>

`common.proto` 不反向导入任何业务 Proto。模块专用 Proto 通过 `import "contracts/common.proto";` 引用 `windhub.common.v1` 类型。Protobuf 源码及自动生成代码均归属 `src/contracts/`，不得在业务模块复制、重定义或手工修改生成物。调整接口须同步检查全部调用方、测试和生成结果。

通用接口全集以《Common 接口设计》为准；包含服务身份、状态、能力、指标、事件、诊断、实际生效配置查询及配置重新加载。业务模块实现适用接口；配置加载结果不代替 Configuration 数据权威。配置变更入口由具有权限的管理方调用，不向业务端开放配置 CRUD。

## 6.6 模块设计书的落实要求

各模块设计只详细规定模块特有业务能力、专用 RPC 和 Common 返回值来源，不再逐项复制公共消息字段号。对于工业数据和控制交互，逐一关联 **DFD 数据流 → 用例 → Application Port → Adapter → 测试场景**；模块变更同步修改相关规范和调用方。

---

---

# 7. 测试与验收

## 7.1 设计与验收追溯

模块设计书负责定义原始需求（UR）、完整业务用例（UC）、可区分的场景分支（SC）及**可观察验收谓词**；测试实现负责选择单元、模块、跨模块或端到端粒度，并登记可执行测试标识。模块设计书不逐函数指定单元测试，不凭现有 pytest 数量确定验收范围。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    UR["原始需求 UR"] --> UC["业务用例 UC"]
    UC --> SC["场景分支 SC：主路径 / 异常 / 边界 / 恢复"]
    SC --> A["验收谓词：输入、可观测输出、不变量"]
    A --> TC["测试 TC / pytest nodeid"]
    TC --> E["执行证据与裁决"]
    TECH["接口、配置、算法与运行契约"] --> A
```

<p class="figure-caption">图 7-1 从设计需求到执行证据的追溯关系</p>

<p class="table-caption">表 7-1 各类成果的唯一责任</p>

| 成果 | 定义位置 | 最小内容 |
|---|---|---|
| UR | 模块设计第 3 章 | 功能、输入、输出、规则、异常、质量约束及来源编号 |
| UC、SC | 模块设计第 4 章 | 一项业务目标可含多个场景；分支具有稳定标识及前后置条件 |
| 验收谓词 | 模块设计测试与验收章 | 受测输入、实际观测、正确结果、禁止行为与证据需求 |
| 测试 TC | 测试源码与测试矩阵 | 执行条件、测试函数/参数化 nodeid、断言和 Fixture |
| 测试记录 | 验收报告 | 源码/配置版本、环境、观测数据、日志及 PASS/FAIL 等裁决 |

同一测试可覆盖多个 UC/SC；一个 UC 亦可由多个测试覆盖。覆盖按**需求和场景分支**计算，不按 UC 或测试函数数量推断。接口、时序、设备安全和数据正确性的专项约束必须能映射到相应场景或补充专项验收谓词。

## 7.2 用例与验收条件

<p class="table-caption">表 7-2 模块设计书的用例验收矩阵</p>

| 字段 | 填写规则 |
|---|---|
| UR／UC／SC | 关联需求、业务用例和主路径/异常/边界/恢复分支的稳定编号 |
| 前置条件与输入 | 配置、运行态、外部依赖、样本、故障注入条件 |
| 观察对象 | RPC 实际响应、消息、设备反馈、持久化结果、资源或运行状态 |
| 验收谓词 | 可确定的数值关系、状态、不变量、误差界限或拒绝/恢复结果 |
| 证据 | 日志、指标、数据读回、抓包、配置快照、追踪 ID 及时间范围 |
| 试验类型 | 功能、性能、可靠性；允许一个 SC 分别产生多种试验 |

模块设计书应覆盖全部适用 UR 和 UC 场景（正常、异常、边界、恢复）；对于未能确定预期业务结果的场景，需求本身尚未闭合。**设计覆盖、测试实现、实际执行、测试通过四个状态分别统计**，不能用已有映射替代测试结果。

## 7.3 测试分类、目录与责任

<p class="table-caption">表 7-3 二维 pytest Marker</p>

| 维度 | Marker | 判定依据 |
|---|---|---|
| 范围 | `unit` | 纯逻辑、局部对象或算法；允许受控替身 |
| 范围 | `module` | 一个模块的完整业务行为及对外接口 |
| 范围 | `cross_module` | 两个及以上正式模块真实协同 |
| 范围 | `e2e` | 真实源至规定终点，独立终点读回与关联证据 |
| 目标 | `functional` | 功能、契约、边界及权限 |
| 目标 | `performance` | 时延、吞吐、并发、容量和资源消耗 |
| 目标 | `reliability` | 故障、恢复、长稳、一致性和控制安全 |

每个可收集的测试实例恰有一个范围 Marker 和一个目标 Marker。协议、网络、真实设备等使用辅助 Marker；Marker 负责分类，目录负责测试归属，两者不相互替代。

<p class="table-caption">表 7-4 测试目录归属</p>

| 目录 | 归属与组织要求 |
|---|---|
| `tests/<module>/unit/` | 各模块单元测试，按算法、类或最小独立行为组织 |
| `tests/<module>/test_<use_case>.py` | 单模块业务用例仅需一个测试文件时，直接置于模块目录 |
| `tests/<module>/uc_<use_case>/` | 同一业务用例需要多个文件时建立，按实际场景拆分，不为单文件建立空目录 |
| `tests/cross_module/` | 两个及以上正式模块之间的真实协同测试，按业务链或协作对象组织 |
| `tests/e2e/` | 完整端到端链路，按数据通路、控制闭环与验收场景组织 |
| `tests/tools/` | 通用工具、脚本及测试辅助工具本身的功能验证 |
| `tests/fixtures/` | 跨多个模块或测试范围复用的 Fixture、环境和数据准备；模块私有 Fixture 留在所属模块内 |

统一目录结构（示例中的文件名表达测试职责，不代表当前仓库已有对应文件）：

```text
tests/
├── collector/
│   ├── unit/
│   │   ├── test_point_conversion.py
│   │   └── test_quality_rules.py
│   ├── uc_collect_device_data/
│   │   ├── test_normal.py
│   │   ├── test_exceptions.py
│   │   ├── test_performance.py
│   │   └── test_reliability.py
│   └── test_manage_collection_tasks.py
├── commander/
│   ├── unit/
│   ├── uc_execute_commands/
│   │   ├── test_normal.py
│   │   ├── test_exceptions.py
│   │   └── test_reliability.py
│   └── test_query_command_results.py
├── energy_manager/
│   ├── unit/
│   │   ├── test_control_target.py
│   │   └── test_power_allocation.py
│   ├── uc_power_control/
│   │   ├── test_normal.py
│   │   ├── test_exceptions.py
│   │   ├── test_performance.py
│   │   └── test_reliability.py
│   └── test_manage_control_service.py
├── cross_module/
│   ├── collector_sink/
│   ├── energy_manager_commander/
│   └── configuration_services/
├── e2e/
│   ├── test_data_pipeline.py
│   ├── test_control_loop.py
│   └── test_reliability.py
├── tools/
│   └── test_configuration_seed.py
└── fixtures/
    ├── configuration.py
    ├── industrial_protocol.py
    └── environment.py
```

模块测试统一位于 `tests/<module>/`，包括 `contracts`、`core` 和业务模块；不再将测试分散在 `src/<module>/t/` 或 `scripts/t/`。实际不存在的模块、用例或通用 Fixture 目录无需预建。模块私有 Fixture 使用本模块 `conftest.py` 或局部 `fixtures/`，跨作用域复用才提升至顶层 `tests/fixtures/`；避免共享 Fixture 隐式改变不相关用例。

业务用例目录只在需要多个文件时建立；其内部可按正常、异常、性能、可靠性场景区分文件，但**不要求为所有测试目标建立文件**。单元测试统一放 `unit/`，不按历史版本、开发阶段或 `current_*` 建目录。`deploy/` 不复制生产源码形成 `deploy/src/`。

目录迁移时同步修改测试导入、`conftest.py` 作用域及 Fixture 引用、pytest 收集路径、Marker 注册、测试矩阵、CI/GitHub Actions 和相关文档；测试迁移不得减少原有断言、场景覆盖或真实链路验收范围。目录是目标规范，不以修改文档代表现有代码已经迁移。

## 7.4 功能验收

<p class="table-caption">表 7-5 功能验收条件</p>

| 类别 | 验收原则 |
|---|---|
| 数值计算 | 已定义输入得到确定输出；给出误差界限、单位、零值及非有限值处理 |
| 接口 | 严格按正式 Proto 输入输出、状态码与副作用裁决；Common 字段只在 Common 接口设计定义 |
| 状态转换 | 合法状态可达、非法转换被拒绝，业务受理不等于最终执行 |
| 异常与恢复 | 每条适用异常分支有独立触发条件及可观测拒绝、降级或恢复结果 |
| 数据与控制安全 | 质量、时序、设备身份和授权不变量始终成立；失败不得伪报成功 |
| EnergyManager | 目标计算可复算，设备状态/可控边界可信，P/Q 共同可行；逐机指令和 Commander 结果可关联 |

功能可定量时应直接给出数值、单位、允许误差、输入规模及测量口径；不可用“及时”“正确”“高效”等词代替可核查的判据。

## 7.5 性能与可靠性量化及能力探索

性能和可靠性要求**尽可能定量**。有明确生产工况、调度周期、设备容量或已批准服务等级目标时，应列出数值、测量窗口和合格条件；尚无可信阈值时，不编造目标，也不以反复调参直至达到任意数值作为验收义务。

<p class="table-caption">表 7-6 性能与可靠性的两类判据</p>

| 类型 | 需求设计 | 测试执行 | 输出裁决 |
|---|---|---|---|
| 已冻结定量目标 | 指标、单位、工况、采样窗、分位数/统计方法、误差与边界 | 在指定条件下测量并比较 | `TARGET_PASS` / `TARGET_FAIL` |
| 尚无可信目标 | 明确指标与工况、测量时间预算、试验范围及停止规则 | 有限次阶梯负载、边界探索和必要瓶颈优化 | `MEASURED`，报告已验证上限、失效边界及限制 |
| 可靠性硬约束 | 禁止错误设备动作、越权、提前 ACK、静默丢失、资源未安全释放 | 故障注入及恢复验证 | 不变量成立与否直接决定合格性 |
| 恢复时间尚无 SLA | 定义故障模型、注入持续时间、检测和恢复时间测点 | 受控故障测试记录检测/恢复用时和影响 | `MEASURED`，不虚构恢复秒数 |

能力探索采用以下闭环，每轮测量和优化均计入**事先约定的总时间预算**；预算由测试计划依据环境、规模及重要性确定，不在通用规范中硬编码统一小时数。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["确定工况、指标、正确性约束和时间预算"] --> B["测量基线并记录环境"]
    B --> C["阶梯提高负载；记录时延、积压与资源"]
    C --> D{"出现失败或资源/时间边界?"}
    D -->|否| C
    D -->|是| E["记录最高合格负载和首次失效条件"]
    E --> F{"预算内存在明确可修复瓶颈?"}
    F -->|是| G["实施有依据的局部优化并复测"]
    G --> E
    F -->|否| H["报告能力曲线、边界、瓶颈和未完成项"]
```

<p class="figure-caption">图 7-2 有时间预算的能力探测与优化流程</p>

能力报告至少提供工况与硬件/软件环境、测试总时长、阶梯负载、吞吐、P50/P95/P99、CPU/RSS、积压和错误率；记载最高**已验证持续满足正确性及资源约束**的负载和首次观察到的失效条件。若未探测到失败边界，明确报告“未触及上限”，不得把最高测试负载称为物理极限。性能改善不得牺牲安全和可靠性；若存在正式业务周期等硬约束，仍按硬约束验收，不能被 `MEASURED` 代替。

在风电采集链，30 台 × 500 点 × 10 Hz 为已定义的业务工况；100 台及 300 台可用于扩展与超载探索，但不得未经实测提升为通用保证值。EnergyManager 应分别记录控制周期、计算、分配、提交、订阅及可靠性恢复的观测分布，正式周期上限以其需求定义为准。

## 7.6 执行证据与验收裁决

<p class="table-caption">表 7-7 验收执行记录与判定</p>

| 项目 | 内容 |
|---|---|
| 执行身份 | UR/UC/SC、测试 ID、准确的 pytest nodeid/参数组 |
| 版本 | 生产 SHA、测试 SHA、镜像摘要、Proto/配置修订与 Seed 哈希 |
| 条件 | 硬件、容器、网络、真实依赖、负载、故障条件、测量时窗 |
| 结果 | 预期谓词、真实观测值、日志/抓包/数据库或设备独立读回 |
| 总账状态 | `PASS`、`FAIL`、`BLOCKED`、`NOT_RUN`、事前批准并说明依据的 `NOT_APPLICABLE` |
| 性能专项状态 | `MEASURED`、`TARGET_PASS`、`TARGET_FAIL`、`INVALID_MEASUREMENT` |

`MEASURED` 表示测量有效且已报告能力，不等于生产目标合格。`BLOCKED`、`NOT_RUN`、跳过和无有效证据均不能计入 PASS。验收分母来源于设计需求及适用场景，不能由现有测试文件反向裁减。

完整 E2E 遵守 `NO_MOCK_FULL_CHAIN`：真实 Data Generator/G2、Collector、NATS、Sink、Redis/G1/Kafka、Storage、TDengine 及适用的 DCEMS、EnergyManager、Commander 控制分支必须由真实服务与通信构成。以同一源事件关联真实末端、控制执行与设备/模型反馈，禁止直接向中间件注入代替业务链路，也禁止以协议客户端模拟 DCEMS 后声称 Vendor 全链路通过。

## 7.7 自动一致性门禁

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    D["设计 UR / UC / SC / 验收谓词"] --> V["覆盖映射检查"]
    T["pytest 收集 / Marker / 参数化 nodeid"] --> V
    C["Proto、生成物、配置与调用方"] --> S["静态与契约检查"]
    V --> R["执行功能、性能、可靠性测试"]
    S --> R
    R --> E["证据与验收总账"]
```

<p class="figure-caption">图 7-3 设计、契约与可执行测试的一致性门禁</p>

门禁核对适用 UR/UC/SC 无遗漏、验收谓词可判定、测试映射可定位、二维 Marker 唯一、pytest 全量收集，以及 Protobuf 字段号、生成物、调用方、配置和测试的一致性。所有必要测试实际执行且通过才可裁定总体验收通过；被环境阻塞时保留分母并明确未验证范围。

---

# 8. 命名规则

## 8.1 通用标识符与文件

<p class="table-caption">表 8-1 标识符与文件命名</p>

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

## 8.2 函数、类与接口

<p class="table-caption">表 8-2 函数动词与明确语义</p>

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

<p class="table-caption">表 8-3 类与接口职责后缀</p>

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

## 8.3 字段、常量与计量单位

<p class="table-caption">表 8-4 字段与单位命名</p>

| 类型 | 规则 | 示例 |
|---|---|---|
| 标识符 | 使用对象名加 `_id` | `farm_id`、`request_id`、`cycle_id` |
| 状态 | 意图和实况分别命名 | `desired_state`、`actual_state` |
| 时间点 | `_at` 后缀，明确时区/时钟源 | `sampled_at`、`created_at` |
| 持续时间 | `_ms` / `_seconds` 后缀；接口统一单位 | `timeout_ms`、`elapsed_seconds` |
| 字节大小 | `_bytes` 后缀 | `max_batch_bytes` |
| 数量与计数 | `_count` 后缀；明确对象 | `pending_count` |
| 速率 | `_per_second` 或单位后缀 | `samples_per_second` |
| 版本 | 区分 Schema、文件、运行配置修订 | `schema_version`、`config_revision` |
| 质量和有效性 | 不使用数值 0 代替未知或缺失 | `quality`、`is_valid` |
| 物理量 | 代码字段与设计公式符号建立一一对应表，字段写明量纲 | `p_set_kw`、`q_set_kvar` |

同一字段跨模块保持相同含义、单位、枚举及缺失语义。常量优先采用业务名加量纲，禁止只使用 `LIMIT`、`TIMEOUT` 等不明确标识符。

## 8.4 测试及契约命名

<p class="table-caption">表 8-5 测试、接口和生成文件命名</p>

| 对象 | 规则 | 示例 |
|---|---|---|
| 功能测试 | `test_<subject>.py` 或 `test_<subject>_<condition>.py` | `test_control_cycle.py` |
| 性能测量 | `<subject>_benchmark.py`；测试函数可由 pytest 收集 | `allocation_benchmark.py` |
| Fixture | `conftest.py` 或 `<resource>_fixtures.py` | `gateway_fixtures.py` |
| Proto 源文件 | 全部在 `src/contracts/`；公共为 `common.proto` | `src/contracts/energy_manager.proto` |
| 模块专用 Proto | `import "contracts/common.proto";` 复用公共消息 | `windhub.common.v1.Empty` |
| 生成代码 | 统一位于 `src/contracts/`，保留生成器命名 | `common_pb2.py` |
| RPC / Message | `PascalCase`，RPC 以动作命名 | `GetServiceStatus`、`SetControlTargetRequest` |
| Proto 字段 | `snake_case`；同义字段保持同名同单位 | `request_id`、`config_hash` |
| 用例与测试身份 | `UR`、`UC`、`SC`、`TC` 各有稳定编号 | `EM-UC-001`、`EM-TC-001-01` |

变更公共接口或命名时同步核对所有调用方、Protobuf 编译与生成代码、测试、配置及文档；不得保留无使用者的旧实现和兼容别名。
