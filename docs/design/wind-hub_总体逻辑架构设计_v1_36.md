<h1 class="title">wind-hub 总体逻辑架构设计</h1>

<p class="subtitle">v1_36 · 20261201 · 宽表重构设计 · 20261127 实现状态与验收边界勘误</p>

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
5. 语法高亮统一采用表 1-2 的配色。Markdown 渲染器应使用 Highlight.js 或 Prism 可识别的语言标识；渲染器不支持高亮时，至少保留代码背景色和普通代码文字颜色。

<p class="table-caption">表 1-2 代码语法高亮配色</p>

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

# 6. 通用业务进程生命周期与接口

```mermaid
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
