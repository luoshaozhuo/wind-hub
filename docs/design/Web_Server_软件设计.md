<h1 class="title">Web Server 软件设计</h1>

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
    - 1.1.1 UR-01 初始化及维护工作库
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 发布配置与核对生效
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 管理部署和运行任务
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 代理调试与运行评价
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 UR-05 用户授权与操作审计
      - 1.1.5.1 基本信息与触发方式
      - 1.1.5.2 业务流程
      - 1.1.5.3 业务规则
      - 1.1.5.4 关键约束
      - 1.1.5.5 可配置参数
      - 1.1.5.6 异常及处理
    - 1.1.6 UR-06 监控、录波、分析与治理
      - 1.1.6.1 基本信息与触发方式
      - 1.1.6.2 业务流程
      - 1.1.6.3 业务规则
      - 1.1.6.4 关键约束
      - 1.1.6.5 可配置参数
      - 1.1.6.6 异常及处理
  - 1.2 功能需求
  - 1.3 性能需求
  - 1.4 可靠性需求
  - 1.5 安全需求
  - 1.6 横切能力需求
  - 1.7 总—分一致性检查
- 2. 用例视图
  - 2.1 系统上下文图
  - 2.2 业务场景与完整用例
    - 2.2.1 UC-01 初始化及维护工作库
    - 2.2.2 UC-02 发布配置与核对生效
    - 2.2.3 UC-03 管理部署和运行任务
    - 2.2.4 UC-04 代理调试与运行评价
    - 2.2.5 UC-05 用户授权与操作审计
    - 2.2.6 UC-06 监控、录波、分析与治理
  - 2.4 用例覆盖检查
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
  - 3.2 领域数据模型
  - 3.3 状态机
  - 3.4 错误类设计
  - 3.5 组件协作
  - 3.6 通路边界
- 4. 进程视图
  - 4.1 模块生命周期状态机
  - 4.2 模块启动与关闭流程
    - 4.2.1 冷启动流程
    - 4.2.2 退出流程
  - 4.3 运行时执行单元与任务映射
  - 4.4 并发、同步与调度
  - 4.5 资源管理与故障恢复
    - 4.5.1 操作与恢复边界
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
    - 7.2.1 请求、确认与回执
    - 7.2.2 浏览器观测流
  - 7.3 公共接口实现和错误映射
  - 7.4 控制历史查询
  - 7.5 部署与人工控制
  - 7.6 运行记录权限与导出
  - 7.7 管理接口的权限与副作用
- 8. 专题技术设计
  - 8.1 工作库、字典与首次启动
    - 8.1.1 工作快照与切换
    - 8.1.2 字典资源与完整性
  - 8.2 发布与对账
  - 8.3 部署计划、服务与任务
    - 8.3.1 部署执行范围
    - 8.3.2 任务绑定与实际状态
  - 8.4 试验、评价与配置提示
  - 8.5 身份、审计与故障隔离
  - 8.6 运行状态与故障恢复
  - 8.7 操作恢复
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01 初始化及维护工作库
    - 10.2.2 TC-02 发布配置与核对生效
    - 10.2.3 TC-03 管理部署和运行任务
    - 10.2.4 TC-04 代理调试与运行评价
    - 10.2.5 TC-05 用户授权与操作审计
    - 10.2.6 TC-06 监控、录波、分析与治理
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求

# 1. 软件需求

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

任务写入校验不可变引用和启用冲突，提供关联分发与历史任务查询。实时观测订阅统一数据源，按原任务解析。

设备接口返回完整成员集合，任务接口区分来源、点组和分发倍数。草稿预检给出重复设备及任务，发布以 Configuration Service 的整库校验为准。不得根据第一个组推测设备归属。

## 1.1 原始需求

### 1.1.1 UR-01 初始化及维护工作库

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-1 初始化及维护工作库的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 配置编辑员 |
| Trigger | Lifecycle / API |
| Input | 只读原始库、工作卷、上传文件、风场和变更集 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 项目页面 |
| Output | 工作摘要、风场清单、引用检查结果 |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["配置编辑员"]) --> B{"校验结构、目标、权限与基准通过？"}
    B -->|是| C["事务编辑或原子切换工作副本"]
    C --> D[/"工作摘要、风场清单、引用检查结果"/]
    B -->|否| E["保存原文件，阻止写入并展示恢复入口"]
```

<p class="figure-caption">图 1-1 初始化及维护工作库</p>

#### 1.1.1.3 业务规则

**BR-01**　仅在工作库不存在时复制，新增风场仅追加。

#### 1.1.1.4 关键约束

验收场景为两场工作库追加第三场，随后上传损坏库并重启。要求旧场及新场记录全部保留，原始库和部署库字节不变。资源与权限约束见 PR-01、SR-01。

#### 1.1.1.5 可配置参数

<p class="table-caption">表 1-2 初始化及维护工作库的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `base_digest` | 工作库变更 | SHA-256 小写十六进制 | 必填 | 提交时 |

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-3 初始化及维护工作库的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-01-E01 | 业务约束 | 库损坏、上传无效或工作基准过期 | 保存原文件，阻止写入并展示恢复入口 | 授权恢复备份或刷新基准 | UC-01-S02/S03 |

### 1.1.2 UR-02 发布配置与核对生效

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-4 发布配置与核对生效的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 发布管理员 |
| Trigger | API |
| Input | 工作摘要、正式摘要、目标实例、操作标识 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 项目页面 |
| Output | 正式摘要与逐实例加载回执 |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["发布管理员"]) --> B{"预检并备份正式库通过？"}
    B -->|是| C["整库发布后独立通知并核对实例"]
    C --> D[/"正式摘要与逐实例加载回执"/]
    B -->|否| E["标为待核对，禁止自动重发整库"]
```

<p class="figure-caption">图 1-2 发布配置与核对生效</p>

#### 1.1.2.3 业务规则

**BR-02**　通知与发布分开，只有实际生效可确认。

#### 1.1.2.4 关键约束

验收场景为发布成功后一台拒绝热切换，一台重启后送旧回执。要求正式摘要已更新，需重启和待核对分列，未自动重启。资源与权限约束见 PR-01、SR-01。

#### 1.1.2.5 可配置参数

<p class="table-caption">表 1-5 发布配置与核对生效的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `target_ids` | 通知 | 非空唯一服务 ID 集 | 显式选择 | 通知时 |

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-6 发布配置与核对生效的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-02-E01 | 业务约束 | 发布超时或实例更换 | 标为待核对，禁止自动重发整库 | 回读实际配置并核对新实例 | UC-02-S02/S03 |

### 1.1.3 UR-03 管理部署和运行任务

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-7 管理部署和运行任务的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 运维人员 |
| Trigger | API |
| Input | 主机、受管或外部实例、计划、服务状态和任务 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 部署与任务页面 |
| Output | 分项计划、容器事实、服务状态和任务状态 |

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["运维人员"]) --> B{"核对角色唯一性及运行能力通过？"}
    B -->|是| C["调用部署组件或任务所属服务"]
    C --> D[/"分项计划、容器事实、服务状态和任务状态"/]
    B -->|否| E["排除外部实例，阻止无条件启停"]
```

<p class="figure-caption">图 1-3 管理部署和运行任务</p>

#### 1.1.3.3 业务规则

**BR-03**　部署完成保持停止，任务控制须重新确认服务 READY。

#### 1.1.3.4 关键约束

验收场景为同风场两个 Redis 和一个 EE，批量部署后一台失联。要求外部 Redis 零变更，EE 明确启动后才运行，失联任务无写请求。资源与权限约束见 PR-01、SR-01。

#### 1.1.3.5 可配置参数

<p class="table-caption">表 1-8 管理部署和运行任务的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `restart_policy` | 受管应用 | always、no、on-failure、unless-stopped | always | 首次启动 |

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-9 管理部署和运行任务的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-03-E01 | 业务约束 | 外部实例被选中或所属服务失联 | 排除外部实例，阻止无条件启停 | 恢复依赖并刷新服务状态 | UC-03-S02/S03 |

### 1.1.4 UR-04 代理调试与运行评价

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-10 代理调试与运行评价的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 调试员或分析员 |
| Trigger | API |
| Input | 试验方案、目标对象、规则、时间范围和操作标识 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 能量管理页面 |
| Output | 试验受理标识、评价明细或可操作提示 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["调试员或分析员"]) --> B{"核对权限、配置和实时能力通过？"}
    B -->|是| C["转交试验或读取评价与复盘数据"]
    C --> D[/"试验受理标识、评价明细或可操作提示"/]
    B -->|否| E["按原标识查证，保留评价摘要"]
```

<p class="figure-caption">图 1-4 代理调试与运行评价</p>

#### 1.1.4.3 业务规则

**BR-04**　试验受理由 EM 最终裁决，重算不产生控制。

#### 1.1.4.4 关键约束

验收场景为模拟试验受理后客户端掉线，随后无 Storage 查询事件。要求仅一次试验，能查原状态，摘要可读，复盘明确不可用。资源与权限约束见 PR-01、SR-01。

#### 1.1.4.5 可配置参数

<p class="table-caption">表 1-11 代理调试与运行评价的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `farm_id` | 业务请求 | 授权范围内非空 ID | 用户所选 | 每次请求 |

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-12 代理调试与运行评价的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-04-E01 | 业务约束 | 控制请求结果未知或原始历史缺失 | 按原标识查证，保留评价摘要 | 查得执行结果或历史源恢复 | UC-04-S02/S03 |

### 1.1.5 UR-05 用户授权与操作审计

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-13 用户授权与操作审计的参与者与数据</p>

| 字段 | 内容 |
| --- | --- |
| Requester | 用户及安全管理员 |
| Trigger | API / State |
| Input | 会话、用户角色、风场范围、动作与目标 |
| Response | 返回受理标识或明确错误，查询直接返回授权结果 |
| Destination | 审计员 |
| Output | 会话结果、拒绝原因及受限审计导出 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["用户及安全管理员"]) --> B{"校验身份和最小权限通过？"}
    B -->|是| C["持久化意图、结果及脱敏记录"]
    C --> D[/"会话结果、拒绝原因及受限审计导出"/]
    B -->|否| E["拒绝新特权变更并终止失权数据流，保留已授权安全中止"]
