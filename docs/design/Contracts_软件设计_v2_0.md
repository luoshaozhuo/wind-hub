<h1 class="title">Contracts 软件设计</h1>

<p class="subtitle">v2_0 · 20261205 · 宽表重构设计 · 20261127 实现状态与验收边界勘误</p>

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

- 1. 文档约定
  - 1.1. 字体约定
  - 1.2. 绘图约定
  - 1.3. 公式约定
  - 1.4. 代码约定
- 2. 软件设计指导原则与编制方法
  - 2.1. 总则
  - 2.2. 需求体系及描述规范
  - 2.3. 4+1 架构视图：内涵、外延与表达规范
  - 2.4. 测试设计方法、组织及验收规范
- 3. 范围、版本与共同规则
  - 3.1. 角色与配置来源
- 4. Common Service：身份、状态和诊断
  - 4.1. 服务定义
  - 4.2. GetServiceInfo
  - 4.3. GetServiceStatus
  - 4.4. 指标、事件与错误
  - 4.5. CommonService RPC 完整字段矩阵
- 5. 独立业务配置控制 Service
  - 5.1. ServiceConfigControl
  - 5.2. Reload 原子性
- 6. Configuration：当前运行配置查询
  - 6.1. ConfigurationService
  - 6.2. 运行配置 DTO
  - 6.3. View 查询与规范化资源写入
  - 6.4. 数据库信息、完整性与文件传输
  - 6.5. 当前配置和 CRUD 的完整消息结构
  - 6.6. 数据库文件和分页的传输不变量
  - 6.7. ConfigurationService RPC 完整字段矩阵
- 7. Collector 数据契约
  - 7.1. SampleBatch v4 结构与约束
  - 7.2. CollectorService RPC 完整字段矩阵
- 8. Sink 数据契约
  - 8.1. Kafka v3 设备级历史记录
  - 8.2. SinkService RPC 完整字段矩阵
- 9. Storage 数据契约
  - 9.1. Storage 专用 RPC 及责任边界
  - 9.2. Storage 查询模型与字段编号
- 10. Commander、Gateway 和 Data Generator 控制契约
  - 10.1. CommanderService RPC 完整字段矩阵
  - 10.2. IndustrialGatewayService RPC 完整字段矩阵
  - 10.3. DataGeneratorService RPC 完整字段矩阵
- 11. 配置、运行和工业控制状态的独立边界
- 12. 兼容性、接口判据与安全
- 13. 测试与验收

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


# 2. 软件设计指导原则与编制方法

本章规定本设计书的编制准则，不是特定系统的内部实现说明，也不要求按传统瀑布流程开发。后续章节必须以需求为依据；非适用事项应注明理由，不机械增加模块或抽象。

### 2.0 规范性参考文献与优先级

本设计书的公式和图形表达必须参考并遵守下列项目规范，引用文件为本设计的规范性依据，而非可选阅读材料：

| 规范文献 | 适用范围 | 强制规则 |
|---|---|---|
| 《符号体系.md》 | 数学公式、标量、矢量、矩阵、张量、时间导数等 | 同一物理或数学量必须保持符号和对象层级一致，不得因编码便利擅自换符号；统计标量可新增本文件局部符号，但须显式定义、不与既有符号冲突 |
| 《软件系统建模图形与表达规范.md》（v0_2） | 业务流程、算法流程、DFD、状态、时序、伪代码、图题及图形语义 | 按建模目的选图；流程图区分过程、判断、输入输出、子过程与存储；数据流与控制流不得混用；Mermaid 初始化及图题遵循对应条款 |
| “项目对外接口定义”、“项目专用接口定义”、“项目数据契约” | 对外 RPC 和采样数据契约 | 实际字段、枚举、消息结构以代码库当前已冻结契约为准，不在需求书臆造字段或新接口 |

规范发生冲突时：实际对外数据契约按已冻结 Contract 执行；符号记法遵从《符号体系》；绘图遵从《软件系统建模图形与表达规范》；本章补充具体业务编制与验收口径。若仍存在冲突，应明确列出待决差异而不能暗中选取一种表述。

## 2.1 总则

本节规定软件设计书的编制原则、设计深度和工作流程。软件设计以需求为依据，以架构视图组织设计内容，以明确的行为与接口契约约束实现，并通过测试与验收验证设计目标。优先采用简单、安全、高效的方案，避免无依据的功能扩展和过度设计。

### 2.1.1 需求驱动原则

软件设计必须来源于已确认的需求，不应从技术方案反向编造需求。

<p class="table-caption">表 2-1 需求驱动设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 需求依据 | 关键功能、技术机制和质量约束应能够追溯至需求 |
| 设计范围 | 不擅自增加功能或扩大系统职责 |
| 需求分解 | 原始需求与分类需求保持完整、一致 |
| 设计取舍 | 同样满足需求时，优先选择职责更少、依赖更少的方案 |
| 需求变更 | 新增或改变系统行为时，先核对需求，再修订相关设计 |

### 2.1.2 职责与边界明确原则

系统及组件必须具有清晰的职责、依赖方向和状态所有权。

<p class="table-caption">表 2-2 职责与边界设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 系统边界 | 明确本系统负责什么、不负责什么 |
| 组件职责 | 重要职责有明确的负责组件，避免重复承担 |
| 状态所有权 | 关键状态具有明确的权威来源和修改责任 |
| 接口边界 | 区分内部接口、对外接口与外部依赖 |
| 依赖控制 | 避免循环依赖和不必要的跨层访问 |
| 简单性 | 不因假设性的扩展需要增加抽象、兼容层或冗余实现 |

### 2.1.3 行为与契约确定原则

设计应消除影响正确性的重要歧义，但不规定无关的私有方法。

<p class="table-caption">表 2-3 行为与契约设计要求</p>

| 设计对象 | 必须明确的内容 |
|---|---|
| 业务操作 | 触发条件、输入、反馈、业务输出及处理规则 |
| 接口 | 参数、类型、返回值、错误、超时及版本语义 |
| 状态 | 状态定义、转换条件、终态与非法转换 |
| 数据 | 数据结构、约束、所有权、一致性与生命周期 |
| 并发操作 | 执行顺序、同步条件、互斥范围与竞争裁决 |
| 异常操作 | 失败条件、处理结果、恢复行为及禁止行为 |

同一契约应有唯一的规范定义位置，其他章节通过引用关联，不重复规定矛盾规则。

### 2.1.4 资源与异步操作安全原则

异步操作的业务结果、底层执行活动和资源生命周期必须分别判断。

<p class="table-caption">表 2-4 异步操作与资源管理原则</p>

| 概念 | 定义及设计要求 |
|---|---|
| 操作逻辑终结 | 业务层已形成最终处理结果，不代表底层活动已经结束 |
| 底层 I/O 安全结束 | 有可信证据表明相关 I/O 不再继续执行或产生新的相关资源访问 |
| 安全隔离 | 通过可验证措施，使未结束操作无法与后续操作发生有害冲突 |
| 资源所有权 | 明确谁创建、持有、跟踪和释放资源 |
| 资源安全释放 | 满足安全结束或可信隔离条件后，才允许释放或复用可能产生冲突的资源 |

核心原则：操作超时不等于底层 I/O 结束；未确认 I/O 安全结束或隔离前，不得释放可能引发冲突操作的执行资源。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["发起异步操作"] --> B{"规定时间内完成?"}
    B -->|是| C["核实底层 I/O 已安全结束"]
    B -->|否| D["记录超时或结果不确定"]
    D --> E["资源所有者继续跟踪底层活动"]
    E --> F{"I/O 已安全结束或可信隔离?"}
    F -->|否| G["保持必要的资源占用与冲突保护"]
    G --> E
    F -->|是| H["安全释放或复用资源"]
    C --> H
```

<p class="figure-caption">图 2-1 异步操作超时与资源安全释放流程</p>

对异步操作应区分超时、取消、异常和正常结束；不能仅凭调用方返回、Future/Task 取消或连接状态判断底层 I/O 已安全结束。

### 2.1.5 性能与资源有界原则

性能设计围绕明确的负载与质量要求展开，而不是无依据地增加并发或缓存。

<p class="table-caption">表 2-5 性能与资源有界设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 负载模型 | 明确请求规模、并发规模、数据量及运行条件 |
| 容量约束 | 队列、线程、Task、连接、缓存及存储资源应有合理边界 |
| 背压 | 资源不足时明确等待、拒绝、丢弃或降级策略及适用条件 |
| 缓存 | 明确缓存用途、权威数据来源、失效与容量策略 |
| 性能指标 | 明确时延、吞吐、资源占用及测量口径 |
| 性能取舍 | 不得以违反正确性、安全性和可靠性约束换取性能 |

### 2.1.6 故障可控与恢复原则

设计应覆盖正常运行及合理预期的异常场景，明确故障影响范围和恢复条件。

<p class="table-caption">表 2-6 故障与恢复设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 故障识别 | 明确可能的超时、通信失败、存储失败、任务异常和进程崩溃 |
| 故障隔离 | 限制故障传播，避免无关组件或资源被错误影响 |
| 状态可信 | 不将未知状态解释为确定成功或失败 |
| 重试与恢复 | 明确允许重试的条件，禁止可能产生危险副作用的盲目重试 |
| 持久化恢复 | 规定异常中断后的数据一致性及状态恢复规则 |
| 生命周期 | 明确启动、就绪、运行、关闭和重启期间的异常处理 |
| 失效行为 | 无法恢复时应有明确的降级、阻塞或停止服务条件 |

### 2.1.7 横切能力非侵入式原则

日志、审计、指标、追踪、权限校验等横切能力应与核心业务逻辑分离，优先通过统一的边界组件、装饰器、中间件或独立服务实现，不应将重复的技术处理流程散布在业务代码中。非侵入式不等于隐藏业务约束：凡影响业务准入、执行结果、事务一致性或故障处理的规则，必须在业务契约中明确，并保留必要的显式调用点。

<p class="table-caption">表 2-7 横切能力非侵入式设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 职责分离 | 业务组件负责业务规则与状态转换；横切组件负责统一的记录、采集、校验与传输机制 |
| 边界统一 | 在服务入口、应用服务边界、消息发布边界等明确位置接入横切能力，避免各业务分支重复编排 |
| 最小侵入 | 不为记录日志、采集指标或传播追踪上下文而改变业务方法的核心控制流程和返回语义 |
| 审计正确性 | 审计事件的业务含义及产生时机由业务契约定义；持久化、投递、重试等通用机制与业务处理解耦，同时保证要求的一致性 |
| 故障影响 | 明确横切能力故障时的阻断、降级或重试规则；不得默认其失败不会影响业务，也不得默默吞掉必须处理的错误 |
| 可读性与验证 | 业务代码能够直接体现主流程；横切处理可独立测试，端到端测试验证其与业务契约一致 |

不为追求形式上的非侵入而引入复杂框架或过多抽象；简单、清晰的显式边界优先于难以追踪的隐式执行机制。

### 2.1.8 公共能力复用与冗余控制原则

优先使用符合需求的标准库、成熟软件包、现有工具及公共组件；相同且稳定的职责才提炼为公共能力，不重复发明、不为假设性扩展提前设计框架。

<p class="table-caption">表 2-8 公共能力复用与冗余控制要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 复用优先 | 先评估现成组件是否满足功能、安全、性能及维护要求，再决定是否自行实现。 |
| 提炼公共职责 | 多模块存在稳定相同的职责时统一实现；业务规则留在所属业务模块。 |
| 控制依赖 | 核查成熟度、许可证、版本、安全维护及引入成本。 |
| 控制抽象 | 避免仅为减少少量重复而引入复杂框架或多层转发。 |
| 清理冗余 | 统一能力落地后删除重复、废弃和不必要的兼容实现。 |

### 2.1.9 图表表达与设计一致性原则

设计优先使用合适的图形和表格表达结构、流程、时序、状态及约束，图表不能代替必要的精确定义。

<p class="table-caption">表 2-9 图表表达与一致性设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 视图完整 | 使用 4+1 架构视图组织系统设计，覆盖适用内容 |
| 图形选择 | 根据表达目的选择结构图、状态图、时序图、活动图等 |
| 图表一致 | 图形、表格和正文不得相互矛盾 |
| 跨章节一致 | 同一接口、状态、参数及资源规则保持一致 |
| 设计深度 | 明确影响系统行为的契约，允许自主选择内部实现细节 |
| 可验证性 | 关键设计要求应能够对应测试条件与验收证据 |

### 2.1.10 软件设计工作流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["识别系统边界与用例"] --> B["描述原始需求"]
    B --> C["分类分解与一致性检查"]
    C --> D["4+1 架构设计"]
    D --> E["细化关键技术契约"]
    E --> F["测试设计与验收标准"]
    F --> G{"设计完整、一致、可验证?"}
    G -->|否| H["修订相关需求或设计"]
    H --> B
    G -->|是| I["形成软件设计基线"]
```

