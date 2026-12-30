<h1 class="title">Deployment 软件设计</h1>

<p class="subtitle">20261230 · wind-hub Deployment 软件设计</p>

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
    - 1.1.1 DEP-UR-01 部署源与发行物唯一性
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 DEP-UR-02 离线及可复核交付
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 DEP-UR-03 Ubuntu 与工业网络部署
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 DEP-UR-04 统一 Compose 业务部署
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 DEP-UR-05 Configuration 独立生命周期
      - 1.1.5.1 基本信息与触发方式
      - 1.1.5.2 业务流程
      - 1.1.5.3 业务规则
      - 1.1.5.4 关键约束
      - 1.1.5.5 可配置参数
      - 1.1.5.6 异常及处理
    - 1.1.6 DEP-UR-06 CLI 与手动部署一致性
      - 1.1.6.1 基本信息与触发方式
      - 1.1.6.2 业务流程
      - 1.1.6.3 业务规则
      - 1.1.6.4 关键约束
      - 1.1.6.5 可配置参数
      - 1.1.6.6 异常及处理
    - 1.1.7 DEP-UR-07 配置集中管理与生效
      - 1.1.7.1 基本信息与触发方式
      - 1.1.7.2 业务流程
      - 1.1.7.3 业务规则
      - 1.1.7.4 关键约束
      - 1.1.7.5 可配置参数
      - 1.1.7.6 异常及处理
    - 1.1.8 DEP-UR-08 部署安全、恢复与完整性
      - 1.1.8.1 基本信息与触发方式
      - 1.1.8.2 业务流程
      - 1.1.8.3 业务规则
      - 1.1.8.4 关键约束
      - 1.1.8.5 可配置参数
      - 1.1.8.6 异常及处理
    - 1.1.9 DEP-UR-09 EnergyManager 控制链运行
      - 1.1.9.1 基本信息与触发方式
      - 1.1.9.2 业务流程
      - 1.1.9.3 业务规则
      - 1.1.9.4 关键约束
      - 1.1.9.5 可配置参数
      - 1.1.9.6 异常及处理
    - 1.1.10 DEP-UR-10 共享 Deployment 应用服务
      - 1.1.10.1 基本信息与触发方式
      - 1.1.10.2 业务流程
      - 1.1.10.3 业务规则
      - 1.1.10.4 关键约束
      - 1.1.10.5 可配置参数
      - 1.1.10.6 异常及处理
  - 1.2 功能需求
  - 1.3 性能需求
  - 1.4 可靠性需求
  - 1.5 安全需求
  - 1.6 横切能力需求
  - 1.7 总—分一致性检查
- 2. 用例视图
  - 2.1 系统上下文图
  - 2.2 业务场景与完整用例
    - 2.2.1 DEP-UC-001 Ubuntu 安装与发行包校验
    - 2.2.2 DEP-UC-002 管理网络与工业网络隔离
    - 2.2.3 DEP-UC-003 Configuration 独立启动与引导
    - 2.2.4 DEP-UC-004 CLI 与 Compose 差量业务部署
    - 2.2.5 DEP-UC-005 备份恢复、升级与受控移除
    - 2.2.6 DEP-UC-006 构建和校验发行包
    - 2.2.7 DEP-UC-007 外部 DCEMS 与授权边界
    - 2.2.8 DEP-UC-008 部署前置校验及失败恢复
    - 2.2.9 DEP-UC-009 EnergyManager 真实控制闭环
    - 2.2.10 DEP-UC-010 共享 Deployment 业务操作
  - 2.3 关键业务交互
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
  - 5.5 裁剪与一致性要求
- 6. 物理视图（部署视图）
  - 6.1 部署拓扑及网络依赖
  - 6.2 配置、资源和故障域
- 7. 对外接口与通信契约
  - 7.1 接口分类与责任
  - 7.2 专用接口契约
  - 7.3 公共接口实现和错误映射
  - 7.4 关键接口时序
- 8. 专题技术设计
  - 8.1 发行、离线安装与升级
  - 8.2 安全预检与 TOCTOU
  - 8.3 备份、恢复与外部 DCEMS
  - 8.4 实际宿主机安装与部署操作
    - 8.4.1 主机调查和准备
    - 8.4.2 从 Ubuntu 官方系统安装 Docker Engine 与 Compose（联网）
    - 8.4.3 完全离线环境
    - 8.4.4 复制 Release 与校验
    - 8.4.5 初始化目录与网络
    - 8.4.6 独立启动 Configuration
    - 8.4.7 启动 internal 中间件或校验 external
    - 8.4.8 手动启动全部业务或选择模块
    - 8.4.9 CLI 启动与一键部署
    - 8.4.10 真实验收
    - 8.4.11 EnergyManager 完整启动与复核
    - 8.4.12 管理入口与评价服务
  - 8.5 发行与运行目录合同
    - 8.5.1 deploy/：唯一发布源
    - 8.5.2 release/：独立部署交付物
    - 8.5.3 安装后的运行目录
  - 8.6 运行状态与故障恢复
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 DEP-TC-001-01（DEP-UC-001）
    - 10.2.2 DEP-TC-002-01（DEP-UC-002）
    - 10.2.3 DEP-TC-003-01（DEP-UC-003）
    - 10.2.4 DEP-TC-004-01（DEP-UC-004）
    - 10.2.5 DEP-TC-005-01（DEP-UC-005）
    - 10.2.6 DEP-TC-006-01（DEP-UC-006）
    - 10.2.7 DEP-TC-007-01（DEP-UC-007）
    - 10.2.8 DEP-TC-008-01（DEP-UC-008）
    - 10.2.9 DEP-TC-009-01（DEP-UC-009）
    - 10.2.10 DEP-TC-010-01（DEP-UC-010）
  - 10.3 非功能验收与能力探索
    - 10.3.1 EnergyManager 专项工况（属于 DEP-TC-009-01）
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求





# 1. 软件需求

系统以唯一现行契约交付。文件、接口、服务、变量和自定义载荷使用业务名称。禁止按软件代次选择解码、迁移或启动路径。保留外部标准、依赖约束、配置发布身份、不可变任务历史及审计证据。空卷从原生种子原子初始化。非空库先验证结构、约束、完整性、外键和任务绑定，失败保持原件并拒绝启动。恢复使用同一契约下成组核验的副本。

允许加载项目本地构建的 DCEMS 和 TimescaleDB 镜像。记录构建来源、实际标签、文件摘要和加载后的镜像身份。预构建发行件遵守随附清单。本地构建产物单独登记，不以其他构建的固定版本或摘要作为准入条件。不得修改厂商清单。验证加载、许可、登录、三设备控制、撤控及 EE。切换采集前核对旧队列、流和消费位点，存在未封存责任时拒绝清理。

隔离仿真场站逐机核对 G1 离散输入。地址 12801（`emsLocalOnOff`）取自 `wtg_local_control`，地址 12806（`emsLocalActPowerEnableState`）取自 G2 离散输入 628（`wtg_local_active_enabled`）。生成场站包时任一来源错配均拒绝交付。保留 `wtg_p_enabled` 供能量管理使用，不得用于表示就地有功使能。切换时成套重新生成并验证采集、投递与网关配置，禁止原位修改已发布任务。现场接线按实际 PLC 点表独立核实。

默认 Compose 仅启动一个采集实例，沿用 collector 服务身份以保持设备绑定。空卷从只读种子在临时副本上编译并校验 2.4 任务后原子发布。已有旧库拒绝静默升级，停机备份后使用 compile_tasks.py 生成新库，核对分发、网关和评价引用后挂载独立卷。回滚时恢复成套旧镜像、配置与原卷，不得混用不同代际游标。

空卷使用原生种子，已有卷严格校验。先核实 G1 依赖，再开放实时出口。区分 RPC 存活和数据面就绪，部署乱序及重启不得清除历史责任。联合回滚须使用原卷及对应版本。

## 1.1 原始需求

### 1.1.1 DEP-UR-01 部署源与发行物唯一性

#### 1.1.1.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-01 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | 仓库根 deploy/ 是唯一部署源；单一 Compose 声明所有业务角色，构建上下文为仓库根目录。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.1.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.1.3 业务规则

仓库根 deploy/ 是唯一部署源；单一 Compose 声明所有业务角色，构建上下文为仓库根目录。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.1.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.1.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.1.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.2 DEP-UR-02 离线及可复核交付

#### 1.1.2.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-02 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | 发行包含可验证的自有 OCI 镜像、Compose、Bootstrap、SQLite Seed、manifest 和 SHA-256 校验；第三方 Vendor 镜像与许可不随包修改。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.2.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.2.3 业务规则

发行包含可验证的自有 OCI 镜像、Compose、Bootstrap、SQLite Seed、manifest 和 SHA-256 校验；第三方 Vendor 镜像与许可不随包修改。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.2.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.2.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.2.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.3 DEP-UR-03 Ubuntu 与工业网络部署

#### 1.1.3.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-03 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | 目标 Ubuntu 主机提供 Docker Engine/Compose；管理 Bridge、G1 plant_control、G2 device_field 相互隔离，现场网络在实际物理网口验收。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.3.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.3.3 业务规则

目标 Ubuntu 主机提供 Docker Engine/Compose；管理 Bridge、G1 plant_control、G2 device_field 相互隔离，现场网络在实际物理网口验收。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.3.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.3.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.3.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.4 DEP-UR-04 统一 Compose 业务部署

#### 1.1.4.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-04 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | 仅允许业务服务的显式组合选择；Configuration 与第三方中间件不被 CLI 隐式启动、停止或删除。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.4.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.4.3 业务规则

仅允许业务服务的显式组合选择；Configuration 与第三方中间件不被 CLI 隐式启动、停止或删除。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.4.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.4.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.4.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.5 DEP-UR-05 Configuration 独立生命周期

#### 1.1.5.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-05 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | Configuration 由运维独立部署、启动及恢复；恢复后业务配置生效必须显式 Reload，不允许部署入口替代配置权威。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.5.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.5.3 业务规则

Configuration 由运维独立部署、启动及恢复；恢复后业务配置生效必须显式 Reload，不允许部署入口替代配置权威。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.5.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.5.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.5.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.6 DEP-UR-06 CLI 与手动部署一致性

#### 1.1.6.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-06 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | CLI 与手动 Compose 在镜像、Service ID、配置源、环境、网络、卷和运行参数上一致，部署操作共享一套安全预检逻辑。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.6.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.6.3 业务规则

CLI 与手动 Compose 在镜像、Service ID、配置源、环境、网络、卷和运行参数上一致，部署操作共享一套安全预检逻辑。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.6.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.6.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.6.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.7 DEP-UR-07 配置集中管理与生效

#### 1.1.7.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-07 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | 所有业务 DTO 来自 Configuration SQLite，经同一事务的全局 config_hash 固化；CLI 与 Deployment 不持有第二份配置库。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.7.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.7.3 业务规则

所有业务 DTO 来自 Configuration SQLite，经同一事务的全局 config_hash 固化；CLI 与 Deployment 不持有第二份配置库。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.7.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.7.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.7.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.8 DEP-UR-08 部署安全、恢复与完整性

