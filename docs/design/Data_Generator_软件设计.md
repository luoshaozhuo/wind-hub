<h1 class="title">Data Generator 软件设计</h1>

<p class="subtitle">20270101 · Data Generator 软件设计</p>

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
    - 1.1.1 UR-01 模拟数据生成
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 历史数据重放
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 虚拟设备数据输出
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 gRPC 接口实现
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 UR-05 配置获取与显式 Reload
      - 1.1.5.1 基本信息与触发方式
      - 1.1.5.2 业务流程
      - 1.1.5.3 业务规则
      - 1.1.5.4 关键约束
      - 1.1.5.5 可配置参数
      - 1.1.5.6 异常及处理
    - 1.1.6 UR-06 模块生命周期与故障恢复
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
    - 2.2.1 DG-UC-01 持续生成并发布仿真设备数据
      - 2.2.1.1 DG-SC-001 模拟数据生成并输出
      - 2.2.1.2 DG-SC-003 确认虚拟设备数据可在 Gateway 使用
    - 2.2.2 DG-UC-02 根据历史数据回放并输出设备记录
      - 2.2.2.1 DG-SC-002 按历史记录重放数据
    - 2.2.3 DG-UC-03 应用配置、维护生成任务及恢复生命周期
      - 2.2.3.1 DG-SC-004 获取当前配置并安全 Reload
      - 2.2.3.2 DG-SC-008 启动、关闭及故障后恢复服务
    - 2.2.4 DG-UC-04 诊断并监视仿真运行状态
      - 2.2.4.1 DG-SC-005 诊断来源到 Gateway 的数据通路
      - 2.2.4.2 DG-SC-006 查看运行指标并识别异常
      - 2.2.4.3 DG-SC-007 通过服务接口查询和控制已配置业务
  - 2.3 关键业务交互
  - 2.4 用例覆盖检查
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
  - 3.2 领域数据模型
    - 3.2.1 组件与模型数据责任
    - 3.2.2 统一领域契约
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
  - 4.6 模型执行与调度
  - 4.7 模拟设备发送任务的生命周期
  - 4.8 模型推进和遥测交付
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
    - 7.2.1 请求/响应与副作用
  - 7.3 公共接口实现和错误映射
  - 7.4 关键接口时序
    - 7.4.1 Gateway G2 测量注入与租约
      - 7.4.1.1 `UpdateVariables` 请求、响应与一对多语义
      - 7.4.1.2 跨实例目标所有权与租约契约
    - 7.4.2 接口期限、身份与安全
    - 7.4.3 Commander→G2→DG 控制输入与完成证据
    - 7.4.4 部署端点和数据责任
  - 7.5 模型运行记录
- 8. 专题技术设计
  - 8.1 随机数据模型
  - 8.2 简单物理模型（`physical`）
  - 8.3 历史数据重放
  - 8.4 统一数据源与扩展
  - 8.5 数据生成模型：随机生成与固定简单物理模型
    - 8.5.1 模型边界、设备与数据契约
    - 8.5.2 符号、单位与数值约定
      - 8.5.2.1 通用数值算子
    - 8.5.3 运行框架与通用随机模型
      - 8.5.3.1 仿真时步与数据流
      - 8.5.3.2 通用随机规则契约
    - 8.5.4 外部气象条件
      - 8.5.4.1 风速的时间变化
      - 8.5.4.2 光照的昼夜与遮云变化
      - 8.5.4.3 环境气温的日变化
      - 8.5.4.4 气象参数、初值与边界
    - 8.5.5 风机固定物理模型
      - 8.5.5.1 气动功率、偏航和变桨
      - 8.5.5.2 传动链、转矩与能量守恒
      - 8.5.5.3 无功、温度和保护
      - 8.5.5.4 最优转速、恒功率及限功率控制
    - 8.5.6 光伏固定物理模型
    - 8.5.7 储能固定物理模型
      - 8.5.7.1 储能目标 SOC 控制与 PCS 无功能力
    - 8.5.8 电网固定物理模型
    - 8.5.9 电厂控制（PPC）固定物理模型
    - 8.5.10 模型输入和状态生效规则
    - 8.5.11 控制接口与配置的权威出处
    - 8.5.12 物理模型编码不变量
    - 8.5.13 模型边界和参数实例
  - 8.6 气象、配置参数与 Modbus 点表的独立契约
    - 8.6.1 外部气象条件（独立于设备 PointTable）
    - 8.6.2 设备型号物理参数（不属于共享模板或 Modbus PointTable）
      - 8.6.2.1 风机物理参数
      - 8.6.2.2 光伏物理参数
      - 8.6.2.3 储能物理参数
      - 8.6.2.4 电网与 PPC 参数
      - 8.6.2.5 Modbus PointTable 通用地址与编码规则
    - 8.6.3 风机 Modbus 点表（32 项）
    - 8.6.4 光伏 Modbus 点表（16 项）
    - 8.6.5 储能 Modbus 点表（20 项）
    - 8.6.6 电网 Modbus 点表（15 项）
    - 8.6.7 PPC Modbus 点表（20 项）
    - 8.6.8 点表落盘与输入边界验收
  - 8.7 任务数据及目标变量映射
    - 8.7.1 场景身份与配置关联
    - 8.7.2 Task 和数据/控制处理
  - 8.8 安全、诊断、Metrics 与运行技术契约
    - 8.8.1 诊断的层级与真实边界
    - 8.8.2 Metrics 数据定义
      - 8.8.2.1 高负载指标及诊断边界
    - 8.8.3 安全与故障隔离
    - 8.8.4 故障与运行状态约束
  - 8.9 运行状态与故障恢复
  - 8.10 场站计划与外生输入
  - 8.11 正常输出与模型证据
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01 持续生成并发布仿真设备数据
    - 10.2.2 TC-02 根据历史数据回放并输出设备记录
    - 10.2.3 TC-03 应用配置、维护生成任务及恢复生命周期
    - 10.2.4 TC-04 诊断并监视仿真运行状态
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求
  - 10.6 多协议场站与功率验证

# 1. 软件需求

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

三协议机组的发电机转速取传动链模型输出，统一以 rad/s 进入业务层。IEC104 使用独立遥测地址，ADS 使用独立符号。仿真注入频率阶跃、斜坡和恢复段，分别记录原始频率、滤波值和变化率。

恒功率及限功率模式下以额定转速、桨距、转矩上限和可用动能约束机组出力。不得将设定值直接写作实测功率。恒风单机、恒风三机、湍流三机按相同初始状态逐级对照，记录气动功率、转矩、转速、桨距和电功率。

## 1.1 原始需求

<p class="table-caption">表 1-1 Data Generator 业务需求总表</p>

| 编号 | 业务需求 | 业务目标 | 触发方式 |
|---|---|---|---|
| UR-01 | 模拟数据生成 | 根据场景以随机模型或简单物理模型生成符合点表的值。 | API：StartGeneration 启动指定场景；周期：运行实例每次生成周期；生命周期：显式停止时结束。 |
| UR-02 | 历史数据重放 | 按历史时间顺序和配置倍率重新输出设备测点值。 | API：StartGeneration 绑定重放场景；周期：按历史时间差及倍率调度；状态：源读取或输出故障触发失败处理。 |
| UR-03 | 虚拟设备数据输出 | 将模拟或重放结果经 Gateway 的正式 gRPC 接口更新虚拟变量。 | 周期：模拟/重放产生数据后；状态：Gateway 响应、故障或恢复。 |
| UR-04 | gRPC 接口实现 | 通过公开 Proto 提供 Data Generator 的管理、查询、配置、诊断和监控接口。 | API：收到 gRPC 请求；生命周期：服务启动及关闭时暴露/撤销服务能力。 |
| UR-05 | 配置获取与安全 Reload | 冷启动读取 Configuration 当前结构化配置；CLI 显式 Reload，校验运行中模型、点表、目标映射和租约并报告实际生效结果 | 启动或 CLI ReloadConfig；不使用旧快照和发布接口 |
| UR-06 | 服务进程生命周期与故障恢复 | 等待配置、Generation 运行及安全关闭 | Lifecycle、State |

### 1.1.1 UR-01 模拟数据生成

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-2 UR-01 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 授权 CLI/管理客户端；周期触发时不适用（自动触发） |
| 触发方式（Trigger） | API：`StartGeneration` 启动指定场景；周期：运行实例每次生成周期；生命周期：显式停止时结束。 |
| 输入（Input） | 已生效场景、设备与测点、模型参数、周期、随机种子与静态输入 |
| 反馈（Response） | 启动受理、生成实例状态、生成数量与错误（通过查询和指标获取） |
| 目标方（Destination） | 统一数据输出流程（内部），外部目标由 UR-03 规定 |
| 业务输出（Output） | 设备/测点标识、值、生成周期标识与内部采样时间 |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["StartGeneration 受理并绑定场景版本"] --> B{"模型、测点及输入有效?"}
 B -->|否| X["拒绝启动并返回原因"]
 B -->|是| C["按生成周期取得输入与时间基准"]
 C --> D{"模型类别"}
 D -->|随机| E["按分布、取值约束和种子生成"]
 D -->|physical| F["按物理关系与必要的状态更新计算"]
 E --> G{"本周期结果完整合法?"}
 F --> G
 G -->|否| H["报告受影响实例故障，不输出不完整周期"]
 G -->|是| I["将本周期结果交给 UR-03"]
 I --> J{"仍处于运行状态?"}
 J -->|是| C
 J -->|否| K["结束生成"]
```

<p class="figure-caption">图 1-1 UR-01 模拟数据生成业务活动图</p>

#### 1.1.1.3 业务规则

**业务边界：** 通过 `task_data_generator` 表驱动风机、光伏、储能、电网与站控场景，产生实时模型数据并接收经 G2 写入的仿真 INPUT。

**业务约束：** 风资源/辐照/温度等环境源、确定性物理模型步进、固定随机种子与 CSV 回放、Gateway UpdateVariables 测量注入、请求级控制执行、外部数据回放。

<p class="table-caption">表 1-3 UR-01 业务规则</p>

| 主题 | 规范性规则 |
|---|---|
| 模型和数据范围 | 仅有 random、physical 两类生成模型；physical 内含代数关系、查表、动态方程及状态机，涵盖风机、光伏、储能、电网和 PPC。CSV 重放为独立来源。 |
| 随机模型 | 对每个生成实例按场景版本及确定的随机种子初始化独立 PRNG；同一算法、种子、配置与调用次序得到相同序列。离散均匀整数、连续均匀实数及正态分布是否允许由已生效的模型类型明确选择；不得将取整或裁剪默认为所有分布共有行为。 |
| 简单物理模型 | 按第 10.5 节规范执行代数、查表与有需要的状态积分；变量角色、初值、输入权限、约束及失败行为均须明确。不得把计算方法另定义为模型类别。 |
| 样本合法性 | 每个目标点的计算结果须按点表类型、上下界和有限数检查；NaN/Infinity、非法枚举和超界值判为生成失败，不进入输出。 |
| 周期规则 | 一个生成实例在周期边界只生成一个逻辑样本批；同一周期禁止重入。错过的周期按进程视图跳期规则处理，不能同时运行重叠计算。 |

#### 1.1.1.4 关键约束

<p class="table-caption">表 1-4 UR-01 关键约束</p>

| 类别 | 可核验约束 |
|---|---|
| 调度可靠性 | 单实例生成不可重入；每周期有限时长计算；超期按照第 4 章有界调度与跳期，记录对应错误。 |
| 合法数据 | 所有输出必须通过点表类型、有限数及范围校验；零个有效点不得作为正常成功批。 |
| 复现验收 | 同一种子/配置/输入与调用顺序重放生成序列，逐个值一致；更换种子应允许不同结果。 |

#### 1.1.1.5 可配置参数

仿真模型、采样周期、随机种子、设备数量、变量与模型状态来自当前 Configuration 的类型化配置。不得引入本地第二配置权威。

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-5 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处理及输出 | 恢复条件 | 关联用例 |
|---|---|---|---|---|---|
| DG-UR01-E01 | 输入及依赖 | 模型参数缺失或数值不合法 | 拒绝生成，报告模型配置错误 | 修复并安全应用配置 | `DG-SC-001-E01` |
| DG-UR01-E02 | 运行及可靠性 | 模型状态或时间轴断裂 | 标记异常，禁止将伪造样本宣称有效 | 模型复位及源时标重新验证 | `DG-SC-001-E02` |

### 1.1.2 UR-02 历史数据重放

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-6 UR-02 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 授权 CLI/管理客户端；持续重放无外部逐条请求方 |
| 触发方式（Trigger） | API：`StartGeneration` 绑定重放场景；周期：按历史时间差及倍率调度；状态：源读取或输出故障触发失败处理。 |
| 输入（Input） | CSV 历史数据文件、设备/测点映射、时间范围、倍率、绑定版本与起始位置 |
| 反馈（Response） | 重放受理、已处理进度、结束状态、异常及指标 |
| 目标方（Destination） | 统一数据输出流程（内部），外部目标由 UR-03 规定 |
| 业务输出（Output） | 历史值及其内部来源时间信息，按顺序送往 UR-03 |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["启动重放并绑定场<br/>景版本"] --> B{"历史源、范围、<br/>格式及映射有效?"}
 B -->|否| X["拒绝或返回空记录<br/>原因"]
 B -->|是| C["按历史时间与稳定<br/>同时间排序读取"]
 C --> D{"存在下一条记录?"}
 D -->|否| END["到达末端并完成"]
 D -->|是| E["按倍率调度当前记录"]
 E --> F{"值、目标映射与运<br/>行状态有效?"}
 F -->|否| FAIL["报告故障或明确停止"]
 F -->|是| G["交由 UR-03<br/>输出并核对处理结果"]
 G --> H{"可继续且未停止?"}
 H -->|是| C
 H -->|否| FAIL
```

<p class="figure-caption">图 1-2 UR-02 历史数据重放业务活动图</p>

#### 1.1.2.3 业务规则

首条有效历史记录的原始时间为 $t_0$（秒），第 $i$ 条记录时间为 $t_i$（秒），启动重放时的单调时刻为 $T_0$（秒），倍率 $r$ 为无量纲正数，第 $i$ 条计划发送时刻 $T_i$（秒）：

$$
T_i=T_0+\frac{t_i-t_0}{r}
$$

<p class="formula-caption">式（1-1）重放时间轴</p>

当多条记录的 $t_i$ 相等时，按文件行顺序稳定发送。$r=0$、负值或非有限值应在启动时拒绝。

<p class="table-caption">表 1-7 UR-02 业务规则</p>

| 主题 | 规范性规则 |
|---|---|
| 数据源 | 仅支持 CSV；每条记录至少能解析时间戳、设备 ID、测点 ID 和受约束的值；列名、时间格式及类型转换以第 8 章为唯一规范。 |
| 排序与重复 | 记录按历史时间戳升序，同时间戳按源文件原始行序稳定排序；重复行不自动去重。非法时间、缺失字段和不支持的类型是错误记录而非生成随机替代值。 |
| 重放调度 | 设首条有效历史时间为 $t_0$，其计划输出时刻为单调时钟 $T_0$，第 $i$ 条时间为 $t_i$，倍率 $r>0$，则按下式计划输出。历史值和时间戳不随倍率改变。 |
| 进度判定 | 已读记录数、已交付输出流程记录数、目标已确认变量更新次数分别统计；一条记录映射到多个目标时，不能把任一目标成功计作全部成功。 |
| 结束规则 | 抵达配置范围尾端后结束，不自动循环。空结果、数据损坏、输入中断明确结束或失败；停止与恢复按第 4 章定义，不虚构续播保证。 |

#### 1.1.2.4 关键约束

<p class="table-caption">表 1-8 UR-02 关键约束</p>

| 类别 | 可核验约束 |
|---|---|
| 资源边界 | CSV 分批读取、调度缓冲和在途请求须有显式容量；发生背压按第 6/10 章统一规则，不能无界缓存。 |
| 失败隔离 | 非法行须保留错误位置和分类，且不得静默替换、跳过或冒充成功。 |
| 时间精度 | 历史调度以单调时钟计算等待；等待误差、倍率合法范围与可接受偏差依第 8 章配置和测试基准。 |

#### 1.1.2.5 可配置参数

重放数据路径、速率、时间窗口、循环策略和设备映射来自已生效配置；起止时间及操作请求参数不等于业务持久配置。

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-9 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处理及输出 | 恢复条件 | 关联用例 |
|---|---|---|---|---|---|
| DG-UR02-E01 | 输入及依赖 | 重放文件或设备映射缺失 | 拒绝开始，不能跳过未知样本伪报完成 | 恢复完整记录和映射 | `DG-SC-002-E01` |
| DG-UR02-E02 | 运行及可靠性 | 时间戳回退或速率超限 | 报告拒绝或显式调整后的结果，不污染当前输出 | 重新建立合法时间序列 | `DG-SC-002-E02` |

### 1.1.3 UR-03 虚拟设备数据输出

**停止约束。** 停止模型，撤销待发快照，收束在途操作，确认租约释放或保持隔离。不得恢复上一轮计算。

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-10 UR-03 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 不适用（由 UR-01/02 自动触发） |
| 触发方式（Trigger） | 周期：模拟或重放产生数据；状态：目标 Gateway 故障、恢复或请求完成 |
| 输入（Input） | 不可变数据批、一个 Scenario 对应的多个 Gateway 目标及各自的多重变量映射 |
| 反馈（Response） | 按目标 Gateway、目标变量报告明确成功、明确失败或结果未知，并聚合实例输出状态与指标 |
| 目标方（Destination） | 一个或多个 Industrial Gateway；单个源点可映射多个 Gateway/变量 |
| 业务输出（Output） | 按 `gateway_id` 分组，分别调用 `IndustrialGatewayService.UpdateVariables` |

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["模拟或历史重放产生不可变数据批"] --> B["按输出映射展开为多个目标变量"]
 B --> C{"目标键无重复、类型兼容且占用权有效?"}
 C -->|否| X["仅拒绝非法目标并记录原因"]
 C -->|是| D["按 gateway_id 分组及有界分批"]
 D --> E["分别调用各 Gateway.UpdateVariables"]
 E --> F{"每个 Gateway 的结果"}
 F -->|逐项成功| G["记录该目标点已确认成功"]
 F -->|逐项失败| H["只标记相应目标点失败"]
 F -->|RPC 超时或断开| I["标记该 Gateway 结果未知并保留 I/O 所有权"]
 X --> J["按目标汇总 PARTIAL/FAILED/UNKNOWN 等交付情况"]
 G --> J
 H --> J
 I --> J
 J --> K["其他 Gateway 不受单目标失败牵连"]
```

<p class="figure-caption">图 1-3 UR-03 一对多虚拟设备数据输出业务活动图</p>

#### 1.1.3.3 业务规则

<p class="table-caption">表 1-11 UR-03 业务规则</p>

| 主题 | 规范性规则 |
|---|---|
| 一对多映射 | 一个 Scenario 可映射多个 Gateway，一个 `(device_id,point_id)` 可以映射到多个 `(gateway_id,variable_id)`，包括同一 Gateway 内多个不同变量；同一场景版本内目标二元组必须恰好出现一次；同一源点可输出到多个**不同**目标，不允许任意两个源点（即使来自不同 Device）共享同一个目标二元组。 |
| 目标键与所有权 | 目标变量的唯一标识是 `(gateway_id,variable_id)`；不同活动 Generation 不能同时取得同一目标键的写入所有权。StartGeneration 在创建实例/运行前必须对该实例完整目标集合进行原子冲突检查和预留；有任一冲突则全量拒绝，不允许部分占用或部分启动。StopGeneration 仅在对应未收敛 I/O 已安全结束或可信隔离后释放占用。冲突的启动或配置应用必须拒绝并返回冲突目标键。 |
| RPC 和分组 | 按 `gateway_id` 分组、按配置上限分批调用 `IndustrialGatewayService.UpdateVariables`，每个请求仅包含该 Gateway 的 `VariableUpdate(variable_id,value)`。Gateway 正式 `UpdateVariables` 消息没有 sample timestamp/quality 字段；调用者不得为未定义字段赋予线协议语义。 |
| 结果判定 | 每个返回项依据其 `variable_id/success/error_code/message` 判定；仅当本次全部应交付目标均被明确确认成功，逻辑批为 SUCCESS；部分成功为 PARTIAL；无确认且有已知失败为 FAILED；任何无法确定的目标均须保留 UNKNOWN，不得合并为成功。 |
| 故障隔离 | Gateway 间独立处理，无分布式原子性或回滚；目标 A 失败不撤销已确认的 B，也不能阻断 B 的后续允许更新。 |
| 非控制操作 | 该 RPC 只改变 Gateway 所持协议 Server 的变量，不触发 Commander 的控制转发；RPC 确认不代表下游工业客户端消费。 |

**启动前的旧代复核。** 启动请求先校验配置修订和场景，再对目标或设备冲突、共用未收敛网关且任务已结束的旧代复用收敛检查。等待输出结束和租约释放时不占运行锁。重新持锁后再次验证场景、配置和所有权。运行中的任务不得抢占，释放失败时保留围栏。启动无须调用方预先查询旧代状态。

#### 1.1.3.4 关键约束

<p class="table-caption">表 1-12 UR-03 关键约束</p>

| 类别 | 可核验约束 |
|---|---|
| 并发及容量 | 每 Gateway 配置独立批大小和在途上限；整体出站请求及排队资源有容量边界；达到上限时执行明确背压策略并计数。 |
| 超时与 I/O 安全 | 单个 RPC 超时或客户端取消并不能证明底层 I/O 已终结；保留关联执行资源及冲突保护，直至安全收敛。 |
| 安全 | Gateway 写入权限由服务端校验；无权目标不可更新；受控诊断不得写入真实业务变量。 |
| 统计和故障 | 按 Gateway 及目标变量保留明确成功/失败/未知，并在跨 Gateway 部分成功时返回 PARTIAL，不报告整体成功。 |

#### 1.1.3.5 可配置参数

虚拟设备端点、点表映射、协议选项和变量更新周期由已生效设备配置决定。

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-13 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处理及输出 | 恢复条件 | 关联用例 |
|---|---|---|---|---|---|
| DG-UR03-E01 | 输入及依赖 | G2 连接丢失或变量不可写 | 保留仿真真实状态，输出失败而非成功 | 重新建立 G2 连接与变量映射 | `DG-SC-003-E01` |
| DG-UR03-E02 | 运行及可靠性 | 外部命令与模型状态冲突 | 按设备仿真规则显式处理，不伪造反馈已到目标 | 命令与状态一致后恢复 | `DG-SC-003-E02` |

### 1.1.4 UR-04 gRPC 接口实现

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-14 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 授权 CLI、运维平台及其他 gRPC 客户端 |
| 触发方式（Trigger） | API：收到 gRPC 请求；生命周期：服务启动及关闭时暴露/撤销服务能力。 |
| 输入（Input） | 本设计第 7.2 节的 DataGeneratorService 专用请求消息及正式 Common 公共请求消息 |
| 反馈（Response） | 对应 Proto 响应及规范化 gRPC 错误 |
| 目标方（Destination） | 不适用；调用 UR-03 时外部目标为 Gateway |
| 业务输出（Output） | 不适用（只读 RPC）；Start/Stop 触发生成实例状态变化 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["接收公共或专属<br/>gRPC 请求"] --> B{"服务就绪、身份和<br/>参数合法?"}
 B -->|否| X["返回明确错误或拒绝"]
 B -->|是| C{"方法类别"}
 C -->|查询| D["读取设备、场景、<br/>生成实例或服务快照"]
 C -->|生成控制| E["按版本校验执行<br/>StartGeneration/StopGeneration"]
 C -->|配置管理| F["查询当前服务/<br/>任务配置与实际活<br/>动全局<br/>config_hash"]
 C -->|诊断与观测| G["执行 Diagnose<br/>或读取<br/>Metrics/Events"]
 D --> H["编码实际结果并响应"]
 E --> H
 F --> H
 G --> H
```

<p class="figure-caption">图 1-4 UR-04 gRPC 接口实现业务活动图</p>

#### 1.1.4.3 业务规则

<p class="table-caption">表 1-15 UR-04 业务规则</p>

| 主题 | 规范性规则 |
|---|---|
| 对外服务 | 实现 DataGeneratorService 九项（设备与场景查询、生成启停、变量发现与更新、请求级执行证据查询）和 CommonService 九项（目标），共十八项目标 RPC，其中十七项 Unary、一项 Watch Server Streaming。 |
| 字段契约 | 专用 Proto 的方法与字段由第 7.2 节正式设计确定；公共字段以 Common 正式设计为唯一权威。生产实现须与正式契约一致，不允许另建不兼容协议。 |
| 实例控制 | StartGeneration 依据 `scenario_id` 与可选 `scenario_version` 绑定确定版本，受 `expected_revision` 冲突校验；StopGeneration 按 `generation_id` 操作；超时不等于完成停机。 |
| 客户端边界 | Data Generator 另以 Client 身份调用 Gateway `UpdateVariables`，该 RPC 不属于 Data Generator 的 Server 接口。 |
| 服务身份与状态 | Info 返回稳定身份；Status 返回实际运行态、依赖健康、已生效全局 Hash、配置加载时刻及最近 Reload 结果；Capabilities 只声明真实能力。进程存在、配置 enabled、业务 READY、模型计算与 Gateway 注入结果分别判定。 |
| Diagnose 阶段与响应 | 请求 `DiagnoseRequest(target_id,stages,timeout_ms,correlation_id)` 覆盖模型/CSV 来源、设备/点表、目标映射、网络、gRPC 和 Gateway 变量目录/只读状态；返回 `DiagnoseResponse(overall_status,stages,limitations)`，每阶段记录来源、观测时刻、耗时、错误及证据。 |
| Diagnose 非侵入 | 不申请 Lease、不调用 Gateway UpdateVariables、不推进模型状态、不修改业务配置；TCP 可达、gRPC 可调用、更新成功和真实工业客户端读取为不同证据。`NOT_RUN`、`NOT_SUPPORTED`、UNKNOWN 不得作为 PASS，写入能力在独立 TC 验证。 |
| Metrics/Events 来源 | 事件与周期产生有界统计快照，GetMetrics/GetEvents 只读已有内容，不即时触发计算。分别统计生成样本、历史读取记录、逻辑批次、Gateway RPC 调用、变量尝试/成功/明确失败/UNKNOWN，禁止混加不同计量单位。 |
| 指标窗口与 P99 | 以 Gateway 每目标明确成功确认计算速率（式 1-2）；P99 对窗口内实际完成、有效耗时的 RPC 使用 nearest-rank（式 1-3），未终结的超时请求不纳入完成样本。空窗口或无有效证据不得填零。 |
| 指标响应与维度 | 仅返回 Common `Metric(name,value,unit,window_ms,sampled_at)`，非法窗口拒绝、缺失值省略并由 Events/Status 解释；服务/任务/Gateway 维度均受对象授权。进程重启重新初始化本地窗口，不承诺历史统计连续。 |
| Watch 与缓冲 | 指标采样、标签、事件/订阅缓冲均有界；慢订阅/积压记录 Gap/丢失并隔离，不阻塞生成和重放；Watch 首帧真实状态，后续按变化发送，每条流 sequence 从 1 递增，取消和撤权释放资源且无业务副作用。 |
| 公共配置与错误 | GetConfig 仅报告已生效类型化 DTO/Hash；ReloadConfig 四态且失败保留旧活动配置。公共字段、错误和流语义依 Common 第 5 章，专用消息依第 7 章；不得建立平行的公共 RPC 或自造 Wire 字段。 |

设观察窗口长度为 $W$ 秒，窗口内 Gateway 已明确确认成功的目标变量更新数量为 $N_{ok}$（次），对应成功速率 $R_{ok}$（次/秒）：

$$
R_{ok}=\frac{N_{ok}}{W},\qquad W>0
$$

<p class="formula-caption">式（1-2）目标变量更新确认速率</p>

若窗口内已完成 RPC 的有效耗时样本升序为 $d_{(1)},\ldots,d_{(n)}$（毫秒），$n>0$，采用 nearest-rank 规则：

$$
P_{99}=d_{(\lceil 0.99n\rceil)}
$$

<p class="formula-caption">式（1-3）完成请求耗时 P99</p>

$n=0$ 时 P99 不可用，不返回数值零；超时但底层执行未结束的请求不纳入已完成样本。

#### 1.1.4.4 关键约束

<p class="table-caption">表 1-16 UR-04 关键约束</p>

| 类别 | 可核验约束 |
|---|---|
| 安全与错误 | 各 RPC 严格身份校验与权限检查，错误码/对象/冲突版本可核对且敏感内容脱敏。 |
| 兼容性 | 接口方法集合、Request/Response 和 optional presence 以编译后的 Proto Descriptor 验证，无自造 RPC。 |
| 诊断 | 有界只读、分阶段期限及证据来源可验证；无安全只读能力报告不支持，取消不得释放未收敛的原生 I/O。 |
| 指标 | 时钟、采样周期、窗口、单位、标签和缓冲有界；不同 Gateway 独立统计，监控故障不阻断业务。 |

#### 1.1.4.5 可配置参数

专用参数及 Deadline 见第 7 章；诊断目标、阶段和时限由请求指定，指标窗口、采样周期及缓冲预算由正式 Configuration 参数提供；公共 RPC 遵守 Common 契约。

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-17 UR-04 异常及处理</p>

| 异常 ID | 类型 | 触发条件 | 处理及输出 | 恢复条件 | 关联用例 |
|---|---|---|---|---|---|
| DG-UR04-E01 | 输入及依赖 | RPC 请求非法、设备不存在 | 返回规范错误，不能产生隐式模型或设备副作用 | 修复请求和设备配置 | `DG-SC-007-E01` |
| DG-UR04-E02 | 运行及可靠性 | 操作执行状态未知 | 区分请求受理与设备模型状态变化 | 通过可信状态核验 | `DG-SC-007-E02` |
| DG-UR04-DIAG-E01 | 输入及依赖 | 模型、CSV 或只读来源不可达 | 明确失败阶段，不误报 PASS | 依赖恢复重新诊断 | `DG-SC-005-E01` |
| DG-UR04-DIAG-E02 | 运行与证据 | Gateway 缺少安全只读证据 | 返回 UNKNOWN/NOT_SUPPORTED，不称业务写入通过 | 安全诊断恢复，写入另由 TC 验证 | `DG-SC-005-E02` |
| DG-UR04-MET-E01 | 来源与窗口 | 指标数据缺失或统计窗口非法 | 不可用或明确拒绝，不伪造零值 | 来源与窗口恢复 | `DG-SC-006-E01` |
| DG-UR04-MET-E02 | 队列与订阅 | 慢订阅或指标积压 | 有界隔离并记录 Gap，不阻断生成 | 缓冲恢复核对丢失 | `DG-SC-006-E02` |

### 1.1.5 UR-05 配置获取与显式 Reload

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-18 UR-05 配置获取与显式 Reload：基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| 请求方 | CLI、Data Generator 进程启动 |
| 触发 | 冷启动、CLI 显式 Reload |
| 输入 | `service_id`、Configuration Endpoint、Service/Task/设备及点表当前配置 |
| 反馈 | APPLIED、UNCHANGED、FAILED、`RESTART_REQUIRED` 及实际生效全局 Hash |
| 输出 | 校验后生效的单份内存配置及场景执行计划 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["启动或 CLI 显式 Reload"] --> B["Configuration.GetServiceRuntimeConfig"]
 B --> C{"当前配置与引用完整合法?"}
 C -->|否| X["冷启动失败／Reload 保留原配置"]
 C -->|是| D{"存在运行中不能热切换的变更?"}
 D -->|是| R["RESTART_REQUIRED"]
 D -->|否| E["在场景、目标租约与 I/O 安全边界切换"]
 E --> F["整体应用活动 DTO/Hash，返回 Common 四态结果"]
