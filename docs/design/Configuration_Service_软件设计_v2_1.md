<h1 class="title">Configuration Service 软件设计</h1>

<p class="subtitle">v2_1 · 20261205 · Configuration Service 软件设计</p>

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
    - 1.3.1 中文文字与 LaTeX 公式混排和渲染
  - 1.4 代码约定
- 2. 软件设计指导原则与编制方法
  - 2.1 总则与适用范围
    - 2.1.1 规范与版本优先级
  - 2.2 章节选择与裁剪规则
    - 2.2.1 Port–Adapter 开发目录适用规则
  - 2.3 原始需求的统一六小节结构
    - 2.3.1 触发方式与基本信息
    - 2.3.2 业务流程与业务规则如何分工
    - 2.3.2.1 业务规则中数学表达的标准样式
    - 2.3.3 关键约束、参数与异常
    - 2.3.4 分类需求的派生规则
    - 2.3.7 需求与详细契约的边界
  - 2.4 图、表、公式优先的全文表达规则
  - 2.5 4+1 架构视图与专项章节
    - 2.5.1 专题技术设计编制规范
  - 2.6 使用场景、异常及验收覆盖规则
  - 2.7 修订及一致性检查
    - 2.7.1 定稿检查门槛
- 3. 软件需求
  - 3.1 职责与分类需求
  - 3.2 UR-01 公共服务与健康管理
    - 3.2.1 基本信息与触发方式
    - 3.2.2 业务流程
    - 3.2.3 业务规则
    - 3.2.4 关键约束
    - 3.2.5 可配置参数
    - 3.2.6 异常及处理
  - 3.3 UR-02 当前业务配置查询
    - 3.3.1 基本信息与触发方式
    - 3.3.2 业务流程
    - 3.3.3 业务规则
    - 3.3.4 关键约束
    - 3.3.5 可配置参数
    - 3.3.6 异常及处理
  - 3.4 UR-03 配置源表原子维护
    - 3.4.1 基本信息与触发方式
    - 3.4.2 业务流程
    - 3.4.3 业务规则
    - 3.4.4 关键约束
    - 3.4.5 可配置参数
    - 3.4.6 异常及处理
  - 3.5 UR-04 SQLite 数据库管理
    - 3.5.1 基本信息与触发方式
    - 3.5.2 业务流程
    - 3.5.3 业务规则
    - 3.5.4 关键约束
    - 3.5.5 可配置参数
    - 3.5.6 异常及处理
  - 3.6 全局约束与安全规则
  - 3.7 分类需求与双向追溯
- 4. 用例视图
  - 4.1 细化设计用例与验收契约
- 5. 逻辑视图
  - 5.1 逻辑组件与职责
  - 5.2 Configuration 当前配置数据流
- 6. 进程视图
  - 6.2 数据库恢复与业务生效边界
- 7. 开发视图
- 8. 物理视图（部署视图）
- 9. 对外接口与通信契约
  - 9.1 Common（UR-01）
  - 9.2 业务运行配置查询（UR-02）
  - 9.3 配置表维护（UR-03）
  - 9.4 数据库管理（UR-04）
  - 9.5 专用 Proto 完整字段基线与目标差异
- 10. SQLite 管理与查询实现
- 11. 启动、恢复与生效边界
- 12. 外部适配与集成
- 13. 安全与可观测性
- 14. 测试与验收
  - 14.2 需求—用例—测试与验收追溯
- 15. SQLite 数据模型与约束
  - 15.1 模型范围与单一权威
    - 标准 SQLite 与测试、生产配置的复用
    - ID 命名与身份约束
  - 15.2 总体 ER 图
    - 15.2.1 各数据主题局部 ER 图
    - 15.2.1.1 meta_：基础元数据关系
    - 15.2.1.2 pt_：点表与业务点关系
    - 15.2.1.3 dev_：Farm、Group 与型号关系
    - 15.2.1.4 inst_：设备、协议及 Sink 关系
    - 15.2.1.5 serv_：服务与 Farm 关系
    - 15.2.1.6 task_：任务到设备和服务关系
