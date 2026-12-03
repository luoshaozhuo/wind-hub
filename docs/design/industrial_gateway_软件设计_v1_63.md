<h1 class="title">Industrial Gateway 软件设计</h1>

<p class="subtitle">v1_63 · 20261203 · 设计冻结语义与配置闭包整改</p>

> **Configuration 数据库契约（2026-12-01）**：Configuration Service 为 SQLite 配置唯一权威；本模块启动查询，CLI 显式 Reload，运行中失联维持已生效内存配置。废弃 NATS 配置广播及 Deployment/Bundle/Candidate 配置激活链路；本段取代旧配置发布/自动对账描述。

> **Gateway 激活互斥**：Repository 选中配置后的调和，与人工 Start/Stop、控制转发及运行资源切换使用同一受控协调机制。旧 Snapshot Apply 不具备业务配置写入或激活权限。监听器、控制映射和运行快照形成可验证的版本绑定；Service 静态参数变化或部分失败保持旧活动配置并报告待重启或错误，不得提前更新 active_revision。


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

Industrial Gateway 是受控的工业协议边界，依据 task_gateway 的设备、监听地址、控制映射和启用状态提供 ADS、IEC104、Modbus TCP Server。主动协议 Client 属于 Core 通信驱动与 Collector/其他正式调用方，不将 Client 连接参数混入只有 listen_host/listen_port 的 task_gateway。Gateway2 承担设备侧源协议任务，加入 device_field 工业网；Gateway1 承担 DCEMS 工业测量输出与控制接入，加入 plant_control 场站控制网；两个 Service 都接 windhub 管理 Bridge。

Gateway 测量注入和真实工业写事件必须分离；协议 ACK、变量镜像更新、Commander 受理和模型最终执行是不同层次。受控控制路由经 Commander/Fencing 及目标 Gateway Task 转发，不能用直接模型调用绕过工业控制安全。Device Instance IP/port 和 Gateway 监听 IP/port 各有权威，不以 Docker 容器名称推导协议地址。

业务配置只从 Configuration gRPC 获取一份当前结构化值，Common/Reload 和错误语义以 Contracts 为准；协议输入/输出的原生细节和资源安全由本模块承担。

---

# 3. 软件需求

作为工业协议边界，通过 task_gateway 分别提供源侧设备协议读取、DCEMS 目标工业协议服务和受控写命令接入，隔离测量与控制。

## 3.1 全容器化与配置生命周期

本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置更新由 CLI 修改 Configuration 当前 SQLite 后，显式调用本模块的 ServiceConfigControl.ReloadConfig。同 hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 RESTART_REQUIRED。Configuration 不注册 Reload，数据库恢复也不通知业务模块。单个进程同时至多运行一个 Reload。

## 3.2 通用管理契约

Common.GetServiceInfo 只返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id。Common.GetServiceStatus 返回实际 runtime_state、health、已启用 Task 的 dependencies、observed_at、**当前已生效**的 config_revision/config_hash/config_loaded_at 和最近 Reload 结果。Docker Running、配置 enabled、业务 READY 和实际控制/投递成功是不同状态。

## 3.3 模块业务功能

ADS、IEC104、Modbus TCP 协议 Server Task 的监听、点值映射、工业变量空间、质量及时序、连接健康、受控命令进入 Commander、执行回复和模拟变量注入。

# 4. 用例视图

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 作为工业协议边界，通过 task_gateway 分别提供源侧设备协议读取、DCEMS 目标工业协议服务和受控写命令接入，隔离测量与控制。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

## 4.1 细化设计用例与验收契约

本表定义可验证业务行为而不是按现有代码倒推测试。每项必须映射有效测试与验收条件；先确定测试负载、故障模型与可复现测量方式；性能目标按实际测量、业务需求和安全余量确定，不强制在首轮测量前指定 CPU/RSS/时延阈值，遵守总体设计第 9 章。

<p class="table-caption">表 4-1 业务用例及测试用例追溯与验收条件</p>

