<h1 class="title">wind-hub Collector 软件设计</h1>

<p class="subtitle">v2_28 · 20261218 · Collector 软件设计</p>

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

- 1. 软件需求
  - 1.1 原始需求
    - 1.1.1 UR-01 设备连接与健康管理
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 采集任务管理
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 动态测点采集与标准化
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 采样数据发布
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 UR-05 gRPC 服务接口实现
      - 1.1.5.1 基本信息与触发方式
      - 1.1.5.2 业务流程
      - 1.1.5.3 业务规则
      - 1.1.5.4 关键约束
      - 1.1.5.5 可配置参数
      - 1.1.5.6 异常及处理
    - 1.1.6 UR-06 配置获取与安全 Reload
      - 1.1.6.1 基本信息与触发方式
      - 1.1.6.2 业务流程
      - 1.1.6.3 业务规则
      - 1.1.6.4 关键约束
      - 1.1.6.5 可配置参数
      - 1.1.6.6 异常及处理
    - 1.1.7 UR-07 模块生命周期与故障恢复
      - 1.1.7.1 基本信息与触发方式
      - 1.1.7.2 业务流程
      - 1.1.7.3 业务规则
      - 1.1.7.4 关键约束
      - 1.1.7.5 可配置参数
      - 1.1.7.6 异常及处理
  - 1.2 功能需求
  - 1.3 性能需求
  - 1.4 可靠性需求
  - 1.5 安全需求
  - 1.6 横切能力需求
  - 1.7 总—分一致性检查
- 2. 用例视图
  - 2.1 系统上下文图
  - 2.2 业务场景与完整用例
    - 2.2.1 UC-01 真实设备连接、采集并发布数据
    - 2.2.2 UC-02 采集任务与配置安全管理
    - 2.2.3 UC-03 诊断数据通路及运行指标
    - 2.2.4 UC-04 故障隔离与服务生命周期恢复
  - 2.3 关键业务交互
    - 2.3.1 COL-SC-001 连接现场设备并保持会话可用
    - 2.3.2 COL-SC-002 启动、停止设备采集并维持运行意图
    - 2.3.3 COL-SC-003 从现场完整采样并发布 NATS
    - 2.3.4 COL-SC-004 获取配置并安全 Reload
    - 2.3.5 COL-SC-005 诊断设备到 NATS 的实际链路
    - 2.3.6 COL-SC-006 查看采集与发布指标
    - 2.3.7 COL-SC-007 通过正式 gRPC 管理和查询服务
    - 2.3.8 COL-SC-008 启动、关闭、重启与故障恢复服务
  - 2.4 用例覆盖检查
    - 2.4.1 原始需求与用例场景的验收边界
    - 2.4.2 场景验收要求
      - 2.4.2.1 用例级验收边界
    - 2.4.3 需求、用例与异常双向覆盖核查
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
    - 3.1.1 Level 1 DFD 与组件职责
  - 3.2 领域数据模型
    - 3.2.1 运行配置与采样领域对象
  - 3.3 状态机
  - 3.4 错误类设计
  - 3.5 组件协作
- 4. 进程视图
  - 4.1 模块生命周期状态机
  - 4.2 模块启动与关闭流程
    - 4.2.1 冷启动流程
    - 4.2.2 退出流程
  - 4.3 运行时执行单元与任务映射
  - 4.4 并发、同步与调度
    - 4.4.1 配置安全生效与 Reload 并发控制
  - 4.5 资源管理与故障恢复
    - 4.5.1 故障恢复
    - 4.5.2 Task 有效许可与运行期意图
    - 4.5.3 Watchdog：自动恢复机制
    - 4.5.4 发布背压、队列及数据持久化
    - 4.5.5 生命周期与未收敛 I/O 的统一裁决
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
  - 7.2 专用接口契约
    - 7.2.1 专属 RPC 方法与业务语义
    - 7.2.2 RPC 字段与业务操作的最小确定契约
    - 7.2.3 错误、期限、并发及安全契约
    - 7.2.4 契约符合性及变更规则
    - 7.2.5 对外接口与 Contracts
    - 7.2.6 专用 RPC 消息字段与枚举完整基线
    - 7.2.7 采集与采样发布接口的业务语义
    - 7.2.8 专用 RPC 字段完整约束与异常
    - 7.2.9 NATS SampleBatch v4 公共传输契约
  - 7.3 公共接口实现和错误映射
  - 7.4 关键接口时序
- 8. 专题技术设计
  - 8.1 单设备唯一任务与采集机制
  - 8.2 设备恢复与任务意图
  - 8.3 采样数据完整性
    - 8.3.1 原始标量、PointTable ID 与采集计划绑定
  - 8.4 NATS 投递及可靠性边界
  - 8.5 指标时间与长期存储职责
  - 8.6 主动协议操作、部分成功与发布确认
  - 8.7 外部适配与集成契约
    - 8.7.1 外部依赖与适配能力
    - 8.7.2 数据与控制映射及冲突规则
    - 8.7.3 资源与连接生命周期
    - 8.7.4 故障和运行状态
  - 8.8 安全、可观测性与运行指标
    - 8.8.1 安全与故障隔离
    - 8.8.2 Diagnose 分段契约
    - 8.8.3 Metrics 数据与运行约束
    - 8.8.4 诊断结果及指标可表达性
    - 8.8.5 指标计数口径、窗口与可复算示例
    - 8.8.6 指标与诊断
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
    - 9.3.1 启停与 Reload 契约
    - 9.3.2 禁止保留的旧机制
    - 9.3.3 启动、配置、任务操作和故障验收
    - 9.3.4 运行配置与热更新
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01 真实设备连接、采集并发布数据
    - 10.2.2 TC-02 采集任务与配置安全管理
    - 10.2.3 TC-03 诊断数据通路及运行指标
    - 10.2.4 TC-04 故障隔离与服务生命周期恢复
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求

# 1. 软件需求

Collector 通过 Core Driver 取得工业协议已解码的测点标量，规范采样身份、质量与时间后形成正式 SampleBatch 并发布到 NATS；工程缩放、单位换算及业务点映射由下游负责。Collector 不执行设备写控制，不承担 Sink 分发或历史入库。

## 1.1 原始需求

<p class="table-caption">表 1-1 Collector 业务需求</p>

| 编号 | 业务需求 | 业务目标 |
| --- | --- | --- |
| UR-01 | 设备连接与健康管理 | 为每个设备维护独立协议会话，监测连接并在故障后安全恢复 |
| UR-02 | 采集任务管理 | 每设备唯一采集实例，Collector 在有效配置许可内执行运行期 START/STOP |
| UR-03 | 动态测点采集与标准化 | 以 POLL/SUBSCRIBE/LISTEN 读取原生解码标量并规范质量、时间与测点身份；不执行工程单位换算 |
| UR-04 | 采样数据发布 | 将样本提交 NATS realtime 或 JetStream reliable 通道并报告确认边界 |
| UR-05 | gRPC 服务接口实现 | 提供公共及专用 RPC，分段诊断、运行指标、事件与状态订阅 |
| UR-06 | 配置获取与安全 Reload | 取得完整配置并在安全边界生效，失败保留旧活动配置 |
| UR-07 | 模块生命周期与故障恢复 | 安全启动、等待配置、停止、重启及资源恢复 |

### 1.1.1 UR-01 设备连接与健康管理

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-2 UR-01 基本信息</p>

| 字段 | 内容 |
| --- | --- |
| 请求方（Requester） | 运维客户端、进程启动与设备健康监测 |
| 触发方式（Trigger） | 生命周期触发（启动）、状态触发（连接健康变化）、API 触发（任务启停） |
| 输入（Input） | 设备标识、端点、协议参数及健康检查策略 |
| 反馈（Response） | 连接状态、故障阶段、最近成功时间和恢复状态 |
| 目标方（Destination） | 现场 PLC / 协议 Server |
| 业务输出（Output） | 按协议建立、使用与关闭实际设备连接 |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["读取已生效设备配置"] --> B["建立协议会话"]
 B --> C{"连接成功?"}
 C -->|否| D["报告不可用并等待 Watchdog"]
 C -->|是| E["监测连接健康"]
 E --> F{"发生断线?"}
 F -->|否| E
 F -->|是| G["隔离失效会话并确认安全释放"]
 G --> H["重新连接并恢复 START 任务"]
 H --> E
```

<p class="figure-caption">图 1-1 设备连接与健康管理业务流程</p>

#### 1.1.1.3 业务规则

<p class="table-caption">表 1-3 UR-01 业务规则与功能要求</p>

| 编号 | 要求 |
| --- | --- |
| R-01 | 每台启用设备持有独立的连接状态与通信会话；多个任务不得额外创建同设备重复连接。 |
| R-02 | 支持 ADS、Modbus TCP、IEC 60870-5-104；地址、站号、端口及协议能力来自已生效配置。 |
| R-03 | 启动期单设备连接失败不阻断其他设备；设备故障以设备为边界隔离。 |
| R-04 | Watchdog 独立检查健康并执行受控重连；普通读路径不因单点错误盲目创建连接。 |
| R-05 | 故障恢复后仅恢复当前 desired_state=START 的采集实例；手动 STOP 不自动恢复。 |
| R-06 | 显式连接、重连、热更新和关闭在同设备上必须串行裁决。 |

#### 1.1.1.4 关键约束

<p class="table-caption">表 1-4 UR-01 非功能约束</p>

| 类别 | 约束要求 |
| --- | --- |
| 性能与资源 | 检查间隔、连接期限、重试节奏及并发会话资源有界；采集点错误不等同于连接断开。 |
| 可靠性与安全 | 操作超时不等于底层 I/O 已结束；涉及协议资源的恢复遵守 第 4.5 节。服务配置及诊断证据不得泄露认证秘密。 |

<p class="table-caption">表 1-5 UR-01 故障及处理</p>

| 故障 | 处理要求 |
| --- | --- |
| 不合法输入或依赖故障 | 超时不代表同步底层 I/O 已停止；连接失败记录并按策略恢复；无法安全收敛时隔离设备，不重复释放。 |
| 超时、取消或状态未知 | 仅在涉及在途协议 I/O 或配置事务时保留原操作的安全所有权；结果不确定时必须报告 UNKNOWN，且不得宣称成功。 |

#### 1.1.1.5 可配置参数

设备地址、协议、点表、连接期限及健康检查策略来自 Configuration 的 Service/Task/Instance 闭包。

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-6 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| COL-UR01-E01 | 依赖或输入 | 设备不可达或身份、协议不匹配 | 标记故障并拒绝该设备有效采样 | 核对连接与点表后重连 | `COL-SC-001-E01` |
| COL-UR01-E02 | 并发或可靠性 | 旧连接尚未释放即加载新映射 | 安全排空并阻止混合版本数据 | 连接关闭且新快照生效 | `COL-SC-001-E02` |

### 1.1.2 UR-02 采集任务管理

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-7 UR-02 采集任务管理：基本信息与触发方式</p>

| 要素 | 内容 |
|---|---|
| 请求方 | CLI、服务生命周期 |
| 触发 | 用户 Start/Stop、CLI Reload、Collector 重启或设备断线恢复 |
| 输入 | `task_collector.id`、`enabled`、全局配置 Hash、设备组与测点组 |
| 反馈 | 运行期意图是否受理、任务真实运行状态、错误或未收敛原因；不表示配置数据库已提交 |
| 目标方 | 对应设备运行时 |
| 业务输出 | 仅在已生效 Task 许可范围内按本进程运行期意图执行或停止采集 |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A(["授权 StartTask / StopTask"]) --> B["校验 Service、Farm、Task enabled 和运行期 CAS"]
 B --> C{"配置许可及权限有效？"}
 C -->|否| X["拒绝；运行计划与 Configuration 不变"]
 C -->|是| D["提交本进程运行期意图并协调 Core 采样资源"]
 D --> E{"旧 I/O 和句柄实际收敛？"}
 E -->|是| F["返回受理及真实运行状态"]
 E -->|否| G["返回已受理未收敛与 UNKNOWN/ISOLATED 证据"]
```

<p class="figure-caption">图 1-2 Task 运行期意图与实际采集状态</p>

#### 1.1.2.3 业务规则

- `task_collector.enabled`、Farm/Service/Device enabled 为 Configuration 持久启用许可；仅管理授权方能修改正式源表，Collector 无管理员 Bearer，也不得直接写 SQLite。
- `StartTask`/`StopTask` 修改**当前进程内**运行意图，不变更 Configuration 数据；`expected_revision` 如属于正式专用 RPC，只表示运行期任务并发 CAS，不作为配置 Revision。
- 仅允许有效持久启用许可内的 Task START；禁止的 Task 必须拒绝，STOP 不可被 Watchdog 自动复活。请求 accepted 不等于设备 I/O 已完成。
- 同一设备不允许冲突采样句柄；Core Session 原生 I/O 的并发、取消及关闭由拥有者协调，未结清时报告 UNKNOWN/ISOLATED。
- 进程重启从 Configuration 当前 enabled 重新初始化运行许可，运行期 STOP/START 不跨重启持久化。跨重启禁用必须由有管理权限的配置操作更改 enabled，随后显式 Reload；Collector 不替代管理员修改配置。

#### 1.1.2.4 关键约束

<p class="table-caption">表 1-8 UR-02 采集任务管理：关键约束</p>

| 类别 | 可验证要求 |
|---|---|
| 一致性 | 运行期 CAS 冲突或有效配置许可不成立时不得执行；合法受理后才更新本进程意图 |
| 资源安全 | 未结束的协议 I/O 不得因取消 Task 而释放冲突资源或创建重叠句柄 |
| 故障恢复 | Configuration 断联不改变已有采样；运行期 Task 操作只针对已生效且有许可的任务；重启必须重新取得 Configuration |

#### 1.1.2.5 可配置参数

任务 ID、设备组、测点组、触发周期和启用状态来自 task_ 与有效运行配置。

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-9 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| COL-UR02-E01 | 依赖或输入 | Task 不存在或被禁用 | 拒绝启动该采集任务，不改变其他任务 | 恢复有效任务配置 | `COL-SC-002-E01` |
| COL-UR02-E02 | 并发或可靠性 | 任务启动/停止并发 | 串行化状态转换并保留真实执行状态 | 前次状态确定后重新请求 | `COL-SC-002-E02` |

### 1.1.3 UR-03 动态测点采集与标准化

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-10 UR-03 基本信息</p>

| 字段 | 内容 |
| --- | --- |
| 请求方（Requester） | 已启动采集实例 |
| 触发方式（Trigger） | 周期触发（POLL）、消息触发（SUBSCRIBE/LISTEN）、API 触发（主动读取/总召） |
| 输入（Input） | 设备点表、POLL 周期或订阅/监听参数 |
| 反馈（Response） | 采集成功/失败、点质量、采样时刻及数量 |
| 目标方（Destination） | 统一采样发布能力 |
| 业务输出（Output） | 具有设备 ID、点 ID、协议解码标量、质量与时间的样本 |

#### 1.1.3.2 业务流程

Collector 不执行 PointTable scale/offset、Unit 换算或 BusinessPoint 映射；本流程图与输出仅处理驱动已解码的来源标量、质量和时间。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["取得设备有效采集配置"] --> B{"采集机制"}
 B -->|POLL| C["固定频率轮询动态点"]
 B -->|SUBSCRIBE| D["接收设备订阅通知"]
 B -->|LISTEN| E["接收协议自发上送"]
 C --> F["关联点位并校验结果"]
 D --> F
 E --> F
 F --> G{"样本可确认?"}
 G -->|否| X["记录质量与错误"]
 G -->|是| H["协议标量保留、质量与时间校验"]
 H --> I["提交发布"]
```

<p class="figure-caption">图 1-3 动态测点采集与标准化业务流程</p>

#### 1.1.3.3 业务规则

**业务边界：** 按照 task_collector 对同 Farm 的设备进行真实协议采样，形成具有身份、时标、数据质量的 SampleBatch，分别投递至 NATS Core Realtime 和 JetStream Reliable。

**模块业务约束（契约见第7、9章）：** 按设备/点表完整解析、采样周期和超时、按 Task 去重调度、协议读取、缺测/数据质量、NATS Core 最新值和 JetStream 发布确认；不负责业务下游目标选择或 Storage 写入。

<p class="table-caption">表 1-11 UR-03 业务规则与功能要求</p>

| 编号 | 要求 |
| --- | --- |
| R-01 | POLL 使用 fixed-rate 调度；同一实例不重入，执行超期跳过多余计划时隙，不补采风暴。 |
| R-02 | ADS、Modbus TCP 可按能力轮询；ADS Notification 使用 SUBSCRIBE；IEC104 自发上送使用 LISTEN；实际能力由驱动和点表约束。 |
| R-03 | 批量读取按测点身份严格关联，不得因部分错误错配其他测点。 |
| R-04 | 执行原生协议类型解码及质量校验，保留原始标量、源时间和生效全局 Hash；工程缩放、单位换算与业务映射由 Sink 处理。 |
| R-05 | 订阅和监听必须保留注册句柄所有权；重连后重建必要的订阅与监听，不复用失效句柄。 |
| R-06 | 仅采集已生效设备实例允许的动态点；设备点表变更需按影响范围在安全边界生效。 |

#### 1.1.3.4 关键约束

<p class="table-caption">表 1-12 UR-03 非功能约束</p>

| 类别 | 约束要求 |
| --- | --- |
| 性能与资源 | 记录采样周期、执行耗时、漏采率、完整率和新鲜度；不以事件驱动机制推算不存在的计划采样周期。 |
| 可靠性与安全 | 操作超时不等于底层 I/O 已结束；涉及协议资源的恢复遵守 第 4.5 节。服务配置及诊断证据不得泄露认证秘密。 |

<p class="table-caption">表 1-13 UR-03 故障及处理</p>

| 故障 | 处理要求 |
| --- | --- |
| 不合法输入或依赖故障 | 读取超时、单点 BAD、部分批量失败、订阅中断分别记录；不得将错误数据伪装成有效工程值。 |
| 超时、取消或状态未知 | 仅在涉及在途协议 I/O 或配置事务时保留原操作的安全所有权；结果不确定时必须报告 UNKNOWN，且不得宣称成功。 |

#### 1.1.3.5 可配置参数

协议地址、原始数据类型、单位、业务点及质量映射以当前点表为准，不使用旧映射补偿非法输入。

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-14 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| COL-UR03-E01 | 依赖或输入 | 协议质量异常或源时间无效 | 保留 BAD/UNCERTAIN 等质量语义，不假定零是有效数据 | 收到可信新样本 | `COL-SC-003-E01` |
| COL-UR03-E02 | 并发或可靠性 | 点表语义身份变化或原生解码/类型校验失败 | 拒绝失配样本并保持来源身份 | 新点表安全生效且协议类型校验通过 | `COL-SC-003-E02` |

### 1.1.4 UR-04 采样数据发布

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-15 UR-04 基本信息</p>

| 字段 | 内容 |
| --- | --- |
| 请求方（Requester） | 采集与标准化组件 |
| 触发方式（Trigger） | 消息触发（采样到达）、状态触发（NATS 连接状态变化） |
| 输入（Input） | 标准化样本、发布通道及 Subject |
| 反馈（Response） | 提交结果、已确认/未确认、失败与丢弃指标 |
| 目标方（Destination） | NATS / JetStream |
| 业务输出（Output） | 按 Contracts 目标同步 SampleBatch 编码的采样批量消息 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["接收标准化采样值"] --> B["按配置编码消息"]
 B --> C{"发布通道"}
 C -->|realtime| D["NATS Core Publish"]
 C -->|reliable| E["JetStream Publish 等待 PubAck"]
 D --> F{"提交状态"}
 E --> F
 F -->|明确成功| G["记录对应确认边界"]
 F -->|失败或未知| H["记录错误、未确认或丢弃"]
 G --> I["继续采集"]
 H --> I
```

<p class="figure-caption">图 1-4 采样数据发布业务流程</p>

#### 1.1.4.3 业务规则

<p class="table-caption">表 1-16 UR-04 业务规则与功能要求</p>

| 编号 | 要求 |
| --- | --- |
| R-01 | Collector 只发布原始测点样本，不承担 Delivery 选择、重采样、TDengine 写入或其他 Sink 业务。 |
| R-02 | realtime 通过 NATS Core Publish；本机提交成功不代表订阅方已接收。 |
| R-03 | reliable 通过 JetStream Publish 并以 PubAck 作为 Collector 可证实的交付边界；不代表 Sink 入库。 |
| R-04 | Realtime 允许有界丢弃并计数；Reliable 来源事件必须先原子提交至独立 SQLite Outbox 才承担跨重启恢复责任；JetStream PubAck 是后续 Broker 接收的独立证据。容量不足拒绝或反压，PubAck 不确定时保持 Outbox 待发记录。 |
| R-05 | 样本与独立 Metrics 采用各自 Subject；发布通道故障不得无限积压或阻塞 PLC 采集。 |
| R-06 | 发送内容必须包含源批次身份和各测点身份、值、质量及时间，不跨采样事件合并。 |

#### 1.1.4.4 关键约束

<p class="table-caption">表 1-17 UR-04 非功能约束</p>

| 类别 | 约束要求 |
| --- | --- |
| 性能与资源 | 记录成功、失败、未确认、丢弃及发布延时；发布缓冲和重连任务有明确容量边界。 |
| 可靠性与安全 | 操作超时不等于底层 I/O 已结束；涉及协议资源的恢复遵守 第 4.5 节。服务配置及诊断证据不得泄露认证秘密。 |

<p class="table-caption">表 1-18 UR-04 故障及处理</p>

| 故障 | 处理要求 |
| --- | --- |
| 不合法输入或依赖故障 | PubAck 超时是未确认而非确定未投递；不得声称 Collector 能保证端到端历史数据零丢失。 |
| 超时、取消或状态未知 | 仅在涉及在途协议 I/O 或配置事务时保留原操作的安全所有权；结果不确定时必须报告 UNKNOWN，且不得宣称成功。 |

#### 1.1.4.5 可配置参数

NATS 主题、发布策略、确认期限、背压与 Outbox 容量遵照已生效配置与第 8 章。

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-19 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| COL-UR04-E01 | 依赖或输入 | NATS 不可达或 ACK 未确认 | 保留可追踪发布状态，不伪报持久成功 | 重新连接并确认 | `COL-SC-003-E01` |
| COL-UR04-E02 | 并发或可靠性 | Outbox 积压超过资源预算 | 有界拒绝或受控恢复；不无限积压 | 下游恢复并确认重放状态 | `COL-SC-003-E02` |

### 1.1.5 UR-05 gRPC 服务接口实现

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-20 UR-05 基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| 请求方 | CLI、授权服务及监控客户端 |
| 触发方式 | API 调用公共或专用 RPC；周期统计及事件触发更新观测数据 |
| 输入 | 服务、设备、任务、测点、诊断范围与期限、指标及统计窗口、订阅条件 |
| 反馈 | 正式响应、业务状态、错误、分阶段诊断证据、指标与事件、状态流 |
| 目标方 | Collector；授权隔离诊断目标 |
| 业务输出 | 执行已定义的管理、主动采集、诊断与观测能力；普通查询不触发现场 I/O |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["接收 contracts 定义的 RPC"] --> B["鉴权与解析校验"]
 B --> C{"合法且授权?"}
 C -->|否| X["返回正式 gRPC 错误"]
 C -->|是| D["调用 Collector Application"]
 D --> E{"业务结果可确定?"}
 E -->|成功| F["编码正式 Response"]
 E -->|失败| G["映射业务错误"]
 E -->|未收敛| H["返回契约允许的未收敛结果"]
```

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["选择设备、测点和诊断范围"] --> B["验证目标及权限"]
 B --> C{"可安全检查?"}
 C -->|否| X["标记未执行"]
 C -->|是| D["检查网络及协议连接"]
 D --> E["检查读值/订阅及样本标准化"]
 E --> F["检查 NATS 通信及编码"]
 F --> G{"获授权测试发布?"}
 G -->|是| H["向隔离通道发布并核对确认"]
 G -->|否| I["标注发布验证范围"]
 H --> J["汇总每阶段证据和边界"]
 I --> J
```

<p class="figure-caption">图 1-5 gRPC 服务接口实现业务流程</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["采集、连接与发布事件"] --> B["更新当前值与累计计数"]
 B --> C["聚合移动及固定窗口"]
 C --> D["按 TTL 发布固定窗口到 NATS"]
 C --> E["接收 Metrics 查询"]
 E --> F{"指标有可信样本?"}
 F -->|是| G["返回数值、单位、窗口与时间"]
 F -->|否| H["返回不可用、无样本或过期"]
