<h1 class="title">Sink Service 软件设计</h1>

<p class="subtitle">v2_30 · 20261224 · Sink Service 软件设计</p>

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
    - 1.1.1 UR-01 实时数据派发
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 历史数据派发
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 Delivery 管理
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 派发运行指标周期统计
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 UR-05 配置获取、安全生效与回滚
      - 1.1.5.1 基本信息与触发方式
      - 1.1.5.2 业务流程
      - 1.1.5.3 业务规则
      - 1.1.5.4 关键约束
      - 1.1.5.5 可配置参数
      - 1.1.5.6 异常及处理
    - 1.1.6 UR-06 gRPC 公共与专属服务接口实现
      - 1.1.6.1 基本信息与触发方式
      - 1.1.6.2 业务流程
      - 1.1.6.3 业务规则
      - 1.1.6.4 关键约束
      - 1.1.6.5 可配置参数
      - 1.1.6.6 异常及处理
    - 1.1.7 UR-07 服务进程生命周期与安全恢复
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
    - 2.2.1 SINK-UC-01 将实时样本派发到 Redis/Modbus/Gateway
      - 2.2.1.1 SINK-SC-002 启动 Delivery 并建立输出
      - 2.2.1.2 SINK-SC-003 停止 Delivery 并释放共享资源
      - 2.2.1.3 SINK-SC-004 实时样本按策略派发
      - 2.2.1.4 SINK-SC-011 故障隔离与目标恢复
    - 2.2.2 SINK-UC-02 可靠历史交付、确认及故障恢复
      - 2.2.2.1 SINK-SC-005 历史样本可靠交付
      - 2.2.2.2 SINK-SC-010 异常退出后恢复和重新交付
      - 2.2.2.3 SINK-SC-012 查询死信状态并交接外部运维
    - 2.2.3 SINK-UC-03 配置与 Delivery 生命周期安全管理
      - 2.2.3.1 SINK-SC-001 首次部署启动并就绪
      - 2.2.3.2 SINK-SC-007 配置提交、Reload 与 Delivery 安全切换
      - 2.2.3.3 SINK-SC-008 正常停止服务
      - 2.2.3.4 SINK-SC-009 重启加载新配置
    - 2.2.4 SINK-UC-04 获取运行指标并诊断交付故障
      - 2.2.4.1 SINK-SC-006 查询服务、Sink、Delivery 和指标
      - 2.2.4.2 SINK-SC-013 诊断数据派发链路
      - 2.2.4.3 SINK-SC-014 初始化并周期生成派发指标
  - 2.3 关键业务交互
  - 2.4 用例覆盖检查
- 3. 逻辑视图
  - 3.1 模块设计（含 Level 1 DFD）
  - 3.2 领域数据模型
    - 3.2.1 组件结构和进程边界
    - 3.2.2 静态多实例逻辑边界
    - 3.2.3 批量处理组件边界
    - 3.2.4 Delivery、Consumer 与目标关系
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
    - 4.4.1 跨进程资源边界
    - 4.4.2 单实例资源预算
    - 4.4.3 Reliable 设备级并发执行模型
  - 4.5 资源管理与故障恢复
- 5. 开发视图
  - 5.1 工程目录结构
  - 5.2 分层职责及对应测试
  - 5.3 静态依赖方向与端口实现
  - 5.4 运行时组件与源码责任映射
- 6. 物理视图（部署视图）
  - 6.1 部署拓扑及网络依赖
  - 6.2 部署身份与重建约束
- 7. 对外接口与通信契约
  - 7.1 接口分类与责任
  - 7.2 专用接口契约
    - 7.2.1 专用结果和副作用
    - 7.2.2 专用接口完整字段、约束与执行边界
    - 7.2.3 共用 SampleBatch v4 输入及四类目标输出
  - 7.3 公共接口实现和错误映射
  - 7.4 关键接口时序
- 8. 专题技术设计
  - 8.1 数据交付全链路
  - 8.2 关键问题与性能瓶颈
  - 8.3 批量消息接收与校验
  - 8.4 来源筛选、测点路由与 Delivery 派发
  - 8.5 Realtime 最新值缓存与输出调度
  - 8.6 Reliable 消息确认与重复处理
    - 8.6.1 源批确认与故障分类
    - 8.6.2 确认顺序与续约
    - 8.6.3 下游重复处理契约
  - 8.7 Kafka 高吞吐批量交付
    - 8.7.1 设备批编码
    - 8.7.2 Kafka Builder 与 Future 索引
  - 8.8 设备顺序与有界写入并发
  - 8.9 交付故障、历史补发及配置切换
    - 8.9.1 失败恢复与积压调度
    - 8.9.2 DLQ 容量与外部重放
    - 8.9.3 Durable 过滤及配置代切换
  - 8.10 Sink Adapter 能力与输出映射
    - 8.10.1 四类 Adapter 的确认、并发及幂等契约
      - 8.10.1.1 四类输出的可编码映射契约
      - 8.10.1.2 批量 Adapter 写入预算
      - 8.10.1.3 Kafka 设备级并发写入契约
      - 8.10.1.4 Kafka Reliable 批量 Adapter 接口与结果映射
      - 8.10.1.5 三级转换和对外数据包格式
      - 8.10.1.6 Kafka JSON v3 完整设备记录的 Wire 契约
    - 8.10.2 输出点映射与冲突规则
    - 8.10.3 现行约束：故障和运行状态
  - 8.11 安全、可观测性与运行指标
    - 8.11.1 管理面身份与授权
    - 8.11.2 操作审计和普通指标
    - 8.11.3 指标、窗口与失效性
      - 8.11.3.1 单实例容量观测（性能测试专用）
      - 8.11.3.2 P99 有界加权近似与跨进程聚合
    - 8.11.4 链路诊断证据与安全边界
    - 8.11.5 指标与诊断
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
  - 9.3 配置模型与完整性
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 SINK-TC-01 将实时样本派发到 Redis/Modbus/Gateway
    - 10.2.2 SINK-TC-02 可靠历史交付、确认及故障恢复
    - 10.2.3 SINK-TC-03 配置与 Delivery 生命周期安全管理
    - 10.2.4 SINK-TC-04 获取运行指标并诊断交付故障
  - 10.3 非功能验收与能力探索
    - 10.3.1 单实例参考负载和完整性目标
      - 10.3.1.1 参考负载成立条件
    - 10.3.2 专项真实链路、可靠性及能力探索工况
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求


> **AR161 冻结修订 · 2026-12-25**　以下约束替代本文件涉及旧采集双通道、逐点 JSON、采样日志及固定镜像版本的条款。其余约束继续有效。跨模块定义以总体架构、Common 接口及 Configuration 任务定义为准。
>
> 实时与可靠消费者独立运行，按采集任务精确路由。重试不刷新采样时标，不得再次触发过期控制。按分发任务投影，Kafka 以分发任务识别有序数组，保留设备分区键。确认 Kafka 成功后才确认 JetStream。来源代次、目标绑定、写入证明及恢复审批继续生效。历史未决责任独立核对，禁止自动清除或跨代补投。

> **AR172 冻结修订 · 2026-12-26**　同主题冲突条款以本段为准。
>
> 按服务、来源流和消费者代际、序号、分发任务、目标集群及主题代际逐项核对。相同消费者在一个结算窗口内不得混用来源代际。只读核对报告不能授权恢复。时间差不设容差，不得以查询为空证明未写入。保留独立审批及原键恢复边界。转速换算 rad_s_to_rpm 只接受 radian_per_second 量纲。

> **AR182 冻结修订 · 2026-12-26**　2.5.0 同主题条款以本段为准。
>
> 分发先核实来源及完整帧，再按采样槽和倍数选择，最后按冻结点组投影。未选槽不创建目标写入责任，独立计数后确认来源。选中槽沿用目标证明及原代围栏，未知结果严禁自动重投。启动时校验目标可达性，未开始 I/O 的失败可重试。无法证明释放时保留围栏。离线时序仅使用有界缓冲，溢出显式计数。

# 1. 软件需求

## 1.1 原始需求

<p class="table-caption">表 1-1 Sink Service 业务需求总表</p>

| 编号 | 业务需求 | 业务目标 | 触发方式 |
|---|---|---|---|
| UR-01 | 实时数据派发 | 按策略输出最新且未过期的采样，原样保留质量标志 | 消息、周期、状态 |
| UR-02 | 历史数据派发 | 持久消费并至少一次交付历史采样，支持故障恢复 | 消息、状态 |
| UR-03 | Delivery 管理 | 独立启停和管理 Delivery 的期望/实际状态 | API、生命周期、状态 |
| UR-04 | 派发运行指标周期统计 | 初始化统计状态，记录基础数据并周期计算指标快照 | 生命周期、事件、周期 |
| UR-05 | 配置获取、安全生效与回滚 | 从 Configuration 获取完整 DTO 和全局 Hash，显式 Reload 安全应用或拒绝 | API、状态、生命周期 |
| UR-06 | gRPC 公共与专属服务接口实现 | 实现九项 Common、四项专用 RPC 和授权、状态、指标、事件、诊断 | API、生命周期 |
| UR-07 | 服务进程生命周期与安全恢复 | 冷启动、三进程协作、安全停止和故障恢复 | 生命周期、状态 |

首版 Sink 必须支持四种交付目标：Redis Client、Modbus TCP Server、Industrial Gateway gRPC Client（均只允许 Realtime）以及 Kafka Producer（只允许 Reliable）。不支持 TDengine、MQTT、IEC 104。目标采用 `SampleBatch(schema_version=4)` 双通道批量契约；Sink 须按目标契约与 Collector 联调，未验证的联调结果不得标记为 PASS。Realtime 经 NATS Core、Reliable 经 JetStream，质量标志不得被改变。

### 1.1.1 UR-01 实时数据派发

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-2 UR-01 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | NATS Core 消息生产者（Collector）；周期定时器非外部请求方 |
| 触发方式（Trigger） | 消息：实时样本到达；周期：按 Delivery 输出/保底周期；状态：目标恢复后重试未过期最新值 |
| 输入（Input） | 批量实时样本（Contracts §7.2.1 目标同步 SampleBatch）、来源规则、逐测点有效期、Delivery 输出策略 |
| 反馈（Response） | 不逐条应答 Core 消息；通过状态、指标与事件查询派发结果 |
| 目标方（Destination） | 已绑定的 Redis、Modbus TCP Server 或 Industrial Gateway（Realtime）；Kafka 不属于本实时用例 |
| 业务输出（Output） | 未过期的最新值及原始质量、时间、测点身份 |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A[/"实时消息 / 周期到时 / 目标恢复"/] --> B{"Delivery 期望 START 且实际允许派发?"}
 B -->|否| X["不派发；登记原因"]
 B -->|是| C{"消息结构、来源及测点匹配?"}
 C -->|否| X
 C -->|是| D{"样本是否过期?"}
 D -->|是| EX["丢弃并计入过期指标"]
 D -->|否| E["按测点更新最新缓存，保留质量标志"]
 E --> F{"达到周期 / 变化 / 保底条件?"}
 F -->|否| W["保留最新值等待调度"]
 F -->|是| G{"写入前仍未过期且有安全 I/O 额度?"}
 G -->|否：过期| EX
 G -->|否：额度不足| W
 G -->|是| H["向 Sink 输出值及质量信息"]
 H --> I{"目标明确确认成功?"}
 I -->|是| J["更新成功输出基准与指标"]
 I -->|明确失败| W
 I -->|结果不确定| U["保留 I/O 所有权与冲突保护"]
```

<p class="figure-caption">图 1-1 UR-01 实时数据派发业务活动图</p>

#### 1.1.1.3 业务规则

**模块边界：** 从 NATS Core/JetStream 消费 Collector 的实时/可靠 SampleBatch，按 task_delivery 派发到 Gateway1 工业目标、Redis 或 Kafka，并对每个目标执行对应的可靠性与质量规则。


**业务功能：** 实时 Writer、可靠 Writer、输出映射与数据类型/单位转换、JetStream 确认、Kafka Broker ACK、DLQ、重试/退避/背压、目标可用状态；Gateway 与 Redis 是实时出口，Kafka 是历史可靠出口。


**R01-01 时效算法。** `sample_time` 为具有时区的事件时间；实时有效期为 `sample_time + max_staleness_ms`，在缓存入列与写前按当前 UTC 时刻判定：`now >= deadline` 为过期；时钟偏差与未来时间拒绝阈值以配置契约为准，不得将无效时间解释为最新。

**R01-02 新旧比较。** 同 `delivery_id/device_id/point_id` 按 `sample_time`、稳定 `sample_id` 判定更新；较早样本不能覆盖较新样本；完全重复 `sample_id` 不产生新的业务版本。

**R01-03 变化判定。** 数值量以最近一次**明确成功**输出值为基准。设当前值为 $x$，基准值为 $x_0$，绝对阈值为 $a$，相对阈值为 $r$，启用的判定条件分别为：

$$
|x-x_0|\ge a
$$
<p class="formula-caption">式（1-1）绝对变化判定</p>

$$
\frac{|x-x_0|}{|x_0|}\ge r,\qquad |x_0|>0
$$
<p class="formula-caption">式（1-2）相对变化判定</p>

两个条件中任意一个已启用且满足即判定变化。基准为零时不计算相对变化；首次无基准直接判定变化；非数值按值不等判定；质量标志改变必定视为变化。保底周期自最近一次**成功确认**起算；禁用的阈值不得以零阈值参与判断。

**R01-04 输出契约。** 质量 `good/bad/uncertain` 原样保留，质量不参与过期过滤；Redis/Kafka 输出包含测点身份、时间、值、质量、`sample_id`；Gateway 仅按正式 RPC 支持的变量 ID 和 ScalarValue 更新，不声称保存时间、质量或 sample_id；Modbus Server 必须定义明确的质量关联寄存器或映射，否则相关 Delivery 配置校验失败。


#### 1.1.1.4 关键约束

<p class="table-caption">表 1-3 UR-01 非功能约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 性能与容量 | 单实例 Realtime 参考负载：30 台 × 100 点/台 × 10 Hz，对应 300 输入批/s、30000 值/s；与 Reliable 共载测量，优先采用连续 600 s 稳态窗口，报告实际确认值/s、输出频率、覆盖/丢弃及参考达成率；不以参考值不足单独判 FAIL，参见 §10.3.1、§10.3.1。 |
| 缓存与背压 | Realtime 每 Delivery 按测点去重，默认最多 10000 个最新点（与配置第 9 章一致）；满载时拒绝新增键而不驱逐已有键；已存在键覆盖。所有丢弃或拒绝计数，内存不随持续输入无限增长。 |
| I/O 安全 | 每 Delivery 默认最多 1 个在途写入，UNKNOWN 未收敛持续占有额度；调度不重入。 |
| 可靠性与错误 | 目标拒绝、重试、UNKNOWN 分别报告；目标质量映射缺失时在配置阶段报错。 |
| 可观测性 | 每次派发结果关联 delivery_id、sink_id、sample_id 且不写入敏感凭据。 |

#### 1.1.1.5 可配置参数

实时 Redis/Modbus/Gateway 目标、设备点组与质量规则来自已生效 Delivery 配置；具体类型、单位、默认值和生效方式取第 8～10 章现有契约，本节不引入未经批准的新参数。

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-4 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| SINK-UR01-E01 | 输入与依赖 | 目标不可达 | 相应 Delivery 失败但不虚报成功 | 目标恢复 | `SINK-SC-004-E01` |
| SINK-UR01-E02 | 可靠性与并发 | 共享目标拥塞 | 隔离背压，不拖垮其他通道 | 资源恢复 | `SINK-SC-004-E02` |

### 1.1.2 UR-02 历史数据派发

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-5 UR-02 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | JetStream durable Consumer（自动消息投递），没有人工请求方 |
| 触发方式（Trigger） | 消息：JetStream 投递；状态：目标恢复、Consumer 恢复、退避期限到达 |
| 输入（Input） | JetStream 持久化批量历史消息、逐测点来源条件、批次及原始消息身份 |
| 反馈（Response） | ACK/NAK/InProgress 等确认行为；状态、指标及错误可查询 |
| 目标方（Destination） | 可靠目标 Sink；永久错误的 DLQ Stream |
| 业务输出（Output） | 历史原始样本；必要时输出带错误和源标识的死信 |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A[/"JetStream durable 消息 / 恢复信号"/] --> B{"消息格式与来源责任可判定?"}
 B -->|合法且不匹配| SK["安全跳过并 ACK"]
 B -->|无法判定/永久错误| DL["发布 DLQ 并等待持久确认"]
 B -->|匹配| C["按 Delivery 顺序写入目标"]
 C --> D{"目标结果"}
 D -->|明确成功| ACK["ACK 原消息"]
 D -->|临时不可达| R["保留未确认消息并退避"]
 D -->|结果不确定| U["等待底层 I/O 安全收敛"]
 U --> R
 R --> E{"目标恢复且有补发空闲额度?"}
 E -->|否| R
 E -->|是| C
 D -->|永久性不可处理| DL
 DL --> F{"DLQ PubAck 已确认?"}
 F -->|是| ACK
 F -->|否/容量耗尽| H["不 ACK；阻塞该消息并告警"]
```

<p class="figure-caption">图 1-2 UR-02 历史数据派发业务活动图</p>

#### 1.1.2.3 业务规则

**R02-01 结果分型。** `CONFIRMED`（目标确认，ACK 原消息）、`TRANSIENT`（保留原消息等待）、`PERMANENT`（持久化 DLQ 后 ACK）、`UNCERTAIN`（保持 I/O 所有权、冲突保护和未确认状态）；未知禁止归入明确失败或成功。

**R02-02 ACK 和死信。** 原始消息的 ACK 只能发生在目标明确成功或 DLQ 已获持久 PubAck 之后；DLQ 发布不明、容量耗尽、原始消息责任归属不明一律不 ACK。

**R02-03 补发与去重。** 以稳定 `sample_id` 保留业务关联；同 Delivery 的历史消息保持接收顺序、至少一次；重复投递可能重写目标，必须通过 Adapter 能力及下游契约说明幂等边界，不能把 Kafka 生产者幂等误称为跨系统恰好一次。

**R02-04 恢复调度。** 恢复积压只在目标空闲额度下限速运行，当前实时写入先占用可用额度；跨进程不能依靠进程内锁宣称实现同一目标的绝对优先权。


**R02-05 受控设备级并发。** 在一个 Reliable 进程内，允许不同设备的独立 Reliable Delivery 并发执行；每个 Delivery 仅持有一个未收敛拉取批次，同设备按源序组批。仅当每个 Delivery 的 `RuntimeDeliveryTask.device_group` 解析为恰好一个有效设备、同一物理目标的设备来源互斥、共享 Sink 能力与并发额度经验证时，才允许启用。多设备 Delivery 共用一个 Durable，批内按设备分组并受共享额度约束。启用条件、Kafka 设备级顺序与 Durable 迁移按 §2.2.1.2、§8.8 执行。批次间串行。

#### 1.1.2.4 关键约束

<p class="table-caption">表 1-6 UR-02 非功能约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 可靠性 | 原消息在目标明确成功或 DLQ 获持久 PubAck 前 ACK 次数必须为 0；故障重试无限时仍受 Broker 保留容量和期限约束，不保证无限保存。 |
| 背压与性能 | 单实例 Reliable 参考负载：30 台 × 500 点/台 × 10 Hz，对应 300 输入批/s、150000 值/s；与 Realtime 共载测量，优先采用连续 600 s 稳态窗口，报告实际目标确认值/s、积压增长率和参考达成率；参考值不足不单独判 FAIL，超出实测稳定能力的持续输入不得宣称可长期稳定运行。每 Delivery 默认逻辑写入并发 1；实际 ACK pending 和重放速率不得突破配置值，超限时暂停拉取而非丢弃可靠数据。 |
| I/O | UNKNOWN 安全收敛之前释放底层操作所有权的次数必须为 0。 |
| 审计 | DLQ 记录源消息 ID、原因、发生时刻及可查位置，脱敏。 |

#### 1.1.2.5 可配置参数

历史 Kafka/Storage 投递、ACK、重试、DLQ 与顺序由任务配置决定；具体类型、单位、默认值和生效方式取第 8～10 章现有契约，本节不引入未经批准的新参数。

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-7 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| SINK-UR02-E01 | 输入与依赖 | ACK 未确认 | 保留待确认消息而不伪报持久 | 确认恢复 | `SINK-SC-005-E01` |
| SINK-UR02-E02 | 可靠性与并发 | 消息重放重复或乱序 | 按身份与顺序规则恢复 | 核实消费结果 | `SINK-SC-005-E02` |

### 1.1.3 UR-03 Delivery 管理

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-8 UR-03 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 授权 CLI、运维平台及自动化管理客户端 |
| 触发方式（Trigger） | API：StartDelivery/StopDelivery；生命周期：启动加载；状态：Watchdog 恢复 START |
| 输入（Input） | delivery_id、业务请求的 expected_revision、当前活动配置允许的任务运行态 |
| 反馈（Response） | OperationResult 的受理、期望状态、实际状态、版本和错误 |
| 目标方（Destination） | Main 配置管理及相应 Realtime/Reliable 子进程的 Delivery 与 Sink |
| 业务输出（Output） | 启动或停止该 Delivery 的派发行为 |

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A[/"启停请求 / 进程恢复信号"/] --> B{"身份、Delivery、版本合法?"}
 B -->|否| X["拒绝并返回错误/冲突"]
 B -->|是| C{"请求期望状态"}
 C -->|START| D["验证活动 DTO 已允许 START，运行态 IPC 启动并取得 Sink 引用"]
 D --> E{"初始化与消费成功?"}
 E -->|是| J["返回期望与实际 RUNNING"]
 E -->|否| F["保留期望 START，报告 FAILED/DEGRADED"]
 C -->|STOP| G["按活动配置运行态 IPC 停止新消费；持久 STOP 由管理端预先提交并显式 Reload"]
 G --> H{"在途 I/O 安全收敛?"}
 H -->|否| I["返回 STOPPING/未收敛"]
 H -->|是| K["释放引用，必要时关闭共享 Sink"]
 K --> L["返回 STOPPED"]
```

<p class="figure-caption">图 1-3 UR-03 Delivery 管理业务活动图</p>

#### 1.1.3.3 业务规则

**R03-01 状态模型。** Main 通过有界 IPC 执行启动和停止、核对子进程实际状态；IPC 超时只能报告尚未收敛。区分持久 `desired_state`（START/STOP）与实际 `runtime_state`（初始化、运行、退化、停止中、停止、失败）；两者不得互相代替，Stop 只在安全收敛后返回实际 STOPPED。 `DEGRADED` 仅表示仍有运行所有权、但已检测到暂态源/目标故障；`FAILED` 表示启动、停止或收敛操作明确失败。故障消除后可由原运行态重新呈现 `RUNNING`，不得将退化误判为资源已释放。

**R03-02 共享资源所有权。** 共享 Sink 以稳定身份键管理引用；最后一个 Delivery 引用释放且 I/O 已安全收敛后才可关闭目标连接；正在进行的操作不能因上层取消失去所有权。

`DeliveryPoint` 是 Application 的业务值对象，不包含 Kafka/Redis 的目标协议 JSON 字段构造和序列化。目标 Kafka JSON v3 与 Redis Value 由各自 Outbound Adapter 实现，Kafka 遵循 本章 §8.10.1.6 的 Kafka JSON v3 契约，Redis 遵循自身契约及 Golden Data 验收，不要求新格式字节等同旧格式；Reliable 与 Realtime 的序列化均不得回流到 Domain/Application。

**物理目标隔离竞态。** 物理目标隔离状态必须在等待全局/目标额度后、开始原生写入之前重新核对；目标在等待期间变为 unsafe 时不得提交原生 I/O。关闭 Adapter 为异步过程，关闭期间或关闭完成前若发生未决 I/O 取消，必须保留物理隔离与引用占有，不能删除池条目或重建目标绕过 fencing。

同一进程中多个 Sink ID 即使指向不同 Topic、Namespace、Gateway 逻辑身份或 Modbus Unit，只要共享同一已配置物理服务端点，必须共用目标并发额度与取消后隔离状态。逻辑 Sink ID 仅用于实例引用；目标配额身份按协议类型与物理端点形成。取消原生 I/O Task 不等于其外部副作用已经停止：此时额度不得回收，目标进入隔离状态，后续通过其他 Sink ID 也不得继续提交；只有可靠的 I/O 终止证据或外部 fencing 可以解除隔离。具体进程外或不同地址别名指向同一目标的并发协调不由进程内锁保证，部署必须显式保证唯一物理目标身份与控制权边界。


**Redis 会话隔离。** 单实例 Redis 的每个写入器使用独立会话键。在认证并选定数据库后，写入器为新连接写入随机令牌。每次批量脚本在同一原子操作内先核验令牌，再执行原有版本比较、质量与绝对过期处理。令牌缺失或不一致时拒绝整批。会话键设置有限过期时间，写入时续期。回执丢失后保留原生配额并暂停该物理端点的新准入，直至同库新令牌得到确认。此后旧脚本无法再写入，原批结果仍为 UNKNOWN，不计成功，实时通道继续处理新鲜样本。断开连接、PONG 和本地计时均不能单独解除隔离。此机制不授权跨实例接管。

**R03-03 静态归属。** CLI/Web UI 在部署前将完整 Delivery 及其 Sink 引用分配到指定配置域。实例仅执行本地显式配置中的 Delivery，不需要知道其他实例数量及拓扑。任何时刻同一 Delivery 及可能冲突的物理 Sink 只能有一个活动写入所有者；跨实例转移须先停止旧所有者、确认底层 I/O 安全结束，再提交并启动新所有者。无法确认安全结束时拒绝切换，不能通过重新启动冒险接管。


#### 1.1.3.4 关键约束

<p class="table-caption">表 1-9 UR-03 非功能约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 可靠性 | 手动 STOP 后自动恢复次数必须为 0；持久化失败后启动次数必须为 0；同一 Delivery 状态写入并发数不得超过 1。 |
| I/O | 共享 Sink 引用数或未收敛 I/O 数大于 0 时，强制关闭次数为 0；每 Delivery 写入默认并发 1。 |
| 审计 | 记录可信调用方、操作目标、版本与结果。 |

#### 1.1.3.5 可配置参数

Delivery ID、设备组、点组、使能与输出端点由 Configuration 管理；具体类型、单位、默认值和生效方式取第 8～10 章现有契约，本节不引入未经批准的新参数。

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-10 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| SINK-UR03-E01 | 输入与依赖 | 非法或禁用 Delivery | 拒绝启动而不影响其他 Delivery | 合法配置重新应用 | `SINK-SC-002-E01` |
| SINK-UR03-E02 | 可靠性与并发 | 启停竞争 | 串行化转换并安全释放资源 | 旧操作完成 | `SINK-SC-002-E02` |

### 1.1.4 UR-04 派发运行指标周期统计

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-11 UR-04 基本信息</p>

| 字段 | 内容 |
|---|---|
| 请求方（Requester） | 不适用（自动触发）；启动阶段由服务进程生命周期驱动 |
| 触发方式（Trigger） | 生命周期：服务初始化或运行配置变更；状态：派发操作完成或运行状态变化；周期：`metrics_compute_interval_ms` 到期 |
| 输入（Input） | 统计配置、接收及交付计数、执行耗时、丢弃/重投/DLQ 记录、运行状态变化 |
| 反馈（Response） | 不适用；初始化失败以服务健康和事件暴露 |
| 目标方（Destination） | 本进程内存统计快照，供 `GetMetrics` 查询 |
| 业务输出（Output） | 带窗口、样本覆盖时长和计算时间的最新统计快照；异常事件按现有事件机制记录 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A(["统计组件初始化 / 统计配置变更"]) --> B["加载并校验统计周期、窗口和资源上限"]
    B --> C{"统计配置有效?"}
    C -->|否| X["记录配置错误，统计组件 NOT_READY"]
    C -->|是| D["初始化本进程累计计数为 0、空窗口、快照 NOT_READY"]
    D --> E["启动非重入周期统计任务"]
    P["派发操作完成或运行状态变化"] --> Q["记录计数、耗时及状态变化"]
    Q -.-> T[("有界时间窗口基础数据")]
    E --> F["等待统计周期到达"]
    F --> G["读取窗口内基础数据及实际覆盖时长"]
    T -.-> G
    G --> H[["计算窗口指标（见 R04-02～R04-06）"]]
    H --> I["原子替换统计快照，标注计算时间与覆盖时长"]
    I --> F
```

<p class="figure-caption">图 1-4 UR-04 指标初始化、基础记录和周期计算业务活动图</p>

#### 1.1.4.3 业务规则

**R04-01 统计对象与计数时机。** 指标按 **Delivery** 独立累计；计数单位必须区分“样本条数”和“目标 I/O 尝试次数”。五项累计计数定义如下。

<p class="table-caption">表 1-12 R04-01 累计计数器的唯一计数口径</p>

| 指标 | 计量对象 | 递增时机 | 重复投递、重试与边界 |
|---|---|---|---|
| `received_total` | 样本条 | 成功解码且交给本 Delivery 时 +1 | JetStream 再次投递并再次进入本 Delivery 时再次 +1 |
| `delivered_total` | 逻辑交付次（指标单位为条） | 一次交付执行取得目标明确成功确认时 +1 | 同一次执行中的重复确认不再计数；重新投递形成的新执行若成功可再次 +1 |
| `failed_total` | I/O 尝试次 | 目标 I/O 一次尝试**明确失败**时 +1 | 同一样本的首次失败和重试失败分别计数；未收敛的 UNKNOWN 不计数 |
| `dropped_total` | 样本条 | Realtime 样本因过期、最新值覆盖或缓存上限被最终放弃时 +1 | 每条被放弃的缓存样本只计一次；Reliable 待重投消息不算丢弃 |
| `dead_letter_total` | 样本条 | Reliable 消息成功持久化写入 DLQ 并取得确认时 +1 | DLQ 写入失败不计数，也不得 ACK 原消息 |

`bad`、`uncertain` 是样本质量标志，不是 I/O 失败或丢弃条件。以上累计值由业务操作即时更新；周期任务读取基础数据，计算窗口指标。**不同计量对象的计数器不能简单相加，也不要求守恒。**

**算例 R04-01-A：单个 Reliable Delivery 接收 100 条样本。** 假设统计初值均为 0，所有消息均首次交付到本 Delivery，其中：

1. 90 条首次 I/O 成功；
2. 5 条首次 I/O 明确失败，随后各重试一次并成功；
3. 3 条首次 I/O 明确失败，仍等待后续重投；
4. 2 条经业务校验判定为永久无效，未执行目标 I/O，已成功持久化进入 DLQ。

得到以下可直接验算的增量：

<p class="table-caption">表 1-13 UR-04 派发运行指标周期统计：业务规则</p>

| 指标 | 算例结果 | 计算依据 |
|---|---:|---|
| `received_total` | 100 条 | 100 条首次进入 Delivery |
| `delivered_total` | 95 条 | 90 条首次成功 + 5 条重试成功 |
| `failed_total` | 8 次 | 5 次首次失败 + 3 次首次失败 |
| `dropped_total` | 0 条 | Reliable 不按实时丢弃机制处理 |
| `dead_letter_total` | 2 条 | 2 条获得 DLQ 持久化确认 |

此时还有 **3 条待重投**，但不能仅凭以上五个累计计数推断所有积压：其他时刻可能存在重复投递、多个在途 I/O 或外部消费者积压。若这 3 条随后重新投递，`received_total` 还会按实际再次接收计数。

**计量单位补充。** 一次批量输出包含 500 个 `float32` 数值，不等于 500 次目标 I/O；若该批由 500 条测点样本组成，则样本计数按 500 条，实际 I/O 尝试次数取决于 Adapter 的批量写入行为。指标 `failed_total` 仅计明确失败的目标 I/O 尝试，而非批内每个数值。跨 Delivery 合并的 Kafka 物理尝试仅归属该 Builder 首个源片段所在 Delivery；各 Delivery 的测点交付与错误仍按原始请求独立归属。

**R04-02 统计窗口、初始化及计算周期。** 设统计时刻为 $t$，纪元创建时刻为 $t_0$，配置的窗口长度为 $W$（秒），则有效窗口和覆盖时长定义为：

$$
\mathcal W(t)=(\max(t_0,t-W),t]
$$
<p class="formula-caption">式（1-3）有效统计窗口</p>

$$
T(t)=\min(W,t-t_0)
$$
<p class="formula-caption">式（1-4）统计窗口覆盖时长</p>

其中 $t$、$t_0$ 均由单调时钟换算为秒，$W>0$；事件按动作完成时间归入半开窗口。周期调度使用单调时钟，对外计算时间使用 UTC。

