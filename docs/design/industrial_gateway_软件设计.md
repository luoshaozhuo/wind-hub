<h1 class="title">Industrial Gateway 软件设计</h1>

<p class="subtitle">20261227 · Industrial Gateway 软件设计</p>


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
    - 1.1.1 UR-01 网关数据更新
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 工业协议 Server 运行管理
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 指令写入监听与映射转发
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
    - 1.1.5 UR-05 网关配置获取与显式 Reload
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
    - 2.2.1 UC-01 协议服务和设备状态可见
    - 2.2.2 UC-02 工业客户端控制写事件安全转发
    - 2.2.3 UC-03 实例、生命周期和配置安全管理
    - 2.2.4 UC-04 诊断、监视与指标
  - 2.3 关键业务交互
    - 2.3.1 GW-SC-001 上游数据注入并对工业客户端可见
    - 2.3.2 GW-SC-002 启动并保持协议 Server 正常运行
    - 2.3.3 GW-SC-003 工业客户端指令写入并转发 Commander
    - 2.3.4 GW-SC-004 查询网关实例、变量与运行状态
    - 2.3.5 GW-SC-005 获取配置并安全 Reload 网关
    - 2.3.6 GW-SC-006 诊断 Gateway 数据、协议和控制链路
    - 2.3.7 GW-SC-007 查看网关运行指标
    - 2.3.8 GW-SC-008 管理网关实例生命周期及故障恢复
  - 2.4 用例覆盖检查
    - 2.4.1 细化场景测试条件与验收证据
      - 2.4.1.1 既有场景测试条目及验收契约
    - 2.4.2 需求、用例与异常双向覆盖核查
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
    - 3.1.1 Level 1 DFD 与组件责任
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
    - 7.2.1 Commander 出站控制与结果查询契约
    - 7.2.2 专用 RPC 消息字段与枚举完整基线
    - 7.2.3 专用 RPC 全字段约束与副作用
  - 7.3 公共接口实现和错误映射
    - 7.3.1 错误与身份
  - 7.4 关键接口时序
  - 7.5 RPC 生成对象的唯一持有边界（规范性）
  - 7.6 同目标捕获顺序与并行执行边界（规范性）
  - 7.7 冻结基础契约核对（规范性）
  - 7.8 正式接口契约与职责边界
  - 7.9 字段语义与控制执行边界
- 8. 专题技术设计
  - 8.1 单一字段权威
  - 8.2 写入事件及映射语义
  - 8.3 转发与失效边界
  - 8.4 数据模型与生效约束
  - 8.5 工业 Server 外部适配与集成契约
    - 8.5.1 工业协议 Server 适配能力
    - 8.5.2 数据和控制地址映射
    - 8.5.3 资源及安全边界
    - 8.5.4 故障和运行状态
    - 8.5.5 固定协议库的 API 与资源收敛
  - 8.6 安全、可观测性与运行指标
    - 8.6.1 认证和授权
    - 8.6.2 日志与事件
    - 8.6.3 指标口径
    - 8.6.4 诊断、健康与证据
    - 8.6.5 指标与诊断
  - 8.7 运行状态与故障恢复
- 9. 配置设计
  - 9.1 Service 配置
    - 9.1.1 配置权威及资源模型
  - 9.2 业务配置
    - 9.2.1 配置与工业控制独立边界
    - 9.2.2 输出、测点与身份映射
  - 9.3 配置模型与完整性
    - 9.3.1 冷启动及 RuntimeConfig
    - 9.3.2 显式 Reload 与 Lease 安全
    - 9.3.3 故障恢复与验收
    - 9.3.4 类型化 DTO 及安全应用契约
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01 协议服务与设备状态可见
    - 10.2.2 TC-02 现场工业指令安全转发
    - 10.2.3 TC-03 实例、生命周期与配置管理
    - 10.2.4 TC-04 诊断、监视与指标
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求
  - 10.6 测试工况及执行证据细化
    - 10.6.1 范围、目标及实际接口边界
    - 10.6.2 模块测试文件与二维 Marker
    - 10.6.3 System 场景追溯矩阵
      - 10.6.3.1 关键契约的 System 场景补充
    - 10.6.4 执行命令与质量门禁
      - 10.6.4.1 内部 gRPC 适配范围
    - 10.6.5 需求与接口验收补充矩阵



# 1. 软件需求

系统以唯一现行契约交付。文件、接口、服务、变量和自定义载荷使用业务名称。禁止按软件代次选择解码、迁移或启动路径。保留外部标准、依赖约束、配置发布身份、不可变任务历史及审计证据。空卷从原生种子原子初始化。非空库先验证结构、约束、完整性、外键和任务绑定，失败保持原件并拒绝启动。恢复使用同一契约下成组核验的副本。

DCEMS 的 emsGenRotateSpd 接收发电机转速，单位 rpm。映射在分发边界从 rad/s 换算一次。自动无功分配必须单独核对场站请求、各机指令及反馈，禁止用手动单机写入证明自动分配。

厂商自动分配须逐项核对远方、工作模式、可调、限值、设定反馈及真实单位。仅采用可证实映射，不猜测运行枚举，不伪造可调位。手动下发作为下游对照，独立保留自动有功、无功证据。

## 1.1 原始需求

<p class="table-caption">表 1-1 Industrial Gateway 业务需求总表</p>

| 编号 | 业务需求 | 业务目标 | 触发方式 |
|---|---|---|---|
| UR-01 | 网关数据更新 | 接收上游样本并更新真实协议 Server 的变量，供工业客户端访问且不触发现场控制 | API |
| UR-02 | 工业协议 Server 运行管理 | 按实际设备 1:1 管理协议 Server 创建、启动、监控、停止和故障恢复 | API、Lifecycle、State |
| UR-03 | 指令写入监听与映射转发 | 对请求级写入事件按映射尽力提交 Commander，正确处理 UNKNOWN 和过载 | Message |
| UR-04 | gRPC 接口实现 | 按正式 Proto 提供公共运维和网关管理接口、上游数据更新入口及 Commander Client | API、Lifecycle |
| UR-05 | 网关配置获取与显式 Reload | 从 Configuration 获取完整运行配置并安全切换活动 DTO/全局 Hash | API、Lifecycle、State |
| UR-06 | 模块生命周期与故障恢复 | 启动、停止、依赖失联与异常恢复时保证资源、命令和旧租约安全收敛 | Lifecycle、State |

Gateway 管理实际工业协议 Server；上游变量更新与工业客户端控制写事件相互隔离，控制请求经 Commander 执行。

### 1.1.1 UR-01 网关数据更新

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-2 UR-01 网关数据更新：基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | Data Generator、Collector 或获授权的上游服务 |
| 触发方式（Trigger） | API：正式 `IndustrialGatewayService.UpdateVariables` |
| 输入（Input） | `gateway_id`、`values[]`、`lease_token`；每项包含 `variable_id` 和 `ScalarValue value`。Proto 不含质量、采样时间或期望版本 |
| 反馈（Response） | `results[]`：按请求项顺序返回 `variable_id`、`success`、`error_code`、`message`；允许部分成功 |
| 目标方（Destination） | Gateway 当前字段存储及协议 Server 的字段访问接口 |
| 业务输出（Output） | 已成功项更新为新当前值；工业客户端在协议侧读取新值；不触发 Commander |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A[/"上游 UpdateVariables 请求"/] --> B{"Gateway 存在且调用方获授权?"}
 B -->|否| X["返回 RPC 错误；不更新"]
 B -->|是| L{"变量集合与租约有效?"}
 L -->|否| X
 L -->|是| C["逐项校验字段、值类型和编码范围"]
 C --> D{"该项合法?"}
 D -->|否| E["该项 success=false；继续下一项"]
 D -->|是| F["以完整变量为粒度更新当前值"]
 F --> G["该项 success=true；不触发控制"]
 E --> H{"还有待处理项?"}
 G --> H
 H -->|是| C
 H -->|否| I[/"返回与请求项对应的 results[]"/]
```

<p class="figure-caption">图 1-1 UR-01 网关数据更新业务活动图</p>

#### 1.1.1.3 业务规则

**模块业务边界：** 作为工业协议边界，通过 task_gateway 分别提供源侧设备协议读取、DCEMS 目标工业协议服务和受控写命令接入，隔离测量与控制。


**业务功能：** ADS、IEC104、Modbus TCP 协议 Server Task 的监听、点值映射、工业变量空间、质量及时序、连接健康、受控命令进入 Commander、执行回复和模拟变量注入。


**R01-01 正式契约优先。** 依据本设计第 7.2 节的专用 Proto，一次请求允许多个 `VariableUpdate`；租约授权预检通过后每项独立成功/失败，某项业务失败**不回滚其他有效项**。不定义整批原子性、`expected_revision`、`quality` 或 `sample_timestamp` 字段。空 `values` 属于已鉴权的无写入请求，返回空 `results`；不得因此要求目标租约或创建写入事件。字段值缺失、类型或范围非法只将对应项标记失败；身份、Gateway 或令牌授权失败以及重复目标必须先按整批拒绝规则处理。

**R01-02 更新可见性。** 每个变量内部更新不得产生撕裂读；同一请求的不同变量允许在不同时间被工业客户端看到，不保证批次快照一致。Server 停止期间仍可更新当前值，启动后使用最新值。协议端只读字段与 command 字段均允许获授权 gRPC 更新；由内部调用来源标识阻止 Commander 转发。

**R01-03 返回与重试。** 每个请求项按顺序给出一条结果；同批请求出现重复 `variable_id` 时以 `INVALID_ARGUMENT` 整批拒绝，**不允许产生部分写入**。RPC 连接中断时调用方不能依赖响应确定处理结果，读取当前值只能核对最终状态，不能证明历史处理次数。单次调用只能说明 Gateway 当前值更新，不证明工业协议客户端已消费。

**租约主体绑定：**RPC 的可信调用主体从服务端验证的受控访问令牌获取，跨主机采用专用隔离网络；不得直接使用未经验证的请求方自报身份。服务端除校验 `inject` 权限外，在租约中保存该主体身份；ACQUIRE/RENEW/RELEASE 使用相同可信主体，UpdateVariables 仅允许持有同一主体租约令牌的调用方更新。`owner_id` 仍为 Generation/管理操作的业务标识，不能代替认证身份，不能通过自报相同 `owner_id` 接管其他主体的租约。各状态变更和写入均需验证相同主体；授权不成立时失败且不得修改变量。该约束属于 Gateway 内部授权逻辑，不增改任何 Proto 字段。

**R01-04 目标租约保护。** `ClaimTargets` 以单 Gateway 为作用域申请变量集合租约。`ACQUIRE` 原子占用全部目标；`RENEW`、`RELEASE` 要求原 `owner_id`、完全一致的目标集合和 `lease_token`。租约持续时间 `lease_ms` 为 1000～60000 ms，按单调时间计时；同一目标同一时刻只允许一个有效租约。一个租约覆盖多个变量，令牌只能写入其占用的集合。任何 `UpdateVariables` 写入均须携带本调用方通过 `ClaimTargets(ACQUIRE)` 获得、当前有效且覆盖完整目标集合的 `lease_token`；目标尚未被租约占用不构成无令牌写入许可。空令牌、失效令牌、目标集合不匹配或他人令牌均拒绝整份更新请求。令牌过期、释放、Server 重新配置/删除或进程重启后不可恢复。租约仅约束数据注入，不改变工业协议写入及 Commander 控制的权限边界。无权访问、非法目标、重复目标、租约失效均不得造成字段修改。

**R01-05 请求级隔离。** `UpdateVariables` 在开始逐项更新之前，须完整校验重复目标及租约权限；有任一租约授权错误，则整个请求失败且全部字段不变。租约预检通过后，值类型、范围及字段不存在等业务错误仍逐项返回，且合法项不回滚。对每个 Gateway 的申请、续期、释放与更新实行串行化，以防在途批次被到期接管者穿插写入。无效或无值变量不产生成功更新记录。

**算例 R01-A。** 初始字段 A=1、B=2；依次提交 A=3、未知字段 X=9、B=4。结果依次为成功、失败、成功，最终 A=3、B=4；成功变量更新项数为 2，失败项数为 1；Commander 调用数为 0。

#### 1.1.1.4 关键约束

<p class="table-caption">表 1-3 UR-01 网关数据更新：关键约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 容量与性能 | 设计负载 10 Hz、每批 500 项；完整变量读不得撕裂；**不承诺跨变量原子性**。租约申请变量数最多 5000 项；租约 TTL 为 1000～60000 ms。单批最大可接受项数由 RPC 请求大小及实际服务限制共同约束，不能把 500 项性能负载误写为已验证的强制拒绝阈值。 |
| 错误及部分成功 | 合法项与非法项共存时合法项成功且非法项失败；`results[]` 与请求项一一对应，不默默丢项。 |
| 安全 | 数据更新不得产生 Commander 提交；被授权 gRPC 更新不受工业客户端读写权限限制，但必须通过租约防护；有租约冲突时不得写入。 |
| 契约 | 不使用 Proto 不存在的质量、时间、版本和批次整体结果字段；必须使用已定义的 `lease_token` 和 `ClaimTargets`。 |

**R01-06 性能实测边界。** 已验收环境记录 10 Hz × 500 点 × 5 个 Server，吞吐量 25213 点/s，延迟 P50 7.4 ms、P95 9.9 ms、P99 23.5 ms。该数据只证明指定隔离测试环境下的表现；真机硬件、netem 故障注入、长稳 soak 及三分支整栈不在此次通过范围内。

#### 1.1.1.5 可配置参数

变量映射、目标 Gateway 实例、源消息质量、时间戳及租约均以 Configuration 和调用方有效输入为准。

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-4 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 场景归属 |
|---|---|---|---|---|---|
| GW-UR01-E01 | 输入及权限 | 更新变量的实例或点表版本不匹配 | 拒绝不一致映射，不污染运行缓存 | 修复映射并重新校验 | `GW-SC-001-E01` |
| GW-UR01-E02 | 故障及并发 | 同目标并发写入或租约过期 | 按已定义目标所有权与顺序裁决，不把旧更新覆盖新值 | 重新取得合法租约 | `GW-SC-001-E02` |

### 1.1.2 UR-02 工业协议 Server 运行管理

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-5 UR-02 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 进程管理系统、授权 Gateway 运维客户端；自动故障恢复无外部请求方 |
| 触发方式（Trigger） | Lifecycle：启动、停止、重启及配置 Apply；API：`StartGateway`／`StopGateway`；State：协议 Server 异常退出且期望运行状态为 START |
| 输入（Input） | 唯一 Server 实例、公共 `device_id` 引用、独立监听 Endpoint、desired_state、已生效全局 `config_hash` 与独立业务对象修订（如适用） |
| 反馈（Response） | Server 实际运行状态、失败原因、重启次数、版本及时间；通过正式 Gateway RPC 查询 |
| 目标方（Destination） | 所选真实工业协议 Server 库对象 |
| 业务输出（Output） | 创建、启动、正常停止或故障恢复一个与实际设备 1:1 绑定的协议 Server |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A(["实例启动 / 配置生效 / 故障触发"]) --> B{"期望状态为 START 且配置合法?"}
 B -->|否| S(["保持 STOP 或报告配置错误"])
 B -->|是| C["创建并启动协议库 Server"]
 C --> D{"启动成功?"}
 D -->|否| E["记录故障并有界退避"]
 E --> B
 D -->|是| F["监控协议库报告的运行状态"]
 F --> G{"异常退出或失去运行能力?"}
 G -->|否| F
 G -->|是| E
 F --> H{"收到 Stop 或新配置需停止?"}
 H -->|是| I["安全停止并释放该 Server 资源"]
 I --> J(["报告 STOPPED 或未收敛状态"])
 H -->|否| F
```

<p class="figure-caption">图 1-2 UR-02 工业协议 Server 生命周期活动图</p>

#### 1.1.2.3 业务规则

**R02-01 一对一绑定。** 一个 Gateway Server 实例必须且仅能绑定一个真实设备 `device_id`；同一配置域一个 `device_id` 不得绑定多个活动 Server。每个 Server 的所有字段与 Commander 映射均归属于该实际设备。协议库内部即使支持多 Unit ID／多站号，本服务也只允许为当前设备暴露一个有效站号空间，不允许将多设备封装成一个 Server。

**R02-02 职责边界。** 连接、协议解码、标准读写、应答、会话、协议支持的上送由协议 Server 库自行处理；Gateway **仅**创建、配置、运行监控、停止和异常恢复 Server。UR-01 负责字段值更新，UR-03 负责协议库暴露的写入事件，均不属于本 UR 的协议处理实现。Server 停止不影响 UR-01 对字段权威存储的修改。

**R02-03 恢复边界。** `desired_state=START` 才允许自动重建；手动 STOP 禁止恢复。监控优先使用库的运行状态和异常证据，单纯端口可连接不证明协议业务健康。重新创建旧实例前必须确保旧监听和未结束 I/O 安全终结或隔离，防止地址冲突。

#### 1.1.2.4 关键约束

<p class="table-caption">表 1-6 UR-02 非功能约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 绑定与隔离 | 每 Server 设备数严格为 1；同一设备重复活动 Server 数为 0；端口和协议站号冲突在配置校验阶段拒绝。 |
| 生命周期 | 手动 STOP 后自动重启次数为 0；异常重启次数和最近失败时间可查询。 |
| 资源安全 | 不因 Task 取消或超时误认底层 I/O 结束；旧监听未安全释放时不能构造冲突新实例。 |
| 协议实现 | 不在 Gateway 实现协议请求解析及标准响应；首版 Modbus TCP Server 能力需经真实库验证。 |

#### 1.1.2.5 可配置参数

协议类型、监听地址、端口、协议点表、连接及超时按本实例已生效配置；不得虚构其他协议原生能力。

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-7 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 场景归属 |
|---|---|---|---|---|---|
| GW-UR02-E01 | 输入及权限 | 协议 Server 启动失败或端口占用 | 实例不标记 READY，报告具体失败 | 恢复网络及合法配置 | `GW-SC-002-E01` |
| GW-UR02-E02 | 故障及并发 | 客户端异常退出或并发上限耗尽 | 释放连接，返回真实降级或拒绝 | 容量恢复并重建合法会话 | `GW-SC-002-E02` |

### 1.1.3 UR-03 指令写入监听与映射转发

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-8 UR-03 指令写入监听与映射转发：基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 工业协议客户端 |
| 触发方式（Trigger） | Message：协议 Server 收到并验证合法写入请求 |
| 输入（Input） | 当前 Server/设备、变量、解码值、写入事件顺序、已生效控制映射 |
| 反馈（Response） | 协议库的标准读写应答；**不代表** Commander 执行结果 |
| 目标方（Destination） | Commander；仿真控制亦先由 Commander 裁决，不允许 Gateway 直接提交 Data Generator |
| 业务输出（Output） | 对 Commander 发起 `SubmitCommand` 并记录 ACCEPTED/REJECTED/UNKNOWN；不得直达 Data Generator |

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A[/"工业客户端合法写入请求"/] --> B["由协议库完成标准写入处理"]
 B --> C{"具备真实请求级写入回调?"}
 C -->|否| X["该协议实例不得启用控制映射"]
 C -->|是| D{"当前字段存在同设备控制映射?"}
 D -->|否| E["仅保持协议库正常写入"]
 D -->|是| F["捕获独立写入事件、值和映射快照"]
 F --> G{"转发队列有容量?"}
 G -->|否| H["记录过载及可能丢失；不虚报转发成功"]
 G -->|是| I["仅向 Commander.SubmitCommand 提交"]
 I --> J{"获取明确受理结果?"}
 J -->|是| K["记录返回命令 ID 或拒绝"]
 J -->|否| L["记录 UNKNOWN，禁止自动重发"]
```

<p class="figure-caption">图 1-3 UR-03 写入监听与控制转发业务活动图</p>

#### 1.1.3.3 业务规则

**R03-01 请求级事件。** 同一数值连续写入两次代表两个不同的工业协议请求，不按变化去重。只有工业协议客户端的合法写入事件可能触发转发；`UpdateVariables` 绝不触发。IEC 104 Select 阶段不提交控制，Execute 阶段根据协议完成有效写入后触发；其他协议由实际库回调能力确认。

**Modbus TCP 控制监听停顿保护。** 启用控制转发的监听器以单调时钟观测事件循环，两次心跳间隔达到该 Server 的 `control.target.request_timeout_ms` 时，立即判定本代监听失效。建立连接、接收报文、请求出队及取得写锁后均检查本代有效性，不能依赖定时回调先于网络回调运行。正常空闲不触发保护。关闭旧监听及其会话，拒绝旧连接、待接入连接及尚未捕获的积压写入。仅在期望状态为 START 且旧资源已释放时，由既有生命周期管理重新监听原端口。客户端须重新连接。已捕获的转发沿用原截止时间和 UNKNOWN 规则，不主动重发。保护不推断远端签发时间，无法识别客户端在新连接上重新发出的旧意图。

**R03-02 控制映射。** 仅显式启用且目标 `device_id` 与 Server 所绑定真实设备相同的字段可转发。事件在接收时固定映射目标和修订版本；热更不会把已捕获事件指向新目标。协议库负责标准 ACK，Gateway 不把 ACK 表述为控制成功。

**R03-03 尽力交付。** 本版本不实现本地持久化控制事件日志、跨重启重放和恰好一次投递。Gateway 将捕获事件送入有界内存转发通道；超限或进程崩溃可能造成控制转发丢失，必须记录可观测失败（进程崩溃前尚未记录的事件无法审计）。Commander 接收后负责命令执行、持久化及审计；仿真模型输入须经 Commander 权威裁决及 Gateway 专用仿真执行 RPC，不拥有 Commander 审计语义。提交超时且无 `command_id` 视为 UNKNOWN，**不自动重试**。若要求 ACK 前可靠接收与崩溃不丢失，必须另立需求，不能声称本版本支持。

**R03-04 协议库准入。** 不能在协议处理路径区分 gRPC 注入与真实客户端写入，或仅能观察值变化而非每次写请求的库，不允许启用 Commander 控制映射。支持写事件但不支持写前拒绝的库可按尽力交付运行，必须对使用方说明可能 ACK 成功而控制未转发。

**算例 R03-A。** 两次向同一字段写入 50.0，回调均成功到达且转发容量充足时产生两个事件并各提交一次；第二次提交超时无命令 ID，则第二次记录 UNKNOWN、不自动重发。若队列已满，协议库仍可能已 ACK，本次事件记过载且不承诺到达 Commander。

#### 1.1.3.4 关键约束

<p class="table-caption">表 1-9 UR-03 指令写入监听与映射转发：关键约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 事件真实性 | 请求级回调可用时同值写入两次产生两个事件；gRPC 更新引发 Commander 提交次数为 0。 |
| 转发边界 | 同一捕获事件最多发起一次 `SubmitCommand`；UNKNOWN 自动重发次数为 0；不保证崩溃期间已 ACK 控制不丢失。 |
| 容量 | 转发通道默认最大 1024 个事件；在途提交默认上限 16；满载记过载并明确丢失风险。 |
| 协议可用性 | 首版 Modbus TCP 的写请求钩子必须由真实协议库与协议客户端集成测试验证；IEC 104、ADS 仅在各自能力验证后启用控制映射。 |

#### 1.1.3.5 可配置参数

可写点映射、设备权限、目标 Commander、控制租约和期限由已生效配置约束。

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-10 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 场景归属 |
|---|---|---|---|---|---|
| GW-UR03-E01 | 输入及权限 | 指令写入无权或点不可写 | 拒绝转发，绝不绕过 Commander 写设备 | 合法控制权与映射恢复 | `GW-SC-003-E01` |
| GW-UR03-E02 | 故障及并发 | Commander 执行状态 UNKNOWN | 保留未知结果，不将受理认作现场成功 | 查询可信执行状态 | `GW-SC-003-E02` |

### 1.1.4 UR-04 gRPC 接口实现

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-11 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 获认证的上游、CLI 和运维平台；进程管理器 |
| 触发方式（Trigger） | API：正式 Common 6 个、Gateway 10 个及 ReloadConfig 1 个 Unary；生命周期：Server 启停 |
| 输入（Input） | 正式 Common 及第 7.2 节 IndustrialGatewayService 请求消息，和服务端验证的受控调用身份 |
| 反馈（Response） | 对应响应或 gRPC Status；不自行创造未定义 wire 字段 |
| 目标方（Destination） | 内部业务组件、Commander gRPC Server |
| 业务输出（Output） | 19 个正式入站 RPC 的处理结果（公共 9 项 + Gateway 10 项） |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A[/"启动注册 CommonService / IndustrialGatewayService"/] --> B["收到 API 请求"]
B --> C{"身份、权限、输入与版本合法?"}
C -->|否| X["返回规范 gRPC 错误，无业务副作用"]
C -->|是| D{"接口属于何种能力?"}
D -->|状态、变量、生命周期| E["委托 UR-02 / 字段数据组件"]
D -->|配置| F["委托 UR-05"]
D -->|诊断| G["委托 UR-04"]
D -->|指标、事件| H["委托 UR-04"]
D -->|上游 UpdateVariables| I["委托 UR-01：按正式专用 Proto 字段逐项返回结果"]
E --> J["严格按 Proto 编码结果"]
F --> J
G --> J
H --> J
I --> J
```

<p class="figure-caption">图 1-4 UR-04 gRPC 接口实现业务活动图</p>

#### 1.1.4.3 业务规则

**公共接口：** Common.GetServiceInfo 只返回 service_id、process_role、software_version、contract_version、started_at、runtime_instance_id。Common.GetServiceStatus 返回实际 runtime_state、health、已启用 Task 的 dependencies、observed_at、**当前已生效**的 config_hash/config_loaded_at 和最近 Reload 结果。Docker Running、配置 enabled、业务 READY 和实际控制/投递成功是不同状态。