```

<p class="figure-caption">图 1-5 用户授权与操作审计</p>

#### 1.1.5.3 业务规则

**BR-05**　权限变更立即约束后续请求及订阅，禁止自提权。

#### 1.1.5.4 关键约束

验收场景为撤销单机权限并通过旧会话重放导出和控制请求。要求未授权结果零泄露、零控制下发，审计不含凭据。资源与权限约束见 PR-01、SR-01。

#### 1.1.5.5 可配置参数

<p class="table-caption">表 1-14 用户授权与操作审计的配置边界</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `session_idle_min` | 实例 | 整数 1 至 1440 分钟 | 30 | 新会话 |

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-15 用户授权与操作审计的异常出口</p>

| 编号 | 类型 | 条件 | 处置及影响 | 恢复 | 用例分支 |
| --- | --- | --- | --- | --- | --- |
| UR-05-E01 | 业务约束 | 会话过期、越权或审计存储不可写 | 拒绝新特权变更并终止失权数据流，保留已授权安全中止 | 重新登录或修复审计存储后重新授权 | UC-05-S02/S03 |

### 1.1.6 UR-06 监控、录波、分析与治理

#### 1.1.6.1 基本信息与触发方式

值班员关注实时状态，分析员选择授权设备和区间。样本到达、时钟到期或人工受理触发处理。

#### 1.1.6.2 业务流程

取得正式快照，检查来源及质量，更新设备状态和告警，按事件触发录波。分析任务冻结输入，输出统计、质量和血缘。

#### 1.1.6.3 业务规则

BR-06 真实样本和缺口分开，恢复与确认独立，分析结果不可发令。

#### 1.1.6.4 关键约束

无浏览器仍运行监控。禁止重建虚假数据或开放任意表达式。

#### 1.1.6.5 可配置参数

正式策略定义确认窗、录波和质量规则，服务限制并发及缓存容量。

#### 1.1.6.6 异常及处理

UR-06-E01 来源中断、磁盘不足或计算超限时记录受影响对象及区间，释放资源，恢复后核对水位与未结事件。

## 1.2 功能需求

<p class="table-caption">表 1-16 业务能力与来源</p>

| 编号 | 行为 | 必须可观察的输出 | 来源 |
| --- | --- | --- | --- |
| FR-01 | 事务编辑或原子切换工作副本 | 工作摘要、风场清单、引用检查结果 | UR-01 |
| FR-02 | 整库发布后独立通知并核对实例 | 正式摘要与逐实例加载回执 | UR-02 |
| FR-03 | 调用部署组件或任务所属服务 | 分项计划、容器事实、服务状态和任务状态 | UR-03 |
| FR-04 | 转交试验或读取评价与复盘数据 | 试验受理标识、评价明细或可操作提示 | UR-04 |
| FR-05 | 持久化意图、结果及脱敏记录 | 会话结果、拒绝原因及受限审计导出 | UR-05 |
| FR-06 | 处理监控、告警、录波、分析和治理 | 可追溯事件、文件及覆盖范围 | UR-06 |

## 1.3 性能需求

**PR-01**　受控内网下 10 个会话各每秒查询一次本地 100 行摘要，持续 10 分钟，以 500 毫秒作为 P95 探索参考，要求无队列溢出，稳定能力按第 10.3 节确定。远程操作按受理和完成分别计时。适用于 UR-01 至 UR-06 的相关入口，按第 10.3 节分别验收。

## 1.4 可靠性需求

**RR-01**　同一操作标识重复提交不产生第二次远程变更，崩溃后所有未知结果保留查证入口。适用于 UR-01 至 UR-06 的相关入口，按第 10.3 节分别验收。

## 1.5 安全需求

**SR-01**　无权请求零业务副作用，跨场数据、口令与令牌零泄露。适用于 UR-01 至 UR-06 的相关入口，按第 10.3 节分别验收。

## 1.6 横切能力需求

**CR-01**　每个变更可关联操作者、授权范围、操作标识、目标版本与结果，缺少结果时可检索未决意图。适用于 UR-01 至 UR-06 的相关入口，按第 10.3 节分别验收。

## 1.7 总—分一致性检查

<p class="table-caption">表 1-17 原始需求与分类要求</p>

| 原始需求 | 功能 | 共用约束 | 验证输出 |
| --- | --- | --- | --- |
| UR-01 | FR-01 | PR-01、RR-01、SR-01、CR-01 | 工作摘要、风场清单、引用检查结果 |
| UR-02 | FR-02 | PR-01、RR-01、SR-01、CR-01 | 正式摘要与逐实例加载回执 |
| UR-03 | FR-03 | PR-01、RR-01、SR-01、CR-01 | 分项计划、容器事实、服务状态和任务状态 |
| UR-04 | FR-04 | PR-01、RR-01、SR-01、CR-01 | 试验受理标识、评价明细或可操作提示 |
| UR-05 | FR-05 | PR-01、RR-01、SR-01、CR-01 | 会话结果、拒绝原因及受限审计导出 |
| UR-06 | FR-06 | PR-01、RR-01、SR-01、CR-01 | 状态、证据和缺口 |

**控制执行与验证边界。** 对直接人工操作区分协议结果和设备状态。状态确认由服务端依据原操作策略、原设备及有效独立测量完成，页面关闭不应解除闭锁。EM 管理的操作由 EM 持有，禁止双重确认。缺少有效状态来源时不得报告业务成功。

# 2. 用例视图

**实时供数与验收边界（20270102）。** 服务端按配置和实际运行状态分别返回启用状态、数据质量和设备通信状态。无有效帧不得用缓存补成 GOOD。部署草稿不生成容器内存限额，保留 CPU 配额、实际资源监测与有界应用参数。配置提交须校验来源和目标唯一性，日志不输出密钥。

**总体设计落实。** §3.2、§4、§8.3～8.5。按授权来源编译 Redis 批读与转换计划，页面共享实时快照，不按每个浏览器重复访问 Redis。验证订阅变更、会话撤销、源过期、配置切换与 Storage 历史补查。

每次业务操作提交一条运行记录，保留独立的安全审计。历史接口按任务、设备和时间范围分页。按权限分离控制历史与运行记录。配置接口和 OpenAPI 同步暴露采集组、冻结布局及合批参数。

**运行任务和配置。** 控制任务按同场设备与授权点校验，新建风场和导入均使用同一结构。复制工作库时重新核对控制点，不继承旧运行许可。Gateway 和 Generator 的管理能力按部署选择。人工、试验、撤权及重启须按独立回读验收。

发布与回退均核验源、目标、单位、协议地址和反馈审批摘要，保留操作者及生效代次。应用失败不可仅按数据库写入判发布成功。

**验收约定**

服务端对多组设备、采集任务和分发引用执行完整校验。按配置修订拒绝过时发布。接口返回的成功须与实际配置和运行状态分别核对。验收覆盖并发编辑、拒绝、回滚和部署失败，禁止以页面提示代替服务端证据。

## 2.1 系统上下文图

**定义供给。** 配置事务从 delivery_catalog 按当前实例的读取授权选择定义，通过 ServiceRuntimeConfigResponse.redis_layouts（字段 19，重复 FrozenDelivery）下发。Web Server 从已核验同版业务快照读取相同定义。校验分发身份与来源、编译后绑定读取计划。持有旧计划的读取须按原布局完成。变更布局必须使用新任务身份，禁止以旧载荷回退。

**控制与恢复约束。** 查询和审计保留协议写结果及独立反馈，SUPERSEDED 表示同地址后继中止观察，TIMEOUT 表示反馈窗口到期。禁止由写成功推导实际出力。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    P0(["0 Web 管理服务"])
    E1["浏览器"] -->|"F01 会话、对象与操作意图"| P0
    P0 -->|"F02 页面数据、提示和回执"| E2["浏览器"]
    P0 -->|"F03 检查、导出与整库发布"| E3["配置服务"]
    E4["配置服务"] -->|"F04 数据库、检查结果与正式摘要"| P0
    P0 -->|"F05 受管计划和操作"| E5["部署组件"]
    E6["部署组件"] -->|"F06 逐实例事实"| P0
    P0 -->|"F07 授权查询、任务或试验请求"| E7["业务服务"]
    E8["业务服务"] -->|"F08 业务数据与执行状态"| P0
    R["NATS 与实时 Redis"] -->|"F09 样本、质量、源时标"| P0
    P0 <-->|"F10 限额缓存读写"| CA["Web 缓存区"]
```

<p class="figure-caption">图 2-1 Level 0 系统上下文</p>

<p class="table-caption">表 2-1 跨边界流</p>

| 编号 | 外部实体 | 方向 | 数据 | 责任过程 |
| --- | --- | --- | --- | --- |
| F01 | 浏览器 | 输入 | 会话、对象与操作意图 | 1.0 |
| F02 | 浏览器 | 输出 | 页面数据、提示和回执 | 3.0 |
| F03 | 配置服务 | 输出 | 检查、导出与整库发布 | 2.0 |
| F04 | 配置服务 | 输入 | 数据库、检查结果与正式摘要 | 2.0 |
| F05 | 部署组件 | 输出 | 受管计划和操作 | 2.0 |
| F06 | 部署组件 | 输入 | 逐实例事实 | 2.0 |
| F07 | 业务服务 | 输出 | 授权查询、任务或试验请求 | 2.0 |
| F08 | 业务服务 | 输入 | 业务数据与执行状态 | 2.0 |
| F09 | NATS 与实时 Redis | 输入 | 样本、质量、源时标 | 4.0 |
| F10 | Web 缓存区 | 双向 | 限额缓存读写 | 4.0 |

## 2.2 业务场景与完整用例

### 2.2.1 UC-01 初始化及维护工作库

配置编辑员提供只读原始库、工作卷、上传文件、风场和变更集。依 BR-01 处理，结果交付项目页面。

<p class="table-caption">表 2-2 初始化及维护工作库的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-01-S01 | 校验结构、目标、权限与基准通过 | 事务编辑或原子切换工作副本，输出工作摘要、风场清单、引用检查结果 | FR-01 |
| UC-01-S02 | 库损坏、上传无效或工作基准过期 | 保存原文件，阻止写入并展示恢复入口 | UR-01-E01 |
| UC-01-S03 | 授权恢复备份或刷新基准 | 重新校验结构、目标、权限与基准，按新证据处理并保留失败记录 | RR-01 |

### 2.2.2 UC-02 发布配置与核对生效

发布管理员提供工作摘要、正式摘要、目标实例、操作标识。依 BR-02 处理，结果交付项目页面。

<p class="table-caption">表 2-3 发布配置与核对生效的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-02-S01 | 预检并备份正式库通过 | 整库发布后独立通知并核对实例，输出正式摘要与逐实例加载回执 | FR-02 |
| UC-02-S02 | 发布超时或实例更换 | 标为待核对，禁止自动重发整库 | UR-02-E01 |
| UC-02-S03 | 回读实际配置并核对新实例 | 重新预检并备份正式库，按新证据处理并保留失败记录 | RR-01 |

### 2.2.3 UC-03 管理部署和运行任务

运维人员提供主机、受管或外部实例、计划、服务状态和任务。依 BR-03 处理，结果交付部署与任务页面。

<p class="table-caption">表 2-4 管理部署和运行任务的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-03-S01 | 核对角色唯一性及运行能力通过 | 调用部署组件或任务所属服务，输出分项计划、容器事实、服务状态和任务状态 | FR-03 |
| UC-03-S02 | 外部实例被选中或所属服务失联 | 排除外部实例，阻止无条件启停 | UR-03-E01 |
| UC-03-S03 | 恢复依赖并刷新服务状态 | 重新核对角色唯一性及运行能力，按新证据处理并保留失败记录 | RR-01 |

### 2.2.4 UC-04 代理调试与运行评价

调试员或分析员提供试验方案、目标对象、规则、时间范围和操作标识。依 BR-04 处理，结果交付能量管理页面。

<p class="table-caption">表 2-5 代理调试与运行评价的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-04-S01 | 核对权限、配置和实时能力通过 | 转交试验或读取评价与复盘数据，输出试验受理标识、评价明细或可操作提示 | FR-04 |
| UC-04-S02 | 控制请求结果未知或原始历史缺失 | 按原标识查证，保留评价摘要 | UR-04-E01 |
| UC-04-S03 | 查得执行结果或历史源恢复 | 重新核对权限、配置和实时能力，按新证据处理并保留失败记录 | RR-01 |

### 2.2.5 UC-05 用户授权与操作审计

用户及安全管理员提供会话、用户角色、风场范围、动作与目标。依 BR-05 处理，结果交付审计员。

<p class="table-caption">表 2-6 用户授权与操作审计的场景</p>

| 分支 | 前置与触发 | 后置条件 | 依据 |
| --- | --- | --- | --- |
| UC-05-S01 | 校验身份和最小权限通过 | 持久化意图、结果及脱敏记录，输出会话结果、拒绝原因及受限审计导出 | FR-05 |
| UC-05-S02 | 会话过期、越权或审计存储不可写 | 拒绝新特权变更并终止失权数据流，保留已授权安全中止 | UR-05-E01 |
| UC-05-S03 | 重新登录或修复审计存储后重新授权 | 重新校验身份和最小权限，按新证据处理并保留失败记录 | RR-01 |

### 2.2.6 UC-06 监控、录波、分析与治理

UC-06-S01 值班员授权范围内的有效样本持续越限，按 BR-06 生成事件、录波和统计，分析员取得带来源的结果。UC-06-S02 遇 UR-06-E01 时标明缺口与结果限制，查询仍能取得已有证据。UC-06-S03 服务恢复后加载未结事件，核对历史覆盖并补算可证区间，重新提交失败的分析须独立授权。

## 2.4 用例覆盖检查

每项原始需求对应一个完整用例。S01、S02、S03 分别覆盖正常、受阻和恢复。第 10.4 节逐项关联实际断言。

# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
P1(["1.0 验证请求"])
P2(["2.0 执行操作"])
P3(["3.0 核对结果"])
    E1["边界流 F01"] -->|"F01 会话、对象与操作意图"| P1
    P3 -->|"F02 页面数据、提示和回执"| E2["边界流 F02"]
    P1 -->|校验后的上下文| P2
    P1 -->|授权查询| P3
    P2 -->|处理结果| P3
    P3 -->|持久化记录| D1[("D1 操作台账")]
    D1 -->|已有记录| P3
```

<p class="figure-caption">图 3-1 Level 1 业务处理与存储 · 入口与结果核对</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
P2(["2.0 执行操作"])
    P2 -->|"F03 检查、导出与整库发布"| E3["边界流 F03"]
    E4["边界流 F04"] -->|"F04 数据库、检查结果与正式摘要"| P2
    P2 -->|"F05 受管计划和操作"| E5["边界流 F05"]
    E6["边界流 F06"] -->|"F06 逐实例事实"| P2
    P2 -->|"F07 授权查询、任务或试验请求"| E7["边界流 F07"]
    E8["边界流 F08"] -->|"F08 业务数据与执行状态"| P2
    P2 -->|本地事务| D2[("D2 工作库")]
    D2 -->|已验证快照| P2
```

<p class="figure-caption">图 3-2 Level 1 业务处理与存储 · 业务操作与事务</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
P2(["2.0 执行操作"])
P3(["3.0 核对结果"])
    I9["边界流 F09"] -->|"F09 样本、质量、源时标"| P4(["4.0 监控与分析"])
    P4 <-->|"F10 限额缓存读写"| O10["边界流 F10"]
    P2 -->|"授权范围与正式规则"| P4
    P4 <-->|"事件、录波和结果"| D3[("D3 业务库及文件")]
    P4 -->|"状态、结果与缺口"| P3