- 15.3 inst_：实例与通信资源
  - 15.4 meta_：元数据、单位与数据库版本
  - 15.5 dev_：Farm、Group 与型号
  - 15.6 pt_：点集、点表与业务点
  - 15.7 serv_：服务与多 Farm
  - 15.8 task_：任务与跨模块引用
  - 15.9 Views：业务查询投影
  - 15.10 约束与索引
  - 15.11 inst_：源表详细结构及完整 DDL（10）
    - 15.11.1 字段定义与约束摘要
  - 15.12 meta_：源表详细结构及完整 DDL（9）
    - 15.12.1 字段定义与约束摘要
  - 15.13 dev_：源表详细结构及完整 DDL（3）
    - 15.13.1 字段定义与约束摘要
  - 15.14 pt_：源表详细结构及完整 DDL（10）
    - 15.14.1 字段定义与约束摘要
  - 15.15 serv_：源表详细结构及完整 DDL（8）
    - 15.15.1 字段定义与约束摘要
  - 15.16 task_：源表详细结构及完整 DDL（5）
    - 15.16.1 字段定义与约束摘要
  - 15.17 Views：完整 View 查询定义（17）
  - 15.18 Trigger：完整约束定义（56）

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

六小节仅规定业务期望、关键约束与异常验收；详细的数据模型、算法计算、协议报文及实现方案在第九至十二章相应契约中定义。数学关系若本身就是用户要求的可观察业务约束，可在需求章保留最小必要公式；推导与数值算例属于专题技术设计。

每项原始需求 `UR-xx` 按下列 **六节**描述，用于统一组织业务细节。小节不得因内容简单而完全丢失：无适用项可说明“无”或“由公共章节统一定义”，不必制造空表或空图。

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

### 2.3.7 需求与详细契约的边界

第三章回答**系统对外需要实现什么行为、满足什么条件、发生异常时应提供什么结果**；不得将完整 Protobuf 定义、字段号表、协议交互机制、类与端口设计、具体控制律推导、内部配置结构直接写入需求正文。

| 内容 | 需求章节 | 专用设计章节 |
|---|---|---|
| 接口 | 请求者、业务能力、输入输出的业务含义、授权与结果预期 | 第九章：RPC 全集、消息字段、类型/单位/存在性、状态码、超时、副作用、时序 |
| 数据与算法 | 必需的功能、约束及可观察结果 | 第十章：数学模型、算法机制、初始化、可复算实例及参数结构 |
| 配置和恢复 | 配置可管理性、生效一致性、失败安全规则 | 第十一章：Service/业务配置字段、作用域、来源、约束和生效要求；切换机制见第六章 |
| 外部协作 | 需完成的业务输出、失败处理 | 第九章与第十章：外部协议、字段映射与适配机制 |
| 质量要求 | 负载、正确性、安全、可靠性、测量与验收目标 | 第十二章：具体测试用例、工况、断言及证据 |

设计章节应遵循与独立公共接口设计相同的精度：**定义唯一、字段完整、状态封闭、错误可判、示例可复算、测试可追溯**。共用契约由统一权威设计；模块只描述其实际返回和专用接口，不复制公共消息定义。详细设计不得引入第三章没有依据的新业务行为；确有新增行为时先修订需求与用例。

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

**专题边界与复用**：第三章定义必须满足的行为、参数及安全约束；第四章定义使用场景；第五章定义组件和数据流；第六章定义实际并发和生命周期；第九章定义对外接口；**第十章解释关键技术如何成立以及如何实现**；第九、十章分别定义外部接口与适配机制；第十二章定义测试用例与验收。若专题引用这些既有契约，只给章节/标识引用，不复制第二套规范性定义。

**表达要求**：每个专题先定义问题，再列输入/输出，然后以 Mermaid、表格或 LaTeX 说明原理与处理；复杂协议必须区分“请求已接收”“协议确认”“业务结果确认”，不因通信完成虚报物理结果。对有计算关系的规则，按第 2.3.2.1 节给公式、符号释义、边界与可复算算例；对协议规则，至少给出一组具体的消息、数据转换、状态转移及异常算例。图、表和短文承担互补职责，不重复描述相同流程。

**跨模块和来源规则**：涉及工业协议时先区分协议标准行为、具体驱动支持情况和系统业务策略；不把某一协议的能力推广为所有协议的能力。模板内协议地址、消息、数据类型等仅为示范，派生设计必须以真实协议规范、配置和正式 Contracts 核对后替换。每个专题标记适用 UR、UC 与预期测试，不得新增缺乏需求来源的功能。

## 2.6 使用场景、异常及验收覆盖规则

设计覆盖以 UR → UC → SC → 验收谓词为主线。业务目标相同的场景应归并到一个 UC；正常、异常、边界和恢复条件通过 SC 分支表达，而不是每个异常单独建立 UC。一个异常可关联多个场景，一个场景可覆盖多个需求，但所有适用异常的触发子条件均须能核查。