```

<p class="figure-caption">图 1-6 数据通路诊断业务流程</p>

<p class="figure-caption">图 1-7 运行指标监控业务流程</p>

#### 1.1.5.3 业务规则

公共接口及专用接口的完整定义见第7章；配置获取与安全生效见 UR-06。普通查询、主动协议操作、诊断及指标统计分别遵守以下规则。

<p class="table-caption">表 1-21 UR-05 业务规则</p>

| 编号 | 要求 |
|---|---|
| R-01 | 实现冻结 Common 的九项公共接口及 Collector 专用接口；返回真实运行状态、已生效配置和实际能力，不提供私有替代接口。 |
| R-02 | 普通状态、点表、指标与事件查询不得隐式读取设备；ReadPoints 和 InterrogateDevice 属于 UR-03 主动采集。 |
| R-03 | 已受理操作不能因客户端取消或断开而被视为已撤销；实际结果必须可查询。 |
| R-04 | GetConfig 和 GetServiceStatus 只报告最后成功生效的配置身份；ReloadConfig 的行为见 UR-06。 |
| R-05 | Watch 按冻结 Common 契约返回真实状态及变化，不额外触发采样。 |
| R-06 | 诊断按网络、协议、采集、标准化、编码和 NATS 发布分段检查；各阶段证据及耗时独立，连接成功不等于发布或入库成功。 |
| R-07 | 诊断默认只读，不修改任务意图；主动诊断发布仅限授权隔离目标。区分 TCP、ADS、IEC104、Modbus、点表、读值及发布故障；未执行或未确认不得判为成功。 |
| R-08 | 统计连接、断开、重连、采集、点完整率、漏采、质量、新鲜度、NATS 发布及资源使用；提供当前值、累计值、移动窗口及固定窗口。 |
| R-09 | 固定窗口以 UTC 边界统计并独立发布分子、分母及增量；不得直接平均百分率。POLL 与 SUBSCRIBE/LISTEN 分别按实际模式统计。 |
| R-10 | 指标发布使用有界内存缓冲与 TTL；重启不假称历史连续。指标查询仅使用已有快照；无样本、无可信分母不得伪造零。 |

#### 1.1.5.4 关键约束

<p class="table-caption">表 1-22 UR-05 关键约束</p>

| 类别 | 约束 |
|---|---|
| 性能与资源 | 请求规模、诊断期限、并发、窗口、标签、事件容量及待发量有界；不得阻塞核心采集。具体约束见 1.3、8.8、9。 |
| 安全 | 按冻结公共契约鉴权授权；诊断及配置返回脱敏；禁止设备写控制和未授权发布。 |
| 可靠性 | 超时不代表原生 I/O 已结束；在途操作资源所有权遵守 4.5，实际结果未知须明确报告。 |

#### 1.1.5.5 可配置参数

仅使用第9章规定的服务资源与超时参数，以及第8.8节规定的统计窗口和容量约束；诊断对象、阶段、期限与目标为请求参数，不是持久配置。

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-23 UR-05 异常及处理</p>

| 异常 ID | 类型 | 判定条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| COL-UR05-E01 | 依赖或输入 | 请求非法或任务不存在 | 明确报错，不触发隐式采集 | 修复请求 | `COL-SC-007-E01` |
| COL-UR05-E02 | 并发或可靠性 | 远端取消或结果未知 | 取消语义与真实任务状态区分 | 查询真实任务状态 | `COL-SC-007-E02` |
| COL-UR05-DIAG-E01 | 依赖或输入 | 工业设备不可达 | 明确诊断失败阶段 | 恢复通信并复查 | `COL-SC-005-E01` |
| COL-UR05-DIAG-E02 | 并发或可靠性 | NATS 可达但样本未真实发布 | 不能仅用 TCP 检查宣称链路成功 | 独立证据确认业务消息 | `COL-SC-005-E02` |
| COL-UR05-MET-E01 | 依赖或输入 | 指标源缺失或窗口非法 | 明确不可得/拒绝，禁止伪造零 | 恢复采集 | `COL-SC-006-E01` |
| COL-UR05-MET-E02 | 并发或可靠性 | 指标队列拥塞或超出预算 | 限界丢弃并计数，不阻断采集 | 观测恢复后对账 | `COL-SC-006-E02` |

非法参数、越权、截止时间或关闭按 Common 错误语义返回；设备不可达、权限不足或缺乏下游证据时明确未验证边界；统计窗口为空、资源不可采、NATS 故障或重启时明确无效或缺口。不得虚报已持久化、已启停或已发布。

### 1.1.6 UR-06 配置获取与安全 Reload

#### 1.1.6.1 基本信息与触发方式

<p class="table-caption">表 1-24 UR-06 配置获取与安全 Reload：基本信息与触发方式</p>

| 要素 | 内容 |
|---|---|
| 请求方 | CLI、Collector 进程启动 |
| 触发 | 启动时获取配置；CLI 显式 Reload；不订阅 NATS 配置广播 |
| 输入 | Configuration Endpoint、`service_id`、全局配置 Hash 及完整引用对象 |
| 反馈 | 配置校验、活动全局 config_hash、重启要求和受影响设备实际结果 |
| 输出 | 生效的内存配置与采集计划 |

#### 1.1.6.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["启动或显式 Reload"]) --> B["从 Configuration gRPC 读取配置闭包"]
    B --> C{"完整校验通过?"}
    C -->|否| X["启动等待有效配置或保留现有内存配置"]
    C -->|是| D{"是否涉及不可热更字段?"}
    D -->|是| R["返回 RESTART_REQUIRED，保留旧运行参数"]
    D -->|否| E["受影响设备安全边界切换"]
    E --> F["返回实际生效 Hash 与结果"]
```

<p class="figure-caption">图 1-8 Collector 配置获取与显式生效</p>

#### 1.1.6.3 业务规则

- 启动和显式 Reload 均复用 Core 配置客户端，一次获取完整 CollectorRuntimeConfig 及同一快照的全局 config_hash；配置模型见第9章。
- 仅保存一份活动内存配置，不持久化配置快照；临时候选对象只存在于单次 Reload 事务内。
- 启动未取得有效配置不得 READY；按4.2.1等待并重试。运行中 Configuration 断联时保持旧配置运行。
- Reload 依4.4.1执行，四态响应见7.3。全局 Hash 相同不改变活动配置；Hash 改变而本模块 DTO 不变时仅更新生效标记，返回 RELOAD_APPLIED，不重建资源。
- 候选失败或需重启时保留旧活动 DTO/Hash；不混合新旧点表，不自动重启、不订阅配置广播、不周期自动对账。运行期任务启停不回写 Configuration。

#### 1.1.6.4 关键约束

配置提交者是 Configuration，Collector 不执行持久化业务配置发布。Reload 与 Start/Stop、Watchdog 在同一设备安全边界串行协调；多设备局部失败须逐设备报告，不可伪报全局完成。

#### 1.1.6.5 可配置参数

引导参数及业务配置见第9章；全局 config_hash 是生效身份，不是可配置参数。

#### 1.1.6.6 异常及处理

<p class="table-caption">表 1-25 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| COL-UR06-E01 | 依赖或输入 | 配置不可达、非法或全局 Hash 无法获取 | 保留旧生效快照；不虚报应用 | 获得可校验的配置与全局 Hash | `COL-SC-004-E01` |
| COL-UR06-E02 | 并发或可靠性 | Reload 时采集 I/O 仍在途 | 不得混发两个点表版本的样本 | 在安全边界完成切换 | `COL-SC-004-E02` |

### 1.1.7 UR-07 模块生命周期与故障恢复

#### 1.1.7.1 基本信息与触发方式

<p class="table-caption">表 1-26 UR-07 生命周期基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方 | 进程管理器、CLI、部署系统 |
| 触发 | 冷启动、正常停止、重启、异常进程退出后的恢复 |
| 输入 | 已提交的运行配置、服务身份、依赖状态、生命周期操作及超时预算 |
| 输出 | 实际运行状态、资源清理结果、恢复结果和明确失败原因 |
| 主要关联用例 | UC-04 / COL-SC-008 |

#### 1.1.7.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["启动或重启请求"] --> B["从 Configuration 获取并校验完整配置"]
    B --> C{"配置及依赖允许就绪？"}
    C -->|是| D["初始化资源并恢复安全的运行意图"]
    D --> E["就绪并处理业务"]
    C -->|否| F["报告失败或降级，不伪报 READY"]
    E --> G["收到停止、重启或故障恢复事件"]
    G --> H["拒绝新的业务受理并处理在途任务"]
    H --> I["释放资源并报告最终状态"]
    I --> A
```

<p class="figure-caption">图 1-9 UR-07 模块生命周期业务流程</p>

#### 1.1.7.3 业务规则

生命周期由唯一运行管理者协调，冷启动与重启从 Configuration 获取权威配置并校验，随后初始化协议、消息通道及业务任务。停止时先禁止新任务受理，再按有界超时处理、取消或安全保存在途任务，最后关闭连接。异常恢复必须基于有效持久许可、当前进程意图与实际外部状态，不能重放结果未知的非幂等操作。对外状态必须来自真实运行事实，不以 Docker Running 或配置 enabled 冒充业务 READY。

#### 1.1.7.4 关键约束

**进程与配置生命周期（契约见第7、9章）：** 本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置获取和显式 Reload 的行为见 UR-06，接口契约见第7章。

启动、停止、重启互斥；并发重复请求幂等；只允许拥有资源所有权的进程关闭对应会话。重启不得丢失已接受且承诺持久化的工作；未明确完成的外部 I/O 不得无证明地重新执行。服务状态、依赖故障和活动全局 Hash 与 Common 的 `GetServiceStatus`、`GetConfig` 保持一致。

#### 1.1.7.5 可配置参数

使用本模块第 9 章定义的启动依赖、任务并发数、停止等待与超时预算，不新建另一份配置权威；未定义的超时参数不得以臆造固定数值作为验收阈值。

#### 1.1.7.6 异常及处理

<p class="table-caption">表 1-27 UR-07 生命周期异常及处理</p>

| 异常 ID | 类型 | 触发条件 | 处置及影响 | 恢复条件 | 覆盖场景 |
|---|---|---|---|---|---|
| COL-UR07-E01 | 启动及依赖 | 配置缺失、损坏或依赖不可用 | 拒绝 READY，报告依赖错误，已建立的资源按所有权回收 | 配置有效且依赖恢复 | UC-04 / COL-SC-008-E01 |
| COL-UR07-E02 | 并发及恢复 | 在途操作未完成而收到停止/重启 | 安全截止处理、记录未知结果，不重复执行非幂等操作 | 原执行状态证实或进入明确保守恢复 | UC-04 / COL-SC-008-E02 |

## 1.2 功能需求

<p class="table-caption">表 1-28 功能需求：字段与验收约束</p>

| ID | 可检验要求 | 来源 |
|---|---|---|
| COL-FR-01 | 使用 Core 公开 Driver 建立和安全收敛 ADS/Modbus/IEC104 会话，独立观测设备状态 | UR-01 |
| COL-FR-02 | 在 Task/Service/Farm/Device 许可下实现唯一设备采集任务和真实状态管理 | UR-02 |
| COL-FR-03 | 采集和标准化 POLL/SUBSCRIBE/LISTEN 输入，保留质量、采样时标和身份 | UR-03 |
| COL-FR-04 | 通过正式 SampleBatch 向 NATS Core/JetStream 发布，区分 Ack 与下游交付 | UR-04 |
| COL-FR-05 | 实现 Common 九项和 Collector 专属 RPC，返回真实状态、指标、事件和诊断 | UR-05 |
| COL-FR-06 | 启动和显式 Reload 使用 Configuration 强类型 DTO 和唯一全局 config_hash，并按四态报告实际生效 | UR-06 |
| COL-FR-07 | 宿主管理 Core Session 和 Native I/O，保证退出、重连、更新的终态可判定 | UR-07 |

## 1.3 性能需求

<p class="table-caption">表 1-29 性能需求：字段与验收约束</p>

| ID | 性能与测量约束 | 来源 |
|---|---|---|
| COL-PR-01 | 分别测量采集周期精度、漏采、P50/P95/P99；无批准阈值时探索可重复稳定上限 | UR-02、03 |
| COL-PR-02 | 测量 NATS/JetStream 发布确认率、排队和积压及资源有界性 | UR-04 |
| COL-PR-03 | 测量 Core Session 恢复和终止耗时、原生资源回收及隔离行为 | UR-01、07 |

本节关闭 UR-01～07中"有界、及时、合理"等不可验收表述。未特别说明时，时间单位均为秒；配置默认值取自最新Configuration 返回的 Collector 运行配置；容量型约束由本设计及已批准的验收基线共同确定。

<p class="table-caption">表 1-30 Collector 定量约束基线</p>

| 对象 | 默认值 / 上限 | 边界与验收条件 |
| --- | --- | --- |
| 设备连接超时 | 10 s | 单设备连接超过期限返回超时；不得阻塞其他设备 |
| 单次协议读取超时 | 5 s | 调用方可先返回超时，但底层 I/O 未安全结束前资源所有权不释放 |
| Watchdog 周期 | 5 s | 仅检查并恢复 `desired_state=START` 的设备 |
| 健康检查超时 | 1 s | 超时记本次健康检查失败，不直接证明底层连接已安全关闭 |
| 正常关闭期限 | 30 s | 超期必须报告未收敛资源；不得宣称全部安全释放 |
| 阻塞 I/O 线程池 | 32 workers | 不允许无界创建线程；耗尽时排队/背压，不在事件循环执行阻塞 I/O |
| Realtime 最大新鲜度 | 500 ms | 超过该新鲜度的 realtime 样本按发布策略丢弃并计数，不补发历史 |
| Metrics 窗口 | 60 / 300 / 3600 s | 仅按已完成窗口或明确查询窗口统计 |
| Metrics 发布周期 | 60 s | 发布失败不得阻塞采集 |
| Metrics 最大滞留 | 300 s | 从窗口结束时刻起计算，超期待发快照丢弃并计数 |
| 事件容量 | 1000 条 | 满后淘汰最旧事件并增加淘汰计数 |
| Metrics 待发容量 | 120 条 | 满后淘汰最旧待发统计消息，不允许无界增长 |
| Configuration 事务 | 所有 Task | 持久化、写事务串行与引用检查由 Configuration 执行；Collector 只读取和执行 |
| 设备运行实例 | 每设备 1 个 | 任一时刻最多一个采集句柄；旧 I/O 未安全结束或隔离前禁止创建冲突句柄 |

POLL 采用 fixed-rate、不重入。在同一运行实例、同一启用窗口中，以已到期计划时隙为统计对象，排除停止及禁用区间。

<p class="table-caption">表 1-31 POLL 指标符号</p>

| 符号 | 含义 | 类型 / 单位 |
|---|---|---|
| $N_{\mathrm{plan}}$ | 已到期计划时隙数 | 非负整数 / 次 |
| $N_{\mathrm{start}}$ | 实际开始执行的时隙数 | 非负整数 / 次 |
| $N_{\mathrm{skip}}$ | 因上轮尚未结束而跳过的时隙数 | 非负整数 / 次 |
| $r_{\mathrm{miss}}$ | 轮询漏采率 | 标量 / 无量纲，0～1 或未定义 |

各计数在时隙裁决时增加一次，必须满足：

$$
N_{\mathrm{plan}} = N_{\mathrm{start}} + N_{\mathrm{skip}}
$$

<p class="formula-caption">式（1-1）POLL 计划时隙守恒</p>

漏采率只对 POLL 定义：

$$
r_{\mathrm{miss}} =
\begin{cases}
\dfrac{N_{\mathrm{skip}}}{N_{\mathrm{plan}}}, & N_{\mathrm{plan}} > 0 \\
\text{undefined}, & N_{\mathrm{plan}} = 0
\end{cases}
$$

<p class="formula-caption">式（1-2）POLL 漏采率</p>

例如有效窗口内计划 10 次、开始 8 次、跳过 2 次，漏采率为 20%；无计划时隙时不返回该指标。SUBSCRIBE/LISTEN 没有计划周期，不计算 $N_{\mathrm{plan}}$ 和 $r_{\mathrm{miss}}$，避免制造伪指标。上述默认值可通过后续受控配置版本调整；调整时必须同步修改需求约束、配置Schema、测试边界和验收基线。

## 1.4 可靠性需求

<p class="table-caption">表 1-32 可靠性需求：字段与验收约束</p>

| ID | 可观察判据 | 来源 |
|---|---|---|
| COL-RR-01 | 设备故障隔离、旧会话回调不污染新代次；UNKNOWN 不伪报成功 | UR-01、03、07 |
| COL-RR-02 | STOP 门禁阻止新采样；Reload FAILED/RESTART_REQUIRED 保留旧有效 DTO、Hash 和运行资源 | UR-02、06 |
| COL-RR-03 | JetStream PubAck 不表示 Sink/Storage/TDengine 最终入库 | UR-04 |
| COL-RR-04 | 终止时在途 I/O、订阅及发送资源或确认收敛，或明确隔离并提供证据 | UR-07 |

## 1.5 安全需求

<p class="table-caption">表 1-33 安全需求：字段与验收约束</p>

| ID | 可观察判据 | 来源 |
|---|---|---|
| COL-SR-01 | 服务/设备/Task gRPC 鉴权与权限校验；未经授权不得改变采集或发送控制命令 | UR-02、05 |
| COL-SR-02 | Collector 不对设备执行写控制；主动诊断只读、有界且不越权 | UR-01、03、05 |
| COL-SR-03 | 不访问 Configuration SQLite 源表、不持有管理员 Bearer、不泄露连接凭据 | UR-05、06 |

## 1.6 横切能力需求

<p class="table-caption">表 1-34 横切能力需求：字段与验收约束</p>

| ID | 可观察判据 | 来源 |
|---|---|---|
| COL-CR-01 | Core 负责公共通信和基础观测，Collector 管理业务任务与资源拥有关系 | UR-01、05、07 |
| COL-CR-02 | Metrics/Events/Watch 使用真实计数窗口及有界流控，不改变采样行为 | UR-04、05 |

## 1.7 总—分一致性检查

<p class="table-caption">表 1-35 总—分一致性检查：字段与验收约束</p>

| UR | 分类需求 | UC / TC |
|---|---|---|
| UR-01 | FR-01、PR-03、RR-01、SR-02、CR-01 | UC-01、04 / TC-01、04 |
| UR-02 | FR-02、PR-01、RR-02、SR-01 | UC-01、02、04 / TC-01、02、04 |
| UR-03 | FR-03、PR-01、RR-01、SR-02 | UC-01 / TC-01 |
| UR-04 | FR-04、PR-02、RR-03、CR-02 | UC-01、04 / TC-01、04 |
| UR-05 | FR-05、SR-01～03、CR-01～02 | UC-02、03 / TC-02、03 |
| UR-06 | FR-06、RR-02、SR-03 | UC-02 / TC-02 |
| UR-07 | FR-07、PR-03、RR-01、04、CR-01 | UC-04 / TC-04 |

# 2. 用例视图

## 2.1 系统上下文图

100 ms 工况按单调时钟固定调度，保留 UTC 微秒时标。分别核算调度迟滞、读取耗时、迟到丢弃与跳过槽位，区分记录缺失和已发布的缺测标志。

**编号说明：**COL-SC-001～008 是正式技术场景，归属第 2.2 节的 COL-UC-01～04，并由第 10.2 节验收。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    OPS["E1 CLI / 管理客户端"] -->|"管理请求"| COL["P0 Collector"]
    COL -->|"管理响应及状态流"| OPS
    PM["E2 进程管理器"] -->|"生命周期事件"| COL
    COL -->|"配置请求"| CFG["E3 Configuration Service"]
    CFG -->|"运行 DTO / 全局 Hash"| COL
    COL -->|"协议读取 / 订阅请求"| DEV["E4 现场设备"]
    DEV -->|"协议样本 / 会话结果"| COL
    COL -->|"SampleBatch / 指标 / 授权诊断消息"| N["E5 NATS / JetStream"]
    N -->|"发布结果"| COL
```

<p class="figure-caption">图 2-1 Collector 系统上下文图</p>

## 2.2 业务场景与完整用例

以外部业务目标归并四项 UC，既有八个用例的完整活动图和场景输入保留为稳定 SC。一个 UC 可覆盖多个 UR，一项 UR 可由多个 UC 验证，异常和恢复由 SC 分支表达。

<p class="table-caption">表 2-1 归并 UC、保留 SC 及异常覆盖（UC、完整业务目标）</p>

| UC | 完整业务目标 | 来源 UR | 完整 SC |
|---|---|---|---|
| `COL-UC-01` | 真实设备连接、采集并发布数据 | UR-01～04 | `COL-SC-001`、`COL-SC-002`、`COL-SC-003` |
| `COL-UC-02` | 采集任务与配置安全管理 | UR-02、UR-05、UR-06 | `COL-SC-002`、`COL-SC-004`、`COL-SC-007` |
| `COL-UC-03` | 诊断数据通路及运行指标 | UR-05 | `COL-SC-005`、`COL-SC-006`、`COL-SC-007` |
| `COL-UC-04` | 故障隔离与服务生命周期恢复 | UR-01、UR-02、UR-04、UR-07 | `COL-SC-001`、`COL-SC-002`、`COL-SC-008` |

<p class="table-caption">表 2-2 归并 UC、保留 SC 及异常覆盖（第一章异常、明确 SC 分支）</p>

| 第一章异常 | 明确 SC 分支 | 可观察验收 |
|---|---|---|
| `COL-UR01-E01` | `COL-SC-001-E01` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR01-E02` | `COL-SC-001-E02` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR02-E01` | `COL-SC-002-E01` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR02-E02` | `COL-SC-002-E02` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR03-E01` | `COL-SC-003-E01` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR03-E02` | `COL-SC-003-E02` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR04-E01` | `COL-SC-003-E01` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR04-E02` | `COL-SC-003-E02` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR05-E01` | `COL-SC-007-E01` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR05-E02` | `COL-SC-007-E02` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR06-E01` | `COL-SC-004-E01` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR06-E02` | `COL-SC-004-E02` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR05-DIAG-E01` | `COL-SC-005-E01` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR05-DIAG-E02` | `COL-SC-005-E02` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR05-MET-E01` | `COL-SC-006-E01` | 实际协议读/发布证据、拒绝、状态和安全恢复 |
| `COL-UR05-MET-E02` | `COL-SC-006-E02` | 指标拥塞受控丢弃，不阻断采集 |
| `COL-UR07-E01` | `COL-SC-008-E01` | 配置不可用时不 READY，恢复后正常启动 |
| `COL-UR07-E02` | `COL-SC-008-E02` | 停止时在途 I/O 收敛或隔离，不虚报完成 |

### 2.2.1 UC-01 真实设备连接、采集并发布数据

<p class="table-caption">表 2-3 UC-01 真实设备连接、采集并发布数据：字段与验收约束</p>

| 项目 | 完整业务场景 |
|---|---|
| 请求/触发 | 合法且已使能的采集 Task 到达轮询周期、收到协议推送或授权读请求 |
| 正常流 | 校验 DTO、Task → 使用 Core Driver 连接/采样 → 逐点标准化质量与时间 → 组织 SampleBatch → NATS 真实发布 |
| 失败与恢复 | 断线、超时、非法质量、NATS 不确认时保留真实 UNKNOWN/失败；旧原生 I/O 清理后，允许的 Task 才可安全恢复 |
| 追溯 | UR-01～04；COL-SC-001/002/003；COL-TC-01 |

<p class="table-caption">表 2-4 UC-01 工况与可观察结果</p>

| 分支 | 前置条件及触发 | 可观察后置结果 | 关联异常 |
|---|---|---|---|
| UC-01-S01 | 有效设备及计划；真实协议采样 | 一源事件按契约形成批次；独立核对质量、值和时标 | UR-01～04 |
| UC-01-S02 | 设备不可达、旧会话未释放 | 无冲突会话或错误新采样；恢复后重新连接 | COL-UR01-E01/E02 |
| UC-01-S03 | 任务禁用、并发启停 | 拒绝禁用任务；同设备最多一个采集句柄 | COL-UR02-E01/E02 |
| UC-01-S04 | 质量异常、点表失配 | 保留缺测质量，不填零、不混合身份；恢复后新样本正确 | COL-UR03-E01/E02 |
| UC-01-S05 | NATS 断联、PubAck 未确认、Outbox 满 | 有界丢弃或拒绝；已持久受理批次原样恢复 | COL-UR04-E01/E02 |

### 2.2.2 UC-02 采集任务与配置安全管理

<p class="table-caption">表 2-5 UC-02 采集任务与配置安全管理：字段与验收约束</p>

| 项目 | 完整业务场景 |
|---|---|
| 请求/触发 | 授权 Task Start/Stop 或 Common.ReloadConfig |
| 正常流 | 任务控制只校验活动许可及运行期 CAS；Reload 另行获取类型化配置及全局 Hash，安全切换后反馈实际状态 |
| 失败与恢复 | 失联/不合法 DTO 不切换已生效配置；静态资源无法热更时返回 RESTART_REQUIRED；解除故障后由授权者显式重试 |
| 追溯 | UR-02、05、06；COL-SC-002/004/007；COL-TC-02 |

<p class="table-caption">表 2-6 UC-02 工况与可观察结果</p>

| 分支 | 前置条件及触发 | 可观察后置结果 | 关联异常 |
|---|---|---|---|
| UC-02-S01 | 有效许可；StartTask/StopTask | 仅内存意图更新；源表不变，实际状态可查 | UR-02 |
| UC-02-S02 | 同 Hash；或仅其他 Service 配置改变 | 分别 UNCHANGED、APPLIED；资源不重建 | UR-06 |
| UC-02-S03 | 有效周期或点表变化 | APPLIED；单次原子提交，无混合样本 | UR-06 |
| UC-02-S04 | Configuration 断联、非法 DTO、静态字段变更 | FAILED 或 RESTART_REQUIRED；旧活动 Hash 不变 | COL-UR06-E01 |
| UC-02-S05 | Reload 并发、旧 I/O 未收敛、资源准备失败 | 串行化、安全回退或隔离；恢复后可重试 | COL-UR06-E02、COL-UR02-E02 |
| UC-02-S06 | 非法任务、越权或 RPC 取消 | 明确拒绝或真实受理状态，无配置写入 | COL-UR02-E01、COL-UR05-E01/E02 |

### 2.2.3 UC-03 诊断数据通路及运行指标

<p class="table-caption">表 2-7 UC-03 诊断数据通路及运行指标：字段与验收约束</p>

| 项目 | 完整业务场景 |
|---|---|
| 请求/触发 | Diagnose、GetMetrics、GetEvents、Watch |
| 正常流 | 查询真实分段诊断/采样与发布指标 → 按 Common 正式消息返回有限窗口数据与状态帧 |
| 失败与恢复 | 授权拒绝、数据无证据或 Watch GAP 按真实状态报告，不额外触发采样；恢复后重新查询或订阅 |
| 追溯 | UR-05；COL-SC-005/006/007；COL-TC-03 |

<p class="table-caption">表 2-8 UC-03 工况与可观察结果</p>

| 分支 | 前置条件及触发 | 可观察后置结果 | 关联异常 |
|---|---|---|---|
| UC-03-S01 | 真实通路、已知计数窗口 | 诊断证据、指标及事件可独立复算 | UR-05 |
| UC-03-S02 | 设备不可达、NATS 可达但无发布证据 | 定位失败阶段，不虚报链路成功 | COL-UR05-DIAG-E01/E02 |
| UC-03-S03 | 空窗口、非法窗口、指标拥塞 | 缺项或拒绝，受控丢弃计数，不阻塞采集 | COL-UR05-MET-E01/E02 |
| UC-03-S04 | Watch 慢消费者、非法过滤、取消或越权 | Gap 或拒绝，释放订阅，不触发采样 | COL-UR05-E01/E02 |

### 2.2.4 UC-04 故障隔离与服务生命周期恢复

<p class="table-caption">表 2-9 UC-04 故障隔离与服务生命周期恢复：字段与验收约束</p>