```

<p class="figure-caption">图 1-5 业务流程流程与关系</p>

#### 1.1.5.3 业务规则

<p class="table-caption">表 1-19 UR-05 配置获取与显式 Reload：业务规则</p>

| 编号 | 规则 |
|---|---|
| R-01 | Configuration SQLite 是唯一业务配置持久化权威；Data Generator 不发布 Candidate/Bundle/Deployment，也不读本地业务配置 YAML |
| R-02 | 一次获取完整当前 Service、Task、场景、设备、点表及目标引用；活动配置仅持有内存副本 |
| R-03 | Configuration 运行中断联时保持已生效场景，冷启动无法获取合法配置不得 READY |
| R-04 | Reload 按内容 hash 检查实际变化；全局 Hash 变化不必然意味着本服务的模型参数变化；不得因此跳过必要的配置校验或误重建安全资源 |
| R-05 | 运行中物理模型状态、未收敛输入、目标变量租约及执行结果必须维持一致；不能安全切换时拒绝或要求重启 |
| R-06 | 业务输入、设备 PointTable、仿真模型输出数据不得通过无效配置更新改变原始因果身份 |

#### 1.1.5.4 关键约束

<p class="table-caption">表 1-20 UR-05 配置获取与显式 Reload：关键约束</p>

| 类别 | 要求 |
|---|---|
| 原子性 | 全部设备模型、Gateway Lease、在途 I/O 可安全转换后整体提交活动 DTO/Hash；任一资源无法收敛保留旧活动快照，逐场景状态经既有只读 RPC/事件观察，不扩展 Common Reload 响应字段 |
| 安全 | 目标键唯一、租约合法、输入映射完整；旧在途控制沿原身份收敛 |
| 接口 | 经 CommonService.ReloadConfig 显式安全生效；CommonService.GetConfig 返回最后成功生效的类型化配置及全局 `config_hash` |

#### 1.1.5.5 可配置参数

Configuration 的 `service_id`、全局 `config_hash`、端点与设备组关系为唯一运行配置；Reload 只应用经校验完整候选。

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-21 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处理及输出 | 恢复条件 | 关联用例 |
|---|---|---|---|---|---|
| DG-UR05-E01 | 输入及依赖 | 配置查询不可用或新配置非法 | 保留实际已生效配置；不得半应用 | 重新获取有效闭包 | `DG-SC-004-E01` |
| DG-UR05-E02 | 运行及可靠性 | 模型运行中热更导致状态或映射不兼容 | 拒绝不安全切换并明确需重启或失败 | 安全切换时点重新验证 | `DG-SC-004-E02` |

### 1.1.6 UR-06 模块生命周期与故障恢复

#### 1.1.6.1 基本信息与触发方式

<p class="table-caption">表 1-22 UR-06 生命周期基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方 | 进程管理器、CLI、部署系统 |
| 触发 | 冷启动、正常停止、重启、异常进程退出后的恢复 |
| 输入 | 已提交的运行配置、服务身份、依赖状态、生命周期操作及超时预算 |
| 输出 | 实际运行状态、资源清理结果、恢复结果和明确失败原因 |
| 主要关联用例 | DG-UC-03 / DG-SC-008 |

#### 1.1.6.2 业务流程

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

<p class="figure-caption">图 1-6 UR-06 模块生命周期业务流程</p>

#### 1.1.6.3 业务规则

生命周期由唯一运行管理者协调，冷启动与重启从 Configuration 获取权威配置并校验，随后初始化协议、消息通道及业务任务。

停止时先禁止新任务受理，再按有界超时处理、取消或安全保存在途任务，最后关闭连接。异常恢复必须基于持久业务意图与实际外部状态，不能重放结果未知的非幂等操作。

对外状态必须来自真实运行事实，不以 Docker Running 或配置 enabled 冒充业务 READY。

#### 1.1.6.4 关键约束

**进程与配置生命周期：** 本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。

先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。

无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置数据库由 CLI 整库 Restore 后，显式调用本模块的目标 `CommonService.ReloadConfig`。

同全局 Hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 `RESTART_REQUIRED`。

Configuration 自身的 CommonService.ReloadConfig 仅处理其引导配置，不触发本模块的业务 Reload；

数据库 Restore 本身也不通知下游。单个进程同时至多运行一个 Reload。

启动、停止、重启互斥；并发重复请求幂等；只允许拥有资源所有权的进程关闭对应会话。重启不得丢失已接受且承诺持久化的工作；未明确完成的外部 I/O 不得无证明地重新执行。服务状态、依赖故障和生效全局 Hash 与 Common 的 `GetServiceStatus`、`GetConfig` 保持一致。

#### 1.1.6.5 可配置参数

使用本模块第 9 章定义的启动依赖、任务并发数、停止等待与超时预算，不新建另一份配置权威；未定义的超时参数不得以臆造固定数值作为验收阈值。

#### 1.1.6.6 异常及处理

<p class="table-caption">表 1-23 UR-06 生命周期异常及处理</p>

| 异常 ID | 类型 | 触发条件 | 处置及影响 | 恢复条件 | 覆盖场景 |
|---|---|---|---|---|---|
| DG-UR06-E01 | 启动及依赖 | 配置缺失、损坏或依赖不可用 | 拒绝 READY，报告依赖错误，已建立的资源按所有权回收 | 配置有效且依赖恢复 | DG-SC-008 异常分支 |
| DG-UR06-E02 | 并发及恢复 | 在途操作未完成而收到停止/重启 | 安全截止处理、记录未知结果，不重复执行非幂等操作 | 原执行状态证实或进入明确保守恢复 | DG-SC-008 恢复分支 |

## 1.2 功能需求

<p class="table-caption">表 1-24 功能需求</p>

| 需求编号 | 可核验要求 | 来源 UR |
|---|---|---|
| FR-01 | 随机/简单物理模型生成、输入依赖及错误处理；Gateway 输出 | UR-01、UR-03 |
| FR-02 | CSV 历史范围读取、顺序、倍率、结束及停止 | UR-02 |
| FR-03 | 实现目标 9 个专属与 9 个公共 Server RPC，并报告真实状态 | UR-04 |
| FR-04 | 当前 RuntimeConfig 读取、显式 Reload、场景查询及生成启停；无候选发布、自动对账或历史快照接口 | UR-04、UR-05 |
| FR-05 | Diagnose 分阶段证据与局限、Metrics 及 Events 查询 | UR-04 |

## 1.3 性能需求

<p class="table-caption">表 1-25 性能需求</p>

| 需求编号 | 可核验要求 | 来源 UR |
|---|---|---|
| PR-01 | 生成非重入、历史倍率时序和统计偏差，§4.3 | UR-01、UR-02 |
| PR-02 | 队列、在途 RPC、诊断和指标有界；超限背压，§4.3 | UR-03、UR-04 |

## 1.4 可靠性需求

<p class="table-caption">表 1-26 可靠性需求</p>

| 需求编号 | 可核验要求 | 来源 UR |
|---|---|---|
| RR-01 | 不确定送达不得当成功；底层 I/O 收敛前不可释放冲突资源 | UR-02、UR-03 |
| RR-02 | Configuration 当前配置提交与模型运行状态独立；进程重启不得隐式恢复未确认 Generation | UR-04、UR-05 |

## 1.5 安全需求

<p class="table-caption">表 1-27 安全需求</p>

| 需求编号 | 可核验要求 | 来源 UR |
|---|---|---|
| SR-01 | 受控 Gateway 注入、目标与权限校验；只读诊断默认无写入 | UR-03、UR-04 |
| SR-02 | 配置目录和历史文件路径安全、快照授权和凭据保护 | UR-05 |

## 1.6 横切能力需求

<p class="table-caption">表 1-28 横切能力需求</p>

| 需求编号 | 可核验要求 | 来源 UR |
|---|---|---|
| CR-01 | 运行状态/事件、采样纪元、窗口 P99、无样本不作零值 | UR-04 |
| CR-02 | 诊断证据、指标隔离、配置提交日志与可测试性 | UR-04～UR-06 |

## 1.7 总—分一致性检查

<p class="table-caption">表 1-29 总—分一致性检查</p>

| UR | 分类需求 | UC |
|---|---|---|
| UR-01 | FR-01、PR-01 | DG-UC-01 |
| UR-02 | FR-02、PR-01、RR-01 | DG-UC-02 |
| UR-03 | FR-01、PR-02、RR-01、SR-01 | DG-UC-01、DG-UC-02 |
| UR-04 | FR-03～FR-05、CR-01、SR-01 | DG-UC-01、DG-UC-03、DG-UC-04 |
| UR-05 | FR-04、RR-02、SR-02 | DG-UC-03 |
| UR-06 | RR-02、CR-02 | DG-UC-03 |

**控制执行与验证边界。** 同代连续设定值按设备及输入点依到达顺序覆盖。模型一步仅采用最后有效设定，已被完全替代的请求记 OVERWRITTEN，被替代值不因新值过期而复活。过期记 EXPIRED。多点部分覆盖须按点保留证据，不能宣称整批生效。启停、复位和离散动作不适用此覆盖规则。模型记录仅供独立测试核验。

# 2. 用例视图

**测试供给与内存。** 按生效配置预建点名、设备映射和输出帧，热路径更新值。异步在途引用释放后方可复用，配置切换时重建。变量目录按稳定顺序分页，避免每页重建全量对象。保持资源配额，分列分页时延、进程内存与容器峰值，十机供给、30 和 100 台容量分别核验，300 台仅作探索。

**总体设计落实。** §3.3、§8.3、§8.4。按设备复用有界最新快照；安装、待发覆盖及独立采集观察分开核账。验证慢设备、断链重入及被覆盖的中间目标，不以模型精度替代控制反馈验收。

**联调范围。** 生成器只需提供可复现、类型正确、可持续更新的测试源。输入接受和执行记录限定在生成器内部，按场景启停隔离。测试可观察实际更新步，不能要求现场命令携带模拟执行号。物理模型拟合误差不参与软件准出。异常数值、跨代写入、暂停后补发及无法继续供数仍属于软件缺陷。

工业控制截止约束实际安装。入队及离散步安装前分别检查 UTC 绝对截止，等于截止即拒绝整批，保存调用方、请求和代次对应的过期终态。同一身份重放不得续期。只有成功安装且该步已完成才可报告已执行。普通设定寄存器与惯量覆盖后的合成目标分开观测。

**验收约定**

DG 只承担开发调试和测试供数。模型拟合精度、数值步长误差及模型步与采样的相位差只作诊断，不作为生产准出条件。真实网络写入、单位、方向、状态投影、执行次数和反馈链必须正确。故障优先于维护，离网或停机不得用滑行余功率伪装发电。受控工况用于复现协议行为，风况拟合、实际功率跟踪误差与模型标定不计入软件门禁。

## 2.1 系统上下文图

**控制与恢复约束。** G2 获得经批准的工业写帧后提交模型输入。DG 只对模拟环境提供模型与执行记录。请求身份、截止、代次、安装步及过期证据用于独立审计，Commander 不查询这些证据。

模拟风机经授权接口切换远控与控制模式，分别核验目标遥测及实际物理响应。离线时长不能替代实时时长。

模拟风机在同一模型步分别输出远方状态、通用有功使能和就地有功使能。通用使能（`active_control_enabled`）要求机组运行、采用定有功模式且不处于维护或测试状态。

就地有功使能（`local_active_enabled`）还要求远方控制关闭。就地限功率状态单独报告。远方定有功运行时，通用使能为真，就地有功使能为假。切换控制权后按新状态重新计算。

Level 0 DFD 只包含本服务 P0、外部实体 E1～E5 和跨边界数据流 F01～F10，箭头不表示时序。Data Generator 不负责工业协议 Server、Configuration SQLite 持久化和 Commander 决策。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    E1["E1 CLI / 业务客户端"] -->|"F01 管理 Generation、场景和变量查询"| P0(["P0 Data Generator"])
    P0 -->|"F02 请求响应与实际 Generation 状态"| E1
    E2["E2 Configuration Service"] -->|"F03 类型化 DTO 与全局 config_hash"| P0
    E3["E3 外部历史数据源"] -->|"F04 源事件、源时标、质量"| P0
    P0 -->|"F05 Gateway 租约申请与模拟测量注入"| E4["E4 Gateway G2"]
    E4 -->|"F06 租约令牌与逐项注入结果"| P0
    E4 -->|"F07 G2 的模型 INPUT 请求"| P0
    P0 -->|"F08 INPUT 请求受理/模型实际步完成证据"| E4
    E5["E5 监控/诊断客户端"] -->|"F10 查询/订阅请求"| P0
    P0 -->|"F09 状态、指标、事件与订阅数据"| E5
```

<p class="figure-caption">图 2-1 Data Generator Level 0 系统上下文图</p>

<p class="table-caption">表 2-1 外部实体及 Level 0 跨边界数据流</p>

| 外部实体 | 输入模块 | 输出模块 | 可信完成边界 |
|---|---|---|---|
| E1 CLI/业务客户端 | F01 | F02 | 受理请求不等于模型运行 |
| E2 Configuration Service | F03 | — | 统一正式 DTO 和全局 Hash 权威 |
| E3 外部历史数据源 | F04 | — | 历史事件真值及时间可信来源 |
| E4 Gateway G2 | F06、F07 | F05、F08 | 测量输出与经 G2 接收的模型 INPUT 隔离 |
| E5 监控/诊断客户端 | F10 | F09 | 查询与 Watch 无模型写入副作用 |

## 2.2 业务场景与完整用例

### 2.2.1 DG-UC-01 持续生成并发布仿真设备数据

<p class="table-caption">表 2-2 DG-UC-01 持续生成并发布仿真设备数据</p>

| 项目 | 正式用例契约 |
|---|---|
| 业务目标 | 按正式配置启动随机/物理模型，持续向 G2 注入设备测量并可由独立工业协议客户端读回 |
| 参与者 | 业务运维客户端、Configuration、Gateway G2、工业协议读取方 |
| 触发方式 | API 启动/停止；Periodic 模型步触发；State 为 Gateway 故障与租约失效 |
| 前置条件 | 有效场景、设备及点表 DTO；目标租约与 Bearer 授权有效 |
| 主路径 | 查询场景→启动 Generation→按单调时钟推进模型→逐目标 ClaimTargets/UpdateVariables→协议读回→停止释放 |
| 关键边界与异常 | 无效输入、越限、重复启动、租约冲突、部分失败、超时 UNKNOWN、停止时仍有在途 I/O |
| 后置条件及恢复 | 只有真实收敛的输出可标为确认；异常不改变其他设备状态；不可证明已结束的 I/O 隔离 |
| 关联需求与场景 | UR-01、UR-03、UR-04；DG-SC-001/003/007；验收见 §10.2.1 |

#### 2.2.1.1 DG-SC-001 模拟数据生成并输出

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["选择已配置的模拟场景"] --> B{"模型、测点和映射有效?"}
B -->|否| X["报告配置错误，拒绝运行"]
B -->|是| C["启动数据生成"]
C --> D["按周期计算随机或简单物理值"]
D --> E{"数据合法?"}
E -->|否| Y["报告计算异常，拒绝非法输出"]
E -->|是| F["按映射提交至多个 Gateway"]
F --> G{"继续运行?"}
G -->|是| D
G -->|否| H["停止输出并返回最终状态"]
```

<p class="figure-caption">图 2-2 DG-SC-001 业务活动图</p>

<p class="table-caption">表 2-3 DG-SC-001 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员、配置客户端 |
| 业务目标 | 使随机或简单物理模型按配置生成合法测点值并交付 Gateway |
| 前置条件 | 服务就绪，模型、设备点表及输出映射已生效 |
| 主要异常 | 模型参数不合法；生成数值非法；周期超期；输出拥塞 |
| 后置条件 | 生成数据可被 Gateway 接收；失败/停止时不继续发送非法数据 |
| 关联需求 | UR-01、UR-03、UR-05 |
| DG-SC-001-S01 主流程 | 随机模型与简单物理模型分别生成并输出 |
| DG-SC-001-S02 关键边界 | 零周期、参数边界、模型计算超期、停止 |
| DG-SC-001-S03 异常与恢复 | 模型无效、非有限值、生成故障与恢复 |

#### 2.2.1.2 DG-SC-003 确认虚拟设备数据可在 Gateway 使用

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["生成或重放形成输出值"] --> B["核对设备测点映射与数据类型"]
B --> C{"目标映射合法且无冲突?"}
C -->|否| X["拒绝错误数据并报告原因"]
C -->|是| D["按 gateway_id 向多个 Gateway 独立提交"]
D --> E{"各 Gateway / 变量返回结果?"}
E -->|明确成功| F["记录确认并可由测试端读取"]
E -->|明确失败| G["报告业务拒绝与错误"]
E -->|超时或未确认| H["报告结果 UNKNOWN，不盲重发"]
```

<p class="figure-caption">图 2-3 DG-SC-003 业务活动图</p>

<p class="table-caption">表 2-4 DG-SC-003 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员、外部测试读端、Industrial Gateway |
| 业务目标 | 确认生成或重放数据经 gRPC 被 Gateway 正确接收并能按对应变量提供读取 |
| 前置条件 | 目标 Gateway 可用，映射一致，测试目标与现场隔离 |
| 主要异常 | 映射冲突；业务拒绝；超时或未知交付；断线及背压 |
| 后置条件 | 分别报告已确认、失败或未知交付，不将 Gateway 接收误判为下游消费 |
| 关联需求 | UR-01、UR-02、UR-03 |
| DG-SC-003-S01 主流程 | 单源点映射至多个 Gateway 及同 Gateway 多目标变量，逐目标读回 |
| DG-SC-003-S02 关键边界 | 错误映射、同目标重复、类型边界及跨活动实例目标所有权冲突 |
| DG-SC-003-S03 异常与恢复 | 单 Gateway 故障隔离、部分成功、未知结果、独立恢复与有界拥塞 |

### 2.2.2 DG-UC-02 根据历史数据回放并输出设备记录

<p class="table-caption">表 2-5 DG-UC-02 根据历史数据回放并输出设备记录</p>

| 项目 | 正式用例契约 |
|---|---|
| 业务目标 | 有序回放历史记录，保持记录身份、来源时间与输出时间的独立性 |
| 参与者 | 运维客户端、历史 Reader、Gateway G2、协议读取方 |
| 触发方式 | API 启动/停止重放；Periodic 按历史时间倍率调度 |
| 前置条件 | 有效回放源与时间倍率；目标点表与输出租约可用 |
| 主路径 | 选择配置场景→稳定排序历史记录→按速率调度→真实 Gateway 注入→读取证据→安全停止 |
| 关键边界与异常 | 相同时间戳、空文件、非单调时间、无效记录、背压、断连及 UNKNOWN |
| 后置条件及恢复 | 保留已确认进度；重启不得自动重演未确认批次 |
| 关联需求与场景 | UR-02、UR-03；DG-SC-002/003；验收见 §10.2.2 |

#### 2.2.2.1 DG-SC-002 按历史记录重放数据

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["选择历史源、区间和倍率"] --> B{"历史源和映射有效?"}
B -->|否| X["报告不可用并拒绝重放"]
B -->|是| C["读取历史记录及时间戳"]
C --> D{"存在下一条有效记录?"}
D -->|结束或空范围| F["报告完成或空数据"]
D -->|数据异常| Y["报告错误记录及进度"]
D -->|是| E["按历史间隔和倍率向多个 Gateway 输出"]
E --> G{"停止或源故障?"}
G -->|否| C
G -->|停止| H["结束并报告已确认进度"]
G -->|源故障| Y
```

<p class="figure-caption">图 2-4 DG-SC-002 业务活动图</p>

<p class="table-caption">表 2-6 DG-SC-002 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维人员、历史数据提供方 |
| 业务目标 | 按历史时间顺序和设定倍率向 Gateway 重放既有记录 |
| 前置条件 | 历史源可访问；时间范围、倍率和测点映射明确 |
| 主要异常 | 空范围；时间戳非法；源中断；重放迟到；停止或重启 |
| 后置条件 | 完成时报告记录和进度；失败时明确最后已确认位置 |
| 关联需求 | UR-02、UR-03、UR-05 |
| DG-SC-002-S01 主流程 | 按时间顺序和倍率完成重放 |
| DG-SC-002-S02 关键边界 | 同时间戳、空范围、倍率边界 |
| DG-SC-002-S03 异常与恢复 | 读取失败、运行中停止和重启 |

### 2.2.3 DG-UC-03 应用配置、维护生成任务及恢复生命周期

<p class="table-caption">表 2-7 DG-UC-03 应用配置、维护生成任务及恢复生命周期</p>

| 项目 | 正式用例契约 |
|---|---|
| 业务目标 | 冷启动加载正式 DTO，显式安全 Reload，控制 Generation 生命周期及故障恢复 |
| 参与者 | CLI、Configuration、业务运维客户端、Gateway G2 |
| 触发方式 | Lifecycle 冷启动/安全退出；API 显式 Reload/Generation 控制；State 故障恢复 |
| 前置条件 | 有权读取 Configuration；有效或故意错误的配置测试样本 |
| 主路径 | 启动→校验 DTO/Hash→READY→启停 Generation→显式 Reload→安全停止 |
| 关键边界与异常 | 相同 Hash、非法 DTO、静态参数变化、租约失效、崩溃、重复停启、未收敛 I/O |
| 后置条件及恢复 | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 按真实活动 Hash 判定；失败保留旧有效配置 |
| 关联需求与场景 | UR-04、UR-05、UR-06；DG-SC-004/007/008；验收见 §10.2.3 |

#### 2.2.3.1 DG-SC-004 获取当前配置并安全 Reload

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["CLI 提交完整 SQLite 文件"] --> B["Configuration Restore 成功并给出全局 Hash"]
 B --> C["CLI 显式调用 Data Generator ReloadConfig"]
 C --> D["读取完整当前 RuntimeConfig"]
 D --> E{"引用、模型、运行安全检查通过?"}
 E -->|否| X["保留原内存配置与运行输出"]
 E -->|是| F{"在途模型及租约允许切换?"}
 F -->|否| R["报告 RESTART_REQUIRED 或未收敛"]
 F -->|是| G["按场景安全切换并返回实际配置 hash"]
```

<p class="figure-caption">图 2-5 DG-SC-004 当前配置安全生效流程</p>

<p class="table-caption">表 2-8 DG-SC-004 用例与场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维 CLI、Configuration、Data Generator |
| 目标 | 使用唯一当前配置，在模型与在途 I/O 安全边界生效 |
| 前置 | Configuration 在线且当前 Service/Task/场景映射合法 |
| 主要异常 | 模型非法、重复目标、租约冲突、静态参数需要重启、Configuration 不可达 |
| DG-SC-004-S01 | 整库恢复后显式 Reload，返回实际生效全局 `config_hash` |
| DG-SC-004-S02 | 无关修订变化不重建模型，不能热切换时报 `RESTART_REQUIRED` |
| DG-SC-004-S03 | 配置校验失败保持旧内存配置；在途执行结果沿旧身份收敛 |
| 关联需求 | UR-05 |

#### 2.2.3.2 DG-SC-008 启动、关闭及故障后恢复服务

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["进程管理器启动 Data Generator"] --> B["读取并校验有效配置"]
B --> C{"配置和关键依赖满足就绪要求?"}
C -->|否| X["报告未就绪及具体原因"]
C -->|是| D["初始化数据来源、Gateway 客户端与 gRPC 服务"]
D --> E["报告服务就绪及当前业务状态"]
E --> F{"发生关闭或异常?"}
F -->|正常关闭| G["停止新业务并等待在途操作安全收敛"]
F -->|异常退出| H["记录不可信执行结果及恢复边界"]
G --> I["释放资源并结束进程"]
H --> I
```

<p class="figure-caption">图 2-6 DG-SC-008 业务活动图</p>

<p class="table-caption">表 2-9 DG-SC-008 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 部署运维人员、外部进程管理器 |
| 业务目标 | 启动服务并确认就绪，在正常关闭或故障后保持状态可信及资源安全 |
| 前置条件 | 部署环境和配置文件可用；目标依赖按要求配置 |
| 主要异常 | 配置无效；依赖不可用；在途 I/O；异常退出；重启后状态不确定 |
| 后置条件 | 分别报告进程、服务就绪与业务运行状态；不虚构任务自动恢复 |
| 关联需求 | UR-01～UR-04 |
| DG-SC-008-S01 主流程 | 正常启动、就绪、关闭及重新启动 |
| DG-SC-008-S02 关键边界 | 配置不合法、运行依赖未就绪 |
| DG-SC-008-S03 异常与恢复 | 在途 I/O、异常退出及恢复边界 |

### 2.2.4 DG-UC-04 诊断并监视仿真运行状态

<p class="table-caption">表 2-10 DG-UC-04 诊断并监视仿真运行状态</p>

| 项目 | 正式用例契约 |
|---|---|
| 业务目标 | 查询正式业务与公共接口，获得可审计运行状态、诊断与事件订阅 |
| 参与者 | CLI、运维客户端、Configuration、Gateway G2 |
| 触发方式 | API 查询、Diagnose、Watch；State 状态变化、事件和指标 |
| 前置条件 | Common 与专用接口有效；准备正常、无目标和失联工况 |
| 主路径 | 查询状态与能力→诊断真实依赖→读取指标和事件→Watch 订阅与取消 |
| 关键边界与异常 | 无采样数据、错误 Topic、订阅慢消费 Gap、鉴权撤销、Gateway 不可达 |
| 后置条件及恢复 | 诊断不执行控制；无证据不得报告 PASS；取消后关闭订阅资源 |
| 关联需求与场景 | UR-04；DG-SC-005/006/007；验收见 §10.2.4 |

#### 2.2.4.1 DG-SC-005 诊断来源到 Gateway 的数据通路

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["选择诊断目标、路径和范围"] --> B{"存在可执行检查?"}
B -->|否| X["报告未执行和原因"]
B -->|是| C{"数据来源类型?"}
C -->|模拟| D["检查模型参数及生成数据"]
C -->|重放| E["检查历史记录及时间信息"]
D --> F["检查测点映射与数据编码"]
E --> F
F --> G["检查 Gateway 网络与 gRPC"]
G --> H{"获准在隔离目标执行写入验证?"}
H -->|是| I["发送测试请求并核对实际响应"]
H -->|否| J["标记实际写入未验证"]
I --> K["报告分阶段结论与证据"]
J --> K
```

<p class="figure-caption">图 2-7 DG-SC-005 业务活动图</p>

<p class="table-caption">表 2-11 DG-SC-005 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 授权运维人员、CLI |
| 业务目标 | 分阶段定位模拟或重放至 Gateway 接收之间的故障 |
| 前置条件 | 诊断目标明确，检查范围和权限已确定 |
| 主要异常 | 无检查目标；阶段不可达；RPC 可达但业务拒绝；测试写入未授权 |
| 后置条件 | 返回每阶段证据、耗时和未验证范围，不把端口连通判定为整链路通过 |
| 关联需求 | UR-03、UR-04 |
| DG-SC-005-S01 主流程 | 生成路径或重放路径检查及安全写入验证 |
| DG-SC-005-S02 关键边界 | 只读检查与未授权主动写入 |
| DG-SC-005-S03 异常与恢复 | 连接、映射、编码、超时及无目标 |

#### 2.2.4.2 DG-SC-006 查看运行指标并识别异常

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["选择指标对象、窗口和维度"] --> B["经 gRPC 查询 Metrics"]
B --> C{"查询参数和对象有效?"}
C -->|否| X["报告参数或目标错误"]
C -->|是| D["读取已采集的统计快照"]
D --> E{"存在可信样本?"}
E -->|是| F["返回指标、单位、时间与窗口"]
E -->|否| G["报告无样本、过期或不可用"]
F --> H["查看错误、速率与资源状态"]
```

<p class="figure-caption">图 2-8 DG-SC-006 业务活动图</p>

<p class="table-caption">表 2-12 DG-SC-006 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 授权监控客户端、运维人员 |
| 业务目标 | 查询模拟、重放、输出及资源指标，判断服务性能和运行健康 |
| 前置条件 | 服务指标查询接口可用，采集按运行周期开展 |
| 主要异常 | 空窗口；指标过期；高基数限制；采集异常；服务重启 |
| 后置条件 | 返回可信指标、窗口、单位和采样时刻，或明确不可用 |
| 关联需求 | UR-04 |
| DG-SC-006-S01 主流程 | 查询各类实时/窗口指标 |
| DG-SC-006-S02 关键边界 | 空窗口、统计边界、资源与标签容量 |
| DG-SC-006-S03 异常与恢复 | 采集异常、查询限流及重启后的统计重置 |

#### 2.2.4.3 DG-SC-007 通过服务接口查询和控制已配置业务

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A["客户端连接 Data Generator"] --> B["认证并校验请求及期限"]
B --> C{"请求合法且有权限?"}
C -->|否| X["返回标准化错误"]
C -->|是| D["执行对应业务能力"]
D --> E{"执行结果已确定?"}
E -->|成功| F["返回 contracts 定义的响应"]
E -->|明确失败| G["返回业务错误"]
E -->|不确定| H["返回未知或未完成状态"]
```

<p class="figure-caption">图 2-9 DG-SC-007 业务活动图</p>

<p class="table-caption">表 2-13 DG-SC-007 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | CLI、授权 gRPC 客户端 |
| 业务目标 | 通过 contracts 定义的 gRPC 入口调用已授权的业务能力并获得可信反馈 |
| 前置条件 | 服务已启动，接口契约及认证材料有效 |
| 主要异常 | 认证失败；无效参数；不支持的能力；截止时间或取消 |
| 后置条件 | 成功返回正式响应；失败或不确定状态均可区分 |
| 关联需求 | UR-04、UR-05 |
| DG-SC-007-S01 主流程 | `DataGeneratorService` 九项及 `CommonService` 九项 RPC 正常调用；场景/设备查询、生成启停及公共服务操作 |
| DG-SC-007-S02 关键边界 | `scenario_version` 可选、`expected_revision` 冲突、ID 不存在、分页、身份权限和并发请求 |
| DG-SC-007-S03 异常与恢复 | 截止时间、取消、生成启停不确定结果、请求失败及服务关闭 |

## 2.3 关键业务交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant DC as 外部控制系统
    participant G1 as G1
    participant CMD as Commander
    participant G2 as G2
    participant DG as Data Generator
    DC->>G1: 控制地址的工<br/>业协议写请求
    G1->>CMD: 受控写事件
    CMD->>G2: 一次授权后进<br/>行工业协议写入
    G2->>DG: UpdateVariables<br/>(request_id,<br/>values)
    DG-->>G2: ACCEPTED<br/>(模型未必生效)
    DG->>DG: 后续模型步提交
    G2-->>CMD: 工业协议写应答
```

<p class="figure-caption">图 2-10 控制写入与实际模型执行证据分离</p>

## 2.4 用例覆盖检查

<p class="table-caption">表 2-14 原始需求异常与具体场景分支（异常 ID、归属细化场景）</p>

| 异常 ID | 归属细化场景 | 独立验收 |
|---|---|---|
| `DG-UR01-E01` | `DG-SC-001-E01` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR01-E02` | `DG-SC-001-E02` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR02-E01` | `DG-SC-002-E01` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR02-E02` | `DG-SC-002-E02` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR03-E01` | `DG-SC-003-E01` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR03-E02` | `DG-SC-003-E02` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR04-E01` | `DG-SC-007-E01` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR04-E02` | `DG-SC-007-E02` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR05-E01` | `DG-SC-004-E01` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR05-E02` | `DG-SC-004-E02` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR04-DIAG-E01` | `DG-SC-005-E01` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR04-DIAG-E02` | `DG-SC-005-E02` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR04-MET-E01` | `DG-SC-006-E01` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |
| `DG-UR04-MET-E02` | `DG-SC-006-E02` | 触发输入、模型/Gateway 实际输出、状态和恢复均核验 |

<p class="table-caption">表 2-15 正式用例与原始需求覆盖</p>

| 正式 UC | 来源 UR | 明细 SC | 主验收 TC |
|---|---|---|---|
| DG-UC-01 | UR-01、03、04 | DG-SC-001、003 | TC-01 |
| DG-UC-02 | UR-02、03 | DG-SC-002 | TC-02 |
| DG-UC-03 | UR-04、05、06 | DG-SC-004、008 | TC-03 |
| DG-UC-04 | UR-04 | DG-SC-005、006、007 | TC-04 |

每项原始异常在表 2-14 对应可观察 SC 分支；每项 TC 依 §10.2 的正常、边界、异常及恢复条件验收。

# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

本图将 §2.1 的 P0 分解为 P1～P6。外部实体 E1～E5 和跨边界流 F01～F10 与 Level 0 一致；D1/D2 是运行时状态而非 Configuration 的业务持久配置。箭头只表示数据，不表示调用时序。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    E1["E1 CLI/业务客户端"] -->|"F01"| P1(["P1 GenerationManager"])
    P1 -->|"F02"| E1
    E2["E2 Configuration Service"] -->|"F03"| P6(["P6 ConfigSnapshotManager"])
    P6 --> D1[("D1 已生效 DTO 与全局 Hash")]
    D1 --> P1
    D1 --> P2(["P2 ModelStepEngine"])
    D1 --> P3(["P3 HistoryReplayEngine"])
    E3["E3 外部历史数据源"] -->|"F04"| P3
    P1 -->|"已受理场景和运行输入"| P2
    P1 -->|"已受理重放场景"| P3
```

<p class="figure-caption">图 3-1 Data Generator Level 1 DFD · 配置、调度与输入</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
P2(["P2 ModelStepEngine"])
P3(["P3 HistoryReplayEngine"])
    P2 <-->|"模型状态"| D2[("D2 模型状态与请求级完成记录")]
    P2 -->|"同一时步测量"| P4(["P4 BatchBuilder"])
    P3 -->|"保持源时标的重放事件"| P4
    P4 -->|"带设备身份的测量批"| P5(["P5 GatewayOutputCoordinator"])
    P5 -->|"F05"| E4["E4 Gateway G2"]
    E4 -->|"F06"| P5
```

<p class="figure-caption">图 3-2 Data Generator Level 1 DFD · 模型与数据发布</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
P1(["P1 GenerationManager"])
P6(["P6 ConfigSnapshotManager"])
P2(["P2 ModelStepEngine"])
P5(["P5 GatewayOutputCoordinator"])
E4["E4 Gateway G2"]
    E4 -->|"F07"| P1
    P1 -->|"受权 INPUT 更新"| P2
    P2 -->|"模型步执行证据"| P1
    P1 -->|"F08"| E4
    P1 -->|"Generation 真状态"| P6
    P5 -->|"注入确认与异常"| P6
    E5["E5 监控/诊断客户端"] -->|"F10"| P6
    P6 -->|"F09"| E5
```

<p class="figure-caption">图 3-3 Data Generator Level 1 DFD · 指令、反馈与诊断</p>

<p class="table-caption">表 3-1 Data Generator Level 1 组件输入输出、职责、持有状态及边界</p>