#### 1.1.8.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-08 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | 部署前检查输入、身份、网络、权限、物理所有权；失败拒绝、保留旧容器和数据，超时/中断不得绕开安全预检。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.8.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.8.3 业务规则

部署前检查输入、身份、网络、权限、物理所有权；失败拒绝、保留旧容器和数据，超时/中断不得绕开安全预检。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.8.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.8.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.8.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.9 DEP-UR-09 EnergyManager 控制链运行

#### 1.1.9.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-09 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | EnergyManager 作为独立业务角色运行，使用 Configuration、Redis、Commander，在独立授权下验证真控制闭环。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.9.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.9.3 业务规则

EnergyManager 作为独立业务角色运行，使用 Configuration、Redis、Commander，在独立授权下验证真控制闭环。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.9.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.9.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.9.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

### 1.1.10 DEP-UR-10 共享 Deployment 应用服务

#### 1.1.10.1 基本信息与触发方式

| 字段 | 定义 |
|---|---|
| 编号 | DEP-UR-10 |
| 触发 | 运维执行部署、预检、查询、发布或恢复操作 |
| 核心目标 | Deployment 是可直接 import 的 Python 应用模块，CLI 只负责交互和错误映射；应用模块不得依赖 CLI，也不新增独立 RPC/HTTP 进程或配置数据库。 |
| 输入 | 受控 Bootstrap、Compose、发行物、Configuration 当前 DTO 与明确操作参数 |
| 输出 | 可复核执行结果、拒绝原因、容器/配置身份与独立证据 |

#### 1.1.10.2 业务流程

校验操作权限与受控输入 → 校验 Compose/发行物及有效配置身份 → 校验实际资源与准入约束 → 执行允许的操作 → 独立观测结果。仅查询/规划操作不得产生任何 Docker 写入副作用。

#### 1.1.10.3 业务规则

Deployment 是可直接 import 的 Python 应用模块，CLI 只负责交互和错误映射；应用模块不得依赖 CLI，也不新增独立 RPC/HTTP 进程或配置数据库。 业务容器仅按显式服务名单操作。所有高风险写入以真实资源状态为准，不以命令受理、CLI 成功打印或配置文件内容单独宣称服务已就绪。

#### 1.1.10.4 关键约束

管理 Docker 的权限仅限授权宿主机与 `windhub-business` 项目；保留 Configuration 独立管理、数据卷、外部 Kafka/NATS/Redis/TDengine、第三方 DCEMS 不可变性。失败拒绝优于隐式修复，UNKNOWN 操作不得自动重发。

#### 1.1.10.5 可配置参数

Deployment 只接收调用方传入的 `DeploymentSettings`（Configuration Endpoint、Compose Path、固定 Project、需进行 TOCTOU 校验的输入文件集合）及操作参数；不读取 CLI YAML 或 CLI 环境变量。CLI 引导配置仅由 CLI 入口解析，Web Server 按独立引导和受控计划构造相同类型的设置。不得新增备用配置库或未经批准的远程协调服务。

#### 1.1.10.6 异常及处理

无效输入、未授权、配置缺失或变更、文件漂移、容器身份冲突、网络角色错误、超时与资源不可达均按 fail-closed 拒绝；对已执行原生命令记录退出码与真实资源状态，不擅自删除卷或推定回滚成功。

## 1.2 功能需求

| 编号 | 部署功能 | 约束 |
|---|---|---|
| DEP-FR-01 | 部署源与发行物唯一性 | 仓库根 deploy/ 是唯一部署源；单一 Compose 声明所有业务角色，构建上下文为仓库根目录。 |
| DEP-FR-02 | 离线及可复核交付 | 发行包含可验证的自有 OCI 镜像、Compose、Bootstrap、SQLite Seed、manifest 和 SHA-256 校验；第三方 Vendor 镜像与许可不随包修改。 |
| DEP-FR-03 | Ubuntu 与工业网络部署 | 目标 Ubuntu 主机提供 Docker Engine/Compose；管理 Bridge、G1 plant_control、G2 device_field 相互隔离，现场网络在实际物理网口验收。 |
| DEP-FR-04 | 统一 Compose 业务部署 | 仅允许业务服务的显式组合选择；Configuration 与第三方中间件不被 CLI 隐式启动、停止或删除。 |
| DEP-FR-05 | Configuration 独立生命周期 | Configuration 由运维独立部署、启动及恢复；恢复后业务配置生效必须显式 Reload，不允许部署入口替代配置权威。 |
| DEP-FR-06 | CLI 与手动部署一致性 | CLI 与手动 Compose 在镜像、Service ID、配置源、环境、网络、卷和运行参数上一致，部署操作共享一套安全预检逻辑。 |
| DEP-FR-07 | 配置集中管理与生效 | 所有业务 DTO 来自 Configuration SQLite，经同一事务的全局 config_hash 固化；CLI 与 Deployment 不持有第二份配置库。 |
| DEP-FR-08 | 部署安全、恢复与完整性 | 部署前检查输入、身份、网络、权限、物理所有权；失败拒绝、保留旧容器和数据，超时/中断不得绕开安全预检。 |
| DEP-FR-09 | EnergyManager 控制链运行 | EnergyManager 作为独立业务角色运行，使用 Configuration、Redis、Commander，在独立授权下验证真控制闭环。 |
| DEP-FR-10 | 共享 Deployment 应用服务 | Deployment 是可直接 import 的 Python 应用模块，CLI 只负责交互和错误映射；应用模块不得依赖 CLI，也不新增独立 RPC/HTTP 进程或配置数据库。 |

## 1.3 性能需求

部署规划和输入校验使用有界文件与 CLI 调用；Docker Compose config 解析最长 30 s、容器状态检查最长 15～20 s、配置 RPC 10～15 s，容器命令默认最长 120 s。外部系统超时必须失败并保留实际退出码。

## 1.4 可靠性需求

调用方构造 DeploymentSettings 时固定 Compose、.env 及调用方声明的附加输入文件的设备号、inode 与 SHA-256；本机 Compose 文件 `flock` 加锁后必须先核对这一基线，再完成配置 DTO/全局 Hash 预检，执行前再次核对输入文件指纹及 Configuration 全局 Hash。中断不得重新创建已有健康容器；启动使用 `--no-deps --no-recreate`。本机锁不能冒充跨主机 Owner Fencing。

## 1.5 安全需求

仅显式允许的业务服务、统一项目、授权 Docker Socket、受限 Configuration RPC；拒绝 Symlink Bootstrap/Compose/.env；禁止通过命令拼接执行 Shell，不允许 CLI 代管 Configuration、Vendor 或第三方基础设施。所有远程/跨主机归属能力必须先有单独批准的可信机制；缺失时不得声明跨主机部署安全通过。

## 1.6 横切能力需求

唯一全局 `config_hash`、Service ID 唯一性、Gateway G1/G2 工业网隔离、可追溯 CLI 退出码、独立运行日志、Common 九 RPC、部署与控制权审计。CLI 与部署应用层的异常语义独立于用户界面。

## 1.7 总—分一致性检查

部署源唯一、业务范围唯一、配置权威唯一、每项高风险操作均经预检；本设计完整覆盖 DEP-UR-01～10，直接依赖正式 Configuration、Common、CLI 与工业网接口，无自建独立管理 RPC。

**控制执行与验证边界。** 删除 Commander 反馈观察超时配置及专用监视资源。保留写前安全检查所需的实时源、受控凭据和最小读权限。快速测试使用独立临时目录、端口和项目，故障注入不得影响其他服务。

# 2. 用例视图

**最小部署。** 直连现场只选择实际使用的服务，不要求 G2、DG、测试日志卷或仿真凭据。外部调度按需选择 G1；仿真联调显式启用 simulation 组合。按实际角色提供令牌。验证单写者归属、旧进程退出及设备网络可达，跨主机切换须先隔离旧端。缺少独占证据不得带载切换。独立演练手工、CLI、Web 部署。

每场输出独立数据库、端口、命名空间和配置摘要。启用前核对实际挂载、工业源、回读与目标映射。调试远控不能继承到现场。厂商源码及原始资产只读，厂商数据文件只在交付副本派生。

**本阶段验收约定**

以本轮唯一运行标识登记引擎、项目、容器、镜像、网络、卷和回环端点。仅对已验证归属的临时实例执行故障和清理。项目名称不能单独证明所有权。常规业务按最小依赖部署，拓扑专项保留独立引擎和项目隔离。依次检查配置、服务就绪、业务读回、停机排空、保卷重启和重建，进程运行不足以证明就绪。

## 2.1 系统上下文图

**控制与恢复约束。** 向 Commander 显式传递反馈期限配置，默认 500 ms。PLC 使用业务协议连接，G2 额外使用一次性授权，不可用管理端口代替协议端点。单写者部署保留持久目录、现场访问隔离与换代围栏。

```mermaid
flowchart TB
  OP["授权运维用户"] --> CLI["CLI（Typer）"]
  CLI --> DEP["Deployment（共享应用模块）"]
  DEP --> CFG["Configuration Service（配置权威）"]
  DEP --> DOCK["Docker Engine / Compose"]
  DOCK --> BIZ["业务容器 / 网络 / 持久卷"]
  BUILD["deploy/ 发行与安装资源"] --> DEP
  VENDOR["DCEMS 与外部中间件"] -. "仅核验，不代管" .-> DEP
```

<p class="figure-caption">图 2-1 Deployment 上下文</p>

## 2.2 业务场景与完整用例

<p class="table-caption">表 2-1 UC、场景与验收关联</p>

| UC | 业务目标 | SC（N/E/R） | TC |
|---|---|---|---|
| DEP-UC-001 | Ubuntu 安装与发行包校验 | DEP-SC-001-N/E/R | DEP-TC-001-01 |
| DEP-UC-002 | 管理网络与工业网络隔离 | DEP-SC-002-N/E/R | DEP-TC-002-01 |
| DEP-UC-003 | Configuration 独立启动与引导 | DEP-SC-003-N/E/R | DEP-TC-003-01 |
| DEP-UC-004 | CLI 与 Compose 差量业务部署 | DEP-SC-004-N/E/R | DEP-TC-004-01 |
| DEP-UC-005 | 备份恢复、升级与受控移除 | DEP-SC-005-N/E/R | DEP-TC-005-01 |
| DEP-UC-006 | 构建和校验发行包 | DEP-SC-006-N/E/R | DEP-TC-006-01 |
| DEP-UC-007 | 外部 DCEMS 与授权边界 | DEP-SC-007-N/E/R | DEP-TC-007-01 |
| DEP-UC-008 | 部署前置校验及失败恢复 | DEP-SC-008-N/E/R | DEP-TC-008-01 |
| DEP-UC-009 | EnergyManager 真实控制闭环 | DEP-SC-009-N/E/R | DEP-TC-009-01 |
| DEP-UC-010 | 共享 Deployment 业务操作 | DEP-SC-010-N/E/R | DEP-TC-010-01 |