<p class="figure-caption">图 2-2 软件设计编制流程</p>

工作流程允许迭代，不要求传统瀑布式阶段。发现缺口或冲突时直接修订相关需求、架构视图或契约，不通过追加覆盖性条款解决。

### 2.1.11 规范性参考文献及项目无关性

本章为跨项目通用设计与编制规范，不得写入具体仓库、服务、业务协议、接口文件路径或项目专有指标。设计正文引用具体项目的源码、配置和协议文件时，应放在相关业务章节或接口/数据契约章节。

- **《符号体系.md》**：数学量类型、变量命名、标量/矢量/矩阵/张量、下标和公式运算的规范性依据。统计业务中的普通标量同样遵守其标量与阵列的区分原则。
- **《软件系统建模图形与表达规范.md》**：业务流程、DFD、活动/状态/时序图、算法图、伪代码和图元语义的规范性依据。

规范性引用以文件标题和相应章节为准，不复制全文；引用之间存在冲突时先识别并修订冲突，不擅自切换符号或重新解释图元。任何设计实例的具体接口名称、消息字段和技术约束均在第三章及后续适当章节给出。

## 2.2 需求体系及描述规范

需求采用“识别用例 → 逐条描述原始需求 → 分类分解 → 总分一致性检查”的方法。用例应从外部使用者及运行场景出发，覆盖适用的部署、启动、正常使用、配置、运维、正常关闭、重启及异常恢复过程；不局限于业务 RPC，也不将内部技术机制机械列为用例。用例识别属于需求分析，第 4 章用例视图负责表达参与者、边界及用例关系。

<p class="table-caption">表 2-10 原始需求描述字段</p>

| 字段 | 描述要求 |
|---|---|
| 编号 | 唯一原始需求标识，例如 `UR-01` |
| 名称 | 准确概括使用者需要的能力或运行场景 |
| 请求方（Requester） | 发起操作的外部系统、服务或接口，如外部客户端、上层服务、进程管理系统；消息和周期自动触发时可以没有直接请求方，标记“不适用” |
| 触发方式（Trigger） | 标明触发类型、事件来源、触发条件及必要的周期或接口；允许多个类型组合，区分外部触发和内部自动步骤 |
| 输入（Input） | 请求方向本系统提供的数据、参数和信息 |
| 反馈（Response） | 本系统返回请求方的确认、状态、结果及错误信息 |
| 目标方（Destination） | 接收本系统业务输出的外部系统、消息中间件或现场设备；没有时标记“不适用” |
| 业务输出（Output） | 本系统发往目标方的数据、消息或控制指令；没有时标记“不适用” |
| 业务流程（Flow） | 用 Mermaid 表达主要控制流程、数据输入/输出及重要异常，已表达的动作不重复 |
| 业务规则（Business Rules） | 补充主流程未精确定义的术语、公式、算法、初始化、阈值和边界；允许文字分条、LaTeX、图、伪代码或表格，不重复业务流程 |
| 关键约束（Constraints） | 性能、可靠性、安全、审计、可观测性、错误信息、缓存、I/O 与背压等可验证的非功能要求 |

反馈与业务输出必须分开：反馈面向请求方，业务输出面向目标方；请求方与目标方可有多个，且请求方断连不必然撤销已接受的业务操作。

### 2.2.1 触发方式分类与标注规则

原始需求必须列出实际适用的触发方式；同一需求可以组合多种触发方式，不能把处理流程中的普通步骤误写成独立触发。触发方式描述“何时、由什么启动”，不预先决定线程、定时器或队列等内部实现。

- **消息触发（Message）**：外部消息到达，例如实时消息或可靠消息；标明消息来源与订阅范围。
- **周期触发（Periodic）**：达到配置周期，例如实时周期输出或变化加周期保底；标明周期来源及生效条件。
- **API 触发（API）**：收到明确的外部接口请求，例如任务启动或配置应用接口；标明接口和调用方。
- **状态触发（State）**：受监控对象的状态发生满足条件的变化，例如外部依赖从不可用恢复可用；标明状态条件，不把普通循环迭代误列为触发。
- **生命周期触发（Lifecycle）**：服务进入启动、关闭、重启或配置生效等阶段；标明阶段及必要前置条件。

周期触发与消息触发可以同时存在：消息到达更新数据，周期到达决定何时输出。若无外部直接请求方，Requester 写“不适用（自动触发）”，但仍须列出消息生产者或状态来源；触发方式不替代 Input、Response 与 Output 的定义。

### 2.2.2 原始需求四节结构与写作原则

各 UR 固定为四节：**基本信息与触发方式、业务流程、业务规则、关键约束**。根据语义选择最清晰的表达形式；文字、公式、图形、伪代码和表格地位平等；**业务流程图已清楚表达的处理不得在后两节复述**。规则和约束必须有唯一规范定义，其他章节仅引用。

1. **基本信息与触发方式**：表格列出 Requester、Trigger、Input、Response、Destination、Output。Trigger 采用第 2.2.1 节分类，明确事件来源、触发条件及周期或 API。
2. **业务流程**：Mermaid Flowchart 或适用的 UML 活动图表达触发入口、主要处理、判断、数据输入输出、重要异常及恢复出口；复杂算法通过“预定义过程”节点指向第三节，不在总流程中堆叠实现细节。
3. **业务规则**：仅描述流程图无法精确表达的算法、公式、阈值、初始化、状态不变量、顺序及边界。允许文字分条定义、算法流程图、DFG、LaTeX 公式、表格或明确标为 `text` 的伪代码；必须说明输入、输出、初始值、边界及终止条件。无额外内容时标注“无额外规则”。
4. **关键约束**：**优先给出定量要求**（带单位、作用范围、测量窗口、默认值或硬上限、验收方法）；不能合理量化的才采用具有明确判定条件的定性要求。**仅放可核验的非功能要求**，按性能与容量、可靠性与恢复、安全与授权、审计、可观测性、错误信息、缓存与有效期、I/O 资源安全、背压与过载分类；无关分类可以省略或说明不适用。约束应给出故障条件、正确结果、测量或验收口径，不得用抽象口号代替。

### 2.2.3 业务图形元素与数据语义

参照《软件系统建模图形与表达规范.md》第 5.1 节 Flowchart、第 7.1 节 DFD 与第 8.1 节算法规范。业务活动图的控制流箭头表示处理顺序，DFD 箭头表示数据流，**两者不得混用**。图中应以不同形状区分处理、判断和数据。

| 元素 | Mermaid 写法 | 语义 |
|---|---|---|
| 开始/结束 | `A([开始/结束])` | 明确入口和完成/失败出口 |
| 处理 Process | `B["更新缓存"]` | 矩形，表达动作而非数据 |
| 判断 Decision | `C{"已过期?"}` | 菱形，分支标明条件 |
| 输入/输出 Data | `D[/"采样消息"/]` | 平行四边形，表达数据输入/输出 |
| 预定义子过程 | `E[["计算统计指标"]]` | 双边矩形，引用业务规则的算法说明 |
| 数据存储 | `F[("最新值缓存")]` | 存储节点；仅在理解读写关系必要时出现 |

不因形式要求增加无意义数据节点。数据来源、存储及复杂数据变换应单独绘制 DFD，避免业务活动图变成混杂的控制/数据流图。Mermaid 第一行初始化配置、图编号和图题仍须符合第一章。

### 2.2.4 业务规则、输出定义与关键约束的具体要求

- **业务规则**：定义与边界条件优先文字分条；涉及数学关系必须使用 LaTeX 独立公式；复杂步骤按需使用 Flowchart/DFG 或伪代码补充。表达形式不限于图和表；精确定义阈值、边界、初始化、更新基准和不可变条件，不复述主流程动作。算法必须能够独立据输入判断预期输出。
- **性能与容量**：优先用定量指标给出负载范围、时延/吞吐口径、并发及资源上限；必须区分设计目标、默认配置、不可突破的资源上限和验收实测值；未确定的阈值不得虚构。
- **可靠性及 I/O**：明确超时、结果不确定、重试、恢复、安全收敛及资源释放条件。调用返回或 Task 取消不代表底层 I/O 已结束。
- **错误信息**：定义错误类别、错误码或结果、对象与关联标识、发生阶段、可检索证据及敏感信息脱敏；禁止把 UNKNOWN 伪装为成功或明确失败。
- **缓存与背压**：规定缓存键、容量、更新/覆盖、过期、丢弃、等待、拒绝、暂停消费及恢复条件；所有超限策略必须可观测。
- **安全与审计**：列出认证、授权、控制边界以及需审计的操作、事件产生时机、关联 ID、可信保存与失败处理；运行日志不能代替审计。
- **可观测性**：指标、统计窗口、状态、事件、更新时间、无数据语义及告警；可结合真实场景验收。