| 项目 | 完整业务场景 |
|---|---|
| 请求/触发 | 冷启动、SIGTERM、设备/NATS 故障、资源健康变化 |
| 正常流 | 等待合法配置 → 装配宿主与 Core Session → 启动许可 Task → 停机排空 I/O、Task、Publisher 与 Executor |
| 失败与恢复 | 缺配置不 READY；原生 I/O 未终结不可假报 CLOSED；重启重新从 Configuration 加载配置 |
| 追溯 | UR-01、02、04、07；COL-SC-001/002/008；COL-TC-04 |

<p class="table-caption">表 2-10 UC-04 工况与可观察结果</p>

| 分支 | 前置条件及触发 | 可观察后置结果 | 关联异常 |
|---|---|---|---|
| UC-04-S01 | 有效配置；冷启动及 SIGTERM | 正常启停并释放资源 | UR-07 |
| UC-04-S02 | 启动前 Configuration 不可用或非法 | 不 READY；恢复后启动；等待期停止不初始化业务 | COL-UR07-E01 |
| UC-04-S03 | 在途原生 I/O、未确认可靠批次、停止请求 | 安全收敛或隔离；已受理批次不丢 | COL-UR07-E02、COL-UR04-E01/E02 |
| UC-04-S04 | 断线、并发 STOP、重启 | 不复活 STOP；重启取得新权威配置 | COL-UR01-E01/E02、COL-UR02-E01/E02 |

## 2.3 关键业务交互

### 2.3.1 COL-SC-001 连接现场设备并保持会话可用

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["选择已配置设备"] --> B["建立协议会话"]
B --> C{"连接可用?"}
C -->|否| D["返回连接故障，监测后重试"]
C -->|是| E["确认连接并持续健康检查"]
E --> F{"断线?"}
F -->|是| G["安全回收旧会话并重连"]
F -->|否| H["保持连接状态"]
G --> E
```

<p class="figure-caption">图 2-2 COL-SC-001 业务活动图</p>

<p class="table-caption">表 2-11 COL-SC-001 用例说明与规定场景</p>

| 要素 | 内容 |
| --- | --- |
| 参与者 | 运维人员、进程管理器、现场设备 |
| 业务目标 | 设备建立协议会话并可监测健康 |
| 前置条件 | 设备配置有效，服务已就绪 |
| 主要异常 | 设备配置缺失；连接超时；协议握手失败；健康检查失败 |
| 后置条件 | 连接状态真实可查询；其他设备不受单台故障影响 |
| 关联需求 | UR-01、UR-02 |
| COL-SC-001-S01 主流程 | ADS、Modbus TCP、IEC104 分别连接与检查 |
| COL-SC-001-S02 关键边界 | 禁用设备、地址错误、重复连接请求 |
| COL-SC-001-S03 异常与恢复 | 断线、连接超时、Watchdog 重连及恢复隔离 |

### 2.3.2 COL-SC-002 启动、停止设备采集并维持运行意图

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["选择设备并请求 START/STOP"] --> B["校验设备与版本"]
B --> C{"有效配置许可与运行期 CAS 通过?"}
C -->|否| X["拒绝并保持原状态"]
C -->|是| D["在本进程安全设置运行期意图；不写 Configuration"]
D --> E{"START 还是 STOP?"}
E -->|START| F["连接可用则启动唯一采集句柄"]
E -->|STOP| G["安全关闭句柄并禁止恢复"]
F --> H["返回真实状态与待收敛原因"]
G --> H
```

<p class="figure-caption">图 2-3 COL-SC-002 业务活动图</p>

<p class="table-caption">表 2-12 COL-SC-002 用例说明与规定场景</p>

| 要素 | 内容 |
| --- | --- |
| 参与者 | CLI、授权客户端 |
| 业务目标 | 目标设备按 START/STOP 收敛，重启/断线不篡改意图 |
| 前置条件 | 设备存在、活动全局 Hash 有效 |
| 主要异常 | 运行期 CAS 冲突；持久许可禁用；断线；并发启停 |
| 后置条件 | 返回本进程运行期意图和真实状态；STOP 期间不被 Watchdog 复活，进程重启重新按 Configuration enabled 初始化 |
| 关联需求 | UR-02、UR-03 |
| COL-SC-002-S01 主流程 | START 持续采样，STOP 安全停采 |
| COL-SC-002-S02 关键边界 | 重复启停、START 断线、同设备互斥 |
| COL-SC-002-S03 异常与恢复 | 手动 STOP 与 Watchdog/Reload 交叉、关闭中 I/O 未结束 |

### 2.3.3 COL-SC-003 从现场完整采样并发布 NATS

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["设备运行 START"] --> B{"采集模式"}
B -->|POLL| C["周期读取全部动态点"]
B -->|SUBSCRIBE| D["接收通知"]
B -->|LISTEN| E["接收自发上送"]
C --> F["核对原生协议标量、来源点身份、质量及时间"]
D --> F
E --> F
F --> G{"数据有效?"}
G -->|否| X["报告测点错误"]
G -->|是| H["发布 NATS 或 JetStream"]
H --> I["区分明确确认、失败与未知"]
```

<p class="figure-caption">图 2-4 COL-SC-003 业务活动图</p>

<p class="table-caption">表 2-13 COL-SC-003 用例说明与规定场景</p>

| 要素 | 内容 |
| --- | --- |
| 参与者 | 运维人员、现场设备、NATS |
| 业务目标 | 动态样本连同时间/质量与点身份进入配置的 NATS 通道 |
| 前置条件 | 采集任务 START，设备及点表生效 |
| 主要异常 | 单点错误、超期轮询、订阅失效、NATS 故障 |
| 后置条件 | 采样与交付边界分开计数；无 Sink 入库保证 |
| 关联需求 | UR-03、UR-04 |
| COL-SC-003-S01 主流程 | POLL、SUBSCRIBE、LISTEN 的真实采集与发布 |
| COL-SC-003-S02 关键边界 | 点表部分错误、采样重排、调度超期；ReadPoints 主动读点、IEC104 总召及缺失点 |
| COL-SC-003-S03 异常与恢复 | 设备故障、重连、NATS 断开及恢复、发布未确认 |

### 2.3.4 COL-SC-004 获取配置并安全 Reload

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["启动或 CLI 发起 Reload"]) --> B["从 Configuration 读取当前配置"]
    B --> C{"数据与引用完整?"}
    C -->|否| X["启动等待有效配置或保持旧内存配置"]
    C -->|是| D{"需要服务重启?"}
    D -->|是| R["报告 RESTART_REQUIRED"]
    D -->|否| E["设备级安全切换与报告"]
```

<p class="figure-caption">图 2-5 COL-SC-004 读取、校验和安全生效配置</p>

<p class="table-caption">表 2-14 COL-SC-004 获取配置并安全 Reload：模块业务功能</p>

| 要素 | 说明 |
|---|---|
| 参与者 | CLI、Configuration Service |
| 业务目标 | 启动加载完整配置、显式 Reload 并维持采集安全 |
| 前置条件 | Configuration 可达，服务身份明确，数据库引用完整 |
| 异常 | 断联、引用缺失、配置校验失败、需重启、设备局部切换失败 |
| 后置条件 | 记录内存实际全局 Hash，失败不得覆盖已生效配置 |
| 关联需求 | UR-01、UR-02、UR-06 |
| COL-SC-004-S01 | 启动获取并校验业务闭包 |
| COL-SC-004-S02 | 更新后手动 Reload 或返回 RESTART_REQUIRED |
| COL-SC-004-S03 | Configuration 断联、设备切换异常与旧值保持 |

### 2.3.5 COL-SC-005 诊断设备到 NATS 的实际链路

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["选择设备、点位与诊断范围"] --> B{"存在可执行的检查?"}
B -->|否| X["返回未执行/未知"]
B -->|是| C["检查网络与端口"]
C --> D["检查协议和测点交互"]
D --> E["核对编码及 NATS 可用性"]
E --> F{"获准隔离发布验证?"}
F -->|是| G["发送测试消息并核对确认"]
F -->|否| H["标注未验证发布"]
G --> I["返回分阶段证据与局限"]
H --> I
```

<p class="figure-caption">图 2-6 COL-SC-005 业务活动图</p>

<p class="table-caption">表 2-15 COL-SC-005 用例说明与规定场景</p>

| 要素 | 内容 |
| --- | --- |
| 参与者 | CLI、授权诊断客户端 |
| 业务目标 | 定位网络、协议、采样、编码与发布的失败阶段 |
| 前置条件 | 诊断范围与目标已指定 |
| 主要异常 | 设备不可达；无诊断点；未授权发布；NATS 超时 |
| 后置条件 | 返回实际检查、未检查及最终可证实结论 |
| 关联需求 | UR-03、UR-04、UR-05 |
| COL-SC-005-S01 主流程 | 逐段网络、协议、采样、NATS 检查 |
| COL-SC-005-S02 关键边界 | 安全只读、隔离 Subject、下游入库不在验证范围 |
| COL-SC-005-S03 异常与恢复 | 空诊断计划、超时取消、协议异常与发布错误 |

### 2.3.6 COL-SC-006 查看采集与发布指标

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["选择指标对象与窗口"] --> B["查询 Metrics 快照"]
B --> C{"对象与窗口有效?"}
C -->|否| X["返回合法性错误"]
C -->|是| D{"存在有效样本?"}
D -->|否| E["返回无样本或已过期"]
D -->|是| F["返回值、单位、时间与窗口"]
F --> G["查看异常、速率与资源"]
```

<p class="figure-caption">图 2-7 COL-SC-006 业务活动图</p>

<p class="table-caption">表 2-16 COL-SC-006 用例说明与规定场景</p>

| 要素 | 内容 |
| --- | --- |
| 参与者 | 运维人员、授权监控客户端 |
| 业务目标 | 检查设备、任务、质量、调度、发布及资源状况 |
| 前置条件 | 运行统计接口可用 |
| 主要异常 | 空窗口、指标过期、标签超限、重启 |
| 后置条件 | 返回可信数据与不可用标志，不触发 PLC 读 |
| 关联需求 | UR-05 |
| COL-SC-006-S01 主流程 | 当前状态、累计和移动窗口指标查询 |
| COL-SC-006-S02 关键边界 | 空窗口、计数分子分母、维度容量 |
| COL-SC-006-S03 异常与恢复 | 采集失败、NATS 故障、统计重置与资源限制 |

### 2.3.7 COL-SC-007 通过正式 gRPC 管理和查询服务

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["gRPC 客户端调用正式 Proto"] --> B["校验认证、权限与参数"]
B --> C{"合法?"}
C -->|否| X["返回正式错误"]
C -->|是| D["调用对应业务服务"]
D --> E{"结果确定?"}
E -->|成功| F["返回正式 Response"]
E -->|明确失败| G["返回失败原因"]
E -->|未收敛| H["返回可证实进度及状态"]
```

<p class="figure-caption">图 2-8 COL-SC-007 业务活动图</p>

<p class="table-caption">表 2-17 COL-SC-007 用例说明与规定场景</p>

| 要素 | 内容 |
| --- | --- |
| 参与者 | CLI、授权 gRPC 客户端 |
| 业务目标 | 通过 contracts 正式接口获得可信结果 |
| 前置条件 | Server 启动、Proto 与安全凭据有效 |
| 主要异常 | 认证失败、非法输入、不支持 RPC、超时取消 |
| 后置条件 | 成功、明确失败与未收敛状态可区分 |
| 关联需求 | UR-05、UR-06 |
| COL-SC-007-S01 主流程 | 目标 CommonService 9 + CollectorService 11 分别调用及真实结果返回 |
| COL-SC-007-S02 关键边界 | 认证授权、参数、分页、optional/oneof 与并发限制 |
| COL-SC-007-S03 异常与恢复 | 期限取消、业务未收敛、服务关闭 |

### 2.3.8 COL-SC-008 启动、关闭、重启与故障恢复服务

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["进程管理器启动 Collector"] --> B["校验配置和依赖引用"]
B --> C{"有效?"}
C -->|否| X["报告未就绪，等待有效配置"]
C -->|是| D["初始化设备、发布器和 gRPC"]
D --> E["持久 enabled 许可有效且本进程意图 START 才恢复实例"]
E --> F{"关闭或异常发生?"}
F -->|正常关闭| G["拒绝新业务并逆序安全退出"]
F -->|异常重启| H["向 Configuration 重新获取配置"]
H --> E
```

<p class="figure-caption">图 2-9 COL-SC-008 业务活动图</p>

<p class="table-caption">表 2-18 COL-SC-008 用例说明与规定场景</p>

| 要素 | 内容 |
| --- | --- |
| 参与者 | 进程管理器、运维人员 |
| 业务目标 | 服务可用且停机释放资源，重启按期望状态恢复 |
| 前置条件 | Configuration 当前 Service/Task/Instance/PointTable 有效且引用完整 |
| 主要异常 | 配置无效、设备掉线、NATS 故障、阻塞底层 I/O |
| 后置条件 | 就绪状态真实，STOP 不复活，退出安全且不虚报完成 |
| 关联需求 | UR-01、UR-02、UR-03、UR-04 |
| COL-SC-008-S01 主流程 | 正常启动、按 START 初始化、关闭释放资源 |
| COL-SC-008-S02 关键边界 | 设备部分失败、启动/停止重叠、配置待重启 |
| COL-SC-008-S03 异常与恢复 | 进程异常退出重启、设备恢复、NATS 恢复、未结束 I/O |

## 2.4 用例覆盖检查

### 2.4.1 原始需求与用例场景的验收边界

COL-UC-01～04 各自覆盖完整业务目标的正常、边界、异常与恢复；COL-SC-001～008 为这些用例下可复用的技术工况，不单独增加正式 UC 或 TC。每项原始需求异常必须至少对应一个 UC 工况；被测服务的实际状态、禁止副作用与恢复事实均应可观察。ADS 等协议端点不具备时，相应互操作验收标记 BLOCKED/NOT_RUN，不得以 Mock 通过替代。

### 2.4.2 场景验收要求

<p class="table-caption">表 2-19 用例视图：模块业务功能</p>

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 按照 task_collector 对同 Farm 的设备进行真实协议采样，形成具有身份、时标、数据质量的 SampleBatch，分别投递至 NATS Core Realtime 和 JetStream Reliable。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

#### 2.4.2.1 用例级验收边界

按照第 2.2 节四个正式 UC 组织验收；协议模式、任务、发布、诊断和全部异常均纳入相应 UC 的工况与恢复检查，不再另造 COL-UC-001～011 和独立 TC 编号。具体统一测试表达见 §10.2。

### 2.4.3 需求、用例与异常双向覆盖核查

<p class="table-caption">表 2-20 归并需求—用例—异常覆盖矩阵</p>

| 原始需求 | 最小关联用例/场景 | 正常及异常覆盖内容 |
|---|---|---|
| UR-01 | COL-UC-01/COL-UC-04 | 连接、依赖失效与恢复 |
| UR-02 | COL-UC-01/COL-UC-02/COL-UC-04 | 任务幂等启停 |
| UR-03 | COL-UC-01 | 采样、缺测与质量 |
| UR-04 | COL-UC-01/COL-UC-04 | 发布、Ack 与背压 |
| UR-05 | COL-UC-02/COL-UC-03 | 九项公共与专属 RPC、诊断/指标异常 |
| UR-06 | COL-UC-02 | 配置候选、Reload 与回滚 |
| UR-07 | COL-UC-04/COL-SC-008 | 冷启动、关闭、重启、异常恢复 |

本表以第 2.2 节的正式 UC 为依据；各 UR 异常的拒绝、禁止行为与恢复由第 10.2 节对应 TC 验证。

# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

### 3.1.1 Level 1 DFD 与组件职责

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    OPS["E1 CLI / 管理客户端"] -->|"管理请求"| P5["P5 ManagementAndDiagnostics"]
    P5 -->|"管理响应及状态流"| OPS
    PM["E2 进程管理器"] -->|"生命周期事件"| P2["P2 TaskConfigManager"]
    P2 -->|"配置请求"| CFG["E3 Configuration Service"]
    CFG -->|"运行 DTO / 全局 Hash"| P2
    P1["P1 DeviceSessionManager"] -->|"协议读取 / 订阅请求"| DEV["E4 现场设备"]
    DEV -->|"协议样本 / 会话结果"| P1
    P2 -->|"点表 / 任务 / 设备闭包"| P1
    P2 -->|"活动计划及运行意图"| P3["P3 AcquisitionEngine"]
    P5 -->|"配置与任务管理请求"| P2
    P2 -->|"活动配置及任务结果"| P5
    P5 -->|"主动采集 / 诊断请求"| P3
    P1 -->|"会话样本及原生通知"| P3
    P3 -->|"值 / 质量 / 时标"| P4["P4 SamplePublisher"]
    P3 -->|"主动读取结果及采样证据"| P5
    P1 -->|"会话状态"| P5
    P4 -->|"发布证据"| P5
    P5 -->|"指标及授权诊断消息"| P4
    P4 -->|"SampleBatch / 指标 / 授权诊断消息"| N["E5 NATS / JetStream"]
    N -->|"发布结果"| P4
```

<p class="figure-caption">图 3-1 Collector Level 1 数据流及逻辑处理单元</p>

<p class="table-caption">表 3-1 Collector Level 1 组件输入输出、职责、状态及责任边界</p>

| 组件 | 输入 | 输出 | 核心职责 | 持有状态 | 责任边界 |
|---|---|---|---|---|---|
| P1 DeviceSessionManager | 设备与协议配置、协议事件 | 原始样本、会话状态 | 每设备协议会话和重连 | Session、原生订阅及 Watchdog 资源 | 不独立决定采集任务运行意图 |
| P2 TaskConfigManager | 全局 Hash、Task/Device/PointTable DTO | 已生效任务闭包及调度参数 | 显式 Reload、任务配置安全切换 | 活动配置、Task 运行期意图 | 失败保留旧配置；不写 SQLite 源表 |
| P3 AcquisitionEngine | POLL/SUBSCRIBE/LISTEN、会话数据 | 带时标/质量的采样 | 有界 fixed-rate 采集与订阅处理 | 采样节拍、在途操作及背压状态 | 不把旧缓存冒充本次主动 ReadPoints |
| P4 SamplePublisher | 有效样本、分批约束 | SampleBatch、真实 PubAck | 批次身份与 NATS 发布 | 发布队列及未确认消息 | PubAck 不等于 Sink/Storage 最终持久化 |
| P5 ManagementAndDiagnostics | RPC、依赖及组件实际状态 | 任务状态、诊断、指标和事件 | Common 与专用管理接口 | 有界指标与事件快照 | 诊断不得写设备；仅允许授权隔离诊断发布 |

Level 0 的 E1～E5 外部实体及双向数据流由 P5、P2、P2、P1、P4 分别承接；P2 负责生命周期事件协调与配置装配。Level 1 不引入直接写 TDengine 或直接设备控制路径。

## 3.2 领域数据模型

### 3.2.1 运行配置与采样领域对象

配置结构以冻结 Configuration DTO 为准；下图表达 Collector 消费的领域对象关系，不重新定义 SQLite Schema。

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
    CollectorRuntimeConfig ||--|| RuntimeServiceBase : service
    CollectorRuntimeConfig ||--|| RuntimeFarm : farm
    CollectorRuntimeConfig ||--|| RuntimeBroker : broker
    CollectorRuntimeConfig ||--o{ RuntimeCollectorTask : tasks
    CollectorRuntimeConfig ||--o{ RuntimeDevice : devices
    CollectorRuntimeConfig ||--o{ RuntimePointTable : point_tables
    RuntimePointTable ||--o{ RuntimePoint : points
    RuntimePointTable ||--o{ RuntimeDevice : resolves
    RuntimeDevice ||--o| DeviceSession : owns
    RuntimeDevice ||--o| AcquisitionInstance : acquires
    AcquisitionInstance ||--o{ SampleBatch : produces
    SampleBatch ||--|{ SampleItem : contains
```

<p class="figure-caption">图 3-2 Collector 运行配置及采样对象关系</p>

<p class="table-caption">表 3-2 领域对象与完整性</p>

| 对象 | 标识与主要数据 | 完整性及所有权 |
|---|---|---|
| 活动配置 | CollectorRuntimeConfig、全局 config_hash | 同一事务获取；完整安全生效后替换；字段见第9章 |
| RuntimeCollectorTask | id、collector_id、device_group、point_group、interval_ms、enabled、effective_enabled | 一任务可选择多设备；同一设备禁止产生冲突采集实例 |
| RuntimeDevice / RuntimePointTable | device_id、farm_id、point_table_name、protocol；表名、协议与点集合 | 同 Farm，点表及协议闭包有效；不允许未登记地址 |
| DeviceSession | device_id、连接状态、会话代次、原生 I/O | 每设备至多一个有效会话，由 DeviceRuntime 管理 |
| AcquisitionInstance | device_id、task_id、运行期意图、实际状态、采集句柄 | 有效许可与 START 同时满足方可运行；旧句柄未收敛不得重建 |
| SampleBatch / SampleItem | batch_id、sample_id、点身份、值、质量、时标 | 线格式及完整性以7.2.9为准，可靠重试不改变身份 |

每条任务按设备组、测点组形成采集计划；运行时实例与持久配置对象分离。采样机制及批次形成流程见第8.1节。

## 3.3 状态机

设备采集实例的运行期意图与实际状态独立。状态字段使用下图大写名称；STOPPING 表示停止尚未收敛，ISOLATED 表示资源尚不可安全复用。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> CONNECTING: 有效许可且 START
    CONNECTING --> RUNNING: 会话及采集句柄有效
    CONNECTING --> FAULTED: 建连失败
    RUNNING --> FAULTED: 断线或严重采集故障
    FAULTED --> CONNECTING: START 且旧资源安全收敛
    CONNECTING --> STOPPING: STOP 或许可失效
    RUNNING --> STOPPING: STOP 或许可失效
    FAULTED --> STOPPING: STOP 或许可失效
    STOPPING --> STOPPED: 原生 I/O 和句柄已收敛
    STOPPING --> ISOLATED: 无法确认安全收敛
    FAULTED --> ISOLATED: 旧资源不能安全复用
    ISOLATED --> STOPPED: 可信关闭证据
```

<p class="figure-caption">图 3-3 Collector 采集实例实际状态机</p>

## 3.4 错误类设计

<p class="table-caption">表 3-3 Collector 错误分类与恢复条件</p>

| 异常 | 禁止行为 | 可观察恢复证据 |
|---|---|---|
| 设备建连与原生 I-O 未收敛 | 释放仍在使用的原生句柄、重复建连 | 独占资源与连接状态确证 |
| 点表/配置失配 | 将错误值编码为 GOOD 或半生效 | 类型化配置与设备身份完整核验 |
| 采样超期、过期质量 | 补采风暴、假报新鲜数据 | 新采样的真实源时间和质量 |
| NATS 发布失败/背压 | 把无 PubAck 的批次计为可靠成功 | 正式发布结果和责任边界 |
| 任务生命周期或 Watchdog 竞争 | STOP 任务被自动重启、重复采样 | 实际 Task 状态、资源归属和安全停止 |

## 3.5 组件协作

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  G["gRPC 控制接口"] --> R["CollectorRuntime"]
  G --> CFG["CollectorConfigService"]
  CFG --> R
  R --> D["DeviceRuntime<br/>连接状态与恢复"]
  R --> T["TaskRuntime<br/>实例与句柄"]
  T --> D
  D --> S["CollectorDeviceSession"]
  T --> E["AcquisitionEngine"]
  S --> E
  E --> P["SamplePublisher"]
  S --> DRV["ProtocolPort / Driver"]
  P --> NP["PublisherPort / NATS"]
```

<p class="figure-caption">图 3-4 Collector 核心组件协作</p>

`DeviceRuntime` 是连接及 Watchdog 的所有者；`TaskRuntime`是实例、运行意图及采集句柄的所有者；`AcquisitionEngine`统一处理数据；`CollectorRuntime` 只做总体协调。

**组件责任划分。** `CollectorTaskControl` 在 Application 中串行协调本进程运行期意图变更与资源安全收敛；设备配置不在 Collector 本地修改，由 Configuration 持久化。配置数据闭包的校验由 Infrastructure 实现，并通过回调注入 Application 配置管理器。采集身份及组批由 `BatchBuilder` 负责，NATS Adapter 负责发布与 PubAck。只读诊断由 Application `CollectorDiagnostics` 组织 NETWORK、PROTOCOL、ACQUISITION、NATS、BOUNDARY 五个阶段；TCP 可达性探针、Publisher 只读传输证据分别通过 Outbound Port 提供，gRPC Adapter 仅完成认证和 Proto 结果映射。

显式 Reload 首先验证完整候选 DTO、设备/点表闭包和所有受影响资源的可准备性；在统一安全屏障前不得发布部分新配置。只有全部受影响任务能安全提交时，才原子切换活动 DTO 与唯一全局 `config_hash`；失败或需重启时旧活动 DTO/Hash 保持一致，预备资源撤销，残留 I/O 标记隔离。逐设备实际结果仍作为诊断证据报告，不允许局部成功混入旧活动配置。

组件间的配置交互统一使用第7.4节时序；宿主资源协调和提交算法见4.4.1。Core 负责技术查询、类型映射、协议资源安全操作；Collector Runtime 负责业务校验、计划准备、原子提交及回退。

# 4. 进程视图

## 4.1 模块生命周期状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Starting
    Starting --> WaitingConfig: 配置不可用
    WaitingConfig --> Starting: 有界退避后配置可用
    Starting --> Running: 资源和管理服务真实就绪
    Running --> Stopping: 停止请求
    Stopping --> Closed: 任务/线程池/原生 I-O 全部收敛
    Stopping --> Pending: 未终结 I-O / 不可信隔离
    Pending --> Stopping: 有可信安全关闭证据
    Closed --> [*]
```

<p class="figure-caption">图 4-1 Collector 服务生命周期及资源所有权</p>

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant M as main
    participant CC as Core 配置客户端
    participant C as Configuration
    participant R as Collector Runtime
    participant D as DeviceRuntime
    participant P as SamplePublisher
    participant T as TaskRuntime
    participant G as gRPC Server
    M->>M: 读取引导参数，注册停止信号
    loop 未取得有效配置且未收到停止
        M->>CC: 获取 SERVICE_COLLECTOR 与 service_id
        CC->>C: GetServiceRuntimeConfig(service_type, service_id)
        C-->>CC: 同事务 DTO/Hash 或 RPC 错误
        CC-->>M: 类型化配置或明确错误
        M->>M: 校验身份、引用、许可、计划及 Hash
        alt 暂不可用或配置无效
            M->>M: WaitingConfig，有界退避
        else 配置有效
            M->>M: 结束等待
        end
    end
    alt 收到停止
        M->>CC: 关闭配置客户端
        M->>M: 退出，不启动业务
    else 有效配置
        M->>R: 装配活动配置和资源
        R->>D: 初始化 Core 并建立许可设备会话
        R->>P: 打开发布器，可靠模式恢复 Outbox
        R->>T: 建立有效许可内的采集计划
        R-->>M: 资源实际状态
        M->>G: 启动 Common 与专属 RPC
        M->>M: 按真实资源状态发布 READY/DEGRADED/DISABLED
    end
```