### 2.2.1 DEP-UC-001 Ubuntu 安装与发行包校验

<p class="table-caption">表 2-2 DEP-UC-001 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-001；DEP-SC-001（正常 `DEP-SC-001-N`、异常 `DEP-SC-001-E`、恢复 `DEP-SC-001-R`）；DEP-UR-01、DEP-UR-02、DEP-UR-03、DEP-UR-08 |
| 参与者与触发 | 发行管理员、受控 Ubuntu 主机；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 发布 manifest、镜像归档、SHA-256 校验单、主机权限与系统包；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 检查主机与软件来源→验证文件摘要→安装 Docker/Compose→验证加载镜像 ID 和发行标签→创建受控运行目录 |
| 输出与可观察结果 | 安装完成且归档文件、镜像 ID、运行目录和工具链可追溯 |
| 异常与恢复 | 坏包、错误本地标签或 digest 不一致直接拒绝；换回受信发行物后重新从失败步骤验收 |
| 对应验收 | DEP-TC-001-01；第10.2.1节含正常、异常和恢复观测要求 |

### 2.2.2 DEP-UC-002 管理网络与工业网络隔离

<p class="table-caption">表 2-3 DEP-UC-002 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-002；DEP-SC-002（正常 `DEP-SC-002-N`、异常 `DEP-SC-002-E`、恢复 `DEP-SC-002-R`）；DEP-UR-03、DEP-UR-08 |
| 参与者与触发 | 现场网络运维、Docker 主机；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 受控网卡、Bridge、device_field 与 plant_control 网段、两网关 Service ID；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 核对物理网口和地址→检查网段/路由冲突→分别创建网络→验证 G1/G2 网卡归属、跨网段隔离和授权连接 |
| 输出与可观察结果 | 网关在各自工业网、管理网共用受控 Bridge；现场网互不混用 |
| 异常与恢复 | 网口冲突、IP/路由错误、跨网越权拒绝；网络恢复后重新逐段验证，无权限自动修网 |
| 对应验收 | DEP-TC-002-01；第10.2.2节含正常、异常和恢复观测要求 |

### 2.2.3 DEP-UC-003 Configuration 独立启动与引导

<p class="table-caption">表 2-4 DEP-UC-003 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-003；DEP-SC-003（正常 `DEP-SC-003-N`、异常 `DEP-SC-003-E`、恢复 `DEP-SC-003-R`）；DEP-UR-05、DEP-UR-07、DEP-UR-08 |
| 参与者与触发 | 独立 Configuration 运维管理员；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | Bootstrap YAML、SQLite 现行结构 Seed、唯一 configuration DNS、管理员令牌和持久卷；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 核验卷所有权及网络→独立配置 Project 启动→检查 Schema/FK、Common READY 和权威 Hash→随后允许业务启动 |
| 输出与可观察结果 | Configuration 独立且唯一，记录真实生效配置、健康、日志和 Hash |
| 异常与恢复 | 无令牌、无效库、DNS/IP变更后重连失败不得 READY；恢复名称解析和合法凭据后重新查询，不由 CLI 启停 Config |
| 对应验收 | DEP-TC-003-01；第10.2.3节含正常、异常和恢复观测要求 |

### 2.2.4 DEP-UC-004 CLI 与 Compose 差量业务部署

<p class="table-caption">表 2-5 DEP-UC-004 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-004；DEP-SC-004（正常 `DEP-SC-004-N`、异常 `DEP-SC-004-E`、恢复 `DEP-SC-004-R`）；DEP-UR-04、DEP-UR-06 |
| 参与者与触发 | CLI 操作者、业务部署管理员；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 业务 Service 选择、合法配置闭包、镜像引用、已运行容器状态；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | CLI 与手动 Compose 采用同一 Project/服务列表→预检目标→跳过运行中容器→启动待启动容器→查询真实 Common READY |
| 输出与可观察结果 | 受管业务集合、镜像 ID、环境、Service ID 和部署后业务状态一致 |
| 异常与恢复 | 未知 Service、配置/依赖缺失与 Profile 误选拒绝；解除故障后只启动未运行对象，不能误启动 Configuration |
| 对应验收 | DEP-TC-004-01；第10.2.4节含正常、异常和恢复观测要求 |

### 2.2.5 DEP-UC-005 备份恢复、升级与受控移除

<p class="table-caption">表 2-6 DEP-UC-005 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-005；DEP-SC-005（正常 `DEP-SC-005-N`、异常 `DEP-SC-005-E`、恢复 `DEP-SC-005-R`）；DEP-UR-02、DEP-UR-05、DEP-UR-08 |
| 参与者与触发 | 授权运维与恢复管理员；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 备份归档、当前 Schema、升级镜像、持久卷及删除授权；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 备份并验证一致性→隔离恢复或替换发行镜像→检查配置 Hash/业务状态→只按独立 Project 删除授权对象 |
| 输出与可观察结果 | 恢复数据完整、业务可重建、外部中间件及 Configuration 不被误删除 |
| 异常与恢复 | 损坏备份、Schema 不兼容、在途写入未知或无授权均拒绝；修复后按独立恢复证据执行 |
| 对应验收 | DEP-TC-005-01；第10.2.5节含正常、异常和恢复观测要求 |

### 2.2.6 DEP-UC-006 构建和校验发行包

<p class="table-caption">表 2-7 DEP-UC-006 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-006；DEP-SC-006（正常 `DEP-SC-006-N`、异常 `DEP-SC-006-E`、恢复 `DEP-SC-006-R`）；DEP-UR-01、DEP-UR-02、DEP-UR-08 |
| 参与者与触发 | 发行构建负责人、隔离 Docker builder；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 仓库根源码、构建上下文、Dockerfile、依赖锁文件和发行配置；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 从仓库根构建单一 OCI 镜像→核验产物身份/版本→生成 release 和清单→以独立工具复核摘要与 Compose 参数 |
| 输出与可观察结果 | 可不依赖源码仓库安装的发行物与 manifest、镜像 ID、源码唯一性证据 |
| 异常与恢复 | 错误构建上下文、缺依赖、重复 deploy/src 或摘要不符拒绝交付；恢复正确源输入后重新构建 |
| 对应验收 | DEP-TC-006-01；第10.2.6节含正常、异常和恢复观测要求 |

### 2.2.7 DEP-UC-007 外部 DCEMS 与授权边界

<p class="table-caption">表 2-8 DEP-UC-007 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-007；DEP-SC-007（正常 `DEP-SC-007-N`、异常 `DEP-SC-007-E`、恢复 `DEP-SC-007-R`）；DEP-UR-08、DEP-UR-09 |
| 参与者与触发 | 运维管理员、外部 DCEMS 维护方；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 受许可 DCEMS、G1 工业输入映射、工业网络和独立 Vendor 控制权限；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 确认 Vendor 安装与授权边界→只校验真实工业协议读写→记录无权/无许可情况→验证不越界管理对方进程 |
| 输出与可观察结果 | 外部依赖状态与自身部署验收分开，不伪造 DCEMS 闭环成功 |
| 异常与恢复 | 无许可或物理网络不可用记录 BLOCKED；授权恢复才允许继续，不擅自修改 Vendor 镜像或授权 |
| 对应验收 | DEP-TC-007-01；第10.2.7节含正常、异常和恢复观测要求 |

### 2.2.8 DEP-UC-008 部署前置校验及失败恢复

<p class="table-caption">表 2-9 DEP-UC-008 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-008；DEP-SC-008（正常 `DEP-SC-008-N`、异常 `DEP-SC-008-E`、恢复 `DEP-SC-008-R`）；DEP-UR-03、DEP-UR-04、DEP-UR-05、DEP-UR-08 |
| 参与者与触发 | 运维审核人、CLI/Compose 受管部署；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 无效镜像、冲突网段、缺失依赖、无权操作和回滚条件；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 预检并计划变更→对非法输入提前拒绝→失败时隔离已创建资源→再次核验旧资源与持久数据 |
| 输出与可观察结果 | 拒绝原因、退出码和残留资源可观测，授权范围外不产生副作用 |
| 异常与恢复 | 预检不通过不得进入受管部署；只在前提恢复且旧对象完整时有界重试 |
| 对应验收 | DEP-TC-008-01；第10.2.8节含正常、异常和恢复观测要求 |

### 2.2.9 DEP-UC-009 EnergyManager 真实控制闭环

<p class="table-caption">表 2-10 DEP-UC-009 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-009；DEP-SC-009（正常 `DEP-SC-009-N`、异常 `DEP-SC-009-E`、恢复 `DEP-SC-009-R`）；DEP-UR-05、DEP-UR-08、DEP-UR-09 |
| 参与者与触发 | EnergyManager 运维、授权调度端、Commander/网关；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 有效运行配置、Redis 状态、独立 Commander 与 G2/DG 设备反馈、控制权策略；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 启动业务角色并验证配置→授权使能与目标→观察逐周期计算与设备设定→关联 Commander 受理/执行/设备反馈→测试 DCEMS 并存 |
| 输出与可观察结果 | 周期、指令、权限、执行结果与真实测量反馈可关联，运行错误不伪 READY |
| 异常与恢复 | Config/Redis/Commander 故障、过期值、UNKNOWN 写、控制权冲突阻断非法新指令；恢复后按新安全周期复核 |
| 对应验收 | DEP-TC-009-01；第10.2.9节含正常、异常和恢复观测要求 |

### 2.2.10 DEP-UC-010 共享 Deployment 业务操作

| 项目 | 规定 |
|---|---|
| 触发 | CLI deploy plan/validate/up/status/down，service compose |
| 正常 N | CLI 解析参数并委托 Deployment Application，返回相同 Compose 运行结果 |
| 异常 E | 配置漂移、Hash 变化、错误 Service ID 或 Compose 失败，应用抛出有类型错误，CLI 只映射终端退出码 |
| 恢复 R | 恢复合法文件和当前配置后重新预检，不复用旧 Hash，保证不删除旧容器、持久卷及外部服务 |
| 证据 | CLI 实际命令、Deployment 独立函数调用、docker inspect、Configuration Hash、受管容器 ID |

## 2.3 关键业务交互

```mermaid
sequenceDiagram
  participant U as 运维 / CLI
  participant D as Deployment
  participant C as Configuration
  participant E as Docker Engine
  U->>D: up(service IDs, config)
  D->>E: Compose config --quiet
  D->>C: GetDatabaseInfo + DTO（全量 Service ID / 网络）
  C-->>D: 同一全局 config_hash
  D->>D: flock + 文件指纹前后核验
  D->>C: GetDatabaseInfo 二次 Hash 校验
  D->>E: Compose up --no-deps --no-recreate
  E-->>D: 实际退出码
  D-->>U: 操作结果或明确拒绝
```

<p class="figure-caption">图 2-2 部署控制时序</p>

## 2.4 用例覆盖检查

DEP-UC-001～010 均有 N/E/R 场景和正式 DEP-TC-001～010 追溯；纯单元 Mock 不得替代真实 Docker/Ubuntu/工业网络验收。

# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

