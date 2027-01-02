<h1 class="title">Storage Service 软件设计</h1>

<p class="subtitle">20270102 · Storage Service 软件设计</p>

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
    - 1.1.1 UR-01 启动与场站建库
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 设备行与历史版本
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 可靠批写与恢复
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 历史查询和导出
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 UR-05 配置生效与备份恢复
      - 1.1.5.1 基本信息与触发方式
      - 1.1.5.2 业务流程
      - 1.1.5.3 业务规则
      - 1.1.5.4 关键约束
      - 1.1.5.5 可配置参数
      - 1.1.5.6 异常及处理
    - 1.1.6 UR-06 观测与容量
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
    - 2.2.1 STO-UC-01 初始化、Schema 和历史版本
    - 2.2.2 STO-UC-02 可靠批写和恢复
    - 2.2.3 STO-UC-03 历史查询、聚合、导出
    - 2.2.4 STO-UC-04 配置、观测、容量与备份
  - 2.3 关键业务交互
  - 2.4 用例覆盖检查
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
  - 3.2 领域数据模型
  - 3.3 状态机
  - 3.4 错误类设计
  - 3.5 组件协作
  - 3.6 存储边界
- 4. 进程视图
  - 4.1 模块生命周期状态机
  - 4.2 模块启动与关闭流程
    - 4.2.1 冷启动流程
    - 4.2.2 退出流程
  - 4.3 运行时执行单元与任务映射
  - 4.4 并发、同步与调度
  - 4.5 资源管理与故障恢复
  - 4.6 运行记录消费与验签
  - 4.7 冷启恢复与物理写入
  - 4.8 缓存撤销与停机
- 5. 开发视图
  - 5.1 工程目录结构
  - 5.2 分层职责及对应测试
  - 5.3 静态依赖方向与端口实现
  - 5.4 运行时组件与源码责任映射
- 6. 物理视图（部署视图）
  - 6.1 部署拓扑及网络依赖
  - 6.2 配置、资源和故障域
- 7. 对外接口与通信契约
  - 7.1 接口分类与责任
  - 7.2 专用接口契约
  - 7.3 公共接口实现和错误映射
  - 7.4 关键接口时序
  - 7.5 控制证据查询
  - 7.6 运行记录写入与查询
- 8. 专题技术设计
  - 8.1 数据库及版本化宽表
  - 8.2 Schema 生成与类型
  - 8.3 Quality 与 NULL
  - 8.4 写入与确认
  - 8.5 故障和覆盖顺序
  - 8.6 外部适配与集成契约
    - 8.6.1 Kafka 有序记录 消费与跨模块契约
    - 8.6.2 运行配置与热更新
  - 8.7 安全、可观测与运行管理
    - 8.7.1 指标与诊断
  - 8.8 运行状态与故障恢复
  - 8.9 分区写入与确认
  - 8.10 历史批次提交与写入调度
  - 8.11 消费轮次、物理页和位点
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01（STO-UC-01） 初始化、Schema 和历史版本
    - 10.2.2 TC-02（STO-UC-02） 可靠批写和恢复
    - 10.2.3 TC-03（STO-UC-03） 历史查询、聚合、导出
    - 10.2.4 TC-04（STO-UC-04） 配置、观测、容量与备份
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求
  - 10.6 宽表功能、TDengine 与容量测试细目
    - 10.6.1 功能、可靠性及配置
    - 10.6.2 TDengine 专项
    - 10.6.3 单实例容量
  - 10.7 分区核账与快照
  - 10.8 恢复核验

# 1. 软件需求

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

依据冻结分发定义解析有序数组和质量位图。保留物理结构校验、原键重放、冲突拒绝、影响行数核对及写入确认后提交位点。新旧格式在切换前排空或分区隔离。批量大小、等待与并发接受既有容量门槛验证。

控制归档保留每条已产生的反馈终态。无独立实测的状态记录使用文本值和空单位，查询应保留质量与原因，禁止作为数值量测参与评价。归档完整性按命令和阶段对账，独立确认率单列。

正常容量与分频容量分别测试。按分发冻结点集、设备及数据等级恢复列布局，子集不得按全表顺序解码或用零填补。历史归档必须保留原语义，缺失时拒绝回退。投递身份与数据身份分开核对。全频 30 台、每台 500 点、10 Hz、600 秒的原门槛保持不变。

## 1.1 原始需求

Storage 通过 Kafka 消费设备级记录，按历史配置与数据等级持久化 TDengine 宽表；不解码工业协议、不补值、不承担实时控制。当前业务配置由 Configuration 的 StorageRuntimeConfig 和全局 `config_hash` 唯一确定，历史物理 Schema 另行可靠归档。

<p class="table-caption">表 1-1 原始需求与验收追溯</p>

| UR | 请求方、触发与输入 | 业务输出与约束 | 验收 |
|---|---|---|---|
| UR-01 | 运维启动；可信 Site、Device、Service 闭包 | 授权场站数据库就绪，原生属性回读；不预建表 | F01,F18 |
| UR-02 | Sink Kafka 完整设备记录 | 精确配置、三级隔离、自动 Schema 与库表映射；同步值和质量无损 | F02–F11,F21 |
| UR-03 | Kafka 连续消费、重放及故障 | 有界异步缓冲、多表批写、连续 Offset；同键后到覆盖，不丢确认数据 | F12–F15,F20 |
| UR-04 | 查询/导出调用者；设备、等级、时间、测点 | 宽表分页、质量过滤、版本分组、流式导出 | F17 |
| UR-05 | 管理员备份/恢复、配置更新 | 受管元数据与数据一致，历史版本保留，目标/活动状态真实 | F16,F18,F19,F22 |
| UR-06 | 运维监测及负载验收 | 单实例 30 台设备、每台 500 点、10 Hz 目标；持续运行无数据缺口 | P1–P3,TD01–TD12 |

### 1.1.1 UR-01 启动与场站建库

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-2 UR-01 基本信息</p>

| 字段 | 内容 |
|---|---|
| 触发 | 运维启动 |
| 输入 | Service ID、授权 Farm、类型化 DTO 和数据库参数 |
| 输出与反馈 | 可用数据库与真实服务状态 |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["触发 UR-01"] --> B{"输入、授权及依赖合法?"}
 B -->|否| X["拒绝或阻断并保留异常证据"]
 B -->|是| C["校验授权 Farm 及库属性"]
 C --> D{"实际结果安全且可证明?"}
 D -->|是| E["输出真实结果并记录状态"]
 D -->|否或 UNKNOWN| X
```

<p class="figure-caption">图 1-1 UR-01 业务活动图</p>

#### 1.1.1.3 业务规则

<p class="table-caption">表 1-3 UR-01 业务规则</p>

| 规则 | 业务要求 |
|---|---|
| BR-01-01 | 按授权 Farm 创建 Database 并回读精度、WAL、KEEP；不预建物理表 |
| BR-01-02 | StorageRuntimeConfig 包含 service、farms[]、kafka、devices[] 与 `point_tables`[]，不设 `task_storage` |

#### 1.1.1.4 关键约束

场站授权、数据库原生属性、配置快照必须一致。

#### 1.1.1.5 可配置参数

ServiceRuntimeConfig.service/farms/kafka/service_parameters；不存在第二 YAML 配置权威。

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-4 UR-01 异常及处理</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 对应验收 |
|---|---|---|---|---|---|
| STO-UR01-E01 | 数据及依赖 | 数据库不可达或属性不匹配 | 不 READY，不创建未授权库 | 数据库可用且属性一致 | `STO-SC-001-E01` |
| STO-UR01-E02 | 可靠性及恢复 | 初始化中断 | 保留可验证的数据库状态 | 重新完整核验 | `STO-SC-001-E02` |

### 1.1.2 UR-02 设备行与历史版本

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-5 UR-02 基本信息</p>

| 字段 | 内容 |
|---|---|
| 触发 | Kafka 记录到达 |
| 输入 | 完整设备记录、历史 PointTable、数据等级与质量 |
| 输出与反馈 | 版本化设备宽表行/真实 Schema |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["触发 UR-02"] --> B{"输入、授权及依赖合法?"}
 B -->|否| X["拒绝或阻断并保留异常证据"]
 B -->|是| C["解析完整设备记录与历史闭包"]
 C --> D{"实际结果安全且可证明?"}
 D -->|是| E["输出真实结果并记录状态"]
 D -->|否或 UNKNOWN| X
```

<p class="figure-caption">图 1-2 UR-02 业务活动图</p>

#### 1.1.2.3 业务规则

<p class="table-caption">表 1-6 UR-02 业务规则</p>

| 规则 | 业务要求 |
|---|---|
| BR-02-01 | 按完整可信历史点表生成 Schema，三级独立存储 |
| BR-02-02 | 字段类型、列宽、质量/NULL 和微秒时间精确验证，不允许拆分同设备完整时间行 |

#### 1.1.2.4 关键约束

无历史闭包或行宽超限阻断，不丢完整记录。

#### 1.1.2.5 可配置参数

历史 PointTable、Schema 映射和来源记录；不存在第二 YAML 配置权威。

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-7 UR-02 异常及处理</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 对应验收 |
|---|---|---|---|---|---|
| STO-UR02-E01 | 数据及依赖 | 记录缺字段、点表无法匹配 | 拒绝整行入库，不能拆行或补值 | 修复来源与配置 | `STO-SC-002-E01` |
| STO-UR02-E02 | 可靠性及恢复 | 同设备版本更新并发 | 按版本创建新 subtable，保持旧历史 | 完整映射确认 | `STO-SC-002-E02` |

### 1.1.3 UR-03 可靠批写与恢复

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-8 UR-03 基本信息</p>

| 字段 | 内容 |
|---|---|
| 触发 | 批次/重平衡/故障 |
| 输入 | Kafka offset、writer 队列、原生 I/O 状态 |
| 输出与反馈 | 连续安全 Offset 与阻断原因 |

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["触发 UR-03"] --> B{"输入、授权及依赖合法?"}
 B -->|否| X["拒绝或阻断并保留异常证据"]
 B -->|是| C["有界缓冲并写入 STMT2"]
 C --> D{"实际结果安全且可证明?"}
 D -->|是| E["输出真实结果并记录状态"]
 D -->|否或 UNKNOWN| X
```

<p class="figure-caption">图 1-3 UR-03 业务活动图</p>

#### 1.1.3.3 业务规则

<p class="table-caption">表 1-9 UR-03 业务规则</p>

| 规则 | 业务要求 |
|---|---|
| BR-03-01 | STMT2 批写按行/字节/最老等待任一先到触发 |
| BR-03-02 | Kafka 连续 Offset 只对已确认为持久成功的记录提交；UNKNOWN 不解除 Owner 隔离 |

#### 1.1.3.4 关键约束

原生 I/O 未终结不能提交 Kafka Offset 或旧 Owner 资源。

#### 1.1.3.5 可配置参数

正式 batch/buffer/writer 参数与 TDengine WAL；不存在第二 YAML 配置权威。

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-10 UR-03 异常及处理</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 对应验收 |
|---|---|---|---|---|---|
| STO-UR03-E01 | 数据及依赖 | TDengine 批写失败或 ACK 未确认 | 不推进 Kafka 连续 Offset | 数据库恢复并重试 | `STO-SC-003-E01` |
| STO-UR03-E02 | 可靠性及恢复 | 底层写入结果 UNKNOWN | 不得解除冲突保护或推断执行未发生 | 取得可信终结证据 | `STO-SC-003-E02` |

### 1.1.4 UR-04 历史查询和导出

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-11 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| 触发 | 授权 gRPC 查询 |
| 输入 | StorageFilter、聚合、导出请求和权限 |
| 输出与反馈 | 分页/类型化聚合/任务真实结果 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["触发 UR-04"] --> B{"输入、授权及依赖合法?"}
 B -->|否| X["拒绝或阻断并保留异常证据"]
 B -->|是| C["解析历史 Schema 并查询/导出"]
 C --> D{"实际结果安全且可证明?"}
 D -->|是| E["输出真实结果并记录状态"]
 D -->|否或 UNKNOWN| X
```

<p class="figure-caption">图 1-4 UR-04 业务活动图</p>

#### 1.1.4.3 业务规则

<p class="table-caption">表 1-12 UR-04 业务规则</p>

| 规则 | 业务要求 |
|---|---|
| BR-04-01 | 按历史 Scheme/列元数据分页、聚合、导出 |
| BR-04-02 | COUNT/MIN/MAX/AVG 遵守 dtype、质量/NULL 与 64 位精度 |

#### 1.1.4.4 关键约束

查询/任务有界，缺失/未知不补零或伪造成功。

#### 1.1.4.5 可配置参数

请求 Filter、分页、窗口与任务预算；不存在第二 YAML 配置权威。

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-13 UR-04 异常及处理</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 对应验收 |
|---|---|---|---|---|---|
| STO-UR04-E01 | 数据及依赖 | 查询条件越界、无权或版本不匹配 | 拒绝有问题的查询，不返回虚假聚合 | 合法授权与请求 | `STO-SC-004-E01` |
| STO-UR04-E02 | 可靠性及恢复 | 导出中断或结果不完整 | 标记失败，禁止伪造完成工件 | 重新可校验导出 | `STO-SC-004-E02` |

### 1.1.5 UR-05 配置生效与备份恢复

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-14 UR-05 基本信息</p>

| 字段 | 内容 |
|---|---|
| 触发 | CLI 显式 Reload 或备份 |
| 输入 | 全局 `config_hash`、StorageRuntimeConfig、历史归档 |
| 输出与反馈 | 活动 DTO/Hash 或真实失败/备份工件 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["触发 UR-05"] --> B{"输入、授权及依赖合法?"}
 B -->|否| X["拒绝或阻断并保留异常证据"]
 B -->|是| C["校验完整 DTO 与全部资源"]
 C --> D{"实际结果安全且可证明?"}
 D -->|是| E["输出真实结果并记录状态"]
 D -->|否或 UNKNOWN| X
```

<p class="figure-caption">图 1-5 UR-05 业务活动图</p>

#### 1.1.5.3 业务规则

<p class="table-caption">表 1-15 UR-05 业务规则</p>

| 规则 | 业务要求 |
|---|---|
| BR-05-01 | Configuration 的 Common Reload 只管理自身 Bootstrap；Storage 显式 Reload 读取全局 Hash |
| BR-05-02 | 安全应用全部新资源后整体提交 DTO/Hash；失败保持旧活动快照，旧数据归档独立于 Hash |

#### 1.1.5.4 关键约束

不自动删历史、降低 WAL/KEEP；原子 Reload 不部分应用。

#### 1.1.5.5 可配置参数

Configuration 全局 Hash 与受控备份参数；不存在第二 YAML 配置权威。

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-16 UR-05 异常及处理</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 对应验收 |
|---|---|---|---|---|---|
| STO-UR05-E01 | 数据及依赖 | 候选配置或备份非法 | 保留旧生效配置与历史解释能力 | 完整配置/备份验证 | `STO-SC-009-E01` |
| STO-UR05-E02 | 可靠性及恢复 | 恢复时数据或元数据不一致 | 隔离恢复，禁止半套历史可见 | 完成数据库与闭包联合核验 | `STO-SC-009-E02` |

### 1.1.6 UR-06 观测与容量

#### 1.1.6.1 基本信息与触发方式

<p class="table-caption">表 1-17 UR-06 基本信息</p>

| 字段 | 内容 |
|---|---|
| 触发 | Common 查询、诊断和容量试验 |
| 输入 | 实际消费/持久化、依赖和资源计数 |
| 输出与反馈 | 健康、指标、诊断及容量证据 |

#### 1.1.6.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["触发 UR-06"] --> B{"输入、授权及依赖合法?"}
 B -->|否| X["拒绝或阻断并保留异常证据"]
 B -->|是| C["采集真实状态/资源与负载"]
 C --> D{"实际结果安全且可证明?"}
 D -->|是| E["输出真实结果并记录状态"]
 D -->|否或 UNKNOWN| X
```

<p class="figure-caption">图 1-6 UR-06 业务活动图</p>

#### 1.1.6.3 业务规则

<p class="table-caption">表 1-18 UR-06 业务规则</p>