<p class="table-caption">表 2-17 设计书与测试实施的责任</p>

| 设计书承担 | 测试实现与验收报告承担 |
|---|---|
| UR/UC/SC 完整性、稳定标识、正式 TC 编号及测试文件的设计归属 | 真实 pytest nodeid、Fixture 实现、实际执行编排与执行证据 |
| 每个场景的具体输入、故障注入、观察点、预期输出、禁止行为及验收谓词 | 将用例设计落实为可执行断言、真实环境与独立记录 |
| 量化目标或限时能力探索口径、可靠性不变量 | 实测曲线、故障恢复时长、实际结果与证据 |

性能与可靠性优先量化；未经实测或批准不能给出任意 SLA。目标未知时规定测量对象、工况和时间预算，报告可验证能力及上限探索结果，不要求无限优化以达到假定数值。具体 Marker 名称和仓库目录由项目总体设计统一确定；派生模块设计书必须依据该规范列出完整测试目录、场景文件与 Marker 矩阵。

## 2.7 修订及一致性检查

| 检查维度 | 要求 |
|---|---|
| 需求覆盖 | 每条 UR 的输入、反馈、输出、规则、参数、异常均有定义或明确不适用 |
| 图表语义 | 活动图、DFD、时序图和状态图分别使用正确箭头与节点 |
| 符号 | 每个数学符号含义、量纲、索引及代码映射一致 |
| 接口与配置 | 字段、枚举、权限、数据权威及配置生效流程一致，不残留废弃契约 |
| 状态和异常 | 状态转换合法；超时与 UNKNOWN 不误判为成功；恢复有前提 |
| 测试可追溯 | UR 全部异常→UC 全部分支→验收谓词→测试实现与执行证据；映射、执行、通过分开统计 |
| 排版与编号 | CSS、公式、Mermaid、表图编号与引用、标题层级完整 |
| 内容裁剪 | 无不适用空章节、重复正文、实施日志、过时兼容叙述 |

### 2.7.1 定稿检查门槛

<p class="table-caption">表 2-9 设计模板派生文件的发布门槛</p>

| 门槛 | 检查方法 | 不满足时的处置 |
|---|---|---|
| 需求来源完整 | 每条 FR/PR/RR/SR/CR 可回溯到 3.1 的具体 UR、规则或约束 | 修订原始需求或删除无来源条目 |
| 场景闭合 | 每条 UR 的主路径、异常触发子条件、禁止副作用和恢复结果均映射 UC 分支 | 补充场景，不能降低分母 |
| 测试闭合 | 每个 UC 分支都有可判定的验收谓词及独立观测点；专项技术约束也有验收依据 | 补充逐场景 TC 及测试文件设计，不以已有测试文件反推场景 |
| 数据契约闭合 | 所有关键数据均定义类型、单位、时标、有效性、来源和归属；DFD Level 0/1 数据流平衡 | 修正契约或 DFD |
| 行为闭合 | 状态机、异常分类、超时、取消、恢复与业务副作用一致 | 统一规范性定义并修改所有引用处 |
| 发布格式 | 标题、目录、章节序号、表图公式编号、交叉引用、围栏、LaTeX 与 Mermaid 可正确渲染 | 修复后再发布 |
| 事实边界 | 设计目标、示例、已实现现状、测试执行结果明确区分 | 删除无依据的通过声明及虚构接口 |

设计审查完成不等于代码实现或系统验收。若未完成渲染、测试收集或环境运行，应列出未验证项目，不能标记为已通过。

---

# 3. 软件需求


**目标设计与现行源码差异（待后续编码收敛）：**冻结《Common_接口设计_v1_0.md》规定公共八项 RPC；当前 `src/contracts/common.proto` 只有六项，`src/contracts/service_config_control.proto` 仍独立定义 `ServiceConfigControl.ReloadConfig`。本文中标注“现行 Proto”“现行接口”的旧六项/独立 Reload 叙述，仅描述当前源码事实，不具有覆盖冻结目标设计的效力。专用接口必须以各自模块设计为规范来源，`src/contracts/` 作为线协议源码后续同步；本轮不修改生产代码或 Proto。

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

### 3.2.5 可配置参数

独立引导 YAML、SQLite 路径、WIND_HUB_CONFIGURATION_ADMIN_TOKEN；不新增业务持久参数。