<p class="figure-caption">图 4-2 Collector 启动顺序</p>

等待阶段不启动未配置的 gRPC 监听或采集；可通过进程日志与部署状态观测 WaitingConfig。Core 查询使用有界单次 RPC 期限；等待退避由宿主管理，停止信号可以中断等待。

### 4.2.2 退出流程

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant M as main
  participant G as gRPC Server
  participant A as CollectorApp
  participant R as CollectorRuntime
  participant T as TaskRuntime
  participant P as SamplePublisher
  participant D as DeviceRuntime
  M->>M: SIGINT / SIGTERM
  M->>G: stop()
  M->>A: stop()（入口硬超时）
  A->>R: stop()
  R->>T: stop_all()
  Note over T: 释放轮询与订阅句柄
  R->>P: close()
  Note over P: 停止重连／尝试 drain
  R->>D: close_all()
  Note over D: 关闭 Watchdog 和设备连接
  A->>A: ADSDriver.close_local()
```

<p class="figure-caption">图 4-3 Collector 优雅关闭顺序</p>

组件关闭失败时继续尝试清理其他组件；入口默认硬超时 30秒，超时不能保证全部资源释放。

## 4.3 运行时执行单元与任务映射

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  EXT["外部应用程序进程"] <-->|gRPC| C["Collector 进程"]
  DEV["现场设备"] <-->|ADS / Modbus / IEC104| C
  C -->|NATS Publish| N["NATS Server / JetStream"]
  N -->|Subscribe| S["Sink Service 进程"]
  S -->|Delivery| OUT["下游系统"]
```

<p class="figure-caption">图 4-4 独立进程与通信关系</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  subgraph PROC["Collector 进程"]
    direction TB
    EV["asyncio Event Loop"]
    GRPC["gRPC 请求协程"]
    ACQ["任务实例轮询协程／订阅回调"]
    WATCH["每设备 Watchdog 协程"]
    RETRY["NATS 重连监督协程"]
    THREAD["共享阻塞 I/O 线程池"]
    EV --> GRPC & ACQ & WATCH & RETRY
    ACQ -.->|需要时 to_thread| THREAD
    WATCH -.->|需要时 to_thread| THREAD
  end
```

<p class="figure-caption">图 4-5 进程内异步任务、线程及所有权</p>

<p class="table-caption">表 4-1 竞争场景及当前防护机制</p>

| 并发风险 | 防护及所有者 | 必须验证的结果 |
| --- | --- | --- |
| Collector 启动与关闭重叠 | `CollectorRuntime._lifecycle_lock` 串行化 | 启动中不被停机状态覆盖，失败执行逆序清理 |
| 显式建连与 Watchdog 同时重连 | `DeviceRuntime` 每设备连接锁；会话和 Driver 自有生命周期约束 | 同一目标不发生并发重复建连 |
| 同一实例 Start/Stop 交叉 | `TaskRuntime._instance_guard` 每实例异步锁 | 同实例最多一个句柄；停止不留下后台采集 |
| 轮询慢于采样周期 | `PollingAcquisitionHandle` 同实例串行 fixed-rate；超期跳过多余时隙 | 不重入、不形成补采风暴 |
| 显式 Reload 与连接/订阅恢复交叉 | 配置应用串行化；受影响设备加更新门闩，并与 Watchdog、Task 启停协调 | 未提交前保持旧完整快照；不触碰无关设备；STOP 不复活 |
| 并发 Reload 与 Task 启停 | Reload 校验并原子切换全部活动配置；运行期 Task CAS 独立于配置 Hash，同设备有序化资源应用 | 无混合活动 DTO/Hash、状态覆盖或重复启停 |
| 多设备候选准备时单设备失败 | 记录逐设备准备、失败及未收敛证据；撤销候选资源 | 不提交任何部分新 DTO/Hash；保留旧活动配置，未安全收敛资源隔离 |
| 设备断线与正在读操作交叉 | Driver 协议生命周期、Watchdog 恢复；采集前查询连接可用性 | 无重复恢复、失败分类正确 |
| 取消任务与同步协议 I/O | 协议 Driver 保有底层在途操作所有权；Collector 等待句柄退出 | 不将取消视作底层操作已经完成 |
| NATS 故障和持续采集并发 | Realtime 有界丢弃计数；Reliable 先提交 Outbox 后重试，Outbox 满时拒绝/反压 | 不无限缓冲，不丢已持久受理的可靠批次 |

**注意：**表中规定目标机制和独立验收约束；不能以`asyncio.Lock` 的存在替代底层协议取消/关闭测试。

## 4.4 并发、同步与调度

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant T as TaskRuntime
    participant D as DeviceRuntime
    participant A as AcquisitionEngine
    participant N as NATS Publisher
    T->>D: 获取唯一有效 Session
    D-->>T: 当前连接/代际
    T->>A: fixed-rate 执行一个采样周期
    alt 上轮采样未完成
      A-->>T: 跳过本时隙，不补采重入
    else 合法新样本
      A->>N: SampleBatch
      N-->>A: PubAck 或明确异常
    end
    Note over T,D: STOP、Reload、Watchdog 共同受设备/任务锁约束
```

<p class="figure-caption">图 4-6 Collector 采样时隙与任务竞争时序</p>

### 4.4.1 配置安全生效与 Reload 并发控制

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["授权 Reload 获得进程级互斥"] --> B["Core 客户端取得候选 DTO 和全局 Hash"]
    B --> C{"完整校验通过？"}
    C -->|否| F["RELOAD_FAILED"]
    C -->|是| D{"Hash 相同？"}
    D -->|是| U["RELOAD_UNCHANGED"]
    D -->|否| E{"本模块 DTO 内容相同？"}
    E -->|是| H["原子更新活动 Hash 和加载时间"]
    E -->|否| I["分类变更，计算受影响资源"]
    I --> J{"属于可热更范围？"}
    J -->|否| K["RELOAD_RESTART_REQUIRED"]
    J -->|是| L["准备候选资源与计划"]
    L --> M["关闭冲突入口，等待旧 I/O 安全收敛"]
    M --> N{"全部资源可提交？"}
    N -->|否| O["撤销候选；安全恢复旧计划或隔离"]
    O --> F
    N -->|是| P["原子切换活动 DTO、计划、Hash 和加载时间"]
    H --> Q["RELOAD_APPLIED"]
    P --> Q
    F --> R["保留旧活动 DTO、Hash 和加载时间"]
    K --> R
    R --> S["更新实际状态和最近 Reload 结果"]
    U --> S
    Q --> S
    S --> T["释放互斥，返回最后生效 Hash"]
```

<p class="figure-caption">图 4-7 Reload 安全提交与四态裁决</p>

<p class="table-caption">表 4-2 Reload 资源变更分类与处理</p>

| 变化 | 处理策略 | 安全提交条件 |
|---|---|---|
| 仅其他 Service 的 View 改变 | 仅更新活动全局 Hash 和加载时间 | 候选 DTO 内容等价，资源和运行期意图不变 |
| 采样周期、许可、设备组或点组 | 重建受影响采集计划 | 原任务不再产生新事件，旧事件已结算，未变 Task 保留运行期意图 |
| 设备地址、协议参数、点表 | 按 Core 安全关闭、重连或点表切换 | 旧原生 I/O 已收敛；无旧回调污染；新计划完整校验 |
| Metrics 参数、发布容量及 TTL | 安全调整有界资源 | 不丢已持久受理的 Reliable 记录；缩容不得低于待发责任 |
| Broker 地址、delivery_mode | 仅在旧发布责任已安全处理且目标通道可用时切换 | 不把旧 Outbox 发往错误 Broker；不能安全迁移时 RESTART_REQUIRED |
| Service 身份、Farm 归属、监听地址/端口、线程池规模 | RESTART_REQUIRED | 不在 Reload 中自动重启或局部应用 |

Reload 使用单个进程级 asyncio.Lock；取得锁后才读取 Configuration，禁止排队请求携带旧候选覆盖新活动配置。资源操作按稳定设备 ID 顺序取得受影响设备门闩，设备级操作不反向获取 Reload 锁。提交屏障内不执行网络 I/O，不跨 await 暴露半份活动配置。候选准备和旧资源收敛有界；若旧资源无法恢复，则保持旧配置身份并将相应设备标记 ISOLATED，不假报业务正常。客户端取消不等于事务取消；提交后不得回退已生效 Hash，未提交时安全撤销候选。退出时禁止新 Reload，并等待当前事务收敛或明确隔离。

## 4.5 资源管理与故障恢复

**周期归属。** 每设备只允许一个待结算的完整事件。前次持久化接纳可与下一次协议读取重叠，设备 I/O 仍串行。交付按原顺序结算，禁止在前次失败后继续追加。停止与重连必须等待已有接纳结束。超期记录设备、采样时标、跳槽数、唤醒偏差、读耗时和接纳等待。按单调时钟固定起点划分左闭右开的周期。前次接纳或调度等待结束时，只累计已经关闭的未执行时隙。当前周期尚未结束时最多发起一次读取，使用实际采样时标，截止时间保持不变。截止后返回的结果不入原周期，可靠通道按缺采处理。不得重放历史读数补槽。按设备分开记录调度偏差、读取、转换打包、接纳等待、持久化、PubAck、迟到丢弃和跳槽，区分空记录、质量无效和完全缺失。

### 4.5.1 故障恢复

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant W as Device Watchdog
  participant D as DeviceRuntime
  participant S as DeviceSession
  participant T as TaskRuntime
  W->>D: 检查连接健康状态
  alt 连接故障且允许重试
    D->>T: prepare_device_restore(device_id)
    Note over T: 释放失效句柄／保留运行意图
    D->>S: close()／connect()
    alt 连接成功
      D->>T: start_device_tasks(device_id)
      Note over T: 恢复全部期望状态 START 的 Task；STOP 不恢复
    else 连接失败
      D-->>W: 记录失败，后续重试
    end
  else 连接健康
    D-->>W: 保持运行
  end
```

<p class="figure-caption">图 4-8 设备断线恢复与实例恢复</p>

### 4.5.2 Task 有效许可与运行期意图

任务持久许可来自 Configuration 的 effective_enabled，并结合设备及服务有效许可。Collector 不保留 `task_intents.sqlite3`、配置多代快照或本地运行意图覆盖文件。实际设备连接、调度、订阅和最近错误属于**进程内状态**，重启后重新构建。

<p class="table-caption">表 4-3 Task 有效许可与运行期意图：细化设计用例与验收契约</p>

| 场景 | 执行规则 |
|---|---|
| 首次启动/重启 | 仅在取得合法完整运行 DTO 后进入业务运行；Configuration 暂不可用时等待并有界退避重试 |
| 用户 Start/Stop | CLI 通过 Collector 专用 RPC 改变本进程运行期意图；持久 enabled 不变；禁用许可不可被 START 覆盖 |
| 设备断线 | 不修改 `enabled`；Watchdog 仅恢复内存期望为 START 的设备 |
| 运行期 Configuration 断联 | 继续执行已有采集，不自动变更任何持久化状态 |
| 显式 Reload | 全量校验闭包，按安全边界切换，失败保留旧内存配置 |
| 进程崩溃 | 不依赖本地缓存恢复，Docker 重启后重新连接 Configuration |

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant CLI
    participant CFG as Configuration
    participant COL as Collector
    CLI->>COL: StartTask/StopTask(task_id, expected_revision)
    COL->>COL: 验证活动 Task 许可及运行期 CAS
    alt 无效许可或冲突
        COL-->>CLI: 拒绝且不修改持久配置/运行计划
    else 合法受理
        COL->>COL: 更新运行期意图，协调 Core Session/I-O
        COL-->>CLI: accepted、actual_state、UNKNOWN/ISOLATED（若有）
    end
    Note over CFG,COL: 只有管理员的 Configuration 维护动作能更改持久 enabled；需显式 Reload 后生效
```

<p class="figure-caption">图 4-9 Task 运行期意图与运行状态收敛</p>

**运行期意图受理不等于实际执行成功。** 若无法安全关闭旧协议 I/O，保持资源所有权并报告未收敛；不能返回虚假的 RUNNING/STOPPED。

### 4.5.3 Watchdog：自动恢复机制

每个已启用 Device 有独立 `WatchdogUseCase`，由 `DeviceRuntime`创建、启动和停止。Watchdog执行周期健康检查及重连；普通数据读取路径**不主动发起重连**，避免故障期间连接风暴。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  A["周期检查设备健康"] --> B{"连接健康?"}
  B -->|是| C["保持当前会话"]
  B -->|否| D["按超时／重试条件恢复"]
  D --> E["隔离新操作，跟踪在途 I/O"]
  E --> Q{"I/O 安全收敛或可信隔离?"}
  Q -->|否| Z["ISOLATED：等待安全条件或运维"]
  Q -->|是| F["关闭失效连接并重新连接"]
  F --> G{"连接成功?"}
  G -->|否| H["记录故障／下周期再尝试"]
  G -->|是| I["恢复全部期望状态 START 的 Task"]
  I --> J["恢复采集"]
```

<p class="figure-caption">图 4-10 Watchdog 故障恢复决策</p>

-   可配置
    `watchdog_interval`、`health_timeout`、`connect_timeout`；启动期单设备连接失败不阻断其他设备。
-   设备重连、采集任务恢复是**两段生命周期**；恢复仅依据 Task 当前的
    START/STOP 期望状态，与首次启动时的运行结果无关。
-   非连接级测点错误不得被错误归类为连接故障；断线期间不应无限创建协议连接。

### 4.5.4 发布背压、队列及数据持久化

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  A["设备动态测点"] --> B["AcquisitionEngine"]
  B --> C["SamplePublisher<br/>源事件批量消息"]
  C --> D{"delivery 模式"}
  D -->|realtime| E["Core NATS 发布<br/>客户端发送缓冲"]
  D -->|reliable| F["JetStream Publish<br/>等待 PubAck"]
  E --> N["NATS"]
  F --> N
  N --> S["Sink Service<br/>Delivery／持久化"]
  E -.->|未确认／不可用| X["丢弃并计数"]
  F -.->|确认未知| R["同 batch_id 退避重试／背压"]
```

<p class="figure-caption">图 4-11 Collector 至下游的数据可靠性边界</p>

<p class="table-caption">表 4-4 当前 Collector 的背压及持久化契约</p>

| 场景 | 当前行为 | 数据丢失与责任边界 |
| --- | --- | --- |
| `realtime` 正常 | `nats.publish()` 返回视为本机提交成功 | 不等价于订阅者接收或持久化；允许后续丢失 |
| `reliable` 正常 | 等待 JetStream PubAck（有超时） | Ack 仅表明 JetStream 接收/存储确认，不表示最终数据库写入 |
| NATS 不可用/发布超时 | 分别记录明确失败、未确认与未发送；NATS 连接监督独立重试 | Realtime 可丢弃；Reliable 已持久受理批次保持原身份重试，PubAck 超时不等于确定未送达 |
| 超限的单次来源批次 | Realtime 仅源事件内拆分；Reliable 拒绝超限 | 不跨采集周期或原生回调合并 |
| 消费端慢/下游存储故障 | Collector 与 Sink 通过 NATS 解耦 | 由 NATS/JetStream 与 Sink 自身确认、保留、重试策略决定，不属于 Collector 的端到端保证 |
| 进程停止 | 停止采集后 `NatsPublisher.close()` 尝试 `drain`（限时） | Realtime 未完成发送可能丢失；Reliable 已受理而未确认批次保留至重启恢复 |

**背压要求：**按实际发布器行为建立有界容量和丢弃统计；不得将 Core配置字段的存在等同于 Collector 已具备相应队列策略。

**可靠交付边界：**Realtime 使用 NATS Core；Reliable 使用单进程、有界 SQLite WAL/FULL Outbox 持久保存不可变来源批次。整个采样事件原子入队，成功提交后才承担恢复责任；未获 PubAck 的批次保留原 `batch_id/sample_id` 和内容，退避重试。仅 PubAck 后删除对应待发记录。启动按持久顺序恢复并校验身份、模式、内容及容量，损坏或超限须拒绝可靠通道就绪。不得因重启、Reload 或配置变更清除未确认批次。容量不足明确拒绝或反压，不得伪报接受。该业务日志不是配置快照，也不承担下游最终入库保证。

<p class="table-caption">表 4-5 Reliable Outbox 验收边界</p>

| 场景 | 预期结果 |
|---|---|
| 原子受理失败或容量耗尽 | 整个事件未受理，记录错误，无部分持久化 |
| PubAck 超时或断连 | 保持原批次身份及内容，允许可靠重投 |
| 进程重启 | 恢复所有已提交未确认批次，按原身份发送 |
| PubAck 后删除失败 | 不宣称已清理，恢复时允许重复投递；下游按契约去重 |
| 日志损坏 | 拒绝可靠通道就绪，不跳过损坏记录 |

发布器不建立第二个固定周期，不跨 Task 采集周期或原生回调等待凑批。

------------------------------------------------------------------------

### 4.5.5 生命周期与未收敛 I/O 的统一裁决

<p class="table-caption">表 4-6 生命周期与未收敛 I/O 的统一裁决：细化设计用例与验收契约</p>

| 对象 | 允许状态/阶段 | 准入、不变量与异常处理 |
| --- | --- | --- |
| 进程 | INITIALIZING / READY / DEGRADED / STOPPING / STOPPED / FAILED | 配置或核心 gRPC 绑定失败不能报 READY；设备/NATS 局部故障可 DEGRADED；STOPPING 禁新写操作，清理失败记证据 |
| 设备会话 | DISCONNECTED / CONNECTING / CONNECTED / RECOVERING / ISOLATED | 每设备单一会话所有者；协议 I/O 未安全结束或隔离前不得复用冲突连接资源 |
| 采集 Task | START/STOP 期望；实际运行、已停、停止中或故障未收敛 | STOP 先更新本进程运行期意图，停止中的资源由原所有者继续跟踪；RUNNING 只能在句柄真实有效时报告 |
| 主动读取或总召 | PENDING / EXECUTING / SETTLED / UNKNOWN | 与后台采集共享会话时必须协调；请求截止不代表底层 I/O 安全结束，UNKNOWN 不可当作成功 |

设备恢复流程必须遵守：发现故障 → 阻断新采集/主动读取 → 协议 I/O安全收敛或可信隔离 → 关闭旧句柄 → 建立会话 → 原子读取最新内存 desired_state → 仅对 START 重建采集句柄。无法证明底层安全时维持ISOLATED，必要时人工处理；禁止无界创建重连连接。服务启动失败做逆序清理；退出超时必须暴露未释放资源，不能声明全部资源已释放。Reload、Start/Stop、Watchdog在设备级互斥，并只对有效持久 enabled 且本进程运行期意图为 START 的 Task 执行恢复；STOP 任务不得复活。

# 5. 开发视图

本视图只说明**源码的组织、模块依赖与实现定位**，不再包含启动、关闭或实例状态转移图。

## 5.1 工程目录结构

AcquisitionPlan.changes 按设备及任务识别保留、替换和退出集合，apply_intent 取配置许可与运行意图的交集。应用协调器先构造待命实例，再等待旧代停止，全部就绪后同步发布新代。停止未决时保留原所有权，不启动冲突会话。健康检查与有界读取通过同一设备锁排队，避免同频轮询令探针饥饿。超时后原生操作未结算时不得重连，迟到采样不得覆盖隔离状态。

切换前在隔离状态下准备新计划。验证失败保留原计划，成功切换时隔离旧任务，禁止旧代结果进入新批次。分别观测切换点前后的设备、采样时标、批次身份及失败清理。

按采集任务裁剪。采集计划与批次规则独立于连接生命周期，采集协调保留原采样时标、质量和批次顺序。

Collector 工程目录如下；源码责任按第 5.2～5.5 节区分，后续结构重构必须同步迁移调用方和测试。

```text
src/collector/
├── application/
│   ├── ports/
│   │   ├── __init__.py
│   │   └── acquisition.py
│   ├── __init__.py
│   ├── acquisition.py
│   ├── batch_builder.py
│   └── telemetry.py
├── domain/
│   ├── value_objects/
│   │   ├── __init__.py
│   │   └── plan.py
│   └── __init__.py
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/
│   │   │   ├── grpc/
│   │   │   │   ├── __init__.py
│   │   │   │   └── service.py
│   │   │   └── __init__.py
│   │   ├── outbound/
│   │   │   ├── __init__.py
│   │   │   ├── metrics_publisher.py
│   │   │   ├── publisher.py
│   │   │   └── reliable_outbox.py
│   │   └── __init__.py
│   ├── __init__.py
│   └── runtime_config.py
├── __init__.py
└── main.py
```

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    ENTRY["main / assembly"] --> APP["application 用例"]
    ENTRY --> INF["infrastructure adapters"]
    APP --> DOMAIN["domain"]
    APP --> PORT["application/ports"]
    INF -.->|"实现"| PORT
    INF --> CONTRACTS["contracts"]
    INF --> CORE["core ProtocolPort / 网络"]
```

<p class="figure-caption">图 5-1 Collector 目标代码依赖方向</p>

Collector gRPC 入站与 Publisher 出站统一通过 `infrastructure/adapters/inbound/`、`infrastructure/adapters/outbound/` 装配；不得重新建立历史平铺路径或兼容导出。Application 不构造 protobuf、NATS 客户端或具体协议 Driver；不创建平行的采样状态和额外 Publisher。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 模块职责及接口</p>

| 模块 | 职责 | 主要依赖 |
| --- | --- | --- |
| `assembly.py` | 组合与依赖注入 | Application、Infrastructure、Core |
| `application/runtime.py` | 总生命周期协调 | DeviceRuntime、TaskRuntime、Engine、Publisher |
| `device_runtime.py` | 连接状态、Watchdog | CollectorDeviceSession |
| `task_runtime.py` | 任务实例、句柄、运行意图 | DeviceRuntime、AcquisitionEngine |
| `domain/acquisition.py` | 数据批次处理 | 各 Port 协议 |
| `nats_dispatch.py` | 样本消息封装 | PublisherPort、SampleBatch |
| `infrastructure/adapters/` | gRPC 入站、Core 协议 Client 与 NATS Publisher 出站 | Application Ports、Core、Contracts、NATS SDK |

**依赖原则：**Domain 不依赖 Infrastructure，Application依赖端口，组合根注入协议和 NATS实现。设计目录为职责边界，不强制精确实现文件名。gRPC Proto 统一由`contracts/` 提供。

------------------------------------------------------------------------

**DFD 与 Adapter 对应关系**：设备/协议 Server → Core `ProtocolPort` 的 ADS、Modbus TCP、IEC104 Driver → Collector Application 采集和批次组织 → PublisherPort → Infrastructure NATS Core/JetStream Publisher → Sink。采集业务调度属于 Collector，协议 Driver 不承担采集周期、发布确认或 Sink 交付责任。Realtime Publish 表示发往 NATS Core，Reliable Publish 表示 JetStream PubAck，均不等于 Sink 下游交付确认。

Collector 不从本地模板目录读取配置；由 Configuration 返回有效关联数据。`assembly.py` 负责驱动装配，不得把协议 SDK 实现复制进 Collector Application，也不改变已可复用的 Core Driver。

## 5.3 静态依赖方向与端口实现

`collector` 依赖 `core` 和 `contracts`，不得由 Core 反向引用Collector；`ScalarValue` 统一使用 Core 权威编解码，不在 Collector中维护另一套规则。

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-2 运行时组件与源码责任映射：字段与验收约束</p>

| 运行单元 | 代码责任 | 资源所有权 | 对应测试 |
|---|---|---|---|
| main / assembly | 组合根装配 Core、Configuration DTO、RPC 及发布适配器 | Collector 宿主 | COL-TC-02、04 |
| DeviceRuntime | 设备建连、健康与 Core Driver Session 生命周期协调 | Collector 创建的 Core Session | COL-TC-01、04 |
| TaskRuntime | 采样任务、调度时隙、订阅回调与停止门禁 | Collector TaskRuntime | COL-TC-01、02 |
| NATS Publisher | SampleBatch 编码、NATS/JetStream 发布和确认状态 | Collector Publisher | COL-TC-01、04 |
| Common/Collector gRPC | 入站鉴权、请求适配与 Watch 订阅 | Collector RPC Server | COL-TC-02、03 |

## 5.5 裁剪与一致性要求

不新建 Core 服务或重复协议栈；Core 提供 ADS/Modbus/IEC104 原生通信，Collector 负责采集任务、质量及发布。服务类型化 DTO 只经 Configuration 正式接口输入；Domain 不依赖生成 Protobuf 类。

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖

Collector 为独立 Docker 容器进程，gRPC 服务通过 `serv_collector.hostname:port` 被其他业务模块发现；配置查询通过 Configuration Service 完成。工业设备目标地址来自 `inst_device.ip:port`，不使用设备 hostname。NATS 的服务器地址来自 `inst_broker.hostname:port`，Collector 通过 `serv_collector.broker_id` 引用。服务监听地址由 `bind_host` 指定。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    CLI["CLI 容器"] -->|"启动/管理"| COL["Collector 容器"]
    COL -->|"gRPC 读取业务配置"| CFG["Configuration 容器"]
    CFG <-->|"SQLite 事务"| DB[("统一配置数据库")]
    COL <-->|"工业协议 IP/端口"| DEV["现场设备"]
    COL -->|"NATS/JetStream"| B["inst_broker 指定的 Broker"]
    B --> SINK["Sink 容器"]
