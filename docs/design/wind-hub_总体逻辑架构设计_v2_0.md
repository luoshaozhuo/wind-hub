<h1 class="title">wind-hub 总体逻辑架构设计</h1>

<p class="subtitle">v2_0 · 20261205 · 宽表重构设计 · 20261127 实现状态与验收边界勘误</p>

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
  - 1.1. 字体约定
  - 1.2. 绘图约定
  - 1.3. 公式约定
  - 1.4. 代码约定
- 2. 设计定位与系统边界
- 3. 系统架构和角色
  - 3.1. 系统边界内外的资源与实体
- 4. 数据与控制通路
  - 4.1. 系统主要数据链与控制链
- 5. 统一配置模型和数据访问
  - 5.1. Configuration 对象及用途
- 6. 通用业务进程生命周期与接口
  - 6.1. 分层职责及状态所有权
  - 6.2. Ports & Adapters 适用原则与依赖方向
  - 6.3. Ports & Adapters 参考目录结构
  - 6.4. 公共组件复用与配置边界
  - 6.5. 模块设计书的落实要求
- 7. 容器部署与工业网络
- 8. 安全与故障语义
- 9. 测试与验收：自动化测试体系
  - 9.1. 目标、责任与权威
  - 9.2. 二维 pytest 分类
  - 9.3. 冻结目录和归属
  - 9.4. 用例 ID 与双向追溯
  - 9.5. 验收分母、证据与状态
  - 9.6. CI 选择与强制校验
  - 9.7. 基于实测的性能与可靠性设计目标
  - 9.8. 测试结构与命名不变量
  - 9.9. 用例覆盖与自动门禁
  - 9.10. 部署源码目录边界
  - 9.11. 设计和代码符合性准入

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

本设计定义 wind-hub 的统一模块职责、允许的跨模块依赖、配置控制面与工业业务数据面。运行模块包括 Configuration、CLI、Collector、Sink、Storage、Commander、Industrial Gateway、Data Generator；Core 和 Contracts 为进程内公共库与协议，不独立运行容器。Web Server/Web Admin 不属于本架构范围。

Configuration 独立 Docker 容器保存唯一的 SQLite 当前配置，以规范化源表和只读 View 经 gRPC 提供完整运行配置。CLI 是独立容器，只负责配置维护及**业务容器**部署/显式 Reload，不管理 Configuration 进程生命周期。各业务 Service 使用两个最小 Bootstrap 参数取得配置，仅保留一份当前生效内存配置；配置提交、模块 Reload、生效运行健康与实际业务执行结果分别观察。

公共数据链为 Data Generator→源 Gateway Task→Collector→NATS/JetStream→Sink，末端分别连接 Gateway1→DCEMS、Redis、Kafka→Storage→TDengine，DCEMS 控制需经 Gateway/Commander/目标 Gateway/模型执行形成真实物理反馈闭环。逻辑模块和协议/消息规则分别由各业务模块设计及 Contracts 定义，容器安装和网络由容器化部署设计定义，Configuration 源表/ER 与约束由 Configuration 设计定义。

---

# 3. 系统架构和角色

wind-hub 由 Configuration、CLI、Collector、Sink、Storage、Commander、Industrial Gateway、Data Generator、Core、Contracts 组成。全部运行模块分别以容器进程运行；Core 与 Contracts 是进程内公共库，不单独部署。各 wind-hub 容器使用同一 OCI 镜像，命令入口选定角色。

<p class="table-caption">表 3-1 系统模块职责与管理边界</p>

| 角色 | 持久权威或主要职责 | 管理边界 |
|---|---|---|
| Configuration | 结构化 SQLite 配置、完整运行配置组装、文件备份/恢复 | 运维独立 Docker/Compose 项目 |
| CLI | 配置 CRUD、业务容器选择性及一键启动、业务 Reload、状态观测 | 不创建/重启/停止 Configuration |
| Collector | 设备协议采样、质量与 NATS Realtime/JetStream Reliable 发布 | 一份当前内存配置，按 Task 启用 |
| Sink | NATS 消费，按 Delivery 分发到 Gateway1、Redis、Kafka | 按目标保证背压、ACK/DLQ |
| Storage | Kafka 消费和 TDengine 宽表读写、查询/聚合/导出 | 单实例服务多个 Farm |
| Commander | 工业控制准入、路由、Fencing、审计、执行结果 | 命令结果与协议受理区分 |
| Gateway | 协议 Server 监听、工业变量空间；主动协议 Client 由 Core 适配 | G2/G1 是 Service/Task 配置角色 |
| Data Generator | 风光储物理模型、场景、仿真控制输入与数据输出 | 模型状态与配置状态分离 |

## 3.1 系统边界内外的资源与实体

<p class="table-caption">表 3-2 外部实体、存储与责任边界</p>

| 对象 | 交互与数据 | 系统责任边界 |
|---|---|---|
| 操作人员与 CLI | 服务状态、配置、启动、Reload、诊断 | Configuration 独立运维；CLI 只管理业务容器 |
| 现场 PLC 或物理设备 | ADS/Modbus/IEC104 数据与控制 | 数据必须通过正式工业协议及受控驱动获取 |
| DCEMS | 经 G1 Modbus TCP 读取状态、写入控制需求 | 外部 Vendor；内部缺陷隔离标识，不修改其服务镜像 |
| Configuration SQLite | `meta_/pt_/dev_/inst_/serv_/task_` 与 View | 唯一业务配置持久化权威 |
| NATS / JetStream | 实时采样和可靠消息、PubAck | 接收确认不代表 Sink/Storage 已落地 |
| Redis | Realtime 最新值 | 非可靠历史存储 |
| Kafka | 可靠历史设备记录及 Offset | Producer ACK 不代表 TDengine 持久化 |
| TDengine | Storage 宽表行、质量、版本化历史 | Storage 对持久确认、查询和恢复负责 |
| Docker 与工业网络 | 容器、Bridge/macvlan、端口和 DNS | 物理部署与协议网络隔离须可核验 |


