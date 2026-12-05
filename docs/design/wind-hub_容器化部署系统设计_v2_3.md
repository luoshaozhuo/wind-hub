<h1 class="title">wind-hub 容器化部署系统设计</h1>

<p class="subtitle">v2_3 · 20261205 · wind-hub 容器化部署系统设计</p>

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

- 1. 文档约定
  - 1.1 字体约定
  - 1.2 绘图约定
  - 1.3 公式约定
    - 1.3.1 中文文字与 LaTeX 公式混排和渲染
  - 1.4 代码约定
- 2. 设计定位与交付范围
- 3. 系统需求与交付契约
  - 3.1 目标和功能
  - 3.2 约束
- 4. 容器拓扑、生命周期与网络
  - 4.1 进程与管理边界
  - 4.2 全链路拓扑
  - 4.3 网络
  - 4.4 EnergyManager 运行角色和控制边界
  - 4.5 部署依赖与控制权核验矩阵
- 5. 目录结构与完整发行物
  - 5.1 deploy/：唯一发布源
  - 5.2 release/：独立部署交付物
  - 5.3 安装后的运行目录
- 6. 单一 Compose 文件及全部模块参数
  - 6.1 设计原则
  - 6.2 唯一 compose.yaml
  - 6.3 配置清单字段
- 7. Ubuntu 裸系统到全系统安装
  - 7.1 主机调查和准备
  - 7.2 从 Ubuntu 官方系统安装 Docker Engine 与 Compose（联网）
  - 7.3 完全离线环境
  - 7.4 复制 Release 与校验
  - 7.5 初始化目录与网络
  - 7.6 独立启动 Configuration
  - 7.7 启动 internal 中间件或校验 external
  - 7.8 手动启动全部业务或选择模块
  - 7.9 CLI 启动与一键部署
  - 7.10 真实验收
  - 7.11 EnergyManager 完整启动与复核
- 8. 运行配置、维护与安全
- 9. 数据备份、恢复、升级与移除
- 10. 目录与配置源规范
- 11. 发行完整性与部署验收约束
  - 11.1 G1/G2 与 DCEMS 完整交付边界
- 12. 测试与验收：部署测试用例及可观察验收
  - 12.1 部署源码与构建上下文检查
  - 12.2 EnergyManager 部署与安全闭环验收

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

---

# 2. 设计定位与交付范围

本设计规定 wind-hub 在 Ubuntu Server 裸机上的全容器化部署体系：一个 wind-hub OCI 镜像运行 Configuration、CLI、Collector、Sink、Storage、Commander、Industrial Gateway G2/G1 与 Data Generator；NATS、Kafka、Redis、TDengine 和 DCEMS 属于独立的第三方镜像/系统。

`deploy/` 是唯一的部署源目录，包含**一份列出全部模块及参数、允许注释裁剪的 `compose.yaml`**、Configuration 和 CLI 两份独立 Bootstrap YAML、SQLite 初始化数据库与安装工具。`release/` 包含自有镜像、Compose、Bootstrap、SQLite、Ubuntu 离线 Docker/Compose 依赖、脚本及校验信息，不包含第三方 OCI 镜像与许可证。

Configuration 由运维独立启动和管理；CLI 或手动 Docker/Compose 管理选定业务容器，CLI `deploy up --all` 仅包含当前 Compose 中未注释的业务服务。共享 Bridge 负责管理通信，Gateway2 使用设备现场网、Gateway1 使用 DCEMS 场站控制网。数据保护、启动就绪、配置显式 Reload 和三出口全链路验证是部署运行的必要约束。

---

# 3. 系统需求与交付契约

## 3.1 目标和功能

本系统在 Ubuntu Server 裸机上，仅通过 Docker Engine 和 Compose 运行 wind-hub 全部模块；宿主机不安装 Python/Conda。wind-hub 使用**一个统一 OCI 镜像**，根据入口角色分别启动 Configuration、CLI、Collector、Sink、Storage、Commander、Gateway G2/G1、Data Generator、EnergyManager 容器。NATS、Kafka、Redis、TDengine 和 DCEMS 属于第三方资源，镜像不包含在 wind-hub 发行包中。

<p class="table-caption">表 3-1 目标和功能</p>

| 编号 | 必须交付 | 验收 |
|---|---|---|
| DEP-01 | `deploy/` 唯一部署源 | 唯一 `compose.yaml`，Configuration/CLI YAML、DB seed、Dockerfile、安装与打包工具齐全 |
| DEP-02 | `release/` 独立部署产品 | 自有镜像 tar、Compose、引导 YAML、SQLite seed、USAGE、manifest.json、checksums.sha256；完全离线交付额外包含 ubuntu-debs 完整闭包 |
| DEP-03 | Ubuntu 零基础安装 | Docker/Compose、外部网络和持久卷、导入镜像、配置初始化、服务就绪、验收、备份、升级、删除流程明确 |
| DEP-04 | 单份 Compose 含全部模块 | 全部角色及可选内部中间件定义完整，用户可以注释裁剪或显式选择服务名 |
| DEP-05 | Configuration 生命周期独立 | 运维通过 Docker 启停，不包含在 CLI `deploy up --all`/`down` 中 |
| DEP-06 | CLI 与手动部署等价 | 同一镜像、入口、环境变量、网络和卷；CLI 可指定服务或一键启动全部允许部署业务 |
| DEP-07 | 去除旧配置目录 | `configs/` 数据迁入 Configuration SQLite 后删除，所有调用方和测试同步迁移 |
| DEP-08 | 安全与数据可靠 | 无认证管理网络不暴露公网，业务持久化保留，备份和回退有独立证据 |


| DEP-09 | EnergyManager 与控制链完整部署 | 提供独立 EnergyManager 运行角色、Service ID、Configuration/Redis/Commander 依赖和控制链路验收；不通过 Compose 绕过控制授权 |

## 3.2 约束

