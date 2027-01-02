<h1 class="title">Wind Hub Web App 页面设计规范</h1>

<p class="subtitle">20270102</p>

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
2. [目标](#2-目标)
3. [信息架构](#3-信息架构)
4. [页面布局规范](#4-页面布局规范)
5. [风格设计规范](#5-风格设计规范)
6. [组件使用与组合规范](#6-组件使用与组合规范)
7. [通用交互规范](#7-通用交互规范)
8. [数据展示与可视化规范](#8-数据展示与可视化规范)
9. [业务页面设计](#9-业务页面设计)
10. [前端开发约束](#10-前端开发约束)
11. [测试与验收规范](#11-测试与验收规范)

---

# 1. 文档约定

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

任务编辑展示设备组、型号及来源任务。语义变更创建新增记录，显示受影响的分发任务，历史配置只读。采集服务不提供交付模式选择。

设备成员允许多选，采集任务按设备组和型号显示全部命中设备及冲突任务。采集点组不可编辑。分发只填写采样周期倍数，来源周期和实际分发周期只读。保存及发布前展示冲突，禁止自动剔除设备。历史任务只读，语义变化须新增任务。

本章是全文的固定排版与表达规范。文档修订、补充和派生版本均应遵守本章，不再根据个人习惯调整字体、字号、行距、图题、表题、公式或代码样式。

本文开头的 `<style>...</style>` 是 HTML `style` 元素，其中包含内部 CSS 样式表，本文简称为 **CSS 样式块**。

第 1.1～1.4 节规定目标样式；CSS 样式块通过 `h1`、`h2`、`p`、`table`、`th`、`td`、`pre`、`code` 等选择器，将规范应用到 Markdown 渲染后生成的 HTML 元素。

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

以上规范已经通过本文开头的 CSS 样式块固定。其中，正文为 `16 px`；表题、表头和表格正文均为 `13 px`。表头字重为 `600`，低于标题字重；

表格正文行高为 `1.45`，因此表格在字号、字重和行距上均明显弱于正文。英文业务对象、数据库对象和程序标识符仍按所在文本元素的字号排版，但使用行内代码形式，例如 `Asset`、`Connection`、`task_id`。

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

**控制执行与验证边界。** 命令详情只展示协议结果、错误和 I/O 是否收束。设备实测状态独立展示。业务操作未核实不得显示已生效。授权配置中保留业务确认测点和安全互锁。

# 2. 目标

**实时供数与验收边界（20270102）。** 运行视图区分人工停用、等待数据、源失效、恢复中与监听正常。展示源更新时间、质量及失败原因，旧值不得作为当前有效值。资源面板展示实测内存和 CPU 配额，内存无硬限制时不计算容器限额占比。移除测量注入令牌和旧直推参数的编辑入口。

**总体设计落实。** §4、§5.5、§7。采集配置选择设备组和点表，历史分发只选择采集任务，所属采集服务和设备组由来源派生并只读展示。实时读写授权和外部分发分开呈现。验证草稿、发布、重载、错误回显与回退。

点表区分协议总点、可读点和采集组成员。任务页预览分发点数、实际周期、分区、合批边界与冲突。记录页展示启用与落库状态、完整业务结果及内部时标。缺失端点留空，保留控制历史入口。

**控制任务编辑。** 先选同场服务和设备，再按设备点表选择允许写入的点及连续设定或离散操作。保存前检查空清单、无效点、重复设备及跨场引用。直连设备不显示网关必填项。模拟场景入口独立于现场任务，缺少模拟服务不影响正常编辑。

先选择源点，再提供同量纲输出单位与独立目标名。发布和回退后回读生效映射，显示未审批反馈、过期执行及归档缺口。断会话状态在窄屏仍须可见。

**验收约定**

设备编辑应展示所有组与实际采集来源。发布前展示跨组及跨服务冲突的设备、任务和型号，提交失败保留草稿。使用真实后端核对并发发布、撤销及失败后的配置读回。浏览器测试的模拟结果单独统计。

## 2.1 产品定位与总体目标

**控制与恢复约束。** 分别显示写入、独立确认和业务响应；被覆盖和超时不得展示为确认成功。

Wind Hub 定位为风光储一体化数智运营与工程优化平台。Wind Hub Web App 为电场业主、运营商、设备制造商和工程设计人员提供统一的工作入口，支持从现场运行数据追溯设计依据，也支持从设计变更追踪投运效果。

面向新型电力系统和电力市场化运营需求，平台以工业数据为基础，结合机理模型、数字孪生与人工智能，贯通设计、仿真、运行与经营。在满足安全、并网和设备运行约束的前提下，协调风电、光伏与储能运行，综合权衡成本、风险、绩效和收益，提升新能源装备与电场的全生命周期价值。

## 2.2 核心业务领域

表 2-1 按用户需要完成的工作划分业务领域。同一项工作可以跨工作区完成，导航结构见第 3 章。

<p class="table-caption">表 2-1 核心业务领域与应用目标</p>

| 业务领域 | 应用目标 |
|---|---|
| 数字基础设施与治理 | 确定模块部署主机、依赖关系和通信链路，完成配置、部署与启动。结合状态、日志和诊断结果定位故障、判断影响范围并确认恢复。按时间、操作人和对象追溯部署、启停、配置及权限变更，核对变更差异与执行结果。 |
| 工业数据与服务 | 统一管理设备、测点、采集与分发任务，支持数据查询、分析、导出与共享。对缺失、延迟和异常值，追溯数据来源、处理过程及分发去向，核定受影响的测点和时段。 |
| 设备监控与健康管理 | 从全场出力和设备状态定位异常设备，结合告警、故障录波与历史工况分析原因，评估健康状态和剩余寿命，安排检修并复核处置效果。 |
| 智慧能源管理 | 结合功率预测、调度要求、设备可用能力和储能荷电状态，协调风光出力与储能充放电，核对控制指令、设备响应及并网点实际表现。 |
| 数字孪生与仿真优化 | 以现场数据辨识模型参数、校准机理模型，利用独立工况验证预测精度。在可比条件下推演不同控制策略和配置方案，明确模型的适用范围。 |
| 运营效益与价值优化 | 结合电价、结算规则、设备健康和检修资源，比较发电、储能调度与检修方案的经济性及风险，跟踪实际收益与预期收益的偏差。 |
| 工程反馈与设计优化 | 用实测工况、载荷、故障和性能数据验证设计假设，识别设计裕度与薄弱环节，为装备改型、电场选型与布置、风光储容量配置及下一代产品设计提供依据。 |

## 2.3 三大业务闭环

三个闭环共用可追溯的运行记录，分别回答现场如何处置、运营方案如何选择、设计依据是否需要修订。

<p class="table-caption">表 2-2 业务决策与效果验证</p>

| 业务闭环 | 决策过程 | 验证依据 |
|---|---|---|
| 生产运行优化 | 监测状态，识别偏差，选择并执行控制或运维措施 | 比较目标值与实际响应，确认设备状态、全场出力和并网表现是否符合要求。 |
| 运营价值优化 | 设定基准方案，比较备选方案的成本、风险、绩效与收益，确定运行策略和资源投入 | 对照实际结算、运行指标与检修记录，区分策略效果和资源、电价等外部条件变化的影响，修订下一周期方案。 |
| 工程设计迭代 | 对照设计假设与实测结果，查明偏差来源，修正模型或提出设计变更，经仿真和试验验证后投入应用 | 关联变更前后的设计版本、模型版本与现场数据，在可比工况下复核改进效果，将验证结论纳入后续设计依据。 |

## 2.4 运营价值评价

比较方案时，应明确评价对象、基准方案、时间范围和适用的市场规则。先核对安全、并网和设备运行约束，再对可行方案进行综合评价。

- **成本**　计入运维投入、检修费用、储能循环损耗和设备寿命消耗等代价。
- **风险**　评估设备失效、非计划停机、并网考核及市场价格波动的可能性和影响。
- **绩效**　通过发电量、可利用率、功率跟踪精度和储能效率等指标衡量运行表现。
- **收益**　按适用的结算规则核算电能量、辅助服务和绿证等收益，避免重复计入。
- **价值**　结合剩余寿命、未来净现金流和风险，评价方案对资产全生命周期的影响。对尚未验证的假设，应说明其对方案排序的影响。

## 2.5 运行数据反哺设计

以风机在高湍流工况下是否降载为例，运行人员关注降载后功率和载荷是否达到预期，经营人员关注少发电量对应的收入损失能否由寿命收益和故障风险降低来补偿，设计人员则需要判断原有设计工况和载荷模型能否解释现场表现。

1. **复现工况。** 关联机型、控制版本、风况、功率、实测载荷和故障记录，区分正常发电、调度限功率与主动降载。缺少实测载荷时，单独标明模型估算结果及其不确定性。
2. **验证假设。** 将现场风况分布与设计输入、实测载荷谱与仿真结果分别对照，排查测量误差、工况差异和模型偏差，明确需要修订的设计假设。
3. **比较方案。** 仿真评估控制参数调整、部件改型等方案对发电量、极限载荷、疲劳损伤和经济收益的影响，形成设计建议及验证计划。
4. **回到现场验证。** 将获批方案与试验结果、投运设备和版本关联，用未参与模型校准的可比工况复核实际效果，记录适用条件、验证结论和遗留问题，更新典型工况库、模型库与设计依据。

页面应支持从结论回查原始数据、分析条件和版本，也应能从设计变更查到受影响的设备及验证结果。仿真预测、工程建议、已批准变更与现场生效状态应清晰区分。

---

# 3. 信息架构

历史出口状态分列交付、未决和异常，不以来源确认代替最终入库证明。配置表单与当前运行配置一致，不提供退出快照配额。

## 3.1 菜单层级与全局入口

一级菜单按工作区组织，二级菜单对应具体页面，三级入口对应页面内可单独选择的业务任务。六个工作区共享当前风场。设备监控、能量管理关注生产运行，数据探索、数字孪生支持分析与设计验证，运营效益用于经营决策，`Admin` 管理软件、数据和账号。

AI 助理和账号是全局入口。AI 助理提供预设问答，账号下设修改个人信息、获取帮助和退出登录。两者均独立于业务菜单。

## 3.2 工作区、页面与子任务

<p class="table-caption">表 3-1 三级菜单与业务对象</p>

| 一级菜单 | 二级菜单 | 三级入口 | 业务对象与用途 |
|---|---|---|---|
| 设备监控 | 设备总览 | — | 并网运行、全场趋势和单台设备的状态、测点与趋势 |
| 设备监控 | 故障信息 | — | 设备故障记录（预留） |
| 设备监控 | 生产报表 | — | 电场生产统计（预留） |
| 设备监控 | 风光资源 | — | 风况与太阳辐照（预留） |
| 设备监控 | 运维工单 | — | 巡检、检修和故障处置工单（预留） |
| 设备监控 | 电气拓扑 | — | 场内电气连接关系（预留） |
| 设备监控 | 网络拓扑 | — | 现场网络连接关系（预留） |
| 运营效益 | 效益总览 | — | 风场及设备的综合效益（预留） |
| 运营效益 | 成本分析 | — | 投资、运营和维护成本（预留） |
| 运营效益 | 风险分析 | — | 设备失效、疲劳损伤和寿命消耗（预留） |
| 运营效益 | 绩效分析 | — | 发电量、可利用率和运行效率（预留） |
| 运营效益 | 价值分析 | — | 净收益、剩余价值和全生命周期价值（预留） |
| 运营效益 | 策略优化 | — | 不同方案的成本、风险、绩效与价值权衡（预留） |
| 能量管理 | 控制台 | 全场控制、单机控制 | 风场与单台设备的控制目标和反馈 |
| 能量管理 | 控制参数 | — | 控制流程、节点参数、全局参数和草稿差异 |
| 能量管理 | 运行调试 | 试验管理、单机响应、群控响应、控制时序、参数整定、试验记录 | 主动试验、过程核对和方案对比 |
| 能量管理 | 运行评价 | 评价总览、响应评价、持续运行评价、性能分析、考核与归因、评价规则 | 被动评价、证据复盘与条款复核 |
| 数据探索 | 数据工作台 | 实时数据、历史数据 | 当前测点值和指定时段的样本 |
| 数据探索 | 分析工具 | 时频域分析、概率统计、系统辨识、关联分析、判别与回归、降维聚类 | 同一数据范围下的多种分析方法与结果 |
| 数据探索 | 异常识别 | — | 偏离基准的信号片段 |
| 数据探索 | 故障归因 | — | 信号间的先后关系与待核查线索 |
| 数据探索 | 对比验证 | — | 同一时段内两台机组的差异 |
| 数据探索 | 疲劳损伤 | — | 应力循环和选定时段的损伤估计 |
| 数据探索 | 工况归集 | 工况分组、载荷谱 | 工况分类及各类工况对应的载荷分布 |
| 数据探索 | 模型偏差 | — | 实测数据与模型基准之间的残差 |
| 数字孪生 | 数字风场 | — | 机位和场区地形（预留） |
| 数字孪生 | 模型总览 | — | 部件、整机和电场模型清单（预留） |
| 数字孪生 | 部件建模 | — | 部件模型（预留） |
| 数字孪生 | 整机建模 | — | 整机模型（预留） |
| 数字孪生 | 电场建模 | — | 电场模型（预留） |
| 数字孪生 | 仿真优化 | — | 仿真计算与优化任务（预留） |
| Admin | 系统监控 | 应用部署、链路设置、服务配置 | 服务器、软件模块、通信链路与服务参数 |
| Admin | 基本配置 | 项目设定、配置关系图 | 工作库、风场、设备类型、实例与测点关系 |
| Admin | 任务管理 | 采集任务、分发任务、网关任务、指令任务、数据生成任务 | 任务及其依赖、运行状态与启停 |
| Admin | 系统诊断 | 主机探测、端口探测、协议测试、运行日志 | 从主机到应用服务的故障定位依据 |
| Admin | 数据治理 | 数据资产、数据质量、数据血缘、数据审计 | 数据存量、质量、来源去向和访问记录 |
| Admin | 用户管理 | — | 账号、角色与账号状态 |
| Admin | 操作审计 | — | 操作人、操作对象、动作和结果 |

表中“—”表示该页没有独立的三级入口。“预留”表示已有页面入口，相关数据或计算服务尚未接入。

六个工作区共设 38 个二级菜单，其中 9 个页面包含 30 个三级入口。分析工具按工具类别组织，任务管理按任务类型组织，其余 7 个页面按业务视图组织。具体算法、所选设备、测点、时间窗口、控制节点和编辑动作均属于当前任务，不再增加菜单层级。

## 3.3 页面之间的业务关系

<p class="table-caption">表 3-2 关联任务与共同依据</p>

| 业务任务 | 关联页面 | 关联依据 |
|---|---|---|
| 从全场定位单机 | 设备总览、数据工作台、异常识别、故障归因 | 风场、设备、测点与时间范围确定待检查的信号。异常片段和相关信号为故障调查提供线索 |
| 核对控制效果 | 控制台、控制参数、运行调试、运行评价 | 按控制对象和时段对照目标、分配值和实测反馈。参数草稿与现场生效参数分开记录 |
| 从主题追溯方法 | 工况归集、故障归因、分析工具 | 工况分组对应降维聚类，故障归因对应关联分析。载荷谱描述选定工况下的载荷分布 |
| 用运行数据反哺设计 | 工况归集、对比验证、疲劳损伤、模型偏差、数字孪生、运营效益 | 以风机降载为例，在可比工况下核对出力、载荷和模型偏差，为仿真方案与经营评价提供依据。模型、收益及优化结果仍待接入 |
| 从配置追溯数据 | 基本配置、任务管理、数据治理 | 设备与测点由采集任务引用，分发任务关联输出目标，指令任务关联目标设备。数据血缘描述来源与去向 |
| 从部署定位故障 | 系统监控、系统诊断、操作审计 | 按主机、模块、链路和时间对照运行状态、诊断结果与人员变更记录 |
| 区分两类审计 | 数据治理中的数据审计、操作审计 | 前者按数据对象追溯访问与处理，后者按操作人追溯动作和结果。时间与对象可用于交叉核对 |

## 3.4 工作区与操作反馈

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
A["应用外壳"] --> B["页头：应用名、风场、账号"]
 A --> C["导航与任务入口"]
 A --> D["业务工作区"]
 D --> E["筛选、操作与状态"]
 D --> F["主要内容与可用空间"]
 F --> G["表格、趋势或详情"]
 D -.-> H["浮层反馈与二次确认"]
```

<p class="figure-caption">图 3-1 工作区与操作反馈</p>

图中连线表示界面归属。控件的实际位置、间距、滚动、主题与溢出规则按第 4～8 章执行。

---

# 4. 页面布局规范

## 4.1 页面结构与布局模板

第 3 章定义工作区、页面和任务的归属。本章规定它们在窗口中的位置。一级菜单切换工作区，二级菜单选择当前工作区的页面，三级入口保留在正文。调整布局时，当前风场、工作区、页面和已选任务保持不变。账号与 AI 助理始终作为全局入口。

布局行为由第 5 章的种子参数驱动。尺寸单位为 `px`。六款模板共用一套菜单关系。

<p class="table-caption">表 4-1 布局种子 layout 与区域关系</p>

| 编码与名称 | 顶栏、一级菜单和二级菜单 | 正文边界 |
|---|---|---|
| `0` 一体环抱 | 顶栏与左栏同底相接，一级居中，二级纵排 | 左上角内收，弱线分隔 |
| `1` 分色侧栏 | 顶栏与侧栏分色，侧栏用反差色，一级居中 | 顶栏下沿分隔，正文左上角内收 |
| `2` 悬浮分区 | 顶栏、侧栏各自成面板，外边距与区域间距均为 12 | 四角同步，使用面板阴影 |
| `3` 顶部导航 | 一级、二级分两行横排，取消二级侧栏 | 通栏，顶部两角内收 |
| `4` 双侧导航 | 一级在左侧窄栏，二级在相邻侧栏 | 一级栏与二级栏分别占宽，正文使用余宽 |
| `5` 顶侧联动 | 一级居中，左栏随工作区切换 | 正文左上角内收，交界处省去外框线 |

## 4.2 导航、账号与滚动

<p class="table-caption">表 4-2 布局选择与生效范围</p>

| 种子 | 选项 | 派生与约束 |
|---|---|---|
| `layout`、`corner` | 表 4-1，默认一体环抱。转角为直角、微圆、大圆，默认大圆 | `--wh-r` 取 0、9、20。按区域裁切背景，与控件圆角分开 |
| `barSize`、`sideWidth` | 低矮、标准、舒展。窄、标准、宽。均默认标准 | `LAY-001` 顶栏高度和侧栏宽度按所选档位换算。对应 `--app-header-height`、`--app-sidebar-width` |
| `dockPos` | 随布局、顶栏居中、顶栏靠左、左侧栏 | 默认随布局。显式选择优先，重新选择布局时恢复随布局 |
| `dockStyle`、`dockLabels` | 分段、下划线、实心。图文、文字、图标 | 默认分段图文。横排下划线在底部，纵排在左侧，厚 3。图标模式保留可读名称 |
| `navMark` | 底色、竖线、胶囊 | 默认底色。二级选中项使用主色浅底或实心主色与反差文字 |
| `accountAt`、`accountSize` | 右上角、侧栏底部。头像、姓名角色 | `LAY-009` 默认底部固定，显示姓名角色。侧栏收起或顶部导航时移至右上角。AI 助理从右侧展开，手机全屏 |
| `sideInitial` | 展开、收起 | 默认展开。顶部导航下停用二级侧栏宽度、初始状态、滚动条及账号位置设置 |
| `sideBar`、`bodyBar` | 隐藏、自动、常显 | 两区分别设置，默认自动。隐藏仅取消滚动条绘制，常显预留轨道。账号不随菜单滚动 |
| `contentGap` | 紧凑、标准、宽松 | 正文边距按所选档位换算，映射 `--app-page-padding` |

**顶栏风场。** 从左到右依次显示软件名 `wind-hub`、短竖线、当前风场名称。竖线与文字垂直居中。切换风场、新建、上传或重载工作库后同步更新。没有当前风场时同时隐藏竖线和名称。窄窗口保留软件名，风场名单行省略，可查看全名。

**明暗切换。** 顶栏右侧用太阳和月亮按钮指示目标主题，提供对应的提示和无障碍名称。优先恢复浏览器上次选择，首次启动使用主题文件默认值。切换立即应用同一套主题文件中的明暗变量，保留当前页面、风场和未提交输入。

一级菜单置左时，纯图标栏宽 54。含文字时按四个正文字宽加 20 向上取整，最小宽 80。横排空间不足时在菜单内滚动。顶栏、侧栏和正文先划分空间，再排列正文内容。布局作用域的尺寸优先于主题根节点的回退值。预览分辨率与画面缩放仅改变观察窗口。

## 4.3 正文与响应式适配

**`LAY-002`** 页头放页面标题、当前对象和整页操作。筛选条件紧邻结果，局部操作放在所在面板标题旁。**`LAY-003`** 区块、卡片、工具栏间距依次取 `section-gap`、`card-gap`、`toolbar-gap`。工具栏空间不足时按第 6.4 节整组换行或收纳次要操作。

**`LAY-005`** 桌面从 1200 起，正文最大宽度 1800，超出后居中。平板为 768 至 1199，优先保留当前对象和主要操作。桌面和平板使用所选正文边距。手机宽度小于 768，改用工作区选择器与导航抽屉，正文采用 `--app-page-padding-mobile`。字号和控件比例不改变断点。

三级入口随任务组织。控制台、数据工作台、工况归集、系统监控、基本配置、系统诊断和数据治理使用页内标签。分析工具在“添加工具”菜单中列出六类工具，已添加的工具以卡片并列或逐行展示。任务管理用数据流图呈现五类任务，另列输出目标和目标设备等关联对象。

<p class="table-caption">表 4-3 典型页面与滚动区域</p>

| 编号 | 设计决策 | 理由 | 验收条件 |
|---|---|---|---|
| `LAY-004` | 当表格是视图内最后一个内容控件时，先为页头、标签、筛选、分页和底部操作保留空间，再由表格容器填满剩余高度。行高保持原规格 | 让长表多显示有效行，短表保留稳定的操作位置 | 分别检查空表、少量记录和多页记录。改变窗口高度或让工具栏换行，末行、分页及新增入口仍可达，表格下方无额外大块留白 |
| `LAY-006` | 监控页先显示对象和状态，再展示测点、趋势或详情。并排区域过窄时按阅读顺序上下排列 | 在小屏上保持对象与明细的对应关系 | 在设备总览选中设备后缩窄窗口，设备标识与详情一致，图例、单位和时间轴仍可读 |
| `LAY-007` | 图形工作区将操作栏与画布分开。节点详情按需展开，画布提供平移、缩放、适应画布和全屏操作 | 同时支持总览链路和核对单个节点 | 在控制参数页平移、缩放后打开节点，关闭详情再执行适应画布。退出全屏后可继续操作原页面 |
| `LAY-008` | 长列表在表体内滚动，宽表的非固定列在表格内横向滚动，行操作列始终固定在最右侧。多段内容由正文滚动，短窗口优先保证内容可达 | 避免整页横移或多层滚动困住操作 | 将窗口缩至手机宽度，横向查看末列后仍能访问行操作。降低窗口高度，检查弹层底部按钮和正文最后一项 |

## 4.4 图标、徽标与角标的位置

**`LAY-009`**　导航图标与同级文字共用对齐线。展开侧栏时计数徽标放在名称之后、展开箭头之前。收起后将提示缩为图标右上角的圆点，完整数量随入口名称提供。窄屏优先保留对象身份、关键状态和操作入口，不能让计数挤掉用于区分对象的编号。

卡片或节点的状态随名称排列，角标附着于其所说明的对象。标题末端已有设置、关闭或更多操作时，为角标保留独立位置。角标不覆盖操作热区、连线端点和标题，也不随数字位数改变而推动相邻按钮。表格中的同类标记按列对齐。

## 4.5 可用空间与内容越界

**`LAY-010`　分配顺序。** 先为当前对象、必需操作和状态留出可辨认的空间，再把余量分给表格、画布、趋势及长文本输入。日期、数值、单位和枚举按典型内容及操作图标确定宽度，搜索框、名称和描述优先伸缩。两列内容需要逐项对照时保持基线对齐；信息量悬殊时由主内容取得余量。禁止通过放大行高、重复标题、空卡片或空数据行填充视图。

**`LAY-011`　末尾表格。** 正文、页内标签、分栏、抽屉或对话框分别以自身可见内容区计算剩余高度。分页、表尾新增入口和底部提交区属于表格或容器的配套操作，不影响末尾表格的认定。多表纵排只由末尾表格承接余量，并排时各栏独立计算。

先扣除上方实际占高、容器内边距、边框、间距和底部操作，再为表头、合计行及横向滚动条保留位置。表体占满其余区域。无记录、加载中和末页不足时保持容器及页脚位置稳定。窗口过矮，连表头、一条完整数据行和页脚都无法容纳时，允许外层纵向滚动，保证每个操作可达。

在窗口改变、侧栏收展、工具栏换行、筛选区展开、标签激活、抽屉打开及字体或控件比例变化后，按实际可见尺寸重新计算。隐藏容器的零尺寸不用于确定页容量。临时消息不参与高度计算。

<p class="table-caption">表 4-4 内容越界时的处理顺序</p>

| 区域 | 优先调整 | 仍然放不下时 |
|---|---|---|
| 页标题、导航、树节点、表格名称 | 先收缩弹性留白，保留层级、对象编号和状态 | 单行末尾用“…”省略。若区别集中在末端则保留末端。可换行的详情标题优先完整换行 |
| 标识、文件名与路径 | 保留编号差异段、文件扩展名、路径根与末项 | 中间省略，如 `WTG-…-017`。中间层可展开。同屏对象缩略后仍重名时补充所属范围或唯一编号 |
| 描述、摘要与日志 | 详情正文自然换行，连续长串可在字符边界折行 | 卡片摘要最多两行，末尾省略并提供全文。日志原文保留缩进，允许局部横滚或切换自动换行 |
| 数值、单位、状态与时间 | 为符号、小数位、单位和状态标志预留宽度，次要信息另起一行 | 按第 8 章统一换算单位或扩展列宽。不得截断正负号、有效数字、单位或关键告警 |
| 表单与工具栏 | 先压缩可伸缩字段，再减少并列组数，标签、字段和单位作为整体移动 | 低频条件收入展开区，低频动作收入“更多”。当前范围、主动作及取消入口仍可见 |
| 下拉菜单、提示框与气泡 | 根据锚点可用空间翻转方向并移入可见区域 | 限制宽高，正文换行，长清单内部滚动。需要复制或操作的长内容使用可聚焦的气泡或详情 |
| 抽屉与对话框 | 宽高受当前视口约束，保留标题、关闭和底部操作，正文独立滚动 | 窄屏可全屏展示。软键盘弹出后，当前输入、错误提示和提交入口仍可滚动到达 |
| 表格与图形 | 表格按第 6.5 节处理，图形按容器重新计算坐标、标签和图例 | 浏览被限制在表体或画布内，不能撑宽整个页面。缩放后仍可定位对象 |

**`LAY-013`　缩略边界。** 按实际字体和可用宽度判断溢出，先扣除图标、徽标及操作区。恰好容纳时显示原文。省略号占用显示宽度，不按固定字符数截取，不拆分组合字符。容器、字体或内容改变后重新判断，空间恢复时自动显示全值。

表头与操作名称、控制确认中的目标及后果、告警等级和关键原因必须完整可读。普通单行输入在编辑时随光标水平滚动，多行输入内部滚动。缩略只改变呈现，搜索、排序、复制与导出均以对应授权范围内的完整内容为准，脱敏规则始终有效。

**`LAY-012`　消息不引起布局重排。** 临时消息、通知、确认框和提示气泡使用独立浮层，不向正文、表格或工具栏插入占高元素。

字段校验和常驻状态使用预留的提示位置。说明超长时在原位置显示摘要并提供完整原因。滚动锁定前后保留滚动条占位，避免弹窗使页面左右跳动。

消息出现、更新、聚合和消失均不得改变原控件位置、表格容量、图形尺寸及滚动位置。

---

# 5. 风格设计规范

**种子参数 → 生成规则 → 主题令牌 → 组件参数**。第 4 章规定区域如何组织，本章规定同一份主题配方如何控制这些区域和其中的组件。

## 5.1 种子参数（Seed Tokens）

每份主题配方由布局、配色、文字和控件四组种子构成。模板提供初值，用户选择覆盖相应字段。每款模板单独保存。恢复模板只重置当前款。

### 5.1.1 参数归属

以 Theme Studio 4.11 的独立选择为计数单位，**左侧 8 个目录共 32 项种子选项**。预览区另有 1 项浅色／深色切换，合计 33 项。表中包括条件显示、暂时停用的选项。模板分类和款式共同选择一个模板，色板与取色器共同设置一个主色。预览分辨率、缩放和预览内容不进入配方。

<p class="table-caption">表 5-1 插件选项与配方字段逐项对应</p>

| 位置 | 项数 | 选项与写入字段 | 字段数 |
|---|---:|---|---:|
| 风格模板 | 1 | 模板 `template`，选定后载入该款的完整配方 | 1 |
| 页面布局 | 4 | 布局 `layout`、转角 `corner`、二级选中 `navMark`、顶栏 `barSize` | 4 |
| 一级菜单与用户入口 | 5 | 一级位置 `dockPos`、选中样式 `dockStyle`、菜单内容 `dockLabels`、用户菜单 `accountAt`、用户信息 `accountSize` | 5 |
| 侧栏与正文 | 5 | 侧栏宽度 `sideWidth`、初始侧栏 `sideInitial`、侧栏滚动条 `sideBar`、正文滚动条 `bodyBar`、正文边距 `contentGap` | 5 |
| 主色与配色 | 4 | 品牌色 `primary`、配色关系 `harmony`、背景色系 `bg`、色调 `temp`、`sharp`、`chroma` 三字段联动 | 6 |
| 背景与渐变 | 4 | 搭配按当前模式写入 `lightScheme` 或 `darkScheme`，图案 `gradient`、方向 `angle`、浓度 `strength` | 5 |
| 文字风格 | 4 | 文字比例 `typeScale`、字体组合 `cn/en/num`、字重组合 `weight/heading`、行距组合 `leading/spacing` | 8 |
| 控件风格 | 5 | 控件比例 `controlScale`、材质 `material`、圆角 `radius`、轮廓线 `stroke`、层次组合 `shadow/motion` | 6 |
| 左侧合计 | **32** | 按字段归属去重，模板载入和布局重置引起的联动不重复计数 | **40** |
| 预览区 | 1 | 浅色／深色 `dark`，切换显示并决定当前编辑的背景搭配 | 1 |
| 全部选择 | **33** | 直接选择或成组写入 | **41** |

`theme.json` 共 59 个字段。41 个选择字段与下列 16 个内部基准字段合计 **57 个配方参数**。另有 `version`、`elementPlus` 两个版本字段。应用语义令牌和组件变量单独生成，不计入种子选项。

- 模板决定的 3 个基准字段为面板彩度比例 `surface`、字号级比 `ratio`、结构分隔线混色比例 `edge`。
- 12 款模板共用的 13 个基准字段为 `fontSize`、`density`、`control`、`unit`、`icon`、`smallGap`、`largeGap`、`padX`、`rowH`、`tagH`、`checkW`、`swW`、`swH`。比例调整只影响派生值。

### 5.1.2 默认配方

首次使用且没有保存记录时，采用科技类“深海遥测”。表 5-2 只规定初始化与恢复该款时的默认输入。切换模板读取该款已保存的配方，未保存时读取该款初值。修改种子后，后续计算一律读取当前配方。

<p class="table-caption">表 5-2 默认种子参数</p>

| 范围 | 字段 | 默认值（按字段顺序） |
|---|---|---|
| 模板与明暗 | `template`、`dark` | `tech-ocean`、`1` |
| 页面布局 | `layout`、`corner`、`navMark`、`barSize` | `0`、`2`、`0`、`1` |
| 一级菜单 | `dockPos`、`dockStyle`、`dockLabels` | `0`、`0`、`0` |
| 用户入口 | `accountAt`、`accountSize` | `1`、`1` |
| 侧栏与正文 | `sideWidth`、`sideInitial`、`sideBar`、`bodyBar`、`contentGap` | `1`、`0`、`1`、`1`、`1` |
| 主色与搭配 | `primary`、`harmony`、`bg` | `#039CEA`、`2`、`3` |
| 色调 | `temp`、`sharp`、`chroma` | `0`、`2`、`2` |
| 背景与渐变 | `lightScheme`、`darkScheme`、`gradient`、`angle`、`strength`、`surface` | `0`、`0`、`2`、`135`、`60`、`90` |
| 文字比例与字体 | `typeScale`、`cn`、`en`、`num` | `100`、`1`、`1`、`0` |
| 排版 | `fontSize`、`ratio`、`weight`、`heading`、`leading`、`spacing` | `14`、`1.12`、`400`、`500`、`1.4`、`0` |
| 控件基准 | `controlScale`、`density`、`control`、`unit`、`icon` | `100`、`1`、`32`、`4`、`16` |
| 控件尺寸 | `smallGap`、`largeGap`、`padX`、`rowH`、`tagH`、`checkW`、`swW`、`swH` | `6`、`8`、`15`、`40`、`24`、`16`、`40`、`20` |
| 材质与边界 | `material`、`radius`、`stroke`、`edge` | `0`、`6`、`1`、`14` |
| 层次 | `shadow`、`motion` | `2`、`220` |

枚举从零开始。默认采用一体环抱、顶栏居中、侧栏底部账号和自动滚动条。深色、互补色、深海科技蓝、光晕及仪表字体为初始组合。文字与控件均为原始比例，控件为实色、微圆、细线、悬浮。

## 5.2 生成规则

`VIS-012`、`VIS-013`　以 `theme.json` 的完整种子复现主题。先计算比例与明暗色板，再生成应用语义令牌 `--app-*`，随后映射到 Element Plus 的 `--el-*`，最后按材质和布局作用域覆盖。明暗共用一份配方，`:root` 提供浅色值，`html.dark` 覆盖深色值。布尔选择 `dark` 决定当前显示。下文以 `--app-*` 的后缀表示应用令牌。

### 5.2.1 布局与作用域

`template` 提供初值，`layout` 选择第 4 章的区域关系。`barSize` 按低矮、标准、舒展换算为 46、58、72 像素，`sideWidth` 按窄、标准、宽换算为 164、204、248 像素，`contentGap` 按紧凑、标准、宽松换算为 12、20、30 像素。布局容器覆盖根节点的同名尺寸。菜单位置、账号归属、侧栏展开状态与滚动策略按表 4-2 选择结构或样式分支，直接作用于相应区域。

### 5.2.2 主色、搭配与状态色

<p class="table-caption">表 5-3 配色种子及色板生成</p>

| 种子 | 输入含义 | 生成规则 |
|---|---|---|
| `primary` | 当前品牌色 | 转入 `OKLCH`，取色相与彩度。无色相时用 245°。超出 `sRGB` 时每次保留 89% 彩度，最多 28 次 |
| `temp`、`sharp`、`chroma` | 色温、对比档、彩度档 | 色温依次偏移 −14°、0°、14°。对比档以中档为零，低、高档分别减一、加一。彩度倍率依次为 0.65、1、1.24 |
| `harmony` | 同色系、邻近色、互补色、分裂互补、三角色 | 五个色相偏移依次取 `0/0/0/0/0`、`0/30/−30/60/−60`、`0/180/160/20/200`、`0/150/210/35/−35`、`0/120/240/60/180`。第二项生成辅色 |
| `bg`、`surface` | 中性灰、跟随主色、浓郁同色、深海科技蓝、暖砂、青松、雾蓝 | 背景色相依次为 250°、主色、主色、258°、70°、162°、221°。基础彩度依次为 0.005、0.030、0.068、0.126、0.043、0.056、0.060，再乘彩度倍率。面板彩度再乘当前 `surface` 百分比 |

**`VIS-001`、`VIS-002`**　浅、深页面基础明度分别为 0.965、0.177，面板为 0.990、0.255。

每提高一档对比，面板明度分别降低 0.006、0.012。冷色混入 `#3D80DB`，暖色混入 `#FFA649`，浅色占 5%，深色占 6%。

标题、正文、次要文字分别保留背景彩度的 21%、32%、38%。常规正文与候选底色的对比目标为 5.3，辅助文字和主色为 4.56。

对比不足时，浅色主题向黑、深色主题向白按整数百分比二分调整。检查底色包括页面、渐变中点和端点、双色光源、面板、控件与弹层。

**`VIS-003`、`VIS-009`**　主操作色 `action-primary` 从浅色明度 0.505、深色明度 0.788 起算，彩度上限 0.245。

每次沿增大对比的方向调整明度 0.008，最多 42 次，起始对比门槛 4.55。正常、警告、故障、信息独立取色相和彩度 `155°/0.148`、`65°/0.164`、`22°/0.213`、`245°/0.105`，映射 `status-healthy/warning/fault/info`，同时显示状态文字或图标。

**`VIS-008`**　`brand-base` 引用 `action-primary`。悬停、按下分别混入 8%、16% 主文字色。

中间、柔和、禁用和浅底分别混入 50%、70%、80%、90% 面板色。实心按钮前景取 `on-*`，浅色为 `#FFFFFF`，深色为 `#071321`。普通按钮使用正文色。焦点、错误、选中与禁用分别取值。

**`VIS-010`**　`trend-1` 至 `trend-10` 循环使用五个偏移。非同色系的后五色另偏移 18°，彩度保留 68%。非零偏移的色相归一至一周后，低于 50° 或高于 295° 时沿对应边界镜像折回。首色使用主操作色，第二色对比目标 4.56，余色为 3.15。同一信号跨图沿用序号，目标值增加虚线标识。

### 5.2.3 背景与渐变

浅色、深色分别保存 `lightScheme`、`darkScheme`，默认自动搭配。背景按页面、面板、控件、浮层四层生成。表中“主辅”表示依次混入主色、辅色，混入量分别按所列比例的四分之三、四分之一取整。中性底、亮底和暗底使用同色温下的零彩度基色。

<p class="table-caption">表 5-4 背景搭配对各层的影响</p>

| 搭配 | 页面 bg-page | 面板 bg-surface | 控件 control-bg | 浮层 bg-popup |
|---|---|---|---|---|
| 自动搭配 | 页面基色 | 面板基色 | 跟随面板 | 明度浅 0.985、深 0.303 |
| 低彩中性 | 中性底 78%，再主辅 4% | 中性底 65% | 中性底加主辅 6% | 亮底 45% |
| 主色浸染 | 主辅 17% | 主辅 8% | 面板基色加主辅 15% | 亮底 32%，再主辅 6% |
| 辅色映衬 | 辅色 13% | 辅色 5% | 面板基色加主色 9% | 辅色 10% |
| 明晰分层 | 暗底 40%，再主辅 7% | 亮底 27% | 面板基色加暗底 22% | 亮底 54% |
| 柔和融合 | 主辅 9% | 页面基色 46%，再主辅 7% | 面板基色加亮底 34% | 辅色 14% |

`gradient` 依次为纯色、线性、光晕、双色、双光源、聚光、网格、流光。`angle` 从正上方起每 45° 一档。`strength` 按百分比参与混合。纯色将 `page-image` 置为 `none`。自动搭配的终点按浓度向浅色减、深色加最多 0.143 明度，色相增加最多 48°。其余五款终点分别向主辅染色的中性底、主色、主色、辅色、辅色混合，比例依次为浓度的 70%、26%、34%、27%、33%，中点向终点混入 60%。切换材质不改变页面图案。

### 5.2.4 文字、图标与控件尺寸

**`VIS-004`、`VIS-005`**　文字和控件分别采用 `typeScale`、`controlScale`，按各自的比例换算。种子保留基准值，每次从基准换算，保留两位小数。

<p class="table-caption">表 5-5 文字和尺寸种子</p>

| 种子 | 输入含义 | 令牌与规则 |
|---|---|---|
| `cn/en/num` | 中文、西文、数字字体 | `font-family` 先西文后中文，`font-mono` 供数据列和指标使用 |
| `fontSize`、`ratio` | 正文字号与相邻级比 | 从缩放后的正文逐级乘或除级比，下限 11。说明、标签、正文、面板、区块、弹窗、指标、页标题、大指标对应 −2 至 6 级 |
| `weight/heading` | 正文与标题字重 | `font-weight-regular` 取前者，`font-weight-semibold` 与 `font-weight-strong` 取后者 |
| `leading/spacing` | 行高倍数与字距 | `line-height-body` 为倍数，`letter-spacing` 以像素计 |
| `density/control/unit/icon` | 密度、控件高度、间距基数与图标 | 后三者按控件比例缩放。密度每偏离标准一档，控件高度增减一个缩放后的间距基数。最终高度至少为正文字号加 12。图标取 `icon-size` |
| `smallGap/largeGap/padX` | 小号减量、大号增量、水平内边距 | 三项同步缩放。小号高度至少为正文加 6。对应 `--el-component-size-small/large` 与 `button-px` |
| `rowH/tagH/checkW/swW/swH` | 行高、标签高、勾选框边长、开关宽高 | 按控件比例生成 `row-height`、`tag-height`、`check-width`、`switch-width`、`switch-height` |

**`VIS-007`**　`space-1/2/3/4/5/6/8` 取缩放后间距基数的相应倍数。标准档下，表格单元格单侧垂直内边距取两倍并取整，工具栏间距与手机页边距取三倍，卡片内边距与卡片间距取四倍，区块间距取六倍。菜单项高度为控件高加 6。布局尺寸按第 4 章覆盖。

### 5.2.5 材质、轮廓与层次

**`VIS-006`**　`material` 作用于承载内容的表面，默认实色。表 5-6 中的百分比表示填充色的不透明度，文字和图标保持自身颜色。模糊只读取控件背后的内容。纯色背景不额外添加彩色渐变。

<p class="table-caption">表 5-6 材质与表面令牌</p>

| 材质 | 卡片 `--wh-glass` | 输入与普通按钮 `--wh-field` | 小浮层 `--wh-popup-fill` | 抽屉与对话框 `--wh-modal-fill` |
|---|---|---|---|---|
| 实色 | 面板色 | 控件色 | 浮层色 | 浮层色 |
| 微透 | 30% | 40% | 85% | 78% |
| 磨玻璃 | 浅色 56%，深色 48% | 48% | 74% | 浅色 54%，深色 55% |

磨玻璃的卡片底色先将面板色按浅色 18%、深色 82% 与白色混合，再施加表中透明度。背景模糊 18，饱和度 155%。承载面内的控件关闭重复模糊。不支持背景滤镜时，卡片、输入与浮层分别回退至 88%、64%、94% 不透明度。

<p class="table-caption">表 5-7 独立的边界与层次种子</p>

| 种子 | 选择 | 参数映射 |
|---|---|---|
| `radius` | 当前圆角半径 | `control-radius` 取原值。直角全部为 0，其余 `panel-radius`、`dialog-radius` 加 2，`card-radius` 加 4 |
| `stroke` | 无轮廓线、细线、加粗 | `outline-width` 取原值。`outline-color` 依次为透明、面板混入 26% 或 45% 主文字色。无轮廓线关闭装饰描边、内描边和边缘高光 |
| `edge` | 分隔线混色比例 | `border` 按该百分比把主文字色混入面板。`border-soft` 取该比例的 52% 并取整。`stroke-width` 保持 1，表格网格、焦点和错误提示独立 |
| `shadow/motion` | 层次与过渡时长 | `elevation-soft` 分别取透明、单层、双层阴影。`motion` 以毫秒计，快速过渡取 64% 并取整 |

## 5.3 主题令牌（Tokens）

第 5.2 节的计算结果写入主题根作用域。应用层使用 239 个 `--app-*` 令牌，Element Plus 全局层使用 137 个 `--el-*` 令牌。两层共 376 个名称，明暗模式共用名称。组件内部的同名覆盖、局部变量以及 `--wh-*` 材质和布局变量按作用域解析，单独处理。

<p class="table-caption">表 5-8 从种子到组件参数的映射</p>

| 种子参数 | 生成规则 | 主题令牌与局部引用 | 组件参数 |
|---|---|---|---|
| `primary`、`chroma`、明暗及背景组 | 色域和对比修正，再生成品牌阶梯 | `--app-action-primary` → `--app-brand-base` → `--el-color-primary` | 主按钮 `--el-button-bg-color` → `background-color` |
| `bg`、`surface`、明暗搭配、`material` | 计算浮层底色，按表 5-6 合成 | `--app-bg-popup` → `--wh-modal-fill` | 透明材质下抽屉 `--el-drawer-bg-color` → `background-color` |
| 面板与文字色组 | 浮层底色混入 33% 主文字色 | `--app-bg-popup`、`--app-text-primary` → `--wh-grid` | 带边框的描述表单元格 `border` |
| `typeScale`、`fontSize`、`ratio` | 缩放正文，再按级比升一级 | `--app-font-panel-title` | 面板标题 `font-size` |
| `weight`、`heading` | 分别选择正文与标题字重 | `--app-font-weight-regular`、`--app-font-weight-strong` | 正文、页标题 `font-weight` |
| `controlScale`、`control`、`density`、`unit`、缩放后字号 | 密度修正后应用字号下限 | `--app-control-height` → `--el-component-size` | 输入框 `--el-input-height` |
| `unit`、`controlScale`、`density` | 标准档取四倍缩放间距，每档增减一倍 | `--app-card-padding` | 卡片 `--el-card-padding` → `padding` |
| `radius` | 直角归零，其余加 4 像素 | `--app-card-radius` | 卡片 `--el-card-border-radius` |
| `stroke` | 装饰线宽与结构线宽分离 | `--app-outline-width` → `--wh-outline` | 卡片和抽屉 `border-width`，输入框内描边 |
| `barSize`、`sideWidth`、`contentGap` | 选取布局作用域尺寸 | `--app-header-height`、`--app-sidebar-width`、`--app-page-padding` | 顶栏高度、侧栏宽度、正文边距 |

### 5.3.1 应用与组件库的令牌关系

同一来源的令牌合并列出。箭头从来源指向使用者。对直接计算的令牌，规则名称对应第 5.2 节的同类输入。基础样式中独立定义的值沿用主题基础定义。布局覆盖优先于下列根作用域。

<details>
<summary>应用语义令牌（239 项）</summary>

- 配色与背景规则 → `--app-bg-page`、`--app-bg-surface`、`--app-bg-subtle`、`--app-text-primary`、`--app-text-regular`、`--app-text-secondary`、`--app-text-muted`、`--app-border`、`--app-border-soft`、`--app-action-primary`、`--app-status-info`、`--app-status-healthy`、`--app-status-warning`、`--app-status-fault`、`--app-status-disabled`、`--app-trend-1`、`--app-trend-2`、`--app-trend-3`、`--app-trend-4`、`--app-trend-5`、`--app-trend-6`、`--app-trend-7`、`--app-trend-8`、`--app-trend-9`、`--app-trend-10`、`--app-bg-popup`、`--app-bg-4`、`--app-bg-5`、`--app-control-bg`、`--app-bg-end`、`--app-page-image`、`--app-action-secondary`
- 基础定义 → `--app-text-inverse`、`--app-content-max-width`、`--app-sidebar-width`、`--app-font-weight-medium`、`--app-font-weight-bold`、`--app-line-height-tight`、`--app-line-height-compact`、`--app-control-width-compact`、`--app-control-width-short`、`--app-field-width-sm`、`--app-field-width-md`、`--app-field-width-lg`、`--app-table-scroll-height`、`--app-mobile-header-min-height`、`--app-mobile-nav-width`、`--app-dialog-width-sm`、`--app-dialog-width-md`、`--app-drawer-width-sm`、`--app-drawer-width-md`、`--app-drawer-width-lg`、`--app-chart-height-sm`、`--app-chart-height-md`、`--app-chart-height-lg`、`--app-chart-height-xl`、`--app-table-viewport-height`、`--app-layout-pane-min-width`、`--app-master-pane-width`、`--app-master-detail-min-height`、`--app-picker-max-height`、`--app-tooltip-max-width`、`--app-card-min-width`、`--app-row-min-height`、`--app-meter-height`、`--app-accent-width`、`--app-accent-height`、`--app-radius-pill`、`--app-status-dot-size`、`--app-help-icon-size`、`--app-flow-shared`、`--app-font-diagram-title`、`--app-font-relative-small`、`--app-line-height-single`、`--app-line-height-dense`、`--app-line-height-title`、`--app-line-height-normal`、`--app-line-height-relaxed`、`--app-line-thin`、`--app-line-strong`、`--app-line-accent`、`--app-line-dashed`、`--app-radius-circle`、`--app-radius-small`、`--app-diagram-radius`、`--app-space-hairline`、`--app-space-tiny`、`--app-space-compact`、`--app-space-medium`、`--app-diagram-dot-size`、`--app-diagram-line-length`、`--app-diagram-legend-gap`、`--app-task-node-padding-x`、`--app-task-node-padding-bottom`、`--app-relation-node-padding-x`、`--app-relation-node-gap`、`--app-relation-badge-padding-x`、`--app-table-label-gap`、`--app-flow-line-width`、`--app-flow-line-active-width`、`--app-task-line-width`、`--app-ring-width`、`--app-host-trend-width`、`--app-chart-line-width`、`--app-icon-stroke`、`--app-on-primary`、`--app-on-success`、`--app-on-warning`、`--app-on-danger`、`--app-on-info`、`--app-stroke-width`
- 尺寸与间距规则 → `--app-header-height`、`--app-page-padding`、`--app-page-padding-tablet`、`--app-page-padding-mobile`、`--app-section-gap`、`--app-card-gap`、`--app-toolbar-gap`、`--app-space-1`、`--app-space-2`、`--app-space-3`、`--app-space-4`、`--app-space-6`、`--app-space-8`、`--app-card-padding`、`--app-control-height`、`--app-table-row-padding`、`--app-menu-item-height`、`--app-space-5`、`--app-icon-size`、`--app-button-px`、`--app-row-height`、`--app-tag-height`、`--app-check-width`、`--app-switch-width`、`--app-switch-height`
- 文字与比例规则 → `--app-font-family`、`--app-font-page-title`、`--app-font-dialog-title`、`--app-font-section-title`、`--app-font-panel-title`、`--app-font-body`、`--app-font-label`、`--app-font-caption`、`--app-font-metric`、`--app-font-metric-lg`、`--app-font-weight-regular`、`--app-font-weight-semibold`、`--app-font-weight-strong`、`--app-line-height-body`、`--app-font-mono`、`--app-font-menu-icon`、`--app-letter-spacing`
- 轮廓与层次规则 → `--app-card-radius`、`--app-dialog-radius`、`--app-panel-radius`、`--app-control-radius`、`--app-elevation-soft`、`--app-outline-width`、`--app-outline-color`、`--app-motion`
- `--app-action-primary` → `--app-admin-primary`、`--app-brand-base`、`--app-link-base`、`--app-chart-cursor`、`--app-diagram-node-selected`、`--app-diagram-line-active`、`--app-icon-hover-color`、`--app-focus-ring-color`
- `--app-brand-base`、`--app-text-primary` → `--app-brand-hover`、`--app-brand-active`
- `--app-brand-base`、`--app-bg-surface` → `--app-brand-soft`、`--app-brand-disabled`、`--app-brand-subtle`、`--app-brand-medium`
- `--app-status-healthy` → `--app-success-base`、`--app-status-dot-healthy`
- `--app-success-base`、`--app-text-primary` → `--app-success-hover`、`--app-success-active`
- `--app-success-base`、`--app-bg-surface` → `--app-success-soft`、`--app-success-disabled`、`--app-success-subtle`、`--app-success-medium`
- `--app-status-warning` → `--app-warning-base`、`--app-diagram-node-missing`、`--app-status-dot-warning`
- `--app-warning-base`、`--app-text-primary` → `--app-warning-hover`、`--app-warning-active`
- `--app-warning-base`、`--app-bg-surface` → `--app-warning-soft`、`--app-warning-disabled`、`--app-warning-subtle`、`--app-warning-medium`
- `--app-status-fault` → `--app-danger-base`、`--app-status-dot-fault`
- `--app-danger-base`、`--app-text-primary` → `--app-danger-hover`、`--app-danger-active`
- `--app-danger-base`、`--app-bg-surface` → `--app-danger-soft`、`--app-danger-disabled`、`--app-danger-subtle`、`--app-danger-medium`
- `--app-status-info` → `--app-info-base`
- `--app-info-base`、`--app-text-primary` → `--app-info-hover`、`--app-info-active`
- `--app-info-base`、`--app-bg-surface` → `--app-info-soft`、`--app-info-disabled`、`--app-info-subtle`、`--app-info-medium`
- `--app-link-base`、`--app-text-primary` → `--app-link-hover`、`--app-link-active`
- `--app-link-base`、`--app-bg-surface` → `--app-link-soft`、`--app-link-disabled`、`--app-link-subtle`、`--app-link-medium`
- `--app-bg-popup` → `--app-tooltip-bg`
- `--app-text-primary` → `--app-tooltip-text`、`--app-point-picker-text`
- `--app-border` → `--app-tooltip-border`、`--app-diagram-node-border`
- `--app-border-soft` → `--app-chart-grid`
- `--app-text-secondary` → `--app-chart-axis`、`--app-diagram-line-color`
- `--app-bg-surface` → `--app-chart-bg`、`--app-diagram-node-bg`、`--app-device-card-bg`、`--app-host-card-bg`、`--app-task-node-bg`、`--app-relation-node-bg`
- `--app-text-regular` → `--app-chart-label`、`--app-icon-color`
- `--app-tooltip-bg` → `--app-chart-tooltip-bg`
- `--app-tooltip-text` → `--app-chart-tooltip-text`
- `--app-tooltip-border` → `--app-chart-tooltip-border`
- `--app-elevation-soft` → `--app-chart-tooltip-shadow`
- `--app-status-disabled` → `--app-diagram-node-readonly`
- `--app-bg-subtle` → `--app-module-card-bg`
- `--app-brand-subtle` → `--app-point-picker-selected`
- `--app-text-muted` → `--app-watermark-color`
- `--app-card-gap` → `--app-panel-gap`
- `--app-radius-circle` → `--app-avatar-circle-radius`

</details>

<details>
<summary>组件库全局令牌（137 项）</summary>

- 基础定义 → `--el-color-white`、`--el-color-black`、`--el-font-line-height-primary`、`--el-index-normal`、`--el-index-top`、`--el-index-popper`、`--el-border-radius-round`、`--el-border-radius-circle`、`--el-transition-duration-fast`、`--el-transition-function-ease-in-out-bezier`、`--el-transition-function-fast-bezier`、`--el-box-shadow`、`--el-box-shadow-light`、`--el-box-shadow-dark`、`--el-overlay-color`、`--el-overlay-color-light`、`--el-overlay-color-lighter`、`--el-mask-color`、`--el-mask-color-extra-light`、`--el-border-style`、`--el-popup-modal-opacity`、`--el-loading-spinner-size`、`--el-loading-fullscreen-spinner-size`、`--el-menu-horizontal-height`、`--el-menu-horizontal-sub-item-height`、`--el-menu-base-level-padding`、`--el-menu-level-padding`、`--el-menu-icon-width`
- 配色与背景规则 → `--el-color-primary-rgb`、`--el-color-success-rgb`、`--el-color-warning-rgb`、`--el-color-danger-rgb`、`--el-color-error-rgb`、`--el-color-info-rgb`、`--el-border-color-lighter`、`--el-border-color-extra-light`、`--el-border-color-dark`、`--el-border-color-darker`、`--el-fill-color`、`--el-fill-color-light`、`--el-fill-color-lighter`、`--el-fill-color-extra-light`、`--el-fill-color-dark`、`--el-fill-color-darker`
- 文字与比例规则 → `--el-font-size-extra-large`
- `--app-font-section-title` → `--el-font-size-large`
- `--app-font-panel-title` → `--el-font-size-medium`
- `--app-font-body` → `--el-font-size-base`
- `--app-font-label` → `--el-font-size-small`
- `--app-font-caption` → `--el-font-size-extra-small`
- `--app-font-family` → `--el-font-family`
- `--app-font-weight-semibold` → `--el-font-weight-primary`
- `--app-control-radius` → `--el-border-radius-base`
- 轮廓与层次规则 → `--el-border-radius-small`
- `--app-motion` → `--el-transition-duration`
- `--el-transition-duration`、`--el-transition-function-ease-in-out-bezier` → `--el-transition-all`
- `--el-transition-duration`、`--el-transition-function-fast-bezier` → `--el-transition-fade`、`--el-transition-md-fade`
- `--el-transition-duration-fast` → `--el-transition-fade-linear`
- `--el-transition-duration-fast`、`--el-transition-function-ease-in-out-bezier` → `--el-transition-border`、`--el-transition-box-shadow`、`--el-transition-color`
- 尺寸与间距规则 → `--el-component-size-large`、`--el-component-size-small`
- `--app-control-height` → `--el-component-size`
- `--app-brand-base` → `--el-color-primary`
- `--app-brand-hover` → `--el-color-primary-light-3`
- `--app-brand-medium` → `--el-color-primary-light-5`
- `--app-brand-soft` → `--el-color-primary-light-7`
- `--app-brand-disabled` → `--el-color-primary-light-8`
- `--app-brand-subtle` → `--el-color-primary-light-9`
- `--app-brand-active` → `--el-color-primary-dark-2`
- `--app-success-base` → `--el-color-success`
- `--app-success-hover` → `--el-color-success-light-3`
- `--app-success-medium` → `--el-color-success-light-5`
- `--app-success-soft` → `--el-color-success-light-7`
- `--app-success-disabled` → `--el-color-success-light-8`
- `--app-success-subtle` → `--el-color-success-light-9`
- `--app-success-active` → `--el-color-success-dark-2`
- `--app-warning-base` → `--el-color-warning`
- `--app-warning-hover` → `--el-color-warning-light-3`
- `--app-warning-medium` → `--el-color-warning-light-5`
- `--app-warning-soft` → `--el-color-warning-light-7`
- `--app-warning-disabled` → `--el-color-warning-light-8`
- `--app-warning-subtle` → `--el-color-warning-light-9`
- `--app-warning-active` → `--el-color-warning-dark-2`
- `--app-danger-base` → `--el-color-danger`、`--el-color-error`
- `--app-danger-hover` → `--el-color-danger-light-3`、`--el-color-error-light-3`
- `--app-danger-medium` → `--el-color-danger-light-5`、`--el-color-error-light-5`
- `--app-danger-soft` → `--el-color-danger-light-7`、`--el-color-error-light-7`
- `--app-danger-disabled` → `--el-color-danger-light-8`、`--el-color-error-light-8`
- `--app-danger-subtle` → `--el-color-danger-light-9`、`--el-color-error-light-9`
- `--app-danger-active` → `--el-color-danger-dark-2`、`--el-color-error-dark-2`
- `--app-info-base` → `--el-color-info`
- `--app-info-hover` → `--el-color-info-light-3`
- `--app-info-medium` → `--el-color-info-light-5`
- `--app-info-soft` → `--el-color-info-light-7`
- `--app-info-disabled` → `--el-color-info-light-8`
- `--app-info-subtle` → `--el-color-info-light-9`
- `--app-info-active` → `--el-color-info-dark-2`
- `--app-bg-surface` → `--el-bg-color`
- `--app-bg-page` → `--el-bg-color-page`
- `--app-bg-popup` → `--el-bg-color-overlay`
- `--app-text-primary` → `--el-text-color-primary`
- `--app-text-regular` → `--el-text-color-regular`
- `--app-text-secondary` → `--el-text-color-secondary`
- `--app-text-muted` → `--el-text-color-placeholder`
- `--app-status-disabled` → `--el-text-color-disabled`
- `--app-border` → `--el-border-color`
- `--app-border-soft` → `--el-border-color-light`
- `--app-control-bg` → `--el-fill-color-blank`
- `--app-elevation-soft` → `--el-box-shadow-lighter`
- `--el-fill-color-light` → `--el-disabled-bg-color`
- `--el-text-color-placeholder` → `--el-disabled-text-color`
- `--el-border-color-light` → `--el-disabled-border-color`
- `--app-stroke-width` → `--el-border-width`
- `--el-text-color-disabled` → `--el-border-color-hover`
- `--el-border-width`、`--el-border-style`、`--el-border-color` → `--el-border`
- `--el-border-color` → `--el-svg-monochrome-grey`、`--el-menu-border-color`
- `--el-color-black` → `--el-popup-modal-bg-color`
- `--el-color-primary` → `--el-menu-active-color`、`--el-menu-hover-text-color`
- `--el-text-color-primary` → `--el-menu-text-color`
- `--el-fill-color-blank` → `--el-menu-bg-color`
- `--el-color-primary-light-9` → `--el-menu-hover-bg-color`、`--el-menu-item-hover-fill`
- `--app-menu-item-height` → `--el-menu-item-height`
- `--el-menu-item-height`、`--app-space-compact` → `--el-menu-sub-item-height`
- `--el-font-size-base` → `--el-menu-item-font-size`

</details>

## 5.4 组件参数映射

**`VIS-011`**　先按参数查组件局部变量，再沿引用找到 Element Plus 全局变量和应用语义令牌。相同名称的局部变量只作用于匹配的组件和状态。弹出到页面根节点的组件从根节点取得明暗和材质。复合控件的子部件沿用其自身映射。

<p class="table-caption">表 5-9 组件参数映射入口</p>

| 组件 | 参数 | 对应令牌与覆盖 |
|---|---|---|
| Button、Link、Tag、CheckTag | 实心背景、前景、悬停、按下 | `--el-color-primary`、`on-primary`、`brand-hover`、`brand-active`。语义按钮按状态换色，普通按钮使用 `text-regular` |
| Input、Select、日期与时间选择器 | 高度、填充、占位、焦点 | `--el-component-size`、`control-bg`、`text-muted`、`action-primary`。透明表面改用 `--wh-field` |
| Checkbox、Radio、Switch、Slider | 尺寸、选中、禁用 | 勾选框取 `check-width`，开关取 `switch-width/height`。选中与禁用通过 `--el-color-primary` 和禁用色派生 |
| Card、Collapse、Descriptions、Table | 内边距、标题、标签底、网格 | `card-padding`、`font-panel-title`、`--wh-section`、`--wh-grid`。描述表标签与值共用连续分隔线 |
| Tree、Breadcrumb、Steps、Tabs、Menu | 底色、当前项、完成态 | 树及子节点、路径、简洁步骤条透出所在面板。当前项取主操作色，完成态取 `status-healthy` |
| Drawer、Dialog、MessageBox、Popover、Tooltip | 面层、遮罩、边缘、提示 | 大浮层取 `--wh-modal-fill`，小浮层取 `--wh-popup-fill`。遮罩取 `--wh-scrim`，工具提示取 `tooltip-bg/text/border`，禁止纯黑底 |
| 趋势图、指标与设备状态 | 序列、坐标轴、网格、游标、数值 | `trend-1` 至 `trend-10`、`chart-axis/grid/cursor`、`font-metric`、`font-mono`、`status-*` |

### 5.4.1 组件参数的逐项引用

下列各组按组件类名前缀及状态列出参数依赖，展开即可从令牌查到目标属性。先读取组件库定义，再应用相应材质、布局和状态的覆盖。多项来源表示共同参与计算、不同状态或回退关系，最终取值按匹配的选择器及 CSS 层叠顺序确定。仅列出引用令牌的参数，未绑定令牌的常量由组件库或布局规则管理。

<details>
<summary>Element Plus · alert（30 条）</summary>

- `.el-alert`　`--el-border-radius-base` → `--el-alert-border-radius-base`，`--el-alert-padding` → `padding`，`--el-alert-border-radius-base` → `border-radius`，`--el-color-white` → `background-color`，`--el-transition-duration-fast` → `transition`
- `.el-alert.is-light .el-alert__close-btn`　`--el-text-color-placeholder` → `color`
- `.el-alert.is-dark .el-alert__close-btn,.el-alert.is-dark .el-alert__description`　`--el-color-white` → `color`
- `.el-alert--primary`　`--el-color-primary-light-9` → `--el-alert-bg-color`
- `.el-alert--primary.is-light`　`--el-alert-bg-color` → `background-color`，`--el-color-primary` → `color`
- `.el-alert--primary.is-light .el-alert__description`　`--el-color-primary` → `color`
- `.el-alert--primary.is-dark`　`--el-color-primary` → `background-color`，`--el-color-white` → `color`
- `.el-alert--success`　`--el-color-success-light-9` → `--el-alert-bg-color`
- `.el-alert--success.is-light`　`--el-alert-bg-color` → `background-color`，`--el-color-success` → `color`
- `.el-alert--success.is-light .el-alert__description`　`--el-color-success` → `color`
- `.el-alert--success.is-dark`　`--el-color-success` → `background-color`，`--el-color-white` → `color`
- `.el-alert--info`　`--el-color-info-light-9` → `--el-alert-bg-color`
- `.el-alert--info.is-light`　`--el-alert-bg-color` → `background-color`，`--el-color-info` → `color`
- `.el-alert--info.is-light .el-alert__description`　`--el-color-info` → `color`
- `.el-alert--info.is-dark`　`--el-color-info` → `background-color`，`--el-color-white` → `color`
- `.el-alert--warning`　`--el-color-warning-light-9` → `--el-alert-bg-color`
- `.el-alert--warning.is-light`　`--el-alert-bg-color` → `background-color`，`--el-color-warning` → `color`
- `.el-alert--warning.is-light .el-alert__description`　`--el-color-warning` → `color`
- `.el-alert--warning.is-dark`　`--el-color-warning` → `background-color`，`--el-color-white` → `color`
- `.el-alert--error`　`--el-color-error-light-9` → `--el-alert-bg-color`
- `.el-alert--error.is-light`　`--el-alert-bg-color` → `background-color`，`--el-color-error` → `color`
- `.el-alert--error.is-light .el-alert__description`　`--el-color-error` → `color`
- `.el-alert--error.is-dark`　`--el-color-error` → `background-color`，`--el-color-white` → `color`
- `.el-alert .el-alert__icon`　`--el-alert-icon-size` → `font-size、width`
- `.el-alert .el-alert__icon.is-big`　`--el-alert-icon-large-size` → `font-size、width`
- `.el-alert__title`　`--el-alert-title-font-size` → `font-size`
- `.el-alert__title.with-description`　`--el-alert-title-with-description-font-size` → `font-size`
- `.el-alert .el-alert__description`　`--el-alert-description-font-size` → `font-size`
- `.el-alert .el-alert__close-btn`　`--el-alert-close-font-size` → `font-size`
- `.el-alert .el-alert__close-btn.is-customed`　`--el-alert-close-customed-font-size` → `font-size`

</details>

<details>
<summary>Element Plus · anchor（7 条）</summary>

- `.el-anchor`　`--el-bg-color` → `--el-anchor-bg-color`，`--el-text-color-secondary` → `--el-anchor-color`，`--el-color-primary` → `--el-anchor-active-color、--el-anchor-marker-bg-color`，`--el-text-color-regular` → `--el-anchor-hover-color`，`--el-anchor-bg-color` → `background-color`
- `.el-anchor__marker`　`--el-anchor-marker-bg-color` → `background-color`
- `.el-anchor.el-anchor--vertical .el-anchor__list`　`--el-anchor-padding-indent` → `padding-left`
- `.el-anchor__link`　`--el-anchor-font-size` → `font-size`，`--el-anchor-line-height` → `line-height`，`--el-anchor-color` → `color`，`--el-transition-duration` → `transition`
- `.el-anchor__link:hover,.el-anchor__link:focus`　`--el-hover-color` → `color`
- `.el-anchor__link:focus-visible`　`--el-border-radius-base` → `border-radius`，`--el-color-primary` → `outline`
- `.el-anchor__link.is-active`　`--el-anchor-active-color` → `color`

</details>

<details>
<summary>Element Plus · aside（1 条）</summary>

- `.el-aside`　`--el-aside-width` → `width`

</details>

<details>
<summary>Element Plus · autocomplete（11 条）</summary>

- `.el-autocomplete`　`--el-text-color-regular` → `--el-input-text-color`，`--el-border` → `--el-input-border`，`--el-border-color-hover` → `--el-input-hover-border、--el-input-hover-border-color`，`--el-color-primary` → `--el-input-focus-border、--el-input-focus-border-color`，`--el-border-color` → `--el-input-border-color`，`--el-border-radius-base` → `--el-input-border-radius`，`--el-fill-color-blank` → `--el-input-bg-color`，`--el-text-color-placeholder` → `--el-input-icon-color、--el-input-placeholder-color`，`--el-text-color-secondary` → `--el-input-clear-hover-color`，`--el-input-width` → `width`
- `.el-autocomplete__popper.el-popper`　`--el-bg-color-overlay` → `background`，`--el-border-color-light` → `border`，`--el-box-shadow-light` → `box-shadow`
- `.el-autocomplete__popper.el-popper .el-popper__arrow:before`　`--el-border-color-light` → `border`
- `.el-autocomplete-suggestion`　`--el-border-radius-base` → `border-radius`
- `.el-autocomplete-suggestion__header`　`--el-border-color-lighter` → `border-bottom`
- `.el-autocomplete-suggestion__footer`　`--el-border-color-lighter` → `border-top`
- `.el-autocomplete-suggestion li`　`--el-text-color-regular` → `color`，`--el-font-size-base` → `font-size`
- `.el-autocomplete-suggestion li:hover,.el-autocomplete-suggestion li.highlighted`　`--el-fill-color-light` → `background-color`
- `.el-autocomplete-suggestion li.divider`　`--el-color-black` → `border-top`
- `.el-autocomplete-suggestion.is-loading li`　`--el-text-color-secondary` → `color`
- `.el-autocomplete-suggestion.is-loading li:hover`　`--el-bg-color-overlay` → `background-color`

</details>

<details>
<summary>Element Plus · avatar（6 条）</summary>

- `.el-avatar`　`--el-color-white` → `--el-avatar-text-color`，`--el-text-color-disabled` → `--el-avatar-bg-color`，`--el-border-radius-base` → `--el-avatar-border-radius`，`--el-avatar-text-color` → `color`，`--el-avatar-bg-color` → `background`，`--el-avatar-size` → `width、height`，`--el-avatar-text-size` → `font-size`
- `.el-avatar--square`　`--el-avatar-border-radius` → `border-radius`
- `.el-avatar--icon`　`--el-avatar-icon-size` → `font-size`
- `.el-avatar-group .el-avatar`　`--el-border-color-extra-light` → `border`
- `.el-avatar-group .el-avatar:not(:first-child)`　`--el-avatar-group-item-gap` → `margin-left`
- `.el-avatar-group__collapse-avatars .el-avatar:not(:first-child)`　`--el-avatar-group-collapse-item-gap` → `margin-left`

</details>

<details>
<summary>Element Plus · backtop（2 条）</summary>

- `.el-backtop`　`--el-bg-color-overlay` → `--el-backtop-bg-color`，`--el-color-primary` → `--el-backtop-text-color`，`--el-border-color-extra-light` → `--el-backtop-hover-bg-color`，`--el-backtop-bg-color` → `background-color`，`--el-backtop-text-color` → `color`，`--el-box-shadow-lighter` → `box-shadow`
- `.el-backtop:hover`　`--el-backtop-hover-bg-color` → `background-color`

</details>

<details>
<summary>Element Plus · badge（8 条）</summary>

- `.el-badge`　`--el-color-danger` → `--el-badge-bg-color`
- `.el-badge__content`　`--el-badge-bg-color` → `background-color`，`--el-badge-radius` → `border-radius`，`--el-color-white` → `color`，`--el-badge-font-size` → `font-size`，`--el-badge-size` → `height`，`--el-badge-padding` → `padding`，`--el-bg-color` → `border`
- `.el-badge__content.is-fixed`　`--el-badge-size` → `right`，`--el-index-normal` → `z-index`
- `.el-badge__content--primary`　`--el-color-primary` → `background-color`
- `.el-badge__content--success`　`--el-color-success` → `background-color`
- `.el-badge__content--warning`　`--el-color-warning` → `background-color`
- `.el-badge__content--info`　`--el-color-info` → `background-color`
- `.el-badge__content--danger`　`--el-color-danger` → `background-color`

</details>

<details>
<summary>Element Plus · breadcrumb（5 条）</summary>

- `.el-breadcrumb__separator`　`--el-text-color-placeholder` → `color`
- `.el-breadcrumb__inner`　`--el-text-color-regular` → `color`
- `.el-breadcrumb__inner.is-link,.el-breadcrumb__inner a`　`--el-transition-color` → `transition`，`--el-text-color-primary` → `color`
- `.el-breadcrumb__inner.is-link:hover,.el-breadcrumb__inner a:hover`　`--el-color-primary` → `color`
- `.el-breadcrumb__item:last-child .el-breadcrumb__inner,.el-breadcrumb__item:last-child .el-breadcrumb__inner:hover,.el-breadcrumb__item:last-child .el-breadcrumb__inner a,.el-breadcrumb__item:last-child .el-breadcrumb__inner a:hover`　`--el-text-color-regular` → `color`

</details>

<details>
<summary>Element Plus · button（92 条）</summary>

- `.el-button-group>.el-button:first-child:last-child`　`--el-border-radius-base` → `border-top-right-radius、border-bottom-right-radius、border-top-left-radius、border-bottom-left-radius`
- `.el-button-group>.el-button:first-child:last-child.is-round`　`--el-border-radius-round` → `border-radius`
- `.el-button-group--horizontal .el-button--primary:first-child`　`--el-button-divide-border-color` → `border-right-color`
- `.el-button-group--horizontal .el-button--primary:last-child`　`--el-button-divide-border-color` → `border-left-color`
- `.el-button-group--horizontal .el-button--primary:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-left-color、border-right-color`
- `.el-button-group--horizontal .el-button--success:first-child`　`--el-button-divide-border-color` → `border-right-color`
- `.el-button-group--horizontal .el-button--success:last-child`　`--el-button-divide-border-color` → `border-left-color`
- `.el-button-group--horizontal .el-button--success:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-left-color、border-right-color`
- `.el-button-group--horizontal .el-button--warning:first-child`　`--el-button-divide-border-color` → `border-right-color`
- `.el-button-group--horizontal .el-button--warning:last-child`　`--el-button-divide-border-color` → `border-left-color`
- `.el-button-group--horizontal .el-button--warning:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-left-color、border-right-color`
- `.el-button-group--horizontal .el-button--danger:first-child`　`--el-button-divide-border-color` → `border-right-color`
- `.el-button-group--horizontal .el-button--danger:last-child`　`--el-button-divide-border-color` → `border-left-color`
- `.el-button-group--horizontal .el-button--danger:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-left-color、border-right-color`
- `.el-button-group--horizontal .el-button--info:first-child`　`--el-button-divide-border-color` → `border-right-color`
- `.el-button-group--horizontal .el-button--info:last-child`　`--el-button-divide-border-color` → `border-left-color`
- `.el-button-group--horizontal .el-button--info:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-left-color、border-right-color`
- `.el-button-group--horizontal>.el-dropdown>.el-button`　`--el-button-divide-border-color` → `border-left-color`
- `.el-button-group--vertical>.el-dropdown>.el-button`　`--el-button-divide-border-color` → `border-left-color`
- `.el-button-group--vertical .el-button--primary:first-child`　`--el-button-divide-border-color` → `border-bottom-color`
- `.el-button-group--vertical .el-button--primary:last-child`　`--el-button-divide-border-color` → `border-top-color`
- `.el-button-group--vertical .el-button--primary:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-top-color、border-bottom-color`
- `.el-button-group--vertical .el-button--success:first-child`　`--el-button-divide-border-color` → `border-bottom-color`
- `.el-button-group--vertical .el-button--success:last-child`　`--el-button-divide-border-color` → `border-top-color`
- `.el-button-group--vertical .el-button--success:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-top-color、border-bottom-color`
- `.el-button-group--vertical .el-button--warning:first-child`　`--el-button-divide-border-color` → `border-bottom-color`
- `.el-button-group--vertical .el-button--warning:last-child`　`--el-button-divide-border-color` → `border-top-color`
- `.el-button-group--vertical .el-button--warning:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-top-color、border-bottom-color`
- `.el-button-group--vertical .el-button--danger:first-child`　`--el-button-divide-border-color` → `border-bottom-color`
- `.el-button-group--vertical .el-button--danger:last-child`　`--el-button-divide-border-color` → `border-top-color`
- `.el-button-group--vertical .el-button--danger:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-top-color、border-bottom-color`
- `.el-button-group--vertical .el-button--info:first-child`　`--el-button-divide-border-color` → `border-bottom-color`
- `.el-button-group--vertical .el-button--info:last-child`　`--el-button-divide-border-color` → `border-top-color`
- `.el-button-group--vertical .el-button--info:not(:first-child):not(:last-child)`　`--el-button-divide-border-color` → `border-top-color、border-bottom-color`
- `.el-button`　`--el-font-weight-primary` → `--el-button-font-weight`，`--el-border-color` → `--el-button-border-color`，`--el-fill-color-blank` → `--el-button-bg-color、--el-button-disabled-bg-color`，`--el-text-color-regular` → `--el-button-text-color`，`--el-disabled-text-color` → `--el-button-disabled-text-color`，`--el-border-color-light` → `--el-button-disabled-border-color`，`--el-color-primary` → `--el-button-hover-text-color、--el-button-active-border-color`，`--el-color-primary-light-9` → `--el-button-hover-bg-color`，`--el-color-primary-light-7` → `--el-button-hover-border-color`，`--el-button-hover-text-color` → `--el-button-active-text-color`，`--el-button-hover-bg-color` → `--el-button-active-bg-color`，`--el-color-primary-light-5` → `--el-button-outline-color`，`--el-text-color-secondary` → `--el-button-hover-link-text-color`，`--el-text-color-primary` → `--el-button-active-color`，`--el-button-text-color` → `color`，`--el-button-font-weight` → `font-weight`，`--el-button-bg-color` → `background-color`，`--el-border` → `border`，`--el-button-border-color` → `border-color`
- `.el-button:hover`　`--el-button-hover-text-color` → `color`，`--el-button-hover-border-color` → `border-color`，`--el-button-hover-bg-color` → `background-color`
- `.el-button:active`　`--el-button-active-text-color` → `color`，`--el-button-active-border-color` → `border-color`，`--el-button-active-bg-color` → `background-color`
- `.el-button:focus-visible`　`--el-button-outline-color` → `outline`
- `.el-button`　`--el-font-size-base` → `font-size`，`--el-border-radius-base` → `border-radius`
- `.el-button.is-plain`　`--el-color-primary` → `--el-button-hover-text-color、--el-button-hover-border-color`，`--el-fill-color-blank` → `--el-button-hover-bg-color`
- `.el-button.is-active`　`--el-button-active-text-color` → `color`，`--el-button-active-border-color` → `border-color`，`--el-button-active-bg-color` → `background-color`
- `.el-button.is-disabled,.el-button.is-disabled:hover`　`--el-button-disabled-text-color` → `color`，`--el-button-disabled-bg-color` → `background-color`，`--el-button-disabled-border-color` → `border-color`
- `.el-button.is-loading:before`　`--el-mask-color-extra-light` → `background-color`
- `.el-button.is-round`　`--el-border-radius-round` → `border-radius`
- `.el-button.is-dashed`　`--el-color-primary` → `--el-button-hover-text-color、--el-button-hover-border-color`，`--el-fill-color-blank` → `--el-button-hover-bg-color`
- `.el-button.is-text`　`--el-button-text-color` → `color`
- `.el-button.is-text.is-disabled`　`--el-button-disabled-text-color` → `color`
- `.el-button.is-text:not(.is-disabled):hover`　`--el-fill-color-light` → `background-color`
- `.el-button.is-text:not(.is-disabled):focus-visible`　`--el-button-outline-color` → `outline`
- `.el-button.is-text:not(.is-disabled):active`　`--el-fill-color` → `background-color`
- `.el-button.is-text:not(.is-disabled).is-has-bg`　`--el-fill-color-light` → `background-color`
- `.el-button.is-text:not(.is-disabled).is-has-bg:hover`　`--el-fill-color` → `background-color`
- `.el-button.is-text:not(.is-disabled).is-has-bg:active`　`--el-fill-color-dark` → `background-color`
- `.el-button.is-link`　`--el-button-text-color` → `color`
- `.el-button.is-link:hover`　`--el-button-hover-link-text-color` → `color`
- `.el-button.is-link.is-disabled`　`--el-button-disabled-text-color` → `color`
- `.el-button.is-link:not(.is-disabled):active`　`--el-button-active-color` → `color`
- `.el-button--text`　`--el-color-primary` → `color`
- `.el-button--text.is-disabled`　`--el-button-disabled-text-color` → `color`
- `.el-button--text:not(.is-disabled):hover`　`--el-color-primary-light-3` → `color`
- `.el-button--text:not(.is-disabled):active`　`--el-color-primary-dark-2` → `color`
- `.el-button--primary`　`--el-color-white` → `--el-button-text-color、--el-button-hover-text-color、--el-button-disabled-text-color`，`--el-color-primary` → `--el-button-bg-color、--el-button-border-color`，`--el-color-primary-light-5` → `--el-button-outline-color、--el-button-hover-link-text-color、--el-button-disabled-bg-color、--el-button-disabled-border-color`，`--el-color-primary-dark-2` → `--el-button-active-color、--el-button-active-bg-color、--el-button-active-border-color`，`--el-color-primary-light-3` → `--el-button-hover-bg-color、--el-button-hover-border-color`
- `.el-button--primary.is-plain,.el-button--primary.is-text,.el-button--primary.is-link`　`--el-color-primary` → `--el-button-text-color、--el-button-hover-bg-color、--el-button-hover-border-color`，`--el-color-primary-light-9` → `--el-button-bg-color`，`--el-color-primary-light-5` → `--el-button-border-color`，`--el-color-white` → `--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--primary.is-plain.is-disabled,.el-button--primary.is-plain.is-disabled:hover,.el-button--primary.is-plain.is-disabled:focus,.el-button--primary.is-plain.is-disabled:active,.el-button--primary.is-text.is-disabled,.el-button--primary.is-text.is-disabled:hover,.el-button--primary.is-text.is-disabled:focus,.el-button--primary.is-text.is-disabled:active,.el-button--primary.is-link.is-disabled,.el-button--primary.is-link.is-disabled:hover,.el-button--primary.is-link.is-disabled:focus,.el-button--primary.is-link.is-disabled:active`　`--el-color-primary-light-5` → `color`，`--el-color-primary-light-9` → `background-color`，`--el-color-primary-light-8` → `border-color`
- `.el-button--primary.is-dashed`　`--el-color-primary` → `--el-button-text-color、--el-button-hover-text-color`，`--el-color-primary-light-9` → `--el-button-bg-color、--el-button-hover-bg-color、--el-button-active-bg-color`，`--el-color-primary-light-5` → `--el-button-border-color`，`--el-color-primary-light-3` → `--el-button-hover-border-color`，`--el-color-primary-dark-2` → `--el-button-active-text-color、--el-button-active-border-color`
- `.el-button--primary.is-dashed.is-disabled,.el-button--primary.is-dashed.is-disabled:hover,.el-button--primary.is-dashed.is-disabled:focus,.el-button--primary.is-dashed.is-disabled:active`　`--el-color-primary-light-5` → `color`，`--el-color-primary-light-9` → `background-color`，`--el-color-primary-light-8` → `border-color`
- `.el-button--success`　`--el-color-white` → `--el-button-text-color、--el-button-hover-text-color、--el-button-disabled-text-color`，`--el-color-success` → `--el-button-bg-color、--el-button-border-color`，`--el-color-success-light-5` → `--el-button-outline-color、--el-button-hover-link-text-color、--el-button-disabled-bg-color、--el-button-disabled-border-color`，`--el-color-success-dark-2` → `--el-button-active-color、--el-button-active-bg-color、--el-button-active-border-color`，`--el-color-success-light-3` → `--el-button-hover-bg-color、--el-button-hover-border-color`
- `.el-button--success.is-plain,.el-button--success.is-text,.el-button--success.is-link`　`--el-color-success` → `--el-button-text-color、--el-button-hover-bg-color、--el-button-hover-border-color`，`--el-color-success-light-9` → `--el-button-bg-color`，`--el-color-success-light-5` → `--el-button-border-color`，`--el-color-white` → `--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--success.is-plain.is-disabled,.el-button--success.is-plain.is-disabled:hover,.el-button--success.is-plain.is-disabled:focus,.el-button--success.is-plain.is-disabled:active,.el-button--success.is-text.is-disabled,.el-button--success.is-text.is-disabled:hover,.el-button--success.is-text.is-disabled:focus,.el-button--success.is-text.is-disabled:active,.el-button--success.is-link.is-disabled,.el-button--success.is-link.is-disabled:hover,.el-button--success.is-link.is-disabled:focus,.el-button--success.is-link.is-disabled:active`　`--el-color-success-light-5` → `color`，`--el-color-success-light-9` → `background-color`，`--el-color-success-light-8` → `border-color`
- `.el-button--success.is-dashed`　`--el-color-success` → `--el-button-text-color、--el-button-hover-text-color`，`--el-color-success-light-9` → `--el-button-bg-color、--el-button-hover-bg-color、--el-button-active-bg-color`，`--el-color-success-light-5` → `--el-button-border-color`，`--el-color-success-light-3` → `--el-button-hover-border-color`，`--el-color-success-dark-2` → `--el-button-active-text-color、--el-button-active-border-color`
- `.el-button--success.is-dashed.is-disabled,.el-button--success.is-dashed.is-disabled:hover,.el-button--success.is-dashed.is-disabled:focus,.el-button--success.is-dashed.is-disabled:active`　`--el-color-success-light-5` → `color`，`--el-color-success-light-9` → `background-color`，`--el-color-success-light-8` → `border-color`
- `.el-button--warning`　`--el-color-white` → `--el-button-text-color、--el-button-hover-text-color、--el-button-disabled-text-color`，`--el-color-warning` → `--el-button-bg-color、--el-button-border-color`，`--el-color-warning-light-5` → `--el-button-outline-color、--el-button-hover-link-text-color、--el-button-disabled-bg-color、--el-button-disabled-border-color`，`--el-color-warning-dark-2` → `--el-button-active-color、--el-button-active-bg-color、--el-button-active-border-color`，`--el-color-warning-light-3` → `--el-button-hover-bg-color、--el-button-hover-border-color`
- `.el-button--warning.is-plain,.el-button--warning.is-text,.el-button--warning.is-link`　`--el-color-warning` → `--el-button-text-color、--el-button-hover-bg-color、--el-button-hover-border-color`，`--el-color-warning-light-9` → `--el-button-bg-color`，`--el-color-warning-light-5` → `--el-button-border-color`，`--el-color-white` → `--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--warning.is-plain.is-disabled,.el-button--warning.is-plain.is-disabled:hover,.el-button--warning.is-plain.is-disabled:focus,.el-button--warning.is-plain.is-disabled:active,.el-button--warning.is-text.is-disabled,.el-button--warning.is-text.is-disabled:hover,.el-button--warning.is-text.is-disabled:focus,.el-button--warning.is-text.is-disabled:active,.el-button--warning.is-link.is-disabled,.el-button--warning.is-link.is-disabled:hover,.el-button--warning.is-link.is-disabled:focus,.el-button--warning.is-link.is-disabled:active`　`--el-color-warning-light-5` → `color`，`--el-color-warning-light-9` → `background-color`，`--el-color-warning-light-8` → `border-color`
- `.el-button--warning.is-dashed`　`--el-color-warning` → `--el-button-text-color、--el-button-hover-text-color`，`--el-color-warning-light-9` → `--el-button-bg-color、--el-button-hover-bg-color、--el-button-active-bg-color`，`--el-color-warning-light-5` → `--el-button-border-color`，`--el-color-warning-light-3` → `--el-button-hover-border-color`，`--el-color-warning-dark-2` → `--el-button-active-text-color、--el-button-active-border-color`
- `.el-button--warning.is-dashed.is-disabled,.el-button--warning.is-dashed.is-disabled:hover,.el-button--warning.is-dashed.is-disabled:focus,.el-button--warning.is-dashed.is-disabled:active`　`--el-color-warning-light-5` → `color`，`--el-color-warning-light-9` → `background-color`，`--el-color-warning-light-8` → `border-color`
- `.el-button--danger`　`--el-color-white` → `--el-button-text-color、--el-button-hover-text-color、--el-button-disabled-text-color`，`--el-color-danger` → `--el-button-bg-color、--el-button-border-color`，`--el-color-danger-light-5` → `--el-button-outline-color、--el-button-hover-link-text-color、--el-button-disabled-bg-color、--el-button-disabled-border-color`，`--el-color-danger-dark-2` → `--el-button-active-color、--el-button-active-bg-color、--el-button-active-border-color`，`--el-color-danger-light-3` → `--el-button-hover-bg-color、--el-button-hover-border-color`
- `.el-button--danger.is-plain,.el-button--danger.is-text,.el-button--danger.is-link`　`--el-color-danger` → `--el-button-text-color、--el-button-hover-bg-color、--el-button-hover-border-color`，`--el-color-danger-light-9` → `--el-button-bg-color`，`--el-color-danger-light-5` → `--el-button-border-color`，`--el-color-white` → `--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--danger.is-plain.is-disabled,.el-button--danger.is-plain.is-disabled:hover,.el-button--danger.is-plain.is-disabled:focus,.el-button--danger.is-plain.is-disabled:active,.el-button--danger.is-text.is-disabled,.el-button--danger.is-text.is-disabled:hover,.el-button--danger.is-text.is-disabled:focus,.el-button--danger.is-text.is-disabled:active,.el-button--danger.is-link.is-disabled,.el-button--danger.is-link.is-disabled:hover,.el-button--danger.is-link.is-disabled:focus,.el-button--danger.is-link.is-disabled:active`　`--el-color-danger-light-5` → `color`，`--el-color-danger-light-9` → `background-color`，`--el-color-danger-light-8` → `border-color`
- `.el-button--danger.is-dashed`　`--el-color-danger` → `--el-button-text-color、--el-button-hover-text-color`，`--el-color-danger-light-9` → `--el-button-bg-color、--el-button-hover-bg-color、--el-button-active-bg-color`，`--el-color-danger-light-5` → `--el-button-border-color`，`--el-color-danger-light-3` → `--el-button-hover-border-color`，`--el-color-danger-dark-2` → `--el-button-active-text-color、--el-button-active-border-color`
- `.el-button--danger.is-dashed.is-disabled,.el-button--danger.is-dashed.is-disabled:hover,.el-button--danger.is-dashed.is-disabled:focus,.el-button--danger.is-dashed.is-disabled:active`　`--el-color-danger-light-5` → `color`，`--el-color-danger-light-9` → `background-color`，`--el-color-danger-light-8` → `border-color`
- `.el-button--info`　`--el-color-white` → `--el-button-text-color、--el-button-hover-text-color、--el-button-disabled-text-color`，`--el-color-info` → `--el-button-bg-color、--el-button-border-color`，`--el-color-info-light-5` → `--el-button-outline-color、--el-button-hover-link-text-color、--el-button-disabled-bg-color、--el-button-disabled-border-color`，`--el-color-info-dark-2` → `--el-button-active-color、--el-button-active-bg-color、--el-button-active-border-color`，`--el-color-info-light-3` → `--el-button-hover-bg-color、--el-button-hover-border-color`
- `.el-button--info.is-plain,.el-button--info.is-text,.el-button--info.is-link`　`--el-color-info` → `--el-button-text-color、--el-button-hover-bg-color、--el-button-hover-border-color`，`--el-color-info-light-9` → `--el-button-bg-color`，`--el-color-info-light-5` → `--el-button-border-color`，`--el-color-white` → `--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--info.is-plain.is-disabled,.el-button--info.is-plain.is-disabled:hover,.el-button--info.is-plain.is-disabled:focus,.el-button--info.is-plain.is-disabled:active,.el-button--info.is-text.is-disabled,.el-button--info.is-text.is-disabled:hover,.el-button--info.is-text.is-disabled:focus,.el-button--info.is-text.is-disabled:active,.el-button--info.is-link.is-disabled,.el-button--info.is-link.is-disabled:hover,.el-button--info.is-link.is-disabled:focus,.el-button--info.is-link.is-disabled:active`　`--el-color-info-light-5` → `color`，`--el-color-info-light-9` → `background-color`，`--el-color-info-light-8` → `border-color`
- `.el-button--info.is-dashed`　`--el-color-info` → `--el-button-text-color、--el-button-hover-text-color`，`--el-color-info-light-9` → `--el-button-bg-color、--el-button-hover-bg-color、--el-button-active-bg-color`，`--el-color-info-light-5` → `--el-button-border-color`，`--el-color-info-light-3` → `--el-button-hover-border-color`，`--el-color-info-dark-2` → `--el-button-active-text-color、--el-button-active-border-color`
- `.el-button--info.is-dashed.is-disabled,.el-button--info.is-dashed.is-disabled:hover,.el-button--info.is-dashed.is-disabled:focus,.el-button--info.is-dashed.is-disabled:active`　`--el-color-info-light-5` → `color`，`--el-color-info-light-9` → `background-color`，`--el-color-info-light-8` → `border-color`
- `.el-button--large`　`--el-button-size` → `height`
- `.el-button--large`　`--el-font-size-base` → `font-size`，`--el-border-radius-base` → `border-radius`
- `.el-button--large.is-circle`　`--el-button-size` → `width`
- `.el-button--small`　`--el-button-size` → `height`
- `.el-button--small`　`--el-border-radius-base` → `border-radius`
- `.el-button--small.is-circle`　`--el-button-size` → `width`

</details>

<details>
<summary>Element Plus · calendar（12 条）</summary>

- `.el-calendar`　`--el-table-border + --el-border-color-lighter` → `--el-calendar-border`，`--el-calendar-border` → `--el-calendar-header-border-bottom`，`--el-color-primary-light-9` → `--el-calendar-selected-bg-color`，`--el-fill-color-blank` → `background-color`
- `.el-calendar__header`　`--el-calendar-header-border-bottom` → `border-bottom`
- `.el-calendar__title`　`--el-text-color` → `color`
- `.el-calendar-table thead th`　`--el-text-color-regular` → `color`
- `.el-calendar-table:not(.is-range) td.prev,.el-calendar-table:not(.is-range) td.next`　`--el-text-color-placeholder` → `color`
- `.el-calendar-table td`　`--el-calendar-border` → `border-bottom、border-right`，`--el-transition-duration-fast` → `transition`
- `.el-calendar-table td.is-selected`　`--el-calendar-selected-bg-color` → `background-color`
- `.el-calendar-table td.is-today`　`--el-color-primary` → `color`
- `.el-calendar-table tr:first-child td`　`--el-calendar-border` → `border-top`
- `.el-calendar-table tr td:first-child`　`--el-calendar-border` → `border-left`
- `.el-calendar-table .el-calendar-day`　`--el-calendar-cell-width` → `height`
- `.el-calendar-table .el-calendar-day:hover`　`--el-calendar-selected-bg-color` → `background-color`

</details>

<details>
<summary>Element Plus · card（6 条）</summary>

- `.el-card`　`--el-border-color-light` → `--el-card-border-color`，`--el-fill-color-blank` → `--el-card-bg-color`，`--el-card-border-radius` → `border-radius`，`--el-card-border-color` → `border`，`--el-card-bg-color` → `background-color`，`--el-text-color-primary` → `color`，`--el-transition-duration` → `transition`
- `.el-card.is-always-shadow,.el-card.is-hover-shadow:hover,.el-card.is-hover-shadow:focus`　`--el-box-shadow-light` → `box-shadow`
- `.el-card__header`　`--el-card-padding` → `padding`，`--el-card-border-color` → `border-bottom`
- `.el-card__body`　`--el-card-padding` → `padding`
- `.el-card__footer`　`--el-card-padding` → `padding`，`--el-card-border-color` → `border-top`
- `html.dark .el-card`　`--el-bg-color-overlay` → `--el-card-bg-color`，`--el-card-bg-color` → `--el-fill-color-blank`

</details>

<details>
<summary>Element Plus · carousel（14 条）</summary>

- `.el-carousel__item`　`--el-index-normal` → `z-index`
- `.el-carousel__item.is-active`　`--el-index-normal` → `z-index`
- `.el-carousel__item--card.is-in-stage`　`--el-index-normal` → `z-index`
- `.el-carousel__item--card.is-active`　`--el-index-normal` → `z-index`
- `.el-carousel__mask`　`--el-color-white` → `background-color`，`--el-transition-duration-fast` → `transition`
- `.el-carousel`　`--el-border-color-hover` → `--el-carousel-indicator-out-color`
- `.el-carousel__arrow`　`--el-carousel-arrow-size` → `height、width`，`--el-transition-duration` → `transition`，`--el-carousel-arrow-background` → `background-color`，`--el-carousel-arrow-font-size` → `font-size`
- `.el-carousel__arrow:hover`　`--el-carousel-arrow-hover-background` → `background-color`
- `.el-carousel__indicators`　`--el-index-normal` → `z-index`
- `.el-carousel__indicators--outside button`　`--el-carousel-indicator-out-color` → `background-color`
- `.el-carousel__indicator--horizontal`　`--el-carousel-indicator-padding-vertical + --el-carousel-indicator-padding-horizontal` → `padding`
- `.el-carousel__indicator--vertical`　`--el-carousel-indicator-padding-horizontal + --el-carousel-indicator-padding-vertical` → `padding`
- `.el-carousel__indicator--vertical .el-carousel__button`　`--el-carousel-indicator-height` → `width`，`--el-carousel-indicator-width` → `height`
- `.el-carousel__button`　`--el-carousel-indicator-width` → `width`，`--el-carousel-indicator-height` → `height`，`--el-transition-duration` → `transition`

</details>

<details>
<summary>Element Plus · cascader（37 条）</summary>

- `.el-cascader-panel`　`--el-text-color-regular` → `--el-cascader-menu-text-color`，`--el-color-primary` → `--el-cascader-menu-selected-text-color`，`--el-bg-color-overlay` → `--el-cascader-menu-fill`，`--el-font-size-base` → `--el-cascader-menu-font-size`，`--el-border-radius-base` → `--el-cascader-menu-radius`，`--el-border-color-light` → `--el-cascader-menu-border`，`--el-box-shadow-light` → `--el-cascader-menu-shadow`，`--el-fill-color-light` → `--el-cascader-node-background-hover`，`--el-text-color-placeholder` → `--el-cascader-node-color-disabled、--el-cascader-color-empty`，`--el-fill-color` → `--el-cascader-tag-background`，`--el-cascader-menu-radius` → `border-radius`，`--el-cascader-menu-font-size` → `font-size`
- `.el-cascader-panel.is-bordered`　`--el-cascader-menu-border` → `border`，`--el-cascader-menu-radius` → `border-radius`
- `.el-cascader-menu`　`--el-cascader-menu-text-color` → `color`，`--el-cascader-menu-border` → `border-right`
- `.el-cascader-menu__empty-text`　`--el-cascader-color-empty` → `color`
- `.el-cascader-node.is-selectable.in-active-path`　`--el-cascader-menu-text-color` → `color`
- `.el-cascader-node.in-active-path,.el-cascader-node.is-selectable.in-checked-path,.el-cascader-node.is-active`　`--el-cascader-menu-selected-text-color` → `color`
- `.el-cascader-node:not(.is-disabled):hover,.el-cascader-node:not(.is-disabled):focus`　`--el-cascader-node-background-hover` → `background`
- `.el-cascader-node.is-disabled`　`--el-cascader-node-color-disabled` → `color`
- `.el-cascader`　`--el-text-color-regular` → `--el-cascader-menu-text-color`，`--el-color-primary` → `--el-cascader-menu-selected-text-color`，`--el-bg-color-overlay` → `--el-cascader-menu-fill`，`--el-font-size-base` → `--el-cascader-menu-font-size、font-size`，`--el-border-radius-base` → `--el-cascader-menu-radius`，`--el-border-color-light` → `--el-cascader-menu-border`，`--el-box-shadow-light` → `--el-cascader-menu-shadow`，`--el-fill-color-light` → `--el-cascader-node-background-hover`，`--el-text-color-placeholder` → `--el-cascader-node-color-disabled、--el-cascader-color-empty`，`--el-fill-color` → `--el-cascader-tag-background`
- `.el-cascader:not(.is-disabled):hover .el-input__wrapper`　`--el-input-hover-border-color` → `box-shadow`
- `.el-cascader .el-input .icon-arrow-down`　`--el-transition-duration` → `transition`
- `.el-cascader .el-input .icon-circle-close:hover`　`--el-input-clear-hover-color + --el-text-color-secondary` → `color`
- `.el-cascader .el-input.is-focus .el-input__wrapper`　`--el-input-focus-border-color + --el-color-primary` → `box-shadow`
- `.el-cascader.is-disabled .el-cascader__label`　`--el-index-normal` → `z-index`，`--el-disabled-text-color` → `color`
- `.el-cascader__dropdown`　`--el-text-color-regular` → `--el-cascader-menu-text-color`，`--el-color-primary` → `--el-cascader-menu-selected-text-color`，`--el-bg-color-overlay` → `--el-cascader-menu-fill`，`--el-font-size-base` → `--el-cascader-menu-font-size`，`--el-border-radius-base` → `--el-cascader-menu-radius`，`--el-border-color-light` → `--el-cascader-menu-border`，`--el-box-shadow-light` → `--el-cascader-menu-shadow`，`--el-fill-color-light` → `--el-cascader-node-background-hover`，`--el-text-color-placeholder` → `--el-cascader-node-color-disabled、--el-cascader-color-empty`，`--el-fill-color` → `--el-cascader-tag-background`，`--el-cascader-menu-font-size` → `font-size`，`--el-cascader-menu-radius` → `border-radius`
- `.el-cascader__dropdown.el-popper`　`--el-cascader-menu-fill` → `background`，`--el-cascader-menu-border` → `border`，`--el-cascader-menu-shadow` → `box-shadow`
- `.el-cascader__dropdown.el-popper .el-popper__arrow:before`　`--el-cascader-menu-border` → `border`
- `.el-cascader__dropdown.el-popper`　`--el-cascader-menu-shadow` → `box-shadow`
- `.el-cascader__header`　`--el-border-color-light` → `border-bottom`
- `.el-cascader__footer`　`--el-border-color-light` → `border-top`
- `.el-cascader__tags .el-tag`　`--el-cascader-tag-background` → `background`
- `.el-cascader__tags .el-tag.el-tag--dark,.el-cascader__tags .el-tag.el-tag--plain`　`--el-tag-bg-color` → `background-color`
- `.el-cascader__tags .el-tag:not(.is-hit).el-tag--dark,.el-cascader__tags .el-tag:not(.is-hit).el-tag--plain`　`--el-tag-border-color` → `border-color`
- `.el-cascader__tags .el-tag .el-icon-close`　`--el-text-color-placeholder` → `background-color`，`--el-color-white` → `color`
- `.el-cascader__tags .el-tag .el-icon-close:hover`　`--el-text-color-secondary` → `background-color`
- `.el-cascader__collapse-tags`　`--el-index-normal` → `z-index`
- `.el-cascader__collapse-tags .el-tag`　`--el-fill-color` → `background`
- `.el-cascader__collapse-tags .el-tag.el-tag--dark,.el-cascader__collapse-tags .el-tag.el-tag--plain`　`--el-tag-bg-color` → `background-color`
- `.el-cascader__collapse-tags .el-tag:not(.is-hit).el-tag--dark,.el-cascader__collapse-tags .el-tag:not(.is-hit).el-tag--plain`　`--el-tag-border-color` → `border-color`
- `.el-cascader__collapse-tags .el-tag .el-icon-close`　`--el-text-color-placeholder` → `background-color`，`--el-color-white` → `color`
- `.el-cascader__collapse-tags .el-tag .el-icon-close:hover`　`--el-text-color-secondary` → `background-color`
- `.el-cascader__suggestion-panel`　`--el-cascader-menu-radius` → `border-radius`
- `.el-cascader__suggestion-list`　`--el-font-size-base` → `font-size`，`--el-cascader-menu-text-color` → `color`
- `.el-cascader__suggestion-item:hover,.el-cascader__suggestion-item:focus`　`--el-cascader-node-background-hover` → `background`
- `.el-cascader__suggestion-item.is-checked`　`--el-cascader-menu-selected-text-color` → `color`
- `.el-cascader__empty-text`　`--el-cascader-color-empty` → `color`
- `.el-cascader__search-input`　`--el-cascader-menu-text-color` → `color`

</details>

<details>
<summary>Element Plus · check（38 条）</summary>

- `.el-check-tag`　`--el-color-info-light-9` → `background-color`，`--el-border-radius-base` → `border-radius`，`--el-color-info` → `color`，`--el-font-size-base` → `font-size、line-height`，`--el-transition-all` → `transition`
- `.el-check-tag:hover`　`--el-color-info-light-7` → `background-color`
- `.el-check-tag.el-check-tag--primary.is-checked`　`--el-color-primary-light-8` → `background-color`，`--el-color-primary` → `color`
- `.el-check-tag.el-check-tag--primary.is-checked:hover`　`--el-color-primary-light-7` → `background-color`
- `.el-check-tag.el-check-tag--primary.is-checked.is-disabled`　`--el-color-primary-light-8` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--primary.is-checked.is-disabled:hover`　`--el-color-primary-light-8` → `background-color`
- `.el-check-tag.el-check-tag--primary.is-disabled`　`--el-color-info-light-9` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--primary.is-disabled:hover`　`--el-color-info-light-9` → `background-color`
- `.el-check-tag.el-check-tag--success.is-checked`　`--el-color-success-light-8` → `background-color`，`--el-color-success` → `color`
- `.el-check-tag.el-check-tag--success.is-checked:hover`　`--el-color-success-light-7` → `background-color`
- `.el-check-tag.el-check-tag--success.is-checked.is-disabled`　`--el-color-success-light-8` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--success.is-checked.is-disabled:hover`　`--el-color-success-light-8` → `background-color`
- `.el-check-tag.el-check-tag--success.is-disabled`　`--el-color-success-light-9` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--success.is-disabled:hover`　`--el-color-success-light-9` → `background-color`
- `.el-check-tag.el-check-tag--warning.is-checked`　`--el-color-warning-light-8` → `background-color`，`--el-color-warning` → `color`
- `.el-check-tag.el-check-tag--warning.is-checked:hover`　`--el-color-warning-light-7` → `background-color`
- `.el-check-tag.el-check-tag--warning.is-checked.is-disabled`　`--el-color-warning-light-8` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--warning.is-checked.is-disabled:hover`　`--el-color-warning-light-8` → `background-color`
- `.el-check-tag.el-check-tag--warning.is-disabled`　`--el-color-warning-light-9` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--warning.is-disabled:hover`　`--el-color-warning-light-9` → `background-color`
- `.el-check-tag.el-check-tag--danger.is-checked`　`--el-color-danger-light-8` → `background-color`，`--el-color-danger` → `color`
- `.el-check-tag.el-check-tag--danger.is-checked:hover`　`--el-color-danger-light-7` → `background-color`
- `.el-check-tag.el-check-tag--danger.is-checked.is-disabled`　`--el-color-danger-light-8` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--danger.is-checked.is-disabled:hover`　`--el-color-danger-light-8` → `background-color`
- `.el-check-tag.el-check-tag--danger.is-disabled`　`--el-color-danger-light-9` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--danger.is-disabled:hover`　`--el-color-danger-light-9` → `background-color`
- `.el-check-tag.el-check-tag--error.is-checked`　`--el-color-error-light-8` → `background-color`，`--el-color-error` → `color`
- `.el-check-tag.el-check-tag--error.is-checked:hover`　`--el-color-error-light-7` → `background-color`
- `.el-check-tag.el-check-tag--error.is-checked.is-disabled`　`--el-color-error-light-8` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--error.is-checked.is-disabled:hover`　`--el-color-error-light-8` → `background-color`
- `.el-check-tag.el-check-tag--error.is-disabled`　`--el-color-error-light-9` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--error.is-disabled:hover`　`--el-color-error-light-9` → `background-color`
- `.el-check-tag.el-check-tag--info.is-checked`　`--el-color-info-light-8` → `background-color`，`--el-color-info` → `color`
- `.el-check-tag.el-check-tag--info.is-checked:hover`　`--el-color-info-light-7` → `background-color`
- `.el-check-tag.el-check-tag--info.is-checked.is-disabled`　`--el-color-info-light-8` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--info.is-checked.is-disabled:hover`　`--el-color-info-light-8` → `background-color`
- `.el-check-tag.el-check-tag--info.is-disabled`　`--el-color-info-light-9` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-check-tag.el-check-tag--info.is-disabled:hover`　`--el-color-info-light-9` → `background-color`

</details>

<details>
<summary>Element Plus · checkbox（36 条）</summary>

- `.el-checkbox-button`　`--el-color-primary` → `--el-checkbox-button-checked-bg-color、--el-checkbox-button-checked-border-color`，`--el-color-white` → `--el-checkbox-button-checked-text-color`，`--el-border-color-extra-light` → `--el-checkbox-button-disabled-checked-fill`
- `.el-checkbox-button__inner`　`--el-checkbox-font-weight` → `font-weight`，`--el-button-bg-color + --el-fill-color-blank` → `background`，`--el-border` → `outline`，`--el-button-text-color + --el-text-color-regular` → `color`，`--el-transition-all` → `transition`，`--el-font-size-base` → `font-size`
- `.el-checkbox-button__inner:hover`　`--el-color-primary` → `color`
- `.el-checkbox-button.is-checked .el-checkbox-button__inner`　`--el-checkbox-button-checked-text-color` → `color`，`--el-checkbox-button-checked-bg-color` → `background-color`，`--el-checkbox-button-checked-border-color` → `border-color`，`--el-color-primary-light-7` → `box-shadow`
- `.el-checkbox-button.is-checked:first-child .el-checkbox-button__inner`　`--el-checkbox-button-checked-border-color` → `border-left-color`
- `.el-checkbox-button.is-disabled .el-checkbox-button__inner`　`--el-disabled-text-color` → `color`，`--el-button-disabled-bg-color + --el-fill-color-blank` → `background-color`，`--el-button-disabled-border-color + --el-border-color-light` → `border-color`
- `.el-checkbox-button.is-disabled:first-child .el-checkbox-button__inner`　`--el-button-disabled-border-color + --el-border-color-light` → `border-left-color`
- `.el-checkbox-button.is-disabled.is-checked .el-checkbox-button__inner`　`--el-checkbox-button-disabled-checked-fill` → `background-color`
- `.el-checkbox-button:first-child .el-checkbox-button__inner`　`--el-border-radius-base` → `border-top-left-radius、border-bottom-left-radius`
- `.el-checkbox-button.is-focus .el-checkbox-button__inner`　`--el-checkbox-button-checked-border-color` → `border-color`
- `.el-checkbox-button:last-child .el-checkbox-button__inner`　`--el-border-radius-base` → `border-top-right-radius、border-bottom-right-radius`
- `.el-checkbox-button--large .el-checkbox-button__inner`　`--el-font-size-base` → `font-size`
- `.el-checkbox`　`--el-font-weight-primary` → `--el-checkbox-font-weight`，`--el-text-color-regular` → `--el-checkbox-text-color`，`--el-border-radius-small` → `--el-checkbox-border-radius`，`--el-fill-color-blank` → `--el-checkbox-bg-color`，`--el-border` → `--el-checkbox-input-border`，`--el-border-color` → `--el-checkbox-disabled-border-color、--el-checkbox-disabled-checked-input-border-color`，`--el-fill-color-light` → `--el-checkbox-disabled-input-fill`，`--el-text-color-placeholder` → `--el-checkbox-disabled-icon-color、--el-checkbox-disabled-checked-icon-color`，`--el-border-color-extra-light` → `--el-checkbox-disabled-checked-input-fill`，`--el-color-primary` → `--el-checkbox-checked-text-color、--el-checkbox-checked-input-border-color、--el-checkbox-checked-bg-color、--el-checkbox-input-border-color-hover`，`--el-color-white` → `--el-checkbox-checked-icon-color`，`--el-checkbox-text-color` → `color`，`--el-checkbox-font-weight` → `font-weight`，`--el-font-size-base` → `font-size`，`--el-checkbox-height` → `height`
- `.el-checkbox.is-bordered`　`--el-border-radius-base` → `border-radius`，`--el-border` → `border`
- `.el-checkbox.is-bordered.is-checked`　`--el-color-primary` → `border-color`
- `.el-checkbox.is-bordered.is-disabled`　`--el-border-color-lighter` → `border-color`
- `.el-checkbox.is-bordered.el-checkbox--large`　`--el-border-radius-base` → `border-radius`
- `.el-checkbox.is-bordered.el-checkbox--large .el-checkbox__label`　`--el-font-size-base` → `font-size`
- `.el-checkbox.is-bordered.el-checkbox--small`　`--el-border-radius-base` → `border-radius`
- `.el-checkbox input:focus-visible+.el-checkbox__inner`　`--el-checkbox-input-border-color-hover` → `outline`，`--el-checkbox-border-radius` → `border-radius`
- `.el-checkbox__input.is-disabled .el-checkbox__inner`　`--el-checkbox-disabled-input-fill` → `background-color`，`--el-checkbox-disabled-border-color` → `border-color`
- `.el-checkbox__input.is-disabled .el-checkbox__inner:after`　`--el-checkbox-disabled-icon-color` → `border-color`
- `.el-checkbox__input.is-disabled.is-checked .el-checkbox__inner`　`--el-checkbox-disabled-checked-input-fill` → `background-color`，`--el-checkbox-disabled-checked-input-border-color` → `border-color`
- `.el-checkbox__input.is-disabled.is-checked .el-checkbox__inner:after`　`--el-checkbox-disabled-checked-icon-color` → `border-color`
- `.el-checkbox__input.is-disabled.is-indeterminate .el-checkbox__inner`　`--el-checkbox-disabled-checked-input-fill` → `background-color`，`--el-checkbox-disabled-checked-input-border-color` → `border-color`
- `.el-checkbox__input.is-disabled.is-indeterminate .el-checkbox__inner:before`　`--el-checkbox-disabled-checked-icon-color` → `background-color、border-color`
- `.el-checkbox__input.is-disabled+span.el-checkbox__label`　`--el-disabled-text-color` → `color`
- `.el-checkbox__input.is-checked .el-checkbox__inner`　`--el-checkbox-checked-bg-color` → `background-color`，`--el-checkbox-checked-input-border-color` → `border-color`
- `.el-checkbox__input.is-checked .el-checkbox__inner:after`　`--el-checkbox-checked-icon-color` → `border-color`
- `.el-checkbox__input.is-checked+.el-checkbox__label`　`--el-checkbox-checked-text-color` → `color`
- `.el-checkbox__input.is-focus:not(.is-checked) .el-checkbox__original:not(:focus-visible)`　`--el-checkbox-input-border-color-hover` → `border-color`
- `.el-checkbox__input.is-indeterminate .el-checkbox__inner`　`--el-checkbox-checked-bg-color` → `background-color`，`--el-checkbox-checked-input-border-color` → `border-color`
- `.el-checkbox__input.is-indeterminate .el-checkbox__inner:before`　`--el-checkbox-checked-icon-color` → `background-color`
- `.el-checkbox__inner`　`--el-checkbox-input-border` → `border`，`--el-checkbox-border-radius` → `border-radius`，`--el-checkbox-input-width` → `width`，`--el-checkbox-input-height` → `height`，`--el-checkbox-bg-color` → `background-color`，`--el-index-normal` → `z-index`
- `.el-checkbox__inner:hover`　`--el-checkbox-input-border-color-hover` → `border-color`
- `.el-checkbox__label`　`--el-checkbox-font-size` → `font-size`

</details>

<details>
<summary>Element Plus · collapse（8 条）</summary>

- `.el-collapse-transition-leave-active,.el-collapse-transition-enter-active`　`--el-transition-duration` → `transition`
- `.el-collapse-item.is-disabled .el-collapse-item__header`　`--el-text-color-disabled` → `color`
- `.el-collapse-item__header`　`--el-collapse-header-height` → `min-height、line-height`，`--el-collapse-header-bg-color` → `background-color`，`--el-collapse-header-text-color` → `color`，`--el-collapse-border-color` → `border-bottom`，`--el-collapse-header-font-size` → `font-size`，`--el-transition-duration` → `transition`
- `.el-collapse-item__arrow`　`--el-transition-duration` → `transition`
- `.el-collapse-item__header.focusing:focus:not(:hover)`　`--el-color-primary` → `color`
- `.el-collapse-item__wrap`　`--el-collapse-content-bg-color` → `background-color`，`--el-collapse-border-color` → `border-bottom`
- `.el-collapse-item__content`　`--el-collapse-content-font-size` → `font-size`，`--el-collapse-content-text-color` → `color`
- `.el-collapse`　`--el-border-color-lighter` → `--el-collapse-border-color`，`--el-fill-color-blank` → `--el-collapse-header-bg-color、--el-collapse-content-bg-color`，`--el-text-color-primary` → `--el-collapse-header-text-color、--el-collapse-content-text-color`，`--el-collapse-border-color` → `border-top、border-bottom`

</details>

<details>
<summary>Element Plus · color（23 条）</summary>

- `.el-color-picker-panel`　`--el-bg-color-overlay` → `--el-colorpicker-bg-color`，`--el-colorpicker-bg-color` → `--el-fill-color-blank、background`
- `.el-color-picker-panel.is-border`　`--el-border-color-lighter` → `border`
- `.el-color-predefine__color-selector`　`--el-border-radius-base` → `border-radius`
- `.el-color-predefine__color-selector.selected`　`--el-color-primary` → `box-shadow`
- `.el-color-predefine__color-selector:focus-visible`　`--el-color-primary` → `outline`
- `.el-color-hue-slider__thumb`　`--el-border-color-lighter` → `border`
- `.el-color-hue-slider__thumb:focus-visible`　`--el-color-primary` → `outline`
- `.el-color-svpanel__cursor:focus-visible`　`--el-color-primary` → `outline`
- `.el-color-alpha-slider`　`--el-color-picker-alpha-bg-a + --el-color-picker-alpha-bg-b` → `background-image`
- `.el-color-alpha-slider__bar`　`--el-bg-color` → `background`
- `.el-color-alpha-slider__thumb`　`--el-border-color-lighter` → `border`
- `.el-color-alpha-slider__thumb:focus-visible`　`--el-color-primary` → `outline`
- `.el-color-picker:hover:not(:-webkit-any(.is-disabled,.is-focused)) .el-color-picker__trigger`　`--el-border-color-hover` → `border-color`
- `.el-color-picker:hover:not(:is(.is-disabled,.is-focused)) .el-color-picker__trigger`　`--el-border-color-hover` → `border-color`
- `.el-color-picker:focus-visible:not(.is-disabled) .el-color-picker__trigger`　`--el-color-primary` → `outline`
- `.el-color-picker.is-focused .el-color-picker__trigger`　`--el-color-primary` → `border-color`
- `.el-color-picker.is-disabled .el-color-picker__trigger`　`--el-fill-color-light` → `background-color`
- `.el-color-picker__trigger`　`--el-border-color` → `border`
- `.el-color-picker__color`　`--el-text-color-secondary` → `border`，`--el-border-radius-small` → `border-radius`
- `.el-color-picker__color.is-alpha`　`--el-color-picker-alpha-bg-a + --el-color-picker-alpha-bg-b` → `background-image`
- `.el-color-picker .el-color-picker__empty`　`--el-text-color-secondary` → `color`
- `.el-color-picker__panel`　`--el-border-radius-base` → `border-radius`，`--el-box-shadow-light` → `box-shadow`
- `.el-color-picker__panel.el-popper`　`--el-border-color-lighter` → `border`

</details>

<details>
<summary>Element Plus · date（48 条）</summary>

- `.el-date-table.is-week-mode .el-date-table__row:hover .el-date-table-cell`　`--el-datepicker-inrange-bg-color` → `background-color`
- `.el-date-table.is-week-mode .el-date-table__row:hover td.available:hover`　`--el-datepicker-text-color` → `color`
- `.el-date-table.is-week-mode .el-date-table__row.current .el-date-table-cell`　`--el-datepicker-inrange-bg-color` → `background-color`
- `.el-date-table td.next-month,.el-date-table td.prev-month`　`--el-datepicker-off-text-color` → `color`
- `.el-date-table td.today .el-date-table-cell__text`　`--el-color-primary` → `color`
- `.el-date-table td.available:hover`　`--el-datepicker-hover-text-color` → `color`
- `.el-date-table td.in-range .el-date-table-cell`　`--el-datepicker-inrange-bg-color` → `background-color`
- `.el-date-table td.in-range .el-date-table-cell:hover`　`--el-datepicker-inrange-hover-bg-color` → `background-color`
- `.el-date-table td.current:not(.disabled) .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-date-table td.current:not(.disabled):focus-visible .el-date-table-cell__text`　`--el-datepicker-active-color` → `outline`
- `.el-date-table td.start-date .el-date-table-cell__text,.el-date-table td.end-date .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-date-table td.disabled .el-date-table-cell`　`--el-fill-color-light` → `background-color`，`--el-text-color-placeholder` → `color`
- `.el-date-table td.selected .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-date-table td.week`　`--el-datepicker-off-text-color` → `color`
- `.el-date-table th`　`--el-datepicker-header-text-color` → `color`，`--el-border-color-lighter` → `border-bottom`
- `.el-date-editor`　`--el-text-color-regular` → `--el-input-text-color`，`--el-border` → `--el-input-border`，`--el-border-color-hover` → `--el-input-hover-border、--el-input-hover-border-color`，`--el-color-primary` → `--el-input-focus-border、--el-input-focus-border-color`，`--el-border-color` → `--el-input-border-color`，`--el-border-radius-base` → `--el-input-border-radius`，`--el-fill-color-blank` → `--el-input-bg-color`，`--el-text-color-placeholder` → `--el-input-icon-color、--el-input-placeholder-color`，`--el-text-color-secondary` → `--el-input-clear-hover-color`
- `.el-date-editor.el-input__wrapper`　`--el-input-border-color + --el-border-color` → `box-shadow`
- `.el-date-editor.el-input__wrapper:hover`　`--el-input-hover-border-color` → `box-shadow`
- `.el-date-editor.is-focus .el-input__wrapper`　`--el-input-focus-border-color` → `box-shadow`
- `.el-date-editor.el-input,.el-date-editor.el-input__wrapper`　`--el-date-editor-width` → `width`，`--el-input-height + --el-component-size` → `height`
- `.el-date-editor--monthrange`　`--el-date-editor-monthrange-width` → `--el-date-editor-width`
- `.el-date-editor--quarterrange`　`--el-date-editor-quarterrange-width` → `--el-date-editor-width`
- `.el-date-editor--daterange,.el-date-editor--timerange`　`--el-date-editor-daterange-width` → `--el-date-editor-width`
- `.el-date-editor--datetimerange`　`--el-date-editor-datetimerange-width` → `--el-date-editor-width`
- `.el-date-editor .clear-icon:hover`　`--el-input-clear-hover-color` → `color`
- `.el-date-editor .el-range__icon`　`--el-text-color-placeholder` → `color`
- `.el-date-editor .el-range-input`　`--el-font-size-base` → `font-size`，`--el-text-color-regular` → `color`
- `.el-date-editor .el-range-input::placeholder`　`--el-text-color-placeholder` → `color`
- `.el-date-editor .el-range-separator`　`--el-text-color-primary` → `color`
- `.el-date-editor .el-range__close-icon`　`--el-text-color-placeholder` → `color`
- `.el-date-editor .el-range__close-icon:hover`　`--el-input-clear-hover-color` → `color`
- `.el-date-picker`　`--el-text-color-regular` → `--el-datepicker-text-color、--el-datepicker-header-text-color`，`--el-text-color-placeholder` → `--el-datepicker-off-text-color`，`--el-text-color-primary` → `--el-datepicker-icon-color`，`--el-disabled-border-color` → `--el-datepicker-border-color`，`--el-border-color-light` → `--el-datepicker-inner-border-color`，`--el-border-color-extra-light` → `--el-datepicker-inrange-bg-color、--el-datepicker-inrange-hover-bg-color`，`--el-color-primary` → `--el-datepicker-active-color、--el-datepicker-hover-text-color`，`--el-bg-color-overlay` → `--el-datepicker-bg-color`，`--el-datepicker-bg-color` → `--el-fill-color-blank`
- `.el-date-picker__time-header`　`--el-datepicker-inner-border-color` → `border-bottom`
- `.el-date-picker__header--bordered`　`--el-border-color-lighter` → `border-bottom`
- `.el-date-picker__header-label`　`--el-text-color-regular` → `color`
- `.el-date-picker__header-label:hover`　`--el-datepicker-hover-text-color` → `color`
- `.el-date-picker__header-label:focus-visible`　`--el-datepicker-hover-text-color` → `color`
- `.el-date-picker__header-label.active`　`--el-datepicker-active-color` → `color`
- `.el-date-picker.is-disabled .el-date-picker__header-label`　`--el-text-color-disabled` → `color`
- `.el-date-range-picker`　`--el-text-color-regular` → `--el-datepicker-text-color、--el-datepicker-header-text-color`，`--el-text-color-placeholder` → `--el-datepicker-off-text-color`，`--el-text-color-primary` → `--el-datepicker-icon-color`，`--el-disabled-border-color` → `--el-datepicker-border-color`，`--el-border-color-light` → `--el-datepicker-inner-border-color`，`--el-border-color-extra-light` → `--el-datepicker-inrange-bg-color、--el-datepicker-inrange-hover-bg-color`，`--el-color-primary` → `--el-datepicker-active-color、--el-datepicker-hover-text-color`，`--el-bg-color-overlay` → `--el-datepicker-bg-color`
- `.el-date-range-picker__header-label`　`--el-text-color-regular` → `color`
- `.el-date-range-picker__header-label:hover`　`--el-datepicker-hover-text-color` → `color`
- `.el-date-range-picker__header-label:focus-visible`　`--el-datepicker-hover-text-color` → `color`
- `.el-date-range-picker__header-label.active`　`--el-datepicker-active-color` → `color`
- `.el-date-range-picker__content.is-left`　`--el-datepicker-inner-border-color` → `border-right`
- `.el-date-range-picker__time-header`　`--el-datepicker-inner-border-color` → `border-bottom`
- `.el-date-range-picker__time-header>.el-icon-arrow-right`　`--el-datepicker-icon-color` → `color`
- `.el-date-range-picker.is-disabled .el-date-range-picker__header-label`　`--el-text-color-disabled` → `color`

</details>

<details>
<summary>Element Plus · descriptions（8 条）</summary>

- `.el-descriptions`　`--el-border-color-lighter` → `--el-descriptions-table-border`，`--el-fill-color-light` → `--el-descriptions-item-bordered-label-background`，`--el-font-size-base` → `font-size`，`--el-text-color-primary` → `color`
- `.el-descriptions__title`　`--el-text-color-primary` → `color`
- `.el-descriptions__body`　`--el-fill-color-blank` → `background-color`
- `.el-descriptions__body .el-descriptions__table.is-bordered .el-descriptions__cell`　`--el-descriptions-table-border` → `border`
- `.el-descriptions__label.el-descriptions__cell.is-bordered-label`　`--el-text-color-regular` → `color`，`--el-descriptions-item-bordered-label-background` → `background`
- `.el-descriptions__label:not(.is-bordered-label)`　`--el-text-color-primary` → `color`
- `.el-descriptions__content.el-descriptions__cell.is-bordered-content`　`--el-text-color-primary` → `color`
- `.el-descriptions__content:not(.is-bordered-label)`　`--el-text-color-regular` → `color`

</details>

<details>
<summary>Element Plus · dialog（9 条）</summary>

- `.el-dialog`　`--el-bg-color` → `--el-dialog-bg-color`，`--el-box-shadow` → `--el-dialog-box-shadow`，`--el-font-size-large` → `--el-dialog-title-font-size`，`--el-font-line-height-primary` → `--el-dialog-font-line-height`，`--el-border-radius-base` → `--el-dialog-border-radius`，`--el-dialog-margin-top` → `margin`，`--el-dialog-bg-color` → `background`，`--el-dialog-border-radius` → `border-radius`，`--el-dialog-box-shadow` → `box-shadow`，`--el-dialog-padding-primary` → `padding`，`--el-dialog-width` → `width`
- `.el-dialog__header`　`--el-dialog-padding-primary` → `padding-bottom`
- `.el-dialog__header.show-close`　`--el-dialog-padding-primary + --el-message-close-size` → `padding-right`
- `.el-dialog__headerbtn`　`--el-message-close-size` → `font-size`
- `.el-dialog__headerbtn .el-dialog__close`　`--el-color-info` → `color`
- `.el-dialog__headerbtn:focus .el-dialog__close,.el-dialog__headerbtn:hover .el-dialog__close`　`--el-color-primary` → `color`
- `.el-dialog__title`　`--el-dialog-font-line-height` → `line-height`，`--el-dialog-title-font-size` → `font-size`，`--el-text-color-primary` → `color`
- `.el-dialog__body`　`--el-text-color-regular` → `color`，`--el-dialog-content-font-size` → `font-size`
- `.el-dialog__footer`　`--el-dialog-padding-primary` → `padding-top`

</details>

<details>
<summary>Element Plus · divider（3 条）</summary>

- `.el-divider--horizontal`　`--el-border-color + --el-border-style` → `border-top`
- `.el-divider--vertical`　`--el-border-color + --el-border-style` → `border-left`
- `.el-divider__text`　`--el-bg-color` → `background-color`，`--el-text-color-primary` → `color`

</details>

<details>
<summary>Element Plus · drawer（10 条）</summary>

- `.el-drawer`　`--el-dialog-bg-color + --el-bg-color` → `--el-drawer-bg-color`，`--el-dialog-padding-primary` → `--el-drawer-padding-primary`，`--el-drawer-bg-color` → `background-color`，`--el-box-shadow-dark` → `box-shadow`，`--el-transition-duration` → `transition`
- `.el-drawer__header`　`--el-text-color-primary` → `color`，`--el-drawer-padding-primary` → `padding`
- `.el-drawer__footer`　`--el-drawer-padding-primary` → `padding`
- `.el-drawer__close-btn`　`--el-font-size-extra-large` → `font-size`
- `.el-drawer__close-btn:focus i,.el-drawer__close-btn:hover i`　`--el-color-primary` → `color`
- `.el-drawer__body`　`--el-drawer-padding-primary` → `padding`
- `.el-drawer__dragger:hover:before`　`--el-color-primary` → `background-color`
- `.el-drawer.ltr>.el-drawer__dragger,.el-drawer.rtl>.el-drawer__dragger`　`--el-drawer-dragger-size` → `width`
- `.el-drawer.ttb>.el-drawer__dragger,.el-drawer.btt>.el-drawer__dragger`　`--el-drawer-dragger-size` → `height`
- `.el-drawer-fade-enter-active,.el-drawer-fade-leave-active`　`--el-transition-duration` → `transition`

</details>

<details>
<summary>Element Plus · dropdown（13 条）</summary>

- `.el-dropdown`　`--el-box-shadow-light` → `--el-dropdown-menu-box-shadow`，`--el-color-primary-light-9` → `--el-dropdown-menuItem-hover-fill`，`--el-color-primary` → `--el-dropdown-menuItem-hover-color`，`--el-text-color-regular` → `color`，`--el-font-size-base` → `font-size`
- `.el-dropdown.is-disabled`　`--el-text-color-placeholder` → `color`
- `.el-dropdown__popper`　`--el-box-shadow-light` → `--el-dropdown-menu-box-shadow`，`--el-color-primary-light-9` → `--el-dropdown-menuItem-hover-fill`，`--el-color-primary` → `--el-dropdown-menuItem-hover-color`
- `.el-dropdown__popper.el-popper`　`--el-bg-color-overlay` → `background`，`--el-border-color-light` → `border`，`--el-dropdown-menu-box-shadow` → `box-shadow`
- `.el-dropdown__popper.el-popper .el-popper__arrow:before`　`--el-border-color-light` → `border`
- `.el-dropdown__popper .el-scrollbar__bar`　`--el-dropdown-menu-index` → `z-index`
- `.el-dropdown .el-dropdown__caret-button:before`　`--el-overlay-color-lighter` → `background`
- `.el-dropdown .el-dropdown__caret-button.el-button:before`　`--el-border-color` → `background`
- `.el-dropdown-menu`　`--el-dropdown-menu-index` → `z-index`，`--el-bg-color-overlay` → `background-color`，`--el-border-radius-base` → `border-radius`
- `.el-dropdown-menu__item`　`--el-font-size-base` → `font-size`，`--el-text-color-regular` → `color`
- `.el-dropdown-menu__item:not(.is-disabled):hover,.el-dropdown-menu__item:not(.is-disabled):focus`　`--el-dropdown-menuItem-hover-fill` → `background-color`，`--el-dropdown-menuItem-hover-color` → `color`
- `.el-dropdown-menu__item--divided`　`--el-border-color-lighter` → `border-top`
- `.el-dropdown-menu__item.is-disabled`　`--el-text-color-disabled` → `color`

</details>

<details>
<summary>Element Plus · empty（7 条）</summary>

- `.el-empty`　`--el-color-white` → `--el-empty-fill-color-0`，`--el-empty-padding` → `padding`
- `.el-empty__image`　`--el-empty-image-width` → `width`
- `.el-empty__image svg`　`--el-svg-monochrome-grey` → `color`
- `.el-empty__description`　`--el-empty-description-margin-top` → `margin-top`
- `.el-empty__description p`　`--el-font-size-base` → `font-size`，`--el-text-color-secondary` → `color`
- `.el-empty__bottom`　`--el-empty-bottom-margin-top` → `margin-top`
- `html.dark .el-empty`　`--el-color-black` → `--el-empty-fill-color-0`

</details>

<details>
<summary>Element Plus · fade（2 条）</summary>

- `.el-fade-in-linear-enter-active,.el-fade-in-linear-leave-active`　`--el-transition-fade-linear` → `transition`
- `.el-fade-in-enter-active,.el-fade-in-leave-active`　`--el-transition-duration` → `transition`

</details>

<details>
<summary>Element Plus · footer（1 条）</summary>

- `.el-footer`　`--el-footer-padding` → `padding`，`--el-footer-height` → `height`

</details>

<details>
<summary>Element Plus · form（12 条）</summary>

- `.el-form-item`　`--el-form-item-margin-bottom` → `margin-bottom`
- `.el-form-item--large`　`--font-size` → `--el-form-label-font-size`
- `.el-form-item--default`　`--font-size` → `--el-form-label-font-size`
- `.el-form-item--small`　`--font-size` → `--el-form-label-font-size`
- `.el-form-item__label`　`--el-form-label-font-size` → `font-size`，`--el-text-color-regular` → `color`
- `.el-form-item__content`　`--font-size` → `font-size`
- `.el-form-item__error`　`--el-color-danger` → `color`
- `.el-form-item.is-required:not(.is-no-asterisk).asterisk-left>.el-form-item__label:before,.el-form-item.is-required:not(.is-no-asterisk).asterisk-left>.el-form-item__label-wrap>.el-form-item__label:before`　`--el-color-danger` → `color`
- `.el-form-item.is-required:not(.is-no-asterisk).asterisk-right>.el-form-item__label:after,.el-form-item.is-required:not(.is-no-asterisk).asterisk-right>.el-form-item__label-wrap>.el-form-item__label:after`　`--el-color-danger` → `color`
- `.el-form-item.is-error .el-form-item__content .el-input__wrapper,.el-form-item.is-error .el-form-item__content .el-input__wrapper:hover,.el-form-item.is-error .el-form-item__content .el-input__wrapper:focus,.el-form-item.is-error .el-form-item__content .el-input__wrapper.is-focus,.el-form-item.is-error .el-form-item__content .el-textarea__inner,.el-form-item.is-error .el-form-item__content .el-textarea__inner:hover,.el-form-item.is-error .el-form-item__content .el-textarea__inner:focus,.el-form-item.is-error .el-form-item__content .el-textarea__inner.is-focus,.el-form-item.is-error .el-form-item__content .el-select__wrapper,.el-form-item.is-error .el-form-item__content .el-select__wrapper:hover,.el-form-item.is-error .el-form-item__content .el-select__wrapper:focus,.el-form-item.is-error .el-form-item__content .el-select__wrapper.is-focus,.el-form-item.is-error .el-form-item__content .el-input-tag__wrapper,.el-form-item.is-error .el-form-item__content .el-input-tag__wrapper:hover,.el-form-item.is-error .el-form-item__content .el-input-tag__wrapper:focus,.el-form-item.is-error .el-form-item__content .el-input-tag__wrapper.is-focus,.el-form-item.is-error .el-form-item__content :not(.el-input-otp--underlined) .el-input-otp__input-field,.el-form-item.is-error .el-form-item__content :not(.el-input-otp--underlined) .el-input-otp__input-field:hover,.el-form-item.is-error .el-form-item__content :not(.el-input-otp--underlined) .el-input-otp__input-field:focus,.el-form-item.is-error .el-form-item__content :not(.el-input-otp--underlined) .el-input-otp__input-field.is-focus,.el-form-item.is-error .el-form-item__content .el-input-otp--underlined .el-input-otp__input-field:after,.el-form-item.is-error .el-form-item__content .el-input-otp--underlined .el-input-otp__input-field:hover:after,.el-form-item.is-error .el-form-item__content .el-input-otp--underlined .el-input-otp__input-field:focus:after,.el-form-item.is-error .el-form-item__content .el-input-otp--underlined .el-input-otp__input-field.is-focus:after`　`--el-color-danger` → `box-shadow`
- `.el-form-item.is-error .el-form-item__content .el-input__validateIcon`　`--el-color-danger` → `color`
- `.el-form`　`--el-font-size-base` → `--el-form-label-font-size`

</details>

<details>
<summary>Element Plus · header（1 条）</summary>

- `.el-header`　`--el-header-padding` → `padding`，`--el-header-height` → `height`

</details>

<details>
<summary>Element Plus · icon（1 条）</summary>

- `.el-icon`　`--color` → `color`

</details>

<details>
<summary>Element Plus · image（6 条）</summary>

- `.el-image-viewer__actions`　`--el-text-color-regular` → `background-color`
- `.el-image-viewer__prev`　`--el-text-color-regular` → `background-color`
- `.el-image-viewer__next`　`--el-text-color-regular` → `background-color`
- `.el-image-viewer__close`　`--el-text-color-regular` → `background-color`
- `.el-image__placeholder`　`--el-fill-color-light` → `background`
- `.el-image__error`　`--el-fill-color-light` → `background`，`--el-text-color-placeholder` → `color`

</details>

<details>
<summary>Element Plus · input（81 条）</summary>

- `.el-input`　`--el-text-color-regular` → `--el-input-text-color`，`--el-border` → `--el-input-border`，`--el-border-color-hover` → `--el-input-hover-border、--el-input-hover-border-color`，`--el-color-primary` → `--el-input-focus-border、--el-input-focus-border-color`，`--el-border-color` → `--el-input-border-color`，`--el-border-radius-base` → `--el-input-border-radius`，`--el-fill-color-blank` → `--el-input-bg-color`，`--el-text-color-placeholder` → `--el-input-icon-color、--el-input-placeholder-color`，`--el-text-color-secondary` → `--el-input-clear-hover-color`，`--el-component-size` → `--el-input-height`，`--el-font-size-base` → `font-size`，`--el-input-width` → `width`，`--el-input-height` → `line-height`
- `.el-input::-webkit-scrollbar-thumb`　`--el-text-color-disabled` → `background`
- `.el-input::-webkit-scrollbar-corner`　`--el-fill-color-blank` → `background`
- `.el-input::-webkit-scrollbar-track`　`--el-fill-color-blank` → `background`
- `.el-input::-webkit-scrollbar-track-piece`　`--el-fill-color-blank` → `background`
- `.el-input .el-input__clear,.el-input .el-input__password`　`--el-input-icon-color` → `color`
- `.el-input .el-input__clear:hover,.el-input .el-input__password:hover`　`--el-input-clear-hover-color` → `color`
- `.el-input .el-input__count`　`--el-color-info` → `color`
- `.el-input .el-input__count .el-input__count-inner`　`--el-fill-color-blank` → `background`
- `.el-input__wrapper`　`--el-input-bg-color + --el-fill-color-blank` → `background-color`，`--el-input-border-radius + --el-border-radius-base` → `border-radius`，`--el-transition-box-shadow` → `transition`，`--el-input-border-color + --el-border-color` → `box-shadow`
- `.el-input__wrapper:hover`　`--el-input-hover-border-color` → `box-shadow`
- `.el-input__wrapper.is-focus`　`--el-input-focus-border-color` → `box-shadow`
- `.el-input`　`--el-input-height` → `--el-input-inner-height`
- `.el-input__inner`　`--el-input-text-color + --el-text-color-regular` → `color`，`--el-input-inner-height` → `height、line-height`
- `.el-input__inner::placeholder`　`--el-input-placeholder-color + --el-text-color-placeholder` → `color`
- `.el-input__prefix`　`--el-input-inner-height` → `line-height`，`--el-input-icon-color + --el-text-color-placeholder` → `color`，`--el-transition-duration` → `transition`
- `.el-input__suffix`　`--el-input-inner-height` → `line-height`，`--el-input-icon-color + --el-text-color-placeholder` → `color`，`--el-transition-duration` → `transition`
- `.el-input .el-input__icon`　`--el-transition-duration` → `transition`
- `.el-input .el-input__clear`　`--el-transition-duration` → `transition`
- `.el-input.is-active .el-input__wrapper`　`--el-input-focus-color` → `box-shadow`
- `.el-input.is-disabled .el-input__wrapper`　`--el-disabled-bg-color` → `background-color`，`--el-disabled-border-color` → `box-shadow`
- `.el-input.is-disabled .el-input__inner`　`--el-disabled-text-color` → `color、-webkit-text-fill-color`
- `.el-input.is-disabled .el-input__inner::placeholder`　`--el-text-color-placeholder` → `color`
- `.el-input.is-exceed .el-input__wrapper`　`--el-color-danger` → `box-shadow`
- `.el-input.is-exceed .el-input__suffix .el-input__count`　`--el-color-danger` → `color`
- `.el-input--large`　`--el-component-size-large` → `--el-input-height`
- `.el-input--large`　`--el-input-height` → `--el-input-inner-height`
- `.el-input--small`　`--el-component-size-small` → `--el-input-height`
- `.el-input--small`　`--el-input-height` → `--el-input-inner-height`
- `.el-input-group__append,.el-input-group__prepend`　`--el-fill-color-light` → `background-color`，`--el-color-info` → `color`，`--el-input-border-radius` → `border-radius`
- `.el-input-group__prepend`　`--el-input-border-color` → `box-shadow`
- `.el-input-group__append`　`--el-input-border-color` → `box-shadow`
- `.el-input-group--prepend .el-input-group__prepend .el-select .el-select__wrapper`　`--el-input-border-color` → `box-shadow`
- `.el-input-group--append .el-input-group__append .el-select .el-select__wrapper`　`--el-input-border-color` → `box-shadow`
- `.el-input-number__increase,.el-input-number__decrease`　`--el-fill-color-light` → `background`，`--el-text-color-regular` → `color`
- `.el-input-number__increase:hover,.el-input-number__decrease:hover`　`--el-color-primary` → `color`
- `.el-input-number__increase:hover~.el-input:not(.is-disabled) .el-input__wrapper,.el-input-number__decrease:hover~.el-input:not(.is-disabled) .el-input__wrapper`　`--el-input-focus-border-color + --el-color-primary` → `box-shadow`
- `.el-input-number__increase.is-disabled,.el-input-number__decrease.is-disabled`　`--el-disabled-text-color` → `color`
- `.el-input-number__increase`　`--el-border-radius-base` → `border-radius`，`--el-border` → `border-left`
- `.el-input-number__decrease`　`--el-border-radius-base` → `border-radius`，`--el-border` → `border-right`
- `.el-input-number.is-disabled .el-input-number__increase,.el-input-number.is-disabled .el-input-number__decrease`　`--el-disabled-border-color` → `border-color、color`
- `.el-input-number.is-disabled .el-input-number__increase:hover,.el-input-number.is-disabled .el-input-number__decrease:hover`　`--el-disabled-border-color` → `color`
- `.el-input-number.is-controls-right .el-input-number__increase,.el-input-number.is-controls-right .el-input-number__decrease`　`--el-input-number-controls-height` → `height、line-height`
- `.el-input-number.is-controls-right .el-input-number__increase`　`--el-border-radius-base` → `border-radius`，`--el-border` → `border-bottom`
- `.el-input-number.is-controls-right .el-input-number__decrease`　`--el-border` → `border-left`，`--el-border-radius-base` → `border-radius`
- `.el-input-tag`　`--el-border-color-hover` → `--el-input-tag-border-color-hover`，`--el-text-color-placeholder` → `--el-input-tag-placeholder-color`，`--el-disabled-text-color` → `--el-input-tag-disabled-color`，`--el-disabled-border-color` → `--el-input-tag-disabled-border`，`--el-font-size-base` → `--el-input-tag-font-size`，`--el-text-color-secondary` → `--el-input-tag-close-hover-color`，`--el-text-color-regular` → `--el-input-tag-text-color`，`--el-color-primary` → `--el-input-tag-input-focus-border-color`，`--el-component-size` → `--el-input-tag-mini-height`，`--el-input-tag-font-size` → `font-size`，`--el-input-tag-padding` → `padding`，`--el-input-tag-width` → `width`，`--el-input-tag-mini-height` → `min-height`，`--el-input-tag-line-height` → `line-height`，`--el-border-radius-base` → `border-radius`，`--el-fill-color-blank` → `background-color`，`--el-transition-duration` → `transition`，`--el-border-color` → `box-shadow`
- `.el-input-tag.is-focused`　`--el-color-primary` → `box-shadow`
- `.el-input-tag.is-hovering:not(.is-focused)`　`--el-border-color-hover` → `box-shadow`
- `.el-input-tag.is-disabled`　`--el-fill-color-light` → `background-color`，`--el-input-tag-disabled-border` → `box-shadow`
- `.el-input-tag.is-disabled:hover`　`--el-input-tag-disabled-border` → `box-shadow`
- `.el-input-tag.is-disabled.is-focus`　`--el-input-focus-border-color` → `box-shadow`
- `.el-input-tag__prefix`　`--el-input-tag-inner-padding` → `padding`，`--el-input-icon-color + --el-text-color-placeholder` → `color`
- `.el-input-tag__suffix`　`--el-input-tag-inner-padding` → `padding`，`--el-input-icon-color + --el-text-color-placeholder` → `color`
- `.el-input-tag__input-tag-list .el-tag.el-tag--plain`　`--el-tag-border-color` → `border-color`
- `.el-input-tag__inner`　`--el-input-tag-gap` → `gap`
- `.el-input-tag__inner.is-left-space`　`--el-input-tag-inner-padding` → `margin-left`
- `.el-input-tag__inner.is-right-space`　`--el-input-tag-inner-padding` → `margin-right`
- `.el-input-tag__drop-indicator`　`--el-input-tag-line-height` → `height`，`--el-color-primary` → `background-color`
- `.el-input-tag__inner .el-tag.el-tag--plain`　`--el-tag-border-color` → `border-color`
- `.el-input-tag__input`　`--el-input-tag-text-color` → `color`
- `.el-input-tag__input::placeholder`　`--el-input-tag-placeholder-color` → `color`
- `.el-input-tag--small`　`--el-component-size-small` → `--el-input-tag-mini-height`
- `.el-input-otp`　`--el-text-color-regular` → `--el-input-otp-text-color`，`--el-input-otp-size` → `--el-input-otp-field-width`
- `.el-input-otp`　`--el-input-otp-gap` → `column-gap`，`--el-input-otp-font-size` → `font-size`，`--el-input-otp-size` → `height`
- `.el-input-otp__input-field`　`--el-input-otp-field-width + --el-input-otp-size` → `width`，`--el-border-radius-base` → `border-radius`
- `.el-input-otp__input`　`--el-input-otp-text-color + --el-text-color-regular` → `color`
- `.el-input-otp.is-disabled .el-input-otp__input`　`--el-text-color-disabled` → `color`
- `.el-input-otp--outlined .el-input-otp__input-field`　`--el-border-color` → `box-shadow`
- `@media (hover:hover) .el-input-otp--outlined .el-input-otp__input-field:hover`　`--el-color-primary-light-5` → `box-shadow`
- `.el-input-otp--outlined .el-input-otp__input-field:focus-within`　`--el-color-primary` → `box-shadow`
- `.el-input-otp--outlined.is-disabled .el-input-otp__input-field`　`--el-fill-color-light` → `background-color`
- `@media (hover:hover) .el-input-otp--outlined.is-disabled .el-input-otp__input-field:hover`　`--el-border-color` → `box-shadow`
- `.el-input-otp--filled .el-input-otp__input-field`　`--el-fill-color` → `background-color`
- `@media (hover:hover) .el-input-otp--filled .el-input-otp__input-field:hover`　`--el-fill-color-dark` → `background-color`
- `.el-input-otp--filled .el-input-otp__input-field:focus-within`　`--el-fill-color-blank` → `background-color`，`--el-color-primary` → `box-shadow`
- `.el-input-otp--filled.is-disabled .el-input-otp__input-field`　`--el-fill-color-light` → `background-color`
- `@media (hover:hover) .el-input-otp--filled.is-disabled .el-input-otp__input-field:hover`　`--el-fill-color-light` → `background-color`
- `.el-input-otp--underlined .el-input-otp__input-field:after`　`--el-border-color` → `background-color`
- `@media (hover:hover) .el-input-otp--underlined .el-input-otp__input-field:hover:after`　`--el-color-primary-light-5` → `background-color`
- `.el-input-otp--underlined .el-input-otp__input-field:focus-within:after`　`--el-color-primary` → `background-color`
- `@media (hover:hover) .el-input-otp--underlined.is-disabled .el-input-otp__input-field:hover:after`　`--el-border-color` → `background-color`

</details>

<details>
<summary>Element Plus · link（13 条）</summary>

- `.el-link`　`--el-font-size-base` → `--el-link-font-size`，`--el-font-weight-primary` → `--el-link-font-weight`，`--el-text-color-regular` → `--el-link-text-color`，`--el-color-primary` → `--el-link-hover-text-color`，`--el-text-color-placeholder` → `--el-link-disabled-text-color`，`--el-link-font-size` → `font-size`，`--el-link-font-weight` → `font-weight`，`--el-link-text-color` → `color`
- `.el-link.is-hover-underline:hover:after`　`--el-link-hover-text-color` → `border-bottom`
- `.el-link.is-underline:after`　`--el-link-text-color` → `border-bottom`
- `.el-link:hover`　`--el-link-hover-text-color` → `color`
- `.el-link:hover:after`　`--el-link-hover-text-color` → `border-color`
- `.el-link.el-link--primary`　`--el-color-primary` → `--el-link-text-color`，`--el-color-primary-light-3` → `--el-link-hover-text-color`，`--el-color-primary-light-5` → `--el-link-disabled-text-color`
- `.el-link.el-link--success`　`--el-color-success` → `--el-link-text-color`，`--el-color-success-light-3` → `--el-link-hover-text-color`，`--el-color-success-light-5` → `--el-link-disabled-text-color`
- `.el-link.el-link--warning`　`--el-color-warning` → `--el-link-text-color`，`--el-color-warning-light-3` → `--el-link-hover-text-color`，`--el-color-warning-light-5` → `--el-link-disabled-text-color`
- `.el-link.el-link--danger`　`--el-color-danger` → `--el-link-text-color`，`--el-color-danger-light-3` → `--el-link-hover-text-color`，`--el-color-danger-light-5` → `--el-link-disabled-text-color`
- `.el-link.el-link--error`　`--el-color-error` → `--el-link-text-color`，`--el-color-error-light-3` → `--el-link-hover-text-color`，`--el-color-error-light-5` → `--el-link-disabled-text-color`
- `.el-link.el-link--info`　`--el-color-info` → `--el-link-text-color`，`--el-color-info-light-3` → `--el-link-hover-text-color`，`--el-color-info-light-5` → `--el-link-disabled-text-color`
- `.el-link.is-disabled`　`--el-link-disabled-text-color` → `color`
- `.el-link.is-disabled:after`　`--el-link-disabled-text-color` → `border-color`

</details>

<details>
<summary>Element Plus · loading（8 条）</summary>

- `.el-loading-mask`　`--el-mask-color` → `background-color`，`--el-transition-duration` → `transition`
- `.el-loading-mask.is-fullscreen .el-loading-spinner`　`--el-loading-fullscreen-spinner-size` → `margin-top`
- `.el-loading-mask.is-fullscreen .el-loading-spinner .circular`　`--el-loading-fullscreen-spinner-size` → `height、width`
- `.el-loading-spinner`　`--el-loading-spinner-size` → `margin-top`
- `.el-loading-spinner .el-loading-text`　`--el-color-primary` → `color`
- `.el-loading-spinner .circular`　`--el-loading-spinner-size` → `height、width`
- `.el-loading-spinner .path`　`--el-color-primary` → `stroke`
- `.el-loading-spinner i`　`--el-color-primary` → `color`

</details>

<details>
<summary>Element Plus · main（1 条）</summary>

- `.el-main`　`--el-main-padding` → `padding`

</details>

<details>
<summary>Element Plus · mention（13 条）</summary>

- `.el-mention__popper.el-popper`　`--el-bg-color-overlay` → `background`，`--el-border-color-light` → `border`，`--el-box-shadow-light` → `box-shadow`
- `.el-mention__popper.el-popper .el-popper__arrow:before`　`--el-border-color-light` → `border`
- `.el-mention-dropdown`　`--el-font-size-base` → `--el-mention-font-size`，`--el-bg-color-overlay` → `--el-mention-bg-color`，`--el-box-shadow-light` → `--el-mention-shadow`，`--el-border-color-light` → `--el-mention-border`，`--el-text-color-regular` → `--el-mention-option-color`，`--el-fill-color-light` → `--el-mention-option-hover-background`，`--el-color-primary` → `--el-mention-option-selected-color`，`--el-text-color-placeholder` → `--el-mention-option-disabled-color`，`--el-text-color-secondary` → `--el-mention-option-loading-color`
- `.el-mention-dropdown__item`　`--el-mention-font-size` → `font-size`，`--el-mention-option-color` → `color`，`--el-mention-option-height` → `height、line-height`，`--el-mention-option-min-width` → `min-width`
- `.el-mention-dropdown__item.is-hovering`　`--el-mention-option-hover-background` → `background-color`
- `.el-mention-dropdown__item.is-selected`　`--el-mention-option-selected-color` → `color`
- `.el-mention-dropdown__item.is-disabled`　`--el-mention-option-disabled-color` → `color`
- `.el-mention-dropdown`　`--el-index-top` → `z-index`，`--el-border-radius-base` → `border-radius`
- `.el-mention-dropdown__loading`　`--el-mention-option-loading-color` → `color`，`--el-mention-option-min-width` → `min-width`
- `.el-mention-dropdown__wrap`　`--el-mention-max-height` → `max-height`
- `.el-mention-dropdown__list`　`--el-mention-padding` → `padding`
- `.el-mention-dropdown__header`　`--el-mention-header-padding` → `padding`，`--el-mention-border` → `border-bottom`
- `.el-mention-dropdown__footer`　`--el-mention-footer-padding` → `padding`，`--el-mention-border` → `border-top`

</details>

<details>
<summary>Element Plus · menu（24 条）</summary>

- `.el-menu`　`--el-menu-border-color` → `border-right`，`--el-menu-bg-color` → `background-color`
- `.el-menu--vertical:not(.el-menu--collapse):not(.el-menu--popup-container) .el-menu-item,.el-menu--vertical:not(.el-menu--collapse):not(.el-menu--popup-container) .el-sub-menu__title,.el-menu--vertical:not(.el-menu--collapse):not(.el-menu--popup-container) .el-menu-item-group__title`　`--el-menu-base-level-padding + --el-menu-level + --el-menu-level-padding` → `padding-left`
- `.el-menu:not(.el-menu--collapse) .el-sub-menu__title`　`--el-menu-base-level-padding + --el-menu-icon-width` → `padding-right`
- `.el-menu--horizontal`　`--el-menu-horizontal-height` → `height`
- `.el-menu--horizontal.el-menu`　`--el-menu-border-color` → `border-bottom`
- `.el-menu--horizontal>.el-menu-item`　`--el-menu-text-color` → `color`
- `.el-menu--horizontal>.el-sub-menu:hover .el-sub-menu__title`　`--el-menu-hover-text-color` → `color`
- `.el-menu--horizontal>.el-sub-menu.is-active .el-sub-menu__title`　`--el-menu-active-color` → `border-bottom、color`
- `.el-menu--horizontal>.el-sub-menu .el-sub-menu__title`　`--el-menu-text-color` → `color`
- `.el-menu--horizontal>.el-sub-menu .el-sub-menu__title:hover`　`--el-menu-bg-color` → `background-color`
- `.el-menu--horizontal .el-menu .el-menu-item,.el-menu--horizontal .el-menu .el-sub-menu__title`　`--el-menu-bg-color` → `background-color`，`--el-menu-horizontal-sub-item-height` → `height、line-height`，`--el-menu-text-color` → `color`
- `.el-menu--horizontal .el-menu .el-menu-item.is-active,.el-menu--horizontal .el-menu .el-menu-item.is-active:hover,.el-menu--horizontal .el-menu .el-sub-menu.is-active>.el-sub-menu__title,.el-menu--horizontal .el-menu .el-sub-menu.is-active>.el-sub-menu__title:hover`　`--el-menu-active-color` → `color`
- `.el-menu--horizontal .el-menu-item:not(.is-disabled):hover,.el-menu--horizontal .el-menu-item:not(.is-disabled):focus`　`--el-menu-active-color + --el-menu-hover-text-color` → `color`，`--el-menu-hover-bg-color` → `background-color`
- `.el-menu--horizontal>.el-menu-item.is-active`　`--el-menu-active-color` → `border-bottom、color`
- `.el-menu--collapse`　`--el-menu-icon-width + --el-menu-base-level-padding` → `width`
- `.el-menu--collapse>.el-menu-item [class^=el-icon],.el-menu--collapse>.el-sub-menu>.el-sub-menu__title [class^=el-icon],.el-menu--collapse>.el-menu-item-group>ul>.el-sub-menu>.el-sub-menu__title [class^=el-icon]`　`--el-menu-icon-width` → `width`
- `.el-menu--collapse .el-sub-menu.is-active .el-sub-menu__title`　`--el-menu-active-color` → `color`
- `.el-menu--popup`　`--el-border-radius-small` → `border-radius`，`--el-box-shadow-light` → `box-shadow`
- `.el-menu-item`　`--el-menu-item-height` → `height、line-height`，`--el-menu-item-font-size` → `font-size`，`--el-menu-text-color` → `color`，`--el-menu-base-level-padding` → `padding`，`--el-transition-duration` → `transition`
- `.el-menu-item:hover`　`--el-menu-hover-bg-color` → `background-color`
- `.el-menu-item [class^=el-icon]`　`--el-menu-icon-width` → `width`
- `.el-menu-item.is-active`　`--el-menu-active-color` → `color`
- `.el-menu-item .el-menu-tooltip__trigger`　`--el-menu-base-level-padding` → `padding`
- `.el-menu-item-group__title`　`--el-menu-base-level-padding` → `padding`，`--el-text-color-secondary` → `color`

</details>

<details>
<summary>Element Plus · message（36 条）</summary>

- `.el-message-box`　`--el-text-color-primary` → `--el-messagebox-title-color`，`--el-box-shadow` → `--el-messagebox-box-shadow`，`--el-font-size-large` → `--el-messagebox-font-size`，`--el-font-size-base` → `--el-messagebox-content-font-size`，`--el-text-color-regular` → `--el-messagebox-content-color`，`--el-font-line-height-primary` → `--el-messagebox-font-line-height`，`--el-messagebox-width` → `max-width`，`--el-messagebox-padding-primary` → `padding`，`--el-bg-color` → `background-color`，`--el-messagebox-border-radius` → `border-radius`，`--el-messagebox-font-size` → `font-size`，`--el-messagebox-box-shadow` → `box-shadow`
- `.el-message-box__header`　`--el-messagebox-padding-primary` → `padding-bottom`
- `.el-message-box__header.show-close`　`--el-messagebox-padding-primary + --el-message-close-size` → `padding-right`
- `.el-message-box__title`　`--el-messagebox-font-size` → `font-size`，`--el-messagebox-font-line-height` → `line-height`，`--el-messagebox-title-color` → `color`
- `.el-message-box__headerbtn`　`--el-message-close-size` → `font-size`
- `.el-message-box__headerbtn .el-message-box__close`　`--el-color-info` → `color`
- `.el-message-box__headerbtn:focus .el-message-box__close,.el-message-box__headerbtn:hover .el-message-box__close`　`--el-color-primary` → `color`
- `.el-message-box__content`　`--el-messagebox-content-color` → `color`，`--el-messagebox-content-font-size` → `font-size`
- `.el-message-box__input div.invalid>input,.el-message-box__input div.invalid>input:focus`　`--el-color-error` → `border-color`
- `.el-message-box__status.el-message-box-icon--primary`　`--el-color-primary` → `--el-messagebox-color`，`--el-messagebox-color` → `color`
- `.el-message-box__status.el-message-box-icon--success`　`--el-color-success` → `--el-messagebox-color`，`--el-messagebox-color` → `color`
- `.el-message-box__status.el-message-box-icon--info`　`--el-color-info` → `--el-messagebox-color`，`--el-messagebox-color` → `color`
- `.el-message-box__status.el-message-box-icon--warning`　`--el-color-warning` → `--el-messagebox-color`，`--el-messagebox-color` → `color`
- `.el-message-box__status.el-message-box-icon--error`　`--el-color-error` → `--el-messagebox-color`，`--el-messagebox-color` → `color`
- `.el-message-box__message p`　`--el-messagebox-font-line-height` → `line-height`
- `.el-message-box__errormsg`　`--el-color-error` → `color`，`--el-messagebox-error-font-size` → `font-size`，`--el-messagebox-font-line-height` → `line-height`
- `.el-message-box__btns`　`--el-messagebox-padding-primary` → `padding-top`
- `.el-message`　`--el-color-info-light-9` → `--el-message-bg-color`，`--el-border-color-lighter` → `--el-message-border-color`，`--el-text-color-placeholder` → `--el-message-close-icon-color`，`--el-text-color-secondary` → `--el-message-close-hover-color`，`--el-border-radius-base` → `border-radius`，`--el-border-width` → `border-width`，`--el-border-style` → `border-style`，`--el-message-border-color` → `border-color`，`--el-message-bg-color` → `background-color`，`--el-transition-duration` → `transition`，`--el-message-padding` → `padding`
- `.el-message.is-plain`　`--el-bg-color-overlay` → `background-color、border-color`，`--el-box-shadow-light` → `box-shadow`
- `.el-message--primary`　`--el-color-primary-light-9` → `--el-message-bg-color`，`--el-color-primary-light-8` → `--el-message-border-color`，`--el-color-primary` → `--el-message-text-color`
- `.el-message--primary .el-message__content`　`--el-message-text-color` → `color`
- `.el-message .el-message-icon--primary`　`--el-message-text-color` → `color`
- `.el-message--success`　`--el-color-success-light-9` → `--el-message-bg-color`，`--el-color-success-light-8` → `--el-message-border-color`，`--el-color-success` → `--el-message-text-color`
- `.el-message--success .el-message__content`　`--el-message-text-color` → `color`
- `.el-message .el-message-icon--success`　`--el-message-text-color` → `color`
- `.el-message--info`　`--el-color-info-light-9` → `--el-message-bg-color`，`--el-color-info-light-8` → `--el-message-border-color`，`--el-color-info` → `--el-message-text-color`
- `.el-message--info .el-message__content`　`--el-message-text-color` → `color`
- `.el-message .el-message-icon--info`　`--el-message-text-color` → `color`
- `.el-message--warning`　`--el-color-warning-light-9` → `--el-message-bg-color`，`--el-color-warning-light-8` → `--el-message-border-color`，`--el-color-warning` → `--el-message-text-color`
- `.el-message--warning .el-message__content`　`--el-message-text-color` → `color`
- `.el-message .el-message-icon--warning`　`--el-message-text-color` → `color`
- `.el-message--error`　`--el-color-error-light-9` → `--el-message-bg-color`，`--el-color-error-light-8` → `--el-message-border-color`，`--el-color-error` → `--el-message-text-color`
- `.el-message--error .el-message__content`　`--el-message-text-color` → `color`
- `.el-message .el-message-icon--error`　`--el-message-text-color` → `color`
- `.el-message .el-message__closeBtn`　`--el-message-close-icon-color` → `color`，`--el-message-close-size` → `font-size`
- `.el-message .el-message__closeBtn:hover`　`--el-message-close-hover-color` → `color`

</details>

<details>
<summary>Element Plus · month（10 条）</summary>

- `.el-month-table td.today .el-date-table-cell__text`　`--el-color-primary` → `color`
- `.el-month-table td.disabled .el-date-table-cell__text`　`--el-fill-color-light` → `background-color`，`--el-text-color-placeholder` → `color`
- `.el-month-table td.disabled .el-date-table-cell__text:hover`　`--el-text-color-placeholder` → `color`
- `.el-month-table td .el-date-table-cell__text`　`--el-datepicker-text-color` → `color`
- `.el-month-table td .el-date-table-cell__text:hover`　`--el-datepicker-hover-text-color` → `color`
- `.el-month-table td.in-range .el-date-table-cell`　`--el-datepicker-inrange-bg-color` → `background-color`
- `.el-month-table td.in-range .el-date-table-cell:hover`　`--el-datepicker-inrange-hover-bg-color` → `background-color`
- `.el-month-table td.start-date .el-date-table-cell__text,.el-month-table td.end-date .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-month-table td.current:not(.disabled) .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-month-table td:focus-visible .el-date-table-cell__text`　`--el-datepicker-active-color` → `outline`

</details>

<details>
<summary>Element Plus · notification（12 条）</summary>

- `.el-notification`　`--el-box-shadow-light` → `--el-notification-shadow`，`--el-border-color-lighter` → `--el-notification-border-color`，`--el-message-close-size` → `--el-notification-close-font-size`，`--el-font-size-base` → `--el-notification-content-font-size`，`--el-text-color-regular` → `--el-notification-content-color、--el-notification-close-hover-color`，`--el-text-color-primary` → `--el-notification-title-color`，`--el-text-color-secondary` → `--el-notification-close-color`，`--el-notification-width` → `width`，`--el-notification-padding` → `padding`，`--el-notification-radius` → `border-radius`，`--el-notification-border-color` → `border`，`--el-bg-color-overlay` → `background-color`，`--el-notification-shadow` → `box-shadow`，`--el-transition-duration` → `transition`
- `.el-notification__group`　`--el-notification-group-margin-left` → `margin-left`，`--el-notification-group-margin-right` → `margin-right`
- `.el-notification__title`　`--el-notification-title-font-size` → `font-size`，`--el-notification-icon-size` → `line-height`，`--el-notification-title-color` → `color`
- `.el-notification__content`　`--el-notification-content-font-size` → `font-size`，`--el-notification-content-color` → `color`
- `.el-notification .el-notification__icon`　`--el-notification-icon-size` → `height、width、font-size`
- `.el-notification .el-notification__closeBtn`　`--el-notification-close-color` → `color`，`--el-notification-close-font-size` → `font-size`
- `.el-notification .el-notification__closeBtn:hover`　`--el-notification-close-hover-color` → `color`
- `.el-notification .el-notification--primary`　`--el-color-primary` → `--el-notification-icon-color`，`--el-notification-icon-color` → `color`
- `.el-notification .el-notification--success`　`--el-color-success` → `--el-notification-icon-color`，`--el-notification-icon-color` → `color`
- `.el-notification .el-notification--info`　`--el-color-info` → `--el-notification-icon-color`，`--el-notification-icon-color` → `color`
- `.el-notification .el-notification--warning`　`--el-color-warning` → `--el-notification-icon-color`，`--el-notification-icon-color` → `color`
- `.el-notification .el-notification--error`　`--el-color-error` → `--el-notification-icon-color`，`--el-notification-icon-color` → `color`

</details>

<details>
<summary>Element Plus · opacity（1 条）</summary>

- `.el-opacity-transition`　`--el-transition-duration` → `transition`

</details>

<details>
<summary>Element Plus · overlay（5 条）</summary>

- `.dialog-fade-enter-active .el-overlay-dialog`　`--el-transition-duration` → `animation`
- `.dialog-fade-leave-active .el-overlay-dialog`　`--el-transition-duration` → `animation`
- `.fade-in-linear-enter-active .el-overlay-message-box`　`--el-transition-duration` → `animation`
- `.fade-in-linear-leave-active .el-overlay-message-box`　`--el-transition-duration` → `animation`
- `.el-overlay`　`--el-overlay-color-lighter` → `background-color`

</details>

<details>
<summary>Element Plus · page（2 条）</summary>

- `.el-page-header.is-contentful .el-page-header__main`　`--el-border-color-light` → `border-top`
- `.el-page-header__content`　`--el-text-color-primary` → `color`

</details>

<details>
<summary>Element Plus · pager（6 条）</summary>

- `.el-pager li`　`--el-pagination-font-size` → `font-size`，`--el-pagination-button-width` → `min-width`，`--el-pagination-button-height` → `height、line-height`，`--el-pagination-button-color` → `color`，`--el-pagination-bg-color` → `background`，`--el-pagination-border-radius` → `border-radius`
- `.el-pager li:hover`　`--el-pagination-hover-color` → `color`
- `.el-pager li.is-active`　`--el-pagination-hover-color` → `color`
- `.el-pager li.is-active.is-disabled`　`--el-text-color-secondary` → `color`
- `.el-pager li:disabled,.el-pager li.is-disabled`　`--el-pagination-button-disabled-color` → `color`，`--el-pagination-button-disabled-bg-color` → `background-color`
- `.el-pager li:focus-visible`　`--el-pagination-hover-color` → `outline`

</details>

<details>
<summary>Element Plus · pagination（21 条）</summary>

- `.el-pagination`　`--el-fill-color-blank` → `--el-pagination-bg-color、--el-pagination-button-disabled-bg-color`，`--el-text-color-primary` → `--el-pagination-text-color、--el-pagination-button-color`，`--el-text-color-placeholder` → `--el-pagination-button-disabled-color`，`--el-fill-color` → `--el-pagination-button-bg-color`，`--el-color-primary` → `--el-pagination-hover-color`，`--el-pagination-text-color` → `color`，`--el-pagination-font-size` → `font-size`
- `.el-pagination .btn-prev,.el-pagination .btn-next`　`--el-pagination-font-size` → `font-size`，`--el-pagination-button-width` → `min-width`，`--el-pagination-button-height` → `height、line-height`，`--el-pagination-button-color` → `color`，`--el-pagination-bg-color` → `background`，`--el-pagination-border-radius` → `border-radius`
- `.el-pagination .btn-prev:hover,.el-pagination .btn-next:hover`　`--el-pagination-hover-color` → `color`
- `.el-pagination .btn-prev.is-active,.el-pagination .btn-next.is-active`　`--el-pagination-hover-color` → `color`
- `.el-pagination .btn-prev.is-active.is-disabled,.el-pagination .btn-next.is-active.is-disabled`　`--el-text-color-secondary` → `color`
- `.el-pagination .btn-prev:disabled,.el-pagination .btn-prev.is-disabled,.el-pagination .btn-next:disabled,.el-pagination .btn-next.is-disabled`　`--el-pagination-button-disabled-color` → `color`，`--el-pagination-button-disabled-bg-color` → `background-color`
- `.el-pagination .btn-prev:focus-visible`　`--el-pagination-hover-color` → `outline`
- `.el-pagination .btn-next:focus-visible`　`--el-pagination-hover-color` → `outline`
- `.el-pagination .btn-prev`　`--el-pagination-item-gap` → `margin-left`
- `.el-pagination__sizes,.el-pagination__total`　`--el-pagination-item-gap` → `margin-left`，`--el-text-color-regular` → `color`
- `.el-pagination__total[disabled=true]`　`--el-text-color-placeholder` → `color`
- `.el-pagination__jump`　`--el-pagination-item-gap` → `margin-left`，`--el-text-color-regular` → `color`
- `.el-pagination__jump[disabled=true]`　`--el-text-color-placeholder` → `color`
- `.el-pagination.is-background .btn-prev,.el-pagination.is-background .btn-next,.el-pagination.is-background .el-pager li`　`--el-pagination-button-bg-color` → `background-color`
- `.el-pagination.is-background .btn-prev.is-active,.el-pagination.is-background .btn-next.is-active,.el-pagination.is-background .el-pager li.is-active`　`--el-color-primary` → `background-color`，`--el-color-white` → `color`
- `.el-pagination.is-background .btn-prev:disabled,.el-pagination.is-background .btn-prev.is-disabled,.el-pagination.is-background .btn-next:disabled,.el-pagination.is-background .btn-next.is-disabled,.el-pagination.is-background .el-pager li:disabled,.el-pagination.is-background .el-pager li.is-disabled`　`--el-text-color-placeholder` → `color`，`--el-disabled-bg-color` → `background-color`
- `.el-pagination.is-background .btn-prev:disabled.is-active,.el-pagination.is-background .btn-prev.is-disabled.is-active,.el-pagination.is-background .btn-next:disabled.is-active,.el-pagination.is-background .btn-next.is-disabled.is-active,.el-pagination.is-background .el-pager li:disabled.is-active,.el-pagination.is-background .el-pager li.is-disabled.is-active`　`--el-text-color-secondary` → `color`，`--el-fill-color-dark` → `background-color`
- `.el-pagination.is-background .btn-prev`　`--el-pagination-item-gap` → `margin-left`
- `.el-pagination--small .btn-prev,.el-pagination--small .btn-next,.el-pagination--small .el-pager li`　`--el-pagination-button-height-small` → `height、line-height`，`--el-pagination-font-size-small` → `font-size`，`--el-pagination-button-width-small` → `min-width`
- `.el-pagination--small span:not([class*=suffix]),.el-pagination--small button`　`--el-pagination-font-size-small` → `font-size`
- `.el-pagination--large .btn-prev,.el-pagination--large .btn-next,.el-pagination--large .el-pager li`　`--el-pagination-button-height-large` → `height、line-height`，`--el-pagination-button-width-large` → `min-width`

</details>

<details>
<summary>Element Plus · picker（22 条）</summary>

- `.el-picker__popper`　`--el-disabled-border-color` → `--el-datepicker-border-color`
- `.el-picker__popper.el-popper`　`--el-bg-color-overlay` → `background`，`--el-datepicker-border-color` → `border`，`--el-box-shadow-light` → `box-shadow`
- `.el-picker__popper.el-popper .el-popper__arrow:before`　`--el-datepicker-border-color` → `border`
- `.el-picker-panel`　`--el-text-color-regular` → `color`，`--el-datepicker-bg-color` → `background`，`--el-popper-border-radius + --el-border-radius-base` → `border-radius`
- `.el-picker-panel .el-time-panel`　`--el-datepicker-border-color` → `border`，`--el-datepicker-bg-color` → `background-color`，`--el-box-shadow-light` → `box-shadow`
- `.el-picker-panel__footer`　`--el-datepicker-inner-border-color` → `border-top`，`--el-datepicker-bg-color` → `background-color`
- `.el-picker-panel__shortcut`　`--el-datepicker-text-color` → `color`
- `.el-picker-panel__shortcut:hover`　`--el-datepicker-hover-text-color` → `color`
- `.el-picker-panel__shortcut.active`　`--el-datepicker-active-color` → `color`
- `.el-picker-panel__btn`　`--el-fill-color-darker` → `border`，`--el-text-color-primary` → `color`
- `.el-picker-panel__btn[disabled]`　`--el-text-color-disabled` → `color`
- `.el-picker-panel__icon-btn`　`--el-datepicker-icon-color` → `color`
- `.el-picker-panel__icon-btn:hover`　`--el-datepicker-hover-text-color` → `color`
- `.el-picker-panel__icon-btn:focus-visible`　`--el-datepicker-hover-text-color` → `color`
- `.el-picker-panel__icon-btn.is-disabled`　`--el-text-color-disabled` → `color`
- `.el-picker-panel.is-disabled .el-picker-panel__prev-btn`　`--el-text-color-disabled` → `color`
- `.el-picker-panel.is-disabled .el-picker-panel__next-btn`　`--el-text-color-disabled` → `color`
- `.el-picker-panel.is-disabled .el-picker-panel__icon-btn`　`--el-text-color-disabled` → `color`
- `.el-picker-panel.is-disabled .el-picker-panel__shortcut`　`--el-text-color-disabled` → `color`
- `.el-picker-panel [slot=sidebar],.el-picker-panel__sidebar`　`--el-datepicker-inner-border-color` → `border-right`
- `.el-picker-panel.is-border`　`--el-border-color-lighter` → `border`
- `.el-picker-panel.is-border.el-picker-panel [slot=sidebar],.el-picker-panel.is-border.el-picker-panel__sidebar`　`--el-datepicker-inner-border-color` → `border-right`

</details>

<details>
<summary>Element Plus · popover（5 条）</summary>

- `.el-popover`　`--el-bg-color-overlay` → `--el-popover-bg-color`，`--el-font-size-base` → `--el-popover-font-size`，`--el-border-color-lighter` → `--el-popover-border-color`，`--el-text-color-primary` → `--el-popover-title-text-color`
- `.el-popover.el-popper`　`--el-popover-bg-color` → `background`，`--el-popover-border-radius` → `border-radius`，`--el-popover-border-color` → `border`，`--el-popover-padding` → `padding`，`--el-index-popper` → `z-index`，`--el-text-color-regular` → `color`，`--el-popover-font-size` → `font-size`，`--el-box-shadow-light` → `box-shadow`
- `.el-popover.el-popper--plain`　`--el-popover-padding-large` → `padding`
- `.el-popover__title`　`--el-popover-title-text-color` → `color`，`--el-popover-title-font-size` → `font-size`
- `.el-popover.el-popper.is-dark`　`--el-text-color-primary` → `--el-popover-bg-color、--el-popover-border-color`，`--el-bg-color` → `--el-popover-title-text-color、color`

</details>

<details>
<summary>Element Plus · popper（6 条）</summary>

- `.el-popper`　`--el-popover-border-radius` → `--el-popper-border-radius`，`--el-bg-color-overlay` → `--el-popper-bg-color-light`，`--el-text-color-primary` → `--el-popper-bg-color-dark`，`--el-popper-border-radius` → `border-radius`
- `.el-popper.is-dark`　`--el-popper-bg-color-dark` → `--el-fill-color-blank、background`，`--el-bg-color` → `color`，`--el-text-color-primary` → `border`
- `.el-popper.is-dark>.el-popper__arrow:before`　`--el-text-color-primary` → `border`，`--el-popper-bg-color-dark` → `background`
- `.el-popper.is-light`　`--el-popper-bg-color-light` → `--el-fill-color-blank、background`，`--el-border-color-light` → `border`
- `.el-popper.is-light>.el-popper__arrow:before`　`--el-border-color-light` → `border`，`--el-popper-bg-color-light` → `background`
- `.el-popper__arrow:before`　`--el-text-color-primary` → `background`

</details>

<details>
<summary>Element Plus · progress（9 条）</summary>

- `.el-progress__text`　`--el-text-color-regular` → `color`
- `.el-progress.is-success .el-progress-bar__inner`　`--el-color-success` → `background-color`
- `.el-progress.is-success .el-progress__text`　`--el-color-success` → `color`
- `.el-progress.is-warning .el-progress-bar__inner`　`--el-color-warning` → `background-color`
- `.el-progress.is-warning .el-progress__text`　`--el-color-warning` → `color`
- `.el-progress.is-exception .el-progress-bar__inner`　`--el-color-danger` → `background-color`
- `.el-progress.is-exception .el-progress__text`　`--el-color-danger` → `color`
- `.el-progress-bar__outer`　`--el-border-color-lighter` → `background-color`
- `.el-progress-bar__inner`　`--el-color-primary` → `background-color`

</details>

<details>
<summary>Element Plus · quarter（10 条）</summary>

- `.el-quarter-table td.today .el-date-table-cell__text`　`--el-color-primary` → `color`
- `.el-quarter-table td.disabled .el-date-table-cell__text`　`--el-fill-color-light` → `background-color`，`--el-text-color-placeholder` → `color`
- `.el-quarter-table td.disabled .el-date-table-cell__text:hover`　`--el-text-color-placeholder` → `color`
- `.el-quarter-table td .el-date-table-cell__text`　`--el-datepicker-text-color` → `color`
- `.el-quarter-table td .el-date-table-cell__text:hover`　`--el-datepicker-hover-text-color` → `color`
- `.el-quarter-table td.in-range .el-date-table-cell`　`--el-datepicker-inrange-bg-color` → `background-color`
- `.el-quarter-table td.in-range .el-date-table-cell:hover`　`--el-datepicker-inrange-hover-bg-color` → `background-color`
- `.el-quarter-table td.start-date .el-date-table-cell__text,.el-quarter-table td.end-date .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-quarter-table td.current:not(.disabled) .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-quarter-table td:focus-visible .el-date-table-cell__text`　`--el-datepicker-active-color` → `outline`

</details>

<details>
<summary>Element Plus · radio（33 条）</summary>

- `.el-radio-button`　`--el-color-primary` → `--el-radio-button-checked-bg-color、--el-radio-button-checked-border-color`，`--el-color-white` → `--el-radio-button-checked-text-color`，`--el-border-color-extra-light` → `--el-radio-button-disabled-checked-fill`
- `.el-radio-button__inner`　`--el-button-bg-color + --el-fill-color-blank` → `background`，`--el-border` → `outline`，`--el-button-font-weight + --el-font-weight-primary` → `font-weight`，`--el-button-text-color + --el-text-color-regular` → `color`，`--el-transition-all` → `transition`，`--el-font-size-base` → `font-size`
- `.el-radio-button__inner:hover`　`--el-color-primary` → `color`
- `.el-radio-button:first-child .el-radio-button__inner`　`--el-border-radius-base` → `border-radius`
- `.el-radio-button.is-active .el-radio-button__original-radio:not(:disabled)+.el-radio-button__inner`　`--el-radio-button-checked-text-color + --el-color-white` → `color`，`--el-radio-button-checked-bg-color + --el-color-primary` → `background-color`，`--el-radio-button-checked-border-color + --el-color-primary` → `border-color、box-shadow`
- `.el-radio-button__original-radio:focus-visible+.el-radio-button__inner`　`--el-border` → `border-left`，`--el-radio-button-checked-border-color + --el-color-primary` → `border-left-color`，`--el-radio-button-checked-border-color` → `outline`，`--el-border-radius-base` → `border-radius`
- `.el-radio-button__original-radio:disabled+.el-radio-button__inner`　`--el-disabled-text-color` → `color`，`--el-button-disabled-bg-color + --el-fill-color-blank` → `background-color`，`--el-button-disabled-border-color + --el-border-color-light` → `border-color`
- `.el-radio-button__original-radio:disabled:checked+.el-radio-button__inner`　`--el-radio-button-disabled-checked-fill` → `background-color`
- `.el-radio-button:last-child .el-radio-button__inner`　`--el-border-radius-base` → `border-radius`
- `.el-radio-button:first-child:last-child .el-radio-button__inner`　`--el-border-radius-base` → `border-radius`
- `.el-radio-button--large .el-radio-button__inner`　`--el-font-size-base` → `font-size`
- `.el-radio`　`--el-font-size-base` → `--el-radio-font-size、font-size`，`--el-text-color-regular` → `--el-radio-text-color`，`--el-font-weight-primary` → `--el-radio-font-weight`，`--el-border-radius-circle` → `--el-radio-input-border-radius`，`--el-fill-color-blank` → `--el-radio-input-bg-color`，`--el-border` → `--el-radio-input-border`，`--el-border-color` → `--el-radio-input-border-color`，`--el-color-primary` → `--el-radio-input-border-color-hover`，`--el-radio-text-color` → `color`，`--el-radio-font-weight` → `font-weight`
- `.el-radio.is-bordered`　`--el-border-radius-base` → `border-radius`，`--el-border` → `border`
- `.el-radio.is-bordered.is-checked`　`--el-color-primary` → `border-color`
- `.el-radio.is-bordered.is-disabled`　`--el-border-color-lighter` → `border-color`
- `.el-radio.is-bordered.el-radio--large`　`--el-border-radius-base` → `border-radius`
- `.el-radio.is-bordered.el-radio--large .el-radio__label`　`--el-font-size-base` → `font-size`
- `.el-radio.is-bordered.el-radio--small`　`--el-border-radius-base` → `border-radius`
- `.el-radio__input.is-disabled .el-radio__inner`　`--el-disabled-bg-color` → `background-color`，`--el-disabled-border-color` → `border-color`
- `.el-radio__input.is-disabled .el-radio__inner:after`　`--el-disabled-bg-color` → `background-color`
- `.el-radio__input.is-disabled.is-checked .el-radio__inner`　`--el-disabled-bg-color` → `background-color`，`--el-disabled-border-color` → `border-color`
- `.el-radio__input.is-disabled.is-checked .el-radio__inner:after`　`--el-text-color-placeholder` → `background-color`
- `.el-radio__input.is-disabled+span.el-radio__label`　`--el-text-color-placeholder` → `color`
- `.el-radio__input.is-checked .el-radio__inner`　`--el-color-primary` → `border-color、background`
- `.el-radio__input.is-checked .el-radio__inner:after`　`--el-color-white` → `background-color`
- `.el-radio__input.is-checked+.el-radio__label`　`--el-color-primary` → `color`
- `.el-radio__input.is-focus .el-radio__inner`　`--el-radio-input-border-color-hover` → `border-color`
- `.el-radio__inner`　`--el-radio-input-border` → `border`，`--el-radio-input-border-radius` → `border-radius`，`--el-radio-input-width` → `width`，`--el-radio-input-height` → `height`，`--el-radio-input-bg-color` → `background-color`
- `.el-radio__inner:hover`　`--el-radio-input-border-color-hover` → `border-color`
- `.el-radio__inner:after`　`--el-radio-input-border-radius` → `border-radius`
- `.el-radio__original:focus-visible+.el-radio__inner`　`--el-radio-input-border-color-hover` → `outline`，`--el-radio-input-border-radius` → `border-radius`
- `.el-radio:focus:not(:focus-visible):not(.is-focus):not(:active):not(.is-disabled) .el-radio__inner`　`--el-radio-input-border-color-hover` → `box-shadow`
- `.el-radio__label`　`--el-radio-font-size` → `font-size`

</details>

<details>
<summary>Element Plus · range（10 条）</summary>

- `.el-range-editor.is-active,.el-range-editor.is-active:hover`　`--el-input-focus-border-color` → `box-shadow`
- `.el-range-editor--large`　`--el-component-size-large` → `line-height`
- `.el-range-editor--large.el-input__wrapper`　`--el-component-size-large` → `height`
- `.el-range-editor--small`　`--el-component-size-small` → `line-height`
- `.el-range-editor--small.el-input__wrapper`　`--el-component-size-small` → `height`
- `.el-range-editor.is-disabled`　`--el-disabled-bg-color` → `background-color`，`--el-disabled-border-color` → `border-color`，`--el-disabled-text-color` → `color`
- `.el-range-editor.is-disabled:hover,.el-range-editor.is-disabled:focus`　`--el-disabled-border-color` → `border-color`
- `.el-range-editor.is-disabled input`　`--el-disabled-bg-color` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-range-editor.is-disabled input::placeholder`　`--el-text-color-placeholder` → `color`
- `.el-range-editor.is-disabled .el-range-separator`　`--el-disabled-text-color` → `color`

</details>

<details>
<summary>Element Plus · rate（8 条）</summary>

- `.el-rate`　`--el-font-size-base` → `--el-rate-font-size`，`--el-border-color-darker` → `--el-rate-void-color`，`--el-fill-color` → `--el-rate-disabled-void-color`，`--el-text-color-primary` → `--el-rate-text-color`，`--el-color-primary-light-5` → `--el-rate-outline-color`
- `.el-rate:focus-visible .el-rate__item .el-rate__icon.is-focus-visible`　`--el-rate-outline-color` → `outline`
- `.el-rate__item`　`--el-rate-void-color` → `color`
- `.el-rate .el-rate__icon`　`--el-rate-icon-size` → `font-size`，`--el-rate-icon-margin` → `margin-right`，`--el-transition-duration` → `transition`
- `.el-rate .el-rate__icon.is-active`　`--el-rate-fill-color` → `color`
- `.el-rate__decimal`　`--el-rate-fill-color` → `color`
- `.el-rate__text`　`--el-rate-font-size` → `font-size`，`--el-rate-text-color` → `color`
- `.el-rate.is-disabled .el-rate__item`　`--el-rate-disabled-void-color` → `color`

</details>

<details>
<summary>Element Plus · result（13 条）</summary>

- `.el-result`　`--el-result-padding` → `padding`
- `.el-result__icon svg`　`--el-result-icon-font-size` → `width、height`
- `.el-result__title`　`--el-result-title-margin-top` → `margin-top`
- `.el-result__title p`　`--el-result-title-font-size` → `font-size`，`--el-text-color-primary` → `color`
- `.el-result__subtitle`　`--el-result-subtitle-margin-top` → `margin-top`
- `.el-result__subtitle p`　`--el-font-size-base` → `font-size`，`--el-text-color-regular` → `color`
- `.el-result__extra`　`--el-result-extra-margin-top` → `margin-top`
- `.el-result .icon-primary`　`--el-color-primary` → `--el-result-color`，`--el-result-color` → `color`
- `.el-result .icon-success`　`--el-color-success` → `--el-result-color`，`--el-result-color` → `color`
- `.el-result .icon-warning`　`--el-color-warning` → `--el-result-color`，`--el-result-color` → `color`
- `.el-result .icon-danger`　`--el-color-danger` → `--el-result-color`，`--el-result-color` → `color`
- `.el-result .icon-error`　`--el-color-error` → `--el-result-color`，`--el-result-color` → `color`
- `.el-result .icon-info`　`--el-color-info` → `--el-result-color`，`--el-result-color` → `color`

</details>

<details>
<summary>Element Plus · scrollbar（3 条）</summary>

- `.el-scrollbar`　`--el-text-color-secondary` → `--el-scrollbar-bg-color、--el-scrollbar-hover-bg-color`
- `.el-scrollbar__thumb`　`--el-scrollbar-bg-color + --el-text-color-secondary` → `background-color`，`--el-transition-duration` → `transition`，`--el-scrollbar-opacity` → `opacity`
- `.el-scrollbar__thumb:hover`　`--el-scrollbar-hover-bg-color + --el-text-color-secondary` → `background-color`，`--el-scrollbar-hover-opacity` → `opacity`

</details>

<details>
<summary>Element Plus · segmented（15 条）</summary>

- `.el-segmented`　`--el-text-color-regular` → `--el-segmented-color`，`--el-fill-color-light` → `--el-segmented-bg-color`，`--el-color-white` → `--el-segmented-item-selected-color`，`--el-color-primary` → `--el-segmented-item-selected-bg-color`，`--el-color-primary-light-5` → `--el-segmented-item-selected-disabled-bg-color`，`--el-text-color-primary` → `--el-segmented-item-hover-color`，`--el-fill-color-dark` → `--el-segmented-item-hover-bg-color`，`--el-fill-color-darker` → `--el-segmented-item-active-bg-color`，`--el-text-color-placeholder` → `--el-segmented-item-disabled-color`，`--el-segmented-bg-color` → `background`，`--el-segmented-padding` → `padding`，`--el-border-radius-base` → `border-radius`，`--el-segmented-color` → `color`
- `.el-segmented__item-selected`　`--el-segmented-item-selected-bg-color` → `background`，`--el-border-radius-base` → `border-radius`
- `.el-segmented__item-selected.is-disabled`　`--el-segmented-item-selected-disabled-bg-color` → `background`
- `.el-segmented__item-selected.is-focus-visible:before`　`--el-segmented-item-selected-bg-color` → `outline`
- `.el-segmented__item`　`--el-border-radius-base` → `border-radius`
- `.el-segmented__item:not(.is-disabled):not(.is-selected):hover`　`--el-segmented-item-hover-color` → `color`，`--el-segmented-item-hover-bg-color` → `background`
- `.el-segmented__item:not(.is-disabled):not(.is-selected):active`　`--el-segmented-item-active-bg-color` → `background`
- `.el-segmented__item.is-selected,.el-segmented__item.is-selected.is-disabled`　`--el-segmented-item-selected-color` → `color`
- `.el-segmented__item.is-disabled`　`--el-segmented-item-disabled-color` → `color`
- `.el-segmented--large`　`--el-border-radius-base` → `border-radius`
- `.el-segmented--large .el-segmented__item-selected`　`--el-border-radius-base` → `border-radius`
- `.el-segmented--large .el-segmented__item`　`--el-border-radius-base` → `border-radius`
- `.el-segmented--small`　`--el-border-radius-base` → `border-radius`
- `.el-segmented--small .el-segmented__item-selected`　`--el-border-radius-base` → `border-radius`
- `.el-segmented--small .el-segmented__item`　`--el-border-radius-base` → `border-radius`

</details>

<details>
<summary>Element Plus · select（28 条）</summary>

- `.el-select-dropdown`　`--el-index-top` → `z-index`，`--el-border-radius-base` → `border-radius`
- `.el-select-dropdown__loading,.el-select-dropdown__empty`　`--el-text-color-secondary` → `color`，`--el-select-font-size` → `font-size`
- `.el-select-dropdown__header`　`--el-border-color-light` → `border-bottom`
- `.el-select-dropdown__footer`　`--el-border-color-light` → `border-top`
- `.el-select-dropdown__item`　`--el-font-size-base` → `font-size`，`--el-text-color-regular` → `color`
- `.el-select-dropdown__item.is-hovering`　`--el-fill-color-light` → `background-color`
- `.el-select-dropdown__item.is-selected`　`--el-color-primary` → `color`
- `.el-select-dropdown__item.is-disabled`　`--el-text-color-placeholder` → `color`
- `.el-select-dropdown.is-multiple .el-select-dropdown__item.is-selected:after`　`--el-color-primary` → `background-color`
- `.el-select-dropdown.is-multiple .el-select-dropdown__item.is-disabled:after`　`--el-text-color-placeholder` → `background-color`
- `.el-select-group__title`　`--el-color-info` → `color`
- `.el-select`　`--el-border-color-hover` → `--el-select-border-color-hover`，`--el-disabled-text-color` → `--el-select-disabled-color`，`--el-disabled-border-color` → `--el-select-disabled-border`，`--el-font-size-base` → `--el-select-font-size`，`--el-text-color-secondary` → `--el-select-close-hover-color`，`--el-text-color-placeholder` → `--el-select-input-color`，`--el-text-color-regular` → `--el-select-multiple-input-color`，`--el-color-primary` → `--el-select-input-focus-border-color`，`--el-select-width` → `width`
- `.el-select__wrapper`　`--el-border-radius-base` → `border-radius`，`--el-fill-color-blank` → `background-color`，`--el-transition-box-shadow` → `transition`，`--el-border-color` → `box-shadow`
- `.el-select__wrapper.is-focused`　`--el-color-primary` → `box-shadow`
- `.el-select__wrapper.is-hovering:not(.is-focused)`　`--el-border-color-hover` → `box-shadow`
- `.el-select__wrapper.is-disabled`　`--el-fill-color-light` → `background-color`，`--el-text-color-placeholder` → `color`，`--el-select-disabled-border` → `box-shadow`
- `.el-select__wrapper.is-disabled:hover`　`--el-select-disabled-border` → `box-shadow`
- `.el-select__wrapper.is-disabled.is-focus`　`--el-input-focus-border-color` → `box-shadow`
- `.el-select__wrapper.is-disabled .el-select__selected-item`　`--el-select-disabled-color` → `color`
- `.el-select__prefix,.el-select__suffix`　`--el-input-icon-color + --el-text-color-placeholder` → `color`
- `.el-select__caret`　`--el-select-input-color` → `color`，`--el-select-input-font-size` → `font-size`，`--el-transition-duration` → `transition`
- `.el-select__clear:hover`　`--el-select-close-hover-color` → `color`
- `.el-select__selection .el-tag.el-tag--plain`　`--el-tag-border-color` → `border-color`
- `.el-select__placeholder`　`--el-input-text-color + --el-text-color-regular` → `color`
- `.el-select__placeholder.is-transparent`　`--el-text-color-placeholder` → `color`
- `.el-select__popper.el-popper`　`--el-bg-color-overlay` → `background`，`--el-border-color-light` → `border`，`--el-box-shadow-light` → `box-shadow`
- `.el-select__popper.el-popper .el-popper__arrow:before`　`--el-border-color-light` → `border`
- `.el-select__input`　`--el-select-multiple-input-color` → `color`

</details>

<details>
<summary>Element Plus · skeleton（12 条）</summary>

- `.el-skeleton`　`--el-avatar-size` → `--el-skeleton-circle-size`
- `.el-skeleton__item`　`--el-skeleton-color` → `background`，`--el-border-radius-base` → `border-radius`
- `.el-skeleton__circle`　`--el-skeleton-circle-size` → `width、height、line-height`
- `.el-skeleton__text`　`--el-font-size-small` → `height`
- `.el-skeleton__caption`　`--el-font-size-extra-small` → `height`
- `.el-skeleton__h1`　`--el-font-size-extra-large` → `height`
- `.el-skeleton__h3`　`--el-font-size-large` → `height`
- `.el-skeleton__h5`　`--el-font-size-medium` → `height`
- `.el-skeleton__image svg`　`--el-svg-monochrome-grey` → `color`
- `.el-skeleton`　`--el-fill-color` → `--el-skeleton-color`，`--el-fill-color-darker` → `--el-skeleton-to-color`
- `.el-skeleton__first-line,.el-skeleton__paragraph`　`--el-skeleton-color` → `background`
- `.el-skeleton.is-animated .el-skeleton__item`　`--el-skeleton-color + --el-skeleton-to-color` → `background`

</details>

<details>
<summary>Element Plus · slider（12 条）</summary>

- `.el-slider`　`--el-color-primary` → `--el-slider-main-bg-color`，`--el-border-color-light` → `--el-slider-runway-bg-color`，`--el-color-white` → `--el-slider-stop-bg-color`，`--el-text-color-placeholder` → `--el-slider-disabled-color`
- `.el-slider__runway`　`--el-slider-height` → `height`，`--el-slider-runway-bg-color` → `background-color`，`--el-slider-border-radius` → `border-radius`
- `.el-slider__runway.is-disabled .el-slider__bar`　`--el-slider-disabled-color` → `background-color`
- `.el-slider__runway.is-disabled .el-slider__button`　`--el-slider-disabled-color` → `border-color`
- `.el-slider__bar`　`--el-slider-height` → `height`，`--el-slider-main-bg-color` → `background-color`，`--el-slider-border-radius` → `border-top-left-radius、border-bottom-left-radius`
- `.el-slider__button-wrapper`　`--el-slider-button-wrapper-size` → `height、width`，`--el-slider-button-wrapper-offset` → `top`
- `.el-slider__button`　`--el-slider-button-size` → `width、height`，`--el-slider-main-bg-color` → `border`，`--el-color-white` → `background-color`，`--el-transition-duration-fast` → `transition`
- `.el-slider__stop`　`--el-slider-height` → `height、width`，`--el-border-radius-circle` → `border-radius`，`--el-slider-stop-bg-color` → `background-color`
- `.el-slider__marks-text`　`--el-color-info` → `color`
- `.el-slider.is-vertical .el-slider__runway`　`--el-slider-height` → `width`
- `.el-slider.is-vertical .el-slider__bar`　`--el-slider-height` → `width`
- `.el-slider.is-vertical .el-slider__button-wrapper`　`--el-slider-button-wrapper-offset` → `left`

</details>

<details>
<summary>Element Plus · spinner（1 条）</summary>

- `.el-spinner-inner .path`　`--el-border-color-lighter` → `stroke`

</details>

<details>
<summary>Element Plus · splitter（7 条）</summary>

- `.el-splitter-bar__dragger:before,.el-splitter-bar__dragger:after`　`--el-border-color-light` → `background-color`
- `.el-splitter-bar__dragger:hover:not(.is-disabled):before`　`--el-color-primary-light-5` → `background-color`
- `.el-splitter-bar__dragger-active:before,.el-splitter-bar__dragger-active:after`　`--el-color-primary-light-3` → `background-color`
- `.el-splitter-bar__dragger-active.el-splitter-bar__dragger-horizontal:after`　`--el-splitter-bar-offset` → `transform`
- `.el-splitter-bar__dragger-active.el-splitter-bar__dragger-vertical:after`　`--el-splitter-bar-offset` → `transform`
- `.el-splitter-bar__collapse-icon`　`--el-border-color-light` → `background`
- `.el-splitter-bar__collapse-icon:hover`　`--el-color-primary-light-5` → `background-color`

</details>

<details>
<summary>Element Plus · statistic（3 条）</summary>

- `.el-statistic`　`--el-font-size-extra-small` → `--el-statistic-title-font-size`，`--el-text-color-regular` → `--el-statistic-title-color`，`--el-font-size-extra-large` → `--el-statistic-content-font-size`，`--el-text-color-primary` → `--el-statistic-content-color`
- `.el-statistic__head`　`--el-statistic-title-font-weight` → `font-weight`，`--el-statistic-title-font-size` → `font-size`，`--el-statistic-title-color` → `color`
- `.el-statistic__content`　`--el-statistic-content-font-weight` → `font-weight`，`--el-statistic-content-font-size` → `font-size`，`--el-statistic-content-color` → `color`

</details>

<details>
<summary>Element Plus · step（18 条）</summary>

- `.el-step__head.is-process`　`--el-text-color-primary` → `color、border-color`
- `.el-step__head.is-wait`　`--el-text-color-placeholder` → `color、border-color`
- `.el-step__head.is-success`　`--el-color-success` → `color、border-color`
- `.el-step__head.is-error`　`--el-color-danger` → `color、border-color`
- `.el-step__head.is-finish`　`--el-color-primary` → `color、border-color`
- `.el-step__icon`　`--el-bg-color` → `background`
- `.el-step__line`　`--el-text-color-placeholder` → `background-color`
- `.el-step__title.is-process`　`--el-text-color-primary` → `color`
- `.el-step__title.is-wait`　`--el-text-color-placeholder` → `color`
- `.el-step__title.is-success`　`--el-color-success` → `color`
- `.el-step__title.is-error`　`--el-color-danger` → `color`
- `.el-step__title.is-finish`　`--el-color-primary` → `color`
- `.el-step__description.is-process`　`--el-text-color-primary` → `color`
- `.el-step__description.is-wait`　`--el-text-color-placeholder` → `color`
- `.el-step__description.is-success`　`--el-color-success` → `color`
- `.el-step__description.is-error`　`--el-color-danger` → `color`
- `.el-step__description.is-finish`　`--el-color-primary` → `color`
- `.el-step.is-simple .el-step__arrow:before,.el-step.is-simple .el-step__arrow:after`　`--el-text-color-placeholder` → `background`

</details>

<details>
<summary>Element Plus · steps（1 条）</summary>

- `.el-steps--simple`　`--el-fill-color-light` → `background`

</details>

<details>
<summary>Element Plus · sub（8 条）</summary>

- `.el-sub-menu__title`　`--el-menu-item-height` → `height、line-height`，`--el-menu-item-font-size` → `font-size`，`--el-menu-text-color` → `color`，`--el-menu-base-level-padding` → `padding`，`--el-transition-duration` → `transition`
- `.el-sub-menu__title:hover`　`--el-menu-hover-bg-color` → `background-color`
- `.el-sub-menu .el-menu-item`　`--el-menu-sub-item-height` → `height、line-height`
- `.el-sub-menu.el-sub-menu__hide-arrow .el-sub-menu__title`　`--el-menu-base-level-padding` → `padding-right`
- `.el-sub-menu.is-active .el-sub-menu__title`　`--el-menu-active-color` → `border-bottom-color`
- `.el-sub-menu .el-icon`　`--el-menu-icon-width` → `width`
- `.el-sub-menu .el-sub-menu__icon-arrow`　`--el-menu-base-level-padding` → `right`，`--el-transition-duration` → `transition`
- `.horizontal-collapse-transition .el-sub-menu__title .el-sub-menu__icon-arrow`　`--el-transition-duration-fast` → `transition`

</details>

<details>
<summary>Element Plus · switch（10 条）</summary>

- `.el-switch`　`--el-color-primary` → `--el-switch-on-color`，`--el-border-color` → `--el-switch-off-color`
- `.el-switch__label`　`--el-transition-duration-fast` → `transition`，`--el-text-color-primary` → `color`
- `.el-switch__label.is-active`　`--el-color-primary` → `color`
- `.el-switch__input:focus-visible~.el-switch__core`　`--el-switch-on-color` → `outline`
- `.el-switch__core`　`--el-switch-border-color + --el-switch-off-color` → `border`，`--el-switch-off-color` → `background`，`--el-transition-duration` → `transition`
- `.el-switch__core .el-switch__inner`　`--el-transition-duration` → `transition`
- `.el-switch__core .el-switch__inner-wrapper`　`--el-color-white` → `color`
- `.el-switch__core .el-switch__action`　`--el-border-radius-circle` → `border-radius`，`--el-transition-duration` → `transition`，`--el-color-white` → `background-color`，`--el-switch-off-color` → `color`
- `.el-switch.is-checked .el-switch__core`　`--el-switch-border-color + --el-switch-on-color` → `border-color`，`--el-switch-on-color` → `background-color`
- `.el-switch.is-checked .el-switch__core .el-switch__action`　`--el-switch-on-color` → `color`

</details>

<details>
<summary>Element Plus · table（82 条）</summary>

- `.el-table-filter`　`--el-border-color-lighter` → `border`，`--el-box-shadow-light` → `box-shadow`
- `.el-table-filter__list-item`　`--el-font-size-base` → `font-size`
- `.el-table-filter__list-item:hover,.el-table-filter__list-item:focus`　`--el-color-primary-light-9` → `background-color`，`--el-color-primary` → `color`
- `.el-table-filter__list-item.is-active`　`--el-color-primary` → `background-color`
- `.el-table-filter__bottom`　`--el-border-color-lighter` → `border-top`
- `.el-table-filter__bottom button`　`--el-border-radius-base` → `border-radius`，`--el-transition-duration-fast` → `transition`
- `.el-table-filter__bottom button:focus-visible`　`--el-color-primary` → `outline`
- `.el-table-filter__bottom button`　`--el-text-color-regular` → `color`，`--el-font-size-small` → `font-size`
- `.el-table-filter__bottom button:hover`　`--el-color-primary` → `color`
- `.el-table-filter__bottom button.is-disabled`　`--el-disabled-text-color` → `color`
- `.el-table`　`--el-border-color-lighter` → `--el-table-border-color`，`--el-table-border-color` → `--el-table-border`，`--el-text-color-regular` → `--el-table-text-color`，`--el-text-color-secondary` → `--el-table-header-text-color`，`--el-fill-color-light` → `--el-table-row-hover-bg-color`，`--el-color-primary-light-9` → `--el-table-current-row-bg-color`，`--el-fill-color-blank` → `--el-table-header-bg-color、--el-table-bg-color、--el-table-tr-bg-color、--el-table-expanded-cell-bg-color`，`--el-box-shadow-light` → `--el-table-fixed-box-shadow`，`--el-index-normal` → `--el-table-index`，`--el-table-bg-color` → `background-color`，`--el-font-size-base` → `font-size`，`--el-table-text-color` → `color`
- `.el-table__empty-text`　`--el-text-color-secondary` → `color`
- `.el-table__expand-icon`　`--el-border-radius-base` → `border-radius`，`--el-transition-duration-fast` → `transition`
- `.el-table__expand-icon:focus-visible`　`--el-color-primary` → `outline`
- `.el-table__expand-icon`　`--el-text-color-regular` → `color`
- `.el-table__expand-icon.is-disabled`　`--el-disabled-text-color` → `color`
- `.el-table__expanded-cell`　`--el-table-expanded-cell-bg-color` → `background-color`
- `.el-table thead`　`--el-table-header-text-color` → `color`
- `.el-table thead.is-group th.el-table__cell`　`--el-fill-color-light` → `background`
- `.el-table .el-table__cell`　`--el-table-index` → `z-index`
- `.el-table--large`　`--el-font-size-base` → `font-size`
- `.el-table--default`　`--el-font-size-base` → `font-size`
- `.el-table--small`　`--el-font-size-extra-small` → `font-size`
- `.el-table tr`　`--el-table-tr-bg-color` → `background-color`
- `.el-table th.el-table__cell.is-leaf,.el-table td.el-table__cell`　`--el-table-border` → `border-bottom`
- `.el-table th.el-table__cell`　`--el-table-header-bg-color` → `background-color`
- `.el-table th.el-table__cell>.cell.highlight`　`--el-color-primary` → `color`
- `.el-table--border:after,.el-table--border:before,.el-table--border .el-table__inner-wrapper:after,.el-table__inner-wrapper:before`　`--el-table-border-color` → `background-color`，`--el-table-index` → `z-index`
- `.el-table--border .el-table__inner-wrapper:after`　`--el-table-index` → `z-index`
- `.el-table--border .el-table__cell`　`--el-table-border` → `border-right`
- `.el-table--border th.el-table__cell.gutter:last-of-type`　`--el-table-border` → `border-bottom`
- `.el-table--border th.el-table__cell`　`--el-table-border` → `border-bottom`
- `.el-table__header-wrapper tr td.el-table-fixed-column--left,.el-table__header-wrapper tr td.el-table-fixed-column--right,.el-table__header-wrapper tr th.el-table-fixed-column--left,.el-table__header-wrapper tr th.el-table-fixed-column--right,.el-table__body-wrapper tr td.el-table-fixed-column--left,.el-table__body-wrapper tr td.el-table-fixed-column--right,.el-table__body-wrapper tr th.el-table-fixed-column--left,.el-table__body-wrapper tr th.el-table-fixed-column--right,.el-table__footer-wrapper tr td.el-table-fixed-column--left,.el-table__footer-wrapper tr td.el-table-fixed-column--right,.el-table__footer-wrapper tr th.el-table-fixed-column--left,.el-table__footer-wrapper tr th.el-table-fixed-column--right`　`--el-table-index` → `z-index`
- `.el-table__header-wrapper tr td.el-table__fixed-right-patch,.el-table__header-wrapper tr th.el-table__fixed-right-patch,.el-table__body-wrapper tr td.el-table__fixed-right-patch,.el-table__body-wrapper tr th.el-table__fixed-right-patch,.el-table__footer-wrapper tr td.el-table__fixed-right-patch,.el-table__footer-wrapper tr th.el-table__fixed-right-patch`　`--el-table-index` → `z-index`
- `.el-table__header-wrapper tr th.el-table-fixed-column--left,.el-table__header-wrapper tr th.el-table-fixed-column--right`　`--el-table-header-bg-color` → `background-color`
- `.el-table__header-wrapper tbody td.el-table__cell`　`--el-table-row-hover-bg-color` → `background-color`，`--el-table-text-color` → `color`
- `.el-table__footer-wrapper tfoot td.el-table__cell`　`--el-table-row-hover-bg-color` → `background-color`，`--el-table-text-color` → `color`
- `.el-table.is-scrolling-left .el-table-fixed-column--right.is-first-column:before`　`--el-table-fixed-right-column` → `box-shadow`
- `.el-table.is-scrolling-left.el-table--border .el-table-fixed-column--left.is-last-column.el-table__cell`　`--el-table-border` → `border-right`
- `.el-table.is-scrolling-left th.el-table-fixed-column--left`　`--el-table-header-bg-color` → `background-color`
- `.el-table.is-scrolling-right .el-table-fixed-column--left.is-last-column:before`　`--el-table-fixed-left-column` → `box-shadow`
- `.el-table.is-scrolling-right th.el-table-fixed-column--right`　`--el-table-header-bg-color` → `background-color`
- `.el-table.is-scrolling-middle .el-table-fixed-column--right.is-first-column:before`　`--el-table-fixed-right-column` → `box-shadow`
- `.el-table.is-scrolling-middle .el-table-fixed-column--left.is-last-column:before`　`--el-table-fixed-left-column` → `box-shadow`
- `.el-table.is-scrolling-none th.el-table-fixed-column--left,.el-table.is-scrolling-none th.el-table-fixed-column--right`　`--el-table-header-bg-color` → `background-color`
- `.el-table__body-wrapper .el-scrollbar__bar`　`--el-table-index` → `z-index`
- `.el-table .caret-wrapper`　`--el-border-radius-base` → `border-radius`，`--el-transition-duration-fast` → `transition`
- `.el-table .caret-wrapper:focus-visible`　`--el-color-primary` → `outline`
- `.el-table .sort-caret.ascending`　`--el-text-color-placeholder` → `border-bottom-color`
- `.el-table .sort-caret.descending`　`--el-text-color-placeholder` → `border-top-color`
- `.el-table .ascending .sort-caret.ascending`　`--el-color-primary` → `border-bottom-color`
- `.el-table .descending .sort-caret.descending`　`--el-color-primary` → `border-top-color`
- `.el-table--striped .el-table__body tr.el-table__row--striped td.el-table__cell`　`--el-fill-color-lighter` → `background`
- `.el-table--striped .el-table__body tr.el-table__row--striped.current-row td.el-table__cell`　`--el-table-current-row-bg-color` → `background-color`
- `.el-table__body tr.hover-row>td.el-table__cell,.el-table__body tr.hover-row.current-row>td.el-table__cell,.el-table__body tr.hover-row.el-table__row--striped>td.el-table__cell,.el-table__body tr.hover-row.el-table__row--striped.current-row>td.el-table__cell,.el-table__body tr>td.hover-cell`　`--el-table-row-hover-bg-color` → `background-color`
- `.el-table__body tr.current-row>td.el-table__cell`　`--el-table-current-row-bg-color` → `background-color`
- `.el-table.el-table--scrollable-y .el-table__body-header`　`--el-table-index` → `z-index`
- `.el-table.el-table--scrollable-y .el-table__body-footer`　`--el-table-index` → `z-index`
- `.el-table__column-resize-proxy`　`--el-table-border` → `border-left`，`--el-table-index` → `z-index`
- `.el-table__column-filter-trigger`　`--el-border-radius-base` → `border-radius`，`--el-transition-duration-fast` → `transition`
- `.el-table__column-filter-trigger:focus-visible`　`--el-color-primary` → `outline`
- `.el-table__column-filter-trigger i`　`--el-color-info` → `color`
- `.el-table__border-left-patch`　`--el-table-index` → `z-index`，`--el-table-border-color` → `background-color`
- `.el-table__border-bottom-patch`　`--el-table-index` → `z-index`，`--el-table-border-color` → `background-color`
- `.el-table__border-right-patch`　`--el-table-index` → `z-index`，`--el-table-border-color` → `background-color`
- `.el-table--enable-row-hover .el-table__body tr:hover>td.el-table__cell`　`--el-table-row-hover-bg-color` → `background-color`
- `.el-table .el-table.el-table--border .el-table__cell`　`--el-table-border` → `border-right`
- `.el-table-v2`　`--el-border-color-lighter` → `--el-table-border-color`，`--el-table-border-color` → `--el-table-border`，`--el-text-color-regular` → `--el-table-text-color`，`--el-text-color-secondary` → `--el-table-header-text-color`，`--el-fill-color-light` → `--el-table-row-hover-bg-color`，`--el-color-primary-light-9` → `--el-table-current-row-bg-color`，`--el-fill-color-blank` → `--el-table-header-bg-color、--el-table-bg-color、--el-table-tr-bg-color、--el-table-expanded-cell-bg-color`，`--el-box-shadow-light` → `--el-table-fixed-box-shadow`，`--el-index-normal` → `--el-table-index`，`--el-font-size-base` → `font-size`
- `.el-table-v2__main`　`--el-bg-color` → `background-color`
- `.el-table-v2__left`　`--el-bg-color` → `background-color`
- `.el-table-v2__right`　`--el-bg-color` → `background-color`
- `.el-table-v2__header-row,.el-table-v2__row`　`--el-table-scrollbar-size` → `padding-inline-end`
- `.el-table-v2__header-row`　`--el-table-border` → `border-bottom`
- `.el-table-v2__header-cell`　`--el-table-header-bg-color` → `background-color`，`--el-table-header-text-color` → `color`
- `.el-table-v2__sort-icon`　`--el-border-radius-base` → `border-radius`，`--el-transition-duration-fast` → `transition`
- `.el-table-v2__sort-icon:focus-visible`　`--el-color-primary` → `outline`
- `.el-table-v2__sort-icon`　`--el-transition-duration` → `transition`
- `.el-table-v2__row`　`--el-table-border` → `border-bottom`，`--el-transition-duration` → `transition`
- `.el-table-v2__row.is-hovered,.el-table-v2__row:hover`　`--el-table-row-hover-bg-color` → `background-color`
- `.el-table-v2__expand-icon`　`--el-border-radius-base` → `border-radius`，`--el-transition-duration-fast` → `transition`
- `.el-table-v2__expand-icon:focus-visible`　`--el-color-primary` → `outline`
- `.el-table-v2__expand-icon svg`　`--el-transition-duration` → `transition`

</details>

<details>
<summary>Element Plus · tabs（36 条）</summary>

- `.el-tabs__active-bar`　`--el-color-primary` → `background-color`，`--el-transition-duration + --el-transition-function-ease-in-out-bezier` → `transition`
- `.el-tabs__active-bar.is-hidden~.is-active:after`　`--el-color-primary` → `background-color`
- `.el-tabs__new-tab`　`--el-border-color` → `border`，`--el-text-color-primary` → `color`
- `.el-tabs__new-tab:hover`　`--el-color-primary` → `color`
- `.el-tabs__nav-wrap:after`　`--el-border-color-light` → `background-color`，`--el-index-normal` → `z-index`
- `.el-tabs__nav-next,.el-tabs__nav-prev`　`--el-text-color-secondary` → `color`
- `.el-tabs__nav-next.is-disabled,.el-tabs__nav-prev.is-disabled`　`--el-text-color-disabled` → `color`
- `.el-tabs__nav`　`--el-transition-duration` → `transition`，`--el-index-normal` → `z-index`
- `.el-tabs__item`　`--el-tabs-header-height` → `height`，`--el-font-size-base` → `font-size`，`--el-text-color-primary` → `color`
- `.el-tabs__item:focus-visible`　`--el-color-primary` → `box-shadow`
- `.el-tabs__item .is-icon-close`　`--el-transition-duration + --el-transition-function-ease-in-out-bezier` → `transition`
- `.el-tabs__item .is-icon-close:hover`　`--el-text-color-placeholder` → `background-color`
- `.el-tabs__item.is-active`　`--el-color-primary` → `color`
- `.el-tabs__item:hover`　`--el-color-primary` → `color`
- `.el-tabs__item.is-disabled`　`--el-disabled-text-color` → `color`
- `.el-tabs--card>.el-tabs__header`　`--el-border-color-light` → `border-bottom`，`--el-tabs-header-height` → `height`
- `.el-tabs--card>.el-tabs__header .el-tabs__nav`　`--el-border-color-light` → `border`
- `.el-tabs--card>.el-tabs__header .el-tabs__item`　`--el-border-color-light` → `border-left`，`--el-transition-duration + --el-transition-function-ease-in-out-bezier` → `transition`
- `.el-tabs--card>.el-tabs__header .el-tabs__item.is-active`　`--el-bg-color` → `border-bottom-color`
- `.el-tabs--border-card`　`--el-bg-color-overlay` → `background`，`--el-border-color` → `border`
- `.el-tabs--border-card>.el-tabs__header`　`--el-fill-color-light` → `background-color`，`--el-border-color-light` → `border-bottom`
- `.el-tabs--border-card>.el-tabs__header .el-tabs__item`　`--el-transition-duration + --el-transition-function-ease-in-out-bezier` → `transition`，`--el-text-color-secondary` → `color`
- `.el-tabs--border-card>.el-tabs__header .el-tabs__item.is-active`　`--el-color-primary` → `color`，`--el-bg-color-overlay` → `background-color`，`--el-border-color` → `border-right-color、border-left-color`
- `.el-tabs--border-card>.el-tabs__header .el-tabs__item:not(.is-disabled):hover`　`--el-color-primary` → `color`
- `.el-tabs--border-card>.el-tabs__header .el-tabs__item.is-disabled`　`--el-disabled-text-color` → `color`
- `.el-tabs--bottom.el-tabs--border-card .el-tabs__header.is-bottom`　`--el-border-color` → `border-top`
- `.el-tabs--left.el-tabs--card .el-tabs__item.is-left`　`--el-border-color-light` → `border-right、border-top`
- `.el-tabs--left.el-tabs--card .el-tabs__item.is-left:first-child`　`--el-border-color-light` → `border-right`
- `.el-tabs--left.el-tabs--card .el-tabs__item.is-left.is-active`　`--el-border-color-light` → `border`
- `.el-tabs--left.el-tabs--card .el-tabs__nav`　`--el-border-color-light` → `border-bottom`
- `.el-tabs--left.el-tabs--border-card .el-tabs__header.is-left`　`--el-border-color` → `border-right`
- `.el-tabs--right.el-tabs--card .el-tabs__item.is-right`　`--el-border-color-light` → `border-top`
- `.el-tabs--right.el-tabs--card .el-tabs__item.is-right:first-child`　`--el-border-color-light` → `border-left`
- `.el-tabs--right.el-tabs--card .el-tabs__item.is-right.is-active`　`--el-border-color-light` → `border`
- `.el-tabs--right.el-tabs--card .el-tabs__nav`　`--el-border-color-light` → `border-bottom`
- `.el-tabs--right.el-tabs--border-card .el-tabs__header.is-right`　`--el-border-color` → `border-left`

</details>

<details>
<summary>Element Plus · tag（39 条）</summary>

- `.el-tag`　`--el-tag-bg-color` → `background-color`，`--el-tag-border-color` → `border-color`，`--el-tag-text-color` → `color`，`--el-tag-font-size` → `font-size`，`--el-tag-border-radius` → `border-radius`，`--el-color-primary-light-9` → `--el-tag-bg-color`，`--el-color-primary-light-8` → `--el-tag-border-color`，`--el-color-primary` → `--el-tag-hover-color`
- `.el-tag.el-tag--primary`　`--el-color-primary-light-9` → `--el-tag-bg-color`，`--el-color-primary-light-8` → `--el-tag-border-color`，`--el-color-primary` → `--el-tag-hover-color`
- `.el-tag.el-tag--success`　`--el-color-success-light-9` → `--el-tag-bg-color`，`--el-color-success-light-8` → `--el-tag-border-color`，`--el-color-success` → `--el-tag-hover-color`
- `.el-tag.el-tag--warning`　`--el-color-warning-light-9` → `--el-tag-bg-color`，`--el-color-warning-light-8` → `--el-tag-border-color`，`--el-color-warning` → `--el-tag-hover-color`
- `.el-tag.el-tag--danger`　`--el-color-danger-light-9` → `--el-tag-bg-color`，`--el-color-danger-light-8` → `--el-tag-border-color`，`--el-color-danger` → `--el-tag-hover-color`
- `.el-tag.el-tag--error`　`--el-color-error-light-9` → `--el-tag-bg-color`，`--el-color-error-light-8` → `--el-tag-border-color`，`--el-color-error` → `--el-tag-hover-color`
- `.el-tag.el-tag--info`　`--el-color-info-light-9` → `--el-tag-bg-color`，`--el-color-info-light-8` → `--el-tag-border-color`，`--el-color-info` → `--el-tag-hover-color`
- `.el-tag.is-hit`　`--el-color-primary` → `border-color`
- `.el-tag.is-round`　`--el-tag-border-radius-rounded` → `border-radius`
- `.el-tag .el-tag__close`　`--el-tag-text-color` → `color`
- `.el-tag .el-tag__close:hover`　`--el-color-white` → `color`，`--el-tag-hover-color` → `background-color`
- `.el-tag.el-tag--primary`　`--el-color-primary` → `--el-tag-text-color`
- `.el-tag.el-tag--success`　`--el-color-success` → `--el-tag-text-color`
- `.el-tag.el-tag--warning`　`--el-color-warning` → `--el-tag-text-color`
- `.el-tag.el-tag--danger`　`--el-color-danger` → `--el-tag-text-color`
- `.el-tag.el-tag--error`　`--el-color-error` → `--el-tag-text-color`
- `.el-tag.el-tag--info`　`--el-color-info` → `--el-tag-text-color`
- `.el-tag .el-icon`　`--el-icon-size` → `font-size、height、width`
- `.el-tag .el-tag__close:focus-visible`　`--el-color-primary` → `outline`
- `.el-tag--dark`　`--el-color-white` → `--el-tag-text-color`，`--el-color-primary` → `--el-tag-bg-color、--el-tag-border-color`，`--el-color-primary-light-3` → `--el-tag-hover-color`
- `.el-tag--dark.el-tag--primary`　`--el-color-primary` → `--el-tag-bg-color、--el-tag-border-color`，`--el-color-primary-light-3` → `--el-tag-hover-color`
- `.el-tag--dark.el-tag--success`　`--el-color-success` → `--el-tag-bg-color、--el-tag-border-color`，`--el-color-success-light-3` → `--el-tag-hover-color`
- `.el-tag--dark.el-tag--warning`　`--el-color-warning` → `--el-tag-bg-color、--el-tag-border-color`，`--el-color-warning-light-3` → `--el-tag-hover-color`
- `.el-tag--dark.el-tag--danger`　`--el-color-danger` → `--el-tag-bg-color、--el-tag-border-color`，`--el-color-danger-light-3` → `--el-tag-hover-color`
- `.el-tag--dark.el-tag--error`　`--el-color-error` → `--el-tag-bg-color、--el-tag-border-color`，`--el-color-error-light-3` → `--el-tag-hover-color`
- `.el-tag--dark.el-tag--info`　`--el-color-info` → `--el-tag-bg-color、--el-tag-border-color`，`--el-color-info-light-3` → `--el-tag-hover-color`
- `.el-tag--dark.el-tag--primary,.el-tag--dark.el-tag--success,.el-tag--dark.el-tag--warning,.el-tag--dark.el-tag--danger,.el-tag--dark.el-tag--error,.el-tag--dark.el-tag--info`　`--el-color-white` → `--el-tag-text-color`
- `.el-tag--plain,.el-tag--plain.el-tag--primary`　`--el-fill-color-blank` → `--el-tag-bg-color`，`--el-color-primary-light-5` → `--el-tag-border-color`，`--el-color-primary` → `--el-tag-hover-color`
- `.el-tag--plain.el-tag--success`　`--el-fill-color-blank` → `--el-tag-bg-color`，`--el-color-success-light-5` → `--el-tag-border-color`，`--el-color-success` → `--el-tag-hover-color`
- `.el-tag--plain.el-tag--warning`　`--el-fill-color-blank` → `--el-tag-bg-color`，`--el-color-warning-light-5` → `--el-tag-border-color`，`--el-color-warning` → `--el-tag-hover-color`
- `.el-tag--plain.el-tag--danger`　`--el-fill-color-blank` → `--el-tag-bg-color`，`--el-color-danger-light-5` → `--el-tag-border-color`，`--el-color-danger` → `--el-tag-hover-color`
- `.el-tag--plain.el-tag--error`　`--el-fill-color-blank` → `--el-tag-bg-color`，`--el-color-error-light-5` → `--el-tag-border-color`，`--el-color-error` → `--el-tag-hover-color`
- `.el-tag--plain.el-tag--info`　`--el-fill-color-blank` → `--el-tag-bg-color`，`--el-color-info-light-5` → `--el-tag-border-color`，`--el-color-info` → `--el-tag-hover-color`
- `.el-tag.el-tag--primary.is-hit`　`--el-color-primary` → `border-color`
- `.el-tag.el-tag--success.is-hit`　`--el-color-success` → `border-color`
- `.el-tag.el-tag--warning.is-hit`　`--el-color-warning` → `border-color`
- `.el-tag.el-tag--danger.is-hit`　`--el-color-danger` → `border-color`
- `.el-tag.el-tag--error.is-hit`　`--el-color-error` → `border-color`
- `.el-tag.el-tag--info.is-hit`　`--el-color-info` → `border-color`

</details>

<details>
<summary>Element Plus · text（10 条）</summary>

- `.el-text`　`--el-font-size-base` → `--el-text-font-size`，`--el-text-color-regular` → `--el-text-color`，`--el-text-font-size` → `font-size`，`--el-text-color` → `color`
- `.el-text--large`　`--el-font-size-medium` → `--el-text-font-size`
- `.el-text--default`　`--el-font-size-base` → `--el-text-font-size`
- `.el-text--small`　`--el-font-size-extra-small` → `--el-text-font-size`
- `.el-text.el-text--primary`　`--el-color-primary` → `--el-text-color`
- `.el-text.el-text--success`　`--el-color-success` → `--el-text-color`
- `.el-text.el-text--warning`　`--el-color-warning` → `--el-text-color`
- `.el-text.el-text--danger`　`--el-color-danger` → `--el-text-color`
- `.el-text.el-text--error`　`--el-color-error` → `--el-text-color`
- `.el-text.el-text--info`　`--el-color-info` → `--el-text-color`

</details>

<details>
<summary>Element Plus · textarea（12 条）</summary>

- `.el-textarea`　`--el-text-color-regular` → `--el-input-text-color`，`--el-border` → `--el-input-border`，`--el-border-color-hover` → `--el-input-hover-border、--el-input-hover-border-color`，`--el-color-primary` → `--el-input-focus-border、--el-input-focus-border-color`，`--el-border-color` → `--el-input-border-color`，`--el-border-radius-base` → `--el-input-border-radius`，`--el-fill-color-blank` → `--el-input-bg-color`，`--el-text-color-placeholder` → `--el-input-icon-color、--el-input-placeholder-color`，`--el-text-color-secondary` → `--el-input-clear-hover-color`，`--el-font-size-base` → `font-size`
- `.el-textarea__inner`　`--el-input-text-color + --el-text-color-regular` → `color`，`--el-input-bg-color + --el-fill-color-blank` → `background-color`，`--el-input-border-color + --el-border-color` → `box-shadow`，`--el-input-border-radius + --el-border-radius-base` → `border-radius`，`--el-transition-box-shadow` → `transition`
- `.el-textarea__inner::placeholder`　`--el-input-placeholder-color + --el-text-color-placeholder` → `color`
- `.el-textarea__inner:hover`　`--el-input-hover-border-color` → `box-shadow`
- `.el-textarea__inner:focus`　`--el-input-focus-border-color` → `box-shadow`
- `.el-textarea__clear`　`--el-input-icon-color` → `color`
- `.el-textarea__clear:hover`　`--el-input-clear-hover-color` → `color`
- `.el-textarea .el-input__count`　`--el-color-info` → `color`，`--el-fill-color-blank` → `background`
- `.el-textarea.is-disabled .el-textarea__inner`　`--el-disabled-border-color` → `box-shadow`，`--el-disabled-bg-color` → `background-color`，`--el-disabled-text-color` → `color`
- `.el-textarea.is-disabled .el-textarea__inner::placeholder`　`--el-text-color-placeholder` → `color`
- `.el-textarea.is-exceed .el-textarea__inner`　`--el-color-danger` → `box-shadow`
- `.el-textarea.is-exceed .el-input__count`　`--el-color-danger` → `color`

</details>

<details>
<summary>Element Plus · time（13 条）</summary>

- `.el-time-spinner__wrapper.is-arrow .el-time-spinner__item:hover:not(.is-disabled):not(.is-active)`　`--el-fill-color-light` → `background`
- `.el-time-spinner__arrow`　`--el-text-color-secondary` → `color`，`--el-index-normal` → `z-index`
- `.el-time-spinner__arrow:hover`　`--el-color-primary` → `color`
- `.el-time-spinner__item`　`--el-text-color-regular` → `color`
- `.el-time-spinner__item:hover:not(.is-disabled):not(.is-active)`　`--el-fill-color-light` → `background`
- `.el-time-spinner__item.is-active:not(.is-disabled)`　`--el-text-color-primary` → `color`
- `.el-time-spinner__item.is-disabled`　`--el-text-color-placeholder` → `color`
- `.el-time-range-picker__body`　`--el-datepicker-border-color` → `border`
- `.el-time-panel`　`--el-index-top` → `z-index`
- `.el-time-panel__content:before`　`--el-border-color-light` → `border-top、border-bottom`
- `.el-time-panel__footer`　`--el-timepicker-inner-border-color + --el-border-color-light` → `border-top`
- `.el-time-panel__btn`　`--el-text-color-primary` → `color`
- `.el-time-panel__btn.confirm`　`--el-timepicker-active-color + --el-color-primary` → `color`

</details>

<details>
<summary>Element Plus · timeline（18 条）</summary>

- `.el-timeline-item__tail`　`--el-timeline-node-color` → `border-left`
- `.el-timeline-item .el-timeline-item__icon`　`--el-color-white` → `color`，`--el-font-size-small` → `font-size`
- `.el-timeline-item__node`　`--el-timeline-node-color` → `background-color、border-color`
- `.el-timeline-item__node--normal`　`--el-timeline-node-size-normal` → `width、height`
- `.el-timeline-item__node--large`　`--el-timeline-node-size-large` → `width、height`
- `.el-timeline-item__node.is-hollow`　`--el-color-white` → `background`
- `.el-timeline-item__node--primary`　`--el-color-primary` → `background-color、border-color`
- `.el-timeline-item__node--success`　`--el-color-success` → `background-color、border-color`
- `.el-timeline-item__node--warning`　`--el-color-warning` → `background-color、border-color`
- `.el-timeline-item__node--danger`　`--el-color-danger` → `background-color、border-color`
- `.el-timeline-item__node--info`　`--el-color-info` → `background-color、border-color`
- `.el-timeline-item__content`　`--el-text-color-primary` → `color`
- `.el-timeline-item__timestamp`　`--el-text-color-secondary` → `color`，`--el-font-size-small` → `font-size`
- `.el-timeline`　`--el-border-color-light` → `--el-timeline-node-color`，`--el-font-size-base` → `font-size`
- `.el-timeline.is-alternate .el-timeline-item:nth-child(odd) .el-timeline-item__wrapper`　`--el-timeline-node-size-large` → `left`
- `.el-timeline.is-alternate .el-timeline-item:nth-child(2n) .el-timeline-item__wrapper`　`--el-timeline-node-size-large` → `width`
- `.el-timeline.is-alternate-reverse .el-timeline-item:nth-child(odd) .el-timeline-item__wrapper`　`--el-timeline-node-size-large` → `width`
- `.el-timeline.is-alternate-reverse .el-timeline-item:nth-child(2n) .el-timeline-item__wrapper`　`--el-timeline-node-size-large` → `left`

</details>

<details>
<summary>Element Plus · tour（17 条）</summary>

- `.el-tour`　`--el-font-line-height-primary` → `--el-tour-font-line-height`，`--el-text-color-primary` → `--el-tour-title-text-color、--el-tour-color`，`--el-color-info` → `--el-tour-close-color`，`--el-bg-color` → `--el-tour-bg-color`
- `.el-tour__hollow`　`--el-transition-duration` → `transition`
- `.el-tour__content`　`--el-tour-border-radius` → `border-radius`，`--el-tour-width` → `width`，`--el-tour-padding-primary` → `padding`，`--el-tour-bg-color` → `background`，`--el-box-shadow-light` → `box-shadow`
- `.el-tour__arrow`　`--el-tour-bg-color` → `background`
- `.el-tour__closebtn`　`--el-message-close-size` → `font-size`
- `.el-tour__closebtn .el-tour__close`　`--el-tour-close-color` → `color`
- `.el-tour__closebtn:focus .el-tour__close,.el-tour__closebtn:hover .el-tour__close`　`--el-color-primary` → `color`
- `.el-tour__header`　`--el-tour-padding-primary` → `padding-bottom`
- `.el-tour__header.show-close`　`--el-tour-padding-primary + --el-message-close-size` → `padding-right`
- `.el-tour__title`　`--el-tour-font-line-height` → `line-height`，`--el-tour-title-font-size` → `font-size`，`--el-tour-title-text-color` → `color`，`--el-tour-title-font-weight` → `font-weight`
- `.el-tour__body`　`--el-tour-text-color` → `color`，`--el-tour-font-size` → `font-size`
- `.el-tour__footer`　`--el-tour-padding-primary` → `padding-top`
- `.el-tour__content .el-tour-indicator`　`--el-color-info-light-9` → `background`
- `.el-tour__content .el-tour-indicator.is-active`　`--el-color-primary` → `background`
- `.el-tour.el-tour--primary`　`--el-color-primary` → `--el-tour-bg-color`
- `.el-tour.el-tour--primary .el-tour__closebtn:focus .el-tour__close,.el-tour.el-tour--primary .el-tour__closebtn:hover .el-tour__close`　`--el-tour-title-text-color` → `color`
- `.el-tour.el-tour--primary .el-button--default`　`--el-color-primary` → `color、border-color`

</details>

<details>
<summary>Element Plus · transfer（16 条）</summary>

- `.el-transfer`　`--el-border-color-lighter` → `--el-transfer-border-color`，`--el-border-radius-base` → `--el-transfer-border-radius`，`--el-fill-color-light` → `--el-transfer-panel-header-bg-color`，`--el-font-size-base` → `font-size`
- `.el-transfer-panel`　`--el-bg-color-overlay` → `background`，`--el-transfer-panel-width` → `width`
- `.el-transfer-panel__body`　`--el-transfer-panel-body-height` → `height`，`--el-transfer-border-color` → `border-left、border-right、border-bottom`，`--el-transfer-border-radius` → `border-bottom-left-radius、border-bottom-right-radius`
- `.el-transfer-panel__list`　`--el-transfer-panel-body-height` → `height`
- `.el-transfer-panel__list.is-filterable`　`--el-transfer-filter-height` → `height`
- `.el-transfer-panel__item`　`--el-transfer-item-height` → `height、line-height`
- `.el-transfer-panel__item.el-checkbox`　`--el-text-color-regular` → `color`
- `.el-transfer-panel__item:hover`　`--el-color-primary` → `color`
- `.el-transfer-panel__item.el-checkbox .el-checkbox__label`　`--el-transfer-item-height` → `line-height`
- `.el-transfer-panel__filter .el-input__inner`　`--el-transfer-filter-height` → `height`
- `.el-transfer-panel .el-transfer-panel__header`　`--el-transfer-panel-header-height` → `height`，`--el-transfer-panel-header-bg-color` → `background`，`--el-transfer-border-color` → `border`，`--el-transfer-border-radius` → `border-top-left-radius、border-top-right-radius`，`--el-color-black` → `color`
- `.el-transfer-panel .el-transfer-panel__header .el-checkbox .el-checkbox__label`　`--el-text-color-primary` → `color`
- `.el-transfer-panel .el-transfer-panel__header-count`　`--el-text-color-secondary` → `color`
- `.el-transfer-panel .el-transfer-panel__footer`　`--el-transfer-panel-footer-height` → `height`，`--el-bg-color-overlay` → `background`，`--el-transfer-border-color` → `border`，`--el-transfer-border-radius` → `border-bottom-left-radius、border-bottom-right-radius`
- `.el-transfer-panel .el-transfer-panel__footer .el-checkbox`　`--el-text-color-regular` → `color`
- `.el-transfer-panel .el-transfer-panel__empty`　`--el-transfer-item-height` → `height、line-height`，`--el-text-color-secondary` → `color`

</details>

<details>
<summary>Element Plus · tree（11 条）</summary>

- `.el-tree`　`--el-fill-color-light` → `--el-tree-node-hover-bg-color`，`--el-text-color-regular` → `--el-tree-text-color`，`--el-text-color-placeholder` → `--el-tree-expand-icon-color`，`--el-fill-color-blank` → `background`，`--el-tree-text-color` → `color`，`--el-font-size-base` → `font-size`
- `.el-tree__empty-text`　`--el-text-color-secondary` → `color`，`--el-font-size-base` → `font-size`
- `.el-tree__drop-indicator`　`--el-color-primary` → `background-color`
- `.el-tree-node:focus>.el-tree-node__content`　`--el-tree-node-hover-bg-color` → `background-color`
- `.el-tree-node.is-drop-inner>.el-tree-node__content .el-tree-node__label`　`--el-color-primary` → `background-color`
- `.el-tree-node__content`　`--el-tree-node-content-height` → `--el-checkbox-height、height`
- `.el-tree-node__content:hover`　`--el-tree-node-hover-bg-color` → `background-color`
- `.el-tree-node__expand-icon`　`--el-tree-expand-icon-color` → `color`，`--el-transition-duration` → `transition`
- `.el-tree-node__loading-icon`　`--el-font-size-base` → `font-size`，`--el-tree-expand-icon-color` → `color`
- `.el-tree--highlight-current .el-tree-node.is-current>.el-tree-node__content`　`--el-color-primary-light-9` → `background-color`
- `.el-tree-select`　`--el-fill-color-light` → `--el-tree-node-hover-bg-color`，`--el-text-color-regular` → `--el-tree-text-color`，`--el-text-color-placeholder` → `--el-tree-expand-icon-color`

</details>

<details>
<summary>Element Plus · upload（43 条）</summary>

- `.el-upload`　`--el-upload-picture-card-size` → `--el-upload-list-picture-card-size`
- `.el-upload.is-disabled:focus`　`--el-border-color-darker` → `border-color`
- `.el-upload.is-disabled:focus .el-upload-dragger`　`--el-border-color-darker` → `border-color`
- `.el-upload.is-disabled .el-upload-dragger`　`--el-disabled-bg-color` → `background-color`
- `.el-upload.is-disabled .el-upload-dragger .el-upload__text`　`--el-text-color-placeholder` → `color`
- `.el-upload.is-disabled .el-upload-dragger .el-upload__text em`　`--el-disabled-text-color` → `color`
- `.el-upload.is-disabled .el-upload-dragger:hover`　`--el-border-color-darker` → `border-color`
- `.el-upload__tip`　`--el-text-color-regular` → `color`
- `.el-upload--picture-card`　`--el-fill-color-lighter` → `background-color`，`--el-border-color-darker` → `border`，`--el-upload-picture-card-size` → `width、height`
- `.el-upload--picture-card>i`　`--el-text-color-secondary` → `color`
- `.el-upload--picture-card:hover`　`--el-color-primary` → `border-color、color`
- `.el-upload:focus`　`--el-color-primary` → `border-color、color`
- `.el-upload:focus .el-upload-dragger`　`--el-color-primary` → `border-color`
- `.el-upload-dragger`　`--el-upload-dragger-padding-vertical + --el-upload-dragger-padding-horizontal` → `padding`，`--el-fill-color-blank` → `background-color`，`--el-border-color` → `border`
- `.el-upload-dragger .el-icon--upload`　`--el-text-color-placeholder` → `color`
- `.el-upload-dragger~.el-upload__files`　`--el-border` → `border-top`
- `.el-upload-dragger .el-upload__text`　`--el-text-color-regular` → `color`
- `.el-upload-dragger .el-upload__text em`　`--el-color-primary` → `color`
- `.el-upload-dragger:hover`　`--el-color-primary` → `border-color`
- `.el-upload-dragger.is-dragover`　`--el-upload-dragger-padding-vertical + --el-upload-dragger-padding-horizontal` → `padding`，`--el-color-primary-light-9` → `background-color`，`--el-color-primary` → `border`
- `.el-upload-list`　`--el-upload-picture-card-size` → `--el-upload-list-picture-card-size`
- `.el-upload-list__item`　`--el-text-color-regular` → `color`
- `.el-upload-list__item .el-icon--upload-success`　`--el-color-success` → `color`
- `.el-upload-list__item .el-icon--close`　`--el-text-color-regular` → `color`，`--el-transition-duration` → `transition`
- `.el-upload-list__item .el-icon--close:hover`　`--el-color-primary` → `color`
- `.el-upload-list__item .el-icon--close-tip`　`--el-color-primary` → `color`
- `.el-upload-list__item:hover,.el-upload-list__item:focus-within`　`--el-fill-color-light` → `background-color`
- `.el-upload-list__item.is-success .el-upload-list__item-name:hover,.el-upload-list__item.is-success .el-upload-list__item-name:focus`　`--el-color-primary` → `color`
- `.el-upload-list__item-name`　`--el-text-color-regular` → `color`，`--el-transition-duration` → `transition`，`--el-font-size-base` → `font-size`
- `.el-upload-list__item-name .el-icon`　`--el-text-color-secondary` → `color`
- `.el-upload-list__item-status-label`　`--el-transition-duration` → `transition`
- `.el-upload-list__item-delete`　`--el-text-color-regular` → `color`
- `.el-upload-list__item-delete:hover`　`--el-color-primary` → `color`
- `.el-upload-list--picture-card .el-upload-list__item`　`--el-fill-color-blank` → `background-color`，`--el-border-color` → `border`，`--el-upload-list-picture-card-size` → `width、height`
- `.el-upload-list--picture-card .el-upload-list__item-status-label`　`--el-color-success` → `background`
- `.el-upload-list--picture-card .el-upload-list__item-actions`　`--el-overlay-color-lighter` → `background-color`，`--el-transition-duration` → `transition`
- `.el-upload-list--picture .el-upload-list__item`　`--el-fill-color-blank` → `background-color`，`--el-border-color` → `border`
- `.el-upload-list--picture .el-upload-list__item-thumbnail`　`--el-color-white` → `background-color`
- `.el-upload-list--picture .el-upload-list__item-status-label`　`--el-color-success` → `background`
- `.el-upload-cover__label`　`--el-color-success` → `background`
- `.el-upload-cover__interact`　`--el-overlay-color-light` → `background-color`
- `.el-upload-cover__interact .btn`　`--el-transition-md-fade` → `transition`
- `.el-upload-cover__title`　`--el-text-color-primary` → `color`

</details>

<details>
<summary>Element Plus · year（11 条）</summary>

- `.el-year-table .el-icon`　`--el-datepicker-icon-color` → `color`
- `.el-year-table td.today .el-date-table-cell__text`　`--el-color-primary` → `color`
- `.el-year-table td.disabled .el-date-table-cell__text`　`--el-fill-color-light` → `background-color`，`--el-text-color-placeholder` → `color`
- `.el-year-table td.disabled .el-date-table-cell__text:hover`　`--el-text-color-placeholder` → `color`
- `.el-year-table td .el-date-table-cell__text`　`--el-datepicker-text-color` → `color`
- `.el-year-table td .el-date-table-cell__text:hover`　`--el-datepicker-hover-text-color` → `color`
- `.el-year-table td.in-range .el-date-table-cell`　`--el-datepicker-inrange-bg-color` → `background-color`
- `.el-year-table td.in-range .el-date-table-cell:hover`　`--el-datepicker-inrange-hover-bg-color` → `background-color`
- `.el-year-table td.start-date .el-date-table-cell__text,.el-year-table td.end-date .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-year-table td.current:not(.disabled) .el-date-table-cell__text`　`--el-datepicker-active-color` → `background-color`
- `.el-year-table td:focus-visible .el-date-table-cell__text`　`--el-datepicker-active-color` → `outline`

</details>

<details>
<summary>Element Plus · zoom（4 条）</summary>

- `.el-zoom-in-center-enter-active,.el-zoom-in-center-leave-active`　`--el-transition-duration` → `transition`
- `.el-zoom-in-top-enter-active,.el-zoom-in-top-leave-active`　`--el-transition-md-fade` → `transition`
- `.el-zoom-in-bottom-enter-active,.el-zoom-in-bottom-leave-active`　`--el-transition-md-fade` → `transition`
- `.el-zoom-in-left-enter-active,.el-zoom-in-left-leave-active`　`--el-transition-md-fade` → `transition`

</details>

<details>
<summary>Element Plus · 通用（20 条）</summary>

- `:root`　`--el-transition-duration + --el-transition-function-ease-in-out-bezier` → `--el-transition-all`，`--el-transition-duration + --el-transition-function-fast-bezier` → `--el-transition-fade、--el-transition-md-fade`，`--el-transition-duration-fast` → `--el-transition-fade-linear`，`--el-transition-duration-fast + --el-transition-function-ease-in-out-bezier` → `--el-transition-border、--el-transition-box-shadow、--el-transition-color`，`--el-fill-color-light` → `--el-disabled-bg-color`，`--el-text-color-placeholder` → `--el-disabled-text-color`，`--el-border-color-light` → `--el-disabled-border-color`，`--el-text-color-disabled` → `--el-border-color-hover`，`--el-border-width + --el-border-style + --el-border-color` → `--el-border`，`--el-border-color` → `--el-svg-monochrome-grey`
- `.fade-in-linear-enter-active,.fade-in-linear-leave-active`　`--el-transition-fade-linear` → `transition`
- `.collapse-transition`　`--el-transition-duration` → `transition`
- `.horizontal-collapse-transition`　`--el-transition-duration` → `transition`
- `:root`　`--el-color-black` → `--el-popup-modal-bg-color`
- `.v-modal-enter`　`--el-transition-duration-fast` → `animation`
- `.v-modal-leave`　`--el-transition-duration-fast` → `animation`
- `.v-modal`　`--el-popup-modal-opacity` → `opacity`，`--el-popup-modal-bg-color` → `background`
- `.dialog-fade-enter-active`　`--el-transition-duration` → `animation`
- `.dialog-fade-leave-active`　`--el-transition-duration` → `animation`
- `.viewer-fade-enter-active`　`--el-transition-duration` → `animation`
- `.viewer-fade-leave-active`　`--el-transition-duration` → `animation`
- `:root`　`--el-color-primary` → `--el-menu-active-color、--el-menu-hover-text-color`，`--el-text-color-primary` → `--el-menu-text-color`，`--el-fill-color-blank` → `--el-menu-bg-color`，`--el-color-primary-light-9` → `--el-menu-hover-bg-color、--el-menu-item-hover-fill`，`--el-menu-item-height` → `--el-menu-sub-item-height`，`--el-font-size-base` → `--el-menu-item-font-size`，`--el-border-color` → `--el-menu-border-color`
- `.slideInRight-enter`　`--el-transition-duration` → `animation`
- `.slideInRight-leave`　`--el-transition-duration` → `animation`
- `.slideInLeft-enter`　`--el-transition-duration` → `animation`
- `.slideInLeft-leave`　`--el-transition-duration` → `animation`
- `.time-select-item.disabled`　`--el-datepicker-border-color` → `color`
- `.time-select-item:hover`　`--el-fill-color-light` → `background-color`
- `.time-select .time-select-item.selected:not(.disabled)`　`--el-color-primary` → `color`

</details>

<details>
<summary>主题与材质覆盖（249 条）</summary>

- `body,button,input,textarea,select`　`--app-font-family` → `font-family`
- `.app-page-title,.head h1`　`--app-text-primary` → `color`，`--app-font-page-title` → `font-size`，`--app-line-height-tight` → `line-height`，`--app-font-weight-strong` → `font-weight`
- `.app-section-title`　`--app-text-primary` → `color`，`--app-font-section-title` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-font-weight-semibold` → `font-weight`
- `.app-panel-title`　`--app-text-primary` → `color`，`--app-font-panel-title` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-font-weight-semibold` → `font-weight`
- `.app-body,.head p`　`--app-text-regular` → `color`，`--app-font-body` → `font-size`，`--app-line-height-body` → `line-height`，`--app-font-weight-regular` → `font-weight`
- `.head p`　`--app-space-2` → `margin`，`--app-text-secondary` → `color`
- `.app-caption`　`--app-text-secondary` → `color`，`--app-font-caption` → `font-size`，`--app-line-height-body` → `line-height`，`--app-font-weight-regular` → `font-weight`
- `.app-metric`　`--app-text-primary` → `color`，`--app-font-metric` → `font-size`，`--app-line-height-tight` → `line-height`，`--app-font-weight-semibold` → `font-weight`
- `.el-popper[role="tooltip"]:not(.is-pure,.el-popover)`　`--app-bg-surface` → `background`，`--app-text-primary` → `color`，`--app-border` → `border-color`，`--app-elevation-soft` → `box-shadow`
- `.el-popper[role="tooltip"]:not(.is-pure,.el-popover)>.el-popper__arrow::before`　`--app-bg-surface` → `background`，`--app-border` → `border-color`
- `.el-card`　`--app-card-radius` → `border-radius`
- `.el-dialog`　`--app-dialog-radius` → `border-radius`
- `.el-dialog__title`　`--app-text-primary` → `color`，`--app-font-dialog-title` → `font-size`，`--app-line-height-tight` → `line-height`，`--app-font-weight-semibold` → `font-weight`
- `.el-form-item__label`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-font-weight-regular` → `font-weight`
- `.el-input__inner,.el-textarea__inner,.el-select__placeholder,.el-select__selected-item, .el-input-number .el-input__inner,.el-button`　`--app-font-family` → `font-family`，`--app-font-body` → `font-size`

- `.el-table,.el-table .cell`　`--app-font-family` → `font-family`，`--app-font-body` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-text-regular` → `color`
- `.el-table th.el-table__cell .cell`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`，`--app-font-weight-semibold` → `font-weight`，`--app-space-tiny` → `gap`
- `.el-table--scrollable-x>.el-table__inner-wrapper>.el-table__body-wrapper>.el-scrollbar:has(>.el-scrollbar__bar.is-horizontal)`　`--app-table-scroll-height` → `--app-table-scroll-rail`，`--app-table-scroll-rail` → `grid-template-rows`
- `.el-table--scrollable-x>.el-table__inner-wrapper>.el-table__body-wrapper>.el-scrollbar>.el-scrollbar__bar.is-vertical`　`--app-table-scroll-rail` → `bottom`
- `.el-table--scrollable-x .el-table__body-wrapper>.el-scrollbar>.el-scrollbar__bar.is-horizontal .el-scrollbar__thumb`　`--app-text-muted` → `background`

- `.el-tag`　`--app-font-caption` → `font-size`，`--app-font-weight-medium` → `font-weight`
- `.el-tabs__item`　`--app-font-body` → `font-size`，`--app-font-weight-regular` → `font-weight`
- `.el-segmented`　`--app-font-body` → `font-size`
- `.el-drawer`　`--app-font-family` → `font-family`，`--app-font-body` → `font-size`，`--app-line-height-body` → `line-height`，`--app-text-regular` → `color`
- `.el-drawer__header`　`--app-space-3` → `padding-bottom`，`--app-line-thin + --app-border-soft` → `border-bottom`
- `.el-drawer__title`　`--app-text-primary` → `color`，`--app-font-section-title` → `font-size`，`--app-line-height-tight` → `line-height`，`--app-font-weight-semibold` → `font-weight`
- `.el-drawer__body h1,.el-drawer__body h2,.el-drawer__body h3,.el-drawer__body h4`　`--app-text-primary` → `color`，`--app-font-weight-semibold` → `font-weight`，`--app-line-height-tight` → `line-height`
- `.el-drawer__body h2,.el-drawer__body h3`　`--app-font-section-title` → `font-size`
- `.el-drawer__body h4`　`--app-font-panel-title` → `font-size`
- `.el-drawer__body p`　`--app-font-body` → `font-size`，`--app-line-height-body` → `line-height`
- `.el-drawer .el-descriptions`　`--app-font-body` → `font-size`
- `.el-drawer .el-descriptions__label`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-font-weight-regular` → `font-weight`
- `.el-drawer .el-descriptions__content`　`--app-text-primary` → `color`，`--app-font-body` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-font-weight-regular` → `font-weight`
- `.el-drawer .el-divider__text`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`，`--app-font-weight-semibold` → `font-weight`
- `.el-drawer .el-empty__description p`　`--app-text-muted` → `color`，`--app-font-body` → `font-size`
- `.el-drawer .el-result__title p`　`--app-font-section-title` → `font-size`，`--app-font-weight-semibold` → `font-weight`
- `.el-drawer .el-result__subtitle p`　`--app-font-body` → `font-size`
- `.el-drawer .el-alert__title`　`--app-font-body` → `font-size`，`--app-line-height-compact` → `line-height`
- `.el-drawer .el-alert__description`　`--app-font-label` → `font-size`，`--app-line-height-body` → `line-height`
- `.el-tag.app-status-tag.app-state-success`　`--app-status-healthy` → `--el-tag-text-color`
- `.el-tag.app-status-tag.app-state-danger`　`--app-status-fault` → `--el-tag-text-color`
- `.el-tag.app-status-tag.app-state-warning`　`--app-text-primary` → `--el-tag-text-color`
- `.el-tag.app-status-tag.app-state-info`　`--app-text-regular` → `--el-tag-text-color`
- `.el-button.app-danger-outline:not(.is-disabled)`　`--app-status-fault` → `--el-button-text-color、--el-button-border-color、--el-button-hover-bg-color、--el-button-hover-border-color`，`--app-text-inverse` → `--el-button-hover-text-color`
- `.configuration-workspace, .diagnostics-page, .site-diagnostics, .system-overview`　`--app-admin-primary` → `--el-color-primary`
- `.app-muted`　`--app-text-muted` → `color`
- `.app-secondary`　`--app-text-secondary` → `color`
- `.app-actions`　`--app-space-2` → `gap`
- `.app-mono`　`--app-font-mono` → `font-family`
- `.app-text-fault`　`--app-status-fault` → `color`
- `.app-mt-3`　`--app-space-3` → `margin-top`
- `.metadata-object-table .el-table__cell`　`--app-table-row-padding` → `padding`
- `.metadata-object-table .el-table__row.current-row > td.el-table__cell`　`--app-bg-subtle` → `background`
- `.metadata-object-info`　`--app-space-1` → `padding-left`
- `.metadata-object-info b`　`--app-text-primary` → `color`，`--app-font-body` → `font-size`，`--app-font-weight-semibold` → `font-weight`
- `.metadata-object-info small`　`--app-space-1` → `margin-top`，`--app-text-muted` → `color`，`--app-font-caption` → `font-size`，`--app-line-height-compact` → `line-height`
- `.admin-diagram-header`　`--app-space-2 + --app-space-3` → `gap`
- `.admin-diagram-title`　`--app-space-2` → `gap`
- `.admin-diagram-title > .el-icon`　`--el-color-primary` → `color`
- `.admin-diagram-legend`　`--app-space-compact + --app-diagram-legend-gap` → `gap`，`--el-text-color-secondary` → `color`，`--app-font-body` → `font-size`
- `.admin-diagram-legend > span`　`--app-space-compact` → `gap`
- `.admin-diagram-legend :is(.diagram-dot, .diagram-line, .el-icon)`　`--diagram-accent + --el-text-color-secondary` → `color`
- `.diagram-dot`　`--app-diagram-dot-size` → `width、height`，`--app-radius-circle` → `border-radius`
- `.diagram-line`　`--app-diagram-line-length` → `width`，`--app-line-strong` → `border-block-start`
- `.admin-diagram-canvas`　`--app-line-thin + --el-border-color` → `border`，`--app-diagram-radius` → `border-radius`，`--el-border-color + --el-fill-color-light` → `background`
- `.admin-diagram-node`　`--el-bg-color` → `background`，`--app-line-thin + --el-text-color-secondary + --el-bg-color` → `border`，`--app-diagram-radius` → `border-radius`
- `.el-card`　`--app-card-padding` → `--el-card-padding`，`--app-card-radius` → `--el-card-border-radius`，`--app-bg-surface` → `--el-card-bg-color`，`--app-elevation-soft` → `box-shadow`
- `.el-dialog`　`--app-dialog-radius` → `--el-dialog-border-radius`
- `.el-table .el-table__cell`　`--app-table-row-padding` → `padding-block`
- `.el-button.app-primary-action`　`--el-color-primary` → `--el-button-bg-color、--el-button-border-color`，`--el-color-primary-light-3` → `--el-button-hover-bg-color、--el-button-hover-border-color`，`--el-color-primary-dark-2` → `--el-button-active-bg-color、--el-button-active-border-color`
- `.el-popper[role="tooltip"]:not(.is-pure,.el-popover),.el-popper[role="tooltip"]:not(.is-pure,.el-popover)>.el-popper__arrow::before`　`--app-tooltip-bg` → `background`，`--app-tooltip-text` → `color`，`--app-tooltip-border` → `border-color`
- `.el-button--primary:not(.is-plain,.is-text,.is-link,.is-dashed),.el-button.app-primary-action`　`--app-on-primary` → `--el-button-text-color、--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--info:not(.is-plain,.is-text,.is-link,.is-dashed)`　`--app-on-info` → `--el-button-text-color、--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--success:not(.is-plain,.is-text,.is-link,.is-dashed)`　`--app-on-success` → `--el-button-text-color、--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--warning:not(.is-plain,.is-text,.is-link,.is-dashed)`　`--app-on-warning` → `--el-button-text-color、--el-button-hover-text-color、--el-button-active-text-color`
- `.el-button--danger:not(.is-plain,.is-text,.is-link,.is-dashed)`　`--app-on-danger` → `--el-button-text-color、--el-button-hover-text-color、--el-button-active-text-color`
- `body,.app-shell`　`--app-bg-page` → `background-color`，`--app-page-image` → `background-image`，`--app-font-weight-regular` → `font-weight`，`--app-letter-spacing` → `letter-spacing`，`--app-line-height-body` → `line-height`
- `body,button,input,select,textarea,.el-button,.el-input__inner,.el-table .cell`　`--app-font-family` → `font-family`，`--app-letter-spacing` → `letter-spacing`
- `.el-card`　`--app-stroke-width` → `border-width`，`--app-border` → `--el-card-border-color`
- `.el-card__header`　`--app-toolbar-gap + --app-card-padding` → `padding`
- `.el-table`　`--app-bg-subtle` → `--el-table-header-bg-color`，`--app-text-secondary` → `--el-table-header-text-color`，`--app-bg-surface` → `--el-table-tr-bg-color`
- `.el-table .cell`　`--app-line-height-body` → `line-height`
- `.el-statistic__content,.app-metric,.app-mono`　`--app-font-mono` → `font-family`
- `.el-statistic__content`　`--app-font-metric` → `font-size`
- `.el-button>.el-icon,.el-input__icon`　`--app-icon-size` → `font-size`
- `.el-button,.el-card,.el-input__wrapper`　`--app-motion` → `transition-duration`
- `.el-card__header,h1,h2,h3,.app-page-title,.app-section-title,.el-table th.el-table__cell`　`--app-font-weight-strong` → `font-weight`
- `.el-button--primary.is-plain,.el-button--primary.is-text,.el-button--primary.is-link`　`--app-on-primary` → `--el-button-hover-text-color`
- `.el-switch.is-checked .el-switch__action`　`--app-on-primary` → `background`
- `.el-checkbox__input.is-checked .el-checkbox__inner::after`　`--app-on-primary` → `border-color`
- `.el-radio__input.is-checked .el-radio__inner::after`　`--app-on-primary` → `background`
- `.el-input__wrapper,.el-select__wrapper,.el-textarea__inner`　`--app-control-bg` → `background-color`
- `.el-button:not(.is-circle,.is-link,.is-text)`　`--app-button-px` → `padding-inline`
- `.el-button:not(.is-link,.is-text)`　`--el-component-size` → `height`
- `.el-button--small:not(.is-link,.is-text)`　`--el-component-size-small` → `height`
- `.el-button--large:not(.is-link,.is-text)`　`--el-component-size-large` → `height`
- `.el-input .el-input__wrapper,.el-select .el-select__wrapper`　`--el-component-size` → `min-height`
- `.el-input--small .el-input__wrapper,.el-select--small .el-select__wrapper`　`--el-component-size-small` → `min-height`
- `.el-input--large .el-input__wrapper,.el-select--large .el-select__wrapper`　`--el-component-size-large` → `min-height`
- `.el-table .el-table__cell`　`--app-row-height` → `height`
- `.el-tag:not(.el-tag--small,.el-tag--large)`　`--app-tag-height` → `height`
- `.el-checkbox,.el-radio`　`--app-check-width` → `--el-checkbox-input-width、--el-checkbox-input-height、--el-radio-input-width、--el-radio-input-height`
- `.el-switch .el-switch__core`　`--app-switch-width` → `min-width`，`--app-switch-height` → `height、border-radius`
- `.el-switch .el-switch__core .el-switch__action`　`--app-switch-height` → `height、width`
- `.el-switch.is-checked .el-switch__core .el-switch__action`　`--app-switch-height` → `left`
- `:root`　`--app-elevation-soft` → `--studio-depth`，`--app-border` → `--studio-edge`
- `.el-card.el-card,html.dark .el-card.el-card`　`--app-card-radius` → `border-radius`，`--wh-line + --app-stroke-width` → `border-width`，`--wh-rim + --studio-edge` → `border-color`，`--studio-depth` → `box-shadow`
- `.el-dialog,.el-popper.el-popover`　`--app-dialog-radius` → `border-radius`，`--studio-depth` → `box-shadow`
- `.el-button:not(.is-round,.is-circle,.is-link,.is-text),.el-input .el-input__wrapper,.el-select .el-select__wrapper,.el-textarea .el-textarea__inner,.el-tag:not(.is-round)`　`--app-control-radius` → `border-radius`
- `.el-button:not(.is-link,.is-text)`　`--app-stroke-width` → `border-width`
- `.el-input .el-input__wrapper,.el-select .el-select__wrapper,.el-textarea .el-textarea__inner`　`--app-stroke-width` → `--el-border-width`
- `.el-button:not(.is-link,.is-text,.is-disabled,.is-plain,.is-dashed,.el-button--primary,.el-button--success,.el-button--warning,.el-button--danger,.el-button--info,.app-primary-action,.app-danger-outline)`　`--app-text-primary` → `--el-button-text-color、--el-button-hover-text-color`，`--wh-field + --app-control-bg` → `--el-button-bg-color`，`--app-bg-5` → `--el-button-hover-bg-color`
- `.el-button.is-text.is-text,.el-button.is-link.is-link`　`--el-button-text-color` → `--el-button-hover-text-color、--el-button-active-text-color`
- `body,.el-card,.el-table .cell,.el-form-item__label,.el-input__inner,.el-select__wrapper,.el-textarea__inner,.el-tag,.el-radio__label,.el-checkbox__label,.el-statistic__head,.el-tabs__item,.wh-frame,.wh-frame .wh-side button,.wh-frame .wh-hubs button`　`--app-font-weight-regular` → `font-weight`
- `.el-button.el-button,.el-card__header,.el-dialog__title,.el-statistic__content,.el-table th.el-table__cell .cell,.wh-head strong,.wh-content h1,.wh-content h2,.wh-content h3`　`--app-font-weight-strong` → `font-weight`
- `.el-button.el-button:focus-visible`　`--app-action-primary` → `outline`
- `html.dark .el-button.is-plain:is(.el-button--primary,.el-button--success,.el-button--warning,.el-button--danger,.el-button--info):not(.is-disabled,.is-loading):is(:hover,:focus-visible,:active)`　`--el-button-hover-bg-color` → `background-color`
- `@media (max-width:760px) .wh-frame .wh-content .flow`　`--app-space-2` → `gap`
- `@media (max-width:760px) .wh-frame .wh-content .top`　`--app-space-2` → `gap`
- `:root,html.dark`　`--app-font-label` → `--wh-small-type`，`--app-font-panel-title` → `--wh-large-type`，`--app-font-body` → `--wh-control-type`，`--app-control-height` → `--wh-item-height`，`--app-button-px` → `--wh-field-gap`，`--app-card-padding` → `--wh-panel-inset`
- `.el-button--small,.el-input--small,.el-select--small,.el-input-number--small,.el-date-editor--small,.el-select__wrapper.is-small`　`--wh-small-type` → `--wh-control-type`，`--el-component-size-small` → `--wh-item-height`
- `.el-button--large,.el-input--large,.el-select--large,.el-input-number--large,.el-date-editor--large,.el-select__wrapper.is-large`　`--wh-large-type` → `--wh-control-type`，`--el-component-size-large` → `--wh-item-height`
- `.el-button.el-button,.el-input .el-input__inner,.el-input-number .el-input__inner,.el-input-tag,.el-input-tag__input,.el-input-otp .el-input-otp__input,.el-textarea .el-textarea__inner,.el-select .el-select__wrapper,.el-select .el-select__placeholder,.el-select .el-select__selected-item,.el-select .el-select__input,.el-date-editor .el-range-input,.el-date-editor .el-range-separator,.el-autocomplete .el-input__inner,.el-checkbox__label,.el-radio__label,.el-checkbox-button__inner,.el-radio-button__inner,.el-segmented__item-label`　`--wh-control-type` → `font-size`，`--app-letter-spacing` → `letter-spacing`
- `.el-input .el-input__wrapper,.el-select .el-select__wrapper,.el-input-tag,.el-date-editor.el-range-editor,.el-segmented`　`--wh-item-height` → `min-height`
- `.el-input .el-input__wrapper,.el-select .el-select__wrapper`　`--wh-field-gap` → `padding-inline`
- `.el-input .el-input__inner`　`--wh-item-height` → `height`
- `.el-input-number .el-input__wrapper`　`--wh-item-height` → `padding-inline`
- `.el-input-number.is-controls-right .el-input__wrapper`　`--wh-field-gap` → `padding-left`
- `.el-input-number.is-without-controls .el-input__wrapper`　`--wh-field-gap` → `padding-inline`
- `.el-input-number :is(.el-input-number__decrease,.el-input-number__increase)`　`--wh-item-height` → `width`，`--wh-control-type` → `font-size`
- `.el-input-otp .el-input-otp__input`　`--wh-item-height` → `height、width`，`--app-control-radius` → `border-radius`
- `.el-input-tag,.el-range-editor.el-input__wrapper,.el-segmented,.el-segmented__item-selected,.el-pagination.is-background :is(.btn-prev,.btn-next,.number),.el-alert,.el-transfer-panel,.el-upload-dragger,.el-date-picker,.el-notification,.el-message-box,.el-picker-panel,.el-popover.el-popper`　`--app-control-radius` → `border-radius`
- `.el-tag:not(.is-round)`　`--app-control-radius + --app-tag-height` → `border-radius`
- `.el-tag.el-tag--small`　`--app-tag-height` → `height`，`--app-font-caption` → `font-size`
- `.el-tag.el-tag--large`　`--app-tag-height` → `height`，`--wh-small-type` → `font-size`
- `.el-table,.el-table-v2,.el-tree,.el-transfer-panel,.el-dropdown-menu__item,.el-select-dropdown__item,.el-cascader-node,.el-menu-item,.el-breadcrumb,.el-step.is-simple .el-step__title,.el-collapse-item__header,.el-form-item__content,.el-notification__content,.el-message__content,.el-dialog__body,.el-empty__description p,.el-timeline-item__content,.el-popper .el-dropdown-menu__item,.el-progress .el-progress__text,.el-pager li,.el-pagination button`　`--app-font-body` → `font-size`，`--app-font-weight-regular` → `font-weight`
- `.el-table .cell,.el-table-v2__row-cell,.el-step.is-simple .el-step__title,.el-descriptions .el-descriptions__cell,.el-dialog__body,.el-notification__content,.el-timeline-item__content,.el-breadcrumb`　`--app-line-height-body` → `line-height`
- `.el-card .el-card__header,.el-notification__title,.el-message-box__title`　`--app-font-panel-title` → `font-size`，`--app-line-height-body` → `line-height`，`--app-font-weight-semibold` → `font-weight`
- `.el-tree .el-tree-node__label,.el-table-v2__header-cell,.el-transfer-panel .el-transfer-panel__header .el-checkbox__label,.el-alert .el-alert__title,.el-popover__title`　`--app-font-body` → `font-size`
- `.el-tag,.el-form-item .el-form-item__label,.el-alert .el-alert__description,.el-timeline-item__timestamp,.el-statistic .el-statistic__head,.el-popper.el-tooltip:not(.is-pure,.el-popover),.el-pagination__total,.el-form-item__error,.el-calendar-table thead th`　`--wh-small-type` → `font-size`
- `.el-form-item`　`--wh-small-type + --app-card-gap` → `margin-bottom`
- `.el-tree:not(.el-tree-v2) .el-tree-node__content,.el-select-dropdown__item,.el-dropdown-menu__item,.el-cascader-node`　`--app-control-height` → `min-height`
- `.el-card .el-switch,.el-card .el-checkbox,.el-card .el-radio`　`--app-control-height` → `min-height`
- `.el-input__icon,.el-select__caret,.el-tree-node__expand-icon,.el-button>.el-icon,.wh-frame .wh-hubs svg,.wh-frame .wh-list svg,.wh-frame .wh-head>button:first-child svg`　`--app-icon-size` → `width、height、font-size`
- `.el-dialog,.el-message-box,.el-notification,.el-popper.is-light,.el-popper.is-dark,.el-drawer`　`--app-elevation-soft` → `box-shadow`
- `.el-dialog,.el-message-box,.el-notification`　`--app-dialog-radius` → `border-radius`
- `.el-drawer,.el-dialog`　`--wh-panel-inset` → `--el-drawer-padding-primary、--el-dialog-padding-primary`
- `.el-input__inner::placeholder,.el-textarea__inner::placeholder,.el-range-input::placeholder,.el-select__placeholder.is-transparent,.el-input-tag__input::placeholder`　`--app-text-muted` → `color`
- `.el-table td.is-right .cell,.el-input-number .el-input__inner,.el-statistic .el-statistic__number,.el-countdown .el-statistic__content`　`--app-font-mono` → `font-family`
- `.el-table .el-table__row .el-tag`　`--app-font-family` → `font-family`
- `.el-step.is-simple .el-step__title.is-process,.el-pager .number.is-active,.el-tree-node.is-current>.el-tree-node__content .el-tree-node__label`　`--app-font-weight-semibold` → `font-weight`
- `.el-input-otp .el-input-otp__input-field`　`--wh-item-height` → `width、height`
- `.el-input-otp.el-input-otp--outlined`　`--app-space-2` → `gap`
- `.el-input-otp .el-input-otp__input-field .el-input-otp__input`　`--wh-field + --app-control-bg` → `background-color`
- `.el-card .el-switch .el-switch__label *,.el-card .el-switch .el-switch__label`　`--app-font-body` → `font-size`
- `.el-input-number :is(.el-input-number__increase,.el-input-number__decrease)`　`--wh-item-height` → `line-height`
- `.el-dialog .el-dialog__title,.el-drawer .el-drawer__title`　`--app-font-section-title` → `font-size`，`--app-font-weight-semibold` → `font-weight`
- `.el-card .el-tabs__item,.el-table .cell,.el-tree .el-tree-node__label,.el-alert__description`　`--app-letter-spacing` → `letter-spacing`
- `.el-card .el-radio-button--small .el-radio-button__inner,.el-card .el-checkbox-button--small .el-checkbox-button__inner`　`--wh-small-type` → `font-size`
- `.el-radio-button__inner,.el-checkbox-button__inner`　`--wh-item-height` → `min-height`
- `.el-radio-button--small,.el-checkbox-button--small`　`--el-component-size-small` → `--wh-item-height`
- `.el-radio-button--large,.el-checkbox-button--large`　`--el-component-size-large` → `--wh-item-height`
- `.el-select-dropdown__item,.el-dropdown-menu__item,.el-tree:not(.el-tree-v2) .el-tree-node__content`　`--app-line-height-body` → `line-height`
- `.el-card .el-segmented__item,.el-card .el-tabs__item`　`--app-font-body` → `font-size`
- `:root,html.dark`　`--app-text-primary + --app-bg-popup` → `--wh-grid`，`--app-text-primary` → `--wh-rule、--wh-stroke、--wh-quiet`，`--app-action-primary` → `--wh-hover、--wh-chosen`，`--app-text-primary + --app-bg-surface` → `--wh-secondary`，`--app-action-primary + --app-text-primary` → `--wh-active-ink`
- `.el-descriptions .el-descriptions__table.is-bordered .el-descriptions__cell`　`--wh-grid` → `border`
- `.el-descriptions .el-descriptions__label.is-bordered-label`　`--wh-quiet` → `background`
- `.el-drawer .el-descriptions .el-descriptions__label`　`--wh-secondary` → `color`
- `.el-drawer__header,.el-card__header,.el-card__footer,.el-divider--horizontal,.el-calendar__header,.el-transfer-panel__header`　`--wh-rule` → `border-color`
- `.el-table,.el-table-v2`　`--wh-rule` → `--el-table-border-color、--el-table-border`，`--wh-quiet` → `--el-table-header-bg-color`，`--wh-secondary` → `--el-table-header-text-color`，`--wh-hover` → `--el-table-row-hover-bg-color`，`--wh-chosen` → `--el-table-current-row-bg-color`
- `.el-table-v2__header-cell`　`--wh-quiet` → `background-color`，`--wh-secondary` → `color`
- `.el-table-v2__row,.el-table-v2__header-row`　`--wh-rule` → `border-bottom`
- `.el-table .el-table__row--striped:not(.hover-row,.current-row) td.el-table__cell:not(.el-table-fixed-column--left,.el-table-fixed-column--right)`　`--wh-quiet` → `background-color`
- `.el-tree`　`--wh-hover` → `--el-tree-node-hover-bg-color`，`--wh-secondary` → `--el-tree-expand-icon-color`，`--app-text-regular` → `color`
- `.el-tree-node__content`　`--app-control-radius` → `border-radius`
- `.el-tree .el-tree-node>.el-tree-node__content:hover,.el-tree-v2 .el-tree-node:hover,.el-menu-item:not(.is-disabled):hover,.el-sub-menu__title:hover,.el-collapse-item__header:hover,.el-select-dropdown__item.is-hovering,.el-dropdown-menu__item:not(.is-disabled):focus,.el-cascader-node:not(.is-disabled):hover`　`--wh-hover` → `background-color`，`--app-text-primary` → `color`
- `.el-tree.el-tree--highlight-current .el-tree-node.is-current>.el-tree-node__content,.el-tree-v2 .el-tree-node.is-current,.el-menu:not(.el-menu--horizontal) .el-menu-item.is-active`　`--wh-active-ink` → `color`，`--wh-chosen` → `background`，`--app-action-primary` → `box-shadow`
- `.el-tree-node:focus-visible>.el-tree-node__content`　`--app-action-primary` → `outline`
- `.el-step.is-simple .el-step__arrow::before,.el-step.is-simple .el-step__arrow::after`　`--wh-stroke` → `background`
- `.el-step :is(.el-step__title,.el-step__head).is-wait,.el-breadcrumb .el-breadcrumb__separator,.el-breadcrumb .el-breadcrumb__item:last-child .el-breadcrumb__inner`　`--wh-secondary` → `color`
- `.el-step :is(.el-step__title,.el-step__head).is-process`　`--wh-active-ink` → `color`
- `.el-card :is(.el-input,.el-select,.el-textarea,.el-input-tag,.el-input-otp,.el-date-editor,.el-checkbox,.el-radio,.el-transfer,.el-upload,.el-cascader,.el-color-picker,.el-button--default)`　`--wh-stroke` → `--el-border-color`，`--wh-active-ink` → `--el-border-color-hover`
- `.el-checkbox:not(.is-disabled) .el-checkbox__input:not(.is-checked,.is-indeterminate,.is-focus) .el-checkbox__inner,.el-radio:not(.is-disabled,.is-checked) .el-radio__inner`　`--wh-stroke` → `border-color`，`--wh-field + --app-control-bg` → `background-color`
- `.el-radio__input.is-checked .el-radio__inner::after,.el-checkbox__input.is-indeterminate .el-checkbox__inner::before`　`--app-on-primary` → `background-color`
- `.el-input-otp--outlined .el-input-otp__input:not(:focus,:disabled)`　`--wh-stroke` → `box-shadow`
- `.el-input-otp--outlined .el-input-otp__input:focus`　`--app-action-primary` → `box-shadow`
- `.el-pagination.is-background .el-pager li.is-active:not(.is-disabled),.el-segmented .el-segmented__item.is-selected,.el-radio-button.is-active .el-radio-button__inner,.el-checkbox-button.is-checked .el-checkbox-button__inner,.el-date-table td.current:not(.disabled) .el-date-table-cell__text`　`--app-on-primary` → `color`
- `.el-pagination.is-background :is(.btn-prev,.btn-next,.el-pager li):not(.is-active):not(:disabled)`　`--wh-quiet` → `background`
- `.el-pagination.is-background .el-pager li:not(.is-active,.is-disabled):hover`　`--wh-hover` → `background`，`--wh-active-ink` → `color`
- `.el-card .el-tabs__nav-wrap::after,.el-card .el-slider__runway,.el-card .el-progress-bar__outer`　`--wh-rule` → `background-color`
- `.el-timeline-item__timestamp,.el-empty__description p,.el-card .el-calendar-table thead th`　`--wh-secondary` → `color`
- `.el-card .el-skeleton`　`--wh-quiet` → `--el-skeleton-color`，`--wh-rule` → `--el-skeleton-to-color`
- `.el-transfer-panel,.el-upload-dragger,.el-cascader-menu,.el-cascader-panel,.el-picker-panel,.el-calendar-table td,.el-collapse`　`--wh-rule` → `--el-border-color-light、--el-border-color-lighter、border-color`
- `.el-card .el-timeline-item__tail`　`--wh-rule` → `border-left-color`
- `.el-segmented`　`--app-on-primary` → `--el-segmented-item-selected-color`
- `.el-slider__button`　`--app-bg-popup` → `background-color`
- `.el-table .el-table__row.hover-row>td.el-table__cell:not(.el-table-fixed-column--left,.el-table-fixed-column--right)`　`--wh-hover` → `background-color`
- `:root,html.dark`　`--app-outline-width` → `--wh-outline`，`--app-outline-color` → `--wh-edge`
- `.el-card.el-card,html.dark .el-card.el-card`　`--wh-outline` → `border-width`
- `.el-button:not(.is-text,.is-link),.el-tag.el-tag,.el-alert.el-alert,.el-transfer-panel.el-transfer-panel,.el-upload-dragger.el-upload-dragger,.el-cascader-panel.is-bordered,.el-picker-panel.el-picker-panel,.el-color-picker-panel.el-color-picker-panel,.el-input-tag.el-input-tag,.el-dialog.el-dialog,.el-message-box.el-message-box,.el-notification.el-notification,.el-popper.el-popper,.el-tour__content.el-tour__content,.wh-person-pop.wh-person-pop`　`--wh-outline` → `border-width`
- `.el-drawer.el-drawer:is(.rtl,.ltr,.ttb,.btt)`　`--wh-outline` → `border-width`
- `.el-card .el-button:not(.is-link,.is-text,.is-plain,[class*="el-button--primary"],.el-button--danger,.el-button--success,.el-button--warning,.el-button--info,.is-disabled):not(:hover,:focus-visible)`　`--wh-edge` → `--el-button-border-color`
- `.el-input .el-input__wrapper,.el-select .el-select__wrapper,.el-textarea .el-textarea__inner,.el-input-tag,.el-range-editor.el-input__wrapper,.el-input-otp .el-input-otp__input`　`--wh-outline` → `--el-border-width`
- `.el-form-item.is-error :is(.el-input__wrapper,.el-select__wrapper,.el-textarea__inner,.el-input-tag)`　`--app-status-fault` → `box-shadow`
- `无轮廓线 @media (forced-colors:none) .el-form-item.is-error :is(.el-input__wrapper,.el-select__wrapper,.el-textarea__inner,.el-input-tag)`　`--app-status-fault` → `box-shadow`
- `无轮廓线 @media (forced-colors:none) :is(.el-input__wrapper,.el-select__wrapper,.el-textarea__inner,.el-input-tag,.el-input-otp__input):not(.is-disabled *):not(.is-disabled),.el-button:not([class*="el-button--primary"],.el-button--danger,.el-button--success,.el-button--warning,.el-button--info,.is-plain,.is-link,.is-text,.is-disabled,.app-primary-action):not(:hover,:active)`　`--app-text-primary + --wh-field + --app-control-bg` → `background-color`
- `无轮廓线 @media (forced-colors:none) .el-input .el-input__wrapper:focus-within,.el-select .el-select__wrapper.is-focused,.el-textarea .el-textarea__inner:focus,.el-input-otp .el-input-otp__input:focus,.el-range-editor.el-input__wrapper.is-active`　`--app-action-primary` → `outline`
- `细线或加粗 :is(.el-input__wrapper,.el-select__wrapper,.el-textarea__inner,.el-input-tag,.el-input-otp__input):not(.is-focus,.is-focused,:focus-within):not(.is-error *):not(.is-success *):not(.is-disabled *):not(.is-disabled)`　`--wh-outline + --wh-edge` → `box-shadow`
- `细线或加粗 :is(.el-input__wrapper,.el-select__wrapper,.el-textarea__inner,.el-input-tag,.el-input-otp__input):is(.is-focus,.is-focused,:focus-within):not(.is-error *)`　`--app-action-primary` → `box-shadow`
- `细线或加粗 @media (hover:hover) .el-input:hover .el-input__wrapper:not(.is-focus,.is-error *,.is-disabled *),.el-select:hover .el-select__wrapper:not(.is-focused,.is-disabled,.is-error *),.el-textarea:hover .el-textarea__inner:not(:focus,.is-disabled *,.is-error *)`　`--wh-outline + --wh-active-ink` → `box-shadow`
- `微透 :root`　`--app-bg-surface` → `--wh-glass`，`--app-control-bg` → `--wh-field`
- `微透或磨玻璃 .el-card.el-card,html.dark .el-card.el-card`　`--wh-glass` → `--el-card-bg-color、background-color`，`--wh-grain` → `background-image`
- `微透 :root`　`--app-bg-popup` → `--wh-popup-fill、--wh-modal-fill`，`--app-text-primary` → `--wh-scrim、--wh-line-color、--wh-section`，`--wh-line-color` → `--wh-highlight`，`--app-bg-surface` → `--wh-inner`
- `微透或磨玻璃 .el-overlay:is(.el-modal-dialog,.is-drawer,.is-message-box),.el-overlay:has(>.el-overlay-dialog,>.el-drawer,>.el-overlay-message-box)`　`--wh-scrim` → `background-color`
- `微透或磨玻璃 :is(.el-drawer,.el-dialog,.el-message-box,.el-notification,.el-tour__content,.el-popper,.wh-person-pop,.el-menu--popup,.el-mention__popper,.el-autocomplete__popper,.el-message,.el-loading-mask)`　`--wh-blur` → `-webkit-backdrop-filter、backdrop-filter`
- `微透或磨玻璃 .el-drawer.el-drawer,.el-dialog.el-dialog,.el-message-box.el-message-box`　`--wh-modal-fill` → `--el-drawer-bg-color、--el-dialog-bg-color、background-color`，`--wh-grain` → `background-image`，`--app-text-primary` → `color`，`--wh-line-color` → `border`，`--wh-highlight` → `border-top-color、border-left-color`，`--studio-depth` → `box-shadow`
- `微透或磨玻璃 .el-drawer.rtl`　`--wh-highlight` → `border-left`
- `微透或磨玻璃 .el-drawer.ltr`　`--wh-highlight` → `border-right`
- `微透或磨玻璃 .el-drawer.ttb`　`--wh-highlight` → `border-bottom`
- `微透或磨玻璃 .el-drawer.btt`　`--wh-highlight` → `border-top`
- `微透 :is(.el-dialog,.el-drawer) :is(.el-descriptions__body,.el-drawer__header,.el-table__inner-wrapper)`　`--app-bg-popup` → `background-color`
- `微透或磨玻璃 .el-drawer__header,.el-drawer__footer`　`--wh-line-color` → `border-color`
- `微透或磨玻璃 .el-drawer__body,.el-dialog__body,.el-message-box__content,.el-drawer .el-descriptions__content`　`--app-text-primary` → `color`
- `微透或磨玻璃 .el-popper.el-popper:is(.is-light,.is-pure,.el-popover,.is-dark),.el-popper.el-popper[role=tooltip]:not(.is-pure,.el-popover),.el-notification.el-notification,.el-tour__content.el-tour__content,.wh-person-pop.wh-person-pop,.el-menu--popup:not(.el-popper *)`　`--wh-popup-fill` → `background`，`--wh-line-color` → `border-color`，`--wh-highlight` → `border-top-color`，`--app-text-primary` → `color`，`--studio-depth` → `box-shadow`
- `微透或磨玻璃 .el-popper.el-popper:is(.is-light,.is-dark,.is-pure)>.el-popper__arrow::before,.el-popper.el-popper[role=tooltip]:not(.is-pure,.el-popover)>.el-popper__arrow::before,.el-tour__arrow::before`　`--wh-popup-fill` → `background`，`--wh-line-color` → `border-color`
- `微透或磨玻璃 .el-message.el-message`　`--el-message-bg-color + --wh-popup-fill` → `background-color`
- `微透或磨玻璃 .el-loading-mask`　`--wh-popup-fill` → `background-color`
- `微透或磨玻璃 .el-descriptions,.el-table,.el-calendar,.el-tree,.el-collapse,.el-menu,.el-transfer,.el-tabs`　`--wh-section` → `--el-descriptions-item-bordered-label-background、--el-table-header-bg-color、--el-tree-node-hover-bg-color`，`--app-action-primary` → `--el-calendar-selected-bg-color`
- `微透或磨玻璃 .el-descriptions .el-descriptions__label.is-bordered-label,.el-transfer-panel .el-transfer-panel__header,.el-table-v2__header-cell,.el-tabs--border-card>.el-tabs__header,.el-segmented,.el-input-number__increase,.el-input-number__decrease,.el-input-group__append,.el-input-group__prepend,.el-radio-button:not(.is-active,.is-disabled)>.el-radio-button__inner,.el-checkbox-button:not(.is-checked,.is-disabled)>.el-checkbox-button__inner`　`--wh-section` → `background-color`
- `微透或磨玻璃 .el-table tr:not(.hover-row,.current-row):not(:hover) :is(.el-table-fixed-column--left,.el-table-fixed-column--right).el-table__cell,.el-table-v2__left,.el-table-v2__right`　`--app-bg-surface` → `background-color`
- `微透或磨玻璃 .el-transfer-panel,.el-upload-dragger,.el-picker-panel:not(.el-popper *),.el-color-picker-panel:not(.el-popper *),.el-pagination.is-background :is(.btn-next,.btn-prev,li):not(.is-active,.is-disabled),.el-cascader-panel:not(.el-popper *)`　`--wh-inner` → `background-color`，`--wh-line-color` → `border-color`
- `微透或磨玻璃 .el-input-tag:not(.is-disabled),.el-date-editor.el-range-editor:not(.is-disabled),.el-input-otp:not(.is-disabled) .el-input-otp__input,.el-mention .el-textarea:not(.is-disabled) .el-textarea__inner`　`--wh-field` → `background-color`，`--wh-inner-blur + --wh-blur` → `-webkit-backdrop-filter、backdrop-filter`
- `微透或磨玻璃 @media (prefers-reduced-transparency:reduce),(forced-colors:active) :root,html.dark`　`--app-bg-popup` → `--wh-modal-fill、--wh-popup-fill`，`--app-bg-surface` → `--wh-inner`，`--app-border` → `--wh-highlight、--wh-line-color`
- `微透或磨玻璃 .el-input:not(.is-disabled) .el-input__wrapper,.el-select__wrapper:not(.is-disabled),.el-textarea:not(.is-disabled) .el-textarea__inner`　`--wh-field` → `background-color`
- `微透或磨玻璃 @media (prefers-reduced-transparency:reduce),(forced-colors:active) :root,html.dark`　`--app-bg-surface` → `--wh-glass`，`--app-control-bg` → `--wh-field`，`--app-stroke-width` → `--wh-line`，`--app-border` → `--wh-rim、--wh-divider`
- `磨玻璃 :root`　`--app-bg-surface` → `--wh-glass`，`--app-control-bg` → `--wh-field`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) :root`　`--app-bg-surface` → `--wh-glass`，`--app-control-bg` → `--wh-field`，`--app-outline-width` → `--wh-line`，`--app-text-primary` → `--wh-rim、--wh-divider`，`--wh-rim` → `--wh-reflection`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) html.dark`　`--app-bg-surface` → `--wh-glass`，`--app-text-primary` → `--wh-rim、--wh-divider`，`--wh-rim` → `--wh-reflection`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) .el-card>.el-card__header`　`--wh-divider` → `border-bottom-color`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) .el-card>.el-card__footer`　`--wh-divider` → `border-top-color`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) .el-card :is(.el-input,.el-select,.el-textarea)`　`--wh-rim` → `--el-border-color`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) .el-button:not(.is-disabled,.is-link,.is-text,.is-plain,.el-button--primary,.el-button--danger,.el-button--warning,.el-button--success,.el-button--info,.app-primary-action,.app-danger-outline):not(:hover,:active,:focus-visible)`　`--wh-rim` → `--el-button-border-color`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) / @supports (mask-composite:exclude) / @media not all and (prefers-reduced-transparency:reduce) / @media (forced-colors:none) .el-card.el-card,html.dark .el-card.el-card`　`--wh-line` → `padding`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) / @supports (mask-composite:exclude) / @media not all and (prefers-reduced-transparency:reduce) / @media (forced-colors:none) .el-card.el-card::after`　`--wh-line` → `padding`，`--wh-reflection` → `background`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) .el-card`　`--wh-blur` → `-webkit-backdrop-filter、backdrop-filter`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) :is(.el-input:not(.is-disabled) .el-input__wrapper,.el-select__wrapper:not(.is-disabled),.el-textarea:not(.is-disabled) .el-textarea__inner,.el-button:not(.is-disabled,.is-link,.is-text,.is-plain,.el-button--primary,.el-button--danger,.el-button--warning,.el-button--success,.el-button--info,.app-primary-action,.app-danger-outline))`　`--wh-inner-blur + --wh-blur` → `-webkit-backdrop-filter、backdrop-filter`
- `磨玻璃 :root`　`--app-bg-popup` → `--wh-popup-fill、--wh-modal-fill`，`--app-text-primary` → `--wh-scrim、--wh-line-color、--wh-section`，`--wh-line-color` → `--wh-highlight`，`--app-bg-surface` → `--wh-inner`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) :root`　`--app-bg-popup` → `--wh-popup-fill、--wh-modal-fill`，`--wh-rim` → `--wh-line-color`
- `磨玻璃 @supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) html.dark`　`--app-bg-popup` → `--wh-modal-fill`

</details>

<details>
<summary>布局与业务区域（242 条）</summary>

- `body`　`--app-text-primary` → `color`，`--app-bg-page` → `background`
- `.app-shell`　`--app-bg-page` → `background`
- `.app-sidebar`　`--app-bg-surface` → `background`，`--app-line-thin + --app-border` → `border-right`
- `.app-sidebar .brand`　`--app-header-height` → `height`，`--app-space-4` → `padding`，`--app-space-2` → `gap`，`--app-font-dialog-title` → `font-size`
- `.app-sidebar .brand b`　`--app-space-2` → `padding`，`--app-control-radius` → `border-radius`，`--app-text-primary` → `background`，`--app-text-inverse` → `color`，`--app-font-body` → `font-size`
- `.app-menu .el-menu-item`　`--app-menu-item-height` → `height、line-height`，`--app-space-1 + --app-space-2` → `margin`，`--app-control-radius` → `border-radius`，`--app-text-regular` → `color`
- `.app-menu .el-menu-item.is-active`　`--el-color-primary-light-9` → `background`，`--el-color-primary` → `color`
- `.app-menu .el-menu-item-group__title`　`--app-space-4 + --app-space-2` → `padding`，`--app-text-muted` → `color`，`--app-font-label` → `font-size`
- `.app-header`　`--app-header-height` → `height`，`--app-space-6` → `padding`，`--app-space-3` → `gap`，`--app-bg-surface` → `background`，`--app-line-thin + --app-border` → `border-bottom`
- `.app-main:focus-visible`　`--app-accent-height + --el-color-primary` → `outline`，`--app-accent-height` → `outline-offset`
- `.header-title`　`--app-space-3` → `gap`
- `.header-title>span`　`--app-text-secondary` → `color`，`--app-font-body` → `font-size`
- `.version-summary`　`--app-space-2` → `gap`，`--app-space-1 + --app-space-2` → `padding`，`--app-line-thin + --app-border` → `border`，`--app-control-radius` → `border-radius`，`--app-bg-subtle` → `background`
- `.version-item`　`--app-space-1` → `gap`，`--app-text-secondary` → `color`，`--app-font-label` → `font-size`
- `.version-item b`　`--app-text-regular` → `color`，`--app-font-mono` → `font-family`，`--app-font-caption` → `font-size`
- `.version-label`　`--app-text-muted` → `color`，`--app-font-caption` → `font-size`
- `.version-separator`　`--app-border` → `color`
- `.mobile-menu-button`　`--app-font-menu-icon` → `font-size`，`--app-space-2` → `padding`
- `.content`　`--app-content-max-width` → `max-width`，`--app-page-padding` → `padding`
- `.head`　`--app-toolbar-gap` → `gap`，`--app-section-gap` → `margin-bottom`
- `.head-actions,.toolbar,.row,.right,.panel-actions`　`--app-space-2` → `gap`
- `.pagination`　`--app-space-3` → `padding-top`
- `.panel-card`　`--app-line-thin + --app-border` → `border`，`--app-panel-radius` → `border-radius`，`--app-space-4` → `padding`，`--app-bg-surface` → `background`
- `.empty-state`　`--app-line-dashed + --app-border` → `border`，`--app-panel-radius` → `border-radius`，`--app-space-8 + --app-space-4` → `padding`，`--app-text-muted` → `color`，`--app-bg-surface` → `background`
- `.empty-state.compact`　`--app-space-6 + --app-space-3` → `padding`
- `.subtle`　`--app-text-muted` → `color`，`--app-font-body` → `font-size`
- `@media (max-width:1199px) .content`　`--app-page-padding-tablet` → `padding`
- `@media (max-width:767px) .content`　`--app-page-padding-mobile` → `padding`
- `@media (max-width:767px) .head`　`--app-space-4` → `margin-bottom`
- `@media (max-width:767px) .app-header`　`--app-mobile-header-min-height` → `min-height`，`--app-space-2 + --app-space-3` → `padding`，`--app-space-2` → `gap`
- `@media (max-width:767px) .header-title`　`--app-space-1` → `gap`
- `@media (max-width:767px) .header-title>span`　`--app-font-caption` → `font-size`
- `.head-actions, .panel-actions, .trend-actions, .data-tools`　`--app-space-3` → `gap`
- `.filter-card`　`--app-space-4` → `margin-bottom`
- `.filter-grid`　`--app-layout-pane-min-width + --app-field-width-sm` → `grid-template-columns`，`--app-space-3` → `gap`
- `.model-group`　`--app-space-4` → `margin-bottom、padding`，`--app-bg-surface` → `background`，`--app-line-thin + --app-border` → `border`，`--app-card-radius` → `border-radius`
- `.group-head`　`--app-space-4` → `gap`，`--app-space-3` → `padding-bottom`，`--app-line-thin + --app-border-soft` → `border-bottom`
- `.group-title`　`--app-space-2` → `gap`
- `.group-title h2`　`--app-font-dialog-title` → `font-size`
- `.group-title span`　`--app-text-muted` → `color`
- `.group-title b`　`--app-text-regular` → `color`，`--app-font-section-title` → `font-size`
- `.group-meta, .group-summary`　`--app-space-3` → `gap`，`--app-status-disabled` → `color`，`--app-font-body` → `font-size`，`--app-space-2` → `margin-top`
- `.group-summary .ok`　`--app-status-healthy` → `color`
- `.group-summary .warn`　`--app-status-warning` → `color`
- `.group-summary .bad`　`--app-status-fault` → `color`
- `.device-grid`　`--app-card-min-width` → `grid-template-columns`，`--app-space-3` → `gap`，`--app-space-4` → `padding-top`
- `.device-card:hover`　`--app-border` → `border-color`，`--app-elevation-soft` → `box-shadow`
- `.device-card-head, .device-card-foot, .drawer-head, .drawer-title-row, .panel-head, .trend-toolbar, .data-toolbar`　`--app-space-3` → `gap`
- `.device-card-head p, .drawer-head p, .panel-head p, .data-toolbar p, .trend-toolbar p`　`--app-space-1` → `margin`，`--app-text-secondary` → `color`，`--app-font-body` → `font-size`
- `.verify-steps > div, .connectivity-list > div, .command-result > div`　`--app-space-3` → `gap`，`--app-font-body` → `font-size`
- `.verify-steps span, .connectivity-list span, .command-result span`　`--app-text-secondary` → `color`
- `.step-success`　`--app-status-healthy` → `color`
- `.form-grid, .info-grid`　`--app-space-3` → `gap`
- `.drawer-head`　`--app-space-4 + --app-space-1 + --app-space-2` → `padding`
- `.drawer-tabs`　`--app-space-1` → `margin-top`
- `.config-layout, .control-layout`　`--app-space-3` → `gap`
- `.connectivity-list`　`--app-space-3` → `gap、margin-top`
- `.connectivity-list > div`　`--app-line-thin + --app-border-soft` → `border-bottom`，`--app-space-3` → `padding-bottom`
- `.connectivity-list b`　`--app-font-weight-semibold` → `font-weight`
- `.verification-panel`　`--app-space-3` → `margin-top`
- `.error-list`　`--app-space-2` → `gap`，`--app-space-3` → `margin-top`
- `.error-item`　`--app-line-accent + --app-status-fault` → `border-left`，`--el-color-danger-light-9` → `background`，`--app-space-3` → `padding`，`--app-control-radius` → `border-radius`
- `.error-item b, .error-item span`　`--app-space-2` → `margin-right`
- `.error-item span`　`--app-status-fault` → `color`，`--app-font-label` → `font-size`
- `.error-item p`　`--app-space-1` → `margin`，`--app-font-body` → `font-size`
- `.danger-row`　`--app-space-4` → `margin-top`
- `.data-toolbar, .trend-toolbar`　`--app-space-3` → `margin-bottom`
- `.data-tools .el-input`　`--app-field-width-lg` → `width`
- `.data-tools .el-select`　`--app-field-width-md` → `width`
- `.data-value`　`--app-space-1` → `gap`
- `.data-value strong`　`--app-status-info` → `color`，`--app-font-section-title` → `font-size`
- `.data-value span`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`
- `.trend-search`　`--app-space-3` → `margin-bottom`
- `.trend-picker-list`　`--app-picker-max-height` → `max-height`，`--app-space-2` → `gap`
- `.trend-picker-row`　`--app-space-3` → `gap`，`--app-line-thin + --app-border-soft` → `border-bottom`，`--app-space-3 + --app-space-1` → `padding`
- `.trend-picker-row span`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`，`--app-space-1` → `margin-top`
- `.command-result`　`--app-space-3` → `gap、margin-top`
- `.device-card`　`--app-line-thin + --app-border` → `border`，`--app-panel-radius` → `border-radius`，`--app-space-3` → `padding`
- `.compact-data-row .data-value strong`　`--app-font-section-title` → `font-size`
- `.error-information`　`--app-space-3` → `margin-top`
- `.error-information .error-list`　`--app-space-3` → `margin-top`
- `.error-item-head`　`--app-space-3` → `gap`
- `.error-item-head span`　`--app-status-fault` → `color`，`--app-font-caption` → `font-size`
- `.compact-data-grid`　`--app-space-2` → `gap`
- `.compact-data-item`　`--app-line-thin + --app-border-soft` → `border`，`--app-dialog-radius` → `border-radius`，`--app-space-2 + --app-space-3` → `padding`，`--app-bg-surface` → `background`
- `.compact-data-item:hover`　`--app-bg-subtle` → `background`
- `.compact-data-top`　`--app-space-3` → `gap`
- `.compact-data-top>b`　`--app-font-body` → `font-size`，`--app-font-weight-semibold` → `font-weight`
- `.compact-data-value`　`--app-space-1` → `gap`
- `.compact-data-value strong`　`--app-status-info` → `color`，`--app-font-section-title` → `font-size`，`--app-font-weight-bold` → `font-weight`
- `.compact-data-value span`　`--app-text-secondary` → `color`，`--app-font-caption` → `font-size`
- `.compact-data-item time`　`--app-space-1` → `margin-top`，`--app-text-muted` → `color`，`--app-font-caption` → `font-size`
- `.trend-empty`　`--app-line-dashed + --app-border` → `border`，`--app-dialog-radius` → `border-radius`，`--app-space-3` → `padding、margin-bottom`，`--app-text-muted` → `color`，`--app-font-body` → `font-size`
- `.device-card-compact`　`--app-space-3` → `padding`
- `.device-card-compact.device-disabled`　`--app-bg-subtle` → `background`
- `.device-card-top`　`--app-space-3` → `gap、margin-bottom`
- `.device-id-link`　`--el-color-primary` → `color`，`--app-font-section-title` → `font-size`，`--app-font-weight-strong` → `font-weight`
- `.device-enabled`　`--app-space-2` → `gap`，`--app-text-muted` → `color`，`--app-font-caption` → `font-size`，`--app-font-weight-regular` → `font-weight`
- `.device-fields`　`--app-space-3` → `gap`
- `.device-fields span, .device-connection>span`　`--app-space-1` → `margin-bottom`，`--app-text-muted` → `color`，`--app-font-caption` → `font-size`，`--app-font-weight-regular` → `font-weight`
- `.device-fields b, .device-connection>b`　`--app-text-regular` → `color`，`--app-font-body` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-font-weight-medium` → `font-weight`
- `.status-pills`　`--app-space-2` → `gap`，`--app-space-3` → `margin-top`
- `.status-pill`　`--app-space-1` → `gap`，`--app-line-thin + --app-border` → `border`，`--app-radius-pill` → `border-radius`，`--app-space-1 + --app-space-2` → `padding`，`--app-text-secondary` → `color`，`--app-bg-subtle` → `background`，`--app-font-caption` → `font-size`，`--app-font-weight-medium` → `font-weight`
- `.status-pill i`　`--app-status-dot-size` → `width、height`，`--app-radius-circle` → `border-radius`，`--app-text-muted` → `background`
- `.status-pill.step-success`　`--app-status-healthy` → `color`，`--el-color-success-light-7` → `border-color`，`--el-color-success-light-9` → `background`
- `.status-pill.step-success i`　`--app-status-healthy` → `background`
- `.status-pill.step-failed, .status-pill.step-partial`　`--app-status-fault` → `color`，`--el-color-danger-light-7` → `border-color`，`--el-color-danger-light-9` → `background`
- `.status-pill.step-failed i, .status-pill.step-partial i`　`--app-status-fault` → `background`
- `.status-pill.step-checking`　`--app-status-info` → `color`，`--el-color-primary-light-7` → `border-color`，`--el-color-primary-light-9` → `background`
- `.status-pill.step-checking i`　`--app-status-info` → `background`
- `.trend-select-button`　`--app-control-width-compact` → `width、min-width`
- `.trend-picker-value`　`--app-space-3` → `gap`，`--app-field-width-md` → `min-width`
- `.trend-chart`　`--app-chart-height-xl` → `height`，`--app-line-thin + --app-border` → `border`，`--app-panel-radius` → `border-radius`，`--app-bg-surface` → `background`
- `.device-card-compact .status-pills`　`--app-space-3` → `margin-top、padding-top`，`--app-line-thin + --app-bg-subtle` → `border-top`
- `.device-config-form`　`--app-space-1` → `margin-top`
- `.config-edit-grid .el-form-item`　`--app-space-3` → `margin-bottom`
- `.config-edit-grid .el-form-item__label`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-space-1` → `padding-bottom`
- `.device-config-form .config-section:first-child`　`--app-space-1` → `padding-top`
- `.device-config-form .el-form-item`　`--app-space-3` → `margin-bottom`
- `.device-config-form .el-form-item__label`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-space-1` → `padding-bottom`
- `.add-device-form .el-form-item`　`--app-space-3` → `margin-bottom`
- `.add-device-form .el-form-item__label`　`--app-text-secondary` → `color`，`--app-font-label` → `font-size`，`--app-line-height-compact` → `line-height`，`--app-space-1` → `padding-bottom`
- `.device-drawer .drawer-head h2`　`--app-font-section-title` → `font-size`，`--app-line-height-tight` → `line-height`，`--app-font-weight-semibold` → `font-weight`
- `.device-drawer .panel-head h3, .device-drawer .data-toolbar h3, .device-drawer .trend-toolbar h3`　`--app-font-panel-title` → `font-size`，`--app-line-height-tight` → `line-height`，`--app-font-weight-semibold` → `font-weight`
- `.workbench-top`　`--app-bg-surface` → `background`
- `.workbench-header-status`　`--app-space-2` → `gap`
- `.workspace-mobile-picker`　`--app-space-3` → `gap`，`--app-space-2 + --app-space-3` → `padding`，`--app-line-thin + --app-border` → `border-bottom`
- `.workbench-stack`　`--app-section-gap` → `gap`
- `.workbench-grid`　`--app-section-gap` → `gap`，`--app-card-min-width` → `grid-template-columns`
- `.workbench-layout`　`--app-section-gap` → `gap`
- `.workbench-page-head p,.workbench-panel-header p`　`--app-space-1` → `margin-top`
- `.workbench-panel h2`　`--app-font-dialog-title` → `font-size`
- `.workbench-panel-header,.workbench-actions`　`--app-space-2` → `gap`
- `.workbench-chart`　`--app-chart-height-md` → `height`
- `.workbench-query`　`--app-space-3` → `gap`，`--app-field-width-md` → `grid-template-columns`
- `.workbench-step-buttons`　`--app-space-2` → `gap`，`--app-control-width-short` → `grid-template-columns`
- `.admin-workbench-heading`　`--app-toolbar-gap` → `gap`
- `.admin-workbench-heading-copy`　`--app-space-1` → `gap`
- `.admin-compact-stack`　`--app-space-3` → `gap`
- `.governance-heading`　`--app-space-3` → `margin-bottom`
- `.overview-title`　`--app-toolbar-gap` → `gap`，`--app-space-3` → `margin-bottom`
- `.overview-title-copy`　`--app-space-1` → `gap`
- `.overview-operation-notice`　`--app-space-3` → `margin-bottom`
- `.overview-hosts`　`--app-card-gap` → `gap`
- `.overview-host-header, .overview-host-name`　`--app-space-2` → `gap`
- `.overview-gauges`　`--app-space-2` → `gap`，`--app-space-4` → `margin-bottom`，`--app-space-2 + --app-space-3` → `padding`，`--app-bg-subtle` → `background`，`--app-panel-radius` → `border-radius`
- `.overview-units`　`--app-space-2` → `gap`，`--app-field-width-md` → `grid-template-columns`
- `.overview-node.el-button`　`--app-space-3` → `padding`
- `.overview-node-layout`　`--app-space-1` → `gap`
- `.overview-node-heading,.overview-node-status`　`--app-space-2` → `gap`
- `.overview-communication`　`--app-card-gap` → `gap`
- `.overview-shared-config-row`　`--app-space-4` → `gap`
- `.overview-shared-config-row .overview-node`　`--app-field-width-sm` → `min-width`
- `.overview-legend`　`--app-space-3` → `gap`
- `.overview-legend-items`　`--app-space-2` → `gap`
- `.overview-legend-items li`　`--app-space-1` → `gap`
- `.overview-legend-status`　`--app-space-3` → `padding-inline-start`，`--app-line-thin + --app-border` → `border-inline-start`
- `.overview-legend-items .el-tag`　`--app-font-weight-regular` → `font-weight`
- `.overview-legend-items svg`　`--app-accent-width` → `width`，`--app-space-3` → `height`
- `.overview-live-metric`　`--app-space-1 + --app-space-2` → `gap`
- `.overview-map-scroll:focus-visible`　`--app-accent-height + --el-color-primary` → `outline`，`--app-accent-height` → `outline-offset`
- `.overview-map`　`--app-drawer-width-md` → `min-width`
- `.overview-edge`　`--app-text-regular` → `stroke`
- `.overview-arrow`　`--app-text-regular` → `fill`
- `.overview-map text`　`--app-font-family` → `font-family`，`--app-font-label` → `font-size`，`--app-font-weight-medium` → `font-weight`，`--el-text-color-secondary` → `fill`
- `.overview-map text.link-reachable`　`--app-status-healthy` → `fill`
- `.overview-map text.link-not-checked`　`--app-text-regular` → `fill`
- `.overview-map text.link-unreachable`　`--app-status-fault` → `fill`
- `.overview-map-node.el-button`　`--app-space-1` → `padding`
- `.overview-map-title`　`--app-text-primary` → `color`
- `.overview-map-node .overview-node-status`　`--app-space-1` → `gap`
- `.overview-node-endpoint.el-button`　`--el-color-primary-light-5` → `border-color`
- `.overview-inspector-context`　`--app-space-4` → `margin-bottom`
- `.overview-inspector-body`　`--app-space-4` → `gap`
- `.inspection-section`　`--app-accent-height + --app-border` → `border-left`，`--app-space-3` → `padding-left`
- `.overview-inspector-body h3`　`--app-space-2` → `margin`
- `.inspection-section h3 span`　`--app-space-2` → `margin-right`，`--app-text-secondary` → `color`
- `.overview-log-list`　`--app-space-2` → `padding`，`--app-bg-subtle` → `background`，`--app-line-thin + --app-border` → `border`
- `.overview-log-list li`　`--app-font-body` → `font-size`，`--app-line-height-body` → `line-height`
- `.overview-endpoint h3`　`--app-space-2` → `gap`
- `.overview-inspector-foot`　`--app-space-3` → `gap、padding-top`，`--app-line-thin + --app-border` → `border-top`
- `.overview-footer-actions`　`--app-space-3` → `gap`
- `.overview-footer-actions .overview-action-group + .overview-action-group`　`--app-line-thin + --app-border` → `border-inline-start`，`--app-space-3` → `padding-inline-start`
- `.overview-inspector-heading`　`--app-space-2` → `gap`
- `.overview-gauges-stale .app-metric`　`--app-text-regular` → `color`
- `body,.app-shell`　`--app-page-image` → `background-image`
- `一体环抱或分色侧栏或双侧导航或顶侧联动 .wh-frame`　`--app-bg-surface + --app-bg-page` → `--wh-ground`，`--wh-ground` → `--wh-fill、background-color`，`--app-bg-page` → `--wh-paper`，`--app-text-primary + --app-action-primary` → `--wh-tint`，`--wh-side` → `grid-template-columns`，`--wh-bar` → `grid-template-rows`，`--wh-space` → `padding、gap`，`--app-text-primary` → `color`，`--app-font-body + --app-line-height-body + --app-font-family` → `font`
- `一体环抱或分色侧栏或顶部导航或双侧导航或顶侧联动 .wh-head,.wh-side`　`--wh-fill` → `background`
- `.wh-head .wh-mode`　`--app-bg-4` → `background`，`--app-border-soft` → `border`，`--app-panel-radius` → `border-radius`
- `.wh-head .wh-mode button`　`--app-font-label` → `font-size`，`--app-control-radius` → `border-radius`，`--app-text-regular` → `color`
- `.wh-head .wh-mode button[aria-pressed=true]`　`--app-bg-surface` → `background`，`--app-action-primary` → `color`，`--app-elevation-soft` → `box-shadow`，`--app-font-weight-semibold` → `font-weight`
- `.wh-head strong`　`--app-font-section-title` → `font-size`
- `.wh-head span`　`--app-border` → `border-left`
- `.wh-head small`　`--app-text-secondary` → `color`
- `.wh-head b`　`--app-action-primary` → `background`，`--app-on-primary` → `color`
- `.wh-head button:hover`　`--app-bg-4` → `background`
- `一体环抱或悬浮分区或双侧导航或顶侧联动 .wh-side`　`--app-text-regular` → `color`
- `一体环抱或分色侧栏或悬浮分区或双侧导航或顶侧联动 .wh-side small`　`--app-font-label` → `font-size`
- `.wh-side button`　`--app-menu-item-height` → `min-height`，`--app-control-radius` → `border-radius`，`--app-font-body` → `font-size`
- `一体环抱或悬浮分区或顶部导航或双侧导航或顶侧联动 .wh-side button[aria-current=page]`　`--app-font-weight-semibold` → `font-weight`，`--app-bg-5` → `background`，`--app-action-primary` → `color`
- `一体环抱 .wh-frame>.wh-content`　`--wh-paper` → `background-color`，`--app-page-image` → `background-image`，`--app-border-soft` → `border`，`--wh-r` → `border-radius`
- `.wh-frame.wh-fold`　`--wh-bar` → `grid-template-rows`
- `.wh-frame .wh-head .wh-hubs button`　`--wh-bar` → `padding-block`
- `.wh-frame .wh-side .wh-list button`　`--app-space-2` → `gap`
- `.wh-frame .wh-content`　`--app-toolbar-gap` → `scroll-padding`
- `.wh-list button`　`--app-font-label` → `font-size`
- `.wh-frame .wh-hubs`　`--app-border-soft` → `border`，`--app-bg-subtle` → `background`
- `.wh-frame .wh-hubs button`　`--app-font-label` → `font-size`，`--app-text-regular` → `color`
- `.wh-frame .wh-hubs button:hover`　`--app-bg-5` → `background`
- `.wh-frame .wh-hubs button[aria-pressed=true]`　`--app-action-primary` → `color`，`--el-color-primary-light-9` → `background`，`--app-font-weight-semibold` → `font-weight`
- `.wh-frame button.wh-person`　`--app-text-primary` → `color`，`--app-bg-surface` → `background`，`--app-control-radius` → `border-radius`
- `.wh-person i`　`--app-bg-5` → `background`，`--app-action-primary` → `color`，`--app-font-weight-semibold + --app-font-body + --app-font-family` → `font`
- `.wh-person div`　`--app-font-label` → `font-size`
- `.wh-frame .wh-person small`　`--app-text-secondary` → `color`，`--app-font-caption` → `font-size`
- `.wh-frame .wh-side .wh-person`　`--app-border` → `border-top`
- `.wh-frame button.wh-person:hover`　`--app-bg-4` → `background`
- `.wh-person-pop`　`--app-border` → `border`，`--app-bg-popup` → `background`，`--app-text-primary` → `color`，`--app-dialog-radius` → `border-radius`，`--app-elevation-soft` → `box-shadow`
- `.wh-person-pop strong,.wh-person-pop button,.wh-person-pop p`　`--app-font-label` → `font-size`
- `.wh-person-pop button:hover`　`--app-bg-4` → `background`
- `@media (min-width:768px) .app-shell .app-sidebar`　`--app-sidebar-width` → `width`
- `@media (min-width:768px) .app-shell .app-sidebar .app-menu .el-menu-item.is-active`　`--el-color-primary-light-9` → `background`，`--app-action-primary` → `color`，`--app-control-radius` → `border-radius`
- `@media (min-width:768px) .app-shell .workbench-header`　`--app-header-height` → `height`
- `@media (min-width:768px) .app-shell .workspace-dock .el-segmented`　`--app-bg-subtle` → `--el-segmented-bg-color`，`--el-color-primary-light-9` → `--el-segmented-item-selected-bg-color`，`--app-action-primary` → `--el-segmented-item-selected-color`，`--app-border` → `border`
- `分色侧栏 .wh-head`　`--app-border-soft` → `border-bottom`
- `分色侧栏 .wh-side`　`--app-bg-surface` → `color`，`--wh-tint` → `background`
- `分色侧栏 .wh-side button[aria-current=page]`　`--app-font-weight-semibold` → `font-weight`
- `分色侧栏或双侧导航或顶侧联动 .wh-frame>.wh-content`　`--wh-paper` → `background-color`，`--app-page-image` → `background-image`，`--wh-r` → `border-radius`
- `悬浮分区 .wh-frame`　`--app-bg-surface + --app-bg-page` → `--wh-ground`，`--wh-ground` → `--wh-fill、background-color`，`--app-bg-page` → `--wh-paper`，`--app-text-primary + --app-action-primary` → `--wh-tint`，`--wh-side` → `grid-template-columns`，`--wh-bar` → `grid-template-rows`，`--wh-space` → `padding、gap`，`--app-page-image` → `background-image`，`--app-text-primary` → `color`，`--app-font-body + --app-line-height-body + --app-font-family` → `font`
- `悬浮分区 .wh-head,.wh-side`　`--wh-fill` → `background`，`--wh-r` → `border-radius`，`--app-elevation-soft` → `box-shadow`
- `悬浮分区 .wh-frame>.wh-content`　`--wh-paper` → `background-color`，`--app-page-image` → `background-image`，`--app-border-soft` → `border`，`--wh-r` → `border-radius`
- `悬浮分区 .wh-frame>.wh-head`　`--wh-r` → `border-radius`
- `顶部导航 .wh-frame`　`--app-bg-surface + --app-bg-page` → `--wh-ground`，`--wh-ground` → `--wh-fill、background-color`，`--app-bg-page` → `--wh-paper`，`--app-text-primary + --app-action-primary` → `--wh-tint`，`--wh-bar` → `grid-template-rows`，`--wh-space` → `padding、gap`，`--app-text-primary` → `color`，`--app-font-body + --app-line-height-body + --app-font-family` → `font`
- `顶部导航 .wh-side`　`--app-text-regular` → `color`
- `顶部导航 .wh-side small`　`--app-font-label` → `font-size`
- `顶部导航 .wh-frame>.wh-content`　`--wh-paper` → `background-color`，`--app-page-image` → `background-image`，`--wh-r` → `border-radius`
- `顶部导航 @media (min-width:768px) .app-shell .workspace-account`　`--app-header-height` → `height`
- `双侧导航 .wh-frame:not(.wh-fold)`　`--wh-rail + --wh-side` → `grid-template-columns`
- `双侧导航 .wh-frame.wh-fold`　`--wh-rail` → `grid-template-columns`
- `双侧导航 .wh-frame .wh-hubs`　`--app-bg-surface` → `background`，`--app-border-soft` → `border-right`
- `双侧导航 .wh-frame .wh-hubs button`　`--wh-small-type` → `font-size`
- `双侧导航 @media (min-width:768px) .app-shell .workbench-header .workspace-dock`　`--app-bg-surface` → `background`，`--app-border` → `border-right`
- `双侧导航 @media (min-width:768px) .app-shell .workspace-dock .el-segmented__item.is-selected`　`--el-color-primary-light-9` → `background`

</details>

## 5.5 状态色、图标与徽标

**`VIS-014`　颜色按含义分配。** 以下名称沿用第 5.3 节的 `--app-` 前缀。状态色表达业务事实，主操作色表达可操作和选中。页面主色、渐变及材质变化时，保持状态的色相含义和辅助符号。设备运行、通信、告警和数据质量各自判定。

<p class="table-caption">表 5-10 状态与视觉提示</p>

| 含义 | 前景或符号令牌 | 辅助符号与适用范围 |
|---|---|---|
| 成功、正常 | `status-healthy`，绿色 | 对勾表示动作已成功或检查通过。正常运行可用实心圆点与“运行中” |
| 警告、降级 | `status-warning`，琥珀色 | 三角叹号。用于需要关注的偏差、部分失败、数据过期或依赖缺失 |
| 错误、故障 | `status-fault`，红色 | 圆圈叉号表示明确失败，故障符号配具体故障名称。通信中断在通信项表达 |
| 信息、处理中 | `status-info`，蓝色 | 信息符号、时钟或进度指示。已受理、等待反馈和正在执行保留各自文案 |
| 未知、待核实 | `text-secondary`，中性灰 | 空心问号。证据不足时显示“未知”或“结果待核实”。需要人工核查时另加警告提示 |
| 不可用、未接入 | `status-disabled` 用于图标，`text-secondary` 用于说明 | 禁用、断开或锁形符号配原因。未部署、未接入、无权限分别说明。已知故障造成不可用时另标故障 |
| 停止、待机、未启用 | `text-secondary` 与 `bg-subtle` | 停止方形、待机符号或文字。计划停机不自动标红，异常停机另标故障 |
| 选中、当前对象 | `action-primary`、`focus-ring-color` | 用选中边缘、勾选或焦点轮廓提示操作位置，保留对象本身的告警标记 |

**组件状态映射。** Element Plus 的 `success`、`warning`、`danger` 或 `error`、`info` 分别对应正常、警告、错误、信息。

未知、待机和不可用按表 5-10 取中性令牌，不能仅因组件默认使用 `info` 就显示为蓝色。同一标识在不同业务中先辨明含义，例如活动告警按告警等级表达，活动任务按执行状态表达。

**明暗与材质。** `status-disabled` 由 `bg-surface` 与 `text-primary` 等比混合。

弱强调标签的底色采用对应的 Element Plus `light-9` 变体，边缘采用 `light-7` 变体。中性标签使用 `bg-subtle` 与 `border`。

醒目实心标签的前景依次取 `on-success`、`on-warning`、`on-danger`、`on-info`。普通文字按第 5.2 节的文字对比目标核对实际合成背景。

无法满足时使用不透明的 `bg-surface` 和 `text-primary`，在符号或边缘保留状态色。不可用原因和关键读数始终保持可读。

**`VIS-015`　图标。** 通用操作优先采用 Element Plus 同系列线性图标。风机、光伏、储能和电网等专用图标沿用相同视框比例、视觉重心和圆角端点。

自绘线性图标引用 `icon-stroke`，库内轮廓图标保持原路径。普通图标取 `icon-size`，导航取 `font-menu-icon`，辅助说明取 `help-icon-size`。

默认与悬停分别取 `icon-color`、`icon-hover-color`。状态图标沿用表 5-10，悬停不改变状态。启停、删除、覆盖和下发同时显示动作文字。

**`VIS-016`　标记的形状与强度。** 同一对象同一含义只保留一个显著标记。常态使用低强调背景，需立即关注的异常可使用实心标记。选中、悬停和处理中均不使用持续闪烁。

<p class="table-caption">表 5-11 标签、徽标与角标</p>

| 形式 | 使用条件 | 视觉参数 |
|---|---|---|
| 状态标签 | 直接回答对象处于什么状态 | 高度取 `tag-height`，字号取 `font-label`，形状取 `radius-small`，颜色见表 5-10 |
| 计数徽标（Badge） | 表示入口下需要查看或处理的数量 | 字号取 `font-caption`，数字字体取 `font-mono`，外形取 `radius-pill`，水平留白取 `space-1`。一般计数用 `action-primary` 与 `on-primary`，告警计数按范围内最高有效等级着色 |
| 圆点角标 | 只表示有新内容或有变更 | 直径取 `status-dot-size`，外形取 `radius-circle`。未保存用 `action-primary`，异常按表 5-10 着色，旁有明确说明 |
| 文字角标 | 标明草稿、只读、估算等限定信息 | 取 `font-caption`、`bg-subtle`、`text-secondary`。关系节点内边距取 `relation-badge-padding-x`，避免遮挡标题 |

计数为零时隐藏提醒徽标，统计指标仍显示真实零。未知数量不得按零处理。空间不足时可显示“99+”，在入口说明和明细中保留准确数量。未确认告警数、未读消息数与未保存修改数分别统计，禁止相加。

## 5.6 按钮外观与状态

**`VIS-017`**　按钮样式表达动作主次，风险由动作名称、危险色和确认流程共同表达。普通动作不借用成功、警告或错误色突出显示。以下令牌沿用第 5.3 节的 `--app-` 前缀。

<p class="table-caption">表 5-12 按钮样式与选用</p>

| 样式 | 适用场景 | 视觉与状态 |
|---|---|---|
| 主按钮 | 当前任务的首要动作，如查询、保存草稿、运行分析 | 实心 `action-primary` 配 `on-primary`，悬停和按下取 `brand-hover`、`brand-active` |
| 普通按钮 | 取消、重置、返回、导出及其他常用操作 | `control-bg` 配 `text-regular`，边界遵循轮廓设置。无轮廓时仍能识别按钮范围 |
| 文字按钮 | 表格行内查看、编辑、展开及局部辅助动作 | 保持文字可辨，悬停或聚焦时强化。跳转到可直接访问的目标使用链接，原地执行使用按钮 |
| 图标按钮 | 刷新、复制、缩放、全屏、收展等含义稳定的操作 | 图标见第 5.5 节，点击区域按控件尺寸保留。提供可访问名称和文字提示，切换后名称说明下一动作 |
| 危险按钮 | 删除、清空、覆盖等可能造成损失的动作 | 入口用危险文字或弱强调按钮，最终破坏性确认取 `danger-base` 与 `on-danger`，悬停和按下取 `danger-hover`、`danger-active` |

同一操作组使用相同高度、文字基线和图文间距。按钮高度、水平内边距、圆角及焦点取 `control-height`、`button-px`、`control-radius` 和 `focus-ring-color`。

加载时原位显示进度并保留宽度，禁用时可在按钮附近查明原因，不能只依靠禁用控件的悬停提示。选中态只用于可持续选择的状态，单次执行动作结束后恢复可用状态或标明下一步。

**`VIS-018`　同排控件尺寸。** 一排内的按钮、输入框、选择框、日期框及数值框共用一个尺寸档，以可见外框的上下边缘对齐。主次通过填充、轮廓和文字表现，禁止单独放大主按钮、加粗某个按钮或缩小次要按钮来腾出空间。

<p class="table-caption">表 5-13 同排控件的尺寸与间距</p>

| 项目 | 统一规则 | 标准配方示例 |
|---|---|---|
| 高度 | 普通表单与工具栏使用 `control-height`。密集表格行内操作可整组取 `--el-component-size-small`，强调触控的独立操作区可整组取 `--el-component-size-large` | 标准 32、小号 26、大号 40 像素 |
| 字体与图标 | 同档按钮共用字号、字重和行高。图标在文字前，与文字整体居中，图文间距取 `space-1`。纯图标按钮宽高相等 | 标准图标 16 像素，图文相隔 4 像素 |
| 按钮宽度 | 常规独立按钮两侧各留 `button-px`，最小宽度为本档高度的两倍。取消与保存、查询与重置等成对短按钮按组内较宽者等宽。其他具名动作按内容定宽 | 标准最小宽度 64 像素，单侧内边距 15 像素 |
| 组内与组间 | 独立按钮间用 `space-2`，不同操作组间用 `toolbar-gap`。由父容器统一留间距，不叠加相邻按钮默认外边距。连体分段项共用边界 | 组内 8 像素，组间 12 像素 |
| 混排与状态 | 文字按钮保留同档点击高度。复选框、单选框、开关保留自身图形尺寸，在控件行内垂直居中。悬停、聚焦、选中、加载和禁用均保持外框尺寸 | 标准纯图标按钮点击区为 32 像素见方 |

示例尺寸随第 5.1 节配方及第 5.2 节生成规则变化。纯图标、文字、分裂按钮箭头及连体分段项不套用独立按钮最小宽度。分段项同类短标签等宽。切换文案按两态较宽者预留空间。具名按钮文字保持单行完整，空间不足时先收纳低频动作，再将完整操作组移至下一行。窄屏底部的一对短操作可平分可用宽度，仍放不下时按原顺序纵排，禁止截断动作名称。

## 5.7 文字层级与可读性

**`VIS-019`**　同一文字角色跨页面保持一致。通用角色按表 5-14 选用，第 5.4 节明确指定的局部变体限于对应组件。

表 5-14 的字号、颜色、字重和行高分别列出 `--app-font-`、`--app-text-`、`--app-font-weight-`、`--app-line-height-` 后缀。

括号内为标准配方的字号示例，单位为像素。实际字号按第 5.2 节从缩放后的正文直接计算，保留两位小数，不逐级取整。

<p class="table-caption">表 5-14 文字角色与主题令牌</p>

| 文字角色 | 字号 | 颜色 | 字重 | 行高 |
|---|---|---|---|---|
| 当前页面标题 | `page-title`（24.67） | `primary` | `strong` | `tight` |
| 对话框主标题 | `dialog-title`（19.67） | `primary` | `semibold` | `tight` |
| 抽屉标题及内部分区标题 | `section-title`（17.56） | `primary` | `semibold` | `tight` |
| 业务区块标题 | `section-title`（17.56） | `primary` | `semibold` | `compact` |
| 卡片、面板、图表标题 | `panel-title`（15.68） | `primary` | `semibold` | `compact` |
| 正文、输入值 | `body`（14） | `regular` | `regular` | `body` |
| 抽屉详情值 | `body`（14） | `primary` | `regular` | `compact` |
| 表头 | `label`（12.50） | `secondary` | `semibold` | `compact` |
| 表格正文、页签、普通按钮 | `body`（14） | `regular` | `regular` | `compact` |
| 导航项 | `label`（12.50） | `regular` | `regular` | `compact` |
| 表单标签、次要单位 | `label`（12.50） | `secondary` | `regular` | `compact` |
| 辅助说明、来源、非关键时间 | `caption`（11.16） | `secondary` | `regular` | `body` |
| 常规指标值 | `metric`（22.03） | `primary` | `semibold` | `tight` |
| 总览核心指标值 | `metric-lg`（27.63） | `primary` | `strong` | `tight` |

- **字距与段距。** 中文和拉丁文字沿用 `font-family`，全局字距取 `letter-spacing`，标准为 0 像素。正文行高随 `leading`，标准为 1.4 倍，紧凑行高 1.35 倍，紧行高 1.2 倍。连续段落间取 `space-2`，标题与所属内容间取 `space-3`。控件高度独立于文字行高，禁止负字距挤排。
- **阅读顺序。** 页面只设一个主标题，嵌套标题依次降级。指标字号表达读数优先级。实时值与可比较数字使用 `font-mono` 和等宽数字，单位与数值基线对齐。关键时间、控制值、告警原因和错误说明至少使用正文字号。字号触及下限时仍用字重、留白和位置区分层级。
- **状态与背景。** 占位示例取 `text-muted`，只读内容保持正文可读性。选中、实心按钮、状态及图表文字分别按第 5.4 至 5.6 节及第 8.4 节取色。正文中的链接保留可辨认的非颜色线索。长段告警说明用正文色，仅强调等级和关键结论。

**`VIS-020`**　按最终合成背景核对可读性。传递必要信息的文字对比度至少 4.5∶1，辨认控件、焦点和数据所必需的非文字图形至少 3∶1。渐变、透明材质、选中行和悬停背景均取文字或图形覆盖范围内的最低值。未达标时优先增强承载面遮蔽或调整语义前景色，保留状态含义。第 5.2 节的配色生成目标不代替实际渲染检查。

---

# 6. 组件使用与组合规范

## 6.1 组件体系与选用原则

先确定用户要查看或改变的对象，再选择适合比较、定位或编辑的组件。同一任务在不同工作区沿用相同的对象名称、选择方式和操作范围。区域位置及滚动见第 4 章，组件外观见第 5 章。

<p class="table-caption">表 6-1 组件分类与使用范围</p>

| 类别 | 使用范围 | 典型组件 |
|---|---|---|
| 基础组件 | 沿用 Element Plus 的标准控件及其键盘操作、焦点和禁用行为。单个控件能表达完整含义时直接使用 | 按钮、输入框、选择器、表格、标签页、抽屉 |
| 复合组件 | 统一多个控件共同完成一项任务时的内容、主次关系和操作范围 | 查询区、列表工具栏、批量编辑器、详情面板 |
| 业务组件 | 同一类业务对象跨页使用时，保留识别对象和判断状态所需的信息。各页专属字段见第 9 章 | 设备范围选择器、测点选择器、设备状态卡、控制节点 |

组合模式规定组件之间的关系。高频且行为一致的组合按第 6.11 节封装复用，页面只配置任务差异。

## 6.2 内容容器

页头标识当前页面，面板组织一组相关内容，卡片概括一个可独立识别的对象。页头与面板分别沿用 `WorkbenchHeader`、`WorkbenchPanel` 的标题、说明和操作区结构。紧凑显示时优先省去重复说明，保留对象名称、关键状态和主要操作。

<p class="table-caption">表 6-2 内容组织方式</p>

| 阅读任务 | 容器 | 内容层级 |
|---|---|---|
| 扫视同类设备，发现异常 | 卡片组 | 同类卡片的名称、状态和关键读数位置一致。异常说明靠近对应状态，完整参数放入详情 |
| 核对一个对象的属性 | 描述列表 | 按业务关系分组，标签和值成对排列。长地址、版本摘要等可展开或复制 |
| 比较多个对象的同一属性 | 表格 | 每行一个对象，同一属性使用同一列。需逐列比较时直接展示表格 |
| 查看一组相关内容 | 面板或标题分组 | 已有明确标题和边界时，内部用小标题、间距或分隔线分组，避免逐层套卡片 |
| 偶尔查看次要信息 | 折叠区 | 摘要说明折叠内容。影响当前操作的异常、未解决的校验错误在收起时仍有提示 |

同一区域只突出当前任务最重要的信息。监控卡片突出异常和关键读数，编辑面板突出待改字段和提交动作。标题、标签与正文避免重复显示同一状态。

## 6.3 导航与对象选择

**`CMP-002`**　切换任务、选择对象和比较对象分别处理。任务入口沿用表 3-1，设备、测点、分组和时间范围作为任务条件。

<p class="table-caption">表 6-3 任务与对象的选用规则</p>

| 场景 | 组件 | 组合要求 |
|---|---|---|
| 同一页面切换并列任务 | 标签页 | 标签使用稳定的任务名称。共用条件放在标签内容之外，专属条件放在对应内容内 |
| 同一份数据并排比较多种分析方法 | 工具菜单与工具卡片 | 菜单用于添加方法，各卡片独立展示方法、参数和结果，共用样本范围只显示一次 |
| 持续浏览具有明确父子关系的目录 | 树形目录与详情区 | 展开用于查看下级，当前节点决定详情对象，复选框决定批量范围。三者分别表达 |
| 在表单内选择一个层级对象 | 级联选择器或树形选择器 | 按已知路径逐级定位用级联选择器，需要搜索或跨分支选择用树形选择器。重名项补充上级路径 |
| 从大量同类对象中按属性筛选 | 可搜索选择器或选择表格 | 只需名称和标识时用选择器。需要对照机型、位置、状态等多列信息时用表格 |
| 追踪多对多引用或数据流向 | 关系图或流程图与详情区 | 通过节点定位对象，通过连线识别关系。任务管理的关联设备和输出目标保留各自身份 |

树形目录支持勾选时，父项应明确表示“仅本项”或“包含下级”。同一测点可属于多个分组，按分组浏览时保留其归属，汇总已选测点时按测点标识去重。

## 6.4 查询与操作

查询区说明结果包含哪些对象，工具栏说明可以对哪些对象执行操作。简单查询可与工具栏同排，两组控件分别成组。常用条件直接展示，收起的条件仍在生效时，保留条件摘要和清除入口。重置条件保留风场及权限范围。

**`CMP-001`**　按钮名称写明动作，作用对象不清楚时补全对象或范围。每个独立任务区最多一个主按钮，无明确主动作时使用普通按钮。模态任务打开后，背景操作不可执行。其他常用操作直接可见，低频操作可收入“更多”。纯图标按钮提供可访问名称和文字提示。删除、覆盖、下发与日常查看操作分开排列。

<p class="table-caption">表 6-4 操作入口与作用范围</p>

| 作用范围 | 操作入口 | 示例 |
|---|---|---|
| 当前页面或整份草稿 | 页头操作区 | 全局参数、变更对比、保存草稿 |
| 当前面板或完整查询结果 | 面板工具栏 | 导出查询结果、添加工具 |
| 已勾选对象 | 列表批量操作区 | 已选测点数、批量修改、取消选择 |
| 单个对象 | 行操作、卡片操作或详情操作区 | 编辑用户、查看设备详情 |
| 单个字段 | 字段旁的辅助操作 | 复制数据库摘要、选择测点 |

导出范围存在多种可能时，明确写出“导出本页”“导出查询结果”或“导出已选项”。列表末尾的加号用于新增同类对象，提供“新增用户”等明确提示，避免在同一列表重复设置等效入口。

**`CMP-010`　控件分组。** 先按作用范围分区，再按任务顺序排列，最后按使用频率决定直接显示或收纳。共用对象和范围在前，决定其他选项的条件先于依赖项。组内用紧凑间距，组间用 `toolbar-gap` 和必要的分隔线。仅有一组时不加空标题或分隔线。

- **查询组。** 依次放置范围、关键词、常用筛选、更多条件、查询和重置。即时筛选不再放等效的查询按钮。收起条件后仍显示生效数量，允许逐项清除或一次重置。
- **结果工具组。** 左侧显示结果数、选择数和批量动作，右侧为新增、导入导出、刷新和视图设置。已有表尾新增入口时不重复放置新增按钮。未勾选时批量按钮保留位置并禁用，勾选后不挤动其他控件。
- **模式切换组。** 互斥的视图、量程或周期使用单选组或分段控件，可同时启用的选项使用复选组。按钮组只组合目的相同的动作。分裂按钮的主区执行稳定的默认动作，箭头只展开备选项，危险动作不得作为默认项。
- **编辑与确认组。** 先列取消或返回，再列主要提交动作，整体靠操作区末端对齐。删除等破坏性动作与保存分隔。窄屏优先保留主动作和取消，表单标签随字段整组移动，键盘顺序与视觉顺序一致。
- **重复字段组。** 连续参数按对象、算法或用途分组，同组标签与输入起点对齐，单位靠近输入值。多选内容过长时保留首个可辨项和其余数量，允许展开检查、删除单项和清空。批量编辑的“保持不变”与“清空”分开。

## 6.5 数据列表

**`CMP-006`**　多对象逐列核对用表格，只需按名称定位或按时间浏览简短记录时用列表。表格按选择、对象标识、业务字段、状态、行操作组织，按需省略无关列。分页器与结果总数归属同一张表。

- **识别对象。** 名称不足以区分对象时补充编号或所属设备。有行操作的表格必须将操作列固定在最右侧。宽表在左侧保留最小可辨身份，确保水平滚动后仍能核对按钮所属对象。
- **对齐比较。** 文本左对齐，可比较的数值按列右对齐。同列共用单位时放在列标题，量纲不一致时随值标明。状态标签保持稳定位置，普通字段用文本。
- **查看长值。** 按表 4-4 缩略，按第 7.7 节查看完整内容。提交前可直接核对完整对象标识。
- **区分选择。** 当前行用于查看详情，勾选行用于批量操作。表头全选明确范围，跨页选择显示累计数量及清除入口。行内按钮与复选框各自独立。
- **选择编辑方式。** 少量独立字段可行内编辑。字段存在依赖、需要对照原值或涉及多组参数时使用独立编辑区。只读列表不留空操作列。

### 6.5.1 列宽、表头与固定操作

**`CMP-011`**　表头文字一律单行显示，分组表头的每一级均不得折行。最小列宽包含标题、单位、排序箭头、筛选入口和内边距。先采用无歧义的短标题，仍不足时增加列宽。禁止隐藏排序方向、筛选状态或必要单位来压缩列宽。

选择列、序号、状态及行操作列按其实际内容留宽，名称和说明列分配剩余空间。列宽依据当前主题与字段性质确定，翻页或实时刷新不按当页最长值反复改变列宽。列宽之和超出可用宽度时，非固定列在表体内水平滚动，表头与合计行同步移动，操作列始终贴右可见。

行内常用动作按查看、编辑、其他业务动作排列，删除单独分隔。空间不足时按低频优先收入“更多”，至少固定保留操作入口。菜单展开时可核对目标对象。启停、下发和删除等动作保留文字，不得缩成含义不明的单个符号。极窄视图可把左侧长名称缩为短编号，保留可滚动数据区和右侧操作列。

窄屏固定区挤占数据列时，先将行操作收为带对象名称的“更多”菜单，保留最右侧入口。左侧仅固定最短可辨标识，至少为一列业务数据留出可读宽度。仍不足时以单条详情补充核对，禁止左右固定区重叠。

固定区使用与当前行状态一致的遮蔽底色，滚动内容不可透出。表头纵向固定，水平滚动条单独占位，位于最后一行下方、分页器上方。滚动条不得盖住单元格或表尾新增入口。键盘聚焦滚动区内的单元格时，目标内容应完全移出固定列的遮挡范围。

### 6.5.2 搜索、筛选与排序

**`CMP-012`**　所有业务数据表格统一提供关键词搜索、字段筛选和排序。只读表、抽屉内表、变更对照表和单页短表同样具备这三项能力。紧凑区域可合并为一个有名称的查询入口，当前条件与排序方向仍可识别。描述列表、表单字段对齐和图例不属于数据表格。

搜索框说明可查字段，默认检索对象名称、标识及可检索的业务文本，忽略首尾空白。分类与状态使用选项筛选，数值和时间使用注明单位及边界的范围筛选。默认同字段多选取并集，不同字段及关键词之间取交集。搜索与筛选作用于授权范围内的完整结果，再排序、分页。仅取得部分记录时由数据服务完成全量处理，不得将当前页结果冒充全部结果。

可排序的业务列表头提供升序、降序、恢复默认顺序三态。默认单列排序。数值按实际值、时间按实际时刻、枚举按明确的业务次序排列，同值按稳定标识确定先后，空值置后。选择、序号及操作列不参与排序或字段筛选。重置恢复初始排序和筛选，不改变风场、权限及显式指定的业务对象。

### 6.5.3 分页与页容量

**`CMP-013`**　分页区位于表体之外，左侧显示结果总数和当前记录范围，右侧依次提供每页条数、上一页、页码、下一页和跳页。多页时保留首页、末页及当前页附近页码，中间用省略号收纳。窄屏保留总数、上一页、当前页与总页数、下一页，页容量及跳页可收入分页菜单。

末尾表格默认采用“自动”，按可见表体能容纳的完整行数确定页容量，最少一行、最多一百行。测量使用实际主题行高。展开行和临时编辑区占用表体滚动空间，不参与反复计算页容量。标准固定档为每页 20、50、100 条。手动选定后保持条数，超出可视高度时表体纵向滚动。服务存在更低上限时只开放支持的档位并注明限制。

调整页容量或改变视口后，原页首条仍有效的记录应落在新页内。查询范围变化回到首页，删除末页最后一条后回退到最近有效页。空结果显示零条，不出现虚假起止序号。仅一页时收起无效翻页操作，保留统计及页容量入口。自动模式提前保留稳定页脚高度，避免反复出现和隐藏分页器。

持续追加且总量未知的记录以时间窗口或游标分段，显示已载入数量、时间范围和前后段入口。禁止虚构总页数，搜索、筛选与排序仍覆盖明确的查询范围。

## 6.6 表单与参数编辑

字段按用户做决定的顺序分组。先列对象与适用范围，再列决定后续选项的类型或算法，最后列相关参数。字段标签始终可见，注明必填条件、单位、取值限制和必要的依赖说明。错误提示紧邻字段。只读值采用可核对的文本，暂不可编辑的字段说明原因。

<p class="table-caption">表 6-5 输入控件选用</p>

| 输入任务 | 推荐控件 | 使用要求 |
|---|---|---|
| 从少量互斥项中选择 | 单选组、分段控件 | 需要比较选项说明时用单选组，简短的视图切换可用分段控件 |
| 选择一个或多个候选值 | 选择器、复选组 | 大量候选项支持检索，多选保留已选数量和明细入口 |
| 录入工程参数 | 数值输入框 | 显示单位和允许范围。滑块用于辅助调节，保留精确输入方式 |
| 设置二元选项 | 开关、复选框 | 明确即时生效或随表单保存。设备启停、功率下发使用具名操作按钮 |
| 核对参数变化 | 对照表 | 同行列出参数、基准值、草稿值和单位，标明基准版本或来源 |

### 6.6.1 字段排列与宽度分配

**`CMP-016`**　以表单所在容器的可用宽度确定列数。抽屉及需按顺序判断的编辑任务默认单列。宽面板内同组独立字段默认两列。仅当同类短参数需要并排比较且都能完整显示时采用三列。长名称、路径、备注、多行输入和复杂多选可独占整行。末行单个普通字段沿用原列宽。

- **标签与对齐。** 默认标签在上、控件在下，标签与控件间取 `space-1`，列间取 `toolbar-gap`，相邻字段行之间在提示区之外留 `space-3`。同排共用标签行、控件行和提示行。长标签换行时整排按最高标签对齐，禁止用整块字段的底边对齐输入框。同行查询按钮对齐输入框外框。
- **紧凑表单。** 标签短且稳定时可整组采用左侧标签，按组内最长标签含必填标记统一列宽，文字靠近控件端对齐。空间不足时整组切换为顶部标签。一个字段组内不混用两种标签位置。
- **宽度分配。** 同列输入框和选择框填满列宽。查询区先保留操作组、日期范围和枚举字段所需宽度，关键词框承接余量。宽度核算包含符号位、小数位、单位、前后缀、清除按钮、步进按钮和下拉箭头。清除按钮出现时不得压住输入末尾。
- **成对字段。** 起止时间、上下限按阅读顺序相邻等宽，各自有明确名称。折行时优先整组移动，仍不足时依次纵排并保留配对关系。单位选择与对应数值紧邻，切换单位同步换算数值、精度和上下限，无法可靠换算时要求重新录入。
- **收缩与扩展。** 以最长必要内容和操作区均能显示为保留当前列数的条件。不足时逐级减列，不缩小局部字号或压扁控件。新增、删除重复行时保留其他行的内容和身份，焦点移至新增行首字段或删除位置相邻行的对应操作。

### 6.6.2 提示、输入与校验

**`CMP-017`**　标签回答填写什么，常驻说明给出业务约束，占位文字仅提供输入示例，错误提示说明怎样修正。四者与字段建立可访问关联。必填标记统一置于标签前并说明含义。条件必填随上游选项同时更新标记、说明和校验。

- **输入前。** 单位、允许范围、边界是否包含、精度及生效条件在需要时持续可见。示例以“例”引出，不充当已填值。帮助图标只承载扩展解释，支持键盘和触屏打开。密码编辑明确说明留空是否保持原值。
- **输入中。** 允许负号、小数点和中文输入法组合等中间状态。不得在每次按键时强制补零、自动夹到边界或移动光标。字符受限时显示已用与上限。超限粘贴、精度损失或格式错误须明确指出，禁止静默截断或舍入后提交。
- **校验时。** 首次离开已编辑字段、选择完成或提交时检查，错误出现后随修正更新。跨字段约束在关联值齐备后核对。错误写明字段和可行范围，如“结束时间须晚于开始时间”。异步校验只接纳当前对象及最新输入的结果。
- **提示位置。** 输入框下方预留一行反馈位，间距取 `space-1`。同排按最大预留高度对齐。错误可替换辅助示例，关键限制和单位保持可见。长原因在原位给出可操作摘要并可展开浮层。校验不新增占高行，不只用红色边框表达失败。
- **提交时。** 展开首个错误所在页签或折叠区并定位字段，避免被固定页头或提交栏遮挡。保留其他输入。多项错误可从固定摘要逐项定位。回车在查询区执行查询，在多行输入中换行，在候选列表中只选择当前项，不得连带提交或触发控制。

### 6.6.3 候选项与选择结果

**`CMP-018`**　选择框区分未选择、加载中、无候选、搜索无匹配、读取失败和已选项失效。无匹配可清除搜索词，失败可重试。下拉面板至少容纳触发器宽度并受可见边界约束，必要时向上展开、内部滚动。长选项允许展开查看完整名称，同名对象同时给出所属范围和唯一标识。

选择按稳定标识保存，刷新、排序或检索不改变已选对象。多选菜单区分“全选当前结果”与“全选全部授权对象”，明确数量。清除搜索词不清除已选项。选项失效时说明原因，在授权范围内保留可核对信息，不自动替换为第一项。仅可选字段提供直接清空入口，必填字段允许重新选择。

**批量修改测点。** 编辑区顶部显示已选数量及是否包含其他页。所属测点集默认保持不变，选择新集合后显示目标集合。所属分组提供保持不变、追加、移除、替换和清空全部。替换时必须选定目标组，清空全部单独选择。提交区列出待改字段及影响范围，提示分组成员变化对引用任务选点的影响。确认与失败处理见 `INT-003`。

## 6.7 详情与浮层

**`CMP-003`**　根据用户是否需要持续对照原内容、是否需要中断当前任务选择容器。

<p class="table-caption">表 6-6 详情与浮层选用</p>

| 使用场景 | 容器 | 必要内容 |
|---|---|---|
| 连续切换对象，反复对照列表或画布 | 常驻详情面板 | 当前对象、关键属性和局部操作。原列表或画布保持可用 |
| 临时查看详情或集中编辑一个对象 | 右侧抽屉 | 标题标明对象与任务，正文分组，提交动作归属当前编辑内容 |
| 完成独立的短任务 | 对话框 | 单一任务标题、必要字段和明确的完成动作，如新增用户 |
| 确认删除、覆盖或下发 | 确认框 | 受影响对象、范围、关键变化和后果。确认按钮写明“替换分组”等具体动作 |
| 补充简短说明或显示完整文本 | 文字提示或气泡卡片 | 简短说明用文字提示，有复制等局部操作时用气泡卡片。关键告警和操作限制常驻显示 |

**`CMP-008`**　需要继续操作背景时采用非模态面板，需要先完成决定时采用模态容器。模态容器限制背景操作，提供明确关闭或取消入口。桌面 AI 助理允许参照正文，点击外部可收起，手机端占满屏幕，关闭后返回原任务。

抽屉内需要继续编辑关联对象时，优先在当前容器切换内容或展开分组，保留返回入口。避免连续叠加同级抽屉。控制参数的节点编辑与整份草稿保存应明确各自范围。

## 6.8 状态与反馈

**`CMP-004`**　持续状态跟随对象，待处理问题保留在受影响区域的固定状态位，即时消息反馈单次动作。状态以文字或可辨认的图标辅助颜色表达。提示框、表格溢出提示和趋势提示沿用第 5 章主题，禁止纯黑底，移出后及时消失。

<p class="table-caption">表 6-7 信息状态与承载组件</p>

| 状态 | 承载组件 | 显示内容 |
|---|---|---|
| 首次加载 | 骨架或局部加载占位 | 保留页面结构，标明正在加载的区域 |
| 尚无对象 | 空状态 | 说明缺少的对象，有权限时提供创建或配置入口 |
| 缺少配置 | 内容区或相关控件旁的常驻提示 | 写明缺失对象、操作与实际菜单路径，提供直达入口。避免错误弹窗和反复通知 |
| 查询无匹配项 | 结果区空状态 | 保留查询条件，提供调整条件的入口 |
| 服务未接入 | 区域说明或常驻提示 | 标明缺少的能力及当前可用范围 |
| 请求失败或数据过期 | 局部告警与恢复入口 | 说明受影响对象、原因及恢复方式。保留旧值时标明时效 |
| 部分完成或结果待核实 | 结果摘要与明细 | 分列成功、失败和待确认对象，保留核查入口 |

**`CMP-005`**　只有成功取得结果后才能显示“无匹配记录”。请求失败、未接入和缺测均不得显示成零值或“无故障”。单个面板异常时，其余可用区域保留原内容。刷新和恢复见第 7.3 节。

**配置前置条件。** 先读取当前工作库、风场及所需的关联对象。检查期间显示加载状态，确认缺项后仅暂停依赖该项的查询或写操作。提示随对象和工作库变化重新计算，切回时自动复核。多个必填对象缺失时逐项说明，先引导用户完成可操作的上游步骤。跳转仍须保护未保存内容。

例如，当前风场还没有设备分组和实例时，在设备总览提示“当前风场尚无设备实例，请先创建设备分组，再添加设备实例”，链接到“基本配置 → 配置关系图 → 设备分组”。

没有部署应用时，运行日志仍允许查询历史记录。没有命中数据、服务未就绪与配置缺失分别呈现。读取失败、文件损坏、无权访问或操作失败须保留真实原因和适用的恢复操作，不能据此判定记录为零。

**`CMP-009`　标记归属。** 入口徽标回答“有多少项待处理”，状态标签回答“当前是什么状态”，角标提示对象的附加属性。点击带徽标的入口应能定位到相同统计范围的明细。打开页面不清除未保存或未确认标记。位置见第 4.4 节，外观见第 5.5 节，更新时机见第 7 章。

**`CMP-014`　反馈载体。** 同一事件只选择一种主动提醒。消息表达一次动作的结果，告警随对象保留，确认框只在需要决定是否继续时出现。全部遵循 `LAY-012`。

- **即时消息（Message）。** 复制成功、普通保存成功、无风险操作失败等短反馈在当前任务上方居中浮现。信息和成功默认停留 3 秒，警告和错误默认停留 5 秒。悬停或键盘聚焦时暂停消失，移开后继续。需要修正或追查的问题同时在原对象留下状态。
- **异步通知（Notification）。** 跨面板任务完成、批处理部分失败或后台结果到达时，在顶栏下方靠右显示对象、动作、结果和明细入口。移动端与即时消息共用顶部区域。需处理的通知可手动关闭，关闭只收起提醒。
- **常驻提示（Alert）。** 权限不足、未接入、通信中断、数据过期和待核实结果使用固定状态位或替换原内容区。已有数据时保留其时效标记。运行中不得在页头或表格上方动态增加提示条。
- **字段校验。** 错误优先显示在字段预留位置，空间不足时提供完整说明。多处错误可在固定摘要位置显示数量并定位首项。禁止每个字段分别弹窗或用短消息代替校验说明。
- **现场告警。** 首次出现时突出对象、等级和发生时间。持续期间保留标记与明细，恢复和确认分别更新。刷新不重复弹窗，关闭提醒不等于确认告警。多条同时出现时按等级及时间汇总，最高等级优先可见。
- **阻断式确认（MessageBox 或 Dialog）。** 仅用于第 7.8 节规定的决策。确认内容较长、需要检查清单或输入参数时采用完整对话框。已有确认区包含全部必要信息时只确认一次。

## 6.9 工业业务组件

**`CMP-007`**　设备卡片和图节点优先展示对象身份、当前状态与关键摘要。只读、可编辑、尚未配置及缺少上游条件分别表达。状态说明与操作入口分开，无法操作时就近说明原因。

<p class="table-caption">表 6-8 跨页面业务组件</p>

| 组件 | 共同内容 | 使用要求 |
|---|---|---|
| 设备范围选择器 | 所属风场、设备名称与标识、已选范围 | 区分单台、指定多台与当前范围全部设备。重名时显示可区分的标识 |
| 测点选择器 | 所属设备、测点名称、标识、单位 | 支持按适用的测点集或分组查找。跨设备同名测点在选中摘要和图例中保留设备标识 |
| 设备状态卡 | 设备身份、运行状态、通信状态、关键读数 | 同类设备按相同顺序呈现。通信中断时显示时效提示，历史读数与当前有效值有明确区别 |
| 部署主机卡 | 主机名、地址、通信与资源摘要、所属模块 | 模块摘要保留名称与状态，详细信息按需展开。主机失联时所属模块标为不可达 |
| 控制节点 | 节点名、算法或内置规则、配置摘要、依赖条件 | 可配置节点显示设置入口。缺少上游时指出所需对象，内置规则保持只读 |
| 控制操作区 | 控制对象、当前反馈、目标值或动作、操作条件、执行结果 | 当前实测值与待发目标分列，结果区能分别容纳请求受理、执行反馈和现场状态 |

**状态并列。** 运行、通信、告警、数据质量、控制权限和配置进度分别描述不同事实。摘要优先显示影响当前判断的状态，其余信息放在详情中。若两个状态同时影响操作，应同时显示，避免一个标签覆盖另一项信息。

例如，风机最后一次有效反馈为“运行中”，随后通信中断。卡片突出“通信中断”，将原读数标为上次有效值并注明时间。详情可列出“上次运行状态：运行中”和控制不可用的原因。当前运行状态未知，不能据此判定停机。

**变更与生效。** 控制参数编辑区标明基准值、草稿值和未保存项。项目设定分别显示工作库版本、推送版本和模块确认情况。保存草稿或推送成功后，现场生效状态仍以相应反馈为准。各类时间与数据含义见第 8 章。

## 6.10 典型组件组合模式

按主要任务选用组合。监控页可在详情中使用数据列表，图形工作区可在抽屉中使用参数编辑器。嵌入区域沿用当前对象，保留自身的操作范围。页面布局模板切换不改变这些关系。

<p class="table-caption">表 6-9 典型任务与组件组合</p>

| 模式 | 组件组合 | 典型应用 |
|---|---|---|
| 数据管理 | 查询区、列表工具栏、数据表格、分页区、编辑容器 | 用户管理用短表单新增账号。测点管理提供勾选、批量编辑和影响摘要 |
| 数据查询 | 条件区、结果摘要、结果列表、分页或时间范围、按需详情 | 操作审计按人员与动作查询，数据审计按数据对象追溯。详情保留记录身份 |
| 对象浏览 | 目录或对象列表、当前对象摘要、常驻详情面板 | 按设备查阅测点时，目录定位设备，列表展示测点，详情区标明当前测点 |
| 实时监控 | 范围选择、状态摘要、关键读数、趋势与详情 | 设备总览用状态卡定位单机，单机详情关联测点与趋势。实时波形共用观察范围 |
| 参数配置 | 对象与版本、分组表单、变更对照、提交区 | 控制参数按算法组织字段，变更对照覆盖整份草稿，保存入口标明范围 |
| 图形工作区 | 操作栏、画布、节点、按需详情面板或抽屉 | 服务链路核对上下游，配置关系图维护引用，控制流程图编辑节点参数 |

以控制参数页为例，页头提供全局参数、变更对比和保存草稿，画布用于定位节点，右侧抽屉只展示当前节点的算法、依赖和参数。节点修改汇入草稿，整份草稿的未保存数量在页头显示。关闭抽屉后仍能识别修改涉及的节点。

## 6.11 公共控件组合

**`CMP-015`**　下列组合由公共组件统一实现。需要相同行为时直接复用。已有公共组件能承载的内容优先扩展其配置或内容区。业务对象和字段不同不构成复制一份组件的理由。

<p class="table-caption">表 6-10 公共控件组合及页面配置范围</p>

| 组合 | 统一封装的结构与行为 | 页面提供的差异 |
|---|---|---|
| 页头与面板 | 沿用 `WorkbenchHeader` 与 `WorkbenchPanel`，统一标题、对象、状态、操作位置及紧凑显示 | 标题、对象摘要、局部内容与可用动作 |
| 查询工具栏 | 关键词、字段筛选、条件摘要、展开、查询、重置、批量动作及窄屏收纳 | 检索字段、允许条件、默认值、查询时机 |
| 业务数据表格 | 组合查询工具栏、表头、选择、列宽、固定操作列、滚动、空状态、页容量及分页器 | 稳定行标识、字段与单位、排序依据、数据获取、操作及权限 |
| 行操作与确认 | 统一动作顺序、禁用原因、更多菜单、目标摘要、确认及防重复提交 | 动作名称、适用条件、影响范围、后果及执行方式 |
| 编辑表单与详情容器 | 统一标题、分组、校验位置、首错定位、底部操作、未保存保护及焦点恢复 | 对象、字段依赖、校验规则、版本与提交内容 |
| 对象与时间范围选择 | 联动设备、测点和时段，统一去重、范围摘要、失效处理及清除 | 候选范围、层级、单选或多选、允许时间与粒度 |
| 状态与消息反馈 | 统一状态图标、标签、徽标、浮层位置、去重、计时、明细入口及辅助技术播报 | 状态含义、对象、事件标识、等级、原因和恢复动作 |
| 趋势与画布工具 | 趋势复用共享时间轴、游标与读数。画布复用缩放、平移、适应和全屏控件 | 信号、量纲、时间范围、图节点、关系和业务标记 |

同一张表只保留一套查询状态、分页状态与已选对象集合。页内、抽屉和对话框使用同一组合的不同显示密度。多张表共用条件时由共同区域管理范围，各表保留独立排序与分页。改变单表条件不得影响其他表。

---

# 7. 通用交互规范

用户发起操作前应能核对对象和范围，执行期间应能判断进度，结束后应能查明结果。查询、编辑和控制可以同时发生，页面分别保留已查询的条件、正在编辑的内容和已发出的请求，避免相互覆盖。

**`INT-013`　反馈跟随操作范围。** 字段错误在字段旁说明，局部请求在对应面板反馈，跨页仍需跟踪的任务在原任务入口保留进度与结果。一次动作只发出一次完成提示。部分成功、待核实和仍需处理的问题保留明细入口。颜色、符号与徽标见第 5.5 节。

## 7.1 查询、选择与返回

**`INT-001`　应用查询条件。** 简单的本地筛选随选择更新。历史数据查询等需要组合设备、测点和时间范围的任务，先设置条件，再执行“查询”。若修改条件后仍保留上次结果，应标明原范围和“条件已变化，需重新查询”。重新查询成功前，不能按新条件下载旧结果。

<p class="table-caption">表 7-1 浏览操作与选择范围</p>

| 操作 | 结果与位置 | 已选对象 |
|---|---|---|
| 更换筛选条件或重置 | 回到首个有效页。重置仍受当前风场和权限限制 | 按对象标识取原勾选与新结果的交集。若有移出，显示移出数和剩余数。无法核实时暂停批量提交 |
| 排序或翻页 | 排序作用于当前条件下的完整结果集。翻页保留筛选和排序 | 按对象标识保留勾选，显示跨页累计数量 |
| 全选或取消全选 | 表头操作作用于本页。需要选中全部查询结果时另设明确入口，标明数量 | 区分“取消本页选择”和“清除全部选择”。全选查询结果时固定选择时的范围，新到记录不自动加入。无法固定时只开放本页全选 |
| 打开并关闭详情 | 保留来源页、滚动位置和筛选条件。图形工作区保留缩放和平移位置 | 恢复原行或节点的焦点，查看详情不改变批量勾选 |

**`INT-007`　返回原对象。** 原对象已删除或不再可见时，取消失效选择，提示原因。焦点回到邻近可用行或所在区域。即使原位置出现新对象，也不得沿用上一个对象的编辑或控制动作。

**`INT-014`　区分浏览和执行。** 点击行或节点更新详情，勾选只改变批量范围，点击行内动作只作用于该行。列表刷新、图上拖动、框选及缩放结束时不得误开详情或触发动作。查看详情期间按原标识更新内容，不随排序自动切换对象。

**`INT-008`　处理先后返回的请求。** 快速切换对象或连续查询时，标题、正文、加载状态和错误提示均以当前范围内最近一次查询为准。先查甲机组再查乙机组，即使甲的响应最后到达，也不能覆盖乙的曲线或结束乙的加载提示。已经发出的写入请求按原对象跟踪，见第 7.6 节。

## 7.2 编辑、取消与提交

**`INT-002`　校验与提交。** 提交时先校验。错误位于其他标签或折叠区时，打开对应区域并定位首个错误，保留其余输入。提交期间显示正在执行的动作，阻止相同操作重复提交。明确失败后保留可修正的内容。结果未知时先核查原请求。

**`INT-004`　区分修改范围。** 变更对比注明基准版本或来源。取消只放弃当前编辑范围内尚未提交的修改。即将离开页面、切换风场或关闭编辑区时，若会丢失修改，提供“继续编辑”和“放弃修改”。具备保存条件时同时提供明确的保存动作，保存失败仍停留在原任务。

<p class="table-caption">表 7-2 控制参数的编辑与保存</p>

| 用户操作 | 页面响应 | 保留的内容 |
|---|---|---|
| 修改节点参数后取消 | 放弃本次打开抽屉后所作的修改 | 打开前的节点值及其他节点的待保存修改 |
| 将节点修改应用到草稿 | 更新节点摘要和变更对比，标出未保存单元 | 当前风场的待保存修改。多次修改同一节点只计一次 |
| 将参数改回已保存值 | 移除该参数的未保存标记。节点已无其他改动时取消节点标记 | 与初始配置仍有差异的已保存值继续出现在变更对比中 |
| 保存整份草稿 | 成功后更新已保存值，失败时保留待保存项和原因 | 草稿归属当前风场，现场控制状态不随保存改变 |

**变更计数。** 页头“保存草稿”旁显示含未保存修改的编辑单元数，每个节点和全局参数各按一个单元计入并在明细列出。数量大于零时可由“变更对比”定位相应参数。单个节点仅用角标提示有改动，避免把字段数与节点数混在一起。只有本次保存得到确认的内容才清除标记，提交期间产生的新改动继续保留。

**`INT-006`　权限与前置条件。** 进入编辑时说明不可操作的原因。提交前重新核对对象、权限和依赖条件，实际写入以服务端授权结果为准。若工作库版本已变，暂停覆盖，允许核对最新值与本次修改后重新决定。

## 7.3 实时刷新与异常恢复

**`INT-005`**　实时监控默认每秒自动刷新。页头刷新信息只显示含日期的刷新时间。手动刷新沿用当前对象和范围。页面刷新时间、数据源时间和最后成功更新时间按第 8 章分别表达。

<p class="table-caption">表 7-3 实时更新期间的页面响应</p>

| 情形 | 页面响应 |
|---|---|
| 首次进入 | 仅在等待数据的区域显示加载占位。有数据后就地更新，避免每秒遮罩或重绘整个页面 |
| 浏览、勾选或查看详情 | 更新读数和状态，保留焦点、滚动位置与选择。实时排序可能使目标移位时，操作期间保持目标位置，提示有新排序可用 |
| 编辑参数或核对控制目标 | 现场反馈继续更新，输入值保持不变。若变化影响操作条件，标出差异并在执行前重新核对 |
| 部分数据源中断 | 仅标记受影响对象，保留最后成功时间。无有效值时显示缺失状态，其他区域继续更新 |
| 连接恢复 | 取得当前对象的新有效数据后解除过期标识。重新核对可用操作，不自动提交中断前的编辑或控制动作 |

**`INT-015`　查看历史片段。** 实时趋势默认跟随最新样本。向过去平移、框选时间段或固定游标时保留当前窗口，显示“已暂停跟随”和“回到实时”。后台采集及告警提示继续更新。解除固定后若窗口仍在历史时段，保留该时段。选择“回到实时”才将窗口移至最新样本。切换主题、全屏或调整图高不重置时间范围。

**`INT-010`**　连续失败时在原区域更新同一条提示，避免每秒重复弹窗或抢占焦点。重试失败不推进最后成功时间。连接已恢复但数据仍过期时，分别标明通信状态和数据时效。

## 7.4 导航、风场切换与跨页操作

<p class="table-caption">表 7-4 导航与任务恢复</p>

| 入口 | 交互规则 |
|---|---|
| 工作区 | `NAV-001`　首次进入采用默认页。同一会话再次进入时，优先恢复仍可用的上次页面 |
| 启动与无风场 | `NAV-002`　配置读取期间显示加载状态。确认无风场后仅开放基本配置、系统诊断、用户管理和操作审计。基本配置进入项目设定，配置关系图暂不可用 |
| 页面与直接地址 | `NAV-004`、`NAV-005`　沿用表 3-1 的名称和层级。可直接访问的子任务与地址同步，共用所属页面的侧栏选中项。地址不随数据来源变化。直接访问与菜单进入执行相同的权限和前置条件检查 |
| AI 助理 | `NAV-006`　在当前工作区打开。预设问题显示预设答复，自由提问在模型未接入时明确提示。关闭后恢复原任务和焦点 |
| 分析工具与任务管理 | `NAV-009`　添加工具保留已有工具卡。选择任务节点时同步当前任务和地址，重新打开时核对所属风场 |

**`NAV-003`　切换风场。** 切换前先处理可能丢失的修改。取消切换时保留原风场和原任务。切换期间暂停原页面的提交入口。

切换成功后清除原场的批量选择及尚未发出的确认，重新核对设备、测点、任务与参数草稿。已发出的请求仍归原场，不随切换撤销。新场数据返回前，不得在新场标题下展示原场读数。切换失败时恢复原场仍有效的上下文并说明原因。

**`NAV-007`、`NAV-008`　跨页复核。** 以风场、设备和测点标识确定对象，以起止时间和数据来源确定样本。从故障归因进入关联分析时，“带到分析工具”同时传递所选范围、方法和参数。目标页列出未能沿用的条件和实际范围，用户核对后再计算。没有对应工具类别的主题不提供该入口。

## 7.5 批量修改与工作库发布

**`INT-003`　批量修改。** 打开编辑区时列明作用范围、对象数量及待改字段。以修改测点分组为例，先选择追加、移除、替换或清空全部，再核对目标组及受影响的任务。未选修改的字段保持原值。删除、替换或清空前明确列出将失去的关联，取消确认时返回编辑区。

提交前若原选择、所属风场或工作库已经变化，停止本次提交，显示差异并重新核对范围。完成后按实际返回结果显示成功、失败和待确认数量。支持逐项反馈时可定位失败对象并查看原因。整批被拒绝时明确显示整批未写入。仅对已确认失败且仍适用的对象提供重试，避免重复处理成功项。

**`INT-009`　工作库发布。** 工作库修改、推送到 Config Service、通知模块和模块确认分别记录。操作名称和成功提示均指明本次完成的步骤。

<p class="table-caption">表 7-5 工作库版本与模块确认</p>

| 操作 | 完成后显示 | 异常或后续变化 |
|---|---|---|
| 保存工作库 | 当前工作库摘要及其与已推送版本的差异 | 工作库再次修改后重新标明未推送，保留已推送版本 |
| 推送版本 | 成功推送的目标版本和时间 | 推送失败保留原已推送版本。推送期间产生的新修改仍待推送 |
| 通知模块加载 | 列出目标版本和目标模块，分别显示通知结果 | 当前工作库与待通知版本不一致时停止通知，提示先核对版本 |
| 核对模块确认 | 逐个对照目标版本和模块最后确认版本，汇总已确认数量 | 旧版本回执保留其原版本归属。未确认、版本不符和明确失败分别列出 |

例如，三个目标模块中两个已确认新版本，一个仍反馈旧版本，页面显示“已确认 2/3”，列出剩余模块及其版本。通知发送成功不能替代模块确认。

## 7.6 现场控制、结果核实与告警确认

**`INT-011`**　机组启停、重启、控制模式切换和功率限制等动作，按对象和本次请求分别呈现受理、执行及现场反馈。控制参数草稿保存、工作库发布和现场命令使用各自的结果提示。

<p class="table-caption">表 7-6 控制操作与结果判定</p>

| 阶段 | 用户可核对的信息 | 允许的后续操作 |
|---|---|---|
| 发出前 | 风场、设备标识、当前状态及时间、拟执行动作。数值控制同时显示当前值、目标值、单位和允许范围 | 返回修改或以明确动作确认。对象、权限、控制模式或关键前置条件改变时，取消原确认并重新核对 |
| 等待受理 | 本次请求的对象、动作与发出时间 | 可查看进度，阻止重复发送。关闭详情只结束查看 |
| 已受理 | 明确标注“已受理，等待执行反馈” | 查看执行反馈。保持现场状态独立更新 |
| 明确拒绝或执行失败 | 区分未受理与受理后失败，显示可获得的原因 | 核实现场状态并处理原因后，重新发起需再次确认 |
| 超时或通信中断 | 缺少可判定结果的证据时标明“结果待核实”，保留已知阶段和最近反馈 | 查询原请求并核对现场状态。刷新、重连或重新打开页面均不得自动重发 |
| 收到执行反馈 | 显示本次执行结果及对应现场反馈时间 | 现场状态尚未更新或与预期不符时继续标明差异，保留核查入口 |

例如，机组启动请求已受理，随后通信中断。此时保留“已受理”和“执行结果待核实”。重连后若仅收到机组运行信号，可更新当前运行状态，但不能据此把本次请求记录为执行成功。迟到的回执只更新原风场、原设备和原请求的记录。

**`INT-016`　告警查看与确认。** 告警发生、人员确认和条件恢复分别记录。查看详情、关闭通知、切换风场均不产生确认。支持确认的告警须明确作用对象，收到确认结果后才更新未确认数。条件仍存在时，已确认告警继续保留等级与发生时间。条件先恢复时保留恢复时间和原确认状态。确认失败保留原标记及重试入口。

## 7.7 键盘、触屏与焦点

**`INT-012`**　键盘焦点按任务顺序从条件区进入结果和操作区。列表中的同名操作应能识别所属对象。仅在悬停时出现的操作须提供键盘和触屏入口。画布中需要选取的节点应能通过键盘或等效对象列表定位。

打开模态容器后，焦点进入当前任务并限制在容器内。删除、覆盖或下发确认框的初始焦点放在安全操作上，避免连续按回车直接执行。按 `Esc` 键只处理最上层可关闭的浮层，关闭时沿用取消及未保存修改规则。返回后恢复触发入口的焦点。

图标按钮在悬停和键盘聚焦时显示相同说明。触屏通过可见文字或独立说明入口查阅，查看说明不得执行对应命令。计数徽标随所属入口一并读出范围和数量，纯装饰角标不单独进入焦点顺序。

实时数值变化不移动焦点。用户主动提交后的结果、校验失败及影响当前操作的状态变化应能被辅助技术识别，避免逐秒播报相同提示。

**`INT-021`　查看完整内容。** 仅为实际被缩略的文字提供全文提示。鼠标悬停或键盘聚焦可查看，触屏通过独立入口展开。

不得因查看全文而勾选、跳转或执行行操作。单纯文字提示不抢焦点，指针可移入提示区，按 `Esc` 可关闭。需滚动、复制或操作时使用可聚焦的详情浮层。

刷新或虚拟滚动使锚点改属其他对象时关闭原浮层，禁止显示上一对象的内容。

## 7.8 操作风险与二次确认

**`INT-017`**　是否二次确认取决于动作后果。表 7-7 中的“二次确认”指用户发起动作后核对影响并明确同意，随后只执行一次。打开编辑器、选择目标或点击图标不能视为最终同意。

<p class="table-caption">表 7-7 动作的确认方式</p>

| 确认方式 | 典型动作 | 执行条件 |
|---|---|---|
| 直接执行 | 查询、筛选、排序、翻页、刷新、复制、查看、缩放、普通下载 | 不丢失编辑内容，不产生额外写入。导出前已能识别范围 |
| 在编辑区一次提交 | 新增普通记录、保存个人资料、应用节点修改、保存草稿、保存不立即生效的普通字段 | 已能核对对象、变更和范围，校验通过且无覆盖冲突。正常保存不再追问 |
| 仅在可能丢失内容时确认 | 返回、关闭抽屉、重置表单、切换风场、退出登录、替换尚未下载的录波 | 无待丢失内容时直接执行。有修改时说明将丢失的内容，允许继续编辑或明确放弃 |
| 必须二次确认变更范围 | 删除、清空、覆盖工作库、批量写入、替换分组、改变角色、停用账号、发布版本、通知模块加载 | 明示对象、数量、关键差异及影响。批量编辑的最终核对页可承担二次确认，不再逐条弹窗 |
| 必须二次确认运行影响 | 安装、卸载、启停或重启服务，保存后立即改变运行链路，设备启停、控制权或模式切换、设定及解除限值、下发控制指令、协议写入 | 核对风场、目标、当前反馈及时间、动作、目标值与单位、影响范围和可执行条件。开关切换只发起确认，状态按反馈更新 |
| 不允许继续 | 无权限、目标失效、版本冲突、关键条件缺失或原命令结果未知时再次下发 | 禁止提交，提供核查或恢复入口。不能通过再次确认绕过限制 |

确认标题包含动作和对象，正文说明本次变化及不可恢复的后果。最终按钮采用“覆盖工作库”“停止机组”等具体名称。默认焦点置于安全动作。取消、关闭和按退出键均不执行待确认动作。确认期间对象、版本、范围或关键条件改变时，原确认失效，回到核对步骤。单次确认不跨对象、不跨会话复用。

## 7.9 消息并发与关闭

**`INT-018`**　按事件标识、对象和操作合并重复提醒。持续异常只更新次数与最近时间，新的独立事件保留独立记录。桌面同一时刻最多展示三条非模态提醒，窄屏只展示一条摘要，其余可从明细查看。更高等级的事件优先，普通成功消息不得覆盖仍待处理的错误。

即时反馈不抢占键盘焦点，不打断输入，不遮挡当前字段、确认按钮或图表读数。与任务区域相交时在可见区域内移位或收纳为摘要。模态任务内产生的反馈在该任务上层显示，背景通知不得盖住模态操作。用户关闭一条提醒后，同一未变化事件不得因下次轮询重新弹出。状态升级或恢复后再次发生时允许重新提示。

## 7.10 初始值、联动与重置

**`INT-019`**　字段初始值由任务、对象和版本共同决定。进入任务时确定初始内容，明确区分已有值、默认值、建议值、示例和未填写。零、关闭、空集合均可能是有效业务值，禁止用默认值覆盖。建议值需主动采用，默认值不得隐含提交或执行。

<p class="table-caption">表 7-8 不同任务的初始值与恢复方式</p>

| 任务 | 首次进入 | 恢复与限制 |
|---|---|---|
| 查询与筛选 | 先应用有效的显式跳转条件。返回原任务时恢复同范围查询。全新进入采用页面规定的范围，非必选筛选默认不限，关键词为空 | 重置恢复页面初始筛选和排序，保留明确限定的业务对象、风场与权限。相对时间按重置时刻重新计算，固定时间段保持原值 |
| 新增记录 | 先带入明确的父对象，再取当前项目适用的业务默认值，最后取字段定义的默认值。缺少依据时留空 | 自动生成标识只读。影响操作范围、权限或运行的预填值标明来源。重置恢复当前新增任务的初始值 |
| 编辑与草稿 | 读取目标对象已保存值。可恢复草稿须匹配对象和基准版本，并由用户选择恢复 | 读取失败不得用新增默认值替代。重置回到本次编辑基准，保存成功后以回读版本更新基准。恢复出厂或模板默认值另设具名操作 |
| 批量修改 | 默认保持不变。不同值显示“多种值”，相同值可供核对 | 只提交明确选择修改的字段。清空、设为零与保持不变分别处理 |
| 现场控制与协议写入 | 当前反馈只读，待发目标初始为空，动作未选择 | 不用当前值、上次指令、浏览器记忆或首个选项填充待发值。切换对象、控制模式或通道后清除原待发内容及确认状态 |

**`INT-020`　联动与恢复。** 上游未选定时，下游控件保留位置并说明所需条件。上游改变后重新核对依赖值，仅保留语义、单位、范围及权限仍相容的内容。失效值标明原因，要求重新选择或输入。隐藏且不适用的字段退出校验和提交，重新显示时先复核有效性。可能丢失编辑内容时按表 7-7 处理。

首次加载、刷新和失败重试均不得覆盖用户已改内容。迟到的候选列表或默认值只作用于仍匹配且未经编辑的字段，主动清空也属于编辑。清空仅移除指定内容，重置恢复当前任务基准，取消放弃本次未提交修改。三种操作的名称和作用范围不得混用。

## 7.11 异步操作与用户反馈

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
A["提交操作"] --> B{"需要二次确认？"}
 B -->|是| C{"用户确认且范围仍有效？"}
 C -->|否| D["保持原任务，不执行"]
 C -->|是| E["发送请求"]
 B -->|否| E
 E --> F{"结果可确定？"}
 F -->|是| G["按对象显示成功或失败"]
 F -->|否| H["保留请求身份，查询结果"]
```

<p class="figure-caption">图 7-1 异步操作与用户反馈</p>

风场或授权切换后不向新上下文回填旧响应。操作反馈不得改变页面布局。

---

# 8. 数据展示与可视化规范

**20261228 冻结修订**

评价信号绑定仅编辑业务最大间隔，不提供采样周期输入。评价页按风场统计、设备、固定时间覆盖、事件、原始时序和评价依据下钻。覆盖记录区分无事件和未知，标明查询失败、数据不足与等待状态。

事件按触发时刻归属，不按自然分钟截断。详情默认展示事件前后各 30 秒的原始采样并以独立底色强调事件，缺口另色标识，保留缩放、指标、质量、单位及结果。

用户应能从图表中识别对象、时间、量值及其可信程度。监控先回答哪里异常、当前是否有效，分析先交代样本和比较基准，控制核对目标、执行反馈和实际变化。相同信号在卡片、表格、趋势与导出结果中沿用同一业务定义。

## 8.1 数值、单位与来源

**`DAT-001`**　数值按测点定义或业务口径确定单位和显示精度。相同物理量在同一比较视图中统一单位和小数位，单位写入列头、坐标轴或数值旁。缩放单位时同步更新轴、阈值、图例和提示。先按原始精度完成统计和越限判断，再对显示结果取舍。舍入后看似相等却分属限值两侧时，在详情补足有效位数。

<p class="table-caption">表 8-1 数值与来源的表达</p>

| 情形 | 显示方式 |
|---|---|
| 实测零值 | 按规定精度显示零，保留单位。零出力本身不能判定停机 |
| 缺测、无效或不适用 | 缺测用“—”并说明缺测，无效值标明质量原因，不适用直接写明。均不补零 |
| 过期值 | 有参考价值时保留上次有效值，注明时间和“已过期”。不作为当前反馈参与控制判断 |
| 估算、插补或仿真 | 在指标或图例中标明来源，详情说明适用时段和计算依据。与实测叠加时使用不同线型或点形 |
| 原始值、协议值与业务值 | 运营与监控默认显示业务值。诊断需要并列查看时分别标明数据层级、单位和换算关系，避免重复换算 |

发电功率与累计发电量分别使用功率和能量单位。储能充放电、并网点送受电及无功方向按项目测点定义标注正负方向。方向定义不同的序列先统一约定并标明换算，无法确认时分列展示。

## 8.2 时间、时效与统计范围

**`DAT-002`**　页面刷新时间表示界面更新，数据源时间表示样本产生，最后成功更新时间表示最近一次取得有效数据，重试时间表示再次尝试连接。通信异常时保留设备地址、最后成功更新时间和重试时间，明确重试时间指上次尝试还是下次计划。缺少源时间时直接注明，不用页面时钟代填。

时间范围注明日期、时区和起止边界。短窗口可在轴上只写时分秒，跨日处补日期。事件、录波和游标详情按数据实际分辨率显示时间。采样周期、聚合间隔和页面刷新周期分别标注。过期判据取对应数据源的时效要求，不能由每秒刷新推断。

**`DAT-003`**　指标注明对象、统计时段、统计方法和有效范围。设备运行、通信和数据质量分别统计。汇总存在缺测时列出有效数量与应有数量，说明缺失项如何处理。互相重叠的状态不放在同一占比图中。

例如，场内 20 台机组中 18 台有有效功率，汇总值标为“有效机组出力合计”并显示“18/20 台”。另两台的出力未知。并网点实测功率与机组出力合计分别命名，避免混作同一指标。

## 8.3 指标与图表选择

**`DAT-006`**　先确定用户要比较的量，再选择图形。需要准确读数时提供数值或明细。标题交代对象和指标，同一组图共用的时间、范围和来源集中说明。

<p class="table-caption">表 8-2 按工业任务选择图形</p>

| 任务 | 推荐表达 | 关键约束 |
|---|---|---|
| 判断当前出力、储能荷电状态或任务进度 | 指标值与基准、进度条 | 有明确上下界时才用进度表达。单位和比较基准紧邻读数，越界时保留实际值 |
| 核对调度目标与功率响应 | 同轴趋势与偏差分行图 | 区分指令、分配值和实测反馈，标明对象层级。偏差注明相减顺序与零线 |
| 比较机组发电量、停机时长或故障次数 | 排序条形图与明细 | 条形从零开始，正负值共用零线。保持统计时段和对象口径一致 |
| 查看风速与功率关系、模型偏差 | 散点图、分箱统计与参考曲线 | 标明筛选工况、样本数和分箱范围。实测样本与模型曲线分别标识 |
| 识别振动频率、载荷分布与异常时段 | 频谱、直方图、时频热图 | 标明频率、幅值或功率谱密度的单位，注明窗口、分箱或色标范围 |
| 追踪故障和控制事件 | 事件时间线与同步趋势 | 分开发生、确认、恢复及指令时间。相邻事件可展开查看原始时间顺序 |
| 核对节点依赖及流向 | 拓扑图、关系图或流程图 | 区分物理连接、数据流、控制方向和配置引用，按关系类型使用箭头 |

指标卡优先保留数值、单位、时效和必要的比较基准。涨跌箭头只表达方向。发电量上升和故障次数上升具有不同业务含义，未定义优劣判据时使用中性文字。

## 8.4 配色、字体与线条

**`DAT-007`**　图表使用当前主题实际生效的令牌。表中省略 `--app-` 前缀。第 5.2 节负责生成配色，第 5.5 节负责状态含义。文字层级与实测对比度遵循第 5.7 节。图表不另设固定色板、字体族、字号或独立的深色主题。

<p class="table-caption">表 8-3 图形元素与主题令牌</p>

| 图形元素 | 令牌 | 使用规则 |
|---|---|---|
| 绘图区、坐标轴、网格 | `chart-bg`、`chart-axis`、`chart-grid` | 绘图区提供稳定底色。轴线清晰，主网格弱于数据线，次网格按需省略。渐变与磨玻璃不能干扰判读 |
| 标题、图例、刻度 | `font-family`、`font-panel-title`、`font-label`、`font-caption`、`chart-label` | 标题、图例、刻度依次分层。优先减少刻度数量，保留量纲与关键阈值。图例过多时分页或滚动，缩略后仍能区分各序列 |
| 指标和数值列 | `font-mono`、`font-metric`、`font-metric-lg`、`font-weight-semibold` | 数字等宽对齐，量纲和说明沿用正文字体。数值跳动时保持小数点与单位位置稳定 |
| 信号线与数据点 | `trend-1` 至 `trend-10`、`chart-line-width` | 颜色区分信号，线型表达数据角色。标记点与对应曲线同色，避免每个采样点常驻符号 |
| 游标及交点 | `chart-cursor`、`stroke-width`、`chart-bg` | 共用竖线，交点采用序列色描边与绘图区底色填充的圆圈。实际缺测处不画交点 |
| 提示框 | `chart-tooltip-bg`、`chart-tooltip-text`、`chart-tooltip-border`、`chart-tooltip-shadow` | 同一时刻汇总读数，沿用主题浮层，禁止纯黑底。避开当前交点和重要事件标记 |
| 参考线、界限与事件 | `text-secondary`、`status-warning`、`status-fault`、`stroke-width` | 中性基准用细线。预警、故障边界按业务定义着色，同时标明名称、方向和数值 |

**线型。** 以 `chart-line-width` 为数据线基准，以 `stroke-width` 为细线基准。虚线长度和间隔随线宽同比变化。选中序列可加粗并强调对应图例，避免把整个绘图区染成选中色。

<p class="table-caption">表 8-4 同图信号的线型与标记</p>

| 数据角色 | 常规表达 | 识别方式 |
|---|---|---|
| 连续实测量 | 实线 | 保留原始变化与突变，缺测处断开 |
| 目标、指令或设定值 | 长虚线 | 具有保持语义的离散设定用阶梯线，阶跃发生在实际生效时刻。只有发出时间时标为发出事件 |
| 估算、模型或仿真 | 点划线或独立点形 | 图例注明来源和模型版本，避免与目标虚线混淆 |
| 额定值、零线或中性参考 | 细点线 | 靠近线端标明含义。零线与普通网格可辨 |
| 预警线、保护限值 | 带文字的边界线 | 上下限分别标注。限值随时间变化时按对应版本或时段绘制 |

**序列与状态分开编码。** 同一比较任务按设备、测点和数据角色保持图例及颜色对应。隐藏、中途添加或重排序列不改变已有对应关系。序列接近状态色时，告警另用带符号和文字的事件标记。序列难以辨认时优先分行、分面或选择对比对象，避免循环复用相同颜色和线型。

**主题切换。** 切换明暗、配色、字体或控件比例后，图例、坐标轴、曲线、标记、提示及导出图像读取同一份生效值。画布按渲染器所需单位使用计算后的颜色、字体与尺寸，重新计算标签占位，保留数据范围、选中序列、缩放和固定游标。

## 8.5 趋势、录波与同步读数

**`DAT-004`　共享时间轴，多纵轴分行。** 同量纲、同基准且范围适合比较的信号可共轴。不同量纲或量级差异明显时分行，各行绘图区的左右边界、时间窗口和缩放同步。每行明确标出物理量、单位、范围和适用的限值。实测与目标需要直接比较时使用同一比例尺。

- **固定与自适应。** 同类设备横向比较采用相同量程，单机诊断可按有效样本自适应并注明。固定量程外的值在边界标明方向及实际读数。无有效样本时不生成虚假的零值范围。
- **同步游标。** 悬停、键盘定位或触屏点选时，各行共用一条时间基准，用竖线和圆圈指示读数。提示按行排列设备、测点、数值、单位及质量。移出时清除临时标记，固定游标按 `INT-015` 处理。
- **异步采样。** 按信号的采样与对齐规则取值。最近样本与游标时间不同时标出样本原时刻，超过允许偏差则显示缺测。没有对齐依据时不把相邻读数当作同时测得。
- **缺口与降采样。** 中断区间保留空白，禁止跨缺口平滑连线。长窗口概览保留峰谷、阶跃和越限事件，放大后按可用分辨率恢复细节。聚合值注明统计方法和时间间隔。
- **录波。** 标出触发点、触发前后范围和采样间隔。切换绝对时间与相对时间时保留同一触发基准。比较多段录波先明确按实际时间还是各自触发点对齐。

同一信号采用纵向渐变时，从该序列令牌派生。浅色主题高值端用原色，低值端向绘图区底色轻微混合。深色主题保持高值端更醒目，避免高值端因加深而消失。渐变按纵轴数值方向计算，低值端对比不足时恢复纯色。渐变不承担告警或越限判定。

## 8.6 热图、分布与状态矩阵

**`DAT-008`**　连续量按数值顺序编码，离散状态按类别编码，两者分别设置图例。密集矩阵优先标记异常与缺测，保留行列对象和可查阅的精确值。

<p class="table-caption">表 8-5 色阶与图例</p>

| 数据含义 | 色阶来源 | 图例与读数 |
|---|---|---|
| 从低到高的连续量 | 从 `trend-1` 至 `trend-10` 选取一个序列色与 `chart-bg` 混合，按明度单调变化 | 标出上下界、单位及方向。同组对比图共用范围。缺测用独立纹理或缺测符号 |
| 以零或基准为中心的偏差 | 从 `trend-1` 至 `trend-10` 选可辨的两端色，中点取 `bg-subtle` | 标出基准与正负方向。比较偏差幅度时两侧使用相同尺度，色相相近时加正负标记或改用双向条形图 |
| 运行、通信、告警等离散状态 | 采用表 5-10 的状态令牌和符号 | 各状态独立列示。未知不用最低数值色表示，计划停机与故障停机分别标识 |

统计图注明统计区间、筛选条件及有效样本量。频谱注明频率轴、幅值口径和线性或对数尺度。对数轴遇到零或负值时说明未绘制的范围与数量，不将其替换成任意正数。

## 8.7 拓扑、关系与控制流程

**`DAT-005`**　趋势以图例标明信号，图形工作区以图例标明节点类别、连线语义及状态。同一条线只表达一种关系。物理连接无方向依据时不加箭头，功率流按有效测量判定方向。通信异常时保留物理连接，停止表示实时流向的动画。

<p class="table-caption">表 8-6 节点与连线的主题映射</p>

| 元素 | 令牌 | 表达规则 |
|---|---|---|
| 节点 | `diagram-node-bg`、`diagram-node-border`、`diagram-radius`、`font-diagram-title` | 名称在前，状态与摘要分层。缩小时优先保留关键节点名称和异常标记 |
| 选中、只读、缺少依赖 | `diagram-node-selected`、`diagram-node-readonly`、`diagram-node-missing` | 选中用局部轮廓，只读配锁形，缺少依赖配警告与原因。选中不抹去原有状态 |
| 常规与追踪连线 | `diagram-line-color`、`diagram-line-active`、`flow-line-width`、`flow-line-active-width` | 常规链路保持中性，选中路径增强描边。追踪高亮仅表示当前查看路径，不能据此判定链路正常 |

控制流程中的有功与无功通道用位置、名称和序列色共同区分。主路径用实线，反馈支路用带方向的虚线并标明反馈量。外部只读模块保留接口与流向。配置关系图中连线表示引用时标明引用关系，避免与实时传输混淆。

---

## 8.8 运行状态与故障恢复

**控制配置。** 先选来源和目标语义。内部 PFR 仅展示增量和模式 1，混合系数初始为零；外部增量仅允许模式 1。展示当前批次写点需求与接纳上限，调整设备范围或控制通道后重新计算。发布与回退均核对运行实例实际值。独立回读一致和本次执行成功分别呈现。

<p class="table-caption">表 8-7 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 先加载风场、权限、配置摘要和数据新鲜度，未知时禁用有副作用操作。 |
| 正常运行 | 区分已接收、已写入、已入库和未知，展示当前流与回放进度。 |
| 依赖异常与恢复 | 断流标明最后更新时间，重连先取快照再订阅，禁止自动重提。 |
| 过载与限流 | 合并高频展示刷新，保留告警与操作结果，历史查询分页。 |
| 停止与中断 | 离页释放订阅和定时器，关闭页面不撤销服务端任务。 |
| 重启与重放 | 重新查询原操作及当前风场，禁止用本地缓存恢复投入状态。 |
| 配置切换 | 先选源再给出变量和可换算单位，发布或回退后逐实例显示实际摘要。 |
| 观测与人工处置 | 展示丢弃原因、队列年龄和快照异常，明确可用操作及不可自动恢复项。 |
| 故障验证 | 断网、重复点击、切场和刷新后核实无跨场数据及重复下发。 |

**实现取舍。** 删除旧配置控件、兼容字段、重复换算和仅凭 HTTP 成功提示生效的逻辑。

# 9. 业务页面设计

**标准场站实施。** 在已有设备、采集、分发和网关配置页面提供同一套配置预览。用户选择已验证型号，输入数量及 IP 列表或地址生成规则。

预览按稳定设备身份展示增、改、退、冲突和关联影响。支持从冲突行定位具体字段。公共设备默认预置，允许按实际接线合并功能或停用。

提交前展示控制范围、不可用功能、历史影响及回退条件。发布后分列候选、已发布及实际运行配置，未核实的状态显示未知。

网关可独立配置。选择输出协议后从匹配该协议的已配置设备中选择端点，协议由设备型号所绑定点表唯一确定。源点名和输出变量名独立选择，无同名约束。

分发映射逐行配置源设备、源点、目标变量和换算，源单位取所选数据层，目标单位取输出协议点表。先选源设备和源点，再按源单位、类型、支持的换算及目标点表生成输出单位选项，唯一时自动选择。

选定单位后只提供匹配且未占用的输出变量，换算随选择生成。上游变更清空依赖项，不等保存时再检查单位。变更后建立新的分发任务，随配置库统一发布。DCEMS 的 G1 仅使用 Modbus TCP。

**第三方 EMS 接口。** 按厂商、型号和协议角色选择模板。支持复制点表、批量偏移、设备及任务选择、端点、单元、区域、地址、类型、字节序、字序、单位、倍率、权限、控制去向与独立反馈绑定。标出地址重叠、缺失点、越权写、过期和通信异常。查看源值、发布值与质量须注明时间及来源。

**能量管理。** 每行显示 AGC、AVC、PFR、PVR 或 INR 的配置使能、运行投入、动作状态、实际选中、闭锁原因及最后变化时刻。

配置许可和运行投退分开操作。显示当前来源、目标种类、有效期、实际反馈和优先模式。失联不可显示为已退出。影响实际控制的投退操作展示对象、后果并二次确认，等待服务回读，禁止仅凭提交成功更新实际状态。

**模拟场景。** 隔离环境可编辑上游目标序列、动作窗口、扰动、故障及恢复。默认不启动。界面明确区分模拟与现场，现场目标不可作为模拟场景的写入对象。

页面与子任务归属见表 3-1，跨页关联见表 3-2。页面共用第 4 至第 8 章的布局、主题、组件、交互和数据表达规则。本章规定各页先呈现哪些信息、用户在哪里作出选择，以及结果可以追溯到哪里。

**`PAGE-001`　进入页面。** 首屏保留当前对象、判断所需的主要证据和下一步操作。监控页先看异常和实测反馈，分析页先核对样本与基准，配置页先确认工作库、对象和生效范围。

窄屏按上述顺序排列，收起辅助说明时保留影响判断的警告。状态、图标和徽标沿用第 5.5 节，图表引用表 8-3 的主题令牌，页面不另设专属色板。页面标题已能识别任务时，首个面板直接写对象或指标，避免重复标题。

**`PAGE-002`　数据未接入。** 表 3-1 标为预留的页面保留原入口，显示页面用途、缺少的数据或服务及可用的关联入口。下文对预留页的内容安排适用于相应能力接入后。未接入时不展示虚构指标、空白图墙或无法执行的主要按钮。已有页面仅部分能力不可用时，在受影响区域说明原因，保留其余可用内容。

**`PAGE-003`　跨页复核。** 只传递目标页能够识别且有权访问的条件。目标页在结果上方显示实际采用的对象、时间和来源。返回起点时恢复原选择。表 3-2 所列业务关系不自动形成跳转入口，目标能力未接入时保留本页依据。

## 9.1 设备监控

### 9.1.1 设备总览

**`MON-001`**　值班人员先判断并网出力是否符合预期，再定位需要关注的设备。页头显示当前风场和刷新时间。首屏上部以并网点实测功率及其趋势为主，控制模式、并网设备数、通信情况和资源条件为辅。累计发电量标明统计周期，与瞬时功率分列。风速中位数注明适用机组范围。

<p class="table-caption">表 9-1 从全场定位单台设备</p>

| 区域 | 优先显示 | 用户操作与结果 |
|---|---|---|
| 全场并网趋势 | 同一时间范围的目标与实测，缺测和限功率时段 | 选定异常片段后保留该时段，便于对照单机反馈。仅有实测时不补画目标线 |
| 设备状态区 | 全场统计、筛选后数量和设备卡片。故障、未确认告警与通信中断分别计数 | 选择状态缩小设备范围，全场合计仍明确标为全场。查看或操作卡片时暂停自动轮播，返回后保留原页 |
| 设备卡片 | 设备编号、运行与通信状态、关键读数、待处理异常 | 点击卡片打开详情。异常标记可直接定位相应记录，未接入记录服务时保留本地摘要 |
| 单机详情 | 对象身份、控制来源、最新有效反馈、告警及观测变量 | 切换变量保留当前设备和时段。可带入数据工作台继续核对，关闭后回到原卡片 |

设备卡片首行对齐编号和状态，中部突出当前有功，次行列出辅助量。告警数只占用固定的标记位置，整张卡片不随告警等级大面积着色。无有效数据时保留字段位置，避免卡片重排。

同类设备的关键读数保持相同顺序。风机突出有功、风速和转速，光伏逆变器突出交流侧出力和可用状态，储能突出充放电方向、功率及荷电状态。

仅展示当前设备类型具有且已接入的量。机组专属的桨距、偏航和限功率操作不得出现在其他类型设备上。

设备详情以观察为主。启停、重启、切换控制模式与修改限值集中在独立操作区，明确当前控制权和不可用原因。查看趋势或选择卡片不触发命令。与能量管理共用同一设备的控制条件和结果，见第 7.6 节。

### 9.1.2 事件、生产与拓扑

**`MON-002`**　以下六页为预留入口。事件处置按时间追查，生产统计按周期比较，拓扑按连接关系定位。

<p class="table-caption">表 9-2 设备监控预留页</p>

| 页面 | 主要内容与任务 |
|---|---|
| 故障信息 | 按设备、等级、发生时间及恢复状态筛选。打开记录对照发生、确认与恢复时间，关联同一设备的趋势、已有录波及工单。未恢复与未确认分别显示 |
| 生产报表 | 先列统计周期、有效设备范围和数据完整性，再按设备或日期展开电量与运行时长。汇总值可回查明细和缺失时段 |
| 风光资源 | 风况与辐照分别展示，标明测量位置和有效时段。与出力同步对照时保留测量来源，避免将单机测值当作全场资源 |
| 运维工单 | 列表突出设备、关联事件、负责人、期限和进度。详情串联处置记录与复核结果，工单结束和设备故障恢复分别记录 |
| 电气拓扑 | 从并网点沿母线、馈线定位设备。开关位置、带电状态和潮流方向各自标明依据，遥信缺失时保留接线关系 |
| 网络拓扑 | 从失联设备追溯通信节点与链路，显示最后观测时间。将网络可达性、协议通信与应用服务状态分层查看 |

## 9.2 运营效益

**`BEN-001`**　六个页面均为预留入口。接入后共用评价对象、统计周期、基准方案和适用市场规则。总览先回答与基准相比发生了什么变化，再按影响大小列出贡献对象。进入分项分析时保留相同口径，返回后仍定位到原比较项。

<p class="table-caption">表 9-3 运营效益页面的比较依据</p>

| 页面 | 主要判断 | 明细与依据 |
|---|---|---|
| 效益总览 | 当前方案相对基准的收益、代价和主要风险如何变化 | 并列显示实际值、基准值和差额，按设备或时段追查主要贡献项。缺少依据的维度单独说明 |
| 成本分析 | 成本变化来自哪些投入或运维活动 | 按成本类别展开到设备与期间，标明币种、分摊方式及一次性支出，区分已发生与预计成本 |
| 风险分析 | 哪些设备或工况值得优先复核 | 区分发生可能性、影响后果和证据充分程度。疲劳估计可回查载荷来源及适用范围 |
| 绩效分析 | 在可比资源和运行条件下，设备表现有何差异 | 对照发电量、可利用率及效率，列出限功率、检修和缺测时段的处理口径 |
| 价值分析 | 当前收益与长期价值分别受到什么影响 | 分列结算收入、成本、净收益和剩余价值。标明评价期限、价格及折现假设，避免重复计入同一收益 |
| 策略优化 | 满足约束的方案之间如何取舍 | 先列违反安全、并网或设备约束的原因，再比较可行方案的成本、风险、绩效和价值。保留假设与待验证项 |

例如，比较风机降载方案时，先核对相同风况、机组范围及限电条件，再并列显示少发电量、收入变化和载荷变化。由模型推算的寿命收益单独标明，缺少评估依据时保留为待核实项。方案选择不触发现场控制。

## 9.3 能量管理

### 9.3.1 控制台

**`EM-001`**　全场控制和单机控制共用“当前状态、目标设定、执行反馈”的阅读顺序。桌面将设定区与趋势并排，实际反馈靠近输入区。窄屏先显示控制对象和当前反馈，再显示设定及确认入口。进入确认时仍可核对关键读数的时间和质量。

<p class="table-caption">表 9-4 控制台的对象与操作范围</p>

| 子任务 | 当前状态 | 操作与反馈 |
|---|---|---|
| 全场控制 | 当前风场、控制来源、策略投入情况、并网点实测、频率和跟踪偏差 | 自动投入时显示目标来源与手工设定限制。允许手工设定时选择有功或无功通道，核对单位、范围与目标，再确认下发 |
| 单机控制 | 设备编号、控制模式、运行状态、活动告警、实际功率与限值 | 选择设备后重查控制权限及操作条件。设定限值和解除限值采用独立动作，解除限值不填写零值。趋势同步显示所选设备的反馈 |

切换全场与单机或有功与无功通道时，清除上一对象尚未发出的控制确认，不沿用上一通道的输入值。控制权变化、反馈过期或关键条件失效时，暂停受影响的操作并说明原因。已发送请求仍按原对象跟踪。

### 9.3.2 控制参数

**`EM-002`**　以控制闭环为主体。左侧为目标与测量输入，中部按计算顺序排列控制环节，右侧为分配和输出，底部反馈支路回到相应输入。有功、无功上下分行。共享环节只展示一次，标明所影响的通道。连线按实际依赖绘制。

页头保留“全局参数”“变更对比”“保存草稿”。画布工具只负责视图操作。外部模块与内置规则可查看，允许修改的节点提供设置图标。缺少上游时，详情列出缺失对象并提供定位入口。未配置与缺少依赖分别表达，选中轮廓保留节点状态。

右侧抽屉先列适用设备或分组，再列算法和参数。切换算法时明确仍然适用、需重新填写和将被移除的参数。批量设定按测点集或分组列出最终对象和例外项。抽屉动作用“应用到草稿”，页头“保存草稿”覆盖当前风场整份草稿。变更对比可返回相应节点，未取得现场回读时不标为已生效。

### 9.3.3 运行调试

**`EM-003`**　运行调试用于定位偏差出现的环节。上部对齐场级目标和并网反馈，下部逐台列出分配目标、反馈有功、质量和时间。选择某台设备可核对同一时刻的控制条件。缺少分配值时直接标明，避免将场级目标按设备数量平均填入。

**`EM-004`　试验管理。** 左侧方案列表，右侧展示当前对象、准入检查、时间预算、执行进度和异常。新建或复制方案后，依次选择风场、设备或组、控制通道、算法与参数快照，配置初始风速、桨距角、功率区间及允许偏差。

区间用于等待自然工况，不直接改变风速或桨距角。显示工况组合数、方向、幅度、保持时长、重复次数、最长等待、恢复间隔和累计上限。

提交前展开实际设备清单、当前控制来源、安全限制及恢复策略。保存只写工作库，启动只引用已生效方案。

进入条件支持滚动风速均值、趋势绝对值、湍流强度、初始功率波动、有效样本和调节裕度。分别显示阈值、当前值、已满足时长和未通过原因。

选中算法后只显示其公开可调参数、单位和约束。对每次启动重新确认权限、对象、控制权、配置摘要及风险。执行中持续提供中止入口。展示等待、执行、恢复、完成、中止或待核对状态，断线后按原操作标识查询，禁止自动重发阶跃。

**单机响应与群控响应。** 单机按工况和轮次叠加目标、实测及误差带，标出延迟、上升、稳定、峰值和未达到指标。群控冻结成员及分配权重，同步显示组目标、分配总量、组实测、未分配量和每台贡献。允许展开异常单机。未参与、饱和、退出和缺测分别计数。切换绝对时间与指令起点对齐时保留原时标。

**控制时序。** 共享一个时间轴，每个变量独占一行和独立 Y 轴。按采集、中间量、EM 提交 Commander、Commander 实际发送、设备反馈排列。

每个原始事件绘制一个 marker 和一条垂直到本行 X 轴的细线，禁止相邻点连线。缩放、十字线、选区联动。浮层展示原始时标、来源时钟、质量、单位、周期、请求及命令标识。

密集区先缩放再逐点查看，不以插值或折线掩盖丢点。缺证保留空轨与原因，时钟不可比时隐藏时差。

**参数整定与试验记录。** 以单参数等步长扫描为基础，可选离散候选组合。先列出每组参数、次数与约束，超出预算不可发起。展示有效重复数、失败原因、离散性、响应速度与超调对比。推荐值仅复制到控制参数草稿。记录按试验、轮次、对象展开，附方案及算法版本、执行事实、恢复结果和评价链接。重复试验必须重新确认。

### 9.3.4 运行评价

**`EM-005`　评价总览。** 默认当前风场最近一年，提供近一年、近半年、近一个月、近一周及精确起止选择，支持自然日、月、年及自定义账期。

标出规则版本、最后处理时刻、数据覆盖、剩余积压、有效分母和剔除原因。合格率、投运率、超限时长、偏差电量及预计费用均可下钻到对应台账。

未配置条款、空样本或零分母不显示为零分或满分。页面关闭不停止后台评价。

**逐层追溯。** 查询区间、事件列表、趋势和分布提示须显示完整年份，避免跨年同月同日误读。以“全场 > 设备分组 > 具体设备 > 事件分析”为路径。

每深入一级追加一个节点，点击祖先返回并保留查询范围。全场显示关键指标、趋势及分类统计，设备组按统一时间轴比较组内 1 至 100 台设备的指标与走势，单机按时间和判定筛选事件。

场级和组级独立评价不得与设备事件重复累加。当前筛选结果可直接导出。无任务、无事件、缺测与不合格分别呈现。

**事件分析。** 独立内容区展示依据、规则、算法摘要、样本条数、时长、各指标与判定。联动趋势、分布和事件列表定位时段。可用时从 Storage 读取同设备同窗口的所选原始变量，缺测处断线，读取失败保留评价证据。历史结果管理单独提供试算、重算和删除，不在分析视图直接覆盖数据。

**响应评价。** 默认按发生时间倒序，展示起止、对象、工况、阶跃方向及幅度、时域指标、依据、逐项判定和状态。全场、组和单机分别使用并网点、组边界和单机目标。自然响应、主动试验、未入选候选分开筛选。默认指令保持与风速平稳分别严格超过 20 秒，用于工程选样。可展开未入选原因，不得以工程筛选删除条款应评事件。

**持续运行评价。** 列表记录开始、结束、持续时长、最大偏差、实际发电量、正负偏差、带外电量和考核结论。持续中的区间显示截至时刻，跨账期可追溯原事件。重叠时段按并集汇总。损失估计、预计考核与正式结算分栏，缺少计量或单价时显示缺项。

运行评价中的有功跟踪详情以目标与实测曲线为主，偏差分行显示。标明相减顺序、统计窗口、有效样本及剔除时段。选中偏差片段后，可带回运行调试核对相同时段的分配与反馈。目标来源或控制模式发生变化时分段比较，不跨切换点给出单一跟踪结论。

**性能分析。** 按机型、风速、初始功率、桨距角、升降方向及参数版本筛选。展示样本量、剔除数、P50/P90/P95/P99、聚类中心、同工况历史基准和退化趋势。选中离群点定位对应事件。无可比工况时列出差异，不生成优劣结论。

**考核与归因。** 展示判定、原因、证据及样本数。历史分析选择已发布任务、机组和时间范围。默认试算，覆盖和删除须明确确认范围。显式全选限定在授权任务内。显示操作进度、失败原因和取消入口；部分完成时核对已提交范围后再重新发起。

**`EM-006`　评价规则。** 左侧按国家标准、区域细则、合同、企业基准组织依据与生效版本。右侧规则表展示条款、对象、算法、启用状态和生效范围。

抽屉依次完成依据及适用期、设备批量绑定、输入测点及单位、触发和进入条件、指标及阈值、豁免、结果记录。允许通过“全部满足／任一满足”组合条件，算法与固定系数只读。

不给用户提供公式、JSON 或脚本编辑入口。可复制为内部规则，不能冒用正式条款。日期冲突、单位不符、缺少输入及受影响设备须逐项定位。

**配置与降级。** 校验和保存草稿只修改工作库，历史试算仅针对当前已生效版本，未发布草稿仅做本地条件校验，发布与加载走项目设定。

评价任务配置归入 Admin 的任务管理，数据流图展示可靠业务分发到 EE 的关系。运行评价提供跳转入口，任务管理维护运行意图并核验 EE 的 READY 状态。

EE 未部署时引导至 Admin → 系统监控 → 应用部署。缺少 Kafka 业务值分发时定位 Admin → 任务管理 → 分发任务，同时检查应用部署。

EM 未启用仍可评价有完整测点的第三方系统。未授权、已确认缺配置、暂时失联及空结果使用不同反馈。

## 9.4 数据探索

### 9.4.1 数据工作台

**`EXP-001`**　实时数据和历史数据共用设备与测点标识。先选择设备或分组，再选择测点。摘要列出设备范围与已选测点数量，跨机组同名信号在图例中保留机组编号。切换子任务时保留仍适用的对象，说明无法沿用的部分。

<p class="table-caption">表 9-5 从实时观察到历史复核</p>

| 子任务 | 工作区域 | 操作与结果 |
|---|---|---|
| 实时数据 | 观察范围和录波控制置于波形上方。趋势共享时间轴，当前值与质量随信号排列 | 暂停跟随只固定观察窗口。录波单独显示记录状态、已录时长和停止条件。替换尚未下载的录波前可选择保留原记录 |
| 历史数据 | 设备、测点、起止时间与查询操作成组。结果区显示实际范围、样本数量和趋势 | 查询前提示时间顺序和服务允许的范围。结果超限时指导缩小范围。下载文件与最近一次有效查询一致，条件变化后先重新查询 |

从设备详情带入异常片段时，在历史趋势中标明原片段及上下文。无对应历史数据时保留原条件，说明缺失范围，不自动改用另一设备或另一时段。

### 9.4.2 分析工具

**`EXP-002`**　上部集中选择数据范围、预览样本和保存范围，下部为可调整大小的工具卡片。并排卡片对齐标题和绘图区，共享时间轴的卡片保留一致的时间边界。

空间不足时按添加顺序逐行显示，保留各卡片的参数摘要。通过“添加工具”选择类别，允许同一方法使用不同参数并排比较。每张卡片独立保留方法、参数、运行状态和结果。关闭一张卡片不影响其他卡片。

<p class="table-caption">表 9-6 分析工具的输入与结果</p>

| 工具类别 | 运行前核对 | 结果重点 |
|---|---|---|
| 时频域分析 | 信号、采样间隔、时段、窗函数 | 原始波形、频谱或时频图，标明频率分辨率与幅值口径 |
| 概率统计 | 样本范围、缺失处理、分箱条件 | 分布、分位数、样本量及异常值位置 |
| 系统辨识 | 输入与输出信号、时序对齐和验证区间 | 模型响应与实测对照、残差及适用区间 |
| 关联分析 | 变量对、对齐方式、时滞方向 | 关联强度和对应时滞，保留原始信号复核入口 |
| 判别与回归 | 目标量、解释变量及样本划分 | 判别结果或预测偏差，区分拟合样本与验证样本 |
| 降维聚类 | 特征、量纲处理、分组条件 | 样本分布、各组规模和代表性样本，支持回查原始时段 |

修改共用范围后，所有依赖原样本的卡片标为“需重新运行”。只修改一张卡片的参数时，仅该卡片的旧结果失去当前有效性。保留旧结果用于对照时标明原样本和参数。保存范围不触发计算。

### 9.4.3 主题分析

**`EXP-003`**　主题页直接呈现待解决的问题。条件区保留对象、时间、基准和方法，结果区先展示可复核的差异或片段，再展示详细图表。使用合成样本时在样本选择和结果处明示来源，下载记录保留同样说明。

<p class="table-caption">表 9-7 主题分析与复核路径</p>

| 页面 | 主要结果 | 继续核对 |
|---|---|---|
| 异常识别 | 异常起止时间、偏离程度及判断基准 | 选择片段回看原始信号、前后工况与数据质量，区分异常读数和采集中断 |
| 故障归因 | 候选信号、先后次序及支持该判断的时段 | 带到关联分析复核时滞。保留“待核查线索”标识，关联强度不能单独证明原因 |
| 对比验证 | 同一时间轴上两台机组的差异与可比样本数 | 明确基准设备和比较设备，对照风况、控制模式和限功率状态。交换基准时同步更新差值方向 |
| 疲劳损伤 | 所选窗口的应力循环、采用的材料曲线和损伤估计 | 回查载荷来源、循环统计与假设，不将短时段估算直接外推为剩余寿命 |
| 工况归集 | “工况分组”给出各组样本量和代表时段，“载荷谱”展示相应载荷分布 | 切换时沿用选定分组。载荷谱无对应工具类别时不提供“带到分析工具” |
| 模型偏差 | 实测与基准响应、残差和偏差集中区间 | 核对模型版本、输入条件和有效样本，再判断是否需要调整模型 |

## 9.5 数字孪生

**`SIM-001`**　六个页面均为预留入口。接入后以真实设备标识关联模型版本，以运行时段关联工况。页面持续标明当前查看的是现场记录、模型输入还是仿真输出。选择模型版本不改变运行设备配置。

<p class="table-caption">表 9-8 模型与仿真页面</p>

| 页面 | 主要内容 | 对象与结果的关联 |
|---|---|---|
| 数字风场 | 以场区地形和机位分布定位设备，保留可检索的对象清单 | 选择机位查看设备身份、关联模型和数据覆盖。无空间数据时仍可查阅清单 |
| 模型总览 | 按部件、整机和电场列出版本、适用对象与验证状态 | 从模型追查使用它的上级模型、仿真任务和验证记录 |
| 部件建模 | 按部件组织参数、单位、来源和适用工况 | 修改前核对被哪些整机版本引用，保留原版本用于比较 |
| 整机建模 | 以部件组合和接口关系为主，列出控制配置与缺失输入 | 选择部件核对版本、连接和适配条件，定位不一致项 |
| 电场建模 | 关联机位、设备模型、资源条件与场级约束 | 区分全场共用设置和单台例外，显示未完成关联的设备 |
| 仿真优化 | 先确定基准、工况、约束和候选方案，再查看任务进度与结果 | 每次计算保留输入版本。结果可与现场样本复核，未验证的建议不能标为已批准或已投运 |

## 9.6 Admin

### 9.6.1 系统监控

**`ADM-001`**　应用部署、链路设置和服务配置共用当前风场及服务身份。主机回答“部署在哪里”，链路回答“与谁通信”，服务配置回答“采用什么参数”。从主机进入模块或链路时保留对象标识，返回后仍定位到原模块。

<p class="table-caption">表 9-9 系统监控的三种视图</p>

| 视图 | 主区域 | 详情与操作 |
|---|---|---|
| 应用部署 | 服务器管理、基础设施实例、模块计划与实际状态按风场展示 | 在本页登记服务器、设置实例及绑定依赖。主机详情展示资源和访问条件，应用详情展示版本、健康及允许的操作 |
| 链路设置 | 以服务为节点，区分数据流与控制流。显示模式可选中连线核对两端、方向和最后检测结果 | 进入编辑后标出可连接端点和待保存变化。取消恢复原关系，保存成功后更新显示。允许没有输入或输出的节点存在 |
| 服务配置 | 按服务实例定位参数及关联对象，先显示所属主机、服务角色与配置来源 | 支持编辑的字段按依赖分组。只读项说明来源。缺少工作库时引导至项目设定，仍保留可独立查看的部署信息 |

**Sink 历史缓存。** 在 Admin → 系统监控 → 服务配置选择当前风场的 Sink 实例，展开“历史缓存与恢复”。

常用区可直接编辑“内存缓存上限”（MiB）和“目标缓存时长”（秒，初始 60）。容量由实例内所有历史分发任务共享，不能为每台设备重复分配整份额度。

实时最新值缓存、Kafka 留存与 JetStream 容量不受此项控制。

输入时同步显示当前已用、已生效上限、草稿上限和预计覆盖秒数。按有效分发负载、编码开销、条数和字节限制取最先触达的边界。缺少可信样本时显示“暂无估算”，仍可配置容量。提示“达到上限时优先淘汰最旧的待发记录，实际缓存时长可能更短”。高级区分别提供最长保留时间（秒）和退出排空时间（毫秒）。

沿用工作库保存、差异预览、发布、回读和回退。仅有查看权限时展示只读值。缩容预览显示当前占用及预计影响，发布前重新核对。对低于当前占用的缩容，明确提示先排空再生效，不得在页面静默清空队列。区分草稿、待应用和已生效，应用失败显示原值和原因。

**服务器管理与基础设施实例。** 两个入口均位于“系统监控 → 应用部署”，登记与依赖变更写入工作库。无服务器时引导至本页的“服务器管理”。

服务器填写标识、IP 或主机名及管理方式，默认外部只读。基础设施实例选择所属服务器、类型、端口和管理方式，地址默认取自主机。

NATS、Kafka、Redis、TDengine 默认端口依次为 4222、9092、6379、6041，可修改。随部署实例可指定容器连接名称。

在基础设施抽屉中按依赖类型选择实例，确认后更新工作库。共享资源注明关联风场。仍有绑定时应先转移依赖，再删除或调整实例。同类基础设施可以登记多个实例，分别指定由 Wind Hub 部署或使用外部服务。同一主机的端口不得冲突。外部实例允许维护登记信息，但不得部署、启停或卸载。

**服务器卡片。** 每台关联服务器独立成卡，主机和服务的管理权限分别判断。受管主机展示资源、已安装模块以及随部署和独立的基础设施。

随部署实例从所属主机安装，禁止借 Compose 导入变更所属主机或提升权限。独立服务仅展示名称、类型、地址、端口及连通状态。

外部主机只显示登记信息、Ping 与服务列表，不展示硬件指标，不允许 SSH、安装监测镜像或控制模块。

**探测。** 主机 Ping 和实例 TCP 握手独立判定。禁止 ICMP 时仍可显示端口可达，端口可达不代表业务健康。未取得结果或刷新失败显示未知。仅允许探测已登记的实例。Mock 和 Web Server 共用部署快照及渲染逻辑，探测交由数据提供方执行。

**计划、部署和启动。** 同一风场内每个 Wind Hub 模块角色只分配一次，可分布在多台主机。保存模块分配、登记受管基础设施或导入 Compose 只生成计划。

计划项始终可见。可单项部署，也可选择“全部部署”并核对主机与应用清单。配置服务排在待部署项首位。排除外部服务和已部署实例，执行前复核目标、管理权限和主机状态，逐项报告失败原因，保留未完成计划。

部署完成后应用保持停止，用户在详情中启动。启动后再观察服务是否 READY。计划阶段可设置重启策略、卷映射、端口映射、网络模式、CPU 核数和内存额度。新增应用默认采用 `restart: always`，首次启动仍需用户操作。Mock 将启动选项写入 Compose，模拟状态变化，不操作实际容器。

主机不可达时，其下模块同步标为不可达，保留上次有效状态与时间。仅远程管理通道不可用时，区分管理受限与业务服务中断。链路的缓存结果带上次观测时间，未检测的链路不显示为正常。

### 9.6.2 基本配置

**`ADM-002`　项目设定。** 首先展示当前工作库的名称、来源、摘要和所选风场。上传、备份下载与风场选择归入工作库管理。推送到 Config Service、通知模块和模块确认归入发布区域。当前工作库与已发布版本并列，历史版本可展开核对。模块反馈按表 7-5 对照目标版本。

**`ADM-003`　工作库生命周期。** 已有工作库时优先打开。无工作库时复制唯一的部署配置库 `deploy/windhub_configuration.sqlite3`，后续编辑仅写入工作库。

Mock 与 Web Server 通过同一工作库接口提供数据。读取现有工作库失败时保留原文件并显示恢复入口，不能按首次初始化处理。

首次打开含风场的库且没有有效选择时默认选择首个启用风场。无启用风场时提供新增风场或上传工作库的入口。

**新建风场。** 同一工作库可保存多个风场。点击「创建」后直接追加，保留所有已有风场及其配置，不触发整库替换确认或备份下载。

完全新建只增加风场记录。基于当前风场时复制分组、设备、服务、任务及关联，为独立记录分配新标识并重建引用。复用服务器、基础设施、存储及非网关输出，复制的服务默认停用，复核地址后再启用。

两种方式共用字典、设备型号、业务点、测点集、测点分组、点表及协议地址。无启用风场时仅可完全新建。

**风场和任务。** 以下路径相对 /api，Mock 与正式服务共用请求校验、状态码及响应模型。POST /admin/farms 使用 If-Match 传工作库摘要，正文 id、name 为非空字符串，basis 为 blank 或 current，source 分别为空字符串或有权读取的当前场 ID。

201 返回 application/vnd.sqlite3 一致工作副本和 ETag，仅全面授权可下载整库，超范围拒绝。重复 ID 或基准冲突 409，非法引用 400。

复制先分配全套新键，按风场、组、设备、服务、任务、角色和策略拓扑重写外键及强类型载荷；共享字典只引用，禁止复制运行记录、授权和凭据。新任务禁自动启动，冲突或悬空引用整笔回滚。

创建前显示来源、目标和影响范围，取消或校验失败时保留原库。

上传前核对文件、目标库和覆盖范围，提供备份下载。替换失败时保留原工作库，成功后重新核对当前风场、对象与任务引用。上传本身不推送版本，也不通知模块。

**配置关系图。** 画布维护设备型号、设备分组、设备实例、测点集、测点分组、测点与点表等引用。服务器与基础设施统一在应用部署维护。

数据类型与协议节点包含协议字典，单位、物理量、业务点及测点目录按工作库全量分页读取，不能仅从已引用记录反推。区分内置字典、已配置、未配置和缺少上游。

选择节点后在抽屉中展示对象清单与引用关系。上游缺失时可定位相应节点。测点批量修改保留跨页勾选数量，显示所属测点集、分组变化及受影响任务。完成后同步更新节点摘要和工作库状态。

### 9.6.3 任务管理

**`ADM-004`**　以数据流图定位任务，选中节点后在同页核对任务清单、绑定对象及可修改参数。输出目标与目标设备作为关联对象显示。选中连线可核对两端引用，配置关系不代表现场数据已经通过。

<p class="table-caption">表 9-10 任务与关联对象</p>

| 任务 | 入口需要说明的关系 | 重点核对 |
|---|---|---|
| 采集任务 | 采集服务、设备或设备组、测点范围 | 协议与点表是否适用，采样周期和有效测点数量 |
| 分发任务 | 来源任务、发送范围、传输方式与输出目标 | 目标是否匹配传输方式，选定的数据层级与输出单位 |
| 网关任务 | 网关角色、接入实例与协议映射 | 服务方向、映射范围及缺失的上下游引用 |
| 指令任务 | 指令来源、目标设备、允许写入的测点与执行通道 | 配置与实际执行分开。选择目标或保存绑定均不发出指令 |
| 数据生成任务 | 生成来源、模拟设备与测点映射 | 明确模拟数据的范围与去向，避免与现场采集读数混淆 |

**配置与运行。** 五类任务按当前风场统计，节点与清单使用同一服务归属。原生库清单提供新增、编辑、删除、启动、停止和每秒更新的运行状态。保存任务只修改工作库。运行中须先停止再编辑或删除。只读来源保留其能力边界。

缺少所属服务时，指向“系统监控 → 服务配置”并标明服务类型。缺少设备或分组时，指向“基本配置 → 配置关系图”的对应节点。缺少来源任务、网关任务或输出目标时，指向“任务管理”的相应入口。保留仍然有效的输入。

任务启停必须核对当前风场、工作库版本、任务标识和绑定服务。服务关联不唯一、服务未运行、未达到 READY、配置未启用或状态未知时禁用相应操作并说明原因。实时和可靠采集服务、两个网关角色分别判断。操作端重新校验，拒绝状态过期的请求。停止服务后清除该服务的模拟运行任务，避免重启后误报运行。

任务读写请求遵循[Web Server 接口设计](Web_Server_软件设计.md)第 7 章的 `/admin/runtime/tasks` 契约。

页面提交前核对风场、任务表、工作摘要、操作对象及确认标识。此两路以 farm 代替 `farm_id`。服务端从核对单或读取快照校验目标实例与业务版本。

查询 200 返回 items，操作 202 返回 `operation_id`、state、items、Location。每项含 id、`service_id`、`runtime_instance_id`、enabled、desired、actual、ready、running、reason、`observed_at`、actions，缺失事实为 null。

版本漂移 409、未满足依赖 412，禁止乐观置为运行。写请求遵循幂等及防伪约束。

### 9.6.4 系统诊断与数据治理

**`ADM-005`**　系统诊断从主机、端口、协议到运行日志逐层缩小问题范围。切换任务时沿用能够确认的主机、设备或模块，无法匹配时提示重新选择。每次结果保留目标和执行时间，历史结果与当前检测分开。

<p class="table-caption">表 9-11 诊断结果的证据范围</p>

| 入口 | 结果与后续定位 |
|---|---|
| 主机探测 | 展示指定范围内的地址和响应情况。无响应时说明探测结果，不直接断定设备停机 |
| 端口探测 | 按设备或地址列出检测范围、端口、协议类型与结果。区分已开放、未开放、超时和未检测，允许回看完整结果 |
| 协议测试 | 按设备、点表和测点并列显示原始值、协议解码、业务值和单位。编码样本标明来源。写入请求、执行结果和独立回读分别呈现，缺少回读时保留未知 |
| 运行日志 | 以主机、服务和时段限定结果，支持根据级别及关键字定位上下文。服务不可用与指定条件无日志分别表达 |

**`ADM-006`**　数据治理以当前风场的数据对象为线索。数据资产说明持有什么，数据质量说明样本是否可用，数据血缘说明来源与去向，数据审计说明访问和处理记录。

<p class="table-caption">表 9-12 数据治理的复核路径</p>

| 入口 | 主要内容与联动 |
|---|---|
| 数据资产 | 先列留存容量、记录数、设备覆盖和新增变化，再展开设备清单。区分已配置设备与实际有留存数据的设备，估算容量注明依据 |
| 数据质量 | 连续性、及时性和完整性使用同一观察窗口。选择异常对象回看计划周期、实际到达时间及缺失区间。未配置采样依据时说明无法判定 |
| 数据血缘 | 从测点追查采集任务、分组、分发任务和输出目标。服务级链路与测点级引用分开。只有实际传输证据才能表明某个样本经过该链路 |
| 数据审计 | 按数据对象、操作者、访问方式、时间和结果查询。详情保留事件编号、操作范围和来源，支持核对配置库导入、下载与数据处理记录 |

### 9.6.5 用户管理与操作审计

**`ADM-007`**　用户管理以账号列表为主，显示账号标识、姓名、角色、联系方式与启用状态。列表末尾提供新增入口。新增时注明账号标识在保存后自动生成，编辑时只读。角色和启停操作按授权开放，不允许在个人信息中修改自身权限。密码不回显，编辑时注明留空的含义。

操作审计按操作人、时间、类别和结果查询，列表保留操作对象与动作，明细补充影响范围和已有反馈。导出前明确当前查询范围。跨查数据审计时优先按事件标识关联，缺少共同事件标识时，将时间和对象相符的记录列为候选项。服务未接入时，本地预览记录标明来源及有效范围，不能作为正式审计凭证。

**角色审核。** 配置关系图显示直接测点的型号、点表、语义、方向、量纲、用途与审核状态。未审和摘要失配不得启用关联控制或结算。

选中单项或批量核对差异后经确认调用 POST /api/project/approvals，冲突重新取数，禁止客户端直接写审核结论。

运行调试先按场查询 GET /api/trials，再按所选试验查询轮次，未进入首轮也保留中止原因。运行评价按已生效任务、授权机组与时间范围试算、重算和删除。确认前列明影响范围，超时先查原操作。

**业务策略入口。** 配置关系图按风场、型号和设备显示工程参数、特性曲线、公共角色与派生点、状态映射、质量、告警与故障码、互锁与操作、录波策略。

显示继承来源、单位、适用区间、版本和引用对象。批改先预览逐项差异，任一冲突整批回滚。评价规则入口编排依据、适用对象、条件组、计量边界、价格分段、账期、豁免与证据，锁定项只读。

服务配置按实例选择逻辑资源、用途和读写授权，Redis 单列库号、前缀、TTL、容量和实时来源，派生名只读。修改走工作库，发布、通知和生效核查分别展示。

**事件与证据。** 从设备详情查看事件迁移、故障码和录波。确认与恢复分栏，确认只提交当前版本，冲突后重新读取。控制时序共享横轴、多 Y 分行，原始时标绘制 marker 与联动垂直线，缺口断开，区分输入、计算、输出、实际发送和反馈。

录波或分析文件过期保留摘要。各按钮逐项采用《Web Server 软件设计》表 7-1、表 7-2 的方法、参数和权限。Mock 同样校验幂等键、防伪、确认、分页、SSE 缺口和错误体，不允许静态假成功。

## 9.7 全局入口

**`GLB-001`　账号。** 账号菜单显示当前姓名与角色，提供修改个人信息、获取帮助和退出登录。个人信息中的账号标识和角色只读，可按授权修改姓名、电话、邮箱及密码。退出前处理可能丢失的编辑内容。退出后不再显示上一账号的风场数据。

**`GLB-002`　AI 助理。** 助理附着于当前工作区，打开时保留原任务、观察范围与未保存内容。预设问答标明示例来源。模型或现场数据未接入时明确说明可用范围，不把预设答复呈现为实时诊断，不使用会话消息代替控制确认或执行回执。

## 9.8 控制时序页

沿用能量管理的控制时序页。提供总览、分阶段时间轴、周期与调度、时延统计及异常定位。支持时间窗、设备、命令、请求和周期查询，阶段显示原时标、时钟质量、耗时和跳过原因。实时与历史隔离，缺口不插值。EE 事件跳转沿用风场、设备及时窗，仅明确身份可作因果关联。

## 9.9 命令与周期导航

从设备命令沿唯一绑定、请求和分配查询，再按明确引用查目标周期。设备及场级输入逐条核对目标身份、计算周期、通道及 T13，按 origin 和批次查询上游。不同来源独立显示，缺少批次、分片或时标时明确提示。区分多源时间、事件回调、缺失与不适用。不得将其他周期的数据用于补齐。

## 9.10 部署与人工控制入口

单机部署范围、引擎归属与隔离取证按[Deployment 设计](Deployment_软件设计.md)第 10 章执行。

设备人工控制按[EnergyManager 设计](EnergyManager_软件设计.md)第 1 章逐轴互斥。以服务端裁决为准，展示拒绝原因，不允许绕过授权。

## 9.11 控制边界

控制通路的角色边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 3 章。

## 9.12 运行记录管理页

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 9-13 运行记录管理页</p>

| Input | Output |
|---|---|
| 任务、模块、时间和记录身份过滤条件 | 任务状态、布局和设备映射、保留期、计数、异常、历史明细与导出 |

只对授权角色展示变更操作。分开显示生产与落库开关，关闭落库前提示将丢弃。部分结果显示缺口，不将缺失展示为零。

---

# 10. 前端开发约束

**联合功能复验。** 历史配置库只读预览以该库实际列为准。缺少控制点绑定列时显示未提供，禁止推测绑定或改写原库。正式导入及执行仍按当前结构严格校验。

## 10.1 页面、路由与组件

**`DEV-001`**　前端采用 Vue、TypeScript 与 Element Plus。基础控件沿用组件库行为，复合组件与业务组件按第 6 章复用。相同业务动作共用权限判断、前置条件、提交及结果解释。设备详情与单机控制可以采用不同的信息布局，同一台设备的可控性和执行结果必须一致。

**`DEV-003`**　工作区、页面、子任务与访问条件共用一份定义。菜单、直接地址、浏览器前进后退和跨页跳转均按表 3-1 解析到同一任务。入口是否可用由授权、风场和业务条件决定。服务暂不可用时保留任务位置及原因。切换数据来源不改变菜单、路由或页面组件。

<p class="table-caption">表 10-1 页面状态的归属与有效范围</p>

| 状态 | 归属 | 失效与恢复 |
|---|---|---|
| 当前身份与权限 | 当前登录会话 | 退出或更换身份后清除前一身份的受限内容，重新取得权限前不开放受限操作 |
| 风场与工作库 | 风场标识、工作库版本 | 切换风场或替换工作库后重查对象及引用。旧版本的待提交修改不能直接写入新版本 |
| 页面与子任务 | 当前工作区、地址及有效访问条件 | 刷新页面和直接访问时优先解析明确地址。仍有访问权时恢复对应任务 |
| 浏览位置与选择 | 当前对象、查询条件和结果范围 | 对象按稳定标识关联，禁止按名称、行号或图中位置继承选择。返回时仅恢复仍有效的上下文 |
| 参数与草稿 | 风场、配置对象及基准版本 | 区分抽屉内输入、已应用修改、已保存草稿和现场反馈。取消只影响当前编辑范围 |
| 已提交动作 | 原操作对象及可追溯的请求或任务标识 | 切页不撤销请求。迟到反馈归入原记录，无法确认归属时不得更新当前对象的执行结论 |

**`DEV-010`　公共控件组合。** 第 6.11 节中的组合由公共组件统一实现。页面提供业务字段、数据来源、权限、动作和必要的内容插槽。页容量测量、滚动区、查询状态、反馈与确认行为由对应组合管理。已有查询区接入同一表格时共享条件，不重复放置搜索框。增加通用能力时扩展原组合，禁止各页复制组件后分别维护。

## 10.2 视觉实现与适配

**`DEV-002`**　`theme.css` 定义主题令牌，`components.css` 映射组件参数，`layout.css` 组织区域与响应式布局。`theme.json` 保留可复现的主题配方。四份输出对应同一配方版本，主题设计器独立运行。业务页面不复制色板、字号表和组件库全局样式。

控件、浮层与图形工作区共用当前主题作用域。挂载在页面根节点的下拉菜单、抽屉、对话框和提示框也应取得当前主题。画布和图表读取计算后的令牌值，切换主题或尺寸后重新计算文字占位、坐标和命中区域，保留数据范围与交互状态。关闭轮廓线后仍保留键盘焦点、错误和选中提示。

图标操作提供可识别的名称。相同动作处于多行或多张卡片时，能通过所属对象区分。可操作元素、可见焦点和实际点击范围相符。桌面与触屏共用业务条件，悬停提示中的必要信息也可通过聚焦或点选取得。

## 10.3 数据来源与请求边界

**`DEV-004`　共用前端。** `Mock` 与 `Server` 共用同一份前端代码、主题文件、菜单、路由、页面、组件、状态管理、校验、确认和结果展示。

切换时只改启动配置中的请求来源和服务地址。页面可显示数据来源，不得按来源切换页面、绕过授权、改变操作路径或在组件内生成业务数据。未接入的能力按服务响应展示不可用原因，保留已有可用入口。

**`DEV-011`　请求与动态数据。** 先约定接口，再实现模拟响应。两种来源共用请求方法、路径、参数、对象标识、字段类型、单位、时区、时间戳、质量码、空值、分页、错误和状态转换。模拟处理器在请求或订阅边界维护按风场、设备和会话隔离的状态。样例可重置、可复现，必须显式标注来源。

<p class="table-caption">表 10-2 动态控件的模拟行为与核对要求</p>

| 动态控件 | 模拟行为与核对要求 |
|---|---|
| 实时读数、卡片、仪表与趋势 | 按规定周期或事件提供新样本。数值、源时间和质量来自同一快照。趋势推进、历史窗口和最新读数可互相核对。仅更新浏览器时钟或各控件独立随机取值不合格 |
| 告警、徽标、筛选及分页 | 发生、确认、恢复分别改变对应记录和计数。同一条件下列表、详情和全场汇总可核对。局部筛选不改全场分母 |
| 异步任务、配置与控制 | 按业务区分受理、执行、反馈及独立回读。取消不产生写入，拒绝不改变目标。不得将超时直接显示为失败或成功。模拟控制不得触达现场 |
| 异常与恢复 | 可复现无数据、无权限、失联、延迟、乱序、部分失败与重连。失联后不生成新的有效读数，保留值标明失效。恢复不重复订阅或重放写入 |

**`DEV-005`**　内嵌批注预览使用模拟数据时直接调用模拟处理器，首屏不依赖 `Service Worker` 注册结果。批注工具由会话提供，页面不另设遮挡操作区的批注浮窗。

**`DEV-006`**　真实服务连接失败时保留当前页面及仍可核对的内容，按第 7.3 节提示异常。禁止自动切换至模拟响应。模拟写入与真实服务隔离，模拟配置、账号和控制记录不得作为现场记录恢复。

**`DEV-007`**　查询结果与风场、对象、条件和请求次序关联。前一请求的成功、错误或结束通知均不得覆盖当前查询。离开页面后释放不再需要的轮询、订阅、图表和监听器。返回同一任务时不得累积重复刷新，后台刷新不覆盖输入、不抢占焦点。

## 10.4 写入、授权与结果

**`DEV-008`**　页面提交前复核对象、权限、版本及相关条件。服务端负责最终授权。界面隐藏或禁用入口不能代替服务端校验。个人资料、账号、配置和控制请求只提交本次明确变更的内容，密码与凭据不得回显或进入页面日志、提示和导出明细。

**`DEV-009`**　一次用户确认只产生一次对应的业务提交。重复点击、连续回车、路由恢复和重连不得产生额外写入。已明确拒绝、已受理、执行失败、部分完成及结果未知沿用第 7 章的不同处理方式。持久化以重新读取的有效版本为依据，控制结果以可关联的执行反馈和现场观测分别说明。服务无法提供的证据保留为未知。

---

# 11. 测试与验收规范

## 11.1 测试方法与角色

**`QA-001`　浏览器实操。** 验收人员分别以用户交互设计师、视觉效果设计师和 Web 功能测试工程师的身份，使用浏览器直接操作待验版本的 Web App。

每项业务任务从用户可见入口开始，经过实际选择、输入、提交或取消，直至核对结果和返回原任务。三个视角分别作出判断，可以共用同一段操作证据。三个视角由同一执行者承担，不计作三次独立复测。

**实际画面判读。** 打开真实浏览器窗口，从可见入口操作。每个场景至少观察操作前、操作中和结果稳定后的实际画面，动态控件还须跨越两个刷新周期。逐项辨认对象、数值与单位、视觉层级、选中与禁用状态、遮挡及反馈。记录视口、主题、操作路径和可复现的画面差异。仅凭代码、可访问性树、元素尺寸或截图文件存在，不能判定视觉通过。

<p class="table-caption">表 11-1 三个视角的检验方法与通过要求</p>

| 视角 | 浏览器实操与检验方法 | 通过要求 |
|---|---|---|
| 用户交互设计师（UX） | 以岗位任务为起点，沿正常路径完成任务，再尝试选错对象、返回、撤销未提交修改、切换工作区和中断后继续 | 能从界面识别当前对象、动作范围和下一步。取消无额外写入，返回保留有效上下文。受限或失败时可理解原因并找到可用的恢复路径 |
| 视觉效果设计师（UI） | 查看实际渲染画面，对照首屏、悬停、聚焦、选中、禁用、告警、弹层与空状态。切换主题和窗口尺寸，结合截图、元素边界与计算样式检查 | 主次信息符合第 9 章，关键内容可读且无遮挡，交互区域与可见控件一致。令牌、状态符号、对齐及断点符合第 4 至第 8 章 |
| Web 功能测试工程师（QA） | 以已知输入和可独立核对的预期值完成手工功能测试，改变顺序、时机、权限与输入边界开展探索式测试。核对页面、目标对象及未操作对象 | 结果、作用范围、单位、数量及状态转换与预期一致。无遗漏、越权、误写、重复执行或旧响应覆盖。失败后数据和后续操作符合约定 |

**`QA-002`　场景设计。** 每个场景先确定规则编号、任务起点、身份、数据来源、对象、初始状态、预期变化及必须保持不变的内容。预期值取自已知样本、独立计算、接口契约或可信回读。页面自身的成功提示不能作为唯一依据。

场景测试覆盖规定路径。探索式测试围绕同一任务改变操作顺序和中断时机，重点观察跨页、跨对象和异步更新的相互影响。发现偏差后保留触发条件及最短复现路径。自动化回归、源码审查与静态截图可补充证据，不能替代三个视角的浏览器实操。设计人员的操作判断不替代真实用户的可用性研究。

## 11.2 范围与环境

**`QA-013`　数据来源替换验收。** 对同一提交先运行动态 `Mock`，再仅切换请求来源与地址，连接隔离的 `Server`。

保持身份权限、对象、初始数据、主题、视口及操作步骤一致，按表 11-1 复走同一路径。对照请求、响应、操作前后画面、状态迁移和独立回读。

时间变化的数据按相同样本或对应时间窗核对，检查明细、趋势与汇总的一致性。分别记录模拟验证和服务联调结论。缺少对应服务时，替换验收记为阻断，不得从模拟通过推定联调通过。

**`QA-003`**　全量页面验收以表 3-1 的六个工作区、38 个二级页面、30 个三级入口及第 9.7 节的两个全局入口为范围。每个入口均实际进入，核对名称、选中项、内容和返回路径。已接入任务覆盖主要操作、取消及适用的异常路径。预留页面只验收入口、用途、接入状态及可用去向，不能据此判定业务能力通过。

增量验收覆盖变更页面、直接关联的上下游任务和受影响的公共组件使用场景。公共菜单、权限、风场切换或请求处理发生变化时，沿所有受影响入口回归。局部验收只对所列范围作出结论。

<p class="table-caption">表 11-2 测试环境与证据边界</p>

| 环境 | 可检验内容 | 通过所需依据 |
|---|---|---|
| 内置浏览器与隔离样例 | 布局、交互、前端计算、状态展示、模拟异常和恢复 | 实际操作前后画面、样本预期及页面可观察结果一致。模拟写入未进入真实服务 |
| 内置浏览器与隔离服务 | 身份授权、查询、写入、重新登录后的持久化、文件导入导出和审计 | 请求对象、服务响应、独立回读及应产生的审计事件一致。被拒绝或取消的动作未改变目标数据 |
| 内置浏览器与隔离控制环境 | 部署、配置发布、命令受理、执行反馈、超时及重连 | 可关联原请求、目标版本、执行记录和受控对象反馈。设备模拟器只能证明对应仿真范围 |

控制、启停、覆盖、删除和故障注入仅在获授权的隔离环境进行。浏览器无法直接制造的延迟、乱序、断连和部分失败可由测试环境提供，页面动作及反馈仍在浏览器中核验。缺少对应服务、设备、浏览器能力或必要观测条件时，相关场景不能判为通过。

## 11.3 功能、交互与探索式测试

**`QA-004`**　按页面具备的操作选用下表场景。对可写任务，正常完成、提交前取消、校验失败、明确拒绝、结果未知及恢复分别判定。只读任务核对查询与展示，不能出现可执行的写入入口。

<p class="table-caption">表 11-3 通用测试与通过要求</p>

| 测试项 | 必测场景 | 通过要求 |
|---|---|---|
| 导航与上下文 | 首次进入、直接地址、刷新、前进后退、切换及返回工作区，无风场、同名设备跨场切换 | 地址、菜单、标题、对象和数据来源一致。无风场仅开放规定入口，切换失败能识别当前有效范围 |
| 查询与导出 | 空结果、单条、跨页、末页缩小范围、排序、修改条件后下载 | 排序覆盖完整结果，页码有效。下载文件的对象、行数、时段、单位和内容与所选范围相符，不导出旧查询结果 |
| 表单与边界 | 空白、首尾空格、重名、超长、非法格式、上下限及按允许步长刚好越界，切换依赖选项 | 允许值可提交，非法值被拦截。首个错误字段可见且取得焦点，提示说明修正方法，其他有效输入保留 |
| 选择与批量操作 | 当前行与勾选分离、跨页全选、取消选择、筛选后范围改变、追加、移除、替换、清空和部分失败 | 计数与最终对象集合相符。清空必须明确选择，未选对象及未改字段保持原值。失败与待核实项可追查 |
| 浮层与输入方式 | 鼠标、键盘及触屏操作，展开、关闭、取消、连续回车，原触发对象消失 | 焦点不越出模态容器，关闭后回到有效入口。触屏能取得必要说明，查看提示、拖动画布或按退出键均不误发命令 |
| 实时刷新与并发 | 连续刷新、快速切换对象、旧响应迟到、编辑中刷新、重复提交、两个会话修改同一版本 | 读数与当前对象一致，输入和焦点稳定，旧响应不改写新结果。一次确认只产生一次业务提交，版本冲突不能静默覆盖 |
| 断连与恢复 | 首次加载失败、局部中断、过期数据、恢复后尚无新样本、执行超时后迟到回执 | 错误与空结果可区分，最后有效时间准确。重连不重发写入，取得有效新样本后才解除过期标记 |
| 权限与会话 | 授权与只读身份对照、直接进入受限任务、编辑时权限撤销、退出再登录 | 受限操作不生效，真实服务拒绝越权写入。切换身份后无前一身份的受限内容，界面及导出无凭据泄露 |

探索同一业务动作的不同入口时，保持身份、风场、对象、时间和版本一致。例如从设备详情与单机控制查看同一设备，分别核对控制权、限值、禁用原因及反馈。入口间存在差异时，按已定义的适用条件判定，不能任选一个页面作为正确答案。

## 11.4 视觉、适配与数据表达测试

**`QA-005`**　视觉检查同时观察静止画面、交互变化和刷新后的稳定状态。布局按浏览器内容区的 CSS 像素宽度判定。截图缩放不能代替实际改变视口，鼠标操作不能代替触屏验证。

<p class="table-caption">表 11-4 视觉与数据测试矩阵</p>

| 测试对象 | 覆盖条件 | 通过要求 |
|---|---|---|
| 布局与滚动 | 六种布局模板。宽度分别覆盖 767、768、1199、1200 及超过 1800 的视口，另含窄手机和短窗口 | 断点两侧导航、边距和正文排列符合第 4 章。页面无意外横移，长表末行、分页、图例和浮层底部操作可达 |
| 主题与控件 | 各主题模板的明暗配方，最小与最大文字及控件比例，实色、微透、磨玻璃和无轮廓线 | 颜色、字号、尺寸和可用对比度符合第 5 章。切换后根级浮层、表格、图标和图表同步生效，焦点与错误仍可辨认 |
| 信息密度 | 空表、短表、满页、长标识、连续数字、工具栏换行、卡片轮播与侧栏收起 | 表格按剩余高度展开，长值可完整核对，按钮不被挤出，轮播与刷新不改变正在操作的对象 |
| 状态与标记 | 正常、警告、故障、处理中、未知、不可用、待机和选中叠加，徽标数量为零、未知、两位及三位数 | 颜色与符号对应表 5-10，选中不覆盖故障，未知不显示为零，徽标与明细数量一致且不遮挡点击区域 |
| 数值与时间 | 真零、缺测、无效、过期、负值、临界舍入、跨日及异步采样 | 与已知样本逐项核对。单位、方向、精度、时间和来源一致，越限判断不因显示舍入而改变 |
| 趋势、热图与画布 | 同时读取多个量纲，固定游标、缩放、回到实时、切换主题、核对缺口与峰值，选中节点后适应画布 | 同一时刻竖线对齐，圆圈仅落在有效样本，缺口不连线，提示无残留。热图零值与缺测可辨，节点关系、箭头及状态可追溯 |

全量检查覆盖每项规定的取值。采用监控卡片、密集列表、编辑浮层及图形工作区作为代表页面，交叉检查窄屏与最大字号、深色与透明材质、无轮廓与键盘焦点、实时刷新与浮层编辑。发现组合缺陷后扩大到共用该组件或令牌的页面。浏览器兼容性按产品明确支持的浏览器和终端分别判定。

**`QA-010`　公共控件组合验收。** 在内置浏览器中分别从业务页面和复用该组合的其他入口实际操作。采用已知顺序、跨页同名且标识不同的对象，另备长文本、极值、空值及无权限样本。涉及运行或写入的操作仅在隔离测试环境执行。

<p class="table-caption">表 11-5 公共控件组合的操作与通过要求</p>

| 检查项 | 浏览器操作 | 通过要求 |
|---|---|---|
| 消息与告警 | 保持视口和数据不变，在表体中段依次触发短消息、连续通知、字段错误和确认框，观察出现、更新及关闭过程 | 原按钮、首条可见记录与图形边界无位移，滚动位置与页容量不变。重复提醒合并，关闭提醒不清除现场告警 |
| 组合与空间 | 在宽屏、320 像素宽视口和短窗口下切换字号，打开长名称、长错误及多组操作，依次用鼠标和键盘访问 | 作用范围和主操作清晰，次要操作收纳后仍可达。截断内容可完整查看，关键数值、单位和正负号不被遮盖，浮层不越出可见区 |
| 表格布局 | 空表、短表、长表分别改变容器高度，展开查询区，横向滚动到两端并打开行菜单 | 末尾表格填满余量，表头单行，操作列固定在最右侧且与当前行对齐。滚动条不遮挡末行，分页及新增入口可达 |
| 全量查询 | 从第二页搜索仅在其他页出现的标识，叠加多选和范围筛选，升序、降序、翻页后重置 | 搜索、筛选、排序入口齐全。命中集合、总数、页间顺序与已知样本一致，无重复或遗漏。重置恢复默认条件和顺序 |
| 页容量 | 在自动与固定档位间切换，调整视口，删除末页唯一记录，再查空结果 | 调整容量后原页首记录仍在可见页，固定档不随高度变化。末页回退有效，零条时无虚假范围，页脚不反复跳动 |
| 操作与确认 | 比较查询、保存草稿、放弃修改、批量覆盖和控制下发。分别取消、连续回车及在确认中改变目标 | 按表 7-7 决定是否确认。取消、条件失效及无权限时写入次数为零，有效确认只提交一次，提交对象与核对内容一致 |

**`QA-011`　按钮与表单专项验收。** 在查询工具栏、编辑抽屉和参数编辑区分别检查适用项目。控件尺寸按当前主题实际生成值核对。

- **同排外观。** 混排文字、图标、主次按钮和输入控件，切换密度、字号及加载状态。核对同档外框高度、成对按钮宽度、图文间距和焦点边界。状态变化不推动相邻控件，窄屏不截断操作名。
- **字段排列。** 使用长标签、不同长度的说明、多选标签和带单位的负小数，逐步收窄容器。相邻输入框起点对齐，查询按钮不随错误文字移位，减少列数后配对关系与键盘顺序正确。
- **提示与校验。** 分别输入边界值、越界值、超精度值及反向时间范围，粘贴超长文本，触发折叠区内多项错误。有效边界可用，错误可定位和修正，值未被静默改变。键盘选项确认不连带提交。
- **默认与恢复。** 对照表 7-8 检查新增、编辑、批量和控制任务。用零、关闭、空值及不同版本草稿分别打开、修改、清空、重置和重开。回读内容与预期基准一致，未修改字段无额外写入，控制目标无自动填充。
- **异步与联动。** 快速切换对象和算法，让旧响应后到，主动清空后重试，切换单位并检查边界。旧响应不覆盖输入，失效项不自动替换，隐藏字段不参与提交。合法换算前后工程量一致。

**`QA-012`　文字与越界验收。** 在密集表格、详情浮层和实时图表中检查下列边界。

- **视觉。** 对照表 5-14 核对实际字体、字号、字重、颜色、行高和字距。检查浅色、深色和透底最明显的位置，量取合成背景上的最低对比度。切换字体、放大至 200% 后，中文与拉丁字符、负号、小数点和单位无裁切、重叠或错行。
- **交互。** 将容器从刚好容纳缩至刚好溢出再恢复。只在溢出时出现省略号。用鼠标、键盘和触屏分别查阅全文并关闭，原焦点与滚动位置可恢复，未触发选择或行操作。
- **功能。** 用仅中段或尾号不同的设备、长文件名、连续标识及脱敏记录核对显示、检索、复制与导出。区分信息可见，内容与授权值一致。滚动复用表格行、刷新排序和切换对象后，提示与操作仍对应当前记录。确认框完整显示目标、数值、单位与后果。

## 11.5 业务流程与结果核实

**`QA-006`**　业务流程从第 9 章的实际入口开始。跨页核对采用同一组已知对象与记录，比较操作前、执行中和操作后的状态。下表适用于已接入能力，预留入口按第 11.2 节判定。

<p class="table-caption">表 11-6 关键业务场景与通过要求</p>

| 业务范围 | 浏览器操作路径 | 通过要求 |
|---|---|---|
| 设备监控 | 从全场异常定位单机，打开详情、选择变量、查看事件并返回。分别观察失联、停机、告警确认和恢复 | 设备、测点和时间保持一致。失联不计为停机，查看不产生确认，确认不清除尚未恢复的故障 |
| 运营效益 | 选择基准方案，查看差额，按设备或期间追查贡献项，再返回方案比较 | 可独立复核汇总、差值方向与统计范围，估算与结算分列。违反约束的方案不作为可执行方案 |
| 能量管理 | 切换全场与单机、有功与无功。编辑节点、取消、应用、对比、保存并重开。隔离环境另验控制请求及反馈 | 不沿用其他对象的待发值。取消不丢失其他节点修改，重开与保存版本一致。草稿、受理、执行和现场状态分别判定 |
| 运行调试 | 完成单机及分组方案、重复试验、断线中止、参数对比和时序缩放 | 准入失败无下发，重复请求无重复阶跃，四段时标独立，缺失实际发令时轨道留空 |
| 运行评价 | 输入保持 20 秒及略长于 20 秒的样本、跨月重叠区间、无 Storage 和不同规则版本 | 工程边界严格，合同记录独立，聚合不重复，试算不落正式结果，重算只替换范围内已成功提交的分段，范围外原值保持，缺配置可定位 |
| 数据探索 | 从实时片段进入历史查询，核对下载样本。添加多张工具卡，修改单卡参数及共用范围，从主题页带入分析工具 | 样本可追溯，共用范围变化使全部关联旧结果失效，单卡修改只影响该卡。未能传递的条件明确可见 |
| 数字孪生 | 从机位核对模型与部件版本，比较两次仿真的输入、约束和结果 | 历史任务仍关联其原始版本，模型更新不改写历史结果或现场配置，未验证建议有明确标识 |
| 系统监控与诊断 | 从主机定位模块与链路，核对缓存时间、通信状态及诊断结果，模拟主机失联和恢复 | 区分远程管理受限、主机不可达和模块停机。端口可达不代表协议成功，协议回读与请求值可独立核对 |
| 应用部署 | 在同一风场登记受管和外部 Redis，保存计划，分别执行单项和全部部署，再手动启动 | 外部服务不进入部署清单。计划、已停止、运行中及就绪分别核对。检查启动选项、失败项与重试范围 |
| 任务管理与配置提示 | 使用空白风场检查依赖跳转，再补齐配置。分别使绑定服务就绪、停止或不可达，确认时改变服务状态 | 缺项不触发错误提示或无效业务请求，真实失败仍可识别。不同服务的任务独立判定，未就绪的启停被拒绝 |
| 基本配置与任务管理 | 核对风场切换与顶栏。分别以无工作库、已有工作库和损坏工作库进入。检查上传取消、替换失败、批量修改、任务引用、推送与模块确认 | 原始库未改动，已有库读取失败不被覆盖。工作库、推送版和模块版本各自可核对，旧回执不计入新版本确认数 |
| 数据治理与审计 | 从异常测点核对留存与质量，追溯引用和实际传输证据，对照数据审计与操作审计 | 统计窗口与对象一致，配置路径不冒充实际传输记录。无共同事件标识时只展示候选关联 |
| 用户管理与全局入口 | 新增、修改和取消测试账号，切换身份，打开个人资料及 AI 助理，关闭后回到原任务 | 账号标识只读，权限边界有效。帮助和助理不改变业务对象，不触发现场操作，未接入能力明确可辨 |

## 11.6 判定与回归

**`QA-007`**　每个场景按交互、视觉和功能分别给出适用结论。交互判断依据实际任务路径和反馈，视觉判断依据渲染画面及必要的测量，功能判断依据输入、结果与独立证据。证据只支持其能直接证明的范围。仅有元素文本不能判定遮挡与对齐，仅有截图不能判定保存、授权或命令执行。

<p class="table-caption">表 11-7 验收结论</p>

| 结论 | 判定条件 |
|---|---|
| 通过 | 已实际完成规定操作，全部适用要求均满足，结果及不应变化的内容均有证据 |
| 失败 | 已观察到违反明确要求的行为，或出现未经预期的副作用。间歇性偏差保留触发条件，不以随后成功抵消 |
| 阻断 | 缺少必要环境、权限、样本、设备或证据，无法完成操作或作出可靠判断 |
| 未测 | 属于验收范围但尚未执行 |
| 不适用 | 该要求对当前对象或任务确实不成立，有明确范围依据。缺少测试条件不能归入此类 |

**`QA-008`　通过条件。** 单项场景须在所有适用视角均通过。页面须通过其全部必测场景，业务流程还须通过跨页关联及最终结果核实。任何必测项失败、阻断或未测，所在范围均不能判定通过。不得用其他页面的通过率抵消越权、对象错配、错误下发、重复执行、数据丢失或虚假成功等问题。

**`QA-009`　证据与复测。** 测试记录独立于本规范，关联规则编号、受测版本、环境与数据来源、视口与主题、初始对象、操作路径、预期及实际结果、分项判断和证据位置。证据中隐去凭据及无关个人信息。设计依据相互冲突时，保留差异并标明待确认范围，相关判断暂不签发。

修复后在同等前置条件下重走原失败路径，复核相邻边界、取消与恢复路径以及共用组件的其他入口。复测还须验证原先正确的对象、数据和权限未受影响。只有受影响范围通过回归，才能关闭相应缺陷。

## 11.7 事件详情与曲线验收

**真实业务验收。** 从统计选择固定窗口，展开多个事件、详情和前后各 30 秒原始曲线，突出事件区间。数据等待、缺口、查询失败及完整无事件须可辨识。补算后重新载入相同窗口。控制试验页面关闭重开按原操作恢复，权限变化后禁止再次执行旧请求。