| 组件 | 输入 | 输出 | 核心职责 | 持有状态 | 责任边界 |
|---|---|---|---|---|---|
| P1 GenerationManager | F01/F07、活动 DTO、执行证据 | F02/F08、生成运行意图 | Generation 生命周期、请求去重与受理 | 场景运行身份和请求完成索引 | 不代替 Gateway/Commander 判定实际现场控制完成 |
| P2 ModelStepEngine | 模型参数、合法 INPUT、当前状态 | 设备同一时步值与完成证据 | 随机/物理模型按时步计算 | 每设备物理状态、随机种子和步号 | 不允许直接覆盖非 INPUT 内部状态 |
| P3 HistoryReplayEngine | 配置化历史源、时间区间和倍率 | 按源时标排序的重放事件 | 历史读取、时标和有界调度 | Reader、排序游标与已确认进度 | 不伪造缺失记录或自动重发 UNKNOWN |
| P4 BatchBuilder | 计算/重放样本 | 带设备/点表/时间/质量身份的批次 | 标准化测量输出与映射 | 当前构建批次 | 不隐式改变业务点含义和单位 |
| P5 GatewayOutputCoordinator | 有效测量批、Gateway 回执 | 每目标注入结果及 UNKNOWN 证据 | 租约取得、批次分发和逐项结果归并 | Gateway Lease 与未收敛操作 | 不绕过 G2 或将部分成功解释为全部成功 |
| P6 ConfigSnapshotManager | 正式全局 Hash/DTO、实际运行证据 | 活动配置、诊断与状态 | 配置读取校验、安全 Reload 及观测 | 最近成功应用的 DTO 与 Hash | 不访问 Configuration 源表、不自动应用候选配置 |

<p class="table-caption">表 3-2 Level 0 与 Level 1 数据流平衡</p>

| Level 0 数据流 | Level 1 边界 | 平衡判定 |
|---|---|---|
| F01/F02 | E1 ↔ P1 | 用户请求与真实业务反馈 |
| F03 | E2 → P6 | 全局配置 Hash 与正式 DTO |
| F04 | E3 → P3 | 历史源事件与时标质量 |
| F05/F06 | P5 ↔ E4 | Gateway 测量注入、租约及反馈 |
| F07/F08 | E4 ↔ P1 | G2 提交的 INPUT 与实际模型执行证据 |
| F09/F10 | P6 ↔ E5 | 状态、指标、事件、订阅请求及推送 |

<p class="table-caption">表 3-3 运行数据存储与所有权</p>

| 数据存储 | 内容 | 唯一更新者 | 生命周期 |
|---|---|---|---|
| D1 活动配置 | 一致性 DTO 与最后成功生效的全局 Hash | P6 | 当前进程内存；不写 Configuration SQLite |
| D2 模型状态 | 各设备积分状态、随机种子、请求完成记录 | P2 | Generation 生命周期；未持久化证据不可跨重启声称 APPLIED |

## 3.2 领域数据模型

### 3.2.1 组件与模型数据责任

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
 Entry["ServiceHost / 进程入口"] --> Runtime["RuntimeCoordinator"]
 Runtime --> Sim["SimulationSource"]
 Runtime --> Rep["ReplaySource"]
 Sim --> Model["GeneratorModel Port"]
 Rep --> History["HistoryReader Port"]
 Runtime --> Batch["DataBatch / OutputCoordinator"]
 Batch --> Map["Mapping & Scalar Validation"]
 Map --> Fanout["Gateway Fan-out / 独立目标状态"]
 Fanout --> Gateway["GatewayClient / Gateway Proto：多个目标"]
 Entry --> GRPC["DataGeneratorGrpcServer / contracts Proto"]
 GRPC --> Runtime
 GRPC --> Config["ConfigManager"]
 GRPC --> Diag["DiagnoseService"]
 GRPC --> Metrics["MetricsService"]
 Diag --> Sim
 Diag --> Rep
 Diag --> Gateway
 Metrics --> Runtime
 Metrics --> Gateway
```

<p class="figure-caption">图 3-4 目标逻辑组件与调用依赖图</p>

<p class="table-caption">表 3-4 组件、职责和权威状态</p>

| 组件 | 职责 | 权威状态及边界 |
|---|---|---|
| `RuntimeCoordinator` | 调度当前唯一已配置数据来源，组织输出和运行停止 | 生命周期、运行纪元、执行状态 |
| `SimulationSource` | 以周期生成模拟数据 | 步序、仿真时间、模型实例 |
| `ReplaySource` | 按历史时间调度记录 | 来源游标、倍率、当前历史时间 |
| `GeneratorModel` | 生成一个设备或一组相关测点的数据 | 有限模型状态；两种实现 |
| `HistoryReader` | 按稳定顺序读取、验证历史记录 | 外部数据归历史源所有，Reader 不持有持久存储 |
| `OutputCoordinator` | 一对多映射展开、按 Gateway 分组、独立发送和交付裁决 | 按 Gateway/变量维护在途与确认状态；不承担下游消费 |
| `GatewayClient` | 调用 Gateway 的 Proto 客户端 | gRPC Channel、超时与明确响应 |
| `ConfigManager` | 读取 Configuration 当前 RuntimeConfig、业务校验与安全切换 | 活动全局 `config_hash`、重启要求、受影响模型与失败原因分离 |
| `DiagnoseService` | 主动分阶段诊断 | 检查项结果，不能修改生产业务状态 |
| `MetricsService` | 采集、聚合、只读查询 | 有界时间窗口及重启纪元 |
| `DataGeneratorGrpcServer` | 完整实现外置 Proto Server | 请求适配，不持有业务权威数据 |

### 3.2.2 统一领域契约

**领域对象及数量关系（规范性定义）：**

<p class="table-caption">表 3-5 统一领域契约</p>

| 对象 | 业务定义 | 标识与所有权 | 数量关系 |
|---|---|---|---|
| `Scenario` | 可版本化的生成/重放方案，定义来源、多个虚拟设备、测点与 Gateway 输出映射；不是运行中的任务 | `scenario_id` 唯一，`version` 标识不可变版本；配置为权威来源 | 一个 Scenario 可产生多次 Generation（历史上 1:N）；同一场景的活动并发仍受第 4 章容量限制 |
| `Generation` | 一次 `StartGeneration` 创建的运行实例，绑定一个确定的 Scenario 版本，负责统一调度该版本定义的全部 Device | 服务端生成全局唯一 `generation_id`；绑定的 `scenario_id/scenario_version` 运行期间不变 | 一个 Generation 对应一个 Scenario 版本，并管理其中 1..N 个 Device |
| `Device` | Scenario 定义的虚拟设备及其测点集合，不是实际 PLC，也不是 Gateway | `device_id` 在本服务内全局唯一；不同 Scenario 不得重定义同一设备；同一 Scenario 的不同版本允许保留同一设备 ID | 一个 Device 任一时刻最多关联一个活动 Generation；一个 Device 可有多个测点 |
| `OutputTarget` | Gateway 内一个可更新变量，是数据写入的最小唯一占用单元 | 复合键 `(gateway_id, variable_id)`；由活动 Generation 占有 | 一个源测点可映射多个**不同**目标；一个目标在一个 Scenario 版本内恰好出现一次，任一时刻最多由一个活动 Generation 占有 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 S["Scenario（当前任务定义）"] -->|"一个版本启动一次"| G["Generation（运行实例）"]
 G -->|"统一管理 1..N"| D["Device（虚拟设备）"]
 D -->|"包含 1..N"| P["Point（源测点）"]
 P -->|"映射 1..N 不同目标"| O["OutputTarget（Gateway 变量）"]
```

<p class="figure-caption">图 3-5 Scenario、Generation、Device 与输出目标关系</p>

说明：图中的 1..N 表示单次业务对象之间的关系；一个 Scenario 可跨时间产生多次 Generation，不授予同一设备并行生成的权限。

同一 `Device` 在多个版本中的定义是同一逻辑设备的版本演进，而非多个同时可运行的设备。`ListDevices/GetDevice` 返回按 `device_id` 唯一的逻辑设备视图；

其 `generation_id` 仅标识**当前活动归属**，未运行时为空，不能随意选择某个历史 Generation 填入。

**输出占用不变量：**

$$
K_{\mathrm{out}}=(\mathrm{gateway\_id},\mathrm{variable\_id})
$$

<p class="formula-caption">式（3-1）输出目标复合标识</p>

任意已生效 Scenario 版本内，映射集合中每个 `K_out` 只能出现一次；任意时刻，不同活动或仍持有未收敛写入资源的 Generation 的目标集合不得相交。

这里 `gateway_id` 和 `variable_id` 都是非空字符串，前者标识服务配置中的 Gateway 目标，后者标识该 Gateway 内变量；

组合唯一性不按 endpoint 字符串替代。跨 Scenario 配置允许声明相同目标，但不得同时运行占用；服务当前 `活动数据源=1` 的限制与此独立，不得取代目标占用验证。

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
 class DataPoint {
   +string device_id
   +string point_id
   +Scalar value
   +datetime source_time
 }
 class DataBatch {
   +string source_id
   +SourceKind kind
   +int sequence
   +datetime produced_at
   +DataPoint[] points
 }
 class ReplayRecord {
   +datetime historical_time
   +string stable_order_key
   +DataPoint point
 }
 class ConfigSnapshot {
   +string version
   +string origin
   +string status
 }
 DataBatch *-- "1..*" DataPoint
 ReplayRecord *-- DataPoint
```

<p class="figure-caption">图 3-6 数据输出与历史重放核心契约类图</p>

`source_time` 表示物理采样/历史来源时间；`produced_at` 表示本进程组批时间。若 Gateway Proto 没有对应时间字段，不得伪造接口支持，必须在元数据或本地进度中保存并注明对外时间限制。`DataBatch` 一经交给输出边界，内容不可变；输出失败不能修改既有样本。允许一个 `(device_id, point_id)` 扇出到多个**互不重复**的目标；同一 Scenario 版本内任一目标键恰有一条映射；每个 `(gateway_id, variable_id)` 在任一时刻只允许一个活动或尚未完成安全收敛的实例拥有写入权。数据源必须归属某个已配置 `scenario_id`，生成实例绑定 `scenario_version`。

## 3.3 状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Idle
    Idle --> Simulating: 授权 StartGeneration 模拟模式
    Idle --> Replaying: 授权 StartGeneration 重放模式
    Simulating --> Stopping: StopGeneration / 源结束
    Replaying --> Stopping: StopGeneration / 源结束
    Simulating --> Blocked: 目标资源或原生 I-O UNKNOWN
    Replaying --> Blocked: 目标资源或原生 I-O UNKNOWN
    Blocked --> Stopping: 禁止新的目标写入
    Stopping --> Idle: 在途资源安全收敛
```

<p class="figure-caption">图 3-7 Data Generator 来源互斥和目标隔离状态机</p>

业务来源一次仅允许一个活动 Generation；进程 READY 不表示 Generation 正在运行。UNKNOWN 下不得凭取消 Future 推断 Gateway I/O 已经终结。

## 3.4 错误类设计

<p class="table-caption">表 3-6 Data Generator 错误与恢复</p>

| 类型 | 处理与禁止行为 | 恢复证据 |
|---|---|---|
| 场景与配置 | 参数不合法则拒绝启动/Reload，保留最后生效配置和 Hash | 原子配置校验及明确 Reload 结果 |
| 模型或历史数据 | 非法物理状态、时间序列、值及类型拒绝输出 | 输入真值与模型约束独立复核 |
| Gateway 目标/权限 | 无 Lease、身份失配或权限不足时拒绝写入 | 授权和目标映射恢复 |
| 交付 UNKNOWN | 结果不确定时隔离该目标，禁止盲目重发或错报确认 | 原请求及底层资源安全核验 |
| 停机/重启 | 未终结 I-O 不报 CLOSED，不自动伪恢复生成状态 | 完整资源关闭与重建证据 |

## 3.5 组件协作

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
 participant R as RuntimeCoordinator
 participant S as SimulationSource<br/>/ ReplaySource
 participant O as OutputCoordinator
 participant G as Gateway A / B /<br/>... gRPC
 R->>S: next_batch(<br/>deadline)
 S-->>R: DataBatch
 R->>O: submit(DataBatch)
 O->>O: check mapping /<br/>validate scalar /<br/>bounded batch
 O->>G: 对每个 gateway_id<br/>独立<br/>UpdateVariables(<br/>values[])
 alt 明确确认
 G-->>O: acknowledged
 O-->>R: 仅该目标 CONFIRMED
 else 明确失败
 G-->>O: error
 O-->>R: 仅该目标 FAILED
 else 超时或未知
 G--xO: timeout/disconnect
 O-->>R: 仅该目标 UNKNOWN
 end
```

<p class="figure-caption">图 3-8 统一输出调用时序图</p>

# 4. 进程视图

**目录预检。** 最多八个工作协程领取逻辑网关，单网关顺序分页，领取后按页计时。逐项核对标识、类型和完整性，首错取消并回收同批任务。记录失败网关及异常原因，不放宽单页时限，不以部分成功投入。

## 4.1 模块生命周期状态机

Data Generator **服务进程**与每次 `Generation` 的生命周期严格分离。Common 的 `RuntimeState` 不包含 RUNNING 或 STOPPED：业务 Generation 的 RUNNING 只通过专用 `GetGeneration.actual_state` 报告，不能修改公共服务运行枚举。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
  [*] --> STARTING
  STARTING --> WAITING_CONFIG: Configuration 暂时不可达
  WAITING_CONFIG --> WAITING_CONFIG: 有界重试
  WAITING_CONFIG --> READY: 有效 DTO 且依赖就绪
  STARTING --> READY: 有效 DTO 且依赖就绪
  STARTING --> FAILED: 不可恢复的 DTO/初始化错误
  WAITING_CONFIG --> FAILED: 配置校验确认不可恢复
  READY --> DEGRADED: 运行依赖故障
  DEGRADED --> READY: 依赖已恢复
  READY --> STOPPING: 进程停止
  DEGRADED --> STOPPING: 进程停止
  WAITING_CONFIG --> STOPPING: 进程停止
  FAILED --> STOPPING: 受控清理
  STOPPING --> STOPPED: 所有资源安全收敛或到期明确隔离
  STOPPED --> [*]
```

<p class="figure-caption">图 4-1 服务进程生命周期与配置等待</p>

<p class="table-caption">表 4-1 模块生命周期状态机</p>

| 进程内部状态 | Common RuntimeState 可观测映射 | 不得混淆的业务边界 |
|---|---|---|
| STARTING、`WAITING_CONFIG` | `RUNTIME_STARTING` | 等待配置不代表已具备生成能力 |
| READY | `RUNTIME_READY` | 管理/查询就绪；没有自动启动 Generation |
| DEGRADED | `RUNTIME_DEGRADED` | 依赖局部故障，逐任务真实状态可查询 |
| FAILED | `RUNTIME_FAILED` | 不可恢复的启动/运行错误 |
| STOPPING | `RUNTIME_STOPPING` | 不承诺在途原生 I/O 已结算 |
| STOPPED | 进程已退出（无新 gRPC Status） | 不虚构公共 `RUNTIME_STOPPED` |
| Generation RUNNING/STOPPED/FAILED | 专用 Generation.actual_state | 不将 Generation 状态写入 Common RuntimeState |

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  A(["进程启动"]) --> B["Configuration.GetServiceRuntimeConfig"]
  B --> C{"Configuration 可达？"}
  C -->|否| D["WAITING_CONFIG：有界退避重试"]
  D --> B
  C -->|是| E{"DTO / 全局 Hash / 关联有效？"}
  E -->|否| F["FAILED：不可恢复的配置错误"]
  E -->|是| G["初始化管理 RPC 与运行资源"]
  G --> H(["READY：不自动 StartGeneration"])
```

<p class="figure-caption">图 4-2 Data Generator 冷启动与配置等待流程</p>

Configuration 暂时不可达时保持 `WAITING_CONFIG`，并有界退避重试；无有效 DTO 不进入 READY。配置内容不合法明确 FAILED，不能伪装为临时连接失败。退出时取消重试及释放已占用资源。等待期间不得创建 Generation 或更新 Gateway。

服务启动通过 Configuration.GetServiceRuntimeConfig 取得当前 Service、Task、实例、点表及场景配置；校验闭包合法后才能运行。运行期不自动对账、广播或重启场景；显式 Reload 时保护模型状态和在途目标租约，静态参数变更返回 `RESTART_REQUIRED`。

`DataGeneratorService.StartGeneration` 与 `StopGeneration` 是本设计定义的业务运行控制入口；`GetGeneration` 返回权威生成实例状态。它们不同于外部进程管理器启动/停止服务进程。按 `scenario_id` 选择已配置场景、绑定 `scenario_version` 后产生服务端 `generation_id`；合法停止必须保护未安全收敛的底层 I/O。场景编辑/删除不属于当前接口范围。

服务进程启动与数据源启动必须区分：**进程 READY 表示管理和查询能力就绪，不必代表 Gateway 已交付数据。** 服务启动后处于 READY、**不自动生成或重放**；

只有受理 `StartGeneration` 才启动已配置场景。`StopGeneration` 只影响指定实例、不停止服务进程。

进程重启后不自动重启先前运行的生成实例。进程重新启动时重新读取正式配置；无检查点的模拟状态与历史重放游标不自动恢复为崩溃前位置。

停止执行时，不得将取消 Future/Task 当作底层 I/O 已安全结束的证据。

### 4.2.2 退出流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["SIGTERM / 停止请求"]) --> B["关闭新 Generation 及 Gateway 租约申请"]
    B --> C["停止生成/回放任务"]
    C --> D["等待已发出的 Gateway RPC 真实结算"]
    D --> E{"所有原生 I/O 均安全收敛？"}
    E -->|是| F["释放 Gateway 目标租约及 Reader/连接"]
    F --> G(["STOPPED"])
    E -->|否| H["保留 UNKNOWN、目标隔离与归属记录"]
    H --> I["待实际 I/O 结算或 Gateway 租约 TTL 失效"]
    I --> F
```

<p class="figure-caption">图 4-3 Data Generator 安全退出与 Gateway I/O 所有权</p>

取消 Python Task/Future不等于RPC 已结束。停止返回只反映可证实状态；未结算目标不得重分配或将旧 UNKNOWN 重报成功。Generation 停止与整个进程退出是两个不同层级。

## 4.3 运行时执行单元与任务映射

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
 subgraph P["Data<br/>Generator<br/>单个 OS<br/>进程"]
  L["主 asyncio<br/>Event<br/>Loop /<br/>gRPC<br/>Server /<br/>调度协调"]
  C["Config<br/>Manager"]
  D["Diagnose<br/>Task /<br/>有界并发"]
  M["Metrics<br/>Sampler /<br/>窗口"]
  R["单来源执行<br/>Task"]
  B["有界<br/>DataBatch<br/>缓冲"]
  O["Gateway<br/>Fan-out /<br/>各目标独立<br/>有界在途"]
  L --> R --> B --> O
  L --> C
  L --> D
  L --> M
 end
 R --> H["历史数据源<br/>或纯计算模型"]
 O --> G["多个<br/>Industrial<br/>Gateway"]
```

<p class="figure-caption">图 4-4 目标运行时结构（异步执行单元，不等同 OS 线程）</p>

<p class="table-caption">表 4-2 Task、资源与所有权</p>

| 运行实体 | 创建者 | 所有资源 | 结束条件 |
|---|---|---|---|
| Server Task | ServiceHost | Server Listener、在途 RPC | 停止准入、在途请求收敛 |
| Source Task | RuntimeCoordinator | 模型/历史 Reader、时间游标 | 完成、主动停止或异常 |
| Output Task | RuntimeCoordinator | 逐设备最新快照槽、gRPC Channel、在途写入 | 不再受理并处理/明确终结在途 |
| Diagnose Tasks | DiagnoseService | 临时读取与测试连接 | 截止时间或全部检查结束且资源安全 |
| Metrics Sampler | MetricsService | 定时 Task、固定窗口缓存 | 服务停止 |
| Config Activation | ConfigManager | 目标闭包、已激活代际与受影响源 | 校验失败保留旧代际，安全热更新或重启后收敛 |

采用**一个活动生成实例，对应一个活动数据源**（模拟或重放），使输出点所有权唯一。若未来要支持多来源并行，必须先定义设备/点位的冲突裁决与统一时间顺序，不承诺其并发写入能力。

## 4.4 并发、同步与调度

**启动、停止与配置变更的目标占用裁决：** `StartGeneration` 在同一串行化控制边界中解析不可变 Scenario 版本，计算全部 `(gateway_id,variable_id)`，先检查设备活动归属及目标占用，后原子预留全部 Device 和目标键，再开始来源与 Gateway I/O；

任意冲突导致整次启动拒绝且不创建可运行的部分实例。并发请求不能分别通过检查后重复占用。`StopGeneration` 先禁止新数据输出，等待已提交 I/O 安全收敛或可信隔离，再原子释放设备/目标占用；

超时返回未收敛状态并保留冲突保护。Service 调和目标修订时校验新旧配置和运行实例占用，不得把目标重新分配给另一活动 Generation；被替换版本的实例绑定与保留遵照 §9.3。

模拟源步序满足 $t_n=n\Delta t$、$n\geq1$，调度间隔配置为 `interval_seconds`。当单步运行超过周期时，同一模型不得重入；执行下一步前报告滞后并采取显式策略（为不补偿、逐步继续），不能为追赶时间发起重叠计算。

历史记录以 `source_timestamp` 和稳定排序键确定顺序。沿用 §1.1.2.3 的唯一记号：$t_i$ 为原始历史时间、$T_0$ 为重放启动时的单调时钟读数、$T_i$ 为计划发送的单调时刻、$r>0$ 为倍率；不得再把 $T_i$ 改写成历史源时标或改用未说明的墙钟 $W_i$：

$$
T_i=T_0+\frac{t_i-t_0}{r}
$$

<p class="formula-caption">式（4-1）历史重放单调时钟调度（与式（1-1）一致）</p>

同时间戳按稳定键顺序发送；禁止在没有重放确认策略的情况下重新发送结果不确定的批次。默认一次性重放、不循环。速率超过处理能力时记录 `lag` 并阻塞上游读取；不无界缓存或跳过记录。

<p class="table-caption">表 4-3 容量与背压设计</p>

| 资源 | 界限 | 达上限行为 |
|---|---|---|
| 活动数据源 | 同设备同时仅 1 个活动来源 | 拒绝第二来源启动，报告配置冲突 |
| 模拟输出 | 每设备一个在途、一个最新待发 | 按设备覆盖并计数，保留单次 RPC 点数上限 |
| Gateway 在途 RPC | `output.max_inflight`，每 Gateway 默认 1，总量有界 | 仅阻塞相应 Gateway；全局上限用尽时暂停来源，禁止同目标无序覆盖 |
| 历史读取批量 | `replay.read_batch_size` 上限 | 分批流式读取 |
| 诊断并发 | `diagnose.max_concurrent` | 明确拒绝超量请求 |
| 指标窗口与标签 | `metrics.window_seconds`、`max_series` | 限制新标签，记录溢出统计 |
| 全局配置 Hash 状态 | Configuration 当前全局 `config_hash` 与本服务内存活动全局 `config_hash` 分别记录 | 校验失败保留旧内存配置，不自动调和或发布 |

## 4.5 资源管理与故障恢复

**重启与租约。** 通信暂时中断只允许原持有人按原令牌续租探测。权威租约失效后原 Generation 停止输出，不得复用旧令牌、重发未知批次或绕过互斥。

先确认在途调用终结及旧权属释放，再经授权显式启动新 Generation，重新核对变量、申请全部租约、回读模式及远控状态。核验三协议读数重新有效和下游持续推进。分别记录自动重连与显式重启。

<p class="table-caption">表 4-4 异常裁决矩阵</p>

| 异常 | 业务结果 | 恢复要求 |
|---|---|---|
| 模型 NaN/Inf、公式域错误 | 该周期失败，不发送错误值 | 修复配置后重新启动源 |
| 历史源暂时失联 | 重放停止/故障，保留已确认位置 | 不从未确认位置盲重放 |
| Gateway 明确拒绝 | 本批 FAILED | 记录原因，停止受影响来源或按明确策略处理 |
| Gateway RPC 超时/连接中断 | 本批 UNKNOWN | 不默认再次发送；控制未收敛在途 I/O |
| Metrics 不可用 | 指标 UNKNOWN/STALE | 记录采集错误，不停止有效业务源 |
| Diagnose 失败 | 该诊断失败 | 不修改正常生成源 |
| Configuration 不可达或 Reload 校验失败 | 冷启动不得 READY；运行期保留活动修订 | 不篡改已生效模型，报告实际错误 |
| 运行进程崩溃 | 不确定批次不保证交付 | 重启从配置开始，明确非断点恢复 |

## 4.6 模型执行与调度

场景建立时按映射顺序预编译源点索引与目标，替换场景时整体重建。生成进程先冻结启动对象，再启动运行记录线程。运行中保持既定的最新值覆盖及在途责任。

每次启动使用新代标识，初始化模型并独占目标。输入按运行代、调用方和请求身份匹配，校验指纹、值域与截止时刻。入口和安装均不得接受过期输入。

内存上限每代 10000 个身份，终态至少保留 60 秒并覆盖有效期，未决身份不淘汰。没有可回收项时明确拒绝。跨代请求不能修改新模型，停机不续算。

模拟场景的外部 CSV 源按独立输入规则读取，不保存运行产生的控制历史或模型轨迹。

模型单线程不可重入，推进与网络交付解耦。每个设备最多一个在途完整快照和一个可覆盖的待发快照。模型每次生成新快照即替换未发旧值并计数。

设备独立串行发送，保持原生在途上限和目标租约。发送恢复时只选最新可用步，跳过关闭周期，不补发。停止和租约丢失后禁止启动后批，旧任务收束前不复用目标。发送失败、快照被覆盖、安装结果与独立反馈分别统计。

每个完整模型步只提交一条运行记录，包含步号、起止、设备数和覆盖计数。各设备仅保留最新待发快照，不要求中间步全部交付。

## 4.7 模拟设备发送任务的生命周期

每代按有映射的设备建立独立发送任务和唤醒事件，复用至本代结束。任务只读取本设备最新的完整快照。唤醒可以合并，覆盖与到期分别计数。发送前复核代次状态、失败信号和周期期限。停机、失败和租约丢失时收束全部发送任务，不跨代复用。固定数值范围的随机点保留类型及边界校验，布尔点和非固定范围沿用原随机序列。

300 设备测试保留原有逐轮、逐设备、同序和租约断言。分开记录调度跳步、过期未发、覆盖及停机前已交付的批次，不用补发恢复计数。

## 4.8 模型推进和遥测交付

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
A["模型步开始"] --> B["校验本代输入和设备期限"]
 B --> C["安装有效目标，推进模型"]
 C --> D["形成设备快照"]
 D --> E["下一模型步"]
 D -.-> F["设备独立发送任务"]
 F --> G{"已有未发送快照？"}
 G -->|是| H["保留最新完整快照，记录覆盖"]
 G -->|否| I["向网关交付"]
 H --> I
```

<p class="figure-caption">图 4-5 模型推进和遥测交付</p>

安装、模型输出、实际发送、网关可见与采集读回分别计时。未发送的中间快照不能构成独立反馈。

# 5. 开发视图

## 5.1 工程目录结构

历史读取端口传入授权根目录与相对路径，`csv_history` 在读取前解析实际路径并检查目录边界。场景领域对象不解析文件。物理模型输出由 `output_mapping` 完成 IEC104 单点、标度与浮点值投影，保持原舍入和越界拒绝规则。

场景调度器持有步序和输入快照，模型只按给定时间步推进状态。适配器负责外部时间源与协议读写。重置后按相同种子、初态、输入及步长逐步比较输出，不以墙钟耗时替代模拟时间。

按仿真运行需要裁剪。物理模型独立于调度和外部读写，步长、初态、输入序列和随机种子一致时须保持结果可复现。

`src/data_generator` 的职责按下列源文件划分；模型实现实际位于 `domain/services`，不得把目前不存在的 `assembly.py` 与 `infrastructure/config` 作为已实现事实。

```text
src/data_generator/
├── application/
│   ├── model/
│   ├── ports/
│   │   ├── __init__.py
│   │   ├── gateway_rpc.py
│   │   ├── history.py
│   │   ├── output.py
│   ├── __init__.py
│   ├── models.py
│   ├── output_coordinator.py
│   ├── output_mapping.py
│   ├── physical_engine.py
│   ├── replay.py
│   ├── runtime.py
│   ├── runtime_config.py
│   ├── settings.py
│   └── simulation.py
├── domain/
│   ├── services/
│   │   ├── __init__.py
│   │   ├── bess.py
│   │   ├── common.py
│   │   ├── grid.py
│   │   ├── inputs.py
│   │   ├── ppc.py
│   │   ├── pv.py
│   │   ├── random.py
│   │   ├── turbine.py
│   │   └── weather.py
│   ├── __init__.py
│   ├── model.py
│   └── scenario.py
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/
│   │   │   ├── __init__.py
│   │   │   ├── grpc_auth.py
│   │   │   ├── server.py
│   │   │   └── service.py
│   │   ├── outbound/
│   │   │   ├── __init__.py
│   │   │   ├── csv_history.py
│   │   │   ├── gateway.py
│   │   │   ├── gateway_rpc.py
│   │   └── __init__.py
│   ├── __init__.py
│   ├── gateway_auth.py
│   ├── metrics.py
│   └── runtime_config.py
├── __init__.py
└── main.py
```

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    ENTRY["main / assembly"] --> APP["application 生成/回放"]
    ENTRY --> INF["infrastructure adapters"]
    APP --> D["domain"]
    APP --> P["application/ports"]
    INF -.->|"实现"| P
    INF --> C["contracts"]
    INF --> CORE["core.configuration / Core 基础层"]
```

<p class="figure-caption">图 5-1 Data Generator 目标代码依赖方向</p>

模型算法属于 Application 的 model 子包，领域类型归 Domain，外部 Adapter 归 Infrastructure。

Application 负责 Generation、时间步和批次，不直接依赖 Protobuf 或 Gateway Stub；

输出 Port 唯一位于 `application/ports/output.py`。历史 Reader、随机源和物理模型各自实现明确职责，不建立第二输出协调路径。

**仿真执行的输入边界**：DataGeneratorService.UpdateVariables 接受 `generation_id,device_id,request_id,values[]` 的可写模型 INPUT 变更并执行整批原子、请求幂等语义。

G2 按设备协议帧创建本地输入请求。测试直接注入只用于场景条件，不作为控制通过证据。对于模型已受理但尚未越过 `effective_step` 的响应只能报告已接受，不得伪报最终执行。

Data Generator 的领域模型、生成和回放仍与协议 Server 和 Commander 短期查询隔离。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 分层职责与对应验证</p>

| 分层和组件 | 规范性责任 | 对应测试与验收 |
|---|---|---|
| Domain ModelState / DataBatch | 状态、单位、时步、质量及物理算法不变量 | TC-01、TC-02，固定种子与数值复核 |
| Application GenerationManager | Generation 启停、互斥、状态、请求级去重 | TC-01、TC-03，重复和非法请求 |
| Application SimulationCoordinator | 同步时步、模型激励与输出身份 | TC-01，风光储及电网模型 |
| Application HistoryReplayEngine | Reader 游标、排序、倍速和故障归属 | TC-02，重复时戳和不合法记录 |
| Application GatewayOutputCoordinator | Lease、映射、多 G2 目标和 UNKNOWN 隔离 | TC-01、TC-02，真实 Gateway |
| Infrastructure ConfigurationClient | 强类型 DTO、全局 Hash 与受控连接 | TC-03，Configuration 与 Reload |
| Infrastructure GatewayRpcClient | ClaimTargets/UpdateVariables 真实 wire | TC-01、TC-02，独立协议读取 |
| Infrastructure gRPC inbound | 专属九项和 Common 九项的实装入口 | TC-03、TC-04，Descriptor、鉴权与 Watch |

## 5.3 静态依赖方向与端口实现

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
 class SourcePort {
  <<interface>>
  +next_batch() DataBatch
  +close()
 }
 class GeneratorModel {
  <<interface>>
  +validate(params)
  +generate(time, inputs) ScalarMap
 }
 class HistoryReader {
  <<interface>>
  +iterate_records(range)
  +close()
 }
 class SimulationSource
 class ReplaySource
 class RandomModel
 class PhysicalModel
 SourcePort <|.. SimulationSource
 SourcePort <|.. ReplaySource
 SimulationSource --> GeneratorModel
 ReplaySource --> HistoryReader
 GeneratorModel <|.. RandomModel
 GeneratorModel <|.. PhysicalModel
```

<p class="figure-caption">图 5-2 数据来源与模型的端口关系类图</p>

生成入口为 `RandomModel` 和 `PhysicalModel`。代数计算、随机风场与必要的状态演化均在 `PhysicalModel` 的明确设备子模型内完成，不新增静态/有状态两个生成类别。物理计算关系的具体公式/查表从已配置的受控模型类型和参数中选择，**不得以直接 `eval` 任意表达式实现**。

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-2 运行时任务与源码责任映射</p>