**指标、计算和输出契约完整性（强制）：**凡使用“计算、统计、比较、阈值、状态、错误、容量、返回结果”等词定义业务能力，必须形成封闭的输出集合；不得用“等”“包括但不限于”替代本版本必须实现的清单。每个指标/派生字段至少定义以下内容；其中数学计算不得仅写在表格单元格内，必须另列可渲染的 LaTeX 公式：

| 必填字段 | 内容 |
|---|---|
| 唯一标识、类型和单位 | 与公开接口字段或指标名一致；明示 `counter/gauge/histogram`、计量单位 |
| 统计层级和数据来源 | 系统 / 进程 / 组件 / 任务 / 消费者；事件记录点、分子和分母来源 |
| 计算公式与口径 | 累计/窗口/瞬时，窗口端点、去重规则、事件计数次数、百分位算法 |
| 触发、初始化和重置 | 何时采集/计算、初始值、首个周期、进程重启、配置热更新 |
| 边界与缺失 | 零分母、空样本、UNKNOWN、超时、重复投递、源不可达的值域与 `unavailable` 语义 |
| 输出与验收 | 指标名、采样时间、窗口、可用性表达、配置边界及给定数据可独立验算的实例 |

**示例与可复算性（强制）：**当业务规则涉及多种计数口径、状态转换、时间窗口、边界分支或重试等易混淆情形时，至少给出一个具体输入—处理过程—预期输出的完整算例。算例必须标明初始条件、计量单位、每一步事件及最终结果；若同时存在样本条数、批次数、I/O 尝试次数等不同统计单位，须分别列出，禁止混用。算例应覆盖易误解的边界（例如重试成功仍有失败尝试记录），且结果必须可直接转化为确定性测试断言。算例是对定义的验证，不得取代规范性定义，也不应重复流程图中的全部步骤；涉及计算关系仍按第一章使用 LaTeX。

**数学定义与表达门禁：**业务规则的文字定义应独立成段或分条；涉及计算时，必须在定义后给出独立 LaTeX 公式，逐一释义变量、单位、取值域以及零分母、空样本和无效值。算法图与伪代码是可选的精度增强手段，不得要求所有业务规则使用表格。公式与中文混排遵守第一章 §1.3.1。

**约束定量优先门禁（强制）：**关键约束首先给出数值、单位、统计范围、采样方法、允许误差、测试条件和通过标准；可配置阈值应列出默认值及合法范围。仅当约束本质上无法定量（例如禁止错误 ACK）时，才用可判定的定性约束。不得用“及时、足够、合理、有界、尽可能、低延迟、高可靠”等词代替具体要求；未完成基准测试的数值应标明“设计验收目标，尚未实测”，不得声称达标。

**完备性门禁：**业务规则涉及的状态枚举、错误分类/错误信息字段、缓存容量及淘汰策略、I/O 结果、背压策略、审计与统计输出均应列举封闭集合和边界输入；凡无法根据文档构造确定预期结果的要求，视为需求未完成，不得标记为可编码。参数可以配置，但必须说明合法范围、默认/缺省行为及越界错误；性能数值未经验证时不得伪称已达标。每项约束必须可追溯至可执行的 UC/System 场景。

每项业务规则和关键约束须能由 UC/场景及第 14 章测试追溯；第 5～13 章详述实现契约时应引用 UR，不得另造冲突定义。

统一样式：

```text
### 3.x UR-xx 需求名称
#### 3.x.1 基本信息与触发方式
Requester / Trigger / Input / Response / Destination / Output
#### 3.x.2 业务流程
Mermaid 活动流程图，含重要异常及数据输入输出
#### 3.x.3 业务规则
可用文字、LaTeX、伪代码、图或表格精确定义算法、初始化与边界，不重复流程
#### 3.x.4 关键约束
按性能、可靠性、安全、审计、可观测性、错误、缓存、I/O、背压列可验证要求
```

本节也是第三章及后续章节的强制完整性验收标准。

<p class="table-caption">表 2-11 分类需求体系与描述重点</p>

| 类别 | 核心问题 | 典型要求 |
|---|---|---|
| 功能需求（Functionality） | 系统提供什么行为 | 对外能力、业务流程、业务规则、输入输出与状态反馈 |
| 性能需求（Performance） | 运行速度与资源上限 | 时延、吞吐、并发、调度、公平性、容量、背压、资源消耗、扩展能力 |
| 可靠性需求（Reliability） | 故障时如何保持正确与恢复 | 容错、超时、重试、请求关联、事务、持久化、故障恢复、可用性、未结束操作的资源管理 |
| 安全需求（Safety & Security） | 如何防止危险或非法控制 | 控制权、互锁、失效安全、认证、授权、通信及数据安全 |
| 横切能力（Cross-cutting Concerns） | 如何观测、管理与追责 | 审计（操作证据、可靠投递、完整性、追溯）、日志、指标、追踪、配置、版本、可测试性、可维护性 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A[识别系统边界与外部参与者] --> B[识别部署、使用与运维用例]
    B --> C[逐条描述原始需求 UR]
    C --> D[分解功能、性能、可靠性、安全与横切能力需求]
    D --> E{总分完整且一致?}
    E -->|否：补充或澄清| B
    E -->|是| F[形成可追溯的分类需求]
