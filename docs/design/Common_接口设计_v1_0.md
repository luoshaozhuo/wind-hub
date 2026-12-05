<h1 class="title">Common 接口设计</h1>

<p class="subtitle">v1_0 · 20261205</p>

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
  - 1.1 字体约定
  - 1.2 绘图约定
  - 1.3 公式约定
  - 1.4 代码约定
- 2. 软件设计指导原则与编制方法
  - 2.1 总则与适用范围
  - 2.2 章节选择与裁剪规则
  - 2.3 原始需求的统一六小节结构
  - 2.4 图、表、公式优先的全文表达规则
  - 2.5 4+1 架构视图与专项章节
  - 2.6 使用场景、异常及测试全覆盖规则
  - 2.7 修订及一致性检查
- 3. 软件需求
  - 3.1 原始需求
  - 3.2 功能需求
  - 3.3 性能需求
  - 3.4 可靠性需求
  - 3.5 安全需求
  - 3.6 横切能力需求
- 4. 用例视图
  - 4.1 系统边界
  - 4.2 业务用例
- 5. 逻辑视图
  - 5.1 逻辑组件和职责
- 7. 开发视图
  - 7.1 契约源码与生成物目录
- 9. 对外接口与通信契约
  - 9.1 CommonService 接口全集
  - 9.2 完整服务定义
  - 9.3 现有六项公共消息结构
  - 9.4 配置查询与重新加载消息结构
  - 9.5 公共接口错误与空数据规则
  - 9.6 配置应用交互
- 10. 专题技术设计
  - 10.1 Protobuf 契约与代码生成
- 14. 测试与验收
  - 14.1 用例和接口追溯
  - 14.2 Proto 与生成物一致性
  - 14.3 完成与验收口径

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

---

# 2. 软件设计指导原则与编制方法

## 2.1 总则与适用范围

软件设计由需求驱动，以可实现、可验证、可维护为原则。以**图形表达结构与流程、表格表达契约与比较、公式表达定量关系**为首选；自然段用于定义上下文、解释推理以及说明图表无法明确的因果与边界。**不以图表数量作为设计质量指标**：只有有助于精确定义行为、数据和约束时才绘制，不绘制重复同一信息的图。

| 原则 | 编制要求 | 应优先采用的表达 |
|---|---|---|
| 先问题后方案 | 先说明用户目标、输入、输出及限制，再设计组件和算法 | 基本信息表、上下文图 |
| 单一规范定义 | 同一状态、符号、接口、参数仅在一个章节规范定义，其他章节引用 | 契约表、交叉引用 |
| 简单、安全、高效 | 不建立无必要的抽象、任务或持久化；失败和边界必须可判定 | 规则表、状态图 |
| 可追溯 | 原始需求→用例→技术契约→测试与证据 | 追溯矩阵 |
| 源码与文档区分 | 目标设计与已实现现状分别标记；不得假定示例已实现 | 现状/目标/待核验栏 |
| 表达紧凑 | 用图表、公式取代重复大段描述；图表后只补重要边界 | Mermaid、Markdown 表、LaTeX |

### 2.1.1 规范与版本优先级

派生设计应读取实际仓库中最新的《符号体系.md》《软件系统建模图形与表达规范.md》《Python代码规范.md》以及适用的软件设计基准、正式 Contracts。若存在冲突，先列出差异与裁决；不得私自改写已冻结外部接口、切换数学符号或把历史文档描述视为现行事实。

## 2.2 章节选择与裁剪规则

**同一项目内第一、二章原则上固定**，第三章之后是参考架构，不是固定数量：可以合并、删除不适用章节，也可以增加专项章节。裁剪依据是职责与可验证性，而非保持 14 章外形。具有算法的系统可在第十章设置算法专题；数据服务可在第十章设置数据模型、存储、查询专题；无复杂进程模型则简化进程视图；无外部部署职责时简化部署视图。

| 类别 | 处理规则 |
|---|---|
| 必要内容 | 系统边界、需求、业务场景、关键设计、接口/数据契约、异常与恢复、验收依据均应可定位；允许分散在不同章节并建立引用 |
| 按需章节 | 算法、数据库、进程并发、部署、性能预算、协议适配等，仅在确有独立设计对象时设置 |
| 重复章节 | 合并或改为章节引用，不同时维护两份可冲突的状态枚举、配置定义或算法 |
| 章节增补 | 新增章节前明确其特有对象、与已有章节的分工及验收价值 |
| 编号 | 修改章节结构后统一重新编号图、表、公式及全部交叉引用 |

### 2.2.1 Port–Adapter 开发目录适用规则

采用 Port–Adapter（端口—适配器）架构的模块，优先参考第 7.1 节的标准目录。该目录表达**职责归属和静态依赖**，不代表必须创建所有子目录或类；未采用 Port–Adapter 架构的模块可采用与自身复杂度匹配的其他结构，并在开发视图说明选择依据。

| 层次 | 必须保持的边界 | 裁剪依据 |
|---|---|---|
| `domain` | 实体、值对象、领域规则不依赖传输、数据库与具体技术框架 | 没有独立领域模型时可简化，但领域不变量仍应有明确归属 |
| `application` | 编排用例，调用领域规则，通过 `ports` 描述对外部资源的需求 | 小型模块可合并 `use_cases` 与 `services`，不制造空抽象 |
| `infrastructure` | Inbound 转换外部请求，Outbound 实现应用端口；持久化与配置解析属技术实现 | 未用到持久化或专用配置解析时省去对应目录 |
| `bootstrap.py` | 集中装配真实适配器与应用用例 | 单文件简单装配亦可；不得令领域层自行创建外部 SDK Client |
| `main.py` | 进程入口与生命周期交接 | 仅独立进程需要；作为库被调用时可以省略 |

依赖只允许指向内部稳定抽象：`infrastructure` 实现 `application/ports`，`application` 使用 `domain`；`domain` 不反向依赖 `application` 或 `infrastructure`。跨模块复用优先选择已有 Core 与 Contracts，避免项目内重复实现。

## 2.3 原始需求的统一六小节结构
每项原始需求 `UR-xx` 按下列 **六节**描述，与 EnergyManager 设计形式一致。小节不得因内容简单而完全丢失：无适用项可说明“无”或“由公共章节统一定义”，不必制造空表或空图。

| 小节 | 内容要点 | 优先表达形式 |
|---|---|---|
| **基本信息与触发方式** | 请求方、触发方式、输入、反馈、目标方、业务输出；反馈与业务输出区分 | **字段-内容纵向表**，沿用 Commander 形式 |
| **业务流程** | 触发、校验、主要处理、判断、输出及典型失败出口 | Mermaid Flowchart 或适用活动图 |
| **业务规则** | 优先级、算法、计算、状态转换、数据处理、确定性边界 | **Mermaid、表格、LaTeX 公式**；少量解释文字 |
| **关键约束** | 性能、容量、可靠性、安全、资源、时效性、可观测性 | 可核验约束表（有单位、条件和判据） |
| **可配置参数** | 配置符号、字段、粒度、类型/单位、取值域、默认值、生效方式 | 统一参数表；没有参数时注明“无专属配置” |
| **异常及处理** | 异常分类、判定条件、处置、业务影响、恢复条件及稳定异常 ID | **带“类型”列的异常矩阵**；逐行关联第 4 章 UC 分支 |

