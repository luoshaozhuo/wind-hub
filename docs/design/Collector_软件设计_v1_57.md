<h1 class="title">wind-hub Collector 软件设计</h1>

<p class="subtitle">v1_57 · 20261203 · Configuration/Task 统一配置设计</p>

> **当前目标架构（设计变更）**：Configuration Service 是 Collector 运行配置与任务期望状态唯一持久化权威；Collector 不保留本地配置快照、任务意图数据库或 `state_directory`。启动时通过 gRPC 获取 `serv_collector`、`task_collector` 及实例/点表；运行期间 Configuration 断联则按已加载的内存配置继续采集。配置更新由 CLI 显式触发 Reload，停止/启动任务须先由 Configuration 原子提交 `task_collector.enabled`，再在 Collector 安全执行。以下描述是目标设计，非已落地代码。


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
14. [工业采样与发布的详细约束](#14-工业采样与发布的详细约束)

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

Collector 是设备数据采集服务，按当前 Farm/Service/Task 配置从真实工业设备或仿真 Gateway Task 读取数据，产生带设备/测点身份、时间和质量的正式 SampleBatch，分别向 NATS Core 实时流和 JetStream 可靠流交付。Collector 不计算场站控制、不维护历史宽表，也不承担下游 Sink Delivery 选择。

运行配置只由 Configuration 当前 gRPC 响应提供；Service、Task、设备实例、点表和 Broker 的关联由 Configuration 组装。每个业务容器只保留当前生效配置，运行状态与配置期望状态分离。Core 提供协议和数据类型公共能力，Contracts 定义所有外部消息；具体设备采样、发布、超时、质量与背压由本服务负责。

本模块经统一 OCI 镜像运行，业务生命周期遵循 Common Info/Status 与独立 ServiceConfigControl Reload；设备协议和最终历史持久化分别由 Gateway/Storage 等边界负责。

---

# 3. 软件需求

按照 task_collector 对同 Farm 的设备进行真实协议采样，形成具有身份、时标、数据质量的 SampleBatch，分别投递至 NATS Core Realtime 和 JetStream Reliable。

## 3.1 全容器化与配置生命周期

本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置更新由 CLI 修改 Configuration 当前 SQLite 后，显式调用本模块的 ServiceConfigControl.ReloadConfig。同 hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 RESTART_REQUIRED。Configuration 不注册 Reload，数据库恢复也不通知业务模块。单个进程同时至多运行一个 Reload。

## 3.2 通用管理契约

Common.GetServiceInfo 只返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id。Common.GetServiceStatus 返回实际 runtime_state、health、已启用 Task 的 dependencies、observed_at、**当前已生效**的 config_revision/config_hash/config_loaded_at 和最近 Reload 结果。Docker Running、配置 enabled、业务 READY 和实际控制/投递成功是不同状态。

## 3.3 模块业务功能

按设备/点表完整解析、采样周期和超时、按 Task 去重调度、协议读取、缺测/数据质量、NATS Core 最新值和 JetStream 发布确认；不负责业务下游目标选择或 Storage 写入。

# 4. 用例视图

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 按照 task_collector 对同 Farm 的设备进行真实协议采样，形成具有身份、时标、数据质量的 SampleBatch，分别投递至 NATS Core Realtime 和 JetStream Reliable。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

## 4.1 细化设计用例与验收契约

本节业务用例是正式测试分母来源，不以当前已有测试文件决定覆盖范围。每个用例必须建立至少一条可执行且可观察的测试用例映射；正常、异常、边界及必要重启分支按总体设计第 9 章的二维范围/目标分类。性能/可靠性首先确定可复现实测工况与安全不变量；能力测量有效可报告 MEASURED，只有已有正式目标时才评价 TARGET_PASS/FAIL。

<p class="table-caption">表 4-1 业务用例及测试用例追溯与验收条件</p>

| UC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| COL-UC-001 | COL-TC-001-01 | 采样调度 | 周期、多设备、多采样率 | 用多设备不同周期定时采样并核对源时间窗口 | 相邻周期越界或时标倒退不得伪装正常新样本 | 每设备点集合、时间戳和周期窗口与真值对齐 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| COL-UC-002 | COL-TC-002-01 | 原生协议读取与质量 | 有效值、失败、空周期 | 针对合法、协议超时、全空周期读取生成业务样本 | 无读到的点不能制造 GOOD 值或沿用旧值伪新 | GOOD/BAD/UNCERTAIN/NOT_COLLECTED 区分且时间可信 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| COL-UC-003 | COL-TC-003-01 | Reliable 批次构建 | 设备完整采样事件 | 构造满点、空周期、单点坏质量及最大批次 | 超限批次必须拒绝或有界拆批，不丢身份 | 批次的设备、点、质量和序列与真实采样一致 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| COL-UC-004 | COL-TC-004-01 | NATS 双通道发布 | Realtime 与 JetStream | 分别发布 Realtime、JetStream 并注入 PubAck 延迟 | JetStream 未确认不能提前完成可靠消息责任 | 发布数量、重试和最终 ACK 可独立对账 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| COL-UC-005 | COL-TC-005-01 | 任务启停与显式 Reload | 任务状态变更/无关 revision | 切换 task enabled、更新无关 revision、执行 Reload | 失败切换不得中断原有采集和确认链 | 任务实际数量、配置 hash 和生效时间一致 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| COL-UC-006 | COL-TC-006-01 | 可靠性与容量 | 断链、进程重启、30 台负载；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 在 30×500×10 Hz 工况记录速率、积压、CPU/RSS 并注入断链重启；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 不能静默丢弃可靠消息，超载必须可观测 | 形成有效能力曲线，并证明已受理批次最终确认/持久责任闭合；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |
| COL-UC-007 | COL-TC-007-01 | 冷启动配置缺失 | 配置服务不可达或运行 DTO 无效 | 启动采集进程并查询状态 | 不能 READY 或启动采样发布 | 明确失败状态，未发布业务样本；复核执行事件对应的实际状态和数据 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| COL-UC-008 | COL-TC-008-01 | SIGTERM 可靠收尾 | 在途 JetStream 批次和可取消采样；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 发送 SIGTERM 后观察终局；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 不得提前确认丢失或遗留任务 | 任务释放与可靠 ACK 责任一致；复核执行事件对应的实际状态和数据；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |
| COL-UC-009 | COL-TC-009-01 | ReadPoints 与总召超时 | 协议服务器超时或拒绝；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 触发读取与总召；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 不得把超时当完整样本成功 | 超时、BAD/NOT_COLLECTED 与可用数据有区分；复核执行事件对应的实际状态和数据；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |
| COL-UC-010 | COL-TC-010-01 | 监测指标与诊断 | 成功/异常采样和背压 | 读取指标、Info 和诊断信息 | 错误不可被正常采样掩盖 | 累计计数与状态可由独立采样记录复核；复核执行事件对应的实际状态和数据 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| COL-UC-011 | COL-TC-011-01 | 采集吞吐和资源能力测量 | 30/100 台、500 点、10 Hz，多协议并发；记录测量总时长、稳态采样窗口和并发数 | 在固定时窗运行真实 Collector 采样并记录出口；在预热后采样，分别计算吞吐均值、P50/P95/P99 及 CPU/RSS 峰值与分布 | 超载必须可观测背压、不能把缺点或迟到数据作为成功 | 源采样速率、P50/P95/P99、CPU/RSS、队列积压及质量分布可复现；统计时间基准和样本总数入证据，标明有效测量 MEASURED 与达标裁决的区别 | 真实 G2 协议服务、NATS、独立源真值 | `module`/`performance` | 待新测试实现或正式收集验证 |

测试项在收集与审查完整断言前计为**尚未映射**，不能以文件名相似证明覆盖。针对性能项记录实际负载、时窗、吞吐、P95/P99、积压、资源与恢复曲线，能力测量有效与目标达标分别裁决。


业务用例既允许由多个单元断言证明内部算法，也必须有模块级实际行为证据。涉及两模块或完整源至终点的验证应分别由跨模块和全链路测试矩阵独立承担，不得用内部 Mock 取代工业真实读回。

# 5. 逻辑视图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  DEV["真实设备或 DG→Gateway2 工业源 Task"] --> POLL["Collector 设备读取"]
  POLL --> CHECK["协议类型/质量/时间校验"]
  CHECK --> BATCH["SampleBatch"]
  BATCH -->|"实时"| CORE["NATS Core"]
  BATCH -->|"可靠"| JS["NATS JetStream"]
```

<p class="figure-caption">图 5-1 Collector 的业务链路和责任边界</p>

按设备/点表完整解析、采样周期和超时、按 Task 去重调度、协议读取、缺测/数据质量、NATS Core 最新值和 JetStream 发布确认；不负责业务下游目标选择或 Storage 写入。

# 6. 进程视图

本模块一个独立容器内采用前台主进程；Common gRPC 负责管理诊断，专业任务由本模块按实际吞吐和异步 I/O 需求选择 Task/线程/事件循环。管理 gRPC 与业务 Task 隔离，不得因 Task disabled 使 Common 接口失效。状态机为 STARTING→READY/DEGRADED/DISABLED，必要时 FAILED/STOPPING；任务启用状态不是 Docker 进程创建状态。Docker 的 restart 策略不能代替业务幂等和可靠数据确认。

# 7. 开发视图

依赖按接口划分为 Bootstrap/Configuration Client、类型化 RuntimeConfig、ServiceConfigControl、Common、业务 Application、协议/数据适配器和 Metrics/Diagnose。Configuration SQLite 仅由 Configuration 持有，其他模块只接收完整 DTO。业务资源在 Application 层拥有明确生命周期，Core 不替代本模块实现业务重连、任务调度或控制安全。

# 8. 物理视图（部署视图）

统一 `deploy/compose.yaml` 中选定本模块容器和 SERVICE_ID，Docker 的业务 project 与 Configuration 的独立 project 共享 windhub bridge；工业协议 Task（如有）使用对应 macvlan。配置和管理 gRPC 使用 Docker DNS 主机名，不依赖容器固定 Bridge IP。仅挂载本模块真实业务状态/记录目录，禁止挂载旧业务配置 YAML 或 Snapshot；各模块独立容器，手动 Docker 与 CLI 启动参数相同。

# 9. 对外接口与 Contracts

Collector 的主动 ReadPoints、任务控制与指标诊断沿正式业务 Proto；数据输出仅经 NATS Core/JetStream 的正式 SampleBatch 线格式。业务 RPC 不含配置历史、发布、快照或任务意图持久化接口。

通用 RPC 严格遵循 Contracts：Common.GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose，以及单独的 ServiceConfigControl.ReloadConfig；这两个 gRPC Service 与 Configuration 的查询/CRUD 入口相互独立，避免把资源配置维护放入业务协议。

# 10. 核心业务逻辑与数据契约

## 10.1 数据来源及引用

serv_collector、task_collector、inst_device、dev_model、pt_table/pt_member/pt_point、inst_broker 及相关设备协议扩展 View；NATS Broker 为共享 inst_broker 记录，不在每个任务内保存一套连接配置。

## 10.2 Task 和数据/控制处理

任务根据所属 serv_collector.farm_id 继承 Farm；每个设备必须同 Farm，点表/协议类型与原生值一致。有效许可为 Farm∧Service∧Task。禁用 Task 停止产生新采样；已进入 JetStream 的可靠消息不受禁用动作删除。

采样周期来自 task_collector；按配置测点周期批读，协议客户端允许安全合并连续读但不得跨越非法地址/功能码。设备返回的时间标记与采集时刻分开；只有协议确有源时标才能写 source_time，不能用接收时间伪造设备源时间。RAW/PROTOCOL/BUSINESS 应是可区分的数据等级；协议点与业务点采用当前点表映射，保留质量 GOOD/BAD/UNCERTAIN/NOT_COLLECTED 与缺失项。重复采样/同值不凭值相等而去重。

## 10.3 可靠性与业务安全

可靠发布 ACK 必须来自 JetStream 明确接收结果；Realtime 非可靠最新值不等同历史全量。NATS 不可用时记录业务 DEGRADED/FAILED 及重试边界，不在内存中无限积压。

# 11. 运行配置与热更新

运行配置来源于当前 Configuration.GetServiceRuntimeConfig，响应包含 Service 类型、身份、完整依赖对象、当前全局 revision 和当前 Service 规范化 config_hash。变更采样周期、设备/测点分组时先构造新调度计划，确保旧任务停用与新任务启用不会双重采集同一身份/时间窗；设备连接变更需保证协议会话排空与资源回收。若当前协议不允许无损切换，使用 RESTART_REQUIRED。

在任何 Reload 返回结果中，config_revision/config_hash 都指最后成功生效的一份内存配置；CLI 不因 Configuration 数据更新自动向模块推送配置，也不触发 Docker 重启。Configuration 恢复 SQLite 文件后本模块继续用旧生效配置，直到显式 Reload 或独立重新启动。

# 12. 故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

# 13. 指标与诊断

实际采样点数/秒、采样周期 P50/P95/P99、批读取次数、质量分类、失败/超时、NATS Publish/PubAck、队列积压和任务异常均按设备、Task 和 Farm 标记。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。

# 14. 工业采样与发布的详细约束

## 14.1 调度模式

| 模式 | 触发 | 批次边界 | 使用边界 |
|---|---|---|---|
| POLL | Task 指定固定周期，主动批量读取 | 每个采集时隙形成一个来源事件 | fixed-rate、不重入、超期跳过 |
| SUBSCRIBE | ADS 原生 PLC 通知回调 | 原生通知事件/块 | cyclic/on_change；on_change 不虚构固定周期 |
| LISTEN | IEC104 主动上送 | 每个原生回调事件 | 仅按实际事件，不伪造未出现的样本 |

以 100 ms 周期为例，每个实际完成的时隙都及时提交源批，而不是等待整秒凑满再发送。固定周期描述采集和发布提交节拍，不承诺 Broker/Sink 同周期确认。I/O 超时需要计数跳过时隙并确保旧调用安全结束后才能释放和重建连接。

## 14.2 Reliable 的设备完整采样事件

每设备一个可靠历史采样计划，保证点组覆盖、所有权、周期、协议能力和消息大小限制互相一致。一个设备采样时隙先固定采样时间与采集时生效的设备/点映射结构身份，再完成允许的各协议块读取；多次读取不能称为物理同时测量。完成值和未读/读取失败必须区别，无法读取点按明确的 NULL/Quality 规则提供，不从后来的采样周期补凑一条旧完整行。同一设备同一采样时隙不得由多个 Task 生成部分重叠历史记录。

超限不得拆分一个历史同步采样事件后仍冒充完整设备宽表行；应报告配置不可满足或明确拒绝该计划。迟到回调不能追加到已封闭时隙。Realtime 原生订阅事件可按稳定规则发送子批，但不跨不相关源事件合并，也不要求每个模型步均被采到。

## 14.3 原生读取与数据质量

采集层从 RuntimePoint 的 `raw_dtype` 向 ADS/Modbus Core 协议 Point 传递原生 `data_type`，协议地址扩展由 `protocol_address_fields` 提供；禁止从业务 dtype 猜测源协议类型。采集层保留协议原始标量和采集来源时间，不在 Collector 预先应用 PointTable 工程 scale/offset 及 BusinessPoint 单位转换。业务转换属于后续拥有映射语义的模块，保证 RAW/PROTOCOL/BUSINESS 阶段清晰。采样返回的 sample_timestamp 与本次 queried_at 区分，单点失败不能错配其余点；不存在或不可读取点不能填成成功值。

ReadPoints 是一次性主动现场读取，不创建后台 Task、不发布附加 NATS 消息；InterrogateDevice 的 IEC104 总召结果必须分别表述命令受理、实际收到的点和未返回点，不能把超时冒充总召完成。

## 14.4 发布确认和有界资源

NATS Core publish 本地成功只代表客户端已受理发送，JetStream PubAck 代表 Broker 确认，不代表 Sink 已接收或 TDengine 已持久化。发布超时可能是已发送但未确认，单列 unconfirmed，不能同时算作确定失败和确定丢失。采集队列、最新值缓存、指标窗口和异常事件均有界；NATS 失效时通过业务状态和背压准确报告，不无限缓冲或伪造历史。
