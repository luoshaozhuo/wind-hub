<h1 class="title">wind-hub 容器化部署系统设计</h1>

<p class="subtitle">v2_14 · 20261207 · wind-hub 容器化部署系统设计</p>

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


**设计定位与交付范围。** 本设计规定 wind-hub 在 Ubuntu Server 裸机上的全容器化部署体系：一个 wind-hub OCI 镜像运行 Configuration、CLI、Collector、Sink、Storage、Commander、Industrial Gateway G2/G1 与 Data Generator；NATS、Kafka、Redis、TDengine 和 DCEMS 属于独立的第三方镜像/系统。

`deploy/` 是唯一的部署源目录，包含**一份列出全部模块及参数、允许注释裁剪的 `compose.yaml`**、Configuration 和 CLI 两份独立 Bootstrap YAML、SQLite 初始化数据库与安装工具。`release/` 包含自有镜像、Compose、Bootstrap、SQLite、Ubuntu 离线 Docker/Compose 依赖、脚本及校验信息，不包含第三方 OCI 镜像与许可证。

Configuration 由运维独立启动和管理；CLI 或手动 Docker/Compose 管理选定业务容器，CLI `deploy up --all` 仅包含当前 Compose 中未注释的业务服务。共享 Bridge 负责管理通信，Gateway2 使用设备现场网、Gateway1 使用 DCEMS 场站控制网。数据保护、启动就绪、配置显式 Reload 和三出口全链路验证是部署运行的必要约束。



## 目录

- 1. 软件需求
  - 1.1. 目标和功能
  - 1.2. 约束
- 2. 用例视图
  - 2.1. 系统边界及上下文图
  - 2.2. 业务用例及原始需求追溯
  - 2.3. 完整业务用例与场景
    - 2.3.1. DEP-UC-001 Ubuntu 安装与发行包校验
    - 2.3.2. DEP-UC-002 管理网络与工业网络隔离
    - 2.3.3. DEP-UC-003 Configuration 独立启动与引导
    - 2.3.4. DEP-UC-004 CLI 与 Compose 差量业务部署
    - 2.3.5. DEP-UC-005 备份恢复、升级与受控移除
    - 2.3.6. DEP-UC-006 构建和校验发行包
    - 2.3.7. DEP-UC-007 外部 DCEMS 与授权边界
    - 2.3.8. DEP-UC-008 部署前置校验及失败恢复
    - 2.3.9. DEP-UC-009 EnergyManager 真实控制闭环
  - 2.4. 关键部署交互
- 3. 逻辑视图
  - 3.1. 运行角色与管理边界
  - 3.2. 真实业务链路与三出口
  - 3.3. EnergyManager 控制边界
  - 3.4. 部署依赖与控制权
- 4. 进程视图
  - 4.1. 主机调查和准备
  - 4.2. 从 Ubuntu 官方系统安装 Docker Engine 与 Compose（联网）
  - 4.3. 完全离线环境
  - 4.4. 复制 Release 与校验
  - 4.5. 初始化目录与网络
  - 4.6. 独立启动 Configuration
  - 4.7. 启动 internal 中间件或校验 external
  - 4.8. 手动启动全部业务或选择模块
  - 4.9. CLI 启动与一键部署
  - 4.10. 真实验收
  - 4.11. EnergyManager 完整启动与复核
- 5. 开发视图
  - 5.1. deploy/：唯一发布源
  - 5.2. release/：独立部署交付物
  - 5.3. 安装后的运行目录
- 6. 物理视图（部署视图）
  - 6.1. 网络与故障域
  - 6.2. 单一 OCI 镜像与 Compose 原则
  - 6.3. 统一 Compose 定义
- 7. 对外接口与通信契约
  - 7.1. RPC 与运行状态部署核验
- 8. 专题技术设计
  - 8.1. 运行维护与安全
  - 8.2. 备份、恢复、升级与移除
  - 8.3. 发行完整性与外部交付
    - 8.3.1. G1/G2 与 DCEMS 完整交付边界
- 9. 配置设计
  - 9.1. Compose 引导与部署参数
  - 9.2. 目录与配置源规范
- 10. 测试与验收
  - 10.1. 测试范围、环境与观测约束
  - 10.2. 完整业务用例测试与验收
    - 10.2.1. DEP-TC-001-01（DEP-UC-001）
    - 10.2.2. DEP-TC-002-01（DEP-UC-002）
    - 10.2.3. DEP-TC-003-01（DEP-UC-003）
    - 10.2.4. DEP-TC-004-01（DEP-UC-004）
    - 10.2.5. DEP-TC-005-01（DEP-UC-005）
    - 10.2.6. DEP-TC-006-01（DEP-UC-006）
    - 10.2.7. DEP-TC-007-01（DEP-UC-007）
    - 10.2.8. DEP-TC-008-01（DEP-UC-008）
    - 10.2.9. DEP-TC-009-01（DEP-UC-009）
  - 10.3. EnergyManager 专项工况（属于 DEP-TC-009-01）
  - 10.4. 需求—用例—验收双向追溯

# 1. 软件需求

**部署与配置生效约束。** Configuration 首先以标准 SQLite 运行库及 `meta_db_version.version` 校验 Schema，依据全部正式业务 View 计算唯一全局 `config_hash`。业务服务通过 Configuration RPC 获取配置及同一全局 Hash，启动或安全 Reload 后记录最后生效 Hash；CLI `config status` 显示全局一致性。运行库 Restore 不触发 Reload，不修改仓库标准 Seed，不重新引入全局配置 Hash表、模块单独版本库或模块专属 Hash。部署验收必须依据实际交付的镜像、Schema 与运行结果，不得以设计目标代替执行证据。

## 1.1 目标和功能

本系统在 Ubuntu Server 裸机上，仅通过 Docker Engine 和 Compose 运行 wind-hub 全部模块；宿主机不安装 Python/Conda。wind-hub 使用**一个统一 OCI 镜像**，根据入口角色分别启动 Configuration、CLI、Collector、Sink、Storage、Commander、Gateway G2/G1、Data Generator、EnergyManager 容器。NATS、Kafka、Redis、TDengine 和 DCEMS 属于第三方资源，镜像不包含在 wind-hub 发行包中。

<p class="table-caption">表 1-1 目标和功能</p>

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

## 1.2 约束

Configuration 正式 Schema 的 `meta_db_version.version` 为 `2.1.0`，代表 Schema 兼容性而非业务配置修订；具体运行库应以实际受控 Seed、DB 元数据和迁移结果核验，不假定已更新。Common 正式定义九项公共 RPC（八项 Unary、一项 Watch Server Streaming），部署验收须验证实际注册 Descriptor 和响应，而不以现有 `src/contracts` 源码反向决定接口设计。业务模块冷启动只需 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`；Configuration 和 CLI 独立 YAML 为例外。配置只从 Configuration RPC 读取，不保留业务 YAML、Bundle、候选、发布/激活、历史快照。运行中 Configuration 断联时业务服务使用原生效内存配置。Config 数据库恢复不自动 Reload 其他业务服务。设备现场 IP/port 存入 inst_device；服务管理地址通过 Docker DNS 主机名解析。

# 2. 用例视图

## 2.1 系统边界及上下文图

部署系统由运维管理员使用，负责受控发行包安装、独立 Configuration、CLI 与受管业务容器的生命周期和运行证据；Docker 主机、工业网络、第三方中间件、DCEMS 及设备属于外部运行环境。Configuration 是唯一业务配置权威；Docker Running 不等于业务 READY。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  OP["运维管理员"] -->|"安装与运维"| DEP["0 wind-hub 部署系统"]
  REL["发行包及摘要"] -->|"安装输入"| DEP
  DEP -->|"主机及容器管理"| HOST["Ubuntu Docker/Compose"]
  DEP -->|"独立服务管理"| CFG["Configuration Project"]
  DEP -->|"差量业务管理"| BIZ["业务 Project（含 EnergyManager）"]
  DEP -->|"运行依赖核验"| INF["NATS/Kafka/Redis/TDengine"]
  DEP -->|"工业隔离及控制闭环验收"| FIELD["Gateway G1/G2、设备与 DCEMS"]
```