### 2.3.1 触发方式与基本信息

请求方 `Requester` 是发起业务请求的外部角色；周期触发或内部事件触发可记为“不适用（自动触发）”，但必须注明数据源。`Response` 是给请求方的反馈，`Output` 是发往目标方的业务输出，不得混淆。触发方式可组合：`Message`（消息）、`Periodic`（周期）、`API`（接口）、`State`（状态变更）、`Lifecycle`（启停/配置生效）。

**标准表格示例（仅说明写法，非正式需求）：**

<p class="table-caption">表 2-1 原始需求基本信息示例</p>

| 字段 | 内容 |
|---|---|
| Requester | 控制系统；周期自动执行时为“不适用（自动触发）” |
| Trigger | `API`：收到授权目标；`Periodic`：到达控制周期 |
| Input | 目标值、测量值、有效性、时标及已生效配置 |
| Response | 请求是否受理、错误原因；周期任务无同步反馈 |
| Destination | 下游控制执行服务 |
| Output | 带有效性、时标与关联标识的控制设定值 |

### 2.3.2 业务流程与业务规则如何分工

业务流程图回答“**何时触发、如何分支、何时输出或拒绝**”；业务规则回答“**怎么算、怎么判定、边界与状态如何定义**”。流程图中的预定义过程节点可以指向业务规则，不要将同一流程再写一遍文字。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["控制周期触发"]) --> B[/"读取本轮输入快照"/]
    B --> C{"输入与授权有效？"}
    C -->|是| D[["计算控制目标"]]
    D --> E[/"输出目标、有效标志及关联标识"/]
    C -->|否| F[/"报告本轮无有效目标及原因"/]
    E --> G(["本轮结束"])
    F --> G
```

<p class="figure-caption">图 2-1 业务流程示例（非正式算法）</p>

业务规则优先用可检验的公式和规则表表达。以下仅演示表述形式，**数学符号必须在实际项目中按规范重新确认**。

$$
P_{\mathrm{ctrl}}=P_{\mathrm{meas}}+K_p\left(P_{\mathrm{ref}}-P_{\mathrm{meas}}\right)
$$

<p class="formula-caption">式（2-1）比例控制计算示例</p>

式中，$P_{\mathrm{ctrl}}$ 为控制目标，$P_{\mathrm{meas}}$ 为同一控制周期采用的有效测量功率，$P_{\mathrm{ref}}$ 为参考功率，$K_p$ 为无量纲比例系数。所有功率单位一致；输入无效时不得把默认数值零作为有效控制结果。

<p class="table-caption">表 2-2 控制规则示例</p>

| 条件 | 规则 | 输出语义 |
|---|---|---|
| 测量与目标均有效 | 计算式（2-1） | 有效目标 |
| 目标过期 | 不采用旧目标进行新计算 | 目标无效，包含原因码 |
| 控制未授权 | 不生成新下发请求 | 拒绝或本轮禁用 |

### 2.3.2.1 业务规则中数学表达的标准样式

**规则结构**采用“规则编号与适用条件 → 物理含义及数学定义 → 独立公式 → 符号定义表 → 边界及算例”。不要把完整数学定义塞进一个表格单元格，复杂公式应在表格外居中显示。以下是通用示例，不构成任何项目的实际控制算法。

<p class="table-caption">表 2-3 数学规则定义示例</p>

| 规则 | 适用条件 | 数学描述 | 结果 |
|---|---|---|---|
| BR-01 | 目标、测量和上下限均有效 | 按式（2-2）形成有界控制量 | 有效控制目标 |
| BR-02 | 下限大于上限 | 数学问题不可行，拒绝计算 | 无效结果及错误原因 |

**BR-01：带约束的控制目标。** 先计算原始目标，再将其限定在允许区间内：

$$
P_{\mathrm{raw}}=P_{\mathrm{meas}}+K_p(P_{\mathrm{ref}}-P_{\mathrm{meas}})
$$

<p class="formula-caption">式（2-2）原始控制量</p>

$$
P_{\mathrm{out}}=\min\!\left(P_{\mathrm{hi}},\max\!\left(P_{\mathrm{lo}},P_{\mathrm{raw}}\right)\right),\quad P_{\mathrm{lo}}\le P_{\mathrm{hi}}
$$

<p class="formula-caption">式（2-3）允许区间内的控制目标</p>

<p class="table-caption">表 2-4 数学符号定义示例</p>

| 符号 | 物理含义 | 类型 | 单位 | 有效域/备注 |
|---|---|---|---|---|
| $P_{\mathrm{meas}}$ | 本轮实测功率 | 标量 | kW | 有限实数且数据有效 |
| $P_{\mathrm{ref}}$ | 本轮参考功率 | 标量 | kW | 有限实数且未过期 |
| $K_p$ | 比例增益 | 标量 | — | 有限非负实数 |
| $P_{\mathrm{lo}},P_{\mathrm{hi}}$ | 本轮允许的控制下限、上限 | 标量 | kW | 均有效且下限不大于上限 |
| $P_{\mathrm{raw}}$ | 未限幅控制量 | 标量 | kW | 式（2-2） |
| $P_{\mathrm{out}}$ | 限幅后控制量 | 标量 | kW | 式（2-3） |

**可复算算例。** 设测量值为 80 kW，参考值为 110 kW，比例增益为 0.5，允许区间为 [60, 90] kW，则：

$$
P_{\mathrm{raw}}=80+0.5(110-80)=95\ \mathrm{kW}
$$

$$
P_{\mathrm{out}}=\min(90,\max(60,95))=90\ \mathrm{kW}
$$

<p class="table-caption">表 2-5 数学规则边界与确定性断言</p>

| 边界 | 输入 | 预期结果 |
|---|---|---|
| 正常且未限幅 | $P_{\mathrm{raw}}=85$ kW，上下限 [60, 90] kW | $P_{\mathrm{out}}=85$ kW |
| 达到上限 | $P_{\mathrm{raw}}=95$ kW，上下限 [60, 90] kW | $P_{\mathrm{out}}=90$ kW |
| 非法约束 | $P_{\mathrm{lo}}=100$ kW，$P_{\mathrm{hi}}=90$ kW | 拒绝计算；不生成有效控制输出 |
| 目标过期 | $P_{\mathrm{ref}}$ 无效 | 拒绝计算；不得将其替换为 0 |

**数学排版门禁：** (1) 先定义再使用符号，明确量纲、索引、时刻和来源；(2) 使用 `$...$` 表示行内量、独占行的 `$$...$$` 表示完整公式；(3) 不用 `\\[...\\]`、不将多行公式放入 Markdown 表格；(4) 分段定义使用 `cases`，推导可使用 `aligned`；(5) 对 `min/max`、等号边界、除零、不可行域、NaN/Inf、初始周期给出确定语义；(6) 公式、代码字段和可执行断言保持同义；(7) 各式中符号以项目正式符号体系为准，不直接复用本例。

### 2.3.3 关键约束、参数与异常

关键约束优先定量：给出适用范围、单位、负载、时间窗口、容差、验收方法。尚未标定的指标使用“设计目标／待测量”，不得虚构达标或随意指定 SLA。参数必须区分**持久配置、实时指令、运行状态和计算结果**，只有真正可配置项进入参数表。

<p class="table-caption">表 2-6 可配置参数示例</p>

| 参数 | 数学符号 | 代码字段 | 粒度 | 类型/单位 | 合法范围及默认值 | 生效时机 |
|---|---|---|---|---|---|---|
| 比例增益 | $K_p$ | `kp` | 控制模式 | float/— | 有限非负；默认值由具体需求确定 | 原子配置切换后 |
| 控制周期 | $T_{\mathrm{ctrl}}$ | `control_period_s` | 控制任务 | float/s | 正有限数；具体上限由部署预算确定 | 启动或安全切换 |

<p class="table-caption">表 2-7 分类异常与处理示例</p>

| 类型 | 异常场景与判定条件 | 处理动作 | 控制输出影响 | 恢复条件 | 对应验收 |
|---|---|---|---|---|---|
| 输入数据 | 本轮数据过期或质量不合格 | 拒绝该数据参与计算，记录原因 | 本轮结果无效，不写零冒充有效目标 | 新有效样本满足初始化条件 | UC-示例 |
| 配置与契约 | 候选参数不合法 | 拒绝生效并保留原配置 | 不发生混合版本计算 | 合法配置完整激活 | UC-示例 |
| 通信与依赖 | 下游执行超时且可能已接收 | 保留关联标识并查询状态 | 不把超时记作确定失败或成功 | 获得可信结果或明确 UNKNOWN | UC-示例 |

异常类型只取本需求相关项；可按输入数据、设备/能力、控制状态、计算/约束、配置/契约、通信/依赖、执行、安全、订阅/时序等分类。分类后的行集中排列，避免一张无序清单。

### 2.3.4 分类需求的派生规则
**3.2～3.6 是 3.1 的归纳结果，不是独立提出需求的入口。** 分类需求只可抽取、合并、规范化既有 UR 的规则和约束，不能新增用户未确认的行为、数值目标或服务接口。分类时保持“原文依据—分类结论—可验收条件”关系。多个 UR 具有相同约束时可合并为一条分类需求，但必须列出全部来源。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A["3.1 每项 UR 六小节"] --> B["逐条提取可验证行为、约束"]
    B --> C{"属于哪类性质？"}
    C -->|业务功能| F["3.2 FR"]
    C -->|时延、吞吐、容量| P["3.3 PR"]
    C -->|故障与恢复| R["3.4 RR"]
    C -->|权限与安全| S["3.5 SR"]
    C -->|日志、配置、指标| X["3.6 CR"]
    F --> T["3.7 双向追溯与一致性检查"]
    P --> T
    R --> T
    S --> T
    X --> T
```

