<h1 class="title">wind-hub 跨模块、系统验收与生产准入测试设计</h1>

<p class="subtitle">v0_1 · 20261222 · 整合候选（待 AR38 结束后批准）</p>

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

1. [文档约定](#1-文档约定)
2. [文档定位与使用方式](#2-文档定位与使用方式)
3. A 篇：跨模块集成、真实端到端测试及全链路必要条件
4. B 篇：系统部署、真实应用、系统工况及最终生产准入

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
5. 变量下标统一写成 `E_1`、`R_1`；逻辑“与”和“或”统一写成 `\land`、`\lor`。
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

# 2. 文档定位与使用方式

## 2.1 适用对象与文件状态

本文统一编排 wind-hub 跨模块集成测试、系统级验收及软件生产准入。所有被测进程、外部依赖、用例、参数及原始证据必须与同一不可变候选版本绑定。依据冻结的《跨模块测试设计》v2_24 与《系统验收测试设计》v3_0 作**结构性整合**，不以合并为理由删除任何要求、改变阈值或追认测试 PASS。

本 v0_1 为**整合候选文档**。AR38 正在使用原冻结版本开展独立复测，本文件不得替代 AR38 原始设计、评审计划、索引或签署依据；正式替换须待 AR38 完成后，逐项审核编号、追溯索引、自动化依赖及规范引用后批准。原两文件暂保留，不改写。

## 2.2 三层测试职责与权威口径

| 层级 | 内容 | 判定 |
|---|---|---|
| A：跨模块测试 | 真实业务模块协作、接口、数据与控制链路、INT/E2E 原始测试矩阵和方法 | 单段 INT 和全链路 FULL_CHAIN_PASS 分别独立判定 |
| B：系统验收 | 从独立部署、初始配置到 Web/CLI 实际业务操作及故障恢复，覆盖 SYS、OCI、ARCH | 各生产应用场景从部署至应用闭环分别验收 |
| 生产准入 | 冻结设计、15 模块、协议、性能、可靠性、真实环境、安全、两次独立证据核验 | **以 B14 为统一最终生产资格裁决；A10.11 为不可省略的全链路必要条件** |

全文 A1～A10 对应旧跨模块设计第1～10章；B3～B15 对应旧系统验收设计第3～15章。历史引用如“分册第8.11节”、“总册第14章”分别读为本文 A8.11、B14；历史 UR、UC、SC、TC、INT、E2E、SYS、OCI、ARCH 标识及表号原样保留。合并不产生第二套用例分母；重复描述的同一条件只验证一次、保留全部关联证据，不同分支仍分别执行。

## 2.3 两个主要生产业务场景

**场景 A：DCEMS 联合监控及工业控制。** 软件 PLC 由 G2 + Data Generator 构成，真实采样通过 Collector → NATS/JetStream → Sink；工业支路由 G1 与已授权的真实 DCEMS 交互，实际控制请求经 Commander → G2 → DG，反馈必须重新采集并回读。Redis → EnergyManager → Commander → G2 → DG 是独立的第二套控制路径，按设备控制权授权分别测试，不能无授权同时双主控制。Storage 历史数据、CLI/Web 真实操作与部署、配置、权限、恢复必须覆盖。

**场景 B：EnergyEvaluator 在线评价、试验及运营分析。** 同源采集经 Sink/Kafka → EE 消费、评价、事件、版本复算；Storage 可独立消费 Kafka 并提供持久化历史、查询、归档与分析。EE 的在线评价不以 Storage 可用为前置条件；需要历史或归档的功能须实测相应依赖。主动试验涉及 EM 和 Commander 的真实设备反馈；CLI、Web Server、Web App 和部署、配置、权限、恢复均须覆盖。

两场景**非互斥部署方案**，可同时存在；DCEMS 是控制系统、EE 是评价系统，不构成二选一替代。还须有联合工况核验同源数据一致性、控制权隔离、资源/故障隔离、两入口操作一致性及共享基础设施的容量。

```mermaid
flowchart TB
  P["Configuration / Deployment / CLI / Web Server / Web App"]
  PLC["Gateway G2 + Data Generator · 软件 PLC"]
  COL["Collector → JetStream → Sink"]
  DC["Gateway G1 ↔ DCEMS"]
  EM["Redis → EnergyManager"]
  EE["Kafka → EnergyEvaluator"]
  STO["Kafka → Storage → TDengine"]
  CMD["Commander"]
  P --> PLC --> COL
  COL --> DC
  COL --> EM
  COL --> EE
  COL --> STO
  DC --> CMD
  EM --> CMD
  CMD --> PLC
```

## 2.4 全生命周期验收顺序

统一采用：候选冻结与独立审批 → 真实镜像构建及独立部署 → 配置与权限 → 模块门禁 → 分段 INT → 两场景 E2E → 联合同源/控制/容量 → CLI/Web App 真实入口 → 故障、安全、恢复 → 独立证据复核 → 系统与发布门禁 → 最终生产资格裁决。每个环节沿用原用例的正常、边界、异常、恢复工况，禁止 Mock 替代业务模块，环境不足记 BLOCKED/NOT_RUN。

## 2.5 原始文档追溯及冲突处理

- 来源 A：`wind-hub_跨模块测试设计_v2_24.md`，原 A1～A10 内容与表格保留。
- 来源 B：`wind-hub_系统验收测试设计_v3_0.md`，原 B3～B15 内容与表格保留。
- 保留 `AR31_acceptance.tsv`、103 项台账、原始节点 ID、证据目录与冻结 SHA 作为原验收追溯材料，不因合并而重置。
- 若原 A 和 B 对同一条件出现不同表述，采取不弱于原冻结标准的解释并登记待裁决差异；不准静默选取宽松条款。正式取消旧文件前必须机械核验交叉引用与测试、工具、文档依赖。

---

# A. 跨模块集成与端到端测试（原跨模块设计第1～10章）

# A1. 全链路测试范围与强制要求

**跨模块配置一致性验收。** Configuration 在同一 SQLite 读事务中对全部正式业务 View 规范化计算唯一全局 `config_hash`。测试必须验证：不同 Service 在同一配置快照下取得相同 Hash；任意正式业务 View 数据变化导致全局 Hash 正确变化；整库 Restore 后新 Hash 与 View 内容一致；配置加载失败/需重启时模块保留原活动 Hash；显式 Reload 成功后模块上报新 Hash；CLI `config status` 的 SYNCED/OUTDATED/UNKNOWN 判定正确；跨无关业务 View 的变更也按全局 Hash 判定 OUTDATED。仅数据库 Schema 版本 `meta_db_version.version` 承担结构兼容性，禁止使用 `meta_config_revision`、配置 CAS 及模块专属 Hash。配置更新不自动 Reload。需检查旧契约 `config_revision` 字段迁移、Proto 保留字段号与原有业务级 expected_revision 的区分。

**软件范围。** 实体设备资格另行报告。三个出口、两条控制方案、三种设备协议与真实第三方依赖按总册第3章执行，软件未验证的分支不得转列硬件。

## A1.1 三个强制末端

<p class="table-caption">表 1-1 三个强制末端</p>

| 末端 | 必须贯通的整条实际链路 | 最终证明 |
|---|---|---|
| FL-DCEMS | Data Generator → 源 Gateway Task → Collector → NATS → Sink → Gateway1 → **DCEMS** | DCEMS 真实工业协议消费、实际设备/场站值与源真值一致；控制场景返回 DG 物理反馈 |
| FL-REDIS | Data Generator → 源 Gateway Task → Collector → NATS → Sink → **Redis** | Redis 独立客户端读回正确设备/点、值、时间与覆盖规则 |
| FL-TD | Data Generator → 源 Gateway Task → Collector → NATS/JetStream → Sink → Kafka → Storage → **TDengine** | TDengine 独立 SQL + Storage 正式查询读回物理持久化数据，含等级、质量、时间、身份和可靠确认 |

这三项不是三个只测尾端的局部 Integration 测试，**都必须包含同一个真实源以及完整公共上游**。三条数据末端均按当前 Compose 的业务服务选择集纳入统一 E2E 验收，不能用 DCEMS 实测结果代替 Redis/TDengine，也不能用 Kafka ACK 代替最终 TDengine 持久化。

### A1.1.1 PLC 设备边界与两条控制方案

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

## A1.2 全链路统一测试约束

1. 不使用测试程序直接写 Redis、Kafka、TDengine 或 Gateway1 的最终值来冒充全链路；正常测试激励仅作用于 DG 模型或真实外部源。
2. 每轮设置唯一 run_id、设备/测点集合、时间窗口和可辨认的阶跃/波形。保存源记录、实际 Collector 样本、Sink 转发和三个末端独立读回，保证每条 PASS 可以回溯到**同一次源激励**。
3. DCEMS 控制必须由其真实 Server/算法产生，再经真实工业协议写入，不能由测试客户端替代。Gateway 受理/协议 ACK 不等于模型最终执行。
4. 采用同一个 Configuration SQLite 当前配置；不再使用 YAML 版本闭包、Publish、Candidate、Bundle、配置广播和本地 Snapshot。独立启动 Configuration，CLI 不能启停/Reload Configuration。
5. 所有 wind-hub 服务在 Docker 容器中，业务服务仅以 SERVICE_ID 和 CONFIGURATION_ENDPOINT 冷启动。测试同时验证手动 Docker/Compose 和 CLI 部署等价性，CLI --all 排除 Configuration。
6. DCEMS 原始源码和镜像不可变；需要合法授权和隔离数据库。缺镜像/许可/真实功能时明确 BLOCKED，不能修改 Vendor 让测试“通过”。
7. 三末端必须分别有完整源到末端证据及报告；若任一必测出口未通过，**FULL_CHAIN_PASS=NO**。

### A1.2.1 EnergyManager 控制闭环的独立强制验收

**强制执行边界：**EnergyManager 必须从统一 OCI 发行镜像真实启动，Common 九项 RPC 与六项专用 Unary 接口均须由其真实服务注册并通过授权校验。任何服务、协议适配、运行环境或真实对端不具备时，对相应完整闭环标记 BLOCKED/NOT_RUN，不得用测试替身降低必测范围。

在三个原有**数据末端**之外，新增 `FL-EM-CTRL` 控制闭环：Data Generator → G2 → Collector → NATS → Sink → Redis → EnergyManager → Commander → Gateway G2 → Data Generator/设备反馈。该链路不取代原有 FL-DCEMS、FL-REDIS、FL-TD，也不能以仅验证 EnergyManager 算法输出代替真实执行结果。EnergyManager、DCEMS 可以分别发起控制需求，所有设备写入均受 Commander 权限、幂等、Fencing 和未知状态约束。

<p class="table-caption">表 1-3 EnergyManager 控制闭环的独立强制验收（强制分支、前置数据与业务目标）</p>

| 强制分支 | 前置数据与业务目标 | 验收权威 |
|---|---|---|
| FL-EM-CTRL | Redis 的实际设备状态、Config 有效闭包、AGC/AVC/PFR/INR/PVR 合法目标 | EnergyManager 逐轮数据、Commander 逐条请求结果、G2/DG 模型或设备的独立测量反馈 |
| FL-EM-COEXIST | EnergyManager 与 DCEMS 控制通路同时存在 | 两路控制请求的设备级权限、冲突仲裁、状态与审计，不允许绕过 Commander |
| FL-EE | 实际采集经 Sink 与 Kafka 进入 EE，Web 经授权读取 | 分区位点、原始测量、规则快照、事件与试验执行证据可关联 |

不支持相关模式或真实外部输入时，应根据冻结能力/配置记录 NOT_APPLICABLE 或 BLOCKED，不得用 Mock 调用虚构通过。

## A1.3 跨模块与系统验收的责任边界

**统一规则的权威来源是《软件设计模板》第 2.8 节，模块独立测试与验收由各模块软件设计第 10 章规定。** 本文仅定义 `tests/cross_module/` 与 `tests/e2e/` 中真实业务模块协作、故障恢复、容量与系统生产准入条件，不再承担通用模块验收规则的制定。

各业务模块的 unit/module 用例在其生产装配、公开接口、资源安全和本模块 Adapter 真实协议能力范围内独立验收；允许对上下游**其他业务模块**使用严格遵守冻结接口契约的替身，其他模块或完整系统尚未就绪不得单独阻断模块通过及下一模块开发。模块 TC 与本文件的系统 TC 各自登记独立分母、nodeid、范围 marker 和执行证据，禁止通过跨模块 PASS 抵消单模块缺陷，或通过模块 Fake 证据宣称跨模块 PASS。

**本文件执行门禁**：顺序为模块独立→分段 INT→三项业务 E2E→同源联合 E2E→系统可靠性/容量/部署。分段 cross_module 必须真实运行所有被验证的业务模块和必经中间件；完整 E2E 必须真实运行源至末端及两条控制闭环（控制权按设备独占分时验证）。测试观察者可使用独立工业协议客户端、数据库查询与抓包工具，但不能替代受测业务模块，也不得直接向中间存储写入伪造上游结果。分段 PASS 只证明指定协作契约，不能推定完整 E2E PASS；全部必要模块及系统门禁通过才可能批准生产部署。

**验收归属示例**：EnergyManager 的 EM 的 TC-01～05 仅归 `tests/energy_manager/`，可使用 Configuration/Redis/Commander/设备契约替身；真实 Commander→Gateway→设备控制反馈归本文件相应分段或 E2E 用例。Sink 的 Kafka Producer→Broker 交付确认属于 Sink 模块 Adapter 验收，Sink→Storage→TDengine 真实联合落库属于本文件；同一模块的多实例资源所有权属于其模块设计责任，跨 Configuration/CLI/多服务的部署治理另依各模块责任和系统级验收判定。

## A1.4 强制真实容器门禁

正式完整链路用例采用 `NO_MOCK_FULL_CHAIN` 门禁：真实 DG→G2→Collector→NATS/JetStream→Sink 产生同源刺激；Sink 同时写入 Redis、经 G1 Modbus 到 DCEMS、经 Kafka/Storage 到 TDengine；DCEMS 真实 Vendor 控制经 G1→Commander→G2 到 DG；EnergyManager 读取同一真实采集链到 Redis 的状态，生成独立逐机 P/Q 经 Commander→G2 到 DG。两套控制闭环分别验证 DG 物理变化重新通过公共采集链和三个出口读回。进程/容器清单、镜像摘要、工业网络抓包、源 run_id/sequence 与末端读回缺失时一律不能判 PASS。Mock/Fake/Stub、直接注入 Redis/Kafka/Modbus、模拟 Vendor 控制均不可替代其中任一环节。

分段跨模块测试同样禁止以Mock、Fake、Stub、测试内存Broker或伪Vendor Server替换任何必经被测服务；Unit Test替身证据不得计入Cross-module/E2E PASS。


## A1.5 系统级测试原始需求与异常门禁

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

# A2. 联合测试用例与业务场景

## A2.1 Level 0 系统上下文图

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

## A2.2 完整业务用例及场景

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

### A2.2.1 XMOD-UC-001 G2→Collector→NATS→Sink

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


### A2.2.2 XMOD-UC-002 Configuration→业务服务显式 Reload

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


### A2.2.3 XMOD-UC-003 Sink→Kafka→Storage→TDengine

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


### A2.2.4 XMOD-UC-004 G1→Commander→G2→DG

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


### A2.2.5 E2E-UC-001 DG 同源 DCEMS/Redis/TDengine 三出口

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


### A2.2.6 E2E-UC-002 DCEMS AGC/AVC/PFR 控制与反馈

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


### A2.2.7 E2E-UC-003 真实容器安装与 CLI/Compose 等价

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


### A2.2.8 E2E-UC-004 全链共同负载能力测量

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


### A2.2.9 E2E-UC-005 全链故障与长稳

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


### A2.2.10 E2E-UC-006 EnergyManager 真实控制闭环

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


### A2.2.11 E2E-UC-007 双控制路径授权与隔离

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


### A2.2.12 E2E-UC-008 在线评价与试验管理

**XMOD-UR-10。** 管理员在隔离环境通过 Web 发布经过验证的方案。授权调试员经 EM 试验，评价员在 EE 查询自然及试验事件，审核员独立复核。覆盖 EM 的 TC-02、TC-03、TC-05、EE 与 Web Server 的 TC-01 至 TC-09。按 E2E-TC-008-01 的正常、异常、恢复分支逐项对账。控制以 G2 与 DG 的真实协议反馈为准，评分不能替代执行证据。

## A2.3 EnergyManager与DCEMS场景追溯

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


# A3. 数据与控制闭环

## A3.1 三个出口的统一数据流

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

## A3.2 反向控制路径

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

## A3.3 EnergyManager 控制闭环与真实边界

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

# A4. 跨模块协作测试

1. **准备**：冻结源码 SHA、镜像 digest、运行配置摘要、PointTable、协议地址/字序/单位、设备身份、DCEMS 合法镜像与许可、源 Golden Data、三个出口的最终读回方式；标明测试分母和不可用项。
2. **启动**：独立启动 Configuration、全部必需的真实第三方中间件容器及真实 DCEMS Server/依赖容器；CLI 或手动启动 DG、相关 Gateway Task、Collector、Sink、Storage、Commander 和 EnergyManager；等待全部必测控制服务和 Task 的真实健康就绪，不用 sleep 代替 READY。两控制服务可在隔离设备或不同测试阶段分别执行，不能把部署同时存在解释为同设备同时拥有控制权。
3. **统一激励**：一次改变 DG 模型输入，例如风机风速 10→12 m/s，记录 run_id、每个设备/点的源值、时间和生成序列。禁止三个出口分别注入不同“Golden”消息。
4. **逐跳采证**：记录源工业协议值、Collector SampleBatch、NATS/JetStream PubAck、Sink Delivery 及各目标内部指标，建立源到末端的可追踪链。
5. **三个末端读回**：用 DCEMS 实际工业采集与 Server/Admin/数据库观察、独立 Redis Client 读回、TDengine 独立 SQL + Storage 正式查询分别校验一致性。Kafka ACK 只是中途证据。
6. **控制闭环**：分别运行真实 DCEMS Server 工业协议控制闭环及真实 EnergyManager（Redis 实测输入→目标与逐机 P/Q→Commander→G2→DG→再次采集）控制闭环。逐跳记录目标、执行、物理状态、再次反馈。两控制器同设备的冲突场景仅在核实正式授权边界后执行；无并行授权契约时必须隔离运行，验证无权请求拒绝，禁止双主站同时写设备。
7. **故障/重启**：在整条链仍运行时注入 NATS、Gateway1、DCEMS、Redis、Kafka、Storage、TDengine、Configuration 故障，记录各末端的实际失效与恢复，不把其他出口的成功代替故障出口。
8. **裁决**：分别裁决三条数据出口、DCEMS 实际控制闭环、FL-EM-CTRL 及 FL-EM-COEXIST 权限隔离场景；提供物理反馈、SHA、真实命令、证据路径、PASS/FAIL/BLOCKED/NOT_RUN。
9. **清理**：仅停止本轮受管业务容器，默认不删独立 Configuration、存储卷、DCEMS 用户镜像和授权文件；残留业务状态按隔离测试方案清理。

## A4.1 跨模块分段测试矩阵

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

## A4.2 先分后总测试执行约束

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

# A5. 测试执行与证据工程

## A5.1 测试执行与职责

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

## A5.2 测试实现与数据映射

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

## A5.3 独立证据采集

ARCH-11～15 依次核对状态所有权、事务边界、并发资源、兼容与废弃实现、规则归属。ARCH-01～15 的逐项判据见总册表8-1，签署方式见总册第15章。

同一源码版本分别登记十二个原有模块、Deployment、Web Server 和 Web App。Web App 使用原生构建、组件及浏览器验证。Deployment 与 Web Server 分别提供真实引擎和真实服务证据。缺少任一模块的完整证据时不得签发系统准入。

架构复核依次检查分层方向（ARCH-01）、跨模块调用（ARCH-02）、直接与间接协议对象（ARCH-03）、领域技术依赖（ARCH-04）、应用对具体适配器的依赖（ARCH-05）、运行时循环（ARCH-06）、公共接口（ARCH-07）、源码责任（ARCH-08）、准入覆盖（ARCH-09）和行为等价（ARCH-10）。静态扫描须结合运行时类型、请求响应、持久化结果、重放和故障注入。对同一输入比对事件时间、状态、金额、控制时序、确认位置及失败恢复。随机标识只允许按关联关系归一化，不得忽略业务差异。

每次全链运行必须保存 source_sha、image_digest、run_id、全局 config_hash、Farm/Service/Task、设备/测点、激励开始/结束时间、原始源记录、三个最终出口的采样窗口、各末端预期和实测、容差、运行时健康、请求级控制执行证据、测试命令及证据路径。DCEMS 增加 Vendor 镜像摘要/DB 种子哈希/有效授权状态（不提交许可密钥）、算法模式及控制目标；Storage 增加 Kafka offset、宽表查询和独立 SQL；Redis 增加键/TTL/最新值。


# A6. 真实容器环境与启动

## A6.1 运行资源

逐个完成总册表4-1独立部署，再执行本章联合环境启动。独立部署、单机联合、双引擎和跨管理机互斥分别留证。

Configuration 由运维独立通过 docker run/compose 启动，检查 SQLite `meta_db_version.version`（以 Configuration 正式设计的 `2.3.0` Schema 与发行 Seed 实测值为准）、DB 完整性和 Common READY。CLI 自身独立容器，可使用 docker run --rm -it 或 docker exec -it；业务由手动 docker run/compose 或 CLI deploy up / deploy up --all 创建。--all 仅包含当前 Compose 的业务服务选择集选中的业务容器，不含 Configuration、CLI、基础设施或已注释的可选服务。各容器共用固定 digest 的 wind-hub 镜像，第三方和中间件用各自镜像。

所有业务模块经 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 获取 `GetServiceRuntimeConfig`，同一 SQLite 读事务的当前配置决定 Farm/Service/Task 的期望启用状态和 Broker/设备/点表资源。业务 Service 保留一份有效内存配置。配置变更后 CLI 显式调用目标 `CommonService.ReloadConfig`，返回 APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED；配置摘要相同返回 UNCHANGED。Configuration 仅支持通过授权 Common.ReloadConfig 重载自身 Bootstrap，不因此重载业务 View 或下游业务进程；数据库恢复也不会自动 Reload 其他业务服务。

## A6.2 网络与隔离

配置与管理 gRPC 走共享 bridge 网络和 Docker DNS，Gateway2 源 Task 使用 device_field，Gateway1→DCEMS 输出 Task 使用 plant_control；二者均同时接管理 bridge。DCEMS 联测使用真实可达的工业网络/地址，不能将 bridge 内部变量读取当成 DCEMS 真实消费。NATS/Kafka/Redis/TDengine 使用隔离环境内真实第三方服务容器（可由测试独立 Project 管理，也可连接明确授权的真实外部容器）；不得以 Mock 服务、容器未启动的端口替身或单机内存模拟代替；测试不得误创建、删除或覆盖受控外部资源。DCEMS 镜像/许可/数据库独立，第三方测试环境与已有生产资产分离。

## A6.3 生命周期与状态验收

`GetServiceInfo` 返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id；`GetServiceStatus` 返回实际 runtime_state/health/dependencies 和**已生效**的 全局 config_hash/config_loaded_at/last_reload_result。Docker Running 不能替代 READY。Config 冷启动不可用时业务进程不 READY；运行中断连不销毁已生效配置。禁用 Farm 只停止新的采集/控制/派发，不能丢失已在可靠队列中的已接受历史消息。

## A6.4 资源启动及独立验收责任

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


# A7. 接口契约互操作验收

本设计不提供新的入站RPC/Proto；正式Common、Configuration与各模块软件设计是接口权威。本章规定真实服务的RPC注册、鉴权、错误以及观察验收。

## A7.1 Common与专用接口互操作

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

## A7.2 CLI与Configuration接口测试

统一覆盖 Configuration 的 `GetServiceRuntimeConfig`、View 查询与有授权的源表 Get/List/UpdateResources CRUD、GetDatabaseInfo/Check/Export/Restore、Common 九项 RPC（GetServiceInfo/GetServiceStatus/GetCapabilities/GetMetrics/GetEvents/Diagnose/GetConfig/ReloadConfig/Watch）、CLI `deploy up <services>` / `deploy up --all` / `service reload` 等已定义目标；所有模块的正式业务 RPC 应按 Proto 自动枚举并覆盖正常/错误路径。


# A8. 专项测试与测量方法

## A8.1 独立真值

源数据以 DG Recording、冻结 CSV/模型初值和独立协议观察共同形成；物理模型正确性以独立参数、边界及物理守恒/能力不变量确认。点表值和工业协议由独立的地址、字序、类型、单位和缩放规则校验；不能复制被测输出作为预期值。整数、布尔、枚举精确比较，浮点按协议量化和物理模型分别设置容差。

## A8.2 三出口统一对账

每条真实源记录保存 run_id、farm_id、device_id、point_id、sequence、source_time、value、quality、采样时点表映射身份和读取窗口；沿 Collector、NATS、Sink、Gateway1、Redis、Kafka、Storage、TDengine、DCEMS 记录对应点与可确定的事件相关性。Modbus 不携带 request_id 时采用隔离目标、唯一阶跃/数值、抓包事务号、时钟窗及正式执行日志关联；无法排除歧义时 BLOCKED，不用最近相同值冒充因果。

## A8.3 独立观察与反例测试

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

## A8.4 基于实测的容量与可靠性基线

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

## A8.5 业务场景与测试 ID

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


## A8.6 E2E 专项验证与验收条件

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


## A8.7 测试设计与实现映射证据

每项测试从需求、场景及异常分支追溯到当前提交实际收集的参数化测试标识。反查无需求归属的用例，核对范围与目标分类。执行证据保存在独立报告中。

按总体设计完整性规则，缺实现的测试必须在最终追溯矩阵标为 `MISSING`，部分覆盖标为 `PARTIAL` 且写明缺少的断言、依赖或业务边界；只在实际已收集、断言充分时标为 `IMPLEMENTED`。静态测试函数候选不能代替精确参数化 nodeid，跨模块测试不能用不同范围的类似测试抵销缺失。

## A8.8 多采样率及可靠性组合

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


## A8.9 DCEMS 功能级验收矩阵与故障验证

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

## A8.10 EnergyManager 故障与性能量化

<p class="table-caption">表 8-10 EnergyManager 故障与性能量化（分类、工况）</p>

| 分类 | 工况 | 核验要求 | 裁决 |
|---|---|---|---|
| 已批准硬约束 | 控制周期、授权、设备 P/Q 可行性及实际指令限制 | 按 EnergyManager 冻结要求逐轮判定，不因超载放宽安全不变量 | TARGET_PASS/TARGET_FAIL |
| 能力探索 | 增加设备数、周期并发、输入更新速率及订阅连接 | 在事先确定的合理时间预算内测量最高持续合格负载及首次失效档位，不强行编造吞吐目标 | MEASURED |
| 故障恢复 | Redis/Commander/Configuration/G2 断连、旧配置和在途命令 | 分别记录故障检测、拒绝、不安全动作数量（应为零）及恢复时延；安全状态优先 | 按安全不变量判定并报告实测 |
| 共同控制 | DCEMS 与 EnergyManager 同时发命令 | Commander 的设备权限与 Fencing 不可被双输入路径突破 | TARGET_PASS/TARGET_FAIL |

若没有探测到上限，明确写“未触及上限”；不能把最高测试负载描述为物理上限。各项统计在整个真实控制链路运行期间收集，不以孤立算法 benchmark 代替。


## A8.11 PLC 多工业协议覆盖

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

# A9. 测试配置与环境基线

## A9.1 配置单一权威与生效语义

正式验收前同时锁定总册表9-1。若缺少目标值，应在能力测量后另行批准并重新执行生产验收。

Configuration使用独立Bootstrap，SQLite `meta_db_version.version=2.3.0`表示Schema兼容性。全部正式业务View唯一全局`config_hash`；业务Service冷启动或显式Reload获得完整类型化DTO并独立记录最后成功生效Hash。恢复数据库不隐式触发下游Reload。Configuration自身的授权Common.ReloadConfig仅重载自身Bootstrap。

## A9.2 运行前锁定的真实配置

| 配置类别 | 权威及执行前核验 |
|---|---|
| 管理DNS | 固定`configuration`，默认`configuration:50051`，不可回退固定IP；换IP必须重新解析 |
| 业务组件 | 统一受控wind-hub OCI镜像、Service/Task/设备/点表正式配置、真实健康和权限 |
| 中间件 | NATS/JetStream、Kafka、Redis、TDengine均为真实服务容器；隔离卷及独立客户端读回 |
| Vendor | DCEMS真实未修改的Server和必要配套容器、合法许可证、真实工业协议和独立数据 |
| 工业网络 | G2现场`device_field`、G1场站`plant_control`、共享管理Bridge，真实协议身份、地址及方向 |
| 测试基线 | 每轮run_id、源激励、Golden Data、三个末端、两种控制路径、故障窗口与分母执行前冻结 |


# A10. 测试用例与准入裁决

## A10.1 数据全链路场景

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

## A10.2 用例测试与验收

11项完整跨模块与E2E用例均使用真实启动的业务和第三方容器，其正常、异常、恢复分支分别记载独立证据；不得将下游直写、Mock、Fake、Stub、替代Vendor Server的测试或单模块函数测试计为本章TC通过。

### A10.2.1 XMOD-TC-001-01 G2→Collector→NATS→Sink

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

### A10.2.2 XMOD-TC-002-01 Configuration→业务服务显式 Reload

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

### A10.2.3 XMOD-TC-003-01 Sink→Kafka→Storage→TDengine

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

### A10.2.4 XMOD-TC-004-01 G1→Commander→G2→DG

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

### A10.2.5 E2E-TC-001-01 DG 同源 DCEMS/Redis/TDengine 三出口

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

### A10.2.6 E2E-TC-002-01 DCEMS AGC/AVC/PFR 控制与反馈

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

### A10.2.7 E2E-TC-003-01 真实容器安装与 CLI/Compose 等价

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

### A10.2.8 E2E-TC-004-01 全链共同负载能力测量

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

### A10.2.9 E2E-TC-005-01 全链故障与长稳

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

### A10.2.10 E2E-TC-006-01 EnergyManager 真实控制闭环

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

### A10.2.11 E2E-TC-007-01 双控制路径授权与隔离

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

### A10.2.12 E2E-TC-008-01 在线评价与试验管理

**环境与输入。** 使用同一构建的真实服务、独立工作卷和项目。G2/DG 提供可复现实测源，经 Collector、JetStream、Sink、Kafka business Delivery 送达 EE。实时生产输入仍按 Redis 路径送达 EM。Web 经 HTTPS 发起授权操作。按实际生成信号和采样时间独立复算，不向中间件直接注入评价结论。

1. **E2E-SC-008-N。** 空工作卷首次初始化，逐表核对协议、单位、点及点表的主键与行数。追加风场，分别保存、发布、通知和核对。单项及全部部署验证停止状态，显式启动后验证任务。执行单机、群组、重复和参数扫描，核对每轮控制权、退出恢复和评价版本。以 EM、Commander、设备反馈和浏览器四方证据对齐时序。
2. **E2E-SC-008-E。** 同一设备分别施加保持恰好 20 秒和超过 20 秒的真实采样序列，另测无响应、质量缺失、跨月窗口和重叠条款。核对候选排除、合同判定、未稳定与数据不足的区别。断开 Storage、重启 EE、切断 Watch、撤销权限、制造失效发布基准和确认前掉线。验证无重复试验、无伪造发令时间、跨场泄露为零。无 EE 时生产周期仍继续。
3. **E2E-SC-008-R。** 恢复服务后核对分区前缀、原始样本标识、持久事件键与重复数。比较已保存的原判、同版重算及异版差异。没有历史证据的区间必须保留缺口。复核争用只允许一个后继。通过不依赖 EM 的第三方实测目标和反馈重复在线评价。

**裁决。** 同一 run_id 下保留输入时标与质量、配置版本、分区范围、响应指标的独立预期、误差边界、浏览器回执、台账、审计和原始库前后摘要。正式全链场景在隔离可控时钟环境跨账期，禁止改动生产时钟。实际时间分辨率不足的场景列为未验证。任一越权、重复控制、事件重复计费、未经证实的合格或重启重发均判失败。

## A10.3 DCEMS 控制闭环测试矩阵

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

## A10.4 Storage 专项全链路验证

必须在 DG→Collector→Sink→Kafka→Storage→TDengine 的真实路径下验证 RAW/PROTOCOL/BUSINESS 三等级、PointTable 映射变更和采样时结构身份、GOOD/BAD/UNCERTAIN/NOT_COLLECTED、NULL、64 位 MIN/MAX、COUNT/AVG 精度约束、历史查询/聚合、去重、重放及 ACK 前物理持久化。不构造假 Kafka 消息来替代 E2E。30 台×500 点×10 Hz 目标和 100/300 台扩展均以本轮实测为准，旧容量报告只能作参考。

**控制增量验收边界。** CTRL-01 按对应物理量选择响应通道，同时保留全部反馈约束。CTRL-03 先确认场站入口与成员范围，不得将单机写入当成场级分配。CTRL-02、04 在本次增量范围内延期，保留完整用例，不能登记为通过。CTRL-05、06 仅在签发清单显式指定 MEASURED 时测量扰动、同一步频率及变化率和现场功率反馈，逐阶段留存，不能据此认定调频或惯量闭环达标。正式资格模式仍要求批准的判据。

**单机跟踪和越界。** 恒风工况单独签发，固定风速和风向，关闭湍流，仅验证确定性跟踪，保留各阶段原功率区间、样本数和期限。原湍流工况单列报告。对于 DCEMS 的 0～2000 kW 有功入口，显式签发的 4500 kW 越界负例必须返回指定范围错误，保留 G1 历史锚点，观察窗内无目标写入且 DG 连续步设定不变。应答拒绝不证明下游限幅执行，原下游限幅试验仍需单独证明。

**物理时标诊断。** 按单点窗口内唯一且一一对应的 Modbus FLOAT32 值报告采样时刻与 DG 时刻之差。重复数值不认领，诊断不得替换原覆盖率或更改时间容差。

**CTRL-07 同设备并发。** 两次合法独立请求逐一关联 G1、Commander 与 DG。按 Commander 受理顺序核对同设备 FIFO，前条结算不得晚于后条开始执行，逐条以独立 DG 录制核实请求身份、实际目标、执行步与该步设定值。两次快速写入可能落在同一上位机采样周期，末条执行后在签发的期限内另核对 DCEMS 实测有功反馈范围。不得用一次回采证明两条指令各自稳态跟踪。禁止重复、倒序及执行重叠，不对整个窗口施加只允许成功一条的限制。

**CTRL-08 暂停恢复。** 隔离栈须有本次暂停期间发往目标 G1 的真实目标写入证据。客户端超时、明确失败和成功应答单列，均不能证明控制执行。不得重发不确定请求。须保留连续事件锚点和目标路由，恢复后积压目标写入、Commander 提交及 DG 执行均为零。独立核对物理步与恢复后新指令，缺少真实发包证据时阻断。断链期间不要求 DCEMS 返回成功。

## A10.5 Redis 专项全链路验证

必须在 DG→Collector→NATS→Sink→Redis 的真实路径下验证：正确的业务点身份、时间、质量、最新值覆盖、TTL/过期、设备隔离、多采样率、重启恢复和输出目标停用；不能直接向 Redis 写测试数据并将其作为全链路 PASS。可选其他 Sink 出口仅做单独诊断，不增加本轮第四个终点。

## A10.6 完整链路验收边界及阻断处理

完整 E2E 必须使用实际同源生成数据与真实工业控制。每个规定场景的验收分母在测试执行前冻结：源 DG/G2、Collector、NATS/JetStream、Sink、Redis、G1/Modbus、Kafka/Storage/TDengine 以及要求 DCEMS 控制反馈的 Commander/G2/DG 逐跳验证；源身份、点表及协议地址、过程时标、Ack/Offset、终端读回、命令实际状态和物理反馈需有独立证据。

DCEMS 许可、网络或第三方实际消费者不可用时，**涉及该真实消费者的完整场景标记 BLOCKED**，不得用替代客户端、直接写消息队列或缩减三出口分母取得 PASS。Storage 历史重映射、Gateway Sink 目标身份冲突、部署环境与质量故障注入均以正式负面测试覆盖；任何失败、跳过及未执行应保留在分母和验收报告中，不能把阶段性历史结果写为当前设计通过结论。

## A10.7 Storage 真实落地专项矩阵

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


## A10.8 DCEMS 工业协议接口与模型能力验收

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

## A10.9 EnergyManager 真实控制全链路专项验收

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

## A10.10 证据分母与状态

**验收门禁与设计证据边界：** 本文档定义的是目标验证条件，静态修订或 Descriptor 对照不等于测试执行。先通过各模块的最小 UC 工况，再判定跨模块分段与全链路；测试框架标记按总体设计第 6.3 节的维度分类，所有 Marker 与 pytest nodeid 以实际收集的测试源码 SHA、nodeid 和正式设计需求为准。对新增的 Watch / 配置 Hash / 工业协议互操作工况，若生产接口或真实依赖尚未具备，则保留 NOT_IMPLEMENTED（能力差异）与 BLOCKED/NOT_RUN（执行裁决），不得登记 PASS。

所有启用设备×实际点表和协议映射、三条数据出口、DCEMS 与 EnergyManager 的必测控制闭环、双控制通路权限隔离、故障位置和恢复场景均在执行前固定分母。FAIL/BLOCKED/NOT_RUN 不得因输出简化而从分母移除。未部署的可选设备功能只有在运行前明确获批时才记 NOT_APPLICABLE。

## A10.11 全链路及生产准入条件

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



### A10.11.1 EnergyManager 验收裁决与完整性

对 EM-E2E-01～10 十项场景分别报告 PASS、FAIL、BLOCKED、NOT_RUN 和 NOT_APPLICABLE；配置、硬件或许可未具备时不以模拟值补齐完整链路。所有控制路径要求独立观测设备/模型反馈，满足安全不变量优先于性能探索。验收记录需包含输入时间窗口、真实容器版本、全局 config_hash、命令 request_id 与故障注入证据。

全链路验收报告除原三数据出口外必须单列 `FL-EM-CTRL` 、`FL-EM-COEXIST` 和 `FL-EE`。分别记录场景总数、PASS/FAIL/BLOCKED/NOT_APPLICABLE 各自分母、执行版本、环境及真实独立证据。任何必须场景因容器缺失、许可证、接口未实现或配置缺口导致无法执行，必须如实标记 BLOCKED；不能将“未执行”计为通过，也不以 DCEMS 现存已知服务缺陷自动否定 wind-hub 自身通过的已完成子项。

针对两个控制分支分别判断：计算目标正确、Commander 真实接收与执行、G2/设备有可观测反馈、异常闭锁与恢复安全。总体设计仅确认两套控制需求均经 Commander，没有赋予同设备无条件双主站控制权。必须按实际设备授权验证，未定义安全并发授权时只允许分别运行并验证无权请求拒绝，不能凭测试设计引入新的仲裁协议。没有真实设备/模型反馈时不能裁决完整控制闭环通过。



### A10.11.2 全套生产代码准入最终裁决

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

## A10.12 系统级需求—用例—场景—测试双向追溯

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

## A10.13 统一验收分母与故障判据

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


---

# B. 系统验收与最终生产准入（原系统验收设计第3～15章）

# B3. 验收边界与分母

## B3.1 原有要求的继承

分册第1～3章、第10章的十项系统需求、四项分段用例、八项完整业务用例、全部子场景和对应测试保持原义。第4章的十三段与总册表5-1合并执行。三出口同窗对账、控制权切换、真实第三方控制算法、独立效果复核及无 Storage 的在线评价继续分别判定。原表10-21和10-22为必要条件，最终放行还须满足本册第14章。

<p class="table-caption">表 3-1 模块验收来源与判定对象</p>

| 对象 | 必查依据 | 交付边界 |
|---|---|---|
| Core、Contracts | Core 第10章，Common 第7章，全部协议文件和生成物 | 真实库安装、公开能力、服务声明、序列化和兼容性，由真实调用者验证 |
| Configuration、Collector、Commander、DG、Gateway、Sink、Storage | 各自第1、2、7、9、10章和全部专项表 | 运行实例、任务所有权、数据契约、故障处置、重启及状态回读 |
| EM、EE | EM 五项主用例及各控制分支，EE 的 TC-01～09 | 输入时标、控制状态、权限、计算真值、业务版本及副作用 |
| Deployment、CLI | DEP-TC-001-01～010-01，CLI TC-01～07及原始命令表 | 两个调用方共用部署能力，逐入口验证计划和实际资源 |
| Web Server、Web App | 服务 TC-01～09、表7-1和7-2，页面表3-1及第9～11章，分册表10-26 | 集成后的每项业务、角色、可见效果和实际写入 |

同一能力的简称、带模块前缀的编号和历史编号保留对应关系。用模块、正式用例、分支、业务对象、版本及参数元组识别执行项。逐项记录原始要求、关联用例、正常、边界、异常、恢复工况、精确节点、命令、输入、独立预期、实际、证据与结论。没有自动节点的人工项目使用预先批准的操作编号并附原始记录。禁止把缺少实现的项目从清单移除，或用测试函数数目代替工况数。

## B3.2 软件和现场资格

软件验收使用真实运行的 G2 与 DG 作为设备侧，分别跨网络验证 Modbus TCP、IEC 104、ADS/AMS。保留分册第8.11节各协议的采集、三出口、控制、通知、异常及恢复组合。额外独立软件对端可补验证特定协议能力，不能替代规定的完整闭环。DCEMS 侧固定同一 G1 与真实授权 Vendor 组件。容器、独立引擎、网络、许可及真实中间件均属于软件环境。

按项目负责人本轮决定，实体 PLC、TwinCAT 实机和实际场站设备兼容性列入现场清单，保留节点和未测状态，单独计算。只有确需实体设备的项目可归入现场清单。软硬混合用例须拆出全部可由软件对端完成的断言。现场未测不阻断软件资格，也不产生现场投运许可。

# B4. 独立部署和交付验收

使用同一候选的正式发行物，在清洁主机或隔离引擎独立复建。可共用基础镜像，每个进程必须能单独创建、配置、启动、停止、重建和回退。禁止挂载源码、复用开发环境或由测试程序代行业务。逐一撤去非必要服务，核对声明的最小依赖。必要依赖未就绪时按模块契约拒绝启动或明确降级，禁止虚报就绪。

<p class="table-caption">表 4-1 独立部署试验与最小业务证明</p>

| 编号 | 交付对象 | 独立启动与正向观测 | 反例及恢复 |
|---|---|---|---|
| OCI-01 | Configuration | 挂载正式配置卷，独立查询版本和全局摘要，备份后恢复 | 损坏输入拒绝，重建后核对旧库与摘要，不隐式通知 |
| OCI-02 | DG | 给定模型、种子和时钟，独立观察设备步、物理量及指令响应 | 中断通道后恢复，核对场景代次与时间连续性 |
| OCI-03 | Gateway G1 | 独立运行场站角色，真实 Modbus 客户端读值，核对受权写入转发 | 旧租约、非法地址、失权请求无有效下游动作 |
| OCI-04 | Gateway G2 | 独立运行设备角色，三协议分别读写，独立核对模型状态 | 断开重连、代次切换及越界写入，G1/G2 空间不得串用 |
| OCI-05 | Collector | 加载真实采集计划，经协议读样并核对发布批次 | 对端失联和计划换版后核对质量、采样时标与旧代清退 |
| OCI-06 | Sink | 从真实 JetStream 消费，按配置同时核对各出口 | 分支阻塞、丢确认、重投和死信恢复，逐消息核对 |
| OCI-07 | Commander | 受权提交后按设备核对顺序、执行和终态 | 在途断连、许可失效和重启，未知结果不得自动重发 |
| OCI-08 | Storage | 新卷建库、消费、独立 SQL 与正式查询逐行核对 | 中断写入后重建，检查模式版本、持久化与提交位置 |
| OCI-09 | EM | 从真实 Redis 取运行输入，核对控制周期与逐机目标 | 失鲜、解列和试验退出，验证限值、解除与回退 |
| OCI-10 | EE | 独立消费业务值，在 Storage 停止时完成在线判定 | 新组、再均衡、硬退出后核对账本、事件及连续位点 |
| OCI-11 | Web Server 与正式 Web App | 校验静态制品摘要，受信 HTTPS 登录，在 Configuration 未启动时编辑工作库 | 服务重建后重登，回读持久业务，断网不得回退到示例数据 |
| OCI-12 | CLI | 用正式镜像运行一次性命令和交互会话，核对输出与退出码 | 无凭据、撤权、中断、超时后检查通道和进程释放 |

Web App 另验独立生产构建、静态资源版本、缓存失效和历史路由刷新。由 Web Server 托管，无须附加前端守护进程。Core、Contracts、Deployment 是库，必须在安装包和消费方镜像内验证，禁止以增加空进程完成计数。

每行均记录镜像摘要、架构、入口、最小挂载、配置来源、网络、端口、限额、健康探针、业务就绪时刻、停止期限、退出码、日志及前后卷摘要。分别注入错误配置、资源不足、依赖迟到、正常停止、强制退出、同版重建和升级回退。检查无孤儿进程、重复所有者和未授权卷变更。外部依赖只观测，不执行生命周期操作。不可逆迁移先在独立卷验证恢复和旧版读回，未证明可回退不得放行。

# B5. 跨模块协作

分册 INT-01～13 逐段先验。以下新增段均使用正式边界，正常与拒绝路径均需观察下游。编号对应第12章用例，任一段失败须定位第一个分歧点。仅读取 HTTP 状态、端口连通或容器存活不足以证明成功。

<p class="table-caption">表 5-1 补充分段、业务场景及独立观察点</p>

| 编号 | 实际协作 | 必须观察的结果与反例 | 系统用例 |
|---|---|---|---|
| INT-14 | 浏览器与 Web Server | 正式制品、全部页面动作、身份和请求匹配，服务断开时显示缺失且无本地伪成功 | SYS-TC-01～10 |
| INT-15 | CLI 与受管服务 | 真实接口发现、调用、取消、退出和服务端结果，拒绝输入无写入 | SYS-TC-03 |
| INT-16 | 两入口与 Deployment | 同一基线计划相符，操作后由引擎读回，外部实例未变 | SYS-TC-01、09 |
| INT-17 | 工作库、Configuration 与各服务 | 保存、发布、显式通知及逐实例生效分列，基准过期零提交 | SYS-TC-02 |
| INT-18 | 监控、订阅、历史与趋势 | 同源时标、质量和换算一致，断流后补读或标明缺口 | SYS-TC-04 |
| INT-19 | 事件、告警、故障与录波 | 事件唯一、窗口正确、文件可核，归档失败无伪链接 | SYS-TC-05 |
| INT-20 | Web、Commander、设备与再采集 | 逐次核对回执归属、协议终态、模型执行步与实际反馈，失权无发令 | SYS-TC-06 |
| INT-21 | 探索、分析、归档与导出 | 冻结样本独立复算，取消、篡改与归档失败不得产出有效文件 | SYS-TC-08 |
| INT-22 | 治理、质量、血缘与实存 | 抽取资产追至源与末端，移除证据后关系标为未知 | SYS-TC-04、08 |
| INT-23 | 身份、会话、确认与审计 | 多用户跨场、撤权、下载及订阅隔离，审计不可写时阻止特权动作 | SYS-TC-10 |
| INT-24 | 主机、引擎与部署恢复 | 第二台中断时停止后续，未知回执先核实，竞争操作不能双重生效 | SYS-TC-09 |
| INT-25 | 跨模块配置与回退 | 逐实例观测代次，旧响应不覆盖新状态，回退后重新核对 | SYS-TC-02、11 |
| INT-26 | 全系统备份与恢复 | 从独立介质恢复，比较库、文件、位点、未决意图及设备写入次数 | SYS-TC-11 |

# B6. 真实运行环境

先封存源码、锁文件、生成物、镜像清单、数据库快照和引导配置。隔离项目、卷、端口、主题、消费组、Redis 逻辑库与时钟。记录第三方版本、许可证状态、信任根及依赖就绪时间线。数据库重启前后核对宿主映射与真实连接位置，固定映射或由正式发现机制重新解析。备份工具须与服务版本匹配。环境预检失败保留首次结果。

单主机、同一管理机访问两个独立引擎、不同管理机竞争同一引擎分别执行。核对引擎身份、独立资源域及管理机身份，别名或同一守护进程的两个连接不算两个引擎。前两项不得替代第三项。对同一资源并发提交相冲突的操作，由引擎侧证据证明至多一个取得执行权，另一方明确拒绝且未产生副作用。文件锁仅证明本地协作。原单管理机申请范围只描述已有能力，跨管理机项目保留在完整验收分母内。

分段环境、三出口联合负载环境及浏览器环境均须绑定同一候选。不同试验分别编号，联合场景在同一运行内同时取证。外部服务缺失记为阻塞，禁止接入在运电场补测。试后按项目身份清理并回读，确认外部服务与其他项目无变更。

# B7. 接口与数据对账

按正式协议文件提取服务和方法，逐一与注册表、反射结果、客户端、配置绑定和运行权限对照。Common 九项须在每个适用服务实测，专用方法按服务逐一实测。对照请求和响应类型、缺省与显式零值、错误码、超时、撤权、流取消、首次快照及断点缺口。字段正确但单位、时标、对象归属或下游作用错误均失败。

HTTP 按方法与路径模板区分，实例化资源类别、动作、分页、空数据、失效版本和角色。逐个比较正式设计、前端发出、服务注册和真实效果。多态接口按业务动作拆分。登记仅在运行中发现的路由并核定归属，预览接口不得成为生产依赖。菜单预留与服务端已有能力分别核对，禁止把已要求的事件、录波或评价能力随预留菜单一起豁免。

对每次业务变化贯通风场、实例、版本、操作键、回执、时间窗口和终点标识。未透传统一标识时用可复核的关联表证明对应关系。按分册第8章独立计算源值、协议量化值、业务值和落库值，核对质量、缺口和误差界。实时分支按新鲜度与覆盖率判定，可靠分支按身份逐条核对。JetStream 逐消息确认，Kafka 按分区连续前缀提交。分别注入非连续成功、重复、乱序和提交中断。确认不等于消费完成，协议应答不等于设备执行。

# B8. 架构与行为等价

<p class="table-caption">表 8-1 架构评审项与独立核验要求</p>

| 编号 | 对象 | 必查事项 |
|---|---|---|
| ARCH-01 | 分层 | 核对职责和实际依赖方向，组合根负责装配。 |
| ARCH-02 | 跨模块 | 跨模块只用允许的稳定接口，无私有实现穿透。 |
| ARCH-03 | 协议对象 | 检查直接与间接 Protobuf、生成枚举、返回消息回流和映射后的对象类型。 |
| ARCH-04 | 领域技术依赖 | 领域不操作 SQL、HTTP、RPC、消息客户端、进程及 Arrow 传输。 |
| ARCH-05 | 应用适配器 | 应用不构造或直接依赖具体适配器，检查隐藏回调及运行时注入。 |
| ARCH-06 | 循环依赖 | 区分 TYPE_CHECKING 和实际循环，干净进程变换导入顺序并启动。 |
| ARCH-07 | 公共接口 | 公共入口可用，私有函数无跨模块调用，包和镜像可加载。 |
| ARCH-08 | 源码责任 | 设计、源码、实际调用链三向对应，迁移后无同职双实现。 |
| ARCH-09 | 准入覆盖 | 15 个模块均有有效测试入口和原件，识别重叠及漏选。 |
| ARCH-10 | 行为等价 | 比较 R3 与候选的契约、DDL、控制时序、消息、回放和故障恢复，预期修复单列。 |
| ARCH-11 | 状态所有权 | 每个状态有权威写入者，代次、重启与并发一致。 |
| ARCH-12 | 事务边界 | 明确事务范围，注入序列化、提交、外部副作用阶段失败。 |
| ARCH-13 | 并发资源 | 实测锁粒度、取消、背压和资源上限，无泄漏和跨资源饥饿。 |
| ARCH-14 | 兼容与废弃实现 | 查旧路径、无调用代码、冗余兼容层、无意义包装与空目录。 |
| ARCH-15 | 规则归属 | 业务决策有唯一责任层，协议映射和存储不得暗含业务分支。 |

第10项保留 R3 对照，另与最近冻结基准逐项比较。纠错项单列原错误、批准目标和新预期。第13项须以两个独立会话验证慢速远端命令查询期间其他会话仍可完成，设置受控屏障，在释放远端前观察无关请求完成。等待期间切换风场、撤权或取消，验证迟到回执不得越权返回、覆盖新状态或触发重发。第15项追踪授权、回执归属及远端编排的实际调用层。不能以迁移文件或通过导入检查替代上述验证。

# B9. 生产验收配置

每个交付配置在正式执行前填写表9-1并由需求责任人冻结。填入具体值、单位、统计窗口、来源条款及批准记录。无正式目标时仅能做能力测量，生产资格待定。试验后不得选取有利的重复轮次或改用观测峰值作为验收阈值。

<p class="table-caption">表 9-1 待签署的生产条件与判定方式</p>

| 项目 | 必填内容 | 通过条件 |
|---|---|---|
| 范围与规模 | 主机预算、实例、设备、点、频率、协议、可靠分支、并发用户与混合读写 | 全部目标同时施加，实际源频率和用户操作率可核 |
| 时效与准确性 | 各路径 P95、P99、最大时限、控制周期、时钟误差、丢弃规则和数值容差 | 逐窗口逐分支达标，超时和缺样计入分母，安全约束逐次满足 |
| 持续运行 | 预热、额定时长、重复次数、采样间隔、内存与积压增长限值、句柄及磁盘预算 | 每轮独立达标，停载后在限期内排空并回收，无无故重启 |
| 恢复 | 各故障检测时限、可容忍数据损失、恢复时限、追赶与人工恢复步骤 | 从故障发生至实际业务回读恢复计时，可靠确认数据零不可解释损失 |
| 负载隔离 | 查询、归档、重算和导出配额及控制链预算 | 施压时控制与采集保持原期限，超配业务受限且原因可查 |

# B10. 执行顺序与记录

冻结范围后先做静态、构建及收集核对，再做模块、真实适配器、独立部署、分段、完整链路、入口与专项。失败后允许隔离诊断，保留正式失败，严禁拼接不同候选的最好结果。每次正式重跑使用新的证据目录。

完整收集清单只有一个权威生产者。执行前在计划中指明该步骤。若发布流程内置全量收集，由其产生正式清单，前置探索性收集单独保存。出现两份正式清单必须判流程失败并调查，禁止事后删除一份。按完整参数化节点对账，保留失败调用、清理错误、跳过原因和阻塞判定。一个节点含多个事件时保留全部事件，节点按最差状态只计一次。JUnit 声明与原件不符时保留原始字节、失败回执和原因，禁止为使数量一致而删事件。

按候选分别列出收集、执行并集、遗漏、未知、重复及混合状态。硬件单列，软件差集必须为空。发布脚本未选择的可靠性、性能、系统、浏览器和人工项目仍须由对应正式阶段覆盖。静态检查与契约矩阵成功不得替代实际业务验证。

# B11. CLI 与 Web App 真实业务验收

## B11.1 浏览器与业务模块

从全新浏览器上下文打开正式地址，校验证书链、主机名与静态资源版本。检查未启用模拟服务、拦截响应、演示数据或开发代理。独立断开一个实际下游，验证对应页面失鲜、不可用或明确标示最后有效时间，恢复后与独立读取一致。开发 Mock 和正式响应的差异比较仍按分册执行，两类记录隔离。

逐项执行 Web App 表3-1、第9～11章、分册 WEB-01～16 及 Web Server 表7-1、7-2。每个可操作控件从真实可见入口开始，保留操作前、进行中、完成后画面，动态内容至少跨两个刷新周期。检查不同视口、主题、缩放、表格、长文本、加载、空态、禁用和错误提示，图表核对源样本、单位、时间轴、空段、聚合及筛选范围。覆盖键盘操作和高风险二次确认。沿用原有交互、视觉与功能三种判定及独立复测要求。只调用接口不能证明页面操作成功。

<p class="table-caption">表 11-1 页面验收组与实际效果</p>

| 原编号 | 实际操作 | 独立判据 |
|---|---|---|
| WEB-01、02 | 设备筛选、趋势、事件定位、确认、录波下载 | 源样本和事件记录与页面一致，先恢复后确认、规则换版、缺口和重连逐项验证 |
| WEB-03～06 | 全场及单机控制、参数草稿、试验、评价、复核 | 取消零写入，提交核对实际生效版本、设备步、回退、原判与重算，复核竞争仅一人成功 |
| WEB-07～09 | 实时与历史查询、六种分析工具、六类主题 | 固定相同样本和边界，由独立计算或参考样本核对图、数、文件与取消状态 |
| WEB-10～13 | 项目、部署、链路、任务及诊断 | 核对工作库、正式库、实例状态和引擎，覆盖五类任务及评价任务，任务停止后无排队重放 |
| WEB-14～16 | 治理、用户、审计、偏好及全局入口 | 实存与配置分别展示，跨场不可见，撤权后会话、流和下载同步受限，退出清缓存 |

逐动作执行允许、拒绝、取消、重复、过期、并发和写后断链。按正式语义区分本地草稿、远程保存和运行生效。预留页面核对提示与零副作用。若页面、接口或需求定义冲突，保留两侧条目并阻断该项签署。

## B11.2 命令与共用能力

CLI 第1章表1-3、1-9、1-16、1-22、1-23、1-28 逐行验证。按设计分别覆盖交互、一次性、帮助、输出格式、输入文件、取消与进程退出。TC-01～05 逐项核对实际容器、配置文件、接口发现和 Common、专用调用。TC-06 在隔离授权环境验证全部规定的诊断能力、边界拒绝、部分成功和取消恢复。TC-07 在背压、远端先结束和中断竞争下检查退出码、通道释放及显式重连。不得以订阅覆盖代替诊断覆盖。

共用操作从相同初始快照分别经两入口执行，对照权限、配置摘要、计划、终态、审计归属和资源变化。再由一端写入，另一端回读并提交过期基准，确认冲突处理。仅一端支持的能力按正式契约验收，不能强行增加对等操作。

# B12. 生产业务场景

系统需求 SYS-UR-01～11、业务用例 SYS-UC-01～11 与表中同尾号测试一一对应，跨场景关系由表5-1和原分册给出。每行第二列定义业务目标及参与方，第三列定义执行步骤与预期，第四列定义边界、异常与恢复。按尾号分别登记正常 N、边界 B、异常 E、恢复 R，逐分支给出原始输入、独立预期、实测及结论。编号示例为 `SYS-UR-01`、`SYS-UC-01`、`SYS-SC-01-E`、`SYS-TC-01`，同类分支追加顺序号。所有涉及设备动作的试验均在隔离软件环境进行。

<p class="table-caption">表 12-1 从用户任务到独立可观察结果</p>

| 编号 | 目标和来源 | 初始条件、操作及应有结果 | 边界、故障与恢复 |
|---|---|---|---|
| SYS-TC-01 | 空环境建场，WEB-10～12、E2E-UC-003/008 | 无工作卷，从原库生成工作库，创建风场、绑定点表、部署后核对停止状态，显式启动后观察首批真实样本 | 已有工作库时不得覆盖，损坏导入拒绝，中断后重启核对两库及实例唯一性 |
| SYS-TC-02 | 版本发布，XMOD-UC-002 | 两人同基准编辑，保存并发布一版，核对正式摘要，再通知目标实例并逐个回读 | 第二人旧基准拒绝，单实例掉线时保持部分生效记录，恢复后显式补通知 |
| SYS-TC-03 | 运维查询，CLI TC-01～07 | 使用只读和管理身份执行第11.2节各组，核对服务端请求、输出及进程终态 | 空结果、非法输入、撤权、断流与中断，恢复后新会话不继承旧权限 |
| SYS-TC-04 | 实时监视与历史，E2E-UC-001 | DG 产生可辨识阶跃，三出口同窗核对，页面对比实时、历史和跨页统计 | 窗口端点、同时间戳、坏质量、断流和迟到样本，补读后无伪连续段 |
| SYS-TC-05 | 事件处置，WEB-02 | 按冻结规则从源驱动越限、持续、恢复、确认和录波，逐个核对迁移与文件摘要 | 等阈值、回差、抑制、并发确认、先恢复和重启，恢复后开放事件唯一 |
| SYS-TC-06 | 控制与权限，E2E-UC-002/006/007 | 分别以正式 DCEMS、EM 及获准页面操作验证请求、执行、反馈与再采集，按权限切换 | 限值两侧、旧授权、未知回执、远端阻塞及恢复，禁止重复动作或双主控制 |
| SYS-TC-07 | 试验及评价，E2E-UC-008 | 分别执行自然事件和主动试验，核对退出回退、在线结果、同版复算、异版差异及复核 | 保持恰好20秒和超过20秒，跨账期、重启、再均衡与 Storage 离线，禁止重复计费和跨缺口判定 |
| SYS-TC-08 | 分析与归档，WEB-07～09、14 | 冻结源窗口，执行分析、归档及下载，按独立输入复算，核对数据库、Arrow、导出与血缘 | 空窗、配额、取消和迟到结果，同时篡改循环谱及损伤仍须拒绝，恢复后不得出现错误归档 |
| SYS-TC-09 | 多机运维，E2E-UC-003 | 两入口复核计划，跨引擎部署、启停、升级及回退，核实镜像、卷与角色 | 同资源竞争、第二台中断、回执未知，先逐机核对再显式恢复，外部实例不变 |
| SYS-TC-10 | 身份与隔离，WEB-15、16 | 两风场、两会话、相同业务键，切场后独立查询文件、订阅、偏好与审计 | 确认临界过期、撤权、重放、审计写失败，恢复后重新授权且日志序号与前驱连续 |
| SYS-TC-11 | 全系统恢复，E2E-UC-005 | 创建独立备份，记录跨库一致性水位，在空环境按依赖顺序恢复并核对业务结果 | 备份损坏、提交前后终止、旧卷回退及未决控制，禁止重发，恢复后对账并验证新业务 |

每次完整链路试验均按分册第5、8、9章封存原件。对第6项分别保留 CTRL-01～10 和 EM-E2E-01～10。历史增量延期、单机恒风、单独接口越界拒绝均不替代完整用例。CTRL-02、04 仍须执行，CTRL-05、06 须按原要求签发实测工况并验证真实扰动及响应，未取得条件记阻塞。原湍流和下游限幅另行验证。

# B13. 生产运行专项

## B13.1 容量和持续运行

保留分册表8-2的全部条件。30台和100台各500点、10 Hz、60秒工况按原99%源覆盖及对应120秒、180秒排空要求复测。300台超载探索单报，不能替代额定工况。原30台、600秒、每30秒观察的三出口基线继续执行。额定持续运行窗口另按表9-1冻结，禁止从短窗口外推。每轮保存源记录、时钟偏差、资源序列、队列峰值、积压斜率、错误和末端回读。

EE 保留其 TC-06 的30台、每台10点、10 Hz、10分钟基线。专项复验采用独占预算，另按固定10 Hz、每轮600秒、18万至36万行等间距五档各三轮复核，逐档报告最差轮次与抖动原因。采样周期与绑定不符、样本为空或资源争用必须单列。EE 单独容量、Kafka 和 Storage 单链测量不得替代 D12 同窗三出口。

## B13.2 故障、隔离与恢复

依次注入分册规定的消息、缓存、数据库、工业通道及进程故障，保留原7秒故障、30秒恢复观察和120秒固定水位排空工况。另做持续输入与停止激励两种对账。逐点核对检测、退避、重连、补读、消费位置、实际持久化和其他分支影响。共享 Redis 时分别施压页面、录波和分析，核对逻辑库、键空间、配额与控制周期。

备份须可在独立卷实际还原。先隔离旧实例，验证配置、身份、数据库及文件索引，再核对消息位点、账本、审计链、未决操作和设备最后动作。缺少确认时保持受控停用，人工核实后方可恢复发令。验证恢复后首条新事件、首个新查询和受权操作。只验证备份文件存在或容器重启成功不得通过。

## B13.3 权限与运行保障

按主体、风场、对象、动作、入口和会话状态展开允许与拒绝矩阵。对未登录、无权、撤权、过期、跨场、确认载荷变更逐项核对数据可见性、下游调用次数及审计。验证最小挂载、受信连接、凭据脱敏、备份访问、日志轮转、磁盘不足告警和容量耗尽时的安全行为。日志、指标和诊断须能从一次业务失败定位到实例、依赖及区间，导出证据不得包含凭据。

# B14. 统一生产资格裁决

<p class="table-caption">表 14-1 不可相互抵销的验收条件</p>

| 条件 | 必备依据 |
|---|---|
| DESIGN_FROZEN、ARCHITECTURE_ACCEPTED | 范围已批准、无未决冲突，ARCH-01～15 及全部责任项通过 |
| MODULE_ACCEPTED、COMMON_ACCEPTED、CONTRACT_ACCEPTED | 15个模块分别通过，Common 九项、专用接口、协议与调用方实测一致 |
| CONTAINER_ACCEPTED、DEPLOYMENT_ACCEPTED | 表4-1与全部部署拓扑、竞争、离线交付、升级及回退通过 |
| CROSS_MODULE_ACCEPTED、FULL_CHAIN_PASS | INT-01～26、分册原有全部强制条件和表12-1通过 |
| CLI_REAL_ACCEPTED、WEB_REAL_ACCEPTED | 两入口逐动作实测及交叉核对通过，未用替身或导航代替操作 |
| SECURITY_ACCEPTED、RECOVERY_ACCEPTED | 权限、审计、安全控制、恢复与零重复副作用通过 |
| PERFORMANCE_ACCEPTED、STABILITY_ACCEPTED | 原固定工况与正式冻结的生产目标分别通过 |
| EVIDENCE_VERIFIED、SYSTEM_GATE、RELEASE_GATE | 独立签署、节点核对、两道正式门禁均成功，证据与候选一致 |

每个条件单独出具结论。先按原始事件裁定失败，再列阻塞、未执行、受限和通过。失败不能被缺证据或其他重复通过覆盖。缺失实现、部分覆盖、跳过、待批例外和未关闭的生产阻断缺陷均不得放行。不适用只允许用于预先批准且可证明互斥的配置分支，保留原行、理由和批准人，不能用于豁免强制项。

所有适用强制项实际通过，且分册原裁决全部满足，方可签发软件生产资格。保持原始字段语义，如 FULL_CHAIN_PASS=YES。结果列出候选、制品、规模、有效范围、版本、现场未测项及签署记录。任一缺项给出 PRODUCTION_ENTRY=DENIED 及责任、恢复条件与复测范围。正式放行另由项目负责人决定。

# B15. 设计冻结与证据签署

## B15.1 变更控制

在首次正式运行前，锁定设计版本和摘要、原要求与工况、验收阈值、节点及命令、环境、源码和制品。变更需记录编号、旧条款、新条款、理由、决策人、影响对象、分母增减、证据有效范围和复测计划。合法依据包括明确的新决策、新需求、可证实的设计错误、经论证的功能细节完善和架构调整。纯排版修订仍须检查引用。

测试失败、环境欠缺、已有代码目录、工具限制和工期均不能单独证明设计需要改变。涉及删除能力、延后强制项目、扩大容差、降低阈值、改用替身或缩小分母，须项目负责人明确批准。独立测试方只能提交问题及建议。批准后重新冻结并回溯受影响的上下游、数据、接口、测试和既有证据；不得把原失败追认为通过。

## B15.2 两次独立核验

1. 事先登记执行者、独立复核人和受保护执行端，固定命令、节点和复核项。执行者提供原始日志、退出码、逐节点结果与 JUnit。复核人从批准计划取得预期集合，从原件重建实际集合，逐项核对身份、顺序、结果与内容，禁止复用其他项的原件。
2. 按分册第5章生成并封存 `attestation.json`。独立复核人对最终原始字节计算 SHA256，经独立受控渠道登记候选、摘要和授权回执。受信执行端提供 `WIND_GATE_ATTESTATION_SHA256`。模块和系统阶段均须从实际文件重新计算并比对，保持期望值不变。
3. 全部模块各完成一次正式登记后，复核人核对阶段回执、原始输出、计数和逐节点结果，再对最终模块清单的原始字节单独计算 SHA256。通过独立渠道登记第二份授权，向系统核验端提供 `WIND_GATE_MANIFEST_SHA256`。系统读取清单时重算，并回读第一份凭据。禁止从待验目录自行取得任一期望值。
4. 保存两次预期值、实测值、来源、候选、复核身份、时间和比对结论。缺少可信来源记阻塞，错配、替换或篡改判失败。验包内校验和只能证明文件一致性。对缺件、换序、错版、重复附件和整体重打包进行拒绝试验。正式重跑重新签署，旧失败和诊断原件按项目留存要求保持可追溯。

模块清单封存、独立复核和最终批准各自留痕。任何自动化汇总或对话中的审核意见均不能代替受保护渠道的授权回执。