```

<p class="figure-caption">图 2-3 需求识别、分解与一致性检查流程</p>

分类需求必须从原始需求的输入、反馈、业务输出、规则和约束中推导，不得遗漏、矛盾或未经确认增加能力；多条原始需求的共同约束可以合并，但必须保留来源编号。每条分类需求应给出可核验条件，性能要求还需明确测量口径，不虚构现场阈值。审计应独立于普通日志定义，不得以运行日志代替审计证据。

需求分类与设计专题是不同维度：启动、正常关闭、重启及 Reload 属于跨需求的运行生命周期设计，统一在进程视图展开；相应行为和质量约束分别由原始需求及分类需求追溯。

## 2.3 4+1 架构视图：内涵、外延与表达规范

<p class="table-caption">表 2-12 4+1 架构视图的职责与成果</p>

| 视图 | 关注范围 | 主要成果 | 不应混淆 |
|---|---|---|---|
| 用例视图（+1） | 参与者、系统边界、典型/异常场景 | 系统上下文、用例、业务流程 | 不负责线程调度 |
| 逻辑视图（Logical） | 组件职责、模型、接口、状态规则、依赖 | 组件图、类/数据关系、状态图 | 不等于源码目录树 |
| 进程视图（Process） | 进程、线程、Event Loop、Task、协作、生命周期、同步、并发、资源、背压、缓存、故障恢复 | 运行结构图、任务所有权表、时序/状态/活动图、资源预算 | Task 不等于 OS 线程；图名须区分标准 UML 与示意图 |
| 开发视图（Development） | 软件模块边界、层次、静态依赖、公共契约与复用关系 | 模块图、依赖图、模块职责表 | 不描述真实并发拓扑，也不列现有代码修改清单 |
| 物理视图（Physical/Deployment） | 节点、进程部署、存储、网络、控制权和现场外部依赖 | 部署图、网络/故障域/外部依赖表 | 不是现场设备内部物理结构模型 |

### 2.3.1 用例视图的场景编写规范

用例以参与者的完整业务目标为单位组织，而非以原始需求、RPC 或内部模块为单位逐条改名。一项用例可以关联多项原始需求；一项原始需求也可以由多个业务场景共同覆盖。用例视图回答“在具体业务场景中系统如何工作”，不代替逻辑视图、进程视图和数据设计。

<p class="table-caption">表 2-13 业务场景用例的必备描述要素</p>

| 要素 | 编写规定 |
|---|---|
| 用例身份与目标 | 给出唯一编号、业务场景名称及参与者要达成的可观察目标；名称使用业务活动，不使用内部机制命名 |
| 参与者与触发条件 | 列明实际发起操作的外部角色；内部定时任务、恢复及发布等自动步骤不得虚构外部参与者 |
| 前置条件 | 列明系统就绪、授权、配置或数据存在等必要条件；不得混入未确认的实现假设 |
| 主业务流程 | 以 Mermaid 业务活动图（flowchart）为主要表达，覆盖触发、校验、关键处理、反馈及后置结果；以判断节点表达重要分支，避免大段编号文字复述 |
| 分支与异常流程 | 在活动图中呈现影响业务结果的主要异常出口；罕见或不宜展开的异常在简明说明表中概括，避免为了完整而画出所有技术异常 |
| 后置条件 | 明确成功和失败之后的业务状态、外部可见结果、未完成事项及后续查询方式 |
| 需求追溯 | 标明相关 UR；核对全部 UR 在真实场景中得到覆盖，但不要求 UR 与 UC 一一对应 |

跨用例共享的内部机制（如存储、审计发布和调度）应作为相关业务流程中的自动步骤或支撑行为描述；只有存在独立业务目标时才另立用例。应避免将一串 gRPC 方法名或 CRUD 操作直接当作完整用例，也不得在用例章节展开线程、锁、表结构及类方法等实现细节。

用例的正文采用“一张业务活动图 + 一张简明用例说明表”的表达形式。活动图包含主路径、必要判断以及重要异常分支；图中节点使用业务动作，不展开展示内部类、锁和数据库事务。说明表只填写参与者、业务目标、前置条件、主要异常、后置条件及关联需求。业务分支已在图中完整表达时，不再重复书写大段“主业务流程”和“异常流程”；复杂跨参与者消息时序可在独立小节补充时序图。图题和表题按文档约定独立编号。

进程视图应按四个设计专题组织，而不是按需求类别重复划分：

<p class="table-caption">表 2-14 进程视图的四类设计专题</p>

| 专题 | 必须明确的设计对象 | 推荐表达 |
|---|---|---|
| 运行时结构 | 进程、线程、Event Loop、Task、线程池、组件与资源所有权 | 分层运行结构图、Task 职责表 |
| 运行生命周期（Runtime Lifecycle） | 启动、初始化、就绪、运行、Reload、正常关闭、重启及其阶段转换 | 生命周期状态图、启动/关闭/Reload 时序图 |
| 并发与资源管理 | Task 协作、队列、通知、同步、调度、容量限额、背压、缓存及释放 | 任务协作时序图、资源与背压策略表 |
| 异常与恢复 | 超时、取消、故障隔离、未收敛 I/O、崩溃恢复与降级 | 故障状态图、异常裁决矩阵 |

各专题共享同一运行模型，明确创建者、所有者、同步关系和退出条件；不因分节而重复定义状态或资源。生命周期是进程视图的独立设计专题，不是第六类需求。

图表仅使用其可准确表达的语义：结构关系用 Mermaid Flowchart；行为交互用 Sequence Diagram；状态约束用 State Diagram；条件控制用活动/流程图。图题说明对象、范围及图类型。关键质量属性贯穿各视图，不能只写在单独的“非功能要求”段落。

## 2.4 测试设计方法、组织及验收规范

测试以正式 UR、UC、接口与业务不变量为依据，实行 **范围 × 目标** 两维独立分类，物理目录按模块和业务域组织，不按测试层级分目录。全系统的唯一规则及完整目录以《wind-hub 总体逻辑架构设计》§9.2～9.5 为准。

<p class="table-caption">表 2-15 测试范围、目标与目录归属</p>

| 范围 Marker | 物理归属 | 验证范围 |
|---|---|---|
| `unit` | `src/<module>/t/` | 纯算法、函数、类与最小行为；可使用受控替身 |
| `module` | `src/<module>/t/` | 单模块全部正式用例，真实模块边界，外部依赖按用例说明隔离 |
| `cross_module` | `tests/cross_module/` | 两个及以上正式模块真实协同，但未贯通规定最终出口 |
| `e2e` | `tests/e2e/` | 真实来源激励、正式完整链路和独立最终出口，无 Mock |
| 脚本测试 | `scripts/t/` | 工具脚本的行为、参数、异常和真实依赖 |

<p class="table-caption">表 2-16 测试 Marker 与追溯规范</p>

| 项目 | 规定 |
|---|---|
| 范围 | 每一可收集 pytest 节点恰好一个 `unit/module/cross_module/e2e` |
| 目标 | 每一可收集 pytest 节点恰好一个 `functional/performance/reliability` |
| 辅助属性 | 协议、真实环境、权限、故障注入和 Reload 等必要条件，不能替代范围与目标 |
| 目录归属 | 模块专属测试放自身 `t/`；全链路/跨模块只在顶层 `tests/` |
| 测试标识 | 为设计 UC、场景和实际 pytest nodeid 建立双向映射，参数化测试逐实例计数 |
| 执行证据 | SHA、配置/镜像摘要、实际命令、预期和观测、日志路径、PASS/FAIL/SKIP/NOT_RUN/BLOCKED |
| 容量与故障 | 性能先按真实工况建立能力基线；可靠性明确注入、观测窗口、恢复及资源/控制安全不变量 |

旧 `component/integration/system` 不作为正式范围 Marker；测试目录迁移前可保留既有可执行文件和结果，但不得把旧标识当作已符合新目标结构。

### 2.4.1 需求、业务用例与验收追溯

<p class="table-caption">表 2-17 各范围的设计依据与判据</p>

| 范围 | 设计依据 | 必须独立证明 |
|---|---|---|
| Unit | 详细算法、状态机和局部不变量 | 正常、边界与不合法输入 |
| Module | 原始需求 UR、完整用例 UC 和模块内部契约 | 每项正式 UC 主流程、拒绝、异常、边界、资源收敛及恢复 |
| Cross-module | 双方接口、调用身份、数据所有权和跨模块协调 | 真实生产模块间的因果关联及确认边界 |
| E2E | 全链路设计、实际现场接口与终端业务结果 | 真实 DG/G2/Collector/Sink/三出口及真实 DCEMS 控制回路，禁止替身 |

每项正式 UC 必须关联至少一项可观察模块测试及必要的跨模块或 E2E 证据；用例覆盖率、执行率和通过率分别报告。未运行或依赖阻断不计 PASS，不通过删减用例或放宽已经批准的指标解决实现缺口。模块测试允许使用按场景声明的替身，完整 E2E 严格采用 NO_MOCK_FULL_CHAIN。

<p class="table-caption">表 2-18 需求—用例—测试验收矩阵规范</p>

| 字段 | 要求 |
|---|---|
| UR、UC 与场景 | 有稳定编号，列出正常、异常、边界和恢复场景 |
| 契约依据 | 实际接口、字段、状态及相关技术章节 |
| 测试节点 | 实际 pytest nodeid 或明确标为待核验的候选 |
| 范围与目标 | 符合二维 Marker，且实际收集结果可复核 |
| 输入与环境 | 配置、真值、进程、设备、协议及必要授权 |
| 业务观察与断言 | 真实状态、数据、时间、拒绝与资源安全判据 |
| 结果与证据 | PASS/FAIL/SKIP/NOT_RUN/BLOCKED 分开记录，附运行身份及日志 |

追溯链为 **UR → UC/规定场景 → 适当范围的测试 → 实际结果及独立证据**。模块软件需求、用例视图及第 14 章测试与验收必须相互一致，测试实现不反向定义或降低需求。

# 3. 范围、版本与共同规则

Contracts 定义模块间唯一的 gRPC 与消息结构。全部 wind-hub 模块运行于容器，使用同一 OCI 构建工件；Configuration 独立启动，CLI 可以独立启动并管理其他业务容器。Configuration 是唯一持久配置源，业务 Service 只保存一份当前生效的运行配置。

所有 RPC 都必须满足：显式类型、字段含义与单位稳定，错误码可定位，超时/取消有明确语义，成功响应不隐瞒部分失败；时间统一使用 `google.protobuf.Timestamp`，持续时间使用 `google.protobuf.Duration` 或明确的毫秒字段；对象身份使用数据库中的稳定 ID，禁止用 Docker 容器 IP 代替。实际线程与运行控制通过 Common 状态观测，不以 gRPC 端口已绑定推断业务 READY。

## 3.1 角色与配置来源

<p class="table-caption">表 3-1 角色与配置来源</p>

| 角色 | Bootstrap | 配置权威 | Reload |
|---|---|---|---|
| Configuration | `deploy/configuration.yaml` | 当前 SQLite（结构版本 1.0.0） | 无 |
| CLI | `deploy/cli.yaml` | 自身 YAML + Configuration CRUD/查询 | 只向业务 Service 发起 |
| Collector、Sink、Storage、Commander、Gateway、Data Generator | `SERVICE_ID`、`CONFIGURATION_ENDPOINT` | `GetServiceRuntimeConfig` 一次读取的当前配置 | `ServiceConfigControl.ReloadConfig` |

`revision` 是 Configuration 当前写事务的全局修订，用于 CAS/诊断，**不是历史配置版本或模块配置是否变化的判断依据**；`config_hash` 是某一 Service 运行配置的规范化内容摘要，排除全局 revision、查询时间和无关 Service 数据，因此相同内容得相同摘要。当前 `pt_table` 以 `name` 为主键，不存在 `pt_table.version` 字段；历史数据解释以采集时设备配置/点映射的结构身份及 Storage 持久化映射为依据。SQLite Schema 版本仅用于数据库兼容校验。


## 3.2 当前 RPC Service 与方法数量校验

<p class="table-caption">表 3-2 现行 Protobuf 服务及数量（根据 main 的 proto 定义）</p>

| Proto | Service | RPC 数量 | 所属业务 |
|---|---|---:|---|
| `common.proto` | CommonService | 6 | 服务信息、状态、能力、指标、事件、诊断 |
| `service_config_control.proto` | ServiceConfigControl | 1 | 业务显式 Reload，Configuration 不注册 |
| `configuration.proto` | ConfigurationService | 10 | 当前配置查询/更新及 SQLite 管理 |
| `collector.proto` | CollectorService | 11 | 工业采集与任务查询/控制 |
| `sink_service.proto` | SinkService | 4 | Delivery 查询和启停 |
| `storage_service.proto` | StorageService | 9 | 宽表查询、导出、备份与阻塞分区 |
| `commander.proto` | CommanderService | 8 | 安全控制、结果查询与恢复 |
| `industrial_gateway.proto` | IndustrialGatewayService | 10 | 协议变量、所有权与仿真执行 |
| `data_generator.proto` | DataGeneratorService | 9 | 生成场景、变量注入与执行证据 |

通用服务六项是业务进程共享的能力，不将已移除的 `Get/Push/ApplyConfigSnapshot` 视为兼容 RPC。除 Configuration 外，业务模块还需实现独立的 ReloadConfig；各业务模块的服务端合计应按本表求和核实，不能简单把一个项目所有 Service 的方法叠加到单个进程。Proto 的消息字段、字段号、optional/oneof、枚举和错误语义仍以正式源文件为准。

# 4. Common Service：身份、状态和诊断

## 4.1 服务定义

```protobuf
service CommonService {
  rpc GetServiceInfo(Empty) returns (GetServiceInfoResponse);
  rpc GetServiceStatus(Empty) returns (GetServiceStatusResponse);
  rpc GetCapabilities(Empty) returns (GetCapabilitiesResponse);
  rpc GetMetrics(GetMetricsRequest) returns (GetMetricsResponse);
  rpc GetEvents(GetEventsRequest) returns (GetEventsResponse);
  rpc Diagnose(DiagnoseRequest) returns (DiagnoseResponse);
}
```

Common 不含配置修改、配置 Snapshot、业务 Reload 或 Docker 启停接口；所有角色均实现 Common 的适用诊断，Capabilities 必须如实反映自身业务接口能力。业务任务级指标由具体模块返回或附加其业务状态查询。

## 4.2 GetServiceInfo

沿用现行 common.proto 的 `GetServiceInfoResponse` 及字段号 1～5，只增加字段 6；每次进程冷启动生成新的 `runtime_instance_id`，同一进程 Reload 不改变。

```protobuf
message GetServiceInfoResponse {
  string service_id = 1;
  string process_role = 2;
  string software_version = 3;
  string contract_version = 4;
  google.protobuf.Timestamp started_at = 5;
  string runtime_instance_id = 6;
}
```

`service_id` 对业务模块来自 SERVICE_ID，对 Configuration 来自自身引导；`process_role` 来源于镜像入口；`software_version` 来源于镜像构建；`contract_version` 来源于编译时 Protobuf 契约。Info 不包含任务状态、配置全文、SQLite Schema 或容器网络 IP。

## 4.3 GetServiceStatus

```protobuf
enum RuntimeState {
  RUNTIME_STATE_UNSPECIFIED = 0;
  RUNTIME_STARTING = 1;
  RUNTIME_READY = 2;
  RUNTIME_DEGRADED = 3;
  RUNTIME_DISABLED = 4;
  RUNTIME_FAILED = 5;
  RUNTIME_STOPPING = 6;
}
message DependencyHealth {
  string name = 1;
  string health = 2;
  string detail = 3;
  google.protobuf.Timestamp observed_at = 4;
  string dependency_type = 5;
}
message GetServiceStatusResponse {
  string health = 1;
  repeated DependencyHealth dependencies = 2;
  google.protobuf.Timestamp observed_at = 3;
  reserved 4, 5;
  RuntimeState runtime_state = 6;
  uint64 config_revision = 7;
  string config_hash = 8;
  google.protobuf.Timestamp config_loaded_at = 9;
  ReloadResult last_reload_result = 10;
  string last_reload_message = 11;
}
```

原 `GetServiceStatusResponse` 的 1～3 号字段及 `DependencyHealth` 的 1～3 号字段**名称、线格式、类型均保持不变**；移除旧双修订字段时 `reserved 4, 5`，禁止复用。状态报告的 `config_revision/hash` 永远指**成功生效**的配置；禁用服务仍可保持 Common 入口，返回 RUNTIME_DISABLED。RUNTIME_READY 是业务及必需依赖真正就绪，Docker Running、grpc listening、Docker HEALTHY 均不能单独推定 READY；外部依赖只列本 Service 的**实际启用 Task** 使用者。Configuration 的 `last_reload_result` 为未执行默认值，不存在 Configuration Reload 接口。

## 4.4 指标、事件与错误

指标为模块及任务级业务数值，禁止引入第二套配置 revision 状态机；事件必须保留时间、来源、对象、结果和可定位原因，且不得输出凭据。调用约定：无配置 NOT_FOUND、无效输入 INVALID_ARGUMENT、冲突 ABORTED、不满足 Farm/类型约束 FAILED_PRECONDITION、不可用 UNAVAILABLE、超时 DEADLINE_EXCEEDED、大小超限 RESOURCE_EXHAUSTED、权限禁止 PERMISSION_DENIED。容器进程冷启动尚未完成 Common gRPC 初始化时，通过 Docker 状态与 stdout/stderr 报错，不允许伪造 ServiceStatus。


## 4.5 CommonService RPC 完整字段矩阵

<p class="table-caption">表 4-1 现行 CommonService RPC 输入输出</p>

| RPC | Request | Response | 传输 |
|---|---|---|---|
| `GetServiceInfo` | `Empty` | `GetServiceInfoResponse` | Unary |
| `GetServiceStatus` | `Empty` | `GetServiceStatusResponse` | Unary |
| `GetCapabilities` | `Empty` | `GetCapabilitiesResponse` | Unary |
| `GetMetrics` | `GetMetricsRequest` | `GetMetricsResponse` | Unary |
| `GetEvents` | `GetEventsRequest` | `GetEventsResponse` | Unary |
| `Diagnose` | `DiagnoseRequest` | `DiagnoseResponse` | Unary |

# 5. 独立业务配置控制 Service

## 5.1 ServiceConfigControl

```protobuf
service ServiceConfigControl {
  rpc ReloadConfig(ReloadConfigRequest) returns (ReloadConfigResponse);
}
message ReloadConfigRequest {
  string request_id = 1;
}
enum ReloadResult {
  RELOAD_RESULT_UNSPECIFIED = 0;
  RELOAD_APPLIED = 1;
  RELOAD_UNCHANGED = 2;
  RELOAD_FAILED = 3;
  RELOAD_RESTART_REQUIRED = 4;
}
message ReloadConfigResponse {
  ReloadResult result = 1;
  uint64 config_revision = 2;
  string config_hash = 3;
  string message = 4;
}
```

ReloadResult 枚举仅在 Common 的公共消息定义中声明一次，ServiceConfigControl 在其独立 gRPC 协议中引用该公共类型；不得由两份 Proto 重复定义同名枚举，也不允许产生 Common ↔ ConfigControl 的循环导入。

只有 Collector、Sink、Storage、Commander、Gateway、Data Generator 注册此 gRPC 服务。Configuration、CLI 均不提供。配置由 CLI 经 Configuration 更新源表后，另行显式调用目标业务 Service Reload；数据库备份、恢复不会触发 Reload，且无配置变更广播或自动周期对账。

## 5.2 Reload 原子性

同一 Service 串行化处理 Reload；重新取得当前完整配置、校验身份/设备/Farm/Task/协议关联、比较规范化 `config_hash`。同 hash 为 UNCHANGED，不以 revision 变化作为重建资源依据。可安全热切换时准备新资源并一次性切换，随后释放旧资源，返回 APPLIED；任何校验或资源准备失败保持旧资源与旧生效摘要，返回 FAILED；不可热切换的端口、进程级消费者身份等返回 RESTART_REQUIRED，绝不自动重启容器。返回的 `config_revision/hash` 始终是最后生效值（RESTART_REQUIRED 时仍为旧值）。Reload 期间尚未生效的配置不能被 Status 观测为生效。


# 6. Configuration：当前运行配置查询

## 6.1 ConfigurationService

```protobuf
service ConfigurationService {
  rpc GetServiceRuntimeConfig(GetServiceRuntimeConfigRequest) returns (ServiceRuntimeConfigResponse);
  rpc GetResource(GetResourceRequest) returns (ResourceResponse);
  rpc ListResources(ListResourcesRequest) returns (ListResourcesResponse);
  rpc GetSourceResource(GetSourceResourceRequest) returns (SourceResourceResponse);
  rpc ListSourceResources(ListSourceResourcesRequest) returns (ListSourceResourcesResponse);
  rpc UpdateResources(UpdateResourcesRequest) returns (UpdateResourcesResponse);
  rpc GetDatabaseInfo(Empty) returns (DatabaseInfo);
  rpc CheckDatabase(Empty) returns (DatabaseCheckResult);
  rpc ExportDatabase(Empty) returns (stream DatabaseChunk);
  rpc RestoreDatabase(stream DatabaseChunk) returns (DatabaseRestoreResult);
}
```

`GetServiceRuntimeConfig` 是唯一业务冷启动/Reload 配置入口。Configuration 的 Source/View 查询、UpdateResources、ExportDatabase、RestoreDatabase 只接受 `WIND_HUB_CONFIGURATION_ADMIN_TOKEN` 对应的管理员 Bearer 令牌；未授权返回 UNAUTHENTICATED。业务 GetServiceRuntimeConfig 和健康查询无需管理员令牌。Configuration 使用同一 SQLite 只读事务查出与目标 Service 完整关联的 Service、Farm、Task、设备/点表、Broker/Sink 目标、Storage Farm 关联和必要协议扩展，返回固定的一次一致快照。不同业务类型有各自显式结构，不允许以任意 SQL 或未经类型限定的 JSON 文本替代。

## 6.2 运行配置 DTO

```protobuf
enum ServiceType {
  SERVICE_TYPE_UNSPECIFIED = 0;
  SERVICE_COLLECTOR = 1;
  SERVICE_SINK = 2;
  SERVICE_STORAGE = 3;
  SERVICE_COMMANDER = 4;
  SERVICE_GATEWAY = 5;
  SERVICE_DATA_GENERATOR = 6;
}
message GetServiceRuntimeConfigRequest {
  ServiceType service_type = 1;
  string service_id = 2;
}
message ServiceRuntimeConfigResponse {
  uint64 revision = 1;
  string config_hash = 2;
  ServiceType service_type = 3;
  string service_id = 4;
  oneof config {
    CollectorRuntimeConfig collector = 10;
    SinkRuntimeConfig sink = 11;
    StorageRuntimeConfig storage = 12;
    CommanderRuntimeConfig commander = 13;
    GatewayRuntimeConfig gateway = 14;
    DataGeneratorRuntimeConfig data_generator = 15;
  }
}
```

上述六种 RuntimeConfig 消息是**类型名契约**，各自拥有 Service 基础字段、Farm（Storage 为 repeated FarmBinding）、Task 列表、关联设备/点表、必要协议资源；具体字段必须由所在业务模块设计按 `serv_*`、`task_*`、`inst_*`、`pt_*` 的结构明确提供。不得同时返回互相不一致的多份完整配置。只在与该 Service 有关的字段变化时 `config_hash` 才变化；全局 revision 更新不影响无关 Service 的配置摘要。

## 6.3 View 查询与规范化资源写入

`GetResource/ListResources` 必须通过 `ViewType` 枚举与受控过滤、稳定排序、分页访问当前业务 View；一个 Service 主视图一 Service 一行。`UpdateResources` 使用明确 ResourceType 和 CREATE/UPDATE/DELETE/SET_ENABLED 类型化操作，支持 `expected_revision` CAS、`request_id` 幂等；一个请求内的变更要么全事务提交并返回新 revision，要么完全回滚。不允许任意 SQL、任意数据库表名或直接写 View；禁止通过通用 CRUD 覆盖 Configuration 自身 YAML 引导。引用必须满足同 Farm、类型/协议、目标 Sink/Task 和 PointTable 的约束。

## 6.4 数据库信息、完整性与文件传输

`DatabaseInfo` 包含当前 `schema_version=1.0.0`、配置 revision、DB 可用性与必要检查信息；`CheckDatabase` 显式检查 SQLite integrity_check、foreign_key_check、必需结构和版本唯一性。ExportDatabase 使用 SQLite Backup API 生成一致性数据库文件，响应有界分片与大小、SHA-256；RestoreDatabase 传完整文件及校验信息，验证通过后隔离替换 SQLite、重新打开连接，失败保证原库可继续使用。文件内容经流式传输，不返回仅在 Configuration 容器内有效的绝对路径。恢复不触发任何其他 Service Reload，也不重新引入多版本 Configuration Repository。

## 6.5 当前配置和 CRUD 的完整消息结构

运行配置主结构已由 ServiceRuntimeConfigResponse 的六个 oneof 分支区分。公共子结构、Task/Device/PointTable/Target 和数据库文件传输字段如下；各项均以实际 SQLite 字段和业务类型为准。

```protobuf
enum ResourceType {
  RESOURCE_TYPE_UNSPECIFIED = 0;
  RESOURCE_INST_BROKER = 1;
  RESOURCE_INST_DEV_EXT_ADS = 2;
  RESOURCE_INST_DEV_EXT_IEC104 = 3;
  RESOURCE_INST_DEV_EXT_MODBUS = 4;
  RESOURCE_INST_DEVICE = 5;
  RESOURCE_INST_SINK = 6;
  RESOURCE_INST_SINK_EXT_GATEWAY = 7;
  RESOURCE_INST_SINK_EXT_KAFKA = 8;
  RESOURCE_INST_SINK_EXT_MODBUS = 9;
  RESOURCE_INST_SINK_EXT_REDIS = 10;
  RESOURCE_META_CONFIG_REVISION = 11;
  RESOURCE_META_DATATYPE = 12;
  RESOURCE_META_DB_VERSION = 13;
  RESOURCE_META_IEC104_COT = 14;
  RESOURCE_META_IEC104_TYPE = 15;
  RESOURCE_META_PROTOCOL = 16;
  RESOURCE_META_PROTOCOL_DATATYPE = 17;
  RESOURCE_META_QUANTITY = 18;
  RESOURCE_META_UNIT = 19;
  RESOURCE_DEV_FARM = 20;
  RESOURCE_DEV_GROUP = 21;
  RESOURCE_DEV_MODEL = 22;
  RESOURCE_PT_BUSINESS_POINT = 23;
  RESOURCE_PT_GROUP = 24;
  RESOURCE_PT_MEMBER = 25;
  RESOURCE_PT_POINT = 26;
  RESOURCE_PT_POINT_EXT_ADS = 27;
  RESOURCE_PT_POINT_EXT_IEC104 = 28;
  RESOURCE_PT_POINT_EXT_MODBUS = 29;
  RESOURCE_PT_POINT_GROUP = 30;
  RESOURCE_PT_SET = 31;
  RESOURCE_PT_TABLE = 32;
  RESOURCE_SERV_COLLECTOR = 33;
  RESOURCE_SERV_COMMANDER = 34;
  RESOURCE_SERV_CONFIGURATION = 35;
  RESOURCE_SERV_DATA_GENERATOR = 36;
  RESOURCE_SERV_GATEWAY = 37;
  RESOURCE_SERV_SINK = 38;
  RESOURCE_SERV_STORAGE = 39;
  RESOURCE_SERV_STORAGE_FARM = 40;
  RESOURCE_TASK_COLLECTOR = 41;
  RESOURCE_TASK_COMMANDER = 42;
  RESOURCE_TASK_DATA_GENERATOR = 43;
  RESOURCE_TASK_DELIVERY = 44;
  RESOURCE_TASK_GATEWAY = 45;
}

