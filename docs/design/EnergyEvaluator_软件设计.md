<h1 class="title">EnergyEvaluator 软件设计</h1>

<p class="subtitle">20270102</p>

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

## 目录

- 1. 软件需求
  - 1.1 原始需求
    - 1.1.1 UR-01 发布评价依据与任务
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 识别自然阶跃与试验响应
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 连续跟踪与考核
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 历史重算与性能比较
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 UR-05 查询评价与按范围删除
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
- 2. 用例视图
  - 2.1 系统上下文图
  - 2.2 业务场景与完整用例
    - 2.2.1 UC-01 发布评价依据与任务
    - 2.2.2 UC-02 识别自然阶跃与试验响应
    - 2.2.3 UC-03 连续跟踪与考核
    - 2.2.4 UC-04 历史重算与性能比较
    - 2.2.5 UC-05 查询评价与按范围删除
  - 2.4 用例覆盖检查
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
  - 3.2 领域数据模型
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
  - 4.5 资源管理与故障恢复
  - 4.6 在线扫描与退避
- 5. 开发视图
  - 5.1 工程目录结构
  - 5.2 分层职责及对应测试
  - 5.3 静态依赖方向与端口实现
  - 5.4 运行时组件与源码责任映射
    - 5.4.1 技术选型与依赖边界
- 6. 物理视图（部署视图）
  - 6.1 部署拓扑及网络依赖
  - 6.2 配置、资源和故障域
- 7. 对外接口与通信契约
  - 7.1 接口分类与责任
  - 7.2 专用接口契约
  - 7.3 公共接口实现和错误映射
  - 7.4 事件与时序关联
  - 7.5 评价运行记录
  - 7.6 覆盖区间和事件观察终点
- 8. 专题技术设计
  - 8.1 时间、数据等级与来源
  - 8.2 阶跃、工况与响应指标
    - 8.2.1 阶跃入选与观察窗
    - 8.2.2 事件状态和指标判定
  - 8.3 连续区间与电量
    - 8.3.1 连续运行与账期分摊
  - 8.4 规则执行与考核边界
    - 8.4.1 条件求值与结果合并
  - 8.5 可重复分析与试验关联
  - 8.6 运行状态与故障恢复
  - 8.7 观察窗口与迟到数据
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01 发布评价依据与任务
    - 10.2.2 TC-02 识别自然阶跃与试验响应
    - 10.2.3 TC-03 连续跟踪与考核
    - 10.2.4 TC-04 历史重算与性能比较
    - 10.2.5 TC-05 查询评价与按范围删除
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求
  - 10.6 事件延迟与缺口
  - 10.7 窗口完整性
  - 10.8 迟到历史与事件核账

# 1. 软件需求

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

在线及重算按原始分发任务绑定业务映射和时标。缺帧、未采集、异常、过期分别处置。验证断流恢复、窗口前置样本间隔、试算、持久重算、删除和恢复，禁止填造有效样本。

绑定分发来源时核对点集、设备和单位。缺少必需输入、时标断流或窗口两端不足须说明原因。保留 TRUNCATED 证据，不以空窗口或补值计为通过。校验重算、删除、恢复及事件边界。

## 1.1 原始需求

### 1.1.1 UR-01 发布评价依据与任务

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-1 发布评价依据与任务的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 配置管理员 |
| Trigger | Lifecycle / API |
| Input | 依据、条款、规则、对象、有效期、点表及任务 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 任务调度器 |
| Output | 各任务生效范围与依据版本 |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["配置管理员"]) --> B{"验证绑定与规则类型通过？"}
    B -->|是| C["切换不可变规则快照"]
    C --> D[/"各任务生效范围与依据版本"/]
    B -->|否| E["拒绝整份候选，继续使用旧配置"]
```

<p class="figure-caption">图 1-1 发布评价依据与任务</p>

#### 1.1.1.3 业务规则

**BR-01**　同一任务同一对象在任一时刻只能选中一个规则版本。并行合同各自判定。

#### 1.1.1.4 关键约束

验收场景为同一规则两个首尾相接的左闭右开区间。要求旧任务摘要不变，新区间首个事件只带新版本。资源与权限约束见 PR-01、SR-01。

#### 1.1.1.5 可配置参数

<p class="table-caption">表 1-2 发布评价依据与任务的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `effective_from_ms` | 依据版本 | UTC 毫秒，早于截止 | 必填 | 按事件时间 |

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-3 发布评价依据与任务的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-01-E01 | 业务约束 | 绑定单位不相容或生效区间重叠 | 拒绝整份候选，继续使用旧配置 | 纠正绑定或区间后重新加载 | UC-01-S02/S03 |

### 1.1.2 UR-02 识别自然阶跃与试验响应

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-4 识别自然阶跃与试验响应的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 采集源及可选 EM |
| Trigger | Message |
| Input | 目标、反馈、工况、采样时间及可选试验编号 |
| Response | 异步处理，无同步答复 |
| Destination | 事件库 |
| Output | 阶跃、观测窗口、可用指标与失败原因 |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["采集源及可选 EM"]) --> B{"定位指令变化与前置基线通过？"}
    B -->|是| C["逐对象计算响应并分类"]
    C --> D[/"阶跃、观测窗口、可用指标与失败原因"/]
    B -->|否| E["保留候选，受影响指标不可判"]
```

<p class="figure-caption">图 1-2 识别自然阶跃与试验响应</p>

#### 1.1.2.3 业务规则

**BR-02**　先缓存后确认，超时无响应仍入账。试验数据与生产统计分开。

#### 1.1.2.4 关键约束

验收场景为20 秒整与多一个采样间隔，另注入无反馈变化的有效功率序列。要求严格区分保持边界，完整观测下无响应判超时，缺样不当作超时。资源与权限约束见 PR-01、SR-01。

#### 1.1.2.5 可配置参数

<p class="table-caption">表 1-5 识别自然阶跃与试验响应的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `hold_ms` | 响应规则 | 正整数，毫秒 | 20000 | 新窗口 |

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-6 识别自然阶跃与试验响应的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-02-E01 | 业务约束 | 风速质量无效或观察中断 | 保留候选，受影响指标不可判 | 新连续窗口重新满足条件 | UC-02-S02/S03 |

### 1.1.3 UR-03 连续跟踪与考核

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-7 连续跟踪与考核的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 采集源 |
| Trigger | Message / Periodic |
| Input | 并网点功率、调度目标、控制模式、设备可用性 |
| Response | 异步处理，无同步答复 |
| Destination | 评价台账 |
| Output | 时段、实际电量、偏差电量与预计费用 |

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["采集源"]) --> B{"确定适用条款与时间窗通过？"}
    B -->|是| C["累计偏差并结转期间结果"]
    C --> D[/"时段、实际电量、偏差电量与预计费用"/]
    B -->|否| E["保留时段，缺项留空并标原因"]
```

<p class="figure-caption">图 1-3 连续跟踪与考核</p>

#### 1.1.3.3 业务规则

**BR-03**　按条款计次，跨账期切段，实际总时长按并集合并。

#### 1.1.3.4 关键约束

验收场景为跨月连续超限且第二条款同时命中。要求原始事件一条跨月引用，两月分摊守恒，重叠时段只计一次。资源与权限约束见 PR-01、SR-01。

#### 1.1.3.5 可配置参数

<p class="table-caption">表 1-8 连续跟踪与考核的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `entry_ms` | 越限条款 | 非负整数，毫秒 | 条款必填 | 新窗口 |

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-9 连续跟踪与考核的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-03-E01 | 业务约束 | 计量缺失或费用依据不全 | 保留时段，缺项留空并标原因 | 取得同一期间有效计量与单价后复算 | UC-03-S02/S03 |

### 1.1.4 UR-04 历史重算与性能比较

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-10 历史重算与性能比较的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 授权分析员 |
| Trigger | API |
| Input | 任务、对象、时间区间、写入意图 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 分析员 |
| Output | 重算进度、指标、差异与工况分层统计 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["授权分析员"]) --> B{"检查授权、历史覆盖与计算预算通过？"}
    B -->|是| C["按片重算覆盖或只读试算"]
    C --> D[/"重算进度、指标、差异与工况分层统计"/]
    B -->|否| E["拒绝缺证范围，提供可用摘要"]
```

<p class="figure-caption">图 1-4 历史重算与性能比较</p>

#### 1.1.4.3 业务规则

**BR-04**　复算与在线消费状态隔离。默认按范围覆盖；persist=false 时只返回试算，最多 256 条摘要，仅缓存最近一次，重启失效。

#### 1.1.4.4 关键约束

验收场景为同输入两次重算后移除一段控制证据。要求前两次同版本结果一致，第三次标缺证，实时游标不动。资源与权限约束见 PR-01、SR-01。

#### 1.1.4.5 可配置参数

<p class="table-caption">表 1-11 历史重算与性能比较的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| persist | 操作 | 布尔值 | true | 提交时 |

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-12 历史重算与性能比较的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-04-E01 | 业务约束 | Storage 离线或关键控制量已过期 | 拒绝缺证范围，提供可用摘要 | 恢复历史覆盖并提交新批次 | UC-04-S02/S03 |

### 1.1.5 UR-05 查询评价与按范围删除

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-13 查询评价与按范围删除的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 授权运维员 |
| Trigger | API |
| Input | 风场、任务、机组集合、起止时刻和请求号 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 授权用户 |
| Output | 结果详情、操作进度和影响条数 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["授权运维员"]) --> B{"核验角色、任务、对象范围与请求摘要通过？"}
    B -->|是| C["查询或提交范围删除"]
    C --> D[/"结果详情、操作进度和影响条数"/]
    B -->|否| E["拒绝操作，记录拒绝原因"]