| 规则 | 业务要求 |
|---|---|
| BR-06-01 | Common 九项接口报告真实健康、事件、Metrics、Diagnose、Watch 和 Hash |
| BR-06-02 | 单实例 30 $\times$ 500 $\times$ 10Hz 目标为单等级 300 行/s，100/300 台仅容量探索 |

#### 1.1.6.4 关键约束

稳态、lag 斜率与最终完整读回同时验收。

#### 1.1.6.5 可配置参数

公共窗口与性能工况；不存在第二 YAML 配置权威。

#### 1.1.6.6 异常及处理

<p class="table-caption">表 1-19 UR-06 异常及处理</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 对应验收 |
|---|---|---|---|---|---|
| STO-UR06-E01 | 数据及依赖 | 吞吐不足、持续积压或错误率超出正式要求 | 报告 `TARGET_FAIL` 或相应失败原因 | 调整瓶颈后复测 | `STO-SC-007-E01` |
| STO-UR06-E02 | 可靠性及恢复 | 未探测到容量上限 | 报告最高已验证负载，不能称物理上限 | 完成合理试验窗口 | `STO-SC-007-E02` |

## 1.2 功能需求

按需建库建表、质量/历史版本、完整宽表写入、查询/导出、备份和九项 Common/十三项专用服务。

## 1.3 性能需求

单实例 30 $\times$ 500 $\times$ 10Hz 单等级 300 行/s；缓冲行/字节有界、可靠确认。

## 1.4 可靠性需求

未知原生 I/O 不放行、Kafka 连续前缀确认、重放旧身份与 Fencing。

## 1.5 安全需求

Farm/对象授权、Bearer、SQL 标识符白名单、秘密不回显。

## 1.6 横切能力需求

服务状态、指标、诊断、全局 Hash、Common Watch 和显式 Reload。

## 1.7 总—分一致性检查

六项 UR 与第2章四项 UC、11 个细化 SC、第10章原 TC 及异常分支双向追溯。

**控制执行与验证边界。** Commander 时标经 JetStream、Sink 和 Kafka 到达存储端，不开放 Commander 直写身份。业务操作证据由业务模块持有。保留历史数据和原始采样，归档不可凭指令值生成测量值。

# 2. 用例视图

**实时供数与验收边界（20270102）。** 按原窗口核对设备和采样 UTC 微秒。先确认 Collector 窗内发布、JetStream 各主题与可靠消费者确认，再冻结 Kafka 各分区末端偏移并核对 Storage 提交、排空与 TDengine 独立回读。相邻累计快照仅在同代且单调时钟推进、计数不回退时计算速率。首查缺尾允许排空后复查，不得改变原分母。

**总体设计落实。** §3.1、§4、§8.7。按 Kafka 冻结分发标识和设备索引预装当前及退役路由。点表和分区切换前排空旧责任，拒绝身份冲突。以重复、乱序、追赶、查询共载和重启后 SQL 回读核验，禁止将 Kafka 确认记作落库。

**历史时标。** 按实际采集时间的 UTC 微秒值建立行键，保留同一计划周期内不同时刻的记录。不得按计划时隙取整、补行或用写入时间替换采集时间。

**交付核对。** 对同一冻结源集合分别检查 Kafka 分区位点、元数据与 TDengine 行键及代表值。最后截面不同步时保留未决，不能将行数相同作为逐键一致的证明。诊断时序可关闭，不能替代控制审计或历史数据，也不要求模拟服务凭据。

**验收约定**

独立 Kafka 输入基准与三出口同窗基准分别独占运行。三十设备、每台五百点、十赫兹运行六百秒，核对十八万行、九千万点、质量、时间和提交位点。稳态至少每秒二百八十五行，沿用排空时限。恢复专项使用真实独立文件系统和可验证挂载，宽表探针使用专用实例。资源不足不得以同卷或跳过替代。

## 2.1 系统上下文图

**控制与恢复约束。** 聚合与独立查询共用固定 UTC 半开窗口，按实际物理身份、质量和原始时标核实。30 台三出口与单一存储容量分开裁决。

STMT2 句柄仅对当前会话有效。绑定失败与执行结果未知分开处置，未结算写入须先对账，禁止越过未确认前缀。控制分页按身份、范围、归档水位和稳定排序键续取。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    EM["EM 与 Commander"] <-->|"控制记录与逐项回执"| S
    K["Kafka"] -->|"设备记录、分区及 Offset"| S["0 Storage Service"]
    CFG["Configuration Service"] -->|"类型化运行配置和全局 Hash"| S
    U["查询及运维客户端"] -->|"查询、聚合、导出和诊断请求"| S
    S -->|"结果、状态与错误"| U
    S -->|"批量设备宽表数据及 DDL"| T["TDengine"]
    T -->|"持久化结果与历史数据"| S
    S -->|"连续安全 Offset 确认/分区暂停"| K
```

<p class="figure-caption">图 2-1 Storage Level 0 系统上下文与跨边界数据</p>

## 2.2 业务场景与完整用例

### 2.2.1 STO-UC-01 初始化、Schema 和历史版本

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["Storage 启动，授权多个 Farm"] --> B{"数据库参数与历史闭包合法?"}
 B -->|否| X["拒绝 READY、保留数据责任"]
 B -->|是| C["回读或创建 Database"]
 C --> D["首次设备/新 PointTable 完整记录"]
 D --> E{"原历史配置与 Schema 合法?"}
 E -->|否| X
 E -->|是| F["复用或创建对应 SuperTable/SubTable"]
 F --> G["固定身份归档与历史读回"]
```

<p class="figure-caption">图 2-2 STO-UC-01 活动图</p>

<p class="table-caption">表 2-1 STO-UC-01 原始场景、异常与后置结果</p>

| SC | 场景触发及输入 | 可观察结果及拒绝 | 关联需求与 TC |
|---|---|---|---|
| STO-SC-002：宽表 Schema 创建和演进 | 新增设备、点表变化 | supertable/subtable、`device_config_id` 和历史读回精确对应；异常：不能把旧版本重解释成新 schema 或丢失历史 pin | UR-01、UR-02、UR-05；STO-TC-002-01 |
| STO-SC-008：单实例多 Farm | 同实例多个已启用场站、交叉身份 | 分区/表/读回 `farm_id` 精确隔离；用独立观测校验业务终局；异常：不得跨场站绑定数据或错误复用表 | UR-01、UR-02、UR-05；STO-TC-008-01 |
| STO-SC-009：Reload 与重启要求 | 在线可改/结构不可热改配置 | 已生效全局 `config_hash` 与实际运行资源一致；用独立观测校验业务终局；异常：不可热改配置明确 `RESTART_REQUIRED` | UR-01、UR-02、UR-05；STO-TC-009-01 |

### 2.2.2 STO-UC-02 可靠批写和恢复

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["Kafka Record/Partition/Offset/Epoch"] --> B{"历史配置及缓冲预算有效?"}
 B -->|否| X["暂停分区、保留 Offset"]
 B -->|是| C["同设备严格有序 STMT2 批写"]
 C --> D{"原生持久结果明确成功?"}
 D -->|是| E["提交连续 Offset 前缀"]
 D -->|失败/UNKNOWN| F["保留 I/O 所有权及分区阻断"]
 F --> G{"旧 I/O 已终结且 Epoch 合法?"}
 G -->|否| F
 G -->|是| H["受控重放、核对最终物理行"]
```

<p class="figure-caption">图 2-3 STO-UC-02 活动图</p>

<p class="table-caption">表 2-2 STO-UC-02 原始场景、异常与后置结果</p>

| SC | 场景触发及输入 | 可观察结果及拒绝 | 关联需求与 TC |
|---|---|---|---|
| STO-SC-001：Kafka 消费及验证 | 有效/无效批次与设备映射 | 非法数据拒绝原因、offset 与库中物理行一致；异常：无注册 pin、坏 dtype/point_id 时不得写入或错误 ACK | UR-02、UR-03；STO-TC-001-01 |
| STO-SC-003：TDengine 混合批写 | 多设备批次及故障 | 物理写入行/点数、Kafka offset 与重放边界一致；异常：未持久成功的批次不得 Kafka ACK，失败恢复无坏重复 | UR-02、UR-03；STO-TC-003-01 |
| STO-SC-006：重放与读取可见性 | 乱序、重复、快照重建；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 任一记录在同 device/config/time 维度结果稳定；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线；异常：不能读取过时 snapshot 或重复覆盖另一配置版本历史 | UR-02、UR-03；STO-TC-006-01 |
| STO-SC-010：分区撤销与 Fencing | 再平衡、旧 owner ACK 和重放；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | offset 与物理行数据连续且无错误重复；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线；异常：旧 owner 禁止继续确认或写入 | UR-02、UR-03；STO-TC-010-01 |

### 2.2.3 STO-UC-03 历史查询、聚合、导出

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["授权 QuerySamples/Aggregates/Export"] --> B{"Farm、历史版本、时间、质量/分页有效?"}
 B -->|否| X["拒绝并返回明确错误"]
 B -->|是| C["定位历史列和质量位图"]
 C --> D{"查询方式"}
 D -->|Samples| E["按版本返回宽表行和分页"]
 D -->|Aggregates| F["dtype/NULL/质量合法的聚合"]
 D -->|Export| G["创建幂等导出任务"]
 G --> H["验证文件和任务真实终态"]
 E --> I["返回可核对的结果"]
 F --> I
 H --> I
```

<p class="figure-caption">图 2-4 STO-UC-03 活动图</p>

<p class="table-caption">表 2-3 STO-UC-03 原始场景、异常与后置结果</p>

| SC | 场景触发及输入 | 可观察结果及拒绝 | 关联需求与 TC |
|---|---|---|---|
| STO-SC-004：历史查询、分页和导出 | 时间/设备/质量过滤 | 独立 SQL 与 gRPC 全部分页/导出结果一一对应；异常：非法页 token、超大窗口、坏质量过滤必须拒绝 | UR-02、UR-04；STO-TC-004-01 |
| STO-SC-005：聚合与质量 | 四质量状态、NULL、64 位边界 | COUNT/MIN/MAX/AVG 与独立高精度参考一致；异常：非法 AVG 精度、非数值聚合不能默默截断 | UR-02、UR-04；STO-TC-005-01 |
| STO-SC-011：历史查询性能测量 | 多个 Farm 与大查询窗口；记录总测量时间、稳态采样窗口和并发数 | 记录响应分布、资源和结果完整性；用独立观测校验业务终局；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决；异常：超时与取消不得无限占用连接 | UR-02、UR-04；STO-TC-011-01 |

### 2.2.4 STO-UC-04 配置、观测、容量与备份

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["Reload、备份或容量验收"] --> B{"请求类型"}
 B -->|Reload| C["Configuration 完整 DTO/Hash 及旧 I/O 收敛"]
 C --> D{"所有受影响资源可整体切换?"}
 D -->|否| X["FAILED/RESTART_REQUIRED；旧 Hash 不变"]
 D -->|是| E["APPLIED/UNCHANGED，原子生效"]
 B -->|备份| F["授权数据及历史解释闭包"]
 F --> G["受管工件/恢复校验"]
 B -->|容量| H["Kafka→TDengine 稳态和独立回读"]
 H --> I["报告吞吐、Lag、内存和终态"]
```

<p class="figure-caption">图 2-5 STO-UC-04 活动图</p>

<p class="table-caption">表 2-4 STO-UC-04 原始场景、异常与后置结果</p>

| SC | 场景触发及输入 | 可观察结果及拒绝 | 关联需求与 TC |
|---|---|---|---|
| STO-SC-007：容量与恢复 | 30 台 $\times$ 500 点 $\times$ 10Hz，断链/重启；记录总测量时间、稳态采样窗口和并发数 | 测得吞吐、时延、资源、积压曲线且无可靠消息完整性违例；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决；异常：不能提前 ACK、丢已接受消息或让 backlog 无限无告警增长 | UR-03、UR-05、UR-06；STO-TC-007-01 |
| STO-SC-008：单实例多 Farm | 同实例多个已启用场站、交叉身份 | 分区/表/读回 `farm_id` 精确隔离；用独立观测校验业务终局；异常：不得跨场站绑定数据或错误复用表 | UR-03、UR-05、UR-06；STO-TC-008-01 |
| STO-SC-009：Reload 与重启要求 | 在线可改/结构不可热改配置 | 已生效全局 `config_hash` 与实际运行资源一致；用独立观测校验业务终局；异常：不可热改配置明确 `RESTART_REQUIRED` | UR-03、UR-05、UR-06；STO-TC-009-01 |
| STO-SC-010：分区撤销与 Fencing | 再平衡、旧 owner ACK 和重放；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | offset 与物理行数据连续且无错误重复；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线；异常：旧 owner 禁止继续确认或写入 | UR-03、UR-05、UR-06；STO-TC-010-01 |

## 2.3 关键业务交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
  participant K as Kafka
  participant S as Storage
  participant T as TDengine
  K->>S: Record(device, schema, ts, offset)
  S->>T: STMT2 按 Schema 完整宽表行
  alt 原生持久化明确成功
    T-->>S: Confirmed
    S-->>K: Commit 连续 offset 前缀
  else 失败或 UNKNOWN
    T-->>S: Failure/Unknown
    S-->>K: 不提交 Offset、阻断旧 owner
  end
```

<p class="figure-caption">图 2-6 Storage 写入安全确认顺序</p>

## 2.4 用例覆盖检查

<p class="table-caption">表 2-5 原始需求、四 UC 与 11 项 SC/TC 双向追溯</p>

| UC | UR | SC | TC |
|---|---|---|---|
| STO-UC-01 | UR-01、UR-02、UR-05 | STO-SC-002、STO-SC-008、STO-SC-009 | STO-TC-002-01、STO-TC-008-01、STO-TC-009-01 |
| STO-UC-02 | UR-02、UR-03 | STO-SC-001、STO-SC-003、STO-SC-006、STO-SC-010 | STO-TC-001-01、STO-TC-003-01、STO-TC-006-01、STO-TC-010-01 |
| STO-UC-03 | UR-02、UR-04 | STO-SC-004、STO-SC-005、STO-SC-011 | STO-TC-004-01、STO-TC-005-01、STO-TC-011-01 |
| STO-UC-04 | UR-03、UR-05、UR-06 | STO-SC-007、STO-SC-008、STO-SC-009、STO-SC-010 | STO-TC-007-01、STO-TC-008-01、STO-TC-009-01、STO-TC-010-01 |

所有 STO-SC-001～STO-SC-011 在至少一个完整 UC 中覆盖，每个 TC 的输入、错误、拒绝和真实物理结果以 §10.3 细化验收表为准；多对多映射不改变原 SC/TC 身份。

# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    IN["Kafka 设备记录/Offset"] --> P1["P1 RecordDecoder"]
    P1 -->|"已校验记录"| P2["P2 SchemaResolver"]
    CF["配置 DTO 与 Hash"] --> P2
    P2 -->|"固定 Schema 身份"| P3["P3 SchemaProvisioner"]
    P2 -->|"可归档记录"| P4["P4 BatchWriter"]
    P3 -->|"合法表结构"| P4
    P4 -->|"批写与 DDL 结果"| TD["TDengine 边界"]
    TD -->|"结果或 UNKNOWN"| P4
    CTRL["控制归档边界"] <-->|"独立证据批次与回执"| P4
    P4 -->|"Kafka 持久化确认证据"| P5["P5 OffsetTracker"]
    P5 -->|"连续确认或暂停"| ACK["Kafka 确认边界"]
    Q["查询及运维请求"] --> P6["P6 QueryService"]
    P6 <-->|"历史数据"| TD
    P6 -->|"业务结果或拒绝"| OUT["客户端响应边界"]
