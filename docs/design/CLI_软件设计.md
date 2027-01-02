<h1 class="title">CLI 软件设计</h1>

<p class="subtitle">20270102 · CLI 软件设计</p>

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

- 1. 软件需求
  - 1.1 原始需求
    - 1.1.1 UR-01 命令交互与执行
      - 1.1.1.1 基本信息与触发方式
        - 1.1.1.1.1 命令输出示例
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 部署与服务生命周期管理
      - 1.1.2.1 基本信息与触发方式
        - 1.1.2.1.1 命令输出示例
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 配置数据库维护与生效管理
      - 1.1.3.1 基本信息与触发方式
        - 1.1.3.1.1 命令输出示例
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 统一 gRPC 接口发现与代理调用
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 UR-05 本地网络诊断
      - 1.1.5.1 基本信息与触发方式
      - 1.1.5.2 业务流程
      - 1.1.5.3 业务规则
      - 1.1.5.4 关键约束
      - 1.1.5.5 可配置参数
      - 1.1.5.6 异常及处理
  - 1.2 功能需求
  - 1.3 性能需求
  - 1.4 可靠性需求
  - 1.5 安全需求
  - 1.6 横切能力需求
  - 1.7 总—分一致性检查
  - 1.8 部署资格与人工控制
- 2. 用例视图
  - 2.1 系统上下文图
  - 2.2 业务场景与完整用例
    - 2.2.1 UC-01 进入 CLI 并执行命令
    - 2.2.2 UC-02 管理业务容器与服务配置
      - 2.2.2.1 UC-02 启动场景的验收条件
    - 2.2.3 UC-03 查询真实 RPC 方法及参数
    - 2.2.4 UC-04 代理调用专属 RPC
    - 2.2.5 UC-05 调用公共 Common RPC
    - 2.2.6 UC-06 本地网络探测
    - 2.2.7 UC-07 Watch 持续推送
  - 2.3 关键业务交互
  - 2.4 用例覆盖检查
    - 2.4.1 场景级测试覆盖与双向验收
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
    - 3.1.1 Level 0 系统上下文
    - 3.1.2 组件及 Level 1 DFD
  - 3.2 领域数据模型
  - 3.3 状态机
  - 3.4 错误类设计
  - 3.5 组件协作
  - 3.6 控制通路边界
- 4. 进程视图
  - 4.1 模块生命周期状态机
  - 4.2 模块启动与关闭流程
    - 4.2.1 冷启动流程
    - 4.2.2 退出流程
  - 4.3 运行时执行单元与任务映射
  - 4.4 并发、同步与调度
  - 4.5 资源管理与故障恢复
- 5. 开发视图
  - 5.1 工程目录结构
  - 5.2 分层职责及对应测试
  - 5.3 静态依赖方向与端口实现
  - 5.4 运行时组件与源码责任映射
  - 5.5 裁剪与一致性要求
- 6. 物理视图（部署视图）
  - 6.1 部署拓扑及网络依赖
  - 6.2 配置、资源和故障域
- 7. 对外接口与通信契约
  - 7.1 接口分类与责任
  - 7.3 公共接口实现和错误映射
  - 7.4 控制时序查询
  - 7.5 运行记录管理
  - 7.6 命令执行与结果解释
- 8. 专题技术设计
  - 8.1 命令模型与交互方式
    - 8.1.1 Compose 差量启动执行策略
  - 8.2 客户端 RPC 适配与方法发现
  - 8.3 客户端连接、认证与错误语义
  - 8.4 整库恢复、显式 Reload 与部署操作
  - 8.5 专属 RPC 代理的业务边界
  - 8.6 统一结果呈现与数据保真
  - 8.7 Watch 与流式代理
  - 8.8 远程诊断与本地网络探测
  - 8.9 统一结果、错误与安全输出
  - 8.10 运行状态与故障恢复
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01（UC-01） 进入 CLI 并执行命令
    - 10.2.2 TC-02（UC-02） 管理业务容器与服务配置
    - 10.2.3 TC-03（UC-03） 查询真实 RPC 方法及参数
    - 10.2.4 TC-04（UC-04） 代理调用模块专属 RPC
    - 10.2.5 TC-05（UC-05） 通过同一机制调用 Common RPC
    - 10.2.6 TC-06（UC-06） 受限本地网络探测
    - 10.2.7 TC-07（UC-07） 持续接收 Watch 流并退出
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求

# 1. 软件需求

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

按任务展示关联分发及启停状态。报告采集队列淘汰、未确认与已确认数量，恢复操作不得绕过代次及审批检查。

导入及恢复执行与 Web 相同的结构和绑定校验，冲突来源及非整数周期均拒绝。

CLI 是 wind-hub 的统一管理客户端。它负责接受操作指令、调用受管 Service 的公开能力、管理约定的业务容器及输出真实结果；

不提供入站 gRPC Service，不直接访问业务模块内部数据库或工业协议驱动，也不替代服务端进行权限和业务裁决。本章规定用户可观察的命令、输入输出及约束；统一 RPC 调用机制见第 8.2～8.3 节。

## 1.1 原始需求

<p class="table-caption">表 1-1 CLI 原始需求总表</p>

| 编号 | 原始需求 | 用户目标 | 主要执行边界 |
|---|---|---|---|
| UR-01 | 命令交互与执行 | 使用交互 Shell、单命令及脚本以一致语义操作 CLI | CLI 本地 |
| UR-02 | 部署与服务生命周期管理 | 部署、启停和查看受管业务容器及服务运行情况 | Docker/Compose；Service 只报告自身状态 |
| UR-03 | 配置数据库维护与生效管理 | 查询、导出或恢复完整运行数据库，并显式触发 Service 配置加载 | Configuration；各 Service |
| UR-04 | 统一 gRPC 接口发现与代理调用 | 发现公共/专属 RPC 的功能、请求和可选参数，统一调用及订阅 | 目标业务 Service 正式契约 |
| UR-05 | 本地网络诊断 | 有界探测网络/工业端口可达性 | CLI 本地 Core 探测 |

### 1.1.1 UR-01 命令交互与执行

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-2 UR-01 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | 运维人员、开发调试人员、自动化脚本 |
| Trigger | 启动无子命令进入交互 Shell；指定子命令单次执行；输入 help 或 --help |
| Input | 命令路径、参数、目标标识及输出选项 |
| Response | 终端输出或机器可解析结果、确定的退出码、明确的失败原因 |
| Destination | CLI 本地命令处理器；业务操作按需转发对应目标 |
| Output | 标准化的命令执行结果；允许的远程请求或本地操作 |

<p class="table-caption">表 1-3 UR-01 命令集及用法</p>

| 命令 | 功能 | 一次性调用用法 | 交互式行为 |
|---|---|---|---|
| `windhub` | 启动交互式 Shell | `windhub` | 进入命令提示符，直到 `exit` 或 EOF |
| `help [command]` | 查看全局或指定命令帮助 | `windhub --help`、`windhub <command> --help` | Shell 内使用 `help` 或 `<command> --help`，无需远程服务 |
| `exit` | 退出交互会话 | 不适用；一次性进程执行完即退出 | `exit` 或 EOF 退出并释放资源 |
| `--output` | 选择统一结果表示 | `windhub <command> ... --output json` | 同样使用输出选项，默认 table |

**用法约定：** 表中的 `windhub` 表示单次命令入口；Shell 中省略该前缀。尖括号为必填位置参数，方括号为可选或可重复项；各业务命令的实际 RPC 能力以正式契约为准。涉及具体字段的扩展参数在命令 `--help` 中列出，未发布的接口不得宣称可执行。

##### 1.1.1.1.1 命令输出示例

以下为**规范性预期输出示例**，使用虚构设备 ID、状态、时间和数值，示例不作为执行证据。命令名称和参数以本 UR 命令表为规范来源；输出字段和业务状态应以最终正式契约校验。一次性调用的 `$ ` 表示终端提示符，交互式示例以 `windhub>` 表示 Shell 提示符；命令返回的机器退出码按第 8.9 节统一语义处理。

**示例 1-1：`windhub`（Shell 进入交互模式）**

```text
$ windhub
windhub> help
Available groups: deploy  config  service  interfaces  call  net
windhub>
```

**示例 1-2：`windhub --help`（一次性帮助输出）**

```text
$ windhub --help
Usage: windhub [OPTIONS] COMMAND [ARGS]...
Commands: deploy, config, service, interfaces, call, net
Use '<command> --help' for details.
```

**示例 1-3：`windhub deploy --help`（子命令帮助）**

```text
$ windhub deploy --help
Usage: windhub deploy [up|down|status|restart|logs] [OPTIONS]
Options: --help  Show this message and exit.
```

**示例 1-4：`exit`（交互退出）**

```text
windhub> exit
CLI session closed.
```

**示例 1-5：`windhub deploy status --output json`（统一 JSON 输出）**

```text
$ windhub deploy status --output json
{
  "command": "deploy status",
  "status": "SUCCESS",
  "code": "OK",
  "data": {"containers": [{"name": "collector", "state": "running"}]},
  "warnings": []
}
```

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["接收命令"] --> B["解析路径及参数"]
    B --> C{"有效且已授权?"}
    C -- 否 --> E["输出用法或拒绝原因"]
    C -- 是 --> D["本地动作或目标 Service 调用"]
    D --> F["映射结果、错误及退出码"]
    E --> F
```

<p class="figure-caption">图 1-1 命令执行流程</p>

#### 1.1.1.3 业务规则

<p class="table-caption">表 1-4 业务规则——规则与要求</p>

| 规则 | 要求 |
|---|---|
| BR-01 | 命令空间、参数、帮助信息及输出规则由一套定义驱动，不按运行模式建立两套解释 |
| BR-02 | 参数错误、鉴权拒绝、服务不可用、远端失败、部分成功、结果未知分别表达 |
| BR-03 | CLI 只能声明自身调用结果；远端受理、执行完成和现场反馈必须区分 |

#### 1.1.1.4 关键约束

<p class="table-caption">表 1-5 UR-01 关键约束</p>

| 编号 | 适用条件 | 约束及判定 | 验证方法 |
|---|---|---|---|
| K-01 | 本 UR 适用操作 | 命令参数不是持久业务配置 | 在关联 UC 场景验证该限制 |
| K-02 | 本 UR 适用操作 | 本地帮助及必要的部署诊断不依赖 Configuration 在线 | 在关联 UC 场景验证该限制 |
| K-03 | 本 UR 适用操作 | 交互确认不是服务端授权 | 在关联 UC 场景验证该限制 |
| K-04 | 本 UR 适用操作 | 所有远程调用设置有限 deadline，写操作的未知结果不得自动重复提交 | 在关联 UC 场景验证该限制 |

#### 1.1.1.5 可配置参数

<p class="table-caption">表 1-6 UR-01 可配置参数</p>

| 参数 | 数学符号 | 代码字段 | 粒度 | 类型/单位 | 合法范围及默认值 | 生效时机 |
|---|---|---|---|---|---|---|
| `default_output` | — | `default_output` | CLI | enum/— | table、json；默认 table | CLI 下次启动 |
| `rpc_timeout` | — | `rpc_timeout` | CLI | duration/s | 正数；默认值和上限由第 9 章定义 | 下一次 RPC |

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-7 UR-01 异常及处理</p>

| 异常 ID | 类型 | 异常场景与判定条件 | 处理动作 | 业务输出影响 | 恢复条件 | 对应 UC 场景 |
|---|---|---|---|---|---|---|
| CLI-UR01-E01 | 执行与数据 | 未知命令、参数不合法 | 提示用法，非零退出；无远端副作用 | 不得伪报成功；保留真实错误 | 提交合法命令 | UC-01-S02/S03 |
| CLI-UR01-E02 | 安全 | 无授权或凭据不满足 | 本地拒绝或保留服务端拒绝，禁止降级 | 不得伪报成功；保留真实错误 | 获得合法授权 | UC-01-S02/S03 |
| CLI-UR01-E03 | 通信与依赖 | RPC 断连、超时且副作用不明 | 返回 UNKNOWN，不盲目重试 | 不得伪报成功；保留真实错误 | 权威状态查询确认 | UC-01-S02/S03 |

### 1.1.2 UR-02 部署与服务生命周期管理

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-8 UR-02 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | 运维人员、部署脚本 |
| Trigger | 部署验证、启动、停止、重启、状态或日志命令 |
| Input | 受管 Service ID、Compose 选择、操作类型、明确的确认选项 |
| Response | Docker/Compose 的操作结果与 Service 自身健康状态 |
| Destination | 当前业务 Compose Project；必要时查询 Configuration 和 Service |
| Output | 受管业务容器状态变更及操作报告 |

<p class="table-caption">表 1-9 UR-02 命令集及用法</p>

| 命令 | 功能 | 一次性调用用法 | 交互式行为 |
|---|---|---|---|
| `deploy up` | 差量启动受管业务容器 | `windhub deploy up --all` 或 `windhub deploy up <service...>` | 无目标时显示 Compose 可选服务及状态，确认后仅启动未运行项 |
| `deploy status` | 列出 Compose 容器实际状态 | `windhub deploy status` | 直接显示容器列表，不自动启动 |
| `deploy down` | 停止受管业务容器集合 | `windhub deploy down --yes` | 显示受影响范围并要求确认；不操作独立 Configuration |
| `deploy restart` | 显式重启指定受管业务服务 | `windhub deploy restart <service> --yes` | 选择或指定服务后确认；不由 `deploy up` 隐式重启 |
| `deploy logs` | 查看目标容器日志 | `windhub deploy logs <service>` | 按目标显示日志，不变更服务状态 |
| `service <service_id> status` | 使用 Common.GetServiceStatus 查询实际服务健康 | `windhub service <service_id> status` | 与容器状态分开，业务返回内容由 Service 决定 |

**用法约定：** 表中的 `windhub` 表示单次命令入口；Shell 中省略该前缀。尖括号为必填位置参数，方括号为可选或可重复项；各业务命令的实际 RPC 能力以正式契约为准。涉及具体字段的扩展参数在命令 `--help` 中列出，未发布的接口不得宣称可执行。

##### 1.1.2.1.1 命令输出示例

提示符、输出示例及退出码约定见 UR-01。

**示例 2-1：`windhub deploy up --all`（一次性差量启动）**

```text
$ windhub deploy up --all
SERVICE     BEFORE     ACTION             AFTER       READY
collector   running    ALREADY_RUNNING    running     READY
commander   exited     STARTED            running     NOT_READY
sink        absent     STARTED            running     READY
Summary: selected=3 started=2 skipped=1 failed=0 unknown=0
Exit code: 0
```

**示例 2-2：`deploy up`（Shell 交互选择与确认）**

```text
windhub> deploy up
SERVICE     STATE      SELECT
collector   running    [locked: already running]
commander   exited     [x]
sink        absent     [x]
Confirm start of 2 services? [y/N]: y
collector: ALREADY_RUNNING
commander: STARTED, READY=NOT_READY
sink: STARTED, READY=READY
```

**示例 2-3：`deploy up`（Shell 只选择指定服务）**

用户进入选择界面后取消 `sink` 的默认勾选，只启动 `commander`；`sink` 不得被启动，`collector` 既未选中也不能被重复启动。

```text
windhub> deploy up
SERVICE     STATE      SELECT
collector   running    [locked: already running]
commander   exited     [x]
sink        absent     [x]
Select [space=toggle, enter=confirm]: sink
SERVICE     STATE      SELECT
collector   running    [locked: already running]
commander   exited     [x]
sink        absent     [ ]
Confirm start of 1 service? [y/N]: y
SERVICE     BEFORE    ACTION    AFTER     READY
commander   exited    STARTED   running   NOT_READY
Not selected: sink (unchanged: absent)
Result: SUCCESS; selected=1 started=1
windhub>
```

**示例 2-4：`windhub deploy up commander`（一次性启动指定服务）**

```text
$ windhub deploy up commander
SERVICE     BEFORE    ACTION    AFTER     READY
commander   exited    STARTED   running   NOT_READY
Summary: selected=1 started=1 skipped=0 failed=0 unknown=0
Other services: NOT_SELECTED (unchanged)
Exit code: 0
```

**示例 2-5：`windhub deploy up collector commander`（一次性指定多个服务，自动跳过已运行项）**

```text
$ windhub deploy up collector commander
SERVICE     BEFORE    ACTION             AFTER     READY
collector   running   ALREADY_RUNNING    running   READY
commander   exited    STARTED            running   NOT_READY
Summary: selected=2 started=1 skipped=1 failed=0 unknown=0
Other services: NOT_SELECTED (unchanged)
Exit code: 0
```

**示例 2-6：`windhub deploy status`（只读部署状态）**

```text
$ windhub deploy status
SERVICE     CONTAINER   SERVICE_READY
collector   running     READY
commander   running     NOT_READY
sink        exited      UNAVAILABLE
```

**示例 2-7：`windhub deploy down --yes`（明确停止）**

```text
$ windhub deploy down --yes
SERVICE     ACTION     AFTER
collector   STOPPED    exited
commander   STOPPED    exited
Configuration: NOT_MANAGED (unchanged)
Summary: stopped=2 failed=0
```

**示例 2-8：`windhub deploy restart commander --yes`（显式重启）**

```text
$ windhub deploy restart commander --yes
Service: commander
Action: RESTARTED
Container: running
Service readiness: NOT_READY (not yet confirmed)
Exit code: 0
```

**示例 2-9：`windhub deploy logs collector`（日志读取）**

```text
$ windhub deploy logs collector
2026-12-06T00:00:01Z [INFO] Collector initialized
2026-12-06T00:00:02Z [INFO] Task acquisition started
Source: collector container logs
```

**示例 2-10：容器状态与业务健康分离**

`windhub deploy status` 查询容器运行状态；`windhub service <service_id> status` 调用 Common.GetServiceStatus。业务字段内容由对应模块决定，CLI 不自行定义。

**示例 2-11：`windhub deploy up`（一次性无目标拒绝）**

```text
$ windhub deploy up
Error: specify one or more services or --all in one-shot mode
Exit code: 2
```

#### 1.1.2.2 业务流程

<p class="table-caption">表 1-10 UR-02 两种调用模式的启动场景</p>

| 场景 | 操作与输入 | 业务流程及输出 |
|---|---|---|
| 交互式启动 | 进入 Shell，输入 `deploy up` | 从 Compose 读取受管服务清单，查询状态并展示；已运行服务不可重复选择，其余默认选中；用户修改选择并确认后，只启动选中的未运行服务；返回选中服务的完整结果 |
| 一次性启动 | 执行 `windhub deploy up --all` 或 `windhub deploy up collector sink` | 按显式范围读取 Compose 服务和运行状态；不展示菜单、不等待输入；过滤运行中的服务，启动剩余目标；结果及退出码可供脚本判断 |
| 指定服务启动 | Shell 取消未选目标勾选，或一次性执行 `windhub deploy up commander` / `windhub deploy up collector commander` | 仅对选中的目标进行状态过滤与启动；未选服务不受本次操作影响；被选中的已运行服务返回 `ALREADY_RUNNING` |
| 无需启动 | 所选服务全部处于 running | 不调用 Compose 启动；每个目标返回 `ALREADY_RUNNING`，退出码 0；业务 READY 状态另外查询并展示 |
| 部分失败与未知状态 | 选中服务中有运行中、停止、未创建、查询失败者 | 只对已确认未运行且依赖满足的目标执行差量启动；结果覆盖所有选中目标，分别返回 `ALREADY_RUNNING`、`STARTED`、`FAILED`、`UNKNOWN`；部分失败不得报告整体成功 |
| 输入不完整或取消 | 一次性 `deploy up` 无目标；交互式取消或选中空集 | 前者返回参数错误且不启动；后者返回 Shell 且不发生启动动作 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["deploy up"] --> B{"模式"}
    B -->|"Shell 无目标"| C["列出 Compose 服务及状态"]
    B -->|"显式目标或 --all"| D["按参数选择目标"]
    B -->|"一次性无目标"| X["拒绝：缺少服务选择"]
    C --> E["用户勾选并确认"]
    E --> F["统一差量启动"]
    D --> F
    F --> G["分类运行 / 未运行 / 未知"]
    G --> H["跳过已运行"]
    G --> I["启动符合条件的未运行目标"]
    G --> J["未知状态不盲目启动"]
    H --> K["汇总全部选中目标"]
    I --> K
    J --> K
    K --> L["重新获取实际状态，独立展示 READY"]
```