<p class="figure-caption">图 2-1 部署系统 Level 0 上下文图</p>

## 2.2 业务用例及原始需求追溯

<p class="table-caption">表 2-1 完整业务用例与验收索引</p>

| 完整用例 | 业务目标 | 原始需求 | 业务场景 | 设计测试 |
|---|---|---|---|---|
| DEP-UC-001 | Ubuntu 安装与发行包校验 | DEP-01、DEP-02、DEP-03、DEP-08 | DEP-SC-001 | DEP-TC-001-01 |
| DEP-UC-002 | 管理网络与工业网络隔离 | DEP-03、DEP-08 | DEP-SC-002 | DEP-TC-002-01 |
| DEP-UC-003 | Configuration 独立启动与引导 | DEP-05、DEP-07、DEP-08 | DEP-SC-003 | DEP-TC-003-01 |
| DEP-UC-004 | CLI 与 Compose 差量业务部署 | DEP-04、DEP-06 | DEP-SC-004 | DEP-TC-004-01 |
| DEP-UC-005 | 备份恢复、升级与受控移除 | DEP-02、DEP-05、DEP-08 | DEP-SC-005 | DEP-TC-005-01 |
| DEP-UC-006 | 构建和校验发行包 | DEP-01、DEP-02、DEP-08 | DEP-SC-006 | DEP-TC-006-01 |
| DEP-UC-007 | 外部 DCEMS 与授权边界 | DEP-08、DEP-09 | DEP-SC-007 | DEP-TC-007-01 |
| DEP-UC-008 | 部署前置校验及失败恢复 | DEP-03、DEP-04、DEP-05、DEP-08 | DEP-SC-008 | DEP-TC-008-01 |
| DEP-UC-009 | EnergyManager 真实控制闭环 | DEP-05、DEP-08、DEP-09 | DEP-SC-009 | DEP-TC-009-01 |

各用例的正常、边界、故障拒绝及恢复均作为同一验收主表的工况，禁止用成功路径代替异常覆盖。

## 2.3 完整业务用例与场景

### 2.3.1 DEP-UC-001 Ubuntu 安装与发行包校验

<p class="table-caption">表 2-2 DEP-UC-001 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-001；DEP-SC-001（正常 `DEP-SC-001-N`、异常 `DEP-SC-001-E`、恢复 `DEP-SC-001-R`）；DEP-01、DEP-02、DEP-03、DEP-08 |
| 参与者与触发 | 发行管理员、受控 Ubuntu 主机；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 发布 manifest、镜像归档、SHA-256 校验单、主机权限与系统包；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 检查主机与软件来源→验证文件摘要→安装 Docker/Compose→验证加载镜像 ID 和发行标签→创建受控运行目录 |
| 输出与可观察结果 | 安装完成且归档文件、镜像 ID、运行目录和工具链可追溯 |
| 异常与恢复 | 坏包、错误本地标签或 digest 不一致直接拒绝；换回受信发行物后重新从失败步骤验收 |
| 对应验收 | DEP-TC-001-01；第10.2.1节含正常、异常和恢复观测要求 |

### 2.3.2 DEP-UC-002 管理网络与工业网络隔离

<p class="table-caption">表 2-3 DEP-UC-002 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-002；DEP-SC-002（正常 `DEP-SC-002-N`、异常 `DEP-SC-002-E`、恢复 `DEP-SC-002-R`）；DEP-03、DEP-08 |
| 参与者与触发 | 现场网络运维、Docker 主机；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 受控网卡、Bridge、device_field 与 plant_control 网段、两网关 Service ID；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 核对物理网口和地址→检查网段/路由冲突→分别创建网络→验证 G1/G2 网卡归属、跨网段隔离和授权连接 |
| 输出与可观察结果 | 网关在各自工业网、管理网共用受控 Bridge；现场网互不混用 |
| 异常与恢复 | 网口冲突、IP/路由错误、跨网越权拒绝；网络恢复后重新逐段验证，无权限自动修网 |
| 对应验收 | DEP-TC-002-01；第10.2.2节含正常、异常和恢复观测要求 |

### 2.3.3 DEP-UC-003 Configuration 独立启动与引导

<p class="table-caption">表 2-4 DEP-UC-003 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-003；DEP-SC-003（正常 `DEP-SC-003-N`、异常 `DEP-SC-003-E`、恢复 `DEP-SC-003-R`）；DEP-05、DEP-07、DEP-08 |
| 参与者与触发 | 独立 Configuration 运维管理员；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | Bootstrap YAML、SQLite 2.1.0 Seed、唯一 configuration DNS、管理员令牌和持久卷；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 核验卷所有权及网络→独立配置 Project 启动→检查 Schema/FK、Common READY 和权威 Hash→随后允许业务启动 |
| 输出与可观察结果 | Configuration 独立且唯一，记录真实生效配置、健康、日志和 Hash |
| 异常与恢复 | 无令牌、无效库、DNS/IP变更后重连失败不得 READY；恢复名称解析和合法凭据后重新查询，不由 CLI 启停 Config |
| 对应验收 | DEP-TC-003-01；第10.2.3节含正常、异常和恢复观测要求 |

### 2.3.4 DEP-UC-004 CLI 与 Compose 差量业务部署

<p class="table-caption">表 2-5 DEP-UC-004 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-004；DEP-SC-004（正常 `DEP-SC-004-N`、异常 `DEP-SC-004-E`、恢复 `DEP-SC-004-R`）；DEP-04、DEP-06 |
| 参与者与触发 | CLI 操作者、业务部署管理员；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 业务 Service 选择、合法配置闭包、镜像引用、已运行容器状态；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | CLI 与手动 Compose 采用同一 Project/服务列表→预检目标→跳过运行中容器→启动待启动容器→查询真实 Common READY |
| 输出与可观察结果 | 受管业务集合、镜像 ID、环境、Service ID 和部署后业务状态一致 |
| 异常与恢复 | 未知 Service、配置/依赖缺失与 Profile 误选拒绝；解除故障后只启动未运行对象，不能误启动 Configuration |
| 对应验收 | DEP-TC-004-01；第10.2.4节含正常、异常和恢复观测要求 |

### 2.3.5 DEP-UC-005 备份恢复、升级与受控移除

