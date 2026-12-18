<h1 class="title">EnergyEvaluator 软件设计</h1>

<p class="subtitle">v1_0 · 20261218</p>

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
    - 1.1.5 UR-05 复核事件与查询证据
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
    - 2.2.5 UC-05 复核事件与查询证据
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
- 8. 专题技术设计
  - 8.1 时间、数据等级与来源
  - 8.2 阶跃、工况与响应指标
  - 8.3 连续区间与电量
  - 8.4 规则执行与考核边界
  - 8.5 可重复分析与试验关联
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
    - 10.2.5 TC-05 复核事件与查询证据
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求

# 1. 软件需求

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
| effective_from_ms | 规则版本 | UTC 毫秒，早于截止 | 必填 | 按事件时间 |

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
| Requester | 采集源与 EM |
| Trigger | Message |
| Input | 目标、反馈、工况、来源时标、试验编号 |
| Response | 异步处理，无同步答复 |
| Destination | 事件库 |
| Output | 阶跃、观测窗口、可用指标与失败原因 |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["采集源与 EM"]) --> B{"定位指令变化与前置基线通过？"}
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
| hold_ms | 响应规则 | 正整数，毫秒 | 20000 | 新窗口 |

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
| entry_ms | 越限条款 | 非负整数，毫秒 | 条款必填 | 新窗口 |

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
| Input | 对象、时间区间、规则快照、历史数据版本 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 分析员 |
| Output | 原始及重算指标、差异与工况分层统计 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["授权分析员"]) --> B{"检查授权、历史覆盖与计算预算通过？"}
    B -->|是| C["重放并生成独立计算批次"]
    C --> D[/"原始及重算指标、差异与工况分层统计"/]
    B -->|否| E["拒绝缺证范围，提供可用摘要"]
```

<p class="figure-caption">图 1-4 历史重算与性能比较</p>

#### 1.1.4.3 业务规则

**BR-04**　复算隔离实时状态，结果不可覆盖原记录。

#### 1.1.4.4 关键约束

验收场景为同输入两次重算后移除一段控制证据。要求前两次同版本结果一致，第三次标缺证，实时游标不动。资源与权限约束见 PR-01、SR-01。

#### 1.1.4.5 可配置参数

<p class="table-caption">表 1-11 历史重算与性能比较的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| replay_mode | 批次 | 原版本或指定版本 | 原版本 | 提交时 |

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-12 历史重算与性能比较的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-04-E01 | 业务约束 | Storage 离线或关键控制量已过期 | 拒绝缺证范围，提供可用摘要 | 恢复历史覆盖并提交新批次 | UC-04-S02/S03 |

### 1.1.5 UR-05 复核事件与查询证据

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-13 复核事件与查询证据的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 审核员 |
| Trigger | API |
| Input | 事件编号、对象权限、判定依据、证据引用和意见 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 授权用户 |
| Output | 原判、复核链与有效结论 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["审核员"]) --> B{"核验角色及前次复核标识通过？"}
    B -->|是| C["追加复核结论并按权限查询"]
    C --> D[/"原判、复核链与有效结论"/]
    B -->|否| E["拒绝追加，记录拒绝原因"]
```

<p class="figure-caption">图 1-5 复核事件与查询证据</p>

#### 1.1.5.3 业务规则

**BR-05**　原判不可改写，人工免考核需引用有效证据。

#### 1.1.5.4 关键约束

验收场景为两个用户基于同一前次记录并发提交，另用跨场身份读取。要求只有一次追加，拒绝跨场读取，原判和历史链可回读。资源与权限约束见 PR-01、SR-01。

#### 1.1.5.5 可配置参数

<p class="table-caption">表 1-14 复核事件与查询证据的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| evidence_refs | 人工豁免 | 非空受控证据 ID | 必填 | 复核提交 |

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-15 复核事件与查询证据的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-05-E01 | 业务约束 | 并发复核基准已变化或越权 | 拒绝追加，记录拒绝原因 | 刷新最新复核或重新授权 | UC-05-S02/S03 |

## 1.2 功能需求

<p class="table-caption">表 1-16 业务能力与来源</p>

| 编号 | 行为 | 必须可观察的输出 | 来源 |
| --- | --- | --- | --- |
| FR-01 | 切换不可变规则快照 | 各任务生效范围与依据版本 | UR-01 |
| FR-02 | 逐对象计算响应并分类 | 阶跃、观测窗口、可用指标与失败原因 | UR-02 |
| FR-03 | 累计偏差并结转期间结果 | 时段、实际电量、偏差电量与预计费用 | UR-03 |
| FR-04 | 重放并生成独立计算批次 | 原始及重算指标、差异与工况分层统计 | UR-04 |
| FR-05 | 追加复核结论并按权限查询 | 原判、复核链与有效结论 | UR-05 |

## 1.3 性能需求

**PR-01**　30 台设备各 10 个业务点、10 Hz 连续 10 分钟，无源缺口时输入计数守恒，队列不溢出，记录从观察窗闭合到结果提交的 P99 时延。该负载用作初始探索工况，验收上限按第 10.3 节实测确定。适用于 UR-01 至 UR-05 的相关入口，按第 10.3 节分别验收。

## 1.4 可靠性需求

