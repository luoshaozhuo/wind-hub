<h1 class="title">Commander 软件设计</h1>

<p class="subtitle">v1_68 · 20261203 · 设计冻结语义与配置闭包整改</p>

> **Configuration 数据库契约（2026-12-01）**：Configuration Service 为 SQLite 配置唯一权威；本模块启动查询，CLI 显式 Reload，运行中失联维持已生效内存配置。废弃 NATS 配置广播及 Deployment/Bundle/Candidate 配置激活链路；本段取代旧配置发布/自动对账描述。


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
14. [核心技术与数据契约](#14-核心技术与数据契约)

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

Commander 对正式工业控制请求执行准入、设备路由、Fencing/租约、幂等、持久命令日志和请求级最终结果追踪。命令发起者（如 DCEMS）和执行端 Gateway/模型是独立职责，协议写入受理不表示物理控制已经执行。Commander 不重复实现 DCEMS 的 AGC/AVC/PFR/惯量决策算法。

当前配置由 Configuration 的 serv_commander/task_commander 和关联的 task_gateway、设备/点表结构在同一读事务中组装；Commander 运行中使用一份有效内存配置，业务审计与命令日志为独立持久业务数据，不属于配置快照。跨 Farm 路由由 Configuration 资源校验和 Commander 实际控制准入共同保证。

Common 与配置 Reload 遵循 Contracts；Docker 容器/网络由部署系统负责；工业协议写入与设备执行结果由 Gateway、Data Generator 分别报告。

---

# 3. 软件需求

对 DCEMS 或其他正式工业控制来源进行设备命令准入、路由、Fencing、幂等、审计与请求级执行结果追踪。

## 3.1 全容器化与配置生命周期

本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置更新由 CLI 修改 Configuration 当前 SQLite 后，显式调用本模块的 ServiceConfigControl.ReloadConfig。同 hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 RESTART_REQUIRED。Configuration 不注册 Reload，数据库恢复也不通知业务模块。单个进程同时至多运行一个 Reload。

## 3.2 通用管理契约

Common.GetServiceInfo 只返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id。Common.GetServiceStatus 返回实际 runtime_state、health、已启用 Task 的 dependencies、observed_at、**当前已生效**的 config_revision/config_hash/config_loaded_at 和最近 Reload 结果。Docker Running、配置 enabled、业务 READY 和实际控制/投递成功是不同状态。

## 3.3 模块业务功能

验证设备身份、命令类型、目标与取值范围，按设备串行化并执行租约/Fencing 约束，通过目标 Gateway Task 提交，持续查询直到 APPLIED/REJECTED/FAILED/UNKNOWN；不得将受理或 Gateway 协议 ACK 当作完成。

# 4. 用例视图

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 对 DCEMS 或其他正式工业控制来源进行设备命令准入、路由、Fencing、幂等、审计与请求级执行结果追踪。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

## 4.1 细化设计用例与验收契约

本节业务用例是正式测试分母来源，不以当前已有测试文件决定覆盖范围。每个用例必须建立至少一条可执行且可观察的测试用例映射；正常、异常、边界及必要重启分支按总体设计第 9 章的二维范围/目标分类。性能/可靠性首先确定可复现实测工况与安全不变量；能力测量有效可报告 MEASURED，只有已有正式目标时才评价 TARGET_PASS/FAIL。

<p class="table-caption">表 4-1 业务用例及测试用例追溯与验收条件</p>

| UC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| CMD-UC-001 | CMD-TC-001-01 | 控制入口与身份鉴别 | 来自 Gateway1 的设备控制 | 由 G1 控制入口注入合法、非法 token、未知设备和越界命令 | 未授权或身份不匹配必须拒绝，不能调用 G2 | 请求拒绝事件与实际 G2 动作均可核验 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CMD-UC-002 | CMD-TC-002-01 | 命令映射和执行路由 | 控制目标/目标 Gateway2 Task | 向两台 G2 Task 提交仅目标设备可执行的控制 | 错误映射不能写入非目标设备 | 按设备对账路由、变量和物理回读 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CMD-UC-003 | CMD-TC-003-01 | Fencing 与幂等 | 重复请求、旧租约、竞争控制；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 分别测试同 caller_id+request_id 重放、新 request_id 独立提交、旧 Fencing token 与并发控制者；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 旧租约和双写必须拒绝，仅相同 caller_id+request_id 重试不得重复物理执行；新 request_id 必须作为独立请求处理 | 每命令最多一条合法执行责任及明确终局；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |
| CMD-UC-004 | CMD-TC-004-01 | 请求级状态机 | ACK、APPLIED、FAILED、UNKNOWN | 分别制造 ACK、APPLIED、FAILED 和响应丢失 UNKNOWN | 不能将通信 ACK 或超时作物理成功 | 请求级状态和独立物理反馈形成闭合证据 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CMD-UC-005 | CMD-TC-005-01 | 审计与持久化 | 并发事件、进程重启；重启或审计写入中断的注入持续时间和恢复观察窗口按测试配置记录 | 并发提交命令、审计持久化后强制进程重启；记录故障注入与恢复时刻、请求和日志完整性 | 不能丢已接受的请求记录或将 UNKNOWN 当成功 | SQLite 审计、请求状态和重放终局一致；按原始请求及 command_id 独立验证完整性 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |
| CMD-UC-006 | CMD-TC-006-01 | 断链与恢复 | Gateway/Config/执行端故障；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 在控制执行期间断开 Gateway、Configuration 或执行端再恢复；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 不得重放已撤销命令或越权执行 | 控制安全、Fencing 及恢复结果可独立核验；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |
| CMD-UC-007 | CMD-TC-007-01 | 显式 Reload 串行化 | 合法/无变化/不支持在线生效配置；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 发起 Reload 与并发命令；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 旧版本、冲突、需重启不伪成功 | 运行中的路由版本与返回值一致；复核执行事件对应的实际状态和数据；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |
| CMD-UC-008 | CMD-TC-008-01 | 容量与越界拒绝 | 请求队列饱和和命令上限 | 连续送入超限命令 | 不得静默排队/虚假 ACK | 拒绝码、队列深度与真实终局一致；复核执行事件对应的实际状态和数据 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CMD-UC-009 | CMD-TC-009-01 | 审计 Outbox 补发 | 审计发布后端断线重启；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 触发恢复与重新交付；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 不得丢审计、不得重复业务执行 | 持久队列与外部审计可对账；复核执行事件对应的实际状态和数据；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |

测试项在收集与审查完整断言前计为**尚未映射**，不能以文件名相似证明覆盖。针对性能项记录实际负载、时窗、吞吐、P95/P99、积压、资源与恢复曲线，能力测量有效与目标达标分别裁决。


业务用例既允许由多个单元断言证明内部算法，也必须有模块级实际行为证据。涉及两模块或完整源至终点的验证应分别由跨模块和全链路测试矩阵独立承担，不得用内部 Mock 取代工业真实读回。

# 5. 逻辑视图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  DC["DCEMS 工业控制写"] --> GW["Gateway1 控制接入"]
  GW --> CMD["Commander 校验与 Fencing"]
  CMD --> EX["目标 Gateway Task"]
  EX --> DG["Data Generator INPUT/物理执行"]
  DG --> FEED["反馈经采集链返回 DCEMS"]
```

<p class="figure-caption">图 5-1 Commander 的业务链路和责任边界</p>

验证设备身份、命令类型、目标与取值范围，按设备串行化并执行租约/Fencing 约束，通过目标 Gateway Task 提交，持续查询直到 APPLIED/REJECTED/FAILED/UNKNOWN；不得将受理或 Gateway 协议 ACK 当作完成。

# 6. 进程视图

本模块一个独立容器内采用前台主进程；Common gRPC 负责管理诊断，专业任务由本模块按实际吞吐和异步 I/O 需求选择 Task/线程/事件循环。管理 gRPC 与业务 Task 隔离，不得因 Task disabled 使 Common 接口失效。状态机为 STARTING→READY/DEGRADED/DISABLED，必要时 FAILED/STOPPING；任务启用状态不是 Docker 进程创建状态。Docker 的 restart 策略不能代替业务幂等和可靠数据确认。

# 7. 开发视图

依赖按接口划分为 Bootstrap/Configuration Client、类型化 RuntimeConfig、ServiceConfigControl、Common、业务 Application、协议/数据适配器和 Metrics/Diagnose。Configuration SQLite 仅由 Configuration 持有，其他模块只接收完整 DTO。业务资源在 Application 层拥有明确生命周期，Core 不替代本模块实现业务重连、任务调度或控制安全。

# 8. 物理视图（部署视图）

统一 `deploy/compose.yaml` 中选定本模块容器和 SERVICE_ID，Docker 的业务 project 与 Configuration 的独立 project 共享 windhub bridge；工业协议 Task（如有）使用对应 macvlan。配置和管理 gRPC 使用 Docker DNS 主机名，不依赖容器固定 Bridge IP。仅挂载本模块真实业务状态/记录目录，禁止挂载旧业务配置 YAML 或 Snapshot；各模块独立容器，手动 Docker 与 CLI 启动参数相同。

# 9. 对外接口与 Contracts

提供控制提交、按 request_id/command_id 获取命令与执行结果、队列/诊断/审计查询；Gateway 正式执行接口返回 PENDING/APPLIED/UNKNOWN 等实际证据。所有结果沿正式 Contracts，禁止另设配置双版本管理 RPC。

通用 RPC 严格遵循 Contracts：Common.GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose，以及单独的 ServiceConfigControl.ReloadConfig；这两个 gRPC Service 与 Configuration 的查询/CRUD 入口相互独立，避免把资源配置维护放入业务协议。

# 10. 核心业务逻辑与数据契约

## 10.1 数据来源及引用

serv_commander、task_commander、task_gateway、inst_device、PointTable/协议写点与安全约束；task_commander.gateway_task_id 必须外键指向 task_gateway.id，Commander、目标 Gateway、设备属于同 Farm。

## 10.2 Task 和数据/控制处理

任务继承 serv_commander.farm_id。Farm 或 Task 禁用只禁止新增控制；已受理在途命令依命令审计与安全协议进行终态处理或明确 UNKNOWN，不销毁审计状态。必须防止同设备多个控制任务跨 Farm 错路由。

所有外部命令归一化为确定的 request_id/command_id、目标设备、点、业务方向、单位和截止时间；在同一可信 caller_id 域内，使用**相同 request_id 且相同规范化命令内容**重试时幂等返回已受理 command_id 集合，不再次调度现场写入；相同 caller_id/request_id 但内容不同必须冲突拒绝。**每次显式提交新的 request_id**属于独立控制请求，即使载荷相同也必须重新准入、审计并按安全校验后执行。不同 caller_id 使用相同文本 request_id 时相互隔离。网关到 Data Generator 的相同请求 ID 执行链亦须幂等，避免同一请求被重复物理执行。控制权限由受控 Gateway/Fencing 和实际工业业务逻辑保证；排队或租约过期不可放行旧命令。控制效果要求目标设备模型 INPUT 的请求级完成记录与可核对物理反馈。AGC/AVC/PFR/惯量场站策略若由 DCEMS 计算，Commander 不重新实现算法，只保证结果被安全执行。

## 10.3 可靠性与业务安全

任何情况下不得仅凭协议 ACK 直接宣称模型执行 APPLIED；物理反馈超时但执行结果未知，应记 UNKNOWN 并查询最终状态，不能盲目使用新的 request_id 重放非幂等控制。Vendor DCEMS 源码和镜像保持不可变。

确定性失败必须保留协议/设备层明确返回的有限、结构化拒绝码（如 INPUT_REJECTED、PERMISSION_DENIED、EXPIRED），不得统一覆盖为 DEVICE_REJECTED；底层仅给出任意异常文本或没有结构化代码时才使用 DEVICE_REJECTED 作为保守分类。上述错误均不等于模型物理执行成功，UNKNOWN 仍需保留请求身份与不确定性。

# 11. 运行配置与热更新

运行配置来源于当前 Configuration.GetServiceRuntimeConfig，响应包含 Service 类型、身份、完整依赖对象、当前全局 revision 和当前 Service 规范化 config_hash。控制路由/设备/目标变更时先冻结受影响新命令入口，检查在途命令与租约，只有能够保持请求因果关系和 Fencing 安全才热切换；否则 RESTART_REQUIRED，绝不强行覆盖未完成命令状态。

在任何 Reload 返回结果中，config_revision/config_hash 都指最后成功生效的一份内存配置；CLI 不因 Configuration 数据更新自动向模块推送配置，也不触发 Docker 重启。Configuration 恢复 SQLite 文件后本模块继续用旧生效配置，直到显式 Reload 或独立重新启动。

# 12. 故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

# 13. 指标与诊断

按控制类型、设备、Farm 统计受理/拒绝/过期、Fencing 拦截、执行完成/UNKNOWN、端到端时间、队列水位、租约失败、重复请求。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。

# 14. 核心技术与数据契约

## 14.1 数据模型、身份与来源权威

运行时由 BufferedJournal 保存最新执行状态、已登记的客户端 request_id、服务端 command_id、接收顺序及待落盘增量事件；SQLite 提供已受理身份/指纹/子命令 ID 的可恢复权威登记。T1 ACCEPTED 必须先在异步 SQL 事务 COMMIT 后可对外确认；T2 EXECUTING、T3 终态可先更新内存再批量落盘，但恢复必须对缺失执行证据保守判定 UNKNOWN，不得重发现场写入。

内存队列有固定上限。整批入队前必须预留其后 CONNECTING、EXECUTING、COMPLETED 等必要事件容量，确保已接收命令有空间记录终态。达到容量上限拒绝新命令；已终结、已落盘的缓存可回收。内存中的事件尚未落盘时，进程异常退出允许丢失。

## 14.2 核心业务算法与确定性规则

单个 PersistenceWorker 在主 Event Loop 中定期/定量提取事件快照；对同一 request_id 的全部 T1 ACCEPTED 事件不得在批量大小边界处拆开，须交由 SQLite 唯一 Writer 线程在同一事务内追加；事务成功后才从待落盘队列确认移除；失败保留原 event_id 及事件序列并重试。批次按生成顺序落盘，依靠 event_id 唯一约束和 INSERT OR IGNORE 等幂等策略避免重复追加。

SQLite 需持久保存 request_id、可信 caller_id、规范化指纹、command_id 有序集合及 ACCEPTED 的原子关系，以 command_events 的可信 caller_id、request_id、顺序下标和 SHA-256 指纹实现唯一性约束；保留 repository_meta、WAL/FULL、终态约束及待发布索引，不为展示目的复制命令模型。SQLite 不再承担运行时命令状态的唯一权威；已落盘历史查询和审计 Outbox 继续使用该表。receive_seq 由运行时内存分配，后台写入持久化水位，重启从最新落盘水位继续。

| 阶段 | 内存行为 | SQLite 行为 |
|---|---|---|
| T1 接受 | 整批校验并容量预留；生成稳定 command_ids；COMMIT 后返回 accepted | SQLite 同一事务持久请求指纹、全部 command_id 与 ACCEPTED |
| T2 执行 | 在现场写入前记录 EXECUTING | 后台批量落盘，不阻塞 PLC |
| T3 终态 | 按物理执行证据生成 SUCCEEDED/FAILED/UNKNOWN 等终态并支持即时查询 | 后台批量落盘 |
| JetStream 审计 | 不读取尚未落盘的事件 | 仅读取已落盘 PENDING，PubAck 后标记 PUBLISHED |

## 14.3 数据处理、通信与可靠性

默认持久化周期 50 ms、每次目标 500 事件（完整 T1 请求不得拆分）、待持久化队列容量默认 100000；`dispatcher.max_request_id_bytes` 默认 128 字节，`repository.accept_commit_timeout_ms` 默认 10000 ms。上述均是 commander.yaml 的可配置参数，修改需重启。完整命令组在全部终结、审计事件确认发布、保留期届满后按既有规则清理。SQLite 不可用期间允许已受理命令继续执行并更新内存；后台重试和运行状态报警，达到内存容量上限后拒绝新准入。

正常停止先停止准入并安全处置在途命令，再在有界期限内排空 PersistenceWorker，随后排空审计并关闭连接、数据库。排空失败时返回明确失败及剩余事件数量，不得报告成功停止。强制退出或突然断电不能保证内存事件保存。

## 14.4 一致性与故障边界

重启只根据已经成功写入 SQLite 的受理身份及执行证据恢复。已落盘 EXECUTING 且未终结命令恢复为 UNKNOWN；仅有 ACCEPTED/CONNECTING 的记录不能单凭缺失 EXECUTING 就断言未发送，除非存在能够证明底层 I/O 未启动的持久收敛证据，否则也保守标为 UNKNOWN；**这些恢复结果不是对实际物理执行情况的绝对证明**：若崩溃前内存 T2 与 PLC 写入已发生但未落盘，SQLite 无法获知事实。无论恢复为何状态，禁止自动重新下发旧命令。

已落盘但尚未发布的审计事件继续由 JetStream Outbox 补发；尚未落盘的事件明确不保证恢复。物理设备会话、I/O 资源所有权和旧进程隔离服从本模块进程资源所有权规则。