首次启动、进程重启或统计周期/窗口配置更改时，创建新统计纪元：累计计数清零、窗口为空、快照标记 `NOT_READY`。**第一个统计周期到达时即执行计算**，产生 `READY` 快照；未填满的窗口使用实际覆盖时长，不补造历史数据。定时任务不得重入，前次未完成时跳过本周期。

**R04-03 交付速率。** 令 $N_d(t)$ 为窗口 $\mathcal W(t)$ 内获得目标明确成功确认的逻辑交付次数。交付速率定义为：

$$
\lambda_d(t)=\frac{N_d(t)}{T(t)}
$$
<p class="formula-caption">式（1-5）交付速率</p>

单位为条/秒，对应 `delivered_rate_per_second`。当 $T(t)=0$ 时不可用；窗口内无交付但已有有效覆盖时长时取零。

**R04-04 写入成功率。** 令 $N_s(t)$、$N_f(t)$ 分别为窗口内目标 I/O 明确成功、明确失败的**尝试次数**；重试按实际尝试计入，不确定 I/O 在结果未明确前不计入任一项。定义：

$$
\eta(t)=\frac{N_s(t)}{N_s(t)+N_f(t)}
$$
<p class="formula-caption">式（1-6）写入尝试成功率</p>

`write_success_ratio` 为无量纲数，范围为 $[0,1]$；分母为零时不可用，不得返回零或百分之百。此项是**写入尝试成功率**，不是去重后的样本交付率。

**R04-05 写入耗时 P99。** `write_latency_ms_p99` 的统计总体为窗口内得到明确成功确认的交付测点；其样本值是该测点所属**目标 I/O 确认单元**从实际发起发送至可信确认的耗时（毫秒），不包含等待写入额度或排队时间。Kafka B2 中同一 BatchBuilder 的 Broker Future 为一个确认单元；每个成功确认的 Record 各提供一个带相同 Builder 耗时的测点权重。一次 Builder 确认不等于多个独立 Broker ACK。非 Kafka Adapter 依自身可信确认边界提供耗时和权重；失败、UNKNOWN 和未确认点不计入该分位数。

设观察窗口内有 $m$ 个成功确认单元，第 $i$ 个单元的耗时为 $d_i$（ms）、其已成功交付测点数为 $w_i$（正整数），则总权重 $n$ 与最近秩的定义为：

$$
n=\sum_{i=1}^{m}w_i,\qquad Q_{0.99}=d_{(\lceil0.99n\rceil)},\quad n>0
$$
<p class="formula-caption">式（1-7）成功测点确认耗时 P99</p>

其中 $d_{(j)}$ 表示将各 $d_i$ 按对应权重 $w_i$ 展开后升序排列的第 $j$ 项；实现不得真的复制数百个相同延迟对象。无有效样本时省略指标，不返回零。当前实现采用 §8.11.3.2 的**有界加权直方图近似最近秩**，其误差、时间窗边界和极端值缺失条件在该节唯一规定。此指标是“成功测点所属确认单元的延迟 P99”，不能称为每点独立确认的延迟或包括队列等待的端到端延迟。

**R04-06 瞬时水位和快照有效性。** `backlog_messages` 为统计时点可核实的当前 Reliable 待处理消息数；`io_inflight` 为当前尚未安全结束的目标 I/O 数，包括 UNKNOWN 未收敛 I/O。二者均为 Gauge，不作窗口求和；外部 Broker 不可达时，`backlog_messages` 为不可用，不得用零或旧值冒充。`metrics_snapshot_ready` 为 1 表示当前 worker 的周期快照可用；首次计算前或 worker 不可达时为 0。`metrics_snapshot_stale` 为 1 表示只能返回带原始采样时间戳的上一完整快照，恢复新周期采样后为 0；陈旧窗口中的 `backlog_messages`、`io_inflight` 不得作为实时水位继续输出。`metrics_covered_ms` 表示上次有效窗口覆盖毫秒数。保留上一完整采样不得伪造新的 `sampled_at`。

<p class="table-caption">表 1-14 UR-04 首版必选指标（12 项）</p>

| 指标名称 | 类型、单位 | 统计对象 | 定义位置 |
|---|---|---|---|
| `received_total` | Counter，条 | Delivery | R04-01 |
| `delivered_total` | Counter，条 | Delivery | R04-01 |
| `failed_total` | Counter，次 | Delivery | R04-01 |
| `dropped_total` | Counter，条 | Realtime Delivery | R04-01 |
| `dead_letter_total` | Counter，条 | Reliable Delivery | R04-01 |
| `delivered_rate_per_second` | Gauge，条/秒 | Delivery | R04-03 |
| `write_success_ratio` | Gauge，比例 | Delivery | R04-04 |
| `write_latency_ms_p99` | Gauge，毫秒 | Delivery | R04-05 |
| `backlog_messages` | Gauge，条 | Reliable Delivery | R04-06 |
| `io_inflight` | Gauge，个 | Delivery | R04-06 |
| `metrics_snapshot_ready` | Gauge，布尔 | Process | R04-02、R04-06 |
| `metrics_covered_ms` | Gauge，毫秒 | Process | R04-02、R04-06 |

计数器与水位可在运行时更新，但速率、成功率、P99 等**窗口指标只在周期计算后更新**。指标通过现有 `GetMetricsResponse.metrics[]` 表达，不增加 Proto 字段。对于不可用的数值指标，按契约省略该项并配套状态或事件说明，不得填零。

Reliable 零匹配 ACK 的可选审计计数为 `filtered_ack_batches_total`（成功 ACK 的批次数）和 `filtered_ack_values_total`（所含原始样本数）。只有源 ACK 成功才递增，并记录 Delivery ID、当前全局 config_hash、过滤原因（风场、Collector、设备或点表不匹配）；未 ACK 或重复投递不得计为已确认。`metrics_snapshot_stale` 为可选健康标志，不改变必选指标全集。

以上 12 项是首版规范性指标全集。队列年龄、重投速率、详细错误分类、多个分位数和组件内部性能指标可作为**可选诊断扩展**，不构成首版功能或 System Test 强制指标，也不能取代错误事件、日志和健康检查。

#### 1.1.4.4 关键约束

<p class="table-caption">表 1-15 UR-04 非功能约束</p>

| 约束类别 | 可验证要求 |
|---|---|
| 性能 | 默认每 1000 ms 计算一次，默认统计窗口 60000 ms；支持配置周期 100～60000 ms、窗口 1000～3600000 ms（须满足窗口不小于周期）；周期计算并发上限 1，超期积压任务上限 0，超期跳过计数。以上为设计默认值及建议合法范围，须同步在第 9 章实施。 |
| 可靠性 | 首次统计前返回 `NOT_READY`，可用 P99 样本数为 0 时不输出 P99；统计任务异常不得清除上一已完成快照，必须同时标记陈旧时间。 |
| 错误 | Broker 不可用的 Gauge 只能标缺失，不能报零。 |
| 可观测性 | 每一指标附计算时间、作用域、单位及窗口；不得以 sample_id 为标签形成高基数。 |

#### 1.1.4.5 可配置参数

统计周期、窗口及积压口径服从统一指标定义；具体类型、单位、默认值和生效方式取第 8～10 章现有契约，本节不引入未经批准的新参数。

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-16 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| SINK-UR04-E01 | 输入与依赖 | 计数器不可用 | 指标不可得，不能当零 | 统计源恢复 | `SINK-SC-014-E01` |
| SINK-UR04-E02 | 可靠性与并发 | 多通道重复计数 | 按稳定事件标识去重 | 重新对账 | `SINK-SC-014-E02` |

### 1.1.5 UR-05 配置获取、安全生效与回滚

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-17 UR-05 数据派发配置与安全 Reload：基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| 请求方 | CLI、Sink Main 进程启动 |
| 触发 | 冷启动、CLI 显式 Reload |
| 输入 | Configuration 当前 Service、Task Delivery、设备组/点组、Sink 目标及运行参数 |
| 反馈 | 已提交配置与实际生效配置的状态差异、错误和重启要求 |
| 业务输出 | 安全生效的 Delivery 路由、协议映射及执行资源 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["启动或 CLI Reload"] --> B["读取当前配置闭包"]
 B --> C{"合法且对应 Task/Sink 可用?"}
 C -->|否| X["拒绝；保持旧路由"]
 C -->|是| D["校验消费者、目标和在途可靠消息责任"]
 D --> E{"可安全切换?"}
 E -->|否| R["失败或 RESTART_REQUIRED"]
 E -->|是| F["Main 安全协调受影响 Worker/Delivery"]
 F --> G["整体应用活动 DTO/Hash，返回 Common 四态结果"]
```

<p class="figure-caption">图 1-5 业务流程流程与关系</p>


#### 1.1.5.3 业务规则

<p class="table-caption">表 1-18 UR-05 数据派发配置与安全 Reload：业务规则</p>

| 编号 | 规则 |
|---|---|
| R-01 | Configuration SQLite 统一提交 Service、Task、Sink 和测点引用；Sink 不持有第二套配置持久化权威 |
| R-02 | 仅在冷启动和 CLI 显式 Reload 获取当前配置，禁止 NATS 配置广播、周期版本调和及历史 Candidate/Deployment 发布 |
| R-03 | Main 协调 Worker 的实际切换，未完成 I/O、可靠 ACK、DLQ 和目标写入必须有唯一资源所有者 |
| R-04 | Delivery 跨实例迁移须先停止旧执行实例并安全收敛，后启用新实例，不声称跨容器原子事务 |
| R-05 | 配置与目标映射必须同时校验协议字序、数据等级、点组、Sink 能力、队列预算及背压上限 |
| R-06 | 新配置校验失败或静态参数变更时保留旧活动配置或返回 RESTART_REQUIRED；不得将提交成功误称业务生效 |

#### 1.1.5.4 关键约束

<p class="table-caption">表 1-19 UR-05 数据派发配置与安全 Reload：关键约束</p>

| 类别 | 可验证要求 |
|---|---|
| 可靠性 | Kafka/JetStream 的在途确认和消费者位点不因配置切换丢失 |
| 资源 | 每目标、每 Delivery 并发及缓冲上限有界 |
| 故障 | Common `ReloadConfigResponse` 仅返回 `result/config_hash/message`；逐 Delivery 状态经查询、事件与指标观察，失败不得半应用活动 DTO/Hash |

#### 1.1.5.5 可配置参数

全局 config_hash、Delivery 及目标闭包来自 Configuration；具体类型、单位、默认值和生效方式取第 8～10 章现有契约，本节不引入未经批准的新参数。

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-20 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置与业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| SINK-UR05-E01 | 输入与依赖 | 候选配置非法 | 保持旧活动 DTO 和全局 Hash，不半应用 | 完整候选可用 | `SINK-SC-007-E01` |
| SINK-UR05-E02 | 可靠性与并发 | Reload 与在途派发竞争 | 隔离旧/新目标，不混发 | 安全边界切换 | `SINK-SC-007-E02` |

### 1.1.6 UR-06 gRPC 公共与专属服务接口实现

#### 1.1.6.1 基本信息与触发方式

<p class="table-caption">表 1-21 UR-06 基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| 请求方 | 经 Bearer 认证且具对象权限的 CLI、运维、监控及业务客户端 |
| 触发 | API：CommonService 九项、SinkService 四项；服务注册及关闭由 UR-07 负责 |
| 输入 | 正式 Common/Sink Proto 请求、认证上下文、对象/窗口/分页/诊断范围与 Deadline |
| 反馈 | 正式响应或明确 gRPC Status，不制造私有字段 |
| 输出 | 服务身份、状态、指标、事件、Delivery、诊断证据、配置管理与 Watch；业务派发归 UR-01～UR-03 |

#### 1.1.6.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A[/"gRPC 请求或订阅"/] --> B{"认证、授权、参数及资源额度合法?"}
    B -->|否| X["拒绝，不产生业务副作用"]
    B -->|是| C{"请求类别"}
    C -->|只读查询| D["读取当前状态、Delivery、指标及事件快照"]
    D --> E{"范围与数据可用?"}
    E -->|否| F["返回未就绪/不支持/无数据，不触发即时计算"]
    E -->|是| G["按正式字段及分页返回"]
    C -->|Diagnose| H["按阶段读取证据并实施安全限时只读探测"]
    H --> I{"证据充分?"}
    I -->|否| J["报告 NOT_RUN/NOT_SUPPORTED/UNKNOWN 与 limitations"]
    I -->|是| K["返回阶段证据与有依据的总体状态"]
    C -->|Watch| L["首帧状态、变化推送、Gap、取消释放"]
    C -->|管理操作| M["按 UR-03/05/07 安全执行"]
    M --> N["返回真实结果；取消不等于底层操作已停止"]
```

<p class="figure-caption">图 1-6 UR-06 统一接口请求分类与业务处理</p>

#### 1.1.6.3 业务规则

<p class="table-caption">表 1-22 UR-06 接口分类及业务规则</p>

| 编号 | 类别 | 业务规则 |
|---|---|---|
| R06-01 | 接口全集 | CommonService 九项：`GetServiceInfo`、`GetServiceStatus`、`GetCapabilities`、`GetMetrics`、`GetEvents`、`Diagnose`、`GetConfig`、`ReloadConfig`、`Watch`；SinkService 四项：`ListDeliveries`、`GetDelivery`、`StartDelivery`、`StopDelivery`。共 13 项（12 Unary、1 Server Streaming）。公共字段遵守 Common 第5章，专用字段见本设计第7章 |
| R06-02 | 服务身份与状态 | Info 仅返回稳定服务身份（包括 `runtime_instance_id`）；Status 返回真实运行态、依赖健康、已生效全局 `config_hash`、加载时刻与最近 Reload 结果；Capabilities 只声明实际支持功能。进程 Running、配置 enabled、READY、目标交付成功不能相互替代 |
| R06-03 | 指标、事件、Delivery 查询 | GetMetrics 仅返回已计算快照，不支持的 `window_ms` 明确拒绝，首次未就绪不是零；Events/Delivery 查询具有稳定分页与对象级授权；服务健康而目标失败须单独可见；只读查询不得临时计算或建立新目标写连接 |
| R06-04 | Diagnose | 输入 `target_id/stages/timeout_ms/correlation_id`，输出 `overall_status/stages/limitations`；阶段需报告来源、观测时刻、耗时、状态、错误与证据。按请求范围检查 NATS/JetStream、Consumer、Delivery、Adapter 和可用的只读目标探测；不得写入正式业务数据或 ACK/NAK 正式消息 |
| R06-05 | 诊断证据等级 | `NOT_RUN` 未执行、`NOT_SUPPORTED` 无安全探测、`UNKNOWN` 证据不足，均不得视作 PASS；TCP 可达、协议应答、目标确认与最终持久化不是同一种完成证据；不完整则报告 limitations |
| R06-06 | 配置与操作 | GetConfig 仅返回最后安全生效的类型化 DTO 与全局 Hash；ReloadConfig 的 UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED 保留旧值或整体生效。Start/StopDelivery 按 UR-03，运行与故障安全按 UR-05/07，不能把 RPC 已受理冒充业务已执行 |
| R06-07 | Watch | 至少支持 `service.status`：首帧真实状态；后续按状态变化发送；流内 `sequence` 从 1 严格递增（含 Gap）；有界缓冲、取消/权限撤销释放；订阅不得导致协议写入、统计计算、任务启停或正式消息确认 |
| R06-08 | 鉴权、错误及取消 | 未认证、未授权、非法字段、未知对象、不支持窗口、资源超限与依赖不可用分别返回适用 gRPC Status；请求取消或超时不证明已受理操作或原生 I/O 已结束 |

#### 1.1.6.4 关键约束

<p class="table-caption">表 1-23 UR-06 安全、容量与观测约束</p>

| 类别 | 可验证要求 |
|---|---|
| 通用 | 内网隔离、Bearer/对象级授权；请求体最大 2 MiB、默认并发 RPC 上限 64、默认 Deadline 5000 ms；超限明确拒绝，不泄露凭据 |
| 查询 | 单次事件最多 500 条、响应不超过 2 MiB；双通道满载及 20 并发请求/s 时局部查询 P99 设计目标不高于 200 ms，须独立实测 |
| 诊断 | 总期限默认 5000 ms、阶段不得超过剩余时限、每服务同时探测最多 4 项、响应不超过 1 MiB；不抢占生产 I/O；无安全只读能力则 NOT_SUPPORTED；超时不释放未收敛底层资源 |
| 安全与审计 | 非法及越权请求零业务副作用；敏感运维查询留审计记录，诊断各阶段来源、错误、时间和证据可追溯；缺少目标完成证据不得声称最终持久化 |
| 生命周期 | 停止新请求、已受理操作收敛归 UR-07；取消、断流和 Reload 不得解除未终结外部责任 |

#### 1.1.6.5 可配置参数

服务请求上限、并发额度、指标窗口及诊断预算以 Configuration 正式 Service 配置装配为准。2 MiB、64、5000 ms、500 条、200 ms、4 个并发诊断及 1 MiB 是本模块的限额默认值或设计验收目标，须与第 7～9 章保持同源，不定义第二配置权威。目标、阶段、时限、统计窗口和分页筛选均为受权限与资源限额约束的 RPC 请求参数。

#### 1.1.6.6 异常及处理

<p class="table-caption">表 1-24 UR-06 异常及处理</p>

| 异常 ID | 类型 | 判定条件 | 处置与输出 | 恢复条件 | 场景归属 |
|---|---|---|---|---|---|
| SINK-UR06-E01 | 权限与状态 | 状态转换非法或无权 | 拒绝且零业务副作用 | 合法身份、请求与状态 | `SINK-SC-006-E01` |
| SINK-UR06-E02 | 取消与并发 | 取消时业务已受理 | 保留执行责任，返回可核查结果 | 查询真实执行状态 | `SINK-SC-006-E02` |
| SINK-UR06-STATUS-E01 | 输入与授权 | 筛选非法或未授权 | 拒绝查询，无数据泄露 | 合法筛选与权限 | `SINK-SC-006-E01` |
| SINK-UR06-STATUS-E02 | 依赖与状态 | 服务健康但目标故障 | 单独报告目标故障 | 实际目标依赖恢复 | `SINK-SC-006-E02` |
| SINK-UR06-DIAG-E01 | 诊断依赖 | 工业目标或消息通道断开 | 返回失败阶段、原因与证据 | 通道恢复后重新诊断 | `SINK-SC-013-E01` |
| SINK-UR06-DIAG-E02 | 证据不足 | 只有传输 ACK 无末端证明 | UNKNOWN/PARTIAL 及 limitations，不声称最终持久化 | 独立末端证据成立 | `SINK-SC-013-E02` |

### 1.1.7 UR-07 服务进程生命周期与安全恢复

#### 1.1.7.1 基本信息与触发方式

<p class="table-caption">表 1-25 UR-07 生命周期基本信息</p>

| 字段 | 内容 |
|---|---|
| 触发方 | 进程管理器、CLI、部署系统 |
| 触发方式 | 冷启动、停止、重启及异常退出后恢复 |
| 输入 | 完整生效配置、Delivery 运行意图、消息中间件状态、停止超时 |
| 业务输出 | 真实运行状态、Delivery 所有权和在途确认状态、资源释放结果 |
| 覆盖用例 | SINK-SC-001、SINK-SC-008、SINK-SC-009 |

#### 1.1.7.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["启动或重启"] --> B["从 Configuration 获取配置并校验"]
    B --> C["恢复 Delivery 运行意图并建立资源所有权"]
    C --> D{"业务依赖真实就绪？"}
    D -->|是| E["报告 READY 并允许消费"]
    D -->|否| F["报告降级/失败，不伪造 READY"]
    E --> G["停止、重启或故障恢复"]
    G --> H["停止新消费并有界处理在途 ACK"]
    H --> I["释放资源并更新真实状态"]
```

<p class="figure-caption">图 1-7 UR-07 模块生命周期业务流程</p>

#### 1.1.7.3 业务规则

进程生命周期与 Delivery Task 生命周期分离。服务启动先加载有效配置，随后按持久运行意图建立受控消费者；停止时先暂停接收新消息、处理已受理任务及 ACK 结果，再释放 NATS、Kafka、Redis、Modbus 连接。只允许持有相应租约及资源所有权的进程执行资源关闭。异常恢复根据持久 Offset、幂等身份及下游确认重建业务状态；对不能确认是否交付的消息采用保守重试/隔离，不得伪造成功 ACK。

#### 1.1.7.4 关键约束

**运行生命周期：** 本模块作为统一 wind-hub OCI 镜像中的独立前台进程运行，启动只接收 `SERVICE_ID`、`CONFIGURATION_ENDPOINT`，角色由 ENTRYPOINT 固定。先通过 Configuration.GetServiceRuntimeConfig 获取当前完整类型化配置，验证 Service ID、Farm、Task 和业务资源，随后初始化 Common gRPC 和启用的业务 Task。无有效配置时不得 READY，日志由 Docker 收集。已生效的配置仅保存在**一份内存对象**中；Configuration 运行中短暂不可用不使既有业务功能自动停机。

配置数据库由授权管理客户端整库 Restore 后，显式调用本模块的目标 `CommonService.ReloadConfig`。同全局 Hash 返回 UNCHANGED；安全切换成功 APPLIED；失败保留旧配置返回 FAILED；监听/进程级资源无法安全切换返回 RESTART_REQUIRED。Configuration 实现公共 `CommonService.ReloadConfig`，但仅用于自身 Bootstrap 的显式重新加载；它不提供业务配置 Reload，也不因整库恢复而自动通知或重载下游业务模块。单个进程同时至多运行一个 Reload。


启动、停止、重启必须幂等且互斥；进程存活、Delivery enabled、消息已受理、目标实际交付是四种不同状态。真实健康与生效版本必须可由 Common 接口观测，回滚不得丢失旧配置及可靠派发进度。

#### 1.1.7.5 可配置参数

沿用第 9 章业务运行配置及已有停止超时、队列与重试预算；不引入第二个配置源。数值阈值须与性能及可靠性测试一致。

#### 1.1.7.6 异常及处理

<p class="table-caption">表 1-26 UR-07 生命周期异常及处理</p>

| 异常 ID | 类型 | 触发条件 | 处置及影响 | 恢复条件 | 用例 |
|---|---|---|---|---|---|
| SINK-UR07-E01 | 启动及依赖 | 配置错误、消息代理/目标不可用 | 不报告 READY，实际失败依赖可见 | 配置修复且连接恢复 | SINK-SC-001-S03 / SINK-SC-009-S03 |
| SINK-UR07-E02 | 并发及恢复 | 停止时存在未知交付/未完成 ACK | 仅在确认可靠交付状态后结算，保留不确定证据 | 重连后按幂等/确认记录恢复 | SINK-SC-008-S03 / SINK-SC-010-S03 |

## 1.2 功能需求

<p class="table-caption">表 1-27 FR 分类需求及其来源</p>

| 分类需求 | 规范性规则 | 来源 UR | 正式 UC |
|---|---|---|---|
| FR-01 | Realtime 多目标转换、质量与 TTL | UR-01 | SINK-UC-01 |
| FR-02 | Reliable JetStream→Kafka 确认、ACK、重投及 DLQ | UR-02 | SINK-UC-02 |
| FR-03 | Delivery 的受控启停、状态和资源所有权 | UR-03 | SINK-UC-01/02/03 |
| FR-04 | 指标、事件及诊断证据 | UR-04、UR-06 | SINK-UC-04 |
| FR-05 | Configuration 正式 DTO 和全局 Hash 的安全 Reload | UR-05 | SINK-UC-03 |
| FR-06 | 九项 Common 与四项专属 RPC | UR-06 | SINK-UC-03/04 |
| FR-07 | 三进程冷启动、关闭与故障恢复 | UR-07 | SINK-UC-03 |

## 1.3 性能需求

<p class="table-caption">表 1-28 PR 分类需求及其来源</p>

| 分类需求 | 规范性规则 | 来源 UR | 正式 UC |
|---|---|---|---|
| PR-01 | 双通道负载下稳定吞吐、积压斜率、P99 与资源测量 | UR-01、UR-02、UR-04 | SINK-UC-01/02/04 |

## 1.4 可靠性需求

<p class="table-caption">表 1-29 RR 分类需求及其来源</p>

| 分类需求 | 规范性规则 | 来源 UR | 正式 UC |
|---|---|---|---|
| RR-01 | 未确认输出不得早 ACK，UNKNOWN 不伪成功、不盲重发 | UR-01、UR-02 | SINK-UC-01/02 |
| RR-02 | 故障及 Reload 保留旧有效配置和未结清 I/O 责任 | UR-02、UR-05、UR-07 | SINK-UC-02/03 |

## 1.5 安全需求

<p class="table-caption">表 1-30 SR 分类需求及其来源</p>

| 分类需求 | 规范性规则 | 来源 UR | 正式 UC |
|---|---|---|---|
| SR-01 | Bearer 身份、目标权限、Gateway 租约及非法写入零副作用 | UR-01、UR-03、UR-06 | SINK-UC-01/03/04 |

## 1.6 横切能力需求

<p class="table-caption">表 1-31 CR 分类需求及其来源</p>

| 分类需求 | 规范性规则 | 来源 UR | 正式 UC |
|---|---|---|---|
| CR-01 | 全局 config_hash、质量和运行观测统一可追溯 | UR-04、UR-05、UR-06 | SINK-UC-03/04 |

## 1.7 总—分一致性检查

<p class="table-caption">表 1-32 原始需求、分类需求及正式用例闭包</p>

| 原始需求 | 分类需求派生 | 正式用例 |
|---|---|---|
| UR-01 | FR-01、PR-01、RR-01、SR-01 | SINK-UC-01 |
| UR-02 | FR-02、PR-01、RR-01、RR-02 | SINK-UC-02 |
| UR-03 | FR-03、SR-01、RR-02 | SINK-UC-01、SINK-UC-02、SINK-UC-03 |
| UR-04 | FR-04、PR-01、CR-01 | SINK-UC-04 |
| UR-05 | FR-05、RR-02、CR-01 | SINK-UC-03 |
| UR-06 | FR-06、SR-01、CR-01 | SINK-UC-03、SINK-UC-04 |
| UR-07 | FR-07、RR-02 | SINK-UC-03 |

# 2. 用例视图

## 2.1 系统上下文图

双评价场景可靠历史目标同时保留 protocol 与 business 层级，评价专用主题只供 business。按目标核对确认、重试及积压。G1 使用 Gateway RPC，独立 Modbus 服务不可替代 G1。

下图是全篇唯一 Level 0 DFD，P0 为 Sink Service，E1～E8 为外部实体。Collector 属于上游，通过正式 NATS Core/JetStream 输入；Sink 不直接消费 Collector 内存数据，也不直接写入 TDengine。F01～F14 按实际跨系统边界定义，不将内部 Worker 或适配器画作外部实体。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    E1["E1 NATS Core / JetStream"] -->|"F01 实时与可靠 SampleBatch v4"| P0(["P0 Sink Service"])
    P0 -->|"F02 JetStream ACK/NAK 或 DLQ 处理"| E1
    E2["E2 Configuration Service"] -->|"F03 一致性 RuntimeConfig DTO 与全局 Hash"| P0
    E3["E3 CLI/管理调用方"] -->|"F04 Delivery、Common/专用 RPC 请求"| P0
    P0 -->|"F05 受理状态、真实运行结果与观测响应"| E3
    P0 -->|"F06 Realtime 最新值/质量/时标"| E4["E4 Redis"]
    P0 -->|"F07 Realtime 寄存器镜像及工业读响应"| E5["E5 Modbus TCP Client"]
    E5 -->|"F08 工业读请求"| P0
    P0 -->|"F09 Realtime 变量更新与租约申请"| E6["E6 Industrial Gateway G1"]
    E6 -->|"F10 逐变量结果、租约令牌或 UNKNOWN"| P0
    P0 -->|"F11 Reliable 设备批记录"| E7["E7 Kafka"]
    E7 -->|"F12 Producer 确认或失败"| P0
    P0 -->|"F13 超出重试/策略的死信交接"| E8["E8 JetStream DLQ"]
    E8 -->|"F14 死信持久接收确认/失败"| P0
```

<p class="figure-caption">图 2-1 Sink Service Level 0 上下文图</p>

<p class="table-caption">表 2-1 Sink 外部实体与跨边界数据流</p>

| 外部实体 | Sink 输入 | Sink 输出 | 归属及完成语义 |
|---|---|---|---|
| E1 NATS Core/JetStream | F01 | F02 | Realtime 不执行可靠 ACK；Reliable ACK 只在 Kafka/DLQ 明确结果后按策略操作 |
| E2 Configuration | F03 | — | 唯一持久业务配置权威；Sink 使用活动 DTO/Hash，不保存另一套 DB |
| E3 CLI/管理调用方 | F04 | F05 | 受理不等于 Worker 或交付完成，Watch 只读 |
| E4 Redis | — | F06 | 真实 Redis 写入及独立读回 |
| E5 外部 Modbus Client | F08 | F07 | Sink 持有 Modbus Server、寄存器镜像，外部 Client 只读验证 |
| E6 Industrial Gateway G1 | F10 | F09 | Gateway 持有目标变量和 Lease；Sink 不直接发现场控制 |
| E7 Kafka | F12 | F11 | Kafka ACK 不是 Storage/TDengine 落库确认 |
| E8 JetStream DLQ | F14 | F13 | 死信交接真实持久结果与原消息确认顺序明确 |

## 2.2 业务场景与完整用例

四项正式 UC 对应独立可观察的业务目标。十四项原始操作场景归入所属 UC，并作为 SC 工况保留。一个 SC 可被其他 UC 复用，但只能有一个主归属；不能将历史 SINK-SC-001～SINK-SC-014 当作第二套正式 UC。

本模块以四个完整外部业务目标组织 UC，原 14 条业务操作及其图、表和异常作为稳定 SC 全部保留。四项正式 UC 是验收分母，细化 SC 不增加正式用例数量；所有适用异常分支均须独立判断。

<p class="table-caption">表 2-2 最少业务用例及需求与场景的多对多追溯（归并 UC、完整业务目标）</p>

| 归并 UC | 完整业务目标 | 来源 UR | 详细 SC |
|---|---|---|---|
| `SINK-UC-01` | 将实时样本派发到 Redis/Modbus/Gateway | UR-01、UR-03、UR-06 | `SINK-SC-002`、`SINK-SC-003`、`SINK-SC-004`、`SINK-SC-011` |
| `SINK-UC-02` | 可靠历史交付、确认及故障恢复 | UR-02、UR-03 | `SINK-SC-005`、`SINK-SC-010`、`SINK-SC-012` |
| `SINK-UC-03` | 配置与 Delivery 生命周期安全管理 | UR-03、UR-05、UR-06、UR-07 | `SINK-SC-001`、`SINK-SC-002`、`SINK-SC-003`、`SINK-SC-007`、`SINK-SC-008`、`SINK-SC-009` |
| `SINK-UC-04` | 获取运行指标并诊断交付故障 | UR-04、UR-06 | `SINK-SC-006`、`SINK-SC-013`、`SINK-SC-014` |

<p class="table-caption">表 2-3 最少业务用例及需求与场景的多对多追溯（来源异常、明确 SC 分支）</p>

| 来源异常 | 明确 SC 分支 | 验收判据 |
|---|---|---|
| `SINK-UR01-E01` | `SINK-SC-004-E01` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR01-E02` | `SINK-SC-004-E02` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR02-E01` | `SINK-SC-005-E01` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR02-E02` | `SINK-SC-005-E02` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR03-E01` | `SINK-SC-002-E01` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR03-E02` | `SINK-SC-002-E02` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR04-E01` | `SINK-SC-014-E01` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR04-E02` | `SINK-SC-014-E02` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR06-STATUS-E01` | `SINK-SC-006-E01` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR06-STATUS-E02` | `SINK-SC-006-E02` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR05-E01` | `SINK-SC-007-E01` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR05-E02` | `SINK-SC-007-E02` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR06-DIAG-E01` | `SINK-SC-013-E01` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR06-DIAG-E02` | `SINK-SC-013-E02` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR06-E01` | `SINK-SC-006-E01` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |
| `SINK-UR06-E02` | `SINK-SC-006-E02` | 实际目标状态、ACK/持久化边界、错误隔离与恢复证据 |

### 2.2.1 SINK-UC-01 将实时样本派发到 Redis/Modbus/Gateway

| 项目 | 完整业务用例 |
|---|---|
| 业务目标 | 将实时样本派发到 Redis/Modbus/Gateway |
| 关联 UR 与细化 SC | UR-01、UR-03、UR-06；SINK-SC-002/003/004/011 |
| 前置条件及范围 | 真实 NATS Core、Redis、Modbus Server、Gateway、合法 Delivery 和权限 |
| 主要业务流程 | 读取 SampleBatch v4→校验质量/TTL→映射设备点位→按目标派发→独立协议读回 |
| 关键边界、异常与恢复 | 无效点、过期、目标拥塞、租约冲突、部分失败和 UNKNOWN；不得伪造成功或越权写入 |
| 验收设计与证据 | §10.2.1；记录真实数据、状态、确认、副作用及故障前后证据 |