# 4. 数据与控制通路

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  DG["Data Generator"] --> SRC["源 Gateway Task"]
  SRC --> COL["Collector"]
  COL --> N["NATS Core / JetStream"]
  N --> S["Sink"]
  S --> G1["Gateway1 工业协议输出 Task"]
  G1 --> DC["DCEMS Server"]
  S --> R["Redis"]
  S --> K["Kafka"]
  K --> ST["Storage"]
  ST --> TD["TDengine"]
  DC -->|"控制写"| G1
  G1 --> CMD["Commander"]
  CMD -->|"仿真：Gateway G2"| EX["G2 → DG"]
  EX --> DG
  CMD -->|"真实电厂：设备协议驱动"| PLC["真实 PLC"]
  PLC -.->|"真实设备测量经源采集"| SRC
```

<p class="figure-caption">图 4-1 统一采集、三出口和控制闭环</p>

源 Gateway2 Task 与 Gateway1 输出 Task 是两套**逻辑隔离**的工业变量空间和协议任务。Gateway2 接设备现场网 `device_field`，Gateway1 接 DCEMS 所在 `plant_control`，二者均接管理 Bridge。DCEMS 对外测量读取与 AGC/AVC/PFR 控制指令统一使用 Gateway G1 的固定 Modbus TCP 变量及寄存器契约，不再有独立的 DCEMS SCADA Redis 业务数据同步入口。G1 是唯一受控工业入口；控制由 Commander 授权、Fencing 并执行。本地仿真经 G2→Data Generator 执行，真实电厂由 Commander 的正式设备协议驱动直接写 PLC，不走 DG。不能以 G2 执行事件冒充 G1 入口证据，也不允许两个 Modbus Server 互相当作主动写客户端。

DCEMS 首次从 `third_party/dc-ems/app/server/data.json` 初始化业务数据库，固定 `emsPoint`、`turbPoint` 与 `edgeaddrset` 变量契约，设备实例数和每台 G1 监听端口可调整；DCEMS 目标 hostname 固定为 `gateway-g1`。wind-hub 的 `deploy/windhub_configuration.sqlite3` 预置同一 Modbus PointSet/PointTable，风机数量变化只调整实例及其 Task 引用，不重新定义工业地址。修改模板不代表已有数据库自动被重写，已运行场站必须保护现有业务数据。

Kafka 是 Storage 的可靠传输中间层，不是最终历史数据终点；TDengine 的真实物理落地和正式查询才完成历史出口。Redis 为独立最新值出口。三个末端共享一条真实 Generator/Collector/Sink 前置数据链，不得分段拼接模拟 E2E。

## 4.1 系统主要数据链与控制链

<p class="table-caption">表 4-1 数据链路、责任边界与最终证据</p>

| 通路 | 实际路径 | 最终观测与判定 |
|---|---|---|
| 真实设备测量 | PLC/设备 → 源 Gateway → Collector → NATS → Sink | 独立协议读回、采样身份、质量和时间 |
| DCEMS 数据输入 | 公共采集链 → Sink → G1 → DCEMS | DCEMS 真实 Modbus TCP 读取 |
| Redis 实时输出 | 公共采集链 → Sink → Redis | 独立客户端读回最新值，不承诺全历史 |
| 可靠历史归档 | 公共采集链 → JetStream → Sink → Kafka → Storage → TDengine | SQL/Storage RPC 实际持久化读回 |
| DCEMS 控制执行 | DCEMS → G1 → Commander → G2/PLC → 设备物理状态 | 指令受理、执行结果和新测量反馈分别观察 |
| 仿真物理反馈 | Commander → G2 → Data Generator 模型 → 源 G2 → Collector | 真实模型状态变化，不能绕过采集写数据库 |

<p class="table-caption">表 4-2 允许的跨模块依赖方向与禁止行为</p>

| 模块 | 允许依赖 | 禁止行为 |
|---|---|---|
| Core | Python 标准库、通用驱动与基础设施 | 反向引用具体业务模块 |
| Contracts | Proto 和独立传输类型定义 | 将具体业务持久化实现写进通用线协议 |
| Configuration | SQLite、公共 gRPC 契约 | 主动启动/Reload 业务进程、向业务广播配置 |
| CLI | Configuration、Common、业务 RPC、Docker API | 直接写业务 SQLite、控制 Configuration 容器 |
| Collector | Core 工业驱动、Configuration、NATS | 实现 Commander 控制或直接写 TDengine |
| Sink | NATS、Configuration、Gateway/Redis/Kafka 适配器 | 将 Kafka ACK 当成 Storage 落地确认 |
| Storage | Kafka、Configuration、TDengine | 禁止以当前 PointTable 重解释历史记录或覆盖历史结构身份 |
| Gateway / Commander | 工业协议、正式控制 RPC、Configuration | 越权控制、跨设备错映射、伪造设备成功 |
| Data Generator | 物理模型、Gateway 工业协议与 Configuration | 绕过真实链路直接写末端设备反馈 |


# 5. 统一配置模型和数据访问

Configuration 使用 SQLite，唯一结构版本为 `meta_db_version.version = 1.0.0`；当前全局写修订在 `meta_config_revision`，当前 PointTable 按名称定义，不含独立 `pt_table.version` 字段；采集时的设备/点映射结构身份由消息和 Storage 侧持久映射保证。所有持久配置属于 `inst_`、`meta_`、`dev_`、`pt_`、`serv_`、`task_` 六组源表。Configuration 通过只读 View 组装完整的结构化运行配置，一次查询使用同一个 SQLite 读事务。

业务模块冷启动仅从 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 获取自身当前配置；角色由容器命令固定。运行时持有一份生效内存配置，不访问业务 YAML、直接连接 SQLite 或持久化配置快照。CLI 和 Configuration 是唯二有独立 Bootstrap YAML 的运行模块，均放在 `deploy/`。

Farm、Service、Task 的 enabled 是**期望状态**；单 Farm Task 许可为三者合取，多 Farm Storage 使用 `serv_storage_farm`。启用状态不代表实际任务 READY；禁用 Farm 不能删除历史数据或丢失可靠消费确认责任。

**运行配置与测试数据的复用**：`deploy/windhub_configuration.sqlite3` 是唯一可发行的标准配置种子。测试部署与生产部署使用各自独立的运行库副本和容器网络，不能共用活动数据库或相互更新；每轮容器化验收先确认专用测试 Docker Host 并清空其全部容器及测试持久化状态，再重新构建、初始化、部署与生成当前 SHA Manifest；不再针对每个测试用例复制完整 `serv_*`、`task_*`、`meta_*`、`pt_*` 配置。通常复用一套 Service/Task 拓扑，允许按 Farm、Device Model、Device Instance ID 区分必要的测试设备及现场设备。测试工况选择由 pytest 参数/Fixture 管理，不成为第二套 Configuration 数据模型。设备、点表、Service、Task 等 ID 不以配置版本号作为身份的一部分；仅保留真正的数据库结构版本和业务语义版本字段。具体键、唯一性与命名约束见 Configuration Service 设计 v1_38。

**配置技术边界**：Configuration 及业务模块仅通过受约束 SQLite CRUD 与类型化 RuntimeConfig 协作；CLI 同时提供 Typer 单命令与交互模式，`help` 从相同命令树获取，不构建另一套命令执行器。统一 OCI 的服务进程装配入口属于独立组合根，而非 CLI 应用层，跨服务导入不进入核心业务包。具体运行模式见 CLI 设计 v1_68。

## 5.1 Configuration 对象及用途

<p class="table-caption">表 5-1 当前配置源表主题与运行边界</p>

| 数据主题 | 代表对象 | 配置用途 |
|---|---|---|
| `meta_` | 协议、数据类型、单位、结构版本与配置修订 | 全局身份、基础类型和检查约束 |
| `pt_` | PointTable、协议点、业务点及映射关系 | 原始协议点与业务点的确定性转换 |
| `dev_` | Farm、Group、Device Model | 场站组织、设备型号和模板 |
| `inst_` | Device、Sink、Broker、工业协议端点 | 设备和目标资源实例 |
| `serv_` | Collector、Sink、Commander、Gateway 等服务 | 服务使能、实例和运行参数 |
| `task_` | Collector、Delivery、Gateway、Commander、Generator Task | 独立任务期望状态及资源关联 |
| 只读 View | Service、设备、点表及任务组合视图 | `GetServiceRuntimeConfig` 的一致性装配 |
| Configuration 管理 RPC | `UpdateResources`、Database Export/Restore | 受权限及 CAS 约束的事务维护，不自动 Reload |

# 6. 通用业务进程生命周期与接口

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant D as Docker
  participant B as Business Service
  participant C as Configuration
  participant CLI
  D->>B: serve role + SERVICE_ID + CONFIGURATION_ENDPOINT
  B->>C: GetServiceRuntimeConfig
  C-->>B: typed config + revision + hash
  B->>B: validate + initialize active Task resources
  B-->>CLI: Common.GetServiceInfo / GetServiceStatus
  CLI->>C: UpdateResources
  C-->>CLI: committed revision
  CLI->>B: ServiceConfigControl.ReloadConfig
  B->>C: GetServiceRuntimeConfig
  B-->>CLI: APPLIED / UNCHANGED / FAILED / RESTART_REQUIRED
```