**R04-01 目标接口全集。** CommonService 九项：GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose、GetConfig、ReloadConfig，以及 Server Streaming `Watch`；IndustrialGatewayService 十项。目标合计十九项 RPC，其中十八项 Unary、一项 Server Streaming。实现与生成 Stub 必须通过正式 Descriptor、服务注册和真实调用验收，不得仅凭设计文本宣称运行通过。

**R04-02 出站契约。** Commander 控制提交/查询使用 `SubmitCommand`、`GetCommandResult`、`GetRequestResult`；辅助映射校验可使用 `ListDevices`、`GetDevice`、`ListPoints`。这些方法属于出站客户端，不属于 Gateway Server。

**R04-03 契约前置。** `UpdateVariablesRequest` 的字段为 `gateway_id`、`values[]`、`lease_token`，逐项结果包含 `success`、`error_code`、`message`；`ClaimTargetsRequest` 包含 `gateway_id`、`owner_id`、`variable_ids[]`、`action`、`lease_token`、`lease_ms`。不得添加未定义的 `expected_revision`、质量和采样时间字段。`ClaimTargetsResponse.accepted` 只表示租约操作结果，不表示变量已写入或现场指令已执行。

**统一 gRPC 接口需求（UR-04）：** 本需求同时覆盖 `CommonService` 九项公共 RPC（`GetServiceInfo`、`GetServiceStatus`、`GetCapabilities`、`GetMetrics`、`GetEvents`、`Diagnose`、`GetConfig`、`ReloadConfig`、`Watch`）和 `IndustrialGatewayService` 的模块专属 RPC。公共请求/响应字段仅引用冻结 Common 接口设计第 5 章；专属接口按本设计第 7 章约束，不另立零散的接口需求。`GetConfig` 必须提供最后成功生效的类型化配置、全局 Hash、加载时间；`ReloadConfig` 必须区分应用、无变化、失败及需要重启，失败不得污染已生效配置。接口异常、权限、空结果、超时及诊断副作用按 Common 错误语义执行，并在本需求关联用例中覆盖。

#### 1.1.4.4 关键约束

<p class="table-caption">表 1-12 UR-04 非功能约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 接口 | 冻结目标为 CommonService 九项和 IndustrialGatewayService 十项；十八项 Unary、一项 Watch Server Streaming。当前 6+10+1 是代码迁移前现状，不是目标数量；所有实际启用的副作用接口必须实施身份认证、授权、点表身份及租约校验。 |
| 容量与错误 | 请求体最大值建议 2 MiB，单服务活跃 RPC 建议默认 64，默认期限 5000 ms；超限明确拒绝，不以截断数据伪报成功。 |
| 资源安全 | 客户端断连不能回滚已持久化事实；停止 RPC 不等于未完成 I/O 安全结束。 |

#### 1.1.4.5 可配置参数

Gateway 专用 RPC 使用本模块第 7 章的完整请求/响应；公共九项 RPC 遵循 Common v1_9，订阅流不属于 Unary 请求。

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-13 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 场景归属 |
|---|---|---|---|---|---|
| GW-UR04-E01 | 输入及权限 | 输入变量身份、类型或版本非法 | 明确拒绝，无隐式写入 | 修复请求 | `GW-SC-004-E01` |
| GW-UR04-E02 | 故障及并发 | 远端调用超时且结果未知 | 保持 UNKNOWN，查询结果，不盲目重放 | 可信结果返回 | `GW-SC-004-E02` |



**关联专题：**Diagnose 与运行指标的详细输入、流程、计算和约束统一在第 8.6.3～8.6.4 节给出，原始异常和恢复全部归入本小节。

<p class="table-caption">表 1-14 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 场景归属 |
|---|---|---|---|---|---|
| GW-UR04-DIAG-E01 | 输入及权限 | 协议链路不通 | 按阶段报告，不能将缓存可读当作对端可达 | 真实链路恢复 | `GW-SC-006-E01` |
| GW-UR04-DIAG-E02 | 故障及并发 | 无法独立观察设备现场状态 | 返回 UNKNOWN/SKIPPED，不伪造读回 | 取得独立现场证据 | `GW-SC-006-E02` |



<p class="table-caption">表 1-15 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 场景归属 |
|---|---|---|---|---|---|
| GW-UR04-MET-E01 | 输入及权限 | 指标窗口或来源无效 | 明确无可用样本，不使用伪造零值 | 观测恢复 | `GW-SC-007-E01` |
| GW-UR04-MET-E02 | 故障及并发 | 指标推送落后或负载过高 | 有界隔离并计数丢失，不能阻塞协议写入 | 积压清理后重新统计 | `GW-SC-007-E02` |

### 1.1.5 UR-05 网关配置获取与显式 Reload

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-16 UR-05 网关配置获取与显式 Reload：基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| 请求方 | CLI、Gateway 进程启动 |
| 触发 | 冷启动、CLI 显式 Reload |
| 输入 | Configuration 当前 Service、Task、设备/协议点表及变量映射 |
| 反馈 | Common `ReloadConfigResponse.result/config_hash/message`；设备资源切换细节通过既有状态、事件及实例查询观察，不扩展公共 Wire 字段 |
| 输出 | G1/G2 对应工业协议任务与受控映射 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["启动或 CLI Reload"] --> B["获取 Configuration 当前运行配置"]
 B --> C{"身份、Farm、点表、网络、Task 校验通过?"}
 C -->|否| X["拒绝并保持旧运行配置"]
 C -->|是| D["检查监听器、控制映射与未收敛 I/O"]
 D --> E{"可安全切换?"}
 E -->|否| R["拒绝或 RESTART_REQUIRED"]
 E -->|是| F["按设备串行释放与重建受影响资源"]
 F --> G["全量安全切换活动 DTO 与 Hash；返回 Common 结果"]
```

<p class="figure-caption">图 1-5 业务流程流程与关系</p>


#### 1.1.5.3 业务规则

<p class="table-caption">表 1-17 UR-05 网关配置获取与显式 Reload：业务规则</p>

| 编号 | 要求 |
|---|---|
| R-01 | Configuration SQLite 为持久配置唯一权威；Gateway 只在启动或显式 Reload 读取 |
| R-02 | G1 负责 DCEMS 工业测量输出和控制入口，G2 负责现场/仿真设备协议空间；Task、网络及变量身份隔离 |
| R-03 | Gateway 不读取本地正式配置快照、不维护 Candidate/Deployment 发布、不接收 NATS 配置广播 |
| R-04 | 已捕获写入事件必须按原映射与同一控制请求身份完成；Reload 不能使旧 I/O 改写新目标 |
| R-05 | 监听器、Lease、Fencing 及实际控制资源在设备边界统一串行协调；静态变更返回 RESTART_REQUIRED |
| R-06 | 配置提交、服务实际生效、协议 ACK 和模型执行完成属于不同状态，不得混淆 |

#### 1.1.5.4 关键约束

<p class="table-caption">表 1-18 UR-05 网关配置获取与显式 Reload：关键约束</p>

| 类别 | 可验证要求 |
|---|---|
| 原子性 | 完整 `GatewayRuntimeConfig` 为一次生效单位；所有受影响设备资源安全准备、旧在途 I/O 终结或隔离后，才能整体切换活动 DTO 与全局 Hash；任一设备失败不允许部分设备使用新配置，设备级诊断通过只读 RPC/事件输出 |
| 安全 | 旧租约、错误身份和过期映射不得进入新控制通路 |
| 诊断 | 提供实际活动全局 config_hash 及网络/协议资源状态，不声称配置广播成功即已生效 |

#### 1.1.5.5 可配置参数

服务端点、设备点表、协议映射及全局 config_hash 来自 Configuration；不读本地独立业务配置。

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-19 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 场景归属 |
|---|---|---|---|---|---|
| GW-UR05-E01 | 输入及权限 | 配置服务不可达或返回闭包非法 | 保留旧有效配置或保持非就绪 | 依赖恢复后显式 Reload | `GW-SC-005-E01` |
| GW-UR05-E02 | 故障及并发 | 热更与设备写入同时发生 | 安全边界内切换，冲突请求拒绝或等待 | 完成在途 I/O 后核实映射 | `GW-SC-005-E02` |

### 1.1.6 UR-06 模块生命周期与故障恢复

#### 1.1.6.1 基本信息与触发方式

<p class="table-caption">表 1-20 UR-06 生命周期基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方 | 进程管理器、CLI、部署系统 |
| 触发 | 冷启动、正常停止、重启、异常进程退出后的恢复 |
| 输入 | 已提交的运行配置、服务身份、依赖状态、生命周期操作及超时预算 |
| 输出 | 实际运行状态、资源清理结果、恢复结果和明确失败原因 |
| 主要关联用例 | UC-08 / GW-SC-008 |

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

生命周期由唯一运行管理者协调，冷启动与重启从 Configuration 获取权威配置并校验，随后初始化协议、消息通道及业务任务。停止时先禁止新任务受理，再按有界超时处理、取消或安全保存在途任务，最后关闭连接。异常恢复必须基于持久业务意图与实际外部状态，不能重放结果未知的非幂等操作。对外状态必须来自真实运行事实，不以 Docker Running 或配置 enabled 冒充业务 READY。

#### 1.1.6.4 关键约束

**运行生命周期：** 本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置数据库由 CLI 整库 Restore 后，显式调用本模块的目标 `CommonService.ReloadConfig`。同 hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 RESTART_REQUIRED。Configuration 自身的 `CommonService.ReloadConfig` 只处理其引导配置，不触发 Gateway 的业务 Reload；数据库 Restore 本身也不通知下游。单个进程同时至多运行一个 Reload。


启动、停止、重启互斥；并发重复请求幂等；只允许拥有资源所有权的进程关闭对应会话。重启不得丢失已接受且承诺持久化的工作；未明确完成的外部 I/O 不得无证明地重新执行。服务状态、依赖故障和活动全局 Hash 与 Common 的 `GetServiceStatus`、`GetConfig` 保持一致。

#### 1.1.6.5 可配置参数

使用本模块第 9 章定义的启动依赖、任务并发数、停止等待与超时预算，不新建另一份配置权威；未定义的超时参数不得以臆造固定数值作为验收阈值。

#### 1.1.6.6 异常及处理

<p class="table-caption">表 1-21 UR-06 生命周期异常及处理</p>

| 异常 ID | 类型 | 触发条件 | 处置及影响 | 恢复条件 | 覆盖场景 |
|---|---|---|---|---|---|
| GW-UR06-E01 | 启动及依赖 | 配置缺失、损坏或依赖不可用 | 拒绝 READY，报告依赖错误，已建立的资源按所有权回收 | 配置有效且依赖恢复 | UC-08-S03 / GW-SC-008 |
| GW-UR06-E02 | 并发及恢复 | 在途操作未完成而收到停止/重启 | 安全截止处理、记录未知结果，不重复执行非幂等操作 | 原执行状态证实或进入明确保守恢复 | UC-08-S03 / GW-SC-008 |

## 1.2 功能需求

<p class="table-caption">表 1-22 工业网关功能需求</p>

| ID | 可验收功能要求 | UR |
|---|---|---|
| GW-FR-01 | 按 Configuration 正式 DTO 管理网关唯一变量身份和有效更新、类型校验、逐项结果；合法 gRPC 测量注入绝不调用 Commander | UR-01 |
| GW-FR-02 | 按 `task_gateway` 对应的唯一 Device 管理真实工业 Server，每设备独立监听、健康及显式 STOP 门禁；Server 与 Core 客户端职责分离 | UR-02 |
| GW-FR-03 | 只从真实工业 Server 请求级写事件捕获控制，冻结映射快照，每目标 FIFO 有界向 Commander 一次提交，保真 UNKNOWN | UR-03 |
| GW-FR-04 | 按 Common v1_9 实现九项公共 RPC，按本模块正式契约提供十项专属 RPC；诊断、指标与 Watch 真实且有界 | UR-04 |
| GW-FR-05 | 冷启动及显式 Reload 从 Configuration 同事务取得类型化 DTO 和唯一全局 `config_hash`；全量安全校验后一次切换有效快照 | UR-05 |
| GW-FR-06 | 服务启动、停止、重启及依赖/资源故障恢复按实际状态有界执行，未关闭原生 Server/回调不伪报 CLOSED | UR-06 |

## 1.3 性能需求

<p class="table-caption">表 1-23 工业网关性能需求</p>

| ID | 测量口径 | 来源 |
|---|---|---|
| GW-PR-01 | 实测合法注入吞吐、每变量更新至工业可读 P50/P95/P99、协议客户端数、设备 Server 数；有规定硬阈值则优先适用 | UR-01/02 |
| GW-PR-02 | 测量真实工业写回调捕获至 Commander 提交时延、同目标 FIFO、队列水位和拒绝/丢弃/UNKNOWN 比率 | UR-03 |
| GW-PR-03 | 测量 Reload/停止 Server 的 Socket/回调/线程收敛时延、Watch 首帧/GAP 与诊断窗口耗时 | UR-04/05/06 |

## 1.4 可靠性需求

<p class="table-caption">表 1-24 工业网关可靠性需求</p>

| ID | 可观察规则 | UR |
|---|---|---|
| GW-RR-01 | 目标 Lease 作用域及原子申领，过期、错误身份及旧令牌不可更新合法目标；同一变量读取不撕裂 | UR-01 |
| GW-RR-02 | 一个 Server 只绑定一个实际设备；端口冲突、断连和 STOP 恢复决策有证据，不能自动复活已显式停止的实例 | UR-02/06 |
| GW-RR-03 | 协议 ACK 与 Commander 接受及实际完成分别记录；内存尽力转发失败可丢但必须标 UNKNOWN/OVERLOADED，不自动重发非幂等控制 | UR-03 |
| GW-RR-04 | Reload 失败及 RESTART_REQUIRED 保留上一份活动 DTO/全局 Hash、有效 Server 映射和未完成事件身份；不形成混合配置 | UR-05 |
| GW-RR-05 | 生命周期关闭、原生协议线程/监听及在途控制资源有可核验的终结或隔离证据 | UR-06 |

## 1.5 安全需求

<p class="table-caption">表 1-25 工业网关安全需求</p>

| ID | 规则与判据 | UR |
|---|---|---|
| GW-SR-01 | gRPC 读、写、诊断、租约、配置和实例控制按真实 Bearer 身份和最小权限授权；秘密不入日志 | UR-01/04/05 |
| GW-SR-02 | Gateway 不承担最终控制准入、Fencing 和幂等，不直接向真实 PLC 写控制；全部现场控制指令经 Commander | UR-02/03 |
| GW-SR-03 | G1/G2 的任务、设备和工业网络各自隔离；跨 Farm、重复 Server/Device、跨设备目标映射拒绝 | UR-02/05 |
| GW-SR-04 | 对未知 Server 写回调能力一律禁用控制映射；IEC104 Select 不重复执行；不可用协议能力不得宣称已验收 | UR-03 |

## 1.6 横切能力需求

<p class="table-caption">表 1-26 工业网关横切能力需求</p>

| ID | 规则与边界 | UR |
|---|---|---|
| GW-CR-01 | 复用 Core 类型、协议 Client 与诊断基础能力，工业 Server 由本模块独立 Infrastructure Adapter 装配并由 Gateway 宿主拥有资源 | UR-02/06 |
| GW-CR-02 | metrics/events/diagnostic/Watch 提供真实采样来源、身份、时间窗及有界流控，不能触发工业写或更改业务控制结果 | UR-04 |
| GW-CR-03 | 业务 DTO 和全局 Hash 仅由 Configuration 提供；Domain 不依赖 protobuf 生成类或直接 SQLite 源表 | UR-05 |

## 1.7 总—分一致性检查

<p class="table-caption">表 1-27 Gateway UR—分类需求—UC/TC 双向追溯</p>

| UR | FR、PR、RR、SR、CR 分类需求 | UC / TC |
|---|---|---|
| UR-01 | FR-01、PR-01、RR-01、SR-01、CR-03 | UC-01 / TC-01 |
| UR-02 | FR-02、PR-01/03、RR-02/05、SR-02/03、CR-01 | UC-01/02/03 / TC-01/02/03 |
| UR-03 | FR-03、PR-02、RR-03、SR-02/04 | UC-02 / TC-02 |
| UR-04 | FR-04、PR-03、SR-01、CR-02 | UC-01/02/04 / TC-01/02/04 |
| UR-05 | FR-05、RR-04、SR-03、CR-03 | UC-03 / TC-03 |
| UR-06 | FR-06、PR-03、RR-02/05、CR-01 | UC-03 / TC-03 |

全部六项 UR 的异常及恢复在第 2.4 节及第 10.4 节映射到上述四个 UC/TC；同一 TC 可验证多项需求，分类需求不得凭功能场景的成功自动视作通过。



分类需求按表 1-27 及第 10.4 节对应的 UR/UC/TC 追溯矩阵验收，具体协议/控制工况在第 2.3 节定义，不保留第二套易漂移的旧 UC 索引。

# 2. 用例视图

G2 将原命令的绝对截止随 UpdateVariables 的 x-windhub-expires-ns 元数据传递，单位为 UTC 纳秒。预检、写入和排队共享预算。明确过期与传输未知分开，确认未知不得补写。G1 仅以 Modbus 对接 DCEMS，保留来源设备、变量、单位、缩放与事务身份。

**本阶段验收约定**

独立客户端通过三协议核对路由、写回调、断连和去重。ADS 软件互操作须实测符号、批量读写和通知注册与取消。运行、协议就绪及业务可用分别记录。设备控制映射只对已验证的能力开放，硬件资格单列。

## 2.1 系统上下文图

G1 经 ClaimTargets 与 UpdateVariables 接收 Sink 测量，向 DCEMS 提供 Modbus。协议停机先拒绝接入，再回收存量会话、订阅和读写任务，最后等待监听器释放；残帧不得依赖对端主动断开。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    DG["Data Generator / 现场模型"] -->|"模型数据与设备状态"| G2["Gateway G2 / 现场协议 Server"]
    G2 -->|"现场工业协议读取"| COL["Collector"]
    COL -->|"真实 NATS 采集链"| SINK["Delivery / Sink"]
    SINK -->|"G1 测量映射输出（Modbus / 正式注入）"| G1["Gateway G1 / 厂站控制协议 Server"]
    G1 <-->|"工业测量读取 / 控制写入"| DC["DCEMS / AGC / AVC 工业客户端"]
    G1 -->|"仅真实控制映射写事件"| CMD["Commander"]
    CMD -->|"受控设备写入 / 仿真执行"| G2
    G2 -->|"模型输入执行与反馈"| DG
    CFG["Configuration Service"] -->|"各自 Service/Task DTO + 全局 Hash"| G1
    CFG --> G2
    OPS["CLI / 运维平台"] <-->|"管理 / 状态 / Reload"| G1
    OPS <-->|"管理 / 状态 / Reload"| G2
```

<p class="figure-caption">图 2-1 Gateway 系统上下文图</p>

图中 G1/G2 是独立 Service/工业网口。Sink 向 G1 的 Modbus 写入仅允许进入**测量地址空间**，不能映射为 Commander 控制事件；来自 DCEMS 的已授权**控制地址**真实写请求才进入受控转发。Data Generator→G2→Collector 与 Sink→G1 是不同的输入/输出路径。Gateway 不绕过 Commander，也不以协议 ACK 假定设备功率达到目标。完整用例以第 2.2 节四项 GW-UC 为准。

<p class="table-caption">表 2-1 业务用例—需求范围</p>

| 正式用例 | 业务目标 | 关联 UR / 细化场景 |
|---|---|---|
| GW-UC-01 | 工业协议服务与设备状态可见 | UR-01/02/04；GW-SC-001/002 |
| GW-UC-02 | 工业控制写事件安全转发 Commander | UR-02/03/04；GW-SC-003 |
| GW-UC-03 | 实例、生命周期与配置安全管理 | UR-02/05/06；GW-SC-002/005/008 |
| GW-UC-04 | 诊断、监视与运行指标 | UR-04；GW-SC-004/006/007 |

## 2.2 业务场景与完整用例

### 2.2.1 UC-01 协议服务和设备状态可见

<p class="table-caption">表 2-2 UC-01 协议服务和设备状态可见：业务流程和异常恢复</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发 | Sink/Generator 数据注入、独立工业客户端读请求、Server 生命周期 |
| 主路径 | Configuration DTO 绑定一设备一 Server → ClaimTargets 合法 Lease → UpdateVariables 更新协议变量存储 → 原生 Server 暴露设备真实变量 |
| 异常恢复 | 非法点/类型、无 Lease、断线或 STOP，拒绝污染有效状态；更新本身不触发 Commander，恢复后可独立读取 |
| 追溯 | UR-01/02/04；GW-SC-001/002；GW-TC-01 |

### 2.2.2 UC-02 工业客户端控制写事件安全转发

<p class="table-caption">表 2-3 UC-02 工业客户端控制写事件安全转发：业务流程和异常恢复</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发 | 真实工业协议写请求、Server 请求级回调 |
| 主路径 | 捕获不可变设备/测点/映射身份 → 按目标 FIFO 有界排队 → 向 Commander 最多提交一次 → 保留受理、拒绝或 UNKNOWN |
| 异常恢复 | 同值重复写不合并、FC15/16 逐点非原子、IEC104 Select 不重复 Execute；无写回调禁止映射，队列/Commander 故障不自动新 ID 重发 |
| 追溯 | UR-02/03/04；GW-SC-003；GW-TC-02 |

### 2.2.3 UC-03 实例、生命周期和配置安全管理

<p class="table-caption">表 2-4 UC-03 实例、生命周期和配置安全管理：业务流程和异常恢复</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发 | 冷启动、StartGateway/StopGateway、显式 Reload、故障重启 |
| 主路径 | 校验全 DTO/全局 Hash、设备与 Server 一对一 → 建立/关闭监听 → 保护旧 Lease 和在途回调 → 原子活动配置切换 |
| 异常恢复 | 端口冲突、配置非法、旧 I/O/Lease 无法收敛时旧 Hash 不变并报告 FAILED/RESTART_REQUIRED，STOP 不由 Watchdog 复活 |
| 追溯 | UR-02/05/06；GW-SC-002/005/008；GW-TC-03 |

### 2.2.4 UC-04 诊断、监视与指标

<p class="table-caption">表 2-5 UC-04 诊断、监视与指标：业务流程和异常恢复</p>

| 属性 | 完整业务用例 |
|---|---|
| 触发 | 授权运维调用 Common/专属查询、Watch |
| 主路径 | 真实 Server、数据注入和 Commander 分段诊断 → 返回指标、事件与 Watch 真实状态首帧/变化 |
| 异常恢复 | 无权、空窗口、证据不足、慢订阅 GAP 如实返回；诊断不可写现场 PLC，重连必须显式重新订阅 |
| 追溯 | UR-04；GW-SC-004/006/007；GW-TC-04 |



正式业务用例共四项；GW-SC-001～008 是参数化场景，涵盖正常、边界、异常及恢复，不再单独计入 UC 数量。

<p class="table-caption">表 2-6 归并业务目标、细化场景及异常覆盖（归并 UC、完整业务目标）</p>

| 归并 UC | 完整业务目标 | 需求（多对多） | 详细场景 |
|---|---|---|---|
| `GW-UC-01` | 协议服务与设备状态可见 | UR-01、UR-02、UR-04 | `GW-SC-001`、`GW-SC-002`、`GW-SC-004` |
| `GW-UC-02` | 现场工业指令安全转发 | UR-02、UR-03、UR-04 | `GW-SC-003`、`GW-SC-004` |
| `GW-UC-03` | 实例、生命周期与配置管理 | UR-02、UR-05、UR-06 | `GW-SC-002`、`GW-SC-005`、`GW-SC-008` |
| `GW-UC-04` | 诊断、监视与指标 | UR-04 | `GW-SC-006`、`GW-SC-007` |

<p class="table-caption">表 2-7 归并业务目标、细化场景及异常覆盖（原始需求异常、明确 SC 分支）</p>

| 原始需求异常 | 明确 SC 分支 | 验收观察 |
|---|---|---|
| `GW-UR01-E01` | `GW-SC-001-E01` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR01-E02` | `GW-SC-001-E02` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR02-E01` | `GW-SC-002-E01` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR02-E02` | `GW-SC-002-E02` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR03-E01` | `GW-SC-003-E01` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR03-E02` | `GW-SC-003-E02` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR04-E01` | `GW-SC-004-E01` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR04-E02` | `GW-SC-004-E02` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR05-E01` | `GW-SC-005-E01` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR05-E02` | `GW-SC-005-E02` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR04-DIAG-E01` | `GW-SC-006-E01` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR04-DIAG-E02` | `GW-SC-006-E02` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR04-MET-E01` | `GW-SC-007-E01` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |
| `GW-UR04-MET-E02` | `GW-SC-007-E02` | 输入、协议结果、拒绝/UNKNOWN、安全恢复 |

## 2.3 关键业务交互

### 2.3.1 GW-SC-001 上游数据注入并对工业客户端可见

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["上游 ClaimTargets 获取或续期租约"] --> B{"Gateway、权限与租约合法?"}
 B -->|否| X["返回拒绝；变量保持不变"]
 B -->|是| C["携带令牌提交 UpdateVariables，逐项更新字段"]
 C --> D["逐项返回成功或失败"]
 D --> E["工业客户端读取已成功更新的字段"]