<p class="figure-caption">图 2-2 从原始需求归纳分类需求的流程</p>

<p class="table-caption">表 2-8 分类需求派生规则</p>

| 分类 | 3.1 提取依据 | 不允许的做法 | 检查方法 |
|---|---|---|---|
| FR | Input / Response / Output / Business Rules | 把组件的实现方法新增为用户功能 | FR 每行回溯 UR 行为或规则 |
| PR | 关键约束中的吞吐、时延、资源界限 | 凭经验补出承诺性能数字 | PR 对应 UR 的测量口径 |
| RR | 异常恢复、状态一致性、失效处理 | 引入 UR 未规定的持久化保证 | RR 对应异常和恢复条件 |
| SR | 控制权、鉴权、拒绝与安全不变量 | 擅自开放新的权限或操作 | SR 对应 UR 的安全约束 |
| CR | 审计、诊断、指标、配置与可追踪性 | 把独立业务功能藏在“横切能力”中 | CR 对应 UR 的横切约束 |

派生时必须执行两个方向的核对：每项 UR 具有适用的分类覆盖；每项分类需求都能指出来源 UR 和具体规则。某一分类确无来源时允许为空，不必为“填满矩阵”创造内容。

### 2.3.7 统一接口契约与模块实现边界

所有对外 gRPC 接口的 `.proto` 源文件、导入关系、编译生成的 Python 消息及 Stub 统一归属 `src/contracts/`。各模块仅通过 `import "contracts/common.proto";` 引用公共消息和类型；禁止在业务模块目录中复制公共 Proto、生成代码或定义同名公共消息。

| 设计对象 | 唯一规范位置 | 模块设计应说明 | 不得重复定义 |
|---|---|---|---|
| 通用 `CommonService` | 《Common 接口设计》及 `src/contracts/common.proto` | 模块的返回数据来源、健康判定、指标清单、事件类型、诊断对象、配置类型与权限实现 | 通用 RPC 的请求/响应字段、枚举、字段号及统一错误格式 |
| 模块专用 Service | 对应模块设计，落实到 `src/contracts/<module>.proto` | 专用 RPC 的功能、输入输出、单位、有效期、错误、副作用与验收 | Common 公共类型及其他模块专用契约 |
| 公共复用消息 | `src/contracts/common.proto` | 按命名空间引用公共 `Empty`、`ScalarValue` 等类型 | 各模块重新声明公共消息 |
| Proto 生成物 | `src/contracts/` | 依赖正式生成模块、运行时注册 Service | 在 `src/<module>/` 另建 `*_pb2.py` 或 `*_pb2_grpc.py` 副本 |
| 接口验收 | 第十四章 | 公共接口的本模块实现结果 + 专用接口的全部分支 | 将公共接口 schema 重新做成私有契约 |

模块的原始需求说明通用接口的**实际业务响应内容**，第九章只列公共接口引用及模块专用详细契约。公共接口消息结构、字段含义、错误与版本语义应在《Common 接口设计》中唯一确定；模块只负责实现。公共接口设计发生变化时，应同步检查所有模块的服务实现、调用方、生成代码和测试。

模块专用接口每个 RPC 必须明确输入、输出、错误语义与副作用；异步命令区分受理和实际完成；订阅明确范围、数据结构、周期 ID、时标、重连及有界背压。不支持的公共能力依统一契约报告，空结果不得冒充未实现。

## 2.4 图、表、公式优先的全文表达规则

| 信息性质 | 首选表达 | 注意事项 |
|---|---|---|
| 系统边界与数据流 | DFD / 上下文图 | DFD 箭头只能表达数据流，不混入控制执行顺序 |
| 业务流程、算法决策 | Flowchart / 活动图 | 明确输入、判断、处理、输出、失败出口 |
| 参与者与服务调用 | Sequence Diagram | 体现同步/异步及受理/执行/反馈差异；并发必须标明交错、先行关系和安全约束 |
| 对象间消息拓扑（按需） | 通信／协作示意图 | Mermaid 无标准 UML Communication Diagram 原生语法时，用 Flowchart + 编号消息示意，并明确不是 UML 协作图；不替代并发时序图 |
| 状态与合法转换 | State Diagram | 定义状态、触发条件及负责组件 |
| 数据及外键关系 | ER Diagram / 结构表 | 标明主键、基数、完整性约束 |
| 参数、字段、错误、异常 | 纵向表或矩阵 | 统一类型、单位、有效性和恢复语义 |
| 算法、指标、约束 | LaTeX 公式 | 逐一解释符号与单位，给可复算算例 |
| 简单因果或裁决依据 | 一段简短文字 | 不为一两句话强制绘图 |