<p class="figure-caption">图 6-1 Docker 生命周期、配置提交与显式生效</p>

Config 的写入提交、业务 Reload 生效、Docker Running、Common READY 与控制命令 APPLIED 是五个独立状态。重载按目标 Service 的 `config_hash` 判断实际内容变化；不因无关全局 revision 更新重建资源。临时准备新配置不形成第二套持久有效配置。不可热切换变更返回 RESTART_REQUIRED，由运维显式重启；Config 文件恢复不触发任何业务 Reload。运行中 Configuration 断联时保持已生效配置，冷启动无配置则不能 READY。

Info 只含 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id；Status 含 health、runtime_state、dependencies、observed_at、已生效 config_revision/config_hash/config_loaded_at、last_reload_result/message。Configuration 仅实现 Common，不注册业务 Reload。

## 6.1 分层职责及状态所有权

<p class="table-caption">表 6-1 Domain/Application/Infrastructure 的责任划分</p>

| 层次 | 负责内容 | 不应承担 |
|---|---|---|
| Domain | 设备/采样/命令/Delivery 的不变量、状态与业务规则 | Socket、数据库或 gRPC 传输细节 |
| Application | 用例协作、任务生命周期、配置安全切换与可靠性策略 | 直接嵌入第三方协议细节和具体数据库驱动 |
| Infrastructure | Configuration gRPC、工业协议、NATS、Kafka、TDengine 和网络适配 | 反向定义业务控制准入策略 |
| 进程组合根 | RuntimeConfig 校验、资源装配、启动/关闭与依赖健康 | 重复维护业务配置持久化权威 |


## 6.2 Ports & Adapters 适用原则与依赖方向

**仅对明确采用 Ports & Adapters 架构的业务模块适用**。Collector、Commander、Industrial Gateway、Data Generator、Sink Service 按各自设计采用该架构；Core、Contracts、CLI、Web Server、Web Admin 和工具脚本不因本章而必须采用它。其他模块以其自身设计和实际职责组织目录。