```

<p class="figure-caption">图 2-2 GW-SC-001 业务活动图</p>

<p class="table-caption">表 2-8 GW-SC-001 上游数据注入并对工业客户端可见</p>

| 要素 | 内容 |
|---|---|
| 参与者 | Data Generator、Collector |
| 业务目标 | 合法项更新 Gateway 当前值并由真实工业协议客户端读取 |
| 前置条件 | Gateway 字段已配置，上游获授权；若目标被租约占用则具备有效令牌；Protocol Server 可停止 |
| 主要异常 | 字段不存在、单项类型错误、服务未就绪、RPC 超时 |
| 后置条件 | 有效项成功、无效项失败且互不回滚；不触发 Commander |
| 关联需求 | UR-01、UR-04 |
| GW-SC-001-S01 主流程 | 多项合法更新全部成功，并通过协议端验证 |
| GW-SC-001-S02 关键边界 | 空请求、重复字段整批拒绝、合法项与非法值混合、租约申领/续期/释放、只读/command 字段、Server 停止时更新；完整变量不撕裂 |
| GW-SC-001-S03 异常与恢复 | 不存在字段、类型错误、单项失败、冲突/过期/旧租约令牌、Apply 失效及进程重启、并发更新与连接中断后的可见状态 |

### 2.3.2 GW-SC-002 启动并保持协议 Server 正常运行

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["工业客户端连接 Protocol Server"] --> B{"请求操作类型？"}
        B -->|读| C["Server 按标准协议读取字段"]
        B -->|写| D["Server 按标准协议处理可写字段"]
        B -->|协议主动上送| E["Server 根据协议能力与配置发送"]
        C --> F{"有效地址和数据？"}
        D --> G{"标准写入有效？"}
        F -->|否| X["返回协议异常/适用质量状态"]
        G -->|否| X
        F -->|是| H["返回标准协议响应"]
        G -->|是| H
        E --> I["客户端接收协议数据"]
```

<p class="figure-caption">图 2-3 GW-SC-002 业务活动图</p>

<p class="table-caption">表 2-9 GW-SC-002 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | AGC、AVC、DC-EMS 工业客户端 |
| 业务目标 | 像访问真正 PLC 一样通过标准工业协议访问 Server |
| 前置条件 | Server Endpoint 已监听，工业客户端满足协议及访问条件 |
| 主要异常 | 地址无效、权限不足、会话中断、数据未初始化或已失效、主动上送故障 |
| 后置条件 | 标准协议读写由 Server 处理；协议支持的主动上送按配置发生；无现场 PLC 主动读取 |
| 关联需求 | UR-02 |
| GW-SC-002-S01 主流程 | 真实工业客户端建连、读取、写入并获得标准响应 |
| GW-SC-002-S02 关键边界 | 不同站号、地址边界、数据类型、无映射普通写入；协议支持时的主动上送 |
| GW-SC-002-S03 异常与恢复 | 非法功能码、客户端断连、数据失效、上送中断与恢复 |

### 2.3.3 GW-SC-003 工业客户端指令写入并转发 Commander

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["工业客户端真实写入"] --> B["协议库处理标准写入"]
 B --> C{"有同设备控制映射且能捕获请求级事件?"}
 C -->|否| D["标准写入，无 Commander 转发"]
 C -->|是| E["捕获写入事件与映射快照"]
 E --> F{"转发通道未满?"}
 F -->|否| G["记录过载和潜在丢失"]
 F -->|是| H["提交 Commander 一次"]
 H --> I["记录明确结果或 UNKNOWN，不自动重发"]
```

<p class="figure-caption">图 2-4 GW-SC-003 业务活动图</p>

<p class="table-caption">表 2-10 GW-SC-003 工业客户端指令写入并转发 Commander</p>

| 要素 | 内容 |
|---|---|
| 参与者 | AGC、AVC、DC-EMS 工业客户端 |
| 业务目标 | 被捕获且可排队的真实写指令按同设备映射提交 Commander |
| 前置条件 | 协议库具有经验证的请求级写回调；映射合法且已启用 |
| 主要异常 | 同值重复写、无映射、队列过载、Commander 拒绝或超时、进程崩溃 |
| 后置条件 | 每次捕获独立处理；无映射不转发；UNKNOWN 不自动重发；ACK 不保证控制交付 |
| 关联需求 | UR-02、UR-03 |
| GW-SC-003-S01 主流程 | 单次真实客户端写入，成功捕获并调用 Commander |
| GW-SC-003-S02 关键边界 | 同值连续两次、无映射、跨设备映射拒绝、并发及旧配置映射快照 |
| GW-SC-003-S03 异常与恢复 | 过载、Commander 失联/拒绝/UNKNOWN、ACK 后崩溃造成转发丢失的明确边界 |

### 2.3.4 GW-SC-004 查询网关实例、变量与运行状态

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["运维端选择网关或变量"] --> B["认证并校验查询目标"]
        B --> C{"对象存在且有权限？"}
        C -->|否| X["返回明确查询错误"]
        C -->|是| D{"查询类型？"}
        D -->|运行状态| E["读取实际 Server/Endpoint 状态"]
        D -->|变量列表| F["返回变量地址、类型及属性"]
        D -->|变量当前值| G["读取 Gateway 已持有的当前值、质量和时间"]
        E --> H["返回含观测时间的结果"]
        F --> H
        G --> H
```

<p class="figure-caption">图 2-5 GW-SC-004 业务活动图</p>

<p class="table-caption">表 2-11 GW-SC-004 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | CLI、运维平台 |
| 业务目标 | 查询 Gateway、Protocol Server、Endpoint、变量及实际运行状态 |
| 前置条件 | 调用方已认证并具有只读权限 |
| 主要异常 | 网关/变量不存在、未就绪、无值或过期、部分变量失败、无权限 |
| 后置条件 | 返回权威运行状态及 Server 当前变量值、质量和观测时间；不访问真实 PLC |
| 关联需求 | UR-04 |
| GW-SC-004-S01 主流程 | 查询实例、Endpoint、变量列表和当前变量值 |
| GW-SC-004-S02 关键边界 | 空列表、批量变量与质量/时间、未初始化值、分页 |
| GW-SC-004-S03 异常与恢复 | 对象缺失、未就绪、访问拒绝、部分失败 |

### 2.3.5 GW-SC-005 获取配置并安全 Reload 网关

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["Configuration 提交当前设备与 Task 变更"] --> B["CLI 显式 ReloadConfig"]
 B --> C["Gateway 读取当前配置并完整校验"]
 C --> D{"监听、Lease 与在途控制可以安全切换?"}
 D -->|否| X["保持旧活动配置或返回 RESTART_REQUIRED"]
 D -->|是| E["按设备串行切换"]
 E --> F["报告实际生效配置及每设备结果"]
```

<p class="figure-caption">图 2-6 GW-SC-005 网关配置安全生效</p>

<p class="table-caption">表 2-12 GW-SC-005 业务用例与场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | CLI、Configuration、Industrial Gateway |
| 目标 | 当前有效配置生效且不破坏在途控制请求 |
| 前置条件 | 当前 Service/Task/设备/协议点表闭包合法 |
| 主要异常 | 不合法映射、端口冲突、旧控制未收敛、Lease 或 Fencing 失效 |
| GW-SC-005-S01 | 显式 Reload，实际协议资源与配置 hash 对账 |
| GW-SC-005-S02 | 旧映射事件按捕获版本收敛，静态参数要求重启 |
| GW-SC-005-S03 | 校验或切换失败保留旧运行态，逐设备报告 |
| 关联需求 | UR-04、UR-05 |

### 2.3.6 GW-SC-006 诊断 Gateway 数据、协议和控制链路

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择 Gateway 与诊断范围"] --> B["认证并检查配置及健康证据"]
        B --> C["检查注入到 Server 的数据链路"]
        C --> D["检查协议 Endpoint 和会话证据"]
        D --> E["检查指令映射和 Commander 通信证据"]
        E --> F{"全部要求的阶段均有充分证据？"}
        F -->|是| G["返回已证实结论及分阶段证据"]
        F -->|否| H["返回 PARTIAL/UNKNOWN 与未覆盖项"]
```

<p class="figure-caption">图 2-7 GW-SC-006 业务活动图</p>

<p class="table-caption">表 2-13 GW-SC-006 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 授权 CLI、运维平台 |
| 业务目标 | 定位 gRPC 注入、Protocol Server 和 Commander 转发链路异常 |
| 前置条件 | 指定诊断目标、阶段和期限，拥有诊断权限 |
| 主要异常 | 阶段超时、Server 不可达、映射错误、证据不足、Commander 失联、权限拒绝 |
| 后置条件 | 返回逐阶段状态和证据，无法证实的阶段标为 UNKNOWN/PARTIAL；不向真实 PLC 下发诊断控制 |
| 关联需求 | UR-04 |
| GW-SC-006-S01 主流程 | 分阶段诊断数据注入、协议服务、控制映射可达性 |
| GW-SC-006-S02 关键边界 | 仅部分阶段可诊断、无有效历史证据、检查范围为空 |
| GW-SC-006-S03 异常与恢复 | 阶段超时、权限拒绝、Endpoint 中断、Commander 不可达 |

### 2.3.7 GW-SC-007 查看网关运行指标

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["选择指标作用域和统计窗口"] --> B["认证、校验窗口与容量"]
        B --> C{"参数和权限合法？"}
        C -->|否| X["返回明确错误"]
        C -->|是| D["读取当前计数和有效窗口样本"]
        D --> E{"有有效窗口样本？"}
        E -->|否| F["返回无样本标记，不构造 P99"]
        E -->|是| G["计算统计值并注明口径"]
        F --> H["返回指标、观测时间及重置情况"]
        G --> H
```

<p class="figure-caption">图 2-8 GW-SC-007 业务活动图</p>

<p class="table-caption">表 2-14 GW-SC-007 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | CLI、运维平台 |
| 业务目标 | 查询服务、协议、数据、控制及资源指标 |
| 前置条件 | 指定有效作用域、统计窗口并具备查询权限 |
| 主要异常 | 无样本、统计重置、非法时间窗口、权限拒绝、数据采集故障 |
| 后置条件 | 返回数值、单位、窗口、观测时间与缺测说明；不虚构无样本 P99 |
| 关联需求 | UR-04 |
| GW-SC-007-S01 主流程 | 查询瞬时量、累计量、窗口指标及其采样时间 |
| GW-SC-007-S02 关键边界 | 空统计窗口、分页/容量上限、重启导致计数重置 |
| GW-SC-007-S03 异常与恢复 | 统计采集失败、窗口非法、无权限、连接断开 |

### 2.3.8 GW-SC-008 管理网关实例生命周期及故障恢复

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["启动或重启 Gateway"] --> B["加载正式配置和初始化空内存转发队列"]
        B --> C{"配置、协议钩子和资源安全？"}
        C -->|否| X["报告未就绪并保持安全状态"]
        C -->|是| D["创建 Server，绑定监听并开放协议服务"]
        D --> E{"运行后发生何种事件？"}
        E -->|正常停止| F["停止新请求并安全关闭资源"]
        E -->|异常退出| G["下次启动不重放崩溃前未决转发"]
```

<p class="figure-caption">图 2-9 GW-SC-008 业务活动图</p>

<p class="table-caption">表 2-15 GW-SC-008 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 进程管理系统、授权运维端 |
| 业务目标 | 服务能够安全启动、停止、重启，并恢复服务运行，但不重放崩溃前未完成转发 |
| 前置条件 | 配置和协议库可访问 |
| 主要异常 | 端口冲突、协议监听钩子不可用、配置不一致、未决控制、异常退出 |
| 后置条件 | 未准备就绪不得对外宣称 READY；重启后可能已提交的控制不自动重发；安全停止 Server 和相关任务 |
| 关联需求 | UR-02、UR-03、UR-05 |
| GW-SC-008-S01 主流程 | 正常启动、就绪、停止及重启 |
| GW-SC-008-S02 关键边界 | 多 Server 实例、部分 Endpoint 故障、在途事件持有旧映射 |
| GW-SC-008-S03 异常与恢复 | 监听失败、端口冲突、异常退出及转发丢失边界、UNKNOWN 防重发 |

第 10 章依据本章全部 24 个 `UC-xx-Syy` 规定场景建立 System Test 映射；一个场景中并列的操作、异常和边界必须分别参数化，不得以单一主路径替代。


## 2.4 用例覆盖检查

### 2.4.1 细化场景测试条件与验收证据

<p class="table-caption">表 2-16 用例视图</p>

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 作为工业协议边界，通过 task_gateway 分别提供源侧设备协议读取、DCEMS 目标工业协议服务和受控写命令接入，隔离测量与控制。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

#### 2.4.1.1 既有场景测试条目及验收契约

本表定义可验证业务行为而不是按现有代码倒推测试。每项必须映射有效测试与验收条件；先确定测试负载、故障模型与可复现测量方式；性能目标按实际测量、业务需求和安全余量确定，不强制在首轮测量前指定 CPU/RSS/时延阈值，遵守总体设计第 5 章。

<p class="table-caption">表 2-17 业务用例及测试用例追溯与验收条件</p>

| UC | TC | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | pytest nodeid |
|---|---|---|---|---|---|---|---|---|---|
| GW-UC-001 | GW-TC-001-01 | G1/G2 隔离 | 网络和变量映射 | 分别在 G1 plant_control 与 G2 device_field 访问工业接口 | 跨角色访问或相同变量重用不能绕过隔离 | 容器/端口/变量空间与冻结 G1/G2 角色一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-002 | GW-TC-002-01 | ADS Server | 句柄通知并发 | 使用真实 ADS 客户端执行 read、write、notification 与断连 | 错误 handle、越界长度和不允许控制写入必须拒绝 | 真实客户端逐点比对 ADS 值、时间与通知次数 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-003 | GW-TC-003-01 | IEC104 Server | GI、读和命令 | 使用 IEC104 真客户端总召、读、Select/Execute 和重连 | 错误 COT、非法 ASDU、Select 阶段不能重复真实控制 | GI 数据、质量、确认与真实执行结果一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-004 | GW-TC-004-01 | MODBUS Server | 批量读写 | 使用严格 Modbus 客户端对 FC03/04/06/16 与边界地址读写 | 非法功能码/地址必须返回正确 exception | 按寄存器和线圈逐点核验值和端序 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-005 | GW-TC-005-01 | 控制捕获转发 | 授权与故障 | 将 G1 控制请求经 Commander 转发到目标 G2 并读取 DG | 未授权命令、错设备和仅有 ACK 不得报告物理成功 | 命令状态、转发日志和 DG 物理反馈关联一致 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-006 | GW-TC-006-01 | 故障恢复 | 断链多客户端；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 并发真实协议客户端断连、强制重启和重连；记录注入、检测、恢复起止时间及故障前中后数据 | 不得串线、残留变量占用或旧 lease 生效 | 连接、任务、资源释放与恢复后真实读回一致；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| GW-UC-007 | GW-TC-007-01 | 模拟变量注入接口 | 合法设备/变量和值与非法身份 | 调用 gRPC 模拟变量更新 | 无效变量或未授权禁止写入 | 按设备变量读取值、质量与时间；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-008 | GW-TC-008-01 | FC15/FC16 独立转发 | 连续多线圈/多寄存器写入 | 发送 Modbus FC15/FC16 多点命令 | 单点越界不应变成错误设备写入 | 按每个目标变量核对请求与执行终局；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-009 | GW-TC-009-01 | IEC104 Select 不重复执行 | Select-before-operate、重复 Select | 发送选择/执行与重试 | Select 阶段不得真实下发两次 | 实际下发次数与命令阶段一致；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-010 | GW-TC-010-01 | UNKNOWN/REJECTED 结算 | 超时、拒绝与无法证实的执行；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 注入响应丢失与拒绝；记录注入、检测、恢复起止时间及故障前中后数据 | 不能将 ACK 或超时认作执行成功 | Command 状态和独立回读对应；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 待真实收集和断言核验 |
| GW-UC-011 | GW-TC-011-01 | 厂站/现场空间隔离 | G1、G2、设备身份与网络 | 访问跨角色变量与控制接口 | 不能由 G2 伪装厂站控制入口 | 角色、设备、Farm 分隔无越权；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |
| GW-UC-012 | GW-TC-012-01 | gRPC 变量批接口 | 合法/非法变量和批范围 | 调用现有 gRPC 批量读写及变量状态接口，并对并发请求进行独立核验；协议订阅只由 ADS 等工业协议接口验收 | 无效变量/越界批必须拒绝 | 逐变量状态、质量和顺序可复核；用独立观测校验业务终局 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 待真实收集和断言核验 |

TC 定义与 pytest nodeid 不等价；只有收集、环境声明和断言实证完备后才可建立正式映射。性能先实测、后由业务需求批准能力目标，不制造数值门槛。


### 2.4.2 需求、用例与异常双向覆盖核查

<p class="table-caption">表 2-18 归并需求—用例—异常覆盖矩阵</p>

| 原始需求 | 最小关联用例/场景 | 正常及异常覆盖内容 |
|---|---|---|
| UR-01 | GW-SC-001 | 数据映射更新与异常质量 |
| UR-02 | GW-SC-002/008 | 协议 Server 启停和安全连接 |
| UR-03 | GW-SC-003 | 命令写入及 Commander 闭环 |
| UR-04 | GW-SC-004/006/007 | 统一 gRPC、诊断指标及异常 |
| UR-05 | GW-SC-005 | 配置获取与 Reload 原子切换 |
| UR-06 | GW-SC-008 | 进程生命周期与故障恢复 |

本表是第 1 章六项 UR 与第 2 章正式场景的双向覆盖索引；异常 ID 必须与原始 UR 和第 10.4 节对应，不能仅以正常流程代替异常验收。

# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

### 3.1.1 Level 1 DFD 与组件责任

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    UP["Sink / Generator 上游数据与 Lease"] -->|"F01 合法注入"| P1["P1 VariableStore / LeaseManager"]
    C["Configuration DTO 与 Hash"] -->|"F02 配置闭包"| P2["P2 ConfigurationManager"]
    P2 -->|"合法监听和映射"| P3["P3 ProtocolServerManager"]
    P1 -->|"最新有效变量"| P3
    P3 <-->|"F03 协议读写帧与响应"| E["工业客户端（含 G1 Sink 测量写入）"]
    P3 -->|"只对测量空间写入更新当前值"| P1
    P3 -->|"只有合法控制映射的写事件"| P4["P4 ControlForwarder"]
    P2 -->|"设备/点表捕获时身份"| P4
    P4 -->|"F04 受控提交"| CM["Commander"]
    CM -->|"F05 受理/拒绝/UNKNOWN"| P4
    O["CLI / 运维"] -->|"F06 管理与诊断请求"| P5["P5 Management/Observability"]
    P5 -->|"合法生命周期与 Reload 请求"| P2
    P5 -->|"Server 管理请求及状态数据"| P3
    P1 -->|"变量与租约状态"| P5
    P3 -->|"协议监听与质量"| P5
    P4 -->|"转发结果"| P5
    P5 -->|"F07 状态、诊断、指标与事件"| O
```

<p class="figure-caption">图 3-1 Gateway Level 1 逻辑数据流</p>

<p class="table-caption">表 3-1 Level 1 组件输入、输出与责任</p>

| 组件 | 输入 | 输出 | 核心职责 | 持有状态 | 责任边界 |
|---|---|---|---|---|---|
| P1 VariableStore / LeaseManager | 上游变量、目标租约及协议测量写入 | 当前值和租约结果 | 变量唯一权威、目标申领及合法更新 | 变量值、Owner、令牌、有效期 | 测量更新不生成 Commander 控制 |
| P2 ConfigurationManager | 同事务 DTO、全局 Hash 和 Reload | Server/变量映射 | 完整校验及原子生效 | 活动配置及映射身份 | 不读业务 YAML、不直接改 SQLite |
| P3 ProtocolServerManager | 监听配置、当前值、工业帧 | 读应答、真实控制写事件 | 协议 Server 会话与回调分发 | 监听、连接、回调、在途 I/O | 工业 Server 不由 Core Client 冒充 |
| P4 ControlForwarder | 映射允许的写事件、设备修订 | Commander 提交及结果 | FIFO、幂等身份与结果跟踪 | 队列、在途请求、UNKNOWN | 不盲重发、不把 ACK 当执行完成 |
| P5 Management/Observability | 公共/专用 RPC、真实组件状态 | 管理响应、指标、事件及诊断 | 管理面协调和只读观测 | 有界事件与订阅缓冲 | 诊断不触发控制或其他副作用 |

F01/F02/F03/F04/F05/F06/F07 在两级 DFD 中保持相同外部数据流身份（Sink 向 G1 的 Modbus 测量写入走 F03，正式 gRPC 变量注入走 F01）：P1 为租约及当前测量权威；P2 为配置安全切换；P3 为真实协议 Server；P4 只转发合法控制地址的写事件；P5 统一管理请求与状态响应。**F03 的测量写入只更新 P1，绝不进入 P4**；同一帧的控制点必须依据冻结映射显式筛选并受 Commander 授权。

## 3.2 领域数据模型

变量写入租约由 Application 的唯一 `VariableLeases` 权威对象管理。claim/update 均按变量粒度、所有者和 fencing token 执行原子校验；服务中不得保留第二套 `TargetLeaseRegistry` 或按 Gateway ID 的平行租约状态。取消、租约到期或 UNKNOWN 不构成外部 I/O 已安全完成的证明，必须遵守正式隔离与恢复裁决。


<p class="table-caption">表 3-2 核心对象与一致性</p>

| 对象 | 不变量 |
|---|---|
| ServerBinding | `server_id` 唯一；一个 Server 对应一个 `device_id`；同一服务域设备不能重复绑定 |
| VariableState | 以 Server/变量定位当前值；一个变量更新不可发生撕裂；未初始化值独立于数值零 |
| WriteEvent | 每次真实客户端写请求独立标识；带变量值及生效映射快照；仅存在进程内 |
| ControlMapping | Commander 目标设备必须与该 Server 的设备一致；无映射不发控制 |
| ConfigSnapshot | 当前类型化运行配置、最后成功生效的全局 config_hash、显式 Reload 结果；公共配置只读 |
## 3.3 状态机

Server 运行状态由 Manager 持有，变量当前值不依赖 Server 是否已启动。工业客户端写入可以更新 Protocol Server 所映射的当前值；gRPC `UpdateVariables` 只更新当前值，不模拟协议写入消息。转发事件状态仅记录当前进程可观察的 `QUEUED`、`SUBMITTING`、`ACCEPTED`、`REJECTED`、`UNKNOWN`、`OVERLOADED`；重启后不恢复这些内存状态，不推断历史成功或失败。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Unconfigured
    Unconfigured --> Ready: 配置及 Server 绑定有效
    Ready --> Listening: 授权 START / 监听成功
    Listening --> Faulted: 监听异常或设备映射失效
    Faulted --> Listening: 旧监听确认关闭且允许恢复
    Listening --> Stopping: STOP 或受控 Reload
    Faulted --> Stopping: STOP
    Stopping --> Ready: 资源确认安全结束
    Ready --> Unconfigured: 无合法 Server 配置
```

<p class="figure-caption">图 3-2 Gateway 工业 Server 业务状态机</p>

单 Server 的状态不代表 Commander 设备执行结果；协议 ACK 与命令已受理、设备已执行均为不同事实。未收敛的旧监听或控制 I/O 不得被标记为可安全重启。

## 3.4 错误类设计

<p class="table-caption">表 3-3 Gateway 错误分类与恢复证据</p>

| 错误 | 输出和禁止行为 | 恢复条件 |
|---|---|---|
| 配置/设备绑定非法 | 拒绝 Server 启动或 Reload，不形成错误设备映射 | 类型化配置和监听资源核验通过 |
| 未授权或旧 Lease/Fencing | 拒绝变量更新或控制写入，不能转发 | 获得合法权限和新代际 |
| 工业 Server 监听失败 | Server 非 READY，不能伪装客户端成功 | 旧监听确认释放及新监听就绪 |
| Commander 超时 UNKNOWN | 保留不确定状态，禁止盲目重发或报告 APPLIED | Commander 可核验结果或明确安全隔离 |
| 内存队列满、原生 I/O 未收敛 | 过载拒绝或保持占用，不提前释放资源 | 额度、I/O 与责任完成可证明 |

## 3.5 组件协作

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
 API["Gateway gRPC Server"] --> INJ["变量更新与当前值存储"]
 API --> CFG["配置快照管理"]
 API --> OBS["Diagnose / Metrics"]
 CFG --> MGR["Protocol Server Manager"]
 INJ --> SRV["工业协议 Server 适配器"]
 MGR --> SRV
 SRV -->|"工业客户端请求级写入事件"| MAP["写入映射与有界转发"]
 MAP --> CM["Commander gRPC Client"]
```

<p class="figure-caption">图 3-3 Gateway 逻辑组件关系图</p>

<p class="table-caption">表 3-4 组件与职责</p>

| 组件 | 职责及状态所有权 | 不承担 |
|---|---|---|
| Server Manager | 每 Server 绑定唯一实际设备、配置和运行状态、故障恢复 | 自行实现工业协议栈 |
| 当前值存储 | 变量当前值唯一权威，按变量安全更新；无跨变量事务承诺 | PLC 实际值采集 |
| 协议 Server 适配器 | 现有工业协议库的读写、会话、请求级事件桥接 | Command 执行判断 |
| 转发组件 | 同设备映射校验、事件顺序、内存有界队列、单次 Commander 提交和 UNKNOWN 可观测 | 持久化重放、PLC 执行、Commander 审计 |
| 配置组件 | Gateway 服务配置应用与只读快照；公共设备和模板从 Repository 精确闭包读取 | 私自修改公共配置 |
| 观测组件 | 无副作用的诊断、指标和运行事件查询 | 用测试控制命令探测现场 |

**运行时分层。** Application `GatewayApplicationRuntime` 持有每 Server 生命周期、变量当前值、控制事件、目标租约、Watchdog 和配置差量生效状态；通过 `ListenerFactory`、`ForwarderFactory` 和观测 Port 依赖抽象技术能力。Infrastructure `GatewayRuntime` 仅作为 Composition Root 装配具体 Modbus Server、Commander Forwarder 和观测适配器。配置切换先停止受影响监听器并失效旧租约，确认旧资源释放后才创建并暴露新监听器；新的业务流程不得在 Infrastructure 工厂执行。

# 4. 进程视图

## 4.1 模块生命周期状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> Starting
    Starting --> WaitingConfig: 配置不可用
    WaitingConfig --> Starting: 重试获得有效配置
    Starting --> Running: Server 与管理接口真实就绪
    Running --> Stopping: 服务停止
    Stopping --> Closed: 监听/在途 I-O 全部安全释放
    Stopping --> Pending: 仍存在未收敛 I-O
    Pending --> Stopping: 可信结束或隔离
    Closed --> [*]
```