**进程视图的并发图形选型规则：**并发设计不能只有任务框图及容量表。至少选择一条存在实际竞争的业务路径，以 Mermaid `sequenceDiagram` 表达参与者、共享资源、关键交错、等待点、互斥或版本绑定、拒绝或取消分支以及收敛条件。对实际相互独立的任务使用 `par`；对竞争裁决使用 `alt`；需要重试时明确循环终止条件。`par` 仅表示允许并行，不代表严格的时间先后关系；跨参与者顺序必须由事件、锁、不可变快照或确认机制保证。图旁用简短表格列明保护不变量、冲突条件、资源所有者、失败路径与验收证据。不要用 Level 1 DFD 代替运行时并发图。

**协作图使用规则：**UML 协作图（Communication Diagram，旧称 Collaboration Diagram）适合表达较多对象之间的消息连接及分工，在对象拓扑复杂且顺序图不易阅读时可增补；但对于竞态、超时、取消、背压和执行先后，顺序图应为主图。Mermaid 不提供普遍可移植的原生 UML Communication Diagram，如有需要可采用带编号消息的 `flowchart` 绘制**通信协作示意图**，不得冒称标准 UML 协作图，不得在不同图中重复维护冲突的消息语义。

**逻辑视图的 DFD 强制表达规则：**第 5 章先使用 Level 0（系统上下文）DFD，将整个受设计系统表示为单一过程，标明外部实体与全部输入输出；再使用 Level 1 DFD 将该系统分解为具有确定职责的逻辑组件过程。两级图的外部实体及跨系统数据流必须守恒（允许细化，但不能无理由增加或丢失外部输入输出）。

- Level 1 的每个过程使用 `P1`、`P2` 等编号及**组件式名称**（例如 `ControlInputManager`、`CycleSnapshotBuilder`），名称应表达稳定的逻辑责任，不使用“当前数据”“输入快照”“发送端口”等数据名冒充组件。
- 外部系统为外部实体；配置、缓存、快照等为数据存储 `D1`、`D2`，不能标成组件；组件与存储都不等于 OS 线程或进程。
- Level 1 图下紧接**组件职责表**，必须且仅须覆盖图中所有 `P*` 逻辑组件，且名称逐字一致；外部实体与 `D*` 存储可另设对应表，不混入组件表。组件表至少定义输入、输出、职责、持有状态及责任边界。
- DFD 箭头只表示**有名称的数据流**，不得表示调用顺序、线程调度、鉴权成功/失败条件；上述行为使用活动图、时序图或状态机。
- 组件之间的协作和数据传递已由 5.1 Level 1 图及表格完整表达时，**不另设重复的“业务协作及数据流”小节**；特别复杂的消息交互才按需加时序小节。

Mermaid 初始化配置与图题、LaTeX 定界符、CSS 样式均遵守第一章。**禁止使用 PNG 作为正文内嵌设计图**。图内有复杂公式时改为图外 LaTeX，图中只引用算法名或公式编号。正文与图表不重复铺陈；任何不被图表准确表达的关键安全边界，须用短文明确。

## 2.5 4+1 架构视图与专项章节

| 视图 | 设计内容 | 可裁剪条件 |
|---|---|---|
| 用例视图（+1） | 参与者、业务场景、正常/异常/恢复路径 | 不省略业务用例；简单模块可合并场景说明 |
| 逻辑视图 | Level 0 上下文图、Level 1 组件 DFD、组件及数据责任、状态与错误语义 | 简单模块可简化内部过程数量，但不得省略边界、组件与数据流的说明 |
| 进程视图 | 进程、Task、线程、调度、并发、生命周期 | 无复杂并发时简写运行模型，但仍明确启停故障 |
| 开发视图 | 模块目录、职责、依赖及对应测试 | 小型模块可将目录和职责合并为一节 |
| 物理视图 | 部署、网络、外部依赖、资源边界 | 完全由上级统一部署文档规定时仅引用并写模块特例 |
| 专题技术设计（第十章） | 解决模块特有且需要展开的技术问题，例如算法、工业协议读写、数据模型、存储机制 | 按技术问题设置专题；没有独立技术问题时可裁剪，不为凑齐章节数量而保留 |

### 2.5.1 专题技术设计编制规范

**第十章默认名称为“专题技术设计”**。每个 `10.x` 以一个明确技术问题命名，例如“工业协议数据读取”“工业协议数据写入”“功率分配算法”“宽表数据写入”。专题数量和内部小节按需增减；不得按源代码文件名机械分章，也不强制每个模块拥有相同专题。

<p class="table-caption">表 2-18 专题技术设计内容与推荐表达</p>

| 设计要素 | 应交代的问题 | 优先表达 | 可裁剪条件 |
|---|---|---|---|
| 问题定义与目标 | 为什么需要该机制；解决何种业务问题；适用与不适用范围 | 简明问题定义表 | 不可省略 |
| 输入、输出与数据模型 | 输入来源、类型、单位、时标、质量；输出字段与权威来源 | 数据契约表、ER、DFD | 仅纯算法可省略外部连接描述 |
| 技术原理与处理规则 | 关键协议语义、转换关系、处理步骤、状态及不变量 | Mermaid 流程图/状态图、规则表、LaTeX | 无数学计算则省略公式 |
| 算法与实现机制 | 如何完成读、写、计算、缓存、批量合并或事务 | 流程图、时序图、公式、伪代码 | 无复杂算法可合并到规则 |
| 异常、边界和恢复 | 超时、不确定结果、数据无效、资源不足如何裁决 | 分类异常表、故障时序图 | 不得遗漏适用异常 |
| 算例及验收依据 | 给定具体输入，如何复算预期输出并构造测试 | 算例表、UR/UC/System Test 追溯 | 不适合数值计算时改为消息与状态算例 |

**专题边界与复用**：第三章定义必须满足的行为、参数及安全约束；第四章定义使用场景；第五章定义组件和数据流；第六章定义实际并发和生命周期；第九章定义对外接口；**第十章解释关键技术如何成立以及如何实现**；第十二章定义外部依赖的适配边界；第十四章定义验证与验收。若专题引用这些既有契约，只给章节/标识引用，不复制第二套规范性定义。

**表达要求**：每个专题先定义问题，再列输入/输出，然后以 Mermaid、表格或 LaTeX 说明原理与处理；复杂协议必须区分“请求已接收”“协议确认”“业务结果确认”，不因通信完成虚报物理结果。对有计算关系的规则，按第 2.3.2.1 节给公式、符号释义、边界与可复算算例；对协议规则，至少给出一组具体的消息、数据转换、状态转移及异常算例。图、表和短文承担互补职责，不重复描述相同流程。

**跨模块和来源规则**：涉及工业协议时先区分协议标准行为、具体驱动支持情况和系统业务策略；不把某一协议的能力推广为所有协议的能力。模板内协议地址、消息、数据类型等仅为示范，派生设计必须以真实协议规范、配置和正式 Contracts 核对后替换。每个专题标记适用 UR、UC 与预期测试，不得新增缺乏需求来源的功能。

## 2.6 使用场景、异常及测试全覆盖规则
### 2.6.1 原始需求异常必须由使用场景覆盖

第 3.1 节是异常与处理规则的**规范性来源**。第 4 章必须逐项读取每条 UR 的业务流程分支、业务规则、关键约束、可配置参数边界及“异常及处理”矩阵；将每项具有可观察业务影响的异常映射到至少一个 UC 的具体异常场景，**不得只写“主要异常”而省略分支**。多个 UR 的异常可归入同一个完整业务场景，但不得遗漏原始异常类型、触发条件、输出影响或恢复条件。