```mermaid
flowchart LR
  I["0 外部 CLI 请求"] --> P1["1 部署计划/选择"]
  P1 --> P2["2 安全预检与身份核对"]
  CF[("Configuration RPC 当前 DTO")] --> P2
  Y[("调用方配置对象 / Compose / .env")] --> P1
  Y --> P2
  P2 --> P3["3 执行受限 Compose"]
  P3 --> DO["Docker Engine"]
  DO --> P4["4 状态与退出结果"]
  P4 --> O["CLI 终端结果"]
```

<p class="figure-caption">图 3-1 Deployment DFD Level 1</p>

## 3.2 领域数据模型

| 概念 | 字段与约束 | 来源 |
|---|---|---|
| DeploymentSettings | configuration_endpoint、compose_file、project、input_files | 调用入口传入的只读类型化对象；无文件读取耦合 |
| DeploymentPlan | project = windhub-business、显式 Business Service 集 | 当前 Compose |
| DeploymentIdentity | Service ID、ServiceType、配置 DTO、全局 Hash | Configuration |
| InputFingerprint | device、inode、SHA-256 | 本地主机受控文件 |
| ExecutionOutcome | Compose 退出码、已执行操作、容器状态 | Docker Engine |
| DeploymentError | 准入拒绝、输入漂移、身份不符等 | Application |
| DeploymentExecutionError | 非零退出码，必须保留原码 | Compose Adapter |

不创建新的配置业务表、租约表或影子持久化仓库。

## 3.3 状态机

```mermaid
stateDiagram-v2
  [*] --> INPUT_VALIDATION
  INPUT_VALIDATION --> PREFLIGHT: 文件与项目有效
  INPUT_VALIDATION --> REJECTED: 无效 / 非授权
  PREFLIGHT --> RECHECK: 配置 DTO、Hash、资源有效
  PREFLIGHT --> REJECTED: 身份冲突 / 网络错误
  RECHECK --> EXECUTING: 指纹及全局 Hash 未变化
  RECHECK --> REJECTED: TOCTOU 漂移
  EXECUTING --> COMPLETED: Compose 成功
  EXECUTING --> FAILED: Compose 非零 / 超时
  COMPLETED --> [*]
  REJECTED --> [*]
  FAILED --> [*]
```

<p class="figure-caption">图 3-2 部署操作状态机</p>

## 3.4 错误类设计

`DeploymentError(ValueError)` 表示参数、预检或权限拒绝；`DeploymentExecutionError(RuntimeError)` 携带非零 `code`。CLI 将前者映射到 Typer 参数错误，将后者映射到相同退出码。业务模块不得通过引入 Typer 或调用 CLI 私有函数处理部署错误。

## 3.5 组件协作

CLI 调用 `deployment.service` 的 `plan/validate/up/operate_service/status/down`。Deployment 通过 Configuration gRPC、受控文件及 Docker CLI 实现操作；不得导入 CLI、Collector、Sink、Storage 等进程实现。Web Server 在进程内复用相同的 Deployment 组件，浏览器不直接调用该组件。Deployment 不另启独立服务。

# 4. 进程视图

## 4.1 模块生命周期状态机

Deployment 在一次 CLI 调用内同步创建、执行、释放。无常驻进程、任务池或进程间消息队列；唯一长生命周期资源是被操作的 Docker 业务容器及其持久卷。

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

调用入口创建并传入 DeploymentSettings → 校验 Compose 项目及显式服务 → 获取全局 Configuration Hash 和业务 DTO → 加锁及预检 → 执行受控操作；业务启动不包括 Configuration 自动启动。CLI 自行解析其 Bootstrap，Deployment 不负责解析。

### 4.2.2 退出流程

CLI 结束时关闭 gRPC Channel、文件描述符与本机锁。容器命令失败须保留业务原有持久卷/外部服务，避免在退出阶段自动删除或盲目重试。

## 4.3 运行时执行单元与任务映射

| 单元 | 执行模型 | 资源 |
|---|---|---|
| CLI | 单进程，同步方法调用 | 标准输入输出 |
| Deployment | 同进程、顺序预检与命令执行 | Compose 配置文件锁 |
| Configuration RPC | 短时同步 gRPC | 有界 deadline / Channel |
| Docker Compose | 子进程同步完成 | 受限服务、受限超时 |
| 业务服务 | 独立受管 OCI 容器 | 生产数据、工业网络 |

## 4.4 并发、同步与调度

`flock` 为本地协作串行门禁；输入文件指纹与 Configuration Hash 双检避免本机预检后漂移。跨主机并发启动并非该锁的保证范围，不能用静态不重叠 Broker 列表证明 Kafka 物理集群所有权。

## 4.5 资源管理与故障恢复

失败时释放锁和 Channel，保留退出码与真实 Docker 状态；若 Configuration、Docker、网络异常则拒绝继续；恢复需重新取得当前配置并重做预检。

当前部署仅承诺单实例运行；Deployment 应在当前受控 Docker 项目内校验 Service ID 与资源身份冲突，拒绝误操作和重复启动。跨主机人工恢复必须由运维先确认旧实例已经停止或被外部物理隔离，并完成数据根、历史语义、Kafka 位点及 TDengine 状态核验；本地 PID、flock、Kafka Consumer Group Empty、NATS 失联及单纯超时均不足以证明旧主机失去写入资格。无法验证时拒绝迁移，不提供自动接管。当前版本不引入分布式 Owner Authority、Epoch、动态 Broker ACL 或自动选主作为业务模块启动条件。

# 5. 开发视图

## 5.1 工程目录结构

每次计划调用由出站预检读取引擎、容量、镜像、实例、网络、挂载与已占资源，形成 HostSnapshot。计划只消费本次快照和显式输入，不反向查询引擎。业务实例标识与配置端点由领域规则统一核对。显式恢复须重新采集事实和确认计划，不能沿用中断前快照。多主机按依赖顺序预记阻塞，执行前记录未知，只有逐项核实回执才允许下一台执行。

作为共享库保留单一对外服务接口。计划计算消费不可变的主机、资源和预检结果，子进程、SSH、Compose 及配置查询通过技术适配器实施。预检不得隐式启动服务。单管理机操作多个引擎与多个管理机操作同一引擎分别验收，本地锁只保护前者。后者必须提供引擎侧排他证据，否则不授予并发管理资格。遇到不确定结果停止后继操作，重新核对身份、归属、文件及运行状态后才允许显式恢复。

部署计划与资源归属由领域规则约束。应用层编排主机依赖、执行与恢复，基础设施负责 Compose、引擎及配置访问。只对已核实身份的实例执行。跨机失联后保留未知回执，未完成重新核实不得重试。单机锁不提供跨管理机排他保证。

```text
src/
  deployment/
    __init__.py
    service.py       # 公共接口及装配
    domain/services/policy.py       # 依赖顺序、归属及安装条件
    application/use_cases/plan.py       # 计划、资源预算与主机观测绑定
    application/use_cases/lifecycle.py  # 单机回读及多机回执顺序
    infrastructure/config/settings.py  # 引擎及输入文件绑定
    infrastructure/adapters/outbound/docker.py  # 引擎操作
    infrastructure/adapters/outbound/preflight.py  # 预检事实快照
    infrastructure/configuration_client.py  # 配置服务访问
  cli/
    main.py          # Typer 命令注册
    deployment_commands.py  # 部署命令与终端错误映射
    service_commands.py  # 服务操作
    deployment_config.py  # CLI 参数及本地配置转换
deploy/              # 唯一 Dockerfile、Compose、Seed、发行源
tests/cli/deployment/ # 共享部署与 CLI 行为契约
tests/scripts/deployment/
tests/e2e/
```

## 5.2 分层职责及对应测试

Deployment 承担所有业务部署规则；CLI 只负责参数与显示；真实 Docker/Configuration 责任属于部署 Adapter；代码与相关测试都必须导入同一 Deployment 应用函数。Web Server 只负责鉴权、核对和操作记录，通过 `deployment.service.execute_hosts` 协调多机安装。禁止创建无调用方的抽象接口或空层。

## 5.3 静态依赖方向与端口实现

`cli → deployment → {contracts, core.infrastructure.service_endpoint, Docker CLI}`。部署模块不得依赖 `cli` 或业务进程包，import-linter 强制此依赖约束。

## 5.4 运行时组件与源码责任映射

| 部署操作 | Application 入口 | CLI 入口 |
|---|---|---|
| 计划 | `deployment.service.plan` | `deploy plan` |
| 校验 | `deployment.service.validate` | `deploy validate` |
| 启动 | `deployment.service.up` | `deploy up` |
| 状态 | `deployment.service.status` | `deploy status` |
| 停止 | `deployment.service.down` | `deploy down --yes` |
| 单服务操作 | `deployment.service.operate_service` | `service compose` |

## 5.5 裁剪与一致性要求

只保留现行路径，不在 CLI 源码保留转发别名、同名旧私有部署函数或重复预检；测试由部署模块单一权威实现承担。执行顺序与安全语义遵从第 2～4 章。

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖

```mermaid
flowchart TB
  subgraph HOST["Ubuntu / Docker"]
    CF["Configuration（独立项目）"]
    subgraph BIZ["windhub-business"]
      C["Collector"] --> S["Sink"]
      S --> G1["Gateway G1 / plant_control"]
      S --> R["Redis"]
      S --> K["Kafka"]
      K --> ST["Storage"]
      EM["EnergyManager"] --> CMD["Commander"]
      CMD --> G2["Gateway G2 / device_field"]
      G2 <--> DG["Data Generator（模拟 PLC）"]
    end
  end
  G1 <-->|Modbus| DC["DCEMS 第三方（不可变）"]
  R --> EM
  ST --> TD["TDengine"]
```

<p class="figure-caption">图 6-1 实际网络边界与业务路径</p>

现行 `deploy/compose.yaml` 是唯一 Compose 权威，`deploy/Dockerfile` 使用仓库根构建上下文，所有自有业务共用唯一 OCI 镜像。Configuration 独立生命周期，NATS、Kafka、Redis、TDengine 和不可变 DCEMS 保持第三方资源边界；不得在管理侧替代工业协议真实性。

## 6.2 配置、资源和故障域

管理 Bridge 仅供服务管理 RPC，G1 绑定 plant_control、G2 绑定 device_field；Service ID 和实际 IP/端口从现行 Compose、Configuration 对照；持久数据卷独立于容器删除生命周期，`down` 无 `-v`；外部 Vendor 镜像和许可不修改。

<p class="table-caption">表 6-1 当前部署与未来扩展能力边界</p>

| 模式 | 当前交付状态 | 部署及所有权约束 |
|---|---|---|
| 单实例 | 支持；当前唯一生产验收范围 | 每个逻辑 Service ID 一个运行实例；同一部署域重复启动拒绝；人工恢复需先确认旧实例隔离 |
| 主备 | 未来扩展，当前不支持自动切换 | 外部选主、旧主脑裂隔离、状态与数据恢复及物理写入围栏须独立设计和实测 |
| 双活 | 未来扩展，当前不支持 | 需按 Delivery、设备、分区或输出目标划分工作负载与写入归属，禁止简单复制单实例进程冒充双活 |
| 多实例 | 未来扩展，当前不支持 | 需实例独立身份、任务/分片编排、再平衡及容量/故障测试，不以 Service ID 全局独占限制所有副本 |