Configuration SQLite 当前结构版本固定 `1.0.0`；目标 Common v1_0 为八项公共 RPC，但当前 `common.proto` 仅六项、ReloadConfig 仍在 `service_config_control.proto`，属于后续代码迁移差异。业务模块冷启动只需 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`；Configuration 和 CLI 独立 YAML 为例外。配置只从 Configuration RPC 读取，不保留业务 YAML、Bundle、候选、发布/激活、历史快照。运行中 Configuration 断联时业务服务使用原生效内存配置。Config 数据库恢复不自动 Reload 其他业务服务。设备现场 IP/port 存入 inst_device；服务管理地址通过 Docker DNS 主机名解析。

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
  DOCKER --> BIZ["Collector/Sink/Storage/Commander/G2/G1/DG"]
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
  DG["Data Generator"] --> SRC["Gateway2 现场设备 Task"]
  SRC --> COL["Collector"]
  COL --> NATS["NATS/JetStream"]
  NATS --> SINK["Sink"]
  SINK --> G1["Gateway1 工业协议出口"]
  G1 --> DCEMS["DCEMS"]
  DCEMS -->|"控制写入"| G1
  G1 --> CMD["Commander"]
  CMD --> G2["目标 Gateway2 Task"]
  G2 -->|"物理输入"| DG
  SINK --> REDIS["Redis"]
  SINK --> KAFKA["Kafka"]
  KAFKA --> STORAGE["Storage"]
  STORAGE --> TD[("TDengine")]
```

<p class="figure-caption">图 4-2 三个最终出口及 DCEMS 控制反馈</p>

Gateway1→DCEMS 使用工业协议目标链；必须由当前 Gateway Task、现场网段、地址、功能码和 Server/Client 角色共同确定有效通信，不依据容器名称推断协议方向。Gateway2 源输入与 Gateway1 工业输出使用相互独立的 Service、Task、设备身份、工业端口、变量空间和控制路由。

## 4.3 网络

`windhub` 为 Docker 用户定义 Bridge，提供容器 DNS、gRPC、基础设施管理；`plant_control` 和 `device_field` 为两个不同工业 macvlan，Gateway2 接入 device_field（源设备网），Gateway1 接入 plant_control（DCEMS 场站控制网）；均同时接入管理 Bridge，拥有两个 IP。工业静态 IP 在部署配置指定，业务服务连接 Configuration 不使用固定 IP。不得默认更改宿主机网卡 IP、路由、交换机配置或防火墙；现场必须核对交换机是否允许多个 MAC、主机和 macvlan 的直接互通限制、网段冲突、默认路由、控制/设备网的物理隔离。

## 4.4 EnergyManager 运行角色和控制边界

EnergyManager 是单独业务进程，使用统一 OCI 镜像和 `serve energy-manager` 目标入口；进程冷启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 两项引导参数。Redis 设备状态输入、Commander 控制提交与结果查询、控制模式、设备能力、周期、资源及有效配置均由 Configuration 类型化运行配置提供，不在 Compose 引入第二套参数。

<p class="table-caption">表 4-NaN EnergyManager 运行角色和控制边界（依赖或通路、部署责任）</p>

| 依赖或通路 | 部署责任 | 必须核验的安全语义 |
|---|---|---|
| Configuration → EnergyManager | 启动前 Configuration 可用；Service/Task/设备配置完整 | GetConfig 是实际已生效快照，ReloadConfig 显式原子切换 |
| Sink → Redis → EnergyManager | Redis 及上游采集链真实可达 | 状态质量和源时间必须可验证，断联不得延长旧值有效期 |
| EnergyManager → Commander → G2 → Data Generator/设备 | Commander 真实控制服务、授权与设备协议链路可达 | 受理、I/O 结果、物理反馈分别验收，UNKNOWN 不重发 |
| CLI → EnergyManager | Common 八项及三个 EnergyManager 专用 RPC 可访问 | 遥控使能、遥调目标、过程订阅均按正式契约授权 |
| G1 → DCEMS → Commander | 原有 DCEMS 真实工业控制链保留 | EnergyManager 与 DCEMS 控制权冲突不得绕过 Commander 安全规则 |

服务可因依赖暂不可达保持非就绪或降级，启动顺序不是安全恢复的充分证据。不得凭 Compose 容器 Running 推断控制 READY。

## 4.5 部署依赖与控制权核验矩阵

<p class="table-caption">表 4-NaN 部署依赖与控制权核验矩阵（阶段、前置条件）</p>

| 阶段 | 前置条件 | 操作及交互 | READY 与失败的独立判据 |
|---|---|---|---|
| 配置服务 | 单独 Compose Project 中 Configuration 可用且 SQLite 完整 | 先启动并核对该 Service 的真实身份与可用性 | 未就绪不得自动启动已使能控制任务 |
| 基础设施 | Redis、NATS、Kafka、TDengine 按实际部署需求可达 | 对各目标进行实际服务检查，不以容器存在代替业务健康 | 缺关键依赖时降级/拒绝新控制 |
| EnergyManager | 有效 `serv_`/任务及设备、控制点映射 | 配置来源与当前已生效 revision/hash 一致 | 配置缺失时 NOT_READY，不能默默使用默认控制参数 |
| 真实数据 | Sink 从 Collector 经 NATS 可靠转送到 Redis | 输入包含设备/测点、质量和源时标 | 过期/坏质量不得被当作有效零值 |
| 控制链 | Commander 与 G2 在实际网络注册和授权 | EnergyManager 发起逐机控制请求，接受幂等与 Fencing 裁决 | ACCEPTED、执行终局和物理反馈分别验收 |
| 并行控制 | DCEMS 经 G1 进入 Commander，EnergyManager 同时在线 | 同设备冲突请求统一由 Commander 业务权限规则裁决 | 不允许两路绕行、竞争性写入或未知结果盲重发 |

## 4.6 公共配置管理接口的目标与当前实现