```

<p class="figure-caption">图 6-1 Collector 目标部署与配置来源</p>

Collector 不挂载业务配置快照的持久化 Volume，不设置 `--state-directory`；日志由容器运行时收集。配置服务离线时新进程等待配置，不得 READY，但已运行实例不因短暂断联停止采集。容器崩溃恢复取决于 Configuration 可用性和部署的重启策略。

## 6.2 配置、资源和故障域

Collector 为独立 Service，工业设备、Configuration 和 NATS/JetStream 是独立故障域；Core 协议 Session 在 Collector 宿主进程内运行并由宿主创建、隔离与关闭。设备故障不得清除其他设备已确认的采样；发布故障遵循第 8 章相应通道的可靠性语义。

# 7. 对外接口与通信契约

公共接口以冻结的《Common_接口设计_v1_9.md》为权威：GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose、GetConfig、ReloadConfig、Watch。专用 CollectorService 和 SampleBatch 数据契约在本模块设计明确，

面向 EnergyManager 的设备输入应保留真实来源时标、业务点身份、质量与全局配置 Hash；Collector 只采集和发布，不计算设备功率分配，也不代替 Commander 判定控制指令是否执行成功。

## 7.1 接口分类与责任

公共 RPC 以冻结 Common v1_9 为唯一规范，CollectorService 的十一项专属接口由本章及正式 Contracts 规定。GetConfig/ReloadConfig 仅属于 CommonService；不得保留独立替代 RPC。字段、流模式、身份与错误必须依据正式契约，不以当前代码实现状态变更设计。

<p class="table-caption">表 7-1 接口分类与责任</p>

| 类别 | 接口及方向 | 权威及本模块责任 |
|---|---|---|
| 公共入站 | CommonService 九项 RPC | Common v1_9；本模块来源与错误映射见7.3 |
| 专用入站 | CollectorService 十一项 Unary RPC | 本章7.2完整定义 |
| 配置出站 | Configuration.GetServiceRuntimeConfig(SERVICE_COLLECTOR, service_id) | Configuration 正式设计；取得同事务 DTO/Hash，校验失败不应用 |
| 工业协议出站 | Core ProtocolPort：READ、READ_MANY、SUBSCRIBE、LISTEN、INTERROGATE 等实际声明能力 | Core 最新正式设计；按配置选择能力，不模拟不支持的原生操作；异常及资源所有权见4.5、8 |
| 数据出站 | NATS Core / JetStream；SampleBatch、指标和授权隔离诊断消息 | 7.2.9、8.4、8.8；区分客户端提交、PubAck 与下游业务结果 |

## 7.2 专用接口契约

**专用接口目标设计：**以下是 Collector 专有 Protobuf 的规范性完整定义，直接规定 RPC 签名、消息字段号与类型以及 `optional/repeated/oneof` 语义，不以当前仓库代码为制定依据。字段合法域、错误、副作用和权限由本节接口说明及业务用例共同约束。后续实现须同步检查 Proto 生成绑定、服务端、调用方和测试。Common 公共消息只引用唯一权威，不在本模块复制重定义。

```protobuf
syntax = "proto3";
package windhub.collector.v1;
import "contracts/common.proto";
import "google/protobuf/timestamp.proto";
message DeviceQuery { string device_id = 1; }
message PointQuery { string device_id = 1; string point_id = 2; }
message ListDevicesRequest {
  string filter = 1; uint32 page_size = 2; string page_token = 3;
}
message Device {
  string device_id = 1; string protocol = 2; string endpoint = 3;
  string task_id = 4; string actual_state = 5; string revision = 6;
}
message ListDevicesResponse { repeated Device devices = 1; string next_page_token = 2; }
message GetDeviceResponse { Device device = 1; }
message ListPointsRequest {
  string device_id = 1; string filter = 2; uint32 page_size = 3;
  string page_token = 4;
}
message ListPointsResponse {
  repeated windhub.common.v1.PointMetadata points = 1; string next_page_token = 2;
}
message GetPointResponse { windhub.common.v1.PointMetadata point = 1; }
message ReadPointsRequest {
  string device_id = 1; repeated string point_ids = 2; uint32 timeout_ms = 3;
}
message ReadPointsResponse {
  string device_id = 1; repeated windhub.common.v1.Sample samples = 2;
  google.protobuf.Timestamp queried_at = 3;
}
message Task {
  string task_id = 1; string device_id = 2; string desired_state = 3;
  string actual_state = 4; string revision = 5; string last_error = 6;
}
message ListTasksRequest { string filter = 1; uint32 page_size = 2; string page_token = 3; }
message ListTasksResponse { repeated Task tasks = 1; string next_page_token = 2; }
message GetTaskResponse { Task task = 1; }
message GetPublishingStatusRequest { string channel = 1; }
message PublishingStatus {
  string channel = 1; bool nats_connected = 2; uint64 published = 3;
  uint64 failed = 4; uint64 backpressure = 5; string last_error = 6;
}
message GetPublishingStatusResponse { repeated PublishingStatus channels = 1; }
message InterrogateDeviceRequest {
  string device_id = 1; optional uint32 common_address = 2;
  uint32 timeout_ms = 3;
}
message InterrogateDeviceResponse {
  string status = 1; repeated windhub.common.v1.Sample samples = 2;
  repeated string missing_point_ids = 3; string error_code = 4;
  string error_message = 5;
}
service CollectorService {
  rpc ListDevices(ListDevicesRequest) returns (ListDevicesResponse);
  rpc GetDevice(DeviceQuery) returns (GetDeviceResponse);
  rpc ListPoints(ListPointsRequest) returns (ListPointsResponse);
  rpc GetPoint(PointQuery) returns (GetPointResponse);
  rpc ReadPoints(ReadPointsRequest) returns (ReadPointsResponse);
  rpc ListTasks(ListTasksRequest) returns (ListTasksResponse);
  rpc GetTask(windhub.common.v1.ObjectId) returns (GetTaskResponse);
  rpc StartTask(windhub.common.v1.OperationRequest) returns (windhub.common.v1.OperationResult);
  rpc StopTask(windhub.common.v1.OperationRequest) returns (windhub.common.v1.OperationResult);
  rpc GetPublishingStatus(GetPublishingStatusRequest) returns (GetPublishingStatusResponse);
  rpc InterrogateDevice(InterrogateDeviceRequest) returns (InterrogateDeviceResponse);
}
```

### 7.2.1 专属 RPC 方法与业务语义

<p class="table-caption">表 7-2 Collector 专有接口---需求---实现映射</p>

| RPC（请求 → 响应） | 业务语义与关键约束 | UR / UC | 设计与测试 |
| --- | --- | --- | --- |
| `ListDevices(ListDevicesRequest) → ListDevicesResponse` | `filter/page_size/page_token` 分页设备；返回协议、endpoint、task_id、actual_state、revision | UR-01、UR-05 / UC-01、02；SC-001、007 | §3、6；UC 级验收 |
| `GetDevice(DeviceQuery) → GetDeviceResponse` | `device_id` 唯一定位；不存在则 NOT_FOUND；只读运行快照 | UR-01、UR-05 / UC-01、02；SC-001、007 | §3；UC 级验收 |
| `ListPoints(ListPointsRequest) → ListPointsResponse` | `device_id/filter/page_size/page_token` 分页测点元数据 | UR-03、UR-05 / UC-01、02；SC-003、007 | §8；UC 级验收 |
| `GetPoint(PointQuery) → GetPointResponse` | 设备及点 ID 定位 `PointMetadata`；检查可读/可写及协议地址的真实语义 | UR-03、UR-05 / UC-01、02；SC-003、007 | §8；UC 级验收 |
| `ReadPoints(ReadPointsRequest) → ReadPointsResponse` | **主动从协议设备读取**指定 `point_ids[]`，受 `timeout_ms` 限制；返回逐点 `Sample` 与 `queried_at`，不能描述成内存 LatestValues | UR-03、UR-05 / UC-01、02；SC-003、007 | §4、10；UC 级验收 |
| `ListTasks(ListTasksRequest) → ListTasksResponse` | 任务分页列表，显示已生效配置和运行状态 | UR-02、UR-05 / UC-02；SC-002、007 | §4；UC 级验收 |
| `GetTask(common.ObjectId) → GetTaskResponse` | 以 `id` 定位 Task，**非约定必须按 device_id**；Task 包括 task_id/device_id/desired_state/actual_state/revision/last_error | UR-02、UR-05 / UC-02；SC-002、007 | §4；UC 级验收 |
| `StartTask(common.OperationRequest) → common.OperationResult` | `id` 为任务标识；按 `expected_revision` 乐观并发；`accepted` 不等于已运行 | UR-02、UR-05 / UC-02；SC-002、007 | §4、10；UC 级验收 |
| `StopTask(common.OperationRequest) → common.OperationResult` | 运行时 STOP 后安全停采；报告 `operation_id/accepted/desired_state/actual_state/revision/error_code/message` | UR-02、UR-05 / UC-02；SC-002、007 | §4、10；UC 级验收 |
| `GetPublishingStatus(GetPublishingStatusRequest) → GetPublishingStatusResponse` | 按 channel 返回 NATS 状态及 published/failed/backpressure/last_error，不代表 Sink 入库 | UR-04、UR-05 / UC-01、03；SC-003、007 | §8；UC 级验收 |
| `InterrogateDevice(InterrogateDeviceRequest) → InterrogateDeviceResponse` | **IEC104 总召**；`device_id`、optional `common_address`、`timeout_ms`；返回 status/samples/missing_point_ids/error_code/error_message，其他协议不能冒称支持 | UR-03、UR-05 / UC-01、02；SC-003、007 | §8；UC 级验收 |

`ReadPoints` 与周期采集实例分离：它是可控的一次性主动操作，不更改START/STOP，必须与同设备连接生命周期及后台采集协调。`InterrogateDevice`的 IEC104 总召也是主动协议操作，不把 RPC 返回当作后台 LISTEN的新生命周期。返回不完整点集时明确缺失/错误，不得隐式填零；一次只读操作的失败不得触发无界重试。

### 7.2.2 RPC 字段与业务操作的最小确定契约

本节不新增 Proto 字段。`common.proto` 与 `collector.proto`中未提供的幂等键、错误明细、服务端流式能力，不得写成调用方必传项。

<p class="table-caption">表 7-3 RPC 字段与业务操作的最小确定契约：细化设计用例与验收契约</p>

| 业务操作 | 输入裁决 | 输出、状态与边界 |
| --- | --- | --- |
| `StartTask` / `StopTask` | `OperationRequest.id` 解析唯一 task_id；`expected_revision` 为运行期 CAS，必须匹配当前任务 revision，与配置 Hash 无关 | accepted 表示运行期意图获受理，不保证实际运行/停止；operation_id 由服务生成；不写 Configuration 或本地文件 |
| `ReadPoints` | `device_id` 必填；空 `point_ids` 是否表示全部点由服务本章统一规定为**全部可读点**，仍受单次点数上限；逐点校验 ACL、可读权限及地址；`timeout_ms=0` 使用服务端上限而非无限等待 | `Sample` 保留 `point_id`、缺值与 `quality/error_code`；`queried_at` 是本次调用观测时间而非设备采样时间；不能把最新值缓存冒充本次主动读取 |
| `InterrogateDevice` | 仅 IEC104；`common_address` 不提供时采用已生效设备地址；主动总召与采集监听及同会话操作按协议安全规则串行或隔离 | `status` 表示总召总体状态，`samples` 表示明确收到的结果，`missing_point_ids` 不得伪造数值；超时可部分成功，`error_code` 必须能区分超时与协议失败 |
| `GetMetrics` | `scope` 仅允许约定的服务/设备/任务等范围，`window_ms` 必须为支持的窗口；不允许通过 query 驱动采样 | 无可信数据的指标**不列入 metrics**，不得返回伪 0；服务端不额外返回未在 Proto 声明的 `valid` 字段 |
| `GetEvents` | `from_time <= to_time`，分页 token 必须绑定过滤条件与稳定的事件快照边界 | 结果为当前内存持有的有限事件集合；不得暗示进程重启前历史完整 |
| `Diagnose` | `stages` 为空表示按目标默认诊断计划；空计划返回 UNKNOWN 且 `stages` 为空；阶段必须有超时与权限约束 | `overall_status=PASS` 仅表示**实际执行且定义范围内**的检查全部通过；有未执行关键阶段时报告 UNKNOWN 或说明 `limitations`，不推定 Sink 入库成功 |

### 7.2.3 错误、期限、并发及安全契约

RPC 层按 Proto 参数和应用状态实施校验及标准 gRPC 状态（如INVALID_ARGUMENT、NOT_FOUND、ABORTED、FAILED_PRECONDITION、RESOURCE_EXHAUSTED、UNAVAILABLE、PERMISSION_DENIED）；运行期意图已受理但未收敛时返回真实 OperationResult，不以传输成功暗示执行完成。请求取消或超时不代表协议 I/O已结束；底层所有者继续跟踪直至安全收敛或可信隔离。所有列表、主动读取、事件分页、诊断的返回量与并发必须有界；不得输出凭据。服务端支持CommonService 和 CollectorService的全部已公布方法，不支持的协议专用操作必须明示能力限制，而不是返回伪成功。

### 7.2.4 契约符合性及变更规则

第 10 章的接口契约验收须覆盖目标 **20 项 RPC**（CommonService 九项，CollectorService 十一项；其中 Watch 是 Server Streaming），并分别验证 `oneof`、`optional`、Timestamp、分页、合法配置哈希与点表身份、`DiagnosticStage.evidence` 与 `DiagnoseResponse.limitations`、主动读取和 IEC104 总召，以及 Watch 的首帧、过滤、限流、缺口与取消。项目中其他服务的 Proto 不属于 Collector 的 Server 实现责任。实现中如发现 `common.proto`缺少明确表达的状态（例如 Metrics 的有效性字段），登记 GAP并由统一契约所有方裁定，**不得私增 Proto 或在 Collector内维护旧版本兼容层**。

### 7.2.5 对外接口与 Contracts

Collector 的主动 ReadPoints、任务控制与指标诊断沿正式业务 Proto；数据输出仅经 NATS Core/JetStream 的正式 SampleBatch 线格式。业务 RPC 不提供配置源表 CRUD、历史快照或发布存储接口；StartTask/StopTask 提供运行期 Task 控制。

通用 RPC 的冻结设计为 Common.GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose、GetConfig、ReloadConfig、Watch，均由 CommonService 提供（8 Unary + 1 Server Streaming）；Configuration 的查询/CRUD 入口独立，不得把资源配置维护并入业务服务。

### 7.2.6 专用 RPC 消息字段与枚举完整基线

本节以下列完整表格定义 Collector 专用 RPC 的目标 Wire 字段、编号及枚举；需保留 optional、repeated、oneof 等语义。实现状态与契约差异由独立验收记录，不作为正式设计正文。

<p class="table-caption">表 7-4 专用 RPC 消息字段与枚举完整基线（RPC、请求）</p>

| RPC | 请求 | 返回 |
|---|---|---|
| `ListDevices` | `ListDevicesRequest` | `ListDevicesResponse` |
| `GetDevice` | `DeviceQuery` | `GetDeviceResponse` |
| `ListPoints` | `ListPointsRequest` | `ListPointsResponse` |
| `GetPoint` | `PointQuery` | `GetPointResponse` |
| `ReadPoints` | `ReadPointsRequest` | `ReadPointsResponse` |
| `ListTasks` | `ListTasksRequest` | `ListTasksResponse` |
| `GetTask` | `windhub.common.v1.ObjectId` | `GetTaskResponse` |
| `StartTask` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` |
| `StopTask` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` |
| `GetPublishingStatus` | `GetPublishingStatusRequest` | `GetPublishingStatusResponse` |
| `InterrogateDevice` | `InterrogateDeviceRequest` | `InterrogateDeviceResponse` |

<p class="table-caption">表 7-5 Collector 专用消息完整字段号与线类型（与上述代码逐项对应）</p>

| 消息 | 字段号、类型和名称 |
|---|---|
| `DeviceQuery` | `1: string device_id` |
| `PointQuery` | `1: string device_id`；`2: string point_id` |
| `ListDevicesRequest` | `1: string filter`；`2: uint32 page_size`；`3: string page_token` |
| `Device` | `1: string device_id`；`2: string protocol`；`3: string endpoint`；`4: string task_id`；`5: string actual_state`；`6: string revision` |
| `ListDevicesResponse` | `1: repeated Device devices`；`2: string next_page_token` |
| `GetDeviceResponse` | `1: Device device` |
| `ListPointsRequest` | `1: string device_id`；`2: string filter`；`3: uint32 page_size`；`4: string page_token` |
| `ListPointsResponse` | `1: repeated windhub.common.v1.PointMetadata points`；`2: string next_page_token` |
| `GetPointResponse` | `1: windhub.common.v1.PointMetadata point` |
| `ReadPointsRequest` | `1: string device_id`；`2: repeated string point_ids`；`3: uint32 timeout_ms` |
| `ReadPointsResponse` | `1: string device_id`；`2: repeated windhub.common.v1.Sample samples`；`3: google.protobuf.Timestamp queried_at` |
| `Task` | `1: string task_id`；`2: string device_id`；`3: string desired_state`；`4: string actual_state`；`5: string revision`；`6: string last_error` |
| `ListTasksRequest` | `1: string filter`；`2: uint32 page_size`；`3: string page_token` |
| `ListTasksResponse` | `1: repeated Task tasks`；`2: string next_page_token` |
| `GetTaskResponse` | `1: Task task` |
| `GetPublishingStatusRequest` | `1: string channel` |
| `PublishingStatus` | `1: string channel`；`2: bool nats_connected`；`3: uint64 published`；`4: uint64 failed`；`5: uint64 backpressure`；`6: string last_error` |
| `GetPublishingStatusResponse` | `1: repeated PublishingStatus channels` |
| `InterrogateDeviceRequest` | `1: string device_id`；`2: optional uint32 common_address`；`3: uint32 timeout_ms` |
| `InterrogateDeviceResponse` | `1: string status`；`2: repeated windhub.common.v1.Sample samples`；`3: repeated string missing_point_ids`；`4: string error_code`；`5: string error_message` |

<p class="table-caption">表 7-6 专用 RPC 消息字段与枚举完整基线（枚举、数值映射）</p>

| 枚举 | 数值映射 |
|---|---|
| 无专用 Proto enum | 状态和操作取值采用当前字段声明的 string/标量类型；封闭合法值与非法输入处理遵守本章业务规则，不推定不存在的数值枚举 |

### 7.2.7 采集与采样发布接口的业务语义

<p class="table-caption">表 7-7 采集与采样发布接口的业务语义（字段及接口、类型与单位）</p>

| 字段及接口 | 类型与单位 | 有效域及来源 | 错误、副作用与验收 |
|---|---|---|---|
| `ReadPointsRequest.device_id`、`point_ids[]` | string、repeated string | 当前 Device/PointTable 的已登记测点 | 执行一次实际现场读，不读取采集缓存、不自动发布 |
| `ReadPointsRequest.timeout_ms` | uint32 / ms | 0 采用服务端已配置安全默认期限；正值受上限约束，不能推断原生 I/O 已停止 | 结果 UNKNOWN 时不得冒充确认失败 |
| `ReadPointsResponse.samples[]` | repeated `Sample` | 值、质量、来源时间、类型按冻结公共结构 | 部分失败逐点保留，禁止无声明填零 |
| `Task.desired_state/actual_state` | string / 状态 | 分别来自当前管理意图和真实任务 | 不以任务 enabled 推断设备已连接 |
| `SampleBatch` 设备样本 | Pydantic 结构化消息 | device_id、point_id、配置闭包、采样时间、质量及 TTL | 历史完整行不得拆分，NATS ACK 不等于 TDengine 持久确认 |
| `GetPublishingStatus` | channel | 当前发布通道的连接、积压、确认等事实 | 不伪报下游数据已消费 |

目标 gRPC 消息字段号见第 7.2.6 节，公共消息字段以 Common v1_9 为准。不同协议的原生批读能力以真实 Driver 能力声明为限。

### 7.2.8 专用 RPC 字段完整约束与异常

以下表格与完整 `collector.proto`、§7.2.1～§7.2.7 的业务语义配套；共享 `PointMetadata`、`Sample`、`OperationRequest` 等字段以 Common v1_9 为唯一权威。Protobuf 非 optional 标量不携带显式 presence；不能把默认零值判作有效测量。

<p class="table-caption">表 7-8 Collector 专用消息逐字段合法域、单位与副作用（56 项）</p>

| 消息.字段（编号） | Proto 类型 | 单位 | 合法值/取值和数据来源 | 失败及业务副作用 |
|---|---|---|---|---|
| `DeviceQuery.device_id` (1) | `string` | — | 非空、属于当前 Farm/有效配置中的设备；跨设备/越权拒绝 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `PointQuery.device_id` (1) | `string` | — | 非空、属于当前 Farm/有效配置中的设备；跨设备/越权拒绝 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `PointQuery.point_id` (2) | `string` | — | 非空、必须属于所请求设备的真实点表 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListDevicesRequest.filter` (1) | `string` | — | 仅按已公布筛选字段合法过滤，空串表示未增加筛选 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListDevicesRequest.page_size` (2) | `uint32` | — | 0 采用服务默认值，其他值不得超过受控分页上限 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListDevicesRequest.page_token` (3) | `string` | — | 不透明游标，绑定调用者、过滤条件和数据快照 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Device.device_id` (1) | `string` | — | 非空、属于当前 Farm/有效配置中的设备；跨设备/越权拒绝 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Device.protocol` (2) | `string` | — | 已注册的 ADS、Modbus 或 IEC104 协议，和正式点表一致 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Device.endpoint` (3) | `string` | — | 当前配置的真实通信对端，不得用占位连接表示在线 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Device.task_id` (4) | `string` | — | 指向真实设备归属采集任务的唯一 ID | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Device.actual_state` (5) | `string` | — | 必须反映会话/任务实际状态，与 desired_state 分开 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Device.revision` (6) | `string` | — | 只表示设备/任务业务对象并发标识，不是全局配置 Hash | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListDevicesResponse.devices` (1) | `repeated Device` | — | 当前可见设备的稳定分页结果，无隐式创建；列表必须有界，零项按该消息允许的空结果/空请求语义判定 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListDevicesResponse.next_page_token` (2) | `string` | — | 有后续页时提供不透明续页标识，否则为空 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `GetDeviceResponse.device` (1) | `Device` | — | 成功时必须返回与请求完全匹配的设备对象，不存在时 NOT_FOUND | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListPointsRequest.device_id` (1) | `string` | — | 非空、属于当前 Farm/有效配置中的设备；跨设备/越权拒绝 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListPointsRequest.filter` (2) | `string` | — | 仅按已公布筛选字段合法过滤，空串表示未增加筛选 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListPointsRequest.page_size` (3) | `uint32` | — | 0 采用服务默认值，其他值不得超过受控分页上限 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListPointsRequest.page_token` (4) | `string` | — | 不透明游标，绑定调用者、过滤条件和数据快照 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListPointsResponse.points` (1) | `repeated windhub.common.v1.PointMetadata` | — | 必须返回合法设备 PointMetadata，保持稳定排序和分页，不包含虚构读写能力；列表必须有界，零项按该消息允许的空结果/空请求语义判定 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListPointsResponse.next_page_token` (2) | `string` | — | 有后续页时提供不透明续页标识，否则为空 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `GetPointResponse.point` (1) | `windhub.common.v1.PointMetadata` | — | 对应设备下唯一可读或可写点元数据 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ReadPointsRequest.device_id` (1) | `string` | — | 非空、属于当前 Farm/有效配置中的设备；跨设备/越权拒绝 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `ReadPointsRequest.point_ids` (2) | `repeated string` | — | 空集表示本设备全部可读点；非空按请求顺序逐点校验，整体受点数上限约束；列表必须有界，零项按该消息允许的空结果/空请求语义判定 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `ReadPointsRequest.timeout_ms` (3) | `uint32` | ms | 单位 ms，0 使用已配置安全默认上限，不能表示无限等待 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `ReadPointsResponse.device_id` (1) | `string` | — | 非空、属于当前 Farm/有效配置中的设备；跨设备/越权拒绝 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `ReadPointsResponse.samples` (2) | `repeated windhub.common.v1.Sample` | — | 主动执行一次真实设备协议读取；每个样本 Common.Sample 保留质量、设备时标、 queried_at 与缺值，不可来自 LatestValues；列表必须有界，零项按该消息允许的空结果/空请求语义判定 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `ReadPointsResponse.queried_at` (3) | `google.protobuf.Timestamp` | UTC | 本次主动查询的 UTC 观测时间，不得冒充设备采样时刻 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `Task.task_id` (1) | `string` | — | 指向真实设备归属采集任务的唯一 ID | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Task.device_id` (2) | `string` | — | 非空、属于当前 Farm/有效配置中的设备；跨设备/越权拒绝 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Task.desired_state` (3) | `string` | — | 来自当前活动任务的运行期意图，不修改 Configuration 持久使能 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Task.actual_state` (4) | `string` | — | 必须反映会话/任务实际状态，与 desired_state 分开 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Task.revision` (5) | `string` | — | 只表示设备/任务业务对象并发标识，不是全局配置 Hash | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `Task.last_error` (6) | `string` | — | 最近真实故障的诊断信息，可空但不能泄漏敏感内容 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListTasksRequest.filter` (1) | `string` | — | 仅按已公布筛选字段合法过滤，空串表示未增加筛选 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListTasksRequest.page_size` (2) | `uint32` | — | 0 采用服务默认值，其他值不得超过受控分页上限 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListTasksRequest.page_token` (3) | `string` | — | 不透明游标，绑定调用者、过滤条件和数据快照 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListTasksResponse.tasks` (1) | `repeated Task` | — | 只返回当前配置和授权可见任务，不混入历史任务；列表必须有界，零项按该消息允许的空结果/空请求语义判定 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `ListTasksResponse.next_page_token` (2) | `string` | — | 有后续页时提供不透明续页标识，否则为空 | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `GetTaskResponse.task` (1) | `Task` | — | 根据任务 ID 返回唯一任务，缺失 NOT_FOUND | 非法参数 INVALID_ARGUMENT、对象缺失 NOT_FOUND、越权 PERMISSION_DENIED；只读无副作用 |
| `GetPublishingStatusRequest.channel` (1) | `string` | — | 空表示当前可见的发布通道；非空必须是受支持 NATS 通道 | 真实 ACK 和 Sink 最终存储分别报告，查询无副作用 |
| `PublishingStatus.channel` (1) | `string` | — | 空表示当前可见的发布通道；非空必须是受支持 NATS 通道 | 真实 ACK 和 Sink 最终存储分别报告，查询无副作用 |
| `PublishingStatus.nats_connected` (2) | `bool` | — | 根据实际连接健康判断；false 不可隐式提升为发布成功；无 optional 时 true/false 不区分字段是否曾设置 | 真实 ACK 和 Sink 最终存储分别报告，查询无副作用 |
| `PublishingStatus.published` (3) | `uint64` | 次 | 按照通道分别定义：realtime 为 NATS Core 客户端成功提交数，reliable 为 JetStream PubAck 完成数；两者均不表示 Sink/Storage 持久化 | 真实 ACK 和 Sink 最终存储分别报告，查询无副作用 |
| `PublishingStatus.failed` (4) | `uint64` | 次 | 真实发布拒绝/故障计数，与 UNKNOWN 状态的口径必须明确区分 | 真实 ACK 和 Sink 最终存储分别报告，查询无副作用 |
| `PublishingStatus.backpressure` (5) | `uint64` | 次 | 实际有界队列拥塞或拒绝计数，单位批/次按指标定义 | 真实 ACK 和 Sink 最终存储分别报告，查询无副作用 |
| `PublishingStatus.last_error` (6) | `string` | — | 最近真实故障的诊断信息，可空但不能泄漏敏感内容 | 真实 ACK 和 Sink 最终存储分别报告，查询无副作用 |
| `GetPublishingStatusResponse.channels` (1) | `repeated PublishingStatus` | — | 只提供当前实际 NATS 通道，published/failed/backpressure 来自真实发布计数；列表必须有界，零项按该消息允许的空结果/空请求语义判定 | 真实 ACK 和 Sink 最终存储分别报告，查询无副作用 |
| `InterrogateDeviceRequest.device_id` (1) | `string` | — | 非空、属于当前 Farm/有效配置中的设备；跨设备/越权拒绝 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `InterrogateDeviceRequest.common_address` (2) | `optional uint32` | — | IEC104 公共地址，可选；未提供采用活动配置，明确提供的零按协议合法性验证；必须按 presence 区分显式设置与缺省 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `InterrogateDeviceRequest.timeout_ms` (3) | `uint32` | ms | 单位 ms，0 使用已配置安全默认上限，不能表示无限等待 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `InterrogateDeviceResponse.status` (1) | `string` | — | 总召真实完整/部分/失败状态，不得把响应收到误认为所有点齐全 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `InterrogateDeviceResponse.samples` (2) | `repeated windhub.common.v1.Sample` | — | 仅 IEC104 显式总召获得的实际样本，允许部分返回并列出缺失点，不得填零；列表必须有界，零项按该消息允许的空结果/空请求语义判定 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `InterrogateDeviceResponse.missing_point_ids` (3) | `repeated string` | — | 未在期限内收到或无法有效关联的点 ID，按正式预期点集计算；列表必须有界，零项按该消息允许的空结果/空请求语义判定 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `InterrogateDeviceResponse.error_code` (4) | `string` | — | 封闭错误代码；成功时不得同时返回非空失败码 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |
| `InterrogateDeviceResponse.error_message` (5) | `string` | — | 诊断信息必须脱敏，不得覆盖强类型 status 判定 | 超时/不支持协议必须明确返回缺测或错误，不改变采集 Task 的 START/STOP |

### 7.2.9 NATS SampleBatch v4 公共传输契约

Collector 与 Sink 共同遵守本节定义的**唯一 SampleBatch / SampleItem 传输目标契约**，具体序列化/校验模型由后续生产代码实现；不得以现有 `sample_batch.py` 字段反向决定正式设计，也不得在 Collector、Sink 复制出不兼容的第二套 Schema。变更该契约必须同步核对 Sink 入口、Storage 消费方、跨模块测试和配置。

```python
from datetime import datetime
from typing import Literal
from pydantic import BaseModel