Deployment 是可供 CLI、Web Server 等入口复用的独立应用组件；只接收显式部署设置与操作参数，不解析 CLI YAML，不持有业务内部消费或持久化逻辑。高可用演进首先在 Deployment/外部编排侧引入拓扑与归属契约；只有真实多实例语义需要时才修改相应业务接口，并同步检查全部调用方及测试。

# 7. 对外接口与通信契约

## 7.1 接口分类与责任

EE 独占 /var/lib/windhub/ee 结果卷。分配 QUERY、CONFIG、TASK、DELETE 独立令牌，绑定 Storage 时另配 REPLAY 和 Storage 只读令牌。保留结果卷和消费位点证据，禁止将已有库当空库初始化。

Deployment 仅提供进程内 Python API；无新 gRPC、HTTP、CLI Server、持久库。出站是 Configuration Service 的 `GetDatabaseInfo`、`GetServiceRuntimeConfig` 与 Docker Compose 子进程。CLI 与 Web Server 分别作为授权调用方，浏览器不能直接访问部署组件。

## 7.2 专用接口契约

| 方法 | 输入 | 结果/副作用 |
|---|---|---|
| `plan(settings)` | DeploymentSettings | 项目和业务服务列表；只读 |
| `create_stopped(names, plan_digest, settings)` | 已授权主机、独立项目、显式受管实例与已确认摘要 | 加锁并核对计划和镜像，按项目创建未启动容器，逐项回读；禁止隐式启动或重建 |
| `start_managed(names, plan_digest, settings)` | 已安装受管实例、显式启动意图和选项 | 引导项目核对实例与本地资源，业务项目复用 start 预检。返回实例 ID、运行事实和探测结果 |
| `validate(settings)` | DeploymentSettings | 当前全局 Hash；只读、受控 Compose config |
| `up(names, all_services, settings)` | 互斥显式名单或全选、DeploymentSettings | 安全预检后 `--no-deps --no-recreate` |
| `operate_service(action, service, settings)` | 允许动作、业务 Service、DeploymentSettings | start/up 同预检；其余只操作该 Service |
| `status(settings)` | DeploymentSettings | Docker Compose ps |
| `down(confirm, settings)` | confirm 必须为 True、DeploymentSettings | 只停止当前业务项目，不删除卷 |

调度到远端时，调用方将已登记主机对应的受控执行上下文交给适配器。每个主机、项目分别加锁，跨主机先核对部署域内角色分配。不得把任意远程命令或主机凭据作为页面字段透传。故障后按实例标识对账，执行不明时禁止盲目重复创建。Web Server 将拒绝、未就绪、部分成功和未知结果按操作 ID 回传。

## 7.3 公共接口实现和错误映射

Deployment 不注册 CommonService；它只消费 Configuration 正式 RPC。CLI 将 DeploymentError 转为 BadParameter，将 DeploymentExecutionError.code 原样转为 CLI 非零退出；不得依靠解析错误字符串判定业务状态。

## 7.4 关键接口时序

参见图 2-2；`up/start` 必须在同一锁保护下完成 Compose 文件基线、实际 DTO Hash、输入漂移、Hash 复查与原生命令执行。

# 8. 专题技术设计

隔离场启动前核对实际启用角色。三出口种子沿用实际控制端配置，不额外启用第一网关的仿真角色。历史故障卷不得复用作新场初始卷。

## 8.1 发行、离线安装与升级

发行自有镜像、可独立部署 Compose、Configuration/CLI 引导和 SQLite Seed；Ubuntu 离线 Docker/Compose 依赖完整闭包。校验 SHA-256、真实镜像 ID、配置和目标物理网络，不把容器 Running 等同于业务就绪。

## 8.2 安全预检与 TOCTOU

同一 Compose 项目中所有已声明业务 Service ID 必须全局唯一，包括本轮未选择的服务。G1/G2 不得复用 Service ID，工业 IP/网段必须按冻结配置对应。Deployment 对所选全部业务服务执行 Docker 本机实例身份检查，拒绝同一 Service ID 的其他本机项目、同项目重复运行容器，以及 `--no-recreate` 沿用旧 Service ID 的情况。该检查仅覆盖当前 Docker Daemon，**不能**代替远端主机隔离证明。

## 8.3 备份、恢复与外部 DCEMS

Configuration Restore 不隐式触发业务 Reload。Storage/TDengine 的恢复、归档和 Kafka Offset 责任由对应业务设计定义，Deployment 不重建历史记录。Vendor DCEMS 是不可变外部系统，合法许可缺失时标记 BLOCKED，禁止更改源码或镜像。

## 8.4 实际宿主机安装与部署操作

### 8.4.1 主机调查和准备

目标 Ubuntu Server 24.04 LTS。先核对 CPU 架构、磁盘、物理网卡、交换机多 MAC 支持、工业协议网段及宿主路由，示例值不允许未经现场核验投入生产。

```bash
cat /etc/os-release
uname -m
ip -br addr
ip route
lsblk -f
df -h
```

### 8.4.2 从 Ubuntu 官方系统安装 Docker Engine 与 Compose（联网）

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

### 8.4.3 完全离线环境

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

### 8.4.4 复制 Release 与校验

联网部署也必须核验发布文件 SHA-256、manifest 中的镜像引用及加载后的 Docker 镜像 ID，并核对 Compose 所用镜像 ID 与发行物 manifest 完全一致；离线安装不依赖远端仓库摘要解析。已有活动 SQLite 和现场配置不得被 seed 覆盖。

```bash
sudo install -d -m 0750 /srv/wind-hub
sudo cp -a /media/release/. /srv/wind-hub/
cd /srv/wind-hub
sha256sum -c checksums.sha256
sudo docker load -i images/wind-hub.tar
# 对照 manifest 验证加载镜像 ID，WINDHUB_IMAGE 使用对应本地唯一发行标签
sudo cp -n deploy/env.example deploy/.env
sudo chmod 0600 deploy/.env
```

在 `deploy/.env` 中配置固定镜像摘要、服务 ID、两个工业地址、各个不同的 Bearer Token、第三方凭据；不得把该文件提交到 Git，不得将管理员令牌记录于镜像层、运行日志或发行物 manifest。`WIND_HUB_CONFIGURATION_ADMIN_TOKEN` 为 Configuration 管理接口独立令牌，仅注入 Configuration 和 CLI；所有配置源表/View 查询、CRUD、备份及恢复需要该令牌，业务运行配置读取不需要管理员身份。缺失令牌时 Configuration 必须拒绝启动。

### 8.4.5 初始化目录与网络

以下 Bridge、macvlan 网段和物理网卡仅为示例，先调查存在的 Docker 网络并核验现场规划，不得重复创建或接管已有网络。

```bash
sudo docker network create -d bridge --subnet 172.28.10.0/24 windhub
sudo docker network create -d macvlan --subnet=192.168.40.0/24 --gateway=192.168.40.1 -o parent=enp2s0 device_field
sudo docker network create -d macvlan --subnet=192.168.50.0/24 --gateway=192.168.50.1 -o parent=enp3s0 plant_control
sudo docker network inspect windhub device_field plant_control
```

### 8.4.6 独立启动 Configuration

```bash
cd /srv/wind-hub/deploy
sudo docker compose --env-file .env -p windhub-config -f compose.yaml up -d --no-deps configuration
sudo docker compose --env-file .env -p windhub-config -f compose.yaml logs --tail=100 configuration
```

SQLite 仅首次初始化；必须分别验证 `Common.GetServiceStatus`、数据库 Schema `wind-hub`、integrity/FK、当前全局 Hash 和实际配置可用性。Configuration 不由 CLI 创建、关闭或升级。

随发行物的 SQLite 是默认禁用的示例/初始化配置，不保证其 `serv_*` Service ID、Task、设备及 PointTable 与现场 Compose 服务名一致。安装时必须先通过 Configuration Resource CRUD 以事务方式补齐实际 Service/Task/Device/Sink，并与 `deploy/.env` 中的各 `*_ID` 对齐；G2/G1 必须是相互独立的有效 Gateway Service，不能复用单一示例身份。各业务管理 `bind_host` 必须是受控 Docker Bridge 可访问的监听地址，不能使用示例 SQLite 中的 `127.0.0.1` 回环地址。CLI `deploy up` 对目标服务逐一执行 RuntimeConfig 预检；预检不通过不得启动。

### 8.4.7 启动 internal 中间件或校验 external

internal 模式下，先将 `NATS_IMAGE`、`KAFKA_IMAGE`、`REDIS_IMAGE`、`TDENGINE_IMAGE` 配置为实际验证的固定摘要，并提供有效 Kafka KRaft Cluster ID。四个第三方服务必须在独立 `windhub-infra` Project 管理。

```bash
sudo docker compose --env-file .env -p windhub-infra -f compose.yaml --profile infrastructure up -d --no-deps nats kafka redis tdengine
```

external 模式只验证连接和授权，不能启动、删除用户的外部中间件或 DCEMS。Kafka listeners、JetStream 存储及 TDengine 数据目录需要用实际镜像验证。

### 8.4.8 手动启动全部业务或选择模块

```bash
sudo docker compose --env-file .env -p windhub-business -f compose.yaml config --quiet
sudo docker compose --env-file .env -p windhub-business -f compose.yaml up -d --no-deps collector collector sink storage commander gateway-g2 gateway-g1 data-generator energy-manager
sudo docker compose --env-file .env -p windhub-business -f compose.yaml ps
```

选择性部署仅从服务列表中删除不需要的业务服务或注释对应 Compose 段。各业务只使用 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 和必要的角色令牌/运行凭据，不读取历史业务 YAML。

### 8.4.9 CLI 启动与一键部署

CLI 独立运行在 `windhub-cli` Project 中，挂载 Docker Socket 以及宿主同路径的 `/srv/wind-hub`。以下命令通过统一镜像 ENTRYPOINT，执行现行 CLI 的部署操作：

```bash
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy validate
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy plan
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy up --all
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy status
```

`deploy up --all` 只选择 Compose 中实际定义的业务 Service；启动前必须检查 Configuration READY 和 Compose 配置。`deploy down --yes` 仅对 `windhub-business` Project 生效，不包含 `-v`，不会清理 Configuration、基础设施和数据卷。

### 8.4.10 真实验收

分别检查镜像 ID、Docker Project/网络归属、Configuration 当前配置、各服务 Common Info/Status、NATS/JetStream、Kafka、Redis、TDengine、G2/G1 工业协议连接及 DCEMS 的实际控制反馈。AGC/AVC/PFR、三出口联测、异常恢复及容量必须以现行跨模块测试设计的独立真实环境证据判定，不能以容器已启动代替 PASS。

### 8.4.11 EnergyManager 完整启动与复核

