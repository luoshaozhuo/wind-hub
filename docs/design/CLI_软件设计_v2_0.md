<h1 class="title">CLI 软件设计</h1>

<p class="subtitle">v2_0 · 20261205 · 20261127 实现契约与验收状态校核</p>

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
  - 1.1. 字体约定
  - 1.2. 绘图约定
  - 1.3. 公式约定
  - 1.4. 代码约定
- 2. 软件设计指导原则与编制方法
  - 2.1. 总则
  - 2.2. 需求体系及描述规范
  - 2.3. 4+1 架构视图：内涵、外延与表达规范
  - 2.4. 测试设计方法、组织及验收规范
- 3. 软件需求
  - 3.1. 原始需求
  - 3.2. 分类需求
  - 3.3. 追溯与接口归属
  - 3.4. 现行约束：CLI 角色和操作需求
- 4. 用例视图
  - 4.1. 系统上下文
  - 4.2. UC-01 启动 Shell 并执行命令
  - 4.3. UC-02 管理容器或 Linux 服务进程
  - 4.4. UC-03 查询服务身份、健康与能力
  - 4.5. UC-04 维护 Configuration 当前配置
  - 4.6. UC-05 检查、导出和恢复 Configuration 数据库
  - 4.7. UC-06 查询 Collector 设备、测点与采集任务
  - 4.8. UC-07 控制 Collector 采集任务
  - 4.9. UC-08 跨模块实时值与运行状态监视
  - 4.10. UC-09 查询并控制 Sink Delivery
  - 4.11. UC-10 查询和控制 Industrial Gateway
  - 4.12. UC-11 查询与控制 Data Generator
  - 4.13. UC-12 诊断单个 Service 的链路
  - 4.14. UC-13 诊断跨服务数据链路
  - 4.15. UC-14 经 Commander 现场写入与查询结果
  - 4.16. UC-15 执行三种本地网络探测
  - 4.17. UC-16 查看运行指标、事件与发布情况
- 5. 逻辑视图
  - 5.1. 组件职责与依赖
  - 5.2. 关键数据与状态模型
- 6. 进程视图
  - 6.1. 运行时结构及所有权
  - 6.2. 运行生命周期
  - 6.3. 典型实时监视时序
  - 6.4. 超时、取消与恢复
- 7. 开发视图
  - 7.1. 目标代码组织（命令工具架构）
  - 7.2. 静态依赖关系
  - 7.3. Core 能力复用及差异处置
- 8. 物理视图（部署视图）
  - 8.1. 现行约束：统一 Docker/Compose 拓扑
  - 8.2. 现行约束：业务部署选择与一键启动
- 9. CLI 客户端接口适配设计
  - 9.0. 宽表接口迁移
  - 9.1. 客户端通信与边界
  - 9.2. RPC 调用映射
  - 9.3. Gateway 变量更新的租约语义
  - 9.4. 当前配置管理与现场控制边界
  - 9.5. 契约缺口处理
  - 9.6. 冻结接口与客户端行为（规范性）
- 10. 交互式命令与终端呈现设计
  - 10.1. 交互式 Shell 约定
  - 10.2. 命令树及参数规范
  - 10.3. 启动、服务状态与生命周期输出
  - 10.4. 当前配置管理及数据库操作输出
  - 10.5. Collector 对象查询和实时监视输出
  - 10.6. Commander 与 Sink 输出
  - 10.7. Gateway 与 Data Generator 输出
  - 10.8. 远程诊断与跨服务链路输出
  - 10.9. 本地三种网络探测输出
  - 10.10. 运行指标与事件输出
  - 10.11. 通用异常、JSON 与退出码
  - 10.12. 仿真变量目录与运行时更新命令
  - 10.13. 现行约束：CLI 运行模式和引导
  - 10.14. 现行约束：命令语法与输出
- 11. CLI 自身配置与运行参数
  - 11.1. CLI 自身引导与当前配置来源
  - 11.2. CLI 配置示例（目标字段）
  - 11.3. 命令入口
  - 11.4. Data Generator 配置来源与设备模型展示
  - 11.5. BusinessPoint 一对一映射与配置维护门禁
  - 11.6. 现行约束：当前配置管理
  - 11.7. 现行约束：业务 Reload 与实际状态
  - 11.8. 现行约束：运行依赖与错误
- 12. 关键技术契约
  - 12.1. 当前 SQLite 数据库的检查、导出和恢复
  - 12.2. CLI 本地一次性网络探测
  - 12.3. 跨模块数据监视、写入与远程诊断边界
  - 12.4. Core 复用的错误与结果适配
- 13. 安全与可观测性
  - 13.1. 现行约束：安全与容器管理
  - 13.2. 现行约束：命令状态与异常返回
- 14. 测试与验收
  - 14.1. 测试依据与层级
  - 14.2. System Test：全 UC 与场景追溯矩阵
  - 14.3. 技术约束补充 System Test
  - 14.4. 真实运行时环境及验收
  - 14.5. 执行与验收判定
- 15. 需求追溯与公共接口验收
  - 15.1. 需求—用例—命令—System Test 追溯
  - 15.2. 公共接口与能力验收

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


# 2. 软件设计指导原则与编制方法

本章规定本设计书的编制准则，不是特定系统的内部实现说明，也不要求按传统瀑布流程开发。后续章节必须以需求为依据；非适用事项应注明理由，不机械增加模块或抽象。

## 2.1 总则

本节规定软件设计书的编制原则、设计深度和工作流程。软件设计以需求为依据，以架构视图组织设计内容，以明确的行为与接口契约约束实现，并通过测试与验收验证设计目标。优先采用简单、安全、高效的方案，避免无依据的功能扩展和过度设计。

### 2.1.1 需求驱动原则

软件设计必须来源于已确认的需求，不应从技术方案反向编造需求。

<p class="table-caption">表 2-1 需求驱动设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 需求依据 | 关键功能、技术机制和质量约束应能够追溯至需求 |
| 设计范围 | 不擅自增加功能或扩大系统职责 |
| 需求分解 | 原始需求与分类需求保持完整、一致 |
| 设计取舍 | 同样满足需求时，优先选择职责更少、依赖更少的方案 |
| 需求变更 | 新增或改变系统行为时，先核对需求，再修订相关设计 |

### 2.1.2 职责与边界明确原则

系统及组件必须具有清晰的职责、依赖方向和状态所有权。

<p class="table-caption">表 2-2 职责与边界设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 系统边界 | 明确本系统负责什么、不负责什么 |
| 组件职责 | 重要职责有明确的负责组件，避免重复承担 |
| 状态所有权 | 关键状态具有明确的权威来源和修改责任 |
| 接口边界 | 区分内部接口、对外接口与外部依赖 |
| 依赖控制 | 避免循环依赖和不必要的跨层访问 |
| 简单性 | 不因假设性的扩展需要增加抽象、兼容层或冗余实现 |

### 2.1.3 行为与契约确定原则

设计应消除影响正确性的重要歧义，但不规定无关的私有方法。

<p class="table-caption">表 2-3 行为与契约设计要求</p>

| 设计对象 | 必须明确的内容 |
|---|---|
| 业务操作 | 触发条件、输入、反馈、业务输出及处理规则 |
| 接口 | 参数、类型、返回值、错误、超时及版本语义 |
| 状态 | 状态定义、转换条件、终态与非法转换 |
| 数据 | 数据结构、约束、所有权、一致性与生命周期 |
| 并发操作 | 执行顺序、同步条件、互斥范围与竞争裁决 |
| 异常操作 | 失败条件、处理结果、恢复行为及禁止行为 |

同一契约应有唯一的规范定义位置，其他章节通过引用关联，不重复规定矛盾规则。

### 2.1.4 资源与异步操作安全原则

异步操作的业务结果、底层执行活动和资源生命周期必须分别判断。

<p class="table-caption">表 2-4 异步操作与资源管理原则</p>

| 概念 | 定义及设计要求 |
|---|---|
| 操作逻辑终结 | 业务层已形成最终处理结果，不代表底层活动已经结束 |
| 底层 I/O 安全结束 | 有可信证据表明相关 I/O 不再继续执行或产生新的相关资源访问 |
| 安全隔离 | 通过可验证措施，使未结束操作无法与后续操作发生有害冲突 |
| 资源所有权 | 明确谁创建、持有、跟踪和释放资源 |
| 资源安全释放 | 满足安全结束或可信隔离条件后，才允许释放或复用可能产生冲突的资源 |

核心原则：操作超时不等于底层 I/O 结束；未确认 I/O 安全结束或隔离前，不得释放可能引发冲突操作的执行资源。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["发起异步操作"] --> B{"规定时间内完成?"}
    B -->|是| C["核实底层 I/O 已安全结束"]
    B -->|否| D["记录超时或结果不确定"]
    D --> E["资源所有者继续跟踪底层活动"]
    E --> F{"I/O 已安全结束或可信隔离?"}
    F -->|否| G["保持必要的资源占用与冲突保护"]
    G --> E
    F -->|是| H["安全释放或复用资源"]
    C --> H
```

<p class="figure-caption">图 2-1 异步操作超时与资源安全释放流程</p>

对异步操作应区分超时、取消、异常和正常结束；不能仅凭调用方返回、Future/Task 取消或连接状态判断底层 I/O 已安全结束。

### 2.1.5 性能与资源有界原则

性能设计围绕明确的负载与质量要求展开，而不是无依据地增加并发或缓存。

<p class="table-caption">表 2-5 性能与资源有界设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 负载模型 | 明确请求规模、并发规模、数据量及运行条件 |
| 容量约束 | 队列、线程、Task、连接、缓存及存储资源应有合理边界 |
| 背压 | 资源不足时明确等待、拒绝、丢弃或降级策略及适用条件 |
| 缓存 | 明确缓存用途、权威数据来源、失效与容量策略 |
| 性能指标 | 明确时延、吞吐、资源占用及测量口径 |
| 性能取舍 | 不得以违反正确性、安全性和可靠性约束换取性能 |

### 2.1.6 故障可控与恢复原则

设计应覆盖正常运行及合理预期的异常场景，明确故障影响范围和恢复条件。

<p class="table-caption">表 2-6 故障与恢复设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 故障识别 | 明确可能的超时、通信失败、存储失败、任务异常和进程崩溃 |
| 故障隔离 | 限制故障传播，避免无关组件或资源被错误影响 |
| 状态可信 | 不将未知状态解释为确定成功或失败 |
| 重试与恢复 | 明确允许重试的条件，禁止可能产生危险副作用的盲目重试 |
| 持久化恢复 | 规定异常中断后的数据一致性及状态恢复规则 |
| 生命周期 | 明确启动、就绪、运行、关闭和重启期间的异常处理 |
| 失效行为 | 无法恢复时应有明确的降级、阻塞或停止服务条件 |

### 2.1.7 横切能力非侵入式原则

日志、审计、指标、追踪、权限校验等横切能力应与核心业务逻辑分离，优先通过统一的边界组件、装饰器、中间件或独立服务实现，不应将重复的技术处理流程散布在业务代码中。非侵入式不等于隐藏业务约束：凡影响业务准入、执行结果、事务一致性或故障处理的规则，必须在业务契约中明确，并保留必要的显式调用点。

<p class="table-caption">表 2-7 横切能力非侵入式设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 职责分离 | 业务组件负责业务规则与状态转换；横切组件负责统一的记录、采集、校验与传输机制 |
| 边界统一 | 在服务入口、应用服务边界、消息发布边界等明确位置接入横切能力，避免各业务分支重复编排 |
| 最小侵入 | 不为记录日志、采集指标或传播追踪上下文而改变业务方法的核心控制流程和返回语义 |
| 审计正确性 | 审计事件的业务含义及产生时机由业务契约定义；持久化、投递、重试等通用机制与业务处理解耦，同时保证要求的一致性 |
| 故障影响 | 明确横切能力故障时的阻断、降级或重试规则；不得默认其失败不会影响业务，也不得默默吞掉必须处理的错误 |
| 可读性与验证 | 业务代码能够直接体现主流程；横切处理可独立测试，端到端测试验证其与业务契约一致 |

不为追求形式上的非侵入而引入复杂框架或过多抽象；简单、清晰的显式边界优先于难以追踪的隐式执行机制。

### 2.1.8 公共能力复用与冗余控制原则

优先使用符合需求的标准库、成熟软件包、现有工具及公共组件；相同且稳定的职责才提炼为公共能力，不重复发明、不为假设性扩展提前设计框架。

<p class="table-caption">表 2-8 公共能力复用与冗余控制要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 复用优先 | 先评估现成组件是否满足功能、安全、性能及维护要求，再决定是否自行实现。 |
| 提炼公共职责 | 多模块存在稳定相同的职责时统一实现；业务规则留在所属业务模块。 |
| 控制依赖 | 核查成熟度、许可证、版本、安全维护及引入成本。 |
| 控制抽象 | 避免仅为减少少量重复而引入复杂框架或多层转发。 |
| 清理冗余 | 统一能力落地后删除重复、废弃和不必要的兼容实现。 |

### 2.1.9 图表表达与设计一致性原则

设计优先使用合适的图形和表格表达结构、流程、时序、状态及约束，图表不能代替必要的精确定义。

<p class="table-caption">表 2-9 图表表达与一致性设计要求</p>

| 设计要求 | 具体规定 |
|---|---|
| 视图完整 | 使用 4+1 架构视图组织系统设计，覆盖适用内容 |
| 图形选择 | 根据表达目的选择结构图、状态图、时序图、活动图等 |
| 图表一致 | 图形、表格和正文不得相互矛盾 |
| 跨章节一致 | 同一接口、状态、参数及资源规则保持一致 |
| 设计深度 | 明确影响系统行为的契约，允许自主选择内部实现细节 |
| 可验证性 | 关键设计要求应能够对应测试条件与验收证据 |

### 2.1.10 软件设计工作流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["识别系统边界与用例"] --> B["描述原始需求"]
    B --> C["分类分解与一致性检查"]
    C --> D["4+1 架构设计"]
    D --> E["细化关键技术契约"]
    E --> F["测试设计与验收标准"]
    F --> G{"设计完整、一致、可验证?"}
    G -->|否| H["修订相关需求或设计"]
    H --> B
    G -->|是| I["形成软件设计基线"]
```

<p class="figure-caption">图 2-2 软件设计编制流程</p>

工作流程允许迭代，不要求传统瀑布式阶段。发现缺口或冲突时直接修订相关需求、架构视图或契约，不通过追加覆盖性条款解决。

## 2.2 需求体系及描述规范

需求采用“识别用例 → 逐条描述原始需求 → 分类分解 → 总分一致性检查”的方法。用例应从外部使用者及运行场景出发，覆盖适用的部署、启动、正常使用、配置、运维、正常关闭、重启及异常恢复过程；不局限于业务 RPC，也不将内部技术机制机械列为用例。用例识别属于需求分析，第 4 章用例视图负责表达参与者、边界及用例关系。

<p class="table-caption">表 2-10 原始需求描述字段</p>

| 字段 | 描述要求 |
|---|---|
| 编号 | 唯一原始需求标识，例如 `UR-01` |
| 名称 | 准确概括使用者需要的能力或运行场景 |
| 请求方（Requester） | 发起操作的外部系统、服务或接口，如 CLI、gRPC 客户端、进程管理系统；不要求是自然人 |
| 输入（Input） | 请求方向本系统提供的数据、参数和信息 |
| 反馈（Response） | 本系统返回请求方的确认、状态、结果及错误信息 |
| 目标方（Destination） | 接收本系统业务输出的外部系统、消息中间件或现场设备；没有时标记“不适用” |
| 业务输出（Output） | 本系统发往目标方的数据、消息或控制指令；没有时标记“不适用” |
| 业务规则（Business Rules） | 正常与异常业务处理、前置条件、执行顺序及结果判定 |
| 约束（Constraints） | 性能、可靠性、安全和横切能力的要求，尤其审计；描述应独立于具体技术实现 |

反馈与业务输出必须分开：反馈面向请求方，业务输出面向目标方；请求方与目标方可有多个，且请求方断连不必然撤销已接受的业务操作。

<p class="table-caption">表 2-11 分类需求体系与描述重点</p>

| 类别 | 核心问题 | 典型要求 |
|---|---|---|
| 功能需求（Functionality） | 系统提供什么行为 | 对外能力、业务流程、业务规则、输入输出与状态反馈 |
| 性能需求（Performance） | 运行速度与资源上限 | 时延、吞吐、并发、调度、公平性、容量、背压、资源消耗、扩展能力 |
| 可靠性需求（Reliability） | 故障时如何保持正确与恢复 | 容错、超时、重试、请求关联、事务、持久化、故障恢复、可用性、未结束操作的资源管理 |
| 安全需求（Safety & Security） | 如何防止危险或非法控制 | 控制权、互锁、失效安全、认证、授权、通信及数据安全 |
| 横切能力（Cross-cutting Concerns） | 如何观测、管理与追责 | 审计（操作证据、可靠投递、完整性、追溯）、日志、指标、追踪、配置、版本、可测试性、可维护性 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A[识别系统边界与外部参与者] --> B[识别部署、使用与运维用例]
    B --> C[逐条描述原始需求 UR]
    C --> D[分解功能、性能、可靠性、安全与横切能力需求]
    D --> E{总分完整且一致?}
    E -->|否：补充或澄清| B
    E -->|是| F[形成可追溯的分类需求]
