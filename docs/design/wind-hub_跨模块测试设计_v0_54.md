<h1 class="title">wind-hub 跨模块测试设计</h1>

<p class="subtitle">v0_54 · 20261201 · 全链路联测统一设计</p>

<style>
body { font-family: "Microsoft YaHei"; font-size: 16px; line-height: 1.75; color: #24292f; }
.title { font-family: "Microsoft YaHei"; font-size: 32px; line-height: 1.30; font-weight: 700; text-align: center; }
.subtitle { font-family: "Microsoft YaHei"; font-size: 18px; line-height: 1.50; font-weight: 400; text-align: center; }
h1 { font-family: "Microsoft YaHei"; font-size: 28px; line-height: 1.40; font-weight: 700; }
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
pre code { color: inherit; background: transparent; padding: 0; }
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
2. [文档定位与使用方式](#2-文档定位与使用方式)
3. [全链路测试目标与范围](#3-全链路测试目标与范围)
4. [总体数据链与控制闭环](#4-总体数据链与控制闭环)
5. [容器环境、配置与启动](#5-容器环境配置与启动)
6. [全链路执行协议](#6-全链路执行协议)
7. [统一全链路测试矩阵](#7-统一全链路测试矩阵)
8. [Golden Data、观测和因果关联](#8-golden-data观测和因果关联)
9. [故障、可靠性、容量和安全](#9-故障可靠性容量和安全)
10. [测试执行、覆盖与证据](#10-测试执行覆盖与证据)
11. [全链路通过条件](#11-全链路通过条件)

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

若后续使用其他 Mermaid 图类型，也必须遵守同一规则：先确认实际图类型，再确定其配置域，最后在首行仅配置 `useMaxWidth: true`。不得额外加入 `wrap` 等非统一配置；特殊需要应单独论证。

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
5. 变量下标统一写成 `E_1`、`R_1`；逻辑“与”和“或”统一写成 `\land`、`\lor`。
6. 公式必须使用 LaTeX，不使用普通文本模拟数学符号。
7. 需要编号的公式使用“式（章节号-本章公式序号）”，式题采用普通公式题样式：

```html
<p class="formula-caption">式（8-1）实体判断逻辑</p>
```

## 1.4 代码约定

1. 多行代码必须使用带语言标识的围栏代码块，例如 `python`、`sql`、`json`、`yaml`、`mermaid` 或 `text`。
2. 单个标识符、字段名、命令和短代码使用行内代码，例如 `PRIMARY KEY`、`Connection`。
3. 伪代码必须明确标记为 `text` 或说明“以下为伪代码”；不得使读者误认为可以直接运行。
4. 代码块统一使用深色背景 `#0D1117`；普通代码文字颜色 `#C9D1D9`。
5. 语法高亮按照下表；不支持高亮的渲染器至少保留代码背景与普通文字颜色。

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

# 2. 文档定位与使用方式

本文件是 wind-hub **唯一全链路联合测试设计**，同时覆盖 Data Generator、Gateway、Collector、NATS/JetStream、Sink、Redis、Kafka、Storage、TDengine 和第三方 DCEMS 的真实数据与控制闭环。

**核心测试方式**：使用一次可关联的源激励，真实穿越共享采集链后同时验证三个末端：① Gateway2 工业协议接口 → DCEMS；② Sink → Redis；③ Sink → Kafka → Storage → TDengine。DCEMS 的控制再通过 Gateway/Commander/Data Generator 执行并反馈到 DCEMS，形成完整闭环。不能将三条独立注入的局部实验拼接成一次全链路 PASS。

本文件定义全链路联合测试场景、观测边界和通过条件。执行以当轮真实源码 SHA、镜像摘要、SQLite 当前配置、Docker 网络/容器、合法 DCEMS 镜像及许可为依据；各场景执行与验证采用与被测业务实现相互独立的观测工具和参考数据。第三方 Vendor 源码与发布镜像不可修改。

---

# 3. 全链路测试目标与范围

## 3.1 三个强制末端

| 末端 | 必须贯通的整条实际链路 | 最终证明 |
|---|---|---|
| FL-DCEMS | Data Generator → 源 Gateway Task → Collector → NATS → Sink → Gateway2 → **DCEMS** | DCEMS 真实工业协议消费、实际设备/场站值与源真值一致；控制场景返回 DG 物理反馈 |
| FL-REDIS | Data Generator → 源 Gateway Task → Collector → NATS → Sink → **Redis** | Redis 独立客户端读回正确设备/点、值、时间与覆盖规则 |
| FL-TD | Data Generator → 源 Gateway Task → Collector → NATS/JetStream → Sink → Kafka → Storage → **TDengine** | TDengine 独立 SQL + Storage 正式查询读回物理持久化数据，含等级、质量、时间、身份和可靠确认 |

这三项不是三个只测尾端的局部 Integration 测试，**都必须包含同一个真实源以及完整公共上游**。三条均按当前当前 Compose 的业务服务选择集纳入统一 E2E 验收，不能用 DCEMS 实测结果代替 Redis/TDengine，也不能用 Kafka ACK 代替最终 TDengine 持久化。

## 3.2 全链路统一测试约束

1. 不使用测试程序直接写 Redis、Kafka、TDengine 或 Gateway2 的最终值来冒充全链路；正常测试激励仅作用于 DG 模型或真实外部源。
2. 每轮设置唯一 run_id、设备/测点集合、时间窗口和可辨认的阶跃/波形。保存源记录、实际 Collector 样本、Sink 转发和三个末端独立读回，保证每条 PASS 可以回溯到**同一次源激励**。
3. DCEMS 控制必须由其真实 Server/算法产生，再经真实工业协议写入，不能由测试客户端替代。Gateway 受理/协议 ACK 不等于模型最终执行。
4. 采用同一个 Configuration SQLite 当前配置；不再使用 YAML 版本闭包、Publish、Candidate、Bundle、配置广播和本地 Snapshot。独立启动 Configuration，CLI 不能启停/Reload Configuration。
5. 所有 wind-hub 服务在 Docker 容器中，业务服务仅以 SERVICE_ID 和 CONFIGURATION_ENDPOINT 冷启动。测试同时验证手动 Docker/Compose 和 CLI 部署等价性，CLI --all 排除 Configuration。
6. DCEMS 原始源码和镜像不可变；需要合法授权和隔离数据库。缺镜像/许可/真实功能时明确 BLOCKED，不能修改 Vendor 让测试“通过”。
7. 三末端必须分别有完整源到末端证据及报告；若任一必测出口未通过，**FULL_CHAIN_PASS=NO**。

## 3.3 统一验收分层

分段 Integration 只用于定位故障和准入，不能单独使全链路通过。E2E 以三条共享源的真实端到端路径以及 DCEMS 反向控制链为准。可靠性、容量、故障恢复也必须在全链路持续运行时执行，不能只跑孤立模块基准。

# 4. 总体数据链与控制闭环

## 4.1 三个出口的统一数据流

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    DG["Data Generator"] --> SRC["工业协议源 Gateway Task"]
    SRC -->|"真实协议采集"| COL["Collector"]
    COL -->|"Realtime / Reliable"| NATS["NATS / JetStream"]
    NATS --> SINK["Sink"]
    SINK -->|"工业协议 Delivery"| G2["Gateway2 输出 Task"]
    G2 -->|"真实工业协议"| DCEMS["DCEMS Server / Admin"]
    SINK -->|"Realtime Delivery"| REDIS["Redis"]
    SINK -->|"Reliable Delivery"| KAFKA["Kafka"]
    KAFKA --> STORAGE["Storage"]
    STORAGE --> TD[("TDengine")]
    DCEMS -->|"真实控制写"| G2
    G2 -->|"受控命令"| COMMANDER["Commander"]
    COMMANDER -->|"执行 Gateway Task"| EXEC["受控工业/模型执行"]
    EXEC --> DG
```

<p class="figure-caption">图 4-1 共享采集主链、三个最终出口与 DCEMS 控制返回路径</p>

**Gateway2 的角色需要实测冻结**：旧 DCEMS 联测曾采用 G1 对接 DCEMS、G2 对接 DG 的不同拓扑；本轮以用户指定的 Gateway2→DCEMS 为目标。若源 Gateway Task 与 Gateway2 输出 Task 在同一 Gateway 实例，必须隔离变量空间、设备 ID、协议端口和执行路由，禁止输出自回环被采集为新源。Gateway2 实际协议 Server/Client 角色、外部工业网络和 DCEMS 接口必须通过运行环境及抓包确认；无法实现则判 FL-DCEMS BLOCKED，而不是暗中改回 Gateway1。

## 4.2 反向控制路径

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant DG as Data Generator
  participant G as 源 Gateway Task
  participant COL as Collector/NATS/Sink
  participant G2 as Gateway2
  participant DC as DCEMS
  participant CMD as Commander
  DG->>G: 产生物理测量
  G->>COL: 协议采样与真实交付
  COL->>G2: Sink 工业协议输出
  G2->>DC: 真实测量消费
  DC->>G2: 真实控制写入（AGC/AVC/PFR等）
  G2->>CMD: 受控命令、request_id
  CMD->>DG: 经正式 Gateway 执行模型 INPUT
  DG-->>G: 新物理状态与反馈样本
  G->>COL: 再次采集
  COL->>G2: Sink 输出新反馈
  G2-->>DC: 实际反馈再读取
```

<p class="figure-caption">图 4-2 DCEMS 命令、模型执行和测量反馈全闭环</p>

图中 CMD→DG 为执行职责简写，真正执行必须通过正式的目标 Gateway Task/工业模型调用链，禁止 Commander 直接绕过 Gateway 或 Fencing。必须证明真实 DCEMS 发令、Gateway2 协议写、Commander 授权、模型请求级 APPLIED、物理反馈再回到 DCEMS。协议 ACK、命令 accepted 和 effective_step 任何一项都不能单独判为闭环完成。

# 5. 容器环境、配置与启动

## 5.1 运行资源

Configuration 由运维独立通过 docker run/compose 启动，检查 SQLite `meta_db_version.version=1.0.0`、DB 完整性和 Common READY。CLI 自身独立容器，可使用 docker run --rm -it 或 docker exec -it；业务由手动 docker run/compose 或 CLI deploy up / deploy up --all 创建。--all 仅包含当前 Compose 的业务服务选择集选中的业务容器，不含 Configuration、CLI、基础设施或已注释的可选服务。各容器共用固定 digest 的 wind-hub 镜像，第三方和中间件用各自镜像。

所有业务模块经 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 获取 `GetServiceRuntimeConfig`，同一 SQLite 读事务的当前配置决定 Farm/Service/Task 的期望启用状态和 Broker/设备/点表资源。业务 Service 保留一份有效内存配置。配置变更后 CLI 显式调用 `ServiceConfigControl.ReloadConfig`，返回 APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED；配置摘要相同返回 UNCHANGED。Configuration 不提供 Reload，DB 恢复也不会自动 Reload 业务容器。

## 5.2 网络与隔离

配置与管理 gRPC 走共享 bridge 网络和 Docker DNS，Gateway1 源 Task 使用 device_field，Gateway2→DCEMS 输出 Task 使用 plant_control；二者均同时接管理 bridge。DCEMS 联测使用真实可达的工业网络/地址，不能将 bridge 内部变量读取当成 DCEMS 真实消费。NATS/Kafka/Redis/TDengine 可用 internal/external，internal 独立持久卷，external 不得被 CLI 误创建、删除或覆盖。DCEMS 镜像/许可/数据库独立，第三方测试环境与已有生产资产分离。

## 5.3 生命周期与状态验收

`GetServiceInfo` 返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id；`GetServiceStatus` 返回实际 runtime_state/health/dependencies 和**已生效**的 config_revision/config_hash/config_loaded_at/last_reload_result。Docker Running 不能替代 READY。Config 冷启动不可用时业务进程不 READY；运行中断连不销毁已生效配置。禁用 Farm 只停止新的采集/控制/派发，不能丢失已在可靠队列中的已接受历史消息。

# 6. 全链路执行协议

1. **准备**：冻结源码 SHA、镜像 digest、运行配置摘要、PointTable、协议地址/字序/单位、设备身份、DCEMS 合法镜像与许可、源 Golden Data、三个出口的最终读回方式；标明测试分母和不可用项。
2. **启动**：独立启动 Configuration、中间件和 DCEMS；CLI 或手动启动 DG、相关 Gateway Task、Collector、Sink、Storage、Commander；等所有本轮启用 Task 的真实健康就绪，不用 sleep 代替 READY。
3. **统一激励**：一次改变 DG 模型输入，例如风机风速 10→12 m/s，记录 run_id、每个设备/点的源值、时间和生成序列。禁止三个出口分别注入不同“Golden”消息。
4. **逐跳采证**：记录源工业协议值、Collector SampleBatch、NATS/JetStream PubAck、Sink Delivery 及各目标内部指标，建立源到末端的可追踪链。
5. **三个末端读回**：用 DCEMS 实际工业采集与 Server/Admin/数据库观察、独立 Redis Client 读回、TDengine 独立 SQL + Storage 正式查询分别校验一致性。Kafka ACK 只是中途证据。
6. **控制闭环**：真实 DCEMS Server 发出 AGC/AVC/PFR 等合法命令，逐跳记录工业报文、Commander 请求/执行、DG 物理输入/输出及 DCEMS 再次采集反馈。验证模型和算法约束。
7. **故障/重启**：在整条链仍运行时注入 NATS、Gateway2、DCEMS、Redis、Kafka、Storage、TDengine、Configuration 故障，记录各末端的实际失效与恢复，不把其他出口的成功代替故障出口。
8. **裁决**：计算每条完整出口的设备/测点覆盖、数值误差、时延与可靠性；将所有必要控制子用例纳入对应 FL-DCEMS 裁决；提供 SHA、真实命令、证据路径、PASS/FAIL/BLOCKED/NOT_RUN。
9. **清理**：仅停止本轮受管业务容器，默认不删独立 Configuration、存储卷、DCEMS 用户镜像和授权文件；残留业务状态按隔离测试方案清理。

# 7. 统一全链路测试矩阵

## 7.1 数据全链路场景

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

## 7.2 DCEMS 控制闭环测试矩阵

| ID | 必测真实控制 | 最终独立断言 |
|---|---|---|
| CTRL-01 | 单设备有功上/下、零、限幅；无功正/负/零 | DCEMS 真实发令，目标设备执行与 P/Q 反馈，非目标设备不动作 |
| CTRL-02 | 启停/复位、模式切换、变化速率和惯量设定 | 真实工业写点、设备状态改变及后续物理响应 |
| CTRL-03 | 场站 AGC 目标阶跃、不可达目标、故障/禁控机组 | 独立按机组能力验证总功率、分配、速率、稳定误差、真实反馈 |
| CTRL-04 | 场站 AVC/无功及电压模式 | 方向、无功能力约束、并网点响应与模式实际生效 |
| CTRL-05 | 一次调频 PFR：死区内、边界、高低频与恢复 | 响应方向/幅值/限值、时延和退出，无旧命令继续执行 |
| CTRL-06 | 惯量响应：频率斜率正负、阈值/恢复 | 对频率变化率而非仅频率绝对值验证响应和退出 |
| CTRL-07 | 并发控制与多机异质约束 | 控制器所有权/仲裁、Fencing、幂等/顺序，无双控制、错设备和旧命令覆盖 |
| CTRL-08 | Gateway2/DCEMS 断链、陈旧测量与非法/缺失映射 | 不伪新、不虚报命令 APPLIED、不用 Redis/API 绕过工业协议 |
| CTRL-09 | 仅 ACK 但未执行、超时 UNKNOWN、反馈点缺失 | 请求级结果及物理反馈；缺真实执行证据必须 BLOCKED |
| CTRL-10 | DCEMS Server、数据库、许可、Admin/Web/API/WS | 真实 Manager/算法与采集线程在运行、真实展示和必要操作成功 |

DCEMS 的真实控制发送者必须来自 Vendor Server 的实际算法/操作路径，测试客户端写协议只能作为前置诊断，不能替代控制 E2E。已知 Vendor 自身的功能缺口如影响实际场景，应作为限制和证据登记，不能修改第三方源码绕过。

## 7.3 Storage 专项全链路验证

必须在 DG→Collector→Sink→Kafka→Storage→TDengine 的真实路径下验证 RAW/PROTOCOL/BUSINESS 三等级、PointTable 映射变更和采样时结构身份、GOOD/BAD/UNCERTAIN/NOT_COLLECTED、NULL、64 位 MIN/MAX、COUNT/AVG 精度约束、历史查询/聚合、去重、重放及 ACK 前物理持久化。不构造假 Kafka 消息来替代 E2E。30 台×500 点×10 Hz 目标和 100/300 台扩展均以本轮实测为准，旧容量报告只能作参考。

## 7.4 Redis 专项全链路验证

必须在 DG→Collector→NATS→Sink→Redis 的真实路径下验证：正确的业务点身份、时间、质量、最新值覆盖、TTL/过期、设备隔离、多采样率、重启恢复和输出目标停用；不能直接向 Redis 写测试数据并将其作为全链路 PASS。可选其他 Sink 出口仅做单独诊断，不增加本轮第四个终点。

# 8. Golden Data、观测和因果关联

## 8.1 独立真值

源数据以 DG Recording、冻结 CSV/模型初值和独立协议观察共同形成；物理模型正确性以独立参数、边界及物理守恒/能力不变量确认。点表值和工业协议由独立的地址、字序、类型、单位和缩放规则校验；不能复制被测输出作为预期值。整数、布尔、枚举精确比较，浮点按协议量化和物理模型分别设置容差。

## 8.2 三出口统一对账

每条真实源记录保存 run_id、farm_id、device_id、point_id、sequence、source_time、value、quality、采样时点表映射身份和读取窗口；沿 Collector、NATS、Sink、Gateway2、Redis、Kafka、Storage、TDengine、DCEMS 记录对应点与可确定的事件相关性。Modbus 不携带 request_id 时采用隔离目标、唯一阶跃/数值、抓包事务号、时钟窗及正式执行日志关联；无法排除歧义时 BLOCKED，不用最近相同值冒充因果。

## 8.3 独立观察与反例测试

| 观察处 | 强制证据 |
|---|---|
| DG、源工业协议 | 真值记录、模型步与设备点、协议抓包 |
| Collector/NATS | 正式 SampleBatch 和 JetStream PubAck、质量/时间/设备 |
| Sink | Realtime/Reliable Delivery、ACK/DLQ、失败重试 |
| Gateway2/DCEMS | 工业读写、实际算法消费、控制生成、请求执行及反馈 |
| Redis | 独立客户端完整读回 |
| Kafka/Storage/TDengine | 实际 Kafka 记录、Consumer offset、正式 Storage RPC 与独立 TDengine SQL |
| Commander/Gateway/DG | request_id/command_id、Fencing、真实执行结果与物理反馈 |

反例至少包括：交换两设备/两地址、反转无功方向、错误 CDAB 字序、在 Sink 旁路直接写终点、旧值伪新、协议 ACK 未执行、Kafka ACK 未入库、目标值回读未产生物理响应、工业输出回环为源。如果测试脚本不能识别其中任何构造反例，对应断言不能判 PASS。

# 9. 故障、可靠性、容量和安全

全链路持续运行时分别注入 Configuration 中断、NATS/JetStream 断连、Sink/Collector 重启、Gateway2/DCEMS 工业连接断开、Redis 中断、Kafka/Storage/TDengine 故障、Commander 命令 UNKNOWN、多 Farm 禁用等，记录每一个最终出口在故障发生前、中、后的实际读回。允许 Realtime 最新值覆盖，不允许将已由可靠队列受理的数据无条件丢弃或提前确认；Kafka ACK 不等于 TDengine 成功。Configuration DB 文件 Restore 不自动 Reload，当前有效业务配置仍继续，显式 Reload 后才采用新配置。

性能至少记录三出口贯通场景的源生成速率、采集窗口、消息/s、批/s、TDengine 行/s、CPU/RSS、积压及 P50/P95/P99，DCEMS 测量新鲜度及控制执行/物理反馈时延单独量化。控制链中任何不安全的双写、错设备执行、失效值当新值、Fencing 失效必须 FAIL。

# 10. 测试执行、覆盖与证据

## 10.1 统一测试执行

1. 校验源码 HEAD、已生成 Proto、实际 Compose、同一 OCI 镜像 digest、Configuration SQLite 1.0.0、点表、设备映射、合法 DCEMS 镜像/许可与网络。
2. 运维独立启动 Configuration 与选定基础设施，确认 READY；手动或 CLI 启动实际需要的业务容器；记录真实 Info/Status 和各启用 Task。
3. 初始化独立观察者并固定单次源激励和全部三个末端的测试分母；在没有终点旁路写入的前提下运行真实主链。
4. 逐设备/逐点同步抓取公共链、DCEMS、Redis 和 TDengine 的最终结果，独立数值与时序对账。
5. 真实 DCEMS Server 发出控制，观测 Commander→模型执行→实际反馈再读取；测试 AGC/AVC/PFR/惯量实际启用功能。
6. 在全链运行时故障注入、Reload、重启与容量测量，分别观察三末端；禁止将分段测试成功代替整条链通过。
7. 独立生成 PASS/FAIL/BLOCKED/NOT_RUN，以及详细命令、哈希、日志、时序抓包和失败追踪；清理仅本次受管资源，保留持久数据库和 Vendor 授权。

## 10.2 CLI/Contracts 覆盖

统一覆盖 `GetServiceRuntimeConfig`、View 查询、源表 Get/List/UpdateResources CRUD、GetDatabaseInfo/Check/Export/Restore、Common.GetServiceInfo/Status/Metrics/Diagnose、业务 `ServiceConfigControl.ReloadConfig`、CLI `deploy up <services>` / `deploy up --all` / `service reload` 等已定义目标；所有模块的正式业务 RPC 应按 Proto 自动枚举并覆盖正常/错误路径。

## 10.3 最小证据字段

每次全链运行必须保存 source_sha、image_digest、run_id、配置 revision/hash、Farm/Service/Task、设备/测点、激励开始/结束时间、原始源记录、三个最终出口的采样窗口、各末端预期和实测、容差、运行时健康、请求级控制执行证据、测试命令及证据路径。DCEMS 增加 Vendor 镜像摘要/DB 种子哈希/有效授权状态（不提交许可密钥）、算法模式及控制目标；Storage 增加 Kafka offset、宽表查询和独立 SQL；Redis 增加键/TTL/最新值。

## 10.4 分母与状态

所有启用设备×实际点表和工业协议映射、已启用的三出口、全部批准的 DCEMS 控制功能、故障位置和必要恢复场景在执行前确定验收分母。FAIL/BLOCKED/NOT_RUN 不得因输出简化而从分母移除。未部署的可选设备功能只有在运行前明确获批时才记 NOT_APPLICABLE。

# 11. 全链路通过条件

| 裁决项 | 完整通过条件 |
|---|---|
| COMMON_PATH | DG→工业源→Collector→NATS/JetStream→Sink 的真实公共链 PASS |
| FL-DCEMS | **公共链+Sink→Gateway2→DCEMS**，实际消费、工业读写和启用的控制闭环 PASS |
| FL-REDIS | **公共链+Sink→Redis**，独立 Redis Client 全量读回 PASS |
| FL-TD | **公共链+Sink→Kafka→Storage→TDengine**，独立 SQL/Storage 查询、物理数据和可靠确认 PASS |
| CONFIG_LIFECYCLE | 独立 Config、两引导参数、Info/Status、Reload、Restore 不联动均 PASS |
| RESILIENCE | 三出口实际全链故障隔离与可靠数据不丢失 PASS |
| CAPACITY | 全链共同负载下满足各已批准门限 |

**FULL_CHAIN_PASS=YES** 必须以上所有必测项目实际执行且 PASS。**任何单独 INT 或单出口 PASS，均不能作为 FULL_CHAIN_PASS**。若 Gateway2 工业输出与 DCEMS 的真实协议接口尚未实现、第三方镜像/许可缺失，FL-DCEMS BLOCKED 且 FULL_CHAIN_PASS=NO；不能通过修改 Vendor、模拟 DCEMS 或切到 Gateway1 绕过阻断。

不得因为“DCEMS 独立文档删除”就降低原先已有的 AGC、AVC、PFR、惯量、设备级控制、Server/Admin 或其他安全判据。真实 Vendor 因构建/协议实现缺口导致的控制功能限制应清楚记录每项限制与相应 BLOCKED。

