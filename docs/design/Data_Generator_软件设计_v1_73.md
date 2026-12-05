<h1 class="title">Data Generator 软件设计</h1>

<p class="subtitle">v1_73 · 20261203 · 设计冻结语义与配置闭包整改</p>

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
14. [随机与物理模型的详细计算规则](#14-随机与物理模型的详细计算规则)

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

Data Generator 提供随机、固定简化物理模型及历史 CSV 重放，通过当前 task_data_generator 定义的独立场景持续生成测量值。风机、光伏、储能、电网与 PPC 等模型的计算规则、物理约束及控制输入生效边界属于本模块；工业协议发布与外部读写由对应 Gateway Task 负责。

运行配置来自 Configuration 的 serv_data_generator、task_data_generator 和当前设备/点表关联。场景唯一身份是 task_data_generator.id，物理模型状态和 Recording 是独立业务状态，不是配置快照。业务容器仅保留当前生效内存配置，场景切换不能未经校验丢失积分状态或重写历史记录。

Common、ServiceConfigControl 与变量/输入执行结果由 Contracts 统一约定；真正的控制命令须通过 Gateway/Commander 的受控路径触发，本模块的模型执行结果与后续物理反馈可以独立查询，不以协议 ACK 代替物理执行成功。

---

# 3. 软件需求

通过 task_data_generator 表驱动风机、光伏、储能、电网与站控场景，产生可审计的物理模型数据并接收经 Commander/Gateway 授权的仿真 INPUT。

## 3.1 全容器化与配置生命周期

本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置更新由 CLI 修改 Configuration 当前 SQLite 后，显式调用本模块的 ServiceConfigControl.ReloadConfig。同 hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 RESTART_REQUIRED。Configuration 不注册 Reload，数据库恢复也不通知业务模块。单个进程同时至多运行一个 Reload。

## 3.2 通用管理契约

Common.GetServiceInfo 只返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id。Common.GetServiceStatus 返回实际 runtime_state、health、已启用 Task 的 dependencies、observed_at、**当前已生效**的 config_revision/config_hash/config_loaded_at 和最近 Reload 结果。Docker Running、配置 enabled、业务 READY 和实际控制/投递成功是不同状态。

## 3.3 模块业务功能

风资源/辐照/温度等环境源、确定性物理模型步进、固定随机种子与 CSV 回放、Gateway UpdateVariables 测量注入、请求级控制执行、Recording/回放。

# 4. 用例视图

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 通过 task_data_generator 表驱动风机、光伏、储能、电网与站控场景，产生可审计的物理模型数据并接收经 Commander/Gateway 授权的仿真 INPUT。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

## 4.1 细化设计用例与验收契约

本表定义可验证业务行为而不是按现有代码倒推测试。每项必须映射有效测试与验收条件；性能与可靠性先确定实测工况、采样方法与业务安全不变量；能力测量不强制预设时延和资源阈值，目标验收使用测量后冻结的目标，遵守总体设计第 9 章。

<p class="table-caption">表 4-1 业务用例及测试用例追溯与验收条件</p>

| UC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| DG-UC-001 | DG-TC-001-01 | 物理模型 | 风光储输入 | 给风机、光伏和储能模型施加合法、越界及零输入 | 功率与能量不能越物理边界，状态不能出现非有限数 | 独立计算物理功率、SOC 及转矩响应 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| DG-UC-002 | DG-TC-002-01 | 场景调度 | 阶跃随机 CSV | 用固定种子分别运行阶跃、随机和 CSV 场景 | 非法时间序列/变量不能无声进入物理模型 | 同 seed 输出一致，调度时标严格单调 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| DG-UC-003 | DG-TC-003-01 | G2 测量输出 | 设备和点表 | 将真实模拟点经过 G2 工业协议口读回 | 未知设备、缺失点及越界写不能伪造正确测量 | 真值和 G2 协议读回的设备/点/质量/时间一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| DG-UC-004 | DG-TC-004-01 | 控制输入 | 目标与限幅 | 下发受控有功/无功命令并读回后续物理响应 | 未授权、越界目标不得改变模型真实状态 | 目标执行结果与真值的响应方向和幅度一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| DG-UC-005 | DG-TC-005-01 | 记录与重放 | 固定种子；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 用相同种子记录、停止、重放并比对每一步；记录注入、检测、恢复起止时间及故障前中后数据 | 坏快照/重放跳步不得伪装确定性结果 | 时间戳、物理状态与结果逐步可复现；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| DG-UC-006 | DG-TC-006-01 | 故障恢复 | 断链重启；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 采样及控制期间强制断链、恢复和停止；记录注入、检测、恢复起止时间及故障前中后数据 | 不得遗留资源或出现未经授权的控制恢复 | 真实资源、模型时间步及业务状态最终一致；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| DG-UC-007 | DG-TC-007-01 | 电网/PPC 动态模型 | 电网扰动、功率边界及多机约束 | 更新频率/电压和 PPC 目标 | 越界目标不能产生不合法输出 | 功率分配、响应方向及总量守恒；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| DG-UC-008 | DG-TC-008-01 | 场景切换状态隔离 | 连续仿真积分态与配置 revision | 切换场景并读回状态 | 配置改变不得重置不相关物理积分态 | 连续性和新参数均可独立验证；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| DG-UC-009 | DG-TC-009-01 | 冷启动与 Reload | 无效 DTO、有效修订、无变化；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 启动并显式 Reload 运行态；记录注入、检测、恢复起止时间及故障前中后数据 | 不完整配置不 READY，失败不污染旧模型 | revision/hash、模型状态与 RPC 返回一致；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| DG-UC-010 | DG-TC-010-01 | 真实输出能力测量 | 30/100/300 台、多采样频率；记录总测量时间、稳态采样窗口和并发数 | 连续运行测量输出与资源；预热后计算吞吐均值、P50/P95/P99、CPU/RSS 分布及资源峰值 | 超负载时明确背压、不可伪成功 | 输出率、分位时延、CPU/RSS、丢弃与恢复曲线；用独立观测校验业务终局；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`performance` | 待真实收集和断言核验 |

TC 定义与 pytest nodeid 不等价；只有收集、环境声明和断言实证完备后才可建立正式映射。性能先实测、后由业务需求批准能力目标，不制造数值门槛。


# 5. 逻辑视图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  ENV["环境激励与场景"] --> STEP["模型积分器"]
  STEP --> OBS["测量输出及 Recording"]
  OBS --> GW["源 Gateway Task"]
  CTL["Gateway/Commander 已授权 INPUT"] --> STEP
  STEP --> FEED["下一物理步的设备反馈"]
```

<p class="figure-caption">图 5-1 Data Generator 的业务链路和责任边界</p>

风资源/辐照/温度等环境源、确定性物理模型步进、固定随机种子与 CSV 回放、Gateway UpdateVariables 测量注入、请求级控制执行、Recording/回放。

# 6. 进程视图

本模块一个独立容器内采用前台主进程；Common gRPC 负责管理诊断，专业任务由本模块按实际吞吐和异步 I/O 需求选择 Task/线程/事件循环。管理 gRPC 与业务 Task 隔离，不得因 Task disabled 使 Common 接口失效。状态机为 STARTING→READY/DEGRADED/DISABLED，必要时 FAILED/STOPPING；任务启用状态不是 Docker 进程创建状态。Docker 的 restart 策略不能代替业务幂等和可靠数据确认。

# 7. 开发视图

依赖按接口划分为 Bootstrap/Configuration Client、类型化 RuntimeConfig、ServiceConfigControl、Common、业务 Application、协议/数据适配器和 Metrics/Diagnose。Configuration SQLite 仅由 Configuration 持有，其他模块只接收完整 DTO。业务资源在 Application 层拥有明确生命周期，Core 不替代本模块实现业务重连、任务调度或控制安全。

# 8. 物理视图（部署视图）

统一 `deploy/compose.yaml` 中选定本模块容器和 SERVICE_ID，Docker 的业务 project 与 Configuration 的独立 project 共享 windhub bridge；工业协议 Task（如有）使用对应 macvlan。配置和管理 gRPC 使用 Docker DNS 主机名，不依赖容器固定 Bridge IP。仅挂载本模块真实业务状态/记录目录，禁止挂载旧业务配置 YAML 或 Snapshot；各模块独立容器，手动 Docker 与 CLI 启动参数相同。

# 9. 对外接口与 Contracts

提供场景启动/停止/状态、测量输出、受控 INPUT 更新及 GetInputExecution 等请求级执行证据接口；工业协议输出需通过 Gateway，不由测试或任意客户端直接访问 Data Generator 内部模型状态伪造闭环。

Gateway 测量注入的 gRPC 目标由 Configuration 中的 Gateway Task/Service 绑定决定。仿真部署允许经过专用内网 Docker DNS `gateway-g2:port` 进行带 Bearer 鉴权的 RPC；同进程网络环境也可使用 `127.0.0.1`、`localhost` 或 `::1` 回环。禁止任意远程地址、通配主机与无鉴权明文接口。常规容器部署不允许通过 Commander/DG 共享 Gateway G2 网络命名空间来绕开地址约束；实际可达性由真实独立容器 E2E 校验。

通用 RPC 严格遵循 Contracts：Common.GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose，以及单独的 ServiceConfigControl.ReloadConfig；这两个 gRPC Service 与 Configuration 的查询/CRUD 入口相互独立，避免把资源配置维护放入业务协议。

# 10. 核心业务逻辑与数据契约

## 10.1 数据来源及引用

serv_data_generator、task_data_generator、设备/型号/点表、模型参数与仿真输出的关联；task_data_generator.id 作为场景唯一身份，不另加 scenario_id。

## 10.2 Task 和数据/控制处理

每个 Task 继承 Data Generator Service 的 Farm；设备和模型实例必须同 Farm，enabled=false 不运行新的物理步进任务，但保留必要运行管理入口和 Recording 原有完整性。

每个场景记录模型类型、参数、确定性随机种子、运行时步长、设备标识和时间；源真值 Recording 保存生成顺序、produced_at、device_id、point_id、source_time、value 等已定义字段，不凭空增加新字段。控制 INPUT 只有在合法命令路由与模型边界允许时生效，accepted/effective_step 不是已执行证明，需按请求 ID 查询 PENDING/APPLIED/UNKNOWN 及实际物理输出。风机有功/无功、光伏、SOC、网频等物理量使用清楚的单位/符号，模型级约束错误时整个输入事务拒绝，不使模型处于半更新状态。

物理模型测点的 PointTable 仍是唯一点定义。可在 `task_data_generator.model_parameters.point_models` 中按点名声明可选的 `variable_id` 和 `derived`（gain、offset、amplitude、period_seconds、phase）；前者将现有协议点映射到真实模型变量，后者从每台独立模型的已计算输出导出确定性浮点传感通道。不允许用该投影伪造另一台独立风机，也不能绕过 PointTable、数据类型、模型绑定或实际 G2 协议链路。G2 变量名默认按 `device_point` 路由；当各 Gateway Task 具备独立变量空间时，场景的 `variable_mapping_policy=point_name` 可按原点名映射，避免大规模实例重复维护冗长的逐点字典。此配置仅在隔离容量工况使用，正式配置不得被测试过程自动修改。

## 10.3 可靠性与业务安全

随机/CSV 回放可作为确定性真实源，但必须通过完整 Gateway→Collector→Sink 链路才能构成 DCEMS/Redis/TDengine 全链测试。不能通过直接写末端数据库来冒充真实数据流。

# 11. 运行配置与热更新

运行配置来源于当前 Configuration.GetServiceRuntimeConfig，响应包含 Service 类型、身份、完整依赖对象、当前全局 revision 和当前 Service 规范化 config_hash。模型参数、积分步长、场景、设备映射变化涉及积分状态连续性，能在确定模型步边界热换才允许 APPLIED；否则 RESTART_REQUIRED 或 FAILED，不能在活动场景中无告警重置物理状态。录制数据目录属于业务状态，不得因配置更改当快照被清理。

在任何 Reload 返回结果中，config_revision/config_hash 都指最后成功生效的一份内存配置；CLI 不因 Configuration 数据更新自动向模块推送配置，也不触发 Docker 重启。Configuration 恢复 SQLite 文件后本模块继续用旧生效配置，直到显式 Reload 或独立重新启动。

# 12. 故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

# 13. 指标与诊断

每场景实际步长、计算周期与超时、生成点/秒、Gateway 注入成功/失败、模型输入受理与完成、Recording 文件状态/丢失、仿真时间与实时时钟偏差。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。

# 14. 随机与物理模型的详细计算规则

## 14.1 数据生成模型：随机生成与固定简单物理模型

本节规定随机数据与简化物理模型的计算规则。Data Generator 只提供两类生成模型，分别解决不同问题：

1. **通用随机模型（`random`）**：不预设风机、光伏、储能等设备的物理方程。设备实例引用统一点表；每个待生成点均由场景配置给出分布、参数、更新周期和约束，按点表类型生成任意合法数据。增加设备型号或数据点无需修改随机模型代码；随机结果不要求物理量之间相互自洽。
2. **固定简单物理模型（`physical`）**：为已定义的风机、光伏、储能、电网及电厂控制器提供**固定的、有限适用范围的简化方程和状态机**。模型反映部分真实物理关系，供系统级闭环联调，但不适用所有设备结构、控制算法及运行工况；不能把未配置的厂家特性或复杂电磁暂态当作已实现能力。气象扰动可以随机，但不因此新增模型类别。

历史 CSV 重放属于独立数据源，不属于上述两种生成模型。随机模型的“任意”指**任意已登记的数据点及受配置约束的合法值**，不表示可以绕过数据类型、取值域或设备/点表契约。

### 14.1.1 模型边界、设备与数据契约

| 维度 | `random` | `physical` |
|---|---|---|
| 支持设备 | 任何合法设备实例及点表 | 本节明确规定的五类设备 |
| 输出来源 | 各点独立的分布配置；可显式指定关联规则 | 外部气象 + 控制指令 + 固定设备方程 |
| 点位增减 | 修改点表与生成规则，不修改算法代码 | 必须有方程、状态、输入/输出映射才能扩展 |
| 输出真实性 | 保证数据合法，不保证电气/机械一致性 | 保证规定的简化模型内的方程与守恒约束 |
| 状态管理 | PRNG 状态、规则配置及必要的采样状态 | 气象随机状态、设备连续状态及离散状态机 |
| 运行时修改 | 已声明可修改的分布参数/控制规则 | 已声明的外部输入、指令；不能直接改写计算状态 |

仿真与真实设备均通过 Configuration 当前 dev_model、inst_device 和 pt_table 解析；场景及模型参数由 task_data_generator.scenario、task_data_generator.model_parameters 提供，不重复写入点表或运行引导 YAML。业务值定位键为 device_id + point_id。

| 模型 | 设备示例 | 设备型号 | 点表名称 |
|---|---|---|---|
| 风机 | `WTG_SIM01`～`WTG_SIM03` | `wtg_sim` | `modbus_wtg_sim` |
| 光伏 | `PV_SIM01` | `pv_sim` | `modbus_pv_sim` |
| 储能 | `BESS_SIM01` | `bess_sim` | `modbus_bess_sim` |
| 电网 | `GRID_SIM01` | `grid_sim` | `modbus_grid_sim` |
| 电厂控制 | `PPC_SIM01` | `plant_controller_sim` | `modbus_plant_controller_sim` |

**变量角色**：`input` 为模型输入（包括外部操作、气象层及内部控制指令），只有当前设备点表/模型输入定义明确允许的控制点和气象绑定输入可经授权 `UpdateVariables` 修改；`parameter` 为由 Configuration 当前 Task/模型参数配置并经显式业务 Reload 生效的模型参数；`state` 为内部连续/离散状态；`output` 为计算派生量。随机模型按逐点生成规则确定可修改对象；物理模型中 `wind_speed_mean` 是外部可控 `input`，`turbulence_intensity` 是配置 `parameter`，`wind_speed` 是 `output`。模型角色不同于 Modbus 寄存器读写属性，不允许把对外测量输出的可写性作为模型输入权限。

### 14.1.2 符号、单位与数值约定

**先定义本节所用符号，再给出方程。**下表按物理域分组；每个模型只引用本表符号，不在公式之后追加“符号释义”。带下标 `k`、`k+1` 的量依次表示离散步初和步末；带 `*` 表示目标值；下标 `0` 表示基值或初值，具体见符号定义。标量列阵仍采用本项目统一的下划线表示法。

| 域 | 符号、含义与单位 |
|---|---|
| 时间、数值 | $t$：时间(s)；$\Delta t>0$：固定仿真步长(s)；$k$：非负整数步号；$\underline u,\underline x,\underline y$：输入、状态和输出标量列阵；$\underline f,\underline g$：状态变化率和输出函数；$\mathcal P_{\mathcal X}$：合法状态域投影；$\operatorname{clip}(x,a,b)$：闭区间限幅；$\tau$：一阶响应时间常数(s)；$r$：变化速率上限，单位随变量而定 |
| 三相电气 | $P,Q,S$：设备交流有功(W)、无功(var)、视在功率(VA)；$U_{LL}$：三相线电压有效值(V)；$I$：线电流有效值(A)；$PF$：功率因数；$P>0$ 表示设备向母线注入，储能充电为负；$\eta$：效率(0～1] |
| 风场 | $\bar v$：平均风速(m/s)；$v$：瞬时风速(m/s)；$\sigma_v$：风速标准差(m/s)；$I_v$：湍流度(无量纲)；$\tau_v$：风速相关时间(s)；$z_k,\xi_k$：标准化随机状态和独立标准正态扰动；$a_v,s_v$：相关系数和对数正态形状参数(无量纲)；$\theta_{\rm wind}$：风向(rad) |
| 日照、气温与空气 | $G$：面辐照度(W/m²)；$G_{\rm clear}$：场景给定的晴空参考辐照度(W/m²)；$c_k$：遮云因子(0～1)；$h(t)$：归一化昼夜函数(0～1)；$\vartheta_a$：环境温度(°C)；$\bar\vartheta_a$：日平均或基准温度(°C)；$A_T$：日温差振幅(K)；$\varphi_T$：温度日变化相位(rad)；$\tau_T^{\rm met}$：气温扰动相关时间(s)；$\sigma_T$：气温扰动标准差(K)；$\rho$：空气密度(kg/m³) |
| 风机气动 | $R$：叶轮半径(m)；$A=\pi R^2$：扫风面积(m²)；$v_e$：有效迎风风速(m/s)；$\theta_{\rm yaw},\theta_e$：偏航角、偏航误差(rad)；$\beta_i,\beta_i^*,\bar\beta$：第 $i=1,2,3$ 支叶片桨距、目标桨距、平均桨距(rad)；$\lambda$：叶尖速比；$C_p$：风能利用系数；$P_a,T_a$：气动功率(W)、气动转矩(N·m) |
| 风机传动与变流 | $\omega_r,\omega_g$：叶轮、发电机轴角速度(rad/s)；$N$：传动比；$J_r,J_g,J_{\rm eq}$：叶轮、发电机及叶轮侧等效惯量(kg·m²)；$D_r$：黏性阻尼(N·m·s/rad)；$T_g,T_{g,*}$：发电机实际/目标电磁反转矩(N·m)；$E_r$：转动动能(J)；$\eta_g,\eta_c$：发电机、变流器效率；$P_e$：交流输出有功(W)；$P_{\rm rated},S_{\rm rated}$：额定有功(W)、视在容量(VA)；$Q_*$：无功目标(var) |
| 风机模式控制 | $\lambda_{\rm opt},C_{p,\rm opt}$：最优叶尖速比和对应风能利用系数；$K_{\rm opt}$：最优转矩系数(kg·m²)；$\omega_{r,\rm opt},\omega_{r,\rm rated},\omega_{r,\max}$：最优、额定及上限叶轮角速度(rad/s)；$T_{g,\max}$：最大电磁反转矩(N·m)；$P_*,P_{\rm demand},P_{\rm limit},P_{\rm available}$：目标、需求、限制及可用有功(W)；$\beta_*,\beta_{\min},\beta_{\rm feather}$：目标、最小及顺桨角(rad)；$K_\beta$：桨距转速比例增益(s)；$K_{\beta P}$：功率超额桨距增益(rad/W)；$P_{\rm req}$：有效目标有功(W) |
| 伺服与热 | $\tau_y,\tau_{\beta,i},\tau_g,\tau_Q$：偏航、桨距、转矩、无功时间常数(s)；$r_y,r_{\beta,i},r_P$：对应偏航速率(rad/s)、桨距速率(rad/s)、有功爬坡上限(W/s)；$\vartheta_g$：发电机温度(°C)；$C_{\rm th}$：热容(J/K)；$h_g$：散热系数(W/K)；$\varepsilon_v,\varepsilon_\omega$：速度/角速度的正数值阈值(m/s、rad/s) |
| 光伏 | $\vartheta_c,\vartheta_{\rm STC}$：电池片温度、标准测试温度(°C)；$NOCT$：额定工作电池温度(°C)；$G_{\rm STC}$：标准辐照度(W/m²)；$P_{\rm STC}$：阵列标准峰值功率(W)；$\gamma_T$：功率温度系数(1/K)；$P_{\rm mp}$：可用最大直流功率(W)；$U_{\rm dc},U_{\rm mp},U_{\rm oc}$：工作、最大功率点、开路直流电压(V)；$I_{\rm dc}$：直流电流(A)；$\phi$：简化功率利用函数；$\eta_{\rm inv}$：逆变器效率；$\tau_{\rm th},\tau_{\rm mppt}$：热、MPPT 时间常数(s) |
| 储能 | $E,E_{\rm rated},E_{\min},E_{\max}$：电池可用能量、额定及边界能量(J)；$SOC,SOH$：荷电/健康状态(0～1)；$P_{\rm ac},P_{\rm dc}$：PCS 交流侧、直流侧功率(W，放电正)；$\eta_{\rm dis},\eta_{\rm ch}$：放电、充电效率；$U_b,U_{\rm oc}$：电池端电压、开路电压(V)；$I_b$：电池电流(A，放电正)；$R_b$：内阻(Ω)；$\vartheta_b$：电池温度(°C)；$C_b,h_b$：热容(J/K)、散热系数(W/K)；$P_{\rm cooling}$：冷却功率(W)；$c_{\rm age}$：老化系数(1/(A·s)) |
| 储能目标控制 | $SOC_*$：目标荷电状态(0～1)；$K_{\rm SOC}$：SOC 比例控制系数(W)；$P_*$：目标充放电功率(W)；$P_{\rm demand}$：外部有功需求(W)；$Q_*$：PCS 无功需求(var) |
| 电网 | $n$：参与聚合设备数；$P_i,Q_i$：设备 $i$ 有功、无功；$P_\Sigma,Q_\Sigma,S_\Sigma$：三相汇总量；$U_s,U_0$：等值电源线电压、标称线电压(V)；$R_g,X_g$：每相等值阻抗实、虚部(Ω)；$f,f_0,\Delta f$：电网频率、标称频率、频差(Hz)；$ROCOF$：频率变化率(Hz/s)；$H$：等效惯量常数(s)；$S_b$：频率模型基准功率(W)；$\Delta P$：发电负荷不平衡(W)；$D_f$：频率阻尼(W/Hz) |
| 电厂控制 | $P_{i,\min},P_{i,\max}$：设备有功可行上下界(W)；$L_i,H_i$：含爬坡限制的上下界(W)；$w_i$：非负分配权重；$\alpha$：水位求解系数(W)；$P_{\rm AGC,set},P_{i,\rm AGC}$：电厂 AGC 目标、设备分配值(W)；$Q_{\rm AVC,set},Q_{\rm req}$：AVC 目标与请求无功(var)；$U_{\rm set}$：电压目标(V)；$K_U$：电压调节增益(var/V)；$d_f$：调频死区(Hz)；$K_f$：下垂增益(W/Hz)；$\Delta P_{\rm FFR},\Delta P_{i,\rm FFR}$：电厂、设备调频增量(W) |

本节中其他直接出现的配置名（如 `rated_power_w`、`wind_seed`）均是实现字段，不替代数学符号。索引 $i$ 的含义在各设备小节确定；`rad` 为无量纲角度单位，角速度仍用 rad/s。所有内部数值统一采用 SI 单位；数据点按点表声明的单位和比例系数转换。温度相减以 K 为单位等效于 °C 温差；功率积分中的时间单位为 s。

#### 通用数值算子

$$
\operatorname{clip}(x,a,b)=\min\{\max(x,a),b\},\qquad
\underline x_{k+1}=\mathcal P_{\mathcal X}\!\left(\underline x_k+\Delta t\,\underline f(\underline x_k,\underline u_k)\right),\quad
\underline y_{k+1}=\underline g(\underline x_{k+1},\underline u_k).
\tag{14-1}
$$

设目标在一步内保持不变，具有正时间常数的一阶响应按精确离散公式计算：

$$
x_{k+1}=x_*+(x_k-x_*)\exp(-\Delta t/\tau),\qquad \tau>0.
\tag{14-2}
$$

三相平衡电气输出统一从**最终实际** $P,Q,U_{LL}$ 计算：

$$
S=\sqrt{P^2+Q^2},\qquad
I=\frac{S}{\sqrt 3\,U_{LL}},\qquad
PF=\begin{cases}P/S,&S>0,\\1,&S=0.\end{cases}
\tag{14-3}
$$

当 $U_{LL}\le0$，禁止计算式 (14-3) 中的电流，输出不可用状态并触发已配置保护。状态和输出禁止出现 NaN/Infinity；对保护失效、越界、无有效能量输入等情况，不得仅靠最后一层限幅掩盖模型错误。

### 14.1.3 运行框架与通用随机模型

#### 14.1.3.1 仿真时步与数据流

每个 Generation 使用固定 $\Delta t$；所有控制输入在步边界原子生效，`effective_step` 标识首次生效步。反馈至少延迟一个仿真步，禁止在没有联合求解器的情况下构造零延迟代数环。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  A["加载场景、设备、点表与模型"] --> B["校验引用、初值、参数和随机规则"]
  B --> C["安装当前步输入快照"]
  C --> D["生成本步气象条件"]
  D --> E["PPC 读取上一已确认反馈并分配指令"]
  E --> F["风机、光伏、储能并行/确定序更新"]
  F --> G["电网聚合本步实际 P / Q"]
  G --> H["统一校验并生成同一时间戳输出批"]
  H --> I["Gateway ClaimTargets / UpdateVariables"]
  I --> J["保存状态、步号和复现信息"]
  J --> C
```

<p class="figure-caption">图 14-1 固定物理模型的确定性执行顺序</p>

仅涉及随机模型的 Generation 不必执行气象、PPC 和物理求解分支；直接按配置为目标点生成同一步样本批。不同设备之间的随机序列必须隔离，增删其他设备不应改变原设备的序列。相同场景版本、设备 ID、种子、步序和输入事件序列必须复现相同数据。

#### 14.1.3.2 通用随机规则契约

随机生成**以点表为驱动**：逐设备枚举目标点 → 读取点的数据类型、单位和范围 → 查找与该点绑定的生成规则 → 在受控 PRNG 上采样 → 验证值 → 输出。没有规则的点按配置选择 `reject` 或显式 `omit`，禁止隐式填零或猜测分布。

| 点表数据类型 | 允许规则及约束 |
|---|---|
| 浮点 | `constant`、`uniform`、`normal`；均匀分布上下界有序，正态标准差非负 |
| 有符号/无符号整数 | `constant`、`uniform_int`、`choice`；离散端点为整数，不得先取浮点再任意取整 |
| 布尔 | `constant`、`bernoulli`；成功概率在 [0,1] |
| 枚举 | `choice`；候选值必须是点表登记的合法枚举 |
| 字符串（点表允许时） | `constant`、`choice`；满足长度、编码和候选值约束 |

`normal` 的越界行为必须明确选择 `reject_sample`（本步失败）或有界重采样（最大次数配置、达到上限失败）；不允许无声明直接裁剪并继续宣称数据仍服从原分布。随机值可逐步独立，也可通过显式 `hold_steps` 维持若干步；需要变量间相关性必须在配置中引用独立的关联规则，不能默认随机输出满足有功/电流/SOC 等物理关系。

**当前结构示例（Configuration SQLite 中 `task_data_generator.scenario` 与 `model_parameters` 分别保存为 JSON）：**

```json
{
  "scenario": {
    "version": "1.0.0",
    "source": {"kind": "simulation", "interval_seconds": 1.0},
    "devices": [
      {"device_id": "turbine-01", "model_ref": "random-01",
       "points": [{"point_id": "active_power"}]}
    ],
    "gateways": [
      {"gateway_id": "gateway-task-01", "device_id": "turbine-01"}
    ]
  },
  "model_parameters": {
    "models": {
      "random-01": {
        "kind": "random",
        "seed": 42,
        "rules": {
          "active_power": {
            "distribution": "uniform",
            "min": 100000.0,
            "max": 900000.0
          }
        }
      }
    }
  }
}
```

示例中的设备、点和 Gateway Task ID 必须真实存在于当前 Configuration；其中 `scenario` 和 `model_parameters` 是两个独立字段，而不是外部业务 YAML。

以上只绑定点 ID，不要求指定风机/光伏/储能预设方程；实际规则需与对应设备点表类型匹配。种子配置和采样算法必须版本化，禁止因迭代次序不确定而破坏重放。

### 14.1.4 外部气象条件

气象是物理设备的**外部输入层**，而非风机或光伏内部状态。可设置常值，也可按固定时间规律叠加可复现的随机扰动。每个气象变量在每个时步只计算一次，供所有显式绑定到同一气象场景的设备消费；不同气象场景可使用不同种子。外部 `UpdateVariables` 只允许改变第 10 章列明的直接气象操作输入（平均风速、风向）；湍流度、参考辐照度、气温基值及其变化规律均由场景配置管理，不直接覆盖物理输出。**不生成未绑定的数据点，也不自动把风机风速当作所有光伏设备的风速。**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  A["气象场景参数 / 运行时输入"] --> W["风速：平均值 + 相关扰动"]
  A --> G["日照：昼夜规律 + 遮云"]
  A --> T["气温：日周期 + 相关扰动"]
  A --> D["风向、空气密度"]
  W --> WT["风机气动模型"]
  W -.->|"显式绑定"| PV["光伏组件热模型"]
  G --> PV
  T --> WT
  T --> PV
  T --> B["储能热模型"]
  D --> WT
```

<p class="figure-caption">图 14-2 气象条件独立生成并按设备绑定</p>

#### 14.1.4.1 风速的时间变化

风速采用相关高斯状态经对数正态变换，保证非负，且在输入恒定及状态平稳时满足规定平均值和湍流度。风向另用可配置常值或缓变输入，不对风向引入无定义的噪声。

$$
\begin{aligned}
a_v&=\exp(-\Delta t/\tau_v),\\
z_{k+1}&=a_vz_k+\sqrt{1-a_v^2}\,\xi_k,\qquad \xi_k\sim\mathcal N(0,1),\\
s_v&=\sqrt{\ln(1+I_v^2)},\\
v_{k+1}&=\begin{cases}
\bar v\exp(s_vz_{k+1}-s_v^2/2),&\bar v>0,\\
0,&\bar v=0.
\end{cases}
\end{aligned}
\tag{14-4}
$$

当 $z_0\sim\mathcal N(0,1)$，且 $\bar v,I_v,\tau_v$ 恒定时：

$$
\mathbb E[v]=\bar v,\qquad \sigma_v=I_v\bar v,\qquad
I_v=\frac{\sigma_v}{\bar v}\quad(\bar v>0).
\tag{14-5}
$$

约束：$\bar v\ge0$、$I_v\ge0$、$\tau_v>0$。`wind_speed_mean` 是外部可更新输入；`turbulence_intensity` 是场景配置参数；`wind_speed` 是只读派生输出。平均风速输入变更时保留 $z_k$，配置参数变更通过 Configuration CRUD 提交并经显式业务 Reload 或独立容器重启生效；$\bar v=0$ 时强制输出零。零平均风速时湍流度统计比值无定义，不进行式 (14-5) 的除法。切入/切出风速是**风机保护门限**，不得通过裁剪风速分布实现。种子、状态初始化和相关时间由场景配置，不默认为 IEC/Kaimal 谱。

**计算例**：配置平均风速初值 10 m/s、湍流度 0.20、相关时间 10 s、固定步长 0.05 s，则目标标准差为 2 m/s；外部将平均风速改到 12 m/s 后使用相同 $z_k$ 连续推进，而不是重新播种。湍流度不提供运行时直接控制。

#### 14.1.4.2 光照的昼夜与遮云变化

采用**固定的、非天文精密模型**：场景指定日出/日落、晴空参考辐照度和昼夜归一化曲线 $h(t)$。在日出前和日落后 $h(t)=0$；白天可采用下式简单正弦，$t_r,t_s$ 是当天日出/日落的场景时刻（s），且 $t_s>t_r$：

$$
h(t)=\begin{cases}
\sin\!\left(\pi\frac{t-t_r}{t_s-t_r}\right),&t_r<t<t_s,\\
0,&\text{其余}.
\end{cases}
\qquad
G_k=G_{\rm clear}\,h(t_k)\,c_k.
\tag{14-6}
$$

遮云因子 $c_k$ 按模式选择：`constant` 使用配置常数；`correlated` 使用独立种子的有界相关过程。例如定义 $q_k\in[0,1]$、$\zeta_k\sim\mathcal N(0,1)$、$\tau_G>0$、$\sigma_G\ge0$、$a_G=\exp(-\Delta t/\tau_G)$：

$$
q_{k+1}=\operatorname{clip}\left(
a_Gq_k+(1-a_G)\bar q+\sigma_G\sqrt{1-a_G^2}\,\zeta_k,\ 0,\ 1
\right),\qquad c_k=q_k.
\tag{14-7}
$$

其中 $\bar q$ 为场景遮云因子目标(0～1)，$q_0$ 为初始遮云状态；$a_G$ 是无量纲相关系数，$\sigma_G$ 为扰动幅度。截断后的 $q_k$ **不保证**均值严格为 $\bar q$，因此 $\bar q$ 仅为未截断过程的目标位置参数，不称作经证明的稳态均值。没有纬度、日期、太阳高度角或组件倾斜角输入时，不承诺真实天文辐照，默认也不模拟云影空间传播。

`irradiance_reference`、`cloud_factor_target` 是场景配置参数；`irradiance` 是导出的非负辐照度。夜间 $G=0$，遮云更新不能产生夜间辐照度。如需回放实测辐照度，应显式配置外部气象数据源（与日周期模式互斥），通过独立的气象输入绑定采样，不将 `irradiance` 开放为普通设备控制命令。

#### 14.1.4.3 环境气温的日变化

场景给定平均温度、日周期振幅与相位，并允许叠加独立的、零均值相关扰动：

$$
\begin{aligned}
a_T&=\exp(-\Delta t/\tau_T^{\rm met}),\\
z^T_{k+1}&=a_Tz^T_k+\sqrt{1-a_T^2}\,\xi^T_k,\qquad
\xi^T_k\sim\mathcal N(0,1),\\
\vartheta_{a,k+1}&=\bar\vartheta_a+
A_T\sin(2\pi t_{k+1}/86400+\varphi_T)+\sigma_Tz^T_{k+1}.
\end{aligned}
\tag{14-8}
$$

这里 $z^T_k,\xi^T_k$ 为无量纲温度随机状态和独立扰动，$a_T$ 为相关系数；86400 s 是固定模型中一天的长度。$\tau_T^{\rm met}>0$、$A_T\ge0$、$\sigma_T\ge0$。同样种子与步序生成同一温度过程；$A_T=\sigma_T=0$ 时温度恒定。必要时通过场景配置声明 `temperature_min_c` / `temperature_max_c`，越界采用明确的失败/饱和语义；饱和后不再声称保持原正态统计特性。

空气密度 $\rho$ 由场景配置常值或明确的大气近似计算，不暴露为日常直接控制；当前固定模型不隐含海拔、湿度或复杂天气预报。光伏、储能和风机可绑定同一 `ambient_temperature`，也可分别绑定不同场景，不得靠变量名称隐式跨设备关联。

#### 14.1.4.4 气象参数、初值与边界

| 气象子模型 | 必需参数 / 初始状态 | 可修改的控制输入 | 派生输出 |
|---|---|---|---|
| 风 | `wind_seed,wind_correlation_time_s,z_initial,turbulence_intensity` | `wind_speed_mean,wind_direction` | `wind_speed` |
| 日照 | `sunrise_s,sunset_s,irradiance_clear_w_m2,cloud_mode,cloud_factor_target`；相关模式另含 `cloud_seed,cloud_tau_s,cloud_sigma,cloud_initial` | 无（使用场景配置或气象数据源） | `irradiance` |
| 气温 | `temperature_seed,temperature_tau_s,temperature_initial`、平均温度、振幅和相位 | 无（使用场景配置或气象数据源） | `ambient_temperature` |
| 风向/空气密度 | 空气密度、风向初值、合法范围、来源绑定 | `wind_direction` | 同名气象快照 |

数值例：场景设日出 06:00、日落 18:00、晴空参考 1000 W/m²、遮云因子恒为 0.8，则中午输出 800 W/m²，夜间输出零。该示例是固定计算场景，非全球任意位置的太阳辐照预测。

### 14.1.5 风机固定物理模型

**适用边界**：采用集总气动功率系数、刚性传动链、等效电磁反转矩与简化变流器；不模拟柔性塔架、叶片气动弹性、轴系扭振、真实厂商控制器。气象输入来自第 10.5.4 节；控制指令来自本地控制或 PPC，二者由 `controller_mode` 互斥选取。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  W["气象风速 / 风向 / 密度"] --> A["气动 C_p 与 P_a"]
  Y["偏航 / 三叶片桨距"] --> A
  A --> R["刚性传动链 / 转速"]
  C["转矩或功率目标"] --> T["唯一转矩执行状态"]
  T --> R
  R --> E["发电机 / 变流器 / 损耗"]
  E --> O["P / Q / I / 热状态 / 保护"]
```

<p class="figure-caption">图 14-3 风机能量链与唯一转矩状态</p>

#### 14.1.5.1 气动功率、偏航和变桨

$$
\begin{aligned}
\theta_e&=\operatorname{wrap}_{[-\pi,\pi)}(\theta_{\rm wind}-\theta_{\rm yaw}),\\
v_e&=v\max(0,\cos\theta_e),\qquad A=\pi R^2,\\
\bar\beta&=(\beta_1+\beta_2+\beta_3)/3,\qquad
\lambda=\frac{\omega_rR}{\max(v_e,\varepsilon_v)},\\
P_a&=\frac12\rho A C_p(\lambda,\bar\beta)v_e^3,\\
T_a&=\begin{cases}P_a/\omega_r,&\omega_r>\varepsilon_\omega,\\0,&\text{零速安全退化}.\end{cases}
\end{aligned}
\tag{14-9}
$$

$C_p(\lambda,\bar\beta)$ 必须由配置明确给出解析函数系数或双线性查表规则，强制 $0\le C_p\le16/27$。若需要静止起动，必须额外配置可验证的低速起动转矩近似；否则零速不擅自自启动。风机保护在切入、切出、超速、停机时统一决定是否允许捕风和并网。

$$
\begin{aligned}
\dot\theta_{\rm yaw}&=\operatorname{clip}\!\left(
\frac{\operatorname{wrap}(\theta_{\rm yaw}^*-\theta_{\rm yaw})}{\tau_y},-r_y,r_y\right),\\
\theta_{{\rm yaw},k+1}&=\operatorname{wrap}(\theta_{{\rm yaw},k}+\Delta t\,\dot\theta_{{\rm yaw},k}),\\
\dot\beta_i&=\operatorname{clip}\left((\beta_i^*-\beta_i)/\tau_{\beta,i},
-r_{\beta,i},r_{\beta,i}\right),\\
\beta_{i,k+1}&=\operatorname{clip}(\beta_{i,k}+\Delta t\,\dot\beta_i,\beta_{\min},\beta_{\max}).
\end{aligned}
\tag{14-10}
$$

这里 $\theta_{\rm yaw}^*$ 为目标偏航角；$\beta_{\min},\beta_{\max}$ 为桨距边界(rad)，均由型号参数配置。三支叶片保存独立状态；故障/停机顺桨优先于普通桨距目标。

#### 14.1.5.2 传动链、转矩与能量守恒

$$
\begin{aligned}
J_{\rm eq}&=J_r+N^2J_g,\qquad \omega_g=N\omega_r,\\
J_{\rm eq}\dot\omega_r&=T_a-NT_g-D_r\omega_r,\\
E_r&=\tfrac12J_{\rm eq}\omega_r^2,\qquad
\dot E_r=P_a-T_g\omega_g-D_r\omega_r^2.
\end{aligned}
\tag{14-11}
$$

转矩执行状态由**唯一控制路径**更新：

$$
T_{g,k+1}=\operatorname{clip}\!\left(
T_{g,*}+(T_{g,k}-T_{g,*})e^{-\Delta t/\tau_g},0,T_{g,\max}\right),\quad
P_e=\eta_g\eta_c T_g\omega_g.
\tag{14-12}
$$

$T_{g,\max}$ 是配置上限(N·m)。三种运行模式统一计算转矩目标（§14.1.5.4）；转矩是内部执行状态，不提供直接转矩写入接口。实际 $P_e$ 必须由**本步实际** $T_g,\omega_g$ 求出，不能另外积分一套彼此矛盾的实际功率。有功爬坡、额定容量及当步实际转速限制应提前约束电磁转矩；禁止在不调整实际转矩的情况下仅裁剪输出功率。若启动/保护状态不允许发电，输出置零并执行约定的制动或顺桨；不能默默截断动能余额。

#### 14.1.5.3 无功、温度和保护

$$
\begin{aligned}
|Q_*|&\le\sqrt{\max(0,S_{\rm rated}^2-P_e^2)},\\
Q_{k+1}&=Q_*+(Q_k-Q_*)e^{-\Delta t/\tau_Q},\\
C_{\rm th}\dot\vartheta_g&=(1-\eta_g\eta_c)T_g\omega_g-h_g(\vartheta_g-\vartheta_a).
\end{aligned}
\tag{14-13}
$$

本步无功响应之后须再次检查视在容量圆；电压目标必须经无功控制器换算，直接无功控制和电压控制互斥。$Q$、电流及 PF 从同一步的实际有功和电压计算。过温、过速、风速越界、电网掉电触发按配置定义的锁存故障；故障复位不自动忽略仍存在的保护条件。初始状态至少包括叶轮速度、三个桨距、偏航、实际电磁转矩、发电机温度和运行态。

#### 14.1.5.4 最优转速、恒功率及限功率控制

风机配置额定转速、最优叶尖速比、最佳功率系数、最大转矩、功率/桨距/转矩速率上限以及切入/切出条件；**运行时只允许**控制模式、有功需求和功率上限等业务量，不直接写入转速、转矩和三叶片桨距状态。模式为 `optimal_speed`（0，最优转速）、`constant_power`（1，恒功率）和 `curtailed`（2，限功率）。三个模式互斥，模式变更保留转子角速度和执行器状态，不重置动力学。

定义最优叶尖速比 $\lambda_{\rm opt}>0$、对应气动系数 $C_{p,\rm opt}$、叶轮侧转矩系数 $K_{\rm opt}$、最优叶轮角速度 $\omega_{r,\rm opt}$：

$$
\omega_{r,\rm opt}=\frac{\lambda_{\rm opt}v_e}{R},\qquad
K_{\rm opt}=\frac{\rho A R^3 C_{p,\rm opt}}{2\lambda_{\rm opt}^3},\qquad
T_{g,\rm opt}=\frac{K_{\rm opt}\omega_r^2}{N}.
\tag{14-14}
$$

在最优转速模式，转矩目标取 $T_{g,\rm opt}$ 并受到最大转矩和当步额定有功上限约束；实际执行转矩与当步速度计算的功率必须再通过容量检查，必要时限制实际转矩而不是功率显示值。该平方律是最优转速的简化转矩跟踪策略；实际角速度仍严格由式 (14-11) 的机械动力学积分，**不允许将风速直接赋给转速**。恒功率模式将可用范围内的有功需求转换为发电机目标反转矩，限功率模式将额定能力和限功率设定共同作为上界：

$$
P_*=
\begin{cases}
P_{\rm available},&\text{最优转速模式},\\
\min(P_{\rm demand},P_{\rm available}),&\text{恒功率模式},\\
\min(P_{\rm limit},P_{\rm available}),&\text{限功率模式},
\end{cases}
\qquad
T_{g,*}=\operatorname{clip}\!\left(
\frac{P_*}{\eta_g\eta_c\max(\omega_g,\varepsilon_\omega)},0,T_{g,\max}
\right).
\tag{14-15}
$$

$P_{\rm demand}$ 为外部有功需求(W)，$P_{\rm limit}$ 为外部有功限制(W)，$P_{\rm available}$ 为按本步气象、机组状态、机械与电气约束估算的可发有功上限(W)；切入/切出或保护态为零。式 (14-15) 仅用于恒功率和限功率模式的转矩目标，最优转速模式始终使用式 (14-14) 的平方律目标。三个模式均由式 (14-12) 更新**同一个**实际转矩并由传动链得到有功。离散推进明确采用旧状态求气动及目标→更新执行状态→积分转速→得到本步实际电功率；能量余额按统一的步进算法和误差公差检验，不得混合不同时间层的量声称精确守恒。恒功率是**尽力跟踪目标**，低风速或额定约束下必须如实报告未满足功率，不可凭空补足。限功率模式通过功率需求及转速双反馈调整桨距与转矩；单纯减小发电机电磁反转矩会导致转子加速，不是完整的限功率控制。

定义配置参数 $\omega_{r,\rm rated}$（额定转速，rad/s）、$K_\beta>0$（超速桨距增益，s）、$K_{\beta P}\ge0$（功率超额桨距增益，rad/W）、$\beta_{\rm feather}$（顺桨目标，rad）和 $\omega_{r,\max}$（转速上限，rad/s）。定义 $P_{\rm req}$ 为当前模式下的有效目标有功（W），简化桨距控制为：

$$
\beta_* = \operatorname{clip}\!\left(
\beta_{\min}+K_\beta\max(0,\omega_r-\omega_{r,\rm rated})+K_{\beta P}\max(0,\eta_g\eta_c P_a-P_{\rm req}),\beta_{\min},\beta_{\rm feather}
\right),\qquad 0\le\omega_r\le\omega_{r,\max}.
\tag{14-16}
$$

无超速且气动可转换功率不超过目标时，桨距趋于最小捕风角；出现功率超额或超速时，桨距目标增大，再由式 (14-10) 的伺服限速执行。保护态直接执行配置的安全顺桨逻辑。$\beta_*$ 是统一桨距目标，不是额外开放的外部控制点。编程顺序为：读取**同一时步**气象快照→计算气动→选模式及转矩/桨距目标→更新三桨距与电磁转矩→积分叶轮速度→计算实际有功、无功、电流、可用功率和保护；防止用未来状态形成隐式代数闭环。

测试至少覆盖风速阶跃引起 $P_a$、$T_a$、$\omega_r$、$T_g$、$P_e$ 连锁变化；恒功率有风能约束；限功率稳态不超限；转速超限触发变桨；三种模式切换不出现动能凭空跃迁。

**能量一致性约束**：上限必须作用于物理执行量（电磁转矩、桨距），不是仅对最终输出执行 `clip`；全部功率、速度和动能使用同一步定义的状态与积分近似。

### 14.1.6 光伏固定物理模型

**适用边界**：组件最大可用直流功率、简化单峰 DC 功率曲线、MPPT 一阶动态及逆变器能量/容量限幅。不模拟真实单二极管曲线、局部遮挡多峰优化和电网谐波。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  G["辐照度 / 气温"] --> T["组件温度"]
  T --> M["阵列可用直流功率"]
  C["MPPT / 直流电压目标"] --> U["DC 电压状态"]
  U --> D["实际 DC P / I"]
  M --> D
  D --> V["逆变器功率与容量约束"]
  V --> O["交流 P / Q / I / 运行态"]
```

<p class="figure-caption">图 14-4 光伏直流到交流能量链</p>

$$
\begin{aligned}
\vartheta_{c,*}&=\vartheta_a+(NOCT-20^\circ{\rm C})\frac{G}{800\ {\rm W/m^2}},\\
\vartheta_{c,k+1}&=\vartheta_{c,*}+(\vartheta_{c,k}-\vartheta_{c,*})e^{-\Delta t/\tau_{\rm th}},\\
P_{\rm mp}&=\max\left(0,P_{\rm STC}\frac{G}{G_{\rm STC}}
[1+\gamma_T(\vartheta_c-\vartheta_{\rm STC})]\right).
\end{aligned}
\tag{14-17}
$$

采用以下**明确的近似功率—电压曲线**（不是实际短路 I–V 特性），并约束 $U_{\rm oc}>U_{\rm mp}>0$：

$$
\begin{aligned}
\phi(U)&=\begin{cases}
U/U_{\rm mp},&0\le U<U_{\rm mp},\\
(U_{\rm oc}-U)/(U_{\rm oc}-U_{\rm mp}),&U_{\rm mp}\le U\le U_{\rm oc},\\
0,&\text{其余},
\end{cases}\\
P_{\rm dc}&=P_{\rm mp}\phi(U_{\rm dc}),\qquad
I_{\rm dc}=\begin{cases}P_{\rm dc}/U_{\rm dc},&U_{\rm dc}>0,\\0,&U_{\rm dc}=0.\end{cases}
\end{aligned}
\tag{14-18}
$$

MPPT 开启时目标直流电压取 $U_{\rm mp}$；关闭时取配置的 `dc_voltage_setpoint`。实际电压按式 (14-2) 以 $\tau_{\rm mppt}$ 更新。$U_{\rm mp},U_{\rm oc}$ 随气象条件的变化要么由显式参数曲线规定，要么采用声明的常值近似。

$$
0\le P_{\rm ac}\le\min(\eta_{\rm inv}P_{\rm dc},P_{\rm ac,rated},P_{\rm command}),\qquad
|Q|\le\sqrt{\max(0,S_{\rm inv}^2-P_{\rm ac}^2)}.
\tag{14-19}
$$

此处 $P_{\rm ac,rated}$ 是逆变器交流额定有功(W)，$P_{\rm command}$ 是非负有功控制上限(W)，$S_{\rm inv}$ 是额定视在容量(VA)。实际输出可以一阶响应，但每一步仍以**当步**直流可用功率限额，夜间、停机和逆变器故障必须零注入。初值至少包含组件温度、直流电压、MPPT 状态、逆变器运行状态。PV 的组件冷却风速仅来自显式气象绑定，不自动复用任意风机数据。

### 14.1.7 储能固定物理模型

**适用边界**：内部化学储能、目标 SOC 或有功需求两种互斥模式、简化 OCV—内阻直流电路、PCS 双向效率和一阶热模型。不模拟单体不一致、复杂电化学扩散和真实老化寿命预测。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  C["AGC / 本地功率 / FFR"] --> L["PCS、SOC 和电流可行域"]
  L --> P["实际充放电功率"]
  P --> E["电池能量与 SOC"]
  E --> V["OCV / 内阻 / DC 电流"]
  V --> T["热状态与可选 SOH"]
  T -.->|"下一步保护"| L
  P --> O["交流 P / Q / I / BMS 状态"]
```

<p class="figure-caption">图 14-5 储能功率、能量和保护反馈</p>

$$
\begin{aligned}
SOC&=E/E_{\rm rated},\\
P_{\rm dc}&=\begin{cases}
P_{\rm ac}/\eta_{\rm dis},&P_{\rm ac}\ge0,\\
\eta_{\rm ch}P_{\rm ac},&P_{\rm ac}<0,
\end{cases}\\
E_{k+1}&=E_k-\Delta t\,U_{\rm oc}I_b,\qquad E_{\min}\le E_{k+1}\le E_{\max}.
\end{aligned}
\tag{14-20}
$$

$E$ 是电池内部等效化学储能，不是端口电能累计。端口功率为 $P_{\rm dc}=U_bI_b$，内部化学功率为 $U_{\rm oc}I_b=P_{\rm dc}+I_b^2R_b$；内阻热耗散必须计入化学能下降（充电时也减少净储能增加量）。$\eta_{\rm ch},\eta_{\rm dis}$ **仅代表 PCS 交流/直流变换效率**，电池内阻损耗不再重复计算为效率。必须**先**按端口、电流、化学能余额限缩实际功率，**再**积分式 (14-20)；不得事后钳制 SOC。电池电路采用：

$$
\begin{aligned}
U_b&=U_{\rm oc}(SOC,\vartheta_b)-R_bI_b,\qquad P_{\rm dc}=U_bI_b,\\
I_b&=\begin{cases}
\frac{2P_{\rm dc}}{U_{\rm oc}+\sqrt{U_{\rm oc}^2-4R_bP_{\rm dc}}},&R_b>0,\\
P_{\rm dc}/U_{\rm oc},&R_b=0,
\end{cases}\\
U_b&=U_{\rm oc}-R_bI_b.
\end{aligned}
\tag{14-21}
$$

`ocv_curve` 定义 $U_{\rm oc}$ 随 SOC/温度的可插值关系，须满足 $U_{\rm oc}>0$。先检查判别式非负、$U_b>0$、$|I_b|\le I_{\max}$，并验证预测能量 $E_k-\Delta t U_{\rm oc}I_b\in[E_{\min},E_{\max}]$；不满足时按固定容差缩小实际 $P_{\rm ac}$，重算端口功率、电流和 SOC 变化，直到可行或判定本步无可用功率。不得输出无效根或在积分后裁剪掩盖能量差。

$$
\begin{aligned}
C_b\dot\vartheta_b&=I_b^2R_b-h_b(\vartheta_b-\vartheta_a)-P_{\rm cooling},\\
SOH_{k+1}&=\max(SOH_{\min},SOH_k-c_{\rm age}|I_b|\Delta t)\quad(\text{启用老化时}).
\end{aligned}
\tag{14-22}
$$

$SOH_{\min}$ 是配置健康状态下界；老化禁用时 SOH 保持。PCS 先施加充/放电功率、SOC、电压、电流与温度边界，再给出双向有功，最后在同一容量圆内计算无功：

$$
-P_{\rm charge,max}(SOC)\le P_{\rm ac}\le P_{\rm discharge,max}(SOC),\qquad
|Q|\le\sqrt{\max(0,S_{\rm PCS}^2-P_{\rm ac}^2)}.
\tag{14-23}
$$

$P_{\rm charge,max},P_{\rm discharge,max}$ 是配置导出的当步可用功率(W)，$S_{\rm PCS}$ 是 PCS 额定视在容量(VA)。初始状态至少包含 SOC、SOH、温度、PCS/BMS 运行态；充放电互锁、故障锁存和复位由明确状态机定义，不能交给随机值生成器决定。

#### 储能目标 SOC 控制与 PCS 无功能力

储能运行策略在配置中选择 `power_demand`（有功需求）或 `soc_target`（目标 SOC）；两种设定可预先写入，但**只有配置中选定的策略具有执行权**，不因写入某个点而隐式切换策略。若加入 PPC 调度，须按场景配置唯一确定本地或 PPC 的有功来源，禁止双重叠加。$SOC_*$ 是目标荷电状态（0～1），$K_{\rm SOC}>0$ 是 SOC 比例调节系数（W），$P_{\rm charge,max}$、$P_{\rm discharge,max}$ 分别为实际可充/放功率上限（W）：

$$
P_*=\begin{cases}
P_{\rm demand},&\text{有功需求模式},\\
\operatorname{clip}\!\left(K_{\rm SOC}(SOC-SOC_*),
-P_{\rm charge,max},P_{\rm discharge,max}\right),&\text{目标 SOC 模式}.
\end{cases}
\tag{14-24}
$$

$P_{\rm demand}$ 是有功需求(W)。实际 $P_{\rm ac}$ 经 PCS 功率/电流、SOC 边界、爬坡及热保护约束后，进入式 (14-20) 的化学储能积分。外部设置目标 SOC **不修改当前 SOC**。如果实际 SOC 低于目标，指令为负（充电）；高于目标则为正（放电）。在目标附近配置 SOC 死区，避免来回切换。

储能是否允许独立无功补偿由型号参数 `reactive_support_enabled` 决定；具备四象限 PCS 的设备允许 $P_{\rm ac}=0$ 而 $Q\ne0$，但始终满足：

$$
P_{\rm ac}^2+Q^2\le S_{\rm PCS}^2,\qquad
Q=\begin{cases}
\operatorname{clip}\left(Q_*, -\sqrt{S_{\rm PCS}^2-P_{\rm ac}^2},\sqrt{S_{\rm PCS}^2-P_{\rm ac}^2}\right),&\text{支持无功且 PCS 并网},\\
0,&\text{不支持无功或未并网}.
\end{cases}
\tag{14-25}
$$

$Q_*$ 为外部无功需求(var)，$S_{\rm PCS}$ 为 PCS 额定视在容量(VA)。不得以此方程假定所有 PCS 均具备无功补偿能力；直流侧能量不足限制有功，不意味着可绕开交流侧电流和运行状态限制。测试须包含零有功无功补偿、容量圆约束、禁用无功、SOC 目标充放电方向和实际 SOC 随时间连续变化。

### 14.1.8 电网固定物理模型

**适用边界**：公共耦合点单母线、平衡三相、小电压偏差下的线性 R/X 近似；不求解任意多母线潮流、不计算电磁暂态。频率使用外部输入或显式启用的等效动态，两者互斥。

$$
P_\Sigma=\sum_{i=1}^{n}P_i,\qquad
Q_\Sigma=\sum_{i=1}^{n}Q_i,\qquad
S_\Sigma=\sqrt{P_\Sigma^2+Q_\Sigma^2}.
\tag{14-26}
$$

$$
U_{LL}\approx U_s+\frac{R_gP_\Sigma+X_gQ_\Sigma}{U_0},\qquad
I_\Sigma=\frac{S_\Sigma}{\sqrt3\,U_{LL}}\quad(U_{LL}>0).
\tag{14-27}
$$

$R_g,X_g$ 为每相等值电阻、电抗，$P_\Sigma,Q_\Sigma$ 为三相总功率；注入为正时采用上述电压方向约定。电压低于配置边界时进入脱网/保护，不套用小扰动近似。

外生频率模式：

$$
f_k=f_{{\rm input},k},\qquad
\Delta f_k=f_k-f_0,\qquad
ROCOF_k=\frac{f_k-f_{k-1}}{\Delta t}.
\tag{14-28}
$$

动态频率模式：

$$
\frac{2HS_b}{f_0}\frac{\mathrm df}{\mathrm dt}
=\Delta P-D_f(f-f_0).
\tag{14-29}
$$

$S_b>0$、$H>0$、$f_0>0$；$\Delta P$ 必须由外部发电—负荷失衡明确给定，不能无条件令其等于 $P_\Sigma$。电网在设备输出确定后聚合，PPC 下一步才读取电网输出；故障或断网时不得产生非有限电流值。

### 14.1.9 电厂控制（PPC）固定物理模型

**适用边界**：有限容量与爬坡率下的 AGC 有功分配、AVC 无功/电压模式、按死区和下垂的快速频率响应。不模拟完整厂商 AGC/AVC 策略和复杂调度优化。PPC 是独立模拟设备，不能替代 Commander 审计和权限控制。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  A["AGC 总有功设定"] --> D["有界加权分配"]
  U["AVC 电压或无功设定"] --> Q["容量约束无功分配"]
  F["上一时步频差"] --> R["FFR 死区与下垂"]
  D --> L["设备可用能力 / 爬坡"]
  Q --> L
  R --> L
  L --> W["风 / 光 / 储实际执行"]
  W --> B["PCC 功率、电压与频率"]
  B -.->|"下一步反馈"| D
  B -.->|"下一步反馈"| Q
  B -.->|"下一步反馈"| R
```

<p class="figure-caption">图 14-6 PPC 分配与单步延迟反馈</p>

设第 $i$ 台设备的前一步实际有功为 $P_{i,k}$、爬坡率为 $r_i$ (W/s)，则：

$$
L_i=\max(P_{i,\min},P_{i,k}-r_i\Delta t),\qquad
H_i=\min(P_{i,\max},P_{i,k}+r_i\Delta t).
\tag{14-30}
$$

$$
P_{i,\rm AGC}=\operatorname{clip}(L_i+\alpha w_i,L_i,H_i),\qquad
\sum_iP_{i,\rm AGC}=
\operatorname{clip}\!\left(P_{\rm AGC,set},\sum_iL_i,\sum_iH_i\right).
\tag{14-31}
$$

对于 $w_i>0$ 的参与设备，$\alpha$ 由固定设备排序和容差的单调水位求解；$w_i=0$ 不参与增量分配，需确保其基准值也明确。无可行解或设定超过总上/下界时记录 `unserved_power_command`，不得伪称已完成调度。

AVC 的无功目标模式和电压模式互斥：

$$
Q_{\rm req}=\begin{cases}
Q_{\rm AVC,set},&\text{无功模式},\\
\operatorname{clip}\!\left(K_U(U_{\rm set}-U_{LL}),Q_{\min},Q_{\max}\right),&\text{电压模式}.
\end{cases}
\tag{14-32}
$$

其中 $Q_{\min},Q_{\max}$ 为电厂可分配无功边界(var)，需从参与设备的真实可用容量聚合。设备容量限制为：

$$
|Q_i|\le\sqrt{\max(0,S_{i,\rm rated}^2-P_i^2)}.
\tag{14-33}
$$

频率偏差 $\Delta f=f-f_0$，FFR 原始增量为：

$$
\Delta P_{\rm FFR}=
\begin{cases}
-K_f(\Delta f-d_f),&\Delta f>d_f,\\
0,&|\Delta f|\le d_f,\\
-K_f(\Delta f+d_f),&\Delta f<-d_f.
\end{cases}
\tag{14-34}
$$

FFR 必须按当前设备正/负可用功率及储能 SOC 分配；风、光无上调裕量时不得凭空增加功率。AGC、AVC、FFR 的指令输出是**设定值**，电厂实际反馈必须由各设备实际执行值聚合得到。跟踪误差、未服务目标和恢复过程均应暴露为相应已登记的数据点。初始状态包括各控制模式、使能、上次分配值和反馈快照。