<p class="table-caption">表 2-6 DEP-UC-005 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-005；DEP-SC-005（正常 `DEP-SC-005-N`、异常 `DEP-SC-005-E`、恢复 `DEP-SC-005-R`）；DEP-02、DEP-05、DEP-08 |
| 参与者与触发 | 授权运维与恢复管理员；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 备份归档、当前 Schema、升级镜像、持久卷及删除授权；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 备份并验证一致性→隔离恢复或替换发行镜像→检查配置 Hash/业务状态→只按独立 Project 删除授权对象 |
| 输出与可观察结果 | 恢复数据完整、业务可重建、外部中间件及 Configuration 不被误删除 |
| 异常与恢复 | 损坏备份、Schema 不兼容、在途写入未知或无授权均拒绝；修复后按独立恢复证据执行 |
| 对应验收 | DEP-TC-005-01；第10.2.5节含正常、异常和恢复观测要求 |

### 2.3.6 DEP-UC-006 构建和校验发行包

<p class="table-caption">表 2-7 DEP-UC-006 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-006；DEP-SC-006（正常 `DEP-SC-006-N`、异常 `DEP-SC-006-E`、恢复 `DEP-SC-006-R`）；DEP-01、DEP-02、DEP-08 |
| 参与者与触发 | 发行构建负责人、隔离 Docker builder；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 仓库根源码、构建上下文、Dockerfile、依赖锁文件和发行配置；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 从仓库根构建单一 OCI 镜像→核验产物身份/版本→生成 release 和清单→以独立工具复核摘要与 Compose 参数 |
| 输出与可观察结果 | 可不依赖源码仓库安装的发行物与 manifest、镜像 ID、源码唯一性证据 |
| 异常与恢复 | 错误构建上下文、缺依赖、重复 deploy/src 或摘要不符拒绝交付；恢复正确源输入后重新构建 |
| 对应验收 | DEP-TC-006-01；第10.2.6节含正常、异常和恢复观测要求 |

### 2.3.7 DEP-UC-007 外部 DCEMS 与授权边界

<p class="table-caption">表 2-8 DEP-UC-007 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-007；DEP-SC-007（正常 `DEP-SC-007-N`、异常 `DEP-SC-007-E`、恢复 `DEP-SC-007-R`）；DEP-08、DEP-09 |
| 参与者与触发 | 运维管理员、外部 DCEMS 维护方；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 受许可 DCEMS、G1 工业输入映射、工业网络和独立 Vendor 控制权限；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 确认 Vendor 安装与授权边界→只校验真实工业协议读写→记录无权/无许可情况→验证不越界管理对方进程 |
| 输出与可观察结果 | 外部依赖状态与自身部署验收分开，不伪造 DCEMS 闭环成功 |
| 异常与恢复 | 无许可或物理网络不可用记录 BLOCKED；授权恢复才允许继续，不擅自修改 Vendor 镜像或授权 |
| 对应验收 | DEP-TC-007-01；第10.2.7节含正常、异常和恢复观测要求 |

### 2.3.8 DEP-UC-008 部署前置校验及失败恢复

<p class="table-caption">表 2-9 DEP-UC-008 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-008；DEP-SC-008（正常 `DEP-SC-008-N`、异常 `DEP-SC-008-E`、恢复 `DEP-SC-008-R`）；DEP-03、DEP-04、DEP-05、DEP-08 |
| 参与者与触发 | 运维审核人、CLI/Compose 受管部署；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 无效镜像、冲突网段、缺失依赖、无权操作和回滚条件；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 预检并计划变更→对非法输入提前拒绝→失败时隔离已创建资源→再次核验旧资源与持久数据 |
| 输出与可观察结果 | 拒绝原因、退出码和残留资源可观测，授权范围外不产生副作用 |
| 异常与恢复 | 预检不通过不得进入受管部署；只在前提恢复且旧对象完整时有界重试 |
| 对应验收 | DEP-TC-008-01；第10.2.8节含正常、异常和恢复观测要求 |

### 2.3.9 DEP-UC-009 EnergyManager 真实控制闭环

<p class="table-caption">表 2-10 DEP-UC-009 完整业务用例</p>

| 字段 | 设计要求 |
|---|---|
| 用例、场景及关联需求 | DEP-UC-009；DEP-SC-009（正常 `DEP-SC-009-N`、异常 `DEP-SC-009-E`、恢复 `DEP-SC-009-R`）；DEP-05、DEP-08、DEP-09 |
| 参与者与触发 | EnergyManager 运维、授权调度端、Commander/网关；接收部署操作或现场恢复指令后触发 |
| 输入及前置条件 | 有效运行配置、Redis 状态、独立 Commander 与 G2/DG 设备反馈、控制权策略；需符合当前已批准的安全权限和独立配置生命周期 |
| 主业务流程 | 启动业务角色并验证配置→授权使能与目标→观察逐周期计算与设备设定→关联 Commander 受理/执行/设备反馈→测试 DCEMS 并存 |
| 输出与可观察结果 | 周期、指令、权限、执行结果与真实测量反馈可关联，运行错误不伪 READY |
| 异常与恢复 | Config/Redis/Commander 故障、过期值、UNKNOWN 写、控制权冲突阻断非法新指令；恢复后按新安全周期复核 |
| 对应验收 | DEP-TC-009-01；第10.2.9节含正常、异常和恢复观测要求 |

## 2.4 关键部署交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant O as 运维
  participant D as Docker/Compose
  participant C as Configuration
  participant M as CLI
  participant B as 业务 Service
  O->>D: 预建共享网络并独立启动 Configuration
  D->>C: 独立 Bootstrap、校验 SQLite Schema
  C-->>O: READY、权威全局 Hash
  O->>M: 选择业务服务并执行 deploy plan/up
  M->>C: 预检 Service 的配置闭包
  C-->>M: 同事务 DTO 与 Hash
  M->>D: 差量启动允许的业务容器
  D->>B: SERVICE_ID、CONFIGURATION_ENDPOINT
  B->>C: 冷启动加载配置
  C-->>B: 强类型配置及 Hash
  B-->>M: 真实 Common Status
  M-->>O: 区分容器 Running 和业务 READY
```

<p class="figure-caption">图 2-2 Configuration 独立启动和业务差量部署时序</p>

# 3. 逻辑视图

## 3.1 运行角色与管理边界

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  OP["运维人员"] --> DOCKER["Ubuntu Docker/Compose"]
  DOCKER --> CFG["Configuration 独立容器"]
  CFG --- DB[("SQLite／meta_db_version.version=2.1.0（设计目标）")]
  OP --> CLI["CLI 独立/临时容器"]
  CLI -->|"只管理业务容器"| DOCKER
  DOCKER --> BIZ["Collector/Sink/Storage/Commander/G2/G1/DG/EnergyManager"]
  BIZ -->|"gRPC 当前配置"| CFG
  CLI -->|"配置 CRUD"| CFG
  CLI -->|"业务 Info/Status/Reload"| BIZ
  BIZ --> INF["NATS/Kafka/Redis/TDengine/工业网络"]
```

<p class="figure-caption">图 3-1 统一 OCI 镜像与 Configuration 独立管理</p>

**一份 Compose 可以在多个独立 Project 中运行显式选中的服务**：Configuration 使用 `-p windhub-config up -d --no-deps configuration`，业务使用 `-p windhub-business up -d --no-deps <services...>`，基础设施使用 `-p windhub-infra`。三者共享预先创建的 `external` Docker 网络；CLI 不对 Configuration 执行 start/stop/restart/down/upgrade。不要通过业务项目不带服务名的 `up` 自动创建 Configuration；业务项目的 `down` 只影响所属项目且不得清理外部网络与数据库卷。