对已采用 Ports & Adapters 的业务模块，内部以 **Domain / Application / Infrastructure** 三个逻辑层组织。Ports 属于应用核心所拥有的依赖契约；Adapters 属于 Infrastructure 的具体实现，不额外建立与三层并列的顶级 Ports/Adapters 层。模块可以按实际职责精简目录，不得创建空目录或没有使用者的抽象层。CLI、Contracts 及简单工具不强制套用业务领域分层。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    subgraph I["Infrastructure — 外围技术实现"]
        IN["Inbound Adapters<br/>gRPC / 消息 / 协议入口"]
        OUT["Outbound Adapters<br/>数据库 / 协议 / 消息目标"]
        BOOT["Bootstrap<br/>依赖装配与进程生命周期"]
    end
    subgraph A["Application — 用例与接口"]
        UC["Use Cases / Application Services<br/>流程、事务、幂等、协调"]
        PORT["Ports<br/>依赖抽象接口"]
        DTO["DTO / Commands / Queries<br/>用例输入与结果"]
    end
    subgraph D["Domain — 领域核心"]
        ENT["Entities / Aggregates"]
        VO["Value Objects / Domain Services / Rules"]
    end
    IN -->|"调用用例"| UC
    UC -->|"执行领域规则"| ENT
    UC -->|"执行领域规则"| VO
    UC -->|"调用依赖接口"| PORT
    OUT -.->|"实现"| PORT
    UC --> DTO
    BOOT -.->|"装配"| IN
    BOOT -.->|"装配"| OUT
```

<p class="figure-caption">图 6-2 Ports & Adapters 内部逻辑分层（实线为调用，虚线为实现/装配）</p>

Domain 不依赖 Application 或 Infrastructure；Application 依赖 Domain 和自身拥有的 Ports，不直接导入具体 Infrastructure；Infrastructure 实现 Ports。Bootstrap 是组合根，不承载业务决策。外部 Proto DTO 在适配层转换，不作为领域实体。

## 6.3 Ports & Adapters 参考目录结构

以下为推荐逻辑结构；只有存在对应职责才创建子目录。多个简单对象可以合并为同层模块，不能跨越依赖边界。

```text
src/<module>/
├── domain/
│   ├── entities/            # 实体与聚合
│   ├── value_objects/       # 值对象、标识及枚举
│   ├── services/            # 跨实体的纯领域规则
│   ├── events/              # 领域事件（按需）
│   └── exceptions.py        # 领域异常（按需）
├── application/
│   ├── use_cases/           # 命令、查询及业务用例
│   ├── services/            # 用例组合与运行协调
│   ├── ports/               # 对外部资源的抽象接口
│   └── dto/                 # 用例输入和结果（按需）
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/         # RPC、订阅、协议 Server 入口
│   │   └── outbound/        # 协议 Client、消息发布、外部存储
│   ├── persistence/         # 数据访问和事务实现（按需）
│   └── config/              # 专属 Service Schema / 配置技术解析
├── bootstrap.py             # 装配入口（名称可按现有工程惯例）
└── main.py                  # 进程入口（适用时）
```

**适用范围**：仅采用 Ports & Adapters 的业务模块按上方职责归属入口、用例、端口、适配器；不据此要求其他模块新建 `domain/`、`application/ports/` 或 `infrastructure/adapters/`。**全仓命名规则**：项目内 Python 源文件、测试文件和内部模块/函数名不得携带历史设计版本号（例如 `v1_schema.py`、`v2_server.py`、`load_gateway_v1`）；按正常语义使用 `schema.py`、`server.py`、`load_gateway`，重命名时同步修改全部静态/动态导入、测试、配置、文档与打包入口，不保留兼容别名。正式 Proto package（如 `windhub.gateway.v1`）、HTTP API 的 `v1/` 路由目录、`schema_version` 和 `file_version` 不受此规则约束。目录示例仅是所采用架构的**参考目标，非现行代码状态**；目录变更须同步检查全部调用方、测试、配置和打包入口。CLI 使用命令工具架构，不强制引入 Domain/Ports/Adapters 三层，但仍必须仅依赖正式 RPC、公共能力，不得引用业务 Service 内部实现。

`domain/entities` 只放有稳定身份的领域对象；无实体身份、以值相等定义的对象归 `value_objects`。Domain Service 仅承载不归属于单一实体的领域规则；涉及外部 I/O 和步骤编排的逻辑归 Application。`application/ports` 以业务能力命名，如 `RuntimeConfigurationPort`、`ProtocolWriterPort`，不以某数据库厂商命名。`infrastructure/config/` 的 运行配置 DTO 与技术校验模型 是技术配置模型，不等于 Domain Value Object；生效后的业务模型按职责映射。

## 6.4 公共组件复用与配置边界

共享领域原语及协议技术能力由 Core 的正式公共接口提供；业务特有状态、用例和安全规则由所属模块负责。Configuration 独占 SQLite 配置写入，业务模块通过正式 gRPC 获取 RuntimeConfig；适配层解析和验证配置，Application 负责受控生效，Domain 不访问配置服务或持久化配置。禁止恢复本地配置仓储、发布候选和配置广播。

## 6.5 模块设计书的落实要求

**采用 Ports & Adapters 的业务模块**需在设计书中列明实际 Domain 对象、Application 用例及 Ports、Infrastructure Adapters、模块特有目录、依赖方向和业务配置应用方式。每种业务输入、输出和协议必须有“DFD 流—负责模块—Application 用例—Port—Adapter—验收场景”逐项对应关系；模块需求章节先明确支持的目标及通道，不得在实现章才临时决定。不得重复定义总体架构的三层原则。不采用 Ports & Adapters 的模块按明确职责、实际代码结构、公共接口和静态依赖组织；无需额外构造 Port/Adapter 或空层级。

# 7. 容器部署与工业网络

唯一 `deploy/compose.yaml` 包含所有容器及参数，允许运维注释/服务选择裁剪；`release/` 包含除第三方镜像之外的风电软件部署物和 Ubuntu 离线基础安装依赖。运维单独启动 Configuration 项目，CLI/手动 Docker 管理业务项目，`deploy up --all` 不包含 Configuration；CLI 自身可为临时容器。业务服务仅在当前必要 Task 的实际依赖健康后 READY。

`windhub` bridge 承载配置/管理 gRPC、内部消息通信和 Docker DNS；工业协议任务使用 G2/G1 对应 macvlan，业务设备仍通过 IP/port 连接。中间件可以 Internal（受管）或 External（只连接，不启停）；持久卷只保存 SQLite、消息队列、可靠投递、审计、TDengine、必要模型记录，业务配置不挂载快照目录。DCEMS 作为独立第三方系统，其源码/镜像保持不变。

# 8. 安全与故障语义

没有配置可用时，新业务进程退出或保持不就绪；已运行的业务进程继续使用自己的内存配置并按实际业务依赖保持健康。控制命令执行遵守 Gateway 受控入口、Commander Fencing/审计/幂等和请求级最终完成证据。可靠数据从 JetStream/Kafka 消费至 Storage 实际落地期间保留重放及 ACK 安全；实时 Redis 允许在定义规则内最新值覆盖但不冒充可靠历史。

管理/工业 gRPC 不直接暴露公网；Docker Socket 仅授予受控 CLI 运行环境。当前不引入第二套凭据/证书配置仓库。服务指标必须按模块与任务真实输出，既不能用 Docker Running 假定业务 READY，也不能把协议 ACK 冒充物理执行完成。


# 9. 测试与验收：自动化测试体系

## 9.1 目标、责任与权威

本章是 wind-hub 测试分类、目录、追溯与验收制度的唯一权威。各模块设计的业务用例章节定义用例与验收条件（具体章号以各文档目录为准）；跨模块测试设计定义协同及完整端到端测试场景。正式需求决定验收分母，测试实现不能反向决定需求。测试工具不取代生产模块，不允许借助 Mock/旁路注入取得真实端到端 PASS。

## 9.2 二维 pytest 分类

<p class="table-caption">表 9-1 二维 pytest 分类</p>

| 维度 | 唯一 Marker | 判定标准 |
|---|---|---|
| 范围 | `unit` | 函数、类、纯算法或最小独立行为；允许受控依赖替身 |
| 范围 | `module` | 单个业务模块内部完整用例，真实模块边界，依赖可隔离 |
| 范围 | `cross_module` | 两个及以上正式模块真实协同，但未贯通规定的完整业务终点 |
| 范围 | `e2e` | 从真实源激励至规定最终输出，含真实公共上游与独立末端观测 |
| 目标 | `functional` | 正确性、契约、权限、异常拒绝及业务语义 |
| 目标 | `performance` | 吞吐、容量、端到端时延、积压和资源消耗 |
| 目标 | `reliability` | 故障、安全收敛、恢复、重启、一致性及长稳 |

每个可收集 pytest 测试项（包括参数化实例）必须且只能标注一个范围和一个目标。辅助 marker 可标记 `ads`、`iec104`、`modbus`、`real_service`、`hardware`、`docker`、`network`、`root`、`fault_injection`、`reload`、`security`；只在有真实选择需求时注册其他辅助属性。辅助 marker 不承担测试分类、用例 ID 或目录定位职责。辅助 marker 名称不得与已安装 pytest 插件的参数化 marker 冲突；例如 `timeout` 由 pytest-timeout 保留，必须按插件语法使用 `pytest.mark.timeout(None)`（或合法超时值），不得作为无参数的普通专题标记。旧 `component`、`contract`、`integration`、`system`、`soak`、`capacity` 不再用作正式范围/目标分类；容量与长稳分别属于 performance 与 reliability，实际迁移前保留原测试的可执行性并建立等价映射，不先删除旧 marker。

## 9.3 测试目录目标结构与归属

各模块自身拥有 `t/` 测试目录；各独立工具脚本的测试集中于 `scripts/t/`，顶层 `tests/` 仅保留跨模块与全链路端到端测试及其局部公共支持文件。业务测试按正式用例及功能域组织，不按开发阶段、代码包、执行类别建目录；测试范围和目标由第 9.2 节二维 Marker 标注。

```text
src/
├── core/t/
├── contracts/t/
├── configuration_service/t/
├── collector/t/
├── commander/t/
├── sink_service/t/
├── storage_service/t/
├── industrial_gateway/t/
├── data_generator/t/
└── cli/t/
scripts/
└── t/                         # 各工具脚本用例、参数和集成行为
tests/
├── cross_module/              # 协同接口、交付链、配置与控制分段
│   ├── fixtures/
│   └── support/
└── e2e/                       # 三出口、真实 DCEMS、部署、容量、长稳
    ├── fixtures/
    └── support/
