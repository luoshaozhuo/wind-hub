<h1 class="title">Configuration 业务数据模型设计（临时稿）</h1>

<p class="subtitle">v0_24 · 20261201 · 供后续并入 Configuration Service 软件设计</p>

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

1. 文档约定
2. 设计目标与边界
3. Meta：基础元数据
4. PointTable：测点与点表
5. Device：设备基础定义
6. Instance：业务实例
7. Service：模块配置
8. Task：业务任务
10. 实体关系（ER）
11. 约束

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


# 2. 设计目标与边界

本文定义统一 SQLite 配置数据模型。配置对象划分为 `meta_`、`pt_`、`dev_`、`inst_`、`serv_`、`task_` 六类。一个业务 Service 对应一张 `serv_` 表；Task 与 Service 分离。Configuration Service 通过完整独立 YAML 自启动并在事务中同步自己的 `serv_configuration` 记录；CLI 使用独立 YAML，不保存 `serv_cli` 表，不依赖旧 Deployment 配置。

Service 以必填 `hostname` 及 `port` 提供 gRPC 访问身份，容器 DNS 解析 IP；`bind_host` 只用于监听。工业设备 `inst_device` 只保留必填 `ip`、`port`。`inst_sink` 按目标类型保留 `hostname` / `ip` 二选一。Configuration 不使用 NATS，NATS 作为共享基础设施登记在 `inst_broker`，由 Collector 与 Sink 通过 `broker_id` 引用。

Collector 按统一配置服务获取业务配置，仅在内存保存已生效配置和实际运行状态，不创建 `state_directory`、`task_intents.sqlite3`、`CURRENT`、`generations/` 等配置快照持久化资源。Collector 启动需 Configuration 在线，之后 Configuration 离线可继续以已有内存配置采集；恢复连接及 CLI Reload 后按安全边界切换。

`task_collector` 和 `task_delivery` 独立保存业务任务；每条任务必须归属相应 Service。原有四条派发任务维持禁用，待审核前不自动激活。`serv_gateway.servers`、`serv_data_generator.scenarios` 等其他模块特有的结构化数据在对应模块正式设计前仍保留原结构。

本数据库为**配置模型与样例**，不代表任何设备或服务已经实际部署、激活或联网。运行代码仍需依据此设计改造；SQLite 的外键、Trigger 与视图不能替代 Configuration Service 的事务校验。

## 2.1 CLI 独立 YAML（不入数据库）

```yaml
schema_version: 1
file_version: "1.0.0"
configuration:
  hostname: configuration
  port: 51060
cli:
  prompt: "wind-hub> "
  output_format: table
  timeout_seconds: 5
  history: true
  max_display_rows: 1000
  poll_interval_ms: 1000
  poll_reconnect_attempts: 3
  snapshot_max_bytes: 67108864
  diff_max_file_bytes: 1048576
  diff_max_output_lines: 10000
network_probe:
  max_hosts: 1024
  max_concurrency: 64
  timeout_seconds: 1
  industrial_tcp_ports: [102, 502, 2404, 4840, 44818, 48898]
```

CLI 即使 Configuration 离线也能够启动；仅显式管理命令可启动 Configuration。Configuration 在线后，CLI 通过 gRPC 读取服务清单及地址；业务模块启停由用户命令执行。容器镜像、卷和网络另由运行环境提供，不复活旧 Deployment 文件。

## 2.2 Configuration 独立 YAML（权威源）

```yaml
schema_version: 1
file_version: "1.0.0"
service_id: configuration-main
name: Configuration
grpc:
  hostname: configuration
  port: 51060
  bind_host: "0.0.0.0"
repository:
  sqlite_path: /var/lib/wind-hub/configuration/configuration.db
  backup_root: /var/backups/wind-hub/configuration
limits:
  max_request_bytes: 1048576
  write_timeout_ms: 10000
  max_backup_jobs: 1
  max_concurrent_queries: 32
  page_size: 100
  max_workers: 16
```

Configuration 自身从 YAML 读取全部运行参数；打开 SQLite 后，以 `service_id` 为主键 UPSERT 至 `serv_configuration`，同步成功方可对外就绪。`serv_configuration` 为只读同步镜像，禁止由普通配置编辑接口修改。Configuration 不连接 NATS，也不向各模块推送配置；模块启动查询或 CLI 显式 Reload 后获取最新配置。

# 3. Meta：基础元数据

## 3.1 `meta_datatype`

当前样例记录数：**13**。

<p class="table-caption">表 3-1 `meta_datatype` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `dtype` | `TEXT` | 是 | 1 | — | 实体属性 |
| `category` | `TEXT` | 是 | — | — | 实体属性 |
| `bit_width` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `description` | `TEXT` | 是 | — | — | 说明 |

## 3.2 `meta_iec104_cot`

当前样例记录数：**39**。

<p class="table-caption">表 3-2 `meta_iec104_cot` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `code` | `INTEGER` | 是 | 1 | — | 实体属性 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `description` | `TEXT` | 是 | — | — | 说明 |

## 3.3 `meta_iec104_type`

当前样例记录数：**21**。

<p class="table-caption">表 3-3 `meta_iec104_type` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `name` | `TEXT` | 是 | 1 | — | 名称 |
| `code` | `INTEGER` | 是 | — | — | 实体属性 |
| `description` | `TEXT` | 是 | — | — | 说明 |

## 3.4 `meta_protocol`

当前样例记录数：**3**。

<p class="table-caption">表 3-4 `meta_protocol` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `protocol` | `TEXT` | 是 | 1 | — | 实体属性 |
| `description` | `TEXT` | 是 | — | — | 说明 |

## 3.5 `meta_protocol_datatype`

当前样例记录数：**22**。

<p class="table-caption">表 3-5 `meta_protocol_datatype` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `protocol` | `TEXT` | 是 | 1 | — | `meta_protocol.protocol` |
| `raw_dtype` | `TEXT` | 是 | 2 | — | 实体属性 |
| `size` | `INTEGER` | 是 | — | — | 实体属性 |
| `description` | `TEXT` | 是 | — | — | 说明 |

## 3.6 `meta_quantity`

当前样例记录数：**80**。

<p class="table-caption">表 3-6 `meta_quantity` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `name` | `TEXT` | 是 | 1 | — | 名称 |
| `base_unit` | `TEXT` | 是 | — | — | `meta_unit.unit` |

## 3.7 `meta_unit`

当前样例记录数：**269**。

<p class="table-caption">表 3-7 `meta_unit` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `unit` | `TEXT` | 是 | 1 | — | 实体属性 |
| `symbol` | `TEXT` | 是 | — | — | 实体属性 |
| `quantity` | `TEXT` | 是 | — | — | `meta_quantity.name` |
| `scale_to_base` | `REAL` | 是 | — | — | 实体属性 |
| `offset_to_base` | `REAL` | 是 | — | — | 实体属性 |

# 4. PointTable：测点与点表

## 4.1 `pt_business_point`

当前样例记录数：**400**。

<p class="table-caption">表 4-1 `pt_business_point` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `name` | `TEXT` | 是 | 1 | — | 名称 |
| `dtype` | `TEXT` | 是 | — | — | `meta_datatype.dtype` |
| `unit` | `TEXT` | 是 | — | — | `meta_unit.unit` |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 4.2 `pt_group`

当前样例记录数：**13**。

<p class="table-caption">表 4-2 `pt_group` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `group` | `TEXT` | 是 | 1 | — | 实体属性 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 4.3 `pt_member`

当前样例记录数：**444**。

<p class="table-caption">表 4-3 `pt_member` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `table_name` | `TEXT` | 是 | 1 | — | `pt_table.name` |
| `point_name` | `TEXT` | 是 | 2 | — | `pt_point.name` |
| `point_set_id` | `TEXT` | 是 | 3 | — | `pt_point.set_id` |

## 4.4 `pt_point`

当前样例记录数：**239**。

<p class="table-caption">表 4-4 `pt_point` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `name` | `TEXT` | 是 | 1 | — | 名称 |
| `set_id` | `TEXT` | 是 | 2 | — | `pt_set.id` |
| `protocol` | `TEXT` | 是 | — | — | `meta_protocol_datatype.protocol` |
| `raw_dtype` | `TEXT` | 是 | — | — | `meta_protocol_datatype.raw_dtype` |
| `business_point_name` | `TEXT` | 是 | — | — | `pt_business_point.name` |
| `raw_unit` | `TEXT` | 是 | — | — | `meta_unit.unit` |
| `scale` | `REAL` | 是 | — | — | 实体属性 |
| `offset` | `REAL` | 是 | — | — | 实体属性 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 4.5 `pt_point_ext_ads`

当前样例记录数：**123**。

<p class="table-caption">表 4-5 `pt_point_ext_ads` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `point_name` | `TEXT` | 是 | 1 | — | `pt_point.name` |
| `point_set_id` | `TEXT` | 是 | 2 | — | `pt_point.set_id` |
| `symbol` | `TEXT` | 是 | — | — | 实体属性 |
| `index_group` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `index_offset` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |

## 4.6 `pt_point_ext_iec104`

当前样例记录数：**4**。

<p class="table-caption">表 4-6 `pt_point_ext_iec104` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `point_name` | `TEXT` | 是 | 1 | — | `pt_point.name` |
| `point_set_id` | `TEXT` | 是 | 2 | — | `pt_point.set_id` |
| `ca` | `INTEGER` | 是 | — | — | 实体属性 |
| `ioa` | `INTEGER` | 是 | — | — | 实体属性 |
| `type` | `TEXT` | 是 | — | — | `meta_iec104_type.name` |
| `command_mode` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |
| `confirmation` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |

## 4.7 `pt_point_ext_modbus`

当前样例记录数：**112**。

<p class="table-caption">表 4-7 `pt_point_ext_modbus` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `point_name` | `TEXT` | 是 | 1 | — | `pt_point.name` |
| `point_set_id` | `TEXT` | 是 | 2 | — | `pt_point.set_id` |
| `register_type` | `TEXT` | 是 | — | — | 实体属性 |
| `address` | `INTEGER` | 是 | — | — | 实体属性 |
| `count` | `INTEGER` | 是 | — | — | 实体属性 |
| `slave_id` | `INTEGER` | 是 | — | — | 实体属性 |

## 4.8 `pt_point_group`

当前样例记录数：**466**。