message ScalarField {
  string column = 1;
  windhub.common.v1.ScalarValue value = 2;
}
message ResourceKey {
  ResourceType type = 1;
  repeated ScalarField key_fields = 2;
}
message ResourceRecord {
  ResourceType type = 1;
  repeated ScalarField fields = 2;
}
message GetSourceResourceRequest { ResourceKey key = 1; }
message SourceResourceResponse { ResourceRecord resource = 1; uint64 revision = 2; }
message ListSourceResourcesRequest {
  ResourceType type = 1;
  repeated FieldPredicate filters = 2;
  uint32 page_size = 3;
  string page_token = 4;
}
message ListSourceResourcesResponse {
  repeated ResourceRecord resources = 1;
  string next_page_token = 2;
  uint64 revision = 3;
}
enum ViewType {
  VIEW_TYPE_UNSPECIFIED = 0;
  VIEW_DEV_FARM = 1;
  VIEW_INST_DEVICE = 2;
  VIEW_INST_SINK = 3;
  VIEW_PT_TABLE = 4;
  VIEW_SERV_COLLECTOR = 5;
  VIEW_SERV_COMMANDER = 6;
  VIEW_SERV_CONFIGURATION = 7;
  VIEW_SERV_DATA_GENERATOR = 8;
  VIEW_SERV_GATEWAY = 9;
  VIEW_SERV_SINK = 10;
  VIEW_SERV_STORAGE_FARM = 11;
  VIEW_SERV_STORAGE = 12;
  VIEW_TASK_COLLECTOR = 13;
  VIEW_TASK_COMMANDER = 14;
  VIEW_TASK_DATA_GENERATOR = 15;
  VIEW_TASK_DELIVERY = 16;
  VIEW_TASK_GATEWAY = 17;
}
message ViewKey {
  ViewType view = 1;
  repeated ScalarField key_fields = 2;
}
message ViewRecord {
  ViewType view = 1;
  repeated ScalarField fields = 2;
}
message GetResourceRequest { ViewKey key = 1; }
message ResourceResponse { ViewRecord resource = 1; uint64 revision = 2; }
message FieldPredicate { string field_name = 1; windhub.common.v1.ScalarValue equal_to = 2; }
message ListResourcesRequest {
  ViewType view = 1;
  repeated FieldPredicate filters = 2;
  uint32 page_size = 3;
  string page_token = 4;
}
message ListResourcesResponse {
  repeated ViewRecord resources = 1;
  string next_page_token = 2;
  uint64 revision = 3;
}
enum MutationAction {
  MUTATION_ACTION_UNSPECIFIED = 0;
  MUTATION_CREATE = 1;
  MUTATION_UPDATE = 2;
  MUTATION_DELETE = 3;
  MUTATION_SET_ENABLED = 4;
}
message ResourceMutation {
  MutationAction action = 1;
  ResourceKey key = 2;
  ResourceRecord record = 3;
}
message UpdateResourcesRequest {
  string request_id = 1;
  uint64 expected_revision = 2;
  repeated ResourceMutation mutations = 3;
}
message MutationResult { ResourceKey key = 1; string result = 2; }
message UpdateResourcesResponse {
  uint64 revision = 1;
  repeated MutationResult results = 2;
}