<p class="figure-caption">图 1-2 UR-02 两种调用模式与差量启动流程</p>

#### 1.1.2.3 业务规则

<p class="table-caption">表 1-11 业务规则——规则与要求</p>

| 规则 | 要求 |
|---|---|
| BR-01 | 唯一 `deploy/compose.yaml` 是服务发现与依赖声明的权威；`--all` 只选择属于受管业务范围的服务，排除独立 Configuration、CLI 与基础设施 |
| BR-02 | 交互式无目标时显示服务候选、当前状态并要求选择确认；一次性调用必须显式提供服务列表或 `--all`，且禁止等待交互输入 |
| BR-03 | 两种入口共用同一差量执行内核；已运行服务跳过但必须在结果中标记 `ALREADY_RUNNING`；未运行服务才列入启动集合 |
| BR-04 | 启动不得隐式重建或重启已运行容器，亦不得擅自增加非受管依赖；依赖不满足时返回阻断原因 |
| BR-05 | 输出包括选中目标的启动前状态、执行结果和执行后真实状态；容器 Running、服务 READY 与任务 enabled 分别判定 |
| BR-06 | `up` 不等于显式 `restart`；全已运行时不调用启动，退出码 0；失败或无法确认者不能伪报成功 |
| BR-07 | 同一业务 Project 的并发操作可能使启动前状态失效，必须复核实际结果，不能仅凭前置快照裁决 |

#### 1.1.2.4 关键约束

<p class="table-caption">表 1-12 UR-02 关键约束</p>

| 编号 | 适用条件 | 约束及判定 | 验证方法 |
|---|---|---|---|
| K-01 | 本 UR 适用操作 | 禁止隐式启动外部中间件、删除外部网络或卷 | 在关联 UC 场景验证该限制 |
| K-02 | 本 UR 适用操作 | 对破坏性操作要求显式确认 | 在关联 UC 场景验证该限制 |
| K-03 | 本 UR 适用操作 | 服务名与 `SERVICE_ID` 必须校验一致 | 在关联 UC 场景验证该限制 |

#### 1.1.2.5 可配置参数

<p class="table-caption">表 1-13 UR-02 可配置参数</p>

| 参数 | 数学符号 | 代码字段 | 粒度 | 类型/单位 | 合法范围及默认值 | 生效时机 |
|---|---|---|---|---|---|---|
| `compose_file` | — | `compose_file` | 业务部署 | path/— | deploy/compose.yaml | 下一次部署操作 |
| `compose_project` | — | `compose_project` | 业务部署 | string/— | 非空且不得指向 Configuration Project | 下一次部署操作 |
| `deployment_timeout` | — | `deployment_timeout` | CLI | duration/s | 正数；默认值由第 9 章定义 | 下一次部署操作 |

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-14 UR-02 异常及处理</p>

| 异常 ID | 类型 | 异常场景与判定条件 | 处理动作 | 业务输出影响 | 恢复条件 | 对应 UC 场景 |
|---|---|---|---|---|---|---|
| CLI-UR02-E01 | 执行与数据 | 未知服务、Compose 无效、运行配置缺失 | 阻止部署并指出目标 | 不得伪报成功；保留真实错误 | 修正配置 | UC-02-S05 |
| CLI-UR02-E02 | 执行与数据 | Docker 不可用、容器异常退出 | 如实显示失败及实际状态 | 不得伪报成功；保留真实错误 | 管理器恢复、状态可查询 | UC-02-S05 |
| CLI-UR02-E03 | 执行 | 部分服务成功或状态未知 | 分别展示 FAILED/UNKNOWN 及实际状态，不自动清理无关资源 | 不得伪报整体成功 | 核实状态后显式处理失败目标 | UC-02-S05 |
| CLI-UR02-E04 | 输入 | 一次性无服务/--all 或交互式取消选择 | 一次性拒绝；交互式返回 Shell | 不产生启动动作 | 提供目标或重新选择 | UC-02-S02 |

### 1.1.3 UR-03 配置数据库维护与生效管理

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-15 UR-03 基本信息</p>

| 字段 | 内容 |
|---|---|
| Requester | 具有配置维护权限的运维人员 |
| Trigger | 查询运行库、导出或上传完整 SQLite 文件、显式 Reload 或检查服务配置生效状态 |
| Input | 完整 SQLite 文件、导出路径、校验信息、恢复确认和业务 Service 选择范围 |
| Response | Configuration 运行库状态、整库导出/恢复结果和各业务 Service 独立生效状态 |
| Destination | Configuration gRPC；需要生效时的受管 Service |
| Output | SQLite 数据库文件导出或安全恢复、按显式选择请求 Service Reload |

<p class="table-caption">表 1-16 UR-03 命令集及用法</p>

| 命令 | 功能 | 一次性调用用法 | 交互式行为 |
|---|---|---|---|
| `config info` | 读取唯一 Schema 版本、运行状态及全局配置 Hash | `windhub config info` | 直接显示，不执行完整库扫描或独立 check |
| `config export` | 导出一致性 SQLite 数据库文件 | `windhub config export <file>` | 提示或选择输出路径；显示大小、摘要及结果 |
| `config restore` | 上传并替换运行 SQLite 数据库 | `windhub config restore <file> --yes` | 选择本地 DB 文件、显示风险和目标并确认 |
| `config reload --all` | 针对多个服务批量显式 Reload 的便捷管理编排；单个服务使用公共命令 | `windhub config reload --all`（单个：`windhub service <service_id> reload`） | 无目标时选择业务服务并确认；每服务分别显示生效结果 |
| `config status` | 比较 Configuration 全局 Hash 与各 Service 最后成功加载的全局 Hash | `windhub config status [<service...>]` | 无目标时显示受管服务及其配置状态 |

**用法约定：** 表中的 `windhub` 表示单次命令入口；Shell 中省略该前缀。尖括号为必填位置参数，方括号为可选或可重复项；各业务命令的实际 RPC 能力以正式契约为准。涉及具体字段的扩展参数在命令 `--help` 中列出，未发布的接口不得宣称可执行。

##### 1.1.3.1.1 命令输出示例

提示符、输出示例及退出码约定见 UR-01。

**示例 3-1：`windhub config info`（Schema 版本与权威全局 Hash）**

```text
$ windhub config info
Configuration: READY
Schema version (meta_db_version.version): 2.0.0
Global config_hash (all business Views): aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
Source: Configuration GetDatabaseInfo
Note: Hash identifies View data; Schema version is independent.
```

**示例 3-2：`windhub config export ./config-backup.sqlite3`（整库备份）**

```text
$ windhub config export ./config-backup.sqlite3
Result: EXPORTED
Output: ./config-backup.sqlite3
Size: 524288 bytes (example)
SHA-256: <computed-digest>
Database state: unchanged
```

**示例 3-3：`windhub config restore ./config-new.sqlite3 --yes`（整库导入成功）**

```text
$ windhub config restore ./config-new.sqlite3 --yes
Input: ./config-new.sqlite3
Validation: schema=PASS integrity=PASS foreign_keys=PASS
Restore: SUCCESS
Runtime database: replaced and reopened
Business services reloaded: NO
Next action: service <service_id> reload (explicit), or config reload --all
```

**示例 3-4：`windhub config restore ./invalid.sqlite3 --yes`（整库导入失败）**

```text
$ windhub config restore ./invalid.sqlite3 --yes
Validation: FAILED (foreign_key_check)
Restore: REJECTED
Runtime database: original preserved
Exit code: 2
```

**示例 3-5：`windhub config reload --all`（显式 Reload 部分失败）**

```text
$ windhub config reload --all
GLOBAL CONFIG HASH: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
SERVICE      RELOAD        EFFECTIVE_HASH
collector    APPLIED       aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
commander    FAILED        bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
sink         APPLIED       aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
Summary: applied=2 failed=1
Exit code: 4
```

**示例 3-6：`windhub config status`（全局 Hash 一致性）**

```text
$ windhub config status
AUTHORITATIVE_HASH: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
SERVICE      EFFECTIVE_HASH                                                  STATUS
collector    aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa SYNCED
commander    bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb OUTDATED
sink         aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa SYNCED
Note: UNKNOWN when the authoritative or effective hash cannot be read.
```

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择 config 命令"] --> B{"操作"}
    B -->|"info"| C["Configuration<br/>查询运行 DB<br/>元信息"]
    B -->|"export"| D["经正式<br/>ExportDatabase<br/>导出一致性 DB<br/>文件"]
    B -->|"restore"| E["选择完整 SQLite<br/>文件及确认"]
    E --> F["Configuration<br/>隔离校验版本、<br/>完整性和外键"]
    F --> G{"校验通过?"}
    G -->|否| H["保留旧运行库并报<br/>告失败"]
    G -->|是| I["安全替换运行库并<br/>反馈"]
    B -->|"reload"| J["选择业务服务并显<br/>式调用 Reload"]
    B -->|"status"| K["读取各 Service<br/>生效状态"]
    I --> L["仅报告库已替换，<br/>不声称业务生效"]
    J --> M["分别报告每服务实<br/>际生效结果"]
```

<p class="figure-caption">图 1-3 UR-03 业务流程</p>

#### 1.1.3.3 业务规则

<p class="table-caption">表 1-17 业务规则——规则与要求</p>

| 规则 | 要求 |
|---|---|
| BR-01 | CLI 配置维护以整库为单位，正式运维命令不提供单条资源的 `get/list/update` 或源表 CRUD；Configuration Service 的资源级 RPC 不因 CLI 裁剪而删除 |
| BR-02 | `restore` 将完整 SQLite 文件发送到 Configuration，服务端隔离校验 Schema 版本、文件大小与 SHA-256、`integrity_check`、`foreign_key_check` 和必需资源，通过后才安全替换运行库；失败保留旧库 |
| BR-03 | Configuration 启动及恢复时必须完成必要检查，CLI 不增设独立 `config check`；`info` 读取数据库状态，但不声称本次执行全库检查 |
| BR-04 | `restore` 不自动通知业务服务，也不自动 Reload；Configuration 对全部正式业务 View 的确定性快照计算唯一全局 `config_hash`，不能按 Service 各算一个 Hash；数据库 Schema 版本只用于结构兼容性 |
| BR-05 | `reload` 只作用于显式选定的业务 Service；交互式无目标时提供选择/确认，一次性必须显式指定目标或 `--all`；各 Service 只在安全加载成功后更新自身记录的全局 Hash |
| BR-06 | `config status` 比较权威全局 Hash 和 Service `GetConfig` 返回的最后生效 Hash：相等 SYNCED，不等 OUTDATED，无法取得 UNKNOWN；不使用配置 `revision` 判定。不因其他模块 View 更新而隐式 Reload。完整数据库导出使用 SQLite Backup API |

#### 1.1.3.4 关键约束

<p class="table-caption">表 1-18 UR-03 关键约束</p>

| 编号 | 适用条件 | 约束及判定 | 验证方法 |
|---|---|---|---|
| K-01 | 文件恢复 | 仅操作 Configuration 的运行数据库，不覆盖 `deploy/windhub_configuration.sqlite3` 标准 Seed | 运行库和仓库文件独立校验 |
| K-02 | 文件恢复 | 需具备管理权限；一次性 `--yes`，交互式明确确认；无确认不得替换 | 权限、文件损坏、取消场景 |
| K-03 | 导入及导出 | 传输和文件处理须有大小、摘要、超时边界；失败保持当前数据库可用 | 文件截断、Schema、FK、I/O 故障注入 |
| K-04 | 配置生效 | 数据库替换不隐含服务 Reload；仅受管业务 Service 可作为 Reload 目标 | 逐 Service 对比实际生效版本 |

#### 1.1.3.5 可配置参数

<p class="table-caption">表 1-19 UR-03 可配置参数</p>

| 参数 | 数学符号 | 代码字段 | 粒度 | 类型/单位 | 合法范围及默认值 | 生效时机 |
|---|---|---|---|---|---|---|
| `config_endpoint` | — | `configuration_endpoint` | CLI | endpoint/— | 固定 hostname `configuration`，默认 `configuration:50051`；禁止硬编码 IP，端口调整由部署双方同步 | CLI 重新连接 |
| `config_timeout` | — | `rpc_timeout` | CLI | duration/s | 复用通用 RPC 时限；正数 | 下一次 RPC |

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-20 UR-03 异常及处理</p>

| 异常 ID | 类型 | 异常场景与判定条件 | 处理动作 | 业务输出影响 | 恢复条件 | 对应 UC 场景 |
|---|---|---|---|---|---|---|
| CLI-UR03-E01 | 配置与契约 | 上传文件格式、Schema、大小、SHA-256、完整性或外键不合法 | 拒绝导入并保留旧运行数据库 | 无局部替换或自动 Reload | 提交合法完整文件 | UC-02-S03 |
| CLI-UR03-E02 | 通信与依赖 | `configuration` 无法解析或连接中断、服务 IP 变化，或运行库已恢复但目标 Service Reload 失败 | 在有界 deadline 内按 hostname 重新解析与连接；只对只读查询安全重试，Restore 结果未知先查权威状态而不重复提交 | 分别报告 DNS/网络、数据库恢复和各服务实际生效；不得回退硬编码 IP | DNS/网络恢复后从 hostname 重连，核对 Hash，必要时显式 Reload | UC-02-S04/S05/S06 |
| CLI-UR03-E03 | 执行与安全 | 未授权、未确认、文件替换或重新打开失败 | 拒绝或回滚；返回可核查故障结果 | 原库继续有效或明确 `NOT_READY`；不伪报成功 | 合法授权且运行库可安全恢复 | UC-02-S03/S05 |

### 1.1.4 UR-04 统一 gRPC 接口发现与代理调用

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-21 基本信息与触发方式——字段与内容</p>

| 字段 | 内容 |
|---|---|
| Requester | 运维人员、调试人员和脚本 |
| Trigger | 查询公开接口、查看功能及参数、调用公共/专属 RPC 或持续订阅 |
| Input | `service_id`、RPC 方法、强类型请求参数及通用调用选项 |
| Response | 实际接口/参数描述，或目标 gRPC 响应及真实错误 |
| Destination | 按 `service_id` 发现的业务 Service Endpoint |
| Output | table/JSON 结构化呈现，保持业务字段和错误 |
| 边界 | CLI 仅发现、编码、转发、解码和展示，不负责模块业务规则 |

<p class="table-caption">表 1-22 统一命令集</p>

| 命令 | 功能 | 格式 |
|---|---|---|
| `service`（可选快捷别名） | 调用九项公共 RPC；内部转交同一 `call` 执行器 | `windhub service <service_id> <info\|status\|capabilities\|metrics\|events\|diagnose\|config\|reload\|watch> [--request '<protobuf-json>']` |
| `interfaces` | 查询真实方法、功能、请求/响应类型和字段及可选参数 | `windhub interfaces <service_id> [method]` |
| `call` | 统一代理调用 Common 与专属 RPC，不区分模块 | `windhub call <service_id> <method> [--request '<protobuf-json>']` |
| `--request-file` | 输入复杂的 Protobuf JSON | `windhub call <service_id> <method> --request-file <file.json>` |

`service_id` 必须对应已登记的服务实例，不能猜测 Endpoint。**Common 与专属 RPC 共用一套调用执行器**，`call` 默认接收短方法名，例如 `ReadPoints` 或 `GetServiceStatus`；CLI 优先根据远端 Reflection 返回的实际注册 Descriptor 匹配候选；无法使用 Reflection 时，可依据与目标契约版本严格匹配的本地正式生成 Descriptor 解析并尝试调用，但必须标识 `LOCAL_CONTRACT`（不能声称远端已注册）。在可用契约范围内唯一匹配则自动解析为完全限定方法并执行；远端未注册时如实返回 `UNIMPLEMENTED`。若存在多个同名方法，必须报 `AMBIGUOUS_METHOD` 并列出候选，要求改用完整限定方法名 `<package>.<Service>/<Method>`，不得猜测或优先选 Common。`service` 子命令只作为可选易读别名，必须委托相同的发现、鉴权、编码、调用和错误处理机制，不允许独立实现另一套公共客户端。

<p class="table-caption">表 1-23 九项 Common RPC 调用示例（不规定返回业务内容）</p>

| RPC | 唯一统一调用示例 |
|---|---|
| `GetServiceInfo` | `windhub call collector-1 GetServiceInfo` |
| `GetServiceStatus` | `windhub call collector-1 GetServiceStatus` |
| `GetCapabilities` | `windhub call collector-1 GetCapabilities` |
| `GetMetrics` | `windhub call collector-1 GetMetrics --request '{"scope":"all","windowMs":"1000"}'` |
| `GetEvents` | `windhub call collector-1 GetEvents --request '{"pageSize":10}'` |
| `Diagnose` | `windhub call collector-1 Diagnose --request '{"targetId":"collector-1"}'` |
| `GetConfig` | `windhub call collector-1 GetConfig` |
| `ReloadConfig` | `windhub call collector-1 ReloadConfig --request '{"requestId":"req-001"}'` |
| `Watch` | `windhub call collector-1 Watch --request '{"topic":"service.status"}'` |

示例的 `service_id` 和请求值仅用于说明调用格式，不意味着目标模块支持 `scope=all`、相应事件过滤或其他业务参数。实际请求和响应内容由各模块自行规定，CLI 不内置其业务语义。

**专属接口发现和调用示例**

```text
$ windhub interfaces collector-1
METHOD: windhub.collector.CollectorService/ReadPoints
FUNCTION: <module-published description, or NOT_DOCUMENTED>
REQUEST: ReadPointsRequest
RESPONSE: ReadPointsResponse