<p class="table-caption">表 4-8 `pt_point_group` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `point_name` | `TEXT` | 是 | 1 | — | `pt_point.name` |
| `point_set_id` | `TEXT` | 是 | 2 | — | `pt_point.set_id` |
| `group` | `TEXT` | 是 | 3 | — | `pt_group.group` |

## 4.9 `pt_set`

当前样例记录数：**10**。

<p class="table-caption">表 4-9 `pt_set` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 4.10 `pt_table`

当前样例记录数：**10**。

<p class="table-caption">表 4-10 `pt_table` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `name` | `TEXT` | 是 | 1 | — | 名称 |
| `protocol` | `TEXT` | 是 | — | — | `meta_protocol.protocol` |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 4.11 `pt_table_view`（视图）

输出字段按顺序为：`table_name`、`point_name`、`point_set_id`、`protocol`、`raw_dtype`、`dtype`、`business_point_name`、`raw_unit`、`unit`、`unit_symbol`、`scale`、`offset`、`description`、`point_groups`、`raw_size`、`symbol`、`index_group`、`index_offset`、`register_type`、`address`、`count`、`slave_id`、`ca`、`ioa`、`type_name`、`type_code`、`command_mode`、`confirmation`。

当前样例查询行数：**444**。

# 5. Device：设备基础定义

## 5.1 `dev_farm`

当前样例记录数：**2**。

<p class="table-caption">表 5-1 `dev_farm` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 5.2 `dev_group`

当前样例记录数：**2**。

<p class="table-caption">表 5-2 `dev_group` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `group` | `TEXT` | 是 | 1 | — | 实体属性 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 5.3 `dev_model`

当前样例记录数：**7**。

<p class="table-caption">表 5-3 `dev_model` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `device_type` | `TEXT` | 是 | — | — | 实体属性 |
| `point_table_name` | `TEXT` | 是 | — | — | `pt_table.name` |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 5.4 `dev_farm_view`（视图）

输出字段按顺序为：`farm_id`、`farm_name`、`device_count`、`enabled_device_count`、`model_count`、`group_count`、`description`。

当前样例查询行数：**2**。

# 6. Instance：业务实例

## 6.1 `inst_broker`

仅记录 NATS Broker 的可访问端点；Subject、Stream、Consumer 策略不属于 Broker 实例身份。

当前样例记录数：**1**。

<p class="table-caption">表 6-1 `inst_broker` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `type` | `TEXT` | 是 | — | — | 实体属性 |
| `hostname` | `TEXT` | 是 | — | — | 服务或目标 DNS 主机名 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 6.2 `inst_dev_ext_ads`

当前样例记录数：**5**。

<p class="table-caption">表 6-2 `inst_dev_ext_ads` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `device_id` | `TEXT` | 否（遵守其他约束） | 1 | — | `inst_device.id` |
| `target_net_id` | `TEXT` | 是 | — | — | 实体属性 |
| `twincat_version` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |
| `route_auto_add` | `INTEGER` | 是 | — | `0` | 实体属性 |
| `notification_interval_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `notification_trigger` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |

## 6.3 `inst_dev_ext_iec104`

当前样例记录数：**0**。

<p class="table-caption">表 6-3 `inst_dev_ext_iec104` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `device_id` | `TEXT` | 否（遵守其他约束） | 1 | — | `inst_device.id` |
| `k` | `INTEGER` | 是 | — | `12` | 实体属性 |
| `w` | `INTEGER` | 是 | — | `8` | 实体属性 |
| `t0_ms` | `INTEGER` | 是 | — | `5000` | 实体属性 |
| `t1_ms` | `INTEGER` | 是 | — | `5000` | 实体属性 |
| `t2_ms` | `INTEGER` | 是 | — | `1000` | 实体属性 |
| `t3_ms` | `INTEGER` | 是 | — | `10000` | 实体属性 |

## 6.4 `inst_dev_ext_modbus`

当前样例记录数：**10**。

<p class="table-caption">表 6-4 `inst_dev_ext_modbus` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `device_id` | `TEXT` | 否（遵守其他约束） | 1 | — | `inst_device.id` |
| `slave_id` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `word_order` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |
| `read_merge_max_gap` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `read_plan_cache_size` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |

## 6.5 `inst_device`

只保留必填 IP 与端口，不能使用 hostname 连接工业设备。

当前样例记录数：**15**。

<p class="table-caption">表 6-5 `inst_device` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `model_id` | `TEXT` | 是 | — | — | `dev_model.id` |
| `farm_id` | `TEXT` | 是 | — | — | `dev_farm.id` |
| `group` | `TEXT` | 是 | — | — | `dev_group.group` |
| `protocol` | `TEXT` | 是 | — | — | `meta_protocol.protocol` |
| `ip` | `TEXT` | 是 | — | — | IP 地址 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 6.6 `inst_sink`

当前样例记录数：**4**。

<p class="table-caption">表 6-6 `inst_sink` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `target_type` | `TEXT` | 是 | — | — | 实体属性 |
| `hostname` | `TEXT` | 否（遵守其他约束） | — | — | 服务或目标 DNS 主机名 |
| `ip` | `TEXT` | 否（遵守其他约束） | — | — | IP 地址 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 6.7 `inst_sink_ext_gateway`

当前样例记录数：**1**。

<p class="table-caption">表 6-7 `inst_sink_ext_gateway` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `sink_id` | `TEXT` | 否（遵守其他约束） | 1 | — | `inst_sink.id` |
| `gateway_id` | `TEXT` | 是 | — | — | 实体属性 |
| `write_timeout_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `lease_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `max_batch_size` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |

## 6.8 `inst_sink_ext_kafka`

当前样例记录数：**1**。

<p class="table-caption">表 6-8 `inst_sink_ext_kafka` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `sink_id` | `TEXT` | 是 | 1 | — | `inst_sink.id` |
| `bootstrap_servers` | `TEXT` | 是 | — | — | 实体属性 |
| `topic` | `TEXT` | 是 | — | — | 实体属性 |
| `acks` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |
| `enable_idempotence` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `write_timeout_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `key_field` | `TEXT` | 是 | — | `'wind_farm_device'` | 实体属性 |
| `business_duplicate_policy` | `TEXT` | 是 | — | `'allow_at_least_once'` | 实体属性 |
| `dedup_identity_fields` | `TEXT` | 是 | — | `'["wind_farm_id","device_id","data_level","sample_time"]'` | 实体属性 |

## 6.9 `inst_sink_ext_modbus`

当前样例记录数：**1**。

<p class="table-caption">表 6-9 `inst_sink_ext_modbus` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `sink_id` | `TEXT` | 否（遵守其他约束） | 1 | — | `inst_sink.id` |
| `unit_id` | `INTEGER` | 是 | — | — | 实体属性 |
| `register_start` | `INTEGER` | 是 | — | — | 实体属性 |
| `value_encoding` | `TEXT` | 是 | — | — | 实体属性 |
| `quality_register_start` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `quality_encoding` | `TEXT` | 是 | — | `'separate_register'` | 实体属性 |
| `quality_codes` | `TEXT` | 是 | — | `'{"good":0,"bad":1,"uncertain":2}'` | 实体属性 |
| `write_timeout_ms` | `INTEGER` | 是 | — | `2000` | 实体属性 |

## 6.10 `inst_sink_ext_redis`

当前样例记录数：**1**。

<p class="table-caption">表 6-10 `inst_sink_ext_redis` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `sink_id` | `TEXT` | 否（遵守其他约束） | 1 | — | `inst_sink.id` |
| `db_index` | `INTEGER` | 是 | — | `0` | 实体属性 |
| `key_prefix` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |
| `write_timeout_ms` | `INTEGER` | 是 | — | `2000` | 实体属性 |

## 6.11 `inst_device_view`（视图）

输出字段按顺序为：`device_id`、`device_name`、`farm_id`、`farm_name`、`device_group`、`model_id`、`model_name`、`device_type`、`table_name`、`protocol`、`ip`、`port`、`enabled`、`target_net_id`、`twincat_version`、`route_auto_add`、`notification_interval_ms`、`notification_trigger`、`slave_id`、`word_order`、`read_merge_max_gap`、`read_plan_cache_size`、`k`、`w`、`t0_ms`、`t1_ms`、`t2_ms`、`t3_ms`、`description`。

当前样例查询行数：**15**。

## 6.12 `inst_sink_view`（视图）

输出字段按顺序为：`sink_id`、`target_type`、`hostname`、`ip`、`port`、`enabled`、`bootstrap_servers`、`topic`、`acks`、`enable_idempotence`、`kafka_write_timeout_ms`、`key_field`、`business_duplicate_policy`、`dedup_identity_fields`、`db_index`、`key_prefix`、`redis_write_timeout_ms`、`gateway_id`、`gateway_write_timeout_ms`、`lease_ms`、`max_batch_size`、`unit_id`、`register_start`、`value_encoding`、`quality_register_start`、`quality_encoding`、`quality_codes`、`modbus_write_timeout_ms`、`description`。

当前样例查询行数：**4**。

# 7. Service：模块运行配置

## 7.1 `serv_collector`

仅保存采集进程运行参数；Broker 通过 `broker_id` 引用 `inst_broker`；采集任务在 `task_collector` 中定义，不再存储 Task JSON。**Collector 无本地配置快照目录及任务状态数据库**：从 Configuration Service 获取服务、设备、点表和任务的一致性配置，启动失败时不恢复旧快照；运行期间 Configuration 断联则维持已加载的内存配置。手动启停由 Configuration 持久化 `task_collector.enabled`，成功提交后 Collector 执行相应变更，失败不执行。配置变更仅由 CLI 明确触发 Reload，不依赖 NATS 广播。

当前样例记录数：**3**。