```

<p class="figure-caption">图 3-3 Level 1 业务处理与存储 · 观测数据与缓存</p>

<p class="table-caption">表 3-1 逻辑处理与所有权</p>

| 过程 | 职责 | 持有数据 | 约束 |
| --- | --- | --- | --- |
| 1.0 验证请求 | 认证、风场授权、请求幂等 | 会话和动作范围 | 无权不创建业务请求 |
| 2.0 执行操作 | 工作库事务与下游调用 | 工作副本、任务引用 | 不持有生产控制权 |
| 3.0 核对结果 | 审计、身份裁剪与页面投影 | 操作意图及回执 | 未知不得映射为成功 |

## 3.2 领域数据模型

<p class="table-caption">表 3-2 实体、标识与一致性</p>

| 实体 | 唯一键 | 核心字段 | 约束 |
| --- | --- | --- | --- |
| 账户与会话 | 不可变用户 ID、会话摘要 | 角色、风场及对象范围、到期、撤销时间 | 角色变更重新鉴权 |
| 工作项目 | 部署域、工作摘要 | 来源、结构版本、备份引用、风场集合 | 一个活动工作副本 |
| 发布 | 发布 ID | 工作摘要、发布前正式摘要、发布后正式摘要、时间 | 不把文件 Hash 与业务 Hash 比较 |
| 实例确认 | 发布 ID、服务 ID、实例 ID | 目标、实际摘要、结果、查询时间 | 旧实例结果只进入历史 |
| 计划项 | 部署域、角色、实例 ID | 主机、归属、镜像、资源和启动选项 | 限定模块角色唯一，中间件按实例区分，外部实例仅登记与探测 |
| 操作台账 | 部署域、操作 ID | 主体、作用域、动作、载荷摘要、下游标识、结果 | 状态变更追加记录，敏感字段不入库 |

**状态所有权。** 管理库位于 `audit_dir`，持久化用户、授权、会话撤销、项目指针、计划、确认和操作台账。工作库保存准备发布的正式结构数据。

部署清单确定主机、容器与服务地址，Configuration 确定正式配置，各进程报告实际生效值。页面按来源分别展示，任何一方的成功都不能代替另一方的回执。

风场偏好按用户保存，请求显式带范围，切换当前风场不能改变其他标签页已经确认的操作目标。

操作记录按部署域和 `operation_id` 唯一，调用方仅能读取授权范围内的记录。分项键由操作 ID、动作和目标组成，另存不可变请求摘要、下游请求标识、实例身份、受理时间及核验时间。每次状态变化追加顺序号，更新当前投影与写入证据使用同一管理库事务。整库导入不替换管理库。

## 3.3 状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Draft : 保存工作副本
    Draft --> Checking : 确认整库范围
    Checking --> Draft : 预检不通过
    Checking --> Unknown : 提交结果未知
    Checking --> Published : 正式库核验成功
    Unknown --> Published : 回读证实
    Unknown --> Draft : 证实未执行
    Published --> CheckingServices : 显式通知
    CheckingServices --> Partial : 有待核对项
    Partial --> CheckingServices : 按项核对
    CheckingServices --> Confirmed : 全部实际生效
    Confirmed --> [*]
```

<p class="figure-caption">图 3-4 业务状态与恢复路径</p>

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

先认证并登记操作意图，再调用工作库或远程端口。远端回执和本地状态分别持久化。发布流程按快照独立追踪，用户继续编辑会产生新草稿，旧确认不能覆盖新草稿。读操作只返回授权投影，不触发控制或部署。

## 3.6 通路边界

控制通路的角色边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 3 章。

# 4. 进程视图

## 4.1 模块生命周期状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    direction LR
    [*] --> STARTING
    STARTING --> WAITING_LOCAL : 引导可用
    STARTING --> FAILED : 引导非法
    WAITING_LOCAL --> READY : 本地身份和管理能力就绪
    WAITING_LOCAL --> WAITING_LOCAL : 本地资源暂不可用
    READY --> FAILED : 本地安全边界失效
    STARTING --> STOPPING : 取消
    WAITING_LOCAL --> STOPPING : 取消
    READY --> STOPPING : 终止
    FAILED --> STOPPING : 关闭
    STOPPING --> [*]
