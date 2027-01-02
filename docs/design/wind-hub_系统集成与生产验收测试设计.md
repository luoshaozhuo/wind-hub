<h1 class="title">wind-hub 系统集成与生产验收测试设计</h1>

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
2. [文档定位与使用方式](#2-文档定位与使用方式)
3. [验收对象与统一分母](#3-验收对象与统一分母)
4. [测试环境与独立容器部署](#4-测试环境与独立容器部署)
5. [软件架构与接口契约验收](#5-软件架构与接口契约验收)
6. [模块独立验收](#6-模块独立验收)
7. [跨模块集成测试](#7-跨模块集成测试)
8. [完整业务用例与数据控制闭环](#8-完整业务用例与数据控制闭环)
9. [控制与评价专项验收](#9-控制与评价专项验收)
10. [命令行与浏览器业务验收](#10-命令行与浏览器业务验收)
11. [联合系统端到端验收](#11-联合系统端到端验收)
12. [容量、性能、稳定性与故障恢复](#12-容量性能稳定性与故障恢复)
13. [安全、权限与运行保障](#13-安全权限与运行保障)
14. [测试执行、证据与独立签署](#14-测试执行证据与独立签署)
15. [需求与测试双向追溯](#15-需求与测试双向追溯)
16. [统一生产资格裁决](#16-统一生产资格裁决)

---

# 1. 文档约定

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

以同一候选提交验证两个生产场景、七设备 10 Hz 连续 600 秒、独立和并发负载、物理响应、历史重算及正常停机逐键对账。

采样故障注入按 §12.6 分段核对源、内存和已持久化数据，正常轮询跳槽计入不准时，按 COL-PR-01 验收。断电时区分未发与回执未知，核查已持久化数据恢复及内存损失和控制不重复执行。

DCEMS 本地构建可参加真实验收。保留原容量、时间、控制安全及审批要求。INT、D12 由测试程序准备并核验清单，无法核实的依赖仅阻断相关用例。

分别从空卷及现行结构保卷验证单采集实例、历史任务、整栈重启和回滚。快速覆盖按小于、等于和大于 100 ms 三组及跨轴反例复核；分别报告执行、反馈、归档、物理响应。三协议核对转速和实际写次数。外部指令、内部频率扰动、厂商自动无功分开验收。两组未决责任分别取证。独立评审在正式准入阶段核验。

容量验证分别使用独立二进制发生器直投 Kafka 和统一 Collector 全链路。两组均以 30 台设备、每台 500 点、10 Hz、600 秒生成 180000 条，稳态持久化至少 285 条每秒，原排空时限不变。

按键回读，比较值、质量、时标、冲突、确认差集及端到端延迟分位数。独占资源执行，不得用分频或缩小点表代替。故障重放证明只影响批准的分发目标。既有未决责任无结算证明保持围栏，不作为新遥测启动条件。

双场景分别核验七设备各 6000 个槽。自动无功必须证明工作模式、样机标志、理论能力、机组分配及并网点反馈的来源。手动控制单列。核对调度目标、可调范围、约束及实际执行。内部频率扰动测量独立于外部阶跃。空窗口和截断事件不得作为完整评价。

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

**控制执行与验证边界。** 开发验证按影响范围选择。L0 运行确定性反例，L1 运行关联模块及真实协议，L2 运行隔离的短业务场，L3 单独执行正式验收。记录候选、命令、耗时、首次失败、重跑和排除项。公共契约变化扩大选择，未供给的场景不得记通过。短场不代替正式长窗。快速入口不选容量测试，不改正式门禁。

# 2. 文档定位与使用方式

**实时供数与验收边界（20270102）。** 固定分母为 100 台各 500 点、10 Hz 连续 60 秒，共 3000 万点。30 台同窗 900 万点。按设备封顶核算源和末端覆盖，均须达到 99%。按设备及 UTC 微秒区分未见源、源无效、有源无行、末端质量或内容不符。沿用 30 台 120 秒、100 台 180 秒共享排空预算，依次核实采集责任、PubAck、JetStream 消费确认、Kafka 分区偏移、Storage 提交和 TDengine 行。水位缺证不得签发。

独立测量计划和采样至 Redis 可读的两项准时率，均至少 99.9%。核对 DG 停止、Collector 停止、Redis 中断、单机断源、恢复和人工停用，分别记录首次失效及恢复至通信切换，均不超过 500 ms。厂商轮询、实时输入和数据库落库分开计时，保留 3 秒新鲜度门槛及全部 BAD、NULL。单机 450 kW 必须有实际模型状态与独立反馈。正式门禁按完整收集清单取最坏状态，独立评审、硬件授权和生产放行单列。

**总体设计落实。** §6、§8.6。冻结来源、配置摘要、制品及全部既有节点。以任务、设备和采样时刻关联 Redis、G1 的 DCEMS 读回及 TDengine。每场按全部计划帧独立计算双准时率。补测混合类型、坏质量、同时间戳冲突、配置热切、旧流排空、断链撤权和多请求取消串帧。诊断场次不代替正式门禁。

**验收分层。** 先在无 G2、无 DG、无仿真凭据的隔离环境独立启动 Collector 与 Commander，接入独立 Modbus、ADS、IEC104 对端，核查权限、过期零发送、断连、错误回显及重启隔离。

再按场景进行 G2 联调和现场设备验收，三类结论分别记录。抓包按连接、事务、点、值、先后顺序与独立反馈核对，无法唯一关联时保留证据局限。

**固定笔数协议专项。** 独立执行，每台参与设备预热 6 笔、主窗 60 笔。十机全投入时分别核对 60/60 和 600/600。退出一台后分别核对 54/54 和 540/540，退出设备零写。预热和主窗分账，不按连续控制周期折算。

**连续控制与采集。** 第 9 章中 EM 和内部定周期激励的双轴控制按每台每 200 ms 一对 P/Q 计划核对。60 s 内十机共 6 000 笔、九机共 5 400 笔，固定笔数协议专项不得替代。采集另按设备和频率计槽。十机 100 ms 主窗逐一核对 6000 个计划槽，分列实际采集与跳过，对每个应交付的源批分别核对两级历史，禁止溢出。验证目标到期恢复、停机、断网及相同水位复算，不放宽任何时限。

两套场景分别在单一生成代次预热后连续运行 600 秒，按 100 ms 半开窗口关联所有底层步，保留每步原始设定、生效值、方向、质量、截止和命令身份。逐模式施加独立扰动及退出，反向验证断源失效。过期安装、关键归档缺口、缺失回读或未决恢复均不得判全通过。连续两次中断后按分发目标逐键复算。

**验收约定**

运行清单由测试工具按实际部署和选中用例生成。先解析所需角色、设备、协议、端点和权限，再核对容器归属、运行状态、候选提交、镜像和配置摘要。每轮使用新证据目录，保存脱敏清单、用例、日志、退出码及分类原因。首次准备失败须记录具体缺项，继续运行其余独立组。不得将示例清单、伪造凭据或空报告当作测试供给。

INT 的公共接口按角色准备，数据段只依赖本段的真实出口，控制段使用合法隔离厂商实例。D12 按数据、控制、能量管理、容量、恢复和部署分别验证。仅需要厂商控制或厂商读回的用例依赖 DCEMS。配置、容器与数据键从当次实例取得。网络端点须处于授权范围，项目名前缀不能替代运行身份。独立部署试验保留引擎隔离和实际拓扑核查。

完整收集由 Release 唯一生成。软件分母排除纯硬件节点。对同一执行中的失败、阻塞和跳过保留最差状态，新运行目录单列复测。系统与发布入口均须准备独立卷、宽表环境、必要工具及专用凭据。按节点关联原件，不允许以后一次通过冲销同轮失败。并行运行只使用互不干扰的资源，容量试验独占。

稳定节拍验证固定命令总数，竞争试验逐请求核对新输入、被替代候选、实际提交和反馈，禁止提前取消提交保护。按原任务解释多代历史。历史实验冷备与恢复能力分别裁决。保留原卷围栏和未决状态。模拟精度、内部旧软件升级与实体 PLC 不计入软件分母。故障注入、协议真实通信、控制安全、可靠恢复与业务归档仍须实测。

自动运行清单与正式准入分离。评审计划、受控目录、执行者与复核者分离、两份外部回执、全部模块和架构证据均在最终放行前核验。缺少放行材料须明确报告，不得阻止独立业务测试，也不得发布生产通过结论。

## 2.1 适用对象

**采集双通道。** 在相同 CPU 总额、运行记录和下游共载下，以 100 台每台 75 点和 200 台每台 20 点，10 Hz 同步、均匀和随机错相，对照串行确认、无让行和 1、2、5 秒限时片发布。按全部计划帧分别统计计划时刻及实际采集至 Redis 可读严格小于 100 ms 的比例，目标均至少 99.9%。覆盖、未采、过期、不可证实均不得计入。独立对账 JetStream 身份、内容、积压和停机排空。验证双端中断、脚本丢失、撤权、乱序和丢失确认、满队列、额度耗尽、热切换、动态启停、跨去重窗口重发及内存稳定性。

**授权与排空。** 对每个实时目标验证空策略、缺项、跨域、过期、撤权和脚本失效。覆盖共用、比例 0.5 与独占连接，按设备核查饥饿、连接复用及错误计数。可靠缓存以配置容量为准，核对计划、受理、明确拒收、确认及独立回读。15 分钟是默认容量参考，满额拒收必须可见，禁止淘汰已受理帧。逐任务设备验证首次入流顺序和跨去重窗口幂等。受控停机超过告警时限后恢复通信，须核对全部已受理帧再退出。强杀与崩溃分开报告。

**升级及故障验收。** 改变键或主题前，以源端、流、持久消费者、Kafka 位点和历史回读建立守恒账。停止新准入后验证旧消息排空，未排空时切换须失败且旧责任可恢复。按同一采集时刻匹配首次可读、变量生效、控制采纳和归档。脚本返回、TCP 提交和 Redis 可读分列，不能相互替代。实际样本时间和计划时间均使用同一时钟基线并记录偏差。Gateway 重读不得延后原值到期，断流和跨代后必须独立核验拒用。

**控制与恢复约束。** 对周期、手动同值及异值覆盖，超时边界、不同地址、配置切换、应答丢失、强杀和迟到样本逐项验证。确认率同时列出全量分母及有效观察窗口，单列 SUPERSEDED，末次稳定值须独立确认。协议抓帧、DG 安装与效果独立核查，确认缺失不得重标成功。

本设计用于判定wind-hub 能否在指定规模、部署方式和运行条件下交付生产使用。开发人员据此核查实现，测试人员据此编排独立运行，审查人员依据原始记录签署结论。版本、运行环境、配置和资格范围须同时给出。

## 2.2 目标

本文件规定 wind-hub 跨模块集成、端到端测试、系统验收及软件生产准入的统一口径。按正式用例 ID、强制分母、阈值、异常与恢复工况、独立证据分别裁决。

采用 XMOD/INT/E2E、SYS/OCI/ARCH、MODULE/CLI/WEB 等需求和用例 ID，不改变测试入口或已冻结指标。同一真实节点可以支撑不同层级的独立断言，但不得据此省略分母、拼接独立运行或重复统计。所有 PASS 必须绑定同一候选、真实进程、原始结果及独立核验。

按第15章的规则从模块设计正文、接口及本文件直接确定验收范围。第3章列出软件与现场分母，第7章定义分段，第8章定义用例，第9～13章定义专项，第14章规定执行与签署，第15章负责追溯。只有第16章作出软件生产资格裁决。

## 2.3 生产应用场景与设备接入模式

本设计按控制系统分为两类主要生产应用场景：A 为第三方 DCEMS 控制，B 为 wind-hub EnergyManager（EM）控制。

两者均须具备 EnergyEvaluator（EE）在线评价能力，且共用 Configuration、Deployment、CLI、Web Server、Web App、Collector、Sink、Storage 等公共能力。

EE 消费实际业务值并开展评价、试验和归档，不承担设备控制决策；不依赖选择 DCEMS 或 EM 作为控制源，但所评价的控制行为必须与真实采集反馈相符。

<p class="table-caption">表 2-1 两类完整生产应用场景</p>

| 场景 | 数据与控制主路径 | 两场景共同的评价与应用链 | 完整验收要求 |
|---|---|---|---|
| A：DCEMS + EE | 设备 → Collector → Redis → G1 → DCEMS；DCEMS → G1 → Commander → 设备 → 再采集 | Sink → Kafka → Storage → TDengine，EE 查询 Storage；CLI / Web Server / Web App | 第三方 Vendor 真实许可、AGC/AVC/PFR 等冻结控制能力、授权与 Fencing、真实执行反馈；同时验证 EE 在线评价、试验、重算、归档和全部公共业务 |
| B：EM + EE | 设备 → Collector → Redis → EM → Commander → 设备 → 再采集 | Sink → Kafka → Storage → TDengine，EE 查询 Storage；CLI / Web Server / Web App | EM 控制周期、逐机 P/Q、控制权限、限值、恢复和真实执行反馈；同时验证 EE 在线评价、试验、重算、归档和全部公共业务 |

两个场景均应从独立部署、配置、设备采集、控制、评价、历史数据、CLI/Web 实际操作、权限、安全、容量、故障恢复直至生产准入完整验收。EE 不得仅因控制链已经通过而免验，控制链也不得以评价结果正确代替设备真实执行反馈。

DCEMS 与 EM 是两种控制来源，并非必须互斥安装；共存时必须遵守冻结的设备级授权、控制权隔离与 Fencing 契约，禁止无授权的同设备双主控制，原 FL-EM-COEXIST 等强制用例仍单独保留。两类场景是业务验证维度，不代表可删除任何原有强制用例或发行物。

<p class="table-caption">表 2-2 两类设备接入模式</p>

| 模式 | 设备侧正式边界 | 用途与资格 |
|---|---|---|
| 软件仿真 | Gateway G2（PLC 工业协议服务与映射）+ Data Generator（物理模型与执行反馈） | 两个控制场景均进行软件仿真完整 E2E、协议、安全、可靠性、容量和恢复验收 |
| 真实设备 | 现场 PLC/控制器，按已批准的 Modbus TCP、IEC 104、ADS 等协议接入 | 两个控制场景均进行独立现场互操作与部署验收；真实 PLC 替换整个 G2+DG 模拟设备边界，不额外串接 G2 |

软件模拟资格与现场实机投运资格分别裁决。软件 E2E 通过不自动证明现场设备兼容；硬件未到场不得豁免已有软件协议资格。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  DEV["设备侧：G2+DG 仿真 或 真实 PLC"]
  COL["Collector → NATS/JetStream → Sink"]
  DEV --> COL
  COL --> G1["G1 → DCEMS：场景 A 控制"]
  COL --> RED["Redis → EM：场景 B 控制"]
  G1 -->|"G1 转发"| CMD["Commander"]
  RED --> CMD
  CMD --> DEV
  COL --> K["Kafka"]
  STO --> EE["EE：两场景共有的评价"]
  K --> STO["Storage → TDengine"]
  EE --> UI["Web Server / Web App"]
  STO --> UI
  CTRL["Configuration / Deployment / CLI"] -.-> COL
  CTRL -.-> UI
```

<p class="figure-caption">图 2-1 DCEMS+EE 与 EM+EE 两类生产应用及两种设备接入模式</p>

## 2.4 软件和现场验收矩阵

<p class="table-caption">表 2-3 两种控制场景与两种设备边界的验收责任</p>

| 验收组合 | 控制路径 | 评价系统 | 设备侧 | 裁决口径 |
|---|---|---|---|---|
| A-SIM | DCEMS → G1 → Commander | EE 必测 | G2 + Data Generator | **软件生产资格必测**，正式 Vendor、三协议软件资格、部署至 Web/CLI 全业务链 |
| B-SIM | EM → Commander | EE 必测 | G2 + Data Generator | **软件生产资格必测**，真实 Redis 控制输入、三协议软件资格、部署至 Web/CLI 全业务链 |
| A-SITE | DCEMS → G1 → Commander | EE 必测 | 现场真实 PLC / 控制器 | 后续现场互操作与投运资格，独立记录；无真实 PLC 不阻断软件资格 |
| B-SITE | EM → Commander | EE 必测 | 现场真实 PLC / 控制器 | 后续现场互操作与投运资格，独立记录；无真实 PLC 不阻断软件资格 |

以上四项是验收组合，不代表必须同时启动两种控制器或两种设备源。每个软件场景须由 Configuration/Deployment 完成独立部署和配置，通过真实 Collector、NATS/JetStream、Sink，分别检验控制、EE、Kafka/Storage/TDengine，使用真实 CLI、Web Server 和 Web App 操作并核对下游实际效果；

不能只验证采集或数据库落地。DCEMS 与 EM 共存及控制权切换按原冻结 FL-EM-COEXIST 单独验收。

不得因无实体 PLC 将任何软件可完成的 Modbus TCP、IEC 104、ADS 采集、发令、执行反馈、异常和恢复试验转为豁免。

实体硬件限定的项目保留独立现场分母和 `NOT_RUN` 状态，既不作为软件资格阻断，也不允许虚报现场投运资格。DCEMS 的独立 Vendor 镜像与许可证仍是 A-SIM 必要软件依赖，缺失时如实 BLOCKED。

A-SIM 和 B-SIM 各自运行，未选控制器可停用。另设强制联合试验 E2E-JOINT，在同一运行窗口验证三出口、EE、设备授权、两路控制与切换。只在授权范围内分时发令。未选控制器的缺席仅适用于对应独立试验，不能删减联合试验或另一独立试验。

## 2.5 设备、控制与评价边界

**生产边界**：Collector 从真实 PLC 的工业协议点采集，Commander 面向真实 PLC 下发指令。现场协议范围为 Modbus TCP、IEC 60870-5-104（IEC 104）和 ADS；逐协议读、写能力分别以冻结设计及真实实现为准。

**开发测试边界**：**G2 + DG 共同构成模拟 PLC**，G2 承担工业协议服务端/映射，DG 承担设备动力学模型、状态更新和执行反馈。G2 或 DG 单独成功、协议 ACK 成功，不等于 PLC 已执行；必须将控制请求发送至 G2，经 DG 状态变化，并通过 G2→Collector 再次采样证明闭环。

**第三方边界**：DCEMS 的输入、输出均经**同一 Modbus Gateway G1**。G1 按授权布局读取 Collector 直写的 Redis 设备帧。

独立 Modbus 继续由 Sink 提供，Redis、G1、Kafka、独立 Modbus 四类目标的模块验收与联合三出口分别核验；DCEMS 通过 Modbus 读 G1 测量并将控制目标写回 G1；

G1 转换并经正式接口提交 Commander。不存在 DCEMS→Commander 直接调用。G1 的场站 Modbus 接口不随 PLC 的 Modbus/IEC 104/ADS 协议变化而改变。

**内部方案**：EM 通过 Collector→Redis 获取实时测量与设备状态，经正式控制接口直接向 Commander 提交目标。

DCEMS 和 EM 均受同一 Commander 授权、幂等、Fencing 和 UNKNOWN 约束；同设备不得无授权双主站并发写入。

**Storage 仅是 Sink 的下游存储支路**，不处于能量控制路径。

<p class="table-caption">表 2-4 设备角色、协议与执行结果证据</p>

| 角色 | 生产环境 | 开发测试环境 | 实际可验证的终局 |
|---|---|---|---|
| PLC/工业协议源 | 现场 PLC：Modbus TCP、IEC 104、ADS | G2 工业协议接口 + DG 模型 | 源样本、执行后的 DG 状态及再次真实采集 |
| DCEMS 控制适配 | 同一个 G1 Modbus 接口 | 同一个 G1 Modbus 接口 | DCEMS 实际 Modbus 读/写、G1→Commander 受理与拒绝 |
| EM 控制适配 | Collector→Redis→EM | 同一路径 | EM 周期输入、目标、Commander 请求及设备反馈 |
| 存储 | Sink→Kafka→Storage→TDengine | 真实服务容器 | SQL 实际持久化、身份、时间、质量、查询一致性 |
| 在线评价 | Storage 业务值与实际目标、反馈 | EE 按时段查询 | 实测时标、覆盖、事件、评价版本、独立复算与审核记录 |

# 3. 验收对象与统一分母

十机全投入、退出、重入、冷启动各独立三场。先按计划槽、实际参与设备、有功与无功核对机会，再分别核对受理、终态、报文、执行、覆盖和反馈。单列跨窗命令。另核对停机接收竞争、协议单出口缺失、跨分钟局部缺测后的自动发布、外部调度模式与实际目标来源。强杀容损不得用于正常停机或正常运行。短场须覆盖评价重试时点。

**独立验证。** 直接接入与模拟闭环分别给出设备、协议、测点、配置和受测制品身份。未授权厂商端点及缺失 CSV 记录为 BLOCKED。直连与模拟协议场不得互相替代，短场不得声称完成容量或长稳验收。

## 3.1 验收对象与执行项身份

<p class="table-caption">表 3-1 模块验收来源与判定对象</p>

| 对象 | 必查依据 | 交付边界 |
|---|---|---|
| Core、Contracts | Core 第10章，Common 第7章，全部协议文件和生成物 | 真实库安装、公开能力、服务声明、序列化和兼容性，由真实调用者验证 |
| Configuration、Collector、Commander、DG、Gateway、Sink、Storage | 各自第1、2、7、9、10章和全部专项表 | 运行实例、任务所有权、数据契约、故障处置、重启及状态回读 |
| EM、EE | EM 五项主用例及各控制分支，EE 的 TC-01～09 | 输入时标、控制状态、权限、计算真值、业务版本及副作用 |
| Deployment、CLI | DEP-TC-001-01～010-01，CLI TC-01～07及原始命令表 | 两个调用方共用部署能力，逐入口验证计划和实际资源 |
| Web Server、Web App | 服务 TC-01～09、表 7-1和7-2，页面表 3-1及第9～11章，第10章 WEB-01～16 | 集成后的每项业务、角色、可见效果和实际写入 |

同一能力的简称、带模块前缀的编号和别名使用同一映射。用模块、正式用例、分支、业务对象、版本及参数元组识别执行项。逐项记录原始要求、关联用例、正常、边界、异常、恢复工况、精确节点、命令、输入、独立预期、实际、证据与结论。

没有自动节点的人工项目使用预先批准的操作编号并附原始记录。禁止把缺少实现的项目从清单移除，或用测试函数数目代替工况数。

## 3.2 软件和现场资格

模拟联调使用真实运行的 G2 与 DG 作为设备侧，分别跨网络验证 Modbus TCP、IEC 104、ADS/AMS。保留第7.2节各协议的采集、三出口、控制、通知、异常及恢复组合。

额外独立软件对端可补验证特定协议能力，不能替代规定的完整闭环。DCEMS 侧固定同一 G1 与真实授权 Vendor 组件。容器、独立引擎、网络、许可及真实中间件均属于软件环境。

实体 PLC、TwinCAT 实机和实际场站设备兼容性列入现场清单，保留节点和未测状态，单独计算。只有确需实体设备的项目可归入现场清单。软硬混合用例须拆出全部可由软件对端完成的断言。现场未测不阻断软件资格，也不产生现场投运许可。

## 3.3 跨模块原始需求

<p class="table-caption">表 3-2 系统级原始需求索引</p>

| 需求 ID | 目标 | 输入与运行前置 | 输出、异常与恢复的独立验收 |
|---|---|---|---|
| XMOD-UR-01 | 全部参与链路必须真实启动 | 实际 wind-hub 业务镜像及 NATS/Redis/Kafka/TDengine 与 DCEMS Vendor Server/依赖容器、授权和工业网络 | 全部参与容器镜像ID/进程与依赖READY、独立真实观测；缺失任何必经组件 BLOCKED，不允许Mock/Fake/Stub、Lite Broker、旁路写入 |
| XMOD-UR-02 | 同源三数据出口对账 | 同一DG `run_id`、设备/点、采样时标和Golden Data | DCEMS真实工业消费、Redis独立读回、Kafka→Storage→TDengine独立SQL与正式查询一致；任一出口缺失`FULL_CHAIN_PASS`=NO |
| XMOD-UR-03 | 真实 DCEMS 工业控制闭环 | 合法 Vendor Server 算法/操作、G1工业协议、Commander与G2设备模型 | 真实控制发令、授权、I/O执行及DG物理反馈重新采集；协议ACK或客户端代替发令不得PASS |
| XMOD-UR-04 | EnergyManager控制闭环 | 采集链→Redis真实状态、有效控制目标及正式授权 | 周期、逐机P/Q、Commander状态、G2/DG物理反馈及下一次采样可关联；UNKNOWN不可盲重发 |
| XMOD-UR-05 | DCEMS与EnergyManager控制权隔离 | 两个真实控制系统及Commander正式设备权限/Fencing | 无权或旧请求拒绝且设备无副作用；未定义同时授权时不得两主站写同设备 |
| XMOD-UR-06 | 配置与部署生效一致性 | 唯一Configuration数据库/全局View Hash、CLI、Docker Compose与各业务服务 | 容器真实READY与活动Hash可核；Restore不自动Reload，合法显式Reload原子生效；Configuration独立于CLI生命周期 |
| XMOD-UR-07 | 故障恢复与可靠交付 | 运行中真实网关、消息、数据库、配置和控制依赖的故障注入 | 不伪新、不静默丢可靠消息、不越权控制；恢复后在新采样窗口独立核对三出口、控制及持久化 |
| XMOD-UR-08 | 真实共同负载能力测量 | 正式批准设备/点/频率工况、真实全链资源/统计窗口 | 测吞吐、P50/P95/P99、CPU/RSS、积压、错误与安全约束，实测上限及不确定性；不预设无依据的性能达标 |
| XMOD-UR-09 | 公共及专属RPC真服务互操作 | 全部适用 Common 九项、Configuration和模块专属接口、真实授权请求 | 真实Descriptor及业务输出、Watch首帧/推送/Gap/取消、错误/超时与配置Hash一致；缺接口`NOT_IMPLEMENTED`并阻断相关E2E |
| XMOD-UR-10 | 评价与管理隔离 | 实际控制、独立查询、工作库发布、Web 会话 | 实测结果可复算、管理与控制权限不串用、缺口可见且生产控制未受阻 |

上述每项需求均要求真实容器、真实通信及独立测量证据；异常阻断项修复后，应以新的真实刺激和完整链路重新验证恢复，不得通过测试替身转成 PASS。

## 3.4 分母与试验归属

<p class="table-caption">表 3-3 模块、INT、业务 E2E 和联合 E2E 验收责任</p>

| 层级 | 范围 | 独立 PASS 判据 |
|---|---|---|
| Module | 各模块设计书内 TC | 本模块独立逻辑和规定真实 Adapter 通过；外部模块可使用契约替身 |
| INT | INT-01～26 及必要协议参数 | 全部参与本段的真实服务、真实协议与异常/恢复证据；不替代完整 E2E |
| E2E-DCEMS | 模拟 PLC→Collector→Redis→同一 G1↔DCEMS→G1→Commander→模拟 PLC | Vendor 实际算法/Modbus 控制写入、G1 正式转发、Commander 终局、DG 真实状态及再采集 |
| E2E-EM | 模拟 PLC→Collector→Redis→EM→Commander→模拟 PLC | Redis 真实源输入、EM 实际周期/目标、Commander 终局、DG 执行及再采集 |
| E2E-STORAGE | 模拟 PLC→Collector→Sink→Kafka→Storage→TDengine | Kafka 身份/位点、TDengine 独立 SQL、Storage 正式查询及质量/时间完整性 |
| E2E-EE | 实测业务值、DCEMS 或 EM 的真实目标与反馈、EE 与 Web | FL-EE 的真实链路、无 Storage 分支及独立证据齐全 |
| E2E-JOINT | 一次源激励，同窗三个数据末端；两控制方案按正式设备授权切换 | 单一 `run_id` 与时间窗口、各出口独立对账、EE 同窗复算、两路控制请求与物理反馈、越权拒绝 |
| E2E-OPS | 安全、故障、长稳、容量与部署 | 三出口全链 600 秒长稳、每 30 秒指标、资源/积压曲线、真实容器与工业协议证据 |

第7章的 INT 分段与第8章完整用例分别统计。每个适用协议组合保留独立执行标识、真实环境和裁决。未执行、依赖受阻与明确不适用分别登记，禁止用单个默认协议的结果覆盖其他协议。

**验收门禁与设计证据边界：** 本文档定义的是目标验证条件，静态修订或 Descriptor 对照不等于测试执行。先通过各模块的最小 UC 工况并完成全部模块正式准入，再判定跨模块分段与全链路；

测试框架标记按总体设计第 6.3 节的维度分类，所有 Marker 与 pytest nodeid 以实际收集的测试源码 SHA、nodeid 和正式设计需求为准。

对新增的 Watch / 配置 Hash / 工业协议互操作工况，若生产接口或真实依赖尚未具备，则保留 `NOT_IMPLEMENTED`（能力差异）与 BLOCKED/NOT_RUN（执行裁决），不得登记 PASS。

所有启用设备及其实际点表和协议映射、三条数据出口、DCEMS 与 EnergyManager 的必测控制闭环、双控制通路权限隔离、故障位置和恢复场景均在执行前固定分母。FAIL/BLOCKED/NOT_RUN 不得因输出简化而从分母移除。未部署的可选设备功能只有在运行前明确获批时才记 `NOT_APPLICABLE`。

# 4. 测试环境与独立容器部署

## 4.1 独立部署与最小业务证明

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
| OCI-10 | EE | Storage 停止期间不得虚报完成 | 恢复后核对补查、账本、事件与连续覆盖 |
| OCI-11 | Web Server 与正式 Web App | 校验静态制品摘要，受信 HTTPS 登录，在 Configuration 未启动时编辑工作库 | 服务重建后重登，回读持久业务，断网不得回退到示例数据 |
| OCI-12 | CLI | 用正式镜像运行一次性命令和交互会话，核对输出与退出码 | 无凭据、撤权、中断、超时后检查通道和进程释放 |

Web App 另验独立生产构建、静态资源版本、缓存失效和历史路由刷新。由 Web Server 托管，无须附加前端守护进程。Core、Contracts、Deployment 是库，必须在安装包和消费方镜像内验证，禁止以增加空进程完成计数。

每行均记录镜像摘要、架构、入口、最小挂载、配置来源、网络、端口、限额、健康探针、业务就绪时刻、停止期限、退出码、日志及前后卷摘要。

分别注入错误配置、资源不足、依赖迟到、正常停止、强制退出、同版重建和升级回退。检查无孤儿进程、重复所有者和未授权卷变更。外部依赖只观测，不执行生命周期操作。不可逆迁移先在独立卷验证恢复和旧版读回，未证明可回退不得放行。

## 4.2 环境隔离与部署拓扑

逐项核对候选 HEAD、实际 Compose、生成的 Proto、Seed 和运行时配置身份。先封存源码、锁文件、生成物、镜像清单、数据库快照和引导配置。

隔离项目、卷、端口、主题、消费组、Redis 逻辑库与时钟。记录第三方版本、许可证状态、信任根及依赖就绪时间线。数据库重启前后核对宿主映射与真实连接位置，固定映射或由正式发现机制重新解析。备份工具须与服务版本匹配。环境预检失败保留首次结果。

单主机为必验工况，扩展部署前另验同一管理机访问两个独立引擎、不同管理机竞争同一引擎。核对引擎身份、独立资源域及管理机身份，别名或同一守护进程的两个连接不算两个引擎。

前两项不得替代第三项。对同一资源并发提交相冲突的操作，由引擎侧证据证明至多一个取得执行权，另一方明确拒绝且未产生副作用。文件锁仅证明本地协作。

原单管理机申请范围只描述已有能力，跨管理机项目保留在完整验收分母内。

分段环境、三出口联合负载环境及浏览器环境均须绑定同一候选。不同试验分别编号，联合场景在同一运行内同时取证。外部服务缺失记为阻塞，禁止接入在运电场补测。试后按项目身份清理并回读，确认外部服务与其他项目无变更。

逐个完成表 4-1独立部署，再执行本章联合环境启动。独立部署、单机联合、双引擎和跨管理机互斥分别留证。

Configuration 由运维独立通过 docker run/compose 启动，检查 SQLite `meta_db_version.version`（以 Configuration 正式设计的 `wind-hub` Schema 与发行 Seed 实测值为准）、DB 完整性和 Common READY。

CLI 自身独立容器，可使用 docker run --rm -it 或 docker exec -it；业务由手动 docker run/compose 或 CLI deploy up / deploy up --all 创建。

--all 仅包含当前 Compose 的业务服务选择集选中的业务容器，不含 Configuration、CLI、基础设施或已注释的可选服务。

共用 wind-hub 镜像的角色固定同一 digest，独立发行的 Web 制品分别锁定摘要，第三方和中间件用各自镜像。

受 Configuration 管理的业务模块经 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 获取 `GetServiceRuntimeConfig`，同一 SQLite 读事务的当前配置决定 Farm/Service/Task 的期望启用状态和 Broker/设备/点表资源。

业务 Service 保留一份有效内存配置。配置变更后 CLI 显式调用目标 `CommonService.ReloadConfig`，返回 APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED；

配置摘要相同返回 UNCHANGED。Configuration 仅支持通过授权 Common.ReloadConfig 重载自身 Bootstrap，不因此重载业务 View 或下游业务进程；数据库恢复也不会自动 Reload 其他业务服务。

## 4.3 网络、生命周期与启动责任

配置与管理 gRPC 走共享 bridge 网络和 Docker DNS，Gateway2 源 Task 使用 `device_field`，Gateway1→DCEMS 输出 Task 使用 `plant_control`；

二者均同时接管理 bridge。DCEMS 联测使用真实可达的工业网络/地址，不能将 bridge 内部变量读取当成 DCEMS 真实消费。

NATS/Kafka/Redis/TDengine 使用隔离环境内真实第三方服务容器（可由测试独立 Project 管理，也可连接明确授权的真实外部容器）；

不得以 Mock 服务、容器未启动的端口替身或单机内存模拟代替；测试不得误创建、删除或覆盖受控外部资源。DCEMS 镜像/许可/数据库独立，第三方测试环境与已有生产资产分离。

`GetServiceInfo` 返回 `service_id`、`process_role`、`software_version`、`contract_version`、`started_at`、`runtime_instance_id`；`GetServiceStatus` 返回实际 runtime_state/health/dependencies 和**已生效**的 全局 config_hash/config_loaded_at/last_reload_result。Docker Running 不能替代 READY。Config 冷启动不可用时业务进程不 READY；运行中断连不销毁已生效配置。禁用 Farm 只停止新的采集/控制/派发，不能丢失已在可靠队列中的已接受历史消息。

<p class="table-caption">表 4-2 联测环境真实运行资源与就绪判据</p>

| 资源 | 真实启动及配置责任 | 独立观测证据 |
|---|---|---|
| Configuration | 运维独立容器；正式 SQLite `meta_db_version.version=现行结构` 且实际 Seed/DB 元数据、完整性、持久卷 UID/GID 与配置身份经验证 | 当前全局 `config_hash`、Common READY、数据库校验；不兼容 Seed 拒绝并保留证据 |
| CLI | 独立 CLI 容器，可交互或单命令 | 命令退出码、配置操作与实际 Docker 状态 |
| Generator/G1/G2/Collector/Sink/Commander/Storage | 从同一构建 SHA 的 wind-hub 镜像按角色运行 | 进程/Task、gRPC、真实协议及业务健康 |
| NATS/JetStream、Kafka、Redis、TDengine | 按真实第三方 OCI 镜像分别启动中间件容器，隔离真实卷与网络；不得以内存 Broker、Mock、Lite 替代 | 各容器镜像 ID、健康、Broker/Offset、独立 Redis/TDengine 客户端读回 |
| DCEMS | 启动未修改的真实 Vendor Server 容器及必需的数据库/配套容器，使用合法许可、独立数据；不能以模拟 Vendor 进程取代 | Vendor 镜像 ID、容器与进程健康、真实算法输出、工业协议读写及物理反馈；缺失则 BLOCKED |
| EnergyManager | 正式配置、真实 Redis/Commander 依赖及 wind-hub 实际镜像 | 控制周期、P/Q 下发、Watch、设备反馈、故障恢复均可独立观察 |
| 测试观察者 | 与被测业务实现独立的协议客户端及数据库客户端 | Golden Data、抓包、SQL 和时序对账 |
| EE | 真实 Kafka、Storage 与结果存储 | 样本与事件可回读，停止 Storage 后待查、恢复后补查 |
| Web Server 与 Web App | 正式服务镜像、静态发行物、隔离工作库与受信 HTTPS | 真实浏览器操作、授权、审计及下游回读 |

## 4.4 配置一致性与真实参数

**跨模块配置一致性验收。** Configuration 在同一 SQLite 读事务中对全部正式业务 View 规范化计算唯一全局 `config_hash`。

测试必须验证：不同 Service 在同一配置快照下取得相同 Hash；任意正式业务 View 数据变化导致全局 Hash 正确变化；

整库 Restore 后新 Hash 与 View 内容一致；配置加载失败/需重启时模块保留原活动 Hash；显式 Reload 成功后模块上报新 Hash；

CLI `config status` 的 SYNCED/OUTDATED/UNKNOWN 判定正确；跨无关业务 View 的变更也按全局 Hash 判定 OUTDATED。

仅数据库 Schema 版本 `meta_db_version.version` 承担结构兼容性，禁止使用 `meta_config_revision`、配置 CAS 及模块专属 Hash。

配置更新不自动 Reload。需独立检查 `config_revision` 的离线迁移和 Proto 保留字段号。业务级 `expected_revision` 单独校验。

Configuration使用独立Bootstrap，SQLite `meta_db_version.version=现行结构`表示Schema兼容性。

全部正式业务View唯一全局`config_hash`；业务Service冷启动或显式Reload获得完整类型化DTO并独立记录最后成功生效Hash。

恢复数据库不隐式触发下游Reload。Configuration自身的授权Common.ReloadConfig仅重载自身Bootstrap。

<p class="table-caption">表 4-3 冻结配置与网络身份</p>

| 配置类别 | 权威及执行前核验 |
|---|---|
| 管理DNS | 固定`configuration`，默认`configuration:50051`，不可回退固定IP；换IP必须重新解析 |
| 业务组件 | 统一受控 wind-hub OCI镜像、Service/Task/设备/点表正式配置、真实健康和权限 |
| 中间件 | NATS/JetStream、Kafka、Redis、TDengine均为真实服务容器；隔离卷及独立客户端读回 |
| Vendor | DCEMS真实未修改的Server和必要配套容器、合法许可证、真实工业协议和独立数据 |
| 工业网络 | G2现场`device_field`、G1场站`plant_control`、共享管理Bridge，真实协议身份、地址及方向 |
| 测试基线 | 每轮`run_id`、源激励、Golden Data、三个末端、两种控制路径、EE 结果及版本、故障窗口与分母执行前冻结 |

## 4.5 测试项目清理

专用环境清理仅作用于本轮拥有的资源。所有容器取消内存硬上限，保持 CPU 原配额，记录实际内存、交换、限流和退出原因。

保护线随独立对照配置记录，原基线保护线不变。先核时基、三路反馈身份、源和目标代次，再执行 B、独立 AVC、A 及故障矩阵。隔离模拟工单只验证恢复行为，不能充当正式审批。

# 5. 软件架构与接口契约验收

## 5.1 架构门禁与行为等价

<p class="table-caption">表 5-1 架构评审项与独立核验要求</p>

| 编号 | 对象 | 必查事项 |
|---|---|---|
| ARCH-01 | 分层 | 核对职责和实际依赖方向，组合根负责装配。 |
| ARCH-02 | 跨模块 | 跨模块只用允许的稳定接口，无私有实现穿透。 |
| ARCH-03 | 协议对象 | 检查直接与间接 Protobuf、生成枚举、返回消息回流和映射后的对象类型。 |
| ARCH-04 | 领域技术依赖 | 领域不操作 SQL、HTTP、RPC、消息客户端、进程及 Arrow 传输。 |
| ARCH-05 | 应用适配器 | 应用不构造或直接依赖具体适配器，检查隐藏回调及运行时注入。 |
| ARCH-06 | 循环依赖 | 区分 `TYPE_CHECKING` 和实际循环，干净进程变换导入顺序并启动。 |
| ARCH-07 | 公共接口 | 公共入口可用，私有函数无跨模块调用，包和镜像可加载。 |
| ARCH-08 | 源码责任 | 设计、源码、实际调用链三向对应，迁移后无同职双实现。 |
| ARCH-09 | 准入覆盖 | 15 个模块均有有效测试入口和原件，识别重叠及漏选。 |
| ARCH-10 | 行为一致性 | 逐项对照接口、DDL、控制时序、消息语义、回放及故障恢复契约。分别核对正常、异常与边界结果 |
| ARCH-11 | 状态所有权 | 每个状态有权威写入者，代次、重启与并发一致。 |
| ARCH-12 | 事务边界 | 明确事务范围，注入序列化、提交、外部副作用阶段失败。 |
| ARCH-13 | 并发资源 | 实测锁粒度、取消、背压和资源上限，无泄漏和跨资源饥饿。 |
| ARCH-14 | 兼容与废弃实现 | 查旧路径、无调用代码、冗余兼容层、无意义包装与空目录。 |
| ARCH-15 | 规则归属 | 业务决策有唯一责任层，协议映射和存储不得暗含业务分支。 |

第 10 项按总体设计、模块契约和已批准的工况核对，列出预期行为、实际证据及差异。第13项须以两个独立会话验证慢速远端命令查询期间其他会话仍可完成，设置受控屏障，在释放远端前观察无关请求完成。

等待期间切换风场、撤权或取消，验证迟到回执不得越权返回、覆盖新状态或触发重发。第15项追踪授权、回执归属及远端编排的实际调用层。不能以迁移文件或通过导入检查替代上述验证。

静态扫描须结合运行时类型、请求响应、持久化结果、重放和故障注入。对同一输入比对事件时间、状态、金额、控制时序、确认位置及失败恢复。随机标识只允许按关联关系归一化，不得忽略业务差异。

## 5.2 逐项取证范围

以下编号用于逐项追溯。每行按编号顺序列出检查对象。评审人逐项记录设计位置、源码路径、入口、原始证据和结论。仅移动文件或通过导入检查不能证明职责已经分离。

<p class="table-caption">表 5-2 架构整改逐项取证范围</p>

| 编号 | 按序检查的职责 | 关键反例或对账要求 |
| --- | --- | --- |
| WS-01 至 WS-06 | 身份授权、幂等事务、工作库切换、监控恢复、告警状态、命令回执 | 撤权重放、切库中断、断线补读、越限回差、迟到回执 |
| WS-07 至 WS-13 | 部署编排、分析作业、配置发布、确认单消费、HTTP 异常隔离、锁与取消、Arrow 传输 | 二次确认、并发消费、取消后副作用未知、冻结输入与库表及导出一致 |
| CFG-01 至 CFG-07 | 请求解码、策略规则、运行配置装配、EM 配置、EE 配置、离线接口、重启幂等 | 非法请求无写入，装配失败回滚，离线与在线一致，分别记录进程内和重启后的行为 |
| CMD-01 至 CMD-07 | 接纳幂等、设备调度、执行协调、终态判断、在途许可、未知结果隔离、会话管理 | 并发重复接纳、单设备顺序、跨设备进展、断连后的许可与隔离证据 |
| SINK-01 至 SINK-06 | 引擎初始化、适配器端口、进程监督、实时调度、结果类型、逐条确认 | 初始化中断、旧代迟到、部分成功、分区提交缺口与逐消息确认 |
| DEP-01 至 DEP-06 | 子进程、预检端口、计划生成、服务归属、多机失败恢复、互斥范围 | 外部实例保护、远端漂移、第二台中断、同机与跨管理机并发分别取证 |
| EE-01 至 EE-07 | 计费账期、窗口提交、结果复核、权限统计、回放取证、任务意图、服务生命周期 | 价窗相接和重叠、冷启动与再均衡、并发操作、撤权、分段续跑和重启 |
| OTHER-01 至 OTHER-09 | Core 公共能力、Contracts 共享校验、Collector 切换、Storage 位点与查询、Gateway 租约、仿真场景、EM 协调、CLI 命令、Web App 页面 | 核对依赖方向，注入代次变化、超时、切场和取消，对比同输入下的输出、位点和资源释放 |

## 5.3 接口注册与数据对账

按正式协议文件提取服务和方法，逐一与注册表、反射结果、客户端、配置绑定和运行权限对照。Common 九项须在每个适用服务实测，专用方法按服务逐一实测。对照请求和响应类型、缺省与显式零值、错误码、超时、撤权、流取消、首次快照及断点缺口。字段正确但单位、时标、对象归属或下游作用错误均失败。

HTTP 按方法与路径模板区分，实例化资源类别、动作、分页、空数据、失效版本和角色。逐个比较正式设计、前端发出、服务注册和真实效果。多态接口按业务动作拆分。登记仅在运行中发现的路由并核定归属，预览接口不得成为生产依赖。菜单预留与服务端已有能力分别核对，禁止把已要求的事件、录波或评价能力随预留菜单一起豁免。

对每次业务变化贯通风场、实例、版本、操作键、回执、时间窗口和终点标识。未透传统一标识时用可复核的关联表证明对应关系。按第11章独立计算源值、协议量化值、业务值和落库值，核对质量、缺口和误差界。

实时分支按新鲜度与覆盖率判定，可靠分支按身份逐条核对。JetStream 逐消息确认，Kafka 按分区连续前缀提交。分别注入非连续成功、重复、乱序和提交中断。确认不等于消费完成，协议应答不等于设备执行。

本设计不提供新的入站RPC/Proto；正式Common、Configuration与各模块软件设计是接口权威。本章规定真实服务的RPC注册、鉴权、错误以及观察验收。

以第15章规定的 HTTP、RPC、CLI 和菜单入口分别对照服务注册及实际调用。未经登记的预览端点不得替代正式接口。

本节以最新冻结的 Common、Configuration、Core、总体架构和各模块正式设计为权威，九项公共 RPC 包含 `Watch`，不能把仅有八项 Unary 的目标测试冒充完整覆盖。

工业协议客户端和真正工业 Server 是不同技术能力；部署缺少真实协议 Server 时标明阻塞，不以 mock Session 代替独立读回。

CLI/Compose 切换配置时必须区分 Configuration 的全部业务 View Hash、各模块最后成功生效 Hash 和业务设备级 `expected_revision`。

本场景依据Common 接口设计验证**九项公共 RPC**（八项 Unary、一项 Watch Server Streaming）及模块专属 RPC 的正式行为；

验收以真实服务注册、Descriptor、授权请求和业务结果为依据。缺失接口记录 `NOT_IMPLEMENTED` 设计—实现差异，实际场景 `BLOCKED/NOT_RUN`，不得以旧版或私有 RPC 替代。

<p class="table-caption">表 5-3 跨模块公共接口及生命周期验收矩阵</p>

| 用例 | 参与真实服务 | 输入/故障 | 可观察验收判据 | 实际执行裁决 |
|---|---|---|---|---|
| E2E-COMMON-01 | Collector、Sink、Storage、Commander、Gateway G1/G2、Data Generator、Configuration、EnergyManager、EnergyEvaluator（按适用性） | 九项 Common RPC 参数化探测（含 Watch `service.status`） | 服务身份、真实依赖、能力、指标、事件、诊断、配置查询与安全 Reload 语义一致；能力不冒报 | 设计验收要求；真实运行结果另行记录 |
| E2E-COMMON-02 | CLI → Configuration → 各业务服务 | 整库 Restore→全局 View Hash→显式 Reload→GetConfig→GetServiceStatus | 不自动 Reload；同一快照各 Service Hash 相同，失败保留旧 Hash；全局 Hash 与活动 Hash 比较正确 | 真实 GetConfig 应返回最后成功生效配置；接口缺失则记录 `NOT_IMPLEMENTED` 并阻断 |
| E2E-COMMON-03 | 任一业务服务及 CLI | 错误身份、越权、超时、非法请求、不可热切换 | gRPC 状态及返回值符合 Common 统一错误语义；无越权副作用 | 设计验收要求；真实运行结果另行记录 |
| E2E-COMMON-04 | 进程管理器与业务服务 | 启停、重启、在途操作、配置不合法、依赖失联 | 幂等生命周期、真实 READY、恢复无非法重复执行；服务状态与实际生效全局 `config_hash` 一致 | 设计验收要求；真实运行结果另行记录 |
| E2E-COMMON-05 | Collector → NATS/JetStream → Sink，Collector → Redis，Redis → G1，Sink → Kafka，Kafka → Storage → TDengine，DCEMS ↔ G1 → Commander → G2 ↔ DG，Redis → EM → Commander，Storage → EE | 真实数据和控制路径执行 | 三出口、工业协议控制闭环和真实持久化均有独立物证；无 Mock/Fake/Stub 冒充 E2E | 依外部环境及真实执行证据裁定 |
| E2E-COMMON-06 | 所有独立 CommonService，包括 Configuration、Commander、Collector、Sink、Storage、Gateway G1/G2、DG、EnergyManager、EnergyEvaluator（按部署实际范围） | Watch(service.status)：首次快照、状态变化、错误 Topic/Filter、未授权、慢消费、Gap、取消与进程重启 | `WatchFrame` 强类型 `GetServiceStatusResponse`、实例内单调序号、显式缺口、取消后连接/队列资源释放；不触发业务读写或提交控制 | 按真实RPC/Stream逐模块核验；未执行不得判PASS |
| E2E-COMMON-07 | Configuration → CLI → 所有业务模块 | 仅修改无关 Service 的正式 View、同 Hash Reload、异 Hash Reload 失败、Restore 后逐服务 GetConfig/Status | 同一数据库快照计算全局 Hash；独立时点读取应记录各自读取时标及对应 Hash，不要求跨时点必然相等；未受影响 Service 可更新活动全局 Hash 摘要但不得重建无关业务资源；FAILED/RESTART_REQUIRED 保留旧生效 Hash；Restore 不自动通知 | 按正式契约检查真实服务；未执行不得判PASS |
| E2E-COMMON-08 | Core、Collector、Commander、Gateway G1/G2、Sink、DG | ADS/Modbus TCP/IEC104 客户端驱动与 Gateway/Sink Server 能力互操作；在途旧 I/O 取消/超时及安全隔离 | Core 为宿主库不独立启进程；客户端固定 pyads/pymodbus/hat-drivers；Server 不用客户端库冒充服务端；超时不直接释放未收敛 I/O | 独立协议对端/容器逐能力核验，缺失时 BLOCKED/NOT_RUN |

上述测试的需求来源为各正式模块设计的《软件需求》与《用例视图》章节；实施时按正式需求 ID 重新生成逐模块参数矩阵，仅引用有效 UR 编号。覆盖率分母以实际定义的正常、边界、异常与恢复分支计算，并记录源码 SHA、目标 Schema 版本、全局 `config_hash`、pytest nodeid 及独立可复查证据。

## 5.4 命令与配置互操作

从正式 Proto 枚举每个服务的业务 RPC，验证正常、错误、撤权和中断。Configuration 的 11 项专用 RPC 按四组取证。

分别验证 `GetViewSchema`、`GetServiceRuntimeConfig`，视图的 `GetResource`、`ListResources`，授权源表的 `GetSourceResource`、`ListSourceResources`、`UpdateResources` 以及 `GetDatabaseInfo`、`CheckDatabase`、`ExportDatabase`、`RestoreDatabase`。

逐项核对 Common 的 GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose、GetConfig、ReloadConfig、Watch。

CLI 按正式语法验证指定目标部署（`deploy up <services>`）、`deploy up --all` 与业务服务重载。

配置重载使用 `windhub call <service_id> ReloadConfig` 和合法请求。快捷别名按 CLI 表 1-22 执行相同验收。

通过统一调用验证 RPC 不等于新增资源级 CLI 命令或独立 config check。

# 6. 模块独立验收

## 6.1 模块责任与真实边界

**统一规则的权威来源是《软件设计模板》第 2.8 节，模块独立测试与验收由各模块软件设计第10章规定，Common 按接口设计第7章，Web App 按页面设计第11章执行。** 测试层级、目录与标记遵守总体逻辑架构设计第6章。

真实协作、故障恢复与联合容量分别在 `tests/cross_module/` 和 `tests/e2e/` 及正式系统专项中取证。

各业务模块的 unit/module 用例在其生产装配、公开接口、资源安全和本模块 Adapter 真实协议能力范围内独立验收；

允许对上下游**其他业务模块**使用严格遵守冻结接口契约的替身，其他模块或完整系统尚未就绪不得单独阻断模块通过及下一模块开发。

模块 TC 与本文件的系统 TC 各自登记独立分母、nodeid、范围 marker 和执行证据，禁止通过跨模块 PASS 抵消单模块缺陷，或通过模块 Fake 证据宣称跨模块 PASS。

**验收归属示例**：EnergyManager 的 TC-01～05 仅归 `tests/energy_manager/`，可使用 Configuration/Redis/Commander/设备契约替身；

真实 Commander→Gateway→设备控制反馈归本文件相应分段或 E2E 用例。Sink 的 Kafka Producer→Broker 交付确认属于 Sink 模块 Adapter 验收，Sink→Storage→TDengine 真实联合落库属于本文件；

同一模块的多实例资源所有权属于其模块设计责任，跨 Configuration/CLI/多服务的部署治理另依各模块责任和系统级验收判定。

同一源码版本分别登记表 6-1所列15个模块。Web App 使用原生构建、组件及浏览器验证。Deployment 与 Web Server 分别提供真实引擎和真实服务证据。缺少任一模块的完整证据时不得签发系统准入。

## 6.2 模块核验清单

按模块设计中每项需求、用例、异常、配置、接口和专项表分别展开。逐项验证生产装配、公开接口、资源所有权、技术适配器和停机恢复。下表给出独立观察点，同一行涉及多种输入或动作时逐一取证。

<p class="table-caption">表 6-1 模块独立核验与后续联测</p>

| 模块 | 独立核验与反例 | 联测 |
|---|---|---|
| Core | 公开库安装、时间与质量语义、序列化、异常及资源释放 | INT-01～26 的实际调用方 |
| Contracts | 全量描述符、生成物、保留字段、兼容性及服务注册 | INT-11 |
| Configuration | 引导、工作库与运行库、整库恢复、跨视图哈希、显式重载失败回退 | INT-09、13、17 |
| Data Generator | 初值、步长、模型约束、录制与指令执行步 | INT-01、08 |
| Gateway | G1 与 G2 的角色隔离、映射、代次、权限、租约及协议重连 | INT-01、03、06、08 |
| Collector | 采样计划、设备归属、时标、质量与批次确认 | INT-01、02、18 |
| Sink | 可靠确认、分支隔离、在途 IPC、超时与进程清理 | INT-02～05、12 |
| Commander | 设备顺序、去重、授权、未知写入及恢复 | INT-06～08、10 |
| Storage | 结构版本、位点与物理持久化、查询、导出及恢复 | INT-05 |
| EM | 控制周期、算子顺序、限值、试验回退与失权 | INT-04、07、10、13 |
| EE | 窗口、结算、独立查询、缺口、重算、审核与权限 | INT-12、13 |
| Deployment | 计划、离线制品、引擎身份、并发互斥、回退与资源清理 | INT-13、16、26 |
| CLI | 交互、脚本、授权、诊断、流取消、退出状态与错误输出 | INT-09、15 |
| Web Server | 会话、项目、部署、监控、告警、故障、录波、能量、探索、治理与审计 | INT-13～26 |
| Web App | 路由、可见操作、主题和视口、权限、图表真值、失败恢复 | INT-14、19～26 |

# 7. 跨模块集成测试

## 7.1 分段矩阵

先完成所有必要真实模块组合的分段集成（INT），再执行完整业务 E2E；INT 复用配置、设备真值、容器和协议观测工具，不替代任何完整 E2E。

先执行 INT-01～13，再执行 INT-14～26。正常与拒绝路径均须观察下游，失败时定位第一处分歧。仅 HTTP 状态、端口连通或容器存活不足以通过。

<p class="table-caption">表 7-1 分段集成执行组与正式 TC 追溯</p>

| 编号 | 实际协作 | 重点断言、观察点与反例 | 关联用例或接口 |
|---|---|---|---|
| INT-01 | G2+DG 模拟 PLC→Collector | Modbus/IEC104/ADS 真采集、身份、质量、时间 | XMOD-TC-001-01 |
| INT-02 | Collector→NATS/JetStream→Sink | 采集帧、实时/可靠交付、异常与恢复 | XMOD-TC-001-01 |
| INT-03 | Collector→Redis→同一 Modbus G1↔DCEMS | Vendor 实际 Modbus 测量读取和寄存器映射 | XMOD-TC-004-01、E2E-TC-002 组 |
| INT-04 | Collector→Redis→EM | 真实输入、质量、时标、周期状态 | E2E-TC-006 组 |
| INT-05 | Sink→Kafka→Storage→TDengine | 记录身份、Offset、持久化和历史查询 | XMOD-TC-003-01 |
| INT-06 | DCEMS→同一 G1→Commander | Modbus 控制写入、G1 转换、Commander 受理与拒绝 | XMOD-TC-004-01 |
| INT-07 | EM→Commander | 逐机 P/Q、授权、命令和 UNKNOWN | E2E-TC-006 组 |
| INT-08 | Commander→G2+DG 模拟 PLC | 三协议真实写、DG 执行、反馈再采集 | XMOD-TC-004-01、E2E-TC-006 组 |
| INT-09 | Configuration→各业务 Service / CLI | 全局 Hash、DTO、Reload、真实部署 | XMOD-TC-002-01 |
| INT-10 | DCEMS、EM、G1、Commander、模拟 PLC | 受控切换、失权、同设备控制冲突及 Fencing | E2E-TC-007 组 |
| INT-11 | 各公共/专用 RPC 提供方 | 真实 Descriptor、九项 Common、权限和错误 | 第5章及相关正式 TC |
| INT-12 | Sink → Kafka → Storage → EE | 业务值、时间范围、重复时标、缺口和同版本复算 | E2E-TC-008-01 |
| INT-13 | Web Server → Configuration、Deployment、EM、EE | 工作库隔离、计划和启动、授权、试验与评价可追踪 | E2E-TC-008-01 |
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

本表 INT 编号为执行组，不新增或替换正式 TC ID；一个 TC 可能跨多个分段，全部分段与正常/异常/恢复独立断言完成后才可以给该 TC 判 PASS。不得减少第8章已有正式用例分母。

## 7.2 工业协议与故障恢复

**PLC 侧协议与 DCEMS 场站接口属于不同边界**。现场 PLC 及开发测试 G2+DG 模拟器需要覆盖 Modbus TCP、IEC 104、ADS；DCEMS 与唯一 G1 之间始终使用 Modbus。协议覆盖为强制真实测试维度，不得因某一协议未具备而删减对应验收项。

<p class="table-caption">表 7-2 PLC 工业协议与四项业务 E2E 的覆盖矩阵</p>

| PLC 协议 | 真实采集 | Sink 三出口 | Commander 控制执行与反馈 | DCEMS 全闭环 | EM 全闭环 | EE 在线评价 | 故障恢复 |
|---|---|---|---|---|---|---|---|
| Modbus TCP | 必测 | 必测 | 必测 | 必测 | 必测 | 必测 | 必测 |
| IEC 104 | 必测 | 必测 | 必测 | 必测（G1↔DCEMS 仍为 Modbus） | 必测 | 必测 | 必测 |
| ADS | 必测 | 必测 | 必测 | 必测（G1↔DCEMS 仍为 Modbus） | 必测 | 必测 | 必测 |

E2E-TC-001、E2E-TC-002、E2E-TC-006 等不带末尾序号的写法表示用例组，执行与计数使用第8.4节完整编号。

每个协议至少覆盖连接、设备/点表身份、类型/字节序/单位、质量/时标、真实写入、超时/断线/重连、权限和 UNKNOWN、DG 状态真实变化与反馈再采集。

还必须覆盖多协议设备同时运行时的采集任务、地址空间、设备身份及命令互不干扰。各协议的实际读/写能力先与相关冻结模块设计及生产 Adapter 对照；

无法实现的场景标记 BLOCKED/NOT_RUN 和对应代码缺口，不得以测试客户端或协议 ACK 虚构 PASS。

ADS 对端可使用独立运行的工业网关 ADS 服务进程。必须通过真实 ADS/AMS 网络报文和独立读回验证，进程存活或端口可达不足以通过。

覆盖读写、通知注册与取消、断线及重连。网关缺少某项能力时应使用具备该能力的独立软件对端补测，缺证据的项目单列阻断。不得用进程内替身代替真实通信。

TwinCAT PLC 实机兼容性不纳入软件验收分母，未测不计 PASS。

F-08 在隔离的软件环境中分别注入写前崩溃、写后回执丢失和延迟写，实际终止并重启进程。关联调用身份、请求 ID、命令 ID、协议帧、对端写入次数及审计。

确认未发送时为 `NOT_SENT`，无法确定时为 `UNKNOWN`。核对重复查询和重启均不增加旧写次数，旧写未收敛时拒绝冲突请求，收敛后以新 ID 验证新命令仅执行一次。

EnergyManager 分支须核对新周期输入及重新计算结果。不得以外部授权回执代替在途写入检查。

协议变体参数化到 XMOD-TC-001-01、XMOD-TC-004-01、E2E-TC-001-01、E2E-TC-002-01、E2E-TC-006-01 和 E2E-TC-008-01 等适用用例；

原有正式 TC 不删除，实际参数化 nodeid、源模型记录、真实协议证据、Commander 短期查询及独立读回均分别登记分母和结论。

## 7.3 部署、互斥及交付责任

单机验收仅授予单机单 Docker Engine 的技术资格。手动、CLI 和 Web 部署分别取证。验证实际引擎标识、候选镜像、配置摘要、网络、端口、卷和容器归属。演练只准操作绑定演练身份的独立项目。不得借用默认生产项目或覆盖已存在的资源。双引擎联合管理和跨管理机争用保留为扩展部署前的必验项，不计入单机资格。

同一风场按有功与无功分别互斥。有功覆盖 AGC、PFR、INR，无功覆盖 AVC、PVR。操作员必须显式退出对应通道全部自动模式，待在途控制收束，再申请设备级人工设定或解除。

启动时未投入、目标过期、输入中断及服务关闭均不等于人工许可。服务、设备使能、独立遥测、来源授权、联锁、有效期、限幅和斜率仍须有效。

禁止隐式接管。存在人工占用、在途写、试验、隔离或状态不明时拒绝重新投入相应自动模式。完成解除与回读后须显式投入，并等待新目标。

不同通道独立，仍受联合能力约束。保护、急停沿用专用安全路径。场级调度输入只在自动模式中消费，不能冒充人工直写。

实时通道停机清空未发缓存，不恢复过时值。普通历史按 Delivery 独立结算。入队不解除来源责任。选中数据在同代 Kafka 主题的 Broker 明确确认后即完成交付。

逐条异步发送普通 JetStream ACK，不等待服务端回执，发送失败计数后释放本地记录。已验证的零匹配直接确认，非法输入须完整持久交付 DLQ 后确认。

超限、超龄、依赖异常和未决写均不得冒充过滤成功。 已有快照独立核查，禁止与源重投形成双重责任。控制和必要归档仍独立验收。

核对同轴混合模式、初始停用、切换竞态、异轴、解除失败、旧目标失效、实时缓存重启为空、历史重投和重复处理。不得用模拟结果替代实机证据。

# 8. 完整业务用例与数据控制闭环

**标准交付与工业输入验收。** 下表六项独立裁决，分别记录首次执行、重跑和最终候选的结果与证据。各项均须满足规定的测试节点、独立审查与定量门槛。API 和单机控制证据只覆盖对应入口，不替代工业输入验收。

<p class="table-caption">表 8-1 现场业务验收工况及预期结果</p>

| 编号 | 使用正式发行能力执行 | 通过依据 |
|---|---|---|
| SITE-01 | 隔离空环境仅安装发行包，使用标准库及厂商配置初始化 | 无测试目录、人工 SQL、临时脚本或手工点表补丁即可启动，默认无现场写授权。逐点比对配置与实际运行对象 |
| SITE-02 | 标准型号只改 IP，按 3 台、30 台、缩回 3 台顺序演练并重复应用 | 设备及任务无重叠，公共地址不漂移，旧数据可按原定义解释，缩容未决责任受保护。注入冲突、过期预览和切换失败验证回退 |
| SITE-03 | DCEMS 电网和集控模式通过 G1 Modbus TCP 读取上游装置 | 核对场站变量真实接收、调度来源、P/Q 分配、专用动作、协议写入、独立反馈及归档。检查单位、符号和反馈串轴。禁止 API 替代 |
| SITE-04 | EM 经 Redis 接收五模式工业输入，另测内部 PFR、INR、PVR | 实测每种动作进入、稳定、退出、过期、撤控与重触发。逐事件复算目标、基准、限幅及下发结果 |
| SITE-05 | 联合竞争、短脉冲、乱序、坏质量、断线、重启与恢复 | 覆盖 INR 抢占 PFR 后原事件恢复、PVR 抢占 AVC、三种快速动作同时有效、单通道异常及联合闭锁。无重复增量、补发旧目标或失权写入 |
| SITE-06 | 在 Web 与 CLI 预览、发布、投退及独立回读，重启后复核 | 权限、审计、冲突阻止、实际状态与运行身份一致。标准项目操作可由实施人员按随包说明复现 |

**计数与证据。** 七设备基准与工业输入两场各自连续运行至少 600 秒。分别据冻结设备、采集周期、倍率和点表子集重算各出口分母。

逐项关联上游产生、G2 线上值、实际采集、Sink 交付、控制系统接收、计算、提交、执行、独立反馈及历史回读。外部测试工具只负责驱动正式模拟能力、独立观测及故障注入。

缺少必要映射仅影响相关项，继续其他项目，禁止把未验证项计入交付通过。无需实体 PLC。软件交付结论不代替现场核验、正式审批及生产准入。

## 8.1 系统业务场景

系统需求 SYS-UR-01～11、业务用例 SYS-UC-01～11 与表中同尾号测试一一对应，跨场景关系由第7章和第15章给出。

每行第二列定义业务目标及参与方，第三列定义执行步骤与预期，第四列定义边界、异常与恢复。按尾号分别登记正常 N、边界 B、异常 E、恢复 R，逐分支给出原始输入、独立预期、实测及结论。

编号示例为 `SYS-UR-01`、`SYS-UC-01`、`SYS-SC-01-E`、`SYS-TC-01`，同类分支追加顺序号。所有涉及设备动作的试验均在隔离软件环境进行。

<p class="table-caption">表 8-2 从用户任务到独立可观察结果</p>

| 编号 | 目标和来源 | 初始条件、操作及应有结果 | 边界、故障与恢复 |
|---|---|---|---|
| SYS-TC-01 | 空环境建场，WEB-10～12、E2E-UC-003/008 | 无工作卷，从原库生成工作库，创建风场、绑定点表、部署后核对停止状态，显式启动后观察首批真实样本 | 已有工作库时不得覆盖，损坏导入拒绝，中断后重启核对两库及实例唯一性 |
| SYS-TC-02 | 版本发布，XMOD-UC-002 | 两人同基准编辑，保存并发布一版，核对正式摘要，再通知目标实例并逐个回读 | 第二人旧基准拒绝，单实例掉线时保持部分生效记录，恢复后显式补通知 |
| SYS-TC-03 | 运维查询，CLI TC-01～07 | 使用只读和管理身份执行第10.3节各组，核对服务端请求、输出及进程终态 | 空结果、非法输入、撤权、断流与中断，恢复后新会话不继承旧权限 |
| SYS-TC-04 | 实时监视与历史，E2E-UC-001 | DG 产生可辨识阶跃，三出口同窗核对，页面对比实时、历史和跨页统计 | 窗口端点、同时间戳、坏质量、断流和迟到样本，补读后无伪连续段 |
| SYS-TC-05 | 事件处置，WEB-02 | 按冻结规则从源驱动越限、持续、恢复、确认和录波，逐个核对迁移与文件摘要 | 等阈值、回差、抑制、并发确认、先恢复和重启，恢复后开放事件唯一 |
| SYS-TC-06 | 控制与权限，E2E-UC-002/006/007 | 分别以正式 DCEMS、EM 及获准页面操作验证请求、执行、反馈与再采集，按权限切换 | 限值两侧、旧授权、未知回执、远端阻塞及恢复，禁止重复动作或双主控制 |
| SYS-TC-07 | 试验及评价，E2E-UC-008 | 分别执行自然事件和主动试验，核对退出回退、在线结果、同版复算、异版差异及复核 | 保持恰好20秒和超过20秒，跨账期、重启、再均衡与 Storage 离线，禁止重复计费和跨缺口判定 |
| SYS-TC-08 | 分析与归档，WEB-07～09、14 | 冻结源窗口，执行分析、归档及下载，按独立输入复算，核对数据库、Arrow、导出与血缘 | 空窗、配额、取消和迟到结果，同时篡改循环谱及损伤仍须拒绝，恢复后不得出现错误归档 |
| SYS-TC-09 | 多机运维，E2E-UC-003 | 两入口复核计划，跨引擎部署、启停、升级及回退，核实镜像、卷与角色 | 同资源竞争、第二台中断、回执未知，先逐机核对再显式恢复，外部实例不变 |
| SYS-TC-10 | 身份与隔离，WEB-15、16 | 两风场、两会话、相同业务键，切场后独立查询文件、订阅、偏好与审计 | 确认临界过期、撤权、重放、审计写失败，恢复后重新授权且日志序号与前驱连续 |
| SYS-TC-11 | 全系统恢复，E2E-UC-005 | 创建独立备份，记录跨库一致性水位，在空环境按依赖顺序恢复并核对业务结果 | 备份损坏、提交前后终止、旧卷回退及未决控制，禁止重发，恢复后对账并验证新业务 |

独立业务、联合试验及受限故障分支分开编号。每次完整链路试验均按第4、11、14章封存原件。对第6项分别保留 CTRL-01～10 和 EM-E2E-01～10。

单机恒风、单独接口越界拒绝均不替代完整用例。CTRL-02、04 仍须执行，CTRL-05、06 须按对应条款签发实测工况并验证真实扰动及响应，未取得条件记阻塞。湍流和下游限幅另行验证。

## 8.2 数据与控制闭环

### 8.2.1 三个出口的统一数据流

所有页面和命令触发的业务须关联下游回执、执行结果及独立回读。控制路径不得将查询、受理或协议成功充当设备反馈。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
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
  STO --> EE["EnergyEvaluator 按时间范围评价"]
  K --> STO["Storage Service"]
  STO --> TD[("TDengine")]
  CMD -->|"PLC 工业协议控制"| G2
```

<p class="figure-caption">图 8-1 三条 Sink 出口、两种可切换控制路径及统一 PLC 边界</p>

图中 G2+DG 是**一个模拟 PLC**；在生产环境应整体替换为现场真实 PLC，而非在现场 PLC 前额外增加 G2。

DCEMS 和 G1 的 Modbus 读写必须为同一业务接口，DCEMS 不直接调用 Commander。Storage 只承担历史存储职责。

联合 E2E 必须保留单一 `run_id` 的三出口对账和真实控制反馈。

### 8.2.2 反向控制路径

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

<p class="figure-caption">图 8-2 DCEMS 唯一 G1 读写、Commander→PLC 执行与真实再采集</p>

COMMANDER→PLC 是正式逻辑目标，在开发测试中具体是 Commander→G2→DG，禁止 Commander 直接绕过 G2 修改 DG。控制协议 ACK、Commander ACCEPTED、DG 模型执行与再次采集均须分别留证；任何一步不得单独宣称完整闭环。

### 8.2.3 EnergyManager 控制闭环与真实边界

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  subgraph PLC["模拟 PLC"]
    G2["Gateway G2"]
    DG["Data Generator"]
    G2 <--> DG
  end
  G2 --> C["Collector"] --> N["NATS/JetStream"] --> S["Sink"]
  S --> K["Kafka"] --> STO["Storage"] --> EE["EE 独立评价"]
  S --> R[("Redis")] --> EM["EnergyManager"]
  EM --> CMD["Commander"]
  CMD --> G2
  S --> G1["同一个 Modbus G1"]
  G1 <-->|"测量读 / 控制写"| DC["DCEMS"]
  G1 --> CMD
```

<p class="figure-caption">图 8-3 DCEMS 与 EnergyManager 两条替代控制方案</p>

EnergyManager 的真实输入必须来自Collector 直写的 Redis，指令通过正式内部接口进入 Commander。

DCEMS 的真实输入和输出均是同一个 G1 的 Modbus 接口，G1 负责转换转发。对相同 PLC 工况分别执行两套控制闭环，保留各自能力、输入、命令及物理反馈；

策略不同不得强行要求所有数值输出相同。双主站并存场景只验证明确授权下的切换、隔离与越权拒绝。

## 8.3 用例、场景与测试标识

<p class="table-caption">表 8-3 正式UC/SC/TC索引</p>

| UC | 目标 | 系统级 UR | SC | TC |
|---|---|---|---|---|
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
| E2E-UC-008 | 在线评价与试验管理 | XMOD-UR-01、XMOD-UR-10 | E2E-SC-008 | E2E-TC-008-01 |

## 8.4 用例与验收步骤

12 项用例（4 项 XMOD、8 项 E2E）均使用真实启动的业务和第三方容器，其正常、异常、恢复分支分别记载独立证据；不得将下游直写、Mock、Fake、Stub、替代Vendor Server的测试或单模块函数测试计为本章TC通过。

独立测试执行者在授权的隔离 Docker 环境启动、激励和注入故障。每项 TC 按同一运行标识和源窗口分别验证正常 N、边界、非法或失效输入 E、解除故障后的恢复 R。

记录镜像 ID、Docker 项目与网络、配置哈希、服务与任务、实际请求响应、抓包、源与末端回读、故障及恢复时标、参数化节点和独立报告。未运行记 `NOT_RUN`，缺少任一必经真实服务或观察点不得判通过。

### 8.4.1 XMOD-TC-001-01 G2→Collector→NATS→Sink

<p class="table-caption">表 8-4 XMOD-TC-001-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | XMOD-TC-001-01；XMOD-UC-001；XMOD-SC-001-N、XMOD-SC-001-E、XMOD-SC-001-R；XMOD-UR-01、XMOD-UR-02 |
| 测试范围与环境 | cross_module/functional |
| 前置条件 | 固定 G2 场景/已启用双通道；真实 G2、Collector、NATS、Sink，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | DG 发采样事件，经 G2/Collector 到 Sink；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 设备/质量/时间/批次身份一致；异常及恢复：失联、不合法质量不得编造 GOOD/丢失可靠 ACK；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.2 XMOD-TC-002-01 Configuration→业务服务显式 Reload

<p class="table-caption">表 8-5 XMOD-TC-002-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | XMOD-TC-002-01；XMOD-UC-002；XMOD-SC-002-N、XMOD-SC-002-E、XMOD-SC-002-R；XMOD-UR-01、XMOD-UR-06、XMOD-UR-09 |
| 测试范围与环境 | cross_module/functional |
| 前置条件 | 整库合法恢复、相同/变化全局 View Hash、无关服务 View 变化、非法文件；Configuration + 业务服务，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | RestoreDatabase 后显式调用业务 ReloadConfig，查询 GetConfig；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | Configuration 全局 Hash 和模块实际生效全局 Hash 可独立读取；SYNCED/OUTDATED/UNKNOWN 可复验；异常及恢复：不自动 Reload，失败不可半生效；Hash 不可读取时 UNKNOWN；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.3 XMOD-TC-003-01 Sink→Kafka→Storage→TDengine

<p class="table-caption">表 8-6 XMOD-TC-003-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | XMOD-TC-003-01；XMOD-UC-003；XMOD-SC-003-N、XMOD-SC-003-E、XMOD-SC-003-R；XMOD-UR-01、XMOD-UR-02、XMOD-UR-07 |
| 测试范围与环境 | cross_module/reliability |
| 前置条件 | 可靠消息、混合设备、数据库故障；真实 Kafka、TDengine、Sink、Storage，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | 交付可靠消息并注入消费和持久化故障；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | Kafka ACK/offset 与物理行完整性关联；异常及恢复：持久化前不可 ACK，失效 pin 不得错误重放；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.4 XMOD-TC-004-01 G1→Commander→G2→DG

<p class="table-caption">表 8-7 XMOD-TC-004-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | XMOD-TC-004-01；XMOD-UC-004；XMOD-SC-004-N、XMOD-SC-004-E、XMOD-SC-004-R；XMOD-UR-01、XMOD-UR-03 |
| 测试范围与环境 | cross_module/functional |
| 前置条件 | 有效控制、旧 Fencing、错误设备身份；真实 G1、Commander、G2、DG，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | 写入 G1 控制，经 Commander 追踪 G2 到 DG；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 请求状态与物理模型反馈一致；异常及恢复：旧授权/错设备不能执行；仅 ACK 不可成功；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.5 E2E-TC-001-01 DG 同源 DCEMS/Redis/TDengine 三出口

<p class="table-caption">表 8-8 E2E-TC-001-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-001-01；E2E-UC-001；E2E-SC-001-N、E2E-SC-001-E、E2E-SC-001-R；XMOD-UR-01、XMOD-UR-02 |
| 测试范围与环境 | e2e/functional |
| 前置条件 | 真实单源 `run_id` 与全部启用出口；全链 Compose、真实 Vendor 许可，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | 同源刺激并独立从三个末端读回；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 数据身份、值、质量、因果可独立对账；异常及恢复：任何末端不新鲜/断链/旁路不计 PASS；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.6 E2E-TC-002-01 DCEMS AGC/AVC/PFR 控制与反馈

<p class="table-caption">表 8-9 E2E-TC-002-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-002-01；E2E-UC-002；E2E-SC-002-N、E2E-SC-002-E、E2E-SC-002-R；XMOD-UR-01、XMOD-UR-03 |
| 测试范围与环境 | e2e/functional |
| 前置条件 | 真实 Vendor 算法与可控制物理源；合法 Vendor、G1/G2、Commander、DG，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | Vendor 产生控制→G1→Commander→G2→DG；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 执行状态、目标量与后续物理真值一致；异常及恢复：未授权/无物理反馈不能伪造控制闭环；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.7 E2E-TC-003-01 真实容器安装与 CLI/Compose 等价

<p class="table-caption">表 8-10 E2E-TC-003-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-003-01；E2E-UC-003；E2E-SC-003-N、E2E-SC-003-E、E2E-SC-003-R；XMOD-UR-01、XMOD-UR-06、XMOD-UR-09 |
| 测试范围与环境 | e2e/functional |
| 前置条件 | 独立 Configuration、镜像 digest、真实网络；真实 Docker/隔离 Project、工业网络，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | 先后执行手动 Compose 和 CLI 部署；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 同样容器集、hash 与最终出口读回；异常及恢复：不能误启停 Vendor/Configuration 或删除外部资源；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.8 E2E-TC-004-01 全链共同负载能力测量

<p class="table-caption">表 8-11 E2E-TC-004-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-004-01；E2E-UC-004；E2E-SC-004-N、E2E-SC-004-E、E2E-SC-004-R；XMOD-UR-01、XMOD-UR-08 |
| 测试范围与环境 | e2e/performance |
| 前置条件 | 30/100/300 台、500 点、10 Hz；全链真实三出口与容量监测，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | 固定实测工况持续采样并观察全部出口；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 吞吐/时延/CPU/RSS/积压能力曲线和数据对账；异常及恢复：超载不能伪造能力达标或丢失已受理可靠消息；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.9 E2E-TC-005-01 全链故障与长稳

<p class="table-caption">表 8-12 E2E-TC-005-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-005-01；E2E-UC-005；E2E-SC-005-N、E2E-SC-005-E、E2E-SC-005-R；XMOD-UR-01、XMOD-UR-07 |
| 测试范围与环境 | e2e/reliability |
| 前置条件 | 网络、进程和中间件故障与持续采样；真实隔离 Stack、故障注入许可，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | 逐项注入故障并进行连续长稳观测；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 故障/恢复时序、三出口新鲜度、完整性和资源轨迹；异常及恢复：错控制、旧值伪新、可靠消息静默丢失必须 FAIL；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.10 E2E-TC-006-01 EnergyManager 真实控制闭环

<p class="table-caption">表 8-13 E2E-TC-006-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-006-01；E2E-UC-006；E2E-SC-006-N、E2E-SC-006-E、E2E-SC-006-R；XMOD-UR-01、XMOD-UR-04、XMOD-UR-09 |
| 测试范围与环境 | e2e/functional |
| 前置条件 | DG 经采集链与 Redis 到 EM；有效目标及设备状态；真实 EM、Redis、Commander、G2、DG，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | EM 分配→Commander→G2→DG→再次采集；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | 周期 ID、逐机设定值、`request_id`、实际 P/Q、下一采样窗；异常及恢复：失效输入、无权、UNKNOWN、Reload 失败不得产生不安全命令；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.11 E2E-TC-007-01 双控制路径授权与隔离

<p class="table-caption">表 8-14 E2E-TC-007-01 真实容器测试用例</p>

| 字段 | 真实执行与验收要求 |
|---|---|
| 测试用例及关联 | E2E-TC-007-01；E2E-UC-007；E2E-SC-007-N、E2E-SC-007-E、E2E-SC-007-R；XMOD-UR-01、XMOD-UR-05 |
| 测试范围与环境 | e2e/reliability |
| 前置条件 | 正式设备授权归属、两侧真实请求；真实 DCEMS/依赖容器、EnergyManager、Commander、G1/G2、DG，所有必经组件真实启动并经健康/业务检查；记录镜像SHA、容器运行状态、Configuration全局Hash、Service/Task和真实终端可达性 |
| 执行与观测 | 分别验证授权控制，再注入无权及旧 Fencing 请求；对各必经真实模块及末端使用独立协议/数据库观察工具，记录实际时标和输出 |
| 验收判据 | Commander 授权账本、两侧命令、Gateway 抓包、DG 真实反馈；异常及恢复：未定义并行控制授权时禁止同设备同时写入；故障解除后经完整源到末端重复激励/读回，不得以替身或旁路补齐；任何必经真实服务/观察点缺失时不得PASS |

### 8.4.12 E2E-TC-008-01 在线评价与试验管理

**XMOD-UR-01、XMOD-UR-10。** 先分别按第9.6节核对两类控制源的自然事件，再在 B-SIM 执行主动试验。

管理员在隔离环境通过 Web 发布经过验证的方案。授权调试员经 EM 试验，评价员在 EE 查询自然及试验事件，审核员独立复核。

覆盖 EM 的 TC-02、TC-03、TC-05、EE 与 Web Server 的 TC-01 至 TC-09。按 E2E-TC-008-01 的正常、异常、恢复分支逐项对账。控制以 G2 与 DG 的真实协议反馈为准，评分不能替代执行证据。

**环境与输入。** 使用同一构建的真实服务、独立工作卷和项目。G2/DG 提供可复现实测源，经 Collector、JetStream、Sink、Kafka business Delivery 经 Storage 供 EE 查询。

A-SIM 核对同一 G1 的实测与写入，B-SIM 将实时生产输入经 Redis 送达 EM。Web 经 HTTPS 发起授权操作。按实际生成信号和采样时间独立复算，不向中间件直接注入评价结论。

1. **E2E-SC-008-N。** 空工作卷首次初始化，逐表核对协议、单位、点及点表的主键与行数。追加风场，分别保存、发布、通知和核对。单项及全部部署验证停止状态，显式启动后验证任务。执行单机、群组、重复和参数扫描，核对每轮控制权、退出恢复和评价版本。以 EM、Commander、设备反馈和浏览器四方证据对齐时序。
2. **E2E-SC-008-E。** 同一设备按 10 Hz、连续风稳及默认门槛分别施加保持恰好 20 秒（20.0 s）与超过 20 秒一个采样间隔（20.1 s）的真实采样序列，前者不入选，后者入选。另测无响应、质量缺失、跨月窗口和重叠条款。核对候选排除、合同判定、未稳定与数据不足的区别。断开 Storage、重启 EE、切断 Watch、撤销权限、制造失效发布基准和确认前掉线。验证无重复试验、无伪造发令时间、跨场泄露为零。无 EE 时生产周期仍继续。
3. **E2E-SC-008-R。** 恢复服务后核对分区前缀、原始样本标识、持久事件键与重复数。比较已保存的原判、同版重算及异版差异。没有历史证据的区间必须保留缺口。同号重试只执行一次。并发重算、删除按序，按机组和事件起点核对范围。试算、失败片段不能改变原结果。核验微秒精度、算法摘要、样本数、在线提交间隔及跨分区回滚。通过不依赖 EM 的第三方实测目标和反馈重复在线评价。

**裁决。** 同一 `run_id` 下保留输入时标与质量、配置版本、分区范围、响应指标的独立预期、误差边界、浏览器回执、台账、审计和原始库前后摘要。正式全链场景在隔离可控时钟环境跨账期，禁止改动生产时钟。实际时间分辨率不足的场景列为未验证。任一越权、重复控制、事件重复计费、未经证实的合格或重启重发均判失败。

## 8.5 历史数据与物理时标

D12 历史三等级核对采用预热相位和 100 毫秒采集计划，以独立留存的 Collector 采集帧核对 Storage RPC 和 TDengine。DG 已发布源用于核实供给代次和诊断相位。故障恢复另核对故障窗口的真实供数与重放。

实际时标在冻结容差内一对一归槽，同槽多行判冲突。源值核验仍使用未经取整的实际时标，实际行键须逐微秒一致。较密的模型步不增加应采槽。

缺槽、重复、越界、非良好、值或身份不一致均须失败。时间容差仍为 20 毫秒，覆盖率仍为百分之百。三等级须在同一稳定观察窗逐槽对照。

CTRL-05、06 的频率与变化率须同代、同设备、同步号且同时标。CTRL-08 仅靠值或邻近时刻不得解除旧命令嫌疑。容量三出口与 Storage 独占测试分开判定。

# 9. 控制与评价专项验收

## 9.1 DCEMS 控制与执行证据

<p class="table-caption">表 9-1 DCEMS 控制闭环测试矩阵</p>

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

**控制验收边界。** CTRL-01 按对应物理量选择响应通道，同时保留全部反馈约束。CTRL-03 先确认场站入口与成员范围，不得将单机写入当成场级分配。

CTRL-02、04 须执行完整用例，未执行不得通过。CTRL-05、06 仅在签发清单显式指定 MEASURED 时测量扰动、同一步频率及变化率和现场功率反馈，逐阶段留存，不能据此认定调频或惯量闭环达标。正式资格模式仍要求批准的判据。

**单机跟踪和越界。** 恒风工况单独签发，固定风速和风向，关闭湍流，仅验证确定性跟踪，保留各阶段原功率区间、样本数和期限。

湍流工况单列报告。对于 DCEMS 的 0～2000 kW 有功入口，显式签发的 4500 kW 越界负例必须返回指定范围错误，保留 G1 历史锚点，观察窗内无目标写入且 DG 连续步设定不变。应答拒绝不证明下游限幅执行，原下游限幅试验仍需单独证明。

**正常轮询验收（COL-PR-01）。** 逐台、逐频率执行[Collector 设计](Collector_软件设计.md)第 1.3 及第 10 章的 99.9% 准时判据。

预先确定配置、启用设备、起始相位、主窗和计划槽，按时完成、迟到、跳过、读取失败互斥。十机 60 s 的 5 Hz 和 10 Hz 主窗分别共 3 000 和 6 000 槽，各台允许不准时数均为零。600 s 连续启用时，5 Hz 每台 3 000 槽最多 3 槽不准时，10 Hz 每台 6 000 槽最多 6 槽不准时。第 12 章指定容量场的 99% 源覆盖率不参与轮询准时裁决。

不得以采到的条数作分母，不得跨场、跨频率抵销。记录逐机准时率、整轮全部准时率、最长连续缺口、至少 100 ms 的次数、P50/P95/P99/P99.9 和最大值。无计划槽不适用，计划或实际证据不全不得判通过。

验证收到的有效迟到数据按真实时标只保留一次，已关闭时隙不重入、不补采。质量、未采、通信失败、控制写入、实时过期、可靠历史对账和 EE 连续性分别按原标准判定。准时率不能抵销其他失败。短场仅评价其自身样本，不能代替容量、长稳或正式门禁。

**跨周期采集。** 在十机轮询中分别注入跨一个周期、跨多个周期但未达通信超时的响应，再验证通信超时和实时到期。按实际请求、跳过时隙、迟到读取、逐点质量和历史行键分别对账。有效读取只交付一次，禁止补采或对齐到计划时间。实时到期后禁止使用，历史仍可核验。时序与数据完整性分开裁决，保留原周期要求。

**物理时标诊断。** 按单点窗口内唯一且一一对应的 Modbus FLOAT32 值报告采样时刻与 DG 时刻之差。重复数值不认领，诊断不得替换原覆盖率或更改时间容差。

**CTRL-07 同设备并发。** 逐请求核对受理 FIFO、协议回执、截止和模型记录。同一步连续设定允许覆盖，核对最后有效值与实际输入，禁止迟到旧写、重复执行以及把一次回采算作多次执行。不同请求的最终顺序按实证确定。离散动作仍须独立核验。

**CTRL-07 反馈区间。** 测试清单的 `expected_lower` 和 `expected_upper` 以 W 表示，须有限、围绕两个候选目标中的一个对称，且两个目标的容差区间互不相交。

启动前校验并冻结绝对半宽。以受理 FIFO、命令身份、覆盖记录和独立设备步证据共同确认末笔生效目标，按其 W 值平移区间。250 kW 与 450 kW 在半宽 2500 W 时分别只接受 247500 至 252500 W 和 447500 至 452500 W。

不得取并集、按反馈选目标或延长等待。记录原范围、最终命令、有效范围和独立反馈。正反两序均覆盖同一步覆盖和不同步执行，旧报告保留原判。

**EE 边界反例。** 以 1 秒基线、21 秒观察窗和 10 Hz 数据分别构造 219、220、221 个实测点。区分右侧实测证据被水位过滤、内部漏行、目标提前切换和坏质量。核对实际样本数、判定原因、缺口及两次重算，禁止按样本数直接改判。

**CTRL-08 暂停恢复。** 隔离栈须有本次暂停期间发往目标 G1 的真实目标写入证据。客户端超时、明确失败和成功应答单列，均不能证明控制执行。

不得重发不确定请求。须保留连续事件锚点和目标路由，恢复后积压目标写入、Commander 提交及 DG 执行均为零。独立核对物理步与恢复后新指令，缺少真实发包证据时阻断。断链期间不要求 DCEMS 返回成功。

**CTRL-08 分段核验。** 在同一故障场次保留已建立连接和暂停期间完成握手但尚未受理的连接，逐条关联两路旧写入。确认旧连接均关闭，旧目标在恢复后无捕获、无提交、无执行。随后通过新连接发送可区分的新目标，核对一次提交、一次实际执行和独立回读。单独场次的成功记录不能替代本次恢复证据。

**CTRL-08 边界回归。** 保持监听心跳正常，分别延迟报文尾段、阻塞写锁并制造同连接排队，验证过期写入不改变变量、不产生转发，新写入可正常受理。

另在剩余期限内延迟设备修订查询，超期后不得提交。对不确定的提交回执，按请求标识核对 Commander 入站次数为一、G1 终态为 UNKNOWN、自动重提次数为零。

分段回归用于定位故障，不能替代真实 DCEMS、Commander 和设备反馈的联合验收。

## 9.2 DCEMS 功能、故障与恢复

冷启动以本代实际源样本为下界，故障解除以容器解除暂停或恢复运行为下界。原窗保留空值与异常质量，禁止以旧样本或零值补证。仅在启动准备及 Redis、G2 恢复过渡阶段等待新鲜有效测量。以不同源时标及不同末端时标的重复同源读回证明恢复。恢复计时包含重新连接与业务就绪，30 s 固定观察期内未恢复或恢复后再次失效均失败。正常计量与故障历史完整性判据保持不变。

单机有功发令前核对目标设备、映射及同代新鲜回采。厂商 setParam 成功回执不能证明通信驱动已写入。区分未见捕获、捕获前拒绝、转发失败与执行失败，禁止盲目重发。

按各控制功能分别验证现场输入、算法实际消费、输出写入、执行与反馈，保留独立参考值和设备级证据。

<p class="table-caption">表 9-2 AGC 详细子场景</p>

| ID | 激励 | 验收重点 |
|---|---|---|
| E2E-06-A | 可行目标上升 | 独立计算各机分配或允许集合；跟踪总目标且每台不越界 |
| E2E-06-B | 可行目标下降 | 降功率方向、速率、稳定误差及设备约束 |
| E2E-06-C | 高于总可用功率或低于允许下界 | 依据算法限幅或拒绝；不可达目标不误判为跟踪失败，也不能无限追踪 |
| E2E-06-D | 一台机组禁控/故障，目标仍可达 | 禁控机无非法写；其他机组按实际剩余能力再分配 |
| E2E-06-E | 无效调度、失效测量或关闭 AGC | 不执行无效目标；保持、降级或安全退出依冻结规则裁决 |
| E2E-06-F | 目标快速变更及恢复 | 顺序、最终有效目标、速率限制及重新稳定；无旧指令迟到覆盖 |

<p class="table-caption">表 9-3 不可相互替代的独立证据</p>

| 功能 | 必测独立结论 | 不足以证明的证据 |
|---|---|---|
| 单机有功/无功 | 设定正确、模型限制、实际反馈、非目标不动 | 控制写 ACK、写点同址回读 |
| 启停/复位 | 状态机合法转换、实际运行变化、非法状态拒绝 | 线圈读回 1 |
| AGC | 真实工业调度目标、独立分配约束、全场可达目标跟踪 | 仅全场功率终值相近 |
| AVC | 电压或无功目标来源明确、分配方向、能力曲线及反馈正确 | `emsAvcFeedback` 有任意变化 |
| 调频/惯量 | 频率及变化率激励、死区/阈值、响应方向与退出 | 一次功率短时波动 |
| Admin | 浏览器真实操作、服务端状态及工业控制效果 | 页面能加载或单次 API 200 |

<p class="table-caption">表 9-4 功能覆盖率分母</p>

| 覆盖维度 | 固定分母 | PASS 要求 |
|---|---|---|
| 外部测量 | 逐台覆盖全部启用设备的实际外部读映射（含别名） | 100% 独立逐点对账及必要动态/边界场景 |
| 控制通道 | 逐台覆盖全部启用设备的实际写点 | 100% INT-06 与对应真实 Server E2E 均通过 |
| 全场功能 | 全部批准的算法模式、正负边界及失效分支 | 100% 必测子用例通过 |
| 工业协议 | 全部启用外部协议及实际使用功能码/地址类型 | 100% 正常及非法边界覆盖 |
| Admin | 启用页面/功能/角色及关键操作 | 100% 必测项真实浏览器通过 |
| 故障 | 本章故障注入与恢复场景表 每个故障位置与每个必测运行阶段的全部组合 | 100% 失效及恢复断言通过 |

<p class="table-caption">表 9-5 故障注入与恢复场景</p>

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

故障类测试应同时记录注入时刻、持续时间、恢复窗口、控制请求身份、模型执行状态与三出口读回。AGC 的可行/不可行目标、单机限值、负载分配、禁控设备和调度失效必须分开裁决；

AVC、PFR、惯量及 Admin 的功能结果不能彼此代替。性能目标按批准的正式运行工况执行，旧文档候选阈值不得自动升级为验收门限。

执行前固定分母及独立预期 Oracle，BLOCKED/NOT_RUN 不从分母扣除。

## 9.3 工业接口、模型及真值

各场景按工业协议映射逐点确认输入、实际消费者和独立模型反馈。缺少投入证据时保留适用场景并说明阻断原因。

<p class="table-caption">表 9-6 功能级外部输入</p>

| 功能 | 必须核实的外部输入 | 候选协议设备 | 验证要求 |
| --- | --- | --- | --- |
| AGC | 调度有功目标、有效/使能、模式 | 调度或站控装置 | 逐点证明指令进入目标算法 |
| AVC | 无功/电压目标、有效/模式、并网点电压和无功 | 调度、升压站 | 按控制模式核对目标单位和有效位 |
| 一次调频 | 电网频率、调频使能/目标、测量功率 | 电网、独立调频装置 | 验证频率源、动作方向和贡献量 |
| 惯量响应 | 频率及变化率、使能、目标和限值 | 电网或调频装置 | 区分外部输入和内部计算 |
| 升压站 | 并网点有功、无功、电压、电流、频率 | 升压站 | 核对站控地址、倍率与测量边界 |
| 光伏/储能 | 状态、功率、SOC 与控制 | 对应设备 | 按实际设备能力明确适用范围及证据 |

<p class="table-caption">表 9-7 工业协议数据源到消费者</p>

| 功能 | 源头与工业协议注入点 | DCEMS 内部实际消费者 | 验收条件 |
| --- | --- | --- | --- |
| 单机遥测 | GW1 Modbus HR/DI，DCEMS `edgeServers` + `edgeaddrset` | 风机实例、全场聚合 | 当前 DB 种子逐点匹配，独立协议抓包和变量状态对账 |
| 单机遥控 | DCEMS `EdgeManager.control` → GW1 Modbus | GW1 写事件 → Commander → GW2 → DG | 每种功能码及每个控制地址均具备真实响应和拒绝证据 |
| AGC 外部目标 | GW1 的调度设备采集点 | `emsGridDispatchAct` 与 `ActPowerFun` | 证明 Getter→全场变量更新→算法动作，并检查数据失效 |
| AVC 外部目标 | GW1 调度设备采集点 | `emsGridDispatchReact` 与无功算法 | 同上，且单位及符号方向明确 |
| 并网点测量 | GW1 站控设备采集点 | `SyzDevice` 或全场测量变量 | 独立测量进入指定算法而不只是缓存 |
| 调频与惯量 | GW1 电网/调频设备采集点 | `FreActPowerFun`、惯量算法输入 | 频率/变化率/模式/使能/目标各自确定唯一真实生产者 |

<p class="table-caption">表 9-8 仿真模型能力及独立真值</p>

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

<p class="table-caption">表 9-9 测量与控制双向映射字段</p>

| 矩阵 | 必备字段 |
|---|---|
| 测量矩阵 | DCEMS deviceId/varPath、GW1 点身份/地址、Sink 源/目标、Collector 点身份、GW2 点身份、DG 模型变量、类型、单位、缩放、字序、采样周期、容差、证据 |
| 控制矩阵 | DCEMS deviceId/varPath、GW1 写点及功能码、Commander 目标设备/点、GW2 执行目标、DG 可写变量、合法范围、执行状态、反馈点、超时、证据 |

验收时逐项建立“源设备实例/工业地址 → G1 变量 → DCEMS 协议读取端 → 业务变量消费者 → 控制/测量效果”的实际证据链。

历史表中的 A/B/C/D 能力判断只用于确定核验任务，不能将待验证的模型能力宣称已实现。与当前数据模型不一致的历史文件名及地址一律不作为配置依据。

对一对多协议别名，须在 DCEMS 协议视图处理，不修改风电侧业务点唯一性。

## 9.4 EnergyManager 必测分支

**强制执行边界：**EnergyManager 必须从统一 OCI 发行镜像真实启动，Common 九项 RPC 与六项专用 Unary 接口均须由其真实服务注册并通过授权校验。任何服务、协议适配、运行环境或真实对端不具备时，对相应完整闭环标记 BLOCKED/NOT_RUN，不得用测试替身降低必测范围。

在三个原有**数据末端**之外，独立验证 `FL-EM-CTRL` 控制闭环：Data Generator → G2 → Collector → Redis → EnergyManager → Commander → Gateway G2 → Data Generator/设备反馈。

该链路不取代原有 FL-DCEMS、FL-REDIS、FL-TD，也不能以仅验证 EnergyManager 算法输出代替真实执行结果。

EnergyManager、DCEMS 可以分别发起控制需求，所有设备写入均受 Commander 权限、幂等、Fencing 和未知状态约束。

<p class="table-caption">表 9-10 EnergyManager 控制闭环的独立强制验收（强制分支、前置数据与业务目标）</p>

| 强制分支 | 前置数据与业务目标 | 验收权威 |
|---|---|---|
| FL-EM-CTRL | Redis 的实际设备状态、Config 有效闭包、AGC/AVC/PFR/INR/PVR 合法目标 | EnergyManager 逐轮数据、Commander 逐条请求结果、G2/DG 模型或设备的独立测量反馈 |
| FL-EM-COEXIST | EnergyManager 与 DCEMS 控制通路同时存在 | 两路控制请求的设备级权限、冲突仲裁、状态与审计，不允许绕过 Commander |
| FL-EE | 实际采集经 Sink、Kafka 和 Storage 进入 EE，Web 经授权读取 | 分区位点、原始测量、规则快照、事件与试验执行证据可关联 |

缺少必需模式或真实外部输入时记 BLOCKED。仅事前批准且可证明互斥的非强制分支可记 `NOT_APPLICABLE`，不得用 Mock 调用虚构通过。

以下为正式目标测试场景；每条用例要求真实进程、真实通信及设备/模型最终反馈。只测试目标计算函数或使用外部替身执行 EnergyManager 模块内链路的结果，仅作为单模块证据。真实分段互操作按第7章及第5章执行，不代替本节完整链路。

<p class="table-caption">表 9-11 EnergyManager 真实控制全链路专项验收（用例 ID、测试输入与主要工况）</p>

| 用例 ID | 测试输入与主要工况 | 核心断言 | 必备独立证据 |
|---|---|---|---|
| EM-E2E-01 | DG/G2 产生多设备正常、坏质量、过期和缺测输入 | Collector→Redis→EnergyManager 真实贯通；坏质量/过期不得参与有效控制 | 独立源样本、Redis 读回、EM 周期输入记录 |
| EM-E2E-02 | AGC 目标与多个不同可用容量的设备 | 有功逐机分配约束正确，Commander 逐项执行与 DG 实际响应关联 | 周期 ID、逐机 P 设定、`request_id`、模型反馈 |
| EM-E2E-03 | AVC 目标及功率因数/无功边界 | 无功逐机分配符合设备能力并独立执行确认 | Q 目标、约束计算、Commander 结果及 Q 测量 |
| EM-E2E-04 | AGC/AVC 同时运行并加入适用的 PFR/INR/PVR 事件 | P/Q 同时满足可行域，模式优先级、事件结束和设备级提交仲裁正确 | 输入事件标识、控制周期、P/Q 目标及结果 |
| EM-E2E-05 | 能力动态下降、控制权收回、设备断连 | 不发不安全新命令，已在途和 UNKNOWN 状态得到保守处理 | 设备状态、闭锁事件、Commander 历史及实际写入数 |
| EM-E2E-06 | Commander 响应超时或中断、G2 I/O 未终结 | 不盲目更换 `request_id` 重放，不把 ACCEPTED 当物理达标 | 请求查询、Fencing、设备实际变化与审计 |
| EM-E2E-07 | CLI 更新 Configuration，显式 Reload EnergyManager | 候选与实际生效配置区分；旧周期/新周期无混用，失败保留旧配置 | SQLite 全部正式业务 View 的全局 `config_hash`、GetConfig、周期快照及 Reload 结果 |
| EM-E2E-08 | CLI 遥控使能、遥调目标及订阅控制数据 | Common 九项 RPC（八项 Unary、一项 Watch）及 EM 六项专用 Unary RPC 的权限、结果、逐设备完整业务 Topic 订阅一致 | CLI/RPC、订阅记录、拒绝原因与时标 |
| EM-E2E-09 | 真实多设备长时控制、订阅客户端慢消费及负载递增 | 固定业务周期硬约束不破坏，报告可持续设备数、时延 P50/P95/P99、CPU/RSS、积压、失败边界 | 负载阶梯、完整窗口原始指标及真实反馈 |
| EM-E2E-10 | DCEMS 与 EnergyManager 发起同设备并发控制需求 | 双通道冲突不绕过 Commander，逐项权限与最终执行状态可追溯 | 两侧真实请求、Commander 请求账本、Gateway/DG 反馈 |

专用验收必须保留全部适用模式、异常和恢复场景；不因缺少实现或测试文件而从正式测试分母中删除。完整 E2E 不允许 Mock 替代任何必经业务模块、DCEMS 或底层工业协议路径。

<p class="table-caption">表 9-12 EnergyManager 模块用例对应的真实跨模块验收责任</p>

| 源模块用例 | 本文既有测试归属 | 必须取得的真实互操作证据 |
|---|---|---|
| EM-UC-01 / TC-01 | INT-09、E2E-TC-006-01、EM-E2E-01～06 | Configuration 类型化模型与映射、真实采集到 Redis 的输入、逐机 P/Q、Commander 实际请求与 G2/DG 独立反馈；能力不足、过期、失权、P/Q 冲突与 UNKNOWN 不产生非法写入 |
| EM-UC-02 / TC-02 | E2E-TC-006-01、EM-E2E-08、第5章 | CLI 到真实 RPC 的使能、目标及鉴权；合法请求与执行关联，非法或重复请求无额外写入 |
| EM-UC-03 / TC-03 | E2E-TC-006-01、EM-E2E-08～09 | 真实周期输入、中间量、分配、执行结果和设备状态关联；慢消费、Gap、取消不阻塞实际控制 |
| EM-UC-04 / TC-04 | XMOD-TC-002-01、EM-E2E-07 | 真实 Configuration 同事务 DTO/Hash、显式 Reload 四态、在途请求与配置切换仲裁；失败保留旧生效配置 |
| EM-UC-05 / TC-05 | INT-09、E2E-TC-005-01、E2E-TC-006-01、EM-E2E-05～06、09 | 真实依赖断连、恢复、重启及历史在途请求查询；无盲目重发，重新取得有效输入和授权后恢复控制 |

以上为既有场景的责任映射，不增加重复 TC 或改变模块 UC/SC 分母。实际执行矩阵按第15.3节追溯适用的 SC 正常、异常和恢复分支，并分别记录真实服务、接口、时标、请求 ID、独立读回及裁决。纯算法或本模块内部异常保留在独立模块验收，不要求为其另造跨模块用例。

## 9.5 EnergyManager 故障与性能

<p class="table-caption">表 9-13 EnergyManager 故障与性能量化（分类、工况）</p>

| 分类 | 工况 | 核验要求 | 裁决 |
|---|---|---|---|
| 已批准硬约束 | 控制周期、授权、设备 P/Q 可行性及实际指令限制 | 按 EnergyManager 冻结要求逐轮判定，不因超载放宽安全不变量 | TARGET_PASS/TARGET_FAIL |
| 能力探索 | 增加设备数、周期并发、输入更新速率及订阅连接 | 在事先确定的合理时间预算内测量最高持续合格负载及首次失效档位，不强行编造吞吐目标 | MEASURED |
| 故障恢复 | Redis/Commander/Configuration/G2 断连、旧配置和在途命令 | 分别记录故障检测、拒绝、不安全动作数量（应为零）及恢复时延；安全状态优先 | 按安全不变量判定并报告实测 |
| 共同控制 | DCEMS 与 EnergyManager 同时发命令 | Commander 的设备权限与 Fencing 不可被双输入路径突破 | TARGET_PASS/TARGET_FAIL |

若没有探测到上限，明确写“未触及上限”；不能把最高测试负载描述为物理上限。各项统计在整个真实控制链路运行期间收集，不以孤立算法 benchmark 代替。

对 EM-E2E-01～10 十项场景分别报告 PASS、FAIL、BLOCKED、`NOT_RUN` 和 `NOT_APPLICABLE`；

配置、硬件或许可未具备时不以模拟值补齐完整链路。所有控制路径要求独立观测设备/模型反馈，满足安全不变量优先于性能探索。验收记录需包含输入时间窗口、真实容器版本、全局 `config_hash`、命令 `request_id` 与故障注入证据。

针对两个控制分支分别判断：计算目标正确、Commander 真实接收与执行、G2/设备有可观测反馈、异常闭锁与恢复安全。总体设计仅确认两套控制需求均经 Commander，没有赋予同设备无条件双主站控制权。

必须按实际设备授权验证，未定义安全并发授权时只允许分别运行并验证无权请求拒绝，不能凭测试设计引入新的仲裁协议。没有真实设备/模型反馈时不能裁决完整控制闭环通过。

## 9.6 EnergyEvaluator 在线评价与试验

以 XMOD-UR-10、INT-12、INT-13、SYS-TC-07、E2E-TC-008-01 为共同入口。每个场景保留测量值、目标来源、命令身份、反馈、采样时标、质量、规则版本和结果键。按模块 TC-01～09 核对正常、边界、拒绝与恢复。

<p class="table-caption">表 9-14 评价输入、异常与独立判据</p>

| 分支 | 执行 | 独立判据 |
|---|---|---|
| A-SIM | 从 Vendor 的真实目标、G1 读写、Commander 终态和设备回采建立参考序列。EM 不提供控制观测时再测 | 只按可证实的目标和反馈计算自然事件，未知发令时间保留未知。试验入口无权或依赖缺失时拒绝，无隐性切换 |
| B-SIM | EM 自然控制、单机、群组、重复与扫描，逐次退出、失权、失联 | 逐项关联试验轮次、控制权、退出回退及结果版本。独立复算，评价异常不阻塞控制 |
| 新消费组 | 无提交位点首次分配、已提交重启、撤销后重分配、空分区及延迟分区 | 每分区核对冻结起点、首次读取、处理前缀与提交位置。禁止靠跳到末尾或无条件重置掩盖缺口 |
| 窗口恢复 | 同表重叠、相邻窗口、快慢分区、跨月、待处理窗口。分别在落库前、落库后提交前、确认后终止 | 补齐慢分区后对照不中断基准，事件、指标、质量及位置一致，无漏算、重复或跨代提交。保留起点越过检查点则显式报告缺口，停止跨缺口判定 |
| 无 Storage | 两场景分别停用、断开再恢复 Storage，重启 EE，回读账本 | 在线评价继续，可查已存指标及原因。历史不可用时明确不可复盘，恢复后逐窗核对同版重算及异版差异，不补造历史 |
| 独立复核 | 授权与越权、并发试算与范围变更、重试、审计与回放 | 试算保留正式结果，重算及删除按授权范围串行提交，冲突请求拒绝，重放不下发控制，跨风场不可见 |

## 9.7 控制周期与设备隔离

**统一控制周期。** 服务只配置 `control_period_s` 与 `query_period_s`，均为正有限秒，站场基线各 0.2 s。

状态、目标、分配、联合校核、一次批量提交共用一个单调时钟控制槽。查询按独立时基运行，慢查询不占用控制槽。每槽只使用本槽快照和分配结果。

未交付的旧批次在下一槽边界失效，准备超时、明确拒绝或复核失败直接丢弃，不缓存、不替换、不补发。已受理的正常自动连续设定值不阻塞下一批。

按原身份异步查证，不把晚到结果写成新周期结果。已进入 RPC 且受理不明、未知写、手动、试验和重启恢复保留原责任及安全隔离，禁止盲重发。

60 s 共 300 槽，十机双通道及退出一台理论上限分别为 6000、5400 条。逐槽核对决策、实际交付、受理、终态与读回，单列跳槽、拒绝和未决。

注入慢查询、准备跨界、同值续期、撤权、配置换代和迟到结果，不得沿用旧批次数。

**周期校验分层复测。** 十机双通道按真实计划槽记录状态、分配、观测发布、元数据调用、日志、提交和结果查询。启动预检另计。

稳定自动控制每槽零设备及点表查询，提交仍核修订。覆盖在线缓存刷新未返回、原样本过期、离线、恢复、撤权及重入、同值与变值普通目标、快速事件、热更新失败回退、无订阅与有订阅、归档开启。

验证 Commander 在无预查时仍拒绝无权、过期、错误修订及阻断写入。分列替身与实机证据，未实测不得记录通过。

**百机周期隔离。** 独立进程、自动 GC、100 台双通道、200 ms、60 秒，按计划起点至最后一笔设备写完成严格小于 200 ms 逐槽判定。

300 槽、60000 条均须完整，无超额、跨槽或补发。分别核对分配、受理、写起止、终态与反馈。延迟回执、过期、慢设备、离线、重启、授权、切换和非幂等去重单列。

记录 GC、任务创建量及前后差异。替身不构成真实 PLC 或生产准入证据。

**单设备工作任务复验。** 核对设备任务身份与协议调用任务身份，正常写入不得逐轮派生协议任务。串行前缀成功、中项超时、后缀未发与整批原生超时分别注入，覆盖迟到成功、迟到异常、关闭失败、取消和重新准入。

验证慢设备未返回时健康设备能接收新请求，核对回执跨槽、实际写入时刻、GC 分代次数及停顿。与同配置双进程基线对照，保留全部失败。

**受理与审计复验。** 在隔离环境以百机双通道、200 ms 控制周期逐槽核对。零额外延迟、单笔 5 ms 和跨槽回执分别记录。

报告整批受理及末笔返回的中位数、P95 和最大值，逐项区分过期未发、发起越界和回执越界。主循环 GC 墙钟、线程 CPU 和可测调度等待独立记录。

检查首批及复用时受理顺序、普通命令取消与提交屏障、队列容量释放、批次不可拆分、同号异值冲突、安全状态提交重试及重启身份。不得用平均值掩盖跨槽、漏发或重发。

**定向功能复验。** 保留首次失败及候选身份。逐协议核对新目标覆盖、迟到、断连、无应答、重启、同值重复与授权变化。IEC104 覆盖直接和选择执行各自两种确认阶段，保留终止缺失反例。十机预热与主窗分判，另测单机退出、双轴部分完成及重入。真实场景以帧、应答、按请求类别留存的终态和独立业务证据核对。

普通历史分别运行正常停机恢复和二次中断强杀，先独立核对源端水位再注入后续故障。按来源序号和出口逐键区分内存、未确认、已处置和目标重复。评价从采集到查询逐层查找第一个间隙，使用真实后端完成下钻、人工控制和试验。无工况、端点、CSV 或部署材料时按原节点记录阻塞。快速回归不含容量、压力及无关长稳，不替代正式门禁或生产批准。

## 9.8 控制证据与反馈归因

控制证据的责任边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 3 章。连续控制与离散动作按本章各自的反馈规则评价。

**共载验收。** 正常窗口按实际交付、控制周期、命令批、模型步、评价和 Web 操作分别核算应有记录。检查关闭、启用、阻塞、满队及恢复，不允许递归、不可解释缺失或持续积压。设备历史按批次成员复算，覆盖子集、多源确认、重复、冲突、未知结果、退役任务、换代和重平衡。

同资源对照 Redis 持久化及运行记录开关。保留 500 ms、200 ms 和固定计划分母。核对异常缺值、停轮、连续缺槽与各层延迟。独立检查分区追平、查询冷暖缓存、分页尾延迟与内存峰值。执行两次停止和恢复，核验原生未决调用、退出码及采证干扰。无复现不足以排除异常退出。专项不能代替第 12、16 章准出要求。

## 9.9 运行记录与连续跟踪

以相同资源约束记录设备采样计划、实际启动、源端发布、客户端入队、帧解码、出口取批、写入应答、控制读取和决策时刻。分开统计未确认、超时确认和过期缺值。按任务名称区分启动、周期写入及观测器创建，记录各代回收、CPU 限流和调度间隔。资源对照与短时试验只供定位，不能更改正式分母或替代原有门禁。

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 9-15 运行记录与连续跟踪</p>

| Input | Output |
|---|---|
| 独立协议抓包、计划槽、采样、记录链路及资源指标 | 逐笔差集、异常分类、吞吐与时延分位、停机及恢复结果 |

关闭、开启、阻塞、满队列恢复四组交叉，100 和 200 台验证精度及历史变更。核实未知保护、停机不重放及业务门槛。运行记录不得作为业务审计、模型全步归档或 EM 直接写入的前置条件。

连续控制的严格反馈仅为诊断，按同设备同轴、独占 GOOD 样本和 Float32 同值判定。必须晚于 Commander 终态、早于下一次实际写且最长两秒。协议应答、安装、回显及窗外同值均不替代独立采样。分母取完整计划和独立取证。发帧截止、网关接收、模型有效期和实际安装分别核对。

### 9.9.1 连续控制跟踪与判定

**双场分段验收。** 两场独立连续计量 600 s，十机双轴，同一时基分别记录来源、受理、协议实际发出、设备应答、模型变化、独立回采和 Redis 再可读。Collector 按配置周期核查，10 Hz 专项执行双准时率。Commander 受理至协议实际发出须严格小于 100 ms，且早于命令截止。过期禁止发出或补发。保留安全联锁、逐设备协议成功率、保持段和连续跟踪要求。独立回采及 Redis 再可读的 100 ms 命中率仅作诊断。不得用模型同值推定漏写或用受理推定执行。

**A 场外部控制。** DCEMS 自主决定发令时刻。独立采集厂商实际出站写请求，与 G1 入站原帧逐笔核对，按设备、轴、顺序、值和事务身份关联到 Commander 及 G2。以有效应执行指令为分母，保留合法同值多次发令，区分传输重试、授权拒绝、缺失、重复和迟发。厂商发出但未到 G1 的请求单列定位。不得仅以已受理数反推完整性。无有效激励、来源不完整或无法关联不得通过。无固定 200 ms 发令要求，仍须验证投入、方向、单位和跟踪。

**B 场内部控制。** EM 从计划起点到提交须在本周期内完成。以每台每轴 200 ms 计划左连接实际证据，完整保留 60 000 个轴槽，逐项报告缺证、重复、逆序及安全停轮。两场 EE 均按原固定窗口核验最终水位及在线与历史事件一致性。

**场景投入与回放。** 场景 A 先核对厂商请求结构、业务响应、数据库与运行态，单轴验证后再双轴投入。场景 B 逐槽归因安全停轮、缺输入、未提交和未受理。两场固定计量窗，按当前跟踪规则至少提前 1.3 s 供数、结束后继续 21.3 s，实际按设备规则及水位补足。十台逐机核验完整回放与事件一致性。Storage 首查延迟只记录，固定同窗排空复查后缺槽仍失败。三出口按各自数据路径验收，不要求历史 RPC 与实时出口同刻刷新。资源界限须在投测前确定，缺失时阻断容量签发。

**恢复与签发。** 断链 900 s 在原容量和预留恢复余量的配置下分别核算明确拒收、未决及已确认身份。默认 15 分钟，16 分钟作为恢复余量对照。拒收不能计作成功交付；要求连续接纳的场次须零拒收。逐设备检查丢失、乱序、重复和内容，崩溃与受控退出分列。正式门禁按同一提交和隔离镜像完整执行，诊断结果不得替换正式节点。

以受理时刻形成分设备、分轴的目标序列，按点表编码精度比较，仿真采用 Float32。同值刷新保留发送账，跟踪参考段不变。场站限幅与闭锁须有独立证据。

每个独立 GOOD 样本按源时标查最近同值目标，滞后从其被取代时算起。无法关联、错值、质量异常和缺采按计划槽记录，不能任选窗口或剔除坏槽。

同一槽不得重复计分。时钟不确定或无有效分母时不得签发通过。启动、退出、重入、故障恢复另列，不从计划中扣除。

按本章十机连续控制判据分轴执行。正常长场、短场、启动和故障恢复分别列异常次数、最长持续与原因，短场不能替代长场。断采按独立时钟判定，同值不能证明通信存活。验证阶跃、斜坡、同值刷新、冻结、错值、失联、恢复与过期拒发。实际并网响应按 EE 独立验收。

发帧必须在授权期内，已合法发帧后的设备生效与 Commander 期限分列。超过设备自身期限执行、旧命令逆序覆盖新命令、代际错用、错误设备或未知结果冒充成功均不通过。已安装且严格命中、已安装未命中、覆盖及无执行证据分组互斥。运行记录、控制业务证据和原始测量分别对账，任一停机失败或持续积压均不得签署准出。

### 9.9.2 资源交接与任务隔离回归

按总体设计第 8 章留存原始分母、配置、时标及资源水位。四角色覆盖空队、满队、恢复中新到、损坏文件、再停机和回执丢失。排空后原恢复对象应可回收。网关对照积压与正常发送，核验压紧前后字节、顺序、淘汰、调度暂停和同周期 P、Q。故意拖慢 P 时必须拒发已过期的 Q。

Collector 同实例覆盖混合任务、全可靠、单源多出口、超时重试及热更新。健康实时帧在可靠等待期间可发送，过期不得发送，确认身份不变。Storage 覆盖大页超限提前停止、布局切换、取消、异常释放、空表及消息封装边界。短场仅作回归，原长场、时标持续积压和双停机判据不变。

## 9.10 十机连续控制的计划分母

**选源与记录核对。** P、Q 分轴注入并网点缺测、升压站反向或过期、成员不全和恢复场景。测量模式仅允许同口径、同正方向的有效升压站测量作为备用，禁止回退到求和。梯度模式的求和必须完整。按 EnergyManager 第 8.10 节核对普通摘要的采样起算、关联周期的闭合起算和未决保护。覆盖期限前、到期、重复关联和重启恢复，保留期限分别为普通摘要默认 30 天、闭合试验及其关联周期 365 天。

对 EM 和内部定周期激励，在固定成员、每台每轴每槽一次且边界对齐的半开窗内，设 $N_{\mathrm{dev}}$ 为设备数、$N_{\mathrm{axis}}$ 为每台轴数、$T$ 为窗长、$T_{\mathrm{send}}$ 为控制周期，时间单位均为秒。

$$
N_{\mathrm{plan}}=N_{\mathrm{dev}} N_{\mathrm{axis}}\frac{T}{T_{\mathrm{send}}}
$$

<p class="formula-caption">式（9-1）十机连续控制的计划分母</p>

成员或轴集合变化时按每个计划槽的有效集合逐项计数，保留边界槽和计划外命令。不得用受理量替换分母。

<p class="table-caption">表 9-16 十机连续控制的计划分母</p>

| 工况 | 时长 | 控制周期 | 双轴计划量 |
| --- | --- | --- | --- |
| 十机单窗 | 60 s | 0.2 s | 6 000 |
| 九机固定窗 | 60 s | 0.2 s | 5 400 |
| 十机定频场 | 600 s | 0.2 s | 60 000 |
| 十机同代长场 | 90 min | 0.2 s | 540 000 |

十机短场按关闭、正常、阻塞、满队恢复四种状态分别标记 A、B、C、D。同代顺序为 ABCD、DCBA，八个 60 s 窗独立报告。记录状态代号与生产场景 A、B 分列。八窗不能合成长场。

<p class="table-caption">表 9-17 十机连续控制的计划分母</p>

| 指标 | 正常长场要求 | 核对边界 |
| --- | --- | --- |
| 协议成功率 | 每台每轴至少 99.9% | 连续写失败最多一个周期 |
| 连续跟踪 | 300 ms 内合格率至少 99.9% | 持续偏差、无新鲜反馈均不超过 500 ms |
| 目标变化后保持至少 500 ms | 采集 5 Hz 时在 400 ms 内、采集 10 Hz 时在 300 ms 内分别至少 99.9% | 首次一致不得超过 500 ms |
| 有效控制恢复 | 500 ms 内跟踪最新目标 | 不补发过期指令 |
| 连续设定逐条同值 | 诊断项 | 安装前已有同值不能证明本次执行 |
| 离散动作 | 逐条核实独立状态或事件 | 不得借用后续指令的反馈 |

# 10. 命令行与浏览器业务验收

## 10.1 真实浏览器与业务模块

从全新浏览器上下文打开正式地址，校验证书链、主机名与静态资源版本。检查未启用模拟服务、拦截响应、演示数据或开发代理。独立断开一个实际下游，验证对应页面失鲜、不可用或明确标示最后有效时间，恢复后与独立读取一致。开发 Mock 和正式响应的差异比较仍按第10.2节条款执行，两类记录隔离。

逐项执行 Web App 表 3-1、第9～11章、WEB-01～16 及 Web Server 表 7-1、7-2。每个可操作控件从真实可见入口开始，保留操作前、进行中、完成后画面，动态内容至少跨两个刷新周期。

检查不同视口、主题、缩放、表格、长文本、加载、空态、禁用和错误提示，图表核对源样本、单位、时间轴、空段、聚合及筛选范围。覆盖键盘操作和高风险二次确认。

沿用原有交互、视觉与功能三种判定及独立复测要求。只调用接口不能证明页面操作成功。

<p class="table-caption">表 10-1 页面验收组与实际效果</p>

| 验收组 | 实际操作 | 独立判据 |
|---|---|---|
| WEB-01、02 | 设备筛选、趋势、事件定位、确认、录波下载 | 源样本和事件记录与页面一致，先恢复后确认、规则换版、缺口和重连逐项验证 |
| WEB-03～06 | 全场及单机控制、参数草稿、试验、评价、复核 | 取消零写入，提交核对实际生效版本、设备步、回退、试算与重算，核对同号冲突拒绝及范围外结果不变 |
| WEB-07～09 | 实时与历史查询、六种分析工具、六类主题 | 固定相同样本和边界，由独立计算或参考样本核对图、数、文件与取消状态 |
| WEB-10～13 | 项目、部署、链路、任务及诊断 | 核对工作库、正式库、实例状态和引擎，覆盖五类任务及评价任务，任务停止后无排队重放 |
| WEB-14～16 | 治理、用户、审计、偏好及全局入口 | 实存与配置分别展示，跨场不可见，撤权后会话、流和下载同步受限，退出清缓存 |

逐动作执行允许、拒绝、取消、重复、过期、并发和写后断链。按正式语义区分本地草稿、远程保存和运行生效。预留页面核对提示与零副作用。若页面、接口或需求定义冲突，保留两侧条目并阻断该项签署。

## 10.2 页面动作及服务契约

**页面与服务联合验收。** 以 Web App 表 3-1 和第 9 章为操作范围，表内路径相对 /api，逐项实例化 Web Server 表 7-1、7-2 的全部方法。

对同一输入分别捕获 Mock 与正式响应的状态、字段、空值、权限、分页、错误和下载头，动态 ID 按关联关系核对。浏览器本地筛选、切换、缩放、返回、草稿比较及取消确认断言零远程写入。

每个远程变更均覆盖确认、重复提交、并发基准过期、失权、写后断链、回读和恢复。预留页面只验证提示与零副作用。

<p class="table-caption">表 10-2 Web 操作与系统验收矩阵</p>

| 编号与入口 | 操作及契约 | 依据、故障与恢复判据 |
|---|---|---|
| WEB-01 设备总览 | /monitor、/devices/{id}、/observations、/samples，筛选、详情、趋势、事件定位 | Web TC-06；断流、撤权、重连，区分全场与筛选统计，源时标不变 |
| WEB-02 告警与故障 | /alarms、/faults、确认、录波与文件下载 | Web TC-06；触发、抑制、先恢复后确认、重启和规则换版，开放事件唯一，缺失证据可见 |
| WEB-03 全场与单机控制 | /energy、使能、目标、解除、/commands 及结果 | EM TC-01、TC-02，Commander TC-02；拒绝互锁失效，核对实际发送、超时未决与独立反馈 |
| WEB-04 控制参数 | /project/resources/{kind}、/project/changes，节点、批量角色、全局参数、差异、保存 | Web TC-01、TC-02；上游缺失禁用，单位、角色、批改和引用全量回滚 |
| WEB-05 运行调试 | 试验管理、单机及群控响应、时序、参数整定和记录；/trials、中止、轮次、/control/history | Web TC-04、EM TC-02、TC-03；扫描重复、全组准入、失联恢复、五阶段缺口及跨实例时钟 |
| WEB-06 运行评价 | 总览、响应、持续、性能、考核归因、规则；/evaluations、/statistics、试算、/evaluation-deletions、/evaluation-operations、/replays、项目变更 | EE TC-01 至 TC-05；无页面持续消费，跨价段、封顶、豁免、范围外原判保留，缺 Storage 可查不可虚构复盘 |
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

**契约反例。** 对已审核的控制点变更协议地址、量纲或位义，验证审批摘要失配时禁止启用。Commander 请求省略 running、批量项省略受限操作键、停止与出队竞态分别核验无误停、无旁路且无重复执行。

逐一提交六类终态和迟到反馈，重复终态必须被拒绝，未知结果不得被反馈改写。跨风场用同一重算请求键，核对 EE 回执不串场。两人以同一操作标识提交不同对象或时间范围，仅允许同一规范请求幂等返回；

不同操作按队列顺序核验。Web 审计归档后重启，再写首条核验前驱摘要与序号延续。

**存储故障验收。** 用隔离库完成受控离线导入与不兼容输入拒绝、触发器正反例、空与非空 View、规范摘要重算、独立卷备份及恢复。

分别在事务提交前后终止写者，检查告警、试验、评价检查点、命令幂等、审计与文件索引。不允许恢复旧备份引起重复设备写入。共享 Redis 下对页面、分析和录波分别施加配额压力，验证生产键、数据新鲜度和控制周期。

归档不可用时核对缺口且控制不等待。证据必须保留输入快照、版本、时间源、实际回读和每个失败分支的恢复结果。

## 10.3 命令、取消与共用能力

CLI 第1章表 1-3、1-9、1-16、1-22、1-23、1-28 逐行验证。按设计分别覆盖交互、一次性、帮助、输出格式、输入文件、取消与进程退出。

TC-01～05 逐项核对实际容器、配置文件、接口发现和 Common、专用调用。TC-06 在隔离授权环境验证全部规定的诊断能力、边界拒绝、部分成功和取消恢复。

TC-07 在背压、远端先结束和中断竞争下检查退出码、通道释放及显式重连。不得以订阅覆盖代替诊断覆盖。

共用操作从相同初始快照分别经两入口执行，对照权限、配置摘要、计划、终态、审计归属和资源变化。再由一端写入，另一端回读并提交过期基准，确认冲突处理。仅一端支持的能力按正式契约验收，不能强行增加对等操作。

CLI TC-06 按授权清单分别验证单端点和批量诊断，含越界、部分成功、撤权及取消。TC-07 使用真实流和慢读端制造背压，分别在等待首帧、持续推送、远端结束竞争时注入 SIGINT。

以信号、取消和流终态时间线裁定。用户中断已生效时退出码必须为 130，远端订阅和本地通道释放，恢复原信号处理器。自然结束先完成另记，禁止把中断吞并为正常退出。

## 10.4 疲劳损伤独立核验

冻结原始载荷、质量掩码、单位、预处理、材料、S-N 曲线及算法版本。使用独立参考实现从输入重建转折点、雨流循环、幅值分箱、半循环和损伤，禁止拿返回谱作为唯一真值。分别验证多材料、变幅、空窗、缺参和边界。保留已知三角波基准的输入与材料参数，129 点、范围 10、64 循环、损伤 0.064 仅用于对应冻结工况。

按项目、作业和版本核对 DB、Arrow、XLSX 中的谱、指标与原始输入。分别注入错谱、错指标、两者同倍放大，三类均须拒绝成功归档，保留失败记录且无新增可用制品。下载回读和失败重试不得污染已批准版本。

## 10.5 生产制品与视口

先由正式构建生成并核验静态资源与镜像，再对同一制品做实链验收。禁止用开发服务、绕过证书错误或临时代理证明生产入口通过。覆盖中文字体、390 px 窄屏及设计规定的全部视口。截断、展开、抽屉、滚动及关键操作应实见可用，DOM 中存在文字不构成通过证据。

# 11. 联合系统端到端验收

## 11.1 联合链路与真实依赖

本文件表 8-2的系统任务按原用例关联，沿用本章异常与恢复要求。

本测试系统以全部必经真实业务服务与第三方容器为被测对象，仅对Data Generator模型或授权外部源注入真实激励，使用独立协议客户端和数据库客户端采集最终证据，不承担任何被测模块业务职责。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  OP["独立测试执行者"] -->|"真实启动、激励、故障注入"| SYS["0 跨模块联合测试"]
  IN["真实OCI镜像、配置及许可"] --> SYS
  SYS -->|"实际Docker/Compose容器"| RUN["wind-hub/中间件/DCEMS"]
  SYS -->|"独立观测"| OUT["DCEMS、Redis、TDengine、EE 与设备反馈"]
  SYS -->|"可复核结果"| REPORT["验收报告"]
```

<p class="figure-caption">图 11-1 跨模块测试系统Level 0上下文图</p>

E2E-JOINT 同源联合试验采用 `NO_MOCK_FULL_CHAIN` 门禁：真实 DG→G2→Collector 产生同源刺激。

Collector 直写 Redis，G1 从 Redis 读取后向 DCEMS 提供 Modbus 测量。可靠帧经 JetStream、Sink、Kafka 和 Storage 进入 TDengine。

DCEMS 真实 Vendor 控制经 G1→Commander→G2 到 DG；EnergyManager 读取同一真实采集链到 Redis 的状态，生成独立逐机 P/Q 经 Commander→G2 到 DG。

EE 在同一窗口查询 Storage 业务记录，核对两路实际控制的评价输入与结论。两套控制闭环分别验证 DG 物理变化重新通过公共采集链和三个出口读回。

进程/容器清单、镜像摘要、工业网络抓包、源 run_id/sequence 与末端读回缺失时一律不能判 PASS。Mock/Fake/Stub、直接注入 Redis/Kafka/Modbus、模拟 Vendor 控制均不可替代其中任一环节。

分段跨模块测试同样禁止以Mock、Fake、Stub、测试内存Broker或伪Vendor Server替换任何必经被测服务；Unit Test替身证据不得计入Cross-module/E2E PASS。

<p class="table-caption">表 11-1 三个强制末端</p>

| 末端 | 必须贯通的整条实际链路 | 最终证明 |
|---|---|---|
| FL-DCEMS | Data Generator → 源 Gateway Task → Collector → Redis → Gateway1 → **DCEMS** | DCEMS 真实工业协议消费、实际设备/场站值与源真值一致；控制场景返回 DG 物理反馈 |
| FL-REDIS | Data Generator → 源 Gateway Task → Collector → **Redis** | Redis 独立客户端读回正确设备/点、值、时间与覆盖规则 |
| FL-TD | Data Generator → 源 Gateway Task → Collector → NATS/JetStream → Sink → Kafka → Storage → **TDengine** | TDengine 独立 SQL + Storage 正式查询读回物理持久化数据，含等级、质量、时间、身份和可靠确认 |

这三项不是三个只测尾端的局部 Integration 测试，**都必须包含同一个真实源以及完整公共上游**。三条数据末端均须纳入联合 E2E 的实际 Compose 选择集，配置缺项记阻塞，不能用 DCEMS 实测结果代替 Redis/TDengine，也不能用 Kafka ACK 代替最终 TDengine 持久化。

1. 不使用测试程序直接写 Redis、Kafka、TDengine 或 Gateway1 的最终值来冒充全链路；正常测试激励仅作用于 DG 模型或真实外部源。
2. 每轮设置唯一 `run_id`、设备/测点集合、时间窗口和可辨认的阶跃/波形。保存源记录、实际 Collector 样本、Sink 转发和三个末端独立读回，保证每条 PASS 可以回溯到**同一次源激励**。
3. DCEMS 控制必须由其真实 Server/算法产生，再经真实工业协议写入，不能由测试客户端替代。Gateway 受理/协议 ACK 不等于模型最终执行。
4. 采用同一个 Configuration SQLite 当前配置；不使用 YAML 版本闭包、Publish、Candidate、Bundle、配置广播和本地 Snapshot。独立启动 Configuration，CLI 不得启停或重载 Configuration，业务重载只面向选定业务服务，独立 Bootstrap 的授权重载按第4.3节验证。
5. 所有受测服务由真实 OCI 镜像启动，Configuration 独立引导，Web Server 按自身部署契约启动，受 Configuration 管理的业务服务仅以 `SERVICE_ID` 和 `CONFIGURATION_ENDPOINT` 冷启动。测试同时验证手动 Docker/Compose 和 CLI 部署等价性，CLI --all 排除 Configuration。
6. DCEMS 原始源码和镜像不可变；需要合法授权和隔离数据库。缺镜像/许可/真实功能时明确 BLOCKED，不能修改 Vendor 让测试“通过”。
7. 三末端必须分别有完整源到末端证据及报告；若任一必测出口未通过，**`FULL_CHAIN_PASS`=NO**。

联合 E2E 必须使用实际同源生成数据与真实工业控制。每个规定场景的验收分母在测试执行前冻结：源 DG/G2、Collector、NATS/JetStream、Sink、Redis、G1/Modbus、Kafka/Storage/TDengine 以及要求 DCEMS 控制反馈的 Commander/G2/DG 逐跳验证；

源身份、点表及协议地址、过程时标、Ack/Offset、终端读回、命令实际状态和物理反馈需有独立证据。

DCEMS 许可、网络或第三方实际消费者不可用时，**涉及该真实消费者的完整场景标记 BLOCKED**，不得用替代客户端、直接写消息队列或缩减三出口分母取得 PASS。

Storage 历史重映射、Gateway Sink 目标身份冲突、部署环境与质量故障注入均以正式负面测试覆盖；任何失败、跳过及未执行应保留在分母和验收报告中，不能把阶段性历史结果写为当前设计通过结论。

## 11.2 同源执行与控制切换

1. **准备**：冻结源码 SHA、镜像 digest、运行配置摘要、PointTable、协议地址/字序/单位、设备身份、DCEMS 合法镜像与许可、源 Golden Data、三个出口的最终读回方式；标明测试分母和不可用项。
2. **启动**：独立启动 Configuration、全部必需的真实第三方中间件容器及真实 DCEMS Server/依赖容器；CLI 或手动启动 DG、相关 Gateway Task、Collector、Sink、Storage、Commander、EnergyManager、EnergyEvaluator 及正式 Web 服务；等待全部必测控制服务和 Task 的真实健康就绪，不用 sleep 代替 READY。两控制服务可在隔离设备或不同测试阶段分别执行，不能把部署同时存在解释为同设备同时拥有控制权。
3. **统一激励**：一次改变 DG 模型输入，例如风机风速 10→12 m/s，记录 `run_id`、每个设备/点的源值、时间和生成序列。禁止三个出口分别注入不同“Golden”消息。
4. **逐跳采证**：记录源工业协议值、Collector 采集帧、NATS/JetStream PubAck、Sink Delivery 及各目标内部指标，建立源到末端的可追踪链。
5. **三个末端读回**：用 DCEMS 实际工业采集与 Server/Admin/数据库观察、独立 Redis Client 读回、TDengine 独立 SQL + Storage 正式查询分别校验一致性。Kafka ACK 只是中途证据。
6. **控制闭环**：分别运行真实 DCEMS Server 工业协议控制闭环及真实 EnergyManager（Redis 实测输入→目标与逐机 P/Q→Commander→G2→DG→再次采集）控制闭环。逐跳记录目标、执行、物理状态、再次反馈。两控制器同设备的冲突场景仅在核实正式授权边界后执行；无并行授权契约时必须隔离运行，验证无权请求拒绝，禁止双主站同时写设备。
7. **故障/重启**：另在全链持续运行期间执行显式 Reload、容量测量和重启，分别观测三个末端、控制与评价。在整条链仍运行时注入 NATS、Gateway1、DCEMS、Redis、Kafka、Storage、TDengine、Configuration 故障，记录各末端的实际失效与恢复，不把其他出口的成功代替故障出口。
8. **裁决**：在同窗独立复算评价结果，分别裁决三条数据出口、DCEMS 实际控制闭环、FL-EE、FL-EM-CTRL 及 FL-EM-COEXIST 权限隔离场景；提供物理反馈、SHA、真实命令、证据路径、PASS/FAIL/BLOCKED/NOT_RUN。
9. **清理**：仅停止本轮受管业务容器，默认不删独立 Configuration、存储卷、DCEMS 用户镜像和授权文件；残留业务状态按隔离测试方案清理。

容器生命周期以整个测试任务为单位：开始前清理本轮任务自有容器及网络，统一创建真实依赖，INT/E2E 复用，故障场景仅操作必要受管组件，结束保存日志与数据证据后清理；不触碰其他项目或生产数据。不能把 Storage-only 600 秒测试、分段测试或协议 ACK 冒充三出口完整 E2E。

## 11.3 独立真值与对账

**工业场景时序与责任冻结。** 场景 A 和 B 使用同一份现场点表和相同扰动计划，分别启动 DCEMS 和 EnergyManager。

以实际投入的控制器为唯一写入方。调试用 DG 经 G2 提供工业信号，Collector 真实读取，Collector 直写 Redis，G1 和 EM 按各自授权读取。

禁止用厂商 Web、API、直写 Redis 或直接调用控制器替代调度输入。须观察控制器接收、Commander 下发、工业写入、模型执行和独立回采。记录 EE 在线评价、原始归档和同窗口复算结果。

以场景统一时标为锚，按左闭右开的 100 ms 采集窗口归集全部实际执行步。边界步计入下一窗，空窗和多步窗均保留。记录代次、命令身份、生效步、时标、方向、单位和反馈。

模型补算只记录实际执行，不补发过时协议数据。逐步核验执行、顺序、重复和过期写入。方向按本次有效目标与此前有效设定、限幅和控制模式核验，物理响应精度不列入软件判据。恢复后同值须能区分新受理和原请求，缺少因果证据不得判通过。

以冻结采集任务和时钟独立构造应采槽，分列缺槽、重复和非 GOOD。DG 生成、G2 可读和 Collector 实采分别取证。

对每个应分发帧按任务、设备、采集时标和冻结列序核对 JetStream、Sink、Kafka 及持久化结果。可靠出口排空后逐键核对，禁止由下游成功记录反推分母、按固定比例抽删源记录或降低覆盖率。

实时出口按有效更新窗口独立核查。故障前、中、恢复后及二次中断分段留证，未决责任保留。

源数据以 DG Recording、冻结 CSV/模型初值和独立协议观察共同形成；物理模型正确性以独立参数、边界及物理守恒/能力不变量确认。点表值和工业协议由独立的地址、字序、类型、单位和缩放规则校验；不能复制被测输出作为预期值。整数、布尔、枚举精确比较，浮点按协议量化和物理模型分别设置容差。

每条真实源记录保存 `run_id`、`farm_id`、`device_id`、`point_id`、sequence、`source_time`、value、quality、采样时点表映射身份和读取窗口；

沿 Collector、NATS、Sink、Gateway1、Redis、Kafka、Storage、TDengine、DCEMS 记录对应点与可确定的事件相关性。

Modbus 不携带 `request_id` 时采用隔离目标、唯一阶跃/数值、抓包事务号、时钟窗及正式执行日志关联；无法排除歧义时 BLOCKED，不用最近相同值冒充因果。

<p class="table-caption">表 11-2 独立观察与反例测试</p>

| 观察处 | 强制证据 |
|---|---|
| DG、源工业协议 | 真值记录、模型步与设备点、协议抓包 |
| Collector/NATS | 正式 采集帧 和 JetStream PubAck、质量/时间/设备 |
| Sink | Realtime/Reliable Delivery、ACK/DLQ、失败重试 |
| Gateway1/DCEMS | 工业读写、实际算法消费、控制生成、请求执行及反馈 |
| Redis | 独立客户端完整读回 |
| Kafka/Storage/TDengine | 实际 Kafka 记录、Consumer offset、正式 Storage RPC 与独立 TDengine SQL |
| Commander/Gateway/DG | request_id/command_id、Fencing、真实执行结果与物理反馈 |

反例至少包括：交换两设备/两地址、反转无功方向、错误 CDAB 字序、在 Sink 旁路直接写终点、旧值伪新、协议 ACK 未执行、Kafka ACK 未入库、目标值回读未产生物理响应、工业输出回环为源。如果测试脚本不能识别其中任何构造反例，对应断言不能判 PASS。

全链路持续运行时分别注入 Configuration 中断、NATS/JetStream 断连、Sink/Collector 重启、Gateway1/DCEMS 工业连接断开、Redis 中断、Kafka/Storage/TDengine 故障、Commander 命令 UNKNOWN、多 Farm 禁用等，记录每一个最终出口在故障发生前、中、后的实际读回。

允许 Realtime 最新值覆盖，普通历史按 §12.6 核验有限损失和来源处置，已落入 Kafka 的数据仍须完整消费；

Kafka ACK不等于TDengine 成功。Configuration DB 文件 Restore 不自动 Reload，当前有效业务配置仍继续，显式 Reload 后才采用新配置。

性能至少记录三出口贯通场景的源生成速率、采集窗口、消息/s、批/s、TDengine 行/s、CPU/RSS、积压及 P50/P95/P99，DCEMS 测量新鲜度及控制执行/物理反馈时延单独量化。控制链中任何不安全的双写、错设备执行、失效值当新值、Fencing 失效必须 FAIL。

## 11.4 全链路场景与采样组合

<p class="table-caption">表 11-3 数据全链路场景</p>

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

同一轮源 `run_id` 必须至少一次完整贯穿三项启用出口；E2E-02～04 对不适用的设备类型只能在执行前根据实际当前 Compose 的业务服务选择集和已批准范围标明 `NOT_APPLICABLE`，不能在失败后降低验收分母。

<p class="table-caption">表 11-4 仿真模型步长与 Collector 采集周期实验</p>

| 模型步长 | Collector 周期 | 应记录的行为 |
|---|---|---|
| 50 ms | 50 ms | 源时序、采样偏差、有效覆盖与 Realtime 新鲜度 |
| 50 ms | 100 ms | 实际采样时刻、Reliable 接纳批数与最终持久行数 |
| 50 ms | 200 ms | 下游不要求包含全部物理积分步 |
| 50 ms | 1000 ms | 最新值覆盖、TTL 失效和低频采集 |
| 100 ms | 50 ms | 连续采样可能重复读取同一模型步，须按真实身份判断 |
| 100 ms | 100 ms | 同周期工况下实测抖动、失采、队列积压和恢复 |

以上仅是候选实验组合，须先由 RuntimeConfig 和实际实现验证周期合法。可靠消息完整率与源物理步覆盖率分开统计，不能用简单的整数倍下采样模拟真实协议采集。

## 11.5 Storage 与 Redis 实际读回

**Redis 设备帧。** 隔离对照保持同一采集时序、资源绑定、500 ms 有效期和运行记录。三相位各计划 30000 个设备帧。无法独立证明可读的帧计入不准时。按采样至独立读回复算尾延迟，同时报告源进度、各阶段排队、全部读端缺值、GC、CPU、流量、重连与旧会话。冷启动和运行期分别列出，均计入分母。短测不替代生产验收。

必须在 DG→Collector→Sink→Kafka→Storage→TDengine 的真实路径下验证 RAW/PROTOCOL/BUSINESS 三等级、PointTable 映射变更和采样时结构身份、GOOD/BAD/UNCERTAIN/NOT_COLLECTED、NULL、64 位 MIN/MAX、COUNT/AVG 精度约束、历史查询/聚合、去重、重放及 ACK 前物理持久化。

不构造假 Kafka 消息来替代 E2E。30 台 $\times$ 500 点 $\times$ 10 Hz 目标和 100/300 台扩展均以本轮实测为准，其他工况的报告不可替代。

必须在 DG→Collector→Redis 的真实路径下验证：正确的业务点身份、时间、质量、最新值覆盖、TTL/过期、设备隔离、多采样率、重启恢复和输出目标停用；不能直接向 Redis 写测试数据并将其作为全链路 PASS。可选其他 Sink 出口仅做单独诊断，不增加第四个验收终点。

<p class="table-caption">表 11-5 Storage 最终落库、查询与恢复验证</p>

| ID | 完整链路下的实际事件 | 独立验收判据 |
|---|---|---|
| ST-E2E-01 | 首次可靠设备记录写入 | Database、Supertable、Subtable 按规范创建；SQL 与 QuerySamples 一致 |
| ST-E2E-02 | 三等级分别交付并归档 | RAW/PROTOCOL/BUSINESS 身份、值、质量分别核验，不合并负载分母 |
| ST-E2E-03 | int/uint/float/bool/text/bytes 和 NULL | 类型、数值、质量位及微秒时标保真 |
| ST-E2E-04 | 重复消费与同键不同值 | 幂等、按 Offset 顺序完整覆盖、NULL 不丢 |
| ST-E2E-05 | Kafka/TDengine 故障与 Storage 重启 | 未确认写入回读核验，Offset 连续且无错误跳过 |
| ST-E2E-06 | 不同 PointTable 历史数据 | 旧数据解释保持固定，不由当前配置覆盖 |
| ST-E2E-07 | 分页、过滤、统计与导出 | 半开时窗、Quality、分组和最终文件可独立复核 |
| ST-E2E-08 | 阻断分区和任务恢复 | 权限、状态、错误分类、`expected_offset` 防跳过 |

Storage 专项覆盖三出口历史链路。完整验收还须纳入 EnergyManager、双控制通路隔离及 Common 九项 RPC。按真实工况、分支和 pytest nodeid 建立完整分母，禁止以测试收集数量替代业务覆盖。

## 11.6 业务专项与测试映射

<p class="table-caption">表 11-6 业务场景与测试 ID</p>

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
| EE 自然事件、试验、恢复与复核 | E2E-UC-008 | E2E-TC-008-01 | functional、reliability |

每个分支均需独立观察点。表内测试 ID 指向第8.4节定义的完整用例。专项场景独立取证，按所属用例汇总。

<p class="table-caption">表 11-7 E2E 专项验证与验收条件</p>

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
| E2E-UC-008 | E2E-TC-008-01 | `e2e/functional`、`e2e/reliability` | A/B 来源分别复算，核对事件、试验、无 Storage、缺口、重启与权限 |

质量类型、故障服务和数据等级分别作为测试参数，逐一保留实际执行记录。静态检查或对账算法单元测试不能替代真实链路。

## 11.7 双场追溯验收

同一最终候选的 A、B 各连续至少 600 秒，资源不足时先 B 后 A。分别核对 T01～T25 适用边界、命令反查和样本正查、同槽竞争、超期跳过、撤权、重启错配、混合恢复与台账收缩。

逐项标记缺口和不可观测边界。对照关闭、基础、完整追溯，测量 CPU、RSS、P99、缺采与控制超期。阻断 Storage 验证不反压采集和控制。

追溯开销预算按基础 3%、完整 5% 相对 CPU、主路径 P99 增量 1 ms 单列测量，禁止新增缺采或超期，不替代既有门禁。

## 11.8 双场时基及厂商隔离

双场分别保留连续主窗、停止供数及排空三时点证据。运行前独立观测时基至少 180 秒，全程记录，关联调度跳槽、原始长间隔、目标期限、反馈和评价。原始失败保留，禁止拼接或插补。三机并网点须有实际汇集证据，持续零功率需解释。逐命令区分接纳、执行、反馈和物理响应。

DCEMS 只在获授权的新隔离仿真实例按官方流程获取机器码、签发、安装及核验许可。验证厂商实际运行容器的挂载、独占控制和网络隔离。禁止归档机器码、授权码、密钥及环境文件。恢复票据、现场操作与历史卷迁移另行授权。

# 12. 容量、性能、稳定性与故障恢复

## 12.1 投产目标与预算冻结

若缺少正式目标，先完成能力测量，另行批准目标后重新执行生产验收。每个交付配置在正式执行前填写表 12-1并由需求责任人冻结。填入具体值、单位、统计窗口、来源条款及批准记录。无正式目标时仅能做能力测量，生产资格待定，当前不得放行。试验后不得选取有利的重复轮次或改用观测峰值作为验收阈值。

<p class="table-caption">表 12-1 待签署的生产条件与判定方式</p>

| 项目 | 必填内容 | 通过条件 |
|---|---|---|
| 范围与规模 | 主机预算、实例、设备、点、频率、协议、可靠分支、并发用户与混合读写 | 全部目标同时施加，实际源频率和用户操作率可核 |
| 时效与准确性 | 各路径 P95、P99、最大时限、控制周期、时钟误差、丢弃规则和数值容差 | 逐窗口逐分支达标，超时和缺样计入分母，安全约束逐次满足 |
| 持续运行 | 预热、额定时长、重复次数、采样间隔、内存与积压增长限值、句柄及磁盘预算 | 每轮独立达标，停载后在限期内排空并回收，无无故重启 |
| 恢复 | 各故障检测时限、可容忍数据损失、恢复时限、追赶与人工恢复步骤 | 从故障发生至实际业务回读恢复计时，可靠确认数据零不可解释损失 |
| 负载隔离 | 查询、归档、重算和导出配额及控制链预算 | 施压时控制与采集保持原期限，超配业务受限且原因可查 |

## 12.2 固定基线、扩展负载与排空

**生产调度专项。** Modbus、ADS、IEC104 分别以 100 台每台 75 点、200 台每台 20 点、200 台每台 75 点执行 10 Hz 均匀错峰。单进程和多进程各测一组，Redis 连接比例 0.5。使用生产轮询调度和发布接纳，记录进程分片、CPU、协议输入边界和独立可读证据。启动及预热不计入稳定期，预先固定计量窗口。稳定期内唤醒延迟、跳槽、覆盖和未见帧都不得剔除。逐场按全部计划帧分别计算计划及采集至可读严格小于 100 ms 的比例，工程底线各为 99.7%，目标 100%。仍列出 99.9% 生产判据，隔离试验不能替代全系统准出。

按总体设计 H01～H12 对四模块逐项核对，含观测开关、列缓冲归还、协议样本构造、一次编码、回执抑制、写权撤销、NOSCRIPT、控制过期与联锁。三协议各两种规模与三种相位逐场独立判定，双口径严格小于 100 ms 的最低工程目标为 99.7%，同时列出既有 99.9% 生产判据。全部计划帧作分母，无独立证据计未通过。每场记录实际处理器、进程数、各进程分片、连接总数、运行时长及计划槽。隔离回放、真实现场协议及全系统共载分别报告。未满足原生产判据不得签发准出。

三协议采集优化对照必须从协议响应解码开始，固定前后版本的输入、设备映射、硬件配额、连接比例 0.5、相位种子、运行时长与读端。100 台每台 75 点及 200 台每台 20 点均按 10 Hz 分别执行同步、均匀错相和固定种子随机错相。固定时标后逐字节对照两路载荷，并复查异常质量、缺采、异时标、原始字节和跨周期复用。独立读取 Redis，分别报告采集及计划至可读严格小于 100 ms 的计划帧占比，逐场均应达到 99.9%。隔离响应回放与真实协议共载单列，不得相互替代。

保留表 12-2的全部条件。30台和100台各500点、10 Hz、60秒工况按99%源覆盖及对应120秒、180秒排空要求复测。

300台超载探索单报，不能替代额定工况。30台、600秒、每30秒观察的三出口基线继续执行。额定持续运行窗口另按表 12-1冻结，禁止从短窗口外推。

每轮保存源记录、时钟偏差、资源序列、队列峰值、积压斜率、错误和末端回读。

三出口容量、恢复和长稳的正式设计不强制所有环境使用同一套预设数值阈值。首先根据真实业务规模开展能力测量，收集源采样有效率、可靠消息完整率、端到端 P50/P95/P99、Kafka/JetStream 积压、TDengine 物理行数、CPU/RSS、故障检测与恢复轨迹，再用测得的能力曲线与实际运行需求共同形成可复测的目标。性能验收与能力测量分开报告。

<p class="table-caption">表 12-2 基于实测的容量与可靠性基线</p>

| 测试 ID | 测量工况 | 必须记录的观测项及判断 |
|---|---|---|
| E2E-TC-004-01 | 30 台 $\times$ 500 点 $\times$ 10 Hz；60 s 基线窗口 | 理论源速率 150000 点/s；真实三出口持续运行、源/末端关联、吞吐与积压曲线；规定的 99% 源覆盖与 120 s 排空条件仅适用于对应验收工况 |
| E2E-TC-004-01（100 台工况） | 100 台 $\times$ 500 点 $\times$ 10 Hz；60 s 测量窗口 | 理论源速率 500000 点/s；记录扩展时吞吐、延迟、资源和瓶颈；规定的 99% 源覆盖与 180 s 排空条件在对应工况的复测中不得擅自变更 |
| E2E-TC-004-01（300 台工况） | 300 台 $\times$ 500 点 $\times$ 10 Hz 的超载探索 | 理论源速率 1500000 点/s；记录背压、积压、资源、丢弃/拒绝、恢复及性能拐点，不要求宣称生产承载能力 |
| E2E-TC-005-01 | 30 台 $\times$ 500 点 $\times$ 10 Hz；现有 600 s 长稳窗口 | 每 30 s 观察三出口新鲜度、消费/写入、资源变化、积压与错误；识别持续增长、停滞与回收行为，按实际测量建立长稳基线。GetMetrics 请求各模块默认窗口，观察间隔独立于指标窗口。Storage 同一进程相邻累计量按实际单调时间间隔计算增量和速率，缓冲量保留瞬时值。实例变化或计数回退判为证据不连续，禁止跨段相减 |
| E2E-TC-005-01（故障注入） | NATS/Kafka/Redis/TDengine 等逐一注入故障 | 记录实际故障时长、检测、退避、重连、排空与数据一致性；规定的 7 s 故障注入、30 s 恢复观察作为对应工况的固定可比条件 |

**故障窗口排空。** E2E-TC-005-01（故障注入） 在停止激励后、采集仍持续时，固定各主题分区的 Kafka 末端下一偏移量（已提交下一偏移量加观测滞后量）。

在原 120 s 排空期限内，故障前后分区集合须完整一致，各分区经代理确认的提交位置达到该水位，持久化确认覆盖该水位之前的记录，无阻塞或未完成重放。

持续输入下另记全局滞后和缓冲是否同时归零。固定水位仅证明对应 Kafka 前缀已排空，不能替代物理源窗口对账、上游可靠消息对账或原时间与数值容差。

固定水位首次在期限内达标时，保存观测时刻、各分区进度及耗时。物理源对账独立计时取证，不回写先前的排空结论。另记最终快照、重放和阻塞，不得以首次达标掩盖后续回退。

按 100 ms 窗口关联全部 DG 原始执行步，按采样时刻核对有效状态、质量与方向。另按采集身份核对 JetStream、Kafka 和持久化样本。

无有效采集时标明缺口，不能计算为交付成功。故障窗口丢失、时钟偏差和已接受消息丢失分列，保留原批准的物理覆盖率门槛。

源采样覆盖率与已接受可靠消息的完整率是两个独立指标。实时最新值允许按设计覆盖；普通历史不得在来源处置前 ACK，损失必须按 §12.6 核实，回放不得产生错误业务行为。

既有 manifest 的 `REPLACE_APPROVED_*` 只是未配置参数，不可作为数值证据；能力测量允许在安全边界内不设置任意 CPU/RSS 上限，但应保留完整曲线。批准了数值阈值的工况须按相应阈值判定，测量有效不能代替达标。

## 12.3 EE 基线与分档复验

EE 保留其 TC-06 的30台、每台10点、10 Hz、10分钟基线。专项复验采用独占预算，另按固定10 Hz、每轮600秒、18万至36万行等间距五档各三轮复核，逐档报告最差轮次与抖动原因。

采样周期与绑定不符、样本为空或资源争用必须单列。EE 单独容量、Kafka 和 Storage 单链测量不得替代 D12 同窗三出口。

保持 10 Hz 与 600 秒，按初始负载的 25% 递增。五档依次为 180000、225000、270000、315000、360000 行。

逐档冻结设备、点及行口径，核对实际源速率、计数守恒、队列峰值、P95/P99、丢弃、资源与恢复。每次从相同初态开始。出现错误、丢失、持续积压或超限即停止升载，记录首败、恢复和未跑档次，修复后按计划复测。未完成全部规定轮次不得给出全档通过，不能用短时峰值代替持续能力。

## 12.4 Kafka 发布与 Storage P3

在隔离真实 Kafka 上分别运行 64、128、256 在途发布，逐档核对 180000 个预期记录、真实 ACK、重复、超时、重试、吞吐、延迟与分区末端。发布器独测不启动 Storage，按冻结生产配置和诊断变体分别报告，不能以相邻档成功覆盖指定档失败。

按 Storage 第10.6节逐级执行裸库、Kafka 至 Storage、Sink 至 Kafka 和完整路径。单实例 P3 为 30 台、各 500 点、10 Hz、150000 点每秒、300 行每秒。

真实不同点与变化值，分清逻辑行、消息及物理批次。发布速率不得低于目标。60 秒初筛按发布时长 10%～90% 稳态窗口计算，持久化不低于目标的 95%，lag 与缓冲增长斜率分别不高于目标速率的 2%。

生产资格仍要求至少 600 秒同工况且无持续积压。逐秒记录持久化、提交和队列曲线，尾部排空另计。按身份、时间、等级和最终位点逐值核对 SQL、RPC、质量与 RAW 载荷，禁止以最终排空替代稳态达标。

100 台和 300 台的扩展结果不改变单实例 P3 门槛，第12.2节的三出口工况仍独立必测。

## 12.5 故障、隔离与恢复

**EE 采样独立性。** 固定评价绑定，在业务最大间隔允许时分别读取 5 Hz 和 10 Hz 区间，比较在线及历史结果。覆盖小幅抖动、半周期偏差边界、缺行、重复、逆序、区间内变频、前驱与尾部不足、坏质量和跨段缺口。不得以评价通过代替采集准时率、故障覆盖及历史对账。

**分层取证。** 正常窗口与故障窗口分离。按设备及批次关联周期执行、接纳、JetStream 入流与投递次数、Kafka 分区位点和可见时刻、Storage 连续提交前缀及评价检查点。

分别统计唯一时标数、空槽、无效质量、最大间隔和数据年龄。不得以平均频率、末条新鲜度或零消费积压替代全窗核验。故障注入分别覆盖未入队、确认迟到、写入未知、输入失活、权属失效、合法恢复及带载停机。逐项核对首个缺口、重复、积压排空及独立实例末序。

普通 AGC 与正式试验均需按请求、命令、设备、信号和配置版本核对输出和派发，试验由 EM 独立核实状态。普通控制不要求试验标识。独立比较设定回读、实际响应和并网点调节精度，缺证或冲突拒绝归因。分层诊断与离线测试不能替代两个独立生产场景的连续正常运行验收。

依次注入第9、11、12章规定的消息、缓存、数据库、工业通道及进程故障，保留原7秒故障、30秒恢复观察和120秒固定水位排空工况。另做持续输入与停止激励两种对账。逐点核对检测、退避、重连、补读、消费位置、实际持久化和其他分支影响。共享 Redis 时分别施压页面、录波和分析，核对逻辑库、键空间、配额与控制周期。

**故障与身份判据。** 不同 Bootstrap 子集可能指向同一 Kafka 集群，按真实集群标识和消费组核实唯一性。跨主机迁移须独立验证旧实例已隔离。注入 TDengine 原生连接挂起与 SIGTERM，核对退出时限、资源回收及位点安全。单独 Storage 吞吐量不能替代三出口同窗实测。

分别注入 JetStream 非连续成功和 Kafka 分区缺口，核查逐条确认与连续提交。Sink 在 Configuration 不可用后恢复、分支阻塞、未决 IPC、工作进程迟到响应和停机竞争下，核对请求代次、消息归属、确认位置、在途数、终止期限与残留进程。

未处置不得确认源消息，未持久化不得前移 Storage 提交前缀，恢复后不得重复产生业务副作用。

## 12.6 普通历史采样的恢复与当前任务隔离验收

**执行与复用。** 开发回归按源代码、共享依赖、协议、配置、供给、环境和证据摘要判定影响范围。无相关变化的成功项引用原始候选与原件，标为 `REUSED`，不得计作本候选新执行。

未知影响保守重跑。失败和阻塞保留最差结果。相同条件默认执行一次，需要复核时总计至多三次。不同负载、协议、切点、采样频率、持续时长和独立签署职责不得合并为相同条件。

**正式门禁。** 模块批次按普通与真实适配分区，核对两者并集。相同静态命令只执行一次，后续模块绑定原件。系统一次执行输出技术结论和生产准入结论。Release 独立运行并生成唯一正式收集。分别记录命令和逐节点耗时。容量独占，其他场景仅在端口、卷、网络及资源隔离后并行。不得将旧诊断结果拼入正式证据。

**否定用例。** 必查十机双通道整批接纳与超额零执行、PFR 内部增量及非法模式拒绝、旧值恰好相同的过期命令、恢复后同目标不同身份、停机未决写入、短故障缓存足够时逐键恢复。两个工业场景各连续 600 秒，独立核对调度输入、命令、实际安装、反馈与历史数据。EE 空窗需依据业务事件解释，不能以零差异自动通过。

同一候选、同一业务负载，分别对 DCEMS + EE 和 EM + EE 进行无积压对照及带积压试验。保持现场协议入口、DCEMS 的 Modbus 输入、独立执行反馈和原有采集、控制、容量及长稳指标。禁止改用直接接口注入。以下分项逐项裁决，不以单项恢复替代系统通过。

1. **正常及可容纳短断。** 分别阻断 Kafka、NATS、Redis、TDengine，持续送数，再次中断。正常窗口无新增缺口。Kafka 故障时可靠出口受控背压，实时通道继续工作，未超过条数、字节和年龄预算的有效已接纳样本在恢复排空后必须逐键齐全。源断链未采、未入流和未接纳另列。Redis 只核对最新有效值，TDengine 按已写 Kafka 的全部有效键核对。
2. **确认。** 选中数据在同代 Kafka 主题的 Broker 明确确认后即完成交付。逐条异步发送普通 JetStream ACK，不等待服务端回执，发送失败计数后释放本地记录。失败或未知不确认。验证 ACK 丢失可重投且业务结果唯一。
3. **退出与恢复。** 普通历史停拉后限时排空，未确认消息由原 Durable 按保留策略重投。强制重启允许损失在途普通历史，须独立核算缺口，不放宽正常运行、控制或必要审计要求。复核同卷重启、旧进程互斥和目标换代保护。
4. **背压。** 核对内存上限、源积压、重投和保留边界，恢复后验证新数据继续交付。
5. **业务隔离。** 按同一运行区间及源事件时间将所有 DG 步归入左闭右开的 100 ms 窗口。按命令身份逐步核对方向、时效和唯一执行。重放不得刷新实时镜像、触发控制、回退 EE 在线水位或改变已封窗原结果。另核对历史重算与独立冷读。

**对账口径。** 按来源代次、设备、任务、等级、事件时间和记录身份建立唯一集合。分别列过滤、拒收、已接纳、在途、待回放、明确丢弃、结果未知和独立读回。重复投递只计尝试，不重复计唯一键。记录重启前后指标归零边界。无持久化凭据的未知项不能记成功或确定丢失。正常与故障窗口分开报告，历史审计沿用原裁决。

**Web 缓存容量验收。** 分别选择同风场两个 Sink 实例，在一个实例设置 128 MiB 和 60 秒，核对工作库中为 134217728 bytes、另一实例不变。

验证保存未发布不影响运行，发布回读与重启一致，再扩至 256 MiB，回退后复核。断开 Kafka 制造积压，尝试缩至占用以下，核对旧配置仍有效、存量未被清空、排空后可重新应用。

覆盖只读用户、非法输入、预算超限、无观测、跨风场切换和发布响应丢失。验证修改容量不改变控制输出、实时缓存、历史记录身份或配置外目标。

## 12.7 追溯通道故障

追溯专项必须分别注入首次连接失败、运行中断线、发布超时、满队列、停机及恢复。核旧记录无重发，未丢业务审计与可靠测量。分开核生产、丢弃、JetStream 接纳、Kafka 位点、TDengine 唯一记录及缺口。正常窗要求完整，故障窗必须显式记缺口。禁止以诊断丢弃为由降低业务验收标准。

## 12.8 共载与恢复核验

时标按分区核对产出、消费、提交及物理身份。持续共载检查积压趋势，停源后须追平。连续两次停机均应正常退出，记录各阶段耗时、未决责任及重启核账。交叉复测多分区乱序、重复、冲突及未知写入。控制按同设备同周期拆分发送、协议应答、安装与独立反馈，保留慢应答过期拒发反例。在线评估与冷读历史逐事件复算。

## 12.9 持续供给与事件判读

独立核对各路持续输入、已提交速率、欠账斜率、停源追平及两次正常退出。分别报告采集准时率、独立读取和 EM 实际读取，禁止以零缺值抵消采集失败。连续控制将计划、分配、受理、发帧、应答、安装、覆盖与严格同值逐项关联，安装前已有同值单列，离散动作仍按逐条独立反馈裁决。

**D12 历史一致性。** 表 12-3 规定采集与历史证据的核对方式。同代固定主窗内，按预热相位展开 100 个采集槽。采样相对计划槽的容差上限为 20 ms。每槽须有唯一有效的 Collector 原始批次，按风场、任务、设备、点表、测点及采样时标取证。缺证、重复、错代、坏质量或缺槽均不得通过。

<p class="table-caption">表 12-3 采集与历史证据边界</p>

| 核对对象 | 判定依据 |
|---|---|
| 测试供给 | 保留供给代次和路由。DG 源时刻、相邻步原值及可观测的网关内部模型版本用于定位。模型精度和模型步与采集之间的相位差只作诊断，不要求锁相 |
| 采集边界 | 核对网关实际供值与采集原始寄存器、字序、缩放和质量。供给版本或路由错误不得归入模型误差 |
| 历史回读 | 以独立留存的采集帧为准，RAW 按原始寄存器，协议级按解码值，业务级按映射值。SQL 与 RPC 分别核对同一采样时标、值和质量，逐级各 100 槽全覆盖。不得改写时标或用最近同值补槽 |

采集分别按 5 Hz、10 Hz 核对。EM 和内部定周期激励按 200 ms 独立计槽，600 秒十机双轴为 60 000 笔，90 分钟为 540 000 笔。A 场按厂商实际指令核对。共同夹具验证 G1 以 Commander 为目标，G2 保留 Generator 授权。

通过短场前置项后再进行同代 90 分钟长场，独立审查、模块证明和正式门禁使用同一候选。

## 12.10 共载和停源后的分区核账

对同一主题、分区和消费组，令 $H(t)$ 为可见高水位，$C(t)$ 为已提交的下一消费位置，二者采用相同位点边界。欠账量和观察窗内的平均变化率为

$$
L(t)=H(t)-C(t),\qquad
\frac{L(t_2)-L(t_1)}{t_2-t_1},\quad t_2>t_1
$$

<p class="formula-caption">式（12-1）共载和停源后的分区核账</p>

各分区分别保留供给、持久化、提交和缓冲序列。位点差不能证明物理行数或内容正确。持续供给、停源排空、重启追平和两次退出分别裁决。60 s 初筛的容差不适用于长场。

<p class="table-caption">表 12-4 正常共载的独立裁决</p>

| 对象 | 同窗证据 | 不通过条件 |
| --- | --- | --- |
| 可靠历史、运行记录 | 逐分区列出连续子窗的输入量、提交量、积压峰值、变化趋势和最老欠账年龄，另核对物理内容 | 持续积压、未解释的差额或异常退出。不得用停源排空或其他分区的余量抵扣 |
| 实时供数 | 按必需键逐轮核对独立读取与 EM 实读，保留两套分母与交集 | 正常应供期间缺值或采用过期值。主动暂停写入、断链和限核试验单列 |
| 连续控制 | 按表 9-17 逐设备、逐轴追溯相邻槽，未受理和安装前被覆盖分列 | 任一硬限制违反，或任一强制比例未达标。不得将缺位从计划中删除 |

# 13. 安全、权限与运行保障

## 13.1 权限与运行保障

按主体、风场、对象、动作、入口和会话状态展开允许与拒绝矩阵。对未登录、无权、撤权、过期、跨场、确认载荷变更逐项核对数据可见性、下游调用次数及审计。验证最小挂载、受信连接、凭据脱敏、备份访问、日志轮转、磁盘不足告警和容量耗尽时的安全行为。日志、指标和诊断须能从一次业务失败定位到实例、依赖及区间，导出证据不得包含凭据。

## 13.2 挂载、升级与恢复

备份须可在独立卷实际还原。先隔离旧实例，验证配置、身份、数据库及文件索引，再核对消息位点、账本、审计链、未决操作和设备最后动作。缺少确认时保持受控停用，人工核实后方可恢复发令。验证恢复后首条新事件、首个新查询和受权操作。只验证备份文件存在或容器重启成功不得通过。

在私有挂载环境核对卷归属、只读路径、符号链接、越界挂载和权限拒绝。缺隔离环境记阻塞。镜像构建负例须命中预期拒绝原因，依赖缺失或错误构建上下文不得计作安全通过。双独立引擎和跨管理机竞争按第4章逐项重做，失去所有权的一方不得继续操作。

# 14. 测试执行、证据与独立签署

## 14.1 执行顺序与记录

冻结范围后先做静态、构建及收集核对，再做模块、真实适配器、独立部署、分段、完整链路、入口与专项。失败后允许隔离诊断，保留正式失败，严禁拼接不同候选的最好结果。每次正式重跑使用新的证据目录。

完整收集清单只有一个权威生产者。执行前在计划中指明该步骤。若发布流程内置全量收集，由其产生正式清单，前置探索性收集单独保存。

出现两份正式清单必须判流程失败并调查，禁止事后删除一份。按完整参数化节点对账，保留失败调用、清理错误、跳过原因和阻塞判定。一个节点含多个事件时保留全部事件，节点按最差状态只计一次。

JUnit 声明与原件不符时保留原始字节、失败回执和原因，禁止为使数量一致而删事件。

分别保存模块、适配器、系统和发布结果。回读命令、退出码、测试原件与独立评审后重算裁决。按候选分别列出收集、执行并集、遗漏、未知、重复及混合状态。硬件单列，软件差集必须为空。发布脚本未选择的可靠性、性能、系统、浏览器和人工项目仍须由对应正式阶段覆盖。静态检查与契约矩阵成功不得替代实际业务验证。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  A["模块独立验收（各模块设计书）"] --> B["独立部署、真实容器与 G2+DG 模拟 PLC"]
  B --> C["26 段 INT：采集、出口、控制、评价与管理"]
  C --> D{"全部必要 INT 通过？"}
  D -->|"否"| R["归因、修复及定向复测"]
  R -->|"重新冻结并独立重跑"| A
  D -->|"是"| E["完整业务 E2E：DCEMS、EM、Storage、EE"]
  E --> F["同源联合 E2E、控制权切换与隔离"]
  F --> G["故障恢复、容量、600 秒全链长稳、部署验收"]
  G --> H["证据归档、统一清理任务容器"]
```

<p class="figure-caption">图 14-1 分段集成、完整业务闭环、联合系统验收</p>

先通过模块、适配器和独立部署，再执行全部 INT、四项业务专项、同源联合 E2E、真实入口与系统专项。执行计划覆盖系统、性能、可靠性和唯一正式 Release。隔离诊断、受限复测和历史结果不得移入正式运行。

## 14.2 冻结与变更控制

在首次正式运行前，锁定设计版本和摘要、原要求与工况、验收阈值、节点及命令、环境、源码和制品。变更需记录编号、旧条款、新条款、理由、决策人、影响对象、分母增减、证据有效范围和复测计划。合法依据包括明确的新决策、新需求、可证实的设计错误、经论证的功能细节完善和架构调整。纯排版修订仍须检查引用。

测试失败、环境欠缺、目录组织、工具限制和工期均不能单独证明设计需要改变。涉及删除能力、延后强制项目、扩大容差、降低阈值、改用替身或缩小分母，须项目负责人明确批准。独立测试方只能提交问题及建议。批准后重新冻结并回溯受影响的上下游、数据、接口、测试和既有证据；不得把原失败追认为通过。

保留全部正式测试编号、强制工况、判据及失败记录。诊断和正式复验分开归档，新候选正式准出须重新核准范围和签署，完整执行适用门禁。开发回归按 §12.6 复用。

## 14.3 证据目录与回执

正式运行在干净工作树外新建证据根目录。设置 `WIND_GATE_SOURCE` 为候选完整 SHA，`WIND_GATE_NODES` 指向根目录下专用的空节点目录。

模块完整执行使用同一 `--record`，每个模块只登记一次。重新执行须新建证据根目录，保留失败原件。系统通过 `--modules-manifest` 回读，发布门禁保留两个 JUnit。

全部完成后用 `python scripts/gate_nodes.py "$WIND_GATE_NODES" "$WIND_GATE_SOURCE"` 逐节点对账，不得根据单一门禁授予发布资格。

独立评审清单在证据根目录内，包含 `SOURCE_SHA`、`module` 与各评审项。Deployment、Web Server、Web App（门禁键 `web_admin`） 使用 `--review`。

系统在模块清单同目录读取 `architecture.json`，模块名为 `architecture`，逐项覆盖 ARCH-01 至 ARCH-15。

各项分别记录 `result`、`command`、`nodes`、`evidence`、`sha256`。附件为独立审查者核对的单项 JUnit，根元素 `testsuite` 的 `name` 为模块名、点号和项名，`source` 与 `command` 对应候选及命令，直接子元素 `testcase` 的名称按序对应节点。

原始日志、业务对账数据与独立意见须另存供人工复核，机检无法证明评审者身份或业务结论。

模块执行器另存阶段回执，绑定候选、模块、命令、退出码、日志及报告摘要和逐节点身份。回读时重新核对节点、声明计数与实际结果。变更节点、修改计数、伪造完整自洽附件及缺少原件均不得通过。

每次联合全链运行必须保存 `source_sha`、`image_digest`、`run_id`、全局 `config_hash`、Farm/Service/Task、设备/测点、激励开始/结束时间、原始源记录、三个最终出口的采样窗口、各末端预期和实测、容差、运行时健康、请求级控制执行证据、测试命令及证据路径。

DCEMS 增加 Vendor 镜像摘要/DB 种子哈希/有效授权状态（不提交许可密钥）、算法模式及控制目标；Storage 增加 Kafka offset、宽表查询和独立 SQL；Redis 增加键/TTL/最新值。

评审原件逐项唯一。逐项核对 29 项评审实证（Deployment 4、Web Server 5、Web App 5、架构 15）及对应节点，新增项不得排除。

评审清单同目录的 `attestation.json` 顶层含 `SOURCE_SHA` 与 `runs`。每个 `模块.项名` 保存 `command`、`expected_nodes`、`executed_nodes`、`report_sha256`、`output`、`output_sha256`、`exit`。输出必须指向非空原件相对路径，节点按批准与实测分别生成。

## 14.4 独立复核与发布

同一提交、同一独立证据目录先由 `gate_run plan` 固定 29 项实测映射，再由 `capture` 采集原件。独立评审人核对原件后执行 `gate_review batch`，逐模块保留真实签发及目录外回执。禁止自签、复用旧目录或以预检代替业务验收。缺少真实工程、资源批准或签发材料时保留阻断。

`gate_run finish` 复核回执与原件，执行 Release、Soak、Performance、System，按完整收集清单和同一节点最坏状态对账。未执行、阻断、仅测量及硬件未授权均不得计入通过。技术结果还须与独立双场、故障、容量、长稳及冻结专项交叉核对，不能自动批准生产发布。

开发者提供绑定候选的命令与预期节点计划。独立审查者执行、复核各项原件和实际结果。保留干净候选、运行编号、证据根、工具环境、原始日志、逐项 JUnit 和完整摘要链，自动生成模块核验索引及最终清单回执。

**归档交付。** 仅在隔离目录收集和脱敏。对原件生成逐文件摘要，压缩后在空目录还原，逐项校验并复算。验证成功再删除本次暂存的散件，只提交压缩包或有序分片及必要的摘要索引。失败时保留本地材料，不上传未验证的归档。禁止删除业务源数据、配置和仍被依赖的验收原件。

无需另设预批席、受保护审批目录或双重人工签署。证据不得自证身份。审查者与代码作者不同，审查者修改的代码须由另一方复核，单次通过不得覆盖既往失败。技术通过不产生发布授权，最终生产发布由项目负责人明确批准。

CTRL-02 至 CTRL-06 及 E2E-02、03、05 由开发者按冻结工况、真实点表和设备范围准备标准输入，独立执行者核对并留存摘要，无须逐案人工预批。未绑定实际出口、缺失能力、无预期响应或输入越界须拒绝。模拟软件功能与实际电网合规测试分别裁决。

## 14.5 生产证据索引

<p class="table-caption">表 14-1 生产准入证据索引</p>

| 证据组 | 可复核内容 | 验收归属 |
|---|---|---|
| 版本和制品 | Git SHA、镜像 digest、Proto Descriptor、部署 Manifest、Schema 与配置全局 Hash | 公共契约和部署 |
| 需求与模块 | 所有参与模块 UC/SC/异常/恢复的完整分母、验收主表、实际 pytest nodeid 和执行记录 | 各模块正式《测试与验收》章节 |
| DCEMS 控制 | Vendor 许可和真实镜像、工业抓包、G1→Commander→G2、DG 物理状态与反馈再采集 | FL-DCEMS |
| EnergyManager 控制 | Redis 真实输入、周期状态、逐机 P/Q、Commander 请求 ID、DG 物理真值与再次采集 | FL-EM-CTRL |
| 控制权冲突 | 正式控制权配置、两侧真实请求、Commander 权限与 Fencing 账本、无越权写入 | FL-EM-COEXIST |
| 存储与可靠性 | Kafka/JetStream 确认、TDengine 独立查询、UNKNOWN/断链/重启恢复和时间证据 | FL-TD / RESILIENCE |
| 性能与容量 | 固定工况、阈值、P50/P95/P99、吞吐/积压、闭环时延、安全约束和原始测量 | CAPACITY |
| EnergyEvaluator | 两类控制场景、分区与检查点、输入快照、独立复算、版本、试验、审核、无 Storage 与跨窗恢复 | FL-EE |

# 15. 需求与测试双向追溯

## 15.1 双向映射与缺口

命令追溯保留子命令、参数组合、授权范围与副作用。HTTP 追溯按方法及路径核对，占位符异名须验证绑定值及对象范围。页面按父菜单、入口、对象及角色逐层验证，包含撤权、无数据和依赖失效。设计条文与生成契约匹配仅证明静态覆盖，实际行为须有独立观察记录。

**跨模块追溯一致性门禁：** 以各最新模块设计《用例视图》的正式 UC/SC 标识为唯一分母，逐条建立 `跨模块测试 ID → 源模块 UC → 场景及异常分支 → 实际协议/数据观察点 → pytest nodeid → 证据与裁决` 的双向映射。

共同链路成功不能推导单模块全部 UC PASS，且同一个异常可由多条跨模块场景覆盖但不得重复计入实际完成量。涉及未实现接口、配置 Schema/DTO 未迁移、无真实 ADS/IEC104 Server、无授权 DCEMS 运行环境时，记录 BLOCKED/NOT_RUN 和根因；不得编造单模块 UC 编号、替换独立观察点或遗漏异常。

每个正式测试的需求、场景、异常及参数实例须从批准计划关联实际收集清单，保留精确 nodeid 和未覆盖原因。反查无需求归属的用例，核对范围与目标分类。执行证据保存在独立报告中。

按总体设计完整性规则，缺实现的测试必须在最终追溯矩阵标为 `MISSING`，部分覆盖标为 `PARTIAL` 且写明缺少的断言、依赖或业务边界；只在实际已收集、断言充分时标为 `IMPLEMENTED`。静态测试函数候选不能代替精确参数化 nodeid，跨模块测试不能用不同范围的类似测试抵销缺失。

**验收分母生成及反查。** 冻结时逐模块展开全部正式章节、需求、用例、场景、异常、测试表与追溯行。章节向下覆盖至下一同级或更高级标题前，导言单独核对且不重复计数。保留原始业务标识、详细判据和参数组合，按第3章去重。正文与模块原表共同确定分母，禁止以历史清单、行号或抽样代替。按下列规则双向校验。

1. DESIGN、TRACE、SECTION 对应模块需求、追溯记录和章节。逐项展开正常、边界、异常、恢复与权限反例，逐一关联真实节点及证据。
2. CLI 按命令、参数和交互模式展开。MENU、QA 按全部菜单层级、业务动作与浏览器判据展开，逐角色核验可见、拒绝和撤权。
3. HTTP 按方法和路径展开全部接口表，与正式 OpenAPI 和路由双向核对。RPC 按服务和方法展开全部协议定义，核验流式、授权、超时及取消，覆盖 Common 与专用接口。
4. STORAGE 展开存储专项及全部子工况。CHAIN、SYSTEM 逐项覆盖本设计跨模块链路、镜像部署、架构、门禁与系统场景，分别核对输入、输出、确认与恢复。
5. 从设计到测试、从接口及节点到设计分别反查。每个新增或失配项必须登记，缺项、引用冲突、未经批准的指标变化阻断冻结。历史失败及延期不改变分母。

## 15.2 需求至业务用例及测试

每行的输入、证据及异常判据按第3.3节同号需求执行。XMOD-UR-10 还须证明控制与评价隔离、身份可追踪，证据缺失不得记录达标。

<p class="table-caption">表 15-1 系统级UR—UC—SC—TC追溯矩阵</p>

| 系统级 UR | 适用完整 UC | SC（含正常/异常/恢复） | 独立 TC |
|---|---|---|---|
| XMOD-UR-01 | XMOD-UC-001、XMOD-UC-002、XMOD-UC-003、XMOD-UC-004、E2E-UC-001、E2E-UC-002、E2E-UC-003、E2E-UC-004、E2E-UC-005、E2E-UC-006、E2E-UC-007、E2E-UC-008 | XMOD-SC-001、XMOD-SC-002、XMOD-SC-003、XMOD-SC-004、E2E-SC-001、E2E-SC-002、E2E-SC-003、E2E-SC-004、E2E-SC-005、E2E-SC-006、E2E-SC-007、E2E-SC-008（各-N/-E/-R） | XMOD-TC-001-01、XMOD-TC-002-01、XMOD-TC-003-01、XMOD-TC-004-01、E2E-TC-001-01、E2E-TC-002-01、E2E-TC-003-01、E2E-TC-004-01、E2E-TC-005-01、E2E-TC-006-01、E2E-TC-007-01、E2E-TC-008-01 |
| XMOD-UR-02 | XMOD-UC-001、XMOD-UC-003、E2E-UC-001 | XMOD-SC-001、XMOD-SC-003、E2E-SC-001（各-N/-E/-R） | XMOD-TC-001-01、XMOD-TC-003-01、E2E-TC-001-01 |
| XMOD-UR-03 | XMOD-UC-004、E2E-UC-002 | XMOD-SC-004、E2E-SC-002（各-N/-E/-R） | XMOD-TC-004-01、E2E-TC-002-01 |
| XMOD-UR-04 | E2E-UC-006 | E2E-SC-006（各-N/-E/-R） | E2E-TC-006-01 |
| XMOD-UR-05 | E2E-UC-007 | E2E-SC-007（各-N/-E/-R） | E2E-TC-007-01 |
| XMOD-UR-06 | XMOD-UC-002、E2E-UC-003 | XMOD-SC-002、E2E-SC-003（各-N/-E/-R） | XMOD-TC-002-01、E2E-TC-003-01 |
| XMOD-UR-07 | XMOD-UC-003、E2E-UC-005 | XMOD-SC-003、E2E-SC-005（各-N/-E/-R） | XMOD-TC-003-01、E2E-TC-005-01 |
| XMOD-UR-08 | E2E-UC-004 | E2E-SC-004（各-N/-E/-R） | E2E-TC-004-01 |
| XMOD-UR-09 | XMOD-UC-002、E2E-UC-003、E2E-UC-006 | XMOD-SC-002、E2E-SC-003、E2E-SC-006（各-N/-E/-R） | XMOD-TC-002-01、E2E-TC-003-01、E2E-TC-006-01 |
| XMOD-UR-10 | E2E-UC-008 | E2E-SC-008-N、E2E-SC-008-E、E2E-SC-008-R | E2E-TC-008-01 |

每项UC和TC必须至少属于一个正式系统需求，系统需求的正常、异常、恢复覆盖须从真实运行输入和独立观测反向校核；未实现接口或第三方容器缺失时保持BLOCKED/NOT_RUN，不因复用相同场景而减少必测分母。

## 15.3 控制场景追溯

本表中的 EM 测试场景分别由相关 EnergyManager 需求支撑，但不得用模拟输入替代真实依赖。此表的编号是跨模块测试用例编号，不改变冻结 EnergyManager 本身的 UR/SC/TC 定义；跨系统验收必须进一步关联冻结文档的稳定 SC 分支。

<p class="table-caption">表 15-2 EnergyManager 与 DCEMS 控制场景追溯（端到端目标、正常场景）</p>

| 端到端目标 | 正常场景 | 异常/边界/恢复场景 | 独立观察点 | 通过条件 |
|---|---|---|---|---|
| 实时设备状态输入 | EM-E2E-01（有效设备状态） | 缺测、过期、坏质量、时间回退 | DG 源值、Collector 采样、Redis 独立读回、EnergyManager 控制周期快照 | 标识/单位/源时标/质量不变；无效输入不产生不安全指令 |
| 有功/无功目标及设备分配 | EM-E2E-02、03、04 | P/Q 不可行域、设备能力变化、事件优先级变化 | EnergyManager 逐设备 P/Q 计算记录、Commander 请求、设备独立测量 | 约束保持，未满足目标显式报告，不凭空产生功率 |
| 命令提交与真实执行 | EM-E2E-05、06 | Commander 超时、G2 未终结 I/O、UNKNOWN | Commander `request_id`、`command_id`、Fencing 代际、DG 实际响应 | ACCEPTED、APPLIED/FAILED/UNKNOWN、物理反馈严格区分 |
| 配置及运行管理 | EM-E2E-07、08 | 旧/新配置切换、未授权、慢订阅、订阅 Gap | 全局 View `config_hash`、GetConfig、ReloadConfig、订阅数据 | 原子生效且无旧新混用，拒绝无副作用，缺口显式 |
| 性能可靠性与双路径控制 | EM-E2E-09、10 | 长时负载、DCEMS 与 EM 同设备并行请求 | 两侧真请求、Commander 短期查询账本、Gateway 和 DG 反馈 | 安全不变量必达标；无可信性能目标时按规定限时探索并报告最高已验证规模 |

针对每一个 EnergyManager 设计第1章 UR 异常，正式执行矩阵应追溯到冻结 EnergyManager 的具体 SC-E 分支，再由本表的一项或多项 EM-E2E 场景承担跨模块证明。

不能把一条全链路 TC 的主路径 PASS 等同于该 UC 所有异常 PASS；数据末端 FL-DCEMS、FL-REDIS、FL-TD 与控制 FL-EM-CTRL 分别保留分母。

**集中复验。** 首轮结果独立保留。复验离线停机、二次中断、ACK 丢失和强杀后恢复，按同代逐键核对。十机四场各三次按真实控制槽、原请求号及终态核销，分开记录拖延、跳过、未发、未受理和取证缺失。

事件记录分页须早于环形队列覆盖。两条生产链均使用实际事件时标回查在线服务、历史服务及两次独立复算，另从原始目标变化反查在线缺席，禁止只复算已有事件。配置迁移须验证拒绝错误结构、旧库不变及可回退。

# 16. 统一生产资格裁决

## 16.1 全链路必要条件

<p class="table-caption">表 16-1 完整全链路验收裁决条件</p>

| 裁决项 | 完整通过条件 |
|---|---|
| `COMMON_PATH` | DG→工业源→Collector 的真实公共链 PASS |
| FL-DCEMS | **公共链+Redis→Gateway1→DCEMS**，实际消费、工业读写和启用的控制闭环 PASS |
| FL-REDIS | **设备→Collector→Redis**，独立 Redis Client 全量读回 PASS |
| FL-TD | **公共链+JetStream→Sink→Kafka→Storage→TDengine**，独立 SQL/Storage 查询、物理数据和可靠确认 PASS |
| FL-EM-CTRL | **公共链+Redis→EnergyManager→Commander→G2→DG→再次采集**，逐机 P/Q、执行及物理反馈实际 PASS |
| FL-EM-COEXIST | 正式权限下两路控制通路隔离、无权/旧 Fencing 请求拒绝并有独立证据；未确认并行授权不得同设备双主站 |
| FL-EE | INT-12、INT-13 与 E2E-TC-008-01 分支齐全，线上、重算、审计与隔离证据相符 |
| `CONFIG_LIFECYCLE` | 独立 Config、两引导参数、Info/Status、Reload、Restore 不联动均 PASS |
| RESILIENCE | 三出口全链故障隔离、§12.6 各项分层恢复与控制安全均通过 |
| CAPACITY | 完成真实共同负载下的能力测量；另按第12章冻结目标并独立复验，无目标不得放行 |

**`FULL_CHAIN_PASS`=YES** 必须以上所有必测项目（含 FL-EM-CTRL、FL-EM-COEXIST、FL-EE）实际执行且 PASS，同时所有必测模块 UC、Common 九项及适用的 Watch 业务 Topic 均有可核验的原始证据；

仅发布设计文档不得计为 PASS。**任何单独 INT 或单出口 PASS，均不能作为 `FULL_CHAIN_PASS`**。

若 Gateway1 工业输出与 DCEMS 的真实协议接口不可用、第三方镜像/许可缺失，FL-DCEMS BLOCKED 且 `FULL_CHAIN_PASS`=NO；

不能通过修改 Vendor、模拟 DCEMS 或切到 Gateway2 绕过阻断。

DCEMS 必须满足 AGC、AVC、PFR、惯量、设备级控制、Server/Admin 及其他安全判据。真实 Vendor 因构建/协议实现缺口导致的控制功能限制应清楚记录每项限制与相应 BLOCKED。

DCEMS 普通有功控制须按同一时间基准记录调度目标、厂商采用值、限值、闭环参考值、死区和逐机可调状态。核对 G1 就地开关及就地有功使能的实际读数。

按设备和事件关联普通有功分配、协议写入、Commander 终态、模型执行、独立反馈及场站实测有功。惯量与一次调频指令单列。调度回显、写入成功或同值回读均不足以证明目标引起了响应。

保留原始阶跃及完整观测窗。在相同初态、风况和控制权下补做不同目标对照，覆盖死区内保持和死区外调节。按实际控制偏差、可用功率、斜率限制及厂商策略判定响应，不预设逐机均分。缺少可辨识的目标变化或执行证据时，因果关系保持未证实，不得调整厂商参数或用补测替代原场次。

单列 `FL-EM-CTRL`、`FL-EM-COEXIST` 和 `FL-EE`。各项分别报告场景总数、PASS、FAIL、BLOCKED、`NOT_RUN`、`NOT_APPLICABLE`、环境、版本及独立证据。外部缺陷和本系统缺陷分别归责，已证子项保留结果，受阻链路不得通过。

## 16.2 软件生产资格与放行

<p class="table-caption">表 16-2 不可相互抵销的验收条件</p>

| 条件 | 必备依据 |
|---|---|
| `DESIGN_FROZEN`、`ARCHITECTURE_ACCEPTED` | 范围已批准、无未决冲突，ARCH-01～15 及全部责任项通过 |
| `MODULE_ACCEPTED`、`COMMON_ACCEPTED`、`CONTRACT_ACCEPTED` | 15个模块分别通过，Common 九项、专用接口、协议与调用方实测一致 |
| `CONTAINER_ACCEPTED`、`DEPLOYMENT_ACCEPTED` | 表 4-1与全部部署拓扑、竞争、离线交付、升级及回退通过 |
| `CROSS_MODULE_ACCEPTED`、`FULL_CHAIN_PASS` | INT-01～26、表 8-2、4 项 XMOD 与 8 项 E2E 全部分支、四项业务专项和联合试验均通过，含第16.1节全部条件及 FL-EE |
| `CLI_REAL_ACCEPTED`、`WEB_REAL_ACCEPTED` | 两入口逐动作实测及交叉核对通过，未用替身或导航代替操作 |
| `SECURITY_ACCEPTED`、`RECOVERY_ACCEPTED` | 权限、审计、安全控制、恢复与零重复副作用通过 |
| `PERFORMANCE_ACCEPTED`、`STABILITY_ACCEPTED` | 原固定工况与正式冻结的生产目标分别通过 |
| `EVIDENCE_VERIFIED`、`SYSTEM_GATE`、`RELEASE_GATE` | 独立复核、节点核对、两道正式门禁均成功，证据与候选一致 |

每个条件单独出具结论。先按原始事件裁定失败，再列阻塞、未执行、受限和通过。失败不能被缺证据或其他重复通过覆盖。缺失实现、部分覆盖、跳过、待批例外和未关闭的生产阻断缺陷均不得放行。不适用只允许用于预先批准且可证明互斥的配置分支，保留原行、理由和批准人，不能用于豁免强制项。

所有适用强制项实际通过，且本章全部条件满足，方可签发软件生产资格。保持原始字段语义，如 `FULL_CHAIN_PASS`=YES。结果列出候选、制品、规模、有效范围、版本、现场未测项及签署记录。任一缺项给出 `PRODUCTION_ENTRY=DENIED` 及责任、恢复条件与复测范围。正式放行另由项目负责人决定。

设计冻结须核对 Common、总体逻辑架构、Configuration、Core、软件设计模板与各模块正式设计，包括图形、公式及异常追溯。

未冻结记 `DESIGN_NOT_FROZEN`。模块验收覆盖全部正式 UC、SC、TC 的正常、边界、异常、恢复，历史别名不重复计数。

Common 覆盖 Watch 快照、推送、Gap、取消、授权及全部适用专用 RPC。任一条件不满足须逐项报告 NO 或实际失败状态。

设计冻结仅允许开展实现及独立验收。只有同一候选经独立复核并满足本章全部条件时才记 `PRODUCTION_ENTRY=ALLOWED`。正式部署另需项目负责人批准。