### 3.2.6 异常及处理

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CFG-UR01-E01 | 启动与依赖 | 数据库不可用或完整性失败 | 不得 READY，报告实际原因 | 数据库修复后重启 | CFG-UC-001、006 |
| CFG-UR01-E02 | 授权 | 管理员令牌非法 | UNAUTHENTICATED，零管理副作用 | 重新授权 | CFG-UC-004、009 |
| CFG-UR01-E03 | 接口适用性 | Configuration 不支持业务热 Reload | 遵循 Common 不适用语义，绝不注册旧 ServiceConfigControl | 通过独立管理流程完成变更 | CFG-UC-007 |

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

### 3.3.5 可配置参数

service_type、service_id、View 过滤及分页均为请求参数，不是持久参数；revision/hash 为同一事务输出，不用于历史版本选择。

### 3.3.6 异常及处理

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CFG-UR02-E01 | 身份与授权 | 目标不存在或无读取权限 | 拒绝整个请求，不返回伪造空配置 | 修正身份或授权 | CFG-UC-003、009 |
| CFG-UR02-E02 | 关联一致性 | 跨 Farm 引用或关键关联缺失 | 整体失败，不允许部分配置成功 | 修正配置引用 | CFG-UC-001、003 |
| CFG-UR02-E03 | 并发与资源 | 查询并发超限或读取异常 | 一致性快照或显式失败，不混用事务版本 | 资源恢复后重试 | CFG-UC-003 |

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

### 3.4.5 可配置参数

expected_revision、资源类型、Create/Update/Delete/SetEnabled 为请求数据；源表及字段白名单由第15章和第9章规范，不得通过请求改变。

### 3.4.6 异常及处理

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CFG-UR03-E01 | 并发冲突 | expected_revision 与当前修订不一致 | 拒绝整笔事务，数据库和修订号不变 | 读取新修订后重新提交 | CFG-UC-002 |
| CFG-UR03-E02 | 约束 | 资源无效、FK/唯一约束或跨 Farm 关联冲突 | 整笔回滚 | 更正资源约束 | CFG-UC-001、002 |
| CFG-UR03-E03 | 鉴权与 I/O | 无管理授权或写事务失败 | 拒绝并保证无部分提交 | 身份及存储恢复 | CFG-UC-002、004 |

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

### 3.5.5 可配置参数

数据库路径来自 Configuration 独立引导，meta_db_version.version 为当前唯一 1.0.0；导入文件大小、SHA-256 是单次请求校验信息，不建立定时备份或恢复参数。

### 3.5.6 异常及处理

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CFG-UR04-E01 | 数据库版本 | 版本缺失、多行或不兼容 | 不 READY，不自动迁移 | 使用合法当前 Schema | CFG-UC-001、006 |
| CFG-UR04-E02 | 文件校验 | 导入截断、哈希或 FK/完整性失败 | 拒绝替换，保留旧库 | 重新提供合法备份 | CFG-UC-005 |
| CFG-UR04-E03 | 恢复 I/O | 文件替换或重新打开失败 | 回退旧库或明确不可用；不得误报成功 | 旧库可用并复核完整性 | CFG-UC-005、008 |
| CFG-UR04-E04 | 授权 | 非管理员导出或恢复 | 拒绝并且不泄露数据库文件 | 合法管理授权 | CFG-UC-004、009 |

## 3.6 全局约束与安全规则