```

<p class="figure-caption">图 1-5 查询评价与按范围删除</p>

#### 1.1.5.3 业务规则

**BR-05**　只允许外部指令删除。起点落在左闭右开区间内的记录归入该次操作。不得删除原始采样、规则、检查点或其他对象。

#### 1.1.5.4 关键约束

验收场景为同号指令重试、同时重算和删除、跨场及越权访问。已受理操作按顺序执行，失败和取消均可查证。

#### 1.1.5.5 可配置参数

<p class="table-caption">表 1-14 查询评价与按范围删除的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `target_ids` | 操作 | 非空授权对象集合，与 `all_targets` 二选一 | 无隐式全选 | 受理时冻结 |

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-15 查询评价与按范围删除的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-05-E01 | 业务约束 | 请求摘要冲突或越权 | 拒绝操作，记录拒绝原因 | 核对原请求或重新授权 | UC-05-S02/S03 |

## 1.2 功能需求

<p class="table-caption">表 1-16 业务能力与来源</p>

| 编号 | 行为 | 必须可观察的输出 | 来源 |
| --- | --- | --- | --- |
| FR-01 | 切换不可变规则快照 | 各任务生效范围与依据版本 | UR-01 |
| FR-02 | 逐对象计算响应并分类 | 阶跃、观测窗口、可用指标与失败原因 | UR-02 |
| FR-03 | 累计偏差并结转期间结果 | 时段、实际电量、偏差电量与预计费用 | UR-03 |
| FR-04 | 按片重算覆盖或只读试算 | 重算进度、指标、差异与工况分层统计 | UR-04 |
| FR-05 | 查询或提交范围删除 | 结果详情、操作进度和影响条数 | UR-05 |

## 1.3 性能需求

**PR-01**　30 台设备各 10 个业务点、10 Hz 连续 10 分钟，无源缺口时输入计数守恒，队列不溢出，记录从观察窗闭合到结果提交的 P99 时延。该负载用作初始探索工况，验收上限按第 10.3 节实测确定。适用于 UR-01 至 UR-05 的相关入口，按第 10.3 节分别验收。

## 1.4 可靠性需求

**RR-01**　已提交事件重启零重复，缺证区间不跨段判定。Storage 不可用时继续登记待补查区间。

## 1.5 安全需求

**SR-01**　只读数据源，未授权对象零泄露，所有 EE 路径向 Commander 和 EM 发送的控制请求数为零。适用于 UR-01 至 UR-05 的相关入口，按第 10.3 节分别验收。

## 1.6 横切能力需求

**CR-01**　每次判定可回溯到事件、规则与算法版本、来源、质量和实际生效配置，缺项不得生成确定结论。适用于 UR-01 至 UR-05 的相关入口，按第 10.3 节分别验收。

## 1.7 总—分一致性检查

<p class="table-caption">表 1-17 原始需求与分类要求</p>

| 原始需求 | 功能 | 共用约束 | 验证输出 |
| --- | --- | --- | --- |
| UR-01 | FR-01 | PR-01、RR-01、SR-01、CR-01 | 各任务生效范围与依据版本 |
| UR-02 | FR-02 | PR-01、RR-01、SR-01、CR-01 | 阶跃、观测窗口、可用指标与失败原因 |
| UR-03 | FR-03 | PR-01、RR-01、SR-01、CR-01 | 时段、实际电量、偏差电量与预计费用 |
| UR-04 | FR-04 | PR-01、RR-01、SR-01、CR-01 | 重算进度、指标、差异与工况分层统计 |
| UR-05 | FR-05 | PR-01、RR-01、SR-01、CR-01 | 结果详情、操作进度和影响条数 |

**控制执行与验证边界。** 只通过 Storage 获取评价所需历史。控制事件关联输出与协议派发，实际状态来自独立采集。不得因缺少逐命令反馈事件丢弃有效目标，不以协议成功代替物理效果。空窗、缺测、迟到补算和方向冲突分别保留。

# 2. 用例视图

**实时供数与验收边界（20270102）。** 在线与历史按相同的 600 秒窗口及实际设备水位核对，提前至少 1.3 秒、结束后继续 21.3 秒供数。Redis 失效、历史缺尾和模型无激励分别举证。Sink 重投后按事件身份、边界和业务字段检查幂等，不能通过移动窗口补齐。

**总体设计落实。** §3.1、§4、§8.7。在线和历史评价的测量均来自 Storage，按冻结业务历史定义解释，Redis 快照不得替代窗口证据。验证缺口补查、断点恢复、退役定义和重复回放。

每次完整评价只提交一条可选运行记录，关联评价身份、输入覆盖、计算及持久化结果。历史复算使用原任务定义、正式控制证据和独立反馈。运行记录缺失不得改变正式试验分母。

**复算前置条件。** 按设备、点表版本和采样时标核对所需前置区间和正式窗口。区分尚未推进的水位、已确认缺测和查询失败。在线和历史复算使用同一数据质量规则，不读取模拟步号。证据须列出首末时标、最大内部间隔及缺口所在层级。

按原始任务和时间窗分别核对在线与回放的目标、实际值、风速和质量。缺测窗口保留点名、时间和原因，禁止用相邻有效窗口替换。业务评价不合格与软件计算失败分别统计。

**验收约定**

分别按冻结任务和原列顺序交替回放多代、多点表子集。核对事件身份、窗口、业务字段、源水位及重启前后差集。空窗、截断、业务不达标和计算失败分列。允许重算批次、计算时间和结果键变化，禁止用当前任务解释历史数据。

## 2.1 系统上下文图

**定义供给。** 配置事务从 delivery_catalog 按当前实例的读取授权选择定义，通过 ServiceRuntimeConfigResponse.redis_layouts（字段 19，重复 FrozenDelivery）下发。Web Server 从已核验同版业务快照读取相同定义。校验分发身份与来源、编译后绑定读取计划。持有旧计划的读取须按原布局完成。变更布局必须使用新任务身份，禁止以旧载荷回退。

**控制与恢复约束。** 按有效目标和实际采集值评价控制效果。写成功、目标回读、实际出力三者分列。没有跃变不得构造评价事件，截断与方向冲突单列。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    P0(["0 能量评价"])
    P0 -->|"F01 运行配置查询"| E1["配置服务"]
    E2["配置服务"] -->|"F02 规则与映射快照"| P0
    E3["实时采集通道"] -->|"F03 样本、质量与时标"| P0
    E4["能量管理器"] -->|"F04 周期与异步结果"| P0
    P0 -->|"F05 只读订阅条件"| E5["能量管理器"]
    P0 -->|"F06 授权样本范围"| E6["历史存储"]
    E7["历史存储"] -->|"F07 分段样本及版本"| P0
    E8["管理客户端"] -->|"F08 任务、查询、删除及重算请求"| P0
    P0 -->|"F09 状态、证据及统计"| E9["管理客户端"]
```

<p class="figure-caption">图 2-1 Level 0 系统上下文</p>

<p class="table-caption">表 2-1 跨边界流</p>

| 编号 | 外部实体 | 方向 | 数据 | 责任过程 |
| --- | --- | --- | --- | --- |
| F01 | 配置服务 | 输出 | 运行配置查询 | 1.0 |
| F02 | 配置服务 | 输入 | 规则与映射快照 | 1.0 |
| F03 | 实时采集通道 | 输入 | 样本、质量与时标 | 1.0 |
| F04 | 能量管理器 | 输入 | 周期与异步结果 | 1.0 |
| F05 | 能量管理器 | 输出 | 只读订阅条件 | 1.0 |
| F06 | 历史存储 | 输出 | 授权样本范围 | 1.0 |
| F07 | 历史存储 | 输入 | 分段样本及版本 | 1.0 |
| F08 | 管理客户端 | 输入 | 任务、查询、删除及重算请求 | 1.0 |
| F09 | 管理客户端 | 输出 | 状态、证据及统计 | 3.0 |

## 2.2 业务场景与完整用例

### 2.2.1 UC-01 发布评价依据与任务

配置管理员提供依据、条款、规则、对象、有效期、点表及任务。依 BR-01 处理，结果交付任务调度器。

<p class="table-caption">表 2-2 发布评价依据与任务的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-01-S01 | 验证绑定与规则类型通过 | 切换不可变规则快照，输出各任务生效范围与依据版本 | FR-01 |
| UC-01-S02 | 绑定单位不相容或生效区间重叠 | 拒绝整份候选，继续使用旧配置 | UR-01-E01 |
| UC-01-S03 | 纠正绑定或区间后重新加载 | 重新验证绑定与规则类型，按新证据处理并保留失败记录 | RR-01 |

### 2.2.2 UC-02 识别自然阶跃与试验响应

采集源提供目标、反馈、工况及采样时间。接入 EM 时可关联试验编号和控制时标。依 BR-02 处理，结果交付事件库。

<p class="table-caption">表 2-3 识别自然阶跃与试验响应的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-02-S01 | 定位指令变化与前置基线通过 | 逐对象计算响应并分类，输出阶跃、观测窗口、可用指标与失败原因 | FR-02 |
| UC-02-S02 | 风速质量无效或观察中断 | 保留候选，受影响指标不可判 | UR-02-E01 |
| UC-02-S03 | 新连续窗口重新满足条件 | 重新定位指令变化与前置基线，按新证据处理并保留失败记录 | RR-01 |

### 2.2.3 UC-03 连续跟踪与考核

采集源提供并网点功率、调度目标、控制模式、设备可用性。依 BR-03 处理，结果交付评价台账。

<p class="table-caption">表 2-4 连续跟踪与考核的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-03-S01 | 确定适用条款与时间窗通过 | 累计偏差并结转期间结果，输出时段、实际电量、偏差电量与预计费用 | FR-03 |
| UC-03-S02 | 计量缺失或费用依据不全 | 保留时段，缺项留空并标原因 | UR-03-E01 |
| UC-03-S03 | 取得同一期间有效计量与单价后复算 | 重新确定适用条款与时间窗，按新证据处理并保留失败记录 | RR-01 |

### 2.2.4 UC-04 历史重算与性能比较

授权分析员提供任务、对象、时间区间、写入意图。依 BR-04 处理，结果交付分析员。

<p class="table-caption">表 2-5 历史重算与性能比较的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-04-S01 | 检查授权、历史覆盖与计算预算通过 | 按片重算覆盖或只读试算，输出重算进度、指标、差异与工况分层统计 | FR-04 |
| UC-04-S02 | Storage 离线或关键控制量已过期 | 拒绝缺证范围，提供可用摘要 | UR-04-E01 |
| UC-04-S03 | 恢复历史覆盖并提交新批次 | 重新检查授权、历史覆盖与计算预算，按新证据处理并保留失败记录 | RR-01 |

### 2.2.5 UC-05 查询评价与按范围删除

授权运维员提供风场、任务、机组集合、起止时刻和请求号。依 BR-05 处理，结果交付授权用户。

<p class="table-caption">表 2-6 查询评价与按范围删除的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-05-S01 | 核验角色、任务、对象范围与请求摘要通过 | 查询或提交范围删除，输出结果详情、操作进度和影响条数 | FR-05 |
| UC-05-S02 | 请求摘要冲突或越权 | 拒绝操作，记录拒绝原因 | UR-05-E01 |
| UC-05-S03 | 核对原请求或重新授权 | 重新核验角色、任务、对象范围与请求摘要，按新证据处理并保留失败记录 | RR-01 |

## 2.4 用例覆盖检查

每项原始需求对应一个完整用例。S01、S02、S03 分别覆盖正常、受阻和恢复。第 10.4 节逐项关联实际断言。

# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    P1(["1.0 核对数据"])
    P2(["2.0 计算评价"])
    P3(["3.0 登记与查询"])
    P1 -->|"F01 运行配置查询"| E1["边界流 F01"]
    E2["边界流 F02"] -->|"F02 规则与映射快照"| P1
    E3["边界流 F03"] -->|"F03 样本、质量与时标"| P1
    E4["边界流 F04"] -->|"F04 周期与异步结果"| P1
    P1 -->|"F05 只读订阅条件"| E5["边界流 F05"]
    P1 -->|"F06 授权样本范围"| E6["边界流 F06"]
    E7["边界流 F07"] -->|"F07 分段样本及版本"| P1
    E8["边界流 F08"] -->|"F08 任务、查询、删除及重算请求"| P1
    P3 -->|"F09 状态、证据及统计"| E9["边界流 F09"]
    P1 -->|校验后的上下文| P2
    P1 -->|授权查询| P3
    P2 -->|处理结果| P3
    P3 -->|持久化记录| D1[("D1 评价库")]
    D1 -->|已有记录| P3
```

<p class="figure-caption">图 3-1 Level 1 业务处理与存储</p>

<p class="table-caption">表 3-1 逻辑处理与所有权</p>

| 过程 | 职责 | 持有数据 | 约束 |
| --- | --- | --- | --- |
| 1.0 核对数据 | 校验授权与快照，统一样本口径 | 短期重排缓冲 | 保留源时标存在性 |
| 2.0 计算评价 | 时段覆盖、事件、指标与判定 | 窗口和计算批次 | 新旧快照隔离 |
| 3.0 登记与查询 | 在线提交与范围替换，受限分页 | 结果库和检查点 | 读请求绕过计算，按授权对象过滤 |

## 3.2 领域数据模型

<p class="table-caption">表 3-2 实体、标识与一致性</p>

| 实体 | 唯一键 | 核心字段 | 约束 |
| --- | --- | --- | --- |
| 依据及条款 | 依据 ID、版本、条款号 | 发布方、原文地址、地区、日期、责任主体 | 版本不可就地修改 |
| 任务绑定 | 风场、任务、规则版本、对象 | 点集、方向、单位、额定容量、来源 | 组成员按事件开始冻结 |
| 事件 | 风场、任务、对象、规则版本、触发锚点、方向 | 起止、基线、工况、状态、缺口、试验 ID | 连续事件以首个越限样本为锚，跨月不改键 |
| 评价结果 | 事件键、计算批次 | 判项、观测值、阈值、原因、证据指纹、配置摘要 | 实时批次由任务、版本及事件键确定，重算按事件起点归属 |
| 历史操作 | 操作 ID、请求摘要、操作者 | 任务、对象范围、时间、进度、状态和原因 | 已提交片段与进度同事务；请求号冲突拒绝 |
| 覆盖进度 | 任务、对象、测量绑定 | 末样本、未决事件、观测截止、算法摘要 | 与结果同事务，恢复时核对连续性和下一消费位置 |

触发锚点优先使用来源、设备、点及有效 `sample_id`，否则使用来源、`record_id` 和 `point_id`。同一时刻多个输入共同触发时，按策略指定的主输入定位，其他输入作为证据。

以触发指令或越限观测确定事件，禁止以本地到达时间作键。事件 ID 标识事实，结果 ID 标识一次计算，重算结果关联操作编号。

多对象、多条款分别落账，禁止把全场、组与机组的事件数相加作为全场发生次数。

**持久化约束。** EE 独占结果卷，每条结果对应一个事件或连续计量区间。在线与重算共用 `ee_event`。只在当前风场、任务、对象、事件起点范围内替换，先完整计算和验证，再在短事务内移除旧记录、写入新集合并更新进度。

完整证据下零事件也应清除旧结果。缺证、配置改变或写失败时该片保留原状。操作记录保留请求身份和计数，外部审计保留变更依据。历史版本的人工复核链在原卷只读留档。

## 3.3 状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Candidate : 指令突变或越限
    Candidate --> Excluded : 不满足入选条件
    Candidate --> Observing : 条件确认
    Observing --> Rated : 窗口完整或超时
    Candidate --> Incomplete : 缺测
    Observing --> Incomplete : 证据中断
    Excluded --> [*]
    Incomplete --> [*]
    Rated --> [*]
```