<p class="table-caption">表 4-1 Common 配置接口的目标与部署差异</p>

| 核验对象 | 目标设计 | 当前实现与部署验收 |
|---|---|---|
| CommonService | 八项 RPC，包含 `GetConfig` 与 `ReloadConfig` | 现行 `src/contracts/common.proto` 只有六项公共 RPC |
| `GetConfig` | 返回目标服务最后生效的类型化配置、revision/hash/加载时刻 | 现行 Proto 尚未声明，部署不得把目标检查写为已可执行或 PASS |
| `ReloadConfig` | CommonService 统一接口、安全显式生效 | 当前独立 `ServiceConfigControl` 实现待迁移 |
| 配置获取 | Configuration Service 的 `GetServiceRuntimeConfig` 权威响应 | 冷启动与 Reload 读取必须一致；不等于业务服务的 `GetConfig` 查询 |
| 运行裁决 | 服务 READY 与生效配置及业务依赖实际一致 | 现有能力可检查；未实现公共 RPC 应标记 `NOT_IMPLEMENTED`，不得隐式模拟 |

上述差异不改变配置服务独立启动、业务 Compose 集成、三出口和控制通路。完整配置接口迁移涉及正式 Proto、服务端注册、生成绑定、CLI 及跨模块测试；未实施前不可把文档验收当作运行验收。

# 5. 目录结构与完整发行物

## 5.1 deploy/：唯一发布源

```text
deploy/
├── Dockerfile
├── compose.yaml
├── configuration.yaml
├── cli.yaml
├── env.example
├── windhub_configuration.sqlite3
├── build_release.py
└── USAGE.txt
```

`deploy/compose.yaml` 是唯一的 OCI Compose 部署源。Configuration 的 SQLite seed 只用于首次初始化，线上数据库位于独立持久卷，禁止因构建或升级覆盖。

## 5.2 release/：独立部署交付物

执行 `deploy/build_release.py --image <repository@sha256:digest> --destination <release-path>`，交付目录结构如下：

```text
release/
├── deploy/
│   ├── compose.yaml
│   ├── configuration.yaml
│   ├── cli.yaml
│   ├── env.example
│   ├── windhub_configuration.sqlite3
│   └── USAGE.txt
├── images/
│   └── wind-hub.tar
├── ubuntu-debs/                 # 通过 --ubuntu-packages 指定时包含完整依赖闭包
├── manifest.json
└── checksums.sha256
```

`manifest.json` 记录镜像引用及镜像 ID、文件长度和 SHA-256；`checksums.sha256` 用于不依赖 Python 的离线文件核验。没有 `ubuntu-debs/` 的发行物仅支持目标 Ubuntu 能通过可信软件源联网安装 Docker；不得声明为离线自包含安装包。NATS、Kafka、Redis、TDengine、DCEMS 的第三方镜像与授权必须由现场另行提供。

## 5.3 安装后的运行目录

```text
/srv/wind-hub/
├── deploy/
│   ├── compose.yaml
│   ├── configuration.yaml
│   ├── cli.yaml
│   ├── windhub_configuration.sqlite3
│   └── .env
├── images/
│   └── wind-hub.tar
├── manifest.json
├── checksums.sha256
└── ubuntu-debs/                 # 仅完全离线发行包
```

Configuration、Collector、Sink、Storage、Commander 和 Data Generator 的业务数据通过 Compose 各自命名卷保存；不得用旧配置 Snapshot、重复点表 YAML 代替 Configuration SQLite。

# 6. 单一 Compose 文件及全部模块参数

## 6.1 设计原则

所有 wind-hub 服务共用一个经过内容寻址的 OCI 镜像；Configuration 使用独立 `windhub-config` Project，CLI 使用独立 `windhub-cli` Project，业务使用 `windhub-business` Project。NATS、Kafka、Redis、TDengine 是具备 `infrastructure` Profile 的可选第三方服务，使用独立 `windhub-infra` Project，external 模式下不得启动或删除它们。共享预建 `windhub` Bridge；Gateway G2/G1 分别加入不同的外部 macvlan。

## 6.2 唯一 compose.yaml

以下为**目标部署契约**；落地时必须更新唯一生产 `deploy/compose.yaml`，不得同时维护第二份运行配置。**当前源码中的 `deploy/compose.yaml` 尚未包含 EnergyManager 服务角色**，下列完整清单不应被误认作已经实现的发行物：