| 追溯对象 | 第 4 章必须覆盖 | 覆盖判断 |
|---|---|---|
| UR 主流程 | 参与者、触发、输入、反馈、业务输出 | 每条 UR 至少关联一个可观察 UC；业务主路径可复现 |
| UR 异常及处理 | 每一异常表行的类型、触发、处置、输出影响、恢复 | 至少关联一个 UC 异常/恢复分支，并有一致的预期后置条件 |
| UR 业务规则 | 禁用、拒绝、限幅、优先级、状态转换及数值边界 | 对影响外部可观察行为的规则设场景分支 |
| UR 关键约束 | 安全不变量、容量、时延、背压、版本一致性等 | 由 UC 场景或专项技术验收明确覆盖，不因 UC 图较简略而遗漏 |
| UR 参数 | 非法值、边界值、生效方式、配置冲突 | 由相应配置/业务 UC 明确验证 |

**异常分支的覆盖粒度**：一个异常条目可能包含多种触发条件（例如数据过期、NaN、质量为 BAD），或者存在不同后置结果。只有当每个规定的触发条件、禁止副作用和恢复条件均有场景及断言时，该条目才算完整覆盖。单个场景可采用参数化输入覆盖多个子条件，但必须分别列出可检验断言；仅建立异常 ID 到 UC ID 的文字对应关系不算覆盖完成。

每项异常应有稳定标识，例如 `UR-01-E01`，不能仅以“输入异常”等泛称建立追溯。UC 场景采用唯一分支编号，如 `UC-01-S02`。**覆盖关系按“异常条目→可观察场景分支”逐条计数**；一项异常如存在不同的处置结果或恢复模式，必须进一步拆分场景。第 4 章的场景总表和异常追溯矩阵必须同时维护。

### 2.6.2 测试与使用场景双向一致
第 14 章 System Test 以**第 4 章 UC 的全部已定义场景分支**为测试范围，不以当前测试文件、RPC 数量或测试人员经验缩减。测试至少覆盖正常、异常、边界、恢复及第 4 章规定的其他分支；针对每个场景都须有**可执行测试标识、操作条件、外部可观察断言和证据项**。

| 检查层级 | 完全覆盖要求 | 不通过情形 |
|---|---|---|
| UR → UC | 原始需求全部主流程、异常条目、重要约束与恢复条件均能追溯至使用场景 | 任一 UR 异常没有 UC 场景 |
| UC → System Test | **每个 UC 的每个规定场景分支**至少映射一项 System Test；可多对多 | 只测试正常路径、遗漏某个异常/恢复/边界分支 |
| System Test → 断言 | 每个测试具备场景输入、执行事件、预期反馈、业务副作用、独立观测或采集证据 | 只有测试文件路径或 RPC 返回码，没有业务结果验证 |
| 技术契约 → 测试 | 尚未被 UC 明确覆盖的算法、性能、并发与安全条件另设专项测试并引用来源 | 以用例未提及为由省略技术约束 |
| 测试 → UC/契约 | 每项测试标注其 UC 场景或技术契约来源，避免游离、重复与无效测试 | 测试没有来源、或凭名称声称覆盖 |

追溯链：`UR/异常条目 → UC/场景分支 → System Test/断言 → 执行结果与证据`。同一条测试可以验证多个 UC 分支，**但每个分支对应的各项判据均须有明确断言**。业务上无法形成独立 System 验证的内部算法可增加 Unit/Component 测试，但不能以这些测试替代完整业务场景验收。

### 2.6.3 覆盖计算与验收裁决

| 指标 | 分子 | 分母 | 要求 |
|---|---|---|---|
| 原始需求覆盖率 | 已映射到 UC 的 UR 条目数 | 全部 UR 条目数 | 100% |
| 原始异常覆盖率 | 已映射 UC 场景的异常条目数 | 全部 UR 异常条目数 | **100%** |
| 用例分支测试映射率 | 已映射 System Test 且断言完整的 UC 分支数 | 全部规定 UC 分支数 | **100%** |
| 场景执行通过率 | 已执行且满足全部判据的场景数 | 全部规定 UC 分支数 | 最终验收要求 100% |

覆盖“已映射”不等于“已执行”或“已通过”；未实现测试为 `NOT_IMPLEMENTED`，未执行为 `NOT_RUN`，跳过为 `SKIP`，失败为 `FAIL`，通过为 `PASS`。上述三种非通过状态均**不得计入通过分子**。实际缺失测试或环境时如实标记，不得声称验收通过。对真实进程、消息链路或现场输出有要求的 System Test，不得用 Mock 代替本次验收范围内的依赖。

按**实际使用场景**组织 System Test，Unit、Component、Integration 按各自契约补充。测试文件矩阵至少登记文件、层级 Marker、专题 Marker、场景 Marker、来源及核心断言。设计 `TC` 编号不是已验证的 `pytest nodeid`；nodeid 必须由真实 pytest 收集确认，不得编造。

### 2.6.4 用例合并与场景粒度
**UC 是一次完整的外部业务目标，SC 是该 UC 下可重现的输入、处理、异常或恢复情形，TC 是测试标识。** 不得因为控制模式、设备类型、输入来源、参数取值、异常类型不同，就把同一个外部业务目标拆成多个 UC。多个 UR 可以由一个 UC 覆盖；一个 UC 可以包含多个 SC；一个 SC 可由多个 TC 验证。

| 层级 | 拆分依据 | 示例 | 不允许的做法 |
|---|---|---|---|
| UR | 独立需求责任与输入输出契约 | 计算目标、设备控制、运行管理 | 按代码函数拆分 |
| UC | 外部参与者希望完成的完整业务目标 | 使电厂按调度目标控制出力 | 每种控制模式单建一个 UC |
| SC | 同一 UC 的不同正常、异常、边界、恢复条件 | AGC、AVC、PFR、数据过期、设备故障 | 合并后省略故障触发和恢复条件 |
| TC | 对 SC 及技术约束的可执行验证 | 不同输入参数化的系统测试 | 以 TC 数量代替场景覆盖率 |

用例合并前后，**UR、异常行和场景分支的追溯分母不得缩小**。第 4 章应给出 UC 总表、每个 UC 的场景清单，以及全部 UR 异常到 SC 的映射；第 14 章仍对每个 SC 的可观察判据建立 System Test 映射。场景分支使用稳定的 `SC` 编号，以便持续追踪测试及执行证据。

### 2.3.8 功能可判定与性能能力测量
**功能正确性不能以“达到多少吞吐”替代。** 功能需求优先用输入全集、输出字段、边界条件、公式、安全不变量及场景分支覆盖率表达；例如规定全部必填数据可复算、单机设定值不越界、全部规定场景有明确结果。可计数的完整性要求给出 100% 或其他明确阈值；不能定量的行为给出可执行的确定性判据。

性能需求优先给出实测工况下的定量目标。**确无可信目标时，不得写“合理性能”“尽可能快”或编造 SLA；改为限时能力测量任务。** 测试前必须冻结硬件、软件版本、设备数、点数、输入频率、客户端数、算法配置和采样时窗，明确下列参数与裁决：

