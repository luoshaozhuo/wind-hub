<h1 class="title">Configuration Service 软件设计</h1>

<p class="subtitle">v2_0 · 20261205 · 20261127 实现契约与验收状态校核</p>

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
- 3. 软件需求
  - 3.1. 职责与分类需求
  - 3.2. UR-01 公共服务与健康管理
  - 3.3. UR-02 当前业务配置查询
  - 3.4. UR-03 配置源表原子维护
  - 3.5. UR-04 SQLite 数据库管理
  - 3.6. 全局约束与安全规则
- 4. 用例视图
  - 4.1. 细化设计用例与验收契约
- 5. 逻辑视图
  - 5.1. 逻辑组件与职责
  - 5.2. Configuration 当前配置数据流
- 6. 进程视图
  - 6.2. 数据库恢复与业务生效边界
- 7. 开发视图
- 8. 物理视图（部署视图）
- 9. 外部接口与 Contracts 实现要求
  - 9.1. Common（UR-01）
  - 9.2. 业务运行配置查询（UR-02）
  - 9.3. 配置表维护（UR-03）
  - 9.4. 数据库管理（UR-04）
- 10. SQLite 管理与查询实现
- 11. 启动、恢复与生效边界
- 12. 外部适配与集成
- 13. 安全与可观测性
- 14. 测试与验收
  - 14.2. 需求—用例—测试与验收追溯
- 15. SQLite 数据模型与约束
  - 15.1. 模型范围与单一权威
  - 15.2. 总体 ER 图
  - 15.3. inst_：实例与通信资源
  - 15.4. meta_：元数据、单位与数据库版本
  - 15.5. dev_：Farm、Group 与型号
  - 15.6. pt_：点集、点表与业务点
  - 15.7. serv_：服务与多 Farm
  - 15.8. task_：任务与跨模块引用
  - 15.9. Views：业务查询投影
  - 15.10. 约束与索引
  - 15.11. inst_：源表详细结构及完整 DDL（10）
  - 15.12. meta_：源表详细结构及完整 DDL（9）
  - 15.13. dev_：源表详细结构及完整 DDL（3）
  - 15.14. pt_：源表详细结构及完整 DDL（10）
  - 15.15. serv_：源表详细结构及完整 DDL（8）
  - 15.16. task_：源表详细结构及完整 DDL（5）
  - 15.17. Views：完整 View 查询定义（17）
  - 15.18. Trigger：完整约束定义（56）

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
| 《符号体系.md》（v1_1） | 数学公式、标量、矢量、矩阵、张量、时间导数等 | 同一物理或数学量必须保持符号和对象层级一致，不得因编码便利擅自换符号；统计标量可新增本文件局部符号，但须显式定义、不与既有符号冲突 |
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

# 3. 软件需求

## 3.1 职责与分类需求

Configuration Service 是结构化 SQLite 配置数据的唯一持久权威，**独立于 CLI 启动、停止和重启**。自身以独立 YAML 引导：检查 SQLite 文件及 `meta_db_version` 的唯一版本记录 `1.0.0`，完成完整性校验、必要的初始建库与自身参数同步，进入 READY 后服务其他模块。其生命周期不得受 CLI 控制。CLI 仅以 gRPC 访问已运行的 Configuration。

<p class="table-caption">表 3-1 职责与分类需求</p>

| ID | 功能需求 | 输入 | 输出与判定 |
|---|---|---|---|
| UR-01 | Common 公共服务管理 | Common 查询与诊断请求 | 健康、指标、诊断、生命周期状态；不得误报 READY |
| UR-02 | 业务 View 配置查询 | 资源类型、Service 身份、过滤和分页 | 当前一致的结构化配置和关联数据；一次 `GetServiceRuntimeConfig` 返回启动所需数据 |
| UR-03 | SQLite 表 CRUD | 受约束的资源操作、并发修订、幂等标识 | 原子更新源表、FK 与跨 Farm 校验、提交修订；不修改 View |
| UR-04 | SQLite 数据库管理 | 启动、版本校验、完整性检查、备份文件导出、恢复文件导入 | 当前数据库可用性；一致性备份；恢复成功或原库继续有效 |

本服务不提供配置历史版本查询、文件发布、Candidate、Deployment、Bundle、激活/回滚、自动广播、自动对账、配置查询缓存或 Configuration Reload。保留数据库结构版本 `1.0.0`、当前配置修订 `revision`、PointTable 业务版本；

## 3.2 UR-01 公共服务与健康管理

### 3.2.1 基本信息与触发方式

<p class="table-caption">表 3-2 UR-01 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方及目标 | 调用者、Configuration 主进程 |
| 触发方式 | 进程启动、Common RPC 查询与诊断 |
| 输入 | 服务身份、依赖、诊断范围及窗口 |
| 业务输出及反馈 | Info、Status、Capabilities、Metrics、Events、Diagnose 实际结果 |

### 3.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["检查独立 Bootstrap"] --> B["检查 SQLite 和当前服务状态"]
 B --> C{"验证与执行可确认?"}
 C -->|是| D["返回可信状态"]
 C -->|否| X["拒绝或报告真实异常；不伪造成功"]
```

<p class="figure-caption">图 3-1 UR-01 公共服务与健康管理业务流程</p>

### 3.2.3 业务规则

健康只按真实 DB 及 gRPC 能力判定；不得因进程存在而宣称 READY。无配置变更广播或本服务 Reload。

### 3.2.4 关键约束

未获数据库检查结果、权限不足、依赖中断时返回真实降级或错误；查询不得写业务配置。

## 3.3 UR-02 当前业务配置查询

### 3.3.1 基本信息与触发方式

<p class="table-caption">表 3-3 UR-02 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方及目标 | 业务模块或 CLI、Configuration 查询服务 |
| 触发方式 | 业务服务冷启动、CLI 资源查询 |
| 输入 | Service 身份、View 类型、过滤及分页 |
| 业务输出及反馈 | 同一 SQLite 快照中的当前 Service/Task/Instance/PointTable、revision、config_hash |

### 3.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["校验身份和权限"] --> B["开启一致性只读事务并组装关联资源"]
 B --> C{"验证与执行可确认?"}
 C -->|是| D["返回完整结构化配置"]
 C -->|否| X["拒绝或报告真实异常；不伪造成功"]
```

<p class="figure-caption">图 3-2 UR-02 当前业务配置查询业务流程</p>

### 3.3.3 业务规则

GetServiceRuntimeConfig 一次读取完整有效配置闭包；只读 View 不开放任意 SQL；所有关联来自同一事务，hash 由确定性内容生成。

### 3.3.4 关键约束

无权、无记录、跨 Farm 引用或部分结构不合法时拒绝整份闭包；不缓存过时配置。

## 3.4 UR-03 配置源表原子维护

### 3.4.1 基本信息与触发方式

<p class="table-caption">表 3-4 UR-03 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方及目标 | CLI 管理员、Configuration 单 Writer |
| 触发方式 | CLI 管理员显式提交 UpdateResources |
| 输入 | 受控 Create/Update/Delete/SetEnabled、expected_revision |
| 业务输出及反馈 | 全部原子提交后的新 revision 或冲突/校验错误 |

### 3.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["鉴权和 ResourceType 白名单校验"] --> B["事务内校验 FK、Farm 及 CAS 并写源表"]
 B --> C{"验证与执行可确认?"}
 C -->|是| D["提交 revision 或全量回滚"]
 C -->|否| X["拒绝或报告真实异常；不伪造成功"]
```

<p class="figure-caption">图 3-3 UR-03 配置源表原子维护业务流程</p>

### 3.4.3 业务规则

只能写批准的源表和字段；不得写 View、伪造对象、跨 Farm 非法关联或通过源表写入隐式启动业务模块。

### 3.4.4 关键约束

并发修订冲突、违反约束或中途失败必须回滚全部变更；变更后不自动广播、Reload 或切换执行端。

## 3.5 UR-04 SQLite 数据库管理

### 3.5.1 基本信息与触发方式

<p class="table-caption">表 3-5 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方及目标 | 运维 CLI、Configuration 数据库管理 |
| 触发方式 | 独立服务启动、管理员请求数据库信息/检查/导出/恢复 |
| 输入 | 当前数据库文件、Schema 版本、导入文件、大小与 SHA-256 |
| 业务输出及反馈 | 数据库完整性结果、一致性导出或安全恢复结果 |

### 3.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["校验版本与 SQLite 完整性"] --> B["备份 API 导出或隔离验证导入库"]
 B --> C{"验证与执行可确认?"}
 C -->|是| D["安全提交/拒绝并返回结果"]
 C -->|否| X["拒绝或报告真实异常；不伪造成功"]
```

<p class="figure-caption">图 3-4 UR-04 SQLite 数据库管理业务流程</p>

### 3.5.3 业务规则

当前 Schema 版本应唯一且合法；导出使用 SQLite Backup API；恢复先校验文件、外键、结构、必需实体，再隔离切换和重开连接。

### 3.5.4 关键约束

无有效当前库不得 READY；恢复失败仍保留可用旧库；成功恢复不触发其他业务服务 Reload。

## 3.6 全局约束与安全规则

1. **启动**：数据库不存在时创建当前 Schema，版本表写入恰好一行 `1.0.0`；已有库必须严格检查版本、表和外键、基本完整性；不支持版本、缺失版本、多行版本、损坏数据库不得 READY。Configuration 自身配置文件与数据库的 `serv_configuration` 同步采用事务。
2. **查询**：源表只读 View 由 Configuration 内部访问。Service 主 View 一行对应一个 Service；Task、设备、点表等一对多关系在明细 View 查询后组装。单次响应所有数据来自同一个 SQLite 读事务，无部分成功。
3. **维护**：CRUD 只能操作白名单中的实体及字段；禁止暴露任意 SQL 和直接修改 View。跨 Farm 引用、Task 执行 Service 和设备、Gateway 控制目标必须同 Farm；数据冲突整笔事务拒绝。写入后变更唯一当前配置修订号，客户端可传 `expected_revision`。
4. **启停**：`dev_farm.enabled`、单 Farm `serv_*.enabled`、`task_*.enabled` 均为持久期望状态，不代表运行成功。Service 生效许可为 Farm 与 Service；Task 再与 Task enabled 合取。Storage 跨 Farm 关联只约束新增生产数据；不可中断旧可靠消息确认或删除历史数据。
5. **备份**：通过 SQLite Backup API 获取写入时刻一致的独立数据库文件；导出文件及大小与 SHA-256，不维护备份任务状态仓库。不得在 WAL 模式下仅用文件裸复制代替一致性备份。
6. **恢复**：上传 SQLite 文件，先在隔离路径校验结构、`1.0.0`、`integrity_check`、`foreign_key_check` 与所需实体；暂停读写，安全替换并重新打开连接；失败保留或恢复原库，不留下半替换状态。**不通知任何业务 Service，不执行 Reload**。
7. **缓存**：Configuration 不建立应用层配置查询缓存。SQLite 页缓存由引擎自行管理，不提供额外 Reload。运行中的其他业务 Service 仍保留自己已生效的内存配置，只有 CLI 显式调用它们的 Reload 才更新。
8. **权限与资源**：GetServiceRuntimeConfig、GetDatabaseInfo、CheckDatabase 供业务运行配置/健康查询；GetSourceResource、ListSourceResources、GetResource、ListResources、UpdateResources、ExportDatabase、RestoreDatabase 均为管理接口，必须携带独立 Configuration 管理员 Bearer Token（环境变量 `WIND_HUB_CONFIGURATION_ADMIN_TOKEN`，不少于 32 个可打印 ASCII 字符）。服务启动时缺失或无效则拒绝启动；缺失、重复或错误 Authorization 返回 UNAUTHENTICATED，不执行读写、导出或恢复。CLI 才持有该令牌，业务服务不得持有。管理 gRPC 只在可信受控 Bridge 网络暴露，不映射公网；RPC 大小、并发、分页、超时与文件校验仍保持显式边界。


# 4. 用例视图

<p class="table-caption">表 4-1 Configuration 业务用例与异常场景</p>

| 用例 | 参与方 | 对应 UR | 成功结果 | 失败处理 |
|---|---|---|---|---|
| 启动 Configuration | Docker/运维 | UR-01、UR-04 | 版本兼容且 DB 可用，Common READY | NOT_READY/启动失败 |
| 查询自身完整配置 | 业务 Service | UR-02 | 当前 Service、Farm、Task、Instance、PointTable 一致 | NOT_FOUND/FAILED_PRECONDITION |
| 维护 Farm/Service/Task | CLI | UR-03 | 单事务提交并返回新修订 | CONFLICT/INVALID_ARGUMENT，原库不变 |
| 数据库备份 | CLI/运维 | UR-04 | 导出经一致性校验的 SQLite 文件 | I/O 错误，无不完整交付 |
| 数据库恢复 | CLI/运维 | UR-04 | 原子替换并重新开放新数据库访问 | 旧 DB 仍可用或明确不可用 |
| 查询运行健康 | CLI/监控 | UR-01 | 返回真实 gRPC/SQLite 健康和指标 | 诊断失败来源 |

## 4.1 细化设计用例与验收契约

本节业务用例是正式测试分母来源，不以当前已有测试文件决定覆盖范围。每个用例必须建立至少一条可执行且可观察的测试用例映射；正常、异常、边界及必要重启分支按总体设计第 9 章的二维范围/目标分类。性能/可靠性首先确定可复现实测工况与安全不变量；能力测量有效可报告 MEASURED，只有已有正式目标时才评价 TARGET_PASS/FAIL。

<p class="table-caption">表 4-2 业务用例及测试用例追溯与验收条件</p>

| UC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| CFG-UC-001 | CFG-TC-001-01 | SQLite Seed 与 Schema | 发行 seed、FK 与 View | 从发行 Seed 创建数据库，检查 schema/version/FK/View | 缺失种子、错误版本或悬空引用不得 READY | 所有表和 View 可查询、FK check 与 checksum 正确 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CFG-UC-002 | CFG-TC-002-01 | 资源 CRUD 与修订冲突 | 合法修改、过期 revision | 调用 CRUD/CAS，模拟过期 revision、坏资源和并发写 | 非法批次必须整事务回滚，CAS 冲突明确报告 | 数据库 revision 单调推进且结果可复查 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CFG-UC-003 | CFG-TC-003-01 | 服务运行配置组装 | Farm/Service/Task | 并发改写 Farm/Task、读取结构化 Runtime DTO | 不能返回跨不同事务混合的 Task/PointTable | 配置引用闭合，重复读取相同 revision 具有相同 hash | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CFG-UC-004 | CFG-TC-004-01 | 管理员鉴权 | 无令牌、错令牌、合法令牌 | 以无 token、错误 token、管理员 token 调用写 RPC | 业务只读 token 不允许更新或恢复数据库 | 返回码和 SQLite 前后内容证明无越权写 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CFG-UC-005 | CFG-TC-005-01 | 备份恢复 | 文件校验、schema 不兼容；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 导出 SQLite、损坏备份后尝试恢复，再恢复合法文件；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 坏 SHA/版本/中断不得替换活动数据库 | 读回完整性、事务、原 DB 保留和不自动 Reload；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`reliability` | 待真实收集与断言核验 |
| CFG-UC-006 | CFG-TC-006-01 | 冷启动与配置断连 | 不可达/损坏配置 | 在配置服务不可达、Seed 缺失场景分别冷启动 | Configuration 不可 READY 时不得声称配置有效 | Common 状态与独立 SQLite 检查一致 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CFG-UC-007 | CFG-TC-007-01 | 仅 Common 服务边界 | Service Discovery/Reload 业务方法请求 | 枚举已注册 RPC 并请求非法业务方法 | 不得注册或执行业务 Reload | 只暴露设计允许的 Common/Config 接口；复核执行事件对应的实际状态和数据 | 隔离环境、固定 DTO；真实外部依赖按测试需要声明 | `module`/`functional` | 待真实收集与断言核验 |
| CFG-UC-008 | CFG-TC-008-01 | 恢复不主动通知业务 | 有效备份与事件接收端 | Restore 后检查 Configuration 自身通知、配置修订和 RPC 响应 | 不得自动派发 Reload 或发布业务生效通知 | 恢复后数据库可查询；本进程没有业务 Reload 调度/推送事件；与业务服务的实际生效隔离另由 XMOD-UC-002 测试 | 独立 Configuration、SQLite 与可观测事件端点 | `module`/`functional` | 待真实收集与断言核验 |
| CFG-UC-009 | CFG-TC-009-01 | 管理读取及数据库导出鉴权 | 管理令牌缺失/错误/有效、业务只读令牌 | 分别调用 GetDatabaseInfo、CheckDatabase（按管理鉴权契约判断）、ExportDatabase 和受保护的管理资源读取 API | 管理专属读取与 ExportDatabase 在无管理员授权时必须拒绝并且导出零数据；GetDatabaseInfo/CheckDatabase 若按现行接口定义属于业务可访问健康查询，则只验证其规定的 Bearer 身份边界，不得擅自提高为管理员权限；业务 RuntimeConfig 只读按独立身份契约允许 | gRPC 错误码、导出流零数据、审计记录与实际 SQLite 不变；验证管理权限与业务只读权限隔离 | Configuration 独立环境、Bearer 身份配置和隔离数据库 | `module`/`functional` | MISSING；需收集并核验具体实现 |