```

<p class="figure-caption">图 3-1 Storage Level 1 逻辑组件与数据流</p>

<p class="table-caption">表 3-1 Level 1 组件与跨边界职责</p>

| 过程 | 输入 | 输出 | 持有状态与责任 | 禁止行为 |
|---|---|---|---|---|
| P1 RecordDecoder | Kafka 记录及 Offset | 校验结果 | 解析正式 Record 并验证身份、类型及质量 | 提前确认记录 |
| P2 SchemaResolver | 记录、配置 DTO/Hash | 固定历史映射身份 | 设备、点表及 Schema 闭包缓存 | 以最新配置重解释历史 |
| P3 SchemaProvisioner | Schema 身份 | 已核验物理表 | 建表/DDL 互斥及映射验证 | 热路径逐点建表 |
| P4 BatchWriter | 批次、Schema | 真实写入结果或 UNKNOWN | 有界缓冲、代际绑定、批写 | 将超时直接作为失败重试 |
| P5 OffsetTracker | 已证明写入结果、消费代际 | 连续 Offset 确认或暂停 | 分区连续确认前缀 | 越过 UNKNOWN 提交 |
| P6 QueryService | 授权查询/聚合/导出 | 历史结果、状态或拒绝 | 只读历史查询、分页和导出 | 越权读取或修改历史语义 |

Level 0 的 Kafka、Configuration、TDengine、业务客户端数据流分别由 P1/P5、P2、P3/P4/P6、P6 承接。Level 1 边界端点仅保留父图的进出数据，不新增业务直连通道。

## 3.2 领域数据模型

<p class="table-caption">表 3-2 Storage 关键领域对象</p>

| 对象 | 身份 | 约束 |
|---|---|---|
| DeviceRecord | Farm/Device/Point、时间、记录等级 | 测量值、NULL、Quality 及源时标保真 |
| SchemaIdentity | 设备类型、协议版本、配置时映射身份 | 历史宽表语义不可被当前 View 覆盖 |
| WideRow | 设备、Subtable、时间与记录字段 | 版本变化建立新 Subtable；写入含质量语义 |
| PartitionCursor | Topic/Partition/代际及 Offset | 仅连续安全持久化前缀可确认 |
| WriteBatch | Record 集合、Schema 身份、写入代际 | UNKNOWN 的旧 I/O 未收敛不得竞争重写 |

字段及接口见第 7 章，宽表与质量的物理规则见第 8 章，配置见第 9 章。

## 3.3 状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> WaitingConfig
    WaitingConfig --> Ready: 类型化配置校验成功
    Ready --> Consuming: 消费依赖已就绪
    Consuming --> Paused: 背压或可恢复断链
    Paused --> Consuming: 安全恢复
    Consuming --> Blocked: Schema 冲突或 UNKNOWN
    Paused --> Blocked: 在途 I-O 未收敛
    Blocked --> Consuming: 权威核验及代际安全确认
    Ready --> Stopping: 停止
    Consuming --> Stopping: 停止
    Paused --> Stopping: 停止
    Blocked --> Stopping: 停止
    Stopping --> Closed: 资源确已收敛
```

<p class="figure-caption">图 3-2 Storage 消费业务状态与恢复边界</p>

Blocked 不意味着丢弃未确认记录，Closing/Closed 不能掩盖未终结 I/O。

## 3.4 错误类设计

<p class="table-caption">表 3-3 Storage 错误分类、处理与证据</p>

| 类别 | 判定 | 禁止行为 | 恢复及可观察证据 |
|---|---|---|---|
| 输入/映射 | Record、配置或 Schema 身份不合法 | 伪造有效质量、错误建表 | 原始数据及映射核对 |
| 写入 UNKNOWN | 超时、结果丢失、未完成 I/O | 先确认 Kafka、并发重写 | SQL/查询核验、旧写入收敛 |
| 消费代际 | Rebalance 或旧 Fencing | 旧代际提交 Offset | 新代际合法且连续确认 |
| 背压/资源 | 缓冲高水位、分区受限 | 无界排队、丢可靠数据 | 低水位恢复与负载轨迹 |
| 查询/导出 | 无权限、非法范围或失败 | 报告虚假的完整结果 | 明确状态、独立文件及 SQL 读回 |

## 3.5 组件协作

P1→P2→P3/P4→P5 构成可靠持久化与确认链；P6 提供独立历史读取，不可以查询成功替代本批 Offset 确认。并发、取消和故障收敛见 §4.4～4.5。

## 3.6 存储边界

控制通路的角色边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 3 章。

# 4. 进程视图

**历史完整性。** 启动时校验风场与实际设备型号对应的周期，失败或取消须释放消费者和后端资源。固定查询区间，异步落库允许首查缺尾，排空后按设备、采集时标与周期逐槽对账。跨层投影保留源身份，空值、质量异常与永久缺槽分别报告。

## 4.1 模块生命周期状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Starting
    Starting --> WaitingConfig: 配置不可用
    WaitingConfig --> Starting: 配置可重试
    Starting --> Running: 配置/依赖/任务就绪
    Running --> Stopping: 停止或重启
    Stopping --> Closed: Kafka 和数据库 I-O 安全结束
    Stopping --> Pending: 未确认旧 I-O 或代际
    Pending --> Stopping: 可信收敛证据
    Closed --> [*]
```

<p class="figure-caption">图 4-1 Storage 生命周期状态机</p>

Pending 表示旧原生 I/O 尚未可信终结，不能报告 CLOSED；与 §3.3 的分区 Blocked 状态分开。

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["读取 Service ID，获取 StorageRuntimeConfig/Hash"] --> B{"授权 Farm、TDengine、Kafka 和 Schema 元数据可验证?"}
 B -->|否| X["等待配置或报告 FAILED，禁止 READY"]
 B -->|是| C["回读数据库属性、历史表映射及 Offset 代际"]
 C --> D{"全部必要依赖及原生状态安全?"}
 D -->|否| X
 D -->|是| E["启动受控 Kafka 消费/Writer 与 gRPC"]
 E --> F["报告实际就绪状态"]
```

<p class="figure-caption">图 4-2 Storage 冷启动流程</p>

### 4.2.2 退出流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["收到 SIGTERM/受控停止"] --> B["禁止新消费并暂停分区"]
 B --> C["冲刷可安全完成批次、提交连续前缀"]
 C --> D{"原生 I/O 与旧 Epoch 已可靠结束或隔离?"}
 D -->|否| X["保留未结责任、不得报告正常 CLOSED"]
 D -->|是| E["释放 Writer/Consumer/Query 资源"]
 E --> F["报告实际退出状态"]
```

<p class="figure-caption">图 4-3 Storage 安全退出流程</p>

未确认记录保留在 Kafka；对 UNKNOWN 原生 I/O 必须维持隔离和可恢复证据。

启动期间取消时，先收回连接启动与停止监听任务。gRPC 服务创建后即纳入清理，绑定失败和启动取消均须显式停止。已提交的 gRPC 启动操作先完成或返回异常，再停止服务。重复取消不得中断清理。任一清理步骤失败仍须执行后续释放并报告异常。

## 4.3 运行时执行单元与任务映射

<p class="table-caption">表 4-1 Storage 任务、组件及资源归属</p>

| 进程 | 任务/执行单元 | 逻辑组件 | 责任与资源 |
|---|---|---|---|
| Storage Service | KafkaPoll/Heartbeat | P1、P5 | 消费、分区代际、心跳，与阻塞数据库 I/O 隔离 |
| Storage Service | DecodeResolve | P1、P2、P3 | 解析、Schema 固定及必要的 DDL |
| Storage Service | BatchWrite/WriterPool | P4、P5 | 批写、背压、在途写入、连续 Offset |
| Storage Service | QueryRpc | P6 | 独立授权查询、聚合及导出 |
| Storage Service | Lifecycle | 宿主运行服务 | Config/状态/停止/恢复 |

任务名称代表执行职责，不强行指定 OS 线程数；同设备不可配置竞争性的 Writer。

## 4.4 并发、同步与调度

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant K as KafkaPoll
    participant W as BatchWrite
    participant TD as TDengine
    participant O as OffsetTracker
    K->>W: 校验和固定映射后的批次/代际
    W->>TD: 同设备有序写入
    alt 持久化可确证
      TD-->>W: 成功及持久化证据
      W->>O: 允许连续前缀推进
      O-->>K: 安全 Offset 提交
    else 超时或 UNKNOWN
      TD--xW: 结果不确定
      W->>O: 阻断确认并保留在途责任
      O-->>K: 暂停受影响分区
      Note over W,TD: 旧写入收敛且独立读回后才允许恢复
    end
```

<p class="figure-caption">图 4-4 Storage 写入与 Kafka 确认竞争时序</p>

## 4.5 资源管理与故障恢复

**写入期限与结算。** 进入执行后的驱动异常按实际写入阶段分类，不得因异常类型落在驱动私有层而漏记未知分区。 工作线程进入 STMT2 execute 与撤销租约必须互斥。

只在所有分片均未进入执行且已阻止旧线程执行时，才允许按原连续前缀重试。超时连接和缓存语句一并销毁。已进入执行的线程在独立结算期内只等待原结果，期限为单次写入超时与一秒中的较小者。

明确成功才能计入完成，失败、取消或到期仍未知时保留原始分区、位点、摘要及表围栏。未查到记录或重新启动均不能作为旧操作失败的证明。

原生线程已返回但执行回执丢失时，可在写入之外仅以独立只读查询核对原分片。按库、子表、原微秒时标逐行比较所有物理列、质量位图、设备和点表身份、数据等级及模式指纹。

查询异常最多四次尝试，总预算 8 秒。缺行、重复、冲突、超期和线程仍在执行均不得据此释放位点。完整匹配只证明该分片数据存在，其他分片及物理组仍需各自成功，方可提交连续前缀。

一个 Storage 服务进程；Kafka poll/heartbeat 与数据库阻塞 I/O 解耦。每分区一个有序待处理序列，允许不同设备/分区并行，禁止同一设备有相互竞争的未终结写入。

同一分区同一行按 offset 升序执行，不同分区不定义全局 offset 顺序。显式指定分区，消息不带设备键。以分发身份和零基设备索引查找冻结配置，复核按风场与设备计算的分区。

同 Topic 运行期不改变分区算法或分区数；必要迁移须停写、排空和确认旧流后切换，不允许新旧流竞争。

缓冲包含拉取未解码、解码、已调度、在途及 UNKNOWN 记录和绑定副本；以实际字节估算/测量控制总预算，保留单次 fetch 及驱动复制余量。

达到高水位暂停对应分区，低于低水位恢复，心跳和控制 RPC 继续。单条超限确定性阻断，不无界等待或丢弃。停止时停止接收、限时冲刷、确认连续前缀，未确认保留 Kafka；

撤销代际先停止调度、等待底层 I/O 安全结束或可信隔离，才允许新代际处理同一设备。无法证明安全结束时阻断而非宣称恢复。

## 4.6 运行记录消费与验签

运行记录消费组按角色验签并检查风场、布局和任务。启用存储时，以复合主键写入任务表，数据库确认后才能提交位点。禁止将运行记录写入控制业务证据表。

## 4.7 冷启恢复与物理写入

Kafka 连通性故障和超时允许按配置封顶退避，失败客户端必须关闭，撤销旧分区所有权，再以原组和原主题接续。恢复期间限制查询并允许停机。鉴权、偏移断层及配置错误不得以重置位点修复。三等级逐一从冻结点表与等级计算物理表、列、单位和质量位置，原始值保留协议字节。缺测不得填零或沿用旧数值。

## 4.8 缓存撤销与停机

停止接收新批次，等待原生写入和查询释放连接。未确认的写入不得提交。重启按完整批次重放，逐成员登记身份冲突。相同成员重新组合批次不改变身份或内容。

# 5. 开发视图

## 5.1 工程目录结构

Kafka 恢复按分区维护连续已持久化前缀，提交下一消费位置。遇缺口、失败、未知或失去分区时不得越过未确认项。历史查询限定风场、点位、时间区间及分页。独立发布器、生产 Sink 和持久化容量分别取证，逐行对账。发布器入队等待计入延迟，只有 Broker 确认才计入吞吐。

配置适配器解码运行消息，交由应用层校验本地绑定和运行限制。数据库写入、提交位置和重启恢复分别核对，禁止用入队代替确认。

```text
src/storage_service/
├── domain/                   # wide_record、wide_schema、quality_bitmap 等
├── application/              # wide_ingestion、wide_query、offsets、config
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/          # config_adapter.py 将配置投影为本地输入
│   │   └── outbound/
│   ├── schema_resolver.py
│   └── service.py
├── main.py
└── __init__.py
tests/storage_service/             # 已有模块测试目录
```

质量位图的对外读取使用 `storage_service.PointQuality` 和 `storage_service.unpack_quality_bitmap`。领域、应用、基础设施与接口职责由 §5.2 约束；不为形式要求创建空兼容层或第二套业务实现。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 Storage 分层职责</p>

| 层/组件 | 职责与禁止边界 | 验证 |
|---|---|---|
| Domain | 完整设备行、质量/NULL、历史 Schema、类型，不依赖外部 I/O | STO-TC-001/002/005 |
| Application/Ingestion | 解析、背压、批写、连续 Offset 前缀，不直接拼 SQL | STO-TC-003/006/010 |
| Application/Query/Task | 查询、聚合、导出、备份任务，状态必须真实 | STO-TC-004/005/011 |
| Kafka Adapter | 分区、Lease/Assignment Epoch、Offset、pause/resume | STO-TC-006/010 |
| TDengine Adapter | DDL、STMT2、查询与真实原生 I/O 终态 | STO-TC-002/003 |
| Configuration Adapter | StorageRuntimeConfig、全局 Hash 和可信历史闭包 | STO-TC-008/009 |
| gRPC Interface | Common/StorageService、鉴权与 Wire 转换 | STO-TC-004/009 |

## 5.3 静态依赖方向与端口实现

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    I["Interfaces"] --> A["Application"]
    A --> D["Domain"]
    A --> P["Application Ports"]
    F["Infrastructure Adapters"] -.->|implements| P
```

<p class="figure-caption">图 5-1 Storage 分层依赖</p>

Domain 不依赖 Kafka、TDengine 或 gRPC；Application 通过 Ports 使用外部资源；质量编码、Schema 命名和历史解释必须只有一套生产实现。

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-2 运行资源与安全所有权</p>

| 执行单元 | 责任 | 安全释放条件 |
|---|---|---|
| Kafka Consumer | 完整记录接收、分区背压与 Epoch | 停止新调度，保留未确认 Offset |
| Schema Coordinator | 按需建表、历史身份与元数据核对 | DDL 后回读 Schema 归属 |
| TDengine Writer | 有界 STMT2、多表批写 | 原生 I/O 明确终结或可信隔离 |
| Query/Task Worker | 有界查询、导出、备份 | 工件/查询真实终态与取消 |
| Common/Config | 状态、诊断、Watch、原子 Reload | 全部受影响资源安全切换 |

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    K["Kafka：Sink 历史设备记录"] --> S["Storage 单实例"]
    C["Configuration Service"] -->|StorageRuntimeConfig + Hash| S
    S -->|DDL、STMT2、SQL| T["TDengine"]
    U["授权查询/运维客户端"] <-->|Common/StorageService gRPC| S
```

<p class="figure-caption">图 6-1 Storage 单实例部署拓扑</p>

TDengine 进程、数据目录、WAL、磁盘及副本由部署管理。单节点单副本仅属于测试基线；Storage 不管理 taosd 或任意变更 taos.cfg。

## 6.2 配置、资源和故障域

<p class="table-caption">表 6-1 Storage 资源与故障边界</p>

| 依赖 | 来源/边界 | 故障处理 |
|---|---|---|
| Service 和多个 Farm | StorageRuntimeConfig.service/farms[] | 无配置不 READY、Farm 授权隔离 |
| Kafka | StorageRuntimeConfig.kafka | 未确认不 ACK、旧 Owner Fencing |
| TDengine | Service 参数和部署凭据 | 原生 UNKNOWN 不释放写入资源 |
| 设备和 PointTable | 当前 DTO 与历史可信归档 | 不以当前数据解释旧版本 |
| 内存/磁盘 | 行、字节、WAL、备份空间预算 | 背压有界，不能静默丢失 |
| gRPC | 内网 Bearer 和对象授权 | 未授权请求无副作用 |

# 7. 对外接口与通信契约

## 7.1 接口分类与责任

控制证据按风场与实例批量查重，再按子表合并写入。保留逐项顺序，原键同内容判重复，异内容判冲突。写失败不提前确认，重试重新核对已落盘部分。保留 WAL 同步。

<p class="table-caption">表 7-1 服务与出站接口职责</p>