1. **启动**：数据库不存在时创建当前 Schema，版本表写入恰好一行 `1.0.0`；已有库必须严格检查版本、表和外键、基本完整性；不支持版本、缺失版本、多行版本、损坏数据库不得 READY。Configuration 自身配置文件与数据库的 `serv_configuration` 同步采用事务。
2. **查询**：源表只读 View 由 Configuration 内部访问。Service 主 View 一行对应一个 Service；Task、设备、点表等一对多关系在明细 View 查询后组装。单次响应所有数据来自同一个 SQLite 读事务，无部分成功。
3. **维护**：CRUD 只能操作白名单中的实体及字段；禁止暴露任意 SQL 和直接修改 View。跨 Farm 引用、Task 执行 Service 和设备、Gateway 控制目标必须同 Farm；数据冲突整笔事务拒绝。写入后变更唯一当前配置修订号，客户端可传 `expected_revision`。
4. **启停**：`dev_farm.enabled`、单 Farm `serv_*.enabled`、`task_*.enabled` 均为持久期望状态，不代表运行成功。Service 生效许可为 Farm 与 Service；Task 再与 Task enabled 合取。Storage 跨 Farm 关联只约束新增生产数据；不可中断旧可靠消息确认或删除历史数据。
5. **备份**：通过 SQLite Backup API 获取写入时刻一致的独立数据库文件；导出文件及大小与 SHA-256，不维护备份任务状态仓库。不得在 WAL 模式下仅用文件裸复制代替一致性备份。
6. **恢复**：上传 SQLite 文件，先在隔离路径校验结构、`1.0.0`、`integrity_check`、`foreign_key_check` 与所需实体；暂停读写，安全替换并重新打开连接；失败保留或恢复原库，不留下半替换状态。**不通知任何业务 Service，不执行 Reload**。
7. **缓存**：Configuration 不建立应用层配置查询缓存。SQLite 页缓存由引擎自行管理，不提供额外 Reload。运行中的其他业务 Service 仍保留自己已生效的内存配置，只有 CLI 显式调用它们的 Reload 才更新。
8. **权限与资源**：GetServiceRuntimeConfig、GetDatabaseInfo、CheckDatabase 供业务运行配置/健康查询；GetSourceResource、ListSourceResources、GetResource、ListResources、UpdateResources、ExportDatabase、RestoreDatabase 均为管理接口，必须携带独立 Configuration 管理员 Bearer Token（环境变量 `WIND_HUB_CONFIGURATION_ADMIN_TOKEN`，不少于 32 个可打印 ASCII 字符）。服务启动时缺失或无效则拒绝启动；缺失、重复或错误 Authorization 返回 UNAUTHENTICATED，不执行读写、导出或恢复。CLI 才持有该令牌，业务服务不得持有。管理 gRPC 只在可信受控 Bridge 网络暴露，不映射公网；RPC 大小、并发、分页、超时与文件校验仍保持显式边界。


## 3.7 分类需求与双向追溯

本节从 UR-01～UR-04 提炼，不增设新的业务功能。技术机制在第 9～15 章唯一规范，相关量化指标没有正式目标时按总体设计 v2_3 第 7.5 节进行有界能力探索。

| 分类 | ID | 需求及可观察判据 | 源 UR |
|---|---|---|---|
| 功能 FR | CFG-FR-01 | 公共身份、能力、健康和诊断与真实数据库状态一致 | UR-01 |
| 功能 FR | CFG-FR-02 | 单个 SQLite 读事务返回完整类型化服务配置与一致 revision/hash | UR-02 |
| 功能 FR | CFG-FR-03 | 受控源表 CRUD 原子提交，失败无半更新 | UR-03 |
| 功能 FR | CFG-FR-04 | 数据库检查、Backup API 导出及隔离恢复可验证 | UR-04 |
| 性能 PR | CFG-PR-01 | 测量读取/事务/恢复 P50、P95、P99、吞吐与资源占用；无批准阈值时记录已验证能力 | UR-02～04 |
| 可靠 RR | CFG-RR-01 | 坏 Schema 不 READY；CRUD 回滚；恢复失败保留旧库 | UR-01、03、04 |
| 可靠 RR | CFG-RR-02 | 配置闭包不得跨事务或部分成功；备份时刻一致 | UR-02、04 |
| 安全 SR | CFG-SR-01 | 管理员令牌鉴权，非法请求无读出受保护资源或写入副作用 | UR-01、03、04 |
| 安全 SR | CFG-SR-02 | 禁止任意 SQL、View 写入及跨 Farm 非法引用 | UR-02、03 |
| 横切 CR | CFG-CR-01 | 公共接口遵守 Common v1_0，状态和诊断可追溯 | UR-01 |
| 横切 CR | CFG-CR-02 | 配置提交与业务服务应用解耦，只有外部显式 Reload | UR-02～04 |

异常 CFG-UR01～CFG-UR04 的每个分支必须映射现有 CFG-UC 和第 14 章验收断言；表中的追溯关系不表示测试已执行。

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

本节业务用例是正式测试分母来源，不以当前已有测试文件决定覆盖范围。每个用例必须建立至少一条可执行且可观察的测试用例映射；正常、异常、边界及必要重启分支按总体设计 v2_3 第 7 章的测试范围和目标分类。性能/可靠性首先确定可复现实测工况与安全不变量；能力测量有效可报告 MEASURED，只有已有正式目标时才评价 TARGET_PASS/FAIL。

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
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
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
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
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


# 9. 对外接口与通信契约

## 9.1 Common（UR-01）

公共接口以冻结的《Common_接口设计_v1_0.md》为唯一规范，旧 Contracts 设计文档不再是规范性来源。本模块专用接口由本章定义，不在此重新复制公共消息字段或枚举。