#### 2.2.1.1 SINK-SC-002 启动 Delivery 并建立输出

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["调用方提交 StartDelivery"] --> B["认证授权与 预期版本与操作权限校验"]
 B --> C{"通过?"}
 C -->|否| X["拒绝 / 不修改期望状态"]
 C -->|是| D["核对当前活动任务已启用并通过 IPC 启动"]
 D --> E["取得或复用目标 Sink"]
 E --> F["建立专属 Consumer 与处理策略"]
 F --> G{"运行收敛?"}
 G -->|是| H["反馈 RUNNING 与新版本"]
 G -->|否| I["反馈 DEGRADED / FAILED，保留 START 意图"]
```

<p class="figure-caption">图 2-2 SINK-SC-002 业务活动图</p>

<p class="table-caption">表 2-4 SINK-SC-002 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | gRPC 调用方 |
| 业务目标 | 启动 Delivery 并建立输出 |
| 前置条件 | Delivery 已存在、配置已校验、调用方有 control 权限 |
| 主要异常 | Hash 不一致、Sink 不可达、订阅失败 |
| 后置条件 | 当前进程运行期的 START 意图、实际状态与业务对象版本分别可查询；不写回 Configuration 持久配置 |
| 关联需求 | UR-03、UR-05、UR-06 |
| SINK-SC-002-S01 主流程 | 启动已配置 Delivery 并确认状态 |
| SINK-SC-002-S02 关键边界 | 重复启动与共享 Sink 的引用 |
| SINK-SC-002-S03 异常与恢复 | 版本冲突、目标不可达及待收敛 |

#### 2.2.1.2 SINK-SC-003 停止 Delivery 并释放共享资源

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["调用方提交 StopDelivery"] --> B["认证、版本与运行状态检查"]
 B --> C{"合法?"}
 C -->|否| X["拒绝"]
 C -->|是| D["更新本进程运行态 STOP，保持在途隔离；持久停用须先由管理端配置并 Reload"]
 D --> E["停止本 Delivery 新消费"]
 E --> F["安全收敛该 Delivery 在途工作"]
 F --> G{"资源安全结束?"}
 G -->|否| H["报告 STOPPING / 未收敛，保留资源"]
 G -->|是| I["释放 Sink 引用"]
 I --> J{"存在其它活跃引用?"}
 J -->|是| K["其它 Delivery 正常运行"]
 J -->|否| L["安全关闭 Sink 并反馈 STOPPED"]
```

<p class="figure-caption">图 2-3 SINK-SC-003 业务活动图</p>

<p class="table-caption">表 2-5 SINK-SC-003 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | gRPC 调用方 |
| 业务目标 | 停止 Delivery 并释放共享资源 |
| 前置条件 | Delivery 已存在，调用方具备 control 权限 |
| 主要异常 | 未收敛 I/O、重复 Stop、关联 Sink 被其它 Delivery 使用 |
| 后置条件 | STOP 不被 Watchdog 覆盖；资源安全释放或明确阻塞 |
| 关联需求 | UR-03、UR-05、UR-06 |
| SINK-SC-003-S01 主流程 | 停止 Delivery 并确认实际停止 |
| SINK-SC-003-S02 关键边界 | 重复停止、其它 Delivery 共享 Sink |
| SINK-SC-003-S03 异常与恢复 | 未收敛 I/O、关闭超时及资源保护 |

#### 2.2.1.3 SINK-SC-004 实时样本按策略派发

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["NATS 接收实时采样"] --> B{"身份与时间有效且质量属于正式枚举?"}
  B -->|否：仅身份或时间非法| X["拒绝并记录校验错误"]
 B -->|是| C{"匹配 Delivery 来源?"}
 C -->|否| Y["忽略并记录非匹配"]
 C -->|是| D["按测点更新最新待发送状态"]
 D --> E{"未过期且满足周期 / 变化 / 保底条件?"}
  E -->|否：未触发| F["等待下一事件并继续检查过期"]
  E -->|否：已过期| Z["丢弃并计数"]
 E -->|是| G{"目标 I/O 有容量?"}
 G -->|否| H["覆盖旧待发送值 / 计数"]
 G -->|是| I["向 Adapter 输出并核实确认结果"]
  I --> K{"获得明确成功且 I/O 安全结束?"}
  K -->|是| J["更新成功基准与指标"]
  K -->|否| H
```

<p class="figure-caption">图 2-4 SINK-SC-004 业务活动图</p>

<p class="table-caption">表 2-6 SINK-SC-004 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | Collector/NATS 数据事件 |
| 业务目标 | 实时样本按策略派发 |
| 前置条件 | 实时进程与 Delivery 正在运行 |
| 主要异常 | 过期、乱序、质量 bad、满缓存、下游慢 |
| 后置条件 | 最新值及交付指标可信，不承诺实时消息全量交付 |
| 关联需求 | UR-01 |
| SINK-SC-004-S01 主流程 | 接收样本并按三种策略派发 |
| SINK-SC-004-S02 关键边界 | 阈值、质量变化、过期、乱序与容量边界 |
| SINK-SC-004-S03 异常与恢复 | NATS 中断、慢目标、背压和恢复 |

#### 2.2.1.4 SINK-SC-011 故障隔离与目标恢复

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["检测连接或写入故障"] --> B["隔离引用故障 Sink 的 Deliveries"]
 B --> C{"desired START?"}
 C -->|否| X["不恢复，保持手动 STOP"]
 C -->|是| D["保持未安全结束的 I/O 所有权"]
 D --> E{"可安全重建连接?"}
 E -->|否| F["保持 DEGRADED / BLOCKED 告警"]
 E -->|是| G["有界退避重连"]
 G --> H["恢复 Consumer 与交付"]
 H --> I["其它 Sink 持续正常运行"]
```

<p class="figure-caption">图 2-5 SINK-SC-011 业务活动图</p>

<p class="table-caption">表 2-7 SINK-SC-011 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 下游故障自动触发 |
| 业务目标 | 故障隔离与目标恢复 |
| 前置条件 | 已检测连接/输出故障 |
| 主要异常 | 永久断连、目标超时、手工 Stop 与重连竞争 |
| 后置条件 | 受影响 Delivery 局部 DEGRADED，不影响无关联 Sink |
| 关联需求 | UR-01、UR-02、UR-03 |
| SINK-SC-011-S01 主流程 | 隔离故障 Sink 并恢复相关 Delivery |
| SINK-SC-011-S02 关键边界 | 多个 Delivery 引用同一 Sink、无关 Sink 保持运行 |
| SINK-SC-011-S03 异常与恢复 | 重连失败、手动 STOP 与未收敛 I/O |

### 2.2.2 SINK-UC-02 可靠历史交付、确认及故障恢复

| 项目 | 完整业务用例 |
|---|---|
| 业务目标 | 可靠历史交付、确认及故障恢复 |
| 关联 UR 与细化 SC | UR-02、UR-03；SINK-SC-005/010/012 |
| 前置条件及范围 | 真实 JetStream Durable、Kafka Broker 和 DLQ |
| 主要业务流程 | 消费可靠源批→设备内保持顺序→Kafka Future 确认→符合条件才 ACK 源批 |
| 关键边界、异常与恢复 | 断链、重投、部分失败、DLQ 容量耗尽、崩溃与 ACK 丢失；源位点与责任可审计 |
| 验收设计与证据 | §10.2.2；记录真实数据、状态、确认、副作用及故障前后证据 |

#### 2.2.2.1 SINK-SC-005 历史样本可靠交付

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["JetStream 投递到独立 Consumer"] --> B["校验消息及过滤版本"]
 B --> C{"分类?"}
 C -->|合法且不匹配| X["安全 ACK 并计数"]
 C -->|非法| D["死信责任转移"]
 C -->|匹配| E["调用具备可靠能力的 Adapter"]
 E --> F{"明确成功?"}
 F -->|是| G["ACK 原消息"]
 F -->|失败或不确定| H["JetStream 退避重投"]
  H --> I{"错误性质是否经证实为永久?"}
  I -->|否：临时故障| E
  I -->|是：永久错误| D
 D --> J{"DLQ PubAck?"}
 J -->|是| G
 J -->|否| H
```

<p class="figure-caption">图 2-6 SINK-SC-005 业务活动图</p>

<p class="table-caption">表 2-8 SINK-SC-005 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | JetStream 数据事件 |
| 业务目标 | 历史样本可靠交付 |
| 前置条件 | reliable 模式目标已通过能力校验 |
| 主要异常 | ACK 续约、写入超时、DLQ PubAck 丢失 |
| 后置条件 | 已成功交付或已确认转死信；其它保留重投权 |
| 关联需求 | UR-02 |
| SINK-SC-005-S01 主流程 | 匹配消息可靠写入并确认 ACK |
| SINK-SC-005-S02 关键边界 | 不匹配消息、重复投递、目标写入结果不确定 |
| SINK-SC-005-S03 异常与恢复 | 永久错误转死信、DLQ 满、PubAck 失败及恢复 |

#### 2.2.2.2 SINK-SC-010 异常退出后恢复和重新交付

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["异常退出后进程重启"] --> B["读取有效配置、意图和 JetStream 进度"]
 B --> C["检验旧进程所有权与独占资源"]
 C --> D{"冲突被排除?"}
 D -->|否| X["受影响 Sink 阻塞；不冒险复用"]
 D -->|是| E["实时缓存清空，历史恢复原 durable"]
 E --> F["检验目标可靠交付能力"]
 F --> G["恢复 desired START 的对象"]
 G --> H["报告积压、重投和真实状态"]
```

<p class="figure-caption">图 2-7 SINK-SC-010 业务活动图</p>

<p class="table-caption">表 2-9 SINK-SC-010 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 进程管理系统 |
| 业务目标 | 异常退出后恢复和重新交付 |
| 前置条件 | 存在已部署配置和持久意图 |
| 主要异常 | 重投重复、Main 与子进程版本不一致、旧 I/O 不明 |
| 后置条件 | 恢复进度正确，遗留问题显式暴露 |
| 关联需求 | UR-02、UR-03、UR-05 |
| SINK-SC-010-S01 主流程 | 异常退出后按持久意图恢复派发 |
| SINK-SC-010-S02 关键边界 | 可靠消息重复投递、实时缓存清空 |
| SINK-SC-010-S03 异常与恢复 | Main 与子进程版本不一致、旧资源冲突 |

#### 2.2.2.3 SINK-SC-012 查询死信状态并交接外部运维

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["运维调用方查询死信及派发异常"] --> B["校验查询权限与筛选范围"]
 B --> C{"有可核验的死信或积压记录?"}
 C -->|否| D["报告无记录或证据不可用"]
 C -->|是| E["返回事件身份、原因、时间与投递状态"]
 E --> F["运维人员使用外部工具独立处理或重放"]
 F --> G["Sink Service 仅提供证据查询，不执行重放"]
```

<p class="figure-caption">图 2-8 SINK-SC-012 业务活动图</p>

<p class="table-caption">表 2-10 SINK-SC-012 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | gRPC 运维调用方 |
| 业务目标 | 查询死信状态并交接外部运维 |
| 前置条件 | 具备运维查询权限；允许当前无死信记录 |
| 主要异常 | 死信内容不可查询、记录缺失、Broker 不可用 |
| 后置条件 | 外部承担重放决定；Sink Service 只提供观察证据 |
| 关联需求 | UR-02、UR-06 |
| SINK-SC-012-S01 主流程 | 查询死信记录、积压和可用证据 |
| SINK-SC-012-S02 关键边界 | 无死信、分页、死信证据缺失 |
| SINK-SC-012-S03 异常与恢复 | Broker 不可达、查询失败与外部工具交接 |

### 2.2.3 SINK-UC-03 配置与 Delivery 生命周期安全管理

| 项目 | 完整业务用例 |
|---|---|
| 业务目标 | 配置与 Delivery 生命周期安全管理 |
| 关联 UR 与细化 SC | UR-03、UR-05、UR-06、UR-07；SINK-SC-001/002/003/007/008/009 |
| 前置条件及范围 | Configuration 一致性 DTO/Hash 与 Main、Realtime、Reliable 三进程 |
| 主要业务流程 | 冷启动与就绪→启停 Delivery→显式 Reload→安全收敛与停止 |
| 关键边界、异常与恢复 | 同 Hash、无效 DTO、静态参数改变、在途交付与重复请求；失败保持旧配置和 Hash |
| 验收设计与证据 | §10.2.3；记录真实数据、状态、确认、副作用及故障前后证据 |

#### 2.2.3.1 SINK-SC-001 首次部署启动并就绪

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["进程管理系统启动本部署单元已启用的进程"] --> B["读取服务及实例 / Configuration 正式配置"]
 B --> C{"版本、引用、凭据有效?"}
 C -->|否| X["失败：不可就绪并反馈错误"]
 C -->|是| D["验证独占地址和 Main 配置归属"]
 D --> E{"Main / 配置快照一致?"}
 E -->|否| X
 E -->|是| F["恢复 Delivery 期望状态并启动管理入口"]
 F --> G["按进程模式启动期望 START 的 Delivery"]
 G --> H["反馈 READY / DEGRADED 与对象结果"]
```

<p class="figure-caption">图 2-9 SINK-SC-001 业务活动图</p>

<p class="table-caption">表 2-11 SINK-SC-001 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 进程管理系统 |
| 业务目标 | 首次部署启动并就绪 |
| 前置条件 | 系统具备合法配置路径和访问令牌 |
| 主要异常 | 配置非法、Repository 目标闭包校验冲突、独占端口占用 |
| 后置条件 | 进程及对象的就绪状态真实可查询 |
| 关联需求 | UR-03、UR-05、UR-06 |
| SINK-SC-001-S01 主流程 | 启动本域已启用的 Realtime/Reliable 进程并查询就绪 |
| SINK-SC-001-S02 关键边界 | Service 配置变化与子进程未就绪 |
| SINK-SC-001-S03 异常与恢复 | 非法配置、Configuration 当前业务关联校验失败和进程恢复 |

#### 2.2.3.2 SINK-SC-007 配置提交、Reload 与 Delivery 安全切换

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["CLI 更新 Configuration 当前资源"] --> B["显式 ReloadConfig"]
 B --> C["Sink Main 读取并校验当前配置"]
 C --> D{"在途可靠消息及目标 I/O 可以安全切换?"}
 D -->|否| X["保留旧活动路由，报告失败或重启要求"]
 D -->|是| E["逐 Delivery 安全切换 Worker"]
 E --> F["确认实际修订与每目标状态"]
```

<p class="figure-caption">图 2-10 SINK-SC-007 Sink 当前配置生效流程</p>

<p class="table-caption">表 2-12 SINK-SC-007 业务用例与场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 运维 CLI、Configuration、Sink Main 和 Worker |
| 业务目标 | 当前配置安全生效，不破坏可靠消息确认及目标资源所有权 |
| 前置条件 | Configuration 当前配置引用完整、服务已启动 |
| 主要异常 | 无效点组/目标、背压溢出、未收敛 I/O、静态参数变更 |
| SINK-SC-007-S01 | 配置提交后显式 Reload，验证逐 Delivery 结果 |
| SINK-SC-007-S02 | Delivery 迁移保持唯一所有权、无双重消费者与错误 ACK |
| SINK-SC-007-S03 | 失败保持旧活动路由，不将部分成功上报为全成功 |
| 关联需求 | UR-05、UR-06 |

#### 2.2.3.3 SINK-SC-008 正常停止服务

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["进程管理系统发出关闭"] --> B["停止新的修改和消费准入"]
 B --> C["暂停 Consumer，阻止新写入"]
 C --> D["等待在途 I/O 安全结束或隔离"]
 D --> E{"安全收敛?"}
 E -->|否| X["报告超时 / 未收敛保护"]
 E -->|是| F["可靠消息正确 ACK 或保留未 ACK"]
 F --> G["按引用关闭 Sink 和 NATS"]
 G --> H["退出；不更改 desired_state"]
```

<p class="figure-caption">图 2-11 SINK-SC-008 业务活动图</p>

<p class="table-caption">表 2-13 SINK-SC-008 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 进程管理系统 |
| 业务目标 | 正常停止服务 |
| 前置条件 | 进程正在运行 |
| 主要异常 | 未结束 I/O、NATS 不可达、关闭超时 |
| 后置条件 | 不提前 ACK、无不安全资源复用 |
| 关联需求 | UR-03、UR-06 |
| SINK-SC-008-S01 主流程 | 正常停止进程并保全交付责任 |
| SINK-SC-008-S02 关键边界 | 重复关闭、待处理消息及共享资源 |
| SINK-SC-008-S03 异常与恢复 | 关闭超时、未收敛 I/O 与安全退出 |

#### 2.2.3.4 SINK-SC-009 重启加载新配置

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["操作系统重启进程"] --> B["按关闭契约处理原进程"]
 B --> C["读取全部当前配置与版本"]
 C --> D{"配置与旧资源安全?"}
 D -->|否| X["不可就绪，报告冲突"]
 D -->|是| E["恢复期望状态与 durable 身份"]
 E --> F["仅启动 desired START 的 Delivery"]
 F --> G["返回当前活动修订与逐对象实际状态"]
```

<p class="figure-caption">图 2-12 SINK-SC-009 业务活动图</p>

<p class="table-caption">表 2-14 SINK-SC-009 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 进程管理系统 |
| 业务目标 | 重启加载新配置 |
| 前置条件 | 已运行过旧实例 |
| 主要异常 | 重启配置不兼容、旧监听未隔离 |
| 后置条件 | 按新配置或报告不可就绪，不复用旧缓存 |
| 关联需求 | UR-03、UR-05、UR-06 |
| SINK-SC-009-S01 主流程 | 重启服务并加载正式新配置 |
| SINK-SC-009-S02 关键边界 | Service 参数变更和手动 STOP 保持 |
| SINK-SC-009-S03 异常与恢复 | 配置非法、端口占用及旧资源未收敛 |

### 2.2.4 SINK-UC-04 获取运行指标并诊断交付故障

| 项目 | 完整业务用例 |
|---|---|
| 业务目标 | 获取运行指标并诊断交付故障 |
| 关联 UR 与细化 SC | UR-04、UR-06；SINK-SC-006/013/014 |
| 前置条件及范围 | 真实 Common/专用 RPC、Watch 与指标窗口 |
| 主要业务流程 | 查询状态/指标/事件→分阶段诊断→订阅首帧及变化→取消 |
| 关键边界、异常与恢复 | 空样本、错误 Topic、慢消费 Gap、鉴权撤销与诊断超时；禁止写入副作用 |
| 验收设计与证据 | §10.2.4；记录真实数据、状态、确认、副作用及故障前后证据 |

#### 2.2.4.1 SINK-SC-006 查询服务、Sink、Delivery 和指标

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["调用方选择查询"] --> B["应用层授权并校验 query 权限"]
 B --> C{"通过?"}
 C -->|否| X["返回认证 / 权限错误"]
 C -->|是| D["读取当前生效对象快照和指标"]
 D --> E{"指定对象存在?"}
 E -->|否| Y["返回 NOT_FOUND"]
 E -->|是| F["分页、标记指标是否可用"]
 F --> G["返回快照，无外部 I/O 副作用"]
```

<p class="figure-caption">图 2-13 SINK-SC-006 业务活动图</p>

<p class="table-caption">表 2-15 SINK-SC-006 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | gRPC 调用方 |
| 业务目标 | 查询服务、Sink、Delivery 和指标 |
| 前置条件 | gRPC 管理入口可用 |
| 主要异常 | 未认证、无权限、无对应对象、Metrics 不可用 |
| 后置条件 | 返回生效状态快照，查询不触发目标连接 |
| 关联需求 | UR-06 |
| SINK-SC-006-S01 主流程 | 查询服务、Delivery、Sink、Metrics 与事件 |
| SINK-SC-006-S02 关键边界 | 无数据、统计窗口、分页和不可用指标 |
| SINK-SC-006-S03 异常与恢复 | 无权限、对象不存在、部分进程不可用 |

#### 2.2.4.2 SINK-SC-013 诊断数据派发链路

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["运维调用方指定 Delivery 和诊断范围"] --> B["验证身份、权限与对象"]
 B --> C{"准入成功?"}
 C -->|否| X["返回拒绝及原因"]
 C -->|是| D["检查 NATS / JetStream 连通、消费与积压证据"]
 D --> E["检查 Delivery 状态、匹配、过滤与调度证据"]
 E --> F["检查 Sink 连接、Adapter 与目标响应证据"]
 F --> G{"证据覆盖完整且均成功?"}
 G -->|是| H["返回已验证范围内 PASS"]
 G -->|否| I["返回 FAIL / PARTIAL / UNKNOWN 与缺失阶段"]
 H --> J["只读返回阶段证据，不执行业务写入"]
 I --> J
```

<p class="figure-caption">图 2-14 SINK-SC-013 业务活动图</p>

<p class="table-caption">表 2-16 SINK-SC-013 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 授权运维调用方 |
| 业务目标 | 诊断数据派发链路 |
| 前置条件 | 有效身份、诊断范围及目标 Delivery；部分依赖不可用时仍返回已取得的证据 |
| 主要异常 | NATS 不可达、Consumer 积压、目标连接失败、目标写入证据缺失、诊断超时 |
| 后置条件 | 提供有时间戳的阶段状态与证据；不修改业务 ACK、配置或 Delivery 期望状态 |
| 关联需求 | UR-06 |
| SINK-SC-013-S01 主流程 | 分阶段诊断 NATS、Delivery、Sink 和目标 |
| SINK-SC-013-S02 关键边界 | 阶段跳过、证据缺失与结果 UNKNOWN |
| SINK-SC-013-S03 异常与恢复 | 超时、权限拒绝、依赖不可达及无副作用 |

#### 2.2.4.3 SINK-SC-014 初始化并周期生成派发指标

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["服务进程启动"] --> B["统计组件加载配置并初始化空窗口"]
    B --> C{"配置合法?"}
    C -->|否| X["报告初始化异常"]
    C -->|是| D["等待统计周期"]
    E["派发操作完成或运行状态变化"] --> F["记录基础计数、耗时和状态"]
    F -.-> G["窗口基础数据"]
    D --> H["计算窗口指标和覆盖时长"]
    G -.-> H
    H --> I["原子发布统计快照"]
    I --> D
```

<p class="figure-caption">图 2-15 SINK-SC-014 周期统计业务活动图</p>

<p class="table-caption">表 2-17 SINK-SC-014 用例说明与规定场景</p>

| 要素 | 内容 |
|---|---|
| 参与者 | 部署/进程管理系统触发启动；后续周期调度属于服务自动行为，不虚构外部请求方 |
| 业务目标 | 启动统计组件，自动周期产出可查询且口径清晰的指标 |
| 前置条件 | Sink Service 启动，统计配置已提供 |
| 主要异常 | 配置无效、首次窗口不足、无事件、无耗时样本、重启、统计任务超期、配置热变更 |
| 后置条件 | 统计快照具有准确计算时间、窗口与就绪状态；不影响派发主路径 |
| 关联需求 | UR-04 |
| SINK-SC-014-S01 主流程 | 初始化为 NOT_READY，首个周期生成带覆盖时长的快照，后续持续更新 |
| SINK-SC-014-S02 关键边界 | 空窗口、窗口未填满、无延迟样本、周期与窗口不一致、查询不同窗口 |
| SINK-SC-014-S03 异常与恢复 | 非法配置、重启重置、热变更窗口重建、慢计算跳周期不重入 |

## 2.3 关键业务交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant C as Collector
    participant N as NATS Core/JetStream
    participant S as Sink Reliable Worker
    participant K as Kafka
    participant D as DLQ
    C->>N: 发布 SampleBatch v4 (Reliable)
    N->>S: 投递设备级持久消息
    S->>S: 校验身份/点表、构造设备批
    S->>K: 发送设备级 Kafka 记录
    alt Kafka 明确成功
        K-->>S: Producer ACK
        S->>N: JetStream ACK
    else Kafka 明确永久失败/重试预算耗尽
        K-->>S: 明确失败
        S->>D: 按策略交接真实死信
        D-->>S: 持久确认
        S->>N: 在死信确认后 ACK 原消息
    else Kafka 超时且结果不确定
        S->>S: 标记 UNKNOWN、保留身份及在途所有权
        S-->>N: 不确认成功，按有界恢复裁决
    end
```

<p class="figure-caption">图 2-16 Sink Reliable ACK / DLQ / UNKNOWN 边界时序图</p>

## 2.4 用例覆盖检查

SINK-SC-004 的边界场景包含实时过期丢弃、恢复仅输出最新值；SINK-SC-005 的异常/恢复场景包含临时故障持续退避、不可恢复错误入 DLQ、DLQ 满时保持未 ACK 责任、源 Stream 满时的告警；SINK-SC-010/11 的恢复场景包含 Reliable 自动补发限流、与 Realtime 的目标资源隔离、重复投递去重及同一 Durable 的先后顺序。上述条件必须在第 10 章以参数化测试分别验证，不能仅用一个成功恢复测试代替。


第 2 章共 14 项 UC、42 个规定场景，覆盖 UR-01～UR-06。每个 `UC-xx-S01/S02/S03` 均是第 10 章 System Test 的最低场景基线；图中关键分支以及各场景表中的并列异常必须逐项验证，不能以单一正常路径代表场景通过。测试矩阵必须同时记录 UR、UC 场景、测试标识、预期结果和实际执行证据。

SINK-SC-012 仅查询死信与积压证据，外部运维工具负责重放；SINK-SC-013 仅提供可证实范围内的链路诊断，不替代 CLI 的跨服务诊断，也不产生业务写入。启动、重启、关闭的运行机制在第 4 章定义，用例视图只描述其可观察业务结果。

<p class="table-caption">表 2-18 现行约束：用例视图</p>

| 用例 | 输入与约束 | 可观察输出 |
|---|---|---|
| 冷启动 | SERVICE_ID、CONFIGURATION_ENDPOINT；Configuration 当前配置有效 | Common READY/DISABLED/DEGRADED 与真实依赖状态 |
| 业务运行 | 有效 Farm、Service、Task、完整资源关联 | 从 NATS Core/JetStream 消费 Collector 的实时/可靠 SampleBatch，按 task_delivery 派发到 Gateway1 工业目标、Redis 或 Kafka，并对每个目标执行对应的可靠性与质量规则。 |
| 配置更新 | CLI 显式 Reload，类型化 RuntimeConfig | APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 与已生效摘要 |
| 故障恢复 | 当前实际业务依赖异常、Configuration 断联 | 不伪造成功，不丢既有可靠业务责任 |
| 容器退出 | SIGTERM、受控 Docker/Compose | 安全释放业务资源、完成或记录在途责任 |

**专项工况：具体 SC 的测试与验收**

本节业务用例是正式测试分母来源，不以当前已有测试文件决定覆盖范围。每个用例必须建立至少一条可执行且可观察的测试用例映射；正常、异常、边界及必要重启分支按总体设计第 5 章的二维范围/目标分类。性能测试先建立有效实测基线；只有存在正式生产目标时才评价目标达标，可靠性硬约束始终单独验收。

<p class="table-caption">表 2-19 业务用例及测试用例追溯与验收条件</p>

| 对应 TC | 工况 ID | 行为与约束 | 前置及输入 | 执行事件 | 拒绝/异常分支 | 观测与验收 | 环境前置 | 范围/目标 | 执行证据标识 |
|---|---|---|---|---|---|---|---|---|---|
| SINK-TC-01 | RE-01 | NATS 消费与交付配置 | Realtime/Reliable 订阅及 Delivery 规则 | 从两个 NATS 通道接收事件并根据 Delivery 配置派发 | 无 Delivery 或跨 Farm 引用不能错误投递 | 只有配置批准的出口接收到对应 device/point 数据 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 执行时关联实际证据 |
| SINK-TC-01 | RE-02 | Gateway1 工业输出 | 地址/点表映射、断链 | 将工业变量通过 G1 接口更新，并以独立协议客户端读取 | 网络失败、错误变量/地址不能伪装可读新值 | G1 工业客户端可观察点名、时标、质量和映射 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 执行时关联实际证据 |
| SINK-TC-01 | RE-01 | Redis 最新值 | 设备、点、质量及时间 | 投递旧、新、坏质量点到 Redis 并读取 TTL 和时间 | 过期值不得覆盖更新值，坏质量不能被改为 GOOD | Redis 键、值、质量、新鲜度与输入逐点对应 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 执行时关联实际证据 |
| SINK-TC-02 | RE-03 | Kafka 历史写入 | 批次、重试、背压 | 发布混合设备可靠 Kafka 批次、延迟/拒绝 broker ACK | broker 未 ACK 时不可提前确认源 JetStream | 按 record_id 核验编码、分区、实际 broker ACK 和源责任 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`functional` | 执行时关联实际证据 |
| SINK-TC-02 | RE-06 | 投递故障与 DLQ | 部分失败、重启；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 目标失败、重启、不可重试记录转 DLQ 并重试；记录注入、检测、恢复起止时间及故障前中后数据 | DLQ 失败不能吞掉源消息，部分成功不能全确认 | 每项请求的 ACK、重试、DLQ 与最终业务责任清晰；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 执行时关联实际证据 |
| SINK-TC-04 | RE-11 | 吞吐与资源约束 | 多通道并发负载；记录总测量时间、稳态采样窗口和并发数 | 使用不同设备并发/批大小实测真实 Kafka 与 G1/Redis 出口；预热后计算吞吐均值、P50/P95/P99、CPU/RSS 分布及资源峰值 | 超载必须表现为有界背压或清晰失败，不得静默丢可靠批次 | 记录真实速率、积压、CPU/RSS 与 ACK 完整率的能力曲线；记录窗口样本量、实际完成量和统计方法，能力测量与目标验收分开裁决 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`performance` | 执行时关联实际证据 |
| SINK-TC-03 | RE-08 | Reload 热切换责任 | 新旧 Delivery 配置和在途批次；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 显式 Reload 并跟踪旧/新交付；记录注入、检测、恢复起止时间及故障前中后数据 | 不得旧批次丢失或新批次双投 | 每条消息责任与已生效配置可追溯；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 执行时关联实际证据 |
| SINK-TC-03 | RE-12 | SIGTERM 在途 ACK | 可靠投递进行时结束服务；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 发出 SIGTERM、检查 broker ACK；记录注入、检测、恢复起止时间及故障前中后数据 | 不得未确认即 ACK JetStream | 持久可靠责任在关闭/恢复过程中不丢失；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 执行时关联实际证据 |
| SINK-TC-02 | RE-05 | 输出策略与多 Durable 结算 | 多出口、多 Durable 与目标失败；故障注入持续时间、检测与恢复观察窗口在执行配置中明确并记录实际时间 | 独立触发部分出口失败和正常交付；记录注入、检测、恢复起止时间及故障前中后数据 | 一个 Durable 成功不得确认其他失败责任 | 逐出口 ACK、DLQ 与重试状态准确；用独立观测校验业务终局；验证数据完整性、控制安全或资源释放硬约束，恢复用时独立形成实测基线 | 隔离 DTO、固定输入；真实中间件按场景声明 | `module`/`reliability` | 执行时关联实际证据 |

TC 定义与 pytest nodeid 不等价；只有收集、环境声明和断言实证完备后才可建立正式映射。性能先实测、后由业务需求批准能力目标，不制造数值门槛。


业务用例既允许由多个单元断言证明内部算法，也必须有模块级实际行为证据。涉及两模块或完整源至终点的验证应分别由跨模块和全链路测试矩阵独立承担，不得用内部 Mock 取代工业真实读回。

<p class="table-caption">表 2-20 归并需求—用例—异常覆盖矩阵</p>

| 原始需求 | 最小关联用例/场景 | 正常及异常覆盖内容 |
|---|---|---|
| UR-01 | SINK-SC-004 | 实时派发与三种输出 |
| UR-02 | SINK-SC-005 | 历史派发、ACK、重投与持久化界限 |
| UR-03 | SINK-SC-002/003 | Delivery 启停与资源所有权 |
| UR-04 | SINK-SC-006 | 指标周期计算的空样本与 P99 |
| UR-05 | SINK-SC-007 | 配置更新、安全 Reload |
| UR-06 | SINK-SC-006/013/014 | 统一 gRPC、诊断与指标异常 |
| UR-07 | SINK-SC-001/008/009 | 服务启动、停止、重启及在途 ACK 安全恢复 |

本表列出七项 UR 到业务场景的覆盖关系；各场景异常 ID 必须追溯至第 1 章对应 UR 的异常及处理，并在第 10 章形成明确验收判据。

正式 UC→TC 对应关系见 §10.4。全部 7 项 UR 的正常、边界、异常和恢复条件应可由 UC→SC→TC 反向追溯；上述细化 SC 不是额外正式 UC。

# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

本图将第 2.1 节的单一 P0 分解为 P1～P5，并保持 E1～E8 及 F01～F14 边界流平衡。Main 持有活动配置与 RPC 入口，Realtime/Reliable 独立进程持有各自消费和 Adapter 资源；Kafka ACK 和 JetStream ACK 是不同完成边界。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    E1["E1 NATS Core / JetStream"] -->|"F01 Realtime"| P2(["P2 RealtimeDelivery"])
    E1 -->|"F01 Reliable"| P3(["P3 ReliableDelivery"])
    P3 -->|"F02 JetStream ACK/NAK"| E1
    E2["E2 Configuration Service"] -->|"F03"| P1(["P1 DeliveryControl"])
    E3["E3 CLI/管理调用方"] -->|"F04"| P1
    P1 -->|"活动配置/运行意图 IPC"| P2
    P1 -->|"活动配置/运行意图 IPC"| P3
    P1 -->|"实际管理结果"| P5(["P5 Observability"])
    P5 -->|"F05"| E3
    P2 -->|"Realtime 有效批次"| P4(["P4 SinkAdapterManager"])
    P3 -->|"Reliable 有效批次"| P4
    P4 -->|"F06"| E4["E4 Redis"]
    P4 -->|"F07 Modbus Server 读响应"| E5["E5 外部 Modbus Client"]
    E5 -->|"F08 工业读请求"| P4
    P4 -->|"F09"| E6["E6 Gateway G1"]
    E6 -->|"F10"| P4
    P4 -->|"F11 Kafka 设备记录"| E7["E7 Kafka"]
    E7 -->|"F12 Kafka Producer 结果"| P4
    P4 -->|"可靠终局结果"| P3
    P3 -->|"F13 死信交接"| E8["E8 JetStream DLQ"]
    E8 -->|"F14 死信持久确认"| P3
    P2 -->|"交付和异常证据"| P5
    P3 -->|"确认/积压和故障证据"| P5
    P4 -->|"Adapter 逐项结果"| P5
```

