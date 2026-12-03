<h1 class="title">CLI 软件设计</h1>

<p class="subtitle">v1_68 · 20261203 · 20261127 实现契约与验收状态校核</p>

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
3. [CLI 角色和操作需求](#3-cli-角色和操作需求)
4. [统一 Docker/Compose 拓扑](#4-统一-dockercompose-拓扑)
5. [业务部署选择与一键启动](#5-业务部署选择与一键启动)
6. [当前配置管理](#6-当前配置管理)
7. [业务 Reload 与实际状态](#7-业务-reload-与实际状态)
8. [CLI 运行模式和引导](#8-cli-运行模式和引导)
9. [运行依赖与错误](#9-运行依赖与错误)
10. [命令语法与输出](#10-命令语法与输出)
11. [安全与容器管理](#11-安全与容器管理)
12. [命令状态与异常返回](#12-命令状态与异常返回)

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

CLI 是一个独立运行的 wind-hub 容器角色，以 deploy/cli.yaml 引导，提供 Docker/Compose 业务容器操作、当前 Configuration 资源查询和 CRUD、业务模块显式 Reload 以及 Info/Status 诊断。所有 Configuration 源表、View、写入和数据库文件管理 RPC 均由 CLI 使用 `WIND_HUB_CONFIGURATION_ADMIN_TOKEN` 管理员 Bearer 鉴权；普通业务 RuntimeConfig 查询不携带该令牌。CLI 可以在 Configuration 不可达时独立启动，但不能在没有当前配置时初始化新的业务任务。

Configuration 的容器生命周期由运维独立管理，CLI 永远不能启动、停止、重建或升级 Configuration。所有业务模块使用相同 OCI 镜像、同一份 deploy/compose.yaml 和两个 Bootstrap 参数（SERVICE_ID、CONFIGURATION_ENDPOINT）。CLI 的一键部署仅选择 Compose 内实际存在的业务模块，不使用另一份部署清单或业务 YAML。

RPC 的唯一规范为 Contracts，当前业务配置与数据库管理归 Configuration，部署目录和 Ubuntu 安装规范归容器化部署系统设计，业务执行行为由各业务 Service 拥有。

---

# 3. CLI 角色和操作需求

CLI 是独立运行的 wind-hub 容器角色，使用 `deploy/cli.yaml` 引导，允许在 Configuration 不可达时打开 CLI 交互和查看本地 Docker 状态。CLI 管理当前 SQLite 配置和**业务容器**、显式业务 Reload；Configuration 容器的创建、启动、重建、升级与停止仅由运维独立执行。

| 操作域 | 命令族 | 对象 |
|---|---|---|
| 部署环境 | `deploy validate/plan` | 唯一 Compose 语法校验、当前定义的业务 Service 集合；实际启动前验证 Configuration RuntimeConfig |
| 容器运行 | `deploy up <services>`、`deploy up --all`、`deploy status`、`deploy down --yes` | 仅受管业务容器；internal 中间件由独立运维 Project 管理 |
| 当前配置 | `config view/views/get/list/update --request JSON` | Configuration 的只读业务 View、源表及原子 UpdateResources |
| 数据库文件 | `config db-info/check/export/restore` | Configuration 数据库 RPC；Restore 需要 `--yes` |
| 业务运行 | `service info/status/reload`、`service compose` | Common、ServiceConfigControl 与受限 Compose 操作 |
| 业务操作 | 原有 Collector/Commander/Storage/Gateway/DG 操作 | 各自业务 RPC |

# 4. 统一 Docker/Compose 拓扑

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  U["运维"] --> CLI["CLI 容器"]
  CLI -->|"Docker API/Compose 业务操作"| D["Docker Engine"]
  D --> B["业务 Service 容器"]
  CLI -->|"View/CRUD"| C["Configuration 容器（独立）"]
  CLI -->|"Info/Status/Reload"| B
  B -->|"GetServiceRuntimeConfig"| C
```

<p class="figure-caption">图 4-1 CLI 管理与配置访问边界</p>

全部 wind-hub 容器使用同一个 OCI 镜像版本，按 ENTRYPOINT 选择角色；唯一权威 `deploy/compose.yaml` 列出全部角色，由服务名选择和注释裁剪。Configuration 独立 Docker project，业务模块可由手动 Docker/Compose 或 CLI 启动，两个方式传相同的 SERVICE_ID、CONFIGURATION_ENDPOINT、网络与卷。不同管理员不可并发编辑同一 Docker project。

# 5. 业务部署选择与一键启动

`deploy up --all` 表示**唯一 Compose 文件中实际定义且未被注释的所有业务 Service 实例**，排除 Configuration、CLI 自身和基础设施；可选仿真容器通过注释裁剪或由运维显式选择；不能根据 Farm/Service/Task enabled 任意创建或删除容器。有效 enabled 决定容器启动后业务 Task 是否运行，Docker Running、任务 READY、配置 enabled 三类状态分开显示。

Service 选择必须以当前 Compose 中的 Service ID/角色和 Configuration 已存在资源匹配；拒绝未知身份或 Compose 名称冲突。CLI 对所选服务先运行 `docker compose config --quiet`，解析完整 Compose 环境参数，检查 Configuration READY，并核实每个 `SERVICE_ID` 对应现行类型化 `GetServiceRuntimeConfig`；网络、镜像和卷的实际创建或连接由 Docker/Compose 执行，并据真实运行结果报告失败。CLI `deploy down` 只清理同一业务 Project 的受管容器，不删除独立 Configuration 容器或 SQLite 卷，也不删除 external 中间件。

# 6. 当前配置管理

CLI 的 `config view get/list` 通过 ViewType 调用 `GetResource/ListResources` 读取当前只读业务 View；`config resource get/list` 通过 ResourceType 调用 `GetSourceResource/ListSourceResources` 读取规范化源表，再用 `UpdateResources` 执行一次事务中的 Create/Update/Delete/SetEnabled，并带 `expected_revision` CAS 和 request_id。SQLite 成功提交只意味着权威配置变化，不代表所有在线业务模块已生效；按当前任务引用和 Service 关联展示可能受到影响的业务 Service，但不自动 Reload。PointTable 业务版本与 SQLite Schema 版本不是配置发布版本；用户只能看到一套当前配置。

Config Service 的 `ExportDatabase` 返回一致性 SQLite 文件，`RestoreDatabase` 接收经校验的 SQLite 文件并替换当前库。CLI 不将文件恢复和业务 Service Reload 隐式串联，不对配置服务执行 Reload。SQLite 是唯一持久配置权威，CLI 不保存业务配置备份目录或历史配置 Repository（用户通过 ExportDatabase 保存的数据库文件不属于运行配置快照）。

# 7. 业务 Reload 与实际状态

`service reload <id>` 只调用该业务模块的 `ServiceConfigControl.ReloadConfig`。返回 APPLIED、UNCHANGED、FAILED、RESTART_REQUIRED；不可热切换时 CLI 明确提示独立容器重启，不能自动借 reload 触发 Docker 重建。返回新/旧 config_revision/hash 均指**当前已生效**数据；要区分数据库刚提交的 revision 与目标业务模块实际生效 revision。

`service info` 展示 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id；`service status` 展示 Docker/Compose 进程状态、Common runtime_state、health、dependencies、当前生效 revision/hash、loaded_at 和最近 Reload。若业务容器冷启动失败而 Common 尚未监听，使用 Docker ps/logs/inspect 定位失败，不能凭空返回业务 status。

# 8. CLI 运行模式和引导

CLI 只有一份 Typer 命令注册表及解析实现，同时支持交互式 Shell 和单命令执行。当 `wind-hub` 不带参数且 stdin/stdout 均为 TTY 时进入交互 Shell；带子命令时执行一次后退出；非 TTY 无参数时输出标准帮助而非阻塞在输入循环。Docker 的 CLI 角色通过独立镜像组合入口 `windhub_entrypoint` 分发，业务角色不得由 CLI 包直接引入业务进程模块。

交互 Shell 显示 `wind-hub> `，支持 `help`、`help config`、`help config update` 与各命令固有 `--help`；所有帮助从 Typer 注册命令实时生成，参数、必填项和默认行为不维护第二份清单。支持 Tab 按层级补全已注册的命令/子命令、当前会话方向键历史、`exit`/`quit`/`Ctrl+D` 退出、`Ctrl+C` 中断当前输入。交互命令使用 `shlex` 安全拆词并调用同一 Typer 应用，不调用操作系统 Shell，不解释管道、重定向或扩展表达式，解析/执行失败不退出交互会话。历史仅保存当前进程内存，不持久写入令牌。

示例：

```text
$ wind-hub
wind-hub> help
wind-hub> help config
wind-hub> help config update
wind-hub> config db-info
wind-hub> deploy status
wind-hub> exit

$ wind-hub config db-info
$ wind-hub config update --help
```

# 9. 运行依赖与错误

CLI 在没有 Configuration 时仍可执行 `deploy plan`（读取唯一 Compose 与邻接 `.env`）及 `deploy validate`（Docker Compose 语法校验），但涉及当前业务配置、冷启动或 Reload 时必须报告 Configuration UNAVAILABLE。启用的业务 Task 决定外部中间件与工业设备要求；内部中间件受当前部署选择控制，external 连接不由 CLI 创建/删除。Docker 命令超时或返回 UNKNOWN 时重新查询真实资源状态，不盲目重复创建。

# 10. 命令语法与输出

```text
wind-hub deploy validate
wind-hub deploy plan
wind-hub deploy up collector-realtime sink
wind-hub deploy up --all
wind-hub deploy status
wind-hub deploy down --yes
wind-hub service info --endpoint collector-realtime:51060
wind-hub service status --endpoint collector-realtime:51060
wind-hub service reload commander-main --endpoint "$COMMANDER_ENDPOINT" --token-env WIND_HUB_COMMANDER_CLI_TOKEN
wind-hub config view --request ./get-view.json
wind-hub config get --request ./get-resource.json
wind-hub config update --request ./update-resources.json
wind-hub config db-info
wind-hub config export --output ./configuration.sqlite3
wind-hub config restore --source ./configuration.sqlite3 --yes
```

CLI 正常输出必须包括 Docker 操作结果、Configuration 配置事务结果及必要的业务 Service 实际状态，三者不合并成一个 success。任何 Configuration 生命周期命令（如 `deploy up configuration`）必须拒绝。

# 11. 安全与容器管理

Docker Socket 等同宿主高权限，不向通用业务容器挂载；CLI 不拥有任意 SQL 执行权。受控配置写入的跨 Farm、Sink Target、设备协议类型约束由 Configuration 原子检查；CLI 需要显示失败原因但不绕过验证。管理/业务 gRPC 只绑定可信 bridge，工业端点按目标 Gateway macvlan 地址配置；不将控制接口暴露公网。

# 12. 命令状态与异常返回

每个 CLI 子命令保留进程返回码、操作对象、时间、请求关联 ID；错误分为配置不可用、权限失败、资源不存在、Revision 冲突、Docker 对象归属冲突、超时、业务未 READY、Reload 无法热切换等。CLI 不在异常时自行修改 Configuration 的版本标识或重新发布旧目录配置。

# 13. 细化业务设计用例与验收

本表是正式测试覆盖分母的设计来源。每项至少有一个有效、可观察的测试映射；测试分类和环境约束依照总体设计第 9 章。不得由既有测试反向定义业务需求；性能与可靠性先实测建立负载、持续时间和能力基线；不强制预置未经实测验证的资源/时延阈值，安全不变量仍强制执行。

<p class="table-caption">表 13-1 业务用例及测试用例追溯与验收条件</p>

| 设计 UC | 关联 TC | 需求行为 | 前置/输入 | 执行事件 | 拒绝/异常分支 | 可观察验收谓词 | 环境前置 | 范围/目标 | 现有 pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| CLI-UC-001 | CLI-TC-001-01 | 配置维护 | CRUD/CAS | 执行配置 CRUD，并以旧 expected_revision 重放写请求 | CAS 冲突/非法资源必须拒绝且保留原值 | 读取当前 DB revision 与目标资源验证事务原子性 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CLI-UC-002 | CLI-TC-002-01 | 业务选择性部署 | 指定服务与 --all | 分别通过 --all 与显式服务集合执行容器启动 | 不能启动 Configuration，也不能依赖自动拉起外部服务 | 列出的业务容器/参数与实际 Docker 项目一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CLI-UC-003 | CLI-TC-003-01 | 显式 Reload | 变化/无变化/错误 | 执行配置更新后显式 Reload，有变化/无变化/拒绝重启各一次 | 失败不能改变已生效 hash，需重启不得伪装在线生效 | 四类返回语义和实际运行配置版本一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CLI-UC-004 | CLI-TC-004-01 | 运行状态诊断 | 依赖故障 | 人为断开依赖，以现有 CLI status/info 命令查询；深入 Diagnose 由 Common RPC 客户端独立验证 | Docker Running 不得被视为 READY | 运行态和诊断原因与独立连接检查一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CLI-UC-005 | CLI-TC-005-01 | 安全清理 | 受管及外部资源 | 删除选定受管业务服务并检查卷、网络与第三方进程 | 不得删除外部网络、Configuration、Vendor 或持久库 | 前后实际资源清单对账完全一致 | 隔离服务及固定配置；外部依赖按实际测试类型标记 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CLI-UC-006 | CLI-TC-006-01 | 配置数据库管理命令 | db-info/check/export/restore 与损坏归档 | 执行数据库管理子命令 | 坏版本、权限错误、校验失败不覆盖活动库 | 退出码、备份摘要与恢复结果可复核 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CLI-UC-007 | CLI-TC-007-01 | 业务操作命令集 | 选择性启动、停止、诊断与非法服务 | 执行 start/stop/status | 不得操作 Configuration 或非受管资源 | 实际容器集合与命令返回一致 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |
| CLI-UC-008 | CLI-TC-008-01 | Configuration 不可达 | 配置服务连接失败和超时；故障注入持续时间和恢复观察时长按用例配置并留存实测值（不预设任意 SLA） | 调用读取配置的 CLI 命令；记录故障注入起止时刻、检测时间、恢复时间与故障前中后数据 | 必须失败退出且不启动业务容器 | 错误码与日志可解释、无副作用；按用例适用的完整性、控制安全或资源释放不变量验收，恢复耗时形成基线 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`reliability` | 待 pytest 收集核实；未验证不得计覆盖 |
| CLI-UC-009 | CLI-TC-009-01 | 错误分类与进程退出码 | 参数、权限、网络、数据错误 | 触发各类失败命令 | 不得吞错或返回 0 | 退出码与错误类别稳定 | 隔离运行配置；必要真实依赖在执行前声明 | `module`/`functional` | 待 pytest 收集核实；未验证不得计覆盖 |

说明：这里定义正式设计用例与唯一 TC 身份；nodeid 一栏列为**未验证缺口**，不能把 ID 存在视为测试实现通过。每条 TC 需补独立正向/拒绝分支断言，收集成功后再绑定准确参数化 nodeid。