```yaml
# Single deployment manifest. Start Configuration in a separate Compose project.
# Networks are external: create and validate bridge/macvlan before deployment.
# All business modules run the SAME pinned image and use typed Configuration RPC.
x-windhub-image: &windhub-image ${WINDHUB_IMAGE:?Pin the exact wind-hub OCI image digest}
x-business-env: &business-env
  CONFIGURATION_ENDPOINT: configuration:50051

services:
  # Operator managed separately: -p windhub-config up -d configuration
  configuration:
    image: *windhub-image
    hostname: configuration
    command: ["serve", "configuration", "--config", "/opt/wind-hub/deploy/configuration.yaml"]
    # Prevent a business-project `up` from starting a second Configuration instance.
    # Explicit `up configuration` still starts it in the dedicated config project.
    profiles: [configuration]
    user: "65532:65532"
    networks: [windhub]
    volumes:
      - ./configuration.yaml:/opt/wind-hub/deploy/configuration.yaml:ro
      - ./windhub_configuration.sqlite3:/app/bootstrap/windhub_configuration.sqlite3:ro
      - configuration-data:/app/data/configuration
    restart: unless-stopped

  # CLI must be managed in its own invocation; never stop/start Configuration.
  cli:
    image: *windhub-image
    hostname: cli
    command: ["cli"]
    user: "0:0"  # Docker Socket grants host-equivalent control; isolated CLI only.
    environment:
      CONFIGURATION_ENDPOINT: configuration:50051
      WIND_HUB_COMMANDER_CLI_TOKEN: ${WIND_HUB_COMMANDER_CLI_TOKEN-}
      WIND_HUB_GATEWAY_CLI_TOKEN: ${WIND_HUB_GATEWAY_CLI_TOKEN-}
      WIND_HUB_GENERATOR_CLI_TOKEN: ${WIND_HUB_GENERATOR_CLI_TOKEN-}
      WIND_HUB_STORAGE_CLI_TOKEN: ${WIND_HUB_STORAGE_CLI_TOKEN-}
    stdin_open: true
    tty: true
    networks: [windhub]
    volumes:
      - ./cli.yaml:/opt/wind-hub/deploy/cli.yaml:ro
      # Host-visible pathname must match the daemon's bind mount source.
      - ${WIND_HUB_DEPLOY_ROOT:-/srv/wind-hub}:/srv/wind-hub:ro
      - /var/run/docker.sock:/var/run/docker.sock
    profiles: [management]

  collector-realtime:
    image: *windhub-image
    hostname: collector-realtime
    command: ["serve", "collector"]
    environment:
      <<: *business-env
      SERVICE_ID: ${COLLECTOR_RT_ID:-collector-realtime}
    networks: [windhub]
    volumes:
      - collector-data:/app/data/collector
    restart: unless-stopped

  collector-reliable:
    image: *windhub-image
    hostname: collector-reliable
    command: ["serve", "collector"]
    environment:
      <<: *business-env
      SERVICE_ID: ${COLLECTOR_REL_ID:-collector-reliable}
    networks: [windhub]
    volumes:
      - collector-reliable-data:/app/data/collector
    restart: unless-stopped

  sink:
    image: *windhub-image
    hostname: sink
    command: ["serve", "sink"]
    environment:
      <<: *business-env
      SERVICE_ID: ${SINK_ID:-sink-main}
      WIND_HUB_GATEWAY_SINK_TOKEN: ${WIND_HUB_GATEWAY_SINK_TOKEN-}
    networks: [windhub]
    volumes:
      - sink-data:/app/data/sink
    restart: unless-stopped

  storage:
    image: *windhub-image
    hostname: storage
    command: ["serve", "storage"]
    environment:
      <<: *business-env
      SERVICE_ID: ${STORAGE_ID:-storage-main}
      WIND_HUB_STORAGE_CLI_TOKEN: ${WIND_HUB_STORAGE_CLI_TOKEN-}
      WIND_HUB_STORAGE_CURSOR_SECRET: ${WIND_HUB_STORAGE_CURSOR_SECRET-}
      TDENGINE_PASSWORD: ${TDENGINE_PASSWORD-}
      WIND_HUB_TDENGINE_USER: ${WIND_HUB_TDENGINE_USER:-root}
    networks: [windhub]
    volumes:
      - storage-data:/app/data/storage
    restart: unless-stopped

  commander:
    image: *windhub-image
    hostname: commander
    command: ["serve", "commander"]
    environment:
      <<: *business-env
      SERVICE_ID: ${COMMANDER_ID:-commander-main}
      WIND_HUB_COMMANDER_CLI_TOKEN: ${WIND_HUB_COMMANDER_CLI_TOKEN-}
      WIND_HUB_COMMANDER_GATEWAY_TOKEN: ${WIND_HUB_COMMANDER_GATEWAY_TOKEN-}
      WIND_HUB_GATEWAY_COMMANDER_TOKEN: ${WIND_HUB_GATEWAY_COMMANDER_TOKEN-}
    networks: [windhub]
    volumes:
      - commander-data:/app/data/commander
    restart: unless-stopped

  gateway-g2:
    image: *windhub-image
    hostname: gateway-g2
    command: ["serve", "gateway"]
    environment:
      <<: *business-env
      SERVICE_ID: ${G2_SERVICE_ID:-gateway-g2}
      WIND_HUB_GATEWAY_CLI_TOKEN: ${WIND_HUB_GATEWAY_CLI_TOKEN-}
      WIND_HUB_GATEWAY_SINK_TOKEN: ${WIND_HUB_GATEWAY_SINK_TOKEN-}
      WIND_HUB_GATEWAY_COMMANDER_TOKEN: ${WIND_HUB_GATEWAY_COMMANDER_TOKEN-}
      WIND_HUB_GATEWAY_GENERATOR_TOKEN: ${WIND_HUB_GATEWAY_GENERATOR_TOKEN-}
      WIND_HUB_COMMANDER_GATEWAY_TOKEN: ${WIND_HUB_COMMANDER_GATEWAY_TOKEN-}
      WIND_HUB_GENERATOR_GATEWAY_TOKEN: ${WIND_HUB_GENERATOR_GATEWAY_TOKEN-}
    networks:
      windhub: {}
      device_field:
        ipv4_address: ${G2_DEVICE_IP:?}
    restart: unless-stopped

  gateway-g1:
    image: *windhub-image
    hostname: gateway-g1
    command: ["serve", "gateway"]
    environment:
      <<: *business-env
      SERVICE_ID: ${G1_SERVICE_ID:-gateway-g1}
      WIND_HUB_GATEWAY_CLI_TOKEN: ${WIND_HUB_GATEWAY_CLI_TOKEN-}
      WIND_HUB_GATEWAY_SINK_TOKEN: ${WIND_HUB_GATEWAY_SINK_TOKEN-}
      WIND_HUB_GATEWAY_COMMANDER_TOKEN: ${WIND_HUB_GATEWAY_COMMANDER_TOKEN-}
      WIND_HUB_GATEWAY_GENERATOR_TOKEN: ${WIND_HUB_GATEWAY_GENERATOR_TOKEN-}
      WIND_HUB_COMMANDER_GATEWAY_TOKEN: ${WIND_HUB_COMMANDER_GATEWAY_TOKEN-}
      WIND_HUB_GENERATOR_GATEWAY_TOKEN: ${WIND_HUB_GENERATOR_GATEWAY_TOKEN-}
    networks:
      windhub: {}
      plant_control:
        ipv4_address: ${G1_PLANT_IP:?}
    restart: unless-stopped

  data-generator:
    image: *windhub-image
    hostname: data-generator
    command: ["serve", "data-generator"]
    environment:
      <<: *business-env
      SERVICE_ID: ${DG_ID:-data-generator}
      WIND_HUB_GENERATOR_CLI_TOKEN: ${WIND_HUB_GENERATOR_CLI_TOKEN-}
      WIND_HUB_GENERATOR_GATEWAY_TOKEN: ${WIND_HUB_GENERATOR_GATEWAY_TOKEN-}
      WIND_HUB_GATEWAY_GENERATOR_TOKEN: ${WIND_HUB_GATEWAY_GENERATOR_TOKEN-}
      WIND_HUB_COMMANDER_GATEWAY_TOKEN: ${WIND_HUB_COMMANDER_GATEWAY_TOKEN-}
      WIND_HUB_GENERATOR_GATEWAY_TOKEN: ${WIND_HUB_GENERATOR_GATEWAY_TOKEN-}
    networks: [windhub]
    volumes:
      - generator-data:/app/data/data-generator
    restart: unless-stopped


  # EnergyManager participates in the real-time power-control branch.
  energy-manager:
    image: *windhub-image
    hostname: energy-manager
    command: ["serve", "energy-manager"]
    environment:
      <<: *business-env
      SERVICE_ID: ${EM_SERVICE_ID:-energy-manager-main}
    networks: [windhub]
    restart: unless-stopped

  # Optional internal dependencies; third-party images are supplied separately.
  # Profiles prevent accidental startup in the windhub-business Compose project.
  nats:
    image: ${NATS_IMAGE:-nats:unconfigured}
    hostname: nats
    profiles: [infrastructure]
    command: ["--jetstream", "--store_dir", "/data"]
    networks: [windhub]
    volumes:
      - nats-data:/data
    restart: unless-stopped

  kafka:
    image: ${KAFKA_IMAGE:-apache/kafka:unconfigured}
    hostname: kafka
    profiles: [infrastructure]
    environment:
      CLUSTER_ID: ${KAFKA_CLUSTER_ID:-REPLACE_KAFKA_CLUSTER_ID}
      KAFKA_NODE_ID: "1"
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_LISTENERS: PLAINTEXT://:9092,CONTROLLER://:9093
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://kafka:9092
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: PLAINTEXT:PLAINTEXT,CONTROLLER:PLAINTEXT
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@kafka:9093
      KAFKA_INTER_BROKER_LISTENER_NAME: PLAINTEXT
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: "1"
      KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: "1"
      KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: "1"
      KAFKA_AUTO_CREATE_TOPICS_ENABLE: "false"
    networks: [windhub]
    volumes:
      - kafka-data:/var/lib/kafka/data
    restart: unless-stopped

  redis:
    image: ${REDIS_IMAGE:-redis:unconfigured}
    hostname: redis
    profiles: [infrastructure]
    command: ["redis-server", "--appendonly", "yes"]
    networks: [windhub]
    volumes:
      - redis-data:/data
    restart: unless-stopped

  tdengine:
    image: ${TDENGINE_IMAGE:-tdengine/tdengine:unconfigured}
    hostname: tdengine
    profiles: [infrastructure]
    networks: [windhub]
    volumes:
      - tdengine-data:/var/lib/taos
    restart: unless-stopped

# Precreated physical network membership must be verified on the Ubuntu host.
networks:
  windhub:
    external: true
    name: windhub
  device_field:
    external: true
    name: device_field
  plant_control:
    external: true
    name: plant_control

volumes:
  nats-data:
  kafka-data:
  redis-data:
  tdengine-data:
  configuration-data:
  sink-data:
  collector-data:
  collector-reliable-data:
  commander-data:
  storage-data:
  generator-data:
```