<p class="figure-caption">图 4-1 Gateway 服务生命周期及未收敛资源</p>

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["Gateway 独立进程启动"]) --> B["读取 SERVICE_ID / CONFIGURATION_ENDPOINT 最小引导"]
    B --> C["调用 Configuration.GetServiceRuntimeConfig"]
    C --> D{"Configuration 可用且完整 DTO/Hash 合法？"}
    D -->|不可用| E["WAIT_CONFIG；有界退避重试且不 READY"]
    E --> C
    D -->|引用或权限不合法| F["拒绝启动配置，报告确定错误且不 READY"]
    D -->|合法| G["校验 Service/Farm/Task/Device/PointTable 和 G1/G2 工业网络"]
    G --> H{"一设备一 Server、Endpoint 互斥、协议能力满足？"}
    H -->|否| F
    H -->|是| I["装配 VariableStore/LeaseManager 和真实 ProtocolServer Adapter"]
    I --> J["启动有效 enabled Task 的 Server、RPC、Metrics/Watch"]
    J --> K{"监听/原生线程/依赖实际就绪？"}
    K -->|否| L["报告实际故障；已创建资源按宿主所有权关闭或隔离"]
    K -->|是| M["原子登记活动 DTO/全局 Hash，进入实际 READY"]
```

<p class="figure-caption">图 4-2 Gateway 冷启动、等待配置及协议 Server 就绪流程</p>

启动仅使用正式 Configuration 强类型 DTO，不读取独立业务文件、Service pathname 或旧版本快照。Server 监听地址来自当前 `task_gateway.listen_host/listen_port`，与设备的 Client Endpoint 分离；合法 Task 在实际资源创建成功后才可报告 READY，失败按真实 Server 状态和依赖证据报告。

自动恢复只针对当前有效持久许可与本进程 START 意图的 Server，且须先确认旧原生 Socket、线程与写回调安全收敛。进程重启后重新读取全局配置，并使旧 Lease Token 全部失效；未持久化的变量值和内存转发队列不承诺恢复，未知现场控制由 Commander 作保守裁决，Gateway 不重发。已在途写事件保留捕获时的设备/映射身份，配置切换不得重解释。

### 4.2.2 退出流程

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant O as Operator / SIGTERM
    participant G as Gateway Runtime
    participant S as Protocol Server
    participant F as Commander Forwarder
    participant W as Common Watch
    O->>G: Stop / Shutdown
    G->>G: 设置停止门禁，拒绝新业务和新写入捕获
    G->>S: 有界 drain / close
    S-->>G: 原生监听及回调实际结束或未收敛证据
    G->>F: 停止新的 Commander 提交，关闭有界队列
    F-->>G: 已提交/拒绝/UNKNOWN 摘要
    G->>W: 终止订阅与 RPC，回收 Task
    alt 资源真实完成关闭
       G-->>O: STOPPED
    else 尚有原生 I/O 或回调
       G-->>O: ISOLATED/UNKNOWN；保留外部安全约束
    end
```

<p class="figure-caption">图 4-3 Gateway 服务退出和在途写事件收敛</p>

## 4.3 运行时执行单元与任务映射

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    subgraph P["Gateway Service 进程（G1/G2 分别独立）"]
        subgraph E["MainThread / asyncio EventLoop"]
            RPC["Inbound gRPC Tasks / infrastructure.adapters.inbound"]
            CFG["ConfigReload Task / application.config"]
            MGR["ProtocolServerManager Task / application.server"]
            STORE["LeaseManager + VariableStore / domain + application"]
            Q["有界写事件队列 / application.forwarding"]
            FWD["CommanderForwarder Coroutine / infrastructure.adapters.outbound"]
            OBS["Metrics + Watch Tasks / application.observability"]
        end
        subgraph N["协议库原生 I/O 线程与 Reactor（按库能力配置）"]
            S1["ProtocolServer Adapter A / infrastructure.adapters.inbound"]
            S2["ProtocolServer Adapter B / infrastructure.adapters.inbound"]
        end
    end
    RPC --> STORE
    CFG --> MGR
    MGR --> S1
    MGR --> S2
    S1 -->|"原生写事件，线程安全桥接"| Q
    S2 -->|"原生写事件，线程安全桥接"| Q
    Q --> FWD
    STORE --> S1
    STORE --> S2
    RPC --> OBS
    OBS --> RPC
```

<p class="figure-caption">图 4-4 Gateway 进程内 Event Loop、协议线程与业务协程所有权</p>

<p class="table-caption">表 4-1 运行时执行单元及停止边界</p>

| 执行单元 | 类型/所属模块 | 资源拥有者 | 时序/终止验收 |
|---|---|---|---|
| gRPC Server/请求任务 | asyncio Task / Inbound Adapter | Gateway main/assembly | 超时与取消不得默认为原生协议 I/O 结束；停止时先关闭新受理 |
| Configuration Reload | 单实例互斥协程 / Application | ConfigRuntime | 只在全资源安全切换屏障更新 DTO/Hash；同一进程最多一个 |
| ServerManager | 设备级协程 / Application | Gateway main 及每 Task Owner | 实例一设备一监听，原生线程和 Socket 需实际关闭或标隔离 |
| Native Server Reactor/Callback | 协议库线程/回调 / Inbound Adapter | 每 Server Adapter | 使用线程安全调度将不可变写事件交付队列，不阻塞原生网络线程 |
| CommanderForwarder | 协程 / Outbound Adapter | Gateway Forwarder | 同目标 FIFO、有界内存队列；发送后超时 UNKNOWN 不更换 request_id 自动重试 |
| Metrics/Watch | 有界周期协程/订阅协程 / Application | Gateway Runtime | 周期按绝对截止时刻调度，跨周期任务不重叠；背压 GAP、取消释放 |

G1 与 G2 使用相同源码和隔离配置，但并非同一进程的两个角色。Core 是被宿主复用的进程内客户端库，不新建 Core 服务；Gateway 的工业 Server 不得调用 Core Client 充当协议 Server。

## 4.4 并发、同步与调度

每个变量的值更新和协议端读取必须同步保证不撕裂；不同变量不保证请求级快照。转发通道默认容量 1024，Commander 在途上限 16；每个控制目标的捕获顺序应保持，跨目标可并发。满载计为过载，且该控制转发可能丢失，不对客户端协议 ACK 追加未经库验证的含义。内存对象、线程、I/O 资源必须有所有者；调用超时不能强制认为 Commander 原生 I/O 已终结。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant C as 工业协议 Server
    participant Q as 有界转发任务
    participant M as Commander
    C->>Q: 真实客户端写事件和生效映射
    Q->>M: 一次受控提交/请求身份
    alt 明确接受或拒绝
      M-->>Q: 返回状态与命令身份
      Q-->>C: 更新可观察事件状态
    else 超时或失联
      M--xQ: UNKNOWN
      Note over Q,M: 不重发为新命令，不释放未收敛 I-O
    end
```

<p class="figure-caption">图 4-5 Gateway 客户端写入、Commander 与 UNKNOWN 竞争</p>

## 4.5 资源管理与故障恢复

**重启与租约。** 通信暂时中断只允许原持有人按原令牌续租探测。权威租约失效后原 Generation 停止输出，不得复用旧令牌、重发未知批次或绕过互斥。先确认在途调用终结及旧权属释放，再经授权显式启动新 Generation，重新核对变量、申请全部租约、回读模式及远控状态。核验三协议读数重新有效和下游持续推进。分别记录自动重连与显式重启。

<p class="table-caption">表 4-2 失败与恢复裁决</p>

| 情形 | Gateway 对外行为 | 限制 |
|---|---|---|
| 配置缺失或引用错误 | 拒绝启动或候选 | 不回退默认路径 |
| 协议 Server 监听失败 | 对应 Server 不就绪 | 不隐藏端口冲突 |
| 单个 Server 异常退出 | desired START 可自动恢复 | 不能先于旧实例安全释放重绑定 |
| Commander 明确拒绝 | 记录 REJECTED | 不报告控制成功 |
| Commander 超时无命令 ID | 记录 UNKNOWN | 不自动重发 |
| 转发队列满 | 记录 OVERLOADED | 已成功协议 ACK 仍可能未转发 |
| Gateway 进程崩溃 | 重启恢复 Server/配置，不重放内存事件 | 不提供控制交付持久保证 |
| Metrics/Diagnose 故障 | 只报告观测功能局部失败 | 不发现场控制探针 |


# 5. 开发视图

## 5.1 工程目录结构

租约与变量写入资格在同一设备的同步边界复核。撤销、失效或代次变化后的写入必须拒绝，旧持有者的迟到释放不得清除新租约。协议读写失败与资格拒绝分别记录。

变量租约冲突与写入资格使用本地规则。应用层持有设备锁并协调租约，协议适配器负责实际读写。旧代不得继续写入。

下面列示 Gateway 源文件，设计责任以第 5.2～5.5 节为准；不得新增占位目录。

```text
src/industrial_gateway/
├── application/
│   ├── ports/
│   │   ├── __init__.py
│   │   ├── runtime.py
│   │   └── simulation.py
│   ├── __init__.py
│   ├── forwarding.py
│   ├── runtime.py
│   ├── simulation.py
│   ├── variable_leases.py
│   └── variable_store.py
├── domain/
│   ├── entities/
│   │   ├── __init__.py
│   │   ├── lease.py
│   │   └── server_lifecycle.py
│   └── __init__.py
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/
│   │   │   ├── ads/
│   │   │   │   ├── __init__.py
│   │   │   │   └── server.py
│   │   │   ├── grpc/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── data_server.py
│   │   │   │   ├── diagnostics.py
│   │   │   │   └── service.py
│   │   │   ├── iec104/
│   │   │   │   ├── __init__.py
│   │   │   │   └── server.py
│   │   │   ├── modbus/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── access.py
│   │   │   │   ├── codec.py
│   │   │   │   └── server.py
│   │   │   └── __init__.py
│   │   ├── outbound/
│   │   │   ├── grpc/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── commander_client.py
│   │   │   │   └── generator_client.py
│   │   │   ├── __init__.py
│   │   │   └── forwarder.py
│   │   └── __init__.py
│   ├── config/
│   │   ├── __init__.py
│   │   ├── resolution.py
│   │   └── schema.py
│   ├── __init__.py
│   ├── observability.py
│   ├── runtime.py
│   └── runtime_config.py
├── __init__.py
├── __main__.py
└── main.py
```

Gateway Application 管理协议 Server 及变量状态、租约和控制事件编排；它的 `application/ports/` 是外部依赖的业务抽象。工业 Client 写请求仅经 Commander 裁决，来自 Commander 的专用仿真执行 RPC 才可调用 Generator 输入接口。Gateway 的 `ClaimTargets/UpdateVariables` 是测量注入，不触发控制事件。协议写监听、gRPC 权限及 SDK 归 Inbound Adapter；Commander/Generator Client 归 Outbound Adapter，不能在业务层直接调用其 Stub。

业务协调属于 Application，不得由 Infrastructure.Runtime 承载业务流程。配置 Schema、配置解析和 Modbus Server 的目标实现文件分别为 `infrastructure/config/schema.py`、`infrastructure/config/resolution.py`、`infrastructure/adapters/inbound/modbus/server.py`；实现迁移须同时消除内部函数名的版本后缀，更新所有调用方，不创建旧版兼容模块。只有真实需要持久化时才创建 persistence；不得为统一形式增设空实现。

Gateway 目标租约 `VariableLeases` 及 Claim/Update 的原子业务规则位于 `application/variable_leases.py`；gRPC 入站仅将请求转换为 Application 数据，Modbus/协议适配器只负责真实 I/O，不在 Infrastructure 重复维护租约裁决。

Gateway `CommandForwarder` 的有序队列、deadline、状态（ACCEPTED/REJECTED/UNKNOWN）、同目标 FIFO、撤销与请求修订缓存由 `application/forwarding.py` 管理，依赖应用层 `CommanderClientPort`。Infrastructure 的 `adapters/outbound/forwarder.py` 负责具体 `CommanderRpcClient` 构造和 gRPC 状态码到明确拒绝/不确定结果的转换；不将具体 gRPC 异常类型作为 Application 契约。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 工业网关分层代码和测试责任</p>

| 层次 / 代码目录 | 业务责任 | 对应 TC |
|---|---|---|
| `domain/` | Gateway/Device/Variable/Lease/WriteEvent 身份、状态、不变量、Fencing 代次检查 | GW-TC-01/02 |
| `application/` | Server 运行计划、上游更新、控制事件一次提交、显式 Reload 与事件资源所有权 | GW-TC-01～03 |
| `application/ports/` | `ProtocolServerPort`、`CommanderClientPort`、`GeneratorInputPort` 的真实输入输出语义 | GW-TC-01/02 |
| `infrastructure/adapters/inbound/` | gRPC 公共/专属入口、真实 Modbus/IEC104/ADS Server，拒绝不支持的事件回调 | GW-TC-01～04 |
| `infrastructure/adapters/outbound/` | Commander gRPC 及经授权的 Generator 专用仿真执行 Client | GW-TC-02 |
| `assembly.py`、`main.py` | 组合根/任务与协议 Server 的显式资源拥有者，容器前台进程 | GW-TC-03 |

## 5.3 静态依赖方向与端口实现

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    GW["industrial_gateway"] --> CO["contracts"]
    GW --> CORE["core 公共能力"]
    GW --> LIB["工业协议 Server 库"]
    GW -->|"仅调用 RPC"| CM["Commander gRPC Server"]
```

<p class="figure-caption">图 5-1 Gateway 开发依赖关系图</p>

Gateway 不导入 Commander 应用层业务模块，不在自身定义目标 Proto，不将 CLI 作为基础依赖。多协议共享抽象以确实存在的稳定接口能力为前提。

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-2 网关运行时单元、资源所有权及测试</p>

| 执行单元 | 模块责任 | 资源所有权和约束 | TC |
|---|---|---|---|
| Gateway main / assembly | Bootstrap/配置服务 Client/Server 注册 | 进程拥有事件循环、RPC Server 与配置快照 | GW-TC-03 |
| ProtocolServerManager | 每任务真实协议 Server 绑定与健康，原生监听关闭 | 每 Server 独占 Endpoint/Device，STOP 后 Watchdog 不重启 | GW-TC-01/03 |
| VariableStore / LeaseManager | 点表身份、寄存器值、租约与原子多目标申领 | 同变量原子读写；重启旧 Token 全部无效 | GW-TC-01/03 |
| RequestWriteBridge | 工业 Server 的请求级写回调与封存映射 | 原生线程回调有界线程安全入队，不阻塞协议 Server | GW-TC-02 |
| CommanderForwarder | 目标 FIFO、幂等键传播、超时与 UNKNOWN | 本进程有界内存队列；故障不重发旧写 | GW-TC-02 |
| CommonObservability / Watch | gRPC、阶段诊断、运行指标和订阅 | 不阻塞 Server I/O 或转发；取消清理订阅 | GW-TC-04 |

## 5.5 裁剪与一致性要求

Gateway 仅管理真实工业协议 Server、上游变量与写事件捕获。不得复制 Core 客户端 Driver、以 Client 包装冒充 Server、以测量 UpdateVariables 触发控制，或独立维护第二业务配置数据库。真实控制写入经 Commander；仿真控制仅经 Commander→Gateway 专用执行→Generator 且不把 ACCEPTED 视为 APPLIED。

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖


```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    subgraph HOST["Gateway 节点/容器"]
        G["Gateway 进程"]
        P["工业协议 Server 监听端口"]
        G --- P
    end
    UP["Collector / Data Generator"] -->|"gRPC"| G
    OPS["CLI"] -->|"内部 gRPC"| G
    EMS["AGC / AVC / DC-EMS"] <-->|"Modbus TCP / IEC 104 等"| P
    G -->|"内部 gRPC"| CM["Commander"]
    CM -->|"工业协议控制"| PLC["PLC"]
```

<p class="figure-caption">图 6-1 Gateway 部署与通信边界图</p>

<p class="table-caption">表 6-1 部署及故障域</p>

| 区域 | 通信 | 约束 |
|---|---|---|
| 上游数据服务 → Gateway | gRPC 数据注入 | 认证、限流及字段权限；不产生控制事件 |
| 工业客户端 ↔ Protocol Server | 标准工业协议 TCP 会话 | 端口、地址、会话权限与网络隔离按协议配置 |
| Gateway ↔ Commander | gRPC 控制提交及状态查询 | 与物理 PLC 完全隔离，不直接操作 PLC |
| CLI → Gateway | gRPC 运维接口 | 配置、诊断和指标受授权控制 |
| 本地配置及在途控制 | 受控文件/存储 | 权限、完整性与重启恢复有明确策略 |

Gateway Server 监听端点必须来自专属 Service 配置，公共设备 Endpoint 仅代表真实设备连接目标；实际地址、容器网络、Server 库版本与部署规模以项目配置及部署验证为准；示例值不作为现场承诺。

## 6.2 配置、资源和故障域

G1 与 G2 为独立工业网络、进程、Task/设备身份和配置闭包；Gateway 宿主管理协议 Server 和可观测真实变量，Core 只提供客户端基础 Driver，Commander 负责最终控制授权与 Fencing。Configuration 是唯一配置权威，安全切换才改变活动全局 Hash。

# 7. 对外接口与通信契约

**场站与风机接口。** G1 按各厂商配置提供工业协议服务。DCEMS 标准模板统一使用 Modbus TCP。下表为外部变量绑定要求，厂商点名不得扩散至通用处理逻辑。

| 输入组 | 厂商目的变量或对象 | 验证重点 |
|---|---|---|
| 电网有功与无功 | `fp.emsGridDispatchAct`、`fp.emsGridDispatchReact` | 电网调度模式、kW 与 kvar、正负方向 |
| 集控有功与无功 | `fp.emsJkDispatchAct`、`fp.emsJkDispatchReact` | 集控模式与本地设定隔离 |
| PFR | `fp.emsIsFreMod`、`fp.emsFreDst`、`fp.emsDeltapValue` | 区分绝对目标和增量，验证零值与缺失 |
| PVR | `fp.freReactMod`、`fp.freReactDst` | 有符号场站无功绝对目标，单位 kvar，倍率 1、偏移 0。动作位和功能使能同时有效时参与无功分配 |
| INR | `fp.actInertiaMode`、`fp.actInertiaDst` | 标准配置按场站绝对目标和机组绝对目标传递，单位 kW，厂商输出系数 1 |
| 升压站及场站 | 升压站设备的 `powAct`、`powReact` 及已支持的场站测量 | 核实并网点来源、符号、线损边界，避免覆盖内部计算量 |
| 储能协调 | `fp.energyStorageEnableSingle` | 参与状态与计算所得可调量分离 |

公共区地址、设备身份和端口在发行模板中固定，扩缩风机不得漂移。每一绑定给出端点、单元、区、逻辑地址与线上偏移、类型、宽度、字序、倍率、时效、失效表现和访问方向。测量及上游目标只供 DCEMS 读取，设备写入只开放批准的命令点。按同一有效快照提供成组读取，跨请求混读必须可检测。过期或失联时不得将零值当作有效目标。

**厂商写入边界。** 保留风机 49 个轮询地址。派生配置的可写集合与 G1 命令映射一致。标准候选仅映射有功、无功设定，控制默认退出。隔离远方调试另映射启动、停机、惯量有功、惯量模式及无功闭锁状态写入。启动和停机为真值触发，惯量模式 1 投入、0 退出。厂商自动无功路径在满足条件时写 0 解除闭锁。复位线圈为保留地址，变化率为只读参数（kW/min），两者均不转发。通用写入口不能证明算法使用了该命令。实际执行必须独立核对设定反馈和量测。

**原生接入验证。** 对实际交付包先验证 Edge 采集能把 G1 读值送到场站算法实际使用的对象。一次调频设备的动作位不代表目标已绑定。分别核实工业读值、内部选源、厂商计算、真实下发及独立反馈。若目标对象不可绑定，明确列出不支持的变量和原因，禁止以 Web 写入、直接改库、填充缓存或未验证的地址代替。其他设备继续验证。

**Core 及工业 Server 边界：**冻结《最新版《Core 软件设计》》规定工业协议客户端驱动、Session/ProtocolPort、映射、原生 I/O 安全关闭及三协议客户端选型（`pyads`、`pymodbus`、`hat-drivers`）。Gateway **Server** 的库与实现边界固定在 §8.5.1：Modbus TCP 使用 `pymodbus.server.ModbusTcpServer`，IEC104 使用 `hat.drivers.iec104`；ADS 现有受限自研 Server 不等于完整工业协议库，必须独立 TwinCAT/ADS 互操作验收后才能公布对应能力。不得直接将上述 Core 客户端对象包装成 Server。Gateway Application 只依赖协议 Server Port，具体 Server、线程和关闭资源由 Infrastructure/Assembly 所有。



Gateway 实现 CommonService 九项 RPC 和 IndustrialGatewayService 十项 RPC。工业写入的协议响应、Commander 命令受理和设备实际执行分别记录，不能相互替代。

## 7.1 接口分类与责任

<p class="table-caption">表 7-1 CommonService 入站全集</p>

| RPC | 请求 → 响应 | 本服务行为 |
|---|---|---|
| GetServiceInfo | `Empty` → `GetServiceInfoResponse` | 服务身份、版本、启动时间 |
| GetServiceStatus | `Empty` → `GetServiceStatusResponse` | 进程及 Server 健康状态 |
| GetCapabilities | `Empty` → `GetCapabilitiesResponse` | 仅报告真实已验收协议和功能 |
| GetMetrics | `GetMetricsRequest` → `GetMetricsResponse` | 已定义指标快照 |
| GetEvents | `GetEventsRequest` → `GetEventsResponse` | 运行事件查询 |
| Diagnose | `DiagnoseRequest` → `DiagnoseResponse` | 安全只读诊断 |
| GetConfig | `Empty` → `GetConfigResponse` | 查询实际生效的 Gateway 实例、协议和点位映射配置及全局 Hash；不返回候选配置 |
| ReloadConfig | `ReloadConfigRequest` → `ReloadConfigResponse` | 校验新配置，安全切换监听及映射；失败保持旧配置，无法热切换时返回 `RELOAD_RESTART_REQUIRED` |
| Watch | `WatchRequest` → `stream WatchFrame` | 至少提供 `service.status` 强类型订阅；首帧为可信运行快照，后续变化推送，慢客户端有界缓冲和 Gap，不触发协议读写或控制提交 |

**Watch 运行订阅实现边界：**Gateway 实现 Common v1_9 的 `service.status` Topic，缺失/空 Filter 合法，非空错误 Filter、未知 Topic 或无权限明确拒绝；载荷为 `GetServiceStatusResponse`，每条订阅流的 `sequence` 自 1 严格递增（含 Gap），重启身份由 `runtime_instance_id` 单独区分，状态变化时推送且不承诺历史重放。订阅发布不得阻塞 Server I/O、Commander 转发或 Lease 管理；缓冲溢出产生可观测 Gap、资源释放与取消，具体帧契约由 Common 唯一定义。

## 7.2 专用接口契约

**专用接口目标设计：**以下 Protobuf 是 IndustrialGatewayService 的完整正式设计，规定 RPC、字段号、线类型及 `repeated`、`optional`、`oneof` 语义。业务合法域、权限、失败及副作用由第 1 章规则与本节字段表共同约束；不得以当前 `src/contracts` 实现反向决定正式契约。Common 公共消息只引用其唯一正式设计，不复制定义。后续实现须同步核对生成绑定、客户端、服务端与测试。

```protobuf
syntax = "proto3";
package windhub.gateway;
import "contracts/common.proto";
import "google/protobuf/timestamp.proto";
message ListGatewaysRequest {
  string filter = 1; uint32 page_size = 2; string page_token = 3;
}
message Gateway {
  string gateway_id = 1; string endpoint = 2; string mapping_summary = 3;
  string desired_state = 4; string actual_state = 5; string revision = 6;
  string last_error = 7;
}
message ListGatewaysResponse {
  repeated Gateway gateways = 1; string next_page_token = 2;
}
message GetGatewayResponse { Gateway gateway = 1; }
message ListVariablesRequest {
  string gateway_id = 1; string filter = 2; uint32 page_size = 3;
  string page_token = 4;
}
message Variable {
  string variable_id = 1; string name = 2; string data_type = 3;
  bool readable = 4; bool writable = 5;
  repeated windhub.common.AddressField address = 6;
}
message ListVariablesResponse {
  repeated Variable variables = 1; string next_page_token = 2;
}
message ReadVariablesRequest {
  string gateway_id = 1; repeated string variable_ids = 2;
}
message ReadVariablesResponse {
  string gateway_id = 1; repeated windhub.common.Sample values = 2;
}

// Updates Gateway-owned variable state without forwarding industrial commands.
// A failed item does not roll back independently valid variables.
message VariableUpdate {
  string variable_id = 1;
  windhub.common.ScalarValue value = 2;
}
message UpdateVariablesRequest {
  string gateway_id = 1;
  repeated VariableUpdate values = 2;
  // Required per-Generation fencing token, issued by ClaimTargets.
  string lease_token = 3;
}

// ACQUIRE atomically claims all named targets in one Gateway.
// RENEW and RELEASE require the original token and exact owner identity.
// Lease TTL is bounded server-side; a stale token never authorizes writes.
message ClaimTargetsRequest {
  string gateway_id = 1;
  string owner_id = 2;
  repeated string variable_ids = 3;
  string action = 4;
  string lease_token = 5;
  uint32 lease_ms = 6;
}
message ClaimTargetsResponse {
  bool accepted = 1;
  string lease_token = 2;
  string error_code = 3;
  string message = 4;
}
message VariableUpdateResult {
  string variable_id = 1;
  bool success = 2;
  string error_code = 3;
  string message = 4;
}
message UpdateVariablesResponse {
  repeated VariableUpdateResult results = 1;
}


