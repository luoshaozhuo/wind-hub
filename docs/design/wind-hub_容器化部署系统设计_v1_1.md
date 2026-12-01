<h1 class="title">wind-hub 容器化部署系统设计</h1>

<p class="subtitle">v1_1 · 20261201</p>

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
2. [设计定位与交付范围](#2-设计定位与交付范围)
3. [系统需求与交付契约](#3-系统需求与交付契约)
4. [容器拓扑、生命周期与网络](#4-容器拓扑生命周期与网络)
5. [目录结构与完整发行物](#5-目录结构与完整发行物)
6. [单一 Compose 文件及全部模块参数](#6-单一-compose-文件及全部模块参数)
7. [Ubuntu 裸系统到全系统安装](#7-ubuntu-裸系统到全系统安装)
8. [运行配置、维护与安全](#8-运行配置维护与安全)
9. [数据备份、恢复、升级与移除](#9-数据备份恢复升级与移除)
10. [目录与配置源规范](#10-目录与配置源规范)
11. [发行完整性与部署验收约束](#11-发行完整性与部署验收约束)

---

# 1. 文档约定

本章是全文的固定排版与表达规范。文档修订、补充和派生版本均应遵守本章，不再根据个人习惯调整字体、字号、行距、图题、表题、公式或代码样式。

本文开头的 `<style>...</style>` 是 HTML `style` 元素，其中包含内部 CSS 样式表，本文简称为 **CSS 样式块**。第 1.1～1.4 节规定目标样式；CSS 样式块通过 `h1`、`h2`、`p`、`table`、`th`、`td`、`pre`、`code` 等选择器，将规范应用到 Markdown 渲染后生成的 HTML 元素。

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
5. 语法高亮统一采用表 1-2 的配色。Markdown 渲染器应使用 Highlight.js 或 Prism 可识别的语言标识；渲染器不支持高亮时，至少保留代码背景色和普通代码文字颜色。

<p class="table-caption">表 1-2 代码语法高亮配色</p>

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

# 2. 设计定位与交付范围

本设计规定 wind-hub 在 Ubuntu Server 裸机上的全容器化部署体系：一个 wind-hub OCI 镜像运行 Configuration、CLI、Collector、Sink、Storage、Commander、Industrial Gateway G1/G2 与 Data Generator；NATS、Kafka、Redis、TDengine 和 DCEMS 属于独立的第三方镜像/系统。

`deploy/` 是唯一的部署源目录，包含**一份列出全部模块及参数、允许注释裁剪的 `compose.yaml`**、Configuration 和 CLI 两份独立 Bootstrap YAML、SQLite 初始化数据库与安装工具。`release/` 包含自有镜像、Compose、Bootstrap、SQLite、Ubuntu 离线 Docker/Compose 依赖、脚本及校验信息，不包含第三方 OCI 镜像与许可证。

Configuration 由运维独立启动和管理；CLI 或手动 Docker/Compose 管理选定业务容器，CLI `deploy up --all` 仅包含当前 Compose 中未注释的业务服务。共享 Bridge 负责管理通信，Gateway1 使用设备现场网、Gateway2 使用 DCEMS 场站控制网。数据保护、启动就绪、配置显式 Reload 和三出口全链路验证是部署运行的必要约束。

---

# 3. 系统需求与交付契约

## 3.1 目标和功能

本系统在 Ubuntu Server 裸机上，仅通过 Docker Engine 和 Compose 运行 wind-hub 全部模块；宿主机不安装 Python/Conda。wind-hub 使用**一个统一 OCI 镜像**，根据入口角色分别启动 Configuration、CLI、Collector、Sink、Storage、Commander、Gateway G1/G2、Data Generator 容器。NATS、Kafka、Redis、TDengine 和 DCEMS 属于第三方资源，镜像不包含在 wind-hub 发行包中。

| 编号 | 必须交付 | 验收 |
|---|---|---|
| DEP-01 | `deploy/` 唯一部署源 | 唯一 `compose.yaml`，Configuration/CLI YAML、DB seed、Dockerfile、安装与打包工具齐全 |
| DEP-02 | `release/<release_id>/` 完整产品 | 包含自有镜像 tar、Docker/Compose 离线 deb 依赖闭包、Compose、两份引导 YAML、SQLite seed、脚本、校验文件和安装手册，不再依赖源码仓库 |
| DEP-03 | Ubuntu 零基础安装 | Docker/Compose、外部网络和持久卷、导入镜像、配置初始化、服务就绪、验收、备份、升级、删除流程明确 |
| DEP-04 | 单份 Compose 含全部模块 | 全部角色及可选内部中间件定义完整，用户可以注释裁剪或显式选择服务名 |
| DEP-05 | Configuration 生命周期独立 | 运维通过 Docker 启停，不包含在 CLI `deploy up --all`/`down` 中 |
| DEP-06 | CLI 与手动部署等价 | 同一镜像、入口、环境变量、网络和卷；CLI 可指定服务或一键启动全部允许部署业务 |
| DEP-07 | 去除旧配置目录 | `configs/` 数据迁入 Configuration SQLite 后删除，所有调用方和测试同步迁移 |
| DEP-08 | 安全与数据可靠 | 无认证管理网络不暴露公网，业务持久化保留，备份和回退有独立证据 |


## 3.2 约束

Configuration SQLite 当前结构版本固定 `1.0.0`；业务模块冷启动只需 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`；Configuration 和 CLI 独立 YAML 为例外。配置只从 Configuration RPC 读取，不保留业务 YAML、Bundle、候选、发布/激活、历史快照。运行中 Configuration 断联时业务服务使用原生效内存配置。Config 数据库恢复不自动 Reload 其他业务服务。设备现场 IP/port 存入 inst_device；服务管理地址通过 Docker DNS 主机名解析。

# 4. 容器拓扑、生命周期与网络

## 4.1 进程与管理边界

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  OP["运维人员"] --> DOCKER["Ubuntu Docker/Compose"]
  DOCKER --> CFG["Configuration 独立容器"]
  CFG --- DB[("SQLite 1.0.0")]
  OP --> CLI["CLI 独立/临时容器"]
  CLI -->|"只管理业务容器"| DOCKER
  DOCKER --> BIZ["Collector/Sink/Storage/Commander/G1/G2/DG"]
  BIZ -->|"gRPC 当前配置"| CFG
  CLI -->|"配置 CRUD"| CFG
  CLI -->|"业务 Info/Status/Reload"| BIZ
  BIZ --> INF["NATS/Kafka/Redis/TDengine/工业网络"]
```

<p class="figure-caption">图 4-1 统一 OCI 镜像与 Configuration 独立管理</p>

**一份 Compose 可以在多个独立 Project 中运行显式选中的服务**：Configuration 使用 `-p windhub-config up -d --no-deps configuration`，业务使用 `-p windhub-business up -d --no-deps <services...>`，基础设施使用 `-p windhub-infra`。三者共享预先创建的 `external` Docker 网络；CLI 不对 Configuration 执行 start/stop/restart/down/upgrade。不要通过业务项目不带服务名的 `up` 自动创建 Configuration；业务项目的 `down` 只影响所属项目且不得清理外部网络与数据库卷。

## 4.2 全链路拓扑

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  DG["Data Generator"] --> SRC["源 Gateway Task"]
  SRC --> COL["Collector"]
  COL --> NATS["NATS/JetStream"]
  NATS --> SINK["Sink"]
  SINK --> G2["Gateway2 工业协议出口"]
  G2 --> DCEMS["DCEMS"]
  DCEMS -->|"控制"| CMD["Gateway/Commander"]
  CMD --> DG
  SINK --> REDIS["Redis"]
  SINK --> KAFKA["Kafka"]
  KAFKA --> STORAGE["Storage"]
  STORAGE --> TD[("TDengine")]
```

<p class="figure-caption">图 4-2 三个最终出口及 DCEMS 控制反馈</p>

Gateway2→DCEMS 使用工业协议目标链；必须由当前 Gateway Task、现场网段、地址、功能码和 Server/Client 角色共同确定有效通信，不依据容器名称推断协议方向。Gateway2 源输入与工业输出任务若共容器，隔离设备身份、端口、变量空间及控制路由。

## 4.3 网络

`windhub` 为 Docker 用户定义 Bridge，提供容器 DNS、gRPC、基础设施管理；`plant_control` 和 `device_field` 为两个不同工业 macvlan，Gateway1 接入 device_field（源设备网），Gateway2 接入 plant_control（DCEMS 场站控制网）；均同时接入管理 Bridge，拥有两个 IP。工业静态 IP 在部署配置指定，业务服务连接 Configuration 不使用固定 IP。不得默认更改宿主机网卡 IP、路由、交换机配置或防火墙；现场必须核对交换机是否允许多个 MAC、主机和 macvlan 的直接互通限制、网段冲突、默认路由、控制/设备网的物理隔离。

# 5. 目录结构与完整发行物

## 5.1 deploy/：唯一发布源

```text
deploy/
├── Dockerfile
├── compose.yaml                 # 唯一完整 Compose，所有角色和参数
├── configuration.yaml           # 仅 Configuration 引导
├── cli.yaml                     # 仅 CLI 引导
├── env.example                  # 容器部署环境参数，不存业务点表
├── windhub_configuration.sqlite3 # 初次建库 seed；结构版本 1.0.0
└── scripts/
    ├── install_ubuntu.sh
    ├── prepare_host.sh
    ├── verify_install.sh
    ├── build_release.sh
    ├── backup.sh
    ├── restore.sh
    └── upgrade.sh
```

`deploy/` 仅供软件开发/制作发行包。Configuration 当前 SQLite 必须从 seed **初始化一次**后位于宿主持久卷；更新镜像/发行包不能覆盖运行数据库。

## 5.2 release/：用户拿到的完整自有部署包

```text
release/
└── <release_id>/
    ├── windhub-image.tar        # 唯一 wind-hub 自有 OCI 镜像
    ├── image-digest.txt         # 可解析的镜像引用和内容 digest
    ├── compose.yaml             # 和 deploy/compose.yaml 字节一致
    ├── configuration.yaml
    ├── cli.yaml
    ├── env.example
    ├── windhub_configuration.sqlite3
    ├── scripts/                 # 上述完整脚本
    ├── packages/
    │   └── docker-ubuntu-24.04-amd64/  # Docker Engine/Compose 与依赖 deb 全集
    ├── manifest.yaml            # 版本、OS、架构、文件与镜像摘要、DB 版本
    ├── checksums.sha256         # 所有发布文件 hash，排除本文件自身
    └── INSTALL.md               # 第 7 章的可执行用户手册
```

发行包**不得包含** NATS、Kafka、Redis、TDengine、DCEMS 的第三方镜像，以及第三方许可、令牌、现场密码、生产数据库。针对发布清单指定的 Ubuntu 24.04 amd64，必须随 release 交付**可完全离线安装的 Docker Engine/Compose 全部 .deb 依赖闭包**，并记录仓库来源、版本和 SHA-256；其他 OS/架构的安装包按其独立 release 目标重新准备和验证。现场只需另外提供第三方镜像 tar/可信私有仓库及必要许可，缺失时对应联测为 BLOCKED。

## 5.3 安装后的运行根

```text
/srv/wind-hub/
├── package/                     # release 解包（只读）
├── runtime/
│   ├── .env                      # 用户现场部署变量
│   ├── configuration.yaml
│   └── cli.yaml
├── data/
│   ├── configuration/            # 当前 SQLite，Configuration 单写
│   ├── commander/
│   ├── sink/
│   ├── storage/
│   ├── data-generator/
│   ├── nats/
│   ├── kafka/
│   ├── redis/
│   └── tdengine/
├── backup/
└── logs/
```

只为实际需要的业务持久数据挂载卷。Collector、Gateway 不默认创建无意义的 State/Snapshot 配置目录；Sink DLQ、Commander 审计、Storage/TDengine 历史与 DG 录制仍须按自身可靠性契约保留。

# 6. 单一 Compose 文件及全部模块参数

## 6.1 设计原则

只有 `deploy/compose.yaml` 一份正式 Compose，包含 Configuration、CLI、两个 Collector 示例实例、Sink、Storage、Commander、Gateway G1/G2、Data Generator 和四个可选内部基础设施角色；各角色的 `SERVICE_ID` 从 Configuration SQLite 中的实际记录填写。参数分两层：Compose 仅描述容器/网络/卷/引导环境；**业务参数在 SQLite**，不复制至 Compose。用户可以注释掉不需要的 service 段，或命令行显式选择服务名而不修改 Compose。镜像全体 wind-hub 服务均来自同一个 digest，第三方资源引用各自镜像。

## 6.2 唯一 compose.yaml 模板

```yaml
x-windhub: &windhub
  image: ${WINDHUB_IMAGE:?Set signed/verified image reference}
  init: true
  restart: unless-stopped
  stop_grace_period: 45s
  security_opt: [no-new-privileges:true]
  networks: [windhub]

x-business: &business
  <<: *windhub
  environment: &business-env
    CONFIGURATION_ENDPOINT: configuration:${CONFIG_GRPC_PORT:-50051}

services:
  # 只由运维用 project windhub-config 启动和停止
  configuration:
    <<: *windhub
    hostname: configuration
    command: ["serve", "configuration", "--config", "/app/bootstrap/configuration.yaml"]
    volumes:
      - ${HOST_ROOT:?Set HOST_ROOT}/runtime/configuration.yaml:/app/bootstrap/configuration.yaml:ro
      - ${HOST_ROOT}/data/configuration:/app/data/configuration:rw

  # CLI 不管理 configuration；Docker Socket 需要高权限审查
  cli:
    <<: *windhub
    hostname: windhub-cli
    command: ["cli", "shell"]
    stdin_open: true
    tty: true
    volumes:
      - ${HOST_ROOT}/runtime/cli.yaml:/app/bootstrap/cli.yaml:ro
      - ${HOST_ROOT}/package:/app/package:ro
      - /var/run/docker.sock:/var/run/docker.sock

  collector-realtime:
    <<: *business
    hostname: collector-realtime
    command: ["serve", "collector"]
    environment:
      <<: *business-env
      SERVICE_ID: ${COLLECTOR_RT_ID:-collector-realtime}

  collector-reliable:
    <<: *business
    hostname: collector-reliable
    command: ["serve", "collector"]
    environment:
      <<: *business-env
      SERVICE_ID: ${COLLECTOR_REL_ID:-collector-reliable}

  sink:
    <<: *business
    hostname: sink
    command: ["serve", "sink"]
    environment:
      <<: *business-env
      SERVICE_ID: ${SINK_ID:-sink-main}
    volumes:
      - ${HOST_ROOT}/data/sink:/app/data:rw

  storage:
    <<: *business
    hostname: storage
    command: ["serve", "storage"]
    environment:
      <<: *business-env
      SERVICE_ID: ${STORAGE_ID:-storage-main}
    volumes:
      - ${HOST_ROOT}/data/storage:/app/data:rw

  commander:
    <<: *business
    hostname: commander
    command: ["serve", "commander"]
    environment:
      <<: *business-env
      SERVICE_ID: ${COMMANDER_ID:-commander-main}
    volumes:
      - ${HOST_ROOT}/data/commander:/app/data:rw

  gateway-g1:
    <<: *business
    hostname: gateway-g1
    command: ["serve", "gateway"]
    environment:
      <<: *business-env
      SERVICE_ID: ${G1_SERVICE_ID:-gateway-g1}
    networks:
      windhub: {}
      device_field:
        ipv4_address: ${G1_DEVICE_IP:?Set real device field IP}

  gateway-g2:
    <<: *business
    hostname: gateway-g2
    command: ["serve", "gateway"]
    environment:
      <<: *business-env
      SERVICE_ID: ${G2_SERVICE_ID:-gateway-g2}
    networks:
      windhub: {}
      plant_control:
        ipv4_address: ${G2_PLANT_IP:?Set real DCEMS control net IP}

  data-generator:
    <<: *business
    hostname: data-generator
    command: ["serve", "data-generator"]
    environment:
      <<: *business-env
      SERVICE_ID: ${DG_ID:-data-generator}
    volumes:
      - ${HOST_ROOT}/data/data-generator:/app/data:rw

  # 内置基础设施仅在 internal 模式显式选择；镜像由用户提供
  nats:
    image: ${NATS_IMAGE:?Supply NATS image}
    hostname: nats
    restart: unless-stopped
    command: ["-js", "-sd", "/data"]
    volumes: ["${HOST_ROOT}/data/nats:/data:rw"]
    networks: [windhub]
  kafka:
    image: ${KAFKA_IMAGE:?Supply Kafka image}
    hostname: kafka
    restart: unless-stopped
    # 必须根据实际 Kafka 镜像设置 KRaft、listeners、cluster ID
    volumes: ["${HOST_ROOT}/data/kafka:/var/lib/kafka/data:rw"]
    networks: [windhub]
  redis:
    image: ${REDIS_IMAGE:?Supply Redis image}
    hostname: redis
    restart: unless-stopped
    command: ["redis-server", "--appendonly", "yes"]
    volumes: ["${HOST_ROOT}/data/redis:/data:rw"]
    networks: [windhub]
  tdengine:
    image: ${TDENGINE_IMAGE:?Supply TDengine image}
    hostname: tdengine
    restart: unless-stopped
    volumes: ["${HOST_ROOT}/data/tdengine:/var/lib/taos:rw"]
    networks: [windhub]

networks:
  windhub:
    external: true
    name: windhub
  plant_control:
    external: true
    name: plant_control
  device_field:
    external: true
    name: device_field
```

**模板实现门禁**：这是目标 Compose，不是目前生产可运行的文件。当前镜像 ENTRYPOINT 仍为 `python -m`，CLI Docker API 能力、Kafka KRaft 参数、各容器实际 UID/卷权限及健康检查尚需生产适配。以上 `${VAR:?}` 是 Compose 全文件插值：即使命令只选择一个 service，未选中项目的必填环境变量也会触发校验；因此 `env.example` 必须完整填写第三方镜像引用和工业 IP，或者在解析前通过注释裁剪对应服务。外部模式不启动对应内置基础设施。正式发布需锁定镜像 digest、校验所有运行参数并通过 `docker compose config --quiet`。

## 6.3 配置清单字段

| 参数 | 类型/来源 | 作用 |
|---|---|---|
| `WINDHUB_IMAGE` | image digest | 所有 wind-hub 角色共用同一构建 |
| `HOST_ROOT` | 宿主绝对路径 | 持久业务数据、Configuration/CLI 引导 |
| `CONFIG_GRPC_PORT` | Configuration 监听端口 | 必须与独立 YAML、网络 DNS 端口一致 |
| `*_ID` | Configuration `serv_*` 主键 | 容器 SERVICE_ID，角色由 ENTRYPOINT 固定 |
| `G1_DEVICE_IP/G2_PLANT_IP` | 工业静态 IP | 与 macvlan 和实际设备子网一致 |
| `*_IMAGE` | 第三方 OCI 镜像引用 | 用户独立提供，不纳入 wind-hub release |

业务点表、设备协议、采集任务、输出路由、Writer 参数、功率模型和 Farm enabled 都不进入 env 或 Compose。Internal/External 两种中间件模式必须提供完整示例配置，默认 internal，external 不得受 CLI 容器生命周期控制。

# 7. Ubuntu 裸系统到全系统安装

## 7.1 主机调查和准备

推荐 Ubuntu Server 24.04 LTS amd64（其他 Ubuntu 发行版本及 CPU 架构以当时 Docker 官方支持及镜像一致性为准）；记录网络/NIC、Docker 现有安装、磁盘、内存、CPU、端口、网段和现场许可。不要未经审核更改生产宿主路由和物理网卡。

```bash
cat /etc/os-release
uname -m
ip -br addr
ip route
lsblk -f
df -h
```

## 7.2 从 Ubuntu 官方系统安装 Docker Engine 与 Compose（联网）

按 Docker 官方 Ubuntu 安装流程建立签名 APT 源，不使用不透明 `curl | sh`。已有 Ubuntu `docker.io/containerd` 等冲突包必须先审查，不得自动卸载含现有镜像/卷数据的环境。

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg jq iproute2 iputils-ping
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOFDOCKER
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOFDOCKER
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker version
sudo docker compose version
```

不自动加入 `docker` 用户组：该组可取得宿主机高权限。Docker 和 Linux 主机防火墙行为需结合现场安全策略审查。

## 7.3 完全离线环境

release 必须提供与目标 Ubuntu 24.04 amd64 匹配的 Docker Engine、CLI、containerd、Buildx、Compose 和全部依赖 .deb；其完整依赖闭包必须先在干净的同版本 Ubuntu 虚拟机上执行**全程断网安装**验证。第三方 OCI 镜像和 DCEMS 许可仍由用户另行提供。可从可信文件介质导入镜像，不能在离线模式偷偷拉取。

```bash
# 校验 release/checksums.sha256 和 deb 包签名/来源，确保全依赖齐备
cd /media/release/packages/docker-ubuntu-24.04-amd64
sudo apt install ./*.deb
sudo systemctl enable --now docker
sudo docker load -i /media/release/windhub-image.tar
# 第三方镜像从现场批准的单独归档逐个 docker load
```

若缺少第三方镜像或其许可，不得宣称全系统可用；对应服务和全链路裁决 BLOCKED。

## 7.4 复制 release 与校验

```bash
sudo install -d -m 0750 /srv/wind-hub/package /srv/wind-hub/runtime
sudo install -d -m 0750 /srv/wind-hub/data /srv/wind-hub/backup
sudo cp -a /media/release/. /srv/wind-hub/package/
cd /srv/wind-hub/package
sha256sum -c checksums.sha256
sudo docker load -i windhub-image.tar
sudo cp -n configuration.yaml /srv/wind-hub/runtime/configuration.yaml
sudo cp -n cli.yaml /srv/wind-hub/runtime/cli.yaml
sudo cp -n env.example /srv/wind-hub/runtime/.env
```

`image-digest.txt` 需保存可被 Docker 识别的镜像完整引用和校验值。安装工具不得覆盖既有活动 SQLite/现场 YAML/.env。首次安装可将 seed 复制到持久卷，版本与完整性检查合格后再启动 Configuration；卷 UID/GID 以生产镜像实际用户校验，不使用 `chmod 777`。

## 7.5 初始化目录与网络

```bash
sudo install -d -m 0750 /srv/wind-hub/data/{configuration,commander,sink,storage,data-generator,nats,kafka,redis,tdengine}
# 必须确认网段和网卡，下面 IP/网卡只是示例值
sudo docker network create -d bridge --subnet 172.28.10.0/24 windhub
sudo docker network create -d macvlan \
  --subnet 192.168.20.0/24 --gateway 192.168.20.1 \
  -o parent=enp2s0 plant_control
sudo docker network create -d macvlan \
  --subnet 192.168.30.0/24 --gateway 192.168.30.1 \
  -o parent=enp3s0 device_field
sudo docker network ls
```

实际安装脚本必须幂等：已有同名网络先比对 driver、subnet、parent、资源归属，不得静默接管；现场网段和物理网卡不能直接使用示例值。macvlan 主机直连容器需单独规划，不默认建立主机侧 macvlan shim。

## 7.6 独立启动 Configuration

```bash
cd /srv/wind-hub/package
sudo docker compose --env-file /srv/wind-hub/runtime/.env \
  -p windhub-config -f compose.yaml up -d --no-deps configuration
sudo docker compose --env-file /srv/wind-hub/runtime/.env \
  -p windhub-config -f compose.yaml ps configuration
sudo docker compose --env-file /srv/wind-hub/runtime/.env \
  -p windhub-config -f compose.yaml logs --tail=100 configuration
```

必须检查 SQLite `meta_db_version` 唯一 `1.0.0`、integrity/FK 和 Common READY；不可只依据 Docker Up。Configuration 启动依赖仅自身 YAML、SQLite 和 Docker 网络，不依赖 Redis、Kafka、TDengine 或 CLI。

## 7.7 启动 internal 中间件或校验 external

用户准备好真实第三方镜像并核验 KRaft/advertised.listeners、JetStream、Redis AOF/TTL、TDengine 数据/网络配置后，再运行：

```bash
sudo docker compose --env-file /srv/wind-hub/runtime/.env \
  -p windhub-infra -f compose.yaml up -d --no-deps nats kafka redis tdengine
```

此命令只适用于四类均选 internal、镜像和启动参数已完成实际验证。external 模式仅校验可达性，不得启动/停止外部容器。DCEMS 由第三方合法部署和授权管理，不纳入 wind-hub release。

## 7.8 手动启动全部业务或选择模块

```bash
sudo docker compose --env-file /srv/wind-hub/runtime/.env \
  -p windhub-business -f compose.yaml config --quiet
sudo docker compose --env-file /srv/wind-hub/runtime/.env \
  -p windhub-business -f compose.yaml up -d --no-deps \
  collector-realtime collector-reliable sink storage commander \
  gateway-g1 gateway-g2 data-generator
sudo docker compose --env-file /srv/wind-hub/runtime/.env \
  -p windhub-business -f compose.yaml ps
```

不需要的服务从命令列表中删去，或在 Compose 中注释。手动 `docker run` 也允许，但须使用相同镜像、`SERVICE_ID`、`CONFIGURATION_ENDPOINT`、网络、卷及入口角色。业务启动从 Configuration gRPC 获取当前完整配置，检查真实 Task 依赖后报告 READY/DISABLED/DEGRADED。

## 7.9 CLI 启动（含一键启动全部业务）

```bash
# 目标模式：CLI 容器携带 Docker/Compose 适配功能、挂载受控 Docker API
sudo docker compose --env-file /srv/wind-hub/runtime/.env \
  -p windhub-cli -f compose.yaml run --rm --no-deps cli
# CLI 内的目标命令（生产尚未实现）：
wind-hub deploy validate
wind-hub deploy plan
wind-hub deploy up collector-realtime sink
wind-hub deploy up --all
wind-hub deploy status
```

`--all` 仅选择当前单份 Compose 中实际存在且未被注释的业务 Service 项；排除 Configuration、CLI、internal/external 基础设施。可选仿真容器通过注释服务段排除，或者由运维使用显式服务列表启动。CLI 必须采用同一 Compose 文件和 `--no-deps` 显式选择，先检查依赖，不能在未确认的外部系统上隐式创建资源。临时 CLI 退出不影响任何已有业务容器。

## 7.10 真实验收

记录镜像 digest、Docker ps、Common Info/Status、Config DB 版本、每个启用 Task、管理 Bridge DNS、G1/G2 工业网络、JetStream、Kafka/TDengine、Redis 以及 Gateway2→DCEMS 的真实协议读写。以 `wind-hub_跨模块测试设计_v0_54.md` 定义三出口全链路与控制反馈的独立证据；无第三方镜像或许可时明确 NOT_RUN/BLOCKED。

# 8. 运行配置、维护与安全

Configuration 和 CLI 的 YAML 原样作为各自引导，不由业务模块读取；业务容器的服务信息、监听端口、Farm/Task enabled、设备与点表均由 SQLite 当前 View 经 gRPC 获取。`GetServiceInfo` 返回身份/软件元数据；`GetServiceStatus` 返回真实运行状态、依赖及当前已生效的 revision/hash；CLI 修改 SQLite 后显式调用业务 `ReloadConfig`。Configuration 不提供 Reload，恢复数据库文件不会触发业务 Reload。

运维必须检查：Docker Socket/代理属于高权限接口；无认证的服务 gRPC 不直接发布宿主公网端口；业务容器默认非 root、最小权限、无 privileged 模式；工业 macvlan 与管理 Bridge 物理隔离；基础设施必要密码和第三方许可不进入统一镜像/日志/发行包。

# 9. 数据备份、恢复、升级与移除

**备份**：Configuration 使用 SQLite Backup API 导出当前一致性文件；分别备份 Commander 审计、Sink DLQ、Storage/TDengine、Kafka/NATS/Redis 和需要的 Generator 记录。不要在 SQLite WAL 活动期间裸复制单个 `.sqlite3` 文件。备份文件记录 SHA-256、时间、源版本和恢复演练结果。

**恢复**：通过 Configuration 数据库管理接口验证 SQLite 版本 `1.0.0`、integrity/FK、完整 Schema，再隔离替换、重开连接。Configuration 恢复不触发业务 Reload。其他数据按 Kafka Ack/TDengine 幂等和审计安全边界恢复，不能用旧 seed 覆盖活动数据库。

**升级**：核对新镜像 digest→备份→`docker compose config`→逐模块替换业务容器→检查 Info/Status 和三出口全链路；Configuration 由运维独立升级，不受 CLI 管理。单实例 Storage 不做无验证多实例滚动。不能未经现场同意自动变更数据 Schema、外部网卡或硬件配置。

**删除**：`docker compose -p windhub-business down` 仅管理业务 Project；Config、外部网络、第三方 external 服务和业务数据卷不属于该命令的删除目标。不得默认 `down -v`。只有经授权、备份且独立停机，才允许卸载 Config project、数据卷与共享网络。

# 10. 目录与配置源规范

项目唯一部署源为 `deploy/`，运行产品所有业务配置仅由 Configuration SQLite 访问，Configuration/CLI 独立引导文件分别为 `deploy/configuration.yaml` 与 `deploy/cli.yaml`。顶层 `configs/` 不属于产品结构；产品发行包与运行容器不得引用 `configs/` 的 YAML 作为业务配置来源。Device/PointTable/Farm/Service/Task 数据是 SQLite 当前结构化数据，Data Generator 的 CSV Recording 和业务输入文件是业务数据，不归入旧配置仓库。所有模块的启动、Reload、Info/Status 一律使用 Contracts 的类型化当前配置契约。

# 11. 发行完整性与部署验收约束

`build_release.sh` 输出唯一 wind-hub OCI 镜像 tar、固定镜像 digest、单份完整 Compose、两份独立引导 YAML、SQLite 初始库、Ubuntu Docker Engine/Compose 离线包及依赖、安装/备份/恢复脚本、INSTALL.md 与文件 SHA-256；不包含任何 NATS/Kafka/Redis/TDengine/DCEMS 第三方镜像、密码和第三方许可。`release/` 可以独立于源码仓库部署，并要求同一 OCI 镜像支持全部角色。发行物的 Compose 在全量示例 `.env` 下应可解析，按注释裁剪或显式服务选择独立启动 Configuration、内部中间件与业务服务。版本固定、数据库文件不被镜像升级覆盖，Docker/业务健康与三出口真实状态分别检验。