<p class="figure-caption">图 3-1 Sink Level 1 DFD 及外部边界平衡</p>

<p class="table-caption">表 3-1 Sink Level 1 组件输入输出、职责、持有状态及边界</p>

| 组件 | 输入 | 输出 | 核心职责 | 持有状态 | 责任边界 |
|---|---|---|---|---|---|
| P1 DeliveryControl | F03/F04、子进程 IPC 回执 | 活动 DTO/Hash、运行命令与管理证据 | Main 进程配置与运行态协调 | 最后成功配置、Delivery 运行期意图、Worker 监督 | Start/Stop 不直接修改 Configuration 持久配置 |
| P2 RealtimeDelivery | NATS Core、有效配置 | 最新值及质量时标、Adapter 批次 | 实时过滤、过期与有界输出调度 | 最新值缓存与待发送状态 | 不执行 JetStream Reliable ACK |
| P3 ReliableDelivery | JetStream、适配器结果、DLQ 回执 | ACK/NAK/DLQ 及可靠批次 | 消费确认、顺序及失败恢复 | Consumer 游标、未确认批次、顺序栅栏 | 不能将 Kafka ACK 冒充 TDengine 持久化 |
| P4 SinkAdapterManager | 实时/可靠批、协议请求和写确认 | Redis/Modbus/G1/Kafka 数据与结果 | 目标协议 Adapter 与映射 | 各 Worker 独立客户端/Server 和未完成 I/O | 各目标确认语义分离，禁止隐式控制写入 |
| P5 Observability | P1～P4 的真实状态及证据 | Common/专用查询、指标和 Watch | 有界状态聚合、事件与诊断 | 运行指标及事件快照 | 只读诊断不得触发派发或重试 |


<p class="table-caption">表 3-2 Level 0 至 Level 1 的 F 数据流平衡</p>

| Level 0 外部流 | Level 1 边界 | 业务含义 |
|---|---|---|
| F01/F02 | E1 ↔ P2/P3 | Realtime 接收；Reliable 接收与安全 ACK/NAK |
| F03 | E2 → P1 | 统一 DTO 与全局 Hash |
| F04/F05 | E3 → P1、P5 → E3 | 管理调用与真实返回 |
| F06 | P4 → E4 | Redis 最新值 |
| F07/F08 | P4 ↔ E5 | Sink 本地 Modbus TCP Server 的工业读取 |
| F09/F10 | P4 ↔ E6 | G1 测量注入、Lease 和真实逐项结果 |
| F11/F12 | P4 ↔ E7 | Kafka 设备批及 Producer ACK/UNKNOWN |
| F13/F14 | P3 ↔ E8 | DLQ 持久交接与确认 |

## 3.2 领域数据模型

### 3.2.1 组件结构和进程边界

Sink Service 的技术 Service Schema（gRPC、NATS、受控调用者、指标窗口及部署路径）由 Infrastructure 配置解析器校验；Application 负责显式配置来源、运行配额和 Reliable 交付策略，再校验跨文档业务一致性；Domain 仅保存配置身份、状态与通用局部不变量。Configuration 当前 RuntimeConfig 与经授权的内存活动配置均经过适用的技术 Schema 与应用业务校验，Domain 不承担服务级配置装配，也不依赖技术端点或证书。


```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
 UI["CLI / Web UI"] --> RPC["Main：13 RPC / 鉴权"]
 RPC --> CFG["Configuration 当前资源 / CAS / 运行事件"]
 RPC --> CTRL["Delivery 控制 / 运行状态与指标聚合"]
 CFG --> CTRL
 CTRL <-->|"有界 IPC：命令、结果、状态、指标"| RT["Realtime Runtime"]
 CTRL <-->|"有界 IPC：命令、结果、状态、指标"| RL["Reliable Runtime"]
 N["NATS Core"] --> RT
 J["JetStream"] --> RL
 RT --> AT["各自进程内的 Sink Adapter"]
 RL --> AT
 AT --> S["外部 Redis/Modbus/Gateway/Kafka 目标"]
```

<p class="figure-caption">图 3-2 Sink Service 逻辑组件结构</p>

<p class="table-caption">表 3-3 组件职责与非职责</p>

| 组件 | 职责 | 不承担 |
|---|---|---|
| Main / gRPC | 唯一对外 RPC、内部网络隔离、配置快照、Delivery 管理、状态与指标聚合、诊断 | NATS 样本解码及目标业务写入 |
| ProcessSupervisor | 创建、监控、重启/停止两个子进程；按子进程状态判定就绪 | 自动跨容器抢占 Delivery |
| WorkerControl | 经 IPC 接收已校验的配置版本和命令，回报真实运行状态、错误及指标 | 对外 gRPC、业务配置数据写入 |
| DeliveryRuntime | 本通道 Delivery 生命周期、过滤/策略、确认责任 | 跨进程共享 Adapter 对象 |
| SinkRuntime / SinkManager | 在子进程内持有连接、共享引用、写入额度与未收敛 I/O | 跨进程 Python 对象共享 |
| Realtime Consumer | NATS Core 订阅、解码和最新值缓存 | JetStream ACK/DLQ |
| Reliable Consumer | JetStream 消费、ACK/NAK/InProgress、重试及 DLQ | 实时覆盖语义 |
| Metrics / Diagnose | Main 汇总子进程真实证据；超时或断连返回 UNKNOWN/DEGRADED | 将子进程无响应解释为健康 |

### 3.2.2 静态多实例逻辑边界

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
 UI["CLI / Web UI：人工静态分配 Delivery / Sink"]
 N["NATS Core / JetStream"]
 subgraph A["容器 A：独立配置域"]
   MA["Main / 唯一 gRPC / 配置管理"]
   RA["Realtime 子进程"]
   LA["Reliable 子进程"]
   MA <-->|"IPC"| RA
   MA <-->|"IPC"| LA
 end
 subgraph B["容器 B：独立配置域"]
   MB["Main / 唯一 gRPC / 配置管理"]
   RB["Realtime 子进程"]
   LB["Reliable 子进程"]
   MB <-->|"IPC"| RB
   MB <-->|"IPC"| LB
 end
 UI --> MA
 UI --> MB
 N --> RA
 N --> LA
 N --> RB
 N --> LB
 RA --> TA["A 拥有的目标 Sink"]
 LA --> TA
 RB --> TB["B 拥有的目标 Sink"]
 LB --> TB
```

<p class="figure-caption">图 3-3 双容器静态分配逻辑架构</p>

每个容器实例固定包含 Main、Realtime、Reliable **三个进程**，三个进程分别具有独立的 asyncio 事件循环；两种子进程均创建，但只为本通道的 `desired_state=START` Delivery 创建业务 Task。一个容器就是一个独立服务运行实例与一个受管进程组；配置持久化权威仍统一属于 Configuration；多容器仅通过 CLI/Web UI 分配互不冲突的 Delivery/Sink，不建立中心协调服务、选主或自动迁移。IPC 仅在同一容器内部传递管理信息，**不传输采样数据**。

### 3.2.3 批量处理组件边界

每个数据进程采用**批量消息接入 → 批内逐测点校验与路由 → 按 Delivery 聚合 → Adapter 批量输出**的流水线，优先减少每测点独立解析、重复配置查找、Python 对象构造和网络往返。单批固定一次来源和版本校验；批内身份、质量、时间及 TTL 必须逐项验证，不因批处理改变原有逐点业务语义。相同来源可一次匹配对应 Delivery，随后仅将匹配测点放入其有界缓存/发送批次；不把全部风机批次广播给所有 Delivery 再逐点过滤。

- **Realtime**：按点替换最新缓存；仅批内有效点参与写入，过期/冲突逐点统计；按输出策略成批提交，慢 Sink 不阻塞接收事件循环的其它 Delivery。
- **Reliable**：消费单位为 JetStream 的**完整批量消息**；允许按目标 Adapter 上限拆为多个 I/O 子批，但必须在整条源消息的每个测点已成功确认或已持久转移到 DLQ 后才 ACK 源消息。未决点保留在 Broker 未 ACK 消息内，必要的去重/已确认进度依赖目标幂等契约；不得把仅内存中记录的部分成功当成崩溃可恢复事务。
- **Main**：IPC 仅传已校验配置代、控制命令、状态、聚合统计和受限诊断结果；不得传递高频批量采样。进程级 CPU 并行不能取代单进程热点优化。

**进程内部的三层边界。** Application `WorkerCoordinator` 负责 Watchdog、Delivery 收敛、事件环延迟及指标窗口策略；Infrastructure Worker 仅负责配置代读取、进程级 IPC 与证据序列化。Reliable 的源消息选择、目标写入终态判定、ACK/重试/DLQ 状态机由 Application `ReliableDeliveryEngine` 管理；JetStream 连接、Durable/Stream 校验、DLQ 持久发布及消息 ACK/NAK/租约续期适配由 Infrastructure 实现，并经 `ReliableMessagePort` 隔离技术接口。Configuration 强类型运行 DTO 的 gRPC 获取、wire 校验和技术资源装配属于 Infrastructure `runtime_config`；Application 只检查 DTO 的业务引用及安全生效规则；Domain 不解析本地配置文件、Template/YAML 或访问 Configuration SQLite。物理目标并发额度对同一端点的所有 Sink ID 取已声明最大安全在途数的最小值；动态配置收缩时，既有在途操作保留占用，新操作需等到在途数小于新限额。取消后物理 I/O 不确定时目标隔离与许可保留不因容量调整而解除。

### 3.2.4 Delivery、Consumer 与目标关系

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
  class DeliveryInstance {
    +delivery_id
    +sink_id
    +mode
    +desired_state
    +device_group
  }
  class DeliveryRuntime {
    +actual_state
    +active_config_hash
    +start()
    +stop()
  }
  class Consumer {
    <<interface>>
    +start()
    +stop()
    +ack()
  }
  class SinkRuntime {
    +sink_id
    +inflight
    +open()
    +write()
    +close()
  }
  class SinkPort {
    <<interface>>
    +open()
    +write()
    +health()
    +close()
  }
  DeliveryInstance "1" --> "1" DeliveryRuntime
  DeliveryRuntime "1" --> "1" Consumer
  DeliveryRuntime "0..*" --> "1" SinkRuntime
  SinkRuntime "1" --> "1" SinkPort
```

<p class="figure-caption">图 3-4 Sink、Delivery、Consumer 与 Adapter 关系</p>

## 3.3 状态机

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
  [*] --> STOPPED
  STOPPED --> STARTING: desired START
  STARTING --> RUNNING: 消费与目标就绪
  STARTING --> FAILED: 启动失败
  RUNNING --> DEGRADED: 消费或目标不可用
  DEGRADED --> RUNNING: 依赖恢复且 desired START
  DEGRADED --> FAILED: 需要重建运行资源
  FAILED --> STARTING: desired START 且可重试
  STARTING --> STOPPING: desired STOP
  RUNNING --> STOPPING: desired STOP
  DEGRADED --> STOPPING: desired STOP
  FAILED --> STOPPING: desired STOP
  STOPPING --> STOPPED: 消费及 I/O 安全收敛
```

<p class="figure-caption">图 3-5 Delivery 运行状态机</p>

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
  [*] --> CLOSED
  CLOSED --> OPENING: 第一个活跃引用
  OPENING --> OPEN: 目标已就绪
  OPENING --> FAILED: 建连失败
  OPEN --> DEGRADED: 写入或连接故障
  DEGRADED --> OPENING: 可安全重连
  OPEN --> CLOSING: 最后引用释放
  DEGRADED --> CLOSING: desired STOP 无引用
  CLOSING --> CLOSED: 底层 I/O 安全结束
  CLOSING --> BLOCKED: 未结束 I/O
  BLOCKED --> CLOSING: 安全结束或隔离证据
  FAILED --> OPENING: 存在引用且可恢复
```

<p class="figure-caption">图 3-6 Sink 共享连接生命周期</p>

交付业务结果 `CONFIRMED/FAILED/UNCERTAIN` 与底层 I/O `IN_FLIGHT/SETTLED/ISOLATED` 是两个不同维度；`UNCERTAIN` 不可提前释放或重新使用可能冲突的连接。相同 SinkRuntime 的两个 Delivery 可以共享物理连接，但任何一个的 ACK、过滤、期望状态与指标均独立。

## 3.4 错误类设计

<p class="table-caption">表 3-4 Sink 异常、禁止行为与恢复判据</p>

| 类型 | 禁止行为 | 恢复及独立证据 |
|---|---|---|
| 类型化配置不合法或 Reload 失败 | 部分子进程采用新配置；旧 Hash 误报已生效 | Main/Worker 均确认安全切换 |
| NATS 过期样本或 Realtime 目标失败 | 伪装最新数据、无限积压 | 实时目标独立读回及质量时标 |
| Kafka ACK、JetStream ACK 顺序错误 | Kafka 未安全受理即确认源可靠记录 | 两段确认时序与身份对账 |
| 可靠提交 UNKNOWN 或重复消息 | 盲目更换业务身份重发、误判已完成 | 原身份、幂等性与独立 Kafka 记录 |
| 子进程崩溃/未收敛目标 I-O | 假报 CLOSED、重新分配仍占用资源 | 子进程终结和真实资源清理结果 |

## 3.5 组件协作

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  N["Core NATS"] --> F["身份与来源校验"]
  F --> L["每 Delivery 最新值"]
  L --> P["周期 / 变化 / 保底"]
  P --> W["SinkRuntime.write"]
  T["周期触发"] --> P
  W --> M["确认结果与 Metrics"]
```

<p class="figure-caption">图 3-7 实时 Delivery 内部协作</p>

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  J["JetStream 独立 Durable"] --> F["已冻结过滤规则"]
  F --> W["可靠 Sink.write"]
  W --> E{"业务确认?"}
  E -->|是| A["ACK"]
  E -->|否或不明| R["退避重投"]
  R --> D["永久错误才发布死信"]
  D -->|PubAck| A
```

<p class="figure-caption">图 3-8 历史 Delivery 内部协作</p>

# 4. 进程视图

## 4.1 模块生命周期状态机

Sink Service Main 的 Common `RuntimeState` 严格独立于各 Delivery/Worker 的运行态。三进程均具备可核验的配置代和健康证据才能报告 READY；启动时 Configuration 暂不可达使用内部 WAITING_CONFIG 重试，但公共运行态映射为 `RUNTIME_STARTING`。服务已经关闭后不提供虚构的 `RUNTIME_STOPPED` gRPC 枚举。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
    [*] --> STARTING
    STARTING --> WAITING_CONFIG: Configuration 暂不可达
    WAITING_CONFIG --> WAITING_CONFIG: 有界退避重试
    WAITING_CONFIG --> READY: 配置完整/Worker 就绪
    STARTING --> READY: DTO 与 Worker 均就绪
    STARTING --> FAILED: 无法恢复的配置/初始化错误
    WAITING_CONFIG --> FAILED: 配置校验明确失败
    READY --> DEGRADED: 子进程/目标健康异常
    DEGRADED --> READY: 依赖恢复与角色证据就绪
    READY --> STOPPING: 收到容器停止
    DEGRADED --> STOPPING: 收到容器停止
    WAITING_CONFIG --> STOPPING: 收到容器停止
    FAILED --> STOPPING: 安全清理
    STOPPING --> STOPPED: 在途完成或隔离并释放全部资源
    STOPPED --> [*]
```

<p class="figure-caption">图 4-1 Sink Main 生命周期与 Common 状态映射</p>

| Main 内部状态 | Common RuntimeState | 业务意义 |
|---|---|---|
| STARTING / WAITING_CONFIG | RUNTIME_STARTING | 尚无有效活动配置或实际 Worker 证据，不得 READY |
| READY | RUNTIME_READY | Main/Realtime/Reliable 全部有效就绪，不代表所有目标已完成交付 |
| DEGRADED | RUNTIME_DEGRADED | Main 可查询但 Worker/目标异常真实可见 |
| FAILED | RUNTIME_FAILED | 确认不可恢复错误，不自动宣布运行正常 |
| STOPPING | RUNTIME_STOPPING | 未结束 I/O 不得假释放或报告 DONE |
| STOPPED | 无在运行的 gRPC 状态 | 独立 Delivery 状态由专用 GetDelivery 返回 |

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["容器启动 Main / 请求 Configuration DTO"] --> B{"Configuration 可达且 DTO 有效?"}
 B -->|暂不可达| W["WAITING_CONFIG：有界重试"]
 W --> A
 B -->|已确认非法| X["FAILED：报告配置/关联错误"]
 B -->|是| C["Main 建立 gRPC 及本地 IPC"]
 C --> D["分别创建 Realtime、Reliable 子进程"]
 D --> E["对子进程发送已验证的配置代和本通道 Delivery 集合"]
 E --> F["子进程仅启动期望 START 的 Delivery Tasks"]
 F --> G{"两个子进程均已确认当前代和就绪?"}
 G -->|否| H["DEGRADED：保留 Main gRPC，监督重试"]
 G -->|是| I["READY：可查询状态、指标和诊断"]
```

<p class="figure-caption">图 4-2 Main 统一启动与子进程就绪判定</p>

### 4.2.2 退出流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["Main 收到容器终止信号"] --> B["停止受理新配置与 START"]
 B --> C["IPC 通知 Realtime/Reliable 停止消费"]
 C --> D["各子进程等待自身在途 I/O 安全收敛"]
 D --> E{"两个子进程均确认安全停止?"}
 E -->|是| F["释放 Adapter、连接与订阅"]
 F --> G["Main 回收子进程并关闭 gRPC"]
 E -->|否| H["报告未收敛；停止超时不可冒充安全释放"]
```

<p class="figure-caption">图 4-3 三进程优雅关闭</p>

**停止与重启。** Main 监督两个子进程，异常退出时仅重建故障角色；重建进程必须从 Main 获取最新**已提交**配置代、持久期望状态，禁止重建 STOP Delivery。进程崩溃后须先确认旧 OS 进程实际终止，重新绑定前仍须核对目标端口/租约、JetStream Durable 及外部副作用不确定性；Reliable 仅凭 Broker 未 ACK 消息恢复。若旧子进程还活着但失去 IPC，Main 不得并行启动第二个同角色消费者，必须先确认旧 PID 终止及可能的资源隔离。

**命令收敛。** Main 仅依据最后安全生效的 DTO/Hash 和任务当前允许状态下发带代际的 IPC；持久期望状态由管理调用方提交 Configuration 后显式 Reload；子进程只执行当前/更高有效代的命令，拒绝旧代重放，返回真实运行态。IPC 超时或子进程重启期间，外部 RPC 只可返回已受理及 UNKNOWN/PENDING，不得报告实际 RUNNING/STOPPED，直到具备子进程证据。正常关闭请求不得删除已提交的 START/STOP 意图。

## 4.3 运行时执行单元与任务映射

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
 CLI["CLI / Web UI"] --> GRPC
 subgraph C["Sink Service 容器：一个实例 / 三个 OS 进程"]
   subgraph M["PID 1：Main / asyncio Loop-M"]
     GRPC["唯一 gRPC Server：13 RPC"]
     CFG["Configuration RPC / 活动内存配置"]
     SUP["子进程 Supervisor / 状态汇总 / Metrics"]
     GRPC --> CFG
     GRPC --> SUP
   end
   subgraph R["子进程：Realtime / asyncio Loop-R"]
     NC["NATS Core Subscriber"] --> RE["Realtime Delivery Tasks"] --> RA["Realtime Adapter / Sink Pool"]
   end
   subgraph L["子进程：Reliable / asyncio Loop-L"]
     JC["JetStream Durable Consumer"] --> LE["Reliable Delivery Tasks"] --> LA["Reliable Adapter / Sink Pool"]
   end
   SUP <-->|"有界 IPC"| RE
   SUP <-->|"有界 IPC"| LE
 end
 NATS["NATS Core"] --> NC
 JS["JetStream"] --> JC
 RA --> T["Sink 目标"]
 LA --> T
```

<p class="figure-caption">图 4-4 单容器三进程及各自独立事件循环</p>

**进程边界。** Main 是容器 PID 1，负责创建、监控和回收两个子进程；仅 Main 监听外部 gRPC，两个子进程不开放 gRPC 服务或配置写接口。Realtime、Reliable 进程独立运行 asyncio，互不共享缓存、连接、Semaphore 或 Python 对象。单容器始终是三进程；没有对应 START Delivery 时，子进程保持轻量空闲，不建立无用订阅或目标连接。扩容只增加相同形态的容器实例，实例不判断自身是否处于多实例部署。

**IPC 最小契约。** Main 经容器内 Unix Domain Socket（或等价双向本地进程通道）发送带 `request_id`（仅内部 IPC 标识）、`generation`、`delivery_id` 的 START/STOP、APPLY、GET_STATUS、GET_METRICS、DIAGNOSE 和 SHUTDOWN 命令；子进程返回实际状态、运行版本、错误、有限大小的诊断/指标记录。IPC 帧必须有类型、长度上限、超时和关联请求标识；控制命令不得在 IPC 中夹带原始高频 SampleBatch。Main 对每个子进程只允许一个配置应用序列，允许彼此独立的只读查询。IPC 的内部 request_id 不改变任何外部 Proto 字段。

**性能隔离边界。** 每个进程各自事件循环，数据面不直接阻塞 Main 的事件循环；但共享容器 CPU 配额，满载 gRPC 的可用性仍须实测。Main 的 IPC 等待不得阻塞 asyncio 循环；超时返回 UNKNOWN/PENDING，不得把超时解释为未执行。

<p class="table-caption">表 4-1 执行单元、所有者与退出条件</p>

| 执行单元 | 所在进程 | 资源所有者与约束 |
|---|---|---|
| gRPC 请求、配置提交、指标聚合 | Main | 仅 Main 对外监听；请求超时仍保留有副作用命令的收敛跟踪 |
| 进程启动、停止、重启及 IPC | Main | Supervisor 管理两个子进程；绝不依赖子进程自动写配置 |
| NATS 订阅与消息回调 | Realtime | 只订阅归属本实例的来源；全部 Delivery 停止后关闭相关订阅 |
| 最新值缓存、调度 | Realtime | 每 Delivery 有界、串行，按 §8.5 保留质量、TTL 与版本语义 |
| JetStream Durable 消费、ACK/DLQ | Reliable | 每 Delivery 消费串行，持久身份稳定；不因 IPC 断连提前 ACK |
| Sink 连接与在途 I/O | 所属数据子进程 | 仅所有者释放资源；未收敛 I/O 不能因 Main 超时取消而视作已释放 |
| 统计、诊断原始记录 | 各子进程 | 产生真实证据并有界上报 Main；断连时旧快照标为不新鲜 |

## 4.4 并发、同步与调度

一个容器固定 Main、Realtime、Reliable 三进程。两个数据 Worker 分别拥有事件循环、Delivery Tasks、连接、I/O 配额及缓存，不能共享本地 Semaphore。单实例 30 台风机、Realtime 100 点和 Reliable 500 点/台、10 Hz 共 180000 值/s 是设计参考目标，**不是实测稳定能力**（实测见 §10.3.2）。

<p class="table-caption">表 4-2 运行资源所有权</p>

| 资源 | 所有者 | 额度/耗尽处理 |
|---|---|---|
| gRPC、配置、IPC 与指标聚合 | Main | 超时返回真实 PENDING/UNKNOWN；不处理高频源批 |
| 最新值缓存 | Realtime Delivery | `max_pending_points` 限制不同测点键；覆盖和过期规则见 §8.5 |
| Durable 消费 | Reliable Delivery | 每 Delivery 一个拉取批次在途，积压留在 Broker；ACK 见 §8.6 |
| Sink 连接与目标 I/O | 对应 Worker 的 SinkRuntime | `max_inflight_global` / `max_inflight_per_sink` 双额度；未终局不释放 |
| Kafka Producer | Reliable 进程内共享 SinkRuntime | 单共享连接，设备顺序算法见 §8.8 |
| 窗口与事件 | 相应 Worker | 有界存储，按 IPC 向 Main 报告 |

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant D as Delivery
    participant Q as SinkRuntime / 配额
    participant A as Adapter / 底层 I-O
    D->>Q: 申请写入
    Q->>Q: 获取进程及 Sink 额度
    Q->>A: 发起受控 I-O
    alt 安全终局
        A-->>Q: CONFIRMED / FAILED
        Q->>Q: 释放锁及额度
        Q-->>D: 返回结果
    else 超时但 I-O 未终局
        Q-->>D: UNKNOWN
        Note over Q,A: 原所有者继续持有任务及额度
        A-->>Q: 安全结束或可信隔离
        Q->>Q: 核实后释放
    end
```

<p class="figure-caption">图 4-5 目标 I/O 所有权与额度释放</p>

### 4.4.1 跨进程资源边界

`max_inflight_global` 为**每个 Worker 的独立额度**，不能叠加冒充物理目标共享限额。Realtime、Reliable 同时连接同一目标时，只有目标侧可验证配额、连接隔离或独立实例才能支持严格实时优先声明；补发优先次序属于 §8.9.1。

### 4.4.2 单实例资源预算

<p class="table-caption">表 4-3 并发、额度与背压：单实例资源预算</p>

| 压力源 | 第六章管理的资源 | 处理规则 |
|---|---|---|
| 批量输入与路由 | 有界订阅缓冲、来源索引 | §8.3～§8.4 |
| 实时值覆盖 | 有界缓存与写入额度 | §8.5 |
| Reliable backlog | 限制拉取和在途任务，消息保留于 JetStream | §8.6、§8.9 |
| Kafka CPU / 并发 | 独立 Reliable 事件循环、共享 SinkRuntime | §8.7～§8.8 |
| CPU / RSS / event-loop lag | 分进程采样并向 Main 汇总 | §8.11.3、§10.3.2 |

Publisher 供数不足时不能认定目标容量已达标；禁止用多容器汇总数字代替单实例性能报告。

### 4.4.3 Reliable 设备级并发执行模型

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    J[("JetStream")]
    subgraph R["Reliable：一个事件循环"]
       A["设备 A / Delivery Task A / Durable A"]
       B["设备 B / Delivery Task B / Durable B"]
       C["设备 C / Delivery Task C / Durable C"]
       A --> Q["共享 SinkRuntime / 配额"]
       B --> Q
       C --> Q
       Q --> P["共享 Kafka Producer"]
    end
    J --> A
    J --> B
    J --> C
    P --> K["Kafka Broker"]
```

<p class="figure-caption">图 4-6 设备级任务与共享目标资源</p>

一个单设备 Delivery 对应一个独立异步 Task 与 Durable；**同 Delivery 批次间串行，不同设备异步并发**。相同 `sink_id` 的任务共享连接、配额及资源所有权；能力上限取 Adapter `max_safe_inflight`、进程全局和每 Sink 限额的共同约束。STOP/Reload/崩溃的资源回收按 §4.2、§4.5；设备身份互斥、Kafka 分区、ACK 与顺序算法分别按 §8.4、§8.6、§8.8。不自动将多设备 Delivery 切分为多个 Task。

## 4.5 资源管理与故障恢复

**拉取与确认。** 服务端到期时间取本地拉取预算的一半，剩余时间用于网络和调度。每批独立收件箱到期后只接管已排队、仍在原额度内的投递。记录本地超时、消费者、流序号及重投次数。禁止跨批沿用未处理响应。停机时各可靠任务同时停止接纳并排空，共享生产者只由最后一个引用关闭。

**计时与路由。** write_timeout_ms 是业务观测时限，超时立即报告未决并保持源续约。原生客户端在无 Leader 时也会按请求时限过期累加器批次，原生时限取客户端默认 40 秒与业务时限的较大值。此值不延长业务时效、关机或验收限值。提交前已知无 Leader 时刷新元数据并退避重投。已提交的物理批次逐一等候原回执，记录主题、分区、来源样本、计数与终态，禁止以元数据恢复代替写入成功。

**原生写入。** 区分客户端在提交队列前明确拒绝、已提交等待确认、确认失败且影响未知。前者允许按源批重投。等待确认时保留原写入、设备顺序、配额及来源续期，超时只请求更新元数据，不并发提交新副本。原生结果仍未知时维持隔离并报告失败，禁止签发正常释放凭证。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
  A["Sink 写入失败 / 断连"] --> B["标记该 Sink DEGRADED"]
  B --> C["仅关联 Delivery DEGRADED"]
  C --> D{"desired START 且旧 I/O 安全?"}
  D -->|否| X["保留阻塞与告警；不重建冲突连接"]
  D -->|是| E["按退避重连一个 SinkRuntime"]
  E --> F{"恢复成功?"}
  F -->|否| E
  F -->|是| G["恢复关联 START Delivery"]
  B --> H["其它 Sink 与 Delivery 继续正常"]