测试项在收集与审查完整断言前计为**尚未映射**，不能以文件名相似证明覆盖。针对性能项记录实际负载、时窗、吞吐、P95/P99、积压、资源与恢复曲线，能力测量有效与目标达标分别裁决。


业务用例既允许由多个单元断言证明内部算法，也必须有模块级实际行为证据。涉及两模块或完整源至终点的验证应分别由跨模块和全链路测试矩阵独立承担，不得用内部 Mock 取代工业真实读回。


# 5. 逻辑视图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  MAN["CLI（仅管理）"] --> API["Configuration gRPC"]
  BIZ["业务模块（只读）"] --> API
  API --> VAL["输入校验与权限"]
  VAL --> R["View 查询和结果组装"]
  VAL --> W["源表 CRUD 事务"]
  VAL --> M["数据库文件管理"]
  R --> DB[("SQLite")]
  W --> DB
  M --> DB
```

<p class="figure-caption">图 5-1 Configuration 唯一配置权威及边界</p>

查询使用读事务，CRUD 使用写事务。数据库结构版本 `meta_db_version` 与配置数据修订 `meta_config_revision` 是两个不同概念。视图不保存副本或维护缓存。


## 5.1 逻辑组件与职责

<p class="table-caption">表 5-1 Configuration 模块组件及数据所有权</p>

| 组件 | 职责 | 持久化及异常边界 |
|---|---|---|
| Bootstrap / Service Host | 独立 YAML 引导、SQLite Schema 检查、gRPC 生命周期 | 无合法数据库不得 READY |
| RuntimeConfig Query | 当前 Service/Farm/Task/Device/PointTable 类型化装配 | 单 SQLite 读事务、revision/hash 一致 |
| Source Resource Repository | 受白名单约束的源表查询、维护、事务及 CAS | 禁止写只读 View、跨 Farm 非法引用 |
| Database Manager | SQLite Backup API 导出、完整性检查和隔离恢复 | 不接受裸复制 WAL、不隐式 Reload |
| Common / Authentication | 身份、状态、诊断和管理员 Bearer 校验 | 管理操作拒绝无效令牌；日志脱敏 |


## 5.2 Configuration 当前配置数据流

```mermaid
flowchart LR
    CLI["CLI 管理客户端"] -->|"UpdateResources / View 查询"| CFG["Configuration Service"]
    CFG -->|"事务、版本与外键检查"| DB[("SQLite 当前配置库")]
    SRV["业务 Service"] -->|"GetServiceRuntimeConfig"| CFG
    CLI -->|"显式 ReloadConfig"| SRV
```

配置持久化与业务生效是两个独立事务，数据库提交不隐式触发业务模块 Reload。


# 6. 进程视图

单 Configuration 进程内由 gRPC Server、SQLite 连接管理与必要备份/恢复 I/O 构成；不创建 NATS 配置广播任务、定时配置轮询任务、发布 Worker 或多版本快照任务。读写锁只覆盖文件替换等必要的恢复临界区，写入必须经 SQLite 事务串行化。备份期间允许正常读取及 SQLite 支持的一致性并发写入；恢复期间拒绝新访问并安全排空/关闭旧连接。


## 6.2 数据库恢复与业务生效边界

```mermaid
flowchart TD
    A["接收数据库文件"] --> B{"大小、哈希、Schema、FK 与完整性校验通过？"}
    B -->|否| X["拒绝，保留原库"]
    B -->|是| C["隔离新库并暂停数据库访问"]
    C --> D["安全替换并重开连接"]
    D --> E{"可验证？"}
    E -->|否| F["恢复原库并报告失败"]
    E -->|是| G["返回成功，不自动通知业务模块"]
```


# 7. 开发视图

实现模块只需要：启动 YAML 引导、数据库 Schema/Repository、受控 CRUD 服务、View 查询/配置组装、gRPC Adapter、备份恢复和 Common 健康监测。删除旧 Candidate/Publish/Deployment/Bundle/Version 相关代码和测试，不保留空兼容接口。PointTable 的业务版本作为数据字段保留。


# 8. 物理视图（部署视图）

Configuration 是独立 Docker/Compose Project 的服务，**不由 CLI 启动、停止、升级或 Reload**。使用与其他 wind-hub 模块同一 OCI 镜像，但启动入口 `serve configuration`，仅挂载自身独立 YAML 和 SQLite 单写者持久卷，不挂载业务配置快照。gRPC 管理接口经 windhub bridge 的服务 DNS 地址暴露给 CLI 和业务容器；不要求 NATS、Kafka、Redis、TDengine READY。

运维负责共享 bridge 网络与必要卷准备、单独的配置服务 Compose `up -d`，确认 SQLite `meta_db_version.version=1.0.0` 且 Common READY；然后才允许其他业务容器冷启动。CLI `deploy up --all` 永远不包含 Configuration，业务部署 `down` 不能删除其容器/卷。Configuration 与 CLI 独立 YAML 是全系统仅有的独立模块引导文件，业务服务只有 SERVICE_ID/CONFIGURATION_ENDPOINT。


# 9. 外部接口与 Contracts 实现要求

## 9.1 Common（UR-01）

Configuration 作为公共 gRPC 服务，按 Contracts 设计 v2_0 实现 `CommonService.GetServiceInfo`、`GetServiceStatus`、`GetCapabilities`、`GetMetrics`、`GetEvents`、`Diagnose`。GetServiceInfo 的静态身份与构建字段是 service_id、process_role=configuration、software_version、contract_version、started_at、runtime_instance_id；GetServiceStatus 报告 SQLite 数据库可用性、真实 RuntimeState、依赖状态和观测时间。

Configuration **不注册** `ServiceConfigControl.ReloadConfig`，自身没有多份运行配置快照或应用层 View 查询缓存。其 Common status 中业务 Reload 相关字段保持 NONE/空值，不承诺配置同步或自动应用结果。

## 9.2 业务运行配置查询（UR-02）

`GetServiceRuntimeConfig(service_type,service_id)` 一次返回规范化结构化 Service、Farm、Task、Instance、PointTable 和必须的运行依赖对象，附当前全局 `revision`、通过确定性序列化计算的 `config_hash`。同一请求的所有 View/明细必须在同一 SQLite 读事务中读取，主 View 一 Service 一行；无查询缓存、无历史配置版本选择。GetResource/ListResources 只读取 ViewType 指定的当前业务 View；GetSourceResource/ListSourceResources 受 ResourceType 限定用于配置维护，不支持任意 SQL。

## 9.3 配置表维护（UR-03）

`UpdateResources` 在单个 SQLite 写事务中执行受约束的 Create/Update/Delete/SetEnabled；支持 `expected_revision` CAS，失败全事务回滚，返回提交后 revision。Farm、Service、Task enabled 只代表期望业务状态，Configuration 既不主动 Reload 模块，也不订阅配置 NATS、定时对账或远程启动业务进程。Configuration 自身 YAML 与 `serv_configuration` 同步只能由自身独立启动流程维护，CLI 不得通过普通 CRUD 改写自身运行引导信息。

<p class="table-caption">表 9-1 Configuration 业务接口与校验、返回语义</p>

| 操作 | 输入校验与业务限制 | 成功输出和失败边界 |
|---|---|---|
| `GetServiceRuntimeConfig` | service_type/service_id，场站、Task 及引用闭合 | 单修订的类型化配置/hash；非法引用拒绝 |
| `GetResource/ListResources` | 只读 ViewType、过滤及分页 | 当前 View 数据；不能直接修改 View |
| `GetSourceResource/ListSourceResources` | 受限 ResourceType、权限和标识 | 规范化源表数据，受管理员鉴权 |
| `UpdateResources` | 字段白名单、FK、Farm、expected_revision | 全事务原子写与新 revision；冲突全回滚 |
| `GetDatabaseInfo/CheckDatabase` | 当前版本及 SQLite 完整性 | 结构版本、完整性与外键检查状态 |
| `ExportDatabase` | 管理鉴权、资源/大小控制 | SQLite Backup API 一致性文件和校验 |
| `RestoreDatabase` | 管理鉴权、长度/哈希、Schema、FK、完整性 | 原子恢复或保留旧库；不触发业务 Reload |


## 9.4 数据库管理（UR-04）

`GetDatabaseInfo` 返回数据库当前结构版本 `1.0.0` 与检查状态；`CheckDatabase` 检查结构、完整性与外键；`ExportDatabase` 通过 SQLite Backup API 获取一致性单文件导出；`RestoreDatabase` 接收经大小/哈希验证的 SQLite 文件，在隔离位置验证版本、完整性、外键、必需实体，再安全停止当前 DB 访问、替换并重开连接。失败必须保留或恢复原库。恢复**不**调用或隐式调度任何业务 Service Reload，不提供 Configuration Reload 或历史数据库版本列表。

正式 Proto 的字段、错误码、Streaming 文件分片、并发和大小上限以 Contracts 目标设计为准；当前生产 Proto 未同步时不得声称接口已经实现。


# 10. SQLite 管理与查询实现

数据库直接保存当前配置；使用 `meta_db_version(version='1.0.0')` 标示当前 Schema 版本，`meta_config_revision` 保存当前写事务修订。第 15 章为唯一数据模型定义，本章不再复制 YAML Repository、版本目录、Deployment、Candidate 或 Bundle 表模型。配置导出结果是结构化数据而非 YAML 文件。查询由规范化源表和只读 View 组成；主 View 一 Service 一行；Task/设备/测点采用独立明细 View。


# 11. 启动、恢复与生效边界

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  actor O as 运维
  participant D as Docker/Compose
  participant C as Configuration
  participant DB as SQLite
  participant CLI
  participant B as 业务 Service
  O->>D: 独立启动 Configuration
  D->>C: serve configuration + 自身 YAML
  C->>DB: 校验/初始化唯一版本 1.0.0、完整性
  DB-->>C: 当前库有效
  C-->>O: Common READY
  O->>CLI: 独立 CLI 容器
  CLI->>D: 创建所选业务容器或 --all
  D->>B: role + SERVICE_ID + CONFIGURATION_ENDPOINT
  B->>C: GetServiceRuntimeConfig
  C-->>B: 当前配置、revision、config_hash
  B-->>CLI: Info/Status
  CLI->>C: UpdateResources
  C-->>CLI: 事务提交
  CLI->>B: 业务 Reload
  B->>C: GetServiceRuntimeConfig
  B-->>CLI: APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED
```

<p class="figure-caption">图 11-1 独立 Configuration、业务冷启动及显式 Reload</p>

Configuration 不管理 Docker；CLI 无权控制其容器生命周期。业务模块冷启动依赖 Configuration READY，运行中 Configuration 断联仍保留其生效内存配置。SQLite 恢复时 Configuration 重新打开 DB，不等同于业务 Reload。恢复完成后，CLI 可由运维另行显式选择业务 Service Reload，禁止隐式联动。

数据库结构版本 `1.0.0` 只为 SQLite 结构兼容检查；当前全局修订仅用于 CAS/诊断。业务配置的 `config_hash` 根据本次响应内容决定，Revision 改变不必然使某业务模块配置发生变化。


# 12. 外部适配与集成

业务 Service 的冷启动顺序：Configuration READY → 各业务 Service gRPC 获取配置 → 根据启用的 Task 初始化 NATS/Kafka/Redis/TDengine/设备等运行依赖。CLI 可以独立启动，但**不控制 Configuration 容器生命周期**；CLI 管理其他业务容器及其显式 Reload。运行期业务依赖由有效 Task 确定，不要求所有中间件都处于 READY。Command/Delivery/Storage 可靠业务状态不可因配置调整而丢弃。


# 13. 安全与可观测性

写入白名单与资源级权限、输入大小与速率限制、跨 Farm 引用拒绝、事务冲突、恢复文件校验与原子替换应输出可定位错误。监测 SQLite 打开状态、版本校验、事务读写、配置查询失败率、备份恢复结果和服务健康，不能把 gRPC 端口已监听当作数据库 READY。


# 14. 测试与验收

<p class="table-caption">表 14-1 Configuration 测试与验收门禁</p>

| 门禁 | 验收要点 |
|---|---|
| DB_VERSION | 固定一行 1.0.0；版本不匹配、缺失或多行拒绝 READY |
| QUERY | 每业务 Service 返回完整当前配置；View 主表不重复；同一事务数据一致 |
| CRUD | 原子提交、冲突回滚、Farm 越界引用拒绝、无任意 SQL |
| BACKUP | 写入期间备份可独立打开且 integrity_check=ok |
| RESTORE | 错误文件不能破坏原库；正确文件恢复但不触发业务 Reload |
| BOOT | Configuration 不经 CLI 独立启动；其他业务进程配置缺失不 READY |
| CONFIG_LIFECYCLE | 不保留本地业务配置仓库、历史查询或自动通知 |



<p class="table-caption">表 14-2 Configuration 功能、可靠性与安全验收矩阵</p>

| 测试类别 | 关键工况 | 独立证据与失败判定 |
|---|---|---|
| 初始化及 Schema | 空库、正确 Seed、错误版本、缺表 | 正确建表/校验；损坏库不 READY |
| 事务与隔离 | CRUD 并发、CAS 冲突、跨 Farm 外键 | 全成功或全回滚，无跨修订混合 |
| 权限 | 缺失、错误、合法管理员 Bearer | 越权管理读写/导出/恢复必须拒绝 |
| 服务运行配置 | 多 Farm、Service、Task、PointTable | 一次事务完整 DTO 与确定性 hash |
| 备份恢复 | WAL 写入期间、坏文件、恢复中故障 | 一致性备份、文件校验、原库保留或新库有效 |
| 运行生效 | 修改后未 Reload、显式 Reload、Config 断联 | DB 修订不自动替换业务有效内存配置 |
| 静态契约 | Configuration Proto、Common、源表/View DDL | RPC、字段、约束、索引及调用方一致 |


## 14.2 需求—用例—测试与验收追溯

<p class="table-caption">表 14-3 需求—用例—测试与验收追溯</p>