$ windhub interfaces collector-1 ReadPoints
device_id: string
point_ids: repeated string
timeout_ms: uint32
REQUIRED/RANGE: <module-provided metadata, or NOT_DOCUMENTED>

$ windhub call collector-1 ReadPoints --request '{"deviceId":"turbine-01","pointIds":["active_power"]}'
STATUS: <actual gRPC status>
DATA: <actual module response>
```

这里的字段名是示意，应与远端实际 Descriptor 校验。标准 gRPC Reflection 可以发现已注册服务、方法及消息字段结构，但**不保证**发布人类可读功能、业务必填性与参数合法取值域。

业务功能说明只在目标模块有权威发布内容时显示；缺失时标记 `NOT_DOCUMENTED`，不得从 proto3 标量字段推断必填或编造合法域。结构化方法发现和通用 RPC 调用不依赖额外的描述元数据协议。

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["service / interfaces / call"] --> B["service_id 解析 Endpoint"]
    B --> C["读取远端 Reflection 或匹配的本地正式 Descriptor"]
    C --> D{"可解析唯一方法？"}
    D -->|否| X["方法缺失、同名歧义或契约不可用"]
    D -->|是| E["按正式 Request Descriptor 编码；调用时核实远端结果"]
    E --> F["gRPC 调用真实目标"]
    F --> G{"Unary 或 Server Streaming？"}
    G -->|Unary| H["解码并显示原始响应/状态"]
    G -->|Server Streaming| I["逐帧解码并显示；取消时释放流"]
    H --> J["保留业务结果，无终局推断"]
    I --> J
```

<p class="figure-caption">图 1-4 统一 gRPC 代理流程</p>

#### 1.1.4.3 业务规则

<p class="table-caption">表 1-24 业务规则——编号与规则</p>

| 编号 | 规则 |
|---|---|
| BR-01 | `call` 对 Unary 与 Server Streaming 使用相同的服务解析、认证、Descriptor 校验、请求编码、调用和结果解码；Common 与专属 RPC 共用调用器，`service` 仅是可选别名。Client Streaming / Bidi Streaming 不接受单个 JSON 请求冒充整个流，未明确实现相应通用流协议前须报告 `UNSUPPORTED_STREAM_MODE`，Configuration 的文件上传恢复使用专用 `config restore` 路径。模块自行决定指标、事件、诊断、配置和 Watch 的业务参数及返回内容 |
| BR-02 | `interfaces` 通过 GetCapabilities 核对实际能力，通过 Server Reflection/正式 Descriptor 获取方法和 Request/Response 字段；说明元数据缺失须报告 `NOT_DOCUMENTED` |
| BR-03 | `call` 根据已注册 Descriptor 匹配方法短名：唯一匹配自动调用；多个同名匹配时报告 `AMBIGUOUS_METHOD` 并列出候选完整名称，不自动选择。按模块 Descriptor 编解码 Protobuf JSON、`Any`、`oneof`、枚举、`optional`、嵌套消息和 Timestamp；不复制模块 DTO |
| BR-04 | 业务操作的授权、幂等键、租约、执行状态和顺序全部归目标 Service；CLI 不自动串联多个业务 RPC，也不把 accepted 当作已完成 |
| BR-05 | `Watch` 是 Common Server Streaming，CLI 逐帧接收数据/GAP；Ctrl+C 仅取消本地流，不停止业务，也不通过周期 ReadPoints 模拟 Watch |
| BR-06 | 参数是否合法由正式类型规则与模块服务端裁决；CLI 不臆造私有默认值、功能描述或必填性 |
| BR-07 | `interfaces` 无法读取远端注册信息时报告 `DISCOVERY_UNAVAILABLE`，可显式显示匹配版本本地 Descriptor 并标注 `LOCAL_CONTRACT`；`call` 可依该正式 Descriptor 发起调用，但必须以远端响应判断是否实现（未注册则 `UNIMPLEMENTED`），禁止将本地接口列表冒充远端实际能力 |

#### 1.1.4.4 关键约束

<p class="table-caption">表 1-25 关键约束——编号与约束</p>

| 编号 | 约束 | 验证方式 |
|---|---|---|
| K-01 | CLI 不新增模块专用 gRPC 命令树和业务响应 DTO | 检查命令注册、调用方 |
| K-02 | `service_id`、方法名和请求类型与远端注册契约或匹配版本本地正式 Descriptor 一致；短名须唯一解析，冲突要求完整限定名，调用时以实际远端响应为准 | 同一目标服务注册多个同名方法与无效消息 |
| K-03 | 业务参数/结果由模块定义，CLI 保留字段存在性、时间、质量和流缺口 | Protobuf 复杂字段与流测试 |
| K-04 | 超时或断连导致业务写结果未知时不自动重试 | 故障注入 |
| K-05 | 凭据和敏感参数不得泄露至命令历史、日志或输出；授权仍由服务端负责 | 安全测试 |
| K-06 | Streaming 有界缓冲，允许取消，不执行隐式重放或主动现场读取 | 流压测及取消测试 |

#### 1.1.4.5 可配置参数

CLI 仅规定 `service_id`、`method`、`--request`/`--request-file`、`--timeout`、`--output` 等通用输入。业务字段、Topic、过滤器、可选参数和取值范围由服务自行定义；CLI 无专属业务配置仓库。

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-26 异常及处理——ID与条件</p>

| ID | 条件 | 处理与恢复 | 对应 UC |
|---|---|---|---|
| CLI-UR04-E01 | 接口未注册、反射不可用、功能说明缺失 | 区分 UNIMPLEMENTED/DISCOVERY_UNAVAILABLE/NOT_DOCUMENTED；可明确选择 `LOCAL_CONTRACT` 代理，但不虚构远端已注册能力 | UC-03 |
| CLI-UR04-E02 | 请求类型、Any 或业务参数非法 | 本地类型错误拒绝，业务约束由服务端判定；修正输入 | UC-03、UC-04 |
| CLI-UR04-E03 | 无权限、认证错误 | 保留服务端错误，不绕过正式接口 | UC-04 |
| CLI-UR04-E04 | 超时、部分成功、业务结果 UNKNOWN | 保留原始结果、不盲目重发；按正式查询获取终局 | UC-04 |
| CLI-UR04-E05 | 流断开、慢客户端、Gap 或取消 | 保留缺口与来源，释放流，不触发业务重采集 | UC-07 |

### 1.1.5 UR-05 本地网络诊断

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-27 基本信息与触发方式——字段与内容</p>

| 字段 | 内容 |
|---|---|
| Requester | 有授权的运维/调试人员 |
| Trigger | 本地网络或工业端口可达性检查 |
| Input | CIDR、host、port、timeout |
| Response | 真实可达、拒绝、无回应、超时证据 |
| Destination | CLI 调用 Core 网络诊断原语，不属于 gRPC 业务代理 |
| Output | 有界探测结果，不推断模块业务健康 |

<p class="table-caption">表 1-28 基本信息与触发方式——命令与示例</p>

| 命令 | 示例 | 功能 |
|---|---|---|
| `net scan` | `windhub net scan <cidr>` | 有界网段探测 |
| `net tcp` | `windhub net tcp <host> <port>` | TCP 连通检查 |
| `net health` | `windhub net health --concurrency 2 --timeout 1` | 管理员登记端点的有界健康检查，使用当前 UID 的许可范围 |
| `net industrial` | `windhub net industrial <host>` | 工业端口网络探测，不执行工业协议写入 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["输入网络探测目标"] --> B["校验授权、数量及超时"]
    B --> C{"允许？"}
    C -->|否| X["拒绝越界目标"]
    C -->|是| D["调用 Core 有界只读探测"]
    D --> E["分别报告响应、拒绝、超时、无回应"]
```

<p class="figure-caption">图 1-5 本地网络探测流程</p>

#### 1.1.5.3 业务规则

仅允许授权范围内的只读网络诊断，不直接执行设备写入；网络可达不等于服务业务 Ready。

#### 1.1.5.4 关键约束

并发、目标量及超时均有界；复用 Core，用户取消后释放 Socket/Task。

#### 1.1.5.5 可配置参数

host、CIDR、端口和超时均是本次命令参数，不增加业务持久配置。

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-29 异常及处理——ID与条件</p>

| ID | 条件 | 处理与恢复 | UC |
|---|---|---|---|
| CLI-UR05-E01 | 越界/未授权/目标过多 | 拒绝，修改范围或申请授权 | UC-06 |
| CLI-UR05-E02 | 拒绝、超时、无回应 | 区分证据，不推断业务故障 | UC-06 |
| CLI-UR05-E03 | 取消/资源故障 | 释放本地资源并报告 | UC-06 |

## 1.2 功能需求

<p class="table-caption">表 1-30 功能需求——编号与功能要求</p>

| 编号 | 功能要求 | 来源 |
|---|---|---|
| FR-01 | Shell、单次命令、help、输入校验及结构化输出使用统一执行器 | UR-01 |
| FR-02 | 经业务 Compose 差量管理受管服务，区分容器进程与业务 READY | UR-02 |
| FR-03 | 经 Configuration 进行整库导出/恢复、显式生效请求和全局 Hash 比对 | UR-03 |
| FR-04 | `call <service_id> <method>` 统一调用 Common 九项和专属 RPC；`service` 仅是快捷别名，业务参数和返回内容由模块自行定义 | UR-04 |
| FR-05 | `interfaces <service_id>` 查询真实注册方法、功能、Request/Response 类型和参数可选性；支持短方法名唯一解析及重名冲突提示；不得虚构缺失说明 | UR-04 |
| FR-06 | `call <service_id> <method>` 优先以唯一短方法名解析，重名时要求完全限定名；同一执行器转发所有已发布 RPC 并原样解码结果 | UR-04 |
| FR-07 | Watch 使用正式 Server Streaming，逐帧输出、支持取消和 Gap，不改为隐式本地轮询 | UR-04 |
| FR-08 | 本地网络/工业端口探测有限授权、范围与超时 | UR-05 |

## 1.3 性能需求

<p class="table-caption">表 1-31 性能需求——编号与要求</p>

| 编号 | 要求 | 测量与判定 |
|---|---|---|
| PR-01 | 统一 RPC 发现、编码与 Unary 调用有界 | 用真实服务与不同请求规模测量 P95/P99、峰值内存及失败边界 |
| PR-02 | Watch 和流式代理逐帧消费、内存有界 | 固定真实推送负载测量订阅数、速率、积压与取消时延 |
| PR-03 | 本地网络探测目标、并发和时限有界 | 不扩大授权探测范围，取消释放资源 |

## 1.4 可靠性需求

<p class="table-caption">表 1-32 可靠性需求——编号与要求</p>

| 编号 | 要求 | 验收 |
|---|---|---|
| RR-01 | 副作用 RPC 超时、断线不得自动重试 | 一次提交最多一次自动发送；结果未知明确 UNKNOWN |
| RR-02 | 远端字段、分页、质量、缺失和流 Gap 不因统一显示而失真 | 保留合法空值与业务错误；不推断业务终局 |
| RR-03 | CLI 退出、取消或输出失败不得遗留资源 | gRPC Channel/Stream、Socket 和临时文件清理 |

## 1.5 安全需求

<p class="table-caption">表 1-33 安全需求——编号与要求</p>

| 编号 | 要求 | 验收 |
|---|---|---|
| SR-01 | 不输出 Bearer、敏感字段或请求文件中的秘密 | 检查历史、错误、日志与输出 |
| SR-02 | 服务端是业务权限及操作的唯一权威，CLI 不直连业务内部协议 | 越权调用拒绝且无额外现场写入 |
| SR-03 | 服务发现、接口描述和本地扫描遵守授权边界 | 未授权方法/对象不泄漏，网络探测不越界 |

## 1.6 横切能力需求

<p class="table-caption">表 1-34 横切能力需求——编号与要求</p>

| 编号 | 要求 | 来源 |
|---|---|---|
| CR-01 | `service_id` 对应真实 Endpoint、运行实例和受控身份 | UR-01、UR-04 |
| CR-02 | Common 固定消息结构，模块自行定义业务请求、输出、Topic 和合法值域 | UR-04 |
| CR-03 | 同一 table/JSON 错误及退出码包装，不强制业务 DTO 同形 | UR-01～UR-04 |
| CR-04 | 实际方法清单与描述元数据区分来源，缺失必须显式提示 | UR-04 |

## 1.7 总—分一致性检查

<p class="table-caption">表 1-35 总—分一致性检查——UR与功能</p>

| UR | 功能 | 性能 | 可靠性 | 安全 | 横切 |
|---|---|---|---|---|---|
| UR-01 | FR-01 | PR-01 | RR-03 | SR-01 | CR-03 |
| UR-02 | FR-02 | — | RR-02 | SR-02 | CR-01 |
| UR-03 | FR-03 | PR-01 | RR-01、RR-03 | SR-01、SR-02 | CR-03 |
| UR-04 | FR-04～FR-07 | PR-01、PR-02 | RR-01～RR-03 | SR-01～SR-03 | CR-01～CR-04 |
| UR-05 | FR-08 | PR-03 | RR-03 | SR-03 | CR-03 |

**控制执行与验证边界。** 指令查询只输出协议结果及 I/O 收束信息。业务状态按发起方查询，不轮询 Commander 等待遥测，不把受理显示为执行成功。

## 1.8 部署资格与人工控制

单机部署范围、引擎归属与隔离取证按[Deployment 设计](Deployment_软件设计.md)第 10 章执行。

设备人工控制按[EnergyManager 设计](EnergyManager_软件设计.md)第 1 章逐轴互斥。以服务端裁决为准，展示拒绝原因，不允许绕过授权。

# 2. 用例视图

**实时供数与验收边界（20270102）。** 按设备列出配置启用、源水位、实际监听和最近一次失效原因。人工停止优先于自动恢复。诊断只读取元数据，禁止通过写测量值验证可达性。输出容器 CPU 和实际内存，未配置硬上限时显示无限制，不能用零作分母。

**总体设计落实。** §4、§5.7、§8.6。区分实时提交、独立可读、拒收、断链和可靠待发、在途、重试、确认。无应答路径不得以零错误推算成功帧数。以断链、满队和停机超时核对命令输出与服务指标。

发布预检核对采集和分发点组、任务身份、设备索引及真实主题分区。按任务查询运行记录和交付积压，独立列出控制历史及权限错误。

**现场部署与诊断。** 设备控制任务按设备和获准点清单展示。选择现场服务时可省略 G2、生成器、诊断总线及其凭据。CLI 只通过现有服务契约检查状态，不能代替 Commander 写设备。联调命令只操作所选的隔离实例。

部署预检批量报告设备地址、子网和监听端口冲突，区分不同网络空间。输出实际配置摘要以及每场运行身份，独立引擎以服务端身份核实。

**验收约定**

CLI 按批准的引擎、卷与服务范围执行。先校验配置、权限和预期变更，再创建资源。手动部署与 CLI 分别记录制品、配置、实例和回读，禁止把同一部署结果复用为两个用例。测试生成的运行参数不写回发行目录。

## 2.1 系统上下文图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    O["运维人员 / 脚本"] --> CLI["CLI 客户端"]
    CLI --> D["Docker / Compose"]
    CLI --> C["Configuration"]
    CLI --> S["业务 Service（Common 与专属 RPC）"]
    CLI --> N["Core 本地网络诊断"]
    S --> B["各模块业务状态和操作"]
    C --> R["当前配置 Repository"]
```

<p class="figure-caption">图 2-1 CLI 用例系统上下文</p>

## 2.2 业务场景与完整用例

多个 UR 可由同一 UC 覆盖；一个 UC 的正常、异常、恢复条件用不同 SC 表达。下列场景保留原有全部操作族的业务覆盖，不以“一个命令一个 UC”人为拆分。

<p class="table-caption">表 2-1 CLI 用例与场景</p>

| UC | 业务目标 | 关联 UR | 场景分支 |
|---|---|---|---|
| UC-01 | 进入 CLI 并执行命令 | UR-01、UR-04 | S01 Shell/单命令/help；S02 参数与权限错误；S03 取消与退出 |
| UC-02 | 管理业务容器与服务配置 | UR-01、UR-02、UR-03 | S01 差量启动；S02 已运行和缺失目标；S03 整库导出/恢复；S04 实际 Hash；S05 部分失败；S06 业务健康 |
| UC-03 | 查询服务 RPC 及参数 | UR-04 | S01 实际方法清单；S02 方法功能/请求字段/可选参数；S03 缺描述元数据；S04 Reflection 缺失 |
| UC-04 | 代理调用专属 RPC | UR-04 | S01～S06 不同模块真实读写/管理 RPC 的同一 call；S07 权限、部分结果和 UNKNOWN |
| UC-05 | 调用公共 Common RPC | UR-04、UR-03 | S01 九项 Common；S02 模块自定义输入输出；S03 无法调用或参数错误 |
| UC-06 | 本地网络探测 | UR-05 | S01 网段探测；S02 指定端口；S03 未授权、超时、取消 |
| UC-07 | Watch 持续推送 | UR-04、UR-01 | S01 service.status；S02 业务 Topic/帧/Gap；S03 断开和 Ctrl+C |