配置数据库、服务参数、任务和协议点表均由 Configuration 提供；Compose 仅负责容器、命名、网络、卷、角色及必要引导环境。选取某个业务服务时禁止通过 `depends_on` 隐式启动 Configuration 或第三方基础设施。第三方镜像的 `unconfigured` 默认标签不可作为生产镜像，启用前必须提供实际验证的固定摘要。

## 6.3 配置清单字段

<p class="table-caption">表 6-1 配置清单字段</p>

| 参数 | 来源 | 约束 |
|---|---|---|
| `WINDHUB_IMAGE` | `deploy/.env` | 同一个固定的自有镜像 digest |
| `WIND_HUB_DEPLOY_ROOT` | 宿主机部署根 | CLI 容器与宿主机使用一致的绝对挂载路径 |
| `*_ID` | `deploy/.env` | 必须对应 Configuration SQLite 中存在的服务记录 |
| `G2_DEVICE_IP` / `G1_PLANT_IP` | 现场网络规划 | 两个不同 macvlan 的有效静态地址 |
| `NATS_IMAGE`、`KAFKA_IMAGE`、`REDIS_IMAGE`、`TDENGINE_IMAGE` | 第三方镜像清单 | internal 模式启用前必须经过固定摘要核验 |
| `KAFKA_CLUSTER_ID` | 新建 Kafka KRaft 集群 | 由运维初始化，不得覆盖已有数据卷的集群身份 |
| `WIND_HUB_*_TOKEN` | 运维环境 | 不进入镜像、源代码、日志或提交记录 |

业务点表、设备协议、采集任务、投递路由、物理模型及 Farm enabled 不复制到 Compose 或业务 YAML，统一采用当前 Configuration gRPC 契约。


# 7. Ubuntu 裸系统到全系统安装

## 7.1 主机调查和准备

目标 Ubuntu Server 24.04 LTS。先核对 CPU 架构、磁盘、物理网卡、交换机多 MAC 支持、工业协议网段及宿主路由，示例值不允许未经现场核验投入生产。

```bash
cat /etc/os-release
uname -m
ip -br addr
ip route
lsblk -f
df -h
```