| Common RPC | Configuration 的职责与适用性 |
|---|---|
| `GetServiceInfo` | 返回实际服务身份、进程角色和启动信息 |
| `GetServiceStatus` | 返回实际 SQLite 健康、状态及依赖 |
| `GetCapabilities` | 如实列出当前注册和支持的能力 |
| `GetMetrics` | 返回实际采集的指标、单位和统计窗口 |
| `GetEvents` | 返回实际事件及规范空结果 |
| `Diagnose` | 有界诊断数据库与通信，不执行管理写入 |
| `GetConfig` | 仅在能够按公共类型化契约表示实际生效引导配置时提供；否则遵循 Common 不适用语义，不将候选或 SQLite 源表冒充生效配置 |
| `ReloadConfig` | 本服务不承担业务模块的配置热加载；明确不支持，不注册旧 `ServiceConfigControl` |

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


## 9.5 专用 Proto 完整字段基线与目标差异

以下逐字段记录工作分支现行 `src/contracts/configuration.proto` 的线协议基线，采用“字段号:类型 字段名”的形式；`repeated`、`optional`、`oneof` 保持原线协议语义。**字段未在本轮修改 Proto，且现行线协议不自动覆盖冻结的目标设计。** 本表替代对旧 Contracts 独立设计书中这些消息结构的依赖。