message RuntimeFarm { string farm_id = 1; bool enabled = 2; }
message RuntimeServiceBase {
  string service_id = 1;
  string hostname = 2;
  string bind_host = 3;
  uint32 port = 4;
  bool enabled = 5;
  string farm_id = 6;
}
message RuntimeDevice {
  string device_id = 1;
  string farm_id = 2;
  string group = 3;
  string model_id = 4;
  string protocol = 5;
  string ip = 6;
  uint32 port = 7;
  bool enabled = 8;
}
message RuntimePoint {
  string point_name = 1;
  string point_set_id = 2;
  string business_point_name = 3;
  string protocol = 4;
  string raw_dtype = 5;
  string dtype = 6;
  string raw_unit = 7;
  string business_unit = 8;
  double scale = 9;
  double offset = 10;
  repeated string point_groups = 11;
  repeated ScalarField protocol_address_fields = 12;
}
message RuntimePointTable {
  string table_name = 1;
  string protocol = 2;
  repeated RuntimePoint points = 3;
}
message RuntimeBroker {
  string id = 1;
  string hostname = 2;
  uint32 port = 3;
  bool enabled = 4;
}
message RuntimeSinkTarget {
  string id = 1;
  string target_type = 2;
  string hostname = 3;
  string ip = 4;
  uint32 port = 5;
  bool enabled = 6;
  repeated ScalarField target_parameters = 7;
}
message RuntimeCollectorTask {
  string id = 1;
  string collector_id = 2;
  string device_group = 3;
  string point_group = 4;
  uint32 interval_ms = 5;
  bool enabled = 6;
  bool effective_enabled = 7;
}
message RuntimeDeliveryTask {
  string id = 1;
  string sink_service_id = 2;
  string collector_id = 3;
  string sink_id = 4;
  string device_group = 5;
  string point_group = 6;
  string data_level = 7;
  string delivery_mode = 8;
  bool enabled = 9;
  bool effective_enabled = 10;
  repeated ScalarField delivery_parameters = 11;
}
message RuntimeGatewayTask {
  string id = 1;
  string gateway_id = 2;
  string device_id = 3;
  string listen_host = 4;
  uint32 listen_port = 5;
  bool enabled = 6;
  bool effective_enabled = 7;
  repeated ScalarField control_parameters = 8;
}
message RuntimeCommanderTask {
  string id = 1;
  string commander_id = 2;
  string device_id = 3;
  string gateway_task_id = 4;
  bool enabled = 5;
  bool effective_enabled = 6;
}
message RuntimeGeneratorTask {
  string id = 1;
  string generator_id = 2;
  string scenario_json = 3;
  string model_parameters_json = 4;
  bool enabled = 5;
  bool effective_enabled = 6;
}
message CollectorRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  RuntimeBroker broker = 4;
  repeated RuntimeCollectorTask tasks = 5;
  repeated RuntimeDevice devices = 6;
  repeated RuntimePointTable point_tables = 7;
}
message SinkRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  RuntimeBroker broker = 4;
  repeated RuntimeDeliveryTask deliveries = 5;
  repeated RuntimeSinkTarget targets = 6;
  repeated RuntimePointTable point_tables = 7;
}
message StorageRuntimeConfig {
  RuntimeServiceBase service = 1;
  repeated RuntimeFarm farms = 2;
  ResourceRecord service_parameters = 3;
  RuntimeSinkTarget kafka = 4;
}
message CommanderRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeCommanderTask tasks = 4;
  repeated RuntimeGatewayTask gateway_tasks = 5;
  repeated RuntimeDevice devices = 6;
  repeated RuntimePointTable point_tables = 7;
}
message GatewayRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeGatewayTask tasks = 4;
  repeated RuntimeDevice devices = 5;
  repeated RuntimePointTable point_tables = 6;
}
message DataGeneratorRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeGeneratorTask tasks = 4;
  repeated RuntimeDevice devices = 5;
  repeated RuntimePointTable point_tables = 6;
}