### 2.2.1 UC-01 进入 CLI 并执行命令

<p class="table-caption">表 2-2 UC-01 进入 CLI 并执行命令</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发及前置 | Shell、单次 argv、help；help 不要求远端依赖 |
| 正常路径 | 解析输入、权限及目标 → 使用相同命令执行器 → 保留实际输出与退出码 |
| 异常出口 | 无效参数和无授权拒绝并保证无非法写入；未知结果不冒充成功 |
| 恢复与验收 | 取消关闭本地任务，修复参数后 Shell 可继续；SC=UC-01-S01～S03，TC-01；具体工况见表 2-11 |

### 2.2.2 UC-02 管理业务容器与服务配置

<p class="table-caption">表 2-3 UC-02 管理业务容器与服务配置</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发及前置 | deploy/service/config 命令；目标受管且有操作权限 |
| 正常路径 | 识别实例及状态 → 差量启动或受控数据库维护 → 独立显示容器/服务就绪与全局配置 Hash |
| 异常出口 | 坏库不得替换旧库；运行中容器不重建；Configuration 不归业务部署管理；恢复不自动 Reload |
| 恢复与验收 | 消除 Docker、凭据或文件错误后重试；显式 Reload 并查 GetConfig；SC=UC-02-S01～S06，TC-02，见表 2-11 |

#### 2.2.2.1 UC-02 启动场景的验收条件

<p class="table-caption">表 2-4 UC-02 启动场景的验收条件——场景与前置条件与操作</p>

| 场景 | 前置条件与操作 | 可观察结果 |
|---|---|---|
| UC-02-S01 | A 已 running、B 已 exited、C 无容器；Shell 执行 `deploy up`，并取消 C 的默认勾选 | 展示 A/B/C；A 不可重复选择；只启动 B，未选择 C 保持无容器；完整报告明确本次选择范围 |
| UC-02-S02 | 相同状态；一次性分别执行 `deploy up B`、`deploy up A B`、`deploy up --all`，以及无目标调用 | 显式单服务只操作 B；多服务跳过 A 并启动 B；`--all` 覆盖全部受管目标；无目标拒绝；全部已运行时零启动 |
| UC-02-S05 | 已运行/启动失败/状态未知混合，或并发状态改变 | 逐目标结果真实、非成功退出码；不触碰不受管容器；不会盲目重启运行中服务 |
| UC-02-S06 | 容器 Running 而业务尚未 READY | 分开显示容器状态、gRPC 可达及业务 READY |

### 2.2.3 UC-03 查询真实 RPC 方法及参数

<p class="table-caption">表 2-5 UC-03 查询真实 RPC 方法及参数</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发及输入 | interfaces `service_id` [method] |
| 正常路径 | 目标解析 → 读取 Reflection 或严格匹配的正式 Descriptor → 输出已注册方法、流模式及字段信息 |
| 异常出口 | 无 Reflection 报 `DISCOVERY_UNAVAILABLE`，缺说明报 `NOT_DOCUMENTED`，本地契约标 `LOCAL_CONTRACT`，同名短方法要求完整名 |
| 恢复与验收 | 恢复 Reflection 或指定完整方法查询；SC=UC-03-S01～S04，TC-03，见表 2-11 |

### 2.2.4 UC-04 代理调用专属 RPC

<p class="table-caption">表 2-6 UC-04 代理调用专属 RPC</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发及输入 | call `service_id` method --request/--request-file |
| 正常路径 | Service 解析 → 正式 Descriptor 校验 → 身份认证 → 调用 → 保留原业务响应 |
| 异常出口 | 无权、错误 Any/oneof、未注册方法拒绝；写后断流不得自动重试；受理不等于完成 |
| 恢复与验收 | 修复请求、授权后重试；UNKNOWN 先查询权威状态；SC=UC-04-S01～S07，TC-04，见表 2-11 |

### 2.2.5 UC-05 调用公共 Common RPC

<p class="table-caption">表 2-7 UC-05 调用公共 Common RPC</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发及输入 | call `service_id` Common 方法短名，或 service 便捷别名 |
| 正常路径 | 共用 UC-04 调用器及授权机制；保持 Common 九项实际输入输出及 GetConfig 生效 Hash |
| 异常出口 | 未实现的能力不得伪报成功；ReloadConfig 四态不可合并，失败保留旧生效配置 |
| 恢复与验收 | 排除错误/权限或服务故障后显式重试；SC=UC-05-S01～S03，TC-05，见表 2-11 |

### 2.2.6 UC-06 本地网络探测

<p class="table-caption">表 2-8 UC-06 本地网络探测</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发及输入 | net、授权 CIDR/端口、超时与有限并发 |
| 正常路径 | 目标授权校验 → Core 只读有界诊断 → 输出可达、拒绝、超时和证据不足 |
| 异常出口 | 越权、参数超限时不发探测，取消后无 Socket/Task 残留 |
| 恢复与验收 | 解除网络/参数/权限故障后复测；SC=UC-06-S01～S03，TC-06，见表 2-11 |

### 2.2.7 UC-07 Watch 持续推送

<p class="table-caption">表 2-9 UC-07 Watch 持续推送</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发及输入 | call Watch、service watch，正式 Topic/Filter |
| 正常路径 | 接收真正 Server Streaming → 保留数据帧、序号、Payload、Gap → 用户取消或远端结束 |
| 异常出口 | 慢消费、Gap、断流真实上报，不伪造历史帧，不轮询模拟 Watch |
| 恢复与验收 | Ctrl+C 关闭本地 Channel，恢复后显式重订阅；SC=UC-07-S01～S03，TC-07，见表 2-11 |

## 2.3 关键业务交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor Operator as 操作员
    participant CLI as CLI
    participant Config as Configuration
    participant Service as 业务 Service
    Operator->>CLI: config restore<br/>完整 SQLite 文件
    CLI->>Config: RestoreDatabase（<br/>文件、大小、<br/>SHA-256）
    alt 文件校验和替换成功
        Config-->>CLI: restored、<br/>schema_version
        CLI-->>Operator: 运行库已恢复；<br/>业务生效尚未确认
        opt 用户另行执行 config reload --all 或 call ReloadConfig
            CLI->>Service: ReloadConfig
            Service-->>CLI: 实际生效状态
            CLI-->>Operator: 分别显示目标<br/>Service 结果
        end
    else 文件不合法或替换失败
        Config-->>CLI: 失败，保留或恢复旧库
        CLI-->>Operator: 失败原因；未自动<br/>Reload
    end
```

<p class="figure-caption">图 2-2 整库恢复与服务实际生效交互</p>

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor Operator as 操作员
    participant CLI as CLI 通用 call<br/>代理
    participant Command as Commander
    Operator->>CLI: call commander-1<br/>SubmitCommand<br/>--request-file ...
    CLI->>Command: SubmitCommand（<br/>已授权的正式请求）
    alt 已受理
        Command-->>CLI: command_id /<br/>accepted
        CLI-->>Operator: 显示受理结果（<br/>不等于执行终局）
        opt 操作员另行查询执行结果
            Operator->>CLI: call commander-1<br/>GetCommandResult<br/>--request ...
            CLI->>Command: GetCommandResult
            Command-->>CLI: 当前权威执行状态
            CLI-->>Operator: 原样显示状态
        end
    else 被拒绝或结果未知
        Command-->>CLI: 拒绝 / 超时 / 断连
        CLI-->>Operator: REJECTED 或<br/>UNKNOWN，不自动重试
    end
```

<p class="figure-caption">图 2-3 Commander 受理与独立查询的代理交互</p>

## 2.4 用例覆盖检查

<p class="table-caption">表 2-10 场景覆盖及异常闭合——UR与覆盖用例</p>

| UR | 覆盖用例 | 异常验证 |
|---|---|---|
| UR-01 | UC-01、UC-07 | 参数、取消、资源回收 |
| UR-02 | UC-02 | 差量启动、部分失败和状态未知 |
| UR-03 | UC-02、UC-05 | Restore 失败、显式 Reload 和 Hash 不一致 |
| UR-04 | UC-01、UC-03、UC-04、UC-05、UC-07 | 发现缺失、请求类型、鉴权、部分结果、Watch Gap |
| UR-05 | UC-06 | 越界探测、超时和取消 |

未实施、未注册或未发布元数据的接口不得判定已可用。CLI 不自动补偿远端写入或把客户端结果冒充业务最终状态。

### 2.4.1 场景级测试覆盖与双向验收

原始 UC 的稳定 S 编号以下列矩阵为准。共 29 个不同的 UC/SC，第 2.2.2.1 节的部署示例行只展开既有 UC-02 场景，不额外计入场景分母。各行明确触发输入、可观察结果与禁止行为；这些工况汇入第 10.2 节对应 UC 的一张验收主表，由独立 TC 覆盖。

<p class="table-caption">表 2-11 UC 场景、验收谓词与测试映射</p>

| UC 场景 | 输入及故障条件 | 可观察验收与禁止行为 |
|---|---|---|
| UC-01-S01 | Shell、一次性 argv、help 和本地命令 | 相同执行规则与可预测结果；本地 help 不依赖远端 |
| UC-01-S02 | 参数无效、命令未知、无授权目标 | 明确非零退出码；不发出远端写操作 |
| UC-01-S03 | Ctrl+C、exit、命令失败后继续 Shell | 本地 Channel/子任务关闭；Shell 不污染，远端结果不伪造 |
| UC-02-S01 | A running/B exited/C 无容器，Shell 选择 B | 仅启动 B；A 不重复启动；C 不创建 |
| UC-02-S02 | 指定单个/多个、--all、无目标，均已运行 | 只作用受管集合；无目标拒绝；重复 up 无隐式重建 |
| UC-02-S03 | 合法 DB 导出/Restore、非法 Schema/Hash 文件 | 文件完整校验；损坏库拒绝恢复、旧库保持有效 |
| UC-02-S04 | Restore 后查询数据库当前 Hash 与服务生效 Hash | 两种 Hash 分开报告；未 Reload 不宣称服务已同步 |
| UC-02-S05 | 受管目标部分失败、运行态并发改变 | 逐项结果及退出码正确；非受管 Configuration 不受影响 |
| UC-02-S06 | 容器 Running、RPC 不可达或尚未 READY；`configuration` DNS 失败或服务更换 IP 后重新解析 | Docker、DNS、RPC、业务 READY 分开呈现；不使用固定 IP 兜底，恢复后通过 hostname 重连并查验 Hash |
| UC-03-S01 | 已注册 Common 与专属 RPC，包括 Configuration 的 GetViewSchema | 列出真实方法、请求/响应类型与流模式；尚未迁移 Proto 时如实报告不可用 |
| UC-03-S02 | 查询方法说明及可选字段 | 只显示权威发布的业务说明与字段存在性 |
| UC-03-S03 | 说明元数据缺失或 Descriptor 无业务约束 | 显示 `NOT_DOCUMENTED`；不凭空推断业务含义 |
| UC-03-S04 | Reflection 关闭、正式匹配 Stub 或方法重名 | 明确 `LOCAL_CONTRACT` 或不可发现；重名不猜测 |
| UC-04-S01 | Collector 专属读取方法 | 同一 call 代理实际请求及响应，不改字段 |
| UC-04-S02 | Commander 控制/结果查询 | 区分受理与最终状态，不自动构造多步事务 |
| UC-04-S03 | Gateway 专属 RPC | 按真实参数及鉴权透传；保留原业务结果 |
| UC-04-S04 | Sink/Storage 专属查询或操作 | 通用调用器复用，不创建私有业务解释 |
| UC-04-S05 | Data Generator 专属 RPC | 序列化/反序列化符合实际 Proto |
| UC-04-S06 | EnergyManager 已正式发布专属 RPC | 可用才调用；未发布应报告不可用，不伪造实现 |
| UC-04-S07 | 无权限、写后断流、非法 Any/oneof、View Schema 管理员 Bearer 缺失 | 拒绝或 UNKNOWN；不盲目重试非幂等写入，不越权发现或读取受控 View Schema |
| UC-05-S01 | 九项 Common API 的统一方法短名调用 | 同一代理调用；不适用功能真实 UNIMPLEMENTED |
| UC-05-S02 | 不同服务的 Metrics、Events、Config 等响应 | 保留模块自定义的完整类型化内容 |
| UC-05-S03 | 目标方法缺失、参数错误或鉴权不足 | 准确映射实际 gRPC 错误，不伪造空成功 |
| UC-06-S01 | 合法/非法 CIDR、有限规模扫描 | 授权范围内有界探测，越界拒绝 |
| UC-06-S02 | 单端口/工业常用端口测试 | 区分连接成功、拒绝、无响应 |
| UC-06-S03 | 无权限、超时、Ctrl+C | 不越界、不残留探测任务 |
| UC-07-S01 | Watch service.status | 真实 Server Streaming 帧、序号和实际状态保真 |
| UC-07-S02 | 业务 Topic、慢客户端、Gap | 不伪造历史数据，不客户端轮询；有界背压处理 |
| UC-07-S03 | 断流、服务重启、Ctrl+C | 明确断流及取消结果，关闭本地 Channel |

<p class="table-caption">表 2-12 原始需求异常—业务场景—验收判据</p>

| 原始异常 | 对应 UC/SC | 必须验证的拒绝或恢复语义 |
|---|---|---|
| CLI-UR01-E01 | UC-01-S02 | 非法命令零远端副作用 |
| CLI-UR01-E02 | UC-01-S02、UC-04-S07 | 无授权不降级 |
| CLI-UR01-E03 | UC-01-S03、UC-04-S07 | 远端写入 UNKNOWN 不盲重试 |
| CLI-UR02-E01 | UC-02-S02、S05 | 无效 Compose/未知服务不启动 |
| CLI-UR02-E02 | UC-02-S05、S06 | Docker 故障/READY 不混淆 |
| CLI-UR02-E03 | UC-02-S05 | 部分成功逐目标明示 |
| CLI-UR02-E04 | UC-02-S02 | 无目标拒绝，交互取消零副作用 |
| CLI-UR03-E01 | UC-02-S03 | 坏库/Hash/FK 拒绝 Restore，原库有效 |
| CLI-UR03-E02 | UC-02-S04、S05、S06 | 配置 hostname 失联/IP 变化恢复；Restore 与 Service 生效分离，写结果未知不自动重试 |
| CLI-UR03-E03 | UC-02-S03、S05 | 未授权拒绝，替换失败保留旧库/明确不可用 |
| CLI-UR04-E01 | UC-03-S03、S04 | 区分未实现、无法发现、文档缺失 |
| CLI-UR04-E02 | UC-03-S02、UC-04-S07 | Any/oneof 类型错误不构造虚假业务请求 |
| CLI-UR04-E03 | UC-04-S07 | 保留远端权限错误 |
| CLI-UR04-E04 | UC-04-S02、S07 | accepted 与完成不同；超时可为 UNKNOWN |
| CLI-UR04-E05 | UC-07-S02、S03 | Gap/断流保真、流关闭 |
| CLI-UR05-E01 | UC-06-S01、S03 | 越界与超限探测拒绝 |
| CLI-UR05-E02 | UC-06-S02 | refused/timeout/no-response 区分 |
| CLI-UR05-E03 | UC-06-S03 | 取消时安全释放探测资源 |

这 18 项异常作为所属完整 UC 的工况在第 10.2 节验收，逐项具有独立输入或故障注入和确定的拒绝、禁止行为及恢复判据，由对应 TC 的故障注入工况覆盖。

# 3. 逻辑视图

CLI 是短生命周期命令客户端；DFD 的 P1～P6 是逻辑职责，并非独立进程、线程或协程。Configuration 数据库、业务 Service 与 Docker 都在本模块边界之外，不由 CLI 保存业务权威状态。

## 3.1 模块设计（含 Level 1 DFD）

本节首先给出 Level 0 外部实体和跨边界数据流，再展开 Level 1 的内部处理过程；用例层系统上下文见 §2.1。

### 3.1.1 Level 0 系统上下文

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
U["E1 运维人员 / 自动化脚本"]
CLI(["P0 CLI"])
DOC["E4 Docker / Compose"]
NET["E5 受授权网络探测目标"]
FILE[("E6 本地文件与 CLI 引导输入")]
    U -->|"F01 命令、参数、授权及取消"| CLI
    CLI -->|"F02 结果、错误、退出码和流帧"| U
    CLI -->|"F07 受管容器操作、状态查询"| DOC
    DOC -->|"F08 容器状态、执行结果"| CLI
    CLI -->|"F09 有界 ICMP / TCP 探测"| NET
    NET -->|"F10 可达性及超时反馈"| CLI
    FILE -->|"F11 CLI 配置及本地输入"| CLI
    CLI -->|"F12 允许的报告/文件输出"| FILE
```

<p class="figure-caption">图 3-1 CLI Level 0 系统上下文及跨边界数据流 · 运维与本地资源</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
CLI(["P0 CLI"])
CFG["E2 Configuration Service"]
SVC["E3 业务 Service（Common / 专用 gRPC）"]
    CLI -->|"F03 配置库查询、导出、恢复请求"| CFG
    CFG -->|"F04 配置库结果、流及错误"| CLI
    CLI -->|"F05 发现、调用、Watch、显式 Reload"| SVC
    SVC -->|"F06 Descriptor、响应、状态及流帧"| CLI
```

<p class="figure-caption">图 3-2 CLI Level 0 系统上下文及跨边界数据流 · 配置与业务服务</p>

CLI 仅有本地进程/客户端角色，不成为 Configuration、业务 Service 或 Docker 的数据权威。E2～E5 为外部依赖；E6 是 CLI 可访问的本地文件边界，不是业务配置数据库。