| 消息名 | 现行字段号、类型及标识 |
|---|---|
| `GetServiceRuntimeConfigRequest` | `1: ServiceType service_type`；`2: string service_id` |
| `ServiceRuntimeConfigResponse` | `1: uint64 revision`；`2: string config_hash`；`3: ServiceType service_type`；`4: string service_id`；`10: CollectorRuntimeConfig collector (oneof config)`；`11: SinkRuntimeConfig sink (oneof config)`；`12: StorageRuntimeConfig storage (oneof config)`；`13: CommanderRuntimeConfig commander (oneof config)`；`14: GatewayRuntimeConfig gateway (oneof config)`；`15: DataGeneratorRuntimeConfig data_generator (oneof config)` |
| `ScalarField` | `1: string column`；`2: windhub.common.v1.ScalarValue value` |
| `ResourceKey` | `1: ResourceType type`；`2: repeated ScalarField key_fields` |
| `ResourceRecord` | `1: ResourceType type`；`2: repeated ScalarField fields` |
| `GetSourceResourceRequest` |  |
| `SourceResourceResponse` |  |
| `ListSourceResourcesRequest` | `1: ResourceType type`；`2: repeated FieldPredicate filters`；`3: uint32 page_size`；`4: string page_token` |
| `ListSourceResourcesResponse` | `1: repeated ResourceRecord resources`；`2: string next_page_token`；`3: uint64 revision` |
| `ViewKey` | `1: ViewType view`；`2: repeated ScalarField key_fields` |
| `ViewRecord` | `1: ViewType view`；`2: repeated ScalarField fields` |
| `GetResourceRequest` |  |
| `ResourceResponse` |  |
| `FieldPredicate` |  |
| `ListResourcesRequest` | `1: ViewType view`；`2: repeated FieldPredicate filters`；`3: uint32 page_size`；`4: string page_token` |
| `ListResourcesResponse` | `1: repeated ViewRecord resources`；`2: string next_page_token`；`3: uint64 revision` |
| `ResourceMutation` | `1: MutationAction action`；`2: ResourceKey key`；`3: ResourceRecord record` |
| `UpdateResourcesRequest` | `1: string request_id`；`2: uint64 expected_revision`；`3: repeated ResourceMutation mutations` |
| `MutationResult` |  |
| `UpdateResourcesResponse` | `1: uint64 revision`；`2: repeated MutationResult results` |
| `RuntimeFarm` |  |
| `RuntimeServiceBase` | `1: string service_id`；`2: string hostname`；`3: string bind_host`；`4: uint32 port`；`5: bool enabled`；`6: string farm_id` |
| `RuntimeDevice` | `1: string device_id`；`2: string farm_id`；`3: string group`；`4: string model_id`；`5: string protocol`；`6: string ip`；`7: uint32 port`；`8: bool enabled`；`9: string device_type`；`10: string point_table_name`；`11: repeated ScalarField protocol_parameters` |
| `RuntimePoint` | `1: string point_name`；`2: string point_set_id`；`3: string business_point_name`；`4: string protocol`；`5: string raw_dtype`；`6: string dtype`；`7: string raw_unit`；`8: string business_unit`；`9: double scale`；`10: double offset`；`11: repeated string point_groups`；`12: repeated ScalarField protocol_address_fields`；`13: string raw_quantity`；`14: string business_quantity`；`15: string raw_unit_symbol`；`16: string business_unit_symbol`；`17: double raw_scale_to_base`；`18: double raw_offset_to_base`；`19: double business_scale_to_base`；`20: double business_offset_to_base` |
| `RuntimePointTable` | `1: string table_name`；`2: string protocol`；`3: repeated RuntimePoint points` |
| `RuntimeBroker` | `1: string id`；`2: string hostname`；`3: uint32 port`；`4: bool enabled` |
| `RuntimeSinkTarget` | `1: string id`；`2: string target_type`；`3: string hostname`；`4: string ip`；`5: uint32 port`；`6: bool enabled`；`7: repeated ScalarField target_parameters` |
| `RuntimeCollectorTask` | `1: string id`；`2: string collector_id`；`3: string device_group`；`4: string point_group`；`5: uint32 interval_ms`；`6: bool enabled`；`7: bool effective_enabled` |
| `RuntimeDeliveryTask` | `1: string id`；`2: string sink_service_id`；`3: string collector_id`；`4: string sink_id`；`5: string device_group`；`6: string point_group`；`7: string data_level`；`8: string delivery_mode`；`9: bool enabled`；`10: bool effective_enabled`；`11: repeated ScalarField delivery_parameters` |
| `RuntimeGatewayTask` | `1: string id`；`2: string gateway_id`；`3: string device_id`；`4: string listen_host`；`5: uint32 listen_port`；`6: bool enabled`；`7: bool effective_enabled`；`8: repeated ScalarField control_parameters`；`9: string gateway_hostname`；`10: uint32 gateway_port` |
| `RuntimeCommanderTask` | `1: string id`；`2: string commander_id`；`3: string device_id`；`4: string gateway_task_id`；`5: bool enabled`；`6: bool effective_enabled` |
| `RuntimeGeneratorTask` | `1: string id`；`2: string generator_id`；`3: string scenario_json`；`4: string model_parameters_json`；`5: bool enabled`；`6: bool effective_enabled` |
| `CollectorRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: RuntimeBroker broker`；`5: repeated RuntimeCollectorTask tasks`；`6: repeated RuntimeDevice devices`；`7: repeated RuntimePointTable point_tables` |
| `SinkRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: RuntimeBroker broker`；`5: repeated RuntimeDeliveryTask deliveries`；`6: repeated RuntimeSinkTarget targets`；`7: repeated RuntimePointTable point_tables`；`8: repeated RuntimeDevice devices` |
| `StorageRuntimeConfig` | `1: RuntimeServiceBase service`；`2: repeated RuntimeFarm farms`；`3: ResourceRecord service_parameters`；`4: RuntimeSinkTarget kafka`；`5: repeated RuntimeDevice devices`；`6: repeated RuntimePointTable point_tables` |
| `CommanderRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: repeated RuntimeCommanderTask tasks`；`5: repeated RuntimeGatewayTask gateway_tasks`；`6: repeated RuntimeDevice devices`；`7: repeated RuntimePointTable point_tables` |
| `GatewayRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: repeated RuntimeGatewayTask tasks`；`5: repeated RuntimeDevice devices`；`6: repeated RuntimePointTable point_tables` |
| `DataGeneratorRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: repeated RuntimeGeneratorTask tasks`；`5: repeated RuntimeDevice devices`；`6: repeated RuntimePointTable point_tables`；`7: repeated RuntimeGatewayTask gateway_tasks` |
| `DatabaseInfo` | `1: string schema_version`；`2: uint64 config_revision`；`3: uint64 database_size_bytes`；`4: bool ready` |
| `DatabaseCheckResult` | `1: bool integrity_ok`；`2: bool foreign_keys_ok`；`3: bool schema_complete`；`4: string schema_version`；`5: repeated string errors` |
| `DatabaseFileHeader` | `1: uint64 total_size_bytes`；`2: string sha256_hex`；`3: string schema_version` |
| `DatabaseChunk` | `1: DatabaseFileHeader header (oneof content)`；`2: bytes data (oneof content)` |
| `DatabaseRestoreResult` | `1: bool restored`；`2: string schema_version`；`3: string message` |

