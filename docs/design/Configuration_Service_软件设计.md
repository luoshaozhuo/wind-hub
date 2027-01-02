<h1 class="title">Configuration Service 软件设计</h1>

<p class="subtitle">20270102 · Configuration Service 软件设计</p>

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
    - 1.1.1 UR-01 公共服务与健康管理
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 当前业务配置、View Schema 与数据查询
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 配置源表原子维护
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 SQLite 数据库管理
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
  - 1.2 功能需求
  - 1.3 性能需求
  - 1.4 可靠性需求
  - 1.5 安全需求
  - 1.6 横切能力需求
  - 1.7 总—分一致性检查
- 2. 用例视图
  - 2.1 系统上下文图
  - 2.2 业务场景与完整用例
    - 2.2.1 UC-01 Configuration 启动、状态与健康管理（CFG-UC-01）
    - 2.2.2 UC-02 查询当前完整业务配置（CFG-UC-02）
    - 2.2.3 UC-03 原子维护配置资源（CFG-UC-03）
    - 2.2.4 UC-04 检查、备份与安全恢复 SQLite（CFG-UC-04）
  - 2.3 关键业务交互
  - 2.4 用例覆盖检查
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
    - 3.1.1 组件及 Level 1 DFD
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
  - 5.5 裁剪与一致性要求
- 6. 物理视图（部署视图）
  - 6.1 部署拓扑及网络依赖
  - 6.2 配置、资源和故障域
- 7. 对外接口与通信契约
  - 7.1 接口分类与责任
  - 7.2 专用接口契约
    - 7.2.1 全局配置 Hash 的规范化规则
    - 7.2.2 View Schema 发现接口
    - 7.2.3 源表维护
    - 7.2.4 数据库检查、备份及恢复
    - 7.2.5 核心字段的完整业务语义
    - 7.2.6 专用 Proto 消息定义
    - 7.2.7 专用消息逐字段类型、约束与异常
  - 7.3 公共接口实现和错误映射
  - 7.4 关键接口时序
  - 7.5 任务绑定与条件恢复
- 8. 专题技术设计
  - 8.1 SQLite 数据模型与约束
    - 8.1.1 模型范围与单一权威
    - 8.1.2 总体 ER 图
      - 8.1.2.1 各数据主题局部 ER 图
        - 8.1.2.1.1 meta_：基础元数据关系
        - 8.1.2.1.2 pt_：点表与业务点关系
        - 8.1.2.1.3 dev_：Farm、Group 与型号关系
        - 8.1.2.1.4 inst_：设备、协议及 Sink 关系
        - 8.1.2.1.5 serv_：服务与 Farm 关系
        - 8.1.2.1.6 task_：任务到设备和服务关系
    - 8.1.3 inst_：实例与通信资源
    - 8.1.4 meta_：元数据、单位与数据库版本
    - 8.1.5 dev_：Farm、Group 与型号
    - 8.1.6 pt_：点集、点表与业务点
    - 8.1.7 serv_：服务与多 Farm
    - 8.1.8 task_：任务与跨模块引用
    - 8.1.9 Views：业务查询投影
    - 8.1.10 约束与索引
    - 8.1.11 inst_：源表详细结构及完整 DDL（10）
      - 8.1.11.1 字段定义与约束摘要
        - 8.1.11.1.1 `inst_broker`
        - 8.1.11.1.2 `inst_dev_ext_ads`
        - 8.1.11.1.3 `inst_dev_ext_iec104`
        - 8.1.11.1.4 `inst_dev_ext_modbus`
        - 8.1.11.1.5 `inst_device`
        - 8.1.11.1.6 `inst_sink`
        - 8.1.11.1.7 `inst_sink_ext_gateway`
        - 8.1.11.1.8 `inst_sink_ext_kafka`
        - 8.1.11.1.9 `inst_sink_ext_modbus`
        - 8.1.11.1.10 `inst_sink_ext_redis`
    - 8.1.12 meta_：源表详细结构及完整 DDL（8）
      - 8.1.12.1 字段定义与约束摘要
        - 8.1.12.1.1 `meta_datatype`
        - 8.1.12.1.2 `meta_db_version`
        - 8.1.12.1.3 `meta_iec104_cot`
        - 8.1.12.1.4 `meta_iec104_type`
        - 8.1.12.1.5 `meta_protocol`
        - 8.1.12.1.6 `meta_protocol_datatype`
        - 8.1.12.1.7 `meta_quantity`
        - 8.1.12.1.8 `meta_unit`
    - 8.1.13 dev_：源表详细结构及完整 DDL（3）
      - 8.1.13.1 字段定义与约束摘要
        - 8.1.13.1.1 `dev_farm`
        - 8.1.13.1.2 `dev_group`
        - 8.1.13.1.3 `dev_model`
    - 8.1.14 pt_：源表详细结构及完整 DDL（10）
      - 8.1.14.1 字段定义与约束摘要
        - 8.1.14.1.1 `pt_business_point`
        - 8.1.14.1.2 `pt_group`
        - 8.1.14.1.3 `pt_member`
        - 8.1.14.1.4 `pt_point`
        - 8.1.14.1.5 `pt_point_ext_ads`
        - 8.1.14.1.6 `pt_point_ext_iec104`
        - 8.1.14.1.7 `pt_point_ext_modbus`
        - 8.1.14.1.8 `pt_point_group`
        - 8.1.14.1.9 `pt_set`
        - 8.1.14.1.10 `pt_table`
    - 8.1.15 serv_ 基础表 DDL（13 张，另 4 张见 §8.1.16.2）
      - 8.1.15.1 字段定义与约束摘要
        - 8.1.15.1.1 `serv_collector`
        - 8.1.15.1.2 `serv_commander`
        - 8.1.15.1.3 `serv_configuration`
        - 8.1.15.1.4 `serv_data_generator`
        - 8.1.15.1.5 `serv_gateway`
        - 8.1.15.1.6 `serv_sink`
        - 8.1.15.1.7 `serv_storage`
        - 8.1.15.1.8 `serv_storage_farm`
      - 8.1.15.2 EnergyManager 配置源表与约束
    - 8.1.16 task_ 基础表与能管扩展 DDL（5 张基础表，扩展见 §8.1.16.2）
      - 8.1.16.1 字段定义与约束摘要
        - 8.1.16.1.1 `task_collector`
        - 8.1.16.1.2 `task_commander`
        - 8.1.16.1.3 `task_data_generator`
        - 8.1.16.1.4 `task_delivery`
        - 8.1.16.1.5 `task_gateway`
      - 8.1.16.2 评价服务与主动试验配置
    - 8.1.17 Views：完整 View 查询定义（28）
    - 8.1.18 Trigger：完整约束定义（56）
  - 8.2 SQLite 当前配置与一致性查询
  - 8.3 全局 View Hash 与同事务类型化装配
  - 8.4 运行状态与故障恢复
  - 8.5 控制能力来源
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
  - 9.4 控制与查询时基
  - 9.5 控制配置预检
  - 9.6 控制角色配置
  - 9.7 运行记录配置与校验
  - 9.8 场站功率选源配置
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01 启动、服务健康与自身配置
    - 10.2.2 TC-02 查询当前完整类型化业务配置
    - 10.2.3 TC-03 原子维护配置资源
    - 10.2.4 TC-04 检查、备份与安全恢复数据库
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求

# 1. 软件需求

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

采集任务以 `model_id` 限定组内设备，分发任务以 `collector_task_id` 外键指向唯一来源，校验同场同 Broker。

实时点集可取子集，可靠分发覆盖完整可读点表。对已发布的任务增量存储。点序、类型、转换、周期、来源或输出语义变化时新增任务并停用原定义，保留不可变的依赖快照和历史关联。

备注和启停不换号。原子切换源及关联分发，禁止原 ID 复用、重叠采集和缺省回退。混合设备组按型号拆分，仅合并语义相同的采集，冲突拒绝并回滚。

默认部署的运行库要求 现行结构。升级与发布前验证活动任务冻结点序、设备型号、明确来源和全部外键。旧库、旧快照及其历史任务不可覆盖。内部一次调频必须显式配置额定频率、正调频增益、死区和触发回差，非内部一次调频模式不携带专用参数。

以 `dev_group_member` 记录同场设备成员，候选库按启用任务的风场、组、型号展开。设备在不同组、不同 Collector 重复命中时返回设备与双方任务，拒绝整次发布。

停用可重启，退役不可复活。任务绑定点序、周期及分发投影不可原位改写。采集点组固定为全部可读点，分发任务由 `collector_task_id` 取得来源及原始周期。

`sampling_multiplier` 为正整数，默认 1。旧周期必须整除换算，变化心跳独立保留。拒绝无法等价迁移的配置。待转换的字段仅允许隔离离线工具读取。

**统一接口基线：**公共九项 RPC 和消息语义严格遵循《Common_接口设计.md》；专用接口按本设计第 7 章定义，线协议源码唯一归属 `src/contracts/`。公共配置接口仅管理 Configuration 自身 Bootstrap，业务模块运行配置通过专用查询接口获得。

## 1.1 原始需求

Configuration Service 是结构化 SQLite 配置数据的唯一持久权威，**独立于 CLI 启动、停止和重启**。

自身以独立 YAML 引导：检查 SQLite 文件及 `meta_db_version` 的唯一版本记录 `wind-hub`，完成完整性校验、必要的初始建库与自身参数同步，进入 READY 后服务其他模块。

其生命周期不得受 CLI 控制。CLI 仅以 gRPC 访问已运行的 Configuration。

<p class="table-caption">表 1-1 原始需求索引</p>

| ID | 功能需求 | 输入 | 输出与判定 |
|---|---|---|---|
| UR-01 | Common 公共服务管理和固定服务寻址 | 独立 Bootstrap、Common 查询与诊断请求 | 固定 `configuration` hostname 下的真实健康、指标、诊断及生命周期状态；不得误报 READY |
| UR-02 | 业务配置、View Schema 与 View 数据查询 | 资源类型、Service 身份、过滤和分页 | 当前一致的结构化配置和关联数据；一次 `GetServiceRuntimeConfig` 返回启动所需数据 |
| UR-03 | SQLite 表 CRUD | 受约束的资源操作、写事务串行、幂等标识 | 原子更新源表、FK 与跨 Farm 校验、配置数据提交结果；不修改 View |
| UR-04 | SQLite 数据库管理 | 启动、版本校验、完整性检查、备份文件导出、恢复文件导入 | 当前数据库可用性；一致性备份；恢复成功或原库继续有效 |

本服务不提供配置历史版本查询、文件发布、Candidate、Deployment、Bundle、激活/回滚、自动广播、自动对账或应用层配置查询缓存。

Common.ReloadConfig 仅负责本服务自身 Bootstrap，不触发业务数据库修改或下游服务 Reload。

保留数据库应用标识 `wind-hub`、全局业务 View 摘要 `config_hash`、协议等独立业务语义版本（不含已废止的 `pt_table.version`）。

### 1.1.1 UR-01 公共服务与健康管理

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-2 UR-01 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方及目标 | 调用者、Configuration 主进程 |
| 触发方式 | 进程启动、Common RPC 查询与诊断 |
| 输入 | 服务身份、依赖、诊断范围及窗口 |
| 业务输出及反馈 | Info、Status、Capabilities、Metrics、Events、Diagnose 实际结果 |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["校验 Bootstrap hostname = configuration"] --> B["检查 SQLite 和当前服务状态"]
 B --> C{"验证与执行可确认?"}
 C -->|是| D["返回可信状态"]
 C -->|否| X["拒绝或报告真实异常；不伪造成功"]
```

<p class="figure-caption">图 1-1 UR-01 公共服务与健康管理业务流程</p>

#### 1.1.1.3 业务规则

健康只按真实 DB 及 gRPC 能力判定；不得因进程存在而宣称 READY。UR-01 的 gRPC 服务需求统一包含 `CommonService` 九项接口（`GetServiceInfo`、`GetServiceStatus`、`GetCapabilities`、`GetMetrics`、`GetEvents`、`Diagnose`、`GetConfig`、`ReloadConfig`、`Watch`）及 ConfigurationService 专属 RPC，其中 `GetConfig` 返回最后成功加载的本服务引导配置（类型化载荷及版本摘要），不得将 SQLite 业务源表或候选修改冒充为本服务生效配置。

`ReloadConfig` 仅管理自身已生效的 Bootstrap：无变化为 `RELOAD_UNCHANGED`，验证并安全应用自身参数为 `RELOAD_APPLIED`，错误为 `RELOAD_FAILED` 并保留旧值，变更 SQLite 路径或监听等不可热更资源为 `RELOAD_RESTART_REQUIRED`。

不执行业务数据库 CRUD/Restore，不管理其他 Service 的 Reload。`Watch` 必须支持 `service.status`，模块业务 Topic 可选。

Configuration 不广播业务配置变化，也不负责 Reload 下游模块。

**Common 适用性规则：**所有九项 Common RPC 采用统一入口和公共消息契约。对本模块没有业务意义、且 Common 允许不适用的可选能力，RPC 应明确返回 gRPC `UNIMPLEMENTED`（验收状态写作 `NOT_IMPLEMENTED`），并在 `GetCapabilities` 中如实声明不支持；

不得以空列表、零指标或虚构数据冒充能力。基本身份、状态、已生效配置与配置生命周期等本模块必需能力不得以不适用为由省略。功能已实现而当前无数据时应返回合法空结果，不得误报 `UNIMPLEMENTED`。数据库运行状态及真正依赖仍按本服务规则报告。

#### 1.1.1.4 关键约束

健康状态必须基于实际数据库完整性、权限及依赖信息；查询无写业务配置副作用。自身 Bootstrap 的 `hostname` 必须严格为 `configuration`，`bind_host` 仅用于服务监听，不能作为客户端连接地址；

默认 TCP 端口为 `50051`，若改变端口，部署方必须同步更新服务与全部客户端。配置地址在数据库配置读取之前可得，禁止硬编码配置服务 IP 或以 DB View 作为 Bootstrap 地址来源。

#### 1.1.1.5 可配置参数

独立引导 YAML、SQLite 路径、`WIND_HUB_CONFIGURATION_ADMIN_TOKEN`；不新增业务持久参数。

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-3 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CFG-UR01-E01 | 启动与依赖 | 数据库不可用或完整性失败 | 不得 READY，报告实际原因 | 数据库修复后重启 | `CFG-SC-01-E01` |
| CFG-UR01-E02 | 授权 | 管理员令牌非法 | UNAUTHENTICATED，零管理副作用 | 重新授权 | `CFG-SC-01-E02` |
| CFG-UR01-E03 | 接口适用性 | 请求 Reload Configuration 自身 Bootstrap | 按 Common 四态安全处理，不修改业务库或下游 Service | 无变化、成功、失败保留旧值或需重启 | `CFG-SC-01-E03` |
| CFG-UR01-E04 | 引导与网络 | Bootstrap hostname 不是 `configuration`、服务名称在管理网冲突或 DNS 不可达 | 名称非法拒绝启动；解析/网络不可达由部署健康检查报告真实故障，不能改用固定 IP | 修复引导、DNS/网络后重新启动或恢复连接 | `CFG-SC-01-E04` |

### 1.1.2 UR-02 当前业务配置、View Schema 与数据查询

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-4 UR-02 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方及目标 | 业务模块或 CLI、Configuration 查询服务 |
| 触发方式 | 业务服务冷启动、CLI 资源查询 |
| 输入 | Service 身份、View 类型、过滤及分页 |
| 业务输出及反馈 | 同一 SQLite 快照中的当前 Service/Task/Instance/PointTable、全局 `config_hash` |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["接收配置或 View 查询"] --> B{"请求类型"}
    B -->|运行配置| C["同一读事务：装配 DTO 与全部 View Hash"]
    B -->|View Schema| D["校验 ViewType 白名单与权限"]
    B -->|View 数据| E["校验字段与过滤分页"]
    D --> F["读取受控 View 元信息"]
    E --> G["查询单条或分页数据"]
    C --> H["返回类型化配置与 Hash"]
    F --> I["返回 Schema 或显式错误"]
    G --> J["返回 View 记录或显式错误"]
```

<p class="figure-caption">图 1-2 UR-02 业务配置与 View Schema/数据查询流程</p>

#### 1.1.2.3 业务规则

GetServiceRuntimeConfig 一次读取完整有效配置闭包；只读 View 不开放任意 SQL；所有关联来自同一事务，Hash 由确定性内容生成。

GetViewSchema 枚举可公开的正式业务 View 及字段元信息；GetResource/ListResources 仅对这些 View 执行受控键查询、字段白名单过滤与有界分页。

元信息查询只读且不修改全局 `config_hash`；不允许直接查询 SQLite 源表 Schema 或执行客户端自定义 SQL。

#### 1.1.2.4 关键约束

View Schema 发现与 View 数据查询均要求管理员 Bearer，且不授予源表写入权；无 View 参数仅表示列出可查询 View 的概要，有指定 View 时返回字段元信息、可过滤/排序字段及可判定的逻辑唯一键。

View 自身无主键时不得把源表 PK 冒充 View PK。未知或未授权 View、非法字段、无效分页 Token、Schema 不完整均必须显式拒绝；不能返回残缺 Schema 冒充成功。

配置闭包必须在单事务中完整且一致；Configuration 不建立应用层配置查询缓存。

#### 1.1.2.5 可配置参数

`service_type`、`service_id`、View 过滤及分页均为请求参数，不是持久参数；全局 `config_hash` 为同一事务输出，不用于历史版本选择。

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-5 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CFG-UR02-E01 | 身份与授权 | 目标不存在或无读取权限 | 拒绝整个请求，不返回伪造空配置 | 修正身份或授权 | `CFG-SC-02-E01` |
| CFG-UR02-E02 | 关联一致性 | 跨 Farm 引用或关键关联缺失 | 整体失败，不允许部分配置成功 | 修正配置引用 | `CFG-SC-02-E02` |
| CFG-UR02-E03 | 并发与资源 | 查询并发超限或读取异常 | 一致性快照或显式失败，不混用事务版本 | 资源恢复后重试 | `CFG-SC-02-E03` |
| CFG-UR02-E04 | View Schema/权限 | View 不存在、不可公开，字段或逻辑键不符合公开契约 | 返回 NOT_FOUND/PERMISSION_DENIED/FAILED_PRECONDITION，不泄露源表或返回部分 Schema | 使用合法 View 或修复元数据 | `CFG-SC-02-E04` |

### 1.1.3 UR-03 配置源表原子维护

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-6 UR-03 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方及目标 | CLI 管理员、Configuration 单 Writer |
| 触发方式 | 受授权的资源管理客户端显式调用 UpdateResources；CLI 的正式运维配置维护只使用整库 Restore |
| 输入 | 受控 Create/Update/Delete/SetEnabled；资源及字段约束 |
| 业务输出及反馈 | 全部原子提交后的全局 `config_hash` 或校验/写事务错误 |

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["鉴权和 ResourceType 白名单校验"] --> B["事务内校验 FK、Farm 和资源字段并写源表"]
 B --> C{"全部约束及写入成功?"}
 C -->|是| D["提交完整事务，取得权威 Hash"]
 C -->|否| X["回滚整笔事务；返回明确错误"]
```

<p class="figure-caption">图 1-3 UR-03 配置源表原子维护业务流程</p>

#### 1.1.3.3 业务规则

只能写批准的源表和字段；不得写 View、伪造对象、跨 Farm 非法关联或通过源表写入隐式启动业务模块。

#### 1.1.3.4 关键约束

一个提交只有一个原子事务结果和对应全局业务 View Hash；提交成功也不自动广播、Reload 或切换执行端。

#### 1.1.3.5 可配置参数

资源类型、Create/Update/Delete/SetEnabled 为请求数据；源表及字段白名单由第 8.1 节和第 7 章规范，不得通过请求改变。

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-7 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CFG-UR03-E01 | 写事务冲突 | SQLite 写锁超时或资源冲突 | 拒绝整笔事务，不改变业务 View | 释放冲突或修正资源后重试 | `CFG-SC-03-E01` |
| CFG-UR03-E02 | 约束 | 资源无效、FK/唯一约束或跨 Farm 关联冲突 | 整笔回滚 | 更正资源约束 | `CFG-SC-03-E02` |
| CFG-UR03-E03 | 鉴权与 I/O | 无管理授权或写事务失败 | 拒绝并保证无部分提交 | 身份及存储恢复 | `CFG-SC-03-E03` |

### 1.1.4 UR-04 SQLite 数据库管理

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-8 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方及目标 | 运维 CLI、Configuration 数据库管理 |
| 触发方式 | 独立服务启动、管理员请求数据库信息/检查/导出/恢复 |
| 输入 | 当前数据库文件、Schema 版本、导入文件、大小与 SHA-256 |
| 业务输出及反馈 | 数据库完整性结果、一致性导出或安全恢复结果 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["校验版本与 SQLite 完整性"] --> B["备份 API 导出或隔离验证导入库"]
 B --> C{"验证与执行可确认?"}
 C -->|是| D["安全提交/拒绝并返回结果"]
 C -->|否| X["拒绝或报告真实异常；不伪造成功"]
```

<p class="figure-caption">图 1-4 UR-04 SQLite 数据库管理业务流程</p>

#### 1.1.4.3 业务规则

当前 Schema 版本应唯一且合法；导出使用 SQLite Backup API；恢复先校验文件、外键、结构、必需实体，再隔离切换和重开连接。

#### 1.1.4.4 关键约束

服务 READY 与数据库真实完整性一致；数据库恢复不触发其他业务 Service 的 Reload。

#### 1.1.4.5 可配置参数

数据库路径来自 Configuration 独立引导，`meta_db_version.version` 固定为 `wind-hub`；导入文件大小、SHA-256 是单次请求校验信息，不建立定时备份或恢复参数。

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-9 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CFG-UR04-E01 | 数据库版本 | 版本缺失、多行或不兼容 | 不 READY，不自动迁移 | 使用合法当前 Schema | `CFG-SC-04-E01` |
| CFG-UR04-E02 | 文件校验 | 导入截断、哈希或 FK/完整性失败 | 拒绝替换，保留旧库 | 重新提供合法备份 | `CFG-SC-04-E02` |
| CFG-UR04-E03 | 恢复 I/O | 文件替换或重新打开失败 | 回退旧库或明确不可用；不得误报成功 | 旧库可用并复核完整性 | `CFG-SC-04-E03` |
| CFG-UR04-E04 | 授权 | 非管理员导出或恢复 | 拒绝并且不泄露数据库文件 | 合法管理授权 | `CFG-SC-04-E04` |

**全部 UR 共同适用的约束与安全规则**

1. **启动**：数据库不存在时创建当前 Schema，版本表写入恰好一行 `wind-hub`；已有库必须严格检查版本、表和外键、基本完整性；不支持版本、缺失版本、多行版本、损坏数据库不得 READY。Configuration 自身配置文件与数据库的 `serv_configuration` 同步采用事务。
2. **查询**：源表只读 View 由 Configuration 内部访问。Service 主 View 一行对应一个 Service；Task、设备、点表等一对多关系在明细 View 查询后组装。单次响应所有数据来自同一个 SQLite 读事务，无部分成功。
3. **维护**：CRUD 只能操作白名单中的实体及字段；禁止暴露任意 SQL 和直接修改 View。跨 Farm 引用、Task 执行 Service 和设备、Gateway 控制目标必须同 Farm；数据冲突整笔事务拒绝。写入成功后当前正式业务 View 内容决定新的全局 Hash，不接受配置修订号 CAS。
4. **启停**：`dev_farm.enabled`、单 Farm `serv_*.enabled`、`task_*.enabled` 均为持久期望状态，不代表运行成功。Service 生效许可为 Farm 与 Service；Task 再与 Task enabled 合取。Storage 跨 Farm 关联只约束新增生产数据；不可中断旧可靠消息确认或删除历史数据。
5. **备份**：通过 SQLite Backup API 获取写入时刻一致的独立数据库文件；导出文件及大小与 SHA-256，不维护备份任务状态仓库。不得在 WAL 模式下仅用文件裸复制代替一致性备份。
6. **恢复**：上传 SQLite 文件，先在隔离路径校验结构、`wind-hub`、`integrity_check`、`foreign_key_check` 与所需实体；暂停读写，安全替换并重新打开连接；失败保留或恢复原库，不留下半替换状态。**不通知任何业务 Service，不执行 Reload**。
7. **缓存**：Configuration 不建立应用层配置查询缓存。SQLite 页缓存由引擎自行管理，不提供额外 Reload。运行中的其他业务 Service 仍保留自己已生效的内存配置，只有 CLI 或授权 Web Server 显式调用它们的 Reload 才更新。
8. **权限与资源**：GetServiceRuntimeConfig、GetDatabaseInfo、CheckDatabase 供业务运行配置/健康查询；GetViewSchema、GetSourceResource、ListSourceResources、GetResource、ListResources、UpdateResources、ExportDatabase、RestoreDatabase 均为管理接口，必须携带独立 Configuration 管理员 Bearer Token（环境变量 `WIND_HUB_CONFIGURATION_ADMIN_TOKEN`，不少于 32 个可打印 ASCII 字符）。服务启动时缺失或无效则拒绝启动；缺失、重复或错误 Authorization 返回 UNAUTHENTICATED，不执行读写、导出或恢复。仅 CLI 和授权 Web Server 管理适配器持有管理凭据，业务服务不得持有。管理 gRPC 只在可信受控 Bridge 网络暴露，不映射公网；RPC 大小、并发、分页、超时与文件校验仍保持显式边界。

## 1.2 功能需求

以下条目从 3.1 原始需求归纳，不独立新增业务功能。

<p class="table-caption">表 1-10 功能需求约束与验收</p>

| 分类 | ID | 可验证要求 | 来源 UR |
|---|---|---|---|
| 功能 FR | CFG-FR-01 | 公共身份、能力、健康和诊断与真实数据库状态一致 | UR-01 |
| 功能 FR | CFG-FR-02 | 单个 SQLite 读事务返回完整类型化服务配置与一致的全局 `config_hash`；受控 View Schema 及数据查询可判定 | UR-02 |
| 功能 FR | CFG-FR-03 | 受控源表 CRUD 原子提交，失败无半更新 | UR-03 |
| 功能 FR | CFG-FR-04 | 数据库检查、Backup API 导出及隔离恢复可验证 | UR-04 |

## 1.3 性能需求

以下条目从 3.1 原始需求归纳，不独立新增业务功能。

<p class="table-caption">表 1-11 性能需求约束与验收</p>

| 分类 | ID | 可验证要求 | 来源 UR |
|---|---|---|---|
| 性能 PR | CFG-PR-01 | 测量读取/事务/恢复 P50、P95、P99、吞吐与资源占用；无批准阈值时记录已验证能力 | UR-02～04 |

## 1.4 可靠性需求

以下条目从 3.1 原始需求归纳，不独立新增业务功能。

<p class="table-caption">表 1-12 可靠性需求约束与验收</p>

| 分类 | ID | 可验证要求 | 来源 UR |
|---|---|---|---|
| 可靠 RR | CFG-RR-01 | 坏 Schema 不 READY；CRUD 回滚；恢复失败保留旧库 | UR-01、03、04 |
| 可靠 RR | CFG-RR-02 | 配置闭包不得跨事务或部分成功；备份时刻一致 | UR-02、04 |

## 1.5 安全需求

以下条目从 3.1 原始需求归纳，不独立新增业务功能。

<p class="table-caption">表 1-13 安全需求约束与验收</p>

| 分类 | ID | 可验证要求 | 来源 UR |
|---|---|---|---|
| 安全 SR | CFG-SR-01 | 管理员令牌鉴权，非法请求无读出受保护资源或写入副作用 | UR-01、03、04 |
| 安全 SR | CFG-SR-02 | 禁止任意 SQL、View 写入及跨 Farm 非法引用 | UR-02、03 |

## 1.6 横切能力需求

以下条目从 3.1 原始需求归纳，不独立新增业务功能。

<p class="table-caption">表 1-14 横切能力需求约束与验收</p>

| 分类 | ID | 可验证要求 | 来源 UR |
|---|---|---|---|
| 横切 CR | CFG-CR-01 | 公共接口遵守 Common 公共契约，状态和诊断可追溯 | UR-01 |
| 横切 CR | CFG-CR-02 | 配置提交与业务服务应用解耦，只有外部显式 Reload | UR-02～04 |

## 1.7 总—分一致性检查

<p class="table-caption">表 1-15 需求总—分双向追溯</p>

| 原始需求 | 功能 FR | 性能 PR | 可靠性 RR | 安全 SR | 横切 CR |
|---|---|---|---|---|---|
| UR-01 | CFG-FR-01 | — | CFG-RR-01 | CFG-SR-01 | CFG-CR-01 |
| UR-02 | CFG-FR-02 | CFG-PR-01 | CFG-RR-02 | CFG-SR-02 | CFG-CR-02 |
| UR-03 | CFG-FR-03 | CFG-PR-01 | CFG-RR-01 | CFG-SR-01、CFG-SR-02 | CFG-CR-02 |
| UR-04 | CFG-FR-04 | CFG-PR-01 | CFG-RR-01、CFG-RR-02 | CFG-SR-01 | CFG-CR-02 |

各分类要求必须追溯到 3.1 的原始需求及异常，具体用例和测试证据见第 4、12 章；未执行不视为通过。

**控制执行与验证边界。** 将操作输出、写前互锁、远方许可与业务状态验证分开。连续输出不要求逐条状态确认。需验证的操作由发起方解析批准的反馈角色、时限和容差。命令服务只消费写前授权及约束，不查询写后状态。

# 2. 用例视图

**实时供数与验收边界（20270102）。** 按风场、生产者、设备、目标任务冻结来源和变量映射。同一目标变量只允许一个来源。DG 默认连接 redis:6379，逻辑库 2，独立前缀。地址、逻辑库和前缀由部署统一传入，禁止生产者与读端各自推断。Collector 延用配置指定的实时目标。校验启用状态、点表、列序、类型、单位、目标唯一性及正周期。重载时先验证全部映射，失败保留旧配置，成功后废弃旧缓存。禁止把控制令牌当作测量凭据。

**总体设计落实。** §4、§5.5、§8.3。配置发布按采集任务解析所属服务和设备组，验证任务、设备、点表、有效期和读写权限。采集源与目标授权独立于历史分发。旧数据库先快照再迁移，来源重复字段与源任务不一致时阻止发布。退役分发目录逐字节保留。验证跨场拒绝、任务复用拒绝、升级回退和未决消息阻断。

**解释字典。** `delivery_catalog.id` 引用 `task_delivery.id`，`definition` 为确定性序列化的 `FrozenDelivery`。只允许在发布事务中新增，禁止覆盖、删除及在线恢复回退。配置服务将历史任务完整下发给对应 Storage，Sink 只取当前任务设备序列。Storage 将任务及物理设备绑定登记在实例账本中，随备份恢复。设备开关不改变索引。采集周期、采样倍数、等级、源点组、分发点组和完整协议点表决定列映射。分区参数按部署核验，不进入永久任务身份。

**任务发布。** 型号完整点表通过 `pt_point_group` 多对多关联保留组 `acquisition`。采集组只含可读点。分发的 `all` 展开为采集组，普通组须为其非空子集，可靠历史同样适用。

发布事务为每个文本型 `delivery_id` 固定风场、采集实例与任务、有序设备索引、型号、协议、配置身份、点组、点序、类型、质量码、单位与转换、数据等级、采样周期及倍数、目标超级表、子表和列。共享主题内拒绝重号或同号异义。停用与退役保留完整目录。变更解释规则时新建身份，备注、启停和批量上限不影响解释。存量迁移先归档并核验旧定义，再停用、退役和新建，禁止覆盖快照或绕过触发器。

**设备控制任务。** 每个任务直接绑定同场 Commander 和设备。`control_points` 为非空点名到 continuous（连续设定）或 discrete（离散操作）的 JSON 对象，停用任务允许空对象。

启用时逐项核对设备点表、协议可写性与权限，拒绝重复授权、越权与跨场。ADS 只接受明确列出的有效符号。旧库仅在副本迁移，从合法同设备映射提取授权，无依据的任务停用，校验外键和数据后发布。运行期不兼容旧结构，不自动沿用旧启停意图。

自动反馈须有独立可读点、与命令一致的业务单位、有效时窗、唯一分发和审批摘要。仿真验证的绑定不得冒充现场签署。源点确定后按量纲提供可选输出单位，源名与目标名独立保存。

**验收约定**

按风场、设备成员与型号检查全部启用来源，跨服务冲突拒绝整次写入并保持旧快照。恢复前分别核对当前库、候选副本与发行结构中的关键任务保护，拒绝缺失或替换的触发器。检查完整性、外键和冻结引用，验证失败不得替换原件。当前结构的备份恢复和历史任务解释继续必测。

## 2.1 系统上下文图

**定义供给。** 配置事务从 delivery_catalog 按当前实例的读取授权选择定义，通过 ServiceRuntimeConfigResponse.redis_layouts（字段 19，重复 FrozenDelivery）下发。Web Server 从已核验同版业务快照读取相同定义。校验分发身份与来源、编译后绑定读取计划。持有旧计划的读取须按原布局完成。变更布局必须使用新任务身份，禁止以旧载荷回退。

**实时访问范围。** 采集服务的每个实时来源须有显式写授权，空策略不得放行。相同场站、同一 Redis 目标、逻辑库与前缀下，仅允许不同采集任务使用互不相交的设备键域。独立缓存与其他实例仍检查前缀重叠。读取按分发身份逐项授权，校验资源、主体、有效期、场站、任务、设备及列。跨任务读取必须由同端点、同凭据的显式绑定组成。连接比例和请求、字节上限随服务参数下发。

**控制与恢复约束。** 反馈观察默认 500 ms，在 Commander 启动时读取 `WIND_HUB_COMMANDER_FEEDBACK_TIMEOUT_MS`，非法值拒绝启动。点表新鲜度和操作授权独立校验。可写目标要求物理地址唯一。监视开关由有效的独立反馈绑定决定。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    A["E1 管理员、CLI<br/>与 Web Server"] -->|"F01 查询、维护、<br/>备份恢复"| C(["P0 Configuration"])
    C -->|"F02 管理结果、<br/>文件及错误"| A
    B["E2 业务 Service"] -->|"F03 Common/<br/>运行配置请求"| C
    C -->|"F04 状态/完整<br/>DTO/全局 Hash"| B
    H["E3 Docker/独立运维"] -->|"F05 启动/退出"| C
    Y[("D3 外部<br/>Bootstrap 配置/<br/>凭据")] -->|"F06 引导"| C
    C <-->|"F07 SQLite<br/>数据和文件"| DB[("D4 SQLite 业务数<br/>据库")]
```

<p class="figure-caption">图 2-1 Configuration Level 0 上下文图</p>

<p class="table-caption">表 2-1 Level 0 外部实体及边界</p>

| 实体 | 数据流 | 权威与安全边界 |
|---|---|---|
| E1 管理员 CLI | F01/F02 | 管理授权；CLI 不持有 SQLite 源表权威 |
| E2 业务 Service | F03/F04 | 冷启动/显式 Reload 查询，业务端保存已应用 Hash |
| E3 独立运维 | F05 | CLI 不管理 Configuration 容器 |
| D3 外部引导数据存储 | F06 | 仅配置服务自身引导 |
| D4 SQLite 业务数据存储 | F07 | 唯一持久业务配置权威 |

## 2.2 业务场景与完整用例

用例按**外部业务目标**归并，每个 SC 属于一个 UC，多个 UR 可映射同一 UC。第 1 章全部异常由本章四项 UC 覆盖；第 10.2 节采用独立 TC，UR–UC 和 UC–TC 均允许多对多。

<p class="table-caption">表 2-2 用例与需求多对多映射</p>

| UC | 外部业务目标 | 来源 UR | 参与者 | 细化场景 |
|---|---|---|---|---|
| `CFG-UC-01` | Configuration 启动、状态与健康管理 | UR-01、UR-04 | Docker 运维、监控客户端 | `CFG-SC-01-N`、`CFG-SC-01-E01`、`CFG-SC-01-E02`、`CFG-SC-01-E03` |
| `CFG-UC-02` | 查询当前完整业务配置 | UR-02、UR-01 | 业务 Service、授权 CLI | `CFG-SC-02-N`、`CFG-SC-02-E01`、`CFG-SC-02-E02`、`CFG-SC-02-E03`、`CFG-SC-02-E04` |
| `CFG-UC-03` | 原子维护配置资源 | UR-03、UR-02 | 具备管理授权的 CLI | `CFG-SC-03-N`、`CFG-SC-03-E01`、`CFG-SC-03-E02`、`CFG-SC-03-E03` |
| `CFG-UC-04` | 检查、备份与安全恢复 SQLite | UR-04、UR-01 | 管理员、独立部署运维 | `CFG-SC-04-N`、`CFG-SC-04-E01`、`CFG-SC-04-E02`、`CFG-SC-04-E03`、`CFG-SC-04-E04` |

### 2.2.1 UC-01 Configuration 启动、状态与健康管理（CFG-UC-01）

**完整用例定义：**参与者：独立部署运维、监控客户端。触发：冷启动、状态查询及本进程 Bootstrap Reload。前置：合法独立 YAML、SQLite 与有效权限。

流程：校验版本/完整性→注册 Common 与专用 RPC→查询真实健康及生效引导配置。异常与恢复：坏库不得 READY、无权不得读取管理数据；排除故障后重启或安全 Reload 并对照实际数据库校验状态。

**完整流程：** 校验独立 YAML 与固定 hostname → 核对 SQLite 版本及完整性 → 注册 Common → 通过管理网络 DNS 验证对外可达性 → 查询实际状态。异常分支通过下表定义；每项均需保留独立可观察证据。

<p class="table-caption">表 2-3 CFG-UC-01 的业务场景与验收</p>

| SC | 输入及故障注入 | 结果与禁止行为（验收谓词） |
|---|---|---|
| `CFG-SC-01-N` | 合法 Seed、版本单行、完整 Schema | 真实 READY；身份/诊断与数据库检查一致 |
| `CFG-SC-01-E01` | 不可用数据库、损坏、版本不兼容或缺失 | 不 READY；原库不自动迁移 |
| `CFG-SC-01-E02` | 无令牌或错误管理员令牌进行受保护查询 | UNAUTHENTICATED；零泄露和副作用 |
| `CFG-SC-01-E03` | 请求 Configuration 自身 Bootstrap Reload | Common 四态真实反映自身引导配置安全切换；不创建独立 Reload 服务或下游业务 Reload |
| `CFG-SC-01-E04` | Bootstrap hostname 非 `configuration`，或独立服务部署后 DNS 别名不可解析、存在同名冲突 | 非法名称不 READY；部署故障不能用 IP 绕过；修复网络后由客户端通过不变的 hostname 恢复访问 |

### 2.2.2 UC-02 查询当前完整业务配置（CFG-UC-02）

**完整用例定义：**参与者：业务 Service、管理员客户端。触发：业务冷启动/显式 Reload、View Schema/数据查询。

前置：数据库 READY，Service 身份与访问范围合法。流程：一次一致性事务装配目标 DTO 和全部 View Hash、整体返回；

View 查询只使用白名单和受控分页。异常与恢复：非法身份、跨 Farm、悬空引用或非法 View 必须拒绝而无部分配置；修复后重新请求并独立复算 Hash。

**完整流程：** 核验服务身份与访问范围 → 开启同一读事务 → 装配 Service/Farm/Task/PointTable → 返回 全局 `config_hash`。异常分支通过下表定义；每项均需保留独立可观察证据。

<p class="table-caption">表 2-4 CFG-UC-02 的业务场景与验收</p>

| SC | 输入及故障注入 | 结果与禁止行为（验收谓词） |
|---|---|---|
| `CFG-SC-02-N` | 有效 Service 和关联资源 | 同事务完整类型化配置；hash 可复算 |
| `CFG-SC-02-E01` | 未知 Service 或无权读取 | 明确拒绝；不返回部分配置 |
| `CFG-SC-02-E02` | 跨 Farm、外键悬空或必要实体缺失 | 拒绝整个配置闭包，不隐式补齐 |
| `CFG-SC-02-E03` | 查询资源限制、并发或数据库读异常 | 同一快照或显式错误，严禁不同快照的业务 View 拼接 |
| `CFG-SC-02-E04` | View 未知、无权、字段非法、Schema 缺失或空 View | 完整 Schema 元信息可发现；非法访问/结构显式错误，查询前后全局 Hash 不变 |

### 2.2.3 UC-03 原子维护配置资源（CFG-UC-03）

**完整用例定义：**参与者：正式管理客户端；CLI 标准运维维护仍只使用整库 Restore。触发：显式 UpdateResources。

前置：管理员授权、白名单字段、单 Writer 有效。流程：单事务校验/写入/提交→从正式 View 内容得到全局 Hash。

异常与恢复：FK、跨 Farm、写锁与 I/O 故障整笔回滚；恢复条件满足后客户端显式重新提交，核查数据库及业务服务旧生效配置。

**完整流程：** 管理员鉴权 → 资源/字段白名单及一致性约束 → 单一 SQLite 写事务 → 原子提交。异常分支通过下表定义；每项均需保留独立可观察证据。

<p class="table-caption">表 2-5 CFG-UC-03 的业务场景与验收</p>

| SC | 输入及故障注入 | 结果与禁止行为（验收谓词） |
|---|---|---|
| `CFG-SC-03-N` | 合法资源变更与原子事务 | 一次提交并产生新的全局 View Hash；业务服务仍保留原生效快照 |
| `CFG-SC-03-E01` | 写事务、校验或外键冲突 | 整事务拒绝，数据库不改变 |
| `CFG-SC-03-E02` | 非法字段、FK/唯一约束或跨 Farm | 整笔回滚，返回确定性拒绝 |
| `CFG-SC-03-E03` | 管理员无权或写事务 I/O 失败 | 拒绝且没有部分提交 |

### 2.2.4 UC-04 检查、备份与安全恢复 SQLite（CFG-UC-04）

**完整用例定义：**参与者：管理员及独立部署运维。触发：数据库检查、备份、恢复。前置：合法管理身份、已有运行库、备份文件大小和 SHA-256 可验证。

流程：检查完整性与版本→SQLite Backup API 导出或隔离验证导入→安全切换并重开连接→回报状态。异常与恢复：校验失败不得替换原库，文件切换失败回退并复核旧库；无可验证库不 READY，禁止隐式 Reload 下游。

**完整流程：** 检查版本与一致性 → SQLite Backup API 导出或隔离导入 → 验证/受控切换 → 重开连接并反馈。异常分支通过下表定义；每项均需保留独立可观察证据。

<p class="table-caption">表 2-6 CFG-UC-04 的业务场景与验收</p>

| SC | 输入及故障注入 | 结果与禁止行为（验收谓词） |
|---|---|---|
| `CFG-SC-04-N` | 合法在线数据库及合法备份文件 | 备份可校验，恢复后新库完整，不自动通知业务服务 |
| `CFG-SC-04-E01` | 版本缺失、多行或不兼容 | 保持不就绪，禁止无依据迁移 |
| `CFG-SC-04-E02` | 导入文件截断、哈希不符或 FK 检查失败 | 拒绝恢复并保护当前数据库 |
| `CFG-SC-04-E03` | 文件替换/重开连接 I/O 失败 | 回退到旧库或明确 `NOT_READY`；不伪报成功 |
| `CFG-SC-04-E04` | 未授权导出或恢复 | 拒绝，零文件输出或持久副作用 |

## 2.3 关键业务交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor U as 业务 Service
    participant CFG as Configuration
    participant DB as SQLite
    actor A as 管理员 CLI
    U->>CFG: GetServiceRuntimeConfig<br/>(service_id)
    CFG->>DB: 同一读事务读取全部<br/>正式 View 及目标服<br/>务配置
    DB-->>CFG: 一致配置快照
    CFG-->>U: 类型化 DTO + 全局<br/>config_hash
    A->>CFG: RestoreDatabase(合<br/>法文件)
    CFG->>DB: 隔离校验、暂停访问、<br/>安全切换
    alt 恢复成功
       DB-->>CFG: 新库一致可读
       CFG-->>A: 数据库恢复成功
       Note over U,CFG: 业务 Service<br/>不自动 Reload，<br/>其已应用 Hash 不变
    else 恢复失败
       DB-->>CFG: 保留/回退原库或声<br/>明不可用
       CFG-->>A: 显式失败
    end
```

<p class="figure-caption">图 2-2 运行配置读取、数据库恢复及生效边界</p>

业务交互属于 CFG-UC-02/04；管理请求不自动触发下游 Reload，Common.ReloadConfig 只加载本服务 Bootstrap。

## 2.4 用例覆盖检查

第 1 章每项异常至少落入一条稳定的 SC 异常分支，且由本章指定的测试条件核验。不能以 UC 主路径通过代替所有异常通过。

<p class="table-caption">表 2-7 全量需求异常—SC 追溯</p>

| 来源异常 ID | 归并用例 | 具体场景分支 |
|---|---|---|
| `CFG-UR01-E01` | `CFG-SC-01` | `CFG-SC-01-E01` |
| `CFG-UR01-E02` | `CFG-SC-01` | `CFG-SC-01-E02` |
| `CFG-UR01-E03` | `CFG-SC-01` | `CFG-SC-01-E03` |
| `CFG-UR02-E01` | `CFG-SC-02` | `CFG-SC-02-E01` |
| `CFG-UR02-E02` | `CFG-SC-02` | `CFG-SC-02-E02` |
| `CFG-UR02-E03` | `CFG-SC-02` | `CFG-SC-02-E03` |
| `CFG-UR02-E04` | `CFG-SC-02` | `CFG-SC-02-E04` |
| `CFG-UR03-E01` | `CFG-SC-03` | `CFG-SC-03-E01` |
| `CFG-UR03-E02` | `CFG-SC-03` | `CFG-SC-03-E02` |
| `CFG-UR03-E03` | `CFG-SC-03` | `CFG-SC-03-E03` |
| `CFG-UR04-E01` | `CFG-SC-04` | `CFG-SC-04-E01` |
| `CFG-UR04-E02` | `CFG-SC-04` | `CFG-SC-04-E02` |
| `CFG-UR04-E03` | `CFG-SC-04` | `CFG-SC-04-E03` |
| `CFG-UR04-E04` | `CFG-SC-04` | `CFG-SC-04-E04` |

# 3. 逻辑视图

P1～P7 是逻辑组件，不等同进程、线程或协程。SQLite 物理 Schema 唯一归第 8.1 节定义。

## 3.1 模块设计（含 Level 1 DFD）

### 3.1.1 组件及 Level 1 DFD

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
P7(["P7 Sqlite<br/>Repository"])
    A["E1 管理员、CLI<br/>与 Web Server"] -->|"F01 View 查询"| P4(["P4 ViewQuery"])
    A -->|"F01 资源 CRUD"| P5(["P5 Resource<br/>Editor"])
    A -->|"F01 DB 管理"| P6(["P6 Database<br/>Manager"])
    P4 -->|"F02 Schema/资源"| A
    P5 -->|"F02 更新结果"| A
    P6 -->|"F02 文件/恢复结果"| A
    P4 --> P7
    P5 --> P7
    P6 --> P7
    P7 --> D2[("D2 事务及连接")]
    P7 <-->|"F07"| DB[("D4 SQLite 业务数<br/>据库")]
```

<p class="figure-caption">图 3-1 Configuration Level 1 DFD · 管理请求与数据库访问</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    B["E2 业务 Service"] -->|"F03 公共请求/运行配置"| P2(["P2 CommonHandler"])
    P2 --> D1
    P2 --> P3(["P3 RuntimeConfigAssembler"])
    P3 --> P7
    H["E3 独立 Docker/运维"] -->|"F05"| P1(["P1 LifecycleBootstrap"])
    Y[("D3 外部 Bootstrap 配置/凭据")] -->|"F06"| P1
    P1 --> D1[("D1 已生效 Bootstrap")]
    P2 -->|"F04 状态/公共响应"| B
    P1 --> P7(["P7 SqliteRepository"])
    P3 -->|"F04 DTO/Hash"| B
```

<p class="figure-caption">图 3-2 Configuration Level 1 DFD · 引导与业务服务读取</p>

<p class="table-caption">表 3-1 Configuration Level 1 组件的输入、输出、职责、持有状态及边界</p>

| 组件 | 输入 | 输出 | 核心职责 | 持有状态 | 责任边界 |
|---|---|---|---|---|---|
| P1 LifecycleBootstrap | 独立部署 Bootstrap、启动和退出请求 | 已校验 Bootstrap、就绪结果 | 引导服务依赖、装配本机资源 | 活动 Bootstrap 与自身生命周期 | 不代替 CLI 启停其他业务 Service |
| P2 CommonHandler | Common 九项请求、活动 Bootstrap | 状态、配置与诊断响应 | 本服务公共接口和配置安全重载 | 自身公共接口观测快照 | 不触发其他业务 Service Reload |
| P3 RuntimeConfigAssembler | Service ID、业务 View 一致性快照 | 完整 DTO、全局 `config_hash` | 同事务的类型化配置装配与交叉引用校验 | 单请求只读快照 | 不返回半份配置、不保存模块私有 Hash |
| P4 ViewQuery | 授权查询、ViewType、白名单字段 | View 数据及 Schema | 受控业务 View 发现、查询与分页 | 单请求查询上下文 | 不暴露源表任意 SQL 或 DDL |
| P5 ResourceEditor | 授权变更、资源键和字段 | 原子事务结果、当前 Hash | 源表合法性、外键及跨 Farm 约束 | 单个写事务 | 不直接写 View、不实行过时 revision CAS |
| P6 DatabaseManager | 管理员检查、导出、恢复请求 | 检查结果、完整备份、恢复裁决 | 一致性备份及隔离验证替换 | 运维操作及安全切换状态 | 失败保留原库，不隐式 Reload 业务服务 |
| P7 SqliteRepository | P1～P6 的受控存储请求 | 事务结果与数据库错误 | 唯一 SQLite 访问边界 | 连接池、事务和恢复屏障 | 不向业务客户端直接暴露源表访问 |

<p class="table-caption">表 3-2 逻辑数据存储与所有权</p>

| 数据 | 写入者 | 读取者 | 语义 |
|---|---|---|---|
| D1 已生效 Bootstrap | P1 | P2 | 本进程配置，不是 SQLite 业务权威 |
| D2 连接/事务状态 | P7 | P3～P6 | 单次请求持有、恢复阶段排空 |
| D4 源表/View | Configuration 的 P7 | P3～P6 | 业务权威仅在 SQLite |

<p class="table-caption">表 3-3 Level 0/1 流量平衡核查</p>

| 跨边界数据流 | Level 1 端点 | 检查 |
|---|---|---|
| F01/F02 | E1↔P4/P5/P6 | 管理输入输出保留 |
| F03/F04 | E2↔P2/P3 | 运行配置及 Common 保留 |
| F05/F06 | E3/D3→P1 | 独立启停及引导保留 |
| F07 | P7↔D4 | SQLite 外部交互保留 |

## 3.2 领域数据模型

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
    class Farm {
        +farm_id
        +enabled
    }
    class ServiceConfig {
        +service_id
        +farm_id
    }
    class TaskConfig {
        +task_id
        +service_id
    }
    class Device {
        +device_id
        +farm_id
    }
    class RuntimeConfig {
        +service_id
        +config_hash
    }
    Farm "1" --> "0..*" ServiceConfig
    Farm "1" --> "0..*" Device
    ServiceConfig "1" --> "0..*" TaskConfig
    RuntimeConfig --> ServiceConfig : assembled_from
    RuntimeConfig --> TaskConfig : includes
```

<p class="figure-caption">图 3-3 Configuration 领域对象关系</p>

<p class="table-caption">表 3-4 领域数据所有权及不变量</p>

| 领域对象 | 权威/装配方 | 不变量 |
|---|---|---|
| Farm、ServiceConfig、TaskConfig、Device | SQLite 规范化源表 | 跨 Farm 引用合法；enabled 不等于实际运行状态 |
| RuntimeConfig | P3 同一 SQLite 事务组装 | 完整业务关联和全局 `config_hash` |
| ViewSchema | P4 正式 View 元数据白名单 | 不伪造 View 物理主键；查询不改变 Hash |
| Bootstrap | P1 自身配置 | 不替代 SQLite 业务配置 |

## 3.3 状态机

下图是 **Restore 业务状态**；进程生命周期仅在 6.1 定义。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> VALIDATING: 管理员<br/>Restore 请求
    VALIDATING --> AVAILABLE: 预校验拒绝
    VALIDATING --> QUIESCING: 文件/Schema/<br/>完整性合格
    QUIESCING --> SWITCHING: 安全排空访问
    SWITCHING --> AVAILABLE: 新库验证通过
    SWITCHING --> ROLLBACK: 切换或重开失败
    ROLLBACK --> AVAILABLE: 原库恢复可用
    ROLLBACK --> UNAVAILABLE: 无有效库
```

<p class="figure-caption">图 3-4 SQLite 恢复业务状态机</p>

<p class="table-caption">表 3-5 业务状态与转换安全条件</p>

| 状态 | 允许操作 | 禁止行为 |
|---|---|---|
| AVAILABLE | 正常授权操作 | 未验证库不可服务 |
| VALIDATING | 隔离校验候选文件 | 不影响当前有效数据库 |
| QUIESCING/SWITCHING | 排空并替换 | 不接收新的数据库操作 |
| ROLLBACK | 验证与恢复旧库 | 不报告恢复成功 |
| UNAVAILABLE | 拒绝数据库访问 | 不伪装 READY |

## 3.4 错误类设计

<p class="table-caption">表 3-6 逻辑错误类及接口传播</p>

| 类型 | 发现组件 | 处理与映射 |
|---|---|---|
| 身份和权限 | P2/P4/P5/P6 | UNAUTHENTICATED/PERMISSION_DENIED；零越权副作用 |
| 输入与字段白名单 | P4/P5 | INVALID_ARGUMENT/NOT_FOUND；不暴露源表 SQL |
| 关联和约束 | P3/P5/P7 | FAILED_PRECONDITION/ALREADY_EXISTS；DTO 整包失败或事务回滚 |
| DB 依赖故障 | P1/P7 | UNAVAILABLE；不能误报 READY |
| Common 不适用可选能力 | P2 | UNIMPLEMENTED；能力清单同步 |
| 结果不确定 | P6/P7 | 显式失败并保护数据库，不把 UNKNOWN 当成功 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["责任组件发现错误"] --> B["确定错误类与事务副作用"]
    B --> C{"可确认结果？"}
    C -->|是| D["回滚或保留最后有效状态"]
    C -->|否| E["隔离资源，记录 UNKNOWN"]
    D --> F["第 7.3 节统一 gRPC 错误映射"]
    E --> F
```

<p class="figure-caption">图 3-5 错误归类与传播</p>

## 3.5 组件协作

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor B as 业务 Service
    participant P2 as CommonHandler
    participant P3 as RuntimeConfigAssembler
    participant P7 as SqliteRepository
    participant DB as SQLite
    B->>P2: 获取服务运行配置
    P2->>P3: 类型及 Service ID
    P3->>P7: 开始单一只读事务
    P7->>DB: 读取相关 DTO<br/>与全部正式 View
    DB-->>P7: 同一快照
    P7-->>P3: 完整闭包及 Hash
    P3-->>B: DTO + config_hash
```

<p class="figure-caption">图 3-6 读取与 Restore 的逻辑协作 · 只读查询</p>

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant P7 as SqliteRepository
    actor A as 管理员 CLI
    participant P6 as DatabaseManager
    A->>P6: RestoreDatabase 文件
    P6->>P7: 校验并安全替换
    alt 新库有效
       P7-->>P6: 成功
       P6-->>A: 完成且不自动业务 Reload
    else 不可恢复或文件损坏
       P7-->>P6: 原库有效或明确不可用
       P6-->>A: 失败
    end
```

<p class="figure-caption">图 3-7 读取与 Restore 的逻辑协作 · 恢复事务</p>

<p class="table-caption">表 3-7 逻辑协作与用例关联</p>

| 逻辑协作 | 涉及组件 | 业务不变量 | UC |
|---|---|---|---|
| 运行配置 | P2/P3/P7 | 完整关联、全局 Hash 同事务 | CFG-UC-02 |
| View Schema 查询 | P4/P7 | 管理员白名单、不影响 Hash | CFG-UC-02 |
| 源表维护 | P5/P7 | 原子提交或回滚 | CFG-UC-03 |
| 数据库恢复 | P6/P7 | 校验旧库保护、不广播 Reload | CFG-UC-04 |

# 4. 进程视图

本章是模块生命周期及启动/退出的唯一规范。Configuration 为独立单进程服务，不启动配置广播、周期轮询或候选发布任务。

## 4.1 模块生命周期状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> STARTING: 独立进程启动
    STARTING --> READY: Bootstrap、<br/>数据库与 RPC<br/>均有效
    STARTING --> FAILED: 启动参数、<br/>Schema 或资源<br/>不可用
    READY --> RESTORING: 已授权 Restore<br/>并完成预校验
    RESTORING --> READY: 成功替换或失败<br/>后原库可用
    RESTORING --> FAILED: 原库与恢复库均<br/>不可验证
    READY --> STOPPING: 收到退出信号
    FAILED --> STOPPING: 清理或收到退出<br/>信号
    RESTORING --> STOPPING: 停机请求，先完<br/>成安全收敛
    STARTING --> STOPPING: 启动中收到退出<br/>信号
    STOPPING --> STOPPED: 请求排空与资源<br/>关闭完成
    STOPPED --> [*]
```

<p class="figure-caption">图 4-1 Configuration 生命周期状态机</p>

<p class="table-caption">表 4-1 模块生命周期状态机约束与验收</p>

| 状态 | 进入条件 | 对外状态与业务准入 | 离开条件 |
|---|---|---|---|
| STARTING | 读取独立 YAML、初始化与检验数据库、注册 gRPC | 非 READY；不接受有效业务配置查询 | 全部有效进 READY；不可恢复失败进 FAILED |
| READY | Bootstrap、当前 Schema、SQLite 完整性及 gRPC 可用 | READY；允许授权查询与管理操作 | Restore 进 RESTORING；退出进 STOPPING |
| RESTORING | 合法备份文件通过隔离预校验，准备排空在途访问 | 非 READY；拒绝新配置访问，停止新写入 | 新库生效或原库恢复有效则 READY；均失效则 FAILED |
| FAILED | 启动或恢复出现无法继续安全运行的错误 | 非 READY；不提供业务配置；保留故障信息 | 清理后退出，修复需外部重新启动 |
| STOPPING | SIGTERM/SIGINT 或受控退出、故障清理 | 非 READY；拒绝新请求并排空在途工作 | 连接关闭并释放资源至 STOPPED |
| STOPPED | 关闭完成 | 不再监听 | 进程退出 |

本服务没有“等待其他 Configuration Service”的状态；自身 Bootstrap 不存在或非法、当前数据库版本不兼容时不得循环伪装 READY。Restore 失败但原库仍可验证时返回 READY 并记录失败结果；无法证明任一库有效则进入 FAILED。

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["独立进程启动"]) --> B["读取 YAML 与管理员 Bearer 环境变量"]
    B --> C{"hostname 为 configuration 且引导与身份合法？"}
    C -->|否| F["FAILED：记录原因并清理退出"]
    C -->|是| D["打开 SQLite；不存在时建立当前 Schema"]
    D --> E{"应用标识恰一行 wind-hub、完整性与 FK 校验通过？"}
    E -->|否| F
    E -->|是| G["同步自身 serv_configuration 配置的受控事务"]
    G --> H{"同步提交成功？"}
    H -->|否| F
    H -->|是| I["装配并注册 Common 与专用 gRPC"]
    I --> J{"入站服务可用？"}
    J -->|否| F
    J -->|是| K(["READY：接受授权请求"])
```

<p class="figure-caption">图 4-2 Configuration 冷启动流程</p>

启动失败不修改已存在的合法配置库结构，不绕过数据库校验；必须清理已打开连接和监听资源。业务 Service 后续通过 Configuration 获取完整配置，其启动不属于本模块启动流程。启动完成后的独立运维顺序见第 6 章。

### 4.2.2 退出流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["收到 SIGTERM/SIGINT 或受控退出"]) --> B["状态进入 STOPPING 并停止新请求"]
    B --> C{"是否有在途事务或 Restore？"}
    C -->|有| D["有界排空：提交/回滚事务，Restore 完成或安全恢复旧库"]
    D --> E["关闭 SQLite 连接并回收临时文件"]
    C -->|无| E
    E --> F["停止 gRPC 监听并释放服务器资源"]
    F --> G(["STOPPED：退出进程"])
```

<p class="figure-caption">图 4-3 Configuration 退出与资源释放流程</p>

对无法在有界时间内完成的事务或恢复，不得继续宣称停机成功；必须报告失败并保留可恢复的原库或新库，不允许中断后形成不可判定的活动库。退出不发出下游业务 Reload，不删除 SQLite 持久卷。控制状态与请求排空的并发所有权应与第 4 章一致。

## 4.3 运行时执行单元与任务映射

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    subgraph P0["P0 Configuration 进程"]
        subgraph T0["主线程 T0"]
            L["P1 LifecycleCoordinator"]
            subgraph LOOP["gRPC Event Loop（按实现选型）"]
                direction LR
                C1["C1 Common RPC / P2"]
                C2["C2 配置/View 查询 / P3、P4"]
                C3["C3 CRUD / P5"]
                C4["C4 DB 管理 / P6"]
            end
        end
        subgraph T1["T1 SQLite 阻塞 I/O 线程"]
            R["P7 SqliteRepository"]
        end
    end
    C2 -.->|"有界 DB 操作"| R
    C3 -.->|"有界 DB 操作"| R
    C4 -.->|"有界 DB 操作"| R
```

<p class="figure-caption">图 4-4 Configuration 进程与执行任务映射</p>

<p class="table-caption">表 4-2 执行单元、组件和所有权</p>

| 执行单元 | 类型和父级 | 组件及触发 | 资源所有者 |
|---|---|---|---|
| P0 | Configuration 进程 | P1～P7 | 独立 Docker/运维 |
| T0 | P0 主线程 | P1 启停与监听 | 生命周期协调 |
| C1 | T0 gRPC 请求协程 | P2 Common | gRPC Server |
| C2 | T0 gRPC 请求协程 | P3/P4 查询 | SQLite 事务协调 |
| C3 | T0 gRPC 请求协程 | P5 CRUD | SQLite 写事务协调 |
| C4 | T0 gRPC 请求协程 | P6 检查/备份/恢复 | DB 文件管理 |
| T1 可选 | P0 阻塞 I/O 工作线程 | P7 SQLite | 生命周期协调 |

若实际是同步 gRPC Server/线程池，必须用真实线程模型替换 C1～C4；禁止制造空协程、违反 SQLite 线程所有权。

## 4.4 并发、同步与调度

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant Q as C2 Query
    participant W as C3 CRUD
    participant M as C4 DB Admin
    participant DB as P7 SQLite
    par 一致读
       Q->>DB: 同一只读事务 DTO 和全部 View
       DB-->>Q: 一致性结果
    and 写操作
       W->>DB: 白名单校验及 COMMIT/ROLLBACK
       DB-->>W: 确定事务结果
    and 备份
       M->>DB: SQLite Backup API
       DB-->>M: 一致数据库文件
    end
    M->>DB: 已验证候选 Restore 请求
    DB->>DB: 拒绝新访问，排空在途事务并切换
    DB-->>M: 新库有效或旧库恢复/明确不可用
```

<p class="figure-caption">图 4-5 SQLite 一致性与恢复并发</p>

<p class="table-caption">表 4-3 并发仲裁和不可破坏的不变量</p>

| 竞争 | 负责组件 | 仲裁与安全约束 |
|---|---|---|
| 读与写 | P7 | 一致性快照；Hash/DTO 同事务 |
| 写与写 | P7 | SQLite 写锁、有界超时、全部回滚 |
| 备份与写 | P6/P7 | Backup API，不裸复制 WAL 文件 |
| Restore 与所有 DB 操作 | P6/P7 | 预校验、互斥排空、安全重开 |
| Common.ReloadConfig 与业务数据库 | P1/P2 | 只管理自身 Bootstrap，不修改业务配置 |

## 4.5 资源管理与故障恢复

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["SQLite、RPC 或 Restore 故障"] --> B{"原活动数据库可验证？"}
    B -->|是| C["回滚或拒绝当前请求"]
    C --> D["按第 3.4 节返回准确错误"]
    B -->|否| E["FAILED：不再提供业务配置"]
    E --> F["排空连接和在途操作，清理临时文件"]
    F --> G["STOPPED / 外部重启"]
```

<p class="figure-caption">图 4-6 资源故障处理流程</p>

<p class="table-caption">表 4-4 资源所有权与关闭</p>

| 资源 | 所有者 | 停止与故障处理 |
|---|---|---|
| gRPC Listener | P1 | 先禁新调用再释放 |
| SQLite 连接和事务 | P7 | 请求完成即释放，Restore 前排空 |
| 恢复/备份临时文件 | P6 | 校验原子替换，保留有效旧库 |
| Bootstrap 生效配置 | P1 | Reload 失败保留原值 |
| 受管线程/请求任务 | P1/P2/P7 | 有界取消，退出无孤儿任务 |

# 5. 开发视图

本章只定义源码组织、责任和依赖；第 4 章是唯一的生命周期规范。Configuration 不依赖其他业务 Service 的就绪状态，且不归 CLI 管理；不得因此省略自身的进程退出和异常清理机制。

## 5.1 工程目录结构

策略参数、曲线、资源绑定、录波配额、质量、操作目标和版本依赖由 limits 按本地值判定。capability 校验风机曲线、光伏温域和有功无功写入语义。持久层读取同一快照中的单位、任务及设备归属事实，协议映射保留字段存在性，不把缺省零值当作缺失。

运行配置从同一个只读事务取值。应用用例 `runtime.read_runtime` 选择服务分支，校验版本与基础设施，再按服务生成输出。

持久化端只向信号规则提交标量与匹配行，`domain/services/signals.py` 判定派生运算、直接信号、审批和只读来源冲突。

`capability.py` 以物理区间、策略和保留量判定容量可行性。评价字段先解码，再与 EE 共用同一份依据约束。离线校验与运行快照保持同源。

变更入口先将标量、动作和键解码为本地变更，保留原键的回执顺序。应用用例按请求标识和确定性载荷摘要检查重放，写入器在单个事务内检查主键、关联、策略迁移、EM 控制配置及 EE 评价配置，计算全局 Hash，回执编码成功后才提交。

在线与离线入口共用校验，离线编辑无需启动 RPC 服务。当前进程只缓存最近 1024 个成功请求，恢复数据库后清空。重启、淘汰或恢复后不得假定已去重，丢回执先核对权威状态。

跨重启保证需另审持久台账、原子提交、保留期和迁移，当前缓存不能作为验收证据。

配置服务采用端口与适配器。领域层定义变更约束。应用层管理请求重放与事务执行顺序。SQLite 实现持久化，RPC 接入负责消息翻译。对工作库开放稳定的离线接口，禁止调用方直接依赖服务私有方法。替换工作库不得修改原始库。

```text
src/configuration_service/
├── application/
│   ├── use_cases/
│   │   ├── __init__.py
│   │   ├── changes.py
│   │   └── runtime.py
│   └── __init__.py
├── domain/
│   ├── services/
│   │   ├── __init__.py
│   │   ├── capability.py
│   │   ├── changes.py
│   │   ├── limits.py
│   │   └── signals.py
│   └── __init__.py
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/
│   │   │   ├── __init__.py
│   │   │   ├── changes.py
│   │   │   └── server.py
│   │   └── __init__.py
│   ├── persistence/
│   │   ├── __init__.py
│   │   ├── backup.py
│   │   ├── domain_policy.py
│   │   ├── energy_runtime.py
│   │   ├── evaluation_runtime.py
│   │   ├── inventory.py
│   │   ├── mutations.py
│   │   ├── resources.py
│   │   ├── runtime_tables.py
│   │   ├── sink_ownership.py
│   │   ├── sqlite_repository.py
│   │   └── view_snapshot.py
│   └── __init__.py
├── __init__.py
├── __main__.py
├── main.py
└── offline.py
```

配置离线能力经 `offline.py` 对外提供。源表及视图契约见 `src/contracts/configuration.proto`。业务逻辑不应通过 RPC Adapter 绕过数据约束直接执行任意 SQL；生命周期对象统一持有 gRPC、SQLite 连接和在途操作的关闭责任。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 分层职责及对应测试约束与验收</p>

| 组件/职责 | 输入 | 输出与不变量 | 验证对象 |
|---|---|---|---|
| Bootstrap / Lifecycle | YAML、进程信号、依赖构造结果 | 唯一进程状态、启动失败回收、退出停止新接入 | CFG-UC-01 |
| gRPC Adapter | Common/专用 RPC、Bearer 身份 | 认证、消息映射、超时与错误码，不直接构造任意 SQL | CFG-UC-01～04 |
| RuntimeConfig Query | Service ID、只读事务快照 | 同事务类型化配置闭包与全局 Hash | CFG-UC-02 |
| View Schema / Query | ViewType、字段白名单、分页 | 仅发布正式 View 元数据及有界数据；拒绝未授权 | CFG-UC-02 |
| Transaction Repository | 合法 CRUD、SQLite 连接 | 单个写事务全提交或全回滚；FK 与 Farm 约束 | CFG-UC-03 |
| Backup / Restore | SQLite 文件与校验元信息 | 一致备份、隔离验证、失败保留旧库 | CFG-UC-04 |

## 5.3 静态依赖方向与端口实现

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    MAIN["main.py：入口与生命周期"] --> APP["运行服务与用例协调"]
    MAIN --> RPC["gRPC 入站适配器"]
    RPC --> APP
    APP --> DBPORT["SQLite 访问接口"]
    REPO["Repository / Backup 实现"] -.->|"实现"| DBPORT
    REPO --> DB[("SQLite")]
    RPC --> CONTRACT["Common / Configuration Proto"]
```

<p class="figure-caption">图 5-1 Configuration 开发依赖与组件装配</p>

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-2 源码、运行单元与验收归属</p>

| 运行职责 | 开发代码责任 | 测试 |
|---|---|---|
| P1 生命周期 | main/bootstrap 入口及资源关闭 | CFG-TC-01、CFG-TC-01 |
| C1/P2 Common | gRPC Adapter | CFG-TC-01、CFG-TC-01 |
| C2/P3/P4 查询 | DTO、View Schema/受控读取 | CFG-TC-02、CFG-TC-02 |
| C3/P5 CRUD | SQLite 白名单原子维护 | CFG-TC-03 |
| C4/P6 DB 管理 | Backup/Restore | CFG-TC-04、CFG-TC-04 |
| P7 Repository | DB 访问/事务/连接 | CFG-TC-03、CFG-TC-01 |

源码必须按本设计的功能职责和依赖边界落地，不为符合目录而创建空抽象层。

## 5.5 裁剪与一致性要求

源码目录以实际服务职责为依据；不创建空抽象或兼容层。各运行任务、组件、配置源、接口适配与 TC 应具备可核对的映射，领域数据库模型在第 8 章唯一规定。

# 6. 物理视图（部署视图）

Configuration 是独立 Docker/Compose Project 的服务，**不由 CLI 批量部署、停止或重建**。

其自身 Bootstrap 的显式 `CommonService.ReloadConfig` 仅由具备授权的管理客户端按统一 RPC 调用，并不替代独立进程生命周期管理。

使用与其他 wind-hub 模块同一 OCI 镜像，但启动入口 `serve configuration`，仅挂载自身独立 YAML 和 SQLite 单写者持久卷，不挂载业务配置快照。

gRPC 管理接口经 windhub bridge 的服务 DNS 地址暴露给 CLI 和业务容器；不要求 NATS、Kafka、Redis、TDengine READY。

运维负责共享 bridge 网络与必要卷准备、单独的配置服务 Compose `up -d`，确认 SQLite `meta_db_version.version=现行结构` 且 Common READY；

然后才允许其他业务容器冷启动。CLI `deploy up --all` 永远不包含 Configuration，业务部署 `down` 不能删除其容器/卷。

Configuration 与 CLI 独立 YAML 是全系统仅有的独立模块引导文件，业务服务只有 SERVICE_ID/CONFIGURATION_ENDPOINT。

## 6.1 部署拓扑及网络依赖

Configuration 的服务身份名称固定为 `configuration`，以共享 windhub 管理网络中的 DNS 名称/别名供其他 Compose Project 查询；

容器名或实际 IP 可变化，但该名称在同一管理网络中必须唯一且解析到当前 Configuration 服务。非容器部署须由部署管理提供等效受控 DNS/hosts 解析，不能把 IP 硬编码到业务配置。

客户端统一从 `CONFIGURATION_ENDPOINT=configuration:50051` 引导，改变监听端口必须同步变更该端口；

监听 `bind_host` 不能替代对外 hostname。业务模块在冷启动及显式 Reload 时通过该逻辑地址获取配置，失联后有界超时、退避、重新解析和连接；

无有效配置不可 READY，Reload 失败保留旧生效配置及 Hash。名称解析和客户端重连属于客户端与部署责任，不由 Configuration 服务代替重连。

业务 Service 的冷启动顺序：Configuration READY → 各业务 Service gRPC 获取配置 → 根据启用的 Task 初始化 NATS/Kafka/Redis/TDengine/设备等运行依赖。

CLI 可以独立启动，但**不控制 Configuration 容器生命周期**；CLI 管理其他业务容器及其显式 Reload。

运行期业务依赖由有效 Task 确定，不要求所有中间件都处于 READY。Command/Delivery/Storage 可靠业务状态不可因配置调整而丢弃。

## 6.2 配置、资源和故障域

写入白名单与资源级权限、输入大小与速率限制、跨 Farm 引用拒绝、事务冲突、恢复文件校验与原子替换应输出可定位错误。监测 SQLite 打开状态、版本校验、事务读写、配置查询失败率、备份恢复结果和服务健康，不能把 gRPC 端口已监听当作数据库 READY。

# 7. 对外接口与通信契约

**公共接口约束：**九项 Common RPC 及消息契约以《Common_接口设计.md》为唯一依据。`GetConfig` 返回本模块实际生效的 Bootstrap 配置、Hash 和加载时刻；

`ReloadConfig` 显式安全应用 Bootstrap 变更。业务数据 View 不属于 Common.GetConfig 的 Bootstrap 载荷。

接口实现必须由真实 Protobuf Descriptor、服务端注册和独立验收核对。

## 7.1 接口分类与责任

评价任务配置只定义已发布规则、对象范围、信号、分发与在线启动意图。历史操作引用已生效任务，运行队列、删除范围和试算结果均不进入配置库。

公共接口以冻结的《Common_接口设计.md》为唯一规范，模块专属定义不得覆盖公共契约。本模块专用接口由本章定义，不在此重新复制公共消息字段或枚举。

<p class="table-caption">表 7-1 公共接口的实际实现与归属（Common RPC、Configuration 的职责与适用性）</p>

| Common RPC | Configuration 的职责与适用性 |
|---|---|
| `GetServiceInfo` | 返回实际服务身份、进程角色和启动信息 |
| `GetServiceStatus` | 返回实际 SQLite 健康、状态及依赖 |
| `GetCapabilities` | 如实列出当前注册和支持的能力 |
| `GetMetrics` | 返回实际采集的指标、单位和统计窗口 |
| `GetEvents` | 返回实际事件及规范空结果 |
| `Diagnose` | 有界诊断数据库与通信，不执行管理写入 |
| `GetConfig` | 查询本服务最后成功加载的 `ConfigurationBootstrapConfig`（不包含管理员令牌、文件系统敏感路径）、当前全局业务 View `config_hash`、`config_loaded_at`；不得泄露管理令牌、数据库敏感内容或把当前 SQLite 业务数据伪装为已生效引导配置；无合法生效配置时按 Common 返回 `FAILED_PRECONDITION` |
| `ReloadConfig` | 仅安全加载本服务自身 Bootstrap 的变化，按公共四态返回，不触发业务库修改及下游 Reload |
| `Watch` | 必须支持 `service.status`，载荷为公共 `GetServiceStatusResponse`；当前不增加额外配置事件 Topic，数据库修改不自动通知业务服务 |

**Common 适用性规则：**所有九项 Common RPC 采用统一入口和公共消息契约。对本模块没有业务意义、且 Common 允许不适用的可选能力，RPC 应明确返回 gRPC `UNIMPLEMENTED`（验收状态写作 `NOT_IMPLEMENTED`），并在 `GetCapabilities` 中如实声明不支持；

不得以空列表、零指标或虚构数据冒充能力。基本身份、状态、已生效配置与配置生命周期等本模块必需能力不得以不适用为由省略。功能已实现而当前无数据时应返回合法空结果，不得误报 `UNIMPLEMENTED`。数据库运行状态及真正依赖仍按本服务规则报告。

Configuration 不注册旧 `ServiceConfigControl.ReloadConfig`，不建立应用层 View 配置查询缓存。

`GetConfig.applied_config` 为自身最后成功生效的 `ConfigurationBootstrapConfig`（隐去管理员令牌和私有文件路径），`config_loaded_at` 为其生效时间；

`GetConfig.config_hash` 与状态中的 `config_hash` 是当前正式业务 View 的权威全局 Hash，**不是** Bootstrap 的独立版本。

数据库发生变化不等于其他 Service 已成功 Reload，Watch 不得在每次推送时重新计算全库 Hash。

## 7.2 专用接口契约

**目标 Protobuf 线协议完整代码**

下列 Protobuf 定义规定 Configuration 的线协议。目标编译依赖 `contracts/energy_evaluator_config.proto` 与 `contracts/energy_manager_config.proto`，其中 `EnergyManagerRuntimeConfig` 须由 EnergyManager 契约提供；

实现时必须连同生成绑定、服务端、调用方、测试一并变更，禁用字段号按 `reserved` 保留。公共 RPC 和 `windhub.common` 消息只引用 Common，不在此重定义。

```protobuf
syntax = "proto3";

package windhub.configuration;

import "contracts/common.proto";
import "contracts/energy_manager_config.proto";
import "contracts/energy_evaluator_config.proto";

enum ServiceType {
  SERVICE_TYPE_UNSPECIFIED = 0;
  SERVICE_COLLECTOR = 1;
  SERVICE_SINK = 2;
  SERVICE_STORAGE = 3;
  SERVICE_COMMANDER = 4;
  SERVICE_GATEWAY = 5;
  SERVICE_DATA_GENERATOR = 6;
  SERVICE_ENERGY_MANAGER = 7;
  SERVICE_ENERGY_EVALUATOR = 8;
}
message GetServiceRuntimeConfigRequest {
  ServiceType service_type = 1;
  string service_id = 2;
}
message DomainPolicy {
  string id = 1;
  string farm_id = 2;
  string scope = 3;
  string object_id = 4;
  string kind = 5;
  string name = 6;
  uint32 revision = 7;
  int64 from_ms = 8;
  optional int64 to_ms = 9;
  bool enabled = 10;
  repeated string inputs = 11;
  oneof spec {
    AlarmSpec alarm_spec = 20;
    StateSpec state_spec = 21;
    ParameterSpec parameter_spec = 22;
    CurveSpec curve_spec = 23;
    SignalSpec signal_spec = 24;
    QualitySpec quality_spec = 25;
    OperationSpec operation_spec = 26;
    RecordingSpec recording_spec = 27;
    ResourceSpec resource_spec = 28;
    BindingSpec binding_spec = 29;
  }
}
message AlarmSpec {
  string severity = 1;
  string vendor = 2;
  string code = 3;
  string detector = 4;
  uint64 mask = 5;
  optional double low = 6;
  optional double high = 7;
  double hysteresis = 8;
  uint64 assert_ms = 9;
  uint64 clear_ms = 10;
  bool ack_required = 11;
  string maintenance_role = 12;
  string recording_id = 13;
  string logic = 14;
  repeated string children = 15;
  string unit = 16;
  uint64 window_ms = 17;
}
message StateSpec {
  string axis = 1;
  string state = 2;
  string vendor_code = 3;
  int32 priority = 4;
  string logic = 5;
  repeated string conditions = 6;
}
message ParameterSpec {
  double value = 1;
  string unit = 2;
  double minimum = 3;
  double maximum = 4;
  bool overridable = 5;
}
message CurveSpec {
  string kind = 1;
  string x_unit = 2;
  string y_unit = 3;
  repeated double x = 4;
  repeated double y = 5;
  string interpolation = 6;
  string outside = 7;
  string condition_id = 8;
}
message SignalSpec {
  string role = 1;
  string device_id = 2;
  string point = 3;
  string operator = 4;
  reserved 5;
  string unit = 6;
  uint64 max_skew_ms = 7;
  optional string approved_digest = 8;
  optional string reviewer_id = 9;
  optional int64 reviewed_ms = 10;
}
message QualitySpec {
  string test = 1;
  string purpose = 2;
  uint64 window_ms = 3;
  double limit = 4;
  string unit = 5;
  string action = 6;
  repeated string roles = 7;
}
message OperationSpec {
  string action = 1;
  string output_role = 2;
  string feedback_role = 3;
  string interlock_id = 4;
  uint64 timeout_ms = 5;
  double tolerance = 6;
  optional double minimum = 7;
  optional double maximum = 8;
  optional double value = 9;
  string permit_role = 10;
  string command_task_id = 11;
}
message RecordingSpec {
  repeated string roles = 1;
  uint64 pre_ms = 2;
  uint64 post_ms = 3;
  uint64 sample_ms = 4;
  uint64 merge_ms = 5;
  uint64 max_ms = 6;
  uint32 retain_days = 7;
  uint64 quota_bytes = 8;
}
message ResourceSpec {
  string infrastructure_id = 1;
  string kind = 2;
  string namespace = 3;
  optional uint32 db_index = 4;
  string key_prefix = 5;
  string sink_id = 6;
  string delivery_id = 7;
  uint64 ttl_ms = 8;
  uint64 quota_bytes = 9;
  uint32 rate_limit = 10;
}
message BindingSpec {
  string resource_id = 1;
  string consumer = 2;
  string purpose = 3;
  string access = 4;
  string credential_ref = 5;
}
message ServiceRuntimeConfigResponse {
  repeated DomainPolicy policies = 18;
  reserved 1;
  string config_hash = 2;
  ServiceType service_type = 3;
  string service_id = 4;
  oneof config {
    CollectorRuntimeConfig collector = 10;
    SinkRuntimeConfig sink = 11;
    StorageRuntimeConfig storage = 12;
    CommanderRuntimeConfig commander = 13;
    GatewayRuntimeConfig gateway = 14;
    DataGeneratorRuntimeConfig data_generator = 15;
    windhub.energy_manager.EnergyManagerRuntimeConfig energy_manager = 16;
    windhub.energy_evaluator.EnergyEvaluatorServiceConfig energy_evaluator = 17;
  }
}

enum ResourceType {
  RESOURCE_TYPE_UNSPECIFIED = 0;
  RESOURCE_INST_BROKER = 1;
  RESOURCE_INST_DEV_EXT_ADS = 2;
  RESOURCE_INST_DEV_EXT_IEC104 = 3;
  RESOURCE_INST_DEV_EXT_MODBUS = 4;
  RESOURCE_INST_DEVICE = 5;
  RESOURCE_INST_SINK = 6;
  RESOURCE_INST_SINK_EXT_GATEWAY = 7;
  RESOURCE_INST_SINK_EXT_KAFKA = 8;
  RESOURCE_INST_SINK_EXT_MODBUS = 9;
  RESOURCE_INST_SINK_EXT_REDIS = 10;
  reserved 11; // obsolete RESOURCE_META_CONFIG_REVISION
  RESOURCE_META_DATATYPE = 12;
  RESOURCE_META_DB_VERSION = 13;
  RESOURCE_META_IEC104_COT = 14;
  RESOURCE_META_IEC104_TYPE = 15;
  RESOURCE_META_PROTOCOL = 16;
  RESOURCE_META_PROTOCOL_DATATYPE = 17;
  RESOURCE_META_QUANTITY = 18;
  RESOURCE_META_UNIT = 19;
  RESOURCE_DEV_FARM = 20;
  RESOURCE_DEV_GROUP = 21;
  RESOURCE_DEV_MODEL = 22;
  RESOURCE_PT_BUSINESS_POINT = 23;
  RESOURCE_PT_GROUP = 24;
  RESOURCE_PT_MEMBER = 25;
  RESOURCE_PT_POINT = 26;
  RESOURCE_PT_POINT_EXT_ADS = 27;
  RESOURCE_PT_POINT_EXT_IEC104 = 28;
  RESOURCE_PT_POINT_EXT_MODBUS = 29;
  RESOURCE_PT_POINT_GROUP = 30;
  RESOURCE_PT_SET = 31;
  RESOURCE_PT_TABLE = 32;
  RESOURCE_SERV_COLLECTOR = 33;
  RESOURCE_SERV_COMMANDER = 34;
  RESOURCE_SERV_CONFIGURATION = 35;
  RESOURCE_SERV_DATA_GENERATOR = 36;
  RESOURCE_SERV_GATEWAY = 37;
  RESOURCE_SERV_SINK = 38;
  RESOURCE_SERV_STORAGE = 39;
  RESOURCE_SERV_STORAGE_FARM = 40;
  RESOURCE_TASK_COLLECTOR = 41;
  RESOURCE_TASK_COMMANDER = 42;
  RESOURCE_TASK_DATA_GENERATOR = 43;
  RESOURCE_TASK_DELIVERY = 44;
  RESOURCE_TASK_GATEWAY = 45;
  RESOURCE_SERV_ENERGY_MANAGER = 46;
  RESOURCE_SERV_ENERGY_MANAGER_MODE = 47;
  RESOURCE_SERV_ENERGY_MANAGER_POLICY = 48;
  RESOURCE_SERV_ENERGY_MANAGER_DEVICE = 49;
  RESOURCE_SERV_ENERGY_MANAGER_POINT = 50;
  RESOURCE_SERV_ENERGY_EVALUATOR = 51;
  RESOURCE_SERV_EVALUATION_BASIS = 52;
  RESOURCE_SERV_EVALUATION_RULE = 53;
  RESOURCE_TASK_EVALUATION = 54;
  RESOURCE_SERV_ENERGY_TRIAL = 55;
  RESOURCE_SERV_DOMAIN_POLICY = 56;
}

message ScalarField {
  string column = 1;
  windhub.common.ScalarValue value = 2;
}
message ResourceKey {
  ResourceType type = 1;
  repeated ScalarField key_fields = 2;
}
message ResourceRecord {
  ResourceType type = 1;
  repeated ScalarField fields = 2;
}
message GetSourceResourceRequest { ResourceKey key = 1; }
message SourceResourceResponse { ResourceRecord resource = 1; reserved 2; }
message ListSourceResourcesRequest {
  ResourceType type = 1;
  repeated FieldPredicate filters = 2;
  uint32 page_size = 3;
  string page_token = 4;
}
message ListSourceResourcesResponse {
  repeated ResourceRecord resources = 1;
  string next_page_token = 2;
  reserved 3;
}
enum ViewType {
  VIEW_TYPE_UNSPECIFIED = 0;
  VIEW_DEV_FARM = 1;
  VIEW_INST_DEVICE = 2;
  VIEW_INST_SINK = 3;
  VIEW_PT_TABLE = 4;
  VIEW_SERV_COLLECTOR = 5;
  VIEW_SERV_COMMANDER = 6;
  VIEW_SERV_CONFIGURATION = 7;
  VIEW_SERV_DATA_GENERATOR = 8;
  VIEW_SERV_GATEWAY = 9;
  VIEW_SERV_SINK = 10;
  VIEW_SERV_STORAGE_FARM = 11;
  VIEW_SERV_STORAGE = 12;
  VIEW_TASK_COLLECTOR = 13;
  VIEW_TASK_COMMANDER = 14;
  VIEW_TASK_DATA_GENERATOR = 15;
  VIEW_TASK_DELIVERY = 16;
  VIEW_TASK_GATEWAY = 17;
  VIEW_SERV_ENERGY_MANAGER = 18;
  VIEW_SERV_ENERGY_MANAGER_MODE = 19;
  VIEW_SERV_ENERGY_MANAGER_POLICY = 20;
  VIEW_SERV_ENERGY_MANAGER_DEVICE = 21;
  VIEW_SERV_ENERGY_MANAGER_POINT = 22;
  VIEW_SERV_ENERGY_EVALUATOR = 23;
  VIEW_SERV_EVALUATION_BASIS = 24;
  VIEW_SERV_EVALUATION_RULE = 25;
  VIEW_TASK_EVALUATION = 26;
  VIEW_SERV_ENERGY_TRIAL = 27;
  VIEW_SERV_DOMAIN_POLICY = 28;
}
message ViewKey {
  ViewType view = 1;
  repeated ScalarField key_fields = 2;
}
message ViewRecord {
  ViewType view = 1;
  repeated ScalarField fields = 2;
}
message GetResourceRequest { ViewKey key = 1; }
message ResourceResponse { ViewRecord resource = 1; reserved 2; }
message FieldPredicate { string field_name = 1; windhub.common.ScalarValue equal_to = 2; }
message ListResourcesRequest {
  ViewType view = 1;
  repeated FieldPredicate filters = 2;
  uint32 page_size = 3;
  string page_token = 4;
}
message ListResourcesResponse {
  repeated ViewRecord resources = 1;
  string next_page_token = 2;
  reserved 3;
}
enum MutationAction {
  MUTATION_ACTION_UNSPECIFIED = 0;
  MUTATION_CREATE = 1;
  MUTATION_UPDATE = 2;
  MUTATION_DELETE = 3;
  MUTATION_SET_ENABLED = 4;
}
message ResourceMutation {
  MutationAction action = 1;
  ResourceKey key = 2;
  ResourceRecord record = 3;
}
message UpdateResourcesRequest {
  string request_id = 1;
  reserved 2;
  repeated ResourceMutation mutations = 3;
}
message MutationResult { ResourceKey key = 1; string result = 2; }
message UpdateResourcesResponse {
  reserved 1;
  repeated MutationResult results = 2;
  string config_hash = 3;
}

message RuntimeFarm { string farm_id = 1; bool enabled = 2; }
message RuntimeServiceBase {
  string service_id = 1;
  string hostname = 2;
  string bind_host = 3;
  uint32 port = 4;
  bool enabled = 5;
  string farm_id = 6;
}
message RuntimeDevice {
  string device_id = 1;
  string farm_id = 2;
  string group = 3;
  string model_id = 4;
  string protocol = 5;
  string ip = 6;
  uint32 port = 7;
  bool enabled = 8;
  string device_type = 9;
  string point_table_name = 10;
  repeated ScalarField protocol_parameters = 11;
}
message RuntimePoint {
  string point_name = 1;
  string point_set_id = 2;
  string business_point_name = 3;
  string protocol = 4;
  string raw_dtype = 5;
  string dtype = 6;
  string raw_unit = 7;
  string business_unit = 8;
  double scale = 9;
  double offset = 10;
  repeated string point_groups = 11;
  repeated ScalarField protocol_address_fields = 12;
  string raw_quantity = 13;
  string business_quantity = 14;
  string raw_unit_symbol = 15;
  string business_unit_symbol = 16;
  double raw_scale_to_base = 17;
  double raw_offset_to_base = 18;
  double business_scale_to_base = 19;
  double business_offset_to_base = 20;
}
message RuntimePointTable {
  string table_name = 1;
  string protocol = 2;
  repeated RuntimePoint points = 3;
}
message RuntimeBroker {
  string id = 1;
  string hostname = 2;
  uint32 port = 3;
  bool enabled = 4;
}
message RuntimeSinkTarget {
  string id = 1;
  string target_type = 2;
  string hostname = 3;
  string ip = 4;
  uint32 port = 5;
  bool enabled = 6;
  repeated ScalarField target_parameters = 7;
}
message RuntimeCollectorTask {
  string id = 1;
  string collector_id = 2;
  string device_group = 3;
  string point_group = 4;
  uint32 interval_ms = 5;
  bool enabled = 6;
  bool effective_enabled = 7;
  string model_id = 8;
  bool requires_ack = 9;
}
message RuntimeDeliveryTask {
  string id = 1;
  string sink_service_id = 2;
  string collector_id = 3;
  string sink_id = 4;
  string device_group = 5;
  string point_group = 6;
  string data_level = 7;
  string delivery_mode = 8;
  bool enabled = 9;
  bool effective_enabled = 10;
  repeated ScalarField delivery_parameters = 11;
  string collector_task_id = 12;
  string model_id = 13;
  string source_point_group = 14;
  bool source_requires_ack = 15;
  repeated string device_order = 16;
}
message RuntimeGatewayTask {
  string id = 1;
  string gateway_id = 2;
  string device_id = 3;
  string listen_host = 4;
  uint32 listen_port = 5;
  bool enabled = 6;
  bool effective_enabled = 7;
  repeated ScalarField control_parameters = 8;
  string gateway_hostname = 9;
  uint32 gateway_port = 10;
}
message RuntimeCommanderTask {
  string id = 1;
  string commander_id = 2;
  string device_id = 3;
  reserved 4;
  reserved "gateway_task_id";
  map<string, string> control_points = 7;
  bool enabled = 5;
  bool effective_enabled = 6;
}
message RuntimeGeneratorTask {
  string id = 1;
  string generator_id = 2;
  string scenario_json = 3;
  string model_parameters_json = 4;
  bool enabled = 5;
  bool effective_enabled = 6;
}
message CollectorRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  RuntimeBroker broker = 4;
  repeated RuntimeCollectorTask tasks = 5;
  repeated RuntimeDevice devices = 6;
  repeated RuntimePointTable point_tables = 7;
}
message SinkRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  RuntimeBroker broker = 4;
  repeated RuntimeDeliveryTask deliveries = 5;
  repeated RuntimeSinkTarget targets = 6;
  repeated RuntimePointTable point_tables = 7;
  repeated RuntimeDevice devices = 8;
}
// 按分发任务永久保存的解释字典，设备顺序即零基索引。
message FrozenDelivery {
  string delivery_id = 1;
  string farm_id = 2;
  string collector_id = 3;
  string collector_task_id = 4;
  string point_group = 5;
  string data_level = 6;
  uint32 interval_ms = 7;
  uint32 sampling_multiplier = 8;
  repeated RuntimeDevice devices = 9;
  RuntimePointTable point_table = 10;
  string source_point_group = 11;
  string sink_id = 12;
}
message StorageRuntimeConfig {
  RuntimeServiceBase service = 1;
  repeated RuntimeFarm farms = 2;
  ResourceRecord service_parameters = 3;
  RuntimeSinkTarget kafka = 4;
  repeated RuntimeDevice devices = 5;
  repeated RuntimePointTable point_tables = 6;
  reserved 7;
  repeated FrozenDelivery history = 8;
}
message CommanderRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeCommanderTask tasks = 4;
  reserved 5;
  reserved "gateway_tasks";
  repeated RuntimeDevice devices = 6;
  repeated RuntimePointTable point_tables = 7;
}
message GatewayRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeGatewayTask tasks = 4;
  repeated RuntimeDevice devices = 5;
  repeated RuntimePointTable point_tables = 6;
}
message DataGeneratorRuntimeConfig {
  RuntimeServiceBase service = 1;
  RuntimeFarm farm = 2;
  ResourceRecord service_parameters = 3;
  repeated RuntimeGeneratorTask tasks = 4;
  repeated RuntimeDevice devices = 5;
  repeated RuntimePointTable point_tables = 6;
  repeated RuntimeGatewayTask gateway_tasks = 7;
}

message DatabaseInfo {
  string schema_version = 1;
  reserved 2;
  uint64 database_size_bytes = 3;
  bool ready = 4;
  string config_hash = 5;
}
message DatabaseCheckResult {
  bool integrity_ok = 1;
  bool foreign_keys_ok = 2;
  bool schema_complete = 3;
  string schema_version = 4;
  repeated string errors = 5;
}
message DatabaseFileHeader {
  uint64 total_size_bytes = 1;
  string sha256_hex = 2;
  string schema_version = 3;
}
message ConditionalRestoreHeader {
  DatabaseFileHeader file = 1;
  string expected_config_hash = 2;
}
message DatabaseChunk {
  oneof content {
    DatabaseFileHeader header = 1;
    bytes data = 2;
    ConditionalRestoreHeader conditional_header = 3;
  }
}
message DatabaseRestoreResult {
  bool restored = 1;
  string schema_version = 2;
  string message = 3;
}

message ConfigurationBootstrapConfig {
  string service_id = 1;
  string hostname = 2;
  string bind_host = 3;
  uint32 port = 4;
  uint32 max_request_bytes = 5;
  uint32 max_concurrent_queries = 6;
  uint32 page_size = 7;
  uint32 max_workers = 8;
}
message GetViewSchemaRequest {
  optional ViewType view = 1;
}
message ViewColumnSchema {
  string name = 1;
  string sqlite_type = 2;
  bool nullable = 3;
  string description = 4;
  bool filterable = 5;
  bool sortable = 6;
}
message ViewSchema {
  ViewType view = 1;
  string name = 2;
  repeated ViewColumnSchema columns = 3;
  repeated string logical_key_fields = 4;
  string description = 5;
}
message GetViewSchemaResponse {
  repeated ViewSchema views = 1;
}

message RecordTaskRequest {
  string farm_id = 1;
  string role = 2;
  optional bool enabled = 3;
  optional bool store = 4;
  optional uint32 keep_days = 5;
  optional uint32 queue_limit = 6;
  optional uint32 capacity_bytes = 7;
  optional uint32 ttl_seconds = 8;
  map<string,uint32> axes = 9;
  string expected_revision = 10;
}
message RecordTask {
  RecordTaskRequest settings = 1;
  int32 schema_id = 2;
  int64 config_id = 3;
  repeated string devices = 4;
  repeated string fields = 5;
  repeated string points = 6;
  repeated string status_json = 7;
}
message RecordTaskList { repeated RecordTask tasks = 1; string revision = 2; }
service ConfigurationService {
  rpc RecordTasks(RecordTaskRequest) returns (RecordTaskList);
  rpc GetViewSchema(GetViewSchemaRequest) returns (GetViewSchemaResponse);
  rpc GetServiceRuntimeConfig(GetServiceRuntimeConfigRequest) returns (ServiceRuntimeConfigResponse);
  rpc GetResource(GetResourceRequest) returns (ResourceResponse);
  rpc ListResources(ListResourcesRequest) returns (ListResourcesResponse);
  rpc GetSourceResource(GetSourceResourceRequest) returns (SourceResourceResponse);
  rpc ListSourceResources(ListSourceResourcesRequest) returns (ListSourceResourcesResponse);
  rpc UpdateResources(UpdateResourcesRequest) returns (UpdateResourcesResponse);
  rpc GetDatabaseInfo(windhub.common.Empty) returns (DatabaseInfo);
  rpc CheckDatabase(windhub.common.Empty) returns (DatabaseCheckResult);
  rpc ExportDatabase(windhub.common.Empty) returns (stream DatabaseChunk);
  rpc RestoreDatabase(stream DatabaseChunk) returns (DatabaseRestoreResult);
}
```

`GetViewSchema` 为正式只读专用 RPC。请求的 `view` 为可选 ViewType：不提供时列出全部允许查询的正式 View 概要；提供时返回指定 View 的字段 Schema、可过滤/排序字段、逻辑唯一键以及业务说明。字段包括列名、SQLite 声明类型、是否允许 NULL、业务含义；只有数据库可验证的约束才能标记为唯一。返回不得暴露源表 DDL、任意 SQL、管理员令牌和敏感路径。

`GetResource` 和 `ListResources` 提供受控 View 读取。认证、字段白名单和分页边界适用于所有读取。查询 Schema 不得修改数据或 `config_hash`。字段编号禁止重用。

`GetServiceRuntimeConfig(service_type,service_id)` 在同一只读 SQLite 事务中完成全部正式业务 View 的全局哈希计算和目标 Service/Farm/Task/Instance/PointTable 的类型化装配。响应的 `config_hash` 对所有 Service 相同，不由各自运行配置单独计算；在同一数据库快照下禁止出现不同 Hash。读取不同快照时允许不同 Hash。保留对已发布 DTO 的字段适用性校验；原全局 `revision` 不再作为配置一致性标识。EnergyManager 必须一次组装 Service/Farm/控制模式/分配策略/设备绑定/测点映射；任何引用或单位不合法时完整拒绝，不返回半份配置。

### 7.2.1 全局配置 Hash 的规范化规则

<p class="table-caption">表 7-2 全局业务 View Hash 规范化与计算规则</p>

| 步骤 | 约束 |
|---|---|
| 输入范围 | 枚举所有正式业务只读 View，排除 `sqlite_master`、运行统计、Schema 版本表及非业务临时 View；每个 View 都参与计算 |
| 事务 | 单个一致性只读事务内枚举 View 和读取其全部结果；不得拼接不同快照 |
| 排序 | View 按名称字典序，列按 View 的确定字段顺序，行按全部规范化字段构成的确定顺序排序；不依赖 SQLite 自然行序 |
| 序列化 | 显式编码 View 名、列名/类型、值类型、NULL、文本 UTF-8、数字和 BLOB，使用长度前缀避免歧义；浮点处理 NaN/Inf 和负零必须固定；遵循 SQLite 实际值类型 |
| Hash | SHA-256，全小写十六进制；相同 View 结构与数据跨进程、跨机器输出完全一致 |
| 计算时机 | 服务启动就绪、CRUD 写事务提交后、Restore 原子替换并重新打开后和 GetServiceRuntimeConfig 读取时，取得与当前完整事务快照对应的 Hash |
| 返回 | `GetDatabaseInfo` 可返回当前全局 `config_hash`；`GetServiceRuntimeConfig` 返回配置 DTO 与同一快照的全局 `config_hash`；绝不返回模块专属 Hash |
| 故障 | 任何 View 查询、序列化或 Hash 失败必须返回明确错误，不将缺行、缺 View 或空值静默视为成功 |

**业务后果：** 任意正式业务 View 改变均可能使全系统 Hash 改变，即使某 Service 的自身配置未变；全局摘要表示整个业务快照。配置 Restore 不自动触发业务 Reload，业务模块只有成功应用新配置后才记录当前全局 Hash。

**字节序与分帧。** 长度与计数均为八字节无符号大端整数。帧由字节长度和原始字节串组成。摘要输入从 ASCII 字符串 `windhub.configuration.views` 的帧开始。

按 ViewType 正值派生表名排序，逐个写入名称帧、可见列数、各列名称帧及大写声明类型帧、记录数、各记录帧。可见列取 PRAGMA `table_xinfo` 中 hidden 为零的列，按 cid 排序，空声明类型用空串。

记录按编码后的字节串升序排列，保留重复。每条记录为按列顺序拼接的值帧。NULL 内容为单字节 n，整数为 i 加十进制 ASCII 字符串帧，实数为 f 加八字节大端 IEEE 754 双精度，负零归正零，非有限拒绝，文本为 s 加 UTF-8 帧，BLOB 为 b 加原字节帧。

类型标志为 ASCII。禁止使用 JSON 字符串、展示单位或枚举序号替代 SQLite 实际值。

**发布核对。** Web Project 与 Configuration 共用以上编码及 ViewType 描述符。文件摘要和业务摘要分别计算。

工作副本先完成目标版本迁移，业务视图缺失、内容不可编码或事务中断均禁止给出预期摘要。固定输入在原库、逆序插入副本与备份恢复库的业务摘要必须相同。

仅改变部署管理权限不能改变业务摘要；变更实际端点或生效策略时须核对摘要差异。

### 7.2.2 View Schema 发现接口

<p class="table-caption">表 7-3 View Schema 发现接口约束与验收</p>

| RPC | 请求 | 响应 | 错误语义 | 访问控制 |
|---|---|---|---|---|
| GetViewSchema | GetViewSchemaRequest | GetViewSchemaResponse | `NOT_FOUND`、`PERMISSION_DENIED`、`FAILED_PRECONDITION`、UNAVAILABLE | 与受控 View 数据查询相同的管理员 Bearer 权限 |
| GetResource | GetResourceRequest | ResourceResponse | 无记录 `NOT_FOUND`；键或字段非法 `INVALID_ARGUMENT` | 管理员 Bearer 权限 |
| ListResources | ListResourcesRequest | ListResourcesResponse | 非法过滤/分页 `INVALID_ARGUMENT`；不可用 UNAVAILABLE | 管理员 Bearer 权限 |

**Schema 查询边界：**只返回 `ViewType` 白名单对应业务 View 的公共元数据。列声明类型须按实际 View 定义和显式类型契约校验；

不可将运行时某行值的存储类别误写成列声明类型。对于 SQLite View 无物理 PK 的事实，逻辑唯一键只在有明确可验证约束时填充。

空 View 的 Schema 必须仍可查询，且查询不导致 Hash 改变。

### 7.2.3 源表维护

Configuration 的 `UpdateResources` 仍可供正式受控资源管理客户端使用，但 **CLI 不提供逐条 CRUD 命令**。

删除全局配置修订号及其 `expected_revision` CAS：单个 SQLite 写事务负责数据原子性、写锁串行化、字段白名单、外键与跨 Farm 关系约束。

请求中的旧 `expected_revision` 字段必须从目标 `configuration.proto` 契约移除并保留字段号为 reserved；

响应不再返回配置 `revision`，如需反馈最新配置可返回全局 `config_hash`。不得误删 Commander/Data Generator 的业务级并发字段。

正式 Contract 中必须将禁用字段号声明为 reserved；跨模块调用方按专用 Proto 契约调用。

### 7.2.4 数据库检查、备份及恢复

`GetDatabaseInfo` 返回数据库当前应用标识 `wind-hub` 与检查状态；`CheckDatabase` 检查结构、完整性与外键；`ExportDatabase` 通过 SQLite Backup API 获取一致性单文件导出；`RestoreDatabase` 接收经大小/哈希验证的 SQLite 文件，在隔离位置验证版本、完整性、外键、必需实体，再安全停止当前 DB 访问、替换并重开连接。失败必须保留或恢复原库。恢复**不**调用或隐式调度任何业务 Service Reload，不提供数据库级 Reload 或历史数据库版本列表；自身 Bootstrap 仅由独立 Common.ReloadConfig 处理。

正式 Proto 的字段、错误码、Streaming 文件分片、并发和大小上限以 Common 公共契约 与模块第 7 章接口设计为准；正式实现必须满足此设计，实际能力以独立验收核验。

### 7.2.5 核心字段的完整业务语义

以下字段代表当前 Configuration 业务接口的正式目标语义，消息的编号和 Wire 类型须与本章第 7.2.6 节 线协议基线核对；公共消息编号只引用 Common 公共契约，不重复定义。

<p class="table-caption">表 7-4 专用关键消息及其字段语义</p>

| 消息 | 字段 | 类型 | 单位 | 合法域与业务含义 | 错误、副作用 |
|---|---|---|---|---|---|
| `GetViewSchemaRequest` | `view` | optional ViewType | — | 未指定时列出正式可查询 View；指定后获取详细 Schema | 未知 View 返回 `NOT_FOUND`；未授权返回 `PERMISSION_DENIED` |
| `ViewColumnSchema` | `name / sqlite_type / nullable / description / filterable / sortable` | typed fields | — | View 列的可查询元数据；不可随意推断实际唯一性 | 缺元数据返回明确错误 |
| `ViewSchema` | `view / columns / logical_key_fields` | typed fields | — | View 类型及逻辑唯一键（可为空但需如实说明） | 不开放源表 DDL |
| `GetServiceRuntimeConfigRequest` | `service_type` | `ServiceType` | — | 受支持模块类型，禁用 UNSPECIFIED；EnergyManager 类型必须遵守冻结的专用 DTO 契约 | 非法类型拒绝，无 DB 写入 |
| 同上 | `service_id` | string | — | 对应当前 Farm 下实际 Service 主键，非空 | 不存在时 `NOT_FOUND` |
| `ServiceRuntimeConfigResponse` | `config_hash` | string | — | 同一 SQLite 快照下全部正式业务 View 的全局摘要 | 不可使用模块专属摘要 |
| 同上 | `config` | oneof（类型化 DTO） | — | 必须与 `service_type` 唯一匹配，不允许返回部分关联闭包 | 关联不闭合整包拒绝 |
| `UpdateResourcesRequest` | `request_id` | string | — | 追踪单次受控事务 | 不充当配置版本号 |
| `DatabaseFileHeader` | `total_size_bytes` | uint64 | B | 实际文件字节数；由真实备份生成 | 不一致拒绝导入 |
| 同上 | `sha256_hex` | string | — | 全文件 SHA-256 十六进制摘要 | 失败不替换原库 |
| `DatabaseChunk` | `header/conditional_header/data` | oneof | B | 元数据与数据片段分离，按规定顺序流式传输 | 超限或中断不产生半恢复 |

专用消息的完整 Wire 字段在第 7.2.6 节定义；对正式业务逻辑具有独立约束的字段必须在后续接口变更时逐项核对第 1 章与第 8.1 节来源，不得用“现行字段清单”替代业务语义。

### 7.2.6 专用 Proto 消息定义

**服务定义**　`windhub.configuration.ConfigurationService` 以 `rpc GetViewSchema(GetViewSchemaRequest) returns (GetViewSchemaResponse);` 提供视图结构。

单条与列表数据分别由 `GetResource`、`ListResources` 查询，禁止另设 View 数据查询接口或将该专用 RPC 加入 CommonService。

以下以“字段号:类型 字段名”记录目标 `configuration.proto` 结构；`repeated`、`optional`、`oneof` 按正式消息契约处理。

字段号、类型及 `reserved` 是规范性线协议定义；不得复用保留编号。 删除的字段号必须使用 `reserved`，不得复用。本表为目标接口设计，而非现有线协议实物。

<p class="table-caption">表 7-5 目标专用 Proto 字段定义（消息名、现行字段号、类型及标识）</p>

| 消息名 | 现行字段号、类型及标识 |
|---|---|
| `GetViewSchemaRequest`（新增） | `1: optional ViewType view`；是否设置按 presence 判定，未设置列出全部概要 |
| `ViewColumnSchema`（新增） | `1: string name`；`2: string sqlite_type`；`3: bool nullable`；`4: string description`；`5: bool filterable`；`6: bool sortable` |
| `ViewSchema`（新增） | `1: ViewType view`；`2: string name`；`3: repeated ViewColumnSchema columns`；`4: repeated string logical_key_fields`；`5: string description` |
| `GetViewSchemaResponse`（新增） | `1: repeated ViewSchema views`；请求指定 View 时应返回且仅返回一个详情；不指定时返回全部公开 View 的概要 |
| `GetServiceRuntimeConfigRequest` | `1: ServiceType service_type`；`2: string service_id` |
| `ServiceRuntimeConfigResponse` | `reserved 1`；`2: string config_hash`；`3: ServiceType service_type`；`4: string service_id`；`10: CollectorRuntimeConfig collector (oneof config)`；`11: SinkRuntimeConfig sink (oneof config)`；`12: StorageRuntimeConfig storage (oneof config)`；`13: CommanderRuntimeConfig commander (oneof config)`；`14: GatewayRuntimeConfig gateway (oneof config)`；`15: DataGeneratorRuntimeConfig data_generator (oneof config)`；`16: windhub.energy_manager.EnergyManagerRuntimeConfig energy_manager (oneof config)`；`17: windhub.energy_evaluator.EnergyEvaluatorServiceConfig energy_evaluator (oneof config)` |
| `ScalarField` | `1: string column`；`2: windhub.common.ScalarValue value` |
| `ResourceKey` | `1: ResourceType type`；`2: repeated ScalarField key_fields` |
| `ResourceRecord` | `1: ResourceType type`；`2: repeated ScalarField fields` |
| `GetSourceResourceRequest` | `1: ResourceKey key` |
| `SourceResourceResponse` | `1: ResourceRecord resource`；`reserved 2`（旧配置 revision） |
| `ListSourceResourcesRequest` | `1: ResourceType type`；`2: repeated FieldPredicate filters`；`3: uint32 page_size`；`4: string page_token` |
| `ListSourceResourcesResponse` | `1: repeated ResourceRecord resources`；`2: string next_page_token`；`reserved 3` |
| `ViewKey` | `1: ViewType view`；`2: repeated ScalarField key_fields` |
| `ViewRecord` | `1: ViewType view`；`2: repeated ScalarField fields` |
| `GetResourceRequest` | `1: ViewKey key` |
| `ResourceResponse` | `1: ViewRecord resource`；`reserved 2`（旧配置 revision） |
| `FieldPredicate` | `1: string field_name`；`2: windhub.common.ScalarValue equal_to` |
| `ListResourcesRequest` | `1: ViewType view`；`2: repeated FieldPredicate filters`；`3: uint32 page_size`；`4: string page_token` |
| `ListResourcesResponse` | `1: repeated ViewRecord resources`；`2: string next_page_token`；`reserved 3` |
| `ResourceMutation` | `1: MutationAction action`；`2: ResourceKey key`；`3: ResourceRecord record` |
| `UpdateResourcesRequest` | `1: string request_id`；`reserved 2`；`3: repeated ResourceMutation mutations` |
| `MutationResult` | `1: ResourceKey key`；`2: string result` |
| `UpdateResourcesResponse` | `reserved 1`；`2: repeated MutationResult results`；`3: string config_hash` |
| `RuntimeFarm` | `1: string farm_id`；`2: bool enabled` |
| `RuntimeServiceBase` | `1: string service_id`；`2: string hostname`；`3: string bind_host`；`4: uint32 port`；`5: bool enabled`；`6: string farm_id` |
| `RuntimeDevice` | `1: string device_id`；`2: string farm_id`；`3: string group`；`4: string model_id`；`5: string protocol`；`6: string ip`；`7: uint32 port`；`8: bool enabled`；`9: string device_type`；`10: string point_table_name`；`11: repeated ScalarField protocol_parameters` |
| `RuntimePoint` | `1: string point_name`；`2: string point_set_id`；`3: string business_point_name`；`4: string protocol`；`5: string raw_dtype`；`6: string dtype`；`7: string raw_unit`；`8: string business_unit`；`9: double scale`；`10: double offset`；`11: repeated string point_groups`；`12: repeated ScalarField protocol_address_fields`；`13: string raw_quantity`；`14: string business_quantity`；`15: string raw_unit_symbol`；`16: string business_unit_symbol`；`17: double raw_scale_to_base`；`18: double raw_offset_to_base`；`19: double business_scale_to_base`；`20: double business_offset_to_base` |
| `RuntimePointTable` | `1: string table_name`；`2: string protocol`；`3: repeated RuntimePoint points` |
| `RuntimeBroker` | `1: string id`；`2: string hostname`；`3: uint32 port`；`4: bool enabled` |
| `RuntimeSinkTarget` | `1: string id`；`2: string target_type`；`3: string hostname`；`4: string ip`；`5: uint32 port`；`6: bool enabled`；`7: repeated ScalarField target_parameters` |
| `RuntimeCollectorTask` | `1: string id`；`2: string collector_id`；`3: string device_group`；`4: string point_group`；`5: uint32 interval_ms`；`6: bool enabled`；`7: bool effective_enabled`；`8: string model_id`；`9: bool requires_ack` |
| `RuntimeDeliveryTask` | `1: string id`；`2: string sink_service_id`；`3: string collector_id`；`4: string sink_id`；`5: string device_group`；`6: string point_group`；`7: string data_level`；`8: string delivery_mode`；`9: bool enabled`；`10: bool effective_enabled`；`11: repeated ScalarField delivery_parameters`；`12: string collector_task_id`；`13: string model_id`；`14: string source_point_group`；`15: bool source_requires_ack`；`16: repeated string device_order` |
| `RuntimeGatewayTask` | `1: string id`；`2: string gateway_id`；`3: string device_id`；`4: string listen_host`；`5: uint32 listen_port`；`6: bool enabled`；`7: bool effective_enabled`；`8: repeated ScalarField control_parameters`；`9: string gateway_hostname`；`10: uint32 gateway_port` |
| `RuntimeCommanderTask` | `1: string id`；`2: string commander_id`；`3: string device_id`；`7: map<string,string> control_points`；`5: bool enabled`；`6: bool effective_enabled` |
| `RuntimeGeneratorTask` | `1: string id`；`2: string generator_id`；`3: string scenario_json`；`4: string model_parameters_json`；`5: bool enabled`；`6: bool effective_enabled` |
| `CollectorRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: RuntimeBroker broker`；`5: repeated RuntimeCollectorTask tasks`；`6: repeated RuntimeDevice devices`；`7: repeated RuntimePointTable point_tables` |
| `SinkRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: RuntimeBroker broker`；`5: repeated RuntimeDeliveryTask deliveries`；`6: repeated RuntimeSinkTarget targets`；`7: repeated RuntimePointTable point_tables`；`8: repeated RuntimeDevice devices` |
| `StorageRuntimeConfig` | `1: RuntimeServiceBase service`；`2: repeated RuntimeFarm farms`；`3: ResourceRecord service_parameters`；`4: RuntimeSinkTarget kafka`；`5: repeated RuntimeDevice devices`；`6: repeated RuntimePointTable point_tables`；`8: repeated FrozenDelivery history` |
| `CommanderRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: repeated RuntimeCommanderTask tasks`；`6: repeated RuntimeDevice devices`；`7: repeated RuntimePointTable point_tables` |
| `GatewayRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: repeated RuntimeGatewayTask tasks`；`5: repeated RuntimeDevice devices`；`6: repeated RuntimePointTable point_tables` |
| `DataGeneratorRuntimeConfig` | `1: RuntimeServiceBase service`；`2: RuntimeFarm farm`；`3: ResourceRecord service_parameters`；`4: repeated RuntimeGeneratorTask tasks`；`5: repeated RuntimeDevice devices`；`6: repeated RuntimePointTable point_tables`；`7: repeated RuntimeGatewayTask gateway_tasks` |
| `ConfigurationBootstrapConfig`（Common.GetConfig 的类型化业务载荷） | `1: string service_id`；`2: string hostname`；`3: string bind_host`；`4: uint32 port`；`5: uint32 max_request_bytes`；`6: uint32 max_concurrent_queries`；`7: uint32 page_size`；`8: uint32 max_workers` |
| `DatabaseInfo` | `1: string schema_version`；`reserved 2`；`3: uint64 database_size_bytes`；`4: bool ready`；`5: string config_hash` |
| `DatabaseCheckResult` | `1: bool integrity_ok`；`2: bool foreign_keys_ok`；`3: bool schema_complete`；`4: string schema_version`；`5: repeated string errors` |
| `DatabaseFileHeader` | `1: uint64 total_size_bytes`；`2: string sha256_hex`；`3: string schema_version` |
| `DatabaseChunk` | `1: DatabaseFileHeader header (oneof content)`；`2: bytes data (oneof content)`；`3: ConditionalRestoreHeader conditional_header (oneof content)` |
| `ConditionalRestoreHeader` | `1: DatabaseFileHeader file`；`2: string expected_config_hash` |
| `DatabaseRestoreResult` | `1: bool restored`；`2: string schema_version`；`3: string message` |

<p class="table-caption">表 7-6 专用枚举定义（枚举名、现行数值映射）</p>

| 枚举名 | 现行数值映射 |
|---|---|
| `ServiceType` | `SERVICE_TYPE_UNSPECIFIED=0`；`SERVICE_COLLECTOR=1`；`SERVICE_SINK=2`；`SERVICE_STORAGE=3`；`SERVICE_COMMANDER=4`；`SERVICE_GATEWAY=5`；`SERVICE_DATA_GENERATOR=6`；`SERVICE_ENERGY_MANAGER=7`；`SERVICE_ENERGY_EVALUATOR=8` |
| `ResourceType` | `RESOURCE_TYPE_UNSPECIFIED=0`；`RESOURCE_INST_BROKER=1`；`RESOURCE_INST_DEV_EXT_ADS=2`；`RESOURCE_INST_DEV_EXT_IEC104=3`；`RESOURCE_INST_DEV_EXT_MODBUS=4`；`RESOURCE_INST_DEVICE=5`；`RESOURCE_INST_SINK=6`；`RESOURCE_INST_SINK_EXT_GATEWAY=7`；`RESOURCE_INST_SINK_EXT_KAFKA=8`；`RESOURCE_INST_SINK_EXT_MODBUS=9`；`RESOURCE_INST_SINK_EXT_REDIS=10`；`11=reserved（旧 RESOURCE_META_CONFIG_REVISION，不再实现）`；`RESOURCE_META_DATATYPE=12`；`RESOURCE_META_DB_VERSION=13`；`RESOURCE_META_IEC104_COT=14`；`RESOURCE_META_IEC104_TYPE=15`；`RESOURCE_META_PROTOCOL=16`；`RESOURCE_META_PROTOCOL_DATATYPE=17`；`RESOURCE_META_QUANTITY=18`；`RESOURCE_META_UNIT=19`；`RESOURCE_DEV_FARM=20`；`RESOURCE_DEV_GROUP=21`；`RESOURCE_DEV_MODEL=22`；`RESOURCE_PT_BUSINESS_POINT=23`；`RESOURCE_PT_GROUP=24`；`RESOURCE_PT_MEMBER=25`；`RESOURCE_PT_POINT=26`；`RESOURCE_PT_POINT_EXT_ADS=27`；`RESOURCE_PT_POINT_EXT_IEC104=28`；`RESOURCE_PT_POINT_EXT_MODBUS=29`；`RESOURCE_PT_POINT_GROUP=30`；`RESOURCE_PT_SET=31`；`RESOURCE_PT_TABLE=32`；`RESOURCE_SERV_COLLECTOR=33`；`RESOURCE_SERV_COMMANDER=34`；`RESOURCE_SERV_CONFIGURATION=35`；`RESOURCE_SERV_DATA_GENERATOR=36`；`RESOURCE_SERV_GATEWAY=37`；`RESOURCE_SERV_SINK=38`；`RESOURCE_SERV_STORAGE=39`；`RESOURCE_SERV_STORAGE_FARM=40`；`RESOURCE_TASK_COLLECTOR=41`；`RESOURCE_TASK_COMMANDER=42`；`RESOURCE_TASK_DATA_GENERATOR=43`；`RESOURCE_TASK_DELIVERY=44`；`RESOURCE_TASK_GATEWAY=45`；`RESOURCE_SERV_ENERGY_MANAGER=46`；`RESOURCE_SERV_ENERGY_MANAGER_MODE=47`；`RESOURCE_SERV_ENERGY_MANAGER_POLICY=48`；`RESOURCE_SERV_ENERGY_MANAGER_DEVICE=49`；`RESOURCE_SERV_ENERGY_MANAGER_POINT=50`；`RESOURCE_SERV_ENERGY_EVALUATOR=51`；`RESOURCE_SERV_EVALUATION_BASIS=52`；`RESOURCE_SERV_EVALUATION_RULE=53`；`RESOURCE_TASK_EVALUATION=54`；`RESOURCE_SERV_ENERGY_TRIAL=55`；`RESOURCE_SERV_DOMAIN_POLICY=56` |
| `ViewType` | `VIEW_TYPE_UNSPECIFIED=0`；`VIEW_DEV_FARM=1`；`VIEW_INST_DEVICE=2`；`VIEW_INST_SINK=3`；`VIEW_PT_TABLE=4`；`VIEW_SERV_COLLECTOR=5`；`VIEW_SERV_COMMANDER=6`；`VIEW_SERV_CONFIGURATION=7`；`VIEW_SERV_DATA_GENERATOR=8`；`VIEW_SERV_GATEWAY=9`；`VIEW_SERV_SINK=10`；`VIEW_SERV_STORAGE_FARM=11`；`VIEW_SERV_STORAGE=12`；`VIEW_TASK_COLLECTOR=13`；`VIEW_TASK_COMMANDER=14`；`VIEW_TASK_DATA_GENERATOR=15`；`VIEW_TASK_DELIVERY=16`；`VIEW_TASK_GATEWAY=17`；`VIEW_SERV_ENERGY_MANAGER=18`；`VIEW_SERV_ENERGY_MANAGER_MODE=19`；`VIEW_SERV_ENERGY_MANAGER_POLICY=20`；`VIEW_SERV_ENERGY_MANAGER_DEVICE=21`；`VIEW_SERV_ENERGY_MANAGER_POINT=22`；`VIEW_SERV_ENERGY_EVALUATOR=23`；`VIEW_SERV_EVALUATION_BASIS=24`；`VIEW_SERV_EVALUATION_RULE=25`；`VIEW_TASK_EVALUATION=26`；`VIEW_SERV_ENERGY_TRIAL=27`；`VIEW_SERV_DOMAIN_POLICY=28` |
| `MutationAction` | `MUTATION_ACTION_UNSPECIFIED=0`；`MUTATION_CREATE=1`；`MUTATION_UPDATE=2`；`MUTATION_DELETE=3`；`MUTATION_SET_ENABLED=4` |

**能量管理类型化契约。** `SERVICE_ENERGY_MANAGER`=7，配置分支 16。运行参数使用资源 46 至 50、视图 18 至 22。

试验方案独立使用资源 55、视图 27，经 EnergyManagerRuntimeConfig.trial_plans 字段 9 装配。

`SERVICE_ENERGY_EVALUATOR`=8，配置分支 17，资源 51 至 54、视图 23 至 26。Web Server 属于管理客户端，不占业务服务枚举。

### 7.2.7 专用消息逐字段类型、约束与异常

此表与 §7.2 的目标 Protobuf 代码和 §8.1 的 SQLite DDL / View 规则组成完整设计契约。

Proto3 标量字段在无 `optional` 时不能仅凭默认值判断是否显式传入；`repeated` 允许零元素不代表业务可接受空数据。

消息字段缺失、身份与关联闭包、数值非有限、鉴权与越权按本文规范拒绝；只读查询失败不得修改 SQLite，原子受控写入失败必须回滚，Restore 失败保留原库。

<p class="table-caption">表 7-7 全量专用 Proto 字段约束及错误/副作用（222 项）</p>

| 消息.字段（编号） | 线协议类型 | 单位 | 合法值/判定及语义 | 错误及副作用 |
|---|---|---|---|---|
| `GetServiceRuntimeConfigRequest.service_type` (1) | `ServiceType` | — | 非 UNSPECIFIED；与响应 oneof 唯一消息类型一致 | 未支持类型 `INVALID_ARGUMENT`；禁止降级替代其他类型 |
| `GetServiceRuntimeConfigRequest.service_id` (2) | `string` | — | 非空，必须引用已配置的当前 Service 身份且归属已校验 Farm | 不存在 `NOT_FOUND`；不可跨 Farm 返回其他 Service 数据 |
| `ServiceRuntimeConfigResponse.config_hash` (2) | `string` | — | SHA-256 摘要：64 位小写十六进制；对应同一快照/完整文件内容 | 摘要计算/校验失败不得视为成功或改变已生效配置 |
| `ServiceRuntimeConfigResponse.service_type` (3) | `ServiceType` | — | 非 UNSPECIFIED；与响应 oneof 唯一消息类型一致 | 未支持类型 `INVALID_ARGUMENT`；禁止降级替代其他类型 |
| `ServiceRuntimeConfigResponse.service_id` (4) | `string` | — | 非空，必须引用已配置的当前 Service 身份且归属已校验 Farm | 不存在 `NOT_FOUND`；不可跨 Farm 返回其他 Service 数据 |
| `ServiceRuntimeConfigResponse.collector` (10) | `CollectorRuntimeConfig` | — | oneof config 必须且只能选择与 `service_type` 相符的一支，关联对象完整 | 禁止部分 DTO/错误类型；失败不能被编码为默认成功响应 |
| `ServiceRuntimeConfigResponse.sink` (11) | `SinkRuntimeConfig` | — | oneof config 必须且只能选择与 `service_type` 相符的一支，关联对象完整 | 禁止部分 DTO/错误类型；失败不能被编码为默认成功响应 |
| `ServiceRuntimeConfigResponse.storage` (12) | `StorageRuntimeConfig` | — | oneof config 必须且只能选择与 `service_type` 相符的一支，关联对象完整 | 禁止部分 DTO/错误类型；失败不能被编码为默认成功响应 |
| `ServiceRuntimeConfigResponse.commander` (13) | `CommanderRuntimeConfig` | — | oneof config 必须且只能选择与 `service_type` 相符的一支，关联对象完整 | 禁止部分 DTO/错误类型；失败不能被编码为默认成功响应 |
| `ServiceRuntimeConfigResponse.gateway` (14) | `GatewayRuntimeConfig` | — | oneof config 必须且只能选择与 `service_type` 相符的一支，关联对象完整 | 禁止部分 DTO/错误类型；失败不能被编码为默认成功响应 |
| `ServiceRuntimeConfigResponse.data_generator` (15) | `DataGeneratorRuntimeConfig` | — | oneof config 必须且只能选择与 `service_type` 相符的一支，关联对象完整 | 禁止部分 DTO/错误类型；失败不能被编码为默认成功响应 |
| `ServiceRuntimeConfigResponse.energy_manager` (16) | `windhub.energy_manager.EnergyManagerRuntimeConfig` | — | oneof config 必须且只能选择与 `service_type` 相符的一支，关联对象完整 | 禁止部分 DTO/错误类型；失败不能被编码为默认成功响应 |
| `ServiceRuntimeConfigResponse.energy_evaluator` (17) | `windhub.energy_evaluator.EnergyEvaluatorServiceConfig` | — | 仅 `SERVICE_ENERGY_EVALUATOR`，包含同场规则、任务、映射与来源 | 缺少必需引用拒绝整个候选 |
| `ScalarField.column` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `ScalarField.value` (2) | `windhub.common.ScalarValue` | — | 必须设置 oneof kind 中唯一分支，值类型与正式 View/资源列声明匹配 | 空 oneof/类型不匹配直接拒绝，绝不自动猜测转换 |
| `ResourceKey.type` (1) | `ResourceType` | — | 已公布源表资源类型，不允许 UNSPECIFIED 或越权类型 | 非法类型/权限拒绝，禁止任意表操作 |
| `ResourceKey.key_fields` (2) | `repeated ScalarField` | — | 必须覆盖对应源表或 View 可验证逻辑键，列名不可重复 | 缺键/重复键/非法列拒绝，不允许任意 SQL |
| `ResourceRecord.type` (1) | `ResourceType` | — | 已公布源表资源类型，不允许 UNSPECIFIED 或越权类型 | 非法类型/权限拒绝，禁止任意表操作 |
| `ResourceRecord.fields` (2) | `repeated ScalarField` | — | 键和值符合 ResourceType/ViewType 字段白名单，列不重复，ScalarValue 必须有 oneof | 无权限或字段非法时整个操作拒绝 |
| `GetSourceResourceRequest.key` (1) | `ResourceKey` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `SourceResourceResponse.resource` (1) | `ResourceRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `ListSourceResourcesRequest.type` (1) | `ResourceType` | — | 已公布源表资源类型，不允许 UNSPECIFIED 或越权类型 | 非法类型/权限拒绝，禁止任意表操作 |
| `ListSourceResourcesRequest.filters` (2) | `repeated FieldPredicate` | — | 只允许可过滤白名单列和标量相等条件；与分页 token 绑定 | 非法过滤表达式拒绝，不允许客户端 SQL |
| `ListSourceResourcesRequest.page_size` (3) | `uint32` | 条 | 0 按服务默认分页，非零需在 §9 最大分页上限内 | 越限 INVALID_ARGUMENT/RESOURCE_EXHAUSTED，不全表无界返回 |
| `ListSourceResourcesRequest.page_token` (4) | `string` | — | 不透明游标，绑定过滤、查询身份及分页快照；空串仅表示起始或完成 | 伪造/过期/条件不匹配的游标拒绝 |
| `ListSourceResourcesResponse.resources` (1) | `repeated ResourceRecord` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `ListSourceResourcesResponse.next_page_token` (2) | `string` | — | 不透明游标，绑定过滤、查询身份及分页快照；空串仅表示起始或完成 | 伪造/过期/条件不匹配的游标拒绝 |
| `ViewKey.view` (1) | `ViewType` | — | 已公布 ViewType 白名单；GetViewSchemaRequest 可不设置；显式 0/未知值非法 | 不开放未授权 View，非法类型拒绝 |
| `ViewKey.key_fields` (2) | `repeated ScalarField` | — | 必须覆盖对应源表或 View 可验证逻辑键，列名不可重复 | 缺键/重复键/非法列拒绝，不允许任意 SQL |
| `ViewRecord.view` (1) | `ViewType` | — | 已公布 ViewType 白名单；GetViewSchemaRequest 可不设置；显式 0/未知值非法 | 不开放未授权 View，非法类型拒绝 |
| `ViewRecord.fields` (2) | `repeated ScalarField` | — | 键和值符合 ResourceType/ViewType 字段白名单，列不重复，ScalarValue 必须有 oneof | 无权限或字段非法时整个操作拒绝 |
| `GetResourceRequest.key` (1) | `ViewKey` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `ResourceResponse.resource` (1) | `ViewRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `FieldPredicate.field_name` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `FieldPredicate.equal_to` (2) | `windhub.common.ScalarValue` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `ListResourcesRequest.view` (1) | `ViewType` | — | 已公布 ViewType 白名单；GetViewSchemaRequest 可不设置；显式 0/未知值非法 | 不开放未授权 View，非法类型拒绝 |
| `ListResourcesRequest.filters` (2) | `repeated FieldPredicate` | — | 只允许可过滤白名单列和标量相等条件；与分页 token 绑定 | 非法过滤表达式拒绝，不允许客户端 SQL |
| `ListResourcesRequest.page_size` (3) | `uint32` | 条 | 0 按服务默认分页，非零需在 §9 最大分页上限内 | 越限 INVALID_ARGUMENT/RESOURCE_EXHAUSTED，不全表无界返回 |
| `ListResourcesRequest.page_token` (4) | `string` | — | 不透明游标，绑定过滤、查询身份及分页快照；空串仅表示起始或完成 | 伪造/过期/条件不匹配的游标拒绝 |
| `ListResourcesResponse.resources` (1) | `repeated ViewRecord` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `ListResourcesResponse.next_page_token` (2) | `string` | — | 不透明游标，绑定过滤、查询身份及分页快照；空串仅表示起始或完成 | 伪造/过期/条件不匹配的游标拒绝 |
| `ResourceMutation.action` (1) | `MutationAction` | — | 限定 CREATE/UPDATE/DELETE/SET_ENABLED，禁止 UNSPECIFIED | 不符合资源生命周期时事务整体拒绝 |
| `ResourceMutation.key` (2) | `ResourceKey` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `ResourceMutation.record` (3) | `ResourceRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `UpdateResourcesRequest.request_id` (1) | `string` | — | 非空受控请求标识，关联原子变更及审计；不得用作全局配置版本号 | 非法请求拒绝，同一键的重放不应重复副作用 |
| `UpdateResourcesRequest.mutations` (3) | `repeated ResourceMutation` | — | 同一 SQLite 写事务原子执行；单请求内资源身份与动作顺序明确 | 任一写操作失败则整体回滚，不返回部分成功 |
| `MutationResult.key` (1) | `ResourceKey` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `MutationResult.result` (2) | `string` | — | 明确实际操作结果；不应虚报事务外的执行已完成 | 结果未知时保留 UNKNOWN/错误证据 |
| `UpdateResourcesResponse.results` (2) | `repeated MutationResult` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `UpdateResourcesResponse.config_hash` (3) | `string` | — | SHA-256 摘要：64 位小写十六进制；对应同一快照/完整文件内容 | 摘要计算/校验失败不得视为成功或改变已生效配置 |
| `RuntimeFarm.farm_id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeFarm.enabled` (2) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeServiceBase.service_id` (1) | `string` | — | 非空，必须引用已配置的当前 Service 身份且归属已校验 Farm | 不存在 `NOT_FOUND`；不可跨 Farm 返回其他 Service 数据 |
| `RuntimeServiceBase.hostname` (2) | `string` | — | 有效网络地址/主机名；hostname/ip 至少一项按实体要求提供；`bind_host` 为本服务实际绑定地址 | 地址不合法/不可绑定禁止加载对应服务 |
| `RuntimeServiceBase.bind_host` (3) | `string` | — | 有效网络地址/主机名；hostname/ip 至少一项按实体要求提供；`bind_host` 为本服务实际绑定地址 | 地址不合法/不可绑定禁止加载对应服务 |
| `RuntimeServiceBase.port` (4) | `uint32` | TCP端口 | 有效端口 1～65535；可为 0 的仅限业务明确声明的未绑定可选场景 | 不可作为网络连接/监听端口时拒绝配置 |
| `RuntimeServiceBase.enabled` (5) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeServiceBase.farm_id` (6) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeDevice.device_id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeDevice.farm_id` (2) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeDevice.group` (3) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeDevice.model_id` (4) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeDevice.protocol` (5) | `string` | — | 来自已登记协议集合，须与点表/设备协议一致 | 不支持或设备与点表不匹配则拒绝 |
| `RuntimeDevice.ip` (6) | `string` | — | 有效网络地址/主机名；hostname/ip 至少一项按实体要求提供；`bind_host` 为本服务实际绑定地址 | 地址不合法/不可绑定禁止加载对应服务 |
| `RuntimeDevice.port` (7) | `uint32` | TCP端口 | 有效端口 1～65535；可为 0 的仅限业务明确声明的未绑定可选场景 | 不可作为网络连接/监听端口时拒绝配置 |
| `RuntimeDevice.enabled` (8) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeDevice.device_type` (9) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeDevice.point_table_name` (10) | `string` | — | 存在于同一闭包的点表，协议与设备引用一致 | 缺表/协议不一致拒绝整个配置闭包 |
| `RuntimeDevice.protocol_parameters` (11) | `repeated ScalarField` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `RuntimePoint.point_name` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimePoint.point_set_id` (2) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimePoint.business_point_name` (3) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimePoint.protocol` (4) | `string` | — | 来自已登记协议集合，须与点表/设备协议一致 | 不支持或设备与点表不匹配则拒绝 |
| `RuntimePoint.raw_dtype` (5) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimePoint.dtype` (6) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimePoint.raw_unit` (7) | `string` | 工程单位 | 必须引用已登记的单位与量纲，原始单位和业务单位分别核验 | 无效单位拒绝装配，禁止隐式不匹配转换 |
| `RuntimePoint.business_unit` (8) | `string` | 工程单位 | 必须引用已登记的单位与量纲，原始单位和业务单位分别核验 | 无效单位拒绝装配，禁止隐式不匹配转换 |
| `RuntimePoint.scale` (9) | `double` | 无量纲 | 有限数；单位基础转换比例必须非零，量纲和协议点类型必须一致 | 非法变换拒绝装配，不能默默归零 |
| `RuntimePoint.offset` (10) | `double` | 原/业务单位偏移 | 有限数，必须与指定单位和转换顺序一致 | 变换无效拒绝 DTO 装配 |
| `RuntimePoint.point_groups` (11) | `repeated string` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `RuntimePoint.protocol_address_fields` (12) | `repeated ScalarField` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `RuntimePoint.raw_quantity` (13) | `string` | — | 引用已登记量纲标识；与单位一致 | 量纲错误拒绝装配 |
| `RuntimePoint.business_quantity` (14) | `string` | — | 引用已登记量纲标识；与单位一致 | 量纲错误拒绝装配 |
| `RuntimePoint.raw_unit_symbol` (15) | `string` | 工程单位 | 必须引用已登记的单位与量纲，原始单位和业务单位分别核验 | 无效单位拒绝装配，禁止隐式不匹配转换 |
| `RuntimePoint.business_unit_symbol` (16) | `string` | 工程单位 | 必须引用已登记的单位与量纲，原始单位和业务单位分别核验 | 无效单位拒绝装配，禁止隐式不匹配转换 |
| `RuntimePoint.raw_scale_to_base` (17) | `double` | 无量纲 | 有限数；单位基础转换比例必须非零，量纲和协议点类型必须一致 | 非法变换拒绝装配，不能默默归零 |
| `RuntimePoint.raw_offset_to_base` (18) | `double` | 原/业务单位偏移 | 有限数，必须与指定单位和转换顺序一致 | 变换无效拒绝 DTO 装配 |
| `RuntimePoint.business_scale_to_base` (19) | `double` | 无量纲 | 有限数；单位基础转换比例必须非零，量纲和协议点类型必须一致 | 非法变换拒绝装配，不能默默归零 |
| `RuntimePoint.business_offset_to_base` (20) | `double` | 原/业务单位偏移 | 有限数，必须与指定单位和转换顺序一致 | 变换无效拒绝 DTO 装配 |
| `RuntimePointTable.table_name` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimePointTable.protocol` (2) | `string` | — | 来自已登记协议集合，须与点表/设备协议一致 | 不支持或设备与点表不匹配则拒绝 |
| `RuntimePointTable.points` (3) | `repeated RuntimePoint` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `RuntimeBroker.id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeBroker.hostname` (2) | `string` | — | 有效网络地址/主机名；hostname/ip 至少一项按实体要求提供；`bind_host` 为本服务实际绑定地址 | 地址不合法/不可绑定禁止加载对应服务 |
| `RuntimeBroker.port` (3) | `uint32` | TCP端口 | 有效端口 1～65535；可为 0 的仅限业务明确声明的未绑定可选场景 | 不可作为网络连接/监听端口时拒绝配置 |
| `RuntimeBroker.enabled` (4) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeSinkTarget.id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeSinkTarget.target_type` (2) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeSinkTarget.hostname` (3) | `string` | — | 有效网络地址/主机名；hostname/ip 至少一项按实体要求提供；`bind_host` 为本服务实际绑定地址 | 地址不合法/不可绑定禁止加载对应服务 |
| `RuntimeSinkTarget.ip` (4) | `string` | — | 有效网络地址/主机名；hostname/ip 至少一项按实体要求提供；`bind_host` 为本服务实际绑定地址 | 地址不合法/不可绑定禁止加载对应服务 |
| `RuntimeSinkTarget.port` (5) | `uint32` | TCP端口 | 有效端口 1～65535；可为 0 的仅限业务明确声明的未绑定可选场景 | 不可作为网络连接/监听端口时拒绝配置 |
| `RuntimeSinkTarget.enabled` (6) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeSinkTarget.target_parameters` (7) | `repeated ScalarField` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `RuntimeCollectorTask.id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeCollectorTask.collector_id` (2) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeCollectorTask.device_group` (3) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeCollectorTask.point_group` (4) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeCollectorTask.interval_ms` (5) | `uint32` | ms | 启用任务时必须为正数；停用任务是否允许零值按 §9 的任务约束 | 非法节拍拒绝，不产生无界循环 |
| `RuntimeCollectorTask.enabled` (6) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeCollectorTask.effective_enabled` (7) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeDeliveryTask.id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeDeliveryTask.sink_service_id` (2) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeDeliveryTask.collector_id` (3) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeDeliveryTask.sink_id` (4) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeDeliveryTask.device_group` (5) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeDeliveryTask.point_group` (6) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeDeliveryTask.data_level` (7) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeDeliveryTask.delivery_mode` (8) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeDeliveryTask.enabled` (9) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeDeliveryTask.effective_enabled` (10) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeDeliveryTask.delivery_parameters` (11) | `repeated ScalarField` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `RuntimeGatewayTask.id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeGatewayTask.gateway_id` (2) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeGatewayTask.device_id` (3) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeGatewayTask.listen_host` (4) | `string` | — | 有效网络地址/主机名；hostname/ip 至少一项按实体要求提供；`bind_host` 为本服务实际绑定地址 | 地址不合法/不可绑定禁止加载对应服务 |
| `RuntimeGatewayTask.listen_port` (5) | `uint32` | TCP端口 | 有效端口 1～65535；可为 0 的仅限业务明确声明的未绑定可选场景 | 不可作为网络连接/监听端口时拒绝配置 |
| `RuntimeGatewayTask.enabled` (6) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeGatewayTask.effective_enabled` (7) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeGatewayTask.control_parameters` (8) | `repeated ScalarField` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `RuntimeGatewayTask.gateway_hostname` (9) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeGatewayTask.gateway_port` (10) | `uint32` | TCP端口 | 有效端口 1～65535；可为 0 的仅限业务明确声明的未绑定可选场景 | 不可作为网络连接/监听端口时拒绝配置 |
| `RuntimeCommanderTask.id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeCommanderTask.commander_id` (2) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeCommanderTask.device_id` (3) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeCommanderTask.control_points` (7) | map | — | 逐点核验 continuous 或 discrete | 无效拒绝 |
| `RuntimeCommanderTask.enabled` (5) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeCommanderTask.effective_enabled` (6) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeGeneratorTask.id` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeGeneratorTask.generator_id` (2) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `RuntimeGeneratorTask.scenario_json` (3) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeGeneratorTask.model_parameters_json` (4) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `RuntimeGeneratorTask.enabled` (5) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `RuntimeGeneratorTask.effective_enabled` (6) | `bool` | — | 布尔配置意图；`effective_enabled` 为引用闭包与上级使能约束的派生结果，不代表实际 RUNNING | 不以 false 表示通信错误或控制执行完成 |
| `CollectorRuntimeConfig.service` (1) | `RuntimeServiceBase` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `CollectorRuntimeConfig.farm` (2) | `RuntimeFarm` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `CollectorRuntimeConfig.service_parameters` (3) | `ResourceRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `CollectorRuntimeConfig.broker` (4) | `RuntimeBroker` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `CollectorRuntimeConfig.tasks` (5) | `repeated RuntimeCollectorTask` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `CollectorRuntimeConfig.devices` (6) | `repeated RuntimeDevice` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `CollectorRuntimeConfig.point_tables` (7) | `repeated RuntimePointTable` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `SinkRuntimeConfig.service` (1) | `RuntimeServiceBase` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `SinkRuntimeConfig.farm` (2) | `RuntimeFarm` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `SinkRuntimeConfig.service_parameters` (3) | `ResourceRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `SinkRuntimeConfig.broker` (4) | `RuntimeBroker` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `SinkRuntimeConfig.deliveries` (5) | `repeated RuntimeDeliveryTask` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `SinkRuntimeConfig.targets` (6) | `repeated RuntimeSinkTarget` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `SinkRuntimeConfig.point_tables` (7) | `repeated RuntimePointTable` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `SinkRuntimeConfig.devices` (8) | `repeated RuntimeDevice` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `StorageRuntimeConfig.service` (1) | `RuntimeServiceBase` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `StorageRuntimeConfig.farms` (2) | `repeated RuntimeFarm` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `StorageRuntimeConfig.service_parameters` (3) | `ResourceRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `StorageRuntimeConfig.kafka` (4) | `RuntimeSinkTarget` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `StorageRuntimeConfig.devices` (5) | `repeated RuntimeDevice` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `StorageRuntimeConfig.point_tables` (6) | `repeated RuntimePointTable` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `StorageRuntimeConfig.history` (8) | `repeated FrozenDelivery` | — | 当前授权风场和目标下的全部任务，包括停用和退役任务 | 非法索引、跨场或既有任务重解释均拒绝 |
| `RuntimeDeliveryTask.device_order` (16) | `repeated string` | — | 首次发布按设备 ID 的 UTF-8 字节升序固化，包括停用设备 | 不得重复、遗漏或重新排序 |
| `CommanderRuntimeConfig.service` (1) | `RuntimeServiceBase` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `CommanderRuntimeConfig.farm` (2) | `RuntimeFarm` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `CommanderRuntimeConfig.service_parameters` (3) | `ResourceRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `CommanderRuntimeConfig.tasks` (4) | `repeated RuntimeCommanderTask` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `CommanderRuntimeConfig.devices` (6) | `repeated RuntimeDevice` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `CommanderRuntimeConfig.point_tables` (7) | `repeated RuntimePointTable` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `GatewayRuntimeConfig.service` (1) | `RuntimeServiceBase` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `GatewayRuntimeConfig.farm` (2) | `RuntimeFarm` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `GatewayRuntimeConfig.service_parameters` (3) | `ResourceRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `GatewayRuntimeConfig.tasks` (4) | `repeated RuntimeGatewayTask` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `GatewayRuntimeConfig.devices` (5) | `repeated RuntimeDevice` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `GatewayRuntimeConfig.point_tables` (6) | `repeated RuntimePointTable` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `DataGeneratorRuntimeConfig.service` (1) | `RuntimeServiceBase` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `DataGeneratorRuntimeConfig.farm` (2) | `RuntimeFarm` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `DataGeneratorRuntimeConfig.service_parameters` (3) | `ResourceRecord` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `DataGeneratorRuntimeConfig.tasks` (4) | `repeated RuntimeGeneratorTask` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `DataGeneratorRuntimeConfig.devices` (5) | `repeated RuntimeDevice` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `DataGeneratorRuntimeConfig.point_tables` (6) | `repeated RuntimePointTable` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `DataGeneratorRuntimeConfig.gateway_tasks` (7) | `repeated RuntimeGatewayTask` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `DatabaseInfo.schema_version` (1) | `string` | — | SQLite 应用标识，固定为 `wind-hub`。配置变更由内容摘要标识 | 不兼容版本拒绝备份恢复或服务启动 |
| `DatabaseInfo.database_size_bytes` (3) | `uint64` | B | 非负字节数；恢复总大小与真实接收长度精确一致，服从服务器上限 | 长度错配/过大拒绝替换原库 |
| `DatabaseInfo.ready` (4) | `bool` | — | true/false；proto3 不区分未设置与 false，必需性由所在对象约束判定 | 不可把 false 解释为字段缺失或成功执行 |
| `DatabaseInfo.config_hash` (5) | `string` | — | SHA-256 摘要：64 位小写十六进制；对应同一快照/完整文件内容 | 摘要计算/校验失败不得视为成功或改变已生效配置 |
| `DatabaseCheckResult.integrity_ok` (1) | `bool` | — | 依据实际 SQLite 完整性、外键和 Schema 全项检查结果，不以请求成功代替检查通过 | 任一失败返回对应 false 和 errors，禁止假 PASS |
| `DatabaseCheckResult.foreign_keys_ok` (2) | `bool` | — | 依据实际 SQLite 完整性、外键和 Schema 全项检查结果，不以请求成功代替检查通过 | 任一失败返回对应 false 和 errors，禁止假 PASS |
| `DatabaseCheckResult.schema_complete` (3) | `bool` | — | 依据实际 SQLite 完整性、外键和 Schema 全项检查结果，不以请求成功代替检查通过 | 任一失败返回对应 false 和 errors，禁止假 PASS |
| `DatabaseCheckResult.schema_version` (4) | `string` | — | SQLite 应用标识，固定为 `wind-hub`。配置变更由内容摘要标识 | 不兼容版本拒绝备份恢复或服务启动 |
| `DatabaseCheckResult.errors` (5) | `repeated string` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `DatabaseFileHeader.total_size_bytes` (1) | `uint64` | B | 非负字节数；恢复总大小与真实接收长度精确一致，服从服务器上限 | 长度错配/过大拒绝替换原库 |
| `DatabaseFileHeader.sha256_hex` (2) | `string` | — | SHA-256 摘要：64 位小写十六进制；对应同一快照/完整文件内容 | 摘要计算/校验失败不得视为成功或改变已生效配置 |
| `DatabaseFileHeader.schema_version` (3) | `string` | — | SQLite 应用标识，固定为 `wind-hub`。配置变更由内容摘要标识 | 不兼容版本拒绝备份恢复或服务启动 |
| `DatabaseChunk.header` (1) | `DatabaseFileHeader` | — | 类型化消息；需要满足引用闭包、字段规则及同一快照一致性 | 缺失必需消息或非法嵌套值拒绝，禁止返回半份配置 |
| `DatabaseChunk.data` (2) | `bytes` | B | 连续二进制分片，必须属于本次备份/恢复文件，大小受限 | 分片丢失、中断、越限则恢复失败且保留原库 |
| `DatabaseChunk.conditional_header` (3) | `ConditionalRestoreHeader` | — | 条件恢复首帧携带文件头和预期配置摘要，与普通首帧互斥。后续只允许数据帧。导出使用普通文件头。 | 提交前在写入互斥区内核对当前摘要，失配时禁止替换。 |
| `DatabaseRestoreResult.restored` (1) | `bool` | — | 仅当完整 SQLite 备份校验、替换、重开及完整性核验成功才为 true | 中途任何失败必须报告 false/异常并保留或恢复原库 |
| `DatabaseRestoreResult.schema_version` (2) | `string` | — | SQLite 应用标识，固定为 `wind-hub`。配置变更由内容摘要标识 | 不兼容版本拒绝备份恢复或服务启动 |
| `DatabaseRestoreResult.message` (3) | `string` | — | UTF-8 字符串；关键标识和筛选字段按白名单及归属验证；空串含义由业务上下文决定 | 非法标识/字段拒绝，禁止转化为任意 SQL |
| `ConfigurationBootstrapConfig.service_id` (1) | `string` | — | 非空，必须引用已配置的当前 Service 身份且归属已校验 Farm | 不存在 `NOT_FOUND`；不可跨 Farm 返回其他 Service 数据 |
| `ConfigurationBootstrapConfig.hostname` (2) | `string` | — | 必须精确为 `configuration`；是客户端访问的服务名称，不是 IP，也不等同监听地址 | 不符合固定名称时拒绝引导及 Reload，不得进入 READY |
| `ConfigurationBootstrapConfig.bind_host` (3) | `string` | — | 本进程 gRPC 监听绑定地址，与固定客户端 hostname 分离；仅允许部署网络内可绑定的地址 | 不可绑定则拒绝启动，改变监听地址需重启 |
| `ConfigurationBootstrapConfig.port` (4) | `uint32` | TCP端口 | 有效端口 1～65535；可为 0 的仅限业务明确声明的未绑定可选场景 | 不可作为网络连接/监听端口时拒绝配置 |
| `ConfigurationBootstrapConfig.max_request_bytes` (5) | `uint32` | — | 整数与线类型范围一致；枚举/端口/容量/时限等需再满足业务域 | 越界拒绝，不发生部分写入 |
| `ConfigurationBootstrapConfig.max_concurrent_queries` (6) | `uint32` | — | 整数与线类型范围一致；枚举/端口/容量/时限等需再满足业务域 | 越界拒绝，不发生部分写入 |
| `ConfigurationBootstrapConfig.page_size` (7) | `uint32` | 条 | 0 按服务默认分页，非零需在 §9 最大分页上限内 | 越限 INVALID_ARGUMENT/RESOURCE_EXHAUSTED，不全表无界返回 |
| `ConfigurationBootstrapConfig.max_workers` (8) | `uint32` | — | 整数与线类型范围一致；枚举/端口/容量/时限等需再满足业务域 | 越界拒绝，不发生部分写入 |
| `GetViewSchemaRequest.view` (1) | `optional ViewType` | — | optional presence：未给出列出全部正式 View；显式给出时仅查询指定合法 View；0 非法 | 未知类型 NOT_FOUND/INVALID_ARGUMENT；未授权 `PERMISSION_DENIED` |
| `ViewColumnSchema.name` (1) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `ViewColumnSchema.sqlite_type` (2) | `string` | — | 按实际 View 声明类型及正式查询投影确定，不使用某行 SQLite typeof 代替声明 | 推导不可靠应显式错误，不虚报精确类型 |
| `ViewColumnSchema.nullable` (3) | `bool` | — | 仅真实可验证的 View 列可空属性，不得依据查询样本推断 | 未知约束按实际声明处理，不伪造 NOT NULL |
| `ViewColumnSchema.description` (4) | `string` | — | 用于解释公开 View/列的业务意义，不允许携带凭据、私有路径或源表 SQL | 缺失必要元信息须明确失败，不伪造 |
| `ViewColumnSchema.filterable` (5) | `bool` | — | 仅列级白名单认定可过滤/排序；bool=false 表示不支持 | 无权限字段不作为操作入口暴露 |
| `ViewColumnSchema.sortable` (6) | `bool` | — | 仅列级白名单认定可过滤/排序；bool=false 表示不支持 | 无权限字段不作为操作入口暴露 |
| `ViewSchema.view` (1) | `ViewType` | — | 已公布 ViewType 白名单；GetViewSchemaRequest 可不设置；显式 0/未知值非法 | 不开放未授权 View，非法类型拒绝 |
| `ViewSchema.name` (2) | `string` | — | 在要求实体身份的位置非空；依具体字段白名单、唯一性和 Farm/Service 引用约束验证 | 不存在 `NOT_FOUND`；非法字段 `INVALID_ARGUMENT`；引用不闭合 `FAILED_PRECONDITION` |
| `ViewSchema.columns` (3) | `repeated ViewColumnSchema` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |
| `ViewSchema.logical_key_fields` (4) | `repeated string` | — | 仅包含有可验证唯一性支撑的列；不存在时返回空集合 | 不能将无物理 PK 的 View 错误声明为唯一 |
| `ViewSchema.description` (5) | `string` | — | 用于解释公开 View/列的业务意义，不允许携带凭据、私有路径或源表 SQL | 缺失必要元信息须明确失败，不伪造 |
| `GetViewSchemaResponse.views` (1) | `repeated ViewSchema` | — | 允许空集合仅在该业务对象可为空时；元素按定义顺序/唯一键验证，不能以丢项代替错误 | 子项非法拒绝完整配置闭包或当前受控请求 |

## 7.3 公共接口实现和错误映射

Configuration 实现《Common_接口设计.md》规定的九项公共 RPC，不在本设计中重定义共享 Proto 字段号。

以下定义本服务**实际字段来源、取值与失败口径**，不把 SQLite 业务配置与本进程 Bootstrap 混为一谈；所有管理权限与 Bearer 访问控制均按 Common 及本模块安全需求验证。

<p class="table-caption">表 7-8 Configuration 公共 RPC 实现数据来源与错误映射</p>

| Common RPC | 本模块数据来源和响应口径 | 验收边界 | 错误、权限和副作用 |
|---|---|---|---|
| `GetServiceInfo` | 当前 gRPC 进程的 `service_id`、`process_role`、软件和公共契约版本、`started_at`、`runtime_instance_id` | 进程重启后实例身份/启动时刻改变；绝不返回数据库中其他 Service 身份 | 服务未初始化明确 `NOT_READY`；不能访问数据库时不伪造本进程身份 |
| `GetServiceStatus` | 本进程生命周期、SQLite 连接与校验结果、观察时间、当前全部正式 View 的 `config_hash`、最近一次 Bootstrap 生效时间及 Reload 结果 | 不把数据库在线视作所有业务模块 READY；Hash 必须和同一有效 DB 快照匹配 | 数据库不可读报告真实依赖失败；禁止用旧 Hash 伪装当前库 |
| `GetCapabilities` | 由实际已注册的 Common/Configuration 专用服务及安全允许的功能集合生成；只声明真实支持的 RPC 和特性 | 暴露公开能力，不宣称未实现的下游自动 Reload | 未加载或被禁用功能不得虚报；只读 |
| `GetMetrics` | SQLite 事务、只读查询、Hash/装配、运维操作及 gRPC 的真实计数和耗时窗口；逐项包含单位与采样时间 | 无实际观测不返回伪 0；scope/window_ms 必须在本服务支持范围内 | 无效统计窗口 `INVALID_ARGUMENT`；读取不改变业务资源 |
| `GetEvents` | 本进程发生的配置写入、Restore、Bootstrap 应用、DB 错误、安全拒绝等已记录事件 | 时间过滤、权限和分页 token 绑定；不承诺跨重启永久完整事件历史 | 无效区间/游标 `INVALID_ARGUMENT`；管理员敏感信息脱敏 |
| `Diagnose` | 对当前 SQLite 连通、完整性、外键、事务可用性和必要服务资源执行有界检查并返回分阶段证据 | 未实际执行的关键阶段必须明确 UNKNOWN，不以端口可连接推断数据库健康 | 单阶段超时/故障单独返回；不得执行备份恢复、修复或业务 Reload |
| `GetConfig` | **本服务最后成功生效的 ConfigurationBootstrapConfig**，作为公共 `applied_config` 强类型 Any；返回实际 `config_loaded_at` 和**当前数据库全局 `config_hash`**，凭据与 `sqlite_path` 不进入消息 | 区分 Bootstrap 生效时间与业务 View Hash 所对应快照；与 GetServiceStatus 同一观测口径 | 无已生效 Bootstrap 为 `FAILED_PRECONDITION`；不得泄露管理员 Token、受控路径或返回候选引导值 |
| `ReloadConfig` | 独立加载本服务 Bootstrap 候选，校验并判定 UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED；返回最后成功生效的 Bootstrap 与当前业务 Hash | 变更 bind_host/port/sqlite_path 等需重启的资源不能伪装热应用；不向其他业务 Service 发出 Reload | 只允许管理权限；失败/不可安全切换保留旧 Bootstrap；不得修改 SQLite 业务 View 或源表 |
| `Watch` | 只读 service.status Topic：建立订阅先发布真实 GetServiceStatusResponse 快照，再发布状态变化；WatchFrame 带实例身份、流内序号、发出时间和 Hash | 强类型 Any、序号连续递增、缓冲有界，慢订阅者产生 Gap；不默认补发历史 | Topic/filter/权限非法拒绝，权限撤销终止；取消释放句柄，绝不反向触发数据库维护和业务 Reload |

**统一错误映射：**参数不合法为 `INVALID_ARGUMENT`；身份不存在为 `NOT_FOUND`；越权为 `PERMISSION_DENIED`；

活动配置/事务前置条件不成立为 `FAILED_PRECONDITION`；并发冲突为 ABORTED；资源和流式容量超限为 `RESOURCE_EXHAUSTED`；

依赖不可达为 UNAVAILABLE。对已经持久提交但响应丢失的资源变更不得因为传输超时而隐式重复执行。Common 的标准字段和完整 Watch 线协议仍以冻结 Common 公共契约 唯一权威为准。

## 7.4 关键接口时序

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor A as 管理员
    participant C as Configuration
    participant D as SQLite
    participant S as 业务 Service
    S->>S: 解析 configuration<br/>并建立 gRPC 连接
    S->>C: GetServiceRuntimeConfig<br/>(service_type,<br/>service_id)
    C->>D: 同事务读取 DTO<br/>与全部 View
    D-->>C: 一致性快照
    C-->>S: 类型化 DTO + 全局<br/>config_hash
    Note over S: 安全成功应用后才更<br/>新本地 Hash
    A->>C: RestoreDatabase(备<br/>份文件)
    C->>D: 隔离校验、停止新读<br/>写、安全替换并重开
    alt 恢复成功
      C-->>A: restored=true
      Note over S: 旧生效配置和 Hash<br/>保持不变
      A->>S: Common.ReloadConfig<br/>(request_id)
      S->>S: 复用连接或经<br/>configuration<br/>重新解析重连
      S->>C: GetServiceRuntimeConfig<br/>(service_type,<br/>service_id)
      C-->>S: 新 DTO + 同事务全<br/>局 Hash
      S-->>A: 四态结果与最后成功<br/>生效 Hash
    else 恢复失败
      C->>D: 保留/恢复旧库并复核
      C-->>A: 真实失败，必要时<br/>NOT_READY
      Note over S: 不自动 Reload
    end
```

<p class="figure-caption">图 7-1 数据库恢复与业务服务显式配置生效时序</p>

数据库恢复成功、业务请求被接收及目标业务 Service 真正成功应用配置必须分开报告。

## 7.5 任务绑定与条件恢复

<p class="table-caption">表 7-9 任务绑定与条件恢复</p>

| 消息 | 字段或方法 | 核查要求 |
| --- | --- | --- |
| RuntimeCollectorTask | `model_id`、`requires_ack` | 按型号核对实际点序，确认需求来自任务投影 |
| RuntimeDeliveryTask | `collector_task_id`、`model_id`、`source_point_group`、`source_requires_ack` | 核对同场采集任务、型号、源点组及确认责任 |
| StorageRuntimeConfig | projections | 按设备、点组及分发标识恢复绑定，不能把历史数据套入其他任务 |
| DatabaseChunk | `conditional_header` | 条件恢复首帧携带文件头和预期业务摘要，在替换锁内核对后才允许切换 |
| RecordTasks | RecordTaskRequest → RecordTaskList | 按风场查询。变更须指定角色与匹配的 `expected_revision`，区分未提供和明确关闭，只更新显式字段 |

# 8. 专题技术设计

离线迁移应在副本上验证旧结构、清理废弃参数并检查全部生效配置，失败不切换运行库。运行中的任务仍须遵守不可变边界。

## 8.1 SQLite 数据模型与约束

**普通自动控制反馈。** 复用 DomainPolicy 的只读 binding，consumer 为对应 Commander，purpose 为 `command_feedback`，`resource_id` 指向同场站的业务级实时 Redis，inputs 枚举获准的直接遥测信号。

各 signal 的 role 为 `feedback:<命令点名>`，绑定同设备、同业务单位的独立回读点，`max_skew_ms` 同时限定读数新鲜度与发送后的反馈观察期。

映射必须唯一且在有效期内，校核点表身份及审核摘要。只读绑定不授予控制权限。

**数据库模型约束：**正式 Schema 版本为 `wind-hub`，包含 55 张业务源表、28 个只读 View 及对应 Trigger。

`meta_db_version.version` 仅标识 Schema 兼容性；没有 `meta_config_revision` 或独立业务配置版本表。

所有源表、外键、索引、Trigger、View 与标准 Seed 均须遵守本章定义，实际部署数据库必须通过 Schema 与内容完整性校验，不接受版本不兼容的 Seed。

### 8.1.1 模型范围与单一权威

本章以 `deploy/windhub_configuration.sqlite3` 为物理迁移验收基准：**目标模型 55 张源表、28 个只读 View；56 个业务触发器，部署层另有四表、两视图、四触发器**。

下文按 `inst_`、`meta_`、`dev_`、`pt_`、`serv_`、`task_`、Views/Triggers 分主题展开；

表与 View 的完整 SQLite DDL 均随本章保留，避免只有概念模型而缺可核对的物理约束。当前软件目标由 Configuration 独立容器独占 SQLite 写入。

**标准 SQLite 与测试、生产配置的复用**

`deploy/windhub_configuration.sqlite3` 是全仓唯一发行标准 Seed，部署、模块集成与完整 E2E 均以它为基础，不按测试用例分裂业务配置文件。运行实例首次初始化时复制标准 Seed 到独立持久路径，后续 CRUD 只修改该实例运行库，不能覆盖仓库 Seed；测试使用与生产隔离的运行库副本。不同实际 Farm、Device Model、Device Instance 可以按需加入标准库，不允许用测试级别或用例编号复制完整 `meta_*`、`pt_*`、`serv_*`、`task_*` 配置。

`meta_*`、`pt_*` 为可共享基础字典和点表，`dev_*` 和 `inst_*` 按实际型号、场站、设备身份组织，`serv_*` 与 `task_*` 优先维持一套标准全链路 Service/Task 拓扑。测试之间只改变明确的工况（源设备集合、频率、故障注入、时间窗口等）和必要隔离参数，不为每个测试生成新的 Service ID、Configuration 文件、生产级网络地址或独立 Schema。Fixture 的临时修改不得回写标准库或生产实例，生产控制的启用必须经独立授权。真实工业地址与令牌不应通过测试模板写入可提交文件。

**ID 命名与身份约束**

ID 是引用身份而非配置版本：`dev_farm` 使用可辨认的场站标识，`dev_model.id` 使用稳定型号名，`inst_device.id` 使用场站/设备唯一标识，`pt_table.name` 使用稳定协议点表名，`serv_*.id` 使用实际 Service 身份（须与 Compose 的 `SERVICE_ID` 一致），`task_*.id` 使用任务类型及对象标识。

通用点表、Service 与 Task 不强制添加 `test`/`prod` 前缀；发生实际身份冲突时由 ID 区分，不增加新的环境类型列、分支/候选配置对象或全局 `active_farm`。

唯一性依实际表主键、外键及跨 Farm 事务约束保证，不依靠文字前缀推断。

配置对象 ID 不追加软件版本。任务以独立身份保留冻结点表，配置内容由摘要校验。

数据库结构版本只有一条 `meta_db_version.version='现行结构'`，启动、备份恢复时检查；不存在配置修订表，业务配置内容的全局 Hash 由正式 View 规范化计算。

PointTable 数据与单位映射是业务对象，不能用通用配置版本仓库管理。业务 Service 不访问 SQLite 或 View；

由 Configuration 在一个读事务内组装 `GetServiceRuntimeConfig`。

### 8.1.2 总体 ER 图

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  meta_protocol ||--o{ pt_table : protocol
  meta_protocol ||--o{ inst_device : protocol
  meta_datatype ||--o{ pt_business_point : dtype
  meta_unit ||--o{ pt_business_point : unit
  pt_set ||--o{ pt_point : contains
  pt_business_point ||--o{ pt_point : maps
  pt_table ||--o{ pt_member : defines
  pt_point ||--o{ pt_member : member
  pt_table ||--o{ dev_model : assigned
  dev_model ||--o{ inst_device : instantiates
```

<p class="figure-caption">图 8-1 Configuration 实体关系 · 协议、点表与设备模型</p>

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
  dev_farm ||--o{ dev_group : contains
  dev_group ||--o{ inst_device : groups
  dev_farm ||--o{ serv_collector : owns
  dev_farm ||--o{ serv_sink : owns
  dev_farm ||--o{ serv_gateway : owns
  dev_farm ||--o{ serv_commander : owns
  dev_farm ||--o{ serv_data_generator : owns
```

<p class="figure-caption">图 8-2 Configuration 实体关系 · 设备分组和场站服务</p>

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
  serv_configuration ||--o{ serv_collector : provides
  serv_configuration ||--o{ serv_sink : provides
  inst_broker ||--o{ serv_collector : broker
  inst_broker ||--o{ serv_sink : broker
  serv_collector ||--o{ task_collector : runs
  serv_collector ||--o{ task_delivery : source
  serv_sink ||--o{ task_delivery : routes
  inst_sink ||--o{ task_delivery : target
```

<p class="figure-caption">图 8-3 Configuration 实体关系 · 采集与分发</p>

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
  serv_gateway ||--o{ task_gateway : hosts
  inst_device ||--o{ task_gateway : device
  serv_commander ||--o{ task_commander : controls
  inst_device ||--o{ task_commander : target
  serv_data_generator ||--o{ task_data_generator : scenarios
```

<p class="figure-caption">图 8-4 Configuration 实体关系 · 网关、控制与数据生成</p>

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  serv_configuration ||--o{ serv_storage : provides
  serv_storage ||--o{ serv_storage_farm : serves
  dev_farm ||--o{ serv_storage_farm : includes
  inst_sink ||--o| inst_sink_ext_kafka : kafka
  inst_sink_ext_kafka ||--o{ serv_storage : source
```

<p class="figure-caption">图 8-5 Configuration 实体关系 · 历史存储与场站归属</p>

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  dev_farm ||--o{ serv_energy_manager : owns
  serv_configuration ||--o{ serv_energy_manager : provides
  serv_energy_manager ||--o{ serv_energy_manager_mode : modes
  serv_energy_manager_mode ||--o{ serv_energy_manager_policy : policies
  serv_energy_manager ||--o{ serv_energy_manager_device : devices
  inst_device ||--o{ serv_energy_manager_device : device
  serv_energy_manager ||--o{ serv_energy_manager_point : points
```

<p class="figure-caption">图 8-6 Configuration 实体关系 · 能量管理与控制策略</p>

图中关系以当前文档的 SQLite 外键定义为基础；实际逻辑多重性还需结合 enabled/Farm/协议类型和复合唯一性约束核实。

协议点与业务点在指定 PointTable/点集作用域内的一对一业务规则由 Configuration 写事务和运行配置装配校验共同约束；

当前 DDL 的外键仅保证引用存在，不以它替代业务唯一性校验。为防止单图过密，子主题的扩展表、单位及任务链由图 8-7～图 8-16 展开。

#### 8.1.2.1 各数据主题局部 ER 图

以下按业务主题展开全域关系。图中仅表达关键实体间的关联；字段级外键和复合约束以本章 DDL 为准。

##### 8.1.2.1.1 meta_：基础元数据关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
 meta_protocol ||--o{ meta_protocol_datatype : defines
 meta_quantity ||--o{ meta_unit : units
 meta_unit ||--o{ pt_business_point : measures
 meta_datatype ||--o{ pt_business_point : typed
 meta_protocol ||--o{ pt_table : protocol
```

<p class="figure-caption">图 8-7 meta_：基础元数据关系</p>

##### 8.1.2.1.2 pt_：点表与业务点关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
 pt_set ||--o{ pt_point : contains
 pt_business_point ||--o{ pt_point : maps
 pt_table ||--o{ pt_member : holds
 pt_point ||--o{ pt_member : member
 pt_group ||--o{ pt_point_group : contains
 pt_point ||--o{ pt_point_group : grouped
```

<p class="figure-caption">图 8-8 pt_：点表与业务点关系</p>

##### 8.1.2.1.3 dev_：Farm、Group 与型号关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
 dev_farm ||--o{ dev_group : has
 dev_group ||--o{ inst_device : assigns
 dev_model ||--o{ inst_device : instantiates
 pt_table ||--o{ dev_model : pointtable
```

<p class="figure-caption">图 8-9 dev_：Farm、Group 与型号关系</p>

##### 8.1.2.1.4 inst_：设备、协议及 Sink 关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
 inst_device ||--o| inst_dev_ext_ads : ads
 inst_device ||--o| inst_dev_ext_modbus : modbus
 inst_device ||--o| inst_dev_ext_iec104 : iec104
 inst_sink ||--o| inst_sink_ext_kafka : kafka
 inst_sink ||--o| inst_sink_ext_redis : redis
 inst_sink ||--o| inst_sink_ext_modbus : modbus
 inst_sink ||--o| inst_sink_ext_gateway : gateway
```

<p class="figure-caption">图 8-10 inst_：设备、协议及 Sink 关系</p>

##### 8.1.2.1.5 serv_：服务与 Farm 关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
 dev_farm ||--o{ serv_collector : owns
 dev_farm ||--o{ serv_sink : owns
 dev_farm ||--o{ serv_gateway : owns
 dev_farm ||--o{ serv_commander : owns
 dev_farm ||--o{ serv_data_generator : owns
 serv_configuration ||--o{ serv_collector : provides
 serv_storage ||--o{ serv_storage_farm : spans
 dev_farm ||--o{ serv_storage_farm : includes
```

<p class="figure-caption">图 8-11 serv_：服务与 Farm 关系</p>

##### 8.1.2.1.6 task_：任务到设备和服务关系

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
 serv_collector ||--o{ task_collector : runs
 serv_sink ||--o{ task_delivery : dispatches
 serv_gateway ||--o{ task_gateway : hosts
 serv_commander ||--o{ task_commander : controls
 serv_data_generator ||--o{ task_data_generator : generates
 inst_device ||--o{ task_gateway : device
 inst_sink ||--o{ task_delivery : target
```

<p class="figure-caption">图 8-12 task_：任务到设备和服务关系</p>

### 8.1.3 inst_：实例与通信资源

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
  dev_farm ||--o{ inst_device : owns
  dev_group ||--o{ inst_device : group
  dev_model ||--o{ inst_device : model
  meta_protocol ||--o{ inst_device : protocol
  inst_device ||--o| inst_dev_ext_ads : ads
  inst_device ||--o| inst_dev_ext_iec104 : iec104
  inst_device ||--o| inst_dev_ext_modbus : modbus
  inst_sink ||--o| inst_sink_ext_gateway : gateway
  inst_sink ||--o| inst_sink_ext_kafka : kafka
  inst_sink ||--o| inst_sink_ext_modbus : modbus
  inst_sink ||--o| inst_sink_ext_redis : redis
  inst_broker ||--o{ serv_collector : nats
  inst_broker ||--o{ serv_sink : nats
```

<p class="figure-caption">图 8-13 设备协议扩展、Sink 出口及 Broker 关系</p>

**部署资源扩展。** 以 `deploy/windhub_configuration.sqlite3` 为发布源。沿用 Schema 现行结构 的服务接口、官方视图及 RPC 枚举，扩展表随完整工作库备份、恢复。扩展结构必备，允许无部署记录。缺表、悬空关联或绑定端点不一致时拒绝使用该扩展库。

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  dev_farm ||--o{ inst_server_farm : includes
  inst_server ||--o{ inst_server_farm : serves
  inst_server ||--o{ inst_infrastructure : hosts
  inst_infrastructure ||--o{ inst_dependency : provides
```

<p class="figure-caption">图 8-14 风场、服务器与基础设施依赖</p>

<p class="table-caption">表 8-1 inst_：实例与通信资源</p>

| 表 | 关键字段 | 约束与用途 |
|---|---|---|
| `inst_server` | `id, address, managed` | 标识和地址分别唯一。管理地址为 IPv4 或主机名。默认外部只读 |
| `inst_server_farm` | `server_id, farm_id` | 联合主键。按风场筛选主机，共享主机解除单个关联不删除其余关联 |
| `inst_infrastructure` | `id, server_id, kind, port, managed, alias` | 必须属于一台服务器，主机端口唯一。受管实例仅允许落在受管主机。连接名称仅供随部署服务使用 |
| `inst_dependency` | `infrastructure_id` 及四种目标外键 | 每条绑定恰有一个目标，单一目标最多绑定一个实例，多个目标可共用同一实例 |

`infrastructure_endpoint` 优先使用容器连接名称，否则使用服务器地址。绑定时在同一事务更新 NATS 消息代理、Kafka 或 Redis 分发目标、Storage 的 TDengine 连接参数。单实例绑定产生单个 Kafka 引导地址或 NATS 审计地址。未绑定的原有多地址配置保持原样。网关与 Modbus 输出沿用协议任务配置。

`infrastructure_conflict` 检查运行字段与绑定的一致性。管理权限、Ping、SSH 和 TCP 探测不参与模块配置哈希。端点修改通过原有服务配置字段生效。基础设施不授予受管权限，编辑、保存、推送与部署分别执行。

### 8.1.4 meta_：元数据、单位与数据库版本

元数据表不得被当作任意 Key-Value 配置缓存；协议类型、量纲、单位与数据类型用于点表校验。`meta_quantity.base_unit` 和 `meta_unit.quantity` 的双向外键需要在初始化时事务顺序处理；不得从表内字段循环关系推断业务版本循环。

### 8.1.5 dev_：Farm、Group 与型号

`dev_group` 主键 `(farm_id,group)`；同名 Group 可以属于不同 Farm。`inst_device` 同时引用 `dev_farm` 和该联合分组键；`dev_model.point_table_name` 引用 `pt_table.name`。Farm 多个 `enabled=1` 并存，不提供全局单一活动 Farm。单 Farm Service 的任务继承其 Farm，跨 Farm 引用必须拒绝。

### 8.1.6 pt_：点集、点表与业务点

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
  meta_protocol ||--o{ pt_table : protocol
  meta_protocol_datatype ||--o{ pt_point : rawtype
  meta_datatype ||--o{ pt_business_point : type
  meta_unit ||--o{ pt_business_point : unit
  pt_set ||--o{ pt_point : owns
  pt_business_point ||--o{ pt_point : names
  pt_point ||--o{ pt_member : enrolled
  pt_table ||--o{ pt_member : members
  pt_point ||--o| pt_point_ext_ads : ads
  pt_point ||--o| pt_point_ext_iec104 : iec104
  pt_point ||--o| pt_point_ext_modbus : modbus
  pt_point ||--o{ pt_point_group : groups
  pt_group ||--o{ pt_point_group : grouped
```

<p class="figure-caption">图 8-15 点集、协议点、业务点与点表组合关系</p>

`pt_point(name,set_id)` 和 `pt_member(table_name,point_name,point_set_id)` 使用联合主键。业务点映射的 **1:1 语义需在指定 PointTable/点集作用域内保证**；物理外键只保证被引用业务点存在，**作用域内一对一映射由 Configuration 写事务校验并拒绝重复关联**；读配置时再次校验映射闭包，禁止把非法重复映射装配为有效 RuntimeConfig。配置写事务必须拒绝同一适用点表中重复的业务点映射，维护协议/原始值到业务值的确定性关系。

### 8.1.7 serv_：服务与多 Farm

`serv_configuration` 的配置从 `deploy/configuration.yaml` 引导并同步；每次引导、同步、受控恢复与服务有效性验证必须核验该表的 `hostname='configuration'`，不合规时拒绝对应操作。该约束由服务身份与 Bootstrap 语义校验执行，保留既有 SQLite Schema `wind-hub` 的通用字符串 CHECK，不通过改变现有 DDL 暗中变更 Schema 版本。Configuration 自身独立容器，其他 `serv_*` 通过 `configuration_id` 关联；CLI 不在 DB 中有 `serv_cli`。除 Storage 外各业务 Service 具有 `farm_id`，Storage 通过联合主键 `(storage_id,farm_id)` 的 `serv_storage_farm` 关联多个 Farm，不为 Storage 伪造 `task_storage`。各 Service 的 `hostname` 仅供 Docker bridge DNS/服务发现，设备实例为 IP/port。

**Service/Task/View 统一建模规则：**每种受管业务 Service 使用一张 `serv_*` 主配置表及一个一行对应一个 Service 的主 View；

只有存在独立业务关系时才建立 `task_*` 或 `serv_*` 明细表及相应的正式只读 View，不按模块强制相同表数。

单 Farm 业务 Service 主 View 统一投影 `farm_name`、`farm_enabled` 和 `effective_enabled=(service.enabled AND farm.enabled)`，该值只代表配置许可，不代表进程 READY 或控制执行成功。

`serv_configuration` 使用独立引导，无 Farm；`serv_storage` 的多 Farm 许可由 `serv_storage_farm_view.accept_new_data` 表达；

EnergyManager 的模式、策略、设备、测点绑定为受控配置明细，不另设虚假的 `task_energy_manager`。

所有正式 View 在同一 SQLite 只读事务参与全局 `config_hash` 计算；运行配置的主表/明细表读取、引用闭合校验和类型化 DTO 装配在同一事务完成，禁止模块直读源表或按数据库文件版本推断配置变化。

### 8.1.8 task_：任务与跨模块引用

```mermaid
%%{init: {"er": {"useMaxWidth": true}}}%%
erDiagram
  direction LR
  serv_collector ||--o{ task_collector : collects
  serv_collector ||--o{ task_delivery : source
  serv_sink ||--o{ task_delivery : delivers
  inst_sink ||--o{ task_delivery : target
  serv_gateway ||--o{ task_gateway : listens
  inst_device ||--o{ task_gateway : device
  serv_commander ||--o{ task_commander : runs
  inst_device ||--o{ task_commander : device
  serv_data_generator ||--o{ task_data_generator : scenarios
```

<p class="figure-caption">图 8-16 Task 与 Service、设备、投递目标的关系</p>

控制任务与目标设备必须同场；`task_delivery` 同时指向 Collector、Sink Service、`inst_sink`，须校验同 Farm 和 delivery mode/target_type 兼容；

`task_data_generator.id` 是场景唯一身份。所有 Task 没有多余 `name` 字段。有效任务须满足其 Farm、Service、Task 启用许可，禁用 Farm 不抹除可靠消息的既有 ACK/DLQ 或存储查询责任。

### 8.1.9 Views：业务查询投影

28 个 View 只读，Service 主视图保证一 Service 一行，Task、存储关联、设备和点表由明细 View 查询后由 Configuration 在**同一 SQLite 读事务**装配完整运行配置；任何外部 CRUD 都只能操作源表，不能直接更新 View。28 个 View 的完整清单和 SQL 定义由第 8.1.17 节统一规定。

### 8.1.10 约束与索引

<p class="table-caption">表 8-2 约束与索引</p>

| 类型 | 必须检查 | 事实/缺口 |
|---|---|---|
| Schema 版本 | `meta_db_version` 恰好一行且值 现行结构 | 启动/Restore 由 Configuration 检验；仅存 version 列，必须在启动和恢复时检查其唯一行约束 |
| 全局业务 View 哈希 | 全部正式业务 View 的确定性快照 | Configuration 统一计算，不保存为独立版本表 |
| 主键/外键 | 55 表 PK/FK、联合引用、ON DELETE 限制 | `PRAGMA foreign_keys=ON` 每连接启用，`foreign_key_check` 必须空 |
| enabled | Farm/Service/Task/资源启用值只能 0/1 | 有效启动与业务状态分离；禁用保留可靠处理与历史数据 |
| 跨 Farm | Device/Group、Collector/Sink、Commander/Gateway/Device 不能越界 | 物理 Trigger 和应用层完整资源验证并用 |
| 业务点 1:1 | 指定点表/点集作用域内协议点与业务点对应唯一 | 写事务必须以完整业务点映射闭包校验，重复关联拒绝并回滚；运行配置读取再次校验，违规拒绝返回 |
| 设备网络 | `inst_device` IP/port、no hostname；Service hostname/port | 区分工业设备与 Docker DNS，不把容器地址写入业务设备表 |
| Task 字段 | `task_*` 无 name 冗余；控制任务显式配置授权点 | 禁止从非受控 JSON 字段重建关系 |
| 查询一致性 | Service View 一行一服务；明细单事务；分页有界 | 不物化缓存、不执行任意 SQL |
| 版本/数据无损 | 239 Point、444 PointTable Member，以及标准 Seed 中 3 条已启用 Delivery 等持久记录 | 不得因结构调整无故删除 Point、PointTable Member 或现行 Delivery |
| 性能 | 对实际 FK/查询与写入规模评估索引 | 显式索引 0 个，主键使用 SQLite 自动索引；高频查询索引遵循必要性原则 |

### 8.1.11 inst_：源表详细结构及完整 DDL（10）

<p class="table-caption">表 8-3 inst_：源表详细结构及完整 DDL（10）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `inst_broker` | `id` | — | 共享 NATS Broker，Service 用 `broker_id` 引用 |
| `inst_dev_ext_ads` | `device_id` | `device_id`→`inst_device`(id) | 实例与通信资源 |
| `inst_dev_ext_iec104` | `device_id` | `device_id`→`inst_device`(id) | 实例与通信资源 |
| `inst_dev_ext_modbus` | `device_id` | `device_id`→`inst_device`(id) | 实例与通信资源 |
| `inst_device` | `id` | `farm_id`,group→`dev_group`(`farm_id`,group), protocol→`meta_protocol`(protocol), `farm_id`→`dev_farm`(id), `model_id`→`dev_model`(id) | 实际设备 IP/port + (`farm_id`,group) + `model_id`，禁止 hostname |
| `inst_sink` | `id` | — | 输出目标与 `target_type`，按扩展表确定协议细节 |
| `inst_sink_ext_gateway` | `sink_id` | `sink_id`→`inst_sink`(id) | 实例与通信资源 |
| `inst_sink_ext_kafka` | `sink_id` | `sink_id`→`inst_sink`(id) | 实例与通信资源 |
| `inst_sink_ext_modbus` | `sink_id` | `sink_id`→`inst_sink`(id) | 实例与通信资源 |
| `inst_sink_ext_redis` | `sink_id` | `sink_id`→`inst_sink`(id) | 实例与通信资源 |

#### 8.1.11.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

##### 8.1.11.1.1 `inst_broker`

<p class="table-caption">表 8-4 inst_broker 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `type` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.11.1.2 `inst_dev_ext_ads`

<p class="table-caption">表 8-5 inst_dev_ext_ads 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `target_net_id` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `twincat_version` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `route_auto_add` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `notification_interval_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `notification_trigger` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.11.1.3 `inst_dev_ext_iec104`

<p class="table-caption">表 8-6 inst_dev_ext_iec104 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `k` | `INTEGER` | 是 | — | `12` | 业务配置字段，具体合法范围见 DDL |
| `w` | `INTEGER` | 是 | — | `8` | 业务配置字段，具体合法范围见 DDL |
| `t0_ms` | `INTEGER` | 是 | — | `5000` | 以毫秒为单位的配置参数 |
| `t1_ms` | `INTEGER` | 是 | — | `5000` | 以毫秒为单位的配置参数 |
| `t2_ms` | `INTEGER` | 是 | — | `1000` | 以毫秒为单位的配置参数 |
| `t3_ms` | `INTEGER` | 是 | — | `10000` | 以毫秒为单位的配置参数 |

##### 8.1.11.1.4 `inst_dev_ext_modbus`

<p class="table-caption">表 8-7 inst_dev_ext_modbus 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `slave_id` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `word_order` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `read_merge_max_gap` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `read_plan_cache_size` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.11.1.5 `inst_device`

<p class="table-caption">表 8-8 inst_device 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `model_id` | `TEXT` | 是 | FK | `—` | 设备型号引用 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `group` | `TEXT` | 是 | FK | `—` | 设备分组 |
| `protocol` | `TEXT` | 是 | FK | `—` | 协议类型 |
| `ip` | `TEXT` | 是 | — | `—` | 设备 IP 地址 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.11.1.6 `inst_sink`

<p class="table-caption">表 8-9 inst_sink 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `target_type` | `TEXT` | 是 | — | `—` | 输出目标类型 |
| `hostname` | `TEXT` | 否 | — | `—` | 服务端点主机名 |
| `ip` | `TEXT` | 否 | — | `—` | 设备 IP 地址 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `enabled` | `INTEGER` | 是 | — | `1` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.11.1.7 `inst_sink_ext_gateway`

<p class="table-caption">表 8-10 inst_sink_ext_gateway 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `gateway_id` | `TEXT` | 是 | — | `—` | 网关服务引用 |
| `write_timeout_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `lease_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `max_batch_size` | `INTEGER` | 否 | — | `—` | 单批最大数量 |

##### 8.1.11.1.8 `inst_sink_ext_kafka`

<p class="table-caption">表 8-11 inst_sink_ext_kafka 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `bootstrap_servers` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `topic` | `TEXT` | 是 | — | `—` | Kafka 主题 |
| `acks` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enable_idempotence` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `write_timeout_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `batch` | `INTEGER` | 是 | — | `128` | 逻辑记录数上限 |
| `max_batch_bytes` | `INTEGER` | 是 | — | `131072` | 含公共头的字节上限 |
| `linger_ms` | `INTEGER` | 是 | — | `5` | 从首条入队开始计时的最长等待毫秒数 |
| `partitions` | `INTEGER` | 是 | — | `3` | 实际分区数，切换前须排空旧映射 |
| `business_duplicate_policy` | `TEXT` | 是 | — | `'allow_at_least_once'` | 业务配置字段，具体合法范围见 DDL |
| `dedup_identity_fields` | `TEXT` | 是 | — | `'["wind_farm_id","device_id","data_level","sample_time"]'` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.11.1.9 `inst_sink_ext_modbus`

<p class="table-caption">表 8-12 inst_sink_ext_modbus 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `unit_id` | `INTEGER` | 是 | — | `—` | Modbus 站号 |
| `register_start` | `INTEGER` | 是 | — | `—` | Modbus 起始地址 |
| `value_encoding` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `quality_register_start` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `quality_encoding` | `TEXT` | 是 | — | `'separate_register'` | 业务配置字段，具体合法范围见 DDL |
| `quality_codes` | `TEXT` | 是 | — | `'{"good":0,"bad":1,"uncertain":2}'` | 业务配置字段，具体合法范围见 DDL |
| `write_timeout_ms` | `INTEGER` | 是 | — | `2000` | 以毫秒为单位的配置参数 |

##### 8.1.11.1.10 `inst_sink_ext_redis`

<p class="table-caption">表 8-13 inst_sink_ext_redis 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `db_index` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `key_prefix` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `write_timeout_ms` | `INTEGER` | 是 | — | `2000` | 以毫秒为单位的配置参数 |

完整原生配置结构如下。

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
CREATE TABLE "inst_dev_ext_ads" (device_id TEXT PRIMARY KEY,
target_net_id TEXT NOT NULL CHECK(length(trim(target_net_id))>0),
twincat_version TEXT CHECK(twincat_version IN ('2','3')),
route_auto_add INTEGER NOT NULL DEFAULT 0 CHECK(route_auto_add IN (0,1)),
notification_interval_ms INTEGER CHECK(notification_interval_ms>0),
notification_trigger TEXT CHECK(notification_trigger IN ('cyclic','on_change')),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);
CREATE TABLE "inst_dev_ext_iec104" (device_id TEXT PRIMARY KEY,
k INTEGER NOT NULL DEFAULT 12 CHECK(k>0),
w INTEGER NOT NULL DEFAULT 8 CHECK(w>0),
t0_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t0_ms>0),
t1_ms INTEGER NOT NULL DEFAULT 5000 CHECK(t1_ms>0),
t2_ms INTEGER NOT NULL DEFAULT 1000 CHECK(t2_ms>0),
t3_ms INTEGER NOT NULL DEFAULT 10000 CHECK(t3_ms>0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT,
CHECK(w<=k AND t2_ms<=t1_ms));
CREATE TABLE "inst_dev_ext_modbus" (device_id TEXT PRIMARY KEY,
slave_id INTEGER CHECK(slave_id BETWEEN 0 AND 255),
word_order TEXT CHECK(word_order IN ('big_endian','little_endian')),
read_merge_max_gap INTEGER CHECK(read_merge_max_gap>=0),
read_plan_cache_size INTEGER CHECK(read_plan_cache_size>=0),
FOREIGN KEY(device_id) REFERENCES inst_device(id) ON DELETE RESTRICT);
CREATE TABLE inst_sink(id TEXT PRIMARY KEY NOT NULL,
target_type TEXT NOT NULL CHECK(target_type IN('kafka','redis','gateway','modbus_tcp')),
hostname TEXT CHECK(hostname IS NULL OR length(trim(hostname))>0),
ip TEXT CHECK(ip IS NULL OR length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT,
CHECK(hostname IS NOT NULL OR ip IS NOT NULL));
CREATE TABLE "inst_sink_ext_gateway" (sink_id TEXT PRIMARY KEY,
gateway_id TEXT NOT NULL,
write_timeout_ms INTEGER CHECK(write_timeout_ms>0),
lease_ms INTEGER CHECK(lease_ms>0),
max_batch_size INTEGER CHECK(max_batch_size>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
CREATE TABLE "inst_sink_ext_kafka" (sink_id TEXT PRIMARY KEY NOT NULL,
bootstrap_servers TEXT NOT NULL CHECK(json_valid(bootstrap_servers) AND json_type(bootstrap_servers)='array'),
topic TEXT NOT NULL,
acks TEXT CHECK(acks IN ('all','0','1')),
enable_idempotence INTEGER CHECK(enable_idempotence IN (0,1)),
write_timeout_ms INTEGER CHECK(write_timeout_ms>0),
business_duplicate_policy TEXT NOT NULL DEFAULT 'allow_at_least_once' CHECK(business_duplicate_policy IN ('allow_at_least_once','require_dedup')),
dedup_identity_fields TEXT NOT NULL DEFAULT '["wind_farm_id","device_id","data_level","sample_time"]' CHECK(json_valid(dedup_identity_fields) AND json_type(dedup_identity_fields)='array'), batch INTEGER NOT NULL DEFAULT 128 CHECK(batch BETWEEN 1 AND 65535), max_batch_bytes INTEGER NOT NULL DEFAULT 131072 CHECK(max_batch_bytes BETWEEN 1024 AND 1048576), linger_ms INTEGER NOT NULL DEFAULT 5 CHECK(linger_ms BETWEEN 0 AND 60000), partitions INTEGER NOT NULL DEFAULT 3 CHECK(partitions BETWEEN 1 AND 65535),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
CREATE TABLE "inst_sink_ext_modbus" (sink_id TEXT PRIMARY KEY,
unit_id INTEGER NOT NULL CHECK(unit_id BETWEEN 1 AND 247),
register_start INTEGER NOT NULL CHECK(register_start BETWEEN 0 AND 65535),
value_encoding TEXT NOT NULL,
quality_register_start INTEGER CHECK(quality_register_start BETWEEN 0 AND 65535),
quality_encoding TEXT NOT NULL DEFAULT 'separate_register' CHECK(quality_encoding='separate_register'),
quality_codes TEXT NOT NULL DEFAULT '{"good":0,"bad":1,"uncertain":2}' CHECK(json_valid(quality_codes) AND json_type(quality_codes)='object'),
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms BETWEEN 1 AND 30000),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
CREATE TABLE "inst_sink_ext_redis" (sink_id TEXT PRIMARY KEY,
db_index INTEGER NOT NULL DEFAULT 0 CHECK(db_index>=0),
key_prefix TEXT,
write_timeout_ms INTEGER NOT NULL DEFAULT 2000 CHECK(write_timeout_ms>0),
FOREIGN KEY(sink_id) REFERENCES inst_sink(id) ON DELETE RESTRICT);
CREATE TABLE "meta_datatype"(dtype TEXT PRIMARY KEY NOT NULL,
category TEXT NOT NULL,
bit_width INTEGER,
description TEXT NOT NULL) STRICT;
CREATE TABLE "meta_iec104_cot"(code INTEGER PRIMARY KEY NOT NULL,
name TEXT NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;
CREATE TABLE "meta_iec104_type"(name TEXT PRIMARY KEY NOT NULL,
code INTEGER NOT NULL UNIQUE,
description TEXT NOT NULL) STRICT;
CREATE TABLE "meta_protocol"(protocol TEXT PRIMARY KEY NOT NULL,
description TEXT NOT NULL) STRICT;
CREATE TABLE "meta_protocol_datatype"(protocol TEXT NOT NULL,
raw_dtype TEXT NOT NULL,
size INTEGER NOT NULL CHECK(size>0),
description TEXT NOT NULL,
PRIMARY KEY(protocol,raw_dtype),
FOREIGN KEY(protocol) REFERENCES "meta_protocol"(protocol)) STRICT;
CREATE TABLE "meta_quantity"(name TEXT PRIMARY KEY NOT NULL,
base_unit TEXT NOT NULL,
FOREIGN KEY(base_unit) REFERENCES "meta_unit"(unit) DEFERRABLE INITIALLY DEFERRED) STRICT;
CREATE TABLE "meta_unit"(unit TEXT PRIMARY KEY NOT NULL,
symbol TEXT NOT NULL,
quantity TEXT NOT NULL REFERENCES "meta_quantity"(name),
scale_to_base REAL NOT NULL,
offset_to_base REAL NOT NULL) STRICT;
CREATE TABLE "dev_farm"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)));
CREATE TABLE "dev_group" ("group" TEXT NOT NULL CHECK(length(trim("group"))>0),
description TEXT, farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT, PRIMARY KEY(farm_id,"group"));
CREATE TABLE dev_model(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
device_type TEXT NOT NULL,
point_table_name TEXT NOT NULL,
description TEXT,
FOREIGN KEY(point_table_name) REFERENCES pt_table(name) ON DELETE RESTRICT);
CREATE TABLE pt_business_point(name TEXT PRIMARY KEY NOT NULL,
dtype TEXT NOT NULL REFERENCES "meta_datatype"(dtype),
unit TEXT NOT NULL REFERENCES "meta_unit"(unit),
description TEXT) STRICT;
CREATE TABLE pt_group ("group" TEXT PRIMARY KEY NOT NULL,
description TEXT);
CREATE TABLE "pt_member"(table_name TEXT NOT NULL,
point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
PRIMARY KEY(table_name,point_name,point_set_id),
FOREIGN KEY(table_name) REFERENCES pt_table(name),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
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
CREATE TABLE "pt_point_ext_ads" (point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
symbol TEXT NOT NULL CHECK(length(trim(symbol)) > 0),
index_group INTEGER CHECK(index_group BETWEEN 0 AND 4294967295),
index_offset INTEGER CHECK(index_offset BETWEEN 0 AND 4294967295),
PRIMARY KEY(point_name, point_set_id),
FOREIGN KEY(point_name, point_set_id) REFERENCES pt_point(name, set_id),
CHECK ((index_group IS NULL) = (index_offset IS NULL))) STRICT;
CREATE TABLE "pt_point_ext_iec104"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
ca INTEGER NOT NULL CHECK(ca BETWEEN 0 AND 65535),
ioa INTEGER NOT NULL CHECK(ioa BETWEEN 0 AND 16777215),
type TEXT NOT NULL REFERENCES "meta_iec104_type"(name),
command_mode TEXT,
confirmation TEXT,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
CREATE TABLE "pt_point_ext_modbus"(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
register_type TEXT NOT NULL,
address INTEGER NOT NULL,
count INTEGER NOT NULL CHECK(count>0),
slave_id INTEGER NOT NULL,
PRIMARY KEY(point_name,point_set_id),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)) STRICT;
CREATE TABLE pt_point_group(point_name TEXT NOT NULL,
point_set_id TEXT NOT NULL,
"group" TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
PRIMARY KEY(point_name,point_set_id,"group"),
FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id) ON DELETE RESTRICT) STRICT;
CREATE TABLE "pt_set"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
name TEXT NOT NULL CHECK(length(trim(name))>0),
description TEXT) STRICT;
CREATE TABLE pt_table(name TEXT PRIMARY KEY NOT NULL,
protocol TEXT NOT NULL REFERENCES meta_protocol(protocol),
description TEXT) STRICT;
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
"max_concurrency" INTEGER NOT NULL CHECK(max_concurrency>0),
"max_pending_per_device" INTEGER NOT NULL CHECK(max_pending_per_device>0),
"max_pending_global" INTEGER NOT NULL CHECK(max_pending_global>0),
"max_batch_size" INTEGER NOT NULL CHECK(max_batch_size>0),
"max_request_id_bytes" INTEGER NOT NULL CHECK(max_request_id_bytes>0),
"sqlite_path" TEXT NOT NULL CHECK(sqlite_path IS NULL OR length(trim(sqlite_path))>0),
"max_storage_bytes" INTEGER NOT NULL CHECK(max_storage_bytes>0),
"reserved_storage_bytes" INTEGER NOT NULL CHECK(reserved_storage_bytes>=0),
"admission_stop_ratio" REAL NOT NULL CHECK(admission_stop_ratio>0),
"accept_commit_timeout_ms" INTEGER NOT NULL CHECK(accept_commit_timeout_ms>0),
"persistence_interval_ms" INTEGER NOT NULL CHECK(persistence_interval_ms>0),
"persistence_batch_size" INTEGER NOT NULL CHECK(persistence_batch_size>0),
"persistence_max_events" INTEGER NOT NULL CHECK(persistence_max_events>0),
"queue_default_ms" INTEGER NOT NULL CHECK(queue_default_ms>0),
"write_default_ms" INTEGER NOT NULL CHECK(write_default_ms>0),
"connect_ms" INTEGER NOT NULL CHECK(connect_ms>0),
"shutdown_grace_s" INTEGER NOT NULL CHECK(shutdown_grace_s>0),
CHECK(max_pending_global>=max_pending_per_device),
CHECK(reserved_storage_bytes<max_storage_bytes),
CHECK(admission_stop_ratio<=1)) STRICT;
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
CREATE TABLE serv_data_generator("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
"farm_id" TEXT NOT NULL REFERENCES dev_farm("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"output_max_inflight" INTEGER NOT NULL CHECK(output_max_inflight>0),
"output_grpc_timeout_s" REAL NOT NULL CHECK(output_grpc_timeout_s>0),
"max_points_per_batch" INTEGER NOT NULL CHECK(max_points_per_batch>0),
"replay_read_batch_size" INTEGER NOT NULL CHECK(replay_read_batch_size>0),
"diagnose_max_concurrent" INTEGER NOT NULL CHECK(diagnose_max_concurrent>0),
"diagnose_timeout_s" REAL NOT NULL CHECK(diagnose_timeout_s>0),
"diagnose_permit_wait_s" REAL NOT NULL CHECK(diagnose_permit_wait_s>0),
"metrics_enabled" INTEGER NOT NULL DEFAULT 1 CHECK(metrics_enabled IN (0,1)),
"metrics_sample_s" REAL NOT NULL CHECK(metrics_sample_s>0),
"metrics_window_s" INTEGER NOT NULL CHECK(metrics_window_s>0),
"metrics_retain_s" INTEGER NOT NULL CHECK(metrics_retain_s>0),
"metrics_max_series" INTEGER NOT NULL CHECK(metrics_max_series>0),
CHECK(metrics_retain_s>=metrics_window_s)) STRICT;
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
"metrics_window_seconds" INTEGER NOT NULL CHECK(metrics_window_seconds>0),
"metrics_collect_interval_ms" INTEGER NOT NULL CHECK(metrics_collect_interval_ms>0)) STRICT;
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
"buffer_seconds" INTEGER NOT NULL DEFAULT 60 CHECK(buffer_seconds>0),
"buffer_max_bytes" INTEGER NOT NULL CHECK(buffer_max_bytes>0),
"max_age_seconds" INTEGER NOT NULL CHECK(max_age_seconds>=buffer_seconds),
"drain_timeout_ms" INTEGER NOT NULL DEFAULT 5000 CHECK(drain_timeout_ms>0),
"replay_max_rate_per_second" INTEGER NOT NULL CHECK(replay_max_rate_per_second>0),
"replay_starvation_alarm_seconds" INTEGER NOT NULL CHECK(replay_starvation_alarm_seconds>0),
"metrics_compute_interval_ms" INTEGER NOT NULL CHECK(metrics_compute_interval_ms>0),
"metrics_window_ms" INTEGER NOT NULL CHECK(metrics_window_ms>0),
"supported_window_ms" TEXT NOT NULL CHECK(CASE WHEN json_valid(supported_window_ms) THEN json_type(supported_window_ms)='array' AND json_array_length(supported_window_ms)>0 ELSE 0 END),
"max_time_buckets" INTEGER NOT NULL CHECK(max_time_buckets>0),
"overrun_policy" TEXT NOT NULL CHECK(overrun_policy IN ('skip')),
"config_apply_timeout_ms" INTEGER NOT NULL CHECK(config_apply_timeout_ms>0),
"shutdown_grace_s" INTEGER NOT NULL CHECK(shutdown_grace_s>0),
"pull_max_messages" INTEGER NOT NULL DEFAULT 1024 CHECK(pull_max_messages BETWEEN 1 AND 4096),
"pull_max_bytes" INTEGER NOT NULL DEFAULT 16777216 CHECK(pull_max_bytes BETWEEN 1024 AND 67108864),
"pull_max_wait_ms" INTEGER NOT NULL DEFAULT 100 CHECK(pull_max_wait_ms BETWEEN 1 AND 1000),
CHECK(max_inflight_per_sink<=max_inflight_global),
CHECK(retry_max_ms>=retry_base_ms),
CHECK(watchdog_interval_ms BETWEEN 500 AND 60000),
CHECK(max_event_records<=10000),
CHECK(max_samples_per_batch<=10000),
CHECK(max_batch_bytes<=16777216)) STRICT;
CREATE TABLE "serv_storage"("id" TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
"name" TEXT NOT NULL CHECK(name IS NULL OR length(trim(name))>0),
"configuration_id" TEXT NOT NULL REFERENCES serv_configuration("id") ON DELETE RESTRICT ON UPDATE RESTRICT,
"hostname" TEXT NOT NULL CHECK(length(trim(hostname))>0),
"port" INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
"bind_host" TEXT NOT NULL CHECK(bind_host IS NULL OR length(trim(bind_host))>0),
"enabled" INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
"description" TEXT CHECK(description IS NULL OR length(trim(description))>0),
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
CREATE TABLE serv_storage_farm (
            storage_id TEXT NOT NULL REFERENCES serv_storage(id) ON DELETE RESTRICT,
            farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
            PRIMARY KEY(storage_id,farm_id)) STRICT;
CREATE TABLE serv_energy_manager (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 configuration_id TEXT NOT NULL REFERENCES serv_configuration(id) ON DELETE RESTRICT,
 farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
 hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
 bind_host TEXT NOT NULL CHECK(length(trim(bind_host))>0),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
 redis_endpoint TEXT NOT NULL CHECK(length(trim(redis_endpoint))>0),
 commander_endpoint TEXT NOT NULL CHECK(length(trim(commander_endpoint))>0),
 t_config_rpc_s REAL NOT NULL CHECK(t_config_rpc_s>0),
 control_period_s REAL NOT NULL CHECK(control_period_s>0),
 t_rpc_s REAL NOT NULL CHECK(t_rpc_s>0),
 query_period_s REAL NOT NULL CHECK(query_period_s>0),
 batch_size INTEGER NOT NULL CHECK(batch_size>0),
 stream_buffer_size INTEGER NOT NULL CHECK(stream_buffer_size>0),
 max_subscriptions INTEGER NOT NULL CHECK(max_subscriptions>0),
 startup_control_policy BLOB NOT NULL
) STRICT;
CREATE TABLE serv_energy_manager_mode (
 service_id TEXT NOT NULL REFERENCES serv_energy_manager(id) ON DELETE CASCADE,
 control_mode TEXT NOT NULL CHECK(control_mode IN ('AGC','AVC','PFR','INR','PVR')),
 options BLOB NOT NULL CHECK(length(options)>0),
 PRIMARY KEY(service_id,control_mode)
) STRICT;
CREATE TABLE serv_energy_manager_policy (
 service_id TEXT NOT NULL,
 control_mode TEXT NOT NULL,
 channel TEXT NOT NULL CHECK(channel IN ('P','Q')),
 direction TEXT NOT NULL CHECK(direction IN ('UP','DOWN')),
 options BLOB NOT NULL CHECK(length(options)>0),
 PRIMARY KEY(service_id,control_mode,channel,direction),
 FOREIGN KEY(service_id,control_mode) REFERENCES serv_energy_manager_mode(service_id,control_mode) ON DELETE CASCADE
) STRICT;
CREATE TABLE serv_energy_manager_device (
 service_id TEXT NOT NULL REFERENCES serv_energy_manager(id) ON DELETE CASCADE,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 options BLOB NOT NULL CHECK(length(options)>0),
 PRIMARY KEY(service_id,device_id)
) STRICT;
CREATE TABLE serv_energy_manager_point (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 service_id TEXT NOT NULL REFERENCES serv_energy_manager(id) ON DELETE CASCADE,
 scope TEXT NOT NULL CHECK(scope IN ('FARM','DEVICE')),
 device_id TEXT REFERENCES inst_device(id) ON DELETE RESTRICT,
 point_role TEXT NOT NULL CHECK(length(trim(point_role))>0),
 channel TEXT NOT NULL CHECK(channel IN ('P','Q','BOTH')),
 options BLOB NOT NULL CHECK(length(options)>0),
 CHECK((scope='FARM' AND device_id IS NULL) OR (scope='DEVICE' AND device_id IS NOT NULL))
) STRICT;
CREATE UNIQUE INDEX ux_energy_manager_point_scope_role
 ON serv_energy_manager_point(service_id,scope,COALESCE(device_id,''),point_role,channel);
CREATE TABLE "task_commander" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 commander_id TEXT NOT NULL REFERENCES serv_commander(id) ON DELETE RESTRICT,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 control_points TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(control_points) AND json_type(control_points)='object'),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(commander_id,device_id)
 ) STRICT;
CREATE TABLE "task_data_generator" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 generator_id TEXT NOT NULL REFERENCES serv_data_generator(id) ON DELETE RESTRICT,
 scenario TEXT NOT NULL CHECK(json_valid(scenario) AND json_type(scenario)='object'),
 model_parameters TEXT NOT NULL CHECK(json_valid(model_parameters) AND json_type(model_parameters)='object'),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(generator_id,scenario)
 ) STRICT;
CREATE TABLE "task_gateway" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 gateway_id TEXT NOT NULL REFERENCES serv_gateway(id) ON DELETE RESTRICT,
 device_id TEXT NOT NULL REFERENCES inst_device(id) ON DELETE RESTRICT,
 listen_host TEXT NOT NULL CHECK(length(trim(listen_host))>0),
 listen_port INTEGER NOT NULL CHECK(listen_port BETWEEN 1 AND 65535),
 control TEXT NOT NULL CHECK(json_valid(control) AND json_type(control)='object'),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 UNIQUE(gateway_id,device_id), UNIQUE(gateway_id,listen_host,listen_port)
 ) STRICT;
CREATE TABLE serv_energy_evaluator (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 configuration_id TEXT NOT NULL REFERENCES serv_configuration(id),
 farm_id TEXT NOT NULL UNIQUE REFERENCES dev_farm(id),
 hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
 bind_host TEXT NOT NULL CHECK(length(trim(bind_host))>0),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
 options BLOB NOT NULL CHECK(length(options)>0)
) STRICT;
CREATE TABLE serv_evaluation_basis (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 farm_id TEXT NOT NULL REFERENCES dev_farm(id),
 document_key TEXT NOT NULL CHECK(length(trim(document_key))>0),
 version TEXT NOT NULL CHECK(length(trim(version))>0),
 effective_from_ms INTEGER NOT NULL,
 effective_to_ms INTEGER CHECK(effective_to_ms>effective_from_ms),
 options BLOB NOT NULL CHECK(length(options)>0),
 UNIQUE(farm_id,document_key,version)
) STRICT;
CREATE TABLE serv_evaluation_rule (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 basis_id TEXT NOT NULL REFERENCES serv_evaluation_basis(id),
 clause_id TEXT NOT NULL CHECK(length(trim(clause_id))>0),
 algorithm_id TEXT NOT NULL CHECK(length(trim(algorithm_id))>0),
 options BLOB NOT NULL CHECK(length(options)>0)
) STRICT;
CREATE TABLE task_evaluation (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 service_id TEXT NOT NULL REFERENCES serv_energy_evaluator(id),
 rule_id TEXT NOT NULL REFERENCES serv_evaluation_rule(id),
 kafka_delivery_id TEXT NOT NULL REFERENCES task_delivery(id),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
 start_on_boot INTEGER NOT NULL DEFAULT 0 CHECK(start_on_boot IN (0,1)),
 options BLOB NOT NULL CHECK(length(options)>0),
 CHECK(start_on_boot<=enabled)
) STRICT;
CREATE TABLE serv_energy_trial (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 service_id TEXT NOT NULL REFERENCES serv_energy_manager(id),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
 options BLOB NOT NULL CHECK(length(options)>0)
) STRICT;
CREATE TABLE inst_server (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(id) BETWEEN 1 AND 63),
 address TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(trim(address)) BETWEEN 1 AND 253),
 managed INTEGER NOT NULL DEFAULT 0 CHECK(managed IN (0,1)),
 UNIQUE(id, managed)
) STRICT;
CREATE TABLE inst_server_farm (
 server_id TEXT NOT NULL REFERENCES inst_server(id) ON DELETE RESTRICT,
 farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,
 PRIMARY KEY(server_id, farm_id)
) STRICT;
CREATE TABLE inst_infrastructure (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(id) BETWEEN 1 AND 63),
 server_id TEXT NOT NULL REFERENCES inst_server(id) ON DELETE RESTRICT,
 kind TEXT NOT NULL CHECK(kind IN ('nats','kafka','redis','tdengine')),
 port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 managed INTEGER NOT NULL DEFAULT 0 CHECK(managed IN (0,1)),
 alias TEXT CHECK(alias IS NULL OR (managed=1 AND length(trim(alias)) BETWEEN 1 AND 253)),
 requires_control INTEGER GENERATED ALWAYS AS (CASE WHEN managed=1 THEN 1 END) VIRTUAL,
 FOREIGN KEY(server_id,requires_control) REFERENCES inst_server(id,managed),
 UNIQUE(server_id,port)
) STRICT;
CREATE TABLE inst_dependency (
 infrastructure_id TEXT NOT NULL REFERENCES inst_infrastructure(id) ON DELETE RESTRICT,
 broker_id TEXT UNIQUE REFERENCES inst_broker(id) ON DELETE CASCADE,
 sink_id TEXT UNIQUE REFERENCES inst_sink(id) ON DELETE CASCADE,
 storage_id TEXT UNIQUE REFERENCES serv_storage(id) ON DELETE CASCADE,
 CHECK((broker_id IS NOT NULL)+(sink_id IS NOT NULL)+(storage_id IS NOT NULL)=1)
) STRICT;
CREATE VIEW infrastructure_endpoint AS
 SELECT i.id,i.kind,COALESCE(i.alias,s.address) AS host,i.port
 FROM inst_infrastructure i JOIN inst_server s ON s.id=i.server_id;
CREATE TRIGGER dependency_connect AFTER INSERT ON inst_dependency BEGIN
 SELECT CASE WHEN (SELECT kind FROM inst_infrastructure WHERE id=NEW.infrastructure_id)
  IS NOT (CASE WHEN NEW.broker_id IS NOT NULL THEN 'nats'
   WHEN NEW.storage_id IS NOT NULL THEN 'tdengine'
   ELSE (SELECT target_type FROM inst_sink WHERE id=NEW.sink_id) END)
  THEN RAISE(ABORT,'incompatible infrastructure') END;
 UPDATE inst_broker SET (hostname,port)=(SELECT host,port FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE id=NEW.broker_id;
 UPDATE inst_sink SET (hostname,ip,port)=(SELECT host,NULL,port FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE id=NEW.sink_id;
 UPDATE inst_sink_ext_kafka SET bootstrap_servers=(SELECT json_array(host||':'||port) FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE sink_id=NEW.sink_id;
 UPDATE serv_storage SET (tdengine_hostname,tdengine_ip,tdengine_port)=(SELECT host,NULL,port FROM infrastructure_endpoint WHERE id=NEW.infrastructure_id) WHERE id=NEW.storage_id;
END;
CREATE TRIGGER dependency_rebind BEFORE UPDATE ON inst_dependency BEGIN
 SELECT RAISE(ABORT,'replace dependency binding');
END;
CREATE TRIGGER infrastructure_bound BEFORE UPDATE OF server_id,kind,port,alias ON inst_infrastructure
 WHEN EXISTS(SELECT 1 FROM inst_dependency WHERE infrastructure_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'infrastructure is bound'); END;
CREATE TRIGGER server_bound BEFORE UPDATE OF address ON inst_server
 WHEN EXISTS(SELECT 1 FROM inst_infrastructure WHERE server_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'server has infrastructure'); END;
CREATE VIEW infrastructure_conflict AS
 SELECT d.infrastructure_id FROM inst_dependency d
 LEFT JOIN infrastructure_endpoint e ON e.id=d.infrastructure_id
 LEFT JOIN inst_broker b ON b.id=d.broker_id
 LEFT JOIN inst_sink s ON s.id=d.sink_id
 LEFT JOIN inst_sink_ext_kafka k ON k.sink_id=d.sink_id
 LEFT JOIN serv_storage t ON t.id=d.storage_id
 WHERE e.id IS NULL
 OR (d.broker_id IS NOT NULL AND (e.kind IS NOT 'nats' OR b.hostname IS NOT e.host OR b.port IS NOT e.port))
 OR (d.sink_id IS NOT NULL AND (s.target_type IS NOT e.kind OR s.hostname IS NOT e.host OR s.ip IS NOT NULL OR s.port IS NOT e.port
   OR (e.kind='kafka' AND json(k.bootstrap_servers) IS NOT json_array(e.host||':'||e.port))))
 OR (d.storage_id IS NOT NULL AND (e.kind IS NOT 'tdengine' OR t.tdengine_hostname IS NOT e.host OR t.tdengine_ip IS NOT NULL OR t.tdengine_port IS NOT e.port));
CREATE TABLE serv_domain_policy(
 id TEXT PRIMARY KEY CHECK(length(trim(id))>0),
 farm_id TEXT NOT NULL REFERENCES dev_farm(id),
 scope TEXT NOT NULL CHECK(scope IN ('farm','model','device')),
 object_id TEXT NOT NULL CHECK(length(trim(object_id))>0),
 kind TEXT NOT NULL CHECK(kind IN ('alarm','state','parameter','curve','signal','quality','operation','recording','resource','binding')),
 name TEXT NOT NULL CHECK(length(trim(name))>0),
 revision INTEGER NOT NULL CHECK(revision BETWEEN 1 AND 4294967295),
 from_ms INTEGER NOT NULL, to_ms INTEGER CHECK(to_ms>from_ms),
 enabled INTEGER NOT NULL CHECK(enabled IN(0,1)),
 payload BLOB NOT NULL CHECK(length(payload) BETWEEN 1 AND 1048576),
 UNIQUE(farm_id,scope,object_id,kind,name,revision)
) STRICT;
CREATE INDEX policy_active ON serv_domain_policy(farm_id,kind,enabled,from_ms,to_ms);
CREATE VIEW dev_farm_view AS
            SELECT f.id AS farm_id, f.name AS farm_name, f.enabled,
            count(d.id) AS device_count,
            count(CASE WHEN d.enabled=1 THEN 1 END) AS enabled_device_count
            FROM dev_farm f LEFT JOIN inst_device d ON d.farm_id=f.id
            GROUP BY f.id;
CREATE VIEW inst_sink_view AS SELECT s.id AS sink_id,s.target_type,s.hostname,s.ip,s.port,s.enabled,k.bootstrap_servers,k.topic,k.acks,k.enable_idempotence,k.write_timeout_ms AS kafka_write_timeout_ms,k.batch,k.max_batch_bytes,k.linger_ms,k.partitions,k.business_duplicate_policy,k.dedup_identity_fields,r.db_index,r.key_prefix,r.write_timeout_ms AS redis_write_timeout_ms,g.gateway_id,g.write_timeout_ms AS gateway_write_timeout_ms,g.lease_ms,g.max_batch_size,b.unit_id,b.register_start,b.value_encoding,b.quality_register_start,b.quality_encoding,b.quality_codes,b.write_timeout_ms AS modbus_write_timeout_ms,s.description FROM inst_sink s LEFT JOIN inst_sink_ext_kafka k ON k.sink_id=s.id AND s.target_type='kafka' LEFT JOIN inst_sink_ext_redis r ON r.sink_id=s.id AND s.target_type='redis' LEFT JOIN inst_sink_ext_gateway g ON g.sink_id=s.id AND s.target_type='gateway' LEFT JOIN inst_sink_ext_modbus b ON b.sink_id=s.id AND s.target_type='modbus_tcp';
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
CREATE VIEW serv_commander_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_commander s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_configuration_view AS SELECT s.* FROM serv_configuration s;
CREATE VIEW serv_data_generator_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_data_generator s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_gateway_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_gateway s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_sink_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_sink s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_storage_farm_view AS
            SELECT sf.storage_id,sf.farm_id,f.name AS farm_name,
            f.enabled AS farm_enabled, s.enabled AS storage_enabled,
            (f.enabled=1 AND s.enabled=1) AS accept_new_data
            FROM serv_storage_farm sf
            JOIN dev_farm f ON f.id=sf.farm_id
            JOIN serv_storage s ON s.id=sf.storage_id;
CREATE VIEW serv_storage_view AS SELECT s.* FROM serv_storage s;
CREATE VIEW task_commander_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1 AND d.enabled=1) AS effective_enabled
            FROM task_commander t JOIN serv_commander s ON s.id=t.commander_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_device d ON d.id=t.device_id;
CREATE VIEW task_data_generator_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled
            FROM task_data_generator t JOIN serv_data_generator s ON s.id=t.generator_id
            JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW task_gateway_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            d.protocol AS device_protocol FROM task_gateway t
            JOIN serv_gateway s ON s.id=t.gateway_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_device d ON d.id=t.device_id;
CREATE VIEW serv_energy_manager_view AS
 SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
 (s.enabled=1 AND f.enabled=1) AS effective_enabled
 FROM serv_energy_manager s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW serv_energy_manager_mode_view AS SELECT m.*,s.farm_id
 FROM serv_energy_manager_mode m JOIN serv_energy_manager s ON s.id=m.service_id;
CREATE VIEW serv_energy_manager_policy_view AS SELECT p.*,s.farm_id
 FROM serv_energy_manager_policy p JOIN serv_energy_manager s ON s.id=p.service_id;
CREATE VIEW serv_energy_manager_device_view AS SELECT d.*,s.farm_id
 FROM serv_energy_manager_device d JOIN serv_energy_manager s ON s.id=d.service_id;
CREATE VIEW serv_energy_manager_point_view AS SELECT p.*,s.farm_id
 FROM serv_energy_manager_point p JOIN serv_energy_manager s ON s.id=p.service_id;
CREATE VIEW serv_energy_evaluator_view AS SELECT * FROM serv_energy_evaluator;
CREATE VIEW serv_evaluation_basis_view AS SELECT * FROM serv_evaluation_basis;
CREATE VIEW serv_evaluation_rule_view AS SELECT * FROM serv_evaluation_rule;
CREATE VIEW task_evaluation_view AS SELECT * FROM task_evaluation;
CREATE VIEW serv_domain_policy_view AS SELECT * FROM serv_domain_policy;
CREATE VIEW serv_energy_trial_view AS SELECT * FROM serv_energy_trial;
CREATE TRIGGER dev_model_update_guard BEFORE UPDATE OF point_table_name ON dev_model
 WHEN EXISTS(SELECT 1 FROM inst_device WHERE model_id=OLD.id)
 BEGIN SELECT RAISE(ABORT,'model referenced by device'); END;
CREATE TRIGGER inst_dev_ext_ads_insert_guard BEFORE INSERT ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_ads_update_guard BEFORE UPDATE ON "inst_dev_ext_ads"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='ads')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_iec104_insert_guard BEFORE INSERT ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_iec104_update_guard BEFORE UPDATE ON "inst_dev_ext_iec104"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='iec104')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_modbus_insert_guard BEFORE INSERT ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_dev_ext_modbus_update_guard BEFORE UPDATE ON "inst_dev_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_device WHERE id=NEW.device_id AND protocol='modbus')
         THEN RAISE(ABORT,'connection extension protocol mismatch') END; END;
CREATE TRIGGER inst_sink_ext_gateway_insert_guard BEFORE INSERT ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_gateway_update_guard BEFORE UPDATE ON "inst_sink_ext_gateway"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='gateway')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_kafka_insert_guard BEFORE INSERT ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_kafka_update_guard BEFORE UPDATE ON "inst_sink_ext_kafka"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='kafka')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_modbus_insert_guard BEFORE INSERT ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_modbus_update_guard BEFORE UPDATE ON "inst_sink_ext_modbus"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='modbus_tcp')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_redis_insert_guard BEFORE INSERT ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_ext_redis_update_guard BEFORE UPDATE ON "inst_sink_ext_redis"
         BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM inst_sink WHERE id=NEW.sink_id AND target_type='redis')
         THEN RAISE(ABORT,'sink extension target_type mismatch') END; END;
CREATE TRIGGER inst_sink_kind_guard BEFORE UPDATE OF target_type ON inst_sink
 WHEN NEW.target_type!=OLD.target_type
 BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM "inst_sink_ext_kafka" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_redis" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_gateway" WHERE sink_id=OLD.id) OR
 EXISTS(SELECT 1 FROM "inst_sink_ext_modbus" WHERE sink_id=OLD.id)
 THEN RAISE(ABORT,'sink extension exists') END; END;
CREATE TRIGGER meta_protocol_dtype_guard BEFORE UPDATE ON "meta_protocol_datatype" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE protocol=OLD.protocol AND raw_dtype=OLD.raw_dtype) THEN RAISE(ABORT,'referenced protocol dtype') END;END;
CREATE TRIGGER meta_unit_update_guard BEFORE UPDATE OF quantity,symbol,scale_to_base,offset_to_base,unit ON "meta_unit" BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE raw_unit=OLD.unit) OR EXISTS(SELECT 1 FROM pt_business_point WHERE unit=OLD.unit) OR EXISTS(SELECT 1 FROM "meta_quantity" WHERE base_unit=OLD.unit) THEN RAISE(ABORT,'referenced Unit') END;END;
CREATE TRIGGER pt_business_point_update_guard BEFORE UPDATE OF dtype,unit,name ON pt_business_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_point WHERE business_point_name=OLD.name) THEN RAISE(ABORT,'referenced BusinessPoint') END;END;
CREATE TRIGGER pt_member_ads_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='ads' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_ads" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing ADS extension'); END;
CREATE TRIGGER pt_member_extension_update_guard BEFORE UPDATE ON pt_member BEGIN SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_point p WHERE p.name=NEW.point_name AND p.set_id=NEW.point_set_id AND ((p.protocol='ads' AND EXISTS(SELECT 1 FROM "pt_point_ext_ads" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='modbus' AND EXISTS(SELECT 1 FROM "pt_point_ext_modbus" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)) OR (p.protocol='iec104' AND EXISTS(SELECT 1 FROM "pt_point_ext_iec104" a WHERE a.point_name=p.name AND a.point_set_id=p.set_id)))) THEN RAISE(ABORT,'missing protocol extension') END; END;
CREATE TRIGGER pt_member_iec_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='iec104' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_iec104" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing IEC104 extension'); END;
CREATE TRIGGER pt_member_insert_guard BEFORE INSERT ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name) THEN RAISE(ABORT,'duplicate business point in table') END;
END;
CREATE TRIGGER pt_member_modbus_guard BEFORE INSERT ON pt_member WHEN (SELECT protocol FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id)='modbus' AND NOT EXISTS(SELECT 1 FROM "pt_point_ext_modbus" WHERE point_name=NEW.point_name AND point_set_id=NEW.point_set_id) BEGIN SELECT RAISE(ABORT,'missing Modbus extension'); END;
CREATE TRIGGER pt_member_update_guard BEFORE UPDATE ON pt_member BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM pt_table t JOIN pt_point p ON p.name=NEW.point_name AND p.set_id=NEW.point_set_id WHERE t.name=NEW.table_name AND t.protocol=p.protocol) THEN RAISE(ABORT,'protocol mismatch') END;
 SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member m JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id JOIN pt_point n ON n.name=NEW.point_name AND n.set_id=NEW.point_set_id WHERE m.table_name=NEW.table_name AND p.business_point_name=n.business_point_name AND m.rowid<>OLD.rowid) THEN RAISE(ABORT,'duplicate business point in table') END;
END;
CREATE TRIGGER pt_point_delete_guard BEFORE DELETE ON pt_point BEGIN SELECT CASE WHEN EXISTS(SELECT 1 FROM pt_member WHERE point_name=OLD.name AND point_set_id=OLD.set_id) THEN RAISE(ABORT,'referenced Point') END;END;
CREATE TRIGGER pt_point_ext_ads_guard BEFORE INSERT ON "pt_point_ext_ads" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong ADS protocol');END;
CREATE TRIGGER pt_point_ext_ads_protect_delete BEFORE DELETE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_ads_protect_update BEFORE UPDATE ON "pt_point_ext_ads"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_ads_update_protocol_guard BEFORE UPDATE ON pt_point_ext_ads WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='ads') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
CREATE TRIGGER pt_point_ext_iec104_guard BEFORE INSERT ON "pt_point_ext_iec104" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong IEC104 protocol');END;
CREATE TRIGGER pt_point_ext_iec104_protect_delete BEFORE DELETE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_iec104_protect_update BEFORE UPDATE ON "pt_point_ext_iec104"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_iec104_update_protocol_guard BEFORE UPDATE ON pt_point_ext_iec104 WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='iec104') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
CREATE TRIGGER pt_point_ext_modbus_guard BEFORE INSERT ON "pt_point_ext_modbus" WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong Modbus protocol');END;
CREATE TRIGGER pt_point_ext_modbus_protect_delete BEFORE DELETE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_modbus_protect_update BEFORE UPDATE ON "pt_point_ext_modbus"
  WHEN EXISTS(SELECT 1 FROM pt_member m WHERE m.point_name=OLD.point_name AND m.point_set_id=OLD.point_set_id)
  BEGIN SELECT RAISE(ABORT,'extension of active member cannot be changed');END;
CREATE TRIGGER pt_point_ext_modbus_update_protocol_guard BEFORE UPDATE ON pt_point_ext_modbus WHEN NOT EXISTS(SELECT 1 FROM pt_point WHERE name=NEW.point_name AND set_id=NEW.point_set_id AND protocol='modbus') BEGIN SELECT RAISE(ABORT,'wrong extension protocol'); END;
CREATE TRIGGER pt_point_update_guard BEFORE UPDATE OF name,set_id,protocol,raw_dtype,business_point_name,raw_unit,scale,offset,description ON pt_point BEGIN SELECT RAISE(ABORT,'Point immutable'); END;
CREATE TRIGGER pt_table_protocol_guard BEFORE UPDATE OF protocol ON pt_table WHEN NEW.protocol<>OLD.protocol AND (EXISTS(SELECT 1 FROM pt_member WHERE table_name=OLD.name) OR EXISTS(SELECT 1 FROM dev_model WHERE point_table_name=OLD.name)) BEGIN SELECT RAISE(ABORT,'referenced PointTable protocol'); END;
CREATE TRIGGER serv_storage_type_mapping_insert_guard BEFORE INSERT ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;
CREATE TRIGGER serv_storage_type_mapping_update_guard BEFORE UPDATE ON serv_storage
WHEN EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.type!='text' OR NOT EXISTS(SELECT 1 FROM meta_datatype m WHERE m.dtype=j.key)) OR EXISTS(SELECT 1 FROM meta_datatype m WHERE NOT EXISTS(SELECT 1 FROM json_each(NEW.type_mapping) j WHERE j.key=m.dtype)) OR (SELECT count(*) FROM json_each(NEW.type_mapping))!=(SELECT count(DISTINCT key) FROM json_each(NEW.type_mapping))
BEGIN SELECT RAISE(ABORT, 'serv_storage: type_mapping'); END;
CREATE TRIGGER task_commander_scope_insert
                BEFORE INSERT ON task_commander BEGIN
                SELECT RAISE(ABORT,'commander/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_commander c
                JOIN inst_device d ON d.id=NEW.device_id AND d.farm_id=c.farm_id
                WHERE c.id=NEW.commander_id AND d.id=NEW.device_id);
                END;
CREATE TRIGGER task_commander_scope_update
                BEFORE UPDATE ON task_commander BEGIN
                SELECT RAISE(ABORT,'commander/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_commander c
                JOIN inst_device d ON d.id=NEW.device_id AND d.farm_id=c.farm_id
                WHERE c.id=NEW.commander_id AND d.id=NEW.device_id);
                END;
CREATE TRIGGER task_data_generator_scope_insert
                BEFORE INSERT ON task_data_generator BEGIN
                SELECT RAISE(ABORT,'scenario id must be task id')
                WHERE json_type(NEW.scenario,'$.id') IS NOT NULL;
                END;
CREATE TRIGGER task_data_generator_scope_update
                BEFORE UPDATE ON task_data_generator BEGIN
                SELECT RAISE(ABORT,'scenario id must be task id')
                WHERE json_type(NEW.scenario,'$.id') IS NOT NULL;
                END;
CREATE TRIGGER task_gateway_scope_insert
                BEFORE INSERT ON task_gateway BEGIN
                SELECT RAISE(ABORT,'gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_gateway g JOIN inst_device d ON g.farm_id=d.farm_id
                WHERE g.id=NEW.gateway_id AND d.id=NEW.device_id);
                END;
CREATE TRIGGER task_gateway_scope_update
                BEFORE UPDATE ON task_gateway BEGIN
                SELECT RAISE(ABORT,'gateway/device farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_gateway g JOIN inst_device d ON g.farm_id=d.farm_id
                WHERE g.id=NEW.gateway_id AND d.id=NEW.device_id);
                END;
CREATE TABLE "task_collector" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL,
 point_group TEXT NOT NULL REFERENCES pt_group("group") ON DELETE RESTRICT,
 interval_ms INTEGER NOT NULL CHECK(interval_ms>0),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 model_id TEXT NOT NULL REFERENCES dev_model(id), point_snapshot BLOB NOT NULL, retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN(0,1) AND retired+enabled<=1)
) STRICT;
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
"max_staleness_ms" INTEGER CHECK(max_staleness_ms>0),
"max_samples_per_batch" INTEGER NOT NULL CHECK(max_samples_per_batch>0),
"max_batch_bytes" INTEGER NOT NULL CHECK(max_batch_bytes>0),
"queue_capacity" INTEGER NOT NULL CHECK(queue_capacity>0),
"reliable_period_s" INTEGER NOT NULL DEFAULT 1 CHECK(reliable_period_s>0),
"reliable_buffer_minutes" INTEGER NOT NULL DEFAULT 15 CHECK(reliable_buffer_minutes>0),
"max_inflight_messages" INTEGER NOT NULL DEFAULT 512 CHECK(max_inflight_messages>0),
"max_inflight_bytes" INTEGER NOT NULL DEFAULT 16777216 CHECK(max_inflight_bytes>0),
"puback_timeout_s" INTEGER NOT NULL DEFAULT 2 CHECK(puback_timeout_s>0),
"send_slice_frames" INTEGER NOT NULL DEFAULT 32 CHECK(send_slice_frames>0),
"ack_slice_count" INTEGER NOT NULL DEFAULT 64 CHECK(ack_slice_count>0),
"slice_us" INTEGER NOT NULL DEFAULT 1000 CHECK(slice_us>0),
"redis_connection_ratio" REAL NOT NULL DEFAULT 0.5 CHECK(redis_connection_ratio BETWEEN 0 AND 1),
"redis_inflight_requests" INTEGER NOT NULL DEFAULT 256 CHECK(redis_inflight_requests>0),
"redis_inflight_bytes" INTEGER NOT NULL DEFAULT 8388608 CHECK(redis_inflight_bytes>0),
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
"metrics_pending_capacity" INTEGER NOT NULL CHECK(metrics_pending_capacity>0)) STRICT;
CREATE VIEW serv_collector_view AS
                SELECT s.*, f.name AS farm_name, f.enabled AS farm_enabled,
                  (s.enabled=1 AND f.enabled=1) AS effective_enabled
                FROM serv_collector s JOIN dev_farm f ON f.id=s.farm_id;
CREATE VIEW task_collector_view AS
            SELECT t.*,c.farm_id,f.name AS farm_name,f.enabled AS farm_enabled,
            c.enabled AS service_enabled,
            (f.enabled=1 AND c.enabled=1 AND t.enabled=1) AS effective_enabled
            FROM task_collector t JOIN serv_collector c ON c.id=t.collector_id
            JOIN dev_farm f ON f.id=c.farm_id;
CREATE VIEW task_delivery_view AS
            SELECT t.*,s.farm_id,f.enabled AS farm_enabled,
            s.enabled AS service_enabled,
            (f.enabled=1 AND s.enabled=1 AND t.enabled=1) AS effective_enabled,
            k.target_type FROM task_delivery t
            JOIN serv_sink s ON s.id=t.sink_service_id
            JOIN dev_farm f ON f.id=s.farm_id
            JOIN inst_sink k ON k.id=t.sink_id;
CREATE TRIGGER task_collector_scope_insert
                BEFORE INSERT ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;
CREATE TRIGGER task_collector_scope_update
                BEFORE UPDATE ON task_collector BEGIN
                SELECT RAISE(ABORT,'collector/device group farm mismatch')
                WHERE NOT EXISTS(SELECT 1 FROM serv_collector c JOIN dev_group g
                ON c.farm_id=g.farm_id WHERE c.id=NEW.collector_id AND g."group"=NEW.device_group);
                END;
CREATE TRIGGER task_collector_immutable BEFORE UPDATE OF id,collector_id,device_group,point_group,interval_ms,model_id,point_snapshot ON task_collector BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_collector_retain BEFORE DELETE ON task_collector BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_collector_retired BEFORE UPDATE ON task_collector WHEN OLD.retired=1 BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TABLE "inst_device"(id TEXT PRIMARY KEY NOT NULL,
name TEXT NOT NULL,
model_id TEXT NOT NULL REFERENCES dev_model(id) ON DELETE RESTRICT,
farm_id TEXT NOT NULL REFERENCES dev_farm(id) ON DELETE RESTRICT,

protocol TEXT NOT NULL REFERENCES "meta_protocol"(protocol) ON DELETE RESTRICT,
ip TEXT NOT NULL CHECK(length(trim(ip))>0),
port INTEGER NOT NULL CHECK(typeof(port)='integer' AND port BETWEEN 1 AND 65535),
enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
description TEXT,
UNIQUE(farm_id,id));
CREATE TABLE "task_delivery" (
 id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
 sink_service_id TEXT NOT NULL REFERENCES serv_sink(id) ON DELETE RESTRICT,
 collector_id TEXT NOT NULL REFERENCES serv_collector(id) ON DELETE RESTRICT,
 device_group TEXT NOT NULL,
 point_group TEXT REFERENCES pt_group("group") ON DELETE RESTRICT,
 sink_id TEXT NOT NULL REFERENCES inst_sink(id) ON DELETE RESTRICT,
 data_level TEXT NOT NULL CHECK(data_level IN ('raw','protocol','business')),
 delivery_mode TEXT NOT NULL CHECK(delivery_mode IN ('realtime','reliable')),
 policy TEXT CHECK(policy IN('periodic','on_change','change_with_heartbeat')),
 heartbeat_ms INTEGER CHECK(heartbeat_ms>0), sampling_multiplier INTEGER NOT NULL DEFAULT 1 CHECK(sampling_multiplier BETWEEN 1 AND 2147483647),
 absolute_threshold REAL CHECK(absolute_threshold>=0),
 relative_threshold REAL CHECK(relative_threshold>=0),
 max_age_ms INTEGER CHECK(max_age_ms>0),
 retry_base_ms INTEGER CHECK(retry_base_ms>0),
 retry_max_ms INTEGER CHECK(retry_max_ms>=retry_base_ms),
 dead_letter_subject TEXT,
 target_mappings TEXT CHECK(target_mappings IS NULL OR (json_valid(target_mappings) AND json_type(target_mappings)='array')),
 enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 description TEXT,
 collector_task_id TEXT NOT NULL REFERENCES task_collector(id), retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN(0,1) AND retired+enabled<=1), CHECK(enabled=0 OR (point_group IS NOT NULL AND point_group!='unclassified')),
 CHECK((delivery_mode='realtime' AND policy IS NOT NULL AND ((policy='change_with_heartbeat')=(heartbeat_ms IS NOT NULL))) OR (delivery_mode='reliable' AND policy IS NULL AND heartbeat_ms IS NULL)),
 CHECK((delivery_mode='realtime' AND retry_base_ms IS NULL AND retry_max_ms IS NULL) OR delivery_mode='reliable')
) STRICT;
CREATE TRIGGER task_delivery_scope_insert
                BEFORE INSERT ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND EXISTS(SELECT 1 FROM task_collector a WHERE a.id=NEW.collector_task_id AND a.collector_id=c.id AND a.device_group=NEW.device_group)
                  AND s.broker_id=c.broker_id);
                END;
CREATE TRIGGER task_delivery_scope_update
                BEFORE UPDATE ON task_delivery BEGIN
                SELECT RAISE(ABORT,'delivery farm mismatch') WHERE NOT EXISTS(
                SELECT 1 FROM serv_sink s JOIN serv_collector c ON c.farm_id=s.farm_id
                JOIN dev_group g ON g.farm_id=s.farm_id
                WHERE s.id=NEW.sink_service_id AND c.id=NEW.collector_id
                  AND g."group"=NEW.device_group AND EXISTS(SELECT 1 FROM task_collector a WHERE a.id=NEW.collector_task_id AND a.collector_id=c.id AND a.device_group=NEW.device_group)
                  AND s.broker_id=c.broker_id);
                END;
CREATE TRIGGER task_delivery_immutable BEFORE UPDATE OF id,sink_service_id,collector_id,device_group,point_group,sink_id,data_level,delivery_mode,policy,heartbeat_ms,sampling_multiplier,absolute_threshold,relative_threshold,max_age_ms,retry_base_ms,retry_max_ms,dead_letter_subject,target_mappings,collector_task_id ON task_delivery BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_delivery_retain BEFORE DELETE ON task_delivery BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TRIGGER task_delivery_retired BEFORE UPDATE ON task_delivery WHEN OLD.retired=1 BEGIN SELECT RAISE(ABORT,'immutable task'); END;
CREATE TABLE dev_group_member(
        farm_id TEXT NOT NULL,device_group TEXT NOT NULL,device_id TEXT NOT NULL,
        PRIMARY KEY(farm_id,device_group,device_id),
        FOREIGN KEY(farm_id,device_group) REFERENCES dev_group(farm_id,"group"),
        FOREIGN KEY(farm_id,device_id) REFERENCES inst_device(farm_id,id) ON DELETE CASCADE
        ) STRICT;
CREATE INDEX member_device ON dev_group_member(device_id);
CREATE VIEW inst_device_view AS
        SELECT d.*,f.name AS farm_name,m.device_type,m.point_table_name,
        COALESCE((SELECT g.device_group FROM dev_group_member g
          JOIN task_collector t ON t.device_group=g.device_group AND t.model_id=d.model_id
          JOIN serv_collector c ON c.id=t.collector_id AND c.farm_id=g.farm_id
          WHERE g.device_id=d.id AND t.enabled AND NOT t.retired AND c.enabled
          ORDER BY t.id LIMIT 1),'') AS "group"
        FROM inst_device d JOIN dev_farm f ON f.id=d.farm_id JOIN dev_model m ON m.id=d.model_id;
CREATE TABLE meta_db_version(version TEXT PRIMARY KEY NOT NULL
                  CHECK(version='wind-hub')) STRICT;

CREATE TABLE delivery_catalog (id TEXT PRIMARY KEY NOT NULL REFERENCES task_delivery(id), definition BLOB NOT NULL CHECK(length(definition)>0));
CREATE TRIGGER delivery_catalog_immutable BEFORE UPDATE ON delivery_catalog BEGIN SELECT RAISE(ABORT,'immutable delivery'); END;
CREATE TRIGGER delivery_catalog_retain BEFORE DELETE ON delivery_catalog BEGIN SELECT RAISE(ABORT,'retain delivery'); END;
```

### 8.1.12 meta_：源表详细结构及完整 DDL（8）

<p class="table-caption">表 8-14 meta_：源表详细结构及完整 DDL（9）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|

| `meta_datatype` | `dtype` | — | 元数据、类型、单位及数据库修订 |
| `meta_db_version` | `version` | — | 唯一结构版本记录；固定 现行结构 |
| `meta_iec104_cot` | `code` | — | 元数据、类型、单位及数据库修订 |
| `meta_iec104_type` | `name` | — | 元数据、类型、单位及数据库修订 |
| `meta_protocol` | `protocol` | — | 元数据、类型、单位及数据库修订 |
| `meta_protocol_datatype` | `protocol, raw_dtype` | protocol→`meta_protocol`(protocol) | 协议原始类型映射，联合主键 |
| `meta_quantity` | `name` | `base_unit`→`meta_unit`(unit) | 元数据、类型、单位及数据库修订 |
| `meta_unit` | `unit` | quantity→`meta_quantity`(name) | 统一单位、基本量及换算系数 |

#### 8.1.12.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

##### 8.1.12.1.1 `meta_datatype`

<p class="table-caption">表 8-15 meta_datatype 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `dtype` | `TEXT` | 是 | PK | `—` | 业务数据类型 |
| `category` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `bit_width` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

##### 8.1.12.1.2 `meta_db_version`

<p class="table-caption">表 8-16 meta_db_version 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `version` | `TEXT` | 是 | PK | `—` | 结构/业务版本（按表定义） |

##### 8.1.12.1.3 `meta_iec104_cot`

<p class="table-caption">表 8-17 meta_iec104_cot 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `code` | `INTEGER` | 是 | PK | `—` | 协议/枚举编码 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

##### 8.1.12.1.4 `meta_iec104_type`

<p class="table-caption">表 8-18 meta_iec104_type 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `code` | `INTEGER` | 是 | — | `—` | 协议/枚举编码 |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

##### 8.1.12.1.5 `meta_protocol`

<p class="table-caption">表 8-19 meta_protocol 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `protocol` | `TEXT` | 是 | PK | `—` | 协议类型 |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

##### 8.1.12.1.6 `meta_protocol_datatype`

<p class="table-caption">表 8-20 meta_protocol_datatype 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `protocol` | `TEXT` | 是 | PK/FK | `—` | 协议类型 |
| `raw_dtype` | `TEXT` | 是 | PK | `—` | 原始协议类型 |
| `size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `description` | `TEXT` | 是 | — | `—` | 业务说明 |

##### 8.1.12.1.7 `meta_quantity`

<p class="table-caption">表 8-21 meta_quantity 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `base_unit` | `TEXT` | 是 | FK | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.12.1.8 `meta_unit`

<p class="table-caption">表 8-22 meta_unit 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `unit` | `TEXT` | 是 | PK | `—` | 计量单位 |
| `symbol` | `TEXT` | 是 | — | `—` | 数据符号 |
| `quantity` | `TEXT` | 是 | FK | `—` | 物理量类别 |
| `scale_to_base` | `REAL` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `offset_to_base` | `REAL` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |

本组数据对象统一按本章的完整原生配置结构创建。

### 8.1.13 dev_：源表详细结构及完整 DDL（3）

<p class="table-caption">表 8-23 dev_：源表详细结构及完整 DDL（3）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `dev_farm` | `id` | — | 多 Farm 可同时 enabled |
| `dev_group` | `farm_id, group` | `farm_id`→`dev_farm`(id) | 复合主键(`farm_id`,group)，组名可跨 Farm 重复 |
| `dev_model` | `id` | `point_table_name`→`pt_table`(name) | 复用型号； `point_table_name`→`pt_table.name` |

#### 8.1.13.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

##### 8.1.13.1.1 `dev_farm`

<p class="table-caption">表 8-24 dev_farm 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |

##### 8.1.13.1.2 `dev_group`

<p class="table-caption">表 8-25 dev_group 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `group` | `TEXT` | 是 | PK | `—` | 设备分组 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | PK | `—` | 所属风场 |

##### 8.1.13.1.3 `dev_model`

<p class="table-caption">表 8-26 dev_model 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `device_type` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_table_name` | `TEXT` | 是 | FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

本组数据对象统一按本章的完整原生配置结构创建。

### 8.1.14 pt_：源表详细结构及完整 DDL（10）

<p class="table-caption">表 8-27 pt_：源表详细结构及完整 DDL（10）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `pt_business_point` | `name` | unit→`meta_unit`(unit), dtype→`meta_datatype`(dtype) | PointTable、点组与协议点 |
| `pt_group` | `group` | — | PointTable、点组与协议点 |
| `pt_member` | `table_name, point_name, point_set_id` | `point_name`,`point_set_id`→`pt_point`(name,`set_id`), `table_name`→`pt_table`(name) | 点表成员 (`table_name`,`point_name`,`point_set_id`) |
| `pt_point` | `name, set_id` | protocol,`raw_dtype`→`meta_protocol_datatype`(protocol,`raw_dtype`), `raw_unit`→`meta_unit`(unit), `business_point_name`→`pt_business_point`(name), `set_id`→`pt_set`(id) | 点集内协议点，(name,`set_id`) 联合身份；`business_point_name` 一对一的身份匹配须受业务校验 |
| `pt_point_ext_ads` | `point_name, point_set_id` | `point_name`,`point_set_id`→`pt_point`(name,`set_id`) | PointTable、点组与协议点 |
| `pt_point_ext_iec104` | `point_name, point_set_id` | `point_name`,`point_set_id`→`pt_point`(name,`set_id`), type→`meta_iec104_type`(name) | PointTable、点组与协议点 |
| `pt_point_ext_modbus` | `point_name, point_set_id` | `point_name`,`point_set_id`→`pt_point`(name,`set_id`) | PointTable、点组与协议点 |
| `pt_point_group` | `point_name, point_set_id, group` | `point_name`,`point_set_id`→`pt_point`(name,`set_id`), group→`pt_group`(group) | PointTable、点组与协议点 |
| `pt_set` | `id` | — | PointTable、点组与协议点 |
| `pt_table` | `name` | protocol→`meta_protocol`(protocol) | 协议点表主键 name；需按实际版本机制独立管理业务兼容性 |

#### 8.1.14.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

##### 8.1.14.1.1 `pt_business_point`

<p class="table-caption">表 8-28 pt_business_point 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `dtype` | `TEXT` | 是 | FK | `—` | 业务数据类型 |
| `unit` | `TEXT` | 是 | FK | `—` | 计量单位 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.14.1.2 `pt_group`

<p class="table-caption">表 8-29 pt_group 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `group` | `TEXT` | 是 | PK | `—` | 设备分组 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.14.1.3 `pt_member`

<p class="table-caption">表 8-30 pt_member 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `table_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.14.1.4 `pt_point`

<p class="table-caption">表 8-31 pt_point 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `set_id` | `TEXT` | 是 | PK | `—` | 引用 `pt_set` 的关联资源 |
| `protocol` | `TEXT` | 是 | FK | `—` | 协议类型 |
| `raw_dtype` | `TEXT` | 是 | FK | `—` | 原始协议类型 |
| `business_point_name` | `TEXT` | 是 | FK | `—` | 引用 `pt_business_point` 的关联资源 |
| `raw_unit` | `TEXT` | 是 | FK | `—` | 原始数据单位 |
| `scale` | `REAL` | 是 | — | `—` | 缩放系数 |
| `offset` | `REAL` | 是 | — | `—` | 偏置 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.14.1.5 `pt_point_ext_ads`

<p class="table-caption">表 8-32 pt_point_ext_ads 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `symbol` | `TEXT` | 是 | — | `—` | 数据符号 |
| `index_group` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `index_offset` | `INTEGER` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.14.1.6 `pt_point_ext_iec104`

<p class="table-caption">表 8-33 pt_point_ext_iec104 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `ca` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `ioa` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `type` | `TEXT` | 是 | FK | `—` | 引用 `meta_iec104_type` 的关联资源 |
| `command_mode` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `confirmation` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.14.1.7 `pt_point_ext_modbus`

<p class="table-caption">表 8-34 pt_point_ext_modbus 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `register_type` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `address` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `count` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `slave_id` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.14.1.8 `pt_point_group`

<p class="table-caption">表 8-35 pt_point_group 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `point_name` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_set_id` | `TEXT` | 是 | PK/FK | `—` | 业务配置字段，具体合法范围见 DDL |
| `group` | `TEXT` | 是 | PK | `—` | 设备分组 |

##### 8.1.14.1.9 `pt_set`

<p class="table-caption">表 8-36 pt_set 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.14.1.10 `pt_table`

<p class="table-caption">表 8-37 pt_table 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `name` | `TEXT` | 是 | PK | `—` | 名称 |
| `protocol` | `TEXT` | 是 | FK | `—` | 协议类型 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

本组数据对象统一按本章的完整原生配置结构创建。

### 8.1.15 serv_ 基础表 DDL（13 张，另 4 张见 §8.1.16.2）

<p class="table-caption">表 8-38 serv_ 基础表 DDL（13 张，另 4 张见 §8.1.16.2）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `serv_collector` | `id` | `broker_id`→`inst_broker`(id), `farm_id`→`dev_farm`(id), `configuration_id`→`serv_configuration`(id) | 各业务服务配置 |
| `serv_commander` | `id` | `farm_id`→`dev_farm`(id), `configuration_id`→`serv_configuration`(id) | 各业务服务配置 |
| `serv_configuration` | `id` | — | 独立 YAML 引导，不可由 CLI 普通 CRUD 修改 |
| `serv_data_generator` | `id` | `farm_id`→`dev_farm`(id), `configuration_id`→`serv_configuration`(id) | 各业务服务配置 |
| `serv_gateway` | `id` | `farm_id`→`dev_farm`(id), `configuration_id`→`serv_configuration`(id) | 各业务服务配置 |
| `serv_sink` | `id` | `broker_id`→`inst_broker`(id), `farm_id`→`dev_farm`(id), `configuration_id`→`serv_configuration`(id) | 各业务服务配置 |
| `serv_storage` | `id` | `kafka_sink_id`→`inst_sink_ext_kafka`(`sink_id`), `configuration_id`→`serv_configuration`(id) | 单实例 Storage；通过 `serv_storage_farm` 关联多 Farm |
| `serv_storage_farm` | `storage_id, farm_id` | `farm_id`→`dev_farm`(id), `storage_id`→`serv_storage`(id) | 双外键联合主键(`storage_id`,`farm_id`) |
| `serv_energy_manager` | `id` | `farm_id`, `configuration_id` | 服务身份、控制执行与观测资源 |
| `serv_energy_manager_mode` | `service_id,control_mode` | `serv_energy_manager` | 模式强类型参数 |
| `serv_energy_manager_policy` | `service_id,control_mode,channel,direction` | `serv_energy_manager_mode` | 策略强类型参数 |
| `serv_energy_manager_device` | `service_id,device_id` | `serv_energy_manager`, `inst_device` | 单机控制策略绑定 |
| `serv_energy_manager_point` | `id` | `serv_energy_manager`, `inst_device` | 源数据/指令点映射 |

#### 8.1.15.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

##### 8.1.15.1.1 `serv_collector`

<p class="table-caption">表 8-39 serv_collector 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `broker_id` | `TEXT` | 是 | FK | `—` | 消息代理引用 |
| `delivery_mode` | `TEXT` | 是 | — | `—` | 实时或可靠通道 |
| `max_staleness_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `max_samples_per_batch` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_batch_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `queue_capacity` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enqueue_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `shutdown_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `connect_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `read_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `max_workers` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `watchdog_interval_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `health_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_enabled` | `INTEGER` | 是 | — | `1` | 业务配置字段，具体合法范围见 DDL |
| `metrics_windows_s` | `TEXT` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_publish_interval_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_max_staleness_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_event_capacity` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `metrics_pending_capacity` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.15.1.2 `serv_commander`

<p class="table-caption">表 8-40 serv_commander 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `max_active_rpcs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_concurrency` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_pending_per_device` | `INTEGER` | 是 | — | `—` | 等待请求批次上限 |
| `max_pending_global` | `INTEGER` | 是 | — | `—` | 等待请求批次上限 |
| `max_batch_size` | `INTEGER` | 是 | — | `—` | 单批最大数量 |
| `max_request_id_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `sqlite_path` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_storage_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `reserved_storage_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `admission_stop_ratio` | `REAL` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `accept_commit_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `persistence_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `persistence_batch_size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `persistence_max_events` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `queue_default_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `write_default_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `connect_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `shutdown_grace_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |

##### 8.1.15.1.3 `serv_configuration`

<p class="table-caption">表 8-41 serv_configuration 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `hostname` | `TEXT` | 是 | — | `—` | 固定服务名称 `configuration`；Bootstrap 同步和恢复时按业务规则核验 |
| `port` | `INTEGER` | 是 | — | `—` | 默认 50051；部署与客户端同步配置 |
| `bind_host` | `TEXT` | 是 | — | `—` | 本服务监听地址，独立于客户端访问名称 |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `sqlite_path` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_root` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_request_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `write_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_backup_jobs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_concurrent_queries` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `page_size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_workers` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |

##### 8.1.15.1.4 `serv_data_generator`

<p class="table-caption">表 8-42 serv_data_generator 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `output_max_inflight` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `output_grpc_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `max_points_per_batch` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `replay_read_batch_size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `diagnose_max_concurrent` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `diagnose_timeout_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `diagnose_permit_wait_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_enabled` | `INTEGER` | 是 | — | `1` | 业务配置字段，具体合法范围见 DDL |
| `metrics_sample_s` | `REAL` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_window_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_retain_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_max_series` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.15.1.5 `serv_gateway`

<p class="table-caption">表 8-43 serv_gateway 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `max_active_rpcs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `request_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `metrics_window_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_collect_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |

##### 8.1.15.1.6 `serv_sink`

<p class="table-caption">表 8-44 serv_sink 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `farm_id` | `TEXT` | 是 | FK | `—` | 所属风场 |
| `max_active_rpcs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_request_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `default_deadline_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `broker_id` | `TEXT` | 是 | FK | `—` | 消息代理引用 |
| `realtime_subject` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `reliable_subject` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `reliable_stream` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_samples_per_batch` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_batch_bytes` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `dead_letter_stream` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dead_letter_subject` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `history_storage` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dlq_storage` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `history_discard` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dlq_discard` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dlq_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `dlq_max_age_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `connect_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_reconnect_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_inflight_global` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_inflight_per_sink` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_pending_points` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `io_wait_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_event_records` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `watchdog_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_deliver` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `ack_wait_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `retry_base_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_max_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_inflight_per_delivery` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `pull_max_messages` | `INTEGER` | 是 | 1024 | `pull_max_messages BETWEEN 1 AND 4096` | Reliable 单次拉取源消息数上限，同步作为 Durable 未确认额度 |
| `pull_max_bytes` | `INTEGER` | 是 | 16777216 | `pull_max_bytes BETWEEN 1024 AND 67108864` | 单次拉取字节上限，必须大于单源批大小并预留协议开销 |
| `pull_max_wait_ms` | `INTEGER` | 是 | 100 | `pull_max_wait_ms BETWEEN 1 AND 1000` | 单次拉取最长等待时间（ms），必须短于 ACK 租期 |
| `buffer_seconds` | `INTEGER` | 是 | 60 | 正整数 | 计算各任务内存条数上限的目标秒数 |
| `buffer_max_bytes` | `INTEGER` | 是 | — | 正整数 | 实例内存字节硬限，包含待发与在途 |
| `max_age_seconds` | `INTEGER` | 是 | — | 正整数 | 从源时标计算的保留秒数，不小于 `buffer_seconds` |
| `drain_timeout_ms` | `INTEGER` | 是 | 5000 | 正整数 | 停止排空预算，单位 ms，另预留保存和关闭时间 |
| `replay_max_rate_per_second` | `INTEGER` | 是 | — | `—` | 单实例每秒回放记录数上限，与比例上限同时生效 |
| `replay_starvation_alarm_seconds` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `metrics_compute_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `metrics_window_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `supported_window_ms` | `TEXT` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_time_buckets` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `overrun_policy` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `config_apply_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `shutdown_grace_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |

##### 8.1.15.1.7 `serv_storage`

<p class="table-caption">表 8-45 serv_storage 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `name` | `TEXT` | 是 | — | `—` | 名称 |
| `configuration_id` | `TEXT` | 是 | FK | `—` | Configuration 服务引用 |
| `hostname` | `TEXT` | 是 | — | `—` | 服务端点主机名 |
| `port` | `INTEGER` | 是 | — | `—` | 网络端口 |
| `bind_host` | `TEXT` | 是 | — | `—` | 监听绑定地址 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |
| `kafka_sink_id` | `TEXT` | 是 | FK | `—` | Kafka 目标引用 |
| `max_active_rpcs` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `kafka_group_id` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_poll_records` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_partition_workers` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `commit_interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `tdengine_hostname` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `tdengine_ip` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `tdengine_port` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_precision` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_duration_days` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_keep_days` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_vgroups` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_buffer_mb` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_replica` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_comp` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_cachemodel` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_wal_level` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `db_wal_fsync_period_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `max_connections` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_inflight_sql` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `max_concurrent_ddl` | `INTEGER` | 是 | — | `—` | 允许的资源或数量上限 |
| `batch_max_rows` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `batch_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `batch_wait_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `buffer_max_rows` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `buffer_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `writer_count` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `write_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `type_mapping` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `reconcile_interval_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `cache_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `cache_directory` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `query_max_page_size` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `query_max_range_days` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `query_max_concurrent` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `query_timeout_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `export_root` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `export_max_jobs` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `export_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_enabled` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `backup_root` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_max_jobs` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_max_bytes` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `backup_timeout_s` | `INTEGER` | 是 | — | `—` | 以秒为单位的配置参数 |
| `retry_initial_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_max_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_max_attempts` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `auto_alter` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |
| `allow_retention_shrink` | `INTEGER` | 是 | — | `0` | 业务配置字段，具体合法范围见 DDL |

##### 8.1.15.1.8 `serv_storage_farm`

<p class="table-caption">表 8-46 serv_storage_farm 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `storage_id` | `TEXT` | 是 | PK | `—` | Storage 服务引用 |
| `farm_id` | `TEXT` | 是 | PK | `—` | 所属风场 |

本组数据对象统一按本章的完整原生配置结构创建。

#### 8.1.15.2 EnergyManager 配置源表与约束

五张表对应第 7 章类型化运行配置闭包。`options` 为冻结 EnergyManager 的正式 `energy_manager_config.proto` 唯一类型的规范 Protobuf 二进制（依次为 `EnergyControlModeOptions`、`EnergyAllocationPolicyOptions`、`EnergyDeviceBinding`、`EnergyPointBinding`）；

`serv_energy_manager.startup_control_policy` 为 `EnergyStartupControlPolicy` 的规范二进制，**不是任意 JSON、自由键值或策略字符串**。

启动策略零字节编码表示全禁用，必须合法接收；其他四类 options 要求完整、显式且符合各自业务约束，不能以空 BLOB 冒充合法配置。

Configuration 在写事务校验所有枚举、Proto 已废弃字段、模式/通道/方向唯一性、模型实参、设备 Farm、Point 类型和单位、可写方向及参数合法域；任何失败使整个事务回滚。SQLite FK 不能替代跨表业务校验。

**EnergyManager 启动许可字段的类型化约束：** `startup_control_policy` 使用 `EnergyStartupControlPolicy` 的规范 Protobuf BLOB，合法空字节代表全禁用默认值，非空内容须满足强类型编码且不得混入旧 TEXT 字符串；

`GetServiceRuntimeConfig` 装配 `EnergyManagerServiceOptions.startup_control_policy` 时严禁默默跳过反序列化错误。

`UpdateResources` 使用 Common.ScalarValue 的 bytes 分支更新此资源，不允许以 string 自由传入。

正式 View 和全局 `config_hash` 的规范化 BLOB 值保持原字节，任何有效策略内容变化都必须改变 Hash。

旧 SQLite TEXT 列不允许直接沿用，数据库 Schema 迁移和 Seed 必须一并更新；启动时应检查物理类型兼容性。

本组数据对象统一按本章的完整原生配置结构创建。

装配 `EnergyManagerRuntimeConfig` 时，四类 `options` 均须按 §8.1.15.2（1）～（3） 的正式消息结构严格解码；

设备与点身份以 `inst_/pt_/dev_` 权威关联校验，不以 BLOB 内字符串替代 FK。既有五张 EnergyManager 业务 View 必须和其他正式 View 一起参与同事务的全局 SHA-256；

任何有效 BLOB 或关联改变必须反映在 Hash 中。Protobuf 描述符、种子、装配器、配置校验与调用方必须一致。拒绝保留字段及未知字段。

**（1）EnergyManager 类型化设备模型与命令映射校验**

以下校验作用于 `serv_energy_manager_device.options` 的 `EnergyDeviceBinding`，绑定身份必须和本行 `service_id,device_id` 一致，`model_id/farm_id` 必须与 `inst_device` 连接 `dev_model` 和 `dev_farm` 后的结果一致；

不能因 BLOB 内自带设备/型号字符串而跳过外键及权威表关系。现有 `dev_model` **没有**物理模型参数列，不得从名称、设备类型推断额定容量或厂家曲线。

本模块只提供经批准的 EnergyManager 模型持久化权威，仍不增加第六张表。持久化 device options 的 `device_type` 字段必须为空，装配时通过 `inst_device.model_id` 关联 `dev_model.device_type` 并填充 `EnergyDeviceBinding.device_type = 18`；

不得由 EnergyManager 根据型号名称、测点或功率模型猜测。

<p class="table-caption">表 8-47 EnergyManager 设备强类型配置装配与禁止行为</p>

| 来源与目标类型 | 必备内容及校验 | 不合法数据处理 |
|---|---|---|
| `EnergyDeviceBinding.device_type` (18) | 由 `dev_model.device_type` 权威投影，非空且与 `inst_device.model_id` 关联；用于运行态区分风机、光伏、储能和 SVG | 空值、未知或型号不匹配均拒绝，不默认为普通发电设备 |
| `EnergyDeviceBinding.capability` (14) | `EnergyDeviceCapabilityOptions`；可控设备必配，kind/policy 采用冻结枚举；P/Q 物理上下限有限且有序；圆域有可信正 `s_max_kva`；预留、额定容量、变化率及滤波参数按物理语义校验 | 整个候选拒绝，不能用额定有功猜测视在容量、用无功能力替代 P-Q 联合能力或按设备型号默认放宽 |
| `EnergyDeviceBinding.power_model` (15) | 有理论功率计算时按 `dev_model.device_type` 明确装配风机曲线或光伏模型；风速节点有序且非负、光伏参考条件和温度系数有效；含内部降额只应用一次 | 类型不匹配、参数不完整、曲线无有效域拒绝；不适用型号可无理论模型，运行时不得伪报理论功率 |
| `EnergyCommandChannelOptions.release_setpoint/command_lower/command_upper` (5–7) | FREE/样板机释放指令必须声明经厂商校验的释放值及命令上下限；无声明不得猜测额定值代替释放设定；FIXED 通道须为直接功率跟踪语义 | 无可信命令区间或值越界拒绝释放写入；命令配置缺失时不自动推断 |
| `EnergyDeviceBinding.command_p/command_q` (16/17) | 可写通道使用 `EnergyCommandChannelOptions` 明确跟踪/限发上限、量测位置、标定尺度与偏置；Q 通道仅允许 `POWER_TRACKING`；与该设备在 `serv_energy_manager_point` 的唯一 P 或 Q 可写点绑定关联；禁止以 BOTH 或仅凭 role 猜测方向 | 缺测点、重复控制点、语义不明、计量位置不一致、修订号缺失均拒绝可控闭包；限发上限不得推断实际出力 |
| `EnergyPointBinding` | DEVICE 点须属于当前绑定及其型号点表；FARM 点无设备 ID；强类型 `channel=11` 与源表 P/Q/BOTH 一致，BOTH 不得用于写点；按 `point_role`、`business_point_id` 验证 `pt_` 权威、单位/数据类型和读写方向；写点由 Commander 的点身份及修订信息授权 | 不允许以任意 Redis key、设备名推断点语义，不能把只读测点误用为 Commander 写点 |
| 设备能力动态使用 | 物理参数来自配置；实时状态、SOC、温度、权限、质量与原始时标必须由运行测量提供 | Configuration 不预先将静态额定参数假装为实时许可，也不替 EnergyManager 提交控制命令 |

`command_p/command_q` 不持有另一个控制点 ID；`command_mapping_id` 不参与配置，保留 Proto 字段号 13 及名称，配置写入不得用它表达授权。待下发控制点由 `point_bindings` 唯一确定，实际执行前仍必须向 Commander 核验当前修订、PointMetadata、可写性和权限。Commander 和 Common 契约不因本次变更重新定义。

**（2）控制模式、权重及求解器的强类型校验**

<p class="table-caption">表 8-48 EnergyManager 模式与优化配置校验</p>

| 来源与目标字段 | 完整性及约束 |
|---|---|
| `EnergyControlModeOptions.pfr_target_bias` (22) | 仅 PFR；NONE 对应零偏置、ADD 为 kW、MULTIPLY 为无量纲，值有限；其他模式不得携带 |
| `EnergyControlModeOptions.pfr_target_rate_limit` (23) | 仅 PFR；1/10 分钟正负方向变化量为非负有限数，最小采样间隔正有限；未配置表示禁用 |
| `EnergyControlModeOptions.filter` (7) | INTERNAL 模式必须具备明确算法支持的源测点、滤波、触发阈值、退出阈值及合法滞回，不能用无单位阈值隐式开启快速动作 |
| `EnergyControlModeOptions.internal_reference_voltage_v` (24) | 仅 PVR INTERNAL 可配置正有限电压参考值；INR INTERNAL 使用 RoCoF 滤波值，不能携带电压参考；不采用猜测电网额定值的默认参数 |
| `EnergyAllocationPolicyOptions.weight_components` (16) | 仅 `weight_mode=mixed` 可携带；每个 `EnergyWeightBasis` 唯一，系数非负有限且和为 1，其他模式必须为空 |
| `EnergyOptimizationOptions.objective` (7) | 只允许最小绝对调整量、最小平方调整量、均衡负荷率，且对应正式 LP/QP 求解器 |
| `EnergyOptimizationOptions.solver` (8) | 绝对调整量 LP；平方及负荷率均衡 QP；不支持的模型/求解器组合拒绝，不自动回退 |
| `EnergyOptimizationOptions.target_loading_ratio` (9) | 仅负荷率均衡可用；有限；参与设备必须具有可信且正的额定容量 |
| `EnergyOptimizationOptions.objective_weights` (5) | 基础三目标必须为空；未冻结成本、疲劳、多目标、自由约束集均不得假称可配置 |
| `EnergyManagerServiceOptions` | 服务只配置 `control_period_s` 与 `query_period_s`，均为正有限秒，站场基线各 0.2 s。状态、目标、分配、联合校核、一次批量提交共用一个单调时钟控制槽。查询按独立时基运行，慢查询不占用控制槽。 |

保留名称 `target_bias_model_id`/`target_rate_limit_id`/`activation_model_id` (19–21)、`weight_mix` (6)、`objective_model_id`/`solver_id`/`constraint_set_id` (1/2/6)、`capability_model_id`/`power_model_id`/`command_mapping_id` (11–13) 仅作为对应消息的 `reserved` 字段号/名称存在。

受控写入必须拒绝旧格式 BLOB，不能添加兼容解释器或在新模型缺项时重建一个默认宽松模型。

**（3）BLOB 规范化与全局 Hash 的一致性**

1. 写入/读取四类 `options` 时，先按其唯一 Protobuf 消息类型解码，执行参数合法性、未知字段及冗余字段检查；含禁用字段的输入必须拒绝而非默默丢弃。未知字段校验须使用消息副本清除未知字段后对比确定性序列化字节，同时检查输入原 BLOB 的规范编码是否与确定性序列化完全一致；任一失败即拒绝，不能依赖 Protobuf 自动保留未知字段放行旧载荷。不为旧结构创建兼容入口。启动许可独立保留合法的空 BLOB 默认值。
2. `UpdateResources` 对 BLOB 使用 Common `ScalarValue.bytes_value`，不接受自由字符串或 JSON。一个事务内同时校验服务身份、四类 options 的相互关联、设备型号与点表、`EnergyPointBinding.channel` 与源表通道、所有可写控制点及完整的 Farm 关系。失败全事务回滚，原正式 View 与全局 Hash 不变；必要时在写入同事务内完成原子替换，不能留下半份可控配置。
3. `GetServiceRuntimeConfig` 在一个 SQLite 一致性读事务内取出所有正式 View 计算全局 SHA-256，并从相同快照装配完整强类型 `EnergyManagerRuntimeConfig`；任何一行无法解析、引用不闭合、缺模型或缺写点映射，整个调用拒绝，不返回带成功 Hash 的残缺 DTO。BLOB 的正式 View 原始字节参与 Hash，不以解码后浮点近似值或模型 ID 替代。
4. 同 Hash 且 EnergyManager 生效配置未变应返回 UNCHANGED；其他 Service 的 View 改变可只更新全局 Hash 而不重建 EnergyManager 控制资源。可安全热更的模式、系数、能力及点绑定应在控制安全边界原子切换；不安全资源变更返回 `RESTART_REQUIRED` 并保留最后成功生效的 Hash，不能因配置服务已更新而错误报告生效。Configuration 不触发自动 Reload。

**装配边界。** 五张 EM 运行参数表提供生产控制闭包。试验计划与生产配置分表，解码时一并校验。未配置方案或未启用时禁止主动试验，正常生产控制不依赖 EE。

### 8.1.16 task_ 基础表与能管扩展 DDL（5 张基础表，扩展见 §8.1.16.2）

<p class="table-caption">表 8-49 task_ 基础表与能管扩展 DDL（5 张基础表，扩展见 §8.1.16.2）</p>

| 表名 | 主键 | 外键引用 | 用途/规则 |
|---|---|---|---|
| `task_collector` | `id` | `point_group`→`pt_group`(group), `collector_id`→`serv_collector`(id) | 执行 Collector Service 的组/点组采集任务 |
| `task_commander` | `id` | `device_id`→`inst_device`(id), `commander_id`→`serv_commander`(id) | 同场唯一控制任务，显式授权点 |
| `task_data_generator` | `id` | `generator_id`→`serv_data_generator`(id) | Task ID 即场景身份，场景参数在本任务 |
| `task_delivery` | `id` | `sink_id`→`inst_sink`(id), `point_group`→`pt_group`(group), `collector_id`→`serv_collector`(id), `sink_service_id`→`serv_sink`(id) | Sink Delivery 关联 Collector 与 `inst_sink`，四条历史 disabled 必须保持 |
| `task_gateway` | `id` | `device_id`→`inst_device`(id), `gateway_id`→`serv_gateway`(id) | 协议 Server Task，设备与 Gateway Service 必须同 Farm |

#### 8.1.16.1 字段定义与约束摘要

本节依据紧随其后的 SQLite DDL 逐字段表达类型、可空性、默认值及引用关系。联合约束、CHECK、Trigger 和索引仍以原始 SQL 为准。

##### 8.1.16.1.1 `task_collector`

<p class="table-caption">表 8-50 task_collector 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `collector_id` | `TEXT` | 是 | FK | `—` | 采集服务引用 |
| `device_group` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_group` | `TEXT` | 是 | FK | `—` | 测点分组 |
| `interval_ms` | `INTEGER` | 是 | — | `—` | 以毫秒为单位的配置参数 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.16.1.2 `task_commander`

<p class="table-caption">表 8-51 task_commander 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `commander_id` | `TEXT` | 是 | FK | `—` | 引用 `serv_commander` 的关联资源 |
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `control_points` | TEXT | 是 | JSON | `{}` | 点名到控制类型的映射 |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.16.1.3 `task_data_generator`

<p class="table-caption">表 8-52 task_data_generator 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `generator_id` | `TEXT` | 是 | FK | `—` | 生成服务引用 |
| `scenario` | `TEXT` | 是 | — | `—` | 生成场景配置 |
| `model_parameters` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.16.1.4 `task_delivery`

<p class="table-caption">表 8-53 task_delivery 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `sink_service_id` | `TEXT` | 是 | FK | `—` | 引用 `serv_sink` 的关联资源 |
| `collector_id` | `TEXT` | 是 | FK | `—` | 采集服务引用 |
| `device_group` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `point_group` | `TEXT` | 否 | FK | `—` | 测点分组 |
| `sink_id` | `TEXT` | 是 | FK | `—` | 派发目标引用 |
| `data_level` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `delivery_mode` | `TEXT` | 是 | — | `—` | 实时或可靠通道 |
| `policy` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `period_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `absolute_threshold` | `REAL` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `relative_threshold` | `REAL` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `max_age_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_base_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `retry_max_ms` | `INTEGER` | 否 | — | `—` | 以毫秒为单位的配置参数 |
| `dead_letter_subject` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `target_mappings` | `TEXT` | 否 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

##### 8.1.16.1.5 `task_gateway`

<p class="table-caption">表 8-54 task_gateway 字段定义</p>

| 字段 | SQLite 类型 | 非空 | 键 | 默认值 | 业务含义/约束 |
|---|---|---|---|---|---|
| `id` | `TEXT` | 是 | PK | `—` | 业务唯一标识 |
| `gateway_id` | `TEXT` | 是 | FK | `—` | 网关服务引用 |
| `device_id` | `TEXT` | 是 | FK | `—` | 设备实例引用 |
| `listen_host` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `listen_port` | `INTEGER` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `control` | `TEXT` | 是 | — | `—` | 业务配置字段，具体合法范围见 DDL |
| `enabled` | `INTEGER` | 是 | — | `0` | 持久化期望启用状态（非实际运行状态） |
| `description` | `TEXT` | 否 | — | `—` | 业务说明 |

本组数据对象统一按本章的完整原生配置结构创建。

#### 8.1.16.2 评价服务与主动试验配置

**结构与迁移。** 正式业务模型包括前述 49 张基础源表、以下 5 张源表和一张领域策略表。单独列出的部署资源扩展不在该计数内。

2.1.0 的既有库仅可在隔离副本上离线升级。先备份、验证结构及外键，按目标 DDL 新建含视图和触发器的空库，缺少的部署扩展建空结构，复制除版本表以外的既有源记录，版本表写入唯一 现行结构 行，再校核全部对象、业务摘要、还原测试及原记录主键集合。

失败回滚并保留原件。禁止启动时改写旧库或仅更改版本号。发布必须同步发行 Seed、描述符和所有消费者。

本组数据对象统一按本章的完整原生配置结构创建。

**内容类型与唯一权威。** 服务 options 存 `queue_limit`、`result_path` 及可选 EM、Storage 服务引用。

依据 options 存标题、发布机构、依据类别、管辖地区和原文引用。规则 options 存策略版本、固定项和可调参数、阈值、条件组、豁免及计价策略标识。

任务 options 存 `target_scope`、`target_ids`、`signal_bindings`、`late_ms`、账期和价格引用。

试验 options 存 EnergyManager 的 TrialPlan，`plan_id` 与 enabled 必须与关系列相符。配置表不得保存实时任务意图、事件、人工复核、费用结果或试验进度。

**类型化服务配置。** `contracts/energy_evaluator_config.proto` 归 EE，包名 `windhub.energy_evaluator`。

EnergyEvaluatorServiceConfig 字段为 1 `service_id`、2 `farm_id`、3 enabled、4 `bind_host`、5 port、6 服务选项、7 任务集合、8 规则集合、9 依据集合、10 Kafka 业务值来源集合。

标识与地址为 string，端口 uint32，许可 bool，选项和集合元素为强类型消息。各集合按 ID 唯一有序。来源从 Delivery 与 Kafka 实例解析，包含分发标识、主题、集群引用、设备范围、等级、点表及受控凭据引用。

配置不得携带明文密钥。options 使用所属消息的规范 Protobuf 二进制，拒绝未知字段、重复键和无类型 JSON。

**评价输入。** SignalBinding 保留原字段号 4 及名称 `period_ms`，禁止复用。仅校验来源、点表、角色、单位及正的最大间隔，不要求任务声明周期或与上游频率同步变更。既有任务选项上线前须离线重导出并核对其余字段，禁止覆盖历史快照。采集任务不可变保护保持原状。

**原子校验。** 所有资源键为 id。按依据、规则、任务、对象及分发逐层核对同一风场。允许先建依据和规则，绑定任务时必须选定 EE 与 Kafka Reliable 的 business 分发，逐个解析业务点及单位。

区间采用 UTC 毫秒左闭右开，截止为空表示持续有效。同一任务与对象同一时刻仅命中一版本，独立合同允许并行。失效引用、越权分组、无兼容算法、非法豁免、未覆盖的目标设备、任务跨场或缺少必需输入均拒绝。

删除按外键逆序，不级联清除证据。受控写入、Restore 和运行配置装配均执行这些检查。

EE 与 EM 在各自单读事务中取得完整闭包和同一计算规则下的全局摘要。试验仅装配指定 EM 的方案。评价、试验和领域策略共六个视图即使为空也必须纳入全局 Hash 计算。服务间版本偏差通过显式 Reload 与 GetConfig 核验，禁止以任务启停替代配置发布。

**离线复制顺序。** 以只读连接核对源文件摘要、版本、源表清单与各表行数，禁止把缺文件或空连接当作空项目。目标连接先启用外键，再开启事务并设置 PRAGMA `defer_foreign_keys`=ON。

按目标外键依赖拓扑排序，`meta_quantity` 和 `meta_unit` 相互引用，先复制量再复制单位，提交前检查双向外键。

所有扩展在主记录后插入，`pt_member` 另须等三种 `pt_point_ext` 协议扩展完成，`inst_dependency` 须等全部 `inst_sink_ext` 完成。

不得停用触发器。显式列出非生成列，按列名复制，全部触发器执行后按表核对行数与双向 EXCEPT，核对 `infrastructure_conflict` 为空。

若触发器改变源业务值则停止迁移，禁止静默修正。提交后重开、查询全部视图、核验摘要，再从备份恢复复核。

**领域策略与部署结构。** 部署扩展只参与物理校验，不参与业务摘要。下列正式策略表按类型共享版本、作用域与有效期。每个版本独立 id，引用固定版本，已发布内容不可原位改写。停用不删除历史证据。

本组数据对象统一按本章的完整原生配置结构创建。

**编解码。** 服务响应第 18 字段 policies 按 id 排序，只含授权闭包。源、同名 View、DomainPolicy 与只读 DTO 的前十个字段逐列同名，整数许可转 bool，其余按 Proto 标量检查范围，NULL 表示 absent。

payload 是完整 DomainPolicy 的确定性序列化，前十项须与列严格一致，inputs 为有序输入角色 ID，oneof 必须命中 kind 对应的 spec，所有子字段按第 7 章同名同类型映射。

拒绝未知字段、非法枚举、非有限数、重复输入、跨场引用、环、同优先级有效期交叠和不可解析单位。整库导入、UpdateResources、启动和装配同用校验器。

Web 常驻业务从授权 ExportDatabase 一致快照只读装配并核验正式摘要，禁止使用工作稿驱动线上告警。

**适用域。** farm 对象等于 `farm_id`，model 引用 `dev_model`，device 引用本场 `inst_device`。

按事件 UTC 毫秒取左闭右开版本。设备优先于型号，再取场级。只允许覆盖可覆盖项，子项不得放宽上级范围。所有时间窗为正整数毫秒，允许零确认、恢复、合并和前置时长。角色与条件按拓扑序解析，不接受脚本。

**测点与参数。** signal 直接绑定设备点表业务点，或对已绑定输入执行 sum、difference、mean、ratio、`available_power`，除零、超时差和缺失返回质量无效。

公共角色包括并网实测、调度目标、单机目标、可发、气象、状态、故障、计量和反馈。EM、EE 及 Web 共享解析结果，专用绑定仅作投影，冲突拒绝。

候选点即使在表内也不得未经工程审核用于控制、计费和保护。核查原文、量纲、读写方向、位义及型号，`device_fault_active`、`device_warning_active`、`battery_balancing_active` 表示故障、告警、均衡是否激活。

额定功率、容量、直径、高度须为正，SOC 上下限有序且位于 0～100%。曲线覆盖风速功率、推力系数、转速转矩、P-Q、充放电能力、效率与 S-N。

按工况及分支分表，至少两对等长有限坐标，横轴严格递增，线性或阶梯插值，S-N 仅正数可双对数，越界默认拒绝，显示可显式钳位，禁止控制外推。

**绑定审核和计算顺序。** DomainPolicy.inputs 是 signal 派生操作唯一有序实参，直接点必须为空；

派生点不得同时给物理点，difference、ratio 要求两个输入，sum、mean 至少一个。`available_power` 只允许引用已批准的可发功率角色集合求和，缺项不得按零补齐。

跨对象引用只允许同场且作用域可解析。所有条件、录波与质量输入通过 signal 角色解析，禁用时依赖方不得继续按旧键取值。

控制、互锁、独立反馈与结算的每个直接输入按点表版本、型号及角色单独审核。缺审核视作候选。SignalSpec.approved_digest 取下列字段按第 7.2.1 节单行值帧编码拼接后的 SHA-256 小写十六进制，顺序为风场 ID、型号 ID、设备 ID、点表全名、业务点名、协议地址、读写方向、位定义、数据类型、单位、换算、角色和操作用途。

复合属性采用正式 View 对应原始列的顺序拼接值帧作为 BLOB，缺省为 NULL；多用途按唯一用途名 UTF-8 字节序排列后逐项分帧。

`reviewer_id`、`reviewed_ms` 来自授权审核事务，三字段同缺或同存。变更后重新算摘要，不匹配即撤销使用资格。

外部文件自报审核信息不具授权效力，导入后须由发布责任人核对受信审批记录或重新审核。旧绑定未审不得直接用于新控制、结算或自动保护。

**状态、质量和事件。** state 分运行、控制模式、通信、告警四轴，厂家码或 all/any 条件命中最高优先级，同级冲突拒绝，无匹配 unknown。

运行码 stop、standby、run、maintenance、fault；模式 local、remote、auto、manual；

通信 online、stale、offline；告警 normal、warning、critical。quality 按监控、控制、评价、统计分别执行完整率、连续间隔、延迟、范围、突变、冻结、时偏、乱序、重复及多量一致性检查，窗口按源时间，动作 mark、exclude 或 block，控制无效禁止放行。

alarm 按厂家型号与代码匹配 enum、mask、bool、range、rate、freeze、offline、quality 或 all/any 子条件。

掩码非零且按位与非零命中，越上下界触发，返回阈内迟滞带后计恢复。多级每级一条，等级取状态字典。检修角色仅抑制通知，仍记录事实。分发变化阈值不得复用，监控禁止替代设备保护。

**操作与录波。** operation 的 start、stop、reset、restart、mode、limit、release 映射唯一 Commander 任务及物理输出，固定码与区间设值互斥，权限、互锁和独立反馈必填。

release 使用明确解除码，禁止猜测零值。recording 由 alarm.recording_id 触发，点集按角色冻结，采样周期不得快于源，前后窗之和不得超过上限，容量及天数均为正。

**逻辑资源。** resource 引用同类型 `inst_infrastructure`。实时 Redis 的 `db_index`、`key_prefix` 从 `inst_sink_ext_redis` 投影，目标和分发须一致。

缓存强制配置库、非空独占前缀、TTL、字节限额及每秒速率。库号须经连接探测，Cluster 仅允许 0。共享实例禁止重叠或互为前缀的写域。

namespace 对应 NATS 账号、Kafka 集群或 TDengine 库，Subject、Stream、消费者、Topic 与表按原有规则派生。

binding 以 consumer、purpose、`resource_id` 唯一，access 限 read、write、subscribe、publish，凭据仅存引用。

消费者可多绑，同用途单一实时来源，跨场共享物理实例须各自授权。旧端点与引用矛盾时阻止发布。缺少 business + reliable Kafka 分发时 EE 禁止启用，保留原 protocol 分发并为业务值派生独立目标。

### 8.1.17 Views：完整 View 查询定义（28）

<p class="table-caption">表 8-55 Views：完整 View 查询定义（28）</p>

| View | 分类 | 读取用途 |
|---|---|---|
| `dev_farm_view` | dev | 实体与协议关联信息 |
| `inst_device_view` | inst | 实体与协议关联信息 |
| `inst_sink_view` | inst | 实体与协议关联信息 |
| `pt_table_view` | pt | 实体与协议关联信息 |
| `serv_collector_view` | serv | 单 Service 一行 |
| `serv_commander_view` | serv | 单 Service 一行 |
| `serv_configuration_view` | serv | 单 Service 一行 |
| `serv_data_generator_view` | serv | 单 Service 一行 |
| `serv_gateway_view` | serv | 单 Service 一行 |
| `serv_sink_view` | serv | 单 Service 一行 |
| `serv_storage_farm_view` | serv | 多行明细，单读事务组合 |
| `serv_storage_view` | serv | 单 Service 一行 |
| `serv_energy_manager_view` | serv | EnergyManager 服务及所属 Farm |
| `serv_energy_manager_mode_view` | serv | 模式强类型参数行 |
| `serv_energy_manager_policy_view` | serv | 分配策略行 |
| `serv_energy_manager_device_view` | serv | 单机绑定行 |
| `serv_energy_manager_point_view` | serv | 测点映射行 |
| `task_collector_view` | task | 多行明细，单读事务组合 |
| `task_commander_view` | task | 多行明细，单读事务组合 |
| `task_data_generator_view` | task | 多行明细，单读事务组合 |
| `task_delivery_view` | task | 多行明细，单读事务组合 |
| `serv_energy_evaluator_view` | serv | 评价服务 |
| `serv_evaluation_basis_view` | serv | 依据版本 |
| `serv_evaluation_rule_view` | serv | 条款规则 |
| `task_evaluation_view` | task | 评价任务 |
| `serv_energy_trial_view` | serv | 试验方案 |
| `serv_domain_policy_view` | serv | 作用域、版本和类型化策略载荷 |
| `task_gateway_view` | task | 多行明细，单读事务组合 |

本组数据对象统一按本章的完整原生配置结构创建。

### 8.1.18 Trigger：完整约束定义（56）

Trigger 只实现实际定义过的物理约束。不能把应用层跨 Farm/协议类型/完整性验证当作数据库已严格实现；必须审查触发器是否覆盖 INSERT、UPDATE 和相关外键字段变更。

本组数据对象统一按本章的完整原生配置结构创建。

**Gateway 角色归属约束**：`serv_gateway` 与 `task_gateway` 记录 Service/Task/Device 及其监听地址，不另外引入内容重复、可能漂移的 `G1/G2` 角色列。

G1/G2 角色由正式 `deploy/compose.yaml` 的服务实例标识（`G1_SERVICE_ID`、`G2_SERVICE_ID`）及各自独占的 `plant_control`、`device_field` 外部工业网络绑定确定：两标识不得相同，每个 Task 的 `gateway_id` 必须关联对应 Service，监听 IP 必须归属于该角色工业网络，交叉角色配置必须在启动前被拒绝。

Configuration 的数据库 FK/一致性校验负责服务、Task、Farm、设备引用闭合；只有部署/CLI 可见工业网络和服务身份，应由其负责最终 G1/G2 角色校验，不能要求仅有 SQLite 的 Configuration 自行判断现场网络。

正式 DEP-UC-002 与部署预检专用 DEP-UC-008 必须负向验证角色交换、错网段、同标识和非法 Task 绑定；

DEP-UC-004 专注手动 Compose 与 CLI 的正向等价性。设计不增加冗余角色字段，也不宣称现行 Schema 已含角色。

## 8.2 SQLite 当前配置与一致性查询

数据库直接保存当前业务配置；唯一 Schema 版本字段为 `meta_db_version.version`，配置一致性由所有正式业务 View 的全局 `config_hash` 表示。

第 8.1 节为唯一数据模型定义，本章不再复制 YAML Repository、版本目录、Deployment、Candidate 或 Bundle 表模型。

配置导出结果是结构化数据而非 YAML 文件。查询由规范化源表和只读 View 组成；主 View 一 Service 一行；Task/设备/测点采用独立明细 View。

**运行投影。** 业务闭包按 `service_id`、风场及任务解析 bindings，先构建 resources 再装配 consumers。

RuntimeSinkTarget.target_parameters 按原列名承载 `db_index`、`key_prefix`、`write_timeout_ms`，RuntimeDeliveryTask 引用 `sink_id`。

EM 的 `redis_endpoint` 和 `redis_key` 由同一目标及角色派生，库号、前缀由 ResourceSpec 提供。

Commander 只取设备操作、互锁、状态、反馈与只读绑定；EE 只取规则依赖的角色、质量、参数和曲线。Web 以正式快照装配全部授权策略。

ServiceRuntimeConfigResponse.policies 与 oneof 同时切换，模块不得丢弃外层策略后只保存内层消息。

未引用的空策略集合合法，明确需要的角色或绑定缺失则阻止相应任务启用。部署四表和两视图不注册通用资源 CRUD，随整库校验。管理地址、受管标志和探测结果不进入策略载荷。

**规则字段。** RuleOptions.settlement 第 7 字段采用 EE 的 Settlement。除普通价格档外，fixed 使用 `fixed_minor`，contract 使用递增 `period_edges_ms`。

时段、计量边界、分档、费率、封顶、连续判定、最低覆盖和证据按同名 Proto 字段投影。比率限 0～1，计量方向与计价单位必须一致。涉及金额但缺计价依据时禁止发布为正式结算任务。

## 8.3 全局 View Hash 与同事务类型化装配

全局内容哈希的输入、规范化排序、空值与二进制序列化及返回语义由第 7.2.1 节唯一确定；本节只规定实现边界：在一个 SQLite 一致性只读事务内完成所有正式业务 View 的 Hash 与目标服务 DTO 组装。

源表和视图必须匹配第 8.1 节的完整模型，任何 Schema 缺失或 DTO 引用不闭合均整包失败。View Schema 发现只暴露白名单元数据，不参与内容哈希。

## 8.4 运行状态与故障恢复

**发布前校验。** PFR 来源、目标类型、模式和 AGC 混合系数作为同一配置检查。内部仅允许增量模式 1，混合系数初始为零。对各 Commander 实例按单次最大并行请求所需写点数检查批次容量。拒绝非法组合时保留原生效配置。配置服务重连后分别检查依赖可用性与已应用摘要，未完成核对不宣称已恢复。

<p class="table-caption">表 8-56 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 从工作库装配完整有效视图，核对任务、设备、目标与资源上限。 |
| 正常运行 | 单事务校验并发布快照，保留不可变历史任务定义。 |
| 依赖异常与恢复 | 数据库失联停止发布，现有消费者按最后有效快照运行，恢复后核对实际摘要。 |
| 过载与限流 | 串行处理写事务，超限显式拒绝，限制历史查询分页。 |
| 停止与中断 | 停止新写，提交或回滚完整事务，未提交草稿不对外生效。 |
| 重启与重放 | 只读已提交状态，结果不明先查操作及摘要，禁止启动时迁移旧库。 |
| 配置切换 | 同批变更队列预算、目标和任务，检查总量及单位，回退重新校验并发布。 |
| 观测与人工处置 | 报告活动摘要、失败字段、运行差异，冲突需重新装配。 |
| 故障验证 | 提交前后中断并尝试写入禁用字段，核对原库、工作库、视图与消费者摘要。 |

**实现取舍。** 删除失效的恢复审批参数及映射、旧模板和别名，保留业务历史任务、审计与必要的外部协议标识。

**Web 设置与存储。** 每个 `serv_sink` 实例只有一份缓存配置。内存上限映射 `buffer_max_bytes`，目标时长映射 `buffer_seconds`，最长保留时间映射 `max_age_seconds`，排空时间映射 `drain_timeout_ms`。

容量以整数 bytes 持久化，页面使用 MiB，1 MiB 对应 1 048 576 bytes。拒绝非正值、非整字节、数值溢出、保留时间小于目标时长及超过已配置实例可用预算的变更。

既有字节值在无编辑时原样保留。无可用资源观测时标记未知，不用虚构的主机容量代替配置校验。

**配置与资源预算。** 以 Configuration 的 `serv_sink` 为进程预算权威来源，按活动历史分发的设备数、采样周期和分发倍数计算每秒预计记录数。按任务分配条数与字节，所有任务连同在途及编码开销之和不得超过实例限额。启动时给出分配结果和实际可覆盖时长，不预分配全部载荷。目标身份由现行 Kafka 绑定提供。

以下为建议初始值，供带载验证，不能据此修改正式验收门槛。新增 `buffer_seconds` 默认 60 秒，用于推算条数上限。

`buffer_max_bytes` 为实例正整数字节上限，交付配置须按实例资源明确给出。`max_age_seconds` 为从原采样时刻计算的最大保留秒数，须显式配置且不小于缓存目标时长。

超龄不能因重启或重试刷新。`drain_timeout_ms` 默认 5000，受总停机期限约束。

继续使用 `replay_max_rate_per_second` 表示每秒回放记录硬上限，取该值与预计正常速率的 20% 中较小者，允许小数令牌累积到一条。

新数据待发与在途占用按条数和字节较高比例计算，达到 70% 暂停，降至 30% 及以下且有空闲资源才恢复。积压本身不计入该暂停条件，避免永久停摆。

另以总内存硬限约束预读，满时先释放可发送的内存积压。沿用 `replay_starvation_alarm_seconds`、`retry_base_ms`、`retry_max_ms` 与源侧 `ack_wait_seconds`，不重复引入同义参数。

单实例同时只允许一个回放小批。删除固定枚举 `transient_retry_policy`、`permanent_error_action`、`replay_max_inflight`、`dedup_key` 及其各层透传。

新字段仅由 `serv_sink_view` 投影，统一进入运行配置、摘要、发布校验和交付库。历史任务及现行外部协议字段不随之删除。

**离线配置转换。** 仅在只读源库的独立副本上处理明确定义的输入结构。识别完整目标结构、含 `gateway_task_id` 的 Commander 结构及 EM 分阶段周期结构。

运行服务不按输入布局分支启动。仅离线工具可读待转换字段。删除 Sink 退出快照容量列，其他实例参数不变。由操作者指定控制周期，保留查询周期，剔除分阶段调度和 EE 采样字段，未知选项拒绝。

完成结构、映射唯一性、外键、完整性及控制权核查后发布新路径。混合结构、重名或失败时保留原库与原部署。

**控制并发。** 复用 `serv_commander` 的 `max_concurrency` 与 `max_batch_size`，前者限制独立设备并发，后者限制一次提交点数。连续设定资格由任务有效配置及控制点类型确定，配置切换时刷新索引，不能通过请求号自行提升权限。

## 8.5 控制能力来源

**控制能力来源。** 从设备实际绑定的点表、业务点及授权映射确定绝对有功和无功设定资格。禁止凭协议、调用参数、字符串后缀或数值类型推定。

未声明、映射不明及带操作身份的请求使用保守串行策略。IEC104 控制点按互操作清单分别配置 `command_mode` 与 confirmation。

监视点禁止配置这两个字段，设备不匹配须在调试时显式报告，不自动降级。

# 9. 配置设计

**标准生产种子与现场差量。** 发行库 `deploy/windhub_configuration.sqlite3` 是标准型号、点表、任务及关联关系的权威配置。

风机按型号和数量批量实例化，储能按项目需要扩展。每场默认预置一组 AGC/AVC、快频快压、升压站测控和场站公共测量逻辑点表，集控按需启用。

固定的是业务定义和默认映射。允许同一物理装置承担多个功能或多个装置分担功能，按真实采集来源去重，禁止重复采集。

两个控制场景共享设备类型、型号、实例、协议点表、采集任务和历史分发。AGC、AVC 和升压站默认使用 IEC 60870-5-104，PFR、PVR 和 INR 默认由一台快速控制装置提供，采用 Modbus TCP，并网点测量独立采用 Modbus TCP。

风机按型号绑定现场协议，标准模板采用 Modbus TCP。设备合设时合并采集来源，禁止同一物理端点按功能重复采集。现场地址、公共地址和量程须与装置点表核对。

<p class="table-caption">表 9-1 标准配置对象的发行条件</p>

| 标准配置对象 | 发行前必须具备的内容 |
|---|---|
| 风机与储能 | 已验证型号、设备模板、采集地址规则、独立反馈、命令边界及可调条件 |
| 场站公共部分 | 固定业务点、质量与时效、协议点表、逻辑来源、分发范围和可选功能依赖 |
| 运行绑定 | Collector、Sink、G1、Commander、EM、EE 及隔离模拟场景相互可解析的设备、任务、点序及目标身份 |

**批量变更。** 标准同型号项目允许仅输入风机数量和 IP 列表或起始 IP 规则生成候选。核验地址范围、重复 IP 与协议单元组合、端口占用及地址溢出。

既有实例按稳定身份保留，排序或改 IP 不得重排机号。缩容显式列出退出设备，保护在途控制、未决可靠责任和原冻结定义。新增实例一次派生分组、采集、分发、命令与反馈、EM 参与范围、EE 解释绑定及 G1 对照表。相同输入重复预览不得新增身份。关键解释变化创建新任务，保留历史。

**发布前校验。** 逐点检查可读性、输入唯一性、冻结列序、倍率、符号、上下限、时效、读写隔离、动作与目标成组关系。输出逐设备差异及可定位的冲突。校验失败保持原配置。现场只核实实际接线、型号、端点、容量、安全限值、授权等项目差异，不要求实施人员推导寄存器或编辑数据库。

## 9.1 Service 配置

Configuration 与 CLI 分别拥有独立 Bootstrap YAML；本服务仅从 `deploy/configuration.yaml` 加载自身引导，管理员凭据从环境变量注入。业务服务不得读取该 YAML 或直接持有 SQLite。

<p class="table-caption">表 9-2 Bootstrap 配置参数及校验</p>

| 配置字段 | 类型与单位 | 合法域/缺失语义 | 生效机制 |
|---|---|---|---|
| `service_id` | string | 非空，与 `serv_configuration` 身份一致；非法拒绝 READY | 冷启动；身份改变需重启 |
| `hostname` | string | 必须为 `configuration`，不允许 IP 或其他别名替代 | 冷启动校验；不允许 Reload 改名 |
| `bind_host` | string/网络地址 | 部署网络内合法且可绑定的 gRPC 监听地址；与 hostname 分离 | 冷启动；监听改变需重启 |
| `port` | uint32/TCP端口 | 默认 50051，合法范围 1～65535；修改时服务与客户端必须一致 | 冷启动；变更需重启 |
| `sqlite_path` | path | 受控可访问持久路径，不得越权；路径不进入公共配置载荷 | 冷启动；路径变更需重启 |
| `max_request_bytes` | uint32/B | 正整数、有界，须满足有效请求尺寸；具体部署上限需记录 | 显式、安全 Reload 或重启 |
| `max_concurrent_queries` | uint32/并发数 | 正整数且不超过部署资源预算 | 显式、安全 Reload 或重启 |
| `page_size` | uint32/行 | 正整数、有界 | 显式、安全 Reload |
| `max_workers` | uint32/执行单元 | 正整数；不可中断在途任务 | 安全切换，否则重启 |
| `WIND_HUB_CONFIGURATION_ADMIN_TOKEN` | ASCII字符串/环境变量 | 至少32个可打印字符，非法或缺失拒绝启动，禁止写入 YAML/日志/业务 View | 启动或受控轮换 |

未冻结的容量上限必须由实际部署配置显式约束并记录，不能以“正数”替代部署规模验收。Common.GetConfig 只返回最后成功应用的脱敏强类型 Bootstrap，不返回候选配置或令牌。

Bootstrap 的 `hostname` 固定值属于全系统寻址不变量；SQLite 底层非空约束不代替 Configuration 服务在启动、写入和恢复时的业务规则验证。原 Schema 版本保持不变。监听与访问分别按 `bind_host`、`hostname` 解释。

## 9.2 业务配置

业务配置唯一权威为 SQLite 规范化源表，全部28个正式只读 View 参与全局 Hash；第8.1节定义源表和 View，第7章定义查询/维护 RPC。

业务 Service 仅通过 `GetServiceRuntimeConfig(service_type,service_id)` 获得同一读事务的类型化 DTO 与全局 `config_hash`。

EnergyManager 的强类型 `EnergyDeviceBinding` 完整物理参数存储于既有设备 options BLOB，`dev_model` 只作为型号及点表身份权威；

不再存在无法解析的能力/理论功率/指令映射 ID。详细闭合校验见 §8.1.15.2（1）～（3）。

<p class="table-caption">表 9-3 业务配置操作与校验责任</p>

| 操作 | Configuration 当前配置 | 已运行业务 Service 生效状态 | 本服务 Bootstrap |
|---|---|---|---|
| 查询 View/运行配置 | 不改变 | 不改变 | 不改变 |
| UpdateResources 提交 | 依据正式 View 重新计算 Hash | 不自动 Reload | 不改变 |
| RestoreDatabase 成功 | 原子替换库并更新当前权威 Hash | 旧配置及 Hash 保留，等待显式 Reload | 不改变 |
| 下游 Service 的 Common.ReloadConfig | 不改变 | 安全应用成功后才更新其生效 Hash | 不改变 |
| 本服务的 Common.ReloadConfig | 不改变 | 不影响其他 Service | 仅安全切换自己的 Bootstrap |

数据库 Schema 版本 `wind-hub` 不充当业务配置修订标记；不提供 Candidate、自动广播或应用层配置历史仓库。

## 9.3 配置模型与完整性

启动、Restore 及 RuntimeConfig 查询必须验证 Schema 唯一版本、全部正式 View、FK/跨 Farm 关系、DTO 完整闭包及 Hash 与同一事务快照的一致性。

对 EnergyManager 附加验证新 BLOB 的类型、旧 `reserved` 编号禁止、设备模型实参、权限点映射与安全上界；

写入、Restore 和查询均不得放过残缺或未知参数。失败应整包拒绝，不得使用残缺 DTO 或混合不同数据库快照。发行 Seed 与运行实例隔离，实例变更不得回写 `deploy/windhub_configuration.sqlite3`。

本服务 Common.GetConfig 返回最后成功生效的脱敏 `ConfigurationBootstrapConfig`，其 `config_hash` 按 Common 公共契约 使用当前权威业务 View 的全局摘要；

`config_loaded_at` 代表 Bootstrap 最近成功应用的时刻，不是业务配置生效时间。本服务 Common.ReloadConfig 仅影响自身 Bootstrap，路径/监听等不安全热更的资源返回 `RELOAD_RESTART_REQUIRED` 并保留旧值。

其他业务 Service 的应用状态必须通过其实际 GetConfig/GetServiceStatus 证明。

非法身份、View、分页、外键、授权或文件恢复必须返回明确错误；无法验证数据库不得 READY；受控恢复失败必须复核旧库并阻止半替换成功。完整验收条件参见第10章。

## 9.4 控制与查询时基

服务只配置 `control_period_s` 与 `query_period_s`，均为正有限秒，站场基线各 0.2 s。

状态、目标、分配、联合校核、一次批量提交共用一个单调时钟控制槽。查询按独立时基运行，慢查询不占用控制槽。 Redis 读取使用控制时基。

不使用独立模式与分配时钟或事件调度枚举，不符合契约的 BLOB 拒绝载入。配置切换在安全边界完成，撤权即时生效。

## 9.5 控制配置预检

给同一 Commander 的单请求累计启用写点，逐服务核对 `max_batch_size`。等待额度的单位为批，均为正整数，全局不少于单设备。一个双通道请求只占一个等待批次。场站装配、配置服务与运行时采用同一计数方式，不得用待处理点数代替批次。

## 9.6 控制角色配置

Commander 不配置审计消息地址、发布重试或历史清理。保留安全库路径、容量、事务超时及设备执行限制。模拟器不配置输出积压批数、录制开关或录制目录。既有用户库仅离线备份后迁移。

## 9.7 运行记录配置与校验

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 9-4 运行记录配置与校验</p>

| Input | Output |
|---|---|
| 模块字段、维度上界、任务参数、风场、设备排列、测点、构建及算法配置 | 不可变布局、实例映射、任务及 Kafka 到 TDengine 映射 |

发布前校验名称唯一、整数范围、维度乘积和位图后的最大长度。布局与配置分别按内容生成标识，碰撞拒绝。历史资源至少保留至最后关联记录到期。

在配置管理锁内读取 SQLite 一致快照。每个发布目录绑定一个风场，设备按启用实例 ID 排序，测点字典覆盖业务点、协议点、模型输入和信号角色。配置摘要包含全局配置、设备顺序、字典和轴映射。每次业务配置变更后须重新发布对应任务。任务目录是独立的持久化配置，须与配置库共同备份，禁止删除仍有数据引用的历史文件。

## 9.8 场站功率选源配置

<p class="table-caption">表 9-5 场站功率选源配置</p>

| 配置路径 | 类型与默认值 | 校验与生效 |
| --- | --- | --- |
| `EnergyStartupControlPolicy.farm_power_source` | `FarmPowerSource`，字段 4，默认 `GRADIENT` | 只接收声明的枚举，非法值拒绝整份候选 |
| `startup_control_policy` | 规范 Protobuf BLOB | 空载荷不授予启动许可，选源策略不改变控制权 |
| `service.startup_control_policy` | 运行参数投影 | P、Q 使用同一策略，分别判定测量有效性 |

[EnergyManager 设计](EnergyManager_软件设计.md)定义候选来源、降级和恢复。测点位置与选源策略分别校验。升压站备用测点的测量口径和功率正方向必须与并网点一致，不能仅凭单位相同判定可替代。

# 10. 测试与验收

**联合功能复验。** 核验 EM 两个服务周期、EE 实测时间窗口以及 Sink 现有拉取上限。模式和策略旧调度字段不得投运。初始库与测试样本分别检查，禁止覆盖现场工作库。

**独立验证。** 在无网关记录的场站创建控制任务，核对 DTO 的字段 7 和有效状态。重复设备、无效点、非法类别、权限扩大、跨场迁移必须被拒绝。校验 SQLite 外键、控制视图、离线副本和浏览器原生库一致。任务字段 4、运行配置字段 5 永久保留编号，不再传输路由。

遵守冻结《软件设计模板.md》UR–UC–TC 多对多追溯要求，测试设计与实际执行结论分离。

## 10.1 测试范围与环境

**模块独立验收（本章 TC 的默认且强制归属）**：真实 Configuration 进程、SQLite 正式业务 View、完整事务/备份/恢复、正式 gRPC 和授权；

Collector、Sink、EnergyManager 等业务客户端允许契约 Mock/Fake，不要求部署真实下游模块；

配置 Hash、DTO、事务回滚和服务自身资源完整性必须由真实 Configuration 与真实 SQLite 验证。

**系统测试责任边界**：Configuration→业务模块的真实 Reload 四态与跨模块 Hash 同步归跨模块测试；本模块仍须独立验证 DTO/Hash、版本兼容、静态归属合法性及 Restore 后校验等自身责任。

**证据与门禁**：本模块 TC 覆盖第 1/2 章所列正常、边界、异常及恢复工况，按 `tests/configuration_service/` 的 unit/module 范围执行；

形成 TC→pytest nodeid、Fixture/Mock 契约、真实依赖及观测证据映射。原 TC 中出现真实上下游**业务 Service** 联调步骤或端到端读回的，按本节责任划入 `tests/cross_module/` 或 `tests/e2e/`，不作为模块 PASS 的必要前置；

本模块生产逻辑、真实协议 Adapter 必测证据和资源安全判据不可裁剪。Module PASS 可进入下一模块开发，跨模块/E2E 按系统门禁单独裁决；NOT_RUN/SKIPPED/XFAIL 均不得冒充 PASS。

## 10.2 用例测试与验收

每项 TC 独立编号，以完整业务用例为覆盖对象，可跨 UC 复用；每项 TC 覆盖关联 UC 的正常、边界、异常与恢复工况。

### 10.2.1 TC-01 启动、服务健康与自身配置

<p class="table-caption">表 10-1 TC-01 完整测试验收</p>

| 字段 | 必需测试和可观察判据 |
|---|---|
| 测试用例及关联 | CFG-TC-01；CFG-UC-01、CFG-UC-02；UR-01、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Configuration RPC、SQLite 正式 View/Seed；适用时与真实业务 Service 跨模块测试 |
| 前置条件 | 隔离的数据库及业务 View、已确定权限和 Schema 标识；记录测试开始时全局 `config_hash` |
| 工况与输入 | 正常、边界：合法 Seed/单行 Schema 版本；损坏库、版本不兼容、缺令牌、Bootstrap Reload、停止与重启；固定 hostname、错误 hostname、DNS 失效/恢复、服务重建后 IP 变化；全部异常 CFG-UR01-E01～E04，按第 1、2 章的需求及场景触发；移除异常后恢复完整用例 |
| 执行步骤 | 1）记录原库和进程资源；2）分别启动合法、损坏与不兼容库；3）调用 Common 健康和配置 RPC；4）注入授权失败及 Bootstrap Reload；5）修复依赖、重新启动并核对连接与 Hash。 |
| 执行与观测 | 经真实管理/查询 RPC 完成业务操作，记录事务、响应、View/DTO/Hash、拒绝及恢复前后的实际状态 |
| 验收判据 | 固定 hostname 为 `configuration`；其他名称的 Bootstrap 拒绝 READY，业务 Service 只能通过固定名称连接；DNS/网络故障不得退回硬编码 IP；服务 IP 变化而名称不变时客户端重连恢复；合法才 READY；坏库不自行迁移/覆盖；权限失败无数据泄露，不自动触发业务 Service Reload；第 1 章所列全部异常不得出现非法部分结果与不受权副作用，恢复后状态/Hash 必须一致 |
| 证据要求 | SQLite 输入/输出快照、事务及 RPC 日志、Schema、全局 Hash、故障注入、源码 SHA、恢复记录；验收结果另存独立报告 |

### 10.2.2 TC-02 查询当前完整类型化业务配置

<p class="table-caption">表 10-2 TC-02 完整测试验收</p>

| 字段 | 必需测试和可观察判据 |
|---|---|
| 测试用例及关联 | CFG-TC-02；CFG-UC-01、CFG-UC-02、CFG-UC-03；UR-01～UR-03 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Configuration RPC、SQLite 正式 View/Seed；适用时与真实业务 Service 跨模块测试 |
| 前置条件 | 隔离的数据库及业务 View、已确定权限和 Schema 标识；记录测试开始时全局 `config_hash` |
| 工况与输入 | 正常、边界：完整 RuntimeConfig DTO/全局 View Hash；EnergyManager 能力矩形/圆域、风机曲线、光伏模型、P/Q 指令语义、点映射、PFR 偏置/变化限速、LP/QP 目标与权重；非法模型参数、含禁用字段的 BLOB、未知 Service、跨 Farm/悬空引用、View Schema、并发修改；全部异常 CFG-UR02-E01、CFG-UR02-E02、CFG-UR02-E03、CFG-UR02-E04，按第 1、2 章的需求及场景触发；移除异常后恢复完整用例 |
| 执行步骤 | 1）在同一事务查询正式 View 与 Service DTO；2）独立计算全局 Hash；3）注入跨 Farm、悬空引用和非法 View；4）并发修改数据库再查询；5）恢复有效数据并比较返回闭包。 |
| 执行与观测 | 经真实管理/查询 RPC 完成业务操作，记录事务、响应、View/DTO/Hash、拒绝及恢复前后的实际状态 |
| 验收判据 | 所有业务 View 和 DTO 同事务一致，Hash 可复算；EnergyManager 强类型配置与 专用协议 Descriptor、范围、点/设备关联完整一致，模型缺失、旧保留字段或非法映射整体拒绝；非法引用整体拒绝、不读取/暴露原始源表；第 1 章所列全部异常不得出现非法部分结果与不受权副作用，恢复后状态/Hash 必须一致 |
| 证据要求 | SQLite 输入/输出快照、事务及 RPC 日志、Schema、全局 Hash、故障注入、源码 SHA、恢复记录；验收结果另存独立报告 |

### 10.2.3 TC-03 原子维护配置资源

<p class="table-caption">表 10-3 TC-03 完整测试验收</p>

| 字段 | 必需测试和可观察判据 |
|---|---|
| 测试用例及关联 | CFG-TC-03；CFG-UC-02、CFG-UC-03；UR-02、UR-03 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Configuration RPC、SQLite 正式 View/Seed；适用时与真实业务 Service 跨模块测试 |
| 前置条件 | 隔离的数据库及业务 View、已确定权限和 Schema 标识；记录测试开始时全局 `config_hash` |
| 工况与输入 | 正常、边界：合法 CRUD、EnergyManager options BLOB 原子替换/非规范或旧式 BLOB 拒绝、全局 Hash 更新、SQLite 写锁冲突/外键/值域冲突、并发写、回滚及无关 View 改变；全部异常 CFG-UR03-E01、CFG-UR03-E02、CFG-UR03-E03，按第 1、2 章的需求及场景触发；移除异常后恢复完整用例 |
| 执行步骤 | 1）记录全部相关源表及 View；2）通过授权 RPC 执行合法 CRUD；3）分别构造唯一/FK/值域冲突、重复业务点映射、写事务锁竞争及可控 I/O 故障；4）对比事务前后的全部相关源表、View、Hash 与下游生效状态，验证失败零部分提交；5）解除故障后显式重新提交合法操作并验证一次原子提交。 |
| 执行与观测 | 经真实管理/查询 RPC 完成业务操作，记录事务、响应、View/DTO/Hash、拒绝及恢复前后的实际状态 |
| 验收判据 | 受控事务全成或全败；失败原库/Hash 不变，成功 Hash 从正式 View 更新，业务模块需显式 Reload；第 1 章所列全部异常不得出现非法部分结果与不受权副作用，恢复后状态/Hash 必须一致 |
| 证据要求 | SQLite 输入/输出快照、事务及 RPC 日志、Schema、全局 Hash、故障注入、源码 SHA、恢复记录；验收结果另存独立报告 |

### 10.2.4 TC-04 检查、备份与安全恢复数据库

<p class="table-caption">表 10-4 TC-04 完整测试验收</p>

| 字段 | 必需测试和可观察判据 |
|---|---|
| 测试用例及关联 | CFG-TC-04；CFG-UC-01、CFG-UC-04；UR-01、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Configuration RPC、SQLite 正式 View/Seed；适用时与真实业务 Service 跨模块测试 |
| 前置条件 | 隔离的数据库及业务 View、已确定权限和 Schema 标识；记录测试开始时全局 `config_hash` |
| 工况与输入 | 正常、边界：Check/Backup/Restore、损坏备份、Schema/引用非法、无权限、并发事务与停止；全部异常 CFG-UR04-E01、CFG-UR04-E02、CFG-UR04-E03、CFG-UR04-E04，按第 1、2 章的需求及场景触发；移除异常后恢复完整用例 |
| 执行步骤 | 1）对合法库做完整性检查和备份；2）隔离恢复并读回全部 View；3）注入截断、版本错误、外键损坏、权限失败、替换 I/O 故障；4）验证原库保护及状态；5）恢复后复测。 |
| 执行与观测 | 经真实管理/查询 RPC 完成业务操作，记录事务、响应、View/DTO/Hash、拒绝及恢复前后的实际状态 |
| 验收判据 | 备份可验证恢复；非法库拒绝替换并保留原库；Restore 不直接令业务模块新配置生效；第 1 章所列全部异常不得出现非法部分结果与不受权副作用，恢复后状态/Hash 必须一致 |
| 证据要求 | SQLite 输入/输出快照、事务及 RPC 日志、Schema、全局 Hash、故障注入、源码 SHA、恢复记录；验收结果另存独立报告 |

**TC-02 至 TC-04 的能量管理扩展。** 空库与有数据副本均检验五表五视图、枚举编号、空集 Hash、逐字段变更及回读。跨场绑定、错误级别、算法版本冲突与损坏 BLOB 均须事务失败。试验定义只交付指定 EM，EE 不得获得控制凭据。演练副本升级、导出还原及失败回滚，逐表比较原主键集合和引用闭包。

## 10.3 非功能验收与能力探索

以第 1 章已经确定的性能、容量、可靠性、安全等**定量强制指标**为优先标准；记录正式业务 View 数量、设备/点表规模、DTO 装配/Hash 计算、SQLite 事务与 Backup/Restore 的 P50/P95/P99、CPU/RSS、锁持有和并发一致性。

没有可信数值阈值时在**最多两轮优化或累计2小时优化编码，以先到者为限**探索正确方案，并以同一工况重复可达的稳定能力上限作为能力验收基线；安全、正确性、配置完整性与事务原子性不可放宽。

<p class="table-caption">表 10-5 非功能测量与裁决</p>

| 关联 UC | 必须测量的负载和方法 | 目标与结果 |
|---|---|---|
| CFG-UC-01～04 | 正式 SQLite/业务 View、业务 Service 规模、并发 CRUD 和 Backup/Restore；固定环境、时长与重复次数，记录平均值及 P95/P99 和峰值内存 | 既定阈值按正式负载裁决；无阈值按限时探索记录最终稳定能力上限和优化证据；实际结果在独立验收报告记录 |

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-6 UR–UC–TC 双向追溯矩阵</p>

| UR 与原始异常 | UC 与 SC | TC | 验收对象 |
|---|---|---|---|
| UR-01、CFG-UR01-E01～E04 | CFG-UC-01、CFG-UC-02；CFG-SC-01-N/E01～E04 | CFG-TC-01、CFG-TC-02 | 启动、固定名称、DNS 可达性、健康、鉴权及可信查询 |
| UR-02、CFG-UR02-E01～E04 | CFG-UC-02、CFG-UC-03；CFG-SC-02-N/E01～E04 | CFG-TC-02、CFG-TC-03 | View Schema、配置闭包、全局 Hash |
| UR-03、CFG-UR03-E01～E03 | CFG-UC-02、CFG-UC-03；CFG-SC-03-N/E01～E03 | CFG-TC-02、CFG-TC-03 | 事务完整性、并发与回滚 |
| UR-04、CFG-UR04-E01～E04 | CFG-UC-01、CFG-UC-04；CFG-SC-04-N/E01～E04 | CFG-TC-01、CFG-TC-04 | 版本、备份、安全恢复与停机 |

逐项核对所有 UR/UC 的正常、边界、异常及恢复分支。UR–UC、UC–TC 多对多；各 TC 的真实执行、结果和证据在独立报告中记录。

CFG-UR01-E04 由 CFG-UC-01 的 TC-01 注入主机名冲突和 DNS 中断，确认不进入 READY。修复后重新解析配置服务地址并复查实例与配置摘要。

## 10.5 验收结果与证据要求

逐 TC 及其关联 UC/SC 工况分别记录设计覆盖、测试实现、收集、实际执行和裁决；PASS/FAIL/BLOCKED/NOT_RUN 均需环境与源码 SHA、真实输入、异常/恢复时刻、实际 RPC/数据库输出作为证据。任何事务原子性、身份授权或数据完整性门禁失败均不得 PASS；未执行不算通过。

独立裁决按[总体设计](wind-hub_总体逻辑架构设计.md)第 6 章和[系统验收设计](wind-hub_系统集成与生产验收测试设计.md)第 6、16 章执行。