// Commander-only execution path for simulation control.
// It never replaces Gateway UpdateVariables, which only updates Gateway-owned values.
message SimulationCommandRequest {
  string gateway_id = 1;
  string device_id = 2;
  string point_id = 3;
  windhub.common.ScalarValue value = 4;
  string request_id = 5;
  string expected_revision = 6;
  google.protobuf.Timestamp expires_at = 7;
}
message SimulationCommandResponse {
  string request_id = 1;
  bool accepted = 2;
  string execution_id = 3;
  string state = 4;
  string error_code = 5;
  string message = 6;
  uint64 effective_step = 7;
}
message SimulationExecutionQuery {
  string gateway_id = 1;
  string request_id = 2;
}

service IndustrialGatewayService {
  rpc ListGateways(ListGatewaysRequest) returns (ListGatewaysResponse);
  rpc GetGateway(windhub.common.ObjectId) returns (GetGatewayResponse);
  rpc StartGateway(windhub.common.OperationRequest) returns (windhub.common.OperationResult);
  rpc StopGateway(windhub.common.OperationRequest) returns (windhub.common.OperationResult);
  rpc ListVariables(ListVariablesRequest) returns (ListVariablesResponse);
  rpc ReadVariables(ReadVariablesRequest) returns (ReadVariablesResponse);
  rpc UpdateVariables(UpdateVariablesRequest) returns (UpdateVariablesResponse);
  rpc ClaimTargets(ClaimTargetsRequest) returns (ClaimTargetsResponse);
  rpc ExecuteSimulationCommand(SimulationCommandRequest) returns (SimulationCommandResponse);
  rpc GetSimulationExecutionResult(SimulationExecutionQuery) returns (SimulationCommandResponse);
}
```


<p class="table-caption">表 7-2 IndustrialGatewayService 入站全集</p>

| RPC | 请求 → 响应 | 关键语义 |
|---|---|---|
| ListGateways | `ListGatewaysRequest` → `ListGatewaysResponse` | 分页与实例过滤 |
| GetGateway | `ObjectId` → `GetGatewayResponse` | 设备绑定、监听、实际状态及版本 |
| StartGateway | `OperationRequest` → `OperationResult` | 实例启动；accepted 不等于最终运行成功 |
| StopGateway | `OperationRequest` → `OperationResult` | 实例停止；不停止服务进程 |
| ListVariables | `ListVariablesRequest` → `ListVariablesResponse` | 变量类型、可读写和 AddressField[] |
| ReadVariables | `ReadVariablesRequest` → `ReadVariablesResponse` | 当前值，Sample.value 可缺失；非 PLC 现场读 |
| UpdateVariables | `UpdateVariablesRequest` → `UpdateVariablesResponse` | `gateway_id` + `values[]` + `lease_token`；租约预检后逐项返回结果，非法租约整批拒绝 |
| **ClaimTargets** | `ClaimTargetsRequest` → `ClaimTargetsResponse` | `ACQUIRE`/`RENEW`/`RELEASE`，Gateway 作用域原子申领、多目标隔离、过期失效及防止旧令牌写入 |
| ExecuteSimulationCommand | `SimulationCommandRequest` → `SimulationCommandResponse` | 经受控令牌和身份校验，稳定 request_id 的模型控制执行 |
| GetSimulationExecutionResult | `SimulationExecutionQuery` → `SimulationCommandResponse` | 查询同一子命令是否 APPLIED，UNKNOWN 不冒充成功 |

正式更新消息：`VariableUpdate { variable_id, value: ScalarValue }`，不包含 `quality`、`sample_timestamp`、`expected_revision`；更新请求增加 `lease_token`；响应 `results[]` 不包含全局 `revision` 或 `gateway_id`。重复变量 ID 整批拒绝；合法租约覆盖时逐项更新，无权限/失效令牌不允许产生写入。

`ClaimTargetsRequest`：`gateway_id`、`owner_id`、`variable_ids[]`、`action`（`ACQUIRE`/`RENEW`/`RELEASE`）、`lease_token`、`lease_ms`。`ClaimTargetsResponse`：`accepted`、`lease_token`、`error_code`、`message`。同一 Gateway 的重叠目标租约互斥；获取全部成功或全部失败；TTL 1000～60000 ms；目标数上限 5000；重新配置及进程重启均使旧令牌失效。该租约保护只针对 Gateway 数据更新，**不是** Commander 命令幂等凭证。

### 7.2.1 Commander 出站控制与结果查询契约

`CommanderService` 的正式专属契约定义八项 RPC：`ListDevices`、`GetDevice`、`ListPoints` 可用于只读映射验证；`SubmitCommand` 用于一次控制提交；已获得 `command_id` 后才可用 `GetCommandResult` 查询结果。`SubmitCommandRequest` 必须携带 Gateway 转发器在每个真实工业客户端写事件发生时预先生成、绑定该事件的唯一 `request_id`，并填 `device_id`、`point_id`、`value`、`expires_at` 和 `expected_revision`；Commander 返回 `command_id`。响应丢失时 Gateway 可以用原 `request_id` 调用 `GetRequestResult` 查结果，但不得生成新 ID 自动重发，亦不得根据 NOT_FOUND 假定未执行。

### 7.2.2 专用 RPC 消息字段与枚举完整基线

本节规范专用 Proto 的全量字段号、类型及枚举值，保留 repeated、optional、oneof 语义；公共消息以 Common v1_9 为唯一权威，字段修改必须同步检查所有调用方和测试。

<p class="table-caption">表 7-3 专用 RPC 消息字段与枚举完整基线（RPC、请求）</p>

| RPC | 请求 | 返回 |
|---|---|---|
| `ListGateways` | `ListGatewaysRequest` | `ListGatewaysResponse` |
| `GetGateway` | `windhub.common.ObjectId` | `GetGatewayResponse` |
| `StartGateway` | `windhub.common.OperationRequest` | `windhub.common.OperationResult` |
| `StopGateway` | `windhub.common.OperationRequest` | `windhub.common.OperationResult` |
| `ListVariables` | `ListVariablesRequest` | `ListVariablesResponse` |
| `ReadVariables` | `ReadVariablesRequest` | `ReadVariablesResponse` |
| `UpdateVariables` | `UpdateVariablesRequest` | `UpdateVariablesResponse` |
| `ClaimTargets` | `ClaimTargetsRequest` | `ClaimTargetsResponse` |
| `ExecuteSimulationCommand` | `SimulationCommandRequest` | `SimulationCommandResponse` |
| `GetSimulationExecutionResult` | `SimulationExecutionQuery` | `SimulationCommandResponse` |

<p class="table-caption">表 7-4 专用消息全量字段编号与 Wire 类型（与本章 Protobuf 代码一致）</p>

| 消息 | 字段号、类型及名称 |
|---|---|
| `ListGatewaysRequest` | `1: string filter`；`2: uint32 page_size`；`3: string page_token` |
| `Gateway` | `1: string gateway_id`；`2: string endpoint`；`3: string mapping_summary`；`4: string desired_state`；`5: string actual_state`；`6: string revision`；`7: string last_error` |
| `ListGatewaysResponse` | `1: repeated Gateway gateways`；`2: string next_page_token` |
| `GetGatewayResponse` | `1: Gateway gateway` |
| `ListVariablesRequest` | `1: string gateway_id`；`2: string filter`；`3: uint32 page_size`；`4: string page_token` |
| `Variable` | `1: string variable_id`；`2: string name`；`3: string data_type`；`4: bool readable`；`5: bool writable`；`6: repeated windhub.common.AddressField address` |
| `ListVariablesResponse` | `1: repeated Variable variables`；`2: string next_page_token` |
| `ReadVariablesRequest` | `1: string gateway_id`；`2: repeated string variable_ids` |
| `ReadVariablesResponse` | `1: string gateway_id`；`2: repeated windhub.common.Sample values` |
| `VariableUpdate` | `1: string variable_id`；`2: windhub.common.ScalarValue value` |
| `UpdateVariablesRequest` | `1: string gateway_id`；`2: repeated VariableUpdate values`；`3: string lease_token` |
| `ClaimTargetsRequest` | `1: string gateway_id`；`2: string owner_id`；`3: repeated string variable_ids`；`4: string action`；`5: string lease_token`；`6: uint32 lease_ms` |
| `ClaimTargetsResponse` | `1: bool accepted`；`2: string lease_token`；`3: string error_code`；`4: string message` |
| `VariableUpdateResult` | `1: string variable_id`；`2: bool success`；`3: string error_code`；`4: string message` |
| `UpdateVariablesResponse` | `1: repeated VariableUpdateResult results` |
| `SimulationCommandRequest` | `1: string gateway_id`；`2: string device_id`；`3: string point_id`；`4: windhub.common.ScalarValue value`；`5: string request_id`；`6: string expected_revision`；`7: google.protobuf.Timestamp expires_at` |
| `SimulationCommandResponse` | `1: string request_id`；`2: bool accepted`；`3: string execution_id`；`4: string state`；`5: string error_code`；`6: string message`；`7: uint64 effective_step` |
| `SimulationExecutionQuery` | `1: string gateway_id`；`2: string request_id` |

<p class="table-caption">表 7-5 专用 RPC 消息字段与枚举完整基线（枚举、数值映射）</p>

| 枚举 | 数值映射 |
|---|---|
| 无专用 Proto enum | 状态和操作取值采用当前字段声明的 string/标量类型；封闭合法值与非法输入处理遵守本章业务规则，不推定不存在的数值枚举 |



### 7.2.3 专用 RPC 全字段约束与副作用

本表覆盖专用 Protobuf 全部 18 个 Message、65 个字段；共享的 `ObjectId`、`OperationRequest`、`ScalarValue`、`Sample` 等仅引用 Common v1_9。所有非 optional proto3 标量不具备显式 presence，不能仅用默认零值宣称某业务条件满足。

<p class="table-caption">表 7-6 Gateway 目标字段合法域、单位及错误副作用（65 项）</p>

| 消息.字段（编号） | Proto 类型 | 单位 | 合法值和业务判定 | 失败、副作用与验收 |
|---|---|---|---|---|
| `ListGatewaysRequest.filter` (1) | `string` | — | 只允许已定义字段白名单；空串可表示当前可见全集 | 请求非法 INVALID_ARGUMENT/权限错误 PERMISSION_DENIED，拒绝无副作用 |
| `ListGatewaysRequest.page_size` (2) | `uint32` | 条 | 0 使用默认分页，非零不超过配置上限 | 请求非法 INVALID_ARGUMENT/权限错误 PERMISSION_DENIED，拒绝无副作用 |
| `ListGatewaysRequest.page_token` (3) | `string` | — | 只接受与过滤、调用者及查询快照一致的不透明游标 | 请求非法 INVALID_ARGUMENT/权限错误 PERMISSION_DENIED，拒绝无副作用 |
| `Gateway.gateway_id` (1) | `string` | — | 非空，属于当前运行实例和授权可见的网关 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Gateway.endpoint` (2) | `string` | — | 当前真实 Server 监听/配置地址，非连通性证据 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Gateway.mapping_summary` (3) | `string` | — | 源于当前生效映射摘要，不泄露凭据 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Gateway.desired_state` (4) | `string` | — | 配置和管理请求的期望状态，与实际状态严格分离 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Gateway.actual_state` (5) | `string` | — | 真实 Server 运行/资源状态，不等于受理 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Gateway.revision` (6) | `string` | — | Gateway 业务对象并发版本，不是 Configuration 全局 Hash | 返回必须来自真实状态；不可把默认值当已执行 |
| `Gateway.last_error` (7) | `string` | — | 最后实际故障，成功时允许空文本 | 返回必须来自真实状态；不可把默认值当已执行 |
| `ListGatewaysResponse.gateways` (1) | `repeated Gateway` | — | 只返回当前权限范围内真实存在的 Gateway；零元素仅在此消息业务允许空列表时合法 | 返回必须来自真实状态；不可把默认值当已执行 |
| `ListGatewaysResponse.next_page_token` (2) | `string` | — | 空表示结束，否则绑定原请求和权限范围 | 返回必须来自真实状态；不可把默认值当已执行 |
| `GetGatewayResponse.gateway` (1) | `Gateway` | — | 必须匹配请求对象，不存在时 NOT_FOUND | 返回必须来自真实状态；不可把默认值当已执行 |
| `ListVariablesRequest.gateway_id` (1) | `string` | — | 非空，属于当前运行实例和授权可见的网关 | 请求非法 INVALID_ARGUMENT/权限错误 PERMISSION_DENIED，拒绝无副作用 |
| `ListVariablesRequest.filter` (2) | `string` | — | 只允许已定义字段白名单；空串可表示当前可见全集 | 请求非法 INVALID_ARGUMENT/权限错误 PERMISSION_DENIED，拒绝无副作用 |
| `ListVariablesRequest.page_size` (3) | `uint32` | 条 | 0 使用默认分页，非零不超过配置上限 | 请求非法 INVALID_ARGUMENT/权限错误 PERMISSION_DENIED，拒绝无副作用 |
| `ListVariablesRequest.page_token` (4) | `string` | — | 只接受与过滤、调用者及查询快照一致的不透明游标 | 请求非法 INVALID_ARGUMENT/权限错误 PERMISSION_DENIED，拒绝无副作用 |
| `Variable.variable_id` (1) | `string` | — | 该 Gateway 当前映射中的唯一变量身份 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Variable.name` (2) | `string` | — | 当前点表可公开变量名 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Variable.data_type` (3) | `string` | — | 必须属于已注册的类型并匹配 ScalarValue 分支 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Variable.readable` (4) | `bool` | — | 映射中的真实可读能力，false 禁止读取；proto3 未显式 optional 时不支持 presence 判断 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Variable.writable` (5) | `bool` | — | 由变量分区及权限决定，不可据此绕过 Commander；proto3 未显式 optional 时不支持 presence 判断 | 返回必须来自真实状态；不可把默认值当已执行 |
| `Variable.address` (6) | `repeated windhub.common.AddressField` | — | 只公开可授权的原生地址字段和数据类型；零元素仅在此消息业务允许空列表时合法 | 返回必须来自真实状态；不可把默认值当已执行 |
| `ListVariablesResponse.variables` (1) | `repeated Variable` | — | 只返回当前生效点表的变量目录；零元素仅在此消息业务允许空列表时合法 | 返回必须来自真实状态；不可把默认值当已执行 |
| `ListVariablesResponse.next_page_token` (2) | `string` | — | 空表示结束，否则绑定原请求和权限范围 | 返回必须来自真实状态；不可把默认值当已执行 |
| `ReadVariablesRequest.gateway_id` (1) | `string` | — | 非空，属于当前运行实例和授权可见的网关 | 请求非法 INVALID_ARGUMENT/权限错误 PERMISSION_DENIED，拒绝无副作用 |
| `ReadVariablesRequest.variable_ids` (2) | `repeated string` | — | 空列表按当前活动点表读取全部已配置变量；非空按请求原顺序读取，重复点保留对应位置。不存在的点以同位置 Common.Sample 的 BAD/NOT_FOUND 表达，不能丢项；返回量必须有资源上限。 | 未授权请求 PERMISSION_DENIED；单点缺失不应令其他合法点丢失；查询不修改现场或 Store |
| `ReadVariablesResponse.gateway_id` (1) | `string` | — | 非空，属于当前运行实例和授权可见的网关 | 返回必须来自真实状态；不可把默认值当已执行 |
| `ReadVariablesResponse.values` (2) | `repeated windhub.common.Sample` | — | 只读取 Gateway Store 当前真实值，Common.Sample 的 value 可缺失，质量与时标不能伪造；不是现场 PLC 主动读；零元素仅在此消息业务允许空列表时合法 | 返回必须来自真实状态；不可把默认值当已执行 |
| `VariableUpdate.variable_id` (1) | `string` | — | 该 Gateway 当前映射中的唯一变量身份 | 返回必须来自真实状态；不可把默认值当已执行 |
| `VariableUpdate.value` (2) | `windhub.common.ScalarValue` | — | ScalarValue.oneof 必须设置且与目标变量配置类型一致 | 返回必须来自真实状态；不可把默认值当已执行 |
| `UpdateVariablesRequest.gateway_id` (1) | `string` | — | 非空，属于当前运行实例和授权可见的网关 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `UpdateVariablesRequest.values` (2) | `repeated VariableUpdate` | — | 允许空数组：已验证调用身份与 Gateway 后返回空 `results`，不需要目标租约且不产生写事件；非空时不得重复变量 ID，先校验全部目标租约授权，重复目标或非法租约整批拒绝；授权通过后逐项处理值错误 | 认证、Gateway 身份、令牌或重复目标校验失败拒绝且不修改 Store；非空且获有效租约后按项报告成功或失败 |
| `UpdateVariablesRequest.lease_token` (3) | `string` | — | 必须绑定当前 owner/Gateway/目标集合且尚未过期；RENEW/RELEASE 用原令牌 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsRequest.gateway_id` (1) | `string` | — | 非空，属于当前运行实例和授权可见的网关 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsRequest.owner_id` (2) | `string` | — | 非空且绑定可信调用方身份与对应 Generation | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsRequest.variable_ids` (3) | `repeated string` | — | 非空、不得重复、数量不超过 5000，全部必须属于本 Gateway 可申领目标；零元素仅在此消息业务允许空列表时合法 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsRequest.action` (4) | `string` | — | 仅允许 ACQUIRE、RENEW、RELEASE；整集合原子裁决 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsRequest.lease_token` (5) | `string` | — | 必须绑定当前 owner/Gateway/目标集合且尚未过期；RENEW/RELEASE 用原令牌 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsRequest.lease_ms` (6) | `uint32` | ms | 毫秒，1,000～60,000，租约续订不得替换 Owner 身份 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsResponse.accepted` (1) | `bool` | — | 仅表示本层受理，不代表现场设备执行或模型步 APPLIED；proto3 未显式 optional 时不支持 presence 判断 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsResponse.lease_token` (2) | `string` | — | 必须绑定当前 owner/Gateway/目标集合且尚未过期；RENEW/RELEASE 用原令牌 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsResponse.error_code` (3) | `string` | — | 明确可观察的业务错误码，不能作为成功的替代信号 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `ClaimTargetsResponse.message` (4) | `string` | — | 诊断文本不得泄漏凭据、Token 和私有路径 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `VariableUpdateResult.variable_id` (1) | `string` | — | 该 Gateway 当前映射中的唯一变量身份 | 返回必须来自真实状态；不可把默认值当已执行 |
| `VariableUpdateResult.success` (2) | `bool` | — | 仅代表对应变量 Gateway Store 更新结果，不代表控制完成；proto3 未显式 optional 时不支持 presence 判断 | 返回必须来自真实状态；不可把默认值当已执行 |
| `VariableUpdateResult.error_code` (3) | `string` | — | 明确可观察的业务错误码，不能作为成功的替代信号 | 返回必须来自真实状态；不可把默认值当已执行 |
| `VariableUpdateResult.message` (4) | `string` | — | 诊断文本不得泄漏凭据、Token 和私有路径 | 返回必须来自真实状态；不可把默认值当已执行 |
| `UpdateVariablesResponse.results` (1) | `repeated VariableUpdateResult` | — | 逐项关联原请求，合法租约下允许部分项失败；非法租约或重复点整批拒绝；零元素仅在此消息业务允许空列表时合法 | 令牌/身份/重复目标非法时整批拒绝、不更新 Store；合法租约后的单项失败逐项报告 |
| `SimulationCommandRequest.gateway_id` (1) | `string` | — | 非空，属于当前运行实例和授权可见的网关 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandRequest.device_id` (2) | `string` | — | 必须引用已绑定且经 Commander 授权的真实设备 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandRequest.point_id` (3) | `string` | — | 必须属于对应设备可写控制映射，测量点不得转发控制 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandRequest.value` (4) | `windhub.common.ScalarValue` | — | 必须设置有效 ScalarValue 分支，并匹配 Commander 点类型、单位和约束 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandRequest.request_id` (5) | `string` | — | 与一次真实工业写事件稳定绑定，重查不得生成新标识 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandRequest.expected_revision` (6) | `string` | — | 业务控制对象 CAS 修订，不等于配置 Hash | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandRequest.expires_at` (7) | `google.protobuf.Timestamp` | UTC | 绝对 UTC 过期时间；过期/缺失拒绝 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandResponse.request_id` (1) | `string` | — | 与一次真实工业写事件稳定绑定，重查不得生成新标识 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandResponse.accepted` (2) | `bool` | — | 仅表示本层受理，不代表现场设备执行或模型步 APPLIED；proto3 未显式 optional 时不支持 presence 判断 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandResponse.execution_id` (3) | `string` | — | 仅真实接受并分配执行身份时返回，不能伪造 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandResponse.state` (4) | `string` | — | 与执行证据关联，不允许以 accepted 或网络返回判定 APPLIED | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandResponse.error_code` (5) | `string` | — | 明确可观察的业务错误码，不能作为成功的替代信号 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandResponse.message` (6) | `string` | — | 诊断文本不得泄漏凭据、Token 和私有路径 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationCommandResponse.effective_step` (7) | `uint64` | 模型步 | 仅 DG 模型确实生效的步号；默认零不得宣称完成 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationExecutionQuery.gateway_id` (1) | `string` | — | 非空，属于当前运行实例和授权可见的网关 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |
| `SimulationExecutionQuery.request_id` (2) | `string` | — | 与一次真实工业写事件稳定绑定，重查不得生成新标识 | 拒绝与 UNKNOWN 必须保持真实执行状态；不得盲重发或伪造 APPLIED |

## 7.3 公共接口实现和错误映射

Gateway 的 Common 九项方法只引用 Common v1_9 线协议字段；本节规定 Gateway 自身的实际数据来源与错误口径，且 G1/G2 不得为兼容便利而返回未经实现的功能。

<p class="table-caption">表 7-7 Gateway Common RPC 的数据来源、边界及错误映射</p>

| 公共 RPC | Gateway 实际数据来源 | 有效性和状态规则 | 错误及副作用 |
|---|---|---|---|
| `GetServiceInfo` | 当前 Gateway 服务进程、角色 G1/G2、版本、启动时间、runtime_instance_id | 进程与网关业务对象身份分离，重启实际实例身份变化 | 不读取 PLC 作为服务身份，不伪造其他网关身份 |
| `GetServiceStatus` | 真实监听 Server、会话、依赖 Commander/Configuration、已应用 DTO 与全局 Hash | 进程健康和工业 Server 读写可用性分开报告；WAIT_CONFIG 时不能 READY | 配置失败保留旧已生效 Hash，故障依赖真实报告 |
| `GetCapabilities` | 实际已注册 Common/专用 RPC、协议 Server 适配器和 G1/G2 能力 | Client 协议驱动的能力不可冒充 Server 支持 | 不支持的 ADS/Modbus/IEC104 类型和 RPC 不宣称支持 |
| `GetMetrics` | 真实租约数量、有效变量数、Server I/O、写事件、Commander 受理/失败/UNKNOWN、订阅与队列计数 | 按 scope/window_ms 返回含单位与采样时间的真实 Metric；无数据省略 | 非法窗口拒绝；不为满足查询增加业务读取/控制 |
| `GetEvents` | 生命周期、配置切换、Lease 冲突/过期、映射错误、协议 Server 故障、Commander 结果等事件 | 按权限、时间、过滤、分页返回实际记录；不宣称跨重启永久完整 | 敏感令牌、现场地址和凭据脱敏，查询无副作用 |
| `Diagnose` | 本机网络监听、协议 Server、映射、Configuration/Commander 依赖和真实资源状态 | 返回检查阶段与证据；未执行阶段 UNKNOWN | 诊断不可模拟工业控制写入、创建目标租约或复位隔离 |
| `GetConfig` | 最后安全生效的 GatewayRuntimeConfig 类型化 DTO、活动全局 Hash 和生效时间 | 不返回候选/异常配置，不返回 Lease token 和私有凭据 | 未有安全生效配置 FAILED_PRECONDITION，脱敏输出 |
| `ReloadConfig` | Configuration 同事务返回 SERVICE_GATEWAY 对应 DTO 与全局 Hash；安全检查/资源准备 | 四态 UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED，只有安全切换后更新活动 Hash | 权限不足拒绝；旧 Server/I-O 不安全时保持旧 DTO/Hash |
| `Watch` | 只读 service.status 的首帧与状态变化，帧含实例、序号、时间与生效 Hash | 强类型 GetServiceStatusResponse；有界队列，慢客户端 Gap/取消释放 | Topic/Filter 无效和权限不足拒绝；不读现场、不控制、不重建 Server |

统一错误类别：INVALID_ARGUMENT（参数、重复目标）、NOT_FOUND（实体）、PERMISSION_DENIED（身份/权限）、FAILED_PRECONDITION（状态/Lease/未准备）、ABORTED（业务修订或冲突）、RESOURCE_EXHAUSTED（队列/订阅容量）、UNAVAILABLE（实际依赖不可达）。请求已可能下发但结果不明时保留 UNKNOWN，不用 UNAVAILABLE 推断现场未执行。


九项公共 RPC 以 Common v1_9 唯一消息定义为准；Gateway 独立实现其权限、对象解析与真实状态。GetConfig 仅返回最后生效的 `GatewayRuntimeConfig`/全局 Hash；ReloadConfig 只接受同事务 DTO+Hash，UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED 四态，失败保留旧资源。Watch 的 service.status 首帧为可信快照，后续变化时产生新帧，背压可上报 Gap，不读取现场协议或进行控制。



### 7.3.1 错误与身份

对象缺失、参数错误、权限不足、配置版本冲突、状态不允许等分别使用适用的 gRPC Status。`UpdateVariables` 的单项业务失败使用 `results[]` 而非把整批回滚；请求级认证失败或 Gateway 不存在可直接返回 gRPC 错误。`GetMetricsResponse` 仅有 `Metric[]`，`Metric` 字段为 name/value/unit/window_ms/sampled_at；正式 Common Proto 不定义每条 Metric 独立的 `unavailable` 字段。缺失指标应省略或通过 `GetEvents`/状态说明，不能发明 wire 字段。工业协议 ACK 不代表 Commander 命令提交或 PLC 完成。

Commander 入站业务拒绝的 Forwarder 终态须按第 8.3 节分类：只有具有执行前拒绝证据的状态码才是 `REJECTED`；RPC 传输或执行结果不明时为 `UNKNOWN`。此拒绝码与 UNKNOWN 分类规则须由明确拒绝、发送后断联、迟到确认等正反场景分别验证，不得以旧执行结论代替实际验收。



## 7.4 关键接口时序

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    actor C as 授权客户端
    participant G as Gateway gRPC
    participant F as Configuration
    participant R as Gateway Runtime
    participant S as Protocol Server
    participant M as Commander
    C->>G: Common.ReloadConfig
    G->>F: GetServiceRuntimeConfig(SERVICE_GATEWAY, service_id)
    F-->>G: GatewayRuntimeConfig + config_hash
    G->>R: 校验完整候选、Lease 与受影响监听
    alt 旧回调或 Server 不可安全收敛
       R-->>G: 旧 DTO/Hash 不变
       G-->>C: RESTART_REQUIRED/FAILED + 旧 Hash
    else 全量安全准备成功
       R->>S: 阻止冲突新事件，关闭/更新受影响 Server
       S-->>R: 资源终结
       R->>R: 原子切换活动快照和 Hash
       G-->>C: APPLIED
    end
    Note over S,M: 另一路真实客户端协议写事件只可被捕获并一次交付 Commander，不属于 Reload 的自动动作
```