```

<p class="figure-caption">图 4-7 目标连接故障范围与恢复</p>

<p class="table-caption">表 4-4 故障及恢复裁决矩阵</p>

| 故障 | 受影响范围 | 必须行为 |
|---|---|---|
| 单个实时实例崩溃 | 该实例负责的 Delivery/Sink | 其它实例保持运行；实时缓存重启为空；不自动转移所有权 |
| 历史进程崩溃 | 仅历史 | JetStream 保留消息，原 durable 继续 |
| NATS 断连 | 本进程订阅 | 标记不可用、按期望状态重订阅 |
| 单目标断连 | 引用该 Sink 的 Delivery | 共用连接监督重建，不影响其它 Sink |
| Main 崩溃 | 本容器管理与两个子进程 | 容器停止整个进程组，禁止孤儿继续写入；重启时恢复本域已提交配置；其它容器不接管 |
| Realtime/Reliable 子进程崩溃 | 对应通道 Delivery | Main 保留已提交版本、标记子进程未收敛，确认旧 PID 终止后按期望状态恢复 |
| 旧 I/O 不明 | 冲突 Sink 资源 | 保留额度和隔离限制 |
| 配置热更失败 | 受影响对象 | 逐对象 APPLY_FAILED；其它独立生效 |
| DLQ 不可用 | 相关历史 Delivery | 不 ACK 原消息，退避并告警 |


# 5. 开发视图

本章遵守总体设计第 5.2 节规定的 Domain / Application / Infrastructure 依赖方向，文件按当前明确职责组织，不为抽象而创建空目录或重复运行时。Sink Service 的共享型号与点表引用由 `core.configuration` 处理；自身 Service、Sink、Delivery 的业务校验和实际安全生效由本模块负责；持久配置事务由 Configuration 独占。系统采用 Main、Realtime、Reliable 三进程，不创建第二套业务状态机或兼容控制接口。

## 5.1 工程目录结构

可靠投递由应用层 reliable_limits 校验拉取预算、确认窗口及重试约束。引擎通过 ReliableIO 和 ReliableOutput 使用源消息、容量、编码、死信及目标写入能力。运行时按目标、源的顺序取得资源，绑定失败逆序清理。监督循环只通过 OwnershipJournal.recover_startup 解除已核实的启动围栏，运行中未决 I/O 不能凭重启自动解封。

监督器拥有进程和 IPC 资源，实时调度与可靠投递的配额、积压及确认分开计量。代次变更后拒绝旧回执。可靠链路按 JetStream 源消息逐条显式 ACK，只有该消息的必需目标全部确认才可确认该消息。失败或未知项保留待投递，不得用后续成功覆盖。投递结果类型由消费该结果的内层定义。

可靠投递的筛选和配额规则与运行进程分离。进程监督、IPC 和代次隔离保留在基础设施层，确认粒度为独立源消息。

下表定义 Sink Service 的生产代码责任目录及文件；实际实现必须与本章组件责任和第 4 章进程任务归属保持一致。

```text
src/sink_service/
├── application/
│   ├── ports/
│   │   ├── __init__.py
│   │   ├── output.py
│   │   └── reliable.py
│   ├── __init__.py
│   ├── business_projection.py
│   ├── delivery_point.py
│   ├── latency_window.py
│   ├── metrics_snapshot.py
│   ├── output_quota.py
│   ├── realtime.py
│   ├── reliable_engine.py
│   └── reliable_limits.py
├── domain/
│   ├── services/
│   │   ├── __init__.py
│   │   └── reliable_policy.py
│   ├── value_objects/
│   │   ├── __init__.py
│   │   ├── delivery_definition.py
│   │   └── outcome.py
│   └── __init__.py
├── infrastructure/
│   ├── adapters/
│   │   ├── inbound/
│   │   │   ├── __init__.py
│   │   │   ├── nats_consumer.py
│   │   │   └── reliable_message.py
│   │   ├── outbound/
│   │   │   ├── __init__.py
│   │   │   ├── gateway.py
│   │   │   ├── kafka_pool.py
│   │   │   ├── kafka_wire.py
│   │   │   └── realtime_adapters.py
│   │   └── __init__.py
│   ├── __init__.py
│   ├── fence_recovery.py
│   ├── ipc.py
│   ├── ownership.py
│   ├── quota_config.py
│   ├── realtime_runtime.py
│   ├── reliable_runtime.py
│   ├── runtime.py
│   ├── runtime_config.py
│   ├── secrets.py
│   ├── service.py
│   └── worker_process.py
├── __init__.py
└── main.py
```

配置解析顺序为：Infrastructure 通过 Configuration gRPC 获取当前类型化 RuntimeConfig 并校验技术字段 → Application 检查 Delivery/Sink/PointTable 完整关联及交付业务规则 → 安全构造单份活动内存配置；不允许由 Domain 直接解析部署路径、gRPC、NATS、访问授权及指标配置。Runtime 只持有技术资源和生命周期接口，策略不重复实现。

Realtime Delivery 的启动、停止、上游注册及 I/O 收敛由 Application 控制，经 Application Port 调用 NATS Adapter 与共享输出池。可靠消息 ACK 由 Application 在业务交付裁决后通过 Adapter 执行；JetStream API、Kafka Builder、Redis Lua、连接池和 IPC 编码保持在 Infrastructure。

## 5.2 分层职责及对应测试

<p class="table-caption">表 5-1 模块职责及对应验证</p>

| 代码位置 | 职责 | 验证重点 |
|---|---|---|
| `domain/services/reliable_policy.py`、`domain/value_objects/` | 可靠投递策略、批次结果及投递定义 | 领域类型与无技术依赖 |
| `infrastructure/runtime_config.py` | Configuration DTO 获取、合法性及全局 Hash 校验 | 缺失、非法对象、未知字段、错误关联和超时 |
| `application/service_policy.py` | 运行配额、Reliable 业务策略 | 边界、非法参数、稳定拒绝语义 |
| `application/config.py` | Sink/Delivery 业务校验、引用一致性 | 完整快照、源过滤、目标能力 |
| `application/config_manager.py` | 活动 DTO/Hash、显式 Reload 的安全切换 | 冲突、失败保留旧配置、不可热切换及进程收敛 |
| `application/delivery_registry.py` | Delivery 生命周期、期望与实际状态 | 状态收敛、DEGRADED 与版本门禁 |
| `application/reliable_engine.py` | Reliable 交付状态机、ACK/重试/DLQ | 原生 I/O 终态、异常、重投、过滤审计 |
| `application/output_pool.py` | 物理目标额度、连接引用及 I/O 所有权 | 取消、动态最小限额、并发安全 |
| `application/worker_coordinator.py` | Worker 收敛、Watchdog、指标调度 | 启停、重启、观测窗口及故障 |
| `infrastructure/runtime_config.py`、`config_schema.py` | 类型化 DTO 与技术参数装配 | Configuration gRPC、NATS、访问授权及指标准入；禁止业务 YAML |
| `infrastructure/adapters/` | 实际传输及网络 I/O | NATS、JetStream、Redis、Modbus、Gateway、Kafka |
| `infrastructure/adapters/inbound/` | JetStream Durable、ACK/NAK 与重投责任证据 | 崩溃恢复依赖真实 Broker 持久化状态，不建立第二份业务配置库 |

## 5.3 静态依赖方向与端口实现

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
  G["gRPC 接入"] --> A["Sink Service Application"]
  A --> D["Sink Service Domain"]
  I["Sink Service Infrastructure"] --> A
  I --> D
  A --> C["Core 共享领域原语"]
  I --> C
  G --> P["contracts/sink_service.proto"]
  I --> E["NATS / Adapter SDK / Configuration gRPC"]
  M["main + assembly"] --> A
  M --> I
```

<p class="figure-caption">图 5-1 模块依赖及外部适配</p>

## 5.4 运行时组件与源码责任映射

Core 提供共享领域原语与工业协议 Client 能力，不提供本模块业务 YAML 读写；Configuration Service 通过正式强类型运行 DTO 负责统一配置装配，Contracts 负责传输消息类型；不得将 Core 的模板类别集合误认为已经包含 `sinks`。Sink Service 不在 Domain 引用 NATS、Protobuf、Redis 或 Kafka。专用接口变更须同步核查 Web Server、CLI、配置装配、测试与生成物；禁止生产环境同时保留两套冲突语义。业务异常向 Adapter 错误、交付状态和 gRPC Status 三个边界分别映射，避免偷换结果。

<p class="table-caption">表 5-2 三进程责任、端口及独立测试映射</p>

| 执行资源及所有者 | 应用/基础设施责任 | 对应完整 TC | 严禁跨越的边界 |
|---|---|---|---|
| Main OS 进程 | DeliveryControl、ConfigSnapshotManager、Common/Sink gRPC Adapter | SINK-TC-03、SINK-TC-04 | 不消费样本、不直接写 Redis/Kafka/Gateway |
| Realtime OS 进程 | RealtimeDelivery、最新值缓存、Redis/Modbus/Gateway Adapter | SINK-TC-01 | 不确认 Reliable 消息、不篡改源时间及质量 |
| Reliable OS 进程 | ReliableDelivery、JetStream Consumer、Kafka Adapter、DLQ | SINK-TC-02 | Kafka 结果不确定时不提前 ACK；不宣称 TDengine 已落库 |
| Main 与 Worker IPC | 代际命令、配置及运行证据 | SINK-TC-03 | 不复活 STOP 任务、旧配置代不覆盖新状态 |
| Observability | 有界事件/指标/Watch 订阅 | SINK-TC-04 | 只读检查不触发真实派发写入 |

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
 UI["CLI / Web UI：静态分配配置"]
 N["NATS Core / JetStream"]
 subgraph A["容器 A / 独立配置域"]
   MA["Main + gRPC"]
   RA["Realtime 子进程"]
   LA["Reliable 子进程"]
   MA <-->|"IPC"| RA
   MA <-->|"IPC"| LA
 end
 subgraph B["容器 B / 独立配置域"]
   MB["Main + gRPC"]
   RB["Realtime 子进程"]
   LB["Reliable 子进程"]
   MB <-->|"IPC"| RB
   MB <-->|"IPC"| LB
 end
 UI --> MA
 UI --> MB
 N --> RA
 N --> LA
 N --> RB
 N --> LB
 RA --> SA["A 分配的 Sink"]
 LA --> SA
 RB --> SB["B 分配的 Sink"]
 LB --> SB
```

<p class="figure-caption">图 6-1 单容器三进程及静态水平扩容部署视图</p>

一个容器对应一个 Sink Service 实例，内部由 Main、Realtime、Reliable 三个进程组成并使用独立事件循环；Configuration 当前全局 config_hash 与业务实际生效全局 config_hash 分别报告，Worker 重启不得提前激活尚未应用的目标版本。

<p class="table-caption">表 6-1 物理部署与故障域</p>

| 对象 | 部署要求 | 故障影响 |
|---|---|---|
| Sink Service 容器 | 一个 Main + 两个子进程；一个 gRPC 端点 | 该实例全部交付；其它容器不受直接影响 |
| Main | 容器 PID 1，持有本容器活动内存配置和 IPC 监督；持久配置由 Configuration 独占 | Main 退出必须停止业务子进程，不允许孤儿进程继续写入 |
| Realtime | 独立事件循环，按当前配置启动 Delivery Tasks | 只影响实时交付，Main 和 Reliable 保持可达 |
| Reliable | 独立事件循环，按当前配置启动 Durable Tasks | 只影响可靠交付；未 ACK 消息保留 |
| 配置域 | 每容器独立一个 `CURRENT` 和唯一配置提交者 Main | 其它配置域不可自动接管 |
| NATS/JetStream | 源过滤、Durable 身份与目标所有权按本地分配 | Broker 不承担静态分配协调 |
| 内部 gRPC | 每容器一个可达 Main 端点 | Main 满载可用性必须实测，不能仅凭进程隔离推定 |

**容器生命周期。** 实时与可靠角色独立排空，停止时共享 19 秒的受控请求窗口，剩余时间用于进程回收。某一角色阻塞不得妨碍另一角色提交正常退出证明。超时、强杀或负回执必须保留相应写入隔离，禁止自动清理未知责任。Main 处理 SIGTERM，向两子进程下发受控停止命令、等待 I/O 收敛、关闭连接与进程，最后退出。容器终止期限必须大于配置的停止宽限；超时被强制杀死不等于业务副作用已经被证明不存在，恢复时按 §8 的不确定结果语义处理。禁止借助多个容器模拟实例内三进程，也不新增容器级集群服务。

## 6.2 部署身份与重建约束

`deployment_id` 与 `service_id` 标识单个容器实例；Main 分配固定子进程角色 `realtime`、`reliable`，角色不代表配置写入权限。`delivery_id` 与物理 Sink 所有权由本实例的正式配置决定，迁移前后 Delivery 业务身份不变，Reliable durable 不得双主消费。

CLI/Web UI 通过 Configuration 管理各容器对应 Service 的配置，涉及冲突资源的跨容器静态分配须由管理端串行执行并检查同一 Delivery、物理 Sink、Modbus 监听端口冲突。迁移时旧实例持久 STOP，确认子进程实际 STOPPED、I/O 安全收敛，再移除旧归属并把相同 Delivery 配置加入新实例，最后新实例 START。任一步不确定，新实例不得抢占；跨域变更不是原子事务，也没有自动故障迁移、集群发现、选主或动态均衡。

首次启动、容器重建和工作进程重启均由 Main 恢复本域最新已提交配置与持久期望状态。各容器仅有受控的本地已验证缓存与运行状态；相同容器内三个进程使用 Main 提供的配置代，不得写入 Repository 管理的业务配置。网络订阅按本实例实际来源尽量缩小范围，相同来源被多个实例消费时可能重复解码，必须在容量报告中如实计算。

# 7. 对外接口与通信契约

**工业协议与 Adapter 边界：**Sink 四类出口为 Redis Client、Modbus TCP Server、Industrial Gateway gRPC Client 及 Kafka Producer。前三类属于实时派发，Kafka 属于可靠交付，实际部署根据 Delivery 策略选择。冻结 Core 最新正式设计 固定的 `pymodbus` 是工业协议 Client 驱动，不能据此认为已提供 Modbus Server；Sink 的 Modbus TCP Server Adapter 固定采用 `pymodbus.server.ModbusTcpServer`（`pymodbus` 3.x Server API），每个监听端点持有独立 `ModbusServerContext`、地址及显式异步生命周期；不得把 Core 的 Client Wrapper 当作 Server。Server 资源由对应 Realtime Worker 创建和关闭；统一事件循环内安全更新寄存器镜像，以独立 Modbus Client 的 FC03/FC04 与写入拒绝工况核验实际协议行为。Gateway Client 的租约、映射和 `UpdateVariables` 按 Gateway 专属契约，不能将其与本地 Modbus Server 混为一个目标。

**Watch 只读订阅：**Sink 至少支持 Common v1_9 `service.status`；强类型首帧为 `GetServiceStatusResponse`，仅在真实状态变化时推送。流缓冲与发送超时必须有界，溢出报告 Gap；无效 Topic/Filter、权限撤销和断流立即回收资源；订阅不得隐式确认消息、改变 Delivery 运行意图或触发 Redis/Modbus/Kafka 新写入。

公共 RPC 采用 Common 统一字段与错误契约；运行配置以 Configuration 类型化 DTO 为准；专用 RPC 使用 `sink_service.proto` 与本章字段规则。

Sink 实现 Common 九项公共 RPC；其专用 Delivery 管理 RPC 及 Redis、Modbus、Gateway、Kafka 数据映射由本章定义。

提供给 EnergyManager 的 Redis 设备状态必须保留设备身份、质量、源时标及配置映射；过期和异常值不得伪装为零值。消息 ACK、工业协议确认与最终 TDengine 持久化具有不同完成语义。


公共九项按 Common 统一契约，Sink 专用四项以 `sink_service.proto` 字段为依据，禁止独立配置控制 gRPC Service 与私有兼容接口。

## 7.1 接口分类与责任

<p class="table-caption">表 7-1 Sink 入站、出站与角色权威</p>

| 类别 | Sink 角色 | 接口数量或操作 | 所有权与副作用 |
|---|---|---|---|
| CommonService | gRPC Server | 九项，包含只读 Watch Streaming | 公共字段、错误/状态、GetConfig/Reload 语义由 Common v1_9 固定 |
| SinkService | gRPC Server | ListDeliveries、GetDelivery、StartDelivery、StopDelivery 四项 Unary | Task 运行控制不修改持久 Configuration |
| ConfigurationService | gRPC Client | GetServiceRuntimeConfig | 返回同一事务的 SinkRuntimeConfig、全局 config_hash |
| Realtime Redis/Modbus/G1 | Client/Server/Client | 最新值与质量时标、Modbus Server、G1 Lease/UpdateVariables | 仅派发数据，不进行现场设备控制 |
| Reliable Kafka/JetStream DLQ | Producer/Consumer | 设备级记录、可靠 ACK/失败恢复 | Kafka 确认与 TDengine 持久化彼此独立 |

## 7.2 专用接口契约

**专用 Proto 正式目标设计：**以下完整 Protobuf 代码规定 SinkService 的四项专用 RPC、请求和响应、字段编号与 Wire 类型，并与本节字段合法域、权限、时序、幂等、错误及副作用表共同构成目标契约。**不得以当前 `src/contracts/sink_service.proto` 的实现状态作为设计依据。**公共消息仅引用正式 Common 的唯一规范；变更设计时须同步核查生成绑定、提供方、全部调用方和测试。

```protobuf
syntax = "proto3";
package windhub.sink.v1;
import "contracts/common.proto";
message ListDeliveriesRequest {
  string channel = 1; uint32 page_size = 2; string page_token = 3;
}
message Delivery {
  string delivery_id = 1; string channel = 2; string sink_id = 3;
  string process_role = 4; string desired_state = 5; string actual_state = 6;
  string revision = 7; string last_error = 8;
  repeated windhub.common.v1.AddressField config = 9;
}
message ListDeliveriesResponse {
  repeated Delivery deliveries = 1; string next_page_token = 2;
}
message GetDeliveryResponse { Delivery delivery = 1; }
service SinkService {
  rpc ListDeliveries(ListDeliveriesRequest) returns (ListDeliveriesResponse);
  rpc GetDelivery(windhub.common.v1.ObjectId) returns (GetDeliveryResponse);
  rpc StartDelivery(windhub.common.v1.OperationRequest) returns (windhub.common.v1.OperationResult);
  rpc StopDelivery(windhub.common.v1.OperationRequest) returns (windhub.common.v1.OperationResult);
}
```


本节定义 `sink_service.proto` 全量字段号、类型及枚举，保留 repeated、optional、oneof 语义；公共九项 RPC 采用 Common 的统一字段契约，不在此复制或变更。

<p class="table-caption">表 7-2 专用 RPC 消息字段与枚举完整基线（RPC、请求）</p>

| RPC | 请求 | 返回 |
|---|---|---|
| `ListDeliveries` | `ListDeliveriesRequest` | `ListDeliveriesResponse` |
| `GetDelivery` | `windhub.common.v1.ObjectId` | `GetDeliveryResponse` |
| `StartDelivery` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` |
| `StopDelivery` | `windhub.common.v1.OperationRequest` | `windhub.common.v1.OperationResult` |

<p class="table-caption">表 7-3 专用 RPC 消息字段与枚举完整基线（消息、字段编号、类型与名称）</p>

| 消息 | 字段编号、类型与名称 |
|---|---|
| `ListDeliveriesRequest` | `1: string channel`；`2: uint32 page_size`；`3: string page_token` |
| `Delivery` | `1: string delivery_id`；`2: string channel`；`3: string sink_id`；`4: string process_role`；`5: string desired_state`；`6: string actual_state`；`7: string revision`；`8: string last_error`；`9: repeated windhub.common.v1.AddressField config` |
| `ListDeliveriesResponse` | `1: repeated Delivery deliveries`；`2: string next_page_token` |
| `GetDeliveryResponse` | `1: Delivery delivery` |

<p class="table-caption">表 7-4 专用 RPC 消息字段与枚举完整基线（枚举、数值映射）</p>

| 枚举 | 数值映射 |
|---|---|
| 无模块专用 Proto enum | 状态字段为 string，不得伪造数值枚举；业务取值及迁移由状态契约规定 |

### 7.2.1 专用结果和副作用

<p class="table-caption">表 7-5 接口字段语义、通信完成和业务结果（对外/对内契约、数据来源和类型）</p>

| 对外/对内契约 | 数据来源和类型 | 成功完成口径 | 错误、副作用和权限 |
|---|---|---|---|
| `ListDeliveries/GetDelivery` | Delivery ID、筛选、分页 | 实际期望/运行状态分别返回 | 查询未授权与对象缺失显式报告，不产生派发副作用 |
| `StartDelivery/StopDelivery` | 当前已生效配置、任务标识 | 在活动配置允许范围内控制实际运行态，不改持久业务配置 | 受理不等于目标 Redis/Modbus/Kafka 已收到数据 |
| NATS `SampleBatch` | 设备 ID、点表、样本时间、质量与 TTL | 传输/JetStream 确认属于源消息边界 | 不能将 ACK 解释成 Storage/TDEngine 的最终写入 |
| Redis 输出 | 当前有效业务点与时间质量 | 独立 Redis 客户端可读回最新值 | 过期、缺测与坏质量不能伪装为 0 或有效 |
| Modbus 输出 | 正式寄存器映射与原生写入结果 | 对应协议确认与读回条件 | Server/Client 角色依真实配置，不把 ACK 当设备控制完成 |
| Kafka 输出 | 版本化设备宽表 JSON、消息身份 | Kafka 交付确认 | 重复、DLQ、消费失败继续由下游真实验证 |

公共九项 RPC 均以正式 Common 为唯一字段规范；第 7.2 节是 SinkService 专有字段的目标设计，业务含义与错误副作用按本节及第 1 章裁决。

### 7.2.2 专用接口完整字段、约束与执行边界

本表逐字段约束第 7.2 节的 SinkService 目标 Proto；公共 `OperationRequest`/`OperationResult`/`ObjectId`/`AddressField` 的字段号和类型只引用正式 Common。受理、运行态与底层 Redis/Modbus/G1/Kafka 交付确认须分别判定。Proto3 无 optional 的标量不能凭默认值判断调用方是否显式赋值。

<p class="table-caption">表 7-6 SinkService 字段、单位、合法域和错误副作用（15 项）</p>

| 消息.字段（编号） | Proto 类型 | 单位 | 合法值与来源 | 失败、副作用与验收 |
|---|---|---|---|---|
| `ListDeliveriesRequest.channel` (1) | `string` | — | 允许空串表示所有授权可见 Delivery，非空必须匹配 realtime/reliable 等已配置运行通道 | INVALID_ARGUMENT/NOT_FOUND/PERMISSION_DENIED 逐类拒绝且不触发 Delivery 消费或停止 |
| `ListDeliveriesRequest.page_size` (2) | `uint32` | 条 | 0 使用受控默认页大小，非零不超过服务容量上限 | INVALID_ARGUMENT/NOT_FOUND/PERMISSION_DENIED 逐类拒绝且不触发 Delivery 消费或停止 |
| `ListDeliveriesRequest.page_token` (3) | `string` | — | 不透明游标，必须绑定过滤条件、调用者和活动快照 | INVALID_ARGUMENT/NOT_FOUND/PERMISSION_DENIED 逐类拒绝且不触发 Delivery 消费或停止 |
| `Delivery.delivery_id` (1) | `string` | — | 非空唯一标识，指向当前 Configuration 的任务 Delivery 与运行实例，不能由客户端任意生成 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `Delivery.channel` (2) | `string` | — | 严格按当前任务模式 realtime/reliable，和 NATS/JetStream 消费策略一致 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `Delivery.sink_id` (3) | `string` | — | 当前任务绑定的 Sink 目标 ID，必须在 Configuration 关联闭包内存在 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `Delivery.process_role` (4) | `string` | — | 真实持有该 Delivery 的 Main/Realtime/Reliable 执行角色；不能把管理入口当 Worker | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `Delivery.desired_state` (5) | `string` | — | 本进程运行期受控期望状态；持久启用权威属于 Configuration task_delivery.enabled | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `Delivery.actual_state` (6) | `string` | — | 真实 Worker 的运行状态，START/STOP 受理与 RUNNING/STOPPED 完成分开 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `Delivery.revision` (7) | `string` | — | Delivery 业务对象的运行/控制并发版本，不能代替全局 config_hash | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `Delivery.last_error` (8) | `string` | — | 最近一次实际消费、协议输出或资源终结异常，允许无错误时空字符串 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `Delivery.config` (9) | `repeated windhub.common.v1.AddressField` | — | 只包含可公开的受控配置键/值，ScalarValue 必须设置 oneof，且不能泄漏 Bearer Token/秘密地址 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `ListDeliveriesResponse.deliveries` (1) | `repeated Delivery` | — | 仅返回授权可见、当前已配置的 Delivery；稳定分页、无虚构历史任务 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `ListDeliveriesResponse.next_page_token` (2) | `string` | — | 空串表示无后续页；非空要与原请求过滤/身份绑定 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |
| `GetDeliveryResponse.delivery` (1) | `Delivery` | — | 必须匹配请求 ObjectId.id 的已存在实体，否则 NOT_FOUND；不得返回默认空消息 | 查询必须来自实际配置和运行状态，不得返回伪造 RUNNING、持久化完成或已停止状态 |

### 7.2.3 共用 SampleBatch v4 输入及四类目标输出

Collector 与 Sink 共同遵守同一份 **SampleBatch v4 / SampleItem 正式传输设计契约**；以下完整字段定义与 Collector 第 7.2.9 节对应，作为双方实现的共同目标，而非现有 `sample_batch.py` 的代码摘录或额外的第二套 Schema。实现可用共享校验器，但设计字段合法性与拒绝规则以正式文档为准；不得引入 v3 兼容通道。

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

<p class="table-caption">表 7-7 Sink 输入 SampleBatch v4 字段、条件和拒绝准则</p>

| 字段 | 类型/单位 | 有效性与映射 | 失败及副作用 |
|---|---|---|---|
| schema_version | Literal[4] | 必须等于 4 | 旧格式拒绝，不隐式转换 |
| batch_id、mode | str、realtime/reliable | 源批次身份，通道与 Subject 一致 | 稳定身份用于可靠重投，不能跨模式 ACK |
| wind_farm_id、collector_id、task_id | str | 与配置的来源和 Delivery 绑定，Subject `wh.rt.batch.{farm}.{collector}.{device}` 或 `wh.hist.batch.{farm}.{collector}.{device}` | 来源越权/错误不派发 |
| device_type、device_id | str | 有效设备/类型/Farm 一致 | 跨设备与无效映射拒绝 |
| point_table_id、device_config_id | `pt_`/`dev_` +64位小写哈希 | 对应当前已生效点表和设备语义身份 | 旧身份整批拒绝 |
| Batch.sample_time、publish_time | UTC datetime | 分别表示逻辑样本时间与发送时间，不相互替代 | 非 UTC/无时区拒绝 |
| samples[] | 非空 tuple，默认 ≤500条、1,048,576B | 点 ID 和样本 ID 在批内分别唯一，各样本时间等于 Batch.sample_time | 重复/错位/超限拒绝 |
| Item.point_id、sample_id | str | 当前业务点与独立源样本身份 | 不得因可靠重投改变样本身份 |
| Item.value、quality | scalar/None；四态小写字符串 | not_collected 时 value 与 raw_payload_hex 均必须为 None，非有限浮点拒绝 | 不把缺测变成 0/GOOD |
| Item.sample_time、source_time、receive_time | UTC datetime 或 None | 三种时间语义分别保留，不能以发布时间冒充源时间 | 下游不具备原生元数据能力时明确损失 |
| Item.max_staleness_ms | int/None，ms | realtime 必须为 1～2^63-1，reliable 必须为 None | 过期实时数据不能作为有效最新值 |
| Item.raw_payload_hex | 小写十六进制或 None | 提供时 1～2048B，长度偶数 | 非法原始字节拒绝 |

<p class="table-caption">表 7-8 Sink 四类输出目标的映射与完成口径</p>

| 目标 | 输入和业务映射 | 成功证据 | 失败、副作用和不可保真字段 |
|---|---|---|---|
| Redis | 当前业务点、值/质量和时标映射 | 独立 Redis Client 可读回所写值/有效状态 | 缺测不能残留为 GOOD；非设备控制完成 |
| Modbus Server | 点表寄存器区域、地址、数据类型及字节序 | 独立工业 Client 能读取有效寄存器 | Modbus 不原生携带全量质量和源时标；明确失效策略，不伪造原字段 |
| Gateway G1 | 测量变量、ScalarValue、合法 Lease 和 PointTable | ClaimTargets/UpdateVariables 明确的对应目标更新结果 | 测量注入不触发 Commander；部分成功和 UNKNOWN 独立报告 |
| Kafka | 正式设备宽表 JSON、来源身份、样本质量和时标 | Kafka Producer 真实交付 ACK | ACK 不代表 Storage 消费或 TDengine 持久化；重试不得改变源样本身份 |

本章只规定源批和目标适配的交付边界，不将 NATS Core 发送完成当作可靠 PubAck，也不将 JetStream ACK 当作最终落库。源数据质量、身份、TTL 校验必须在 Sink 消费边界执行，错误样本不得绕过源批验证。

## 7.3 公共接口实现和错误映射

<p class="table-caption">表 7-9 Sink gRPC 方法、职责与边界</p>

| Service | RPC | 输入/输出契约及业务责任 |
|---|---|---|
| Common | `GetServiceInfo` | `Empty` → 身份、角色及软件/契约版本 |
| Common | `GetServiceStatus` | `Empty` → 运行、依赖、配置 hash 和观测时间 |
| Common | `GetCapabilities` | `Empty` → 实际协议及 RPC 能力 |
| Common | `GetMetrics` | `GetMetricsRequest` → `GetMetricsResponse` |
| Common | `GetEvents` | `GetEventsRequest` → `GetEventsResponse` |
| Common | `Diagnose` | `DiagnoseRequest` → `DiagnoseResponse` |
| Common | `GetConfig` | `Empty` → `GetConfigResponse`；返回 Sink 最后成功生效的类型化运行配置、全局 Hash 和加载时间，不暴露候选配置 |
| Common | `ReloadConfig` | `ReloadConfigRequest` → `ReloadConfigResponse`；安全切换已配置派发目标，失败保持旧配置与实际生效摘要 |
| Common | `Watch` | `WatchRequest` → `stream WatchFrame`；必备 `service.status` 初始快照与变化推送；强类型、授权、Gap、取消及流资源有界，不触发消费或目标写入 |
| Sink | `ListDeliveries` | `ListDeliveriesRequest` → `ListDeliveriesResponse` |
| Sink | `GetDelivery` | `common.ObjectId` → `GetDeliveryResponse` |
| Sink | `StartDelivery` | `common.OperationRequest` → `common.OperationResult` |
| Sink | `StopDelivery` | `common.OperationRequest` → `common.OperationResult` |

**持久配置与运行控制边界：**Configuration 的 `task_delivery.enabled` 是唯一持久化期望状态，由有权限的管理调用方先通过 Configuration.UpdateResources 提交。管理调用方随后显式调用 `Common.ReloadConfig`，由 Sink 安全生效新 DTO/Hash。`StartDelivery/StopDelivery` 只触发活动配置允许的当前运行态启停，不修改 Configuration SQLite、不隐式读取新 DTO，也不修改全局配置 Hash。其参数不允许突破活动 `enabled/effective_enabled` 约束；需要跨进程重启保持 STOP，必须先将 `task_delivery.enabled=false` 提交并 Reload。返回值分别报告已受理与实际 Worker 状态，UNKNOWN/PENDING 不可伪装为 STOPPED/RUNNING。


`common.ScalarValue` 是 oneof；`Sample.value` 有 optional presence。查询状态不能误用数值零表示缺失。启动/停止 Delivery 的 `OperationRequest.id` 必须对应当前 Task；持久期望状态由 Configuration 先提交，实际执行结果独立报告。ReloadConfig 以 Configuration 提供的全局 Hash 判断是否存在全库配置变化；即使变化仅涉及其他 Service，也必须在安全校验后更新本模块记录的全局 Hash，但无关业务资源无需重建。控制和管理接口使用 Bearer 授权，不提供旧配置快照读写或配置发布接口。

**Common 强制校验：** `GetConfig` 只返回最后安全生效的 `SinkRuntimeConfig` 类型化 Any、全局 `config_hash` 和实际加载时刻，不能读取尚未 Reload 的候选值冒充活动配置。`ReloadConfig` 只能由授权客户端发起并串行处理，返回 APPLIED/UNCHANGED/FAILED/RESTART_REQUIRED 四态，失败不修改活动配置、Hash 或在途可靠交付。`Watch` 至少支持单 Topic `service.status`，首帧为强类型 `GetServiceStatusResponse`，变更推送具有从 1 递增的流序号，有界缓冲、Gap、取消与权限撤销处理；订阅不触发采集、Delivery 启停或任何目标写入。`Diagnose` 严格限时只读、分阶段证据，不能通过探测写入 Redis/Modbus/Gateway/Kafka 来声称只读诊断。

## 7.4 关键接口时序

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
 participant CLI
 participant CFG as Configuration
 participant S as Sink Main
 participant W as Delivery Worker
 CLI->>CFG: RestoreDatabase(完整 SQLite 文件)
 CFG-->>CLI: committed global config_hash
 CLI->>S: ReloadConfig
 S->>CFG: GetServiceRuntimeConfig
 CFG-->>S: typed Service/Task/Sink config + hash
 S->>W: validate and safe switch
 W-->>S: actual route and I/O settlement
 S-->>CLI: APPLIED / UNCHANGED / FAILED / RESTART_REQUIRED