```

<p class="figure-caption">图 4-1 进程状态与停机</p>

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

独立加载本机引导、认证密钥、审计卷及工作卷。状态为 Web 进程内部状态。只要本地安全管理能力就绪即可提供恢复入口，即使工作库损坏或 Configuration 尚未部署。

临时依赖的只读探测按 1、2、4 秒退避至 30 秒上限。不得按该退避策略重试写操作。GET /health/live 只报告进程可响应，GET /health/ready 按本地管理能力返回 200 或 503。

两者均不返回项目、用户或下游地址。工作库损坏时关闭常规项目写入，保留授权恢复和不依赖该库的管理操作。

### 4.2.2 退出流程

收到终止信号立即取消等待、拒绝新写、关闭订阅、限时排空并提交已完成事务。超过 30 秒结束等待，恢复时核对未完成意图。FAILED 经关闭和修复后重新启动。

## 4.3 运行时执行单元与任务映射

<p class="table-caption">表 4-1 任务与执行上下文</p>

| 任务 | 执行单元 | 资源与职责 | 退出条件 |
| --- | --- | --- | --- |
| 入口 | 异步 HTTP 处理 | 会话校验、请求体上限、并发限额 | 停止接收并撤销数据流 |
| 操作执行 | 独立工作库写者与有界远程工作池 | 本地事务串行，跨主机操作分项隔离 | 冻结未发请求，登记在途操作 |
| 结果核验 | 异步对账与单写审计 | 以原标识只读查询，写追加台账 | 提交本地意图及已知结果 |

## 4.4 并发、同步与调度

监控计划建立时按已授权的 Redis 读取器编排去重键序和取值位置。计划更换后重新编排。并发读取仅共享静态计划，不共享响应和本轮结果。

同一工作库一次仅有一个写事务。发布固定只读副本后释放工作锁。按部署域串行化发布和部署变更，同一试验由 EM 仲裁。远程等待期间不持有 SQLite 写锁。并发满额直接返回 429。单进程内使用有界队列。外部取消只停止尚未发出的工作，已提交的副作用按原标识对账。

## 4.5 资源管理与故障恢复

重启后先核验工作库和审计链。对已发出无回执的操作只读查询。已受理的试验由 EM 独立负责超时和安全恢复，Web 故障不得延长试验许可。不可证明已执行或未执行时保留 UNKNOWN。损坏文件隔离只读，禁止自动初始化覆盖。记录队列峰值、失败原因、最早未完成时间、磁盘余量及恢复耗时。

### 4.5.1 操作与恢复边界

<p class="table-caption">表 4-2 分项状态及恢复行为</p>

| 状态 | 进入条件 | 重启或重连后的处理 |
| --- | --- | --- |
| ACCEPTED | 意图和确认范围已落账，尚未授权发出 | 重新验证会话、权限及基准。进程重启后未发项取消，重新操作需再次确认 |
| DISPATCHING | 已持久登记一次发送权，准备调用或正在等待 | 即使没有发送完成记录也按结果未知处理，禁止重新调用 |
| VERIFYING | 获得受理回执，尚未核对目标事实 | 只读回查实例、任务、试验或重算批次 |
| SUCCEEDED | 本动作要求的事实已有证据 | 复用原结果，展示当时核验时间 |
| FAILED、CANCELLED | 明确失败或确认尚未发出即取消 | 保留原因及已知副作用，不自动重试 |
| UNKNOWN | 连接中断或证据不足 | 保留原标识和查证入口。仅凭超时或一次未找到不能转为失败 |

同一分项在管理库中以条件更新从 ACCEPTED 进入 DISPATCHING，只有成功更新的执行者可调用下游。不得假定两个数据库或网络操作能共同提交。

未决变更阻止相同目标的冲突操作，安全中止单独仲裁。全部分项完成后，有成功也有失败或取消时汇总为 PARTIAL。存在未知项时优先显示 UNKNOWN，并保留每项状态。

试验启动成功只表明 EM 已确认受理，试验结果和现场执行仍按各自状态展示。

# 5. 开发视图

## 5.1 工程目录结构

部署仅按单管理机操作多个受信引擎的范围申请资格。不同管理机控制同一引擎须另证引擎侧互斥，本机文件锁不能作为该项凭证。

运行任务查询在锁内固定工作库路径，锁外另开只读连接，回传前复核授权、工作库路径和摘要。指令提交、配置恢复和服务重载等待期间不持有管理事务，返回后复核会话及工作库代次。历史补读落库前再次核对来源、版本和订阅有效期。作业取消和归档使用互斥条件更新，迟到计算不能覆盖取消结果。

入站将业务拒绝原因 Reason 映射到 HTTP 状态，应用用例负责账户授权、工作库切换、补读资格、指令、部署校验、作业终结、发布和确认。

写操作先持久化幂等键、授权范围及载荷指纹，确认单须绑定未决操作、用户、会话、目标、载荷和有效期。异常退出遗留的未决操作和发布在启动时转为待核对，不自动重发。

指令回执以原请求号核实，正式配置提交和各实例生效分列记录。多机部署重新采集每台主机计划，执行前消耗校验资格。

HTTP 入口只做鉴权接入、解码、用例调用与错误映射。应用层负责身份与范围复核、幂等、确认单消费、工作库切换、配置发布、部署和命令回执；

告警迁移由领域规则裁决。按资源协调短事务，不在数据库写锁内等待远端。远端副作用前记录意图，完成后核对权限和代次，取消、掉线与未知回执保留可核查状态，禁止自动重发。

监控断流后重新授权并补取状态。分析子进程适配器负责 Arrow 通道，领域计算只接收本地数据。归档前从冻结输入独立核对，校验失败不产生可下载结果。

按功能组织模块化单体。Identity 管理身份和会话，Project 管理工作库和发布，Deployment 调用部署公共接口，Monitoring 获取现场观测，Alarm 判定告警，Fault 处理故障关联，Recording 冻结录波，Energy 协调控制和评价，Exploration 管理分析与归档，Governance 管理治理任务，Audit 留存操作证据。

审批决策独立于消息编码，归档以冻结载荷复核循环谱和损伤。共享写连接的事务不得交错，当前会话、用户列表与角色列表在锁内完成鉴权和必要的数据读取，释放锁后只处理请求快照。

其他使用共享连接的操作仍串行执行。数据库初始化和既有库检查归持久化层。

Python 3.12。模块根目录为 `src/web_server/`。`main.py` 负责进程入口，`bootstrap.py` 组装资源和路由。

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
| 身份与会话 | `application/use_cases/access.py`、`infrastructure/persistence/sessions.py` |
| 工作库事务 | `infrastructure/persistence/workspace.py` |
| 策略审批 | `application/use_cases/approval.py` |
| 部署操作 | `application/use_cases/deployment.py`、`infrastructure/adapters/outbound/deployment.py` |
| 监控与状态判定 | `infrastructure/monitoring.py`、`domain/services/monitoring.py`、`infrastructure/persistence/monitoring.py` |
| 告警、故障及录波 | `domain/services/alarms.py`、`infrastructure/persistence/alarms.py` |
| 控制与评价 | `infrastructure/adapters/inbound/energy.py` |
| 分析计算 | `domain/services/compute.py` |
| 隔离计算传输 | `infrastructure/adapters/outbound/arrow_process.py` |
| 配置传输 | `infrastructure/adapters/outbound/publication.py` |
| 归档复核 | `application/use_cases/exploration.py` |
| 治理 | `infrastructure/adapters/inbound/governance.py` |
| 操作审计 | `infrastructure/adapters/inbound/routes.py`、`infrastructure/persistence/operations.py`、`infrastructure/persistence/store.py` |
| 工作库版本检查 | `application/use_cases/project.py` |
| 意图与核对单绑定 | `application/use_cases/operations.py` |
| 远端指令与回执 | `application/use_cases/commands.py` |
| 配置提交与重载判定 | `application/use_cases/publication.py` |
| 历史缺口与补读资格 | `application/use_cases/monitoring.py` |
| 业务拒绝原因 | `domain/exceptions.py` |

### 5.4.1 技术选型与依赖边界

<p class="table-caption">表 5-3 技术选择</p>

| 组件 | 使用位置 | 采用条件或边界 |
| --- | --- | --- |
| Python 3.12、FastAPI、Uvicorn | 浏览器接口 | 单 ASGI 工作进程持有写者锁，受控工作池隔离阻塞任务，重复实例不得取得写权 |
| Pydantic | 请求与响应模型 | 拒绝未声明字段，区分缺省、清空和零值 |
| SQLite Backup API | 工作库与一致性备份 | 原始库只读，审计与账户独立于可替换工作库 |
| gRPC 与生成客户端 | 调用 Configuration、Common、EM、EE、Storage | 限制方法、对象、期限及消息类型 |
| Deployment 组件 | 计划与执行 | 复用 CLI 相同能力，不解析 cli.yaml，不通过拼接 shell 执行 |

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖

浏览器经同源 HTTPS 访问 Web Server。后端经管理网访问受控服务和 Deployment 组件，凭据按角色分离。镜像内原始库只读，工作库、账户审计和备份采用隔离持久目录。Web 服务由外部引导，禁止在当前管理会话内自停、自替换。Configuration 未部署仍可进入项目初始化、服务器登记、部署及本地诊断。

## 6.2 配置、资源和故障域

同一部署域仅运行一个负责该工作卷的 Web Server。卷只挂载给所属服务，迁移前隔离旧实例，校验一致性备份。禁止多主挂载 SQLite。限制 CPU、内存和磁盘，管理流量与设备写通道隔离。部署成功保持停止，显式启动后使用计划中的重启策略，默认为 always。

# 7. 对外接口与通信契约

**场站配置和运行操作。** Web Server 通过 Configuration Service 完成候选预览、关联校验和发布，通过 Deployment 执行已授权的部署操作，通过 EM 的正式控制接口执行运行投退。

预览返回基线摘要、影响对象、逐点错误和待核验项。应用时复查基线、权限和实际设备范围，拒绝过期预览。请求去重，记录操作人、目标、时间、变更前后摘要与实际结果。

权限分离覆盖读、编辑、发布和控制。禁止直接修改厂商库或 Redis 值。

## 7.1 接口分类与责任

浏览器入口统一为 /api。Web Server 以受控服务身份调用下游，独立校验最终用户和目标范围。对下游记录的服务身份与 Web 记录的个人身份，按请求 ID 建立关联。

禁止把客户端自报身份作为操作者。服务地址通过已批准的部署清单解析，不接受浏览器传递任意 RPC 目标、方法名、SQL 或可执行命令。静态页面与本地健康入口独立。

## 7.2 专用接口契约

<p class="table-caption">表 7-1 HTTP 资源与授权动作</p>

| 方法及相对路径 | 授权与输入 | 返回或下游动作 |
| --- | --- | --- |
| POST /sessions、DELETE /sessions/current | 用户登录、退出 | 轮换或撤销服务端会话，凭据不返回正文 |
| GET /project、GET /project/dictionary/{kind}、GET /project/resources/{kind} | 项目读取、类别、过滤与页游标 | 库摘要与风场，或总数、记录、下一页 |
| PUT /sessions/current/farm | 有权选择的风场或清空偏好 | 更新本人偏好，不修改项目数据 |
| POST /confirmations | 待执行动作、范围、基准及规范载荷 | 仅返回核对单与短时确认标识，不执行变更 |
| POST /admin/farms | 风场创建权与工作基准 | 追加或复制后返回 201 |
| POST /project/changes | 编辑权、基准、资源变更列表 | 同事务写入工作库，返回新摘要与变更键 |
| GET /project/backup、POST /project/imports、POST /project/import | 整库授权、上传需基准和覆盖确认 | 一致性下载、暂存校验或按暂存标识仅替换工作库 |
| POST /publications | 整库发布权、工作摘要、正式基准、确认范围 | 发布 ID，调用 GetDatabaseInfo、CheckDatabase、ExportDatabase、RestoreDatabase |
| POST /publications/{id}/reload、GET /publications/{id} | 通知权或读取权、目标实例列表 | 逐项 ReloadConfig 或查询实际生效 |
| GET /deployment、POST /deployment/plans | 部署域读取或编辑权、计划基准和主机资源 | 计划与实际状态分栏，保存不执行 |
| POST /deployment/actions | 操作权、计划摘要、目标集合、单一动作 | 逐项创建、启动、受支持的单服务停止或经确认的业务项目停止 |
| GET /admin/runtime/tasks、POST /admin/runtime/tasks | 任务读取或运行权限、风场与意图 | 向所属服务查询或执行启停，定义增删改走项目事务 |
| POST /trials、POST /trials/{id}/abort、GET /trials/{id} | 调试权限、方案快照、对象与安全确认 | EM 受理、请求中止、查证试验状态 |
| GET /evaluations、GET /evaluations/{id}、GET /statistics | 评价读取权、范围、时间及对象 | EE 事件列表、详情与统计 |
| POST /replays、POST /evaluation-deletions、GET /evaluation-tasks、GET /evaluation-operations、GET /evaluation-operations/{key}、POST /evaluation-operations/{key}/cancel | 授权风场、任务和机组，分别核验查询、重算和删除，取消沿用原操作权限 | 已发布对象范围内的查询、试算、覆盖、删除、进度及取消，返回影响条数 |
| GET /samples、GET /observations | 历史读取或实时观测权、测点和区间 | Storage.QuerySamples 分页或有界只读观测 |
| GET /sessions/current | 本人会话 | 返回本人资料、当前授权范围和可用操作，不回显会话凭据 |
| GET /users、POST /users、PATCH /users/{id} | 管理权限，本人仅修改允许的个人字段 | 账户投影，角色和范围变更撤销旧授权 |
| GET /audit、POST /audit/exports、GET /audit/exports/{id}、GET /operations/{id} | 审计查询、导出或本次操作访问权 | 分页、受限导出或操作进度 |
| POST /diagnostics、GET /assets | 诊断或数据治理读取权，限定主机、任务或数据集 | 受限探测结果、资产与血缘摘要 |
| GET /admin/runtime/admin、POST /admin/runtime/admin | 读取与修改运行管理设置 | 分离读写权限，变更核对授权和操作回执 |
| GET /admin/runtime/overview、GET /admin/runtime/storage | 运行概览与存储状态 | 按可见实例返回，失联不可冒充健康 |
| GET /admin/runtime/overview/instance-logs/{key}、GET /admin/runtime/overview/logs/{key} | 定位实例及运行日志 | 限制范围、脱敏、拒绝越权键 |
| POST /admin/runtime/registration | 登记运行实例 | 校验授权与冲突，保留审计 |
| GET /coverage、GET /diagnostics/catalog | 证据覆盖与诊断目录 | 区分缺口、无权限和空结果 |
| GET /energy/draft、POST /energy/draft | 读取、保存能量管理草稿 | 草稿与生效配置隔离，禁止隐式下发 |
| POST /exploration/live、POST /exploration/series、POST /quality/check | 实时、历史及质量分析 | 校验对象、时段和数据量，保留质量信息 |
| POST /project/approvals、POST /project/recovery | 审批与恢复 | 核对主体、版本和授权，记录失败与成功 |
| GET /health/live、GET /health/ready（根路径） | 进程存活与依赖就绪 | 分别验证，禁止暴露凭据或业务数据 |

资源 ID 为非空字符串。涉及风场必须带 `farm_id`，整库操作单独验证全部受影响风场的权限。时间为 UTC RFC 3339，区间左闭右开。

游标绑定身份、风场、过滤、排序与快照。页大小默认 100、上限 500。本地分页返回 items、total、`next_cursor` 和 snapshot，total 为授权过滤后的总数。

代理分页保留下游的完整性和覆盖范围，无法提供精确总数时 total 为空。Storage.QuerySamples 的 groups 逐组保留，传递 complete 与封装后的下一页标识，不能以当前页长度推断完整性。跨快照分页要求重新读取，禁止忽略末页。

建立会话校验来源，其他变更请求携带操作 ID 和防跨站请求凭据。同一部署域内复用操作标识须先核对主体、作用域、动作及规范化请求指纹，内容相同返回原进度，冲突返回 409。

异步响应 202 只表示受理，包含 `operation_id`、state、items 与下一次查询入口。错误体含 code、message、`trace_id`、可选 missing、destination、retryable。下载仅经认证的短期访问，响应禁止共享缓存。

**HTTP 与下游调用对应关系。** GET /evaluations、GET /evaluations/{id} 和 GET /statistics 分别调用 EE 的 ListEvents、GetEvent、GetStatistics。

按已发布任务创建重算或删除，分别调用 StartReplay、DeleteResults。查询调用 ListOperations、GetOperation，取消调用 CancelOperation。

评价任务通过 GET /admin/runtime/tasks 与 POST /admin/runtime/tasks 查询和改变意图，对应 GetTaskState 与 SetTaskState，按当前工作风场和服务绑定解析，不得直接信任客户端指定的服务端点。

POST /trials 调用 EM.StartTrial，POST /trials/{id}/abort 调用 EM.AbortTrial，GET /trials/{id} 调用 EM.GetTrial。

GET /trials 与 GET /trials/{id}/rounds 均调用 EM.ListTrialRounds，分别省略和提供 `trial_id`。

启动回执遗失时，GET /operations/{id} 从台账读取原始请求标识，分别调用 EM.GetTrial 或 EE.GetOperation 的 `start_request_id` 分支。

取得试验 ID 或批次 ID 后绑定原操作。普通控制、试验启动与安全中止分开授权。试验只引用已生效快照；入场条件由 EM 最终核验。

重算、删除和试验的分项标识稳定映射到下游 `request_id`，跨服务不复用调用凭据。不得由恢复流程新建补发请求。

**控制时序。** GET /observations 使用各自的 Common.Watch 流订阅 `energy_manager.device_control` 与 `energy_manager.control_execution`，保留 `runtime_instance_id`、sequence、Gap、`config_hash` 和业务时标。

对象变更先取消旧订阅，再重建授权范围。面向浏览器的慢连接只能丢弃并明示缺口或终止连接。历史详情显示已存的 `timing_evidence`，不能通过重新订阅恢复丢失帧。

**风场和任务。** 以下路径相对 /api，Mock 与正式服务共用请求校验、状态码及响应模型。POST /admin/farms 使用 If-Match 传工作库摘要，正文 id、name 为非空字符串，basis 为 blank 或 current，source 分别为空字符串或有权读取的当前场 ID。

201 返回 application/vnd.sqlite3 一致工作副本和 ETag，仅全面授权可下载整库，超范围拒绝。重复 ID 或基准冲突 409，非法引用 400。

复制先分配全套新键，按风场、组、设备、服务、任务、角色和策略拓扑重写外键及强类型载荷；共享字典只引用，禁止复制运行记录、授权和凭据。新任务禁自动启动，冲突或悬空引用整笔回滚。

GET /admin/runtime/tasks 查询参数 farm、table、hash 分别表示风场、任务源表、工作摘要。

POST 同一地址同一查询参数，正文 id 和 action（start 或 stop），需确认时附 `confirmation_id`。

此两路以 farm 代替 `farm_id`。服务端从核对单或读取快照校验目标实例与业务版本。查询 200 返回 items，操作 202 返回 `operation_id`、state、items、Location。

每项含 id、`service_id`、`runtime_instance_id`、enabled、desired、actual、ready、running、reason、`observed_at`、actions，缺失事实为 null。

版本漂移 409、未满足依赖 412，禁止乐观置为运行。写请求遵循幂等及防伪约束。

**领域接口。** 下表除路径参数外沿用统一身份、分页、错误和确认契约。范围指 `farm_id`、`device_ids`、`point_ids`、from、to，按资源取所需子集。

列表使用 cursor、`page_size`，快照返回 `observed_at`、`config_hash`、quality、gaps。

新建资源 201，后台操作 202，读取与同步变更 200。未知字段拒绝。

<p class="table-caption">表 7-2 领域动作与数据来源</p>

| 方法与路径 | 权限与输入 | 结果与事实来源 |
|---|---|---|
| GET /monitor、GET /devices/{id} | 监控读，范围、状态过滤 | 全场计数、趋势、设备四轴状态、计量周期、风速中位数和有效台数，详情附角色值与操作许可 |
| GET /alarms、GET /faults、GET /alarms/{id} | 事件读，范围、等级、确认与恢复过滤 | 事件页或规则快照、迁移与故障、录波引用 |
| POST /alarms/{id}/ack | 确认权，version、comment | 确认人、时间和新版本，冲突 409 |
| GET /recordings/{id}、GET /files/{id} | 原对象读取及下载权 | 录波范围、采样缺口、文件标识，文件返回流、摘要和有效期 |
| POST /commands、GET /commands/{id} | 设备操作或查询权，`device_id`、`operation_id`、value、`expires_at`、`config_hash`、`confirmation_id` | Commander.SubmitCommand 与 GetCommandResult，协议结果与反馈分列，业务操作码与 HTTP 幂等键分开 |
| GET /energy、POST /energy/enable、POST /energy/target | 控制读、使能、调节分权，按 EM 同名请求的 `snake_case` 字段及确认单 | Watch 快照、SetControlEnabled 或 SetControlTarget 回执，release 解除单机覆盖 |
| GET /trials、GET /trials/{id}/rounds、GET /control/history | 调试读，试验或范围、游标 | EM.ListTrialRounds 或 Storage.QueryControl，五阶段证据与缺口 |
| GET /analysis/plans、POST /analysis/plans | 分析读取或保存权，name、method、params、范围 | 授权方案列表或不可变 `plan_id` 和版本 |
| POST /analysis/jobs、GET /analysis/jobs/{id}、POST /analysis/jobs/{id}/cancel | 运行、结果读或取消权，`plan_id`、版本、输入范围 | 任务状态、进度、摘要、文件和限制，终态取消冲突 |
| GET /quality、GET /lineage | 治理读，范围、`delivery_id` | 质量事件、QueryCoverage、实际回执和配置关系分栏 |
| POST /exports、GET /exports/{id} | 导出权，范围、kind、format | 历史用 CreateExport、GetExportTask、ReadExport，分析和治理用本地快照，完成返回 `file_id` |
| GET /logs、GET /diagnostics/{id} | 诊断读，目标、时间、级别或诊断编号 | 脱敏事件、日志页或检测明细，过期显式标识 |
| GET /roles、PUT /users/{id}/roles | 授权管理，`role_ids`、`farm_ids`、version | 有效授权和会话撤销结果，禁止自行提权 |
| PATCH /sessions/current/preferences | 本人，theme、language、layout | 当前偏好，禁止提交角色和权限 |

POST /diagnostics 的 kind 为 host、port 或 protocol，参数仅接受已登记受管目标及批准的只读诊断配置。

写验证独立调用 /commands。SSE 查询 topic 限 telemetry、alarm、energy、job，附授权对象列表，事件 id 为连接内序号，data 含 source、`runtime_instance_id`、sequence、`observed_at`、payload。15 秒注释心跳，重连先给缺口或新快照，禁止借用服务凭据直连。

### 7.2.1 请求、确认与回执

浏览器普通请求使用 UTF-8 JSON，文件上传使用受限二进制流。路径标识、正文和查询参数中重复声明的对象必须一致。读取请求用查询参数传递 `farm_id`，写请求在正文携带，二进制上传以查询参数传递范围。

登录以外的变更使用 Idempotency-Key 传递 `operation_id`，使用 X-CSRF-Token 传递会话防伪值。

登录也校验来源，成功后轮换会话。访问日志不写入 Cookie、口令或防伪令牌。

**确认。** 按《Web App 页面设计规范》第 7.8 节识别需确认的操作。POST /confirmations 对实际动作执行只读预检，返回 `confirmation_id`、`expires_at`、受影响风场、对象清单、数量、版本和关键差异。

确认绑定登录主体、会话、动作、目标、基准与业务载荷摘要。最终请求引用 `confirmation_id`。按字段名排序规范化对象，保持有序数组顺序，无序对象集合按唯一键排序。

省略、空值及零值分开，文件按已验证字节摘要绑定。过期、目标漂移或重复用于另一操作返回 409。首次受理与消耗确认同事务。核对单生成不需要递归确认。

现有试验的安全中止按第 8.5 节独立鉴权，不能因确认存储不可写而阻断。同一操作重试先鉴权并查既有记录，匹配时直接返回原回执，不再消耗确认。

**本地编辑。** POST /project/changes 的 `base_digest` 和非空 changes 为必填。

每项由 kind、action、key、values 组成，action 限 create、update、delete。创建由服务端按模型生成代理键，业务自然键显式提供。

修改只传实际变更字段，删除不携带 values。按资源白名单、复合主键与关联风场逐项授权，整批校验外键及业务引用。未知字段、越权或任一项失败整笔回滚，错误标明项序号和字段。

成功返回新 `base_digest` 和受影响键。新增风场统一走 /admin/farms，禁止通过普通批改重复开放创建入口。

**异步操作。** 受理返回 Location 指向 /api/operations/{id}。每个分项返回 `target_id`、state、`observed_at` 和可用的下游标识、原因及实际状态。

下游没有请求 ID 字段时只在本地关联，不伪造协议字段。受理后超时由操作状态报告 UNKNOWN，禁止把 HTTP 超时作为重新提交许可。GET 只查证并返回已知进度，不发起新的业务变更。

### 7.2.2 浏览器观测流

GET /observations 使用同源 SSE，按订阅对象授权。事件类型为 snapshot、data、gap、closed。

服务端保留每个来源的服务 ID、运行实例、主题及序号，64 位序号用十进制字符串传输。不同主题序号不能合并排序。实例切换、WatchGap、浏览器队列溢出或重连无法续接时显式标缺口并重建快照。

Last-Event-ID 只用于核验连续性，不能承诺历史补发。取消、撤权和风场切换立即释放关联订阅，旧连接迟到数据不得写入新对象视图。

**分析请求。** method 枚举 spectrum、distribution、identification、association、prediction、clustering、anomaly、attribution、comparison、regime、residual、fatigue，params 只允许对应方法字段。

依次为窗长与重叠、箱宽与分位列表、输入输出角色与阶次、相关方法与滞后上限、目标与分类或回归、主成分数及簇数、基准窗与阈值、故障 ID 与候选点、参考设备、分箱边界与载荷角色、曲线版本、材料曲线版本与应力单位。

窗口和阶次为正，重叠小于窗长，分位限 0～1，分箱递增。超范围返回 400 和字段位置。任务状态限 queued、running、succeeded、failed、cancelled，progress 为 0～1，结果含 summary、`file_id`、coverage、gaps 与 engine。下载按原对象与当前权限重新鉴权。

**采集质量。** 历史展示保留实际采集时刻。实时质量按原始采集时间和有效期判断，到期即失效。迟到但仍新鲜的合格数据可用，较旧的事件不得回退监控水位。

**缓存边界。** 页面缓存按授权主体与过滤条件隔离，命中不绕过授权。录波按采集源和点表版本使用有界时间环，分析仅复用相同快照、质量掩码和参数摘要的只读结果。

每个写入以资源绑定的 `ttl_ms`、`quota_bytes` 和 `rate_limit` 校验，超额直接降级，不允许全库驱逐。共享 Redis 时独立凭据和连接池，生产键只读，禁止 Web 执行管理命令。

## 7.3 公共接口实现和错误映射

Web Server 作为 Common 客户端使用九项能力，浏览器接口不注册为业务 CommonService。身份、能力、就绪、诊断、指标和事件分别调用 GetServiceInfo、GetCapabilities、GetServiceStatus、Diagnose、GetMetrics 和 GetEvents。

服务 ID 与 `runtime_instance_id` 只从 GetServiceInfo 读取，运行状态与 `config_hash` 由 GetServiceStatus 提供。

加载与确认分用 ReloadConfig、GetConfig 和 GetServiceStatus，Watch 仅转发受限主题。

无效请求 400，未认证 401，无权 403，对象不存在 404，冲突 409，依赖未满足 412，超额 429，下游不可用 503，超时 504。下游超时保留未知副作用。

## 7.4 控制历史查询

控制历史接口沿用风场授权、时间及设备约束、签名游标和快照。支持命令、请求、周期和阶段过滤，禁止跨风场关联。纳秒用十进制字符串，明确未同步、截断、无证据及归档延迟。只读历史查询不获得控制凭据。

## 7.5 部署与人工控制

单机部署范围、引擎归属与隔离取证按[Deployment 设计](Deployment_软件设计.md)第 10 章执行。

设备人工控制按[EnergyManager 设计](EnergyManager_软件设计.md)第 1 章逐轴互斥。以服务端裁决为准，展示拒绝原因，不允许绕过授权。

## 7.6 运行记录权限与导出

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 7-3 运行记录权限与导出</p>

| Input | Output |
|---|---|
| actor:q、action:I、`object_id`:q、`request_digest`:B[] | result:B、`elapsed_us`:I |

规定的特权操作逐次保留脱敏副本。先完成本地安全审计，不可写时拒绝特权变更。副本失败只告警。任务管理沿用权限校验，历史读取限定风场。

运行记录查询中父记录、事件、对象等长整型身份以十进制字符串返回。保留空值与测量数值类型，禁止经浮点中转。

## 7.7 管理接口的权限与副作用

<p class="table-caption">表 7-4 管理接口的权限与副作用</p>

| 操作 | 审查入口 | 失败边界 |
| --- | --- | --- |
| 读取任务 | 风场、任务定义、查询权限 | 拒绝跨域对象或不匹配定义 |
| 启停任务 | 动作权限、对象范围、确认标识 | 迟到结果绑定原意图，不自动重发 |
| 项目修改 | 基准摘要、事务、发布与工作库隔离 | 并发基准变化拒绝覆盖 |
| 导出与历史 | 授权对象、分页与响应尺寸 | 不能用截断结果声明完整 |
| 风场切换 | 会话和对象归属 | 旧会话的结果不得覆盖新状态 |

# 8. 专题技术设计

## 8.1 工作库、字典与首次启动

构建时从批准的 deploy/windhub_configuration.sqlite3 只读副本按 Configuration 离线迁移流程在隔离构建目录生成目标版本，校验成功后封装镜像内必备的 `original_db`，记录结构版本与文件摘要。

禁止在源文件上初始化、迁移、建索引或写测试数据。服务运行不依赖宿主仓库路径。工作卷已有库优先，否则在排他初始化锁内复制原始库至同目录临时文件，验证后原子重命名。

Mock 使用隔离副本复现相同生命周期。无设备与风场时返回空选择，有风场时恢复本人仍获授权的有效选择，否则在授权集合中按稳定主键选首项，集合为空时不暴露其他风场。新增风场以核验唯一的请求主键追加，保留全部既有记录。

字典按正式结构枚举单位、物理量、业务点、协议、点表及关联。基础记录作为主集，禁止因无实例、未映射、缺可选关联或默认风场而丢失全局记录。按主键消除连接扩行，保留全部关联明细。对每类数据同快照比对源记录数、主键集合与分页并集。批改所属测点集或分组必须校验整个引用闭包。

上传先校验大小、真实 SQLite 格式、结构版本、完整性、外键、所需视图及业务关联。隔离打开、禁用扩展、拒绝未知结构。候选必须是独立完整的单文件，拒绝依赖未提交 WAL 或外部附件的副本。切换前冻结其他写者并确认旧版可恢复。失败恢复旧库并重新打开，重启时依据持久化切换标记和已验证备份恢复，禁止把临时文件当新项目。

### 8.1.1 工作快照与切换

一个部署域只有一个活动工作库。管理库保存活动代号、快照文件、文件摘要、来源、创建者与时间。工作库和旧版本使用不同文件，现场编辑在私有副本中完成，不直接改动正在被读取的已提交版本。

写者锁内比较 `base_digest`，编辑验证通过后生成一致单文件、关闭写连接、同步文件并在同目录原子改名，确认目录持久化后，在一次管理库事务内切换活动指针、保存变更回执与审计。

提交后才向读取者公布新版本。后台备份和下载持有只读版本引用，释放后才能回收旧文件。

首次初始化必须同时满足管理库无历史项目、工作路径不存在活动库或遗留恢复文件、原始库可验证。已有受管工作卷首次接入时先验证现有工作库并登记，不能创建空库遮蔽。

若已有历史但文件丢失、摘要不符或存在未完成切换，进入恢复流程。指针提交前崩溃仍以旧版为准，已落盘的孤立候选仅隔离；指针提交后崩溃按回执返回已提交版本。不得按文件修改时间猜测活动版本。

POST /project/imports 接收上传流，或以 JSON 指定从已登记 Configuration 的 ExportDatabase 取得副本，两种来源互斥。

校验通过返回 `import_id`、字节数、候选摘要、结构版本和风场差异。POST /project/import 绑定暂存主体、候选摘要、`base_digest` 与确认标识，重新验证全部受影响范围再切换。

普通上传不能绕过旧库基准。损坏或丢失时，恢复入口按管理库记录的最后基准、故障标识和备份摘要单独确认，保留故障原件。导入、编辑、下载均不触发正式发布。

### 8.1.2 字典资源与完整性

资源类别只映射到已登记模型，SQL 标识符不得由请求构造。下表依据 Configuration 结构 现行结构。括号中的字段共同组成一条记录的身份。

<p class="table-caption">表 8-1 字典和关系读取基准</p>

| 资源 | 源表与完整主键 | 读取约束 |
| --- | --- | --- |
| 单位、物理量、数据类型 | `meta_unit`(unit)、`meta_quantity`(name)、`meta_datatype`(dtype) | 分别计数，不用被引用次数替代 |
| 协议与类型映射 | `meta_protocol`(protocol)、`meta_protocol_datatype`(protocol, `raw_dtype`) | 无类型映射的协议仍可见 |
| IEC 104 类型与传送原因 | `meta_iec104_type`(name)、`meta_iec104_cot`(code) | 按源表键展示全部记录 |
| 业务点、测点集与测点 | `pt_business_point`(name)、`pt_set`(id)、`pt_point`(name, `set_id`) | 同名不同集的测点独立返回 |
| 测点分组及成员 | `pt_group`(group)、`pt_point_group`(`point_name`, `point_set_id`, group) | 允许空组和一对多归属 |
| 点表及成员 | `pt_table`(name)、`pt_member`(`table_name`, `point_name`, `point_set_id`) | 空点表可见，成员数单列 |
| 协议扩展 | `pt_point_ext_ads`、`pt_point_ext_iec104`、`pt_point_ext_modbus`，均以 (`point_name`, `point_set_id`) 定位 | 缺少扩展不删除基础测点，扩展分协议核对 |

无筛选时按完整主键稳定分页，用户排序追加完整主键作为同值排序依据。先取主集页，再按页内键批量取关联，不在展开行上分页。全局字典读权限独立于风场选择，限定风场的设备、分组和任务另行过滤。

批改测点集须在同一事务同步核对点表成员、分组、协议扩展及任务引用，目标集重名或任一引用不合法时全部拒绝。替换分组列表与追加、移除分别表达，未提交字段保持原值。

## 8.2 发布与对账

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant U as 管理员
    participant W as Web 服务
    participant C as 配置服务
    participant M as 目标服务
    U->>W: 确认整库范围及基准
    W->>C: 核对现状与导出备份
    C-->>W: 正式摘要及一致副本
    W->>C: 提交已校验快照
    C-->>W: 提交结果
    W->>C: 复查正式摘要
    W-->>U: 正式库状态与待通知项
    U->>W: 确认通知范围
    W->>M: 重新加载
    M-->>W: 逐项结果
    W->>M: 查询实际生效配置与实例
    W-->>U: 已确认与待查项
```