| UR | 关键用例 | 验收对象 | 拒绝条件 |
|---|---|---|---|
| UR-01 | CFG-UC-006、CFG-UC-007 | 数据库版本、真实 READY、Common 只读身份 | 坏库启动、状态伪报、注册不支持的 Reload |
| UR-02 | CFG-UC-003 | 单读事务完整 DTO、Farm/Service/Task 引用闭合 | 跨事务拼接、返回混合修订 |
| UR-03 | CFG-UC-002、CFG-UC-004、CFG-UC-009 | 原子 CRUD、CAS、管理员 Bearer 鉴权 | 部分提交、越权读取或更新 |
| UR-04 | CFG-UC-001、CFG-UC-005、CFG-UC-008 | SQLite 备份恢复、版本校验、数据完整性 | 部分替换、坏文件生效、隐式业务 Reload |

所有测试应记录实际运行 SHA、配置 Seed、真实数据库前后状态、请求响应和独立执行结果。NOT_RUN、BLOCKED、BLOCKED_VENDOR 与 FAIL 不得统计为 PASS。


# 15. SQLite 数据模型与约束

## 15.1 模型范围与单一权威

本章以随项目交付的 `deploy/windhub_configuration.sqlite3` 实物为准：**45 张源表、17 个只读 View、56 个 Trigger**。下文按 `inst_`、`meta_`、`dev_`、`pt_`、`serv_`、`task_`、Views/Triggers 分主题展开；表与 View 的完整 SQLite DDL 均随本章保留，避免只有概念模型而缺可核对的物理约束。当前软件目标由 Configuration 独立容器独占 SQLite 写入。

### 标准 SQLite 与测试、生产配置的复用

`deploy/windhub_configuration.sqlite3` 是全仓唯一发行标准 Seed，部署、模块集成与完整 E2E 均以它为基础，不按测试用例分裂业务配置文件。运行实例首次初始化时复制标准 Seed 到独立持久路径，后续 CRUD 只修改该实例运行库，不能覆盖仓库 Seed；测试使用与生产隔离的运行库副本。不同实际 Farm、Device Model、Device Instance 可以按需加入标准库，不允许用测试级别或用例编号复制完整 `meta_*`、`pt_*`、`serv_*`、`task_*` 配置。

`meta_*`、`pt_*` 为可共享基础字典和点表，`dev_*` 和 `inst_*` 按实际型号、场站、设备身份组织，`serv_*` 与 `task_*` 优先维持一套标准全链路 Service/Task 拓扑。测试之间只改变明确的工况（源设备集合、频率、故障注入、时间窗口等）和必要隔离参数，不为每个测试生成新的 Service ID、Configuration 文件、生产级网络地址或独立 Schema。Fixture 的临时修改不得回写标准库或生产实例，生产控制的启用必须经独立授权。真实工业地址与令牌不应通过测试模板写入可提交文件。

### ID 命名与身份约束

ID 是引用身份而非配置版本：`dev_farm` 使用可辨认的场站标识，`dev_model.id` 使用稳定型号名，`inst_device.id` 使用场站/设备唯一标识，`pt_table.name` 使用稳定协议点表名，`serv_*.id` 使用实际 Service 身份（须与 Compose 的 `SERVICE_ID` 一致），`task_*.id` 使用任务类型及对象标识。通用点表、Service 与 Task 不强制添加 `test`/`prod` 前缀；发生实际身份冲突时由 ID 区分，不增加新的环境类型列、分支/候选配置对象或全局 active_farm。唯一性依实际表主键、外键及跨 Farm 事务约束保证，不依靠文字前缀推断。

新的配置对象 ID 不追加 `_v1.0.0`、`-v2` 等配置版本尾缀。此约束不删除真正必要的 `meta_db_version.version`、`meta_config_revision`、协议标准版本或仿真工况自己的语义版本字段；`pt_table.version` 已废止且不可恢复。已发布 ID 的变更涉及完整引用闭包，应通过受控事务更新全部关联对象，不能在执行中的系统上直接改名。

数据库结构版本只有一条 `meta_db_version.version='1.0.0'`，启动、备份恢复时检查；`meta_config_revision` 只记录当前 CRUD 提交修订，**不**表示历史配置版本查询。PointTable 数据与单位映射是业务对象，不能用通用配置版本仓库管理。业务 Service 不访问 SQLite 或 View；由 Configuration 在一个读事务内组装 `GetServiceRuntimeConfig`。