### 3.1.2 组件及 Level 1 DFD

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
U["E1 运维人员 / 脚本"]
CFG["E2 Configuration"]
SVC["E3 业务 Service"]
DOC["E4 Docker / Compose"]
NET["E5 探测目标"]
FILE[("E6 本地文件")]
P1(["P1 命令解析与目标选择"])
P2(["P2 方法发现与统一 gRPC 代理"])
P3(["P3 业务容器编排"])
P4(["P4 本地网络探测"])
P5(["P5 配置库文件操作"])
D1[("D1 CLI 引导配置与当前会话参数")]
    U -->|"F01 命令、参数、取消"| P1
    FILE -->|"F11 CLI 引导输入"| D1
    D1 --> P1
    P1 --> P2
    P1 --> P3
    P1 --> P4
    P1 --> P5
    P2 <-->|"F05/F06 发现、gRPC、Watch、结果"| SVC
    P3 <-->|"F07/F08 容器操作与状态"| DOC
    P4 <-->|"F09/F10 探测与反馈"| NET
    P5 <-->|"F03/F04 配置库 RPC 与结果"| CFG
```

<p class="figure-caption">图 3-3 CLI Level 1 DFD：逻辑过程、数据存储及外部交互 · 入口与业务调用</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
U["E1 运维人员 / 脚本"]
FILE[("E6 本地文件")]
P1(["P1 命令解析与目标选择"])
P2(["P2 方法发现与统一 gRPC 代理"])
P3(["P3 业务容器编排"])
P4(["P4 本地网络探测"])
P5(["P5 配置库文件操作"])
P6(["P6 结果展示与退出处理"])
D2[("D2 当前请求、流与临时结果")]
    P1 --> D2
    P2 --> D2
    P3 --> D2
    P4 --> D2
    P5 --> D2
    D2 --> P6
    P6 -->|"F02 结果、错误、退出码和帧"| U
    P6 -->|"F12 报告/本地文件输出"| FILE
```

<p class="figure-caption">图 3-4 CLI Level 1 DFD：逻辑过程、数据存储及外部交互 · 结果汇总及输出</p>

<p class="table-caption">表 3-1 Level 0/Level 1 数据流平衡与过程责任</p>

| Level 0 数据流 | Level 1 处理过程 | 输入与输出 | 逻辑责任 |
|---|---|---|---|
| F01/F02 | P1、P6 | 命令/取消 → 解析、结构化结果及退出码 | 命令入口、呈现与进程控制 |
| F03/F04 | P5 | 配置库专用 RPC → 原样返回结果和错误 | 配置文件导出/恢复及信息查询 |
| F05/F06 | P2 | Service Descriptor、Common/专用方法、Watch → 业务响应 | 统一 gRPC 代理及接口发现 |
| F07/F08 | P3 | 受管目标和 Compose 操作 → 容器状态 | 容器差量管理与状态核对 |
| F09/F10 | P4 | 有界探测目标 → ICMP/TCP 结果 | 复用 Core 网络诊断 |
| F11/F12 | D1、P1、P5、P6 | 本地引导和请求文件 → 受控文件操作与报告输出 | 输入解析及文件安全写入 |

D1、D2 只是单次 CLI 运行期间的本地状态，不是独立业务权威或持久配置副本；DFD 中的 E2 与 E3 保持独立，数据库 Restore 不隐式流向业务 Service Reload。

<p class="table-caption">表 3-2 CLI 逻辑组件职责</p>

| 过程 | 主要职责 | 持有的局部状态 | 禁止承担的职责 |
|---|---|---|---|
| P1 Command Entry | Shell 与 argv 统一解析、目标校验 | 当前命令、用户选项 | 业务权威裁决 |
| P2 RPC Gateway | Descriptor 方法发现与 Unary/Streaming 代理 | 当前 Channel、请求和订阅流 | 为每个业务 Service 重写专用调用器 |
| P3 Deployment | Docker/Compose 受管目标选择与差量操作 | 操作前/后的状态快照 | 启停 Configuration 或非受管容器 |
| P4 Network Diagnostics | 有界探测编排并复用 Core | 当前探测目标与限制 | 直接工业设备写入 |
| P5 Config File Operations | Configuration 库信息、备份、恢复 RPC | 当前文件与校验结果 | 直接修改 SQLite 或触发隐式 Reload |
| P6 Presentation | 保真展示、告警及退出码 | 本次结果 | 把远端 UNKNOWN 改成成功 |

<p class="table-caption">表 3-3 CLI 内部数据及写入所有权</p>

| 数据存储 | 内容与性质 | 写入者 | 使用者 | 有效范围 |
|---|---|---|---|---|
| D1 引导与当前会话参数 | CLI 独立 Bootstrap、Token 引用、会话默认值 | P1 命令入口 | P1～P6 | 本次 CLI 进程；不得保存业务 SQLite 副本 |
| D2 本次请求和临时结果 | 请求 ID、远端帧、容器状态快照和文件传输结果 | P1～P5 | P6 输出 | 本次命令结束后释放；不得缓存远端权威业务状态 |

## 3.2 领域数据模型

CLI 不持有设备或电厂领域实体，但拥有**应用层领域对象**：服务目标、方法描述、请求、执行结果和临时资源；必须说明身份、关联及状态一致性，不强行制造业务数据库。

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
    class CliSession {
        +session_id
        +mode
        +active_command_id
    }
    class ServiceTarget {
        +service_id
        +endpoint
        +identity_ref
    }
    class RpcDescriptor {
        +method_name
        +request_type
        +response_type
        +stream_kind
    }
    class CommandRequest {
        +command_id
        +args
        +deadline
    }
    class CommandResult {
        +command_id
        +status
        +exit_code
        +warnings
    }
    class StreamHandle {
        +stream_id
        +state
    }
    class ContainerState {
        +container_state
        +rpc_reachable
        +service_ready
    }
    CliSession "1" --> "0..*" CommandRequest : executes
    CommandRequest "1" --> "0..1" ServiceTarget : targets
    CommandRequest "0..1" --> "0..1" RpcDescriptor : resolves
    CommandRequest "1" --> "1" CommandResult : produces
    CommandRequest "1" --> "0..1" StreamHandle : owns
    CommandResult "0..1" --> "0..*" ContainerState : reports
```

<p class="figure-caption">图 3-5 CLI 应用领域对象关系</p>

<p class="table-caption">表 3-4 数据对象、权威来源与不变量</p>

| 对象 | 产生/维护方 | 权威与关键不变量 |
|---|---|---|
| CliSession、CommandRequest | P1 | Shell/argv 共用解析与执行语义；命令 ID 关联唯一结果 |
| ServiceTarget | P1/P2 | `service_id` 选择单一目标，不用猜测同名服务 |
| RpcDescriptor、RpcFrame | P2 | 方法与字段以实际 Descriptor 或匹配的生成契约为准，不能发明远端能力 |
| CommandResult | P6 | 成功、拒绝、UNKNOWN、部分结果不能互相冒充 |
| StreamHandle | P2 | Watch 是真实 Server Streaming，不通过 ReadPoints 轮询伪造 |
| ContainerState | P3 | 容器 Running、RPC 可达及业务 READY 分别保持权威 |
| ConfigOperation | P5 | SQLite 原库、恢复结果与全局 Hash 以 Configuration 为权威；业务 Service 的 applied Hash 独立 |
| NetworkProbe | P4 | 探测结果只能说明具体协议/时点的观测，不等于设备业务正常 |

## 3.3 状态机

本节只描述**单条命令的业务状态**；CLI 进程 STARTING/READY/STOPPING 由第 4.1 节唯一规定。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> PARSING
    PARSING --> REJECTED: 参数/目标/授权前置校验失败
    PARSING --> EXECUTING: 参数合法
    EXECUTING --> SUCCEEDED: 结果确定成功
    EXECUTING --> FAILED: 结果确定失败
    EXECUTING --> PARTIAL: 批量目标部分成功
    EXECUTING --> UNKNOWN: 远端有副作用操作结果不确定
    EXECUTING --> CANCELLED: 取消本地等待/流
    REJECTED --> [*]
    SUCCEEDED --> [*]
    FAILED --> [*]
    PARTIAL --> [*]
    UNKNOWN --> [*]
    CANCELLED --> [*]
```

<p class="figure-caption">图 3-6 单命令业务状态机</p>

<p class="table-caption">表 3-5 CLI 命令业务状态及转移条件</p>

| 状态 | 触发/守卫 | 输出和禁止行为 |
|---|---|---|
| PARSING / REJECTED | 命令解析失败、目标不合法或权限前置条件不满足 | 不发出远端写入；明示参数或权限错误 |
| EXECUTING | 解析通过、按需建立远程连接 | 始终保留真实 RPC 结果，超过 deadline 时进行结果分类 |
| SUCCEEDED / FAILED | 可确定最终结果 | 原样报告权威状态，不将远端 accepted 等同执行成功 |
| PARTIAL | 批量目标各有不同结果 | 逐项报告并返回部分成功退出码 |
| UNKNOWN | 写操作已发送但不能确定远端副作用 | 不自动重试；提示按权威查询核对 |
| CANCELLED | Ctrl+C 或用户明确取消本地流 | 释放本地资源，不推断远端业务已取消 |

## 3.4 错误类设计

<p class="table-caption">表 3-6 错误分类、接口来源与副作用约束</p>

| 错误类 | 检出责任 | 对外行为与安全边界 |
|---|---|---|
| 命令/参数 | P1 | `INVALID_ARGUMENT` / 非零退出；零远程写入 |
| 身份与授权 | P1/P2/P5 | 保留 UNAUTHENTICATED/PERMISSION_DENIED；不降级为未授权通道 |
| 发现/契约 | P2 | 区分 `DISCOVERY_UNAVAILABLE`、`NOT_DOCUMENTED`、UNIMPLEMENTED、`AMBIGUOUS_METHOD` |
| 运行态与容器 | P3 | Docker 异常/不可达、Service `NOT_READY` 分开报告；非受管容器不可操作 |
| 远程通信与结果不确定 | P2/P5 | DEADLINE_EXCEEDED/UNKNOWN；非幂等写入不可自动重试 |
| 本地探测与文件 | P4/P5 | 超时/拒绝/越界、文件写失败明示；保留既有目标文件 |
| Watch 与缓冲 | P2/P6 | 保留 Gap、背压和断流，不自动重新采集 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["P1～P6 检测错误"] --> B["按参数/权限/依赖/远端/不确定性分类"]
    B --> C{"远端副作用是否可信判定？"}
    C -->|是| D["保留权威结果和相关错误码"]
    C -->|否| E["标记 UNKNOWN，不自动重发"]
    D --> F["P6 原样输出及退出码"]
    E --> F
```

<p class="figure-caption">图 3-7 CLI 错误分类与传播</p>

## 3.5 组件协作

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor U as 运维人员
    participant P1 as P1 CommandEntry
    participant P5 as P5<br/>ConfigOperation
    participant CFG as Configuration<br/>Service
    participant P6 as P6 Presentation
    U->>P1: windhub config<br/>restore <file>
    P1->>P5: 验证路径、授权和文件
    P5->>CFG: RestoreDatabase(文<br/>件、大小、SHA-256)
    alt Configuration 确认恢复成功
        CFG-->>P5: restored、当前<br/>config_hash
        P5->>P6: 数据库成功，业务<br/>Service 尚未加载
        P6-->>U: 显示数据库已恢复，<br/>不声明业务已生效
    else 恢复失败或结果未知
        CFG-->>P5: 错误/UNKNOWN
        P5->>P6: 禁止自动 Reload<br/>与重复恢复
        P6-->>U: 显式失败或不确定结果
    end
```

<p class="figure-caption">图 3-8 Configuration 与业务 Service 的关键协作 · 恢复与结果确认</p>

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor U as 运维人员
    participant P1 as P1 CommandEntry
    participant P2 as P2 RpcGateway
    participant SVC as 业务 Service
    participant P6 as P6 Presentation
        opt 操作员随后显式 Reload 目标 Service
            U->>P1: windhub call<br/><service_id><br/>ReloadConfig
            P1->>P2: 按服务和短方法名解析
            P2->>SVC: Common.ReloadConfig<br/>(正式请求)
            SVC-->>P2: 实际四态与已生效配<br/>置信息
            P2->>P6: 保留每项结果及实际<br/>applied Hash
            P6-->>U: 显示结果，不推断全<br/>场已同步
        end
```

<p class="figure-caption">图 3-9 Configuration 与业务 Service 的关键协作 · 恢复成功后的显式重载</p>

<p class="table-caption">表 3-7 组件协作、边界与测试追溯</p>

| 逻辑交互 | 参与者 | 业务不变量 | UC/TC |
|---|---|---|---|
| 容器部署 | P1/P3/Docker | 受管目标差量操作，不影响 Configuration | UC-02 / TC-02、09 |
| Configuration Restore | P1/P5/Configuration | 数据库恢复不隐式触发业务 Reload | UC-02 / TC-03、09 |
| 统一 Common/专属调用 | P1/P2/业务 Service | 共用 Descriptor+Stub 代理，不改业务字段 | UC-03～05 / TC-04～06 |
| Watch | P2/P6/业务 Service | 逐帧流式代理，Gap 和断流保真 | UC-07 / TC-07 |
| 本地诊断 | P1/P4/Core | 有界目标与超时，不创建工业写入 Driver | UC-06 / TC-07 |

## 3.6 控制通路边界

控制通路的角色边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 3 章。

# 4. 进程视图

CLI 是短生命周期单进程工具，可以进入交互 Shell，也可以完成单条命令后退出；没有独立的业务 gRPC Server，也不由 CLI 控制目标 Service 自身的生命周期。本章是 CLI 生命周期的唯一规范位置。

## 4.1 模块生命周期状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> STARTING
    STARTING --> READY: 引导、命令注册完成
    STARTING --> FAILED: 入口参数/配置错误
    READY --> EXECUTING: 执行一次命令
    EXECUTING --> READY: Shell 完成一条命令
    EXECUTING --> STOPPING: 一次性命令完成或收到退出信号
    READY --> STOPPING: Shell exit / Ctrl+C
    STARTING --> STOPPING: 启动中取消
    EXECUTING --> FAILED: 无法安全恢复的进程错误
    FAILED --> STOPPING: 释放本地资源
    STOPPING --> STOPPED: 关闭流、通道、文件与子进程
    STOPPED --> [*]
```

<p class="figure-caption">图 4-1 CLI 进程生命周期状态机</p>

<p class="table-caption">表 4-1 模块生命周期状态机</p>

| 状态 | 进入条件 | 对外行为 | 退出条件 |
|---|---|---|---|
| STARTING | 进程创建与命令解析 | 不执行业务写入 | 初始化成功 READY；非法参数 FAILED |
| READY | Shell 等待或单命令就绪 | 接受命令；help 不要求 Configuration 可达 | 执行或退出 |
| EXECUTING | 命令已校验并开始本地/远程操作 | 保持远端授权/超时与取消语义；结果可为 UNKNOWN | 本轮结束或中断 |
| FAILED | 入口或进程发生不可恢复错误 | 不再接受命令；退出码非成功 | 资源清理 |
| STOPPING | exit、Ctrl+C、单命令完成 | 停止接受新操作，释放在途资源 | 所有本地资源已关闭 |
| STOPPED | 本地清理结束 | 进程终止 | 无 |

远端 RPC 失败通常是一次命令失败，不自动导致交互式 CLI 进程 FAILED；远端异步操作不会被 CLI 退出自动取消。

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["启动 CLI 进程"]) --> B["加载仅本地必需的 cli.yaml 与环境"]
    B --> C["注册命令并解析 Shell/argv"]
    C --> D{"入口是否合法？"}
    D -->|否| X["输出参数错误，释放资源并退出"]
    D -->|是| E{"Shell 还是一次性命令？"}
    E -->|Shell| F["进入 READY 并读取下一命令"]
    E -->|一次性| G["校验参数及目标的必要权限"]
    F --> G
    G --> H{"命令需要远程依赖？"}
    H -->|是| I["仅针对目标建立受限 Channel 或 Docker 连接"]
    H -->|否| J["本地操作或 help"]
    I --> K["执行单次命令并报告结果"]
    J --> K
    K --> L{"Shell 仍在运行？"}
    L -->|是| F
    L -->|否| M(["转入退出流程"])
```

<p class="figure-caption">图 4-2 CLI 启动及命令入口流程</p>

### 4.2.2 退出流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["单命令结束、Shell exit 或 Ctrl+C"]) --> B["进入 STOPPING，停止接收新命令"]
    B --> C["取消本地等待与 Watch/Streaming 流"]
    C --> D["有界等待和清理在途本地任务"]
    D --> E["关闭 gRPC Channel、Docker 会话和临时文件"]
    E --> F["保留必要的原子输出文件与结果记录"]
    F --> G(["STOPPED：按结果退出码退出"])
```

<p class="figure-caption">图 4-3 CLI 退出及资源关闭流程</p>

退出不推断远端非幂等任务已停止；已受理但未确认完成的结果标记 UNKNOWN。导出文件写入失败应清理临时文件而保留原目标文件。

## 4.3 运行时执行单元与任务映射

CLI 命令执行的线程/协程以实际实现确定；下图是**设计目标执行结构**，除主线程外的异步执行单元只有在实际实现选用 asyncio 时存在，不为满足示例而创建多线程。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    subgraph PROC["P0 CLI OS 进程"]
        direction TB
        subgraph MAIN["主线程 T0"]
            E["P1 CommandEntry：Shell/argv 和生命周期"]
            F["P6 Presentation：输出与退出码"]
            subgraph LOOP["asyncio Event Loop（采用异步客户端时）"]
                direction LR
                C1["C1 RPC/Watch：P2"]
                C2["C2 Docker/Config RPC：P3、P5"]
                C3["C3 有界网络探测：P4"]
            end
        end
        subgraph WORK["可选工作线程/受控子进程"]
            W["阻塞文件 I/O/ICMP 适配，不承载独立业务 Service"]
        end
    end
    C3 -.->|"有界委托（仅必要时）"| W