<p class="figure-caption">图 8-1 发布与运行实例确认</p>

工作摘要取冻结的一致性备份文件 SHA-256。相同工作快照复用同一备份，无变更不得通过再次序列化产生伪冲突，冻结副本后以该文件为发布输入。

正式摘要仅由 Configuration 按全局业务 View 算法给出。备份、实际提交前及完成后分别检查目标身份、结构及正式摘要。

预检不具备跨客户端原子比较交换能力，整库恢复仅在独占维护窗口执行，无法排除并发写入则阻止发布。第三方变更或超时后先回读，无法归属则人工复核。

通知前核对发布记录所引用的冻结快照和当前正式目标。后续工作草稿与发布版本分列，禁止将新草稿的摘要或目标列表套用到旧发布。每个实例保留 `RELOAD_APPLIED`、`RELOAD_UNCHANGED`、`RELOAD_FAILED` 或 `RELOAD_RESTART_REQUIRED` 原始枚举，回读服务 ID、运行实例、就绪及有效摘要后才计确认。操作员必须另行批准重启。恢复旧版也走独立发布流程。

<p class="table-caption">表 8-2 发布依据与确认条件</p>

| 阶段 | 读取或执行 | 阻断条件 |
| --- | --- | --- |
| 冻结候选 | 锁定工作文件摘要及结构，按《Configuration Service 软件设计》表 7-2 的全局业务 View 规范化算法生成预期业务摘要 | 版本、必需对象、外键、业务闭包或内容校验失败 |
| 正式预检 | GetDatabaseInfo 取得 ready、`schema_version` 和 `config_hash`。CheckDatabase 只检查当前正式库 | 实例不符、正式基准漂移、结构或完整性异常 |
| 独占与备份 | 取得域内发布锁，确认其他写入口已隔离，ExportDatabase 后校验备份及正式基准 | 缺少可恢复备份、独占条件丧失或目标漂移 |
| 提交 | 最后复查实例与基准，再发送 RestoreDatabase，记录 restored、`schema_version`、message | 数据流中断或结果未知时禁止重发 |
| 正式确认 | 回读 GetDatabaseInfo 与 CheckDatabase，核对正式摘要和预期业务摘要 | 物理文件摘要不能替代业务摘要，结果无法归属时保留 UNKNOWN |
| 实例确认 | GetServiceInfo、GetServiceStatus、GetConfig，再查 GetServiceInfo | 前后实例不同、角色不匹配、未 READY 或两份生效摘要任一不符时不计入已确认 |