class SampleItem(BaseModel):
    point_id: str
    sample_id: str
    value: float | int | bool | str | None
    quality: Literal["not_collected", "good", "bad", "uncertain"]
    sample_time: datetime
    source_time: datetime | None = None
    receive_time: datetime | None = None
    max_staleness_ms: int | None = None
    raw_payload_hex: str | None = None

class SampleBatch(BaseModel):
    schema_version: Literal[4] = 4
    batch_id: str
    mode: Literal["realtime", "reliable"]
    wind_farm_id: str
    collector_id: str
    task_id: str
    device_type: str
    device_id: str
    point_table_id: str
    device_config_id: str
    sample_time: datetime
    publish_time: datetime
    samples: tuple[SampleItem, ...]
```

<p class="table-caption">表 7-9 SampleBatch v4 和 SampleItem 字段、类型、单位及安全约束</p>

| 字段 | 类型/单位 | 合法值与取值来源 | 错误与副作用 |
|---|---|---|---|
| Batch.schema_version | Literal[4] | 固定 4；不得默默降级使用旧格式 | 版本不匹配拒绝整个批次 |
| Batch.batch_id | str | 当前发送批次唯一稳定身份，可靠重试复用原 ID | 不能更换 ID 伪造新批 |
| Batch.mode | realtime/reliable | 唯一决定 NATS 实时/历史通道与确认策略 | 通道与 Subject 不一致拒绝 |
| Batch.wind_farm_id | str | 有效 Farm Subject token | 不能跨 Farm 归属 |
| Batch.collector_id | str | 当前生产端 Service 身份，合法 Subject token | 与订阅来源不一致拒绝 |
| Batch.task_id | str | 已生效 Collector Task 身份 | 未配置/停用 Task 不得正常发布 |
| Batch.device_type | str | 已配置设备类型 Subject token | 与当前设备语义身份匹配 |
| Batch.device_id | str | 已配置唯一设备身份 Subject token | Sink 逐设备核对来源及映射 |
| Batch.point_table_id | str | `pt_` + 64 位小写 SHA-256；对应有效点表内容 | 失配、过期点表整个批拒绝 |
| Batch.device_config_id | str | `dev_` + 64 位小写 SHA-256；设备及点表联合语义身份 | 与当前正式配置不一致拒绝 |
| Batch.sample_time | UTC datetime | 批次的逻辑样本时间，必须含时区 | 不能替代样本独立时间 |
| Batch.publish_time | UTC datetime | 本批次实际发布构造时刻，必须含时区 | 不能假充设备源时标 |
| Batch.samples | tuple[SampleItem] | 非空；同批 point_id/sample_id 各自不得重复；每条 Item.sample_time 必须等于 Batch.sample_time；默认最多 500 项，默认编码大小不超过 1,048,576 B | 超限/重复语义不合法不得发布 |
| Item.point_id | str | 当前 PointTable 有效业务点身份 | 未知点拒绝，不自动生成测点 |
| Item.sample_id | str | 单条样本的稳定身份，与 batch_id 独立 | 不得因重传重复计算新样本 |
| Item.value | float/int/bool/str/None | 必须符合正式点类型，float 有限，int 范围 -2^63～2^64-1 | 缺测不得填零；非有限值拒绝 |
| Item.quality | 四态 string | 小写 not_collected/good/bad/uncertain；not_collected 时 value、raw 均为空 | 不得将 BAD/UNCERTAIN 自动提升为 GOOD |
| Item.sample_time | UTC datetime | 单点采样时刻，和 queried_at、发布时刻分开 | 不允许缺失时标或默认本次发布时刻伪造 |
| Item.source_time | UTC datetime 或 None | 有可信设备原生时间才设置；否则为空 | 不确定源时刻不得伪造 |
| Item.receive_time | UTC datetime 或 None | 原生 Driver 收到数据的时间，若缺省必须能解释来源 | 不得代替设备时间或构造伪时间 |
| Item.max_staleness_ms | int 或 None，ms | realtime 必填且为 1～2^63-1 ms；reliable 必须为 None；每条样本独立 TTL | 过期在 Sink 按实时/历史语义分别裁决 |
| Item.raw_payload_hex | str 或 None | 非空时为 1～2048 B 的小写十六进制，长度偶数 | not_collected 不允许携带原始字节；超限拒绝 |

**设计目标与交付确认：**`SampleBatch.subject()` 对实时生成 `wh.rt.batch.{farm}.{collector}.{device}`，可靠历史生成 `wh.hist.batch.{farm}.{collector}.{device}`。Collector 每设备/通道以不可变 Batch 发布；NATS Core 发送完成不是可靠持久确认，JetStream PubAck 也不是 Sink/Storage/TDengine 最终写入。Sink 必须使用同一 `SampleBatch.decode`，先验证格式、身份、批次大小与点表/设备语义身份，再派发，不能按旧的逐测点 Subject 解码。

## 7.3 公共接口实现和错误映射

Collector 实现 Common v1_9 九项 RPC；只引用公共字段定义，不复制/改写共享 Proto。每项必须使用 Collector 的真实设备、采集任务和 NATS 发布证据，而非静态模板值。

<p class="table-caption">表 7-10 Collector Common RPC 的来源、有效性及错误规则</p>

| RPC | 数据来源 | 有效性和生效口径 | 失败及副作用 |
|---|---|---|---|
| `GetServiceInfo` | 当前进程的 Service ID、角色、运行实例、软件及契约版本、启动时间 | 进程重启必须更新运行实例，不用设备 ID 代替 Service ID | 非业务查询，不主动访问现场 |
| `GetServiceStatus` | 采集会话、Task 实际/期望状态、NATS 发布器和 Configuration 健康、活动 Hash | READY 须与实际依赖及可采状态相符，不将进程存在冒充正常采集 | 依赖故障真实报告，候选配置失败时保持旧生效 Hash |
| `GetCapabilities` | 已注册 Collector RPC、实际 Core Driver 能力和 NATS 输出通道 | READ/READ_MANY/IEC104 INTERROGATE 等必须与具体协议能力一致 | 不支持的协议操作不得宣称支持 |
| `GetMetrics` | 真实采样成功/缺测/质量、周期时延、在途数、发布 ACK/失败/背压 | 含单位、时间、窗口；无观测值不伪造 0 | scope/window_ms 非法拒绝，指标读取不触发采样 |
| `GetEvents` | 真实 Task 状态变化、连接故障、配置生效、采样/发布失败 | 按过滤和分页返回有限事件快照，不假称跨重启完整 | 对象越权拒绝、凭据脱敏，查询无现场副作用 |
| `Diagnose` | 设备 Session、协议健康、配置闭包、NATS 连通与本机状态的实际探测 | 按阶段、有界超时和证据，未执行阶段 UNKNOWN | 不执行 PLC 写、不隐式设备总召、不自动重连 |
| `GetConfig` | 最后安全应用的 CollectorRuntimeConfig + 全局 config_hash、config_loaded_at | 只给活动配置，不返回候选或 Configuration 源表 | 无生效配置 FAILED_PRECONDITION，返回载荷脱敏 |
| `ReloadConfig` | Configuration 同一快照中 SERVICE_COLLECTOR 目标 DTO/Hash，设备级切换状态 | 仅安全提交后更新活动 Hash；UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED | 旧会话未收敛/对象非法时保持旧配置，禁止盲重采 |
| `Watch` | service.status 的真实首帧及变化序列；GetServiceStatusResponse 为强类型载荷 | 流内 sequence 递增、发出时刻、活动 Hash 有效，有界背压时显式 Gap | 未知 Topic/Filter/权限拒绝，取消释放订阅；绝不触发额外采样或控制 |

本模块按冻结《Common_接口设计_v1_9.md》实现 `Watch(WatchRequest) returns (stream WatchFrame)`。基础 Topic `service.status` 为必备，Filter 为缺失或空 `Any`，Payload 固定为 `GetServiceStatusResponse`；连接建立先发送当前可信快照，随后只在运行/依赖/已生效配置等状态变化时发送新帧。Common 公共帧、Gap、认证、容量和关闭语义不在此重新定义；未知或未授权 Topic、非空错误 Filter、异常 Payload 类型均明确拒绝，导出拥塞有界处理且不得阻塞业务控制或采样。当前不声明新的业务 Topic；未来新增必须先定义专用 Proto 中的 Filter/Payload 及验收场景。 `GetCapabilities.features` 仅在实现后如实声明 `watch:service.status`，不能将设计目标当作已发布能力。

**验证目标：**真实 Server Streaming 初始状态帧、一次真实健康/配置变化帧、无状态变化不伪造数据、未知 Topic/非法 Any/无权限拒绝、慢消费者 Gap/背压、断联取消和关闭无残留。必须实际调用已注册的 RPC，不以 Mock 或 Descriptor 代替行为验收。

**配置与状态变化的可观测一致性：**只有 Collector 成功将候选配置经设备级串行化提交为活动配置，才更新 GetConfig/GetServiceStatus 暴露的全局 `config_hash` 并向 `service.status` 订阅者发布变化；Configuration 数据库的 Hash 变化本身不构成 Collector 活动配置变更。Watch 不发起额外采样、点表更新或主动设备连接；流控拥塞不得抢占 POLL/订阅回调与可靠 NATS 发布资源。

## 7.4 关键接口时序

Collector 的配置生效与运行期任务控制是两个独立入口：前者遵守 Common.ReloadConfig 四态与活动全局 Hash，后者不得修改 Configuration 源表。下面只表达跨接口的关键责任边界，详细字段由第 7.1～7.3 节定义，资源关闭由第 4 章规定。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor U as 授权客户端
    participant G as Collector Common gRPC
    participant R as Collector Runtime
    participant CC as Core 配置客户端
    participant C as Configuration
    participant D as Core Session/业务资源
    U->>G: ReloadConfig(request_id)
    G->>R: 鉴权后请求串行 Reload
    R->>CC: 获取 SERVICE_COLLECTOR 与 service_id
    CC->>C: GetServiceRuntimeConfig(service_type, service_id)
    C-->>CC: 同事务 DTO/Hash 或错误
    CC-->>R: 类型化结果
    alt 获取或验证失败
        R-->>G: RELOAD_FAILED + 旧 Hash
    else Hash 相同
        R-->>G: RELOAD_UNCHANGED + 旧 Hash
    else Hash 不同且本模块 DTO 相同
        R->>R: 仅提交新 Hash 和加载时间
        R-->>G: RELOAD_APPLIED + 新 Hash
    else 不可热更
        R-->>G: RELOAD_RESTART_REQUIRED + 旧 Hash
    else 可热更
        R->>D: 准备资源并安全收敛旧计划
        D-->>R: 全部可提交或失败证据
        alt 全部可提交
            R->>R: 原子提交活动 DTO/计划/Hash
            R-->>G: RELOAD_APPLIED + 新 Hash
        else 失败
            R->>D: 撤销候选并恢复或隔离
            R-->>G: RELOAD_FAILED + 旧 Hash
        end
    end
    G-->>U: ReloadConfigResponse(result, config_hash, message)
    U->>G: GetConfig / GetServiceStatus
    G-->>U: 同一实际生效配置身份
```

<p class="figure-caption">图 7-1 Collector 配置读取与 Reload 四态交互</p>

StartTask/StopTask 的独立运行期控制时序见4.5.2，不通过 Configuration 写入配置。Watch 的 service.status 变化来自活动配置或真实运行状态。

# 8. 专题技术设计

本章集中定义采样调度、设备恢复、完整采样、NATS 发布与可靠性等技术机制；专用接口消息字段以第7章唯一为准。

<p class="table-caption">表 8-1 专题技术选型及实现约束</p>

| 技术领域 | 固定选型及依赖约束 | 关键 API 与适用边界 | 验收 |
|---|---|---|---|
| ADS / Modbus / IEC104 | Core；pyads ^3.4 / pymodbus ^3.6 / hat-drivers ^0.10.10 | Core ProtocolPort 与 Driver；不复制协议 SDK，不模拟原生能力 | TC-01、04 |
| RPC 与配置查询 | grpcio ^1.75；protobuf ^6.32 | grpc.aio Server/Channel；Core 配置客户端；生成 stub 仅在边界使用 | TC-02、03 |
| 数据模型与编码 | Pydantic ^2.0、正式 Contracts | SampleBatch / SampleItem、model_validate_json；统一身份和质量校验 | TC-01 |
| NATS | nats-py ^2.10 | NATS publish、jetstream().publish、drain；可靠通道必须取得 PubAck | TC-01、04 |
| 异步调度 | Python 3.12 asyncio | create_task、sleep、Lock、Queue(maxsize)；fixed-rate、不重入、有界背压 | TC-01、04 |
| 阻塞原生 I/O | concurrent.futures.ThreadPoolExecutor | 宿主受管执行器、run_in_executor；不得因取消等待释放在途原生资源 | TC-01、04 |
| Reliable Outbox | SQLite，标准库 sqlite3 | WAL、synchronous=FULL、事务原子受理、唯一 batch_id、PubAck 后删除；单一受管连接所有者 | TC-01、04 |
| 时间 | time.monotonic、datetime UTC | 周期及期限使用单调时钟，采样和发布时刻使用带时区 UTC | TC-01、03 |
| 观测 | Core 横切能力及 Collector 有界内存计数 | 真实事件及窗口，不阻塞采样，不新增长期指标数据库 | TC-03 |

依赖版本约束由项目 pyproject.toml 统一维护，不由模块独立升级；标准库随项目 Python 版本。可靠接纳以完整事件为单位，允许同一发布器在不超过 3 ms 且不超过入队时限十分之一的窗口内合并最多 32 个批次，单个超出合并上限的完整事件单独接纳。重验容量及编码限制后按 FIFO 在同一 FULL 事务追加，各采样事件保留独立标识和时标。提交后才入队并通知调用方，任何一项失败整组不接纳。逐批取得 JetStream PubAck 后允许合并清理本地记录，最多 16 项，队列空立即清理，崩溃时按原身份恢复。不得以合并改变采样截止时间、补发虚构样本或累计确认。SQLite Outbox 的阻塞操作由单一受管执行单元拥有连接和事务，禁止跨线程共享连接或阻塞主事件循环；启动恢复、容量及异常规则见4.5.4。

**宽表目标采样契约。**

固定活动设备语义身份及 device_id，正式 SampleBatch v4 字段见本设计第 7.2.9 节和正式消息契约，派生字段由闭包解析。历史设备采样事件统一 sample_time，允许 NULL；不得让多个 Task/点组同设备同一时刻提交不同部分行。核验现行调度、point_groups、采样事件及消息大小；超限或不满足同步约束时阻断，不拆完整历史行。协议响应可分次读取，不宣称物理同时测量，统一采样事件时间语义由采集计划定义。保留真实原始载荷、质量、必要追踪、实时 TTL。配置切换在途批固定旧身份。

**Reliable 历史采样计划：**每设备唯一历史 Task，激活前检查全可读点覆盖、唯一所有权、统一周期、协议能力及编码限额。poll 每个 fixed-rate 时隙开始固定 sample_time 和配置闭包，按计划完成协议块读取；多次读取不声明物理同时。截止不晚于下一时隙，不重入；已完成值保留，未尝试 NULL/0，已尝试失败 NULL/2；固定点集事件只提交一次。迟到回调不补写，跳过时隙独立计数，不伪造观测。订阅源仅在提供完整同步设备事件时用于 Reliable，其他 subscribe/listen 只用于 Realtime，不跨回调对齐历史。切换先停止旧 Task 新事件、结算旧事件，再激活新计划。验收覆盖多块、部分失败、迟到、重复 Task、超限、热切换及500点10 Hz。

## 8.1 单设备唯一任务与采集机制

每设备一个采集实例。**采集触发策略与 Sink 的下游输出策略分离**；各采集模式统一调用批量回调 `tuple[ProtocolSample, ...]`，一次来源采集完成或一次原生通知形成一个逻辑批次。

<p class="table-caption">表 8-2 单设备唯一任务与采集机制：细化设计用例与验收契约</p>

| 模式 | 采集触发 | 源批次边界 | 协议能力 |
|---|---|---|---|
| `poll` | Task `interval` 周期主动批读，fixed-rate、超期跳过、不重入 | 每次采集周期完成即提交一批 | ADS、Modbus 及声明真实读取能力的协议 |
| `subscribe` | PLC 原生 Notification 回调 | Realtime 按原生事件；Reliable 仅完整同步可读点表事件 | ADS cyclic/on_change；on_change 不作为固定频率历史采样 |
| `listen` | 设备原生主动上送事件 | Realtime 按原生事件；非完整同步事件禁止 Reliable 历史输出 | IEC104 Listener |

例如 `poll.interval=0.1 s` 时，正常情况下每 100 ms 采集并提交一批（约 10 批/s）；绝不等 1 s 凑十个周期再交付。该频率表示**采样与发布提交节奏**，不保证 Broker/Sink 每 100 ms 完成确认；设备 I/O 过慢时记录延迟与跳过时隙。原生 `subscribe/listen` 不臆造计划采样次数，也不增设 Collector 的周期补发或缓存合批功能。

**ADS 通知触发方式（目标协议配置）：**在通用 ADS 协议模板内增加 `notification_trigger: cyclic | on_change`，默认 `cyclic`。`cyclic` 使用已有 `notification_interval`；`on_change` 必须基于 PLC 原生变化通知能力，不通过 Collector 轮询或值比较模拟。ADSSubscription 应按 `notification_trigger` 使用 Core 声明的原生通知能力，且更新点表时保持触发模式。协议模板与参数来源以冻结 Core、Configuration 设计为准。实际 PLC 原生变化通知、块级触发、断连恢复和热更新尚未通过系统验收，不得宣称现场能力 PASS。订阅类型属于 Core 原生协议能力，不作为 Collector 新增业务采集模式。

**源批次与传输子批：**Realtime 原生事件可以确定性拆稳定子批，不跨事件合并；Reliable 一个设备采样事件仅允许一个完整批，超限拒绝激活或阻断，禁止拆分。重投保持原始 ID、时间及内容。Metrics 汇总周期不是采样周期。

**gRPC：**`ReadPoints` 是一次性主动现场设备读，响应 `samples[]` 是本次读点集合；此接口不会创建周期采集任务，也不将其结果额外发布 NATS。客户端需要 10 Hz 时可间隔 100 ms 发起独立 Unary 请求，实际完成率仍受设备 I/O 串行和超时约束。

**专项验收：**覆盖 `poll 0.1 s` 一周期一源批次；ADS 每个原生通知块回调即时成批、块之间互不等待；IEC104 一次原生回调的消息集合即时成批、无事件不发布；超限只拆当前事件；`ReadPoints` 不额外发布；Broker 拥塞时源批次计数/延迟/丢弃/未确认准确。`on_change` 必须通过独立原生测试验收，不得仅以 Mock 回调充当真实支持。

任务根据所属 serv_collector.farm_id 继承 Farm；每个设备必须同 Farm，点表/协议类型与原生值一致。有效许可为 Farm∧Service∧Task。禁用 Task 停止产生新采样；已进入 JetStream 的可靠消息不受禁用动作删除。

采样周期来自 task_collector；按配置测点周期批读，协议客户端允许安全合并连续读但不得跨越非法地址/功能码。设备返回的时间标记与采集时刻分开；只有协议确有源时标才能写 source_time，不能用接收时间伪造设备源时间。RAW/PROTOCOL/BUSINESS 应是可区分的数据等级；协议点与业务点采用当前点表映射，保留质量 GOOD/BAD/UNCERTAIN/NOT_COLLECTED 与缺失项。重复采样/同值不凭值相等而去重。

<p class="table-caption">表 8-3 工业采样与发布的详细约束：调度模式</p>

| 模式 | 触发 | 批次边界 | 使用边界 |
|---|---|---|---|
| POLL | Task 指定固定周期，主动批量读取 | 每个采集时隙形成一个来源事件 | fixed-rate、不重入、超期跳过 |
| SUBSCRIBE | ADS 原生 PLC 通知回调 | 原生通知事件/块 | cyclic/on_change；on_change 不虚构固定周期 |
| LISTEN | IEC104 主动上送 | 每个原生回调事件 | 仅按实际事件，不伪造未出现的样本 |

以 100 ms 周期为例，每个实际完成的时隙都及时提交源批，而不是等待整秒凑满再发送。固定周期描述采集和发布提交节拍，不承诺 Broker/Sink 同周期确认。I/O 超时需要计数跳过时隙并确保旧调用安全结束后才能释放和重建连接。

## 8.2 设备恢复与任务意图

`task_collector.enabled` 为 Configuration 中的持久启用许可；Collector 在内存中维护运行期 START/STOP 意图与真实 `RUNNING/STOPPED/FAULTED/ISOLATED` 状态。手动 StartTask/StopTask 仅改变本进程意图，不更改 SQLite；Watchdog 只恢复当前内存意图为 START 且持久许可仍有效的 Task。发生同步阻塞 I/O 超时必须继续跟踪到底层安全结束或可信隔离后才能释放和重建连接。

## 8.3 采样数据完整性

每个样本保留设备、测点、原始标量/协议类型、来源时间、采集接收时间及质量；不得预先应用 scale/offset 或 Quantity/Unit 工程与业务换算。分批采集不得由于缺点、乱序或单点异常错误关联其余点。最新值缓存仅存运行事实，不把静态点表周期重复发布。

### 8.3.1 原始标量、PointTable ID 与采集计划绑定

Collector 由 Core 协议驱动得到原生解码标量、质量和时间，不在发布前应用 PointTable 比例/偏移、BusinessPoint 映射或标准单位换算。**Collector 对 NATS 的唯一正式源数据格式是 本设计第 7.2.9 节引用的正式 SampleBatch v4；此处不重复定义字段或编码。**

Collector Task Instance 用 `group` 选择 Device Instance 中属于该组的设备集合；再逐台依据固定 DeviceModel/PointTable 解析 `device_type` 与 `point_table_id`；采集任务启动/热更时生成不可变采集计划并固定这些身份，禁止配置切换时将不同 PointTable 的数据混入同一批。若 PointTable、BusinessPoint 或 Units 的解释语义改变，应先发布新且不可变的 PointTable ID，再在采集安全边界切换计划。全局 Configuration `config_hash` 仅用于运行配置生效状态与审计，不作为样本数据的修订身份，**不进入采样数据包**；也不生成 `data_version`。

正式 SampleBatch v4 包含 `device_type` / `point_table_id` 等字段；重试及分批仍须维持样本身份和不可变历史解释规则。重发不改 `batch_id`、`sample_id` 与点表身份；任何无法解析的点表引用不得以最新版本猜测。

serv_collector、task_collector、inst_device、dev_model、pt_table/pt_member/pt_point、inst_broker 及相关设备协议扩展 View；NATS Broker 为共享 inst_broker 记录，不在每个任务内保存一套连接配置。