```

<p class="figure-caption">图 4-4 CLI 进程、线程/协程与逻辑组件任务映射</p>

<p class="table-caption">表 4-2 运行时执行单元与任务映射</p>

| 执行单元 | 所属与类型 | 承载逻辑组件 | 触发/资源归属 |
|---|---|---|---|
| P0 CLI | OS 独立进程 | P1～P6 | Shell 或单条 argv |
| T0 主线程 | P0 内主线程 | P1、P6 | 命令入口、终端和退出 |
| C1 RPC/Watch | T0 的可选异步任务 | P2 | RPC 请求/Streaming、Channel 与流 |
| C2 部署/配置管理 | T0 的可选异步任务 | P3、P5 | Docker/Configuration 连接及结果 |
| C3 网络探测 | T0 的可选异步任务 | P4 | 授权 CIDR、并发探测和取消 |
| 可选 I/O Worker | P0 内线程/受控子进程 | P4/P5 的阻塞适配 | 超时与子进程清理归当前命令 |

若实现采用完全同步命令处理，则 C1～C3 映射到 T0 的同步调用，不保留虚构事件循环。Channel、Stream、临时文件均按单次命令或 Shell 会话明确所有权。

## 4.4 并发、同步与调度

CLI 不运行周期控制任务；并发只来自并行目标、Watch 消费、外部 RPC 和本地网络探测。受管目标启动前必须依据实际容器状态进行差量选择；结果与资源均按命令作用域隔离。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor U as 操作员
    participant C as T0 命令入口
    participant R as C1 RPC/Watch
    participant N as C3 网络探测
    participant S as 目标 Service
    U->>C: 提交 call / Watch<br/>/ 网络诊断命令
    C->>C: 解析服务 ID<br/>与受控目标
    alt gRPC 一次性调用
        C->>R: 设置 deadline，<br/>建立受限连接
        R->>S: 真实 RPC
        S-->>R: 业务响应或错误
        R-->>C: 原始结果（包括<br/>UNKNOWN）
    else Watch 订阅
        C->>R: 建立有界流式订阅
        loop 直到中断或服务端终止
            S-->>R: 原始 WatchFrame /Gap
            R-->>C: 逐帧有界输出
        end
    else 本地探测
        C->>N: 有界目标与并发参数
        N-->>C: 每目标结果
    end
    U->>C: Ctrl+C 或命令完成
    C->>R: 若存在，取消本地等<br/>待/流并关闭<br/>Channel
    C->>N: 若存在，取消并回收<br/>本地探测任务
```

<p class="figure-caption">图 4-5 CLI 命令并发、流式消费及取消</p>

<p class="table-caption">表 4-3 同步、资源竞争和不变量</p>

| 并发/资源 | 协调与所有者 | 不变量及证据 |
|---|---|---|
| 多受管容器操作 | P3，目标级前后状态核对 | 仅显式受管目标操作；部分失败逐项目报告 |
| RPC 连接与取消 | P2，请求/流作用域 | UNKNOWN 不自动重试非幂等请求；取消本地流不推断远端停止 |
| Watch 帧和终端背压 | P2/P6，有界结果缓冲 | Gap/断流真实呈现，不借轮询伪造历史 |
| 多目标网络探测 | P4/Core，有界并发 | 不越界、不无限展开 CIDR、可取消 |
| Shell 连续命令 | P1/P6，会话串行分派 | 前一命令失败不使 Shell 整体 FAILED |
| 本地文件写入和恢复 | P5，临时文件/操作上下文 | 不覆盖旧文件直至完成；Configuration Restore 不隐式 Reload |

## 4.5 资源管理与故障恢复

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["命令出错、超时或 Ctrl+C"] --> B["停止本命令新任务和流输出"]
    B --> C{"存在远端非幂等副作用且结果未知？"}
    C -->|是| D["记录 UNKNOWN、request ID 与核查方式；不重发"]
    C -->|否| E["保留明确成功/失败/取消结果"]
    D --> F["关闭当前 Channel、Stream、Socket、子进程"]
    E --> F
    F --> G{"Shell 会话继续？"}
    G -->|是| H["READY：处理下一条命令"]
    G -->|否| I["STOPPED：按结果码退出"]
```

<p class="figure-caption">图 4-6 CLI 错误后资源释放与恢复</p>

<p class="table-caption">表 4-4 受管资源、释放者与异常安全</p>

| 资源 | 唯一所有者 | 退出/错误边界 |
|---|---|---|
| gRPC Channel/Watch 流 | P2 | 停订阅与在途等待，关闭连接，不调用远端生产任务停止接口 |
| Docker 会话 | P3 | 已知目标操作明确完成/失败，连接安全回收 |
| Configuration 导出文件 | P5 | 临时文件校验后原子替换，失败保留旧文件 |
| 网络 Socket/探测子进程 | P4 | 并发、时限与取消均有界 |
| Shell 及终端呈现 | P1/P6 | 单命令失败不污染下一命令，退出码可判定 |

# 5. 开发视图

## 5.1 工程目录结构

部署仅按单管理机操作多个受信引擎的范围申请资格。不同管理机控制同一引擎须另证引擎侧互斥，本机文件锁不能作为该项凭证。

main 仅负责命令组注册、交互分派和退出。服务操作由 `service_commands` 处理，部署命令由 `deployment_commands` 解析选项并翻译部署库异常。配置装配与命令执行分离，部署库不依赖终端配置。

命令层解析选择、确认和退出状态。部署参数由调用方转换，部署库不得反向读取 CLI 配置。Watch 中断在背压和远端已结束时仍需验证退出码、资源释放和显式恢复。命令验收按 TC 分别记录，不能用订阅结果替代诊断覆盖。

采用命令模式。部署操作只调用共享库的公共接口。Watch 临时接管主线程中断信号，退出恢复原处理器。中断应取消远端订阅，退出码为 130。单端点测试不能替代 TC-06 全部验收。

CLI 是命令行客户端，采用入口、业务操作和出站适配的简单职责划分，不创建空泛 Domain 或 Adapter 层。以下为目标工程职责结构；每个文件必须有需求和验收责任。

```text
src/cli/
├── __init__.py
├── __main__.py
├── configuration_commands.py
├── deployment_commands.py
├── deployment_config.py
├── main.py
├── network_commands.py
├── rpc_commands.py
├── rpc_reflection.py
└── service_commands.py
```

命令入口负责解析和路由；统一 gRPC Client 负责认证、方法解析、编解码、超时及取消。CLI 自身独立 Bootstrap 由 CLI 加载，不依赖 Core 的 YAML 读写和配置比较 API。网络探测只复用正式 Core 设计规定的诊断能力，不导入业务服务内部实现。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 CLI 开发组件与验证责任</p>

| 代码职责 | DFD 过程 | 必须实现 | 验证用例 |
|---|---|---|---|
| `__main__.py` / `main.py` | P1 | argv 与 Shell 入口和命令路由 | UC-01 |
| `deployment_config.py` / `configuration_commands.py` | P3、P5 | 受管容器、配置文件操作 | UC-02 |
| `rpc_commands.py` | P2 | 真实 Descriptor / 匹配 Stub、统一 Unary/Streaming 调用及鉴权 | UC-03～05、07 |
| `rpc_commands.py` | P1 | 会话及通道/任务资源生命周期 | UC-01、07 |
| `network_commands.py` | P4 | CIDR 约束、Core 网络诊断调用、取消 | UC-06 |
| `main.py` | P6 | 结果输出、退出码与状态保真 | UC-01～07 |
| `src/contracts`、Core | P2、P4 | 仅复用正式生成契约及诊断能力，不改变接口设计权威 | UC-03～06 |

## 5.3 静态依赖方向与端口实现

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    CLI["src/cli"] --> Contracts["src/contracts"]
    CLI --> Common["src/core：正式网络诊断和基础能力"]
    Collector["src/collector"] --> Contracts
    Commander["src/commander"] --> Contracts
    Sink["src/sink_service"] --> Contracts
    Gateway["src/industrial_gateway"] --> Contracts
    Generator["src/data_generator"] --> Contracts
```

<p class="figure-caption">图 5-1 CLI 与各服务的契约依赖图</p>

<p class="table-caption">表 5-2 模块与职责</p>

| 模块 | 责任 | 禁止依赖 |
|---|---|---|
| `cli` | 命令编排、结果展示、Contracts gRPC Client、Core 通用能力适配 | Service 内部数据库、工业协议 Driver 和重复通用算法 |
| `contracts` | Proto 消息、Service 定义及生成代码的唯一源 | 具体服务业务实现 |
| `core` | 正式 Core 设计的诊断、工业协议和基础能力；不承担 CLI YAML 与通用文件 Diff | CLI 交互状态和业务配置权威 |
| 各 Service | 业务/诊断执行及 gRPC Server 实现 | CLI 命令分派 |

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-3 执行单元—源码组件—用例及验证责任</p>

| 运行时责任（第 4 章） | 开发组件 | 主要用例/测试 |
|---|---|---|
| P0/T0 命令进程、状态与退出 | `__main__.py`、`main.py` | UC-01/TC-01 |
| C1/P2 通用 RPC/Watch | `rpc_commands.py`、正式生成契约 | UC-03～05、UC-07 / TC-03～05、TC-07 |
| C2/P3 受管容器 | `deployment_config.py`、`deployment.service` | UC-02/TC-02 |
| C2/P5 Configuration 管理 | `configuration_commands.py`、`rpc_commands.py` | UC-02/TC-02 |
| C3/P4 网络诊断 | `network_commands.py`、Core 诊断 | UC-06/TC-06 |
| T0/P6 结果呈现与文件 | `main.py` | UC-01、UC-07 / TC-01、TC-07 |

第 4 章是进程生命周期的唯一权威。本章只描述源码执行责任；CLI 生命周期状态机及启动、关闭流程以第 4.1～4.2 节为准，不在开发视图重复定义。

## 5.5 裁剪与一致性要求

本节按正式 Core 设计和 CLI 需求界定复用范围。

<p class="table-caption">表 5-4 Core 复用判定矩阵</p>

| CLI 功能 | 正式设计责任 | 实现与验收边界 |
|---|---|---|
| 本地 ICMP/TCP 与受控网段探测 | Core 只读网络诊断；CLI 负责范围及并发限制 | 调用正式 Core 公开的诊断 API，限制规模/超时，取消释放资源 |
| 远程服务诊断 | 目标业务 Service 的 Common.Diagnose | 统一 gRPC 代理，不创建工业协议 Driver |
| gRPC 发现、调用及 Watch | Common 与各模块正式接口设计 | 用匹配设计的生成契约及真实注册能力验证，不以源码反推需求 |
| CLI 独立 Bootstrap | CLI 自身入口校验 | 不调用 Core 的 YAML 读写与配置 Diff |
| Configuration 文件维护 | Configuration 正式数据库管理 RPC | 整库文件安全传输，禁止直接读取源表 |

接口、部署或命令变更必须同步核对 UC/SC、TC 及调用方；不得保留没有原始需求的文件比较功能及兼容入口。

# 6. 物理视图（部署视图）

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    subgraph OperatorHost["运维主机"]
        CLI["CLI 进程"]
        Config["cli.yaml"]
        Local["本地差异比较输入"]
        CLI --- Config
        CLI --- Local
    end
    CLI -->|通用 gRPC 代理| Collector["Collector"]
    CLI -->|内部 gRPC| Commander["Commander"]
    CLI -->|内部 gRPC| Sink["Sink Service"]
    CLI -->|内部 gRPC| Gateway["Industrial<br/>Gateway"]
    CLI --> DG["Data Generator"]
    CLI --> EMS["EnergyManager"]
    CLI --> EE["EnergyEvaluator"]
    CLI --> Storage["Storage Service"]
    CLI --> ConfigSvc["Configuration<br/>Service"]
    CLI --> PM["进程/容器管理器"]
    CLI --> Network["本地网络探测目标"]
    Collector --> Field["现场设备"]
```

<p class="figure-caption">图 6-1 CLI 与 Service 部署及通信边界</p>

<p class="table-caption">表 6-1 部署与故障边界</p>

| 类别 | 要求 | 故障影响 |
|---|---|---|
| CLI 主机 | 支持 Python 环境、gRPC 与本地文件访问 | CLI 自身不可用 |
| CLI 配置 | 自身 Endpoint/受控令牌/终端默认值 | 仅影响相关目标连接；帮助与本地探测可继续 |
| Service 网络 | CLI 到 Service gRPC 可达 | 对应远程命令不可用，不影响其他目标 |
| 进程管理器 | 按部署方式支持启停操作 | 仅 UR-02 不可用 |
| 本地网络探测 | 探测从 CLI 主机发出 | 结果不能代替 Collector 所在环境视角 |
| Service 内部配置 | 各模块的生效配置与快照归模块/Configuration 维护 | CLI 不读写私有配置目录；帮助和本地工具不依赖业务模块在线 |

## 6.1 部署拓扑及网络依赖

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  U["运维"] --> CLI["CLI 容器"]
  CLI -->|"Docker API/Compose 业务操作"| D["Docker Engine"]
  D --> B["业务 Service 容器"]
  CLI -->|"DatabaseInfo / Export / Restore"| C["Configuration 容器（独立）"]
  CLI -->|"Common RPC / 公开专属 RPC"| B
  B -->|"GetServiceRuntimeConfig"| C
```

<p class="figure-caption">图 6-2 CLI 管理与配置访问边界</p>

全部 wind-hub 容器使用同一个 OCI 镜像版本，按 ENTRYPOINT 选择角色；唯一权威 `deploy/compose.yaml` 列出全部角色，由服务名选择和注释裁剪。