| 运行任务/资源 | 应用和技术实现 | 所有权及禁止行为 |
|---|---|---|
| Generation 周期任务 | SimulationCoordinator / 物理或随机模型 Adapter | 单 Generation 时步不重入，模型状态仅由所属任务修改 |
| 历史重放任务 | HistoryReplayEngine / HistoryReaderPort Adapter | Reader 游标及文件句柄按 Generation 所有权回收 |
| Gateway 输出任务 | GatewayOutputCoordinator / GatewayRpcClient | 租约有效才写，未知底层 I/O 不解除冲突隔离 |
| 管理 gRPC/Watch | gRPC inbound / Metrics / ConfigManager | 不在只读查询中触发新模型时步与 Gateway 写入 |
| 配置安全 Reload | ConfigManager / ConfigurationClient | 活动 DTO 和 Hash 仅在确证切换完成后一起更新 |

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 subgraph Host["受控联调主机 / 测试网络"]
  DG["Data Generator 进程"]
  GW["Industrial Gateway G2 进程"]
  CLI["CLI / 管理端"]
  CFG["Configuration Service 独立服务"]
  CLI -->|"按 contracts gRPC"| DG
  CFG -->|"正式 RuntimeConfig 与全局 config_hash"| DG
  DG -->|"Gateway gRPC"| GW
 end
 HS["历史文件/数据库"] -->|"只读读取"| DG
 GW -->|"工业协议 Server 数据"| T["测试上位机"]
```

<p class="figure-caption">图 6-1 Data Generator 部署与通信依赖</p>

运行中的配置闭包由 Configuration.GetServiceRuntimeConfig 当前结构化 Service/Task/设备/点表资源组成，不加载旧 YAML 文件目录或自动推导设备模板文件名。

## 6.2 配置、资源和故障域

<p class="table-caption">表 6-1 节点、依赖、故障域</p>

| 元素 | 部署与安全要求 | 失效影响 |
|---|---|---|
| Data Generator | 独立进程，外部进程管理器监护；一个实例独占运行时配置 | 当前来源停止；不影响真实 PLC |
| Industrial Gateway | 独立服务，提供正式目标测量注入与状态查询接口 | 输出遵守 Gateway 专用 RPC 的租约、身份和执行约束；按专用协议核验能力 |
| 历史数据源 | 可为本地受控文件或外部数据存储，由 Reader 适配；只读权限 | 仅历史重放不可用 |
| 管理客户端 | 访问 Data Generator Server，认证与授权由统一安全策略控制 | 管理不可用不代表生成已停止 |
| 网络 | 端点与网络边界配置决定；同机不同容器的 loopback 不共用 | 配置错误导致连接失败 |
| Configuration Service | 全局 SQLite 配置唯一持久权威；Data Generator 只读 DTO | 首次冷启动等待或拒绝 READY；运行保持已生效内存配置 |

不直接连接任何真实 PLC。历史来源具体产品、现场集群部署、认证材料分发由部署项目确定，设计不假定某一种数据库已经存在。

# 7. 对外接口与通信契约

## 7.1 接口分类与责任

<p class="table-caption">表 7-1 服务接口角色和契约权威</p>

| 接口 | 本模块角色 | 规模/关键操作 | 冻结权威和副作用 |
|---|---|---|---|
| CommonService | gRPC Server | 九项；Watch 为 Streaming | Common 统一接口；只读操作不得触发模型步进 |
| DataGeneratorService | gRPC Server | 九项 Unary | 本章 §7.2 专用接口 |
| ConfigurationService | gRPC Client | GetServiceRuntimeConfig | Configuration Service；只读一致性 DTO 与全局 Hash |
| IndustrialGatewayService | gRPC Client | ClaimTargets、UpdateVariables、只读查询 | 冻结 Gateway 专用契约；租约后测量注入，不能触发 Commander |

## 7.2 专用接口契约

以下完整 Protobuf 定义是 Data Generator 专用服务的**正式目标线协议契约**，由本模块业务需求、Gateway 出站调用及 Common 公共契约共同约束，而非对当前 `src/contracts` 的整理。

字段号、类型、`repeated`、`optional` 和 RPC 流模式均具规范性；公共消息仅引用 Common，不复制定义。

```protobuf
syntax = "proto3";
package windhub.data_generator;
import "contracts/common.proto";
import "google/protobuf/timestamp.proto";
message ListDevicesRequest {
  string filter = 1; uint32 page_size = 2; string page_token = 3;
}
message Device {
  string device_id = 1; string protocol = 2; string endpoint = 3;
  string generation_id = 4; string actual_state = 5;
}
message ListDevicesResponse { repeated Device devices = 1; string next_page_token = 2; }
message GetDeviceResponse { Device device = 1; }
message ListScenariosRequest { uint32 page_size = 1; string page_token = 2; }
message Scenario {
  string scenario_id = 1; string active_version = 2;
  repeated string available_versions = 3; repeated string device_ids = 4;
  string description = 5;
}
message ListScenariosResponse {
  repeated Scenario scenarios = 1; string next_page_token = 2;
}
message Generation {
  string generation_id = 1; string scenario_id = 2; string scenario_version = 3;
  string desired_state = 4; string actual_state = 5;
  google.protobuf.Timestamp started_at = 6; string last_error = 7;
}
message GetGenerationResponse { Generation generation = 1; }
message StartGenerationRequest {
  string scenario_id = 1; optional string scenario_version = 2;
  string expected_revision = 3;
}
message StartGenerationResponse {
  string generation_id = 1; bool accepted = 2; string actual_state = 3;
  string error_code = 4; string message = 5;
}
message StopGenerationRequest { string generation_id = 1; string expected_revision = 2; }
message StopGenerationResponse {
  bool accepted = 1; string actual_state = 2; string error_code = 3;
  string message = 4;
}
message ListVariablesRequest {
  string generation_id = 1;
  string device_id = 2;
  uint32 page_size = 3;
  string page_token = 4;
}
message ModelVariable {
  string point_id = 1;
  string business_point_id = 2;
  string data_type = 3;
  string unit = 4;
  string role = 5;
  bool writable = 6;
  optional double minimum = 7;
  optional double maximum = 8;
  string description = 9;
  string source = 10;
}
message ListVariablesResponse {
  repeated windhub.data_generator.ModelVariable variables = 1;
  string next_page_token = 2;
  string point_table_version = 3;
  string generation_state = 4;
}
message VariableUpdate {
  string point_id = 1;
  windhub.common.ScalarValue value = 2;
}
message UpdateVariablesRequest {
  string generation_id = 1;
  string device_id = 2;
  string request_id = 3;
  repeated windhub.data_generator.VariableUpdate values = 4;
}
message UpdateVariablesResponse {
  bool accepted = 1;
  uint64 effective_step = 2;
  string error_code = 3;
  string message = 4;
  string request_id = 5;
}

// Read-only request-scoped physical-step completion evidence.
message GetInputExecutionRequest {
  string generation_id = 1;
  string request_id = 2;
}
message GetInputExecutionResponse {
  string request_id = 1;
  string state = 2; // PENDING, APPLIED or UNKNOWN.
  uint64 effective_step = 3;
}

service DataGeneratorService {
  rpc ListDevices(ListDevicesRequest) returns (ListDevicesResponse);
  rpc GetDevice(windhub.common.ObjectId) returns (GetDeviceResponse);
  rpc ListScenarios(ListScenariosRequest) returns (ListScenariosResponse);
  rpc GetGeneration(windhub.common.ObjectId) returns (GetGenerationResponse);
  rpc StartGeneration(StartGenerationRequest) returns (StartGenerationResponse);
  rpc StopGeneration(StopGenerationRequest) returns (StopGenerationResponse);
  rpc ListVariables(ListVariablesRequest) returns (ListVariablesResponse);
  rpc UpdateVariables(UpdateVariablesRequest) returns (UpdateVariablesResponse);
  rpc GetInputExecution(GetInputExecutionRequest) returns (GetInputExecutionResponse);
}
```

<p class="table-caption">表 7-2 Data Generator 专用接口字段及约束（76 项）</p>

| 接口/消息 | 字段（编号） | 类型 | 单位 | 合法值与判定 | 错误及副作用 |
|---|---|---|---|---|---|
| `ListDevicesRequest` | `filter` (1) | `string` | — | 受控白名单过滤，空表示本客户端可见全集 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListDevicesRequest` | `page_size` (2) | `uint32` | 条 | 0 使用已配置默认页大小，非零有上限 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListDevicesRequest` | `page_token` (3) | `string` | — | 与过滤、身份和稳定快照绑定的不透明游标 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Device` | `device_id` (1) | `string` | — | 实际配置中受权且属于当前 Generation 的设备 ID | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Device` | `protocol` (2) | `string` | — | 与有效模拟设备/点表一致的协议 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Device` | `endpoint` (3) | `string` | — | 模拟设备展示或对应 Gateway 地址，不作为唯一设备身份 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Device` | `generation_id` (4) | `string` | — | 服务端创建、唯一且归属当前授权客户端/运行场景 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Device` | `actual_state` (5) | `string` | — | 真实 Generation/设备运行状态，不将 accepted 当 RUNNING | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListDevicesResponse` | `devices` (1) | `repeated Device` | — | 实际场景绑定设备，分页结果不得造假；返回序列受有界限制，不能静默改变映射 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListDevicesResponse` | `next_page_token` (2) | `string` | — | 无后续时空串，否则必须和本查询匹配 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `GetDeviceResponse` | `device` (1) | `Device` | — | 完整匹配真实设备，不存在时 `NOT_FOUND` | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListScenariosRequest` | `page_size` (1) | `uint32` | 条 | 0 使用已配置默认页大小，非零有上限 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListScenariosRequest` | `page_token` (2) | `string` | — | 与过滤、身份和稳定快照绑定的不透明游标 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Scenario` | `scenario_id` (1) | `string` | — | 非空且必须引用已配置的场景 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Scenario` | `active_version` (2) | `string` | — | 场景当前正式选用的版本 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Scenario` | `available_versions` (3) | `repeated string` | — | 已配置且可用的有序版本列表，不得包含未定义版本；返回序列受有界限制，不能静默改变映射 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Scenario` | `device_ids` (4) | `repeated string` | — | 已配置场景中的设备集合，元素不得重复或越权；返回序列受有界限制，不能静默改变映射 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Scenario` | `description` (5) | `string` | — | 场景/变量公开说明，不允许泄漏凭据和私有路径 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListScenariosResponse` | `scenarios` (1) | `repeated Scenario` | — | 必须满足有效场景、身份、点表和类型化输入完整性，不能以默认标量造假；返回序列受有界限制，不能静默改变映射 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListScenariosResponse` | `next_page_token` (2) | `string` | — | 无后续时空串，否则必须和本查询匹配 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Generation` | `generation_id` (1) | `string` | — | 服务端创建、唯一且归属当前授权客户端/运行场景 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Generation` | `scenario_id` (2) | `string` | — | 非空且必须引用已配置的场景 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Generation` | `scenario_version` (3) | `string` | — | optional presence；未指定选择场景当前 `active_version`，显式版本必须存在 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Generation` | `desired_state` (4) | `string` | — | 业务启停期望与当前实际状态独立 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Generation` | `actual_state` (5) | `string` | — | 真实 Generation/设备运行状态，不将 accepted 当 RUNNING | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Generation` | `started_at` (6) | `google.protobuf.Timestamp` | UTC | 真正进入本次 Generation 的 UTC 启动时刻；未启动不能伪造 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `Generation` | `last_error` (7) | `string` | — | 最近真实错误文本，空表示无错误 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `GetGenerationResponse` | `generation` (1) | `Generation` | — | 必须满足有效场景、身份、点表和类型化输入完整性，不能以默认标量造假 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `StartGenerationRequest` | `scenario_id` (1) | `string` | — | 非空且必须引用已配置的场景 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StartGenerationRequest` | `scenario_version` (2) | `optional string` | — | optional presence；未指定选择场景当前 `active_version`，显式版本必须存在；必须使用 presence 区分缺省与显式值 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StartGenerationRequest` | `expected_revision` (3) | `string` | — | Generation 业务级修订前置条件；与 Configuration 全局 Hash 不是同一版本 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StartGenerationResponse` | `generation_id` (1) | `string` | — | 服务端创建、唯一且归属当前授权客户端/运行场景 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StartGenerationResponse` | `accepted` (2) | `bool` | — | 表示本层请求受理，不表示模型步完成/Gateway 已接收/下游工业读回；proto3 非 optional bool 不支持 presence | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StartGenerationResponse` | `actual_state` (3) | `string` | — | 真实 Generation/设备运行状态，不将 accepted 当 RUNNING | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StartGenerationResponse` | `error_code` (4) | `string` | — | 明确拒绝/错误，不能用空码伪报成功 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StartGenerationResponse` | `message` (5) | `string` | — | 受控脱敏错误说明 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StopGenerationRequest` | `generation_id` (1) | `string` | — | 服务端创建、唯一且归属当前授权客户端/运行场景 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StopGenerationRequest` | `expected_revision` (2) | `string` | — | Generation 业务级修订前置条件；与 Configuration 全局 Hash 不是同一版本 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StopGenerationResponse` | `accepted` (1) | `bool` | — | 表示本层请求受理，不表示模型步完成/Gateway 已接收/下游工业读回；proto3 非 optional bool 不支持 presence | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StopGenerationResponse` | `actual_state` (2) | `string` | — | 真实 Generation/设备运行状态，不将 accepted 当 RUNNING | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StopGenerationResponse` | `error_code` (3) | `string` | — | 明确拒绝/错误，不能用空码伪报成功 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `StopGenerationResponse` | `message` (4) | `string` | — | 受控脱敏错误说明 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `ListVariablesRequest` | `generation_id` (1) | `string` | — | 服务端创建、唯一且归属当前授权客户端/运行场景 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListVariablesRequest` | `device_id` (2) | `string` | — | 必须属于给定 `generation_id` 的设备，缺失或错配明确拒绝 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListVariablesRequest` | `page_size` (3) | `uint32` | 条 | 0 使用已配置默认页大小，非零有上限 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListVariablesRequest` | `page_token` (4) | `string` | — | 与过滤、身份和稳定快照绑定的不透明游标 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `point_id` (1) | `string` | — | 有效 PointTable 中唯一业务或协议映射点，必须按该消息的点 ID 作用域核对 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `business_point_id` (2) | `string` | — | 必须由正式业务点映射，协议点与业务点 1:1 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `data_type` (3) | `string` | — | 和 ScalarValue、模型变量内部类型一致 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `unit` (4) | `string` | — | 当前变量已登记的工程单位，校验量纲与输入边界 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `role` (5) | `string` | — | INPUT/STATE/OUTPUT 等模型登记角色；只有明确可写 INPUT 允许外部更新 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `writable` (6) | `bool` | — | 仅公开可更新 INPUT，非 INPUT 必须 false；不能根据权限查询提升模型变量角色；proto3 非 optional bool 不支持 presence | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `minimum` (7) | `optional double` | 该变量 unit | optional 数值下界，存在时须有限且不大于 maximum；必须使用 presence 区分缺省与显式值 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `maximum` (8) | `optional double` | 该变量 unit | optional 数值上界，存在时须有限且不小于 minimum；必须使用 presence 区分缺省与显式值 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `description` (9) | `string` | — | 场景/变量公开说明，不允许泄漏凭据和私有路径 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ModelVariable` | `source` (10) | `string` | — | 注册的物理/随机/回放来源标识，不允许任意执行字符串 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListVariablesResponse` | `variables` (1) | `repeated windhub.data_generator.ModelVariable` | — | 只返回该 Generation/设备真实有效的变量元数据，稳定分页；返回序列受有界限制，不能静默改变映射 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListVariablesResponse` | `next_page_token` (2) | `string` | — | 无后续时空串，否则必须和本查询匹配 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListVariablesResponse` | `point_table_version` (3) | `string` | — | 已绑定 Generation 的点表身份；不能因运行期配置变化静默切换 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `ListVariablesResponse` | `generation_state` (4) | `string` | — | 真实运行状态，必须与 Generation 对象一致 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `VariableUpdate` | `point_id` (1) | `string` | — | 有效 PointTable 中唯一业务或协议映射点，必须按该消息的点 ID 作用域核对 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `VariableUpdate` | `value` (2) | `windhub.common.ScalarValue` | — | 必须满足有效场景、身份、点表和类型化输入完整性，不能以默认标量造假 | 无权限、缺少对象或非法分页显式拒绝，查询无写入副作用 |
| `UpdateVariablesRequest` | `generation_id` (1) | `string` | — | 服务端创建、唯一且归属当前授权客户端/运行场景 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `UpdateVariablesRequest` | `device_id` (2) | `string` | — | 实际配置中受权且属于当前 Generation 的设备 ID | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `UpdateVariablesRequest` | `request_id` (3) | `string` | — | 调用者生成且在 Generation 范围内稳定去重；响应丢失同 ID 查询 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `UpdateVariablesRequest` | `values` (4) | `repeated windhub.data_generator.VariableUpdate` | — | 非空且点 ID 不重复，所有元素均为本 Generation 当前设备可写 INPUT，合法才整批原子受理；返回序列受有界限制，不能静默改变映射 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `UpdateVariablesResponse` | `accepted` (1) | `bool` | — | 表示本层请求受理，不表示模型步完成/Gateway 已接收/下游工业读回；proto3 非 optional bool 不支持 presence | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `UpdateVariablesResponse` | `effective_step` (2) | `uint64` | 模型步 | 仅受理时给出约定计划生效步，最终生效必须另由 GetInputExecution 的 APPLIED 证明 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `UpdateVariablesResponse` | `error_code` (3) | `string` | — | 明确拒绝/错误，不能用空码伪报成功 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `UpdateVariablesResponse` | `message` (4) | `string` | — | 受控脱敏错误说明 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `UpdateVariablesResponse` | `request_id` (5) | `string` | — | 调用者生成且在 Generation 范围内稳定去重；响应丢失同 ID 查询 | 校验/修订/权限错误拒绝，不更改已生效 Generation；已受理操作须可按 ID 查询 |
| `GetInputExecutionRequest` | `generation_id` (1) | `string` | — | 服务端创建、唯一且归属当前授权客户端/运行场景 | 没有完成证据只能 PENDING/UNKNOWN；跨调用者请求拒绝 |
| `GetInputExecutionRequest` | `request_id` (2) | `string` | — | 调用者生成且在 Generation 范围内稳定去重；响应丢失同 ID 查询 | 没有完成证据只能 PENDING/UNKNOWN；跨调用者请求拒绝 |
| `GetInputExecutionResponse` | `request_id` (1) | `string` | — | 调用者生成且在 Generation 范围内稳定去重；响应丢失同 ID 查询 | 没有完成证据只能 PENDING/UNKNOWN；跨调用者请求拒绝 |
| `GetInputExecutionResponse` | `state` (2) | `string` | — | GetInputExecution 返回 PENDING/APPLIED/UNKNOWN，必须根据模型执行证据 | 没有完成证据只能 PENDING/UNKNOWN；跨调用者请求拒绝 |
| `GetInputExecutionResponse` | `effective_step` (3) | `uint64` | 模型步 | 仅模型输入真实生效的时步；未应用时零值不能说明 APPLIED | 没有完成证据只能 PENDING/UNKNOWN；跨调用者请求拒绝 |

专用 Proto 无独立 enum，string 状态只能使用需求和本章定义的有限合法集合；未定义或不支持值不得视为成功。

DataGeneratorService 的九项 Unary RPC 按下表对应业务对象与执行责任；所有方法必须满足正式请求、响应及副作用契约。

<p class="table-caption">表 7-3 DataGeneratorService 方法与实现映射</p>

| RPC | 请求与关键字段 | 响应与关键字段 | 设计实现位置 | 需求/用例及边界 |
|---|---|---|---|---|
| `ListDevices` | `ListDevicesRequest(filter, page_size, page_token)` | `ListDevicesResponse(devices[], next_page_token)` | §3.2 设备视图、§4.1 查询快照、§5.1 gRPC Adapter | UR-04、DG-SC-007；设备必须属于当前配置/运行视图，分页稳定 |
| `GetDevice` | `common.ObjectId(id)` | `GetDeviceResponse(device)` | §3.2、§5.1 | UR-04、DG-SC-007；不存在返回 `NOT_FOUND` |
| `ListScenarios` | `ListScenariosRequest(page_size, page_token)` | `ListScenariosResponse(scenarios[], next_page_token)` | §3.2 配置来源视图、§9.1 | UR-04、DG-SC-007；读取已配置场景清单，不附加编辑/创建场景能力 |
| `GetGeneration` | `common.ObjectId(id)` | `GetGenerationResponse(generation)` | §3.2、§4.2 | UR-04、DG-SC-007；真实 generation 状态，未知 ID 不伪造 |
| `StartGeneration` | `StartGenerationRequest(scenario_id, optional scenario_version, expected_revision)` | `StartGenerationResponse(generation_id, accepted, actual_state, error_code, message)` | §3.2、§4.2、§8.4 | UR-04、DG-SC-007；指定已配置场景启动生成/重放，必须校验版本/互斥，接受不等于已经运行 |
| `ListVariables` | `ListVariablesRequest(generation_id, device_id, page_size, page_token)` | `ListVariablesResponse(variables[], next_page_token)` | §7.4、§8.5.11 | 模型有效点目录、类型、单位、角色与可写权限 |
| `UpdateVariables` | `UpdateVariablesRequest(generation_id, device_id, request_id, values[])` | `UpdateVariablesResponse(accepted, effective_step, error_code, message, request_id)` | §7.4、§8.5.11 | 只更新活跃 Generation 的可更新模型输入，整批原子/幂等 |
| `GetInputExecution` | `GetInputExecutionRequest(generation_id, request_id)` | `GetInputExecutionResponse(request_id, state, effective_step)` | §7.4 | 内网访问授权 请求主体隔离的只读步完成证据，返回 PENDING/APPLIED/UNKNOWN |
| `StopGeneration` | `StopGenerationRequest(generation_id, expected_revision)` | `StopGenerationResponse(accepted, actual_state, error_code, message)` | §3.2、§4.2、§8.4 | UR-04、DG-SC-007；按 ID 停止，逻辑终结与底层 I/O 收敛分别报告与处理 |

**业务对象映射**：`Device` 是虚拟设备，不是 Gateway；包含 `device_id, protocol, endpoint, generation_id, actual_state`；

其 `generation_id` 只标识当前活动实例，没有活动归属时使用空字符串，`endpoint` 为虚拟设备显示/映射属性，不等于一对多 Gateway 的唯一地址；

`Scenario` 是版本化方案，包含 `scenario_id, active_version, available_versions[], device_ids[], description`；

`Generation` 是绑定单个场景版本并管理多个 Device 的一次运行，包含 `generation_id, scenario_id, scenario_version, desired_state, actual_state, started_at, last_error`。

其中 `scenario_version` 是可选输入，未提供时选用该场景当前 `active_version`，一旦生成开始即绑定具体版本。

版本冲突不得隐式忽略 `expected_revision`。`generation_id` 由服务端产生并用于查询与停止；不引入未经 Proto 定义的暂停、Seek、循环重放控制。

### 7.2.1 请求/响应与副作用

<p class="table-caption">表 7-4 请求、响应、数据映射与副作用规则（入站/出站接口、输入与类型约束）</p>

| 入站/出站接口 | 输入与类型约束 | 输出及单位/时间 | 结果和错误边界 |
|---|---|---|---|
| `StartGeneration/StopGeneration` | Generation 标识、授权与当前全局配置 Hash | 状态/任务实例标识，非设备物理量 | 受理不等于模型已更新或 Gateway 已见数据 |
| `ListDevices/GetDevice/ListVariables` | 设备与变量标识、可选过滤与分页 | 模型元数据及只读/可写能力 | 未配置实体明确拒绝，不构造虚拟测量 RPC |
| `UpdateVariables` 模型入口 | 授权变量标识、类型化数值、期望步/事件来源 | `accepted/effective_step/request_id`；不提供逐变量结果（整批业务原子裁决） | 只可改变授权输入，不能直接改内部 state/output |
| `ClaimTargets/UpdateVariables` Gateway 出站 | Gateway Task 与目标租约、点表版本、有效类型值 | 目标变量逐项结果 | 租约冲突、UNKNOWN 与协议写确认分开；禁止伪造物理反馈 |
| `GetConfig/ReloadConfig` | Common 公共契约 | 实际生效配置与安全应用结果 | 只读返回活动配置、Reload 失败保持原 Hash 与模型状态 |

源点值、质量和时标仅在本模块的内部业务对象中保存；Gateway 出站 UpdateVariables 无这些字段，不得宣称 wire 完整保留；第三章只定义业务期望，不复制字段号。目标线协议的编号与实际源码须同步校验。

## 7.3 公共接口实现和错误映射

目标 CommonService **九项** RPC（包含 GetConfig、ReloadConfig、Watch，其中 Watch 为 Server Streaming），与 DataGeneratorService **九项** Unary 业务 RPC 一起构成 **十八项**服务端 RPC（十七项 Unary、一项 Streaming）。本模块不得另建独立配置控制 gRPC Service。

<p class="table-caption">表 7-5 CommonService 与 ReloadConfig 业务实现</p>

| RPC | Data Generator 实现边界 |
|---|---|
| `GetServiceInfo` | 服务身份与构建版本，不触发业务 I/O |
| `GetServiceStatus` | 运行状态、全局配置 Hash、依赖健康与观察时间 |
| `GetCapabilities` | 真实支持的接口及协议能力 |
| `GetMetrics` | 有效窗口指标和采样时间 |
| `GetEvents` | 实际运行事件及有界分页 |
| `Diagnose` | 实际执行诊断阶段、证据和局限 |
| `CommonService.GetConfig` | 查询最后成功生效的类型化配置、全局 `config_hash` 与加载时间 |
| `CommonService.ReloadConfig` | CLI 显式请求，读取 Configuration 当前有效配置并安全切换，失败保留旧内存配置 |
| `CommonService.Watch` | 至少提供 `service.status` 强类型订阅，建立先发送当前真实状态快照，变更后推送；非法 Filter/Topic、慢消费 Gap、取消和权限撤销遵循 Common 公共契约，不触发模型运行与控制输入 |

Common 的 `ScalarValue`、`Sample.value` 和 `PointMetadata.minimum/maximum` 遵守 oneof/optional presence，不以零值替代缺失。

<p class="table-caption">表 7-6 Common 运行配置、状态与 Watch 适配约束</p>

| Common 方法/属性 | 专用类型或语义 | 校验及副作用边界 |
|---|---|---|
| `GetConfig.applied_config` | 允许列表限定为 `DataGeneratorRuntimeConfig` 的 Protobuf Any（秘密字段在公开副本中脱敏） | 只返回本进程最后成功生效的 DTO、同一全局 `config_hash` 与 `config_loaded_at`，不得读取当前尚未 Reload 的新 DTO 冒充活动配置 |
| `GetServiceStatus.runtime_state` | Common `RuntimeState` 由 §4.1 映射 | Generation RUNNING 不构成新的 Common 枚举状态；`GetConfig` 与 Status 报告相同活动 Hash |
| `ReloadConfig` | `ReloadConfigRequest.request_id`；四态结果 `RELOAD_APPLIED/RELOAD_UNCHANGED/RELOAD_FAILED/RELOAD_RESTART_REQUIRED` | 显式授权、串行安全切换；失败或需重启保持旧活动 DTO/Hash 与模型状态 |
| `Watch.topic` | 只定义 `service.status` | 每次单 Topic，`filter` 不适用（须省略）；非法 Topic/非空 Filter 拒绝；返回 `WatchFrame.data` 内强类型 `GetServiceStatusResponse` |
| `Watch` 首帧与变化 | 建立订阅时立即发送真实状态首帧；仅在实际状态或依赖/Hash 变化时形成更新 | `sequence` 从 1 严格递增、`config_hash` 为活动 Hash；`min_emit_interval_ms` 只是节流请求，不启动模型或改变生成周期 |
| `Watch` 背压和退出 | 单连接有界缓冲；丢失变化以 `gap` 明示；取消和权限撤销释放句柄 | 不自动重放历史，不修改测量/模型 INPUT；消息速率与容量按 §10.3 测量；不虚构固定性能数字 |
| `Diagnose` | 只读阶段 D1～D5，`DiagnosticStage/Evidence` 逐项给观察时间、来源和错误 | 按 Common 公共契约 禁止 Gateway 写入探测、租约申请和模型步进 |
| `GetMetrics/GetEvents` | 有限窗口指标、有界分页的事件流 | 不用零代替缺失，不将请求当作新采样事件；权限跨 Farm 隔离 |
| `GetCapabilities` | 真实已注册 RPC、`watch:service.status` 能力 | 未实现的功能不得在能力清单宣称已可调用 |

**内部 gRPC 传输与安全边界：**

遵从《wind-hub 总体逻辑架构设计》第 5.5 节 的统一内部通信规则：内部 gRPC 不启用 TLS/客户端证书；在受控隔离网络中通信，敏感查询及变更/控制操作使用经服务端验证的受控令牌。

业务设计不提供 TLS/mTLS 参数，生产实现与测试必须按正式契约独立核验。模块特有的租约、可信恢复证明、幂等、鉴权及审计约束不得因传输层简化而取消。

## 7.4 关键接口时序

### 7.4.1 Gateway G2 测量注入与租约

G2 获得经批准的工业写帧后提交模型输入。DG 只对模拟环境提供模型与执行记录。请求身份、截止、代次、安装步及过期证据用于独立审计，Commander 不查询这些证据。

<p class="table-caption">表 7-7 Gateway RPC 与 Data Generator 职责</p>

| RPC | 作用 | Data Generator 使用约束 |
|---|---|---|
| `ListGateways`、`GetGateway` | 网关目录和状态查询 | 仅用于合法目标核对 |
| `ListVariables`、`ReadVariables` | 变量目录与值读取 | 用于诊断/校验，不以读取代替写入 |
| `StartGateway`、`StopGateway` | Gateway 自身生命周期 | Data Generator 输出流程不得擅自操作 |
| `ClaimTargets` | Gateway 变量目标所有权的申请、续租和释放 | 生产写入前必须取得对应目标集合的租约，作为跨进程仲裁入口 |
| `UpdateVariables` | 更新 Gateway 持有的协议 Server 变量值 | **本服务的唯一生产数据推送 RPC**，携带租约 fencing token |

#### 7.4.1.1 `UpdateVariables` 请求、响应与一对多语义

正式请求 `UpdateVariablesRequest { gateway_id, repeated VariableUpdate values, lease_token }`；

每个 `VariableUpdate { variable_id, ScalarValue value }`。正式响应 `UpdateVariablesResponse { repeated VariableUpdateResult results }`，其中结果包含 `variable_id`、`success`、`error_code`、`message`。

当前接口没有 `source_timestamp`、`quality`、`generation_id`、`batch_sequence`，不得擅自添加字段或宣称具备端到端幂等键。

源数据 `(device_id,point_id)` 先依配置展开为零个或多个目标 `(gateway_id,variable_id)`；

**配置要求每个被启用的输出点至少一个目标**。一批源数据按 `gateway_id` 分组；每个 Gateway 接收其自身的 `UpdateVariables` 调用，多个 Gateway 的成功/失败相互独立，不存在跨 Gateway 原子提交。

单 Gateway 的部分失败以逐项结果裁决，响应缺失或未包含预期结果时不得补造成功。全批成功必须所有映射目标逐项确认；只要存在某个明确成功且另有失败则记 `PARTIAL`；

存在未知目标要保留 UNKNOWN 明细而不能折算成功。数据推送只更新虚拟协议 Server 内部变量，不构成工业客户端写入、Commander 控制或下游已消费证明。

对于超时/取消导致的未知执行结果，该 Gateway 的 I/O 所有者继续跟踪底层调用，禁止盲重试旧批次；其他 Gateway 可以继续接收后续数据。

目标变量所有权键为 `(gateway_id,variable_id)`，配置激活与 Generation 启动均须检查跨活动实例冲突。

按 Gateway 限制并发、批量、超时和资源，并在 Metrics 中按 Gateway 分别统计。

#### 7.4.1.2 跨实例目标所有权与租约契约

- 所有权键为 `(gateway_id,variable_id)`，仲裁权属于实际持有该变量的 Industrial Gateway 进程；Data Generator 本地锁只处理本进程内的竞争。Gateway 在内部租约记录中同时绑定来自服务端认证上下文的可信主体；Generation 业务 `owner_id` 不能代替该认证主体。ACQUIRE、RENEW、RELEASE、UpdateVariables 必须由同一可信主体发起；跨认证主体复制 token 不取得写权限。
- `ClaimTargetsRequest` 使用 `gateway_id,owner_id,variable_ids[],action,lease_token,lease_ms`；action 限定 `ACQUIRE/RENEW/RELEASE`。ACQUIRE 对单 Gateway 内全部变量原子接受或拒绝，成功签发高熵、不复用的 fencing token；RENEW/RELEASE 必须与 owner、token、目标集合匹配。租期有界为 1～60 秒，实际调用端按 10～60 秒（不小于约 6 倍 RPC 超时）确定并每三分之一租期续约。
- `UpdateVariables` 不携带有效租约 token 时必须拒绝整个请求，不允许已失效的旧实例继续写入；检查和变量更新须受 Gateway 同一把串行锁保护，避免租约转移与旧写入交错。
- Generation 启动：校验映射和真实变量 → 逐 Gateway 申请租约 → **全部取得后**才能启动来源。任一 Gateway 申请失败，逐一释放已确认取得的租约，申请结果未知的 Gateway 只能等待租约自动过期，不冒充已确认释放。多 Gateway 之间**没有分布式原子事务**。
- Generation 运行：定期 RENEW；续租拒绝或租约丢失时停止后续写入，标记 FAILED/UNKNOWN（按实际送达证据），不得重放旧 UNKNOWN 批次。临时网络不可达允许受控 RENEW 探测，旧批次仍不得重发。
- Generation 停止：等待来源任务和原生 I/O 安全收敛，再 RELEASE；若无法确认原生调用已结束，继续隔离，进程退出后由 Gateway TTL 回收。Gateway 重启后旧 token 全部失效。
- token 是写入授权凭证，仅在受控回环网络和部署身份边界内传送；不得写入日志、Metrics、错误文本或诊断输出。跨机必须使用可信隔离网络与防火墙。**租约与授权遵守已冻结 Gateway 的正式字段，禁止无令牌注入。**