**RR-01**　已提交事件重启零重复，未证实连续的区间零跨段判定，无 Storage 时在线任务继续。适用于 UR-01 至 UR-05 的相关入口，按第 10.3 节分别验收。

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
| UR-04 | FR-04 | PR-01、RR-01、SR-01、CR-01 | 原始及重算指标、差异与工况分层统计 |
| UR-05 | FR-05 | PR-01、RR-01、SR-01、CR-01 | 原判、复核链与有效结论 |

# 2. 用例视图

## 2.1 系统上下文图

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
    E8["管理客户端"] -->|"F08 任务、查询与复核请求"| P0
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
| F08 | 管理客户端 | 输入 | 任务、查询与复核请求 | 1.0 |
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

采集源与 EM提供目标、反馈、工况、来源时标、试验编号。依 BR-02 处理，结果交付事件库。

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

授权分析员提供对象、时间区间、规则快照、历史数据版本。依 BR-04 处理，结果交付分析员。

<p class="table-caption">表 2-5 历史重算与性能比较的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-04-S01 | 检查授权、历史覆盖与计算预算通过 | 重放并生成独立计算批次，输出原始及重算指标、差异与工况分层统计 | FR-04 |
| UC-04-S02 | Storage 离线或关键控制量已过期 | 拒绝缺证范围，提供可用摘要 | UR-04-E01 |
| UC-04-S03 | 恢复历史覆盖并提交新批次 | 重新检查授权、历史覆盖与计算预算，按新证据处理并保留失败记录 | RR-01 |

### 2.2.5 UC-05 复核事件与查询证据

审核员提供事件编号、对象权限、判定依据、证据引用和意见。依 BR-05 处理，结果交付授权用户。

<p class="table-caption">表 2-6 复核事件与查询证据的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-05-S01 | 核验角色及前次复核标识通过 | 追加复核结论并按权限查询，输出原判、复核链与有效结论 | FR-05 |
| UC-05-S02 | 并发复核基准已变化或越权 | 拒绝追加，记录拒绝原因 | UR-05-E01 |
| UC-05-S03 | 刷新最新复核或重新授权 | 重新核验角色及前次复核标识，按新证据处理并保留失败记录 | RR-01 |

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
    E8["边界流 F08"] -->|"F08 任务、查询与复核请求"| P1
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
| 2.0 计算评价 | 分区事件、指标与判定 | 窗口和计算批次 | 新旧快照隔离 |
| 3.0 登记与查询 | 追加记录及复核，受限分页 | 结果库和检查点 | 读请求绕过计算，按授权对象过滤 |

## 3.2 领域数据模型

<p class="table-caption">表 3-2 实体、标识与一致性</p>

| 实体 | 唯一键 | 核心字段 | 约束 |
| --- | --- | --- | --- |
| 依据及条款 | 依据 ID、版本、条款号 | 发布方、原文地址、地区、日期、责任主体 | 版本不可就地修改 |
| 任务绑定 | 风场、任务、规则版本、对象 | 点集、方向、单位、额定容量、来源 | 组成员按事件开始冻结 |
| 事件 | 风场、对象、规则版本、触发样本 ID、方向 | 起止、基线、工况、状态、缺口、试验 ID | 连续事件以首个越限样本为锚，跨月不改键 |
| 评价结果 | 事件键、计算批次 | 判项、观测值、阈值、原因、证据指纹、配置摘要 | 实时批次由任务、版本及事件键确定，重算引用原记录 |
| 复核 | 结果 ID、复核 ID | 前次 ID、操作者、意见、证据和时间 | 同一前次仅一个后继，首条也做唯一约束 |
| 检查点 | 分区、数据源 | 末样本、未决事件、观测截止、算法摘要 | 与结果同事务，仅作连续性核验 |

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

接入端将观测及授权快照送入分区。查询直达台账。控制执行更新以原始周期和请求归并，晚到证据追加关联，禁止覆盖原判。写入端在单一 SQLite 事务中提交事件、指标及检查点，成功后才更新可见统计。

# 4. 进程视图

## 4.1 模块生命周期状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> STARTING
    STARTING --> WAITING_CONFIG : 引导可用
    STARTING --> FAILED : 引导非法
    WAITING_CONFIG --> READY : 快照和必需资源就绪
    WAITING_CONFIG --> WAITING_CONFIG : 依赖暂不可达
    READY --> DEGRADED : 必需源中断
    DEGRADED --> READY : 校验恢复
    DEGRADED --> FAILED : 存储失效
    DEGRADED --> STOPPING : 终止
    READY --> FAILED : 关键持久化不可用
    STARTING --> STOPPING : 取消
    WAITING_CONFIG --> STOPPING : 取消
    READY --> STOPPING : 终止
    FAILED --> STOPPING : 关闭
    STOPPING --> [*]