## 3.2 真实业务链路与三出口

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

<p class="figure-caption">图 3-2 三个最终出口及 DCEMS 控制反馈</p>

Gateway1→DCEMS 使用工业协议目标链；必须由当前 Gateway Task、现场网段、地址、功能码和 Server/Client 角色共同确定有效通信，不依据容器名称推断协议方向。Gateway2 源输入与 Gateway1 工业输出使用相互独立的 Service、Task、设备身份、工业端口、变量空间和控制路由。

## 3.3 EnergyManager 控制边界

EnergyManager 是单独业务进程，使用统一 OCI 镜像和 `serve energy-manager` 目标入口；进程冷启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 两项引导参数。Redis 设备状态输入、Commander 控制提交与结果查询、控制模式、设备能力、周期、资源及有效配置均由 Configuration 类型化运行配置提供，不在 Compose 引入第二套参数。

<p class="table-caption">表 3-1 EnergyManager 运行角色和控制边界</p>

| 依赖或通路 | 部署责任 | 必须核验的安全语义 |
|---|---|---|
| Configuration → EnergyManager | 启动前 Configuration 可用；Service/Task/设备配置完整 | GetConfig 是实际已生效快照，ReloadConfig 显式原子切换 |
| Sink → Redis → EnergyManager | Redis 及上游采集链真实可达 | 状态质量和源时间必须可验证，断联不得延长旧值有效期 |
| EnergyManager → Commander → G2 → Data Generator/设备 | Commander 真实控制服务、授权与设备协议链路可达 | 受理、I/O 结果、物理反馈分别验收，UNKNOWN 不重发 |
| CLI → EnergyManager | Common 九项（含 Watch）及两个 EnergyManager 专用 Unary RPC 可访问；控制过程订阅走 Common.Watch 业务 Topic | 遥控使能、遥调目标、过程订阅均按正式契约授权 |
| G1 → DCEMS → Commander | 原有 DCEMS 真实工业控制链保留 | EnergyManager 与 DCEMS 控制权冲突不得绕过 Commander 安全规则 |

服务可因依赖暂不可达保持非就绪或降级，启动顺序不是安全恢复的充分证据。不得凭 Compose 容器 Running 推断控制 READY。

## 3.4 部署依赖与控制权

<p class="table-caption">表 3-2 部署依赖与控制权核验矩阵</p>

| 阶段 | 前置条件 | 操作及交互 | READY 与失败的独立判据 |
|---|---|---|---|
| 配置服务 | 单独 Compose Project 中 Configuration 可用且 SQLite 完整 | 先启动并核对该 Service 的真实身份与可用性 | 未就绪不得自动启动已使能控制任务 |
| 基础设施 | Redis、NATS、Kafka、TDengine 按实际部署需求可达 | 对各目标进行实际服务检查，不以容器存在代替业务健康 | 缺关键依赖时降级/拒绝新控制 |
| EnergyManager | 有效 `serv_`/任务及设备、控制点映射 | 配置来源与当前已生效 全局 config_hash 一致 | 配置缺失时 NOT_READY，不能默默使用默认控制参数 |
| 真实数据 | Sink 从 Collector 经 NATS 可靠转送到 Redis | 输入包含设备/测点、质量和源时标 | 过期/坏质量不得被当作有效零值 |
| 控制链 | Commander 与 G2 在实际网络注册和授权 | EnergyManager 发起逐机控制请求，接受幂等与 Fencing 裁决 | ACCEPTED、执行终局和物理反馈分别验收 |
| 并行控制 | DCEMS 经 G1 进入 Commander，EnergyManager 同时在线 | 同设备冲突请求统一由 Commander 业务权限规则裁决 | 不允许两路绕行、竞争性写入或未知结果盲重发 |

# 4. 进程视图

## 4.1 主机调查和准备

目标 Ubuntu Server 24.04 LTS。先核对 CPU 架构、磁盘、物理网卡、交换机多 MAC 支持、工业协议网段及宿主路由，示例值不允许未经现场核验投入生产。

```bash
cat /etc/os-release
uname -m
ip -br addr
ip route
lsblk -f
df -h
```

## 4.2 从 Ubuntu 官方系统安装 Docker Engine 与 Compose（联网）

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

## 4.3 完全离线环境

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

## 4.4 复制 Release 与校验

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

## 4.5 初始化目录与网络

以下 Bridge、macvlan 网段和物理网卡仅为示例，先调查存在的 Docker 网络并核验现场规划，不得重复创建或接管已有网络。

```bash
sudo docker network create -d bridge --subnet 172.28.10.0/24 windhub
sudo docker network create -d macvlan --subnet=192.168.40.0/24 --gateway=192.168.40.1 -o parent=enp2s0 device_field
sudo docker network create -d macvlan --subnet=192.168.50.0/24 --gateway=192.168.50.1 -o parent=enp3s0 plant_control
sudo docker network inspect windhub device_field plant_control
```

## 4.6 独立启动 Configuration

```bash
cd /srv/wind-hub/deploy
sudo docker compose --env-file .env -p windhub-config -f compose.yaml up -d --no-deps configuration
sudo docker compose --env-file .env -p windhub-config -f compose.yaml logs --tail=100 configuration
```

SQLite 仅首次初始化；必须分别验证 `Common.GetServiceStatus`、数据库 Schema `2.1.0`、integrity/FK、当前全局 Hash 和实际配置可用性。Configuration 不由 CLI 创建、关闭或升级。

随发行物的 SQLite 是默认禁用的示例/初始化配置，不保证其 `serv_*` Service ID、Task、设备及 PointTable 与现场 Compose 服务名一致。安装时必须先通过 Configuration Resource CRUD 以事务方式补齐实际 Service/Task/Device/Sink，并与 `deploy/.env` 中的各 `*_ID` 对齐；G2/G1 必须是相互独立的有效 Gateway Service，不能复用单一示例身份。各业务管理 `bind_host` 必须是受控 Docker Bridge 可访问的监听地址，不能使用示例 SQLite 中的 `127.0.0.1` 回环地址。CLI `deploy up` 对目标服务逐一执行 RuntimeConfig 预检；预检不通过不得启动。

## 4.7 启动 internal 中间件或校验 external

internal 模式下，先将 `NATS_IMAGE`、`KAFKA_IMAGE`、`REDIS_IMAGE`、`TDENGINE_IMAGE` 配置为实际验证的固定摘要，并提供有效 Kafka KRaft Cluster ID。四个第三方服务必须在独立 `windhub-infra` Project 管理。

```bash
sudo docker compose --env-file .env -p windhub-infra -f compose.yaml --profile infrastructure up -d --no-deps nats kafka redis tdengine
```

external 模式只验证连接和授权，不能启动、删除用户的外部中间件或 DCEMS。Kafka listeners、JetStream 存储及 TDengine 数据目录需要用实际镜像验证。

## 4.8 手动启动全部业务或选择模块

```bash
sudo docker compose --env-file .env -p windhub-business -f compose.yaml config --quiet
sudo docker compose --env-file .env -p windhub-business -f compose.yaml up -d --no-deps collector-realtime collector-reliable sink storage commander gateway-g2 gateway-g1 data-generator energy-manager
sudo docker compose --env-file .env -p windhub-business -f compose.yaml ps
```