### 7.4.2 接口期限、身份与安全

目标 DataGeneratorService 九项 Unary、CommonService 九项（八项 Unary、一项 Watch Server Streaming），总计十八项 RPC（当前 Stub 尚未收敛）。

逐方法核验生成的 Descriptor 与服务端行为。生成任务、目标租约和在途 Gateway I/O 安全由 Application 负责；

传输超时/取消不得被视为底层执行结束。Configuration 当前全局 `config_hash` 与业务 Generation 的执行状态独立，Reload 不自动改变在途请求映射和物理模型状态。与工业协议的真实联测依第 7.3 节逐跳验证。

### 7.4.3 Commander→G2→DG 控制输入与完成证据

G2 获得经批准的工业写帧后提交模型输入。DG 只对模拟环境提供模型与执行记录。请求身份、截止、代次、安装步及过期证据用于独立审计，Commander 不查询这些证据。

<p class="table-caption">表 7-8 Commander→G2→DG 控制输入与完成证据</p>

| 观察层级 | 可信证据 | 判定与禁止行为 |
|---|---|---|
| G1 工业协议写 ACK | G1 协议 Server 的接收确认 | 不表示 Commander 已接受或仿真设备达标 |
| Commander 已接受 | Commander 授权与调度记录 | ACCEPTED，不表示模型输入已经生效 |
| G2 转发与 DG 受理 | G2 收到协议写帧及 DG 请求级 accepted | ACCEPTED，不表示模型状态已改变 |
| DG 模型步完成 | GetInputExecution 按 generation_id/request_id 返回 APPLIED 和 `effective_step` | APPLIED 仅证明输入在对应仿真步生效 |
| 模型及设备响应 | 模型真值和 G2 工业协议读回满足动态容差 | 设备实际达标须独立校验，不能直接由 APPLIED 推导 |
| 已证实拒绝 | 校验失败、权限拒绝或业务失败记录 | FAILED，拒绝必须无越权副作用 |
| 超时、断连或无可靠执行证据 | 无法确定请求是否已接收或执行 | UNKNOWN；只读查询收敛前不盲重发非幂等控制 |

Gateway UpdateVariables 测量注入不得触发 Commander 控制事件；控制链只用 G2 的真实协议写事件驱动 DG 模型输入。DG 对同一 generation_id/request_id 执行请求级去重并保留步骤完成证据；重启后若没有持久证据不得将历史 UNKNOWN 猜测为 APPLIED。

Gateway 变量拥有权以 `(gateway_id,variable_id)` 为键，Data Generator 使用 ClaimTargets 获取有效租约，再以正式 UpdateVariables 注入；

一源可映射多个不同目标，但同一目标不可被多个活动 Generation 抢占。跨 Gateway 不存在分布式原子性；逐目标确认、失败及 UNKNOWN 必须独立记录。

租约失效停止后续写入，StopGeneration 等待在途 I/O 安全收敛后释放目标，不盲重试可能已成功的写入。

### 7.4.4 部署端点和数据责任

提供场景启动/停止/状态、测量输出、受控 INPUT 更新及 GetInputExecution 等请求级执行证据接口；工业协议输出需通过 Gateway，不由测试或任意客户端直接访问 Data Generator 内部模型状态伪造闭环。

Gateway 测量注入的 gRPC 目标由 Configuration 中的 Gateway Task/Service 绑定决定。

仿真部署允许经过专用内网 Docker DNS `gateway-g2:port` 进行带 Bearer 鉴权的 RPC；仅同网络命名空间内的合法部署可以使用 `127.0.0.1`、`localhost` 或 `::1` 回环。

禁止任意远程地址、通配主机与无鉴权明文接口。常规容器部署不允许通过 Commander/DG 共享 Gateway G2 网络命名空间来绕开地址约束；实际可达性由真实独立容器 E2E 校验。

## 7.5 模型运行记录

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 7-9 模型运行记录</p>

| Input | Output |
|---|---|
| step:q、`model_us`:q、installed:I[]、`input_points`:I[]、inputs:d[] | `output_points`:I[]、outputs:d[]、state:B、`elapsed_us`:I |

每步产生快照，生成、覆盖、网关接收分开标识。只保留最新待发输出，切换代次隔离旧输入，历史记录不得反向喂入模型。

输出按设备分组，记录设备下标、点位下标及对应数值。输入安装成功另记状态 5，保留实际安装步、设备和原始输入。状态 1 至 4 分别表示生成、待发覆盖、Gateway 接收、发送失败。记录故障不得阻止模型推进。

# 8. 专题技术设计

测试侧分别核对协议写入、模型实际应用和应用前覆盖。模型自行改变的目标不得记作控制执行，缺失命令关联的变化不得作为调度闭环通过依据。

**上游调度模拟。** Data Generator 提供可由生产配置与界面复用的开发调试能力。复用场景时钟、模型和 G2 输出机制。调度信号源只产生上游目标及状态。在 EM 或第三方 EMS 主控的场景中，禁止模拟 PPC 并行向同一机组分配功率。设备实测反馈由独立运行模型生成。

调试时按装置实例建立 G2 端点，分别发布指令、投入状态、事件和测量。并网点仅负责物理测量。生产库不启动模拟端点，不允许由 API 或直接写 Redis 替代现场输入。

<p class="table-caption">表 8-1 专题技术设计</p>

| 功能 | 场景输入及输出 |
|---|---|
| 电网与集控 | AGC 有功、AVC 无功及受支持的电压或功率因数目标，选择、投入与撤控 |
| 快频快压 | PFR、INR、PVR 分别配置动作与退出时刻、持续时间、明确类型的目标及适用增量。可共用一台设备或将 PVR 集成在 AVC 装置中 |
| 升压站与场站 | 同步提供并网点有功、无功、电压、电流、频率，注明测量方向和来源。允许独立施加频率及电压扰动 |
| 故障与竞争 | 支持固定、阶跃、斜坡、周期、随机和事件序列，覆盖重叠动作、撤控、断线、冻结、过期及单点坏质量 |

经 G2 提供 IEC104 或 Modbus TCP 软件对端。由外部测试程序保存场景输入、预定与实际发布时刻、设备身份及恢复结果。分别运行外部目标和内部测量触发。调试数据只要求变化合理，控制复算、单位、执行、时序、重复和归档仍独立核查。

## 8.1 随机数据模型

`random` 根据任意已登记的设备点表逐点选择分布、采样规则与种子，不依赖预设设备方程，也不强制不同测点的物理关联。唯一算法契约见 §8.5.3；统一输出校验见 §3.4。

## 8.2 简单物理模型（`physical`）

仅包含风机、光伏、储能、电网和 PPC 五类固定的简化设备模型。代数关系、受控查表和状态积分均属于同一 `physical` 类别，不提供任意表达式执行器，也不保证与厂商高保真模型相同。方程、模型约束见 §8.5；点表和运行控制边界见 §8.6。

## 8.3 历史数据重放

<p class="table-caption">表 8-2 历史重放核心规则</p>

| 项目 | 约束 |
|---|---|
| 读取 | 通过 Reader 适配明确指定的历史数据源；按时间窗口分批读取 |
| 记录标识 | 设备/测点、时间、值及稳定排序键；无稳定排序键的同时间戳记录需在加载时确定排序策略 |
| 重放倍率 | 正数；`1.0` 为原速，`2.0` 为两倍速；不允许零或负倍率 |
| 时间 | 源时间保持原义；当前墙钟时间仅用于定时输出 |
| 结束 | 时间范围末端完成；默认不循环 |
| 控制 | 不支持暂停/定位/循环重放 RPC；停止可通过 `StopGeneration` 指定生成实例；服务生命周期关闭亦必须安全停止 |
| 失效 | 失败批次可能已部分到达 Gateway；不得把游标前移等同于下游交付成功 |
| 重启 | 没有持久检查点时重启从所配置的起始时间开始，且告警不保证 exactly-once 输出 |

## 8.4 统一数据源与扩展

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  A["来源配置"] --> B{"来源"}
  B -->|simulation| C{"生成模型"}
  C -->|random| D["随机模型"]
  C -->|physical| E["简单物理模型"]
  E --> W["风机 / 光伏 / 储能 / 电网 / PPC"]
  B -->|replay| F["历史数据重放 Reader"]
  D --> G["统一 DataBatch 校验"]
  W --> G
  F --> G
  G --> H["Gateway Writer"]
```

<p class="figure-caption">图 8-1 两类数据生成模型与独立的历史重放来源</p>

`replay` 是历史数据**来源类型**而非第三类数据生成模型；`simulation` 下只有 `random` 与 `physical`。同一个物理模型允许代数计算与状态积分，不能按是否存在微分方程分流两个生产实现。

## 8.5 数据生成模型：随机生成与固定简单物理模型

本节是编码契约。Data Generator 只提供两类生成模型，分别解决不同问题：

1. **通用随机模型（`random`）**：不预设风机、光伏、储能等设备的物理方程。设备实例引用统一点表；每个待生成点均由场景配置给出分布、参数、更新周期和约束，按点表类型生成任意合法数据。增加设备型号或数据点无需修改随机模型代码；随机结果不要求物理量之间相互自洽。
2. **固定简单物理模型（`physical`）**：为已定义的风机、光伏、储能、电网及电厂控制器提供**固定的、有限适用范围的简化方程和状态机**。模型反映部分真实物理关系，供系统级闭环联调，但不适用所有设备结构、控制算法及运行工况；不能把未配置的厂家特性或复杂电磁暂态当作已实现能力。气象扰动可以随机，但不因此新增模型类别。

历史 CSV 重放属于独立数据源，不属于上述两种生成模型。随机模型的“任意”指**任意已登记的数据点及受配置约束的合法值**，不表示可以绕过数据类型、取值域或设备/点表契约。

### 8.5.1 模型边界、设备与数据契约

<p class="table-caption">表 8-3 数据生成模型：随机生成与固定简单物理模型：模型边界、设备与数据契约</p>

| 维度 | `random` | `physical` |
|---|---|---|
| 支持设备 | 任何合法设备实例及点表 | 本节明确规定的五类设备 |
| 输出来源 | 各点独立的分布配置；可显式指定关联规则 | 外部气象 + 控制指令 + 固定设备方程 |
| 点位增减 | 修改点表与生成规则，不修改算法代码 | 必须有方程、状态、输入/输出映射才能扩展 |
| 输出真实性 | 保证数据合法，不保证电气/机械一致性 | 保证规定的简化模型内的方程与守恒约束 |
| 状态管理 | PRNG 状态、规则配置及必要的采样状态 | 气象随机状态、设备连续状态及离散状态机 |
| 运行时修改 | 已声明可修改的分布参数/控制规则 | 已声明的外部输入、指令；不能直接改写计算状态 |

仿真与真实设备均以 Configuration 当前 `inst_device`、`dev_model`、`pt_table`、`pt_point` 及协议扩展关联装配，不以带版本号的业务 YAML 文件名确定资源。

物理额定值、结构参数及固定控制参数归属型号/场景的正式结构化业务配置，不能重复散落于协议点表或环境引导。业务值定位键保持 `device_id + point_id`。

<p class="table-caption">表 8-4 数据生成模型：随机生成与固定简单物理模型：模型边界、设备与数据契约</p>

| 模型 | 设备示例 | 型号模板 | 点表模板 |
|---|---|---|---|
| 风机 | `WTG_SIM01`～`WTG_SIM03` | `wtg_sim` | `modbus_wtg_sim` |
| 光伏 | `PV_SIM01` | `pv_sim` | `modbus_pv_sim` |
| 储能 | `BESS_SIM01` | `bess_sim` | `modbus_bess_sim` |
| 电网 | `GRID_SIM01` | `grid_sim` | `modbus_grid_sim` |
| 电厂控制 | `PPC_SIM01` | `plant_controller_sim` | `modbus_plant_controller_sim` |

**变量角色**：`input` 为模型输入（包括外部操作、气象层及内部控制指令），只有 §8.6.3～§8.6.7 点表明确标注“外部控制=是”的设备控制点和气象绑定输入允许经授权 `UpdateVariables` 修改；

`parameter` 为通过当前 Configuration 配置提交及显式 Reload 更新的模型参数；`state` 为内部连续/离散状态；

`output` 为计算派生量。随机模型按逐点生成规则确定可修改对象；物理模型中 `wind_speed_mean` 是外部可控 `input`，`turbulence_intensity` 是配置 `parameter`，`wind_speed` 是 `output`。

模型角色不同于 Modbus 寄存器读写属性，不允许把对外测量输出的可写性作为模型输入权限。

### 8.5.2 符号、单位与数值约定

**先定义本节所用符号，再给出方程。**下表按物理域分组；每个模型只引用本表符号，不在公式之后追加“符号释义”。带下标 `k`、`k+1` 的量依次表示离散步初和步末；带 `*` 表示目标值；下标 `0` 表示基值或初值，具体见符号定义。标量列阵仍采用本项目统一的下划线表示法。

<p class="table-caption">表 8-5 数据生成模型：随机生成与固定简单物理模型：符号、单位与数值约定</p>

| 域 | 符号、含义与单位 |
|---|---|
| 时间、数值 | $t$：时间(s)；$\Delta t>0$：固定仿真步长(s)；$k$：非负整数步号；$\underline u,\underline x,\underline y$：输入、状态和输出标量列阵；$\underline f,\underline g$：状态变化率和输出函数；$\mathcal P_{\mathcal X}$：合法状态域投影；$\operatorname{clip}(x,a,b)$：闭区间限幅；$\tau$：一阶响应时间常数(s)；$r$：变化速率上限，单位随变量而定 |
| 三相电气 | $P,Q,S$：设备交流有功(W)、无功(var)、视在功率(VA)；$U_{LL}$：三相线电压有效值(V)；$I$：线电流有效值(A)；$PF$：功率因数；$P>0$ 表示设备向母线注入，储能充电为负；$\eta$：效率(0～1] |
| 风场 | $\bar v$：平均风速(m/s)；$v$：瞬时风速(m/s)；$\sigma_v$：风速标准差(m/s)；$I_v$：湍流度(无量纲)；$\tau_v$：风速相关时间(s)；$z_k,\xi_k$：标准化随机状态和独立标准正态扰动；$a_v,s_v$：相关系数和对数正态形状参数(无量纲)；$\theta_{\mathrm{wind}}$：风向(rad) |
| 日照、气温与空气 | $G$：面辐照度(W/m²)；$G_{\mathrm{clear}}$：场景给定的晴空参考辐照度(W/m²)；$c_k$：遮云因子(0～1)；$h(t)$：归一化昼夜函数(0～1)；$\vartheta_a$：环境温度(°C)；$\bar\vartheta_a$：日平均或基准温度(°C)；$A_T$：日温差振幅(K)；$\varphi_T$：温度日变化相位(rad)；$\tau_T^{\mathrm{met}}$：气温扰动相关时间(s)；$\sigma_T$：气温扰动标准差(K)；$\rho$：空气密度(kg/m³) |
| 风机气动 | $R$：叶轮半径(m)；$A=\pi R^2$：扫风面积(m²)；$v_e$：有效迎风风速(m/s)；$\theta_{\mathrm{yaw}},\theta_e$：偏航角、偏航误差(rad)；$\beta_i,\beta_i^*,\bar\beta$：第 $i=1,2,3$ 支叶片桨距、目标桨距、平均桨距(rad)；$\lambda$：叶尖速比；$C_p$：风能利用系数；$P_a,T_a$：气动功率(W)、气动转矩(N·m) |
| 风机传动与变流 | $\omega_r,\omega_g$：叶轮、发电机轴角速度(rad/s)；$N$：传动比；$J_r,J_g,J_{\mathrm{eq}}$：叶轮、发电机及叶轮侧等效惯量(kg·m²)；$D_r$：黏性阻尼(N·m·s/rad)；$T_g,T_{g,*}$：发电机实际/目标电磁反转矩(N·m)；$E_r$：转动动能(J)；$\eta_g,\eta_c$：发电机、变流器效率；$P_e$：交流输出有功(W)；$P_{\mathrm{rated}},S_{\mathrm{rated}}$：额定有功(W)、视在容量(VA)；$Q_*$：无功目标(var) |
| 风机模式控制 | $\lambda_{\mathrm{opt}},C_{p,\mathrm{opt}}$：最优叶尖速比和对应风能利用系数；$K_{\mathrm{opt}}$：最优转矩系数(kg·m²)；$\omega_{r,\mathrm{opt}},\omega_{r,\mathrm{rated}},\omega_{r,\max}$：最优、额定及上限叶轮角速度(rad/s)；$T_{g,\max}$：最大电磁反转矩(N·m)；$P_*,P_{\mathrm{demand}},P_{\mathrm{limit}},P_{\mathrm{available}}$：目标、需求、限制及可用有功(W)；$\beta_*,\beta_{\min},\beta_{\mathrm{feather}}$：目标、最小及顺桨角(rad)；$K_\beta$：桨距转速比例增益(s)；$K_{\beta P}$：功率超额桨距增益(rad/W)；$P_{\mathrm{req}}$：有效目标有功(W) |
| 伺服与热 | $\tau_y,\tau_{\beta,i},\tau_g,\tau_Q$：偏航、桨距、转矩、无功时间常数(s)；$r_y,r_{\beta,i},r_P$：对应偏航速率(rad/s)、桨距速率(rad/s)、有功爬坡上限(W/s)；$\vartheta_g$：发电机温度(°C)；$C_{\mathrm{th}}$：热容(J/K)；$h_g$：散热系数(W/K)；$\varepsilon_v,\varepsilon_\omega$：速度/角速度的正数值阈值(m/s、rad/s) |
| 光伏 | $\vartheta_c,\vartheta_{\mathrm{STC}}$：电池片温度、标准测试温度(°C)；$NOCT$：额定工作电池温度(°C)；$G_{\mathrm{STC}}$：标准辐照度(W/m²)；$P_{\mathrm{STC}}$：阵列标准峰值功率(W)；$\gamma_T$：功率温度系数(1/K)；$P_{\mathrm{mp}}$：可用最大直流功率(W)；$U_{\mathrm{dc}},U_{\mathrm{mp}},U_{\mathrm{oc}}$：工作、最大功率点、开路直流电压(V)；$I_{\mathrm{dc}}$：直流电流(A)；$\phi$：简化功率利用函数；$\eta_{\mathrm{inv}}$：逆变器效率；$\tau_{\mathrm{th}},\tau_{\mathrm{mppt}}$：热、MPPT 时间常数(s) |
| 储能 | $E,E_{\mathrm{rated}},E_{\min},E_{\max}$：电池可用能量、额定及边界能量(J)；$SOC,SOH$：荷电/健康状态(0～1)；$P_{\mathrm{ac}},P_{\mathrm{dc}}$：PCS 交流侧、直流侧功率(W，放电正)；$\eta_{\mathrm{dis}},\eta_{\mathrm{ch}}$：放电、充电效率；$U_b,U_{\mathrm{oc}}$：电池端电压、开路电压(V)；$I_b$：电池电流(A，放电正)；$R_b$：内阻(Ω)；$\vartheta_b$：电池温度(°C)；$C_b,h_b$：热容(J/K)、散热系数(W/K)；$P_{\mathrm{cooling}}$：冷却功率(W)；$c_{\mathrm{age}}$：老化系数(1/(A·s)) |
| 储能目标控制 | $SOC_*$：目标荷电状态(0～1)；$K_{\mathrm{SOC}}$：SOC 比例控制系数(W)；$P_*$：目标充放电功率(W)；$P_{\mathrm{demand}}$：外部有功需求(W)；$Q_*$：PCS 无功需求(var) |
| 电网 | $n$：参与聚合设备数；$P_i,Q_i$：设备 $i$ 有功、无功；$P_\Sigma,Q_\Sigma,S_\Sigma$：三相汇总量；$U_s,U_0$：等值电源线电压、标称线电压(V)；$R_g,X_g$：每相等值阻抗实、虚部(Ω)；$f,f_0,\Delta f$：电网频率、标称频率、频差(Hz)；$ROCOF$：频率变化率(Hz/s)；$H$：等效惯量常数(s)；$S_b$：频率模型基准功率(W)；$\Delta P$：发电负荷不平衡(W)；$D_f$：频率阻尼(W/Hz) |
| 电厂控制 | $P_{i,\min},P_{i,\max}$：设备有功可行上下界(W)；$L_i,H_i$：含爬坡限制的上下界(W)；$w_i$：非负分配权重；$\alpha$：水位求解系数(W)；$P_{\mathrm{AGC,set}},P_{i,\mathrm{AGC}}$：电厂 AGC 目标、设备分配值(W)；$Q_{\mathrm{AVC,set}},Q_{\mathrm{req}}$：AVC 目标与请求无功(var)；$U_{\mathrm{set}}$：电压目标(V)；$K_U$：电压调节增益(var/V)；$d_f$：调频死区(Hz)；$K_f$：下垂增益(W/Hz)；$\Delta P_{\mathrm{FFR}},\Delta P_{i,\mathrm{FFR}}$：电厂、设备调频增量(W) |

本节中其他直接出现的配置名（如 `rated_power_w`、`wind_seed`）均是实现字段，不替代数学符号。索引 $i$ 的含义在各设备小节确定；

`rad` 为无量纲角度单位，角速度仍用 rad/s。所有内部数值统一采用 SI 单位；数据点按点表声明的单位和比例系数转换。

温度相减以 K 为单位等效于 °C 温差；功率积分中的时间单位为 s。

#### 8.5.2.1 通用数值算子

$$
\operatorname{clip}(x,a,b)=\min\{\max(x,a),b\},\qquad
\underline x_{k+1}=\mathcal P_{\mathcal X}\!\left(\underline x_k+\Delta t\,\underline f(\underline x_k,\underline u_k)\right),\quad
\underline y_{k+1}=\underline g(\underline x_{k+1},\underline u_k).
$$

<p class="formula-caption">式（8-1）限幅与离散状态更新</p>

设目标在一步内保持不变，具有正时间常数的一阶响应按精确离散公式计算：

$$
x_{k+1}=x_*+(x_k-x_*)\exp(-\Delta t/\tau),\qquad \tau>0.
$$

<p class="formula-caption">式（8-2）一阶惯性离散响应</p>

三相平衡电气输出统一从**最终实际** $P,Q,U_{LL}$ 计算：

$$
S=\sqrt{P^2+Q^2},\qquad
I=\frac{S}{\sqrt 3\,U_{LL}},\qquad
PF=P/S\quad(S>0)
$$

<p class="formula-caption">式（8-3）三相电气功率及电流</p>

当 $S=0$ 时功率因数无定义，应输出不可用状态而非数字 1；当 $U_{LL}\le0$，禁止计算式（8-3）中的电流，输出不可用状态并触发已配置保护。状态和输出禁止出现 NaN/Infinity；对保护失效、越界、无有效能量输入等情况，不得仅靠最后一层限幅掩盖模型错误。

### 8.5.3 运行框架与通用随机模型

#### 8.5.3.1 仿真时步与数据流

每个 Generation 使用固定 $\Delta t$；所有控制输入在步边界原子生效，`effective_step` 标识首次生效步。反馈至少延迟一个仿真步，禁止在没有联合求解器的情况下构造零延迟代数环。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  A["加载场景、设备、点表与模型"] --> B["校验引用、初值、参数和随机规则"]
  B --> C["安装当前步输入快照"]
  C --> D["生成本步气象条件"]
  D --> E["PPC 读取上一已确认反馈并分配指令"]
  E --> F["风机、光伏、储能并行/确定序更新"]
  F --> G["电网聚合本步实际 P / Q"]
  G --> H["统一校验并生成同一时间戳输出批"]
  H --> I["Gateway ClaimTargets / UpdateVariables"]
  I --> J["保存状态、步号和复现信息"]
  J --> C
```

<p class="figure-caption">图 8-2 固定物理模型的确定性执行顺序</p>

仅涉及随机模型的 Generation 不必执行气象、PPC 和物理求解分支；直接按配置为目标点生成同一步样本批。不同设备之间的随机序列必须隔离，增删其他设备不应改变原设备的序列。相同场景版本、设备 ID、种子、步序和输入事件序列必须复现相同数据。

#### 8.5.3.2 通用随机规则契约

随机生成**以点表为驱动**：逐设备枚举目标点 → 读取点的数据类型、单位和范围 → 查找与该点绑定的生成规则 → 在受控 PRNG 上采样 → 验证值 → 输出。没有规则的点按配置选择 `reject` 或显式 `omit`，禁止隐式填零或猜测分布。

<p class="table-caption">表 8-6 数据生成模型：随机生成与固定简单物理模型：运行框架与通用随机模型</p>

| 点表数据类型 | 允许规则及约束 |
|---|---|
| 浮点 | `constant`、`uniform`、`normal`；均匀分布上下界有序，正态标准差非负 |
| 有符号/无符号整数 | `constant`、`uniform_int`、`choice`；离散端点为整数，不得先取浮点再任意取整 |
| 布尔 | `constant`、`bernoulli`；成功概率在 [0,1] |
| 枚举 | `choice`；候选值必须是点表登记的合法枚举 |
| 字符串（点表允许时） | `constant`、`choice`；满足长度、编码和候选值约束 |

`normal` 的越界行为必须明确选择 `reject_sample`（本步失败）或有界重采样（最大次数配置、达到上限失败）；不允许无声明直接裁剪并继续宣称数据仍服从原分布。随机值可逐步独立，也可通过显式 `hold_steps` 维持若干步；需要变量间相关性必须在配置中引用独立的关联规则，不能默认随机输出满足有功/电流/SOC 等物理关系。

**随机模型规则片段（正式持久化由 `task_data_generator.model_parameters` JSON 装配，以下 YAML 仅说明算法，不作为独立配置文件）：**

```yaml
model:
  kind: random
  seed: 42
  points:
    active_power:
      distribution: uniform
      min: 100000.0
      max: 900000.0
    operating_status:
      distribution: choice
      values: [1, 2, 3]
      weights: [0.8, 0.15, 0.05]
    alarm_active:
      distribution: bernoulli
      probability: 0.02
```

以上只绑定点 ID，不要求指定风机/光伏/储能预设方程；实际规则需与对应设备点表类型匹配。种子配置和采样算法必须版本化，禁止因迭代次序不确定而破坏重放。

### 8.5.4 外部气象条件

气象是物理设备的**外部输入层**，而非风机或光伏内部状态。可设置常值，也可按固定时间规律叠加可复现的随机扰动。每个气象变量在每个时步只计算一次，供所有显式绑定到同一气象场景的设备消费；

不同气象场景可使用不同种子。外部 `UpdateVariables` 只允许改变 §8.6.1 定义的直接气象操作输入（平均风速、风向）；

湍流度、参考辐照度、气温基值及其变化规律均由场景配置管理，不直接覆盖物理输出。**不生成未绑定的数据点，也不自动把风机风速当作所有光伏设备的风速。**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  A["气象场景参数 / 运行时输入"] --> W["风速：平均值 + 相关扰动"]
  A --> G["日照：昼夜规律 + 遮云"]
  A --> T["气温：日周期 + 相关扰动"]
  A --> D["风向、空气密度"]
  W --> WT["风机气动模型"]
  W -.->|"显式绑定"| PV["光伏组件热模型"]
  T --> PV
  D --> WT
  G --> PV
  T --> B["储能热模型"]
  T --> WT
```

<p class="figure-caption">图 8-3 气象条件独立生成并按设备绑定</p>

#### 8.5.4.1 风速的时间变化

风速采用相关高斯状态经对数正态变换，保证非负，且在输入恒定及状态平稳时满足规定平均值和湍流度。风向另用可配置常值或缓变输入，不对风向引入无定义的噪声。

$$
\begin{aligned}
a_v&=\exp(-\Delta t/\tau_v),\\
z_{k+1}&=a_vz_k+\sqrt{1-a_v^2}\,\xi_k,\qquad \xi_k\sim\mathcal N(0,1),\\
s_v&=\sqrt{\ln(1+I_v^2)},\\
v_{k+1}&=\begin{cases}
\bar v\exp(s_vz_{k+1}-s_v^2/2),&\bar v>0,\\
0,&\bar v=0.
\end{cases}
\end{aligned}
$$

<p class="formula-caption">式（8-4）风速相关随机过程</p>

当 $z_0\sim\mathcal N(0,1)$，且 $\bar v,I_v,\tau_v$ 恒定时：

$$
\mathbb E[v]=\bar v,\qquad \sigma_v=I_v\bar v,\qquad
I_v=\frac{\sigma_v}{\bar v}\quad(\bar v>0).
$$

<p class="formula-caption">式（8-5）风速均值和湍流度</p>

约束：$\bar v\ge0$、$I_v\ge0$、$\tau_v>0$。`wind_speed_mean` 是外部可更新输入；

`turbulence_intensity` 是场景配置参数；`wind_speed` 是只读派生输出。平均风速输入变更时保留 $z_k$，配置参数变更通过 Configuration 当前资源提交及显式 Reload 生效；

$\bar v=0$ 时强制输出零。零平均风速时湍流度统计比值无定义，不进行式（8-5）的除法。切入/切出风速是**风机保护门限**，不得通过裁剪风速分布实现。

种子、状态初始化和相关时间由场景配置，不默认为 IEC/Kaimal 谱。

**计算例**：配置平均风速初值 10 m/s、湍流度 0.20、相关时间 10 s、固定步长 0.05 s，则目标标准差为 2 m/s；外部将平均风速改到 12 m/s 后使用相同 $z_k$ 连续推进，而不是重新播种。湍流度不提供运行时直接控制。

#### 8.5.4.2 光照的昼夜与遮云变化

采用**固定的、非天文精密模型**：场景指定日出/日落、晴空参考辐照度和昼夜归一化曲线 $h(t)$。在日出前和日落后 $h(t)=0$；白天可采用下式简单正弦，$t_r,t_s$ 是当天日出/日落的场景时刻（s），且 $t_s>t_r$：

$$
h(t)=\begin{cases}
\sin\!\left(\pi\frac{t-t_r}{t_s-t_r}\right),&t_r<t<t_s,\\
0,&\text{otherwise}.
\end{cases}
\qquad
G_k=G_{\mathrm{clear}}\,h(t_k)\,c_k.
$$

<p class="formula-caption">式（8-6）日照曲线及辐照度</p>

遮云因子 $c_k$ 按模式选择：`constant` 使用配置常数；`correlated` 使用独立种子的有界相关过程。

例如定义 $q_k\in[0,1]$、$\zeta_k\sim\mathcal N(0,1)$、$\tau_G>0$、$\sigma_G\ge0$、$a_G=\exp(-\Delta t/\tau_G)$：

$$
q_{k+1}=\operatorname{clip}\left(
a_Gq_k+(1-a_G)\bar q+\sigma_G\sqrt{1-a_G^2}\,\zeta_k,\ 0,\ 1
\right),\qquad c_k=q_k.
$$

<p class="formula-caption">式（8-7）遮云因子动态</p>

其中 $\bar q$ 为场景遮云因子目标(0～1)，$q_0$ 为初始遮云状态；$a_G$ 是无量纲相关系数，$\sigma_G$ 为扰动幅度。

截断后的 $q_k$ **不保证**均值严格为 $\bar q$，因此 $\bar q$ 仅为未截断过程的目标位置参数，不称作经证明的稳态均值。

没有纬度、日期、太阳高度角或组件倾斜角输入时，不承诺真实天文辐照，默认也不模拟云影空间传播。

`irradiance_reference`、`cloud_factor_target` 是场景配置参数；`irradiance` 是导出的非负辐照度。夜间 $G=0$，遮云更新不能产生夜间辐照度。如需回放实测辐照度，应显式配置外部气象数据源（与日周期模式互斥），通过独立的气象输入绑定采样，不将 `irradiance` 开放为普通设备控制命令。

#### 8.5.4.3 环境气温的日变化

场景给定平均温度、日周期振幅与相位，并允许叠加独立的、零均值相关扰动：

$$
\begin{aligned}
a_T&=\exp(-\Delta t/\tau_T^{\mathrm{met}}),\\
z^T_{k+1}&=a_Tz^T_k+\sqrt{1-a_T^2}\,\xi^T_k,\qquad
\xi^T_k\sim\mathcal N(0,1),\\
\vartheta_{a,k+1}&=\bar\vartheta_a+
A_T\sin(2\pi t_{k+1}/86400+\varphi_T)+\sigma_Tz^T_{k+1}.
\end{aligned}
$$

<p class="formula-caption">式（8-8）环境气温扰动</p>

这里 $z^T_k,\xi^T_k$ 为无量纲温度随机状态和独立扰动，$a_T$ 为相关系数；86400 s 是固定模型中一天的长度。

$\tau_T^{\mathrm{met}}>0$、$A_T\ge0$、$\sigma_T\ge0$。同样种子与步序生成同一温度过程；

$A_T=\sigma_T=0$ 时温度恒定。必要时通过场景配置声明 `temperature_min_c` / `temperature_max_c`，越界采用明确的失败/饱和语义；饱和后不再声称保持原正态统计特性。

空气密度 $\rho$ 由场景配置常值或明确的大气近似计算，不暴露为日常直接控制；当前固定模型不隐含海拔、湿度或复杂天气预报。光伏、储能和风机可绑定同一 `ambient_temperature`，也可分别绑定不同场景，不得靠变量名称隐式跨设备关联。

#### 8.5.4.4 气象参数、初值与边界

<p class="table-caption">表 8-7 数据生成模型：随机生成与固定简单物理模型：外部气象条件</p>

| 气象子模型 | 必需参数 / 初始状态 | 可修改的控制输入 | 派生输出 |
|---|---|---|---|
| 风 | `wind_seed,wind_correlation_time_s,z_initial,turbulence_intensity` | `wind_speed_mean,wind_direction` | `wind_speed` |
| 日照 | `sunrise_s,sunset_s,irradiance_clear_w_m2,cloud_mode,cloud_factor_target`；相关模式另含 `cloud_seed,cloud_tau_s,cloud_sigma,cloud_initial` | 无（使用场景配置或气象数据源） | `irradiance` |
| 气温 | `temperature_seed,temperature_tau_s,temperature_initial`、平均温度、振幅和相位 | 无（使用场景配置或气象数据源） | `ambient_temperature` |
| 风向/空气密度 | 空气密度、风向初值、合法范围、来源绑定 | `wind_direction` | 同名气象快照 |

数值例：场景设日出 06:00、日落 18:00、晴空参考 1000 W/m²、遮云因子恒为 0.8，则中午输出 800 W/m²，夜间输出零。该示例是固定计算场景，非全球任意位置的太阳辐照预测。

### 8.5.5 风机固定物理模型

**适用边界**：采用集总气动功率系数、刚性传动链、等效电磁反转矩与简化变流器；不模拟柔性塔架、叶片气动弹性、轴系扭振、真实厂商控制器。气象输入来自 §8.5.4；控制指令来自本地控制或 PPC，二者由 `controller_mode` 互斥选取。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  W["气象风速 / 风向 / 密度"] --> A["气动 C_p 与 P_a"]
  Y["偏航 / 三叶片桨距"] --> A
  A --> R["刚性传动链 / 转速"]
  C["转矩或功率目标"] --> T["唯一转矩执行状态"]
  T --> R
  R --> E["发电机 / 变流器 / 损耗"]
  E --> O["P / Q / I / 热状态 / 保护"]
```