```

<p class="figure-caption">图 4-1 进程状态与停机</p>

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

读取 SERVICE_ID 与 CONFIGURATION_ENDPOINT，启动 Common，查询 GetServiceRuntimeConfig。校验规则、结果卷、时钟及订阅能力后报告 READY。无任务允许空闲。等待配置对外为 RUNTIME_STARTING。运行中必需源中断对外为 RUNTIME_DEGRADED，保留查询能力，恢复并核对缺口后回到 RUNTIME_READY。临时依赖故障按 1、2、4 秒退避至 30 秒上限。

### 4.2.2 退出流程

收到终止信号立即取消等待、拒绝新写、关闭订阅、限时排空并提交已完成事务。超过 30 秒结束等待，恢复时核对未完成意图。FAILED 经关闭和修复后重新启动。

## 4.3 运行时执行单元与任务映射

<p class="table-caption">表 4-1 任务与执行上下文</p>

| 任务 | 执行单元 | 资源与职责 | 退出条件 |
| --- | --- | --- | --- |
| 输入归一 | 异步 I/O | 分离实时订阅、控制流与历史分页 | 取消订阅并释放连接 |
| 判定 | 分区串行计算，批分析独立工作进程 | 单一分区独占窗口，批分析只读副本 | 持久化未决区间，取消未开始批次 |
| 台账 | 单写者与短只读事务 | SQLite WAL、FULL 同步、外键启用 | 完成提交或回滚后关闭 |

## 4.4 并发、同步与调度

按风场、对象、规则版本分区，单分区按事件时间排序。实时优先，历史重算独立只读分页，在分区队列达到八成时让出。达到高水位即暂停拉取并维持组心跳，队列释放后续读。不可反压的 Watch 溢出产生缺口，停止跨缺口计算。禁止阻塞生产者。单进程内使用有界队列。外部取消只停止尚未发出的工作，已提交的副作用按原标识对账。

## 4.5 资源管理与故障恢复

Kafka 禁止自动提交。每分区按顺序处理，所有受影响窗口的状态及结果落库后才提交下一位点。分区撤销时冻结输入并只提交连续完成前缀。恢复以持久检查点核对 Broker 位点，重复投递按来源和样本身份幂等，发现跳读则从可用位置重读。首次启动显式记录起算点，不能据此认定此前整期达标。消息保留期外的缺段只能由同口径历史补证。批量交付存在延迟，时域指标使用事件时间，另行报告交付延时，不将 EE 用作实时安全联锁。

结果、事件状态与处理位置同一事务提交。恢复时校验来源身份和时间连续性，Kafka 位点超出保留范围时禁止静默跳至最新，未证明连续时关闭旧窗口并标缺口。磁盘满则停止接受计算，禁止降为内存成功。记录队列峰值、失败原因、最早未完成时间、磁盘余量及恢复耗时。

# 5. 开发视图

## 5.1 工程目录结构

Python 3.12。模块根目录为 `src/energy_evaluator/`。入口 `main.py` 组装依赖和信号处理。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 源码责任与测试</p>

| 相对目录 | 职责 | 验证层 |
| --- | --- | --- |
| domain/entities、domain/services | 实体约束、状态迁移、纯业务判断 | 单元与边界向量 |
| application/use_cases、application/ports | 用例编排及能力接口 | 用例与端口契约 |
| infrastructure/adapters/inbound | 接入、解码及鉴权 | 真实协议集成 |
| infrastructure/adapters/outbound | RPC、文件与数据库适配 | 事务与故障恢复 |
| 入口与装配 | 依赖注入、资源释放 | 容器启停 |

## 5.3 静态依赖方向与端口实现

应用依赖领域。入站适配器调用用例，出站适配器实现应用层端口。领域不导入数据库驱动、生成的协议类或传输框架。只有入口选择具体实现。

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-2 逻辑过程到实现</p>

| 过程 | 运行任务 | 实现入口 |
| --- | --- | --- |
| 1.0 | 输入归一 | application/use_cases/energy_evaluator_ingest.py |
| 2.0 | 判定 | application/use_cases/energy_evaluator_evaluate.py |
| 3.0 | 台账 | application/use_cases/energy_evaluator_ledger.py |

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

EE 容器经管理网访问 Configuration、Kafka、可选 EM 和 Storage。对外只开放受认证 gRPC。只读订阅限定到已绑定风场和任务。第三方 DCEMS 通过采集链提供目标与反馈，缺少内部周期时不生成 EM 时延。独占 /var/lib/windhub/ee 卷，禁止挂载现场凭据和部署原库。

## 6.2 配置、资源和故障域

每个逻辑服务在同一部署域只允许一个运行实例。卷只挂载给所属服务，迁移前隔离旧实例，校验一致性备份。禁止多主挂载 SQLite。限制 CPU、内存和磁盘，管理流量与设备写通道隔离。部署成功保持停止，显式启动后使用计划中的重启策略，默认为 always。

依赖锁定到 Python 3.12 可安装且通过兼容向量与许可证审查的版本。库升级必须重放旧条件、空值、边界和恢复样例。不能复现的历史算法标记不可重算。

# 7. 对外接口与通信契约

## 7.1 接口分类与责任

入站为 windhub.energy_evaluator.v1.EnergyEvaluatorService 及 CommonService。出站只读 GetServiceRuntimeConfig、独立消费组订阅的 Sink Kafka JSON v3 设备批次（仅 business）、EM Watch 与 Storage.QuerySamples。每个 Watch 独立建流。energy_manager.device_control 解包 EnergyControlObservation，energy_manager.control_execution 解包 CommandExecutionUpdate。全场统计可选订阅 energy_manager.farm_statistics。

## 7.2 专用接口契约

<p class="table-caption">表 7-1 专用一元 RPC</p>

| 方法 | 必需输入 | 成功响应 | 失败条件 |
| --- | --- | --- | --- |
| ListEvents | 风场、对象集、起止、页大小，可带游标及状态过滤 | 快照范围、事件摘要列表、下一游标 | 游标与过滤不符 |
| GetEvent | 风场、结果 ID | 指标、工况、复核链、证据清单及回放能力 | 对象失权或不存在 |
| GetStatistics | 风场、区间、分组、指标、批次 | 分子、分母、缺证、豁免数与趋势 | 口径不兼容 |
| StartReplay | 请求 ID、对象与区间、规则版本、输入清单 | 批次 ID、受理状态 | 关键输入不可得 |
| GetReplay | 风场、批次 ID 或原重算请求 ID | 排队、运行、完成、部分完成或失败及缺段 | 批次不存在 |
| ReviewEvent | 请求 ID、结果 ID、意见、结论、依据，首次省略前次复核 ID，其后必填 | 追加记录 ID 和有效结论 | 基准冲突或证据不足 |
| SetTaskState | 请求 ID、任务 ID、启停意图 | 实际状态、拒绝原因、时刻 | 无许可、服务未就绪 |
| GetTaskState | 风场、任务 ID | 配置许可、当前意图、依赖、处理水位与缺口 | 任务不存在 |

专用请求均携带风场 ID，身份来自受信通道。标识为非空字符串，时间采用 UTC Timestamp，区间左闭右开。页大小 1 至 500，默认 100，游标绑定身份、快照和过滤。变更按身份、风场、方法、请求 ID 唯一，同内容返回既有结果，异内容拒绝。客户端取消等待不取消已受理批次。启动回执丢失时，GetReplay 按同一身份、风场和原 StartReplay 请求 ID 查证，响应中的 key 返回实际批次 ID。未查得时保留待核对状态，不用新标识重发。TaskAction.start 缺失时拒绝请求，禁止按停止处理。停任务封存未决事件，启任务从新基线开始，重启按配置许可及启动策略恢复。

**专用服务。** 以下定义归属 src/contracts/energy_evaluator.proto。请求中直接或通过 Scope、EventKey、TaskKey、ReplayKey 携带风场身份。风场、组和单机分别标识为 FARM、GROUP、DEVICE，空目标集不得扩大权限。查询未给定页大小时使用默认值。已关闭的事件必须有结束时刻，进行中事件只显示统计截止时刻。审批者由受信上下文解析，禁止由浏览器填写。

```protobuf
syntax = "proto3";
package windhub.energy_evaluator.v1;