<p class="figure-caption">图 7-1 Gateway 公共配置和协议 Server 资源安全生效时序</p>

## 7.5 RPC 生成对象的唯一持有边界（规范性）

所有 generated `*_pb2`、`*_pb2_grpc` 的运行时引用只允许出现在 `infrastructure/grpc/` 及既有 Contracts 生成目录；不得由 `assembly`、`runtime`、`config/snapshots`、`variable_leases`、`observability` 或 `commander/forwarder` 直接持有。内部边界使用不可变或受控的普通 Python 对象，gRPC adapter 对照冻结 本设计第 7 章与正式 Proto 负责双向字段映射。

- `ClaimTargets`：Gateway Runtime 使用 `ClaimRequest/ClaimResult`，Grpc Service 将其转换为冻结的 Request/Response；每个字段含义及拒绝码保持不变。
- `UpdateVariables`：仍先在 Gateway 租约层整批验证 token，再逐变量返回结果，不绕过授权和保护。
- 运行配置由 Configuration.GetServiceRuntimeConfig 获取，目标 CommonService.ReloadConfig 执行安全生效；CommonService.GetConfig 返回最后成功生效的类型化配置，GetServiceStatus 报告相同的全局 config_hash；不提供旧配置快照与发布接口。
- `GetMetrics/GetEvents`：采集器保留普通计量及事件数据；Common gRPC adapter 将时间戳、单位、分页以及空快照映射为原 Proto，不能因重构改变九指标含义或事件排序。
- `Diagnose`：仅作 RPC 响应装配的诊断适配器直接放在 `infrastructure/grpc/diagnostics.py`，不执行现场写入。
- 转发器：同目标 FIFO 队列/事件状态机与 Commander gRPC 客户端分离，`CommanderRpcClient` 独占 Proto 编码、通道和 Stub。转发器保留失败语义分类与 UNKNOWN 禁止盲重试。

**验收要求**：执行 `tests/core/architecture/test_rpc_boundary.py`，所有跨越 Domain/Application/Infrastructure/Contracts 依赖方向的越界点必须清零，不得增加白名单、忽略规则或保留旧模块别名；真实 Gateway gRPC 请求/响应必须做字节字段与业务语义回归，并复测全部全部工业协议 Server、Diagnose、Metrics、配置快照与并发转发验收工况。内部数据对象变动引起的测试 Fixture/直接调用变化应由测试侧据此调整，但不允许放宽正式 RPC 的断言。

## 7.6 同目标捕获顺序与并行执行边界（规范性）

Gateway 在 `capture()` 将事件放入全局有界队列后，以该队列的**实际出队顺序**为基准；多个转发 worker 必须在任何异步等待前，为 `(device_id,point_id)` 记录前驱事件。后继同目标事件仅能在前驱完成提交判定后进入 Commander 提交，不能依靠互斥锁竞争顺序冒充 FIFO。不同目标仍允许并行。事件捕获顺序不等于多个并发 TCP 客户端在测试代码中的创建顺序；验收应按捕获记录关联 event_id 和 Commander's 实际受理记录，保留同目标在途≤1、无重复提交及不同 command_id 的断言。取消等待前驱的 worker 不得取消前驱自身的完成凭证。超时、断开与 UNKNOWN 不得盲重提。

## 7.7 冻结基础契约核对（规范性）

本设计第 7.2 节定义的十项专用 RPC 与正式 Common 九项公共 RPC 共同构成目标接口；后续实现必须以正式契约对照生成 Stub、服务端注册、所有调用方和独立测试，不得因源码已有范围而缩减接口设计。ClaimTargets 字段为 gateway_id、owner_id、variable_ids、action、lease_token、lease_ms；UpdateVariables 字段为 gateway_id、values、lease_token，结果逐变量表示 success/error_code/message。不得自行添加质量、时间戳或批序号字段。

**数据注入路径**：Data Generator 获取完整目标集合的有效租约后使用 UpdateVariables 更新 Gateway 内部变量；租约预检失败整批零修改，之后值校验允许逐点部分成功。不同 Gateway 无跨服务事务，UpdateVariables 绝不触发 Commander。

**工业客户端写入路径**：协议 Server 以请求级写事件为准，而非变量值变化；同值重复写必须保留不同事件。IEC104 Select 阶段不转发，仅有效 Execute 阶段允许提交。Gateway 对每个请求生成且保存独立 request_id，使用 Commander SubmitCommand 和 GetRequestResult，未知受理不得以新 ID 重发。协议 ACK、Commander 接受、实际设备完成是三类不同证据；仅支持写后回调或无法区分事件来源的协议库不得声称具备写前拒绝或可靠控制确认。Core 协议 Client Driver 不代替此处的协议 Server。

**配置及测试**：Service 通过 Configuration 当前 RuntimeConfig 获取设备、Task、协议点表和网关变量空间，Reload 后受影响租约按实际授权重验。完整 E2E 测试覆盖真实协议客户端同值重复写、IEC104 Select/Execute、租约失效、错误身份拒绝、逐点部分失败、UpdateVariables 不转发 Commander，以及 UNKNOWN 与协议 ACK 的差异。


## 7.8 正式接口契约与职责边界

Gateway 提供 ReadVariables/UpdateVariables、ClaimTargets 等受控变量接口和工业执行/查询接口，按实际正式 Proto 保持角色分离；管理 Info/Status 与业务操作 gRPC 通过可信 bridge，不对外暴露通用配置 CRUD。

通用 RPC 的冻结设计为 Common.GetServiceInfo、GetServiceStatus、GetCapabilities、GetMetrics、GetEvents、Diagnose、GetConfig、ReloadConfig、Watch，均由 CommonService 提供；Configuration 的查询/CRUD 入口独立，不得把资源配置维护并入业务服务。不定义独立 ServiceConfigControl，所有配置读/热更公共接口仅归 CommonService。

## 7.9 字段语义与控制执行边界

<p class="table-caption">表 7-8 字段语义与控制执行边界（RPC / 核心字段、类型/单位）</p>

| RPC / 核心字段 | 类型/单位 | 规则及目标来源 | 失败、副作用 |
|---|---|---|---|
| `UpdateVariables.gateway_id` / `values[]` | string / repeated typed values | 当前网关、合法变量与点表映射 | 重复变量整批拒绝；其他项按正式逐项部分成功语义反馈 |
| `UpdateVariables.lease_token` | string | 当前 Owner/变量空间的有效令牌 | 无效时不得更新，租约非跨变量事务 |
| `ClaimTargets.owner_id` / `lease_ms` | string / uint32 ms | 受权限约束的控制目标与时效 | 过期、冲突拒绝 |
| `ExecuteSimulationCommand.request_id` | string | 关联 Commander 和 DG 真实执行请求 | accepted 不表示物理反馈达标 |
| 工业协议写事件 | 地址、值、来源及映射修订 | IEC104 Select 不等于 Execute，Modbus 多点逐点捕获 | 协议 ACK ≠ Commander APPLIED，UNKNOWN 不自动重发 |

其余正式 Proto 字段号和数据类型见 §7.2.2；公共 RPC 仅遵守冻结 Common v1_9 的唯一字段规范。

# 8. 专题技术设计

技术专题分别定义变量单一权威、协议事件映射、转发与失效及数据生效；对外消息格式由第 7 章唯一规范。

## 8.1 单一字段权威

Gateway 管理的当前字段存储是协议适配器的统一数据来源；gRPC 更新不要求 Server 运行，Protocol Server 启动时装载最新内存值；Server 库自有数据区若无法共享，则必须在每个已成功字段更新后同步到库的数据存储接口。**同一个变量的完整解码值不可撕裂；不同变量没有批量事务保证。** 租约授权在逐项写入前按整批预检，预检失败不允许任何字段更新；租约本身不提供跨变量原子提交。


## 8.2 写入事件及映射语义

实际工业协议客户端的每次合法写请求都作为独立事件；同值重复写不合并。gRPC 注入不是工业协议写事件。映射仅限当前 Server 对应设备，捕获时固定映射修订版本。无映射写入完全交给协议库处理。Modbus FC15/FC16 的一次合法请求如跨越多个映射控制点，**按各点独立更新及转发**：每个被映射点捕获一个事件并尝试一次 Commander 提交，不提供这些控制点之间的原子性，也不保证 Commander 全部受理。不得将 FC15/FC16 的协议响应解释为现场多命令原子成功。IEC 104 Select 不得作为实际 Execute 控制重复下发；协议细节见第 10 章。


**关键协议/部署约束：**

每个 task_gateway.id 唯一标识一项工业协议 Server 监听任务，和 serv_gateway、inst_device 关联。Service/Task/Device 必须同 Farm。管理 gRPC 经 bridge，工业监听绑定其所属 macvlan 的真实 IP/port；不得将网桥上的 gRPC 接口误当工业设备协议服务。

测量 UpdateVariables 必须在合法目标空间中进行，不能因为写入测量空间就触发控制。控制写需要正确协议功能码/对象地址/质量/单位并经 Commander 授权；源变量空间、Sink 输出变量空间和控制映射明确隔离，防止工业输出被源 Collector 回读为新源。Modbus Server 是被动读写端，主动输出需由匹配 Client 执行；对两个 Server 互连不得模拟成主动写入。Gateway1→DCEMS 的外部角色以真实工业配置为准，且 G1 厂站控制与 G2 现场设备的角色边界不可互换，不能仅凭“G1”名字推定协议方向。


## 8.3 转发与失效边界

控制转发使用有界进程内队列向 Commander 尽力交付，不设置持久化事件日志或恢复调度器。队列拥塞、ACK 后进程崩溃、Commander 失联都可能导致已经协议 ACK 的写入没有变成真实控制。已经发出但未收到权威结果的提交为 UNKNOWN，禁止盲目重试；由 Commander 明确在执行前拒绝（`INVALID_ARGUMENT`、`PERMISSION_DENIED`、`UNAUTHENTICATED`、`FAILED_PRECONDITION`、`NOT_FOUND`、`OUT_OF_RANGE`、`UNIMPLEMENTED`）为 REJECTED。`UNAVAILABLE`、`DEADLINE_EXCEEDED`、`CANCELLED`、`INTERNAL`、`ABORTED`、`RESOURCE_EXHAUSTED` 不足以证明未执行，仍为 UNKNOWN。明确拒绝使该设备修订号缓存失效；UNKNOWN 不失效缓存，不自动重试。事件转发记录仅供本进程诊断和指标，Commander 仍是现场命令结果与审计权威。**严禁将尽力交付描述为可靠一次或恰好一次控制。**


**关键协议/部署约束：**

DCEMS 控制写入 ACK 不代表 Data Generator 物理执行完成，必须通过 Commander 与正式执行任务获取 APPLIED/UNKNOWN 证据。Gateway2 的源协议 Task 绑定 device_field 工业 IP，Gateway1 的 DCEMS 输出/控制 Task 绑定 plant_control 工业 IP；两者均另有管理 Bridge IP。每个 Task 只能绑定与其角色对应的工业接口，不能把管理 Bridge 的监听地址当作外部设备端点。


## 8.4 数据模型与生效约束

一个 `server_id` 只能绑定一个实际 `device_id`，同一服务域一个设备不能绑定两个 Server；公共设备实例的连接 endpoint 与 Gateway Server 的 listen 分离。对当前协议库不能实现请求级事件、读写来源隔离或合法地址映射的实例，禁止声明对应的控制映射已受支持。未验证的行为必须在 `GetCapabilities` 和测试报告中明确列为未支持。


**关键协议/部署约束：**

serv_gateway、task_gateway、inst_device、PointTable/pt_point 协议扩展、Farm/Device Group 和配置连接地址；G2/G1 是实际 Service/Task 身份，其厂站控制侧/现场设备侧的逻辑角色是冻结约束；不得依配置名称任意交换。正式角色使用 `G1_SERVICE_ID`/`G2_SERVICE_ID`、Compose 工业网络及 Task→Service 映射联合判定；要求部署/CLI 在启动前拒绝角色交换、错误监听网段或共享 Service ID。Configuration schema 仅提供可核验外键与网络配置，不单独冗余保存角色，也不得声称仅 SQLite 就能核验现场网络。


## 8.5 工业 Server 外部适配与集成契约

### 8.5.1 工业协议 Server 适配能力

<p class="table-caption">表 8-1 工业协议 Server 适配能力</p>

| 协议 | 首版定位 | 必须验证的接口能力 | 不满足时的裁决 |
|---|---|---|---|
| Modbus TCP | **固定 Server 库：`pymodbus.server.ModbusTcpServer`**；目标 `DeviceModbusServer` 包装正式 Server API | 独立 TCP 客户端对 FC01～06、FC15/16、Unit/地址、重复同值写、PDU 分帧、请求级写回调及安全停止验证 | 库的 Client/Server API 应分别固定并独立验收；不能把 Core 的 `AsyncModbusTcpClient` 冒充 Server |
| IEC 104 | **固定 Server 库：`hat-drivers` 的 `hat.drivers.iec104`**；目标 `IEC104Binding` 与 Server 使用该库 | 独立 IEC104 Client 对 CA/IOA、测量质量、主动上送、Select/Execute 和控制响应时序验证 | 无真实回调与独立协议证据时，禁止声明控制转发已验收 |
| ADS | **固定采用受限自研 ADS/AMS Server Adapter（Core 的 `pyads` 仅 Client）；该 Adapter 不承诺完整 ADS Server 协议覆盖，未经独立互操作验收的写控制能力必须禁用**；Core `pyads` 仅为 Client | AMS 路由、设备/符号/句柄、Sum 读写、Notification、标准错误码及请求级控制写回调须对独立 TwinCAT/ADS Client 验证 | 未完成协议兼容与安全验证前，该能力标 `NOT_VERIFIED`/测试 `BLOCKED`，不得宣称已达到完整 ADS Server 互操作或通过生产门禁 |

这些是**适配器验收条件**，不是当前仓库已完成的能力声明。工业协议正常读写、报文解码、会话和标准 ACK 由协议库负责；Gateway 仅管理其生命周期、字段映射和写请求监听。

### 8.5.2 数据和控制地址映射

公共设备实例与型号/协议/点表模板提供设备身份和字段地址语义；Gateway 不创建第二份公共点表。Server 的监听地址与端口由 Configuration 的 `task_gateway.listen_host/listen_port` 给出，并受所属 Service、设备绑定及部署工业网络约束；Commander 目标 `device_id` 必须等于 Server 绑定的实际设备。字序、数据类型、多寄存器边界及地址范围按真实库验证。普通写入不产生 Commander 请求；开启控制映射需真实写请求回调能力证据。

### 8.5.3 资源及安全边界

每个 Server 的端口、协议对象、Task 与关闭顺序均有唯一所有者。故障恢复仅对期望运行的实例进行，旧监听安全释放前不复用冲突端口。协议库只提供 ACK 后通知时仍可尽力转发，但必须告知 ACK 与 Commander 提交不是一个事务。用户可选择仅启用数据 Server，不开启 Commander 转发。


### 8.5.4 故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

### 8.5.5 固定协议库的 API 与资源收敛

<p class="table-caption">表 8-2 Server 实现选型、关键 API 和请求级能力验证</p>

| 协议 | 固定技术入口与版本约束 | 生命周期与资源拥有者 | 必须验证的协议能力及失败裁决 |
|---|---|---|---|
| Modbus TCP | `pymodbus.server.ModbusTcpServer`，版本由仓库 `pyproject.toml` 的 `pymodbus ^3.6` 约束 | 每 Task 的 Infrastructure Server Adapter 创建协议 Context、监听器和连接；顺序执行启动、停止接入、关闭监听并核对原生回调收敛 | 独立 Client 检验 FC01～06、FC15/16、重复同值、请求级写事件与多寄存器不可撕裂性；若该库版本的受支持 API 无法捕获独立请求及来源，则该协议的控制转发必须关闭 |
| IEC104 | `hat.drivers.iec104`，版本由 `hat-drivers ^0.10.10` 约束 | Infrastructure 拥有监听、站点、连接及 ASDU 回调；停止先断新接入，再等待旧原生 I/O 完结或隔离 | 独立 Client 检验 CA/IOA、召唤/上送、质量和时间、Select/Execute；只有 Execute 可产生控制提交 |
| ADS | 受限自研 AMS/ADS Server Adapter；Core `pyads ^3.4` 是 Client 而不是 Server | Adapter 自己拥有 AMS 路由、符号空间、句柄、Notification 和原生结束边界 | 由 TwinCAT/独立 ADS Client 核验符号、Sum、Notification、错误码和写事件，未获证据前禁用控制映射与完整 ADS Server 能力声明 |

**Port 与关键调用路径：**Gateway Application 面向协议 Server Port 的 `start()`、`stop()`、`read_state()`、`subscribe_write_events()` 等职责调用；这些是本模块抽象方法，不是第三方库签名。Adapter 将固定库的公开监听/关闭及数据模型 API 包装为 Port；需要库内部 Hook 才能观察的请求级写回调，不可视为已经可用。不可从值变化推断一次工业写请求；每个真实写请求按当时的设备、PointTable、映射 Generation、地址和值和请求身份生成不可变事件，线程安全投递有界队列。若当前版本无法以公开接口实现完整捕获，应关闭控制映射，不能自行扩展没有验收的协议功能。未结束的原生回调即使 Future 已取消也必须隔离；具体库方法签名由正式依赖安装环境的集成测试验收。

## 8.6 安全、可观测性与运行指标

### 8.6.1 认证和授权

Gateway gRPC 通过受信身份认证和权限控制区分读、配置、数据注入、启停和诊断权限；工业协议侧依赖协议自身安全能力以及现场网络隔离。控制映射默认关闭，只有明确配置且协议回调能力通过验收才可开启。Gateway 不直接访问真实 PLC，不把诊断当作真实控制探针。

### 8.6.2 日志与事件

运行日志和 `GetEvents` 记录 Server 启停、配置应用、数据更新错误、控制转发受理/拒绝/UNKNOWN/过载及关联信息。事件记录为进程内运行证据，不取代 Commander 的持久化命令审计；Gateway 进程崩溃前未落盘的诊断或事件不承诺恢复，避免虚假审计保证。不得记录证书私钥、Token 等敏感凭据。

### 8.6.3 指标口径

UR-04 定义的指标为闭合集；窗口取 `serv_gateway.metrics_window_seconds`、采样间隔取 `serv_gateway.metrics_collect_interval_ms`，不定义第二套默认值，数值和窗口由 `Metric[]` 返回。计数器进程重启归零，窗口未形成或无样本时缺失指标不编造 0；P99 使用 3.8.3 定义的最近秩算法。Common 的 `GetMetrics` 正式消息不为每项指标定义独立的可用性标识，因此应省略缺乏足够观测证据的 Gauge，并在 `GetEvents` 或 `GetServiceStatus` 报告观测故障。转发拥塞单列为运行事件，不能用已确认受理数减去已捕获数猜测 Commander 执行成功。

**技术场景：运行指标（归属 UR-04）**

**基本信息与触发方式**

<p class="table-caption">表 8-3 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 监控客户端（查询）；周期采样器无外部请求方 |
| 触发方式（Trigger） | Periodic：按服务统计窗口更新；API：GetMetrics/GetEvents；State：状态/故障事件到达 |
| 输入（Input） | scope、window_ms、事件时间过滤及分页参数 |
| 反馈（Response） | Metric[]（名称、值、单位、窗口、采样时间）；Event[] 与分页信息 |
| 目标方（Destination） | 不适用（只读查询） |
| 业务输出（Output） | 不适用；指标在本服务内部滚动更新并供查询 |

**业务流程**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A[/"统计周期到时 / 状态事件 / 查询 API"/] --> B{"周期更新还是查询?"}
B -->|周期| C["采集连接、读写、更新、控制事件与队列计数"]
C --> D["计算滚动窗口、速率和可支持的分位数"]
D --> E["发布本地一致指标快照"]
B -->|查询| F{"授权、scope、window、分页合法?"}
F -->|否| X["拒绝并反馈参数/权限错误"]
F -->|是| G["读取最近已计算快照及事件"]
E --> H["等待下一周期或查询"]
G --> I{"指标来源与样本充足?"}
I -->|否| J["标记缺测/未知，不以零冒充"]
I -->|是| K["返回指标、单位、窗口、采样时刻"]
J --> K
```

<p class="figure-caption">图 8-1 UR-04 运行指标管理（Metrics）业务活动图</p>

**业务规则**

**R07-01 统计单位与计数时机。** 指标按 Gateway 实例记录，数据批次、变量条数和工业协议写入事件不得混为同一单位。`update_batches_total` 按收到并完成处理的上游请求计次；`updated_variables_total` 只计返回 success=true 的变量项数；`client_writes_total` 计每次合法工业客户端字段写入事件（相同值重复写入分别计）；`forward_accepted_total` 只计 Commander 权威接受的提交；`forward_unknown_total` 计可能送达但无权威回执而转 UNKNOWN 的事件，不重复递增。

**算例 R07-A。** 初始累计计数均为 0；一个包含 500 个变量的上游批次成功，随后一个包含 3 个变量但有 1 个非法值的请求，其余 2 项成功；工业客户端对同一命令字段重复写入 2 次，第一次 Commander 明确接受，第二次结果 UNKNOWN。则 `update_batches_total=2` 次、`updated_variables_total=502` 条、`client_writes_total=2` 次、`forward_accepted_total=1` 次、`forward_unknown_total=1` 次。

**R07-02 周期与窗口。** 以单调时钟统计，UTC 记录快照时间。参数窗口严格取 GatewayRuntimeConfig 的正式业务配置。设统计时刻为 $t$（秒）、纪元起点为 $t_0$（秒）、窗口长度为 $W$（秒，$W>0$），有效统计窗口及覆盖时长为：

$$
\mathcal{W}(t)=(\max(t_0,t-W),t]
$$

<p class="formula-caption">式（8-1）统计窗口定义</p>

$$
T(t)=\min(W,t-t_0)
$$

<p class="formula-caption">式（8-2）有效窗口覆盖时长</p>

窗口内成功更新的变量数为 $N_v(t)$（条），则更新吞吐率为：

$$
\lambda_v(t)=\frac{N_v(t)}{T(t)},\qquad T(t)>0
$$

<p class="formula-caption">式（8-3）窗口更新吞吐率</p>

$\lambda_v$ 单位为条/秒；覆盖时长为 0 时无效，覆盖时长大于 0 且无成功更新时为 0。

**R07-03 P99。** 仅使用有明确完成结果的上游批次响应耗时，单位毫秒；将窗口内 $n>0$ 个样本升序排列为 $d_{(1)},\ldots,d_{(n)}$，采用最近秩定义：

$$
Q_{0.99}=d_{(\lceil 0.99n\rceil)}
$$

<p class="formula-caption">式（8-4）最近秩 P99</p>

没有耗时样本时不输出 P99；不得用零冒充。

**R07-04 统计快照及封闭指标集合。** 首版必选 9 项：`update_batches_total`（Counter，次）、`updated_variables_total`（Counter，条）、`client_writes_total`（Counter，次）、`forward_accepted_total`（Counter，次）、`forward_unknown_total`（Counter，次）、`updated_variables_rate_per_second`（Gauge，条/秒）、`update_latency_ms_p99`（Gauge，毫秒）、`control_events_pending`（Gauge，条）、`metrics_covered_ms`（Gauge，毫秒）。统计来源分别为批次提交边界、协议库请求级回调、Commander 回执和内存未终结转发记录。计数器进程重启后以新纪元初始化为 0，窗口清空；Gauge 的缺失数据不可当成 0。快照周期计算后原子替换，首次计算前为 NOT_READY，通过服务状态/事件给出。

**关键约束**

<p class="table-caption">表 8-4 UR-04 非功能约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 周期与容量 | 统计周期取 `serv_gateway.metrics_collect_interval_ms`、窗口取 `serv_gateway.metrics_window_seconds`；均为正式 DTO 正整数且窗口不得短于采样周期，不另设隐式默认；同一周期计算并发上限 1。 |
| 计算与缺失 | 首次周期之前不返回伪造快照；P99 样本数为 0 时不输出指标；Broker/Commander 不可用时相应瞬时 Gauge 不以零代替。 |
| 安全与可观测性 | 指标必须包含名称、单位、窗口、采样时间和作用域；不得以 event_id 等高基数字段作为持续维度；统计不得阻塞协议 ACK。 |

**可配置参数**

指标采集周期与事件窗口依 Common 和现有监测配置；不可把监测事件当控制裁决。



### 8.6.4 诊断、健康与证据

`Diagnose` 分离上游数据入口、当前值存储、协议 Server、Commander 连接及控制映射。仅报告有证据支持的阶段结果：PASS、FAIL、UNKNOWN、NOT_RUN 或 NOT_SUPPORTED；不执行会引发现实 PLC 控制的写入探测。进程存活不等于具体 Server 已可响应工业协议请求。**显式 STOP 且实际 STOPPED 时，实际状态符合期望，整体健康统计为 HEALTHY，详情必须保留 STOPPED；仅 START 期望未达成、异常退出或探测失败等情况才按证据计 DEGRADED/故障。** HEALTHY 不等于该实例当前提供工业协议服务。


**技术场景：链路诊断（归属 UR-04）**

**基本信息与触发方式**

<p class="table-caption">表 8-5 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 授权 CLI、运维平台或诊断客户端 |
| 触发方式（Trigger） | API：`CommonService.Diagnose` |
| 输入（Input） | target_id、stages、timeout_ms、correlation_id |
| 反馈（Response） | overall_status、逐阶段状态、耗时、来源、错误、证据和 limitations |
| 目标方（Destination） | Gateway 内部观察源、协议 Server 安全只读端点、Commander 可达性 |
| 业务输出（Output） | 仅安全探测和结构化证据，不修改生产变量/控制状态 |

**业务流程**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
A[/"Diagnose 请求"/] --> B{"授权、对象与诊断阶段合法?"}
B -->|否| X["拒绝并说明原因"]
B -->|是| C["收集数据更新入口与变量更新证据"]
C --> D["收集真实协议 Server Endpoint 和会话证据"]
D --> E["收集写入事件、映射、日志与 Commander 可达证据"]
E --> F{"需要的阶段均有可信证据?"}
F -->|是| G["返回被证据支持的结论"]
F -->|否| H["返回 PARTIAL / UNKNOWN 及缺失证据"]
G --> I["诊断结束，不发起真实 PLC 控制"]
H --> I
```