| 接口 | 本模块角色 | 数据及安全边界 |
|---|---|---|
| CommonService | 入站公共九项 RPC | 已生效 DTO/Hash、真实健康、Metrics/Events、只读 Diagnose、Watch、受控 Reload |
| StorageService | 入站十二项 Unary RPC 和一项服务端流 | 历史查询/聚合、导出与下载、备份、统计、分区重试、控制归档及覆盖查询 |
| ConfigurationService | 出站 GetServiceRuntimeConfig | StorageRuntimeConfig 与全局 Hash，唯一配置来源 |
| Kafka Sink Record | Consumer | 完整设备消息、Offset、安全连续 ACK |
| TDengine | 出站适配 | DDL、STMT2、真实历史查询与受管工件 |

## 7.2 专用接口契约

**规范性目标线协议：**以下完整 Protobuf 定义是 StorageService 十三项专用 RPC 的正式设计，规定 Message、Enum、字段号、Wire 类型和 optional/oneof 语义。

业务合法域、权限、错误与副作用遵守本节全字段说明与软件需求。公共九项 RPC 仅引用正式 Common 契约，不复制定义。实现须同步核验服务端、全部客户端、生成绑定和测试。

```protobuf
syntax = "proto3";
package windhub.storage;
import "google/protobuf/timestamp.proto";

enum StorageDataLevel {
  STORAGE_DATA_LEVEL_UNSPECIFIED = 0;
  STORAGE_DATA_LEVEL_RAW = 1;
  STORAGE_DATA_LEVEL_PROTOCOL = 2;
  STORAGE_DATA_LEVEL_BUSINESS = 3;
}
enum StorageQuality {
  STORAGE_QUALITY_NOT_COLLECTED = 0;
  STORAGE_QUALITY_GOOD = 1;
  STORAGE_QUALITY_BAD = 2;
  STORAGE_QUALITY_UNCERTAIN = 3;
}
enum StorageAggregation {
  STORAGE_AGGREGATION_UNSPECIFIED = 0;
  STORAGE_AGGREGATION_COUNT = 1;
  STORAGE_AGGREGATION_MIN = 2;
  STORAGE_AGGREGATION_MAX = 3;
  STORAGE_AGGREGATION_AVG = 4;
}
enum StorageTaskState {
  STORAGE_TASK_STATE_UNSPECIFIED = 0;
  STORAGE_TASK_STATE_QUEUED = 1;
  STORAGE_TASK_STATE_RUNNING = 2;
  STORAGE_TASK_STATE_SUCCEEDED = 3;
  STORAGE_TASK_STATE_FAILED = 4;
  STORAGE_TASK_STATE_INTERRUPTED = 5;
}
message StorageValue {
  oneof value {
    sint64 value_i64 = 1;
    uint64 value_u64 = 2;
    double value_f64 = 3;
    bool value_bool = 4;
    string value_text = 5;
    bytes payload_bytes = 6;
  }
}
message StorageFilter {
  string wind_farm_id = 1;
  string device_type = 2;
  repeated string device_ids = 3;
  string point_table_id = 4;
  StorageDataLevel data_level = 5;
  repeated string point_ids = 6;
  google.protobuf.Timestamp start_time = 7;
  google.protobuf.Timestamp end_time = 8;
  repeated StorageQuality qualities = 9;
  optional string schema_fingerprint = 10;
}
message StorageColumn {
  string point_id = 1;
  string business_point_id = 2;
  string unit = 3;
  string data_type = 4;
  string physical_name = 5;
}
message StorageWideRow {
  google.protobuf.Timestamp sample_time = 1;
  repeated StorageValue values = 2;
  bytes quality = 3;
}
message StorageGroup {
  string wind_farm_id = 1;
  string device_id = 2;
  string device_type = 3;
  string point_table_id = 4;
  StorageDataLevel data_level = 5;
  string schema_fingerprint = 6;
  repeated StorageColumn columns = 7;
  repeated StorageWideRow rows = 8;
}
message QuerySamplesRequest {
  StorageFilter filter = 1;
  uint32 page_size = 2;
  string page_token = 3;
}
message QuerySamplesResponse {
  repeated StorageGroup groups = 1;
  string next_page_token = 2;
  bool complete = 3;
}
message QueryAggregatesRequest {
  StorageFilter filter = 1;
  StorageAggregation aggregation = 2;
  uint64 window_ms = 3;
  uint32 page_size = 4;
  string page_token = 5;
}
message StorageAggregate {
  google.protobuf.Timestamp window_start = 1;
  google.protobuf.Timestamp window_end = 2;
  string wind_farm_id = 3;
  string device_id = 4;
  string point_table_id = 5;
  StorageDataLevel data_level = 6;
  string schema_fingerprint = 7;
  StorageColumn column = 8;
  uint64 good_count = 9;
  uint64 missing_count = 10;
  uint64 valid_count = 11;
  StorageValue result = 12;
}
message QueryAggregatesResponse {
  repeated StorageAggregate items = 1;
  string next_page_token = 2;
  bool complete = 3;
}
message CreateExportRequest {
  string request_id = 1;
  StorageFilter filter = 2;
  string export_format = 3;
}
message CreateBackupRequest {
  string request_id = 1;
  string wind_farm_id = 2;
}
message StorageTask {
  string task_id = 1;
  StorageTaskState state = 2;
  google.protobuf.Timestamp created_at = 3;
  google.protobuf.Timestamp finished_at = 4;
  string artifact_id = 5;
  uint64 size_bytes = 6;
  string sha256 = 7;
  string error_code = 8;
  string message = 9;
  string artifact_path = 10;
  bool integrity_verified = 11;
}
message GetStorageTaskRequest {
  string task_id = 1;
}
message GetStorageStatsRequest {
  string wind_farm_id = 1;
}
message PartitionProgress {
  string topic = 1;
  int32 partition = 2;
  int64 committed_next_offset = 3;
  int64 last_confirmed_offset = 4;
  uint64 lag = 5;
  string block_reason = 6;
  optional int64 blocked_offset = 7;
  string assignment_epoch = 8;
}
message GetStorageStatsResponse {
  repeated PartitionProgress partitions = 1;
  uint64 persisted_points_total = 2;
  uint64 write_unknown_total = 3;
  uint64 schema_conflicts_total = 4;
  uint32 active_queries = 5;
  uint32 active_exports = 6;
  uint32 active_backups = 7;
  string service_state = 8;
  uint64 persisted_rows_total = 9;
  uint64 confirmed_records_total = 10;
  uint64 buffer_rows = 11;
  uint64 buffer_bytes = 12;
  bool replay_in_progress = 13;
}
message ListBlockedPartitionsRequest {
  uint32 page_size = 1;
  string page_token = 2;
}
message ListBlockedPartitionsResponse {
  repeated PartitionProgress items = 1;
  string next_page_token = 2;
  bool complete = 3;
}
message RetryBlockedPartitionRequest {
  string request_id = 1;
  string topic = 2;
  int32 partition = 3;
  int64 expected_blocked_offset = 4;
}
message RetryBlockedPartitionResponse {
  bool accepted = 1;
  string result = 2;
}
message ControlRecord {
  string farm_id = 1; string device_id = 2; string instance_id = 3; string stage = 4;
  optional int64 source_ns = 5; int64 received_ns = 6; uint64 seq = 7;
  string clock_source = 8; string sync_quality = 9; uint64 resolution_ns = 10;
  string config_hash = 11; string cycle_id = 12; string request_id = 13;
  string command_id = 14; string trial_id = 15; uint32 round_no = 16;
  string signal_id = 17; string unit = 18; string quality = 19;
  StorageValue value = 20; string evidence_id = 21;
}
message ControlBatch { repeated ControlRecord records = 1; }
message ArchiveAck { repeated string item_status = 1; }
message TraceQuery {
  string farm_id = 1; string device_id = 2; int64 from_ns = 3; int64 to_ns = 4;
  optional string signal_id = 5; optional string trial_id = 6; string cursor = 7; uint32 limit = 8;
  optional string stage = 9;
  optional string cycle_id = 10;
  optional string request_id = 11;
  optional string command_id = 12;
  reserved 13, 14;
}
message Gap { int64 from_ns = 1; int64 to_ns = 2; string reason = 3; }
message TracePage { repeated ControlRecord records = 1; repeated Gap gaps = 2; string next_cursor = 3; }
message Coverage {
  string signal_id = 1; string config_hash = 2; optional int64 first_ns = 3;
  optional int64 last_ns = 4; uint64 good = 5; uint64 bad = 6; uint64 duplicates = 7;
  optional uint64 period_ns = 8; repeated Gap gaps = 9; int64 retention_cutoff_ns = 10;
}
message CoveragePage { repeated Coverage items = 1; string next_cursor = 2; }
message ExportReadRequest {
  string task_id = 1;
  string artifact_id = 2;
  string wind_farm_id = 3;
}
message ExportBlock {
  uint64 offset = 1;
  bytes data = 2;
}
message RunRecordQuery {
  string farm_id = 1;
  string role = 2;
  int64 from_us = 3;
  int64 to_us = 4;
  int64 record_id = 5;
  uint32 limit = 6;
}
message RunRecordPage { repeated string records_json = 1; uint64 written = 2; uint64 discarded = 3; }
service StorageService {
  rpc QueryRunRecords(RunRecordQuery) returns (RunRecordPage);
  rpc ReadExport(ExportReadRequest) returns (stream ExportBlock);
  rpc QueryControl(TraceQuery) returns (TracePage);
  rpc QueryCoverage(TraceQuery) returns (CoveragePage);
  rpc QuerySamples(QuerySamplesRequest) returns (QuerySamplesResponse);
  rpc QueryAggregates(QueryAggregatesRequest) returns (QueryAggregatesResponse);
  rpc CreateExport(CreateExportRequest) returns (StorageTask);
  rpc GetExportTask(GetStorageTaskRequest) returns (StorageTask);
  rpc CreateBackup(CreateBackupRequest) returns (StorageTask);
  rpc GetBackupTask(GetStorageTaskRequest) returns (StorageTask);
  rpc GetStorageStats(GetStorageStatsRequest) returns (GetStorageStatsResponse);
  rpc ListBlockedPartitions(ListBlockedPartitionsRequest) returns (ListBlockedPartitionsResponse);
  rpc RetryBlockedPartition(RetryBlockedPartitionRequest) returns (RetryBlockedPartitionResponse);
}
```

<p class="table-caption">表 7-2 StorageService 样本、任务及分区字段约束</p>