在独立 Configuration 已就绪、有效 Service 配置已提交、Redis 和 Commander 依赖可用后，使用与其余业务一致的 Compose/CLI 命令启动 `energy-manager`。启动不改变 Configuration 的独立生命周期，也不自动启用遥控。通过 Common `GetServiceStatus`、`GetConfig`、`GetCapabilities` 核验实际配置、依赖和接口；再经授权显式控制使能及目标设置，订阅逐设备控制数据，并核对 Commander request_id、G2 模型响应和测量反馈。无法满足前置条件须如实记录 BLOCKED/NOT_READY，不以模拟命令补齐链路。


### 8.4.12 管理入口与评价服务

**角色与引导。** 发行清单和统一 Compose 声明 web-server 与 energy-evaluator 两个独立角色。Web Server 由运维独立引导，使用独立管理项目，禁止业务批量操作使管理入口自停。EE 为可选业务角色，使用 SERVICE_ID、CONFIGURATION_ENDPOINT 及受管凭据。部署服务本身复用调用方给出的受控计划与运行上下文，不读取 cli.yaml，也不依赖 Configuration 在线才能规划。

**主机与服务。** 同一部署域内在多主机之间校验逻辑服务和实例的唯一性。按正式角色区分采集通道与 G1、G2，不得重复分配同一角色。基础设施按实例标识区分，自管和外部同类服务可以并存。外部实例只校验绑定、认证与连通性，永不进入创建、停止、删除、升级或卷清理列表。目标主机失联时保留末次状态和重试时间，禁止据此自动迁移。

**计划、安装、启动。** 导入 Compose 仅形成候选计划。单项和“全部部署”按同一快照核对角色、目标、镜像摘要、端口、卷、网络、CPU、内存、凭据及操作范围。按授权先创建 Configuration，再创建所选受管依赖和业务容器。独立项目逐项确认，不隐式改变未选服务。仅创建容器并回读停止状态。遇到运行实例或需重建的资源必须另行确认影响范围。逐项记录已创建、已存在、失败和依赖阻断。卷只挂载计划内授权路径。

首次显式启动时落实选定策略，默认 restart: always。未启动容器不得因发布、刷新或普通配置更新自行启动。Configuration 与所需依赖就绪后才允许启动相关业务。容器 Running、Common READY、任务 RUNNING 分别判定。CLI 的 deploy up 属于显式启动动作，不作为 Web“部署”按钮的执行入口。

**EE 前置检查。** 验证业务级 Kafka 分发、授权主题、集群身份、独立消费组、结果卷与时间同步。组标识须与 Storage 及其他服务隔离。无 Storage 可运行在线评价，无 EM 可评价具备完整目标与反馈的第三方场站。缺必要输入只阻断受影响任务并保留原因。EE 端口不得具有 Commander 写权限。Web Server 只读挂载内置原始库，独立持久化工作库、审计和备份。EE 结果卷独占，迁移同步保留检查点和群组位点证据。

## 8.5 发行与运行目录合同

上节给出的发行目录与安装后的目录是部署操作的必备输出，不可用容器启动状态替代镜像、文件及数据卷一致性验收。

### 8.5.1 deploy/：唯一发布源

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

### 8.5.2 release/：独立部署交付物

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

### 8.5.3 安装后的运行目录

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




**部署资源清单。** 管理入口独立项目与管理网常驻，排除在业务全选之外。计划按主机列出 CPU 核数、可用内存、卷余量、网络、Docker 权限和 SSH 可达性，按实例锁定镜像摘要、端口及协议、网络别名、CPU 与内存硬上限、宿主绝对目录、容器挂载点与读写模式。逐项校验端口占用、同卷多写、权限、总量和业务余量，任一冲突禁止执行。外部实例只校验连通与逻辑资源权限。受管中间件允许多实例，配置依赖按物理实例、逻辑资源和授权绑定展开，禁止通过逻辑库切分推断可用容量。

单项及全部部署均先生成明确名单，按依赖排序 create，核对容器处于 created 或 stopped，首次启动前策略为 no。显式启动时切换默认 always 并逐层验证可用性；显式持久停机先设 no 再 stop，防止守护进程重启误拉起。失败只处理本次创建的未启动资源，保留卷与已运行实例，按实际状态重算计划。Configuration、Commander、EM、EE 分别挂独立数据卷。Web 的 working、management、business、artifacts 各自挂载，original_db 随只读镜像。Storage 通过 TDengine 独立数据卷持久化，禁止多个实例共享 SQLite 文件。恢复前对照备份清单、版本、文件摘要、卷属主和可用空间，隔离恢复验证后再显式启动。

## 8.6 运行状态与故障恢复

**场站装配。** 单机、三机、十机使用同一装配入口，按设备和通道配置计算 Commander 接纳需求，输出实际需求和上限。对照 PFR 来源生成合法模式，内部调频采用增量模式 1，AGC 混合系数初始为零。部署前分别回读两套配置与反馈绑定，不继承调试授权。独立部署通过两个引擎的服务端身份验证隔离。

**百机控制部署。** 独立设备并发额度 max_concurrency 按参与机组数配置，单批 max_batch_size 按同时启用的写点总数核算。百机双通道至少分别为 100 和 200，离线场站装配保留较大的既有值，不修改运行中的授权。共享物理连接必须保持协议顺序。

<p class="table-caption">表 8-1 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 验证镜像、配置、端口、卷归属、资源和停机预算。 |
| 正常运行 | 分别探测进程存活、业务就绪和降级原因，回放积压不触发重启。 |
| 依赖异常与恢复 | 依赖晚到则限速重探，仅恢复故障组件，禁止级联重建。 |
| 过载与限流 | 校验服务总内存上限，磁盘告警时禁止自动清卷。 |
| 停止与中断 | 先停新业务再收束写入，容器宽限覆盖排空和关闭，超时记录强杀。 |
| 重启与重放 | 同实例复用专属卷，先确认旧进程退出，禁止双写同一文件。 |
| 配置切换 | 更新前核对目标、挂载和资源，回退不得覆盖工作库与证据。 |
| 观测与人工处置 | 报告重启次数、退出原因、可写空间及就绪时长，归属不明人工核实。 |
| 故障验证 | 只读卷、磁盘满和双实例竞争时重启，健康服务持续运行。 |

**实现取舍。** 复用同一部署计划，删除 CLI 与 Web 各自拼装的重复默认值，不新增独立恢复服务。

**隔离与配置切换。** 本机联调只发布回环端口，启动前核验最终展开的 Compose 端口和主机网络，禁止短暂通配监听。旧库停服备份，在独立文件上执行离线迁移、结构演练、配置装配和控制授权核对，验证新服务后才切换。回退时同时恢复原程序及原库。原故障卷及未决证据不得由部署清理任务删除。

# 9. 配置设计

**成套交付。** 发布时同时提供可直接初始化的 `deploy/windhub_configuration.sqlite3` 和 `third_party/dc-ems/app/server/data.json`。Deployment 从已验证的配置快照及厂商模板产生项目副本。保留厂商原生字段、风机 49 项地址契约和所需初始化内容。厂商源仓库、程序包、许可和现场存量库均受保护。生成过程不得依赖测试目录、人工 SQL 或临时脚本。

**一致性与切换。** 预生成双方设备及端点清单、公共点表、每个 Modbus 地址与业务点的双向索引，记录输入摘要、两份产物摘要及适用型号。先静态核对，再在空卷初始化并读取实际生效的配置、监听端点和工业变量。厂商库已初始化时，文件替换及重启不能证明配置生效。存量变更先备份并验证恢复，按厂商支持方式应用或使用新隔离实例验证后切换。禁止自动覆盖旧库。未证明双方一致时禁止新增控制授权，保留可回退的上一套及原故障证据。

**发行边界。** 标准部署与开发模拟使用独立实例和凭据。正式包不得包含模拟目标自动启动、现场密钥或默认写授权。提供标准型号支持清单、现场必填项、端口和网络要求、许可步骤、逐点核验与回退操作。缺少已验证映射的型号明确标记未支持。

## 9.1 Service 配置

Deployment 不拥有启动配置文件：调用方必须显式注入 DeploymentSettings（configuration_endpoint、compose_file、project、input_files）。CLI 可从自己的 `deploy/cli.yaml` 构造该对象，其他入口可通过自身受控配置构造，不依赖 CLI 引导格式。Configuration 独立使用 `deploy/configuration.yaml`。业务运行配置仍属于 Configuration SQLite View 和同事务 Hash。

## 9.2 业务配置

部署模块无业务配置 YAML、缓存版本库和额外持久配置模型；针对不同业务 Service 的 ID、Gateway Task 与网络由当前 Configuration DTO 定义。

## 9.3 配置模型与完整性

每次执行前复查 Compose、.env 和 DeploymentSettings.input_files 所列受控输入的物理文件身份、SHA-256、主机与计划摘要。业务启动另须核对正式全局 Hash。独立引导和仅创建停止容器的操作不虚构业务摘要。文件 Symlink、缺失资源、跨角色工业网绑定、无效 DTO 与未批准 Service ID 均禁止执行，失败不得落入默认宽松模式。

# 10. 测试与验收

**联合功能复验。** 同卷保留目标绑定与实时围栏，历史进程使用独占锁。普通历史停拉后限时排空，未确认消息由原 Durable 按保留策略重投。强制重启允许损失在途普通历史，须独立核算缺口，不放宽正常运行、控制或必要审计要求。

**独立验证。** 用不含模拟服务和相关变量的现场清单预检、启动和停止，复核 G1 仅在外部转发场启用。再独立检查联调组合的网络隔离和权限。不得为现场自动创建仿真卷或虚构部署证明。

## 10.1 测试范围与环境

当前单实例验收必须覆盖受控部署域的同一 Service ID 重复启动拒绝、容器异常退出和重启、配置重新读取、Kafka ACK/UNKNOWN/重放、TDengine 写入一致性，以及人工跨主机迁移前旧实例隔离失败时的拒绝行为。单机锁不得宣称提供跨主机防脑裂。未来主备、双活、多实例的选主/围栏/分片测试属于各自能力实现后的独立验收，不计为本版本单实例生产门禁；未实现能力必须明确标注不支持，不允许通过降低单实例安全判据获得 PASS。


独立应用单元测试验证部署规则、参数、异常和 CLI 映射；真实 Compose/SQLite/Configuration gRPC 验证预检与双 TOCTOU；Ubuntu 实物网络及全链 E2E 验证发行、G1/G2、DCEMS、EM 与持久数据。所有真实结论使用明确 nodeid、容器身份、镜像摘要、配置 Hash、退出码和独立观察证据。

## 10.2 用例测试与验收

### 10.2.1 DEP-TC-001-01（DEP-UC-001）