| UC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| GW-UC-001 | GW-TC-001-01 | G1/G2 隔离 | 网络和变量映射 | 分别在 G1 plant_control 与 G2 device_field 访问工业接口 | 跨角色访问或相同变量重用不能绕过隔离 | 容器/端口/变量空间与冻结 G1/G2 角色一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-002 | GW-TC-002-01 | ADS Server | 句柄通知并发 | 使用真实 ADS 客户端执行 read、write、notification 与断连 | 错误 handle、越界长度和不允许控制写入必须拒绝 | 真实客户端逐点比对 ADS 值、时间与通知次数 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-003 | GW-TC-003-01 | IEC104 Server | GI、读和命令 | 使用 IEC104 真客户端总召、读、Select/Execute 和重连 | 错误 COT、非法 ASDU、Select 阶段不能重复真实控制 | GI 数据、质量、确认与真实执行结果一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-004 | GW-TC-004-01 | MODBUS Server | 批量读写 | 使用严格 Modbus 客户端对 FC03/04/06/16 与边界地址读写 | 非法功能码/地址必须返回正确 exception | 按寄存器和线圈逐点核验值和端序 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-005 | GW-TC-005-01 | 控制捕获转发 | 授权与故障 | 将 G1 控制请求经 Commander 转发到目标 G2 并读取 DG | 未授权命令、错设备和仅有 ACK 不得报告物理成功 | 命令状态、转发日志和 DG 物理反馈关联一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-006 | GW-TC-006-01 | 故障恢复 | 断链多客户端；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 并发真实协议客户端断连、强制重启和重连；记录注入、检测、恢复起止时间及故障前中后数据 | 不得串线、残留变量占用或旧 lease 生效 | 连接、任务、资源释放与恢复后真实读回一致；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| GW-UC-007 | GW-TC-007-01 | 模拟变量注入接口 | 合法设备/变量和值与非法身份 | 调用 gRPC 模拟变量更新 | 无效变量或未授权禁止写入 | 按设备变量读取值、质量与时间；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-008 | GW-TC-008-01 | FC15/FC16 独立转发 | 连续多线圈/多寄存器写入 | 发送 Modbus FC15/FC16 多点命令 | 单点越界不应变成错误设备写入 | 按每个目标变量核对请求与执行终局；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-009 | GW-TC-009-01 | IEC104 Select 不重复执行 | Select-before-operate、重复 Select | 发送选择/执行与重试 | Select 阶段不得真实下发两次 | 实际下发次数与命令阶段一致；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-010 | GW-TC-010-01 | UNKNOWN/REJECTED 结算 | 超时、拒绝与无法证实的执行；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 注入响应丢失与拒绝；记录注入、检测、恢复起止时间及故障前中后数据 | 不能将 ACK 或超时认作执行成功 | Command 状态和独立回读对应；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| GW-UC-011 | GW-TC-011-01 | 厂站/现场空间隔离 | G1、G2、设备身份与网络 | 访问跨角色变量与控制接口 | 不能由 G2 伪装厂站控制入口 | 角色、设备、Farm 分隔无越权；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-012 | GW-TC-012-01 | gRPC 变量批接口 | 合法/非法变量和批范围 | 调用现有 gRPC 批量读写及变量状态接口，并对并发请求进行独立核验；协议订阅只由 ADS 等工业协议接口验收 | 无效变量/越界批必须拒绝 | 逐变量状态、质量和顺序可复核；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |

TC 定义与 pytest nodeid 不等价；只有收集、环境声明和断言实证完备后才可建立正式映射。性能先实测、后由业务需求批准能力目标，不制造数值门槛。


# 5. 逻辑视图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  DG["DG 模型输出"] --> SRC["源侧 Gateway Task"]
  SRC --> COL["Collector 协议读取"]
  SK["Sink Gateway Delivery"] --> OUT["Gateway1 输出 Task"]
  OUT --> DC["DCEMS 工业采集"]
  DC -->|"工业协议写"| OUT
  OUT --> CMD["Commander 控制准入"]