| 接口/消息 | 字段（编号） | 类型 | 单位 | 合法值与判定 | 错误及副作用 |
|---|---|---|---|---|---|
| `StorageValue` | `value_i64` (1) | `oneof sint64` | — | oneof 有符号 64 位原值 | 不转换为 double |
| `StorageValue` | `value_u64` (2) | `oneof uint64` | — | oneof 无符号 64 位原值 | 不丢精度 |
| `StorageValue` | `value_f64` (3) | `oneof double` | — | oneof 有限 double | NaN/Inf 拒绝 |
| `StorageValue` | `value_bool` (4) | `oneof bool` | — | oneof 原生布尔值 | 非法或无权拒绝，不得伪报成功 |
| `StorageValue` | `value_text` (5) | `oneof string` | — | oneof 合法 UTF-8 和受限列长 | 截断拒绝 |
| `StorageValue` | `payload_bytes` (6) | `oneof bytes` | bytes | 真实 RAW 二进制 oneof 数据 | 缺失 RAW 不捏造 |
| `StorageFilter` | `wind_farm_id` (1) | `string` | — | 获授权的 Farm 身份 | 越权拒绝 |
| `StorageFilter` | `device_type` (2) | `string` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `StorageFilter` | `device_ids` (3) | `repeated string` | — | 获授权 Farm 内有效设备身份集合 | 未知/跨 Farm 拒绝 |
| `StorageFilter` | `point_table_id` (4) | `string` | — | 可信历史 Schema/PointTable 完整身份 | 缺历史闭包隔离 |
| `StorageFilter` | `data_level` (5) | `StorageDataLevel` | — | RAW/PROTOCOL/BUSINESS；UNSPECIFIED 禁止 | 等级错误拒绝 |
| `StorageFilter` | `point_ids` (6) | `repeated string` | — | 历史固定点表/业务点的精确 ID | 禁止以最新点表重解释 |
| `StorageFilter` | `start_time` (7) | `google.protobuf.Timestamp` | UTC | 真实时刻、保留微秒、查询时间半开区间 | 非法时间拒绝 |
| `StorageFilter` | `end_time` (8) | `google.protobuf.Timestamp` | UTC | 真实时刻、保留微秒、查询时间半开区间 | 非法时间拒绝 |
| `StorageFilter` | `qualities` (9) | `repeated StorageQuality` | — | 四种 StorageQuality，`NOT_COLLECTED`=0 为合法值 | NULL 不得当 GOOD |
| `StorageFilter` | `schema_fingerprint` (10) | `optional string` | — | 可信历史 Schema/PointTable 完整身份 | 缺历史闭包隔离 |
| `StorageColumn` | `point_id` (1) | `string` | — | 历史固定点表/业务点的精确 ID | 禁止以最新点表重解释 |
| `StorageColumn` | `business_point_id` (2) | `string` | — | 历史固定点表/业务点的精确 ID | 禁止以最新点表重解释 |
| `StorageColumn` | `unit` (3) | `string` | — | 历史可信单位与数据类型 | 不得截断/改变类型 |
| `StorageColumn` | `data_type` (4) | `string` | — | 历史可信单位与数据类型 | 不得截断/改变类型 |
| `StorageColumn` | `physical_name` (5) | `string` | — | 统一规范化的安全物理列名 | 不得将用户字段直拼 SQL |
| `StorageWideRow` | `sample_time` (1) | `google.protobuf.Timestamp` | UTC | 真实时刻、保留微秒、查询时间半开区间 | 非法时间拒绝 |
| `StorageWideRow` | `values` (2) | `repeated StorageValue` | — | 和 StorageGroup.columns 同序；元素 oneof 类型正确 | 完整行不允许拆/截断 |
| `StorageWideRow` | `quality` (3) | `bytes` | 位图 | 四质量编码与 NULL 分离，按历史列序位对应 | 质量不完整拒绝 |
| `StorageGroup` | `wind_farm_id` (1) | `string` | — | 获授权的 Farm 身份 | 越权拒绝 |
| `StorageGroup` | `device_id` (2) | `string` | — | 获授权 Farm 内有效设备身份集合 | 未知/跨 Farm 拒绝 |
| `StorageGroup` | `device_type` (3) | `string` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `StorageGroup` | `point_table_id` (4) | `string` | — | 可信历史 Schema/PointTable 完整身份 | 缺历史闭包隔离 |
| `StorageGroup` | `data_level` (5) | `StorageDataLevel` | — | RAW/PROTOCOL/BUSINESS；UNSPECIFIED 禁止 | 等级错误拒绝 |
| `StorageGroup` | `schema_fingerprint` (6) | `string` | — | 可信历史 Schema/PointTable 完整身份 | 缺历史闭包隔离 |
| `StorageGroup` | `columns` (7) | `repeated StorageColumn` | — | 可信历史 Schema 的完整列/设备行，稳定排序 | 不能隐式跨版本合并 |
| `StorageGroup` | `rows` (8) | `repeated StorageWideRow` | — | 可信历史 Schema 的完整列/设备行，稳定排序 | 不能隐式跨版本合并 |
| `QuerySamplesRequest` | `filter` (1) | `StorageFilter` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `QuerySamplesRequest` | `page_size` (2) | `uint32` | 行/项 | 合法正整数及资源分页上限 | 非法或无权拒绝，不得伪报成功 |
| `QuerySamplesRequest` | `page_token` (3) | `string` | — | 绑定过滤条件与稳定排序的不透明签名游标 | 篡改/过期拒绝 |
| `QuerySamplesResponse` | `groups` (1) | `repeated StorageGroup` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `QuerySamplesResponse` | `next_page_token` (2) | `string` | — | 绑定过滤条件与稳定排序的不透明签名游标 | 篡改/过期拒绝 |
| `QuerySamplesResponse` | `complete` (3) | `bool` | — | 分页已到末页，非全部 Kafka 入库 | 不冒充全链完成 |
| `QueryAggregatesRequest` | `filter` (1) | `StorageFilter` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `QueryAggregatesRequest` | `aggregation` (2) | `StorageAggregation` | — | COUNT/MIN/MAX/AVG；不允许 UNSPECIFIED | 非法 dtype/精度拒绝 |
| `QueryAggregatesRequest` | `window_ms` (3) | `uint64` | ms | 正窗口，不超过查询上限 | 非法或无权拒绝，不得伪报成功 |
| `QueryAggregatesRequest` | `page_size` (4) | `uint32` | 行/项 | 合法正整数及资源分页上限 | 非法或无权拒绝，不得伪报成功 |
| `QueryAggregatesRequest` | `page_token` (5) | `string` | — | 绑定过滤条件与稳定排序的不透明签名游标 | 篡改/过期拒绝 |
| `StorageAggregate` | `window_start` (1) | `google.protobuf.Timestamp` | UTC | 真实时刻、保留微秒、查询时间半开区间 | 非法时间拒绝 |
| `StorageAggregate` | `window_end` (2) | `google.protobuf.Timestamp` | UTC | 真实时刻、保留微秒、查询时间半开区间 | 非法时间拒绝 |
| `StorageAggregate` | `wind_farm_id` (3) | `string` | — | 获授权的 Farm 身份 | 越权拒绝 |
| `StorageAggregate` | `device_id` (4) | `string` | — | 获授权 Farm 内有效设备身份集合 | 未知/跨 Farm 拒绝 |
| `StorageAggregate` | `point_table_id` (5) | `string` | — | 可信历史 Schema/PointTable 完整身份 | 缺历史闭包隔离 |
| `StorageAggregate` | `data_level` (6) | `StorageDataLevel` | — | RAW/PROTOCOL/BUSINESS；UNSPECIFIED 禁止 | 等级错误拒绝 |
| `StorageAggregate` | `schema_fingerprint` (7) | `string` | — | 可信历史 Schema/PointTable 完整身份 | 缺历史闭包隔离 |
| `StorageAggregate` | `column` (8) | `StorageColumn` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `StorageAggregate` | `good_count` (9) | `uint64` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `StorageAggregate` | `missing_count` (10) | `uint64` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `StorageAggregate` | `valid_count` (11) | `uint64` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `StorageAggregate` | `result` (12) | `StorageValue` | — | 实际类型化聚合或重试结果 | UNKNOWN 不当成功 |
| `QueryAggregatesResponse` | `items` (1) | `repeated StorageAggregate` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `QueryAggregatesResponse` | `next_page_token` (2) | `string` | — | 绑定过滤条件与稳定排序的不透明签名游标 | 篡改/过期拒绝 |
| `QueryAggregatesResponse` | `complete` (3) | `bool` | — | 分页已到末页，非全部 Kafka 入库 | 不冒充全链完成 |
| `CreateExportRequest` | `request_id` (1) | `string` | — | 稳定非空幂等身份，按调用者作用域 | 重复请求不重复副作用 |
| `CreateExportRequest` | `filter` (2) | `StorageFilter` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `CreateExportRequest` | `export_format` (3) | `string` | — | 受支持的 CSV/JSON，按版本输出 | 非法或无权拒绝，不得伪报成功 |
| `CreateBackupRequest` | `request_id` (1) | `string` | — | 稳定非空幂等身份，按调用者作用域 | 重复请求不重复副作用 |
| `CreateBackupRequest` | `wind_farm_id` (2) | `string` | — | 获授权的 Farm 身份 | 越权拒绝 |
| `StorageTask` | `task_id` (1) | `string` | — | 真实存在的任务标识 | 未知 `NOT_FOUND` |
| `StorageTask` | `state` (2) | `StorageTaskState` | — | 实际 StorageTaskState（含中断、失败） | 受理不等于完成 |
| `StorageTask` | `created_at` (3) | `google.protobuf.Timestamp` | UTC | 真实时刻、保留微秒、查询时间半开区间 | 非法时间拒绝 |
| `StorageTask` | `finished_at` (4) | `google.protobuf.Timestamp` | UTC | 真实时刻、保留微秒、查询时间半开区间 | 非法时间拒绝 |
| `StorageTask` | `artifact_id` (5) | `string` | — | 已授权受管工件标识/路径 | 禁止目录穿越/秘密回显 |
| `StorageTask` | `size_bytes` (6) | `uint64` | B | 实际非负字节数 | 非法或无权拒绝，不得伪报成功 |
| `StorageTask` | `sha256` (7) | `string` | — | 实际工件内容 SHA-256 | 无真实工件不伪造 |
| `StorageTask` | `error_code` (8) | `string` | — | 真实可定位、脱敏的故障信息 | 非法或无权拒绝，不得伪报成功 |
| `StorageTask` | `message` (9) | `string` | — | 真实可定位、脱敏的故障信息 | 非法或无权拒绝，不得伪报成功 |
| `StorageTask` | `artifact_path` (10) | `string` | — | 已授权受管工件标识/路径 | 禁止目录穿越/秘密回显 |
| `StorageTask` | `integrity_verified` (11) | `bool` | — | 实际数据与历史元数据均已校验时 true | 未验证不得声明恢复可用 |
| `GetStorageTaskRequest` | `task_id` (1) | `string` | — | 真实存在的任务标识 | 未知 `NOT_FOUND` |
| `GetStorageStatsRequest` | `wind_farm_id` (1) | `string` | — | 获授权的 Farm 身份 | 越权拒绝 |
| `PartitionProgress` | `topic` (1) | `string` | — | 合法 Kafka Topic 身份 | 非法或无权拒绝，不得伪报成功 |
| `PartitionProgress` | `partition` (2) | `int32` | — | 当前 Topic 合法分区 | 非法或无权拒绝，不得伪报成功 |
| `PartitionProgress` | `committed_next_offset` (3) | `int64` | Kafka offset | 实际连续前缀或 optional 阻断点 | 未确认/旧 owner 不 ACK |
| `PartitionProgress` | `last_confirmed_offset` (4) | `int64` | Kafka offset | 实际连续前缀或 optional 阻断点 | 未确认/旧 owner 不 ACK |
| `PartitionProgress` | `lag` (5) | `uint64` | 条 Record | 实际非负 Kafka Lag | 不混成点/行 |
| `PartitionProgress` | `block_reason` (6) | `string` | — | 真实可定位、脱敏的故障信息 | 非法或无权拒绝，不得伪报成功 |
| `PartitionProgress` | `blocked_offset` (7) | `optional int64` | Kafka offset | 实际连续前缀或 optional 阻断点 | 未确认/旧 owner 不 ACK |
| `PartitionProgress` | `assignment_epoch` (8) | `string` | — | 真实分区所有权代际 | 旧 Owner Fencing |
| `GetStorageStatsResponse` | `partitions` (1) | `repeated PartitionProgress` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `persisted_points_total` (2) | `uint64` | 点 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `write_unknown_total` (3) | `uint64` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `schema_conflicts_total` (4) | `uint64` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `active_queries` (5) | `uint32` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `active_exports` (6) | `uint32` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `active_backups` (7) | `uint32` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `service_state` (8) | `string` | — | 实际服务和依赖状态，非 Docker 存活替代 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `persisted_rows_total` (9) | `uint64` | 行 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `confirmed_records_total` (10) | `uint64` | 项 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `buffer_rows` (11) | `uint64` | 行 | 真实非负计数，维度一致 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `buffer_bytes` (12) | `uint64` | B | 实际非负字节数 | 非法或无权拒绝，不得伪报成功 |
| `GetStorageStatsResponse` | `replay_in_progress` (13) | `bool` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `ListBlockedPartitionsRequest` | `page_size` (1) | `uint32` | 行/项 | 合法正整数及资源分页上限 | 非法或无权拒绝，不得伪报成功 |
| `ListBlockedPartitionsRequest` | `page_token` (2) | `string` | — | 绑定过滤条件与稳定排序的不透明签名游标 | 篡改/过期拒绝 |
| `ListBlockedPartitionsResponse` | `items` (1) | `repeated PartitionProgress` | — | 有效类型、来源与授权均可证明的真实业务字段 | 非法或无权拒绝，不得伪报成功 |
| `ListBlockedPartitionsResponse` | `next_page_token` (2) | `string` | — | 绑定过滤条件与稳定排序的不透明签名游标 | 篡改/过期拒绝 |
| `ListBlockedPartitionsResponse` | `complete` (3) | `bool` | — | 分页已到末页，非全部 Kafka 入库 | 不冒充全链完成 |
| `RetryBlockedPartitionRequest` | `request_id` (1) | `string` | — | 稳定非空幂等身份，按调用者作用域 | 重复请求不重复副作用 |
| `RetryBlockedPartitionRequest` | `topic` (2) | `string` | — | 合法 Kafka Topic 身份 | 非法或无权拒绝，不得伪报成功 |
| `RetryBlockedPartitionRequest` | `partition` (3) | `int32` | — | 当前 Topic 合法分区 | 非法或无权拒绝，不得伪报成功 |
| `RetryBlockedPartitionRequest` | `expected_blocked_offset` (4) | `int64` | Kafka offset | 实际连续前缀或 optional 阻断点 | 未确认/旧 owner 不 ACK |
| `RetryBlockedPartitionResponse` | `accepted` (1) | `bool` | — | 仅表示已受理，非完成 | 不冒充最终结果 |
| `RetryBlockedPartitionResponse` | `result` (2) | `string` | — | 实际类型化聚合或重试结果 | UNKNOWN 不当成功 |

<p class="table-caption">表 7-3 专用枚举数值与有效域</p>

| 枚举 | 值与编号 | 判定 |
|---|---|---|
| `StorageDataLevel` | `STORAGE_DATA_LEVEL_UNSPECIFIED=0`、`STORAGE_DATA_LEVEL_RAW=1`、`STORAGE_DATA_LEVEL_PROTOCOL=2`、`STORAGE_DATA_LEVEL_BUSINESS=3` | UNSPECIFIED 不能作为有效等级/聚合/完成；`NOT_COLLECTED`=0 是合法质量 |
| `StorageQuality` | `STORAGE_QUALITY_NOT_COLLECTED=0`、`STORAGE_QUALITY_GOOD=1`、`STORAGE_QUALITY_BAD=2`、`STORAGE_QUALITY_UNCERTAIN=3` | UNSPECIFIED 不能作为有效等级/聚合/完成；`NOT_COLLECTED`=0 是合法质量 |
| `StorageAggregation` | `STORAGE_AGGREGATION_UNSPECIFIED=0`、`STORAGE_AGGREGATION_COUNT=1`、`STORAGE_AGGREGATION_MIN=2`、`STORAGE_AGGREGATION_MAX=3`、`STORAGE_AGGREGATION_AVG=4` | UNSPECIFIED 不能作为有效等级/聚合/完成；`NOT_COLLECTED`=0 是合法质量 |
| `StorageTaskState` | `STORAGE_TASK_STATE_UNSPECIFIED=0`、`STORAGE_TASK_STATE_QUEUED=1`、`STORAGE_TASK_STATE_RUNNING=2`、`STORAGE_TASK_STATE_SUCCEEDED=3`、`STORAGE_TASK_STATE_FAILED=4`、`STORAGE_TASK_STATE_INTERRUPTED=5` | UNSPECIFIED 不能作为有效等级/聚合/完成；`NOT_COLLECTED`=0 是合法质量 |

<p class="table-caption">表 7-4 StorageService 十三项 RPC 行为契约</p>

| RPC | 请求与响应 | 业务规则与副作用 |
|---|---|---|
| `ReadExport` | ExportReadRequest → 流式 ExportBlock | 仅授权成功导出，禁止读取备份 |
| `QueryRunRecords` | RunRecordQuery → RunRecordPage | 只读。按风场、角色、左闭右开微秒窗口及可选记录标识过滤，限制 1～500 条。返回写入和丢弃数 |
| `QueryControl` | TraceQuery → TracePage | 按条件关联阶段并返回真实缺口 |
| `QueryCoverage` | TraceQuery → CoveragePage | 按版本和设备测点分别返回覆盖 |
| `QuerySamples` | `QuerySamplesRequest` → `QuerySamplesResponse` | 授权历史 Schema、质量/NULL、类型正确 |
| `QueryAggregates` | `QueryAggregatesRequest` → `QueryAggregatesResponse` | 授权历史 Schema、质量/NULL、类型正确 |
| `CreateExport` | `CreateExportRequest` → `StorageTask` | 任务幂等与真实物理工件完成 |
| `GetExportTask` | `GetStorageTaskRequest` → `StorageTask` | 任务幂等与真实物理工件完成 |
| `CreateBackup` | `CreateBackupRequest` → `StorageTask` | 任务幂等与真实物理工件完成 |
| `GetBackupTask` | `GetStorageTaskRequest` → `StorageTask` | 任务幂等与真实物理工件完成 |
| `GetStorageStats` | `GetStorageStatsRequest` → `GetStorageStatsResponse` | 真实统计，不把点/行/Record 混合 |
| `ListBlockedPartitions` | `ListBlockedPartitionsRequest` → `ListBlockedPartitionsResponse` | 分区 Epoch/Fencing、Offset 和 UNKNOWN 安全隔离 |
| `RetryBlockedPartition` | `RetryBlockedPartitionRequest` → `RetryBlockedPartitionResponse` | 分区 Epoch/Fencing、Offset 和 UNKNOWN 安全隔离 |

## 7.3 公共接口实现和错误映射

<p class="table-caption">表 7-5 Common 九项 RPC 业务职责</p>

| RPC | 实际反馈/行为 | 安全边界 |
|---|---|---|
| GetServiceInfo | 服务身份、运行纪元 | 无业务写入 |
| GetServiceStatus | 实际运行/依赖、已生效全局 Hash | 无依赖不得 READY |
| GetCapabilities | 已具备的能力 | 未验证备份不能声明支持 |
| GetMetrics | 当前进程的持久化点数、行数、已确认记录数、写入未知及模式冲突次数，当前缓冲行数和字节数 | 空作用域或 service，window_ms 仅接受 0，各项使用同一采样时刻并标注单位。分区积压通过 GetStorageStats 查询 |
| GetEvents | 任务、阻断及错误事件 | 授权脱敏 |
| Diagnose | Configuration/Kafka/TDengine 只读检查 | 不写表/不 ACK |
| GetConfig | 最后成功应用的类型化 DTO/Hash | 候选不得冒充活动配置 |
| ReloadConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED | 全资源安全切换，否则旧 Hash |
| Watch | 真实首帧/变化、Gap、撤权及取消 | 不触发消费或写入 |

公共消息结构只由冻结 Common 定义，不新建公共服务或字段。

## 7.4 关键接口时序

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant K as Kafka
    participant S as Storage
    participant T as TDengine
    K->>S: 完整 Record + partition/offset
    S->>T: STMT2 整行写入
    alt 真实成功
      T-->>S: 原生 I/O 持久确认
      S-->>K: Commit 连续 Offset 前缀
    else UNKNOWN 或失败
      T-->>S: 未确认
      S-->>K: 保留 Offset，Fencing 旧 Owner
    end