<p class="table-caption">表 10-1 DEP-UC-001 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-001 / DEP-TC-001-01**；DEP-UR-01、DEP-UR-02、DEP-UR-03、DEP-UR-08 |
| 测试范围与环境 | `e2e/functional`；真实 Ubuntu、Docker/Compose、发行包与网络权限；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-001-N/E/R； Ubuntu 裸机准备、Docker/Compose 安装、完整发行包校验；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 对照发行清单执行实际安装并核对所有文件摘要；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 安装可重现，镜像摘要与文件校验一致；异常约束：错误镜像摘要、加载镜像 ID 与 manifest 不符、文件损坏必须阻止部署；恢复判据：修复/更换损坏发行件、重新校验摘要后仅对未完成的安装阶段有界重试，不覆盖旧有效数据 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.2 DEP-TC-002-01（DEP-UC-002）

<p class="table-caption">表 10-2 DEP-UC-002 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-002 / DEP-TC-002-01**；DEP-UR-03、DEP-UR-08 |
| 测试范围与环境 | `e2e/functional`；真实 Ubuntu 双工业网卡、macvlan 和隔离设备；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-002-N/E/R； 创建 bridge、G1 plant_control 与 G2 device_field macvlan；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 启动真实 G1/G2 网络和工业端口并尝试越权互通；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | G1_SERVICE_ID/G2_SERVICE_ID 不同且绑定分别是 plant_control/device_field；错误网段、角色交换和 Task 指向错误 Service 必须在预检失败；真实物理网卡工业互通与隔离可验证；异常约束：错误物理网口与跨角色访问必须拒绝；恢复判据：恢复正确物理网口、授权网段和可解析管理网络后重新验证 G1/G2 互通与隔离；严禁以放宽网络隔离实现恢复 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.3 DEP-TC-003-01（DEP-UC-003）

<p class="table-caption">表 10-3 DEP-UC-003 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-003 / DEP-TC-003-01**；DEP-UR-05、DEP-UR-07、DEP-UR-08 |
| 测试范围与环境 | `e2e/functional`；隔离配置数据库、真实容器引擎；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-003-N/E/R； Configuration 独立启动、SQLite seed 初始化及健康验证；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 启动 Configuration、查询 Common，再调用 CLI --all；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | ID/外键闭包一致，Common READY，不被 CLI --all 误启停；异常约束：无效 Seed/外键拒绝；Configuration hostname 解析失败或实例重建换 IP 后须按名称重连；管理员令牌缺失/无效拒绝，CLI 不启动 Configuration；恢复判据：恢复唯一 Configuration hostname、有效管理员凭据与正确 Seed，按原 Service ID 重新连接并核验全局 Hash；不由 CLI 自动重建配置服务 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.4 DEP-TC-004-01（DEP-UC-004）

<p class="table-caption">表 10-4 DEP-UC-004 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-004 / DEP-TC-004-01**；DEP-UR-04、DEP-UR-06 |
| 测试范围与环境 | `e2e/functional`；固定 config_hash 和真实业务容器；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-004-N/E/R； 手动 Compose 与 CLI 选择性启动相同业务集；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 依次以 Compose 与 CLI 启动完全一致的服务集并对比；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 实际业务容器与参数等价，真实末端可读回；异常约束：不允许隐式依赖启动或错误的配置引用；恢复判据：修复缺失依赖、错误 Service ID 或 Compose 选择后只重试未启动业务容器；已运行容器和外部数据保持不变 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.5 DEP-TC-005-01（DEP-UC-005）

<p class="table-caption">表 10-5 DEP-UC-005 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-005 / DEP-TC-005-01**；DEP-UR-02、DEP-UR-05、DEP-UR-08 |
| 测试范围与环境 | `e2e/reliability`；独立测试发行包与可恢复持久数据；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-005-N/E/R； 升级、备份、恢复和选择性删除；故障/恢复的注入持续时间、观察窗口在用例配置中记录；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 实施升级、恢复、选择性停止并复核外部资源；记录故障注入起止、恢复时刻、数据校验结果；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 不破坏外部服务、Vendor、持久数据和独立 Configuration；对升级/备份或 Vendor 授权所涉及的数据完整性、权限与资源安全不变量独立验收；异常约束：损坏备份/外部资源不可被静默删除；恢复判据：仅在验证备份完整、恢复目标合法和审批完成后实施受控恢复；复核旧配置生效态、业务 Hash 及外部数据无损 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.6 DEP-TC-006-01（DEP-UC-006）

<p class="table-caption">表 10-6 DEP-UC-006 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-006 / DEP-TC-006-01**；DEP-UR-01、DEP-UR-02、DEP-UR-08 |
| 测试范围与环境 | `module/functional`；仓库根 src、Docker builder、发行脚本；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-006-N/E/R； 发行包生成、镜像构建、Compose 静态解析；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 从仓库根构建并独立验算最终镜像与静态 Compose；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 文件、依赖与参数契约合法，失败明确退出；异常约束：新增可执行的负向 pytest：在隔离 Docker 环境运行 `docker build -f deploy/Dockerfile deploy`，断言非零退出且失败确因根构建输入缺失；正确命令须明确 `.` 为上下文。该负向测试必须真实收集与执行，不能以 Dockerfile 静态检查冒充通过。检查正式镜像只含根源码，部署输出不能包含 deploy/src 镜像副本；恢复判据：将构建上下文恢复为仓库根目录，重新构建并核验镜像依赖和摘要，不用 deploy/src 影子副本替代 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.7 DEP-TC-007-01（DEP-UC-007）

<p class="table-caption">表 10-7 DEP-UC-007 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-007 / DEP-TC-007-01**；DEP-UR-08、DEP-UR-09 |
| 测试范围与环境 | `e2e/reliability`；实际隔离部署环境，明确 Vendor/网络前置；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-007-N/E/R； DCEMS 外部系统边界及许可缺失；外部 Vendor 镜像、有效/无效许可与部署命令；故障/恢复的注入持续时间、观察窗口在用例配置中记录；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 启动部署并验证真实 Vendor 联测资格；记录故障注入起止、恢复时刻、数据校验结果；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 清楚区分外部授权阻塞与 wind-hub 服务通过；对升级/备份或 Vendor 授权所涉及的数据完整性、权限与资源安全不变量独立验收；异常约束：不得私自修改或启停 Vendor；缺许可 BLOCKED；恢复判据：Vendor 许可恢复后仅做授权范围内的真实验证；DCEMS 无权或网络不通时保持 BLOCKED，不操作其私有进程 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.8 DEP-TC-008-01（DEP-UC-008）

<p class="table-caption">表 10-8 DEP-UC-008 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-008 / DEP-TC-008-01**；DEP-UR-03、DEP-UR-04、DEP-UR-05、DEP-UR-08 |
| 测试范围与环境 | `module/functional`；实际隔离部署环境，明确 Vendor/网络前置；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-008-N/E/R； 部署前置校验及失败回滚；非法镜像、网段冲突、缺失依赖；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 执行预检和部署失败恢复；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 回滚后持久数据完整、退出码正确；异常约束：不能残留未授权端口、半完成资源；恢复判据：解除无效镜像、网络冲突和权限不足后重新执行预检；已失败事务无孤儿容器、外部网络或被误删的持久卷 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.9 DEP-TC-009-01（DEP-UC-009）

<p class="table-caption">表 10-9 DEP-UC-009 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-009 / DEP-TC-009-01**；DEP-UR-05、DEP-UR-08、DEP-UR-09 |
| 测试范围与环境 | e2e/functional+reliability；真实 Configuration、Redis、Commander、G2、DG/独立协议设备；DCEMS 并行测试需合法授权与真实对端；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-009-N/E/R； EnergyManager 独立业务角色部署、配置及实际控制闭环；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 配置就绪后启动 EnergyManager，验证 Common 和专用 RPC，真实执行 Redis→EnergyManager→Commander→G2→DG/设备反馈，观察与 DCEMS 并行控制；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 同一镜像与 Service ID 正确、配置和 READY 真实；控制目标/计算周期/逐机指令/受理/执行及物理读回可关联；两控制源经过 Commander 独立裁决；异常约束：Configuration、Redis、Commander 故障、权限缺失、无效设备映射、目标旧 Hash、执行 UNKNOWN、DCEMS 控制权冲突均禁止越权下发；恢复判据：Configuration、Redis、Commander 恢复到合法状态后重新加载有效 Hash、确认控制授权，并以新控制周期验证安全闭环；UNKNOWN 写不得自动重发 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定； |

### 10.2.10 DEP-TC-010-01（DEP-UC-010）

| 场景 | 必须验证 |
|---|---|
| DEP-SC-010-N | CLI 与 Deployment Application 调用同一 `up/validate/plan/operate_service/status/down`，Docker 实际 Service ID 和 Hash 等价 |
| DEP-SC-010-E | 错误项目、非法服务、重复 ID、错误 Gateway 网络、Symlink、漂移 Hash、Compose 非零退出均拒绝，并保留原退出码 |
| DEP-SC-010-R | 解除外部故障后重新配置预检，成功复用原容器（`--no-recreate`）；保留卷、Configuration 和 Vendor |
| 证据 | 模块独立测试、真实 Docker/Configuration gRPC、受控故障注入、进程退出码、容器原 ID |

## 10.3 非功能验收与能力探索

| 分类 | 负例/恢复与必须保留的证据 |
|---|---|
| 安全 | 全局 Service ID 冲突；Gateway G1/G2 错绑；无权限；其他本机 Compose 项目同 Service ID；运行容器旧 Service ID |
| 时序 | Compose/.env/Bootstrap 文件双指纹、Configuration Hash 两次校验、预检后漂移拒绝 |
| 可靠性 | `flock` 并发串行、start/up 共享前置检查、`--no-recreate` 保留旧容器 ID |
| 安装 | 离线发行校验、无工业硬件时明确 BLOCKED，第三方 DCEMS 只独立核验 |
| 控制 | Redis→EM→Commander→PLC（模拟 G2+DG）；DCEMS↔G1→Commander→PLC，两路隔离 |
| 跨主机扩展（不属于当前单实例验收） | 自动接管、双活或多实例启用前须另行完成所有权、分片/任务归属、物理隔离及故障注入验收；不以本机检查声称已支持 |

### 10.3.1 EnergyManager 专项工况（属于 DEP-TC-009-01）

<p class="table-caption">表 10-10 EnergyManager 部署与安全闭环验收（测试 ID、场景）</p>

| 测试 ID | 场景 | 核心断言 | 证据 |
|---|---|---|---|
| DEP-EM-01 | Compose 全量声明及角色启动 | `energy-manager` 在唯一 Compose 中、使用同一镜像且引导参数一致；不被缺省注释遗漏 | 配置渲染、容器启动记录 |
| DEP-EM-02 | Configuration 未就绪、Redis 或 Commander 故障 | 不会产生未经授权的新控制；实际健康与依赖状态准确 | GetServiceStatus、日志、Command 查询 |
| DEP-EM-03 | CLI Common、遥控、遥调、试验及订阅 | 九项公共接口（含 Watch）与六个专用 Unary RPC（含 ListTrialRounds） 由真实服务提供，权限和执行边界可验证 | RPC 结果、授权拒绝与订阅记录 |
| DEP-EM-04 | 真正执行闭环 | Redis 状态 → EnergyManager → Commander → Gateway G2 → DG/设备反馈可关联，不能把受理当功率达标 | 源事件、周期 ID、request_id、测量反馈 |
| DEP-EM-05 | 和 DCEMS 控制通路共存 | 两种控制需求经过统一 Commander 设备权限、Fencing 与状态裁决，无冲突并发绕行 | 并发请求及逐项执行结果 |