<p class="table-caption">表 7-1 `serv_collector` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `configuration_id` | `TEXT` | 是 | — | — | `serv_configuration.id` |
| `hostname` | `TEXT` | 是 | — | — | 服务或目标 DNS 主机名 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `bind_host` | `TEXT` | 是 | — | — | 本地监听地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |
| `farm_id` | `TEXT` | 是 | — | — | `dev_farm.id` |
| `broker_id` | `TEXT` | 是 | — | — | `inst_broker.id` |
| `delivery_mode` | `TEXT` | 是 | — | — | 实时或可靠模式 |
| `max_staleness_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 模块专属配置参数 |
| `max_samples_per_batch` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_batch_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `queue_capacity` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `enqueue_timeout_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `shutdown_timeout_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `connect_timeout_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `read_timeout_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `max_workers` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `watchdog_interval_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `health_timeout_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `metrics_enabled` | `INTEGER` | 是 | — | `1` | 模块专属配置参数 |
| `metrics_windows_s` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `metrics_publish_interval_s` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `metrics_max_staleness_s` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `metrics_event_capacity` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `metrics_pending_capacity` | `INTEGER` | 是 | — | — | 模块专属配置参数 |

## 7.2 `serv_commander`

当前样例记录数：**2**。

<p class="table-caption">表 7-2 `serv_commander` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `configuration_id` | `TEXT` | 是 | — | — | `serv_configuration.id` |
| `hostname` | `TEXT` | 是 | — | — | 服务或目标 DNS 主机名 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `bind_host` | `TEXT` | 是 | — | — | 本地监听地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |
| `farm_id` | `TEXT` | 是 | — | — | `dev_farm.id` |
| `max_active_rpcs` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `simulation_targets` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `max_concurrency` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_pending_per_device` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_pending_global` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_batch_size` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_request_id_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `sqlite_path` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `max_storage_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `reserved_storage_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `retention_seconds` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `cleanup_interval_seconds` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `storage_warning_ratio` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `admission_stop_ratio` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `accept_commit_timeout_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `persistence_interval_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `persistence_batch_size` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `persistence_max_events` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `audit_nats_servers` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `audit_stream` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `audit_subject` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `audit_retry_base_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `audit_retry_max_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `queue_default_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `write_default_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `connect_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `shutdown_grace_s` | `INTEGER` | 是 | — | — | 模块专属配置参数 |

## 7.3 `serv_configuration`

完整 YAML 在服务启动时同步至该表，不包含 NATS 与 enabled 字段。

当前样例记录数：**1**。

<p class="table-caption">表 7-3 `serv_configuration` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `hostname` | `TEXT` | 是 | — | — | 服务或目标 DNS 主机名 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `bind_host` | `TEXT` | 是 | — | — | 本地监听地址 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |
| `sqlite_path` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `backup_root` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `max_request_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `write_timeout_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_backup_jobs` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_concurrent_queries` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `page_size` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_workers` | `INTEGER` | 是 | — | — | 模块专属配置参数 |

## 7.4 `serv_data_generator`

当前样例记录数：**2**。

<p class="table-caption">表 7-4 `serv_data_generator` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `configuration_id` | `TEXT` | 是 | — | — | `serv_configuration.id` |
| `hostname` | `TEXT` | 是 | — | — | 服务或目标 DNS 主机名 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `bind_host` | `TEXT` | 是 | — | — | 本地监听地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |
| `farm_id` | `TEXT` | 是 | — | — | `dev_farm.id` |
| `scenarios` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `model_parameters` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `output_max_inflight` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `output_grpc_timeout_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `buffer_max_batches` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_points_per_batch` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `replay_read_batch_size` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `diagnose_max_concurrent` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `diagnose_timeout_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `diagnose_permit_wait_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `recording_enabled` | `INTEGER` | 是 | — | `0` | 模块专属配置参数 |
| `recording_directory` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `metrics_enabled` | `INTEGER` | 是 | — | `1` | 模块专属配置参数 |
| `metrics_sample_s` | `REAL` | 是 | — | — | 模块专属配置参数 |
| `metrics_window_s` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `metrics_retain_s` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `metrics_max_series` | `INTEGER` | 是 | — | — | 模块专属配置参数 |

## 7.5 `serv_gateway`

当前样例记录数：**2**。

<p class="table-caption">表 7-5 `serv_gateway` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `configuration_id` | `TEXT` | 是 | — | — | `serv_configuration.id` |
| `hostname` | `TEXT` | 是 | — | — | 服务或目标 DNS 主机名 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `bind_host` | `TEXT` | 是 | — | — | 本地监听地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |
| `farm_id` | `TEXT` | 是 | — | — | `dev_farm.id` |
| `max_active_rpcs` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `request_max_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `servers` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `metrics_window_seconds` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `metrics_collect_interval_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |

## 7.6 `serv_sink`

仅保存 Sink 进程运行参数；broker_id 引用 inst_broker；具体派发策略在 task_delivery 中定义。

当前样例记录数：**1**。

<p class="table-caption">表 7-6 `serv_sink` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `configuration_id` | `TEXT` | 是 | — | — | `serv_configuration.id` |
| `hostname` | `TEXT` | 是 | — | — | 服务或目标 DNS 主机名 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `bind_host` | `TEXT` | 是 | — | — | 本地监听地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |
| `farm_id` | `TEXT` | 是 | — | — | `dev_farm.id` |
| `max_active_rpcs` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_request_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `default_deadline_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `broker_id` | `TEXT` | 是 | — | — | `inst_broker.id` |
| `realtime_subject` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `reliable_subject` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `reliable_stream` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `max_samples_per_batch` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_batch_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `dead_letter_stream` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `dead_letter_subject` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `history_storage` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `dlq_storage` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `history_discard` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `dlq_discard` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `dlq_max_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `dlq_max_age_seconds` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `connect_timeout_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_reconnect_interval_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_inflight_global` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_inflight_per_sink` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_pending_points` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `io_wait_timeout_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_event_records` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `watchdog_interval_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_deliver` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `ack_wait_seconds` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `retry_base_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `retry_max_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_inflight_per_delivery` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `transient_retry_policy` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `permanent_error_action` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `replay_max_inflight` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `replay_max_rate_per_second` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `replay_starvation_alarm_seconds` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `dedup_key` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `metrics_compute_interval_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `metrics_window_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `supported_window_ms` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `max_time_buckets` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `overrun_policy` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `config_apply_timeout_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `shutdown_grace_s` | `INTEGER` | 是 | — | — | 模块专属配置参数 |

## 7.7 `serv_storage`

当前样例记录数：**1**。

<p class="table-caption">表 7-7 `serv_storage` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `configuration_id` | `TEXT` | 是 | — | — | `serv_configuration.id` |
| `hostname` | `TEXT` | 是 | — | — | 服务或目标 DNS 主机名 |
| `port` | `INTEGER` | 是 | — | — | 连接 / 监听端口 |
| `bind_host` | `TEXT` | 是 | — | — | 本地监听地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |
| `farm_ids` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `kafka_sink_id` | `TEXT` | 是 | — | — | `inst_sink_ext_kafka.sink_id` |
| `max_active_rpcs` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `kafka_group_id` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `max_poll_records` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_partition_workers` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `commit_interval_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `tdengine_hostname` | `TEXT` | 否（遵守其他约束） | — | — | 模块专属配置参数 |
| `tdengine_ip` | `TEXT` | 否（遵守其他约束） | — | — | 模块专属配置参数 |
| `tdengine_port` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `db_precision` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `db_duration_days` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `db_keep_days` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `db_vgroups` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `db_buffer_mb` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `db_replica` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `db_comp` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `db_cachemodel` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `db_wal_level` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `db_wal_fsync_period_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_connections` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_inflight_sql` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `max_concurrent_ddl` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `batch_max_rows` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `batch_max_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `batch_wait_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `buffer_max_rows` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `buffer_max_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `writer_count` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `write_timeout_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `type_mapping` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `reconcile_interval_s` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `cache_max_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `cache_directory` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `query_max_page_size` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `query_max_range_days` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `query_max_concurrent` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `query_timeout_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `export_root` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `export_max_jobs` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `export_max_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `backup_enabled` | `INTEGER` | 是 | — | `0` | 模块专属配置参数 |
| `backup_root` | `TEXT` | 是 | — | — | 模块专属配置参数 |
| `backup_max_jobs` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `backup_max_bytes` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `backup_timeout_s` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `retry_initial_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `retry_max_ms` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `retry_max_attempts` | `INTEGER` | 是 | — | — | 模块专属配置参数 |
| `auto_alter` | `INTEGER` | 是 | — | `0` | 模块专属配置参数 |
| `allow_retention_shrink` | `INTEGER` | 是 | — | `0` | 模块专属配置参数 |

# 8. Task：业务任务

## 8.1 `task_collector`

一个 Collector 可有多个任务；执行 Service、风场、设备组及测点组由外键和触发器约束。任务启用状态与 Service 启用状态独立。

当前样例记录数：**3**。

<p class="table-caption">表 8-1 `task_collector` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `collector_id` | `TEXT` | 是 | — | — | `serv_collector.id` |
| `farm_id` | `TEXT` | 是 | — | — | `dev_farm.id` |
| `device_group` | `TEXT` | 是 | — | — | `dev_group.group` |
| `point_group` | `TEXT` | 是 | — | — | `pt_group.group` |
| `interval_ms` | `INTEGER` | 是 | — | — | 任务采集周期（毫秒） |
| `enabled` | `INTEGER` | 是 | — | `0` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 8.2 `task_delivery`

原 inst_delivery 迁移后的实体。每条任务指定执行 Sink Service、来源 Collector、设备组、测点组、输出目标及派发策略；保留全部历史禁用状态。

当前样例记录数：**4**。

<p class="table-caption">表 8-2 `task_delivery` 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 主键序号 | 默认值 | 外键 / 含义 |
|---|---|---|---:|---|---|
| `id` | `TEXT` | 是 | 1 | — | 主键 / 标识 |
| `name` | `TEXT` | 是 | — | — | 名称 |
| `sink_service_id` | `TEXT` | 是 | — | — | `serv_sink.id` |
| `collector_id` | `TEXT` | 是 | — | — | `serv_collector.id` |
| `device_group` | `TEXT` | 是 | — | — | `dev_group.group` |
| `point_group` | `TEXT` | 否（遵守其他约束） | — | — | `pt_group.group` |
| `sink_id` | `TEXT` | 是 | — | — | `inst_sink.id` |
| `data_level` | `TEXT` | 是 | — | — | raw / protocol / business |
| `delivery_mode` | `TEXT` | 是 | — | — | 实时或可靠模式 |
| `policy` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |
| `period_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `absolute_threshold` | `REAL` | 否（遵守其他约束） | — | — | 实体属性 |
| `relative_threshold` | `REAL` | 否（遵守其他约束） | — | — | 实体属性 |
| `max_age_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `retry_base_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `retry_max_ms` | `INTEGER` | 否（遵守其他约束） | — | — | 实体属性 |
| `dead_letter_subject` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |
| `target_mappings` | `TEXT` | 否（遵守其他约束） | — | — | 实体属性 |
| `enabled` | `INTEGER` | 是 | — | `0` | 是否启用，0/1 |
| `description` | `TEXT` | 否（遵守其他约束） | — | — | 说明 |