每设备一个可靠历史采样计划，保证点组覆盖、所有权、周期、协议能力和消息大小限制互相一致。一个设备采样时隙先固定采样时间与采集时生效的设备/点映射结构身份，再完成允许的各协议块读取；多次读取不能称为物理同时测量。完成值和未读/读取失败必须区别，无法读取点按明确的 NULL/Quality 规则提供，不从后来的采样周期补凑一条旧完整行。同一设备同一采样时隙不得由多个 Task 生成部分重叠历史记录。

超限不得拆分一个历史同步采样事件后仍冒充完整设备宽表行；应报告配置不可满足或明确拒绝该计划。迟到回调不能追加到已封闭时隙。Realtime 原生订阅事件可按稳定规则发送子批，但不跨不相关源事件合并，也不要求每个模型步均被采到。

采集层从 RuntimePoint 的 `raw_dtype` 向 ADS/Modbus Core 协议 Point 传递原生 `data_type`，协议地址扩展由 `protocol_address_fields` 提供；禁止从业务 dtype 猜测源协议类型。采集层保留协议原始标量和采集来源时间，不在 Collector 预先应用 PointTable 工程 scale/offset 及 BusinessPoint 单位转换。业务转换属于后续拥有映射语义的模块，保证 RAW/PROTOCOL/BUSINESS 阶段清晰。采样返回的 sample_timestamp 与本次 queried_at 区分，单点失败不能错配其余点；不存在或不可读取点不能填成成功值。

ReadPoints 是一次性主动现场读取，不创建后台 Task、不发布附加 NATS 消息；InterrogateDevice 的 IEC104 总召结果必须分别表述命令受理、实际收到的点和未返回点，不能把超时冒充总召完成。

## 8.4 NATS 投递及可靠性边界

正式来源载荷为同步 SampleBatch v4；全局 `config_hash` 不进入 SampleBatch。采集计划依据 Configuration 中 `serv_collector`、`task_collector`、`inst_device` 与 `pt_*` 的有效关联数据，所有历史 PointTable 身份不可从“当前最新”推断。

Realtime NATS Publish 返回仅表示本机提交；Reliable 以 JetStream PubAck 表示 Broker 确认。正式 SampleBatch v4 按 Contracts 中的消息契约 携带固定 device_config_id、point_table_id、device_type 和统一 sample_time，每个同步设备采样事件独立成批，历史完整行超限不得拆分。Reliable 通过已提交的独立 SQLite Outbox 在重启后原样重发；尚未成功写入 Outbox 的来源事件不得声明持久受理。Realtime 为有界内存发送，不承诺跨重启恢复；未知与确定失败分别计数。Sink 负责目标确认，Collector 不将 PubAck 解释为目标入库成功。

可靠发布 ACK 必须来自 JetStream 明确接收结果；Realtime 非可靠最新值不等同历史全量。NATS 不可用时记录业务 DEGRADED/FAILED 及重试边界，不在内存中无限积压。

NATS Core publish 本地成功只代表客户端已受理发送，JetStream PubAck 代表 Broker 确认，不代表 Sink 已接收或 TDengine 已持久化。发布超时可能是已发送但未确认，单列 unconfirmed，不能同时算作确定失败和确定丢失。采集队列、最新值缓存、指标窗口和异常事件均有界；NATS 失效时通过业务状态和背压准确报告，不无限缓冲或伪造历史。

## 8.5 指标时间与长期存储职责

Collector 仅缓存最新值、累计计数、滚动窗口及有限错误事件；固定基础窗口以UTC 对齐并发往指标Subject，随消息提供分子分母和唯一窗口标识。长期历史属于 Sink或外部平台。时间间隔测量用单调时钟，事件持久标识和归档时间用 UTC。

## 8.6 主动协议操作、部分成功与发布确认

`ReadPoints` 为 **一次性主动设备读取**：由`ReadPointsRequest.device_id/point_ids/timeout_ms`决定范围；不存在或不可读点不得被填入成功 Sample。逐点结果以`Sample.value` 的 optional 存在性、`quality/error_code/error_message`表达真实读取结果，`sample_timestamp` 与 `queried_at`分开；批量读取中部分成功仅发布/返回真实成功值，不错配点位。`InterrogateDevice`专属于 IEC104，总召地址存在性由 `optional common_address`表示；未返回点位加入`missing_point_ids`，不能把请求超时解释成总召完成。后台 POLL 为fixed-rate 不重入、超期跳过；SUBSCRIBE/LISTEN 不制造假定周期数量。

NATS realtime `publish()` 本地提交成功仅意味着客户端接受发送；JetStream PubAck 代表服务端确认，不代表 Sink入库；发布超时一律单独记录"未确认"（可能已发送）。区分`attempted`、`client_submitted`、`pubacked`、`failed`、`unconfirmed`、`not_attempted`、`dropped`，不得将UNKNOWN 同时算作确定失败和确定丢失；`GetPublishingStatus` 的`published/failed/backpressure` 属于 Proto 汇总字段，内部细分指标通过Metrics 及事件表达。任何缓存均有上限及过期规则，NATS故障不得阻塞后台采集或无界积压。

## 8.7 外部适配与集成契约

### 8.7.1 外部依赖与适配能力

<p class="table-caption">表 8-4 外部依赖及证据边界</p>

| 外部系统 | 集成协议 | Collector 职责 | 不负责的事项 |
|---|---|---|---|
| PLC / 风机主控 / G2 | ADS、Modbus TCP、IEC104 | 按 Core 能力连接、读取、订阅、监听、恢复 | 设备写控制 |
| Configuration | gRPC | 复用 Core 客户端获取同事务 DTO/Hash | 数据库管理、全局 Hash 计算 |
| NATS Core | Realtime Subject | 发布最新采样、记录提交及未确认 | 保证订阅者接收 |
| NATS JetStream | Reliable Subject | 发布并等待 PubAck | Sink 下游入库确认 |
| Sink Service | NATS 消费 | 提供正式 SampleBatch | Sink 业务派发、入库或重放 |
| CLI/运维端 | gRPC | 20 RPC 与权限检查 | 私有调试入口 |

### 8.7.2 数据与控制映射及冲突规则

每台设备与其版本化点表一一对应。读取仅允许配置中可读的点，缺测返回逐点BAD 与原因，不制造数值零。IEC104 总召与主动读遵循 Driver能力和有界期限。Sample Message 的设备 ID、点ID、质量、时间戳与发布主题使用公共契约；重复点、未配置点、越权点明确拒绝。Collector不发送控制写指令。

### 8.7.3 资源与连接生命周期

单台设备持有独立 Driver Session；同设备后台采集、主动读、健康检查及总召串行协调。任务STOP、热更新、Watchdog 恢复、进程关闭均等待底层 I/O安全收敛，再按句柄→Session 顺序释放。协议连接、订阅握手、NATS发布、Drain 和关闭均设有上限并报告 UNKNOWN 或ISOLATED，不可将超时视为已安全关闭。系统恢复只能依据已运行时 START意图。

### 8.7.4 故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

**评价所需采样证据。** 评价任务复用原始采集链。目标、反馈、风速与初始工况按相应点的实际采样周期和质量单独标记。不同采样时刻不因同批发送变成同一时刻。Collector 不按评价规则筛除坏质量、未变化或无阶跃样本，按原任务的周期或变化上送语义产生数据。仅变化上送且无连续性证据的点不能单独证明稳定保持。第三方控制目标须来自已配置的真实采集点，禁止从反馈反推。

## 8.8 安全、可观测性与运行指标

### 8.8.1 安全与故障隔离

外部管理端遵守项目统一 gRPC内网隔离与应用层授权策略；配置写入、任务控制和主动诊断需权限；日志、Metrics、配置回显不得泄漏凭据。设备间独立故障域，配置热更最小影响；任务取消、超时不表示底层I/O 已结束。进程关闭须拒绝新工作、停止采集、尝试排空发布、释放设备连接及ADS 本地资源，并报告未能安全退出的资源。

### 8.8.2 Diagnose 分段契约

<p class="table-caption">表 8-5 数据通路诊断层级</p>

| 阶段 | 检查内容 | 不能据此认定 |
| --- | --- | --- |
| D1 网络/端口 | 设备网络连通、端口可达 | 协议握手成功 |
| D2 协议 | ADS/Modbus/IEC104 会话与只读交互 | 所有测点有效 |
| D3 采集/编码 | 指定测点的读值、质量、类型和编码 | NATS 已接收 |
| D4 NATS | 网络会话、Subject、必要时隔离测试消息 | Sink 数据库已入库 |
| D5 最终边界 | 汇总已执行检查与未验证范围 | 未执行步骤通过、下游端到端成功 |

默认非侵入式。主动测试发布须显式授权并选隔离通道；无安全目标标记NOT_RUN，不得借诊断改变正常设备任务状态。空诊断计划报告 UNKNOWN 或正式Proto 所允许的等效状态，不创建虚假 PASS 步骤。

### 8.8.3 Metrics 数据与运行约束

<p class="table-caption">表 8-6 指标及准确口径</p>

| 类别 | 必须可观测的指标 | 口径 |
| --- | --- | --- |
| 设备 | 在线状态、连接次数、断线次数、重连次数及恢复时长 | 设备维度，排除实际不启用监测的时段 |
| 任务 | START/STOP、RUNNING/STOPPED、实例启停与异常 | 区分期望与实际 |
| 采集 | 执行/成功/部分成功、点成功率、BAD 率、耗时 P95/P99 | 数量提供分子分母；部分成功单独统计 |
| 调度 | 计划时隙、跳过时隙、调度偏差 | 仅适用于固定周期 POLL |
| 发布 | 尝试、客户端提交、PubAck、失败、未确认、丢弃、时延 | NATS 与 JetStream 分开统计 |
| 资源 | CPU、RSS、线程、连接、缓冲与队列容量 | 未采集标记 unavailable，不填 0 |
| 窗口 | 在线、移动窗口、固定基础窗口与事件 | 内存有界；TTL 后丢弃，重启允许缺口 |

窗口聚合不平均百分比；无有效分母时返回无效值。基础固定窗口的发布内容包括`collector_id`、`boot_id`、窗口边界、schema版本、计数增量和分子分母。历史长期存储不属于 Collector；Metrics发布失败不得阻塞 PLC 采集。

### 8.8.4 诊断结果及指标可表达性

诊断沿网络/端口 → 协议握手/只读交互 → 测点质量及编码 → NATS通道/隔离发布顺序出具`DiagnosticStage`，每阶段有执行状态、耗时、错误码、证据、观测时刻和来源。无法进行主动测试时必须在`limitations[]` 明示未验证，不得将未执行阶段 PASS。若 `stages[]` 为空则`overall_status` 为 UNKNOWN；TCP 连通不代表协议成功，NATS客户端提交不代表 JetStream PubAck，更不代表 Sink 入库。

`GetMetricsResponse.Metric`结构只有数值、单位、窗口与采样时刻，不含有效性布尔位；无样本时不能报告伪0，使用缺项及受限说明，以"未返回该 Metric +可查询事件/状态"表达无样本，这是正式接口契约内可执行的确定规则；若上层明确需要逐项无效原因，再将 `valid/status` 作为**C-GAP-01 契约增强建议**提交统一契约所有方，不阻断本版编码。仅对有效分子/分母计算成功率，固定窗口保留可聚合原始计数而不是平均P99。进程重启计数从 boot epoch 重置；窗口TTL、过期丢弃和发布缓冲有界。`GetEvents`独立提供分页、时间和错误事件证据，不声称进程内存事件能够跨重启连续。

### 8.8.5 指标计数口径、窗口与可复算示例

计数器按 `boot_id + scope`隔离，进程重启后累计计数重新开始，不跨启动周期拼接。所有计数只在状态事实确定时增加一次；同一事件不得同时进入互斥结果计数。

发布计数以通道、进程实例和统计窗口区分；计数为非负整数，单位为次（批次尝试），统计时刻为窗口结束。各变量定义如下。

<p class="table-caption">表 8-7 发布及完整率符号</p>

| 符号 | 含义 | 类型 / 单位 |
|---|---|---|
| $N_{\mathrm{attempt}}$ | 发布尝试数 | 非负整数 / 次 |
| $N_{\mathrm{submitted}}$ | Realtime 客户端明确接受数 | 非负整数 / 次 |
| $N_{\mathrm{ack}}$ | Reliable 收到 PubAck 数 | 非负整数 / 次 |
| $N_{\mathrm{fail}}$ | 明确失败数 | 非负整数 / 次 |
| $N_{\mathrm{unknown}}$ | 结果未确认数 | 非负整数 / 次 |
| $N_{\mathrm{drop}}$ | 发布前过期或背压丢弃数 | 非负整数 / 批 |
| $N_{\mathrm{expected}}$ | 当前来源事件应有测点数 | 非负整数 / 点 |
| $N_{\mathrm{valid}}$ | 当前事件获得有效值的点数 | 非负整数 / 点 |
| $r_{\mathrm{ack}}$ | Reliable 发布确认率 | 标量 / 无量纲，0～1 或未定义 |
| $r_{\mathrm{complete}}$ | 样本完整率 | 标量 / 无量纲，0～1 或未定义 |

同一发布尝试的最终结果按确认、明确失败、未确认互斥统计；发布前丢弃不计入尝试数。Realtime 与 Reliable 分通道统计，不混算 submitted 和 ack。

对 reliable 通道，确认率定义为：

$$
r_{\mathrm{ack}} =
\begin{cases}
\dfrac{N_{\mathrm{ack}}}{N_{\mathrm{attempt}}}, & N_{\mathrm{attempt}} > 0 \\
\text{undefined}, & N_{\mathrm{attempt}} = 0
\end{cases}
$$

<p class="formula-caption">式（8-1）Reliable 发布确认率</p>

样本完整率以期望点数 $N_{\mathrm{expected}}$ 与取得有效值的点数 $N_{\mathrm{valid}}$ 计算：

$$
r_{\mathrm{complete}} =
\begin{cases}
\dfrac{N_{\mathrm{valid}}}{N_{\mathrm{expected}}}, & N_{\mathrm{expected}} > 0 \\
\text{undefined}, & N_{\mathrm{expected}} = 0
\end{cases}
$$

<p class="formula-caption">式（8-2）样本完整率</p>

示例：某 60 s reliable 窗口中尝试发布 1000 条，收到 970 个PubAck，明确失败 20 条，10 条超时后结果未知，则 $r_{\mathrm{ack}}=97\%$；10 条 UNKNOWN 不能同时计入明确失败或明确成功。某次轮询期望 500 点，其中 490 点有效、10 点 BAD/缺失，则$r_{\mathrm{complete}}=98\%$。固定窗口下游聚合必须累加分子/分母后重新计算，不得直接平均百分比。

`Metric.window_ms` 必须与实际统计窗口一致；当前默认窗口为60000、300000、3600000 ms。`sampled_at` 表示该 Metric快照形成时刻。无有效分母、窗口尚未形成或证据过期时不返回该Metric，并通过 `GetEvents`/状态接口提供原因；不得以 0 代替"无数据"。

Diagnose 的每个 `DiagnosticStage.observed_at` 是证据观测时刻，`source`标识证据来源。阶段证据在返回时的年龄不得超过该阶段 `timeout_ms`与对应运行时新鲜度约束中的较严格者；无法满足则该阶段为UNKNOWN/NOT_RUN，并在 `limitations[]` 说明。阶段错误至少区分`NETWORK`、`PORT`、`PROTOCOL`、`POINT`、`NORMALIZATION`、`NATS_CONNECTION`、`NATS_PUBLISH`、`AUTHORIZATION`、`TIMEOUT`；错误码使用项目统一编码映射。`overall_status=PASS`仅允许所有请求的关键阶段均实际执行并 PASS；存在 FAIL 则总体 FAIL；没有FAIL 但存在 UNKNOWN/NOT_RUN 则总体 UNKNOWN。

### 8.8.6 指标与诊断

实际采样点数/秒、采样周期 P50/P95/P99、批读取次数、质量分类、失败/超时、NATS Publish/PubAck、队列积压和任务异常均按设备、Task 和 Farm 标记。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。

**并行只读观测。** Web Server 以独立授权订阅既有实时 NATS 主题，按 SampleBatch v4 的设备、点表、时间与质量解码，保留源标识。禁止加入 Sink 消费队列、确认其 JetStream 消息或改变采集周期。Web 离线、慢消费和重连不改变采集意图。测试断开观察者并对比生产通路序号和丢弃计数。

# 9. 配置设计

## 9.1 Service 配置

Collector 只接收 `configuration_endpoint`、`service_id` 作为独立引导，由 CLI/Docker 环境或显式参数传入，不包含设备列表、Task YAML 根目录、NATS Broker URI 或持久化缓存目录。

<p class="table-caption">表 9-1 Service 配置：字段与验收约束</p>

| 引导参数 | 类型/单位 | 合法域/默认值 | 生效方式 |
|---|---|---|---|
| `configuration_endpoint` | string / DNS:TCP port | 非空合法 Endpoint；无隐式默认 | 冷启动；变更需重新启动 |
| `service_id` | string / — | Configuration 已存在的 Collector Service ID；无隐式默认 | 冷启动；改变服务身份需重新启动 |

```text
python -m collector --configuration-endpoint configuration:51060 --service-id collector-realtime
```

以上为正式启动契约；实施结果由独立验收确认。

## 9.2 业务配置

<p class="table-caption">表 9-2 Configuration 数据模型对应关系：发布确认和有界资源</p>

| 对象 | 权威表 | Collector 使用方式 |
|---|---|---|
| 服务实例和性能参数 | `serv_collector` | 按 `id` 获取运行参数、Broker 引用和 gRPC 监听参数 |
| 采集任务及启停状态 | `task_collector` | 按 `collector_id` 获取全部任务及 `enabled` |
| 设备地址及分组 | `inst_device` | 读取 `ip`、`port`、`farm_id`、`model_id`、`group` |
| 协议设备扩展 | `inst_dev_ext_ads`、`inst_dev_ext_modbus`、`inst_dev_ext_iec104` | 按协议与设备 ID 读取连接参数 |
| 设备型号与点表 | `dev_model`、`pt_table`、`pt_member`、`pt_point`、`pt_point_ext_*`、`pt_point_group` | 解析采集点身份和协议地址 |
| NATS 消息 Broker | `inst_broker` | `serv_collector.broker_id` 的目标地址；每 Collector 一个 Broker |
| 配置服务地址 | CLI/启动环境 | 仅供首次连接 Configuration，数据库内无需自举发现 |

一个 Collector 可执行多条 `task_collector`；持久有效许可由 Configuration DTO 和设备有效性共同确定，StartTask/StopTask 运行期意图不回写 Configuration；Task 只描述选择范围和周期，不承载 Service 配置。`task_collector_view` 只读。Reliable 独立 SQLite Outbox 只存储待发业务批次和 Ack 状态，不是配置权威；其容量由正式 `serv_collector.queue_capacity`、`max_batch_bytes` 和部署卷资源共同约束，路径由受管容器的存储卷决定，不新增业务配置来源。

<p class="table-caption">表 9-3 业务配置：字段与验收约束</p>

| 配置对象/字段 | 类型/单位 | 合法域与默认值 | 生效方式 |
|---|---|---|---|
| service.service_id / hostname / bind_host / port / enabled / farm_id | string / uint32 / bool | 非空身份及地址，端口1～65535；enabled 来自权威 DTO | 身份/监听变化需要重启；许可安全切换 |
| farm | RuntimeFarm | 与 service.farm_id 匹配，正式有效许可 | 启动或安全 Reload |
| broker.id / hostname / port / enabled | string / uint32 / bool | 有效 Broker 引用、端口1～65535 | 安全 Reload 或 RESTART_REQUIRED |
| service_parameters.delivery_mode | string | realtime 或 reliable，必填 | 不清除旧 Outbox；不能安全切换则需重启 |
| service_parameters.max_staleness_ms | integer / ms | realtime 正整数、reliable NULL；配置提供，基线500 ms | 安全 Reload |
| service_parameters.max_samples_per_batch / max_batch_bytes / queue_capacity | integer / 点、B、批 | 正整数，配置提供；前两项设计基线500、1048576 | 安全 Reload，可靠批次不可拆 |
| service_parameters.enqueue_timeout_s | float / s | 正有限值，配置提供 | 安全 Reload |
| service_parameters.shutdown_timeout_s / connect_timeout_s / read_timeout_s | float / s | 正有限值；设计基线30、10、5 s | 启动或安全 Reload |
| service_parameters.max_workers | integer / workers | 正整数；设计基线32 | 线程池不能安全替换时需重启 |
| service_parameters.watchdog_interval_s / health_timeout_s | float / s | 正有限值；设计基线5、1 s | 安全 Reload |
| service_parameters.metrics_enabled | bool | SQLite 默认1 | 安全 Reload |
| service_parameters.metrics_windows_s | JSON array / s | 非空正有限秒数组；基线60、300、3600 | 安全 Reload |
| service_parameters.metrics_publish_interval_s / metrics_max_staleness_s | float / s | 正有限值；基线60、300 | 安全 Reload |
| service_parameters.metrics_event_capacity / metrics_pending_capacity | integer / 条 | 正整数；基线1000、120 | 安全 Reload |
| tasks[].id / collector_id / device_group / point_group | string | 非空、唯一 Task ID、同 Service/Farm 与合法组引用 | 安全 Reload |
| tasks[].interval_ms | uint32 / ms | 正整数，配置提供 | 安全 Reload |
| tasks[].enabled / effective_enabled | bool | enabled 的数据库默认0；effective_enabled 为 Configuration 派生许可，不是独立配置 | 安全 Reload；禁止运行意图覆盖无效许可 |
| devices[].device_id / farm_id / group / model_id / protocol / device_type / point_table_name | string | 与有效配置闭包、点表与协议一致 | 安全 Reload |
| devices[].ip / port / enabled | string / uint32 / bool | 合法 IP、端口1～65535；enabled 由 DTO 提供 | 安全排空或 RESTART_REQUIRED |
| devices[].protocol_parameters | repeated ScalarField | 按冻结 Configuration 和 Core 协议参数契约校验 | 安全排空或 RESTART_REQUIRED |
| point_tables[] | RuntimePointTable | 表名、协议及 RuntimePoint 集合；点身份、地址、类型、单位与转换参数完整 | 切换采集计划，不混合新旧点表 |

上述字段名均以最新正式 Configuration 设计的 DTO、ResourceRecord 与数据库字段为准；表中的设计基线是既有测试工况值，不是替代数据库必填值的客户端隐式默认。

## 9.3 配置模型与完整性

### 9.3.1 启停与 Reload 契约

- 启动必须从 Configuration 获取所有必需配置并校验引用和冲突，任一关键缺失拒绝 READY；不回退到磁盘历史配置。
- 当前活动配置仅在内存保存。运行中 Configuration 断联，保留已生效配置继续采集，不接收新的任务配置变更。
- CLI 的任务启停经 Collector 专用 StartTask/StopTask RPC 发起；服务端按照正式任务控制契约完成运行期任务意图更新；配置库中的 enabled 只能由授权 Configuration 管理操作改变，不由 Collector 调用 Configuration 管理 CRUD。授权 CLI 可按冻结 Configuration 管理契约维护或 Restore；Collector 仅通过显式 Reload 或重启生效。
- Reload 先验证整份目标配置闭包；如网络读取或校验失败，保留旧内存状态。需重启的静态运行参数标记 `RESTART_REQUIRED`，不强制热更新。
- 设备级停采、重连、Reload 与旧在途协议 I/O 使用相同的互斥和安全所有权规则。每个采样事件固定其创建时的配置解释身份，禁止混合不同 PointTable。
- 不进行 NATS 修订广播、自动订阅、周期修订对账；NATS 仅用于采样数据及现有 Metrics 发布。

### 9.3.2 禁止保留的旧机制

不再创建或访问 `state_directory`、`.owner.lock`、`CURRENT`、`generations/`、`candidates/`、`receipts/`、`task_intents.sqlite3` 及旧 Deployment 版本文件来决定运行配置；不提供本地 Push/Apply 业务配置提交，不按本地模板目录或文件版本扫描选择设备配置。Common 与 Configuration 接口均只按冻结契约使用，不建立废弃独立服务或配置写入兼容层。

### 9.3.3 启动、配置、任务操作和故障验收

<p class="table-caption">表 9-4 启动、配置、任务操作和故障验收：发布确认和有界资源</p>

| 场景 | 预期结果 |
|---|---|
| Configuration 在线、引用完整 | 启动成功，按 Task `enabled` 建立采集计划 |
| Configuration 启动前不可达 | WaitingConfig、有界退避重试，不 READY、不读取本地快照 |
| Configuration 运行期间断联 | 保持已有采集，无自动配置切换 |
| CLI 提交任务失败 | Collector 不执行变更 |
| CLI 提交成功、设备执行失败 | 运行期意图已受理，返回未收敛，运行状态真实 |
| Reload 配置校验失败 | 保留旧内存有效配置 |
| 服务静态参数变更 | 返回 `RESTART_REQUIRED`，由 CLI 决定重启 |
| 设备断线 | Watchdog 仅恢复仍启用的 Task，旧 I/O 安全收敛后才重连 |
| Collector 重启 | 重新连接 Configuration，忽略任何本地历史状态 |

### 9.3.4 运行配置与热更新

运行配置仅通过 `Configuration.GetServiceRuntimeConfig(service_type, service_id)` 获取同一只读事务的类型化 DTO 与全局 `config_hash`，不直接访问 SQLite 源表或 View。全局 Hash 定义以最新正式 Configuration Service 设计为准。变更采样周期、设备/测点分组时先完整验证新计划，再在统一安全提交屏障上避免双重采集；设备连接变更须证明 Core Session 安全排空。不能一致切换时保持旧活动 DTO/Hash，不能安全热更新则返回 RESTART_REQUIRED，并报告未收敛原生 I/O。

在任何 Reload 响应中，`config_hash` 都指最后成功生效的一份内存配置；CLI 不因 Configuration 数据更新自动向模块推送配置，也不触发 Docker 重启。Configuration 恢复 SQLite 文件后本模块继续用旧生效配置，直到显式 Reload 或独立重新启动。

# 10. 测试与验收

按《软件设计模板_v1_19.md》第 2.8～2.11 节 的硬性格式，仅以第 2 章完整 UC 为验收单位。一项 UC 可覆盖多条 UR、多类协议/模式和全部异常工况，不再单独建立逐 SC 的 TC、测试文件或单元测试设计清单。具体 Fixture/nodeid 交给独立测试实现，测试结果由独立验收记录。

## 10.1 测试范围与环境