<p class="figure-caption">图 3-2 业务状态与恢复路径</p>

## 3.4 错误类设计

<p class="table-caption">表 3-3 异常与处理策略</p>

| 领域错误 | 边界条件 | 重试语义 |
| --- | --- | --- |
| InvalidBinding | 字段、单位或对象关系非法 | 修复后新请求 |
| AccessDenied | 身份或对象授权不符 | 失权即拒绝，不自动重试 |
| EvidenceGap | 时序缺段或执行证据未知 | 保留未知区间，按原标识查证 |
| StoreUnavailable | 提交失败或持久化卷失效 | 回滚未提交事务，恢复后先核对幂等记录 |
| VersionConflict | 基准变化或标识复用且载荷不同 | 重新取得当前快照 |

## 3.5 组件协作

按授权查询 Storage 业务测量。查询直达台账。控制执行更新以原始周期和请求归并，晚到证据追加关联，禁止覆盖原判。写入端在单一 SQLite 事务中提交事件、指标及检查点，成功后才更新可见统计。

# 4. 进程视图

**历史评价边界。** 按跟踪规则计算每台设备需要的前置样本、尾部样本和水位。固定原事件窗口，持续供数至覆盖辅助区间，逐机预检就绪后发起回放。水位达标仍须检查内部缺槽和事件业务字段；超时保留不完整状态。

## 4.1 模块生命周期状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> STARTING
    STARTING --> WAITING_CONFIG : 引导可用
    WAITING_CONFIG --> READY : 快照和必需资源就绪
    WAITING_CONFIG --> WAITING_CONFIG : 依赖暂不可达
    READY --> DEGRADED : 必需源中断
    DEGRADED --> READY : 校验恢复
```

<p class="figure-caption">图 4-1 运行状态 · 启动及健康状态</p>

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    direction LR
    STARTING --> FAILED : 引导非法
    DEGRADED --> FAILED : 存储失效
    READY --> FAILED : 关键持久化不可用
```

<p class="figure-caption">图 4-2 运行状态 · 故障终态</p>

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    direction LR
    DEGRADED --> STOPPING : 终止
    STARTING --> STOPPING : 取消
    WAITING_CONFIG --> STOPPING : 取消
    READY --> STOPPING : 终止
    FAILED --> STOPPING : 关闭
    STOPPING --> [*]
```

<p class="figure-caption">图 4-3 运行状态 · 取消与关闭</p>

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

读取 `SERVICE_ID` 与 `CONFIGURATION_ENDPOINT`，启动 Common，查询 GetServiceRuntimeConfig。

校验规则、结果卷、时钟及订阅能力后报告 READY。无任务允许空闲。等待配置对外为 `RUNTIME_STARTING`。运行中必需源中断对外为 `RUNTIME_DEGRADED`，保留查询能力，恢复并核对缺口后回到 `RUNTIME_READY`。临时依赖故障按 1、2、4 秒退避至 30 秒上限。

### 4.2.2 退出流程

收到终止信号立即取消等待、拒绝新写、关闭订阅、限时排空并提交已完成事务。超过 30 秒结束等待，恢复时核对未完成意图。FAILED 经关闭和修复后重新启动。

## 4.3 运行时执行单元与任务映射

<p class="table-caption">表 4-1 任务与执行上下文</p>

| 任务 | 执行单元 | 资源与职责 | 退出条件 |
| --- | --- | --- | --- |
| 输入归一 | 异步 I/O | 分离实时订阅、控制流与历史分页 | 取消订阅并释放连接 |
| 判定 | 按对象顺序计算，批分析独立工作进程 | 每个任务对象独占窗口，批分析只读副本 | 持久化未决区间，保留排队及片段进度 |
| 台账 | 单写者与短只读事务 | SQLite WAL、FULL 同步、外键启用 | 完成提交或回滚后关闭 |

## 4.4 并发、同步与调度

在线扫描按任务和对象有界并发，结果由台账串行提交。历史重算和删除共用持久化 FIFO，一个执行、最多十个等待，满载返回 `RESOURCE_EXHAUSTED`。

调度线程只向一个独立子进程发送历史计算，子进程不持结果库写锁。跟踪按每对象最多 60 秒切片，连续计量按完整账期范围处理。片间在线写入优先，当同一分区在一次拉取中返回多条记录时，在线优先覆盖轮次之间的位点确认期，各主题独立登记并在异常退出时释放。

历史计算开始下一片和提交结果前均检查压力。写锁等待及事务总耗时达到 50 ms 时记录两段耗时作为诊断。容器内存达到限额的 85% 时让出；

压力解除后恢复。以在线提交间隔、消息积压及 P99 实测验证，不能仅凭并发模型签发通过。

## 4.5 资源管理与故障恢复

在线查询和历史重算分别在所属进程内建立并复用只读通道。派生进程仅接收不含活动连接的查询描述，退出时关闭本进程通道。每次查询独立核验授权、分页、模式身份和时间顺序。

在线执行按采样时间定期查询 Storage，分页完成后验证实际时间覆盖。未落库时退避重查。不得用末条时间替代完整性核对。

评价结果、覆盖状态和检查点使用本地结果库事务。历史数据超出保留范围时保留缺证记录。

**崩溃边界。** 从持久化覆盖段恢复，未完成段可重复核验，同版本同内容不得重复生成事件。

**资源隔离。** 在线覆盖与重算批次使用不同键空间，重算不得改写在线扫描进度。原始样本复盘依赖 Storage。结果卷保存指标、规则快照、必要的窗口状态及证据引用，关闭后释放已无引用的临时样本。历史源过期不删除台账。备份使用 SQLite 一致性快照，恢复到独立卷后检查完整性、外键、未决请求及来源位置，再切换唯一写者。

## 4.6 在线扫描与退避

在线扫描失败按设备和事件窗口退避。分钟内右边界推进不得绕过失败退避，新窗口独立调度。记录实际 RPC 状态，保留首尾缺口与部分覆盖，允许迟到数据复算。禁止裁短应评窗口或填补缺样。

退避期间保留输入故障状态。跳过实际读取不能触发恢复通知，成功复读后才恢复。分钟关闭时复查未完成末段，后续分钟继续独立推进。

# 5. 开发视图

## 5.1 工程目录结构

连续评价的计量、阈值和计费约束由领域服务 energy 判定。statistics 按对象和边界合并区间，零分母不输出比率。

应用用例 ingest 负责在线推进与停机封窗，results 约束结果状态，replay 只按冻结版本及证据重算，tasks 管理意图和提交后的进度。

lifecycle 先准备各订阅替换值，再提交受影响任务的封窗事务，成功后在同一互斥区发布订阅及配置版本。数据库保留条件写入、编码、回滚和检查点原子提交，提交前不确认来源消息。

输入适配器将协议参数映射为本地时间、计量、币种和价格。领域服务确定账期、计量方向、重叠区间、阈值与舍入。应用用例协调窗口、任务意图、实时提交与回放，持久层在事务内写入结果、进度与检查点，编码失败整批回滚。统计前复核对象权限，回放不调用控制接口。退出时停止接纳，处理在途提交并释放消费者，逐请求核对证据。

跟踪窗口、连续计量、事件和结算使用本地领域对象。任务状态与批次边界由应用层管理。实时和回放先用本地事件确定时间区间，再由账本适配器编码。所有分区位置校验并完成定位后才能消费，撤销分配时取消旧代拉取。事件、未决窗口及连续检查点原子写入后才提交消费位置。

Python 3.12。模块根目录为 `src/energy_evaluator/`。入口 `main.py` 组装依赖和信号处理。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 源码责任与测试</p>

| 相对目录 | 职责 | 验证层 |
| --- | --- | --- |
| domain/services | 实体约束、状态迁移、纯业务判断 | 单元与边界向量 |
| application/use_cases | 用例编排及能力接口 | 用例与端口契约 |
| infrastructure/adapters/inbound | 接入、解码及鉴权 | 真实协议集成 |
| infrastructure/adapters/outbound | RPC 与外部资源适配 | 事务与故障恢复 |
| infrastructure/persistence | 事务、记录与恢复 | 失败回滚与重启回读 |
| 入口与装配 | 依赖注入、资源释放 | 容器启停 |

## 5.3 静态依赖方向与端口实现

应用依赖领域。入站适配器调用用例，出站适配器实现应用层端口。领域不导入数据库驱动、生成的协议类或传输框架。只有入口选择具体实现。

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-2 逻辑过程到实现</p>

| 运行职责 | 实现入口 |
| --- | --- |
| 计价窗口与计量 | `domain/services/energy.py` |
| 对象授权 | `application/use_cases/access.py` |
| 规则编译 | `infrastructure/adapters/inbound/plans.py` |
| 设备测量绑定 | `infrastructure/bindings.py` |
| 在线扫描与覆盖修订 | `infrastructure/storage_scan.py` |
| 跟踪窗口 | `domain/services/tracking.py` |
| 连续计量 | `domain/services/continuous.py` |
| 任务转换 | `application/use_cases/tasks.py` |
| 任务回执 | `infrastructure/persistence/tasks.py` |
| 结果台账 | `infrastructure/adapters/outbound/ledger.py` |
| 历史读取与回放批次持久化 | `infrastructure/replay.py` |
| 统计口径与区间合并 | `domain/services/statistics.py` |
| 重算证据与版本 | `application/use_cases/replay.py` |
| 结果判定集合和摘要 | `application/use_cases/results.py` |
| 配置代次切换 | `application/use_cases/lifecycle.py` |

### 5.4.1 技术选型与依赖边界

<p class="table-caption">表 5-3 技术选择</p>

| 组件 | 使用位置 | 采用条件或边界 |
| --- | --- | --- |
| python-jsonlogic | 条件比较与组合 | 仅允许受限操作符，绑定变量类型先检验；不执行费用算法 |
| transitions | 每个活动窗口的有限状态迁移 | 显式事件驱动，禁用自动转换，外部事件时标驱动超时 |
| NumPy、SciPy | 窗口统计及信号分析 | 保存采样、滤波和算法参数，原始值可追查 |
| scikit-learn | 离线聚类 | 固定特征、归一化、算法版本及随机种子 |
| Pydantic、gRPC | 边界校验、强类型服务 | 严格模型拒绝多余字段，协议定义归 Contracts |
| SQLite | 单实例结果与恢复 | 只存结果、证据摘要、未决状态和批次，不复制完整时序库 |

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖

EE 容器经管理网访问 Configuration、Storage 和可选的控制证据服务。只开放受认证的 gRPC，查询按风场和任务授权。

## 6.2 配置、资源和故障域

每个逻辑服务在同一部署域只允许一个运行实例。卷只挂载给所属服务，迁移前隔离旧实例，校验一致性备份。禁止多主挂载 SQLite。限制 CPU、内存和磁盘，管理流量与设备写通道隔离。部署成功保持停止，显式启动后使用计划中的重启策略，默认为 always。

依赖锁定到 Python 3.12 可安装且通过兼容向量与许可证审查的版本。库升级必须重放旧条件、空值、边界和恢复样例。不能复现的历史算法标记不可重算。

# 7. 对外接口与通信契约

**调度与评价关联。** 通过现有可靠归档关联上游调度、动作及退出、选中模式、单机命令、执行和并网点测量。保留原任务定义与列序，区分本地设定、电网及集控来源。动作窗口缺失、截断或不可对齐须记录原因，不以最新值填补历史。仅对已有评价规则输出业务结论，控制链完整性和业务达标分别裁决。

## 7.1 接口分类与责任

入站为 EnergyEvaluatorService 及 CommonService。出站按只读身份查询配置、Storage 测量与控制证据。

## 7.2 专用接口契约

<p class="table-caption">表 7-1 专用一元 RPC</p>

| 方法 | 必需输入 | 成功响应 | 失败条件 |
| --- | --- | --- | --- |
| ListEvents | 风场、对象集、起止、页大小，可带游标及状态过滤 | 快照范围、事件摘要列表、下一游标 | 游标与过滤不符 |
| GetEvent | 风场、结果 ID | 指标、工况、样本数、算法摘要及证据清单 | 对象失权或不存在 |
| GetStatistics | 风场、区间、分组、指标、批次 | 分子、分母、缺证、豁免数与趋势 | 口径不兼容 |
| StartReplay | 请求号、任务、对象、区间、persist | 操作 ID、状态 | 无历史绑定、范围无效、队满 |
| DeleteResults | 请求号、任务、对象、区间 | 操作 ID、状态 | 非删除身份、跨域、携带 persist |
| GetOperation、ListOperations | 风场，单查用操作 ID 或原请求号及方法 | 状态、顺序、分段进度、删除和写入数 | 未授权、单查缺失或歧义 |
| CancelOperation | 风场和操作 ID，要求原操作权限 | 保留已提交片段，停止剩余工作 | 跨域或权限不足 |
| SetTaskState | 请求 ID、任务 ID、启停意图 | 实际状态、拒绝原因、时刻 | 无许可、服务未就绪 |
| GetTaskState | 风场、任务 ID | 配置许可、当前意图、依赖、处理水位与缺口 | 任务不存在 |

专用请求均携带风场 ID，身份来自受信通道。标识为非空字符串，时间采用 UTC Timestamp，区间左闭右开。页大小 1 至 500，默认 100，游标绑定身份、快照和过滤。

变更按身份、风场、方法、请求 ID 唯一，同内容返回既有结果，异内容拒绝。客户端取消等待不取消已受理批次。启动回执丢失时，GetOperation 按授权风场、方法和原请求 ID 查证，响应中的 key 返回实际批次 ID。

未查得时保留待核对状态，不用新标识重发。TaskAction.start 缺失时拒绝请求，禁止按停止处理。停任务封存未决事件，启任务从新基线开始，重启按配置许可及启动策略恢复。

**专用服务。** 以下定义归属 src/contracts/energy_evaluator.proto。请求中直接或通过 Scope、EventKey、TaskKey、OperationKey 携带风场身份。

风场、组和单机分别标识为 FARM、GROUP、DEVICE，空目标集不得扩大权限。查询未给定页大小时使用默认值。已关闭的事件必须有结束时刻，进行中事件只显示统计截止时刻。审核者由受信上下文解析，禁止由浏览器填写。

```protobuf
syntax = "proto3";
package windhub.energy_evaluator;