message DatabaseInfo {
  string schema_version = 1;
  uint64 config_revision = 2;
  uint64 database_size_bytes = 3;
  bool ready = 4;
}
message DatabaseCheckResult {
  bool integrity_ok = 1;
  bool foreign_keys_ok = 2;
  bool schema_complete = 3;
  string schema_version = 4;
  repeated string errors = 5;
}
message DatabaseFileHeader {
  uint64 total_size_bytes = 1;
  string sha256_hex = 2;
  string schema_version = 3;
}
message DatabaseChunk {
  oneof content {
    DatabaseFileHeader header = 1;
    bytes data = 2;
  }
}
message DatabaseRestoreResult {
  bool restored = 1;
  string schema_version = 2;
  string message = 3;
}
```

ResourceType 明确枚举当前 45 张规范化源表，只用于受控 CRUD；ViewType 单独枚举现有 17 个只读 View，用于 GetResource/ListResources；GetSourceResource/ListSourceResources 是 UR-03 的类型化源表只读入口，面向受控配置管理，不向业务模块提供裸 SQL。二者不能混用，不允许通过字符串拼接 SQL 访问其它表；ResourceKey.key_fields 的组成必须匹配该表物理主键，例如 dev_group 的 (farm_id, group)、pt_point 的 (name, set_id)、serv_storage_farm 的 (storage_id, farm_id)。ScalarField 的列名只能来自对应资源的允许字段集合、ScalarValue 必须与 SQLite 声明类型相容；Create/Update/Delete/SetEnabled 的可写字段和引用关系由 Configuration 原子验证。meta_db_version、meta_config_revision、serv_configuration 和受保护元数据不向普通 CLI CRUD 暴露写权限。

ViewRecord 只承载指定只读 View 的投影字段，无法用于写入；ResourceRecord 用于精确表示某一张规范化源表的受控写入字段；业务模块必须使用上述六种独立 RuntimeConfig 类型，而不是以 ResourceRecord 列表作为唯一运行配置。各分支中的 service_parameters 与对应 serv_* 行一一对应，包含该表全部必要参数（例如 Storage 的 Kafka/TDengine/批量写入参数和 Sink 的背压/重试/DLQ 参数）；实际字段名称、值类型、可空性和 CHECK/FK 以 Configuration 数据模型第 15 章的物理 DDL 为约束。同一字段在业务 RuntimeConfig 与 service_parameters 同时出现时，值必须相同。

RuntimePointTable 以 table_name 标识当前点表，不包含不存在的 pt_table.version。采样时的配置结构身份和 Storage 持久化映射应由消息线格式或 Storage 元数据显式记录，不能从数据库 Schema 版本 1.0.0 反推出历史点表。RuntimeGeneratorTask 的两个 JSON 字段仅表示 pt/task 表中已经结构验证的场景与模型对象；整个 RuntimeConfig 不能退化为一段任意 JSON。

## 6.6 数据库文件和分页的传输不变量

ExportDatabase 的首个 DatabaseChunk 必须是 header，后续为连续 data 分片；header 中声明的 total_size_bytes、SHA-256 与实际输出字节一致。RestoreDatabase 采用同样的首 header 和数据顺序，要求总大小与哈希匹配、结构版本唯一 1.0.0、SQLite integrity/FK/Schema 全部合格，才能安全替换当前数据库。任何中断都不能返回 restored=true。数据库恢复**不**向业务模块发起 Reload。列表分页以稳定键排序，page_token 绑定 ViewType 和过滤条件，重复/无效 Token 必须拒绝，超限拒绝而不是返回部分伪成功。


## 6.7 ConfigurationService RPC 完整字段矩阵

<p class="table-caption">表 6-1 现行 ConfigurationService RPC 输入输出</p>

| RPC | Request | Response | 传输 |
|---|---|---|---|
| `GetServiceRuntimeConfig` | `GetServiceRuntimeConfigRequest` | `ServiceRuntimeConfigResponse` | Unary |
| `GetResource` | `GetResourceRequest` | `ResourceResponse` | Unary |
| `ListResources` | `ListResourcesRequest` | `ListResourcesResponse` | Unary |
| `GetSourceResource` | `GetSourceResourceRequest` | `SourceResourceResponse` | Unary |
| `ListSourceResources` | `ListSourceResourcesRequest` | `ListSourceResourcesResponse` | Unary |
| `UpdateResources` | `UpdateResourcesRequest` | `UpdateResourcesResponse` | Unary |
| `GetDatabaseInfo` | `windhub.common.v1.Empty` | `DatabaseInfo` | Unary |
| `CheckDatabase` | `windhub.common.v1.Empty` | `DatabaseCheckResult` | Unary |
| `ExportDatabase` | `windhub.common.v1.Empty` | `DatabaseChunk` | 服务端流 |
| `RestoreDatabase` | `DatabaseChunk` | `DatabaseRestoreResult` | 客户端流 |

# 7. Collector 数据契约

Collector 从当前配置解析设备、PointTable、采样周期和 NATS Broker。Realtime 通过 NATS Core，Reliable 通过 JetStream，样本身份、源时间、质量与设备点标识在协议与业务等级转换间保持可追踪。Collector 的独立采集/RPC 接口不承担配置发布职责；新 Task 生效由业务 Reload 控制，禁用 Farm 不应追溯删除已确认消息。RAW/PROTOCOL/BUSINESS 含义由正式样本结构和 Storage 契约一致表达。


## 7.1 SampleBatch v4 结构与约束

<p class="table-caption">表 7-1 NATS SampleBatch v4 批次字段</p>

| 字段 | 类型与现行约束 |
|---|---|
| `schema_version` | 必填整数 4 |
| `batch_id` | 非空批次标识；可靠重投应保持身份稳定 |
| `mode` | `realtime` 或 `reliable` |
| `wind_farm_id`、`collector_id`、`task_id` | 非空来源身份，不得含不安全 Subject 字符 |
| `device_type`、`device_id` | 非空设备类型与设备身份 |
| `point_table_id` | `pt_` 加 64 位小写十六进制语义摘要；不是历史 YAML 文件名 |
| `device_config_id` | `dev_` 加 64 位小写十六进制语义摘要；绑定设备及点表含义 |
| `sample_time`、`publish_time` | 带时区的采样和发布时间，解码归一至 UTC |
| `samples` | 非空 `SampleItem` 列表，受单批样本数/字节数限制 |

<p class="table-caption">表 7-2 SampleItem 字段、质量与存在性</p>

| 字段 | 类型与现行约束 |
|---|---|
| `point_id`、`sample_id` | 非空源点和样本身份 |
| `value` | `float/int/bool/str/null`；拒绝非有限浮点 |
| `quality` | `not_collected/good/bad/uncertain` 字符串 |
| `sample_time` | 必填带时区的样本时间 |
| `source_time`、`receive_time` | 可选真实时间，不可伪造 |
| `max_staleness_ms` | 可选正整数；Realtime/Reliable 的附加约束由正式编码器校验 |
| `raw_payload_hex` | 可选真实协议原始载荷，小写偶数位 hex，长度 1～2048 字节 |
| 空采样语义 | `not_collected` 必须 `value=null` 且无 RAW 字节；不能以 0 替代缺值 |

字段类型及额外校验以 `src/contracts/sample_batch.py` 的严格 Pydantic 模型和 NATS 实际编码契约为准。

## 7.2 CollectorService RPC 完整字段矩阵

<p class="table-caption">表 7-3 现行 CollectorService RPC 输入输出</p>

| RPC | Request | Response | 传输 |
|---|---|---|---|
| `ListDevices` | `ListDevicesRequest` | `ListDevicesResponse` | Unary |
| `GetDevice` | `DeviceQuery` | `GetDeviceResponse` | Unary |
| `ListPoints` | `ListPointsRequest` | `ListPointsResponse` | Unary |
| `GetPoint` | `PointQuery` | `GetPointResponse` | Unary |
| `ReadPoints` | `ReadPointsRequest` | `ReadPointsResponse` | Unary |
| `ListTasks` | `ListTasksRequest` | `ListTasksResponse` | Unary |
| `GetTask` | `windhub.common.v1.ObjectId` | `GetTaskResponse` | Unary |
| `StartTask` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` | Unary |
| `StopTask` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` | Unary |
| `GetPublishingStatus` | `GetPublishingStatusRequest` | `GetPublishingStatusResponse` | Unary |
| `InterrogateDevice` | `InterrogateDeviceRequest` | `InterrogateDeviceResponse` | Unary |

# 8. Sink 数据契约

Sink 的 `task_delivery` 来源于配置数据库，与 Collector 源、Sink Service、`inst_sink` 目标绑定。Realtime 输出 Redis 和 Gateway1 工业协议目标，Reliable 输出 Kafka，实际启用模式由 Task/TargetType 决定。ACK/DLQ、重投、背压、去重、过期及错误分类沿实际业务传输协议执行；Kafka ACK 只说明 Broker 受理，不等于 TDengine 持久化。禁止把 Modbus TCP Server 当成可以主动写入另一台 Modbus Server 的 Client。


## 8.1 Kafka v3 设备级历史记录

<p class="table-caption">表 8-1 Kafka 设备记录字段与交付含义</p>

| 字段 | 业务语义和边界 |
|---|---|
| `schema_version` | 历史设备记录 Schema 3，与 NATS SampleBatch v4 独立 |
| `wind_farm_id` | 当前有效场站身份 |
| `device_config_id`、`device_id` | 可追溯的设备结构身份与设备实例 |
| `data_level` | 显式 `raw/protocol/business`，禁止隐式 BUSINESS |
| `sample_time` | 具有 UTC 时区和微秒精度边界的设备采样时间 |
| `points` | 本等级完整点集合；逐点保留实际标量或 NULL 及质量 |
| `quality` 规则 | 0 NOT_COLLECTED、1 GOOD、2 BAD、3 UNCERTAIN；NULL 不自动等于质量 BAD |

RAW 仅来自真实协议字节，PROTOCOL 为协议解码后标量，BUSINESS 为依据可信的点表与业务点映射解释的业务值；Kafka Broker 的 ACK 不等于 TDengine 已持久化。正式历史设备记录生成器和 Sink 校验器必须共同满足该表。

## 8.2 SinkService RPC 完整字段矩阵

<p class="table-caption">表 8-2 现行 SinkService RPC 输入输出</p>

| RPC | Request | Response | 传输 |
|---|---|---|---|
| `ListDeliveries` | `ListDeliveriesRequest` | `ListDeliveriesResponse` | Unary |
| `GetDelivery` | `windhub.common.v1.ObjectId` | `GetDeliveryResponse` | Unary |
| `StartDelivery` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` | Unary |
| `StopDelivery` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` | Unary |

# 9. Storage 数据契约

Storage 由 `serv_storage_farm` 关联多个 Farm，不增加 `task_storage`。从 Kafka 消费并写 TDengine 宽表；使用明确的 RecordKind/Quality/采集时点映射结构身份、设备身份及写入时间；可靠 ACK 只能在对应持久化和错误处理结果确定后进行。保持外部正式查询/聚合/导出、分页、质量过滤及数值精度约束。数据库 Schema 版本 `1.0.0` 与 Storage 的历史设备映射身份无关。


## 9.1 Storage 专用 RPC 及责任边界

<p class="table-caption">表 9-1 Storage 九项专用 RPC</p>

| RPC | 请求与结果语义 |
|---|---|
| `QuerySamples` | `StorageFilter`、分页；返回分组的宽表列描述和时间行 |
| `QueryAggregates` | 过滤、聚合类型与窗口；返回有类型的统计与质量计数 |
| `CreateExport` | 按过滤条件创建异步导出任务 |
| `CreateBackup` | 创建指定场站的备份任务 |
| `GetExportTask`、`GetBackupTask` | 通过任务 ID 查询导出/备份任务状态 |
| `GetStorageStats` | 查询确认、积压、持久行数和分区状态 |
| `ListBlockedPartitions` | 分页查询异常阻断的 Kafka 分区 |
| `RetryBlockedPartition` | 仅在预期阻断 Offset 一致时受控重试，不允许跳 Offset |

## 9.2 Storage 查询模型与字段编号

<p class="table-caption">表 9-2 宽表查询核心消息（编号以 Proto 为准）</p>

| 消息 | 关键字段及顺序 |
|---|---|
| `StorageFilter` | wind_farm_id=1、device_type=2、device_ids=3、point_table_id=4、data_level=5、point_ids=6、start_time=7、end_time=8、qualities=9、schema_fingerprint=10 |
| `StorageValue` | oneof：value_i64=1、value_u64=2、value_f64=3、value_bool=4、value_text=5、payload_bytes=6；未设置表示 NULL |
| `StorageColumn` | point_id=1、business_point_id=2、unit=3、data_type=4、physical_name=5 |
| `StorageWideRow` | sample_time=1、values=2、quality=3 |
| `StorageGroup` | wind_farm_id=1、device_id=2、device_type=3、point_table_id=4、data_level=5、schema_fingerprint=6、columns=7、rows=8 |
| `QuerySamplesRequest` | filter=1、page_size=2、page_token=3 |
| `QuerySamplesResponse` | groups=1、next_page_token=2、complete=3 |
| `QueryAggregatesRequest` | filter=1、aggregation=2、window_ms=3、page_size=4、page_token=5 |
| `StorageAggregate` | window_start=1、window_end=2、wind_farm_id=3、device_id=4、point_table_id=5、data_level=6、schema_fingerprint=7、column=8、good_count=9、missing_count=10、valid_count=11、result=12 |

<p class="table-caption">表 9-3 Storage 任务、进度与指标消息</p>

| 消息 | 关键字段及字段编号 |
|---|---|
| `StorageTask` | artifact_path=10、integrity_verified=11；还包含 task_id、state、size、sha256 等 |
| `PartitionProgress` | blocked_offset=7（optional）、assignment_epoch=8；其余包括 topic、partition、offset、lag 与 block_reason |
| `GetStorageStatsResponse` | persisted_rows_total=9、confirmed_records_total=10、buffer_rows=11、buffer_bytes=12、replay_in_progress=13 |
| `ListBlockedPartitionsResponse` | items=1、next_page_token=2、complete=3 |

`src/contracts/storage_service.proto` 是最终字段号和 RPC 定义的唯一权威，文档不能定义额外兼容字段。

# 10. Commander、Gateway 和 Data Generator 控制契约

`task_commander.gateway_task_id` 外键关联 `task_gateway.id`，必须与 Commander 和受控设备属于同一 Farm。Commander 负责命令合法性、Fencing/租约、审计、幂等、队列状态和最终裁决；Gateway 负责配置的协议 Server 监听、工业变量空间与受控执行通道；工业协议 Client 调用由 Core 驱动和业务模块负责；Data Generator 负责模型 INPUT 实际应用、物理步进和反馈。协议受理 `accepted` 或 `effective_step` 不构成 APPLIED 证据，请求级执行状态与实际模型反馈必须可独立查询。Gateway1 到 DCEMS 的协议映射和控制回路需按实际 Task/工业网络确认；不能用测试客户端伪装真实 DCEMS Server。Data Generator 场景标识为 `task_data_generator.id`，无需第二套场景配置身份。


## 10.1 CommanderService RPC 完整字段矩阵

<p class="table-caption">表 10-1 现行 CommanderService RPC 输入输出</p>

| RPC | Request | Response | 传输 |
|---|---|---|---|
| `RecoverDeviceControl` | `RecoverDeviceControlRequest` | `RecoverDeviceControlResponse` | Unary |
| `ListDevices` | `ListDevicesRequest` | `ListDevicesResponse` | Unary |
| `GetDevice` | `windhub.common.v1.ObjectId` | `GetDeviceResponse` | Unary |
| `ListPoints` | `ListPointsRequest` | `ListPointsResponse` | Unary |
| `SubmitCommand` | `SubmitCommandRequest` | `SubmitCommandResponse` | Unary |
| `SubmitCommands` | `SubmitCommandsRequest` | `SubmitCommandsResponse` | Unary |
| `GetCommandResult` | `GetCommandResultRequest` | `GetCommandResultResponse` | Unary |
| `GetRequestResult` | `GetRequestResultRequest` | `GetRequestResultResponse` | Unary |


## 10.2 IndustrialGatewayService RPC 完整字段矩阵

<p class="table-caption">表 10-2 现行 IndustrialGatewayService RPC 输入输出</p>

| RPC | Request | Response | 传输 |
|---|---|---|---|
| `ListGateways` | `ListGatewaysRequest` | `ListGatewaysResponse` | Unary |
| `GetGateway` | `windhub.common.v1.ObjectId` | `GetGatewayResponse` | Unary |
| `StartGateway` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` | Unary |
| `StopGateway` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` | Unary |
| `ListVariables` | `ListVariablesRequest` | `ListVariablesResponse` | Unary |
| `ReadVariables` | `ReadVariablesRequest` | `ReadVariablesResponse` | Unary |
| `UpdateVariables` | `UpdateVariablesRequest` | `UpdateVariablesResponse` | Unary |
| `ClaimTargets` | `ClaimTargetsRequest` | `ClaimTargetsResponse` | Unary |
| `ExecuteSimulationCommand` | `SimulationCommandRequest` | `SimulationCommandResponse` | Unary |
| `GetSimulationExecutionResult` | `SimulationExecutionQuery` | `SimulationCommandResponse` | Unary |


## 10.3 DataGeneratorService RPC 完整字段矩阵

<p class="table-caption">表 10-3 现行 DataGeneratorService RPC 输入输出</p>

| RPC | Request | Response | 传输 |
|---|---|---|---|
| `ListDevices` | `ListDevicesRequest` | `ListDevicesResponse` | Unary |
| `GetDevice` | `windhub.common.v1.ObjectId` | `GetDeviceResponse` | Unary |
| `ListScenarios` | `ListScenariosRequest` | `ListScenariosResponse` | Unary |
| `GetGeneration` | `windhub.common.v1.ObjectId` | `GetGenerationResponse` | Unary |
| `StartGeneration` | `StartGenerationRequest` | `StartGenerationResponse` | Unary |
| `StopGeneration` | `StopGenerationRequest` | `StopGenerationResponse` | Unary |
| `ListVariables` | `ListVariablesRequest` | `ListVariablesResponse` | Unary |
| `UpdateVariables` | `UpdateVariablesRequest` | `UpdateVariablesResponse` | Unary |
| `GetInputExecution` | `GetInputExecutionRequest` | `GetInputExecutionResponse` | Unary |

# 11. 配置、运行和工业控制状态的独立边界

配置在 Configuration 提交成功，只表示期望数据持久化；业务 Reload 成功才是生效；Docker 容器 Running 只表示进程存在；Common READY 表示业务依赖实际就绪；Command APPLIED 表示真实执行完成。各字段必须在 UI/CLI、RPC 与日志中分别表达，不允许用统一“success”折叠这五个不同事实。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant CLI
  participant C as Configuration
  participant S as Business Service
  participant D as Docker
  CLI->>C: UpdateResources (expected_revision)
  C-->>CLI: transaction committed, revision
  CLI->>S: ServiceConfigControl.ReloadConfig
  S->>C: GetServiceRuntimeConfig
  C-->>S: current hash + typed runtime
  S-->>CLI: APPLIED / UNCHANGED / FAILED / RESTART_REQUIRED
  CLI->>S: Common.GetServiceStatus
  S-->>CLI: actual health + applied hash
  D-->>CLI: separate container state
```

