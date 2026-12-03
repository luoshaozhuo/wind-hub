<h1 class="title">Core 软件设计</h1>

<p class="subtitle">v1_55 · 20261203 · 20261127 实现契约与验收状态校核</p>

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
3. [公共组件定位与功能边界](#3-公共组件定位与功能边界)
4. [公共用例和职责](#4-公共用例和职责)
5. [逻辑结构](#5-逻辑结构)
6. [引导、配置与摘要](#6-引导配置与摘要)
7. [Reload 及线程安全](#7-reload-及线程安全)
8. [Common Info / Status](#8-common-info-status)
9. [数据与工业协议公共能力](#9-数据与工业协议公共能力)
10. [错误处理与进程资源](#10-错误处理与进程资源)
11. [安全与可观测性](#11-安全与可观测性)

12. [细化业务设计用例与验收](#12-细化业务设计用例与验收)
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

Core 是随统一 OCI 镜像部署到各模块进程内的公共库，不独立运行 Docker 容器，也不是 Configuration 的持久配置 Repository。其职责包括类型化数据模型、协议编码/解码、gRPC 连接与错误处理、Bootstrap 参数辅助、单份生效配置状态、Common Info/Status 支撑、指标和诊断基础能力。

Configuration 是当前 SQLite 配置唯一权威，业务 Service 负责自身资源的初始化/切换及实际业务状态。Core 不持有跨模块配置版本、不调度 Docker、不使用本地业务配置 YAML。工业协议的受控指令路径、可靠消息 ACK/DLQ 和 TDengine 实际提交均属于业务模块，而非公共库。

所有外部消息与控制接口以 Contracts 设计为准；业务组件与其适配器按各自模块设计管理资源。CLI 与 Configuration 两份独立引导 YAML 归部署目录，普通业务进程只通过两个 Bootstrap 参数取得完整当前运行配置。

---

# 3. 公共组件定位与功能边界

Core 是进程内公共库，不独立运行、部署或管理 Configuration 的 SQLite。提供引导参数读取、配置查询 gRPC Client、类型化 DTO 校验、通用单份有效配置生命周期辅助、Common 信息与状态组装、日志/指标、工业协议共享基础及数据质量处理。不得承担业务 Service 的资源初始化，也不建立长期配置缓存、持久配置版本仓库或任务状态数据库。

# 4. 公共用例和职责

| 用例 | Core 负责 | 业务模块负责 |
|---|---|---|
| 冷启动 | 解析 SERVICE_ID/CONFIGURATION_ENDPOINT、调用 RuntimeConfig | 判断业务字段、创建设备连接/任务 |
| Info | 构建身份、运行实例 UUID、时间 | process_role 固定于入口、提供专业指标 |
| Status | 线程安全读取生效配置摘要、公共 RuntimeState | 汇总实际 Task 和外部依赖健康 |
| Reload | 同 Service 串行化、查询/比较 hash、结果枚举 | 资源预备、业务安全切换、旧资源清理 |
| gRPC | Channel、Deadline、取消和错误映射 | 业务 RPC 的协议和结果 |
| 可靠数据 | 数据类型/质量基本校验 | ACK/DLQ/Fencing/持久化的具体决策 |

# 5. 逻辑结构

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  ENV["Bootstrap"] --> CLIENT["Configuration gRPC Client"]
  CLIENT --> VALID["Typed RuntimeConfig Validation"]
  VALID --> ACTIVE["Active RuntimeConfig"]
  ACTIVE --> BUSINESS["业务 Runtime"]
  COMMON["Common Info / Status"] --> ACTIVE
  CTRL["ServiceConfigControl"] --> CLIENT
  CTRL --> BUSINESS
```

<p class="figure-caption">图 5-1 Core 与业务 Runtime 的边界</p>

Core 不对不同业务的 Kafka Consumer、工业设备、Modbus/ADS Listener、模型积分器进行统一动态资源管理。资源归属和失败恢复由对应模块实现。

# 6. 引导、配置与摘要

所有业务容器只接收两个必需的运行引导字段：`SERVICE_ID`、`CONFIGURATION_ENDPOINT`。process_role 从明确容器入口读取，防止调用方通过环境变量请求错误的业务 Service 类型。只有 Configuration 与 CLI 使用 `deploy/` 下独立 YAML。Configuration 的 `GetServiceRuntimeConfig` 返回完整类型化对象、当前 SQLite revision 与规范化内容 hash；Core 验证必填字段、Service 身份、响应类型与 hash 格式，模块验证 Farm/Task 和协议业务约束。

业务 Service 只保留当前生效配置及其 revision/hash/loaded_at，不持久化配置对象；Reload 临时候选对象是一次操作的局部工作状态，不作为第二份生效配置。不设置周期读取 Configuration 或消息广播。进程启动时 Configuration 不可用不 READY；业务已经运行时断连不自动失效。

# 7. Reload 及线程安全

同一 Service 的 `ServiceConfigControl.ReloadConfig` 由一把操作锁串行化：读取当前完整配置→验证→比较 hash→准备业务资源→原子切换→更新生效摘要→释放旧资源。摘要相同返回 UNCHANGED；切换成功 APPLIED；失败释放新建临时资源并保留旧摘要返回 FAILED；静态监听端口、Consumer 身份等不可安全热换则返回 RESTART_REQUIRED，旧进程不自动退出。Status 必须在一个同步视图下获取 config_hash、revision 和 loaded_at，不能看到半应用配置。

`revision` 表示数据库全局 CRUD 提交序号，`config_hash` 只包含当前 Service 运行闭包，不包含无关 Service 的修订；因此 revision 增加而 hash 未变时不得重复重建任务。Configuration 不注册业务 Reload。

# 8. Common Info / Status

`GetServiceInfo`：service_id、process_role、software_version、contract_version、started_at、runtime_instance_id；启动/Reload 前后保持进程身份一致。运行实例 UUID 是进程身份，不能误当成 `inst_device.id`。

`GetServiceStatus`：health、runtime_state STARTING/READY/DEGRADED/DISABLED/FAILED/STOPPING、实际启用 Task 所依赖的 dependencies、observed_at、当前生效的 config_revision/config_hash/config_loaded_at、last_reload_result/message。服务 enabled=false 但 Common 可达时用 DISABLED，Config 不可达时如果已存在有效资源则继续真实业务状态；Docker Running 不等于 READY。Metric/Event/Diagnose 的通用查询字段与 Contracts 对齐。

# 9. 数据与工业协议公共能力

Core 继续提供 ADS、IEC104、Modbus TCP 的类型化点表和协议编码基础，保留 BusinessPoint 原生/通用 dtype、单位与质量、时间戳、序列等通用数据结构。实际工业 Server/Client 的任务生命周期由 Gateway/Collector 等业务模块控制。协议写入成功不等于 Commander 控制执行已 APPLIED；不能从 Core 直接绕过 Commander/Fencing 发出物理控制。

# 10. 错误处理与进程资源

无效配置 INVALID_ARGUMENT/FAILED_PRECONDITION，丢失资源 NOT_FOUND，Config 短时不可用 UNAVAILABLE，超时 DEADLINE_EXCEEDED，修订冲突 ABORTED。对 gRPC 大点表查询设置合理 Deadline 和消息上限，禁止截断后仍返回成功。通过 Docker 前台进程正确处理 SIGTERM，停止采集和控制、释放网络连接、按消息模块自己的 ACK 规则完成退出。对于 Common 尚未初始化的冷启动失败由容器日志记录。

# 11. 安全与可观测性

不在日志/错误中打印令牌或敏感连接材料；管理 gRPC 只暴露在可信 bridge。Core 不恢复旧证书仓库或泛化认证中间层，业务模块仍需执行其既有协议安全/控制授权语义。通用日志包含 service_id、runtime_instance_id、请求结果、必要 Task 关联；业务消息的真实结果由模块领域日志扩充。

# 12. 细化业务设计用例与验收

本表是正式测试覆盖分母的设计来源。每项至少有一个有效、可观察的测试映射；测试分类和环境约束依照总体设计第 9 章。不得由既有测试反向定义业务需求；性能与可靠性先实测建立负载、持续时间和能力基线；不强制预置未经实测验证的资源/时延阈值，安全不变量仍强制执行。

<p class="table-caption">表 12-1 业务用例及测试用例追溯与验收条件</p>

| 设计 UC | 关联 TC | 需求行为 | 前置/输入 | 执行事件 | 拒绝/异常分支 | 可观察验收谓词 | 环境前置 | 范围/目标 | 现有 pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| CORE-UC-001 | CORE-TC-001-01 | 领域对象/单位转换 | 合法与边界量 | 使用不同单位、越界浮点和零量纲转换领域对象 | 不兼容维度、非有限数、不可表示溢出必须拒绝 | 正反向换算误差和对象不变量符合明确公式 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-002 | CORE-TC-002-01 | 工业协议编解码 | ADS/IEC104/MODBUS 报文 | 对 ADS/IEC104/Modbus 报文分别编码、解码、发送严格服务器 | 无效长度、字节序、IEC104 COT、质量必须拒绝或按协议报告 | 逐字段核对地址、原生类型、质量和字序 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-003 | CORE-TC-003-01 | 通用 RPC 与诊断 | 非法参数/超时 | 对 Common RPC 发送合法与越界请求、超时取消 | 取消/超时不得泄漏异步任务或返回伪 READY | gRPC 状态、诊断事件与真实终局一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-004 | CORE-TC-004-01 | 连接恢复 | 并发断网；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 并发制造断网、重连及服务退出，重读订阅和引用；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 旧连接失效后不得跨客户端泄露事件，资源应回收 | 连接数、task、文件句柄和后续业务恢复均可验证；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`reliability` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-005 | CORE-TC-005-01 | 架构隔离 | 跨层依赖 | 运行 import-linter 和包边界依赖检查 | 跨领域/基础设施的非法依赖必须引起门禁失败 | 依赖图仅含设计许可的跨层边 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-006 | CORE-TC-006-01 | Reload 序列化与结果枚举 | 并发配置修订、相同与旧版本；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 并发提交 Reload；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 非法、无变化或冲突返回正确枚举 | 单一生效版本、无半更新；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`reliability` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-007 | CORE-TC-007-01 | 引导参数校验 | 合法/非法 gRPC 地址与服务 ID | 解析引导参数 | 缺失、格式错误时拒绝启动 | 错误可诊断且无残留资源 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-008 | CORE-TC-008-01 | Info/Status 业务健康 | 容器 Running 但依赖故障 | 查询 Common Status | 不得返回 READY | Info 字段、诊断状态与真实依赖一致 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-009 | CORE-TC-009-01 | SIGTERM 生命周期释放 | 运行服务有连接和线程；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 发送终止信号；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 超时退出不遗留占用和未确认责任 | 线程/端口/任务全部回收；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`reliability` | 待 pytest 收集核实；未验证不得计覆盖 |
| CORE-UC-010 | CORE-TC-010-01 | 数据质量验证 | GOOD/BAD/UNCERTAIN/NOT_COLLECTED 和异常值 | 校验/传播质量 | 错误编码不转换为 GOOD | 跨 DTO 序列化保持质量含义 | 隔离运行配置；必要真实依赖在执行前声明 | `unit`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |

说明：这里定义正式设计用例与唯一 TC 身份；nodeid 一栏列为**未验证缺口**，不能把 ID 存在视为测试实现通过。每条 TC 需补独立正向/拒绝分支断言，收集成功后再绑定准确参数化 nodeid。