选择性部署仅从服务列表中删除不需要的业务服务或注释对应 Compose 段。各业务只使用 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` 和必要的角色令牌/运行凭据，不读取历史业务 YAML。

## 4.9 CLI 启动与一键部署

CLI 独立运行在 `windhub-cli` Project 中，挂载 Docker Socket 以及宿主同路径的 `/srv/wind-hub`。以下命令通过统一镜像 ENTRYPOINT，执行现行 CLI 的部署操作：

```bash
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy validate
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy plan
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy up --all
sudo docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli deploy status
```

`deploy up --all` 只选择 Compose 中实际定义的业务 Service；启动前必须检查 Configuration READY 和 Compose 配置。`deploy down --yes` 仅对 `windhub-business` Project 生效，不包含 `-v`，不会清理 Configuration、基础设施和数据卷。

## 4.10 真实验收

分别检查镜像 ID、Docker Project/网络归属、Configuration 当前配置、各服务 Common Info/Status、NATS/JetStream、Kafka、Redis、TDengine、G2/G1 工业协议连接及 DCEMS 的实际控制反馈。AGC/AVC/PFR、三出口联测、异常恢复及容量必须以现行跨模块测试设计的独立真实环境证据判定，不能以容器已启动代替 PASS。

## 4.11 EnergyManager 完整启动与复核

在独立 Configuration 已就绪、有效 Service 配置已提交、Redis 和 Commander/Gateway 依赖可用后，使用与其余业务一致的 Compose/CLI 命令启动 `energy-manager`。启动不改变 Configuration 的独立生命周期，也不自动启用遥控。通过 Common `GetServiceStatus`、`GetConfig`、`GetCapabilities` 核验实际配置、依赖和接口；再经授权显式控制使能及目标设置，订阅逐设备控制数据，并核对 Commander request_id、G2 模型响应和测量反馈。无法满足前置条件须如实记录 BLOCKED/NOT_READY，不以模拟命令补齐链路。

# 5. 开发视图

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

# 6. 物理视图（部署视图）

## 6.1 网络与故障域

`windhub` 为 Docker 用户定义 Bridge，提供容器 DNS、gRPC、基础设施管理；`plant_control` 和 `device_field` 为两个不同工业 macvlan，Gateway2 接入 device_field（源设备网），Gateway1 接入 plant_control（DCEMS 场站控制网）；均同时接入管理 Bridge，拥有两个 IP。工业静态 IP 在部署配置指定，业务服务连接 Configuration 不使用固定 IP。不得默认更改宿主机网卡 IP、路由、交换机配置或防火墙；现场必须核对交换机是否允许多个 MAC、主机和 macvlan 的直接互通限制、网段冲突、默认路由、控制/设备网的物理隔离。

## 6.2 单一 OCI 镜像与 Compose 原则

所有 wind-hub 服务共用一个由发行物 manifest 中的镜像 ID 和文件摘要验证的 OCI 镜像；在线可使用不可变仓库摘要，离线必须使用本地镜像 ID 可核验的唯一发行标签，不依赖访问在线仓库；Configuration 使用独立 `windhub-config` Project，CLI 使用独立 `windhub-cli` Project，业务使用 `windhub-business` Project。NATS、Kafka、Redis、TDengine 是具备 `infrastructure` Profile 的可选第三方服务，使用独立 `windhub-infra` Project，external 模式下不得启动或删除它们。共享预建 `windhub` Bridge；Gateway G2/G1 分别加入不同的外部 macvlan。

## 6.3 统一 Compose 定义

以下为**目标部署契约**；落地时必须更新唯一生产 `deploy/compose.yaml`，不得同时维护第二份运行配置。本节的目标 Compose 是部署验收基线，交付时必须在真实发布文件中逐项核对：

```yaml
# Single deployment manifest. Start Configuration in a separate Compose project.
# Networks are external: create and validate bridge/macvlan before deployment.
# All business modules run the SAME pinned image and use typed Configuration RPC.
x-windhub-image: &windhub-image ${WINDHUB_IMAGE:?Set the verified image reference}
x-business-env: &business-env
  CONFIGURATION_ENDPOINT: configuration:50051

services:
  # Operator managed separately: -p windhub-config up -d configuration
  configuration:
    image: *windhub-image
    hostname: configuration
    command: ["serve", "configuration", "--config", "/opt/wind-hub/deploy/configuration.yaml"]
    environment:
      WIND_HUB_CONFIGURATION_ADMIN_TOKEN: ${WIND_HUB_CONFIGURATION_ADMIN_TOKEN:?Set the Configuration admin token}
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
      WIND_HUB_CONFIGURATION_ADMIN_TOKEN: ${WIND_HUB_CONFIGURATION_ADMIN_TOKEN:?Set the Configuration admin token}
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

# 7. 对外接口与通信契约

本模块不提供入站 gRPC Service 或专用 Proto；公共接口以正式 Common、Configuration 和业务模块接口设计为权威，部署只负责可达性、安全性和实际调用验证。

## 7.1 RPC 与运行状态部署核验

<p class="table-caption">表 7-1 Common 配置接口部署核验</p>

| 检查对象 | 部署核验及失败判据 |
|---|---|
| CommonService 九项 RPC | 对照正式 Common 设计核实运行时 Service Descriptor、权限和实际返回；缺失接口为验收失败，不以其他接口替代 |
| `GetConfig` | 查询各业务服务**最后成功生效**的类型化配置及 Hash，不将候选或 Configuration 当前数据库 Hash 冒充已生效状态 |
| `ReloadConfig` | 显式、安全应用；失败保留旧已生效配置及 Hash，Configuration 自身仅重载独立 Bootstrap，不自动触发下游重载 |
| `Watch` | 验证 `service.status` 首帧、变化、鉴权、Gap、取消、缓冲及资源回收，不以轮询冒充订阅 |
| `GetServiceRuntimeConfig` | 只由 Configuration 提供同事务的完整运行配置 DTO 和全局 Hash；与目标服务的 `GetConfig` 职责不同 |

接口字段、错误码与完整消息定义分别以 Common、Configuration 及对应模块正式设计为权威。部署设计只规定可达性、操作顺序和验收，不复制 Proto 定义。

# 8. 专题技术设计

## 8.1 运行维护与安全

Configuration 和 CLI 的 YAML 原样作为各自引导，不由业务模块读取；业务容器的服务信息、监听端口、Farm/Task enabled、设备与点表均由 SQLite 当前 View 经 gRPC 获取。`GetServiceInfo` 返回身份/软件元数据；`GetServiceStatus` 返回真实运行状态、依赖及当前已生效的 全局 config_hash；CLI 修改 SQLite 后显式调用业务 `ReloadConfig`。Configuration 的 `CommonService.ReloadConfig` 仅对自身独立 Bootstrap 安全生效，不重载业务 View 缓存，也不触发其他业务模块 Reload；恢复数据库文件不会自动触发下游生效。

运维必须检查：Docker Socket/代理属于高权限接口；无认证的服务 gRPC 不直接发布宿主公网端口；业务容器默认非 root、最小权限、无 privileged 模式；Configuration 持久卷启动前必须检查实际运行 UID/GID 的读写权限，不满足则拒绝启动，不得通过无条件 root 或放宽目录权限规避；工业 macvlan 与管理 Bridge 物理隔离；基础设施必要密码和第三方许可不进入统一镜像/日志/发行包。

