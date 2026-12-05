<h1 class="title">Sink Service 软件设计</h1>

<p class="subtitle">v1_91 · 20261203 · 宽表重构设计 · 20261127 实现状态与验收边界勘误</p>

> **Configuration 数据库契约（2026-12-01）**：Configuration Service 为 SQLite 配置唯一权威；本模块启动查询，CLI 显式 Reload，运行中失联维持已生效内存配置。废弃 NATS 配置广播及 Deployment/Bundle/Candidate 配置激活链路；本段取代旧配置发布/自动对账描述。

> **运行期变更**：CLI 明确请求 Reload；读取并校验配置后安全切换，失败保留旧内存配置；不使用 Deployment Generation 作为配置权威。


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

## 目录

1. [文档约定](#1-文档约定)
2. [设计定位与职责边界](#2-设计定位与职责边界)
3. [软件需求](#3-软件需求)
4. [用例视图](#4-用例视图)
5. [逻辑视图](#5-逻辑视图)
6. [进程视图](#6-进程视图)
7. [开发视图](#7-开发视图)
8. [物理视图（部署视图）](#8-物理视图部署视图)
9. [对外接口与 Contracts](#9-对外接口与-contracts)
10. [核心业务逻辑与数据契约](#10-核心业务逻辑与数据契约)
11. [运行配置与热更新](#11-运行配置与热更新)
12. [故障和运行状态](#12-故障和运行状态)
13. [指标与诊断](#13-指标与诊断)
14. [交付可靠性与并发细节](#14-交付可靠性与并发细节)

---

# 1. 文档约定

本章是全文的固定排版与表达规范。文档修订、补充和派生版本均应遵守本章，不再根据个人习惯调整字体、字号、行距、图题、表题、公式或代码样式。

本文开头的 `<style>...</style>` 是 HTML `style` 元素，其中包含内部 CSS 样式表，本文简称为 CSS 样式块。第 1.1～1.4 节规定目标样式；CSS 样式块通过 `h1`、`h2`、`p`、`table`、`th`、`td`、`pre`、`code` 等选择器，将规范应用到 Markdown 渲染后生成的 HTML 元素。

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
<p class="figure-caption">图 1-1 图题</p>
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

### 1.3.1 中文文字与 LaTeX 公式混排和渲染

1. 数学量、指标计算式、分段定义与不等式使用 LaTeX；符号的字体、上下标及几何量/阵列类型遵从规范性参考文献《符号体系.md》。业务字段名使用行内代码表示；数学变量与业务字段之间必须建立明确映射，不能把标量、向量、张量混用。
2. 简短符号可使用行内 `$...$`，完整指标定义、分式、求和、分段函数及多行等式应使用独立的 `$$...$$`；独立公式定界符必须独占一行，公式块前后各留一个空行。不得把独立公式置于 Markdown 表格单元、列表行、HTML 标签内部或围栏代码块中。
3. 中文解释写在公式外的自然段或独立列表项中。数学环境中仅为短标签使用 `\text{...}`；不把长段中文及中文标点塞入公式，不让 `$` 跨越换行或 Markdown 表格列界。
4. 表格单元格仅放简短行内变量或公式；含 `|`、分段、多行、复杂上下标、分式的定义一律移到表格外。若一条规则包含先决条件、数学定义和异常处理，采用“文字定义 → 独立公式 → 文字边界说明”布局。
5. 所有数学符号必须在第一次出现处定义，包括物理/业务含义、类型、单位、取值域、采样或统计时刻；公式运算中单位必须一致，必要时写出秒与毫秒之间的换算。
6. 必须在最终 Markdown 渲染器中检查中文与行内公式、独立公式与列表边界、下标、上下标、百分位、分式、转义字符和 Mermaid/HTML 混排。静态代码围栏检查不能替代实际渲染验收。若渲染器不支持某类语法，应先调整表达方式，不得以不可渲染公式交付。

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


# 2. 设计定位与职责边界

Sink 负责从 NATS Core/JetStream 消费 Collector 的 SampleBatch，按当前 task_delivery 将实时数据交付到 Gateway1 工业目标和 Redis，将可靠历史数据交付到 Kafka，维持独立 Delivery 的 ACK/DLQ、重试、背压与恢复责任。Kafka 是 Storage 的上游而不是最终数据落地点；TDengine 的历史持久化由 Storage 完成。

当前 Service、Task、Broker、inst_sink TargetType 和协议扩展由 Configuration 一次查询组装，业务进程仅持有一份生效内存配置；配置切换不能丢弃已经接受的可靠消息。各个目标的确认、幂等和健康分别报告，不将 Redis 最新值、Gateway 变量镜像或 Kafka Broker ACK 混成相同的终态。

所有 gRPC 与消息数据结构由 Contracts 定义；Collector 负责源采集，Gateway 负责工业变量空间，Storage 负责 TDengine，Sink 不再使用业务 YAML Repository 或版本发布机制。

---

# 3. 软件需求

从 NATS Core/JetStream 消费 Collector 的实时/可靠 SampleBatch，按 task_delivery 派发到 Gateway1 工业目标、Redis 或 Kafka，并对每个目标执行对应的可靠性与质量规则。

## 3.1 全容器化与配置生命周期

本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置更新由 CLI 修改 Configuration 当前 SQLite 后，显式调用本模块的 ServiceConfigControl.ReloadConfig。同 hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 RESTART_REQUIRED。Configuration 不注册 Reload，数据库恢复也不通知业务模块。单个进程同时至多运行一个 Reload。

## 3.2 通用管理契约

Common.GetServiceInfo 只返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id。Common.GetServiceStatus 返回实际 runtime_state、health、已启用 Task 的 dependencies、observed_at、**当前已生效**的 config_revision/config_hash/config_loaded_at 和最近 Reload 结果。Docker Running、配置 enabled、业务 READY 和实际控制/投递成功是不同状态。

## 3.3 模块业务功能

实时 Writer、可靠 Writer、输出映射与数据类型/单位转换、JetStream 确认、Kafka Broker ACK、DLQ、重试/退避/背压、目标可用状态；Gateway 与 Redis 是实时出口，Kafka 是历史可靠出口。

# 4. 用例视图

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 从 NATS Core/JetStream 消费 Collector 的实时/可靠 SampleBatch，按 task_delivery 派发到 Gateway1 工业目标、Redis 或 Kafka，并对每个目标执行对应的可靠性与质量规则。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

## 4.1 细化设计用例与验收契约

本节业务用例是正式测试分母来源，不以当前已有测试文件决定覆盖范围。每个用例必须建立至少一条可执行且可观察的测试用例映射；正常、异常、边界及必要重启分支按总体设计第 9 章的二维范围/目标分类。性能测试先建立有效实测基线；只有存在正式生产目标时才评价目标达标，可靠性硬约束始终单独验收。

<p class="table-caption">表 4-1 业务用例及测试用例追溯与验收条件</p>

| UC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| SNK-UC-001 | SNK-TC-001-01 | NATS 消费与交付配置 | Realtime/Reliable 订阅及 Delivery 规则 | 从两个 NATS 通道接收事件并根据 Delivery 配置派发 | 无 Delivery 或跨 Farm 引用不能错误投递 | 只有配置批准的出口接收到对应 device/point 数据 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| SNK-UC-002 | SNK-TC-002-01 | Gateway1 工业输出 | 地址/点表映射、断链 | 将工业变量通过 G1 接口更新，并以独立协议客户端读取 | 网络失败、错误变量/地址不能伪装可读新值 | G1 工业客户端可观察点名、时标、质量和映射 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| SNK-UC-003 | SNK-TC-003-01 | Redis 最新值 | 设备、点、质量及时间 | 投递旧、新、坏质量点到 Redis 并读取 TTL 和时间 | 过期值不得覆盖更新值，坏质量不能被改为 GOOD | Redis 键、值、质量、新鲜度与输入逐点对应 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| SNK-UC-004 | SNK-TC-004-01 | Kafka 历史写入 | 批次、重试、背压 | 发布混合设备可靠 Kafka 批次、延迟/拒绝 broker ACK | broker 未 ACK 时不可提前确认源 JetStream | 按 record_id 核验编码、分区、实际 broker ACK 和源责任 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| SNK-UC-005 | SNK-TC-005-01 | 投递故障与 DLQ | 部分失败、重启；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 目标失败、重启、不可重试记录转 DLQ 并重试；记录注入、检测、恢复起止时间及故障前中后数据 | DLQ 失败不能吞掉源消息，部分成功不能全确认 | 每项请求的 ACK、重试、DLQ 与最终业务责任清晰；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| SNK-UC-006 | SNK-TC-006-01 | 吞吐与资源约束 | 多通道并发负载；记录总测量时间、稳态采样窗口和并发数 | 使用不同设备并发/批大小实测真实 Kafka 与 G1/Redis 出口；预热后计算吞吐均值、P50/P95/P99、CPU/RSS 分布及资源峰值 | 超载必须表现为有界背压或清晰失败，不得静默丢可靠批次 | 记录真实速率、积压、CPU/RSS 与 ACK 完整率的能力曲线；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`performance` | 待真实收集和断言核验 |
| SNK-UC-007 | SNK-TC-007-01 | Reload 热切换责任 | 新旧 Delivery 配置和在途批次；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 显式 Reload 并跟踪旧/新交付；记录注入、检测、恢复起止时间及故障前中后数据 | 不得旧批次丢失或新批次双投 | 每条消息责任与已生效配置可追溯；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| SNK-UC-008 | SNK-TC-008-01 | SIGTERM 在途 ACK | 可靠投递进行时结束服务；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 发出 SIGTERM、检查 broker ACK；记录注入、检测、恢复起止时间及故障前中后数据 | 不得未确认即 ACK JetStream | 持久可靠责任在关闭/恢复过程中不丢失；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| SNK-UC-009 | SNK-TC-009-01 | 输出策略与多 Durable 结算 | 多出口、多 Durable 与目标失败；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 独立触发部分出口失败和正常交付；记录注入、检测、恢复起止时间及故障前中后数据 | 一个 Durable 成功不得确认其他失败责任 | 逐出口 ACK、DLQ 与重试状态准确；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |

TC 定义与 pytest nodeid 不等价；只有收集、环境声明和断言实证完备后才可建立正式映射。性能先实测、后由业务需求批准能力目标，不制造数值门槛。


业务用例既允许由多个单元断言证明内部算法，也必须有模块级实际行为证据。涉及两模块或完整源至终点的验证应分别由跨模块和全链路测试矩阵独立承担，不得用内部 Mock 取代工业真实读回。

# 5. 逻辑视图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  NC["NATS Core"] --> RT["Sink Realtime"]
  JS["JetStream"] --> REL["Sink Reliable"]
  RT --> G["Gateway1 工业协议输出"]
  RT --> R["Redis 最新值"]
  REL --> K["Kafka 历史入口"]
```

<p class="figure-caption">图 5-1 Sink 的业务链路和责任边界</p>

实时 Writer、可靠 Writer、输出映射与数据类型/单位转换、JetStream 确认、Kafka Broker ACK、DLQ、重试/退避/背压、目标可用状态；Gateway 与 Redis 是实时出口，Kafka 是历史可靠出口。

# 6. 进程视图

本模块一个独立容器内采用前台主进程；Common gRPC 负责管理诊断，专业任务由本模块按实际吞吐和异步 I/O 需求选择 Task/线程/事件循环。管理 gRPC 与业务 Task 隔离，不得因 Task disabled 使 Common 接口失效。状态机为 STARTING→READY/DEGRADED/DISABLED，必要时 FAILED/STOPPING；任务启用状态不是 Docker 进程创建状态。Docker 的 restart 策略不能代替业务幂等和可靠数据确认。

# 7. 开发视图

依赖按接口划分为 Bootstrap/Configuration Client、类型化 RuntimeConfig、ServiceConfigControl、Common、业务 Application、协议/数据适配器和 Metrics/Diagnose。Configuration SQLite 仅由 Configuration 持有，其他模块只接收完整 DTO。业务资源在 Application 层拥有明确生命周期，Core 不替代本模块实现业务重连、任务调度或控制安全。

# 8. 物理视图（部署视图）

统一 `deploy/compose.yaml` 中选定本模块容器和 SERVICE_ID，Docker 的业务 project 与 Configuration 的独立 project 共享 windhub bridge；工业协议 Task（如有）使用对应 macvlan。配置和管理 gRPC 使用 Docker DNS 主机名，不依赖容器固定 Bridge IP。仅挂载本模块真实业务状态/记录目录，禁止挂载旧业务配置 YAML 或 Snapshot；各模块独立容器，手动 Docker 与 CLI 启动参数相同。

# 9. 对外接口与 Contracts

Sink 业务 RPC 提供 Delivery 状态、运行指标、错误诊断与 DLQ 管理；数据传输由 NATS/JetStream、Redis、Kafka、Gateway 协议适配器承担，不把 Config 查询视为业务下游状态。

通用 RPC 严格遵循 Contracts：Common.GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose，以及单独的 ServiceConfigControl.ReloadConfig；这两个 gRPC Service 与 Configuration 的查询/CRUD 入口相互独立，避免把资源配置维护放入业务协议。

# 10. 核心业务逻辑与数据契约

## 10.1 数据来源及引用

serv_sink、task_delivery、其 collector_id/sink_id/target_id 引用、inst_sink 及 inst_sink_ext_gateway/redis/kafka/modbus、inst_broker、相关 PointTable。历史禁用 Delivery 保持 disabled；不创建 task_sink。

## 10.2 Task 和数据/控制处理

task_delivery 指向 Collector、Sink 和 inst_sink。执行前校验执行 Sink 与源 Collector 同 Farm、输出 TargetType 与扩展表一致、Delivery enabled 及 Service/Farm enabled。禁用 Farm/Task 停止新派发任务，但已经受理的可靠消息仍必须安全 ACK/DLQ，不可直接丢弃。

Realtime 按最新值覆盖语义处理，允许在明确窗口内丢弃过期实时值，但必须保留身份/源时间/质量。Redis 目标按配置 Key/TTL/更新规则写入；Gateway1 使用目标隔离变量空间和正确的协议 Server/Client，不允许两个 Modbus Server 当作主动传输双方。Reliable 使用 JetStream→Sink→Kafka 路径；只有 Kafka 成功受理或经正式 DLQ 决策才确认对应 JetStream 消费，不能用 Kafka ACK 声称最终 TDengine 持久化。

同一 DeviceGroup 中允许多个 G1 输出目标各映射不同设备/点。目标 Writer 对未配置的源点执行**显式过滤**，不将其计为目标写入失败；已配置点的类型转换错误、部分失败、RPC 未确认及旧 Lease 未结算仍必须保留失败/UNKNOWN 语义。Gateway gRPC 目标重启或 DNS 地址变化后，在旧目标租约过期且原生写入安全结算的前提下，可以重新建通道并获取新的 Lease；不得盲目重发旧控制或将未知写入改报成功。

## 10.3 可靠性与业务安全

必须保证受理可靠消息的终态可观察，不因 Config Restore/Reload/容器 SIGTERM 丢弃尚需 ACK/DLQ 的责任。Sink Gateway 输出任务和工业源 Task 变量空间隔离，避免输出回环到 Collector。

# 11. 运行配置与热更新

运行配置来源于当前 Configuration.GetServiceRuntimeConfig，响应包含 Service 类型、身份、完整依赖对象、当前全局 revision 和当前 Service 规范化 config_hash。变更目标映射、Retry、Kafka/Redis/Gateway 连接时允许新 Writer 预建；必须对旧可靠批次安全排空、处理 ACK/DLQ 和任务归属，切换失败保持旧路由，不能造成双重不可控消费。需要重建消费者身份或无法无损切换的资源返回 RESTART_REQUIRED。

在任何 Reload 返回结果中，config_revision/config_hash 都指最后成功生效的一份内存配置；CLI 不因 Configuration 数据更新自动向模块推送配置，也不触发 Docker 重启。Configuration 恢复 SQLite 文件后本模块继续用旧生效配置，直到显式 Reload 或独立重新启动。

# 12. 故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

# 13. 指标与诊断

按 Task/TargetType 报告消费批数、Realtime 覆盖、Kafka ACK、Redis/工业目标确认、重投、DLQ、队列积压和出入口延迟。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。

# 14. 交付可靠性与并发细节

## 14.1 批量消息接收与校验

输入采用正式 Contracts 定义的 SampleBatch，严格按 Service 配置限制批大小、设备身份和质量字段。默认500点、1 MiB；接收上限由 Service 显式传入 decode，发布上限不得超过 Sink 与 NATS Server 上限。批身份包含固定 device_config_id、场站、Collector、Task、设备、mode、batch_id；统一 sample_time，TTL 位于 Realtime 批次，逐点身份与真实载荷保留。历史批缺应有可读点为契约违反，不进入 Kafka 正常编码。

| 通道 | Subject | 校验不通过 |
|---|---|---|
| Realtime | `wh.rt.batch.<farm>.<collector>.<device>` | 拒绝并计数，不能进入缓存 |
| Reliable | `wh.hist.batch.<farm>.<collector>.<device>` | 保留源消息责任；明确永久无效须持久 DLQ 证据后 ACK |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["接收源批字节"] --> B["SampleBatch.decode 严格校验"]
    B --> C{"Schema/容量/身份有效？"}
    C -->|否| X["按通道失败规则处理"]
    C -->|是| D["检查 Subject 与来源身份"]
    D --> E{"合法来源且匹配 Delivery？"}
    E -->|身份非法| X
    E -->|合法但未匹配| Y["按通道记录安全跳过"]
    E -->|是| F["进入 Delivery 路由"]
```

<p class="figure-caption">图 14-1 批量输入可信边界</p>

Collector 的一次采样周期、原生回调或主动上送分别形成一次源事件，不跨事件合并。Sink 在来源批次通过 Contracts 严格解码后，将 `SampleItem` 投影为私有 `DeliveryPoint` 供 Redis、Modbus 和 Gateway 实时输出；该对象不提供 NATS 解码或发布入口。Reliable Kafka 热路径直接使用 `SampleBatch + SampleItem`，避免逐点重复创建校验模型。

## 14.2 来源筛选、测点路由与 Delivery 派发

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    B["已验证源批"] --> I["来源索引：风场 / Collector / Device"]
    I --> D1["Delivery A / 测点过滤"]
    I --> D2["Delivery B / 测点过滤"]
    D1 --> S1["Sink A"]
    D2 --> S2["Sink B"]
```

<p class="figure-caption">图 14-2 来源到多 Delivery 的有界派发</p>

| 处理 | 约束 |
|---|---|
| 来源选择 | 使用完整 `(wind_farm_id,collector_id,device_id)` 和正式 Subject，不以设备短名代替 |
| 测点选择 | 遍历有效点并匹配 Delivery 规则；不匹配点不算失败 |
| 扇出 | 多 Delivery 可分别以独立 Durable 消费同一 Stream 源批；各自拥有本 Consumer ACK、结果及资源额度，不需要跨 Durable 事务 |
| 并发准入 | 同物理 Kafka 目标设备来源不重叠；同目标共享 SinkRuntime，禁止多 Sink ID 绕过限制 |
| 目标子批 | 按 Adapter 预算拆批；Kafka Reliable 每目标子批最多 500 点，稳定 `sample_id` 不变 |

## 14.3 Realtime 最新值缓存与输出调度

每 Delivery 每个 `(device_id,point_id)` 只缓存一份最新有效值，保留采样时间、质量、TTL 与上次**可信写入成功**的基准。相同点新值覆盖未派发旧值；新键超 `max_pending_points` 时拒绝并计数，禁止无界历史队列。时序相等以 `sample_id` 去重，过期或超时钟偏差值不派发。

<p class="table-caption">表 14-1 Realtime 策略</p>

| 策略 | 输出触发 | 写入失败/UNKNOWN |
|---|---|---|
| `periodic` | 周期边界输出有效最新值；允许重复值 | 成功基准不变 |
| `on_change` | 首次有效值、变化阈值或质量变化 | 对最后成功输出值继续比较 |
| `change_with_heartbeat` | 变化触发或保底时间到期且值有效 | 成功保底时间不更新 |

绝对阈值按工程单位；相对阈值以非零 `last_confirmed_value` 绝对值为分母，零值禁用相对阈值；任一阈值满足即触发。质量 `good/bad/uncertain` 原样传递，质量变化本身触发输出。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["新有效样本"] --> B["覆盖最新值缓存"]
    B --> C{"输出策略触发且 TTL 有效？"}
    C -->|否| E["等待事件或周期"]
    C -->|是| F["获取 I/O 所有权并写入"]
    F --> G{"可信确认？"}
    G -->|成功| H["更新确认输出基准"]
    G -->|失败/UNKNOWN| I["基准不变，未终局 I/O 保留所有权"]
```

<p class="figure-caption">图 14-3 最新值派发状态机</p>

## 14.4 Reliable 消息确认与重复处理

**独立 Consumer 结算示例：**同一源批在 Durable A 已目标确认、在 Durable B 仍 UNKNOWN 时，A 可以 ACK 而 B 不得 ACK。A 的 ACK 不消除 B 的未决责任；B 的重投不应让 A 重新处理已确认消息。测试按 Durable 分别记录 `ack_sync`、NAK、DLQ、重复处理与 backlog，不以跨 Delivery 的单一 ACK 计数评判结果。

**先校验、再路由、最后结算 ACK：**`SampleBatch.decode` 失败、Subject 与消息身份不符或来源身份伪造等属于非法源消息，不能作为普通“来源不匹配”直接跳过；Reliable 必须将原始消息及错误证据持久写入 DLQ 并取得 PubAck，之后才允许 ACK。已经通过完整身份及 Schema 校验、但与当前权威配置的 Delivery 选择条件均不匹配的合法消息，可以记录过滤原因后 ACK。多个 Delivery 各自拥有独立的 JetStream Durable Consumer 与 ACK 序列。同一源批可以被多个 Durable 分别读取，各自仅在本 Delivery 的全部匹配点成功确认或持久 DLQ 转移后 ACK；其他 Delivery 的失败或 UNKNOWN 不阻止已终局 Durable 的 ACK，也不允许失败 Durable 提前 ACK。不存在跨 Durable 的全局 ACK。未匹配的测点不是目标投递失败。

| 源消息及路由结果 | 源消息 ACK 条件 |
|---|---|
| Schema/Subject/身份非法 | 原始消息及错误证据取得 DLQ 持久确认 |
| 合法来源、零个 Delivery 匹配 | 已记录权威当前有效任务配置与安全跳过原因 |
| 一个 Delivery 匹配 | 该 Delivery 全部匹配点均确认成功或持久 DLQ 转移 |
| 多个 Delivery 匹配 | 各 Delivery 所属 Durable 独立结算；当前 Durable 的全部匹配点终结即可 ACK，不等待其他 Durable |
| 任一目标 UNKNOWN、未确认、处理中或 DLQ 无确认 | 不 ACK，保留源消息责任 |


### 14.4.1 源批确认与故障分类

**一个 Delivery Durable 中的一条 JetStream 消息是一份独立 ACK 责任**，目标拆批不改变该边界。所有匹配点明确目标成功，或取得逐点持久 DLQ 责任转移证据，才允许 `ack_sync`；`InProgress` 仅续约。

<p class="table-caption">表 14-2 Reliable 源消息确认规则</p>

| 状态 | 处理 | ACK |
|---|---|---|
| 来源合法、可证明未被任何已接受的可靠 Delivery 受理 | 记录当前 Task 规则与跳过原因 | 可；否则必须保留或可靠转移责任 |
| 全部匹配点目标确认 | 记录 `delivered/settled` | 可 |
| 永久业务拒绝/格式无效 | 持久发布 DLQ | 仅 PubAck 后 |
| 临时失败/限流/目标不可达 | Broker 退避重投，不按次数自动永久转移 | 否 |
| 部分成功、UNKNOWN、取消、STOP | 保护未终局 I/O，续约或暂停消费 | 否 |

### 14.4.2 确认顺序与续约

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant J as JetStream
    participant D as Reliable Delivery
    participant A as Adapter
    participant Q as DLQ
    J->>D: 源批
    D->>A: 按子批写入
    opt 持续 I/O
        D->>J: InProgress 续约
    end
    alt 所有目标结果已确认
        A-->>D: DELIVERED / SETTLED
        D->>J: ack_sync
    else 明确永久错误
        A-->>D: PERMANENT
        D->>Q: 发布稳定 dead_letter_id
        Q-->>D: 持久 PubAck
        D->>J: 整批满足条件后 ack_sync
    else 临时失败或未知
        A-->>D: TRANSIENT / UNKNOWN
        D->>D: 保留所有权
        D->>J: 终局后安全重投或继续续约
    end
```

<p class="figure-caption">图 14-4 目标确认到源批 ACK</p>

### 14.4.3 下游重复处理契约

| 策略 | 准入 |
|---|---|
| `require_dedup` | 需要可验证的跨重启持久身份和下游幂等契约；目标 Kafka Record 不携带 delivery_id，未建立可靠跨重启去重证明前该模式不能宣称支持 |
| `allow_at_least_once` | 下游明确接受重复写入 |

目标还必须能明确确认交付。Kafka Producer 会话幂等不等于跨 Broker exactly-once；ACK 丢失或进程崩溃时允许重投。重放消息头不构成交付归属的可信证据；消息仅按已校验的配置来源筛选，不能因为消息头指定了其他 Delivery 就直接 ACK。

## 14.5 Kafka 高吞吐批量交付

历史 Kafka 记录遵循正式 Sink/Storage 数据契约，一设备同步采样事件、一等级、一条完整 Record。解析 device_config_id + device_id 固定的采样时设备/点映射结构身份，按 Delivery 做 RAW/PROTOCOL/BUSINESS 处理并保持源点及质量；合法非空源值缺真实 RAW 或批准业务闭包时不作正常目标确认；永久无效按持久 DLQ 证据规则结算，暂不可用则重试。删除逐点 Kafka 编码。

### 14.5.1 设备批编码

一次编码完整设备，统一采样时间；源点 value/quality 二元组，未采集 NULL/0，不拆部分行。检查 Record 大小及 producer/broker/topic/consumer 上限，超限拒绝。实时 TTL 与其他目标遵守各自契约。

### 14.5.2 Kafka Builder 与 Future 索引

同 Producer、Topic、Partition 有界合并完整 Record，保留 Key/bytes；非空 Builder 容纳不了下一 Record 时提交后重试该 Record，空 Builder 仍装不下则拒绝。原始请求及局部索引、Future 与源 JetStream ACK 独立结算；真实 broker ACK 才确认。设备 stripe 持有到真实终局；取消/超时/STOP/Reload 不提前释放未结束 I/O。acks=all、enable_idempotence=true；不承诺跨系统 exactly-once。Key 为场站:设备，同 Topic 分区算法/数稳定，不同设备并行。记录 points、device records、builder、broker confirms，以 30 台×500 点×10 Hz 作为业务负载探索工况，记录实际吞吐、积压和资源瓶颈；单实例是否达到该工况须由实测裁决，不预先宣称目标已达成。

## 14.6 设备顺序与有界写入并发

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A["设备 A / 可靠订阅 A"] --> Q["共享物理目标与全局额度"]
    B["设备 B / 可靠订阅 B"] --> Q
    C["设备 C / 可靠订阅 C"] --> Q
    Q --> L1["设备 A、B 各自有序锁"]
    Q --> L2["设备 C 有序锁"]
    L1 --> P1["目标分区 1 就绪批次合并"]
    L2 --> P2["目标分区 2 就绪批次合并"]
    P1 --> K["共享 Kafka Producer"]
    P2 --> K
```

<p class="figure-caption">图 14-5 单设备有序与跨设备并发</p>

| 技术边界 | 规则 |
|---|---|
| 设备 Durable | 显式单设备来源使用精确 Subject；多设备或未限定设备的 Delivery 使用范围 Subject 再过滤；`max_ack_pending=1`、`fetch(batch=1)`；前批未终局不处理后批 |
| 不同设备 | 并发受第 6 章资源预算、模板 `supports_concurrent_write/max_safe_inflight` 限制；同分区可合并就绪请求，不同分区可独立提交 |
| 来源交叉 | 同物理目标同设备重叠拒绝，不能以新 Sink ID 绕过共享额度 |
| 设备 Key | UTF-8 `wind_farm_id:device_id`；128 stripe 锁保证同设备写入及确认顺序 |
| Topic 分区 | 缓存命中显式指定；失效时用 `_wait_on_metadata` 有界解析并使用 Producer 分区算法；不明则 fail-closed |
| 未决 I/O | 取消、超时、STOP/Reload 不提前释放锁和 Future 所有权 |

不承诺跨设备全局顺序，不创建多 Reliable 进程，也不自动把多设备 Delivery 拆成多个 Task。