import "google/protobuf/timestamp.proto";

service EnergyEvaluatorService {
  rpc ListEvents(EventQuery) returns (EventPage);
  rpc GetEvent(EventKey) returns (EventDetail);
  rpc GetStatistics(StatisticsQuery) returns (Statistics);
  rpc StartReplay(RangeRequest) returns (Operation);
  rpc DeleteResults(RangeRequest) returns (Operation);
  rpc GetOperation(OperationKey) returns (Operation);
  rpc ListOperations(OperationQuery) returns (OperationPage);
  rpc CancelOperation(OperationKey) returns (Operation);
  rpc SetTaskState(TaskAction) returns (TaskState);
  rpc GetTaskState(TaskKey) returns (TaskState);
}
message Window {
  google.protobuf.Timestamp start = 1;
  google.protobuf.Timestamp end = 2;
}
message Scope {
  string farm_id = 1;
  repeated string target_ids = 2;
  Window window = 3;
  string target_scope = 4;
}
message EventQuery {
  Scope scope = 1;
  optional uint32 page_size = 2;
  string page_token = 3;
  repeated string verdicts = 4;
  optional string batch_id = 5;
  optional string trial_id = 6;
  bool coverage_only = 7;
}
message EventKey { string farm_id = 1; string result_id = 2; }
message Measurement {
  string name = 1;
  optional double value = 2;
  string unit = 3;
  string quality = 4;
  optional string reason = 5;
  google.protobuf.Timestamp observed_at = 6;
  optional double threshold = 7;
  string verdict = 8;
}
message EventSummary {
  EventKey key = 1;
  string event_id = 2;
  string target_id = 3;
  Window window = 4;
  string rule_id = 5;
  string basis_version = 6;
  string original_verdict = 7;
  string effective_verdict = 8;
  string batch_id = 9;
  optional string trial_id = 10;
  optional uint32 round_index = 11;
  repeated Measurement metrics = 12;
  string event_type = 13;
  string target_scope = 14;
  string reason = 15;
  bool ongoing = 16;
  string task_id = 17;
  string algorithm_id = 18;
  string algorithm_hash = 19;
  string config_hash = 20;
  uint64 sample_count = 21;
  optional uint64 expected_count = 22;
  string source = 23;
  string quality = 24;
  google.protobuf.Timestamp computed_at = 25;
  google.protobuf.Timestamp observed_end = 26;
}
message CoverageSegment {
  string task_id = 1;
  string target_id = 2;
  Window window = 3;
  string status = 4;
  optional uint32 event_count = 5;
  uint32 samples = 6;
  uint32 revision = 7;
  string reason = 8;
  google.protobuf.Timestamp checked_at = 9;
  uint32 pending_count = 10;
  string algorithm = 11;
  double violation_seconds = 12;
  double energy_kwh = 13;
}
message EventPage {
  repeated EventSummary items = 1;
  string next_page_token = 2;
  string snapshot = 3;
  uint64 total = 4;
  Window coverage = 5;
  repeated CoverageSegment segments = 6;
}
message EventDetail {
  EventSummary summary = 1;
  repeated Measurement conditions = 2;
  reserved 3;
  reserved "reviews";
  repeated string evidence_refs = 4;
  repeated Window gaps = 5;
  bool replay_available = 6;
  string config_hash = 7;
  string algorithm_version = 8;
  string clause_id = 9;
  repeated string cycle_ids = 10;
  repeated string command_ids = 11;
  repeated string request_ids = 12;
  optional string estimated_amount_decimal = 13;
  optional string currency = 14;
  repeated Measurement timing_evidence = 15;
}
message StatisticsQuery {
  Scope scope = 1;
  string group_by = 2;
  repeated string metrics = 3;
  string batch_id = 4;
  string rule_id = 5;
}
message Bucket {
  string group_key = 1;
  Window window = 2;
  double numerator = 3;
  double denominator = 4;
  string unit = 5;
  uint64 incomplete = 6;
  uint64 exempt = 7;
  repeated Measurement metrics = 8;
}
message Statistics { repeated Bucket buckets = 1; string snapshot = 2; }
message RangeRequest {
  string request_id = 1;
  Scope scope = 2;
  string task_id = 3;
  bool all_targets = 4;
  optional bool persist = 5;
}
message OperationKey { string farm_id = 1; string operation_id = 2; string start_request_id = 3; string method = 4; }
message OperationQuery { string farm_id = 1; uint32 limit = 2; }
message OperationPage { repeated Operation items = 1; }
message Operation {
  OperationKey key = 1;
  string method = 2;
  string state = 3;
  RangeRequest request = 4;
  uint32 completed_segments = 5;
  uint32 total_segments = 6;
  uint64 removed = 7;
  uint64 written = 8;
  string reason = 9;
  repeated EventSummary preview = 10;
  uint32 queue_position = 11;
}
message TaskKey { string farm_id = 1; string task_id = 2; }
message TaskAction { string request_id = 1; TaskKey key = 2; optional bool start = 3; }
message TaskState {
  TaskKey key = 1;
  bool enabled = 2;
  bool requested = 3;
  string state = 4;
  string reason = 5;
  google.protobuf.Timestamp changed_at = 6;
  google.protobuf.Timestamp watermark = 7;
  repeated Window gaps = 8;
  repeated string missing_dependencies = 9;
}
```

评价状态包括 PASS、FAIL、EXEMPT、INCOMPLETE、`REVIEW_PENDING`、`NOT_APPLICABLE`。

任务状态包括 STOPPED、WAITING、RUNNING、FAULTED。历史操作状态包括 QUEUED、RUNNING、PAUSED、COMPLETED、PARTIAL、CANCELLED、FAILED。

重启恢复未终结队列，在配置和算法一致时从第一片未提交范围继续。取消不撤销已提交片段。

**运行配置。** 以下消息归属 src/contracts/energy_evaluator_config.proto，由 Configuration 导入。

服务、依据、规则和任务四类 options 分别对应 ServiceOptions、BasisOptions、RuleOptions、TaskOptions。

参数名在策略内唯一，数值必须有限。计价系数用规范十进制文本。锁定项由服务端依据策略决定，客户端不得解除。算法和条件变化发布为新快照，历史结果引用原快照。

```protobuf
syntax = "proto3";
package windhub.energy_evaluator;