Configuration 独立 Docker project，业务模块可由手动 Docker/Compose 或 CLI 启动，两个方式传相同的 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`、网络与卷。

不同管理员不可并发编辑同一 Docker project。CLI 与业务容器使用相同的固定 Configuration 访问 hostname `configuration`，默认 TCP 端口 50051；

部署确保独立 Configuration Project 在共享管理网络内注册唯一名称。CLI 不从尚未连接的数据库 View 获取自身引导 Endpoint，也不使用容器 IP 硬编码。

## 6.2 配置、资源和故障域

`deploy up --all` 表示**唯一 Compose 文件中实际定义且未被注释的所有业务 Service 实例**，排除 Configuration、CLI 自身和基础设施；可选仿真容器通过注释裁剪或由运维显式选择；不能根据 Farm/Service/Task enabled 任意创建或删除容器。有效 enabled 决定容器启动后业务 Task 是否运行，Docker Running、任务 READY、配置 enabled 三类状态分开显示。

Service 选择必须以当前 Compose 中的 Service ID/角色和 Configuration 已存在资源匹配；

拒绝未知身份或 Compose 名称冲突。CLI 对所选服务先运行 `docker compose config --quiet`，解析完整 Compose 环境参数，检查共享管理网络中 `configuration` 的唯一 DNS 解析、网络可达及 Configuration READY，并核实每个 `SERVICE_ID` 对应现行类型化 `GetServiceRuntimeConfig`；

网络、镜像和卷的实际创建或连接由 Docker/Compose 执行，并据真实运行结果报告失败。CLI `deploy down` 只清理同一业务 Project 的受管容器，不删除独立 Configuration 容器或 SQLite 卷，也不删除 external 中间件。

# 7. 对外接口与通信契约

**标准交付操作。** CLI 和 Web 共用生产服务的模板解析、预览、校验、应用与回读规则。无界面部署允许从标准型号、数量及地址清单生成项目配置并导出脱敏差异。预览不写运行环境，失败须返回受影响的设备或点和明确原因。不得调用测试夹具补全配置。

## 7.1 接口分类与责任

CLI 不提供入站 gRPC Service，也不定义独立 Proto 契约。本章无需要另行定义的专用接口。命令接口的功能、输入、输出、鉴权和异常要求见第 1 章；

出站通信对象、调用边界与数据流见第 3、6 章；Common 与模块专用 RPC 共用调用机制，客户端连接、方法发现、错误映射和流式代理见第 8 章。所有对端业务字段及服务端语义以对应模块的正式接口设计为准。

## 7.3 公共接口实现和错误映射

CLI 按 GetServiceInfo 的运行实例刷新 GetCapabilities，以 Descriptor 解析参数。

Common 九项方法仅作为客户端调用。Commander.GetTaskState 与 SetTaskState 按任务授权，Storage.QueryControl、QueryCoverage 为只读。

权限错误不回显受限负载，超时标记未决并输出原请求标识。Watch 缺口明示并释放流，禁止透明重放写入。

## 7.4 控制时序查询

提供只读控制时序查询，要求明确风场、设备和查询时间范围。保留原纳秒时标、身份、缺口及游标，禁止由历史查询触发命令或恢复。

## 7.5 运行记录管理

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 7-1 运行记录管理</p>

| Input | Output |
|---|---|
| 操作员提供任务、动作、时间区间、模块及记录身份 | 状态、积压、最近异常和按原布局还原的结果 |

按调用执行，查询与导出只读，变更须有管理授权。未知身份报错，禁止猜测映射。

## 7.6 命令执行与结果解释

<p class="table-caption">表 7-2 命令执行与结果解释</p>

| 入口 | 执行边界 | 输出判读 |
| --- | --- | --- |
| 服务查询 | 按服务身份选择公共或专用方法 | 空结果、无权限和不可达分别展示 |
| 部署操作 | 由 Deployment 校验项目归属与计划 | 展示逐项结果，未知操作不得自动重发 |
| 设备操作 | 核对控制权、通道与请求身份 | 受理、协议结果与独立反馈分列 |
| 时序与记录查询 | 限定风场、时间及授权对象 | 缺失显示缺口，禁止推断执行成功 |

# 8. 专题技术设计

本章只规定 CLI 特有的命令模型、客户端通信适配、结果呈现与本地诊断机制。远程 RPC 的字段、消息、错误枚举及服务端业务规则以 Common 接口设计和对应模块正式设计书为权威；

`src/contracts/*.proto` 仅为实现载体。CLI 仅提供出站接口，具体发现和调用机制见第 8.2～8.3 节；第 7 章规定出站边界。

## 8.1 命令模型与交互方式

各 UR 的命令、功能、一次性调用用法及交互式行为，以第 1.1 节各命令表为**唯一规范性清单**。本节只定义统一命令解析、模式切换、参数与确认机制，不重复建立命令树规范。命令可用性取决于正式 RPC 契约及已实现能力，未发布的专用接口不得通过 CLI 伪造。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A["Shell 交互输入"] --> C["统一命令解析与业务执行器"]
    B["一次性 argv"] --> C
    C --> D{"是否需要交互选择?"}
    D -->|Shell 且无显式目标| E["发现目标、展示选项、确认"]
    D -->|参数已完整| F["校验参数、身份及权限"]
    D -->|一次性缺少目标| X["参数错误，不等待 stdin"]
    E --> F
    F --> G["本地操作或远程 Service RPC"]
    G --> H["统一结构化结果与退出码"]
    H --> I["Shell 呈现并继续"]
    H --> J["一次性输出并退出"]
```

<p class="figure-caption">图 8-1 交互式与一次性命令共用执行器</p>

### 8.1.1 Compose 差量启动执行策略

CLI 先通过 `docker compose config --services` 发现 Compose 声明的服务，再按受管业务范围过滤；

根据运行态划分已运行、未运行及未知目标。执行器只对确认未运行且依赖满足的集合调用 Compose；已运行目标不得因本次 `up` 被隐式重建/重启。

使用 `--no-deps` 等调用选项前必须确认依赖已经满足，不能以隐式扩大操作集代替依赖检查。并发操作可能使前置快照失效，执行后重新查询实际状态。

统一返回服务名、启动前状态、操作结果、启动后状态及独立的业务 READY 状态。交互模式和一次性模式使用同一执行器、同一结果数据结构，仅目标选择与显示方式不同。

## 8.2 客户端 RPC 适配与方法发现

<p class="table-caption">表 8-1 统一 gRPC 调用与能力发现</p>

| 调用类型 | CLI 入口 | 契约权威 |
|---|---|---|
| Common 九项 RPC | `call <service_id> <Common 方法短名>`；`service` 为可选别名 | `Common_接口设计.md`；模块决定各自业务内容 |
| 模块专属 RPC | `call <service_id> <方法短名> --request/--request-file`，重名时完整限定 | 模块正式设计契约；实际注册 Descriptor 仅证明运行时可调用性 |
| 接口目录和参数说明 | `interfaces <service_id> [method]` | `GetCapabilities`、gRPC Reflection、服务发布的说明元数据 |
| Configuration 数据库文件 | `config info/export/restore` | Configuration 专用数据库 RPC，保留文件安全检查 |
| 本地网络探测 | `net scan/tcp/industrial` | Core 技术 API |

Common 和专属 RPC 使用**相同的通用调用器**；方法短名只在当前 `service_id` 下查找，不跨服务实例搜索，同名歧义不自动选择。

CLI 不持有各业务模块 RPC 的专用调用器，不编造业务 Request/Response 字段。完整限定名的形式为 `<package>.<Service>/<Method>`；

同名短方法匹配必须仅在选定目标服务的实际注册方法中进行，客户端不得自行猜测或自动回退为别的方法。请求以发布的 Protobuf JSON 语义解析，处理 `Any`、`oneof`、枚举、`optional`、Timestamp 与字节类型；

返回的业务内容不由 CLI 定义。若远端方法未实现或未注册，必须明确报告；未启用 Reflection 时允许按已确认契约版本匹配的正式生成 Stub 发出请求，以远端 `UNIMPLEMENTED` 等实际状态作最终判据，不能使用过时 Stub 或私有接口替代。

**接口发现与说明的确定边界。** 标准 gRPC Reflection 提供实际注册的方法签名、输入输出消息结构和字段类型；

不保证业务功能说明、合法域、必填性或中文描述。CLI 的 `interfaces` 正式最低契约为准确显示方法、消息字段、类型、重复/可选/oneof/流模式和来源标识；

业务描述仅在目标服务明确发布且可信时显示，缺失统一显示 `NOT_DOCUMENTED`，不能猜测或伪造。无 Reflection 时允许使用与目标已确认契约版本匹配的本地正式 Descriptor，并明确标记 `LOCAL_CONTRACT`；

远端是否实现仍以实际 RPC 结果为准。`interfaces` 不要求所有模块额外定义一套说明元数据协议，后续扩展描述能力须先统一契约，但不构成当前结构化发现或通用代理的阻断。

## 8.3 客户端连接、认证与错误语义

<p class="table-caption">表 8-2 客户端通信约束</p>

| 项目 | 规则 |
|---|---|
| 连接 | Configuration 经固定 `configuration` 名称解析，DNS/连接失败使用有界超时和退避；不能把旧解析 IP 固化备用；其他业务服务按其正式 Endpoint，Channel 创建、复用和关闭归所属执行上下文 |
| 认证 | 承载正式 Bearer/服务专用管理凭据；不得输出令牌或把令牌拼入日志、命令历史 |
| deadline | 每次 Unary RPC 设置有界期限；区分连接失败、服务拒绝和业务结果 |
| 取消 | Ctrl+C 取消本地 Unary 等待、Server Streaming 接收或专用文件流；不得据此推断服务端业务操作已终止或导入已回滚 |
| 分页 | 使用正式 page_size/page_token/next_page_token；空结果不等于失败 |
| 结果 | 未确认的业务副作用标记 UNKNOWN；返回 `command_id` 不等于执行完成 |
| 能力缺失 | 接口 UNIMPLEMENTED 返回 UNSUPPORTED；禁止绕行到服务私有存储或工业协议 |

Collector 等模块对管理类 RPC 的额外凭据要求遵循正式服务端鉴权契约；CLI 不将操作员显示用身份代替认证主体。服务端应承担所有权限裁决。

## 8.4 整库恢复、显式 Reload 与部署操作

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择完整 SQLite 文件"] --> B["上传到 Configuration RestoreDatabase"]
    B --> C{"隔离校验并安全替换成功?"}
    C -->|否| D["保留旧运行库，返回失败及原因"]
    C -->|是| E["报告运行库恢复成功"]
    E --> F{"用户是否另行显式 Reload?"}
    F -->|否| G["不通知业务服务"]
    F -->|是| H["按指定业务服务调用 ReloadConfig"]
    H --> I["分别查询与报告实际生效状态"]
```

<p class="figure-caption">图 8-2 整库恢复与显式加载处理</p>

数据库维护以完整 SQLite 文件的 `GetDatabaseInfo`、`ExportDatabase`、`RestoreDatabase` 为主，不提供 CLI 资源级 CRUD 或独立 `config check`。

完整性、版本、外键及文件大小/摘要由 Configuration 在启动或 Restore 时强制校验；`config info` 不等于本次执行完整校验。

CLI 不直接打开 Configuration 容器中的 SQLite 文件，也不覆盖仓库标准 Seed。整库恢复**不**自动通知业务 Service 或触发 Reload；

明确调用目标服务后还需分别核对实际配置生效结果。业务 Compose 的校验、目标选择和 Docker 操作遵循第 6 章；Configuration 容器由独立运维管理。

## 8.5 专属 RPC 代理的业务边界

Collector 的主动读取、Commander 控制及结果查询、Gateway 租约和变量写入、EnergyManager 遥控遥调、Storage 历史查询等都是模块专属方法。

CLI 通过 `interfaces` 查询实际注册方法及参数，通过 `call <service_id> <短方法名>` 单次透传；

只有方法名冲突才使用完全限定名。不能把多个专属 RPC 自动编排成所谓统一业务命令（例如自动申请租约、写入、释放），也不能把受理反馈解释为设备已执行。

需要多步业务事务时，调用方应显式执行合法方法，或由业务模块提供原子业务 RPC。

**评价与试验。** energy-evaluator 是可选业务角色。通过正式服务发现与生成的描述符列出公共九项及 EE 专用方法，继续使用 interfaces 与 call。

以 ListEvents、GetEvent、GetStatistics 查询台账，StartReplay 受理重算，DeleteResults 受理范围删除。

ListOperations 查询队列，GetOperation 按操作 ID 或方法及原请求 ID 查证。回执未知时禁止换标识重发。

CancelOperation 取消未提交部分，取消删除须指定 --cancel-delete。SetTaskState、GetTaskState 仅作用于已配置任务。

启动、停止任务前核对角色、READY 和许可。查询权限不得推导出任务变更、删除或试验权限。

EnergyManager 的 StartTrial、AbortTrial、GetTrial 和 ListTrialRounds 分开鉴权。

启动明确指定已发布方案、风场、对象、配置摘要、有效期限及原始请求 ID。未确认结果按该 ID 查询，禁止作为新请求重试。中止不依赖 EE、历史存储或正常启动条件。

观察时分别订阅 `energy_manager.device_control` 和 `energy_manager.control_execution`，按周期与请求关联，缺少命令发送证据时输出缺失原因。

**部署边界。** CLI 与 Web Server 调用同一 Deployment 能力，管理入口独立于业务项目。部署计划只读，deploy up 才表达启动意图。

EE 启动需核对业务值 Kafka 来源和独占卷；管理入口、独立 Configuration 和外部中间件不随业务批量命令启停。

Web 项目工作库不作为 CLI 默认配置源。整库维护仍走配置服务备份与恢复，恢复后显式通知并核对 Hash。

## 8.6 统一结果呈现与数据保真

根据实际返回的 Protobuf Descriptor 进行 JSON/table 通用格式化，保留嵌套数据、枚举、字段存在性、时间戳、质量、分页、业务错误与执行状态。展示方式不得改变类型化业务值，不将缺失值填零，不自动将不同模块数据合并为统一结构。

## 8.7 Watch 与流式代理

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor U as 操作员
    participant CLI as CLI 通用流代理
    participant S as 业务 Service
    U->>CLI: service service_id watch (Topic/Filter)
    CLI->>S: CommonService.Watch
    loop 远端按业务周期或事件推送
        S-->>CLI: WatchFrame(data/gap)
        CLI-->>U: 逐帧解码、显示及可选输出
    end
    U->>CLI: Ctrl+C
    CLI->>S: 取消订阅流
    CLI-->>U: 本地退出，无历史重放或额外采集
```

<p class="figure-caption">图 8-3 CLI Watch 实时流代理</p>

`Watch` 不再由 CLI 主动周期轮询 `ReadPoints` 模拟。服务端决定数据产生与推送周期；CLI 逐帧接收并维持流的有界资源占用。若专属方法另有 Server Streaming，`call` 依正式 Descriptor 逐帧读取；Configuration `ExportDatabase` 是 Server Streaming，`RestoreDatabase` 是 Client Streaming，均由受控文件命令支持完整文件 Header/Chunk、大小/摘要及错误恢复。通用 `call` 不把 Client Streaming / Bidi Streaming 偷换成 Unary 或单次 JSON 调用。

## 8.8 远程诊断与本地网络探测

远程服务诊断通过统一 `service <service_id> diagnose` 代理调用；诊断目标、阶段、证据及结果由目标模块规定。CLI 不编造跨服务因果诊断结论，必要的跨模块诊断应由业务模块发布专用 RPC。

本地 `net scan`、`net industrial`、`net tcp` 分别执行网段探测、常用工业 TCP 端口探测、指定 IP/端口连接检查。

复用 Core 的 `ping_probe/ping_host`、`scan_ports`、`tcp_probe` 等公开原语。

CIDR 展开、目标数限制、输出整理由 CLI 承担；端口拒绝、超时、ICMP 无响应必须区分。探测范围需明确授权并保持有限并发；

不得把探测当作 PLC 读写。 net health 只检查管理员逐项登记给当前 UID 的服务，去重后最多 32 项，并发 1 至 4，单项超时不超过 5 秒。此项单独记录，不能替代 TC-06 其他分支。

## 8.9 统一结果、错误与安全输出

<p class="table-caption">表 8-3 统一命令结果字段</p>

| 字段 | 说明 |
|---|---|
| command | 实际执行命令标识 |
| status | SUCCESS、FAILURE、PARTIAL、UNKNOWN 等本地汇总语义 |
| code | 机器可处理的错误/结果类别 |
| message | 面向操作者的简明说明 |
| timestamp / duration | CLI 结果时间和本地执行耗时 |
| data | 按正式业务契约解码的数据 |
| warnings | 缺测、部分执行、过期、权威确认缺失等警告 |

<p class="table-caption">表 8-4 退出码约定</p>

| 退出码 | 语义 |
|---|---|
| 0 | 目标操作或查询已按其可观察契约成功完成 |
| 2 | 参数、权限或本地前置条件不满足 |
| 3 | 远端不可达、超时、未实现或未知结果 |
| 4 | 部分成功、结果不完整或需要人工后续确认 |
| 130 | 用户中断单次命令 |

业务 Service 自身返回的详细状态必须保留，不能由上述简化退出码反向解释实际业务执行情况。JSON 和 table 使用相同结果对象。文件导出应先写临时文件并校验后原子替换；异常时保留旧文件。敏感值在所有输出通道脱敏。

## 8.10 运行状态与故障恢复

<p class="table-caption">表 8-5 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 校验调用目标、身份、参数与超时，查询和写入分开。 |
| 正常运行 | 输出真实阶段和操作身份，机器输出与人读输出语义一致。 |
| 依赖异常与恢复 | 只读查询可有限重连，写超时先查询，未知不返回成功。 |
| 过载与限流 | 限制 Watch 缓冲，断档明确提示并重新获取快照。 |
| 停止与中断 | 中断时取消本地订阅并返回规定退出码，不隐式停止远端业务。 |
| 重启与重放 | 新会话按操作身份查询，禁止自动重发上次命令。 |
| 配置切换 | 使用统一部署与配置入口，比较期望摘要和实际摘要。 |
| 观测与人工处置 | 报告故障模块、阶段和可查询标识，不输出密钥，冲突提示只读核对。 |
| 故障验证 | 中断 Watch 和发布请求，核对退出码、订阅清理及真实操作次数。 |

**实现取舍。** 删除重复部署逻辑和普通遥测人工放行入口，保留历史证据只读核查。

# 9. 配置设计

## 9.1 Service 配置

CLI 使用受控的部署引导配置或明确的环境覆盖来获得目标 Endpoint、凭据引用、连接超时和输出默认值。CLI 自身配置与由 Configuration 持有的业务资源严格分离；不得在本地创建业务配置的另一份权威。正式配置字段及类型必须与部署规范、CLI 实际加载器一致。

<p class="table-caption">表 9-1 CLI 引导配置及运行参数</p>

| 参数 | 类型及单位 | 合法值及默认 | 使用条件与生效方式 |
|---|---|---|---|
| `configuration_endpoint` | string / Endpoint | hostname 固定为 `configuration`，默认地址 `configuration:50051`；不接受 IP 字面量，端口变更时统一更新 | CLI 进程启动加载；失联时按 hostname 重新解析、连接 |
| `service_targets` | map / — | 合法 Service ID→Endpoint；默认空 | 命令选取及验证时生效 |
| `auth_token_ref` | string / — | 受控凭据引用；无默认 | 每次认证时生效，禁止明文显示 |
| `rpc_timeout` | duration / s | 有限正数；由部署引导显式设默认 | 单次 Unary RPC 生效 |
| `output_format` | enum / — | table 或 json；默认 table | 每次输出生效 |
| `compose_file` | path / — | 固定 deploy/compose.yaml | 部署命令生效 |
| `compose_project` | string / — | 合法非空业务 Project；无默认 | 部署命令生效，不得指向 Configuration |
| `watch_min_emit_interval_ms` | integer / ms | 非负；默认 0 | WatchRequest 单次订阅生效 |
| `output_path` | path / — | 合法可写路径；无默认 | 当次导出生效 |

## 9.2 业务配置

CLI 启动仅加载必要的引导参数，帮助及本地探测不依赖 Configuration。业务配置通过整库 RestoreDatabase 替换运行库，导入过程由 Configuration 校验；

各业务 Service 的配置生效由显式 ReloadConfig 及 GetConfig 等状态接口确认。实现必须遵守正式 Common 契约，不允许以旧 Proto 或私有消息替代冻结契约。

## 9.3 配置模型与完整性

每个 Endpoint 必须能关联到明确的目标身份；缺失凭据、非法超时、未知服务或与 Compose 不一致的 `SERVICE_ID` 须拒绝相关业务操作。

CLI 不修改各模块本地快照或直接读写 Configuration 的 SQLite；数据库整库导出与恢复依赖 Configuration 的正式受控 RPC。

Data Generator、Sink 和工业网关的业务资源均以其所属模块或 Configuration 为权威。

# 10. 测试与验收

本章遵守《软件设计模板.md》需求—用例—测试与验收规则；按第2章完整 UC 组织独立 TC；保留独立 TC 编号，不按每个异常机械拆分 TC。

不同协议/模式/异常作为同一 UC 的参数化工况，测试实施方式及 Fixture 由独立测试负责。设计阶段不预填实际执行状态；

独立测试按证据填写 PASS/FAIL/BLOCKED/NOT_RUN，不把设计覆盖视为测试通过。

## 10.1 测试范围与环境

**模块独立验收（本章 TC 的默认且强制归属）**：真实 CLI 命令入口、参数解析、鉴权判定及部署命令构造；受管 Docker/Compose 的本地操作语义使用受控隔离环境验证；

Configuration、Sink、Collector 等外部服务可用符合正式 gRPC 契约的替身，不要求同时启动全部业务服务。

涉及实际进程、容器生命周期与资源竞争的 CLI 自身职责，应以真实受管容器及独立观察验证。

**系统测试责任边界**：CLI 与 Configuration/具体业务模块之间的实际部署联动、跨多独立配置域/跨主机协调及完整系统交付，由专门的真实跨模块/部署验收承担；CLI 自身预检 TOCTOU、失效安全和权限不得转移责任。

**证据与门禁**：本模块 TC 覆盖第 1/2 章所列正常、边界、异常及恢复工况，按 `tests/cli/` 的 unit/module 范围执行；

形成 TC→pytest nodeid、Fixture/Mock 契约、真实依赖及观测证据映射。原 TC 中出现真实上下游**业务 Service** 联调步骤或端到端读回的，按本节责任划入 `tests/cross_module/` 或 `tests/e2e/`，不作为模块 PASS 的必要前置；

本模块生产逻辑、真实协议 Adapter 必测证据和资源安全判据不可裁剪。Module PASS 可进入下一模块开发，跨模块/E2E 按系统门禁单独裁决；NOT_RUN/SKIPPED/XFAIL 均不得冒充 PASS。

## 10.2 用例测试与验收

本节**每项完整 UC 对应一项独立 TC，包含正常、边界、异常、恢复工况的纵向验收表**，固定字段为：用例及关联需求、测试范围与环境、前置条件、工况与输入、执行与观测、验收判据、证据与结果。每张表涵盖关联需求的正常、边界、异常和恢复；详细条件引用第1章异常规则和第2章既有场景，不以单条 SC 的测试数量替代覆盖。

### 10.2.1 TC-01（UC-01） 进入 CLI 并执行命令

<p class="table-caption">表 10-1 UC-01 完整用例验收</p>

| 字段 | 测试设计与可判定条件 |
|---|---|
| 测试用例及关联需求 | **TC-01 / UC-01：进入 CLI 并执行命令**；UR-01、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 CLI 入口、受管 Docker/Compose、必要的 Configuration/目标业务 Service 和授权诊断环境；适用时分别在 `module`/`cross_module`/`e2e` 进行实际边界验证 |
| 前置条件 | 命令与用户输入确定、CLI 身份和目标已解析；由第1章及第9章的合法性规则准备真实输入 |
| 场景及工况输入 | 正常、边界：Shell/argv/help、合法与非法参数、未授权目标、取消与重复执行；异常：覆盖 UR01-E01、UR01-E02、UR01-E03、UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05（其触发与恢复条件以第1章/第2章为准）；恢复：解除注入后重新执行本用例完整流程 |
| 执行步骤与观测 | 1）运行 help、交互 Shell 和单次合法命令，比较输出语义；2）输入未知命令、非法参数及无授权身份，核查非零退出码与远端非法写入计数为零；3）取消进行中的远端调用，查 Channel 和子任务关闭；4）修复输入后再次调用，核对 Shell 可继续运行。 |
| 验收判据 | 一致的退出码和回显；拒绝时不发远端写入；Ctrl+C/退出后 Channel 和子任务收敛；对应 UR 的全部异常必须能观察到拒绝/隔离、零非法副作用及合法恢复，不以正常路径 PASS 代替异常 PASS |
| 验收证据与执行结果 | 终端输入输出/退出码、真实 RPC 请求/响应、配置数据库及容器状态、Watch 帧、取消与资源关闭；实际代码 SHA、环境、输入/输出及执行日志；实际结果按独立测试证据填写 |

### 10.2.2 TC-02（UC-02） 管理业务容器与服务配置

<p class="table-caption">表 10-2 UC-02 完整用例验收</p>

| 字段 | 测试设计与可判定条件 |
|---|---|
| 测试用例及关联需求 | **TC-02 / UC-02：管理业务容器与服务配置**；UR-01、UR-02、UR-03 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 CLI 入口、受管 Docker/Compose、必要的 Configuration/目标业务 Service 和授权诊断环境；适用时分别在 `module`/`cross_module`/`e2e` 进行实际边界验证 |
| 前置条件 | 命令与用户输入确定、CLI 身份和目标已解析；由第1章及第9章的合法性规则准备真实输入 |
| 场景及工况输入 | 正常、边界：运行中/已停止/不存在容器，指定目标与 --all；配置备份/恢复、坏库、部分失败、Reload；`configuration` DNS 不可达、服务重建更换 IP、重新解析恢复；异常：覆盖 UR01-E01、UR01-E02、UR01-E03、UR02-E01、UR02-E02、UR02-E03、UR02-E04、UR03-E01、UR03-E02、UR03-E03（其触发与恢复条件以第1章/第2章为准）；恢复：解除注入后重新执行本用例完整流程 |
| 执行步骤与观测 | 1）准备 A running、B exited、C absent，依次使用交互式、指定服务及 --all 差量部署；2）核对前后容器 ID、状态及真实业务 READY，确认 A 未重建；3）备份/恢复合法 SQLite，分别查 Configuration Hash 和目标服务 GetConfig，确认没有自动 Reload；4）注入坏库、权限不足、Docker 错误、部分成功，核对原库及非受管服务无变化；5）故障解除后显式 Reload 并核对四态及实际 Hash。 |
| 验收判据 | 差量启停，不重建已运行容器；配置服务始终通过 `configuration` 名称访问，DNS 故障无硬编码 IP 回退，更换 IP 后重新解析连接并校验 Hash；坏库不替换旧库；Restore 不自动 Reload；逐模块报告实际 Hash 和 READY；对应 UR 的全部异常必须能观察到拒绝/隔离、零非法副作用及合法恢复，不以正常路径 PASS 代替异常 PASS |
| 验收证据与执行结果 | 终端输入输出/退出码、真实 RPC 请求/响应、配置数据库及容器状态、Watch 帧、取消与资源关闭；实际代码 SHA、环境、输入/输出及执行日志；实际结果按独立测试证据填写 |

### 10.2.3 TC-03（UC-03） 查询真实 RPC 方法及参数

<p class="table-caption">表 10-3 UC-03 完整用例验收</p>

| 字段 | 测试设计与可判定条件 |
|---|---|
| 测试用例及关联需求 | **TC-03 / UC-03：查询真实 RPC 方法及参数**；UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 CLI 入口、受管 Docker/Compose、必要的 Configuration/目标业务 Service 和授权诊断环境；适用时分别在 `module`/`cross_module`/`e2e` 进行实际边界验证 |
| 前置条件 | 命令与用户输入确定、CLI 身份和目标已解析；由第1章及第9章的合法性规则准备真实输入 |
| 场景及工况输入 | 正常、边界：合法 Descriptor/Reflection、缺失说明、方法同名、接口未注册；异常：覆盖 UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05（其触发与恢复条件以第1章/第2章为准）；恢复：解除注入后重新执行本用例完整流程 |
| 执行步骤与观测 | 1）对真实服务查询 interfaces，收集实际方法/请求响应/流模式；2）对缺失说明元数据验证 `NOT_DOCUMENTED`；3）关闭 Reflection 后测试匹配与不匹配的本地正式 Descriptor，区分 `LOCAL_CONTRACT` 与 `DISCOVERY_UNAVAILABLE`；4）注入同名方法，确认 `AMBIGUOUS_METHOD`，再用完整名查询；5）恢复后与远端已注册 Descriptor 对比。 |
| 验收判据 | 列出实际调用模式、字段和类型；缺失元数据为 `NOT_DOCUMENTED`，不凭空推断；对应 UR 的全部异常必须能观察到拒绝/隔离、零非法副作用及合法恢复，不以正常路径 PASS 代替异常 PASS |
| 验收证据与执行结果 | 终端输入输出/退出码、真实 RPC 请求/响应、配置数据库及容器状态、Watch 帧、取消与资源关闭；实际代码 SHA、环境、输入/输出及执行日志；实际结果按独立测试证据填写 |

### 10.2.4 TC-04（UC-04） 代理调用模块专属 RPC

<p class="table-caption">表 10-4 UC-04 完整用例验收</p>

| 字段 | 测试设计与可判定条件 |
|---|---|
| 测试用例及关联需求 | **TC-04 / UC-04：代理调用模块专属 RPC**；UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 CLI 入口、受管 Docker/Compose、必要的 Configuration/目标业务 Service 和授权诊断环境；适用时分别在 `module`/`cross_module`/`e2e` 进行实际边界验证 |
| 前置条件 | 命令与用户输入确定、CLI 身份和目标已解析；由第1章及第9章的合法性规则准备真实输入 |
| 场景及工况输入 | 正常、边界：Collector/Commander/Gateway/Sink/Storage/DG/EnergyManager/EnergyEvaluator 已注册方法及拒绝、断流、UNKNOWN；异常：覆盖 UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05（其触发与恢复条件以第1章/第2章为准）；恢复：解除注入后重新执行本用例完整流程 |
| 执行步骤与观测 | 1）对已注册的 Collector、Commander、Gateway、Sink/Storage、Generator 和 EnergyManager 专属 RPC 使用相同 call 入口；2）分别输入合法 Protobuf JSON/request-file 并核对服务端原始业务响应；3）对 Commander 区分 accepted 与终局；4）注入非法 Any/oneof、无权、写后断流和部分成功，确保不自动重发 UNKNOWN；5）恢复后显式查询或重新授权调用核验终态。 |
| 验收判据 | 统一 call 透传实际请求/响应；不自动重发不可逆指令，不将 ACK/UNKNOWN 冒充最终执行；对应 UR 的全部异常必须能观察到拒绝/隔离、零非法副作用及合法恢复，不以正常路径 PASS 代替异常 PASS |
| 验收证据与执行结果 | 终端输入输出/退出码、真实 RPC 请求/响应、配置数据库及容器状态、Watch 帧、取消与资源关闭；实际代码 SHA、环境、输入/输出及执行日志；实际结果按独立测试证据填写 |

**TC-04 扩展。** 对 EE 读取、任务控制、试算、重算、删除和操作查询及取消执行权限矩阵，核对字段缺失、超时、重复操作与无跨场数据。对 EM 试验用同一请求标识复查断线结果，验证未触发第二次写入。外部依赖缺失时给出端点和配置入口，不打印凭据。

### 10.2.5 TC-05（UC-05） 通过同一机制调用 Common RPC

<p class="table-caption">表 10-5 UC-05 完整用例验收</p>

| 字段 | 测试设计与可判定条件 |
|---|---|
| 测试用例及关联需求 | **TC-05 / UC-05：通过同一机制调用 Common RPC**；UR-03、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 CLI 入口、受管 Docker/Compose、必要的 Configuration/目标业务 Service 和授权诊断环境；适用时分别在 `module`/`cross_module`/`e2e` 进行实际边界验证 |
| 前置条件 | 命令与用户输入确定、CLI 身份和目标已解析；由第1章及第9章的合法性规则准备真实输入 |
| 场景及工况输入 | 正常、边界：Common 九项含 Watch Server Streaming；不同模块的真实实现、错误和权限；异常：覆盖 UR03-E01、UR03-E02、UR03-E03、UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05（其触发与恢复条件以第1章/第2章为准）；恢复：解除注入后重新执行本用例完整流程 |
| 执行步骤与观测 | 1）在真实服务上经 call 执行九项 Common RPC，核查模块自身能力及结果；2）比较 service 别名和 call 的请求、认证及异常；3）验证 GetConfig 为实际生效 Hash 与 Reload 的四态；4）注入服务失联、权限不足、错误参数和未实现能力，检查不伪造成功；5）修复后复测。 |
| 验收判据 | 九项类型及流形态正确；GetConfig 与 Reload 四态 Hash 一致；业务值保持模块原义；对应 UR 的全部异常必须能观察到拒绝/隔离、零非法副作用及合法恢复，不以正常路径 PASS 代替异常 PASS |
| 验收证据与执行结果 | 终端输入输出/退出码、真实 RPC 请求/响应、配置数据库及容器状态、Watch 帧、取消与资源关闭；实际代码 SHA、环境、输入/输出及执行日志；实际结果按独立测试证据填写 |

### 10.2.6 TC-06（UC-06） 受限本地网络探测

<p class="table-caption">表 10-6 UC-06 完整用例验收</p>

| 字段 | 测试设计与可判定条件 |
|---|---|
| 测试用例及关联需求 | **TC-06 / UC-06：受限本地网络探测**；UR-05 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 CLI 入口、受管 Docker/Compose、必要的 Configuration/目标业务 Service 和授权诊断环境；适用时分别在 `module`/`cross_module`/`e2e` 进行实际边界验证 |
| 前置条件 | 命令与用户输入确定、CLI 身份和目标已解析；由第1章及第9章的合法性规则准备真实输入 |
| 场景及工况输入 | 正常、边界：授权网络范围内端口/网段探测、超时、取消、越权；异常：覆盖 UR05-E01、UR05-E02、UR05-E03（其触发与恢复条件以第1章/第2章为准）；恢复：解除注入后重新执行本用例完整流程 |
| 执行步骤与观测 | 1）限定受控网络授权 CIDR/端口，分别执行单端口和有限网段探测；2）配置可连接、拒绝、丢包的端点并核对返回证据；3）输入越权范围、非法 CIDR、超限并发，核查零越界流量；4）Ctrl+C 后确认 Socket/Task 收敛；5）恢复合法网络或授权后复测。 |
| 验收判据 | 探测只读且受限，未知结果不伪成功；资源有界关闭，不扫描未授权地址；对应 UR 的全部异常必须能观察到拒绝/隔离、零非法副作用及合法恢复，不以正常路径 PASS 代替异常 PASS |
| 验收证据与执行结果 | 终端输入输出/退出码、真实 RPC 请求/响应、配置数据库及容器状态、Watch 帧、取消与资源关闭；实际代码 SHA、环境、输入/输出及执行日志；实际结果按独立测试证据填写 |

### 10.2.7 TC-07（UC-07） 持续接收 Watch 流并退出

<p class="table-caption">表 10-7 UC-07 完整用例验收</p>

| 字段 | 测试设计与可判定条件 |
|---|---|
| 测试用例及关联需求 | **TC-07 / UC-07：持续接收 Watch 流并退出**；UR-01、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 CLI 入口、受管 Docker/Compose、必要的 Configuration/目标业务 Service 和授权诊断环境；适用时分别在 `module`/`cross_module`/`e2e` 进行实际边界验证 |
| 前置条件 | 命令与用户输入确定、CLI 身份和目标已解析；由第1章及第9章的合法性规则准备真实输入 |
| 场景及工况输入 | 正常、边界：service.status 初始/变化、业务 Topic、Gap、慢消费者、断流和 Ctrl+C；异常：覆盖 UR01-E01、UR01-E02、UR01-E03、UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05（其触发与恢复条件以第1章/第2章为准）；恢复：解除注入后重新执行本用例完整流程 |
| 执行步骤与观测 | 1）用 call 与 service 订阅真实 service.status 和业务 Topic，记录帧序号、时间与 Payload；2）注入慢消费和 GAP，确保 Gap 保真且不填造数据；3）注入非法 Filter、远端重启及断流；4）Ctrl+C 取消并检查 Channel/任务关闭；5）恢复服务后人工重新订阅核对状态。 |
| 验收判据 | 帧强类型与时标/Gap 可信；消费不触发新业务操作，退出无悬挂任务；对应 UR 的全部异常必须能观察到拒绝/隔离、零非法副作用及合法恢复，不以正常路径 PASS 代替异常 PASS |
| 验收证据与执行结果 | 终端输入输出/退出码、真实 RPC 请求/响应、配置数据库及容器状态、Watch 帧、取消与资源关闭；实际代码 SHA、环境、输入/输出及执行日志；实际结果按独立测试证据填写 |

## 10.3 非功能验收与能力探索

优先按第1章 PR/RR/SR/CR 中已给定的定量阈值、负载、测量时窗与安全边界验收，不得凭空修改已冻结目标。没有可信定量阈值时，在事先约定并记录的总时间预算内进行有界优化与复测，在相同环境和预热/重复采样方法下形成最终方案的**可复现稳定能力上限**；不能以偶然峰值或预算耗尽掩盖安全、正确性与数据完整性问题。

<p class="table-caption">表 10-8 非功能验收基线</p>

| 关联用例 | 负载、环境与测量量 | 判据与状态 |
|---|---|---|
| UC-01、UC-02、UC-03、UC-04、UC-05、UC-06、UC-07 | 部署启动/恢复响应、RPC 发现和调用延迟 P95/P99、Watch 帧率/Gap、网络探测规模与 CPU/RSS。 | 有正式阈值则按固定统计口径裁决；未知目标按受限优化冻结重复实测上限；记录 P50/P95/P99、CPU/RSS、运行时间、环境/源码 SHA、性能波动、瓶颈及预算；**`NOT_RUN`** |

## 10.4 需求—用例—测试用例追溯矩阵

下表按完整 UC 与独立 TC 聚合其全部 SC、适用 UR 及异常，异常详细输入/恢复条件以第1章和第2章唯一规范为准。**一个异常映射多个 UC 时执行与其业务目标有关的工况，由所属 UC 的 TC 覆盖。**

<p class="table-caption">表 10-9 需求、异常及 UC 验收闭环</p>

| 完整 UC | 覆盖原始需求 | 必须覆盖的原始异常 | 全部场景 SC | 独立 TC | 验收主表 |
|---|---|---|---|---|---|
| UC-01 | UR-01、UR-04 | UR01-E01、UR01-E02、UR01-E03、UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05 | UC-01-S01～S03 | TC-01 | 表 10-1 |
| UC-02 | UR-01、UR-02、UR-03 | UR01-E01、UR01-E02、UR01-E03、UR02-E01、UR02-E02、UR02-E03、UR02-E04、UR03-E01、UR03-E02、UR03-E03 | UC-02-S01～S06 | TC-02 | 表 10-2 |
| UC-03 | UR-04 | UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05 | UC-03-S01～S04 | TC-03 | 表 10-3 |
| UC-04 | UR-04 | UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05 | UC-04-S01～S07 | TC-04 | 表 10-4 |
| UC-05 | UR-03、UR-04 | UR03-E01、UR03-E02、UR03-E03、UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05 | UC-05-S01～S03 | TC-05 | 表 10-5 |
| UC-06 | UR-05 | UR05-E01、UR05-E02、UR05-E03 | UC-06-S01～S03 | TC-06 | 表 10-6 |
| UC-07 | UR-01、UR-04 | UR01-E01、UR01-E02、UR01-E03、UR04-E01、UR04-E02、UR04-E03、UR04-E04、UR04-E05 | UC-07-S01～S03 | TC-07 | 表 10-7 |

## 10.5 验收结果与证据要求

设计映射、测试源码是否实现、实际收集/执行、结果通过分别记录；必须保留工况、真实输入/输出、故障注入/解除时刻、源码 SHA、服务/协议对端版本、活动 `config_hash`、异常和恢复的外部证据。

采用 `PASS`、`FAIL`、`BLOCKED`、`NOT_RUN` 及有依据的 `NOT_APPLICABLE`。任一强制安全/正确性约束失败不得 PASS；

缺少真实依赖/设备的互操作不能用 Mock 冒充通过。性能能力探索结果与已经满足外部硬性 SLA 是不同结论。

独立裁决按[总体设计](wind-hub_总体逻辑架构设计.md)第 6 章和[系统验收设计](wind-hub_系统集成与生产验收测试设计.md)第 6、16 章执行。