```

<p class="figure-caption">图 7-1 Storage 消费及安全确认时序</p>

## 7.5 控制证据查询

复用 TDengine 控制证据、生产者作用域和冻结水位游标。按风场、设备、时间、阶段、命令、请求及周期过滤，限制查询分母。

分开统计业务证据、运行记录、关联与缺口。历史控制查询排除旧诊断阶段。运行记录由 QueryRunRecords 按任务独立分页，按原始身份、时段及配置核对。

## 7.6 运行记录写入与查询

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 7-6 运行记录写入与查询</p>

| Input | Output |
|---|---|
| Kafka 批次、历史布局和配置、目标映射 | TDengine 记录、提交位点、丢弃计数及还原结果 |

独立消费组关闭自动提交。落库开启时整批成功后提交，失败不越过未完成位点。关闭时继续消费、计数并提交。时间和记录 ID 复合主键去重。查询逐行按原映射还原，不产生新记录。

每风场每任务使用独立数据库 wr_风场UTF8十六进制_模块号_任务号，表名 records。按任务更新 KEEP，在首次写入时生效。Kafka 单次拉取至多 128 条消息，按分区逐批处理，整轮成功后提交位点。交付失败不得越过失败位点。历史查询随结果返回设备顺序与字典，禁止按当前任务重解码。

运行记录查询按行累计 UTF-8 负载，组页后仅一次核验完整 Protobuf 大小，超过 3 000 000 字节仍整页拒绝。

启动加载生效、停用和退役任务的设备索引、解码布局、类型、点序及物理表。按页限制查询行数、列及字节，按时间和唯一键续查。禁止全窗载入后切页。

运行记录与设备历史各自消费，阻塞式批写不得阻塞 Kafka 心跳，停机及重载不得提前确认。已授权的有效任务尚未建表时查询返回空集，连接与权限异常仍上报。

### 7.6.1 运行记录查询的工作量边界

按总体设计第 8 章，沿用全局 RPC 并发和每次查询独占连接。单次最多 500 行。持有游标期间逐行还原和构造响应，只复用当前布局的轴与点表。应用层不保留整页解码对象。净负载超过 300 万字节即停止取行并整页报错，最终仍检查含封装的消息大小。不得截短成功返回。原有空表、权限、排序、身份精度与错误语义不变。

按并发查询数核算响应页、当前行、布局与驱动预取。取消后停止后续取行，已在运行的同步调用返回后由原工作线程释放连接。异常和超限同样释放。与写入、时标追赶和心跳共载时分别核查积压和退出状态。

# 8. 专题技术设计

普通历史重投须核对同一物理键及内容，分别统计来源重复、目标重复、内容冲突和物理缺失。协议和业务出口独立核对，同一水位下不能互相抵销。

**20261228 冻结修订**

EE 以只读身份分页查询 BUSINESS 原始测量。返回相同配置和模式指纹下按采样时标排序的设备行，保留质量和缺值；查询分页结束不证明上游已排空。

分页中发生身份变化或顺序回退时整段重查。相同记录身份须核验原始内容，异内容隔离；相同内容按固定物理身份与原采样时间幂等写入。

消费位置只在实际持久化后推进。控制归档覆盖接口不能作为普通测量齐全的凭证。

## 8.1 数据库及版本化宽表

<p class="table-caption">表 8-1 对象身份</p>

| 对象 | 身份与创建时机 |
|---|---|
| Database | `wind_farm_id`；启动时根据合法场站配置建库 |
| SuperTable | PointTable 完整版本、等级、物理 Schema 指纹；首次数据 |
| SubTable | 场站、设备、SuperTable 身份；首次设备数据 |
| Column | RAW/PROTOCOL 用源 `point_id`，BUSINESS 用 `business_point_id`；均附 PointTable `file_version` |
| Row | ts 唯一主键；完整设备同步采样值和 Quality |
| TAG | `device_id`、`device_type`、`point_table_id`、`data_level`、`schema_fingerprint` |

不按自然月拆表，TDengine DURATION 决定原生固定时间跨度。历史版本表及列不修改、不因停用自动删除；旧消息按原可信历史身份路由。

仅 Device Instance 版本、IP、Task 或采样率变动不触发新 Schema。PointTable 版本变化即分表族，即使列相同。物理类型映射变化影响列类型时产生新指纹表族。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A[("wh_farm_a")] --> B["st_wtg_gw2mw_v1_1_0_protocol_a1b2c3"]
    A --> C["st_wtg_gw2mw_v1_1_1_protocol_d4e5f6"]
    B --> D["tb_wtg_001_a1b2c3"]
    B --> E["tb_wtg_002_a1b2c3"]
    C --> F["tb_wtg_001_d4e5f6"]
```

<p class="figure-caption">图 8-1 设备和点表版本的物理隔离</p>

物理名称可读、确定、唯一。版本点号转下划线，普通标识符规范化为 ASCII 小写；非法、超长、大小写折叠或规范化冲突须使用基于完整身份的稳定哈希，不使用递增序号。

完整逻辑身份必须存入受管映射；同名异身份拒绝而非覆盖。TDengine 数据库内超级表/子表共享命名空间，检查全库冲突。具体长度、保留字、哈希后缀策略以目标版本验证后冻结，列名版本化不可省略。公共 ts、quality 与 TAG 名不版本化。

`serv_storage_farm(storage_id,farm_id)` 将一个 Storage Service 关联多个 Farm；Farm 禁用不能取消已有历史查询责任，也不能丢弃已接收的 Kafka 可靠消息或跳过必须确认的记录。

按设备 ID、采集时的 PointTable 和宽表字段结构摘要确定写入表模型。数据库、supertable 与 subtable 分别采用 `wh_{farm_id}`、`st_{point_table_id}_{data_level}_{fingerprint}`、`tb_{device_id}_{fingerprint}` 命名（标识符经统一规范化与长度约束）；

配置结构变化按 fingerprint 生成新物理表，采用 PointTable 可信完整身份；使用 TDengine 原生 DURATION 管理时间数据，不按自然月新建子表，默认保留 3 年。

原始/协议/业务等级在写入时可识别，quality 保留 GOOD/BAD/UNCERTAIN/NOT_COLLECTED 与 NULL。

物理数据库、Table、SuperTable/SubTable 映射明确，设备版本变化不覆盖旧列。批写的行/字节/最老等待时间上限采用 §9.2 已生效配置，任一先到即构批。

## 8.2 Schema 生成与类型

以 Device Instance 固定版本和设备 ID 解析 DeviceModel、PointTable、BusinessPoint、Units 固定依赖。

按目标逻辑列 ID 的 UTF-8 字节序排序，生成全点表列（首批只有部分值也不缩减 Schema）。BUSINESS 必须一对一映射且标准类型/单位可信；

RAW/PROTOCOL 源列名保留点身份。类型映射遵循正式 PointTable 类型及 Core 统一协议类型契约，不引入独立 Storage YAML 业务配置或重复协议类型表。

允许无损扩宽，禁止范围缩窄、截断及隐式有符号转换。字符串、RAW 二进制按可信配置/协议实际最大长度；未知长度拒绝 Schema，禁止把全部 RAW 都按最大 2048 字节盲目建列。ADS 待 OEM 核实的点位不能宣称生产语义验收。

生成前检查目标版本最大列数、单列长度、总声明行宽（含变长列开销）、TAG 与标识符限制；公开文档给出 64 KB 行宽参考，必须在 3.3.6.13 实测；

500 个 2048 字节 RAW 列显然超过限制。不可自动拆表破坏一设备一 Schema 一表约束，超限阻断并报告需修订的配置。

规范化指纹包含列名/类型/长度/顺序、主键、TAG、质量编码版本及物理模型代际。仅在 Schema 解析时计算。

```sql
CREATE STABLE IF NOT EXISTS wh_farm_a.st_wtg_gw2mw_v1_2_0_protocol_a1b2c3 (
    ts TIMESTAMP,
    active_power_v1_2_0 INT,
    rotor_speed_v1_2_0 FLOAT,
    wind_speed_v1_2_0 FLOAT,
    quality VARBINARY(1)
) TAGS (
    device_id VARCHAR(128),
    device_type VARCHAR(64),
    point_table_id VARCHAR(192),
    data_level TINYINT,
    schema_fingerprint VARCHAR(64)
);
```

DDL 仅为展示表结构的示例，a1b2c3/d4e5f6 表示截短展示用的指纹片段而非实际全长格式；物理命名按本章确定性规范化与冲突检查规则生成。

字段边界及绑定须经目标版本验证。使用白名单 SQL 标识符模板、参数绑定值、单飞按需建表，IF NOT EXISTS 后核验归属、TAG、列名/类型/顺序/主键、数据库参数。

维护 TDengine 受管 Schema 元数据（完整身份、配置摘要、列映射、位序、指纹、创建时间）；不另引入 SQLite。

创建、元数据登记、写入无跨系统事务，恢复时按确定性身份核验补齐，冲突或无法证明所有权则阻断。正常路径内存缓存命中，不反复查询元数据；重启恢复并核验，发现外部改表不自动重建掩盖数据。

## 8.3 Quality 与 NULL

<p class="table-caption">表 8-2 质量编码</p>

| 编码 | 含义 |
|---|---|
| 00 | 未采集；值必须 NULL |
| 01 | GOOD |
| 10 | BAD |
| 11 | UNCERTAIN |

测点值可 NULL；Quality 原样按上游，不从值推断；未采集与采集失败区分。Schema 规范排序后，每字节低位至高位依次四点，未用位补零。

500 点为 125 字节。四点 GOOD/BAD/UNCERTAIN/未采集为 0x39。查询/导出按同一映射解码。所有等级采用同一规则，物理列仅一个 quality VARBINARY，禁止用逐点额外质量列代替。

## 8.4 写入与确认

完整设备行按 ts 覆盖，相同键相同内容重放无额外物理行；同键不同内容后到（同 Partition 较大 offset）优先。

不得部分列更新；多采集 Task 或 Producer 不得同时产生同一设备时刻的分片记录。NULL 必须覆盖原非空值，目标版本未通过该验证前不得上线。

不得按时间重排同一主键的写入；同批相同目标键按 offset 保留最后值，确认范围覆盖真实已安全完成的记录。跨表部分成功若无法精确归属，整组重试，且不得让后续同设备数据越过 UNKNOWN。

正常路径不执行逐点哈希、写前 SELECT 或写后全量回读。STMT2 列式绑定完整列，优先同物理 Schema 多子表一次调用；

连接内有界 Statement 缓存，按实际驱动能力复用，失效后关闭并重建。不同 Schema 独立 statement，连接及 SQL 并发限额。

若不支持多表复用，先验证可行性并报告性能影响，必须经实际驱动能力和测试核验。数据库写入明确成功且可靠性验证通过后才确认 Kafka offset；

只提交当前有效 assignment 代际的连续前缀。写超时不代表 I/O 终结，保留执行 lease、连接、记录及冲突保护直到安全结束；重试不得与旧操作竞争。

## 8.5 故障和覆盖顺序

<p class="table-caption">表 8-3 异常裁决</p>

| 异常 | 行为 |
|---|---|
| 有序二进制记录 字段缺失/非法 Record、未知测点、历史身份冲突、Schema 超限 | 阻断受影响 Partition，保留源 Offset 与消息证据，告警，不提交 |
| Configuration 暂不可用 | 可信缓存可继续；未知版本暂停并退避获取 |
| DDL/数据库暂不可用 | 有界退避，缓冲背压 |
| 明确写失败 | 安全结束后重试未确认批 |
| UNKNOWN 或部分成功 | 不确认未证明的 Offset；等待 I/O 安全结束，再重放 |
| commit 失败/进程崩溃 | 由 broker 已提交位置恢复，原生覆盖；禁止越过未确认缺口 |
| 撤销分区 | fence 旧代际；旧写入安全结束或可信隔离后恢复 |

恢复时先记录 broker 已提交位置和开始时末端 offset，旧 I/O 必须安全结束或可信隔离。按 offset 有序重放至恢复边界并提交连续前缀；

期间可能暂时覆盖较新未提交值，受影响场站历史查询、聚合、导出、备份返回 UNAVAILABLE，直至恢复边界确认提交。例：提交 next=10，10/11 同 ts，11 已写未提交，重放10、11最终为11，期间查询关闭。

正常查询不承诺未确认数据最终状态。禁止手工回退正常消费组，历史重建另行授权并隔离目标。不宣称跨系统 exactly-once；

跨进程旧 I/O 无法隔离是生产阻断，未经验证不得判断安全恢复完成。

## 8.6 外部适配与集成契约

### 8.6.1 Kafka 有序记录 消费与跨模块契约

按 Sink 第 8.10.1.6 节先核验整个批次、索引和分区归属。未识别的定义阻断本分区，不在数据路径读取文件、访问配置库或调用配置服务。后台增量校验并原子切换。

容量验证分别使用独立二进制发生器直投 Kafka 和统一 Collector 全链路。两组均以 30 台设备、每台 500 点、10 Hz、600 秒生成 180000 条，稳态持久化至少 285 条每秒，原排空时限不变。

按键回读，比较值、质量、时标、冲突、确认差集及端到端延迟分位数。独占资源执行，不得用分频或缩小点表代替。故障重放证明只影响批准的分发目标。无结算证明保持围栏。

### 8.6.2 运行配置与热更新

运行配置来源于 Configuration.GetServiceRuntimeConfig，响应包含 Service 类型、身份、完整依赖对象以及全部正式业务 View 的**唯一同事务全局 `config_hash`**。

Kafka Consumer 身份、TDengine 连接、宽表 Schema/持久化批次策略的无损重配置必须先保证已有队列写入和 ACK 安全；

若无法安全热换则返回 `RESTART_REQUIRED`，保持旧有效消费者与写入状态。

当 Kafka 记录引用的 `device_config_id` 在 Storage 不可变语义归档中缺失时，必须先隔离 Partition 并保留原 Kafka offset。

仅当 Configuration 当前 DTO 可以**严格证明**该完整身份和 PointTable 语义与记录引用完全一致，才允许在显式受控恢复操作中追加归档绑定并仅重试原 offset 的同一记录；

否则保持 Blocked，要求历史闭包从受信归档恢复。不得用当前 View 近似猜测历史、覆盖旧绑定或通过隐式 Common.ReloadConfig 绕过隔离。

已阻塞的历史分区仍通过带 expected offset 的 RetryBlockedPartition 明确恢复，不静默跳过记录。

在任何 Reload 返回结果中，全局 `config_hash` 都指最后成功生效的一份内存配置；CLI 不因 Configuration 数据更新自动向模块推送配置，也不触发 Docker 重启。Configuration 恢复 SQLite 文件后本模块继续用旧生效配置，直到显式 Reload 或独立重新启动。

## 8.7 安全、可观测与运行管理

认证沿用项目 Bearer 权限模型，模块内不额外引入 mTLS；服务端权限 storage.read/export/backup/inspect/operate/admin 按场站授权，管理接口只对受控边界开放。

凭据通过环境变量/secret 引用，不进入日志、DDL 字符串或导出；SQL 值绑定，标识符确定性白名单；导出/备份目录约束、防路径穿越；

审计高风险 KEEP 缩小操作。统计记录实际 broker 接受数、消费/确认/提交行数与点数、重复覆盖、lag、缓冲行/字节、高水位暂停时长、DDL/cache/RPC 次数、UNKNOWN/失败、写入延迟、连接/statement 数、CPU/RSS、磁盘/WAL/压缩率。不得将发送提交 Future 当 broker 确认。

容量规划：30 台、500 点、10 Hz、平均每点 4 B、Quality 每行 125 B，一个等级 300 行/s、150000 点/s、637500 B/s（不含 ts 等）。

每日约 55.08 GB，1095 日约 60.31 TB；5/10/20 倍压缩情景约 12.06/6.03/3.02 TB，不是实际压缩承诺。

三等级完整保存应分别计量原始类型/长度；额外考虑 WAL、索引、元数据、副本、备份、磁盘余量。4 个 `vgroup`、每组 256 MB、1 个副本约 1024 MB 写缓冲基线，不含数据库其他内存。用真实变化数据测压缩，不用常值虚高结果。

### 8.7.1 指标与诊断

Kafka Lag、Consumer ACK、TDengine 成功/失败行数、点/s、宽表行/s、批大小/延迟、队列水位、重试/拒绝、查询 P95/P99 和物理磁盘容量。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。

TDengine 控制库采用纳秒精度，按风场、设备、生产实例和阶段派生子表，写入时间键为该子表单写者顺序分配的归档时刻，重复时递增一纳秒，禁止替代原始时标。超级表结构如下。

```sql
CREATE STABLE control_trace (
 archived_at TIMESTAMP, source_ns BIGINT, received_ns BIGINT, seq BIGINT,
 clock_source VARCHAR(64), sync_quality VARCHAR(32), resolution_ns BIGINT,
 config_hash VARCHAR(64), cycle_id VARCHAR(128), request_id VARCHAR(128),
 command_id VARCHAR(128), trial_id VARCHAR(128), round_no INT,
 signal_id VARCHAR(128), unit VARCHAR(32), quality VARCHAR(32),
 encoded_value VARBINARY(4096), evidence_id VARCHAR(128), digest VARCHAR(64)
) TAGS (farm_id VARCHAR(128), device_id VARCHAR(128), instance_id VARCHAR(128), stage VARCHAR(32));
```

ControlRecord 同名列映射，value 以 StorageValue 确定性编码存入 `encoded_value`，digest 取完整记录 SHA-256。