| 枚举名 | 现行数值映射 |
|---|---|
| `ServiceType` | `SERVICE_TYPE_UNSPECIFIED=0`；`SERVICE_COLLECTOR=1`；`SERVICE_SINK=2`；`SERVICE_STORAGE=3`；`SERVICE_COMMANDER=4`；`SERVICE_GATEWAY=5`；`SERVICE_DATA_GENERATOR=6` |
| `ResourceType` | `RESOURCE_TYPE_UNSPECIFIED=0`；`RESOURCE_INST_BROKER=1`；`RESOURCE_INST_DEV_EXT_ADS=2`；`RESOURCE_INST_DEV_EXT_IEC104=3`；`RESOURCE_INST_DEV_EXT_MODBUS=4`；`RESOURCE_INST_DEVICE=5`；`RESOURCE_INST_SINK=6`；`RESOURCE_INST_SINK_EXT_GATEWAY=7`；`RESOURCE_INST_SINK_EXT_KAFKA=8`；`RESOURCE_INST_SINK_EXT_MODBUS=9`；`RESOURCE_INST_SINK_EXT_REDIS=10`；`RESOURCE_META_CONFIG_REVISION=11`；`RESOURCE_META_DATATYPE=12`；`RESOURCE_META_DB_VERSION=13`；`RESOURCE_META_IEC104_COT=14`；`RESOURCE_META_IEC104_TYPE=15`；`RESOURCE_META_PROTOCOL=16`；`RESOURCE_META_PROTOCOL_DATATYPE=17`；`RESOURCE_META_QUANTITY=18`；`RESOURCE_META_UNIT=19`；`RESOURCE_DEV_FARM=20`；`RESOURCE_DEV_GROUP=21`；`RESOURCE_DEV_MODEL=22`；`RESOURCE_PT_BUSINESS_POINT=23`；`RESOURCE_PT_GROUP=24`；`RESOURCE_PT_MEMBER=25`；`RESOURCE_PT_POINT=26`；`RESOURCE_PT_POINT_EXT_ADS=27`；`RESOURCE_PT_POINT_EXT_IEC104=28`；`RESOURCE_PT_POINT_EXT_MODBUS=29`；`RESOURCE_PT_POINT_GROUP=30`；`RESOURCE_PT_SET=31`；`RESOURCE_PT_TABLE=32`；`RESOURCE_SERV_COLLECTOR=33`；`RESOURCE_SERV_COMMANDER=34`；`RESOURCE_SERV_CONFIGURATION=35`；`RESOURCE_SERV_DATA_GENERATOR=36`；`RESOURCE_SERV_GATEWAY=37`；`RESOURCE_SERV_SINK=38`；`RESOURCE_SERV_STORAGE=39`；`RESOURCE_SERV_STORAGE_FARM=40`；`RESOURCE_TASK_COLLECTOR=41`；`RESOURCE_TASK_COMMANDER=42`；`RESOURCE_TASK_DATA_GENERATOR=43`；`RESOURCE_TASK_DELIVERY=44`；`RESOURCE_TASK_GATEWAY=45` |
| `ViewType` | `VIEW_TYPE_UNSPECIFIED=0`；`VIEW_DEV_FARM=1`；`VIEW_INST_DEVICE=2`；`VIEW_INST_SINK=3`；`VIEW_PT_TABLE=4`；`VIEW_SERV_COLLECTOR=5`；`VIEW_SERV_COMMANDER=6`；`VIEW_SERV_CONFIGURATION=7`；`VIEW_SERV_DATA_GENERATOR=8`；`VIEW_SERV_GATEWAY=9`；`VIEW_SERV_SINK=10`；`VIEW_SERV_STORAGE_FARM=11`；`VIEW_SERV_STORAGE=12`；`VIEW_TASK_COLLECTOR=13`；`VIEW_TASK_COMMANDER=14`；`VIEW_TASK_DATA_GENERATOR=15`；`VIEW_TASK_DELIVERY=16`；`VIEW_TASK_GATEWAY=17` |
| `MutationAction` | `MUTATION_ACTION_UNSPECIFIED=0`；`MUTATION_CREATE=1`；`MUTATION_UPDATE=2`；`MUTATION_DELETE=3`；`MUTATION_SET_ENABLED=4` |

**EnergyManager 目标契约差异：**冻结的 EnergyManager v1_15 要求 Configuration 提供 EnergyManager 的类型化完整运行配置，但现行 `ServiceType` 尚无 EnergyManager 枚举，`ServiceRuntimeConfigResponse.oneof config` 也没有 EnergyManager 分支。必须在后续独立契约/编码变更中明确 `EnergyManagerRuntimeConfig` 消息、ServiceType 和 oneof 的**正式字段号**及调用方，按冻结 EnergyManager §9、§11 需求设计；不得在本轮文档中臆造保留号或声称已实现。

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