```

<p class="figure-caption">图 7-1 Sink 配置提交与 Delivery 实际生效</p>

目标入站共九项 Common RPC（含 Watch Server Streaming）和四项 Sink 专用 Unary RPC，合计十三项。目标接口是否已由生产代码与 Descriptor 实装，由独立测试对照本设计确认；不以源码现状修改已冻结权威契约。


Descriptor、服务注册、授权、参数、超时、错误映射必须覆盖 13 项 RPC；正常/失败/无效/重启路径逐项断言。可靠消息 ACK、DLQ 与 Kafka 实际投递属于 Sink 业务确认，不由 ReloadConfig 响应代替。所有跨模块参数和 PointTable 由 Configuration 当前配置确定。

# 8. 专题技术设计

本章只展开消息校验、派发策略、可靠确认、背压和故障恢复等特有机制，不重复第七章公共/专用 Wire 字段。

本章按**全链路、技术问题、处理机制、故障恢复**展开。进程和资源见第 4 章，配置见第 9 章，Adapter 接口见第 8.10 节，指标算法见第 8.11 节，验收见第 10 章。

## 8.1 数据交付全链路

**G1 接入与 Server/Client 边界。** Sink 的 Modbus TCP Server 只向真实 Modbus Client 提供测量寄存器，不是主动写入 G1 Modbus Server 的客户端。正式 Sink→G1 注入路径使用 Industrial Gateway gRPC Client，先取得 ClaimTargets 租约，再通过 UpdateVariables 写入许可的测量变量。若另行采用 Modbus 主站写入 G1，必须专门设计 Modbus Client Adapter 及权限与验收，不能用两个 Server 相互连接冒充通信。测量注入不触发 Commander 控制事件；DCEMS 对 G1 控制地址的工业写入才进入受控控制链。


```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    C["Collector：采样并发布 Schema 4 源批"]
    NC[("NATS Core")]
    JS[("JetStream")]
    subgraph S["Sink Service：三进程"]
        M["Main：配置 / gRPC / IPC / 指标"]
        RT["Realtime：解码 → 最新值 → 调度"]
        RE["Reliable：解码 → 可靠交付 → 确认"]
        M -. "版本和状态 IPC" .-> RT
        M -. "版本和状态 IPC" .-> RE
    end
    C --> NC
    C --> JS
    NC --> RT
    JS --> RE
    RT --> RA["Realtime Adapter"] --> O1["Redis / Modbus 等目标"]
    RE --> KA["Reliable Adapter"] --> O2["Kafka 等可靠目标"]
    RE -. "ACK / NAK / InProgress" .-> JS
    RE -. "永久错误持久转移" .-> DL[("DLQ")]
```

<p class="figure-caption">图 8-1 批量输入、双通道派发及确认边界</p>

<p class="table-caption">表 8-1 数据交付全链路</p>

| 责任方 | 职责及确认边界 |
|---|---|
| Collector Task | 采集和发布，不配置 Sink Delivery |
| Sink Delivery | 来源选择、测点过滤、输出策略、目标绑定 |
| Realtime | 只保留最新有效值，允许覆盖未写旧值 |
| Reliable | 每条 JetStream 源批独立保留 ACK 责任；目标确认或持久 DLQ 转移后才 ACK |
| Main | 管理配置与 IPC，不经过高频数据批次 |

## 8.2 关键问题与性能瓶颈

<p class="table-caption">表 8-2 链路问题与设计位置</p>

| 环节 | 问题/风险 | 技术设计 |
|---|---|---|
| 批量输入 | 重复解析与逐点构造 CPU；非法批次不能误派发 | §8.3 |
| 路由 | 来源匹配、扇出及并发来源交叉 | §8.4 |
| 实时交付 | 输出慢于采集、缓存容量和成功基准 | §8.5 |
| 可靠交付 | 部分成功、ACK、重投与重复处理 | §8.6 |
| Kafka 输出 | JSON 编码、Builder/Future CPU 成本 | §8.7 |
| 设备写入 | 顺序、显式分区、跨设备并发 | §8.8 |
| 故障恢复 | 历史积压、DLQ、旧 I/O 与配置代 | §8.9 |


## 8.3 批量消息接收与校验

目标源消息采用统一 SampleBatch v4，字段和校验见本设计第 7.2.3 节及 Collector 第 7.2.9 节。默认500点、1 MiB；接收上限由 Service 显式传入 decode，发布上限不得超过 Sink 与 NATS Server 上限。批身份包含固定 device_config_id、场站、Collector、Task、设备、mode、batch_id；统一 sample_time，TTL 位于 Realtime 批次，逐点身份与真实载荷保留。历史批缺应有可读点为契约违反，不进入 Kafka 正常编码。

<p class="table-caption">表 8-3 批量消息接收与校验</p>

| 通道 | Subject | 校验不通过 |
|---|---|---|
| Realtime | `wh.rt.batch.<farm>.<collector>.<device>` | 拒绝并计数，不能进入缓存 |
| Reliable | `wh.hist.batch.<farm>.<collector>.<device>` | 保留源消息责任；明确永久无效须持久 DLQ 证据后 ACK |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["接收源批字节"] --> B["SampleBatch.decode 严格校验"]
    B --> C{"Schema/容量/身份有效？"}
    C -->|否| X["按通道失败规则处理"]
    C -->|是| D["检查 Subject 与来源身份"]
    D --> E{"合法来源且匹配 Delivery？"}
    E -->|身份非法| X
    E -->|合法但未匹配| Y["按通道记录安全跳过"]
    E -->|是| F["进入 Delivery 路由"]
```

<p class="figure-caption">图 8-2 批量输入可信边界</p>

Collector 的一次采样周期、原生回调或主动上送分别形成一次源事件，不跨事件合并。Sink 在来源批次通过 Contracts 严格解码后，将 `SampleItem` 投影为私有 `DeliveryPoint` 供 Redis、Modbus 和 Gateway 实时输出；该对象不提供 NATS 解码或发布入口。Reliable Kafka 热路径直接使用 `SampleBatch + SampleItem`，避免逐点重复创建校验模型。



**补充处理不变量：**

输入采用正式 Contracts 定义的 SampleBatch，严格按 Service 配置限制批大小、设备身份和质量字段。默认500点、1 MiB；接收上限由 Service 显式传入 decode，发布上限不得超过 Sink 与 NATS Server 上限。批身份包含固定 device_config_id、场站、Collector、Task、设备、mode、batch_id；统一 sample_time，TTL 位于 Realtime 批次，逐点身份与真实载荷保留。历史批缺应有可读点为契约违反，不进入 Kafka 正常编码。

<p class="table-caption">表 8-4 现行约束：交付可靠性与并发细节：批量消息接收与校验</p>

| 通道 | Subject | 校验不通过 |
|---|---|---|
| Realtime | `wh.rt.batch.<farm>.<collector>.<device>` | 拒绝并计数，不能进入缓存 |
| Reliable | `wh.hist.batch.<farm>.<collector>.<device>` | 保留源消息责任；明确永久无效须持久 DLQ 证据后 ACK |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["接收源批字节"] --> B["SampleBatch.decode 严格校验"]
    B --> C{"Schema/容量/身份有效？"}
    C -->|否| X["按通道失败规则处理"]
    C -->|是| D["检查 Subject 与来源身份"]
    D --> E{"合法来源且匹配 Delivery？"}
    E -->|身份非法| X
    E -->|合法但未匹配| Y["按通道记录安全跳过"]
    E -->|是| F["进入 Delivery 路由"]
```

<p class="figure-caption">图 8-3 批量输入可信边界</p>

Collector 的一次采样周期、原生回调或主动上送分别形成一次源事件，不跨事件合并。Sink 在来源批次通过 Contracts 严格解码后，将 `SampleItem` 投影为私有 `DeliveryPoint` 供 Redis、Modbus 和 Gateway 实时输出；该对象不提供 NATS 解码或发布入口。Reliable Kafka 热路径直接使用 `SampleBatch + SampleItem`，避免逐点重复创建校验模型。

## 8.4 来源筛选、测点路由与 Delivery 派发

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    B["已验证源批"] --> I["来源索引：风场 / Collector / Device"]
    I --> D1["Delivery A / 测点过滤"]
    I --> D2["Delivery B / 测点过滤"]
    D1 --> S1["Sink A"]
    D2 --> S2["Sink B"]
```

<p class="figure-caption">图 8-4 来源到多 Delivery 的有界派发</p>

<p class="table-caption">表 8-5 来源筛选、测点路由与 Delivery 派发</p>

| 处理 | 约束 |
|---|---|
| 来源选择 | 使用完整 `(wind_farm_id,collector_id,device_id)` 和正式 Subject，不以设备短名代替 |
| 测点选择 | 遍历有效点并匹配 Delivery 规则；不匹配点不算失败 |
| 扇出 | 多 Delivery 可分别以独立 Durable 消费同一 Stream 源批；各自拥有本 Consumer ACK、结果及资源额度，不需要跨 Durable 事务 |
| 并发准入 | 同物理 Kafka 目标设备来源不重叠；同目标共享 SinkRuntime，禁止多 Sink ID 绕过限制 |
| 目标子批 | 按 Adapter 预算拆批；Kafka Reliable 每目标子批最多 500 点，稳定 `sample_id` 不变 |



**补充处理不变量：**

serv_sink、task_delivery、其 collector_id/sink_id/target_id 引用、inst_sink 及 inst_sink_ext_gateway/redis/kafka/modbus、inst_broker、相关 PointTable。历史禁用 Delivery 保持 disabled；不创建 task_sink。

**补充处理不变量：**

task_delivery 指向 Collector、Sink 和 inst_sink。执行前校验执行 Sink 与源 Collector 同 Farm、输出 TargetType 与扩展表一致、Delivery enabled 及 Service/Farm enabled。禁用 Farm/Task 停止新派发任务，但已经受理的可靠消息仍必须安全 ACK/DLQ，不可直接丢弃。

Realtime 按最新值覆盖语义处理，允许在明确窗口内丢弃过期实时值，但必须保留身份/源时间/质量。Redis 目标按配置 Key/TTL/更新规则写入；Gateway1 使用目标隔离变量空间和正确的协议 Server/Client，不允许两个 Modbus Server 当作主动传输双方。Reliable 使用 JetStream→Sink→Kafka 路径；只有 Kafka 成功受理或经正式 DLQ 决策才确认对应 JetStream 消费，不能用 Kafka ACK 声称最终 TDengine 持久化。

同一 DeviceGroup 中允许多个 G1 输出目标各映射不同设备/点。目标 Writer 对未配置的源点执行**显式过滤**，不将其计为目标写入失败；已配置点的类型转换错误、部分失败、RPC 未确认及旧 Lease 未结算仍必须保留失败/UNKNOWN 语义。Gateway gRPC 目标重启或 DNS 地址变化后，在旧目标租约过期且原生写入安全结算的前提下，可以重新建通道并获取新的 Lease；不得盲目重发旧控制或将未知写入改报成功。

**补充处理不变量：**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    B["已验证源批"] --> I["来源索引：风场 / Collector / Device"]
    I --> D1["Delivery A / 测点过滤"]
    I --> D2["Delivery B / 测点过滤"]
    D1 --> S1["Sink A"]
    D2 --> S2["Sink B"]
```

<p class="figure-caption">图 8-5 来源到多 Delivery 的有界派发</p>

<p class="table-caption">表 8-6 现行约束：交付可靠性与并发细节：来源筛选、测点路由与 Delivery 派发</p>

| 处理 | 约束 |
|---|---|
| 来源选择 | 使用完整 `(wind_farm_id,collector_id,device_id)` 和正式 Subject，不以设备短名代替 |
| 测点选择 | 遍历有效点并匹配 Delivery 规则；不匹配点不算失败 |
| 扇出 | 多 Delivery 可分别以独立 Durable 消费同一 Stream 源批；各自拥有本 Consumer ACK、结果及资源额度，不需要跨 Durable 事务 |
| 并发准入 | 同物理 Kafka 目标设备来源不重叠；同目标共享 SinkRuntime，禁止多 Sink ID 绕过限制 |
| 目标子批 | 按 Adapter 预算拆批；Kafka Reliable 每目标子批最多 500 点，稳定 `sample_id` 不变 |

## 8.5 Realtime 最新值缓存与输出调度

每 Delivery 每个 `(device_id,point_id)` 只缓存一份最新有效值，保留采样时间、质量、TTL 与上次**可信写入成功**的基准。相同点新值覆盖未派发旧值；新键超 `max_pending_points` 时拒绝并计数，禁止无界历史队列。时序相等以 `sample_id` 去重，过期或超时钟偏差值不派发。

<p class="table-caption">表 8-7 Realtime 策略</p>

| 策略 | 输出触发 | 写入失败/UNKNOWN |
|---|---|---|
| `periodic` | 周期边界输出有效最新值；允许重复值 | 成功基准不变 |
| `on_change` | 首次有效值、变化阈值或质量变化 | 对最后成功输出值继续比较 |
| `change_with_heartbeat` | 变化触发或保底时间到期且值有效 | 成功保底时间不更新 |

绝对阈值按工程单位；相对阈值以非零 `last_confirmed_value` 绝对值为分母，零值禁用相对阈值；任一阈值满足即触发。质量 `good/bad/uncertain` 原样传递，质量变化本身触发输出。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["新有效样本"] --> B["覆盖最新值缓存"]
    B --> C{"输出策略触发且 TTL 有效？"}
    C -->|否| E["等待事件或周期"]
    C -->|是| F["获取 I/O 所有权并写入"]
    F --> G{"可信确认？"}
    G -->|成功| H["更新确认输出基准"]
    G -->|失败/UNKNOWN| I["基准不变，未终局 I/O 保留所有权"]
```

<p class="figure-caption">图 8-6 最新值派发状态机</p>



**补充处理不变量：**

每 Delivery 每个 `(device_id,point_id)` 只缓存一份最新有效值，保留采样时间、质量、TTL 与上次**可信写入成功**的基准。相同点新值覆盖未派发旧值；新键超 `max_pending_points` 时拒绝并计数，禁止无界历史队列。时序相等以 `sample_id` 去重，过期或超时钟偏差值不派发。

<p class="table-caption">表 8-8 Realtime 策略</p>

| 策略 | 输出触发 | 写入失败/UNKNOWN |
|---|---|---|
| `periodic` | 周期边界输出有效最新值；允许重复值 | 成功基准不变 |
| `on_change` | 首次有效值、变化阈值或质量变化 | 对最后成功输出值继续比较 |
| `change_with_heartbeat` | 变化触发或保底时间到期且值有效 | 成功保底时间不更新 |

绝对阈值按工程单位；相对阈值以非零 `last_confirmed_value` 绝对值为分母，零值禁用相对阈值；任一阈值满足即触发。质量 `good/bad/uncertain` 原样传递，质量变化本身触发输出。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["新有效样本"] --> B["覆盖最新值缓存"]
    B --> C{"输出策略触发且 TTL 有效？"}
    C -->|否| E["等待事件或周期"]
    C -->|是| F["获取 I/O 所有权并写入"]
    F --> G{"可信确认？"}
    G -->|成功| H["更新确认输出基准"]
    G -->|失败/UNKNOWN| I["基准不变，未终局 I/O 保留所有权"]
```

<p class="figure-caption">图 8-7 最新值派发状态机</p>

## 8.6 Reliable 消息确认与重复处理

**独立 Consumer 结算示例：**同一源批在 Durable A 已目标确认、在 Durable B 仍 UNKNOWN 时，A 可以 ACK 而 B 不得 ACK。A 的 ACK 不消除 B 的未决责任；B 的重投不应让 A 重新处理已确认消息。测试按 Durable 分别记录 `ack_sync`、NAK、DLQ、重复处理与 backlog，不以跨 Delivery 的单一 ACK 计数评判结果。

**先校验、再路由、最后结算 ACK：**`SampleBatch.decode` 失败、Subject 与消息身份不符或来源身份伪造等属于非法源消息，不能作为普通“来源不匹配”直接跳过；Reliable 必须将原始消息及错误证据持久写入 DLQ 并取得 PubAck，之后才允许 ACK。已经通过完整身份及 Schema 校验、但与当前权威配置的 Delivery 选择条件均不匹配的合法消息，可以记录过滤原因后 ACK。多个 Delivery 各自拥有独立的 JetStream Durable Consumer 与 ACK 序列。同一源批可以被多个 Durable 分别读取，各自仅在本 Delivery 的全部匹配点成功确认或持久 DLQ 转移后 ACK；其他 Delivery 的失败或 UNKNOWN 不阻止已终局 Durable 的 ACK，也不允许失败 Durable 提前 ACK。不存在跨 Durable 的全局 ACK。未匹配的测点不是目标投递失败。

<p class="table-caption">表 8-9 Reliable 消息确认与重复处理</p>

| 源消息及路由结果 | 源消息 ACK 条件 |
|---|---|
| Schema/Subject/身份非法 | 原始消息及错误证据取得 DLQ 持久确认 |
| 合法来源、零个 Delivery 匹配 | 已记录权威配置代与安全跳过原因 |
| 一个 Delivery 匹配 | 该 Delivery 全部匹配点均确认成功或持久 DLQ 转移 |
| 多个 Delivery 匹配 | 各 Delivery 所属 Durable 独立结算；当前 Durable 的全部匹配点终结即可 ACK，不等待其他 Durable |
| 任一目标 UNKNOWN、未确认、处理中或 DLQ 无确认 | 不 ACK，保留源消息责任 |


### 8.6.1 源批确认与故障分类

**一个 Delivery Durable 中的一条 JetStream 消息是一份独立 ACK 责任**，目标拆批不改变该边界。所有匹配点明确目标成功，或取得逐点持久 DLQ 责任转移证据，才允许 `ack_sync`；`InProgress` 仅续约。

<p class="table-caption">表 8-10 Reliable 源消息确认规则</p>

| 状态 | 处理 | ACK |
|---|---|---|
| 来源合法且未匹配任何 Delivery，配置版本权威明确 | 记录全局配置 Hash、跳过原因并计数 | 可 |
| 全部匹配点目标确认 | 记录 `delivered/settled` | 可 |
| 永久业务拒绝/格式无效 | 持久发布 DLQ | 仅 PubAck 后 |
| 临时失败/限流/目标不可达 | Broker 退避重投，不按次数自动永久转移 | 否 |
| 部分成功、UNKNOWN、取消、STOP | 保护未终局 I/O，续约或暂停消费 | 否 |

### 8.6.2 确认顺序与续约

**连续拉取。** 每个 Reliable Delivery 只使用一个持久 Pull Consumer。一个请求最多拉取 `serv_sink.pull_max_messages` 条消息、`pull_max_bytes` 字节（含 Broker 计量开销），最长等待 `pull_max_wait_ms` 毫秒。默认值依次为 1024、16777216、100。达到任一上限或下一条无法放入时立即处理已有消息，不等待凑满。空批继续长轮询，非空批完成后立即发起下一次请求。字节预算须容纳单条合法源消息及协议开销。拉取时限不含 Kafka 与源确认耗时。

**批内结算。** 每条有效源消息仍对应一条完整设备周期 Record。同设备按拉取顺序提交，跨设备共享现有异步 Producer 和物理配额。按返回索引映射到源消息，成功项并发执行显式 `ack_sync`，禁止累计 ACK。零匹配按已验证的选择器结算，永久非法项须先取得 DLQ PubAck。局部失败不得扩大为整组死信。超时或未确认项不 ACK，按配置退避，暂停新拉取。未决期间为整批未结算项续约。Kafka 确认采用目标 `write_timeout_ms` 独立计时，超时报告 UNKNOWN，原生写仍由原任务持有，安全收敛前不得重发或切换。重投可能产生重复或迟到记录，按稳定身份对账。

**有界积压。** 历史流使用 File、Limits、DiscardOld 和有限的 MaxBytes、MaxAge。超过容量或期限允许淘汰尚未交付的历史，保留窗口之外不保证恢复。监测容量与消费位置越界风险，不能把已淘汰消息计为成功。死信流仍为 DiscardNew。Sink 不另建积压队列，不修改流配置。升级时先停消费，核实历史保留窗口并迁移流策略，原 Durable 仅原位调整 MaxAckPending，保留游标。历史限速按源消息数在批次间折算，允许一个批次的突发。标准种子取每秒 900 条，现场按实际输入与追赶余量设置，禁止用该参数代替吞吐实测。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant J as JetStream
    participant D as Reliable Delivery
    participant A as Adapter
    participant Q as DLQ
    J->>D: 源批
    D->>A: 按子批写入
    opt 持续 I/O
        D->>J: InProgress 续约
    end
    alt 所有目标结果已确认
        A-->>D: DELIVERED / SETTLED
        D->>J: ack_sync
    else 明确永久错误
        A-->>D: PERMANENT
        D->>Q: 发布稳定 dead_letter_id
        Q-->>D: 持久 PubAck
        D->>J: 整批满足条件后 ack_sync
    else 临时失败或未知
        A-->>D: TRANSIENT / UNKNOWN
        D->>D: 保留所有权
        D->>J: 终局后安全重投或继续续约
    end
```

<p class="figure-caption">图 8-8 目标确认到源批 ACK</p>

### 8.6.3 下游重复处理契约

<p class="table-caption">表 8-11 Reliable 消息确认与重复处理：下游重复处理契约</p>

| 策略 | 准入 |
|---|---|
| `require_dedup` | 需要可验证的跨重启持久身份和下游幂等契约；目标 Kafka JSON v3 不含 delivery_id，未建立可靠跨重启去重证明前该模式不能宣称支持 |
| `allow_at_least_once` | 下游明确接受重复写入 |

目标还必须能明确确认交付。Kafka Producer 会话幂等不等于跨 Broker exactly-once；ACK 丢失或进程崩溃时允许重投。重放消息头不构成交付归属的可信证据；消息仅按已校验的配置来源筛选，不能因为消息头指定了其他 Delivery 就直接 ACK。



**补充处理不变量：**

必须保证受理可靠消息的终态可观察，不因 Config Restore/Reload/容器 SIGTERM 丢弃尚需 ACK/DLQ 的责任。Sink Gateway 输出任务和工业源 Task 变量空间隔离，避免输出回环到 Collector。

**补充处理不变量：**

**独立 Consumer 结算示例：**同一源批在 Durable A 已目标确认、在 Durable B 仍 UNKNOWN 时，A 可以 ACK 而 B 不得 ACK。A 的 ACK 不消除 B 的未决责任；B 的重投不应让 A 重新处理已确认消息。测试按 Durable 分别记录 `ack_sync`、NAK、DLQ、重复处理与 backlog，不以跨 Delivery 的单一 ACK 计数评判结果。

**先校验、再路由、最后结算 ACK：**`SampleBatch.decode` 失败、Subject 与消息身份不符或来源身份伪造等属于非法源消息，不能作为普通“来源不匹配”直接跳过；Reliable 必须将原始消息及错误证据持久写入 DLQ 并取得 PubAck，之后才允许 ACK。已经通过完整身份及 Schema 校验、但与当前权威配置的 Delivery 选择条件均不匹配的合法消息，可以记录过滤原因后 ACK。多个 Delivery 各自拥有独立的 JetStream Durable Consumer 与 ACK 序列。同一源批可以被多个 Durable 分别读取，各自仅在本 Delivery 的全部匹配点成功确认或持久 DLQ 转移后 ACK；其他 Delivery 的失败或 UNKNOWN 不阻止已终局 Durable 的 ACK，也不允许失败 Durable 提前 ACK。不存在跨 Durable 的全局 ACK。未匹配的测点不是目标投递失败。

<p class="table-caption">表 8-12 现行约束：交付可靠性与并发细节：Reliable 消息确认与重复处理</p>

| 源消息及路由结果 | 源消息 ACK 条件 |
|---|---|
| Schema/Subject/身份非法 | 原始消息及错误证据取得 DLQ 持久确认 |
| 合法来源、零个 Delivery 匹配 | 已记录权威当前有效任务配置与安全跳过原因 |
| 一个 Delivery 匹配 | 该 Delivery 全部匹配点均确认成功或持久 DLQ 转移 |
| 多个 Delivery 匹配 | 各 Delivery 所属 Durable 独立结算；当前 Durable 的全部匹配点终结即可 ACK，不等待其他 Durable |
| 任一目标 UNKNOWN、未确认、处理中或 DLQ 无确认 | 不 ACK，保留源消息责任 |

**补充处理不变量：**

**一个 Delivery Durable 中的一条 JetStream 消息是一份独立 ACK 责任**，目标拆批不改变该边界。所有匹配点明确目标成功，或取得逐点持久 DLQ 责任转移证据，才允许 `ack_sync`；`InProgress` 仅续约。

<p class="table-caption">表 8-13 Reliable 源消息确认规则</p>

| 状态 | 处理 | ACK |
|---|---|---|
| 来源合法、可证明未被任何已接受的可靠 Delivery 受理 | 记录当前 Task 规则与跳过原因 | 可；否则必须保留或可靠转移责任 |
| 全部匹配点目标确认 | 记录 `delivered/settled` | 可 |
| 永久业务拒绝/格式无效 | 持久发布 DLQ | 仅 PubAck 后 |
| 临时失败/限流/目标不可达 | Broker 退避重投，不按次数自动永久转移 | 否 |
| 部分成功、UNKNOWN、取消、STOP | 保护未终局 I/O，续约或暂停消费 | 否 |

**补充处理不变量：**

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant J as JetStream
    participant D as Reliable Delivery
    participant A as Adapter
    participant Q as DLQ
    J->>D: 源批
    D->>A: 按子批写入
    opt 持续 I/O
        D->>J: InProgress 续约
    end
    alt 所有目标结果已确认
        A-->>D: DELIVERED / SETTLED
        D->>J: ack_sync
    else 明确永久错误
        A-->>D: PERMANENT
        D->>Q: 发布稳定 dead_letter_id
        Q-->>D: 持久 PubAck
        D->>J: 整批满足条件后 ack_sync
    else 临时失败或未知
        A-->>D: TRANSIENT / UNKNOWN
        D->>D: 保留所有权
        D->>J: 终局后安全重投或继续续约
    end
```

<p class="figure-caption">图 8-9 目标确认到源批 ACK</p>

**补充处理不变量：**

<p class="table-caption">表 8-14 现行约束：交付可靠性与并发细节：下游重复处理契约</p>

| 策略 | 准入 |
|---|---|
| `require_dedup` | 需要可验证的跨重启持久身份和下游幂等契约；目标 Kafka Record 不携带 delivery_id，未建立可靠跨重启去重证明前该模式不能宣称支持 |
| `allow_at_least_once` | 下游明确接受重复写入 |

目标还必须能明确确认交付。Kafka Producer 会话幂等不等于跨 Broker exactly-once；ACK 丢失或进程崩溃时允许重投。重放消息头不构成交付归属的可信证据；消息仅按已校验的配置来源筛选，不能因为消息头指定了其他 Delivery 就直接 ACK。

## 8.7 Kafka 高吞吐批量交付

目标 Kafka JSON v3 见 本章 §8.10.1.6 的 Kafka JSON v3 契约，一设备同步采样事件、一等级、一条完整 Record。解析 device_config_id + device_id 固定历史闭包，按 Delivery 做 RAW/PROTOCOL/BUSINESS 处理并保持源点及质量；合法非空源值缺真实 RAW 或批准业务闭包时不作正常目标确认；永久无效按持久 DLQ 证据规则结算，暂不可用则重试。删除逐点 Kafka 编码。

### 8.7.1 设备批编码

一次编码完整设备，统一采样时间；源点 value/quality 二元组，未采集 NULL/0，不拆部分行。检查 Record 大小及 producer/broker/topic/consumer 上限，超限拒绝。实时 TTL 与其他目标遵守各自契约。

### 8.7.2 Kafka Builder 与 Future 索引

同 Producer、Topic、Partition 有界合并完整 Record，保留 Key/bytes；非空 Builder 容纳不了下一 Record 时提交后重试该 Record，空 Builder 仍装不下则拒绝。原始请求及局部索引、Future 与源 JetStream ACK 独立结算；真实 broker ACK 才确认。设备 stripe 持有到真实终局；取消/超时/STOP/Reload 不提前释放未结束 I/O。acks=all、enable_idempotence=true；不承诺跨系统 exactly-once。Key 为场站:设备，同 Topic 分区算法/数稳定，不同设备并行。记录 points、device records、builder、broker confirms，单实例 30×500×10 为目标。



**补充处理不变量：**

历史 Kafka 记录遵循正式 Sink/Storage 数据契约，一设备同步采样事件、一等级、一条完整 Record。解析 device_config_id + device_id 固定的采样时设备/点映射结构身份，按 Delivery 做 RAW/PROTOCOL/BUSINESS 处理并保持源点及质量；合法非空源值缺真实 RAW 或批准业务闭包时不作正常目标确认；永久无效按持久 DLQ 证据规则结算，暂不可用则重试。删除逐点 Kafka 编码。

**补充处理不变量：**

一次编码完整设备，统一采样时间；源点 value/quality 二元组，未采集 NULL/0，不拆部分行。检查 Record 大小及 producer/broker/topic/consumer 上限，超限拒绝。实时 TTL 与其他目标遵守各自契约。

**补充处理不变量：**

同 Producer、Topic、Partition 有界合并完整 Record，保留 Key/bytes；非空 Builder 容纳不了下一 Record 时提交后重试该 Record，空 Builder 仍装不下则拒绝。原始请求及局部索引、Future 与源 JetStream ACK 独立结算；真实 broker ACK 才确认。设备 stripe 持有到真实终局；取消/超时/STOP/Reload 不提前释放未结束 I/O。acks=all、enable_idempotence=true；不承诺跨系统 exactly-once。Key 为场站:设备，同 Topic 分区算法/数稳定，不同设备并行。记录 points、device records、builder、broker confirms，以 30 台×500 点×10 Hz 作为业务负载探索工况，记录实际吞吐、积压和资源瓶颈；单实例是否达到该工况须由实测裁决，不预先宣称目标已达成。

## 8.8 设备顺序与有界写入并发

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A["设备 A / 可靠订阅 A"] --> Q["共享物理目标与全局额度"]
    B["设备 B / 可靠订阅 B"] --> Q
    C["设备 C / 可靠订阅 C"] --> Q
    Q --> L1["设备 A、B 各自有序锁"]
    Q --> L2["设备 C 有序锁"]
    L1 --> P1["目标分区 1 就绪批次合并"]
    L2 --> P2["目标分区 2 就绪批次合并"]
    P1 --> K["共享 Kafka Producer"]
    P2 --> K
```

<p class="figure-caption">图 8-10 单设备有序与跨设备并发</p>

<p class="table-caption">表 8-15 设备顺序与有界写入并发</p>

| 技术边界 | 规则 |
|---|---|
| 设备 Durable | 显式单设备来源使用精确 Subject；多设备或未限定设备的 Delivery 使用范围 Subject 再过滤；`max_ack_pending=pull_max_messages`；仅一个拉取批次在途，按源消息独立确认 |
| 不同设备 | 并发受第 4 章资源预算、模板 `supports_concurrent_write/max_safe_inflight` 限制；同分区可合并就绪请求，不同分区可独立提交 |
| 来源交叉 | 同物理目标同设备重叠拒绝，不能以新 Sink ID 绕过共享额度 |
| 设备 Key | UTF-8 `wind_farm_id:device_id`；128 stripe 锁保证同设备写入及确认顺序 |
| Topic 分区 | 缓存命中显式指定；失效时用 `_wait_on_metadata` 有界解析并使用 Producer 分区算法；不明则 fail-closed |
| 未决 I/O | 取消、超时、STOP/Reload 不提前释放锁和 Future 所有权 |

不承诺跨设备全局顺序，不创建多 Reliable 进程，也不自动把多设备 Delivery 拆成多个 Task。



**补充处理不变量：**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    A["设备 A / 可靠订阅 A"] --> Q["共享物理目标与全局额度"]
    B["设备 B / 可靠订阅 B"] --> Q
    C["设备 C / 可靠订阅 C"] --> Q
    Q --> L1["设备 A、B 各自有序锁"]
    Q --> L2["设备 C 有序锁"]
    L1 --> P1["目标分区 1 就绪批次合并"]
    L2 --> P2["目标分区 2 就绪批次合并"]
    P1 --> K["共享 Kafka Producer"]
    P2 --> K