## 8.3 `task_collector_view`（视图）

输出字段按顺序为：`task_id`、`task_name`、`collector_id`、`collector_hostname`、`farm_id`、`device_group`、`point_group`、`interval_ms`、`enabled`、`enabled_device_count`、`description`。

当前样例查询行数：**3**。

## 8.4 `task_delivery_view`（视图）

输出字段按顺序为：`task_id`、`task_name`、`sink_service_id`、`collector_id`、`device_group`、`point_group`、`sink_id`、`target_type`、`sink_hostname`、`sink_ip`、`sink_port`、`data_level`、`delivery_mode`、`policy`、`period_ms`、`enabled`、`description`、`enabled_device_count`、`selected_point_count`。

当前样例查询行数：**4**。

# 10. 实体关系（ER）

下列 ER 图按参照方所属域拆分，全部采用 SQLite `PRAGMA foreign_key_list` 提取的真实物理外键，不展示 JSON 内部非物理外键。跨域关联仍在各自图中列出。

## 10.1 Meta：基础元数据 外键关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
    meta_protocol ||--o{ meta_protocol_datatype : references
    meta_unit ||--o{ meta_quantity : references
    meta_quantity ||--o{ meta_unit : references
```

<p class="figure-caption">图 10-1 Meta：基础元数据 外键关系</p>

| 被引用表 | 引用表 | 外键列映射 |
|---|---|---|
| `meta_protocol` | `meta_protocol_datatype` | `protocol→protocol` |
| `meta_unit` | `meta_quantity` | `base_unit→unit` |
| `meta_quantity` | `meta_unit` | `quantity→name` |

## 10.2 PointTable：测点与点表 外键关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
    meta_unit ||--o{ pt_business_point : references
    meta_datatype ||--o{ pt_business_point : references
    pt_point ||--o{ pt_member : references
    pt_table ||--o{ pt_member : references
    meta_protocol_datatype ||--o{ pt_point : references
    meta_unit ||--o{ pt_point : references
    pt_business_point ||--o{ pt_point : references
    pt_set ||--o{ pt_point : references
    pt_point ||--o{ pt_point_ext_ads : references
    pt_point ||--o{ pt_point_ext_iec104 : references
    meta_iec104_type ||--o{ pt_point_ext_iec104 : references
    pt_point ||--o{ pt_point_ext_modbus : references
    pt_point ||--o{ pt_point_group : references
    pt_group ||--o{ pt_point_group : references
    meta_protocol ||--o{ pt_table : references
```

<p class="figure-caption">图 10-2 PointTable：测点与点表 外键关系</p>

| 被引用表 | 引用表 | 外键列映射 |
|---|---|---|
| `meta_unit` | `pt_business_point` | `unit→unit` |
| `meta_datatype` | `pt_business_point` | `dtype→dtype` |
| `pt_point` | `pt_member` | `point_name→name / point_set_id→set_id` |
| `pt_table` | `pt_member` | `table_name→name` |
| `meta_protocol_datatype` | `pt_point` | `protocol→protocol / raw_dtype→raw_dtype` |
| `meta_unit` | `pt_point` | `raw_unit→unit` |
| `pt_business_point` | `pt_point` | `business_point_name→name` |
| `pt_set` | `pt_point` | `set_id→id` |
| `pt_point` | `pt_point_ext_ads` | `point_name→name / point_set_id→set_id` |
| `pt_point` | `pt_point_ext_iec104` | `point_name→name / point_set_id→set_id` |
| `meta_iec104_type` | `pt_point_ext_iec104` | `type→name` |
| `pt_point` | `pt_point_ext_modbus` | `point_name→name / point_set_id→set_id` |
| `pt_point` | `pt_point_group` | `point_name→name / point_set_id→set_id` |
| `pt_group` | `pt_point_group` | `group→group` |
| `meta_protocol` | `pt_table` | `protocol→protocol` |

## 10.3 Device：设备基础定义 外键关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
    pt_table ||--o{ dev_model : references
```

<p class="figure-caption">图 10-3 Device：设备基础定义 外键关系</p>

| 被引用表 | 引用表 | 外键列映射 |
|---|---|---|
| `pt_table` | `dev_model` | `point_table_name→name` |

## 10.4 Instance：业务实例 外键关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
    inst_device ||--o{ inst_dev_ext_ads : references
    inst_device ||--o{ inst_dev_ext_iec104 : references
    inst_device ||--o{ inst_dev_ext_modbus : references
    meta_protocol ||--o{ inst_device : references
    dev_group ||--o{ inst_device : references
    dev_farm ||--o{ inst_device : references
    dev_model ||--o{ inst_device : references
    inst_sink ||--o{ inst_sink_ext_gateway : references
    inst_sink ||--o{ inst_sink_ext_kafka : references
    inst_sink ||--o{ inst_sink_ext_modbus : references
    inst_sink ||--o{ inst_sink_ext_redis : references
```

<p class="figure-caption">图 10-4 Instance：业务实例 外键关系</p>

| 被引用表 | 引用表 | 外键列映射 |
|---|---|---|
| `inst_device` | `inst_dev_ext_ads` | `device_id→id` |
| `inst_device` | `inst_dev_ext_iec104` | `device_id→id` |
| `inst_device` | `inst_dev_ext_modbus` | `device_id→id` |
| `meta_protocol` | `inst_device` | `protocol→protocol` |
| `dev_group` | `inst_device` | `group→group` |
| `dev_farm` | `inst_device` | `farm_id→id` |
| `dev_model` | `inst_device` | `model_id→id` |
| `inst_sink` | `inst_sink_ext_gateway` | `sink_id→id` |
| `inst_sink` | `inst_sink_ext_kafka` | `sink_id→id` |
| `inst_sink` | `inst_sink_ext_modbus` | `sink_id→id` |
| `inst_sink` | `inst_sink_ext_redis` | `sink_id→id` |

## 10.5 Service：模块运行配置 外键关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
    inst_broker ||--o{ serv_collector : references
    dev_farm ||--o{ serv_collector : references
    serv_configuration ||--o{ serv_collector : references
    dev_farm ||--o{ serv_commander : references
    serv_configuration ||--o{ serv_commander : references
    dev_farm ||--o{ serv_data_generator : references
    serv_configuration ||--o{ serv_data_generator : references
    dev_farm ||--o{ serv_gateway : references
    serv_configuration ||--o{ serv_gateway : references
    inst_broker ||--o{ serv_sink : references
    dev_farm ||--o{ serv_sink : references
    serv_configuration ||--o{ serv_sink : references
    inst_sink_ext_kafka ||--o{ serv_storage : references
    serv_configuration ||--o{ serv_storage : references
```

<p class="figure-caption">图 10-5 Service：模块运行配置 外键关系</p>

| 被引用表 | 引用表 | 外键列映射 |
|---|---|---|
| `inst_broker` | `serv_collector` | `broker_id→id` |
| `dev_farm` | `serv_collector` | `farm_id→id` |
| `serv_configuration` | `serv_collector` | `configuration_id→id` |
| `dev_farm` | `serv_commander` | `farm_id→id` |
| `serv_configuration` | `serv_commander` | `configuration_id→id` |
| `dev_farm` | `serv_data_generator` | `farm_id→id` |
| `serv_configuration` | `serv_data_generator` | `configuration_id→id` |
| `dev_farm` | `serv_gateway` | `farm_id→id` |
| `serv_configuration` | `serv_gateway` | `configuration_id→id` |
| `inst_broker` | `serv_sink` | `broker_id→id` |
| `dev_farm` | `serv_sink` | `farm_id→id` |
| `serv_configuration` | `serv_sink` | `configuration_id→id` |
| `inst_sink_ext_kafka` | `serv_storage` | `kafka_sink_id→sink_id` |
| `serv_configuration` | `serv_storage` | `configuration_id→id` |

## 10.6 Task：业务任务 外键关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
    pt_group ||--o{ task_collector : references
    dev_group ||--o{ task_collector : references
    dev_farm ||--o{ task_collector : references
    serv_collector ||--o{ task_collector : references
    inst_sink ||--o{ task_delivery : references
    pt_group ||--o{ task_delivery : references
    dev_group ||--o{ task_delivery : references
    serv_collector ||--o{ task_delivery : references
    serv_sink ||--o{ task_delivery : references
```

<p class="figure-caption">图 10-6 Task：业务任务 外键关系</p>

| 被引用表 | 引用表 | 外键列映射 |
|---|---|---|
| `pt_group` | `task_collector` | `point_group→group` |
| `dev_group` | `task_collector` | `device_group→group` |
| `dev_farm` | `task_collector` | `farm_id→id` |
| `serv_collector` | `task_collector` | `collector_id→id` |
| `inst_sink` | `task_delivery` | `sink_id→id` |
| `pt_group` | `task_delivery` | `point_group→group` |
| `dev_group` | `task_delivery` | `device_group→group` |
| `serv_collector` | `task_delivery` | `collector_id→id` |
| `serv_sink` | `task_delivery` | `sink_service_id→id` |

# 11. 约束

## 11.1 数据库使用约束

- 必须在每个 SQLite 连接执行 `PRAGMA foreign_keys=ON`；SQLite 外键并非所有连接默认启用。
- `inst_device.ip` 必填，`serv_*`（除独立 YAML 的 CLI）统一使用必填 `hostname`、`port`。
- `task_collector` / `task_delivery` 均保留独立 `enabled`，不因 Service 启用而自动激活。
- 当前 `inst_broker.type` 固定为 `nats`；Kafka 输出仍使用 `inst_sink_ext_kafka`。
- Service 使用自定义 JSON 的非结构化数据仍需业务层二次验证。
- 各模块尚未完成按新表结构运行的代码适配；数据库一致性不代表运行联调通过。

### Collector 配置和任务事务一致性

- Collector 以启动参数 `--configuration-endpoint` 与 `--service-id` 发现 Configuration；若业务配置无法读取或校验失败，启动失败，不回退到本地历史快照。
- Configuration 是 `serv_collector`、`task_collector` 和关联实例配置唯一持久化权威；Collector 不直接写 SQLite，也不保存本地 `task_intents.sqlite3`。
- CLI 的 Start/Stop 必须先调用 Configuration 提交 `task_collector.enabled`（带期望修订，原子校验），提交成功后再由 Collector 执行；提交失败不得操作设备。提交成功但应用失败必须报告未收敛。
- Reload 先加载、校验完整闭包，再在受影响设备的安全边界切换；配置获取失败或校验失败保留内存旧配置。Configuration 离线不阻断既有采集，但拒绝新的配置变更。
- `task_collector` 属于物理 TABLE，`task_collector_view` 仅为只读查询投影；启停持久化绝不写 View。
- 无自动 NATS 配置广播与订阅；消息 Broker 仅承担 Collector 采样发布和 Sink 消费。

## 11.2 SQLite 物理 DDL（以本文件附带数据库为准）

以下为实际 `sqlite_master.sql` 导出，完整描述表、视图、索引和触发器。

### 11.2.1 表

#### `dev_farm`

```sql
CREATE TABLE dev_farm(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT);
```

#### `dev_group`

```sql
CREATE TABLE dev_group ("group" TEXT PRIMARY KEY NOT NULL CHECK(length(trim("group"))>0),
description TEXT);
```

#### `dev_model`

```sql
CREATE TABLE dev_model(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
device_type TEXT NOT NULL,
point_table_name TEXT NOT NULL,
description TEXT,
FOREIGN KEY(point_table_name) REFERENCES pt_table(name) ON DELETE RESTRICT);
```

#### `inst_broker`

```sql
CREATE TABLE inst_broker (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 type TEXT NOT NULL CHECK(type='nats'),
 hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
 description TEXT
) STRICT;
```

#### `inst_dev_ext_ads`

```sql
CREATE TABLE "inst_dev_ext_ads" (device_id TEXT PRIMARY KEY,
target_net_id TEXT NOT NULL CHECK(length(trim(target_net_id))>0),
twincat_version TEXT CHECK(twincat_version IN ('2','3')),
route_auto_add INTEGER NOT NULL DEFAULT 0 CHECK(route_auto_add IN (0,1)),
notification_interval_ms INTEGER CHECK(notification_interval_ms>0),
notification_trigger TEXT CHECK(notification_trigger IN ('cyclic','on_change')),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);
```

#### `inst_dev_ext_iec104`

```sql
CREATE TABLE "inst_dev_ext_iec104" (device_id TEXT PRIMARY KEY,
k INTEGER NOT NULL DEFAULT 12 CHECK(k>0),
w INTEGER NOT NULL DEFAULT 8 CHECK(w>0),
t0_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t0_ms>0),
t1_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t1_ms>0),
t2_ms INTEGER NOT NULL DEFAULT 1000 CHECK(t2_ms>0),
t3_ms INTEGER NOT NULL DEFAULT 10000 CHECK(t3_ms>0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT,
CHECK(w<=k AND t2_ms<=t1_ms));
```

#### `inst_dev_ext_modbus`

```sql
CREATE TABLE "inst_dev_ext_modbus" (device_id TEXT PRIMARY KEY,
slave_id INTEGER CHECK(slave_id BETWEEN 0 AND 255),
word_order TEXT CHECK(word_order IN ('big_endian','little_endian')),
read_merge_max_gap INTEGER CHECK(read_merge_max_gap>=0),
read_plan_cache_size INTEGER CHECK(read_plan_cache_size>=0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);
```

#### `inst_device`

```sql
CREATE TABLE inst_device(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
model_id TEXT NOT NULL REFERENCES dev_model(id) ON DELETE RESTRICT,
farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
"group" TEXT NOT NULL REFERENCES dev_group("group") ON DELETE RESTRICT,
protocol TEXT NOT NULL REFERENCES "meta_protocol"(protocol) ON DELETE RESTRICT,
ip TEXT NOT NULL CHECK(length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT);
```

#### `inst_sink`

```sql
CREATE TABLE inst_sink(id TEXT PRIMARY KEY NOT NULL,
target_type TEXT NOT NULL CHECK(target_type IN('kafka','redis','gateway','modbus_tcp')),
hostname TEXT CHECK(hostname IS NULL OR length(trim(hostname))>0),
ip TEXT CHECK(ip IS NULL OR length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT,
CHECK(hostname IS NOT NULL OR ip IS NOT NULL));
```

#### `inst_sink_ext_gateway`

```sql
CREATE TABLE "inst_sink_ext_gateway" (sink_id TEXT PRIMARY KEY,
gateway_id TEXT NOT NULL,
write_timeout_ms INTEGER CHECK(write_timeout_ms>0),
lease_ms INTEGER CHECK(lease_ms>0),
max_batch_size INTEGER CHECK(max_batch_size>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
```

#### `inst_sink_ext_kafka`

```sql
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
```

#### `inst_sink_ext_modbus`

```sql
CREATE TABLE "inst_sink_ext_modbus" (sink_id TEXT PRIMARY KEY,
unit_id INTEGER NOT NULL CHECK(unit_id BETWEEN 1 AND 247),
register_start INTEGER NOT NULL CHECK(register_start BETWEEN 0 AND 65535),
value_encoding TEXT NOT NULL,
quality_register_start INTEGER CHECK(quality_register_start BETWEEN 0 AND 65535),
quality_encoding TEXT NOT NULL DEFAULT 'separate_register' CHECK(quality_encoding='separate_register'),
quality_codes TEXT NOT NULL DEFAULT '{"good":0,"bad":1,"uncertain":2}' CHECK(json_valid(quality_codes) AND json_type(quality_codes)='object'),
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms BETWEEN 1 AND 30000),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
```

#### `inst_sink_ext_redis`

```sql
CREATE TABLE "inst_sink_ext_redis" (sink_id TEXT PRIMARY KEY,
db_index INTEGER NOT NULL DEFAULT 0 CHECK(db_index>=0),
key_prefix TEXT,
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
```

#### `meta_datatype`

```sql
CREATE TABLE "meta_datatype"(dtype TEXT PRIMARY KEY NOT NULL,
category TEXT NOT NULL,
bit_width INTEGER,
description TEXT NOT NULL) STRICT;
```

#### `meta_iec104_cot`

```sql
CREATE TABLE "meta_iec104_cot"(code INTEGER PRIMARY KEY NOT NULL,
name TEXT NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;
```

#### `meta_iec104_type`

```sql
CREATE TABLE "meta_iec104_type"(name TEXT PRIMARY KEY NOT NULL,
code INTEGER NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;
```

#### `meta_protocol`

```sql
CREATE TABLE "meta_protocol"(protocol TEXT PRIMARY KEY NOT NULL,
description TEXT NOT NULL) STRICT;
```

#### `meta_protocol_datatype`

```sql
CREATE TABLE "meta_protocol_datatype"(protocol TEXT NOT NULL,
raw_dtype TEXT NOT NULL,
size INTEGER NOT NULL CHECK(size>0),
description TEXT NOT NULL,
PRIMARY KEY(protocol,raw_dtype),
FOREIGN KEY(protocol) REFERENCES "meta_protocol"(protocol)) STRICT;
```

#### `meta_quantity`

```sql
CREATE TABLE "meta_quantity"(name TEXT PRIMARY KEY NOT NULL,
base_unit TEXT NOT NULL,
FOREIGN KEY(base_unit) REFERENCES "meta_unit"(unit) DEFERRABLE INITIALLY DEFERRED) STRICT;
```

#### `meta_unit`

```sql
CREATE TABLE "meta_unit"(unit TEXT PRIMARY KEY NOT NULL,
symbol TEXT NOT NULL,
quantity TEXT NOT NULL REFERENCES "meta_quantity"(name),
scale_to_base REAL NOT NULL,
offset_to_base REAL NOT NULL) STRICT;
```

#### `pt_business_point`

```sql
CREATE TABLE pt_business_point(name TEXT PRIMARY KEY NOT NULL,
dtype TEXT NOT NULL REFERENCES "meta_datatype"(dtype),
unit TEXT NOT NULL REFERENCES "meta_unit"(unit),
description TEXT) STRICT;
```

#### `pt_group`

```sql
CREATE TABLE pt_group ("group" TEXT PRIMARY KEY NOT NULL,
description TEXT);
```

#### `pt_member`

```sql
CREATE TABLE "pt_member"(table_name TEXT NOT NULL,
point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
PRIMARY KEY(table_name,point_name,point_set_id),
FOREIGN KEY(table_name) REFERENCES pt_table(name),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
```

#### `pt_point`

```sql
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
```

#### `pt_point_ext_ads`

```sql
CREATE TABLE "pt_point_ext_ads" (point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
symbol TEXT NOT NULL CHECK(length(trim(symbol)) > 0),
index_group INTEGER CHECK(index_group BETWEEN 0 AND 4294967295),
index_offset INTEGER CHECK(index_offset BETWEEN 0 AND 4294967295),
PRIMARY KEY(point_name, point_set_id),
FOREIGN KEY(point_name, point_set_id) REFERENCES pt_point(name, set_id),
CHECK ((index_group IS NULL) = (index_offset IS NULL))) STRICT;
```

#### `pt_point_ext_iec104`

```sql
CREATE TABLE "pt_point_ext_iec104"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
ca INTEGER NOT NULL CHECK(ca BETWEEN 0 AND 65535),
ioa INTEGER NOT NULL CHECK(ioa BETWEEN 0 AND 16777215),
type TEXT NOT NULL REFERENCES "meta_iec104_type"(name),
command_mode TEXT,
confirmation TEXT,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
```

#### `pt_point_ext_modbus`

```sql
CREATE TABLE "pt_point_ext_modbus"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
register_type TEXT NOT NULL,
address INTEGER NOT NULL,
count INTEGER NOT NULL CHECK(count>0),
slave_id INTEGER NOT NULL,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
```

#### `pt_point_group`

```sql
CREATE TABLE pt_point_group(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
"group" TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
PRIMARY KEY(point_name,point_set_id,"group"),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id) ON DELETE RESTRICT) STRICT;
```

#### `pt_set`

```sql
CREATE TABLE "pt_set"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT) STRICT;
```

#### `pt_table`

```sql
CREATE TABLE pt_table(name TEXT PRIMARY KEY NOT NULL,
protocol TEXT NOT NULL REFERENCES meta_protocol(protocol),
description TEXT) STRICT;
```

#### `serv_collector`

```sql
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
```

#### `serv_commander`

```sql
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
"simulation_targets" TEXT NOT NULL CHECK(CASE WHEN json_valid(simulation_targets) THEN json_type(simulation_targets)='array' ELSE 0 END),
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
```

#### `serv_configuration`

```sql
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
```

#### `serv_data_generator`

```sql
CREATE TABLE serv_data_generator("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"scenarios" TEXT NOT NULL CHECK(CASE WHEN json_valid(scenarios) THEN json_type(scenarios)='array' ELSE 0 END),
"model_parameters" TEXT NOT NULL CHECK(CASE WHEN json_valid(model_parameters) THEN json_type(model_parameters)='object' ELSE 0 END),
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
```

#### `serv_gateway`

```sql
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
"servers" TEXT NOT NULL CHECK(CASE WHEN json_valid(servers) THEN json_type(servers)='array' AND json_array_length(servers)>0 ELSE 0 END),
"metrics_window_seconds" INTEGER NOT NULL CHECK(metrics_window_seconds>0),
"metrics_collect_interval_ms" INTEGER NOT NULL CHECK(metrics_collect_interval_ms>0)) STRICT;
```

#### `serv_sink`

```sql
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
```

#### `serv_storage`

```sql
CREATE TABLE serv_storage("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_ids" TEXT NOT NULL CHECK(CASE WHEN json_valid(farm_ids) THEN json_type(farm_ids)='array' AND json_array_length(farm_ids)>0 ELSE 0 END),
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
```

#### `task_collector`

```sql
CREATE TABLE task_collector (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL REFERENCES dev_group("group") ON DELETE RESTRICT,
 point_group TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
 interval_ms INTEGER NOT NULL CHECK(interval_ms>0),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(collector_id,name)
) STRICT;
```

#### `task_delivery`

```sql
CREATE TABLE task_delivery (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 sink_service_id TEXT NOT NULL REFERENCES serv_sink(id) ON DELETE RESTRICT,
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL REFERENCES dev_group("group") ON DELETE RESTRICT,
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
```

### 11.2.2 视图

#### `dev_farm_view`

```sql
CREATE VIEW dev_farm_view AS
SELECT f.id AS farm_id,f.name AS farm_name,
 COUNT(d.id) AS device_count,
 COUNT(CASE WHEN d.enabled=1 THEN 1 END) AS enabled_device_count,
 COUNT(DISTINCT d.model_id) AS model_count,
 COUNT(DISTINCT d."group") AS group_count,f.description
FROM dev_farm f LEFT JOIN inst_device d ON d.farm_id=f.id
GROUP BY f.id,f.name,f.description;
```

#### `inst_device_view`

```sql
CREATE VIEW inst_device_view AS SELECT d.id AS device_id,d.name AS device_name,f.id AS farm_id,f.name AS farm_name,g."group" AS device_group,m.id AS model_id,m.name AS model_name,m.device_type,t.name AS table_name,d.protocol,d.ip,d.port,d.enabled,a.target_net_id,a.twincat_version,a.route_auto_add,a.notification_interval_ms,a.notification_trigger,b.slave_id,b.word_order,b.read_merge_max_gap,b.read_plan_cache_size,e.k,e.w,e.t0_ms,e.t1_ms,e.t2_ms,e.t3_ms,d.description FROM inst_device d JOIN dev_farm f ON f.id=d.farm_id JOIN dev_group g ON g."group"=d."group" JOIN dev_model m ON m.id=d.model_id JOIN pt_table t ON t.name=m.point_table_name LEFT JOIN inst_dev_ext_ads a ON a.device_id=d.id AND d.protocol='ads' LEFT JOIN inst_dev_ext_modbus b ON b.device_id=d.id AND d.protocol='modbus' LEFT JOIN inst_dev_ext_iec104 e ON e.device_id=d.id AND d.protocol='iec104';
```

#### `inst_sink_view`

```sql
CREATE VIEW inst_sink_view AS SELECT s.id AS sink_id,s.target_type,s.hostname,s.ip,s.port,s.enabled,k.bootstrap_servers,k.topic,k.acks,k.enable_idempotence,k.write_timeout_ms AS kafka_write_timeout_ms,k.key_field,k.business_duplicate_policy,k.dedup_identity_fields,r.db_index,r.key_prefix,r.write_timeout_ms AS redis_write_timeout_ms,g.gateway_id,g.write_timeout_ms AS gateway_write_timeout_ms,g.lease_ms,g.max_batch_size,b.unit_id,b.register_start,b.value_encoding,b.quality_register_start,b.quality_encoding,b.quality_codes,b.write_timeout_ms AS modbus_write_timeout_ms,s.description FROM inst_sink s LEFT JOIN inst_sink_ext_kafka k ON k.sink_id=s.id AND s.target_type='kafka' LEFT JOIN inst_sink_ext_redis r ON r.sink_id=s.id AND s.target_type='redis' LEFT JOIN inst_sink_ext_gateway g ON g.sink_id=s.id AND s.target_type='gateway' LEFT JOIN inst_sink_ext_modbus b ON b.sink_id=s.id AND s.target_type='modbus_tcp';
```

#### `pt_table_view`

```sql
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
```

#### `task_collector_view`

```sql
CREATE VIEW task_collector_view AS
SELECT t.id AS task_id,t.name AS task_name,t.collector_id,c.hostname AS collector_hostname,
 t.farm_id,t.device_group,t.point_group,t.interval_ms,t.enabled,
 (SELECT COUNT(*) FROM inst_device d WHERE d.farm_id=t.farm_id AND d."group"=t.device_group AND d.enabled=1) AS enabled_device_count,
 t.description FROM task_collector t JOIN serv_collector c ON c.id=t.collector_id;
```

#### `task_delivery_view`

```sql
CREATE VIEW task_delivery_view AS
SELECT t.id AS task_id,t.name AS task_name,t.sink_service_id,t.collector_id,t.device_group,t.point_group,
 t.sink_id,s.target_type,s.hostname AS sink_hostname,s.ip AS sink_ip,s.port AS sink_port,
 t.data_level,t.delivery_mode,t.policy,t.period_ms,t.enabled,t.description,
 (SELECT COUNT(*) FROM inst_device d WHERE d."group"=t.device_group AND d.enabled=1) AS enabled_device_count,
 (SELECT COUNT(*) FROM inst_device d JOIN dev_model m ON m.id=d.model_id JOIN pt_member p ON p.table_name=m.point_table_name JOIN pt_point_group g ON g.point_name=p.point_name AND g.point_set_id=p.point_set_id WHERE d."group"=t.device_group AND d.enabled=1 AND g."group"=t.point_group) AS selected_point_count
FROM task_delivery t JOIN inst_sink s ON s.id=t.sink_id;
```

### 11.2.3 显式索引

### 11.2.4 触发器

#### `delivery_insert_guard`

```sql
CREATE TRIGGER delivery_insert_guard BEFORE INSERT ON task_delivery WHEN NEW.enabled=1 BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device d JOIN dev_model mo ON mo.id=d.model_id JOIN pt_member m ON m.table_name=mo.point_table_name JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point_group pg ON pg.point_name=p.name AND pg.point_set_id=p.set_id WHERE d."group"=NEW.device_group AND d.enabled=1 AND pg."group"=NEW.point_group) THEN RAISE(ABORT,'delivery group selects no enabled device points') END; END;
```

#### `delivery_update_guard`

```sql
CREATE TRIGGER delivery_update_guard BEFORE UPDATE ON task_delivery WHEN NEW.enabled=1 BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device d JOIN dev_model mo ON mo.id=d.model_id JOIN pt_member m ON m.table_name=mo.point_table_name JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point_group pg ON pg.point_name=p.name AND pg.point_set_id=p.set_id WHERE d."group"=NEW.device_group AND d.enabled=1 AND pg."group"=NEW.point_group) THEN RAISE(ABORT,'delivery group selects no enabled device points') END; END;
```

#### `dev_model_update_guard`

```sql
CREATE TRIGGER dev_model_update_guard BEFORE UPDATE OF point_table_name ON dev_model
 WHEN EXISTS(SELECT 1 FROM inst_device WHERE model_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'model referenced by device'); END;
```

#### `inst_dev_ext_ads_insert_guard`

```sql
CREATE TRIGGER inst_dev_ext_ads_insert_guard BEFORE INSERT ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
```

#### `inst_dev_ext_ads_update_guard`

```sql
CREATE TRIGGER inst_dev_ext_ads_update_guard BEFORE UPDATE ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
```

#### `inst_dev_ext_iec104_insert_guard`

```sql
CREATE TRIGGER inst_dev_ext_iec104_insert_guard BEFORE INSERT ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
```

#### `inst_dev_ext_iec104_update_guard`

```sql
CREATE TRIGGER inst_dev_ext_iec104_update_guard BEFORE UPDATE ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
```

#### `inst_dev_ext_modbus_insert_guard`

```sql
CREATE TRIGGER inst_dev_ext_modbus_insert_guard BEFORE INSERT ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
```

#### `inst_dev_ext_modbus_update_guard`

```sql
CREATE TRIGGER inst_dev_ext_modbus_update_guard BEFORE UPDATE ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
```

#### `inst_device_insert_guard`

```sql
CREATE TRIGGER inst_device_insert_guard BEFORE INSERT ON inst_device BEGIN
 SELECT CASE WHEN NOT EXISTS (
  SELECT 1 FROM dev_model m JOIN pt_table t
  ON t.name=m.point_table_name
  WHERE m.id=NEW.model_id AND t.protocol=NEW.protocol
 ) THEN RAISE(ABORT,'device protocol must equal model point table protocol') END;
END;
```

#### `inst_device_update_guard`

```sql
CREATE TRIGGER inst_device_update_guard BEFORE UPDATE OF model_id,protocol ON inst_device BEGIN
 SELECT CASE WHEN NOT EXISTS (
  SELECT 1 FROM dev_model m JOIN pt_table t
  ON t.name=m.point_table_name
  WHERE m.id=NEW.model_id AND t.protocol=NEW.protocol
 ) THEN RAISE(ABORT,'device protocol must equal model point table protocol') END;
 SELECT CASE WHEN NEW.protocol!=OLD.protocol AND (
  EXISTS(SELECT 1 FROM "inst_dev_ext_ads" WHERE device_id=OLD.id) OR
  EXISTS(SELECT 1 FROM "inst_dev_ext_modbus" WHERE device_id=OLD.id) OR
  EXISTS(SELECT 1 FROM "inst_dev_ext_iec104" WHERE device_id=OLD.id))
 THEN RAISE(ABORT,'device extension exists') END;
END;
```

#### `inst_sink_ext_gateway_insert_guard`

```sql
CREATE TRIGGER inst_sink_ext_gateway_insert_guard BEFORE INSERT ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
```

#### `inst_sink_ext_gateway_update_guard`

```sql
CREATE TRIGGER inst_sink_ext_gateway_update_guard BEFORE UPDATE ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
```

#### `inst_sink_ext_kafka_insert_guard`

```sql
CREATE TRIGGER inst_sink_ext_kafka_insert_guard BEFORE INSERT ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
```

#### `inst_sink_ext_kafka_update_guard`

```sql
CREATE TRIGGER inst_sink_ext_kafka_update_guard BEFORE UPDATE ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
```

#### `inst_sink_ext_modbus_insert_guard`

```sql
CREATE TRIGGER inst_sink_ext_modbus_insert_guard BEFORE INSERT ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
```

#### `inst_sink_ext_modbus_update_guard`

```sql
CREATE TRIGGER inst_sink_ext_modbus_update_guard BEFORE UPDATE ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
```

#### `inst_sink_ext_redis_insert_guard`

```sql
CREATE TRIGGER inst_sink_ext_redis_insert_guard BEFORE INSERT ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
```

#### `inst_sink_ext_redis_update_guard`

```sql
CREATE TRIGGER inst_sink_ext_redis_update_guard BEFORE UPDATE ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
```

#### `inst_sink_kind_guard`

```sql
CREATE TRIGGER inst_sink_kind_guard BEFORE UPDATE OF target_type ON inst_sink
 WHEN NEW.target_type!=OLD.target_type
 BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM "inst_sink_ext_kafka" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_redis" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_gateway" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_modbus" WHERE sink_id=OLD.id)
 THEN RAISE(ABORT,'sink extension exists') END; END;
```

#### `meta_protocol_dtype_guard`

```sql
CREATE TRIGGER meta_protocol_dtype_guard BEFORE UPDATE ON "meta_protocol_datatype" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE protocol=OLD.protocol AND raw_dtype=OLD.raw_dtype) THEN RAISE(ABORT,'referenced protocol dtype') END;END;
```

#### `meta_unit_update_guard`

```sql
CREATE TRIGGER meta_unit_update_guard BEFORE UPDATE OF quantity,symbol,scale_to_base,offset_to_base,unit ON "meta_unit" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE raw_unit=OLD.unit) OR EXISTS(SELECT 1 FROM pt_business_point WHERE unit=OLD.unit) OR EXISTS(SELECT 1 FROM "meta_quantity" WHERE base_unit=OLD.unit) THEN RAISE(ABORT,'referenced Unit') END;END;
```

#### `pt_business_point_update_guard`

```sql
CREATE TRIGGER pt_business_point_update_guard BEFORE UPDATE OF dtype,unit,name ON pt_business_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE business_point_name=OLD.name) THEN RAISE(ABORT,'referenced BusinessPoint') END;END;
```

#### `pt_member_ads_guard`

```sql
CREATE TRIGGER pt_member_ads_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='ads' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_ads" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing ADS extension'); END;
```

#### `pt_member_extension_update_guard`

```sql
CREATE TRIGGER pt_member_extension_update_guard BEFORE UPDATE ON pt_member BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_point p WHERE p.name=NEW.point_name AND p.set_id=NEW.point_set_id AND ((p.protocol='ads' AND EXISTS(SELECT 1 FROM "pt_point_ext_ads" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='modbus' AND EXISTS(SELECT 1 FROM "pt_point_ext_modbus" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='iec104' AND EXISTS(SELECT 1 FROM "pt_point_ext_iec104" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)))) THEN RAISE(ABORT,'missing protocol extension') END; END;
```

#### `pt_member_iec_guard`

```sql
CREATE TRIGGER pt_member_iec_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='iec104' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_iec104" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing IEC104 extension'); END;
```

#### `pt_member_insert_guard`

```sql
CREATE TRIGGER pt_member_insert_guard BEFORE INSERT ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name) THEN RAISE(ABORT,'duplicate business point in table') END;
END;
```

#### `pt_member_modbus_guard`

```sql
CREATE TRIGGER pt_member_modbus_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='modbus' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_modbus" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing Modbus extension'); END;
```

#### `pt_member_update_guard`

```sql
CREATE TRIGGER pt_member_update_guard BEFORE UPDATE ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name AND m.rowid<>OLD.rowid) THEN RAISE(ABORT,'duplicate business point in table') END;
END;
```

#### `pt_point_delete_guard`

```sql
CREATE TRIGGER pt_point_delete_guard BEFORE DELETE ON pt_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member WHERE point_name=OLD.name AND point_set_id=OLD.set_id) THEN RAISE(ABORT,'referenced Point') END;END;
```

#### `pt_point_ext_ads_guard`

```sql
CREATE TRIGGER pt_point_ext_ads_guard BEFORE INSERT ON "pt_point_ext_ads" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong ADS protocol');END;
```

#### `pt_point_ext_ads_protect_delete`

```sql
CREATE TRIGGER pt_point_ext_ads_protect_delete BEFORE DELETE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
```

#### `pt_point_ext_ads_protect_update`

```sql
CREATE TRIGGER pt_point_ext_ads_protect_update BEFORE UPDATE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
```

#### `pt_point_ext_ads_update_protocol_guard`

```sql
CREATE TRIGGER pt_point_ext_ads_update_protocol_guard BEFORE UPDATE ON pt_point_ext_ads WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
```

#### `pt_point_ext_iec104_guard`

```sql
CREATE TRIGGER pt_point_ext_iec104_guard BEFORE INSERT ON "pt_point_ext_iec104" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong IEC104 protocol');END;
```

#### `pt_point_ext_iec104_protect_delete`

```sql
CREATE TRIGGER pt_point_ext_iec104_protect_delete BEFORE DELETE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
```

#### `pt_point_ext_iec104_protect_update`

```sql
CREATE TRIGGER pt_point_ext_iec104_protect_update BEFORE UPDATE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
```

#### `pt_point_ext_iec104_update_protocol_guard`

```sql
CREATE TRIGGER pt_point_ext_iec104_update_protocol_guard BEFORE UPDATE ON pt_point_ext_iec104 WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
```

#### `pt_point_ext_modbus_guard`

```sql
CREATE TRIGGER pt_point_ext_modbus_guard BEFORE INSERT ON "pt_point_ext_modbus" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong Modbus protocol');END;
```

#### `pt_point_ext_modbus_protect_delete`

```sql
CREATE TRIGGER pt_point_ext_modbus_protect_delete BEFORE DELETE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
```

#### `pt_point_ext_modbus_protect_update`

```sql
CREATE TRIGGER pt_point_ext_modbus_protect_update BEFORE UPDATE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
```

#### `pt_point_ext_modbus_update_protocol_guard`

```sql
CREATE TRIGGER pt_point_ext_modbus_update_protocol_guard BEFORE UPDATE ON pt_point_ext_modbus WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
```

#### `pt_point_update_guard`

```sql
CREATE TRIGGER pt_point_update_guard BEFORE UPDATE OF name,set_id,protocol,raw_dtype,business_point_name,raw_unit,scale,offset,description ON pt_point BEGIN SELECT RAISE(ABORT,'Point immutable'); END;
```

#### `pt_table_protocol_guard`

```sql
CREATE TRIGGER pt_table_protocol_guard BEFORE UPDATE OF protocol ON pt_table WHEN NEW.protocol<>OLD.protocol AND (EXISTS(SELECT 1 FROM pt_member WHERE table_name=OLD.name) OR EXISTS(SELECT 1 FROM dev_model WHERE point_table_name=OLD.name)) BEGIN SELECT RAISE(ABORT,'referenced PointTable protocol'); END;
```

#### `serv_commander_nats_urls_insert_guard`

```sql
CREATE TRIGGER serv_commander_nats_urls_insert_guard BEFORE INSERT ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.audit_nats_servers) j WHERE j.type!='text' OR j.value NOT LIKE 'nats://%') OR (SELECT count(*) FROM json_each(NEW.audit_nats_servers))!=(SELECT count(DISTINCT value) FROM json_each(NEW.audit_nats_servers))
BEGIN SELECT RAISE(ABORT, 'serv_commander: nats_urls'); END;
```

#### `serv_commander_nats_urls_update_guard`

```sql
CREATE TRIGGER serv_commander_nats_urls_update_guard BEFORE UPDATE ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.audit_nats_servers) j WHERE j.type!='text' OR j.value NOT LIKE 'nats://%') OR (SELECT count(*) FROM json_each(NEW.audit_nats_servers))!=(SELECT count(DISTINCT value) FROM json_each(NEW.audit_nats_servers))
BEGIN SELECT RAISE(ABORT, 'serv_commander: nats_urls'); END;
```

#### `serv_commander_simulation_targets_insert_guard`

```sql
CREATE TRIGGER serv_commander_simulation_targets_insert_guard BEFORE INSERT ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.simulation_targets) j WHERE j.type!='object' OR NOT EXISTS(SELECT 1 FROM inst_device d WHERE d.id=json_extract(j.value,'$.device_id') AND d.farm_id=NEW.farm_id) OR coalesce(json_type(j.value,'$.gateway_service_id'),'')!='text' OR coalesce(json_type(j.value,'$.server_id'),'')!='text') OR (SELECT count(*) FROM json_each(NEW.simulation_targets))!=(SELECT count(DISTINCT json_extract(value,'$.device_id')) FROM json_each(NEW.simulation_targets))
BEGIN SELECT RAISE(ABORT, 'serv_commander: simulation_targets'); END;
```

#### `serv_commander_simulation_targets_update_guard`

```sql
CREATE TRIGGER serv_commander_simulation_targets_update_guard BEFORE UPDATE ON serv_commander
WHEN EXISTS(SELECT 1 FROM json_each(NEW.simulation_targets) j WHERE j.type!='object' OR NOT EXISTS(SELECT 1 FROM inst_device d WHERE d.id=json_extract(j.value,'$.device_id') AND d.farm_id=NEW.farm_id) OR coalesce(json_type(j.value,'$.gateway_service_id'),'')!='text' OR coalesce(json_type(j.value,'$.server_id'),'')!='text') OR (SELECT count(*) FROM json_each(NEW.simulation_targets))!=(SELECT count(DISTINCT json_extract(value,'$.device_id')) FROM json_each(NEW.simulation_targets))
BEGIN SELECT RAISE(ABORT, 'serv_commander: simulation_targets'); END;
```

#### `serv_data_generator_model_parameters_insert_guard`

```sql
CREATE TRIGGER serv_data_generator_model_parameters_insert_guard BEFORE INSERT ON serv_data_generator
WHEN EXISTS(SELECT 1 FROM json_each(NEW.model_parameters) j WHERE j.type!='object' OR NOT EXISTS(SELECT 1 FROM dev_model m WHERE m.id=j.key) OR coalesce(json_type(j.value,'$.parameters'),'')!='object') OR (SELECT count(*) FROM json_each(NEW.model_parameters))!=(SELECT count(DISTINCT key) FROM json_each(NEW.model_parameters))
BEGIN SELECT RAISE(ABORT, 'serv_data_generator: model_parameters'); END;
```

#### `serv_data_generator_model_parameters_update_guard`

```sql
CREATE TRIGGER serv_data_generator_model_parameters_update_guard BEFORE UPDATE ON serv_data_generator
WHEN EXISTS(SELECT 1 FROM json_each(NEW.model_parameters) j WHERE j.type!='object' OR NOT EXISTS(SELECT 1 FROM dev_model m WHERE m.id=j.key) OR coalesce(json_type(j.value,'$.parameters'),'')!='object') OR (SELECT count(*) FROM json_each(NEW.model_parameters))!=(SELECT count(DISTINCT key) FROM json_each(NEW.model_parameters))
BEGIN SELECT RAISE(ABORT, 'serv_data_generator: model_parameters'); END;
```

#### `serv_data_generator_scenarios_insert_guard`

```sql
CREATE TRIGGER serv_data_generator_scenarios_insert_guard BEFORE INSERT ON serv_data_generator
WHEN EXISTS(SELECT 1 FROM json_each(NEW.scenarios) j WHERE j.type!='object' OR coalesce(json_type(j.value,'$.id'),'')!='text' OR length(trim(json_extract(j.value,'$.id')))=0 OR coalesce(json_type(j.value,'$.source'),'')!='object' OR coalesce(json_extract(j.value,'$.source.kind'),'') NOT IN('simulation','replay') OR coalesce(json_type(j.value,'$.devices'),'')!='array' OR coalesce(json_type(j.value,'$.gateways'),'')!='array' OR EXISTS(SELECT 1 FROM json_each(j.value,'$.devices') k WHERE NOT EXISTS(SELECT 1 FROM inst_device d WHERE d.id=json_extract(k.value,'$.device_id') AND d.farm_id=NEW.farm_id))) OR (SELECT count(*) FROM json_each(NEW.scenarios))!=(SELECT count(DISTINCT json_extract(value,'$.id')) FROM json_each(NEW.scenarios))
BEGIN SELECT RAISE(ABORT, 'serv_data_generator: scenarios'); END;
```

#### `serv_data_generator_scenarios_update_guard`

```sql
CREATE TRIGGER serv_data_generator_scenarios_update_guard BEFORE UPDATE ON serv_data_generator
WHEN EXISTS(SELECT 1 FROM json_each(NEW.scenarios) j WHERE j.type!='object' OR coalesce(json_type(j.value,'$.id'),'')!='text' OR length(trim(json_extract(j.value,'$.id')))=0 OR coalesce(json_type(j.value,'$.source'),'')!='object' OR coalesce(json_extract(j.value,'$.source.kind'),'') NOT IN('simulation','replay') OR coalesce(json_type(j.value,'$.devices'),'')!='array' OR coalesce(json_type(j.value,'$.gateways'),'')!='array' OR EXISTS(SELECT 1 FROM json_each(j.value,'$.devices') k WHERE NOT EXISTS(SELECT 1 FROM inst_device d WHERE d.id=json_extract(k.value,'$.device_id') AND d.farm_id=NEW.farm_id))) OR (SELECT count(*) FROM json_each(NEW.scenarios))!=(SELECT count(DISTINCT json_extract(value,'$.id')) FROM json_each(NEW.scenarios))
BEGIN SELECT RAISE(ABORT, 'serv_data_generator: scenarios'); END;
```

#### `serv_gateway_servers_insert_guard`

```sql
CREATE TRIGGER serv_gateway_servers_insert_guard BEFORE INSERT ON serv_gateway
WHEN EXISTS(SELECT 1 FROM json_each(NEW.servers) j WHERE j.type!='object' OR coalesce(json_type(j.value,'$.server_id'),'')!='text' OR length(trim(json_extract(j.value,'$.server_id')))=0 OR NOT EXISTS(SELECT 1 FROM inst_device d WHERE d.id=json_extract(j.value,'$.device_id') AND d.farm_id=NEW.farm_id) OR coalesce(json_type(j.value,'$.listen_host'),'')!='text' OR length(trim(json_extract(j.value,'$.listen_host')))=0 OR coalesce(json_type(j.value,'$.listen_port'),'')!='integer' OR json_extract(j.value,'$.listen_port') NOT BETWEEN 1 AND 65535 OR coalesce(json_extract(j.value,'$.desired_state'),'') NOT IN ('START','STOP') OR coalesce(json_type(j.value,'$.control'),'')!='object') OR (SELECT count(*) FROM json_each(NEW.servers))!=(SELECT count(DISTINCT json_extract(value,'$.server_id')) FROM json_each(NEW.servers))
BEGIN SELECT RAISE(ABORT, 'serv_gateway: servers'); END;
```

#### `serv_gateway_servers_update_guard`

```sql
CREATE TRIGGER serv_gateway_servers_update_guard BEFORE UPDATE ON serv_gateway
WHEN EXISTS(SELECT 1 FROM json_each(NEW.servers) j WHERE j.type!='object' OR coalesce(json_type(j.value,'$.server_id'),'')!='text' OR length(trim(json_extract(j.value,'$.server_id')))=0 OR NOT EXISTS(SELECT 1 FROM inst_device d WHERE d.id=json_extract(j.value,'$.device_id') AND d.farm_id=NEW.farm_id) OR coalesce(json_type(j.value,'$.listen_host'),'')!='text' OR length(trim(json_extract(j.value,'$.listen_host')))=0 OR coalesce(json_type(j.value,'$.listen_port'),'')!='integer' OR json_extract(j.value,'$.listen_port') NOT BETWEEN 1 AND 65535 OR coalesce(json_extract(j.value,'$.desired_state'),'') NOT IN ('START','STOP') OR coalesce(json_type(j.value,'$.control'),'')!='object') OR (SELECT count(*) FROM json_each(NEW.servers))!=(SELECT count(DISTINCT json_extract(value,'$.server_id')) FROM json_each(NEW.servers))
BEGIN SELECT RAISE(ABORT, 'serv_gateway: servers'); END;
```

#### `serv_storage_farm_ids_insert_guard`

```sql
CREATE TRIGGER serv_storage_farm_ids_insert_guard BEFORE INSERT ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.farm_ids) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM dev_farm f WHERE f.id=j.value)) OR (SELECT count(*) FROM json_each(NEW.farm_ids))!=(SELECT count(DISTINCT value) FROM json_each(NEW.farm_ids))
BEGIN SELECT RAISE(ABORT, 'serv_storage: farm_ids'); END;
```

#### `serv_storage_farm_ids_update_guard`

```sql
CREATE TRIGGER serv_storage_farm_ids_update_guard BEFORE UPDATE ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.farm_ids) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM dev_farm f WHERE f.id=j.value)) OR (SELECT count(*) FROM json_each(NEW.farm_ids))!=(SELECT count(DISTINCT value) FROM json_each(NEW.farm_ids))
BEGIN SELECT RAISE(ABORT, 'serv_storage: farm_ids'); END;
```

#### `serv_storage_type_mapping_insert_guard`

```sql
CREATE TRIGGER serv_storage_type_mapping_insert_guard BEFORE INSERT ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;
```

#### `serv_storage_type_mapping_update_guard`

```sql
CREATE TRIGGER serv_storage_type_mapping_update_guard BEFORE UPDATE ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;
```

#### `task_collector_scope_insert`

```sql
CREATE TRIGGER task_collector_scope_insert BEFORE INSERT ON task_collector BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device d WHERE d.farm_id=NEW.farm_id AND d."group"=NEW.device_group) THEN RAISE(ABORT,'task collector group has no devices in farm') END;
 SELECT CASE WHEN (SELECT farm_id FROM serv_collector WHERE id=NEW.collector_id)!=NEW.farm_id THEN RAISE(ABORT,'task collector farm mismatch') END;
END;
```

#### `task_collector_scope_update`

```sql
CREATE TRIGGER task_collector_scope_update BEFORE UPDATE ON task_collector BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device d WHERE d.farm_id=NEW.farm_id AND d."group"=NEW.device_group) THEN RAISE(ABORT,'task collector group has no devices in farm') END;
 SELECT CASE WHEN (SELECT farm_id FROM serv_collector WHERE id=NEW.collector_id)!=NEW.farm_id THEN RAISE(ABORT,'task collector farm mismatch') END;
END;
```

#### `task_delivery_consistency_insert`

```sql
CREATE TRIGGER task_delivery_consistency_insert BEFORE INSERT ON task_delivery BEGIN
 SELECT CASE WHEN (SELECT farm_id FROM serv_collector WHERE id=NEW.collector_id)!=(SELECT farm_id FROM serv_sink WHERE id=NEW.sink_service_id) THEN RAISE(ABORT,'collector/sink farm mismatch') END;
 SELECT CASE WHEN (SELECT delivery_mode FROM serv_collector WHERE id=NEW.collector_id)!=NEW.delivery_mode THEN RAISE(ABORT,'collector/delivery mode mismatch') END;
 SELECT CASE WHEN (SELECT broker_id FROM serv_collector WHERE id=NEW.collector_id)!=(SELECT broker_id FROM serv_sink WHERE id=NEW.sink_service_id) THEN RAISE(ABORT,'broker mismatch') END;
END;
```

#### `task_delivery_consistency_update`

```sql
CREATE TRIGGER task_delivery_consistency_update BEFORE UPDATE ON task_delivery BEGIN
 SELECT CASE WHEN (SELECT farm_id FROM serv_collector WHERE id=NEW.collector_id)!=(SELECT farm_id FROM serv_sink WHERE id=NEW.sink_service_id) THEN RAISE(ABORT,'collector/sink farm mismatch') END;
 SELECT CASE WHEN (SELECT delivery_mode FROM serv_collector WHERE id=NEW.collector_id)!=NEW.delivery_mode THEN RAISE(ABORT,'collector/delivery mode mismatch') END;
 SELECT CASE WHEN (SELECT broker_id FROM serv_collector WHERE id=NEW.collector_id)!=(SELECT broker_id FROM serv_sink WHERE id=NEW.sink_service_id) THEN RAISE(ABORT,'broker mismatch') END;
END;
```