## 8.2 备份、恢复、升级与移除

**备份**：Configuration 使用 SQLite Backup API 导出当前一致性文件；分别备份 Commander 审计、Sink DLQ、Storage/TDengine、Kafka/NATS/Redis 和需要的 Generator 记录。不要在 SQLite WAL 活动期间裸复制单个 `.sqlite3` 文件。备份文件记录 SHA-256、时间、源版本和恢复演练结果。

**恢复**：通过 Configuration 数据库管理接口验证 SQLite 目标 Schema 版本 `2.1.0`、integrity/FK、完整 Schema，再隔离替换、重开连接。Configuration 恢复不触发业务 Reload。其他数据按 Kafka Ack/TDengine 幂等和审计安全边界恢复，不能用旧 seed 覆盖活动数据库。

**升级**：核对新镜像 digest→备份→`docker compose config`→逐模块替换业务容器→检查 Info/Status 和三出口全链路；Configuration 由运维独立升级，不受 CLI 管理。单实例 Storage 不做无验证多实例滚动。不能未经现场同意自动变更数据 Schema、外部网卡或硬件配置。

**删除**：`docker compose -p windhub-business down` 仅管理业务 Project；Config、外部网络、第三方 external 服务和业务数据卷不属于该命令的删除目标。不得默认 `down -v`。只有经授权、备份且独立停机，才允许卸载 Config project、数据卷与共享网络。

## 8.3 发行完整性与外部交付

`deploy/build_release.py` 输出唯一 wind-hub OCI 镜像 tar、固定镜像 digest、生产 Compose、两份引导 YAML、SQLite 初始库、`USAGE.txt`、`manifest.json` 与 `checksums.sha256`；选用 `--ubuntu-packages` 时包含完整的 `ubuntu-debs/` 依赖目录。构建时校验镜像完整摘要并禁止覆盖既有 release。第三方 NATS/Kafka/Redis/TDengine/DCEMS 镜像、现场秘密与许可均不打包。发行物必须可脱离源码仓库部署；验收分别核对 `sha256sum -c checksums.sha256`、单镜像全部角色、真实 Compose 解析、Configuration 初始化和三出口业务状态，不能以 Docker Running 冒充业务验收。

### 8.3.1 G1/G2 与 DCEMS 完整交付边界

<p class="table-caption">表 8-1 生产部署及 DCEMS 接入交付核对</p>

| 交付对象 | 必备内容与验证方法 | 不纳入 wind-hub Release 的对象 |
|---|---|---|
| wind-hub | 唯一 OCI 镜像、全部可选择业务角色、Configuration/CLI 引导及统一 Compose | 现场 PLC 固件 |
| 当前配置 | Configuration SQLite 种子、版本及结构完整性校验、Service/Task/PointTable/地址映射 | 历史 YAML 配置仓库 |
| 工业网络 | G2 的 device_field、G1 的 plant_control，均通过可信 bridge 管理 gRPC | 实际第三方工业设备 |
| 三出口 | Sink→Redis、Sink→G1 Modbus、Sink→Kafka→Storage→TDengine 真实连通 | 第三方消息中间件镜像 |
| DCEMS | 固定工业协议输入和控制映射、设备/寄存器身份、采样与控制双向验证 | DCEMS Vendor 镜像、授权密钥和私有数据库 |
| 全链路证据 | 同源 run_id、三出口读回、DCEMS 真正控制、Commander 请求级结果、DG 物理反馈 | 以 Mock 替代任何正式链路 |

DCEMS 的私有安装与版本管理不由 wind-hub CLI 管理；其输入测点和控制映射的现场可用性需在部署验收中由工业协议真实读写验证。许可证缺失或现场网络不可达时相应用例标记 BLOCKED，不能据此把 wind-hub 的其他独立模块错误裁为失败，也不能将完整闭环判 PASS。

# 9. 配置设计

## 9.1 Compose 引导与部署参数

<p class="table-caption">表 9-1 配置清单字段</p>

| 参数 | 来源 | 约束 |
|---|---|---|
| `WINDHUB_IMAGE` | `deploy/.env` | 在线可引用不可变仓库摘要；离线使用经 manifest 中 image ID 核验的本地唯一发行标签；任何标签均不得与不同镜像 ID 复用 |
| `WIND_HUB_DEPLOY_ROOT` | 宿主机部署根 | CLI 容器与宿主机使用一致的绝对挂载路径 |
| `*_ID` | `deploy/.env` | 必须对应 Configuration SQLite 中存在的服务记录 |
| `G2_DEVICE_IP` / `G1_PLANT_IP` | 现场网络规划 | 两个不同 macvlan 的有效静态地址 |
| `NATS_IMAGE`、`KAFKA_IMAGE`、`REDIS_IMAGE`、`TDENGINE_IMAGE` | 第三方镜像清单 | internal 模式启用前必须经过固定摘要核验 |
| `KAFKA_CLUSTER_ID` | 新建 Kafka KRaft 集群 | 由运维初始化，不得覆盖已有数据卷的集群身份 |
| `WIND_HUB_*_TOKEN` | 运维环境 | 不进入镜像、源代码、日志或提交记录 |

业务点表、设备协议、采集任务、投递路由、物理模型及 Farm enabled 不复制到 Compose 或业务 YAML，统一采用当前 Configuration gRPC 契约。

## 9.2 目录与配置源规范

项目唯一部署源为 `deploy/`，运行产品所有业务配置仅由 Configuration SQLite 访问，Configuration/CLI 独立引导文件分别为 `deploy/configuration.yaml` 与 `deploy/cli.yaml`。顶层 `configs/` 不属于产品结构；产品发行包与运行容器不得引用 `configs/` 的 YAML 作为业务配置来源。Device/PointTable/Farm/Service/Task 数据是 SQLite 当前结构化数据，Data Generator 的 CSV Recording 和业务输入文件是业务数据，不归入旧配置仓库。所有模块的启动、Reload、Info/Status 一律使用 Contracts 的类型化当前配置契约。

# 10. 测试与验收

**全模块部署一致性门禁：**Configuration 先独立启动并验证实际 Schema/全局 View Hash，再启动业务服务；CLI 与手动 Compose 按相同 Service ID、环境和镜像摘要检查。Core 是宿主库，不能作为独立 Container/Service 启动；其 ADS/Modbus/IEC104 Client 依赖与 Gateway、Sink 的工业 Server 依赖分开验收。G1、G2 的真实工业网段、Data Generator、Collector、Sink 的 Redis/Modbus/Kafka 输出、Storage TDengine 读回及 Commander 控制闭环分别记录。每一业务服务注册 Common 九项时须验证 Watch 的状态首帧、变化、权限、Gap、取消与资源回收，不让订阅触发业务 I/O；未实现的目标接口必须标明 NOT_IMPLEMENTED，而非通过部署健康检查充当 PASS。

本章遵循最新总体逻辑架构设计的统一测试制度，并按最新设计模板的 UC 工况覆盖原则执行。脚本参数、打包/文件校验在 `tests/scripts/deployment/` 与 `tests/scripts/release/`；真实系统安装、Compose、配置服务和业务运行验收在 `tests/e2e/deployment/`。不得以脚本 dry-run 或 Mock 容器代替 Ubuntu 裸机安装及真实工业网络验收。

## 10.1 测试范围、环境与观测约束