| 项目 | 规定 | 输出证据 |
|---|---|---|
| 探索预算 | 设定每个环境／配置的最大探索时长（例如 2 h，属于示例测试预算，不是业务性能目标） | 起止时间、实际耗时 |
| 负载步进 | 从已知安全负载逐级增加至首次出现约束失效；适当二分收敛 | 各档设备数、频率、并发数、持续时长 |
| 稳态复核 | 每个候选档位先预热，再在固定窗口运行；推荐至少三次重复测量 | 每次 P50/P95/P99、最大值、成功率、缺口、CPU/内存 |
| 正确性门槛 | 所有业务安全约束、控制周期截止时间、完整性及资源边界在候选档位内始终满足 | 失败样本、相关 SC/TC、独立证据 |
| 上限报告 | 报告最高**已验证**合格负载 $L_{\mathrm{pass}}$，及最低**已观测**失败负载 $L_{\mathrm{fail}}$（若发现）；没有失败档位则标记未找到上界 | 可复测的档位、窗口、失败类型与资源瓶颈 |
| 性能裁决 | `MEASURED` 表示已测能力，`TARGET_PASS/FAIL` 只适用于事先正式批准的定量目标；安全/功能正确性另行 PASS/FAIL | 不把最高已测负载冒充理论最大值或投运承诺 |

完整上限搜索须服从预设探索预算；超过预算即报告当前已验证可达负载与未收敛范围，不延期虚报“完成”。当控制周期有配置要求时，该配置周期是硬约束，不得以探索结果放宽。容量测量分别记录周期执行、逐机下发、订阅推送和真实 Commander/设备执行能力，不用单项吞吐代替全链路能力。

## 2.7 修订及一致性检查

| 检查维度 | 要求 |
|---|---|
| 需求覆盖 | 每条 UR 的输入、反馈、输出、规则、参数、异常均有定义或明确不适用 |
| 图表语义 | 活动图、DFD、时序图和状态图分别使用正确箭头与节点 |
| 符号 | 每个数学符号含义、量纲、索引及代码映射一致 |
| 接口与配置 | 字段、枚举、权限、数据权威及配置生效流程一致，不残留废弃契约 |
| 状态和异常 | 状态转换合法；超时与 UNKNOWN 不误判为成功；恢复有前提 |
| 测试可追溯 | UR 全部异常→UC 全部分支→System Test 断言→执行证据；映射、执行、通过分开统计 |
| 排版与编号 | CSS、公式、Mermaid、表图编号与引用、标题层级完整 |
| 内容裁剪 | 无不适用空章节、重复正文、实施日志、过时兼容叙述 |

### 2.7.1 定稿检查门槛

<p class="table-caption">表 2-9 设计模板派生文件的发布门槛</p>

| 门槛 | 检查方法 | 不满足时的处置 |
|---|---|---|
| 需求来源完整 | 每条 FR/PR/RR/SR/CR 可回溯到 3.1 的具体 UR、规则或约束 | 修订原始需求或删除无来源条目 |
| 场景闭合 | 每条 UR 的主路径、异常触发子条件、禁止副作用和恢复结果均映射 UC 分支 | 补充场景，不能降低分母 |
| 测试闭合 | 每个 UC 分支有 System Test 计划、完整断言与独立观测点；专项技术约束另有测试 | 补充测试设计，不以已有测试文件反推场景 |
| 数据契约闭合 | 所有关键数据均定义类型、单位、时标、有效性、来源和归属；DFD Level 0/1 数据流平衡 | 修正契约或 DFD |
| 行为闭合 | 状态机、异常分类、超时、取消、恢复与业务副作用一致 | 统一规范性定义并修改所有引用处 |
| 发布格式 | 标题、目录、章节序号、表图公式编号、交叉引用、围栏、LaTeX 与 Mermaid 可正确渲染 | 修复后再发布 |
| 事实边界 | 设计目标、示例、已实现现状、测试执行结果明确区分 | 删除无依据的通过声明及虚构接口 |

设计审查完成不等于代码实现或系统验收。若未完成渲染、测试收集或环境运行，应列出未验证项目，不能标记为已通过。

---

# 3. 软件需求

## 3.1 原始需求

| 编号 | 需求 | 业务结果 |
|---|---|---|
| UR-01 | 服务身份与能力查询 | 可信身份、运行实例与支持能力 |
| UR-02 | 运行状态与诊断 | 真实业务就绪、依赖故障和分阶段诊断 |
| UR-03 | 指标与事件查询 | 有单位和统计窗口的指标，以及可追溯的事件 |
| UR-04 | 生效配置查询及更新应用 | 查询实际生效配置；从配置权威读取候选后安全切换 |

所有请求通过 gRPC 发起；反馈仅表示接口相应的查询结果或操作结果，不隐含现场控制已完成。通用接口只定义公共格式，业务计算、指标取值、事件种类和诊断阶段由模块自行实现。

## 3.2 功能需求

| 编号 | 来源 | 功能及可验证要求 |
|---|---|---|
| FR-01 | UR-01 | 支持 `GetServiceInfo` 和 `GetCapabilities`，响应结构统一，内容来自真实进程和模块功能 |
| FR-02 | UR-02 | 支持 `GetServiceStatus` 和 `Diagnose`，不将进程运行状态误判为业务就绪 |
| FR-03 | UR-03 | 支持 `GetMetrics` 和 `GetEvents`，明确时间、统计窗口、空数据与分页语义 |
| FR-04 | UR-04 | 支持 `GetConfig` 和 `ReloadConfig`，应用结果与实际生效配置一致 |

## 3.3 性能需求

在固定机器、并发查询数、响应对象大小和真实业务负载下测量各 RPC 的吞吐、P95/P99、内存与 CPU；尚无正式目标时开展限时阶梯加载，分别报告最高通过负载与首次失败边界。不得因诊断、指标或事件查询阻塞业务控制任务。

## 3.4 可靠性需求

查询不得主动修改业务数据；Reload 验证或资源准备失败必须保留原已生效配置；RPC 超时/取消不证明底层异步 I/O 已结束。不确定的依赖健康明确报告未知或故障。

## 3.5 安全需求

查询和配置操作按受信身份授权；配置中凭据及敏感数据不得原样泄漏；通用接口不提供工业设备写入。权限失败不得形成配置状态修改。

## 3.6 横切能力需求

`service_id`、运行实例、采样/事件时间、配置摘要与结果枚举采用统一语义。模块指标和事件值由模块实现，但不得改变公共字段类型和编号。

# 4. 用例视图

## 4.1 系统边界

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    C["CLI / 管理客户端"] -->|"通用 RPC 请求"| S["CommonService"]
    S -->|"身份、状态、诊断、指标、配置结果"| C
    S -->|"读取生效快照"| M[("模块运行配置")]
    S -->|"配置加载依赖"| R["Configuration Service"]
```

<p class="figure-caption">图 4-1 CommonService 上下文数据流</p>

## 4.2 业务用例

| UC | 业务场景 | 相关 UR | 覆盖分支 |
|---|---|---|---|
| UC-01 | 查看服务是否可用及其能力 | UR-01、UR-02 | 正常、未就绪、依赖故障、权限失败 |
| UC-02 | 查询运行证据与诊断故障 | UR-02、UR-03 | 合法过滤、空结果、非法分页、诊断超时 |
| UC-03 | 查看生效配置并申请加载变更 | UR-04 | 无变化、成功、失败、需重启、未授权、并发申请 |

# 5. 逻辑视图

## 5.1 逻辑组件和职责

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    A["客户端"] --> B["CommonRpcAdapter"]
    B --> C["ServiceIntrospection"]
    B --> D["RuntimeDiagnostics"]
    B --> E["AppliedConfigManager"]
    C --> F[("进程及能力状态")]
    D --> G[("指标、事件、依赖观察")]
    E --> H[("实际生效配置")]
    E --> I["Configuration API"]
```

