<h1 class="title">EnergyManager 软件设计</h1>

<p class="subtitle">v1_15 · 20261205 · EnergyManager 软件设计</p>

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
  - 2.6 使用场景、异常及验收覆盖规则
  - 2.7 修订及一致性检查
- 3. 软件需求
  - 3.1 原始需求
  - 3.2 功能需求
  - 3.3 性能需求
  - 3.4 可靠性需求
  - 3.5 安全需求
  - 3.6 横切能力需求
  - 3.7 总—分一致性检查
- 4. 用例视图
  - 4.1 系统边界与参与者
  - 4.2 业务场景与完整用例
  - 4.3 关键业务交互
  - 4.4 用例与原始需求异常全覆盖检查
- 5. 逻辑视图
  - 5.1 系统上下文、Level 1 数据流与组件职责
  - 5.2 关键状态机
  - 5.3 错误类与适用边界
- 6. 进程视图
  - 6.1 进程、线程及协程结构
  - 6.2 生命周期与资源管理
  - 6.3 并发时序、同步与资源预算
  - 6.4 取消、超时与恢复
- 7. 开发视图
  - 7.1 Port–Adapter 目标目录
  - 7.2 分层职责及对应测试
  - 7.3 静态依赖方向与端口实现
  - 7.4 裁剪示例与一致性要求
- 8. 物理视图（部署视图）
  - 8.1 部署拓扑及网络依赖
  - 8.2 配置、资源和故障域
- 9. 对外接口与通信契约
  - 9.1 接口与契约归属
  - 9.2 服务管理及专用接口契约
  - 9.3 接口参数与配置语义
    - 9.3.2 专用接口的 Protobuf 线格式
    - 9.3.3 EnergyManager 运行配置 Protobuf 结构
  - 9.4 关键接口交互与异常语义
- 10. 专题技术设计
  - 10.1 控制目标计算
  - 10.2 功率分配
  - 10.3 设备状态与可控能力
  - 10.4 控制指令下发及结果关联
  - 10.5 契约与需求的对应
  - 10.6 算法实现契约与确定性边界
- 11. 配置设计
  - 11.1 Service 配置
  - 11.2 业务配置
  - 11.3 配置模型与完整性
  - 11.4 类型化运行配置与装配契约
- 12. 测试与验收
  - 12.1 测试目录与文件设计
  - 12.2 二维 Marker 及逐文件矩阵
  - 12.3 测试用例设计
  - 12.4 性能与可靠性测试
  - 12.5 追溯矩阵与验收证据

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

<p class="table-caption">表 2-9 专题技术设计内容与推荐表达</p>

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

<p class="table-caption">表 2-10 设计书与测试实施的责任</p>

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

<p class="table-caption">表 2-11 设计模板派生文件的发布门槛</p>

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

## 3.1 原始需求

### 3.1.1 公共符号、计量约定与代码映射

本节定义全部原始需求共用的数学符号、计量单位和代码字段映射。目标值、实测值、反馈值和可用能力必须分别定义，不得混用。

#### 3.1.1.1 通用规则

本文功率均指三相有功、无功或视在功率，单位原则上采用 `kW`、`kvar`、`kVA`，跨接口必须显式进行单位换算。$P$ 为有功功率，$Q$ 为无功功率，$S$ 为视在功率；$U$ 为电压，$f$ 为电网频率。$i\in\{1,\ldots,N\}$ 为设备索引，$N$ 为设备总数；无设备索引的功率量表示电厂级量，必须在接口契约中指定计量位置（如 PCC 或汇集母线）。当一个控制算法同时使用不同测点时，应明确增加测点下标，不得将不同位置的功率直接混同。

下标采用**物理对象、业务语义、处理阶段**的顺序，多个语义层由逗号分隔。例如 $P_{i,\mathrm{meas,max}}$ 表示第 $i$ 台设备在规定统计窗口内的实测有功最大值，不等于设备能力上限 $P_{i,\max}$。遵守《符号体系.md》约定：单个功率量是标量，设备功率组成的列阵用下划线，例如 $\underline P_{\mathrm{set}}=[P_{1,\mathrm{set}},\ldots,P_{N,\mathrm{set}}]^{\mathsf T}$。下标标识业务意义，不将物理功率误写为几何矢量。

统一采用电源向交流电网送出有功为正，储能充电功率为负；无功正负方向按电厂并网计量方向契约规定，必须在部署配置及协议映射中一致。负号、零值与无效/缺失状态是不同概念，后者应使用独立的有效性和质量字段。

<p class="table-caption">表 3-1 通用下标定义</p>

| 下标 | 英文含义 | 统一语义 |
|---|---|---|
| `meas` | measured | 经采集、单位换算的实测量，不包含控制算法滤波 |
| `filt` | filtered | 由测量量滤波得到的控制反馈量 |
| `ref` | reference | 经模式选择/目标协调后、进入控制律之前的参考值；不是任意上位机原始指令 |
| `ctrl` | control target | UR-01 控制律计算后的电厂级目标 |
| `th` | theoretical | 按模型求得的理论值 |
| `avail` | available | 当前工况下可用能力估计值 |
| `rated` | rated | 设备或电厂铭牌额定值 |
| `min` / `max` | minimum / maximum | 当前物理及运行能力的下界/上界；独立控制区间须同时可行，不表示历史统计极值 |
| `lo` / `hi` | lower / upper | 控制策略施加的下界/上界 |
| `alloc` | allocated | 单机候选分配功率；无设备索引时表示参与设备的待分配总功率 |
| `fixed` | fixed contribution | 非分配设备预计功率贡献 |
| `base` | allocation baseline | 本轮分配使用的可行功率基准 |
| `remain` | remaining | 未分配功率，保留正负方向 |
| `feas` | feasible | 经总能力边界裁剪的可行目标 |
| `up` / `down` | increase / decrease | 功率数值增加或减小的方向 |
| `set` | setpoint | EnergyManager 生成的设备控制设定值；实际发送由 UR-04 执行 |
| `fb` | setpoint feedback | PLC/控制器回读的当前有效设定值，**不是实测输出功率** |

#### 3.1.1.2 电厂级测量、目标与上位机指令

<p class="table-caption">表 3-2 电厂级功率及外部控制指令</p>

| 数学符号 | 名称 | 代码标识符 | 来源与含义 |
|---|---|---|---|
| $P_{\mathrm{meas}}$、$Q_{\mathrm{meas}}$ | 电厂实测有功、无功 | `p_meas`、`q_meas` | 已选控制测点的测量值 |
| $P_{\mathrm{filt}}$、$Q_{\mathrm{filt}}$ | 电厂滤波有功、无功 | `p_filt`、`q_filt` | 控制算法使用的滤波反馈；不包含未声明的测点补偿 |
| $P_{\mathrm{AGC}}$ | AGC 上位机有功指令 | `p_agc` | AGC 提供的绝对有功参考目标；记录来源、时间和有效性 |
| $P_{\mathrm{PFR}}$ | PFR 上位机绝对功率指令 | `p_pfr` | 一次调频事件输入的绝对功率目标 |
| $\Delta P_{\mathrm{PFR}}$ | PFR 功率增量指令 | `delta_p_pfr` | 一次调频提供的相对功率增量；与绝对目标有不同语义 |
| $P_{\mathrm{INR}}$ | 惯量响应绝对功率指令 | `p_inr` | 外部惯量控制给定的绝对功率目标 |
| $\Delta P_{\mathrm{INR}}$ | 惯量响应功率增量指令 | `delta_p_inr` | 外部惯量控制给定的功率增量 |
| $Q_{\mathrm{AVC}}$ | AVC 上位机无功指令 | `q_avc` | 无功控制模式下的绝对无功目标 |
| $Q_{\mathrm{PVR}}$ | 一次调压上位机无功指令 | `q_pvr` | 一次调压动作模式下的绝对无功目标；`PVR` = primary voltage regulation |
| $U_{\mathrm{ref}}$、$\cos\varphi_{\mathrm{ref}}$ | 电压、功率因数参考值 | `u_ref`、`power_factor_ref` | 由 AVC 选定控制模式使用，不能和绝对无功目标同时独立约束同一通道 |
| $P_{\mathrm{ref}}$、$Q_{\mathrm{ref}}$ | 模式协调后的功率参考值 | `p_ref`、`q_ref` | 按 AGC/PFR/惯量及 AVC/一次调压模式选择或计算的内部参考值 |
| $P_{\mathrm{ctrl}}$、$Q_{\mathrm{ctrl}}$ | 最终电厂功率控制目标 | `p_ctrl`、`q_ctrl` | UR-01 输出，供后续分配使用 |
| $P_{\mathrm{rated}}$ | 电厂额定有功 | `p_rated` | 电厂额定有功容量 |
| $P_{\mathrm{avail}}$ | 电厂可用有功 | `p_avail` | 电厂当前可用有功估计；不可将其直接等同于额定容量 |

`PFR` 表示一次调频（primary frequency response），`INR` 表示惯量响应（inertial response），`PVR` 表示一次调压（primary voltage regulation），`AVC` 表示自动电压/无功控制。上位机指令专用业务下标，不使用 $P_{\mathrm{ref}}$ 混称全部原始外部指令。对同一事件的 `p_pfr` 与 `delta_p_pfr`、`p_inr` 与 `delta_p_inr`，应以输入模式字段指定哪一项生效，不应简单相加。

#### 3.1.1.3 单机运行量、能力与分配结果

<p class="table-caption">表 3-3 单机功率、能力及控制边界</p>

| 数学符号 | 名称 | 单机代码字段 | 定义 |
|---|---|---|---|
| $P_{i,\mathrm{meas}}$、$Q_{i,\mathrm{meas}}$ | 单机实测功率 | `p_meas`、`q_meas` | 设备实际输出的有功和无功 |
| $P_{i,\mathrm{filt}}$、$Q_{i,\mathrm{filt}}$ | 单机滤波功率 | `p_filt`、`q_filt` | 设备测量值经明确算法滤波后的量 |
| $P_{i,\mathrm{th}}$ | 理论有功 | `p_th` | 资源与设备模型估算的理论输出 |
| $P_{i,\mathrm{avail}}$ | 可用有功 | `p_avail` | 资源及可用运行状态下能够提供的功率；储能需按充/放电方向建模 |
| $P_{i,\mathrm{rated}}$、$Q_{i,\mathrm{rated}}$、$S_{i,\mathrm{rated}}$ | 额定有功、无功、视在功率 | `p_rated`、`q_rated`、`s_rated` | 铭牌额定值；无功无单一额定值时不强制定义 $Q_{i,\mathrm{rated}}$ |
| $P_{i,\min}$、$P_{i,\max}$ | 当前有功能力下/上限 | `p_min`、`p_max` | 基于设备状态及物理、运行约束形成的同时可用能力边界 |
| $Q_{i,\min}$、$Q_{i,\max}$ | 当前无功能力下/上限 | `q_min`、`q_max` | 基于设备物理约束且与有功能力区间同时可行的无功能力边界 |
| $P_{i,\mathrm{lo}}$、$P_{i,\mathrm{hi}}$ | 有功控制下/上限 | `p_lo`、`p_hi` | 控制策略追加的允许范围 |
| $Q_{i,\mathrm{lo}}$、$Q_{i,\mathrm{hi}}$ | 无功控制下/上限 | `q_lo`、`q_hi` | 控制策略追加的允许范围 |
| $P_{i,\mathrm{alloc}}$、$Q_{i,\mathrm{alloc}}$ | 有功、无功候选分配值 | `p_alloc`、`q_alloc` | UR-02 分配中间结果 |
| $P_{i,\mathrm{set}}$、$Q_{i,\mathrm{set}}$ | 最终设备指令 | `p_set`、`q_set` | 经执行约束处理后准备下发的设定值 |
| $P_{i,\mathrm{fb}}$、$Q_{i,\mathrm{fb}}$ | 设备设定值回读 | `p_fb`、`q_fb` | PLC 回读的有效设定值，不能作为设备实测功率 |
| $S_{i,\max}$ | 当前最大允许视在功率 | `s_max` | 当前工况设备允许的视在功率上限 |

在策略控制上下限均位于物理能力边界内时，正常可行的连续设定值满足：

$$
P_{i,\min}\le P_{i,\mathrm{lo}}\le P_{i,\mathrm{set}}\le P_{i,\mathrm{hi}}\le P_{i,\max}.
$$

$$
Q_{i,\min}\le Q_{i,\mathrm{lo}}\le Q_{i,\mathrm{set}}\le Q_{i,\mathrm{hi}}\le Q_{i,\max}.
$$

若策略控制上下限超出设备能力，须取有效交集并记录限制来源；交集为空时报告不可行，不得假设约束恒成立。对于采用视在功率圆能力模型的设备，设备能力还满足 $P_i^2+Q_i^2\le S_{i,\max}^2$；真实设备能力曲线不一定是完整圆形。$P_{i,\max}$ 为**当前能力上限**，不是实测统计最大值；统计最大值需写成 $P_{i,\mathrm{meas,max}}$ 并明确时间窗口。

设备接口必须另外声明命令类型。对于风机的**限发上限指令**，$P_{i,\mathrm{set}}$ 表示允许输出的有功上限，不能推定设备实测功率等于该数值；对于储能功率跟踪模式，$P_{i,\mathrm{set}}$ 可以表示目标功率。$P_{i,\mathrm{fb}}$ 只表示同类型设定值的 PLC 回读。若设备支持独立的上下限设定寄存器，才进一步使用 $P_{i,\mathrm{lo,set}}$、$P_{i,\mathrm{hi,set}}$ 和对应 `fb` 下标，避免将一种指令误用为另一种。

#### 3.1.1.4 测量及控制算法辅助变量

<p class="table-caption">表 3-4 电气与控制算法变量</p>

| 符号 | 代码标识符 | 含义 |
|---|---|---|
| $U_{\mathrm{meas}}$、$U_{\mathrm{filt}}$ | `u_meas`、`u_filt` | 电厂控制点电压实测值及滤波值 |
| $f_{\mathrm{meas}}$、$f_{\mathrm{filt}}$ | `f_meas`、`f_filt` | 电网频率实测值及滤波值 |
| $\dot f_{\mathrm{filt}}$ | `df_dt_filt` | 依据有效采样时标求得并适当滤波的频率变化率 |
| $S_{\mathrm{meas}}$ | `s_meas` | 电厂实测视在功率 |
| $\cos\varphi_{\mathrm{meas}}$ | `power_factor_meas` | 电厂实测功率因数；方向需独立明确 |
| $P_0$、$Q_0$ | `p_0`、`q_0` | 控制事件或模式切换时按算法锁定的功率基准，时间语义须明确 |
| $P_{\mathrm{AGC},0}$ | `p_agc_0` | PFR 触发时的 AGC 指令基准 |
| $\Delta P$、$\Delta Q$ | `delta_p`、`delta_q` | 当前控制目标与同测点滤波测量值之差 |
| $\Delta P_i$、$\Delta Q_i$ | `delta_p`、`delta_q`（设备字段） | 单机调节增量；必须定义相对于哪个基准 |
| $\varepsilon_P$、$\varepsilon_Q$ | `epsilon_p`、`epsilon_q` | 控制死区 |
| $T_{P,\mathrm{ctrl}}$、$T_{Q,\mathrm{ctrl}}$ | `t_p_ctrl`、`t_q_ctrl` | UR-01 有功、无功目标计算周期，按模式配置，单位 s |
| $T_P$、$T_Q$ | `t_p`、`t_q` | UR-02 有功、无功分配周期；可按控制模式独立配置，单位 s |
| $R_{i,P}$、$R_{i,Q}$ | `r_p`、`r_q`（设备字段） | 当前允许有功/无功变化率 |
| $w_i$ | `weight`（设备字段） | 当前通道及方向的非负分配权重；混合权重归一化后无量纲 |
| $\mathcal A_P$、$\mathcal A_Q$ | `active_devices_p`、`active_devices_q` | 当前有功、无功可调设备集合 |
| $K_{p,P}$、$K_{p,\mathrm{PFR}}$、$K_U$、$K_{QU}$、$K_J$ | `kp_p`、`kp_pfr`、`k_u`、`k_qu`、`k_j` | 对应控制律系数，量纲按控制律定义 |
| $\sigma$ | `q_direction` | 无功方向符号，取 $-1$ 或 $+1$ |

例如同一控制点且采用有效滤波量时，闭环偏差统一定义为：

$$
\boxed{\Delta P=P_{\mathrm{ctrl}}-P_{\mathrm{filt}},\qquad
\Delta Q=Q_{\mathrm{ctrl}}-Q_{\mathrm{filt}}.}
$$

#### 3.1.1.5 功率分配及配置辅助符号

<p class="table-caption">表 3-5 功率分配辅助符号</p>

| 数学符号 | 代码标识符 | 单位 | 含义 |
|---|---|---|---|
| $P_{\mathrm{fixed}}$、$Q_{\mathrm{fixed}}$ | `p_fixed`、`q_fixed` | kW、kvar | 非分配设备预计功率贡献，统一至分配计量位置 |
| $P_{\mathrm{alloc}}$、$Q_{\mathrm{alloc}}$ | `p_alloc`、`q_alloc` | kW、kvar | 参与设备原始待分配总目标 |
| $P_{\mathrm{alloc,feas}}$、$Q_{\mathrm{alloc,feas}}$ | `p_alloc_feas`、`q_alloc_feas` | kW、kvar | 裁剪至参与设备总可行区间后的目标 |
| $P_{i,\mathrm{alloc,min}}$、$P_{i,\mathrm{alloc,max}}$ | `device.p_alloc_min`、`device.p_alloc_max` | kW | 本轮有效分配下、上界；不是独立配置项 |
| $Q_{i,\mathrm{alloc,min}}$、$Q_{i,\mathrm{alloc,max}}$ | `device.q_alloc_min`、`device.q_alloc_max` | kvar | 对应无功有效分配边界 |
| $P_{i,\mathrm{base}}$、$Q_{i,\mathrm{base}}$ | `device.p_base`、`device.q_base` | kW、kvar | 本轮可行分配基准 |
| $\Delta P_{\mathrm{alloc}}$、$\Delta Q_{\mathrm{alloc}}$ | `delta_p_alloc`、`delta_q_alloc` | kW、kvar | 可行待分配目标与参与设备基准和之差 |
| $\Delta P_{\mathrm{remain}}$、$\Delta Q_{\mathrm{remain}}$ | `delta_p_remain`、`delta_q_remain` | kW、kvar | 原始目标与最终预计分配功率和之差；迭代内以可行目标计算局部剩余量 |
| $H_{i,P,\mathrm{up}}$、$H_{i,P,\mathrm{down}}$ | `device.h_p_up`、`device.h_p_down` | kW | 基准到有效上、下界的非负余量 |
| $H_{i,Q,\mathrm{up}}$、$H_{i,Q,\mathrm{down}}$ | `device.h_q_up`、`device.h_q_down` | kvar | 对应无功调节余量 |
| $\mathcal A_P^{(k)}$、$\mathcal A_Q^{(k)}$ | `active_devices_p`、`active_devices_q`（迭代局部集合） | — | 第 $k$ 轮具有对应方向剩余调节能力的设备集合 |
| $w_i^{[k]}$ | `weight_components` 的第 $k$ 类设备权重 | 按基础权重 | 混合权重归一化前的单机基础权重 |
| $\lambda$ | `lambda_value` | 按权重定义 | 有界加权分配的单变量求根参数 |
| $k$、$j$ | `iteration`、`device_index` | — | 迭代索引、求和设备索引 |
| $\tau_P$、$\tau_Q$ | `tau_p`、`tau_q` | kW、kvar | 分配数值容差，不等同于控制死区 |
| $n_{\max}$ | `n_max` | — | 分配或求解迭代次数上限（各算法配置域独立） |
| $t_{\max}$ | `t_max` | s | 优化求解时间上限 |
| $\alpha_{k,\mathrm{weight}}$ | `weight_mix` 的第 $k$ 项 | — | 归一化分配权重组合系数 |
| $\alpha_{k,\mathrm{obj}}$ | `objective_weights` 的第 $k$ 项 | — | 归一化子目标组合系数 |
| $J$、$J_k$ | `objective`、`objective_terms` | 按目标模型 | 总目标函数及第 $k$ 项子目标 |
| $\eta$ | `eta` | — | 目标负荷率 |
| $C_i$、$D_i$ | `cost_model`、`damage_model` | 按模型 | 单机运行成本及疲劳损伤模型 |
| $k_{\mathrm{AGC,set}}$、$k_{\mathrm{AGC}}$ | `k_agc_set`、`k_agc` | — | PFR 同向 AGC 配置混合系数及本事件生效系数 |
| $\Delta P_{\mathrm{AGC}}$ | `delta_p_agc` | kW | PFR 期间相对于事件初始 AGC 指令的变化量 |
| $e_P$ | `e_p` | kW | AGC 跟踪误差，不是粗细调阈值 |
| $\cos\varphi_{i,\mathrm{rated}}$ | `device.power_factor_rated` | — | 单机额定功率因数；用于 UR-03 能力模型，不等于无功控制目标 |
| $P_{i,\mathrm{fixed,set}}$、$Q_{i,\mathrm{fixed,set}}$ | `device.p_fixed_set`、`device.q_fixed_set` | kW、kvar | 具有控制权时的固定控制设定值 |
| $P_{i,\mathrm{standby,set}}$、$Q_{i,\mathrm{standby,set}}$ | `device.p_standby_set`、`device.q_standby_set` | kW、kvar | 设备接口允许时的待机设定值 |

符号表中的配置参数以第 3.1 节对应需求的配置清单为准；动态能力、测量值、局部集合及求解中间量不是配置项。分配公式以有功为例，无功采用对应的 $Q$ 符号、权重及能力边界，不引入联合 P/Q 优化。无功容量权重必须非负，按额定无功能力（存在时）或相应方向能力计算，不使用带符号的瞬时无功作为权重。

#### 3.1.1.6 设备状态、配置及数据属性符号

离散量、枚举和结构化对象也采用统一符号。$b$ 表示布尔标志，$m$ 表示枚举状态，$d$ 表示标识，花体字母表示配置、映射或能力域等对象；不将它们视为可作数值运算的标量。测点索引 $j$ 在本节表示设备内测点索引，区别于分配公式中的设备求和索引。`rep` 表示设备报告值，`fb` 仍仅用于设定值回读。

<p class="table-caption">表 3-6 设备状态与配置新增符号</p>

| 数学符号 | 名称 | 代码标识符 | 单位 | 定义 |
| --- | --- | --- | --- | --- |
| $d_{i,\mathrm{id}}$ | 设备标识 | `device_id` | — | 唯一标识，区别于数学索引 i |
| $d_{i,\mathrm{type}}$ | 设备类型 | `device_type` | — | 风机、光伏、储能、SVG 等 |
| $d_{i,\mathrm{model}}$ | 设备型号 | `device_model` | — | 关联模型及参数 |
| $\mathcal M_{i,\mathrm{point}}$ | 业务测点映射 | `point_mapping` | — | 业务标识、数据类型、单位及来源 |
| $\mathcal M_{i,\mathrm{cmd}}$ | 指令类型及控制点映射 | `command_mapping` | — | 每通道声明限发上限或跟踪指令、控制点及单位 |
| $R_{i,P,\mathrm{rated}}, R_{i,Q,\mathrm{rated}}$ | 配置变化率上限 | `r_p_rated` / `r_q_rated` | kW/s / kvar/s | 设备允许变化率的配置上界，非动态变化率 |
| $b_{i,\mathrm{sample}}$ | 样板机标志 | `is_sample` | — | 有功样板机属性 |
| $m_{i,P,\mathrm{dispatch}}, m_{i,Q,\mathrm{dispatch}}$ | 有功、无功调度属性 | `dispatch_policy` | — | 按通道配置参与、自由、固定、只读 |
| $F_i$ | 理论功率模型 | `power_model` | — | 设备报告、功率曲线或资源模型的配置及参数 |
| $\mathcal C_i$ | 设备能力模型 | `capability_model` | — | 设备物理可行域模型及参数 |
| $T_{\mathrm{state}}$ | 状态更新周期 | `t_state` | s | 状态更新任务周期 |
| $T_{i,j,\mathrm{valid}}$ | 测点有效期 | `t_valid` | s | 按设备及测点配置或继承类别默认值 |
| $T_{i,P,\mathrm{filt}}, T_{i,Q,\mathrm{filt}}$ | 有功、无功滤波时间常数 | `t_p_filt` / `t_q_filt` | s | 零表示不滤波 |
| $S_{i,\mathrm{meas}}$ | 实测视在功率 | `s_meas` | kVA | 通用，支持时 |
| $U_{i,\mathrm{meas}}, I_{i,\mathrm{meas}}$ | 实测电压、电流 | `u_meas` / `i_meas` | V / A | 通用，按模型需要 |
| $\cos\varphi_{i,\mathrm{meas}}$ | 实测功率因数 | `power_factor_meas` | — | 通用，支持时 |
| $P_{i,\mathrm{avail,rep}}$ | 设备报告可用有功 | `p_avail_rep` | kW | 支持时；报告值非设定值回读 |
| $P_{i,\mathrm{min,rep}}, P_{i,\mathrm{max,rep}}$ | 设备报告有功能力下、上限 | `p_min_rep` / `p_max_rep` | kW | 支持时 |
| $Q_{i,\mathrm{min,rep}}, Q_{i,\mathrm{max,rep}}$ | 设备报告无功能力下、上限 | `q_min_rep` / `q_max_rep` | kvar | 支持时 |
| $\gamma_i$ | 变流器可用容量比例 | `gamma` | — | 变流器设备；须明确其物理含义 |
| $\gamma_{i,P}$ | 有功降额比例 | `gamma_p` | — | 设备报告或模型派生，不是固定配置 |
| $m_{i,\mathrm{run,rep}}$ | 设备报告运行状态 | `run_state_rep` | — | 通用；按设备状态码映射 |
| $b_{i,\mathrm{standby}}, b_{i,\mathrm{fault}}, b_{i,\mathrm{maintenance}}, b_{i,\mathrm{grid}}$ | 待机、故障、检修、并网标志 | `is_standby` / `is_fault` / `is_maintenance` / `is_grid_connected` | — | 通用；按设备测点或状态码派生 |
| $m_{i,\mathrm{local,rep}}$ | 就地或远程控制状态 | `local_state_rep` | — | 通用；远程不自动等于本模块有权控制 |
| $b_{i,P,\mathrm{enable}}, b_{i,Q,\mathrm{enable}}$ | 有功、无功控制使能 | `p_enabled` / `q_enabled` | — | 通用 |
| $b_{i,P,\mathrm{ext}}, b_{i,Q,\mathrm{ext}}$ | 外部有功、无功限功率或接管 | `p_external` / `q_external` | — | 通用 |
| $b_{i,\mathrm{derate}}, b_{i,\mathrm{test}}$ | 自动降额、独立测试标志 | `is_derated` / `is_test` | — | 通用，支持时 |
| $v_i, \beta_i, \Omega_i$ | 风速、桨距角、风轮转速 | `wind_speed` / `pitch_angle` / `rotor_speed` | m/s / ° / rad/s | 风机；多叶片须按模型声明聚合或索引 |
| $G_i, \theta_i$ | 太阳辐照度、组件温度 | `irradiance` / `module_temperature` | W/m² / °C | 光伏 |
| $\mathrm{SOC}_i, \mathrm{SOH}_i$ | 荷电状态、健康状态 | `soc` / `soh` | — | 储能；统一为 0 至 1 |
| $P_{i,\mathrm{ch,max}}, P_{i,\mathrm{dis,max}}$ | 允许充电、放电功率幅值 | `p_ch_max` / `p_dis_max` | kW | 储能；均非负 |
| $t_{i,j,\mathrm{meas}}$ | 测点源时间戳 | `timestamp` | s | 通用；统一时标 |
| $q_{i,j,\mathrm{data}}$ | 测点质量 | `quality` | — | 通用；按数据契约映射质量枚举 |
| $m_{i,\mathrm{comm,rep}}$ | 报告通信状态 | `comm_state_rep` | — | 可用时；否则根据有效期及采集状态判断 |
| $\mathcal D_i$ | 设备状态记录 | `device_state` | — | 含配置引用、测量值、状态及派生能力；原子发布 |
| $\mathcal K_i$ | 设备配置记录 | `device_config` | — | 含已生效设备基本配置及映射 |
| $m_{i,\mathrm{comm}}$ | 通信状态 | `comm_state` | — | 正常、中断、过期或未知 |
| $m_{i,\mathrm{run}}$ | 运行状态 | `run_state` | — | 运行、待机、停机、故障、检修或未知 |
| $m_{i,P,\mathrm{owner}}, m_{i,Q,\mathrm{owner}}$ | 有功、无功控制权 | `p_owner` / `q_owner` | — | 本模块、外部、就地、未知 |
| $b_{i,P,\mathrm{ctrl}}, b_{i,Q,\mathrm{ctrl}}$ | 有功、无功可控标志 | `p_controllable` / `q_controllable` | — | 有控制权且相应通道允许控制 |
| $m_{i,P,\mathrm{limit}}, m_{i,Q,\mathrm{limit}}$ | 有功、无功限制状态 | `p_limit_state` / `q_limit_state` | — | 自由、EMS 限制、外部限制、设备降额或未知 |
| $b_{i,j,\mathrm{valid}}$ | 测点有效标志 | `valid` | — | 按质量、时标及必需性判定 |
| $b_{i,P,\mathrm{valid}}, b_{i,Q,\mathrm{valid}}$ | 有功、无功能力有效标志 | `p_valid` / `q_valid` | — | 相关必需输入及能力模型有效 |
| $t_{i,\mathrm{state}}$ | 状态更新时间 | `state_timestamp` | s | 状态记录发布时间；不替代测点时间戳 |
| $e_{i,\mathrm{state}}$ | 状态更新诊断 | `state_diagnostics` | — | 异常原因及限制来源集合 |
| $\Delta t_{i,j}$ | 相邻有效样本时差 | `delta_t` | s | 按测点源时标计算 |
| $\alpha_{i,P}, \alpha_{i,Q}$ | 滤波系数 | `alpha_p` / `alpha_q` | — | 动态计算，不配置 |
| $t$ | 当前时刻 | `now` | s | 与源时间戳使用同一时标 |
| $\mathcal B_i$ | 独立分配能力矩形 | `capability_box` | — | 物理可行域内的有功、无功区间笛卡尔积 |
| $P_i, Q_i$ | 设备有功、无功运行点 | `p` / `q` | kW / kvar | 能力域中的变量，不等于指令或回读 |

新增能力计算及有效性符号如下。`phy` 表示独立控制容量分配之前的物理投影或物理约束；`reserve` 表示用于构造同时可行区间的容量预留，不是调度设定值。

<p class="table-caption">表 3-7 独立控制能力及有效性辅助符号</p>

| 数学符号 | 代码标识符 | 单位 | 定义 |
|---|---|---|---|
| $P_{i,\mathrm{phy,min}},P_{i,\mathrm{phy,max}}$ | `p_phy_min` / `p_phy_max` | kW | 当前物理域的有功投影下、上界，不能与无功投影任意组合 |
| $Q_{i,\mathrm{phy,min}},Q_{i,\mathrm{phy,max}}$ | `q_phy_min` / `q_phy_max` | kvar | 当前物理域的无功投影下、上界 |
| $m_{i,\mathrm{cap}}$ | `capability_policy` | — | 容量区间构造策略：设备保证矩形、有功优先、无功优先、双通道容量预留 |
| $P_{i,\mathrm{reserve}},Q_{i,\mathrm{reserve}}$ | `p_reserve` / `q_reserve` | kW / kvar | 容量预留幅值；仅在所选策略需要时配置 |
| $\mathcal I_{i,P},\mathcal I_{i,Q}$ | `p_reachable_interval` / `q_reachable_interval` | kW / kvar | 当前及未完成指令可能导致的实际运行区间，包含只读通道的可信运行范围 |
| $b_{i,P,\mathrm{meas,valid}},b_{i,Q,\mathrm{meas,valid}}$ | `p_meas_valid` / `q_meas_valid` | — | 测量有效性，与能力及控制权独立 |
| $b_{i,P,\mathrm{owner,valid}},b_{i,Q,\mathrm{owner,valid}}$ | `p_owner_valid` / `q_owner_valid` | — | 控制权判定所需证据有效 |
| $b_{i,\mathrm{th,valid}},b_{i,\mathrm{avail,valid}}$ | `p_th_valid` / `p_avail_valid` | — | 理论及可用有功各自有效 |

原有单机功率、额定参数、控制边界、固定及待机设定值、变化率等符号沿用表 3-3 至表 3-5；不得另起别名。

#### 3.1.1.7 数学符号到代码的转换规则

数学下标与代码字段使用**确定性映射**，不得按开发者个人习惯临时缩写。Python 字段、局部变量和配置字段遵守《Python代码规范.md》的 `snake_case`；对于同一业务概念，在 Protobuf、SQLite、YAML、JSON 等契约中也应保持相同的英文词根，已有外部协议点名通过映射层适配，不修改第三方 PLC 原始点名。

1. 功率等物理量首字母转成小写：$P\mapsto$ `p`、$Q\mapsto$ `q`、$S\mapsto$ `s`、$U\mapsto$ `u`、$f\mapsto$ `f`。
2. **数学下标逗号转换为一个下划线**，下标组合按原顺序排列：$P_{\mathrm{meas,max}}\mapsto$ `p_meas_max`，$P_{i,\mathrm{lo,set}}\mapsto$ 单机字段 `p_lo_set`。
3. 第 $i$ 台设备的索引是**记录键或数组索引**，不进入字段名：$P_{i,\mathrm{meas}}\mapsto$ `device.p_meas` 或 `devices[i].p_meas`；不要定义 `p_i_meas`，也不应以 `p_1_meas`、`p_2_meas` 构造动态字段。
4. 数学特殊记号映射如下：$\Delta P\mapsto$ `delta_p`；$\dot f_{\mathrm{filt}}\mapsto$ `df_dt_filt`；$P_0\mapsto$ `p_0`；$P_{\mathrm{AGC},0}\mapsto$ `p_agc_0`；$\cos\varphi_{\mathrm{ref}}\mapsto$ `power_factor_ref`。
5. 控制业务缩略语用小写：`AGC`→`agc`、`PFR`→`pfr`、`INR`→`inr`、`AVC`→`avc`、`PVR`→`pvr`。不得同时使用 `inertia`、`inr` 等两套字段名表示同一契约变量。
6. 字段名**不承载单位、测点、有效性及时间戳的隐式假设**；这些信息通过明确的接口字段、类型和契约指定。绝对功率指令和功率增量指令须使用不同字段与输入模式。
7. 若算法需按当前有效能力与附加控制限制计算交集，代码字段仍分别保留 `p_min/p_max` 和 `p_lo/p_hi`；不得将它们合并或同义替换。

<p class="table-caption">表 3-8 数学符号及接口命名映射示例</p>

| 数学符号 | Python／接口字段 | 说明 |
|---|---|---|
| $P_{\mathrm{AGC}}$ | `p_agc` | 上位 AGC 指令 |
| $P_{\mathrm{PFR}}$、$\Delta P_{\mathrm{PFR}}$ | `p_pfr`、`delta_p_pfr` | PFR 绝对目标或增量 |
| $P_{\mathrm{INR}}$、$\Delta P_{\mathrm{INR}}$ | `p_inr`、`delta_p_inr` | 惯量绝对目标或增量 |
| $Q_{\mathrm{AVC}}$、$Q_{\mathrm{PVR}}$ | `q_avc`、`q_pvr` | AVC 与一次调压指令 |
| $P_{\mathrm{filt}}$ | `p_filt` | 电厂滤波实测功率 |
| $P_{i,\mathrm{avail}}$ | `device.p_avail` | 单机可用功率 |
| $P_{i,\max}$、$P_{i,\mathrm{hi}}$ | `device.p_max`、`device.p_hi` | 当前能力上限与控制上限，不可互换 |
| $P_{i,\mathrm{alloc}}$ | `device.p_alloc` | 单机分配候选值 |
| $P_{i,\mathrm{set}}$、$P_{i,\mathrm{fb}}$ | `device.p_set`、`device.p_fb` | 控制指令与 PLC 设定回读 |

除前述已固定简写外，新增术语须先在本章定义数学符号、物理意义、代码标识符及单位，再进入需求公式和接口契约；禁止为同一概念引入多个代码别名。

---

#### 3.1.1.8 控制执行与服务管理辅助符号

<p class="table-caption">表 3-9 控制执行符号</p>

| 数学符号 | 代码标识符 | 单位 | 定义 |
|---|---|---|---|
| $b_{i,P,\mathrm{set}},b_{i,Q,\mathrm{set}}$ | `p_set_valid` / `q_set_valid` | — | 本轮设定值有效标志 |
| $t_{i,P,\mathrm{set}},t_{i,Q,\mathrm{set}}$ | `p_set_at` / `q_set_at` | s | 设定值生成时间 |
| $b_{i,P,\mathrm{send}},b_{i,Q,\mathrm{send}}$ | `p_send` / `q_send` | — | 执行前复核允许提交 |
| $b_{i,P,\mathrm{fresh}},b_{i,Q,\mathrm{fresh}}$ | `p_fresh` / `q_fresh` | — | 设定值仍在有效期内 |
| $b_{i,P,\mathrm{consistent}},b_{i,Q,\mathrm{consistent}}$ | `p_consistent` / `q_consistent` | — | 当前配置、权限、目标及安全边界一致 |
| $P_{i,\mathrm{sent}},Q_{i,\mathrm{sent}}$ | `p_sent` / `q_sent` | kW / kvar | 最近受理的设定值，不等同成功执行、回读或实测 |
| $t_{i,P,\mathrm{sent}},t_{i,Q,\mathrm{sent}}$ | `p_sent_at` / `q_sent_at` | s | 最近受理时间 |
| $t_{i,P,\mathrm{expire}},t_{i,Q,\mathrm{expire}}$ | `p_expires_at` / `q_expires_at` | s | 指令截止时间 |
| $d_{i,\mathrm{rev}}$ | `expected_revision` | — | Commander 设备配置修订号 |
| $d_{i,\mathrm{point}}$ | `point_id` | — | 当前指令对应控制点标识 |
| $d_{\mathrm{request}},d_{\mathrm{command}}$ | `request_id` / `command_id` | — | 请求及单条指令标识；不同 RPC 各有请求命名空间 |
| $x_{i,\mathrm{cmd}}$ | `command_value` | 按控制点 | 实际提交的类型化标量 |
| $t_{\mathrm{submit}},t_{\mathrm{command}}$ | `submitted_at` / `updated_at` | s | 提交及执行结果时标 |
| $b_{\mathrm{accepted}},b_{\mathrm{settled}}$ | `accepted` / `io_settled` | — | 受理及 I/O 结束标志，语义独立 |
| $m_{\mathrm{command}},m_{\mathrm{outcome}}$ | `state` / `outcome` | — | Commander 执行状态及结果 |
| $e_{\mathrm{command}},s_{\mathrm{command}}$ | `error_code` / `message` | — | 指令错误及说明 |
| $m_{i,\mathrm{send}}$ | `send_disposition` | — | 单机通道本轮下发处置 |
| $\mathcal E_i$ | `command_execution` | — | 单机指令执行记录，关联原周期及通道 |
| $d_{\mathrm{commander}}$ | `commander_endpoint` | — | Commander 服务地址 |
| $T_{\mathrm{send}},T_{\mathrm{rpc}},T_{\mathrm{query}}$ | `t_send` / `t_rpc` / `t_query` | s | 下发周期、RPC 超时、查询周期 |
| $\varepsilon_{P,\mathrm{send}},\varepsilon_{Q,\mathrm{send}}$ | `epsilon_p_send` / `epsilon_q_send` | kW / kvar | 指令变化阈值 |
| $T_{P,\mathrm{expire}},T_{Q,\mathrm{expire}}$ | `t_p_expire` / `t_q_expire` | s | 原始设定值有效期 |
| $T_{P,\mathrm{resend}},T_{Q,\mathrm{resend}}$ | `t_p_resend` / `t_q_resend` | s | 周期重发间隔 |
| $n_{\mathrm{batch,max}}$ | `batch_size` | — | 最大批量指令数 |

<p class="table-caption">表 3-10 管理、遥控与遥调符号</p>

| 数学符号 | 代码标识符 | 单位 | 定义 |
|---|---|---|---|
| $\mathcal K$ | `config` | — | 完整生效配置对象 |
| $n_{\mathrm{config,rev}},d_{\mathrm{config,hash}},t_{\mathrm{config,loaded}}$ | `config_revision` / `config_hash` / `config_loaded_at` | — / — / s | 当前实际生效配置摘要 |
| $m$ | `mode` | — | 控制模式索引 |
| $b_{m,\mathrm{cfg}}$ | `enabled` | — | 持久配置中的模式许可 |
| $b_{\mathrm{serv,run}},b_{m,\mathrm{run}}$ | `control_enabled` / `mode_enabled` | — | 整体及各模式运行遥控使能 |
| $b_{i,P,\mathrm{run}},b_{i,Q,\mathrm{run}}$ | `p_control_enabled` / `q_control_enabled` | — | 单机通道运行遥控使能，不等同 PLC 报告使能 |
| $b_{\mathrm{enable,req}},b_{\mathrm{enable,eff}}$ | `enabled` / `effective_enabled` | — | 遥控请求值及实际生效运行许可（请求／响应上下文） |
| $m_{\mathrm{scope}},m_{\mathrm{channel}}$ | `scope` / `channel` | — | 操作或订阅对象范围、控制通道 |
| $m_{\mathrm{ctrl}},m_{P,\mathrm{ctrl}},m_{Q,\mathrm{ctrl}}$ | `control_mode` / `p_control_mode` / `q_control_mode` | — | 目标所属模式、当前实际选用有功／无功模式 |
| $m_{\mathrm{source}},m_{\mathrm{target}},m_{\mathrm{law}}$ | `target_source` / `target_mode` / `control_law` | — | 目标来源、输入方式及控制律 |
| $b_{\mathrm{action}},d_{\mathrm{event}}$ | `action_active` / `event_id` | — | 动作状态及控制事件标识，区别于使能 |
| $t_{\mathrm{target}},t_{\mathrm{target,expire}},b_{\mathrm{target,valid}}$ | `target_timestamp` / `expires_at` / `target_valid` | s / s / — | 目标生成时间、有效截止及有效性 |
| $b_{P,\mathrm{ctrl,valid}},b_{Q,\mathrm{ctrl,valid}}$ | `p_ctrl_valid` / `q_ctrl_valid` | — | UR-01 各通道控制目标有效标志 |
| $e_{\mathrm{rpc}},s_{\mathrm{rpc}},t_{\mathrm{rpc}}$ | `error_code` / `message` / `processed_at` | — / — / s | 管理／遥控／遥调处理错误、说明及时间 |
| $d_{\mathrm{serv}},d_{\mathrm{bind}},n_{\mathrm{port}}$ | `service_id` / `bind_host` / `port` | — | 服务身份、监听地址及端口 |
| $d_{\mathrm{config}},d_{\mathrm{redis}}$ | `configuration_endpoint` / `redis_endpoint` | — | 依赖服务地址 |
| $T_{\mathrm{config,rpc}},T_{\mathrm{target,max}}$ | `t_config_rpc` / `t_target_max` | s | 配置请求超时及遥调目标最大有效期 |
| $\mathcal K_{\mathrm{run}}$ | `startup_control_policy` | — | 启动运行使能策略 |

<p class="table-caption">表 3-11 控制过程订阅辅助符号</p>

| 数学符号 | 代码标识符 | 单位 | 定义 |
|---|---|---|---|
| $\mathcal A_{\mathrm{sub}}$ | `device_ids` | — | 订阅设备标识集合 |
| $\mathcal Z$ | `control_data` | — | 类型化周期记录或异步执行更新 |
| $d_{\mathrm{instance}},d_{\mathrm{cycle}},d_{\mathrm{ctrl,cycle}}$ | `runtime_instance_id` / `cycle_id` / `control_cycle_id` | — | 运行实例、分配周期、目标计算周期标识 |
| $t_{\mathrm{cycle,start}},t_{\mathrm{cycle,end}}$ | `cycle_started_at` / `cycle_completed_at` | s | 周期开始、结束时标 |
| $m_{\mathrm{record}},n_{\mathrm{stream}},n_{\mathrm{lost}},t_{\mathrm{record}}$ | `record_type` / `sequence` / `lost_count` / `recorded_at` | — / — / — / s | 记录类型、流序列、缺失数及生成时间 |
| $m_{\mathrm{calc}},e_{\mathrm{calc}}$ | `calculation_state` / `diagnostics` | — | 本阶段计算状态及诊断 |
| $e_Q$ | `e_q` | kvar 或 V | 选定无功控制律的输入偏差，按实际控制目标定义单位；不混同 $\Delta Q$ |
| $\mathcal L$ | `controller_state` | — | 实际控制律关键状态，模型契约定义具体字段与量纲 |
| $P_{\mathrm{alloc,min}},P_{\mathrm{alloc,max}},Q_{\mathrm{alloc,min}},Q_{\mathrm{alloc,max}}$ | `p_alloc_min` / `p_alloc_max` / `q_alloc_min` / `q_alloc_max` | kW / kvar | 参与设备有效分配边界之和 |
| $m_{\mathrm{direction}},m_{\mathrm{strategy}}$ | `direction` / `strategy` | — | 本轮调节方向及实际选用分配策略 |
| $b_{i,P,\mathrm{alloc}},b_{i,Q,\mathrm{alloc}}$ | `p_participates` / `q_participates` | — | 本轮单机参与分配标志 |
| $m_{i,\mathrm{alloc}},e_{i,\mathrm{alloc}}$ | `allocation_disposition` / `allocation_diagnostics` | — | 特殊处置及非参与原因，按通道 |
| $P_{i,\mathrm{fixed}},Q_{i,\mathrm{fixed}}$ | `p_fixed` / `q_fixed` | kW / kvar | 非参与单机预计功率贡献 |
| $n_{i,\mathrm{priority}},m_{i,\mathrm{bound}}$ | `priority` / `active_bound` | — | 本轮实际优先级及边界激活状态，按通道 |
| $n_{\mathrm{buffer,max}},n_{\mathrm{sub,max}}$ | `stream_buffer_size` / `max_subscriptions` | — | 每订阅缓冲容量及最大并发订阅数 |

订阅不另行定义同义变量；电厂、设备、请求及单通道结构的字段作用域区分同名字段。时间统一使用有明确语义的 UTC 时标，跨 gRPC 采用 Protobuf Timestamp；周期、间隔和超时为秒。RPC 公共元数据沿用统一契约。所有业务标志均保留可选性和明确的缺失语义。


### 3.1.1.9 原始需求索引与业务边界

| 编号 | 原始需求 | 业务输出／可观察结果 | 主要关联 |
|---|---|---|---|
| UR-01 | 功率控制目标计算 | 有功／无功控制目标及有效性 | UR-02、UR-05 |
| UR-02 | 功率分配 | 单机 P/Q 设定值及未满足功率 | UR-03、UR-04 |
| UR-03 | 设备状态更新 | 完整单机状态及共同可行能力 | UR-01、UR-02、UR-04 |
| UR-04 | 控制指令下发 | Commander 请求、受理及异步执行关联 | UR-02、UR-03 |
| UR-05 | 服务管理与对外接口 | 管理、遥控、遥调、逐轮订阅 | UR-01～UR-04 |
| UR-06 | 服务运行生命周期 | 启动等待、就绪、受控停止／重启、异常恢复及在途控制责任 | UR-03～UR-05 |

**系统边界：** 实时测量与设备状态取自 Collector→Delivery→Sink→Redis 的业务数据；Configuration 是配置权威；指令执行经 Commander；EnergyManager 不自行实现现场协议写入、Commander 幂等执行存储或持久配置 CRUD。

### 3.1.2 UR-01 功率控制目标计算

#### 3.1.2.1 基本信息与触发方式

<p class="table-caption">表 3-12 UR-01 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | AGC/AVC 上位机、PFR/惯量/一次调压上位机、软件设定与内部控制周期 |
| Trigger | 固定时基目标计算周期（Periodic）；消息／动作／配置变更只更新下一周期输入，安全禁用立即生效（Message/State/Lifecycle） |
| Input | 电厂实测有功/无功、电压、频率及其质量和时标；AGC、AVC、PFR、惯量、一次调压的目标与使能/动作状态；算法和信号处理配置 |
| Response | 计算状态、当前模式、输入无效或目标不可生成的原因；周期任务无同步请求反馈 |
| Destination | 后续功率约束与设备功率分配模块 |
| Output | $P_{\mathrm{ctrl}}$、$Q_{\mathrm{ctrl}}$、各自有效标志及当前模式；无效目标不得编码为零功率 |

有功与无功并行计算且分别报告有效性。每个控制模式按配置选择**唯一指令来源**（gRPC、Redis 或该模式明确支持的内部计算来源）；gRPC 遥调目标及运行遥控使能保存在 D3，Redis 来源通过输入适配器写入有效目标快照。配置许可与运行使能共同决定控制准入。不得按消息先到、后到或输入可用性隐式切换来源。每次计算记录所选来源、实际输入、模式、控制律及有效性，并发布本轮关键中间量至 D3。有功内部优先级为**惯量响应 > PFR > AGC**；无功内部为**一次调压 > AVC**。频率响应优先级不直接导致无功通道闭锁。正常 AGC 与 PFR 分别拥有自己的目标计算路径，但共用可替换控制律接口；惯量采用专用快速控制路径。

#### 3.1.2.2 业务流程

**（1）有功/无功总体流程。**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A["控制模式与指令来源配置"] --> S["按模式选择唯一指令来源"]
    S --> B["读取选定来源并校验时效、质量与授权"]
    B --> C[["有功控制过程"]]
    B --> D[["无功控制过程"]]
    C --> E[/"P_ctrl 与有效状态"/]
    D --> F[/"Q_ctrl 与有效状态"/]
```

<p class="figure-caption">图 3-1 有功与无功目标计算总体流程</p>

**（2）有功目标计算流程。**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A["有功输入"] --> B{"惯量响应动作有效?"}
    B -->|是| C[["惯量目标计算"]] --> D[["快速控制律"]]
    B -->|否| E{"PFR 动作有效?"}
    E -->|是| F[["AGC/PFR 目标协调"]] --> G[["常规控制律"]]
    E -->|否| H{"AGC 使能且目标有效?"}
    H -->|是| I[["AGC 目标计算"]] --> G
    H -->|否| X(["无有效有功目标"])
    D --> J[/"P_ctrl"/]
    G --> J
```

<p class="figure-caption">图 3-2 有功目标计算流程</p>

**（3）无功目标计算流程。**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A["无功输入"] --> B{"一次调压动作有效?"}
    B -->|是| C[["一次调压目标计算"]]
    B -->|否| D{"AVC 使能且目标有效?"}
    D -->|是| E[["AVC 目标计算"]]
    D -->|否| X(["无有效无功目标"])
    C --> F[["无功控制律"]]
    E --> F
    F --> G[/"Q_ctrl"/]
```

<p class="figure-caption">图 3-3 无功目标计算流程</p>

滤波、死区和动作滞回由各模式算法内部负责，图中不展开。模式判断必须使用有效的动作状态；内部自行触发时，使用该模式自己的滤波和阈值判据，而非未经校验的原始频率/电压。

#### 3.1.2.3 业务规则

控制律按各模式的 `t_p_ctrl`／`t_q_ctrl` 固定时基执行：同一运行实例、模式、通道、时槽最多产生一次目标计算。消息、频率事件及配置变更只更新待采纳输入，不直接创建额外计算轮次；权限丧失、输入失效立即阻断新控制提交，不等待时槽到达。超时周期直接记为跳过，不采用“计算完成后再等待固定时长”的漂移式调度。具体调度算法见 §6.3.1～6.3.2。

按照输入有效性、控制使能和模式优先级生成有功与无功控制目标；两通道分别判定有效性。各模式指令来源选择规则如下，配置字段及源数据类型在 §10.1 定义。

<p class="table-caption">表 3-13 控制模式指令来源选择</p>

| 控制模式 | 可选来源 | 选定来源的输入 | 来源无效时的处理 |
|---|---|---|---|
| AGC | gRPC／Redis | 有功绝对目标、时间戳、质量和使能 | 本模式目标无效；不擅自采用另一来源 |
| PFR | gRPC／Redis／内部计算 | 有功绝对目标或事件增量及事件标识；内部来源依据有效频率与模式规则计算 | 本模式不参与控制；事件未确认不得重置基准 |
| 惯量响应（INR） | gRPC／Redis／内部计算 | 惯量目标或有效频率／频率变化率及事件状态 | 禁止凭失效源触发快速指令 |
| AVC | gRPC／Redis／内部计算 | 无功、电压或功率因数目标（由所选算法支持） | 本模式目标无效 |
| 一次调压（PVR） | gRPC／Redis／内部计算 | 无功／电压调节目标或有效电压及动作状态 | 本模式目标无效 |

1. 每个模式有且仅有一个生效 `target_source`；只有该模式已定义相应输入契约时才允许选用该来源。输入内容的语义、单位、质量、时效及运行授权必须同时有效。
2. 指令**来源选择**与模式**优先级选择**是两层独立裁决：先对各模式选定的来源验证，再按有功惯量＞PFR＞AGC、无功一次调压＞AVC 选择有效模式。高优先级模式的动作有效性不可信时，不得仅凭其旧目标持续控制。
3. 来源变更属于配置生效事件；切换前后的控制目标、事件基准与积分状态不得混用。不得将失效来源自动回退至另一来源；如需回退，必须按配置变更重新选择，并重新核验授权及输入。
4. AGC、PFR、惯量响应、AVC 和一次调压的目标计算、状态切换及数学规则见 §10.1；本节仅规定可观察的选择行为。

#### 3.1.2.4 关键约束

1. 控制状态优先级：有功惯量 > PFR > AGC；无功一次调压 > AVC。只暂停对应控制输出，不清除原始输入状态。
2. PFR 可独立运行；仅 AGC 已使能且指令有效时允许同向增量参与混合。$k_{\mathrm{AGC,set}}$ 的合法域为非负有限数，缺省为 1；动态变更须避免目标跳变。
3. 绝对目标与增量必须携带明确语义和单位。动作事件基准不可每周期重置，避免重复叠加；进入、退出、超时、重触发须按同一确定性状态机执行。
4. 运行配置为各模式分别指定唯一 `target_source`；只接受该模式支持的 gRPC、Redis 或内部计算来源。算法、使能、滤波、死区、控制参数和混合系数按模式配置；非法来源或非法配置拒绝生效。控制算法切换不得继承错误的积分状态。
5. 各输出具有独立有效标志与采样时标；输入无效、控制源冲突、目标超时、动作状态失效时，不得产生看似有效的数值目标。最终安全动作和控制权归属由执行接口契约保证。
6. 本需求仅计算控制目标；设备有功/无功能力边界、视在功率、电流和实际功率分配属于后续功率分配需求。与目标形成有关的模式专属变化率/死区可在本需求定义，但必须与设备最终安全约束区分；PFR、惯量的性能时限按适用并网规范配置和验证。
7. 需要声明目标兼容模式与扩展模式，禁止将 dc-ems 的 PFR 目标模式 2 误实现为模式 1；惯量实时基准模式和触发锁定基准模式必须明确区分，防止连续周期重复加码。

#### 3.1.2.5 可配置参数

各控制模式应具有明确的授权、控制律、滤波、有效期、触发阈值及控制周期配置；可选参数只在对应模式下生效，参数非法时不得部分应用。具体参数结构、单位、合法域和生效规则见第 10.1 节。

#### 3.1.2.6 异常及处理

异常按**输入数据、控制状态、配置与契约**分类。有功、无功分别设置结果有效性；只影响单一通道的异常不得无故停止另一正常通道。异常消除不意味着自动重新使能，仍须满足持久配置许可、运行遥控授权和新的有效输入。

<p class="table-caption">表 3-14 UR-01 异常及处理</p>

| 异常编号 | 类型 | 异常场景及判定条件 | 处理动作 | 控制输出与恢复条件 | 验收关联 |
|---|---|---|---|---|---|
| `UR-01-E01` |  输入数据 | AGC/AVC/PFR/INR/PVR 目标缺失、过期、坏质量，或来源与配置不符 | 拒绝该目标参与模式选择；保留原始异常记录和来源，不把缺失目标当成零指令 | 不再生成基于该目标的新有效控制输出；仅允许按优先级选用**另一已授权且仍有效**的控制模式；新目标有效后重新计算 | EM-SC-004、014 |
| `UR-01-E02` |  输入数据 | 电厂有功、无功、电压或频率测量无效、时标回退 | 按所选算法的必需输入逐项判定；不采用最后一次历史值冒充实时值 | 依赖该输入的通道本轮输出无效；不依赖该量的通道可继续；收到新有效样本后按滤波初始化或状态恢复规则重新计算 | EM-SC-005、012 |
| `UR-01-E03` |  输入数据 | 控制目标为 NaN、无穷大、类型/单位不符，或增量缺少合法事件基准 | 拒绝目标或本轮计算；不得将非法数值传递至 UR-02 | 相应目标无效；获得类型正确、事件基准明确的输入后恢复 | EM-SC-004、014 |
| `UR-01-E04` |  输入数据 | 内部频率变化率计算遇到重复/倒退时标、滤波状态未初始化或无效采样 | 停止基于该数据更新 RoCoF，禁止触发无依据的惯量动作 | 惯量目标无效；连续有效的新采样满足算法初始化要求后恢复 | EM-SC-003、012 |
| `UR-01-E05` |  控制状态 | PFR、惯量或一次调压的动作状态缺失、冲突或事件标识不一致 | 标记动作判定不可信；禁止凭无效动作状态触发快速模式；保留事件诊断 | 仅在可证明另一模式满足使能、来源和时效条件时切换；否则相应输出无效；动作和事件状态恢复一致后重新判定 | EM-SC-003、004 |
| `UR-01-E06` |  控制状态 | PFR 兼容模式与绝对/增量输入不匹配，或同一事件重复输入 | 对模式 0/2 要求绝对目标；对重复事件应用幂等处理，不重新锁定 $P_0$ 或重复累加增量 | 未满足契约时不生成新有效目标；输入语义、模式和事件状态匹配后恢复 | EM-SC-003、014 |
| `UR-01-E07` |  控制状态 | 模式或控制律切换，原 PI/PID 积分状态不再适用 | 按算法契约冻结、重置或无扰切换控制器状态；禁止沿用其他模式的积分记忆 | 如无法安全完成状态转换，本轮目标无效并报告；转换完成且输入有效后恢复 | EM-SC-005 |
| `UR-01-E08` |  控制状态 | 同一模式两个输入源同时出现不同目标 | 只采用该模式配置指定的唯一来源；未授权来源不参与运算，不按到达顺序覆盖 | 原合法来源有效则正常计算；合法来源失效时按模式状态机判定，不隐式切换到另一来源 | EM-SC-004 |
| `UR-01-E09` |  配置与契约 | 配置更新后当前控制律或参数不合法 | 原生效配置不得被部分替换；相关计算保持旧有效配置或进入受控禁用状态，由 UR-05 报告 Reload 失败 | 不得产生混合版本目标；合法配置经原子加载且授权有效后恢复 | EM-SC-018 |

异常发生时，D3 应记录**实际采纳的输入快照、控制模式、目标有效性和拒绝原因**，以便 `SubscribeControlData` 区分“无有效目标”“不适用”和数值零。UR-01 不直接决定设备停机、写零或解除限发；对已受理指令的处置由 UR-04 负责。

### 3.1.3 UR-02 功率分配

#### 3.1.3.1 基本信息与触发方式

<p class="table-caption">表 3-15 UR-02 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | UR-01、设备状态与能力更新过程、内部调度器 |
| Trigger | 有功／无功按各自固定时基周期（Periodic）；目标、模式、权限、能力、配置事件合并为待处理快照；失权等安全事件立即禁止旧输出提交 |
| Input | 电厂控制目标及有效性、模式；设备测量、设定反馈、状态、控制权限、能力边界；分配配置 |
| Response | 分配状态、目标可行性、未满足功率、无效输入或求解失败原因 |
| Destination | 设备控制执行接口 |
| Output | $\underline P_{\mathrm{set}}$、$\underline Q_{\mathrm{set}}$、各通道单机指令有效性、$\Delta P_{\mathrm{remain}}$、$\Delta Q_{\mathrm{remain}}$ 及诊断状态 |

有功、无功分配算法独立，各自调度；读取 D3 的整体、模式及设备通道运行授权，并记录实际采用的完整设备状态、配置版本、分配中间量、逐台设定值及有效性供 UR-05 订阅；共同使用 UR-03 发布的同时可行能力边界。每次触发采用一致的目标、状态及配置快照；快速控制模式可配置独立固定周期，但事件更新不允许重复执行同一时槽。UR-02 不重新计算 UR-01 控制律，不计算 UR-03 所负责的设备物理能力，不实现协议发送。

#### 3.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A(["固定时槽到期（事件已合并）"]) --> B["读取控制目标及设备状态"]
    B --> C["特殊机组处理"]
    C --> D["更新待分配目标及约束"]
    D --> E["确定调节方向"]
    E --> F{"选择分配策略"}
    F -->|非优化分配| G[["功率分配"]]
    F -->|优化分配| H[["求解最优化问题"]]
    G --> I["汇总设备设定值"]
    H --> I
    I --> J["分配结果校验"]
    J --> K[/"设备设定值、有效性及未分配量"/]
```

<p class="figure-caption">图 3-4 功率分配总体流程</p>

特殊机组处理结果在汇总阶段使用；图中不另绘数据传递箭头。数据有效性及控制权检查贯穿输入读取、特殊机组处理和最终输出；无有效控制目标的通道不得执行常规分配，特殊指令只有在独立授权及有效输入下才可生成。分配迭代封装在具体算法内，不是总体流程的固定步骤。

#### 3.1.3.3 业务规则

基于设备有效状态、控制权、出力边界及 P/Q 联合可行域进行分配。**必须支持的策略及可配置变体**如下；有功和无功、上调和下调分别选择策略，均以同一快照的设备可行边界为硬约束。

<p class="table-caption">表 3-16 功率分配功能全集</p>

| 类型 | 必须实现的策略／目标 | 规则和可验证结果 | 详细契约 |
|---|---|---|---|
| 非优化 | 等量分配：等功率、等增量 | 均分绝对目标或均分相对有效基准的增量；触界后在其余设备之间重新分配，不越限 | §10.2（4） |
| 非优化 | 比例分配：绝对比例、增量比例 | 支持等权、额定能力、可用能力、调节余量和合法混合权重；零权重和零余量有确定性处置 | §10.2（4） |
| 非优化 | 优先级分配 | 按通道和调节方向的优先级顺序分配，同级以稳定设备 ID 确定次序，直至目标满足或能力耗尽 | §10.2（4） |
| 优化 | 最小功率调整量（LP） | 在满足功率平衡及设备硬约束的条件下，最小化加权绝对调整量 | §10.2（5） |
| 优化 | 最小功率调整平方和（QP） | 在同一约束下最小化加权平方调整量；权重及求解状态可检查 | §10.2（5） |
| 优化 | 设备负荷率均衡（QP） | 额定功率有效且大于零时，最小化相对目标负荷率的加权偏差 | §10.2（5） |

所有策略都必须支持参与设备筛选、可行目标裁剪、上下调方向判定、结果越限检查及未满足功率报告。对于设备存在额外离散约束的工况，不能以连续模型结果冒充可执行指令。

**扩展优化策略**：运行成本、疲劳损伤、多目标及含离散变量的模型仅在第十章给出完整目标函数、必要数据、约束、求解器与可复算验收实例，并通过契约验证后方可声明支持；缺少模型时配置必须拒绝，不得接受后静默回退到其他目标。优化失败时只可使用显式允许且通过相同硬约束校验的安全可行候选，不得伪报最优。

#### 3.1.3.4 关键约束

1. P/Q 分配算法独立，不建立联合优化器。UR-03 提供的同时可用能力区间须保证任意 P/Q 组合满足设备物理约束；两个通道须使用同一生效能力记录。能力区间切换须遵守 3.1.4.3 的过渡约束，旧分配结果不得越过新边界。UR-02 不重复计算物理能力。
2. 各通道以 `t_p`／`t_q` 固定时基开槽，同一实例、通道、时槽最多执行一次分配；事件只标记输入变更并在下一可用时槽合并处理，不在当前时槽重入分配。前一周期未完成时跳过已过时的槽，绝不排队补算；旧目标、旧权限或旧配置计算结果不得覆盖新结果。
3. 特殊机组处理先于目标更新。控制权丧失、外部接管、通信中断不得继续输出有效控制指令；无效测量不得默认为零。
4. 不区分粗调和细调；上、下调分别配置策略。迭代属于算法内部，默认不固定为两轮或三轮。目标可行时应在数值容差内完成分配；目标不可行时输出最近的可实现结果及未满足量。
5. `alloc`、`set`、`fb`、`meas` 的语义保持独立。算法不把回读值当成实际功率，不将设备响应时间和分配周期混同，不重复累计 UR-01 的同一闭环偏差。
6. 设备命令类型、能力区间、变化率、量化等约束必须由有效接口契约提供；最终转换若导致功率偏差，应重新计算或报告未满足量，不得无声丢弃。
7. 优化分配按配置目标及约束求解，求解超时或非最优状态必须显式报告。对于未验证的模型或求解器不得声明可用。

#### 3.1.3.5 可配置参数

分配策略、设备参与条件、优先级、速率限值和相关控制参数应明确合法范围及生效时机；不得通过配置绕过设备物理边界和控制权限制。具体参数结构与数值边界见第 10.2 节。

#### 3.1.3.6 异常及处理

异常处置以**不输出不可证明安全的单机设定值**为原则。每次分配必须明确报告计算状态、参与/不参与设备及其原因、最终可行目标和未满足量；无效设定值不得编码为零。

<p class="table-caption">表 3-17 UR-02 异常及处理</p>

| 异常编号 | 类型 | 异常场景及判定条件 | 处理动作 | 控制输出与恢复条件 | 验收关联 |
|---|---|---|---|---|---|
| `UR-02-E01` |  输入数据 | UR-01 本通道控制目标无效或已过期 | 不启动该通道常规分配，不沿用上轮目标生成新设定值 | 本轮该通道单机 `set` 无效；另一通道按自身有效性独立运行；新有效目标到达后重新分配 | EM-SC-003、004 |
| `UR-02-E02` |  输入数据 | 不参与分配设备的预计功率贡献不可信 | 不把缺失贡献当成零；先检查能否依据受控有效数据取得可信贡献 | 无法证明全场功率平衡时，该通道本轮分配结果无效，并报告不确定项；贡献重新可信后恢复 | EM-SC-008、009 |
| `UR-02-E03` |  控制状态 | 计算过程中目标、设备能力、遥控许可或配置版本变化 | 当前快照结果标记失效；按新版本重新计算，防止旧周期完成后覆盖新周期 | UR-04 不得提交旧权限/旧能力下的 `set`；完成新快照计算并通过校验后恢复 | EM-SC-011、019、021 |
| `UR-02-E04` |  设备与能力 | 某设备故障、通信中断、失去控制权、退出调度或数据过期 | 从相应通道参与集合移除；依据 UR-03 状态及特殊设备规则重算全场贡献 | 该设备禁止未经许可的写入；其余设备按新快照重分配；设备状态、权限和能力重新有效后才恢复参与 | EM-SC-008、012 |
| `UR-02-E05` |  设备与能力 | 任一设备分配上下限颠倒、共同可行能力为空或配置模型不成立 | 剔除不能安全参与的通道/设备，并重新计算剩余设备边界；必要时中止该通道本轮分配 | 不向异常设备生成超界设定值；新可信 UR-03 能力和合法配置生效后恢复 | EM-SC-007、011 |
| `UR-02-E06` |  计算与约束 | 目标超过当前总能力或可调余量为零 | 求最近的可实现目标，明确计算剩余量和激活边界；不放松物理及策略限制 | 可行单机设定值允许输出，并报告明确的未满足功率；无法形成任何合法设定值则全通道无效；目标/能力改变后重算 | EM-SC-009 |
| `UR-02-E07` |  计算与约束 | 参与设备集合为空、权重全部为零、策略不支持当前工况 | 按策略契约采用显式允许的确定性降级，或报告计算不可行；禁止悄然切换策略 | 可行且有明确降级规则才输出；否则本轮该通道无有效设定值；有效参与集合与策略恢复后重算 | EM-SC-009、010 |
| `UR-02-E08` |  计算与约束 | 优化器超时、数值失败或返回不可行/非可行解 | 丢弃未验证结果；可使用经同一新快照校验的安全可行候选，不得声称最优 | 如无可行候选则输出无效并记录求解状态；配置算法或设备条件修复后重试新轮次 | EM-SC-010 |
| `UR-02-E09` |  配置与契约 | 控制点语义、功率计量位置或单位映射不一致，限发值无法推算实际贡献 | 拒绝不明确的转换，或明确记录保守预计量及其不确定性；不把限发上限等同实测功率 | 无法确认安全和功率平衡时不生成有效设定值；映射及预测模型核验后恢复 | EM-SC-008、022 |

对于**可行域外目标**与**计算失败**必须区分：前者允许输出安全可行的最近目标及非零剩余功率，后者不得伪造成功结果。设备异常导致的控制权撤销，应同步使 UR-04 的旧待发结果失效；未完成现场指令继续按原请求追踪。

### 3.1.4 UR-03 设备状态更新

#### 3.1.4.1 基本信息与触发方式

<p class="table-caption">表 3-18 UR-03 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | 内部调度器 |
| Trigger | `t_state` 固定时基槽；配置生效与数据更新仅置新快照待采纳标记；安全相关状态失效立即撤销下发许可 |
| Input | 已生效配置记录 $\mathcal K_i$、表 3-19 配置、表 3-20 实时数据 |
| Response | $e_{i,\mathrm{state}}$、$b_{i,P,\mathrm{valid}}$、$b_{i,Q,\mathrm{valid}}$；周期任务无同步请求反馈 |
| Destination | UR-02、UR-04、UR-05 |
| Output | 设备状态记录 $\mathcal D_i$，详见表 3-21 |

**（1）设备基本配置输入。** Configuration Service 为配置来源，UR-05 获取并发布已生效配置 $\mathcal K_i$。设备 ID 及映射同时供 UR-04 使用；不复制 Commander 的协议执行配置。UR-02 专属权重及优先级配置仍由 UR-02 定义。

<p class="table-caption">表 3-19 设备基本配置输入</p>

| 输入变量 | 数学符号 | 配置字段 | 单位 | 说明 |
| --- | --- | --- | --- | --- |
| 设备标识 | $d_{i,\mathrm{id}}$ | `device_id` | — | 唯一标识，区别于数学索引 i |
| 设备类型 | $d_{i,\mathrm{type}}$ | `device_type` | — | 风机、光伏、储能、SVG 等 |
| 设备型号 | $d_{i,\mathrm{model}}$ | `device_model` | — | 关联模型及参数 |
| 业务测点映射 | $\mathcal M_{i,\mathrm{point}}$ | `point_mapping` | — | 业务标识、数据类型、单位及来源 |
| 指令类型及控制点映射 | $\mathcal M_{i,\mathrm{cmd}}$ | `command_mapping` | — | 每通道声明限发上限或跟踪指令、控制点及单位 |
| 额定有功、无功、视在功率 | $P_{i,\mathrm{rated}}, Q_{i,\mathrm{rated}}, S_{i,\mathrm{rated}}$ | `p_rated` / `q_rated` / `s_rated` | kW / kvar / kVA | 铭牌值；无单一额定无功时不强制配置 |
| 额定功率因数 | $\cos\varphi_{i,\mathrm{rated}}$ | `power_factor_rated` | — | 额定值，不是下发目标 |
| 有功策略下、上限 | $P_{i,\mathrm{lo}}, P_{i,\mathrm{hi}}$ | `p_lo` / `p_hi` | kW | 控制策略边界 |
| 无功策略下、上限 | $Q_{i,\mathrm{lo}}, Q_{i,\mathrm{hi}}$ | `q_lo` / `q_hi` | kvar | 控制策略边界 |
| 固定控制设定值 | $P_{i,\mathrm{fixed,set}}, Q_{i,\mathrm{fixed,set}}$ | `p_fixed_set` / `q_fixed_set` | kW / kvar | 固定控制时配置 |
| 待机设定值 | $P_{i,\mathrm{standby,set}}, Q_{i,\mathrm{standby,set}}$ | `p_standby_set` / `q_standby_set` | kW / kvar | 接口允许时配置 |
| 配置变化率上限 | $R_{i,P,\mathrm{rated}}, R_{i,Q,\mathrm{rated}}$ | `r_p_rated` / `r_q_rated` | kW/s / kvar/s | 设备允许变化率的配置上界，非动态变化率 |
| 样板机标志 | $b_{i,\mathrm{sample}}$ | `is_sample` | — | 有功样板机属性 |
| 有功、无功调度属性 | $m_{i,P,\mathrm{dispatch}}, m_{i,Q,\mathrm{dispatch}}$ | `dispatch_policy` | — | 按通道配置参与、自由、固定、只读 |
| 理论功率模型 | $F_i$ | `power_model` | — | 设备报告、功率曲线或资源模型的配置及参数 |
| 设备能力模型 | $\mathcal C_i$ | `capability_model` | — | 设备物理可行域模型及参数 |
| 状态更新周期 | $T_{\mathrm{state}}$ | `t_state` | s | 状态更新任务周期 |
| 测点有效期 | $T_{i,j,\mathrm{valid}}$ | `t_valid` | s | 按设备及测点配置或继承类别默认值 |
| 有功、无功滤波时间常数 | $T_{i,P,\mathrm{filt}}, T_{i,Q,\mathrm{filt}}$ | `t_p_filt` / `t_q_filt` | s | 零表示不滤波 |

容量构造策略 $m_{i,\mathrm{cap}}$ 及适用的预留容量 $P_{i,\mathrm{reserve}},Q_{i,\mathrm{reserve}}$ 属于设备配置，详见第 10.3 节能力模型及第 11.2 节配置。设备能力模型须声明报告能力是物理投影、特定工况切片还是保证同时可行的矩形。

**（2）设备实时数据输入。** 通过 Redis Sink 读取。每个输入均具备明确符号；离散状态可由设备状态码映射或独立测点取得，不要求 PLC 提供重复测点。按设备类型和能力模型确定必需测点。

<p class="table-caption">表 3-20 设备实时数据输入</p>

| 输入变量 | 数学符号 | 逻辑字段 | 单位 | 适用设备及说明 |
| --- | --- | --- | --- | --- |
| 实测有功、无功 | $P_{i,\mathrm{meas}}, Q_{i,\mathrm{meas}}$ | `p_meas` / `q_meas` | kW / kvar | 通用 |
| 实测视在功率 | $S_{i,\mathrm{meas}}$ | `s_meas` | kVA | 通用，支持时 |
| 实测电压、电流 | $U_{i,\mathrm{meas}}, I_{i,\mathrm{meas}}$ | `u_meas` / `i_meas` | V / A | 通用，按模型需要 |
| 实测功率因数 | $\cos\varphi_{i,\mathrm{meas}}$ | `power_factor_meas` | — | 通用，支持时 |
| 设定值回读 | $P_{i,\mathrm{fb}}, Q_{i,\mathrm{fb}}$ | `p_fb` / `q_fb` | kW / kvar | 通用，按控制接口 |
| 设备报告可用有功 | $P_{i,\mathrm{avail,rep}}$ | `p_avail_rep` | kW | 支持时；报告值非设定值回读 |
| 设备报告有功能力下、上限 | $P_{i,\mathrm{min,rep}}, P_{i,\mathrm{max,rep}}$ | `p_min_rep` / `p_max_rep` | kW | 支持时 |
| 设备报告无功能力下、上限 | $Q_{i,\mathrm{min,rep}}, Q_{i,\mathrm{max,rep}}$ | `q_min_rep` / `q_max_rep` | kvar | 支持时 |
| 变流器可用容量比例 | $\gamma_i$ | `gamma` | — | 变流器设备；须明确其物理含义 |
| 有功降额比例 | $\gamma_{i,P}$ | `gamma_p` | — | 设备报告或模型派生，不是固定配置 |
| 设备报告运行状态 | $m_{i,\mathrm{run,rep}}$ | `run_state_rep` | — | 通用；按设备状态码映射 |
| 待机、故障、检修、并网标志 | $b_{i,\mathrm{standby}}, b_{i,\mathrm{fault}}, b_{i,\mathrm{maintenance}}, b_{i,\mathrm{grid}}$ | `is_standby` / `is_fault` / `is_maintenance` / `is_grid_connected` | — | 通用；按设备测点或状态码派生 |
| 就地或远程控制状态 | $m_{i,\mathrm{local,rep}}$ | `local_state_rep` | — | 通用；远程不自动等于本模块有权控制 |
| 有功、无功控制使能 | $b_{i,P,\mathrm{enable}}, b_{i,Q,\mathrm{enable}}$ | `p_enabled` / `q_enabled` | — | 通用 |
| 外部有功、无功限功率或接管 | $b_{i,P,\mathrm{ext}}, b_{i,Q,\mathrm{ext}}$ | `p_external` / `q_external` | — | 通用 |
| 自动降额、独立测试标志 | $b_{i,\mathrm{derate}}, b_{i,\mathrm{test}}$ | `is_derated` / `is_test` | — | 通用，支持时 |
| 风速、桨距角、风轮转速 | $v_i, \beta_i, \Omega_i$ | `wind_speed` / `pitch_angle` / `rotor_speed` | m/s / ° / rad/s | 风机；多叶片须按模型声明聚合或索引 |
| 太阳辐照度、组件温度 | $G_i, \theta_i$ | `irradiance` / `module_temperature` | W/m² / °C | 光伏 |
| 荷电状态、健康状态 | $\mathrm{SOC}_i, \mathrm{SOH}_i$ | `soc` / `soh` | — | 储能；统一为 0 至 1 |
| 允许充电、放电功率幅值 | $P_{i,\mathrm{ch,max}}, P_{i,\mathrm{dis,max}}$ | `p_ch_max` / `p_dis_max` | kW | 储能；均非负 |
| 测点源时间戳 | $t_{i,j,\mathrm{meas}}$ | `timestamp` | s | 通用；统一时标 |
| 测点质量 | $q_{i,j,\mathrm{data}}$ | `quality` | — | 通用；按数据契约映射质量枚举 |
| 报告通信状态 | $m_{i,\mathrm{comm,rep}}$ | `comm_state_rep` | — | 可用时；否则根据有效期及采集状态判断 |

**（3）输出。** 设备状态记录包含输入配置引用、有效测量及回读、数据质量和派生状态。保留原输入的符号和时标，不为同一个量另起输出符号。

<p class="table-caption">表 3-21 设备状态输出</p>

| 输出变量 | 数学符号 | 逻辑字段 | 单位 | 说明 |
| --- | --- | --- | --- | --- |
| 设备状态记录 | $\mathcal D_i$ | `device_state` | — | 含配置引用、测量值、状态及派生能力；原子发布 |
| 设备配置记录 | $\mathcal K_i$ | `device_config` | — | 含已生效设备基本配置及映射 |
| 滤波有功、无功 | $P_{i,\mathrm{filt}}, Q_{i,\mathrm{filt}}$ | `p_filt` / `q_filt` | kW / kvar | 有效测量滤波 |
| 理论及可用有功 | $P_{i,\mathrm{th}}, P_{i,\mathrm{avail}}$ | `p_th` / `p_avail` | kW | 适用时计算 |
| 有功能力下、上限 | $P_{i,\min}, P_{i,\max}$ | `p_min` / `p_max` | kW | 与无功能力同时可行 |
| 无功能力下、上限 | $Q_{i,\min}, Q_{i,\max}$ | `q_min` / `q_max` | kvar | 与有功能力同时可行 |
| 最大允许视在功率 | $S_{i,\max}$ | `s_max` | kVA | 当前工况 |
| 当前允许变化率 | $R_{i,P}, R_{i,Q}$ | `r_p` / `r_q` | kW/s / kvar/s | 由模型和配置确定 |
| 通信状态 | $m_{i,\mathrm{comm}}$ | `comm_state` | — | 正常、中断、过期或未知 |
| 运行状态 | $m_{i,\mathrm{run}}$ | `run_state` | — | 运行、待机、停机、故障、检修或未知 |
| 有功、无功控制权 | $m_{i,P,\mathrm{owner}}, m_{i,Q,\mathrm{owner}}$ | `p_owner` / `q_owner` | — | 本模块、外部、就地、未知 |
| 有功、无功可控标志 | $b_{i,P,\mathrm{ctrl}}, b_{i,Q,\mathrm{ctrl}}$ | `p_controllable` / `q_controllable` | — | 有控制权且相应通道允许控制 |
| 有功、无功限制状态 | $m_{i,P,\mathrm{limit}}, m_{i,Q,\mathrm{limit}}$ | `p_limit_state` / `q_limit_state` | — | 自由、EMS 限制、外部限制、设备降额或未知 |
| 测点有效标志 | $b_{i,j,\mathrm{valid}}$ | `valid` | — | 按质量、时标及必需性判定 |
| 有功、无功能力有效标志 | $b_{i,P,\mathrm{valid}}, b_{i,Q,\mathrm{valid}}$ | `p_valid` / `q_valid` | — | 相关必需输入及能力模型有效 |
| 状态更新时间 | $t_{i,\mathrm{state}}$ | `state_timestamp` | s | 状态记录发布时间；不替代测点时间戳 |
| 状态更新诊断 | $e_{i,\mathrm{state}}$ | `state_diagnostics` | — | 异常原因及限制来源集合 |
| 实测有功、无功 | $P_{i,\mathrm{meas}}, Q_{i,\mathrm{meas}}$ | `p_meas` / `q_meas` | kW / kvar | 通用 |
| 实测视在功率 | $S_{i,\mathrm{meas}}$ | `s_meas` | kVA | 通用，支持时 |
| 实测电压、电流 | $U_{i,\mathrm{meas}}, I_{i,\mathrm{meas}}$ | `u_meas` / `i_meas` | V / A | 通用，按模型需要 |
| 实测功率因数 | $\cos\varphi_{i,\mathrm{meas}}$ | `power_factor_meas` | — | 通用，支持时 |
| 设定值回读 | $P_{i,\mathrm{fb}}, Q_{i,\mathrm{fb}}$ | `p_fb` / `q_fb` | kW / kvar | 通用，按控制接口 |
| 风速、桨距角、风轮转速 | $v_i, \beta_i, \Omega_i$ | `wind_speed` / `pitch_angle` / `rotor_speed` | m/s / ° / rad/s | 风机；多叶片须按模型声明聚合或索引 |
| 太阳辐照度、组件温度 | $G_i, \theta_i$ | `irradiance` / `module_temperature` | W/m² / °C | 光伏 |
| 荷电状态、健康状态 | $\mathrm{SOC}_i, \mathrm{SOH}_i$ | `soc` / `soh` | — | 储能；统一为 0 至 1 |
| 允许充电、放电功率幅值 | $P_{i,\mathrm{ch,max}}, P_{i,\mathrm{dis,max}}$ | `p_ch_max` / `p_dis_max` | kW | 储能；均非负 |
| 测点源时间戳 | $t_{i,j,\mathrm{meas}}$ | `timestamp` | s | 通用；统一时标 |
| 测点质量 | $q_{i,j,\mathrm{data}}$ | `quality` | — | 通用；按数据契约映射质量枚举 |
| 设备标识 | $d_{i,\mathrm{id}}$ | `device_id` | — | 唯一标识，区别于数学索引 i |
| 设备类型 | $d_{i,\mathrm{type}}$ | `device_type` | — | 风机、光伏、储能、SVG 等 |
| 设备型号 | $d_{i,\mathrm{model}}$ | `device_model` | — | 关联模型及参数 |
| 业务测点映射 | $\mathcal M_{i,\mathrm{point}}$ | `point_mapping` | — | 业务标识、数据类型、单位及来源 |
| 指令类型及控制点映射 | $\mathcal M_{i,\mathrm{cmd}}$ | `command_mapping` | — | 每通道声明限发上限或跟踪指令、控制点及单位 |
| 额定有功、无功、视在功率 | $P_{i,\mathrm{rated}}, Q_{i,\mathrm{rated}}, S_{i,\mathrm{rated}}$ | `p_rated` / `q_rated` / `s_rated` | kW / kvar / kVA | 铭牌值；无单一额定无功时不强制配置 |
| 额定功率因数 | $\cos\varphi_{i,\mathrm{rated}}$ | `power_factor_rated` | — | 额定值，不是下发目标 |
| 有功策略下、上限 | $P_{i,\mathrm{lo}}, P_{i,\mathrm{hi}}$ | `p_lo` / `p_hi` | kW | 控制策略边界 |
| 无功策略下、上限 | $Q_{i,\mathrm{lo}}, Q_{i,\mathrm{hi}}$ | `q_lo` / `q_hi` | kvar | 控制策略边界 |
| 固定控制设定值 | $P_{i,\mathrm{fixed,set}}, Q_{i,\mathrm{fixed,set}}$ | `p_fixed_set` / `q_fixed_set` | kW / kvar | 固定控制时配置 |
| 待机设定值 | $P_{i,\mathrm{standby,set}}, Q_{i,\mathrm{standby,set}}$ | `p_standby_set` / `q_standby_set` | kW / kvar | 接口允许时配置 |
| 样板机标志 | $b_{i,\mathrm{sample}}$ | `is_sample` | — | 有功样板机属性 |
| 有功、无功调度属性 | $m_{i,P,\mathrm{dispatch}}, m_{i,Q,\mathrm{dispatch}}$ | `dispatch_policy` | — | 按通道配置参与、自由、固定、只读 |

物理投影边界 $P_{i,\mathrm{phy,min}},P_{i,\mathrm{phy,max}},Q_{i,\mathrm{phy,min}},Q_{i,\mathrm{phy,max}}$、同时可行区间 $\mathcal B_i$、运行可能区间 $\mathcal I_{i,P},\mathcal I_{i,Q}$ 及各项新增有效标志均随 $\mathcal D_i$ 发布，字段和单位见表 3-7。运行可能区间由有效测量、回读、控制运行数据 D3 中尚未完成的指令及设备响应模型派生；UR-03 仅读取 D3，不生成指令。没有可信响应模型时采用能够证明的保守范围。

#### 3.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A(["状态固定时槽到期"]) --> B[/"读取设备配置及实时数据"/]
    B --> C["数据有效性检查"]
    C --> D["更新测量值及滤波值"]
    D --> E["更新运行状态及控制权限"]
    E --> F["计算理论功率及可用功率"]
    F --> G["计算物理可行域"]
    G --> J["构造同时可用能力区间及检查过渡"]
    J --> H[/"发布设备状态记录"/]
    H --> I(["结束"])
```

<p class="figure-caption">图 3-5 设备状态更新流程</p>

#### 3.1.4.3 业务规则

设备状态按统一设备身份、数据时间、质量和有效期更新；原始测量、反馈、可控能力和运行授权分别保存语义，不将失效、未采集或未知状态转换为数值零。更新后的状态必须供控制周期使用并能完整追溯；状态字段、转换及有效性契约见第 10.3 节。

状态更新以 `t_state` 固定时基开槽，同一时槽至多发布一次全场一致状态版本；Redis 新样本先进入最新值缓存，下一槽采纳全部已到达样本，不能因消息洪泛重复更新同一槽。发布耗时超过下一槽时跳过过期槽而不补跑。**时效不依赖等待周期结束**：每个样本始终按原始源时标及 `t_valid` 判定；控制权丧失、质量失效或断链等安全变化到达时立即使提交许可失效，待下一状态槽重算完整派生能力，禁止用上次发布的 GOOD 值延长授权。

#### 3.1.4.4 关键约束

1. 配置来自 Configuration Service，实时数据来自 Redis Sink；不新增持久化数据库。
2. UR-03 只更新设备状态，不计算分配设定值，不下发指令。
3. 实测、滤波、设定回读、理论、可用及能力边界语义严格区分；所有跨接口单位、计量位置及方向明确。
4. P/Q 控制权独立判定；同时可用区间及动态过渡满足物理约束。物理投影不能直接作为独立分配区间；旧能力记录及旧指令不得绕过新区间。
5. 数据无效、权限不明或安全能力不可确定时，不得授权相应通道写入；不得伪造有效数据。
6. 必需测点及实际能力模型以设备接口为依据；并非所有表中输入均为所有设备强制配置。

#### 3.1.4.5 可配置参数

状态更新周期、质量阈值、数据有效期及状态转换配置须有明确作用域与合法值，禁止使无效输入绕过状态校验；详细参数见第 10.3 节。

#### 3.1.4.6 异常及处理

UR-03 负责识别和发布异常设备状态，不执行设备恢复遥控、功率分配或直接写入。异常判定以测点为最小粒度，再按设备模型依赖关系决定派生量、P/Q 通道及全场控制受影响的范围。

<p class="table-caption">表 3-22 UR-03 异常及处理</p>

| 异常编号 | 类型 | 异常场景及判定条件 | 处理动作 | 控制输出与恢复条件 | 验收关联 |
|---|---|---|---|---|---|
| `UR-03-E01` |  输入数据 | Redis 中断、设备测点持续未更新或质量为 BAD/UNCERTAIN 且不被质量规则允许 | 保留最后观测值供诊断；源时标超过有效期即撤销依赖该点的有效标志 | 相关控制权或能力无法确认时将对应通道标为不可控；恢复新有效样本后重新构造状态，不沿用过期授权 | EM-SC-012、025 |
| `UR-03-E02` |  输入数据 | 源时标重复、倒退、未来时间或不同测点采样不同步 | 重复样本不再次滤波；乱序样本不得覆盖最新状态；时间不可信时标记相关数据无效 | 状态快照携带逐点源时标及质量；时标重新可信后按规则初始化或推进滤波 | EM-SC-012 |
| `UR-03-E03` |  输入数据 | 实测功率、设定反馈与理论/可用功率相互矛盾 | 各量保持独立，记录不一致诊断，不拿 `fb` 替代 `meas` 或用限发值替代 `avail` | 仅保留能够独立证明有效的派生量及通道；测点/模型一致性恢复后重算 | EM-SC-006、012 |
| `UR-03-E04` |  控制状态 | 能力骤降且仍有旧指令或实际工作点可能超过新边界 | 使用 D3 未完成指令及可信回读形成过渡可行性约束，立即通知 UR-04 取消旧待发许可 | 无法证明安全过渡时锁定相关通道，不以写入新目标等同设备已安全；按设备契约完成受控恢复并取得新有效回读后重算 | EM-SC-011、021 |
| `UR-03-E05` |  设备与能力 | 设备运行故障、检修、通信异常、就地/外部控制或控制权状态未知 | 按实际设备许可独立撤销 P/Q 相应控制授权，及时通知 UR-02/04 | 停止对无权通道生成新的有效控制许可；故障解除且设备反馈及控制权重新证明有效后恢复 | EM-SC-008、019、021 |
| `UR-03-E06` |  设备与能力 | 设备报告能力缺失、理论模型未标定或降额系数无效 | 仅在已验证模型与合法输入完整时按模型估算；否则将相应理论/可用/能力有效标志置假 | 不采用额定功率作为无依据的可用功率；可信报告或模型输入恢复后重新计算 | EM-SC-006、007 |
| `UR-03-E07` |  设备与能力 | 设备 P-Q 可行域异常、共同可行矩形为空、容量预留与实际容量冲突 | 不发布伪造的可用矩形；记录物理域及违反的约束，阻止相关通道扩大能力 | 无可信共同能力时禁止依赖该能力的常规分配与写入；新设备能力及配置重新验证后恢复 | EM-SC-007、011 |
| `UR-03-E08` |  配置与契约 | 单机状态更新局部失败、设备型号测点映射缺失、单位/方向不一致 | 不发布混合版本的有效状态；对受影响设备/字段报告配置或转换错误 | 其余设备继续更新；修复映射并完成合法配置加载后重新建立受影响设备状态 | EM-SC-012、018 |

设备状态恢复必须以**新的可验证设备证据**为依据，不以通信重新连接本身作为全部控制权限恢复条件。恢复前旧执行记录和各点质量/时标应继续可见，供 UR-05 逐轮订阅及故障分析。

### 3.1.5 UR-04 控制指令下发

#### 3.1.5.1 基本信息与触发方式

<p class="table-caption">表 3-23 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | UR-02、内部调度器 |
| Trigger | `t_send` 固定时基提交槽；新设定值写入待发最新值；权限、能力或截止失效立即取消待提交许可 |
| Input | 表 3-24 所列设定值、设备状态、配置及执行状态 |
| Response | 指令受理、执行状态、异常原因 |
| Destination | Commander、UR-03、UR-05 |
| Output | 单机指令执行记录 $\mathcal E_i$，详见第 9.3.2 节及第 10.4 节 |

<p class="table-caption">表 3-24 UR-04 输入数据</p>

| 输入 | 数学符号 | 逻辑字段 | 来源 |
|---|---|---|---|
| 单机设定值 | $P_{i,\mathrm{set}},Q_{i,\mathrm{set}}$ | `p_set` / `q_set` | UR-02 |
| 单机设定值有效标志 | $b_{i,P,\mathrm{set}},b_{i,Q,\mathrm{set}}$ | `p_set_valid` / `q_set_valid` | UR-02 |
| 设定值生成时间 | $t_{i,P,\mathrm{set}},t_{i,Q,\mathrm{set}}$ | `p_set_at` / `q_set_at` | UR-02 |
| 分配周期标识 | $d_{\mathrm{cycle}}$ | `cycle_id` | UR-02，按通道 |
| 设备标识及指令映射 | $d_{i,\mathrm{id}},\mathcal M_{i,\mathrm{cmd}}$ | `device_id` / `command_mapping` | D1 |
| 设备状态及当前能力 | $\mathcal D_i$ | `device_state` | D2，含物理区间、权限、时标及有效性 |
| 实际设定回读 | $P_{i,\mathrm{fb}},Q_{i,\mathrm{fb}}$ | `p_fb` / `q_fb` | D2 |
| 当前控制运行使能 | $b_{\mathrm{serv,run}},b_{m,\mathrm{run}},b_{i,P,\mathrm{run}},b_{i,Q,\mathrm{run}}$ | `control_enabled` / `mode_enabled` / `p_control_enabled` / `q_control_enabled` | D3 |
| 生效配置摘要 | $n_{\mathrm{config,rev}},d_{\mathrm{config,hash}}$ | `config_revision` / `config_hash` | D1 |
| Commander 设备修订号 | $d_{i,\mathrm{rev}}$ | `expected_revision` | Commander |
| 已受理及未完成指令 | $\mathcal E_i$ | `command_execution` | D3 |

#### 3.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A([发送固定时槽到期]) --> B[读取最新候选设定值及设备状态]
    B --> C[复核时效、权限、配置与能力]
    C --> D[筛选待下发指令]
    D --> E{存在有效待发指令?}
    E -->|是| F[构造批量请求]
    F --> G[SubmitCommands]
    G --> H[记录受理结果]
    E -->|否| I[查询未完成指令]
    H --> I
    I --> J[更新执行记录]
```

<p class="figure-caption">图 3-6 控制指令下发流程</p>

指令提交与执行结果查询异步处理，不阻塞目标计算、分配和设备状态更新。权限丧失时立即禁止新提交，不因等待查询而延迟禁用。

#### 3.1.5.3 业务规则

有效单机控制设定值通过 Commander 提交；受理、执行、最终裁决和设备实际反馈分别追踪。提交失败、结果未知和重复提交必须按照指令身份及幂等规则处理，不能将协议 ACK 等同设备动作成功；详细指令关联契约见第 10.4 节。

同一服务实例、发送时槽最多执行一次**批量提交决策**，同一 `request_id` 的结果查询／幂等恢复不算新的提交决策。候选值只保留每设备、每通道的最新有效版本；跳过已错过的发送槽，不在下一槽集中补发历史批次。提交前必须重新验证设定值生成时间、目标原始有效期、设备源数据质量与有效期、最新控制权、P/Q 共同能力、点映射版本、配置版本和 Commander 已知在途状态；有效截止时间为目标期限、设定值期限及任何更严格安全期限的最早者。已经过期的请求不得因网络超时、排队或重试而延期；即使在发送槽中准备完毕，越过截止时刻也必须拒绝实际提交。结果查询独立于批量提交节拍，不能阻塞下一周期的安全判断。

#### 3.1.5.4 关键约束

1. 不重复实现目标计算、分配算法、设备能力或协议执行。
2. 不将受理、执行、设定回读、实际功率响应混同；使用现有 Commander 幂等及安全机制。
3. 配置切换、禁用及控制权变化必须使受影响的旧待发结果失效，未完成记录不能被直接删除。
4. 所有输出按原控制周期、设备及通道关联；不得阻塞控制计算。每个发送时槽至多执行一次提交决策，禁止由周期内的新事件重入提交。

#### 3.1.5.5 可配置参数

指令批量、超时、查询、幂等和异常处置参数须约束重复控制及资源占用，失败场景保留请求与周期关联；详细参数见第 10.4 节。

#### 3.1.5.6 异常及处理

UR-04 的异常处理必须保留 Commander 的请求幂等、安全闭锁和逐条执行语义。指令已受理、I/O 已结束、设定回读生效、设备功率达到目标是不同状态；不得由本模块擅自相互推断。

<p class="table-caption">表 3-25 UR-04 异常及处理</p>

| 异常编号 | 类型 | 异常场景及判定条件 | 处理动作 | 控制输出与恢复条件 | 验收关联 |
|---|---|---|---|---|---|
| `UR-04-E01` |  控制状态 | 目标过期、遥控禁用、设备控制权丧失或能力收紧 | 立即停止新的提交和重试，旧待发指令失效；既有已受理请求继续跟踪 | 不承诺撤销已受理写入；重新获得有效授权、新目标和安全可行区间后恢复 | EM-SC-013、019、021 |
| `UR-04-E02` |  配置与契约 | 设备/测点修订号与 `expected_revision` 不一致 | 禁止使用旧点映射或未经核验的新修订号直接重放旧命令；查询并校验设备、可写点及单位 | 旧指令标记失效并保留审计；映射和配置一致后按新周期生成指令 | EM-SC-019 |
| `UR-04-E03` |  配置与契约 | 指令类型、数值、单位或期限不符合 Commander 契约 | 本地拒绝构造不合法请求；记录设备/点及字段错误，不自动截断数值或延长时效 | 不发送该条非法指令；修复配置或生成新的合法设定值后提交 | EM-SC-019、020 |
| `UR-04-E04` |  通信与依赖 | 提交超时、网络中断或响应丢失，受理结果未知 | 先以原 `request_id` 查询；仅在原目标仍有效、权限和配置未变化时，以**原身份、原 ID、完全相同请求内容**进行幂等重试 | 受理状态保持未知，不报已失败或已成功；查明请求结果或取得可靠安全证据后恢复新的发送判断 | EM-SC-020、025 |
| `UR-04-E05` |  指令执行 | 批量被明确拒绝、部分单条执行失败 | 按 Commander 原始 `state/outcome/error_code` 逐项记录；保留成功项；失败项重新检查最新合法设定值 | 不以批量受理成功代替逐条执行成功；修复失败原因且重新生成安全有效目标后发起新请求 | EM-SC-020 |
| `UR-04-E06` |  指令执行 | `io_settled=false`、执行状态未知或另一通道在途值可能造成冲突 | 保留未完成记录，按请求 ID 持续查询；根据 UR-03 过渡可行性判定禁止冲突写入 | 未有安全证据前不将当前设备视为已完成新指令；I/O 结束且设备状态重新核验后恢复 | EM-SC-011、020 |
| `UR-04-E07` |  指令执行 | EnergyManager 重启或本地执行记录丢失，无法确认在途指令 | 不把内存清空当成设备无在途指令；使用 Commander 可验证记录与实际回读重建可信执行状态 | 无法证明安全时保持受影响通道闭锁；确认执行边界及设备状态后受控恢复 | EM-SC-020、025 |
| `UR-04-E08` |  权限与安全 | Commander 安全闭锁、无授权、服务不可用 | 记录具体异常并拒绝对应控制写入；不得自动调用 `RecoverDeviceControl` 或绕过 Commander 直写设备 | 经规定授权流程解除闭锁、Commander 可用且设备权限及状态可验证后恢复 | EM-SC-019、025 |

指令失败后的自动重发不是无条件控制策略：**幂等重试**不得改变原请求；**新目标下发**必须经过新的 UR-02 计算及 UR-04 执行前校验。UR-04 不新增独立持久化指令队列，不实现设备协议或 PLC 写入。

### 3.1.6 UR-05 服务管理与对外接口

#### 3.1.6.1 基本信息与触发方式

<p class="table-caption">表 3-26 UR-05 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | CLI、外部管理、调度和监控系统、内部启动流程 |
| Trigger | gRPC 请求、启动、显式配置 Reload、控制周期记录和执行状态更新 |
| Input | 管理请求、遥控使能、遥调目标、订阅范围及配置服务响应 |
| Response | 管理操作结果、遥控／遥调受理结果、持续控制数据流 |
| Destination | Configuration Service、UR-01～UR-04、外部订阅者 |
| Output | D1 当前生效配置、D3 遥控与遥调运行状态及控制周期数据 |

#### 3.1.6.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A([管理请求或控制数据事件]) --> B[请求类型及权限检查]
    B --> C{业务类别}
    C -->|CommonService| D[通用服务管理及配置加载]
    C -->|遥控| E[更新运行使能]
    C -->|遥调| F[校验并更新目标]
    C -->|订阅| G[注册数据订阅]
    D <-->|gRPC| H[Configuration Service]
    D --> I[(D1 生效配置)]
    E --> J[(D3 控制运行数据)]
    F --> J
    J --> K[读取对应周期实际输入、中间量及输出]
    G --> K
    K --> L[异步持续推送]
    D --> M[返回处理结果]
    E --> M
    F --> M
```

<p class="figure-caption">图 3-7 服务管理与对外接口流程</p>

#### 3.1.6.3 业务规则

系统应提供统一服务管理能力与遥控使能、遥调目标设置、控制数据订阅三项专用业务能力。公共接口遵循统一公共契约，本模块只负责其实际返回内容；专用接口必须明确请求反馈、执行副作用、拒绝条件及订阅完整性。接口消息、字段、错误与时序统一在第 9 章定义。

#### 3.1.6.4 关键约束

1. 对外仅八个通用 RPC 与三个业务专用 RPC；持久化配置修改仍由 Configuration Service 负责。
2. 遥控是运行期使能，不改变 D1 配置及 PLC 原始使能；遥调是目标输入，不直接控制设备。运行授权不得突破配置及设备实际控制权。
3. 每一控制模式仅一个有效目标来源，目标超时或非法输入不得维持虚假有效状态。
4. 遥信／遥测必须包含完整实际设备输入及逐台输出，不能只提供全场汇总。不同通道、周期和异步执行结果明确关联。
5. 查询与订阅不得阻塞实时控制；数据缺失、未执行、无权、不适用和零值语义不同。
6. 通用配置查询与加载统一使用 `CommonService.GetConfig`、`CommonService.ReloadConfig`，公共消息与错误语义引用《Common 接口设计》。EnergyManager 不实现独立的配置管理 Service，也不维护重复的公共接口定义。

#### 3.1.6.5 可配置参数

对外控制使能、目标有效期、订阅范围、背压、配置应用与诊断参数应具备明确合法域、默认行为及生效条件；具体接口参数与消息类型见第 9 章。

#### 3.1.6.6 异常及处理

UR-05 异常按**配置与契约、通信与依赖、权限与安全、输入数据、控制状态、订阅与时序**分类。业务输入拒绝不影响无关服务查询；客户端失联或消费缓慢不得阻塞 UR-01～UR-04 实时计算及指令处理。

<p class="table-caption">表 3-27 UR-05 异常及处理</p>

| 异常编号 | 类型 | 异常场景及判定条件 | 处理动作 | 响应与恢复条件 | 验收关联 |
|---|---|---|---|---|---|
| `UR-05-E01` |  输入数据 | 遥调目标过期、乱序、来源冲突、类型/量纲非法或值非有限 | 拒绝输入；增量事件按 ID 幂等处理，拒绝重复累计；不隐式采用第二来源 | 返回未受理及原因；合法新事件/目标生效后触发 UR-01 | EM-SC-004、014 |
| `UR-05-E02` |  控制状态 | 遥控禁用时仍存在 Commander 已受理指令 | 立即停止产生对应新控制命令；保持在途执行记录及订阅可用 | 明确返回“运行使能变更已受理”而非“已撤销设备指令”；经 UR-04/UR-03 判定安全后才能重新使能 | EM-SC-013、020 |
| `UR-05-E03` |  配置与契约 | `GetConfig` 调用时服务尚无已生效配置 | 按统一契约返回无生效配置/明确失败，不读取数据库待生效值冒充当前生效值 | `GetServiceStatus` 保留真实运行状态；合法配置首次加载并生效后可查询 | EM-SC-018 |
| `UR-05-E04` |  配置与契约 | 数据库配置修改成功但未 Reload，或新版需要重启才能安全生效 | 区分数据库 revision 与服务生效 revision/hash；不能安全切换时返回 `RESTART_REQUIRED` | `GetConfig` 始终返回原生效配置；完成安全重启及校验后更新摘要 | EM-SC-018 |
| `UR-05-E05` |  配置与契约 | 某通用 RPC 对特定服务不适用 | 按统一通用契约返回 gRPC `UNIMPLEMENTED`；仅在**已实现但无数据**时返回空结果 | `GetCapabilities` 只声明实际支持能力；能力具备后正常响应 | EM-SC-018 |
| `UR-05-E06` |  通信与依赖 | Configuration Service 不可用，或 Reload 获取/校验失败 | 不修改既有生效配置及版本；向调用者报告 `FAILED`，并记录依赖异常 | 原安全可运行任务继续使用唯一有效快照；依赖恢复后由授权方**显式**再次 Reload | EM-SC-018、025 |
| `UR-05-E07` |  权限与安全 | gRPC 无权限访问、遥控越过配置许可或设备控制权 | 拒绝请求并记录授权失败，不修改 D3 运行遥控状态 | 返回明确错误；合法身份且配置/设备权限允许时可重新申请 | EM-SC-013、016 |
| `UR-05-E08` |  权限与安全 | `SubscribeControlData` 范围/设备 ID 不合法，或客户端缺少单机访问权限 | 拒绝订阅或未授权范围，不泄露其他设备状态；不为部分非法 ID 静默扩大订阅范围 | 合法范围及授权具备后重新订阅 | EM-SC-016 |
| `UR-05-E09` |  订阅与时序 | 订阅消费者缓慢、缓冲溢出、连接断开或重连 | 用有界非阻塞队列；报告缺口/序号，必要时终止流；重连区分新实例和新流，不伪造历史回放 | 正常控制仍运行；重连后仅订阅后续事件，缺失历史不宣称已补齐 | EM-SC-015、017、024 |
| `UR-05-E10` |  订阅与时序 | P/Q 轮次不同步，UR-04 异步结果迟到，或某轮 UR-01 未触发 UR-02 | 保留实例、通道、目标/分配周期和请求 ID；按**原周期**发执行更新，不合成伪完整周期 | 订阅记录明确标出尚无分配/待执行/更新到达；相关原始记录可对齐后继续显示 | EM-SC-015、016、020 |

每类错误应携带稳定错误代码、关联请求/周期标识及必要时间戳。遥调和遥控仅对运行期状态生效，不能通过异常重试形成持久化配置变更；订阅空值应区分**未执行、不适用、无效、未授权、数值零**五种语义。


### 3.1.7 UR-06 服务运行生命周期

#### 3.1.7.1 基本信息与触发方式

<p class="table-caption">表 3-28 UR-06 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | 容器／进程管理系统、管理客户端；依赖状态变化可自动触发恢复 |
| Trigger | Lifecycle：启动、停止、受控重启、异常退出后启动；State：Configuration／Commander 恢复 |
| Input | `service_id`、Configuration 地址及完整配置、停止信号和期限、设备最新有效状态、Commander 控制恢复与在途结果证据 |
| Response | 服务就绪／等待／停止状态、实际生效配置标识、未完成操作与错误原因 |
| Destination | Common 管理接口、业务周期任务、Commander |
| Output | 安全开放／撤销新周期准入、受控释放资源、具备证明后恢复控制；不因进程重启自动重放未知指令 |

#### 3.1.7.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A(["启动或重启"]) --> B["连接 Configuration 并请求完整配置"]
    B --> C{"配置服务可达?"}
    C -->|否| D["WAIT_CONFIG：限时等待并重试；禁止控制"]
    D --> B
    C -->|是| E{"配置完整合法?"}
    E -->|否| F["FAILED：报告配置错误；禁止控制"]
    E -->|是| G["建立依赖与控制恢复证据"]
    G --> H{"依赖与控制安全可证明?"}
    H -->|否| I["WAIT_DEPENDENCIES：重试且保持闭锁"]
    I --> G
    H -->|是| J["READY：允许经授权的新控制周期"]
    J --> K{"收到停止信号?"}
    K -->|否| J
    K -->|是| L["STOPPING：关闭新准入并记录在途请求"]
    L --> M["安全停止周期、订阅与本地资源"]
    M --> N(["停止；外部已受理命令仍由 Commander 负责"])
```

<p class="figure-caption">图 3-8 EnergyManager 启动、等待配置、停止与重启恢复流程</p>

#### 3.1.7.3 业务规则

| 场景 | 行为与结果 |
|---|---|
| 启动 | 先取得完整有效配置，再装配资源；初次 READY 不意味着可以跳过目标、设备状态及控制权限校验 |
| 配置服务暂不可达 | 进入等待重试状态，禁止任何新设备控制；报告依赖、重试及已等待时间；不得伪报 READY |
| 配置校验失败 | 不使用部分配置、不启动不安全任务；报告具体配置问题，合法配置获得后重新装配 |
| 停止／受控重启 | 立即停止新周期及新命令提交，安全收敛本地任务，保留 Commander 在途结果身份；重启按完整启动规则处理 |
| 异常退出恢复 | 不以丢失的内存账本认定指令结束；必须查询 Commander 的控制恢复、Fencing 和可信执行状态，不能确认时相关设备继续闭锁 |

#### 3.1.7.4 关键约束

1. 运行状态内部允许 `WAIT_CONFIG`、`WAIT_DEPENDENCIES`，对外映射 Common 的既有运行状态；不得扩展 `common.proto` 的枚举。状态与依赖详情必须可查询。
2. 等待依赖不得形成无限紧密循环；重试具有明确延迟、限流和取消路径。若配置本身非法，应反馈失败原因，不把永久错误当成暂时通信故障。
3. 停止不代表 Commander 已受理的写入被撤销；执行状态未知必须保留 UNKNOWN，不能盲目更换 request_id 重放。
4. Ready、控制授权、设备数据有效、指令实际执行属于不同事实；一项不能代替另一项。

#### 3.1.7.5 可配置参数

| 参数 | 作用范围及约束 |
|---|---|
| 配置连接／重试间隔 | Service 运行策略，正时长、可取消；不作为业务控制指令 |
| 关闭期限 | Service 运行策略，正时长；期限耗尽要显式报告剩余资源和在途操作 |
| 外部依赖超时 | Service 运行策略，正时长，不能代替业务输入的最大有效年龄 |

#### 3.1.7.6 异常及处理

<p class="table-caption">表 3-29 UR-06 生命周期异常及处理</p>

| 异常编号 | 类型 | 触发条件 | 处理与业务影响 | 恢复条件 |
|---|---|---|---|---|
| `UR-06-E01` | 配置 | 配置不合法、身份／权限无效 | 不进入 READY，不创建新的可执行控制输出 | 获取并校验新的合法配置与授权 |
| `UR-06-E02` | 依赖 | Configuration 或 Commander 暂不可达 | 等待依赖恢复；受影响设备保持控制闭锁 | 连接恢复并验证依赖与控制状态 |
| `UR-06-E03` | 停止 | 关闭期限耗尽且存在未结束的本地或外部执行责任 | 报告剩余资源和 UNKNOWN；不得将超时视为安全结束 | I/O 已安全结束或得到可信隔离证据 |
| `UR-06-E04` | 依赖 | 停止／重启期间外部依赖不可达 | 不伪报执行成功；原有在途执行责任保留 | 依赖恢复且执行结果可验证 |
| `UR-06-E05` | 恢复 | 旧 I/O、Fencing 或控制权状态无法确认 | 保持相关设备闭锁，不自动重复下发 | Commander 受控恢复及可信状态证据完备 |
| `UR-06-E06` | 依赖 | 异常退出后配置或 Commander 不可达 | 等待恢复且不得恢复新控制 | 依赖可达、版本和权限重新核验 |

## 3.2 功能需求

本节条目仅由第 3.1 节已确认的原始需求归纳，不新增外部业务能力。

| 编号 | 需求 | 可验证结果 | 来源 UR |
|---|---|---|---|
| `FR-01` | 双通道功率控制目标 | 按模式配置唯一指令来源（gRPC／Redis／支持的内部计算），分别计算 AGC/PFR/INR 与 AVC/PVR 的有效目标，并保持模式优先级及来源约束 | UR-01 |
| `FR-02` | 单机功率分配 | 支持等功率／等增量、绝对／增量比例、方向优先级及基本 LP/QP 优化目标；区分参与、固定、解除限发、只读等设备状态 | UR-02、UR-03 |
| `FR-03` | 设备状态与能力 | 按固定时基至多每槽更新一次完整状态版本，保留原始源时标并按有效期即时撤销失效许可；输出独立控制许可及 P/Q 同时可行能力边界 | UR-03 |
| `FR-04` | 执行及结果 | 按固定发送时槽至多一次批量提交决策，提交前再次检查全部时效与安全条件；使用 Commander 受理及原请求结果查询，逐点关联执行和实际回读 | UR-04 |
| `FR-05` | 运行遥控与目标遥调 | 提供有界授权使能、来源受控目标修改、单机通道许可 | UR-05、UR-01 |
| `FR-06` | 逐轮全场与单机数据订阅 | 提供输入、完整设备状态、中间量、设定与执行状态的逐轮可关联数据 | UR-05、UR-01～UR-04 |
| `FR-07` | 服务生命周期 | 安全启动、停止、重启及异常恢复 | UR-06 |
| `FR-08` | 配置生效与管理 | 区分配置权威发布与当前生效版本，按原子快照生效 | UR-05、UR-06 |

## 3.3 性能需求

本节由第 3.1 节原始需求归纳。**安全性与功能正确性具有硬性判据；尚无可靠的产能目标时，按 §2.3.8 执行限时上限探索。** 可达负载只针对已冻结的硬件、外部依赖与算法工况有效。

| 编号 | 需求 | 功能／性能硬性约束 | 能力测量对象与输出 | 来源 UR |
|---|---|---|---|---|
| `PR-01` | P/Q 控制周期与控制律 | 固定时基、同通道同槽至多一次；每轮使用一致快照；超期记录并跳槽，不补跑或漂移；不得虚报准时 | 分别测量 P/Q 计划周期、计算时延 P50/P95/P99、超周期次数、可持续控制频率及 CPU | UR-01、UR-02 |
| `PR-02` | 单机规模、分配与指令 | 每发送槽至多一次批量提交决策；临近或超过有效截止拒绝写入；设定值符合可行区间，不把 Commander 受理当作物理执行成功 | 在固定设备类型配比和算法配置下搜索最高合格设备数／点数／频率，报告分配耗时、批量受理时延、执行结果及背压 | UR-02、UR-04 |
| `PR-03` | 逐轮订阅隔离与完整性 | 每轮必须能关联全场输入、逐台设备输出；有数据丢失须明示缺口，慢客户端不得阻塞控制 | 在固定订阅消息大小下搜索最高合格订阅连接数及推送速率，报告缺口、缓冲峰值、推送 P99 | UR-05 |
| `PR-04` | 运行生命周期 | 不可安全启动时禁止 READY；未安全终结的命令不得被误报已完成 | 测量启动／安全停止／重启／异常恢复的耗时分布、超时及未收敛数量，记录瓶颈 | UR-06 |
| `PR-05` | 真实闭环持续能力 | 全链路安全不变量不得因高负载退化；任何未完成或未知执行须如实呈现 | 固定 Redis→EnergyManager→Commander→Gateway/设备链路，逐级提高设备数、控制频率、订阅并发，报告最高重复验证通过的持续负载与首个失效档位 | UR-01～UR-05 |

**推荐探索预算（可按测试环境修订）**：每个固定工况最多 2 h；从基准安全负载开始逐级提升，首次失败后在预算内细分边界；候选档位预热 1 min、稳态运行 5 min、至少重复 3 次。该预算和时间窗口是**测试方法参数**，不是业务性能目标，也不等于长稳可靠性验收时长。硬性控制周期、输入有效期、能力约束与安全规则仍以第 3.1 节为准；不能由测量结果自动放宽。

报告 $L_{\mathrm{pass}}$（最高已测且所有功能／安全／实时性判据通过的负载）及 $L_{\mathrm{fail}}$（已观测的最低失败档位，若有），并记录完整硬件、依赖、负载向量及置信证据；不存在可证的固定上限时应写“上限未收敛”。`MEASURED` 仅表示测得能力；只有事先获批准的数值指标才允许 `TARGET_PASS/FAIL`。

## 3.4 可靠性需求

本节条目仅由第 3.1 节已确认的原始需求归纳，不新增外部业务能力。

| 编号 | 需求 | 可验证结果 | 来源 UR |
|---|---|---|---|
| `RR-01` | 来源质量与时效 | 数据过期、坏质量、乱序、量纲错误时即时撤销相关下发许可；不因定时状态刷新或重试延长源数据有效期 | UR-01、UR-03、UR-04 |
| `RR-02` | 共同能力与快照 | P/Q 独立周期共同满足设备能力安全边界；新旧周期及配置不混合 | UR-02、UR-03 |
| `RR-03` | 不确定执行 | 保留原 request_id，区分 accepted、执行终态、io_settled 与设备回读 | UR-04 |
| `RR-04` | 配置切换 | 配置变化不影响在途旧版本执行责任，应用失败不产生混合版本控制结果 | UR-05、UR-06 |
| `RR-05` | 依赖故障恢复 | Redis、Commander、配置依赖故障与恢复期间禁止不安全写入 | UR-03～UR-06 |

## 3.5 安全需求

本节条目仅由第 3.1 节已确认的原始需求归纳，不新增外部业务能力。

| 编号 | 需求 | 可验证结果 | 来源 UR |
|---|---|---|---|
| `SR-01` | 控制授权 | 运行遥控只能收紧配置许可；设备本地、外部接管或安全闭锁时禁止写入 | UR-02～UR-05 |
| `SR-02` | 设定值物理约束 | 每个设备 P/Q 组合及过渡过程满足共同物理能力约束 | UR-02～UR-04 |
| `SR-03` | gRPC 访问边界 | 查询／遥控／遥调／订阅按身份和设备授权隔离；不泄露非授权设备 | UR-05 |
| `SR-04` | 状态不确定保护 | 未知执行与旧 I/O 未结束时不得自动解除 Commander 安全闭锁 | UR-04、UR-06 |

## 3.6 横切能力需求

本节条目仅由第 3.1 节已确认的原始需求归纳，不新增外部业务能力。

| 编号 | 需求 | 可验证结果 | 来源 UR |
|---|---|---|---|
| `CR-01` | 周期可观测性 | 每轮记录时槽标识、计划／实际开始时间、输入版本、计算完成时间及超期／跳槽原因；保存设备状态、设定值与配置版本 | UR-01～UR-05 |
| `CR-02` | 关联追踪 | 周期 ID、控制通道、request_id、command_id 与设备回读可独立关联 | UR-04、UR-05 |
| `CR-03` | 异常诊断 | 每类异常记录具体对象、原因、输出影响与恢复时刻 | UR-01～UR-06 |
| `CR-04` | 运行管理 | 具备配置、运行状态、健康、诊断及访问控制；真实能力由契约标明 | UR-05～UR-06 |

## 3.7 总—分一致性检查

| 原始需求 | 分类需求回溯 | 使用场景最低覆盖 |
|---|---|---|
| UR-01 | FR-01、FR-05、FR-06、PR-01、RR-01、CR-01、CR-03 | EM-SC-001、EM-SC-002、EM-SC-003、EM-SC-004、EM-SC-005、EM-SC-009、EM-SC-012、EM-SC-013、EM-SC-014、EM-SC-015、EM-SC-017、EM-SC-018、EM-SC-022、EM-SC-023、EM-SC-024、EM-SC-025、EM-SC-026、EM-SC-029、EM-SC-030 |
| UR-02 | FR-02、FR-06、PR-01、PR-02、RR-02、SR-01、SR-02、CR-01、CR-03 | EM-SC-001、EM-SC-002、EM-SC-003、EM-SC-004、EM-SC-005、EM-SC-006、EM-SC-007、EM-SC-008、EM-SC-009、EM-SC-010、EM-SC-011、EM-SC-012、EM-SC-013、EM-SC-015、EM-SC-016、EM-SC-017、EM-SC-018、EM-SC-019、EM-SC-021、EM-SC-022、EM-SC-023、EM-SC-024、EM-SC-025、EM-SC-026、EM-SC-030 |
| UR-03 | FR-02、FR-03、FR-06、RR-01、RR-02、RR-05、SR-01、SR-02、CR-01、CR-03 | EM-SC-001、EM-SC-002、EM-SC-006、EM-SC-007、EM-SC-008、EM-SC-009、EM-SC-010、EM-SC-011、EM-SC-012、EM-SC-015、EM-SC-016、EM-SC-017、EM-SC-018、EM-SC-019、EM-SC-020、EM-SC-021、EM-SC-022、EM-SC-023、EM-SC-024、EM-SC-025、EM-SC-026、EM-SC-028、EM-SC-030、EM-SC-031 |
| UR-04 | FR-04、FR-06、PR-02、RR-03、RR-05、SR-01、SR-02、SR-04、CR-01、CR-02、CR-03 | EM-SC-001、EM-SC-002、EM-SC-003、EM-SC-004、EM-SC-007、EM-SC-008、EM-SC-011、EM-SC-012、EM-SC-013、EM-SC-015、EM-SC-016、EM-SC-017、EM-SC-018、EM-SC-019、EM-SC-020、EM-SC-021、EM-SC-022、EM-SC-023、EM-SC-024、EM-SC-025、EM-SC-026、EM-SC-028、EM-SC-029、EM-SC-030、EM-SC-031 |
| UR-05 | FR-05、FR-06、FR-08、PR-03、RR-04、RR-05、SR-01、SR-03、CR-01、CR-02、CR-03、CR-04 | EM-SC-001、EM-SC-002、EM-SC-003、EM-SC-004、EM-SC-005、EM-SC-006、EM-SC-007、EM-SC-008、EM-SC-009、EM-SC-010、EM-SC-012、EM-SC-013、EM-SC-014、EM-SC-015、EM-SC-016、EM-SC-017、EM-SC-018、EM-SC-019、EM-SC-020、EM-SC-021、EM-SC-022、EM-SC-023、EM-SC-024、EM-SC-025、EM-SC-026、EM-SC-027、EM-SC-028、EM-SC-029、EM-SC-030、EM-SC-031 |
| UR-06 | FR-07、FR-08、PR-04、RR-04、RR-05、SR-04、CR-03、CR-04 | EM-SC-025、EM-SC-026、EM-SC-027、EM-SC-028、EM-SC-029、EM-SC-030 |

**一致性裁决：**以上为设计追溯关系，不等于测试已实现或已执行。第 4 章必须覆盖所有原始异常编号，第 12 章必须覆盖所有实际场景分支；未满足前不得裁决设计完全通过。

# 4. 用例视图

## 4.1 系统边界与参与者

EnergyManager 的业务参与者是调度与监控系统、运维／管理客户端、进程管理系统。Redis、Configuration、Commander、Gateway 与现场设备是业务依赖／数据输出目标，不将其内部 Task 当作发起用例的参与者。下图仅表达系统边界，不代替第五章 Level 0/1 DFD。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    OP["调度／监控系统"] <-->|"遥调／遥控／周期流"| EM["EnergyManager"]
    SYS["进程管理系统"] -->|"启停／恢复"| EM
    REDIS["Redis 实时业务数据"] -->|"测量与设备状态"| EM
    CONFIG["Configuration"] -->|"配置闭包及发布信息"| EM
    EM -->|"单机功率指令"| CMD["Commander"]
    CMD -->|"受理与执行结果"| EM
```

<p class="figure-caption">图 4-1 EnergyManager 系统边界与外部交互</p>

## 4.2 业务场景与完整用例
**业务用例按外部业务目标归并，不按控制模式、RPC、设备型号或单个异常建 UC。** 在保证 31 个场景与 50 条异常规则完整保留的前提下，本版归并为 **5 个 UC**；原细化业务场景继续使用稳定编号 `EM-SC-001`～`EM-SC-031`，正常／异常／恢复分支保留为 `EM-SC-xxx-N`、`EM-SC-xxx-Eyy`。测试实施阶段将实际 TC 映射到稳定场景分支；设计验收分母不依赖预先规定的 TC 数量。

<p class="table-caption">表 4-1 业务用例总览</p>

| UC | 完整外部业务目标 | 场景条目数 | 场景编号 |
|---|---|---:|---|
| `EM-UC-01` | 电厂自动功率控制 | 17 | `EM-SC-001`～`EM-SC-012`, `EM-SC-020`～`EM-SC-023`, `EM-SC-030` |
| `EM-UC-02` | 远程控制与服务管理 | 3 | `EM-SC-013`, `EM-SC-014`, `EM-SC-027` |
| `EM-UC-03` | 控制数据监视 | 4 | `EM-SC-015`, `EM-SC-016`, `EM-SC-017`, `EM-SC-031` |
| `EM-UC-04` | 配置变更与生效 | 3 | `EM-SC-018`, `EM-SC-019`, `EM-SC-026` |
| `EM-UC-05` | 服务运行与故障恢复 | 4 | `EM-SC-024`, `EM-SC-025`, `EM-SC-028`, `EM-SC-029` |

每个细化场景属于且仅属于一个 UC，但不同 UC 可共同覆盖同一原始需求。归并原则是**尽量少的 UC 覆盖完整需求**，而不是把每条 UR 机械拆成独立 UC。第 12.3 节提供全部场景分支的输入、故障注入、验收谓词与证据要求；第 4.4 节建立异常规则的逆向映射。

### 4.2.1 EM-UC-01 电厂自动功率控制

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["调度目标/事件/设备状态到达"]) --> B["校验目标来源、使能、状态质量与时效"]
    B --> C{"关键条件满足？"}
    C -->|是| D[["计算场站 P/Q 目标"]]
    D --> E[["形成同轮控制快照并执行逐机分配"]]
    E --> F[["提交 Commander 并持续关联执行结果"]]
    F --> G[/"输出全场与逐机控制记录"/]
    C -->|否| H["输入无效、能力不足或依赖受限"]
    H --> I[/"拒绝、降级或显式输出未满足量"/]
    G --> J(["结束或进入下一轮"])
    I --> J
```

<p class="figure-caption">图 4-2 电厂自动功率控制业务活动图</p>

<p class="table-caption">表 4-2 EM-UC-01 细化场景与需求</p>

| SC | 场景条件或业务变化 | 来源 UR | 测试与异常追溯 |
|---|---|---|---|
| `EM-SC-001` | 电厂接受 AGC 有功目标 | UR-01,UR-02,UR-03,UR-04,UR-05 | 1 个已定义分支；详见 §12.3.33 |
| `EM-SC-002` | 电厂接受 AVC 无功目标，有功控制同时运行 | UR-01,UR-02,UR-03,UR-04,UR-05 | 1 个已定义分支；详见 §12.3.33 |
| `EM-SC-003` | 正常 AGC／AVC 期间发生一次调频和惯量事件 | UR-01,UR-02,UR-04,UR-05 | 5 个已定义分支；详见 §12.3.33 |
| `EM-SC-004` | 调度源由配置明确为 gRPC 或 Redis | UR-01,UR-02,UR-04,UR-05 | 7 个已定义分支；详见 §12.3.33 |
| `EM-SC-005` | AGC、AVC 控制正常，控制律分别配置 Direct/P/PI/PID 的已支持组合 | UR-01,UR-02,UR-05 | 3 个已定义分支；详见 §12.3.33 |
| `EM-SC-006` | 风机/光伏实际出力和可用功率变化 | UR-02,UR-03,UR-05 | 3 个已定义分支；详见 §12.3.33 |
| `EM-SC-007` | 储能 PCS 充放电及 SVG 无功调节 | UR-02,UR-03,UR-04,UR-05 | 4 个已定义分支；详见 §12.3.33 |
| `EM-SC-008` | 样板机、固定控制、待机、外部接管及设备断连混合运行 | UR-02,UR-03,UR-04,UR-05 | 5 个已定义分支；详见 §12.3.33 |
| `EM-SC-009` | 电厂目标可行或超出总能力 | UR-01,UR-02,UR-03,UR-05 | 4 个已定义分支；详见 §12.3.33 |
| `EM-SC-010` | 四类分配策略及上下调策略投入 | UR-02,UR-03,UR-05 | 3 个已定义分支；详见 §12.3.33 |
| `EM-SC-011` | 视在容量受限，P/Q 独立周期和动态能力边界同时变化 | UR-02,UR-03,UR-04 | 6 个已定义分支；详见 §12.3.33 |
| `EM-SC-012` | 设备实时输入缺失、过期、坏质量、源时标重复或回退 | UR-01,UR-02,UR-03,UR-04,UR-05 | 8 个已定义分支；详见 §12.3.33 |
| `EM-SC-020` | Commander 异步执行、超时及重试 | UR-03,UR-04,UR-05 | 8 个已定义分支；详见 §12.3.33 |
| `EM-SC-021` | 设备故障或可用容量骤降时仍存在在途命令 | UR-02,UR-03,UR-04,UR-05 | 5 个已定义分支；详见 §12.3.33 |
| `EM-SC-022` | 完整风机电厂 AGC／AVC 控制闭环 | UR-01,UR-02,UR-03,UR-04,UR-05 | 2 个已定义分支；详见 §12.3.33 |
| `EM-SC-023` | 混合设备电厂双通道运行 | UR-01,UR-02,UR-03,UR-04,UR-05 | 1 个已定义分支；详见 §12.3.33 |
| `EM-SC-030` | 跨版本输入快照与分配一致性 | UR-01,UR-02,UR-03,UR-04,UR-05 | 1 个已定义分支；详见 §12.3.33 |

**验收闭环**：本 UC 覆盖目标选择、状态有效性、能力判定、分配、下发和执行结果关联；其正常、异常、边界及恢复分支均须在第十二章形成独立可观察验收谓词。

### 4.2.2 EM-UC-02 远程控制与服务管理

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["调度/运维 RPC"]) --> B["认证、授权、参数及目标来源校验"]
    B --> C{"关键条件满足？"}
    C -->|是| D[["应用遥控、接收遥调或执行 Common 查询"]]
    D --> E[/"返回受理结果、当前状态或目标回显"/]
    C -->|否| F["未授权、参数无效或服务不支持"]
    F --> G[/"拒绝操作并返回原因"/]
    E --> H(["结束"])
    G --> H
```

<p class="figure-caption">图 4-3 远程控制与服务管理业务活动图</p>

<p class="table-caption">表 4-3 EM-UC-02 细化场景与需求</p>

| SC | 场景条件或业务变化 | 来源 UR | 测试与异常追溯 |
|---|---|---|---|
| `EM-SC-013` | 调度员远程启停控制功能或单机通道 | UR-01,UR-02,UR-04,UR-05 | 4 个已定义分支；详见 §12.3.33 |
| `EM-SC-014` | 调度员通过遥调发送绝对目标、增量及事件动作 | UR-01,UR-05 | 5 个已定义分支；详见 §12.3.33 |
| `EM-SC-027` | 配置接口鉴权及不支持语义 | UR-05 | 1 个已定义分支；详见 §12.3.33 |

### 4.2.3 EM-UC-03 控制数据监视

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["监控端建立订阅"]) --> B["确认范围、权限和周期标识"]
    B --> C{"关键条件满足？"}
    C -->|是| D[["推送全场输入、逐机中间量和下发值"]]
    D --> E[/"按源周期关联执行更新"/]
    C -->|否| F["慢消费者、断链或无效过滤条件"]
    F --> G[/"有界隔离并显式报告缺口"/]
    E --> H(["结束或等待下一轮"])
    G --> H
```

<p class="figure-caption">图 4-4 控制数据监视业务活动图</p>

<p class="table-caption">表 4-4 EM-UC-03 细化场景与需求</p>

| SC | 场景条件或业务变化 | 来源 UR | 测试与异常追溯 |
|---|---|---|---|
| `EM-SC-015` | 监控系统订阅全场逐轮控制数据 | UR-01,UR-02,UR-03,UR-04,UR-05 | 3 个已定义分支；详见 §12.3.33 |
| `EM-SC-016` | 运维只查看一台或数台设备 | UR-02,UR-03,UR-04,UR-05 | 4 个已定义分支；详见 §12.3.33 |
| `EM-SC-017` | 监控客户端断网、消费缓慢或订阅重连 | UR-01,UR-02,UR-03,UR-04,UR-05 | 2 个已定义分支；详见 §12.3.33 |
| `EM-SC-031` | 订阅数据语义与边界 | UR-03,UR-04,UR-05 | 1 个已定义分支；详见 §12.3.33 |

### 4.2.4 EM-UC-04 配置变更与生效

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["配置修改/服务启动"]) --> B["读取并校验候选配置与映射"]
    B --> C{"关键条件满足？"}
    C -->|是| D[["在安全周期边界切换生效配置"]]
    D --> E[/"报告生效版本、结果和差异"/]
    C -->|否| F["配置非法、缺失或在途冲突"]
    F --> G[/"保留原生效配置或拒绝 READY"/]
    E --> H(["结束"])
    G --> H
```

<p class="figure-caption">图 4-5 配置变更与生效业务活动图</p>

<p class="table-caption">表 4-5 EM-UC-04 细化场景与需求</p>

| SC | 场景条件或业务变化 | 来源 UR | 测试与异常追溯 |
|---|---|---|---|
| `EM-SC-018` | 管理员修改控制增益、分配参数或设备配置 | UR-01,UR-02,UR-03,UR-04,UR-05 | 7 个已定义分支；详见 §12.3.33 |
| `EM-SC-019` | 设备控制点映射、Commander 修订号或控制权限发生变化 | UR-02,UR-03,UR-04,UR-05 | 7 个已定义分支；详见 §12.3.33 |
| `EM-SC-026` | 配置缺失及冷启动受控拒绝 | UR-01,UR-02,UR-03,UR-04,UR-05,UR-06 | 7 个已定义分支；详见 §12.3.33 |

### 4.2.5 EM-UC-05 服务运行与故障恢复

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["进程启停或依赖变化"]) --> B["核对配置、关键依赖和在途责任"]
    B --> C{"关键条件满足？"}
    C -->|是| D[["执行运行、恢复或受控停止"]]
    D --> E[/"完成有界恢复或明确不可就绪"/]
    C -->|否| F["依赖断链、旧 I/O 未安全结束"]
    F --> G[/"阻断不安全新控制并报告真实状态"/]
    E --> H(["结束或等待下一轮"])
    G --> H
```

<p class="figure-caption">图 4-6 服务运行与故障恢复业务活动图</p>

<p class="table-caption">表 4-6 EM-UC-05 细化场景与需求</p>

| SC | 场景条件或业务变化 | 来源 UR | 测试与异常追溯 |
|---|---|---|---|
| `EM-SC-024` | 标称规模长期控制与订阅负载 | UR-01,UR-02,UR-03,UR-04,UR-05,UR-06 | 2 个已定义分支；详见 §12.3.33 |
| `EM-SC-025` | Redis、Configuration、Commander 或 Gateway 在运行中临时不可用 | UR-01,UR-02,UR-03,UR-04,UR-05,UR-06 | 9 个已定义分支；详见 §12.3.33 |
| `EM-SC-028` | 进程重启与在途控制恢复 | UR-03,UR-04,UR-05,UR-06 | 7 个已定义分支；详见 §12.3.33 |
| `EM-SC-029` | 服务隔离及安全停机 | UR-01,UR-04,UR-05,UR-06 | 4 个已定义分支；详见 §12.3.33 |

**验收闭环**：本 UC 各场景的正常、异常、边界及恢复分支均须与第三章规则一致，并在第十二章有独立可观察的验收谓词；不得以本 UC 主路径通过代表全部 SC 通过。

## 4.3 关键业务交互

以下顺序图强调输入与计算快照、Commander 执行状态的时间关系。图只定义系统可观察交互，不负责规划具体 Task 或锁。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant D as 调度系统
    participant E as EnergyManager
    participant R as Redis
    participant C as Commander
    participant M as 监控订阅者
    D->>E: SetControlTarget(目标、来源、事件)
    R-->>E: 设备状态和测量样本
    E->>E: 固定本轮输入与能力快照
    E->>E: UR-01 目标计算、UR-02 逐台分配
    E-->>M: 本轮全场输入／逐机状态／中间量／最终设定值
    E->>C: SubmitCommands(request_id, items)
    C-->>E: 原子受理结果／command_ids
    E->>C: GetRequestResult(request_id)
    C-->>E: 逐条执行状态及 io_settled
    E-->>M: 原周期关联执行更新
```

<p class="figure-caption">图 4-7 控制目标、状态、分配与执行的关键时序</p>

## 4.4 用例与原始需求异常全覆盖检查

本节对第三章异常规则的**原始分母逐条核验**，确保合并 UC 不删减异常及恢复条件。每条异常至少对应一个 `EM-SC-xxx-Eyy`，对应 System Test 在 §12.3。以下映射仅证明设计编号存在，不证明测试已实现或通过。

<p class="table-caption">表 4-7 原始异常与归并业务用例、细化场景映射</p>

| 来源异常 | 归并 UC | 最低场景分支（详见 §12.3.33） | 设计映射 |
|---|---|---|---|
| `UR-01-E01` | `EM-UC-01`, `EM-UC-02` | `EM-SC-004-E01`, `EM-SC-014-E01` | 已映射，未执行 |
| `UR-01-E02` | `EM-UC-01` | `EM-SC-005-E01`, `EM-SC-012-E01` | 已映射，未执行 |
| `UR-01-E03` | `EM-UC-01`, `EM-UC-02` | `EM-SC-004-E02`, `EM-SC-014-E02` | 已映射，未执行 |
| `UR-01-E04` | `EM-UC-01` | `EM-SC-003-E01`, `EM-SC-012-E02` | 已映射，未执行 |
| `UR-01-E05` | `EM-UC-01` | `EM-SC-003-E02`, `EM-SC-004-E03` | 已映射，未执行 |
| `UR-01-E06` | `EM-UC-01`, `EM-UC-02` | `EM-SC-003-E03`, `EM-SC-014-E03` | 已映射，未执行 |
| `UR-01-E07` | `EM-UC-01` | `EM-SC-005-E02` | 已映射，未执行 |
| `UR-01-E08` | `EM-UC-01` | `EM-SC-004-E04` | 已映射，未执行 |
| `UR-01-E09` | `EM-UC-04` | `EM-SC-018-E01` | 已映射，未执行 |
| `UR-02-E01` | `EM-UC-01` | `EM-SC-003-E04`, `EM-SC-004-E05` | 已映射，未执行 |
| `UR-02-E02` | `EM-UC-01` | `EM-SC-008-E01`, `EM-SC-009-E01` | 已映射，未执行 |
| `UR-02-E03` | `EM-UC-01`, `EM-UC-04` | `EM-SC-011-E01`, `EM-SC-019-E01`, `EM-SC-021-E01` | 已映射，未执行 |
| `UR-02-E04` | `EM-UC-01` | `EM-SC-008-E02`, `EM-SC-012-E03` | 已映射，未执行 |
| `UR-02-E05` | `EM-UC-01` | `EM-SC-007-E01`, `EM-SC-011-E02` | 已映射，未执行 |
| `UR-02-E06` | `EM-UC-01` | `EM-SC-009-E02` | 已映射，未执行 |
| `UR-02-E07` | `EM-UC-01` | `EM-SC-009-E03`, `EM-SC-010-E01` | 已映射，未执行 |
| `UR-02-E08` | `EM-UC-01` | `EM-SC-010-E02` | 已映射，未执行 |
| `UR-02-E09` | `EM-UC-01` | `EM-SC-008-E03`, `EM-SC-022-E01` | 已映射，未执行 |
| `UR-03-E01` | `EM-UC-01`, `EM-UC-05` | `EM-SC-012-E04`, `EM-SC-025-E01` | 已映射，未执行 |
| `UR-03-E02` | `EM-UC-01` | `EM-SC-012-E05` | 已映射，未执行 |
| `UR-03-E03` | `EM-UC-01` | `EM-SC-006-E01`, `EM-SC-012-E06` | 已映射，未执行 |
| `UR-03-E04` | `EM-UC-01` | `EM-SC-011-E03`, `EM-SC-021-E02` | 已映射，未执行 |
| `UR-03-E05` | `EM-UC-01`, `EM-UC-04` | `EM-SC-008-E04`, `EM-SC-019-E02`, `EM-SC-021-E03` | 已映射，未执行 |
| `UR-03-E06` | `EM-UC-01` | `EM-SC-006-E02`, `EM-SC-007-E02` | 已映射，未执行 |
| `UR-03-E07` | `EM-UC-01` | `EM-SC-007-E03`, `EM-SC-011-E04` | 已映射，未执行 |
| `UR-03-E08` | `EM-UC-01`, `EM-UC-04` | `EM-SC-012-E07`, `EM-SC-018-E02` | 已映射，未执行 |
| `UR-04-E01` | `EM-UC-01`, `EM-UC-02`, `EM-UC-04` | `EM-SC-013-E01`, `EM-SC-019-E03`, `EM-SC-021-E04` | 已映射，未执行 |
| `UR-04-E02` | `EM-UC-04` | `EM-SC-019-E04` | 已映射，未执行 |
| `UR-04-E03` | `EM-UC-04`, `EM-UC-01` | `EM-SC-019-E05`, `EM-SC-020-E01` | 已映射，未执行 |
| `UR-04-E04` | `EM-UC-01`, `EM-UC-05` | `EM-SC-020-E02`, `EM-SC-025-E02` | 已映射，未执行 |
| `UR-04-E05` | `EM-UC-01` | `EM-SC-020-E03` | 已映射，未执行 |
| `UR-04-E06` | `EM-UC-01` | `EM-SC-011-E05`, `EM-SC-020-E04` | 已映射，未执行 |
| `UR-04-E07` | `EM-UC-01`, `EM-UC-05` | `EM-SC-020-E05`, `EM-SC-025-E03` | 已映射，未执行 |
| `UR-04-E08` | `EM-UC-04`, `EM-UC-05` | `EM-SC-019-E06`, `EM-SC-025-E04` | 已映射，未执行 |
| `UR-05-E01` | `EM-UC-01`, `EM-UC-02` | `EM-SC-004-E06`, `EM-SC-014-E04` | 已映射，未执行 |
| `UR-05-E02` | `EM-UC-02`, `EM-UC-01` | `EM-SC-013-E02`, `EM-SC-020-E06` | 已映射，未执行 |
| `UR-05-E03` | `EM-UC-04` | `EM-SC-018-E03` | 已映射，未执行 |
| `UR-05-E04` | `EM-UC-04` | `EM-SC-018-E04` | 已映射，未执行 |
| `UR-05-E05` | `EM-UC-04` | `EM-SC-018-E05` | 已映射，未执行 |
| `UR-05-E06` | `EM-UC-04`, `EM-UC-05` | `EM-SC-018-E06`, `EM-SC-025-E05` | 已映射，未执行 |
| `UR-05-E07` | `EM-UC-02`, `EM-UC-03` | `EM-SC-013-E03`, `EM-SC-016-E01` | 已映射，未执行 |
| `UR-05-E08` | `EM-UC-03` | `EM-SC-016-E02` | 已映射，未执行 |
| `UR-05-E09` | `EM-UC-03`, `EM-UC-05` | `EM-SC-015-E01`, `EM-SC-017-E01`, `EM-SC-024-E01` | 已映射，未执行 |
| `UR-05-E10` | `EM-UC-03`, `EM-UC-01` | `EM-SC-015-E02`, `EM-SC-016-E03`, `EM-SC-020-E07` | 已映射，未执行 |
| `UR-06-E01` | `EM-UC-04`, `EM-UC-05` | `EM-SC-026-E01`, `EM-SC-028-E01`, `EM-SC-029-E01` | 已映射，未执行 |
| `UR-06-E02` | `EM-UC-04`, `EM-UC-05` | `EM-SC-025-E06`, `EM-SC-026-E02`, `EM-SC-028-E02` | 已映射，未执行 |
| `UR-06-E03` | `EM-UC-04`, `EM-UC-05` | `EM-SC-026-E03`, `EM-SC-028-E03`, `EM-SC-029-E02` | 已映射，未执行 |
| `UR-06-E04` | `EM-UC-04`, `EM-UC-05` | `EM-SC-025-E07`, `EM-SC-026-E04`, `EM-SC-028-E04` | 已映射，未执行 |
| `UR-06-E05` | `EM-UC-04`, `EM-UC-05` | `EM-SC-026-E05`, `EM-SC-028-E05`, `EM-SC-029-E03` | 已映射，未执行 |
| `UR-06-E06` | `EM-UC-04`, `EM-UC-05` | `EM-SC-025-E08`, `EM-SC-026-E06`, `EM-SC-028-E06` | 已映射，未执行 |

**静态映射总数**：50/50 条原始异常均保留场景分支；UC 数量为 5，细化场景为 31。仍须逐条核对各异常所含触发子条件、输出影响与恢复断言；真实执行状态见第十二章。

# 5. 逻辑视图

## 5.1 系统上下文、Level 1 数据流与组件职责

### 5.1.1 Level 0 上下文 DFD

EnergyManager 的边界外仅包含五类直接交互实体：调度与运行管理端、Redis（Collector／Sink 数据的实际读取端）、Configuration、Commander 和监控订阅客户端。Collector、Sink、现场设备与 DG 是上游或下游间接参与者，不作为本系统 DFD 的直接外部实体。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    E01["E01 调度与运行管理端"]
    E02["E02 Redis"]
    E03["E03 Configuration"]
    E04["E04 Commander"]
    E05["E05 监控订阅客户端"]
    EM(("P0 EnergyManager"))
    E01 -->|"控制使能、控制目标"| EM
    EM -->|"受理结果、服务状态"| E01
    E02 -->|"场站与设备数据、质量、源时标"| EM
    EM -->|"配置查询请求"| E03
    E03 -->|"完整运行配置、修订及摘要"| EM
    EM -->|"设备命令及执行结果查询"| E04
    E04 -->|"命令受理、执行状态和恢复结果"| EM
    E05 -->|"订阅范围、设备及通道"| EM
    EM -->|"逐周期记录、执行更新及缺口"| E05
```

<p class="figure-caption">图 5-1 EnergyManager Level 0 上下文数据流图</p>

### 5.1.2 Level 1 组件 DFD

下图中的 **EnergyManager 边界**为唯一系统边界；`P01～P08` 是内部逻辑处理组件，`D01～D04` 是内部运行数据存储（不是新增持久数据库）；`E01～E05` 与 Level 0 完全一致。为便于阅读，本图改为**纵向布局**；箭头只表示数据流及数据请求／响应，不表示线程、锁或调用先后顺序。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    E01["E01 调度与运行管理端"]
    E03["E03 Configuration"]
    E02["E02 Redis"]
    E04["E04 Commander"]
    E05["E05 监控订阅客户端"]

    subgraph EM["EnergyManager（系统内部）"]
        direction TD
        P01["P01 ControlInputManager"]
        P02["P02 RuntimeConfigManager"]
        P03["P03 DeviceStateUpdater"]
        P04["P04 ControlTargetCalculator"]
        P05["P05 CycleSnapshotBuilder"]
        P06["P06 PowerAllocator"]
        P07["P07 CommandDispatcher"]
        P08["P08 ControlDataPublisher"]
        D01[("D01 ActiveConfig")]
        D02[("D02 DeviceStateStore")]
        D03[("D03 ControllerState")]
        D04[("D04 DispatchJournal")]

        P02 -->|"生效配置"| D01
        D01 -->|"模式及权限配置"| P01
        D01 -->|"模式参数"| P04
        D01 -->|"设备映射与有效性规则"| P03
        D01 -->|"配置版本与设备清单"| P05
        D01 -->|"分配策略"| P06
        D01 -->|"指令点映射与授权"| P07

        P01 -->|"有效控制目标和使能"| P04
        P01 -->|"目标及使能状态"| P05
        P03 -->|"新设备状态版本"| D02
        D02 -->|"一致设备状态"| P05
        D03 -->|"控制器历史状态"| P04
        P04 -->|"控制器状态更新"| D03
        P04 -->|"场站控制目标及中间量"| P05
        P05 -->|"不可变周期输入快照"| P06
        P06 -->|"逐台 P/Q 设定值及残差"| P07
        P07 -->|"请求与执行状态"| D04
        D04 -->|"指令状态关联"| P07
        P04 -->|"目标计算记录"| P08
        P05 -->|"周期输入记录"| P08
        P06 -->|"分配结果"| P08
        P07 -->|"命令执行更新"| P08
    end

    E01 -->|"控制使能与目标"| P01
    P01 -->|"受理结果"| E01
    P02 -->|"运行配置查询"| E03
    E03 -->|"配置、revision、hash"| P02
    E02 -->|"设备测量、质量、时标"| P03
    P07 -->|"提交命令、查询结果及恢复"| E04
    E04 -->|"受理和最终执行状态"| P07
    E05 -->|"订阅条件"| P08
    P08 -->|"周期记录、执行更新、Gap"| E05
    P02 -->|"实际生效状态"| E01
```

<p class="figure-caption">图 5-2 EnergyManager Level 1 逻辑组件数据流图</p>

<p class="table-caption">表 5-1 内部逻辑组件职责及对应关系</p>

| 编号 | 内部组件 | 主要职责 | 对应需求 |
|---|---|---|---|
| `P01` | `ControlInputManager` | 校验、接收控制目标与遥控使能；管理目标有效期、来源与受理反馈 | UR-01、UR-05 |
| `P02` | `RuntimeConfigManager` | 获取、校验、原子应用完整配置；管理实际生效版本；配置不可达时等待重试 | UR-06 |
| `P03` | `DeviceStateUpdater` | 读取 Redis、执行质量和时效判断、发布设备能力及状态快照 | UR-03 |
| `P04` | `ControlTargetCalculator` | 分模式计算场站有功／无功目标并维护控制器历史状态 | UR-01 |
| `P05` | `CycleSnapshotBuilder` | 统一采纳配置、目标和设备状态，形成不可变控制周期输入 | UR-01～UR-03 |
| `P06` | `PowerAllocator` | 在共同可行域内产生逐设备设定值、残差和计算中间量 | UR-02 |
| `P07` | `CommandDispatcher` | 提交前校验、按设备仲裁 P/Q、调用 Commander、关联执行结果与恢复证据 | UR-04 |
| `P08` | `ControlDataPublisher` | 订阅过滤、逐轮记录、异步执行更新及有界背压缺口通知 | UR-05 |

`D01` 为唯一已生效内存配置，`D02` 为最新状态版本，`D03` 为模式控制器状态，`D04` 为内存指令关联记录。它们的所有者和读写路径已在图 5-2 中标明；其中 `D04` 不代替 Commander 的持久执行权威。具体字段和周期快照的一致性约束分别由第 9、10 章定义。

## 5.2 关键状态机

服务内部状态区分**等待配置**与**等待必要运行依赖**。两者均不表示业务就绪，也不允许下发指令；依赖恢复后自动重试，不使用 `DEGRADED` 内部状态。配置语义错误与可重试的 Configuration 不可达不同：前者明确失败，不无限重试非法配置。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> STARTING
    STARTING --> WAIT_CONFIG: Configuration 不可达/无配置响应
    WAIT_CONFIG --> WAIT_CONFIG: 按退避周期重试
    WAIT_CONFIG --> STARTING: 取得完整配置
    STARTING --> WAIT_DEPENDENCIES: 配置有效、必要依赖未就绪
    WAIT_DEPENDENCIES --> WAIT_DEPENDENCIES: 重试连接与健康检查
    WAIT_DEPENDENCIES --> READY: 必要依赖就绪且控制恢复校验完成
    STARTING --> READY: 配置有效、依赖就绪且恢复校验完成
    READY --> WAIT_DEPENDENCIES: 必要依赖中断
    READY --> DISABLED: 服务运行使能被禁用
    DISABLED --> READY: 重新使能且就绪条件成立
    DISABLED --> WAIT_DEPENDENCIES: 重新使能但依赖未就绪
    STARTING --> FAILED: 配置非法/不可恢复初始化错误
    WAIT_CONFIG --> FAILED: 明确不可恢复配置错误
    WAIT_DEPENDENCIES --> FAILED: 不可恢复资源错误
    READY --> FAILED: 不可恢复内部错误
    STARTING --> STOPPING: 停止请求
    WAIT_CONFIG --> STOPPING: 停止请求
    WAIT_DEPENDENCIES --> STOPPING: 停止请求
    READY --> STOPPING: 停止请求
    DISABLED --> STOPPING: 停止请求
    FAILED --> STOPPING: 停止请求
    STOPPING --> [*]: 在途 I/O 已安全结束或隔离
```

<p class="figure-caption">图 5-3 EnergyManager 内部运行状态机</p>

<p class="table-caption">表 5-2 内部状态、控制权限与 Common 状态映射</p>

| 内部状态 | 允许控制下发 | `CommonService.GetServiceStatus` 的 `runtime_state` | 条件与处理 |
|---|---|---|---|
| `STARTING` | 否 | `RUNTIME_STARTING` | 进程初始化、类型化配置与资源校验 |
| `WAIT_CONFIG` | 否 | `RUNTIME_STARTING` | Configuration 请求失败或暂不可用；有界单次请求、退避重试，可响应停止 |
| `WAIT_DEPENDENCIES` | 否 | `RUNTIME_STARTING` | 必需运行依赖不可用；可重试且不伪报就绪；运行期间转入时暴露真实依赖健康 |
| `READY` | 满足模式、设备状态、授权和物理约束后才允许 | `RUNTIME_READY` | 已配置、依赖可用且控制恢复校验完成 |
| `DISABLED` | 否 | `RUNTIME_DISABLED` | 禁止新增控制，仍允许通用查询及有效订阅 |
| `FAILED` | 否 | `RUNTIME_FAILED` | 明确不可恢复错误，记录错误类与原因 |
| `STOPPING` | 否 | `RUNTIME_STOPPING` | 禁止新控制，跟踪在途 I/O 并安全释放资源 |

**恢复边界：**从依赖故障恢复为 `READY` 前，设备数据必须重新满足质量与时效要求；Commander 重连须恢复控制安全状态。等待重试不要求无限等待单次 I/O，重试间隔与退出条件按第 6、11 章规定。`GetServiceStatus.health` 和 `dependencies` 报告实际观测，不以 `RUNTIME_STARTING` 掩盖故障事实。全局服务使能与业务模式／设备使能互不混淆。

## 5.3 错误类与适用边界

错误类在 Domain／Application 层具有稳定名称；基础设施异常由 Adapter 映射后抛出或转换为显式结果，**不得将异常名直接作为 gRPC 状态码**。外部错误码和响应格式统一由第 9 章规定。

<p class="table-caption">表 5-3 EnergyManager 错误类及用途</p>

| 错误类名 | 含义 | 主要用途 |
|---|---|---|
| `ControlInputValidationError` | 控制目标、通道、单位、时间或标识不合法 | `P01` 拒绝不合法遥调/遥控输入，保持既有有效目标 |
| `ControlPermissionError` | 来源、模式或设备控制授权不满足 | `P01`／`P07` 控制准入及提交前权限核验 |
| `DeviceStateInvalidError` | 设备状态缺失、质量不可信或源时标无效 | `P03` 生成不可参与理由；禁止把缺失当作零或 GOOD |
| `CapabilityInfeasibleError` | 设备 P/Q 共同可行域为空或与当前约束冲突 | `P03`／`P06` 剔除不安全设备并保留原因 |
| `AllocationInfeasibleError` | 分配问题无可行解或必要策略输入无效 | `P06` 输出失败／可行残差，不构造越限设定值 |
| `CommanderUnavailableError` | Commander 连接或 RPC 服务不可用 | `P07` 保护下发路径，记录可重试依赖故障 |
| `CommandResultUnknownError` | 指令在可能已提交后无法判明最终执行状态 | `P07` 保留请求关联并查询原 ID，不盲重试形成新指令 |
| `ConfigurationUnavailableError` | Configuration 不可达或临时无响应 | `P02` 进入 `WAIT_CONFIG`，退避重试而不误报已生效配置 |
| `ConfigurationValidationError` | 配置字段、引用或联合约束不合法 | `P02` 拒绝候选配置；冷启动进入 `FAILED`，热更保持旧版 |
| `ConfigurationApplyError` | 新配置资源准备或原子切换失败 | `P02` 保留生效版本与资源，记录失败结果 |
| `SubscriptionOverflowError` | 订阅者队列超过有界容量 | `P08` 产生 Gap/按契约终止订阅，不阻塞控制周期 |

对于设备不参与、目标能力不足和 Commander 的 `UNKNOWN`，优先输出**可追踪业务结果**；仅在该处理路径不能正常形成结果时抛出异常，避免把预期边界事件当作系统故障。

# 6. 进程视图

## 6.1 进程、线程及协程结构

EnergyManager **一个服务进程**；生产业务由主线程中的 `asyncio` 事件循环调度，耗时控制律／优化求解仅在需要时送入进程内有界计算线程池，不为每个组件各起一个进程或线程。下图中 `P01～P08` 与图 5-2 的内部组件编号严格一致；外部服务为独立进程，非本模块线程。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    subgraph PROC["进程 EM-01：EnergyManager 服务进程"]
        direction TB
        subgraph MAIN["线程 T01：EnergyManager Runtime / asyncio Event Loop（bootstrap.py）"]
            direction TB
            C01["协程 C01：RuntimeConfigManager P02
初始化、Reload、依赖健康重试"]
            C02["协程 C02：DeviceStateUpdater P03
Redis 采样缓存、状态固定时槽"]
            C03["协程 C03：ControlInputManager P01
gRPC 遥控遥调、输入仲裁"]
            C04["协程 C04：P 通道调度
ControlTargetCalculator P04 + CycleSnapshotBuilder P05 + PowerAllocator P06"]
            C05["协程 C05：Q 通道调度
ControlTargetCalculator P04 + CycleSnapshotBuilder P05 + PowerAllocator P06"]
            C06["协程 C06：CommandDispatcher P07
发送时槽、仲裁、结果查询"]
            C07["协程 C07：ControlDataPublisher P08
有界订阅、Gap 发布"]
        end
        subgraph WORK["线程池 T02+：Power Computation 有界工作线程（P04/P06，按需）"]
            direction TB
            W01["计算工作：ControlTargetCalculator P04
PowerAllocator P06；只处理不可变快照"]
        end
        C04 -->|"提交纯计算"| W01
        C05 -->|"提交纯计算"| W01
    end
    EXT1["外部进程：Configuration Service"]
    EXT2["外部进程：Redis"]
    EXT3["外部进程：Commander Service"]
    EXT4["外部进程：调度端 / 监控客户端"]
    C01 <-->|"gRPC"| EXT1
    C02 <-->|"Redis I/O"| EXT2
    C06 <-->|"gRPC"| EXT3
    EXT4 <-->|"gRPC"| C03
    C07 -->|"gRPC 流"| EXT4
```

<p class="figure-caption">图 6-1 EnergyManager 进程、线程、协程及逻辑组件部署关系</p>

**运行规则：**C04/C05 分别拥有有功／无功周期槽和控制器状态；C02 独占状态缓存发布，C01 独占生效配置原子指针，C06 独占提交账本及 Commander 请求协调。异步 gRPC 可由框架建立请求协程，图中的 C03/C07 为逻辑协程组，不要求每个客户端只用一个协程。计算工作不得直接访问 Redis、Commander、可变配置或执行控制副作用；线程池有界且拥塞时跳过过期周期，不无限排队。安全禁用通过 C06 的原子提交许可即时生效，独立于固定周期调度。

## 6.2 生命周期与安全切换

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant P as 进程入口
    participant C as Configuration
    participant R as Runtime
    participant D as Redis/Commander
    P->>C: 获取完整运行配置
    C-->>P: 配置、revision、hash
    P->>R: 类型、关联与设备控制点校验
    R->>D: 初始化必要资源并探测健康
    alt 必要资源可用
        R-->>P: READY
    else 配置无效或必需资源失败
        R-->>P: WAIT_CONFIG / WAIT_DEPENDENCIES / FAILED（按条件）
    end
    Note over R: 关闭前禁止新控制提交
    R->>D: 完成/安全隔离在途活动
    R->>R: 释放连接、队列及后台任务
```

<p class="figure-caption">图 6-2 初始化、就绪及关闭时序</p>

Reload 只在完整配置可校验且准备的新资源安全时生效。Config 的提交、EnergyManager 的生效版本、Commander 执行结果和设备反馈分别记录；同 `config_hash` 不重建资源。控制器积分状态等只在数学语义兼容时迁移，否则清空并进入明确的安全重启状态。

## 6.3 并发时序、同步与资源预算

### 6.3.1 固定时槽调度与状态更新、P/Q 计算并发

固定周期不是 `await sleep(period)` 接在业务执行之后。各周期任务采用进程内单调时钟基准 `anchor` 和各自配置周期（`t_state`、`t_p_ctrl`、`t_q_ctrl`、`t_p`、`t_q`、`t_send`）计算**绝对到期时刻**。第 `slot_index` 个时槽的计划开始时刻为 `anchor + slot_index * period`；`slot_index` 是内部调度整数键，跨重启不复用 `runtime_instance_id`。只有第一次到期且该任务空闲时可认领该槽；已认领槽不再因事件、重试或通知重复执行。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant T as 固定时基调度器
    participant R as C02 状态更新 P03
    participant P as C04 有功 P04/P05/P06
    participant Q as C05 无功 P04/P05/P06
    participant D as C06 提交 P07
    T->>R: state_slot=n（到期一次）
    R->>R: 采纳最新有效源样本并发布状态版本
    par P 通道到期
        T->>P: p_slot=n（到期一次）
        P->>P: 固定目标/状态/配置快照计算
    and Q 通道到期
        T->>Q: q_slot=m（到期一次）
        Q->>Q: 固定目标/状态/配置快照计算
    end
    P-->>D: 最新 P 候选与周期/时限
    Q-->>D: 最新 Q 候选与周期/时限
    T->>D: send_slot=k（到期一次）
    D->>D: 复核时效、版本、授权、联合可行域
    alt 截止前且仍有合法候选
        D->>D: 仅一次批量提交决策
    else 已失效或在途冲突
        D->>D: 拒绝并记录处置原因
    end
    Note over T,D: 前一任务未结束时跳过逾期槽，不补跑、不并发重入
```

<p class="figure-caption">图 6-3 固定时槽下有功、无功计算及状态更新并发</p>

<p class="table-caption">表 6-1 固定时槽及超期处理规则</p>

| 调度任务 | 周期配置 | 单槽执行上限 | 超期／新事件处理 |
|---|---|---|---|
| 状态更新 P03 | `t_state` | 一次完整状态发布 | 新采样进入缓存；若正在发布，跳过逾期槽，下一有效槽使用最新采样 |
| 控制目标 P04 | `t_p_ctrl`／`t_q_ctrl` | 每模式、通道一次 | 控制事件只更新最新输入，不重入同槽；积分仅随实际有效样本推进 |
| 功率分配 P05/P06 | `t_p`／`t_q` | 每通道一次 | 目标或状态变更合并至下一槽；旧候选被新版本取代 |
| 指令提交 P07 | `t_send` | 一次批量提交决策 | 截止已过的候选丢弃；不补发错过的提交槽 |
| 执行结果查询 P07 | `t_query` | 每请求查询不并发重叠 | 使用原请求身份查询，不构造新控制提交 |

**判定细则：**业务执行结束后只计算下一绝对到期槽，不从结束时刻加固定间隔；执行时长超过多个周期时一次跳过所有已过期槽并累计 `missed_slots`，后续只处理最新有效数据。周期完成晚于计划截止记录 `deadline_missed`；不允许通过延长周期声明准时。所有物理时间戳（源时标、指令截止）保持 UTC／设备时间语义，单调时钟仅用于本进程相对调度，不混用两种时间基准。

### 6.3.2 配置更新与固定时槽、在途周期竞争

`ReloadConfig` 属于配置事务，不产生额外控制时槽。C01 校验候选与准备资源后，**只在安全的周期边界**原子发布 `ActiveConfig`；每个 C04/C05 时槽认领时锁定完整配置版本及输入快照。配置在周期中途变更不会重算同槽或把旧周期放进下一槽补跑；新配置从下一被认领的槽生效。运行权限收紧和映射失效作为安全门禁立即使 C06 拒绝受影响旧候选，不得为了等待下一槽而继续提交。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant M as 管理端
    participant C as C01 配置协调 P02
    participant T as 固定时槽调度器
    participant P as C04/C05 周期 P04/P05/P06
    participant D as C06 指令仲裁 P07
    M->>C: ReloadConfig
    C->>C: 校验候选配置/准备资源
    T->>P: 认领旧版本 slot=n
    P->>P: 固定完整旧配置/目标/状态快照
    C->>C: 安全周期边界原子应用新配置
    C-->>D: 新版本和收紧后的提交许可立即可见
    P-->>D: 旧 slot=n 计算候选
    D->>D: 校验新版本映射/权限/能力及有效期
    alt 旧候选不再安全或过期
        D-->>P: SUPERSEDED/EXPIRED，保留原槽与版本记录
    else 旧候选仍被证明安全
        D->>D: 下一有效发送时槽决定是否提交
    end
    T->>P: 新代际认领新版 slot=0 或后续有效槽
    P->>P: 仅以新配置构造新快照
    Note over T,P: 原 slot 不重入，过期 slot 不补算
```

<p class="figure-caption">图 6-4 固定时槽与 Reload 在途版本仲裁</p>

实现应使用单个配置引用的原子替换，不以分散可变对象更新造成跨版本混读。配置切换引起周期变更时，按新 `anchor`／新周期创建调度代际；旧代际停止认领，尚在途旧候选仍按提交前安全判据复核，不允许新旧代际共同执行同一时槽。调度器可重建代际，但不可将配置变更等价成重复执行一次旧业务周期。

### 6.3.3 有功／无功计算与下游结果并发

提交者 C06 从每设备／通道最新候选读取，不从各计算协程的完成回调直接写入 Commander。每个发送槽只能形成一次批量决策，提交前以当前状态和独立有效期检验；查询与已受理请求的原 ID 幂等恢复作为独立后台操作，不消耗新控制槽。已失效候选只记录本周期处置，不进入实际网络发送。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant A as PowerAllocator
    participant D as CommandDispatcher
    participant C as Commander
    participant O as ControlDataPublisher
    A->>D: 本周期逐机设定值
    D->>C: SubmitCommands(request_id)
    C-->>D: 受理与 command_id
    D->>O: 原周期受理更新
    par 下一控制周期
        A->>A: 根据新快照继续计算
    and 异步查询
        D->>C: GetRequestResult(request_id)
        C-->>D: 执行状态与 io_settled
        D->>O: 原周期结果更新
    end
    Note over D,O: 不以受理替代物理反馈；UNKNOWN 保留关联
```

<p class="figure-caption">图 6-5 控制计算与异步指令执行并发</p>

### 6.3.4 慢订阅客户端与背压隔离

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant C as 控制任务
    participant B as Publisher
    participant Q as 有界订阅队列
    participant U as 慢客户端
    C->>B: 周期完整记录
    B->>Q: 非阻塞发布
    alt 队列有容量
        Q-->>U: 完整记录
    else 队列溢出
        Q->>Q: 丢弃旧观测记录并累计缺口
        Q-->>U: Gap + 后续有效记录
    end
    B-->>C: 立即返回
```

<p class="figure-caption">图 6-6 慢订阅与控制任务隔离</p>

### 6.3.5 资源、竞争与不变量矩阵

<p class="table-caption">表 6-2 并发竞争与不可突破的规则</p>

| 竞争对象 | 同步原则 | 不变量 | 对应场景 |
|---|---|---|---|
| 测量更新与计算 | 固定时槽读取不可变快照，先写新版本再发布 | 单槽最多更新一次；不混合状态版本 | EM-SC-012/030 |
| P/Q 独立计算 | 共享设备能力版本；提交前复核联合约束 | 逐机 P/Q 始终属于可信共同可行域 | EM-SC-011 |
| Reload 与在途指令 | 新版安全周期边界原子切换，旧指令提交前重新核验 | 不重入旧槽，不跨版本越权提交 | EM-SC-018/019 |
| Commander 结果与新周期 | 原请求 ID 与周期 ID 关联 | 迟到结果不改写新周期事实 | EM-SC-020/028 |
| 订阅消费者与计算 | 每客户端有界缓冲和缺口报告 | 观测背压不阻塞控制 | EM-SC-017/031 |

### 6.3.6 P/Q 提交串行化与冲突仲裁

同一设备存在两个独立的计算通道，但**不得允许两条执行路径在未经统一校验的情况下分别提交相互冲突的 P/Q 指令**。采用每设备单一提交仲裁点，不增加第二套控制权或持久配置权威。

<p class="table-caption">表 6-3 提交仲裁决策表</p>

| 条件 | 提交决策 | 结果记录 |
|---|---|---|
| 仅 P 更新、Q 上次受理值仍有效 | 用本次 P 与当前可信 Q 占用共同可行域校验，合格才提交 P | 记录用于复核的 Q 值、来源及有效期 |
| 仅 Q 更新、P 上次受理值仍有效 | 对称处理；校验本次 Q 与可信 P 占用 | 记录 P 值、来源及有效期 |
| P/Q 同时更新 | 在同一个设备提交仲裁临界区计算联合候选；必要时同批提交 | 保留两个原始周期 ID 与统一提交修订 |
| 另一通道状态过期或未知 | 不得假设为零或使用未经验证的陈旧设定；按 §10.3 可行性和设备级安全策略拒绝受影响提交 | `FAILED_PRECONDITION` 与具体设备/通道 |
| 配置、权限、点映射或能力改变 | 从当前生效版本重新校验；不能安全证明旧输出仍有效则作废旧输出 | `SUPERSEDED`、原因及新配置摘要 |
| 同设备仍存在结果未知、且可能与新命令冲突的在途请求 | 不重发冲突新命令；查询原请求或经 Commander 的正式隔离/恢复后继续 | `UNKNOWN` 关联原请求 ID |

**原子性边界：**EnergyManager 的仲裁只能保证本模块提交顺序和安全校验，不能凭一次 gRPC 批量提交声称设备 P/Q 物理原子执行。若现场协议不能提供设备级联合写入，则必须按 Commander 已定义的逐指令执行语义记录分项结果；结果未知时不得推定另一通道仍安全。

**调度规则：**同一通道的周期计算按时间单调串行更新其状态；迟到周期只作为可观测记录，不得覆盖最新可提交结果。处理目标变化、控制权丧失、设备能力骤降优先于下一普通周期；计算队列不允许无限积压，过时待计算任务应合并为最新有效输入，且保留被跳过周期计数。

## 6.4 取消、超时与恢复

<p class="table-caption">表 6-4 失效及资源处理</p>

| 情形 | 处理边界 | 恢复/观测 |
|---|---|---|
| Redis 断联 | 旧值仍按其源时标逐点过期，禁止延长有效期 | 新有效状态恢复后重算，记检测和恢复时刻 |
| Commander 超时 | 标记状态未知，查询原 `request_id`；不凭超时推断 I/O 结束 | `io_settled` 为准独立清理资源 |
| 配置准备失败 | 保留生效配置和旧资源，拒绝新生效 | 返回 FAILED及原有效 hash |
| 需要重启的端口变更 | 不隐式关闭重启容器 | 返回 RESTART_REQUIRED，人工按运维流程执行 |
| 订阅中断 | 释放该客户端连接/缓冲，不中断控制 | 允许重新订阅，不承诺历史补发 |
| 正常停机 | 先禁止新命令，跟踪在途 I/O 再释放资源 | 记录剩余 UNKNOWN 与安全隔离依据 |

### 6.4.1 进程重启与未知指令的控制恢复

<p class="table-caption">表 6-5 重启恢复判据</p>

| 阶段 | 必须执行的检查 | 不满足时的动作 |
|---|---|---|
| 进程启动 | 新建 `runtime_instance_id`，所有运行遥控使能初始化为关闭，重新读取 Configuration 完整配置 | 无配置、配置无效或依赖不就绪时禁止控制 |
| 设备纳入控制 | 对每台可能存在旧指令的目标设备，通过 Commander 正式恢复/控制权接口核实 Fencing、当前授权及在途 I/O 的安全状态 | 未得到可信控制恢复证据前，设备对应通道保持不可控，不发新命令 |
| 控制周期恢复 | 取得新的有效设备状态与 Commander 控制点修订，创建新的 `cycle_id` 和状态版本 | 不继承旧进程积分状态、事件基准、数据时标、旧控制使能和待提交候选 |
| 旧请求追溯 | 对仍保有 `request_id` 的历史请求只通过 Commander 的权威结果查询确定状态 | UNKNOWN 不解释为失败或完成，也不以新 request_id 盲重试 |
| 重新授权 | 通过独立有效的运行遥控或明确批准的启动控制许可恢复输出 | 无授权时仅提供监控、Common 查询和状态订阅 |

EnergyManager 不通过保存第二份配置或自行猜测失联的命令执行状态实现恢复。Commander 对旧执行的安全隔离及 Fencing 是新设备命令提交的先决条件；仅靠新进程已经 READY、Redis 已恢复或 `GetRequestResult` 超时都不足以放行。

# 7. 开发视图

## 7.1 Port–Adapter 目标目录

```text
src/energy_manager/
├── domain/
│   ├── entities/             # 设备状态与控制周期身份
│   ├── value_objects/        # 功率范围、能力域、快照与计算值
│   ├── services/             # 控制目标和分配的纯算法
│   └── exceptions.py         # 业务不可行和数据质量异常
├── application/
│   ├── use_cases/            # 遥控、遥调、周期计算及命令提交
│   ├── services/             # 周期、状态、执行结果及生效协调
│   ├── ports/                # 状态读取、配置获取、命令、订阅输出
│   └── dto/                  # 用例输入与结果
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/          # gRPC 及外部触发
│   │   └── outbound/         # Redis、Configuration、Commander
│   └── config/               # 类型化运行配置校验
├── bootstrap.py
└── main.py
```

<p class="table-caption">表 7-1 软件分层与依赖规则</p>

| 层次 | 职责 | 禁止依赖 |
|---|---|---|
| Domain | P/Q 可行域、设备能力、分配和控制器数学规则 | Redis、gRPC、Protobuf、Configuration Client |
| Application | UR 对应用例、业务协调、周期快照、执行结果关联 | 第三方驱动和服务端存储细节 |
| Infrastructure | gRPC 实现、Redis/Commander/Configuration 客户端、配置解析 | 反向改变 Domain 不变量 |
| Bootstrap | 容器进程、资源注入和生命周期装配 | 业务计算与隐含控制决策 |

## 7.2 组件到实现边界

<p class="table-caption">表 7-2 逻辑组件、应用用例与接口适配对应</p>

| 第五章组件 | 应用职责 | Port / Adapter | 测试归属 |
|---|---|---|---|
| `ControlInputManager` | 输入仲裁与使能更新 | 入站 `EnergyManagerGrpcAdapter`、可选 Redis 目标订阅 | EM-UC-01/04 |
| `DeviceStateUpdater` | 质量及能力快照构造 | `DeviceStateInputPort` / `RedisStateAdapter` | EM-UC-01/03 |
| `ControlTargetCalculator` | 控制律及事件生命周期 | 纯 Domain service；无外部 I/O | EM-UC-01 |
| `CycleSnapshotBuilder` | 周期一致视图 | `ActiveConfigPort` 与状态版本存储 | EM-UC-01/06 |
| `PowerAllocator` | 可行域分配及残差 | 纯 Domain service；策略实例按需注入 | EM-UC-01 |
| `CommandDispatcher` | 校验、提交、查询及关联 | `CommanderPort` / `CommanderGrpcAdapter` | EM-UC-01 |
| `ControlDataPublisher` | 逐轮快照及异步执行事件 | `ControlStreamPort` / `GrpcStreamAdapter` | EM-UC-03 |

## 7.3 静态依赖方向与 Contracts

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    GRPC["gRPC / Redis adapters"] --> APP["Application / Use Cases"]
    APP --> DOM["Domain"]
    APP --> PORT["Application-owned Ports"]
    OUT["Commander / Configuration adapters"] -.->|实现| PORT
    BOOT["bootstrap"] -.->|装配| GRPC
    BOOT -.->|装配| OUT
    CONTRACT["src/contracts/*.proto 与生成代码"] --> GRPC
    CONTRACT --> OUT
```

<p class="figure-caption">图 7-1 模块静态依赖与契约边界</p>

正式 `.proto` 与生成代码只归 `src/contracts/`；`energy_manager.proto` 引入 `contracts/common.proto`。各业务适配器完成 Protobuf DTO 与 Application DTO 的转换；Domain 不导入 `src/contracts`。公共 RPC 返回值只实现 Common 契约，不复制定义。

### 7.3.1 端口输入输出与异常归属

<p class="table-caption">表 7-3 应用端口与实现契约</p>

| Port | 请求数据 | 返回数据 | 异常及副作用界限 |
|---|---|---|---|
| `RuntimeConfigurationPort` | `service_id` | 类型化配置、revision、hash | 读取一致快照，不持久化本模块配置；失败不更改 ActiveConfig |
| `DeviceStateInputPort` | 场站、设备/业务点集合、读取界限 | 含源时标、质量和缺失状态的点快照 | Redis 不可达不能合成 GOOD 数据；读取无业务写入 |
| `CommanderPort` | `request_id`、设备、控制点、目标、预期修订 | 受理状态、命令 ID；按原请求获取最终状态 | 只封装正式 `SubmitCommands`/`GetRequestResult`；UNKNOWN 不重试为新请求 |
| `ControlStreamPort` | 流订阅过滤条件、不可变周期/执行事件 | 发送或可检索的 Gap 状态 | 每订阅者有界缓存；慢订阅方不能阻塞控制任务 |

输入适配器校验 gRPC/Redis 载荷并映射 DTO；Application 负责身份、权限、幂等与调度；Domain 只计算有效性、能力和分配。端口异常统一映射为应用层确定的错误分类，不直接将驱动异常字符串作为外部协议错误码。

## 7.4 模块文件命名及裁剪

文件按业务职责命名，如 `control_target.py`、`power_allocation.py`、`device_state.py`、`command_dispatch.py`；不得创建 `current_*`、`*_v2.py`、弃用接口兼容层或没有消费者的抽象文件。上面的子目录是责任分配示例，不要求为未使用机制创建空目录。测试依总体设计统一位于 `tests/energy_manager/`，不是 `src/energy_manager/t/`。

# 8. 物理视图（部署视图）

## 8.1 部署拓扑及网络依赖

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    subgraph P["wind-hub 业务网络"]
        EM["EnergyManager 服务容器"]
        CONF["Configuration 容器"]
        CMD["Commander 容器"]
        RE["Redis 服务"]
        CL["控制/监控客户端"]
        EM -->|"gRPC 读取配置"| CONF
        EM -->|"gRPC 提交与查询"| CMD
        EM -->|"读取状态"| RE
        CL -->|"gRPC 遥控/遥调/订阅"| EM
    end
    COL["Collector → Sink"] --> RE
    CMD --> GW["G2 或实际工业控制驱动"]
    GW --> DEV["DG 仿真或实际设备"]
```

<p class="figure-caption">图 8-1 EnergyManager 运行部署与外部依赖</p>

<p class="table-caption">表 8-1 部署对象及连接责任</p>

| 对象 | 连接用途 | 故障影响 | 配置来源 |
|---|---|---|---|
| EnergyManager | Common 和专用 gRPC 服务入口 | 目标/分配/下发全部停止 | Service RuntimeConfig |
| Configuration | 启动/显式 Reload 获取完整配置 | 冷启动阻断；已生效进程保留原配置 | Bootstrap `configuration_endpoint` |
| Redis | 设备和场站状态/外部目标读取 | 逐点过期，相关控制进入降级 | Service `redis_endpoint`、业务点映射 |
| Commander | 控制提交、执行结果查询 | 禁止伪报执行结果；保留 UNKNOWN | Service `commander_endpoint` |
| 监控客户端 | 查询、遥控、遥调、逐轮订阅 | 单客户端背压隔离 | 服务监听地址和端口 |

## 8.2 网络、资源及故障域

EnergyManager 不直接接触工业现场网，不实现 ADS/Modbus/IEC104 设备写入；控制指令只通过 Commander。数据面经过 Collector→Sink→Redis，配置面经过 Configuration，指令面经过 Commander；订阅客户端故障只影响该订阅连接。部署不持久化第二份配置或本地候选配置数据库。

<p class="table-caption">表 8-2 进程资源与故障隔离</p>

| 资源/故障域 | 限制及处理 | 验收依据 |
|---|---|---|
| 控制计算 | 有功和无功各自独立调度，避免阻塞调用进入计算关键路径 | EM-SC-002/011/024 |
| Redis 连接 | 断链标识不可用，状态不越过有效期 | EM-SC-012/025 |
| Commander 通道 | 单批量、查询频率和在途容量有界 | EM-SC-020/021/025 |
| gRPC 订阅 | 每订阅者缓冲有界，溢出后报告 Gap | EM-SC-017/031 |
| 进程终止 | 先停止新提交，安全终结或隔离未结束 I/O | EM-SC-028/029 |

# 9. 对外接口与通信契约

## 9.1 接口与契约归属

| 接口类别 | 契约归属 | 本模块设计内容 |
|---|---|---|
| 公共 RPC | 《Common 接口设计》统一定义 | 各 RPC 的具体数据来源、实际状态和诊断结果 |
| EnergyManager 专用 RPC | `EnergyManagerService` | 请求/响应结构、字段类型、单位、时序、错误、副作用 |
| 下游依赖 | Configuration、Commander 等正式接口契约 | 调用时机、数据转换、业务结果关联与失败处理 |

公共接口和专用接口在统一 Contracts 仓库规范下生成代码；业务模块不得复制公共消息类型与字段号。具体接口字段在本章唯一规范定义。第三章表达需求和行为约束，不重复消息细节。

## 9.2 服务管理及专用接口契约

**（1）对外 gRPC 服务。** 本模块实现 `CommonService` 的通用能力和 `EnergyManagerService` 的三个业务 RPC。通用接口的消息定义、字段号、统一错误与版本语义以《Common 接口设计》及 `src/contracts/common.proto` 为准；本模块只规定响应内容及数据来源。

<p class="table-caption">表 9-1 EnergyManager CommonService 实现内容</p>

| Common RPC | 本模块具体返回内容 | 实现依据 |
|---|---|---|
| `GetServiceInfo` | EnergyManager 服务标识、运行角色、软件/契约版本、启动时间、运行实例 ID | 进程身份；运行实例在同一进程中稳定 |
| `GetServiceStatus` | 控制任务 READY/DISABLED 及等待配置／依赖、失败状态；Redis、Configuration、Commander 的实际健康；当前生效配置摘要 | 真实运行状态；依赖失败不得伪报 READY |
| `GetCapabilities` | `EnergyManagerService` 实际支持的三个 RPC、AGC/AVC/INR/PFR/PVR 功能及适用能力 | 以实际注册的接口和启用能力为准 |
| `GetMetrics` | 控制周期、计算时延、设备可控数量、指令受理/执行统计及订阅积压 | 依本模块指标定义的名称、单位、窗口和缺值规则 |
| `GetEvents` | 控制模式、状态质量、设备控制权、Commander 指令、配置生效及订阅异常事件 | 按本模块事件规范形成可检索记录 |
| `Diagnose` | Redis 数据可达性、Configuration 配置状态、Commander 通信以及内部控制任务的分阶段诊断 | 有界执行，诊断不得产生控制写入 |
| `GetConfig` | 本模块当前生效的 `EnergyManagerRuntimeConfig` 与相应生效摘要 | 引用完整类型化配置，不返回候选或秘密 |
| `ReloadConfig` | 本模块对新配置的校验、准备和安全生效结果 | 不更新 Configuration 数据库；失败保持原有效配置 |

业务专用 RPC 为 `SetControlEnabled`、`SetControlTarget`（Unary）和 `SubscribeControlData`（Server Streaming）。不另设目标查询、分配结果查询或任意测点写入接口；完整控制过程由订阅返回。接口源码位于 `src/contracts/energy_manager.proto`，应使用 `import "contracts/common.proto";` 复用公共消息；所有 Protobuf 生成代码统一置于 `src/contracts/`。

**（2）专用接口的输入输出。** 三项专用 RPC 不再通过其他查询类业务 RPC 分拆；异步执行结果通过控制过程订阅关联。

<p class="table-caption">表 9-2 EnergyManagerService 接口功能及输入输出</p>

| RPC | Input | Response | 业务副作用及错误语义 |
|---|---|---|---|
| `SetControlEnabled` | `request_id`；`scope`（整体／模式／单机）；适用的 `control_mode` 或 `device_id`、`channel`；`enabled` | `request_id`、`accepted`、`effective_enabled`、`error_code`、`message`、`processed_at` | 修改 D3 运行使能，不改 D1 或 PLC；未授权、未知设备、非法通道或超出配置许可拒绝；在途 Commander 命令仍查询终局 |
| `SetControlTarget` | `request_id`、`control_mode`、目标类型 `oneof`（表 9-5）、`event_id`、`action_active`、`target_timestamp`、`expires_at` | `request_id`、`accepted`、已受理目标/有效性、`error_code`、`message`、`processed_at` | 写入 UR-01 的运行目标输入，不直接产生设备写入；错误量纲、非有限数、来源不匹配、超时/乱序/增量重复拒绝或幂等，不把受理当作达标 |
| `SubscribeControlData` | `scope`（`FARM/DEVICE`）、`device_ids[]`、`channel`（P/Q/BOTH） | **Server Streaming**：目标计算记录、分配周期记录（实际全场输入、UR-03 完整设备状态、逐台分配中间量、逐台最终及已提交设定值）、`CommandExecutionUpdate`、Gap 记录；每项带实例/周期/配置版本/时标/序列 | 非法范围、越权设备拒绝；慢客户端采用有界背压并报告缺口，不阻塞控制循环；断线重连不承诺历史补发 |

**专用接口详细字段来源：**遥控取表 9-4；遥调取表 9-5；订阅的结构及逐台记录取第三章相应业务数据定义、表 9-7。所有重要字段必须具备明确类型、单位、有效性/缺失语义。请求 `accepted` 只表示业务输入已受理；指令的 `ACCEPTED`、执行 `APPLIED/FAILED/UNKNOWN` 和物理测量达标相互独立。

**（3）专用接口错误及副作用语义。**

<p class="table-caption">表 9-3 UR-05 专用接口异常映射</p>

| 类型 | 条件 | 对外结果 | 安全与副作用 |
|---|---|---|---|
| 认证授权 | 无有效身份／无所请求权限 | `UNAUTHENTICATED`／`PERMISSION_DENIED` | 不读取受限配置、不变更使能/目标、不暴露未授权设备 |
| 请求校验 | 非法范围、标识、目标类型/单位、非有限值、分页或窗口参数非法 | `INVALID_ARGUMENT` 或冻结业务拒绝码 | 不修改原有效目标；无新设备命令 |
| 对象和运行状态 | 设备不存在、模块未就绪、配置禁止、目标已过期 | `NOT_FOUND`／`FAILED_PRECONDITION`（按冻结契约） | 不将无效请求写入运行态；不生成有效输出 |
| 配置应用 | 候选无变化、验证失败、热更不安全 | `UNCHANGED`／`FAILED`／`RESTART_REQUIRED` | 当前有效配置不因失败改变 |
| 流式订阅 | 慢客户端、客户端断开、数据缺失 | Gap 记录/结束状态及对应错误 | 不阻塞控制任务；不把缺失记录写成零值 |
| 异步指令 | 仅受理、结果不确定、反馈未达标 | 保留受理态／`UNKNOWN`／独立反馈状态 | 不把受理或协议 ACK 当作物理达标；不自动盲重试 |

**（4）配置与运行状态。** Configuration Service 是唯一持久化配置来源。D1 只保存一份生效配置 $\mathcal K$，含服务、控制、分配、设备及执行配置。`GetConfig` 从同一已生效内存对象读取完整类型化配置与 $n_{\mathrm{config,rev}},d_{\mathrm{config,hash}},t_{\mathrm{config,loaded}}$；不得重新查询 Configuration 冒充当前生效对象，不返回鉴权秘密。通用载荷复用 Configuration 类型化配置结构，统一契约需解决 Protobuf import 依赖（不得引入循环引用）；不以任意 JSON 替代类型。服务未加载有效配置时明确返回无数据，不适用的服务返回 `UNIMPLEMENTED`，`GetCapabilities` 仅声明实际支持的接口。

配置变更由具备 Configuration 管理权限的 CLI 或外部管理端执行 `ConfigurationService.UpdateResources`。EnergyManager 不持有 Configuration 管理员令牌，不代理修改、不定时对账、不自行持久化配置。`ReloadConfig` 串行获取完整配置并校验、准备资源、原子切换；同 hash 返回 `UNCHANGED`，成功返回 `APPLIED`，失败保持原有效配置返回 `FAILED`，无法安全热切换时返回 `RESTART_REQUIRED`。配置修订号和 hash 必须同实际生效内容一致；配置变化不得擅自恢复被运行遥控禁用的权限或覆盖在途执行记录。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant U as CLI 或管理端
    participant C as Configuration Service
    participant E as EnergyManager
    U->>C: UpdateResources
    C-->>U: 数据库提交修订号
    U->>E: CommonService.ReloadConfig
    E->>C: GetServiceRuntimeConfig
    C-->>E: 完整类型化配置
    E->>E: 校验、准备资源及原子切换
    E-->>U: ReloadResult 及生效摘要
    U->>E: CommonService.GetConfig
    E-->>U: 实际生效配置及摘要
```

<p class="figure-caption">图 9-1 配置加载与实际生效配置查询</p>

**（5）遥控（SetControlEnabled）。** 遥控设置运行期使能，不修改 D1 持久化配置，不等同于设备 PLC 的使能测点。允许控制的对象见下表。

<p class="table-caption">表 9-4 遥控对象及使能量</p>

| 控制对象 | 数学符号 | 逻辑字段 | 说明 |
|---|---|---|---|
| EnergyManager 整体 | $b_{\mathrm{serv,run}}$ | `control_enabled` | 禁用控制输出，不关闭服务及监控 |
| AGC、AVC、INR、PFR、PVR | $b_{m,\mathrm{run}}$ | `mode_enabled` | 按模式独立，$m$ 为模式索引 |
| 单台设备有功／无功 | $b_{i,P,\mathrm{run}},b_{i,Q,\mathrm{run}}$ | `p_control_enabled` / `q_control_enabled` | 独立运行授权，不直接写 PLC |

请求由 $d_{\mathrm{request}}$、$m_{\mathrm{scope}}$、适用的 $m_{\mathrm{ctrl}}$ 或 $d_{i,\mathrm{id}}$、$m_{\mathrm{channel}}$ 及 $b_{\mathrm{enable,req}}$ 组成；对象范围采用强类型互斥结构，不允许任意对象名。响应返回 $d_{\mathrm{request}}$、$b_{\mathrm{accepted}}$、$b_{\mathrm{enable,eff}}$、$e_{\mathrm{rpc}},s_{\mathrm{rpc}},t_{\mathrm{rpc}}$。请求重复设置同一值不产生额外控制动作；使能不意味着 PFR 等动作已触发，也不保证设备可控。

实际授权是持久化许可、整体运行使能、模式运行使能、设备通道运行使能及 UR-03 动态控制权限的交集。运行遥控只能收紧配置授权，不能提升设备控制权限。禁用后停止相应新计算输出或新提交，使旧待发结果失效；其他仍有效的控制模式按 UR-01 优先级重新选择。对在途指令按 UR-04 跟踪，不承诺立即撤销。运行使能不跨重启持久化；重启初始策略须由投运配置明确，未经明确授权不自动恢复控制输出。重复请求不能在更新的禁用操作之后恢复旧使能。

**（6）遥调（SetControlTarget）。** 仅修改 UR-01 外部运行控制目标，不允许绕过 UR-01、UR-02 直接下发设备指令。控制目标类型采用 Protobuf `oneof` 与明确模式枚举。表中所有目标值使用第三章统一单位及方向。

<p class="table-caption">表 9-5 遥调目标数据</p>

| 控制模式 | 数学符号 | 逻辑字段 | 单位 |
|---|---|---|---|
| AGC | $P_{\mathrm{AGC}}$ | `p_agc` | kW |
| PFR | $P_{\mathrm{PFR}}$ 或 $\Delta P_{\mathrm{PFR}}$ | `p_pfr` / `delta_p_pfr` | kW |
| INR | $P_{\mathrm{INR}}$ 或 $\Delta P_{\mathrm{INR}}$ | `p_inr` / `delta_p_inr` | kW |
| AVC | $Q_{\mathrm{AVC}}$ 或 $U_{\mathrm{ref}}$ 或 $\cos\varphi_{\mathrm{ref}}$ | `q_avc` / `u_ref` / `power_factor_ref` | kvar / V / — |
| PVR | $Q_{\mathrm{PVR}}$ | `q_pvr` | kvar |
| 公共属性 | $m_{\mathrm{ctrl}},m_{\mathrm{source}},b_{\mathrm{action}},d_{\mathrm{event}},d_{\mathrm{request}}$ | `control_mode` / `target_source` / `action_active` / `event_id` / `request_id` | — |
| 目标时标及有效截止 | $t_{\mathrm{target}},t_{\mathrm{target,expire}}$ | `target_timestamp` / `expires_at` | s |
| 目标有效标志 | $b_{\mathrm{target,valid}}$ | `target_valid` | — |

响应包含 $d_{\mathrm{request}},b_{\mathrm{accepted}},e_{\mathrm{rpc}},s_{\mathrm{rpc}},t_{\mathrm{rpc}}$ 及被受理目标的有效性与时标。请求成功只表示输入目标已受理，不代表本轮模式必然选用该目标、设备指令执行成功或实际功率达标。

每个模式配置唯一有效目标来源（`grpc`、`redis` 或该模式已支持的 `internal`）；软件设定使用 `grpc`，外部协议数据经 Redis 输入。来源属性由服务端根据可信入口确定，不允许调用方伪造 Redis 或内部来源。内部算法输入模式不得由 gRPC 任意覆盖。校验控制权限、目标类型、量纲、有限性、配置规定的输入方式、事件标识及时间有效性。拒绝过期、乱序或非法重复更新；相同事件的增量不重复累计。事件结束允许明确动作撤销，不以零值替代事件结束。目标截止时间不得超过配置允许的时效；运行目标不落配置库，重启需由有效来源重新提供。

**（5）遥信／遥测（SubscribeControlData）。** 这是控制过程数据接口，而非普通测点订阅。请求由 $m_{\mathrm{scope}}$、设备 ID 集合 $\mathcal A_{\mathrm{sub}}$ 及通道 $m_{\mathrm{channel}}$ 构成；订阅全场时无需设备 ID，订阅指定设备时至少一台合法设备。允许订阅有功、无功或两者。全场订阅必须返回全部设备的独立记录，包括未参与、不可控、无有效指令及未下发设备；指定设备订阅返回对应设备记录以及该轮全场公共计算数据，不对全场总量作设备子集重算。

<p class="table-caption">表 9-6 订阅范围</p>

| 范围 | 电厂数据 | 设备数据 |
|---|---|---|
| `FARM` | 本轮全部电厂公共输入和关键中间量 | 全部设备逐台实际输入、关键中间量、输出及执行状态 |
| `DEVICE` | 同一轮电厂公共输入和关键中间量 | 指定一台或多台设备的实际输入、中间量、输出及执行状态 |

订阅响应 $\mathcal Z$ 采用强类型控制周期记录及执行更新消息，不以任意键值、JSON 或一组无时标的最新测点替代。控制周期由 UR-02 的独立 P/Q 分配轮次标识；引用实际采用的 UR-01 计算周期和 UR-03 设备状态版本。UR-01 周期与分配周期不必一一对应；仅发生目标计算而没有分配时也发布对应计算记录，明确尚无单机分配输出。UR-04 的异步提交、重发及执行更新关联原始分配周期，不冒充新计算周期。一个周期可含多个相关请求，但同一请求不能跨周期歧义关联。

<p class="table-caption">表 9-7 订阅公共属性</p>

| 数据 | 数学符号 | 逻辑字段 | 含义 |
|---|---|---|---|
| 运行实例 | $d_{\mathrm{instance}}$ | `runtime_instance_id` | 区分进程重启 |
| 控制通道 | $m_{\mathrm{channel}}$ | `channel` | P 或 Q；订阅请求可选两者 |
| 分配周期标识 | $d_{\mathrm{cycle}}$ | `cycle_id` | 同一实例、通道唯一；无分配时缺失 |
| 目标计算周期标识 | $d_{\mathrm{ctrl,cycle}}$ | `control_cycle_id` | 实际采用的 UR-01 结果 |
| 周期开始及结束时标 | $t_{\mathrm{cycle,start}},t_{\mathrm{cycle,end}}$ | `cycle_started_at` / `cycle_completed_at` | 实际计算时标 |
| 生效配置摘要 | $n_{\mathrm{config,rev}},d_{\mathrm{config,hash}}$ | `config_revision` / `config_hash` | 各阶段实际采用版本；执行复核版本另标 |
| 记录类型 | $m_{\mathrm{record}}$ | `record_type` | 目标计算、分配周期、执行更新或缺口 |
| 订阅序列号 | $n_{\mathrm{stream}}$ | `sequence` | 单订阅单调递增，用于发现缺失 |
| 数据缺口数 | $n_{\mathrm{lost}}$ | `lost_count` | 可确定时报告缺失记录数，否则显式声明未知 |
| 记录时间 | $t_{\mathrm{record}}$ | `recorded_at` | 记录生成时刻，不替代测点源时标 |
| 计算状态及诊断 | $m_{\mathrm{calc}},e_{\mathrm{calc}}$ | `calculation_state` / `diagnostics` | 成功、不可行、无效、超时等原因 |

**① 电厂控制输入与中间量。** 按实际采用的 UR-01 模式及控制律输出下表字段；未选用的模式、不可用量及未执行阶段显式标识缺失或不适用，不填零。配置对象通过实际生效版本关联，同时记录本轮实际使用的控制系数与关键参数。

<p class="table-caption">表 9-8 电厂输入及关键中间量</p>

| 阶段 | 数据 | 数学符号 | 代码字段或字段来源 |
|---|---|---|---|
| 输入 | 五类控制目标、增量及目标属性 | 本章相应字段定义 全部变量 | 本章相应字段定义 同名字段 |
| 输入 | 电厂实测功率、电压、频率、视在功率、功率因数 | $P_{\mathrm{meas}},Q_{\mathrm{meas}},U_{\mathrm{meas}},f_{\mathrm{meas}},S_{\mathrm{meas}},\cos\varphi_{\mathrm{meas}}$ | 本章相应字段定义、3-4；含测点质量、有效性和源时标 |
| 输入 | 电厂额定有功、可用有功 | $P_{\mathrm{rated}},P_{\mathrm{avail}}$ | `p_rated` / `p_avail` |
| 输入 | 配置及运行使能、动作状态、当前目标来源 | $b_{m,\mathrm{cfg}},b_{\mathrm{serv,run}},b_{m,\mathrm{run}},b_{\mathrm{action}},m_{\mathrm{source}}$ | `enabled` / `control_enabled` / `mode_enabled` / `action_active` / `target_source` |
| UR-01 | 实际选用模式、控制律 | $m_{P,\mathrm{ctrl}},m_{Q,\mathrm{ctrl}},m_{\mathrm{law}}$ | `p_control_mode` / `q_control_mode` / `control_law` |
| UR-01 | 滤波反馈及 RoCoF | $P_{\mathrm{filt}},Q_{\mathrm{filt}},U_{\mathrm{filt}},f_{\mathrm{filt}},\dot f_{\mathrm{filt}}$ | 本章相应字段定义、3-4 |
| UR-01 | 事件基准、AGC 增量和混合系数 | $P_0,Q_0,P_{\mathrm{AGC},0},\Delta P_{\mathrm{AGC}},k_{\mathrm{AGC,set}},k_{\mathrm{AGC}}$ | 本章相应字段定义、3-5 |
| UR-01 | 参考值、控制偏差及控制器关键状态 | $P_{\mathrm{ref}},Q_{\mathrm{ref}},e_P,e_Q,\Delta P,\Delta Q,\mathcal L$ | `p_ref` / `q_ref` / `e_p` / `e_q` / `delta_p` / `delta_q` / `controller_state`；PI/PID 等按实际模型明确定义 |
| UR-01 | 控制律参数及方向 | $K_{p,P},K_{p,\mathrm{PFR}},K_U,K_{QU},K_J,\sigma$ | 本章相应字段定义；其他已选控制律参数按其契约 |
| UR-01 | 电厂控制目标及有效性 | $P_{\mathrm{ctrl}},Q_{\mathrm{ctrl}},b_{P,\mathrm{ctrl,valid}},b_{Q,\mathrm{ctrl,valid}}$ | `p_ctrl` / `q_ctrl` / `p_ctrl_valid` / `q_ctrl_valid` |
| UR-02 | 参与设备集合及非参与预计贡献 | $\mathcal A_P,\mathcal A_Q,P_{\mathrm{fixed}},Q_{\mathrm{fixed}}$ | 本章相应字段定义、3-5 |
| UR-02 | 总待分配目标、总能力边界、可行目标 | $P_{\mathrm{alloc}},Q_{\mathrm{alloc}},P_{\mathrm{alloc,min}},P_{\mathrm{alloc,max}},Q_{\mathrm{alloc,min}},Q_{\mathrm{alloc,max}},P_{\mathrm{alloc,feas}},Q_{\mathrm{alloc,feas}}$ | 本章相应字段定义 及 `p_alloc_min/max`、`q_alloc_min/max`（电厂字段） |
| UR-02 | 调节方向、分配策略、待分配增量 | $m_{\mathrm{direction}},m_{\mathrm{strategy}},\Delta P_{\mathrm{alloc}},\Delta Q_{\mathrm{alloc}}$ | `direction` / `strategy` / `delta_p_alloc` / `delta_q_alloc` |
| UR-02 | 求解关键量（适用时） | $k,\lambda,J,J_k,\eta,\mathcal A_P^{(k)},\mathcal A_Q^{(k)}$ | 本章相应字段定义；记录最终迭代及求解状态，不要求传输全部内部迭代历史 |
| UR-02 | 未满足功率 | $\Delta P_{\mathrm{remain}},\Delta Q_{\mathrm{remain}}$ | `delta_p_remain` / `delta_q_remain` |

**② 单机控制输入。** 每台设备必须返回该轮算法实际使用的完整 $\mathcal D_i$ 及其生效配置引用 $\mathcal K_i$，不得仅返回几个功率字段。采用 3.1.4.1 本章相应字段定义、4-15、4-16 和本章相应字段定义 的完整类型化字段定义，继承字段名、符号、单位和可选性。以下按主题列出强制覆盖范围，本章相应字段定义～4-16 的逐字段清单为规范性组成部分。

<p class="table-caption">表 9-9 单机控制输入覆盖范围</p>

| 数据组 | 数学符号及内容 | 来源 |
|---|---|---|
| 身份、配置及映射 | $d_{i,\mathrm{id}},d_{i,\mathrm{type}},d_{i,\mathrm{model}},\mathcal K_i,\mathcal M_{i,\mathrm{point}},\mathcal M_{i,\mathrm{cmd}}$；额定量、策略、固定与待机值、样板机、设备模型参数 | 本章相应字段定义；实际使用的配置及版本引用 |
| 全部适用实时输入 | $P_{i,\mathrm{meas}},Q_{i,\mathrm{meas}},S_{i,\mathrm{meas}},U_{i,\mathrm{meas}},I_{i,\mathrm{meas}},\cos\varphi_{i,\mathrm{meas}},P_{i,\mathrm{fb}},Q_{i,\mathrm{fb}}$；报告能力、降额、运行／通信／控制状态、风速、桨距、转速、辐照、温度、SOC、SOH、充放电能力 | 本章相应字段定义 全字段；不适用字段保持缺失 |
| 派生状态与能力 | $\mathcal D_i,P_{i,\mathrm{filt}},Q_{i,\mathrm{filt}},P_{i,\mathrm{th}},P_{i,\mathrm{avail}},P_{i,\min},P_{i,\max},Q_{i,\min},Q_{i,\max},S_{i,\max},R_{i,P},R_{i,Q}$；权限、限制、有效性、诊断、物理投影、同时可行区间和运行可能区间 | 本章相应字段定义、本章相应字段定义 全字段 |
| 数据属性 | $t_{i,j,\mathrm{meas}},q_{i,j,\mathrm{data}},b_{i,j,\mathrm{valid}},t_{i,\mathrm{state}}$ | 测点级时标、质量及有效性、实际采用的设备状态发布时间 |
| 运行使能及执行历史 | $b_{i,P,\mathrm{run}},b_{i,Q,\mathrm{run}},\mathcal E_i$ | 本轮有效遥控状态及算法实际使用的在途指令记录 |

**③ 单机计算中间量与输出。** 所有设备均有记录，未参与设备必须报告原因。设备级输出不得用全场汇总替代；一个通道未计算时不能以另一通道的历史数据冒充该轮结果。

<p class="table-caption">表 9-10 单机分配中间量</p>

| 数据 | 数学符号 | 逻辑字段 |
|---|---|---|
| 参与分配标志 | $b_{i,P,\mathrm{alloc}},b_{i,Q,\mathrm{alloc}}$ | `p_participates` / `q_participates` |
| 特殊机组处置及非参与原因 | $m_{i,\mathrm{alloc}},e_{i,\mathrm{alloc}}$ | `allocation_disposition` / `allocation_diagnostics`（按通道） |
| 非参与预计功率贡献 | $P_{i,\mathrm{fixed}},Q_{i,\mathrm{fixed}}$ | `p_fixed` / `q_fixed` |
| 有效分配边界 | $P_{i,\mathrm{alloc,min}},P_{i,\mathrm{alloc,max}},Q_{i,\mathrm{alloc,min}},Q_{i,\mathrm{alloc,max}}$ | 本章相应字段定义 |
| 分配基准及增量 | $P_{i,\mathrm{base}},Q_{i,\mathrm{base}},\Delta P_i,\Delta Q_i$ | 本章相应字段定义、3-5 |
| 双向调节余量 | $H_{i,P,\mathrm{up}},H_{i,P,\mathrm{down}},H_{i,Q,\mathrm{up}},H_{i,Q,\mathrm{down}}$ | 本章相应字段定义 |
| 实际权重及权重组成 | $w_i,w_i^{[k]}$ | `weight` / `weight_components`，按通道及方向 |
| 实际优先级 | $n_{i,\mathrm{priority}}$ | `priority`，按当前方向及通道 |
| 候选分配值 | $P_{i,\mathrm{alloc}},Q_{i,\mathrm{alloc}}$ | `p_alloc` / `q_alloc` |
| 边界激活状态 | $m_{i,\mathrm{bound}}$ | `active_bound`，按通道 |

单机输出完整采用本章相应字段定义：包含逐台设备最终设定值、指令有效性、下发许可、实际提交值、下发处置、受理值和时标、请求及指令标识、执行结果及错误。设定值与实际提交值分别记录；未下发时给出原因。全场输出可另作汇总，但不能省略单机输出。设备设定回读和实际响应若后续更新，保持其真实采样时标，不改写旧周期输入快照。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A[控制数据流] --> B[记录类型及公共属性]
    A --> C[电厂控制数据]
    A --> D[设备控制数据列表]
    C --> C1[实际控制输入]
    C --> C2[目标计算及分配关键量]
    D --> E[逐台设备记录]
    E --> F[本轮实际采用的完整设备状态]
    E --> G[单机分配关键量]
    E --> H[单机设定值及实际下发值]
    E --> I[指令受理及执行结果]
```

<p class="figure-caption">图 9-2 控制数据订阅逻辑结构</p>

**④ 数据发布时序与一致性。**

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant U as 订阅客户端
    participant E as UR-05
    participant A as UR-01
    participant B as UR-02
    participant C as UR-04
    U->>E: SubscribeControlData
    A->>E: 实际目标计算记录
    E-->>U: 目标计算记录
    B->>E: 实际输入、单机状态、分配中间量及设定值
    E-->>U: 分配周期记录
    C->>E: 原周期实际提交及受理记录
    E-->>U: 执行更新
    C->>E: 原周期执行结果
    E-->>U: 执行更新
```

<p class="figure-caption">图 9-3 控制周期数据及异步执行更新</p>

以上内部记录经 D3 发布，不要求计算任务直接调用网络接口。输入必须是该轮实际读取的数据；中间量必须来自该轮算法；不得在发布阶段重新读取 D2 最新值拼接。配置或状态更新与计算并发时，保留实际采用的版本与原始时标。提交时额外记录最新安全复核使用的配置、状态和权限，不能替代原计算输入。记录使用有界非阻塞发布机制，慢客户端不得阻塞控制循环；发生缺口时报告序列范围及已知丢失量，必要时结束订阅，不允许无界积压。无客户端时不要求序列化订阅消息；控制所需的正常运行记录仍须保留。订阅属于实时监控，不承诺历史回放或无损持久化归档。

**（6）权限与服务指标。** 通用管理查询、配置 Reload、遥控、遥调、订阅分别按统一鉴权策略授权；订阅应检查设备范围，不能通过单机订阅取得未授权单机数据。完整配置查询不泄露令牌。服务状态与设备通信、控制状态独立。通用指标至少包含 UR-01 计算耗时／无效输入、UR-02 分配耗时／不可行或超时、UR-03 数据过期／有效与可控设备数量、UR-04 提交／受理／执行成功率及未完成数量、UR-05 RPC 延迟／配置加载失败／订阅缺口、外部依赖健康状态。沿用 CommonService 的 Metric/Event/Diagnose 类型；统计窗口、量纲及分母明确，不将未完成指令计为执行成功。

## 9.3 接口参数与配置语义

<p class="table-caption">表 9-11 UR-05 可配置参数</p>

| 参数名称 | 数学符号 | 配置字段 | 粒度 | 类型／单位 | 取值范围及默认值 | 说明 |
|---|---|---|---|---|---|---|
| gRPC 监听地址 | $d_{\mathrm{bind}}$ | `bind_host` | 服务 | str | 必配 | 通用服务配置 |
| gRPC 监听端口 | $n_{\mathrm{port}}$ | `port` | 服务 | int | 1～65535；必配 | 通用服务配置 |
| Configuration 地址 | $d_{\mathrm{config}}$ | `configuration_endpoint` | 服务 | str | 启动必配 | 统一引导契约 |
| 服务标识 | $d_{\mathrm{serv}}$ | `service_id` | 服务 | str | 启动必配 | 统一引导契约 |
| Redis 地址 | $d_{\mathrm{redis}}$ | `redis_endpoint` | 服务 | str | 必配 | 实时数据来源 |
| 配置 RPC 超时 | $T_{\mathrm{config,rpc}}$ | `t_config_rpc` | 服务 | float/s | 正有限数；必配 | 不设置定期配置检查 |
| 目标来源及输入方式 | $m_{\mathrm{source}},m_{\mathrm{target}}$ | `target_source` / `target_mode` | 模式 | enum | 见 UR-01；必配 | 引用，不重复配置 |
| 遥调目标有效期上限 | $T_{\mathrm{target,max}}$ | `t_target_max` | 模式 | float/s | 正有限数；必配 | 统一纳入 UR-01 输入有效期规则 |
| 启动运行使能策略 | $\mathcal K_{\mathrm{run}}$ | `startup_control_policy` | 服务／模式／设备通道 | typed object | 按明确投运授权配置；无授权不使能 | 不复制运行遥控状态到数据库 |
| 订阅缓冲上限 | $n_{\mathrm{buffer,max}}$ | `stream_buffer_size` | 服务 | int | 正整数；按周期及负载验证 | 有界，不阻塞计算 |
| 最大并发订阅数 | $n_{\mathrm{sub,max}}$ | `max_subscriptions` | 服务 | int | 正整数；按容量验证 | 防止资源耗尽 |

通用鉴权、日志和启动机制遵循 wind-hub 总体设计。UR-01～UR-04 已定义的业务配置不重复定义。新增参数未确定通用数值默认值时按实际负载、设备契约和投运要求整定。现有 Configuration Service 的类型化运行配置尚需增加 EnergyManager 资源、ServiceType、运行配置结构及相关约束，以支撑上述设计；不增加其他配置存储。

### 9.3.1 专用 RPC 消息结构

以下为 EnergyManager 专用消息的规范性字段设计。公共 `Empty`、运行状态和重载消息不在本模块重复定义。所有时间点使用 `google.protobuf.Timestamp`，内部计算以第 3、10 章确定的单位，跨接口只做一次显式单位转换。

<p class="table-caption">表 9-12 专用请求与响应消息模型</p>

| RPC | 请求消息及字段 | 响应消息及字段 | 必须区分的业务语义 |
|---|---|---|---|
| `SetControlEnabled` | `SetControlEnabledRequest`：`request_id:string`、`scope:ControlScope`、`control_mode:ControlMode`（按范围适用）、`device_id:string`（按范围适用）、`channel:ControlChannel`、`enabled:bool` | `SetControlEnabledResponse`：`request_id:string`、`accepted:bool`、`effective_enabled:bool`、`error_code:string`、`message:string`、`processed_at:Timestamp` | 仅改变运行许可；设备不立即执行物理动作 |
| `SetControlTarget` | `SetControlTargetRequest`：`request_id:string`、`control_mode:ControlMode`、`target:ControlTarget`（强类型 oneof）、`event_id:string`、`action_active:bool`、`target_timestamp:Timestamp`、`expires_at:Timestamp` | `SetControlTargetResponse`：`request_id:string`、`accepted:bool`、`target_valid:bool`、`error_code:string`、`message:string`、`processed_at:Timestamp` | 目标受理≠被选用≠指令受理≠执行成功 |
| `SubscribeControlData` | `SubscribeControlDataRequest`：`scope:SubscriptionScope`、`device_ids:repeated string`、`channel:ControlChannel` | `stream ControlDataEvent`：`sequence:uint64`、`recorded_at:Timestamp`、`runtime_instance_id:string`、`oneof payload`（计算/分配/执行/缺口） | 一条订阅流中不同记录类型由 oneof 明确区分 |

<p class="table-caption">表 9-13 专用枚举与流记录结构</p>

| 类型 | 取值或字段 | 约束 |
|---|---|---|
| `ControlScope` | `SERVICE`、`MODE`、`DEVICE` | MODE 必须提供模式，DEVICE 必须提供设备与通道 |
| `ControlChannel` | `P`、`Q`、`BOTH` | 控制目标的通道由模式确定；订阅允许 BOTH |
| `SubscriptionScope` | `FARM`、`DEVICE` | FARM 不指定设备；DEVICE 非空且有权访问 |
| `ControlDataEvent.payload` | `ControlCalculationRecord`、`AllocationCycleRecord`、`CommandExecutionUpdate`、`StreamGap` | oneof 恰有一个有意义载荷；每种载荷引用相应周期 ID |
| `ControlTarget` | `p_agc`、`p_pfr`、`delta_p_pfr`、`p_inr`、`delta_p_inr`、`q_avc`、`u_ref`、`power_factor_ref`、`q_pvr` | 由控制模式限制有效分支；有功 kW、无功 kvar、电压 V、功率因数无量纲 |
| `StreamGap` | `last_sequence`、`lost_count`、`count_known`、`reason` | 缺口计数无法确定时 `count_known=false`，不得将缺失写成 0 |

`ControlCalculationRecord`、`AllocationCycleRecord` 与 `CommandExecutionUpdate` 的成员展开遵从本章前文的场站、设备和异步状态表；同一周期的快照不可被迟到的执行结果原地修改。完整字段号由 `src/contracts/energy_manager.proto` 单独冻结，禁止在 Common 中定义业务专有消息。`ControlMode`、实际出力状态和控制来源的枚举与第三章的封闭业务值域一致。



### 9.3.2 专用接口的 Protobuf 线格式

本节冻结 EnergyManager 专用字段号、枚举及消息归属。所有公共消息仍引用 `contracts/common.proto`，不得复制 `CommonService` 和 `GetService*` 类型。数值在进入算法前转换至第三章统一单位；`optional` 表示字段存在性，不以默认 `0` 代表“没有测量”。

```protobuf
syntax = "proto3";
package windhub.energy_manager.v1;

import "contracts/common.proto";
import "google/protobuf/timestamp.proto";

service EnergyManagerService {
  rpc SetControlEnabled(SetControlEnabledRequest) returns (SetControlEnabledResponse);
  rpc SetControlTarget(SetControlTargetRequest) returns (SetControlTargetResponse);
  rpc SubscribeControlData(SubscribeControlDataRequest) returns (stream ControlDataEvent);
}

enum ControlScope { CONTROL_SCOPE_UNSPECIFIED = 0; CONTROL_SCOPE_SERVICE = 1; CONTROL_SCOPE_MODE = 2; CONTROL_SCOPE_DEVICE = 3; }
enum ControlChannel { CONTROL_CHANNEL_UNSPECIFIED = 0; CONTROL_CHANNEL_P = 1; CONTROL_CHANNEL_Q = 2; CONTROL_CHANNEL_BOTH = 3; }
enum ControlMode { CONTROL_MODE_UNSPECIFIED = 0; CONTROL_MODE_AGC = 1; CONTROL_MODE_AVC = 2; CONTROL_MODE_PFR = 3; CONTROL_MODE_INR = 4; CONTROL_MODE_PVR = 5; }
enum SubscriptionScope { SUBSCRIPTION_SCOPE_UNSPECIFIED = 0; SUBSCRIPTION_SCOPE_FARM = 1; SUBSCRIPTION_SCOPE_DEVICE = 2; }
enum DataQuality { DATA_QUALITY_UNSPECIFIED = 0; DATA_QUALITY_GOOD = 1; DATA_QUALITY_BAD = 2; DATA_QUALITY_UNCERTAIN = 3; DATA_QUALITY_NOT_COLLECTED = 4; }
enum CommandProgress { COMMAND_PROGRESS_UNSPECIFIED = 0; COMMAND_PROGRESS_PENDING = 1; COMMAND_PROGRESS_ACCEPTED = 2; COMMAND_PROGRESS_APPLIED = 3; COMMAND_PROGRESS_FAILED = 4; COMMAND_PROGRESS_UNKNOWN = 5; COMMAND_PROGRESS_SUPERSEDED = 6; }

message SetControlEnabledRequest {
  string request_id = 1;
  ControlScope scope = 2;
  ControlMode control_mode = 3;
  string device_id = 4;
  ControlChannel channel = 5;
  bool enabled = 6;
}
message SetControlEnabledResponse {
  string request_id = 1;
  bool accepted = 2;
  bool effective_enabled = 3;
  string error_code = 4;
  string message = 5;
  google.protobuf.Timestamp processed_at = 6;
}
message ControlTarget {
  oneof value {
    double p_agc_kw = 1;
    double p_pfr_kw = 2;
    double delta_p_pfr_kw = 3;
    double p_inr_kw = 4;
    double delta_p_inr_kw = 5;
    double q_avc_kvar = 6;
    double u_ref_v = 7;
    double power_factor_ref = 8;
    double q_pvr_kvar = 9;
  }
}
message SetControlTargetRequest {
  string request_id = 1;
  ControlMode control_mode = 2;
  ControlTarget target = 3;
  string event_id = 4;
  bool action_active = 5;
  google.protobuf.Timestamp target_timestamp = 6;
  google.protobuf.Timestamp expires_at = 7;
}
message SetControlTargetResponse {
  string request_id = 1;
  bool accepted = 2;
  bool target_valid = 3;
  string error_code = 4;
  string message = 5;
  google.protobuf.Timestamp processed_at = 6;
  ControlTarget accepted_target = 7;
}
message SubscribeControlDataRequest {
  SubscriptionScope scope = 1;
  repeated string device_ids = 2;
  ControlChannel channel = 3;
}
message SampledValue {
  windhub.common.v1.ScalarValue value = 1;
  string unit = 2;
  DataQuality quality = 3;
  google.protobuf.Timestamp source_timestamp = 4;
  bool valid = 5;
  string invalid_reason = 6;
}
message DeviceCycleState {
  string device_id = 1;
  string model_id = 2;
  string device_type = 3;
  bool control_authorized_p = 4;
  bool control_authorized_q = 5;
  string dispatch_policy_p = 6;
  string dispatch_policy_q = 7;
  string run_state = 8;
  string communication_state = 9;
  string owner_p = 10;
  string owner_q = 11;
  bool valid_p = 12;
  bool valid_q = 13;
  SampledValue p_meas = 14;
  SampledValue q_meas = 15;
  SampledValue p_fb = 16;
  SampledValue q_fb = 17;
  SampledValue p_filt = 18;
  SampledValue q_filt = 19;
  SampledValue p_th = 20;
  SampledValue p_avail = 21;
  SampledValue p_min = 22;
  SampledValue p_max = 23;
  SampledValue q_min = 24;
  SampledValue q_max = 25;
  SampledValue s_max = 26;
  SampledValue r_p = 27;
  SampledValue r_q = 28;
  SampledValue u_meas = 29;
  SampledValue i_meas = 30;
  SampledValue s_meas = 31;
  SampledValue power_factor_meas = 32;
  SampledValue p_avail_rep = 33;
  SampledValue p_min_rep = 34;
  SampledValue p_max_rep = 35;
  SampledValue q_min_rep = 36;
  SampledValue q_max_rep = 37;
  SampledValue gamma = 38;
  SampledValue gamma_p = 39;
  SampledValue wind_speed = 40;
  SampledValue pitch_angle = 41;
  SampledValue rotor_speed = 42;
  SampledValue irradiance = 43;
  SampledValue module_temperature = 44;
  SampledValue soc = 45;
  SampledValue soh = 46;
  SampledValue p_ch_max = 47;
  SampledValue p_dis_max = 48;
  SampledValue is_standby = 49;
  SampledValue is_fault = 50;
  SampledValue is_maintenance = 51;
  SampledValue is_grid_connected = 52;
  SampledValue local_state_rep = 53;
  SampledValue p_enabled = 54;
  SampledValue q_enabled = 55;
  SampledValue p_external = 56;
  SampledValue q_external = 57;
  SampledValue is_derated = 58;
  SampledValue is_test = 59;
  SampledValue comm_state_rep = 60;
  SampledValue p_phy_min = 61;
  SampledValue p_phy_max = 62;
  SampledValue q_phy_min = 63;
  SampledValue q_phy_max = 64;
  string limit_state_p = 65;
  string limit_state_q = 66;
  repeated string diagnostic_codes = 67;
  bool participating_p = 68;
  bool participating_q = 69;
  string exclusion_reason_p = 70;
  string exclusion_reason_q = 71;
  repeated NamedSample model_specific_inputs = 72;
  string device_config_id = 73;
  string point_mapping_id = 74;
  google.protobuf.Timestamp state_timestamp = 75;
}
message NamedSample { string name = 1; SampledValue sample = 2; }
message DeviceAllocation {
  string device_id = 1;
  optional double p_set_kw = 2;
  optional double q_set_kvar = 3;
  optional double p_lower_kw = 4;
  optional double p_upper_kw = 5;
  optional double q_lower_kvar = 6;
  optional double q_upper_kvar = 7;
  string action_p = 8;
  string action_q = 9;
  string reason = 10;
}
message ControlCalculationRecord {
  string cycle_id = 1;
  ControlChannel channel = 2;
  ControlMode selected_mode = 3;
  google.protobuf.Timestamp calculated_at = 4;
  string config_hash = 5;
  uint64 state_revision = 6;
  repeated NamedSample inputs = 7;
  repeated NamedSample intermediate_values = 8;
  optional double p_ctrl_kw = 9;
  optional double q_ctrl_kvar = 10;
  bool valid = 11;
  string invalid_reason = 12;
}
message AllocationCycleRecord {
  string cycle_id = 1;
  ControlChannel channel = 2;
  string config_hash = 3;
  uint64 state_revision = 4;
  google.protobuf.Timestamp snapshot_at = 5;
  repeated DeviceCycleState device_states = 6;
  repeated DeviceAllocation allocations = 7;
  optional double requested_total = 8;
  optional double allocated_total = 9;
  optional double unallocated_total = 10;
  string total_unit = 11;
  bool feasible = 12;
  string reason = 13;
}
message CommandItemExecution {
  string command_id = 1;
  string device_id = 2;
  ControlChannel channel = 3;
  CommandProgress progress = 4;
  string error_code = 5;
  string message = 6;
  google.protobuf.Timestamp observed_at = 7;
}
message CommandExecutionUpdate {
  string cycle_id = 1;
  string request_id = 2;
  repeated CommandItemExecution items = 3;
  CommandProgress progress = 4;
  google.protobuf.Timestamp observed_at = 5;
  string error_code = 6;
  string message = 7;
  string dispatch_config_hash = 8;
}
message StreamGap {
  uint64 last_sequence = 1;
  uint64 lost_count = 2;
  bool count_known = 3;
  string reason = 4;
}
message ControlDataEvent {
  uint64 sequence = 1;
  google.protobuf.Timestamp recorded_at = 2;
  string runtime_instance_id = 3;
  oneof payload {
    ControlCalculationRecord calculation = 10;
    AllocationCycleRecord allocation = 11;
    CommandExecutionUpdate command_execution = 12;
    StreamGap gap = 13;
  }
}
```

<p class="table-caption">表 9-14 专用字段语义与冻结校验</p>

| 规则 | 验证与拒绝条件 |
|---|---|
| `request_id` | 非空且在同一运行实例内同一 RPC 具幂等语义；相同 ID、相同规范化载荷返回相同受理结论；相同 ID 不同载荷拒绝为冲突；跨进程持久幂等仅由 Commander 保证 |
| `scope` | `SERVICE` 不得携带设备 ID；`MODE` 必须有模式且不携带设备 ID；`DEVICE` 必须提供设备和 P/Q 通道；非适用字段必须为空或 UNSPECIFIED；受影响目标须整批校验，失败不得部分修改；`effective_enabled=true` 仅当本请求范围内全部适用通道实际有效 |
| 目标 oneof | 必须恰有一个分支；AGC→`p_agc_kw`；AVC→`q_avc_kvar/u_ref_v/power_factor_ref`；PFR→两种 PFR 分支；INR→两种 INR 分支；PVR→`q_pvr_kvar`；数值必须有限且通过业务范围校验 |
| 事件与时间 | 动作类目标 `event_id` 非空；`target_timestamp`、`expires_at` 必须存在，后者晚于前者且目标未过期；重复事件的基准只锁定一次；取消动作只更新事件运行态 |
| `SetControlTarget` | `accepted` 只表示已纳入有效输入管理，成功时回显 `accepted_target`；不暗示本周期胜出或 Commander 执行；非法请求不得改变原目标 |
| 观测流 | `sequence` 在**每条订阅流**内单调递增；FARM 与 DEVICE 过滤不造成虚假 Gap，重连建立新流并重新计数，不承诺连续历史序号；Gap 的 `last_sequence` 为该流最后发送序号，`lost_count` 为已知丢失事件数；未知计数时 `count_known=false` |
| 设备状态 | `measurements` / `capabilities` 用规范字段名和明确单位表达该轮实际输入，按第 3.1.4 节 UR-03 完整变量清单逐点展开；不得只回传汇总功率 |
| 分配与执行 | `DeviceAllocation` 缺失某通道设定值表示无指令；`CommandItemExecution` 保证每条 command_id 与 device_id、通道和状态一一对应，不能用两个无约束数组按位置拼接；`CommandExecutionUpdate` 的结果属于 Commander 观测，不等于独立物理实测达到设定值 |

**字段一致性：**表 9-12、9-13 中的消息名和概念由上面的 Protobuf 定义规范化；生成时以本节字段号为单一依据。`NamedSample.name` 使用第 3 章业务字段唯一键，不允许同一周期用不同单位或别名指代同一量。`SampledValue.value` 复用 Common 的 `ScalarValue`，保留布尔、整数、浮点、文本和 bytes 的原始类型；消息字段未设置表示缺失，`valid=false` 时不得将默认数字视为有效测量。

### 9.3.3 EnergyManager 运行配置 Protobuf 结构

`EnergyManagerRuntimeConfig` 是 EnergyManager 的专属配置 DTO，归 `src/contracts/energy_manager_config.proto`；Configuration 的服务运行配置 `oneof` 通过 import 引用该类型。Common 的 `GetConfigResponse.applied_config` 仅装载这份已生效配置，不重新定义公共字段。枚举未指定值无效，不接受未声明配置字段替代类型化对象。

```protobuf
syntax = "proto3";
package windhub.energy_manager.v1;

import "contracts/energy_manager.proto";

message EnergyManagerRuntimeConfig {
  string service_id = 1;
  string farm_id = 2;
  bool enabled = 3;
  EnergyManagerServiceOptions service = 4;
  repeated EnergyControlModeOptions control_modes = 5;
  repeated EnergyAllocationPolicyOptions allocation_policies = 6;
  repeated EnergyDeviceBinding device_bindings = 7;
  repeated EnergyPointBinding point_bindings = 8;
}
message EnergyManagerServiceOptions {
  string bind_host = 1;
  uint32 port = 2;
  string redis_endpoint = 3;
  string commander_endpoint = 4;
  double t_config_rpc_s = 5;
  double t_send_s = 6;
  double t_rpc_s = 7;
  double t_query_s = 8;
  uint32 batch_size = 9;
  uint32 stream_buffer_size = 10;
  uint32 max_subscriptions = 11;
  double t_state_s = 12;
  string startup_control_policy = 13;
}
enum EnergyTargetSource {
  ENERGY_TARGET_SOURCE_UNSPECIFIED = 0;
  ENERGY_TARGET_SOURCE_GRPC = 1;
  ENERGY_TARGET_SOURCE_REDIS = 2;
  ENERGY_TARGET_SOURCE_INTERNAL = 3;
}
enum EnergyControlLaw {
  ENERGY_CONTROL_LAW_UNSPECIFIED = 0;
  ENERGY_CONTROL_LAW_DIRECT = 1;
  ENERGY_CONTROL_LAW_P = 2;
  ENERGY_CONTROL_LAW_PI = 3;
  ENERGY_CONTROL_LAW_PID = 4;
}
message EnergyControlLawParams {
  double kp = 1;
  optional double ki = 2;
  optional double kd = 3;
  optional double output_lower = 4;
  optional double output_upper = 5;
  optional double derivative_filter_time_s = 6;
  string anti_windup_policy = 7;
}
message EnergySignalFilterOptions {
  string filter_type = 1;
  double time_constant_s = 2;
  double deadband = 3;
  double activation_threshold = 4;
  double release_threshold = 5;
}
message EnergyControlModeOptions {
  ControlMode mode = 1;
  ControlChannel channel = 2;
  bool enabled = 3;
  EnergyTargetSource target_source = 4;
  EnergyControlLaw control_law = 5;
  EnergyControlLawParams law_params = 6;
  EnergySignalFilterOptions filter = 7;
  double input_validity_s = 8;
  double target_max_age_s = 9;
  double cycle_s = 10;
  string target_kind = 11;
  uint32 pfr_target_mode = 12;
  double k_agc_set = 13;
  string inr_baseline_mode = 14;
  double k_j = 15;
  double k_u = 16;
  double k_qu = 17;
  int32 q_direction = 18;
  string target_bias_model_id = 19;
  string target_rate_limit_id = 20;
  string activation_model_id = 21;
}
enum EnergyAllocationStrategy {
  ENERGY_ALLOCATION_STRATEGY_UNSPECIFIED = 0;
  ENERGY_ALLOCATION_EQUAL = 1;
  ENERGY_ALLOCATION_PROPORTIONAL = 2;
  ENERGY_ALLOCATION_PRIORITY = 3;
  ENERGY_ALLOCATION_OPTIMIZATION = 4;
}
enum EnergyDirection {
  ENERGY_DIRECTION_UNSPECIFIED = 0;
  ENERGY_DIRECTION_UP = 1;
  ENERGY_DIRECTION_DOWN = 2;
}
message EnergyOptimizationOptions {
  string objective_model_id = 1;
  string solver_id = 2;
  double time_budget_s = 3;
  uint32 iteration_limit = 4;
  repeated double objective_weights = 5;
  string constraint_set_id = 6;
}
message EnergyAllocationPolicyOptions {
  ControlChannel channel = 1;
  EnergyDirection direction = 2;
  EnergyAllocationStrategy strategy = 3;
  string baseline_source = 4;
  string weight_mode = 5;
  repeated double weight_mix = 6;
  string equal_mode = 7;
  string proportional_mode = 8;
  bool redistribute_enabled = 9;
  double tolerance = 10;
  uint32 iteration_limit = 11;
  EnergyOptimizationOptions optimization = 12;
  ControlMode control_mode = 13;
}
message EnergyDeviceBinding {
  string device_id = 1;
  string model_id = 2;
  string farm_id = 3;
  string dispatch_policy_p = 4;
  string dispatch_policy_q = 5;
  bool sample_p = 6;
  int32 priority_p_up = 7;
  int32 priority_p_down = 8;
  int32 priority_q_up = 9;
  int32 priority_q_down = 10;
  string capability_model_id = 11;
  string power_model_id = 12;
  string command_mapping_id = 13;
}
message EnergyPointBinding {
  string device_id = 1;
  string point_role = 2;
  string business_point_id = 3;
  string redis_key = 4;
  string commander_point_id = 5;
  string data_type = 6;
  string unit = 7;
  double valid_for_s = 8;
  string expected_commander_revision = 9;
  string scope = 10;
}
```

<p class="table-caption">表 9-15 配置 DTO 与第十一章参数对应</p>

| DTO | 字段权威 | 规则 |
|---|---|---|
| `service` | §11.1 Service 配置 | `service_id`、`configuration_endpoint` 仅为 Bootstrap；`t_*` 以秒编码；资源容量严格正数 |
| `control_modes[]` | §10.1、§11.2 | 模式配置按 `mode` 唯一；AGC、AVC、PFR、INR、PVR 的有效来源/目标类型/控制律需交叉校验；仅适用模式的专属参数可有意义 |
| `allocation_policies[]` | §10.2、§11.2 | `(control_mode,channel,direction)` 唯一；策略参数必须与所选策略一致；优化器只接受受支持的模型/求解器 ID |
| `device_bindings[]` | §10.3、§11.2 | 设备 ID 必须引用现有设备，且与同一 `farm_id`、设备模型及策略一致；设备原始权威字段不得在此复制 |
| `point_bindings[]` | §10.3、§10.4 | 按 FARM 或 DEVICE 范围及角色唯一；FARM 不需要设备 ID，DEVICE 必需设备 ID；质量、单位、源时标和控制点修订均逐点校验；`commander_point_id` 只用于实际可写控制角色 |

**扩展参数规则：**`objective_model_id`、`solver_id`、`filter_type`、`anti_windup_policy` 和模型引用均为受控注册标识，不是自由表达式。注册对象必须在 §10 专题明确计算函数、输入单位、参数类型和边界，未登记的模型一律拒绝加载；不得因配置字段为字符串而允许运行任意外部代码。

## 9.4 关键接口交互与异常语义

专用接口返回的受理结果不代表 Commander 执行成功；控制数据订阅在有效控制周期内应关联输入快照、各设备状态、计算中间量、最终设定值和异步执行更新。调用超时或断流不得伪报成功。第三章 UR-05 异常表给出验收条件，第四章用例负责场景覆盖，第十二章负责测试证据。

# 10. 专题技术设计

## 10.1 控制目标计算

### 10.1.1 算法、数据及业务机制

**（1）正常 AGC 模式。** AGC 目标从配置指定的 gRPC 遥调或 Redis 输入中唯一选取，禁止按到达顺序覆盖、过期后隐式切源；其他模式同样遵守 §3.1.2.3 的来源矩阵。令 $P_{\mathrm{AGC}}$ 为上位机功率目标，$P_{\mathrm{filt}}$ 为电厂滤波后测量反馈，则跟踪误差为：

$$
e_P=P_{\mathrm{AGC}}-P_{\mathrm{filt}}.
$$

默认采用比例控制：

$$
P_{\mathrm{ctrl}}=P_{\mathrm{filt}}+K_{p,P}e_P.
$$

Direct 方式为 $P_{\mathrm{ctrl}}=P_{\mathrm{AGC}}$。可替换控制算法包括 Direct、P、PI、PID；算法实现必须明确其输出是绝对目标还是增量，不得在重复周期累计同一增量。PI/PID 的状态、输出反算和抗积分饱和按算法契约处理。

**（2）PFR 模式。** PFR 独立使能且目标来源为上位机，可输入绝对目标或功率增量；不要求 AGC 同时开启。进入一次 PFR 动作事件时记录实际有功基准 $P_0$ 与当时的 AGC 指令 $P_{\mathrm{AGC},0}$：

$$
\Delta P_{\mathrm{AGC}}(t)=P_{\mathrm{AGC}}(t)-P_{\mathrm{AGC},0}.
$$

$$
\Delta P_{\mathrm{PFR}}=
\begin{cases}
P_{\mathrm{PFR}}-P_0,&\text{输入绝对功率目标},\\
\Delta P_{\mathrm{PFR}},&\text{输入功率增量（直接采用输入值）}.
\end{cases}
$$

**目标模式 1（dc-ems 的 `iCtrlFrePoint=1`）**：同向 AGC 增量允许叠加，反向闭锁；混合系数 $k_{\mathrm{AGC,set}}\ge0$ 默认 1，设为 0 即完全取消 AGC 叠加：

$$
k_{\mathrm{AGC}}=
\begin{cases}
k_{\mathrm{AGC,set}},&\text{AGC 有效且 }\Delta P_{\mathrm{AGC}}\Delta P_{\mathrm{PFR}}>0,\\
0,&\text{其他情况}.
\end{cases}
$$

$$
P_{\mathrm{ref}}=P_0+\Delta P_{\mathrm{PFR}}+k_{\mathrm{AGC}}\Delta P_{\mathrm{AGC}}.
$$

为覆盖 dc-ems 的其余 PFR 目标模式，应额外保留以下**可选兼容计算方式**（与模式 1 互斥）：

- **目标模式 0（`iCtrlFrePoint=0`）**：直接采用上位机给定的绝对 PFR 功率目标 $P_{\mathrm{PFR}}$，不作 AGC 增量叠加。此模式必须要求输入为绝对目标；如接收到仅含增量的输入，应拒绝该输入或由上位契约明确转换，不能擅自推算目标。
- **目标模式 2（`iCtrlFrePoint=2`）**：同向时采用 $P_0+\Delta P_{\mathrm{AGC}}$，反向时直接采用上位机绝对 PFR 目标 $P_{\mathrm{PFR}}$。注意其同向分支**不叠加** $\Delta P_{\mathrm{PFR}}$；这是 dc-ems 的具体行为，并不等价于模式 1。此模式要求绝对目标输入。

当配置采用 dc-ems 目标偏置方式时，先对外部绝对 PFR 目标执行可配置加法偏置或比例偏置，再计算方向与模式目标；不得对同一偏置重复应用。模式 1 的 $k_{\mathrm{AGC,set}}$ 属于新增扩展参数，默认 1 以保持原始同向分支语义；若目标模式 2 被选用，不得暗中以模式 1 的加权公式代替。上述目标模式用于兼容业务语义，不代表现阶段已实现 dc-ems 的全部设备级边界行为。

PFR 目标在进入控制律前可按所选兼容策略进行一分钟、十分钟功率变化量处理；对应 dc-ems 的 `emsFreRiseLimitEnable`，不能误写为所有模式始终生效的通用设备限幅。该处理影响本需求输出目标，设备物理能力的最终约束仍由后续分配需求承担。

PFR 的目标进入与正常 AGC 共用的控制律接口，默认 P：

$$
P_{\mathrm{ctrl}}=P_{\mathrm{filt}}+K_{p,\mathrm{PFR}}(P_{\mathrm{ref}}-P_{\mathrm{filt}}).
$$

PFR 动作期间不启动正常 AGC 的第二个闭环；上式 AGC 增量是**指令差**，不是 $P_{\mathrm{AGC}}-P_{\mathrm{filt}}$。动作期间基准锁定，退出及再触发均须显式管理基准和控制器状态。PFR 频率调差算法不在本版本内部生成目标范围内。dc-ems 的 PFR 比例修正发生在目标协调**之后**，dc-ems 的粗调/细调共用 `ActFun`，其中 PFR 粗调路径有与正常 AGC 不同的设备调整限制；本需求只定义到 $P_{\mathrm{ctrl}}$，设备分配差异留给后续需求。

**（3）惯量响应模式。** 惯量响应优先，动作期间暂停 AGC 与 PFR 功率调节。可输入上位机绝对目标、上位机增量或内部基于滤波后频率变化率计算：

$$
P_{\mathrm{ref}}=
\begin{cases}
P_{\mathrm{INR}},&\text{上位机绝对目标},\\
P_0+\Delta P_{\mathrm{INR}},&\text{上位机增量},\\
P_0-K_J\dot f_{\mathrm{filt}},&\text{内部惯量算法}.
\end{cases}
$$

这里的 $P_0$ 是本次惯量动作起点的实际功率；$K_J$ 为惯量响应系数，其单位须与 $df/dt$ 的单位匹配。频率变化率必须基于适当滤波和有效时标计算；默认快速 Direct。**对照行为**：dc-ems 自身只接收外部 `actInertiaDst`；其增量模式采用计算周期的 `emsFactoryActSum` 生成绝对目标，而不是在触发时锁定 $P_0$。因此本版锁定基准的惯量增量语义属于新增目标策略；若要求完全复现该模式，需提供可选的“按实时实测功率加增量”策略，并处理周期重复叠加风险。dc-ems 还具有 `actInertiaModeWT=1` 时叠加上次惯量增量的分支，以及惯量设备专用指令，均不属于当前目标计算输出的等价保证。

$$
P_{\mathrm{ctrl}}=P_{\mathrm{ref}}.
$$

**（4）AVC 模式。** AVC 与有功通道并行。dc-ems 的 `ReactPowerFun` 从厂内、调度或其他指定来源选取**无功绝对目标**，可配置目标加法/比例偏置，并施加目标无功上下限后进入 `ReactFun` 的反馈区间判定和设备分配；并未在该函数内部根据电压目标或功率因数目标求解 $Q_{\mathrm{ref}}$。EnergyManager 的 AVC 可选择无功目标、电压目标或功率因数目标，后两者属于新增可替换算法，不应称作 dc-ems 原样兼容。不同模式不能在同一时刻争夺同一无功目标：

$$
Q_{\mathrm{ref}}=
\begin{cases}
Q_{\mathrm{AVC}},&\text{无功功率目标},\\
Q_0+K_U(U_{\mathrm{ref}}-U_{\mathrm{filt}}),&\text{电压比例目标生成},\\
\sigma P_{\mathrm{filt}}\tan\!\left(\arccos|\cos\varphi_{\mathrm{ref}}|\right),&\text{功率因数目标}.
\end{cases}
$$

$Q_0$ 为进入电压控制时的无功基准；$\sigma\in\{-1,1\}$ 表示无功方向，必须与设备接口的正负号约定一致。$K_U$ 是电压偏差到无功需求的比例系数。功率因数模式要求 $0<|\cos\varphi_{\mathrm{ref}}|\le1$。电压模式也允许替换为其他控制算法，不要求固定使用上述比例式。

**（5）一次调压模式。** 一次调压动作时暂停常规 AVC 目标计算，优先使用上位机无功目标，亦可配置内部电压下垂型算法：

$$
Q_{\mathrm{ref}}=
\begin{cases}
Q_{\mathrm{PVR}},&\text{上位机目标},\\
Q_0+K_{QU}(U_{\mathrm{ref}}-U_{\mathrm{filt}}),&\text{内部计算}.
\end{cases}
$$

内部一次调压为 EnergyManager 新增的可选算法；dc-ems 的 `FreReactPowerFun` 直接使用外部 `freReactDst`。无功目标可由 Direct/P/PI/PID 控制律计算为 $Q_{\mathrm{ctrl}}$；选择无功反馈控制时使用 $Q_{\mathrm{ref}}-Q_{\mathrm{filt}}$，选择电压反馈控制时使用 $U_{\mathrm{ref}}-U_{\mathrm{filt}}$，禁止混用误差单位。无功默认 Direct。dc-ems 的 `ReactFun` 使用无功反馈区间和粗略比例分配规则，不是一个可直接等同于本版通用 P/PI/PID 控制律的接口。

**（6）各模式信号处理。** AGC 采用功率测量滤波和跟踪死区；PFR 采用目标有效性及调节死区；惯量采用频率和 RoCoF 滤波、触发/退出滞回；AVC 与一次调压采用无功/电压滤波、误差死区及必要滞回。滤波形式、死区、算法和参数独立可配置，不能使用同一套慢速滤波处理所有功能。

**（7）控制目标模式与专属算法的配置约束。**

<p class="table-caption">表 10-1 控制目标算法的有效配置组合</p>

| 控制模式 | 输入语义 | 目标计算 | 不合法配置及行为 |
|---|---|---|---|
| AGC | 有功绝对目标；配置指定唯一输入来源 | Direct 或 P/PI/PID；按控制律输出绝对有功目标 | 不使用未经许可来源；输入无效时不沿用旧目标 |
| PFR 模式 0 | 外部绝对有功目标 | 目标直接进入所选控制律，不混入 AGC 增量 | 仅提供增量目标则拒绝 |
| PFR 模式 1 | 绝对目标或增量、事件基准 | 按同向条件及 `k_agc_set` 协调，再进入控制律 | 重复事件不重复叠加增量、事件基准不每周期重锁 |
| PFR 模式 2 | 外部绝对目标与 AGC 事件增量 | 同向取事件基准加 AGC 增量；反向取外部 PFR 绝对目标 | 不按模式 1 增量加权式代替 |
| INR | 外部绝对/增量或有效 RoCoF 内部计算 | 按所选事件基准模式形成绝对有功目标 | 内部导数输入时间不可信时停止计算；不重复叠加 |
| AVC | 无功绝对目标、电压目标或功率因数目标之一 | 选择且仅选择一项无功目标生成方式 | 不同时激活多个不同量纲的目标生成规则 |
| PVR | 外部无功目标或内部电压下垂目标 | 高优先级生成无功目标 | 不与 AVC 同时运行两个独立无功执行路径 |

模式切换时必须明确控制器状态重置或安全转移，不能仅改变模式枚举而沿用旧积分、滤波或事件基准。是否具有对应的协议或设备级专用动作能力由 Commander 与设备配置验证，不允许用普通有功/无功写入假冒未支持的专用控制方式。

### 10.1.2 配置参数与边界

下表列出本需求可调整的业务参数。按控制模式分别配置；未规定通用默认值的参数必须在投运前依据现场测试、适用并网要求及设备契约确定。非数学配置项的符号列使用“—”。外部实时指令、计算结果和动态状态不属于配置参数。

<p class="table-caption">表 10-2 UR-01 可配置参数</p>

| 参数名称 | 数学符号 | 配置字段 | 粒度 | 类型／单位 | 取值范围及默认值 | 说明 |
|---|---|---|---|---|---|---|
| 功能使能 | $b_{m,\mathrm{cfg}}$ | `enabled` | 模式 | bool | 默认关闭，投运配置 | 各模式持久许可；运行遥控见 UR-05 |
| 目标来源 | $m_{\mathrm{source}}$ | `target_source` | 模式 | enum | grpc、redis、internal（仅支持的模式）；必配 | 唯一有效来源 |
| 目标输入方式 | $m_{\mathrm{target}}$ | `target_mode` | 模式 | enum | 绝对值／增量（适用模式）；必配 | 不混用绝对值和增量 |
| AVC 控制模式 | — | `avc_mode` | AVC | enum | 无功／电压／功率因数；默认无功 | 三种模式互斥 |
| 控制律 | $m_{\mathrm{law}}$ | `control_law` | 模式 | enum | Direct、P、PI、PID（按模式支持）；AGC/PFR 默认 P，INR、无功默认 Direct | 算法专属参数由对应模型定义 |
| 目标计算周期 | $T_{P,\mathrm{ctrl}}$、$T_{Q,\mathrm{ctrl}}$ | `t_p_ctrl`、`t_q_ctrl` | 模式 | float/s | 正有限数；投运必配 | 与 UR-02 分配周期独立 |
| AGC 比例增益 | $K_{p,P}$ | `kp_p` | AGC | float/— | 非负有限数；投运必配 | P 控制律 |
| PFR 比例增益 | $K_{p,\mathrm{PFR}}$ | `kp_pfr` | PFR | float/— | 非负有限数；投运必配 | P 控制律 |
| 电压目标增益 | $K_U$ | `k_u` | AVC | float/kvar/V | 有限数，按电压及无功方向契约整定 | 电压模式 |
| 一次调压增益 | $K_{QU}$ | `k_qu` | PVR | float/kvar/V | 同上 | 内部一次调压 |
| 惯量响应系数 | $K_J$ | `k_j` | INR | float/kW·s/Hz | 非负有限数；投运必配 | 内部惯量算法 |
| PFR 兼容目标模式 | — | `pfr_target_mode` | PFR | enum | 0、1、2；默认 1 | 0、2 要求绝对目标 |
| AGC 混合系数 | $k_{\mathrm{AGC,set}}$ | `k_agc_set` | PFR | float/— | 非负有限数；默认 1 | 模式 1 |
| PFR 目标偏置策略 | — | `pfr_target_bias` | PFR | object | 关闭／加法／比例；默认关闭 | 数值、单位由所选偏置模型定义 |
| PFR 目标变化量限制 | — | `pfr_target_rate_limit` | PFR | object | 默认关闭；启用时配置一分钟、十分钟限制 | 目标层约束，不替代设备约束 |
| 惯量增量基准方式 | — | `inr_baseline_mode` | INR | enum | 事件锁定／可选实时兼容；默认事件锁定 | 实时方式须防止重复累加 |
| 功率因数无功方向 | $\sigma$ | `q_direction` | AVC | int/— | -1 或 +1；按计量契约必配 | 功率因数模式 |
| 控制死区 | $\varepsilon_P$、$\varepsilon_Q$ | `epsilon_p`、`epsilon_q` | 模式 | float/kW、kvar | 非负有限数；投运配置 | 功率跟踪死区；电压/频率模式阈值按各自量纲定义 |
| 滤波算法及参数 | — | `filter` | 模式／信号 | object | 按选定滤波模型；必配 | 功率、电压、频率及 RoCoF 分别配置 |
| 触发／退出阈值与滞回 | — | `activation` | 模式 | object | 按模式及并网要求；必配 | 内部快速控制事件判据 |
| 输入有效期及质量要求 | — | `input_validity` | 模式／输入 | object | 正有效期及允许质量；必配 | 超时、缺失和无效输入处理 |
| 扩展控制律专属参数 | — | `control_law_params` | 模式 | object | 按所选控制律契约 | PI/PID 等扩展算法不得隐式沿用其他模式状态 |

gRPC 遥调来源下的实际目标采用第 3.2 节相应指令字段，属于运行指令，不作为持久算法参数。各模式运行使能由 UR-05 更新，实际选择必须同时满足配置许可及运行授权。

## 10.2 功率分配

### 10.2.1 算法、数据及业务机制

**（1）特殊机组处理。** 分别按 P/Q 通道确定本轮处理方式；控制权、通信有效性及安全状态优先于配置属性。下表的“下发”指生成有效的待执行设定值，不要求每周期实际写入 PLC。

<p class="table-caption">表 10-3 特殊机组及设定值处理规则</p>

| 情况分类 | 参与分配 | 下发 `set` 值 | 设定值处理 |
|---|---|---|---|
| 正常可调机组 | 是 | 是 | 分配计算 |
| EnergyManager 正常限功率机组 | 是 | 是 | 重新分配 |
| 设备自身降额但仍可调 | 是 | 是 | 按更新后的能力边界分配 |
| 样板机（有功） | 否 | 是 | 解除 EMS 限发；限发型接口采用设备允许的解除限发值，通常为额定有功，不绕过设备自身保护 |
| 禁止参与调度但允许自由运行 | 否 | 是 | 有控制权且接口支持时解除相应功率限制 |
| EnergyManager 固定限功率机组 | 否 | 是 | 采用 $P_{i,\mathrm{fixed,set}}$ 或 $Q_{i,\mathrm{fixed,set}}$，并检查执行约束 |
| 待机机组 | 否 | 有条件 | 具有控制权且接口允许时采用 $P_{i,\mathrm{standby,set}}$ 或 $Q_{i,\mathrm{standby,set}}$；否则不写 |
| 监控室手动限功率 | 否 | 否 | 只读，不覆盖原设定 |
| 就地控制 | 否 | 否 | 只读 |
| 外部系统接管 | 否 | 否 | 只读 |
| 独立测试机组 | 否 | 否 | 只读 |
| 故障或检修机组 | 否 | 否 | 只读 |
| 通信中断机组 | 否 | 否 | 数据标记无效或过期，不生成指令 |

样板机不参与常规有功分配，但仍应生成解除限发的有效设定值；样板机可参与无功分配。不实现低功率目标下的特殊样板机限发逻辑。只读设备即使具有有效设定回读也不得将其重新写入。固定控制不等于外部手动控制。非分配设备的有效功率贡献仍纳入全场功率平衡。

**（2）待分配目标及约束更新。** 以下以有功为例，无功采用完全对应的符号和算法。所有功率量必须统一到分配计量位置；若 UR-01 的目标为 PCC 功率而单机量为设备端功率，必须先按已声明的测点转换模型处理。以下公式采用已完成测点统一的数值。

$$
P_{\mathrm{alloc}}=P_{\mathrm{ctrl}}-P_{\mathrm{fixed}}.
$$

$P_{\mathrm{fixed}}$ 为不参与分配设备的预计总贡献。只读设备采用有效实测功率；需要改变设定值的特殊设备使用指令语义对应的预计功率。自由发电的限发上限不得直接当成输出功率。无法获得可信贡献时报告不确定性或拒绝生成有效分配，不得将缺失量默认为零。此过程不改写 UR-01 输出。

$$
\begin{aligned}
P_{i,\mathrm{alloc,min}}&=\max(P_{i,\min},P_{i,\mathrm{lo}}),\\
P_{i,\mathrm{alloc,max}}&=\min(P_{i,\max},P_{i,\mathrm{hi}}).
\end{aligned}
$$

上述区间进一步与本轮适用的设备变化率、执行能力等有效约束取交集。变化率约束以具有明确时标的有效参考状态及允许变化时间计算；不得把设定回读无条件当作实际功率。若区间为空，应报告冲突并停止该通道的正常分配，或按明确授权的故障处理规则处理，不得放松物理边界。

对于连续区间约束，原始待分配目标的最近可行值为：

$$
P_{\mathrm{alloc,feas}}=\min\left\{\sum_{i\in\mathcal A_P}P_{i,\mathrm{alloc,max}},\ \max\left\{\sum_{i\in\mathcal A_P}P_{i,\mathrm{alloc,min}},P_{\mathrm{alloc}}\right\}\right\}.
$$

无参与设备时不得进行除法或求解，参与设备可分配总功率为零，报告未满足量。对于具有额外离散或耦合约束的优化模型，上式仅给出连续区间外界，须由优化模型进一步判定可行性。

**（3）调节方向及策略选择。** 默认采用有效单机实测功率作为增量计算基准，并将其裁剪至本轮有效分配区间；可配置采用具有明确定义的有效设定反馈基准，但须避免对尚未执行的指令重复叠加闭环偏差。基准与目标必须属于同一功率语义；限发指令应按设备预计输出模型映射，不能直接将高于可用功率的限发值当成发电功率。

$$
P_{i,\mathrm{base}}=\min\{P_{i,\mathrm{alloc,max}},\max\{P_{i,\mathrm{alloc,min}},P_{i,\mathrm{meas}}\}\}.
$$

$$
\Delta P_{\mathrm{alloc}}=P_{\mathrm{alloc,feas}}-\sum_{i\in\mathcal A_P}P_{i,\mathrm{base}}.
$$

正值为上调，负值为下调。绝对值不超过数值容差 $\tau_P$ 时，默认保留可行基准；如配置允许主动重分布，可执行绝对分配或优化分配。该容差不是 UR-01 的控制死区。能力变化或特殊设备处理不得被死区抑制。上调、下调分别配置策略，P/Q 各自独立。

<p class="table-caption">表 10-4 分配策略</p>

| 类别 | 策略 | 可配置方式 |
|---|---|---|
| 非优化分配 | 等量分配 | 等功率、等增量 |
| 非优化分配 | 比例分配 | 绝对功率、增量；额定能力、可用能力、余量或混合权重 |
| 非优化分配 | 优先级分配 | 按设备方向优先级依次分配 |
| 优化分配 | 最优化分配 | 目标函数、模型约束、求解方法 |

**（4）非优化分配。** 以下公式针对连续功率分配；若设备存在离散步长等额外约束，必须使用支持该约束的分配策略或报告不可行，不保证连续模型的有限步结论适用。

① 等量分配。等功率和等增量的初始候选结果分别为：

$$
P_{i,\mathrm{alloc}}=\frac{P_{\mathrm{alloc,feas}}}{|\mathcal A_P|},\qquad
P_{i,\mathrm{alloc}}=P_{i,\mathrm{base}}+\frac{\Delta P_{\mathrm{alloc}}}{|\mathcal A_P|}.
$$

等功率是绝对目标均分，等增量保持原有功率分布的连续性。等功率策略允许个别设备与全场调节方向相反；若禁止反向调节，应采用增量策略或在优化模型中显式约束。

② 比例分配。绝对功率比例和增量比例的初始候选分别为：

$$
P_{i,\mathrm{alloc}}=\frac{w_i}{\sum_{j\in\mathcal A_P}w_j}P_{\mathrm{alloc,feas}},\qquad
P_{i,\mathrm{alloc}}=P_{i,\mathrm{base}}+\frac{w_i}{\sum_{j\in\mathcal A_P}w_j}\Delta P_{\mathrm{alloc}}.
$$

其中方向余量定义为：

$$
H_{i,P,\mathrm{up}}=P_{i,\mathrm{alloc,max}}-P_{i,\mathrm{base}},\qquad
H_{i,P,\mathrm{down}}=P_{i,\mathrm{base}}-P_{i,\mathrm{alloc,min}}.
$$

<p class="table-caption">表 10-5 比例分配权重计算方式</p>

| 权重方式 | 有功权重公式 | 适用方式 |
|---|---|---|
| 等权重 | $w_i=1$ | 绝对、增量 |
| 额定能力 | $w_i=P_{i,\mathrm{rated}}$ | 绝对、增量 |
| 可用能力 | $w_i=P_{i,\mathrm{avail}}$（非负有效容量） | 绝对、增量；储能按方向能力定义 |
| 上调余量 | $w_i=H_{i,P,\mathrm{up}}$ | 上调增量 |
| 下调余量 | $w_i=H_{i,P,\mathrm{down}}$ | 下调增量 |
| 混合权重 | 各有效权重列先归一化，再按 $\alpha_{k,\mathrm{weight}}$ 组合 | 按配置适用方向和分配方式 |

权重必须非负且有效；归一化分母为零时，不执行该比例计算。对于仍有调节能力但配置权重全部为零的情形，默认退化为当前方向的余量比例，以满足可行功率目标，并记录降级原因。混合权重系数非负且和为 1；不可用权重项不得隐式参与归一化。以第 $k$ 种基础权重 $w_i^{[k]}$ 表示对应的非负容量或余量，混合权重计算为：

$$
w_i=\sum_k\alpha_{k,\mathrm{weight}}\frac{w_i^{[k]}}{\sum_{j\in\mathcal A_P}w_j^{[k]}}.
$$

方括号上标表示基础权重类别，不是迭代序号。

余量比例分配具有直接可行性：当 $\Delta P_{\mathrm{alloc}}>0$ 时，令 $w_i=H_{i,P,\mathrm{up}}$，可行目标保证调节增量不超过总上调余量，故每台设备的增量不超过其余量；下调对称成立。因此在固定连续区间内，一次计算即可达到可行目标，无需再分配。总余量为零时保持基准。

③ 优先级分配。将参与设备按本通道、本方向配置的优先级排序，同级按稳定设备标识排序。初始剩余量为 $\Delta P_{\mathrm{alloc}}$；依次处理每台设备，上调、下调分别采用：

$$
\Delta P_i=\begin{cases}
\min(\Delta P_{\mathrm{remain}},H_{i,P,\mathrm{up}}),&\Delta P_{\mathrm{remain}}>0,\\
-\min(-\Delta P_{\mathrm{remain}},H_{i,P,\mathrm{down}}),&\Delta P_{\mathrm{remain}}<0,\\
0,&\text{其他情况}.
\end{cases}
$$

$$
P_{i,\mathrm{alloc}}=P_{i,\mathrm{base}}+\Delta P_i,\qquad
\Delta P_{\mathrm{remain}}\leftarrow\Delta P_{\mathrm{remain}}-\Delta P_i.
$$

剩余量满足容差或设备遍历结束时停止。未处理设备保持基准。该算法只需单次有序遍历，不需要多轮迭代。

④ 约束处理及剩余量再分配。对于不能直接满足约束的初始候选值，先裁剪至有效区间，再计算局部剩余量：

$$
P_{i,\mathrm{alloc}}^{(0)}=\min\{P_{i,\mathrm{alloc,max}},\max\{P_{i,\mathrm{alloc,min}},P_{i,\mathrm{alloc}}\}\},\qquad
\Delta P_{\mathrm{remain}}^{(k)}=P_{\mathrm{alloc,feas}}-\sum_{i\in\mathcal A_P}P_{i,\mathrm{alloc}}^{(k)}.
$$

每轮根据剩余量方向选择仍具有相应调节余量的集合 $\mathcal A_P^{(k)}$，按选定权重重新分配：

$$
P_{i,\mathrm{alloc}}^{(k+1)}=\min\left\{P_{i,\mathrm{alloc,max}},\max\left\{P_{i,\mathrm{alloc,min}},P_{i,\mathrm{alloc}}^{(k)}+\frac{w_i}{\sum_{j\in\mathcal A_P^{(k)}}w_j}\Delta P_{\mathrm{remain}}^{(k)}\right\}\right\},\quad i\in\mathcal A_P^{(k)}.
$$

其他设备保持原值。每轮重新计算剩余量与参与集合；满足 $|\Delta P_{\mathrm{remain}}^{(k)}|\le\tau_P$、无剩余调节能力、或达到迭代上限时停止。在固定连续区间、可行目标、正权重及正确更新方向集合的条件下，每轮要么分完剩余量，要么至少一台设备达到方向边界；因此最多 $|\mathcal A_P|$ 轮再分配可找到可行解（浮点误差按容差处理）。零权重设备不得导致遗漏可用能力，必要时采用余量比例降级。迭代上限不足导致的未分配量须标记算法未完成，不得误报容量不足。

上述再分配保证可行性，但在上下限同时活动时不保证严格的等功率或比例偏好。若要求严格保持该偏好，可直接采用有界加权分配的单变量求根形式：等功率取 $w_i=1$，绝对比例取正权重，增量形式以基准为偏移。

$$
P_{i,\mathrm{alloc}}=\min\{P_{i,\mathrm{alloc,max}},\max\{P_{i,\mathrm{alloc,min}},\lambda w_i\}\},\qquad
\sum_{i\in\mathcal A_P}P_{i,\mathrm{alloc}}=P_{\mathrm{alloc,feas}}.
$$

增量形式将 $\lambda w_i$ 替换为 $P_{i,\mathrm{base}}+\lambda w_i$。该方程左端关于 $\lambda$ 连续单调不减，可用区间二分求根；这属于非优化策略内部的确定性计算，不需要通用数学规划求解器。默认等量、比例策略采用保持对应偏好的有界分配；限幅再分配可作为满足上述适用条件的实现路径，不得把不同权重混用后声称严格保持原偏好。

**（5）优化分配。** 本版基础优化必须实现表 10-6 的前三种目标：最小加权绝对调整量（LP）、最小加权平方调整量（QP）、设备负荷率均衡（QP）。成本、疲劳、多目标及离散优化属于额外模型扩展；无验证的模型不得被配置为可用。优化分配将分配目标、设备约束和配置的目标函数构成统一数学规划问题。以参与设备候选功率列阵 $\underline P_{\mathrm{alloc}}$ 为决策变量：

$$
\begin{aligned}
&\min_{\underline P_{\mathrm{alloc}}} J(\underline P_{\mathrm{alloc}}),\\
&\text{subject to}\quad \sum_{i\in\mathcal A_P}P_{i,\mathrm{alloc}}=P_{\mathrm{alloc,feas}},\\
&\hspace{5em}P_{i,\mathrm{alloc,min}}\le P_{i,\mathrm{alloc}}\le P_{i,\mathrm{alloc,max}},\quad i\in\mathcal A_P.
\end{aligned}
$$

对存在额外模型约束的情形，先在完整可行域内最小化总功率未满足量，再在最优可实现总功率下求解配置的目标函数；不得以优化偏好换取本可避免的功率缺额。对于不可行设备约束、超时或求解失败，只能输出经验证的安全可行结果并明确状态，禁止宣称最优。

<p class="table-caption">表 10-6 优化目标及数学模型</p>

| 优化目标 | 目标函数示例 | 典型模型 |
|---|---|---|
| 最小化功率调整量 | $J=\sum_{i\in\mathcal A_P}w_i\lvert P_{i,\mathrm{alloc}}-P_{i,\mathrm{base}}\rvert$ | LP，绝对值线性化 |
| 最小化功率调整量平方和 | $J=\sum_{i\in\mathcal A_P}w_i(P_{i,\mathrm{alloc}}-P_{i,\mathrm{base}})^2$ | QP |
| 均衡设备负荷率 | $J=\sum_{i\in\mathcal A_P}w_i(P_{i,\mathrm{alloc}}/P_{i,\mathrm{rated}}-\eta)^2$ | QP，额定功率须为正 |
| 最小化运行成本 | $J=\sum_{i\in\mathcal A_P}C_i(P_{i,\mathrm{alloc}})$ | LP/QP/NLP，取决于成本模型 |
| 最小化疲劳载荷 | $J=\sum_{i\in\mathcal A_P}D_i(P_{i,\mathrm{alloc}})$ | QP/NLP，须有经验证的载荷模型 |
| 多目标优化 | $J=\sum_k\alpha_{k,\mathrm{obj}} J_k$ | 取决于子目标模型 |

权重、成本及疲劳损伤模型由配置确定。多目标组合前须统一量纲或归一化，权重非负且和为 1。储能 SOC 均衡、备用容量等可作为扩展目标，但必须具有独立、有效的状态及预测模型；本版不规定未建模的目标函数。P/Q 独立求解，不建立联合优化器。

<p class="table-caption">表 10-7 优化分配求解方法</p>

| 数学规划类型 | 适用条件 | 可选求解方法 |
|---|---|---|
| LP | 线性目标、线性约束 | 单纯形法、内点法 |
| QP | 二次目标、线性约束 | 活动集法、内点法、ADMM |
| NLP | 非线性目标或约束 | SQP、内点法；非凸时不保证全局最优 |
| MILP | 线性模型含离散决策变量 | 分支定界法、分支割平面法 |

求解器选型必须与模型相容；本版应具备求解上述三种基础目标的 LP/QP 实现，不要求同时实现表中列出的每一种求解算法。NLP、MILP 及成本／疲劳类模型的求解支持须以完整模型与独立验收为前提。已在数学模型内部满足的单机约束无需额外机械限幅，仍须进行最终结果校验。离散启停不属于本版连续功率分配的默认范围。

**（6）设备设定值汇总。** 将分配结果与特殊机组规则结果汇总，转换为设备接口允许的指令类型，生成 $P_{i,\mathrm{set}}$、$Q_{i,\mathrm{set}}$ 及各自有效标志。功率跟踪接口可将已验证的候选功率作为设定值；限发上限接口必须考虑可用功率及解除限发语义，不能保证实际输出与设定一致。只读机组不产生有效 `set` 指令，不能以零值代替无效。每周期生成不等于每周期发送；重发、保活和确认由执行接口负责。

**（7）分配结果校验。** 检查数值有限性、单机执行约束、控制权、目标时效和功率平衡。对于直接功率跟踪且未额外改变候选值的设备，未满足量为：

$$
\Delta P_{\mathrm{remain}}=P_{\mathrm{alloc}}-\sum_{i\in\mathcal A_P}P_{i,\mathrm{alloc}}.
$$

对于限发型设备或执行转换改变功率贡献的情况，应以最终指令对应的预计功率替换求和项，并与实际闭环跟踪误差明确区分。报告原始目标不可行、权重降级、计算未完成、输入无效、指令不可执行等原因；不能仅凭设定值总和宣称电厂实际达标。

### 10.2.2 配置参数与边界

<p class="table-caption">表 10-8 UR-02 可配置参数</p>

| 参数名称 | 数学符号 | 配置字段 | 粒度 | 类型／单位 | 取值范围及默认值 | 说明 |
|---|---|---|---|---|---|---|
| 有功分配周期 | $T_P$ | `t_p` | 模式 | float/s | 正有限数；投运必配 | 与 UR-01 周期独立 |
| 无功分配周期 | $T_Q$ | `t_q` | 模式 | float/s | 正有限数；投运必配 | 快速模式单独配置 |
| 关键事件触发条件 | — | `event_trigger` | 通道／模式 | object | 目标、能力、权限、模式、配置变化；按现场配置 | 权限丧失等安全事件不可关闭 |
| 有功上调策略 | — | `p_up_strategy` | 模式 | enum | 等量／比例／优先级／优化；建议默认余量比例 | 策略专属参数独立 |
| 有功下调策略 | — | `p_down_strategy` | 模式 | enum | 同上 | 独立配置 |
| 无功上调策略 | — | `q_up_strategy` | 模式 | enum | 同上 | 独立配置 |
| 无功下调策略 | — | `q_down_strategy` | 模式 | enum | 同上 | 独立配置 |
| 分配基准来源 | — | `baseline_source` | 通道／方向／模式 | enum | 实测／有效设定反馈；建议默认实测 | 必须满足功率语义与时效约束 |
| 等量分配方式 | — | `equal_mode` | 策略实例 | enum | 等功率／等增量；建议默认等增量 | 等量策略专属 |
| 比例分配方式 | — | `proportional_mode` | 策略实例 | enum | 绝对／增量；建议默认增量 | 余量权重仅用于增量 |
| 权重计算方式 | — | `weight_mode` | 策略实例 | enum | 等权／额定／可用／方向余量／混合；建议默认方向余量 | $w_i$ 本身为动态计算量 |
| 混合权重系数 | $\alpha_{k,\mathrm{weight}}$ | `weight_mix` | 策略实例 | array/— | 非负、和为 1；使用混合权重时必配 | 归一化权重组合 |
| 有功上调优先级 | — | `p_up_priority` | 设备 | int | 整数；默认同级 | 小值优先，同级稳定排序 |
| 有功下调优先级 | — | `p_down_priority` | 设备 | int | 同上 | 独立配置 |
| 无功上调优先级 | — | `q_up_priority` | 设备 | int | 同上 | 独立配置 |
| 无功下调优先级 | — | `q_down_priority` | 设备 | int | 同上 | 独立配置 |
| 零偏差主动重分布使能 | — | `redistribute_enabled` | 通道／模式 | bool | 建议默认 false | 仅允许适用的绝对或优化策略 |
| 有功分配容差 | $\tau_P$ | `tau_p` | 通道／模式 | float/kW | 正有限数；按指令精度配置 | 数值容差，不是控制死区 |
| 无功分配容差 | $\tau_Q$ | `tau_q` | 通道／模式 | float/kvar | 正有限数；按指令精度配置 | 同上 |
| 非优化分配迭代上限 | $n_{\max}$ | `n_max` | 策略实例 | int | 正整数；默认自动，按算法及设备数确定 | 余量比例、优先级无需多轮迭代；二分按精度确定上限 |
| 优化目标 | $J$ | `objective` | 优化策略实例 | enum/object | 表 10-6 中已支持模型；启用时必配 | 目标及模型契约 |
| 优化权重 | $w_i$ | `weight` | 优化策略／设备 | float | 非负有限数；默认 1 | 适用目标才使用 |
| 多目标系数 | $\alpha_{k,\mathrm{obj}}$ | `objective_weights` | 优化策略实例 | array/— | 非负、和为 1；多目标时必配 | 归一化后组合 |
| 目标负荷率 | $\eta$ | `eta` | 优化策略实例 | float/— | 按负荷率定义及设备工况配置 | 负荷率目标专属 |
| 运行成本模型及参数 | $C_i$ | `cost_model` | 优化策略／设备 | object | 选用时必配 | 必须有明确量纲及有效域 |
| 疲劳损伤模型及参数 | $D_i$ | `damage_model` | 优化策略／设备 | object | 选用时必配 | 必须经模型验证 |
| 优化模型附加约束 | — | `model_constraints` | 优化策略实例 | object | 仅允许已定义且受求解器支持的约束 | 不得放松设备物理边界 |
| 优化求解方法 | — | `solver` | 优化策略实例 | enum | 与 LP/QP/NLP/MILP 模型匹配；默认按模型选择 | 非优化策略不使用 |
| 优化求解器专属容差及参数 | — | `solver_params` | 优化策略实例 | object | 按选定求解器契约 | 最优性容差与功率平衡容差不同 |
| 优化求解迭代上限 | $n_{\max}$ | `n_max` | 优化策略实例 | int | 正整数；按求解器配置 | 与非优化策略配置域独立 |
| 优化求解时间上限 | $t_{\max}$ | `t_max` | 优化策略实例 | float/s | 正有限数；不超过有效计算预算 | 超时须报告状态 |

配置字段属于相应通道、模式或策略实例，不构造重复别名。默认策略及未确定数值须经投运整定验证。模型专属对象仅定义配置入口；尚未规定具体数学模型的滤波、PI/PID、事件阈值及求解器内部参数，必须随相应算法契约补充字段、符号、单位及范围，不得以任意对象绕过配置校验。UR-01 的控制死区、控制律参数不在 UR-02 重复配置。

<p class="table-caption">表 10-9 UR-02 引用的设备配置参数（UR-03 归属）</p>

| 参数名称 | 数学符号 | 配置字段 | 粒度 | 类型／单位 | 取值范围及默认值 | 说明 |
|---|---|---|---|---|---|---|
| 样板机属性 | $b_{i,\mathrm{sample}}$ | `is_sample` | 设备 | bool | 默认 false | 有功自由运行属性 |
| 调度参与属性及自由运行许可 | $m_{i,P,\mathrm{dispatch}}, m_{i,Q,\mathrm{dispatch}}$ | `dispatch_policy` | 设备／通道 | enum | 参与／自由／固定／只读；必配 | 实际控制权仍动态判定 |
| 额定有功、无功、视在功率 | $P_{i,\mathrm{rated}}$、$Q_{i,\mathrm{rated}}$、$S_{i,\mathrm{rated}}$ | `p_rated`、`q_rated`、`s_rated` | 设备 | float/kW、kvar、kVA | 按铭牌；无单一额定无功时可不设 | 物理参数 |
| 额定功率因数 | $\cos\varphi_{i,\mathrm{rated}}$ | `power_factor_rated` | 设备 | float/— | 大于 0 且不大于 1；按铭牌 | 能力计算参数，不是下发目标 |
| 控制策略上下限 | $P_{i,\mathrm{lo}}$、$P_{i,\mathrm{hi}}$、$Q_{i,\mathrm{lo}}$、$Q_{i,\mathrm{hi}}$ | `p_lo`、`p_hi`、`q_lo`、`q_hi` | 设备 | float/kW、kvar | 有限、下限不高于上限；按策略配置 | 与动态物理能力求交集 |
| 固定设定值 | $P_{i,\mathrm{fixed,set}}$、$Q_{i,\mathrm{fixed,set}}$ | `p_fixed_set`、`q_fixed_set` | 设备 | float/kW、kvar | 固定控制时必配 | 必须满足指令约束 |
| 待机设定值 | $P_{i,\mathrm{standby,set}}$、$Q_{i,\mathrm{standby,set}}$ | `p_standby_set`、`q_standby_set` | 设备 | float/kW、kvar | 接口允许时配置 | 无权限时不得写入 |
| 设备能力模型及变化率限制配置 | $\mathcal C_i, R_{i,P,\mathrm{rated}}, R_{i,Q,\mathrm{rated}}$ | `capability_model` | 设备 | object | 按设备契约 | UR-03 计算动态 $P_{i,\min}$、$P_{i,\max}$、$Q_{i,\min}$、$Q_{i,\max}$、$R_{i,P}$、$R_{i,Q}$ |
| 指令类型及测点映射 | $\mathcal M_{i,\mathrm{cmd}}$ | `command_mapping` | 设备／通道 | object | 按设备接口契约必配 | 功率跟踪、限发上限等语义及计量位置 |

本表仅引用设备配置边界，配置契约见 3.1.4.5；不在 UR-02 再建同名配置。动态状态、能力、实测值、回读、参与集合、分配结果及未满足量均非可调参数。

## 10.3 设备状态与可控能力

### 10.3.1 算法、数据及业务机制

**（1）数据有效性检查。** 对每个必需测点，按质量契约、时间戳及配置有效期判定 $b_{i,j,\mathrm{valid}}$。有效测点必须满足 $0\le t-t_{i,j,\mathrm{meas}}\le T_{i,j,\mathrm{valid}}$，并具有可接受质量及有效数值；时钟偏差处理由接口契约规定。无效量不得默认置零。历史值可保留用于诊断，但不得无条件用于当前控制。单台设备异常不阻断其他设备更新。分别更新测量有效性、控制权证据有效性、能力有效性、理论及可用功率有效性（表 10-11）；按设备型号、通道及所选模型确定依赖测点，非必需点失效仅影响依赖该点的派生量。源时标重复不重复滤波，乱序旧值不得覆盖较新有效状态；通信中断立即撤销相关控制授权。

**（2）测量及滤波更新。** 实测、设定回读分别更新；离散状态及设定回读不做低通滤波。对需要滤波的功率采用一阶低通，例如：

$$
P_{i,\mathrm{filt}}(t)=\alpha_{i,P}P_{i,\mathrm{meas}}(t)+(1-\alpha_{i,P})P_{i,\mathrm{filt}}(t-\Delta t_{i,j}),\qquad
\alpha_{i,P}=\frac{\Delta t_{i,j}}{T_{i,P,\mathrm{filt}}+\Delta t_{i,j}}.
$$

无功采用对应 $Q$ 符号及独立时间常数。$\Delta t_{i,j}$ 为相邻有效样本的源时标差，不采用重复读取间隔；首次有效样本初始化滤波值，过期后恢复时重新初始化。零时间常数表示不滤波。

**（3）运行状态与控制权限更新。** 根据报告状态、控制使能、外部接管、测试及配置，更新 $m_{i,\mathrm{run}}$、$m_{i,\mathrm{comm}}$、$m_{i,P,\mathrm{owner}}$、$m_{i,Q,\mathrm{owner}}$、$b_{i,P,\mathrm{ctrl}}$、$b_{i,Q,\mathrm{ctrl}}$ 和限制状态。就地、外部接管、权限未知及通信无效时不得生成可控标志。故障、检修等按设备许可判断，默认禁止写入；待机只有接口明确允许且有控制权时可生成相应控制指令。样板机属性不等于失去无功控制权。UR-02 依据表 10-12 决定本周期参与分配与设定值处理方式，UR-03 不执行分配。

**（4）理论及可用功率计算。** 理论功率是资源模型估计，可用功率是当前资源及设备自身运行约束允许的输出，不包含 EnergyManager 主动限发。两者分别判定有效性。风电、光伏优先使用可信且语义明确的设备报告可用功率；报告缺失时才使用经验证的估算模型。理论功率可独立计算，不是所有设备的必需输入。

风机采用已标定功率曲线时，例如：

$$
P_{i,\mathrm{th}}=F_i(v_i),\qquad P_{i,\mathrm{avail}}=\min(P_{i,\mathrm{th}},\gamma_{i,P}P_{i,\mathrm{rated}}).
$$

仅在模型及降额比例有效、且模型尚未包含该降额时使用上式。光伏采用已标定的辐照度、组件温度模型 $P_{i,\mathrm{th}}=F_i(G_i,\theta_i)$，再依据有效设备自身限制确定可用功率。样板机估算只有在资源条件及设备型号可比、模型经过验证时使用。缺少可信报告或模型时标记 $b_{i,\mathrm{avail,valid}}$ 为假，不以额定值或当前限发设定值替代。储能按充放电方向使用允许功率，不强制生成单一理论发电功率；SVG 不要求理论有功。

**（5）设备能力计算。**

① 物理可行域。根据设备类型、实际能力曲线、设备报告能力及当前工况构造 $\mathcal C_i$。设备报告的某一有功工况下的无功能力不得解释为全有功范围均可用的无功能力。功率因数额定值仅是铭牌工况参数，不单独决定完整 P-Q 能力曲线。若厂家明确规定整个运行范围的功率因数约束，才将该约束纳入能力模型。

<p class="table-caption">表 10-10 分设备能力计算规则</p>

| 设备 | 有功物理约束 | 无功及耦合约束 |
|---|---|---|
| 风机 | 当前可用功率、设备允许最小出力、运行及降额状态 | 厂家 P-Q 曲线或有保证的设备报告能力；不默认整机额定有功等于变流器视在容量 |
| 光伏 | 当前可用功率及逆变器运行约束 | 逆变器 P-Q 曲线、温度、电压及电流限制；夜间无功仅在接口明确支持时使用 |
| 储能 | BMS/PCS 允许充放电功率、SOC、温度及运行许可 | PCS P-Q 曲线、方向相关限制及视在功率约束 |
| SVG | 按实际模型确定有功运行范围，包含损耗时不得假设实测有功为零 | 电压、电流、温度及厂家无功能力曲线；通常不参与有功分配 |

对储能，在有效充放电许可下先取得有功原始范围：

$$
-P_{i,\mathrm{ch,max}}\le P_i\le P_{i,\mathrm{dis,max}}.
$$

再与 SOC、温度和设备报告等有效限制求交集。报告已包含相同限制时不得重复降额。对明确采用圆形视在功率模型的设备，且 $\gamma_i$ 表示实际视在容量比例时，采用 $S_{i,\max}=\gamma_i S_{i,\mathrm{rated}}$；否则由实际模型确定，不能以有功降额比例直接代替。动态变化率不得超过 $R_{i,P,\mathrm{rated}}$、$R_{i,Q,\mathrm{rated}}$。

物理域投影得到 $P_{i,\mathrm{phy,min}},P_{i,\mathrm{phy,max}},Q_{i,\mathrm{phy,min}},Q_{i,\mathrm{phy,max}}$。投影区间不保证联合可行，不直接作为 UR-02 的分配边界。

② 同时可用能力区间。按设备配置的 $m_{i,\mathrm{cap}}$ 在物理域内构造：

$$
\mathcal B_i=[P_{i,\min},P_{i,\max}]\times[Q_{i,\min},Q_{i,\max}]\subseteq\mathcal C_i.
$$

策略边界 $P_{i,\mathrm{lo}},P_{i,\mathrm{hi}},Q_{i,\mathrm{lo}},Q_{i,\mathrm{hi}}$ 仍由 UR-02 取交集，不与能力边界混用。区间构造采用以下互斥策略，按设备契约明确配置，不设跨设备通用默认值。

| 策略 | 规则 |
|---|---|
| 设备保证矩形 | 优先采用厂家或设备明确保证同时可行的区间；须与当前物理限制一致 |
| 有功优先 | 保留完整可行有功投影，求对该有功区间所有运行点均可用的无功公共区间 |
| 无功优先 | 保留完整可行无功投影，求对该无功区间所有运行点均可用的有功公共区间 |
| 双通道容量预留 | 按配置的非负预留幅值限制优先保留的能力范围，在剩余容量内构造另一通道区间；两项同时配置时须验证其组合可行 |

对于圆形模型 $P_i^2+Q_i^2\le S_{i,\max}^2$，有功优先时先确定有功区间，再计算：

$$
\begin{aligned}
Q_{i,\min}&=\max\left(Q_{i,\mathrm{phy,min}},-\sqrt{S_{i,\max}^2-\max(P_{i,\min}^2,P_{i,\max}^2)}\right),\\
Q_{i,\max}&=\min\left(Q_{i,\mathrm{phy,max}},\sqrt{S_{i,\max}^2-\max(P_{i,\min}^2,P_{i,\max}^2)}\right).
\end{aligned}
$$

无功优先交换 P/Q 计算。根号内负值或区间为空时判定不可行，不以数值裁剪掩盖物理冲突。双通道预留策略要求配置的幅值满足 $P_{i,\mathrm{reserve}}^2+Q_{i,\mathrm{reserve}}^2\le S_{i,\max}^2$（圆模型），并分别与物理投影求交集；本策略的预留幅值表示同时可用的绝对容量上界，不是最低保证输出。动态容量下降使预留组合不可行时不得沿用旧区间，应标记不可行，等待合法配置或能力恢复。非圆形模型必须按实际曲线求公共区间或验证整个矩形，不能套用圆形公式；对于非凸域，仅检查矩形顶点不足以证明可行性。

例如 $S_{i,\max}=1000\,\mathrm{kVA}$、发电侧有功投影为 $[0,1000]$ kW 的理想圆模型，有功优先可能只得到零无功能力。若配置有功、无功预留幅值分别为 800 kW、600 kvar，则可构造 $[0,800]\times[-600,600]$ 的同时可行区间，前提是设备无其他更严格限制。该数值仅为算例，不是配置默认值。

③ 动态更新及过渡约束。能力区间可随设备报告、工况及已生效配置更新；不能仅依据另一通道瞬时实测值扩大本通道能力。UR-03 结合有效测量、设定回读、D3 中未完成指令、变化率及可信设备响应范围构造 $\mathcal I_{i,P},\mathcal I_{i,Q}$。只读通道必须使用其可信可能运行区间，不得假设为零。对于本模块可控通道，新区间与仍可能生效的旧指令及实际运行范围须共同校验：

$$
\bigl([P_{i,\min},P_{i,\max}]\cup\mathcal I_{i,P}\bigr)
\times
\bigl([Q_{i,\min},Q_{i,\max}]\cup\mathcal I_{i,Q}\bigr)
\subseteq\mathcal C_i.
$$

若不能证明过渡可行，不开放新增能力；先收紧相关通道，禁止旧结果继续发送，并等待有效回读和实际响应确认后重新计算。收紧指令自身必须依据设备允许的安全恢复契约执行，不得假定写入成功即已达到目标。若设备工况突变导致当前运行点已超出新物理域，则标记异常，撤销常规分配授权，仅允许明确授权且经设备契约验证的恢复动作；设备自身保护始终独立有效。UR-04 执行前复核生效能力记录及权限，旧结果作废。无需建立 P/Q 联合优化器或引入额外控制回路。

**（6）状态发布与时效。** 状态发布仅在 `t_state` 固定时槽中完成，同一时槽至多发布一次；新采样只更新待采纳缓存，不触发重复滤波。过期槽不补跑，源测点有效期和撤销控制许可的安全门禁不依赖状态发布定时器；读取状态时仍须按当前时刻重新判断有效性。形成 $\mathcal D_i$，记录 $t_{i,\mathrm{state}}$、质量、有效性和 $e_{i,\mathrm{state}}$；配置引用和派生数据使用同一生效版本，按一致快照供其他需求读取。状态发布时间不得替换源测点时标。安全相关权限变化应及时通知 UR-02、UR-04；执行前仍应核验控制权和有效性。

### 10.3.2 配置参数与边界

<p class="table-caption">表 10-11 UR-03 可配置参数</p>

| 参数名称 | 数学符号 | 配置字段 | 粒度 | 类型／单位 | 取值范围及默认值 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| 状态更新周期 | $T_{\mathrm{state}}$ | `t_state` | 电厂 | float/s | 正有限数；必配 | 独立于 UR-01、UR-02 |
| 测点有效期 | $T_{i,j,\mathrm{valid}}$ | `t_valid` | 测点类别／设备 | float/s | 正有限数；必配 | 源时标有效期 |
| 有功、无功滤波时间常数 | $T_{i,P,\mathrm{filt}}, T_{i,Q,\mathrm{filt}}$ | `t_p_filt` / `t_q_filt` | 设备 | float/s | 非负；建议默认 0 | 0 不滤波 |
| 额定有功、无功、视在功率 | $P_{i,\mathrm{rated}}, Q_{i,\mathrm{rated}}, S_{i,\mathrm{rated}}$ | `p_rated` / `q_rated` / `s_rated` | 设备 | float/kW、kvar、kVA | 按铭牌；适用时必配 | 物理参数 |
| 额定功率因数 | $\cos\varphi_{i,\mathrm{rated}}$ | `power_factor_rated` | 设备 | float/— | 大于 0 且不大于 1；按铭牌 | 不是功率因数控制目标 |
| 有功策略下、上限 | $P_{i,\mathrm{lo}}, P_{i,\mathrm{hi}}$ | `p_lo` / `p_hi` | 设备 | float/kW | 有限且下限不高于上限 | UR-02 取有效交集 |
| 无功策略下、上限 | $Q_{i,\mathrm{lo}}, Q_{i,\mathrm{hi}}$ | `q_lo` / `q_hi` | 设备 | float/kvar | 有限且下限不高于上限 | UR-02 取有效交集 |
| 固定控制设定值 | $P_{i,\mathrm{fixed,set}}, Q_{i,\mathrm{fixed,set}}$ | `p_fixed_set` / `q_fixed_set` | 设备 | float/kW、kvar | 固定控制时必配 | 有权且有效时使用 |
| 待机设定值 | $P_{i,\mathrm{standby,set}}, Q_{i,\mathrm{standby,set}}$ | `p_standby_set` / `q_standby_set` | 设备 | float/kW、kvar | 接口允许时配置 | 默认不擅自写入 |
| 变化率配置上限 | $R_{i,P,\mathrm{rated}}, R_{i,Q,\mathrm{rated}}$ | `r_p_rated` / `r_q_rated` | 设备 | float/kW/s、kvar/s | 非负；按设备契约 | 动态能力由模型确定 |
| 样板机属性 | $b_{i,\mathrm{sample}}$ | `is_sample` | 设备 | bool/— | 默认 false | 有功属性 |
| 调度属性 | $m_{i,P,\mathrm{dispatch}}, m_{i,Q,\mathrm{dispatch}}$ | `dispatch_policy` | 设备／通道 | enum/— | 参与／自由／固定／只读；必配 | 实际权限动态判断 |
| 理论功率模型 | $F_i$ | `power_model` | 设备型号 | object/— | 按模型契约；适用时必配 | 含具体模型参数 |
| 能力模型 | $\mathcal C_i$ | `capability_model` | 设备 | object/— | 按设备契约；必配 | 含实际物理限制及报告能力语义 |
| 容量构造策略 | $m_{i,\mathrm{cap}}$ | `capability_policy` | 设备 | enum/— | 设备保证矩形／有功优先／无功优先／双通道容量预留；必配 | 无跨设备默认值 |
| 有功、无功预留幅值 | $P_{i,\mathrm{reserve}},Q_{i,\mathrm{reserve}}$ | `p_reserve` / `q_reserve` | 设备 | float/kW、kvar | 非负有限数；双通道预留时必配 | 组合必须满足实际物理域；不代表最低输出 |
| 业务测点映射 | $\mathcal M_{i,\mathrm{point}}$ | `point_mapping` | 设备／型号 | object/— | 必需测点必须映射 | 引用配置服务契约 |
| 指令类型及控制点映射 | $\mathcal M_{i,\mathrm{cmd}}$ | `command_mapping` | 设备／通道 | object/— | 可控通道必配 | 供 UR-04 使用 |

设备 ID、类型、型号为配置服务基本数据，不作为运行整定参数。模型专属参数随具体模型契约定义，必须补充数学符号、单位、范围及默认值。实际测点映射及 Redis 数据结构仍须以代码契约核验；Commander RPC 已按 3.1.5.3 所列基线核对。本设计使用逻辑字段名，不声称已完成接口实现。

## 10.4 控制指令下发及结果关联

### 10.4.1 算法、数据及业务机制

**（1）执行前检查。** 以有功为例，允许提交指令的基本条件为：

$$
b_{i,P,\mathrm{send}}=b_{i,P,\mathrm{set}}\land b_{i,P,\mathrm{ctrl}}\land b_{i,P,\mathrm{valid}}\land b_{i,P,\mathrm{fresh}}\land b_{i,P,\mathrm{consistent}}\land b_{\mathrm{serv,run}}\land b_{m,\mathrm{run}}\land b_{i,P,\mathrm{run}}.
$$

无功使用对应通道变量；$m$ 为本轮实际控制模式。`fresh` 检查原始设定值时效；`consistent` 检查当前配置、模式、目标、控制权、物理能力、策略边界、未完成指令及 UR-03 动态过渡约束。不得以过时的状态快照覆盖新权限。对 UR-02 合法生成的特殊设备指令按相应授权及命令语义校验。UR-04 不重新计算或裁剪设定值；检查失败则报告原因并通知重新分配，不能自行写零或解除限发。

**（2）提交触发。** 首次有效指令、有效变化、达到配置的重发周期或必须重新执行的有效事件触发提交。最近受理值不等于最近成功执行值。以有功为例，变化条件为：

$$
|P_{i,\mathrm{set}}-P_{i,\mathrm{sent}}|>\varepsilon_{P,\mathrm{send}}.
$$

无功同理。无已受理记录、配置或命令语义发生变化、明确失败后重新获得有效控制结果时，不以旧受理值抑制合法指令。变化阈值不替代安全检查；重发必须采用仍有效的设定值，并遵守设备执行状态及能力过渡约束。重复查询与相同请求的幂等重试不视为新的下发事件。

**（3）Commander 接口。** 以 `src/contracts/commander.proto` 与 `src/contracts/common.proto` 的正式消息定义为准。使用已有 Commander RPC，不复制设备协议实现。

<p class="table-caption">表 10-12 Commander RPC 及字段映射</p>

| RPC 或字段 | 对应数据／用途 |
|---|---|
| `ListDevices` / `GetDevice` / `ListPoints` | 初始化及配置更新时核验设备、修订号、可写点及类型单位 |
| `SubmitCommands` | 常规批量提交；批量原子受理，物理执行结果独立 |
| `SubmitCommand` | 单条提交能力；常规统一走批量接口，单元素批量亦可 |
| `GetRequestResult` / `GetCommandResult` | 请求级／单条执行查询 |
| `request_id` | $d_{\mathrm{request}}$，同一身份下请求唯一标识 |
| `commands[].device_id` / `point_id` | $d_{i,\mathrm{id}}$ / $d_{i,\mathrm{point}}$，由配置映射取得 |
| `commands[].value` | $P_{i,\mathrm{set}}$ 或 $Q_{i,\mathrm{set}}$，按 `ScalarValue` 类型和单位映射 |
| `commands[].expires_at` | $t_{i,P,\mathrm{expire}}$ 或 $t_{i,Q,\mathrm{expire}}$ |
| `commands[].expected_revision` | $d_{i,\mathrm{rev}}$，Commander 的设备修订号，非 Configuration 全局修订号 |

有功有效截止时间为：

$$
t_{i,P,\mathrm{expire}}=t_{i,P,\mathrm{set}}+T_{P,\mathrm{expire}}.
$$

无功同理。截止时间同时不得超过本轮目标有效截止及其他已知有效期；重发不延长原始有效期。Commander 使用 Protobuf `Timestamp`；业务单位转换至接口要求，不直接操作 ADS Symbol、Modbus 寄存器或 IEC104 IOA。批量大小遵守 Commander 实际限制；不允许把批量受理解释为设备同步写入或物理原子执行。

**（4）执行结果。** 提交受理后按请求 ID 查询，使用返回的单机、控制点及指令 ID 关联原始周期。`io_settled` 表示底层 I/O 已结束，不代表成功；`state`、`outcome`、`error_code` 依据 Commander 实际契约判定。单机功率响应与 PLC 回读仍由 UR-03 更新，不将执行成功当成实际功率达标。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant A as UR-02
    participant B as UR-04
    participant C as Commander
    participant D as 设备
    participant E as D3
    A->>B: 单机设定值及周期标识
    B->>C: SubmitCommands
    C-->>B: 受理及指令 ID
    B->>E: 受理状态
    C->>D: 执行指令
    D-->>C: 执行反馈
    B->>C: GetRequestResult
    C-->>B: 单条执行状态及 io_settled
    B->>E: 更新同一周期的执行记录
```

<p class="figure-caption">图 10-1 控制指令执行时序</p>

<p class="table-caption">表 10-13 单机控制输出及执行记录</p>

| 数据 | 数学符号 | 字段 | 说明 |
|---|---|---|---|
| 单机执行记录 | $\mathcal E_i$ | `command_execution` | 按设备、通道及原周期关联 |
| 最终设定值 | $P_{i,\mathrm{set}},Q_{i,\mathrm{set}}$ | `p_set` / `q_set` | UR-02 原始输出 |
| 指令有效性及提交许可 | $b_{i,P,\mathrm{set}},b_{i,Q,\mathrm{set}},b_{i,P,\mathrm{send}},b_{i,Q,\mathrm{send}}$ | `p_set_valid` / `q_set_valid` / `p_send` / `q_send` | 按通道 |
| 最近受理值 | $P_{i,\mathrm{sent}},Q_{i,\mathrm{sent}}$ | `p_sent` / `q_sent` | 非回读或实测值 |
| 最近受理时间 | $t_{i,P,\mathrm{sent}},t_{i,Q,\mathrm{sent}}$ | `p_sent_at` / `q_sent_at` | 受理时标 |
| 实际提交值 | $x_{i,\mathrm{cmd}}$ | `command_value` | 本条 RPC 实际标量及类型、单位；未提交时缺失 |
| 提交时间 | $t_{\mathrm{submit}}$ | `submitted_at` | 本次请求提交时标 |
| 截止时间 | $t_{i,P,\mathrm{expire}},t_{i,Q,\mathrm{expire}}$ | `p_expires_at` / `q_expires_at` | 指令期限 |
| 请求、单条指令及控制点标识 | $d_{\mathrm{request}},d_{\mathrm{command}},d_{i,\mathrm{point}}$ | `request_id` / `command_id` / `point_id` | Commander 契约 |
| 受理状态 | $b_{\mathrm{accepted}}$ | `accepted` | 未知时缺失，不以 false 冒充确定拒绝 |
| 执行状态、结果 | $m_{\mathrm{command}},m_{\mathrm{outcome}}$ | `state` / `outcome` | Commander 原始状态 |
| I/O 结束标志 | $b_{\mathrm{settled}}$ | `io_settled` | 与成功独立 |
| 结果时标 | $t_{\mathrm{command}}$ | `updated_at` | Commander 更新时间 |
| 错误代码及说明 | $e_{\mathrm{command}},s_{\mathrm{command}}$ | `error_code` / `message` | 含本地拒绝或远端异常的明确来源 |
| 下发处置 | $m_{i,\mathrm{send}}$ | `send_disposition` | 提交、未变化、无效、禁用、等待未完成指令等 |

未提交的设备仍返回本轮设定值有效性和处置原因，不伪造指令标识、受理值或执行状态。

**指令时效与提交槽：**UR-02 候选进入最新值缓冲时保留原周期、原始目标时标、设定值生成时刻及各自截止时间；以这些期限的最早者作为实际可提交截止（严格使用原语义，不通过中转或重试刷新）。C06 按 `t_send` 固定时槽筛选并作一次批量决策，实际发起 Commander RPC 前再次核验当前时间、设备测点有效期、控制权、联合可行域和配置／点映射版本。超期的候选标记 `EXPIRED`／`SUPERSEDED` 等处置原因并输出诊断；即使计算已完成也不得补发错过的旧槽。Commander 的 `t_rpc` 是网络请求超时，不意味着新鲜数据有效期，UNKNOWN 仍按原请求身份查询。

### 10.4.2 配置参数与边界

<p class="table-caption">表 10-14 UR-04 可配置参数</p>

| 参数名称 | 数学符号 | 配置字段 | 粒度 | 类型／单位 | 取值范围及默认值 | 说明 |
|---|---|---|---|---|---|---|
| Commander 地址 | $d_{\mathrm{commander}}$ | `commander_endpoint` | 服务 | str | 必配 | 配置服务提供 |
| 下发周期 | $T_{\mathrm{send}}$ | `t_send` | 服务 | float/s | 正有限数；必配 | 固定时基发送槽；同槽至多一次批量提交决策，过期槽不补跑 |
| 下发变化阈值 | $\varepsilon_{P,\mathrm{send}},\varepsilon_{Q,\mathrm{send}}$ | `epsilon_p_send` / `epsilon_q_send` | 设备／通道 | float/kW、kvar | 非负有限数；必配 | 不等同控制死区 |
| 指令有效期 | $T_{P,\mathrm{expire}},T_{Q,\mathrm{expire}}$ | `t_p_expire` / `t_q_expire` | 模式／通道 | float/s | 正有限数；必配 | 不延长原目标期限 |
| 周期重发间隔 | $T_{P,\mathrm{resend}},T_{Q,\mathrm{resend}}$ | `t_p_resend` / `t_q_resend` | 设备／通道 | float/s | 非负有限数；0 禁用 | 重新校验有效性 |
| Commander RPC 超时 | $T_{\mathrm{rpc}}$ | `t_rpc` | 服务 | float/s | 正有限数；必配 | 不等同指令期限 |
| 结果查询周期 | $T_{\mathrm{query}}$ | `t_query` | 服务 | float/s | 正有限数；必配 | 异步查询 |
| 最大批量数 | $n_{\mathrm{batch,max}}$ | `batch_size` | 服务 | int | 正整数；按 Commander 限制 | 不虚设容量默认值 |

## 10.5 契约与需求的对应

| 设计专题 | 来源需求 | 系统验证入口 |
|---|---|---|
| 控制目标计算 | UR-01 | 有功/无功目标、模式切换及数据无效场景 |
| 功率分配 | UR-02 | 设备联合可行域、残差和分配边界场景 |
| 设备状态 | UR-03 | 输入质量、状态一致性与设备能力场景 |
| 指令结果关联 | UR-04 | Commander 受理、执行、未知结果及恢复场景 |

各算法中的数学定义、参数和可复算例子由本章统一规定，第三章及第十二章分别引用，不重复派生不一致版本。


## 10.6 算法实现契约与确定性边界

<p class="table-caption">表 10-15 算法选择、状态、数值与失败契约</p>

| 专题 | 输入与状态所有权 | 完成条件 | 失败或退化规则 |
|---|---|---|---|
| Direct/P 控制律 | 输入目标、反馈、增益、通道；P 无跨周期积分状态 | 输出必须是明确的绝对功率/无功目标且数值有限 | 输入无效则目标无效；不把历史输出当作新目标 |
| PI/PID 控制律 | 每模式、每通道独立保存积分与微分滤波状态；按实际采样时间差积分 | 每次更新先检查时标递增、采样间隔、输出限幅及模式授权 | 无有效历史时按明确重置条件初始化；切换模式不得继承其他模式状态；输出饱和时实施抗积分饱和 |
| 惯量与 PFR 事件 | `event_id`、事件开始时基准、目标输入及动作时间 | 重复事件不重设基准；动作失效/超期使其停止参与模式优先级 | 事件状态未知不得触发；PFR 模式 0/2 禁止把增量伪作绝对目标 |
| 设备能力 | 逐设备真实状态、点质量/时标、型号参数 | 有效能力域内输出 P/Q 共同可行边界 | 缺少必要能力依据时禁止扩大可控域或使用乐观上限 |
| 非优化分配 | 模式、方向、权重/优先级、上下限、容差 | 按第 10.2 节策略在指定容差内形成可行输出并报告残差 | 权重为零、能力不足、可行域为空或数值异常均须明确诊断；不允许结果越限 |
| 优化分配 | 完整数学目标、约束、求解器及预算 | 数值可行、状态明确、停止条件可观测 | 未定义或未实现的模型/求解器配置必须拒绝，不默认替换成另一策略；超时不伪报最优 |

程序实现不得以可插拔形式存在为由宣称某策略已支持。`GetCapabilities.features` 仅公布经过类型校验且具备相应功能测试的控制律、模式与分配算法。全部可配置算法必须具有明示的输入、状态初始化、单位、终止条件和拒绝语义；未知枚举、NaN/Inf、重复/回退时标、零或负采样间隔不得隐式自动修正。

**浮点判定：**设备 P/Q 安全边界属于硬约束，运算误差容差来自正式 `tau_p`、`tau_q` 及设备指令分辨率，不能通过扩大容差放松物理上下限；算法输入输出不得含 NaN/Inf。上位机功率目标不可能完成时，可以报告可行解及未满足量，不能将不可行目标默认视为成功完成。

# 11. 配置设计

本章汇总第 3、6、9、10 章实际使用的配置字段。Bootstrap、Service 与业务配置分别列出，动态测量、遥调请求和计算结果不作为配置持久化。字段类型、符号和合法域以相应专题已定义的契约为准。

## 11.1 Service 配置

<p class="table-caption">表 11-1 Service 与 Bootstrap 配置</p>

| 配置字段 | 类型／单位 | 作用范围 | 合法范围与默认 | 生效／使用者 | 来源 |
|---|---|---|---|---|---|
| `commander_endpoint` | str | Service；服务 | 必配 | 配置服务提供 | §10.4 |
| `t_send` | float/s | Service；服务 | 正有限数；必配 | 独立执行调度 | §10.4 |
| `t_rpc` | float/s | Service；服务 | 正有限数；必配 | 不等同指令期限 | §10.4 |
| `t_query` | float/s | Service；服务 | 正有限数；必配 | 异步查询 | §10.4 |
| `batch_size` | int | Service；服务 | 正整数；按 Commander 限制 | 不虚设容量默认值 | §10.4 |
| `bind_host` | str | Service；服务 | 必配 | 通用服务配置 | §9.3 |
| `port` | int | Service；服务 | 1～65535；必配 | 通用服务配置 | §9.3 |
| `configuration_endpoint` | str | Bootstrap；服务 | 启动必配 | 统一引导契约 | §9.3 |
| `service_id` | str | Bootstrap；服务 | 启动必配 | 统一引导契约 | §9.3 |
| `redis_endpoint` | str | Service；服务 | 必配 | 实时数据来源 | §9.3 |
| `t_config_rpc` | float/s | Service；服务 | 正有限数；必配 | 不设置定期配置检查 | §9.3 |
| `stream_buffer_size` | int | Service；服务 | 正整数；按周期及负载验证 | 有界，不阻塞计算 | §9.3 |
| `max_subscriptions` | int | Service；服务 | 正整数；按容量验证 | 防止资源耗尽 | §9.3 |

`service_id` 和 `configuration_endpoint` 只作为进程引导参数，不在运行配置中维护第二份。`bind_host`／`port` 需重新绑定时按第六章安全生命周期处理；运行资源参数仅在存在消费者时配置。

## 11.2 业务配置

<p class="table-caption">表 11-2 业务配置参数全集</p>

| 专题 | 配置字段 | 数学符号 | 类型／单位 | 粒度 | 合法范围与默认值 | 使用及来源 |
|---|---|---|---|---|---|---|
| 控制目标计算 | `enabled` | $b_{m,\mathrm{cfg}}$ | bool | 模式 | 默认关闭，投运配置 | §10.1；各模式持久许可；运行遥控见 UR-05 |
| 控制目标计算 | `target_source` | $m_{\mathrm{source}}$ | enum | 模式 | grpc、redis、internal（仅支持的模式）；必配 | §10.1；唯一有效来源 |
| 控制目标计算 | `target_mode` | $m_{\mathrm{target}}$ | enum | 模式 | 绝对值／增量（适用模式）；必配 | §10.1；不混用绝对值和增量 |
| 控制目标计算 | `avc_mode` | — | enum | AVC | 无功／电压／功率因数；默认无功 | §10.1；三种模式互斥 |
| 控制目标计算 | `control_law` | $m_{\mathrm{law}}$ | enum | 模式 | Direct、P、PI、PID（按模式支持）；AGC/PFR 默认 P，INR、无功默认 Direct | §10.1；算法专属参数由对应模型定义 |
| 控制目标计算 | `kp_p` | $K_{p,P}$ | float/— | AGC | 非负有限数；投运必配 | §10.1；P 控制律 |
| 控制目标计算 | `kp_pfr` | $K_{p,\mathrm{PFR}}$ | float/— | PFR | 非负有限数；投运必配 | §10.1；P 控制律 |
| 控制目标计算 | `k_u` | $K_U$ | float/kvar/V | AVC | 有限数，按电压及无功方向契约整定 | §10.1；电压模式 |
| 控制目标计算 | `k_qu` | $K_{QU}$ | float/kvar/V | PVR | 同上 | §10.1；内部一次调压 |
| 控制目标计算 | `k_j` | $K_J$ | float/kW·s/Hz | INR | 非负有限数；投运必配 | §10.1；内部惯量算法 |
| 控制目标计算 | `pfr_target_mode` | — | enum | PFR | 0、1、2；默认 1 | §10.1；0、2 要求绝对目标 |
| 控制目标计算 | `k_agc_set` | $k_{\mathrm{AGC,set}}$ | float/— | PFR | 非负有限数；默认 1 | §10.1；模式 1 |
| 控制目标计算 | `pfr_target_bias` | — | object | PFR | 关闭／加法／比例；默认关闭 | §10.1；数值、单位由所选偏置模型定义 |
| 控制目标计算 | `pfr_target_rate_limit` | — | object | PFR | 默认关闭；启用时配置一分钟、十分钟限制 | §10.1；目标层约束，不替代设备约束 |
| 控制目标计算 | `inr_baseline_mode` | — | enum | INR | 事件锁定／可选实时兼容；默认事件锁定 | §10.1；实时方式须防止重复累加 |
| 控制目标计算 | `q_direction` | $\sigma$ | int/— | AVC | -1 或 +1；按计量契约必配 | §10.1；功率因数模式 |
| 控制目标计算 | `filter` | — | object | 模式／信号 | 按选定滤波模型；必配 | §10.1；功率、电压、频率及 RoCoF 分别配置 |
| 控制目标计算 | `activation` | — | object | 模式 | 按模式及并网要求；必配 | §10.1；内部快速控制事件判据 |
| 控制目标计算 | `input_validity` | — | object | 模式／输入 | 正有效期及允许质量；必配 | §10.1；超时、缺失和无效输入处理 |
| 控制目标计算 | `control_law_params` | — | object | 模式 | 按所选控制律契约 | §10.1；PI/PID 等扩展算法不得隐式沿用其他模式状态 |
| 功率分配及设备策略 | `t_p` | $T_P$ | float/s | 模式 | 正有限数；投运必配 | §10.2；与 UR-01 周期独立 |
| 功率分配及设备策略 | `t_q` | $T_Q$ | float/s | 模式 | 正有限数；投运必配 | §10.2；快速模式单独配置 |
| 功率分配及设备策略 | `event_trigger` | — | object | 通道／模式 | 目标、能力、权限、模式、配置变化；按现场配置 | §10.2；权限丧失等安全事件不可关闭 |
| 功率分配及设备策略 | `p_up_strategy` | — | enum | 模式 | 等量／比例／优先级／优化；建议默认余量比例 | §10.2；策略专属参数独立 |
| 功率分配及设备策略 | `p_down_strategy` | — | enum | 模式 | 同上 | §10.2；独立配置 |
| 功率分配及设备策略 | `q_up_strategy` | — | enum | 模式 | 同上 | §10.2；独立配置 |
| 功率分配及设备策略 | `q_down_strategy` | — | enum | 模式 | 同上 | §10.2；独立配置 |
| 功率分配及设备策略 | `baseline_source` | — | enum | 通道／方向／模式 | 实测／有效设定反馈；建议默认实测 | §10.2；必须满足功率语义与时效约束 |
| 功率分配及设备策略 | `equal_mode` | — | enum | 策略实例 | 等功率／等增量；建议默认等增量 | §10.2；等量策略专属 |
| 功率分配及设备策略 | `proportional_mode` | — | enum | 策略实例 | 绝对／增量；建议默认增量 | §10.2；余量权重仅用于增量 |
| 功率分配及设备策略 | `weight_mode` | — | enum | 策略实例 | 等权／额定／可用／方向余量／混合；建议默认方向余量 | §10.2；$w_i$ 本身为动态计算量 |
| 功率分配及设备策略 | `weight_mix` | $\alpha_{k,\mathrm{weight}}$ | array/— | 策略实例 | 非负、和为 1；使用混合权重时必配 | §10.2；归一化权重组合 |
| 功率分配及设备策略 | `p_up_priority` | — | int | 设备 | 整数；默认同级 | §10.2；小值优先，同级稳定排序 |
| 功率分配及设备策略 | `p_down_priority` | — | int | 设备 | 同上 | §10.2；独立配置 |
| 功率分配及设备策略 | `q_up_priority` | — | int | 设备 | 同上 | §10.2；独立配置 |
| 功率分配及设备策略 | `q_down_priority` | — | int | 设备 | 同上 | §10.2；独立配置 |
| 功率分配及设备策略 | `redistribute_enabled` | — | bool | 通道／模式 | 建议默认 false | §10.2；仅允许适用的绝对或优化策略 |
| 功率分配及设备策略 | `tau_p` | $\tau_P$ | float/kW | 通道／模式 | 正有限数；按指令精度配置 | §10.2；数值容差，不是控制死区 |
| 功率分配及设备策略 | `tau_q` | $\tau_Q$ | float/kvar | 通道／模式 | 正有限数；按指令精度配置 | §10.2；同上 |
| 功率分配及设备策略 | `n_max` | $n_{\max}$ | int | 策略实例 | 正整数；默认自动，按算法及设备数确定 | §10.2；余量比例、优先级无需多轮迭代；二分按精度确定上限 |
| 功率分配及设备策略 | `objective` | $J$ | enum/object | 优化策略实例 | 表 10-6 中已支持模型；启用时必配 | §10.2；目标及模型契约 |
| 功率分配及设备策略 | `weight` | $w_i$ | float | 优化策略／设备 | 非负有限数；默认 1 | §10.2；适用目标才使用 |
| 功率分配及设备策略 | `objective_weights` | $\alpha_{k,\mathrm{obj}}$ | array/— | 优化策略实例 | 非负、和为 1；多目标时必配 | §10.2；归一化后组合 |
| 功率分配及设备策略 | `eta` | $\eta$ | float/— | 优化策略实例 | 按负荷率定义及设备工况配置 | §10.2；负荷率目标专属 |
| 功率分配及设备策略 | `cost_model` | $C_i$ | object | 优化策略／设备 | 选用时必配 | §10.2；必须有明确量纲及有效域 |
| 功率分配及设备策略 | `damage_model` | $D_i$ | object | 优化策略／设备 | 选用时必配 | §10.2；必须经模型验证 |
| 功率分配及设备策略 | `model_constraints` | — | object | 优化策略实例 | 仅允许已定义且受求解器支持的约束 | §10.2；不得放松设备物理边界 |
| 功率分配及设备策略 | `solver` | — | enum | 优化策略实例 | 与 LP/QP/NLP/MILP 模型匹配；默认按模型选择 | §10.2；非优化策略不使用 |
| 功率分配及设备策略 | `solver_params` | — | object | 优化策略实例 | 按选定求解器契约 | §10.2；最优性容差与功率平衡容差不同 |
| 功率分配及设备策略 | `n_max` | $n_{\max}$ | int | 优化策略实例 | 正整数；按求解器配置 | §10.2；与非优化策略配置域独立 |
| 功率分配及设备策略 | `t_max` | $t_{\max}$ | float/s | 优化策略实例 | 正有限数；不超过有效计算预算 | §10.2；超时须报告状态 |
| 功率分配及设备策略 | `is_sample` | $b_{i,\mathrm{sample}}$ | bool | 设备 | 默认 false | §10.2；有功自由运行属性 |
| 功率分配及设备策略 | `dispatch_policy` | $m_{i,P,\mathrm{dispatch}}, m_{i,Q,\mathrm{dispatch}}$ | enum | 设备／通道 | 参与／自由／固定／只读；必配 | §10.2；实际控制权仍动态判定 |
| 功率分配及设备策略 | `power_factor_rated` | $\cos\varphi_{i,\mathrm{rated}}$ | float/— | 设备 | 大于 0 且不大于 1；按铭牌 | §10.2；能力计算参数，不是下发目标 |
| 功率分配及设备策略 | `capability_model` | $\mathcal C_i, R_{i,P,\mathrm{rated}}, R_{i,Q,\mathrm{rated}}$ | object | 设备 | 按设备契约 | §10.2；UR-03 计算动态 $P_{i,\min}$、$P_{i,\max}$、$Q_{i,\min}$、$Q_{i,\max}$、$R_{i,P}$、$R_{i,Q}$ |
| 功率分配及设备策略 | `command_mapping` | $\mathcal M_{i,\mathrm{cmd}}$ | object | 设备／通道 | 按设备接口契约必配 | §10.2；功率跟踪、限发上限等语义及计量位置 |
| 设备状态 | `t_state` | $T_{\mathrm{state}}$ | float/s | 电厂 | 正有限数；必配 | §10.3；独立于 UR-01、UR-02 |
| 设备状态 | `t_valid` | $T_{i,j,\mathrm{valid}}$ | float/s | 测点类别／设备 | 正有限数；必配 | §10.3；源时标有效期 |
| 设备状态 | `power_model` | $F_i$ | object/— | 设备型号 | 按模型契约；适用时必配 | §10.3；含具体模型参数 |
| 设备状态 | `capability_policy` | $m_{i,\mathrm{cap}}$ | enum/— | 设备 | 设备保证矩形／有功优先／无功优先／双通道容量预留；必配 | §10.3；无跨设备默认值 |
| 设备状态 | `point_mapping` | $\mathcal M_{i,\mathrm{point}}$ | object/— | 设备／型号 | 必需测点必须映射 | §10.3；引用配置服务契约 |
| 服务管理 | `t_target_max` | $T_{\mathrm{target,max}}$ | float/s | 模式 | 正有限数；必配 | §9.3；统一纳入 UR-01 输入有效期规则 |
| 服务管理 | `startup_control_policy` | $\mathcal K_{\mathrm{run}}$ | typed object | 服务／模式／设备通道 | 按明确投运授权配置；无授权不使能 | §9.3；不复制运行遥控状态到数据库 |

`is_sample`、`dispatch_policy`、`capability_model`、`power_factor_rated`、`command_mapping` 等设备属性由设备配置权威记录提供，EnergyManager 只引用；同名字段不得跨专题独立持有副本。存在不同作用域的 `n_max` 必须按分配策略实例和求解器实例明确隔离。

### 11.2.1 配置项与运行状态的边界

<p class="table-caption">表 11-3 配置类型、数据源及允许修改者</p>

| 对象 | 归属 | 更新者/时机 | 禁止行为 |
|---|---|---|---|
| Bootstrap：`service_id`、`configuration_endpoint` | `deploy/` 进程启动参数 | 部署工具，仅进程启动读取 | 不能存第二份可热更的同名配置 |
| Service：端点、监听、超时、资源上限 | Configuration 当前 Service 配置 | 管理员事务写入，启动/Reload 读取 | 不能由遥控或遥调操作修改 |
| 业务：模式、算法、策略、模型及映射引用 | Configuration 当前业务配置 | 管理员事务写入，安全边界生效 | 不能根据一条测量消息隐式修改 |
| 运行使能、控制目标、事件状态 | EnergyManager 内存状态 | 有权限的业务 RPC 或已配置的实时输入 | 不持久化为配置；进程重启不自动恢复控制授权 |
| 设备测量、计算中间量、执行结果 | Redis/本周期/Commander | 真实输入和计算流程 | 不进入配置表，不作为下一轮的持久默认输入 |

**运行默认规则：**服务成功初始化并不等于已获得控制许可；未明确授权的通道默认不下发。配置中未选择的算法、滤波器或优化器参数不参与当前模式校验和运行。已启用模式所需字段缺失、模型不闭合、设备映射冲突则整份候选配置拒绝生效。

## 11.3 配置模型与完整性

本模块消费 Configuration 提供的 **一份** 类型化 `EnergyManagerRuntimeConfig`，不维护与 `inst_`、`dev_`、`pt_` 重复的设备配置副本。建议按业务关系拆分为 `service`、`farm`、`control_modes`、`allocation_policies`、`device_bindings`、`point_bindings` 五组，所有引用以稳定 ID 关联，引用未闭合时整份配置不可生效。

<p class="table-caption">表 11-4 运行配置对象与字段来源</p>

| 类型化对象 | 主要字段 | 权威归属 | 必须满足的关联约束 |
|---|---|---|---|
| `service` | `service_id`、`bind_host`、`port`、Redis/Commander 端点、执行及订阅容量 | `serv_energy_manager`（预期新增服务配置主题） | 唯一服务身份、合法端口、依赖身份明确 |
| `farm` | `farm_id`、`enabled` | `dev_farm` 与服务关联 | 设备与控制模式使用同一场站 |
| `control_modes[]` | 五类模式的 `enabled`、输入来源、控制律及参数 | 服务业务配置 | 每模式的目标类型、来源、增益、周期彼此兼容 |
| `allocation_policies[]` | P/Q 与上下调策略、权重、容差、求解预算 | 服务业务配置 | 每策略作用域唯一；优化模型和求解器相容 |
| `device_bindings[]` | `device_id`、型号、策略、能力/理论模型引用 | `inst_device`／`dev_model` 及对应配置 | 不复制设备权威字段；设备只能属于本场站 |
| `point_bindings[]` | 测量点、Commander 控制点、单位/类型映射 | `pt_` 映射及受控实例关系 | 必需输入与控制点类型匹配；不允许歧义映射 |

实际 SQLite 表、视图名称及字段应随 Configuration 模块的 Schema 一并设计；本表规定 **EnergyManager 的配置消费契约**，不表示这些 `serv_` 表已经在仓库实现。若现有 Configuration 尚未包含该服务类型，需同步扩展服务枚举、运行配置 oneof、装配查询、Seed、CLI 和调用方，而不是让 EnergyManager 直接读取数据库或使用任意 JSON。

<p class="table-caption">表 11-5 配置校验、切换及可观察验收</p>

| 检查点 | 拒绝条件 | 生效动作 | 关联场景 |
|---|---|---|---|
| Bootstrap | 服务身份空、Configuration 地址不可达、无有效配置 | 冷启动保持不就绪，不启用控制 | EM-SC-026 |
| 引用闭合 | 设备不属于场站、测点或命令点不存在、单位/类型不符 | 拒绝整个候选，保留旧配置 | EM-SC-019 |
| 模式策略 | 不受支持的目标类型/控制律/参数、输入来源冲突 | 拒绝候选，不部分切换 | EM-SC-018 |
| 功率能力 | P/Q 预留不同时可行、物理模型无可信来源 | 禁止相关设备扩大能力，提供诊断 | EM-SC-011 |
| 配置无变化 | 规范化内容 hash 未变化 | 返回 UNCHANGED，不重建资源或重置控制器 | EM-SC-018 |
| 安全可热更 | 校验及资源准备完成、无冲突的周期边界 | 原子发布新配置版本，新周期使用新版 | EM-SC-018/030 |
| 不可热更 | 监听端口或关键资源无法无损切换 | 返回 RESTART_REQUIRED，旧版保持有效 | EM-SC-018/028 |

配置字段采用第 11.1、11.2 节的类型、范围和数学符号；不能为便利引入另一套同义字段。控制命令在提交前必须重新检查命令点映射、设备权限、能力和有效期，避免旧周期跨新版本越权执行。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    A["UR / 接口 / 技术专题"] --> B["参数全集去重"]
    B --> C["Bootstrap 与 Service 配置"]
    B --> D["模式 / 策略 / 设备配置"]
    C --> E["类型化 RuntimeConfig 与关联校验"]
    D --> E
    E --> F{"合法且能安全切换?"}
    F -->|是| G["周期边界原子生效"]
    F -->|否| H["旧版保持有效或要求重启"]
    G --> I["Common 返回生效 hash 与状态"]
```

<p class="figure-caption">图 11-1 配置数据归属、校验与生效</p>

## 11.4 类型化运行配置与装配契约

运行配置的源定义在 Configuration 数据模型中，EnergyManager 只消费完整闭包。配置对象必须可由明确结构编码、校验和比较规范化摘要；不得用自由 SQL、自由 JSON 或未经声明的动态字典替代正式字段。配置扩展须同时修改 Configuration 的服务类型、DTO、查询映射、数据库约束、Seed、CLI、契约生成及测试。

<p class="table-caption">表 11-6 运行配置对象的最小闭包</p>

| 对象 | 键与关联 | 编码必须包含的字段 | 约束 |
|---|---|---|---|
| `EnergyManagerRuntimeConfig.service` | `service_id`、`farm_id` | `enabled`、`bind_host`、`port`、`redis_endpoint`、`commander_endpoint`、`t_config_rpc`、`t_send`、`t_rpc`、`t_query`、`batch_size`、`stream_buffer_size`、`max_subscriptions` | 端口 1～65535、超时正有限、所有容量正整数；监听端口变化要求重启 |
| `control_modes` | `(service_id, control_mode)` | 模式持久使能、控制律、单一输入源、目标类型、周期、合法目标范围、有效期、各自控制律和滤波参数 | 每个启用模式一条有效配置；模式目标类型与通道匹配；禁用模式不占执行资源 |
| `allocation_policies` | `(service_id, control_mode, channel, direction)` | 策略种类、基准来源、容差、权重/优先级及适用的求解预算 | P/Q 和上下调各有独立策略；只允许已实现的策略，参数不得落在错误策略作用域 |
| `device_bindings` | `(service_id, device_id)` | 对象身份、型号/场站引用、P/Q dispatch policy、控制权要求、能力模型引用 | 设备属于同一场站，不复制 `inst_device`、`dev_model` 权威字段 |
| `point_bindings` | `(service_id, scope, device_id, point_role)` | 业务点身份、数据类型与单位、Redis 读取键、Commander 控制点映射及预期修订 | 必需测点唯一；读写点按方向区分；同一设备指令点不能混用于错误设备 |

**配置数据的物理归属：**Service 主参数归 `serv_energy_manager`；模式/策略参数应归相应 Service 受控配置对象；设备和点身份仍引用 `dev_/inst_/pt_` 权威源表。Configuration 应声明 EnergyManager 的 ServiceType、运行配置 oneof、专属 Service 物理表及受控关联，以便服务通过完整类型化配置启动；运行代码不得猜测字段归属。

<p class="table-caption">表 11-7 配置合法性、缺省与生效条件</p>

| 触发/输入 | 预期结果 | 验证依据 |
|---|---|---|
| 仅变更无关 Service 的配置 revision，内容 hash 未变化 | `RELOAD_UNCHANGED`；控制器状态、连接及在途请求不重建 | Common `GetServiceStatus` 的已生效 hash 一致 |
| 模式未选择的控制律/优化参数为空 | 可合法装配；不创建未使用算法实例 | 不因未启用扩展参数缺省而阻塞启动 |
| 模式已启用但合法域、参数类型、目标或点映射不闭合 | 拒绝全部候选配置，运行旧有效配置 | 不存在部分切换和虚假 READY |
| 设备控制授权不明或缺少写点映射 | 设备保持只读/不可下发，禁止推导默认控制权 | 设备参与状态与拒绝原因可订阅 |
| 新配置仅改变可热更算法系数 | 周期边界原子生效；新周期使用新 hash，旧周期按第 6.3.6 节提交前复核 | `EM-SC-018/030` |
| 新配置变更监听端口或无法安全转移的进程资源 | `RELOAD_RESTART_REQUIRED`，旧资源继续有效，不自动重启 | `EM-SC-018/028` |

### 11.4.1 配置序列化规则

Configuration 返回的 `EnergyManagerRuntimeConfig` 必须是 **编译期已定义的强类型 Protobuf 消息**，`GetConfigResponse.applied_config` 使用 Common 已定义的 `google.protobuf.Any` 封装该消息。`type_url`、service_id、farm_id、revision/hash 必须与当前进程和 Configuration 响应一致。禁止在 Common 中直接定义业务字段或使 Common 反向导入 `energy_manager.proto`。

`config_hash` 的规范化输入只包含本 Service 的有效业务配置与绑定对象；按照字段号及稳定对象键排序并采用确定性编码。全局无关 revision、查询时间戳和控制运行态不参与 hash。改变设备控制点或授权时必须使配置 hash 变化，并触发旧周期提交前检查。服务进程不得直接访问 SQLite 或持久化配置快照。

# 12. 测试与验收

**编码契约验收重点：**本章定义的 31 个场景和 50 条异常是功能验收分母；第 9.3.2 节新增的字段号、oneof/optional、错误映射及第 6.3.6 节 P/Q 并发仲裁，必须分别落入相应的模块、跨模块和端到端测试断言，不以 proto 生成成功代替行为验收。

## 12.1 测试目录与文件设计

按第 4 章 5 项 UC 和 31 项 SC 逐场景指定测试文件，`unit/` 只规定归属，不逐函数展开。每个场景文件可用参数化执行正常、异常、边界与恢复分支；不同 SC 不使用同一泛化文件代替完整验收。

```text
tests/
├── energy_manager/
│   ├── unit/                     # 单元测试按需设计，不展开
│   ├── uc_plant_control/
│   │   ├── test_001_agc_target.py
│   │   ├── test_002_avc_target.py
│   │   ├── test_003_frequency_inertia_events.py
│   │   ├── test_004_control_source.py
│   │   ├── test_005_control_laws.py
│   │   ├── test_006_wind_solar_capability.py
│   │   ├── test_007_pcs_svg_capability.py
│   │   ├── test_008_device_participation.py
│   │   ├── test_009_allocation_limits.py
│   │   ├── test_010_allocation_strategies.py
│   │   ├── test_011_pq_joint_feasibility.py
│   │   ├── test_012_invalid_input_data.py
│   │   ├── test_020_commander_uncertain_result.py
│   │   ├── test_021_capability_change_inflight.py
│   │   ├── test_022_agc_avc_full_chain.py
│   │   ├── test_023_hybrid_device_full_chain.py
│   │   └── test_030_cross_revision_snapshot.py
│   ├── uc_remote_management/
│   │   ├── test_013_control_enable.py
│   │   ├── test_014_remote_setpoint.py
│   │   └── test_027_rpc_authorization.py
│   ├── uc_control_monitoring/
│   │   ├── test_015_farm_subscription.py
│   │   ├── test_016_device_subscription.py
│   │   ├── test_017_slow_subscription.py
│   │   └── test_031_subscription_presence.py
│   ├── uc_configuration_apply/
│   │   ├── test_018_configuration_reload.py
│   │   ├── test_019_mapping_revision.py
│   │   └── test_026_cold_start_invalid_config.py
│   └── uc_service_recovery/
│       ├── test_024_steady_control_load.py
│       ├── test_025_external_dependency_failure.py
│       ├── test_028_process_restart_inflight.py
│       └── test_029_safe_shutdown.py
├── cross_module/
│   └── energy_manager_commander/
│       ├── test_command_submission.py
│       └── test_command_result_recovery.py
├── e2e/
│   ├── test_energy_manager_agc_avc_loop.py
│   └── test_energy_manager_hybrid_loop.py
├── tools/
└── fixtures/                     # 跨模块共用资源
```

<p class="table-caption">表 12-1 测试文件责任与场景</p>

| TC / 测试文件（相对 tests/energy_manager） | UC / SC | 输入与场景责任 | 外部依赖 |
|---|---|---|---|
| `EM-TC-001` · `uc_plant_control/test_001_agc_target.py` | `EM-UC-01` / `EM-SC-001` | 电厂接受 AGC 有功目标 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-002` · `uc_plant_control/test_002_avc_target.py` | `EM-UC-01` / `EM-SC-002` | 电厂接受 AVC 无功目标，有功控制同时运行 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-003` · `uc_plant_control/test_003_frequency_inertia_events.py` | `EM-UC-01` / `EM-SC-003` | 正常 AGC／AVC 期间发生一次调频和惯量事件 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-004` · `uc_plant_control/test_004_control_source.py` | `EM-UC-01` / `EM-SC-004` | 每模式唯一来源：gRPC、Redis 及模式支持时的内部计算；同时输入冲突、选定源过期及切换恢复 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-005` · `uc_plant_control/test_005_control_laws.py` | `EM-UC-01` / `EM-SC-005` | AGC、AVC 控制正常，控制律分别配置 Direct/P/PI/PID 的已支持组合 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-006` · `uc_plant_control/test_006_wind_solar_capability.py` | `EM-UC-01` / `EM-SC-006` | 风机/光伏实际出力和可用功率变化 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-007` · `uc_plant_control/test_007_pcs_svg_capability.py` | `EM-UC-01` / `EM-SC-007` | 储能 PCS 充放电及 SVG 无功调节 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-008` · `uc_plant_control/test_008_device_participation.py` | `EM-UC-01` / `EM-SC-008` | 样板机、固定控制、待机、外部接管及设备断连混合运行 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-009` · `uc_plant_control/test_009_allocation_limits.py` | `EM-UC-01` / `EM-SC-009` | 电厂目标可行或超出总能力 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-010` · `uc_plant_control/test_010_allocation_strategies.py` | `EM-UC-01` / `EM-SC-010` | 等功率、等增量、绝对／增量比例、优先级及 LP/QP 三项基础优化目标，覆盖 P/Q 双通道与上下调 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-011` · `uc_plant_control/test_011_pq_joint_feasibility.py` | `EM-UC-01` / `EM-SC-011` | 视在容量受限，P/Q 独立周期和动态能力边界同时变化 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-012` · `uc_plant_control/test_012_invalid_input_data.py` | `EM-UC-01` / `EM-SC-012` | 设备实时输入缺失、过期、坏质量、源时标重复或回退 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-013` · `uc_remote_management/test_013_control_enable.py` | `EM-UC-02` / `EM-SC-013` | 调度员远程启停控制功能或单机通道 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-014` · `uc_remote_management/test_014_remote_setpoint.py` | `EM-UC-02` / `EM-SC-014` | 调度员通过遥调发送绝对目标、增量及事件动作 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-015` · `uc_control_monitoring/test_015_farm_subscription.py` | `EM-UC-03` / `EM-SC-015` | 监控系统订阅全场逐轮控制数据 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-016` · `uc_control_monitoring/test_016_device_subscription.py` | `EM-UC-03` / `EM-SC-016` | 运维只查看一台或数台设备 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-017` · `uc_control_monitoring/test_017_slow_subscription.py` | `EM-UC-03` / `EM-SC-017` | 监控客户端断网、消费缓慢或订阅重连 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-018` · `uc_configuration_apply/test_018_configuration_reload.py` | `EM-UC-04` / `EM-SC-018` | 管理员修改控制增益、分配参数或设备配置 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-019` · `uc_configuration_apply/test_019_mapping_revision.py` | `EM-UC-04` / `EM-SC-019` | 设备控制点映射、Commander 修订号或控制权限发生变化 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-020` · `uc_plant_control/test_020_commander_uncertain_result.py` | `EM-UC-01` / `EM-SC-020` | Commander 异步执行、超时及重试 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-021` · `uc_plant_control/test_021_capability_change_inflight.py` | `EM-UC-01` / `EM-SC-021` | 设备故障或可用容量骤降时仍存在在途命令 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-022` · `uc_plant_control/test_022_agc_avc_full_chain.py` | `EM-UC-01` / `EM-SC-022` | 完整风机电厂 AGC／AVC 控制闭环 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-023` · `uc_plant_control/test_023_hybrid_device_full_chain.py` | `EM-UC-01` / `EM-SC-023` | 混合设备电厂双通道运行 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-024` · `uc_service_recovery/test_024_steady_control_load.py` | `EM-UC-05` / `EM-SC-024` | 标称规模长期控制与订阅负载 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-025` · `uc_service_recovery/test_025_external_dependency_failure.py` | `EM-UC-05` / `EM-SC-025` | Redis、Configuration、Commander 或 Gateway 在运行中临时不可用 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-026` · `uc_configuration_apply/test_026_cold_start_invalid_config.py` | `EM-UC-04` / `EM-SC-026` | 配置缺失及冷启动受控拒绝 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-027` · `uc_remote_management/test_027_rpc_authorization.py` | `EM-UC-02` / `EM-SC-027` | 配置接口鉴权及不支持语义 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-028` · `uc_service_recovery/test_028_process_restart_inflight.py` | `EM-UC-05` / `EM-SC-028` | 进程重启与在途控制恢复 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-029` · `uc_service_recovery/test_029_safe_shutdown.py` | `EM-UC-05` / `EM-SC-029` | 服务隔离及安全停机 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-030` · `uc_plant_control/test_030_cross_revision_snapshot.py` | `EM-UC-01` / `EM-SC-030` | 跨版本输入快照与分配一致性 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |
| `EM-TC-031` · `uc_control_monitoring/test_031_subscription_presence.py` | `EM-UC-03` / `EM-SC-031` | 订阅数据语义与边界 | EnergyManager 真实服务；相关依赖按测试工况隔离或接入 |

跨模块及 E2E 文件验证真实模块协同和实际控制反馈，不能将单模块 Mock 结果替代完整链路证据。模块私有 Fixture 就近设置，共享 Fixture 仅置 `tests/fixtures/`。

**定时与时效专项验收（融入原有场景，不新增 UC/SC 分母）：**

| 原有测试文件 | 输入／故障注入 | 验收断言 |
|---|---|---|
| `uc_plant_control/test_001_agc_target.py`、`test_002_avc_target.py` | 相邻控制时槽中高频重复目标更新；设置计算耗时小于、等于及大于配置周期 | 每个实例／模式／通道／时槽最多一次目标及分配；长周期跳槽、不补算，下一轮使用最新版本；记录 `missed_slots` 和 `deadline_missed` |
| `uc_plant_control/test_012_invalid_input_data.py` | 测点源时标不变、重复、倒退及跨过 `t_valid`；在状态槽之间撤销控制权 | 重复源时标不再滤波；源数据过期后立即阻断新提交，状态发布不能延长有效期；状态槽最多一次发布 |
| `uc_plant_control/test_020_commander_uncertain_result.py`、`test_021_capability_change_inflight.py` | 发送槽前后更新候选；网络延迟越过目标／设定值期限；Commander 返回 UNKNOWN | 同一 `t_send` 槽最多一次批量提交决策；过期候选不得提交；UNKNOWN 只以原请求 ID 查询，不盲发新 ID |
| `uc_configuration_apply/test_018_configuration_reload.py`、`uc_plant_control/test_030_cross_revision_snapshot.py` | 在旧周期计算中途 Reload 并缩短周期、收紧权限或变更测点映射 | 原槽不重入，新代际使用新配置；旧候选在提交前被拒绝或通过独立安全复核；无混合版本 |
| `uc_service_recovery/test_024_steady_control_load.py` | 持续负载、多周期计算超期、订阅背压与时槽错位 | 运行 1 个时槽至多一次；无历史队列积压，超时与跳槽计数准确，控制不因订阅而延迟 |

## 12.2 二维 Marker 及逐文件矩阵

<p class="table-caption">表 12-2 测试范围与目标 Marker 矩阵</p>

| 目标 / 范围 | `unit` | `module` | `cross_module` | `e2e` |
|---|---|---|---|---|
| `functional` | 纯控制律、分配数学断言 | 目标、能力、订阅、配置、指令等场景 | EnergyManager ↔ Commander、Configuration | 原始设备数据到实际控制回读 |
| `performance` | 算法内核性能（按需） | 单模块设备规模、周期时延、订阅背压 | 跨模块控制请求/响应容量 | 完整闭环容量与延迟 |
| `reliability` | 纯状态迁移（按需） | 输入中断、重启、配置失败与安全恢复 | 超时／未知结果与去重 | 真实链路故障与安全恢复 |

<p class="table-caption">表 12-3 逐场景测试文件 Marker</p>

| 测试文件 | 范围 | 目标 | 辅助属性及观察内容 |
|---|---|---|---|
| `test_001_agc_target.py` | `module` | `functional` | `real_service`；`EM-SC-001` 及异常/恢复分支 |
| `test_002_avc_target.py` | `module` | `functional` | `real_service`；`EM-SC-002` 及异常/恢复分支 |
| `test_003_frequency_inertia_events.py` | `module` | `functional` | `real_service`；`EM-SC-003` 及异常/恢复分支 |
| `test_004_control_source.py` | `module` | `functional` | `real_service`；`EM-SC-004` 及异常/恢复分支 |
| `test_005_control_laws.py` | `module` | `functional` | `real_service`；`EM-SC-005` 及异常/恢复分支 |
| `test_006_wind_solar_capability.py` | `module` | `functional` | `real_service`；`EM-SC-006` 及异常/恢复分支 |
| `test_007_pcs_svg_capability.py` | `module` | `functional` | `real_service`；`EM-SC-007` 及异常/恢复分支 |
| `test_008_device_participation.py` | `module` | `functional` | `real_service`；`EM-SC-008` 及异常/恢复分支 |
| `test_009_allocation_limits.py` | `module` | `functional` | `real_service`；`EM-SC-009` 及异常/恢复分支 |
| `test_010_allocation_strategies.py` | `module` | `functional` | `real_service`；`EM-SC-010` 及异常/恢复分支 |
| `test_011_pq_joint_feasibility.py` | `module` | `functional` | `real_service`；`EM-SC-011` 及异常/恢复分支 |
| `test_012_invalid_input_data.py` | `module` | `functional` | `fault_injection`；`EM-SC-012` 及异常/恢复分支 |
| `test_013_control_enable.py` | `module` | `functional` | `real_service`；`EM-SC-013` 及异常/恢复分支 |
| `test_014_remote_setpoint.py` | `module` | `functional` | `real_service`；`EM-SC-014` 及异常/恢复分支 |
| `test_015_farm_subscription.py` | `module` | `functional` | `real_service`；`EM-SC-015` 及异常/恢复分支 |
| `test_016_device_subscription.py` | `module` | `functional` | `real_service`；`EM-SC-016` 及异常/恢复分支 |
| `test_017_slow_subscription.py` | `module` | `reliability` | `fault_injection`；`EM-SC-017` 及异常/恢复分支 |
| `test_018_configuration_reload.py` | `module` | `functional` | `real_service`；`EM-SC-018` 及异常/恢复分支 |
| `test_019_mapping_revision.py` | `module` | `functional` | `real_service`；`EM-SC-019` 及异常/恢复分支 |
| `test_020_commander_uncertain_result.py` | `module` | `reliability` | `fault_injection`；`EM-SC-020` 及异常/恢复分支 |
| `test_021_capability_change_inflight.py` | `module` | `functional` | `fault_injection`；`EM-SC-021` 及异常/恢复分支 |
| `test_022_agc_avc_full_chain.py` | `module` | `functional` | `real_service`；`EM-SC-022` 及异常/恢复分支 |
| `test_023_hybrid_device_full_chain.py` | `module` | `functional` | `real_service`；`EM-SC-023` 及异常/恢复分支 |
| `test_024_steady_control_load.py` | `module` | `performance` | `real_service`；`EM-SC-024` 及异常/恢复分支 |
| `test_025_external_dependency_failure.py` | `module` | `reliability` | `fault_injection`；`EM-SC-025` 及异常/恢复分支 |
| `test_026_cold_start_invalid_config.py` | `module` | `functional` | `real_service`；`EM-SC-026` 及异常/恢复分支 |
| `test_027_rpc_authorization.py` | `module` | `functional` | `real_service`；`EM-SC-027` 及异常/恢复分支 |
| `test_028_process_restart_inflight.py` | `module` | `reliability` | `fault_injection`；`EM-SC-028` 及异常/恢复分支 |
| `test_029_safe_shutdown.py` | `module` | `reliability` | `fault_injection`；`EM-SC-029` 及异常/恢复分支 |
| `test_030_cross_revision_snapshot.py` | `module` | `functional` | `real_service`；`EM-SC-030` 及异常/恢复分支 |
| `test_031_subscription_presence.py` | `module` | `functional` | `real_service`；`EM-SC-031` 及异常/恢复分支 |
| `cross_module/energy_manager_commander/test_command_submission.py` | `cross_module` | `functional` | 真实双进程与 ACK/执行状态区分 |
| `cross_module/energy_manager_commander/test_command_result_recovery.py` | `cross_module` | `reliability` | 超时、UNKNOWN、幂等与安全重试 |
| `e2e/test_energy_manager_agc_avc_loop.py` | `e2e` | `functional` | `EM-SC-022`，真实采集与设备回读 |
| `e2e/test_energy_manager_hybrid_loop.py` | `e2e` | `functional` | `EM-SC-023`，混合设备双通道闭环 |

每个实际 pytest 参数化实例只能有一个范围 Marker 和一个目标 Marker；测试文件内如需混合目标，应拆分文件或按函数声明 Marker，不以文件级混合标记产生双目标。

## 12.3 测试用例设计

### 12.3.1 公共工况与测试数据

<p class="table-caption">表 12-4 测试公共输入与证据</p>

| 参数或资源 | 设计要求 | 获取及校验 |
|---|---|---|
| 场站、设备与型号 | 从测试 Configuration 正式设备集合读取，明确 ID、设备类型、控制点和单位 | 完整配置快照与 `config_hash` |
| 模式及目标 | 覆盖 AGC／AVC／PFR／INR／PVR 的合法输入和明确非法输入 | 请求原文、来源、有效期、事件 ID |
| 设备状态 | 包含测量、质量、有效期、可用能力、控制权、P/Q 联合限制 | 原始状态、源时间戳与周期快照 |
| Commander 结果 | 区分受理、逐条执行、`io_settled`、独立设备回读 | 原始 request_id/command_ids/设备点身份 |
| 故障注入 | 通过可恢复的输入、连接、依赖或进程故障改变条件 | 注入时间、持续、影响对象、解除时间 |
| 裁决证据 | 每轮对应 UR、UC、SC、TC、配置修订、输入和独立结果 | 生产 SHA、测试 SHA、依赖版本、时间窗与路径 |

所有测试数据以配置及专题契约为依据。若正式配置未冻结数值，则测试准备阶段给出可复算的具体工况并保存快照，不以随意固定功率值替代正式算法。

**独立可复算工况。**测试数据应由正式 Configuration 测试副本装配，不能通过绕过服务入口直接改写 EnergyManager 内存状态。以下固定数值仅用于 `EM-TC-009/010/011` 的确定性断言，不替代生产配置。

<p class="table-caption">表 12-5 三设备功率分配测试基准</p>

| 输入 | WT01 | WT02 | WT03 | 说明 |
|---|---:|---:|---:|---|
| `p_meas` / kW | 0 | 0 | 0 | 假定设备处于允许的起始功率；非所有设备类型均适用 |
| `p_min` / kW | 0 | 0 | 0 | 同时有效的能力下限 |
| `p_max` / kW | 400 | 350 | 250 | 同时有效的能力上限 |
| `q_meas` / kvar | 0 | 0 | 0 | 单通道测试不占用无功能力 |
| `p_owner`、质量 | EM / GOOD | EM / GOOD | EM / GOOD | 控制授权、状态与源时间均有效 |
| `dispatch_policy` | 参与 | 参与 | 参与 | 有功通道；其它状态按每项测试覆盖 |

该工况设置 `Direct`、有功上调策略为**增量比例**、权重为本轮上调余量，全部点源数据年龄为 0.1 s，测试 `t_valid=5 s`；功率比较容差取测试配置 `tau_p=0.01 kW`。该容差只用于数值计算验收，不允许任何设备越过自身安全上限。

<p class="table-caption">表 12-6 功率分配确定性断言</p>

| 场景 | 输入/注入 | 独立计算的预期结果 | 必须观察的行为 |
|---|---|---|---|
| 正常目标（`EM-TC-009`） | `p_agc_kw=900`，全部设备有效 | `p_set`=360、315、225 kW，总计 900 kW，未分配量 0 | 相同周期快照、各机边界、结果与提交身份一致 |
| 超能力目标（`EM-TC-009`） | `p_agc_kw=1200`，全部设备有效 | `p_set`=400、350、250 kW，总计 1000 kW，未分配量 200 kW | 报告能力不足，不宣称完全达到 1200 kW |
| 不可用设备（`EM-TC-008/009`） | WT03 撤销授权，目标 700 kW | WT01≈373.33、WT02≈326.67 kW；WT03 不生成新设定值 | 合计 700 kW，不向失权设备提交写入 |
| 联合能力（`EM-TC-011`） | 独立设备 `s_max=500 kVA`，已确认 P=400 kW，拟更新 Q=400 kvar，配置有功优先 | 当有效共同能力由视在功率圆限定时，Q 上界 300 kvar；新 Q 不得超过 300 kvar | 保留本轮 P 的可信占用，产生受限 Q 或明确拒绝，绝不以 `Q=400 kvar` 直接提交 |

故障注入记录至少包括注入位置、目标设备、起止时间、期望影响的周期、实际观察周期、解除方式。对于涉及重启/未知 I/O 的场景，必须记录原 `request_id` 与 Commander 独立查询结果；仅证明本模块日志写入不算控制闭环通过。


**指令来源选择测试（EM-TC-004）**：按 AGC、PFR、INR、AVC、PVR 的允许来源集合分别构造“选定来源有效／另一来源给出冲突目标／选定来源超时／来源配置变更”的输入组。断言本轮采纳的来源、控制目标、事件基准、有效性和拒绝原因；未选定来源的最新消息不得覆盖所选来源，失效时不得自动切源。对不支持内部计算的模式必须拒绝该配置。

**分配策略测试（EM-TC-010）**：分别构造等功率、等增量、绝对比例、增量比例、方向优先级、最小绝对调整量 LP、最小平方调整量 QP、负荷率均衡 QP；各策略覆盖上调／下调、参与设备触界、零权重、目标不可行和错误求解结果。给定固定设备区间和权重，依据 §10.2 独立计算目标函数与可行性，验证功率平衡、约束、求解状态和偏好；优化结果不得仅凭“有数值返回”判通过。

### 12.3.2 EM-TC-001 电厂接受 AGC 有功目标

<p class="table-caption">表 12-7 EM-TC-001 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-001`；`tests/energy_manager/uc_plant_control/test_001_agc_target.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 发送有效 AGC 绝对目标，先上调再下调，分别触发多轮控制 |
| 故障注入与边界输入 | 正常路径无故障；另按本场景给定的边界输入检查，未定义的故障不凭空注入 |
| 预期业务输出与断言 | UR-01 选择 AGC 并计算有功目标；UR-02 按已选上下调策略逐机分配；UR-04 提交有效单机指令；**验收：**目标计算可复算；每机设定值在有效区间；非参与贡献纳入平衡；未满足量与最终预计功率一致；实际回读另核。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.3 EM-TC-002 电厂接受 AVC 无功目标，有功控制同时运行

<p class="table-caption">表 12-8 EM-TC-002 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-002`；`tests/energy_manager/uc_plant_control/test_002_avc_target.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 发送合法无功目标，分别测试无功上调和下调；保持有功目标不变 |
| 故障注入与边界输入 | 正常路径无故障；另按本场景给定的边界输入检查，未定义的故障不凭空注入 |
| 预期业务输出与断言 | 无功模式独立计算及分配；逐机 Q 设定值生效；P 通道不因无功更新重复分配或错误替换；**验收：**P/Q 周期和目标相互独立，单机 P/Q 均处于共同可行能力范围。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.4 EM-TC-003 正常 AGC／AVC 期间发生一次调频和惯量事件

<p class="table-caption">表 12-9 EM-TC-003 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-003`；`tests/energy_manager/uc_plant_control/test_003_frequency_inertia_events.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 依次触发 PFR、INR，并依次退出；同时触发 PVR 再退出 |
| 故障注入与边界输入 | `E01`（UR-01-E04）：内部频率变化率计算遇到重复/倒退时标、滤波状态未初始化或无效采样；`E02`（UR-01-E05）：PFR、惯量或一次调压的动作状态缺失、冲突或事件标识不一致；`E03`（UR-01-E06）：PFR 兼容模式与绝对/增量输入不匹配，或同一事件重复输入；`E04`（UR-02-E01）：UR-01 本通道控制目标无效或已过期 |
| 预期业务输出与断言 | 有功惯量优先于 PFR，PFR 优先于 AGC；无功 PVR 优先于 AVC；退出后仅恢复仍有效目标；**验收：**每次切换模式、事件基准、目标及逐机输出一致；没有旧目标重复叠加或跨通道覆盖。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.5 EM-TC-004 调度源由配置明确为 gRPC 或 Redis

<p class="table-caption">表 12-10 EM-TC-004 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-004`；`tests/energy_manager/uc_plant_control/test_004_control_source.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 正确来源发送目标，另一来源同时发送冲突目标；再测试超时、乱序、重复事件 |
| 故障注入与边界输入 | `E01`（UR-01-E01）：AGC/AVC/PFR/INR/PVR 目标缺失、过期、坏质量，或来源与配置不符；`E02`（UR-01-E03）：控制目标为 NaN、无穷大、类型/单位不符，或增量缺少合法事件基准；`E03`（UR-01-E05）：PFR、惯量或一次调压的动作状态缺失、冲突或事件标识不一致；`E04`（UR-01-E08）：同一模式两个输入源同时出现不同目标；`E05`（UR-02-E01）：UR-01 本通道控制目标无效或已过期；`E06`（UR-05-E01）：遥调目标过期、乱序、来源冲突、类型/量纲非法或值非有限 |
| 预期业务输出与断言 | 仅受理配置来源的有效请求；过期和乱序拒绝，重复事件无额外增量；**验收：**不存在“最后写入者获胜”；无效目标不得继续生成有效新指令。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.6 EM-TC-005 AGC、AVC 控制正常，控制律分别配置 Direct/P/PI/PID 的已支持组合

<p class="table-caption">表 12-11 EM-TC-005 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-005`；`tests/energy_manager/uc_plant_control/test_005_control_laws.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 输入阶跃、斜坡、死区内变化和模式切换；切换不同控制律 |
| 故障注入与边界输入 | `E01`（UR-01-E02）：电厂有功、无功、电压或频率测量无效、时标回退；`E02`（UR-01-E07）：模式或控制律切换，原 PI/PID 积分状态不再适用 |
| 预期业务输出与断言 | 对选中控制律使用正确输入和内部状态，发生模式/算法切换时积分及滤波状态依规则处理；**验收：**结果满足所选控制律数学定义及限制；不出现不合理跳变、积分遗留或重复反馈补偿。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.7 EM-TC-006 风机/光伏实际出力和可用功率变化

<p class="table-caption">表 12-12 EM-TC-006 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-006`；`tests/energy_manager/uc_plant_control/test_006_wind_solar_capability.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 按时间推进风速、辐照、降额和设备报告能力；含报告无效时的模型降级 |
| 故障注入与边界输入 | `E01`（UR-03-E03）：实测功率、设定反馈与理论/可用功率相互矛盾；`E02`（UR-03-E06）：设备报告能力缺失、理论模型未标定或降额系数无效 |
| 预期业务输出与断言 | UR-03 更新理论/可用功率、滤波量及设备能力；UR-02 根据更新后的边界重新分配；**验收：**优先级和退化规则正确；不把旧能力作为新能力；每台设备状态及其时标可在订阅中核对。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.8 EM-TC-007 储能 PCS 充放电及 SVG 无功调节

<p class="table-caption">表 12-13 EM-TC-007 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-007`；`tests/energy_manager/uc_plant_control/test_007_pcs_svg_capability.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 修改 SOC、充放电限制、PCS 视在容量和 SVG 运行范围，分别请求正负 P/Q |
| 故障注入与边界输入 | `E01`（UR-02-E05）：任一设备分配上下限颠倒、共同可行能力为空或配置模型不成立；`E02`（UR-03-E06）：设备报告能力缺失、理论模型未标定或降额系数无效；`E03`（UR-03-E07）：设备 P-Q 可行域异常、共同可行矩形为空、容量预留与实际容量冲突 |
| 预期业务输出与断言 | PCS 正负 P 限制正确；SVG 不虚构可调有功；单机 P/Q 可行矩形按模型更新；**验收：**所有设定值属于实际保证可行域；不能将充电负功率误认为发电；容量降额正确。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.9 EM-TC-008 样板机、固定控制、待机、外部接管及设备断连混合运行

<p class="table-caption">表 12-14 EM-TC-008 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-008`；`tests/energy_manager/uc_plant_control/test_008_device_participation.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 分别切换各设备处置状态，调整全场目标 |
| 故障注入与边界输入 | `E01`（UR-02-E02）：不参与分配设备的预计功率贡献不可信；`E02`（UR-02-E04）：某设备故障、通信中断、失去控制权、退出调度或数据过期；`E03`（UR-02-E09）：控制点语义、功率计量位置或单位映射不一致，限发值无法推算实际贡献；`E04`（UR-03-E05）：设备运行故障、检修、通信异常、就地/外部控制或控制权状态未知 |
| 预期业务输出与断言 | 不参与设备仍按相应预计贡献计入功率平衡；可独立保留允许的另一通道；无控制权设备不写入；**验收：**全场未满足量和单机不参与原因正确；不向外部接管或不可控通道提交命令。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.10 EM-TC-009 电厂目标可行或超出总能力

<p class="table-caption">表 12-15 EM-TC-009 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-009`；`tests/energy_manager/uc_plant_control/test_009_allocation_limits.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 构造恰好可行、超上限、低于下限及零调节余量目标 |
| 故障注入与边界输入 | `E01`（UR-02-E02）：不参与分配设备的预计功率贡献不可信；`E02`（UR-02-E06）：目标超过当前总能力或可调余量为零；`E03`（UR-02-E07）：参与设备集合为空、权重全部为零、策略不支持当前工况 |
| 预期业务输出与断言 | 可行目标按策略收敛；不可行目标钳定在可实现边界并报告剩余功率；**验收：**功率平衡在容差内；不可行量明确且符号正确；无设备越限。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.11 EM-TC-010 四类分配策略及上下调策略投入

<p class="table-caption">表 12-16 EM-TC-010 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-010`；`tests/energy_manager/uc_plant_control/test_010_allocation_strategies.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 同一设备状态和目标依次选择等量、比例、优先级、优化；改变优先级/权重/约束 |
| 故障注入与边界输入 | `E01`（UR-02-E07）：参与设备集合为空、权重全部为零、策略不支持当前工况；`E02`（UR-02-E08）：优化器超时、数值失败或返回不可行/非可行解 |
| 预期业务输出与断言 | 使用所选策略，完整输出各机分配权重、优先级、候选值、激活边界及求解状态；**验收：**非优化策略结果独立复算；优化策略满足声明的目标与可行性判据；超时和不可行显式报告。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.12 EM-TC-011 视在容量受限，P/Q 独立周期和动态能力边界同时变化

<p class="table-caption">表 12-17 EM-TC-011 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-011`；`tests/energy_manager/uc_plant_control/test_011_pq_joint_feasibility.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | PCS 初始 P/Q 位于可行域，逐步收紧 $S_{i,\max}$ 或有功可用范围，交错触发 P/Q 分配 |
| 故障注入与边界输入 | `E01`（UR-02-E03）：计算过程中目标、设备能力、遥控许可或配置版本变化；`E02`（UR-02-E05）：任一设备分配上下限颠倒、共同可行能力为空或配置模型不成立；`E03`（UR-03-E04）：能力骤降且仍有旧指令或实际工作点可能超过新边界；`E04`（UR-03-E07）：设备 P-Q 可行域异常、共同可行矩形为空、容量预留与实际容量冲突；`E05`（UR-04-E06）：`io_settled=false`、执行状态未知或另一通道在途值可能造成冲突 |
| 预期业务输出与断言 | UR-03 构造同时可行能力区间；UR-02 各通道独立分配；UR-04 依过渡约束检查在途命令；**验收：**新旧值过渡均不超物理边界；不存在分别满足 P、Q 上限但合并后超容量的组合。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.13 EM-TC-012 设备实时输入缺失、过期、坏质量、源时标重复或回退

<p class="table-caption">表 12-18 EM-TC-012 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-012`；`tests/energy_manager/uc_plant_control/test_012_invalid_input_data.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 对部分关键点注入坏质量、迟到、重复时标、恢复新值 |
| 故障注入与边界输入 | `E01`（UR-01-E02）：电厂有功、无功、电压或频率测量无效、时标回退；`E02`（UR-01-E04）：内部频率变化率计算遇到重复/倒退时标、滤波状态未初始化或无效采样；`E03`（UR-02-E04）：某设备故障、通信中断、失去控制权、退出调度或数据过期；`E04`（UR-03-E01）：Redis 中断、设备测点持续未更新或质量为 BAD/UNCERTAIN 且不被质量规则允许；`E05`（UR-03-E02）：源时标重复、倒退、未来时间或不同测点采样不同步；`E06`（UR-03-E03）：实测功率、设定反馈与理论/可用功率相互矛盾；`E07`（UR-03-E08）：单机状态更新局部失败、设备型号测点映射缺失、单位/方向不一致 |
| 预期业务输出与断言 | 旧样本不刷新滤波；按设备/通道判定有效性及退化；能力不能确认时禁止不安全的下发；**验收：**无效数据不默认为零；能力/状态有效标记与原因正确；恢复后按新样本初始化/推进。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.14 EM-TC-013 调度员远程启停控制功能或单机通道

<p class="table-caption">表 12-19 EM-TC-013 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-02` / `EM-SC-013`；`tests/energy_manager/uc_remote_management/test_013_control_enable.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 逐项遥控整体、AGC/AVC/PFR/INR/PVR、单机 P/Q 运行使能；测试重复请求和重启 |
| 故障注入与边界输入 | `E01`（UR-04-E01）：目标过期、遥控禁用、设备控制权丧失或能力收紧；`E02`（UR-05-E02）：遥控禁用时仍存在 Commander 已受理指令；`E03`（UR-05-E07）：gRPC 无权限访问、遥控越过配置许可或设备控制权 |
| 预期业务输出与断言 | 运行使能仅收紧配置权限；禁用后不再产生对应新命令；服务及订阅保持可用；重启遵循启动授权策略；**验收：**无配置库副作用、无越权重新使能；在途命令仍真实跟踪；通道隔离正确。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.15 EM-TC-014 调度员通过遥调发送绝对目标、增量及事件动作

<p class="table-caption">表 12-20 EM-TC-014 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-02` / `EM-SC-014`；`tests/energy_manager/uc_remote_management/test_014_remote_setpoint.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 发送各支持模式的目标、动作起止和无效值；测试负值、非有限数、错误量纲和重复请求 |
| 故障注入与边界输入 | `E01`（UR-01-E01）：AGC/AVC/PFR/INR/PVR 目标缺失、过期、坏质量，或来源与配置不符；`E02`（UR-01-E03）：控制目标为 NaN、无穷大、类型/单位不符，或增量缺少合法事件基准；`E03`（UR-01-E06）：PFR 兼容模式与绝对/增量输入不匹配，或同一事件重复输入；`E04`（UR-05-E01）：遥调目标过期、乱序、来源冲突、类型/量纲非法或值非有限 |
| 预期业务输出与断言 | 接受合法且匹配配置来源的目标；非法目标拒绝；增量事件只计算一次；**验收：**目标模式、事件基准及输出可复算；`accepted` 不被误解释为设备执行成功。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.16 EM-TC-015 监控系统订阅全场逐轮控制数据

<p class="table-caption">表 12-21 EM-TC-015 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-03` / `EM-SC-015`；`tests/energy_manager/uc_control_monitoring/test_015_farm_subscription.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 订阅 `FARM` 的 P/Q，连续完成多个不同的控制周期及一次 Commander 异步执行 |
| 故障注入与边界输入 | `E01`（UR-05-E09）：订阅消费者缓慢、缓冲溢出、连接断开或重连；`E02`（UR-05-E10）：P/Q 轮次不同步，UR-04 异步结果迟到，或某轮 UR-01 未触发 UR-02 |
| 预期业务输出与断言 | 每轮推送实际全场输入、关键中间量、所有设备完整状态、单机候选/最终/实际提交值和关联执行更新；**验收：**逐台数量与设备配置一致，未参与设备不丢失；全部周期、计算周期及执行 ID 可关联；缺失不填零。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.17 EM-TC-016 运维只查看一台或数台设备

<p class="table-caption">表 12-22 EM-TC-016 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-03` / `EM-SC-016`；`tests/energy_manager/uc_control_monitoring/test_016_device_subscription.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 订阅 `DEVICE`，交替订阅 P、Q、两者，期间增删设备授权 |
| 故障注入与边界输入 | `E01`（UR-05-E07）：gRPC 无权限访问、遥控越过配置许可或设备控制权；`E02`（UR-05-E08）：`SubscribeControlData` 范围/设备 ID 不合法，或客户端缺少单机访问权限；`E03`（UR-05-E10）：P/Q 轮次不同步，UR-04 异步结果迟到，或某轮 UR-01 未触发 UR-02 |
| 预期业务输出与断言 | 推送同一轮电厂公共输入、指定设备的完整输入/中间量/输出，不重算全场总量；**验收：**不泄露非授权设备；订阅范围/通道过滤正确；本轮原始快照未被后来的设备状态覆盖。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.18 EM-TC-017 监控客户端断网、消费缓慢或订阅重连

<p class="table-caption">表 12-23 EM-TC-017 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-03` / `EM-SC-017`；`tests/energy_manager/uc_control_monitoring/test_017_slow_subscription.py` |
| Marker | `module` × `reliability` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 有限缓冲下停止客户端消费，恢复后重连并跨进程重启 |
| 故障注入与边界输入 | `E01`（UR-05-E09）：订阅消费者缓慢、缓冲溢出、连接断开或重连 |
| 预期业务输出与断言 | 正常控制不阻塞；序列号/缺口信息暴露丢失；重启后实例身份变化；**验收：**不无限堆积、不静默补历史、不把新实例周期与旧实例混淆。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.19 EM-TC-018 管理员修改控制增益、分配参数或设备配置

<p class="table-caption">表 12-24 EM-TC-018 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-04` / `EM-SC-018`；`tests/energy_manager/uc_configuration_apply/test_018_configuration_reload.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 经 Configuration `UpdateResources` 提交变更，在 Reload 前后分别调用 `GetConfig`/`GetServiceStatus` |
| 故障注入与边界输入 | `E01`（UR-01-E09）：配置更新后当前控制律或参数不合法；`E02`（UR-03-E08）：单机状态更新局部失败、设备型号测点映射缺失、单位/方向不一致；`E03`（UR-05-E03）：`GetConfig` 调用时服务尚无已生效配置；`E04`（UR-05-E04）：数据库配置修改成功但未 Reload，或新版需要重启才能安全生效；`E05`（UR-05-E05）：某通用 RPC 对特定服务不适用；`E06`（UR-05-E06）：Configuration Service 不可用，或 Reload 获取/校验失败 |
| 预期业务输出与断言 | Reload 前保持旧完整生效配置；显式 Reload 后原子切换或明确失败/重启要求；**验收：**数据库 revision 与生效 revision 区分正确；失败仍保留旧生效对象；无跨版本混合计算。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.20 EM-TC-019 设备控制点映射、Commander 修订号或控制权限发生变化

<p class="table-caption">表 12-25 EM-TC-019 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-04` / `EM-SC-019`；`tests/energy_manager/uc_configuration_apply/test_019_mapping_revision.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 先准备未下发/在途指令，再切换配置或撤销设备控制权 |
| 故障注入与边界输入 | `E01`（UR-02-E03）：计算过程中目标、设备能力、遥控许可或配置版本变化；`E02`（UR-03-E05）：设备运行故障、检修、通信异常、就地/外部控制或控制权状态未知；`E03`（UR-04-E01）：目标过期、遥控禁用、设备控制权丧失或能力收紧；`E04`（UR-04-E02）：设备/测点修订号与 `expected_revision` 不一致；`E05`（UR-04-E03）：指令类型、数值、单位或期限不符合 Commander 契约；`E06`（UR-04-E08）：Commander 安全闭锁、无授权、服务不可用 |
| 预期业务输出与断言 | UR-04 重新校验设备、点、修订号和权限；拒绝失效指令；已受理指令继续查询；**验收：**无旧修订写入、无非法通道写入、无错误的自动解锁或撤销承诺。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.21 EM-TC-020 Commander 异步执行、超时及重试

<p class="table-caption">表 12-26 EM-TC-020 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-020`；`tests/energy_manager/uc_plant_control/test_020_commander_uncertain_result.py` |
| Marker | `module` × `reliability` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 批量提交后制造请求响应丢失、部分单条执行失败、`io_settled=false` 等状态 |
| 故障注入与边界输入 | `E01`（UR-04-E03）：指令类型、数值、单位或期限不符合 Commander 契约；`E02`（UR-04-E04）：提交超时、网络中断或响应丢失，受理结果未知；`E03`（UR-04-E05）：批量被明确拒绝、部分单条执行失败；`E04`（UR-04-E06）：`io_settled=false`、执行状态未知或另一通道在途值可能造成冲突；`E05`（UR-04-E07）：EnergyManager 重启或本地执行记录丢失，无法确认在途指令；`E06`（UR-05-E02）：遥控禁用时仍存在 Commander 已受理指令；`E07`（UR-05-E10）：P/Q 轮次不同步，UR-04 异步结果迟到，或某轮 UR-01 未触发 UR-02 |
| 预期业务输出与断言 | 先查原 `request_id`，必要时在有效条件下原内容幂等重试；各条执行独立更新；**验收：**无重复物理副作用；原周期及请求 ID 关联正确；受理、完成、回读和实际功率响应明确区分。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.22 EM-TC-021 设备故障或可用容量骤降时仍存在在途命令

<p class="table-caption">表 12-27 EM-TC-021 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-021`；`tests/energy_manager/uc_plant_control/test_021_capability_change_inflight.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 下发后断开设备、压低能力或转移控制权，再形成新目标 |
| 故障注入与边界输入 | `E01`（UR-02-E03）：计算过程中目标、设备能力、遥控许可或配置版本变化；`E02`（UR-03-E04）：能力骤降且仍有旧指令或实际工作点可能超过新边界；`E03`（UR-03-E05）：设备运行故障、检修、通信异常、就地/外部控制或控制权状态未知；`E04`（UR-04-E01）：目标过期、遥控禁用、设备控制权丧失或能力收紧 |
| 预期业务输出与断言 | 失效新指令不再提交，旧指令状态保留；必要时重算分配，不能忽略跨周期冲突；**验收：**不越过新能力及设备控制权限；故障或未完成状态有明确诊断。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.23 EM-TC-022 完整风机电厂 AGC／AVC 控制闭环

<p class="table-caption">表 12-28 EM-TC-022 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-022`；`tests/energy_manager/uc_plant_control/test_022_agc_avc_full_chain.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | Data Generator 改变设备功率及状态；经实际采集/投递/Redis 进入 EnergyManager，再经 Commander/Gateway 写回设备 |
| 故障注入与边界输入 | `E01`（UR-02-E09）：控制点语义、功率计量位置或单位映射不一致，限发值无法推算实际贡献 |
| 预期业务输出与断言 | 实际测量变化进入 UR-03，目标计算及分配逐轮发生，设备收到逐台有效控制指令，采集回读更新；**验收：**输入、周期计算、Commander 结果、实际 Gateway/设备控制点及新回读可由不同观测源交叉验证；无核心链路 Mock。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.24 EM-TC-023 混合设备电厂双通道运行

<p class="table-caption">表 12-29 EM-TC-023 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-023`；`tests/energy_manager/uc_plant_control/test_023_hybrid_device_full_chain.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 风机、光伏、储能 PCS、SVG 在不同工况下联合供给 P/Q；同时切换目标和设备运行状态 |
| 故障注入与边界输入 | 正常路径无故障；另按本场景给定的边界输入检查，未定义的故障不凭空注入 |
| 预期业务输出与断言 | 依据类型和共同能力构造可行区间；P/Q 独立调度、分配与执行，逐机可追踪；**验收：**正负 P、Q、容量及设备策略均正确；真实指令与回读关联；不将 P/Q 独立分配误判为物理完全解耦。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.25 EM-TC-024 标称规模长期控制与订阅负载

<p class="table-caption">表 12-30 EM-TC-024 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-05` / `EM-SC-024`；`tests/energy_manager/uc_service_recovery/test_024_steady_control_load.py` |
| Marker | `module` × `performance` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 按投运规模持续产生真实测量、控制目标及设备反馈；并发订阅全场和单机数据 |
| 故障注入与边界输入 | `E01`（UR-05-E09）：订阅消费者缓慢、缓冲溢出、连接断开或重连 |
| 预期业务输出与断言 | 控制调度持续、指令按契约执行，订阅负载不会破坏主循环；**验收：**见 §12.4 的周期、时延、积压、数据缺口、资源及持续运行判据。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.26 EM-TC-025 Redis、Configuration、Commander 或 Gateway 在运行中临时不可用

<p class="table-caption">表 12-31 EM-TC-025 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-05` / `EM-SC-025`；`tests/energy_manager/uc_service_recovery/test_025_external_dependency_failure.py` |
| Marker | `module` × `reliability` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 分别断开/恢复单一外部依赖，观察控制及订阅 |
| 故障注入与边界输入 | `E01`（UR-03-E01）：Redis 中断、设备测点持续未更新或质量为 BAD/UNCERTAIN 且不被质量规则允许；`E02`（UR-04-E04）：提交超时、网络中断或响应丢失，受理结果未知；`E03`（UR-04-E07）：EnergyManager 重启或本地执行记录丢失，无法确认在途指令；`E04`（UR-04-E08）：Commander 安全闭锁、无授权、服务不可用；`E05`（UR-05-E06）：Configuration Service 不可用，或 Reload 获取/校验失败；`E06`（UR-06-E02）：依赖不可达；`E07`（UR-06-E04）：依赖不可达；`E08`（UR-06-E06）：依赖不可达 |
| 预期业务输出与断言 | 配置断开时保持既有有效配置；输入过期时停止不安全输出；Commander 故障不导致未知请求盲重发；恢复受控；**验收：**故障期间无未授权或不可确认指令，恢复后数据时标、配置和在途命令一致；故障有可追踪事件。 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.27 EM-TC-026 配置缺失及冷启动受控拒绝

<p class="table-caption">表 12-32 EM-TC-026 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-04` / `EM-SC-026`；`tests/energy_manager/uc_configuration_apply/test_026_cold_start_invalid_config.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 启动 EnergyManager，并在配置修复后重启 |
| 故障注入与边界输入 | `E01`（UR-06-E01）：配置无效或权限失效；`E02`（UR-06-E02）：依赖不可达；`E03`（UR-06-E03）：关闭期限耗尽且存在未结束责任；`E04`（UR-06-E04）：依赖不可达；`E05`（UR-06-E05）：存在无法确认的旧 I/O 或控制权；`E06`（UR-06-E06）：依赖不可达 |
| 预期业务输出与断言 | 启动期不进入 READY，不产生任何设备写入；修复后以完整配置初始化；**验收证据：**日志、Common 状态、Configuration 查询、设备侧无写入；修复后身份与配置 hash 一致。覆盖 UR-01～05 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.28 EM-TC-027 配置接口鉴权及不支持语义

<p class="table-caption">表 12-33 EM-TC-027 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-02` / `EM-SC-027`；`tests/energy_manager/uc_remote_management/test_027_rpc_authorization.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 对通用和专用 RPC 进行授权/拒绝请求，并检查非适用服务的返回 |
| 故障注入与边界输入 | 正常路径无故障；另按本场景给定的边界输入检查，未定义的故障不凭空注入 |
| 预期业务输出与断言 | 未授权拒绝，状态与设备命令无变化；GetConfig 仅返回实际生效配置；**验收证据：**gRPC 错误码、GetCapabilities、原生效 revision/hash 和未写入证据。覆盖 UR-05 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.29 EM-TC-028 进程重启与在途控制恢复

<p class="table-caption">表 12-34 EM-TC-028 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-05` / `EM-SC-028`；`tests/energy_manager/uc_service_recovery/test_028_process_restart_inflight.py` |
| Marker | `module` × `reliability` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 在提交后/执行结果前停止并重新启动 EnergyManager |
| 故障注入与边界输入 | `E01`（UR-06-E01）：配置无效或权限失效；`E02`（UR-06-E02）：依赖不可达；`E03`（UR-06-E03）：关闭期限耗尽且存在未结束责任；`E04`（UR-06-E04）：依赖不可达；`E05`（UR-06-E05）：存在无法确认的旧 I/O 或控制权；`E06`（UR-06-E06）：依赖不可达 |
| 预期业务输出与断言 | 重启后不能将内存丢失视为执行终结；按 Commander 证据及现场回读重新判定可控性；**验收证据：**原 request_id/command_ids、Commander 状态、设备实际写入记录、恢复安全判据。覆盖 UR-03～05 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.30 EM-TC-029 服务隔离及安全停机

<p class="table-caption">表 12-35 EM-TC-029 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-05` / `EM-SC-029`；`tests/energy_manager/uc_service_recovery/test_029_safe_shutdown.py` |
| Marker | `module` × `reliability` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 关闭控制使能、SIGTERM 停机并按部署重启 |
| 故障注入与边界输入 | `E01`（UR-06-E01）：配置无效或权限失效；`E02`（UR-06-E03）：关闭期限耗尽且存在未结束责任；`E03`（UR-06-E05）：存在无法确认的旧 I/O 或控制权 |
| 预期业务输出与断言 | 停止新控制请求，已受理请求结果按真实证据追踪；释放流和依赖资源；**验收证据：**停止/恢复时序、Commander 命令终局、设备读回、订阅结束原因。覆盖 UR-01、04、05 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.31 EM-TC-030 跨版本输入快照与分配一致性

<p class="table-caption">表 12-36 EM-TC-030 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-01` / `EM-SC-030`；`tests/energy_manager/uc_plant_control/test_030_cross_revision_snapshot.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 控制计算期间更新设备能力/权限与配置；记录多个连续周期 |
| 故障注入与边界输入 | 正常路径无故障；另按本场景给定的边界输入检查，未定义的故障不凭空注入 |
| 预期业务输出与断言 | 每轮输入、算法版本、设备能力版本及最终输出来自一份一致快照；旧结果不能覆盖新结果；**验收证据：**流式周期原始快照、revision/hash、各轮设定值、Commander 请求、设备反馈。覆盖 UR-01～05 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.32 EM-TC-031 订阅数据语义与边界

<p class="table-caption">表 12-37 EM-TC-031 测试用例规格</p>

| 字段 | 设计内容 |
|---|---|
| 用例与测试文件 | `EM-UC-03` / `EM-SC-031`；`tests/energy_manager/uc_control_monitoring/test_031_subscription_presence.py` |
| Marker | `module` × `functional` |
| 前置条件 | EnergyManager 以完整有效配置启动；相关控制通道、参与设备、权限和测试输入源根据本场景准备；记录实际 `config_hash` 和服务状态 |
| 输入、操作与工况 | 订阅 FARM/DEVICE；制造差异化数据缺口并触发异步执行更新 |
| 故障注入与边界输入 | 正常路径无故障；另按本场景给定的边界输入检查，未定义的故障不凭空注入 |
| 预期业务输出与断言 | 每类字段状态与实际数据区分明确；未产生分配时不虚构单机分配值；**验收证据：**原始 protobuf 流、序列、字段 presence/有效性、周期/请求 ID。覆盖 UR-03～05 |
| 观察及证据 | 周期 ID、通道、设备全量状态与控制输入快照；逐机最终设定值或拒绝原因；若下发则追加请求、执行及独立回读 |
| 恢复与终止条件 | 解除注入故障并提供新的有效输入或配置；验证恢复后不沿用陈旧快照、旧权限及 UNKNOWN 结果；不适用恢复时明确标记 |

### 12.3.33 异常分支、故障注入与断言明细

每个 `EM-SC-xxx-Eyy` 都是对应场景 TC 文件内独立可辨的参数化分支。下表为异常分母，不允许仅运行正常路径便宣称该场景 TC 通过。

<p class="table-caption">表 12-38 原始异常到测试文件及分支的追溯</p>

| UR 异常 / 场景分支 | 测试文件 | 输入或故障注入 | 预期结果及恢复判据 |
|---|---|---|---|
| `UR-01-E01` / `EM-SC-004-E01` | `test_004_control_source.py` | AGC/AVC/PFR/INR/PVR 目标缺失、过期、坏质量，或来源与配置不符 | 拒绝该目标参与模式选择；保留原始异常记录和来源，不把缺失目标当成零指令；不再生成基于该目标的新有效控制输出；仅允许按优先级选用**另一已授权且仍有效**的控制模式；新目标有效后重新计算 |
| `UR-01-E01` / `EM-SC-014-E01` | `test_014_remote_setpoint.py` | AGC/AVC/PFR/INR/PVR 目标缺失、过期、坏质量，或来源与配置不符 | 拒绝该目标参与模式选择；保留原始异常记录和来源，不把缺失目标当成零指令；不再生成基于该目标的新有效控制输出；仅允许按优先级选用**另一已授权且仍有效**的控制模式；新目标有效后重新计算 |
| `UR-01-E02` / `EM-SC-005-E01` | `test_005_control_laws.py` | 电厂有功、无功、电压或频率测量无效、时标回退 | 按所选算法的必需输入逐项判定；不采用最后一次历史值冒充实时值；依赖该输入的通道本轮输出无效；不依赖该量的通道可继续；收到新有效样本后按滤波初始化或状态恢复规则重新计算 |
| `UR-01-E02` / `EM-SC-012-E01` | `test_012_invalid_input_data.py` | 电厂有功、无功、电压或频率测量无效、时标回退 | 按所选算法的必需输入逐项判定；不采用最后一次历史值冒充实时值；依赖该输入的通道本轮输出无效；不依赖该量的通道可继续；收到新有效样本后按滤波初始化或状态恢复规则重新计算 |
| `UR-01-E03` / `EM-SC-004-E02` | `test_004_control_source.py` | 控制目标为 NaN、无穷大、类型/单位不符，或增量缺少合法事件基准 | 拒绝目标或本轮计算；不得将非法数值传递至 UR-02；相应目标无效；获得类型正确、事件基准明确的输入后恢复 |
| `UR-01-E03` / `EM-SC-014-E02` | `test_014_remote_setpoint.py` | 控制目标为 NaN、无穷大、类型/单位不符，或增量缺少合法事件基准 | 拒绝目标或本轮计算；不得将非法数值传递至 UR-02；相应目标无效；获得类型正确、事件基准明确的输入后恢复 |
| `UR-01-E04` / `EM-SC-003-E01` | `test_003_frequency_inertia_events.py` | 内部频率变化率计算遇到重复/倒退时标、滤波状态未初始化或无效采样 | 停止基于该数据更新 RoCoF，禁止触发无依据的惯量动作；惯量目标无效；连续有效的新采样满足算法初始化要求后恢复 |
| `UR-01-E04` / `EM-SC-012-E02` | `test_012_invalid_input_data.py` | 内部频率变化率计算遇到重复/倒退时标、滤波状态未初始化或无效采样 | 停止基于该数据更新 RoCoF，禁止触发无依据的惯量动作；惯量目标无效；连续有效的新采样满足算法初始化要求后恢复 |
| `UR-01-E05` / `EM-SC-003-E02` | `test_003_frequency_inertia_events.py` | PFR、惯量或一次调压的动作状态缺失、冲突或事件标识不一致 | 标记动作判定不可信；禁止凭无效动作状态触发快速模式；保留事件诊断；仅在可证明另一模式满足使能、来源和时效条件时切换；否则相应输出无效；动作和事件状态恢复一致后重新判定 |
| `UR-01-E05` / `EM-SC-004-E03` | `test_004_control_source.py` | PFR、惯量或一次调压的动作状态缺失、冲突或事件标识不一致 | 标记动作判定不可信；禁止凭无效动作状态触发快速模式；保留事件诊断；仅在可证明另一模式满足使能、来源和时效条件时切换；否则相应输出无效；动作和事件状态恢复一致后重新判定 |
| `UR-01-E06` / `EM-SC-003-E03` | `test_003_frequency_inertia_events.py` | PFR 兼容模式与绝对/增量输入不匹配，或同一事件重复输入 | 对模式 0/2 要求绝对目标；对重复事件应用幂等处理，不重新锁定 $P_0$ 或重复累加增量；未满足契约时不生成新有效目标；输入语义、模式和事件状态匹配后恢复 |
| `UR-01-E06` / `EM-SC-014-E03` | `test_014_remote_setpoint.py` | PFR 兼容模式与绝对/增量输入不匹配，或同一事件重复输入 | 对模式 0/2 要求绝对目标；对重复事件应用幂等处理，不重新锁定 $P_0$ 或重复累加增量；未满足契约时不生成新有效目标；输入语义、模式和事件状态匹配后恢复 |
| `UR-01-E07` / `EM-SC-005-E02` | `test_005_control_laws.py` | 模式或控制律切换，原 PI/PID 积分状态不再适用 | 按算法契约冻结、重置或无扰切换控制器状态；禁止沿用其他模式的积分记忆；如无法安全完成状态转换，本轮目标无效并报告；转换完成且输入有效后恢复 |
| `UR-01-E08` / `EM-SC-004-E04` | `test_004_control_source.py` | 同一模式两个输入源同时出现不同目标 | 只采用该模式配置指定的唯一来源；未授权来源不参与运算，不按到达顺序覆盖；原合法来源有效则正常计算；合法来源失效时按模式状态机判定，不隐式切换到另一来源 |
| `UR-01-E09` / `EM-SC-018-E01` | `test_018_configuration_reload.py` | 配置更新后当前控制律或参数不合法 | 原生效配置不得被部分替换；相关计算保持旧有效配置或进入受控禁用状态，由 UR-05 报告 Reload 失败；不得产生混合版本目标；合法配置经原子加载且授权有效后恢复 |
| `UR-02-E01` / `EM-SC-003-E04` | `test_003_frequency_inertia_events.py` | UR-01 本通道控制目标无效或已过期 | 不启动该通道常规分配，不沿用上轮目标生成新设定值；本轮该通道单机 `set` 无效；另一通道按自身有效性独立运行；新有效目标到达后重新分配 |
| `UR-02-E01` / `EM-SC-004-E05` | `test_004_control_source.py` | UR-01 本通道控制目标无效或已过期 | 不启动该通道常规分配，不沿用上轮目标生成新设定值；本轮该通道单机 `set` 无效；另一通道按自身有效性独立运行；新有效目标到达后重新分配 |
| `UR-02-E02` / `EM-SC-008-E01` | `test_008_device_participation.py` | 不参与分配设备的预计功率贡献不可信 | 不把缺失贡献当成零；先检查能否依据受控有效数据取得可信贡献；无法证明全场功率平衡时，该通道本轮分配结果无效，并报告不确定项；贡献重新可信后恢复 |
| `UR-02-E02` / `EM-SC-009-E01` | `test_009_allocation_limits.py` | 不参与分配设备的预计功率贡献不可信 | 不把缺失贡献当成零；先检查能否依据受控有效数据取得可信贡献；无法证明全场功率平衡时，该通道本轮分配结果无效，并报告不确定项；贡献重新可信后恢复 |
| `UR-02-E03` / `EM-SC-011-E01` | `test_011_pq_joint_feasibility.py` | 计算过程中目标、设备能力、遥控许可或配置版本变化 | 当前快照结果标记失效；按新版本重新计算，防止旧周期完成后覆盖新周期；UR-04 不得提交旧权限/旧能力下的 `set`；完成新快照计算并通过校验后恢复 |
| `UR-02-E03` / `EM-SC-019-E01` | `test_019_mapping_revision.py` | 计算过程中目标、设备能力、遥控许可或配置版本变化 | 当前快照结果标记失效；按新版本重新计算，防止旧周期完成后覆盖新周期；UR-04 不得提交旧权限/旧能力下的 `set`；完成新快照计算并通过校验后恢复 |
| `UR-02-E03` / `EM-SC-021-E01` | `test_021_capability_change_inflight.py` | 计算过程中目标、设备能力、遥控许可或配置版本变化 | 当前快照结果标记失效；按新版本重新计算，防止旧周期完成后覆盖新周期；UR-04 不得提交旧权限/旧能力下的 `set`；完成新快照计算并通过校验后恢复 |
| `UR-02-E04` / `EM-SC-008-E02` | `test_008_device_participation.py` | 某设备故障、通信中断、失去控制权、退出调度或数据过期 | 从相应通道参与集合移除；依据 UR-03 状态及特殊设备规则重算全场贡献；该设备禁止未经许可的写入；其余设备按新快照重分配；设备状态、权限和能力重新有效后才恢复参与 |
| `UR-02-E04` / `EM-SC-012-E03` | `test_012_invalid_input_data.py` | 某设备故障、通信中断、失去控制权、退出调度或数据过期 | 从相应通道参与集合移除；依据 UR-03 状态及特殊设备规则重算全场贡献；该设备禁止未经许可的写入；其余设备按新快照重分配；设备状态、权限和能力重新有效后才恢复参与 |
| `UR-02-E05` / `EM-SC-007-E01` | `test_007_pcs_svg_capability.py` | 任一设备分配上下限颠倒、共同可行能力为空或配置模型不成立 | 剔除不能安全参与的通道/设备，并重新计算剩余设备边界；必要时中止该通道本轮分配；不向异常设备生成超界设定值；新可信 UR-03 能力和合法配置生效后恢复 |
| `UR-02-E05` / `EM-SC-011-E02` | `test_011_pq_joint_feasibility.py` | 任一设备分配上下限颠倒、共同可行能力为空或配置模型不成立 | 剔除不能安全参与的通道/设备，并重新计算剩余设备边界；必要时中止该通道本轮分配；不向异常设备生成超界设定值；新可信 UR-03 能力和合法配置生效后恢复 |
| `UR-02-E06` / `EM-SC-009-E02` | `test_009_allocation_limits.py` | 目标超过当前总能力或可调余量为零 | 求最近的可实现目标，明确计算剩余量和激活边界；不放松物理及策略限制；可行单机设定值允许输出，并报告明确的未满足功率；无法形成任何合法设定值则全通道无效；目标/能力改变后重算 |
| `UR-02-E07` / `EM-SC-009-E03` | `test_009_allocation_limits.py` | 参与设备集合为空、权重全部为零、策略不支持当前工况 | 按策略契约采用显式允许的确定性降级，或报告计算不可行；禁止悄然切换策略；可行且有明确降级规则才输出；否则本轮该通道无有效设定值；有效参与集合与策略恢复后重算 |
| `UR-02-E07` / `EM-SC-010-E01` | `test_010_allocation_strategies.py` | 参与设备集合为空、权重全部为零、策略不支持当前工况 | 按策略契约采用显式允许的确定性降级，或报告计算不可行；禁止悄然切换策略；可行且有明确降级规则才输出；否则本轮该通道无有效设定值；有效参与集合与策略恢复后重算 |
| `UR-02-E08` / `EM-SC-010-E02` | `test_010_allocation_strategies.py` | 优化器超时、数值失败或返回不可行/非可行解 | 丢弃未验证结果；可使用经同一新快照校验的安全可行候选，不得声称最优；如无可行候选则输出无效并记录求解状态；配置算法或设备条件修复后重试新轮次 |
| `UR-02-E09` / `EM-SC-008-E03` | `test_008_device_participation.py` | 控制点语义、功率计量位置或单位映射不一致，限发值无法推算实际贡献 | 拒绝不明确的转换，或明确记录保守预计量及其不确定性；不把限发上限等同实测功率；无法确认安全和功率平衡时不生成有效设定值；映射及预测模型核验后恢复 |
| `UR-02-E09` / `EM-SC-022-E01` | `test_022_agc_avc_full_chain.py` | 控制点语义、功率计量位置或单位映射不一致，限发值无法推算实际贡献 | 拒绝不明确的转换，或明确记录保守预计量及其不确定性；不把限发上限等同实测功率；无法确认安全和功率平衡时不生成有效设定值；映射及预测模型核验后恢复 |
| `UR-03-E01` / `EM-SC-012-E04` | `test_012_invalid_input_data.py` | Redis 中断、设备测点持续未更新或质量为 BAD/UNCERTAIN 且不被质量规则允许 | 保留最后观测值供诊断；源时标超过有效期即撤销依赖该点的有效标志；相关控制权或能力无法确认时将对应通道标为不可控；恢复新有效样本后重新构造状态，不沿用过期授权 |
| `UR-03-E01` / `EM-SC-025-E01` | `test_025_external_dependency_failure.py` | Redis 中断、设备测点持续未更新或质量为 BAD/UNCERTAIN 且不被质量规则允许 | 保留最后观测值供诊断；源时标超过有效期即撤销依赖该点的有效标志；相关控制权或能力无法确认时将对应通道标为不可控；恢复新有效样本后重新构造状态，不沿用过期授权 |
| `UR-03-E02` / `EM-SC-012-E05` | `test_012_invalid_input_data.py` | 源时标重复、倒退、未来时间或不同测点采样不同步 | 重复样本不再次滤波；乱序样本不得覆盖最新状态；时间不可信时标记相关数据无效；状态快照携带逐点源时标及质量；时标重新可信后按规则初始化或推进滤波 |
| `UR-03-E03` / `EM-SC-006-E01` | `test_006_wind_solar_capability.py` | 实测功率、设定反馈与理论/可用功率相互矛盾 | 各量保持独立，记录不一致诊断，不拿 `fb` 替代 `meas` 或用限发值替代 `avail`；仅保留能够独立证明有效的派生量及通道；测点/模型一致性恢复后重算 |
| `UR-03-E03` / `EM-SC-012-E06` | `test_012_invalid_input_data.py` | 实测功率、设定反馈与理论/可用功率相互矛盾 | 各量保持独立，记录不一致诊断，不拿 `fb` 替代 `meas` 或用限发值替代 `avail`；仅保留能够独立证明有效的派生量及通道；测点/模型一致性恢复后重算 |
| `UR-03-E04` / `EM-SC-011-E03` | `test_011_pq_joint_feasibility.py` | 能力骤降且仍有旧指令或实际工作点可能超过新边界 | 使用 D3 未完成指令及可信回读形成过渡可行性约束，立即通知 UR-04 取消旧待发许可；无法证明安全过渡时锁定相关通道，不以写入新目标等同设备已安全；按设备契约完成受控恢复并取得新有效回读后重算 |
| `UR-03-E04` / `EM-SC-021-E02` | `test_021_capability_change_inflight.py` | 能力骤降且仍有旧指令或实际工作点可能超过新边界 | 使用 D3 未完成指令及可信回读形成过渡可行性约束，立即通知 UR-04 取消旧待发许可；无法证明安全过渡时锁定相关通道，不以写入新目标等同设备已安全；按设备契约完成受控恢复并取得新有效回读后重算 |
| `UR-03-E05` / `EM-SC-008-E04` | `test_008_device_participation.py` | 设备运行故障、检修、通信异常、就地/外部控制或控制权状态未知 | 按实际设备许可独立撤销 P/Q 相应控制授权，及时通知 UR-02/04；停止对无权通道生成新的有效控制许可；故障解除且设备反馈及控制权重新证明有效后恢复 |
| `UR-03-E05` / `EM-SC-019-E02` | `test_019_mapping_revision.py` | 设备运行故障、检修、通信异常、就地/外部控制或控制权状态未知 | 按实际设备许可独立撤销 P/Q 相应控制授权，及时通知 UR-02/04；停止对无权通道生成新的有效控制许可；故障解除且设备反馈及控制权重新证明有效后恢复 |
| `UR-03-E05` / `EM-SC-021-E03` | `test_021_capability_change_inflight.py` | 设备运行故障、检修、通信异常、就地/外部控制或控制权状态未知 | 按实际设备许可独立撤销 P/Q 相应控制授权，及时通知 UR-02/04；停止对无权通道生成新的有效控制许可；故障解除且设备反馈及控制权重新证明有效后恢复 |
| `UR-03-E06` / `EM-SC-006-E02` | `test_006_wind_solar_capability.py` | 设备报告能力缺失、理论模型未标定或降额系数无效 | 仅在已验证模型与合法输入完整时按模型估算；否则将相应理论/可用/能力有效标志置假；不采用额定功率作为无依据的可用功率；可信报告或模型输入恢复后重新计算 |
| `UR-03-E06` / `EM-SC-007-E02` | `test_007_pcs_svg_capability.py` | 设备报告能力缺失、理论模型未标定或降额系数无效 | 仅在已验证模型与合法输入完整时按模型估算；否则将相应理论/可用/能力有效标志置假；不采用额定功率作为无依据的可用功率；可信报告或模型输入恢复后重新计算 |
| `UR-03-E07` / `EM-SC-007-E03` | `test_007_pcs_svg_capability.py` | 设备 P-Q 可行域异常、共同可行矩形为空、容量预留与实际容量冲突 | 不发布伪造的可用矩形；记录物理域及违反的约束，阻止相关通道扩大能力；无可信共同能力时禁止依赖该能力的常规分配与写入；新设备能力及配置重新验证后恢复 |
| `UR-03-E07` / `EM-SC-011-E04` | `test_011_pq_joint_feasibility.py` | 设备 P-Q 可行域异常、共同可行矩形为空、容量预留与实际容量冲突 | 不发布伪造的可用矩形；记录物理域及违反的约束，阻止相关通道扩大能力；无可信共同能力时禁止依赖该能力的常规分配与写入；新设备能力及配置重新验证后恢复 |
| `UR-03-E08` / `EM-SC-012-E07` | `test_012_invalid_input_data.py` | 单机状态更新局部失败、设备型号测点映射缺失、单位/方向不一致 | 不发布混合版本的有效状态；对受影响设备/字段报告配置或转换错误；其余设备继续更新；修复映射并完成合法配置加载后重新建立受影响设备状态 |
| `UR-03-E08` / `EM-SC-018-E02` | `test_018_configuration_reload.py` | 单机状态更新局部失败、设备型号测点映射缺失、单位/方向不一致 | 不发布混合版本的有效状态；对受影响设备/字段报告配置或转换错误；其余设备继续更新；修复映射并完成合法配置加载后重新建立受影响设备状态 |
| `UR-04-E01` / `EM-SC-013-E01` | `test_013_control_enable.py` | 目标过期、遥控禁用、设备控制权丧失或能力收紧 | 立即停止新的提交和重试，旧待发指令失效；既有已受理请求继续跟踪；不承诺撤销已受理写入；重新获得有效授权、新目标和安全可行区间后恢复 |
| `UR-04-E01` / `EM-SC-019-E03` | `test_019_mapping_revision.py` | 目标过期、遥控禁用、设备控制权丧失或能力收紧 | 立即停止新的提交和重试，旧待发指令失效；既有已受理请求继续跟踪；不承诺撤销已受理写入；重新获得有效授权、新目标和安全可行区间后恢复 |
| `UR-04-E01` / `EM-SC-021-E04` | `test_021_capability_change_inflight.py` | 目标过期、遥控禁用、设备控制权丧失或能力收紧 | 立即停止新的提交和重试，旧待发指令失效；既有已受理请求继续跟踪；不承诺撤销已受理写入；重新获得有效授权、新目标和安全可行区间后恢复 |
| `UR-04-E02` / `EM-SC-019-E04` | `test_019_mapping_revision.py` | 设备/测点修订号与 `expected_revision` 不一致 | 禁止使用旧点映射或未经核验的新修订号直接重放旧命令；查询并校验设备、可写点及单位；旧指令标记失效并保留审计；映射和配置一致后按新周期生成指令 |
| `UR-04-E03` / `EM-SC-019-E05` | `test_019_mapping_revision.py` | 指令类型、数值、单位或期限不符合 Commander 契约 | 本地拒绝构造不合法请求；记录设备/点及字段错误，不自动截断数值或延长时效；不发送该条非法指令；修复配置或生成新的合法设定值后提交 |
| `UR-04-E03` / `EM-SC-020-E01` | `test_020_commander_uncertain_result.py` | 指令类型、数值、单位或期限不符合 Commander 契约 | 本地拒绝构造不合法请求；记录设备/点及字段错误，不自动截断数值或延长时效；不发送该条非法指令；修复配置或生成新的合法设定值后提交 |
| `UR-04-E04` / `EM-SC-020-E02` | `test_020_commander_uncertain_result.py` | 提交超时、网络中断或响应丢失，受理结果未知 | 先以原 `request_id` 查询；仅在原目标仍有效、权限和配置未变化时，以**原身份、原 ID、完全相同请求内容**进行幂等重试；受理状态保持未知，不报已失败或已成功；查明请求结果或取得可靠安全证据后恢复新的发送判断 |
| `UR-04-E04` / `EM-SC-025-E02` | `test_025_external_dependency_failure.py` | 提交超时、网络中断或响应丢失，受理结果未知 | 先以原 `request_id` 查询；仅在原目标仍有效、权限和配置未变化时，以**原身份、原 ID、完全相同请求内容**进行幂等重试；受理状态保持未知，不报已失败或已成功；查明请求结果或取得可靠安全证据后恢复新的发送判断 |
| `UR-04-E05` / `EM-SC-020-E03` | `test_020_commander_uncertain_result.py` | 批量被明确拒绝、部分单条执行失败 | 按 Commander 原始 `state/outcome/error_code` 逐项记录；保留成功项；失败项重新检查最新合法设定值；不以批量受理成功代替逐条执行成功；修复失败原因且重新生成安全有效目标后发起新请求 |
| `UR-04-E06` / `EM-SC-011-E05` | `test_011_pq_joint_feasibility.py` | `io_settled=false`、执行状态未知或另一通道在途值可能造成冲突 | 保留未完成记录，按请求 ID 持续查询；根据 UR-03 过渡可行性判定禁止冲突写入；未有安全证据前不将当前设备视为已完成新指令；I/O 结束且设备状态重新核验后恢复 |
| `UR-04-E06` / `EM-SC-020-E04` | `test_020_commander_uncertain_result.py` | `io_settled=false`、执行状态未知或另一通道在途值可能造成冲突 | 保留未完成记录，按请求 ID 持续查询；根据 UR-03 过渡可行性判定禁止冲突写入；未有安全证据前不将当前设备视为已完成新指令；I/O 结束且设备状态重新核验后恢复 |
| `UR-04-E07` / `EM-SC-020-E05` | `test_020_commander_uncertain_result.py` | EnergyManager 重启或本地执行记录丢失，无法确认在途指令 | 不把内存清空当成设备无在途指令；使用 Commander 可验证记录与实际回读重建可信执行状态；无法证明安全时保持受影响通道闭锁；确认执行边界及设备状态后受控恢复 |
| `UR-04-E07` / `EM-SC-025-E03` | `test_025_external_dependency_failure.py` | EnergyManager 重启或本地执行记录丢失，无法确认在途指令 | 不把内存清空当成设备无在途指令；使用 Commander 可验证记录与实际回读重建可信执行状态；无法证明安全时保持受影响通道闭锁；确认执行边界及设备状态后受控恢复 |
| `UR-04-E08` / `EM-SC-019-E06` | `test_019_mapping_revision.py` | Commander 安全闭锁、无授权、服务不可用 | 记录具体异常并拒绝对应控制写入；不得自动调用 `RecoverDeviceControl` 或绕过 Commander 直写设备；经规定授权流程解除闭锁、Commander 可用且设备权限及状态可验证后恢复 |
| `UR-04-E08` / `EM-SC-025-E04` | `test_025_external_dependency_failure.py` | Commander 安全闭锁、无授权、服务不可用 | 记录具体异常并拒绝对应控制写入；不得自动调用 `RecoverDeviceControl` 或绕过 Commander 直写设备；经规定授权流程解除闭锁、Commander 可用且设备权限及状态可验证后恢复 |
| `UR-05-E01` / `EM-SC-004-E06` | `test_004_control_source.py` | 遥调目标过期、乱序、来源冲突、类型/量纲非法或值非有限 | 拒绝输入；增量事件按 ID 幂等处理，拒绝重复累计；不隐式采用第二来源；返回未受理及原因；合法新事件/目标生效后触发 UR-01 |
| `UR-05-E01` / `EM-SC-014-E04` | `test_014_remote_setpoint.py` | 遥调目标过期、乱序、来源冲突、类型/量纲非法或值非有限 | 拒绝输入；增量事件按 ID 幂等处理，拒绝重复累计；不隐式采用第二来源；返回未受理及原因；合法新事件/目标生效后触发 UR-01 |
| `UR-05-E02` / `EM-SC-013-E02` | `test_013_control_enable.py` | 遥控禁用时仍存在 Commander 已受理指令 | 立即停止产生对应新控制命令；保持在途执行记录及订阅可用；明确返回“运行使能变更已受理”而非“已撤销设备指令”；经 UR-04/UR-03 判定安全后才能重新使能 |
| `UR-05-E02` / `EM-SC-020-E06` | `test_020_commander_uncertain_result.py` | 遥控禁用时仍存在 Commander 已受理指令 | 立即停止产生对应新控制命令；保持在途执行记录及订阅可用；明确返回“运行使能变更已受理”而非“已撤销设备指令”；经 UR-04/UR-03 判定安全后才能重新使能 |
| `UR-05-E03` / `EM-SC-018-E03` | `test_018_configuration_reload.py` | `GetConfig` 调用时服务尚无已生效配置 | 按统一契约返回无生效配置/明确失败，不读取数据库待生效值冒充当前生效值；`GetServiceStatus` 保留真实运行状态；合法配置首次加载并生效后可查询 |
| `UR-05-E04` / `EM-SC-018-E04` | `test_018_configuration_reload.py` | 数据库配置修改成功但未 Reload，或新版需要重启才能安全生效 | 区分数据库 revision 与服务生效 revision/hash；不能安全切换时返回 `RESTART_REQUIRED`；`GetConfig` 始终返回原生效配置；完成安全重启及校验后更新摘要 |
| `UR-05-E05` / `EM-SC-018-E05` | `test_018_configuration_reload.py` | 某通用 RPC 对特定服务不适用 | 按统一通用契约返回 gRPC `UNIMPLEMENTED`；仅在**已实现但无数据**时返回空结果；`GetCapabilities` 只声明实际支持能力；能力具备后正常响应 |
| `UR-05-E06` / `EM-SC-018-E06` | `test_018_configuration_reload.py` | Configuration Service 不可用，或 Reload 获取/校验失败 | 不修改既有生效配置及版本；向调用者报告 `FAILED`，并记录依赖异常；原安全可运行任务继续使用唯一有效快照；依赖恢复后由授权方**显式**再次 Reload |
| `UR-05-E06` / `EM-SC-025-E05` | `test_025_external_dependency_failure.py` | Configuration Service 不可用，或 Reload 获取/校验失败 | 不修改既有生效配置及版本；向调用者报告 `FAILED`，并记录依赖异常；原安全可运行任务继续使用唯一有效快照；依赖恢复后由授权方**显式**再次 Reload |
| `UR-05-E07` / `EM-SC-013-E03` | `test_013_control_enable.py` | gRPC 无权限访问、遥控越过配置许可或设备控制权 | 拒绝请求并记录授权失败，不修改 D3 运行遥控状态；返回明确错误；合法身份且配置/设备权限允许时可重新申请 |
| `UR-05-E07` / `EM-SC-016-E01` | `test_016_device_subscription.py` | gRPC 无权限访问、遥控越过配置许可或设备控制权 | 拒绝请求并记录授权失败，不修改 D3 运行遥控状态；返回明确错误；合法身份且配置/设备权限允许时可重新申请 |
| `UR-05-E08` / `EM-SC-016-E02` | `test_016_device_subscription.py` | `SubscribeControlData` 范围/设备 ID 不合法，或客户端缺少单机访问权限 | 拒绝订阅或未授权范围，不泄露其他设备状态；不为部分非法 ID 静默扩大订阅范围；合法范围及授权具备后重新订阅 |
| `UR-05-E09` / `EM-SC-015-E01` | `test_015_farm_subscription.py` | 订阅消费者缓慢、缓冲溢出、连接断开或重连 | 用有界非阻塞队列；报告缺口/序号，必要时终止流；重连区分新实例和新流，不伪造历史回放；正常控制仍运行；重连后仅订阅后续事件，缺失历史不宣称已补齐 |
| `UR-05-E09` / `EM-SC-017-E01` | `test_017_slow_subscription.py` | 订阅消费者缓慢、缓冲溢出、连接断开或重连 | 用有界非阻塞队列；报告缺口/序号，必要时终止流；重连区分新实例和新流，不伪造历史回放；正常控制仍运行；重连后仅订阅后续事件，缺失历史不宣称已补齐 |
| `UR-05-E09` / `EM-SC-024-E01` | `test_024_steady_control_load.py` | 订阅消费者缓慢、缓冲溢出、连接断开或重连 | 用有界非阻塞队列；报告缺口/序号，必要时终止流；重连区分新实例和新流，不伪造历史回放；正常控制仍运行；重连后仅订阅后续事件，缺失历史不宣称已补齐 |
| `UR-05-E10` / `EM-SC-015-E02` | `test_015_farm_subscription.py` | P/Q 轮次不同步，UR-04 异步结果迟到，或某轮 UR-01 未触发 UR-02 | 保留实例、通道、目标/分配周期和请求 ID；按**原周期**发执行更新，不合成伪完整周期；订阅记录明确标出尚无分配/待执行/更新到达；相关原始记录可对齐后继续显示 |
| `UR-05-E10` / `EM-SC-016-E03` | `test_016_device_subscription.py` | P/Q 轮次不同步，UR-04 异步结果迟到，或某轮 UR-01 未触发 UR-02 | 保留实例、通道、目标/分配周期和请求 ID；按**原周期**发执行更新，不合成伪完整周期；订阅记录明确标出尚无分配/待执行/更新到达；相关原始记录可对齐后继续显示 |
| `UR-05-E10` / `EM-SC-020-E07` | `test_020_commander_uncertain_result.py` | P/Q 轮次不同步，UR-04 异步结果迟到，或某轮 UR-01 未触发 UR-02 | 保留实例、通道、目标/分配周期和请求 ID；按**原周期**发执行更新，不合成伪完整周期；订阅记录明确标出尚无分配/待执行/更新到达；相关原始记录可对齐后继续显示 |
| `UR-06-E01` / `EM-SC-026-E01` | `test_026_cold_start_invalid_config.py` | 配置无效或权限失效 | 无效配置、缺少资源、连接依赖异常、身份不可验证时不得宣称 READY；不得发出设备命令；合法配置生效且依赖恢复后才能开放准入 |
| `UR-06-E01` / `EM-SC-028-E01` | `test_028_process_restart_inflight.py` | 配置无效或权限失效 | 无效配置、缺少资源、连接依赖异常、身份不可验证时不得宣称 READY；不得发出设备命令；合法配置生效且依赖恢复后才能开放准入 |
| `UR-06-E01` / `EM-SC-029-E01` | `test_029_safe_shutdown.py` | 配置无效或权限失效 | 无效配置、缺少资源、连接依赖异常、身份不可验证时不得宣称 READY；不得发出设备命令；合法配置生效且依赖恢复后才能开放准入 |
| `UR-06-E02` / `EM-SC-025-E06` | `test_025_external_dependency_failure.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |
| `UR-06-E02` / `EM-SC-026-E02` | `test_026_cold_start_invalid_config.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |
| `UR-06-E02` / `EM-SC-028-E02` | `test_028_process_restart_inflight.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |
| `UR-06-E03` / `EM-SC-026-E03` | `test_026_cold_start_invalid_config.py` | 关闭期限耗尽且存在未结束责任 | 停止不能撤销已受理现场写入；未确认结果保持 UNKNOWN；报告阻塞与未完成项；重新启动按 UR-06 安全检查 |
| `UR-06-E03` / `EM-SC-028-E03` | `test_028_process_restart_inflight.py` | 关闭期限耗尽且存在未结束责任 | 停止不能撤销已受理现场写入；未确认结果保持 UNKNOWN；报告阻塞与未完成项；重新启动按 UR-06 安全检查 |
| `UR-06-E03` / `EM-SC-029-E02` | `test_029_safe_shutdown.py` | 关闭期限耗尽且存在未结束责任 | 停止不能撤销已受理现场写入；未确认结果保持 UNKNOWN；报告阻塞与未完成项；重新启动按 UR-06 安全检查 |
| `UR-06-E04` / `EM-SC-025-E07` | `test_025_external_dependency_failure.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |
| `UR-06-E04` / `EM-SC-026-E04` | `test_026_cold_start_invalid_config.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |
| `UR-06-E04` / `EM-SC-028-E04` | `test_028_process_restart_inflight.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |
| `UR-06-E05` / `EM-SC-026-E05` | `test_026_cold_start_invalid_config.py` | 存在无法确认的旧 I/O 或控制权 | 不得将本地内存清空解释为 Commander 已结束执行；保持受影响设备闭锁；经独立证据确认后恢复新周期 |
| `UR-06-E05` / `EM-SC-028-E05` | `test_028_process_restart_inflight.py` | 存在无法确认的旧 I/O 或控制权 | 不得将本地内存清空解释为 Commander 已结束执行；保持受影响设备闭锁；经独立证据确认后恢复新周期 |
| `UR-06-E05` / `EM-SC-029-E03` | `test_029_safe_shutdown.py` | 存在无法确认的旧 I/O 或控制权 | 不得将本地内存清空解释为 Commander 已结束执行；保持受影响设备闭锁；经独立证据确认后恢复新周期 |
| `UR-06-E06` / `EM-SC-025-E08` | `test_025_external_dependency_failure.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |
| `UR-06-E06` / `EM-SC-026-E06` | `test_026_cold_start_invalid_config.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |
| `UR-06-E06` / `EM-SC-028-E06` | `test_028_process_restart_inflight.py` | 依赖不可达 | 禁止虚假就绪或成功；依赖恢复重新核验 |

## 12.4 性能与可靠性测试

<p class="table-caption">表 12-39 性能与可靠性专项测试设计</p>

| TC / 文件 | 范围 × 目标 | 负载／故障输入 | 观测、判据与停止条件 |
|---|---|---|---|
| `EM-TC-024` / `test_024_steady_control_load.py` | `module` × `performance` | 固定真实配置与设备类型比例，阶梯增加设备数、目标更新频率与订阅客户端数；各阶梯记录预热与稳定运行窗口 | 采集 P/Q 周期耗时 P50/P95/P99、超期数、CPU/RSS、缓冲与 Command ACK/执行时延；优先使用已冻结周期及安全限额。预算耗尽、资源不安全或边界明确时停止，报告最高稳定合格负载和首次失效档位 |
| `EM-TC-017` / `test_017_slow_subscription.py` | `module` × `reliability` | 主控制运行期间暂停客户端读取并恢复/重连，制造背压和流缺口 | 控制主循环不阻塞；缓存有界、缺口明确、序列有序；记录断流与恢复时长 |
| `EM-TC-025` / `test_025_external_dependency_failure.py` | `module` × `reliability` | 分别断开 Redis、Configuration、Commander、Gateway；记录注入与恢复时间 | 各依赖故障下不产生不安全指令，不把过期状态作为有效，恢复时保留命令与配置一致性；测量检测、恢复耗时，不任意给出未冻结 SLA |
| `EM-TC-028` / `test_028_process_restart_inflight.py` | `module` × `reliability` | 在 Commander 已受理但结果未确定时强制重启 EnergyManager | 原请求与实际设备结果可关联，不盲重发不重复控制；记录重启至恢复观测时长、未知结果数 |
| `EM-TC-029` / `test_029_safe_shutdown.py` | `module` × `reliability` | 指令在途和订阅连接存在时下发 SIGTERM | 禁止新增下发、状态准确、等待安全收敛或有可信隔离；记录停止耗时和资源释放结果 |
| `EM-XTC-001` / `test_command_result_recovery.py` | `cross_module` × `reliability` | Commander 链路超时、响应丢失、`io_settled=false` | 独立观察两服务请求身份和执行结果，不盲目重复写 |
| `EM-ETC-001` / `test_energy_manager_agc_avc_loop.py` | `e2e` × `functional` | DG→Gateway→Collector→Sink→Redis→EnergyManager→Commander→Gateway/设备反馈 | 独立源激励与最终回读符合场景，不允许中途用 Mock 代替任何正式链路 |

未冻结数值性能目标时，在测试计划中事先确定合理时间预算、负载阶梯和统计窗口；先测量、发现瓶颈后在预算内适度优化并搜索边界。专项报告分别标记 `MEASURED`、`TARGET_PASS`、`TARGET_FAIL` 或 `INVALID_MEASUREMENT`，不能凭测量有效推断生产达标。

## 12.5 追溯矩阵与验收证据

<p class="table-caption">表 12-40 需求—用例—测试覆盖及判定</p>

| UR / 设计需求 | UC / 场景 | 设计 TC | 归属文件 | 验收证据来源 |
|---|---|---|---|---|
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-001` | `EM-TC-001`（正常路径及 0 条异常映射） | `uc_plant_control/test_001_agc_target.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-002` | `EM-TC-002`（正常路径及 0 条异常映射） | `uc_plant_control/test_002_avc_target.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-04,UR-05 | `EM-UC-01` / `EM-SC-003` | `EM-TC-003`（正常路径及 4 条异常映射） | `uc_plant_control/test_003_frequency_inertia_events.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-04,UR-05 | `EM-UC-01` / `EM-SC-004` | `EM-TC-004`（正常路径及 6 条异常映射） | `uc_plant_control/test_004_control_source.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-05 | `EM-UC-01` / `EM-SC-005` | `EM-TC-005`（正常路径及 2 条异常映射） | `uc_plant_control/test_005_control_laws.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-02,UR-03,UR-05 | `EM-UC-01` / `EM-SC-006` | `EM-TC-006`（正常路径及 2 条异常映射） | `uc_plant_control/test_006_wind_solar_capability.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-007` | `EM-TC-007`（正常路径及 3 条异常映射） | `uc_plant_control/test_007_pcs_svg_capability.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-008` | `EM-TC-008`（正常路径及 4 条异常映射） | `uc_plant_control/test_008_device_participation.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-05 | `EM-UC-01` / `EM-SC-009` | `EM-TC-009`（正常路径及 3 条异常映射） | `uc_plant_control/test_009_allocation_limits.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-02,UR-03,UR-05 | `EM-UC-01` / `EM-SC-010` | `EM-TC-010`（正常路径及 2 条异常映射） | `uc_plant_control/test_010_allocation_strategies.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-02,UR-03,UR-04 | `EM-UC-01` / `EM-SC-011` | `EM-TC-011`（正常路径及 5 条异常映射） | `uc_plant_control/test_011_pq_joint_feasibility.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-012` | `EM-TC-012`（正常路径及 7 条异常映射） | `uc_plant_control/test_012_invalid_input_data.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-04,UR-05 | `EM-UC-02` / `EM-SC-013` | `EM-TC-013`（正常路径及 3 条异常映射） | `uc_remote_management/test_013_control_enable.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-05 | `EM-UC-02` / `EM-SC-014` | `EM-TC-014`（正常路径及 4 条异常映射） | `uc_remote_management/test_014_remote_setpoint.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-03` / `EM-SC-015` | `EM-TC-015`（正常路径及 2 条异常映射） | `uc_control_monitoring/test_015_farm_subscription.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-02,UR-03,UR-04,UR-05 | `EM-UC-03` / `EM-SC-016` | `EM-TC-016`（正常路径及 3 条异常映射） | `uc_control_monitoring/test_016_device_subscription.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-03` / `EM-SC-017` | `EM-TC-017`（正常路径及 1 条异常映射） | `uc_control_monitoring/test_017_slow_subscription.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-04` / `EM-SC-018` | `EM-TC-018`（正常路径及 6 条异常映射） | `uc_configuration_apply/test_018_configuration_reload.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-02,UR-03,UR-04,UR-05 | `EM-UC-04` / `EM-SC-019` | `EM-TC-019`（正常路径及 6 条异常映射） | `uc_configuration_apply/test_019_mapping_revision.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-020` | `EM-TC-020`（正常路径及 7 条异常映射） | `uc_plant_control/test_020_commander_uncertain_result.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-021` | `EM-TC-021`（正常路径及 4 条异常映射） | `uc_plant_control/test_021_capability_change_inflight.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-022` | `EM-TC-022`（正常路径及 1 条异常映射） | `uc_plant_control/test_022_agc_avc_full_chain.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-023` | `EM-TC-023`（正常路径及 0 条异常映射） | `uc_plant_control/test_023_hybrid_device_full_chain.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-05` / `EM-SC-024` | `EM-TC-024`（正常路径及 1 条异常映射） | `uc_service_recovery/test_024_steady_control_load.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-05` / `EM-SC-025` | `EM-TC-025`（正常路径及 8 条异常映射） | `uc_service_recovery/test_025_external_dependency_failure.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-04` / `EM-SC-026` | `EM-TC-026`（正常路径及 6 条异常映射） | `uc_configuration_apply/test_026_cold_start_invalid_config.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-05 | `EM-UC-02` / `EM-SC-027` | `EM-TC-027`（正常路径及 0 条异常映射） | `uc_remote_management/test_027_rpc_authorization.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-03,UR-04,UR-05 | `EM-UC-05` / `EM-SC-028` | `EM-TC-028`（正常路径及 6 条异常映射） | `uc_service_recovery/test_028_process_restart_inflight.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-04,UR-05 | `EM-UC-05` / `EM-SC-029` | `EM-TC-029`（正常路径及 3 条异常映射） | `uc_service_recovery/test_029_safe_shutdown.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-01,UR-02,UR-03,UR-04,UR-05 | `EM-UC-01` / `EM-SC-030` | `EM-TC-030`（正常路径及 0 条异常映射） | `uc_plant_control/test_030_cross_revision_snapshot.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |
| UR-03,UR-04,UR-05 | `EM-UC-03` / `EM-SC-031` | `EM-TC-031`（正常路径及 0 条异常映射） | `uc_control_monitoring/test_031_subscription_presence.py` | 测试输入、服务响应、周期快照、异常/注入、Commander 及设备回读（适用时） |

**验收总账**分别记录设计映射、测试实现、运行执行、最终通过及原始证据。单模块允许受控替身；跨模块和 E2E 按总体设计要求使用对应真实模块和链路。测试未实现、未运行、跳过或环境阻断不得作为 PASS。控制安全和质量不变量不因性能探索预算耗尽而豁免。