所有运行工况固定镜像 digest、发行物 SHA-256、Docker/Compose 版本、配置全局 Hash、Service ID、网络和现场拓扑；真实生产依赖不以 Mock、dry-run 或容器 Running 代替。异常注入记录注入时刻、观察窗口、禁止行为、恢复条件与恢复时间；缺少真实物理网卡或合法 Vendor 授权时标记 BLOCKED/NOT_RUN。

真实源目录只能是仓库根 `src/`，Dockerfile 用根目录作为构建上下文；`deploy/src/` 不属于发行物。错误构建上下文须在隔离环境中失败且不污染正式发行输出，不以现有源码路径决定业务部署需求。

## 10.2 完整业务用例测试与验收

### 10.2.1 DEP-TC-001-01（DEP-UC-001）

<p class="table-caption">表 10-1 DEP-UC-001 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-001 / DEP-TC-001-01**；DEP-01、DEP-02、DEP-03、DEP-08 |
| 测试范围与环境 | `e2e/functional`；真实 Ubuntu、Docker/Compose、发行包与网络权限；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-001-N/E/R； Ubuntu 裸机准备、Docker/Compose 安装、完整发行包校验；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 对照发行清单执行实际安装并核对所有文件摘要；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 安装可重现，镜像摘要与文件校验一致；异常约束：错误镜像摘要、加载镜像 ID 与 manifest 不符、文件损坏必须阻止部署；恢复判据：修复/更换损坏发行件、重新校验摘要后仅对未完成的安装阶段有界重试，不覆盖旧有效数据 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（待运行收集核实）；**NOT_RUN** |

### 10.2.2 DEP-TC-002-01（DEP-UC-002）

<p class="table-caption">表 10-2 DEP-UC-002 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-002 / DEP-TC-002-01**；DEP-03、DEP-08 |
| 测试范围与环境 | `e2e/functional`；真实 Ubuntu 双工业网卡、macvlan 和隔离设备；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-002-N/E/R； 创建 bridge、G1 plant_control 与 G2 device_field macvlan；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 启动真实 G1/G2 网络和工业端口并尝试越权互通；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | G1_SERVICE_ID/G2_SERVICE_ID 不同且绑定分别是 plant_control/device_field；错误网段、角色交换和 Task 指向错误 Service 必须在预检失败；真实物理网卡工业互通与隔离可验证；异常约束：错误物理网口与跨角色访问必须拒绝；恢复判据：恢复正确物理网口、授权网段和可解析管理网络后重新验证 G1/G2 互通与隔离；严禁以放宽网络隔离实现恢复 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（待运行收集核实）；**NOT_RUN** |

### 10.2.3 DEP-TC-003-01（DEP-UC-003）

<p class="table-caption">表 10-3 DEP-UC-003 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-003 / DEP-TC-003-01**；DEP-05、DEP-07、DEP-08 |
| 测试范围与环境 | `e2e/functional`；隔离配置数据库、真实容器引擎；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-003-N/E/R； Configuration 独立启动、SQLite seed 初始化及健康验证；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 启动 Configuration、查询 Common，再调用 CLI --all；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | ID/外键闭包一致，Common READY，不被 CLI --all 误启停；异常约束：无效 Seed/外键拒绝；Configuration hostname 解析失败或实例重建换 IP 后须按名称重连；管理员令牌缺失/无效拒绝，CLI 不启动 Configuration；恢复判据：恢复唯一 Configuration hostname、有效管理员凭据与正确 Seed，按原 Service ID 重新连接并核验全局 Hash；不由 CLI 自动重建配置服务 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（待运行收集核实）；**NOT_RUN** |

### 10.2.4 DEP-TC-004-01（DEP-UC-004）

<p class="table-caption">表 10-4 DEP-UC-004 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-004 / DEP-TC-004-01**；DEP-04、DEP-06 |
| 测试范围与环境 | `e2e/functional`；固定 config_hash 和真实业务容器；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-004-N/E/R； 手动 Compose 与 CLI 选择性启动相同业务集；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 依次以 Compose 与 CLI 启动完全一致的服务集并对比；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 实际业务容器与参数等价，真实末端可读回；异常约束：不允许隐式依赖启动或错误的配置引用；恢复判据：修复缺失依赖、错误 Service ID 或 Compose 选择后只重试未启动业务容器；已运行容器和外部数据保持不变 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（待运行收集核实）；**NOT_RUN** |

### 10.2.5 DEP-TC-005-01（DEP-UC-005）

<p class="table-caption">表 10-5 DEP-UC-005 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-005 / DEP-TC-005-01**；DEP-02、DEP-05、DEP-08 |
| 测试范围与环境 | `e2e/reliability`；独立测试发行包与可恢复持久数据；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-005-N/E/R； 升级、备份、恢复和选择性删除；故障/恢复的注入持续时间、观察窗口在用例配置中记录；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 实施升级、恢复、选择性停止并复核外部资源；记录故障注入起止、恢复时刻、数据校验结果；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 不破坏外部服务、Vendor、持久数据和独立 Configuration；对升级/备份或 Vendor 授权所涉及的数据完整性、权限与资源安全不变量独立验收；异常约束：损坏备份/外部资源不可被静默删除；恢复判据：仅在验证备份完整、恢复目标合法和审批完成后实施受控恢复；复核旧配置生效态、业务 Hash 及外部数据无损 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（待运行收集核实）；**NOT_RUN** |

### 10.2.6 DEP-TC-006-01（DEP-UC-006）

<p class="table-caption">表 10-6 DEP-UC-006 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-006 / DEP-TC-006-01**；DEP-01、DEP-02、DEP-08 |
| 测试范围与环境 | `module/functional`；仓库根 src、Docker builder、发行脚本；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-006-N/E/R； 发行包生成、镜像构建、Compose 静态解析；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 从仓库根构建并独立验算最终镜像与静态 Compose；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 文件、依赖与参数契约合法，失败明确退出；异常约束：新增可执行的负向 pytest：在隔离 Docker 环境运行 `docker build -f deploy/Dockerfile deploy`，断言非零退出且失败确因根构建输入缺失；正确命令须明确 `.` 为上下文。该测试未真实收集和执行前记录为 `MISSING`，不能以 Dockerfile 静态检查冒充通过。检查正式镜像只含根源码，部署输出不能包含 deploy/src 镜像副本；恢复判据：将构建上下文恢复为仓库根目录，重新构建并核验镜像依赖和摘要，不用 deploy/src 影子副本替代 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（待运行收集核实）；**NOT_RUN** |

### 10.2.7 DEP-TC-007-01（DEP-UC-007）

<p class="table-caption">表 10-7 DEP-UC-007 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-007 / DEP-TC-007-01**；DEP-08、DEP-09 |
| 测试范围与环境 | `e2e/reliability`；实际隔离部署环境，明确 Vendor/网络前置；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-007-N/E/R； DCEMS 外部系统边界及许可缺失；外部 Vendor 镜像、有效/无效许可与部署命令；故障/恢复的注入持续时间、观察窗口在用例配置中记录；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 启动部署并验证真实 Vendor 联测资格；记录故障注入起止、恢复时刻、数据校验结果；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 清楚区分外部授权阻塞与 wind-hub 服务通过；对升级/备份或 Vendor 授权所涉及的数据完整性、权限与资源安全不变量独立验收；异常约束：不得私自修改或启停 Vendor；缺许可 BLOCKED；恢复判据：Vendor 许可恢复后仅做授权范围内的真实验证；DCEMS 无权或网络不通时保持 BLOCKED，不操作其私有进程 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（待新增或收集核实）；**NOT_RUN** |

