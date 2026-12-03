<h1 class="title">Contracts 软件设计</h1>

<p class="subtitle">v1_56 · 20261203 · 宽表重构设计 · 20261127 实现状态与验收边界勘误</p>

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
2. [设计定位与协议边界](#2-设计定位与协议边界)
3. [范围、版本与共同规则](#3-范围版本与共同规则)
4. [Common Service：身份、状态和诊断](#4-common-service身份状态和诊断)
5. [独立业务配置控制 Service](#5-独立业务配置控制-service)
6. [Configuration：当前运行配置查询](#6-configuration当前运行配置查询)
7. [Collector 数据契约](#7-collector-数据契约)
8. [Sink 数据契约](#8-sink-数据契约)
9. [Storage 数据契约](#9-storage-数据契约)
10. [Commander、Gateway 和 Data Generator 控制契约](#10-commandergateway-和-data-generator-控制契约)
11. [配置、运行和工业控制状态的独立边界](#11-配置运行和工业控制状态的独立边界)
12. [兼容性、接口判据与安全](#12-兼容性接口判据与安全)

13. [细化业务设计用例与验收](#13-细化业务设计用例与验收)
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


# 2. 设计定位与协议边界

Contracts 是全系统的唯一跨进程协议定义，规范 Common 身份与状态、Configuration 当前运行配置查询/源表 CRUD/数据库文件、业务专属 Reload，以及采集、派发、存储、工业协议与控制业务消息。接口消息以明确的字段号、数据类型、错误码和状态语义为准。Contracts 不持有业务状态，不访问 SQLite，也不管理任何 Docker 容器。

Configuration 独立容器拥有当前配置权威；CLI 独立容器管理业务容器及显式 Reload；Collector、Sink、Storage、Commander、Gateway、Data Generator 只使用统一 gRPC/消息契约进行协作。每个独立业务进程只有一份当前有效内存配置。协议设计与 Configuration 数据模型、统一架构及容器部署设计保持同一数据身份与网络边界。

当前数据库表和关联以 Configuration 软件设计的第 15 章为准；接口字段以本文件为准；模块算法、可靠性、工业控制执行分别由所属业务模块设计负责。

---

# 3. 范围、版本与共同规则

Contracts 定义模块间唯一的 gRPC 与消息结构。全部 wind-hub 模块运行于容器，使用同一 OCI 构建工件；Configuration 独立启动，CLI 可以独立启动并管理其他业务容器。Configuration 是唯一持久配置源，业务 Service 只保存一份当前生效的运行配置。

所有 RPC 都必须满足：显式类型、字段含义与单位稳定，错误码可定位，超时/取消有明确语义，成功响应不隐瞒部分失败；时间统一使用 `google.protobuf.Timestamp`，持续时间使用 `google.protobuf.Duration` 或明确的毫秒字段；对象身份使用数据库中的稳定 ID，禁止用 Docker 容器 IP 代替。实际线程与运行控制通过 Common 状态观测，不以 gRPC 端口已绑定推断业务 READY。

## 3.1 角色与配置来源

| 角色 | Bootstrap | 配置权威 | Reload |
|---|---|---|---|
| Configuration | `deploy/configuration.yaml` | 当前 SQLite（结构版本 1.0.0） | 无 |
| CLI | `deploy/cli.yaml` | 自身 YAML + Configuration CRUD/查询 | 只向业务 Service 发起 |
| Collector、Sink、Storage、Commander、Gateway、Data Generator | `SERVICE_ID`、`CONFIGURATION_ENDPOINT` | `GetServiceRuntimeConfig` 一次读取的当前配置 | `ServiceConfigControl.ReloadConfig` |

`revision` 是 Configuration 当前写事务的全局修订，用于 CAS/诊断，**不是历史配置版本或模块配置是否变化的判断依据**；`config_hash` 是某一 Service 运行配置的规范化内容摘要，排除全局 revision、查询时间和无关 Service 数据，因此相同内容得相同摘要。当前 `pt_table` 以 `name` 为主键，不存在 `pt_table.version` 字段；历史数据解释以采集时设备配置/点映射的结构身份及 Storage 持久化映射为依据。SQLite Schema 版本仅用于数据库兼容校验。

# 4. Common Service：身份、状态和诊断

## 4.1 服务定义

```protobuf
service CommonService {
  rpc GetServiceInfo(Empty) returns (GetServiceInfoResponse);
  rpc GetServiceStatus(Empty) returns (GetServiceStatusResponse);
  rpc GetCapabilities(Empty) returns (GetCapabilitiesResponse);
  rpc GetMetrics(GetMetricsRequest) returns (GetMetricsResponse);
  rpc GetEvents(GetEventsRequest) returns (GetEventsResponse);
  rpc Diagnose(DiagnoseRequest) returns (DiagnoseResponse);
}
```

Common 不含配置修改、配置 Snapshot、业务 Reload 或 Docker 启停接口；所有角色均实现 Common 的适用诊断，Capabilities 必须如实反映自身业务接口能力。业务任务级指标由具体模块返回或附加其业务状态查询。

## 4.2 GetServiceInfo

沿用现行 common.proto 的 `GetServiceInfoResponse` 及字段号 1～5，只增加字段 6；每次进程冷启动生成新的 `runtime_instance_id`，同一进程 Reload 不改变。

```protobuf
message GetServiceInfoResponse {
  string service_id = 1;
  string process_role = 2;
  string software_version = 3;
  string contract_version = 4;
  google.protobuf.Timestamp started_at = 5;
  string runtime_instance_id = 6;
}
```

`service_id` 对业务模块来自 SERVICE_ID，对 Configuration 来自自身引导；`process_role` 来源于镜像入口；`software_version` 来源于镜像构建；`contract_version` 来源于编译时 Protobuf 契约。Info 不包含任务状态、配置全文、SQLite Schema 或容器网络 IP。

## 4.3 GetServiceStatus

```protobuf
enum RuntimeState {
  RUNTIME_STATE_UNSPECIFIED = 0;
  RUNTIME_STARTING = 1;
  RUNTIME_READY = 2;
  RUNTIME_DEGRADED = 3;
  RUNTIME_DISABLED = 4;
  RUNTIME_FAILED = 5;
  RUNTIME_STOPPING = 6;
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
```

原 `GetServiceStatusResponse` 的 1～3 号字段及 `DependencyHealth` 的 1～3 号字段**名称、线格式、类型均保持不变**；移除旧双修订字段时 `reserved 4, 5`，禁止复用。状态报告的 `config_revision/hash` 永远指**成功生效**的配置；禁用服务仍可保持 Common 入口，返回 RUNTIME_DISABLED。RUNTIME_READY 是业务及必需依赖真正就绪，Docker Running、grpc listening、Docker HEALTHY 均不能单独推定 READY；外部依赖只列本 Service 的**实际启用 Task** 使用者。Configuration 的 `last_reload_result` 为未执行默认值，不存在 Configuration Reload 接口。

## 4.4 指标、事件与错误

指标为模块及任务级业务数值，禁止引入第二套配置 revision 状态机；事件必须保留时间、来源、对象、结果和可定位原因，且不得输出凭据。调用约定：无配置 NOT_FOUND、无效输入 INVALID_ARGUMENT、冲突 ABORTED、不满足 Farm/类型约束 FAILED_PRECONDITION、不可用 UNAVAILABLE、超时 DEADLINE_EXCEEDED、大小超限 RESOURCE_EXHAUSTED、权限禁止 PERMISSION_DENIED。容器进程冷启动尚未完成 Common gRPC 初始化时，通过 Docker 状态与 stdout/stderr 报错，不允许伪造 ServiceStatus。

# 5. 独立业务配置控制 Service

## 5.1 ServiceConfigControl

```protobuf
service ServiceConfigControl {
  rpc ReloadConfig(ReloadConfigRequest) returns (ReloadConfigResponse);
}
message ReloadConfigRequest {
  string request_id = 1;
}
enum ReloadResult {
  RELOAD_RESULT_UNSPECIFIED = 0;
  RELOAD_APPLIED = 1;
  RELOAD_UNCHANGED = 2;
  RELOAD_FAILED = 3;
  RELOAD_RESTART_REQUIRED = 4;
}
message ReloadConfigResponse {
  ReloadResult result = 1;
  uint64 config_revision = 2;
  string config_hash = 3;
  string message = 4;
}
```

ReloadResult 枚举仅在 Common 的公共消息定义中声明一次，ServiceConfigControl 在其独立 gRPC 协议中引用该公共类型；不得由两份 Proto 重复定义同名枚举，也不允许产生 Common ↔ ConfigControl 的循环导入。

只有 Collector、Sink、Storage、Commander、Gateway、Data Generator 注册此 gRPC 服务。Configuration、CLI 均不提供。配置由 CLI 经 Configuration 更新源表后，另行显式调用目标业务 Service Reload；数据库备份、恢复不会触发 Reload，且无配置变更广播或自动周期对账。

## 5.2 Reload 原子性

同一 Service 串行化处理 Reload；重新取得当前完整配置、校验身份/设备/Farm/Task/协议关联、比较规范化 `config_hash`。同 hash 为 UNCHANGED，不以 revision 变化作为重建资源依据。可安全热切换时准备新资源并一次性切换，随后释放旧资源，返回 APPLIED；任何校验或资源准备失败保持旧资源与旧生效摘要，返回 FAILED；不可热切换的端口、进程级消费者身份等返回 RESTART_REQUIRED，绝不自动重启容器。返回的 `config_revision/hash` 始终是最后生效值（RESTART_REQUIRED 时仍为旧值）。Reload 期间尚未生效的配置不能被 Status 观测为生效。

# 6. Configuration：当前运行配置查询

## 6.1 ConfigurationService

```protobuf
service ConfigurationService {
  rpc GetServiceRuntimeConfig(GetServiceRuntimeConfigRequest) returns (ServiceRuntimeConfigResponse);
  rpc GetResource(GetResourceRequest) returns (ResourceResponse);
  rpc ListResources(ListResourcesRequest) returns (ListResourcesResponse);
  rpc GetSourceResource(GetSourceResourceRequest) returns (SourceResourceResponse);
  rpc ListSourceResources(ListSourceResourcesRequest) returns (ListSourceResourcesResponse);
  rpc UpdateResources(UpdateResourcesRequest) returns (UpdateResourcesResponse);
  rpc GetDatabaseInfo(Empty) returns (DatabaseInfo);
  rpc CheckDatabase(Empty) returns (DatabaseCheckResult);
  rpc ExportDatabase(Empty) returns (stream DatabaseChunk);
  rpc RestoreDatabase(stream DatabaseChunk) returns (DatabaseRestoreResult);
}
```

`GetServiceRuntimeConfig` 是唯一业务冷启动/Reload 配置入口。Configuration 的 Source/View 查询、UpdateResources、ExportDatabase、RestoreDatabase 只接受 `WIND_HUB_CONFIGURATION_ADMIN_TOKEN` 对应的管理员 Bearer 令牌；未授权返回 UNAUTHENTICATED。业务 GetServiceRuntimeConfig 和健康查询无需管理员令牌。Configuration 使用同一 SQLite 只读事务查出与目标 Service 完整关联的 Service、Farm、Task、设备/点表、Broker/Sink 目标、Storage Farm 关联和必要协议扩展，返回固定的一次一致快照。不同业务类型有各自显式结构，不允许以任意 SQL 或未经类型限定的 JSON 文本替代。

## 6.2 运行配置 DTO

```protobuf
enum ServiceType {
  SERVICE_TYPE_UNSPECIFIED = 0;
  SERVICE_COLLECTOR = 1;
  SERVICE_SINK = 2;
  SERVICE_STORAGE = 3;
  SERVICE_COMMANDER = 4;
  SERVICE_GATEWAY = 5;
  SERVICE_DATA_GENERATOR = 6;
}
message GetServiceRuntimeConfigRequest {
  ServiceType service_type = 1;
  string service_id = 2;
}
message ServiceRuntimeConfigResponse {
  uint64 revision = 1;
  string config_hash = 2;
  ServiceType service_type = 3;
  string service_id = 4;
  oneof config {
    CollectorRuntimeConfig collector = 10;
    SinkRuntimeConfig sink = 11;
    StorageRuntimeConfig storage = 12;
    CommanderRuntimeConfig commander = 13;
    GatewayRuntimeConfig gateway = 14;
    DataGeneratorRuntimeConfig data_generator = 15;
  }
}
```

上述六种 RuntimeConfig 消息是**类型名契约**，各自拥有 Service 基础字段、Farm（Storage 为 repeated FarmBinding）、Task 列表、关联设备/点表、必要协议资源；具体字段必须由所在业务模块设计按 `serv_*`、`task_*`、`inst_*`、`pt_*` 的结构明确提供。不得同时返回互相不一致的多份完整配置。只在与该 Service 有关的字段变化时 `config_hash` 才变化；全局 revision 更新不影响无关 Service 的配置摘要。

## 6.3 View 查询与规范化资源写入

`GetResource/ListResources` 必须通过 `ViewType` 枚举与受控过滤、稳定排序、分页访问当前业务 View；一个 Service 主视图一 Service 一行。`UpdateResources` 使用明确 ResourceType 和 CREATE/UPDATE/DELETE/SET_ENABLED 类型化操作，支持 `expected_revision` CAS、`request_id` 幂等；一个请求内的变更要么全事务提交并返回新 revision，要么完全回滚。不允许任意 SQL、任意数据库表名或直接写 View；禁止通过通用 CRUD 覆盖 Configuration 自身 YAML 引导。引用必须满足同 Farm、类型/协议、目标 Sink/Task 和 PointTable 的约束。

## 6.4 数据库信息、完整性与文件传输

`DatabaseInfo` 包含当前 `schema_version=1.0.0`、配置 revision、DB 可用性与必要检查信息；`CheckDatabase` 显式检查 SQLite integrity_check、foreign_key_check、必需结构和版本唯一性。ExportDatabase 使用 SQLite Backup API 生成一致性数据库文件，响应有界分片与大小、SHA-256；RestoreDatabase 传完整文件及校验信息，验证通过后隔离替换 SQLite、重新打开连接，失败保证原库可继续使用。文件内容经流式传输，不返回仅在 Configuration 容器内有效的绝对路径。恢复不触发任何其他 Service Reload，也不重新引入多版本 Configuration Repository。

## 6.5 当前配置和 CRUD 的完整消息结构

运行配置主结构已由 ServiceRuntimeConfigResponse 的六个 oneof 分支区分。公共子结构、Task/Device/PointTable/Target 和数据库文件传输字段如下；各项均以实际 SQLite 字段和业务类型为准。

```protobuf
enum ResourceType {
  RESOURCE_TYPE_UNSPECIFIED = 0;
  RESOURCE_INST_BROKER = 1;
  RESOURCE_INST_DEV_EXT_ADS = 2;
  RESOURCE_INST_DEV_EXT_IEC104 = 3;
  RESOURCE_INST_DEV_EXT_MODBUS = 4;
  RESOURCE_INST_DEVICE = 5;
  RESOURCE_INST_SINK = 6;
  RESOURCE_INST_SINK_EXT_GATEWAY = 7;
  RESOURCE_INST_SINK_EXT_KAFKA = 8;
  RESOURCE_INST_SINK_EXT_MODBUS = 9;
  RESOURCE_INST_SINK_EXT_REDIS = 10;
  RESOURCE_META_CONFIG_REVISION = 11;
  RESOURCE_META_DATATYPE = 12;
  RESOURCE_META_DB_VERSION = 13;
  RESOURCE_META_IEC104_COT = 14;
  RESOURCE_META_IEC104_TYPE = 15;
  RESOURCE_META_PROTOCOL = 16;
  RESOURCE_META_PROTOCOL_DATATYPE = 17;
  RESOURCE_META_QUANTITY = 18;
  RESOURCE_META_UNIT = 19;
  RESOURCE_DEV_FARM = 20;
  RESOURCE_DEV_GROUP = 21;
  RESOURCE_DEV_MODEL = 22;
  RESOURCE_PT_BUSINESS_POINT = 23;
  RESOURCE_PT_GROUP = 24;
  RESOURCE_PT_MEMBER = 25;
  RESOURCE_PT_POINT = 26;
  RESOURCE_PT_POINT_EXT_ADS = 27;
  RESOURCE_PT_POINT_EXT_IEC104 = 28;
  RESOURCE_PT_POINT_EXT_MODBUS = 29;
  RESOURCE_PT_POINT_GROUP = 30;
  RESOURCE_PT_SET = 31;
  RESOURCE_PT_TABLE = 32;
  RESOURCE_SERV_COLLECTOR = 33;
  RESOURCE_SERV_COMMANDER = 34;
  RESOURCE_SERV_CONFIGURATION = 35;
  RESOURCE_SERV_DATA_GENERATOR = 36;
  RESOURCE_SERV_GATEWAY = 37;
  RESOURCE_SERV_SINK = 38;
  RESOURCE_SERV_STORAGE = 39;
  RESOURCE_SERV_STORAGE_FARM = 40;
  RESOURCE_TASK_COLLECTOR = 41;
  RESOURCE_TASK_COMMANDER = 42;
  RESOURCE_TASK_DATA_GENERATOR = 43;
  RESOURCE_TASK_DELIVERY = 44;
  RESOURCE_TASK_GATEWAY = 45;
}

message ScalarField {
  string column = 1;
  windhub.common.v1.ScalarValue value = 2;
}
message ResourceKey {
  ResourceType type = 1;
  repeated ScalarField key_fields = 2;
}
message ResourceRecord {
  ResourceType type = 1;
  repeated ScalarField fields = 2;
}
message GetSourceResourceRequest { ResourceKey key = 1; }
message SourceResourceResponse { ResourceRecord resource = 1; uint64 revision = 2; }
message ListSourceResourcesRequest {
  ResourceType type = 1;
  repeated FieldPredicate filters = 2;
  uint32 page_size = 3;
  string page_token = 4;
}
message ListSourceResourcesResponse {
  repeated ResourceRecord resources = 1;
  string next_page_token = 2;
  uint64 revision = 3;
}
enum ViewType {
  VIEW_TYPE_UNSPECIFIED = 0;
  VIEW_DEV_FARM = 1;
  VIEW_INST_DEVICE = 2;
  VIEW_INST_SINK = 3;
  VIEW_PT_TABLE = 4;
  VIEW_SERV_COLLECTOR = 5;
  VIEW_SERV_COMMANDER = 6;
  VIEW_SERV_CONFIGURATION = 7;
  VIEW_SERV_DATA_GENERATOR = 8;
  VIEW_SERV_GATEWAY = 9;
  VIEW_SERV_SINK = 10;
  VIEW_SERV_STORAGE_FARM = 11;
  VIEW_SERV_STORAGE = 12;
  VIEW_TASK_COLLECTOR = 13;
  VIEW_TASK_COMMANDER = 14;
  VIEW_TASK_DATA_GENERATOR = 15;
  VIEW_TASK_DELIVERY = 16;
  VIEW_TASK_GATEWAY = 17;
}
message ViewKey {
  ViewType view = 1;
  repeated ScalarField key_fields = 2;
}
message ViewRecord {
  ViewType view = 1;
  repeated ScalarField fields = 2;
}
message GetResourceRequest { ViewKey key = 1; }
message ResourceResponse { ViewRecord resource = 1; uint64 revision = 2; }
message FieldPredicate { string field_name = 1; windhub.common.v1.ScalarValue equal_to = 2; }
message ListResourcesRequest {
  ViewType view = 1;
  repeated FieldPredicate filters = 2;
  uint32 page_size = 3;
  string page_token = 4;
}
message ListResourcesResponse {
  repeated ViewRecord resources = 1;
  string next_page_token = 2;
  uint64 revision = 3;
}
enum MutationAction {
  MUTATION_ACTION_UNSPECIFIED = 0;
  MUTATION_CREATE = 1;
  MUTATION_UPDATE = 2;
  MUTATION_DELETE = 3;
  MUTATION_SET_ENABLED = 4;
}
message ResourceMutation {
  MutationAction action = 1;
  ResourceKey key = 2;
  ResourceRecord record = 3;
}
message UpdateResourcesRequest {
  string request_id = 1;
  uint64 expected_revision = 2;
  repeated ResourceMutation mutations = 3;
}
message MutationResult { ResourceKey key = 1; string result = 2; }
message UpdateResourcesResponse {
  uint64 revision = 1;
  repeated MutationResult results = 2;
}

message RuntimeFarm { string farm_id = 1; bool enabled = 2; }
message RuntimeServiceBase {
  string service_id = 1;
  string hostname = 2;
  string bind_host = 3;
  uint32 port = 4;
  bool enabled = 5;
  string farm_id = 6;
}
message RuntimeDevice {
  string device_id = 1;
  string farm_id = 2;
  string group = 3;
  string model_id = 4;
  string protocol = 5;
  string ip = 6;
  uint32 port = 7;
  bool enabled = 8;
}
message RuntimePoint {
  string point_name = 1;
  string point_set_id = 2;
  string business_point_name = 3;
  string protocol = 4;
  string raw_dtype = 5;
  string dtype = 6;
  string raw_unit = 7;
  string business_unit = 8;
  double scale = 9;
  double offset = 10;
  repeated string point_groups = 11;
  repeated ScalarField protocol_address_fields = 12;
}
message RuntimePointTable {
  string table_name = 1;
  string protocol = 2;
  repeated RuntimePoint points = 3;
}
message RuntimeBroker {
  string id = 1;
  string hostname = 2;
  uint32 port = 3;
  bool enabled = 4;
}
message RuntimeSinkTarget {
  string id = 1;
  string target_type = 2;
  string hostname = 3;
  string ip = 4;
  uint32 port = 5;
  bool enabled = 6;
  repeated ScalarField target_parameters = 7;
}
message RuntimeCollectorTask {
  string id = 1;
  string collector_id = 2;
  string device_group = 3;
  string point_group = 4;
  uint32 interval_ms = 5;
  bool enabled = 6;
  bool effective_enabled = 7;
}
message RuntimeDeliveryTask {
  string id = 1;
  string sink_service_id = 2;
  string collector_id = 3;
  string sink_id = 4;
  string device_group = 5;
  string point_group = 6;
  string data_level = 7;
  string delivery_mode = 8;
  bool enabled = 9;
  bool effective_enabled = 10;
  repeated ScalarField delivery_parameters = 11;
}
message RuntimeGatewayTask {
  string id = 1;
  string gateway_id = 2;
  string device_id = 3;
  string listen_host = 4;
  uint32 listen_port = 5;
  bool enabled = 6;
  bool effective_enabled = 7;
  repeated ScalarField control_parameters = 8;
}
message RuntimeCommanderTask {
  string id = 1;
  string commander_id = 2;
  string device_id = 3;
  string gateway_task_id = 4;
  bool enabled = 5;
  bool effective_enabled = 6;
}
message RuntimeGeneratorTask {
  string id = 1;
  string generator_id = 2;
  string scenario_json = 3;
  string model_parameters_json = 4;
  bool enabled = 5;
  bool effective_enabled = 6;
}
message CollectorRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  RuntimeBroker broker = 4;
  repeated RuntimeCollectorTask tasks = 5;
  repeated RuntimeDevice devices = 6;
  repeated RuntimePointTable point_tables = 7;
}
message SinkRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  RuntimeBroker broker = 4;
  repeated RuntimeDeliveryTask deliveries = 5;
  repeated RuntimeSinkTarget targets = 6;
  repeated RuntimePointTable point_tables = 7;
}
message StorageRuntimeConfig {
  RuntimeServiceBase service = 1;
  repeated RuntimeFarm farms = 2;
  ResourceRecord service_parameters = 3;
  RuntimeSinkTarget kafka = 4;
}
message CommanderRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeCommanderTask tasks = 4;
  repeated RuntimeGatewayTask gateway_tasks = 5;
  repeated RuntimeDevice devices = 6;
  repeated RuntimePointTable point_tables = 7;
}
message GatewayRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeGatewayTask tasks = 4;
  repeated RuntimeDevice devices = 5;
  repeated RuntimePointTable point_tables = 6;
}
message DataGeneratorRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeGeneratorTask tasks = 4;
  repeated RuntimeDevice devices = 5;
  repeated RuntimePointTable point_tables = 6;
}

message DatabaseInfo {
  string schema_version = 1;
  uint64 config_revision = 2;
  uint64 database_size_bytes = 3;
  bool ready = 4;
}
message DatabaseCheckResult {
  bool integrity_ok = 1;
  bool foreign_keys_ok = 2;
  bool schema_complete = 3;
  string schema_version = 4;
  repeated string errors = 5;
}
message DatabaseFileHeader {
  uint64 total_size_bytes = 1;
  string sha256_hex = 2;
  string schema_version = 3;
}
message DatabaseChunk {
  oneof content {
    DatabaseFileHeader header = 1;
    bytes data = 2;
  }
}
message DatabaseRestoreResult {
  bool restored = 1;
  string schema_version = 2;
  string message = 3;
}
```

ResourceType 明确枚举当前 45 张规范化源表，只用于受控 CRUD；ViewType 单独枚举现有 17 个只读 View，用于 GetResource/ListResources；GetSourceResource/ListSourceResources 是 UR-03 的类型化源表只读入口，面向受控配置管理，不向业务模块提供裸 SQL。二者不能混用，不允许通过字符串拼接 SQL 访问其它表；ResourceKey.key_fields 的组成必须匹配该表物理主键，例如 dev_group 的 (farm_id, group)、pt_point 的 (name, set_id)、serv_storage_farm 的 (storage_id, farm_id)。ScalarField 的列名只能来自对应资源的允许字段集合、ScalarValue 必须与 SQLite 声明类型相容；Create/Update/Delete/SetEnabled 的可写字段和引用关系由 Configuration 原子验证。meta_db_version、meta_config_revision、serv_configuration 和受保护元数据不向普通 CLI CRUD 暴露写权限。

ViewRecord 只承载指定只读 View 的投影字段，无法用于写入；ResourceRecord 用于精确表示某一张规范化源表的受控写入字段；业务模块必须使用上述六种独立 RuntimeConfig 类型，而不是以 ResourceRecord 列表作为唯一运行配置。各分支中的 service_parameters 与对应 serv_* 行一一对应，包含该表全部必要参数（例如 Storage 的 Kafka/TDengine/批量写入参数和 Sink 的背压/重试/DLQ 参数）；实际字段名称、值类型、可空性和 CHECK/FK 以 Configuration 数据模型第 15 章的物理 DDL 为约束。同一字段在业务 RuntimeConfig 与 service_parameters 同时出现时，值必须相同。

RuntimePointTable 以 table_name 标识当前点表，不包含不存在的 pt_table.version。采样时的配置结构身份和 Storage 持久化映射应由消息线格式或 Storage 元数据显式记录，不能从数据库 Schema 版本 1.0.0 反推出历史点表。RuntimeGeneratorTask 的两个 JSON 字段仅表示 pt/task 表中已经结构验证的场景与模型对象；整个 RuntimeConfig 不能退化为一段任意 JSON。

## 6.6 数据库文件和分页的传输不变量

ExportDatabase 的首个 DatabaseChunk 必须是 header，后续为连续 data 分片；header 中声明的 total_size_bytes、SHA-256 与实际输出字节一致。RestoreDatabase 采用同样的首 header 和数据顺序，要求总大小与哈希匹配、结构版本唯一 1.0.0、SQLite integrity/FK/Schema 全部合格，才能安全替换当前数据库。任何中断都不能返回 restored=true。数据库恢复**不**向业务模块发起 Reload。列表分页以稳定键排序，page_token 绑定 ViewType 和过滤条件，重复/无效 Token 必须拒绝，超限拒绝而不是返回部分伪成功。

# 7. Collector 数据契约

Collector 从当前配置解析设备、PointTable、采样周期和 NATS Broker。Realtime 通过 NATS Core，Reliable 通过 JetStream，样本身份、源时间、质量与设备点标识在协议与业务等级转换间保持可追踪。Collector 的独立采集/RPC 接口不承担配置发布职责；新 Task 生效由业务 Reload 控制，禁用 Farm 不应追溯删除已确认消息。RAW/PROTOCOL/BUSINESS 含义由正式样本结构和 Storage 契约一致表达。

# 8. Sink 数据契约

Sink 的 `task_delivery` 来源于配置数据库，与 Collector 源、Sink Service、`inst_sink` 目标绑定。Realtime 输出 Redis 和 Gateway1 工业协议目标，Reliable 输出 Kafka，实际启用模式由 Task/TargetType 决定。ACK/DLQ、重投、背压、去重、过期及错误分类沿实际业务传输协议执行；Kafka ACK 只说明 Broker 受理，不等于 TDengine 持久化。禁止把 Modbus TCP Server 当成可以主动写入另一台 Modbus Server 的 Client。

# 9. Storage 数据契约

Storage 由 `serv_storage_farm` 关联多个 Farm，不增加 `task_storage`。从 Kafka 消费并写 TDengine 宽表；使用明确的 RecordKind/Quality/采集时点映射结构身份、设备身份及写入时间；可靠 ACK 只能在对应持久化和错误处理结果确定后进行。保持外部正式查询/聚合/导出、分页、质量过滤及数值精度约束。数据库 Schema 版本 `1.0.0` 与 Storage 的历史设备映射身份无关。

# 10. Commander、Gateway 和 Data Generator 控制契约

`task_commander.gateway_task_id` 外键关联 `task_gateway.id`，必须与 Commander 和受控设备属于同一 Farm。Commander 负责命令合法性、Fencing/租约、审计、幂等、队列状态和最终裁决；Gateway 负责配置的协议 Server 监听、工业变量空间与受控执行通道；工业协议 Client 调用由 Core 驱动和业务模块负责；Data Generator 负责模型 INPUT 实际应用、物理步进和反馈。协议受理 `accepted` 或 `effective_step` 不构成 APPLIED 证据，请求级执行状态与实际模型反馈必须可独立查询。Gateway1 到 DCEMS 的协议映射和控制回路需按实际 Task/工业网络确认；不能用测试客户端伪装真实 DCEMS Server。Data Generator 场景标识为 `task_data_generator.id`，无需第二套场景配置身份。

# 11. 配置、运行和工业控制状态的独立边界

配置在 Configuration 提交成功，只表示期望数据持久化；业务 Reload 成功才是生效；Docker 容器 Running 只表示进程存在；Common READY 表示业务依赖实际就绪；Command APPLIED 表示真实执行完成。各字段必须在 UI/CLI、RPC 与日志中分别表达，不允许用统一“success”折叠这五个不同事实。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant CLI
  participant C as Configuration
  participant S as Business Service
  participant D as Docker
  CLI->>C: UpdateResources (expected_revision)
  C-->>CLI: transaction committed, revision
  CLI->>S: ServiceConfigControl.ReloadConfig
  S->>C: GetServiceRuntimeConfig
  C-->>S: current hash + typed runtime
  S-->>CLI: APPLIED / UNCHANGED / FAILED / RESTART_REQUIRED
  CLI->>S: Common.GetServiceStatus
  S-->>CLI: actual health + applied hash
  D-->>CLI: separate container state
```

<p class="figure-caption">图 11-1 配置提交、生效结果与进程状态的独立观察</p>

# 12. 兼容性、接口判据与安全

更新 Protobuf 应确保正式字段号、枚举值和对外 RPC 唯一，禁止复用已删除的字段号 4、5；所有现存业务调用按同一结构识别错误，不能保留同名不同语义的配置接口。服务间不使用 mTLS 的旧配置版本机制，网络安全依赖于容器网络隔离和业务控制的安全校验；如果现场要求额外身份认证，须有明确独立安全设计，不能在本契约中假设既有口令/证书仍然有效。

契约验证覆盖：一次查询的一致性、同 hash UNCHANGED、失败保留原有效配置、不可热换 RESTART_REQUIRED、Info 身份稳定、Status 实际就绪、跨 Farm 拒绝、数据等级和质量对齐、Sink 可靠 ACK、Storage 真实持久化、Commander 控制请求级最终结果、数据库恢复不 Reload。

# 13. 细化业务设计用例与验收

本表是正式测试覆盖分母的设计来源。每项至少有一个有效、可观察的测试映射；测试分类和环境约束依照总体设计第 9 章。不得由既有测试反向定义业务需求；性能与可靠性先实测建立负载、持续时间和能力基线；不强制预置未经实测验证的资源/时延阈值，安全不变量仍强制执行。

<p class="table-caption">表 13-1 业务用例及测试用例追溯与验收条件</p>

| 设计 UC | 关联 TC | 需求行为 | 前置/输入 | 执行事件 | 拒绝/异常分支 | 可观察验收谓词 | 环境前置 | 范围/目标 | 现有 pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| CTR-UC-001 | CTR-TC-001-01 | Proto/生成物一致性 | 冻结源与生成文件 | 重生成 Protobuf Python 文件，与冻结 Proto 按字段号/服务名逐项比对 | 任何字段号复用、生成物漂移或接口缺失都必须 FAIL | 生成源码与正式 Proto 的字段号、枚举、RPC 完全一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-002 | CTR-TC-002-01 | DTO 序列化 | 边界/非法输入 | 编码再解码边界标量、时间戳、质量枚举和无效 oneof | 未知类型、溢出、缺失必填身份拒绝，不隐式更改精度 | 原始值与解码值在契约允许范围内完全等价 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-003 | CTR-TC-003-01 | Common 查询 | 运行态/故障态 | 在 READY、DEGRADED、STOPPED 运行状态查询 Common | 服务依赖失联不能仍报告 READY | RPC 返回状态与依赖真实观测一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-004 | CTR-TC-004-01 | 配置获取 | 引用及类型 | 在同一配置 revision 下发 GetServiceRuntimeConfig 并并发改写源表 | 不得返回跨事务混合的 Service/Task/PointTable | 关联引用闭合且 config_hash 可稳定重算 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-005 | CTR-TC-005-01 | 命令结果 | ACK/执行结果 | 提交控制并分别获取 ACK、执行终局和独立物理回读 | 仅有 ACK 不得显示物理成功，超时不能被当成功 | 请求、命令、执行、物理反馈状态区分明确 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-006 | CTR-TC-006-01 | Reload 契约 | 服务配置修订与四类结果 | 发起 ReloadConfig 并检查 revision/hash 与状态 | 拒绝不存在服务与非法 revision，不产生部分生效 | 响应结果、持久配置和运行态一致 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-007 | CTR-TC-007-01 | UpdateResources CAS 与幂等 | 同资源版本、重复 request_id、过期 expected_revision | 提交更新和重复提交 | 过期修改必须冲突拒绝，重复同请求无重复写 | revision 只按有效写入推进 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-008 | CTR-TC-008-01 | 数据库备份/恢复流契约 | header、SHA-256、分块数据和破损文件；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 上传/下载完整或截断流；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 摘要错误或中断不得标 restored=true | 完整文件可验证，坏文件不替换活动数据库；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`reliability` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-009 | CTR-TC-009-01 | 管理员 Bearer 权限契约 | 合法/缺失/错误 token | 调用管理员 CRUD/备份 API | 拒绝未授权，业务只读身份不能升级权限 | gRPC 状态及持久数据无未授权变更 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CTR-UC-010 | CTR-TC-010-01 | 分页 token 校验 | 合法分页、伪造/过期 token | 跨页查询与篡改 token | 非法 token 必须明确拒绝 | 无遗漏、无重复与权限穿透 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |

说明：这里定义正式设计用例与唯一 TC 身份；nodeid 一栏列为**未验证缺口**，不能把 ID 存在视为测试实现通过。每条 TC 需补独立正向/拒绝分支断言，收集成功后再绑定准确参数化 nodeid。