<p class="figure-caption">图 8-4 风机能量链与唯一转矩状态</p>

#### 8.5.5.1 气动功率、偏航和变桨

$$
\begin{aligned}
\theta_e&=\operatorname{wrap}_{[-\pi,\pi)}(\theta_{\mathrm{wind}}-\theta_{\mathrm{yaw}}),\\
v_e&=v\max(0,\cos\theta_e),\qquad A=\pi R^2,\\
\bar\beta&=(\beta_1+\beta_2+\beta_3)/3,\qquad
\lambda=\frac{\omega_rR}{\max(v_e,\varepsilon_v)},\\
P_a&=\frac12\rho A C_p(\lambda,\bar\beta)v_e^3,\\
T_a&=\begin{cases}P_a/\omega_r,&\omega_r>\varepsilon_\omega,\\0,&\text{low-speed safe mode}.\end{cases}
\end{aligned}
$$

<p class="formula-caption">式（8-9）风机气动功率与迎风状态</p>

$C_p(\lambda,\bar\beta)$ 必须由配置明确给出解析函数系数或双线性查表规则，强制 $0\le C_p\le16/27$。若需要静止起动，必须额外配置可验证的低速起动转矩近似；否则零速不擅自自启动。风机保护在切入、切出、超速、停机时统一决定是否允许捕风和并网。

$$
\begin{aligned}
\dot\theta_{\mathrm{yaw}}&=\operatorname{clip}\!\left(
\frac{\operatorname{wrap}(\theta_{\mathrm{yaw}}^*-\theta_{\mathrm{yaw}})}{\tau_y},-r_y,r_y\right),\\
\theta_{{\mathrm{yaw}},k+1}&=\operatorname{wrap}(\theta_{{\mathrm{yaw}},k}+\Delta t\,\dot\theta_{{\mathrm{yaw}},k}),\\
\dot\beta_i&=\operatorname{clip}\left((\beta_i^*-\beta_i)/\tau_{\beta,i},
-r_{\beta,i},r_{\beta,i}\right),\\
\beta_{i,k+1}&=\operatorname{clip}(\beta_{i,k}+\Delta t\,\dot\beta_i,\beta_{\min},\beta_{\max}).
\end{aligned}
$$

<p class="formula-caption">式（8-10）偏航和变桨执行动态</p>

这里 $\theta_{\mathrm{yaw}}^*$ 为目标偏航角；$\beta_{\min},\beta_{\max}$ 为桨距边界(rad)，均由型号参数配置。三支叶片保存独立状态；故障/停机顺桨优先于普通桨距目标。

#### 8.5.5.2 传动链、转矩与能量守恒

$$
\begin{aligned}
J_{\mathrm{eq}}&=J_r+N^2J_g,\qquad \omega_g=N\omega_r,\\
J_{\mathrm{eq}}\dot\omega_r&=T_a-NT_g-D_r\omega_r,\\
E_r&=\tfrac12J_{\mathrm{eq}}\omega_r^2,\qquad
\dot E_r=P_a-T_g\omega_g-D_r\omega_r^2.
\end{aligned}
$$

<p class="formula-caption">式（8-11）传动链及转动能量</p>

转矩执行状态由**唯一控制路径**更新：

$$
T_{g,k+1}=\operatorname{clip}\!\left(
T_{g,*}+(T_{g,k}-T_{g,*})e^{-\Delta t/\tau_g},0,T_{g,\max}\right),\quad
P_e=\eta_g\eta_c T_g\omega_g.
$$

<p class="formula-caption">式（8-12）电磁转矩及实际有功</p>

$T_{g,\max}$ 是配置上限(N·m)。三种运行模式统一计算转矩目标（§8.5.5.4）；转矩是内部执行状态，不提供直接转矩写入接口。实际 $P_e$ 必须由**本步实际** $T_g,\omega_g$ 求出，不能另外积分一套彼此矛盾的实际功率。有功爬坡、额定容量及当步实际转速限制应提前约束电磁转矩；禁止在不调整实际转矩的情况下仅裁剪输出功率。若启动/保护状态不允许发电，输出置零并执行约定的制动或顺桨；不能默默截断动能余额。

#### 8.5.5.3 无功、温度和保护

$$
\begin{aligned}
|Q_*|&\le\sqrt{\max(0,S_{\mathrm{rated}}^2-P_e^2)},\\
Q_{k+1}&=Q_*+(Q_k-Q_*)e^{-\Delta t/\tau_Q},\\
C_{\mathrm{th}}\dot\vartheta_g&=(1-\eta_g\eta_c)T_g\omega_g-h_g(\vartheta_g-\vartheta_a).
\end{aligned}
$$

<p class="formula-caption">式（8-13）无功约束与发电机热状态</p>

本步无功响应之后须再次检查视在容量圆；电压目标必须经无功控制器换算，直接无功控制和电压控制互斥。$Q$、电流及 PF 从同一步的实际有功和电压计算。过温、过速、风速越界、电网掉电触发按配置定义的锁存故障；故障复位不自动忽略仍存在的保护条件。初始状态至少包括叶轮速度、三个桨距、偏航、实际电磁转矩、发电机温度和运行态。

#### 8.5.5.4 最优转速、恒功率及限功率控制

风机配置额定转速、最优叶尖速比、最佳功率系数、最大转矩、功率/桨距/转矩速率上限以及切入/切出条件；**运行时只允许**控制模式、有功需求和功率上限等业务量，不直接写入转速、转矩和三叶片桨距状态。

模式为 `optimal_speed`（0，最优转速）、`constant_power`（1，恒功率）和 `curtailed`（2，限功率）。三个模式互斥，模式变更保留转子角速度和执行器状态，不重置动力学。

定义最优叶尖速比 $\lambda_{\mathrm{opt}}>0$、对应气动系数 $C_{p,\mathrm{opt}}$、叶轮侧转矩系数 $K_{\mathrm{opt}}$、最优叶轮角速度 $\omega_{r,\mathrm{opt}}$：

$$
\omega_{r,\mathrm{opt}}=\frac{\lambda_{\mathrm{opt}}v_e}{R},\qquad
K_{\mathrm{opt}}=\frac{\rho A R^3 C_{p,\mathrm{opt}}}{2\lambda_{\mathrm{opt}}^3},\qquad
T_{g,\mathrm{opt}}=\frac{K_{\mathrm{opt}}\omega_r^2}{N}.
$$

<p class="formula-caption">式（8-14）最佳叶尖速比与最优转矩</p>

在最优转速模式，转矩目标取 $T_{g,\mathrm{opt}}$ 并受到最大转矩和当步额定有功上限约束；实际执行转矩与当步速度计算的功率必须再通过容量检查，必要时限制实际转矩而不是功率显示值。

该平方律是最优转速的简化转矩跟踪策略；实际角速度仍严格由式（8-11）的机械动力学积分，**不允许将风速直接赋给转速**。

恒功率模式将可用范围内的有功需求转换为发电机目标反转矩，限功率模式将额定能力和限功率设定共同作为上界：

$$
P_*=
\begin{cases}
P_{\mathrm{available}},&\text{optimal-speed mode},\\
\min(P_{\mathrm{demand}},P_{\mathrm{available}}),&\text{constant-power mode},\\
\min(P_{\mathrm{limit}},P_{\mathrm{available}}),&\text{curtailed mode},
\end{cases}
\qquad
T_{g,*}=\operatorname{clip}\!\left(
\frac{P_*}{\eta_g\eta_c\max(\omega_g,\varepsilon_\omega)},0,T_{g,\max}
\right).
$$

<p class="formula-caption">式（8-15）风机有功控制模式</p>

$P_{\mathrm{demand}}$ 为外部有功需求(W)，$P_{\mathrm{limit}}$ 为外部有功限制(W)，$P_{\mathrm{available}}$ 为按本步气象、机组状态、机械与电气约束估算的可发有功上限(W)；切入/切出或保护态为零。式（8-15）仅用于恒功率和限功率模式的转矩目标，最优转速模式始终使用式（8-14）的平方律目标。三个模式均由式（8-12）更新**同一个**实际转矩并由传动链得到有功。离散推进明确采用旧状态求气动及目标→更新执行状态→积分转速→得到本步实际电功率；能量余额按统一的步进算法和误差公差检验，不得混合不同时间层的量声称精确守恒。恒功率是**尽力跟踪目标**，低风速或额定约束下必须如实报告未满足功率，不可凭空补足。限功率模式通过功率需求及转速双反馈调整桨距与转矩；单纯减小发电机电磁反转矩会导致转子加速，不是完整的限功率控制。

定义配置参数 $\omega_{r,\mathrm{rated}}$（额定转速，rad/s）、$K_\beta>0$（超速桨距增益，s）、$K_{\beta P}\ge0$（功率超额桨距增益，rad/W）、$\beta_{\mathrm{feather}}$（顺桨目标，rad）和 $\omega_{r,\max}$（转速上限，rad/s）。定义 $P_{\mathrm{req}}$ 为当前模式下的有效目标有功（W），简化桨距控制为：

$$
\beta_* = \operatorname{clip}\!\left(
\beta_{\min}+K_\beta\max(0,\omega_r-\omega_{r,\mathrm{rated}})+K_{\beta P}\max(0,\eta_g\eta_c P_a-P_{\mathrm{req}}),\beta_{\min},\beta_{\mathrm{feather}}
\right),\qquad 0\le\omega_r\le\omega_{r,\max}.
$$

<p class="formula-caption">式（8-16）桨距控制目标</p>

无超速且气动可转换功率不超过目标时，桨距趋于最小捕风角；出现功率超额或超速时，桨距目标增大，再由式（8-10）的伺服限速执行。

保护态直接执行配置的安全顺桨逻辑。$\beta_*$ 是统一桨距目标，不是额外开放的外部控制点。编程顺序为：读取**同一时步**气象快照→计算气动→选模式及转矩/桨距目标→更新三桨距与电磁转矩→积分叶轮速度→计算实际有功、无功、电流、可用功率和保护；防止用未来状态形成隐式代数闭环。

测试至少覆盖风速阶跃引起 $P_a$、$T_a$、$\omega_r$、$T_g$、$P_e$ 连锁变化；恒功率有风能约束；限功率稳态不超限；转速超限触发变桨；三种模式切换不出现动能凭空跃迁。

**能量一致性约束**：上限必须作用于物理执行量（电磁转矩、桨距），不是仅对最终输出执行 `clip`；全部功率、速度和动能使用同一步定义的状态与积分近似。

### 8.5.6 光伏固定物理模型

**适用边界**：组件最大可用直流功率、简化单峰 DC 功率曲线、MPPT 一阶动态及逆变器能量/容量限幅。不模拟真实单二极管曲线、局部遮挡多峰优化和电网谐波。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  G["辐照度 / 气温"] --> T["组件温度"]
  T --> M["阵列可用直流功率"]
  C["MPPT / 直流电压目标"] --> U["DC 电压状态"]
  U --> D["实际 DC P / I"]
  M --> D
  D --> V["逆变器功率与容量约束"]
  V --> O["交流 P / Q / I / 运行态"]
```

<p class="figure-caption">图 8-5 光伏直流到交流能量链</p>

$$
\begin{aligned}
\vartheta_{c,*}&=\vartheta_a+(NOCT-20^\circ{\mathrm{C}})\frac{G}{800\ {\mathrm{W/m^2}}},\\
\vartheta_{c,k+1}&=\vartheta_{c,*}+(\vartheta_{c,k}-\vartheta_{c,*})e^{-\Delta t/\tau_{\mathrm{th}}},\\
P_{\mathrm{mp}}&=\max\left(0,P_{\mathrm{STC}}\frac{G}{G_{\mathrm{STC}}}
[1+\gamma_T(\vartheta_c-\vartheta_{\mathrm{STC}})]\right).
\end{aligned}
$$

<p class="formula-caption">式（8-17）光伏组件温度与 MPPT 动态</p>

采用以下**明确的近似功率—电压曲线**（不是实际短路 I–V 特性），并约束 $U_{\mathrm{oc}}>U_{\mathrm{mp}}>0$：

$$
\begin{aligned}
\phi(U)&=\begin{cases}
U/U_{\mathrm{mp}},&0\le U<U_{\mathrm{mp}},\\
(U_{\mathrm{oc}}-U)/(U_{\mathrm{oc}}-U_{\mathrm{mp}}),&U_{\mathrm{mp}}\le U\le U_{\mathrm{oc}},\\
0,&\text{otherwise},
\end{cases}\\
P_{\mathrm{dc}}&=P_{\mathrm{mp}}\phi(U_{\mathrm{dc}}),\qquad
I_{\mathrm{dc}}=\begin{cases}P_{\mathrm{dc}}/U_{\mathrm{dc}},&U_{\mathrm{dc}}>0,\\0,&U_{\mathrm{dc}}=0.\end{cases}
\end{aligned}
$$

<p class="formula-caption">式（8-18）光伏直流功率近似</p>

MPPT 开启时目标直流电压取 $U_{\mathrm{mp}}$；关闭时取配置的 `dc_voltage_setpoint`。实际电压按式（8-2）以 $\tau_{\mathrm{mppt}}$ 更新。$U_{\mathrm{mp}},U_{\mathrm{oc}}$ 随气象条件的变化要么由显式参数曲线规定，要么采用声明的常值近似。

$$
0\le P_{\mathrm{ac}}\le\min(\eta_{\mathrm{inv}}P_{\mathrm{dc}},P_{\mathrm{ac,rated}},P_{\mathrm{command}}),\qquad
|Q|\le\sqrt{\max(0,S_{\mathrm{inv}}^2-P_{\mathrm{ac}}^2)}.
$$

<p class="formula-caption">式（8-19）光伏逆变器有功无功能力</p>

此处 $P_{\mathrm{ac,rated}}$ 是逆变器交流额定有功(W)，$P_{\mathrm{command}}$ 是非负有功控制上限(W)，$S_{\mathrm{inv}}$ 是额定视在容量(VA)。

实际输出可以一阶响应，但每一步仍以**当步**直流可用功率限额，夜间、停机和逆变器故障必须零注入。初值至少包含组件温度、直流电压、MPPT 状态、逆变器运行状态。PV 的组件冷却风速仅来自显式气象绑定，不自动复用任意风机数据。

### 8.5.7 储能固定物理模型

**适用边界**：内部化学储能、目标 SOC 或有功需求两种互斥模式、简化 OCV—内阻直流电路、PCS 双向效率和一阶热模型。不模拟单体不一致、复杂电化学扩散和真实老化寿命预测。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  C["AGC / 本地功率 / FFR"] --> L["PCS、SOC 和电流可行域"]
  L --> P["实际充放电功率"]
  P --> E["电池能量与 SOC"]
  E --> V["OCV / 内阻 / DC 电流"]
  V --> T["热状态与可选 SOH"]
  T -.->|"下一步保护"| L
  P --> O["交流 P / Q / I / BMS 状态"]
```

<p class="figure-caption">图 8-6 储能功率、能量和保护反馈</p>

$$
\begin{aligned}
SOC&=E/E_{\mathrm{rated}},\\
P_{\mathrm{dc}}&=\begin{cases}
P_{\mathrm{ac}}/\eta_{\mathrm{dis}},&P_{\mathrm{ac}}\ge0,\\
\eta_{\mathrm{ch}}P_{\mathrm{ac}},&P_{\mathrm{ac}}<0,
\end{cases}\\
E_{k+1}&=E_k-\Delta t\,U_{\mathrm{oc}}I_b,\qquad E_{\min}\le E_{k+1}\le E_{\max}.
\end{aligned}
$$

<p class="formula-caption">式（8-20）储能 SOC 与化学能积分</p>

$E$ 是电池内部等效化学储能，不是端口电能累计。端口功率为 $P_{\mathrm{dc}}=U_bI_b$，内部化学功率为 $U_{\mathrm{oc}}I_b=P_{\mathrm{dc}}+I_b^2R_b$；内阻热耗散必须计入化学能下降（充电时也减少净储能增加量）。$\eta_{\mathrm{ch}},\eta_{\mathrm{dis}}$ **仅代表 PCS 交流/直流变换效率**，电池内阻损耗不再重复计算为效率。必须**先**按端口、电流、化学能余额限缩实际功率，**再**积分式（8-20）；不得事后钳制 SOC。电池电路采用：

$$
\begin{aligned}
U_b&=U_{\mathrm{oc}}(SOC,\vartheta_b)-R_bI_b,\qquad P_{\mathrm{dc}}=U_bI_b,\\
I_b&=\begin{cases}
\frac{2P_{\mathrm{dc}}}{U_{\mathrm{oc}}+\sqrt{U_{\mathrm{oc}}^2-4R_bP_{\mathrm{dc}}}},&R_b>0,\\
P_{\mathrm{dc}}/U_{\mathrm{oc}},&R_b=0,
\end{cases}\\
U_b&=U_{\mathrm{oc}}-R_bI_b.
\end{aligned}
$$

<p class="formula-caption">式（8-21）电池端口电压电流约束</p>

`ocv_curve` 定义 $U_{\mathrm{oc}}$ 随 SOC/温度的可插值关系，须满足 $U_{\mathrm{oc}}>0$。先检查判别式非负、$U_b>0$、$\lvert I_b\rvert \le I_{\max}$，并验证预测能量 $E_k-\Delta t U_{\mathrm{oc}}I_b\in[E_{\min},E_{\max}]$；不满足时按固定容差缩小实际 $P_{\mathrm{ac}}$，重算端口功率、电流和 SOC 变化，直到可行或判定本步无可用功率。不得输出无效根或在积分后裁剪掩盖能量差。

$$
\begin{aligned}
C_b\dot\vartheta_b&=I_b^2R_b-h_b(\vartheta_b-\vartheta_a)-P_{\mathrm{cooling}},\\
SOH_{k+1}&=\max(SOH_{\min},SOH_k-c_{\mathrm{age}}|I_b|\Delta t)\quad(\text{aging enabled}).
\end{aligned}
$$

<p class="formula-caption">式（8-22）电池热状态与 SOH</p>

$SOH_{\min}$ 是配置健康状态下界；老化禁用时 SOH 保持。PCS 先施加充/放电功率、SOC、电压、电流与温度边界，再给出双向有功，最后在同一容量圆内计算无功：

$$
-P_{\mathrm{charge,max}}(SOC)\le P_{\mathrm{ac}}\le P_{\mathrm{discharge,max}}(SOC),\qquad
|Q|\le\sqrt{\max(0,S_{\mathrm{PCS}}^2-P_{\mathrm{ac}}^2)}.
$$

<p class="formula-caption">式（8-23）储能 PCS 有功无功能力</p>

$P_{\mathrm{charge,max}},P_{\mathrm{discharge,max}}$ 是配置导出的当步可用功率(W)，$S_{\mathrm{PCS}}$ 是 PCS 额定视在容量(VA)。初始状态至少包含 SOC、SOH、温度、PCS/BMS 运行态；充放电互锁、故障锁存和复位由明确状态机定义，不能交给随机值生成器决定。

#### 8.5.7.1 储能目标 SOC 控制与 PCS 无功能力

储能运行策略在配置中选择 `power_demand`（有功需求）或 `soc_target`（目标 SOC）；两种设定可预先写入，但**只有配置中选定的策略具有执行权**，不因写入某个点而隐式切换策略。

若加入 PPC 调度，须按场景配置唯一确定本地或 PPC 的有功来源，禁止双重叠加。$SOC_*$ 是目标荷电状态（0～1），$K_{\mathrm{SOC}}>0$ 是 SOC 比例调节系数（W），$P_{\mathrm{charge,max}}$、$P_{\mathrm{discharge,max}}$ 分别为实际可充/放功率上限（W）：

$$
P_*=\begin{cases}
P_{\mathrm{demand}},&\text{power-demand mode},\\
\operatorname{clip}\!\left(K_{\mathrm{SOC}}(SOC-SOC_*),
-P_{\mathrm{charge,max}},P_{\mathrm{discharge,max}}\right),&\text{SOC-target mode}.
\end{cases}
$$

<p class="formula-caption">式（8-24）储能有功目标与 SOC 调节</p>

$P_{\mathrm{demand}}$ 是有功需求(W)。实际 $P_{\mathrm{ac}}$ 经 PCS 功率/电流、SOC 边界、爬坡及热保护约束后，进入式（8-20）的化学储能积分。外部设置目标 SOC **不修改当前 SOC**。如果实际 SOC 低于目标，指令为负（充电）；高于目标则为正（放电）。在目标附近配置 SOC 死区，避免来回切换。

储能是否允许独立无功补偿由型号参数 `reactive_support_enabled` 决定；具备四象限 PCS 的设备允许 $P_{\mathrm{ac}}=0$ 而 $Q\ne0$，但始终满足：

$$
P_{\mathrm{ac}}^2+Q^2\le S_{\mathrm{PCS}}^2,\qquad
Q=\begin{cases}
\operatorname{clip}\left(Q_*, -\sqrt{S_{\mathrm{PCS}}^2-P_{\mathrm{ac}}^2},\sqrt{S_{\mathrm{PCS}}^2-P_{\mathrm{ac}}^2}\right),&\text{reactive-enabled and online},\\
0,&\text{otherwise}.
\end{cases}
$$

<p class="formula-caption">式（8-25）储能无功控制及视在容量</p>

$Q_*$ 为外部无功需求(var)，$S_{\mathrm{PCS}}$ 为 PCS 额定视在容量(VA)。不得以此方程假定所有 PCS 均具备无功补偿能力；直流侧能量不足限制有功，不意味着可绕开交流侧电流和运行状态限制。测试须包含零有功无功补偿、容量圆约束、禁用无功、SOC 目标充放电方向和实际 SOC 随时间连续变化。

### 8.5.8 电网固定物理模型

**适用边界**：公共耦合点单母线、平衡三相、小电压偏差下的线性 R/X 近似；不求解任意多母线潮流、不计算电磁暂态。频率使用外部输入或显式启用的等效动态，两者互斥。

$$
P_\Sigma=\sum_{i=1}^{n}P_i,\qquad
Q_\Sigma=\sum_{i=1}^{n}Q_i,\qquad
S_\Sigma=\sqrt{P_\Sigma^2+Q_\Sigma^2}.
$$

<p class="formula-caption">式（8-26）场站有功无功汇总</p>

$$
U_{LL}\approx U_s+\frac{R_gP_\Sigma+X_gQ_\Sigma}{U_0},\qquad
I_\Sigma=\frac{S_\Sigma}{\sqrt3\,U_{LL}}\quad(U_{LL}>0).
$$

<p class="formula-caption">式（8-27）简化电网电压及电流</p>

$R_g,X_g$ 为每相等值电阻、电抗，$P_\Sigma,Q_\Sigma$ 为三相总功率；注入为正时采用上述电压方向约定。电压低于配置边界时进入脱网/保护，不套用小扰动近似。

外生频率模式：

$$
f_k=f_{{\mathrm{input}},k},\qquad
\Delta f_k=f_k-f_0,\qquad
ROCOF_k=\frac{f_k-f_{k-1}}{\Delta t}.
$$

<p class="formula-caption">式（8-28）频率偏差及变化率</p>

动态频率模式：

$$
\frac{2HS_b}{f_0}\frac{\mathrm df}{\mathrm dt}
=\Delta P-D_f(f-f_0).
$$

<p class="formula-caption">式（8-29）简化频率动力学</p>

$S_b>0$、$H>0$、$f_0>0$；$\Delta P$ 必须由外部发电—负荷失衡明确给定，不能无条件令其等于 $P_\Sigma$。电网在设备输出确定后聚合，PPC 下一步才读取电网输出；故障或断网时不得产生非有限电流值。

### 8.5.9 电厂控制（PPC）固定物理模型

本节 PPC 为 **Data Generator 内部的虚拟设备响应模型**，只根据已授权的模拟场景和输入计算可观测的功率设定/测量响应，用于测试信号与物理约束，不充当 DCEMS、EnergyManager 或 Commander 的实际控制决策模块。

真实控制指令必须沿 G1→Commander→G2→Data Generator 的冻结接口进入，虚拟 PPC 不可反向绕过该链路下发工业设备控制，也不得以内部设定值代替外部闭环执行反馈。

**适用边界**：有限容量与爬坡率下的 AGC 有功分配、AVC 无功/电压模式、按死区和下垂的快速频率响应。不模拟完整厂商 AGC/AVC 策略和复杂调度优化。PPC 是独立模拟设备，不能替代 Commander 短期查询和权限控制。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  A["AGC 总有功设定"] --> D["有界加权分配"]
  U["AVC 电压或无功设定"] --> Q["容量约束无功分配"]
  F["上一时步频差"] --> R["FFR 死区与下垂"]
  D --> L["设备可用能力 / 爬坡"]
  Q --> L
  R --> L
  L --> W["风 / 光 / 储实际执行"]
  W --> B["PCC 功率、电压与频率"]
  B -.->|"下一步反馈"| D
  B -.->|"下一步反馈"| Q
  B -.->|"下一步反馈"| R