导出和恢复均以一帧 DatabaseFileHeader 开始，随后仅传 data 分块。核对 `total_size_bytes`、`sha256_hex`、`schema_version`，拒绝重复头、截断、超限和散列不符。

导出文件摘要只验证传输和备份完整性。候选预期业务摘要只用于对照，正式生效事实仍由 Configuration 返回。工作库与正式库业务摘要相同也不能据此断定所有源表字节一致。

ReloadConfigRequest 只携带 `request_id`，无法指定历史版本。通知发出前和发出后均检查当前正式摘要。若期间正式版本变化，逐项保留实际版本并标待核对。下游未返回时不伪造四态结果。对重启后的新实例重新取证，旧实例的加载回执只能作为历史记录。发布成功、通知完成和当前全部生效是三个独立事实。

## 8.3 部署计划、服务与任务

EE 的 GetTaskState 与 SetTaskState 分别使用查询及任务身份。服务未声明方法、未配置操作凭据、缺少可信修订及未就绪应分别提示，均不发起控制调用。界面和日志不得回显凭据。

服务器及基础设施只在应用部署维护。主机记录标识、地址、受控凭据引用及连通性。固定模块角色清单来自 Deployment，两个网关角色分别占位。EE 可选，同一角色不重复分配。中间件按实例 ID 绑定，外部应用只能登记与探测。Compose 导入仅形成经校验的计划，逐项检查镜像、主机、端口冲突、卷、网络、CPU 和内存。

单项和全部部署使用同一操作模型。Configuration 优先创建，受管依赖失败只阻断相关项。部署阶段调用 Deployment.create_stopped 只创建停止的容器，不执行启动。

首次显式启动调用 Deployment.start_managed 并落实重启策略，核对容器与业务 READY。主机失联时子项标为不可达并保留最后观测时间。应用删除、停止或重建需标明对象与影响范围。

采集、分发、网关、指令、生成及评价任务分别解析所属服务与能力。配置许可、运行意图、实际状态分列。服务未就绪时禁用其启停动作，执行前重查实例、权限、任务与生效配置。编辑或删除活动任务前先核实对应任务已停止，禁止以删除配置代替现场中止。

### 8.3.1 部署执行范围

保存计划生成 `plan_digest`，绑定主机、角色、实例、镜像摘要、端口、卷、网络、资源上限、重启策略和受控输入文件。单项与全部动作均以确认时展开的目标集执行。

执行前如有漂移，拒绝受影响操作并要求重新核对。先按主机和项目隔离，再按依赖顺序创建。外部实例无容器操作权限，探测失败只影响依赖项。

两个 Redis 可使用相同类型，但必须以不同实例 ID 选择，禁止按类型取首项。

已存在且配置一致的容器直接报告现状，不强制停机或重建。Docker 已运行与业务就绪分别读取。全部部署不自动启动。对支持单服务停止的业务对象，调用 Deployment.operate_service，限定已确认的服务和动作。

仅在明确请求停止整个业务项目、核对全部受影响对象并取得域权限时才调用 Deployment.down。不得用项目级停止模拟单项停止。当前适配器不能提供的单项操作返回能力缺失，不扩大执行范围。

### 8.3.2 任务绑定与实际状态

<p class="table-caption">表 8-3 任务到下游能力的映射</p>

| 配置资源 | 读取依据 | 可执行动作和边界 |
| --- | --- | --- |
| `task_collector` | Collector.GetTask | StartTask、StopTask，实时与可靠实例分别绑定 |
| `task_delivery` | Sink.GetDelivery | StartDelivery、StopDelivery，按分发目标定位 |
| `task_gateway` | Industrial Gateway.GetGateway | StartGateway、StopGateway，按已批准角色解析 G1 或 G2 |
| `task_commander` | Commander.GetTaskState | SetTaskState 设定意图，DRAINING 时继续核对未决项，禁止用进程启停代替 |
| `task_data_generator` | Data Generator.ListScenarios、GetGeneration | StartGeneration 使用 `scenario_id`，StopGeneration 使用受理后绑定的 `generation_id` |
| `task_evaluation` | EnergyEvaluator.GetTaskState | SetTaskState 明确填写 start，通过运行评价入口操作 |

任务查询与操作遵循第 7.2 节的 farm、table、hash 和 id 契约。实际端点由服务端解析。先核对当前工作项与服务已加载的任务定义，未发布的新任务只展示配置。

重新读取身份、能力和 `RUNTIME_READY`，核验唯一归属、许可、运行状态与授权。无可信修订时不得伪造 `expected_revision`，也不能以文件摘要替代。调用后回读任务事实，accepted 不代表已经启动或停止。

页面每秒刷新可见任务，合并同范围的并发只读请求，拒绝旧实例或旧风场返回的延迟结果。失联时显示未知和最后观测时刻，不推断已停。缺少任务级能力时禁用相应动作并说明原因。无可独立停止接口的绑定变更须先确认业务已退出或按所属模块的维护条件隔离。Mock 的状态接口只用于隔离预览，不作为正式 RPC 实现证据。

## 8.4 试验、评价与配置提示

试验方案明确目标、工况、重复次数、参数范围、算法、上限及恢复条件。Web 只提交已确认快照，EM 对每轮控制准入和恢复负责。浏览器掉线后按原 ID 查证。EE 只读关联试验证据，禁止从分析推荐自动写入现场。以来源时钟、周期和请求关联采集、中间量、提交及实际发令。缺少某段时保留空轨。

<p class="table-caption">表 8-4 缺项提示与可用功能</p>

| 缺失项 | 配置入口 | 保留能力 |
| --- | --- | --- |
| 工作库损坏 | Admin → 基本配置 → 项目设定 | 授权恢复、独立部署和诊断 |
| 尚无风场 | Admin → 基本配置 → 项目设定 | 新建风场、独立部署和诊断 |
| 单位、点表、协议或对象绑定 | Admin → 基本配置 → 配置关系图 | 查看已有配置并定位缺项 |
| 采集任务、Kafka 或业务值分发任务 | Admin → 任务管理及系统监控 → 应用部署 | 继续编辑方案 |
| EE 未部署或未启动 | Admin → 系统监控 → 应用部署 | 规则草稿和独立监控 |
| 历史存储或覆盖不足 | 应用部署或数据治理中的保留范围 | 事件与指标摘要 |
| 依据或阈值 | 能量管理 → 运行评价 → 评价规则 | 工程指标，不下合同结论 |

只在确认配置缺失时返回引导，区分未配置、空结果、无权、失联和真实执行失败。有权用户可定位对应对象，无权用户只显示可联系的管理角色。

**页面能力。** GET /project 和业务页面可用的摘要响应携带 capabilities。每项给出 action、available、`reason_code`、missing、destination。

missing 是有权查看的缺项对象列表，destination 是登记的页面标识和定位键，由前端解析为站内入口，不接受外部跳转地址。

多项缺失时先列能解除后续阻塞的上游项，保留已填写内容。读取能正常完成时返回 200，空结果 items 为空数组。写请求到达时若依赖已变化，服务端返回 412 并沿用相同引导结构。

权限不足不泄露对象及配置详情，依赖失联保留最后观测时间，禁止把通信故障提示成要求重新配置。

**调试与评价边界。** 试验启动传递 `plan_id`、`farm_id`、`config_hash`、`expires_at` 和 `confirmed_device_ids`，方案内容由 EM 读取已生效版本。

原请求 ID 用于断线查证。中止按 `trial_id` 和原因独立授权，不要求 EE、Storage、原启动方案或新的进入条件可用。

评价规则编辑走工作库事务，历史试算只引用已发布版本。没有 Storage 时仍可查询结果、证据和按范围删除。试算和重算必须读取真实历史。启动回执丢失时按方法和原请求号回查。

## 8.5 身份、审计与故障隔离

账户 ID 服务端生成。凭据只保留带盐的自适应口令摘要，登录限速，使用 Secure、HttpOnly、SameSite 会话 Cookie，写操作验证来源与防伪令牌。会话撤销时终止订阅、导出下载及未发请求。管理权限、试验权限、评价复核和发布权限分别授予。整库下载需域级授权，普通风场读取不含其他风场。

审计对象包括登录、用户权限、配置文件、数据治理、部署、任务、试验和重算。记录请求及结果时间、对象、动作、操作者、操作 ID 和变更摘要，禁止记录口令、会话或明文密钥。

审计不可写时禁止新特权变更，安全中止走独立应急路径。只有当前身份、试验归属和中止权限均可验证时，才能以稳定请求 ID 转交 EM.AbortTrial。

该路径不依赖不可写的 Web 审计记录，不突破 EM 鉴权。恢复后按原标识和可得的 EM 证据补记，证据不足保持 UNKNOWN。后端服务不得依赖 Web 审计成功才执行自身安全保护。

**账户与会话。** 首位管理员通过部署侧一次性受控引导建立，成功即关闭初始化入口。禁止内置通用口令。个人资料仅允许修改姓名、联系方式及本人密码，账号 ID、角色与授权范围不可自改。

变更本人密码先校验当前身份凭据，受限管理员不得授出超出本人管理范围的权限。禁止停用最后一位有效域管理员。注销、停用、密码或授权变化使旧会话失效。

授权判断覆盖读写、操作进度、订阅、审计和文件领取，每次实际发送前复核。

**审计和下载。** 按主体、操作 ID、时间和对象检索。配置变更记录工作摘要、变更键与脱敏差异，控制类操作记录确认范围、下游请求及实际回执。

导出按授权范围冻结过滤条件和时间，生成及领取分别核验权限。导出文件放在非静态目录，访问绑定主体和期限，撤权或到期立即阻止后续访问并清理临时文件。

审计按部署域内单调序号追加，记录前条摘要和本条规范内容的 SHA-256，重启核验顺序和摘要连续性。该检查用于发现缺段或损坏，不能单独证明不可篡改。管理库和工作卷分别备份，只有恢复基准可对应时才能恢复写入。

**诊断和凭据。** 诊断仅允许部署域批准的主机或网段与登记能力，限制范围及并发，结果独立授权。浏览器不能提交任意执行参数。上传的部署计划不得携带明文密钥或改变凭据归属。只有适配器在调用时解析凭据引用，不向页面回显秘密。

**模块化单体。** Identity 校验身份，Project 维护工作库与正式快照，Deployment 调用部署库，Monitoring 用 nats-py 独立订阅 Collector 样本并用 redis-py 读取 Sink 业务值，Alarm 判定事件，Fault 关联厂家代码与停机，Recording 冻结录波，Energy 代理控制与评价，Exploration 调度分析，Governance 计算覆盖与血缘，Audit 记录授权和结果。

FastAPI 与 Uvicorn 单进程持有单写队列，阻塞文件操作交有界线程池。计算子进程只读隔离的列式输入，禁止持有服务连接。按风场串行更新状态，页面订阅与常驻消费独立。

**管理库。** management.sqlite3 位于 `audit_dir`。两库分别初始化、备份和恢复，均以 `user_version` 1、外键开启、WAL、FULL 同步和单写者运行。时间整数为 UTC 毫秒。快照及明细 BLOB 使用对应接口的规范 UTF-8 JSON，禁止存明文凭据。

```sql
PRAGMA user_version=1;
CREATE TABLE account(id TEXT PRIMARY KEY,name TEXT NOT NULL,password_hash TEXT NOT NULL,phone TEXT,email TEXT,enabled INTEGER NOT NULL CHECK(enabled IN(0,1)),version INTEGER NOT NULL) STRICT;
CREATE TABLE role(id TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL) STRICT;
CREATE TABLE permission(role_id TEXT REFERENCES role,action TEXT,PRIMARY KEY(role_id,action)) STRICT;
CREATE TABLE domain_grant(user_id TEXT REFERENCES account,role_id TEXT REFERENCES role,domain TEXT,PRIMARY KEY(user_id,role_id,domain)) STRICT;
CREATE TABLE grant_scope(user_id TEXT REFERENCES account,role_id TEXT REFERENCES role,farm_id TEXT,PRIMARY KEY(user_id,role_id,farm_id)) STRICT;
CREATE TABLE session(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES account,csrf_hash TEXT NOT NULL,expires_ms INTEGER NOT NULL,last_ms INTEGER NOT NULL,revoked_ms INTEGER) STRICT;
CREATE INDEX session_user ON session(user_id,expires_ms);
CREATE TABLE preference(user_id TEXT PRIMARY KEY REFERENCES account,farm_id TEXT,settings BLOB NOT NULL) STRICT;
CREATE TABLE workspace(id TEXT PRIMARY KEY,domain TEXT NOT NULL UNIQUE,active_path TEXT NOT NULL,digest TEXT NOT NULL,generation INTEGER NOT NULL) STRICT;
CREATE TABLE snapshot(id TEXT PRIMARY KEY,workspace_id TEXT NOT NULL REFERENCES workspace,digest TEXT NOT NULL,path TEXT NOT NULL,source TEXT NOT NULL,actor TEXT NOT NULL,created_ms INTEGER NOT NULL,expires_ms INTEGER) STRICT;
CREATE TABLE operation(domain TEXT,id TEXT,actor TEXT NOT NULL,action TEXT NOT NULL,scope TEXT NOT NULL,fingerprint TEXT NOT NULL,state TEXT NOT NULL,created_ms INTEGER NOT NULL,reply BLOB,PRIMARY KEY(domain,id)) STRICT;
CREATE TABLE operation_item(domain TEXT,op_id TEXT,action TEXT,target TEXT,request_id TEXT,instance TEXT,state TEXT NOT NULL,receipt BLOB,PRIMARY KEY(domain,op_id,action,target),FOREIGN KEY(domain,op_id) REFERENCES operation) STRICT;
CREATE INDEX operation_open ON operation(state,created_ms);
CREATE TABLE confirmation(id TEXT PRIMARY KEY,actor TEXT NOT NULL,session_hash TEXT NOT NULL REFERENCES session,fingerprint TEXT NOT NULL,scope BLOB NOT NULL,expires_ms INTEGER NOT NULL,consumed_by TEXT) STRICT;
CREATE TABLE publication(id TEXT PRIMARY KEY,snapshot_id TEXT NOT NULL REFERENCES snapshot,domain TEXT NOT NULL,op_id TEXT NOT NULL,expected_hash TEXT,actual_hash TEXT,state TEXT NOT NULL,targets BLOB NOT NULL,FOREIGN KEY(domain,op_id) REFERENCES operation) STRICT;
CREATE TABLE deployment_plan(id TEXT PRIMARY KEY,domain TEXT NOT NULL,digest TEXT NOT NULL,actor TEXT NOT NULL,plan BLOB NOT NULL,created_ms INTEGER NOT NULL,UNIQUE(domain,digest)) STRICT;
CREATE TABLE audit_anchor(domain TEXT PRIMARY KEY,last_archived_seq INTEGER NOT NULL CHECK(last_archived_seq>0),last_archived_hash TEXT NOT NULL CHECK(length(last_archived_hash)=64)) STRICT;
CREATE TABLE audit(id TEXT PRIMARY KEY,seq INTEGER NOT NULL CHECK(seq>0),previous_hash TEXT NOT NULL CHECK(length(previous_hash)=64),entry_hash TEXT NOT NULL CHECK(length(entry_hash)=64),actor TEXT NOT NULL,domain TEXT NOT NULL,farm_id TEXT,op_id TEXT,at_ms INTEGER NOT NULL,action TEXT NOT NULL,object_key TEXT NOT NULL,result TEXT NOT NULL,detail BLOB NOT NULL,UNIQUE(domain,seq)) STRICT;
CREATE INDEX audit_range ON audit(farm_id,at_ms,id);
```