message EnergyEvaluatorServiceConfig {
  string service_id = 1;
  string farm_id = 2;
  bool enabled = 3;
  string bind_host = 4;
  uint32 port = 5;
  ServiceOptions options = 6;
  repeated EvaluationTask tasks = 7;
  repeated Rule rules = 8;
  repeated Basis bases = 9;
  repeated DeliverySource sources = 10;
}
message ServiceOptions {
  uint32 queue_limit = 1;
  string result_path = 2;
  optional string energy_manager_id = 3;
  optional string storage_id = 4;
}
message Basis {
  string id = 1;
  string farm_id = 2;
  string document_key = 3;
  string version = 4;
  int64 effective_from_ms = 5;
  optional int64 effective_to_ms = 6;
  BasisOptions options = 7;
}
message BasisOptions { string title = 1; string issuer = 2; string category = 3; string region = 4; string source_ref = 5; }
message Rule {
  string id = 1;
  string basis_id = 2;
  string clause_id = 3;
  string algorithm_id = 4;
  RuleOptions options = 5;
}
message Parameter {
  string name = 1;
  string unit = 2;
  oneof value { double number = 3; string text = 4; bool flag = 5; }
  bool locked = 6;
}
message Predicate {
  string variable = 1;
  string comparison = 2;
  Parameter threshold = 3;
}
message Condition {
  oneof expression { Predicate predicate = 1; ConditionGroup group = 2; }
}
message ConditionGroup { string mode = 1; repeated Condition terms = 2; }
message TariffBand {
  int64 from_ms = 1;
  int64 to_ms = 2;
  uint64 lower_wh = 3;
  int64 price_micro_minor = 4;
}
message Settlement {
  string boundary = 1;
  string direction = 2;
  string cycle = 3;
  string currency = 4;
  repeated TariffBand bands = 5;
  optional uint64 cap_minor = 6;
  uint64 violation_ms = 7;
  uint64 recovery_ms = 8;
  double min_coverage = 9;
  uint64 max_gap_ms = 10;
  repeated string evidence_roles = 11;
  repeated int64 period_edges_ms = 12;
  optional int64 fixed_minor = 13;
}
message RuleOptions {
  optional Settlement settlement = 7;
  string algorithm_version = 1;
  repeated Parameter parameters = 2;
  Condition thresholds = 3;
  Condition exemptions = 4;
  optional string pricing_strategy = 5;
  Condition entry_conditions = 6;
}
message EvaluationTask {
  string id = 1;
  string service_id = 2;
  string rule_id = 3;
  string kafka_delivery_id = 4;
  bool enabled = 5;
  bool start_on_boot = 6;
  TaskOptions options = 7;
}
message TaskOptions {
  string target_scope = 1;
  repeated string target_ids = 2;
  repeated SignalBinding signal_bindings = 3;
  uint32 late_ms = 4;
  string period_zone = 5;
  optional string price_source = 6;
}
message SignalBinding {
  string role = 1;
  string business_point_id = 2;
  string unit = 3;
  reserved 4;
  reserved "period_ms";
  uint32 max_gap_ms = 5;
  string device_id = 6;
}
message DeliverySource {
  reserved 2, 3, 7, 8;
  string delivery_id = 1;
  repeated string device_ids = 4;
  string data_level = 5;
  repeated string point_table_ids = 6;
}
```

## 7.3 公共接口实现和错误映射

实现 Common 九项。GetServiceInfo 和 GetCapabilities 暴露身份、方法和限制。GetServiceStatus 与 GetConfig 同源，后者返回类型化 EnergyEvaluatorServiceConfig。

ReloadConfig 遵守四态和原子切换。GetMetrics 增加 `operations_queued`、`operations_running`、`operations_paused`。

GetMetrics、GetEvents、Diagnose 提供延时、缺口、队列和依赖只读诊断。Watch 支持 service.status。

参数错误 `INVALID_ARGUMENT`，权限未通过 UNAUTHENTICATED 或 `PERMISSION_DENIED`，缺对象 `NOT_FOUND`，前提不足 `FAILED_PRECONDITION`，并发冲突 ABORTED，依赖中断 UNAVAILABLE，容量不足 `RESOURCE_EXHAUSTED`。空查询成功返回空集合。

**任务启停。** SetTaskState 以服务端当前 READY、操作授权和同场身份为前提。启动还要求服务与任务均启用。

手动停止清除当前运行意图，服务恢复或配置重载不能自行重启已停止任务。进程冷启动按 enabled 与 `start_on_boot` 重新确定意图，配置撤销许可立即停止对应任务。

内部保护性停止不受外部操作门槛限制。GetTaskState 在可查询时返回实际状态、意图及缺失依赖。requested 为真且等待必需输入时为 WAITING，处理输入后为 RUNNING，已停止为 STOPPED，需人工消除故障时为 FAULTED。Storage 离线时保留查询进度并定期补查。

**结果读取。** EventSummary.window 表示评价范围，ongoing 为真时结束字段是当前统计截止时刻。

连续事件在 metrics 中按名称分别返回 `duration_s`、`actual_energy_kwh`、`positive_deviation_kwh`、`negative_deviation_kwh`、`above_band_kwh`、`below_band_kwh` 和 `assessed_energy_kwh`。

欠发以正幅值记录。计量与估算来源写入指标质量和证据引用。未配置考核策略时 `assessed_energy_kwh` 为空并说明原因。

GetStatistics 按批次、对象层级、规则及账期分桶，按声明的统计口径返回分子和分母。分母为零时保留零分母，不返回伪造比率。

金额只从明细的十进制金额和币种字段获取，不使用浮点指标汇总跨币种金额。

**查询隔离。** GetEvents 仅查询运行事件，ListEvents 查询业务结果。每页重新核对对象权限，游标失效后从新快照开始，禁止混用两次快照的分母和分子。GetConfig 通过 Common 的 Any 白名单封装实际生效配置，凭据只返回受控引用。诊断与记录不得返回令牌、密钥或含凭据的连接串。

## 7.4 事件与时序关联

事件分析可回到原风场、设备、时间窗的控制历史。按目标、分配、实发、独立实测及并网点其他电源分离分析。时序诊断与正式试验身份、非空样本、真实反馈及封窗规则分别核验。缺证不得签发跟踪通过。

## 7.5 评价运行记录

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 7-2 评价运行记录</p>

| Input | Output |
|---|---|
| `event_id`:q、`from_us`:q、`to_us`:q、`device_index`:I | score:d、`sample_count`:I、result:B |

每个事件或复算任务完成时记录。缺样和无结果显式标记，历史复算按原始读数与规则快照执行，记录缺口不得补造通过结果。

## 7.6 覆盖区间和事件观察终点

<p class="table-caption">表 7-3 覆盖区间和事件观察终点</p>

| 对象 | 语义 | 校验 |
| --- | --- | --- |
| EventQuery.coverage_only | 按已授权对象查询覆盖区间 | 不与批次、试验或判定过滤条件混用 |
| EventPage.segments | 按任务、目标、窗口描述已核对的覆盖段 | 无事件不等于无覆盖。事件数缺失与零分开 |
| EventSummary.observed_end | 实际观察截止时间 | 不可用时保留缺失，不能以计算时刻替代 |

# 8. 专题技术设计

分钟数据完整性与单个事件可评价性分别判断。分钟前段缺测时，已具备基线、观察窗及有效样本的事件仍应发布。尚待观察尾部的近期事件按 2 秒间隔复查，超过分钟末、观察期、允许迟到和间隔容限构成的等待范围后按常规缺测间隔复查。重新启动时恢复未决扫描，重复扫描不得重复发布。禁止补点或放宽判据。

**20261228 冻结修订**

在线任务和历史重算仅通过 Storage 读取业务级测量，使用同一信号绑定、微秒采样时标、时间顺序、质量、规则版本与算法。分发标识只用于核对数据来源和点表，EE 不连接 Kafka。服务运行期间 Storage 不可用时保留查询与任务意图，延迟评价并恢复补查。

按风场、任务、规则版本、对象维护连续的左闭右开 UTC 分钟覆盖段，首段从任务实际起算点开始。记录查询状态、有效样本数、缺证原因、核查进度和修订。只有完整核查且无触发的区间才能计零，未查、无数据、坏质量和断档均不得推断无事件。当前进度与旧缺口重试分开，定期复查迟到补入。分段边界不截断观察窗。

按触发时刻归属候选，每次超过门槛的相邻有效跃变独立计数。基线不稳、方向冲突、提前截断保留原因，后一跃变结束前一观察，不并入前一响应。

保留理论观察边界和有效结束时间。观察期未满时显示待评价。连续型按序推进同一超限及恢复计时器，跨分钟和账期保留确认状态、前值、积分及未决费用。

迟到修订从受影响区间的可信前态重新演算，缺证不得接续积分。正式事件、覆盖进度及修订原子提交。

## 8.1 时间、数据等级与来源

通过 Storage QuerySamples 查询 BUSINESS 样本，按设备、点表、业务点、单位和质量核查，以原采样时间计算，不从到达时间推断触发。

**连续性。** 在线扫描和历史复算均按 Storage 实测微秒时间顺序取数。禁止从采集周期、分发倍率或查询调度推算周期。

业务窗口不要求整除采样间隔。逐对象核对必需角色、质量、严格递增时标、前置和尾部覆盖。迟到本身不作缺测。水位不足保持待查，时标重复或倒退、已证实的缺口、坏质量和必要样本不足均不得计为完整。

相邻实测间隔允许等于业务上限 `max_gap_ms`，超过上限即判缺口。跟踪任务取各必需信号上限的最小值，连续任务还须与结算规则的上限取最小值。不得用补点修复缺口。

**采样间隔。** 跨段核查相邻实测点。覆盖段及历史核查范围至少需要两个实测间隔。周期抖动只作描述，不按偏离中位数的程度或最长与最短间隔之比拒绝评价。观察窗结束已到水位时，可用已校验的后继实测样本证明右边界被包围，不能提前使用其值。间隔合规不能证明上游没有漏采，仍须独立对账。

**事件采样统计。** 在线结果、历史试算与持久化复算统一返回四项。实际样本数沿用 `sample_count`，采样间隔中位数 `sample_interval_median_ms`、最大值 `sample_interval_max_ms` 和第 99 百分位数 `sample_interval_p99_ms` 写入 `EventSummary.metrics`，单位为毫秒。

三项间隔指标只描述采样，不参与工况、考核和计费。按微秒时差排序，偶数个间隔取中间两项的均值为中位数。第 99 百分位数取累计频数首次达到总数 99% 的值。没有有效间隔时标明不可用，不填零。

跟踪事件统计基线起点至理论观察终点内的有效实测样本，仅在相邻两点均有效时计入间隔，不跨坏点。连续事件按计量区间起点所属账期统计有效样本及其到真实后继的间隔，跨分钟保留频数，恢复后继续累计。计算边界、重复页、费率切点及阈值交点都不增加样本或间隔。

**结果与控制证据。** 仅记录实际有效样本数，缺少独立计划时不填预期数。基线至少包含两段实测间隔。跟踪窗口按时间水位淘汰，未决时刻上限为 65 536。控制归属只取阶跃前一真实采样时刻之后、阶跃时刻及之前的唯一可靠派发，缺前驱不得推断归属。积分、持续时间和变化率使用实测时差。

Storage 按业务物理身份、采样时刻和内容核对重复。EE 跨页检查来源、点表、时间顺序和质量，不按相同读值去重。缺值和身份冲突不得解释为零。

**计算次序。** 先校验来源、类型、质量和单位，再将同一事件时间的测点组成快照，最后推进状态机。只用 good 且非空的有限数值。

区间内显式 bad 或 uncertain 立即中断对应证据。相邻有效采样的间隔等于 `max_gap_ms` 时允许连续，超过即断开。

失联计时基于本地单调时钟，诊断超时不得替代样本证明。相同输入改变落库次序且均在迟到预算内，必须生成相同的业务结果。

**窗口封存。** 观察窗已结束且证据齐全时才判定未响应。仅对本任务、同版本和同区间拥有的在线结果执行自动修订，保留原始摘要和旧结果，不替换人工重算。连续型前态改变时撤回依赖旧前态的后续在线结果，按序重建。

## 8.2 阶跃、工况与响应指标

**输入失活。** 查询不可用或存储正在恢复时登记不可用，旧缺口独立重试，禁止跨断档连续积分。后续尚无可信前态的时段保持待处理。

以前置稳定段的指令和实测各自均值作基准。首次超过配置幅度的目标变化为起点，阶跃方向按新指令减旧指令基线确定，目标取首次越过幅度门槛的新指令。

提前缓存观测。工程筛选默认要求阶跃保持与风速平稳在同一时段连续超过 20 秒。工况窗口固定位置、风速点来源、平均风速范围、样本标准差与均值之比、最小二乘趋势绝对值上限，至少两个不同时间点。

平均风速接近零时按传感器有效下限拒算。升降裕度分别检查可发功率与最小出力。记录初始桨距角、转速、控制模式及参数快照。

<p class="table-caption">表 8-1 响应计算约定</p>

| 指标 | 取值方法 | 边界处理 |
| --- | --- | --- |
| 方向与幅度 | 先核对指令方向，再按目标与实测基线之差归一化，幅度取绝对值 | 零幅或与指令方向矛盾时单列 |
| 延迟、上升时间 | 从起点至首次同向越过噪声带。上升时间取同向达到幅度 10% 至 90% 的时差 | 按首个合格采样点计，未到阈值为空 |
| 调节时间 | 首次进入围绕最终目标的误差带且保持到规定确认时长，取进入时刻减起点 | 完整观察超时判未稳定。新指令截断单列 |
| 超调、稳态误差 | 同向峰值超出目标的正部除幅度。末段均值减目标保留符号，按条款取绝对值及分母 | 末段必须完整，幅度和额定值不可混用 |
| 调节速率、振荡 | 同向有效变化除对应时间。按噪声带两侧交替越界计数 | 零时差拒算，带内不增加次数 |

验算向量采用功率从 1000 kW 到 1200 kW，2 秒和 6 秒达到 1020 和 1180 kW，峰值 1210 kW。上升时间 4 秒，超调 5%。反向等幅向量应保持一致。工程筛选不得删去应考核的失败事件，全场看调度目标与并网点，单机看分配目标，群组固定设备集合及计量边界。

**BR-02 的数值定义。** 对通过质量和连续性核查的实测风速样本计算湍流强度，每个样本等权。

$$
\bar v=\frac{1}{n}\sum_{k=1}^{n}v_k,\qquad
I_v=\frac{1}{\bar v}\sqrt{\frac{1}{n-1}\sum_{k=1}^{n}(v_k-\bar v)^2}.
$$

<p class="formula-caption">式（8-1）平均风速与湍流强度</p>

$n$ 为有效样本数，$v_k$ 是第 $k$ 个风速标量，$\bar v$ 为平均风速，$I_v$ 为无量纲湍流强度。三个风速样本 9、10、11 m/s 对应平均 10 m/s、样本标准差 1 m/s、湍流强度 0.1。此向量只验证算术，不替代时长判定。

对单机 $i$，以 $P_{i,\mathrm{set}}$ 表示保持段设定值，$P_{i,0}$ 表示实测基线，$P_i(t)$ 为实测功率。幅度 $A_i$ 必须大于零。归一化进度 $r_i$ 保留方向，超调比 $M_i$ 为观察窗 $W$ 内的最大正超出量。

$$
A_i=\left|P_{i,\mathrm{set}}-P_{i,0}\right|,\qquad
r_i(t)=\frac{P_i(t)-P_{i,0}}{P_{i,\mathrm{set}}-P_{i,0}},\qquad
M_i=\max\left(0,\max_{t\in W}r_i(t)-1\right).
$$

<p class="formula-caption">式（8-2）阶跃幅度、归一化进度与超调比</p>

### 8.2.1 阶跃入选与观察窗

1. 用起点前 `pre_ms` 的完整稳定段建立基线，起点样本不进入基线。幅度恰好等于 `step_min` 不触发。单机按本机目标首次变化定位，场级事件仅作关联。没有本机目标时可以展示功率变化，不给出单机跟踪判定。
2. 从起点同时累计保持和风稳证据。目标与首个新指令之差的绝对值不大于 `hold_band` 才算保持。风速均值、湍流强度和按采样时间拟合的直线斜率绝对值须分别在允许范围内。以起点至当前样本为共同验证段，时长严格大于 `hold_ms` 与 `stable_ms` 中的较大值后首次检验。若不通过，不向后移动起点寻找更好工况。工程入选失败仍保留原因，独立运行适用的合同判项。
3. 观察从阶跃起点开始，入选后使用缓存的起点以来全部样本计算响应。`observe_ms` 必须覆盖入选、确认和末段计算所需的完整样本。到达目标后短暂出带，重置调节时间确认计时。确认时长达到设定值才接受该次入带。末段只用观察截止前指定时长的有效样本。10% 与 90% 落在同一采样点时上升时间为零，附采样分辨率标记，不据此计算速率。
4. 新指令离开保持带时截断旧响应，先结清已有证据，再检查新指令的基线条件。旧事件的完整指标仍展示，依赖被截断区间的指标留空。持续爬坡不得拆成连续多个阶跃。允许按原始调度指令 ID 关联多个对象，禁止按相近时间强行合并。

### 8.2.2 事件状态和指标判定

候选排除、观测不完整、评价完成分别对应图 3-2 的 Excluded、Incomplete、Rated。它们描述证据处理进度。

每个指标独立记录数值、质量、阈值、原因与结论。完整窗口内从未响应属于可判的性能失败，保留未达到的时间指标为空并标记超时。缺测造成的未到达只能标记数据不足。允许指标间出现不同结论，汇总结论按第 8.4 节计算。

## 8.3 连续区间与电量

规则分别指定触发比较、持续确认、恢复带、恢复确认和账期时区。确认后回溯首次越界，恢复后截止于首次持续回带。未确认的短段保留候选。

切换目标、模式、责任主体或依据时分段。按计量边界优先取有效电表差，功率估算需标识。按条款选择阶梯保持或线性插值，线性段在阈值交点拆分。

分别累计实际电量、正负偏差、带外部分。损失电量须有独立可发基准。恒定超发 2 MW、容差 1 MW 持续 30 分钟，对应正偏差 1 MWh、带外 0.5 MWh。缺段不插补，不同规则的重叠总时长取并集。

**BR-03 的带外正偏差电量。** 分段保持时，第 $k$ 段时长 $\Delta t_k$ 用秒，实测功率 $P_k$、目标功率 $P_{\mathrm{ref},k}$ 和允许正偏差 $b_k$ 用 kW。正偏差带外电量 $E_+$ 用 kWh，仅累计有效区间集合 $K$。

$$
E_+=\frac{1}{3600}\sum_{k\in K}\max\left(0,P_k-P_{\mathrm{ref},k}-b_k\right)\Delta t_k .
$$

<p class="formula-caption">式（8-3）带外正偏差电量</p>

欠发按目标减实测并使用负向容差的绝对值独立累计。公式（8-3）只定义工程指标，费用计算须另有适用条款。

### 8.3.1 连续运行与账期分摊

全场持续运行任务在没有阶跃时也按计量时间轴运行。以目标变化、有效采样、条款生效点、账期边界和缺口端点切分。区间左闭右开，最后一个样本没有后继证据时不得外推至当前时刻。按账期时区确定本地月界，再换算为 UTC 实际秒数。统计应评价、有效、缺证、豁免、合格与违规时长，另列数据覆盖率。没有资格判断依据的时段单列，不能并入合格时长。

<p class="table-caption">表 8-2 连续越限的状态迁移</p>

| 当前状态 | 输入与守卫 | 处理结果 |
| --- | --- | --- |
| 正常 | 满足触发比较 | 保存首次越界时间。`entry_ms` 为零时立即确认 |
| 待确认 | 连续满足达 `entry_ms` 或中途退出 | 达标时回溯起点，提前退出则只保留未确认记录 |
| 已越限 | 进入恢复带 | 暂存恢复起点，继续保留未结算分段 |
| 待恢复 | 连续回带达 `recovery_ms` | 截止于恢复起点，确认段不算违规。零时长立即恢复 |
| 待恢复 | 确认前再次离开恢复带 | 取消恢复，延续原事件，按实际偏差积分 |
| 任意活动状态 | 缺测或计量边界变化 | 在最后可证边界封存，标记缺段或归属变化，恢复后重新确认 |

账期切换只拆分明细，保持原事件身份和确认计时。跨界后才能确认或恢复的上期明细先标暂计，具备证据后形成可追溯的结转版本。发生次数按起点归属，跨期延续数另列。

按条款保留各自命中明细，全场违规总时长取相同责任边界下各违规区间的并集，实际发电量在并集上按同一计量边界只积分一次。合同未明确并罚或择一顺序时，费用仅展示分项试算，合计待复核。

**计量边界。** 电表两端读数须同表、同倍率、同方向且质量有效。更换、回绕或复位必须有边界读数与核准换算依据。不能取得月界读数时不得按时长平摊电表差冒充实测。允许的功率积分另标估算。实际发电量、偏差电量、带外电量、条款考核电量分别保存，不能相互代用。

## 8.4 规则执行与考核边界

表单只允许选择内置策略、变量和比较条件。配置由强类型条件组及叶节点组成，服务端转换为受限 JSON Logic。只接受已登记变量、有类型常量、比较和布尔组合。

按锁定库的注册表编译并检查返回布尔类型，不支持的操作拒绝发布。深度最多 8，叶节点最多 64，禁止脚本和用户函数。先判断适用范围，再核验豁免证据，随后校验必需输入和执行条件。缺值不得经隐式类型转换成为零。保存每个判项、阈值和命中依据。

结论分不适用、免考核、数据不足、待复核、合格、不合格。待批豁免保留技术原判并单列。合格率区分事件数、点数和有效时长，按条款记录分母与排除项，零分母显示不可计算。

费用策略按地区、条款和版本内置，金额十进制定点、按条款规定的结算层次舍入。系数、单价、限额或适用依据缺失时保留技术结论，不估为零。EE 只输出估算金额与币种，不签发正式结算结果。

<p class="table-caption">表 8-3 依据与适用示例</p>

| 依据 | 评价层级 | 执行限制 |
| --- | --- | --- |
| [国能发监管规〔2021〕60号](https://zfxxgk.nea.gov.cn/2021-12/21/c_1310391369.htm) | 并网主体 | 作为区域细则适用背景，不直接生成全国统一罚则 |
| [华东区域实施细则](https://hdj.nea.gov.cn/xxgk/fdzdgknr/gfxwj/hdnyjgfxwj/202512/P020251219375918496034.pdf#page=43) 第十条及附件 | 风场 AGC | 速率抽查与日常精度分开，风电基本速率每分钟额定功率的 10% 仅用于该版本适用的抽查场景 |
| [华中区域实施细则](https://hzj.nea.gov.cn/xxgk/zcfg/202508/P020250822572692679191.pdf#page=37) 第三十一条 | 风电机组 | 频率、电压适应性与穿越能力需专项证据，不据此判单机日常 AGC 违约 |
| 项目合同或内部基准 | 约定对象 | 未绑定已核验条款只给工程分析，不认定违约 |

以上依据不自动启用。逐项核验现行版本、辖区、并网日期和省级补充条款。AGC、AVC 分别选有功和无功或电压目标。一次调频按频差越死区、响应方向、贡献电量评价，惯量响应需有效频率变化率及相应采样，快速调压需电压扰动和无功反馈。缺专项算法或证据时禁用对应条款，不能沿用阶跃模板代判。

**条件执行示例。** 合同若明确规定调节时间不超过 15 秒，则叶节点引用已登记的 `settling_time_s`，比较符选择小于等于，右值为数值 15。

适配器生成内部表达式 `{"<=":[{"var":"settling_time_s"},15]}`。15 秒合格，15.001 秒不合格，缺测停止本项求值。

明确观测超时按算法失败标志判定，不将失败混同缺测。组合由条件组明确全部或任一满足，编译时逐个核对注册操作符。禁止从浏览器直接提交表达式。判定和逐项解释必须使用同一份已归一数据。

**证据与归属。** 组内只有部分设备处于允许状态时，记录被冻结的参与成员、受限成员和不可用容量。不得因剔除掉队设备而改变合同分母。

全场以并网点计量为准，不把机组求和当作并网点，单机依据本机目标。运行试验必须有可核实的对象、时间与试验标识才能标记，试验标签本身不授予豁免。

周期证据迟到时保留原始事件并新增复核关联。无法证明为生产或试验的时段标为待复核。

### 8.4.1 条件求值与结果合并

规则由适用依据、算法版本和条件树组成。每个算法登记输入角色、可用变量、单位、有效范围、必填参数及支持的计价策略。配置侧按登记项组装表单，EE 加载时独立校验。算法负责时序与数值计算，python-jsonlogic 仅在类型和质量校验通过后计算布尔条件。禁止通过规则树访问未登记路径、读取文件、发起网络请求或动态计算费用。

1. 范围或有效期明确不匹配时返回 `NOT_APPLICABLE`。无法核实对象或依据时返回 INCOMPLETE。工程基准只评价工程表现，不推导违约。
2. 已核准豁免且证据覆盖当前对象和区间时，有效结论为 EXEMPT。待批、证据冲突或责任未明为 `REVIEW_PENDING`。技术原判与豁免证据分别保存，豁免不填充技术缺项。
3. 条件组 mode 限 ALL、ANY，禁止空组。叶节点 comparison 限 EQ、NE、LT、LE、GT、GE，文本与布尔只允许等值或不等值。所有必需输入先做完整性校验，缺证为 INCOMPLETE，不用逻辑短路掩盖。指标明确定义的超时失败按失败处理。ALL 要求全部满足，ANY 要求至少一项满足。按根节点输出 PASS 或 FAIL，保留每条叶节点的结果。
4. 工程事件合格率的分母仅含 PASS 和 FAIL，分子仅含 PASS。按时长统计时对同一评价对象和同一规则的有效时间区间去重。单列其余四类的数量和时长，条款另定分母时另列对应口径。禁止将各机组合格率直接平均代替全场合格率。

## 8.5 可重复分析与试验关联

在线和历史均要求周期、请求、命令明确，试验编号和轮次成对存在或同时缺省。历史按请求、命令和信号唯一关联 output、dispatch，以 output 的试验归属为准。派发可省略周期及试验字段，任何显式冲突均使归属不可用，保留原始评价。

历史查询冻结样本范围、等级、质量、来源配置、规则、软件版本和时间口径。计量点不足以还原中间变量。记录当前发布版本，同版本复现，异版本先试算对比，按原序流入同一内核。以 EM 试验、周期、请求和命令标识关联采集、运算、提交、Commander 发出、实际反馈。不同钟域保留各自时刻和同步不确定度，无法比较时不算链路时延。

**宽窗历史试算。** 阶跃跟踪的只读试算按原请求范围分段。某片段首个实测样本晚于基线起点允许的最迟时刻时，保留前驱缺失记录，按在线规则逐个核验片段内的阶跃，并继续检查后续片段。只返回有真实相邻目标、完整基线和观察证据且通过原有校验的事件。控制归属仍须独立核验。禁止补造前值、移动请求边界或放宽水位与质量要求。

**覆盖与回执。** 缺前驱的片段不计入完成数。存在可返回事件或其他完整片段时，操作状态为 `PARTIAL`，通过 `GetOperation` 返回试算摘要。

没有可验证事件且没有完整片段时，操作状态为 `FAILED`。原因记录首个缺证片段的序号、对象、范围、`MISSING_PREDECESSOR`、首样本时刻及允许上限。

缺证不能证明零事件。试算不写入或删除评价事实，不推进在线覆盖。持久化复算遇到缺证片段立即停止，保留该片段原有事实。连续积分仍要求完整前态链。

按机型、风速、初始功率、桨距角和方向分层。记录样本量、剔除原因及线性插值分位数 P50、P90、P95、P99。同工况比较基准期和观察期。

仅对完整特征向量执行标准化及 KMeans，常量列剔除，簇数不超过不同向量数，保存中心和种子。样本不足只列明细。参数比较先排除违反硬约束的试验，再按指定指标排序，展示重复次数与离散性，不自动写回 EM。

**评价参数契约。** BasisOptions.category 限 national、regional、contract、internal。

必须登记发布机构、地区、对象、版本、条款、原文定位和生效区间，外部依据须经授权人员对照正式发布原件签审。未核实、术语不匹配、适用范围交叉冲突或版本缺失的规则不得出具正式考核结论。内部试算独立批次，禁止冒充法定口径。

RuleOptions.settlement 为可选结算参数，启用计费时必填。boundary 指向已校准的计量角色，方向 import 或 export；

cycle 为 day、month 或 contract，按 TaskOptions.period_zone 当地日历切分，再转 UTC，跨价段和版本边界拆段。

价格按 currency 最小货币单位的百万分之一每 kWh 存为整数，费率窗左闭右开，不得重叠，缺价只出电量和缺价标志。`pricing_strategy` 取 energy、fixed 或 tiered，分档下界严格递增，从零起，按档内增量计价。

先判工况与质量，再计算响应延迟、达标时间、偏差与持续超限，达到 `violation_ms` 确认，连续恢复 `recovery_ms` 后闭合，缺样中断连续性。

豁免单列命中理由和证据，不删事件。按账期汇总后封顶，十进制定点、半偶舍入到最小货币单位，禁止跨币种合计。证据项、最低覆盖率、允许缺口、账期边界和价格快照随批次固化。禁止在线修改已用条款。

**EE Results DB 物理结构。** SQLite 独占结果卷，WAL 和 FULL 同步。`ee_event` 保存正式事件，`ee_coverage` 保存时段、查询状态和连续前态，`ee_revision` 保存旧版证据。

`ee_operation` 记录操作。有效实测与理论样本数分列。UTC 微秒存储时标，算法和配置分别保留摘要。

```sql
CREATE TABLE ee_event(
 id TEXT PRIMARY KEY, batch_id TEXT NOT NULL, task_id TEXT NOT NULL, farm_id TEXT NOT NULL,
 object_id TEXT NOT NULL, target_scope TEXT NOT NULL, rule_id TEXT NOT NULL, basis_version TEXT NOT NULL,
 algorithm_id TEXT NOT NULL, algorithm_hash TEXT NOT NULL, config_hash TEXT NOT NULL,
 start_us INTEGER NOT NULL, end_us INTEGER NOT NULL CHECK(end_us>start_us), event_key TEXT NOT NULL UNIQUE,
 event_type TEXT NOT NULL, original TEXT NOT NULL, trial_id TEXT, sample_count INTEGER NOT NULL CHECK(sample_count>=0),
 expected_count INTEGER, source TEXT NOT NULL CHECK(source IN ('ONLINE','REPLAY')), computed_at INTEGER NOT NULL,
 quality TEXT NOT NULL, result TEXT NOT NULL CHECK(json_valid(result))
) STRICT;
CREATE INDEX ee_lookup ON ee_event(farm_id,object_id,start_us,id);
CREATE INDEX ee_task ON ee_event(farm_id,task_id,object_id,start_us);
CREATE TABLE ee_operation(actor TEXT NOT NULL,farm_id TEXT NOT NULL,method TEXT NOT NULL,request_id TEXT NOT NULL,
 digest TEXT NOT NULL,reply BLOB NOT NULL,at_ms INTEGER NOT NULL,id TEXT UNIQUE,state TEXT,revision TEXT,
 PRIMARY KEY(actor,farm_id,method,request_id)) STRICT;