<p class="figure-caption">图 5-1 公共 RPC 的模块逻辑职责示例</p>

| 组件 | 职责 | 实现位置 |
|---|---|---|
| `CommonRpcAdapter` | 统一 RPC 解析、认证结果、响应编码 | Core 或模块入站 Adapter |
| `ServiceIntrospection` | 读取模块身份、实际能力与运行状态 | 模块 Application |
| `RuntimeDiagnostics` | 获取真实指标、事件、依赖诊断 | 模块 Application |
| `AppliedConfigManager` | 查询生效快照、校验并协调安全配置切换 | 模块 Application |

# 7. 开发视图

## 7.1 契约源码与生成物目录

```text
src/contracts/
├── common.proto                     # 公共 Service、请求/响应和复用类型
├── energy_manager.proto             # 专用 Service，import common.proto（示例）
├── <module>.proto                   # 其他模块专用 Service
├── common_pb2.py                    # 统一自动生成（示意）
├── common_pb2_grpc.py               # 统一自动生成（示意）
└── ...                              # 其他协议的统一生成物
```

公共协议导入示例：

```protobuf
syntax = "proto3";
package windhub.energy_manager.v1;
import "contracts/common.proto";

message SetControlEnabledRequest {
  string request_id = 1;
  bool enabled = 2;
}
message SetControlEnabledResponse {
  string request_id = 1;
  bool accepted = 2;
}
service EnergyManagerService {
  rpc SetControlEnabled(SetControlEnabledRequest) returns (SetControlEnabledResponse);
}
```

此代码展示导入与复用关系，不是 EnergyManager 专用接口的完整消息定义。`common.proto` 不导入业务模块的 Proto；公共类型引用采用 `windhub.common.v1` 命名空间。模块的 Adapter 依赖生成的消息与 Stub，禁止在业务目录复制 `*_pb2.py` 文件。构建和运行期必须使用同一套生成物。

# 9. 对外接口与通信契约

## 9.1 CommonService 接口全集

下表八项为 CommonService 的统一设计接口。请求及响应的详细结构统一由本章确定，各业务模块文档不得重新声明字段号。

| RPC | 请求类型 | 响应类型 | 功能 |
|---|---|---|---|
| `GetServiceInfo` | `Empty` | `GetServiceInfoResponse` | 服务身份 |
| `GetServiceStatus` | `Empty` | `GetServiceStatusResponse` | 运行与依赖健康 |
| `GetCapabilities` | `Empty` | `GetCapabilitiesResponse` | 功能能力清单 |
| `GetMetrics` | `GetMetricsRequest` | `GetMetricsResponse` | 带窗口和单位的指标 |
| `GetEvents` | `GetEventsRequest` | `GetEventsResponse` | 事件查询与分页 |
| `Diagnose` | `DiagnoseRequest` | `DiagnoseResponse` | 分阶段诊断 |
| `GetConfig` | `Empty` | `GetConfigResponse` | 当前实际生效配置 |
| `ReloadConfig` | `ReloadConfigRequest` | `ReloadConfigResponse` | 配置重新加载与应用 |

## 9.2 完整服务定义

```protobuf
syntax = "proto3";
package windhub.common.v1;

import "google/protobuf/timestamp.proto";
import "google/protobuf/any.proto";

service CommonService {
  rpc GetServiceInfo(Empty) returns (GetServiceInfoResponse);
  rpc GetServiceStatus(Empty) returns (GetServiceStatusResponse);
  rpc GetCapabilities(Empty) returns (GetCapabilitiesResponse);
  rpc GetMetrics(GetMetricsRequest) returns (GetMetricsResponse);
  rpc GetEvents(GetEventsRequest) returns (GetEventsResponse);
  rpc Diagnose(DiagnoseRequest) returns (DiagnoseResponse);
  rpc GetConfig(Empty) returns (GetConfigResponse);
  rpc ReloadConfig(ReloadConfigRequest) returns (ReloadConfigResponse);
}
```

其中前六项及公共消息遵循 `src/contracts/common.proto` 已有字段号；新增加的两项使用第 9.4 节定义的消息。任何新的公共字段必须采用未使用编号，不得复用 reserved 字段号。

## 9.3 现有六项公共消息结构

```protobuf
message Empty {}
message GetServiceInfoResponse {
  string service_id = 1;
  string process_role = 2;
  string software_version = 3;
  string contract_version = 4;
  google.protobuf.Timestamp started_at = 5;
  string runtime_instance_id = 6;
}
enum RuntimeState {
  RUNTIME_STATE_UNSPECIFIED = 0;
  RUNTIME_STARTING = 1;
  RUNTIME_READY = 2;
  RUNTIME_DEGRADED = 3;
  RUNTIME_DISABLED = 4;
  RUNTIME_FAILED = 5;
  RUNTIME_STOPPING = 6;
}
enum ReloadResult {
  RELOAD_RESULT_UNSPECIFIED = 0;
  RELOAD_APPLIED = 1;
  RELOAD_UNCHANGED = 2;
  RELOAD_FAILED = 3;
  RELOAD_RESTART_REQUIRED = 4;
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
message GetCapabilitiesResponse {
  repeated string rpc_names = 1;
  repeated string protocols = 2;
  repeated string features = 3;
}
message GetMetricsRequest { string scope = 1; uint64 window_ms = 2; }
message Metric {
  string name = 1;
  double value = 2;
  string unit = 3;
  uint64 window_ms = 4;
  google.protobuf.Timestamp sampled_at = 5;
}
message GetMetricsResponse { repeated Metric metrics = 1; }
message GetEventsRequest {
  google.protobuf.Timestamp from_time = 1;
  google.protobuf.Timestamp to_time = 2;
  string filter = 3;
  uint32 page_size = 4;
  string page_token = 5;
}
message Event {
  string event_id = 1;
  google.protobuf.Timestamp timestamp = 2;
  string severity = 3;
  string source = 4;
  string error_code = 5;
  string message = 6;
}
message GetEventsResponse {
  repeated Event events = 1;
  string next_page_token = 2;
}
message Evidence { string name = 1; string value = 2; }
message DiagnosticStage {
  string stage = 1;
  string status = 2;
  uint64 duration_ms = 3;
  string error_code = 4;
  string message = 5;
  repeated Evidence evidence = 6;
  google.protobuf.Timestamp observed_at = 7;
  string source = 8;
}
message DiagnoseRequest {
  string target_id = 1;
  repeated string stages = 2;
  uint32 timeout_ms = 3;
  string correlation_id = 4;
}
message DiagnoseResponse {
  string overall_status = 1;
  repeated DiagnosticStage stages = 2;
  repeated string limitations = 3;
}
```

### 9.3.1 公共复用数据类型

