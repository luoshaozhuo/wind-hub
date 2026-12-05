<h1 class="title">Storage Service 软件设计</h1>

<p class="subtitle">v1_23 · 20261203 · 设备级宽表设计 · 20261127 实现状态与验收边界勘误</p>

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
14. [Quality、写入 ACK 与重放恢复](#14-quality写入-ack-与重放恢复)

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

Storage 是单进程、可服务多个 Farm 的 Kafka→TDengine 历史数据服务，负责消费、规范化验证、宽表物理落地、可靠 ACK、分页查询、聚合、导出与历史一致性。Storage 不复用 Sink 的 Kafka ACK 作为入库成功证据，也不引入多个 Storage 实例或额外 task_storage。

当前配置由 Configuration 的 serv_storage、serv_storage_farm、历史 Kafka Sink 目标和 TDengine 参数组成。Storage 数据库、宽表、消费者位点与备份是独立业务状态；业务配置仅保留当前有效内存版本，不能通过本地 YAML 或历史配置查询重建运行配置。

Contracts 约束存储数据等级、质量、身份、查询和错误语义；Configuration 数据模型负责 Farm 授权关系，CLI 负责独立部署与显式 Reload，Storage 自己负责 Kafka 可靠消费及 TDengine 物理安全。

---

# 3. 软件需求

单进程消费 Kafka 历史数据、进行类型化解析和幂等写入 TDengine 宽表，向业务模块提供查询、聚合、导出及历史数据访问。

## 3.1 全容器化与配置生命周期

本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置更新由 CLI 修改 Configuration 当前 SQLite 后，显式调用本模块的 ServiceConfigControl.ReloadConfig。同 hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 RESTART_REQUIRED。Configuration 不注册 Reload，数据库恢复也不通知业务模块。单个进程同时至多运行一个 Reload。

## 3.2 通用管理契约

Common.GetServiceInfo 只返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id。Common.GetServiceStatus 返回实际 runtime_state、health、已启用 Task 的 dependencies、observed_at、**当前已生效**的 config_revision/config_hash/config_loaded_at 和最近 Reload 结果。Docker Running、配置 enabled、业务 READY 和实际控制/投递成功是不同状态。

## 3.3 模块业务功能

Kafka 消费→有界队列→解析校验→TDengine 写入/安全 ACK 的单进程任务协作，独立 gRPC 查询任务；一设备一 subtable、配置版本变化分表、同表多点宽表列、记录等级/质量/时序保留。

# 4. 用例视图

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 单进程消费 Kafka 历史数据、进行类型化解析和幂等写入 TDengine 宽表，向业务模块提供查询、聚合、导出及历史数据访问。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

## 4.1 细化设计用例与验收契约

本节业务用例是正式测试分母来源，不以当前已有测试文件决定覆盖范围。每个用例必须建立至少一条可执行且可观察的测试用例映射；正常、异常、边界及必要重启分支按总体设计第 9 章的二维范围/目标分类。性能测试先建立有效实测基线；只有存在正式生产目标时才评价目标达标，可靠性硬约束始终单独验收。

<p class="table-caption">表 4-1 业务用例及测试用例追溯与验收条件</p>

| UC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| STO-UC-001 | STO-TC-001-01 | Kafka 消费及验证 | 有效/无效批次与设备映射 | 从 Kafka 接收不同设备和质量组合的合法/非法宽表行 | 无注册 pin、坏 dtype/point_id 时不得写入或错误 ACK | 非法数据拒绝原因、offset 与库中物理行一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-UC-002 | STO-TC-002-01 | 宽表 Schema 创建和演进 | 新增设备、点表变化 | 冷启动/新增设备/切换点表并重 pin，再读取历史和新版本 | 不能把旧版本重解释成新 schema 或丢失历史 pin | supertable/subtable、device_config_id 和历史读回精确对应 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-UC-003 | STO-TC-003-01 | TDengine 混合批写 | 多设备批次及故障 | 对多个设备交错生成批次，模拟 TDengine stmt2 部分失败 | 未持久成功的批次不得 Kafka ACK，失败恢复无坏重复 | 物理写入行/点数、Kafka offset 与重放边界一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-UC-004 | STO-TC-004-01 | 历史查询、分页和导出 | 时间/设备/质量过滤 | 执行分页历史查询、导出，并跨多个设备/质量条件读回 | 非法页 token、超大窗口、坏质量过滤必须拒绝 | 独立 SQL 与 gRPC 全部分页/导出结果一一对应 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-UC-005 | STO-TC-005-01 | 聚合与质量 | 四质量状态、NULL、64 位边界 | 对四质量状态、NULL、64 位极值运行聚合 | 非法 AVG 精度、非数值聚合不能默默截断 | COUNT/MIN/MAX/AVG 与独立高精度参考一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-UC-006 | STO-TC-006-01 | 重放与读取可见性 | 乱序、重复、快照重建；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 制造 Kafka 乱序重放、重复批次和备份恢复；记录注入、检测、恢复起止时间及故障前中后数据 | 不能读取过时 snapshot 或重复覆盖另一配置版本历史 | 任一记录在同 device/config/time 维度结果稳定；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| STO-UC-007 | STO-TC-007-01 | 容量与恢复 | 30 台×500 点×10Hz，断链/重启；记录总测量时间、稳态采样窗口和并发数 | 30×500×10 Hz 及扩展工况测写入与 Kafka/TDengine 故障恢复；预热后计算吞吐均值、P50/P95/P99、CPU/RSS 分布及资源峰值 | 不能提前 ACK、丢已接受消息或让 backlog 无限无告警增长 | 测得吞吐、时延、资源、积压曲线且无可靠消息完整性违例；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`performance` | 待真实收集和断言核验 |
| STO-UC-008 | STO-TC-008-01 | 单实例多 Farm | 同实例多个已启用场站、交叉身份 | 读取多个 Farm 的存储 DTO 并写入 | 不得跨场站绑定数据或错误复用表 | 分区/表/读回 farm_id 精确隔离；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-UC-009 | STO-TC-009-01 | Reload 与重启要求 | 在线可改/结构不可热改配置 | 发起 ReloadConfig | 不可热改配置明确 RESTART_REQUIRED | 已生效 revision/hash 与实际运行资源一致；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-UC-010 | STO-TC-010-01 | 分区撤销与 Fencing | 再平衡、旧 owner ACK 和重放；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 撤销 Kafka partition 并切换 owner；记录注入、检测、恢复起止时间及故障前中后数据 | 旧 owner 禁止继续确认或写入 | offset 与物理行数据连续且无错误重复；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| STO-UC-011 | STO-TC-011-01 | 历史查询性能测量 | 多个 Farm 与大查询窗口；记录总测量时间、稳态采样窗口和并发数 | 运行分页、导出、聚合的实测曲线；预热后计算吞吐均值、P50/P95/P99、CPU/RSS 分布及资源峰值 | 超时与取消不得无限占用连接 | 记录响应分布、资源和结果完整性；用独立观测校验业务终局；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`performance` | 待真实收集和断言核验 |

TC 定义与 pytest nodeid 不等价；只有收集、环境声明和断言实证完备后才可建立正式映射。性能先实测、后由业务需求批准能力目标，不制造数值门槛。


业务用例既允许由多个单元断言证明内部算法，也必须有模块级实际行为证据。涉及两模块或完整源至终点的验证应分别由跨模块和全链路测试矩阵独立承担，不得用内部 Mock 取代工业真实读回。

# 5. 逻辑视图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  K["Kafka Reliable"] --> C["Consumer Task"]
  C --> Q["有界缓冲队列"]
  Q --> P["解析校验 Task"]
  P --> W["TDengine 批量写入 + ACK Task"]
  W --> TD[("TDengine")]
  QRY["gRPC Query Task"] --> TD
```

<p class="figure-caption">图 5-1 Storage 的业务链路和责任边界</p>

Kafka 消费→有界队列→解析校验→TDengine 写入/安全 ACK 的单进程任务协作，独立 gRPC 查询任务；一设备一 subtable、配置版本变化分表、同表多点宽表列、记录等级/质量/时序保留。

# 6. 进程视图

本模块一个独立容器内采用前台主进程；Common gRPC 负责管理诊断，专业任务由本模块按实际吞吐和异步 I/O 需求选择 Task/线程/事件循环。管理 gRPC 与业务 Task 隔离，不得因 Task disabled 使 Common 接口失效。状态机为 STARTING→READY/DEGRADED/DISABLED，必要时 FAILED/STOPPING；任务启用状态不是 Docker 进程创建状态。Docker 的 restart 策略不能代替业务幂等和可靠数据确认。

# 7. 开发视图

依赖按接口划分为 Bootstrap/Configuration Client、类型化 RuntimeConfig、ServiceConfigControl、Common、业务 Application、协议/数据适配器和 Metrics/Diagnose。Configuration SQLite 仅由 Configuration 持有，其他模块只接收完整 DTO。业务资源在 Application 层拥有明确生命周期，Core 不替代本模块实现业务重连、任务调度或控制安全。

# 8. 物理视图（部署视图）

统一 `deploy/compose.yaml` 中选定本模块容器和 SERVICE_ID，Docker 的业务 project 与 Configuration 的独立 project 共享 windhub bridge；工业协议 Task（如有）使用对应 macvlan。配置和管理 gRPC 使用 Docker DNS 主机名，不依赖容器固定 Bridge IP。仅挂载本模块真实业务状态/记录目录，禁止挂载旧业务配置 YAML 或 Snapshot；各模块独立容器，手动 Docker 与 CLI 启动参数相同。

# 9. 对外接口与 Contracts

正式 Storage gRPC 保留分页、质量/时间/记录等级过滤、范围查询、聚合 COUNT/MIN/MAX/AVG、导出/查询；请求需限制数据范围和容量。重放时不得读取失效的旧聚合快照。

通用 RPC 严格遵循 Contracts：Common.GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose，以及单独的 ServiceConfigControl.ReloadConfig；这两个 gRPC Service 与 Configuration 的查询/CRUD 入口相互独立，避免把资源配置维护放入业务协议。

# 10. 核心业务逻辑与数据契约

## 10.1 数据来源及引用

serv_storage、serv_storage_farm、inst_sink_ext_kafka 对应历史流、TDengine 连接和宽表参数；Storage 可以服务多个 Farm，不使用 farm_ids JSON 或 task_storage。

## 10.2 Task 和数据/控制处理

Storage 自身不是单 Farm 任务 Service：serv_storage_farm(storage_id,farm_id) 是关联表；Farm 禁用不会禁止历史查询，也不应丢弃已接收的 Kafka 消息或跳过必须确认的数据。

按设备 ID、采集时的 PointTable 和宽表字段结构摘要确定写入表模型。数据库、supertable 与 subtable 分别采用 `wh_{farm_id}`、`st_{point_table_id}_{data_level}_{fingerprint}`、`tb_{device_id}_{fingerprint}` 命名（标识符经统一规范化与长度约束）；配置结构变化按 fingerprint 生成新物理表，不依赖不存在的 `pt_table.version` 字段；按年月分区、默认保留 3 年。原始/协议/业务等级在写入时可识别，quality 保留 GOOD/BAD/UNCERTAIN/NOT_COLLECTED 与 NULL。物理数据库、Table、SuperTable/SubTable 映射明确，设备版本变化不覆盖旧列。默认多设备混合批量写入目标 2000 行或 5 秒上限，实际吞吐和参数依据性能测试冻结。

## 10.3 可靠性与业务安全

数据真实持久化成功后才 ACK，失败重试和幂等去重不能覆盖同设备同时间不同版本的有效历史。64 位整数 MIN/MAX 保留精度；AVG 在可能丢失精度的情况下拒绝或明确按业务契约处理。30 台×500 点×10 Hz 作为能力测量工况之一；单实例实际可持续容量由真实 TDengine/Kafka 联合测量确定，不引入多实例 Storage。

# 11. 运行配置与热更新

运行配置来源于当前 Configuration.GetServiceRuntimeConfig，响应包含 Service 类型、身份、完整依赖对象、当前全局 revision 和当前 Service 规范化 config_hash。Kafka Consumer 身份、TDengine 连接、宽表 Schema/持久化批次策略的无损重配置必须先保证已有队列写入和 ACK 安全；若无法安全热换则返回 RESTART_REQUIRED，保持旧有效消费者与写入状态。

当 Kafka 记录引用的 `device_config_id` 在不可变语义归档中缺失时，Storage 可以触发一次正式的 Configuration Reload：先校验运行资源没有发生需要重启的变更，再按完整当前 Device/PointTable 闭包追加归档绑定，然后仅重试**原 Kafka offset 的同一记录**。不得猜测旧 Schema、覆盖历史绑定、跳过坏记录或绕过幂等确认；若历史版本仍不可得到，维持 Partition Blocked 并保留故障证据。已阻塞的历史分区仍通过带 expected offset 的 RetryBlockedPartition 明确恢复，不静默跳过记录。

在任何 Reload 返回结果中，config_revision/config_hash 都指最后成功生效的一份内存配置；CLI 不因 Configuration 数据更新自动向模块推送配置，也不触发 Docker 重启。Configuration 恢复 SQLite 文件后本模块继续用旧生效配置，直到显式 Reload 或独立重新启动。

# 12. 故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

# 13. 指标与诊断

Kafka Lag、Consumer ACK、TDengine 成功/失败行数、点/s、宽表行/s、批大小/延迟、队列水位、重试/拒绝、查询 P95/P99 和物理磁盘容量。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。

# 14. Quality、写入 ACK 与重放恢复

## 14.1 Quality 与 NULL

<p class="table-caption">表 14-1 质量编码</p>

| 编码 | 含义 |
|---|---|
| 00 | 未采集；值必须 NULL |
| 01 | GOOD |
| 10 | BAD |
| 11 | UNCERTAIN |

测点值可 NULL；Quality 原样按上游，不从值推断；未采集与采集失败区分。Schema 规范排序后，每字节低位至高位依次四点，未用位补零。500 点为 125 字节。四点 GOOD/BAD/UNCERTAIN/未采集为 0x39。查询/导出按同一映射解码。所有等级采用同一规则，物理列仅一个 quality VARBINARY，禁止用逐点额外质量列代替。

## 14.2 写入与确认

完整设备行按 ts 覆盖，相同键相同内容重放无额外物理行；同键不同内容后到（同 Partition 较大 offset）优先。不得部分列更新；多采集 Task 或 Producer 不得同时产生同一设备时刻的分片记录。NULL 必须覆盖原非空值，目标版本未通过该验证前不得上线。不得按时间重排同一主键的写入；同批相同目标键按 offset 保留最后值，确认范围覆盖真实已安全完成的记录。跨表部分成功若无法精确归属，整组重试，且不得让后续同设备数据越过 UNKNOWN。

正常路径不执行逐点哈希、写前 SELECT 或写后全量回读。STMT2 列式绑定完整列，优先同物理 Schema 多子表一次调用；连接内有界 Statement 缓存，按实际驱动能力复用，失效后关闭并重建。不同 Schema 独立 statement，连接及 SQL 并发限额。若不支持多表复用，先验证可行性并报告性能影响，不宣称已实现。数据库写入明确成功且可靠性验证通过后才确认 Kafka offset；只提交当前有效 assignment 代际的连续前缀。写超时不代表 I/O 终结，保留执行 lease、连接、记录及冲突保护直到安全结束；重试不得与旧操作竞争。

## 14.3 故障和覆盖顺序

<p class="table-caption">表 14-2 异常裁决</p>

| 异常 | 行为 |
|---|---|
| 非法 Record、未知测点、身份冲突、Schema 超限 | 阻断受影响 Partition，告警，不提交 |
| Configuration 暂不可用 | 可信缓存可继续；未知版本暂停并退避获取 |
| DDL/数据库暂不可用 | 有界退避，缓冲背压 |
| 明确写失败 | 安全结束后重试未确认批 |
| UNKNOWN 或部分成功 | 不确认未证明的 Offset；等待 I/O 安全结束，再重放 |
| commit 失败/进程崩溃 | 由 broker 已提交位置恢复，原生覆盖；禁止越过未确认缺口 |
| 撤销分区 | fence 旧代际；旧写入安全结束或可信隔离后恢复 |

恢复时先记录 broker 已提交位置和开始时末端 offset，旧 I/O 必须安全结束或可信隔离。按 offset 有序重放至恢复边界并提交连续前缀；期间可能暂时覆盖较新未提交值，受影响场站历史查询、聚合、导出、备份返回 UNAVAILABLE，直至恢复边界确认提交。例：提交 next=10，10/11 同 ts，11 已写未提交，重放10、11最终为11，期间查询关闭。正常查询不承诺未确认数据最终状态。禁止手工回退正常消费组，历史重建另行授权并隔离目标。不宣称跨系统 exactly-once；跨进程旧 I/O 无法隔离是生产阻断，任何不能隔离跨进程旧 I/O 的情形不得报告已安全完成恢复。