```

<p class="figure-caption">图 8-11 单设备有序与跨设备并发</p>

<p class="table-caption">表 8-16 现行约束：交付可靠性与并发细节：设备顺序与有界写入并发</p>

| 技术边界 | 规则 |
|---|---|
| 设备 Durable | 显式单设备来源使用精确 Subject；多设备或未限定设备的 Delivery 使用范围 Subject 再过滤；`max_ack_pending=pull_max_messages`；仅一个拉取批次在途，按源消息独立确认 |
| 不同设备 | 并发受第 4 章资源预算、模板 `supports_concurrent_write/max_safe_inflight` 限制；同分区可合并就绪请求，不同分区可独立提交 |
| 来源交叉 | 同物理目标同设备重叠拒绝，不能以新 Sink ID 绕过共享额度 |
| 设备 Key | UTF-8 `wind_farm_id:device_id`；128 stripe 锁保证同设备写入及确认顺序 |
| Topic 分区 | 缓存命中显式指定；失效时用 `_wait_on_metadata` 有界解析并使用 Producer 分区算法；不明则 fail-closed |
| 未决 I/O | 取消、超时、STOP/Reload 不提前释放锁和 Future 所有权 |

不承诺跨设备全局顺序，不创建多 Reliable 进程，也不自动把多设备 Delivery 拆成多个 Task。

## 8.9 交付故障、历史补发及配置切换

### 8.9.1 失败恢复与积压调度

<p class="table-caption">表 8-17 交付故障、历史补发及配置切换：失败恢复与积压调度</p>

| 状况 | 行为 |
|---|---|
| 一个目标故障 | 相关 Sink/Delivery DEGRADED，其他目标继续 |
| 临时故障恢复 | 有界重连、Broker 待确认消息继续交付 |
| Realtime 与可靠补发共载 | 实时链路独立运行，Reliable 按同一 Durable 顺序拉取，不越过积压抢读新消息；跨进程共享目标须验证物理额度 |
| 长期 backlog | 按每 Delivery `replay_max_inflight/replay_max_rate_per_second` 限制，记录积压年龄与饥饿告警 |
| UNKNOWN 写入 | 旧底层 I/O 安全结束或可信隔离前不重试冲突写入 |

### 8.9.2 DLQ 容量与外部重放

DLQ 持久记录 `dead_letter_id`、来源 Stream/Consumer/sequence、`batch_id/sample_id`、Delivery、配置代、可复原 payload、错误分类和时间。按 `max_bytes`、保留期及 `DiscardNew` 管理；容量不足或 PubAck 不确定**不能 ACK 原消息**，源 Stream 亦满时须告警。只允许授权外部工具去重后重放，不允许 Sink 自动循环重放永久错误。

**容量与保留期契约：** `nats.dlq_max_bytes`（byte）和 `nats.dlq_max_age_seconds`（s）分别是 DLQ Stream 的**实际容量上限和最长保留时间**，不是允许 Broker 设置更大值的最低要求。正式 prod-a 配置为 1073741824 byte（1 GiB）及 2592000 s（30 天）；运行时绑定前读取 JetStream StreamInfo，要求文件存储、`Limits` 保留策略、`DiscardNew`，并且实际 `MaxBytes`、`MaxAge` **与活动配置严格一致**，否则拒绝启动，不自动修改或重建 Stream。修改这两项配置必须先由授权运维更新 Broker Stream 配置，再激活匹配的 Sink 配置并核对实际值。DLQ 超过 90% `MaxBytes` 时告警，容量耗尽后拒绝新死信，保留源消息未确认责任；源 History Stream 也须有独立的有限容量和保留期限。`MaxAge` 到期会删除死信，长期审计需在到期前外部归档。JetStream Stream 限额不能代替主机/容器磁盘剩余空间告警。

### 8.9.3 Durable 过滤及配置代切换

按 Source Subject、来源身份和配置代双重校验。绑定前核对现存 Durable 的过滤 Subject、ACK 策略、ACK 等待时限、最大投递次数和在途额度，不一致即拒绝绑定。改变精确设备 Durable 前停止旧消费、核查积压及在途 I/O、再创建独立新 Durable；不得直接覆盖旧过滤器或删除积压。STOP/Reload、IPC 失联不使未终局 I/O 自动变为安全失败；配置提交/运行代见第 9 章，子进程崩溃与进程回收见 §2.4。

**可靠性边界：** JetStream ACK、Kafka Broker ACK、DLQ PubAck、Modbus 寄存器镜像更新是不同确认层次；至少一次传递可能重复，不保证恢复 Broker 已过期/删除的数据。


## 8.10 Sink Adapter 能力与输出映射

### 8.10.1 四类 Adapter 的确认、并发及幂等契约

**Gateway 输出实施契约**：Gateway RPC 地址及目标身份来自 `RuntimeSinkTarget` 与其正式 `inst_sink_ext_gateway` 字段；Bearer Secret 由受控部署环境提供而非持久业务 DTO。环境变量提供受控 Gateway 访问令牌；仅可使用具备 Gateway `inject` 权限的 应用令牌身份，禁止明文回退。`inst_sink_ext_gateway` 正式字段包含 `write_timeout_ms/lease_ms/max_batch_size`。Realtime Delivery 经 `RuntimeDeliveryTask.delivery_parameters` 投影出的正式 `task_delivery.target_mappings` 数组逐项声明 `source_device_id/source_point_id/variable_id`，校验来源、目标唯一性和最大批量。一个 Sink 的多个 Delivery 共享 Gateway 租约，RPC 成功边界仅为逐变量成功应答，不等于工业 Client 已读取；未知或断连不盲重发。

**Gateway 输出 Schema 冻结约束**：正式 `RuntimeSinkTarget.target_type` 选择 gateway；目标地址、gateway_id 与 RPC 超时由 Configuration DTO 正式字段给出，可信调用主体由部署令牌提供；正式 `inst_sink_ext_gateway` 声明 `gateway_id`、租约 TTL、批量大小及写入超时；`task_delivery.target_mappings` 声明合法点映射；运行时 owner 和在途额度依安全策略装配，不新增持久化字段。配置身份、Service/Task/Target/PointTable 引用按冻结最新版总体逻辑架构设计 与 Configuration 最新正式设计 的正式 DTO；`gateway_id` 与 `variable_id` 是目标标识，不是来源 `device_id` 的别名。一次源点可映射到多个不同目标，目标二元组在相同 Delivery 版本内不得重复；同一目标不同 Delivery 同时更新必须经 Gateway 租约仲裁。有效租约的取得、续约、释放和失效是 Adapter 的义务；结果不确定时保留在途和隔离，不回退到无租约写入。现行 Gateway `UpdateVariables` 只接收 `gateway_id, values[], lease_token`，不得伪造它存储 `sample_time/quality/sample_id`。四类目标的需求与配置准入同时生效，不实现新可靠通道策略。



<p class="table-caption">表 8-18 首版 Sink Adapter 能力矩阵</p>

| 目标 | 协议角色 | Realtime | Reliable | 确认边界 | 并发及幂等要求 |
|---|---|---|---|---|---|
| Redis | Client | 支持 | 不支持 | Redis 服务端成功响应，不等于磁盘持久化 | 同一 Key 防旧值覆盖；明确连接池及在途额度 |
| Modbus TCP Server | Server | 支持 | 不支持 | 本地寄存器映射更新成功；不代表外部主站已读取 | 独占监听地址、并发变量更新须原子且排序；默认同一映射串行 |
| Industrial Gateway | gRPC Client | 支持 | 不支持 | `ClaimTargets` 有效租约下 `UpdateVariables` 的逐项成功结果，不代表协议 Client 已读取 | 按 Gateway 分组、租约生命周期受控、失败/未知逐项归属；数据注入不得触发 Commander |
| Kafka | Producer | 不支持 | 支持 | 所需 ACK 策略下 Broker 确认；不代表 Consumer 处理成功 | `enable_idempotence=true`、`acks=all`；同设备稳定 Key；跨系统重复按业务策略处理 |

支持的目标为四类；TDengine、其他 gRPC 目标、MQTT 与 IEC 104 不在支持范围内。目标类型与通道在Configuration RuntimeConfig 装配及显式 Reload 阶段严格校验，禁止 Kafka→Realtime、Redis/Modbus/Gateway→Reliable。Adapter 返回 `CONFIRMED/FAILED/UNCERTAIN` 与底层 I/O 收敛状态，不能把超时当成明确失败。Kafka 作为大数据平台接入出口，只承担 Producer，不在 Sink 中增加 Kafka Consumer 或数据分析；Sink 只在 BUSINESS 等级完成本章规定的比例、偏移与标准单位换算；PROTOCOL 保留解码后的来源标量，不能将其误归为禁止的数据清洗。

**并发能力契约**：每个 Delivery 默认仅允许一个在途操作；共享 Sink 可以允许不同 Delivery 并发，但须满足 Adapter 的 `supports_concurrent_write`、`max_safe_inflight`、Sink 配置上限、进程上限和目标顺序约束的交集。未声明安全并发的 Adapter 上限固定为 1。跨进程共享目标资源时，不能把两个进程的本地计数误认为全局协调；需要独立连接/端口/客户端配额或明示无法提供严格隔离的部署限制。

**输出批次契约**：上游 NATS 使用同步设备级 SampleBatch。Reliable Kafka 保留源设备采样事件边界，一设备/时刻/等级一条完整 Record，禁止按点数或字节拆分同一历史行；缺省未采集点填 NULL/0。Realtime Redis/Modbus/Gateway 仍按各自 Delivery 最新值、TTL、地址映射及确认规则组织调度批，不能将实时合并缓存冒充历史完整采样事件。所有目标记录真实 I/O 和确认次数，Kafka 见 本章 §8.10.1.6 的 Kafka JSON v3 契约。

**重复策略**：Kafka Reliable 按 `inst_sink_ext_kafka.business_duplicate_policy` 验证；`require_dedup` 必须提供可核验的去重方，`allow_at_least_once` 明确不承诺去重。Redis、Modbus TCP Server 与 Gateway 首版正式目标配置均须 `reliable: false`，Kafka 首版模板须 `realtime: false`；违反通道矩阵的候选配置直接拒绝。Modbus 业务成功边界只到内存镜像。

#### 8.10.1.1 四类输出的可编码映射契约

目标可靠 Kafka 输出采用设备级 JSON v3，通过固定 device_config_id 解析历史点表，先转换等级再完整批次编码。

1. **Redis**：业务 Key 由 `namespace:wind_farm_id:collector_id:device_id:point_id` 组成，禁止使用 `sample_id` 作为 Key 的一部分。Value 为 UTF-8 JSON 对象，固定包含 `sample_id`、`value`、`quality`、`sample_time`、`publish_time`、`collector_id`、`device_id`、`point_id`、`wind_farm_id`；时间统一为 UTC ISO 8601，数值与布尔使用原始 JSON 类型，`null` 不改写为数字零。单个 Adapter 批次的成功要求所有属于该批的 Key 更新均获得可信确认；部分成功不得宣称整批已成功，已成功测点的确认按具体操作记录。
2. **Kafka**：目标 Topic 由Configuration 正式配置，Key 为 wind_farm_id:device_id，Value 为 本章 §8.10.1.6 的 Kafka JSON v3 契约 完整设备级 JSON v3；真实 broker 确认与源 ACK 分离。
3. **Modbus TCP Server**：同一 `unit_id` 的点映射按 `(wind_farm_id, collector_id, device_id, point_id)` 字典序固定排序，序号从 0 开始。第 $i$ 个点的浮点值起始 Holding Register 为 `register_start` 加 $2i$，质量寄存器为 `quality_register_start` 加 $i$。寄存器地址为零基偏移，编码固定为 IEEE-754 binary32，高字在前且每字节高字节在前。质量码 `good=0`、`bad=1`、`uncertain=2`。每个配置代内映射固定；映射变更需先完成旧版本的安全切换。对 `null` 或不可编码为有限 `float32` 的值，拒绝该点更新并记录明确错误，不将其改写为 0；不影响同批其他有效点的编码结果。读取端必须通过同一版本的点位映射清单解释寄存器，不能仅凭点值自行恢复身份。
4. **Industrial Gateway**：按 `gateway_id` 批量调用 `ClaimTargets` 和 `UpdateVariables`，仅在有效租约和逐项结果 `success` 下确认对应点；请求级超时视为 UNKNOWN。Gateway 的变量 ID 与共享点表精确映射，不重复生成设备/点表定义；该 RPC 只更新 Gateway 变量存储，绝不提交 Commander。源批时间、质量、`sample_id` 不属于正式 Gateway UpdateVariables Wire 字段，不得宣称 Gateway 原样持久保存这些元数据。
5. **批次与计数**：一个调度批次可以拆成多个网络 I/O 操作；`failed_total` 按真实明确失败 I/O 尝试计数。`delivered_total` 按获得明确成功确认的逻辑样本交付计数，同批 500 条样本均已确认时增量为 500，而不是 1；仅当各样本明确完成时分别计入。批次大小、样本数和 I/O 尝试数须分别在测试中核验，不互相代替。

配置准入还须检查 Redis Key 命名空间合法性、Kafka Topic 非空、Modbus 映射区域与编码支持范围。含有非 `float32` 类型或 `null` 的 Modbus 来源不应被伪装为一次成功写入；确需写入此类数据时必须先确定新编码规则并变更设计，本版不隐含支持。

#### 8.10.1.2 批量 Adapter 写入预算

<p class="table-caption">表 8-19 四类 Adapter 的确认、并发及幂等契约：批量 Adapter 写入预算</p>

| Adapter | 批量要求 | 可信完成条件 |
|---|---|---|
| Redis | 尽量一次 Lua EVAL 处理同一目标最多 500 点；超限按配置和协议限制拆批 | Lua 应答中逐项明确确认；CAS 冲突/过期不得计为新成功 |
| Kafka | Producer 异步聚合多个测点，使用批次化发送能力与有界在途；不假定“500 点”是单个 Kafka Record | Broker ACK 对应消息后才确认；端到端业务去重仍依赖下游或策略声明 |
| Modbus TCP Server | 一次原子刷新本次有效点与质量的寄存器镜像，不制造 500 次外部主动网络写 | 本地镜像刷新完成；不将工业客户端读取等同于确认 |
| Industrial Gateway | 同 Gateway 聚合目标变量，遵守逐次 RPC 大小、租约和在途限制 | UpdateVariables 逐项成功且租约有效；UNKNOWN 不计入成功 |

跨目标分发、按 Sink 拆批以及部分成功必须保留逐测点身份和质量。不同 Sink 协议的“成功”语义不能混为一个统一的网络 ACK；Reliable 准入继续执行第 8.6 节的可靠结果与重复策略约束。以上是实现目标，需由相应 Adapter 的真实协议测试证明。

#### 8.10.1.3 Kafka 设备级并发写入契约

Adapter 的并发声明必须同时覆盖 Producer 对象复用、设备 Key 到固定分区、异步回调、错误归属和取消后 I/O 所有权。一个设备同一时刻只有一个未收敛逻辑写入；不同设备允许在共享 SinkRuntime 的额度内并行。多个 Delivery 引用同一 Sink ID 不得创建互不受控的 Producer 实例。

每个真实 Producer 发送任务必须向所属 Delivery 返回能够归属到原 `batch_id`、`sample_id` 的明确结果；确认结果不确定不能更新 `delivered_total` 或 JetStream ACK。禁止因批量 Kafka API 发起成功而把全部样本记为目标确认；Broker ACK 和下游业务去重是两个不同确认边界。

#### 8.10.1.4 Kafka Reliable 批量 Adapter 接口与结果映射

本节只规定 Adapter 接口和返回结构；编码、Builder、分区与并发算法以 **§8.7** 为唯一正文。

<p class="table-caption">表 8-20 Kafka Reliable 接口契约</p>

| 接口/字段 | 必须遵守的规则 |
|---|---|
| `write_encoded_batch(payloads,key,stripe)` | 接收已编码子批，保持测点原始顺序 |
| `write_batch(samples)` | 保留点对象接口，不改变其他 Adapter |
| `BatchOutcome.delivered/settled` | 只使用原始零基点索引；可信确认后才标记成功 |
| `successful_latency_weights` | 同一成功 Builder 的确认延迟按各请求实际成功点数分别赋权，全部请求的权重之和等于该 Builder 确认点数，参见 §8.11.3.2 |
| `successful_attempts/failed_attempts` | 每物理 Builder 尝试只归属首个源片段一次；单 Delivery 可能有确认测点但无独立物理尝试，服务级汇总不得重复计数 |
| STOP/Reload/异常 | 不遗弃已提交 Future，不提前释放 I/O 所有权 |

目标 Broker ACK 不等于 JetStream 源批 ACK；源批确认规则见 §8.6。

#### 8.10.1.5 三级转换和对外数据包格式

**唯一权威**：目标 Collector→Sink NATS v4、Sink→Kafka 设备级 JSON v3 以 Collector、Sink、Storage 的正式消息 Schema 及各模块第七章 为准，冻结 Storage 设计的正式宽表契约决定目标格式（最终以该模块冻结版本核验）。

每个 Delivery 的 `RuntimeDeliveryTask.data_level` **必须显式配置**，仅允许 `raw`、`protocol`、`business`，不得默认 `business` 或把旧 `engineering` 静默重命名为 `protocol`。

<p class="table-caption">表 8-21 三级转换和对外数据包格式</p>

| 等级 | 数据语义 | 依赖条件 | 输出身份 |
|---|---|---|---|
| RAW | 协议解码之前取得的原始帧/字节载荷，非已解码数值 | Driver 必须提供经来源和长度核实的原始载荷及其受控编码，现阶段不具备 | 源设备/帧或点定位；业务点和标准单位无值 |
| PROTOCOL | Driver 完成协议字节序、数据类型等解码后的标量；尚未应用 PointTable scale/offset、工程或标准单位换算 | 目标同步 SampleBatch 来源身份与标量验证 | 源 `point_id`，`business_point_id=null`，`unit=null` |
| BUSINESS | PROTOCOL 经历史 PointTable scale/offset、BusinessPoint 映射及 Units 标准换算的结果 | 必须有 `point_table_id` 对应的不可变完整依赖闭包；无法验证时不交付 | 同时保留来源 `point_id` 与标准 `business_point_id`、`unit` |

**唯一正式消息数据契约：**上游采用 SampleBatch v4，Kafka 下游为设备级 JSON v3。BUSINESS 必须由 Configuration 经批准且类型兼容的业务点映射派生；RAW 只能取真实原始载荷，PROTOCOL 来自可信协议点，三类严格分离；禁止兼容旧 Schema 的第二套运行分支。

每条 Kafka Record 必须携带 `data_level`；Storage 按 `raw=1`、`protocol=2`、`business=3` 存储且不进行二次解码。原始身份、质量、时间、`sample_id`、`point_table_id` 在转换中不得覆盖。Reliable 源 ACK 只在目标持久确认后进行；未知结果保持 JetStream 重投语义。历史重放必须使用随消息固定的 `point_table_id`，不得切换至 Configuration 当前推荐版本。

**当前业务配置与历史数据语义**：Delivery 的 `data_level` 从 Configuration 当前 `task_delivery` 获取，出口及协议参数由 `inst_sink` 和扩展表提供。Configuration 源表的修订不是数据采样时的 PointTable 语义身份；历史转换必须按随 SampleBatch 绑定的 `point_table_id` 对应可重现的内容寻址定义执行，不能从旧 YAML 模板文件或当前新版本推断旧历史值。

<p class="table-caption">表 8-22 BUSINESS 数据语义准入与拒绝边界</p>

| 检查对象 | 可信准入规则 | 不满足时 |
|---|---|---|
| PointTable 身份 | 能依据 `pt_<SHA-256>` 等内容寻址身份取得与源事件一致的映射 | 拒绝解释，不用最新 PointTable 回填 |
| BusinessPoint | 映射存在、语义经批准、协议点与业务点唯一性可证明 | 拒绝该 BUSINESS 投递 |
| 数值转换 | 协议类型、比例/偏置、源单位及标准单位均合法 | 拒绝非法值并记录质量/错误 |
| 历史重放 | 采用原事件绑定的身份、值、质量和时间 | 不以新配置改变旧事件业务含义 |
| 目标路由 | 当前 Delivery 已获授权、目标具备所选数据等级与协议能力 | 拒绝或明确停止，不伪报交付成功 |


Kafka Reliable 按完整设备级 Record 组织 JSON v3；Redis Value 使用统一的投影后 JSON 字段，Adapter 自行决定 Key/TTL/CAS；Modbus 寄存器镜像与 Gateway `UpdateVariables` 无法直接传输 JSON 来源元数据，必须由 Delivery 的目标映射和配置版本切换保证正确解释。输入、转换和发送阶段各自可观测；原消息不可被修改，同批次不同 Delivery 可用不同等级输出。

**失败条件**：缺失/冲突的业务映射、单位量纲不匹配、非法值/类型、未知 `point_table_id`、PointTable 内容哈希与已知身份冲突均拒绝解释和交付；`sample_id`、质量、时间戳、幂等及可靠重试语义不得改变。

#### 8.10.1.6 Kafka JSON v3 完整设备记录的 Wire 契约

**唯一正式生产者契约：**Sink→Kafka 使用 UTF-8 JSON v3 设备级完整 Record，不是上游 SampleBatch v4。下述字段、类型、编码、拒绝行为具有规范性；Storage §8.6.1 必须按同一字段验收，不得依据现有 src/contracts 或实现推导另一套 Schema。一个设备、一个同步采样时刻、一个数据等级是一条完整 Record。任何版本演进需同步修改 Sink、Storage 和联测，不保留旧版兼容通道。

**顶层字段。**schema_version 为 JSON integer 3；record_id、batch_id、wind_farm_id、collector_id、task_id、device_id、device_type、device_config_id、point_table_id、data_level、sample_time、publish_time 均为非空 JSON string；points 为非空 JSON array。 未知/缺失字段、空字符串、非法版本均拒绝；时间使用 UTC RFC3339 带 Z；data_level 限 raw/protocol/business。
**逐点字段。**points[] 每项须且仅须含 point_id:string、sample_id:string|null、business_point_id:string|null、unit:string|null、quality:string、value_type:string|null、value:按值类型的 JSON 值或 null。 按历史 PointTable UTF-8 point_id 升序列齐全，不允许重复、遗漏、越界；未采集点也占原列，sample_id=null、quality=not_collected、value_type=null、value=null。
**原生类型。**value_type 非空时限 i64/u64/f64/bool/text/bytes；i64/u64 为无损十进制 JSON string，f64 有限 JSON number，bool 为 JSON boolean，text 为 string，bytes 为小写偶数位十六进制 string。 不把 64 位整数变成不精确 float；禁止 NaN/Inf；缺值 value=null，不得补 0；类型须与历史列匹配。
**质量与等级。**quality 限 not_collected/good/bad/uncertain；RAW 是真实原始字节，PROTOCOL 是未经比例单位换算的解码值，BUSINESS 是经批准历史闭包换算的值。 RAW/PROTOCOL 的 business_point_id、unit 必须为 null，BUSINESS 对已映射列必须有非空业务点身份及单位；禁止伪 RAW 或虚构业务换算。
**记录标识与重放。**Kafka Key 为 wind_farm_id:device_id。record_id 为 rec_ + SHA-256(UTF8(JSON紧凑数组 [3,batch_id,data_level,wind_farm_id,device_id,device_config_id,point_table_id])) 的小写 hex，数组字符串采用标准 JSON 转义、固定顺序、无空格。 一个同步设备采样事件每数据级别只有一条完整 Record；重投保持 ID、Key、字段和内容逐字节不变。相同 ID 的不同内容属于冲突，不得自动另编 ID。记录不含 delivery_id。
**消息与持久确认。**device_config_id、point_table_id 固定为采样时不可变完整身份，源 batch_id 与逐点 sample_id 保持一致；Sink 不得根据当前新版本推断旧历史。 一行不可按字节拆成多个 Kafka Record；Kafka Broker ACK 仅表示 Sink 目标确认，TDengine 真实持久确认及连续 Offset 安全提交才是 Storage 完成。UNKNOWN 不得伪造确认。

**完整形状示例（此示例仅说明 JSON 字段结构，散列身份为占位符，不是可投递记录）：**

```json
{
  "schema_version": 3, "record_id": "rec_<calculated SHA-256>",
  "batch_id": "batch-001", "wind_farm_id": "farm-a",
  "collector_id": "collector-a", "task_id": "task-a",
  "device_id": "wtg-001", "device_type": "wtg",
  "device_config_id": "dev_<64 lowercase hex digits>",
  "point_table_id": "pt_<64 lowercase hex digits>",
  "data_level": "protocol", "sample_time": "2026-12-07T00:00:00Z",
  "publish_time": "2026-12-07T00:00:01Z",
  "points": [
    {"point_id":"P01","sample_id":"sample-01","business_point_id":null,"unit":null,"quality":"good","value_type":"f64","value":12.5},
    {"point_id":"P02","sample_id":null,"business_point_id":null,"unit":null,"quality":"not_collected","value_type":null,"value":null}
  ]
}
```

所有字段均为必备成员，不允许在普通消息中发送无关属性。Record 的完整点表来自消息绑定的历史 point_table_id；同一 ID 不同内容、非有限浮点、未知历史身份、部分设备行、错误质量/类型、旧格式必须拒绝，不能由 Sink ACK 冒充 Storage 落盘。源批、Kafka Record、Offset、TDengine 行应由真实容器和独立读回逐级关联验证。

### 8.10.2 输出点映射与冲突规则

<p class="table-caption">表 8-23 输出映射验证</p>

| 映射事项 | 要求 |
|---|---|
| 来源身份 | 至少以 wind_farm/collector/task/device/point 标识，来源缺失或冲突拒绝 |
| 目标地址 | Redis Key、Kafka Topic+Key、Modbus Address/Function 显式映射 |
| 类型 | 标量类型、质量、时间戳及单位转换不得丢失精度或静默溢出 |
| 重复映射 | 两个 Delivery 映射同一输出地址时需显式冲突策略；默认校验拒绝 |
| 时序 | 最新值不能被更老且时间相同但身份冲突的值覆盖 |
| 连接能力 | max_safe_inflight 必须限制 SinkRuntime 上限 |
| 配置切换 | 旧 I/O 未收敛时不能复用相同独占地址或目标写入权 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["SinkAdapter.write"] --> B{"获得可信确认?"}
 B -->|明确成功| C["CONFIRMED"]
 B -->|明确失败| D["FAILED"]
 B -->|超时 / 取消 / 连接断开| E["UNCERTAIN"]
 C --> F{"底层 I/O 安全结束?"}
 D --> F
 E --> F
 F -->|是| G["释放资源额度"]
 F -->|否| H["持有额度、连接和冲突保护"]
 H --> I["继续跟踪安全结束或可信隔离"]
```

<p class="figure-caption">图 8-12 写入结果及底层 I/O 状态分类</p>


### 8.10.3 现行约束：故障和运行状态

Config 冷启动不可用则进程不 READY；运行中断联时保留已生效业务配置。业务资源实际故障按必须依赖判断 DEGRADED/FAILED；服务期望 disabled 时保留 Common 并停止新业务 Task。禁止用本地配置缓存重新生成持久业务参数。专业可靠数据、模型执行、控制审计在容器退出和重启前后遵循各自一致性与幂等规则。

**评价用业务值出口。** EnergyEvaluator 作为独立 Kafka 消费者复用 Reliable Kafka JSON v3 出口，只接收显式 data_level=business 的 Delivery。现有交付若覆盖所需点、采样与保留要求可以复用。禁止为复用评价而静默修改其他 Delivery 的等级。保持设备键、样本身份、采集与源时标、点表版本和质量。EE 与 Storage 各自维护消费组，Sink 不等待二者业务提交，不改变既有 ACK、重试和 DLQ 边界。

## 8.11 安全、可观测性与运行指标

### 8.11.1 管理面身份与授权

内部 gRPC 按受控令牌验证身份；从令牌主体映射 caller_id，再按 `query/control/config` 检查。不能使用请求体自报的 caller_id 作为权限事实。授权查询不执行通用脱敏；凭据不作为普通业务查询输出字段。Main 的配置权限不通过客户端可修改字段决定。运行日志不保存 Token、私钥或明文连接口令。

### 8.11.2 操作审计和普通指标

人工 Start/Stop、Repository 目标配置应用的可信 caller、操作标识（由服务生成；没有契约字段时不虚构请求幂等键）、对象、原/新全局 config_hash、成功及失败状态应通过统一运维操作事件记录，**此类事件不是历史采样数据，也不等于必须永久保存的 Commander 命令审计**。指标与日志在边界集中实现，不能改变交付 ACK 或资源释放结果。

### 8.11.3 指标、窗口与失效性

**首版必选指标及其计算、初始化和单位以 UR-04 表 1-14 与 R04-01～R04-06 为规范性定义**；本节仅补充采集实现、运行告警和展示要求，不得另设不一致口径。

可靠性异常仍必须产生事件、日志及健康状态。详细重投、积压年龄、DLQ 容量、重放饥饿等数值可作为诊断扩展，但不纳入首版必选指标全集；容量风险、源流写入失败和 DLQ 阻塞仍应按照第 8 章告警，不得因为简化指标而降低故障处理要求。


<p class="table-caption">表 8-24 首版监控职责</p>

| 监控内容 | 依据 |
|---|---|
| 12 项必选指标 | UR-04 表 1-14，统一口径，无第二套计算定义 |
| 错误事件与运维操作审计 | UR-06、UR-05 及 §8.11.2；不通过新增计数指标取代 |
| 可靠积压与 DLQ 容量告警 | 第 8 章；异常时必须报警，详细 Gauge 可选 |
| 业务健康状态 | `GetServiceStatus`，与进程存活区分 |

窗口覆盖时长按 `metrics_covered_ms` 报告；无法通过现有 Proto 表达的可用性不新增字段，而由省略指标和状态/事件明确说明。进程重启不回填未知历史；Broker 积压来自可核实查询，失败时不可报告零值。指标标签只使用有界的进程角色和对象 ID，不使用 `sample_id` 等高基数标签。

#### 8.11.3.1 单实例容量观测（性能测试专用）

不扩大已冻结的 12 项必选 `GetMetrics` 指标全集；容量专项测试需独立记录：上游批/s、点/s、输入字节/s，Sink 已接收/校验/拒绝的批与点数量，按 Delivery 扇出点/s、目标确认点/s、Adapter 实际写批/s、批次平均/分位点数、可靠 ACK pending、重投、DLQ、两个数据进程的 CPU/RSS/事件循环延迟，以及 Main 关键 gRPC 调用的成功率、P95/P99 与最长不可达时长。必须同时报告实时覆盖丢弃数，禁止把 `failed_total=0` 解释为容量通过。用于计算的计数器必须按输入消息、业务测点和目标 I/O 尝试三个粒度分别定义与复核。

#### 8.11.3.2 P99 有界加权近似与跨进程聚合

本节实现 §1.1.4.3 的 R04-05；不新增 GetMetrics 必选指标或 Proto 字段。采用**单事件循环拥有的有界时间桶 + 加权对数直方图**，不保存逐测点原始延迟；每个成功 Kafka Builder 的确认延迟按实际成功 Record 数分配至各原始请求的权重，服务级聚合时总权重等于实际确认点数；完整发送与确认过程见 §8.7。

**统计参数。** 时间桶固定为 250 ms，每 Delivery 至多保留配置 `metrics_window_ms` 对应窗口及 2 个边界桶；合法统计窗口 1000～3600000 ms。延迟 $d$ 为毫秒、$d\ge0$ 且有限，分桶函数 $k(d)$ 为：

$$
k(d)=\left\lfloor\frac{\ln(1+d/(1\,\mathrm{ms}))}{\ln(1.01)}\right\rfloor,\qquad 0\le d\le 3\,600\,000\ \mathrm{ms}
$$
<p class="formula-caption">式（8-1）对数直方图延迟分桶</p>

每个桶以成功测点权重累加次数。将当前统计窗口内各 Delivery 的**分布计数按桶合并**后，取累积权重首次达到 $\lceil0.99n\rceil$ 的桶 $k_{99}$，输出该桶上界：

$$
\widehat Q_{0.99}=\left[\exp\!\big((k_{99}+1)\ln(1.01)\big)-1\right](1\,\mathrm{ms})
$$
<p class="formula-caption">式（8-2）P99 分桶上界近似</p>

上界近似引入的超估满足 $0\le\widehat Q_{0.99}-Q_{0.99}\le0.01(1+Q_{0.99})$ ms；窗口完整 250 ms 桶包含边界事件，因此时间窗边界不确定性小于 250 ms。超过 3600000 ms 的合法延迟单列溢出桶；**当 P99 命中溢出桶时必须省略指标并报告其不可用原因**，不得将其截断为一小时或填零。无成功样本、统计快照未就绪或子进程证据不足时，也应省略对应 P99，不得用其他 Delivery P99 代填。`datetime` 仅承担窗口标签；统计周期调度仍使用单调时钟。

**跨进程合并。** Realtime 和 Reliable 在本进程按 Delivery 聚合成功点权重；Delivery STOP/Reload 后，已确认且仍在当前窗口内的历史分布应继续保留，但配置代变化需要明确重置纪元。各 Worker 将**有界桶计数**经既有 IPC 报告 Main；Main 只有在两个 Worker 当前代均有效时才合并加权分布并计算进程级 P99。Delivery 级 P99 按自身桶分布计算；不得使用多个 Delivery P99 的最大值冒充总体 P99。IPC 帧继续遵守 `MAX_IPC_FRAME_BYTES=65536`，超出时不得以静默截断或虚假零值替代，应提供显式错误及未就绪状态。窗口外时间桶淘汰、空桶、系统时钟回拨、极端延迟、进程重启和高吞吐均须有可复算的确定性测试。

**示例与验收。** 一次确认 Builder A 含 99 条成功 Record、耗时 10 ms；Builder B 含 1 条成功 Record、耗时 100 ms；无其他样本。$n=100$，最近秩 $Q_{0.99}=10$ ms；应按权重取 10 ms 所在对数桶的**上界近似值**，而非以两条 Builder 观测的未加权 P99 得到 100 ms。必须验证桶权重与目标确认点数一致、时间窗口淘汰后结果消失、高负载下内存有界且不会因 50000 条测点溢出而丢失 P99。

### 8.11.4 链路诊断证据与安全边界