```

<p class="figure-caption">图 5-1 Industrial Gateway 的业务链路和责任边界</p>

ADS、IEC104、Modbus TCP 协议 Server Task 的监听、点值映射、工业变量空间、质量及时序、连接健康、受控命令进入 Commander、执行回复和模拟变量注入。

# 6. 进程视图

本模块一个独立容器内采用前台主进程；Common gRPC 负责管理诊断，专业任务由本模块按实际吞吐和异步 I/O 需求选择 Task/线程/事件循环。管理 gRPC 与业务 Task 隔离，不得因 Task disabled 使 Common 接口失效。状态机为 STARTING→READY/DEGRADED/DISABLED，必要时 FAILED/STOPPING；任务启用状态不是 Docker 进程创建状态。Docker 的 restart 策略不能代替业务幂等和可靠数据确认。

# 7. 开发视图

依赖按接口划分为 Bootstrap/Configuration Client、类型化 RuntimeConfig、ServiceConfigControl、Common、业务 Application、协议/数据适配器和 Metrics/Diagnose。Configuration SQLite 仅由 Configuration 持有，其他模块只接收完整 DTO。业务资源在 Application 层拥有明确生命周期，Core 不替代本模块实现业务重连、任务调度或控制安全。

# 8. 物理视图（部署视图）

统一 `deploy/compose.yaml` 中选定本模块容器和 SERVICE_ID，Docker 的业务 project 与 Configuration 的独立 project 共享 windhub bridge；工业协议 Task（如有）使用对应 macvlan。配置和管理 gRPC 使用 Docker DNS 主机名，不依赖容器固定 Bridge IP。仅挂载本模块真实业务状态/记录目录，禁止挂载旧业务配置 YAML 或 Snapshot；各模块独立容器，手动 Docker 与 CLI 启动参数相同。

# 9. 对外接口与 Contracts

Gateway 提供 ReadVariables/UpdateVariables、ClaimTargets 等受控变量接口和工业执行/查询接口，按实际正式 Proto 保持角色分离；管理 Info/Status 与业务操作 gRPC 通过可信 bridge，不对外暴露通用配置 CRUD。

通用 RPC 严格遵循 Contracts：Common.GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose，以及单独的 ServiceConfigControl.ReloadConfig；这两个 gRPC Service 与 Configuration 的查询/CRUD 入口相互独立，避免把资源配置维护放入业务协议。

# 10. 核心业务逻辑与数据契约

## 10.1 数据来源及引用

serv_gateway、task_gateway、inst_device、PointTable/pt_point 协议扩展、Farm/Device Group 和配置连接地址；G2/G1 是实际 Service/Task 身份，其厂站控制侧/现场设备侧的逻辑角色是冻结约束；不得依配置名称任意交换。正式角色使用 `G1_SERVICE_ID`/`G2_SERVICE_ID`、Compose 工业网络及 Task→Service 映射联合判定；要求部署/CLI 在启动前拒绝角色交换、错误监听网段或共享 Service ID。Configuration schema 仅提供可核验外键与网络配置，不单独冗余保存角色，也不得声称仅 SQLite 就能核验现场网络。

## 10.2 Task 和数据/控制处理

每个 task_gateway.id 唯一标识一项工业协议 Server 监听任务，和 serv_gateway、inst_device 关联。Service/Task/Device 必须同 Farm。管理 gRPC 经 bridge，工业监听绑定其所属 macvlan 的真实 IP/port；不得将网桥上的 gRPC 接口误当工业设备协议服务。

测量 UpdateVariables 必须在合法目标空间中进行，不能因为写入测量空间就触发控制。控制写需要正确协议功能码/对象地址/质量/单位并经 Commander 授权；源变量空间、Sink 输出变量空间和控制映射明确隔离，防止工业输出被源 Collector 回读为新源。Modbus Server 是被动读写端，主动输出需由匹配 Client 执行；对两个 Server 互连不得模拟成主动写入。Gateway1→DCEMS 的外部角色以真实工业配置为准，且 G1 厂站控制与 G2 现场设备的角色边界不可互换，不能仅凭“G1”名字推定协议方向。

## 10.3 可靠性与业务安全

DCEMS 控制写入 ACK 不代表 Data Generator 物理执行完成，必须通过 Commander 与正式执行任务获取 APPLIED/UNKNOWN 证据。Gateway2 的源协议 Task 绑定 device_field 工业 IP，Gateway1 的 DCEMS 输出/控制 Task 绑定 plant_control 工业 IP；两者均另有管理 Bridge IP。每个 Task 只能绑定与其角色对应的工业接口，不能把管理 Bridge 的监听地址当作外部设备端点。

# 11. 运行配置与热更新

运行配置来源于当前 Configuration.GetServiceRuntimeConfig，响应包含 Service 类型、身份、完整依赖对象、当前全局 revision 和当前 Service 规范化 config_hash。切换监听 IP/port、设备点表或协议状态之前核实目标接口存在且绑定无冲突；无法同端口安全双占用或控制路由短暂混淆时返回 RESTART_REQUIRED。对现有在途控制按请求级执行和 Fencing 继续给出真实结果。

在任何 Reload 返回结果中，config_revision/config_hash 都指最后成功生效的一份内存配置；CLI 不因 Configuration 数据更新自动向模块推送配置，也不触发 Docker 重启。Configuration 恢复 SQLite 文件后本模块继续用旧生效配置，直到显式 Reload 或独立重新启动。

# 12. 故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

# 13. 指标与诊断

协议连接/断链、单设备最新样本年龄、非法地址、字序/类型异常、控制写拒绝、目标更新结果、工业请求与执行延迟、租约数量。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。

# 14. 核心技术与数据契约

## 14.1 单一字段权威

Gateway 管理的当前字段存储是协议适配器的统一数据来源；gRPC 更新不要求 Server 运行，Protocol Server 启动时装载最新内存值；Server 库自有数据区若无法共享，则必须在每个已成功字段更新后同步到库的数据存储接口。**同一个变量的完整解码值不可撕裂；不同变量没有批量事务保证。** 租约授权在逐项写入前按整批预检，预检失败不允许任何字段更新；租约本身不提供跨变量原子提交。

## 14.2 写入事件及映射语义

实际工业协议客户端的每次合法写请求都作为独立事件；同值重复写不合并。gRPC 注入不是工业协议写事件。映射仅限当前 Server 对应设备，捕获时固定映射修订版本。无映射写入完全交给协议库处理。Modbus FC15/FC16 的一次合法请求如跨越多个映射控制点，**按各点独立更新及转发**：每个被映射点捕获一个事件并尝试一次 Commander 提交，不提供这些控制点之间的原子性，也不保证 Commander 全部受理。不得将 FC15/FC16 的协议响应解释为现场多命令原子成功。IEC 104 Select 不得作为实际 Execute 控制重复下发；协议细节按第 10.2 节 Task 处理、第 14 章控制捕获及 Core 各协议接口契约共同约束；不得把 Select 当作 Execute。

## 14.3 转发与失效边界

Gateway 使用有界进程内队列向 Commander 尽力交付，不设置持久化事件日志或恢复调度器。队列拥塞、ACK 后进程崩溃、Commander 失联都可能导致已经协议 ACK 的写入没有变成真实控制。已经发出但未收到权威结果的提交为 UNKNOWN，禁止盲目重试；由 Commander 明确在执行前拒绝（`INVALID_ARGUMENT`、`PERMISSION_DENIED`、`UNAUTHENTICATED`、`FAILED_PRECONDITION`、`NOT_FOUND`、`OUT_OF_RANGE`、`UNIMPLEMENTED`）为 REJECTED。`UNAVAILABLE`、`DEADLINE_EXCEEDED`、`CANCELLED`、`INTERNAL`、`ABORTED`、`RESOURCE_EXHAUSTED` 不足以证明未执行，仍为 UNKNOWN。明确拒绝使该设备修订号缓存失效；UNKNOWN 不失效缓存，不自动重试。事件转发记录仅供本进程诊断和指标，Commander 仍是现场命令结果与审计权威。**严禁将尽力交付描述为可靠一次或恰好一次控制。**

## 14.4 数据模型与生效约束

一个 `server_id` 只能绑定一个实际 `device_id`，同一服务域一个设备不能绑定两个 Server；公共设备实例的连接 endpoint 与 Gateway Server 的 listen 分离。对协议适配器不能实现请求级事件、读写来源隔离或合法地址映射的实例，禁止声明对应的控制映射已受支持。未提供确定性行为的能力必须在 GetCapabilities 中标为不支持。