<p class="figure-caption">图 8-2 UR-04 链路诊断（Diagnose）业务活动图</p>

**业务规则**

**R06-01 诊断阶段。** 数据更新链路覆盖上游 gRPC、变量映射及 Server 字段证据；协议链路覆盖 Endpoint、连接和读写可用证据；控制链路覆盖写入事件、转发记录、Commander 可达性及可用的命令结果。

**R06-02 证据判定。** `PASS` 只适用于确实执行且证据完整的阶段；`FAIL` 为已核实故障；`UNKNOWN` 为证据不足；`NOT_RUN` 为未执行；`NOT_SUPPORTED` 为目标缺少安全探测能力。总体结论不得优于必选阶段的实际证据。

**R06-03 无副作用。** Diagnose 不触发 PLC 真实控制、不生成新工业写入事件、不修改生产字段、映射或控制转发记录；只读探测没有能力时报告局限，而不以测试控制补足。

**关键约束**

<p class="table-caption">表 8-6 UR-04 非功能约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 性能与容量 | 总诊断期限默认 5000 ms；同时运行诊断任务默认上限 4；返回体最大 1 MiB；超时后只能返回已取得证据。 |
| 安全 | 允许产生实际 PLC 控制的诊断调用次数为 0；不可安全探测阶段必须 NOT_SUPPORTED。 |
| 错误与证据 | 每阶段包含 stage、status、duration_ms、error_code、observed_at、source 和 evidence；缺失关键证据不得 PASS。 |

**可配置参数**

诊断目标、阶段、超时及权限由请求给定；诊断不额外申请控制权。



### 8.6.5 指标与诊断

协议连接/断链、单设备最新样本年龄、非法地址、字序/类型异常、控制写拒绝、目标更新结果、工业请求与执行延迟、租约数量。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。


## 8.7 运行状态与故障恢复

<p class="table-caption">表 8-7 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 分别核实 G1、G2 端口、协议角色、字段、单位、读写权限与源有效期。 |
| 正常运行 | 按配置只转换一次，向 DCEMS 输出 Modbus，保留现场协议质量和时标。 |
| 依赖异常与恢复 | 源中断标无效，重新取得新鲜源值才开放输出，不将失效值当零。 |
| 过载与限流 | 遥测按最新值合并，写请求超限显式拒绝，互不占用保留额度。 |
| 停止与中断 | 停止新写后释放端口和会话，不保存待重发控制值。 |
| 重启与重放 | 重连先重建映射和有效质量，禁止把缓存镜像当新写请求。 |
| 配置切换 | 先验证源可选单位和目标地址，再切换完整映射，旧回调失效。 |
| 观测与人工处置 | 报告映射、源年龄、冲突及协议异常，地址冲突需纠正配置。 |
| 故障验证 | 断开 G2 再接入，检查 G1 寄存器、倍率、方向、指令时标和实际写次数。 |

**实现取舍。** 删除按厂商硬编码的别名、双重缩放和重连写回，保留必要的外部协议字段。

# 9. 配置设计

## 9.1 Service 配置

<p class="table-caption">表 9-1 Gateway Service 配置与执行边界</p>

| 字段 | 类型 / 单位 | 合法取值与默认 | 生效条件 |
|---|---|---|---|
| `SERVICE_ID` | string / — | 存在的 `serv_gateway.id`，无隐式默认 | 最小引导参数；重启生效 |
| `CONFIGURATION_ENDPOINT` | Endpoint / DNS:port | 非空有效，须能访问独立 Configuration；无默认 | 最小引导参数；不可用时等待，不以本地文件补齐 |
| `serv_gateway.hostname/port/bind_host` | string/uint16/IP | 合法网络身份、TCP 端口 1～65535；无隐式默认 | gRPC 服务监听，变化需重启 |
| `serv_gateway.enabled/farm_id` | bool/string | enabled 默认 0；Farm 为已登记有效引用 | Service 持久许可，不能视作当前真实 READY |
| `serv_gateway.max_active_rpcs` | integer / RPC | 正整数；无隐式默认 | gRPC 有界准入，冷启动或可证明的安全 Reload |
| `serv_gateway.request_max_bytes` | integer / bytes | 正整数；无隐式默认 | gRPC 请求大小上限，超限拒绝不写数据 |
| `serv_gateway.metrics_window_seconds` | integer / s | 正整数；无隐式默认 | 运行指标时间窗，安全 Reload 生效 |
| `serv_gateway.metrics_collect_interval_ms` | integer / ms | 正整数；无隐式默认 | 指标采样间隔，安全 Reload 生效 |

配置字段类型及 SQLite 非空、默认和 CHECK 以冻结《Configuration_Service_软件设计.md》中 `serv_gateway` 的完整字段定义和 DDL 为准，不能在 Gateway 自行增加与源表冲突的持久化配置。

### 9.1.1 配置权威及资源模型

Gateway 通过 Configuration SQLite 的 `serv_gateway`、`task_gateway`、`inst_device`、设备型号和 PointTable 获取服务、场站、设备与协议端点。每个 Gateway 实例的 Server/Client 模式、工业协议、变量映射、监听地址、设备组和控制目标均须在同一个 SQLite 一致性快照内解析。G1、G2 使用各自独立的身份和协议配置，不从文件名、目录或设备数量推断路由。

## 9.2 业务配置

<p class="table-caption">表 9-2 Gateway Task 与协议绑定配置</p>

| 字段/对象 | 类型 / 单位 | 合法性和默认 | 生效方式及约束 |
|---|---|---|---|
| `GatewayRuntimeConfig.service/farm/service_parameters` | DTO | 单事务完整有效；无本地默认 | 冷启动及显式 Reload |
| `tasks: repeated RuntimeGatewayTask` | DTO list | Task 唯一 ID、同 Farm；缺失所需设备拒绝 | 一 Task 一个 `device_id` 与 Server 监听 |
| `task_gateway.gateway_id/device_id` | string/string | 已存在 `serv_gateway` 与 `inst_device`；无默认 | 禁止跨 Farm、重复活动设备绑定 |
| `task_gateway.listen_host/listen_port` | string/uint16 | 独占受控工业网络监听地址和端口；无默认 | 静态监听改动不能安全热更则 RESTART_REQUIRED |
| `task_gateway.control` | JSON object / — | 依正式 DDL 语法、类型和业务约束；无隐式控制使能 | 控制映射默认闭锁，只有协议请求级回调能力证明成立且权限有效才准启用 |
| `task_gateway.enabled` | bool / — | 0/1；默认 0 | 持久运行许可，不是 Server 实际运行状态 |
| `devices: repeated RuntimeDevice` | DTO list | 正式设备网络、型号、协议、Farm/PointTable 关系 | 当前生效设备身份和公共 Client 对端引用 |
| `point_tables: repeated RuntimePointTable` | DTO list | 有效地址、数据类型/可写权限和原始点映射 | 协议 Server 变量空间与 Commander 映射依据 |

G1/G2 角色**不作为** `serv_gateway` 或 `task_gateway` 的自定义字段；正式 `deploy/compose.yaml` 的 `G1_SERVICE_ID`/`G2_SERVICE_ID` 与独占工业网络 `plant_control`/`device_field` 决定角色。协议 Server 的工业监听来自 Task，不能用设备客户端 Endpoint 替代。

### 9.2.1 配置与工业控制独立边界

G1 向 DCEMS 提供固定工业协议输入并接收写指令；经授权和受控映射后转发 Commander。G2 为 Data Generator 或实际设备的接入链路，向 Collector 提供真实可读数据并承接控制执行。控制写入必须绑定正确设备、变量和授权身份；配置源数据与运行测量状态不得混同。

### 9.2.2 输出、测点与身份映射

G1 多设备输出必须严格按来源设备与 PointTable 筛选；一个目标寄存器映射不得无意接受其他设备的同名业务点。ADS/Modbus/IEC104 原始协议点与业务点的身份、数据类型和工程单位分别遵守 PointTable 的标准映射。空值、质量失败、时间戳与真实设备反馈不可由缓存伪造。

## 9.3 配置模型与完整性

### 9.3.1 冷启动及 RuntimeConfig

启动通过 `GetServiceRuntimeConfig` 获得有效 Service、Task、Device 和映射，严格校验 PointTable、协议类型、地址和权限。配置不可用或冲突不得 READY；Configuration 暂时离线时已生效配置可以继续提供允许的业务功能，但不得推测新的映射。

### 9.3.2 显式 Reload 与 Lease 安全

Configuration 的完整 SQLite 运行库经 `RestoreDatabase` 替换后，只有 CLI 或授权 Web Server 明确调用目标 `Common.ReloadConfig` 才能促使 Gateway 重新装载；相同 hash 返回 UNCHANGED；安全切换返回 APPLIED；非法配置保留旧配置返回 FAILED；监听、Lease 或在途控制语义不能原子迁移时返回 RESTART_REQUIRED。重启和恢复不得将旧 Lease 误判为新租约、重复执行控制或绕过 Bearer 鉴权。

### 9.3.3 故障恢复与验收

验证 G1/G2 独立容器、独立设备模型、变更前后 Gateway Lease、Sink 自动恢复、DCEMS G1 Modbus TCP、Commander 实际执行与设备回读。DCEMS 内部缺陷标记 BLOCKED_VENDOR，不修改其源程序或镜像，也不虚报跨系统成功。

### 9.3.4 类型化 DTO 及安全应用契约

<p class="table-caption">表 9-3 Configuration DTO 的完整运行期映射</p>

| 权威字段 | Gateway 运行期处理 | 非法数据与生效边界 |
|---|---|---|
| `GetServiceRuntimeConfigRequest.service_type/service_id` | 传 `SERVICE_GATEWAY` 和启动 `SERVICE_ID`，仅调用 Configuration RPC | 响应类型、Service ID 或 `oneof config.gateway` 不匹配，拒绝整份候选 |
| `ServiceRuntimeConfigResponse.config_hash` | 保存唯一全局 View Hash，与本次 DTO 同一 SQLite 读事务 | 必须为 64 位小写十六进制；不得计算第二份模块 Hash 或混合不同快照 |
| `GatewayRuntimeConfig.service/farm/service_parameters` | 完整服务、Farm、正式 `serv_gateway` 字段；服务 gRPC 与工业网络各有独立地址 | Service/Farm/Task 不一致、权限和必需字段不合法则拒绝，不填隐式默认 |
| `GatewayRuntimeConfig.tasks[]` | `RuntimeGatewayTask`：`id,gateway_id,device_id,listen_host,listen_port,enabled,effective_enabled,control_parameters,gateway_hostname,gateway_port` | Task ID 唯一、同 Farm、一设备一活动 Server、端口可绑定、effective_enabled 不代表 RUNNING |
| `RuntimeGatewayTask.control_parameters[]` | Configuration 将 `task_gateway.control` 的源 JSON 装配为 `repeated ScalarField`；Gateway 只解释正式白名单 | 不把 JSON 字符串作为 RPC 字段；拒绝重复控制键、无权限目标、非法地址或没有请求级回调的控制使能 |
| `GatewayRuntimeConfig.devices[]/point_tables[]` | 闭合 Task 所引用的实际 Device、PointTable、点位数据类型和授权映射 | 缺少依赖、跨 Farm 或与真实协议能力不匹配时全量失败，不用本地 SQLite 补全 |

**原子提交：**整个 `GatewayRuntimeConfig` 是唯一应用单元。单个 Reload 持有全局串行锁，先验证完整 DTO 与 Hash，再准备所有受影响设备的资源，禁止旧 Generation 捕获新事件；必须核实旧监听、Callback、Lease 和同目标在途控制已收敛或安全隔离，才能一次切换活动快照及全局 Hash。任何资源准备/收敛失败均不允许半份配置生效。相同 Hash 返回 `RELOAD_UNCHANGED`；新 Hash 但本模块 DTO 不变时，可只更新生效 Hash/加载时刻而不重建 Server，返回 `RELOAD_APPLIED`；完整安全提交返回 `RELOAD_APPLIED`；校验失败为 `RELOAD_FAILED`；无法安全热切换返回 `RELOAD_RESTART_REQUIRED` 并保留旧活动 Hash 和资源。RPC 取消不等于原生 I/O 终结；不得自行重启容器。

**一致性观察：**`GetConfigResponse.applied_config` 只能携带经过脱敏的已生效 `GatewayRuntimeConfig` 强类型 `Any`；`GetServiceStatusResponse.config_hash` 和 `ReloadConfigResponse.config_hash` 均指相同最后生效 Hash。业务对象 `revision` 不等于全局配置 Hash。Configuration 自身的 Common Reload 只作用于其引导配置，不能替代 Gateway 的显式 Reload。

# 10. 测试与验收

## 10.1 测试范围与环境

**模块独立验收（本章 TC 的默认且强制归属）**：真实 G1/G2 Gateway 进程、正式 gRPC、实际协议 Server/Client、ClaimTargets/UpdateVariables 与令牌租约；Collector、Sink、Commander、DG、DCEMS 等外部业务模块使用符合正式接口的替身。Core 工业协议实现必须真实，工业协议测量采用独立客户端或符合协议的模拟设备。

**系统测试责任边界**：Gateway 与 Commander/Sink/DG/DCEMS 等真实业务模块之间的整体互操作归跨模块/E2E；Gateway 自身的监听、协议操作、租约围栏、过期 token 拒绝与资源收敛仍是模块验收必测。

**证据与门禁**：本模块 TC 覆盖第 1/2 章所列正常、边界、异常及恢复工况，按 `tests/industrial_gateway/` 的 unit/module 范围执行；形成 TC→pytest nodeid、Fixture/Mock 契约、真实依赖及观测证据映射。原 TC 中出现真实上下游**业务 Service** 联调步骤或端到端读回的，按本节责任划入 `tests/cross_module/` 或 `tests/e2e/`，不作为模块 PASS 的必要前置；本模块生产逻辑、真实协议 Adapter 必测证据和资源安全判据不可裁剪。Module PASS 可进入下一模块开发，跨模块/E2E 按系统门禁单独裁决；NOT_RUN/SKIPPED/XFAIL 均不得冒充 PASS。

## 10.2 用例测试与验收

每个归并后的 `GW-UC` 只设一个完整验收表，覆盖其所有 `GW-SC` 正常、边界、异常与恢复分支；以下测试是**设计验收要求**，不代表执行通过。可在一张表内将 ADS、Modbus TCP、IEC104、G1/G2 与协议 Server 能力参数化，不创造逐异常的独立 TC。

### 10.2.1 TC-01 协议服务与设备状态可见

<p class="table-caption">表 10-1 GW-UC-01 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **GW-UC-01：协议服务与设备状态可见**；UR-01、UR-02、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Gateway 进程、Configuration、独立工业协议 Server/Client、Commander；按实际用例确定真实模块或跨模块边界
| 前置条件 | 合法的 Service/Farm/Task/Device/PointTable 关联，记录活动 `config_hash`、运行实例与协议能力、权限及必要设备状态 |
| 工况与输入 | 合法 ClaimTargets、UpdateVariables；未初始化/非法地址/类型、令牌失效；真实 Modbus 客户端读回、FC15/16 同时更新；Server STOP 与重连；全部相关原始 UR 异常按 §1、§2 的触发与恢复条件逐项覆盖，不能只验证正常分支 |
| 执行步骤 | 1）分别启动 G1/G2 真实 Gateway 和独立工业协议客户端，逐个核对 Task/Device/Farm 一对一绑定及实际 Server 监听；2）通过 ClaimTargets 获取合法 Lease，使用 UpdateVariables 更新允许点和非法/重复点，核对变量原子读取、协议寄存器与原始源值；3）在 STOP/RESTART/断连和旧 token 情形下读取、注入并核对每项拒绝及旧值不污染；4）比较 UpdateVariables 前后 Commander 写入次数必须为零；5）解除故障后在同一合法设备空间重新读回并核对真实状态。 |
| 执行与观测 | 独立 Data Generator 或真实更新客户端→正式 Gateway gRPC→协议 Server→独立工业客户端，记录请求 ID、lease、映射、原始值及协议响应 |
| 验收判据 | 合法源数据与工业可读寄存器一致；无租约整批拒绝、逐点值校验部分失败；变量完整读写不撕裂，UpdateVariables 不触发 Commander；异常须具备确定拒绝/UNKNOWN、禁止副作用及恢复证据 |
| 证据与结果 | 请求/响应与 WatchFrame、真实协议收发、业务日志/外部真值、全局 Hash、环境与源码 SHA、故障注入时标；**NOT_RUN** |

### 10.2.2 TC-02 现场工业指令安全转发

<p class="table-caption">表 10-2 GW-UC-02 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **GW-UC-02：现场工业指令安全转发**；UR-02、UR-03、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Gateway 进程、Configuration、独立工业协议 Server/Client、Commander；按实际用例确定真实模块或跨模块边界
| 前置条件 | 合法的 Service/Farm/Task/Device/PointTable 关联，记录活动 `config_hash`、运行实例与协议能力、权限及必要设备状态 |
| 工况与输入 | 同值重复写、FC15/FC16 多控制点、IEC104 Select/Execute、无控制映射、旧 lease/Fencing、队列拥塞、Commander 失联及 UNKNOWN；全部相关原始 UR 异常按 §1、§2 的触发与恢复条件逐项覆盖，不能只验证正常分支 |
| 执行步骤 | 1）分别用独立 Modbus TCP、IEC104/ADS（仅在能力真实可用时）工业客户端产生可区分 request_id 的控制写，捕获原生请求级写事件、地址和映射身份；2）对同值重复写两次、FC15/16 混合多控制点、IEC104 Select/Execute 检查事件数量、逐目标 FIFO、无隐式批量原子性；3）让真实 Commander 返回明确拒绝、ACCEPTED、PENDING、APPLIED、UNKNOWN，检查三层成功语义、Event ID 和独立设备/模型反馈；4）注入队列满、RPC 写后失联、旧事件迟到、回调不支持、旧租约，必须拒绝启用或报告 OVERLOADED/UNKNOWN，不能自动更换 ID 重试；5）恢复后按原 ID 查询，不重复提交已知来源事件。 |
| 执行与观测 | 独立工业协议客户端提交真实写请求，观测 Server 请求级回调、Gateway 捕获 event_id、Commander 原 request_id 与最终结果；故障注入后检查同目标 FIFO 与恢复 |
| 验收判据 | 每次合法写请求单独留痕；一映射点最多一次 Commander 提交；ACK、ACCEPTED、APPLIED/UNKNOWN 三层不混淆；无新 ID 盲目重发、不暗示跨点原子；异常须具备确定拒绝/UNKNOWN、禁止副作用及恢复证据 |
| 证据与结果 | 请求/响应与 WatchFrame、真实协议收发、业务日志/外部真值、全局 Hash、环境与源码 SHA、故障注入时标；**NOT_RUN** |

### 10.2.3 TC-03 实例、生命周期与配置管理

<p class="table-caption">表 10-3 GW-UC-03 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **GW-UC-03：实例、生命周期与配置管理**；UR-02、UR-05、UR-06 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Gateway 进程、Configuration、独立工业协议 Server/Client、Commander；按实际用例确定真实模块或跨模块边界
| 前置条件 | 合法的 Service/Farm/Task/Device/PointTable 关联，记录活动 `config_hash`、运行实例与协议能力、权限及必要设备状态 |
| 工况与输入 | 冷启动、禁用与显式 STOP、重启、配置服务失联、同/异 Hash Reload（含全局 Hash 改变而本模块 DTO 不变）、跨 Farm 非法引用、端口静态修改、两设备中一设备资源切换失败、旧 Session/Lease 未收敛；正常、异常、恢复均需实测 |
| 执行步骤 | 1）使用合法/非法 GatewayRuntimeConfig 启动两个独立的 G1/G2 进程，检查 Compose Service ID 与 plant_control/device_field 网络隔离；2）用 StartGateway/StopGateway 触发成功、重复、禁用和端口占用场景，核对实际 Server Socket、回调和 Watchdog STOP 门禁；3）由 Configuration 产生同 Hash、无关 View 更新、非法映射和需要换工业监听的配置，显式 Reload 并核对 UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED；4）在回调/Lease/旧 I/O 在途时并发 Reload/停止，验证旧全局 Hash 及活动映射整体保持或一次安全切换；5）强制中止和重启，证明旧 Lease Token 失效、旧事件不重发、资源真实关闭/隔离。 |
| 执行与观测 | 通过 CLI/正式 gRPC 和 Configuration 同事务 DTO+全局 Hash 启停及 Reload，观察实际 Socket/Session/映射及 last_reload_result，注入旧端口占用 |
| 验收判据 | 同 Hash UNCHANGED；仅无关 View 变化时 Hash 可 APPLIED 且 Server 不无故重建；合法整体切换 APPLIED；任一设备失败必须 FAILED/RESTART_REQUIRED 且活动 DTO/Hash 整体不变；未收敛 I/O 不重入、STOP 不复活；拒绝、UNKNOWN 与恢复具有实际证据 |
| 证据与结果 | 请求/响应与 WatchFrame、真实协议收发、业务日志/外部真值、全局 Hash、环境与源码 SHA、故障注入时标；**NOT_RUN** |

### 10.2.4 TC-04 诊断、监视与指标

<p class="table-caption">表 10-4 GW-UC-04 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **GW-UC-04：诊断、监视与指标**；UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Gateway 进程、Configuration、独立工业协议 Server/Client、Commander；按实际用例确定真实模块或跨模块边界
| 前置条件 | 合法的 Service/Farm/Task/Device/PointTable 关联，记录活动 `config_hash`、运行实例与协议能力、权限及必要设备状态 |
| 工况与输入 | 九项 Common RPC、十项专用 RPC；Watch 首帧、状态变化、权限与错误 Filter、慢消费 Gap；空指标、诊断超时、诊断不写现场；全部相关原始 UR 异常按 §1、§2 的触发与恢复条件逐项覆盖，不能只验证正常分支 |
| 执行步骤 | 1）在真实 Gateway 服务上逐项调用九项 Common 及十项专属 RPC，分别核对读、状态与真实注册 Descriptor；2）通过 GetConfig/GetServiceStatus/Watch 验证活动全局 Hash、可信首帧、状态变化、sequence 与 Gap；3）以已知样本/连接事件计算 Metrics 时间窗的分母、P95/P99，并验证无数据不伪造 0；4）对注入链、Protocol Server、Commander 出站链执行分阶段 Diagnose，核对 timeout、UNKNOWN 和真实证据；5）制造无权、非法请求、错误 Topic、慢 Watch 及取消并核对有界回收与绝不触发工业设备写操作。 |
| 执行与观测 | 以真实 gRPC Client 调用全部公共/专用方法并建立 Watch；分别断开 NATS、工业协议 Client、Commander 与 Configuration，对照真实状态/日志/指标 |
| 验收判据 | Watch 的强类型 status、每条流内 sequence 从 1 严格递增（含 Gap）、runtime_instance_id 与 GetServiceInfo 一致，取消及资源回收符合 Common；无证据指标不报零、Diagnose 不写现场；权限、超时及异常恢复有实际证据 |
| 证据与结果 | 请求/响应与 WatchFrame、真实协议收发、业务日志/外部真值、全局 Hash、环境与源码 SHA、故障注入时标；**NOT_RUN** |


## 10.3 非功能验收与能力探索

非功能需求来源为 GW-PR-01～03、GW-RR-01～05 及相关安全边界。独立测试首先记录硬件 CPU/内存/内核、容器与虚拟网络、协议库/服务版本、G1/G2 实际网络、目标设备与点表、源码和测试 SHA，以及采样真值与故障注入时刻。

<p class="table-caption">表 10-5 工业网关非功能场景与测量方法</p>