按实例、序号、信号构造 `evidence_id`，单写者串行去重，同键同摘要重试返回原结果，不同摘要隔离。超时先按证据键查证再决定重试。

读取按源时刻、实例、序号稳定分页，缺时间者单列。QueryControl 合并 sample、compute、output、dispatch 五阶段，采集和反馈只在源标识确证时关联，未关联保留独立序列。禁止跨空洞插值。

QueryCoverage 按设备或单点和配置版本分段，返回实际首末时间、有效数、坏质量数、重复数、期望间隔、缺口与留存截止。

周期任务按源计划计算应有槽位，变化上报没有心跳时不推算完整率。按最早可读时间与库策略分别报告实际及计划保留。CreateExport 固化授权、范围、列、质量和版本，GetExportTask 返回状态、`artifact_id`、`size_bytes` 与 sha256，Web 再鉴权调用 ReadExport 流式下载，不外泄宿主路径。过期文件清理不影响原数据。

**跨主机导出。** ReadExport 仅接受已成功且 `integrity_verified` 的导出任务。逐项核对任务、工件、风场、授权及保留期限，拒绝任意路径和备份类型。

`artifact_path` 仅对授权本机运维可见。只读句柄固定文件身份，从偏移零连续发送，每块 1 至 1048576 字节，空文件发送零块。

取消、权限撤销或读取失败立即关闭，禁止返回成功终态。接收方必须同时验证流正常结束、偏移连续、长度与 SHA-256，一致方可发布。

重试从零开始。TC-03 使用不同主机无共享卷，注入中途断链、过期、跨场和摘要冲突。

**归档关联。** seq 与 `resolution_ns` 限有符号 64 位非负域，`round_no` 限有符号 32 位非负域，超界拒绝；

字段长度按 UTF-8 字节计，禁止截断。`item_status` 与输入等长同序，限 stored、duplicate、conflict、invalid、retryable。

EM 在 output 记录携带周期、试验、轮次、设备、请求及受理后的命令键。Commander 的 dispatch 由原请求、命令和设备关联，禁止要求 Commander 推断试验编号。

迟到记录依原键关联；用试验筛选时先查 EM 冻结的请求集合，再查对应发送和反馈，缺映射单列缺口。QueryControl 与 QueryCoverage 的 limit 为 1～500，游标绑定筛选、授权和首次读取的归档水位。

归档重启先读子表最大归档键恢复水位，未知写入先查证，禁止按当前时间另造第二条。

## 8.8 运行状态与故障恢复

<p class="table-caption">表 8-4 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 核对主题代次、分区分配、冻结任务和真实提交位置。 |
| 正常运行 | 整条解码并按事件时刻入库，仅推进已持久化的连续前缀。 |
| 依赖异常与恢复 | 写入未知时核实原键和内容，断库暂停受影响分区，健康分区继续。 |
| 过载与限流 | 限制批字节与并发，暂停拉取仍维持组心跳，禁止跳过未决位点。 |
| 停止与中断 | 停止取新批，限时收束写入和提交，未提交项留给 Kafka。 |
| 重启与重放 | 从实际提交位点恢复，同键同内容幂等，异内容隔离，迟到记录不得覆盖较新状态。 |
| 配置切换 | 撤销分区先停止该分区提交，旧代回调不得推进新代，按原任务解码。 |
| 观测与人工处置 | 逐分区报告滞后、首个缺口、冲突和冷读差异，冲突保留原件。 |
| 故障验证 | 先写新记录后插入旧记录，再制造提交前崩溃，冷读核实两条及连续位点。 |

**实现取舍。** 保留未知写入核验和连续提交，删除重复解码与依据 Sink 源 ACK 推定落库的断言，不新增回放专用写库路径。

**未决写与历史核对。** 同代主题键、消息字节摘要、分区位点和实际历史行须分层对照。来源 ACK 不能证明 TDengine 落库。重复投递同键同内容只计一次，同键异内容隔离。按真实采集时刻提供前驱、区间及尾部观测数据，空页或缺少尾部证据保持未决。

## 8.9 分区写入与确认

诊断消费在单次有界轮询内合并分区，逐条验签、核对作用域及字段，按原因计数拒收。跨子表写入按字节上限分组。所有有效项均获写入或同摘要重复回执后才能提交本批相应位点。部分写、冲突、超时及提交未知均保留重读路径。正式控制归档的确认、隔离和幂等标准不变。

## 8.10 历史批次提交与写入调度

每分区独立执行并保持位点顺序。按子表和时间组织 STMT2 批写。逐成员登记原始身份和内容摘要，同身份同内容重放可确认，异内容阻断。全体成员取得数据库确认后才可提交该消息。

仅当本轮各有效项均已存储或确认为相同重放时，一次提交各分区的下一连续位点。隔离拒绝沿用既有原因计数。冲突、未知结果、取消、撤销或提交失败不越过缺口。重入由已提交位置重放并回查。禁止并发持有同一归档写权。

宽表解析和运行记录解码以 4 ms 为主动让出的检查预算，在记录边界检查。分片不得触发提前刷写和位点确认。历史配置必须按原设备内容身份和已注册绑定验证，不能以当前配置代替。运行记录的拉取上限保持独立。共载分别记录解码、写入、提交、各分区高水位和最老欠账，停源排空与持续吞吐分别裁决。

**共载取证。** 同窗记录两路消费的分区位点、最老未提交记录的年龄、连接借用等待、查重、驱动写入和查询耗时。区分正常运行、重分配、停源与重启。异常退出保留退出码和采证方式，不能以重启追平认定此前运行正常。

同代跨批复用布局，逐成员校验身份。停机先停拉取，再收束在途写入和查询。超时仍保留原生调用及句柄所有权。调用结束前禁止归还或关闭连接，禁止重复释放资源。

## 8.11 消费轮次、物理页和位点

<p class="table-caption">表 8-5 消费轮次、物理页和位点</p>

| 通路 | 处理单位 | 位点或释放条件 |
| --- | --- | --- |
| 运行记录 | 单次拉取最多 128 条消息，同分区同任务整消息合批，每次最多 128 帧且含长度前缀不超过 256 KiB | 保留每条消息的签名、完整帧边界和原记录身份。开启落库须整批成功，关闭落库按策略计数后提交 |
| 业务宽表 | 同一待写批、同一内容身份 | 逐条验证完整绑定，刷写或分区边界后不得复用 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
A["取得分区与位点范围"] --> B["分物理页校验、查重和归档"]
 B --> C{"本轮有效项均有持久结果？"}
 C -->|否| D["保留缺口，回查或重放"]
 C -->|是| E{"消费代次仍有效？"}
 E -->|否| D
 E -->|是| F["提交各分区下一连续位点"]
 F --> G{"提交结果明确？"}
 G -->|否| D
 G -->|是| H["完成本轮"]
```

<p class="figure-caption">图 8-2 消费轮次、物理页和位点</p>

业务宽表和运行记录分别推进连续位点，不得越过未决成员。

# 9. 配置设计

## 9.1 Service 配置

Configuration.GetServiceRuntimeConfig 的 StorageRuntimeConfig 是当前配置唯一权威，含 `service`、`farms[]`、`service_parameters`、`kafka`、`devices[]`、`point_tables[]`，响应携带全局 `config_hash`。

Storage 可关联多个 Farm，没有 `task_storage`，不使用第二业务配置文件。

<p class="table-caption">表 9-1 Storage 运行 DTO 及应用范围</p>

| 字段 | 来源与功能 | 生效规则 |
|---|---|---|
| service | Service ID、运行状态和网络服务 | 必须匹配启动身份 |
| farms[] | 受权多 Farm | 防止跨 Farm 数据/Schema 混用 |
| `service_parameters` | 已定义 TDengine/Writer 参数 | 只使用正式类型化字段 |
| kafka | Sink 目标及 Broker/Topic | 安全消费和代际切换 |
| devices[] | 当前合法设备 | 历史旧设备解释仍以受管闭包为准 |
| `point_tables`[] | 当前点表 | 历史物理表保持独立 |
| `config_hash` | 全局 View 配置身份 | 仅成功生效后更新活动值 |

## 9.2 业务配置

<p class="table-caption">表 9-2 参数约束与应用</p>

| 字段 | 约束/默认 | 生效 |
|---|---|---|
| `db_precision` | 固定 us | 已有不自动改变 |
| `db_duration_days` | 正时间，30d，目标版本合法范围 | 建库；已有差异受控，不删除重建 |
| `db_keep_days` | 正时间，1095d，至少 3 倍 duration | 增大受控在线；缩小独立一次性授权 |
| `db_vgroups` | 正整数，4，比较 2/4/8 | 初建/运维，不自动重分片 |
| `db_buffer_mb` | 正整数 MB，256，比较 128/256/512 | 目标版本允许才调整 |
| `db_replica` | 1（单节点基线） | 运维管理 |
| `db_comp` | 0/1/2，2 | 受控 |
| `db_cachemodel` | none/last_row/last_value/both，none | 受控 |
| `db_wal_level` / `db_wal_fsync_period_ms` | 可靠基线 2 / 0，不自动降低 | 验证后应用 |
| `batch_max_rows` | 1–10000，1000 | 新批次生效 |
| `batch_max_bytes` | 4096–8388608，8388608 | 新批次生效 |
| `batch_wait_ms` | 0–60000，60000 | 最老缓冲等待上限 |
| `buffer_max_rows` | 100–100000，10000 | 不低于 `batch_max_rows` |
| `buffer_max_bytes` | 1–512 MiB，128 MiB | 不低于批次及 fetch/驱动余量 |
| `writer_count` | 1–32，4 | 不超过连接/SQL 并发限额；受控排空、重建 writer 池后整体激活 |
| `write_timeout_ms` | 100–120000，10000 | 不代表 I/O 终结 |
| `type_mapping` | 完整标准类型到合法无损 TDengine 类型 | 新物理指纹，旧批固定代际 |

表内数值为设计参数及初始建议，不是独立默认配置权威。字段在正式 Configuration Schema 中缺失必须报告契约 GAP，禁止读取历史 YAML 兜底。数据库参数必须回读实际 TDengine 原生属性。

## 9.3 配置模型与完整性

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["Configuration 同事务 DTO/全局 Hash"] --> B{"Farm/Kafka/Device/PointTable 全部关联合法?"}
    B -->|否| X["FAILED，保留原活动配置"]
    B -->|是| C{"Hash 未变化?"}
    C -->|是| D["UNCHANGED"]
    C -->|否| E["停止受影响写入并安全收敛原生 I/O/Offset"]
    E --> F{"所有资源可整体安全切换?"}
    F -->|否| G["FAILED/RESTART_REQUIRED，保留旧 Hash"]
    F -->|是| H["整体应用新活动 DTO/Hash"]
```

<p class="figure-caption">图 9-1 Storage 原子配置生效</p>

历史 PointTable、Schema 列/质量位序、映射与 Kafka Offset 代际由 Storage 可靠归档，不能根据当前 `config_hash` 删除旧历史。KEEP 缩短与备份恢复必须独立授权。

# 10. 测试与验收

**联合功能复验。** 同水位逐键比对 Kafka、Storage 及 TDengine。相同身份同内容的重投不得新增业务行，同键异内容须隔离，提交位点不得越过未决项。重复逻辑记录身份与重复物理行分别判定。

## 10.1 测试范围与环境

**模块独立验收（本章 TC 的默认且强制归属）**：真实 Storage 消费器、SQLite 身份账本、批写、备份/恢复、正式 RPC；

Sink 上游可用符合冻结 Kafka 有序记录/历史身份契约的生产者替身。Kafka Broker 和 TDengine 的实际消费、Offset、宽表落盘/独立读回、数据库异常与恢复应使用真实第三方服务；

Configuration 可通过符合 DTO/Hash 契约的受控配置替身驱动，Storage 自身元数据完整性不得 Mock。

**系统测试责任边界**：Sink→Kafka→Storage→TDengine 的真实双模块链路归跨模块/E2E；单模块仍必须对独立构造的合法/异常 Kafka Record 进行真实 Broker 消费、身份冲突判别、事务/备份及落盘读回验证。

**证据与门禁**：本模块 TC 覆盖第 1/2 章所列正常、边界、异常及恢复工况，按 `tests/storage_service/` 的 unit/module 范围执行；

形成 TC→pytest nodeid、Fixture/Mock 契约、真实依赖及观测证据映射。原 TC 中出现真实上下游**业务 Service** 联调步骤或端到端读回的，按本节责任划入 `tests/cross_module/` 或 `tests/e2e/`，不作为模块 PASS 的必要前置；

本模块生产逻辑、真实协议 Adapter 必测证据和资源安全判据不可裁剪。Module PASS 可进入下一模块开发，跨模块/E2E 按系统门禁单独裁决；NOT_RUN/SKIPPED/XFAIL 均不得冒充 PASS。

## 10.2 用例测试与验收

### 10.2.1 TC-01（STO-UC-01） 初始化、Schema 和历史版本

<p class="table-caption">表 10-1 STO-UC-01 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **STO-UC-01：初始化数据库、管理物理版本及配置**；UR-01、UR-02、UR-05 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Storage 独立进程、Kafka、TDengine、Configuration、正式 gRPC 和可信样本源 |
| 前置条件 | 已确定授权 Farm、完整设备/点表闭包、精确原始记录、活动 `config_hash` 与真实资源/权限 |
| 工况与输入 | 空授权 Farm、首次写入、设备新增、PointTable 模型变化、同/异 Hash、无效跨 Farm/Schema、重启和恢复；第1章原始需求异常与第2章业务场景 的正常、边界、异常、恢复全覆盖 |
| 执行与观测 | 从正式 Configuration DTO 加载，同一快照 Hash；真实 TDengine 建库、首个 Schema/子表、元数据归档及旧版本查验；执行显式 Reload |
| 验收判据 | 不预建无关表；同 Hash 不重建；新物理语义新指纹/子表，历史闭包不可覆盖，失败旧活动配置和已写记录不变；任何确定失败和 UNKNOWN 必须区别且保留原始确认责任 |
| 证据与结果 | 外部源记录、真实 Kafka Offset/Ack、TDengine 原生 SQL 与 Storage RPC、Hash、源码 SHA、故障/恢复时标；**`NOT_RUN`** |

### 10.2.2 TC-02（STO-UC-02） 可靠批写和恢复

<p class="table-caption">表 10-2 STO-UC-02 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **STO-UC-02：完整消费并可靠持久化设备宽表记录**；UR-02、UR-03 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Storage 独立进程、Kafka、TDengine、Configuration、正式 gRPC 和可信样本源 |
| 前置条件 | 已确定授权 Farm、完整设备/点表闭包、精确原始记录、活动 `config_hash` 与真实资源/权限 |
| 工况与输入 | Kafka 完整设备记录 RAW/PROTOCOL/BUSINESS、质量 NULL、相同时间覆盖、重复 offset、ACK 未知、分区阻塞、重平衡及崩溃；第1章原始需求异常与第2章业务场景 的正常、边界、异常、恢复全覆盖 |
| 执行与观测 | 真实 Sink Kafka→Storage→TDengine，以预期源记录与 TDengine SQL/Storage RPC 逐列、逐质量、逐时标对账；注入 TDengine 失联和 commit 丢失 |
| 验收判据 | 完整行不能拆成会相互覆盖的批次；确认/连续 Offset 不越过 UNKNOWN；失败保留待重放；RAW 不伪造源载荷，不跨等级和历史指纹混写；任何确定失败和 UNKNOWN 必须区别且保留原始确认责任 |
| 证据与结果 | 外部源记录、真实 Kafka Offset/Ack、TDengine 原生 SQL 与 Storage RPC、Hash、源码 SHA、故障/恢复时标；**`NOT_RUN`** |

### 10.2.3 TC-03（STO-UC-03） 历史查询、聚合、导出