```

不要求立刻建立所有空目录，按实际被测模块和用例创建。每个 `t/` 包含模块功能测试、必要的单元断言、性能和可靠性用例；Local Fixture 放本模块 `t/conftest.py` 或 `t/fixtures/`，避免与跨模块集成的 Fixture 混用。顶层 `tests/` 不容纳任何模块专属测试、`current_*`、历史版本或阶段性测试树。

**设计与现状边界**：上述是用户已批准的测试组织目标。若当前 main 仍将模块用例保存在顶层 `tests/<module>/`，属于代码迁移差异；文档不伪称这些文件已完成迁移。修改路径时必须同步 pytest 收集、nodeid、Fixtures、CI 选择器、静态门禁、正式追溯矩阵及调用方；实际改动与回归由独立代码任务处理，不能靠修改设计文档冒充完成。

## 9.4 用例 ID 与双向追溯

设计用例 ID 使用 `<MODULE>-UC-<NNN>`，测试用例 ID 使用 `<MODULE>-TC-<NNN>-<NN>`；跨模块与全链路分别使用 `XMOD-UC/TC`、`E2E-UC/TC`。已冻结的 `E2E-01..10`、`CTRL-01..10` 可作为稳定场景 ID，不强制重编号，但必须在追溯矩阵中关联对应设计用例与 pytest nodeid。单个设计用例可以映射多个测试项；每个必测测试项必须有合法设计用例映射，允许测试项覆盖多个设计用例，但不得因此重复计数。

正式用例至少明确：ID、需求/约束、前置与输入、执行事件、可观察行为、拒绝/异常分支、验收谓词、环境前置、范围与目标。记录的可观察行为必须给出**实际产生的业务事件、状态或数据**；验收谓词则说明对这些观测值的精确判断，两项允许同一表格单元分句表达但不得混为未经验证的断言。性能用例明确工况、并发、测量时长、采样窗口、监测量和统计方法，优先开展实测以建立硬件/软件环境对应的能力曲线及可复核基线；可靠性用例明确故障模型、注入时刻、故障持续时间、恢复行为和完整性/控制安全不变量。可靠性不变量逐项适用性裁定：涉及持久数据、可靠消息或配置事务时必须验证完整性；涉及控制指令、执行授权或设备动作时必须验证控制安全；涉及进程、连接、文件句柄或网络生命周期时必须验证资源释放。仅当测试范围完全不涉及相应对象时，才允许在用例定义阶段标明 `NOT_APPLICABLE` 及证据理由，不能在运行失败后豁免。性能目标由实测数据、运行需求及资源余量共同确定，不要求在首次基线测量前人为指定吞吐、CPU、RSS、P95/P99 或固定恢复秒数。没有量化性能目标时可以判定“测量有效”，但不得将它自动等同于“达到生产性能目标”。已经正式冻结的既有验收阈值不得在 D10 复测时追溯修改。

## 9.5 验收分母、证据与状态

必测分母从版本化设计用例及批准的测试矩阵生成，禁止仅扫描现有测试文件生成分母。分别统计：(1) 设计覆盖：有有效、可执行且可观察的映射；(2) 执行覆盖：实际运行且证据有效；(3) 通过情况：通过正式验收谓词。所有必测项保留 `PASS`、`FAIL`、`BLOCKED`、`NOT_RUN` 状态；`SKIP` 归入未执行/阻塞原因，不计 PASS；仅有执行前批准的不适用项可标 `NOT_APPLICABLE` 并保留完整分母审计记录。总体 PASS 要求全部适用必测用例实际执行并 PASS，不能因环境缺失删除分母。

完整 E2E 强制 `NO_MOCK_FULL_CHAIN`：DG、G2、Collector、NATS/JetStream、Sink、Redis、G1/Modbus、Kafka、Storage、TDengine、Commander 与 DCEMS Vendor 在其对应场景中均为真实生产进程、真实通信和真实数据。不得使用 Mock/Fake/Stub、直接向任一中间件注入替代业务数据、测试协议客户端代替 Vendor 控制或跳过任一正式链路环节。测试需保存进程/容器身份和镜像 digest、网络连接与协议抓包、DG 激励 run_id/sequence、三出口读回和 DG 控制后的物理反馈；缺一环节不得判完整链路 PASS。单模块测试可依规定使用 Mock。

每条证据至少记录设计与测试 ID、pytest nodeid、源 SHA、测试代码 SHA、镜像摘要、运行配置/种子哈希、环境依赖及版本、时间窗口、实际命令、预期/观测值、日志/抓包/数据库读回路径、状态与阻塞原因。真值与观测必须独立，三出口使用同一源 run_id 的可追踪激励。DCEMS 授权缺失时相关用例 BLOCKED，不能以协议模拟或 Redis/TDengine 成功替代。

## 9.6 CI 选择与强制校验

CI 首先完成测试收集和二维 marker 唯一性校验、nodeid 与设计矩阵互检、必测缺失检测；再按受影响模块选择 `unit/module` 和相关 `cross_module/e2e`，正式验收按批准的完整矩阵执行功能、性能、可靠性测试。辅助 marker 仅用于环境前置筛选，不改变必测分母。每轮输出机器可读测试清单、实际执行结果、未运行原因、设计覆盖与验收裁决。

测试文件、公共接口或业务用例发生变更时，须核对前后 nodeid/参数化实例、用例 ID、断言、环境依赖和验收阈值，并同步更新 CI、GitHub Actions、pytest 注册、Fixture、support 与正式设计矩阵。任何目录调整不得减少测试覆盖，也不得更改既定完整 E2E 验收条件。


## 9.7 基于实测的性能与可靠性设计目标

性能测试分为 **能力测量** 与 **目标验收**。能力测量的通过条件是工况受控、真实依赖与被测实现一致、数据有效、统计完整且可复现；其交付物为在不同设备规模、采样率、时间窗下测得的吞吐、P50/P95/P99、CPU/RSS、积压曲线、恢复行为及瓶颈。目标验收则以已正式批准的生产需求、实测能力及安全余量为依据，比较是否满足已冻结目标。不得自行猜测阈值，也不得把测量成功误报为生产容量合格。

设计工况首先采用 30 台×500 点×10 Hz 的既定业务负载；100 台作为扩展能力测量，300 台作为超载边界探索。60 s、600 s 等现有时间窗可沿用作可比较的基线，但不是所有未来测试的强制默认值。需要调整时长、负载或统计口径时，记录原因并生成新基线版本，不改写历史结论。

可靠性测试以“不发生错误控制、错设备执行、Fencing 失效、可靠消息提前确认或静默丢失”等业务不变量为硬约束；故障注入持续时间与恢复用时先实测并按依赖条件记录，只有已冻结的恢复服务等级目标才用于时间达标判定。实时最新值通道允许在明确的覆盖规则内跳过旧样本，但必须保持质量与新鲜度语义准确。

对每条性能/可靠性测试分别输出 `MEASURED`（有效测量但尚无冻结性能目标）、`TARGET_PASS`、`TARGET_FAIL` 或 `INVALID_MEASUREMENT` 作为专项分析状态；原验收总账仍仅用 `PASS`、`FAIL`、`BLOCKED`、`NOT_RUN`、`NOT_APPLICABLE`，测量项目不能借由新增分析状态绕过原必测项目。已经正式批准的验收分母及冻结判据在可比复测中保持不变，不得追溯缩减。

## 9.8 测试结构与命名不变量

业务模块用例归属各模块 `src/<module>/t/`，工具脚本用例归属 `scripts/t/`；跨模块及完整 E2E 分别归属 `tests/cross_module/`、`tests/e2e/`。共享 Fixture/Support 只在其实际作用域中维护。旧顶层模块测试目录是待代码迁移的现状，不得据此宣称测试缺失或已迁移；目录调整必须保持设计用例和 nodeid 双向追溯、执行覆盖及验收门禁。

每次新增、移动或删除测试，应同步调整所有相关 import、Fixture、pytest marker、用例矩阵、CI 选择器和 GitHub Actions 的引用。每个可收集测试实例必须且只能使用一个范围 marker 和一个目标 marker；真实依赖、Mock 与硬件约束使用独立辅助 marker，不能覆盖测试范围或目标。

## 9.9 用例覆盖与自动门禁

正式需求矩阵是必测用例分母的唯一依据。自动检查必须核验目录归属、旧目录及旧 import 零残留、pytest 全量收集、二维 marker 唯一性、设计 TC 与可执行 nodeid 的映射。发现用例失效、参数化实例减少、断言弱化或 CI 路径失效，应明确报告并阻止正式验收通过，不得删除用例或改为跳过以获得通过。

完整 E2E 的所有实测证据必须对应同一候选源码、配置修订和独立部署环境。所有未执行或被环境阻断的必测项继续保留于原分母，以 `NOT_RUN`、`BLOCKED` 表示，不得用 Mock、离线契约检查或模拟输出替代真实链路验证。

## 9.10 部署源码目录边界

仓库正式源码目录仅为根目录 `src/`；`deploy/` 保存 Dockerfile、Compose、Bootstrap、Seed、生成和发布辅助脚本，**不允许存在第二份 `deploy/src/` 生产源码树**。Docker 镜像必须从仓库根目录执行构建，使 Dockerfile 的 `COPY src ./src` 指向根目录源码；禁止从 `deploy/` 目录作为构建上下文导致源码复制、失联或打包混乱。检查发现 `deploy/src/` 时，应先确认其是否为未跟踪的本地副本、构建临时输出或其他用户文件；仅在确认冗余且已备份必要信息后从对应工作机删除，不得在 Git 无记录时声称已完成清理。

## 9.11 设计和代码符合性准入

正式验收前检查总体设计、各模块设计、Contracts、SQLite Seed、Compose 配置及实际生产接口的一致性。生产设计或公共契约变化必须同步更新所有调用方、测试及文档引用；不恢复已退役接口，不保留未使用兼容层。审查结论和测试结论独立记录，未执行的静态检查、设计比对、测试收集或真实联测均不得宣称通过。

完整全链路采用第 9.5 节的 `NO_MOCK_FULL_CHAIN` 判据，必须提供真实源、三出口、DCEMS 控制反馈、进程/镜像、配置及独立读回证据。缺失许可证或工业网络条件时记为 `BLOCKED`，既不能使用替身替代，也不能缩减正式验收分母。

# 附录 A：开发命名及文件职责规范

本附录恢复原正式设计中有独立参考价值的开发命名表格。规范性约束仍以仓库当前《Python代码规范.md》为准；此处示例不构成废弃模块或接口的兼容要求。

<p class="table-caption">表 A-1 Python 标识符命名形式</p>

| 对象 | 形式 | 示例 | 要求 |
|---|---|---|---|
| 包名 | 简短全小写，必要时使用下划线 | collector、sink_service | 用职责划分，不因技术栈或开发阶段命名 |
| 模块和 Python 文件 | snake_case.py | delivery_registry.py、runtime_config.py | 具体职责、全小写、不用连字符 |
| 类、数据类、抽象类型 | PascalCase | DeviceWorker、RuntimeConfig | 单数名词或名词短语 |
| 异常 | PascalCase，实际错误以 Error 结尾 | ConfigurationError、RevisionConflictError | 与外部状态码解耦 |
| 函数、方法、参数、局部变量 | snake_case | validate_runtime_config、expected_revision | 动作与数据有别，见下节 |
| 实例属性、领域字段 | snake_case | delivery_id、actual_state | 与业务术语保持一致 |
| 非公开成员 | 单前导下划线 | _reconcile、_pending | 不利用名称伪装安全隔离 |
| 全局、类级常量 | UPPER_SNAKE_CASE | COMMIT_MARKER、_PAGE_LIMIT | 私有常量加前导下划线，运行期不可重绑定 |
| 模块级可变状态 | _snake_case | _active_sessions | 原则上禁止；确需时说明所有权、同步和关闭 |
| 枚举类与成员 | PascalCase 类、UPPER_SNAKE_CASE 成员 | ActualState.RUNNING | 字符串值遵守协议契约 |
| 类型别名、类型变量 | PascalCase，泛型允许简短类型参数 | ScalarMap、ResultT | 不与运行变量混用 |

<p class="table-caption">表 A-2 函数动词选择及使用条件</p>

| 动词 | 使用条件 | 推荐示例 | 不可混淆的语义 |
|---|---|---|---|
| get | 已知 ID 查询单一对象 | get_delivery | 缺失由公开契约决定 None 或异常，不用于列表 |
| list | 查询对象集合，可分页过滤 | list_deliveries | 用复数宾语，不用 get_all_delivery |
| find | 条件查找，结果可能为空或不唯一 | find_device | 不暗示唯一性 |
| read | 真正读取文件、设备、流、持久存储 | read_points、read_source_file | 不用于单纯内存字段 |
| load | 读取并解析、校验或装配成可用对象 | load_service_settings | 不表示仅返回字节 |
| parse | 将字节或文本转为结构 | parse_yaml | 不代表业务校验完成 |
| validate | 校验不变量，无对外副作用 | validate_runtime_config | 不隐含修复或提交 |
| resolve | 解析引用、继承和默认参数 | resolve_effective_device | 不暗中启动设备 |
| build / create | build 组装无持久身份的值；create 创建具有身份或所有权的对象 | build_runtime_config、create_session | 创建不等于提交 |
| register / unregister | 对受控登记表的增删 | register_delivery | 不等于外部持久写入 |
| set / update | 设置目标值 / 更新已有对象字段 | set_desired_state、update_variables | 不暗示已持久化 |
| apply | 将配置或意图作用于明确对象 | reload_configuration | 不等于保存候选 |
| commit | 完成确定的持久提交或事务 | commit_resource_changes | 不等于物理执行完成 |
| start / stop / restart | 业务生命周期变更 | start_delivery、stop_server | 区分受理与安全收敛 |
| connect / disconnect / close | 外部连接及资源释放 | connect、close | 不与业务 STOP 混用 |
| send / publish / deliver | 向端点发送 / 向消息服务发布 / 实现业务交付 | send_request、publish_batch、deliver_samples | 各自确认条件不同 |
| ack / nak | 消息协议确认及拒绝 | ack、nak | 不等于目标 I/O 成功 |
| record / emit | 记录业务事实 / 发出事件或指标 | record_event、emit_metric | 输出日志不等于审计持久化 |
| calculate / compute / convert | 数值计算、派生结果、类型或单位转换 | calculate_rate、compute_revision、convert_unit | 不应隐含外部副作用 |
| is / has / can / should | 布尔状态、存在性、能力和策略谓词 | is_ready、has_pending_io、can_retry、should_reconcile | 优先正向判断，避免双重否定 |

<p class="table-caption">表 A-3 业务数据命名示例</p>

| 语义 | 推荐名称 | 避免 |
|---|---|---|
| 身份 | device_id、delivery_id、request_id | 在同一过程内泛用 id |
| 版本与修订 | schema_version、file_version、revision、expected_revision | 含义不明的 version |
| 目标与实况 | desired_state、actual_state | 一个 state 同时表达两个权威 |
| 集合和索引 | devices、deliveries_by_id | 不说明键的 map |
| 计数与容量 | pending_count、max_batch_bytes | size、count 同时表示字节 |
| 事件时刻与历时 | created_at、sampled_at、elapsed_ms | time 不区分时间点和时长 |
| 周期和速率 | interval_seconds、rate_per_second | 无量纲说明的 interval、rate |
| 布尔 | is_ready、has_pending_io、enabled | ready_flag、双重否定 |
| 配置层次 | raw_options、effective_options、resolved_config | 全程仅使用 config |
| 错误和状态 | error_code、last_error、actual_state | 把 UNKNOWN 伪装为 FAILED |

<p class="table-caption">表 A-4 类型命名与职责</p>

| 后缀 | 适用责任 | 示例 |
|---|---|---|
| Port | Application 所拥有的外部依赖契约 | DeliveryPort、ConfigurationClientPort |
| Adapter | 将技术实现转换为应用能力 | GatewayOutputAdapter |
| Client / Server | 对外通信客户端或服务端 | GrpcClient、ModbusServer |
| Repository | 持久化或配置仓储边界 | ConfigurationClient |
| Registry | 受控对象登记、定位和索引 | DeliveryRegistry |
| Factory | 有明确创建策略的对象生产 | SessionFactory |
| Runtime | 持有运行态、任务及资源生命周期 | GatewayApplicationRuntime |
| Coordinator | 协调多个对象或事务，不重复持有权威状态 | WorkerCoordinator |
| Service | 定义清晰的业务服务或正式入站服务 | ConfigService |
| Policy | 无外部 I/O 的业务规则 | RetryPolicy |
| Request / Result / State / View | 输入、结果、状态值、只读投影 | ApplyRequest、ApplyResult、DeliveryView |

<p class="table-caption">表 A-5 文件名及职责对照</p>

| 文件类型 | 正式命名方式 | 示例 |
|---|---|---|
| Domain 实体与规则 | 单数业务名词或名词加职责 | device.py、delivery_policy.py |
| Application 用例与协调 | 业务对象加动作/职责 | config_reload.py、delivery_registry.py |
| Port | 用能力或资源命名 | output.py、configuration_client.py |
| Infrastructure 入站/出站 | 协议名加角色，优先由目录提供方向 | grpc_server.py、gateway_client.py |
| 配置 | 区分配置 Schema、解析和 I/O | config_schema.py、config_io.py |
| 执行入口 | 遵守包现有约定 | main.py、__main__.py |
| 单元测试 | test_<subject>.py | test_delivery_registry.py |
| 场景测试 | test_<subject>_<condition>.py | test_config_revision_conflict.py |
| 性能测试 | <subject>_benchmark.py | read_pipeline_benchmark.py |
| Fixture | conftest.py 或按测试资源命名 | conftest.py、gateway_fixtures.py |
| 生成代码 | 保持生成器指定文件名 | 不手动修改、重命名生成文件 |

<p class="table-caption">表 A-6 缩写规范</p>

| 类别 | 规则 | 示例 |
|---|---|---|
| 常用技术词 | 采用标准拼写、snake_case 中整体小写 | id、url、http、rpc、grpc、io |
| 工业协议及消息系统 | 使用行业正式名称 | ads、modbus、iec104、nats、kafka |
| 格式及传输 | 使用广泛认同的缩写 | json、yaml、tcp、tls |
| 单位 | 使用清晰的后缀并遵守统一约定 | _ms、_seconds、_bytes、_count |
| 消息确认 | 使用协议既有术语 | ack、nak、dlq |
| 自造短写 | 不允许进入新增公共接口 | cfg、msg、resp、dev、cnt、mgr |
| PascalCase 缩略词 | 默认遵循 PEP 8；既有公开名可稳定沿用 | HTTPServer、RPCClient；已有 GrpcClient 可保留 |