### 10.2.8 DEP-TC-008-01（DEP-UC-008）

<p class="table-caption">表 10-8 DEP-UC-008 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-008 / DEP-TC-008-01**；DEP-03、DEP-04、DEP-05、DEP-08 |
| 测试范围与环境 | `module/functional`；实际隔离部署环境，明确 Vendor/网络前置；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-008-N/E/R； 部署前置校验及失败回滚；非法镜像、网段冲突、缺失依赖；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 执行预检和部署失败恢复；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 回滚后持久数据完整、退出码正确；异常约束：不能残留未授权端口、半完成资源；恢复判据：解除无效镜像、网络冲突和权限不足后重新执行预检；已失败事务无孤儿容器、外部网络或被误删的持久卷 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（待新增或收集核实）；**NOT_RUN** |

### 10.2.9 DEP-TC-009-01（DEP-UC-009）

<p class="table-caption">表 10-9 DEP-UC-009 部署测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **DEP-UC-009 / DEP-TC-009-01**；DEP-05、DEP-08、DEP-09 |
| 测试范围与环境 | e2e/functional+reliability；真实 Configuration、Redis、Commander、G2、DG/独立协议设备；DCEMS 并行测试需合法授权与真实对端；不以模拟服务代替真实验收链 |
| 前置条件 | 发行物及镜像版本已核验；按本场景准备隔离测试资源、可恢复旧数据和有效权限，预先记录当前状态/Hash；不满足时 BLOCKED |
| 工况与输入 | DEP-SC-009-N/E/R； EnergyManager 独立业务角色部署、配置及实际控制闭环；正常合法输入、边界值、非法输入、断连及恢复均需执行 |
| 执行与观测 | 配置就绪后启动 EnergyManager，验证 Common 和专用 RPC，真实执行 Redis→EnergyManager→Commander→G2→DG/设备反馈，观察与 DCEMS 并行控制；异常拒绝必须可观察且记录实际输出与退出码 |
| 验收判据 | 同一镜像与 Service ID 正确、配置和 READY 真实；控制目标/计算周期/逐机指令/受理/执行及物理读回可关联；两控制源经过 Commander 独立裁决；异常约束：Configuration、Redis、Commander 故障、权限缺失、无效设备映射、目标旧 Hash、执行 UNKNOWN、DCEMS 控制权冲突均禁止越权下发；恢复判据：Configuration、Redis、Commander 恢复到合法状态后重新加载有效 Hash、确认控制授权，并以新控制周期验证安全闭环；UNKNOWN 写不得自动重发 |
| 证据与结果 | 镜像 SHA/digest、Compose、Service ID、配置 Hash、命令输出、运行日志、故障注入及解除时标、独立对端读回；pytest nodeid 由独立测试收集确定（NOT_RUN）；**NOT_RUN** |

## 10.3 EnergyManager 专项工况（属于 DEP-TC-009-01）

<p class="table-caption">表 10-10 EnergyManager 部署与安全闭环验收（测试 ID、场景）</p>

| 测试 ID | 场景 | 核心断言 | 证据 |
|---|---|---|---|
| DEP-EM-01 | Compose 全量声明及角色启动 | `energy-manager` 在唯一 Compose 中、使用同一镜像且引导参数一致；不被缺省注释遗漏 | 配置渲染、容器启动记录 |
| DEP-EM-02 | Configuration 未就绪、Redis 或 Commander 故障 | 不会产生未经授权的新控制；实际健康与依赖状态准确 | GetServiceStatus、日志、Command 查询 |
| DEP-EM-03 | CLI Common、遥控、遥调、订阅 | 九项公共接口（含 Watch）与两个专用 Unary RPC 由真实服务提供，权限和执行边界可验证 | RPC 结果、授权拒绝与订阅记录 |
| DEP-EM-04 | 真正执行闭环 | Redis 状态 → EnergyManager → Commander → Gateway G2 → DG/设备反馈可关联，不能把受理当功率达标 | 源事件、周期 ID、request_id、测量反馈 |
| DEP-EM-05 | 和 DCEMS 控制通路共存 | 两种控制需求经过统一 Commander 设备权限、Fencing 与状态裁决，无冲突并发绕行 | 并发请求及逐项执行结果 |


专项工况是 DEP-UC-009 的复合异常/正常分支，不是另外五个独立的完整 TC；每项须提供真实观测结果。无效许可、不可控工业网络或缺少独立对端时记录 BLOCKED，不能据此宣布完整 E2E 通过。

## 10.4 需求—用例—验收双向追溯

<p class="table-caption">表 10-11 部署需求与正式验收对应表</p>

| 原始需求 | 覆盖 UC | 覆盖 SC | 独立验收 TC |
|---|---|---|---|
| DEP-01 | DEP-UC-001、DEP-UC-006 | DEP-SC-001、DEP-SC-006 | DEP-TC-001-01、DEP-TC-006-01 |
| DEP-02 | DEP-UC-001、DEP-UC-005、DEP-UC-006 | DEP-SC-001、DEP-SC-005、DEP-SC-006 | DEP-TC-001-01、DEP-TC-005-01、DEP-TC-006-01 |
| DEP-03 | DEP-UC-001、DEP-UC-002、DEP-UC-008 | DEP-SC-001、DEP-SC-002、DEP-SC-008 | DEP-TC-001-01、DEP-TC-002-01、DEP-TC-008-01 |
| DEP-04 | DEP-UC-004、DEP-UC-008 | DEP-SC-004、DEP-SC-008 | DEP-TC-004-01、DEP-TC-008-01 |
| DEP-05 | DEP-UC-003、DEP-UC-005、DEP-UC-008、DEP-UC-009 | DEP-SC-003、DEP-SC-005、DEP-SC-008、DEP-SC-009 | DEP-TC-003-01、DEP-TC-005-01、DEP-TC-008-01、DEP-TC-009-01 |
| DEP-06 | DEP-UC-004 | DEP-SC-004 | DEP-TC-004-01 |
| DEP-07 | DEP-UC-003 | DEP-SC-003 | DEP-TC-003-01 |
| DEP-08 | DEP-UC-001、DEP-UC-002、DEP-UC-003、DEP-UC-005、DEP-UC-006、DEP-UC-007、DEP-UC-008、DEP-UC-009 | DEP-SC-001、DEP-SC-002、DEP-SC-003、DEP-SC-005、DEP-SC-006、DEP-SC-007、DEP-SC-008、DEP-SC-009 | DEP-TC-001-01、DEP-TC-002-01、DEP-TC-003-01、DEP-TC-005-01、DEP-TC-006-01、DEP-TC-007-01、DEP-TC-008-01、DEP-TC-009-01 |
| DEP-09 | DEP-UC-007、DEP-UC-009 | DEP-SC-007、DEP-SC-009 | DEP-TC-007-01、DEP-TC-009-01 |

设计规定独立的验收判据，实际测试执行结果只允许 PASS、FAIL、BLOCKED、NOT_RUN 或有证据的 NOT_APPLICABLE；禁止因缺少真实环境而以正常路径代替异常验收。