<p class="table-caption">表 10-3 STO-UC-03 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **STO-UC-03：查询、聚合及导出真实历史数据**；UR-04、UR-02 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Storage 独立进程、Kafka、TDengine、Configuration、正式 gRPC 和可信样本源 |
| 前置条件 | 已确定授权 Farm、完整设备/点表闭包、精确原始记录、活动 `config_hash` 与真实资源/权限 |
| 工况与输入 | 完整 Schema 分组、半开时间区间、质量筛选、分页游标和初始边界、COUNT/MIN/MAX/AVG、NULL、整数边界、流式 CSV/JSON、备份/恢复；第1章原始需求异常与第2章业务场景 的正常、边界、异常、恢复全覆盖 |
| 执行与观测 | 以独立 SQL 查询和外部导出文件对账 gRPC 十三项专属接口；确认权限、数据大小/时限和对象生命周期 |
| 验收判据 | 原始历史版本身份、类型、质量和时间均不被最新配置覆盖；无样本不伪造零；导出受理与文件完成独立判定；任何确定失败和 UNKNOWN 必须区别且保留原始确认责任 |
| 证据与结果 | 外部源记录、真实 Kafka Offset/Ack、TDengine 原生 SQL 与 Storage RPC、Hash、源码 SHA、故障/恢复时标；**`NOT_RUN`** |

### 10.2.4 TC-04（STO-UC-04） 配置、观测、容量与备份

<p class="table-caption">表 10-4 STO-UC-04 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **STO-UC-04：故障恢复、管理与容量验收**；UR-03、UR-05、UR-06 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Storage 独立进程、Kafka、TDengine、Configuration、正式 gRPC 和可信样本源 |
| 前置条件 | 已确定授权 Farm、完整设备/点表闭包、精确原始记录、活动 `config_hash` 与真实资源/权限 |
| 工况与输入 | Common 九项含 Watch、Schema 与 Kafka 隔离恢复、30 台 $\times$ 500 点 $\times$ 10 Hz、持续 600s、100/300 台探索、崩溃重启；第1章原始需求异常与第2章业务场景 的正常、边界、异常、恢复全覆盖 |
| 执行与观测 | 独立运行真实 Kafka、TDengine 3.3.6.13 和 Storage，监测 offset/lag、批次 P95/P99、资源、可靠消费；Watch 注入 Gap/取消/权限撤销 |
| 验收判据 | 30 台目标按稳定窗口和最终回读共同判定；超载和未验证设备数不冒充 PASS；Watch 不触发查询写入，UNKNOWN 持久隔离，性能及故障证据可复核；任何确定失败和 UNKNOWN 必须区别且保留原始确认责任 |
| 证据与结果 | 外部源记录、真实 Kafka Offset/Ack、TDengine 原生 SQL 与 Storage RPC、Hash、源码 SHA、故障/恢复时标；**`NOT_RUN`** |

**评价复盘的可用范围验收。** 使用独立消费组并在历史窗口内切换点表版本。跨页核验设备、等级、版本及质量。清理部分历史后，验证原始区间不足仍能读取 EE 摘要，没有发生任何回写或隐式补样。

## 10.3 非功能验收与能力探索

以 P3（30 台 $\times$ 500 点 $\times$ 10 Hz，单等级 300 行/s）为目标工况，至少 600s 重复测量稳定窗口；区分 RAW/PROTOCOL/BUSINESS 三等级独立与并发实测，不以 100/300 台扩展试验自动阻断 P3。

测稳态持续落库、Kafka lag/内存缓冲斜率、最终回读、错误和未完成排空、P95/P99、RSS/CPU、磁盘压缩和 WAL 容量。

已有安全、数据和 offset 门禁不因性能目标降低；没有可信阈值按实际稳定上限及首次失败边界报告。

<p class="table-caption">表 10-5 业务用例及测试用例追溯与验收条件</p>

| SC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| STO-SC-001 | STO-TC-001-01 | Kafka 消费及验证 | 有效/无效批次与设备映射 | 从 Kafka 接收不同设备和质量组合的合法/非法宽表行 | 无注册 pin、坏 dtype/point_id 时不得写入或错误 ACK | 非法数据拒绝原因、offset 与库中物理行一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-SC-002 | STO-TC-002-01 | 宽表 Schema 创建和演进 | 新增设备、点表变化 | 冷启动/新增设备/切换点表并重 pin，再读取历史和新版本 | 不能把旧版本重解释成新 schema 或丢失历史 pin | supertable/subtable、`device_config_id` 和历史读回精确对应 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-SC-003 | STO-TC-003-01 | TDengine 混合批写 | 多设备批次及故障 | 对多个设备交错生成批次，模拟 TDengine stmt2 部分失败 | 未持久成功的批次不得 Kafka ACK，失败恢复无坏重复 | 物理写入行/点数、Kafka offset 与重放边界一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-SC-004 | STO-TC-004-01 | 历史查询、分页和导出 | 时间/设备/质量过滤 | 执行分页历史查询、导出，并跨多个设备/质量条件读回 | 非法页 token、超大窗口、坏质量过滤必须拒绝 | 独立 SQL 与 gRPC 全部分页/导出结果一一对应 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-SC-005 | STO-TC-005-01 | 聚合与质量 | 四质量状态、NULL、64 位边界 | 对四质量状态、NULL、64 位极值运行聚合 | 非法 AVG 精度、非数值聚合不能默默截断 | COUNT/MIN/MAX/AVG 与独立高精度参考一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-SC-006 | STO-TC-006-01 | 重放与读取可见性 | 乱序、重复、快照重建；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 制造 Kafka 乱序重放、重复批次和备份恢复；记录注入、检测、恢复起止时间及故障前中后数据 | 不能读取过时 snapshot 或重复覆盖另一配置版本历史 | 任一记录在同 device/config/time 维度结果稳定；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| STO-SC-007 | STO-TC-007-01 | 容量与恢复 | 30 台 $\times$ 500 点 $\times$ 10Hz，断链/重启；记录总测量时间、稳态采样窗口和并发数 | 30 $\times$ 500 $\times$ 10 Hz 及扩展工况测写入与 Kafka/TDengine 故障恢复；预热后计算吞吐均值、P50/P95/P99、CPU/RSS 分布及资源峰值 | 不能提前 ACK、丢已接受消息或让 backlog 无限无告警增长 | 测得吞吐、时延、资源、积压曲线且无可靠消息完整性违例；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`performance` | 待真实收集和断言核验 |
| STO-SC-008 | STO-TC-008-01 | 单实例多 Farm | 同实例多个已启用场站、交叉身份 | 读取多个 Farm 的存储 DTO 并写入 | 不得跨场站绑定数据或错误复用表 | 分区/表/读回 `farm_id` 精确隔离；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-SC-009 | STO-TC-009-01 | Reload 与重启要求 | 在线可改/结构不可热改配置 | 发起 ReloadConfig | 不可热改配置明确 `RESTART_REQUIRED` | 已生效全局 `config_hash` 与实际运行资源一致；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| STO-SC-010 | STO-TC-010-01 | 分区撤销与 Fencing | 再平衡、旧 owner ACK 和重放；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 撤销 Kafka partition 并切换 owner；记录注入、检测、恢复起止时间及故障前中后数据 | 旧 owner 禁止继续确认或写入 | offset 与物理行数据连续且无错误重复；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| STO-SC-011 | STO-TC-011-01 | 历史查询性能测量 | 多个 Farm 与大查询窗口；记录总测量时间、稳态采样窗口和并发数 | 运行分页、导出、聚合的实测曲线；预热后计算吞吐均值、P50/P95/P99、CPU/RSS 分布及资源峰值 | 超时与取消不得无限占用连接 | 记录响应分布、资源和结果完整性；用独立观测校验业务终局；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`performance` | 待真实收集和断言核验 |

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-6 原始 UR、UC、SC、TC 双向追溯</p>

| UC | UR | SC | TC |
|---|---|---|---|
| STO-UC-01 | UR-01、UR-02、UR-05 | STO-SC-002、STO-SC-008、STO-SC-009 | STO-TC-002-01、STO-TC-008-01、STO-TC-009-01 |
| STO-UC-02 | UR-02、UR-03 | STO-SC-001、STO-SC-003、STO-SC-006、STO-SC-010 | STO-TC-001-01、STO-TC-003-01、STO-TC-006-01、STO-TC-010-01 |
| STO-UC-03 | UR-02、UR-04 | STO-SC-004、STO-SC-005、STO-SC-011 | STO-TC-004-01、STO-TC-005-01、STO-TC-011-01 |
| STO-UC-04 | UR-03、UR-05、UR-06 | STO-SC-007、STO-SC-008、STO-SC-009、STO-SC-010 | STO-TC-007-01、STO-TC-008-01、STO-TC-009-01、STO-TC-010-01 |

TC-01、TC-02、TC-03、TC-04 分别执行 STO-UC-01 至 STO-UC-04 行内全部场景测试。TC-02 另验证同键异值隔离、确认丢失与重复回读，TC-03 核对五阶段原始时标、历史缺口、设备和测点留存、下载过期及越权拒绝。

STO-UR01-E01、STO-UR01-E02 由 STO-UC-01 的 TC-01 逐项注入并恢复，核验建库隔离和重启复核。

STO-UR02-E01、STO-UR02-E02 由 STO-UC-01 的 TC-01 逐项注入并恢复，核验字段拒绝及版本隔离。

STO-UR03-E01、STO-UR03-E02 由 STO-UC-02 的 TC-02 逐项注入并恢复，核验未决写入和连续位点。

STO-UR04-E01、STO-UR04-E02 由 STO-UC-03 的 TC-03 逐项注入并恢复，核验越权拒绝与不完整导出。

STO-UR05-E01、STO-UR05-E02 由 STO-UC-04 的 TC-04 逐项注入并恢复，核验备份隔离和配置回退。

STO-UR06-E01、STO-UR06-E02 由 STO-UC-04 的 TC-04 逐项注入并恢复，核验积压恢复与真实容量上界。

## 10.5 验收结果与证据要求

按 UC 的正常、边界、异常及恢复工况分别记录 PASS/FAIL/BLOCKED/NOT_RUN。宽表行数、Quality/RAW、时间、物理 Schema、Kafka 连续 ACK 和历史聚合均独立核验。§10.6 的 F/TD/P 验收细目按独立真实运行证据裁决，历史审计报告不能替代当前验收证据。

独立裁决按[总体设计](wind-hub_总体逻辑架构设计.md)第 6 章和[系统验收设计](wind-hub_系统集成与生产验收测试设计.md)第 6、16 章执行。

## 10.6 宽表功能、TDengine 与容量测试细目

本节 F/TD/P 细目凡验证真实 Storage 自身 Kafka/TDengine Adapter、宽表、身份围栏、备份、性能、故障恢复者均属模块验收；

涉及 Sink/Collector 等其他真实业务模块共同运行的额外链路观察归跨模块/E2E，不能用系统场景缺失阻断本模块，但不得删减 Storage 自身数据安全与持久化判据。

### 10.6.1 功能、可靠性及配置

<p class="table-caption">表 10-7 功能验收矩阵</p>

| ID | 独立可复核预期 |
|---|---|
| F01 | 空库启动建立授权场站 DB，回读参数一致；不预建表 |
| F02–F05 | 首批、新设备、点表变更、退役任务重放：实际表族、列名、行值、TAG 与预期一致 |
| F06–F07 | 未知设备主动 RPC、精确历史闭包；不存在/冲突不提交 |
| F08–F11 | 三等级独立；全类型边界、RAW 字节、NULL 与质量位图独立读回 |
| F12–F13 | 同键重放无新增行，异内容后到覆盖，NULL 覆盖，顺序不倒置 |
| F14–F15 | 真实 Kafka rebalance、commit ACK 丢失、TDengine 部分成功/UNKNOWN、进程/DB 崩溃，恢复最终数据一致 |
| F16 | 已生效全局 `config_hash`、整体原子切换、失败保留旧活动配置及在途代际 |
| F17 | 宽表查询、分页、质量筛选、聚合、流式导出、备份恢复及权限 |
| F18–F19 | 原生参数回读、保留缩小授权、重启核验映射 |
| F20 | 有界缓冲、背压、低负载等待、关闭冲刷、RSS 无持续增长 |
| F21 | 类型映射变更新物理指纹；旧数据/重放按原边界 |
| F22 | 配置清理后全部有效闭包、历史解析及测试引用完整 |

### 10.6.2 TDengine 专项

<p class="table-caption">表 10-8 技术验证与性能试验</p>

| ID | 验证 |
|---|---|
| TD01 | 真实 500 点宽表裸写入，与 taosBenchmark 相互校验 |
| TD02 | STMT2 单表/多表列式绑定对比 |
| TD03 | Statement prepare/复用与连接失效重建 |
| TD04 | VGROUPS 2/4/8，同可靠性配置及资源预算 |
| TD05 | BUFFER 128/256/512 MB 对比 |
| TD06 | 行/字节/时间阈值及写入并行度 |
| TD07 | WAL 同步确认、断电/进程/数据库重启、UNKNOWN 隔离 |
| TD08 | 全列同 ts 覆盖、NULL 真实覆盖、同键顺序 |
| TD09 | 真实变化数据压缩率及磁盘需求 |
| TD10 | 写入与历史查询并发 |
| TD11 | 500 点三等级列数、声明行宽、RAW/Quality VARBINARY、类型边界 |
| TD12 | 数据库参数支持范围、实际 DDL 与回读 |

优先做结构性优化；对额外调优，只有可重复显著收益（建议至少 20% 吞吐或同吞吐显著资源下降且可靠性不退化）才纳入正式基线。不得关闭 WAL 获取虚假收益。

### 10.6.3 单实例容量

<p class="table-caption">表 10-9 单等级负载</p>

| 工况 | 设备 | 点/设备 | Hz | 点/s | 行/s |
|---|---:|---:|---:|---:|---:|
| P1 | 10 | 500 | 10 | 50000 | 100 |
| P2 | 12 | 500 | 10 | 60000 | 120 |
| P3 | 30 | 500 | 10 | 150000 | 300 |

逐阶段测裸库、Kafka→Storage、Sink→Kafka、完整 Collector→Sink→Storage；每工况至少 60s，最高满足工况持续至少 600s。

真实设备配置、不同测点、真实变化值，不以重复同一测点冒充 500 点。独立预期集合按场站/设备/Schema/ts/等级和最终 offset 内容核对实际 SQL、RPC 结果，逐值及质量核验，RAW 对照真实载荷。

稳定计量窗口实际发布速率至少目标 100%，确认/最终落库不得缺行或错值，稳定期 lag 不持续增长；报告吞吐、p50/p95/p99、资源、批次大小与实际压缩。

三等级同时运行单列报各级实际负载，不混淆点数、逻辑行、Kafka Record 与物理 builder。P3 为目标，不能未经授权降额认定生产 READY。仅单实例，不开展多实例容量测试。

**持续容量与收尾时延分离：**单实例正式设计目标为 P3（30 台 $\times$ 500 点 $\times$ 10 Hz，300 行/s）；100/300 台作为扩展压力及容量边界评估，不自动作为 P3 合格性的阻断条件。

持续容量按发布阶段稳定窗口（取发布时长的 10%～90%）内持久化行数增量除以窗口时长计算；同时检查发布速率、Kafka partition lag 与 Storage buffer 是否持续增长、UNKNOWN/Schema 冲突、最终数据完整性。

60 s 用例为初筛，稳态持久化速率门槛为目标的 95%，lag 与缓冲增长斜率各不得高于目标速率的 2%；这些阈值为当前测试判定容差，不代表允许长期持续积压。

最终生产资格仍需至少 600 s 的相同工况及无持续积压证据，且不允许以尾部排空掩盖稳态不足。发布结束后至完整持久化/回读结束的排空时间单独记录并用于停止、恢复及维护评估，**不得纳入连续运行吞吐率分母**。

## 10.7 分区核账与快照

沿用诊断消息逐项校验和连续位点提交规则。每个分区记录处理范围、提交位置、可见高水位和积压，区分写入耗时和提交耗时。核账按主题、分区、位点及证据身份输出缺口区间和阶段，区分连续尾段与中间缺口。时点导出固定边界，按子表及归档时间有界翻页，禁止将截断文件视作完整快照。未核实消费位点与写入证据前不得将差集直接判为丢失。

## 10.8 恢复核验

**恢复核验。** 独立保存查询时间、分区可见位置、提交前缀和目标时间水位。按原配置、设备、等级、任务、记录身份与载荷摘要核对，同键异内容不得覆盖。冷读必须在同一观察截止对照物理行、质量及所需列值。仅元数据命中不能证明全部数据正确。