专项工况是 DEP-UC-009 的复合异常/正常分支，不是另外五个独立的完整 TC；每项须提供真实观测结果。无效许可、不可控工业网络或缺少独立对端时记录 BLOCKED，不能据此宣布完整 E2E 通过。

**DEP-TC-004-01、DEP-TC-005-01 及 DEP-TC-009-01 扩展。** 无 Configuration 时先打开 Web 并登记计划。分两台主机部署同类外部与受管 Redis、EM 和 EE，核对未启动、显式启动、READY、任务状态四层证据。重复角色、错绑消费组、端口冲突和只读结果卷分别失败。批量操作核对外部实例零变更、Web 会话未自停、旧卷未删除。重启 EE 只恢复评价，不产生任何指令。

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-11 部署需求与正式验收对应表</p>

| 原始需求 | 覆盖 UC | 覆盖 SC | 独立验收 TC |
|---|---|---|---|
| DEP-UR-01 | DEP-UC-001、DEP-UC-006 | DEP-SC-001、DEP-SC-006 | DEP-TC-001-01、DEP-TC-006-01 |
| DEP-UR-02 | DEP-UC-001、DEP-UC-005、DEP-UC-006 | DEP-SC-001、DEP-SC-005、DEP-SC-006 | DEP-TC-001-01、DEP-TC-005-01、DEP-TC-006-01 |
| DEP-UR-03 | DEP-UC-001、DEP-UC-002、DEP-UC-008 | DEP-SC-001、DEP-SC-002、DEP-SC-008 | DEP-TC-001-01、DEP-TC-002-01、DEP-TC-008-01 |
| DEP-UR-04 | DEP-UC-004、DEP-UC-008 | DEP-SC-004、DEP-SC-008 | DEP-TC-004-01、DEP-TC-008-01 |
| DEP-UR-05 | DEP-UC-003、DEP-UC-005、DEP-UC-008、DEP-UC-009 | DEP-SC-003、DEP-SC-005、DEP-SC-008、DEP-SC-009 | DEP-TC-003-01、DEP-TC-005-01、DEP-TC-008-01、DEP-TC-009-01 |
| DEP-UR-06 | DEP-UC-004 | DEP-SC-004 | DEP-TC-004-01 |
| DEP-UR-07 | DEP-UC-003 | DEP-SC-003 | DEP-TC-003-01 |
| DEP-UR-08 | DEP-UC-001、DEP-UC-002、DEP-UC-003、DEP-UC-005、DEP-UC-006、DEP-UC-007、DEP-UC-008、DEP-UC-009 | DEP-SC-001、DEP-SC-002、DEP-SC-003、DEP-SC-005、DEP-SC-006、DEP-SC-007、DEP-SC-008、DEP-SC-009 | DEP-TC-001-01、DEP-TC-002-01、DEP-TC-003-01、DEP-TC-005-01、DEP-TC-006-01、DEP-TC-007-01、DEP-TC-008-01、DEP-TC-009-01 |
| DEP-UR-09 | DEP-UC-007、DEP-UC-009 | DEP-SC-007、DEP-SC-009 | DEP-TC-007-01、DEP-TC-009-01 |

| DEP-UR-10 | DEP-UC-010 | DEP-SC-010-N/E/R | DEP-TC-010-01 |

设计规定独立的验收判据，实际测试执行结果只允许 PASS、FAIL、BLOCKED、NOT_RUN 或有证据的 NOT_APPLICABLE；禁止因缺少真实环境而以正常路径代替异常验收。

每个 DEP-UR 的异常子节随表 10-11 对应 TC 执行。分别注入输入漂移、权限拒绝、主机不可达和原生命令超时，核对执行前拒绝或执行后未决。恢复时重新读取容器、挂载和部署身份，确认不误删卷且不重放未决命令。

## 10.5 验收结果与证据要求

每项测试记录独立 nodeid、工况、入参、实际 OCI/Compose 身份、Configuration `config_hash`、执行命令与退出码、环境故障和恢复结果；`PASS/FAIL/BLOCKED/NOT_RUN` 只在独立验收报告中裁决。设计书不得写入历史检查状态。当前单实例验收不得因尚未实现自动跨主机接管而错误标记 P0；但人工迁移未确认旧实例已停止或隔离时必须拒绝继续。未来高可用能力须另设验收边界，不得以单实例 PASS 推定主备、双活或多实例安全。

## 附录 AR120 集中复测前的诊断传输约束

按风场独立部署诊断。WIND_HUB_TRACE_NATS 指向受控 JetStream，WIND_HUB_TRACE_KAFKA 指定 Kafka 地址，WIND_HUB_TRACE_FARM_ID 限定风场，WIND_HUB_TIMING_<ROLE>_KEY 为独立随机凭据，仅对应生产者与 Storage 持有。禁止与原服务令牌复用。仅在受限网络启用，预建 control_trace 主题并限定读写权限与容量。业务实例无追溯配置时可独立运行。诊断流限容、文件存储、满时拒绝新消息，禁止抢占测量配额。

## 附录 AR122 持久化、控制追溯与恢复约束

受管 Kafka 将数据目录和 KRaft 元数据目录显式绑定到同一专用可写命名卷的 /var/lib/kafka/data。部署计划核对集群标识、目录、卷身份和覆盖挂载。外部 Kafka 不接管。新建隔离实例须核对运行时有效目录、实际挂载、属主与集群标识，写入后删除并重建容器，回读分区、内容和消费位点。

存量实例禁止直接重建。先冻结生产者和消费者，记录各分区边界与消费位点，停机冷备实际日志、元数据和卷，保留原容器。校验副本摘要，在隔离网络验证原集群身份、数据与重建恢复。经独立批准后迁移。任一核对不符时停止切换，隔离新实例，恢复原容器及原卷，禁止两代同时写入。

## 附录 AR132 双场联验与可靠交付

Kafka 受管部署须在业务启动前供给主题并记录集群与主题标识。禁用自动建主题。验证专用卷、元数据、日志目录及消费组，禁止在有投递责任期间删除或重建目标。旧环境仅作只读盘点，迁移需独立授权、可还原的冷备和逐位置对账。

隔离联验记录宿主、虚拟化层和容器各自的 UTC、单调钟及可用的原始单调钟。保留采样跨度、速率差、校时与暂停事件。缺失的层级必须明示，不得使用容器观测代替物理宿主。

## 附录 AR283 运行与验证约束

**恢复与进程退出。** 单一 Docker Engine 使用独立的项目、网络、端口、卷和凭据。记录 Main、Worker 退出、限时排空、连接释放和后继接管各自的证据。退出码零不能代替交接核验。保留故障卷及实时围栏，历史进程终止后由系统释放独占锁。

## 附录 AR142 双场测试与恢复核验

专用仿真机使用同一 Docker 引擎，按测试项目及专用网络清单在任务前后清理容器、网络和测试数据卷。故障及同卷重建验证中不得提前清卷。先导出需要保留的证据，结束时完成归档核验再清理。保留镜像和构建缓存，不清理无关资源。DCEMS 采用原厂固定项目及 plant_control 网络，许可只用于隔离实例。

## 单机部署验收边界

本阶段仅授予单机单 Docker Engine 的技术资格。手动、CLI 和 Web 部署分别取证。验证实际引擎标识、候选镜像、配置摘要、网络、端口、卷和容器归属。演练只准操作绑定本轮身份的独立项目。不得借用默认生产项目或覆盖已存在的资源。双引擎联合管理和跨管理机争用保留为扩展部署前的必验项，本阶段列为延期，不计入已通过。默认项目仍为 windhub-business。隔离演练使用 windhub-d12- 前缀与本轮唯一标识，名称由受管部署配置确定，不由普通请求传入。

## 实时职责与验收边界（2026 年 12 月 30 日冻结）

本轮冻结于 2026 年 12 月 30 日。Commander 执行现场控制，Industrial Gateway 转换协议和转发，Collector 采集、标记质量并按原交付契约发布，Data Generator 仅提供调试和验收用模拟设备。四者均不维护本地业务历史，Commander 和模拟源可提交可选运行记录。业务证据由测试端按请求身份、设备、控制轴和实际时标独立关联。运行日志、故障计数与健康状态只服务于当前运行。其他模块不接收被取消的职责。

生产控制周期仍为 200 ms，实时输入有效期仍为 500 ms。场景 B 由 EM 直接调用 Commander。现场发帧期限、协议应答和模拟器安装期限独立判定。协议未携带绝对时间时，不推造上游时间戳，不延长现有期限。断线只重建连接，不重发未知或过期控制。

控制链路时标由 Commander、Industrial Gateway、Data Generator、Collector 发送至 JetStream。四个模块不建立业务审计账本。各自使用独立角色凭据和有界内存，业务线程不等待消息确认。每个实例的追溯等待窗由 `WIND_HUB_TRACE_QUEUE_SECONDS` 设置，默认 900 s（15 分钟）。另由 `WIND_HUB_TRACE_QUEUE_LIMIT` 设置待发条数上限，默认 100000，先触及任一边界即淘汰最旧待发项并计数。另允许一个在途项，配对和事件触发采样各最多 256 条。有效缓存时长取决于实际速率。条数上限不表示必能容纳15 分钟峰值流量。

优雅关闭时仅将尚未确认的时标写入服务数据卷，按风场、角色和服务标识隔离，使用临时文件及原子替换。恢复时先校验原签名、作用域和载荷，再按原身份续发。停机时间不计入新运行的等待窗。确认丢失可能产生重复，按原证据标识去重。损坏、凭据不匹配或不可写时报告异常，禁止当作发送成功。非正常退出可能丢失内存记录。仅时标允许续发，控制命令、模型状态、模拟遥测和业务审计均不得经此通路恢复。

## 运行记录职责与验收

遵循[总体设计](wind-hub_总体逻辑架构设计.md#统一运行记录)的时间、身份、编码及丢弃规则。

| Input | Output |
|---|---|
| 风场、实例、独立凭据、任务映射、目录及资源上限 | 按服务隔离的配置挂载、可写交接卷和专用消息资源 |

启动先准备 Storage 和 Sink 再启动生产者，停止反向。禁止复用控制令牌，交接文件限服务用户访问。不得提高业务配额。

部署叠加 deploy/records.compose.yaml。配置服务独占发布目录写权，各服务 UID 65532 只读挂载配置，各生产者独占可写缓冲目录。使用独立角色密钥，消息主题 wh.records.风场.角色，Kafka 消费组按风场隔离。配置目录未挂载时关闭记录通道。

WIND_HUB_RECORD_STATUS_ROOT 指向按风场预建的宿主机内存文件系统目录，服务子目录以角色命名，UID 65532 独占写入本角色目录，配置服务只读父目录。状态文件不用于恢复。