```protobuf
message ScalarValue {
  oneof kind {
    bool bool_value = 1;
    sint64 sint64_value = 2;
    uint64 uint64_value = 3;
    double double_value = 4;
    string string_value = 5;
    bytes bytes_value = 6;
  }
}
message AddressField { string key = 1; ScalarValue value = 2; }
message ObjectId { string id = 1; }
message Pagination { uint32 page_size = 1; string page_token = 2; }
message OperationRequest { string id = 1; string expected_revision = 2; }
message OperationResult {
  string operation_id = 1;
  bool accepted = 2;
  string desired_state = 3;
  string actual_state = 4;
  string revision = 5;
  string error_code = 6;
  string message = 7;
}
message PointMetadata {
  string point_id = 1;
  string data_type = 2;
  string unit = 3;
  bool readable = 4;
  bool writable = 5;
  repeated AddressField address = 6;
  optional double minimum = 7;
  optional double maximum = 8;
  string revision = 9;
}
message Sample {
  string point_id = 1;
  optional ScalarValue value = 2;
  string quality = 3;
  google.protobuf.Timestamp sample_timestamp = 4;
  google.protobuf.Timestamp queried_at = 5;
  string freshness = 6;
  string error_code = 7;
  string error_message = 8;
}
```

各业务模块的 `.proto` 均通过 `import "contracts/common.proto";` 使用这些类型及其固定字段号。公共 `ScalarValue` 具有互斥 `oneof`，不得将没有值的状态强制替换为数值零。


## 9.4 配置查询与重新加载消息结构

```protobuf
message GetConfigResponse {
  google.protobuf.Any applied_config = 1;
  uint64 config_revision = 2;
  string config_hash = 3;
  google.protobuf.Timestamp config_loaded_at = 4;
}
message ReloadConfigRequest {
  string request_id = 1;
}
message ReloadConfigResponse {
  ReloadResult result = 1;
  uint64 config_revision = 2;
  string config_hash = 3;
  string message = 4;
}
```

`applied_config` 使用 `google.protobuf.Any` 封装编译生成的**类型化**运行配置消息；`type_url` 标识实际消息类型，调用方必须按受控允许列表验证后解包，不能传任意 JSON 或自由字段。`common.proto` 不反向依赖具体业务配置 Proto。`GetConfigResponse` 的生效摘要与 `GetServiceStatusResponse` 一致；不存在有效配置时返回 `FAILED_PRECONDITION`，不返回空的伪配置。

`ReloadConfig` 由具备权限的调用方触发，模块从唯一 Configuration 权威取得完整配置并执行校验、资源准备和安全切换。相同配置内容为 `RELOAD_UNCHANGED`；生效成功为 `RELOAD_APPLIED`；失败保留旧快照为 `RELOAD_FAILED`；无法安全热切换返回 `RELOAD_RESTART_REQUIRED`。`config_revision`、`config_hash` 均指最后成功生效对象，不得用新候选的摘要冒充生效。需要重启的参数不由 Reload 自动重启容器。

## 9.5 公共接口错误与空数据规则

| 场景 | 统一处理 | 侧效应 |
|---|---|---|
| 请求身份缺失/无效 | `UNAUTHENTICATED` | 不返回敏感数据 |
| 请求身份有效但权限不足 | `PERMISSION_DENIED` | 不修改生效配置 |
| 非法参数、窗口、过滤器、分页游标 | `INVALID_ARGUMENT` | 查询无副作用 |
| 目标对象不存在 | `NOT_FOUND` | 不自动创建对象 |
| 不适用的可选诊断或业务能力 | `UNIMPLEMENTED`（能力清单须一致） | 不执行虚假逻辑 |
| 已支持但没有指标/事件 | 空 `metrics` 或 `events` | 不用零值代替缺失样本 |
| 依赖暂时不可用 | `UNAVAILABLE` 或返回明确降级诊断 | 不冒充 READY |
| 超时 | `DEADLINE_EXCEEDED` 或诊断阶段超时证据 | 不据此推断底层 I/O 已安全结束 |
| 资源容量超限 | `RESOURCE_EXHAUSTED` | 不隐式丢失已受理业务 |
| 配置 Reload 无法生效 | 返回四态结果及当前生效摘要 | 不做部分状态冒充完整成功 |

## 9.6 配置应用交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant C as CLI/管理端
    participant F as Configuration
    participant M as 业务模块 CommonService
    C->>F: UpdateResources (受控更新)
    F-->>C: 配置提交及修订号
    C->>M: ReloadConfig(request_id)
    M->>F: GetServiceRuntimeConfig
    F-->>M: 完整类型化运行配置
    M->>M: 校验并原子切换
    M-->>C: 结果 + 当前生效摘要
    C->>M: GetConfig
    M-->>C: 实际生效配置及摘要
```

<p class="figure-caption">图 9-1 配置修改、加载与生效查询</p>

# 10. 专题技术设计

## 10.1 Protobuf 契约与代码生成

| 约束 | 规则 |
|---|---|
| 单一权威 | `src/contracts/common.proto` 定义全项目公共 Service 和消息 |
| 导入方向 | 每个 `src/contracts/<module>.proto` 单向导入 `contracts/common.proto` |
| 自动生成 | 所有 `*_pb2.py`、`*_pb2_grpc.py` 统一生成到 `src/contracts/` 管理的生成物位置 |
| 命名空间 | 公共包使用 `windhub.common.v1`，专用包按模块独立命名 |
| 字段号 | 既存字段保持编号和类型，删除字段保留 reserved；不在业务 Proto 重定义公共名称 |
| 调用方 | Core、CLI、各模块全部使用同一次生成的正式消息和 Stub，不使用旧副本 |

# 14. 测试与验收

## 14.1 用例和接口追溯

| UC | 公共接口 | 测试场景 | 核验内容 |
|---|---|---|---|
| UC-01 | `GetServiceInfo` / `GetCapabilities` / `GetServiceStatus` | 正常、重启、禁用、依赖故障 | 进程身份、能力和真实健康一致 |
| UC-02 | `GetMetrics` / `GetEvents` / `Diagnose` | 空记录、非法时间、超时、依赖断连 | 结果/错误/时标/窗口正确且不影响业务 |
| UC-03 | `GetConfig` / `ReloadConfig` | 无变化、成功、失败、需重启、并发 | 四态、原子性和生效版本一致 |

## 14.2 Proto 与生成物一致性

| 测试项目 | 输入/执行 | 验收判据 |
|---|---|---|
| 公共字段号 | 以 `common.proto` 为唯一源检查所有公共消息 | 编号唯一，原字段/`reserved` 不冲突 |
| 导入规则 | 扫描模块 Proto 导入与命名空间 | 导入 `contracts/common.proto`，无重复公共类型 |
| 统一生成 | 重新执行正式 Protobuf 生成命令 | 生成文件一致，模块目录无重复 `pb2` 文件 |
| 序列化 | 往返转换标量、时间戳和 `Any` 包装类型 | 类型、值、缺失及时间精度保持一致 |
| 权限 | 使用合法、缺失及不授权身份请求 | 正确拒绝且不泄漏配置、不发生不当副作用 |
| 模块实现 | 在不同模块调用相同 Common API | 字段结构相同，模块值与真实状态一致 |

## 14.3 完成与验收口径

设计覆盖包括全部公共 RPC、错误分支、字段生成及类型化配置载荷。运行验收必须提供真实 pytest nodeid、源码 SHA、生成物校验、模块实际响应与证据。未实施或未执行时分别标为 `NOT_IMPLEMENTED`、`NOT_RUN`，不得仅凭文档判定通过。