CREATE INDEX ee_wait ON ee_operation(state,at_ms);

CREATE TABLE ee_coverage(
 farm TEXT NOT NULL, scope TEXT NOT NULL, task TEXT NOT NULL, target TEXT NOT NULL,
 binding_hash TEXT NOT NULL, first INTEGER NOT NULL, last INTEGER NOT NULL CHECK(last>first),
 status TEXT NOT NULL, events INTEGER, samples INTEGER NOT NULL, pending INTEGER NOT NULL,
 reason TEXT NOT NULL, checked INTEGER NOT NULL, retry INTEGER NOT NULL, revision INTEGER NOT NULL,
 fingerprint TEXT NOT NULL, state BLOB, algorithm TEXT NOT NULL, violation REAL NOT NULL, energy REAL NOT NULL,
 PRIMARY KEY(farm,task,target,binding_hash,first)
) STRICT;
CREATE INDEX ee_due ON ee_coverage(task,target,binding_hash,retry);
CREATE TABLE ee_revision(
 farm TEXT NOT NULL,task TEXT NOT NULL,target TEXT NOT NULL,binding_hash TEXT NOT NULL,
 first INTEGER NOT NULL, revision INTEGER NOT NULL, evidence TEXT NOT NULL,
 PRIMARY KEY(farm,task,target,binding_hash,first,revision)
) STRICT;
```

**结果库初始化。** 配置 Storage 只读凭据、规则和测量绑定。仅空库初始化，非空库核验完整结构和完整性，结构不一致即停止，不自动迁移或改写。

## 8.6 运行状态与故障恢复

<p class="table-caption">表 8-4 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 加载规则、水位、检查点和冻结任务，在线与重算独立建上下文。 |
| 正常运行 | 按事件时刻归窗，核验单位、质量和必要输入，业务不合格照常存档。 |
| 依赖异常与恢复 | 缺数据标明窗口与原因，恢复后仅在证据完备时重算。 |
| 过载与限流 | 在线先行，限制重算并发、批量和读取量，超限暂停重算。 |
| 停止与中断 | 先停领新窗口，结果可验证后保存检查点，未完窗口留待重算。 |
| 重启与重放 | 同键去重，迟到数据按同版本修订并保留旧证据，禁止倒拨在线水位。 |
| 配置切换 | 按原规则与原任务重算，规则切换不重解释旧数据。 |
| 观测与人工处置 | 报告迟到量、缺失字段、窗口和结果差异，冲突交人工核对。 |
| 故障验证 | 把旧记录插入已封窗之后，检查在线水位、历史修订和重复重算结果。 |

**实现取舍。** 复用同一业务计算入口，删除在线与历史重复转换，禁止将业务评价不合格直接映射为软件故障。

**在线起点与事件覆盖。** 阶跃跟踪首次扫描从当前启动分钟起点与策略生效时刻的较晚者开始，有既有覆盖时按原断点推进。读取候选窗口外所需的基线、前驱、观察和允许迟到区间，禁止用未来数据填补缺失。连续积分任务沿用原始起点与前态链。

**分段与单事件。** 分钟覆盖质量和独立事件有效性分别判定。分段早期缺测、无前驱、区间外坏点或尾部水位不足不能抹掉同段中具有完整独立证据的阶跃。

仅以相邻有效原始目标识别阶跃，再对该事件完整区间执行与历史复算相同的质量、时序和窗口校验。缺失区段保持未完成并重查，不得因部分事件可发布而声明整段完成。缺证据不删除旧事实，只有同段完整重算才可整体替换。

## 8.7 观察窗口与迟到数据

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
A["按对象、绑定和规则确定窗口"] --> B{"已到水位且有充分覆盖？"}
 B -->|否| C["保留缺口与待补查区间"]
 C --> D["按设备和窗口退避补查"]
 D --> B
 B -->|是| E["按实测时标评价"]
 E --> F["核对历史、事件身份和结果"]
 F --> G["保留证据与复核关联"]
```