## 7.2 从 Ubuntu 官方系统安装 Docker Engine 与 Compose（联网）

使用 Docker 官方 APT 签名源安装。已有 Docker 环境和数据时，不得自动删除或覆盖。

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker version
sudo docker compose version
```

## 7.3 完全离线环境

只有带有 `ubuntu-debs/` 完整 Docker 及 Compose .deb 依赖闭包的 Release 才可用于完全离线安装。该闭包必须在相同 Ubuntu 版本和 CPU 架构的干净系统中断网验证。第三方镜像和许可仍须现场单独提供。

```bash
sudo install -d -m 0750 /srv/wind-hub
sudo cp -a /media/release/. /srv/wind-hub/
cd /srv/wind-hub
sha256sum -c checksums.sha256
cd ubuntu-debs
sudo apt install ./*.deb
sudo systemctl enable --now docker
sudo docker load -i /srv/wind-hub/images/wind-hub.tar
```

## 7.4 复制 Release 与校验

联网部署也必须核验发布文件 SHA-256、manifest 中的镜像引用及加载后的 Docker 镜像 ID。已有活动 SQLite 和现场配置不得被 seed 覆盖。

```bash
sudo install -d -m 0750 /srv/wind-hub
sudo cp -a /media/release/. /srv/wind-hub/
cd /srv/wind-hub
sha256sum -c checksums.sha256
sudo docker load -i images/wind-hub.tar
sudo cp -n deploy/env.example deploy/.env
sudo chmod 0600 deploy/.env
```

在 `deploy/.env` 中配置固定镜像摘要、服务 ID、两个工业地址、各个不同的 Bearer Token、第三方凭据；不得把该文件提交到 Git。`WIND_HUB_CONFIGURATION_ADMIN_TOKEN` 为 Configuration 管理接口独立令牌，仅注入 Configuration 和 CLI；所有配置源表/View 查询、CRUD、备份及恢复需要该令牌，业务运行配置读取不需要管理员身份。缺失令牌时 Configuration 必须拒绝启动。

## 7.5 初始化目录与网络

以下 Bridge、macvlan 网段和物理网卡仅为示例，先调查存在的 Docker 网络并核验现场规划，不得重复创建或接管已有网络。

```bash
sudo docker network create -d bridge --subnet 172.28.10.0/24 windhub
sudo docker network create -d macvlan --subnet=192.168.40.0/24 --gateway=192.168.40.1 -o parent=enp2s0 device_field
sudo docker network create -d macvlan --subnet=192.168.50.0/24 --gateway=192.168.50.1 -o parent=enp3s0 plant_control
sudo docker network inspect windhub device_field plant_control
```

## 7.6 独立启动 Configuration

```bash
cd /srv/wind-hub/deploy
sudo docker compose --env-file .env -p windhub-config -f compose.yaml up -d --no-deps configuration
sudo docker compose --env-file .env -p windhub-config -f compose.yaml logs --tail=100 configuration
```

SQLite 仅首次初始化；必须分别验证 `Common.GetServiceStatus`、数据库 Schema/integrity/FK、Revision 和实际配置可用性。Configuration 不由 CLI 创建、关闭或升级。

随发行物的 SQLite 是默认禁用的示例/初始化配置，不保证其 `serv_*` Service ID、Task、设备及 PointTable 与现场 Compose 服务名一致。安装时必须先通过 Configuration Resource CRUD 以事务方式补齐实际 Service/Task/Device/Sink，并与 `deploy/.env` 中的各 `*_ID` 对齐；G2/G1 必须是相互独立的有效 Gateway Service，不能复用单一示例身份。各业务管理 `bind_host` 必须是受控 Docker Bridge 可访问的监听地址，不能使用示例 SQLite 中的 `127.0.0.1` 回环地址。CLI `deploy up` 对目标服务逐一执行 RuntimeConfig 预检；预检不通过不得启动。

## 7.7 启动 internal 中间件或校验 external

internal 模式下，先将 `NATS_IMAGE`、`KAFKA_IMAGE`、`REDIS_IMAGE`、`TDENGINE_IMAGE` 配置为实际验证的固定摘要，并提供有效 Kafka KRaft Cluster ID。四个第三方服务必须在独立 `windhub-infra` Project 管理。

```bash
sudo docker compose --env-file .env -p windhub-infra -f compose.yaml --profile infrastructure up -d --no-deps nats kafka redis tdengine
```

external 模式只验证连接和授权，不能启动、删除用户的外部中间件或 DCEMS。Kafka listeners、JetStream 存储及 TDengine 数据目录需要用实际镜像验证。

## 7.8 手动启动全部业务或选择模块

```bash
sudo docker compose --env-file .env -p windhub-business -f compose.yaml config --quiet
sudo docker compose --env-file .env -p windhub-business -f compose.yaml up -d --no-deps collector-realtime collector-reliable sink storage commander gateway-g2 gateway-g1 data-generator
sudo docker compose --env-file .env -p windhub-business -f compose.yaml ps
```

选择性部署仅从服务列表中删除不需要的业务服务或注释对应 Compose 段。各业务只使用 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 和必要的角色令牌/运行凭据，不读取历史业务 YAML。

## 7.9 CLI 启动与一键部署

CLI 独立运行在 `windhub-cli` Project 中，挂载 Docker Socket 以及宿主同路径的 `/srv/wind-hub`。以下命令通过统一镜像 ENTRYPOINT，执行现行 CLI 的部署操作：

```bash
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy validate
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy plan
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy up --all
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy status
```

`deploy up --all` 只选择 Compose 中实际定义的业务 Service；启动前必须检查 Configuration READY 和 Compose 配置。`deploy down --yes` 仅对 `windhub-business` Project 生效，不包含 `-v`，不会清理 Configuration、基础设施和数据卷。

## 7.10 真实验收

分别检查镜像 ID、Docker Project/网络归属、Configuration 当前配置、各服务 Common Info/Status、NATS/JetStream、Kafka、Redis、TDengine、G2/G1 工业协议连接及 DCEMS 的实际控制反馈。AGC/AVC/PFR、三出口联测、异常恢复及容量必须以现行跨模块测试设计的独立真实环境证据判定，不能以容器已启动代替 PASS。

## 7.11 EnergyManager 完整启动与复核

在独立 Configuration 已就绪、有效 Service 配置已提交、Redis 和 Commander/Gateway 依赖可用后，使用与其余业务一致的 Compose/CLI 命令启动 `energy-manager`。启动不改变 Configuration 的独立生命周期，也不自动启用遥控。通过 Common `GetServiceStatus`、`GetConfig`、`GetCapabilities` 核验实际配置、依赖和接口；再经授权显式控制使能及目标设置，订阅逐设备控制数据，并核对 Commander request_id、G2 模型响应和测量反馈。无法满足前置条件须如实记录 BLOCKED/NOT_READY，不以模拟命令补齐链路。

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

`deploy/build_release.py` 输出唯一 wind-hub OCI 镜像 tar、固定镜像 digest、生产 Compose、两份引导 YAML、SQLite 初始库、`USAGE.txt`、`manifest.json` 与 `checksums.sha256`；选用 `--ubuntu-packages` 时包含完整的 `ubuntu-debs/` 依赖目录。构建时校验镜像完整摘要并禁止覆盖既有 release。第三方 NATS/Kafka/Redis/TDengine/DCEMS 镜像、现场秘密与许可均不打包。发行物必须可脱离源码仓库部署；验收分别核对 `sha256sum -c checksums.sha256`、单镜像全部角色、真实 Compose 解析、Configuration 初始化和三出口业务状态，不能以 Docker Running 冒充业务验收。

## 11.1 G1/G2 与 DCEMS 完整交付边界

<p class="table-caption">表 11-1 生产部署及 DCEMS 接入交付核对</p>

| 交付对象 | 必备内容与验证方法 | 不纳入 wind-hub Release 的对象 |
|---|---|---|
| wind-hub | 唯一 OCI 镜像、全部可选择业务角色、Configuration/CLI 引导及统一 Compose | 现场 PLC 固件 |
| 当前配置 | Configuration SQLite 种子、版本及结构完整性校验、Service/Task/PointTable/地址映射 | 历史 YAML 配置仓库 |
| 工业网络 | G2 的 device_field、G1 的 plant_control，均通过可信 bridge 管理 gRPC | 实际第三方工业设备 |
| 三出口 | Sink→Redis、Sink→G1 Modbus、Sink→Kafka→Storage→TDengine 真实连通 | 第三方消息中间件镜像 |
| DCEMS | 固定工业协议输入和控制映射、设备/寄存器身份、采样与控制双向验证 | DCEMS Vendor 镜像、授权密钥和私有数据库 |
| 全链路证据 | 同源 run_id、三出口读回、DCEMS 真正控制、Commander 请求级结果、DG 物理反馈 | 以 Mock 替代任何正式链路 |

DCEMS 的私有安装与版本管理不由 wind-hub CLI 管理；其输入测点和控制映射的现场可用性需在部署验收中由工业协议真实读写验证。许可证缺失或现场网络不可达时相应用例标记 BLOCKED，不能据此把 wind-hub 的其他独立模块错误裁为失败，也不能将完整闭环判 PASS。

# 12. 测试与验收：部署测试用例及可观察验收

本章遵循总体逻辑架构设计第 9 章的唯一测试制度。脚本参数、打包/文件校验在 `tests/scripts/deployment/` 与 `tests/scripts/release/`；真实系统安装、Compose、配置服务和业务运行验收在 `tests/e2e/deployment/`。不得以脚本 dry-run 或 Mock 容器代替 Ubuntu 裸机安装及真实工业网络验收。

<p class="table-caption">表 12-1 部署业务与测试用例追溯</p>

| UC | TC | 需求及输入 | 执行事件 | 拒绝/异常分支 | 独立可观察验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|
| DEP-UC-001 | DEP-TC-001-01 | Ubuntu 裸机准备、Docker/Compose 安装、完整发行包校验 | 对照发行清单执行实际安装并核对所有文件摘要 | 错误镜像摘要、文件损坏必须阻止部署 | 安装可重现，镜像摘要与文件校验一致 | 真实 Ubuntu、Docker/Compose、发行包与网络权限 | `e2e/functional` | 待运行收集核实 |
| DEP-UC-002 | DEP-TC-002-01 | 创建 bridge、G1 plant_control 与 G2 device_field macvlan | 启动真实 G1/G2 网络和工业端口并尝试越权互通 | 错误物理网口与跨角色访问必须拒绝 | G1_SERVICE_ID/G2_SERVICE_ID 不同且绑定分别是 plant_control/device_field；错误网段、角色交换和 Task 指向错误 Service 必须在预检失败；真实物理网卡工业互通与隔离可验证 | 真实 Ubuntu 双工业网卡、macvlan 和隔离设备 | `e2e/functional` | 待运行收集核实 |
| DEP-UC-003 | DEP-TC-003-01 | Configuration 独立启动、SQLite seed 初始化及健康验证 | 启动 Configuration、查询 Common，再调用 CLI --all | 无效 Seed/外键拒绝；CLI 不启动 Configuration | ID/外键闭包一致，Common READY，不被 CLI --all 误启停 | 隔离配置数据库、真实容器引擎 | `e2e/functional` | 待运行收集核实 |
| DEP-UC-004 | DEP-TC-004-01 | 手动 Compose 与 CLI 选择性启动相同业务集 | 依次以 Compose 与 CLI 启动完全一致的服务集并对比 | 不允许隐式依赖启动或错误的配置引用 | 实际业务容器与参数等价，真实末端可读回 | 固定 config_hash 和真实业务容器 | `e2e/functional` | 待运行收集核实 |
| DEP-UC-005 | DEP-TC-005-01 | 升级、备份、恢复和选择性删除；故障/恢复的注入持续时间、观察窗口在用例配置中记录 | 实施升级、恢复、选择性停止并复核外部资源；记录故障注入起止、恢复时刻、数据校验结果 | 损坏备份/外部资源不可被静默删除 | 不破坏外部服务、Vendor、持久数据和独立 Configuration；对升级/备份或 Vendor 授权所涉及的数据完整性、权限与资源安全不变量独立验收 | 独立测试发行包与可恢复持久数据 | `e2e/reliability` | 待运行收集核实 |
| DEP-UC-006 | DEP-TC-006-01 | 发行包生成、镜像构建、Compose 静态解析 | 从仓库根构建并独立验算最终镜像与静态 Compose | 新增可执行的负向 pytest：在隔离 Docker 环境运行 `docker build -f deploy/Dockerfile deploy`，断言非零退出且失败确因根构建输入缺失；正确命令须明确 `.` 为上下文。该测试未真实收集和执行前记录为 `MISSING`，不能以 Dockerfile 静态检查冒充通过。检查正式镜像只含根源码，部署输出不能包含 deploy/src 镜像副本 | 文件、依赖与参数契约合法，失败明确退出 | 仓库根 src、Docker builder、发行脚本 | `module/functional` | 待运行收集核实 |
| DEP-UC-007 | DEP-TC-007-01 | DCEMS 外部系统边界及许可缺失；外部 Vendor 镜像、有效/无效许可与部署命令；故障/恢复的注入持续时间、观察窗口在用例配置中记录 | 启动部署并验证真实 Vendor 联测资格；记录故障注入起止、恢复时刻、数据校验结果 | 不得私自修改或启停 Vendor；缺许可 BLOCKED | 清楚区分外部授权阻塞与 wind-hub 服务通过；对升级/备份或 Vendor 授权所涉及的数据完整性、权限与资源安全不变量独立验收 | 实际隔离部署环境，明确 Vendor/网络前置 | `e2e/reliability` | 待新增或收集核实 |
| DEP-UC-008 | DEP-TC-008-01 | 部署前置校验及失败回滚；非法镜像、网段冲突、缺失依赖 | 执行预检和部署失败恢复 | 不能残留未授权端口、半完成资源 | 回滚后持久数据完整、退出码正确 | 实际隔离部署环境，明确 Vendor/网络前置 | `module/functional` | 待新增或收集核实 |

上表定义正式 TC；仅由真实 pytest 收集和独立验收证据闭合其 nodeid。


WSL2 bridge 替代 macvlan 的测试只能验证虚拟隔离栈，不等价于 DEP-UC-002 的现场验收。缺少独立 Docker socket、真实网卡、合法 DCEMS 许可时应记录具体 BLOCKED/NOT_RUN，不能跳过必测项。正式测试必须固定发行版本、镜像 digest、配置 hash、网段、端口、Docker/Compose 版本和实际设备拓扑。

## 12.1 部署源码与构建上下文检查

生产源码唯一目录为仓库根目录 `src/`。`deploy/src/` 不属于版本管理中的正式文件、发布包或运行目录；部署脚本仅使用 `deploy/` 下的固定发布输入文件，Dockerfile 从根构建上下文复制根目录 `src/`。出现本地 `deploy/src/` 时应先检查是否包含未提交工作或用户数据；在确认为冗余副本后清理，不能用忽略规则掩盖重复源码。只有真实 root `src/` 才参与编译、静态检查、发布与部署。已有 Dockerfile 通过根目录 `pyproject.toml`、`poetry.lock`、`README.md`、`src/`、`scripts/generate_rpc.py` 的 COPY 契约对错误构建上下文作失败闭环；不另增重复的发布构建包装器。严禁以 `deploy/` 作为 Docker 构建上下文；真实构建验证应从仓库根目录执行 Docker build，并核验最终镜像内为单套源码。


## 12.2 EnergyManager 部署与安全闭环验收

以下场景的结果只能来自真实运行与外部独立读回。当前 `deploy/compose.yaml` 仍无 EnergyManager 角色，因此该条目在生产 Compose 同步前标记为待实现/阻断，不得以文档示例判定通过。每个测试应记录 `deployment_id`、Service ID、实际网络、配置修订、Commander request_id、设备反馈时间、故障注入和恢复证据。

<p class="table-caption">表 12-2 EnergyManager 部署与安全闭环验收（测试 ID、场景）</p>

| 测试 ID | 场景 | 核心断言 | 证据 |
|---|---|---|---|
| DEP-EM-01 | Compose 全量声明及角色启动 | `energy-manager` 在唯一 Compose 中、使用同一镜像且引导参数一致；不被缺省注释遗漏 | 配置渲染、容器启动记录 |
| DEP-EM-02 | Configuration 未就绪、Redis 或 Commander 故障 | 不会产生未经授权的新控制；实际健康与依赖状态准确 | GetServiceStatus、日志、Command 查询 |
| DEP-EM-03 | CLI Common、遥控、遥调、订阅 | 八项公共接口与三项专用 RPC 由真实服务提供，权限和执行边界可验证 | RPC 结果、授权拒绝与订阅记录 |
| DEP-EM-04 | 真正执行闭环 | Redis 状态 → EnergyManager → Commander → Gateway G2 → DG/设备反馈可关联，不能把受理当功率达标 | 源事件、周期 ID、request_id、测量反馈 |
| DEP-EM-05 | 和 DCEMS 控制通路共存 | 两种控制需求经过统一 Commander 设备权限、Fencing 与状态裁决，无冲突并发绕行 | 并发请求及逐项执行结果 |

测试属于部署设计的目标验收矩阵，不表示现有生产镜像已包含 EnergyManager 入口。若入口或配置 Schema 尚未实现，记录明确的设计—代码差异，不伪报通过。