## 15.2 总体 ER 图

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  meta_protocol ||--o{ pt_table : protocol
  meta_protocol ||--o{ inst_device : protocol
  meta_datatype ||--o{ pt_business_point : dtype
  meta_unit ||--o{ pt_business_point : unit
  pt_set ||--o{ pt_point : contains
  pt_business_point ||--o{ pt_point : maps
  pt_table ||--o{ pt_member : defines
  pt_point ||--o{ pt_member : member
  pt_table ||--o{ dev_model : assigned
  dev_model ||--o{ inst_device : instantiates
  dev_farm ||--o{ dev_group : contains
  dev_group ||--o{ inst_device : groups
  dev_farm ||--o{ serv_collector : owns
  dev_farm ||--o{ serv_sink : owns
  dev_farm ||--o{ serv_gateway : owns
  dev_farm ||--o{ serv_commander : owns
  dev_farm ||--o{ serv_data_generator : owns
  serv_configuration ||--o{ serv_collector : provides
  serv_configuration ||--o{ serv_sink : provides
  serv_configuration ||--o{ serv_storage : provides
  inst_broker ||--o{ serv_collector : broker
  inst_broker ||--o{ serv_sink : broker
  serv_collector ||--o{ task_collector : runs
  serv_collector ||--o{ task_delivery : source
  serv_sink ||--o{ task_delivery : routes
  inst_sink ||--o{ task_delivery : target
  serv_gateway ||--o{ task_gateway : hosts
  inst_device ||--o{ task_gateway : device
  serv_commander ||--o{ task_commander : controls
  task_gateway ||--o{ task_commander : routes
  inst_device ||--o{ task_commander : target
  serv_data_generator ||--o{ task_data_generator : scenarios
  serv_storage ||--o{ serv_storage_farm : serves
  dev_farm ||--o{ serv_storage_farm : includes
  inst_sink ||--o| inst_sink_ext_kafka : kafka
  inst_sink_ext_kafka ||--o{ serv_storage : source
```

<p class="figure-caption">图 15-1 Configuration 全域概括性 ER 关系图（省略部分协议扩展表以便可读）</p>

图中关系以当前文档的 SQLite 外键定义为基础；实际逻辑多重性还需结合 enabled/Farm/协议类型和复合唯一性约束核实。协议点与业务点的一对一业务规则须明确可执行的唯一性验证，当前 DDL 中仅凭外键不能保证业务点不被多个协议点引用，此处作为模型—实现一致性检查项，不宣称数据库已强制实现。为防止单图过密，子主题的扩展表、单位及任务链由图 15-8～15-4 展开。

### 15.2.1 各数据主题局部 ER 图

以下按业务主题展开全域关系。图中仅表达关键实体间的关联；字段级外键和复合约束以本章 DDL 为准。

### 15.2.1.1 meta_：基础元数据关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
 meta_protocol ||--o{ meta_protocol_datatype : defines
 meta_quantity ||--o{ meta_unit : units
 meta_unit ||--o{ pt_business_point : measures
 meta_datatype ||--o{ pt_business_point : typed
 meta_protocol ||--o{ pt_table : protocol
```

<p class="figure-caption">图 15-2 meta_：基础元数据关系</p>

### 15.2.1.2 pt_：点表与业务点关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
 pt_set ||--o{ pt_point : contains
 pt_business_point ||--o{ pt_point : maps
 pt_table ||--o{ pt_member : holds
 pt_point ||--o{ pt_member : member
 pt_group ||--o{ pt_point_group : contains
 pt_point ||--o{ pt_point_group : grouped
```

<p class="figure-caption">图 15-3 pt_：点表与业务点关系</p>

### 15.2.1.3 dev_：Farm、Group 与型号关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
 dev_farm ||--o{ dev_group : has
 dev_group ||--o{ inst_device : assigns
 dev_model ||--o{ inst_device : instantiates
 pt_table ||--o{ dev_model : pointtable
```

<p class="figure-caption">图 15-4 dev_：Farm、Group 与型号关系</p>

### 15.2.1.4 inst_：设备、协议及 Sink 关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
 inst_device ||--o| inst_dev_ext_ads : ads
 inst_device ||--o| inst_dev_ext_modbus : modbus
 inst_device ||--o| inst_dev_ext_iec104 : iec104
 inst_sink ||--o| inst_sink_ext_kafka : kafka
 inst_sink ||--o| inst_sink_ext_redis : redis
 inst_sink ||--o| inst_sink_ext_modbus : modbus
 inst_sink ||--o| inst_sink_ext_gateway : gateway
```

<p class="figure-caption">图 15-5 inst_：设备、协议及 Sink 关系</p>

### 15.2.1.5 serv_：服务与 Farm 关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
 dev_farm ||--o{ serv_collector : owns
 dev_farm ||--o{ serv_sink : owns
 dev_farm ||--o{ serv_gateway : owns
 dev_farm ||--o{ serv_commander : owns
 dev_farm ||--o{ serv_data_generator : owns
 serv_configuration ||--o{ serv_collector : provides
 serv_storage ||--o{ serv_storage_farm : spans
 dev_farm ||--o{ serv_storage_farm : includes
```

<p class="figure-caption">图 15-6 serv_：服务与 Farm 关系</p>

### 15.2.1.6 task_：任务到设备和服务关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
 serv_collector ||--o{ task_collector : runs
 serv_sink ||--o{ task_delivery : dispatches
 serv_gateway ||--o{ task_gateway : hosts
 serv_commander ||--o{ task_commander : controls
 serv_data_generator ||--o{ task_data_generator : generates
 inst_device ||--o{ task_gateway : device
 inst_sink ||--o{ task_delivery : target
```

<p class="figure-caption">图 15-7 task_：任务到设备和服务关系</p>

# 15.3 inst_：实例与通信资源

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  dev_farm ||--o{ inst_device : owns
  dev_group ||--o{ inst_device : group
  dev_model ||--o{ inst_device : model
  meta_protocol ||--o{ inst_device : protocol
  inst_device ||--o| inst_dev_ext_ads : ads
  inst_device ||--o| inst_dev_ext_iec104 : iec104
  inst_device ||--o| inst_dev_ext_modbus : modbus
  inst_sink ||--o| inst_sink_ext_gateway : gateway
  inst_sink ||--o| inst_sink_ext_kafka : kafka
  inst_sink ||--o| inst_sink_ext_modbus : modbus
  inst_sink ||--o| inst_sink_ext_redis : redis
  inst_broker ||--o{ serv_collector : nats
  inst_broker ||--o{ serv_sink : nats
```
<p class="figure-caption">图 15-8 设备协议扩展、Sink 出口及 Broker 关系</p>

## 15.4 meta_：元数据、单位与数据库版本

元数据表不得被当作任意 Key-Value 配置缓存；协议类型、量纲、单位与数据类型用于点表校验。`meta_quantity.base_unit` 和 `meta_unit.quantity` 的双向外键需要在初始化时事务顺序处理；不得从表内字段循环关系推断业务版本循环。

## 15.5 dev_：Farm、Group 与型号

`dev_group` 主键 `(farm_id,group)`；同名 Group 可以属于不同 Farm。`inst_device` 同时引用 `dev_farm` 和该联合分组键；`dev_model.point_table_name` 引用 `pt_table.name`。Farm 多个 `enabled=1` 并存，不提供全局单一活动 Farm。单 Farm Service 的任务继承其 Farm，跨 Farm 引用必须拒绝。

## 15.6 pt_：点集、点表与业务点

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  meta_protocol ||--o{ pt_table : protocol
  meta_protocol_datatype ||--o{ pt_point : rawtype
  meta_datatype ||--o{ pt_business_point : type
  meta_unit ||--o{ pt_business_point : unit
  pt_set ||--o{ pt_point : owns
  pt_business_point ||--o{ pt_point : names
  pt_point ||--o{ pt_member : enrolled
  pt_table ||--o{ pt_member : members
  pt_point ||--o| pt_point_ext_ads : ads
  pt_point ||--o| pt_point_ext_iec104 : iec104
  pt_point ||--o| pt_point_ext_modbus : modbus
  pt_point ||--o{ pt_point_group : groups
  pt_group ||--o{ pt_point_group : grouped
```
<p class="figure-caption">图 15-9 点集、协议点、业务点与点表组合关系</p>

`pt_point(name,set_id)` 和 `pt_member(table_name,point_name,point_set_id)` 使用联合主键。业务点映射的 **1:1 语义需在指定 PointTable/点集作用域内保证**；当前物理 FK 仅约束每条协议点引用存在的业务点，未自动保证全数据库唯一 1:1，不能把逻辑约束虚报为已由 UNIQUE/FK 完全实现。配置写事务必须拒绝同一适用点表中重复的业务点映射，维护协议/原始值到业务值的确定性关系。

## 15.7 serv_：服务与多 Farm

`serv_configuration` 的配置从 `deploy/configuration.yaml` 引导并同步，Configuration 自身独立容器，其他 `serv_*` 通过 `configuration_id` 关联；CLI 不在 DB 中有 `serv_cli`。除 Storage 外各业务 Service 具有 `farm_id`，Storage 通过联合主键 `(storage_id,farm_id)` 的 `serv_storage_farm` 关联多个 Farm，不为 Storage 伪造 `task_storage`。各 Service 的 `hostname` 仅供 Docker bridge DNS/服务发现，设备实例为 IP/port。

## 15.8 task_：任务与跨模块引用

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  serv_collector ||--o{ task_collector : collects
  serv_collector ||--o{ task_delivery : source
  serv_sink ||--o{ task_delivery : delivers
  inst_sink ||--o{ task_delivery : target
  serv_gateway ||--o{ task_gateway : listens
  inst_device ||--o{ task_gateway : device
  serv_commander ||--o{ task_commander : runs
  task_gateway ||--o{ task_commander : routes
  inst_device ||--o{ task_commander : device
  serv_data_generator ||--o{ task_data_generator : scenarios
```
<p class="figure-caption">图 15-10 Task 与 Service、设备、投递目标的关系</p>

`task_commander.gateway_task_id` 外键指向 `task_gateway.id`，执行目标、Commander、Gateway 必须同 Farm；`task_delivery` 同时指向 Collector、Sink Service、inst_sink，须校验同 Farm 和 delivery mode/target_type 兼容；`task_data_generator.id` 是场景唯一身份。所有 Task 没有多余 `name` 字段。有效任务须满足其 Farm、Service、Task 启用许可，禁用 Farm 不抹除可靠消息的既有 ACK/DLQ 或存储查询责任。

## 15.9 Views：业务查询投影

17 个 View 只读，Service 主视图保证一 Service 一行，Task、存储关联、设备和点表由明细 View 查询后由 Configuration 在**同一 SQLite 读事务**装配完整运行配置；任何外部 CRUD 都只能操作源表，不能直接更新 View。17 个 View 的完整清单和 SQL 定义由第 15.17 节统一规定。

## 15.10 约束与索引

<p class="table-caption">表 15-1 约束与索引</p>

| 类型 | 必须检查 | 事实/缺口 |
|---|---|---|
| Schema 版本 | `meta_db_version` 恰好一行且值 1.0.0 | 启动/Restore 由 Configuration 检验；仅存 version 列，必须在启动和恢复时检查其唯一行约束 |
| 当前配置修订 | `meta_config_revision.singleton=1`，revision 整数非负 | 配置写事务 CAS、无历史版本查询 |
| 主键/外键 | 45 表 PK/FK、联合引用、ON DELETE 限制 | `PRAGMA foreign_keys=ON` 每连接启用，`foreign_key_check` 必须空 |
| enabled | Farm/Service/Task/资源启用值只能 0/1 | 有效启动与业务状态分离；禁用保留可靠处理与历史数据 |
| 跨 Farm | Device/Group、Collector/Sink、Commander/Gateway/Device 不能越界 | 物理 Trigger 和应用层完整资源验证并用 |
| 业务点 1:1 | 指定点表作用域内协议点与业务点对应唯一 | 当前关系未在所有组合上物理强制 UNIQUE，写服务需补应用层验证 |
| 设备网络 | inst_device IP/port、no hostname；Service hostname/port | 区分工业设备与 Docker DNS，不把容器地址写入业务设备表 |
| Task 字段 | `task_*` 无 name 冗余；Command gateway_task_id 为 FK | 禁止从非受控 JSON 字段重建关系 |
| 查询一致性 | Service View 一行一服务；明细单事务；分页有界 | 不物化缓存、不执行任意 SQL |
| 版本/数据无损 | 239 Point、444 PointTable Member，以及标准 Seed 中 3 条已启用 Delivery 等持久记录 | 不得因结构调整无故删除 Point、PointTable Member 或现行 Delivery |
| 性能 | 对实际 FK/查询与写入规模评估索引 | 显式索引 0 个，主键使用 SQLite 自动索引；高频查询索引遵循必要性原则 |


## 15.11 inst_：源表详细结构及完整 DDL（10）

<p class="table-caption">表 15-2 inst_：源表详细结构及完整 DDL（10）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `inst_broker` | `id` | — | 共享 NATS Broker，Service 用 broker_id 引用 |
| `inst_dev_ext_ads` | `device_id` | device_id→inst_device(id) | 实例与通信资源 |
| `inst_dev_ext_iec104` | `device_id` | device_id→inst_device(id) | 实例与通信资源 |
| `inst_dev_ext_modbus` | `device_id` | device_id→inst_device(id) | 实例与通信资源 |
| `inst_device` | `id` | farm_id,group→dev_group(farm_id,group), protocol→meta_protocol(protocol), farm_id→dev_farm(id), model_id→dev_model(id) | 实际设备 IP/port + (farm_id,group) + model_id，禁止 hostname |
| `inst_sink` | `id` | — | 输出目标与 target_type，按扩展表确定协议细节 |
| `inst_sink_ext_gateway` | `sink_id` | sink_id→inst_sink(id) | 实例与通信资源 |
| `inst_sink_ext_kafka` | `sink_id` | sink_id→inst_sink(id) | 实例与通信资源 |
| `inst_sink_ext_modbus` | `sink_id` | sink_id→inst_sink(id) | 实例与通信资源 |
| `inst_sink_ext_redis` | `sink_id` | sink_id→inst_sink(id) | 实例与通信资源 |


### 15.11.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

#### 15.11.1.1 `inst_broker`

<p class="table-caption">表 15-3 inst_broker 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `type` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.11.1.2 `inst_dev_ext_ads`

<p class="table-caption">表 15-4 inst_dev_ext_ads 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `target_net_id` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `twincat_version` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `route_auto_add` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `notification_interval_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `notification_trigger` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.11.1.3 `inst_dev_ext_iec104`

<p class="table-caption">表 15-5 inst_dev_ext_iec104 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `k` | `INTEGER` | 是 | — | `12` | 业务配置字段，具体合法范围见 DDL |
| `w` | `INTEGER` | 是 | — | `8` | 业务配置字段，具体合法范围见 DDL |
| `t0_ms` | `INTEGER` | 是 | — | `5000` | 以毫秒为单位的配置参数 |
| `t1_ms` | `INTEGER` | 是 | — | `5000` | 以毫秒为单位的配置参数 |
| `t2_ms` | `INTEGER` | 是 | — | `1000` | 以毫秒为单位的配置参数 |
| `t3_ms` | `INTEGER` | 是 | — | `10000` | 以毫秒为单位的配置参数 |

#### 15.11.1.4 `inst_dev_ext_modbus`

<p class="table-caption">表 15-6 inst_dev_ext_modbus 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `slave_id` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `word_order` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `read_merge_max_gap` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `read_plan_cache_size` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.11.1.5 `inst_device`

<p class="table-caption">表 15-7 inst_device 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `model_id` | `TEXT` | 是 | FK | `—` | 设备型号引用 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `group` | `TEXT` | 是 | FK | `—` | 设备分组 |
| `protocol` | `TEXT` | 是 | FK | `—` | 协议类型 |
| `ip` | `TEXT` | 是 | — | `—` | 设备 IP 地址 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.11.1.6 `inst_sink`

<p class="table-caption">表 15-8 inst_sink 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `target_type` | `TEXT` | 是 | — | `—` | 输出目标类型 |
| `hostname` | `TEXT` | 否 | — | `—` | 服务端点主机名 |
| `ip` | `TEXT` | 否 | — | `—` | 设备 IP 地址 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.11.1.7 `inst_sink_ext_gateway`

<p class="table-caption">表 15-9 inst_sink_ext_gateway 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `gateway_id` | `TEXT` | 是 | — | `—` | 网关服务引用 |
| `write_timeout_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `lease_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `max_batch_size` | `INTEGER` | 否 | — | `—` | 单批最大数量 |

#### 15.11.1.8 `inst_sink_ext_kafka`

<p class="table-caption">表 15-10 inst_sink_ext_kafka 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `bootstrap_servers` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `topic` | `TEXT` | 是 | — | `—` | Kafka 主题 |
| `acks` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enable_idempotence` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `write_timeout_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `key_field` | `TEXT` | 是 | — | `'wind_farm_device'` | 业务配置字段，具体合法范围见 DDL |
| `business_duplicate_policy` | `TEXT` | 是 | — | `'allow_at_least_once'` | 业务配置字段，具体合法范围见 DDL |
| `dedup_identity_fields` | `TEXT` | 是 | — | `'["wind_farm_id","device_id","data_level","sample_time"]'` | 业务配置字段，具体合法范围见 DDL |

#### 15.11.1.9 `inst_sink_ext_modbus`

<p class="table-caption">表 15-11 inst_sink_ext_modbus 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `unit_id` | `INTEGER` | 是 | — | `—` | Modbus 站号 |
| `register_start` | `INTEGER` | 是 | — | `—` | Modbus 起始地址 |
| `value_encoding` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `quality_register_start` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `quality_encoding` | `TEXT` | 是 | — | `'separate_register'` | 业务配置字段，具体合法范围见 DDL |
| `quality_codes` | `TEXT` | 是 | — | `'{"good":0,"bad":1,"uncertain":2}'` | 业务配置字段，具体合法范围见 DDL |
| `write_timeout_ms` | `INTEGER` | 是 | — | `2000` | 以毫秒为单位的配置参数 |

#### 15.11.1.10 `inst_sink_ext_redis`

<p class="table-caption">表 15-12 inst_sink_ext_redis 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `db_index` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `key_prefix` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `write_timeout_ms` | `INTEGER` | 是 | — | `2000` | 以毫秒为单位的配置参数 |

```sql
-- inst_broker
CREATE TABLE inst_broker (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 type TEXT NOT NULL CHECK(type='nats'),
 hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
 description TEXT
) STRICT;

-- inst_dev_ext_ads
CREATE TABLE "inst_dev_ext_ads" (device_id TEXT PRIMARY KEY,
target_net_id TEXT NOT NULL CHECK(length(trim(target_net_id))>0),
twincat_version TEXT CHECK(twincat_version IN ('2','3')),
route_auto_add INTEGER NOT NULL DEFAULT 0 CHECK(route_auto_add IN (0,1)),
notification_interval_ms INTEGER CHECK(notification_interval_ms>0),
notification_trigger TEXT CHECK(notification_trigger IN ('cyclic','on_change')),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);

-- inst_dev_ext_iec104
CREATE TABLE "inst_dev_ext_iec104" (device_id TEXT PRIMARY KEY,
k INTEGER NOT NULL DEFAULT 12 CHECK(k>0),
w INTEGER NOT NULL DEFAULT 8 CHECK(w>0),
t0_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t0_ms>0),
t1_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t1_ms>0),
t2_ms INTEGER NOT NULL DEFAULT 1000 CHECK(t2_ms>0),
t3_ms INTEGER NOT NULL DEFAULT 10000 CHECK(t3_ms>0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT,
CHECK(w<=k AND t2_ms<=t1_ms));

-- inst_dev_ext_modbus
CREATE TABLE "inst_dev_ext_modbus" (device_id TEXT PRIMARY KEY,
slave_id INTEGER CHECK(slave_id BETWEEN 0 AND 255),
word_order TEXT CHECK(word_order IN ('big_endian','little_endian')),
read_merge_max_gap INTEGER CHECK(read_merge_max_gap>=0),
read_plan_cache_size INTEGER CHECK(read_plan_cache_size>=0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);

-- inst_device
CREATE TABLE "inst_device"(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
model_id TEXT NOT NULL REFERENCES dev_model(id) ON DELETE RESTRICT,
farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
"group" TEXT NOT NULL,
protocol TEXT NOT NULL REFERENCES "meta_protocol"(protocol) ON DELETE RESTRICT,
ip TEXT NOT NULL CHECK(length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT,
FOREIGN KEY(farm_id,"group") REFERENCES dev_group(farm_id,"group") ON DELETE RESTRICT);

-- inst_sink
CREATE TABLE inst_sink(id TEXT PRIMARY KEY NOT NULL,
target_type TEXT NOT NULL CHECK(target_type IN('kafka','redis','gateway','modbus_tcp')),
hostname TEXT CHECK(hostname IS NULL OR length(trim(hostname))>0),
ip TEXT CHECK(ip IS NULL OR length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT,
CHECK(hostname IS NOT NULL OR ip IS NOT NULL));

-- inst_sink_ext_gateway
CREATE TABLE "inst_sink_ext_gateway" (sink_id TEXT PRIMARY KEY,
gateway_id TEXT NOT NULL,
write_timeout_ms INTEGER CHECK(write_timeout_ms>0),
lease_ms INTEGER CHECK(lease_ms>0),
max_batch_size INTEGER CHECK(max_batch_size>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);

-- inst_sink_ext_kafka
CREATE TABLE "inst_sink_ext_kafka" (sink_id TEXT PRIMARY KEY NOT NULL,
bootstrap_servers TEXT NOT NULL CHECK(json_valid(bootstrap_servers) AND json_type(bootstrap_servers)='array'),
topic TEXT NOT NULL,
acks TEXT CHECK(acks IN ('all','0','1')),
enable_idempotence INTEGER CHECK(enable_idempotence IN (0,1)),
write_timeout_ms INTEGER CHECK(write_timeout_ms>0),
key_field TEXT NOT NULL DEFAULT 'wind_farm_device' CHECK(key_field='wind_farm_device'),
business_duplicate_policy TEXT NOT NULL DEFAULT 'allow_at_least_once' CHECK(business_duplicate_policy IN ('allow_at_least_once','require_dedup')),
dedup_identity_fields TEXT NOT NULL DEFAULT '["wind_farm_id","device_id","data_level","sample_time"]' CHECK(json_valid(dedup_identity_fields) AND json_type(dedup_identity_fields)='array'),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);

-- inst_sink_ext_modbus
CREATE TABLE "inst_sink_ext_modbus" (sink_id TEXT PRIMARY KEY,
unit_id INTEGER NOT NULL CHECK(unit_id BETWEEN 1 AND 247),
register_start INTEGER NOT NULL CHECK(register_start BETWEEN 0 AND 65535),
value_encoding TEXT NOT NULL,
quality_register_start INTEGER CHECK(quality_register_start BETWEEN 0 AND 65535),
quality_encoding TEXT NOT NULL DEFAULT 'separate_register' CHECK(quality_encoding='separate_register'),
quality_codes TEXT NOT NULL DEFAULT '{"good":0,"bad":1,"uncertain":2}' CHECK(json_valid(quality_codes) AND json_type(quality_codes)='object'),
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms BETWEEN 1 AND 30000),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);

-- inst_sink_ext_redis
CREATE TABLE "inst_sink_ext_redis" (sink_id TEXT PRIMARY KEY,
db_index INTEGER NOT NULL DEFAULT 0 CHECK(db_index>=0),
key_prefix TEXT,
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);

```

## 15.12 meta_：源表详细结构及完整 DDL（9）

<p class="table-caption">表 15-13 meta_：源表详细结构及完整 DDL（9）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `meta_config_revision` | `singleton` | — | 当前配置写事务 CAS 修订；不是版本仓库 |
| `meta_datatype` | `dtype` | — | 元数据、类型、单位及数据库修订 |
| `meta_db_version` | `version` | — | 唯一结构版本记录；定稿前固定 1.0.0 |
| `meta_iec104_cot` | `code` | — | 元数据、类型、单位及数据库修订 |
| `meta_iec104_type` | `name` | — | 元数据、类型、单位及数据库修订 |
| `meta_protocol` | `protocol` | — | 元数据、类型、单位及数据库修订 |
| `meta_protocol_datatype` | `protocol, raw_dtype` | protocol→meta_protocol(protocol) | 协议原始类型映射，联合主键 |
| `meta_quantity` | `name` | base_unit→meta_unit(unit) | 元数据、类型、单位及数据库修订 |
| `meta_unit` | `unit` | quantity→meta_quantity(name) | 统一单位、基本量及换算系数 |


### 15.12.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

#### 15.12.1.1 `meta_config_revision`

<p class="table-caption">表 15-14 meta_config_revision 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `singleton` | `INTEGER` | 是 | PK | `—` | 单行元数据哨兵键 |
| `revision` | `INTEGER` | 是 | — | `0` | 当前配置 CAS 修订 |

#### 15.12.1.2 `meta_datatype`

<p class="table-caption">表 15-15 meta_datatype 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `dtype` | `TEXT` | 是 | PK | `—` | 业务数据类型 |
| `category` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `bit_width` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

#### 15.12.1.3 `meta_db_version`

<p class="table-caption">表 15-16 meta_db_version 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `version` | `TEXT` | 是 | PK | `—` | 结构/业务版本（按表定义） |

#### 15.12.1.4 `meta_iec104_cot`

<p class="table-caption">表 15-17 meta_iec104_cot 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `code` | `INTEGER` | 是 | PK | `—` | 协议/枚举编码 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

#### 15.12.1.5 `meta_iec104_type`

<p class="table-caption">表 15-18 meta_iec104_type 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `code` | `INTEGER` | 是 | — | `—` | 协议/枚举编码 |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

#### 15.12.1.6 `meta_protocol`

<p class="table-caption">表 15-19 meta_protocol 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `protocol` | `TEXT` | 是 | PK | `—` | 协议类型 |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

#### 15.12.1.7 `meta_protocol_datatype`

<p class="table-caption">表 15-20 meta_protocol_datatype 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `protocol` | `TEXT` | 是 | PK/FK | `—` | 协议类型 |
| `raw_dtype` | `TEXT` | 是 | PK | `—` | 原始协议类型 |
| `size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

#### 15.12.1.8 `meta_quantity`

<p class="table-caption">表 15-21 meta_quantity 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `base_unit` | `TEXT` | 是 | FK | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.12.1.9 `meta_unit`

<p class="table-caption">表 15-22 meta_unit 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `unit` | `TEXT` | 是 | PK | `—` | 计量单位 |
| `symbol` | `TEXT` | 是 | — | `—` | 数据符号 |
| `quantity` | `TEXT` | 是 | FK | `—` | 物理量类别 |
| `scale_to_base` | `REAL` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `offset_to_base` | `REAL` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |

```sql
-- meta_config_revision
CREATE TABLE meta_config_revision (
            singleton INTEGER PRIMARY KEY CHECK(singleton=1),
            revision INTEGER NOT NULL DEFAULT 0 CHECK(revision>=0)) STRICT;

-- meta_datatype
CREATE TABLE "meta_datatype"(dtype TEXT PRIMARY KEY NOT NULL,
category TEXT NOT NULL,
bit_width INTEGER,
description TEXT NOT NULL) STRICT;

-- meta_db_version
CREATE TABLE "meta_db_version" (
            version TEXT PRIMARY KEY NOT NULL CHECK(version='1.0.0')) STRICT;

-- meta_iec104_cot
CREATE TABLE "meta_iec104_cot"(code INTEGER PRIMARY KEY NOT NULL,
name TEXT NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;

-- meta_iec104_type
CREATE TABLE "meta_iec104_type"(name TEXT PRIMARY KEY NOT NULL,
code INTEGER NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;

-- meta_protocol
CREATE TABLE "meta_protocol"(protocol TEXT PRIMARY KEY NOT NULL,
description TEXT NOT NULL) STRICT;

-- meta_protocol_datatype
CREATE TABLE "meta_protocol_datatype"(protocol TEXT NOT NULL,
raw_dtype TEXT NOT NULL,
size INTEGER NOT NULL CHECK(size>0),
description TEXT NOT NULL,
PRIMARY KEY(protocol,raw_dtype),
FOREIGN KEY(protocol) REFERENCES "meta_protocol"(protocol)) STRICT;

-- meta_quantity
CREATE TABLE "meta_quantity"(name TEXT PRIMARY KEY NOT NULL,
base_unit TEXT NOT NULL,
FOREIGN KEY(base_unit) REFERENCES "meta_unit"(unit) DEFERRABLE INITIALLY DEFERRED) STRICT;

-- meta_unit
CREATE TABLE "meta_unit"(unit TEXT PRIMARY KEY NOT NULL,
symbol TEXT NOT NULL,
quantity TEXT NOT NULL REFERENCES "meta_quantity"(name),
scale_to_base REAL NOT NULL,
offset_to_base REAL NOT NULL) STRICT;

```

## 15.13 dev_：源表详细结构及完整 DDL（3）

<p class="table-caption">表 15-23 dev_：源表详细结构及完整 DDL（3）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `dev_farm` | `id` | — | 多 Farm 可同时 enabled |
| `dev_group` | `farm_id, group` | farm_id→dev_farm(id) | 复合主键(farm_id,group)，组名可跨 Farm 重复 |
| `dev_model` | `id` | point_table_name→pt_table(name) | 复用型号； point_table_name→pt_table.name |


### 15.13.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

#### 15.13.1.1 `dev_farm`

<p class="table-caption">表 15-24 dev_farm 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |

#### 15.13.1.2 `dev_group`

<p class="table-caption">表 15-25 dev_group 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `group` | `TEXT` | 是 | PK | `—` | 设备分组 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | PK | `—` | 所属风场 |

#### 15.13.1.3 `dev_model`

<p class="table-caption">表 15-26 dev_model 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `device_type` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_table_name` | `TEXT` | 是 | FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

```sql
-- dev_farm
CREATE TABLE "dev_farm"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)));

-- dev_group
CREATE TABLE "dev_group" ("group" TEXT NOT NULL CHECK(length(trim("group"))>0),
description TEXT, farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT, PRIMARY KEY(farm_id,"group"));

-- dev_model
CREATE TABLE dev_model(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
device_type TEXT NOT NULL,
point_table_name TEXT NOT NULL,
description TEXT,
FOREIGN KEY(point_table_name) REFERENCES pt_table(name) ON DELETE RESTRICT);

```

## 15.14 pt_：源表详细结构及完整 DDL（10）

<p class="table-caption">表 15-27 pt_：源表详细结构及完整 DDL（10）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `pt_business_point` | `name` | unit→meta_unit(unit), dtype→meta_datatype(dtype) | PointTable、点组与协议点 |
| `pt_group` | `group` | — | PointTable、点组与协议点 |
| `pt_member` | `table_name, point_name, point_set_id` | point_name,point_set_id→pt_point(name,set_id), table_name→pt_table(name) | 点表成员 (table_name,point_name,point_set_id) |
| `pt_point` | `name, set_id` | protocol,raw_dtype→meta_protocol_datatype(protocol,raw_dtype), raw_unit→meta_unit(unit), business_point_name→pt_business_point(name), set_id→pt_set(id) | 点集内协议点，(name,set_id) 联合身份；business_point_name 一对一的身份匹配须受业务校验 |
| `pt_point_ext_ads` | `point_name, point_set_id` | point_name,point_set_id→pt_point(name,set_id) | PointTable、点组与协议点 |
| `pt_point_ext_iec104` | `point_name, point_set_id` | point_name,point_set_id→pt_point(name,set_id), type→meta_iec104_type(name) | PointTable、点组与协议点 |
| `pt_point_ext_modbus` | `point_name, point_set_id` | point_name,point_set_id→pt_point(name,set_id) | PointTable、点组与协议点 |
| `pt_point_group` | `point_name, point_set_id, group` | point_name,point_set_id→pt_point(name,set_id), group→pt_group(group) | PointTable、点组与协议点 |
| `pt_set` | `id` | — | PointTable、点组与协议点 |
| `pt_table` | `name` | protocol→meta_protocol(protocol) | 协议点表主键 name；需按实际版本机制独立管理业务兼容性 |


### 15.14.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

#### 15.14.1.1 `pt_business_point`

<p class="table-caption">表 15-28 pt_business_point 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `dtype` | `TEXT` | 是 | FK | `—` | 业务数据类型 |
| `unit` | `TEXT` | 是 | FK | `—` | 计量单位 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.14.1.2 `pt_group`

<p class="table-caption">表 15-29 pt_group 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `group` | `TEXT` | 是 | PK | `—` | 设备分组 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.14.1.3 `pt_member`

<p class="table-caption">表 15-30 pt_member 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `table_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.14.1.4 `pt_point`

<p class="table-caption">表 15-31 pt_point 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `set_id` | `TEXT` | 是 | PK | `—` | 引用 pt_set 的关联资源 |
| `protocol` | `TEXT` | 是 | FK | `—` | 协议类型 |
| `raw_dtype` | `TEXT` | 是 | FK | `—` | 原始协议类型 |
| `business_point_name` | `TEXT` | 是 | FK | `—` | 引用 pt_business_point 的关联资源 |
| `raw_unit` | `TEXT` | 是 | FK | `—` | 原始数据单位 |
| `scale` | `REAL` | 是 | — | `—` | 缩放系数 |
| `offset` | `REAL` | 是 | — | `—` | 偏置 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.14.1.5 `pt_point_ext_ads`

<p class="table-caption">表 15-32 pt_point_ext_ads 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `symbol` | `TEXT` | 是 | — | `—` | 数据符号 |
| `index_group` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `index_offset` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.14.1.6 `pt_point_ext_iec104`

<p class="table-caption">表 15-33 pt_point_ext_iec104 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `ca` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `ioa` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `type` | `TEXT` | 是 | FK | `—` | 引用 meta_iec104_type 的关联资源 |
| `command_mode` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `confirmation` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.14.1.7 `pt_point_ext_modbus`

<p class="table-caption">表 15-34 pt_point_ext_modbus 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `register_type` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `address` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `count` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `slave_id` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.14.1.8 `pt_point_group`

<p class="table-caption">表 15-35 pt_point_group 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `group` | `TEXT` | 是 | PK | `—` | 设备分组 |

#### 15.14.1.9 `pt_set`

<p class="table-caption">表 15-36 pt_set 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.14.1.10 `pt_table`

<p class="table-caption">表 15-37 pt_table 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `protocol` | `TEXT` | 是 | FK | `—` | 协议类型 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

```sql
-- pt_business_point
CREATE TABLE pt_business_point(name TEXT PRIMARY KEY NOT NULL,
dtype TEXT NOT NULL REFERENCES "meta_datatype"(dtype),
unit TEXT NOT NULL REFERENCES "meta_unit"(unit),
description TEXT) STRICT;

-- pt_group
CREATE TABLE pt_group ("group" TEXT PRIMARY KEY NOT NULL,
description TEXT);

-- pt_member
CREATE TABLE "pt_member"(table_name TEXT NOT NULL,
point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
PRIMARY KEY(table_name,point_name,point_set_id),
FOREIGN KEY(table_name) REFERENCES pt_table(name),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;

-- pt_point
CREATE TABLE "pt_point"(name TEXT NOT NULL,
set_id TEXT NOT NULL REFERENCES "pt_set"(id) ON DELETE RESTRICT,
protocol TEXT NOT NULL,
raw_dtype TEXT NOT NULL,
business_point_name TEXT NOT NULL REFERENCES pt_business_point(name),
raw_unit TEXT NOT NULL REFERENCES "meta_unit"(unit),
scale REAL NOT NULL,
offset REAL NOT NULL,
description TEXT,
PRIMARY KEY(name,set_id),
FOREIGN KEY(protocol,raw_dtype) REFERENCES "meta_protocol_datatype"(protocol,raw_dtype)) STRICT;

-- pt_point_ext_ads
CREATE TABLE "pt_point_ext_ads" (point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
symbol TEXT NOT NULL CHECK(length(trim(symbol)) > 0),
index_group INTEGER CHECK(index_group BETWEEN 0 AND 4294967295),
index_offset INTEGER CHECK(index_offset BETWEEN 0 AND 4294967295),
PRIMARY KEY(point_name, point_set_id),
FOREIGN KEY(point_name, point_set_id) REFERENCES pt_point(name, set_id),
CHECK ((index_group IS NULL) = (index_offset IS NULL))) STRICT;

-- pt_point_ext_iec104
CREATE TABLE "pt_point_ext_iec104"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
ca INTEGER NOT NULL CHECK(ca BETWEEN 0 AND 65535),
ioa INTEGER NOT NULL CHECK(ioa BETWEEN 0 AND 16777215),
type TEXT NOT NULL REFERENCES "meta_iec104_type"(name),
command_mode TEXT,
confirmation TEXT,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;

-- pt_point_ext_modbus
CREATE TABLE "pt_point_ext_modbus"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
register_type TEXT NOT NULL,
address INTEGER NOT NULL,
count INTEGER NOT NULL CHECK(count>0),
slave_id INTEGER NOT NULL,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;

-- pt_point_group
CREATE TABLE pt_point_group(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
"group" TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
PRIMARY KEY(point_name,point_set_id,"group"),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id) ON DELETE RESTRICT) STRICT;

-- pt_set
CREATE TABLE "pt_set"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT) STRICT;

-- pt_table
CREATE TABLE pt_table(name TEXT PRIMARY KEY NOT NULL,
protocol TEXT NOT NULL REFERENCES meta_protocol(protocol),
description TEXT) STRICT;

```

## 15.15 serv_：源表详细结构及完整 DDL（8）

<p class="table-caption">表 15-38 serv_：源表详细结构及完整 DDL（8）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `serv_collector` | `id` | broker_id→inst_broker(id), farm_id→dev_farm(id), configuration_id→serv_configuration(id) | 各业务服务配置 |
| `serv_commander` | `id` | farm_id→dev_farm(id), configuration_id→serv_configuration(id) | 各业务服务配置 |
| `serv_configuration` | `id` | — | 独立 YAML 引导，不可由 CLI 普通 CRUD 修改 |
| `serv_data_generator` | `id` | farm_id→dev_farm(id), configuration_id→serv_configuration(id) | 各业务服务配置 |
| `serv_gateway` | `id` | farm_id→dev_farm(id), configuration_id→serv_configuration(id) | 各业务服务配置 |
| `serv_sink` | `id` | broker_id→inst_broker(id), farm_id→dev_farm(id), configuration_id→serv_configuration(id) | 各业务服务配置 |
| `serv_storage` | `id` | kafka_sink_id→inst_sink_ext_kafka(sink_id), configuration_id→serv_configuration(id) | 单实例 Storage；通过 serv_storage_farm 关联多 Farm |
| `serv_storage_farm` | `storage_id, farm_id` | farm_id→dev_farm(id), storage_id→serv_storage(id) | 双外键联合主键(storage_id,farm_id) |


### 15.15.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

#### 15.15.1.1 `serv_collector`

<p class="table-caption">表 15-39 serv_collector 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `broker_id` | `TEXT` | 是 | FK | `—` | 消息代理引用 |
| `delivery_mode` | `TEXT` | 是 | — | `—` | 实时或可靠通道 |
| `max_staleness_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `max_samples_per_batch` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_batch_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `queue_capacity` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enqueue_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `shutdown_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `connect_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `read_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `max_workers` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `watchdog_interval_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `health_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_enabled` | `INTEGER` | 是 | — | `1` | 业务配置字段，具体合法范围见 DDL |
| `metrics_windows_s` | `TEXT` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_publish_interval_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_max_staleness_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_event_capacity` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `metrics_pending_capacity` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.15.1.2 `serv_commander`

<p class="table-caption">表 15-40 serv_commander 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `max_active_rpcs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_concurrency` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_pending_per_device` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_pending_global` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_batch_size` | `INTEGER` | 是 | — | `—` | 单批最大数量 |
| `max_request_id_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `sqlite_path` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_storage_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `reserved_storage_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `retention_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `cleanup_interval_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `storage_warning_ratio` | `REAL` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `admission_stop_ratio` | `REAL` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `accept_commit_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `persistence_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `persistence_batch_size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `persistence_max_events` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `audit_nats_servers` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `audit_stream` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `audit_subject` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `audit_retry_base_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `audit_retry_max_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `queue_default_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `write_default_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `connect_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `shutdown_grace_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |

#### 15.15.1.3 `serv_configuration`

<p class="table-caption">表 15-41 serv_configuration 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `sqlite_path` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_root` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_request_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `write_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_backup_jobs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_concurrent_queries` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `page_size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_workers` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |

#### 15.15.1.4 `serv_data_generator`

<p class="table-caption">表 15-42 serv_data_generator 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `output_max_inflight` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `output_grpc_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `buffer_max_batches` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_points_per_batch` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `replay_read_batch_size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `diagnose_max_concurrent` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `diagnose_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `diagnose_permit_wait_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `recording_enabled` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `recording_directory` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `metrics_enabled` | `INTEGER` | 是 | — | `1` | 业务配置字段，具体合法范围见 DDL |
| `metrics_sample_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_window_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_retain_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_max_series` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |

#### 15.15.1.5 `serv_gateway`

<p class="table-caption">表 15-43 serv_gateway 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `max_active_rpcs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `request_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `metrics_window_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_collect_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |

#### 15.15.1.6 `serv_sink`

<p class="table-caption">表 15-44 serv_sink 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `max_active_rpcs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_request_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `default_deadline_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `broker_id` | `TEXT` | 是 | FK | `—` | 消息代理引用 |
| `realtime_subject` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `reliable_subject` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `reliable_stream` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_samples_per_batch` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_batch_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `dead_letter_stream` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dead_letter_subject` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `history_storage` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dlq_storage` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `history_discard` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dlq_discard` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dlq_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dlq_max_age_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `connect_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_reconnect_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_inflight_global` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_inflight_per_sink` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_pending_points` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `io_wait_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_event_records` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `watchdog_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_deliver` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `ack_wait_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `retry_base_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_max_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_inflight_per_delivery` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `transient_retry_policy` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `permanent_error_action` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `replay_max_inflight` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `replay_max_rate_per_second` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `replay_starvation_alarm_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `dedup_key` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `metrics_compute_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `metrics_window_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `supported_window_ms` | `TEXT` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_time_buckets` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `overrun_policy` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `config_apply_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `shutdown_grace_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |

#### 15.15.1.7 `serv_storage`

<p class="table-caption">表 15-45 serv_storage 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `kafka_sink_id` | `TEXT` | 是 | FK | `—` | Kafka 目标引用 |
| `max_active_rpcs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `kafka_group_id` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_poll_records` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_partition_workers` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `commit_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `tdengine_hostname` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `tdengine_ip` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `tdengine_port` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_precision` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_duration_days` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_keep_days` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_vgroups` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_buffer_mb` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_replica` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_comp` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_cachemodel` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_wal_level` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_wal_fsync_period_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_connections` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_inflight_sql` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_concurrent_ddl` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `batch_max_rows` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `batch_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `batch_wait_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `buffer_max_rows` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `buffer_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `writer_count` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `write_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `type_mapping` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `reconcile_interval_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `cache_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `cache_directory` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `query_max_page_size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `query_max_range_days` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `query_max_concurrent` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `query_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `export_root` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `export_max_jobs` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `export_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_enabled` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `backup_root` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_max_jobs` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_timeout_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `retry_initial_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_max_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_max_attempts` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `auto_alter` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `allow_retention_shrink` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |

#### 15.15.1.8 `serv_storage_farm`

<p class="table-caption">表 15-46 serv_storage_farm 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `storage_id` | `TEXT` | 是 | PK | `—` | Storage 服务引用 |
| `farm_id` | `TEXT` | 是 | PK | `—` | 所属风场 |

```sql
-- serv_collector
CREATE TABLE serv_collector("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
broker_id TEXT NOT NULL REFERENCES inst_broker(id) ON DELETE RESTRICT,
"delivery_mode" TEXT NOT NULL CHECK(delivery_mode IN ('realtime','reliable')),
"max_staleness_ms" INTEGER CHECK(max_staleness_ms>0),
"max_samples_per_batch" INTEGER NOT NULL CHECK(max_samples_per_batch>0),
"max_batch_bytes" INTEGER NOT NULL CHECK(max_batch_bytes>0),
"queue_capacity" INTEGER NOT NULL CHECK(queue_capacity>0),
"enqueue_timeout_s" REAL NOT NULL CHECK(enqueue_timeout_s>0),
"shutdown_timeout_s" REAL NOT NULL CHECK(shutdown_timeout_s>0),
"connect_timeout_s" REAL NOT NULL CHECK(connect_timeout_s>0),
"read_timeout_s" REAL NOT NULL CHECK(read_timeout_s>0),
"max_workers" INTEGER NOT NULL CHECK(max_workers>0),
"watchdog_interval_s" REAL NOT NULL CHECK(watchdog_interval_s>0),
"health_timeout_s" REAL NOT NULL CHECK(health_timeout_s>0),
"metrics_enabled" INTEGER NOT NULL DEFAULT 1 CHECK(metrics_enabled IN (0,1)),
"metrics_windows_s" TEXT NOT NULL CHECK(CASE WHEN json_valid(metrics_windows_s) THEN json_type(metrics_windows_s)='array' AND json_array_length(metrics_windows_s)>0 ELSE 0 END),
"metrics_publish_interval_s" INTEGER NOT NULL CHECK(metrics_publish_interval_s>0),
"metrics_max_staleness_s" INTEGER NOT NULL CHECK(metrics_max_staleness_s>0),
"metrics_event_capacity" INTEGER NOT NULL CHECK(metrics_event_capacity>0),
"metrics_pending_capacity" INTEGER NOT NULL CHECK(metrics_pending_capacity>0),
CHECK((delivery_mode='realtime' AND max_staleness_ms IS NOT NULL) OR (delivery_mode='reliable' AND max_staleness_ms IS NULL))) STRICT;

-- serv_commander
CREATE TABLE serv_commander("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"max_active_rpcs" INTEGER NOT NULL CHECK(max_active_rpcs>0),
"max_concurrency" INTEGER NOT NULL CHECK(max_concurrency>0),
"max_pending_per_device" INTEGER NOT NULL CHECK(max_pending_per_device>0),
"max_pending_global" INTEGER NOT NULL CHECK(max_pending_global>0),
"max_batch_size" INTEGER NOT NULL CHECK(max_batch_size>0),
"max_request_id_bytes" INTEGER NOT NULL CHECK(max_request_id_bytes>0),
"sqlite_path" TEXT NOT NULL CHECK(sqlite_path IS NULL OR length(trim(sqlite_path))>0),
"max_storage_bytes" INTEGER NOT NULL CHECK(max_storage_bytes>0),
"reserved_storage_bytes" INTEGER NOT NULL CHECK(reserved_storage_bytes>=0),
"retention_seconds" INTEGER NOT NULL CHECK(retention_seconds>0),
"cleanup_interval_seconds" INTEGER NOT NULL CHECK(cleanup_interval_seconds>0),
"storage_warning_ratio" REAL NOT NULL CHECK(storage_warning_ratio>0),
"admission_stop_ratio" REAL NOT NULL CHECK(admission_stop_ratio>0),
"accept_commit_timeout_ms" INTEGER NOT NULL CHECK(accept_commit_timeout_ms>0),
"persistence_interval_ms" INTEGER NOT NULL CHECK(persistence_interval_ms>0),
"persistence_batch_size" INTEGER NOT NULL CHECK(persistence_batch_size>0),
"persistence_max_events" INTEGER NOT NULL CHECK(persistence_max_events>0),
"audit_nats_servers" TEXT NOT NULL CHECK(CASE WHEN json_valid(audit_nats_servers) THEN json_type(audit_nats_servers)='array' AND json_array_length(audit_nats_servers)>0 ELSE 0 END),
"audit_stream" TEXT NOT NULL CHECK(audit_stream IS NULL OR length(trim(audit_stream))>0),
"audit_subject" TEXT NOT NULL CHECK(audit_subject IS NULL OR length(trim(audit_subject))>0),
"audit_retry_base_ms" INTEGER NOT NULL CHECK(audit_retry_base_ms>0),
"audit_retry_max_ms" INTEGER NOT NULL CHECK(audit_retry_max_ms>0),
"queue_default_ms" INTEGER NOT NULL CHECK(queue_default_ms>0),
"write_default_ms" INTEGER NOT NULL CHECK(write_default_ms>0),
"connect_ms" INTEGER NOT NULL CHECK(connect_ms>0),
"shutdown_grace_s" INTEGER NOT NULL CHECK(shutdown_grace_s>0),
CHECK(max_pending_global>=max_pending_per_device),
CHECK(reserved_storage_bytes<max_storage_bytes),
CHECK(storage_warning_ratio<admission_stop_ratio AND admission_stop_ratio<=1),
CHECK(audit_retry_max_ms>=audit_retry_base_ms)) STRICT;

-- serv_configuration
CREATE TABLE serv_configuration("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"sqlite_path" TEXT NOT NULL CHECK(sqlite_path IS NULL OR length(trim(sqlite_path))>0),
"backup_root" TEXT NOT NULL CHECK(backup_root IS NULL OR length(trim(backup_root))>0),
"max_request_bytes" INTEGER NOT NULL CHECK(max_request_bytes>0),
"write_timeout_ms" INTEGER NOT NULL CHECK(write_timeout_ms>0),
"max_backup_jobs" INTEGER NOT NULL CHECK(max_backup_jobs>0),
"max_concurrent_queries" INTEGER NOT NULL CHECK(max_concurrent_queries>0),
"page_size" INTEGER NOT NULL CHECK(page_size>0),
"max_workers" INTEGER NOT NULL CHECK(max_workers>0),
CHECK(page_size BETWEEN 1 AND 1000),
CHECK(max_workers BETWEEN 1 AND 256),
CHECK(max_request_bytes BETWEEN 1024 AND 67108864),
CHECK(write_timeout_ms<=120000),
CHECK(max_backup_jobs<=64),
CHECK(max_concurrent_queries<=1024)) STRICT;

-- serv_data_generator
CREATE TABLE serv_data_generator("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"output_max_inflight" INTEGER NOT NULL CHECK(output_max_inflight>0),
"output_grpc_timeout_s" REAL NOT NULL CHECK(output_grpc_timeout_s>0),
"buffer_max_batches" INTEGER NOT NULL CHECK(buffer_max_batches>0),
"max_points_per_batch" INTEGER NOT NULL CHECK(max_points_per_batch>0),
"replay_read_batch_size" INTEGER NOT NULL CHECK(replay_read_batch_size>0),
"diagnose_max_concurrent" INTEGER NOT NULL CHECK(diagnose_max_concurrent>0),
"diagnose_timeout_s" REAL NOT NULL CHECK(diagnose_timeout_s>0),
"diagnose_permit_wait_s" REAL NOT NULL CHECK(diagnose_permit_wait_s>0),
"recording_enabled" INTEGER NOT NULL DEFAULT 0 CHECK(recording_enabled IN (0,1)),
"recording_directory" TEXT NOT NULL CHECK(recording_directory IS NULL OR length(trim(recording_directory))>0),
"metrics_enabled" INTEGER NOT NULL DEFAULT 1 CHECK(metrics_enabled IN (0,1)),
"metrics_sample_s" REAL NOT NULL CHECK(metrics_sample_s>0),
"metrics_window_s" INTEGER NOT NULL CHECK(metrics_window_s>0),
"metrics_retain_s" INTEGER NOT NULL CHECK(metrics_retain_s>0),
"metrics_max_series" INTEGER NOT NULL CHECK(metrics_max_series>0),
CHECK(metrics_retain_s>=metrics_window_s)) STRICT;

-- serv_gateway
CREATE TABLE serv_gateway("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"max_active_rpcs" INTEGER NOT NULL CHECK(max_active_rpcs>0),
"request_max_bytes" INTEGER NOT NULL CHECK(request_max_bytes>0),
"metrics_window_seconds" INTEGER NOT NULL CHECK(metrics_window_seconds>0),
"metrics_collect_interval_ms" INTEGER NOT NULL CHECK(metrics_collect_interval_ms>0)) STRICT;

-- serv_sink
CREATE TABLE serv_sink("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"max_active_rpcs" INTEGER NOT NULL CHECK(max_active_rpcs>0),
"max_request_bytes" INTEGER NOT NULL CHECK(max_request_bytes>0),
"default_deadline_ms" INTEGER NOT NULL CHECK(default_deadline_ms>0),
broker_id TEXT NOT NULL REFERENCES inst_broker(id) ON DELETE RESTRICT,
"realtime_subject" TEXT NOT NULL CHECK(realtime_subject IN ('wh.rt.batch')),
"reliable_subject" TEXT NOT NULL CHECK(reliable_subject IN ('wh.hist.batch')),
"reliable_stream" TEXT NOT NULL CHECK(reliable_stream IS NULL OR length(trim(reliable_stream))>0),
"max_samples_per_batch" INTEGER NOT NULL CHECK(max_samples_per_batch>0),
"max_batch_bytes" INTEGER NOT NULL CHECK(max_batch_bytes>0),
"dead_letter_stream" TEXT NOT NULL CHECK(dead_letter_stream IS NULL OR length(trim(dead_letter_stream))>0),
"dead_letter_subject" TEXT NOT NULL CHECK(dead_letter_subject IS NULL OR length(trim(dead_letter_subject))>0),
"history_storage" TEXT NOT NULL CHECK(history_storage IN ('file','memory')),
"dlq_storage" TEXT NOT NULL CHECK(dlq_storage IN ('file','memory')),
"history_discard" TEXT NOT NULL CHECK(history_discard IN ('new')),
"dlq_discard" TEXT NOT NULL CHECK(dlq_discard IN ('new')),
"dlq_max_bytes" INTEGER NOT NULL CHECK(dlq_max_bytes>0),
"dlq_max_age_seconds" INTEGER NOT NULL CHECK(dlq_max_age_seconds>0),
"connect_timeout_ms" INTEGER NOT NULL CHECK(connect_timeout_ms>0),
"max_reconnect_interval_ms" INTEGER NOT NULL CHECK(max_reconnect_interval_ms>0),
"max_inflight_global" INTEGER NOT NULL CHECK(max_inflight_global>0),
"max_inflight_per_sink" INTEGER NOT NULL CHECK(max_inflight_per_sink>0),
"max_pending_points" INTEGER NOT NULL CHECK(max_pending_points>0),
"io_wait_timeout_ms" INTEGER NOT NULL CHECK(io_wait_timeout_ms>0),
"max_event_records" INTEGER NOT NULL CHECK(max_event_records>0),
"watchdog_interval_ms" INTEGER NOT NULL CHECK(watchdog_interval_ms>0),
"max_deliver" INTEGER NOT NULL CHECK(max_deliver=-1),
"ack_wait_seconds" INTEGER NOT NULL CHECK(ack_wait_seconds>0),
"retry_base_ms" INTEGER NOT NULL CHECK(retry_base_ms>0),
"retry_max_ms" INTEGER NOT NULL CHECK(retry_max_ms>0),
"max_inflight_per_delivery" INTEGER NOT NULL CHECK(max_inflight_per_delivery=1),
"transient_retry_policy" TEXT NOT NULL CHECK(transient_retry_policy IN ('continuous')),
"permanent_error_action" TEXT NOT NULL CHECK(permanent_error_action IN ('dlq')),
"replay_max_inflight" INTEGER NOT NULL CHECK(replay_max_inflight=1),
"replay_max_rate_per_second" INTEGER NOT NULL CHECK(replay_max_rate_per_second>0),
"replay_starvation_alarm_seconds" INTEGER NOT NULL CHECK(replay_starvation_alarm_seconds>0),
"dedup_key" TEXT NOT NULL CHECK(dedup_key IN ('batch_id')),
"metrics_compute_interval_ms" INTEGER NOT NULL CHECK(metrics_compute_interval_ms>0),
"metrics_window_ms" INTEGER NOT NULL CHECK(metrics_window_ms>0),
"supported_window_ms" TEXT NOT NULL CHECK(CASE WHEN json_valid(supported_window_ms) THEN json_type(supported_window_ms)='array' AND json_array_length(supported_window_ms)>0 ELSE 0 END),
"max_time_buckets" INTEGER NOT NULL CHECK(max_time_buckets>0),
"overrun_policy" TEXT NOT NULL CHECK(overrun_policy IN ('skip')),
"config_apply_timeout_ms" INTEGER NOT NULL CHECK(config_apply_timeout_ms>0),
"shutdown_grace_s" INTEGER NOT NULL CHECK(shutdown_grace_s>0),
CHECK(max_inflight_per_sink<=max_inflight_global),
CHECK(retry_max_ms>=retry_base_ms),
CHECK(watchdog_interval_ms BETWEEN 500 AND 60000),
CHECK(max_event_records<=10000),
CHECK(max_samples_per_batch<=10000),
CHECK(max_batch_bytes<=16777216)) STRICT;

-- serv_storage
CREATE TABLE "serv_storage"("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"kafka_sink_id" TEXT NOT NULL REFERENCES inst_sink_ext_kafka("sink_id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"max_active_rpcs" INTEGER NOT NULL CHECK(max_active_rpcs>0),
"kafka_group_id" TEXT NOT NULL CHECK(kafka_group_id IS NULL OR length(trim(kafka_group_id))>0),
"max_poll_records" INTEGER NOT NULL CHECK(max_poll_records>0),
"max_partition_workers" INTEGER NOT NULL CHECK(max_partition_workers>0),
"commit_interval_ms" INTEGER NOT NULL CHECK(commit_interval_ms>0),
"tdengine_hostname" TEXT CHECK(tdengine_hostname IS NULL OR length(trim(tdengine_hostname))>0),
"tdengine_ip" TEXT CHECK(tdengine_ip IS NULL OR length(trim(tdengine_ip))>0),
"tdengine_port" INTEGER NOT NULL CHECK(tdengine_port BETWEEN 1 AND 65535),
"db_precision" TEXT NOT NULL CHECK(db_precision IN ('ms','us','ns')),
"db_duration_days" INTEGER NOT NULL CHECK(db_duration_days>0),
"db_keep_days" INTEGER NOT NULL CHECK(db_keep_days>0),
"db_vgroups" INTEGER NOT NULL CHECK(db_vgroups>0),
"db_buffer_mb" INTEGER NOT NULL CHECK(db_buffer_mb>0),
"db_replica" INTEGER NOT NULL CHECK(db_replica>0),
"db_comp" INTEGER NOT NULL CHECK(db_comp IN (0,1,2)),
"db_cachemodel" TEXT NOT NULL CHECK(db_cachemodel IN ('none','last_row','last_value','both')),
"db_wal_level" INTEGER NOT NULL CHECK(db_wal_level IN (1,2)),
"db_wal_fsync_period_ms" INTEGER NOT NULL CHECK(db_wal_fsync_period_ms>=0),
"max_connections" INTEGER NOT NULL CHECK(max_connections>0),
"max_inflight_sql" INTEGER NOT NULL CHECK(max_inflight_sql>0),
"max_concurrent_ddl" INTEGER NOT NULL CHECK(max_concurrent_ddl>0),
"batch_max_rows" INTEGER NOT NULL CHECK(batch_max_rows>0),
"batch_max_bytes" INTEGER NOT NULL CHECK(batch_max_bytes>0),
"batch_wait_ms" INTEGER NOT NULL CHECK(batch_wait_ms>0),
"buffer_max_rows" INTEGER NOT NULL CHECK(buffer_max_rows>0),
"buffer_max_bytes" INTEGER NOT NULL CHECK(buffer_max_bytes>0),
"writer_count" INTEGER NOT NULL CHECK(writer_count>0),
"write_timeout_ms" INTEGER NOT NULL CHECK(write_timeout_ms>0),
"type_mapping" TEXT NOT NULL CHECK(CASE WHEN json_valid(type_mapping) THEN json_type(type_mapping)='object' ELSE 0 END),
"reconcile_interval_s" INTEGER NOT NULL CHECK(reconcile_interval_s>0),
"cache_max_bytes" INTEGER NOT NULL CHECK(cache_max_bytes>0),
"cache_directory" TEXT NOT NULL CHECK(cache_directory IS NULL OR length(trim(cache_directory))>0),
"query_max_page_size" INTEGER NOT NULL CHECK(query_max_page_size>0),
"query_max_range_days" INTEGER NOT NULL CHECK(query_max_range_days>0),
"query_max_concurrent" INTEGER NOT NULL CHECK(query_max_concurrent>0),
"query_timeout_ms" INTEGER NOT NULL CHECK(query_timeout_ms>0),
"export_root" TEXT NOT NULL CHECK(export_root IS NULL OR length(trim(export_root))>0),
"export_max_jobs" INTEGER NOT NULL CHECK(export_max_jobs>0),
"export_max_bytes" INTEGER NOT NULL CHECK(export_max_bytes>0),
"backup_enabled" INTEGER NOT NULL DEFAULT 0 CHECK(backup_enabled IN (0,1)),
"backup_root" TEXT NOT NULL CHECK(backup_root IS NULL OR length(trim(backup_root))>0),
"backup_max_jobs" INTEGER NOT NULL CHECK(backup_max_jobs>0),
"backup_max_bytes" INTEGER NOT NULL CHECK(backup_max_bytes>0),
"backup_timeout_s" INTEGER NOT NULL CHECK(backup_timeout_s>0),
"retry_initial_ms" INTEGER NOT NULL CHECK(retry_initial_ms>0),
"retry_max_ms" INTEGER NOT NULL CHECK(retry_max_ms>0),
"retry_max_attempts" INTEGER NOT NULL CHECK(retry_max_attempts>=0),
"auto_alter" INTEGER NOT NULL DEFAULT 0 CHECK(auto_alter IN (0,1)),
"allow_retention_shrink" INTEGER NOT NULL DEFAULT 0 CHECK(allow_retention_shrink IN (0,1)),
CHECK(tdengine_hostname IS NOT NULL OR tdengine_ip IS NOT NULL),
CHECK(db_keep_days>=db_duration_days),
CHECK(batch_max_rows<=buffer_max_rows),
CHECK(batch_max_bytes<=buffer_max_bytes),
CHECK(writer_count<=max_connections),
CHECK(retry_max_ms>=retry_initial_ms)) STRICT;

-- serv_storage_farm
CREATE TABLE serv_storage_farm (
            storage_id TEXT NOT NULL REFERENCES serv_storage(id) ON DELETE RESTRICT,
            farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
            PRIMARY KEY(storage_id,farm_id)) STRICT;

```

## 15.16 task_：源表详细结构及完整 DDL（5）

<p class="table-caption">表 15-47 task_：源表详细结构及完整 DDL（5）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `task_collector` | `id` | point_group→pt_group(group), collector_id→serv_collector(id) | 执行 Collector Service 的组/点组采集任务 |
| `task_commander` | `id` | gateway_task_id→task_gateway(id), device_id→inst_device(id), commander_id→serv_commander(id) | gateway_task_id FK，控制对象及目标 Gateway 同 Farm |
| `task_data_generator` | `id` | generator_id→serv_data_generator(id) | Task ID 即场景身份，场景参数在本任务 |
| `task_delivery` | `id` | sink_id→inst_sink(id), point_group→pt_group(group), collector_id→serv_collector(id), sink_service_id→serv_sink(id) | Sink Delivery 关联 Collector 与 inst_sink，四条历史 disabled 必须保持 |
| `task_gateway` | `id` | device_id→inst_device(id), gateway_id→serv_gateway(id) | 协议 Server Task，设备与 Gateway Service 必须同 Farm |


### 15.16.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

#### 15.16.1.1 `task_collector`

<p class="table-caption">表 15-48 task_collector 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `collector_id` | `TEXT` | 是 | FK | `—` | 采集服务引用 |
| `device_group` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_group` | `TEXT` | 是 | FK | `—` | 测点分组 |
| `interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.16.1.2 `task_commander`

<p class="table-caption">表 15-49 task_commander 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `commander_id` | `TEXT` | 是 | FK | `—` | 引用 serv_commander 的关联资源 |
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `gateway_task_id` | `TEXT` | 是 | FK | `—` | 引用 task_gateway 的关联资源 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.16.1.3 `task_data_generator`

<p class="table-caption">表 15-50 task_data_generator 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `generator_id` | `TEXT` | 是 | FK | `—` | 生成服务引用 |
| `scenario` | `TEXT` | 是 | — | `—` | 生成场景配置 |
| `model_parameters` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.16.1.4 `task_delivery`

<p class="table-caption">表 15-51 task_delivery 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `sink_service_id` | `TEXT` | 是 | FK | `—` | 引用 serv_sink 的关联资源 |
| `collector_id` | `TEXT` | 是 | FK | `—` | 采集服务引用 |
| `device_group` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_group` | `TEXT` | 否 | FK | `—` | 测点分组 |
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `data_level` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `delivery_mode` | `TEXT` | 是 | — | `—` | 实时或可靠通道 |
| `policy` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `period_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `absolute_threshold` | `REAL` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `relative_threshold` | `REAL` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_age_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_base_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_max_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `dead_letter_subject` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `target_mappings` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

#### 15.16.1.5 `task_gateway`

<p class="table-caption">表 15-52 task_gateway 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `gateway_id` | `TEXT` | 是 | FK | `—` | 网关服务引用 |
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `listen_host` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `listen_port` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `control` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

```sql
-- task_collector
CREATE TABLE "task_collector" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL,
 point_group TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
 interval_ms INTEGER NOT NULL CHECK(interval_ms>0),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(collector_id,device_group,point_group)
) STRICT;

-- task_commander
CREATE TABLE "task_commander" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 commander_id TEXT NOT NULL REFERENCES serv_commander(id) ON DELETE RESTRICT,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 gateway_task_id TEXT NOT NULL REFERENCES task_gateway(id) ON DELETE RESTRICT,
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(commander_id,device_id)
 ) STRICT;

-- task_data_generator
CREATE TABLE "task_data_generator" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 generator_id TEXT NOT NULL REFERENCES serv_data_generator(id) ON DELETE RESTRICT,
 scenario TEXT NOT NULL CHECK(json_valid(scenario) AND json_type(scenario)='object'),
 model_parameters TEXT NOT NULL CHECK(json_valid(model_parameters) AND json_type(model_parameters)='object'),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(generator_id,scenario)
 ) STRICT;

-- task_delivery
CREATE TABLE "task_delivery" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 sink_service_id TEXT NOT NULL REFERENCES serv_sink(id) ON DELETE RESTRICT,
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL,
 point_group TEXT REFERENCES pt_group("group") ON DELETE RESTRICT,
 sink_id TEXT NOT NULL REFERENCES inst_sink(id) ON DELETE RESTRICT,
 data_level TEXT NOT NULL CHECK(data_level IN ('raw','protocol','business')),
 delivery_mode TEXT NOT NULL CHECK(delivery_mode IN ('realtime','reliable')),
 policy TEXT CHECK(policy IN('periodic','on_change','change_with_heartbeat')),
 period_ms INTEGER CHECK(period_ms>0),
 absolute_threshold REAL CHECK(absolute_threshold>=0),
 relative_threshold REAL CHECK(relative_threshold>=0),
 max_age_ms INTEGER CHECK(max_age_ms>0),
 retry_base_ms INTEGER CHECK(retry_base_ms>0),
 retry_max_ms INTEGER CHECK(retry_max_ms>=retry_base_ms),
 dead_letter_subject TEXT,
 target_mappings TEXT CHECK(target_mappings IS NULL OR (json_valid(target_mappings) AND json_type(target_mappings)='array')),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 CHECK(enabled=0 OR (point_group IS NOT NULL AND point_group!='unclassified')),
 CHECK((delivery_mode='realtime' AND policy IS NOT NULL AND period_ms IS NOT NULL) OR (delivery_mode='reliable' AND policy IS NULL AND period_ms IS NULL)),
 CHECK((delivery_mode='realtime' AND retry_base_ms IS NULL AND retry_max_ms IS NULL) OR delivery_mode='reliable')
) STRICT;

-- task_gateway
CREATE TABLE "task_gateway" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 gateway_id TEXT NOT NULL REFERENCES serv_gateway(id) ON DELETE RESTRICT,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 listen_host TEXT NOT NULL CHECK(length(trim(listen_host))>0),
 listen_port INTEGER NOT NULL CHECK(listen_port BETWEEN 1 AND 65535),
 control TEXT NOT NULL CHECK(json_valid(control) AND json_type(control)='object'),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(gateway_id,device_id), UNIQUE(gateway_id,listen_host,listen_port)
 ) STRICT;

```

## 15.17 Views：完整 View 查询定义（17）

<p class="table-caption">表 15-53 Views：完整 View 查询定义（17）</p>

| View | 分类 | 读取用途 |
|---|---|---|
| `dev_farm_view` | dev | 实体与协议关联信息 |
| `inst_device_view` | inst | 实体与协议关联信息 |
| `inst_sink_view` | inst | 实体与协议关联信息 |
| `pt_table_view` | pt | 实体与协议关联信息 |
| `serv_collector_view` | serv | 单 Service 一行 |
| `serv_commander_view` | serv | 单 Service 一行 |
| `serv_configuration_view` | serv | 单 Service 一行 |
| `serv_data_generator_view` | serv | 单 Service 一行 |
| `serv_gateway_view` | serv | 单 Service 一行 |
| `serv_sink_view` | serv | 单 Service 一行 |
| `serv_storage_farm_view` | serv | 多行明细，单读事务组合 |
| `serv_storage_view` | serv | 单 Service 一行 |
| `task_collector_view` | task | 多行明细，单读事务组合 |
| `task_commander_view` | task | 多行明细，单读事务组合 |
| `task_data_generator_view` | task | 多行明细，单读事务组合 |
| `task_delivery_view` | task | 多行明细，单读事务组合 |
| `task_gateway_view` | task | 多行明细，单读事务组合 |

```sql
-- dev_farm_view
CREATE VIEW dev_farm_view AS
            SELECT f.id AS farm_id, f.name AS farm_name, f.enabled,
            count(d.id) AS device_count,
            count(CASE WHEN d.enabled=1 THEN 1 END) AS enabled_device_count
            FROM dev_farm f LEFT JOIN inst_device d ON d.farm_id=f.id
            GROUP BY f.id;

-- inst_device_view
CREATE VIEW inst_device_view AS
            SELECT d.*, f.name AS farm_name,m.device_type,m.point_table_name
            FROM inst_device d JOIN dev_farm f ON f.id=d.farm_id
            JOIN dev_model m ON m.id=d.model_id;

-- inst_sink_view
CREATE VIEW inst_sink_view AS SELECT s.id AS sink_id,s.target_type,s.hostname,s.ip,s.port,s.enabled,k.bootstrap_servers,k.topic,k.acks,k.enable_idempotence,k.write_timeout_ms AS kafka_write_timeout_ms,k.key_field,k.business_duplicate_policy,k.dedup_identity_fields,r.db_index,r.key_prefix,r.write_timeout_ms AS redis_write_timeout_ms,g.gateway_id,g.write_timeout_ms AS gateway_write_timeout_ms,g.lease_ms,g.max_batch_size,b.unit_id,b.register_start,b.value_encoding,b.quality_register_start,b.quality_encoding,b.quality_codes,b.write_timeout_ms AS modbus_write_timeout_ms,s.description FROM inst_sink s LEFT JOIN inst_sink_ext_kafka k ON k.sink_id=s.id AND s.target_type='kafka' LEFT JOIN inst_sink_ext_redis r ON r.sink_id=s.id AND s.target_type='redis' LEFT JOIN inst_sink_ext_gateway g ON g.sink_id=s.id AND s.target_type='gateway' LEFT JOIN inst_sink_ext_modbus b ON b.sink_id=s.id AND s.target_type='modbus_tcp';

-- pt_table_view
CREATE VIEW pt_table_view AS
SELECT m.table_name AS table_name,p.name AS point_name,p.set_id AS point_set_id,p.protocol,p.raw_dtype,b.dtype,
 p.business_point_name,p.raw_unit,b.unit,u.symbol AS unit_symbol,
 p.scale,p.offset,p.description,(SELECT group_concat(g."group",',') FROM (SELECT "group" FROM pt_point_group WHERE point_name=p.name AND point_set_id=p.set_id ORDER BY "group") g) AS point_groups,dt.size AS raw_size,
 a.symbol,a.index_group,a.index_offset,
 mb.register_type,mb.address,mb.count,mb.slave_id,
 ie.ca,ie.ioa,ie.type AS type_name,it.code AS type_code,ie.command_mode,ie.confirmation
FROM pt_member m
JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id
JOIN pt_business_point b ON b.name=p.business_point_name
JOIN meta_unit u ON u.unit=b.unit
JOIN meta_protocol_datatype dt ON dt.protocol=p.protocol AND dt.raw_dtype=p.raw_dtype
LEFT JOIN pt_point_ext_ads a ON a.point_name=p.name AND a.point_set_id=p.set_id
LEFT JOIN pt_point_ext_modbus mb ON mb.point_name=p.name AND mb.point_set_id=p.set_id
LEFT JOIN pt_point_ext_iec104 ie ON ie.point_name=p.name AND ie.point_set_id=p.set_id
LEFT JOIN meta_iec104_type it ON it.name=ie.type;

-- serv_collector_view
CREATE VIEW serv_collector_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_collector s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_commander_view
CREATE VIEW serv_commander_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_commander s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_configuration_view
CREATE VIEW serv_configuration_view AS SELECT s.* FROM serv_configuration s;

-- serv_data_generator_view
CREATE VIEW serv_data_generator_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_data_generator s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_gateway_view
CREATE VIEW serv_gateway_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_gateway s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_sink_view
CREATE VIEW serv_sink_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_sink s JOIN dev_farm f ON f.id=s.farm_id;

-- serv_storage_farm_view
CREATE VIEW serv_storage_farm_view AS
            SELECT sf.storage_id,sf.farm_id,f.name AS farm_name,
            f.enabled AS farm_enabled, s.enabled AS storage_enabled,
            (f.enabled=1 AND s.enabled=1) AS accept_new_data
            FROM serv_storage_farm sf
            JOIN dev_farm f ON f.id=sf.farm_id
            JOIN serv_storage s ON s.id=sf.storage_id;

-- serv_storage_view
CREATE VIEW serv_storage_view AS SELECT s.* FROM serv_storage s;

-- task_collector_view
CREATE VIEW task_collector_view AS
            SELECT t.*,c.farm_id,f.name AS farm_name,f.enabled AS farm_enabled,
            c.enabled AS service_enabled,
            (f.enabled=1 AND c.enabled=1 AND t.enabled=1) AS effective_enabled
            FROM task_collector t JOIN serv_collector c ON c.id=t.collector_id
            JOIN dev_farm f ON f.id=c.farm_id;

-- task_commander_view
CREATE VIEW task_commander_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            g.gateway_id AS gateway_service_id
            FROM task_commander t JOIN serv_commander s ON s.id=t.commander_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN task_gateway g ON g.id=t.gateway_task_id;

-- task_data_generator_view
CREATE VIEW task_data_generator_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled
            FROM task_data_generator t JOIN serv_data_generator s ON s.id=t.generator_id
            JOIN dev_farm f ON f.id=s.farm_id;

-- task_delivery_view
CREATE VIEW task_delivery_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,
            s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            k.target_type FROM task_delivery t
            JOIN serv_sink s ON s.id=t.sink_service_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_sink k ON k.id=t.sink_id;

-- task_gateway_view
CREATE VIEW task_gateway_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            d.protocol AS device_protocol FROM task_gateway t
            JOIN serv_gateway s ON s.id=t.gateway_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_device d ON d.id=t.device_id;

```

## 15.18 Trigger：完整约束定义（56）

Trigger 只实现实际定义过的物理约束。不能把应用层跨 Farm/协议类型/完整性验证当作数据库已严格实现；必须审查触发器是否覆盖 INSERT、UPDATE 和相关外键字段变更。

```sql
-- dev_model_update_guard
CREATE TRIGGER dev_model_update_guard BEFORE UPDATE OF point_table_name ON dev_model
 WHEN EXISTS(SELECT 1 FROM inst_device WHERE model_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'model referenced by device'); END;

-- inst_dev_ext_ads_insert_guard
CREATE TRIGGER inst_dev_ext_ads_insert_guard BEFORE INSERT ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_ads_update_guard
CREATE TRIGGER inst_dev_ext_ads_update_guard BEFORE UPDATE ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_iec104_insert_guard
CREATE TRIGGER inst_dev_ext_iec104_insert_guard BEFORE INSERT ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_iec104_update_guard
CREATE TRIGGER inst_dev_ext_iec104_update_guard BEFORE UPDATE ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_modbus_insert_guard
CREATE TRIGGER inst_dev_ext_modbus_insert_guard BEFORE INSERT ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_dev_ext_modbus_update_guard
CREATE TRIGGER inst_dev_ext_modbus_update_guard BEFORE UPDATE ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;

-- inst_device_scope_insert
CREATE TRIGGER inst_device_scope_insert
                BEFORE INSERT ON inst_device BEGIN
                SELECT RAISE(ABORT,'device/farm group mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM dev_group g WHERE g.farm_id=NEW.farm_id AND g."group"=NEW."group");
                END;

-- inst_device_scope_update
CREATE TRIGGER inst_device_scope_update
                BEFORE UPDATE ON inst_device BEGIN
                SELECT RAISE(ABORT,'device/farm group mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM dev_group g WHERE g.farm_id=NEW.farm_id AND g."group"=NEW."group");
                END;

-- inst_sink_ext_gateway_insert_guard
CREATE TRIGGER inst_sink_ext_gateway_insert_guard BEFORE INSERT ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_gateway_update_guard
CREATE TRIGGER inst_sink_ext_gateway_update_guard BEFORE UPDATE ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_kafka_insert_guard
CREATE TRIGGER inst_sink_ext_kafka_insert_guard BEFORE INSERT ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_kafka_update_guard
CREATE TRIGGER inst_sink_ext_kafka_update_guard BEFORE UPDATE ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_modbus_insert_guard
CREATE TRIGGER inst_sink_ext_modbus_insert_guard BEFORE INSERT ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_modbus_update_guard
CREATE TRIGGER inst_sink_ext_modbus_update_guard BEFORE UPDATE ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_redis_insert_guard
CREATE TRIGGER inst_sink_ext_redis_insert_guard BEFORE INSERT ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_ext_redis_update_guard
CREATE TRIGGER inst_sink_ext_redis_update_guard BEFORE UPDATE ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;

-- inst_sink_kind_guard
CREATE TRIGGER inst_sink_kind_guard BEFORE UPDATE OF target_type ON inst_sink
 WHEN NEW.target_type!=OLD.target_type
 BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM "inst_sink_ext_kafka" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_redis" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_gateway" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_modbus" WHERE sink_id=OLD.id)
 THEN RAISE(ABORT,'sink extension exists') END; END;

-- meta_protocol_dtype_guard
CREATE TRIGGER meta_protocol_dtype_guard BEFORE UPDATE ON "meta_protocol_datatype" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE protocol=OLD.protocol AND raw_dtype=OLD.raw_dtype) THEN RAISE(ABORT,'referenced protocol dtype') END;END;

-- meta_unit_update_guard
CREATE TRIGGER meta_unit_update_guard BEFORE UPDATE OF quantity,symbol,scale_to_base,offset_to_base,unit ON "meta_unit" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE raw_unit=OLD.unit) OR EXISTS(SELECT 1 FROM pt_business_point WHERE unit=OLD.unit) OR EXISTS(SELECT 1 FROM "meta_quantity" WHERE base_unit=OLD.unit) THEN RAISE(ABORT,'referenced Unit') END;END;

-- pt_business_point_update_guard
CREATE TRIGGER pt_business_point_update_guard BEFORE UPDATE OF dtype,unit,name ON pt_business_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE business_point_name=OLD.name) THEN RAISE(ABORT,'referenced BusinessPoint') END;END;

-- pt_member_ads_guard
CREATE TRIGGER pt_member_ads_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='ads' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_ads" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing ADS extension'); END;

-- pt_member_extension_update_guard
CREATE TRIGGER pt_member_extension_update_guard BEFORE UPDATE ON pt_member BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_point p WHERE p.name=NEW.point_name AND p.set_id=NEW.point_set_id AND ((p.protocol='ads' AND EXISTS(SELECT 1 FROM "pt_point_ext_ads" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='modbus' AND EXISTS(SELECT 1 FROM "pt_point_ext_modbus" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='iec104' AND EXISTS(SELECT 1 FROM "pt_point_ext_iec104" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)))) THEN RAISE(ABORT,'missing protocol extension') END; END;

-- pt_member_iec_guard
CREATE TRIGGER pt_member_iec_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='iec104' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_iec104" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing IEC104 extension'); END;

-- pt_member_insert_guard
CREATE TRIGGER pt_member_insert_guard BEFORE INSERT ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name) THEN RAISE(ABORT,'duplicate business point in table') END;
END;

-- pt_member_modbus_guard
CREATE TRIGGER pt_member_modbus_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='modbus' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_modbus" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing Modbus extension'); END;

-- pt_member_update_guard
CREATE TRIGGER pt_member_update_guard BEFORE UPDATE ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name AND m.rowid<>OLD.rowid) THEN RAISE(ABORT,'duplicate business point in table') END;
END;

-- pt_point_delete_guard
CREATE TRIGGER pt_point_delete_guard BEFORE DELETE ON pt_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member WHERE point_name=OLD.name AND point_set_id=OLD.set_id) THEN RAISE(ABORT,'referenced Point') END;END;

-- pt_point_ext_ads_guard
CREATE TRIGGER pt_point_ext_ads_guard BEFORE INSERT ON "pt_point_ext_ads" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong ADS protocol');END;

-- pt_point_ext_ads_protect_delete
CREATE TRIGGER pt_point_ext_ads_protect_delete BEFORE DELETE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_ads_protect_update
CREATE TRIGGER pt_point_ext_ads_protect_update BEFORE UPDATE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_ads_update_protocol_guard
CREATE TRIGGER pt_point_ext_ads_update_protocol_guard BEFORE UPDATE ON pt_point_ext_ads WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;

-- pt_point_ext_iec104_guard
CREATE TRIGGER pt_point_ext_iec104_guard BEFORE INSERT ON "pt_point_ext_iec104" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong IEC104 protocol');END;

-- pt_point_ext_iec104_protect_delete
CREATE TRIGGER pt_point_ext_iec104_protect_delete BEFORE DELETE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_iec104_protect_update
CREATE TRIGGER pt_point_ext_iec104_protect_update BEFORE UPDATE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_iec104_update_protocol_guard
CREATE TRIGGER pt_point_ext_iec104_update_protocol_guard BEFORE UPDATE ON pt_point_ext_iec104 WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;

-- pt_point_ext_modbus_guard
CREATE TRIGGER pt_point_ext_modbus_guard BEFORE INSERT ON "pt_point_ext_modbus" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong Modbus protocol');END;

-- pt_point_ext_modbus_protect_delete
CREATE TRIGGER pt_point_ext_modbus_protect_delete BEFORE DELETE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_modbus_protect_update
CREATE TRIGGER pt_point_ext_modbus_protect_update BEFORE UPDATE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;

-- pt_point_ext_modbus_update_protocol_guard
CREATE TRIGGER pt_point_ext_modbus_update_protocol_guard BEFORE UPDATE ON pt_point_ext_modbus WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;

-- pt_point_update_guard
CREATE TRIGGER pt_point_update_guard BEFORE UPDATE OF name,set_id,protocol,raw_dtype,business_point_name,raw_unit,scale,offset,description ON pt_point BEGIN SELECT RAISE(ABORT,'Point immutable'); END;

-- pt_table_protocol_guard
CREATE TRIGGER pt_table_protocol_guard BEFORE UPDATE OF protocol ON pt_table WHEN NEW.protocol<>OLD.protocol AND (EXISTS(SELECT 1 FROM pt_member WHERE table_name=OLD.name) OR EXISTS(SELECT 1 FROM dev_model WHERE point_table_name=OLD.name)) BEGIN SELECT RAISE(ABORT,'referenced PointTable protocol'); END;

-- serv_commander_nats_urls_insert_guard
CREATE TRIGGER serv_commander_nats_urls_insert_guard BEFORE INSERT ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.audit_nats_servers) j WHERE j.type!='text' OR j.value NOT LIKE 'nats://%') OR (SELECT count(*) FROM json_each(NEW.audit_nats_servers))!=(SELECT count(DISTINCT value) FROM json_each(NEW.audit_nats_servers))
BEGIN SELECT RAISE(ABORT, 'serv_commander: nats_urls'); END;

-- serv_commander_nats_urls_update_guard
CREATE TRIGGER serv_commander_nats_urls_update_guard BEFORE UPDATE ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.audit_nats_servers) j WHERE j.type!='text' OR j.value NOT LIKE 'nats://%') OR (SELECT count(*) FROM json_each(NEW.audit_nats_servers))!=(SELECT count(DISTINCT value) FROM json_each(NEW.audit_nats_servers))
BEGIN SELECT RAISE(ABORT, 'serv_commander: nats_urls'); END;

-- serv_storage_type_mapping_insert_guard
CREATE TRIGGER serv_storage_type_mapping_insert_guard BEFORE INSERT ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;

-- serv_storage_type_mapping_update_guard
CREATE TRIGGER serv_storage_type_mapping_update_guard BEFORE UPDATE ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;

-- task_collector_scope_insert
CREATE TRIGGER task_collector_scope_insert
                BEFORE INSERT ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;

-- task_collector_scope_update
CREATE TRIGGER task_collector_scope_update
                BEFORE UPDATE ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;

-- task_commander_scope_insert
CREATE TRIGGER task_commander_scope_insert
                BEFORE INSERT ON task_commander BEGIN
                SELECT RAISE(ABORT,'commander/gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_commander c JOIN task_gateway t ON t.id=NEW.gateway_task_id
                JOIN serv_gateway g ON g.id=t.gateway_id AND g.farm_id=c.farm_id
                JOIN inst_device d ON d.id=t.device_id AND d.farm_id=c.farm_id
                WHERE c.id=NEW.commander_id AND d.id=NEW.device_id);
                END;

-- task_commander_scope_update
CREATE TRIGGER task_commander_scope_update
                BEFORE UPDATE ON task_commander BEGIN
                SELECT RAISE(ABORT,'commander/gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_commander c JOIN task_gateway t ON t.id=NEW.gateway_task_id
                JOIN serv_gateway g ON g.id=t.gateway_id AND g.farm_id=c.farm_id
                JOIN inst_device d ON d.id=t.device_id AND d.farm_id=c.farm_id
                WHERE c.id=NEW.commander_id AND d.id=NEW.device_id);
                END;

-- task_data_generator_scope_insert
CREATE TRIGGER task_data_generator_scope_insert
                BEFORE INSERT ON task_data_generator BEGIN
                SELECT RAISE(ABORT,'scenario id must be task id')
                WHERE json_type(NEW.scenario,'$.id') IS NOT NULL;
                END;

-- task_data_generator_scope_update
CREATE TRIGGER task_data_generator_scope_update
                BEFORE UPDATE ON task_data_generator BEGIN
                SELECT RAISE(ABORT,'scenario id must be task id')
                WHERE json_type(NEW.scenario,'$.id') IS NOT NULL;
                END;

-- task_delivery_scope_insert
CREATE TRIGGER task_delivery_scope_insert
                BEFORE INSERT ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND NEW.delivery_mode=c.delivery_mode
                  AND s.broker_id=c.broker_id);
                END;

-- task_delivery_scope_update
CREATE TRIGGER task_delivery_scope_update
                BEFORE UPDATE ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND NEW.delivery_mode=c.delivery_mode
                  AND s.broker_id=c.broker_id);
                END;

-- task_gateway_scope_insert
CREATE TRIGGER task_gateway_scope_insert
                BEFORE INSERT ON task_gateway BEGIN
                SELECT RAISE(ABORT,'gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_gateway g JOIN inst_device d ON g.farm_id=d.farm_id
                WHERE g.id=NEW.gateway_id AND d.id=NEW.device_id);
                END;

-- task_gateway_scope_update
CREATE TRIGGER task_gateway_scope_update
                BEFORE UPDATE ON task_gateway BEGIN
                SELECT RAISE(ABORT,'gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_gateway g JOIN inst_device d ON g.farm_id=d.farm_id
                WHERE g.id=NEW.gateway_id AND d.id=NEW.device_id);
                END;

```



**Gateway 角色归属约束**：`serv_gateway` 与 `task_gateway` 记录 Service/Task/Device 及其监听地址，不另外引入内容重复、可能漂移的 `G1/G2` 角色列。G1/G2 角色由正式 `deploy/compose.yaml` 的服务实例标识（`G1_SERVICE_ID`、`G2_SERVICE_ID`）及各自独占的 `plant_control`、`device_field` 外部工业网络绑定确定：两标识不得相同，每个 Task 的 `gateway_id` 必须关联对应 Service，监听 IP 必须归属于该角色工业网络，交叉角色配置必须在启动前被拒绝。Configuration 的数据库 FK/一致性校验负责服务、Task、Farm、设备引用闭合；只有部署/CLI 可见工业网络和服务身份，应由其负责最终 G1/G2 角色校验，不能要求仅有 SQLite 的 Configuration 自行判断现场网络。正式 DEP-UC-002 与部署预检专用 DEP-UC-008 必须负向验证角色交换、错网段、同标识和非法 Task 绑定；DEP-UC-004 专注手动 Compose 与 CLI 的正向等价性。设计不增加冗余角色字段，也不宣称现行 Schema 已含角色。