<h1 class="title">wind-hub 总体逻辑架构设计</h1>

<p class="subtitle">v1_42 · 20261203 · 宽表重构设计 · 20261127 实现状态与验收边界勘误</p>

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

1. [文档约定](#1-文档约定)
2. [设计定位与系统边界](#2-设计定位与系统边界)
3. [系统架构和角色](#3-系统架构和角色)
4. [数据与控制通路](#4-数据与控制通路)
5. [统一配置模型和数据访问](#5-统一配置模型和数据访问)
6. [通用业务进程生命周期与接口](#6-通用业务进程生命周期与接口)
7. [容器部署与工业网络](#7-容器部署与工业网络)
8. [安全与故障语义](#8-安全与故障语义)
9. [自动化测试体系与验收规范](#9-自动化测试体系与验收规范)

---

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
  CMD -->|"Fencing、批准执行"| EX["目标 Gateway Task"]
  EX --> DG
  DG -.->|"反馈经源采集及 Gateway1"| DC
```

<p class="figure-caption">图 4-1 统一采集、三出口和控制闭环</p>

源 Gateway2 Task 与 Gateway1 输出 Task 是两套**逻辑隔离**的工业变量空间和协议任务。Gateway2 接设备现场网 `device_field`，Gateway1 接 DCEMS 所在 `plant_control`，二者均接管理 Bridge。Gateway1→DCEMS 是本系统外部工业交付目标；控制反向通过正式 Gateway/Commander/模型执行，禁止从 Commander 直接绕过受控 Gateway 路由。运行时由完整 Task、工业 IP/协议和现场 DCEMS 配置决定真实方向，不允许两个 Modbus Server 互相当作主动写客户端。

Kafka 是 Storage 的可靠传输中间层，不是最终历史数据终点；TDengine 的真实物理落地和正式查询才完成历史出口。Redis 为独立最新值出口。三个末端共享一条真实 Generator/Collector/Sink 前置数据链，不得分段拼接模拟 E2E。

# 5. 统一配置模型和数据访问

Configuration 使用 SQLite，唯一结构版本为 `meta_db_version.version = 1.0.0`；当前全局写修订在 `meta_config_revision`，当前 PointTable 按名称定义，不含独立 `pt_table.version` 字段；采集时的设备/点映射结构身份由消息和 Storage 侧持久映射保证。所有持久配置属于 `inst_`、`meta_`、`dev_`、`pt_`、`serv_`、`task_` 六组源表。Configuration 通过只读 View 组装完整的结构化运行配置，一次查询使用同一个 SQLite 读事务。

业务模块冷启动仅从 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 获取自身当前配置；角色由容器命令固定。运行时持有一份生效内存配置，不访问业务 YAML、直接连接 SQLite 或持久化配置快照。CLI 和 Configuration 是唯二有独立 Bootstrap YAML 的运行模块，均放在 `deploy/`。

Farm、Service、Task 的 enabled 是**期望状态**；单 Farm Task 许可为三者合取，多 Farm Storage 使用 `serv_storage_farm`。启用状态不代表实际任务 READY；禁用 Farm 不能删除历史数据或丢失可靠消费确认责任。

**运行配置与测试数据的复用**：`deploy/windhub_configuration.sqlite3` 是唯一可发行的标准配置种子。测试部署与生产部署使用各自独立的运行库副本和容器网络，不能共用活动数据库或相互更新；不再针对每个测试用例复制完整 `serv_*`、`task_*`、`meta_*`、`pt_*` 配置。通常复用一套 Service/Task 拓扑，允许按 Farm、Device Model、Device Instance ID 区分必要的测试设备及现场设备。测试工况选择由 pytest 参数/Fixture 管理，不成为第二套 Configuration 数据模型。设备、点表、Service、Task 等 ID 不以配置版本号作为身份的一部分；仅保留真正的数据库结构版本和业务语义版本字段。具体键、唯一性与命名约束见 Configuration Service 设计 v1_38。

**配置技术边界**：Configuration 及业务模块仅通过受约束 SQLite CRUD 与类型化 RuntimeConfig 协作；CLI 同时提供 Typer 单命令与交互模式，`help` 从相同命令树获取，不构建另一套命令执行器。统一 OCI 的服务进程装配入口属于独立组合根，而非 CLI 应用层，跨服务导入不进入核心业务包。具体运行模式见 CLI 设计 v1_68。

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

# 7. 容器部署与工业网络

唯一 `deploy/compose.yaml` 包含所有容器及参数，允许运维注释/服务选择裁剪；`release/` 包含除第三方镜像之外的风电软件部署物和 Ubuntu 离线基础安装依赖。运维单独启动 Configuration 项目，CLI/手动 Docker 管理业务项目，`deploy up --all` 不包含 Configuration；CLI 自身可为临时容器。业务服务仅在当前必要 Task 的实际依赖健康后 READY。

`windhub` bridge 承载配置/管理 gRPC、内部消息通信和 Docker DNS；工业协议任务使用 G2/G1 对应 macvlan，业务设备仍通过 IP/port 连接。中间件可以 Internal（受管）或 External（只连接，不启停）；持久卷只保存 SQLite、消息队列、可靠投递、审计、TDengine、必要模型记录，业务配置不挂载快照目录。DCEMS 作为独立第三方系统，其源码/镜像保持不变。

# 8. 安全与故障语义

没有配置可用时，新业务进程退出或保持不就绪；已运行的业务进程继续使用自己的内存配置并按实际业务依赖保持健康。控制命令执行遵守 Gateway 受控入口、Commander Fencing/审计/幂等和请求级最终完成证据。可靠数据从 JetStream/Kafka 消费至 Storage 实际落地期间保留重放及 ACK 安全；实时 Redis 允许在定义规则内最新值覆盖但不冒充可靠历史。

管理/工业 gRPC 不直接暴露公网；Docker Socket 仅授予受控 CLI 运行环境。当前不引入第二套凭据/证书配置仓库。服务指标必须按模块与任务真实输出，既不能用 Docker Running 假定业务 READY，也不能把协议 ACK 冒充物理执行完成。


# 9. 自动化测试体系与验收规范

## 9.1 目标、责任与权威

本章是 wind-hub 测试分类、目录、追溯与验收制度的唯一权威。各模块设计的业务用例章节定义用例与验收条件（具体章号以各文档目录为准）；跨模块测试设计定义协同及完整端到端测试场景。正式需求决定验收分母，测试实现不能反向决定需求。测试工具不取代生产模块，不允许借助 Mock/旁路注入取得真实端到端 PASS。

## 9.2 二维 pytest 分类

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

## 9.3 冻结目录和归属

```text
tests/
├── core/                         # domain, protocol, diagnostic, lifecycle, architecture
├── contracts/                    # rpc, messages, generation, compatibility_constraints
├── configuration_service/        # schema, resources, runtime_config, lifecycle, security, reliability
├── collector/                    # acquisition, publishing, configuration, lifecycle, performance, reliability
├── commander/                    # admission, routing, fencing, execution, audit, lifecycle, performance, reliability
├── sink_service/                 # ingestion, delivery, redis, kafka, gateway, lifecycle, performance, reliability
├── storage_service/              # ingestion, schema, queries, quality, replay, lifecycle, performance, reliability
├── industrial_gateway/           # ads, iec104, modbus, variables, control, lifecycle, performance, reliability
├── data_generator/               # models, scenarios, replay, control, lifecycle, performance, reliability
├── cli/                          # configuration, deployment, diagnostics, lifecycle, performance, reliability
├── scripts/                      # ci, protobuf, deployment, release, license, ads_symbol_export
├── cross_module/                 # acquisition_delivery, control_execution, configuration_runtime, storage_pipeline
├── e2e/                          # three_exit, control_loop, deployment, performance, reliability
├── web/                          # 仅在 wind-hub 第一方 Web 被测系统存在后启用
├── fixtures/                     # configs, data, servers, services
├── support/                      # assertions, environment, observation, process, network
└── conftest.py
```

上述一级目录是封闭清单；每行注释列出的二级功能域为**允许的目录分类清单**，按需创建，不建立空目录。新增二级目录须同步变更本章、所属模块和 CI 映射，不得任意新设阶段性目录。模块专属测试按设计用例的业务能力归属，`unit` 不单列目录；只有二级清单中显式列出 `performance`、`reliability` 的模块才可使用相应目录；其他模块若确有此类用例，必须先同步扩展本节封闭清单、对应设计及 CI 映射。脚本逻辑验证在 `tests/scripts/`，完整部署结果在 `tests/e2e/deployment/`。模块间测试只在 `cross_module/`；完整三出口或控制反馈闭环只在 `e2e/`。不同协议用例可在 Gateway/Core 协议目录，仍依据真实被测归属。

增加二级业务目录必须先有模块设计用例的稳定业务边界，并同步修改本章目录清单、相应模块用例、CI 映射；禁止按阶段、日期、代码包或临时运行状态创建 `current_*`、`d10_*`、`tests/src/` 等目录；禁止 `contract/` 与 `contracts/` 并存。局部 fixture 放对应模块 `conftest.py`；跨模块共享输入和外部依赖装配在 `fixtures/`，可复用断言/观测工具在 `support/`，二者不得复制生产算法或互相重复。外部脚本的测试集中至 `tests/scripts/`，禁止 `scripts/*/tests/` 另建独立测试树。

## 9.4 用例 ID 与双向追溯

设计用例 ID 使用 `<MODULE>-UC-<NNN>`，测试用例 ID 使用 `<MODULE>-TC-<NNN>-<NN>`；跨模块与全链路分别使用 `XMOD-UC/TC`、`E2E-UC/TC`。已冻结的 `E2E-01..10`、`CTRL-01..10` 可作为稳定场景 ID，不强制重编号，但必须在追溯矩阵中关联对应设计用例与 pytest nodeid。单个设计用例可以映射多个测试项；每个必测测试项必须有合法设计用例映射，允许测试项覆盖多个设计用例，但不得因此重复计数。

正式用例至少明确：ID、需求/约束、前置与输入、执行事件、可观察行为、拒绝/异常分支、验收谓词、环境前置、范围与目标。记录的可观察行为必须给出**实际产生的业务事件、状态或数据**；验收谓词则说明对这些观测值的精确判断，两项允许同一表格单元分句表达但不得混为未经验证的断言。性能用例明确工况、并发、测量时长、采样窗口、监测量和统计方法，优先开展实测以建立硬件/软件环境对应的能力曲线及可复核基线；可靠性用例明确故障模型、注入时刻、故障持续时间、恢复行为和完整性/控制安全不变量。可靠性不变量逐项适用性裁定：涉及持久数据、可靠消息或配置事务时必须验证完整性；涉及控制指令、执行授权或设备动作时必须验证控制安全；涉及进程、连接、文件句柄或网络生命周期时必须验证资源释放。仅当测试范围完全不涉及相应对象时，才允许在用例定义阶段标明 `NOT_APPLICABLE` 及证据理由，不能在运行失败后豁免。性能目标由实测数据、运行需求及资源余量共同确定，不要求在首次基线测量前人为指定吞吐、CPU、RSS、P95/P99 或固定恢复秒数。没有量化性能目标时可以判定“测量有效”，但不得将它自动等同于“达到生产性能目标”。已经正式冻结的既有验收阈值不得在 D10 复测时追溯修改。

## 9.5 验收分母、证据与状态

必测分母从版本化设计用例及批准的测试矩阵生成，禁止仅扫描现有测试文件生成分母。分别统计：(1) 设计覆盖：有有效、可执行且可观察的映射；(2) 执行覆盖：实际运行且证据有效；(3) 通过情况：通过正式验收谓词。所有必测项保留 `PASS`、`FAIL`、`BLOCKED`、`NOT_RUN` 状态；`SKIP` 归入未执行/阻塞原因，不计 PASS；仅有执行前批准的不适用项可标 `NOT_APPLICABLE` 并保留完整分母审计记录。总体 PASS 要求全部适用必测用例实际执行并 PASS，不能因环境缺失删除分母。

完整 E2E 强制 `NO_MOCK_FULL_CHAIN`：DG、G2、Collector、NATS/JetStream、Sink、Redis、G1/Modbus、Kafka、Storage、TDengine、Commander 与 DCEMS Vendor 在其对应场景中均为真实生产进程、真实通信和真实数据。不得使用 Mock/Fake/Stub、直接向任一中间件注入替代业务数据、测试协议客户端代替 Vendor 控制或跳过任一正式链路环节。测试需保存进程/容器身份和镜像 digest、网络连接与协议抓包、DG 激励 run_id/sequence、三出口读回和 DG 控制后的物理反馈；缺一环节不得判完整链路 PASS。单模块测试可依规定使用 Mock。

每条证据至少记录设计与测试 ID、pytest nodeid、源 SHA、测试代码 SHA、镜像摘要、运行配置/种子哈希、环境依赖及版本、时间窗口、实际命令、预期/观测值、日志/抓包/数据库读回路径、状态与阻塞原因。真值与观测必须独立，三出口使用同一源 run_id 的可追踪激励。DCEMS 授权缺失时相关用例 BLOCKED，不能以协议模拟或 Redis/TDengine 成功替代。

## 9.6 CI 选择、迁移及强制校验

CI 首先完成测试收集和二维 marker 唯一性校验、nodeid 与设计矩阵互检、必测缺失检测；再按受影响模块选择 `unit/module` 和相关 `cross_module/e2e`，正式验收按批准的完整矩阵执行功能、性能、可靠性测试。辅助 marker 仅用于环境前置筛选，不改变必测分母。每轮输出机器可读测试清单、实际执行结果、未运行原因、设计覆盖与验收裁决。

测试目录迁移必须在设计冻结后进行，旧路径 → 新路径建立逐文件映射，迁移前后对比 nodeid/参数化案例、用例 ID、断言、运行依赖和验收阈值；CI、GitHub Actions、pytest 注册、脚本引用、fixtures/support、文档引用同步更新。只有证明测试集合与业务断言不减少，才能删除旧目录与 marker。生产缺陷验收和测试架构迁移分别裁决，不允许用迁移调整既有 D10 判据。


## 9.7 基于实测的性能与可靠性设计目标

性能测试分为 **能力测量** 与 **目标验收**。能力测量的通过条件是工况受控、真实依赖与被测实现一致、数据有效、统计完整且可复现；其交付物为在不同设备规模、采样率、时间窗下测得的吞吐、P50/P95/P99、CPU/RSS、积压曲线、恢复行为及瓶颈。目标验收则以已正式批准的生产需求、实测能力及安全余量为依据，比较是否满足已冻结目标。不得自行猜测阈值，也不得把测量成功误报为生产容量合格。

设计工况首先采用 30 台×500 点×10 Hz 的既定业务负载；100 台作为扩展能力测量，300 台作为超载边界探索。60 s、600 s 等现有时间窗可沿用作可比较的基线，但不是所有未来测试的强制默认值。需要调整时长、负载或统计口径时，记录原因并生成新基线版本，不改写历史结论。

可靠性测试以“不发生错误控制、错设备执行、Fencing 失效、可靠消息提前确认或静默丢失”等业务不变量为硬约束；故障注入持续时间与恢复用时先实测并按依赖条件记录，只有已冻结的恢复服务等级目标才用于时间达标判定。实时最新值通道允许在明确的覆盖规则内跳过旧样本，但必须保持质量与新鲜度语义准确。

对每条性能/可靠性测试分别输出 `MEASURED`（有效测量但尚无冻结性能目标）、`TARGET_PASS`、`TARGET_FAIL` 或 `INVALID_MEASUREMENT` 作为专项分析状态；原验收总账仍仅用 `PASS`、`FAIL`、`BLOCKED`、`NOT_RUN`、`NOT_APPLICABLE`，测量项目不能借由新增分析状态绕过原必测项目。D10 的原定 20 项分母和历史门禁保持不变。

## 9.8 测试结构变更的实施准入

在现有测试仍可执行时先冻结设计、记录全部历史文件与参数化 nodeid、旧 marker、Fixture、CI 引用和 GitHub Actions 引用，再逐模块迁移。自动校验任何文件丢失、参数化实例减少、必测项缺失、断言删减或 CI 路径失效都必须阻止合并。组织改造和生产缺陷修复分别提交、分别复测；仅设计完成并不代表测试代码迁移通过。

## 9.9 当前测试树迁移归属和实施顺序

首次独立复测基线 `3aca8a28c` 的 Git 树包含 334 个 `tests/` 受管文件；R2 在不删除任何原文件的前提下新增 `tests/storage_service/config_factory.py`，现行至少 335 个。后续须每轮动态获取实际受管文件数，不得依靠历史常数判定迁移完整性。正式迁移先保留全部文件与参数化节点，再按下表逐文件归属；此处定义路径归属规则，不声称已完成迁移或逐节点测试覆盖验证。

| 当前路径 | 目标目录/归属 | 必须同步检查 |
|---|---|---|
| `tests/current_configuration/` | `tests/configuration_service/` | SQLite Seed、gRPC、鉴权、Reload 的模块/跨模块归属 |
| `tests/current_e2e/` | `tests/e2e/`、少量 `tests/cross_module/`、内部共享工具 `tests/support/` | 逐条确认真实源、三出口、控制、容量、恢复；保留全部 E2E/CTRL 场景 |
| `tests/src/unit/test_contracts/` | `tests/contracts/` | 生成物与标量编解码，保留现有测试参数 |
| `tests/src/unit/test_physical_models/` | `tests/data_generator/models/` | 风/光/储/电网模型及 Fixture |
| `tests/src/component/` | 对应 `tests/collector/`、`tests/core/`、`tests/commander/` 等模块 | 按真实被测主体核对 |
| `tests/src/integration/` | `tests/cross_module/` 或单模块协议功能目录 | 不依赖文件名推定测试范围 |
| `tests/src/performance/`、`tests/src/reliability/` | 对应模块或 `tests/e2e/` 的性能、可靠性域 | 先核验真实执行路径与依赖规模，不将 Mock 标记 e2e |
| `tests/src/system/st/` | `tests/cross_module/`、`tests/e2e/` 或对应模块 | 保留原场景 ID，核实各端口和真实终点 |
| `tests/contract/` | `tests/contracts/` 或 `tests/e2e/deployment/` | 依据是否真实启动系统拆分 |
| `tests/deploy/` | `tests/scripts/deployment/` 或 `tests/e2e/deployment/` | 静态 Compose 检查与实部署分离 |
| `tests/tooling/`、`tests/benchmarks/` | `tests/scripts/ci/`、对应模块性能目录或 `tests/support/` | 可执行测试与非测试工具分别归属 |
| `scripts/ads_symbol_export/tests/` | `tests/scripts/ads_symbol_export/` | 导入路径、测试 Fixture 与 CI 目标 |
| 现有模块 `unit/`、`component/`、`integration/`、`system/` | 同一模块对应业务能力子目录 | 删除层级目录但保留范围 marker 与所有断言 |
| `tests/fixtures/`、`tests/support/`、顶层 `tests/conftest.py` | 原有共享区，仅整理重复职责 | 不让辅助实现替代真实模块 |

迁移前通过 `pytest --collect-only` 冻结全部 nodeid 和参数化实例清单；无法收集的项目（包括缺失环境、测试导入错误及生产 API 契约漂移）均须逐文件单列报告并保留源文件。对导入失败先裁定测试过时还是生产契约缺陷：测试过时由独立测试侧按正式设计改写，生产缺陷由 ChatGPT 在生产分支修复；禁止恢复无使用者的旧 API 兼容层。完整迁移完成后复查 `pyproject.toml`、`scripts/ci_gate.py`、`scripts/ci_scope.py`、全部 GitHub Actions、测试相对导入、已有文档、专用测试执行器和独立复测入口，任何旧路径残留均须分类清零。禁止在测试设计未确认前对未标记测试一律自动赋予 e2e。

## 9.10 部署源码目录边界

仓库正式源码目录仅为根目录 `src/`；`deploy/` 保存 Dockerfile、Compose、Bootstrap、Seed、生成和发布辅助脚本，**不允许存在第二份 `deploy/src/` 生产源码树**。Docker 镜像必须从仓库根目录执行构建，使 Dockerfile 的 `COPY src ./src` 指向根目录源码；禁止从 `deploy/` 目录作为构建上下文导致源码复制、失联或打包混乱。检查发现 `deploy/src/` 时，应先确认其是否为未跟踪的本地副本、构建临时输出或其他用户文件；仅在确认冗余且已备份必要信息后从对应工作机删除，不得在 Git 无记录时声称已完成清理。

## 9.11 设计独立复测准入与裁决

完成正式文档修订后进入独立 **设计复测**：核验全仓库受管测试文件零丢失、13 份设计文档章节一致、全部模块设计用例 ID 不重复、原 D10 E2E/CTRL 二十项仍在必测分母、真实性和证据标准未降低、二维 marker 与冻结目录能够无歧义分配现有测试、已有 CI 脚本与 GitHub Actions 引用均有明确迁移策略。尚未实际迁移的路径只记录为计划，不误报已迁移。

独立复测报告分别裁决 `DESIGN_SPEC_VALID`（测试规范自洽）、`MIGRATION_READY`（每条源文件映射明确且执行门禁方案可行）、`D10_ACCEPTANCE`（原独立报告的实际测试结果）。第三项与前两项相互独立；设计复测通过不解除 DCEMS license、Storage 重 pin 或 Gateway 引用语义等 D10 阻塞。实际测试代码、CI 的变更应在设计复测通过后的专门实施轮执行。

## 9.12 独立收集阻塞及迁移前置门禁

2026-12-03 的独立设计复测在设计基线 `3aca8a28c` 上获得 1948 个可收集 pytest nodeid，同时有 9 个 ImportError 文件约 93 个静态测试实例未能收集（详见 `docs/audit/test_arch_design_retest_runs/01_collect_errors.txt`）。涉及 Collector 的 SharedConfigPaths、Core 的 RuntimeSettings、Storage 六个文件的 load_storage_config 旧 API 引用，以及 Data Generator 测试相对导入。**这些数量是历史观测，不是当前全量收集通过的证明**。

迁移前必须由测试侧逐项按现行生产设计裁定并修复测试导入；对真正的生产 API 缺陷另行报告交由生产代码修复，禁止为了兼容旧测试恢复已退役 API。重新收集后归档所有 nodeid、参数化实例及原始文件 SHA，并建立 `UC → TC → pytest nodeid → 证据` 的精确关系。无可收集实现的设计 TC 必须明确记为 `MISSING`，不能以候选文件名代替实现；原 D10 分母不因缺口而缩减。