<p class="figure-caption">图 8-1 观察窗口与迟到数据</p>

<p class="table-caption">表 8-5 观察窗口与迟到数据</p>

| 观察 | 允许结论 | 禁止推断 |
| --- | --- | --- |
| 源中存在触发条件，在线无对应事件 | 登记事件缺口 | 仅对已有事件复算后宣称完整 |
| 样本少于理论点数 | 按实际间隔、覆盖和边界判定 | 以固定数量替代完整性校验 |
| 历史数据迟到 | 补查并在满足条件时复算 | 插值伪造实测样本 |
| 查询超时或依赖不可达 | 保留故障及重试状态 | 用零值代替业务结果 |

# 9. 配置设计

## 9.1 Service 配置

<p class="table-caption">表 9-1 服务运行参数</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `kafka_delivery_id` | 任务 | 同场业务历史分发 ID，只核对 Storage 来源和点表 | 必填 | 变更重启 |
| `SERVICE_ID`、`CONFIGURATION_ENDPOINT` | 容器 | 服务标识、有效地址 | 必填 | 启动 |
| `queue_limit` | 实例 | 正整数，批 | 4096 | 重启 |
| `late_ms` | 任务 | 非负整数，毫秒 | 500 | 新窗口 |
| `result_path` | 实例 | 独占卷内绝对路径 | /var/lib/windhub/ee/results.db | 重启 |

## 9.2 业务配置

<p class="table-caption">表 9-2 业务及操作约束</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `effective_from_ms` | 依据版本 | UTC 毫秒，早于截止 | 必填 | 按事件时间 |
| `hold_ms` | 响应规则 | 正整数，毫秒 | 20000 | 新窗口 |
| `entry_ms` | 越限条款 | 非负整数，毫秒 | 条款必填 | 新窗口 |
| persist | 操作 | 布尔值 | true | 提交时 |
| `target_ids` | 操作 | 非空授权对象集合，与 `all_targets` 二选一 | 无隐式全选 | 受理时冻结 |

<p class="table-caption">表 9-3 运行规则的必需绑定</p>

| 配置键 | 类型及单位 | 默认及校验 | 生效范围 |
|---|---|---|---|
| `basis_id`、`clause_id`、`algorithm_id` | 非空标识及版本 | 所有规则必填，工程规则使用内部基准及判项编号，策略须在注册表内 | 规则 |
| `target_scope`、`target_ids` | 场、组或设备与唯一 ID 集合 | 不得隐含全场 | 任务 |
| `signal_bindings` | 角色到业务点、单位及最大间隔 | 无默认，按策略核对完整性 | 任务 |
| `stable_ms`、`pre_ms`、`observe_ms` | 正整数毫秒 | 平稳默认 20000，其他由试验或条款明确 | 阶跃窗口 |
| `step_min`、`hold_band`、`settling_band` | 非负数及单位、参考量 | 幅度须正，绝对与相对量显式区分 | 阶跃规则 |
| thresholds、exemptions | 类型化阈值和豁免条件组 | 条款固定项锁定，豁免默认空 | 判项 |
| `period_zone`、`price_source` | 账期时区、受控价格引用 | 跨期必填时区，缺价格不估费 | 账期 |
| enabled、`start_on_boot` | 布尔值 | 默认均关闭，后者不得突破许可 | 任务 |

## 9.3 配置模型与完整性

Configuration 关联依据、条款、规则、任务和测点映射。外键保证引用存在，装配时沿服务、任务、规则、依据及分发来源核对 `farm_id`，跨场对象拒绝。停用不解除外键，仍有引用时禁止删除依据。历史引用保留不可变快照。解析所有规则、校验角色范围、单位与数据源后一次切换。仅受影响的旧事件在生效切点封存，跨界未完成事件单列。

**从表单到执行。** 在能量管理的运行评价中选择评价规则，先确定依据及版本，再选择适用条款、对象、测点、算法、进入条件、合格条件和豁免条件。

规则与任务草稿保存在 Web 工作库。按项目设定发布后，EE 只从 Configuration 加载正式快照，核对实际生效摘要后才显示已生效。

启用开关映射到任务 enabled，同一规则的不同任务独立启停。无 EM 时允许绑定具备完整目标和反馈的第三方来源，缺单机目标只影响对应单机评价。试算只接受已发布版本。

**参数落位。** 表 9-2 至表 9-4 中的窗口、阈值及积分方式等算法参数写入 RuleOptions.parameters，按名称唯一。

毫秒值必须是可精确表示的非负整数，要求正值的字段另验下限。默认值在生成配置时展开，显式零与缺省分开处理。`replay_mode` 与 `evidence_refs` 属于操作请求，不写入配置表。

SignalBinding 以设备与角色联合定位输入，同一设备同一角色禁止多义映射。

<p class="table-caption">表 9-4 策略参数与发布约束</p>

| 用途 | 参数 | 校验与生效 |
| --- | --- | --- |
| 风稳 | `wind_min`、`wind_max`、`ti_max`、`trend_max` | 风速上下限用 m/s，下限须高于有效测量下限。湍流度无量纲，趋势用 m/s²，二者上限非负 |
| 响应 | `noise_band`、`settling_ms`、`tail_ms` | 噪声带与被测量同单位，两个时长须正且不超过 `observe_ms` |
| 连续偏差 | `upper_band`、`lower_band`、`recovery_band`、`recovery_ms` | 两侧容差均取非负幅值，恢复带包含于允许带，恢复时长可为零。带边界取等时按登记比较符处理，触发与恢复不能同时成立 |
| 积分 | `integration_mode` | HOLD 按前值保持，LINEAR 按线性插值。仅适用于有效连续区间，不跨缺口 |
| 计价 | `pricing_strategy`、`price_source` | 分别取自 RuleOptions 和 TaskOptions。按策略登记价格单位、币种和舍入层级，不接受公式文本 |