| 测量对象 | 固定测试口径 | 执行及验收 |
|---|---|---|
| 数据注入到工业读回 | 逐步增加 Server 数、活跃工业 Client 数、点数及注入频率，测量 UpdateVariables 收到至真实 Modbus/IEC104 等 Client 读回 P50/P95/P99、漏更新和实际值一致率 | 先单 Server/单客户端基线，再参考 1/5/10/20/50 Server 阶梯（仅参考，不是性能承诺）；无租约和非法项须零越权更新 |
| 工业写事件至 Commander | 真实工业客户端写入（包括 FC15/FC16 和重复同值）、请求级回调、每目标 FIFO、队列长度和状态分布 | 测事件捕获至 Commander 提交的 P50/P95/P99；队列满、失联及 UNKNOWN 要逐事件留证据，不重发不丢身份 |
| 生命周期和配置收敛 | 多 Server 冷启动、显式 Stop、Reload 同/异 Hash、端口占用、旧回调未结束 | 测达到 READY、关闭 Socket/Thread、完成安全切换或报告 ISOLATED/RESTART_REQUIRED 的时间；禁止混用新旧 DTO/Hash |
| 观测与资源 | 指标窗口按正式 DTO，记录 CPU 峰值/RSS、RPC/线程/Socket 水位、Watch 首帧/GAP 和订阅取消后残留 | 无证据 Gauge 不伪 0，诊断零现场写入，必须保持业务流与周期任务有界并发 |
| 抗故障 | 在注入、控制转发、Reload、退出期间分别断开 NATS/Commander/Configuration、工业客户端连接及底层 Server | 按 TC-01～04 逐项判定拒绝、UNKNOWN、恢复与零非法控制；正确性/安全性优先于吞吐 |

**测量方法：**每档先预热 30 s、观察不少于 300 s，至少独立重复 3 次；记录 P50/P95/P99、失败数与分母、峰值资源、波动范围及首次不合格阶梯，故障注入独立记录前后窗口。负载档位、时间和重复次数可由独立测试环境约束修订，但必须在执行前固定并记录，不能只保留最好一次。

**受限能力探索：**既有业务、法规、协议或安全硬阈值必须优先满足，不得以探索结果降级替代。若无可信数值阈值，先建立功能正确的实测基线，最多两轮明确区别的实现/优化迭代，或针对性编码优化累计不超过 2 小时，以先达到者为限；记录预算、可复现稳定能力上限和瓶颈。探索只能冻结测试环境下的稳定能力，不代表所有部署环境达标。真实互操作缺失标 BLOCKED/NOT_RUN，不以 Mock 伪造通过。

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-6 Gateway 分类需求的验收与证据归属</p>

| 需求类别和 ID | 关键场景 | TC | 强制验收边界 |
|---|---|---|---|
| FR-01、PR-01、RR-01、SR-01、CR-03 | GW-SC-001/002 | TC-01 | 真实客户端读值、租约原子申领、无 gRPC 注入触发控制 |
| FR-02、PR-03、RR-02/05、SR-03、CR-01 | GW-SC-002/008 | TC-01/03 | 一设备一 Server、STOP 门禁、监听/回调安全回收 |
| FR-03、PR-02、RR-03、SR-02/04 | GW-SC-003 | TC-02 | 请求级写回调、FIFO、UNKNOWN、Commander 真实结果 |
| FR-04、SR-01、CR-02 | GW-SC-004/006/007 | TC-04 | 九项 Common/十项专属 RPC、Watch、Metrics、Diagnose |
| FR-05、RR-04、CR-03 | GW-SC-005 | TC-03 | DTO/Hash 同事务、Reload 四态、旧快照和 Lease 生效安全 |
| FR-06、RR-05、CR-01 | GW-SC-008 | TC-03 | 启停/异常恢复真实资源终结与有界重试 |

<p class="table-caption">表 10-7 异常与恢复的具体 TC 归属</p>

| 原始异常 | 细化 SC | TC | 失败与恢复动作 |
|---|---|---|---|
| GW-UR01-E01/E02 | GW-SC-001-E01/E02 | TC-01 | 类型/映射不合法及并发 Lease 失效拒绝，恢复时不污染旧点值 |
| GW-UR02-E01/E02 | GW-SC-002-E01/E02 | TC-01/03 | 端点冲突/旧 Server 未关拒绝，合法 START 才恢复 |
| GW-UR03-E01/E02 | GW-SC-003-E01/E02 | TC-02 | 无请求级回调/Commander 不明结果不能伪报成功，不自动重发 |
| GW-UR04-E01/E02、GW-UR04-DIAG-E01/E02、GW-UR04-MET-E01/E02 | GW-SC-004/006/007 | TC-04 | 全部接口真实鉴权，诊断无写，指标空窗不伪 0 |
| GW-UR05-E01/E02 | GW-SC-005-E01/E02 | TC-03 | Reload 失败保留旧活动配置/全局 Hash，旧 Lease 不生效 |
| GW-UR06-E01/E02 | GW-SC-008-E01/E02 | TC-03 | 依赖不可用不 READY，在途 I/O 未结清保守隔离 |



<p class="table-caption">表 10-8 GW-UC 需求与异常覆盖</p>

| 完整用例 | 关联 UR | 需覆盖原始异常 | 验收主表 |
|---|---|---|---|
| GW-UC-01 | UR-01、UR-02、UR-04 | GW-UR01-E01/E02、GW-UR02-E01/E02、GW-UR04-E01/E02 | 表 10-1 |
| GW-UC-02 | UR-02、UR-03、UR-04 | GW-UR02-E01/E02、GW-UR03-E01/E02、GW-UR04-E01/E02 | 表 10-2 |
| GW-UC-03 | UR-02、UR-05、UR-06 | GW-UR02-E01/E02、GW-UR05-E01/E02、GW-UR06-E01（无配置/依赖拒绝 READY）、GW-UR06-E02（未结束 I/O 停机不盲重发），均以 GW-SC-008 的原始条件与恢复验证 | 表 10-3 |
| GW-UC-04 | UR-04 | GW-UR04-E01/E02、GW-UR04-DIAG-E01/E02、GW-UR04-MET-E01/E02 | 表 10-4 |

本表为多对多覆盖索引；每条异常按第 1 章的完整条件而非仅 ID 验收，并以第 2 章 `GW-SC` 对应分支交叉校验。不以细化 SC 或测试文件数量扩大正式 UC 分母。

## 10.5 验收结果与证据要求

对每个 UC 的正常、边界、异常与恢复工况分别提交真实结果、协议互操作记录、配置 DTO 与全局 Hash、源码/测试 SHA、完整命令、执行环境和缺失原因。使用 PASS/FAIL/BLOCKED/NOT_RUN；没有真实 Server 写事件回调能力不得宣称控制路径通过；DCEMS 上游外部缺陷仅标清外部阻塞，不修改外部仓库，不掩盖 wind-hub 本身缺陷。


**独立裁决边界**：`MODULE_DESIGN_COMPLIANCE`、`MODULE_STATIC_CHECK`、`MODULE_TEST` 和适用的本模块真实 Adapter/资源安全证据共同决定 `MODULE_ACCEPTANCE`；本模块缺陷不能用跨模块 PASS 抵消。其他业务模块或全链路环境缺失只影响相应 `CROSS_MODULE_ACCEPTANCE`/`FULL_CHAIN_E2E`，不得作为单模块不通过的唯一理由；系统生产准入另需真实跨模块及完整 E2E 通过。测试实现须提供本模块 TC→pytest nodeid、marker、Fixture 契约、真实对端及执行状态的可核查映射。

## 10.6 测试工况及执行证据细化

**技术工况归属：**本节保留请求级写入、租约、协议互操作与并发故障的详细可执行工况，全部归属第 2.2 节四项 UC 和第 10.2 节四项 TC，不额外增加用例。

### 10.6.1 范围、目标及实际接口边界

网关模块专属测试归属 `src/industrial_gateway/t/` 并依功能域组织，正式范围 Marker 仅使用 `unit/module`，目标 Marker 仅使用 `functional/performance/reliability`；与其他模块真实协同的完整测试归属 `tests/cross_module/`，DCEMS/三出口完整闭环归属 `tests/e2e/`。

Gateway 需要通过真实独立进程、真实 gRPC 与工业协议端点验证输入、输出、超时、租约、控制事件与 Command/模型实际执行结果。不得用 Mock 代替实际 Modbus/IEC104/ADS 网络读回或外部控制闭环的真实证据。

### 10.6.2 模块测试文件与二维 Marker

<p class="table-caption">表 10-9 网关业务功能测试候选矩阵</p>

| 测试文件名 | module | functional | 场景 Marker | 测试说明 |
|---|---|---|---|---|
| `test_variable_store.py` | unit | functional | variable | 字段状态、完整变量写入与读取 |
| `test_variable_leases.py` | unit | reliability | lease | 多目标租约、原子性、过期、fencing、不同可信主体同 owner/token 不得续期、释放或写入 |
| `test_server_lifecycle.py` | unit | reliability | lifecycle | 期望/实际状态及恢复策略 |
| `test_observability.py` | unit | functional | metrics | 指标事件和健康状态 |
| `test_forwarder.py` | module | reliability | command | Commander 终态分类、明确拒绝、UNKNOWN、无重试 |
| `test_grpc_gateways.py` | module | functional | grpc | 网关 RPC、状态和分页 |
| `test_grpc_updates_and_claims.py` | module | reliability | lease | 真实 grpc.aio 注入、租约和重复目标 |
| `test_claims_reload_and_rpc_lifecycle.py` | module | reliability | reload | Reload 对租约失效、RPC 生命周期 |
| `test_config_snapshots.py` | module | functional | config | 当前 SQLite 配置、显式 Reload 与端口变化重启裁决 |
| 令牌与网络隔离专项测试（令牌权限相关测试节点待核验） | module | reliability | authorization | 访问令牌、角色权限及对外监听限制 |
| `test_observability_rpc.py` | module | functional | metrics | RPC 指标、事件和诊断 |
| `test_command_outcomes.py` | module | reliability | command | 真实 Commander RPC 终态和业务拒绝 |
| `test_modbus_matrix.py` | module | functional | modbus | FC01～FC16、FC15/16 跨点及请求级转发 |
| `test_claims_restart.py` | module | reliability | restart | 进程重启后租约不可复用 |
| `test_config_churn.py` | module | reliability | reload | 多轮配置热更与实例隔离 |
| `test_fifty_devices.py` | module | performance | scale | 50 设备 Server 与子进程生命周期 |
| `test_modbus_framing.py` | module | functional | framing | 半包、分帧、溢出、错误 Unit |
| `test_process_lifecycle.py` | module | reliability | lifecycle | 进程启动停止及资源释放 |
| `test_watchdog_recovery.py` | module | reliability | watchdog | 故障恢复与显式 STOP 不复活 |
| `test_injection_load.py` | module | performance | injection | 10 Hz、500 点、5 Server 性能 |

上述测试文件路径为**设计候选与正式业务场景映射**，实际 nodeid、所在路径、Marker 注册及执行状态必须按当前测试源码 `pytest --collect-only` 独立核实。模块测试按用例 UC 和协议能力收集，性能与可靠性不按单独阶段树分类。

目标入站 Proto 为 CommonService 九项和 IndustrialGatewayService 十项，合计 **十九项 RPC（十八项 Unary、一项 Watch Server Streaming）**；正式 Proto 与生成 Stub 的一致性必须由独立验收核查。验收包含 UpdateVariables、ClaimTargets、ExecuteSimulationCommand、GetSimulationExecutionResult 的真实身份、授权、租约与执行结果；无令牌写入、旧 Fencing 和未收敛 I/O 必须拒绝或明确 UNKNOWN，不凭协议 ACK 声称完成。

### 10.6.3 System 场景追溯矩阵

下表覆盖第 2 章的正式 UC 与规定场景，标识为**场景追溯目标**而非当前源码实际测试函数名。测试实际执行状态必须以当前源码 SHA、实际 pytest 收集清单和独立验收证据为准；不能把设计矩阵直接当作已通过的测试结果。

<p class="table-caption">表 10-10 System Test 全场景映射</p>

| UR | UC / 场景 | 技术契约 | 测试文件 / 测试标识 | 层级 Marker | 专题 Marker | 场景 Marker | 验证与预期结果 |
|---|---|---|---|---|---|---|---|
| UR-01、UR-04 | GW-SC-001-S01 | 7.2、8.1 | `test_modbus_matrix.py / test_grpc_updates_and_claims.py` | `module` | `functional` | `normal` | 多项合法注入并经真实协议客户端读取；验证相应协议／gRPC 对外结果及副作用 |
| UR-01、UR-04 | GW-SC-001-S02 | 7.2、8.1 | `test_modbus_matrix.py / test_grpc_updates_and_claims.py` | `module` | `functional` | `exception` | 空请求、重复字段整批拒绝、租约冲突、混合合法/非法项、多寄存器完整性；验证相应协议／gRPC 对外结果及副作用 |
| UR-01、UR-04 | GW-SC-001-S03 | 7.2、8.1 | `test_modbus_matrix.py / test_grpc_updates_and_claims.py` | `module` | `reliability` | `exception` | 非法字段、混合成功失败、Server 停止、并发更新；验证相应协议／gRPC 对外结果及副作用 |
| UR-02 | GW-SC-002-S01 | 7.2、8.1 | `test_modbus_matrix.py / test_grpc_updates_and_claims.py` | `module` | `functional` | `normal` | 真实工业客户端建连、读取、写入并获得标准响应；验证相应协议／gRPC 对外结果及副作用 |
| UR-02 | GW-SC-002-S02 | 7.2、8.1 | `test_modbus_matrix.py / test_grpc_updates_and_claims.py` | `module` | `functional` | `exception` | 不同站号、地址边界、数据类型、无映射普通写入；协议支持时的主动上送；验证相应协议／gRPC 对外结果及副作用 |
| UR-02 | GW-SC-002-S03 | 7.2、8.1 | `test_modbus_matrix.py / test_grpc_updates_and_claims.py` | `module` | `reliability` | `exception` | 非法功能码、客户端断连、数据失效、上送中断与恢复；验证相应协议／gRPC 对外结果及副作用 |
| UR-02、UR-03 | GW-SC-003-S01 | 7.3、8.2 | `test_command_outcomes.py / test_modbus_matrix.py` | `module` | `reliability` | `normal` | 真实客户端对映射指令写入，写入事件捕获并提交 Commander 一次；验证相应协议／gRPC 对外结果及副作用 |
| UR-02、UR-03 | GW-SC-003-S02 | 7.3、8.2 | `test_command_outcomes.py / test_modbus_matrix.py` | `module` | `reliability` | `exception` | 同值连续两次、无映射、FC15/FC16 跨多个控制点逐点转发（非原子）、并发及旧映射版本的在途事件；验证相应协议／gRPC 对外结果及副作用 |
| UR-02、UR-03 | GW-SC-003-S03 | 7.3、8.2 | `test_command_outcomes.py / test_modbus_matrix.py` | `module` | `reliability` | `exception` | 事件通道拥塞、Commander 失联/拒绝/UNKNOWN、ACK 后崩溃丢失风险；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-004-S01 | 7.1、8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `functional` | `normal` | 查询实例、Endpoint、变量列表和当前变量值；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-004-S02 | 7.1、8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `functional` | `exception` | 空列表、批量变量与质量/时间、未初始化值、分页；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-004-S03 | 7.1、8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `reliability` | `exception` | 对象缺失、未就绪、访问拒绝、部分失败；验证相应协议／gRPC 对外结果及副作用 |
| UR-04、UR-05 | GW-SC-005-S01 | 9.2～9.3 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `functional` | `normal` | Configuration 当前配置提交、CLI 显式 Reload；验证实际设备映射及运行结果；验证相应协议／gRPC 对外结果及副作用 |
| UR-04、UR-05 | GW-SC-005-S02 | 9.2～9.3 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `functional` | `exception` | 非默认设备实例及点表引用、协议无写回调、Endpoint 静态参数变化及在途 I/O 隔离；验证相应协议／gRPC 对外结果及副作用 |
| UR-04、UR-05 | GW-SC-005-S03 | 9.2～9.3 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `reliability` | `exception` | 配置关联对象缺失、不可用设备、无效协议映射、Configuration 断联或安全切换失败、在途事件持有旧映射快照；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-006-S01 | 8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `reliability` | `normal` | 分阶段诊断数据注入、协议服务、控制映射可达性；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-006-S02 | 8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `reliability` | `exception` | 仅部分阶段可诊断、无有效历史证据、检查范围为空；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-006-S03 | 8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `reliability` | `exception` | 阶段超时、权限拒绝、Endpoint 中断、Commander 不可达；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-007-S01 | 8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `observability` | `normal` | 查询瞬时量、累计量、窗口指标及其采样时间；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-007-S02 | 8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `observability` | `exception` | 空统计窗口、分页/容量上限、重启导致计数重置；验证相应协议／gRPC 对外结果及副作用 |
| UR-04 | GW-SC-007-S03 | 8.6 | `test_grpc_gateways.py / test_config_snapshots.py` | `module` | `observability` | `exception` | 统计采集失败、窗口非法、无权限、连接断开；验证相应协议／gRPC 对外结果及副作用 |
| UR-02、UR-03、UR-05 | GW-SC-008-S01 | 4.2、8.2、10 | `test_process_lifecycle.py / test_watchdog_recovery.py` | `module` | `functional` | `normal` | 正常启动、就绪、停止及重启；验证相应协议／gRPC 对外结果及副作用 |
| UR-02、UR-03、UR-05 | GW-SC-008-S02 | 4.2、8.2、10 | `test_process_lifecycle.py / test_watchdog_recovery.py` | `module` | `functional` | `exception` | 多 Server 实例、部分 Endpoint 故障、在途事件持有旧映射；验证相应协议／gRPC 对外结果及副作用 |
| UR-02、UR-03、UR-05 | GW-SC-008-S03 | 4.2、8.2、10 | `test_process_lifecycle.py / test_watchdog_recovery.py` | `module` | `reliability` | `exception` | 监听失败、端口冲突、异常退出及转发丢失边界、UNKNOWN 防重发；验证相应协议／gRPC 对外结果及副作用 |

执行环境需包含独立 Gateway 进程、真实 Modbus Protocol Server 与协议客户端、真实 gRPC 通信链路；Commander 对端使用隔离受控服务，不得向生产 PLC 发送测试控制。IEC104 为独立扩展，只有进入实现验收范围后才开展完整主动上送 System Test；未实施时标记 `NOT_RUN`，不得宣称已支持。所有测试结果按真实执行证据记录，不得把场景映射等同通过。

#### 10.6.3.1 关键契约的 System 场景补充

<p class="table-caption">表 10-11 1:1 设备绑定、独立数据更新与写入事件场景</p>

| UR / UC | 必测情形 | 测试标识 | 预期结果 |
|---|---|---|---|
| UR-01 / GW-SC-001-S02 | Server 已 STOP、客户端未连接，gRPC 更新协议侧只读字段 | `test_gateway_update_when_stopped` | 更新成功；下一次启动后读到最新值；Commander 调用数 0 |
| UR-01 / GW-SC-001-S02 | gRPC 更新协议侧 command 字段 | `test_gateway_update_command_no_forward` | 字段值更新成功；Commander 调用数 0 |
| UR-02 / GW-SC-002-S02 | 一个 Server 配置多台实际设备或重复 `device_id` 绑定 | `test_gateway_single_device_binding` | Push 配置拒绝，活动 Server 设备绑定数严格为 1 |
| UR-05 / GW-SC-005-S02 | Configuration 当前运行配置选择非默认设备身份 | 待实际 pytest nodeid 核验 | 按声明的 Service/Task/设备及点表关联校验运行身份 |
| UR-05 / GW-SC-005-S03 | Configuration 当前运行配置引用缺失或非法 | `test_gateway_config_missing_identity`（nodeid 待核验） | 显式 Reload 拒绝，原运行配置保持有效 |
| UR-02 / GW-SC-008-S03 | Server 异常退出、desired START 与手动 STOP | `test_gateway_server_restart_policy` | START 自动恢复；STOP 不自动恢复；无重复监听 |
| UR-03 / GW-SC-003-S02 | 同一工业客户端连续两次写入相同命令值 | `test_gateway_repeat_same_value_write` | 产生两个不同写入事件，分别依映射处理 |
| UR-03 / GW-SC-003-S03 | 已映射控制跨设备目标与 请求级写回调能力缺失 | `test_gateway_control_mapping_guard` | 配置拒绝；不能让无请求级写回调的控制字段正常启用 |
| UR-01 / GW-SC-001-S03 | UpdateVariables 混合合法与非法条目 | `test_gateway_partial_update_results` | 逐项响应，合法项生效、非法项不修改；不回滚全部 |
| UR-01 / GW-SC-001-S03 | 多寄存器变量更新与同时读取 | `test_gateway_no_torn_variable_read` | 单变量读值无新旧寄存器撕裂；不同变量不要求原子快照 |
| UR-01 / GW-SC-001-S02 | 无 lease_token，且目标当前无人认领 | `test_gateway_requires_lease_for_unclaimed_target` | 按第 7 章专用 Proto 契约必须拒绝，变量及审计状态不改变；不得将“无竞争”作为绕过 ClaimTargets 的条件 |
| UR-01 / GW-SC-001-S02 | token 伪造、过期或未覆盖请求全部目标 | `test_gateway_requires_matching_lease_for_full_batch` | 全批拒绝，零变量改变；已合法占用的无关目标不受影响 |

上述标识为设计追溯标识，实际执行测试函数与测试文件可按当前代码实现组织，必须由验收报告映射；不能把示例标识当作已存在文件，也不能以设计矩阵代替执行证据。

### 10.6.4 执行命令与质量门禁

```bash
# 模块完整测试与按范围执行
pytest src/industrial_gateway/t
python -m pytest src/industrial_gateway/t -m 'module and functional' -q
# 专题/场景筛选（标记注册后使用）
python -m pytest src/industrial_gateway/t -m 'module and functional' -q
ruff check src/industrial_gateway src/industrial_gateway/t
ruff format --check src/industrial_gateway src/industrial_gateway/t
mypy src/industrial_gateway
lint-imports
```

上述命令用于后续变更复测。


#### 10.6.4.1 内部 gRPC 适配范围

遵从《wind-hub 总体逻辑架构设计》§4.5 的统一内部通信规则：内部 gRPC 不启用 TLS/客户端证书；在受控隔离网络中通信，敏感查询及变更/控制操作使用经服务端验证的受控令牌。实现不得引入与冻结安全边界冲突的跨模块 mTLS 或双向证书依赖。模块特有的租约、可信恢复证明、幂等、鉴权及审计约束不得因传输层简化而取消。


### 10.6.5 需求与接口验收补充矩阵

<p class="table-caption">表 10-12 归并需求—测试验收矩阵</p>

| 需求/场景 | 设计测试 | 验收判据 | 执行状态（独立验收填写） |
|---|---|---|---|
| UR-01 / GW-SC-001 | 数据映射更新与异常质量（主流程、边界、异常和恢复） | 真实输入与实际输出一致；错误及副作用符合第一章与第七/九章 | 由独立验收填写 |
| UR-02 / GW-SC-002/008 | 协议 Server 启停和安全连接（主流程、边界、异常和恢复） | 真实输入与实际输出一致；错误及副作用符合第一章与第七/九章 | 由独立验收填写 |
| UR-03 / GW-SC-003 | 命令写入及 Commander 闭环（主流程、边界、异常和恢复） | 真实输入与实际输出一致；错误及副作用符合第一章与第七/九章 | 由独立验收填写 |
| UR-04 / GW-SC-004/006/007 | 统一 gRPC、诊断指标及异常（主流程、边界、异常和恢复） | 真实输入与实际输出一致；错误及副作用符合第一章与第七/九章 | 由独立验收填写 |
| UR-05 / GW-SC-005 | 配置获取与 Reload 原子切换（主流程、边界、异常和恢复） | 真实输入与实际输出一致；错误及副作用符合第一章与第七/九章 | 由独立验收填写 |
| UR-06 / GW-SC-008 | 进程生命周期与故障恢复（主流程、边界、异常和恢复） | 真实输入与实际输出一致；错误及副作用符合第一章与第七/九章 | 由独立验收填写 |
| Common 接口 | 参数化验证九项目标 RPC（含 Watch 强类型 `service.status`、首帧/变化/Gap/取消及权限）；`GetConfig` 与 `ReloadConfig` 实际生效配置及全局 Hash 一致 | 正式 Proto、Stub、服务端注册及全部客户端一致，且不将候选配置冒充生效 | 由独立契约验收记录 |
| 生命周期 | 正常启停、并发重启、依赖失效及在途任务恢复 | 不伪报 READY；未结算操作无非法重试；资源所有权一致 | 由独立验收填写 |

本矩阵是文档设计与测试条件，不代表生产代码、真实环境或 Claude 独立测试已经通过；执行结果必须以实际 SHA、pytest nodeid 和证据分别填报。

## 附录 AR112 控制链路追溯与安全边界

G2 在物理写前把预置执行身份、调用方、请求摘要及模型原代次持久化。查询核对原绑定，缺卷、错卷、错代次或冲突不能由新模型补证。G1 对外部 DCEMS 只提供实际可见的接收、提交及结果，厂商内部留空。

正式原卷验证在隔离部署前置阶段生成卷标识，由部署侧独立保存并以 WIND_HUB_GATEWAY_EXECUTION_ID 传入 G2。启用绑定后只读写已有执行库，每次打开均核对卷标识，缺库、错卷、缺表或空标识拒绝。未配置绑定的开发实例只能取得未验证的卷资格。卷标识只证明库身份，不能替代防回滚和逐命令代次核验。

## 附录 AR132 双场联验与可靠交付

两场均将三条 G2 路由绑定到同一物理场景。A 场保留 G1 三路隔离入口，B 场禁用 G1 控制。无功指令、设定回读及实际无功量各自独立映射，验证点类型、单位、正负方向和控制权限。

## 附录 AR142 双场测试与恢复核验

DCEMS 经 G1 提交普通命令不附加操作策略号，不冒用 EM 身份。以原请求号关联 Commander 结果、设定回读和独立设备实际量。反馈授权由 Commander 端核验，禁止据反馈重新下发。

## 附录 AR242 G2 并发与切换

同一网关实例内同设备写入串行，跨设备允许并行。重复请求共享执行结果，不重复安装。排队出列重新核对原始截止。重载及停止与在途写互斥，取消 RPC 等待不释放尚未收束的执行所有权。切换后旧配置请求不得进入新设备映射。