**Reliable 目标确认样本证据：** 每个 Delivery 最多保留最近四条目标确认且源批已 JetStream ACK 的记录（`device_id`、`sample_id`、`delivery_id`、`channel=reliable`）。诊断只读 Worker 中的有界样本缓存，通过现有 `sample_evidence` 快照返回；未确认、未 ACK、仅 DLQ 的样本不得冒充目标确认，不允许以其他设备样本交集判定 pipeline PASS。

Diagnose 仅返回所指定范围内的可验证证据：NATS/JetStream 连通与消费者状态、Delivery 匹配/过滤与待处理、Sink 连接与在途 I/O、Adapter 返回及可验证的目标响应。每阶段报告执行位置、观察时间、耗时、状态、错误及证据来源；未执行和无法证明分别记为 `NOT_RUN`/`UNKNOWN`（最终状态名称以正式 Proto 为准）。TCP 通不代表协议成功，Adapter 接受不等于目标完成业务处理。

默认只读，不发送测试业务样本、不 ACK/NAK 正式消息、不清空积压、不修改 desired_state 或配置。诊断有独立并发、时限和结果大小上限，按授权范围返回；超时/取消不得误认为被检查的底层 I/O 已停止。跨服务端到端结论由调用方关联各服务独立证据，Sink Service 不宣称 Collector 的采集链路已验证。


### 8.11.5 指标与诊断

按 Task/TargetType 报告消费批数、Realtime 覆盖、Kafka ACK、Redis/工业目标确认、重投、DLQ、队列积压和出入口延迟。

Common Info 仅含稳定进程身份字段，Status 只反映已经生效的配置摘要和正在执行的真实 Task；最近 Reload 的结果不改变 Info 的静态身份或已存在的可靠业务记录。失败事件包含可定位对象、业务阶段、请求/样本 ID、时间和原因，不输出第三方授权/秘密或隐藏的配置数据库内部 SQL。


**资源解析和交付证据。** 以 delivery_id 锁定实例、映射、等级和策略。Redis 每个端点、凭据引用、DB 各建独立池，连接建立或重连均认证并选择库，禁止在借出的共享连接中改库。前缀与点键按既有规则拼接一次，禁止错误时退回 0。Reload 先建立候选池核对权限与容量，再停止旧路由接收并结清在途批次，按代际切换，旧回调不得写入新路由。失败保留原绑定，不跨库复制旧值或清库。

EE 输入只选独立 business + reliable Kafka Delivery。protocol 历史任务不改变等级，禁止混入 EE 主题。Storage 历史主题内的协议级与业务级记录须按各自分发和数据等级独立对账。沿用 JetStream 周期批拉、既定确认边界和 Kafka 异步批投，禁止用 Web 缓存补投。按服务实例、配置摘要、任务、设备、点表版本和时间窗记录源序号、质量分布、接收、过滤、转换失败、提交、ACK、重试、丢失及最后源时间，Kafka 回执附主题分区位点。GetMetrics 暴露窗口计数，异常与切换由 GetEvents 定位。实际血缘仅连接可核验源标识及回执，未知区间不得按配置推断送达。

隔离联验可设置 WIND_HUB_TRACE_LOG_ACK=1，默认关闭。拉取本地超时后在原收件箱退订前用同一连接的 PING/PONG 确认已到达的消息，额外清理等待不超过原拉取时长与 100 ms 的较小值。只接管原额度内排队消息，继续按原交付判据逐条确认。记录收件箱、补收数和剩余队列。未收到响应不能证明无投递。按 Collector 的批次及流序号、Sink 消费者与确认序号、Kafka 物理批次分区、首位点和有序报文摘要核对独立读回。无回执字段或日志缺失时记为缺证。不得记录载荷、密钥或仅凭日志判定持久化。

# 9. 配置设计

## 9.1 Service 配置

Configuration SQLite 是业务配置的唯一持久权威。Sink 由 `serv_sink` 描述服务实例，由 `task_delivery` 描述 Delivery 任务，由 `inst_sink` 与 `inst_sink_ext_gateway`、`inst_sink_ext_modbus`、`inst_sink_ext_redis`、`inst_sink_ext_kafka` 描述目标适配器。其 Broker、场站、设备组、点组和 PointTable 引用必须在同一个 SQLite 读事务配置闭包内一致，不允许目录扫描、YAML 文件发布、Candidate 或 Deployment 选择。

<p class="table-caption">表 9-1 配置持久权威与类型化装配</p>

| 数据类别 | 主要用途 | 强制约束 |
|---|---|---|
| `serv_sink` | 服务使能、运行策略及 Broker 引用 | 与 Farm 一致，加载时校验 |
| `task_delivery` | Delivery、源组/目标组、模式及等级 | 任务使能仅表示期望状态 |
| `inst_sink` 与扩展表 | Redis、Modbus、Kafka、Gateway 出口 | 目标类型与唯一扩展行匹配 |
| PointTable 与业务映射 | RAW/PROTOCOL/BUSINESS 解释 | 业务点与协议点身份可信，历史版不可被当前版覆盖 |

Sink 启动通过 `GetServiceRuntimeConfig` 在一个 SQLite 一致性快照内获取完整运行依赖，验证 全局 `config_hash`、引用和出口契约。只有必要依赖满足且实际交付任务准备就绪时才报告 READY。Configuration 不可达或初始配置非法时不能以空配置或默认 YAML 冒充就绪。

<p class="table-caption">表 9-2 Sink Service DTO 和唯一配置权威</p>

| 正式 DTO | 字段范围 | 所有权与生效 |
|---|---|---|
| `SinkRuntimeConfig.service` | `RuntimeServiceBase`: service_id、hostname、bind_host、port、enabled、farm_id | Configuration 全局 SQLite View，经 GetServiceRuntimeConfig 同一快照读取 |
| `SinkRuntimeConfig.farm` | `RuntimeFarm`: farm_id、enabled | 拒绝不匹配 Farm，禁用目标不得创建活动 Delivery |
| `SinkRuntimeConfig.service_parameters` | `ResourceRecord` | 明确支持的参数由正式 Schema 解释，不读取原始 SQLite 表 |
| `SinkRuntimeConfig.broker` | `RuntimeBroker` | NATS/JetStream 连接闭包及安全资源 |
| `config_hash` | 全部正式业务 View 确定性哈希 | 配置内容唯一身份；Main 只在安全切换后更新已生效 Hash |

## 9.2 业务配置

Reload 不得提前确认 Kafka/NATS 可靠消息、清除未交付队列、错误复用旧目标连接或将历史等级变成实时模式。每个 Delivery 的可靠性、数据等级、容量限制和目标输出彼此独立。实时最新值的覆盖语义不可冒充 RAW/PROTOCOL/BUSINESS 可靠归档完整性。G1 重启及 Lease 变化应通过受控重连和授权恢复，不丢失多设备映射过滤。

<p class="table-caption">表 9-3 Sink 业务配置 DTO 和关联闭包</p>

| DTO | 字段/关系 | 配置约束 |
|---|---|---|
| `RuntimeDeliveryTask` | id、sink_service_id、collector_id、sink_id、device_group、point_group、data_level、delivery_mode、enabled、effective_enabled、delivery_parameters | Delivery 所属 Service、Collector 和目标必须真实存在且同 Farm；未启用时不自动 START |
| `RuntimeSinkTarget` | id、target_type、hostname、ip、port、enabled、target_parameters | 仅四类允许的 Sink Adapter，Realtime/ Reliable 路由受支持矩阵限制 |
| `RuntimePointTable` | point_tables[] | 显式类型、地址和协议映射；不可臆造质量、时标字段 |
| `RuntimeDevice` | devices[] | 设备归属、点表及点组闭包与有效数据级别一致 |

## 9.3 配置模型与完整性

CLI 经 Configuration 完成整库 `RestoreDatabase` 后，应另行调用 Sink 的 `CommonService.ReloadConfig`。Sink 串行执行候选校验、资源准备及原子切换；相同全局 Hash 返回 UNCHANGED，成功返回 APPLIED，校验失败保留旧配置返回 FAILED，不可安全热切换时返回 RESTART_REQUIRED。Configuration 断联不触发自动重载、广播或对账；已生效配置保存在内存。

`Common.GetServiceStatus` 的 active global config_hash 是 Sink **实际已生效**配置，不等于 Configuration 当前全局 config_hash。Delivery、Adapter、重试、未确认和失效状态必须可独立查询。错误日志应脱敏，管理员凭据不得出现在事件、报告和监控指标中。

验收覆盖合法/非法配置、跨 Farm 引用拒绝、配置写事务冲突、显式 Reload、旧配置保留、进程重启、Sink 三出口持续性、真实来源设备对账以及可靠 Delivery 恢复，不得以单次请求成功代替端到端交付证据。

<p class="table-caption">表 9-4 Sink 显式 Reload 和旧实例安全保持</p>

| 输入/故障 | Common Reload 结果 | 真实业务行为 |
|---|---|---|
| 候选全局 Hash 与活动 Hash 相同 | RELOAD_UNCHANGED | 不重建 Realtime/Reliable Worker |
| 有效 DTO 且全部在途 I/O 可安全切换 | RELOAD_APPLIED | Main + 两 Worker 对同一生效代和 Hash 确认后更新活动身份 |
| 非法 DTO、目标冲突、权限失效 | RELOAD_FAILED | 保留旧 DTO/Hash、现有未完成 I/O 和资源占用 |
| 活动 Delivery 无法安全变更静态端口/可靠上下文 | RELOAD_RESTART_REQUIRED | 旧活动配置不变，需外部受控重启 |
| Configuration 冷启动不可达 | WAITING_CONFIG（不是 Reload 返回态） | 指数退避重试，不冒充 READY、无需业务 YAML |

# 10. 测试与验收

## 10.1 测试范围与环境

**模块独立验收（本章 TC 的默认且强制归属）**：真实 Sink Main/Realtime/Reliable 三进程、IPC、Core 接口、Delivery 生命周期、Quota、Reload；Collector 上游和 Storage 下游可使用符合 SampleBatch/Kafka Record 契约的替身。Sink 自身 NATS/JetStream 消费确认、Kafka Producer 实际投递与 ACK、Redis 实际写入、Modbus 自身 Server 及独立协议客户端的真实协议行为必须验证；Gateway 可按租约/写入 RPC 契约使用可控替身并验证出站请求、UNKNOWN 及故障恢复。

**系统测试责任边界**：Collector→Sink→Storage→TDengine 完整链路由跨模块/E2E 承担；Sink 自身多进程、同模块多实例、输出配额、所有权、不确定 I/O 的不提前释放与异常恢复仍是模块 TC 必测。Configuration/CLI 联合部署与跨独立配置域/跨主机治理按各自设计责任和真实跨模块测试单独验收。

**证据与门禁**：本模块 TC 覆盖第 1/2 章所列正常、边界、异常及恢复工况，按 `tests/sink_service/` 的 unit/module 范围执行；形成 TC→pytest nodeid、Fixture/Mock 契约、真实依赖及观测证据映射。原 TC 中出现真实上下游**业务 Service** 联调步骤或端到端读回的，按本节责任划入 `tests/cross_module/` 或 `tests/e2e/`，不作为模块 PASS 的必要前置；本模块生产逻辑、真实协议 Adapter 必测证据和资源安全判据不可裁剪。Module PASS 可进入下一模块开发，跨模块/E2E 按系统门禁单独裁决；NOT_RUN/SKIPPED/XFAIL 均不得冒充 PASS。

## 10.2 用例测试与验收

### 10.2.1 SINK-TC-01 将实时样本派发到 Redis/Modbus/Gateway

<p class="table-caption">表 10-1 SINK-UC-01 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **SINK-UC-01：将实时样本派发到 Redis/Modbus/Gateway**；UR-01、UR-03、UR-06 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Sink 主/Worker 进程、Configuration、NATS/JetStream、各已声明目标及独立观察客户端 
| 前置条件 | 正式 Service/Task/Delivery/Target/PointTable 引用完整，记录全局 `config_hash`、真实 Broker/Adapter 状态及权限 |
| 工况与输入 | 真实 NATS Core 样本→Sink Realtime→Redis/Modbus Server/Gateway 三条出口；Kafka 为 Reliable，不应列入 Realtime。多设备映射、空值、过期、质量、同一变量竞争、链路重连及拥塞；§1/§2 全部相关异常分支及恢复条件必须纳入 |
| 执行与观测 | 分别由独立 Redis 客户端、Modbus 主站及 Gateway Get/ReadVariables 读取真实目标状态；记录每条映射、时标、质量及写入确认 |
| 验收判据 | 严格按 Delivery 配置目标派发，坏质量或过期不伪造有效值，未知确认不重试旧值覆盖新值；Gateway 目标须先持有有效 ClaimTargets lease，UpdateVariables 不转发 Commander；任何拒绝、UNKNOWN、局部成功须保持准确状态且无非授权副作用 |
| 证据与结果 | 真实请求/响应、Broker 消息与 Ack、目标值或持久记录、进程日志/指标、Hash、源码 SHA、故障注入时标；**NOT_RUN** |

### 10.2.2 SINK-TC-02 可靠历史交付、确认及故障恢复

<p class="table-caption">表 10-2 SINK-UC-02 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **SINK-UC-02：可靠历史交付、确认及故障恢复**；UR-02、UR-03 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Sink 主/Worker 进程、Configuration、NATS/JetStream、各已声明目标及独立观察客户端 
| 前置条件 | 正式 Service/Task/Delivery/Target/PointTable 引用完整，记录全局 `config_hash`、真实 Broker/Adapter 状态及权限 |
| 工况与输入 | 真实 JetStream Durable→Kafka `acks=all`；重复消息、Broker/Producer 断链、ACK 丢失、DLQ 容量耗尽、崩溃重启、筛选条件变更与消费位点；§1/§2 全部相关异常分支及恢复条件必须纳入 |
| 执行与观测 | 按 sample_id/batch_id 对账 Kafka Broker 记录、JetStream Ack/NAK/重投和 DLQ 真值，注入进程崩溃与目标确认未知 |
| 验收判据 | 不能在可信 Kafka ACK 前提前确认可靠消息；重复投递须有显式幂等边界，DLQ 无法持久化不得虚报已交付；消费者成功不等于 TDengine 已入库；任何拒绝、UNKNOWN、局部成功须保持准确状态且无非授权副作用 |
| 证据与结果 | 真实请求/响应、Broker 消息与 Ack、目标值或持久记录、进程日志/指标、Hash、源码 SHA、故障注入时标；**NOT_RUN** |

### 10.2.3 SINK-TC-03 配置与 Delivery 生命周期安全管理

<p class="table-caption">表 10-3 SINK-UC-03 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **SINK-UC-03：配置与 Delivery 生命周期安全管理**；UR-03、UR-05、UR-06、UR-07 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Sink 主/Worker 进程、Configuration、NATS/JetStream、各已声明目标及独立观察客户端 
| 前置条件 | 正式 Service/Task/Delivery/Target/PointTable 引用完整，记录全局 `config_hash`、真实 Broker/Adapter 状态及权限 |
| 工况与输入 | 首次启动、停止/重启 Delivery、共享资源、同/异全局 Hash Reload、Service/Farm/Task/目标引用非法、在途消息与目标 I/O 未收敛；§1/§2 全部相关异常分支及恢复条件必须纳入 |
| 执行与观测 | 通过 Configuration.GetServiceRuntimeConfig 同事务 DTO+Hash 和正式 SinkService Start/StopDelivery、Common ReloadConfig，记录 Main/Worker 真实进程、旧/新路由与状态 |
| 验收判据 | 同 Hash UNCHANGED；可安全切换 APPLIED；失败/需重启保留旧活动配置和 Hash；持久意图更新与实际 Delivery 完成独立报告；STOP 不被 Watchdog 恢复；任何拒绝、UNKNOWN、局部成功须保持准确状态且无非授权副作用 |
| 证据与结果 | 真实请求/响应、Broker 消息与 Ack、目标值或持久记录、进程日志/指标、Hash、源码 SHA、故障注入时标；**NOT_RUN** |

### 10.2.4 SINK-TC-04 获取运行指标并诊断交付故障

<p class="table-caption">表 10-4 SINK-UC-04 完整用例测试与验收</p>

| 字段 | 必需工况与判据 |
|---|---|
| 用例及关联需求 | **SINK-UC-04：获取运行指标并诊断交付故障**；UR-04、UR-06 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：真实 Sink 主/Worker 进程、Configuration、NATS/JetStream、各已声明目标及独立观察客户端 
| 前置条件 | 正式 Service/Task/Delivery/Target/PointTable 引用完整，记录全局 `config_hash`、真实 Broker/Adapter 状态及权限 |
| 工况与输入 | Common 九项含 Watch，SinkService 四项；空样本、无 P99 分母、部分成功、链路不可用、诊断超时、慢客户端 Gap、权限撤销、非法 Topic；§1/§2 全部相关异常分支及恢复条件必须纳入 |
| 执行与观测 | 独立客户端逐 RPC 调用与 Watch 订阅，按真实 NATS 消费、Redis/Modbus/Kafka 目标观察分子分母、延迟窗口及诊断分段证据 |
| 验收判据 | 无数据不造 0，Broker ACK 与目标最终消费分层；Watch 有初始状态、状态变化、Gap/取消和强类型；诊断不得触发业务写入；任何拒绝、UNKNOWN、局部成功须保持准确状态且无非授权副作用 |
| 证据与结果 | 真实请求/响应、Broker 消息与 Ack、目标值或持久记录、进程日志/指标、Hash、源码 SHA、故障注入时标；**NOT_RUN** |


**评价用业务值出口验收。** 向同一主题接入独立评价和存储组，暂停、重启或移除 EE。核对 Producer ACK、另一组进度与源记录身份不受 EE 状态控制。错误数据等级不得由 Sink 擅自改写成 business。

## 10.3 非功能验收与能力探索

### 10.3.1 单实例参考负载和完整性目标



**参考负载**为单个 Sink Service 容器实例（Main + Realtime + Reliable 三个独立 asyncio 进程）同时处理 30 台风机、两条通道均为 10 Hz 的批量输入与批量转发。此负载用于容量标定，不是固定的合并吞吐门槛；单实例实际稳定容量必须独立测量，不得用多容器聚合吞吐替代。

<p class="table-caption">表 10-5 单实例双通道共载参考性能目标</p>

| 指标 | Realtime | Reliable | 单实例合计 |
|---|---:|---:|---:|
| 风机数 | 30 台 | 30 台（同一组） | 30 台 |
| 每台、每周期变量数 | 100 | 500 | 600 |
| 每台更新/派发频率 | 10 Hz | 10 Hz | 两通道同时 10 Hz |
| 上游批量消息数（每台每通道每周期一批） | 300 批/s | 300 批/s | **600 输入批/s** |
| 输入变量数 | 30000 值/s | 150000 值/s | **180000 值/s** |
| 完整有效负载对应的目标成功变量数 | 30000 值/s | 150000 值/s | **180000 值/s** |
| 优先采用的稳定测量窗口 | 600 s | 600 s | 600 s |

**计数边界：** 600 批/s 是假定每台风机每通道每周期恰好一条批量消息时的**上游输入批次**，不等于下游 Adapter 写入批次数。输入批次可按多个 Delivery 扇出，目标能力也可能导致拆批；按每通道各一份预期输出的参考拓扑计数时，参考确认值吞吐为 180000 值/s，有额外扇出时应分别记录附加的目标写入工作量。区分 offered（发布）、received（已接收）、accepted（校验后有效）、delivered（目标明确确认）、dropped（合法策略丢弃）和 target batches（下游写入批次），不得混算。Realtime 的合法覆盖须独立统计，不得以 dropped 或 offered 冒充 delivered；参考负载测量须提供满足时效的批次、足够 TTL 和可确认目标，控制输入相位以验证实际输出频率。

**输入契约前置条件：**正式批量输入遵守本设计第 7.2.3 节的 SampleBatch v4 目标契约；Schema、Subject、样本标识和批量上限由该节与第 10.3 节联合约束。Publisher、Collector 与 Sink 的同源样本及字节传输必须以独立实测验证。不得将单点消息数量冒充批量消息数量。

**资源与适配器：** 三进程分别使用独立事件循环，Main 不参与采样解码与目标批写；Realtime、Reliable 必须同容器同时满载。所有目标协议需逐一标明原生批量能力、拆批上限与真实确认边界；Redis、Modbus、Gateway、Kafka 的全协议表现分别测试，不得由某一协议推断其他协议的吞吐能力。未实测时指标仅为待验收设计目标。

#### 10.3.1.1 参考负载成立条件

- **双通道共载**：一个容器的两个数据进程同时运行；同一 30 台风机集合的实时 3000 点和可靠 15000 点持续更新。目标值类型为有效 `float32`，质量可包含 `good/bad/uncertain`，所有批次具有有效身份与时间。
- **实时输出**：使用 `periodic` 或明确可达到每拍输出的变化数据作为基准负载；稳定测量时不能靠数据过期、重复 sample_id 或最新值覆盖减少工作量。变化触发与保底策略另作专项测试。
- **可靠确认**：按批量消息处理，但 ACK 必须覆盖批内全部测点的终局；部分成功、重投、DLQ、故障恢复必须单独验证，不允许以写入尝试数代替目标确认值数。
- **性能环境**：声明容器 CPU 配额、内存、Broker/目标配置、网络和 Producer 实际供数能力；独立 Publisher 须先实测持续供数上限。若未能达到 600 批/s、180000 值/s，参考满载对比标记 NOT_RUN，但仍须在实际可供负载下完成单实例稳定容量测量，不得将其结果冒充参考负载成绩。
- **控制面**：Main 的 13 RPC 在双通道满载时仍保持可达；关键健康、状态及指标调用在配置 deadline 内完成，超时、拒绝连接和最长不可用时间全部记录。



无可信硬性阈值时最多两轮不同优化迭代，或累计两小时定向编码优化，以先达到者为限。记录稳定负载能力、重复试验、真实目标确认、积压和瓶颈，安全、ACK 正确性、数据完整性及功能验收不可豁免。


以 30 台×10 Hz 为参考输入逐阶提高点数、并发 Delivery、批大小和目标故障比例；分别记录 offered/received/accepted/acknowledged、端到端延迟 P50/P95/P99、消息积压、CPU/RSS、重复及丢弃原因。硬性数据一致性和安全约束不得降低。未预设可信性能阈值时测量最终稳定能力与首次不合格边界，不将参考负载或未执行的建议值宣布为 PASS。

### 10.3.2 专项真实链路、可靠性及能力探索工况

下表提供 §10.2 四项正式 TC 的**参数化工况**，不增加正式 UC/TC 编号，不指定尚未验证的测试代码文件名；每项需有独立运行记录、对照值、负载条件和观察时间。各工况应按独立真实环境记录判定，不以历史执行结果代替本次证据。

<p class="table-caption">表 10-6 Sink 主要专项工况与双向 TC 归属</p>

| 工况 | 对应 TC | 真正触发/输入和故障注入 | 可观察的通过判据 |
|---|---|---|---|
| RE-01 实时 TTL 与覆盖 | SINK-TC-01 | NATS Core、过期包、重复采样 ID、变更和 periodic 策略 | Redis/Modbus/G1 有效源时间、质量和最新值正确；过期值不复活，不以覆盖掩盖错误 |
| RE-02 三出口真实协议 | SINK-TC-01 | Redis Client，Sink Modbus TCP Server + 独立 Modbus Client，G1 Lease/UpdateVariables | 各端点真实读取成功；Server/Client 分离，部分成功/租约失效/UNKNOWN 明确可见 |
| RE-03 Kafka 设备记录格式 | SINK-TC-02 | 500 点完整设备批、RAW/PROTOCOL/BUSINESS、空/坏质量、Unicode、uint64、非法值 | 一设备同步采样一 Record，类型/时间/质量/设备配置身份准确；不静默丢点或虚构 RAW |
| RE-04 Kafka Builder/Producer 归属 | SINK-TC-02 | Builder 拆包但不拆 Record、部分 Future 成功、提交异常、Metadata 超时、分区变更 | 每条 Record 得到终局结果；不提前标记 settled、ACK、转移来源或改变设备顺序 |
| RE-05 可靠故障恢复 | SINK-TC-02 | Kafka 断连、ACK 丢失、SIGKILL、JetStream Durable 重投与重启 | 重放和重复策略明确；无未确认数据提前 ACK，UNKNOWN 保留责任，不因网络超时断言已失败 |
| RE-06 死信与容量边界 | SINK-TC-02 | 永久非法记录、DLQ 满、PubAck 失败、源 Stream 接近满 | 仅 DLQ 真正确认后结算源消息；DLQ 失败不提前 ACK，告警、容量和恢复可追溯 |
| RE-07 设备并发与目标资源 | SINK-TC-02、SINK-TC-03 | 1/2/4 台设备独立 Delivery、同设备顺序、共享 Kafka Producer | 跨设备可并行，同设备严格有序；Semaphore/Future/内存有界且无第二套资源所有权 |
| RE-08 配置代与 Worker 生命周期 | SINK-TC-03 | 相同/不同全局 Hash、配置无效、端口静态更改、旧 Worker IPC 丢失 | 四态 Reload 正确，旧活动 Hash/任务保留；STOP 不复活，旧 PID/I-O 未收敛不重复启动 |
| RE-09 指标窗口与加权 P99 | SINK-TC-04 | 99×10 ms + 1×100 ms、空窗口、窗口边界淘汰、时钟回拨、双 Worker 合并 | 直方图近似误差受限；空分母不填 0；权重总量等于真实已确认记录，IPC 汇总保持有界 |
| RE-10 Common/专用 RPC 与 Watch | SINK-TC-03、SINK-TC-04 | 九项 Common + 四项专用、鉴权/取消/慢客户端/Gap/非法 Topic/权限撤销 | 13 项 Descriptor 可调用；Watch 强类型首帧、状态序号、无业务写入副作用 |
| RE-11 单实例负载及能力边界 | SINK-TC-01、SINK-TC-02、SINK-TC-04 | Main+Realtime+Reliable 同一容器、30 台/10Hz、100/500 点、600 s 梯度 | offered/received/accepted/delivered/积压分别计量，真实 ACK 与独立客户端读回；报告实际稳定上限及首个失败边界 |
| RE-12 资源收敛和故障隔离 | SINK-TC-01～SINK-TC-04 | Worker SIGTERM/SIGKILL、Kafka/Redis/G1 局部失联、重连与限流 | 非受影响目标继续交付，可靠消息未丢/未提前 ACK，旧 I/O/租约明示 UNKNOWN 并由所有者安全清理 |


## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-7 Sink 归并 UC 追溯</p>

| 用例 | UR | 完整场景及异常分母 | 主验收表 |
|---|---|---|---|
| SINK-UC-01 | UR-01、UR-03、UR-06 | SINK-SC-002/003/004/011；异常按第 1、2 章对应分支完整验证 | 表 10-1 |
| SINK-UC-02 | UR-02、UR-03 | SINK-SC-005/010/012；异常按第 1、2 章对应分支完整验证 | 表 10-2 |
| SINK-UC-03 | UR-03、UR-05、UR-06、UR-07 | SINK-SC-001/002/003/007/008/009；明确验证 SINK-UR07-E01（配置/依赖故障不得 READY）及 SINK-UR07-E02（停止时未知交付/未完成 ACK 保留责任且幂等恢复）；其他异常按第 1、2 章对应分支完整验证 | 表 10-3 |
| SINK-UC-04 | UR-04、UR-06 | SINK-SC-006/013/014；异常按第 1、2 章对应分支完整验证 | 表 10-4 |


<p class="table-caption">表 10-8 七项原始需求双向 UC–TC 验收矩阵</p>

| UR | 正式 UC | 正式 TC | 关键异常/恢复工况 |
|---|---|---|---|
| UR-01 | SINK-UC-01 | SINK-TC-01 | SINK-UR01-E01/E02，Redis/Modbus/G1 实时有效值读回与 UNKNOWN |
| UR-02 | SINK-UC-02 | SINK-TC-02 | SINK-UR02-E01/E02，Kafka ACK、JetStream ACK/NAK、DLQ、重投恢复 |
| UR-03 | SINK-UC-01/02/03 | SINK-TC-01/02/03 | SINK-UR03-E01/E02，Delivery 管理互斥及共享资源 |
| UR-04 | SINK-UC-04 | SINK-TC-04 | SINK-UR04-E01/E02，窗口统计、P99、无样本与容量 |
| UR-05 | SINK-UC-03 | SINK-TC-03 | SINK-UR05-E01/E02，全局 Hash、配置安全切换与失败保持 |
| UR-06 | SINK-UC-03/04 | SINK-TC-03/04 | SINK-UR06-E01/E02、STATUS/DIAG-E01/E02，Common/专用鉴权和只读诊断 |
| UR-07 | SINK-UC-03 | SINK-TC-03 | SINK-UR07-E01/E02，三进程等待配置、真实退出与在途恢复 |

## 10.5 验收结果与证据要求

按 UC 的正常、边界、异常与恢复工况记录 PASS/FAIL/BLOCKED/NOT_RUN，提供真实消息及目标确认、配置 DTO/全局 Hash、故障注入时序、生产和测试 SHA、环境与未验证说明。§10.3.2 统一保留专项故障/性能工况，不以历史测试文件名或旧版 UC 创建额外正式测试分母。



**独立裁决边界**：`MODULE_DESIGN_COMPLIANCE`、`MODULE_STATIC_CHECK`、`MODULE_TEST` 和适用的本模块真实 Adapter/资源安全证据共同决定 `MODULE_ACCEPTANCE`；本模块缺陷不能用跨模块 PASS 抵消。其他业务模块或全链路环境缺失只影响相应 `CROSS_MODULE_ACCEPTANCE`/`FULL_CHAIN_E2E`，不得作为单模块不通过的唯一理由；系统生产准入另需真实跨模块及完整 E2E 通过。测试实现须提供本模块 TC→pytest nodeid、marker、Fixture 契约、真实对端及执行状态的可核查映射。

## 附录 AR112 控制链路追溯与安全边界

实时接收、校验、Redis 批写和确认按批记录 T06～T09。最新值连同 batch_id、sample_id 原子写入，禁止确认后回写旧值。可靠恢复逐项绑定流及消费者代次、配置、序列、内容和 Kafka 位置。落盘及加载均复核身份和位置类型。未知保持隔离，未写须独立证明，命中须原位回读，同代 ACK 已证实才收缩台账。审批不替代实栈恢复。

## 附录 AR120 集中复测前的诊断传输约束

独立拉取消费者读取本风场诊断流，限制未确认与批量，Kafka 确认后才确认 JetStream，失败允许已接纳消息重投。诊断转发不产生新追溯事件。独立于可靠测量责任台账及实时 Redis 分发，转发失效不阻塞业务启动和停机。

## 附录 AR122 持久化、控制追溯与恢复约束

同批实时 T06、T07 可与 T08、T09 合并，保留设备配置和点表身份。没有写入结果的接收事件应独立发出。诊断不得延长可靠交付的停机期限。

恢复票据绑定原始快照和逐项证明。混合窗口允许分次登记已核实的结论，未知项必须保留原围栏。后续批准必须覆盖完整窗口且不得改写已登记结论。禁止从查空推导未写。仅在全部责任已证明、正式票据和双重确认有效时归档围栏。已写项仍须复核 Kafka 原位内容，同代连续确认后才收缩台账。中断后重复操作必须幂等，冲突时拒绝。

## 附录 AR132 双场联验与可靠交付

可靠投递的目标身份由 Kafka 返回的 `cluster_id` 和 `topic_id` 共同确定。生产者启用后、每个源窗口提交前及提交后到源确认前，用同一目标连接读取元数据，禁止查询引发自动建主题。首次绑定后不得在进程内自动改绑。不支持代次查询、身份为空、主题不存在或代次变化均不得确认。提交后无法证明同代时，保留未决责任，停止继续写入，按原围栏流程处理。运行及恢复期间应禁止其他主体删除、重建或切换目标，前后观测不能代替管理面隔离。

停机快照、逐项证明及恢复台账同时绑定原目标双标识、主题、源代次、配置、记录和摘要。已写项还须有分区与位点，独立读回前后均核对代次及原始字节。未写项需独立证明，保留同代重投约束直到源连续确认。未知项保留原围栏。旧非空快照或台账缺少原始身份时拒绝自动恢复，禁止从当前目标反填。仅经独立核对原始凭证及审批后方可另行迁移。

## 附录 AR142 双场测试与恢复核验

在可靠服务持久化围栏目录为每个目标保存首次核实的集群、主题名及主题代次，跨进程启动时在拉取源消息前复核。同一服务及目标不得因配置摘要变化自动改绑。首次建立以已经核实的隔离部署为信任起点，旧非空恢复证明仍必须完整。损坏、错代或身份不可读时拒绝启动，不覆盖旧记录。变更目标须另行受控迁移。故障试验按提交前、已写未确认、提交结果未知和二次中断分别留证。