```

<p class="figure-caption">图 2-3 需求识别、分解与一致性检查流程</p>

分类需求必须从原始需求的输入、反馈、业务输出、规则和约束中推导，不得遗漏、矛盾或未经确认增加能力；多条原始需求的共同约束可以合并，但必须保留来源编号。每条分类需求应给出可核验条件，性能要求还需明确测量口径，不虚构现场阈值。审计应独立于普通日志定义，不得以运行日志代替审计证据。

需求分类与设计专题是不同维度：启动、正常关闭、重启及 Reload 属于跨需求的运行生命周期设计，统一在进程视图展开；相应行为和质量约束分别由原始需求及分类需求追溯。

## 2.3 4+1 架构视图：内涵、外延与表达规范

<p class="table-caption">表 2-12 4+1 架构视图的职责与成果</p>

| 视图 | 关注范围 | 主要成果 | 不应混淆 |
|---|---|---|---|
| 用例视图（+1） | 参与者、系统边界、典型/异常场景 | 系统上下文、用例、业务流程 | 不负责线程调度 |
| 逻辑视图（Logical） | 组件职责、模型、接口、状态规则、依赖 | 组件图、类/数据关系、状态图 | 不等于源码目录树 |
| 进程视图（Process） | 进程、线程、Event Loop、Task、协作、生命周期、同步、并发、资源、背压、缓存、故障恢复 | 运行结构图、任务所有权表、时序/状态/活动图、资源预算 | Task 不等于 OS 线程；图名须区分标准 UML 与示意图 |
| 开发视图（Development） | 软件模块边界、层次、静态依赖、公共契约与复用关系 | 模块图、依赖图、模块职责表 | 不描述真实并发拓扑，也不列现有代码修改清单 |
| 物理视图（Physical/Deployment） | 节点、进程部署、存储、网络、控制权和现场外部依赖 | 部署图、网络/故障域/外部依赖表 | 不是现场设备内部物理结构模型 |

### 2.3.1 用例视图的场景编写规范

用例以参与者的完整业务目标为单位组织，而非以原始需求、RPC 或内部模块为单位逐条改名。一项用例可以关联多项原始需求；一项原始需求也可以由多个业务场景共同覆盖。用例视图回答“在具体业务场景中系统如何工作”，不代替逻辑视图、进程视图和数据设计。

<p class="table-caption">表 2-13 业务场景用例的必备描述要素</p>

| 要素 | 编写规定 |
|---|---|
| 用例身份与目标 | 给出唯一编号、业务场景名称及参与者要达成的可观察目标；名称使用业务活动，不使用内部机制命名 |
| 参与者与触发条件 | 列明实际发起操作的外部角色；内部定时任务、恢复及发布等自动步骤不得虚构外部参与者 |
| 前置条件 | 列明系统就绪、授权、配置或数据存在等必要条件；不得混入未确认的实现假设 |
| 主业务流程 | 以 Mermaid 业务活动图（flowchart）为主要表达，覆盖触发、校验、关键处理、反馈及后置结果；以判断节点表达重要分支，避免大段编号文字复述 |
| 分支与异常流程 | 在活动图中呈现影响业务结果的主要异常出口；罕见或不宜展开的异常在简明说明表中概括，避免为了完整而画出所有技术异常 |
| 后置条件 | 明确成功和失败之后的业务状态、外部可见结果、未完成事项及后续查询方式 |
| 需求追溯 | 标明相关 UR；核对全部 UR 在真实场景中得到覆盖，但不要求 UR 与 UC 一一对应 |

跨用例共享的内部机制（如存储、审计发布和调度）应作为相关业务流程中的自动步骤或支撑行为描述；只有存在独立业务目标时才另立用例。应避免将一串 gRPC 方法名或 CRUD 操作直接当作完整用例，也不得在用例章节展开线程、锁、表结构及类方法等实现细节。

用例的正文采用“一张业务活动图 + 一张简明用例说明表”的表达形式。活动图包含主路径、必要判断以及重要异常分支；图中节点使用业务动作，不展开展示内部类、锁和数据库事务。说明表只填写参与者、业务目标、前置条件、主要异常、后置条件及关联需求。业务分支已在图中完整表达时，不再重复书写大段“主业务流程”和“异常流程”；复杂跨参与者消息时序可在独立小节补充时序图。图题和表题按文档约定独立编号。

进程视图应按四个设计专题组织，而不是按需求类别重复划分：

<p class="table-caption">表 2-14 进程视图的四类设计专题</p>

| 专题 | 必须明确的设计对象 | 推荐表达 |
|---|---|---|
| 运行时结构 | 进程、线程、Event Loop、Task、线程池、组件与资源所有权 | 分层运行结构图、Task 职责表 |
| 运行生命周期（Runtime Lifecycle） | 启动、初始化、就绪、运行、Reload、正常关闭、重启及其阶段转换 | 生命周期状态图、启动/关闭/Reload 时序图 |
| 并发与资源管理 | Task 协作、队列、通知、同步、调度、容量限额、背压、缓存及释放 | 任务协作时序图、资源与背压策略表 |
| 异常与恢复 | 超时、取消、故障隔离、未收敛 I/O、崩溃恢复与降级 | 故障状态图、异常裁决矩阵 |

各专题共享同一运行模型，明确创建者、所有者、同步关系和退出条件；不因分节而重复定义状态或资源。生命周期是进程视图的独立设计专题，不是第六类需求。

图表仅使用其可准确表达的语义：结构关系用 Mermaid Flowchart；行为交互用 Sequence Diagram；状态约束用 State Diagram；条件控制用活动/流程图。图题说明对象、范围及图类型。关键质量属性贯穿各视图，不能只写在单独的“非功能要求”段落。

## 2.4 测试设计方法、组织及验收规范

测试以正式 UR、UC、接口与业务不变量为依据，实行 **范围 × 目标** 两维独立分类，物理目录按模块和业务域组织，不按测试层级分目录。全系统的唯一规则及完整目录以《wind-hub 总体逻辑架构设计》§9.2～9.5 为准。

<p class="table-caption">表 2-15 测试范围、目标与目录归属</p>

| 范围 Marker | 物理归属 | 验证范围 |
|---|---|---|
| `unit` | `src/<module>/t/` | 纯算法、函数、类与最小行为；可使用受控替身 |
| `module` | `src/<module>/t/` | 单模块全部正式用例，真实模块边界，外部依赖按用例说明隔离 |
| `cross_module` | `tests/cross_module/` | 两个及以上正式模块真实协同，但未贯通规定最终出口 |
| `e2e` | `tests/e2e/` | 真实来源激励、正式完整链路和独立最终出口，无 Mock |
| 脚本测试 | `scripts/t/` | 工具脚本的行为、参数、异常和真实依赖 |

<p class="table-caption">表 2-16 测试 Marker 与追溯规范</p>

| 项目 | 规定 |
|---|---|
| 范围 | 每一可收集 pytest 节点恰好一个 `unit/module/cross_module/e2e` |
| 目标 | 每一可收集 pytest 节点恰好一个 `functional/performance/reliability` |
| 辅助属性 | 协议、真实环境、权限、故障注入和 Reload 等必要条件，不能替代范围与目标 |
| 目录归属 | 模块专属测试放自身 `t/`；全链路/跨模块只在顶层 `tests/` |
| 测试标识 | 为设计 UC、场景和实际 pytest nodeid 建立双向映射，参数化测试逐实例计数 |
| 执行证据 | SHA、配置/镜像摘要、实际命令、预期和观测、日志路径、PASS/FAIL/SKIP/NOT_RUN/BLOCKED |
| 容量与故障 | 性能先按真实工况建立能力基线；可靠性明确注入、观测窗口、恢复及资源/控制安全不变量 |

旧 `component/integration/system` 不作为正式范围 Marker；测试目录迁移前可保留既有可执行文件和结果，但不得把旧标识当作已符合新目标结构。

### 2.4.1 需求、业务用例与验收追溯

<p class="table-caption">表 2-17 各范围的设计依据与判据</p>

| 范围 | 设计依据 | 必须独立证明 |
|---|---|---|
| Unit | 详细算法、状态机和局部不变量 | 正常、边界与不合法输入 |
| Module | 原始需求 UR、完整用例 UC 和模块内部契约 | 每项正式 UC 主流程、拒绝、异常、边界、资源收敛及恢复 |
| Cross-module | 双方接口、调用身份、数据所有权和跨模块协调 | 真实生产模块间的因果关联及确认边界 |
| E2E | 全链路设计、实际现场接口与终端业务结果 | 真实 DG/G2/Collector/Sink/三出口及真实 DCEMS 控制回路，禁止替身 |

每项正式 UC 必须关联至少一项可观察模块测试及必要的跨模块或 E2E 证据；用例覆盖率、执行率和通过率分别报告。未运行或依赖阻断不计 PASS，不通过删减用例或放宽已经批准的指标解决实现缺口。模块测试允许使用按场景声明的替身，完整 E2E 严格采用 NO_MOCK_FULL_CHAIN。

<p class="table-caption">表 2-18 需求—用例—测试验收矩阵规范</p>

| 字段 | 要求 |
|---|---|
| UR、UC 与场景 | 有稳定编号，列出正常、异常、边界和恢复场景 |
| 契约依据 | 实际接口、字段、状态及相关技术章节 |
| 测试节点 | 实际 pytest nodeid 或明确标为待核验的候选 |
| 范围与目标 | 符合二维 Marker，且实际收集结果可复核 |
| 输入与环境 | 配置、真值、进程、设备、协议及必要授权 |
| 业务观察与断言 | 真实状态、数据、时间、拒绝与资源安全判据 |
| 结果与证据 | PASS/FAIL/SKIP/NOT_RUN/BLOCKED 分开记录，附运行身份及日志 |

追溯链为 **UR → UC/规定场景 → 适当范围的测试 → 实际结果及独立证据**。模块软件需求、用例视图及第 14 章测试与验收必须相互一致，测试实现不反向定义或降低需求。

# 3. 软件需求

**实现基线与验收状态（2026-11-27）**：当前开发分支已经实现 Collector→Sink NATS SampleBatch v4、Sink→Kafka→Storage JSON v3 和 TDengine 设备宽表；现行代码权威分别为 `src/contracts/sample_batch.py`、`src/sink_service/infrastructure/adapters/outbound/kafka_wire.py`、`src/storage_service/domain/wide_record.py` 及正式 Proto。本文其他日期的“迁移目标”“尚未执行”仅为对应设计/审查阶段的历史记录，不能代替最新测试证据。`docs/audit/storage_sink_capacity_retest_20261127.md` 的跨模块功能为 11/11 PASS，Storage 30 台容量 PASS，Storage 100/300 台、Sink 600 秒容量及整体生产资格 BLOCKED；完整 DCEMS 控制闭环、三等级同时容量及 1000 台探索 NOT_RUN。不得将单项 PASS 推定为全模块生产资格。

**设计基线**：CLI 以当前 Configuration SQLite 数据模型及正式 Proto 为唯一配置和接口契约；RAW/PROTOCOL/BUSINESS 依据 Collector、Sink 和 Storage 现行三级数据语义，不使用历史 YAML 版本发布机制。

**main 集成基线（2026-11-23）**：以当前 `src/cli/` 命令树及 `src/contracts/*.proto` 为唯一运行接口基线；CLI 根目录全量发布 Deployment，业务服务独立拉取配置并热更新或等待重启。不得恢复旧的逐模块配置分发流程。 历史章节如与此基线、当前 Proto 或已集成源码冲突，以可执行契约为准，不将开发阶段的待办状态视为当前事实。

**当前冻结契约基线**：现行正式 Proto。外部 RPC/消息以 `src/contracts/*.proto` 和《Contracts 软件设计 v2_0》为准；旧 main SHA 及旧版 CLI 不再作为接口依据。

CLI 是 wind-hub 的统一管理、控制、调试和诊断客户端。其业务输出为发往 Service 的 gRPC 请求、发往进程管理器的操作请求以及 CLI 本地网络探测；现场操作和权威业务状态归对应 Service 所有。第 3.1 节是已确认的需求范围，第 3.2 节将其分解为可核验要求。

## 3.1 原始需求

### 3.1.1 原始需求总表

<p class="table-caption">表 3-1 CLI 原始需求总表</p>

| 编号 | 类别 | 原始需求 | 用户目标 | 数据源 / 执行方 |
|---|---|---|---|---|
| UR-01 | 操作入口 | 命令交互与执行 | 通过交互终端或脚本执行 CLI 命令 | CLI 本地、各 Service |
| UR-02 | 服务管理 | 服务进程生命周期管理 | 启动、停止、重启指定 Service | 进程/容器管理器 |
| UR-03 | 服务管理 | 服务状态与能力查询 | 查询服务身份、运行状态、健康及支持能力 | 各 Service gRPC |
| UR-04 | 配置管理 | 集中配置发布与通知 | 通过 Configuration 原子发布修订，通知业务模块主动拉取并跟踪生效 | Configuration Repository、各 Service gRPC |
| UR-05 | 配置管理 | 数据库检查与恢复 | 验证 SQLite 结构版本、完整性、导出和恢复 | Configuration gRPC |
| UR-06 | 业务管理 | 业务对象查询与管理 | 查询设备、测点、任务等对象，并执行相应管理操作 | 各 Service gRPC |
| UR-07 | 监视与读取 | 跨模块数据与运行状态监视 | 读取 Collector 缓存测点、Gateway 当前变量，以及各模块提供的设备/任务/交付/生成状态；支持允许的周期刷新 | Collector、Gateway 及各 Service gRPC |
| UR-08 | 远程诊断 | 调用远程 Service 诊断能力 | 执行单服务或跨服务诊断，终端显示诊断结果并支持导出报告 | 各 Service gRPC |
| UR-09 | 控制与写入 | 跨模块业务控制及授权写入 | 经 Commander 执行真实设备控制；经 Gateway 更新内部变量；控制 Collector 采集任务、Sink Delivery、Gateway 实例与 Data Generator 生成任务 | Commander、Gateway、Collector、Sink、Data Generator gRPC |
| UR-10 | 本地诊断 | CLI 本地网络探测 | 扫描网段可达 IP、指定 IP 常用工业 TCP 端口、指定 IP/Port | CLI 本地网络工具 |
| UR-11 | 运行监控 | 运行指标与事件查询 | 查询各 Service 的运行指标、故障事件和发布状态 | 各 Service gRPC |

### 3.1.2 UR-01 命令交互与执行

<p class="table-caption">表 3-2 UR-01 命令交互与执行</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 操作人员、自动化脚本 |
| 触发方式（Trigger） | 终端：启动 Shell 后输入命令，或命令行单次调用 |
| 输入（Input） | 命令、参数、交互式 Shell 或非交互命令、输出格式、目标 Service |
| 反馈（Response） | 格式化结果、错误信息及单次命令退出码 |
| 目标方（Destination） | 按命令选择 Service、进程管理器或 CLI 本地环境；纯帮助命令不适用 |
| 业务输出（Output） | 对应远程请求或本地操作 |
| 业务规则（Business Rules） | 提供交互式及单次调用；所有模式使用相同命令模型、参数校验和业务语义；执行结果默认打印到终端 |
| 约束（Constraints） | 启动只依赖 CLI 自身配置，不依赖其他 Service 的 `configs/`；错误码、退出码一致，凭据不输出到屏幕或历史 |

### 3.1.3 UR-02 服务进程生命周期管理

<p class="table-caption">表 3-3 UR-02 服务进程生命周期管理</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 授权操作人员、自动化脚本 |
| 触发方式（Trigger） | 终端/API：操作人员发起进程 start/stop/restart/status |
| 输入（Input） | Service 名称、部署目标、start/stop/restart 指令 |
| 反馈（Response） | 管理器受理结果、进程状态、就绪核验结果及错误 |
| 目标方（Destination） | 进程或容器管理器 |
| 业务输出（Output） | 进程启动、停止和重启操作请求 |
| 业务规则（Business Rules） | 通过外部管理器执行；不能通过尚未启动的 Service 自身 gRPC 启动它；管理器操作成功与业务就绪分别判断 |
| 约束（Constraints） | 授权与审计、操作超时、目标不存在或管理器不可用的显式反馈；CLI 不接管服务内部运行生命周期 |

### 3.1.4 UR-03 服务状态与能力查询

<p class="table-caption">表 3-4 UR-03 服务状态与能力查询</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 操作人员、自动化脚本 |
| 触发方式（Trigger） | 终端/API：查询服务信息、健康或能力 |
| 输入（Input） | Service 名称、查询项 |
| 反馈（Response） | 身份、版本、进程/业务状态、健康和能力清单 |
| 目标方（Destination） | 对应 Service gRPC Server |
| 业务输出（Output） | 服务信息、状态、能力查询 RPC |
| 业务规则（Business Rules） | 区分 gRPC 可达、服务健康、功能可用；不支持的能力明确报告 |
| 约束（Constraints） | 认证授权、调用超时、敏感信息脱敏 |

### 3.1.5 UR-04 维护当前 Configuration 配置资源

<p class="table-caption">表 3-5 UR-04 Configuration 资源维护</p>

| 字段 | 描述 |
|---|---|
| 请求方 | 具备 Configuration 管理员权限的运维人员 |
| 触发 | `config view get/list`、`config resource get/list`、`config update --request JSON` |
| 输入 | ViewType/ResourceType、资源标识、受约束的更新请求、`expected_revision` |
| 输出 | 当前 View 或源表资源、原子提交结果和新修订号 |
| 目标方 | Configuration Service 的 `GetResource/ListResources`、`GetSourceResource/ListSourceResources`、`UpdateResources` |
| 规则 | CLI 不拼接任意 SQL，不写 View，不直接写 SQLite 文件；CAS 冲突不得自动覆盖；数据库提交不代表业务 Service 已生效 |
| 异常 | 无效资源、跨 Farm 引用、权限错误、修订冲突及 Configuration 不可用均须准确报告 |

### 3.1.6 UR-05 数据库检查、导出和恢复

<p class="table-caption">表 3-6 UR-05 SQLite 数据库管理</p>

| 字段 | 描述 |
|---|---|
| 请求方 | 具备管理员权限的运维人员 |
| 触发 | `config db-info/check/export/restore` |
| 输入 | 数据库检查请求、导出目的文件或待恢复的完整 SQLite 文件；恢复要求 `--yes` |
| 输出 | 版本与完整性检查结果、一致性备份、恢复结果和校验信息 |
| 目标方 | Configuration Service 的数据库管理 RPC |
| 规则 | CLI 不直接复制在线 WAL 数据库；恢复由 Configuration 在隔离路径校验后原子替换，不触发业务 Service Reload |
| 异常 | 非法文件、SHA/版本/外键/完整性错误、越权访问、恢复失败均不得造成半替换状态 |

### 3.1.7 UR-06 业务对象查询与管理

<p class="table-caption">表 3-7 UR-06 业务对象查询与管理</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 操作人员、授权自动化脚本 |
| 触发方式（Trigger） | 终端/API：查询或变更业务对象 |
| 输入（Input） | Service、对象类型、ID、查询过滤与分页参数；受支持的管理动作及预期版本 |
| 反馈（Response） | 对象列表、详情、状态、变更受理及执行结果 |
| 目标方（Destination） | 对应业务 Service gRPC Server |
| 业务输出（Output） | 列表/详情查询、任务启停、Gateway 变量发现/批量更新/读回确认等业务管理 RPC |
| 业务规则（Business Rules） | 业务对象及运行期望状态由 Service 维护；CLI 只发出操作请求，读取权威结果；Gateway 的 `ListVariables`、`ClaimTargets`、`UpdateVariables`、`ReadVariables` 使用同一变量标识，形成发现→更新→结果反馈→读回确认闭环；变量更新仅修改 Gateway 内部变量存储，不触发现场控制；请求超时不等于后台操作未执行 |
| 约束（Constraints） | 分页、权限、并发冲突保护；对有副作用操作由 Service 审计 |

### 3.1.8 UR-07 跨模块数据与运行状态监视

<p class="table-caption">表 3-8 UR-07 跨模块数据与运行状态监视</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 操作人员、自动化脚本 |
| 触发方式（Trigger） | 终端：单次查询或显式启动/终止周期监视；不要求 Server 提供 Streaming RPC |
| 输入（Input） | 模块、目标对象 ID、测点/变量 ID、筛选与分页参数、刷新间隔及输出方式 |
| 反馈（Response） | 原始数据与采样时间、质量、逐项错误；或设备、采集任务、Delivery、Gateway、Generation 的期望/实际状态、更新时间与错误（以对应 Proto 实际字段为准） |
| 目标方（Destination） | Collector、Industrial Gateway、Commander、Sink Service、Data Generator 的 gRPC Server |
| 业务输出（Output） | Collector `ReadPoints`、Gateway `ReadVariables`；各模块 `List*`/`Get*`、公共 `GetServiceStatus` 等只读 RPC。CLI 按选定范围轮询 Unary 请求 |
| 业务规则（Business Rules） | **值监视**：Collector `ReadPoints` 执行一次现场主动读取，不读取采集缓存；它不创建周期采集任务或自动向 NATS 发布；Gateway 显示其内部变量，不主动读真实 PLC。**状态监视**：Commander 提供可控设备和命令结果，Sink 提供 Delivery 状态，Data Generator 提供 Generation 状态，Collector/Gateway 提供任务或实例状态；这些状态查询不能冒充实时测点值。各模块只返回契约可提供的字段，不创建假读数或假 RPC；持续模式由 CLI 轮询实现 |
| 约束（Constraints） | 各目标独立 deadline，轮询不重入/不积压；区分采样时间与查询/刷新时间；质量、过期、缺测、部分失败与断连均可见；客户端取消只结束本地监视，不停止服务任务 |

<p class="table-caption">表 3-9a 各模块监视能力边界</p>

| 模块 | 可读取对象/值 | 实际 RPC | 不支持或不得推断的能力 |
|---|---|---|---|
| Collector | 一次性主动读取的测点值、设备/测点元数据、采集任务、发布状态 | `ReadPoints`、`ListDevices/GetDevice`、`ListPoints/GetPoint`、`ListTasks/GetTask`、`GetPublishingStatus` | `ReadPoints` 是一次性现场主动读，不是缓存读取、Streaming 或 NATS 发布 |
| Commander | 可控设备、可写点元数据、既有命令结果 | `ListDevices/GetDevice/ListPoints/GetCommandResult/GetRequestResult` | **无现场实时值读取 RPC**；`ListPoints` 不返回当前值 |
| Sink Service | Delivery 配置、期望/实际状态与错误 | `ListDeliveries/GetDelivery` | **无单个 Sink 数据值读取 RPC** |
| Industrial Gateway | Gateway 实例状态、变量元数据及内部变量当前值 | `ListGateways/GetGateway/ListVariables/ReadVariables` | `ReadVariables` 不向真实 PLC 主动读取 |
| Data Generator | 虚拟设备、场景、Generation 和模型变量元数据 | `ListDevices/GetDevice/ListScenarios/GetGeneration`，目标 `ListVariables` | **不提供模型实时输出样本读取 RPC**；实时值需查询 Gateway 输出目标。模型输入更新仅使用 DataGeneratorService 的目标 `UpdateVariables` |
| 各服务公共能力 | 健康、指标、事件、诊断证据 | `GetServiceStatus/GetMetrics/GetEvents/Diagnose` | 指标/诊断结果不等同于设备测点实时值 |

### 3.1.9 UR-08 调用远程 Service 诊断能力

<p class="table-caption">表 3-10 UR-08 调用远程 Service 诊断能力</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 操作人员、自动化脚本 |
| 触发方式（Trigger） | 终端/API：单服务或跨服务诊断请求 |
| 输入（Input） | Service、对象、诊断类型、参数、范围及超时；可选报告路径 |
| 反馈（Response） | 分阶段状态、耗时、错误、原始证据、总体结论和报告输出状态 |
| 目标方（Destination） | Collector、Commander、Sink Service、Industrial Gateway 等对应 gRPC Server |
| 业务输出（Output） | 各 Service 诊断 RPC；CLI 将诊断结果打印到终端，并支持导出 JSON |
| 业务规则（Business Rules） | Service 负责自身网络/协议/业务诊断；Collector 支持主动读取、原生批量读取、监听及 IEC104 总召；CLI 负责跨 Service 诊断编排及结果汇总，不直接操作协议 Driver |
| 约束（Constraints） | 明确执行位置、阶段证据及未覆盖项；Collector 发布成功不代表 Sink 已写库；远程 I/O 安全收敛由执行 Service 负责 |

### 3.1.10 UR-09 跨模块业务控制与授权写入

<p class="table-caption">表 3-11 UR-09 跨模块业务控制与授权写入</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 授权操作人员、自动化脚本 |
| 触发方式（Trigger） | 终端：显式提交写入、启停操作或结果查询；不隐式执行控制 |
| 输入（Input） | 模块、目标对象、动作、预期版本；现场控制时提供可写点/目标值/有效期；Gateway 更新时提供变量和值及服务端要求的租约参数 |
| 反馈（Response） | 受理/拒绝、期望与实际状态、逐项写入结果、命令 ID 或错误、未知状态及后续权威查询方式 |
| 目标方（Destination） | Commander、Industrial Gateway、Collector、Sink Service、Data Generator 对应 gRPC Server |
| 业务输出（Output） | Commander `SubmitCommand/SubmitCommands/GetCommandResult/GetRequestResult`；Gateway `ClaimTargets/UpdateVariables`、`StartGateway/StopGateway`；Collector `StartTask/StopTask`；Sink `StartDelivery/StopDelivery`；Data Generator `StartGeneration/StopGeneration` |
| 业务规则（Business Rules） | 将**现场设备写入**与**Gateway 内部变量更新**严格区分：真实 PLC 写入只能通过 Commander；Gateway 更新仅写本地变量存储并需有效 lease_token，不触发 Commander；其余 Start/Stop 仅改变相应业务任务或实例的运行期望，不等于 OS 容器启停。CLI 不持有权威状态，操作后通过对应 Get/List/Read 查询；未知受理不可盲目重试 |
| 约束（Constraints） | 服务端鉴权授权、预期 revision、审计、deadline、幂等与并发由所属 Service 裁决；租约失败/过期不得更新；不同服务的控制含义不能用一个泛化 RPC 掩盖；CLI 显示部分成功和 I/O 未收敛等真实语义 |

<p class="table-caption">表 3-12a 跨模块控制动作映射</p>

| 业务目标 | 控制 RPC | 结果/复核 RPC | 副作用边界 |
|---|---|---|---|
| 真实 PLC 设定值 | Commander `SubmitCommand/SubmitCommands` | `GetCommandResult/GetRequestResult` | 现场写入；受理未知不重发 |
| Gateway 内部变量值 | Gateway `ClaimTargets` + `UpdateVariables` + `ClaimTargets` RELEASE | `ReadVariables` | 内部存储更新；令牌由 Gateway 管理，读回不是历史执行证明 |
| Collector 采集任务 | `StartTask/StopTask` | `GetTask` | 采集任务期望状态 |
| Sink Delivery | `StartDelivery/StopDelivery` | `GetDelivery` | 指定派发任务期望状态 |
| Gateway 业务实例 | `StartGateway/StopGateway` | `GetGateway` | Gateway 实例启停，不启动宿主进程 |
| Data Generator 生成任务 | `StartGeneration/StopGeneration` | `GetGeneration` | 生成任务启停，不启动宿主进程 |
| Data Generator 模型输入 | 目标 `ListVariables/UpdateVariables` | `ListVariables` 查询角色、值域、可写性与模型来源；`UpdateVariables` 返回受理及 effective_step | 只能更新平均风速、风向、功率需求、目标 SOC 等明确授权输入；额定值和内部状态是非写入对象 |

### 3.1.11 UR-10 CLI 本地网络探测

<p class="table-caption">表 3-13 UR-10 CLI 本地网络探测</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 操作人员、自动化脚本 |
| 触发方式（Trigger） | 终端：执行网段、工业端口或指定 TCP 探测 |
| 输入（Input） | 三选一：`scan CIDR`；`industrial IP`；`tcp IP PORT`；可选超时 |
| 反馈（Response） | 网段可达 IP 与延迟；工业常用端口 OPEN/CLOSED/TIMEOUT 与协议提示；指定 IP/Port 的 TCP 建连结果及耗时 |
| 目标方（Destination） | CLI 所在主机网络栈、用户指定网段/主机 |
| 业务输出（Output） | 一次性 ICMP 扫描或 TCP Connect 探测，结果打印终端 |
| 业务规则（Business Rules） | `net scan` 扫描 CIDR 内 ICMP 可达主机；`net industrial` 扫描固定工业 TCP 端口预设；`net tcp` 仅探测指定 TCP 端口；三种命令均一次完成；开放端口不代表协议握手成功 |
| 约束（Constraints） | 仅扫描授权网络；手工指定地址，不依赖 Service 配置；限定 CIDR 范围、并发、超时；无 ICMP 回复不等于设备离线；无协议读写 |

### 3.1.12 UR-11 运行指标与事件查询

<p class="table-caption">表 3-14 UR-11 运行指标与事件查询</p>

| 字段 | 描述 |
|---|---|
| 请求方（Requester） | 操作人员、自动化脚本 |
| 触发方式（Trigger） | 终端/API：查询指标、事件或发布状态 |
| 输入（Input） | Service、指标/事件类型、时间窗口、筛选条件 |
| 反馈（Response） | 运行指标、故障/恢复事件、发布与交付状态、更新时间 |
| 目标方（Destination） | 对应 Service gRPC Server |
| 业务输出（Output） | 指标、事件、发布/交付状态查询 RPC |
| 业务规则（Business Rules） | 运行指标由 Service 提供，区分瞬时量、累计量、窗口统计；机组测点实时监视归 UR-07 |
| 约束（Constraints） | 查询容量、分页或时间窗口限制、身份认证及脱敏 |

## 3.2 分类需求

### 3.2.1 功能需求

<p class="table-caption">表 3-15 功能需求</p>

| 编号 | 可核验要求 | 来源 |
|---|---|---|
| FR-01 | 统一支持单次命令和交互式 Shell，输出结果、错误与退出码 | UR-01 |
| FR-02 | 通过 containerd、iSulad 或 process 管理 Service 启停与重启，查询就绪结果 | UR-02 |
| FR-03 | 查询 Service 身份、状态、健康及能力信息 | UR-03 |
| FR-04 | 通过 Configuration 当前资源 CRUD/CAS 提交配置，再显式调用目标服务 ReloadConfig 并核对实际生效状态 | UR-04 |
| FR-05 | 使用两个显式本地目录递归比较整个 `configs/`：文件数、总字节数、增删改及文本 Diff | UR-05 |
| FR-06 | 经 Service 查询设备、点、任务等对象并执行其提供的业务管理操作；Gateway 支持通过 `ListVariables`、`ClaimTargets`、`UpdateVariables`、`ReadVariables` 完成租约保护的批量变量读写及读回确认 | UR-06 |
| FR-07 | 支持 Collector `ReadPoints`、Gateway `ReadVariables` 的当前值读取及五服务对象/任务/交付/生成状态查询；按目标 Unary RPC 周期轮询，不创建额外数据流接口 | UR-07 |
| FR-08 | 经 Service 执行远程通信/业务诊断并显示结果，CLI 编排跨服务诊断及导出报告 | UR-08 |
| FR-09 | 按表 3-10a 提供 Commander 现场控制、Gateway 租约变量更新及 Collector/Sink/Gateway/Data Generator 业务任务启停；各类副作用分别报告，不混用结果语义 | UR-09 |
| FR-10 | `net scan CIDR` 一次性扫描 ICMP 可达 IP | UR-10 |
| FR-11 | `net industrial IP` 一次性扫描预设工业 TCP 端口 | UR-10 |
| FR-12 | `net tcp IP PORT` 一次性探测 TCP 建连结果 | UR-10 |
| FR-13 | 查询各 Service 指标、事件、发布或交付状态 | UR-11 |

### 3.2.2 性能需求

<p class="table-caption">表 3-16 性能与资源需求</p>

| 编号 | 可核验要求及口径 | 来源 |
|---|---|---|
| PR-01 | 服务 Endpoint 共享 gRPC Channel；分别测量 CLI 请求端到端耗时和服务返回的执行耗时，不混同 | UR-03、UR-04、UR-06～UR-09、UR-11 |
| PR-02 | 列表和事件查询分页或窗口有界；周期轮询仅保留当前界面所需数据，不无限累积样本 | UR-06、UR-07、UR-08、UR-11 |
| PR-03 | 对所有监视目标的 Unary 轮询均不得重入或积压；慢响应跳过到期轮次，各 Endpoint 独立限流并限制界面刷新速率 | UR-07 |
| PR-04 | 一次性网段扫描限制主机数量、并发探针及单目标超时；统计实际扫描数与总耗时 | UR-10 |
| PR-05 | 远程诊断设置各阶段与总体超时；远程诊断仅执行一次 RPC；需要重复查询时由 CLI 按有界周期调度，禁止叠加请求 | UR-08 |

### 3.2.3 可靠性需求

<p class="table-caption">表 3-17 可靠性需求</p>

| 编号 | 可核验要求 | 来源 |
|---|---|---|
| RR-01 | CLI 启动不依赖 Service 在线或其配置目录；单个 Service 故障不得阻断独立命令 | UR-01、UR-03、UR-10 |
| RR-02 | Configuration 当前资源更新失败必须整笔事务回滚；提交成功仅代表 SQLite 修订已更新，各业务模块仍需通过显式 Reload 和实际状态分别验收 | UR-04 |
| RR-03 | 本地目录比较只读，遇文件读取错误明确报告；不生成伪完整比较结论 | UR-05 |
| RR-04 | gRPC 客户端取消、超时或断开不代表远程操作结束；对已提交副作用操作不得盲重试 | UR-02、UR-04、UR-06、UR-08、UR-09 |
| RR-05 | Collector 与 Gateway 值监视区分无值、过期、逐点失败、轮询失败与断连；业务状态查询区分未提供与运行异常；停止本地轮询不改变任何 Service 业务运行状态 | UR-07 |
| RR-06 | 跨服务诊断保留各阶段证据与未执行项；无法证实端到端成功时返回 UNKNOWN 或 PARTIAL | UR-08 |
| RR-07 | 网段扫描探测失败不阻断其他地址；资源句柄和子进程按规定安全释放 | UR-10 |

### 3.2.4 安全需求

<p class="table-caption">表 3-18 安全需求</p>

| 编号 | 可核验要求 | 来源 |
|---|---|---|
| SR-01 | 使用安全的 gRPC 身份认证，Service 对实际操作进行授权，CLI 不越权执行 | UR-03、UR-04、UR-06～UR-09、UR-11 |
| SR-02 | CLI 不实例化现场协议 Driver，不修改 Service 正式配置文件、数据库或权威运行状态 | UR-04、UR-06～UR-09 |
| SR-03 | 真实 PLC 控制仅经 Commander；Gateway 内部变量更新必须通过目标租约及服务端授权；任务启停按服务所属权限审计，CLI 不绕过 Server | UR-09 |
| SR-04 | 配置提交、任务状态修改、进程控制等敏感操作需要授权并可追溯 | UR-02、UR-04、UR-06 |
| SR-05 | 配置 Diff 和报告输出对密钥、证书私钥、Token 等敏感信息采取脱敏或限制明文显示 | UR-01、UR-04、UR-05、UR-08 |
| SR-06 | 网络扫描限制于经授权目标及预设范围，不执行端口暴力扫描或协议写入 | UR-10 |

### 3.2.5 横切能力需求

<p class="table-caption">表 3-19 横切能力需求</p>

| 编号 | 可核验要求 | 来源 |
|---|---|---|
| CR-01 | 所有命令共用稳定输出结构、错误码、退出码和单次/交互式执行规则 | UR-01～UR-11 |
| CR-02 | 远程接口统一采用 `src/contracts/` 权威 Proto；CLI 为 Client，Service 为 Server | UR-03、UR-04、UR-06～UR-09、UR-11 |
| CR-03 | 统一管理 gRPC 连接、调用 deadline、认证、追踪和客户端取消 | UR-03、UR-04、UR-06～UR-09、UR-11 |
| CR-04 | 服务未实现、能力不支持、连接不可达和业务失败必须分别反馈，不允许隐式 Driver 回退 | UR-03、UR-06～UR-09 |
| CR-05 | 诊断阶段结果、错误、时间戳和证据可追溯；报告与普通日志分离 | UR-08、UR-10、UR-11 |
| CR-06 | 测试覆盖需求、用例、接口和主要异常场景；真实测试结果与设计目标严格区分 | UR-01～UR-11 |

## 3.3 追溯与接口归属

<p class="table-caption">表 3-20 原始需求到分类需求追溯</p>

| UR | 功能 | 性能/可靠性 | 安全/横切 |
|---|---|---|---|
| UR-01 | FR-01 | RR-01 | SR-05、CR-01、CR-06 |
| UR-02 | FR-02 | RR-04 | SR-04、CR-01、CR-06 |
| UR-03 | FR-03 | PR-01、RR-01 | SR-01、CR-02～CR-04 |
| UR-04 | FR-04 | PR-01、RR-02、RR-04 | SR-01、SR-02、SR-04、SR-05、CR-02～CR-04 |
| UR-05 | FR-05 | RR-03 | SR-05、CR-01、CR-06 |
| UR-06 | FR-06 | PR-01、PR-02、RR-04 | SR-01、SR-02、SR-04、CR-02～CR-04 |
| UR-07 | FR-07 | PR-01～PR-03、RR-05 | SR-01、SR-02、CR-02～CR-04 |
| UR-08 | FR-08 | PR-01、PR-02、PR-05、RR-04、RR-06 | SR-01、SR-02、SR-05、CR-02～CR-05 |
| UR-09 | FR-09 | PR-01、RR-04 | SR-01～SR-03、CR-02～CR-04 |
| UR-10 | FR-10～FR-12 | PR-04、RR-01、RR-07 | SR-06、CR-01、CR-05 |
| UR-11 | FR-13 | PR-01、PR-02 | SR-01、CR-02～CR-05 |

<p class="table-caption">表 3-21 Collector 目标 RPC 与需求归属</p>

| 接口组 | RPC | UR |
|---|---|---|
| 服务管理（3） | `GetServiceInfo`、`GetServiceStatus`、`GetCapabilities` | UR-03 |
| 当前配置管理 | 使用 ConfigurationService 当前 View/SourceResource 查询、UpdateResources 及数据库检查/导出/恢复；业务生效使用独立 ReloadConfig | UR-04 |
| 设备与测点（5） | `ListDevices`、`GetDevice`、`ListPoints`、`GetPoint`、`ReadPoints` | UR-06、UR-07 |
| 采集任务（4） | `ListTasks`、`GetTask`、`StartTask`、`StopTask` | UR-06 |
| 运行监控（3） | `GetMetrics`、`GetEvents`、`GetPublishingStatus` | UR-11 |
| 诊断（2） | 公共 `Diagnose`、专属 `InterrogateDevice` | UR-08 |

Collector 读取契约统一为一次性 Unary `ReadPoints`；持续读取由 CLI 周期轮询实现。各公共 RPC 统一由当前 `src/contracts/*.proto` 与 Contracts 设计定义。


## 3.4 现行约束：CLI 角色和操作需求

CLI 是独立运行的 wind-hub 容器角色，使用 `deploy/cli.yaml` 引导，允许在 Configuration 不可达时打开 CLI 交互和查看本地 Docker 状态。CLI 管理当前 SQLite 配置和**业务容器**、显式业务 Reload；Configuration 容器的创建、启动、重建、升级与停止仅由运维独立执行。

<p class="table-caption">表 3-22 现行约束：CLI 角色和操作需求</p>

| 操作域 | 命令族 | 对象 |
|---|---|---|
| 部署环境 | `deploy validate/plan` | 唯一 Compose 语法校验、当前定义的业务 Service 集合；实际启动前验证 Configuration RuntimeConfig |
| 容器运行 | `deploy up <services>`、`deploy up --all`、`deploy status`、`deploy down --yes` | 仅受管业务容器；internal 中间件由独立运维 Project 管理 |
| 当前配置 | `config view/views/get/list/update --request JSON` | Configuration 的只读业务 View、源表及原子 UpdateResources |
| 数据库文件 | `config db-info/check/export/restore` | Configuration 数据库 RPC；Restore 需要 `--yes` |
| 业务运行 | `service info/status/reload`、`service compose` | Common、ServiceConfigControl 与受限 Compose 操作 |
| 业务操作 | 原有 Collector/Commander/Storage/Gateway/DG 操作 | 各自业务 RPC |

# 4. 用例视图

## 4.1 系统上下文

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    U["操作人员 / 自动化脚本"] --> CLI["wind-hub CLI"]
    CLI --> PM["真实 containerd / iSulad / process"]
    CLI --> FS["本地配置目录与网络探测"]
    CLI --> C["Collector gRPC"]
    CLI --> M["Commander gRPC"]
    CLI --> S["Sink Service gRPC"]
    CLI --> G["Industrial Gateway gRPC"]
    CLI --> D["Data Generator gRPC"]
```

<p class="figure-caption">图 4-1 CLI 系统上下文图</p>

用例覆盖第 3 章全部 11 项 UR。各 UC 的场景以 `UC-xx-S01`（主流程）、`S02`（关键边界）、`S03`（异常/恢复）编号，每个场景中的并列条件都须由参数化或独立测试逐项验证；每个场景须有可追溯的 System Test。业务图展示主要流程，具体边界以用例表为准。

<p class="table-caption">表 4-1 用例—需求总表</p>

| 用例 | 目标 | 关联需求 |
|---|---|---|
| UC-01 | 启动 Shell 并执行命令 | UR-01 |
| UC-02 | 管理容器或 Linux 服务进程 | UR-02 |
| UC-03 | 查询服务身份、健康与能力 | UR-01、UR-03 |
| UC-04 | 获取、推送和应用完整配置快照 | UR-04 |
| UC-05 | 比较两套本地完整配置目录 | UR-05 |
| UC-06 | 查询 Collector 设备、测点与采集任务 | UR-06 |
| UC-07 | 控制 Collector 采集任务 | UR-06、UR-09 |
| UC-08 | 监视 Collector 缓存值与 Gateway 内部变量，并轮询业务状态 | UR-07 |
| UC-09 | 查询并控制 Sink Delivery | UR-06、UR-07、UR-09 |
| UC-10 | 查询和控制 Industrial Gateway | UR-06、UR-07、UR-09 |
| UC-11 | 查询与控制 Data Generator | UR-06、UR-07、UR-09 |
| UC-12 | 诊断单个 Service 的链路 | UR-08 |
| UC-13 | 诊断跨服务数据链路 | UR-08 |
| UC-14 | 经 Commander 现场写入与查询结果 | UR-07、UR-09 |
| UC-15 | 执行三种本地网络探测 | UR-10 |
| UC-16 | 查看运行指标、事件与发布情况 | UR-07、UR-11 |

## 4.2 UC-01 启动 Shell 并执行命令

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["运行 wind-hub"] --> B{"提供子命令?"}
    B -->|否| C["打开 Shell、加载历史和补全"]
    B -->|是| D["解析并执行单次命令"]
    C --> E["输入命令并执行"]
    D --> F["输出结果和退出码"]
    E --> F
    E --> G{"Ctrl+C / Ctrl+D?"}
    G -->|Ctrl+C| C
    G -->|Ctrl+D| H["关闭会话资源"]
    F --> I{"处于 Shell?"}
    I -->|是| C
    I -->|否| H
```

<p class="figure-caption">图 4-2 UC-01 业务活动图</p>

<p class="table-caption">表 4-2 UC-01 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 交互用户、脚本 |
| 业务目标 | 启动 Shell 并执行命令 |
| 前置条件 | CLI 安装完成；本地配置可选 |
| 主要异常 | 非法参数；下游离线；Ctrl+C；Ctrl+D；命令失败后继续输入 |
| 后置条件 | Shell 可继续运行或按约定退出；无远端副作用 |
| 关联需求 | UR-01 |
| UC-01-S01 主流程 | Shell 启动与退出 |
| UC-01-S02 关键边界 | 参数；历史；补全和 JSON |
| UC-01-S03 异常与恢复 | 远端不可达及中断 |

## 4.3 UC-02 管理容器或 Linux 服务进程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["从 deploy/cli.yaml 与当前配置选择受管目标"] --> B{"管理器可达且授权?"}
    B -->|否| X["报告权限或管理器错误"]
    B -->|是| C["查询真实管理器状态"]
    C --> D{"操作类型?"}
    D -->|status| E["显示进程状态与 gRPC 就绪状态"]
    D -->|start/stop| F["执行目标生命周期操作"]
    D -->|restart| G["先停止并确认停止完成"]
    G --> H{"停止已确认?"}
    H -->|否| X
    H -->|是| F
    F --> I["重新查询进程与就绪状态"]
    I --> E
```

<p class="figure-caption">图 4-3 UC-02 业务活动图</p>

<p class="table-caption">表 4-3 UC-02 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 授权运维人员、脚本 |
| 业务目标 | 管理容器或 Linux 服务进程 |
| 前置条件 | 受管目标在 cli.yaml 白名单；真实管理器已安装 |
| 主要异常 | 重复启停；目标不存在；权限不足；Daemon 不可达；超时；异常退出；RUNNING 但非 READY；重启停止失败 |
| 后置条件 | 仅操作白名单目标；管理器状态与就绪状态分别显示 |
| 关联需求 | UR-02 |
| UC-02-S01 主流程 | 状态查询及启停重启 |
| UC-02-S02 关键边界 | 重复操作；延迟就绪 |
| UC-02-S03 异常与恢复 | 权限；不可达；超时及异常退出 |

## 4.4 UC-03 查询服务身份、健康与能力

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择 Service"] --> B["建立经认证的 gRPC 连接"]
    B --> C{"服务可达且授权?"}
    C -->|否| X["报告不可达、认证或授权错误"]
    C -->|是| D["按命令查询身份、健康或能力"]
    D --> E["显示版本、依赖和能力信息"]
    E --> F["不修改 Service 业务状态"]
```

<p class="figure-caption">图 4-4 UC-03 业务活动图</p>

<p class="table-caption">表 4-4 UC-03 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员、脚本 |
| 业务目标 | 查询服务身份、健康与能力 |
| 前置条件 | 目标已配置；内网访问及授权可用 |
| 主要异常 | 服务未启动；握手失败；拒绝；不支持的能力；部分依赖异常 |
| 后置条件 | 只读结果、真实错误和调用时间，不把进程 RUNNING 等同 READY |
| 关联需求 | UR-01、UR-03 |
| UC-03-S01 主流程 | 基本状态及能力 |
| UC-03-S02 关键边界 | 五服务查询和 JSON |
| UC-03-S03 异常与恢复 | 认证失败；不支持；依赖异常 |

## 4.5 UC-04 维护 Configuration 当前配置

```mermaid
flowchart TD
    A["CLI 发起受约束资源操作"] --> B["读取当前 revision 和目标资源"]
    B --> C{"管理员授权及更新约束合法？"}
    C -->|否| X["拒绝且不修改数据"]
    C -->|是| D["UpdateResources(expected_revision)"]
    D --> E{"事务提交成功？"}
    E -->|否| F["报告冲突或校验错误"]
    E -->|是| G["返回新 revision"]
    G --> H["按需显式调用业务 Service ReloadConfig"]
```

CLI 只通过 Configuration 的白名单资源 RPC 维护当前 SQLite 配置；业务生效另由明确的 Service Reload 控制。禁止发布 YAML 根目录、Candidate、Deployment 或触发隐式广播。

## 4.6 UC-05 检查、导出和恢复 Configuration 数据库

```mermaid
flowchart TD
    A["CLI 选择 db-info/check/export/restore"] --> B{"是否恢复？"}
    B -->|否| C["经 Configuration RPC 检查或一致性导出"]
    B -->|是| D{"--yes 与管理员授权有效？"}
    D -->|否| X["拒绝操作"]
    D -->|是| E["上传文件、哈希和长度"]
    E --> F["Configuration 校验并原子恢复"]
    F --> G["返回恢复结果，不自动 Reload 业务"]
```

禁止 CLI 对活动 SQLite 文件进行裸复制或直接替换。数据库恢复成功不能推定各业务进程已经加载新配置。

<p class="table-caption">表 4-5 UC-05 数据库管理用例及验收场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维 CLI、Configuration 管理端 |
| 业务目标 | 以一致性数据文件检查、导出或恢复当前 SQLite |
| 前置条件 | Configuration 独立运行；管理员 Bearer 与目标数据库可用 |
| 正常流程 | db-info/check → export → 受控 restore --yes → CheckDatabase |
| 异常分支 | 无效授权、文件损坏、版本错误、SHA 不匹配、CAS/并发冲突 |
| 验收条件 | 无半替换；旧库或新库完整有效；恢复不自动 Reload |
| 关联需求 | UR-05 |


## 4.7 UC-06 查询 Collector 设备、测点与采集任务

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择 Collector 查询命令"] --> B["查询设备、测点或任务列表"]
    B --> C{"需要详情?"}
    C -->|是| D["按 ID 查询单个对象详情"]
    C -->|否| E["输出列表与分页"]
    D --> F{"对象存在?"}
    F -->|否| X["返回 NOT_FOUND"]
    F -->|是| G["输出配置与运行状态"]
```

<p class="figure-caption">图 4-5 UC-06 业务活动图</p>

<p class="table-caption">表 4-6 UC-06 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 操作人员、脚本 |
| 业务目标 | 查询 Collector 设备、测点与采集任务 |
| 前置条件 | Collector 可用 |
| 主要异常 | 设备/测点/任务不存在；分页边界；无权限；服务断连 |
| 后置条件 | 完整展示对象及运行状态；不改变采集任务 |
| 关联需求 | UR-06 |
| UC-06-S01 主流程 | 列表和详情 |
| UC-06-S02 关键边界 | 分页；空列表 |
| UC-06-S03 异常与恢复 | 无权限；对象消失 |

## 4.8 UC-07 控制 Collector 采集任务

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["指定采集任务和启停动作"] --> B["查询任务与配置版本"]
    B --> C{"任务存在且版本匹配?"}
    C -->|否| X["拒绝并报告冲突"]
    C -->|是| D["提交 StartTask 或 StopTask"]
    D --> E["返回受理与期望状态"]
    E --> F{"实际状态已收敛?"}
    F -->|是| G["显示实际状态"]
    F -->|否| H["显示待收敛与后续查询方式"]
    G --> I["手动停止不得自动恢复"]
```

<p class="figure-caption">图 4-6 UC-07 业务活动图</p>

<p class="table-caption">表 4-7 UC-07 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 授权运维人员 |
| 业务目标 | 控制 Collector 采集任务 |
| 前置条件 | 目标任务存在并具备权限 |
| 主要异常 | 重复启停、版本冲突、初始化失败、停机未收敛、失联 |
| 后置条件 | 状态转换及实际结果正确呈现，不误称立即成功 |
| 关联需求 | UR-06、UR-09 |
| UC-07-S01 主流程 | 启动/停止 |
| UC-07-S02 关键边界 | 幂等边界及状态变更 |
| UC-07-S03 异常与恢复 | 版本冲突；未收敛及恢复 |

## 4.9 UC-08 跨模块实时值与运行状态监视

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择服务、对象和监视类型"] --> B{"监视内容?"}
    B -->|现场主动读取| C["Collector ReadPoints"]
    B -->|网关内部变量值| D["Gateway ReadVariables"]
    B -->|业务运行状态| E["按模块调用 Get/List 等只读 RPC"]
    C --> F["展示值、质量、采样时间、错误"]
    D --> F
    E --> G["展示期望/实际状态与最后错误"]
    F --> H{"持续 watch?"}
    G --> H
    H -->|否| I["本次查询结束"]
    H -->|是| J{"收到 Ctrl+C?"}
    J -->|是| K["停止本地轮询，业务不变"]
    J -->|否| L["等待下一周期，跳过逾期轮次"]
    L --> B
```

<p class="figure-caption">图 4-7 跨模块实时值与运行状态监视业务活动图</p>

<p class="table-caption">表 4-8 UC-08 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 操作人员、自动化脚本 |
| 业务目标 | 通过一个 CLI 读取 Collector 测点、Gateway 变量和其他服务的可查询运行状态，不混淆值与状态 |
| 前置条件 | 相应服务可达且具只读权限；对象 ID 可用 |
| 主要异常 | Collector 缓存缺失、Gateway 变量缺失/过期、Commander 无当前值接口、Sink/Generator 仅状态可读、部分失败、超时、Ctrl+C |
| 后置条件 | 单次/周期查询均不写入现场或变更任务；状态和样本保留来源标记 |
| 关联需求 | UR-07 |
| UC-08-S01 主流程 | Collector latest/watch、Gateway read/watch、五服务状态单次查询与 watch；逐个验证源正确 |
| UC-08-S02 关键边界 | 不同 Sample 质量/时间、新鲜度；状态查询无采样值、分页边界及慢响应不重入 |
| UC-08-S03 异常与恢复 | 服务不可达、接口不支持、权限拒绝、样本缺测、部分失败与 Ctrl+C，后续只读轮询可恢复 |

## 4.10 UC-09 查询并控制 Sink Delivery

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择 Delivery"] --> B["查询配置、所属进程、期望与实际状态"]
    B --> C{"需要启动/停止?"}
    C -->|否| D["显示状态"]
    C -->|是| E["按版本提交业务操作"]
    E --> F{"受理成功?"}
    F -->|否| X["显示冲突/错误"]
    F -->|是| G["分别查询 Realtime/Reliable 进程状态"]
    G --> D
```

<p class="figure-caption">图 4-8 UC-09 业务活动图</p>

<p class="table-caption">表 4-9 UC-09 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员 |
| 业务目标 | 查询并控制 Sink Delivery |
| 前置条件 | Sink 管理端点可用 |
| 主要异常 | Delivery 不存在、重试中、部分故障、版本冲突、手动停后自动恢复误触发 |
| 后置条件 | 正确记录期望及实际状态，只有指定 Delivery 受影响 |
| 关联需求 | UR-06、UR-07、UR-09 |
| UC-09-S01 主流程 | 查询和启停 |
| UC-09-S02 关键边界 | Main/Worker 生命周期；单 Worker 部分故障 |
| UC-09-S03 异常与恢复 | 版本冲突；手动停止 |

## 4.11 UC-10 查询和控制 Industrial Gateway

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["指定 Gateway"] --> B["查询实例和变量元数据"]
    B --> C{"操作类型?"}
    C -->|read| D["ReadVariables 读取内存变量当前值"]
    D --> E["逐项显示值、质量和错误"]
    C -->|update| I["ClaimTargets 获取租约后 UpdateVariables 更新变量"]
    I --> J["逐变量返回写入结果"]
    J --> L["使用租约令牌 RELEASE 并报告释放结果"]
    L --> K["ReadVariables 读回确认当前状态"]
    K --> E
    C -->|start/stop| F["变更业务网关实例状态"]
    F --> G["显示期望与实际状态"]
    C -->|query| H["显示实例与变量列表"]
```

<p class="figure-caption">图 4-9 UC-10 业务活动图</p>

<p class="table-caption">表 4-10 UC-10 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员 |
| 业务目标 | 发现 Gateway 全部变量，批量更新授权变量，读取结果确认，并管理 Gateway 运行状态 |
| 前置条件 | Gateway Server 可用 |
| 主要异常 | 网关无效、变量不存在/不可读/租约冲突/不可通过 gRPC 更新、类型不匹配、重复 ID、值过期、部分变量失败、配置冲突、RPC 超时结果未知 |
| 后置条件 | 在有效目标租约保护下更新 Gateway 权威变量存储并供协议 Server 读取，不自动转发现场控制；`ReadVariables` 只读 Gateway 当前变量、不主动读取真实 PLC；写入结果与读回值分别呈现，不混淆容器启停 |
| 关联需求 | UR-06、UR-07、UR-09 |
| UC-10-S01 主流程 | `ListVariables` 分页列出全部变量→`ClaimTargets` 获取租约→`UpdateVariables` 批量更新并释放租约→逐项检查结果→`ReadVariables` 读回确认 |
| UC-10-S02 关键边界 | 多变量批量、只读工业协议变量允许内部更新但不触发现场写入、更新权限与协议写权限分离、读回值和更新值对照 |
| UC-10-S03 异常与恢复 | 变量不存在、类型不符、重复 ID、禁止更新、部分成功、网关未就绪；RPC 超时标记结果未知，读回而不盲目重试 |

## 4.12 UC-11 查询与控制 Data Generator

```mermaid
flowchart TD
  A["选择 Data Generator 和 Generation"] --> B{"操作类别"}
  B -->|查询| C["设备 / 场景 / 状态"]
  B -->|启停| D["StartGeneration / StopGeneration"]
  B -->|模型输入| E["ListVariables 检查有效变量及 writable"]
  E --> F["按类型组装单点或原子批"]
  F --> G["UpdateVariables（request_id）"]
  G --> H["显示 accepted / effective_step / 错误"]
  C --> I["展示权威服务返回"]
  D --> I
  H --> I
```

<p class="figure-caption">图 4-10 UC-11 Data Generator 查询、运行与输入控制</p>

<p class="table-caption">表 4-11 UC-11 查询与控制 Data Generator</p>

| 要素 | 说明 |
|---|---|
| 参与者 | 已授权的运维人员、CLI 脚本 |
| 目标 | 查询设备/场景/Generation，启停任务；对活跃物理模型的**简单业务输入**进行受控更新 |
| 前置条件 | 相应正式 RPC 已写入 Contracts Proto、Server 已实现、Generation 活跃且身份有权限 |
| 业务规则 | CLI 先查 `ListVariables` 获取模型变量来源、合法类型及 `writable`；输入仅限外部开放的平均风速/风向、功率需求、目标 SOC 等；额定参数、实际 SOC、转矩、输出均不可写；同批设备级原子，气象共享场景按路由更新 |
| 输出 | 接口状态、设备/变量目录、提交的 `request_id`、`accepted`、`effective_step`；不把受理当作实际功率达到目标 |
| 关联需求 | UR-06、UR-07、UR-09 |
| UC-11-S01 主流程 | 查询/启停以及可控模型变量发现、合法值输入和步边界生效 |
| UC-11-S02 关键边界 | 分页、非点表气象输入、同一气象场景多个绑定设备、只读/参数拒写、非法标量、批内重复及幂等冲突 |
| UC-11-S03 异常与恢复 | Generation 不活跃、权限拒绝、RPC 超时/结果未知、request_id 原样重试、断连与停止安全边界 |

## 4.13 UC-12 诊断单个 Service 的链路

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["指定 Service 和诊断范围"] --> B["调用公共 Diagnose"]
    B --> C{"调用成功?"}
    C -->|否| X["报告超时、无权限或不支持"]
    C -->|是| D["汇总逐阶段状态、耗时和证据"]
    D --> E{"证据充分?"}
    E -->|是| F["输出确认的诊断结论"]
    E -->|否| G["输出 PARTIAL/UNKNOWN 和缺失证据"]
```

<p class="figure-caption">图 4-11 UC-12 业务活动图</p>

<p class="table-caption">表 4-12 UC-12 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员 |
| 业务目标 | 诊断单个 Service 的链路 |
| 前置条件 | 目标服务允许 Diagnose |
| 主要异常 | 阶段不支持、协议失败、超时、权限不足、部分阶段无证据 |
| 后置条件 | 显示 PASS/FAIL/UNKNOWN 及未覆盖范围，导出报告与屏显一致 |
| 关联需求 | UR-08 |
| UC-12-S01 主流程 | 各服务诊断 |
| UC-12-S02 关键边界 | 部分证据；报告 |
| UC-12-S03 异常与恢复 | 阶段错误；权限拒绝 |

## 4.14 UC-13 诊断跨服务数据链路

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["指定 Collector→NATS→Sink 链路"] --> B["依次查询相关 Service Diagnose"]
    B --> C["汇总各阶段业务证据"]
    C --> D{"消息级标识可关联?"}
    D -->|是| E{"各阶段均成功?"}
    E -->|是| F["报告证实的链路完成"]
    E -->|否| G["报告可证实的失败环节"]
    D -->|否| H["报告 UNKNOWN、证据不足"]
    F --> I["输出报告"]
    G --> I
    H --> I
```

<p class="figure-caption">图 4-12 UC-13 业务活动图</p>

<p class="table-caption">表 4-13 UC-13 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员 |
| 业务目标 | 诊断跨服务数据链路 |
| 前置条件 | Collector/Sink 可达且允许读取证据 |
| 主要异常 | 证据无关联、目标不支持、事件缺失、Sink 未到达、某 Service 不可达 |
| 后置条件 | 证据不足判 UNKNOWN，不用两端各自成功推断端到端成功 |
| 关联需求 | UR-08 |
| UC-13-S01 主流程 | 完整可证实链路 |
| UC-13-S02 关键边界 | 某阶段失败或缺证 |
| UC-13-S03 异常与恢复 | 跨服务断连；报告输出 |

## 4.15 UC-14 经 Commander 现场写入与查询结果

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择可写设备、测点和值"] --> B["校验数据类型、范围及授权"]
    B --> C{"合法?"}
    C -->|否| X["拒绝发送"]
    C -->|是| D["只提交一次 SubmitCommand"]
    D --> E{"收到 command_id?"}
    E -->|是| F["查询 GetCommandResult"]
    E -->|否| G["受理未知；禁止盲目重发"]
    F --> H["显示结果状态和错误"]
```

<p class="figure-caption">图 4-13 UC-14 业务活动图</p>

<p class="table-caption">表 4-14 UC-14 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 授权操作人员、脚本 |
| 业务目标 | 经 Commander 现场写入与查询结果 |
| 前置条件 | 设备及测点可写且权限有效 |
| 主要异常 | 拒绝、版本过期、值越界、排队超时、提交无响应、UNKNOWN、执行失败 |
| 后置条件 | 不通过 Collector/Gateway 代下发；未知受理不自动重发；凭已知命令 ID 查询 |
| 关联需求 | UR-07、UR-09 |
| UC-14-S01 主流程 | 合法写入及结果查询 |
| UC-14-S02 关键边界 | 参数边界；终态 |
| UC-14-S03 异常与恢复 | 未知受理；超时；不重试 |

## 4.16 UC-15 执行三种本地网络探测

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["输入 CIDR / 主机 / 端口"] --> B{"目标及上限合法?"}
    B -->|否| X["拒绝非法或过大扫描"]
    B -->|是| C{"命令类型?"}
    C -->|scan| D["有界 ICMP 子网探测"]
    C -->|industrial| E["预设工业 TCP 端口连接探测"]
    C -->|tcp| F["指定 TCP 端口连接探测"]
    D --> G["显示响应 IP/RTT 与无响应"]
    E --> H["显示端口状态和协议推断"]
    F --> I["显示 OPEN/CLOSED/TIMEOUT"]
```

<p class="figure-caption">图 4-14 UC-15 业务活动图</p>

<p class="table-caption">表 4-15 UC-15 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 授权运维人员、脚本 |
| 业务目标 | 执行三种本地网络探测 |
| 前置条件 | 被测网络范围已授权 |
| 主要异常 | 无响应、拒绝、超时、范围太大、权限不足、用户中断 |
| 后置条件 | 只报告可观测的连接响应，不证明协议可用，不执行工业协议写入 |
| 关联需求 | UR-10 |
| UC-15-S01 主流程 | 三命令正常操作 |
| UC-15-S02 关键边界 | CIDR 上限；端口范围 |
| UC-15-S03 异常与恢复 | 拒绝；超时及中断 |

## 4.17 UC-16 查看运行指标、事件与发布情况

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["指定服务、窗口和过滤条件"] --> B{"查询对象?"}
    B -->|metrics| C["GetMetrics 获取统计数值"]
    B -->|events| D["GetEvents 获取运行事件"]
    B -->|publishing| E["GetPublishingStatus 获取发布状态"]
    C --> F["显示数值、单位和窗口"]
    D --> G["显示事件级别、时间和来源"]
    E --> H["显示 NATS 与发布统计"]
    F --> I["明确空结果与错误"]
    G --> I
    H --> I
```

<p class="figure-caption">图 4-15 UC-16 业务活动图</p>

<p class="table-caption">表 4-16 UC-16 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员、脚本 |
| 业务目标 | 查看运行指标、事件与发布情况 |
| 前置条件 | 目标 Service 可用 |
| 主要异常 | 窗口无数据、分页边界、事件为空、统计不可用、权限拒绝 |
| 后置条件 | Metrics 与 Events 概念区分，事件不混入指标 |
| 关联需求 | UR-07、UR-11 |
| UC-16-S01 主流程 | 指标；事件及发布状态 |
| UC-16-S02 关键边界 | 时间窗口；分页 |
| UC-16-S03 异常与恢复 | 空结果；拒绝；断连 |

# 5. 逻辑视图

## 5.1 组件职责与依赖

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    Shell["命令入口 / 交互终端"] --> Dispatch["命令解析与分派"]
    Dispatch --> Present["统一输出 / 报告"]
    Dispatch --> Services["Service Client Adapters"]
    Dispatch --> ConfigDiff["本地目录 Diff"]
    Dispatch --> Net["网络探测命令适配"]
    Net --> CoreDiag["Core 网络诊断原语"]
    ConfigDiff --> CoreConfig["Core 配置通用能力（适用时）"]
    Dispatch --> Process["进程管理适配器"]
    Services --> RPC["公共 gRPC 客户端 / Contracts"]
    Services --> Orch["跨服务诊断编排"]
    RPC --> Remote["Collector / Commander / Sink / Gateway / Data Generator"]
```

<p class="figure-caption">图 5-1 CLI 逻辑组件图</p>

<p class="table-caption">表 5-1 逻辑组件职责</p>

| 组件 | 职责 | 持有状态 | 禁止职责 |
|---|---|---|---|
| Command Shell | 交互式 Shell 和单次命令解析 | 当前交互命令及显示选项 | 业务状态权威裁决 |
| Service Client Adapters | 对外 RPC 参数映射和结果解码 | 客户端 Channel/请求句柄 | 实现服务内部业务 |
| Diagnostic Orchestrator | 多 Service 诊断请求编排、证据关联 | 当前诊断阶段结果 | 直接操作 NATS/目标数据库冒充 Service 诊断 |
| Directory Diff Adapter | 编排文件级差异及展示；通用文件读写、哈希和安全校验优先由 Core 公共能力承担（已提供时） | 本次目录扫描结果 | 重复 Core 已有基础能力、擅自解析 Service 业务语义 |
| Network Probe Adapter | 调用 Core 的 ICMP/TCP/端口扫描；仅保留 CLI 子网遍历、限流与输出适配 | 当前探测参数及临时结果 | 复制 Core 的 TCP/ICMP 实现、协议写入 |
| Process Adapter | 向外部管理器发出启停请求 | 当前进程操作结果 | 替 Service 处理内部任务关闭 |
| Presentation | Table/JSON、错误及报告 | 有界的当前结果 | 将 UNKNOWN 改为成功 |

## 5.2 关键数据与状态模型

<p class="table-caption">表 5-2 CLI 数据对象及权威来源</p>

| 数据对象 | 最小必要字段 | 来源或所有者 |
|---|---|---|
| ServiceTarget | service_id、endpoint、授权令牌引用及操作超时 | CLI 自身配置 |
| CommandResult | command、status、code、message、timestamp、duration、data、warnings | CLI 输出边界 |
| TelemetrySample | device_id、point_id、value、quality、sample_timestamp、freshness | Collector 提供，CLI 只读 |
| DiagnosisStage | stage、status、duration_ms、error_code、message、evidence | 各执行 Service 提供 |
| DirectoryDiff | left/right 统计、added、removed、modified、unchanged、text_diff | CLI 本地扫描 |
| RemoteOperation | remote_id、acceptance、result、unknown_reason | 对应 Service 权威 |

不同语义的状态不得混合：通信可达不等于业务健康；客户端取消不等于服务端任务停止；最新值不等于本次主动读取。诊断状态只代表已执行检查及证据覆盖范围。

# 6. 进程视图

## 6.1 运行时结构及所有权

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    OS["CLI OS 进程"] --> Entry["主线程 / CLI 交互与命令分派"]
    Entry --> Loop["异步客户端执行上下文"]
    Loop --> RPC["gRPC Channels / Unary RPC"]
    Loop --> Probe["有界本地网络探测 Task / 子进程"]
    Entry --> Diff["本地目录扫描与差异输出"]
    Entry --> Report["终端 / JSON 报告"]
```

<p class="figure-caption">图 6-1 CLI 运行时结构图</p>

交互会话保留同一异步执行上下文以复用 Channel；单次命令在结束时关闭其客户端连接。CLI 不需要后台常驻服务、持续采集循环或 Driver 所有权。

<p class="table-caption">表 6-1 任务与资源所有权</p>

| 资源 | 所有者 | 生命周期 | 边界 |
|---|---|---|---|
| CLI 主循环 | CLI 命令入口 | 启动至退出 | 不依赖业务 Service 在线 |
| gRPC Channel | Service Client Manager | 交互会话复用，退出时关闭 | Endpoint/访问主体匹配后复用 |
| 轮询任务 | 当前 CLI watch 命令 | 启动监视至 Ctrl+C 或终止条件 | 每次仅一个在途 ReadPoints；结束后取消本地调度 |
| 本地探测 Task/Socket | Network Probe | 一次扫描命令内 | 并发、超时及目标数量有界 |
| 本地报告句柄 | Presentation | 输出期间 | 失败不得破坏旧文件 |

## 6.2 运行生命周期

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Starting
    Starting --> Interactive: 无子命令
    Starting --> ExecutingOnce: 有子命令
    Interactive --> Running: 接受命令
    Running --> Interactive: 返回结果
    Running --> Cancelling: 用户中断
    Cancelling --> Interactive: 本地句柄已处理
    Interactive --> Closing: exit/EOF
    ExecutingOnce --> Closing: 操作已返回
    Closing --> Exited: 关闭客户端资源
    Exited --> [*]
```

<p class="figure-caption">图 6-2 CLI 生命周期状态图</p>

启动时只校验 `cli.yaml`（或安全默认项），不加载Data Generator 的完整 `configs/`。单条命令失败不使交互 CLI 失效。CLI 只负责自身退出与本地资源关闭，Service 自身的 Watchdog、任务、连接及进程生命周期由对应 Service 管理。

## 6.3 典型实时监视时序

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor Operator as 操作员
    participant CLI as CLI
    participant Collector as Collector gRPC
    Operator->>CLI: collector watch DEVICE [POINT...]
    loop 每轮等待前轮结束，直至 Ctrl+C
        CLI->>Collector: ReadPoints(device_id, point_ids) Unary
        Collector-->>CLI: values + quality + timestamps / errors
        CLI-->>Operator: 更新当前界面
        Note over CLI: 等待下一个固定周期；超期跳过轮次
    end
    Operator->>CLI: Ctrl+C
    CLI-->>Operator: 停止本地轮询，返回 Shell
```

<p class="figure-caption">图 6-3 客户端主动 ReadPoints 周期请求时序图（Gateway 变量读取另行区分）</p>

## 6.4 超时、取消与恢复

<p class="table-caption">表 6-2 异常裁决矩阵</p>

| 条件 | CLI 结果 | CLI 处理 | 远程权威责任 |
|---|---|---|---|
| Service 不可达 | UNAVAILABLE（退出码 3） | 报错，不回退 Driver | Service 自主恢复 |
| RPC UNIMPLEMENTED | UNSUPPORTED（退出码 3） | 明确能力缺失，不绕过 RPC | Service 提供契约能力 |
| 只读 RPC 超时 | TIMEOUT（退出码 3） | 本轮失败，后续周期可再次查询 | 只读请求无远端业务副作用 |
| 写入或 Apply 受理后超时 | UNKNOWN（退出码 3） | 不盲目重发；仅通过可用权威查询恢复 | Server 决定实际状态 |
| ReadPoints 响应慢于轮询间隔 | WARNING（监视不中止） | 跳过逾期轮次，不重入、不缓存待执行轮次 | Collector 仅执行单次读取 |
| 连续轮询断连 | UNAVAILABLE | 显示数据过期/断连，按配置有限重连 | Collector 保留采集状态 |
| ICMP 无响应 | NO_RESPONSE | 不判主机必定离线 | 不适用 |
| Ctrl+C | INTERRUPTED（单次命令为 130） | 停止本地调度，回收 Socket/任务 | 不取消远端生产业务任务 |

# 7. 开发视图

## 7.1 目标代码组织（命令工具架构）

CLI 是命令行客户端，不强制采用 Ports & Adapters，也不需要为统一格式创建 Domain、Application Port 或 Adapter 层。沿用当前扁平、按职责命名的模块组织，确有独立业务复杂度时再进行小范围拆分。

```text
src/cli/
├── __main__.py                  # CLI 启动入口
├── main.py                      # Typer 命令注册
├── *_commands.py                # 管理、配置、诊断与业务命令入口
├── service_rpc.py               # 统一 内部 gRPC Client
├── runtime.py                   # CLI 进程编排与运行参数
├── snapshot_commands.py          # 正式 CommonService 快照读取、校验与原子导出
├── process_manager.py           # 本机进程管理
├── network_probe.py             # 本地网络诊断编排
└── ...                          # 其他已有单一职责模块
```

命令处理模块只处理参数解析、调用编排、退出码和终端呈现；公共 gRPC Client 管理认证、Stub、超时与错误转换。跨模块共享配置加载由 `core.configuration` 提供，通用 YAML 与网络诊断由 Core 基础 API 提供。CLI 只能经正式 Contracts 调用业务 Service，不导入 Service 内部实现，不重复造协议 Driver。不得因目录形式新建无实际职责的抽象层或兼容包装。

## 7.2 静态依赖关系

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    CLI["src/cli"] --> Contracts["src/contracts"]
    CLI --> Common["src/core：公共配置（core.configuration）/ 网络诊断 / 领域基础"]
    Collector["src/collector"] --> Contracts
    Commander["src/commander"] --> Contracts
    Sink["src/sink_service"] --> Contracts
    Gateway["src/industrial_gateway"] --> Contracts
    Generator["src/data_generator"] --> Contracts
```

<p class="figure-caption">图 7-1 CLI 与各服务的契约依赖图</p>

<p class="table-caption">表 7-1 模块与职责</p>

| 模块 | 责任 | 禁止依赖 |
|---|---|---|
| `cli` | 命令编排、结果展示、Contracts gRPC Client、Core 通用能力适配 | Service 内部数据库、工业协议 Driver 和重复通用算法 |
| `contracts` | Proto 消息、Service 定义及生成代码的唯一源 | 具体服务业务实现 |
| `core` | 模块无关的配置读写/解析/比较、工业协议通信、横切机制、共享领域对象与网络/链路诊断（具体以现有 API 为准） | CLI 专用交互状态及服务业务配置语义 |
| 各 Service | 业务/诊断执行及 gRPC Server 实现 | CLI 命令分派 |

## 7.3 Core 能力复用及差异处置

本节是 CLI 开发的强制依赖约束。区分「仓库现有 API」「已存在但语义不相同」「目标通用能力尚未提供」；不得将目标能力当成当前已实现。CLI 必须先调用 Core 的公开入口，只有无法满足 CLI 特有需求且不适合抽象到 Core 时才保留本地代码。

<p class="table-caption">表 7-2 Core 复用判定矩阵</p>

| CLI 功能 | 当前 Core 能力（main 基线） | 采用方式及差异 |
|---|---|---|
| `net tcp` | `core.infrastructure.diagnostic.network.tcp_probe` | 复用 TCP Connect、耗时与诊断结果；CLI 转换为终端状态，不另写 `asyncio.open_connection` |
| `net industrial` | `core.infrastructure.diagnostic.network.scan_ports` | 复用有界并发端口探测；端口名称/列表及 Rich 呈现归 CLI；保留 Core 16 并发的上限，不直接扩大 |
| `net scan CIDR`、单地址 Ping | `core.infrastructure.diagnostic.network.ping_host/ping_probe` | 复用单主机 ICMP；CIDR 展开、总数限制和并发编排为 CLI 特有能力，避免重复 Ping 子进程实现 |
| 本地共享配置校验 | Core 通用配置诊断原语和 `core.configuration` 共享文档装配接口 | 只用于共享实例/模板文档及其引用；不能据此校验各服务专属配置 |
| 配置语义差异 | `core.infrastructure.diagnostic.config.compare_config` | 当前只比较共享配置语义；不等于 CLI `config view list` 对任意两个文件目录的完整逐行 Diff |
| 文件级目录 Diff | Core 当前未发现满足该完整语义的统一公开接口 | 保留 CLI 文件树编排作为现阶段缺口；后续 Core 提供模块无关的文件级比较时迁移并删除重复实现，不能强行改用共享配置语义比较 |
| 远程工业链路诊断 | `core.infrastructure.diagnostic.protocol.check_protocol/benchmark_protocol` | Core 的本地只读工业协议诊断供其合法消费者复用；CLI 的远程诊断通过 Service 的 `Diagnose`，不在 CLI 创建 Driver |
| JSON/YAML 通用读写 | Core 配置基础设施按其真实 API 复用 | CLI 自身 `cli.yaml` 的字段语义仍属 CLI；不得用 Core 的共享设备业务模型解释 CLI 配置 |
| RPC 请求及解码 | `src/contracts/*_pb2.py`、`*_pb2_grpc.py` | 使用全部正式 Service 的生成代码；不得另造独立字段、动态方法名映射或私有 Proto |

**变更要求：** 调整 Core 公共接口须核查 Collector、Commander、Gateway、Sink、Data Generator 与测试的调用方；CLI 仅依赖明确公开的通用 API，不倒逼 Core 接受 CLI 专用对象。对 Core 中以固定 `instances/`、`templates/` 作为前提的旧诊断函数，不应宣称其具备任意路径、任意文件的通用比较能力。

# 8. 物理视图（部署视图）

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    subgraph OperatorHost["运维主机"]
        CLI["CLI 进程"]
        Config["cli.yaml"]
        Local["本地 configs_A / configs_B"]
        CLI --- Config
        CLI --- Local
    end
    CLI -->|内部 gRPC| Collector["Collector"]
    CLI -->|内部 gRPC| Commander["Commander"]
    CLI -->|内部 gRPC| Sink["Sink Service"]
    CLI -->|内部 gRPC| Gateway["Industrial Gateway"]
    CLI --> DG["Data Generator"]
    CLI --> PM["进程/容器管理器"]
    CLI --> Network["本地网络探测目标"]
    Collector --> Field["现场设备"]
```

<p class="figure-caption">图 8-1 CLI 与 Service 部署及通信边界</p>

<p class="table-caption">表 8-1 部署与故障边界</p>

| 类别 | 要求 | 故障影响 |
|---|---|---|
| CLI 主机 | 支持 Python 环境、gRPC 与本地文件访问 | CLI 自身不可用 |
| CLI 配置 | 自身 Endpoint/受控令牌/终端默认值 | 仅影响相关目标连接；帮助与本地探测可继续 |
| Service 网络 | CLI 到 Service gRPC 可达 | 对应远程命令不可用，不影响其他目标 |
| 进程管理器 | 按部署方式支持启停操作 | 仅 UR-02 不可用 |
| 本地网络探测 | 探测从 CLI 主机发出 | 结果不能代替 Collector 所在环境视角 |
| Service 配置目录 | 由各 Service 独立维护 | CLI 启动不依赖该目录 |


## 8.1 现行约束：统一 Docker/Compose 拓扑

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

<p class="figure-caption">图 8-2 CLI 管理与配置访问边界</p>

全部 wind-hub 容器使用同一个 OCI 镜像版本，按 ENTRYPOINT 选择角色；唯一权威 `deploy/compose.yaml` 列出全部角色，由服务名选择和注释裁剪。Configuration 独立 Docker project，业务模块可由手动 Docker/Compose 或 CLI 启动，两个方式传相同的 SERVICE_ID、CONFIGURATION_ENDPOINT、网络与卷。不同管理员不可并发编辑同一 Docker project。

## 8.2 现行约束：业务部署选择与一键启动

`deploy up --all` 表示**唯一 Compose 文件中实际定义且未被注释的所有业务 Service 实例**，排除 Configuration、CLI 自身和基础设施；可选仿真容器通过注释裁剪或由运维显式选择；不能根据 Farm/Service/Task enabled 任意创建或删除容器。有效 enabled 决定容器启动后业务 Task 是否运行，Docker Running、任务 READY、配置 enabled 三类状态分开显示。

Service 选择必须以当前 Compose 中的 Service ID/角色和 Configuration 已存在资源匹配；拒绝未知身份或 Compose 名称冲突。CLI 对所选服务先运行 `docker compose config --quiet`，解析完整 Compose 环境参数，检查 Configuration READY，并核实每个 `SERVICE_ID` 对应现行类型化 `GetServiceRuntimeConfig`；网络、镜像和卷的实际创建或连接由 Docker/Compose 执行，并据真实运行结果报告失败。CLI `deploy down` 只清理同一业务 Project 的受管容器，不删除独立 Configuration 容器或 SQLite 卷，也不删除 external 中间件。

# 9. CLI 客户端接口适配设计

## 9.0 Storage 宽表查询接口与参数

按正式 Contracts 中的 Storage 查询、聚合与导出 RPC 生成客户端，不依赖已废止的 Bundle 查询；保留业务叶子，删除逐点身份、逻辑键、哈希参数/输出。查询/聚合/导出过滤：--wind-farm-id、--device-id（可重复）、--device-type、--point-table-id、--data-level（必填）、--point-id（可重复）、--start-time、--end-time、--quality（可重复）、--schema-fingerprint；查询/聚合增加 --page-size、--page-token，聚合增加 --aggregation、--window-ms。配置 bundle 增加可重复 --exact-root（完整类型、ID、固定版本），与 roots/revision 互斥、依赖必取。JSON 保留组、列、值、NULL、质量与分页，表格按组输出，不伪造跨 Schema 对齐。其余管理参数及权限遵循 Contracts，全部叶子覆盖。最终叶子名称按现行 CLI 生成映射核验，不保留兼容命令。


本章只规定 CLI 如何消费远程接口；本地通用机制按第 7.3 节优先复用 Core。**所有 gRPC Service、RPC 参数、消息字段编号、枚举和 wire 兼容性由《Contracts 软件设计 v2_0》及上述基线的 `src/contracts/*.proto` 统一定义**。CLI 不拥有 Proto，不实现业务 Server，不得私自新增字段或通过空字符串模拟缺失字段。契约版本更新须先修改 Contracts 文档与 Proto，并检查所有调用方。

## 9.1 客户端通信与边界

Collector 的管理类 RPC（StartTask、StopTask、ReadPoints、InterrogateDevice，以及 CommonService 的配置快照、事件和 Diagnose）必须经 内网隔离与独立管理令牌双重约束。CLI 仅从执行进程环境变量 `WIND_HUB_COLLECTOR_ADMIN_TOKEN` 读取令牌，并通过 gRPC metadata `x-windhub-admin-token` 传递；缺少令牌时在本地拒绝调用，不降级为匿名访问，不将令牌写入 CLI 配置、命令参数、JSON 输出或日志。未受该令牌保护的只读 RPC 不附带管理凭证。多 Collector 部署时，使用相应运行环境隔离凭证。


<p class="table-caption">表 9-1 客户端通信与边界</p>

| 项目 | CLI 要求 |
|---|---|
| 连接 | 一个 Endpoint/访问主体对应可复用的 gRPC Channel；所有 Channel 在其所属 Event Loop 内创建与关闭 |
| 调用 | 对每次 Unary RPC 设置 deadline；保留远端 gRPC 状态与业务响应中的状态字段，不以网络异常推断副作用是否生效 |
| 权限 | 应用令牌身份凭据由 CLI 配置；服务端授权为唯一权威；交互确认不代替服务端权限 |
| 取消 | Ctrl+C 停止本地等待和后续轮询；受理状态不明的变更请求保持 UNKNOWN，不自动重发 |
| 状态 | 服务进程状态、gRPC 可达性、业务健康、期望状态与实际状态分别显示 |
| 分页 | 使用 Proto 定义的 page_size/page_token/next_page_token；无结果与查询失败分开 |
| 结果 | 将 protobuf 类型映射到统一的 CLI 输出，不用未定义的 wire 字段补齐展示 |

## 9.2 RPC 调用映射

下表以六份现行正式 Proto 为准：DataGeneratorService 的 `ListVariables/UpdateVariables` 已在 Proto 发布，是否可调用仍须按真实 Stub/Server 联调验证。Gateway 拟增的两个仿真执行 RPC 属于 Commander 与 Gateway 的内部控制执行通道，不作为 CLI 直接写入接口；CLI 继续通过 Commander 查询最终命令状态。

<p class="table-caption">表 9-2 RPC 调用映射</p>

| 目标 Service | RPC | CLI 业务命令/用途 |
|---|---|---|
| CommonService（各业务服务） | `GetServiceInfo`、`GetServiceStatus`、`GetCapabilities`、`GetMetrics`、`GetEvents`、`Diagnose` | 六项通用接口只读运行事实；配置提交/Reload 不属于 Common |
| 公共 CommonService（各服务） | `GetServiceInfo`、`GetServiceStatus`、`GetCapabilities`、`GetMetrics`、`GetEvents`、`Diagnose` | 通用六项只读能力；配置管理走 ConfigurationService，业务显式 Reload 走 ServiceConfigControl |
| 公共 CommonService（各服务） | `GetMetrics`, `GetEvents`, `Diagnose` | `metrics/events`、`diagnose` 系列 |
| CollectorService | `ListDevices`, `GetDevice`, `ListPoints`, `GetPoint` | `collector devices/device/points/point` |
| CollectorService | `ReadPoints` | `collector latest/watch`；watch 为客户端周期调用，不是 Streaming RPC |
| CollectorService | `ListTasks`, `GetTask`, `StartTask`, `StopTask` | `collector tasks/task/start/stop` |
| CollectorService | `GetPublishingStatus`, `InterrogateDevice` | `collector publishing`、`diagnose collector gi` |
| CommanderService | `ListDevices`, `GetDevice`, `ListPoints` | `commander devices/device/points`（均无现场值） |
| CommanderService | `SubmitCommand`, `SubmitCommands`, `GetCommandResult`, `GetRequestResult` | `commander write/batch/result/request-result` |
| SinkService | `ListDeliveries`, `GetDelivery`, `StartDelivery`, `StopDelivery` | `sink deliveries/delivery/start/stop` |
| IndustrialGatewayService | `ListGateways`, `GetGateway`, `StartGateway`, `StopGateway` | `gateway list/status/start/stop` |
| IndustrialGatewayService | `ListVariables`, `ReadVariables` | `gateway variables/read/watch` |
| IndustrialGatewayService | `ClaimTargets`, `UpdateVariables` | `gateway update` 的目标租约获取、令牌写入和释放 |
| DataGeneratorService | `ListDevices`, `GetDevice`, `ListScenarios`, `GetGeneration`, `StartGeneration`, `StopGeneration` | `data-generator devices/device/scenarios/status/start/stop` |
| DataGeneratorService（已发布） | `ListVariables`, `UpdateVariables` | `data-generator variables list/update`（按正式 Proto 及服务授权实施） |

## 9.2.1 五模块读写能力与限制

<p class="table-caption">表 9-3 五模块读写能力与限制</p>

| 模块 | 实时值读取 | 元数据/运行状态读取 | 写入及控制 |
|---|---|---|---|
| Collector | `ReadPoints`（一次性现场主动读） | Device、Point、Task、Publishing | `StartTask/StopTask`（业务任务） |
| Commander | **无** | Device、PointMetadata、CommandResult | `SubmitCommand/SubmitCommands`（真实设备），`GetCommandResult/GetRequestResult` 查询结果 |
| Sink Service | **无** | Delivery 配置及状态 | `StartDelivery/StopDelivery` |
| Industrial Gateway | `ReadVariables`（内存变量） | Gateway、Variable | `ClaimTargets/UpdateVariables`（内部变量）；`StartGateway/StopGateway` |
| Data Generator | **无独立样本读取 RPC** | Device、Scenario、Generation、目标 ModelVariable 目录 | `StartGeneration/StopGeneration`；目标 `UpdateVariables` 只修改可控模型输入，不写物理参数；生成样本仍经 Gateway 输出 |

所有业务监视以现有 Unary 为基础由 CLI 轮询；不能将 `GetMetrics`、`Diagnose`、`GetCommandResult` 或 `InterrogateDevice` 解释为通用实时值流。`InterrogateDevice` 是明确触发现场 IEC104 总召的诊断操作，独立于缓存监视。

## 9.3 Gateway 变量更新的租约语义

最新 `UpdateVariablesRequest` 除 `gateway_id`、`values` 外还有 `lease_token`；CLI 不得按 v1_1 的无令牌模型发送写入。执行 `gateway update` 时：

1. CLI 根据输入确定唯一的 `gateway_id` 与变量集合，使用 `ClaimTargets(action=ACQUIRE)` 申请独占租约，传入操作身份 `owner_id` 与有界 `lease_ms`。
2. 仅在 `accepted=true` 且获得非空 `lease_token` 后调用 `UpdateVariables`，原样携带取得的令牌；逐项检查 `results[]`。
3. 如操作时间跨越租约期限，按服务端契约通过 `ClaimTargets(action=RENEW)` 延续，不能使用过期令牌。
4. 操作完成后使用相同 owner、精确变量集合和令牌执行 `ClaimTargets(action=RELEASE)`；释放失败必须报告，不能宣称资源已释放。
5. ACQUIRE 失败时不发送更新；Update RPC 超时或断连时不自动重发，按 UNKNOWN 显示，可读回确认当前值，但读回不能证明此前提交是否发生。
6. 租约避免与 Data Generator 的既有目标写入冲突；CLI 不可抢占其他有效 owner 的租约。租约 TTL、授权与原子归属由 Gateway Server 裁决。

**服务端授权边界**：CLI 的 `--owner-id` 是业务标识而非 应用令牌身份。Gateway 把租约绑定到受认证主体；CLI 必须以同一安全主体执行 ACQUIRE、UpdateVariables 与 RELEASE，不可借用其他主体的令牌。`industrial_gateway.proto` 注释称租约为 per-Generation；普通 CLI 身份不因存在 `ClaimTargets` RPC 而自动获得 ACQUIRE 权限；仅当 Gateway 的正式服务端授权策略明确赋权该管理主体时，才允许 CLI 以自己的授权身份申请租约。未授权必须拒绝且不执行 `UpdateVariables`，不得绕过令牌或冒用 Generation owner。

**兼容性差异**：原 v1_1 第 9.6 节的两字段 `UpdateVariablesRequest` 示例已失效。此处不重定义字段号。CLI 仍保留 `gateway update` 命令，但须增加租约获取与释放的业务步骤。

## 9.4 当前配置管理与现场控制边界

CLI 调用 Configuration 的当前 SQLite View/Source Resource 和 `UpdateResources`，不提供不可变文件发布、Candidate、Deployment 选择或广播。配置数据库提交后，通过业务模块的 `ServiceConfigControl.ReloadConfig` 显式加载；指令的实际接收、执行、拒绝与反馈由 Commander、Gateway 等对应业务服务独立裁决。

## 9.5 契约缺口处理

CLI 发现契约不能表达的需求时，记录差异并提交 Contracts 统一演进，不得扩展本地私有 Proto、将关键结构编码进 `message` 字符串，或使用与实际 Server 不一致的演示 RPC。Proto 变更检查全部五个 Service、CLI、Data Generator 对 Gateway 的客户端以及测试。


## 9.5.1 CLI 对 Commander / Contracts 的操作边界

单点控制命令仍通过 `commander write` 进入正式 `SubmitCommand`；批量控制通过 `commander batch` 调用 `SubmitCommands`；`commander result` 使用 `command_id`，`commander request-result` 使用 `request_id`。批量命令文件支持 JSON 数组，或 YAML 根映射 `commands: [...]`；每项必须包含 `device_id`、`point_id`、`value`、`expected_revision`，可选 `expires_at`。CLI 将普通 JSON/YAML 标量显式转换为 `ScalarValue`，权限、设备/点有效性、全部受理与真实执行结果由 Commander 负责，不在 CLI 复制业务规则。

**客户端幂等标识：**CLI 在发出请求之前生成全局唯一 request_id（若提供 `--request-id` 则复用），并先写出到标准错误流供操作员记录；控制 RPC 只能在该输出后发出，使网络响应丢失时仍能查询；批量各项索引顺序必须保持。RPC 超时和 CANCEL 只结束客户端等待，不代表现场未执行；默认不自动生成新 request_id 重提，首先用既有 ID 查询。显式重新发起独立现场控制操作需用户授权，不能包装为自动重试。

**批量业务结果：**accepted 仅代表完整受理；CLI 不将收到 command_ids[] 当作已写入。各项 state/outcome 与 io_settled 均按 Commander 返回渲染；请求级 UNKNOWN、部分成功及部分失败需同时呈现，不自行汇总为 PASS。所有访问按正式 control/query 权限模型授权。Commander 返回 NOT_FOUND 也不能等同于“从未执行”。

**契约与版本声明：**配置由 Configuration 当前 SQLite 源表、Views 和 UpdateResources 原子维护；CLI 显式调用 ServiceConfigControl.ReloadConfig，返回实际生效状态。控制以 Commander 的正式接口为准，不存在配置广播和自动生效通知。

## 9.6 冻结接口与客户端行为（规范性）

CLI 以最新 Contracts 及正式 Proto 为唯一外部契约；配置库为独立的 Configuration Service。全量候选与最新修订查询必须先在 Configuration Repository Proto、服务端和 CLI 同步实现；不新增 NotifyConfigRevision RPC。Core 的 YAML/结构 Diff、网络与协议诊断原语优先复用。CLI 负责命令输入、跨 RPC 编排、分页和结果展示；所有受理、执行、审计、权限及配置生效的权威属于业务 Service。不得直接访问 Commander 数据库、修改共享配置文件或使用 Core Driver 绕过 Commander 现场控制。

**实时监视**：以 Collector ReadPoints、Gateway ReadVariables 和各服务状态 RPC 进行有界 Unary 周期轮询；若缺流式 RPC 不得虚构订阅。一个 endpoint 同一目标不重入、不积压；用户退出仅停止客户端任务，不能取消已被服务端确认受理的操作。缺样本、质量异常、时间过期、单项失败和网络失败分别展示，Commander ListPoints 不返回现场当前值。

**异步控制**：提交前生成并妥善保存客户端 request_id。用户使用 `commander write --request-id` 重用已保存 ID 时，必须显式提供原始 `--expires-at` 及 `--expected-revision`，避免自动产生新的截止时间导致同一 ID 请求指纹冲突；若原截止时间已过，不得创建新 ID 盲重提，优先用 `request-result` 查询；单点与批量分别调用 SubmitCommand、SubmitCommands；提交响应仅显示受理。用 GetCommandResult 或 GetRequestResult 查询逐项状态、聚合状态与 io_settled；未知响应不得更换 request_id 自动重发。Gateway ClaimTargets/UpdateVariables 仅更新虚拟协议 Server 变量，不是现场设备命令。

Gateway CLI `update` 的租约周期 `--lease-ms` 必须在 1000～60000 ms 内，所有 `UpdateVariables` 均要先成功 `ClaimTargets` 并携带完整目标集合的 `lease_token`。无令牌请求，即使变量暂未被认领，也应被拒绝。

**配置及验收**：GetServiceStatus 报告活动 revision/hash；Configuration 管理当前配置，ReloadConfig 显式生效。Restart Required 不代表热更成功。CLI 仅对显式指定的文件使用本地通用 Diff，不提供跨服务配置 Apply 事务。测试映射覆盖 UR/UC/ST/Marker、实际接口、失败路径及独立环境证据。

# 10. 交互式命令与终端呈现设计

## 10.1 交互式 Shell 约定

以交互式 Shell 为主要入口，`wind-hub <COMMAND>` 为单次命令辅助入口。**不设置双交互模式，仅保留一种交互式 Shell。** 技术组合：`Typer` 命令树、`prompt_toolkit` 编辑/补全/历史、`Rich` 表格/颜色/实时刷新、`grpcio` 客户端；不开发自有命令编辑器、历史管理或终端渲染器。

<p class="table-caption">表 10-1 交互式 Shell 约定</p>

| 操作 | 约定 |
|---|---|
| `wind-hub` | 启动会话并显示提示符 `wind-hub>`；CLI 启动不依赖任何业务 Service 在线 |
| `Tab` / 上下键 | 命令及可获取的服务/对象补全；会话命令历史导航，敏感参数不持久化 |
| `help` / `--help` | 按 Typer 命令树查看命令与参数帮助 |
| `Ctrl+C` | 中断当前前台监听/探测并返回 Shell，不停止远端生产采集任务 |
| `Ctrl+D` / `exit` | 关闭 CLI 会话与客户端 Channel，退出；不停止业务 Service |
| 单次命令 | 输出结构化结果并返回进程退出码；不进入 Shell |
| 输出模式 | 默认 Rich table；`--format json` 用稳定 Schema 供脚本消费 |

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Shell: wind-hub
    Shell --> Executing: 输入命令
    Executing --> Shell: 命令完成
    Executing --> Shell: Ctrl+C 取消前台显示
    Shell --> Exited: exit / Ctrl+D
    Exited --> [*]
```

<p class="figure-caption">图 10-1 交互式会话与前台命令生命周期（示意）</p>

## 10.2 命令树及参数规范

<p class="table-caption">表 10-2 CLI 命令树、参数及目标接口</p>

| 命令族 | 核心命令 | 目标及边界 |
|---|---|---|
| `help` | `help [command]` | 列出子命令、参数与示例 |
| `deploy` | `validate/plan/up/status/down` | 使用统一 Compose 管理业务 Service，不能停止 Configuration |
| `config view` | `get/list` | 当前只读业务 View |
| `config resource` | `get/list` | 受限源表资源查询 |
| `config update` | `--request JSON` | `UpdateResources` 原子更新及 `expected_revision` |
| `config db-info/check/export/restore` | `restore --yes` | 一致性备份、校验及经确认的安全恢复 |
| `service` | `info/status/reload/compose` | Common 状态与显式业务 Reload |
| 各业务命令 | Collector、Commander、Sink、Gateway、Data Generator、Storage | 具体接口由 Contracts 与对应模块设计规定 |

交互模式与单命令模式共用解析、参数验证和 RPC 调用；非交互命令需要有确定退出码，敏感凭据不得进入终端输出。

## 10.3 启动、服务状态与生命周期输出

```text
$ wind-hub
Wind Hub CLI（版本由程序实际构建信息提供）
Type 'help' for commands.

wind-hub> service status
SERVICE             RUNTIME       PROCESS    GRPC
───────────────────────────────────────────────────
Collector           containerd    RUNNING    READY
Commander           iSulad        RUNNING    READY
Sink Service        process       RUNNING    READY
Industrial Gateway  containerd    STOPPED    UNAVAILABLE
Data Generator           process       STOPPED    UNAVAILABLE

wind-hub> service start collector
Target       : collector
Runtime      : containerd
Manager      : STARTED
Service gRPC : READY
Result       : SUCCESS

wind-hub> service restart commander
Manager      : RESTARTED
Service gRPC : NOT_READY
Result       : PARTIAL
Message      : Process restarted; service readiness not confirmed
```

管理器操作成功不意味着 gRPC 一定已就绪。`service stop`/`restart` 对真实容器或独立 Linux 进程 生效；不能只改 CLI 内存状态。

## 10.4 当前配置管理及数据库操作输出

CLI 的配置操作以 Configuration 当前 SQLite 源表与只读业务 View 为准。读操作展示资源标识、关联 Farm、当前 `revision`；`config update --request JSON` 展示成功或明确的 CAS/权限/约束拒绝；`config db-info/check/export/restore` 展示结构版本、文件校验、数据库完整性及恢复状态。禁止输出 Candidate、不可变 YAML 文件发布或 Deployment 激活结果。

业务配置修订和进程实际生效修订分别显示，不得以源表 `enabled` 值冒充进程 READY。

## 10.4.1 Sink 数据等级及 Delivery 配置操作

Sink 的 Delivery 配置由 Configuration 当前 `serv_*`、`task_*`、`inst_*` 和点表数据提供。CLI 通过管理资源接口修改相关源表，经事务校验后显式调用 Sink Reload，并用 ServiceStatus 和 Delivery 状态确认实际生效。RAW、PROTOCOL、BUSINESS 等级及目标 Redis/Modbus/Kafka 不由 CLI 自行推导或写入本地 YAML。

## 10.5 Collector 对象查询和实时监视输出

```text
wind-hub> collector devices
DEVICE    PROTOCOL   ONLINE   TASK
──────────────────────────────────────
WTG001    modbus     YES      RUNNING
WTG002    modbus     NO       STOPPED

wind-hub> collector device WTG001
Device    : WTG001
Protocol  : Modbus TCP
Endpoint  : 192.0.2.10:502
State     : ONLINE

wind-hub> collector points WTG001
POINT          DATA TYPE     ACCESS
───────────────────────────────────
active_power   float32       READ
wind_speed     float32       READ

wind-hub> collector tasks
TASK      DEVICE   DESIRED   ACTUAL
─────────────────────────────────────
WTG001    WTG001   START     RUNNING

wind-hub> collector latest WTG001
POINT          VALUE       QUALITY    SAMPLED AT
──────────────────────────────────────────────────
active_power   1520.5 kW   GOOD       09:42:15.000
wind_speed     8.6 m/s     GOOD       09:42:15.000
```

持续模式使用 Rich 动态表格，`Ctrl+C` 仅停止显示，不停止 Collector 采集：

```text
wind-hub> collector watch WTG001
DEVICE: WTG001        Updated: 09:42:16       POLLING: ACTIVE
POINT          VALUE       QUALITY    AGE
──────────────────────────────────────────────
active_power   1522.0 kW   GOOD       125 ms
wind_speed     8.7 m/s     GOOD       125 ms

Press Ctrl+C to return to shell.
^C
wind-hub>
```

## 10.6 Commander 与 Sink 输出

```text
wind-hub> commander devices
DEVICE     WRITABLE POINTS   STATUS
───────────────────────────────────
WTG001     3                 AVAILABLE

wind-hub> commander write WTG001 active_power_limit 1200
Target: WTG001 / active_power_limit
Value : 1200
Confirm control command? [y/N]: y
Command ID : cmd-001
Accepted   : YES
Outcome    : PENDING

wind-hub> commander result cmd-001
Command ID : cmd-001
State      : COMPLETED
Outcome    : SUCCESS
```

```text
wind-hub> sink deliveries
DELIVERY       MODE       DESIRED   ACTUAL
──────────────────────────────────────────
tdengine-01    RELIABLE   START     RUNNING
redis-01       REALTIME   START     RUNNING

wind-hub> sink stop redis-01
Delivery : redis-01
Desired  : STOP
Actual   : STOPPED
Result   : SUCCESS
```

控制命令 UNKNOWN 不提示自动重试；脚本模式进行控制操作需显式确认参数或由上层授权工作流确认，`--yes` 本身不等于业务授权。

### 10.6.1 Commander 可信恢复命令（规范性）

新增 `commander recover-device`，仅负责调用 CommanderService.`RecoverDeviceControl`，不在 CLI 本地判定隔离是否安全。参数包含 `--device-id`、`--expected-revision`、`--request-id`、`--attestation-file`。证据文件按二进制读取并原样经受保护的 gRPC 通道发送，不在日志、命令回显或错误信息中打印原文；CLI 不签发、不修补、不伪造证明材料。

响应显示设备状态、`decision_id` 和证据摘要，不将 RPC 接收当成现场写入成功。无权限、过期证据、签发者/epoch 不符、证明方不可用或存储/审计失败时退出非零；不得将 BLOCKED 误报为 READY。命令不绕过现有 应用令牌身份、权限、配置修订和审计逻辑。

测试覆盖文件不可读、空证据、证据超限、RPC 权限失败、无可信证明方（fail-closed）、重复 request_id、冲突与成功响应解析；真实成功恢复必须在隔离证明方和现场安全机制均到位的环境进行独立 E2E 验证。

**当前实现边界**：恢复 CLI 已提供二进制证据有界读取、Base64/Protobuf bytes 编码及非零失败退出码，真实内部 gRPC 调用可达服务端（迁移前后须分别验收）；生产可信证明方与恢复成功路径未实现，禁止把命令存在或拒绝路径通过解释为运维功能可用。

## 10.7 Gateway 与 Data Generator 输出

以下为目标样式；具体对象和操作在两服务 Proto 确认后才能视为可执行命令。

```text
wind-hub> gateway list
GATEWAY       STATE      ENDPOINTS
──────────────────────────────────
edge-01       ONLINE     2

wind-hub> gateway status edge-01
Gateway : edge-01
State   : ONLINE
Traffic : 120 messages/s

wind-hub> gateway update edge-01 active_power=1200 enabled=true --owner-id operator-01 --yes
VARIABLE      SUCCESS  ERROR_CODE
──────────────────────────────────
wind_power    true     -
wind_speed    true     -
bad_variable  false    NOT_FOUND

wind-hub> gateway read edge-01 wind_power wind_speed
VARIABLE      VALUE
──────────────────────
wind_power    1200
wind_speed    8.5

wind-hub> data-generator devices
DEVICE      PROTOCOL    STATE
────────────────────────────────
virtual-01  Modbus TCP  RUNNING
virtual-02  IEC104      STOPPED

wind-hub> data-generator scenarios
SCENARIO      STATUS
──────────────────────
normal-wind   READY

```

`gateway update GATEWAY_ID VARIABLE_ID=JSON_VALUE [VARIABLE_ID=JSON_VALUE ...] --owner-id OWNER_ID [--lease-ms 30000] --yes` 是当前正式命令行接口。`VARIABLE_ID=JSON_VALUE` 为一个或多个位置参数，值按 JSON 标量解析（布尔、整数、有限浮点数或字符串），变量 ID 不得重复；`--owner-id` 为必填业务操作标识，`--lease-ms` 合法范围为 1000～60000。当前没有 `--values PATH` 选项，不能将 JSON 文件输入写为已实现行为。CLI 按 `ScalarValue` 类型编码。CLI 不接受原始工业协议地址作为更新目标，不以 `Variable.writable` 自行推断 gRPC 更新权限；CLI 需先调用 `ClaimTargets` 获取有效 `lease_token`，更新后释放租约，由 Gateway 返回逐项结果。需要确认实际状态时显式执行 `gateway read`，不可将提交成功和读回一致性混为一项保证。

## 10.8 远程诊断与跨服务链路输出

```text
wind-hub> diagnose collector WTG001
STAGE          STATUS    DURATION    EVIDENCE
────────────────────────────────────────────────
Config         PASS      0.2 ms      Endpoint resolved
TCP            PASS      2.1 ms      Connected
Protocol       PASS      4.8 ms      Modbus response
Acquisition    PASS      1.0 ms      Task running
NATS Publish   PASS      3.5 ms      Publish acknowledged
Overall        PASS
Scope          Collector -> NATS only

wind-hub> diagnose pipeline WTG001 --sink-id ems_power
STAGE                    STATUS    EVIDENCE
─────────────────────────────────────────────
Collector acquisition    PASS      Sample available
NATS publish             PASS      Acknowledged
Sink consume             PASS      Delivery received
Target storage           UNKNOWN   Write evidence unavailable
Overall                  UNKNOWN
```

`diagnose commander`、`diagnose sink`、`diagnose gateway`、`diagnose data-generator` 复用 `STAGE/STATUS/DURATION/EVIDENCE` 结构。需要导出报告时通过统一 `--output PATH.json` 参数保存结果；终端打印不依赖文件导出。

## 10.9 本地三种网络探测输出

```text
wind-hub> net scan 192.168.1.0/24
Network : 192.168.1.0/24
Method  : ICMP
Progress: 254/254 (100%)

IP ADDRESS       STATUS    LATENCY
────────────────────────────────────
192.168.1.1      UP        0.8 ms
192.168.1.10     UP        1.2 ms
192.168.1.100    UP        2.1 ms

Scanned     : 254
Reachable   : 3
No response : 251
Duration    : 3.24 s
```

```text
wind-hub> net industrial 192.168.1.100
Target : 192.168.1.100
Method : TCP Connect

PORT    PROTOCOL       STATUS    LATENCY
─────────────────────────────────────────
102     Siemens S7     CLOSED    1.3 ms
502     Modbus TCP     OPEN      2.1 ms
2404    IEC 104        OPEN      1.8 ms
4840    OPC UA         CLOSED    1.2 ms
44818   EtherNet/IP    TIMEOUT   1000 ms
48898   ADS Router     OPEN      2.3 ms

Scanned : 6
Open    : 3
Closed  : 2
Timeout : 1
Duration: 1.08 s
```

```text
wind-hub> net tcp 192.168.1.100 502
Target   : 192.168.1.100
Port     : 502
Protocol : TCP
Status   : OPEN
Latency  : 2.1 ms
Message  : TCP connection established
```

## 10.10 运行指标与事件输出

```text
wind-hub> collector metrics
METRIC                 VALUE
──────────────────────────────
active_devices         82
samples_per_second     820
publish_errors_total   3

wind-hub> collector events
TIME       SEVERITY   DEVICE    EVENT
────────────────────────────────────────────
09:42:01   WARNING    WTG002    connection lost
09:42:10   INFO       WTG002    recovered

wind-hub> commander metrics
METRIC            VALUE
───────────────────────
pending_commands  1

wind-hub> sink metrics
METRIC              VALUE
─────────────────────────
deliveries_running  2
```

## 10.11 通用异常、JSON 与退出码

```text
wind-hub> collector watch WTG003
Result  : UNAVAILABLE
Code    : SERVICE_UNREACHABLE
Message : Collector gRPC endpoint not reachable

wind-hub> commander result cmd-002
State   : UNKNOWN
Message : Command execution outcome cannot yet be confirmed
Action  : Query the same command ID later; do not resubmit blindly

wind-hub> config apply collector cand-stale
Result  : FAILURE
Code    : REVISION_CONFLICT
Message : Snapshot revision changed; fetch the current snapshot
```

```json
{
  "schema_version": 1,
  "command": "net tcp",
  "status": "SUCCESS",
  "target": "192.168.1.100:502",
  "data": {"tcp_state": "OPEN", "latency_ms": 2.1},
  "error_code": null
}
```

<p class="table-caption">表 10-3 统一退出码目标</p>

| 退出码 | 含义 |
|---|---|
| 0 | 操作成功或只读查询成功 |
| 1 | 明确执行失败 |
| 2 | 参数非法、配置错误或权限拒绝 |
| 3 | 结果未知、服务不可达或不支持（JSON 中保留具体分类） |
| 4 | 操作部分成功，存在失败或未生效项 |
| 130 | 单次命令被用户中断 |

统一 JSON Schema 与命令层错误映射必须在实现时冻结并通过测试验证；上述仅为目标契约，不是现行程序执行结果。所有终端示例均为**模拟数据**。


## 10.12 仿真变量目录与运行时更新命令

**接口实施门槛**：正式 Proto 与生成绑定必须一致，Data Generator Server 和 CLI 均须实现可调用的变量发现与更新；仅声明接口或返回 `UNIMPLEMENTED` 不构成功能完成。

基于 Data Generator v2_0 与 Contracts v2_0，本节定义变量发现与运行时模型输入更新。完整功能必须以真实 Server/CLI 调用验收为依据；既有设备、场景及生成任务契约不变。

<p class="table-caption">表 10-4 仿真变量目录与运行时更新命令</p>

| CLI 命令（目标） | 调用 RPC | 作用与输出 |
|---|---|---|
| `data-generator variables list --generation-id G --device-id D` | `DataGeneratorService.ListVariables` | 列出有效模型 point_id、来源（POINT_TABLE/WEATHER_INPUT）、数据类型、单位、INPUT/STATE/OUTPUT、writable、范围、说明及设备 PointTable 版本 |
| `data-generator variables update --generation-id G --device-id D --point-id P --value V --request-id R` | `DataGeneratorService.UpdateVariables` | 仿真输入更新，回显 request_id、accepted、effective_step、错误 |
| `data-generator variables update --generation-id G --device-id D --values-file F --request-id R` | `DataGeneratorService.UpdateVariables` | 同一设备多个输入的一次原子批；文件中的每点仅声明 point_id/value，不覆盖类型和单位 |
| `gateway describe --gateway-id ID`（或对应已有查看命令） | Gateway 状态和配置读取 | 查看当前 Server 的控制目标类型、目标端点的脱敏标识及运行状态；不暴露 访问凭据 |

CLI 对输入值的解析须使用 `ListVariables` 的逻辑类型：bool 仅接受严格布尔，不因 Modbus 编码为 uint16 而宽松接受 0/1；字符串采用明确编码，浮点拒绝 NaN/Inf。POINT_TABLE 变量的单位按共享点表，WEATHER_INPUT 变量的单位按气象模型 Schema；CLI 不隐式转换数值量纲。修改范围由 Generator 动态 `writable` 给出，CLI **不维护第二份硬编码的变量白名单**。所有写操作需要独立授权身份；交互式 shell 在提交之前展示目标 Generation/设备/点 ID/数值/单位，非交互 JSON/脚本模式要求显式参数，不在后台自动重试换 request_id。超时不宣称未写入，允许用户持**相同请求摘要、相同 request_id** 重试以获取幂等裁决，不得自动生成新的 request_id。成功的 accepted 表示在 effective_step 受理待生效，不代表实际设备状态立即达到目标。

`gateway update` 的含义仍是对 Gateway 变量 Store 的租约数据注入，不产生 Modbus on_write/Commander 控制事件；`data-generator variables update` 直接修改合法仿真模型输入（经 DataGeneratorService 而非 Gateway ClaimTargets），也**不属于真实设备现场写入**；`commander write` 仍用于 Commander 管理的真实工业协议写入。CLI 不为此改造 Commander Proto。人工验收时若需经 Gateway2 工业协议 Server 进行 FC06/16 写入，需要**明确的工业协议 Client 功能或测试客户端**，不能把 Gateway 的 gRPC UpdateVariables 误认为 Modbus 写控制。该能力须遵守既有 CLI 网络探测和权限边界，不得隐式通过直接修改 Generator 输入代替工业全链路验收。

### 10.12.1 错误与验收

<p class="table-caption">表 10-5 仿真变量目录与运行时更新命令：错误与验收</p>

| 错误情形 | 预期 |
|---|---|
| 指向真实设备或非活跃 Generation | 拒绝且无副作用 |
| point_id 不存在、非 INPUT、模型参数、类型或单位错误、越界 | 整批拒绝，不能部分更新；气象输入可来自 WEATHER_INPUT 而非 PointTable |
| 批内重复点 | 整批拒绝 |
| 同 request_id 不同摘要 | 幂等冲突 |
| 同 request_id 相同请求重试 | 相同 effective_step，不重复施加 |
| Gateway 控制目标未配置或不通 | 查询和诊断区分未发送、发送未知和明确拒绝 |
| JSON、交互、脚本模式 | 相同错误码、字段顺序和退出码约定 |

### 10.12.2 CLI 专属配置

`deploy/cli.yaml` 已有 Gateway 与 Data Generator endpoint/授权令牌配置必须与实际 RPC 服务对应；新增两个命令**优先复用同一个 Data Generator 客户端连接和 应用令牌身份来源**，不增加第二套 endpoint。权限不足时拒绝更新，不自行回退到明文或不受限身份。CLI 不加载或改写 `devices_sim.yaml` 来推断模型权限，权限及模型变量以服务端 `ListVariables` 的结果为准。


## 10.13 现行约束：CLI 运行模式和引导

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

## 10.14 现行约束：命令语法与输出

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

# 11. CLI 自身配置与运行参数

## 11.1 CLI 自身引导与当前配置来源

CLI 自身通过 `deploy/cli.yaml` 获取 Docker/Compose 入口及 Configuration Endpoint。Configuration Service 为所有业务配置的唯一 SQLite 持久化权威，其当前 View 和源表只能通过正式 gRPC 访问。不存在业务 YAML 根目录发布、Deployment 文件选择或进程内配置双写；Configuration 本身的独立启动配置与业务资源保持隔离。

## 11.2 CLI 配置示例（目标字段）

```yaml
schema_version: 1
file_version: "1.0.0"
cli:
  prompt: "wind-hub> "
  output_format: table  # table | json
  timeout_seconds: 5
  history: true
  max_display_rows: 1000
  poll_interval_ms: 1000
  poll_reconnect_attempts: 3
  snapshot_max_bytes: 67108864
  diff_max_file_bytes: 1048576
  diff_max_output_lines: 10000
services:
  collector:
    grpc_endpoint: "127.0.0.1:50051"
    auth_token_env: WIND_HUB_CLI_ACCESS_TOKEN
    manager: containerd
    target: collector
    namespace: default
    manager_socket: "/run/containerd/containerd.sock"
  commander:
    grpc_endpoint: "127.0.0.1:50052"
    auth_token_env: WIND_HUB_CLI_ACCESS_TOKEN
    manager: isulad
    isula_binary: "/usr/bin/isula"  # 固定绝对路径，不调用 Shell
    target: commander
  sink:
    grpc_endpoint: "127.0.0.1:50053"
    auth_token_env: WIND_HUB_CLI_ACCESS_TOKEN
    manager: process
    target: sink
    process:
      argv: ["/usr/bin/python3", "-m", "sink_service.main", "--config-root", "/etc/wind-hub"]
      cwd: "/opt/wind-hub"
      state_dir: "/var/lib/wind-hub/cli-processes"
      log_file: "/var/log/wind-hub/sink.log"
  gateway:
    grpc_endpoint: "127.0.0.1:50073"
    auth_token_env: WIND_HUB_CLI_ACCESS_TOKEN
    manager: containerd
    target: gateway
    namespace: default
    manager_socket: "/run/containerd/containerd.sock"
  data-generator:
    grpc_endpoint: "127.0.0.1:50061"
    auth_token_env: WIND_HUB_CLI_ACCESS_TOKEN
    manager: process
    target: data-generator
    process:
      argv: ["/usr/bin/python3", "-m", "data_generator.main", "--configuration-endpoint", "config-svc:51060"]
      cwd: "/opt/wind-hub"
      state_dir: "/var/lib/wind-hub/cli-processes"
      log_file: "/var/log/wind-hub/data-generator.log"
network_probe:
  max_hosts: 1024
  max_concurrency: 64
  timeout_seconds: 1
  industrial_tcp_ports: [102, 502, 2404, 4840, 44818, 48898]
```

以上 Endpoint、访问令牌引用、运行目标和上限全为**配置格式示例**，不代表项目真实端口或出厂值。iSulad 固定以本机 isula CLI 适配；containerd 使用实际 Namespace 与 Socket 配置；敏感凭据不可嵌入命令历史。

### 11.2.1 配置字段与 Sink Main/Worker 部署约束

<p class="table-caption">表 11-1 CLI 配置示例（目标字段）：配置字段与 Sink Main/Worker 部署约束</p>

| 字段 | 必填条件 | 语义与校验 |
|---|---|---|
| `schema_version` | 总是 | 固定已支持 Schema 版本，未知版本拒绝加载 |
| `file_version` | 总是 | 必须是 `MAJOR.MINOR.PATCH` 字符串，不允许缺省或使用 `v` 前缀 |
| `services.<id>.grpc_endpoint` | 独立提供 gRPC Server 时 | `host:port` 或明确 URI；不提供业务 RPC 的进程仅通过进程管理器管理 |
| `services.<id>.auth_token_env` | 访问需授权的内部 RPC 时 | 可选环境变量名称，运行时读取受控授权令牌，禁止在 YAML 中保存明文令牌 |
| `services.<id>.manager` | 执行服务启停时 | `containerd`、`isulad`、`process` 三选一 |
| `target`、`namespace` | 使用对应管理器时 | target 为固定白名单 ID；containerd 必填 namespace；process target 是受控服务 ID |
| `process.argv/cwd/state_dir/log_file` | process | 程序绝对路径及受控工作目录、PID 状态和日志路径；不用 shell/systemd |
| `manager_socket` | containerd | 本地 Unix Socket，权限严格限制 |
| `isula_binary` | iSulad | 固定的 `isula` 可执行文件绝对路径；调用时禁止 shell=True |
| `network_probe.*` | 使用本地探测时 | 非负、有界，非法端口或超大网段须拒绝 |

Sink Service 采用单一 Main 进程和 Main 管理的 Realtime、Reliable 两个 Worker。CLI 服务生命周期只面向 Main 的一个 `sink` 管理目标；Main 通过内部 IPC 启停、监督两个 Worker。业务 RPC 只面向 Main 的唯一 gRPC 端点，Sink 命令不保留多余的 `--service` 选择参数；不得把 Worker 伪装成可独立管理的 Sink Service。

```yaml
services:
  sink:
    grpc_endpoint: "127.0.0.1:50053"
    auth_token_env: WIND_HUB_CLI_ACCESS_TOKEN
    manager: process
    target: sink
    process:
      argv: ["/usr/bin/python3", "-m", "sink_service.main", "--config-root", "/etc/wind-hub"]
      cwd: "/opt/wind-hub"
      state_dir: "/var/lib/wind-hub/cli-processes"
      log_file: "/var/log/wind-hub/sink.log"
```

Realtime 与 Reliable 的运行状态及独立故障需经 Main 的正式状态/指标接口分别查询；Main READY 不能替代两 Worker 的业务就绪证明。


### 11.2.2 运行参数与上限

<p class="table-caption">表 11-2 CLI 配置示例（目标字段）：运行参数与上限</p>

| 参数 | 首版默认值 | 上限 / 约束 |
|---|---|---|
| `cli.timeout_seconds` | 5 s | 可配置 1～120 s；副作用超时不推断远端失败 |
| `cli.max_display_rows` | 1000 | 1～10000；JSON 分页需明示是否完整 |
| `cli.poll_interval_ms` | 1000 ms | 200～60000 ms；每个监视命令最多一个在途请求，超时跳过轮次 |
| `cli.poll_reconnect_attempts` | 3 | 0～10；只读轮询允许重试，副作用操作不重试 |
| `cli.snapshot_max_bytes` | 67108864 | 64 MiB（完整快照传输及导出上限）；超限明确拒绝，不截断提交 |
| `cli.diff_max_file_bytes` | 1048576 | 超过 1 MiB 的文本文件只报告差异及大小，不渲染逐行 Diff |
| `cli.diff_max_output_lines` | 10000 | 多余差异行省略并提示截断，统计必须完整 |
| `network_probe.max_hosts` | 1024 | 1～4096；超限拒绝整个网段 |
| `network_probe.max_concurrency` | 64 | 1～256 |
| `network_probe.timeout_seconds` | 1 s | 0.1～30 s |

`cli.yaml` 未指定参数时按本表默认值加载；配置值超限直接拒绝，不静默放宽。远端 Service 对分页/快照的服务端限制可更严格，须以明确错误反馈。

## 11.3 命令入口

```bash
wind-hub
wind-hub service status
wind-hub --format json collector latest WTG001
wind-hub config diff ./configs_A ./configs_B
wind-hub net industrial 192.168.1.100
```

## 11.4 Data Generator 配置来源与设备模型展示

CLI 对 Data Generator 的场景查询与启动命令使用 `scenarios` 的服务级配置，设备身份与点元数据来自共享 `devices_sim.yaml` 和 Point Table。配置差异比较不得把旧的独立 Scenario 文件认定为当前服务配置，也不应要求用户在 CLI 再输入逐点 Gateway 输出映射。CLI 不修改设备型号固有物理参数；相关内容由版本化模板配置管理和受权配置写入方维护。

## 11.5 BusinessPoint 一对一映射与配置维护门禁

业务点和协议点映射应满足 Configuration 当前 SQLite 模型规定的一对一约束。CLI 不自行推断 PointTable 版本，不从多个目录候选自动选择最新文件。对点表、设备、Service 和 Task 的维护均必须通过 Configuration 白名单 CRUD、外键与跨 Farm 检查，并以明确的业务 Reload 验证实际生效。

## 11.6 现行约束：当前配置管理

CLI 的 `config view get/list` 通过 ViewType 调用 `GetResource/ListResources` 读取当前只读业务 View；`config resource get/list` 通过 ResourceType 调用 `GetSourceResource/ListSourceResources` 读取规范化源表，再用 `UpdateResources` 执行一次事务中的 Create/Update/Delete/SetEnabled，并带 `expected_revision` CAS 和 request_id。SQLite 成功提交只意味着权威配置变化，不代表所有在线业务模块已生效；按当前任务引用和 Service 关联展示可能受到影响的业务 Service，但不自动 Reload。PointTable 业务版本与 SQLite Schema 版本不是配置发布版本；用户只能看到一套当前配置。

Config Service 的 `ExportDatabase` 返回一致性 SQLite 文件，`RestoreDatabase` 接收经校验的 SQLite 文件并替换当前库。CLI 不将文件恢复和业务 Service Reload 隐式串联，不对配置服务执行 Reload。SQLite 是唯一持久配置权威，CLI 不保存业务配置备份目录或历史配置 Repository（用户通过 ExportDatabase 保存的数据库文件不属于运行配置快照）。

## 11.7 现行约束：业务 Reload 与实际状态

`service reload <id>` 只调用该业务模块的 `ServiceConfigControl.ReloadConfig`。返回 APPLIED、UNCHANGED、FAILED、RESTART_REQUIRED；不可热切换时 CLI 明确提示独立容器重启，不能自动借 reload 触发 Docker 重建。返回新/旧 config_revision/hash 均指**当前已生效**数据；要区分数据库刚提交的 revision 与目标业务模块实际生效 revision。

`service info` 展示 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id；`service status` 展示 Docker/Compose 进程状态、Common runtime_state、health、dependencies、当前生效 revision/hash、loaded_at 和最近 Reload。若业务容器冷启动失败而 Common 尚未监听，使用 Docker ps/logs/inspect 定位失败，不能凭空返回业务 status。

## 11.8 现行约束：运行依赖与错误

CLI 在没有 Configuration 时仍可执行 `deploy plan`（读取唯一 Compose 与邻接 `.env`）及 `deploy validate`（Docker Compose 语法校验），但涉及当前业务配置、冷启动或 Reload 时必须报告 Configuration UNAVAILABLE。启用的业务 Task 决定外部中间件与工业设备要求；内部中间件受当前部署选择控制，external 连接不由 CLI 创建/删除。Docker 命令超时或返回 UNKNOWN 时重新查询真实资源状态，不盲目重复创建。

# 12. 关键技术契约

## 12.1 当前 SQLite 数据库的检查、导出和恢复

CLI 通过 Configuration 专有 RPC 查询数据库状态、执行完整性检查和一致性导出。恢复操作需要显式确认与管理员 Bearer 授权；由服务端验证文件长度、SHA-256、数据库结构版本、完整性和外键后原子替换。失败时必须保留或恢复旧数据库，不得通过复制 WAL 运行文件实施在线恢复。

```mermaid
flowchart LR
    A["CLI db-info/check"] --> B["Configuration 数据库检查"]
    C["CLI export"] --> D["SQLite Backup API 一致性文件"]
    E["CLI restore --yes"] --> F["校验、隔离替换与重新打开连接"]
```

## 12.2 CLI 本地一次性网络探测

<p class="table-caption">表 12-1 CLI 本地一次性网络探测</p>

| 命令 | 方法 | 输出 | 注意 |
|---|---|---|---|
| `net scan CIDR` | ICMP 主机发现 | 可达 IP、延迟、扫描数及无响应数 | 无响应不等于离线 |
| `net industrial IP` | TCP Connect 扫描固定预设端口 | 端口/协议提示、OPEN/CLOSED/TIMEOUT | 端口提示不代表协议识别成功 |
| `net tcp IP PORT` | 一次 TCP Connect | 状态、耗时、错误 | 不进行工业协议握手 |

Core 统一提供 TCP、单主机 ICMP、批量端口探测；CLI 负责 CIDR 枚举和有界编排，只有 CLI 独有逻辑保留本地。Core 的 `scan_ports` 当前并发上限为 16；CLI 不得将本地原有 64/256 的默认值直接传给它而忽略接口限制。Core 当前网络诊断主要面向 Linux；平台能力不足要明确返回 UNSUPPORTED/UNKNOWN，不得制造探测成功。

端口预设：Siemens S7/102、Modbus TCP/502、IEC104/2404、OPC UA/4840、EtherNet/IP/44818、ADS Router/48898。ADS Router TCP 端口与 AMS 目标端口不同。使用成熟系统工具/标准库，不重复实现操作系统网络协议栈；网段扫描并发、范围和超时有上限。

## 12.3 跨模块数据监视、写入与远程诊断边界

`collector latest/watch` 调用 Collector `ReadPoints` 对现场设备执行一次读取或周期性发起独立读取；`gateway read/watch` 使用 Gateway `ReadVariables` 内部变量；`monitor <service>` 使用该模块现有只读状态 RPC。三类展示必须标明数据来源；命令结果、Delivery 状态和 Generation 状态不等于当前测点值。Collector 的 `ReadPoints` 是现场主动读取，不读取采集缓存，也不触发 NATS 发布；诊断接口不会隐式执行现场主动读。远程底层 I/O 的取消与安全释放由所属 Service 负责；CLI 只停止后续轮询、取消在途 gRPC 请求并释放 Channel。跨服务诊断的整体结论必须与实际阶段证据相符。

## 12.4 Core 复用的错误与结果适配

Core `DiagnosticResult` 与 gRPC Service 的响应分别来自本机和远程执行环境。CLI 展示时必须保留 `source`、实际执行位置、测量时间及局限说明，不能将 Core `PASS`（TCP 建连）解释成工业协议正常，也不得将 Core `compare_config` 的“配置语义相同”解释成“两个文件树的字节内容相同”。Core 异常由 CLI 统一错误信封封装，不吞掉取消、超时与权限错误；终端格式化与 CLI 退出码由 CLI 自身负责。

# 13. 安全与可观测性

<p class="table-caption">表 13-1 CLI 安全与可观测性约束</p>

| 主题 | 设计约束 |
|---|---|
| 认证与权限 | 服务 RPC 使用 内网隔离和服务端对象授权；运行时管理器使用受限 Socket/管理接口权限 |
| 服务目标白名单 | CLI 只管理 `deploy/compose.yaml` 中明确列出的受管业务容器，不管理 Configuration、第三方服务或任意 PID/进程 |
| 现场控制 | 仅调用 Commander；不由 CLI 判断底层写入是否生效；不自动重试 UNKNOWN |
| 配置 | Push/Apply 由服务端校验、提交和审计；本地 Diff 只读，报告敏感值脱敏 |
| 终端 | 命令历史不保存密钥及敏感参数；Rich 输出不泄露认证字段 |
| 日志与报告 | CLI 日志、运维报告、Service 审计独立，不用普通日志代替审计 |
| 可观测性 | CLI 记录目标、调用耗时、结果、相关 ID；远程指标和事件仍由对应 Service 权威提供 |
| 服务隔离 | 单个服务 UNAVAILABLE 不阻断其他服务查询和本地网络探测 |


## 13.1 现行约束：安全与容器管理

Docker Socket 等同宿主高权限，不向通用业务容器挂载；CLI 不拥有任意 SQL 执行权。受控配置写入的跨 Farm、Sink Target、设备协议类型约束由 Configuration 原子检查；CLI 需要显示失败原因但不绕过验证。管理/业务 gRPC 只绑定可信 bridge，工业端点按目标 Gateway macvlan 地址配置；不将控制接口暴露公网。

## 13.2 现行约束：命令状态与异常返回

每个 CLI 子命令保留进程返回码、操作对象、时间、请求关联 ID；错误分为配置不可用、权限失败、资源不存在、Revision 冲突、Docker 对象归属冲突、超时、业务未 READY、Reload 无法热切换等。CLI 不在异常时自行修改 Configuration 的版本标识或重新发布旧目录配置。

# 14. 测试与验收

## 14.1 测试依据与层级

执行第 2.4、2.4.1 节规定。Core 复用还须验证 CLI 未重复实现 TCP/ICMP/端口探测、错误语义正确且与 Core API 版本一致：Unit 基于逻辑规则，Component 基于组件契约，Integration 基于第 9 章真实接口，System 以第 4 章 UC 及场景为主基线并补充第 9～13 章非功能约束。所有系统测试使用真实 CLI 进程和真实通信链路；容器内允许模拟业务 Server，管理器必须真实。

<p class="table-caption">表 14-1 各层级代表性测试文件与 Marker</p>

| 测试文件名 | 层级 Marker | 专题 Marker | 场景 Marker | 测试说明 |
|---|---|---|---|---|
| `test_parser.py` | unit | contract | interactive | 命令参数、输入约束及退出码 |
| `test_directory_diff.py` | unit | reliability | filesystem | 本地目录完整比对 |
| `test_poll_scheduler.py` | unit | reliability | polling | ReadPoints 轮询不重入、跳过积压轮次 |
| `test_shell.py` | component | usability | interactive | Prompt、Tab、Ctrl+C、历史及输出 |
| `test_network_probe.py` | component | reliability | network | 有界 ICMP/TCP 探测及取消 |
| `test_core_reuse.py` | component | contract | core_reuse | Core 的 ping/tcp/scan_ports 复用、结果适配、无重复底层网络 I/O |
| `test_gateway_lease_client.py` | integration | contract | lease | ClaimTargets 与 UpdateVariables 真实请求字段、权限及释放语义 |
| `test_containerd_real.py` | integration | reliability | real_container | 真实 containerd Daemon 及容器 |
| `test_isulad_real.py` | integration | reliability | real_container | 真实 iSulad Daemon 及容器 |
| `test_native_process_real.py` | integration | reliability | real_process | 真实独立 Linux 进程 |
| `test_grpc_contract_real.py` | integration | contract | real_service | 五服务公共与专属 Unary RPC（现行 Generator 8 项；Gateway 2 项拟增另行验收）、内部网络隔离、错误映射 |

## 14.2 System Test：全 UC 与场景追溯矩阵

每项 `UC-xx-S01/S02/S03` 必须有可定位 System Test；一个文件可容纳多个测试函数，但场景不得遗漏。以下为**待实现的测试计划，不表示已经存在或通过**。每行场景必须实现可定位的独立测试函数或参数化 ID；行内多个操作和故障类型应分别参数化验证，不能只执行其中一个。测试输入、断言及环境记录在测试代码和验收报告中。

<p class="table-caption">表 14-2 System Test 全场景映射</p>

| 需求 | UC / 场景 | 技术契约 | 测试文件名 | 层级 Marker | 专题 Marker | 场景 Marker | 验证内容与预期结果 |
|---|---|---|---|---|---|---|---|
| UR-01 | UC-01-S01 | 9.1～9.2；10 | `test_shell_e2e.py` / `test_uc_01_s01` | `module` | `functional` | `normal` | Shell 启动与退出；断言启动返回提示符，退出不停止远端服务 |
| UR-01 | UC-01-S02 | 9.1～9.2；10 | `test_shell_e2e.py` / `test_uc_01_s02` | `module` | `functional` | `exception` | 参数、历史、补全和 JSON；断言非法参数退出2；帮助/补全包含配置命令，JSON可解析 |
| UR-01 | UC-01-S03 | 9.1～9.2；10 | `test_shell_e2e.py` / `test_uc_01_s03` | `module` | `reliability` | `exception` | 远端不可达及中断；断言不可达退出3，Ctrl+C回Shell并能继续执行命令 |
| UR-02 | UC-02-S01 | 10.3；11.2 | `test_runtime_e2e.py` / `test_uc_02_s01` | `module` | `functional` | `normal` | 状态查询及启停重启；断言每种运行时 start→RUNNING、stop→STOPPED、restart 后 PID/状态更新 |
| UR-02 | UC-02-S02 | 10.3；11.2 | `test_runtime_e2e.py` / `test_uc_02_s02` | `module` | `functional` | `exception` | 重复操作、延迟就绪；断言重复启停无误杀；进程运行而 gRPC 不就绪分别显示 |
| UR-02 | UC-02-S03 | 10.3；11.2 | `test_runtime_e2e.py` / `test_uc_02_s03` | `module` | `security` | `exception` | 权限、不可达、超时及异常退出；断言权限拒绝不改变目标状态；超时不谎报成功；异常退出可识别 |
| UR-01、UR-03 | UC-03-S01 | 9.2；10 | `test_service_info_e2e.py` / `test_uc_03_s01` | `module` | `functional` | `normal` | 基本状态及能力；断言当前启用服务均返回身份/版本、健康和能力 |
| UR-01、UR-03 | UC-03-S02 | 9.2；10 | `test_service_info_e2e.py` / `test_uc_03_s02` | `module` | `functional` | `exception` | 当前启用服务查询和 JSON；断言服务输出结构一致；JSON含独立健康/能力字段 |
| UR-01、UR-03 | UC-03-S03 | 9.2；10 | `test_service_info_e2e.py` / `test_uc_03_s03` | `module` | `reliability` | `exception` | 授权失败、不支持、依赖异常；断言无效访问令牌拒绝并非零退出；UNIMPLEMENTED退出3；依赖故障不显示READY |
| UR-04 | UC-04-S01 | 9.2；10 | `test_snapshot_e2e.py` / `test_uc_04_s01` | `module` | `functional` | `normal` | `config update --request` 验证 CRUD 原子提交、修订冲突、显式 Reload 与实际生效状态；测试文件名需与当前实际用例核实 |
| UR-04 | UC-04-S02 | 9.2；10 | `test_snapshot_e2e.py` / `test_uc_04_s02` | `module` | `functional` | `exception` | 当前资源 CAS 冲突与 Reload 校验边界；旧 revision 拒绝事务提交，非法业务关联不得生效 |
| UR-04 | UC-04-S03 | 9.2；10 | `test_snapshot_e2e.py` / `test_uc_04_s03` | `module` | `security` | `exception` | 部分生效、断连与恢复查询；断言逐对象部分失败退出4；Get运行视图可查询最后生效错误 |
| UR-05 | UC-05-S01 | 12.1 | `test_diff_e2e.py` / `test_uc_05_s01` | `module` | `functional` | `normal` | 增删改及容量统计；断言新增1删除1修改1未变2；两侧文件数均4；字节统计精确 |
| UR-05 | UC-05-S02 | 12.1 | `test_diff_e2e.py` / `test_uc_05_s02` | `module` | `functional` | `exception` | 文本/二进制、空目录；断言空目录为0；二进制不输出文本diff；文本差异可复现 |
| UR-05 | UC-05-S03 | 12.1 | `test_diff_e2e.py` / `test_uc_05_s03` | `module` | `reliability` | `exception` | 并发修改、权限及敏感输出；断言并发变更不能报告完整成功；权限错误可定位；敏感内容不泄漏 |
| UR-06 | UC-06-S01 | 9.2；10 | `test_collector_objects_e2e.py` / `test_uc_06_s01` | `module` | `functional` | `normal` | 列表和详情；断言列表与详情的device_id/point_id对应，地址和类型正确 |
| UR-06 | UC-06-S02 | 9.2；10 | `test_collector_objects_e2e.py` / `test_uc_06_s02` | `module` | `functional` | `exception` | 分页、空列表；断言空列表总数0；分页不重复漏项 |
| UR-06 | UC-06-S03 | 9.2；10 | `test_collector_objects_e2e.py` / `test_uc_06_s03` | `module` | `reliability` | `exception` | 无权限、对象消失；断言无权限退出2；对象消失NOT_FOUND且不崩溃 |
| UR-06、UR-09 | UC-07-S01 | 9.2；10 | `test_collector_task_e2e.py` / `test_uc_07_s01` | `module` | `functional` | `normal` | 启动/停止；断言start后desired_running=true；stop后false且Watchdog不重启 |
| UR-06、UR-09 | UC-07-S02 | 9.2；10 | `test_collector_task_e2e.py` / `test_uc_07_s02` | `module` | `functional` | `exception` | 幂等边界及状态变更；断言重复启停不产生额外任务；实际与期望分别显示 |
| UR-06、UR-09 | UC-07-S03 | 9.2；10 | `test_collector_task_e2e.py` / `test_uc_07_s03` | `module` | `reliability` | `exception` | 版本冲突、未收敛及恢复；断言revision冲突无副作用；未收敛状态不谎报RUNNING |
| UR-07 | UC-08-S01 | 9.2、12.3；10 | `test_cross_module_monitor_e2e.py` / `test_uc_08_s01` | `module` | `functional` | `normal` | 跨模块监视：Collector latest/watch、Gateway read/watch、五服务状态；验证正确 RPC、值与状态区分、watch 至少刷新两轮且无主动 PLC 读取 |
| UR-07 | UC-08-S02 | 9.2、12.3；10 | `test_cross_module_monitor_e2e.py` / `test_uc_08_s02` | `module` | `functional` | `exception` | 跨模块边界：Collector/Gateway 的过期、逐项缺测及慢响应；Commander/Sink/Generator 不伪造实时值，轮询不重入 |
| UR-07 | UC-08-S03 | 9.2、12.3；10 | `test_cross_module_monitor_e2e.py` / `test_uc_08_s03` | `module` | `reliability` | `exception` | 五模块断连、接口缺失、超时和中断；断言来源明确，Ctrl+C 仅停止轮询并返回 Shell |
| UR-06、UR-07、UR-09 | UC-09-S01 | 9.2；10 | `test_sink_e2e.py` / `test_uc_09_s01` | `module` | `functional` | `normal` | 查询和启停；断言查询Delivery配置与状态；启停只改变目标Delivery |
| UR-06、UR-07、UR-09 | UC-09-S02 | 9.2；10 | `test_sink_e2e.py` / `test_uc_09_s02` | `module` | `functional` | `exception` | Main/Worker、部分故障；断言 Realtime/Reliable 状态互不混淆，单侧故障不假报另一侧 |
| UR-06、UR-07、UR-09 | UC-09-S03 | 9.2；10 | `test_sink_e2e.py` / `test_uc_09_s03` | `module` | `reliability` | `exception` | 版本冲突、手动停止；断言冲突不更新配置；手动停止不被自动恢复 |
| UR-06、UR-07、UR-09 | UC-10-S01 | 9.2～9.3；10 | `test_gateway_e2e.py` / `test_uc_10_s01` | `module` | `functional` | `normal` | 分页获取变量→经授权的 CLI 身份执行 ClaimTargets 领取目标→持有效 lease_token 调用 UpdateVariables→释放租约→ReadVariables 读回；断言变量 ID 一致、存储值可见、无现场 PLC 读写或 Commander 下发 |
| UR-06、UR-07、UR-09 | UC-10-S02 | 9.2～9.3；10 | `test_gateway_e2e.py` / `test_uc_10_s02` | `module` | `functional` | `exception` | 租约占用冲突、重复申请/释放、租约期限边界、批量更新多个变量、工业协议写权限与 gRPC 更新权限独立；断言响应按请求顺序一一对应，读回仍含质量/时间戳，写操作不触发现场控制 |
| UR-06、UR-07、UR-09 | UC-10-S03 | 9.2～9.3；10 | `test_gateway_e2e.py` / `test_uc_10_s03` | `module` | `reliability` | `exception` | 租约领取失败、令牌过期、owner 不一致、RELEASE 失败、变量不存在、重复 ID、非法类型/值、未授权、容量超限、网关未就绪、超时；断言逐变量部分成功、整体错误分离、未知写入不自动重试，读回不冒充写入确认 |
| UR-06、UR-07、UR-09 | UC-11-S01 | 9.2；10.12 | `test_data_generator_e2e.py` / `test_uc_11_s01` | `module` | `functional` | `normal` | 设备场景查询及启停、ListVariables 按设备发现含 POINT_TABLE/WEATHER_INPUT 的有效变量、合法批量 UpdateVariables 返回 accepted/effective_step；实际输出由 Gateway 验证 |
| UR-06、UR-07、UR-09 | UC-11-S02 | 9.2；10.12 | `test_data_generator_e2e.py` / `test_uc_11_s02` | `module` | `functional` | `exception` | 分页稳定、气象共享场景多设备绑定、模型状态/参数不可写、非法 bool/enum 与越界、批内重复拒绝；相同 request_id 重复相同请求不二次安装，不同摘要拒绝 |
| UR-06、UR-07、UR-09 | UC-11-S03 | 9.2；10.12 | `test_data_generator_e2e.py` / `test_uc_11_s03` | `module` | `reliability` | `exception` | Generation 停止、未授权或旧版本拒绝；超时/断连展示 UNKNOWN、不自动更换 request_id；同 ID 重试返回同一生效步，不能声称实际设备已达设定 |
| UR-08 | UC-12-S01 | 9.2；10 | `test_service_diagnose_e2e.py` / `test_uc_12_s01` | `module` | `functional` | `normal` | 各服务诊断；断言五服务Diagnose返回阶段及来源证据 |
| UR-08 | UC-12-S02 | 9.2；10 | `test_service_diagnose_e2e.py` / `test_uc_12_s02` | `module` | `functional` | `exception` | 部分证据、报告；断言缺证阶段为UNKNOWN/PARTIAL，报告保留原始状态 |
| UR-08 | UC-12-S03 | 9.2；10 | `test_service_diagnose_e2e.py` / `test_uc_12_s03` | `module` | `reliability` | `exception` | 阶段错误、权限拒绝；断言单阶段失败不伪装整体成功；权限拒绝退出2 |
| UR-08 | UC-13-S01 | 9.2；10 | `test_pipeline_diagnose_e2e.py` / `test_uc_13_s01` | `module` | `functional` | `normal` | 完整可证实链路；断言Collector到Sink同一关联标识可证实后才SUCCESS |
| UR-08 | UC-13-S02 | 9.2；10 | `test_pipeline_diagnose_e2e.py` / `test_uc_13_s02` | `module` | `functional` | `exception` | 某阶段失败或缺证；断言缺少消息级关联证据不得SUCCESS；阶段失败可定位 |
| UR-08 | UC-13-S03 | 9.2；10 | `test_pipeline_diagnose_e2e.py` / `test_uc_13_s03` | `module` | `reliability` | `exception` | 跨服务断连、报告输出；断言跨服务断连为UNKNOWN/PARTIAL；导出报告标识缺失阶段 |
| UR-07、UR-09 | UC-14-S01 | 9.2、9.4；10 | `test_commander_e2e.py` / `test_uc_14_s01` | `module` | `functional` | `normal` | 合法写入及结果查询；断言合法写入返回command_id且结果可按ID查询 |
| UR-07、UR-09 | UC-14-S02 | 9.2、9.4；10 | `test_commander_e2e.py` / `test_uc_14_s02` | `module` | `functional` | `exception` | 参数边界、终态；断言类型/范围非法拒绝；终态SUCCESS/FAILURE可区分 |
| UR-07、UR-09 | UC-14-S03 | 9.2、9.4；10 | `test_commander_e2e.py` / `test_uc_14_s03` | `module` | `security` | `exception` | 未知受理、超时、不重试；断言受理超时无ID报告UNKNOWN，不得自动提交第二次 |
| UR-10 | UC-15-S01 | 12.2 | `test_network_e2e.py` / `test_uc_15_s01` | `module` | `functional` | `normal` | 三命令正常操作；断言scan返回可响应IP；industrial标注端口；tcp输出OPEN/CLOSED/TIMEOUT |
| UR-10 | UC-15-S02 | 12.2 | `test_network_e2e.py` / `test_uc_15_s02` | `module` | `functional` | `exception` | CIDR 上限、端口范围；断言网段超过4096拒绝；端口超范围拒绝；不把NO_RESPONSE等同OFFLINE |
| UR-10 | UC-15-S03 | 12.2 | `test_network_e2e.py` / `test_uc_15_s03` | `module` | `reliability` | `exception` | 拒绝、超时及中断；断言目标拒绝和超时分别返回；取消后子进程/Socket无遗留 |
| UR-07、UR-11 | UC-16-S01 | 9.2；10 | `test_observability_e2e.py` / `test_uc_16_s01` | `module` | `functional` | `normal` | 指标、事件及发布状态；断言五服务指标窗口、事件字段可查；发布状态单独可查 |
| UR-07、UR-11 | UC-16-S02 | 9.2；10 | `test_observability_e2e.py` / `test_uc_16_s02` | `module` | `functional` | `exception` | 时间窗口、分页；断言窗口分页有界，空结果合法且不伪造记录 |
| UR-07、UR-11 | UC-16-S03 | 9.2；10 | `test_observability_e2e.py` / `test_uc_16_s03` | `module` | `reliability` | `exception` | 空结果、拒绝、断连；断言未授权退出2；断连退出3；局部失败可定位 |
| UR-09 | UC-14-S03 | 9.6；10.6 | `test_commander_e2e.py` / `test_reused_request_id_requires_explicit_expiry` | `module` | `reliability` | `exception` | 带 `--request-id` 却未同时提供 `--expires-at` 与 `--expected-revision` 时退出码 2、零 SubmitCommand RPC；有原始截止时间时同 ID 同内容不重复执行 |
| UR-09 | UC-10-S02 | 9.3、9.6；10.7 | `test_gateway_e2e.py` / `test_lease_ms_range_and_token` | `module` | `security` | `exception` | 超出 1000～60000 ms 的租期 CLI 本地拒绝；有效租期先 ClaimTargets，再有令牌 UpdateVariables |

## 14.3 技术约束补充 System Test

<p class="table-caption">表 14-3 技术约束专项测试</p>

| 测试文件名 | 层级 Marker | 专题 Marker | 场景 Marker | 契约 / 验证说明 |
|---|---|---|---|---|
| `test_mtls_permissions_e2e.py` | system | security | real_service | 9.1、13：内部网络隔离、越权、身份与审计边界 |
| `test_timeout_unknown_e2e.py` | system | reliability | timeout | 6.4、9.1：RPC 超时不推断远端副作用、不盲目重发 |
| `test_config_apply_partial_e2e.py` | system | reliability | partial | 9.2：文件提交与运行生效分别返回，部分成功退出码 4 |
| `test_gateway_variable_update_real.py` | system | contract | real_service | 9.3：真实 CLI→Gateway 变量发现→ClaimTargets→UpdateVariables→Release→读回闭环（Data Generator→Gateway 链路归 Contracts/Generator 验收）；请求顺序、部分成功、写权限隔离、拒绝控制转发、未知结果不重试 |
| `test_gateway_lease_cli_e2e.py` | system | reliability | fencing | 9.3：真实 CLI 仅在独立 owner 授权存在时申请租约；无授权必须拒绝，验证租约获取拒绝、过期/错误 owner、释放失败以及断连后的未知状态；不得绕过租约更新 |
| `test_poll_load_e2e.py` | system | performance | polling | 6.3、12.3：Collector/Gateway/状态监视慢响应均不重入、请求有界、无积压 |
| `test_cross_module_monitor_e2e.py` | system | contract | real_service | UR-07、UC-08：Collector 样本、Gateway 内存变量、Commander/Sink/Generator 业务状态的真实 Unary 轮询全覆盖，不存在的值读取 RPC 明确拒绝 |
| `test_cross_module_control_e2e.py` | system | security | real_service | UR-09、UC-07/09/10/11/14：分别验证现场写入、Gateway 内部更新、Collector Task、Sink Delivery、Gateway Instance 与 Generation 启停及授权/失败/未知结果 |
| `test_runtime_cleanup_e2e.py` | system | reliability | recovery | 10.3、13：异常退出后无错误目标清理及进程误杀 |

## 14.4 真实运行时环境及验收

<p class="table-caption">表 14-4 真实运行时环境及验收</p>

| 运行时 | 必须真实的基础设施 | 允许模拟内容 | 核验 |
|---|---|---|---|
| containerd | Daemon、namespace、OCI Runtime、真实容器 | 容器内 gRPC 业务 Server | start/stop/restart/status、未就绪、权限、异常退出 |
| iSulad | Daemon、真实容器 | 容器内 gRPC 业务 Server | start/stop/restart/status、未就绪、权限、异常退出 |
| process | CLI 原生进程管理器与受控 PID/进程组 | 独立进程执行的 gRPC 业务 Server | start/stop/restart/status、未就绪、权限、异常退出 |

测试 Fixture 为容器、Unit、镜像、端口和管理 Namespace 创建独立资源；必须验证真实进程启动、停止及异常退出，模拟业务 Server 必须以独立进程提供实际 gRPC 端点；记录运行版本、进程、命令、对应 UC/场景、测试标识和结果；结束时清理专用资源并验证无遗留。基础设施不可用登记 `NOT_RUN`，不得算 PASS；不能使用 Mock Daemon 代替。

### 14.4.1 UC-02 Docker/Compose 受管业务服务覆盖

<p class="table-caption">表 14-5 UC-02 Docker/Compose 操作验收</p>

| 场景 | 操作与输入 | 业务观察及验收 |
|---|---|---|
| UC-02-S01 正常操作 | 对当前 Compose 中显式启用的业务服务执行 `deploy up --all`、`service compose up/start/stop/ps/logs`、`deploy status` | 实际受管容器、Service ID、Configuration Endpoint、网络与当前运行态一致，不隐式拉起第三方服务 |
| UC-02-S02 边界操作 | 重复启停、指定服务、空集合、非法服务名、未就绪与已停状态 | 退出码及服务实际状态可信，不对 Configuration 容器或非受管资源产生副作用 |
| UC-02-S03 故障恢复 | Docker daemon 不可达、Compose 解析错误、网络或认证失败、业务容器异常退出 | 明确拒绝或报告失败，Docker Running 不等于业务 READY，未收敛的控制或可靠数据不被伪报成功 |

部署选择仅通过唯一 `deploy/compose.yaml`；Configuration 由运维独立管理，CLI 不启动、停止或重建 Configuration。历史 containerd、iSulad、通用 process 三运行时不属于当前正式目标，不能作为必测分母。

## 14.5 执行与验收判定

下列为目标 `src/cli/t/` 迁移完成后的命令示例，不能用作已经执行的证据：

```bash
python -m pytest src/cli/t -m 'unit and functional' --collect-only -q
python -m pytest src/cli/t -m 'module and functional' -ra
python -m pytest src/cli/t -m 'module and reliability' -ra
ruff check src/cli
ruff format --check src/cli
mypy src/cli
lint-imports
```

按第 4 章全部有效 UC/场景核对节点，分别报告覆盖、执行、通过以及因现场环境不可用而 BLOCKED/NOT_RUN 的分母。涉及容器管理的验收必须使用真实 Docker/Compose，配置管理使用真实 Configuration gRPC；CLI 的自身命令不得代替被控业务真实运行结果。

# 15. 需求追溯与公共接口验收

## 15.1 需求—用例—命令—System Test 追溯

<p class="table-caption">表 15-1 完整追溯索引</p>

| 需求 | 第 4 章覆盖用例 | 命令与接口依据 | System Test 依据 |
|---|---|---|---|
| UR-01 | UC-01、UC-03 | Shell、help、service；10.1～10.2 | 表 14-2 UC-01/03 |
| UR-02 | UC-02 | service；10.3、11.2 | 表 14-2 UC-02 |
| UR-03 | UC-03 | service info/status/capabilities；9.2 | 表 14-2 UC-03 |
| UR-04 | UC-04 | config get/list/update、显式 ReloadConfig；9.2 | 表 14-2 UC-04 |
| UR-05 | UC-05 | config diff；12.1 | 表 14-2 UC-05 |
| UR-06 | UC-06、UC-07、UC-09、UC-10、UC-11 | 当前全部受管业务服务对象管理；9.2 | 表 14-2 对应 UC |
| UR-07 | UC-08、UC-09、UC-10、UC-11、UC-14、UC-16 | collector latest/watch、gateway read/watch、各服务 status/watch；9.2、12.3 | 表 14-2 相应 UC 及表 14-3 多模块监视专项 |
| UR-08 | UC-12、UC-13 | diagnose；9.2、10.8 | 表 14-2 UC-12/13 |
| UR-09 | UC-07、UC-09、UC-10、UC-11、UC-14 | commander write/result、gateway update、data-generator variables update、各模块 start/stop；9.2～9.4、10.12 | 表 14-2 相应 UC 及表 14-3 跨模块控制专项 |
| UR-10 | UC-15 | net scan/industrial/tcp；12.2 | 表 14-2 UC-15 |
| UR-11 | UC-16 | metrics/events/publishing；9.2 | 表 14-2 UC-16 |

## 15.2 公共接口与能力验收

<p class="table-caption">表 15-2 公共能力与接口一致性检查</p>

| 检查项 | 通过条件 |
|---|---|
| 全部现行 Proto Descriptor 动态枚举的 Unary RPC（包括 Configuration 和 Storage） | 全部在 Contracts 中明确归属；CLI 对所需能力具有对应命令或说明不适用 |
| Gateway `UpdateVariables` | 请求携带有效 `lease_token`，遵守 `ClaimTargets` ACQUIRE/RENEW/RELEASE |
| 本地 TCP/ICMP/端口探测 | 复用 Core 公共探测原语，不重复实现网络 I/O |
| 配置比较 | 清楚区分文件树字节 Diff 与 Core 共享配置语义 Diff，不混淆状态 |
| Core/Contracts 接口变更 | 全调用方、测试、配置、注释同步检查；静态检查及系统测试有真实证据 |

## 附录 B：Configuration 当前配置与业务生效边界

CLI 通过受控内网访问 Configuration 的当前 SQLite 配置 RPC，管理操作使用独立管理员 Bearer Token。Configuration 不提供 Candidate、Deployment 发布、配置 NATS 广播和自动 Reload。Configuration 只提交当前配置修订；业务服务通过显式 `ServiceConfigControl.ReloadConfig` 安全切换内存中的生效配置。Configuration 自身独立部署，不由 CLI 停止或重建。