**业务库。** business.sqlite3 位于 `business_dir`。关联管理库只用稳定操作键和主体快照，文件路径相对受管根目录。

```sql
PRAGMA user_version=1;
CREATE TABLE alarm(id TEXT PRIMARY KEY,farm_id TEXT NOT NULL,device_id TEXT NOT NULL,rule_id TEXT NOT NULL,rule_snapshot BLOB NOT NULL,start_ms INTEGER NOT NULL,end_ms INTEGER,close_reason TEXT CHECK(close_reason IN ('recovered','retired')),severity TEXT NOT NULL,version INTEGER NOT NULL,UNIQUE(device_id,farm_id,rule_id,start_ms),CHECK((end_ms IS NULL)=(close_reason IS NULL)),CHECK(end_ms>=start_ms)) STRICT;
CREATE UNIQUE INDEX alarm_open ON alarm(farm_id,device_id,rule_id) WHERE end_ms IS NULL;
CREATE TABLE transition(alarm_id TEXT REFERENCES alarm,seq INTEGER,at_ms INTEGER NOT NULL,kind TEXT NOT NULL,source_key TEXT NOT NULL,detail BLOB NOT NULL,PRIMARY KEY(alarm_id,seq),UNIQUE(alarm_id,kind,source_key)) STRICT;
CREATE TABLE acknowledgement(alarm_id TEXT PRIMARY KEY REFERENCES alarm,actor TEXT NOT NULL,at_ms INTEGER NOT NULL,comment TEXT NOT NULL,op_id TEXT NOT NULL UNIQUE) STRICT;
CREATE TABLE fault(id TEXT PRIMARY KEY,alarm_id TEXT REFERENCES alarm,farm_id TEXT NOT NULL,device_id TEXT NOT NULL,vendor_code TEXT NOT NULL,start_ms INTEGER NOT NULL,end_ms INTEGER,detail BLOB NOT NULL) STRICT;
CREATE TABLE device_interval(farm_id TEXT,device_id TEXT,axis TEXT,start_ms INTEGER,state TEXT NOT NULL,end_ms INTEGER,config_hash TEXT NOT NULL,PRIMARY KEY(farm_id,device_id,axis,start_ms)) STRICT;
CREATE UNIQUE INDEX device_open ON device_interval(farm_id,device_id,axis) WHERE end_ms IS NULL;
CREATE TABLE downtime(id TEXT PRIMARY KEY,farm_id TEXT NOT NULL,device_id TEXT NOT NULL,start_ms INTEGER NOT NULL,end_ms INTEGER,fault_id TEXT REFERENCES fault,reason TEXT) STRICT;
CREATE TABLE production(farm_id TEXT,device_id TEXT,period_ms INTEGER,metric TEXT,value REAL,unit TEXT NOT NULL,coverage REAL NOT NULL,source TEXT NOT NULL,PRIMARY KEY(farm_id,device_id,period_ms,metric)) STRICT;
CREATE TABLE quality_event(id TEXT PRIMARY KEY,farm_id TEXT NOT NULL,device_id TEXT NOT NULL,point_id TEXT,start_ms INTEGER NOT NULL,end_ms INTEGER,reason TEXT NOT NULL,evidence BLOB NOT NULL) STRICT;
CREATE INDEX quality_range ON quality_event(farm_id,start_ms,id);
CREATE TABLE monitor_cursor(farm_id TEXT,source TEXT,device_id TEXT,rule_id TEXT,watermark_ms INTEGER NOT NULL,state BLOB NOT NULL,PRIMARY KEY(farm_id,source,device_id,rule_id)) STRICT;
CREATE TABLE artifact(id TEXT PRIMARY KEY,farm_id TEXT NOT NULL,owner TEXT NOT NULL,path TEXT UNIQUE NOT NULL,digest TEXT NOT NULL,size_bytes INTEGER NOT NULL,expires_ms INTEGER NOT NULL,state TEXT NOT NULL) STRICT;
CREATE TABLE recording(id TEXT PRIMARY KEY,plan BLOB NOT NULL,start_ms INTEGER NOT NULL,end_ms INTEGER NOT NULL,file_id TEXT REFERENCES artifact,gaps BLOB NOT NULL,state TEXT NOT NULL) STRICT;
CREATE TABLE recording_event(recording_id TEXT REFERENCES recording,alarm_id TEXT REFERENCES alarm,PRIMARY KEY(recording_id,alarm_id)) STRICT;
CREATE TABLE analysis_plan(id TEXT,version INTEGER,farm_id TEXT NOT NULL,actor TEXT NOT NULL,name TEXT NOT NULL,method TEXT NOT NULL,params BLOB NOT NULL,PRIMARY KEY(id,version)) STRICT;
CREATE TABLE analysis_job(id TEXT PRIMARY KEY,plan_id TEXT NOT NULL,version INTEGER NOT NULL,op_id TEXT NOT NULL UNIQUE,input BLOB NOT NULL,state TEXT NOT NULL,progress REAL NOT NULL,created_ms INTEGER NOT NULL,ended_ms INTEGER,FOREIGN KEY(plan_id,version) REFERENCES analysis_plan) STRICT;
CREATE INDEX job_pending ON analysis_job(state,created_ms);
CREATE TABLE analysis_result(job_id TEXT PRIMARY KEY REFERENCES analysis_job,summary BLOB NOT NULL,file_id TEXT REFERENCES artifact,engine TEXT NOT NULL,digest TEXT NOT NULL) STRICT;
```

**监控事务。** 汇总量优先采用计量差，复位分段，缺失标空。状态变更同事务关闭旧区间并新开，停机原因关联故障。规则按事件时刻选版，水位、持续计时、事件、迁移、故障与录波意图同事务提交。

确认只追加 acknowledgement，恢复只写闭合时间与 recovered 原因，确认与闭合各自原子递增 version，先恢复仍可确认。

新版本按生效边界切换，旧开放事件以规则退役原因终止跟踪，禁止伪报设备恢复。重启按未结键和游标续算，离线段仅用同版 Storage 实存样本按源序去重补算，标注历史补算且不重发通知。

无覆盖时登记 `quality_event` 并重置连续计时，首次新样本重新判定，禁止推断离线段正常。录波在限额环形缓冲按源时钟截取，同设备同方案触发在合并窗内延长至最大时长，超出拆段，缓存失效记缺口。

**计算与治理。** Polars 按源时标排序、去重、对齐和单位核验。冻结点表、窗口、质量掩码、随机种子、算法参数与库版本。

时频分析用 SciPy Welch，明确采样率、窗和重叠；概率统计输出样本量、分位和直方；系统辨识用 Statsmodels ARX 按时间留出验证，输出阶次和残差；

关联分析选 Pearson 或 Spearman 并报告滞后；判别与回归用分类混淆矩阵或回归误差；降维聚类用标准化 PCA 和 KMeans，报告解释率与簇数。

后两类用 scikit-learn。缺样分段，常量、样本不足、非等间隔频谱输入返回原因。异常识别用稳健残差阈值，故障归因按先后及相关性列候选，对比验证对齐同工况，工况归集按边界分箱并给载荷谱，模型偏差对照指定曲线，疲劳损伤用 rainflow 和适用 S-N 曲线累计 Miner 损伤，缺材料参数只出循环谱。

相关性不得定性为因果。结果用 PyArrow 保存，表格导出用 XlsxWriter 禁公式解析。队列满返回 429，超限终止子进程并清理临时文件，重启中断任务标失败，既有结果可查。

**生命周期。** 角色撤销与会话作废同事务。管理操作先存意图，业务提交后按 `op_id` 补记审计。缓存键含风场、授权摘要、正式版本、输入及算法摘要，权限变更立即失效。

页面缓存故障回源并限流，分析缓存失败重读结果库，录波缓存失败仅保留可证明片段。默认告警、故障、统计及审计 730 天，分析结果 30 天，录波按方案，下载按导出期限。

按总体架构逐库备份、恢复与容量治理，人工保全和未结优先。文件先令索引不可下载，再删除并核查孤儿，失败可重试。

**点位审核。** POST /project/approvals 要求点位审核权限、`farm_id`、非空 `policy_ids`、`base_digest` 和 `confirmation_id`。

服务端重读当前工作副本、核对依赖和用途、逐项计算绑定摘要，取本次会话主体与 UTC 毫秒写入策略。成功返回 200、`base_digest` 与审核键，版本冲突 409，缺少元数据 412，整批失败不落部分结果。

禁止 /project/changes 直接写入审核字段，审计保留原摘要、对象、用途和新摘要。发布前逐项核对，批量导入不自动授信。

**一致性与授权。** `domain_grant` 只授权部署域动作，空项目初始化不依赖风场。`grant_scope` 只授权指定风场，禁止空串或通配表达全域。

替换工作库时不得沿用同名新对象的旧权限，核对项目归属后重新授权。导入、发布、备份与返回整库的新增操作都先核对全域动作和全部现存对象的访问许可，未通过不得提交。

受控 Web 身份的个人操作由认证会话提供，禁止从浏览器透传下游凭据或自由指定操作点。/commands 的 `operation_id` 是业务策略键，HTTP 幂等键独立保存为 operation.id，生成稳定 `request_id`。

按设备、任务、操作版本解析 Commander 点与 `expected_revision`，拒绝客户端覆盖；有功无功独立目标和解除仅走 /energy/target。

管理库单写事务按 domain 取 audit 与 `audit_anchor` 两处最高序号加一，自 1 开始，首条 `previous_hash` 为 64 个零，后续等于前条 `entry_hash`。

按表列顺序排除 `entry_hash`，将 id、seq、`previous_hash` 及业务列组成 UTF-8 JSON 数组，整数十进制，空值用 null，detail 按原字节标准 Base64，无额外空白，取 SHA-256 小写十六进制。

归档文件写入、同步及回读成功后，才在清理事务内将连续前缀末序号及摘要写入 `audit_anchor`，禁止直接删除中段。管理操作只在审计与授权事务成功后对外执行。TC-05 校验断号、重号与正文篡改。

历史下载由 Web 按授权的 `operation_item` 解析 Storage 任务及工件，ReadExport 接收至受限暂存区，逐块检查偏移和容量，验证最终长度及摘要后才登记 artifact 并发放 `file_id`。

无共享卷也必须可用。领取再次验证当前主体、原范围与时效；中断清除半文件。关闭原规则仅以 retired 结束跟踪，查询显式区分退役与真实恢复，不计入设备恢复率。

## 8.6 运行状态与故障恢复

**Sink 容量发布。** 复用现有服务配置读写和发布接口，按风场及服务实例校验读写权限和工作库摘要。按 Configuration §8.4 的单位和字段契约读写，服务端复核字节值及资源预算。

通过现有运行查询返回活动摘要、实际容量、占用和观测时刻。只有目标实例回读与发布值一致才显示生效，丢失回执先查询。回退走同一流程，不另设缓存配置库。

<p class="table-caption">表 8-5 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 加载工作库、授权与活动摘要，区分可查询和可发布。 |
| 正常运行 | 写操作关联操作者、操作身份和目标，返回实际阶段。 |
| 依赖异常与恢复 | RPC 超时返回未知并允许查询，后端不可达时标注数据年龄。 |
| 过载与限流 | 限制查询、订阅和并发发布，禁止页面重试造成重复写入。 |
| 停止与中断 | 停止新写，保留已受理操作的审计与查询入口信息。 |
| 重启与重放 | 按操作记录和各模块实际摘要核对，未收敛时明确展示部分生效。 |
| 配置切换 | 发布和回退都走同一校验、授权、装配和回读流程。 |
| 观测与人工处置 | 返回各实例状态、失败字段和最近可信时刻，冲突需人工核对。 |
| 故障验证 | 发布响应丢失后刷新并回退，核对没有重复执行及错误成功提示。 |