import "google/protobuf/timestamp.proto";

service EnergyEvaluatorService {
  rpc ListEvents(EventQuery) returns (EventPage);
  rpc GetEvent(EventKey) returns (EventDetail);
  rpc GetStatistics(StatisticsQuery) returns (Statistics);
  rpc StartReplay(ReplayRequest) returns (ReplayStatus);
  rpc GetReplay(ReplayKey) returns (ReplayStatus);
  rpc ReviewEvent(ReviewRequest) returns (ReviewRecord);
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
}
message EventPage {
  repeated EventSummary items = 1;
  string next_page_token = 2;
  string snapshot = 3;
  uint64 total = 4;
  Window coverage = 5;
}
message EventDetail {
  EventSummary summary = 1;
  repeated Measurement conditions = 2;
  repeated ReviewRecord reviews = 3;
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
message ReplayRequest {
  string request_id = 1;
  Scope scope = 2;
  string rule_id = 3;
  string basis_version = 4;
  repeated string evidence_refs = 5;
  string replay_mode = 6;
}
message ReplayKey {
  string farm_id = 1;
  oneof key { string batch_id = 2; string start_request_id = 3; }
}
message ReplayStatus { ReplayKey key = 1; string state = 2; repeated Window gaps = 3; string reason = 4; }
message ReviewRequest {
  string request_id = 1;
  EventKey key = 2;
  optional string previous_review_id = 3;
  string opinion = 4;
  repeated string evidence_refs = 5;
  string verdict = 6;
}
message ReviewRecord {
  string review_id = 1;
  ReviewRequest decision = 2;
  string actor_id = 3;
  google.protobuf.Timestamp recorded_at = 4;
  string effective_verdict = 5;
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

状态值限于以下集合。原判和有效判定分别使用 PASS、FAIL、EXEMPT、INCOMPLETE、REVIEW_PENDING、NOT_APPLICABLE。任务允许 STOPPED、WAITING、RUNNING、FAULTED，重算允许 QUEUED、RUNNING、COMPLETED、PARTIAL、FAILED。未声明值拒绝写入，读取未知值时标记不可判。TaskAction.start 缺失拒绝请求。未取得数值的 Measurement 必须说明质量和原因。费用使用十进制字符串和明确币种，拒绝浮点金额。结果页按起始时刻和结果 ID 稳定排序。首条复核不填前次 ID，后续复核须绑定当前末项。

**运行配置。** 以下消息归属 src/contracts/energy_evaluator_config.proto，由 Configuration 导入。服务、依据、规则和任务四类 options 分别对应 ServiceOptions、BasisOptions、RuleOptions、TaskOptions。参数名在策略内唯一，数值必须有限。计价系数用规范十进制文本。锁定项由服务端依据策略决定，客户端不得解除。算法和条件变化发布为新快照，历史结果引用原快照。

```protobuf
syntax = "proto3";
package windhub.energy_evaluator.v1;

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
message RuleOptions {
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
  uint32 period_ms = 4;
  uint32 max_gap_ms = 5;
  string device_id = 6;
}
message DeliverySource {
  string delivery_id = 1;
  string topic = 2;
  string cluster_ref = 3;
  repeated string device_ids = 4;
  string data_level = 5;
  repeated string point_table_ids = 6;
  string credential_ref = 7;
  repeated string bootstrap_servers = 8;
}
```

## 7.3 公共接口实现和错误映射

实现 Common 九项。GetServiceInfo 和 GetCapabilities 暴露身份、方法和限制。GetServiceStatus 与 GetConfig 同源，后者返回类型化 EnergyEvaluatorServiceConfig。ReloadConfig 遵守四态和原子切换。GetMetrics、GetEvents、Diagnose 提供延时、缺口、队列和依赖只读诊断。Watch 支持 service.status。参数错误 INVALID_ARGUMENT，权限未通过 UNAUTHENTICATED 或 PERMISSION_DENIED，缺对象 NOT_FOUND，前提不足 FAILED_PRECONDITION，并发冲突 ABORTED，依赖中断 UNAVAILABLE，容量不足 RESOURCE_EXHAUSTED。空查询成功返回空集合。

# 8. 专题技术设计

## 8.1 时间、数据等级与来源

按 Sink 第 8.10.1.6 节消费 Kafka JSON v3，核对设备键、授权范围、任务绑定、business 等级、device_config_id、point_table_id 和单位。以记录的 sample_time 作为该批的采样时间，publish_time 只用于交付分析。消息没有逐点设备源时标或进程实例字段，不能从到达时间或发布时刻构造这些证据。EM 的时标由对应观测独立提供。服务分别保留测量身份与本地已生效规则摘要，不从消息反推全局配置摘要。

按数据源、record_id 和 point_id 去重；已采集点另核对 sample_id 防止跨批重复。not_collected 占位点允许空 sample_id，不参与数值计算，不视为新零值。缺口以该点应采周期与最大间隔判定，不因其他点采样而把正常低频点误判为漏采。重复身份内容冲突隔离。同场多分区按最慢必需输入的最新有效样本时刻减允许迟到量推进。失活超过容差就封存受影响窗口并留下缺证范围；恢复后从连续基线开始。晚于已封存窗口的记录仅供独立补算。墙钟只触发超时检查，不延长观测覆盖。

## 8.2 阶跃、工况与响应指标

以前置稳定段的指令和实测各自均值作基准。首次超过配置幅度的目标变化为起点，方向及目标取自新指令。提前缓存观测。保持带内连续时长和风速合格连续时长默认均须严格超过 20 秒，分别核验。工况窗口固定位置、风速点来源、平均风速范围、样本标准差与均值之比、最小二乘趋势绝对值上限，至少两个不同时间点。平均风速接近零时按传感器有效下限拒算。升降裕度分别检查可发功率与最小出力。记录初始桨距角、转速、控制模式及参数快照。

<p class="table-caption">表 8-1 响应计算约定</p>

| 指标 | 取值方法 | 边界处理 |
| --- | --- | --- |
| 方向与幅度 | 以目标减实测基线的符号统一升降，幅度取绝对值 | 零幅或与指令方向矛盾时单列 |
| 延迟、上升时间 | 从起点至首次同向越过噪声带。上升时间取同向达到幅度 10% 至 90% 的时差 | 按首个合格采样点计，未到阈值为空 |
| 调节时间 | 首次进入围绕最终目标的误差带且保持到规定确认时长，取进入时刻减起点 | 完整观察超时判未稳定。新指令截断单列 |
| 超调、稳态误差 | 同向峰值超出目标的正部除幅度。末段均值减目标保留符号，按条款取绝对值及分母 | 末段必须完整，幅度和额定值不可混用 |
| 调节速率、振荡 | 同向有效变化除对应时间。按噪声带两侧交替越界计数 | 零时差拒算，带内不增加次数 |

验算向量采用功率从 1000 kW 到 1200 kW，2 秒和 6 秒达到 1020 和 1180 kW，峰值 1210 kW。上升时间 4 秒，超调 5%。反向等幅向量应保持一致。工程筛选不得删去应考核的失败事件，全场看调度目标与并网点，单机看分配目标，群组固定设备集合及计量边界。

**BR-02 的数值定义。** 对具有相同时间间隔、全部质量有效的风速样本计算湍流强度。时间不等距时先检查采样容差，超出容差的样本段不参与本判定。

$$
\bar v=\frac{1}{n}\sum_{k=1}^{n}v_k,\qquad
I=\frac{1}{\bar v}\sqrt{\frac{1}{n-1}\sum_{k=1}^{n}(v_k-\bar v)^2}.
\tag{8-1}
$$

$n$ 为有效样本数，$v_k$ 是第 $k$ 个风速标量，$\bar v$ 为平均风速，$I$ 为无量纲湍流强度。三个风速样本 9、10、11 m/s 对应平均 10 m/s、样本标准差 1 m/s、湍流强度 0.1。此向量只验证算术，不替代时长判定。

对单机 $i$，以 $P_{i,\mathrm{set}}$ 表示保持段设定值，$P_{i,0}$ 表示实测基线，$P_i(t)$ 为实测功率。幅度 $A_i$ 必须大于零。归一化进度 $r_i$ 保留方向，超调比 $M_i$ 为观察窗 $W$ 内的最大正超出量。

$$
A_i=\left|P_{i,\mathrm{set}}-P_{i,0}\right|,\qquad
r_i(t)=\frac{P_i(t)-P_{i,0}}{P_{i,\mathrm{set}}-P_{i,0}},\qquad
M_i=\max\left(0,\max_{t\in W}r_i(t)-1\right).
\tag{8-2}
$$

## 8.3 连续区间与电量

规则分别指定触发比较、持续确认、恢复带、恢复确认和账期时区。确认后回溯首次越界，恢复后截止于首次持续回带。未确认的短段保留候选。切换目标、模式、责任主体或依据时分段。按计量边界优先取有效电表差，功率估算需标识。按条款选择阶梯保持或线性插值，线性段在阈值交点拆分。分别累计实际电量、正负偏差、带外部分。损失电量须有独立可发基准。恒定超发 2 MW、容差 1 MW 持续 30 分钟，对应正偏差 1 MWh、带外 0.5 MWh。缺段不插补，不同规则的重叠总时长取并集。

**BR-03 的带外正偏差电量。** 分段保持时，第 $k$ 段时长 $\Delta t_k$ 用秒，实测功率 $P_k$、目标功率 $P_{\mathrm{ref},k}$ 和允许正偏差 $b_k$ 用 kW。正偏差带外电量 $E_+$ 用 kWh，仅累计有效区间集合 $K$。

$$
E_+=\frac{1}{3600}\sum_{k\in K}\max\left(0,P_k-P_{\mathrm{ref},k}-b_k\right)\Delta t_k .
\tag{8-3}
$$

欠发按目标减实测并使用负向容差的绝对值独立累计。公式（8-3）只定义工程指标，费用计算须另有适用条款。

## 8.4 规则执行与考核边界

表单只允许选择内置策略、变量和比较条件。配置由强类型条件组及叶节点组成，服务端转换为受限 JSON Logic。只接受已登记变量、有类型常量、比较和布尔组合。按锁定库的注册表编译并检查返回布尔类型，不支持的操作拒绝发布。深度最多 8，叶节点最多 64，禁止脚本和用户函数。先判断适用范围，再核验豁免证据，随后校验必需输入和执行条件。缺值不得经隐式类型转换成为零。保存每个判项、阈值和命中依据。

结论分不适用、免考核、数据不足、待复核、合格、不合格。待批豁免保留技术原判并单列。合格率区分事件数、点数和有效时长，按条款记录分母与排除项，零分母显示不可计算。费用策略按地区、条款和版本内置，金额十进制定点、按条款规定的结算层次舍入。系数、单价、限额或适用依据缺失时保留技术结论，不估为零。估算和正式结算分栏。

<p class="table-caption">表 8-2 依据与适用示例</p>

| 依据 | 评价层级 | 执行限制 |
| --- | --- | --- |
| [国能发监管规〔2021〕60号](https://zfxxgk.nea.gov.cn/2021-12/21/c_1310391369.htm) | 并网主体 | 作为区域细则适用背景，不直接生成全国统一罚则 |
| [华东区域实施细则](https://hdj.nea.gov.cn/xxgk/fdzdgknr/gfxwj/hdnyjgfxwj/202512/P020251219375918496034.pdf#page=43) 第十条及附件 | 风场 AGC | 速率抽查与日常精度分开，风电基本速率每分钟额定功率的 10% 仅用于该版本适用的抽查场景 |
| [华中区域实施细则](https://hzj.nea.gov.cn/xxgk/zcfg/202508/P020250822572692679191.pdf#page=37) 第三十一条 | 风电机组 | 频率、电压适应性与穿越能力需专项证据，不据此判单机日常 AGC 违约 |
| 项目合同或内部基准 | 约定对象 | 未绑定已核验条款只给工程分析，不认定违约 |

以上依据不自动启用。逐项核验现行版本、辖区、并网日期和省级补充条款。AGC、AVC 分别选有功和无功或电压目标。一次调频按频差越死区、响应方向、贡献电量评价，惯量响应需有效频率变化率及相应采样，快速调压需电压扰动和无功反馈。缺专项算法或证据时禁用对应条款，不能沿用阶跃模板代判。

**条件执行示例。** 合同若明确规定调节时间不超过 15 秒，则叶节点引用已登记的 settling_time_s，比较符选择小于等于，右值为数值 15。适配器生成内部表达式 `{"<=":[{"var":"settling_time_s"},15]}`。15 秒合格，15.001 秒不合格，缺测停止本项求值。明确观测超时按算法失败标志判定，不将失败混同缺测。组合由条件组明确全部或任一满足，编译时逐个核对注册操作符。禁止从浏览器直接提交表达式。判定和逐项解释必须使用同一份已归一数据。

**证据与归属。** 组内只有部分设备处于允许状态时，记录被冻结的参与成员、受限成员和不可用容量。不得因剔除掉队设备而改变合同分母。全场以并网点计量为准，不把机组求和当作并网点，单机依据本机目标。运行试验必须有可核实的对象、时间与试验标识才能标记，试验标签本身不授予豁免。周期证据迟到时保留原始事件并新增复核关联。无法证明为生产或试验的时段标为待复核。

## 8.5 可重复分析与试验关联

历史查询冻结样本范围、等级、质量、来源配置、规则、软件版本和时间口径。计量点不足以还原中间变量。区分原版复现和指定版本比较，按原序流入同一内核。以 EM 试验、周期、请求和命令标识关联采集、运算、提交、Commander 发出、实际反馈。不同钟域保留各自时刻和同步不确定度，无法比较时不算链路时延。

按机型、风速、初始功率、桨距角和方向分层。记录样本量、剔除原因及线性插值分位数 P50、P90、P95、P99。同工况比较基准期和观察期。仅对完整特征向量执行标准化及 KMeans，常量列剔除，簇数不超过不同向量数，保存中心和种子。样本不足只列明细。参数比较先排除违反硬约束的试验，再按指定指标排序，展示重复次数与离散性，不自动写回 EM。

# 9. 配置设计

## 9.1 Service 配置

<p class="table-caption">表 9-1 服务运行参数</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| kafka_delivery_id | 任务 | 同场业务值分发 ID，消费组由部署域与服务 ID 唯一派生 | 必填 | 变更重启 |
| SERVICE_ID、CONFIGURATION_ENDPOINT | 容器 | 服务标识、有效地址 | 必填 | 启动 |
| queue_limit | 实例 | 正整数，批 | 4096 | 重启 |
| late_ms | 任务 | 非负整数，毫秒 | 500 | 新窗口 |
| result_path | 实例 | 独占卷内绝对路径 | /var/lib/windhub/ee/results.db | 重启 |

## 9.2 业务配置

<p class="table-caption">表 9-2 业务及操作约束</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| effective_from_ms | 规则版本 | UTC 毫秒，早于截止 | 必填 | 按事件时间 |
| hold_ms | 响应规则 | 正整数，毫秒 | 20000 | 新窗口 |
| entry_ms | 越限条款 | 非负整数，毫秒 | 条款必填 | 新窗口 |
| replay_mode | 批次 | 原版本或指定版本 | 原版本 | 提交时 |
| evidence_refs | 人工豁免 | 非空受控证据 ID | 必填 | 复核提交 |

<p class="table-caption">表 9-3 运行规则的必需绑定</p>

| 配置键 | 类型及单位 | 默认及校验 | 生效范围 |
|---|---|---|---|
| basis_id、clause_id、algorithm_id | 非空标识及版本 | 所有规则必填，工程规则使用内部基准及判项编号，策略须在注册表内 | 规则 |
| target_scope、target_ids | 场、组或设备与唯一 ID 集合 | 不得隐含全场 | 任务 |
| signal_bindings | 角色到业务点、单位、预期周期及最大间隔 | 无默认，按策略核对完整性 | 任务 |
| stable_ms、pre_ms、observe_ms | 正整数毫秒 | 平稳默认 20000，其他由试验或条款明确 | 阶跃窗口 |
| step_min、hold_band、settling_band | 非负数及单位、参考量 | 幅度须正，绝对与相对量显式区分 | 阶跃规则 |
| thresholds、exemptions | 类型化阈值和豁免条件组 | 条款固定项锁定，豁免默认空 | 判项 |
| period_zone、price_source | 账期时区、受控价格引用 | 跨期必填时区，缺价格不估费 | 账期 |
| enabled、start_on_boot | 布尔值 | 默认均关闭，后者不得突破许可 | 任务 |

## 9.3 配置模型与完整性

Configuration 关联依据、条款、规则、任务和测点映射。按 farm_id 约束外键，跨场对象拒绝。删除被引用的依据前必须先停用关联任务并保留历史快照。解析所有规则、校验角色范围、单位与数据源后一次切换。旧事件在切点封存，跨界未完成事件单列。相同 Hash 不重置窗口。存储路径变更要求重启。

# 10. 测试与验收

## 10.1 测试范围与环境

记录源码、镜像、依赖锁、配置摘要、时区、时钟偏差及资源上限。启动独立 Configuration、Collector、NATS、Sink、Kafka、EE，按场景加入 EM、Commander、Storage 或第三方采集源。单元可用确定性输入，正式全链遵循 NO_MOCK_FULL_CHAIN。原始库和 deploy 库只核对摘要，一律以独立卷及一次性副本执行破坏性用例。

## 10.2 用例测试与验收

### 10.2.1 TC-01 发布评价依据与任务

<p class="table-caption">表 10-1 发布评价依据与任务的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-01-S01 | 相邻规则区间交界前后各触发一次 | 各事件只绑定一个版本，旧事件快照保持不变 | 事件时标与依据摘要 |
| UC-01-S02 | 同一范围版本重叠或绑定单位不兼容 | 整批拒绝，活动快照不变 | 冲突字段及前后摘要 |
| UC-01-S03 | 消除重叠并校正单位后加载 | 新事件使用纠正版本，失败记录仍可查 | 加载回执与事件引用 |

### 10.2.2 TC-02 识别自然阶跃与试验响应

<p class="table-caption">表 10-2 识别自然阶跃与试验响应的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-02-S01 | 阶跃保持与风稳同时达到 20 秒，再延长一个采样间隔 | 边界不入选，超过后按全场和各机组分别评价，完整观察无响应判超时 | 基线与逐对象窗口 |
| UC-02-S02 | 单台反馈缺样或风速质量失效 | 受影响指标不可判，不将缺样计作超时 | 质量标识与原因 |
| UC-02-S03 | 质量恢复后重新形成完整连续窗口 | 只用新窗口评价，不跨缺口拼接 | 窗口起止与样本数 |

### 10.2.3 TC-03 连续跟踪与考核

<p class="table-caption">表 10-3 连续跟踪与考核的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-03-S01 | 两条款同时命中跨月连续超限 | 同一事件跨月分摊守恒，重叠时长去重 | 分段电量与月汇总 |
| UC-03-S02 | 移除单价或部分计量 | 保留区间，缺失项及依赖值为空，不填零 | 缺证原因与已知指标 |
| UC-03-S03 | 补齐计量和单价后依法定或合同口径重算 | 生成新批次，原缺证结果保留，汇总不重复 | 批次差异与汇总 |

### 10.2.4 TC-04 历史重算与性能比较

<p class="table-caption">表 10-4 历史重算与性能比较的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-04-S01 | 相同版本和输入分别重算两次 | 指标一致，在线游标不动 | 输入摘要与批次 |
| UC-04-S02 | 中断 Storage 或移除关键控制证据 | 摘要仍可读，缺证范围禁止完整复算 | 覆盖检查和拒绝原因 |
| UC-04-S03 | 恢复覆盖后提交新批次 | 独立输出差异，不覆盖在线结果 | 新旧批次及游标 |

### 10.2.5 TC-05 复核事件与查询证据

<p class="table-caption">表 10-5 复核事件与查询证据的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-05-S01 | 有权限用户按最新复核标识提交 | 仅追加一条，原判可读 | 复核链和有效结论 |
| UC-05-S02 | 并发使用同一基准并尝试跨场读取 | 并发仅一次成功，跨场不返回业务数据 | 冲突记录和授权结果 |
| UC-05-S03 | 重新读取链尾，经授权提交新结论 | 按最新基准追加，保留历次结论 | 链尾及前次标识 |

## 10.3 非功能验收与能力探索

<p class="table-caption">表 10-6 独立非功能用例</p>

| 编号 | 动作 | 验收条件 |
| --- | --- | --- |
| TC-06 | 固定资源记录基线，逐级增加对象与请求并测队列峰值 | 30 台设备各 10 个业务点、10 Hz 连续 10 分钟，无源缺口时输入计数守恒，队列不溢出，记录从观察窗闭合到结果提交的 P99 时延。该负载用作初始探索工况，验收上限按第 10.3 节实测确定 |
| TC-07 | 终止进程并制造断线，在已提交与未提交边界恢复 | 已提交事件重启零重复，未证实连续的区间零跨段判定，无 Storage 时在线任务继续 |
| TC-08 | 撤销权限、伪造跨场请求并检查所有下游副作用 | 只读数据源，未授权对象零泄露，所有 EE 路径向 Commander 和 EM 发送的控制请求数为零 |
| TC-09 | 按请求标识对照入口、存储与查询结果 | 每次判定可回溯到事件、规则与算法版本、来源、质量和实际生效配置，缺项不得生成确定结论 |

按第 1.3 节负载起步，每级增加初始负载的 25%，最多五级，出现错误、数据丢失、持续积压或资源超限即停止升载。每级从同一初始状态重复三次，保留原始样本、吞吐、P95/P99 延迟、丢弃数和资源峰值。记录首个失败负载与恢复时间。探索峰值不能充当承诺容量。

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-7 需求与场景覆盖</p>

| 原始及功能需求 | 业务规则与异常 | 完整分支 | 测试 | 判定证据 |
| --- | --- | --- | --- | --- |
| UR-01、FR-01 | BR-01、UR-01-E01 | UC-01-S01 至 S03 | TC-01 | 各任务生效范围与依据版本 |
| UR-02、FR-02 | BR-02、UR-02-E01 | UC-02-S01 至 S03 | TC-02 | 阶跃、观测窗口、可用指标与失败原因 |
| UR-03、FR-03 | BR-03、UR-03-E01 | UC-03-S01 至 S03 | TC-03 | 时段、实际电量、偏差电量与预计费用 |
| UR-04、FR-04 | BR-04、UR-04-E01 | UC-04-S01 至 S03 | TC-04 | 原始及重算指标、差异与工况分层统计 |
| UR-05、FR-05 | BR-05、UR-05-E01 | UC-05-S01 至 S03 | TC-05 | 原判、复核链与有效结论 |
| 全部 UR 的 PR/RR/SR/CR 各 01 | 依次对应性能、可靠性、安全、横切 | 全部用例相关路径 | TC-06 至 TC-09，依次对应 | 负载、恢复、权限和关联记录 |

## 10.5 验收结果与证据要求

逐场景登记可执行测试标识、输入、独立预期、实际观测、日志和裁决。任何跨场泄露、未授权写入或未证明即报告成功均判失败。未执行与被阻塞单列，正式结果仅进入独立验收报告。