<p class="figure-caption">图 11-1 配置提交、生效结果与进程状态的独立观察</p>


# 12. 兼容性、接口判据与安全

更新 Protobuf 应确保正式字段号、枚举值和对外 RPC 唯一，禁止复用已删除的字段号 4、5；所有现存业务调用按同一结构识别错误，不能保留同名不同语义的配置接口。服务间不使用 mTLS 的旧配置版本机制，网络安全依赖于容器网络隔离和业务控制的安全校验；如果现场要求额外身份认证，须有明确独立安全设计，不能在本契约中假设既有口令/证书仍然有效。

契约验证覆盖：一次查询的一致性、同 hash UNCHANGED、失败保留原有效配置、不可热换 RESTART_REQUIRED、Info 身份稳定、Status 实际就绪、跨 Farm 拒绝、数据等级和质量对齐、Sink 可靠 ACK、Storage 真实持久化、Commander 控制请求级最终结果、数据库恢复不 Reload。


# 13. 测试与验收

本表是正式测试覆盖分母的设计来源。每项至少有一个有效、可观察的测试映射；测试分类和环境约束依照总体设计第 9 章。不得由既有测试反向定义业务需求；性能与可靠性先实测建立负载、持续时间和能力基线；不强制预置未经实测验证的资源/时延阈值，安全不变量仍强制执行。

<p class="table-caption">表 13-1 业务用例及测试用例追溯与验收条件</p>

| 设计 UC | 关联 TC | 需求行为 | 前置/输入 | 执行事件 | 拒绝/异常分支 | 可观察验收谓词 | 环境前置 | 范围/目标 | 现有 pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| CTR-UC-001 | CTR-TC-001-01 | Proto/生成物一致性 | 冻结源与生成文件 | 重生成 Protobuf Python 文件，与冻结 Proto 按字段号/服务名逐项比对 | 任何字段号复用、生成物漂移或接口缺失都必须 FAIL | 生成源码与正式 Proto 的字段号、枚举、RPC 完全一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-002 | CTR-TC-002-01 | DTO 序列化 | 边界/非法输入 | 编码再解码边界标量、时间戳、质量枚举和无效 oneof | 未知类型、溢出、缺失必填身份拒绝，不隐式更改精度 | 原始值与解码值在契约允许范围内完全等价 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-003 | CTR-TC-003-01 | Common 查询 | 运行态/故障态 | 在 READY、DEGRADED、STOPPED 运行状态查询 Common | 服务依赖失联不能仍报告 READY | RPC 返回状态与依赖真实观测一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-004 | CTR-TC-004-01 | 配置获取 | 引用及类型 | 在同一配置 revision 下发 GetServiceRuntimeConfig 并并发改写源表 | 不得返回跨事务混合的 Service/Task/PointTable | 关联引用闭合且 config_hash 可稳定重算 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-005 | CTR-TC-005-01 | 命令结果 | ACK/执行结果 | 提交控制并分别获取 ACK、执行终局和独立物理回读 | 仅有 ACK 不得显示物理成功，超时不能被当成功 | 请求、命令、执行、物理反馈状态区分明确 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-006 | CTR-TC-006-01 | Reload 契约 | 服务配置修订与四类结果 | 发起 ReloadConfig 并检查 revision/hash 与状态 | 拒绝不存在服务与非法 revision，不产生部分生效 | 响应结果、持久配置和运行态一致 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-007 | CTR-TC-007-01 | UpdateResources CAS 与幂等 | 同资源版本、重复 request_id、过期 expected_revision | 提交更新和重复提交 | 过期修改必须冲突拒绝，重复同请求无重复写 | revision 只按有效写入推进 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-008 | CTR-TC-008-01 | 数据库备份/恢复流契约 | header、SHA-256、分块数据和破损文件；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 上传/下载完整或截断流；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 摘要错误或中断不得标 restored=true | 完整文件可验证，坏文件不替换活动数据库；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`reliability` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-009 | CTR-TC-009-01 | 管理员 Bearer 权限契约 | 合法/缺失/错误 token | 调用管理员 CRUD/备份 API | 拒绝未授权，业务只读身份不能升级权限 | gRPC 状态及持久数据无未授权变更 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-010 | CTR-TC-010-01 | 分页 token 校验 | 合法分页、伪造/过期 token | 跨页查询与篡改 token | 非法 token 必须明确拒绝 | 无遗漏、无重复与权限穿透 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |

说明：这里定义正式设计用例与唯一 TC 身份；nodeid 一栏列为**未验证缺口**，不能把 ID 存在视为测试实现通过。每条 TC 需补独立正向/拒绝分支断言，收集成功后再绑定准确参数化 nodeid。