```

<p class="figure-caption">图 8-7 PPC 分配与单步延迟反馈</p>

设第 $i$ 台设备的前一步实际有功为 $P_{i,k}$、爬坡率为 $r_i$ (W/s)，则：

$$
L_i=\max(P_{i,\min},P_{i,k}-r_i\Delta t),\qquad
H_i=\min(P_{i,\max},P_{i,k}+r_i\Delta t).
$$

<p class="formula-caption">式（8-30）设备有功可行区间</p>

$$
P_{i,\mathrm{AGC}}=\operatorname{clip}(L_i+\alpha w_i,L_i,H_i),\qquad
\sum_iP_{i,\mathrm{AGC}}=
\operatorname{clip}\!\left(P_{\mathrm{AGC,set}},\sum_iL_i,\sum_iH_i\right).
$$

<p class="formula-caption">式（8-31）场站 AGC 设备分配</p>

对于 $w_i>0$ 的参与设备，$\alpha$ 由固定设备排序和容差的单调水位求解；$w_i=0$ 不参与增量分配，需确保其基准值也明确。无可行解或设定超过总上/下界时记录 `unserved_power_command`，不得伪称已完成调度。

AVC 的无功目标模式和电压模式互斥：

$$
Q_{\mathrm{req}}=\begin{cases}
Q_{\mathrm{AVC,set}},&\text{reactive-power mode},\\
\operatorname{clip}\!\left(K_U(U_{\mathrm{set}}-U_{LL}),Q_{\min},Q_{\max}\right),&\text{voltage mode}.
\end{cases}
$$

<p class="formula-caption">式（8-32）AVC 电压/无功需求</p>

其中 $Q_{\min},Q_{\max}$ 为电厂可分配无功边界(var)，需从参与设备的真实可用容量聚合。设备容量限制为：

$$
|Q_i|\le\sqrt{\max(0,S_{i,\mathrm{rated}}^2-P_i^2)}.
$$

<p class="formula-caption">式（8-33）设备视在容量约束</p>

频率偏差 $\Delta f=f-f_0$，FFR 原始增量为：

$$
\Delta P_{\mathrm{FFR}}=
\begin{cases}
-K_f(\Delta f-d_f),&\Delta f>d_f,\\
0,&|\Delta f|\le d_f,\\
-K_f(\Delta f+d_f),&\Delta f<-d_f.
\end{cases}
$$

<p class="formula-caption">式（8-34）快速频率响应死区</p>

FFR 必须按当前设备正/负可用功率及储能 SOC 分配；风、光无上调裕量时不得凭空增加功率。AGC、AVC、FFR 的指令输出是**设定值**，电厂实际反馈必须由各设备实际执行值聚合得到。跟踪误差、未服务目标和恢复过程均应暴露为相应已登记的数据点。初始状态包括各控制模式、使能、上次分配值和反馈快照。

### 8.5.10 模型输入和状态生效规则

每个 Generation 固定绑定已生效的场景版本、共享设备型号/点表、设备型号物理参数、气象场景及初始状态。运行时只接纳 §8.6 明确为外部可控的变量；

配置参数一律通过 §9 的配置流程修改，不能伪装成实时控制输入。模型输入在 `effective_step` 的边界原子安装；

停止、更换或重启 Generation 时禁止旧命令写入新运行实例。随机模型不需要设备方程，物理模型只能采用已登记的五类固定简化方程。

### 8.5.11 控制接口与配置的权威出处

`ListVariables(generation_id,device_id)` 的变量集合是该设备的**有效模型变量目录**：包括已登记的 PointTable 控制/测量点，也包括绑定气象场景的两个独立输入。后者由模型 Schema 定义元数据并使用 `source=WEATHER_INPUT`；响应层的 `point_table_version` 仍表示当前设备关联的共享点表版本，不是气象输入所属版本；`UpdateVariables` 的 `point_id` 据此解析，不强行要求气象输入存在于 Modbus PointTable。整批更新与幂等语义仍以 §7.2 和 §7.4 为准。

运行时变量发现、批量输入更新、幂等和权限见 §7.2 与 §7.4；当前配置与安全 Reload 见 §9；Modbus PointTable、设备型号物理参数清单及业务控制权限见 §8.6。此处不重复定义 RPC、配置字段或点位元数据。

### 8.5.12 物理模型编码不变量

物理模型须保持：同一步时间戳与确定性随机流；风机的转矩—转速—功率一致性；光伏直流/交流能量界限；储能化学能、端口功率与内阻热损耗守恒；电网三相有功/无功聚合；PPC 设定与实际反馈分离；所有设备限幅及保护前置。具体单测、系统测试和追溯以第 10 章为准，不在本章维护第二份测试矩阵。

### 8.5.13 模型边界和参数实例

仿真与真实设备均通过 Configuration 当前 `dev_model`、`inst_device` 和 `pt_table` 解析；

场景及模型参数由 `task_data_generator.scenario`、`task_data_generator.model_parameters` 提供，不重复写入点表或运行引导 YAML。业务值定位键为 `device_id` + `point_id`。

<p class="table-caption">表 8-8 模型设备参数及边界示例（模型、设备示例）</p>

| 模型 | 设备示例 | 设备型号 | 点表名称 |
|---|---|---|---|
| 风机 | `WTG_SIM01`～`WTG_SIM03` | `wtg_sim` | `modbus_wtg_sim` |
| 光伏 | `PV_SIM01` | `pv_sim` | `modbus_pv_sim` |
| 储能 | `BESS_SIM01` | `bess_sim` | `modbus_bess_sim` |
| 电网 | `GRID_SIM01` | `grid_sim` | `modbus_grid_sim` |
| 电厂控制 | `PPC_SIM01` | `plant_controller_sim` | `modbus_plant_controller_sim` |

当 $U_{LL}\le0$，禁止计算式（8-3）中的电流，输出不可用状态并触发已配置保护。状态和输出禁止出现 NaN/Infinity；对保护失效、越界、无有效能量输入等情况，不得仅靠最后一层限幅掩盖模型错误。

**任务结构化 JSON 示例（Configuration 的 `task_data_generator.scenario` 与 `model_parameters` 两个字段）：**

```json
{
  "scenario": {
    "version": "1.0.0",
    "source": {"kind": "simulation", "interval_seconds": 1.0},
    "devices": [
      {"device_id": "turbine-01", "model_ref": "random-01",
       "points": [{"point_id": "active_power"}]}
    ],
    "gateways": [
      {"gateway_id": "gateway-task-01", "device_id": "turbine-01"}
    ]
  },
  "model_parameters": {
    "models": {
      "random-01": {
        "kind": "random",
        "seed": 42,
        "rules": {
          "active_power": {
            "distribution": "uniform",
            "min": 100000.0,
            "max": 900000.0
          }
        }
      }
    }
  }
}
```

示例中的设备、点和 Gateway Task ID 必须真实存在于当前 Configuration；其中 `scenario` 与 `model_parameters` 为 Configuration 当前 Task 中的结构化字段，不是外部业务 YAML。

气象是物理设备的**外部输入层**，而非风机或光伏内部状态。可设置常值，也可按固定时间规律叠加可复现的随机扰动。每个气象变量在每个时步只计算一次，供所有显式绑定到同一气象场景的设备消费；

不同气象场景可使用不同种子。外部 `UpdateVariables` 只允许改变第 8 章列明的直接气象操作输入（平均风速、风向）；

湍流度、参考辐照度、气温基值及其变化规律均由场景配置管理，不直接覆盖物理输出。**不生成未绑定的数据点，也不自动把风机风速当作所有光伏设备的风速。**

气象场景由独立来源管理，每个气象变量在单步只计算一次，同一场景明确绑定的设备共享同一步气象快照；不同场景可各自采用确定性种子。

外部 `UpdateVariables` 仅能修改已登记的气象操作输入，不能通过写入设备测量点直接修改计算结果。风机转矩/桨距、PV 直流 MPPT、储能 SOC 和内阻损耗的唯一算法分别以 §8.5.5～§8.5.7 的公式和规则为准，不在本节复制第二套算法。

## 8.6 气象、配置参数与 Modbus 点表的独立契约

本节将**气象条件**、**模型配置参数**与**实际 Modbus PointTable** 分开。配置参数**不进入 PointTable**；

气象控制输入由 Data Generator 气象场景管理，不伪装成每台风机或光伏的私有寄存器。设备点表只保留需要对外观察的测量量和少量真正业务控制设定。

删除启停/复位、内部执行器使能、直接变桨/转矩命令等非必要外部控制点；物理模型内部可保留运行保护状态机，但不开放其内部动作命令。

### 8.6.1 外部气象条件（独立于设备 PointTable）

<p class="table-caption">表 8-9 气象、配置参数与 Modbus 点表的独立契约：外部气象条件（独立于设备 PointTable）</p>

| 气象量 | 变量简单说明 | 外部控制 | 配置参数 | 所属与生效说明 |
|---|---|---|---|---|
| `wind_speed_mean` | 期望平均风速，m/s | 是 | 否 | 气象场景输入；瞬时 `wind_speed` 由模型产生 |
| `wind_direction` | 来流风向，° | 是 | 否 | 气象场景输入，用于偏航误差 |
| `turbulence_intensity` | 风速湍流度，无量纲 | 否 | 是 | 配置文件决定随机分布参数 |
| `air_density` | 气动计算空气密度，kg/m³ | 否 | 是 | 配置参数或声明的大气公式 |
| `irradiance` | 本步日照辐照度，W/m² | 否 | 否 | 气象模型生成输出；可由外部**气象数据源**绑定，不是设备控制命令 |
| `ambient_temperature` | 本步环境气温，°C | 否 | 否 | 气象模型生成输出 |
| `irradiance_clear_w_m2` | 晴空参考辐照度 | 否 | 是 | 场景参数 |
| `cloud_factor_target` | 遮云强度目标 | 否 | 是 | 场景参数 |
| `temperature_mean_c` | 基准环境温度 | 否 | 是 | 场景参数 |

不同设备可绑定同一气象场景；同一瞬时风速只生成一次再被绑定设备共享。只有风机 `wind_speed` 作为监测点进入风机 PointTable。外部用户可控制平均风速和风向，但不直接写入派生瞬时风速、光照和环境温度。

**气象输入路由**：`wind_speed_mean`、`wind_direction` 是固定气象模型的运行时变量，不属于 Modbus PointTable，也不占寄存器地址。

绑定同一 `weather_ref` 的任一设备，均可用其 `generation_id + device_id` 通过 `ListVariables` 发现这两个气象输入，并经 `UpdateVariables` 修改共享气象场景。

`point_id` 在此为模型变量标识，由气象变量 Schema 给出数据类型、单位和边界；`ModelVariable.source` 对这类变量标记为 `WEATHER_INPUT`、其 `business_point_id` 为空；

响应 `point_table_version` 只指设备点表，不绑定气象模型。一个天气场景只有一份状态，合法输入在单写者队列按接收序号和 `effective_step` 生效，对所有绑定设备产生一致影响；

同批重复点拒绝，随机状态不得重新播种。不增加气象设备或额外 RPC。

### 8.6.2 设备型号物理参数（不属于共享模板或 Modbus PointTable）

**配置归属**：以下固定物理参数仅声明于 Configuration 设备型号和场景当前结构化配置中的物理参数，由当前 `dev_model.id` 与 `device_config_identity` 内容寻址身份共同标识。

Data Generator 的当前 Scenario/Task 仅选择设备、运行模型、气象工况及外部控制关系，不得重复额定参数。

Point Table 只登记工业协议点位及业务语义。修改物理参数时，由 Configuration 更新当前业务对象，Data Generator 经显式 Reload 或重启后重新校验与安全装配。

本表中 **必填** 表示启用相应固定物理模型时必须给定有效值；**可选** 表示算法明确启用该功能时才要求配置。所有数值为可配置参数，不把示例设备的容量固定为 2 MW、1 MW 等型号。

运行中不得通过 `UpdateVariables` 修改；变更须更新 Configuration 当前对应 Model/Task 资源，由 CLI 显式 Reload 或重新启动服务并完成安全验证后安全激活或重启生效。

#### 8.6.2.1 风机物理参数

<p class="table-caption">表 8-10 气象、配置参数与 Modbus 点表的独立契约：设备型号物理参数（不属于共享模板或 Modbus PointTable）</p>

| 参数名 | 含义 | 单位 | 要求 |
|---|---|---|---|
| `rated_power_w` | 额定交流有功功率 | W | 必填，$>0$ |
| `rated_apparent_power_va` | 变流器额定视在容量 | VA | 必填，$≥$ 额定有功 |
| `rated_wind_speed_m_s` | 额定风速，控制区间和额定工况参考 | m/s | 必填，位于切入与切出风速之间 |
| `rated_rotor_speed_rad_s` | 额定叶轮角速度 | rad/s | 必填，$>0$ 且不大于最高允许角速度 |
| `max_rotor_speed_rad_s` | 最大允许叶轮角速度 | rad/s | 必填，大于额定转速 |
| `cut_in_speed_m_s`、`cut_out_speed_m_s` | 切入/切出风速 | m/s | 必填，$0\le$ 切入 $<$ 额定 $<$ 切出 |
| `rotor_radius_m` | 叶轮半径 | m | 必填，$>0$ |
| `rotor_inertia_kg_m2`、`generator_inertia_kg_m2` | 叶轮、发电机惯量 | kg·m² | 必填，正值 |
| `gear_ratio` | 传动比（直驱为 1） | 1 | 必填，$>0$ |
| `cp_curve`、`lambda_opt`、`cp_opt` | 气动功率系数曲线及最优工作点 | 1 | 必填，$0\le C_p\le16/27$、最优速比正值 |
| `generator_efficiency`、`converter_efficiency` | 发电机/变流器效率 | 1 | 必填，$(0,1]$ |
| `max_generator_torque_nm`、`torque_tau_s` | 转矩限额与响应时间 | N·m、s | 必填，正值 |
| `pitch_min_rad`、`pitch_feather_rad`、`pitch_tau_s`、`pitch_rate_rad_s` | 桨距范围和执行机构动态 | rad、s、rad/s | 必填，合法顺序及正时间常数 |
| `pitch_speed_gain_s`、`pitch_power_gain_rad_w` | 超速、超功率桨距比例增益 | s、rad/W | 必填，非负，超速增益为正 |
| `shaft_damping_nm_s_rad`、`yaw_tau_s`、`yaw_rate_rad_s` | 传动阻尼、偏航动态 | 对应 SI 单位 | 必填，合法非负/正值 |

额定风速定义了**参考运行点**，不自动强制模型气动功率在该点等于额定值；配置加载时应检查在标准空气密度及额定转速下，选定 $C_p$ 曲线是否允许达到额定有功。允许数值容差及变桨损失，但若参数相互矛盾则拒绝场景，而非偷偷调整 $C_p$。发电机额定速度由传动比和叶轮额定速度计算，不能再配置互相冲突的第二个额定转速。

#### 8.6.2.2 光伏物理参数

<p class="table-caption">表 8-11 气象、配置参数与 Modbus 点表的独立契约：设备型号物理参数（不属于共享模板或 Modbus PointTable）</p>

| 参数名 | 含义 | 单位 | 要求 |
|---|---|---|---|
| `array_peak_power_w` | 光伏阵列 STC 直流峰值功率 | W | 必填，$>0$ |
| `inverter_rated_power_w` | 逆变器额定交流有功 | W | 必填，$>0$ |
| `inverter_rated_apparent_power_va` | 逆变器额定视在容量 | VA | 必填，不小于额定交流有功 |
| `stc_irradiance_w_m2`、`stc_cell_temperature_c` | 标准辐照度、标准电池片温度 | W/m²、°C | 必填，辐照度正值 |
| `noct_c`、`power_temp_coefficient_per_k` | 额定工作电池温度、功率温度系数 | °C、1/K | 必填 |
| `mppt_voltage_v`、`open_circuit_voltage_v` | MPPT 和开路电压 | V | 必填，$0<U_{\mathrm{mp}}<U_{\mathrm{oc}}$ |
| `mppt_tau_s`、`thermal_tau_s`、`inverter_efficiency` | MPPT、温度惯性与逆变效率 | s、s、1 | 必填，时间常数正、效率在 $(0,1]$ |

这里**不另设额定风速**；光伏可用有功由辐照度和电池温度决定，实际输出由逆变器容量限制。

#### 8.6.2.3 储能物理参数

<p class="table-caption">表 8-12 气象、配置参数与 Modbus 点表的独立契约：设备型号物理参数（不属于共享模板或 Modbus PointTable）</p>

| 参数名 | 含义 | 单位 | 要求 |
|---|---|---|---|
| `rated_energy_wh` | 电池额定化学储能容量 | Wh | 必填，$>0$；模型内部换算 J |
| `pcs_rated_active_power_w` | PCS 额定充/放有功 | W | 必填，$>0$ |
| `pcs_rated_apparent_power_va` | PCS 额定视在容量 | VA | 必填，不小于额定有功 |
| `soc_min`、`soc_max`、`initial_soc` | SOC 允许范围与初值 | 1 | 必填，$0\le min<initial<max\le1$ |
| `charge_efficiency`、`discharge_efficiency` | PCS 充、放电 AC/DC 效率 | 1 | 必填，$(0,1]$，电池内阻损耗另计 |
| `ocv_curve`、`internal_resistance_ohm` | OCV—SOC 曲线与等效内阻 | V、Ω | 必填，开路电压正、内阻非负 |
| `max_battery_current_a`、`initial_battery_temperature_c` | 直流电流上限与初温 | A、°C | 必填，电流正 |
| `control_strategy` | `power_demand` 或 `soc_target` | enum | 必填，二选一 |
| `soc_control_gain_w`、`soc_deadband` | SOC 目标控制增益与死区 | W、1 | 目标 SOC 模式必填 |
| `reactive_support_enabled` | 是否支持 PCS 无功补偿 | bool | 必填；为 false 时无功输出为零 |
| `thermal_parameters` | 电池热容、散热及冷却规则 | SI | 启用热模型时必填 |

储能不设额定风速、额定转速；额定容量用 **Wh**，额定功率用 **W**，两者独立配置，不以固定充放电小时数推算。允许将实际 SOC 作为状态初始化值，但后续只可通过功率积分变化；外部控制的是目标 SOC 或功率需求。

#### 8.6.2.4 电网与 PPC 参数

<p class="table-caption">表 8-13 气象、配置参数与 Modbus 点表的独立契约：设备型号物理参数（不属于共享模板或 Modbus PointTable）</p>

| 模型 | 必需配置及含义 |
|---|---|
| 电网 | `nominal_voltage_v`（PCC 标称线电压）、`source_voltage_v`（等值电源电压）、`nominal_frequency_hz`（额定频率）、`grid_r_ohm`、`grid_x_ohm`（每相等值阻抗）、`frequency_mode`（外生/动态）；动态频率模式另需 `inertia_s`、`base_power_w`、`frequency_damping_w_hz` |
| PPC | `participating_device_ids`、`allocation_weights`、`agc_ramp_w_s`、`avc_mode`、`ffr_deadband_hz`、`ffr_droop_w_hz`；容量来自已配置的参与设备额定值，不再配置第二份电厂额定功率 |

**示例参数不代表默认值**：可在测试场景配置风机 2 MW、额定风速 12 m/s、额定叶轮转速 1.6 rad/s；光伏阵列 1 MWp、逆变器 0.9 MW；储能 1 MWh、PCS 0.5 MW / 0.55 MVA。正式场景必须显式填写参数，不能依赖文件名暗示容量。

#### 8.6.2.5 Modbus PointTable 通用地址与编码规则

以下五张表定义仿真点表的**正式工业地址与业务量规划**；配置装配和真实 Gateway 读回必须逐项校验 Configuration 当前 `pt_`、`inst_`、`dev_` 关系和 Modbus 协议扩展，再以真实 G2 协议服务端读回作为验收证据。业务点表仅通过 Configuration 正式 DTO 获取。

- 地址为 Modbus PDU **从 0 起始的偏移**，不是带 3xxxx/4xxxx 的人工显示号；每个设备模板均从 input 和 holding 区独立编号。所有点默认 `slave_id: 1`、`scale: 1.0`、`offset: 0.0`、`point_groups: [all, measurement]`，可控点为 `[all, control]`。float32/int32 使用连续两个寄存器；uint16 使用一个寄存器。实际字节序/字序从协议模板明确配置并测试。
- `bool` 在 Modbus 寄存器中以 `uint16` 编码 0/1，枚举以 `int16` 编码，必须声明枚举代码集合；模型逻辑变量仍分别是 bool 和枚举类型，gRPC 必须验证对应 `ScalarValue` 类型，不宽松接受浮点伪布尔值。协议转换在 Gateway 边界执行；本节点表不使用线圈地址。
- 为避免复用已存在但语义不相同的业务点，新的仿真业务量必须在 Configuration `pt_business_point` 中注册并校验 `sim_<point_id>` 语义；同名点如风机/光伏 `active_power` 可以共享 `sim_active_power`，登记类型和工程单位必须与本表一致。表中已有业务点 ID 可精确复用；凡带 `sim_` 的 ID 都是**待新增登记契约**，未经登记校验通过不得启动。
- `unit` 列使用 Configuration `meta_unit` 的正式单位 ID，不是 W/var 等显示单位；`none` 仅用于枚举和布尔编码。需要真实设备配置覆盖时不得复用本仿真模板修改现场点表。表中“配置参数”全部为**否**，因为参数已经移出 PointTable。
- 外部可控的 holding 点仅经授权可写；物理模型内部状态和结果为 input 只读。直接写入控制应经 Data Generator 的类型/权限与有效步校验；不能绕开安全边界改状态。风机外部控制模式、功率目标、限功率目标互斥按模式生效。PPC 对设备的指令走内部绑定，不凭空写设备两个相互冲突的 holding 点。

**SQLite 点表与控制/测量点映射示例：**

<p class="table-caption">表 8-14 当前点表结构化映射示例</p>

| 数据主题/对象 | 示例字段与关系 | 说明 |
|---|---|---|
| `pt_table` | `name`、`protocol=modbus` | 每协议唯一当前点表，实际名称来自 Configuration |
| `pt_set`、`pt_point` | `set_id`、`name=active_power_setpoint`、`raw_dtype`、`raw_unit` | 输入点协议值及工程转换定义 |
| `pt_business_point` | `name`、`dtype`、`unit` | 业务点标准类型及单位 |
| `pt_member`、`pt_point_group` | 点表成员、点组关联 | 同一点可属于多个组，不改变协议点与业务点唯一映射 |
| `pt_point_ext_modbus` | 寄存器类型、地址、数量及字序相关参数 | 工业地址由协议扩展定义 |
| `dev_model`、`inst_device`、`task_data_generator` | 当前型号、设备实例及生成任务 | 按 Farm、设备和协议点表的有效关联读取 |

以下五类 Modbus 点表确定目标变量与地址规划；实际配置必须经 Configuration 正式 DTO 校验，并使用真实 G2 工业协议读回验证。实际部署及联测必须对照当前 `pt_*`、`inst_*` 数据、G2 协议服务器、字段类型、单位及地址读回，发现差异按设计—配置契约单独裁决。

### 8.6.3 风机 Modbus 点表（32 项）

<p class="table-caption">表 8-15 气象、配置参数与 Modbus 点表的独立契约：风机 Modbus 点表（32 项）</p>

| `point_id` | 变量简单说明 | `business_point_id` | `data_type` | unit | `register_type` | address / count | 外部控制 | 配置参数 |
|---|---|---|---|---|---|---|---|---|
| `wind_speed` | 轮毂瞬时风速 | `wind_speed` | `float32` | `meter_per_second` | `input` | 0 / 2 | 否 | 否 |
| `effective_wind_speed` | 考虑偏航后的等效风速 | `sim_effective_wind_speed` | `float32` | `meter_per_second` | `input` | 2 / 2 | 否 | 否 |
| `yaw_angle` | 机舱偏航角 | `sim_yaw_angle` | `float32` | `degree` | `input` | 4 / 2 | 否 | 否 |
| `yaw_error` | 偏航方向误差 | `sim_yaw_error` | `float32` | `degree` | `input` | 6 / 2 | 否 | 否 |
| `tip_speed_ratio` | 叶尖速比 | `sim_tip_speed_ratio` | `float32` | `ratio_one` | `input` | 8 / 2 | 否 | 否 |
| `power_coefficient` | 风能利用系数 | `sim_power_coefficient` | `float32` | `ratio_one` | `input` | 10 / 2 | 否 | 否 |
| `pitch_angle_1` | 第一叶片实际桨距 | `blade_1_pitch_angle` | `float32` | `degree` | `input` | 12 / 2 | 否 | 否 |
| `pitch_angle_2` | 第二叶片实际桨距 | `blade_2_pitch_angle` | `float32` | `degree` | `input` | 14 / 2 | 否 | 否 |
| `pitch_angle_3` | 第三叶片实际桨距 | `blade_3_pitch_angle` | `float32` | `degree` | `input` | 16 / 2 | 否 | 否 |
| `pitch_rate_1` | 第一叶片变桨速度 | `sim_pitch_rate_1` | `float32` | `degree_per_second` | `input` | 18 / 2 | 否 | 否 |
| `pitch_rate_2` | 第二叶片变桨速度 | `sim_pitch_rate_2` | `float32` | `degree_per_second` | `input` | 20 / 2 | 否 | 否 |
| `pitch_rate_3` | 第三叶片变桨速度 | `sim_pitch_rate_3` | `float32` | `degree_per_second` | `input` | 22 / 2 | 否 | 否 |
| `sim_rotor_speed` | 叶轮角速度 | `rotor_speed` | `float32` | `radian_per_second` | `input` | 24 / 2 | 否 | 否 |
| `sim_generator_speed` | 发电机轴角速度 | `generator_speed` | `float32` | `radian_per_second` | `input` | 26 / 2 | 否 | 否 |
| `shaft_torque` | 传动轴等效转矩 | `sim_shaft_torque` | `float32` | `newton_meter_torque` | `input` | 28 / 2 | 否 | 否 |
| `aerodynamic_power` | 气动机械功率 | `sim_aerodynamic_power` | `float32` | `watt` | `input` | 30 / 2 | 否 | 否 |
| `aerodynamic_torque` | 气动机械转矩 | `sim_aerodynamic_torque` | `float32` | `newton_meter_torque` | `input` | 32 / 2 | 否 | 否 |
| `available_power` | 工况允许的最大有功 | `sim_available_power` | `float32` | `watt` | `input` | 34 / 2 | 否 | 否 |
| `sim_generator_torque` | 实际电磁反转矩 | `generator_torque` | `float32` | `newton_meter_torque` | `input` | 36 / 2 | 否 | 否 |
| `active_power` | 实际交流有功 | `sim_active_power` | `float32` | `watt` | `input` | 38 / 2 | 否 | 否 |
| `reactive_power` | 实际交流无功 | `sim_reactive_power` | `float32` | `var` | `input` | 40 / 2 | 否 | 否 |
| `converter_current` | 变流器交流电流 | `sim_converter_current` | `float32` | `ampere` | `input` | 42 / 2 | 否 | 否 |
| `converter_losses` | 机电变换损耗 | `sim_converter_losses` | `float32` | `watt` | `input` | 44 / 2 | 否 | 否 |
| `sim_power_factor` | 交流功率因数 | `power_factor` | `float32` | `power_factor_one` | `input` | 46 / 2 | 否 | 否 |
| `generator_temperature` | 发电机等效温度 | `generator_temperature` | `float32` | `celsius` | `input` | 48 / 2 | 否 | 否 |
| `running_status` | 设备运行状态 | `sim_running_status` | `int32` | `none` | `input` | 50 / 2 | 否 | 否 |
| `fault_status` | 故障状态码 | `sim_fault_status` | `int32` | `none` | `input` | 52 / 2 | 否 | 否 |
| `control_result` | 上次控制执行结果 | `sim_control_result` | `int32` | `none` | `input` | 54 / 2 | 否 | 否 |
| `control_mode` | 风机功率控制模式 0最优转速 1恒功率 2限功率 | `sim_control_mode` | `int16` | `none` | `holding` | 0 / 1 | 是 | 否 |
| `active_power_setpoint` | 外部有功需求 | `sim_active_power_setpoint` | `float32` | `watt` | `holding` | 1 / 2 | 是 | 否 |
| `power_limit_setpoint` | 外部有功上限 | `sim_power_limit_setpoint` | `float32` | `watt` | `holding` | 3 / 2 | 是 | 否 |
| `reactive_power_setpoint` | 外部无功需求 | `sim_reactive_power_setpoint` | `float32` | `var` | `holding` | 5 / 2 | 是 | 否 |

### 8.6.4 光伏 Modbus 点表（16 项）

<p class="table-caption">表 8-16 气象、配置参数与 Modbus 点表的独立契约：光伏 Modbus 点表（16 项）</p>

| `point_id` | 变量简单说明 | `business_point_id` | `data_type` | unit | `register_type` | address / count | 外部控制 | 配置参数 |
|---|---|---|---|---|---|---|---|---|
| `cell_temperature` | 光伏电池片温度 | `pv_cell_temperature` | `float32` | `celsius` | `input` | 0 / 2 | 否 | 否 |
| `pv_available_power` | 光伏当前可用功率 | `sim_pv_available_power` | `float32` | `watt` | `input` | 2 / 2 | 否 | 否 |
| `mppt_state` | MPPT跟踪状态 | `sim_mppt_state` | `int32` | `none` | `input` | 4 / 2 | 否 | 否 |
| `dc_voltage` | 阵列实际直流电压 | `pv_dc_voltage` | `float32` | `volt` | `input` | 6 / 2 | 否 | 否 |
| `dc_current` | 阵列实际直流电流 | `pv_dc_current` | `float32` | `ampere` | `input` | 8 / 2 | 否 | 否 |
| `dc_power` | 阵列实际直流功率 | `sim_dc_power` | `float32` | `watt` | `input` | 10 / 2 | 否 | 否 |
| `active_power` | 实际交流有功 | `sim_active_power` | `float32` | `watt` | `input` | 12 / 2 | 否 | 否 |
| `reactive_power` | 实际交流无功 | `sim_reactive_power` | `float32` | `var` | `input` | 14 / 2 | 否 | 否 |
| `ac_current` | 逆变器交流电流 | `sim_ac_current` | `float32` | `ampere` | `input` | 16 / 2 | 否 | 否 |
| `sim_power_factor` | 交流功率因数 | `power_factor` | `float32` | `power_factor_one` | `input` | 18 / 2 | 否 | 否 |
| `inverter_temperature` | 逆变器等效温度 | `sim_inverter_temperature` | `float32` | `celsius` | `input` | 20 / 2 | 否 | 否 |
| `inverter_status` | 逆变器状态 | `sim_inverter_status` | `int32` | `none` | `input` | 22 / 2 | 否 | 否 |
| `fault_status` | 故障状态码 | `sim_fault_status` | `int32` | `none` | `input` | 24 / 2 | 否 | 否 |
| `control_result` | 上次控制执行结果 | `sim_control_result` | `int32` | `none` | `input` | 26 / 2 | 否 | 否 |
| `active_power_setpoint` | 外部有功需求 | `sim_active_power_setpoint` | `float32` | `watt` | `holding` | 0 / 2 | 是 | 否 |
| `reactive_power_setpoint` | 外部无功需求 | `sim_reactive_power_setpoint` | `float32` | `var` | `holding` | 2 / 2 | 是 | 否 |

### 8.6.5 储能 Modbus 点表（20 项）

<p class="table-caption">表 8-17 气象、配置参数与 Modbus 点表的独立契约：储能 Modbus 点表（20 项）</p>

| `point_id` | 变量简单说明 | `business_point_id` | `data_type` | unit | `register_type` | address / count | 外部控制 | 配置参数 |
|---|---|---|---|---|---|---|---|---|
| `soc` | 电池实际荷电状态 | `battery_soc` | `float32` | `percent` | `input` | 0 / 2 | 否 | 否 |
| `soh` | 电池健康状态 | `battery_soh` | `float32` | `percent` | `input` | 2 / 2 | 否 | 否 |
| `stored_energy` | 电池当前储能 | `sim_stored_energy` | `float32` | `watt_hour` | `input` | 4 / 2 | 否 | 否 |
| `available_charge_power` | 当前允许充电功率 | `sim_available_charge_power` | `float32` | `watt` | `input` | 6 / 2 | 否 | 否 |
| `available_discharge_power` | 当前允许放电功率 | `sim_available_discharge_power` | `float32` | `watt` | `input` | 8 / 2 | 否 | 否 |
| `battery_voltage` | 电池直流端电压 | `battery_voltage` | `float32` | `volt` | `input` | 10 / 2 | 否 | 否 |
| `battery_current` | 电池直流电流 | `battery_current` | `float32` | `ampere` | `input` | 12 / 2 | 否 | 否 |
| `battery_loss` | 电池内阻损耗 | `sim_battery_loss` | `float32` | `watt` | `input` | 14 / 2 | 否 | 否 |
| `battery_temperature` | 电池温度 | `battery_temperature` | `float32` | `celsius` | `input` | 16 / 2 | 否 | 否 |
| `active_power` | 实际交流有功 | `sim_active_power` | `float32` | `watt` | `input` | 18 / 2 | 否 | 否 |
| `reactive_power` | 实际交流无功 | `sim_reactive_power` | `float32` | `var` | `input` | 20 / 2 | 否 | 否 |
| `pcs_current` | PCS交流电流 | `sim_pcs_current` | `float32` | `ampere` | `input` | 22 / 2 | 否 | 否 |
| `sim_power_factor` | 交流功率因数 | `power_factor` | `float32` | `power_factor_one` | `input` | 24 / 2 | 否 | 否 |
| `pcs_status` | PCS运行状态 | `sim_pcs_status` | `int32` | `none` | `input` | 26 / 2 | 否 | 否 |
| `bms_status` | BMS运行状态 | `sim_bms_status` | `int32` | `none` | `input` | 28 / 2 | 否 | 否 |
| `fault_status` | 故障状态码 | `sim_fault_status` | `int32` | `none` | `input` | 30 / 2 | 否 | 否 |
| `control_result` | 上次控制执行结果 | `sim_control_result` | `int32` | `none` | `input` | 32 / 2 | 否 | 否 |
| `soc_target` | 目标SOC 非实际SOC | `sim_soc_target` | `float32` | `percent` | `holding` | 0 / 2 | 是 | 否 |
| `active_power_setpoint` | 外部有功需求 | `sim_active_power_setpoint` | `float32` | `watt` | `holding` | 2 / 2 | 是 | 否 |
| `reactive_power_setpoint` | 外部无功需求 | `sim_reactive_power_setpoint` | `float32` | `var` | `holding` | 4 / 2 | 是 | 否 |

### 8.6.6 电网 Modbus 点表（15 项）

<p class="table-caption">表 8-18 气象、配置参数与 Modbus 点表的独立契约：电网 Modbus 点表（15 项）</p>

| `point_id` | 变量简单说明 | `business_point_id` | `data_type` | unit | `register_type` | address / count | 外部控制 | 配置参数 |
|---|---|---|---|---|---|---|---|---|
| `grid_frequency` | 电网频率 | `grid_frequency` | `float32` | `hertz` | `input` | 0 / 2 | 否 | 否 |
| `frequency_deviation` | 频率偏差 | `frequency_deviation` | `float32` | `hertz` | `input` | 2 / 2 | 否 | 否 |
| `frequency_rocof` | 频率变化率 | `frequency_rocof` | `float32` | `hertz_per_second` | `input` | 4 / 2 | 否 | 否 |
| `grid_voltage` | PCC线电压 | `grid_voltage` | `float32` | `volt` | `input` | 6 / 2 | 否 | 否 |
| `voltage_deviation` | 母线电压偏差 | `sim_voltage_deviation` | `float32` | `volt` | `input` | 8 / 2 | 否 | 否 |
| `grid_current` | PCC交流电流 | `grid_current` | `float32` | `ampere` | `input` | 10 / 2 | 否 | 否 |
| `sim_apparent_power` | 三相视在功率 | `apparent_power` | `float32` | `volt_ampere` | `input` | 12 / 2 | 否 | 否 |
| `active_power` | 实际交流有功 | `sim_active_power` | `float32` | `watt` | `input` | 14 / 2 | 否 | 否 |
| `reactive_power` | 实际交流无功 | `sim_reactive_power` | `float32` | `var` | `input` | 16 / 2 | 否 | 否 |
| `sim_power_factor` | 交流功率因数 | `power_factor` | `float32` | `power_factor_one` | `input` | 18 / 2 | 否 | 否 |
| `grid_status` | 电网连接状态 | `sim_grid_status` | `int32` | `none` | `input` | 20 / 2 | 否 | 否 |
| `fault_status` | 故障状态码 | `sim_fault_status` | `int32` | `none` | `input` | 22 / 2 | 否 | 否 |
| `grid_frequency_input` | 外生频率扰动输入 | `sim_grid_frequency_input` | `float32` | `hertz` | `holding` | 0 / 2 | 是 | 否 |
| `grid_voltage_source` | 等值电源电压设定 | `sim_grid_voltage_source` | `float32` | `volt` | `holding` | 2 / 2 | 是 | 否 |
| `grid_connected` | 电网连接条件 | `sim_grid_connected` | `uint16` | `none` | `holding` | 4 / 1 | 是 | 否 |

### 8.6.7 PPC Modbus 点表（20 项）

<p class="table-caption">表 8-19 气象、配置参数与 Modbus 点表的独立契约：PPC Modbus 点表（20 项）</p>

| `point_id` | 变量简单说明 | `business_point_id` | `data_type` | unit | `register_type` | address / count | 外部控制 | 配置参数 |
|---|---|---|---|---|---|---|---|---|
| `active_power_feedback` | 电厂有功实际反馈 | `sim_active_power_feedback` | `float32` | `watt` | `input` | 0 / 2 | 否 | 否 |
| `agc_allocated_power` | AGC已分配有功 | `sim_agc_allocated_power` | `float32` | `watt` | `input` | 2 / 2 | 否 | 否 |
| `agc_tracking_error` | AGC跟踪误差 | `sim_agc_tracking_error` | `float32` | `watt` | `input` | 4 / 2 | 否 | 否 |
| `grid_voltage_feedback` | AVC电压反馈 | `sim_grid_voltage_feedback` | `float32` | `volt` | `input` | 6 / 2 | 否 | 否 |
| `avc_allocated_reactive_power` | AVC已分配无功 | `sim_avc_allocated_reactive_power` | `float32` | `var` | `input` | 8 / 2 | 否 | 否 |
| `avc_tracking_error` | AVC无功跟踪误差 | `sim_avc_tracking_error` | `float32` | `var` | `input` | 10 / 2 | 否 | 否 |
| `grid_frequency_feedback` | FFR频率反馈 | `sim_grid_frequency_feedback` | `float32` | `hertz` | `input` | 12 / 2 | 否 | 否 |
| `ffr_power_command` | FFR合成有功增量 | `sim_ffr_power_command` | `float32` | `watt` | `input` | 14 / 2 | 否 | 否 |
| `ffr_active` | FFR动作状态 | `sim_ffr_active` | `uint16` | `none` | `input` | 16 / 1 | 否 | 否 |
| `frequency_deviation` | 频率偏差 | `frequency_deviation` | `float32` | `hertz` | `input` | 17 / 2 | 否 | 否 |
| `plant_active_power` | 电厂实际有功 | `sim_plant_active_power` | `float32` | `watt` | `input` | 19 / 2 | 否 | 否 |
| `plant_reactive_power` | 电厂实际无功 | `sim_plant_reactive_power` | `float32` | `var` | `input` | 21 / 2 | 否 | 否 |
| `plant_available_power` | 电厂可用有功 | `sim_plant_available_power` | `float32` | `watt` | `input` | 23 / 2 | 否 | 否 |
| `unserved_power_command` | 不可满足有功需求 | `sim_unserved_power_command` | `float32` | `watt` | `input` | 25 / 2 | 否 | 否 |
| `agc_enable` | 启用AGC | `sim_agc_enable` | `uint16` | `none` | `holding` | 0 / 1 | 是 | 否 |
| `agc_power_setpoint` | 电厂有功目标 | `sim_agc_power_setpoint` | `float32` | `watt` | `holding` | 1 / 2 | 是 | 否 |
| `avc_enable` | 启用AVC | `sim_avc_enable` | `uint16` | `none` | `holding` | 3 / 1 | 是 | 否 |
| `avc_voltage_setpoint` | PCC目标电压 | `sim_avc_voltage_setpoint` | `float32` | `volt` | `holding` | 4 / 2 | 是 | 否 |
| `avc_reactive_setpoint` | 电厂无功目标 | `sim_avc_reactive_setpoint` | `float32` | `var` | `holding` | 6 / 2 | 是 | 否 |
| `ffr_enable` | 启用FFR | `sim_ffr_enable` | `uint16` | `none` | `holding` | 8 / 1 | 是 | 否 |

**业务点登记契约**：Configuration 当前 `pt_business_point` 中语义、数据类型和单位可证明一致的业务点允许复用；

对于未登记或数据类型/单位不一致的 `sim_<point_id>`，按本节表中的 `business_point_id`、`data_type`、`unit`、变量说明进行新增业务点登记，不修改已有 ID 的语义。

Configuration `meta_unit` 所需单位 ID 必须存在且量纲一致。同名的 `sim_` 业务点可被多个设备复用，但类型/单位必须完全一致。

若点表实际未落盘或业务点未登记，编码验收必须判为 **`NOT_IMPLEMENTED`**，不可把规划中的表格当作已生效配置。

### 8.6.8 点表落盘与输入边界验收

1. 为风机、光伏、储能、电网及 PPC 分别创建版本化 `modbus_*sim*` 点表文件；按上表逐行展开 `address.register_type`、`address.address`、`address.count`、`address.slave_id`、`business_point_id`、`point_groups`、`data_type`、`unit`、`scale`、`offset`、`description`。表里没有的模型配置参数、气象场景输入不得临时混入 PointTable。
2. 每个 `business_point_id` 必须在 `pt_business_point` 中存在，单位必须在 `meta_unit` 中存在，并校验与对应点位的 `data_type`、`unit` 及量纲兼容；新业务点先注册再引用。禁止复用类型不符的既有 business point。
3. 对同一 `slave_id` 和 `register_type` 校验所有 `[address,address+count)` 区间互不重叠，所有 32 位值必须指定唯一字节/字序。枚举映射必须有清晰状态码，不得靠布尔宽松转换。
4. `外部控制=是` 不等同于可任意强制写入：根据所选控制模式验证、饱和、执行，并以当步实际输出反馈；禁止外部直接修改 SOC、转速、转矩、桨距和保护状态。PPC/本地目标冲突必须有唯一来源决策。
5. 仿真点表和真实设备点表分别注册；编码阶段实现并执行单元、契约、真实 Gateway 映射以及三相/能量守恒测试。未经实际端到端测试不得称为完成实现。

## 8.7 任务数据及目标变量映射

### 8.7.1 场景身份与配置关联

`task_data_generator.id` 是任务配置身份；设备、型号、点表及模型参数关联由 Configuration RuntimeConfig 解析。任务 ID 不替代业务 `scenario_id` 或运行 `generation_id`。

### 8.7.2 Task 和数据/控制处理

每个 Task 继承 Data Generator Service 的 Farm；设备和模型实例必须同 Farm，enabled=false 不运行新的物理步进任务，但保留必要运行管理入口。

每个场景记录模型类型、参数、确定性随机种子、运行时步长、设备标识和时间；外部测试观察器可采集生成顺序、`produced_at`、`device_id`、`point_id`、`source_time`、value 等已定义字段，不凭空增加新字段。

控制 INPUT 只有在合法命令路由与模型边界允许时生效，accepted/effective_step 不是已执行证明，需按请求 ID 查询 PENDING/APPLIED/UNKNOWN 及实际物理输出。

风机有功/无功、光伏、SOC、网频等物理量使用清楚的单位/符号，模型级约束错误时整个输入事务拒绝，不使模型处于半更新状态。

物理模型测点的 PointTable 仍是唯一点定义。可在 `task_data_generator.model_parameters.point_models` 中按点名声明可选的 `variable_id` 和 `derived`（gain、offset、amplitude、`period_seconds`、phase）；

前者将现有协议点映射到真实模型变量，后者从每台独立模型的已计算输出导出确定性浮点传感通道。不允许用该投影伪造另一台独立风机，也不能绕过 PointTable、数据类型、模型绑定或实际 G2 协议链路。

G2 变量名默认按 `device_point` 路由；当各 Gateway Task 具备独立变量空间时，场景的 `variable_mapping_policy=point_name` 可按原点名映射，避免大规模实例重复维护冗长的逐点字典。此配置仅在隔离容量工况使用，正式配置不得被测试过程自动修改。

**可重复的调试与评价工况。** 仿真验收记录模型版本、初始状态、仿真步长、气象输入、扰动种子及模型步与实际时标的对应关系。

风速、初始桨距角和功率组合必须满足模型物理约束。不可直接设置的状态通过预运行进入目标区间，记录实测初始条件。阶跃由授权控制端经 Commander、G2 进入模型，保留实际生效步。DG 不生成伪造合格标签，不以强制覆盖输出替代控制响应。

## 8.8 安全、诊断、Metrics 与运行技术契约

### 8.8.1 诊断的层级与真实边界

外部调用 `CommonService.Diagnose(DiagnoseRequest)`；必须返回 `overall_status`、逐阶段 `DiagnosticStage`（含 `Evidence`）和 `limitations`。

冻结 Gateway Proto 定义 `ClaimTargets` 与携带租约的 `UpdateVariables`。所有诊断阶段只执行真实只读检查，不得触发 Gateway UpdateVariables、ClaimTargets、Generation 模型步或配置更改；缺失证据返回 UNKNOWN 或明确不支持。

<p class="table-caption">表 8-20 Diagnose 阶段与 PASS 口径</p>

| 阶段 | 检查方法 | 可证实结果 | 不得推断 |
|---|---|---|---|
| D1 来源有效性 | 模型校验、历史 Reader 只读样本 | 模型能产出或历史可读取 | 生产长时运行稳定 |
| D2 数据合法性 | 类型、数值、时间、映射与编码检查 | 样本可以被本地编码 | Gateway 已接收 |
| D3 网络可达 | DNS/TCP 等连接检查 | 网络/端口可建立 | gRPC 方法可用 |
| D4 gRPC 通信 | 真实 Gateway 方法/握手及状态检查（按 Proto） | 受支持接口可调用 | 业务写入已成功 |
| D5 依赖状态与变量可读性 | Gateway GetGateway、ListVariables 或 ReadVariables 的只读查询（有权限时） | 可观察已存在变量和依赖状态 | Gateway 写入成功或下游主站消费 |

无可执行目标：`UNKNOWN` / `NO_DIAGNOSTIC_TARGETS`、检查数 0，不伪造检查步骤。结果至少区分 PASS、FAIL、UNKNOWN、SKIPPED/NOT_RUN；

整体 PASS 仅代表已执行且范围明确的全部检查通过。业务写入需在独立 TC 中使用已授权的隔离测试目标，不得作为 Common.Diagnose 的调用路径。

诊断 Task 不能直接修改运行来源的模型随机状态，应使用独立模型实例或只读快照。

### 8.8.2 Metrics 数据定义

公共接口为 `CommonService.GetMetrics` 和 `CommonService.GetEvents`。前者严格映射为 `Metric(name,value,unit,window_ms,sampled_at)`，后者映射为 `Event(event_id,timestamp,severity,source,error_code,message)` 并支持分页及时间过滤。两者相互独立；无法以 Metrics 响应虚构状态字段。

<p class="table-caption">表 8-21 关键指标及统计口径</p>

| 分类 | 指标与单位 | 采集时机 | 统计形式 |
|---|---|---|---|
| 模拟 | 生成点数、失败周期数 | 周期完成/失败 | 累计计数 + 窗口速率 |
| 模拟 | 生成耗时、调度滞后（秒） | 每个生成周期 | 窗口分位数 P50/P95/P99 |
| 重放 | 已读取记录数、实际发出记录数 | Reader/Output 边界 | 累计与窗口速率 |
| 重放 | 当前历史位置、倍率、发送偏差 | 每个记录/批次 | 状态量 + 窗口分布 |
| 输出 | attempted/confirmed/failed/unknown 批/目标变量数；目标数、部分成功数 | 每 Gateway 每个 RPC 和逐项结果 | 按 Gateway 独立计数，汇总不把部分成功当全部成功 |
| 输出 | RPC 延迟（秒） | 每次 gRPC 完成/超时 | 窗口 P50/P95/P99 |
| 资源 | 缓冲深度、最大容量、内存、CPU | 周期采样 | Gauge |
| 诊断 | 诊断总数、失败数、无目标数 | Diagnose 终结 | 累计计数 |
| 模拟快照 | 覆盖数、关闭周期数与目标交付结果 | 推进和发送时 | 计数 |
| 时间一致性 | 仿真与真实时钟偏差及调度周期 | 每生成/重放周期 | Gauge 与窗口分布 |
| 运行 | 服务启动时间、配置版本、最后错误 | 生命周期/异常 | 状态/有限标签 |

指标只存储进程内有界窗口；服务重启后通过 `GetServiceInfo.started_at` 判定新运行纪元，禁止跨纪元拼接累计指标。

失败事件包含对象、业务阶段、请求/样本 ID、时间与原因，不得泄露令牌、密钥或配置数据库内部 SQL。P99 只在有可用样本时返回，窗口空不返回虚构的分位数样本。

任务、设备等高基数标签须限制并设置淘汰/拒绝策略。不可用指标不产生伪造数值；通过事件、诊断及缺席指标表达不可用或过期，不能以 0 代替。

#### 8.8.2.1 高负载指标及诊断边界

`data_generator.batches_total` 计数的是来源产生并尝试派发的批次，**不是**原生网络实际发送数；`gateway.<id>.rpc_native_started_total` 才表示真正启动的 Gateway UpdateVariables 调用数量。指标 `max_series` 达限时必须保留 `data_generator.metrics_truncated=1` 作为明确降级标记，不可静默截断；空窗口 P99 仍不返回。来源预检目标变量不匹配的拒绝码为 `TARGET_VALIDATION_FAILED`，断线/服务不可用为 `GATEWAY_UNAVAILABLE`。诊断并发许可与等待预算只能来自正式 RuntimeConfig 已定义字段，不得自造配置项。配置同步性通过 Configuration 当前全局 Hash 与本模块已生效 `config_hash` 比较，状态只使用 Common GetServiceStatus 正式字段，不增加私有修订号。

### 8.8.3 安全与故障隔离

只对明确配置的 Gateway 和历史来源访问，不直接连接真实 PLC；候选配置与运行信息不得回显密码。生产环境中的访问认证、内网访问授权、授权主体和角色须由部署安全策略及 `contracts` 统一确定，不能将 loopback-only 简单认为万能安全边界。

**Gateway 受控内网通信与诊断。** Data Generator 对 Gateway 的 ListVariables、ClaimTargets、UpdateVariables、RENEW、RELEASE 以及 Diagnose 统一使用无 TLS 的内部 gRPC Channel，连接按 Gateway Endpoint 复用，默认要求回环地址。

跨主机必须由隔离的专用网络与防火墙限制访问，不得自动连接未经批准的公网或不可信端点。业务写入必须携带服务端可验证的受限访问令牌及 Gateway 租约令牌，Diagnose 查询同样受访问控制，不允许用诊断路径绕过写入授权。

Data Generator 通过运行环境变量或受控密钥文件取得 Gateway 的授权令牌，配置只引用令牌来源，不出现 CA、客户端证书及私钥路径。

启动/重连、变量预检、写入、租约续期和释放都采用同一授权主体；失败不得以匿名请求重试。CLI 仅配置内网 Endpoint 和操作授权令牌，不创建第二套证书身份。

客户端仅使用冻结的内网 Bearer 令牌策略，不含客户端证书与 mTLS 运行路径。

输出重试不能掩盖未知投递；超时并不释放未结束底层 I/O 的所有权。日志带 `source_id`、`batch_sequence`、`device_id`、`trace_id`（有则记录）及错误阶段；大规模点值默认不写入日志。Metrics 与 Diagnose 仅用于观测与排障，不能充当可靠业务审计。

### 8.8.4 故障与运行状态约束

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。可靠交付、模型初始化和追溯时标分别遵循各自的重启边界。

**试验数据边界。** 生成场景与 EM 的主动试验独立编号。仅经模拟设备和正常采集路径形成反馈，生成器不得写入试验、评价或告警台账。验证停场景、重启及测点断流时，观测方记录真实缺口且不将模型时间当作现场发令时刻。

## 8.9 运行状态与故障恢复

<p class="table-caption">表 8-22 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 核对场景、设备实例、时间基准、G2 和工业装置点表。 |
| 正常运行 | 以真实执行步记录命令身份和方向，按 100 ms 半开窗口关联全部原始步。 |
| 依赖异常与恢复 | 连接失败时标记对应输入失效，恢复后从当前步发布。 |
| 过载与限流 | 限制待发遥测，设备待发槽仅保留最新完整快照，旧步不补发，执行证据缺失单列。 |
| 停止与中断 | 停止接纳写入，收束在途步骤，记录最后完整步和未完成请求。 |
| 重启与重放 | 重启标记新运行区间，不复用上次锁存指令或伪造连续步。 |
| 配置切换 | 场景切换分隔设备和时间线，禁止跨场景拼接命令。 |
| 观测与人工处置 | 列出原始步时标、命令、缺步和重复步，时钟跳变需分段核实。 |
| 故障验证 | 在窗口左右边界写入并重启，检查每步唯一归窗、执行方向与无重复。 |

**实现取舍。** 删除把每个底层步等同一个采样槽的断言、直接注入 EMS 的场景旁路，保留原始步与模型保护。

## 8.10 场站计划与外生输入

电网模型的计划频率、电压为初始来源。经授权、原子校验且在有效期内安装的同名外生量逐字段优先，保持到该字段再次安装或本代结束。未覆盖字段与上游调度装置继续按计划运行。每次扰动须有独立恢复输入，拒绝、过期或未安装不得改变来源。控制取证包含实际补算步，出口核对只计真实发布。

## 8.11 正常输出与模型证据

成功批次逐条更新累计指标、目标结果及运行记录。成功详情仅在调试级别输出，异常、未决和租约失效保持原有处置。通过阻塞日志管道验证默认成功路径不会拖住模型输入。按模型步、版本和输入身份区分预订、实际安装、覆盖及输出可见。不得用安装前已有同值证明新命令执行。

发送热路径仅为本步实际更新的设备建立单设备更新标识。未更新时共享不可变空集合。默认关闭的成功详情不创建日志参数字典。保留每设备过期检查和最新值覆盖，不用整组强发掩盖调度超期。独占测试和并发资源干扰分列。

# 9. 配置设计

以 Configuration Service 的同一 SQLite 只读事务快照、正式 `DataGeneratorRuntimeConfig` DTO 及全局 `config_hash` 为唯一配置来源。

Service 和业务参数按冻结配置结构逐字段映射；Runtime ModelState、Gateway 租约和历史 Reader 游标是运行时状态，不得写回 Configuration。

## 9.1 Service 配置

Data Generator 从 Configuration SQLite 获取 `serv_data_generator`、`task_data_generator`、`inst_device`、`dev_model` 和 PointTable 的类型化运行配置；

不把旧 YAML 目录、Deployment 候选或文件发布当作运行权威。模型参数、物理状态、采样周期、变量名与设备身份须保持一致，Scenario/Task 与 Farm 引用必须合法。

<p class="table-caption">表 9-1 Data Generator Service 引导与配置来源</p>

| 配置/运行对象 | 正式来源或约束 | 作用域与生效 |
|---|---|---|
| `SERVICE_ID` / `CONFIGURATION_ENDPOINT` | 容器入口的受控引导环境，不是业务 YAML | 进程启动 |
| `DataGeneratorRuntimeConfig.service` | `RuntimeServiceBase`，Service ID/Farm/绑定地址、端口和 enabled | 冷启动或可安全 Reload |
| `DataGeneratorRuntimeConfig.farm` | `RuntimeFarm`，与 Service 的 Farm 关联 | 禁用时不得运行 Generation |
| `service_parameters` | `ResourceRecord`，仅使用配置设计明确的受支持字段 | 同一 DTO 的全局 Hash |
| Bearer 令牌 | 受控部署 Secret，不存业务配置 DTO | 认证、授权、日志脱敏 |
| `config_hash` | Configuration 所有正式业务 View 确定性计算 | 成功生效后唯一活动 Hash |

## 9.2 业务配置

每台仿真风机拥有独立的物理模型状态、输出设备身份与 Gateway G2 工业协议会话。30/100/300 台容量测试采用每台 500 点、10 Hz 的独立供给，不允许一个模型复制为多个虚假实例。

十机控制测试的物理反馈必须由实际控制链改变模型状态后，通过 G2、Collector、Sink、G1 返回 DCEMS，不得用测试脚本直接写末端数据库代替反馈。

模型输出包含来源设备、测点、采样时间、质量和原生值。控制输入需经过 G2 与业务写指令处理，输入拒绝、实际未执行、成功执行以及物理反馈是不同事件。不能将控制 RPC 成功直接等同于物理功率达到目标。

<p class="table-caption">表 9-2 业务 DTO 与模型状态边界</p>

| DTO | 冻结字段/关联 | 权威及禁止行为 |
|---|---|---|
| `RuntimeGeneratorTask` | id、`generator_id`、`scenario_json`、`model_parameters_json`、enabled、`effective_enabled` | 对应 `task_data_generator`，模型参数/场景置于正式 JSON 字段，不能新建旁路持久表 |
| `RuntimeDevice` | `device_id`、`farm_id`、`model_id`、protocol、endpoint、`point_table_name`、enabled | 设备身份与 PointTable 来自 Configuration |
| `RuntimePointTable` | `table_name`、protocol、points | 配置输入定义测量/控制变量，不能从 Gateway 反写成为配置权威 |
| `RuntimeGatewayTask` | id、`gateway_id`、`device_id`、`listen_host`、`listen_port`、`effective_enabled` 等 | G2 映射只可由受控 Gateway Task 与设备引用推导 |
| 模型时步/积分状态、Generation ID | 当前运行内存 | 不属于 Configuration DTO，重启无检查点不得伪造恢复 |

## 9.3 配置模型与完整性

启动时通过 `GetServiceRuntimeConfig` 获取当前 Service/Task/设备及点表，验证唯一标识、协议地址、可调模型参数及 Gateway 连接目标。冷启动缺失有效配置不能 READY；已运行期间 Configuration 暂时断联，不得以默认值替换已激活物理模型状态。

配置数据库由 CLI 通过完整 SQLite 文件 `RestoreDatabase` 恢复，业务进程仅在显式目标 `Common.ReloadConfig` 后安全切换；

改变设备数、端点、采样计划与模型参数时，必须确认已有任务、物理状态和时间连续性；不可无损迁移返回 `RESTART_REQUIRED`。

重复 hash 返回 UNCHANGED，非法候选保留旧配置返回 FAILED。

验收覆盖独立设备隔离、配置变更的原子性、模型状态连续性、十机 AGC/AVC 真实执行证据和 30/100/300 台供给的实际吞吐、资源与故障恢复；三等级历史归档测试与单 PROTOCOL 容量工况分开执行。

<p class="table-caption">表 9-3 配置变更与生效结果</p>

| 情形 | 结果 | 保留与观察 |
|---|---|---|
| 当前全局 Hash 与活动 Hash 相同 | UNCHANGED | 不重建模型或 Gateway 连接 |
| 新 DTO 业务闭包有效、变更可安全切换 | APPLIED | 生效配置及全局 Hash 原子更新 |
| DTO/映射/类型非法、目标冲突 | FAILED | 原活动配置、模型状态和租约保持 |
| 静态参数或模型状态无法无损转移 | `RESTART_REQUIRED` | 旧活动 Hash 不变，明确需要外部重启 |
| Configuration 暂不可达 | 冷启动 `WAITING_CONFIG`；运行期不主动重新加载 | 不伪造新 Hash 或自动恢复旧 Generation |

# 10. 测试与验收

## 10.1 测试范围与环境

**模块独立验收（本章 TC 的默认且强制归属）**：真实 Data Generator 进程、模型/仿真调度和工业数据输出端口；

Configuration 和 G2 等外部业务服务使用符合正式配置、ClaimTargets/UpdateVariables 契约的替身；

独立协议对端可按测试目的提供实际 ADS/Modbus/IEC104 通信证据。所有数值、时间、质量、模型状态与命令接纳行为由真实 DG 核验。

**系统测试责任边界**：DG→G2→Collector→Sink→DCEMS/Storage→Commander→DG 的物理控制反馈闭环归系统级 E2E，绝不作为 DG 模块独立验收的前置条件。

**证据与门禁**：本模块 TC 覆盖第 1/2 章所列正常、边界、异常及恢复工况，按 `tests/data_generator/` 的 unit/module 范围执行；

形成 TC→pytest nodeid、Fixture/Mock 契约、真实依赖及观测证据映射。原 TC 中出现真实上下游**业务 Service** 联调步骤或端到端读回的，按本节责任划入 `tests/cross_module/` 或 `tests/e2e/`，不作为模块 PASS 的必要前置；

本模块生产逻辑、真实协议 Adapter 必测证据和资源安全判据不可裁剪。Module PASS 可进入下一模块开发，跨模块/E2E 按系统门禁单独裁决；NOT_RUN/SKIPPED/XFAIL 均不得冒充 PASS。

## 10.2 用例测试与验收

### 10.2.1 TC-01 持续生成并发布仿真设备数据

<p class="table-caption">表 10-1 TC-01 用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 测试用例及关联 | **TC-01；DG-UC-01：持续生成并发布仿真设备数据**；UR-01、UR-03、UR-04；对应业务场景：DG-SC-001、DG-SC-003、DG-SC-007 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 DG 进程、Configuration、Gateway G2、独立工业客户端/历史来源及模型数值真值 |
| 前置条件 | 合法的 Service/Task/Scenario/设备/点表引用、模型初始条件、真实权限、活动 `config_hash` |
| 工况与输入 | random/physical、风机三种功率区、光伏/储能 SOC 与四象限 PCS、独立气象、模型 NaN/Inf/越界、30/100/300 台负载、G2 租约及数据注入确认；第一章相关原始异常及第二章所属 UC/SC 的正常、边界、异常及恢复分支 |
| 执行与观测 | 独立 DG 进程运行合法种子和物理模型，用真实 Gateway G2 的正式 gRPC 注入并由独立工业客户端读取点表值；逐机对照模型真值/仿真时间/质量 |
| 验收判据 | 设备模型状态互相隔离，物理功率/动能/能量/SOC 满足边界，Lease 后才写入 Gateway；UNKNOWN 不盲重发，Gateway ACK 不代替下游真实消费；错误和 UNKNOWN 不被写入成功或物理达标掩盖 |
| 证据要求 | 独立模型真值、gRPC/工业协议实测、状态/能量曲线、全局 Hash、源码 SHA、故障及恢复时标；实际 PASS/FAIL/BLOCKED/NOT_RUN 另存独立验收报告 |

### 10.2.2 TC-02 根据历史数据回放并输出设备记录

<p class="table-caption">表 10-2 TC-02 用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 测试用例及关联 | **TC-02；DG-UC-02：根据历史数据回放并输出设备记录**；UR-02、UR-03；对应业务场景：DG-SC-002、DG-SC-003 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 DG 进程、Configuration、Gateway G2、独立工业客户端/历史来源及模型数值真值 |
| 前置条件 | 合法的 Service/Task/Scenario/设备/点表引用、模型初始条件、真实权限、活动 `config_hash` |
| 工况与输入 | 相同时间戳稳定顺序、不同回放倍率/空源/坏记录、CSV 的非单调时间、长重放停止与恢复、输入时间和模型时间严格区分；第一章相关原始异常及第二章所属 UC/SC 的正常、边界、异常及恢复分支 |
| 执行与观测 | 真实历史来源 Reader→DG 回放→Gateway G2→独立工业协议客户端，使用独立数据集、记录并复核每个采样事件的输入次序与设备身份 |
| 验收判据 | 不会因相同值合并不同事件，来源时标与回放时标不互相冒充；异常记录阻断/明确报告，重启不凭空重演已 UNKNOWN 的数据推送；错误和 UNKNOWN 不被写入成功或物理达标掩盖 |
| 证据要求 | 独立模型真值、gRPC/工业协议实测、状态/能量曲线、全局 Hash、源码 SHA、故障及恢复时标；实际 PASS/FAIL/BLOCKED/NOT_RUN 另存独立验收报告 |

### 10.2.3 TC-03 应用配置、维护生成任务及恢复生命周期

<p class="table-caption">表 10-3 TC-03 用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 测试用例及关联 | **TC-03；DG-UC-03：应用配置、维护生成任务及恢复生命周期**；UR-04、UR-05、UR-06；对应业务场景：DG-SC-004、DG-SC-007、DG-SC-008 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 DG 进程、Configuration、Gateway G2、独立工业客户端/历史来源及模型数值真值 |
| 前置条件 | 合法的 Service/Task/Scenario/设备/点表引用、模型初始条件、真实权限、活动 `config_hash` |
| 工况与输入 | 合法/非法 Service/Farm/Scenario/PointTable；同/异全局 Hash Reload，模型参数更新、设备/输出映射变化、正在运行的积分态、租约失效及未收敛 I/O；第一章相关原始异常及第二章所属 UC/SC 的正常、边界、异常及恢复分支 |
| 执行与观测 | Configuration.GetServiceRuntimeConfig 同事务 DTO/Hash→DG 正式启动、Start/StopGeneration 和显式 Common.ReloadConfig，真实 Gateway G2 验证旧/新租约与物理状态 |
| 验收判据 | 同 Hash 不重建；非法候选不修改模型和活动全局 Hash；不能无损迁移返回 `RESTART_REQUIRED`；旧输入执行身份和状态不伪造，已 STOP 的 Task 不复活；错误和 UNKNOWN 不被写入成功或物理达标掩盖 |
| 证据要求 | 独立模型真值、gRPC/工业协议实测、状态/能量曲线、全局 Hash、源码 SHA、故障及恢复时标；实际 PASS/FAIL/BLOCKED/NOT_RUN 另存独立验收报告 |

### 10.2.4 TC-04 诊断并监视仿真运行状态

<p class="table-caption">表 10-4 TC-04 用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 测试用例及关联 | **TC-04；DG-UC-04：诊断并监视仿真运行状态**；UR-04；对应业务场景：DG-SC-005、DG-SC-006、DG-SC-007 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 DG 进程、Configuration、Gateway G2、独立工业客户端/历史来源及模型数值真值 |
| 前置条件 | 合法的 Service/Task/Scenario/设备/点表引用、模型初始条件、真实权限、活动 `config_hash` |
| 工况与输入 | Common 九项与专用九项；Watch service.status、慢客户端 Gap、错误 Filter、权限撤销；无样本窗口、诊断失败和真实 Gateway 断连；第一章相关原始异常及第二章所属 UC/SC 的正常、边界、异常及恢复分支 |
| 执行与观测 | 独立 gRPC Client 与 Watch 订阅，注入配置服务/Gateway/来源故障，观测状态、Metrics 统计窗口、诊断阶段及事件无副作用 |
| 验收判据 | 指标口径可核验且无样本不填 0；Watch 强类型状态、首帧/变化、Gap/取消合规，不触发模型更新或 Gateway 写入；错误和 UNKNOWN 不被写入成功或物理达标掩盖 |
| 证据要求 | 独立模型真值、gRPC/工业协议实测、状态/能量曲线、全局 Hash、源码 SHA、故障及恢复时标；实际 PASS/FAIL/BLOCKED/NOT_RUN 另存独立验收报告 |

**可重复的调试与评价工况验收。** 复现单机升降、分组限幅、等待超时及风速扰动。比对相同种子、模型步下的状态轨迹和现场再采样时标。目标工况不可达时报告未进入，不补造样本或评价指标。

## 10.3 非功能验收与能力探索

无既定强制阈值时，最多两轮不同优化方案或累计两小时定向优化，以先达到者为限。记录真实负载、重复试验、稳态窗口、失效边界、最终可复现稳定能力与瓶颈。该预算不豁免控制安全、数据完整性、资源所有权或必测全链路验收。

在可复现固定种子和真实物理模型下按 30/100/300 台、500 点/台、10 Hz 梯度测步长误差、吞吐、注入成功率、丢弃与 UNKNOWN、P50/P95/P99、CPU/RSS、真实 Gateway 负载与资源回收；

场站全链路性能不以本模块直接输出统计代替。硬性物理边界和控制安全不可牺牲；无可信阈值时记录最终稳定容量、首个不合格边界及重复试验数据。

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-5 UR—UC—TC 双向追溯</p>

| UR | 正式 UC | 正式 TC | 关键异常/恢复与观察证据 |
|---|---|---|---|
| UR-01 | DG-UC-01 | TC-01 | DG-UR01-E01/E02；随机/物理状态、设备隔离与数值正确性 |
| UR-02 | DG-UC-02 | TC-02 | DG-UR02-E01/E02；来源时序、空/坏记录、倍率和 Reader 恢复 |
| UR-03 | DG-UC-01、DG-UC-02 | TC-01、TC-02 | DG-UR03-E01/E02；租约、部分成功、UNKNOWN 和真实 G2 读取 |
| UR-04 | DG-UC-01、DG-UC-03、DG-UC-04 | TC-01、TC-03、TC-04 | DG-UR04-E01/E02、DG-UR04-DIAG-E01/E02、DG-UR04-MET-E01/E02；Common 与专属 RPC |
| UR-05 | DG-UC-03 | TC-03 | DG-UR05-E01/E02；Hash、失败保持与静态重启 |
| UR-06 | DG-UC-03 | TC-03 | DG-UR06-E01/E02；`WAITING_CONFIG`、Stop、I/O 未收敛与安全恢复 |

TC-01～TC-04 与 UC-01～UC-04 不是按数量强制配对；四项 TC 按完整业务范围组织，其异常条件必须在各 TC 中参数化并逐工况观察。全部六项 UR 均有分类需求、UC 和 TC；全部四项 UC 有完整 TC；不得因为某一 RPC 的单独测试文件缺失而制造第二套正式 TC 编号。

DG-UR06-E02 由 DG-UC-03 的 TC-03 在生成任务执行中停止和重启，检查等待截止、未决记录与恢复后无重复写入。

## 10.5 验收结果与证据要求

<p class="table-caption">表 10-6 验收结果与证据要求</p>

| 证据对象 | 必须保留的原始材料 | 裁决要求 |
|---|---|---|
| 功能与真实协议 | 实际请求/响应、G2 租约、变量读回、模型状态及采样身份 | 按 TC 各工况分别判定，不以 Mock 代替工业协议 |
| 模型输出与边界 | 固定种子、P/Q、能量和 SOC 的单位、符号、范围与状态约束 | 验证输出契约；物理拟合误差与步长误差仅报告 |
| 配置与生命周期 | Configuration 同事务 DTO/Hash、Reload 结果、Generation 状态、异常恢复时间线 | 活动 Hash 和安全副作用必须对应 |
| 安全与错误 | Bearer 身份、非法/过期租约、UNKNOWN、超时与无授权副作用 | 错误和不确定状态不得冒充业务成功 |
| 性能与可靠性 | 真实供数能力、30/100/300 台梯度、稳态窗口、CPU/RSS/延迟及积压 | 记录可复现能力、故障边界和受限探索预算 |
| 全链路 | Data Generator→G2→Collector→Sink→G1→DCEMS→G1→Commander→G2→Data Generator 真实消息 | EnergyManager 参与时须按全链路冻结验收设计添加真实 P/Q 控制证据；不绕开 DCEMS |

本章只定义待执行测试及可核验判据。实际 PASS/FAIL/BLOCKED/NOT_RUN、测试环境、生产源码 SHA、测试 SHA 与复测记录全部写入独立验收报告；任何未执行实测不得声称测试通过。

独立裁决按[总体设计](wind-hub_总体逻辑架构设计.md)第 6 章和[系统验收设计](wind-hub_系统集成与生产验收测试设计.md)第 6、16 章执行。

## 10.6 多协议场站与功率验证

双场联验使用同一物理电厂拓扑。三台协议风机均参加 `GRID_SIM01` 汇集，接受外部设定的风机使用本地控制模式。两场独占不同上层控制源。按模型步、设备和代次核对并网点、风光储实际功率及保护状态。风况正常而持续零功率时保留故障、转速、转矩、桨距和并网证据，不清除锁存，不修改保护阈值。

恒功率和限功率模式下，目标反算桨距提供前馈，额定转速以上叠加既有转速反馈，受原有桨距、变桨速率及时间常数约束。超额转动能可经发电机转矩释放，但须同时满足原有电功率、转矩和转动能限制。不得通过截断转速曲线代替制动，不改变切出、超速锁存或额定参数。