**模块独立验收（本章 TC 的默认且强制归属）**：真实 Collector、Core Driver 和采样发布逻辑；Configuration DTO/Hash 可由符合契约的服务替身驱动；工业 ADS/Modbus/IEC104 对端使用独立真实协议 Server 或协议仿真设备；NATS/JetStream 的实际发布、PubAck、可靠重放与确认须使用真实 Broker 验证。Sink/Storage 等下游业务模块以契约消费者代替。

**系统测试责任边界**：Collector→Sink→Storage 的全链路数据对账、真实各业务模块共同 Reload 和多模块拓扑部署，仅归跨模块/E2E；单模块 TC 不因 Sink 尚未部署而阻断。

**证据与门禁**：本模块 TC 覆盖第 1/2 章所列正常、边界、异常及恢复工况，按 `tests/collector/` 的 unit/module 范围执行；形成 TC→pytest nodeid、Fixture/Mock 契约、真实依赖及观测证据映射。原 TC 中出现真实上下游**业务 Service** 联调步骤或端到端读回的，按本节责任划入 `tests/cross_module/` 或 `tests/e2e/`，不作为模块 PASS 的必要前置；本模块生产逻辑、真实协议 Adapter 必测证据和资源安全判据不可裁剪。Module PASS 可进入下一模块开发，跨模块/E2E 按系统门禁单独裁决；NOT_RUN/SKIPPED/XFAIL 均不得冒充 PASS。

## 10.2 用例测试与验收

本节以第 2.2 节四个完整 COL-UC 为验收单位，COL-SC-001～008 为可执行细化工况；各 TC 均覆盖正常、边界、异常与恢复。

### 10.2.1 TC-01 真实设备连接、采集并发布数据

<p class="table-caption">表 10-1 COL-UC-01 完整用例测试与验收</p>

| 字段 | 设计与验收要求 |
|---|---|
| 用例及关联需求 | **COL-UC-01：真实设备连接、采集并发布数据**；UR-01、UR-02、UR-03、UR-04；COL-SC-001/002/003 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Collector 进程、Core 工业 Client、独立 ADS/Modbus/IEC104 协议 Server、NATS/JetStream 和源设备真值；按协议能力分支执行 
| 前置条件 | 实际 Service/Task/设备/点表闭包合法，独立采集源可用，记录当前全局 `config_hash`、权限和连接身份 |
| 工况与输入 | 正常、边界、异常及恢复分别执行表 10-2；必须覆盖本 UC 关联 UR 的全部原始异常 |
| 执行步骤 | 1）以真实 Configuration DTO 冷启动；2）分别连接独立 ADS/Modbus/IEC104 对端并校验 Core 的实际 READ/通知/监听能力；3）逐点对照源真值、质量、统一采样时间和 SampleBatch，核对 NATS Core 与 JetStream PubAck；4）注入迟到、坏质量、断连、超时、背压及发布结果 UNKNOWN；5）Reliable 在 Outbox 成功提交、PubAck 前强杀进程，重启验证同 batch_id 和样本身份原样重发；6）解除故障后确认旧代次不污染新批次。 |
| 执行与观测 | 由真实协议与独立 gRPC 客户端调用，追踪任务意图、协议 I/O、SampleBatch、NATS Ack、状态/指标和资源关闭证据 |
| 验收判据 | 真实协议读回与完整样本发布一致；质量/时间/设备身份保真，未确认的发布不冒充下游入库；停止/断开时旧原生操作不再产生错误采样；完整拒绝/UNKNOWN、禁止副作用、恢复条件必须可判定，不能只核正常成功 |
| 证据与结果 | 请求/响应、协议帧、消息 ID/质量/时标、配置 Hash、版本和测试 SHA、pytest nodeid、故障窗口及资源收敛；由独立执行记录 |

<p class="table-caption">表 10-2 COL-UC-01 保留的SC 细化工况（非新增 UC）</p>

| 关联场景 | 工况与输入 | 执行与观测 | 验收判据 |
|---|---|---|---|
| 场景 1：COL-SC-001 连接设备并保持会话可用 | 正常、边界：ADS/Modbus TCP/IEC104、非法端点、并发建连、断线与 Watchdog 恢复；异常：COL-UR01-E01、COL-UR01-E02、COL-UR02-E01、COL-UR02-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 分别用 ADS、Modbus TCP、IEC104 的独立协议端点发起连接并切断端点；观察 Core Driver 的原生连接确认、Session 状态、设备连接锁和 Watchdog 的恢复条件。旧操作未结束时不得打开冲突会话。 | 通过 Core Driver 真实握手与资源关闭；不重复建连、不与未收敛原生 I/O 竞争；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |
| 场景 3：COL-SC-003 动态采样、质量转换及 NATS 发布 | 正常、边界：POLL/SUBSCRIBE/LISTEN、ReadPoints/IEC104 总召、过期/乱序/坏质量、Realtime/JetStream、ACK 丢失及背压；异常：COL-UR03-E01、COL-UR03-E02、COL-UR04-E01、COL-UR04-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 从独立协议源生成带点 ID、质量和时间戳的样本，依次执行 POLL/SUBSCRIBE/LISTEN、ReadPoints 和 IEC104 总召；分别读取 NATS Core Realtime 与 JetStream Reliable，故障时注入丢包、延迟、拒绝和 PubAck 不确定性，逐点对账。 | 与协议源值、质量、时标、SampleBatch、NATS PubAck 对账；无效不伪 GOOD，PubAck 不等于 TDengine 已持久化；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |

### 10.2.2 TC-02 采集任务与配置安全管理

<p class="table-caption">表 10-3 COL-UC-02 完整用例测试与验收</p>

| 字段 | 设计与验收要求 |
|---|---|
| 用例及关联需求 | **COL-UC-02：采集任务与配置安全管理**；UR-02、UR-05、UR-06；COL-SC-002/004/007 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Collector、Configuration 的同事务 DTO/全局 Hash、正式 gRPC/CLI 客户端和至少一个受控工业对端 
| 前置条件 | 实际 Service/Task/设备/点表闭包合法，独立采集源可用，记录当前全局 `config_hash`、权限和连接身份 |
| 工况与输入 | 正常、边界、异常及恢复分别执行表 10-4；必须覆盖本 UC 关联 UR 的全部原始异常 |
| 执行步骤 | 1）对已配置 Task 调用 StartTask/StopTask，注入重复操作、禁用 enabled、运行期 CAS 冲突；2）验证源表未变、内存意图与实际采集状态可区分；3）逐项执行 UC-02-S02～S05：相同 Hash、其他 Service 单独变更、本模块有效变更、非法 DTO、依赖断联、静态字段变化、资源准备失败及并发 Reload；核验四态与活动 Hash；4）在途原生 I/O 与 Reload 并发，确认收敛/隔离；5）重启后重新根据 Configuration enabled 初始化，不恢复运行期覆盖。 |
| 执行与观测 | 由真实协议与独立 gRPC 客户端调用，追踪任务意图、协议 I/O、SampleBatch、NATS Ack、状态/指标和资源关闭证据 |
| 验收判据 | 任务意图与实际会话区分；同 Hash 返回 UNCHANGED；其他 Service 单独变化返回 APPLIED，仅改变 Hash/加载时间，设备句柄、Task 意图及 Publisher 不重建；非法候选、资源失败及需重启均保留旧 Hash；任务 STOP 不因 Watchdog 恢复，Common 九项与专属十一项按实际权限和流模式验收；完整拒绝/UNKNOWN、禁止副作用、恢复条件必须可判定，不能只核正常成功 |
| 证据与结果 | 请求/响应、协议帧、消息 ID/质量/时标、配置 Hash、版本和测试 SHA、pytest nodeid、故障窗口及资源收敛；由独立执行记录 |

<p class="table-caption">表 10-4 COL-UC-02 保留的SC 细化工况（非新增 UC）</p>

| 关联场景 | 工况与输入 | 执行与观测 | 验收判据 |
|---|---|---|---|
| 场景 2：COL-SC-002 启动停止采集并维持任务意图 | 正常、边界：START/STOP、重复操作、断连、Reload/Watchdog 竞争、停机未收敛 I/O；异常：COL-UR02-E01、COL-UR02-E02、COL-UR03-E01、COL-UR03-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 通过正式 Task RPC 提交 START、STOP 与重复/并发请求；在采集中触发 Reload 和 Watchdog，比较 Configuration 持久 enabled 和运行期意图、内存 Task 状态与实际协议采样/回调的停止时刻。 | Configuration 持久 enabled 和运行期意图与内存实际状态分离；STOP 不复活，失败不伪安全退出；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |
| 场景 4：COL-SC-004 获取配置并安全 Reload | 正常、边界：全局 Hash 相同/不同、非法跨 Farm/点表、局部设备资源失败、需要重启；异常：COL-UR01-E01、COL-UR01-E02、COL-UR02-E01、COL-UR02-E02、COL-UR06-E01、COL-UR06-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 通过授权 Configuration 管理入口修改源表并核验正式 View 的全局 Hash；对同 Hash、合法/非法关联、单设备资源更新失败、STOP/Reload 竞争依次调用 ReloadConfig，核验 GetConfig/GetServiceStatus、设备会话与旧任务的活动配置一致性。 | 同事务 DTO/Hash 原子生效；失败旧配置和有效 Session 保持；不重建无关设备资源；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |
| 场景 7：COL-SC-007 使用正式 gRPC 管理和查询 | 正常、边界：Common 九项、CollectorService 十一项、主动读取/总召、Watch 与权限、可选字段、超时取消；异常：COL-UR05-E01、COL-UR05-E02、COL-UR06-E01、COL-UR06-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 通过真实 Descriptor 校验 Common 九项及 CollectorService 十一项的注册、字段和流模式；实际调用读点、任务管理、总召及 Watch(service.status)，注入非法参数、无权限、非法 Topic/Filter、慢订阅与取消；验证无隐式控制/采样副作用。 | Descriptor、真实 RPC 和协议输出一致；只读 Watch 不触发新采集或伪造已实现能力；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |

### 10.2.3 TC-03 诊断数据通路及运行指标

<p class="table-caption">表 10-5 COL-UC-03 完整用例测试与验收</p>

| 字段 | 设计与验收要求 |
|---|---|
| 用例及关联需求 | **COL-UC-03：诊断数据通路及运行指标**；UR-05；COL-SC-005/006/007 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Collector、独立诊断请求方、受控协议 Server、NATS/JetStream 和可独立核查的时标/计数器真值 
| 前置条件 | 实际 Service/Task/设备/点表闭包合法，独立采集源可用，记录当前全局 `config_hash`、权限和连接身份 |
| 工况与输入 | 正常、边界、异常及恢复分别执行表 10-6；必须覆盖本 UC 关联 UR 的全部原始异常 |
| 执行步骤 | 1）通过真实设备和 NATS 对端分别制造网络、协议、采样和发布故障；2）调用 Diagnose 对照分阶段真实证据及 UNKNOWN；3）注入已知计数/质量/时间窗口，核算 GetMetrics 和 GetEvents；4）订阅 Common.Watch 验证首帧、Topic/Filter、Gap、背压与取消；5）恢复后重测并证明零设备写控制。 |
| 执行与观测 | 由真实协议与独立 gRPC 客户端调用，追踪任务意图、协议 I/O、SampleBatch、NATS Ack、状态/指标和资源关闭证据 |
| 验收判据 | 诊断安全只读、分段证据有来源；Metrics 分子分母/时间窗口和缺失值可信；Watch 强类型服务状态、首帧、Gap 与取消均按 Common v1_9，订阅不产生采样或写入副作用；完整拒绝/UNKNOWN、禁止副作用、恢复条件必须可判定，不能只核正常成功 |
| 证据与结果 | 请求/响应、协议帧、消息 ID/质量/时标、配置 Hash、版本和测试 SHA、pytest nodeid、故障窗口及资源收敛；由独立执行记录 |

<p class="table-caption">表 10-6 COL-UC-03 保留的SC 细化工况（非新增 UC）</p>

| 关联场景 | 工况与输入 | 执行与观测 | 验收判据 |
|---|---|---|---|
| 场景 5：COL-SC-005 分段诊断设备到 NATS 的链路 | 正常、边界：网络/协议/读取/发布、空计划、超时、授权拒绝、部分链路故障；异常：COL-UR05-DIAG-E01、COL-UR05-DIAG-E02、COL-UR05-E01、COL-UR05-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 在真实设备到 NATS 通路分段注入协议不可达、读点超时、NATS 不可用与访问拒绝；调用 Diagnose，逐阶段比对网络事实、采集状态、发布事件/队列与 limitations；核验诊断前后现场操作计数。 | 每步证据和局限真实，主动诊断只读；没有证据不能判已入库/已成功；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |
| 场景 6：COL-SC-006 查询采集指标与事件 | 正常、边界：正常/空窗口、数据质量分布、发布延迟、重启与故障；异常：COL-UR05-MET-E01、COL-UR05-MET-E02、COL-UR05-E01、COL-UR05-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 在固定时间窗生成已知样本数、质量分布、丢包与发布确认事件；经 GetMetrics/GetEvents 查询正常/空窗口和重启后窗口，核对计数器分子分母、单位、时标、采样数与告警证据。 | 数量、分母、时标和单位可独立复算；不以无样本伪造零；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |
| 场景 7：COL-SC-007 使用正式 gRPC 管理和查询 | 正常、边界：Common 九项、CollectorService 十一项、主动读取/总召、Watch 与权限、可选字段、超时取消；异常：COL-UR05-E01、COL-UR05-E02、COL-UR06-E01、COL-UR06-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 通过真实 Descriptor 校验 Common 九项及 CollectorService 十一项的注册、字段和流模式；实际调用读点、任务管理、总召及 Watch(service.status)，注入非法参数、无权限、非法 Topic/Filter、慢订阅与取消；验证无隐式控制/采样副作用。 | Descriptor、真实 RPC 和协议输出一致；只读 Watch 不触发新采集或伪造已实现能力；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |

### 10.2.4 TC-04 故障隔离与服务生命周期恢复

<p class="table-caption">表 10-7 COL-UC-04 完整用例测试与验收</p>

| 字段 | 设计与验收要求 |
|---|---|
| 用例及关联需求 | **COL-UC-04：故障隔离与服务生命周期恢复**；UR-01、UR-02、UR-04、UR-07；COL-SC-001/002/008 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：Collector 真实进程、故障注入的工业对端、Configuration 与 NATS，独立观察重启前后的设备、Task、Session、消息状态 
| 前置条件 | 实际 Service/Task/设备/点表闭包合法，独立采集源可用，记录当前全局 `config_hash`、权限和连接身份 |
| 工况与输入 | 正常、边界、异常及恢复分别执行表 10-8；必须覆盖本 UC 关联 UR 的全部原始异常 |
| 执行步骤 | 1）Configuration 可达/不可达分别冷启动，通过日志和部署状态验证等待；恢复配置后验证 READY，并在等待期间发送 SIGTERM 验证不启动业务；2）采样和可靠发布在途触发 SIGTERM，观察任务、NATS drain、Core Session/Executor 和原生 I/O 关闭；3）注入 Watchdog 竞态、NATS 失联与清理超时，验证 UNKNOWN/ISOLATED 证据；4）STOP 后断连恢复验证不复活；5）重启后重取 Configuration DTO 与全局 Hash，确认旧采样不混合，已提交 Reliable Outbox 记录不丢、不改 ID、只在 PubAck 后删除。 |
| 执行与观测 | 由真实协议与独立 gRPC 客户端调用，追踪任务意图、协议 I/O、SampleBatch、NATS Ack、状态/指标和资源关闭证据 |
| 验收判据 | 没有有效配置不 READY；异常退出后旧 I/O 收敛或显式隔离，STOP 不能复活；旧不确定发布不虚报成功，配置及设备恢复不产生越权采集或重复资源；完整拒绝/UNKNOWN、禁止副作用、恢复条件必须可判定，不能只核正常成功 |
| 证据与结果 | 请求/响应、协议帧、消息 ID/质量/时标、配置 Hash、版本和测试 SHA、pytest nodeid、故障窗口及资源收敛；由独立执行记录 |

<p class="table-caption">表 10-8 COL-UC-04 保留的SC 细化工况（非新增 UC）</p>

| 关联场景 | 工况与输入 | 执行与观测 | 验收判据 |
|---|---|---|---|
| 场景 1：COL-SC-001 连接设备并保持会话可用 | 正常、边界：ADS/Modbus TCP/IEC104、非法端点、并发建连、断线与 Watchdog 恢复；异常：COL-UR01-E01、COL-UR01-E02、COL-UR02-E01、COL-UR02-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 分别用 ADS、Modbus TCP、IEC104 的独立协议端点发起连接并切断端点；观察 Core Driver 的原生连接确认、Session 状态、设备连接锁和 Watchdog 的恢复条件。旧操作未结束时不得打开冲突会话。 | 通过 Core Driver 真实握手与资源关闭；不重复建连、不与未收敛原生 I/O 竞争；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |
| 场景 2：COL-SC-002 启动停止采集并维持任务意图 | 正常、边界：START/STOP、重复操作、断连、Reload/Watchdog 竞争、停机未收敛 I/O；异常：COL-UR02-E01、COL-UR02-E02、COL-UR03-E01、COL-UR03-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 通过正式 Task RPC 提交 START、STOP 与重复/并发请求；在采集中触发 Reload 和 Watchdog，比较 Configuration 持久 enabled 和运行期意图、内存 Task 状态与实际协议采样/回调的停止时刻。 | Configuration 持久 enabled 和运行期意图与内存实际状态分离；STOP 不复活，失败不伪安全退出；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |
| 场景 8：COL-SC-008 启动关闭重启与依赖故障恢复 | 正常、边界：无配置冷启动、SIGTERM、NATS 故障、重启与在途批次/Session；异常：COL-UR01-E01、COL-UR01-E02、COL-UR02-E01、COL-UR02-E02、COL-UR03-E01、COL-UR03-E02、COL-UR04-E01、COL-UR04-E02、COL-UR07-E01、COL-UR07-E02，采用第1/2章的原始触发条件；恢复：排除故障后从正式入口重试完整业务流程 | 从真实 Configuration 冷启动独立 Collector，故障时停止依赖/强杀进程，并在在途原生读取和 JetStream 发布期间触发 SIGTERM；重启后核对活动 Hash、期望状态、未确认可靠发布责任、Driver 资源和新样本时标。 | 未取得合法权威配置不 READY；不恢复本地过时快照；旧可靠发布责任及原生 I/O 有可核对收尾；全部关联 UR 异常必须有确定拒绝、无非法副作用和适当恢复证据，不得以正常路径通过替代异常覆盖 |

**评价所需采样证据验收。** 用独立源时标对照同一批中不同采样周期的点。检查缺源时间、重复投递和质量变差时 sample_id、配置摘要及采集时标可追查。断开 EE 不改变采集频率或现场访问次数。

## 10.3 非功能验收与能力探索

固定观察工况包含 30 台和 100 台设备、每台 500 点、10 Hz；分别测量源端输入、协议成功读取、SampleBatch 实际发布、JetStream 确认及缺测/质量分布，记录 P50/P95/P99、采样周期误差、NATS/JetStream 排队与积压、CPU/RSS/线程、恢复时间。上述负载不等于已声明通过的吞吐 SLA；**已有明确且经批准的定量要求必须优先达成**，明确硬件、采样/观察时长、负载、P50/P95/P99、内存峰值和重复次数；无可信阈值时按《软件设计模板_v1_19.md》第 2.9 节，在冻结模板规定的限轮、限时条件内选定功能正确且安全的最佳方案，以同一环境重复可达的稳定能力上限作为本轮测量验收基线，不虚构性能达标。安全、数据完整性、控制不可逆操作及协议强制边界不可因此放宽。

<p class="table-caption">表 10-9 非功能需求与基线记录</p>

| 来源与用例 | 固定工况和测量口径 | 验收及证据 |
|---|---|---|
| UC-01、UC-02、UC-03、UC-04 | 30/100 台×500 点×10 Hz，P50/P95/P99、采样漏率/质量、NATS/JetStream 排队与积压、CPU/RSS/线程、恢复时间。 | 有硬阈值按阈值判断；无阈值按受限探索最终可复现稳定上限。记录探索预算、重复测量、硬件、源 SHA、数据波动和瓶颈；由独立执行记录 |

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-10 分类需求—场景—TC 验收映射</p>

| 分类需求 | UR 来源 | COL-UC / COL-SC | TC | 判据 |
|---|---|---|---|---|
| FR-01、PR-03、RR-01、SR-02、CR-01 | UR-01 | UC-01/04；SC-001/008 | TC-01、TC-04 | 原生 Session 无重入、故障隔离与安全退出 |
| FR-02、PR-01、RR-02、SR-01 | UR-02 | UC-01/02/04；SC-002/004/008 | TC-01、TC-02、TC-04 | 启用许可、运行期意图、Reload 原子切换 |
| FR-03、PR-01、RR-01、SR-02 | UR-03 | UC-01；SC-003 | TC-01 | 逐点质量与时间、完整批次 |
| FR-04、PR-02、RR-03、CR-02 | UR-04 | UC-01/04；SC-003/008 | TC-01、TC-04 | NATS/JetStream 真实 ACK/UNKNOWN |
| FR-05、SR-01～03、CR-01～02 | UR-05 | UC-02/03；SC-005/006/007 | TC-02、TC-03 | 九项 Common 与专有 RPC、权限及真实指标 |
| FR-06、RR-02、SR-03 | UR-06 | UC-02；SC-004 | TC-02 | 同事务 DTO、全局 Hash、四态与旧快照 |
| FR-07、PR-03、RR-01/04、CR-01 | UR-07 | UC-04；SC-008 | TC-04 | 停止、重连、隔离与恢复证据 |

<p class="table-caption">表 10-11 异常和恢复工况归属</p>

| 原始异常 | 关联 SC | TC | 失败/恢复 |
|---|---|---|---|
| COL-UR01-E01/E02 | COL-SC-001-E01/E02 | TC-01、04 | 拒绝冲突会话，清理后重新建连 |
| COL-UR02-E01/E02 | COL-SC-002-E01/E02 | TC-02、04 | 非法许可/并发或停止未收敛可观察，合法状态恢复 |
| COL-UR03-E01/E02 | COL-SC-003-E01/E02 | TC-01 | 质量和缺测保真，恢复实际采样 |
| COL-UR04-E01/E02 | COL-SC-003-E01/E02 | TC-01、04 | 发布 UNKNOWN/背压不伪造，恢复后重新确认 |
| COL-UR05-E01/E02、COL-UR05-DIAG-E01/E02、COL-UR05-MET-E01/E02 | COL-SC-007-E01/E02、COL-SC-005-E01/E02、COL-SC-006-E01/E02 | TC-02、03 | 鉴权、诊断、指标错误逐项拒绝与恢复 |
| COL-UR06-E01/E02 | COL-SC-004-E01/E02 | TC-02 | Reload 失败旧 Hash 保留，安全恢复后生效 |
| COL-UR07-E01/E02 | COL-SC-008-E01/E02 | TC-04 | 停机隔离证据、重启只加载有效 DTO |

<p class="table-caption">表 10-12 Collector 归并需求、场景及原始异常验收</p>

| 正式 UC | 关联 UR | SC 及原始异常验证来源 | 主验收表 |
|---|---|---|---|
| COL-UC-01 | UR-01、UR-02、UR-03、UR-04 | COL-SC-001/002/003；原始 UR 的 E01/E02 和第 2 章 SC 异常恢复逐项验证 | 表 10-1 |
| COL-UC-02 | UR-02、UR-05、UR-06 | COL-SC-002/004/007；原始 UR 的 E01/E02 和第 2 章 SC 异常恢复逐项验证 | 表 10-3 |
| COL-UC-03 | UR-05 | COL-SC-005/006/007；原始 UR 的 E01/E02 和第 2 章 SC 异常恢复逐项验证 | 表 10-5 |
| COL-UC-04 | UR-01、UR-02、UR-04、UR-07 | COL-SC-001/002/008；原始 UR 的 E01/E02 和第 2 章 SC 异常恢复逐项验证 | 表 10-7 |

UR-01～UR-07 全部对应 COL-UC-01～04；COL-SC-001～008 的工况包含在第 10.2 节，且不额外计入 UC 数量。

## 10.5 验收结果与证据要求

逐 UC 分别记录测试设计、测试实现、收集、执行和结果；以实际生产/测试 SHA、配置 Hash、协议/服务真实版本、故障注入输入/时标、业务输出及独立证据核查。采用 PASS、FAIL、BLOCKED、NOT_RUN 和有依据的 NOT_APPLICABLE。未知控制结果不可当执行成功，NATS/JetStream ACK 不冒充最终业务反馈。强制安全和数据约束失败不得 PASS；缺乏真实对端时互操作部分应 BLOCKED/NOT_RUN。

**独立裁决边界**：`MODULE_DESIGN_COMPLIANCE`、`MODULE_STATIC_CHECK`、`MODULE_TEST` 和适用的本模块真实 Adapter/资源安全证据共同决定 `MODULE_ACCEPTANCE`；本模块缺陷不能用跨模块 PASS 抵消。其他业务模块或全链路环境缺失只影响相应 `CROSS_MODULE_ACCEPTANCE`/`FULL_CHAIN_E2E`，不得作为单模块不通过的唯一理由；系统生产准入另需真实跨模块及完整 E2E 通过。测试实现须提供本模块 TC→pytest nodeid、marker、Fixture 契约、真实对端及执行状态的可核查映射。

## 附录 AR112 控制链路追溯与安全边界

每读取批次保留计划、唤醒、T02～T05、迟到和跳槽，关联 batch_id。T01 仅使用可信设备时标。分包共享实际读边界。可靠接纳与实时交付独立，不改变单一未决上限、采样周期与持久化要求。

## 附录 AR122 持久化、控制追溯与恢复约束

轮询记录 T02 至 T04。订阅和监听记录回调进入时刻与批次转换完成时刻，主动发起读取不适用，不把回调时刻冒充设备源时刻或报文到达时刻。实时发布成功时可合并同批 T05。可靠采集的接纳、持久化、确认及单个未结算事件限制保持不变。

## 附录 AR142 双场测试与恢复核验

按设备保留相邻样本和固定槽两种证据。以实际 BEGIN 对齐，另计碰槽、重复、跳过及协议读取时长。并列输出单调钟跨度对应的调度次数，不能代替 UTC 原窗的理论槽数或据此降低验收要求。