**实现取舍。** 删除重复组装配置和隐式回退路径，保留权限、审计、回读和历史定义。

## 8.7 操作恢复

**操作恢复。** 人工和试验入口检查授权、自动控制停用及设备闭锁，异步等待后再次核验。协议应答和状态到达分别返回。页面断开不视为撤权或操作结束，重新连接按原操作身份恢复，不代发命令。评价接口必须保留等待、失败、缺数和完整空事件的区别。

# 9. 配置设计

## 9.1 Service 配置

<p class="table-caption">表 9-1 服务运行参数</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `original_path` | 镜像 | 只读库绝对路径 | 构建指定 | 启动 |
| `work_dir`、`audit_dir`、`business_dir`、`artifact_dir` | 部署域 | 互相隔离的可写目录 | 必填 | 启动 |
| `identity_secret_ref` | 实例 | 受管密钥引用 | 必填 | 启动 |
| `compute_workers`、`queue_limit`、`job_timeout_s` | 实例 | 正整数，进程、任务、秒 | 2、16、300 | 重启 |
| `max_inflight` | 实例 | 正整数，请求数 | 64 | 重启 |
| `upload_limit_mib` | 实例 | 正整数，MiB | 256 | 重启 |
| `confirmation_ttl_s` | 实例 | 正整数秒，达到期限失效 | 120 | 新确认 |
| `import_ttl_min` | 部署域 | 正整数分钟，仅约束未提交候选 | 30 | 新暂存 |
| `export_ttl_min` | 部署域 | 正整数分钟，从生成完成起算 | 10 | 新导出 |
| `stream_queue_frames` | 订阅 | 正整数帧，超过时标缺口或断开 | 256 | 新订阅 |
| `backup_dir`、`staging_dir` | 部署域 | 独立于静态目录，工作候选最终落在工作卷 | 必填 | 启动 |

## 9.2 业务配置

<p class="table-caption">表 9-2 业务及操作约束</p>

| 字段 | 粒度 | 类型与范围 | 默认 | 生效 |
| --- | --- | --- | --- | --- |
| `base_digest` | 工作库变更 | SHA-256 小写十六进制 | 必填 | 提交时 |
| `target_ids` | 通知 | 非空唯一服务 ID 集 | 显式选择 | 通知时 |
| `restart_policy` | 受管应用 | always、no、on-failure、unless-stopped | always | 首次启动 |
| `farm_id` | 业务请求 | 授权范围内非空 ID | 用户所选 | 每次请求 |
| `session_idle_min` | 实例 | 整数 1 至 1440 分钟 | 30 | 新会话 |

## 9.3 配置模型与完整性

引导由部署提供，缺失或无权读取密钥时关闭特权入口。首次启动验证路径及写权限，禁止原始库、管理库、工作库及暂存文件互相覆盖。上传同时遵守 Web 上限和目标服务公布的传输限制，采用较小值。

确认、暂存、导出有效期互不延长，过期后不得复用。风场、设备、任务与评价设置沿用 Configuration 正式结构。管理计划、操作记录和工作库物理摘要不写入运行 View。工作库上传不覆盖用户、审计或凭据。路径和身份提供方变更需重启。

# 10. 测试与验收

## 10.1 测试范围与环境

记录源码、镜像、依赖锁、配置摘要、时区、时钟偏差及资源上限。隔离卷启动 Web Server 和真实接口客户端，验证无配置服务引导、两风场并发、下游部分可用及重新接入。单元可用确定性输入，正式全链遵循 `NO_MOCK_FULL_CHAIN`。原始库和 deploy 库只核对摘要，一律以独立卷及一次性副本执行破坏性用例。

## 10.2 用例测试与验收

<p class="table-caption">表 10-1 跨边界验收向量</p>

| 归属 | 独立输入与故障点 | 判据 |
| --- | --- | --- |
| TC-01 | 空工作卷并发首次访问，第二次启动前移走已登记工作文件 | 首次只生成一个活动版本，第二次进入恢复入口，原始库与 deploy 源库摘要不变 |
| TC-01 | 按表 8-1 各源表取独立基准，加入同名不同集测点、空点表、无映射协议和多组成员，按每页 1、2、100 条分别遍历 | 每一资源的 total、返回条数、完整主键集合与源表相符，重复键为零，关联成员无遗漏 |
| TC-01 | 两个编辑员以相同基准提交不同变更，在文件落盘后及指针提交后分别终止进程 | 并发仅一次成功，另一项返回 409。两个故障点分别恢复旧版和新版，未出现混合版本 |
| TC-01 | 单场用户尝试导入含其他风场的库，另以域用户上传损坏库 | 前者拒绝授权，后者拒绝校验，均不改变工作指针、账户及正式库 |
| TC-02 | 正式库健康而候选缺少必需视图，另一次在导出中截断最后一块 | 两次 RestoreDatabase 调用数均为零，正式基准不变 |
| TC-02 | 正式恢复已执行但丢失回执，随后仅有业务摘要匹配，无法证明操作归属 | 只读查证并保持 UNKNOWN，恢复调用累计一次，自动通知次数为零 |
| TC-02 | 通知期间进程重启，旧实例返回已加载，新实例尚未就绪 | 保留旧回执，新实例不计入已确认，直至完成独立核验 |
| TC-03 | 计划含独立 Redis、托管 Redis 与 EE，保存后改变端口再用旧摘要执行 | 拒绝过期计划，不调用容器变更。重新确认后仅创建受管项，显式启动前均未运行 |
| TC-03 | 目标未公布 Commander 任务启停能力，另请求单项停止但适配器仅支持项目停止 | 两项均显示操作不可用，控制指令数与项目停止调用数均为零 |
| TC-03 | 提交前切换实例或撤销许可，缓存仍显示 READY | 服务端拒绝旧目标，不下发，重新读取后展示当前原因 |
| TC-04 | 启动试验与重算均在受理后断线，再按各自操作 ID 查证 | 每类启动仅一次，分别关联原试验与批次。移除 Storage 后摘要仍可读 |
| TC-04 | 两路观测流交错，一路溢出，随后切换风场 | 缺口只归属原流，旧帧不进入新风场，不推算缺失发令时刻 |
| TC-05 | 复用已消费的确认标识执行不同目标，另以相同操作 ID 重试原动作 | 前者拒绝，后者返回原进度，下游仅一次变更 |
| TC-05 | 审计卷不可写且已有试验需要中止 | 新特权变更被阻止，已鉴权中止可转交。未授权中止零下发，恢复后按证据对账 |
| TC-05 | 生成导出后撤销风场授权，再取文件、查询操作或重连观测流 | 不返回失权对象内容，已撤销会话不能恢复，审计不含凭据 |

### 10.2.1 TC-01 初始化及维护工作库

<p class="table-caption">表 10-2 初始化及维护工作库的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-01-S01 | 两场工作库中追加第三场并重启 | 三场均可读，原始库和部署库字节不变 | 风场主键与文件摘要 |
| UC-01-S02 | 上传损坏库或用过期基准写入 | 拒绝替换或写入，工作库不变 | 错误分类与摘要 |
| UC-01-S03 | 刷新基准并按权限恢复已验证备份 | 工作库与备份一致，重启后可读 | 恢复回执与摘要 |

### 10.2.2 TC-02 发布配置与核对生效

<p class="table-caption">表 10-3 发布配置与核对生效的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-02-S01 | 备份后发布整库并逐实例通知 | 正式摘要正确，分别列出已加载和需重启，不自动重启 | 实例标识和加载回执 |
| UC-02-S02 | 发布超时或新实例收到旧回执 | 显示待核对，不重发整库，不采信旧回执 | 发布次数与实例标识 |
| UC-02-S03 | 回读正式摘要与当前实例加载状态 | 只更新已查明的状态，未确认项继续待核对 | 回读来源和时刻 |

### 10.2.3 TC-03 管理部署和运行任务

<p class="table-caption">表 10-4 管理部署和运行任务的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-03-S01 | 配置外部和托管 Redis 各一个及一个 EE，依次保存、部署、启动 | 计划不创建容器，部署不启动，外部实例零变更 | 计划与容器状态 |
| UC-03-S02 | 任务所属服务失联时尝试启停 | 禁止操作，提示失联及最后观测时间，下游写调用为零 | 状态快照与调用次数 |
| UC-03-S03 | 服务恢复 READY 后刷新并重新授权操作 | 仅执行新请求，回读任务状态 | 请求标识及任务状态 |

### 10.2.4 TC-04 代理调试与运行评价

<p class="table-caption">表 10-5 代理调试与运行评价的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-04-S01 | 授权启动试验并查询已有评价和完整历史 | 返回试验标识，事件与历史对象及时间窗一致 | 受理回执及历史引用 |
| UC-04-S02 | 启动受理后断线且 Storage 离线 | 禁止自动重发，摘要可查，提示复盘不可用 | 启动次数与缺项提示 |
| UC-04-S03 | 按原请求标识查证并恢复历史覆盖 | 仍只有一次试验，复盘可用 | 试验标识与覆盖记录 |

### 10.2.5 TC-05 用户授权与操作审计

<p class="table-caption">表 10-6 用户授权与操作审计的验收步骤</p>

| 场景 | 操作与输入 | 验收谓词 | 留存证据 |
| --- | --- | --- | --- |
| UC-05-S01 | 按授权范围导出操作审计 | 仅含授权对象，凭据已脱敏 | 导出字段及访问记录 |
| UC-05-S02 | 撤权后重放请求，另模拟审计不可写 | 越权无数据无下发，审计故障阻止新特权变更，独立鉴权的安全中止仍可用 | 调用计数与中止证据 |
| UC-05-S03 | 恢复审计并重新登录，核对中止证据 | 补记结果，旧会话仍无效，不重放操作 | 对账记录和会话状态 |

### 10.2.6 TC-06 监控、录波、分析与治理

在隔离风场配置两级阈值、确认窗与录波，固定源序号和期望区间。UC-06-S01 无人登录触发后登录确认，检查仅一条开放事件、触发前后点数、独立恢复、统计与文件摘要。

UC-06-S02 中断来源、耗尽缓存并取消计算，断言缺口可查、权限隔离、无生产键变更。UC-06-S03 重启并分别提供完整和残缺历史，按事件键对比去重、缺口、复算批次与原始判定，禁止重复通知。

## 10.3 非功能验收与能力探索

<p class="table-caption">表 10-7 独立非功能用例</p>

| 编号 | 动作 | 验收条件 |
| --- | --- | --- |
| TC-06 | 固定资源记录基线，逐级增加对象与请求并测队列峰值 | 受控内网下 10 个会话各每秒查询一次本地 100 行摘要，持续 10 分钟，以 500 毫秒作为 P95 探索参考，要求无队列溢出，稳定能力按第 10.3 节确定。远程操作按受理和完成分别计时 |
| TC-07 | 终止进程并制造断线，在已提交与未提交边界恢复 | 同一操作标识重复提交不产生第二次远程变更，崩溃后所有未知结果保留查证入口 |
| TC-08 | 撤销权限、伪造跨场请求并检查所有下游副作用 | 无权请求零业务副作用，跨场数据、口令与令牌零泄露 |
| TC-09 | 按请求标识对照入口、存储与查询结果 | 每个变更可关联操作者、授权范围、操作标识、目标版本与结果，缺少结果时可检索未决意图 |

按第 1.3 节负载起步，每级增加 5 个会话，最多五级，遇错误、持续积压、资源超限或授权异常即停止升载。每级从同一初始状态重复三次，保留原始样本、吞吐、P95/P99 延迟、丢弃数和资源峰值。记录首个失败负载与恢复时间。探索峰值不能充当承诺容量。

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-8 需求与场景覆盖</p>

| 原始及功能需求 | 业务规则与异常 | 完整分支 | 测试 | 判定证据 |
| --- | --- | --- | --- | --- |
| UR-01、FR-01 | BR-01、UR-01-E01 | UC-01-S01 至 S03 | TC-01 | 工作摘要、风场清单、引用检查结果 |
| UR-02、FR-02 | BR-02、UR-02-E01 | UC-02-S01 至 S03 | TC-02 | 正式摘要与逐实例加载回执 |
| UR-03、FR-03 | BR-03、UR-03-E01 | UC-03-S01 至 S03 | TC-03 | 分项计划、容器事实、服务状态和任务状态 |
| UR-04、FR-04 | BR-04、UR-04-E01 | UC-04-S01 至 S03 | TC-04 | 试验受理标识、评价明细或可操作提示 |
| UR-05、FR-05 | BR-05、UR-05-E01 | UC-05-S01 至 S03 | TC-05 | 会话结果、拒绝原因及受限审计导出 |
| UR-06、FR-06 | BR-06、UR-06-E01 | UC-06-S01 至 S03 | TC-06 | 事件键、录波摘要与分析输入 |
| 全部 UR 的 PR/RR/SR/CR 各 01 | 依次对应性能、可靠性、安全、横切 | 全部用例相关路径 | TC-06 至 TC-09，依次对应 | 负载、恢复、权限和关联记录 |

## 10.5 验收结果与证据要求

逐场景登记可执行测试标识、输入、独立预期、实际观测、日志和裁决。任何跨场泄露、未授权写入或未证明即报告成功均判失败。未执行与被阻塞单列，正式结果仅进入独立验收报告。