**生效与回退。** 以风场、`document_key`、条款号、对象和评价用途核对版本间重复覆盖，不同条款允许并行。相邻版本在左闭右开边界切换，迟到样本按事件时间选择可用快照。

晚发布不得改写已封存结果，追溯修正走重算。全局摘要不变返回 `RELOAD_UNCHANGED`。全局摘要变化而本任务语义未变时返回 `RELOAD_APPLIED` 并保持窗口，保留事件起始摘要和切换记录。

监听地址、端口、结果卷、队列容量、消费源或订阅拓扑改变返回 `RELOAD_RESTART_REQUIRED`。校验或资源准备失败返回 `RELOAD_FAILED`。后两者保留旧摘要、订阅和窗口，禁止部分切换。

# 10. 测试与验收

**历史前驱复验。** 使用相同实测样本对比事件窗与左端缺前驱的宽窗。核对事件时刻、指标、样本数及结论一致，宽窗仅返回部分覆盖。再检查跨分钟后续完整片段、事件基线不足、持久化拒绝及旧事实保留。分页异常、历史服务中断和坏质量不得作为前驱缺失处理。

**采样统计复验。** 依次输入 100、98、65、135、102、100 ms 六个实测间隔，业务上限设为 135 ms。

其余条件满足时应正常评价，样本数为 7，中位数为 100 ms，最大值与第 99 百分位数均为 135 ms。再将一个间隔调整至超过上限，验证缺口拦截。核对在线、试算、持久化结果及跨分钟恢复后的统计一致性。

**联合功能验证。** 逐个回放已知触发事件，分别核对在线与历史判定不一致、全投入窗口不完整两类反例。固定源水位、规则版本及业务窗口，保留前驱与尾部覆盖证据。按实测间隔判断完整性，禁止用固定点数或补点替代。

## 10.1 测试范围与环境

记录源码、镜像、依赖锁、配置摘要、时区、时钟偏差及资源上限。启动独立 Configuration、Collector、NATS、Sink、Kafka、Storage、EE，按场景加入 EM、Commander 或第三方采集源。

单元可用确定性输入，正式全链遵循 `NO_MOCK_FULL_CHAIN`。原始库和 deploy 库只核对摘要，一律以独立卷及一次性副本执行破坏性用例。

## 10.2 用例测试与验收

**确定性验算向量。** 以下为 TC-01 至 TC-05 的输入与独立判据，测试参数仅用于对应工况。所有时间均为相对起点的实际时长，月界用指定账期时区。

<p class="table-caption">表 10-1 边界、故障与统计验算</p>

| 归属 | 输入及动作 | 唯一预期 |
| --- | --- | --- |
| TC-01 | 同一依据下同一条款的两个版本在零点相接，另一次让旧版多覆盖 1 ms | 零点只命中新版。重叠候选整体拒绝，活动摘要不变 |
| TC-01 | 其他模块配置改变，随后分别修改 `queue_limit`、提交非法单位 | 依次返回 APPLIED、`RESTART_REQUIRED`、FAILED 对应的 Common 枚举，仅首次更新生效摘要，原窗口保持 |
| TC-02 | 10 Hz、连续风稳、阶跃保持 20.0 s 与 20.1 s，均使用默认门槛 | 前者不入选，后者入选，起点均为指令变化时刻 |
| TC-02 | 目标从 1200 降到 1000 kW，实测基线 1200 kW，第 2、6 秒首次达到 1180、1020 kW，最低 990 kW | 上升时间 4 s，超调 5%，方向为降功率 |
| TC-02 | 相同无响应输入，一组完整，一组丢失必需反馈且间隔超过 `max_gap_ms` | 在要求限时响应的规则下分别为 FAIL 与 INCOMPLETE，均不伪造到达时间 |
| TC-03 | 目标 10 MW，实测恒为 12 MW，正容差 1 MW，从月末 23 时 50 分持续到次月 0 时 20 分，无缺口，允许功率积分 | 实际电量估算分别为 2 和 4 MWh，正偏差共 1 MWh，带外共 0.5 MWh，违规时长分别 600 和 1200 秒，事件只计一次 |
| TC-03 | 同一计量边界连续两条款分别命中第 0 至 20 分钟、第 10 至 30 分钟，恒定 12 MW | 并集 30 分钟、实际电量估算 6 MWh，分项各 20 分钟，不按 40 分钟计全场 |
| TC-03 | 触发需 3 s、恢复需 2 s。第 0 秒越界，第 5 秒回带，第 6 秒再越界，第 9 秒起持续回带 | 第 3 秒确认，第 11 秒结清，违规区间为起点至第 9 秒，不含第 9 秒，未拆成两次 |
| TC-04 | 同一批次启动回执丢失，以原启动请求 ID 查证后再提交相同请求 | 仅一个批次。不同载荷复用原 ID 被拒，在线覆盖进度不变 |
| TC-04 | 两个对象各有 1 次合格，第一个另有 2 次不合格，第二个另有 1 次缺证 | 合并事件合格率为 50%，缺证数 1，不作为场级跟踪合格率 |
| TC-05 | 两次同号删除与一次不同载荷冲突，跨场回读并尝试取消 | 同号同载荷只执行一次，冲突和越权均拒绝，范围外结果不变 |

### 10.2.1 TC-01 发布评价依据与任务

<p class="table-caption">表 10-2 发布评价依据与任务的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-01-S01 | 相邻规则区间交界前后各触发一次 | 各事件只绑定一个版本，旧事件快照保持不变 | 事件时标与依据摘要 |
| UC-01-S02 | 同一范围版本重叠或绑定单位不兼容 | 整批拒绝，活动快照不变 | 冲突字段及前后摘要 |
| UC-01-S03 | 消除重叠并校正单位后加载 | 新事件使用纠正版本，失败记录仍可查 | 加载回执与事件引用 |

### 10.2.2 TC-02 识别自然阶跃与试验响应

<p class="table-caption">表 10-3 识别自然阶跃与试验响应的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-02-S01 | 阶跃保持与风稳同时达到 20 秒，再延长一个采样间隔 | 边界不入选，超过后按全场和各机组分别评价，完整观察无响应判超时 | 基线与逐对象窗口 |
| UC-02-S02 | 单台反馈缺样或风速质量失效 | 受影响指标不可判，不将缺样计作超时 | 质量标识与原因 |
| UC-02-S03 | 质量恢复后重新形成完整连续窗口 | 只用新窗口评价，不跨缺口拼接 | 窗口起止与样本数 |

### 10.2.3 TC-03 连续跟踪与考核

<p class="table-caption">表 10-4 连续跟踪与考核的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-03-S01 | 两条款同时命中跨月连续超限 | 同一事件跨月分摊守恒，重叠时长去重 | 分段电量与月汇总 |
| UC-03-S02 | 移除单价或部分计量 | 保留区间，缺失项及依赖值为空，不填零 | 缺证原因与已知指标 |
| UC-03-S03 | 补齐计量和单价后依法定或合同口径重算 | 生成新批次，原缺证结果保留，汇总不重复 | 批次差异与汇总 |

### 10.2.4 TC-04 历史重算与性能比较

<p class="table-caption">表 10-5 历史重算与性能比较的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-04-S01 | 相同版本和输入分别重算两次 | 指标一致，在线游标不动 | 输入摘要与批次 |
| UC-04-S02 | 中断 Storage 或移除关键控制证据 | 摘要仍可读，缺证范围禁止完整复算 | 覆盖检查和拒绝原因 |
| UC-04-S03 | 恢复覆盖后提交新批次 | 先试算验证无写入，再覆盖范围内记录，核对差异与范围外不变 | 新旧批次及游标 |

### 10.2.5 TC-05 查询评价与按范围删除

<p class="table-caption">表 10-6 查询评价与按范围删除的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-05-S01 | 同任务两个机组，仅删除其一的指定区间 | 左端命中、右端排除，其余对象与历史样本不变 | 删除前后结果及操作计数 |
| UC-05-S02 | 重算、删除交错排队，尝试越权及重用请求号 | 按序执行、重复无副作用，拒绝越权和异载荷 | 队列、授权和审计 |
| UC-05-S03 | 中断后恢复，取消运行和排队操作 | 不重复已提交片段，未提交片段原样保留 | 进度和逐项对账 |

## 10.3 非功能验收与能力探索

<p class="table-caption">表 10-7 独立非功能用例</p>

| 编号 | 动作 | 验收条件 |
| --- | --- | --- |
| TC-06 | 固定资源记录基线，逐级增加对象与请求并测队列峰值 | 30 台设备各 10 个业务点、10 Hz 连续 10 分钟，无源缺口时输入计数守恒，队列不溢出，记录从观察窗闭合到结果提交的 P99 时延。该负载用作初始探索工况，验收上限按第 10.3 节实测确定 |
| TC-07 | 终止进程并制造断线，在已提交与未提交边界恢复 | 已提交事件重启零重复，未证实连续的区间零跨段判定，Storage 离线时登记待补查区间 |
| TC-08 | 撤销权限、伪造跨场请求并检查所有下游副作用 | 只读数据源，未授权对象零泄露，所有 EE 路径向 Commander 和 EM 发送的控制请求数为零 |
| TC-09 | 按请求标识对照入口、存储与查询结果 | 每次判定可回溯到事件、规则与算法版本、来源、质量和实际生效配置，缺项不得生成确定结论 |

按第 1.3 节负载起步，每级增加初始负载的 25%，最多五级，出现错误、数据丢失、持续积压或资源超限即停止升载。每级从同一初始状态重复三次，保留原始样本、吞吐、P95/P99 延迟、丢弃数和资源峰值。记录首个失败负载与恢复时间。探索峰值不能充当承诺容量。

**TC-07 故障注入。** 延迟 Storage 落库，在查询中断、结果事务提交前后和跨段观察时终止进程。恢复后核对覆盖连续性、事件唯一性、修订、质量及连续计量。永久缺口禁止判作无事件。

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-8 需求与场景覆盖</p>

| 原始及功能需求 | 业务规则与异常 | 完整分支 | 测试 | 判定证据 |
| --- | --- | --- | --- | --- |
| UR-01、FR-01 | BR-01、UR-01-E01 | UC-01-S01 至 S03 | TC-01 | 各任务生效范围与依据版本 |
| UR-02、FR-02 | BR-02、UR-02-E01 | UC-02-S01 至 S03 | TC-02 | 阶跃、观测窗口、可用指标与失败原因 |
| UR-03、FR-03 | BR-03、UR-03-E01 | UC-03-S01 至 S03 | TC-03 | 时段、实际电量、偏差电量与预计费用 |
| UR-04、FR-04 | BR-04、UR-04-E01 | UC-04-S01 至 S03 | TC-04 | 重算进度、指标、差异与工况分层统计 |
| UR-05、FR-05 | BR-05、UR-05-E01 | UC-05-S01 至 S03 | TC-05 | 结果详情、操作进度和影响条数 |
| 全部 UR 的 PR/RR/SR/CR 各 01 | 依次对应性能、可靠性、安全、横切 | 全部用例相关路径 | TC-06 至 TC-09，依次对应 | 负载、恢复、权限和关联记录 |

## 10.5 验收结果与证据要求

逐场景登记可执行测试标识、输入、独立预期、实际观测、日志和裁决。任何跨场泄露、未授权写入或未证明即报告成功均判失败。未执行与被阻塞单列，正式结果仅进入独立验收报告。

## 10.6 事件延迟与缺口

**延迟和缺口。** 以绑定目标、事件时间和所需上下文确定可评价范围。尾端水位未到保持等待并安排补算。窗口内首尾缺口、相邻采样超限、坏质量和查询失败分别留因，不得映射为完整无事件。连续评价依赖前段状态，补算改变前段时重新核对依赖窗口。在线与历史读取同一输入集合后比对覆盖、事件边界和评价详情。

## 10.7 窗口完整性

逐代次、设备、事件身份和窗口边界对照在线与回放。空窗口须记录输入覆盖、触发条件、方向及截断原因，不得作为通过或凭空补事件。TRUNCATED 和 `DIRECTION_CONFLICT` 分列，不用多次查询累计评价数量。

## 10.8 迟到历史与事件核账

用同一规则、绑定版本和完整观察窗口比对在线与历史事件。区分首段缺失、内部缺采、尾段水位未到和查询不可用。补齐数据后按既有退避复读并核对事件键、有效引用、样本数、窗口和判定，保留原修订轨迹。重启与规则切换不得沿用不同身份的水位。不可将应评窗口之外的预滚数据计作窗口内样本。
