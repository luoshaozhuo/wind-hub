<h1 class="title">Core 软件设计</h1>

<p class="subtitle">20261228 · Core 软件设计</p>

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
    - 1.1.1 UR-01 结构化配置验证与共享领域快照
      - 1.1.1.1 基本信息与触发方式
      - 1.1.1.2 业务流程
      - 1.1.1.3 业务规则
      - 1.1.1.4 关键约束
      - 1.1.1.5 可配置参数
      - 1.1.1.6 异常及处理
    - 1.1.2 UR-02 通用工业协议通信
      - 1.1.2.1 基本信息与触发方式
      - 1.1.2.2 业务流程
      - 1.1.2.3 业务规则
      - 1.1.2.4 关键约束
      - 1.1.2.5 可配置参数
      - 1.1.2.6 异常及处理
    - 1.1.3 UR-03 通用非侵入式横切能力
      - 1.1.3.1 基本信息与触发方式
      - 1.1.3.2 业务流程
      - 1.1.3.3 业务规则
      - 1.1.3.4 关键约束
      - 1.1.3.5 可配置参数
      - 1.1.3.6 异常及处理
    - 1.1.4 UR-04 通用基础服务能力
      - 1.1.4.1 基本信息与触发方式
      - 1.1.4.2 业务流程
      - 1.1.4.3 业务规则
      - 1.1.4.4 关键约束
      - 1.1.4.5 可配置参数
      - 1.1.4.6 异常及处理
    - 1.1.5 UR-05 通用共享领域对象
      - 1.1.5.1 基本信息与触发方式
      - 1.1.5.2 业务流程
      - 1.1.5.3 业务规则
      - 1.1.5.4 关键约束
      - 1.1.5.5 可配置参数
      - 1.1.5.6 异常及处理
    - 1.1.6 UR-06 通用通信链路诊断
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
    - 2.2.1 UC-01 构造、校验与交换共享配置及领域数据
      - 2.2.1.1 CORE-SC-001 验证结构化 DTO 并构造共享领域对象
      - 2.2.1.2 CORE-SC-002 计算局部内容身份并校验全局 Hash 传递边界
      - 2.2.1.3 CORE-SC-006 构造及传递共享领域对象
    - 2.2.2 UC-02 完成授权的工业通信及其链路诊断
      - 2.2.2.1 CORE-SC-003 通过统一协议接口与工业设备通信
      - 2.2.2.2 CORE-SC-007 诊断明确指定的通信端点
    - 2.2.3 UC-03 在宿主进程装配可靠的观测设施
      - 2.2.3.1 CORE-SC-004 在进程边界装配非侵入式观测
    - 2.2.4 UC-04 使用并收敛通用并发与重连资源
      - 2.2.4.1 CORE-SC-005 显式使用通用基础服务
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
    - 5.3.1 宿主进程内 Python API 代码与说明
  - 5.4 运行时组件与源码责任映射
  - 5.5 裁剪与一致性要求
    - 5.5.1 公共 API 演进与变更门禁
      - 5.5.1.1 公共接口边界
      - 5.5.1.2 变更分类
      - 5.5.1.3 API 版本及兼容性约束
      - 5.5.1.4 API 契约验证
- 6. 物理视图（部署视图）
  - 6.1 部署拓扑及网络依赖
  - 6.2 配置、资源和故障域
- 7. 对外接口与通信契约
  - 7.1 接口分类与责任
  - 7.2 专用接口契约
  - 7.3 公共接口实现和错误映射
  - 7.4 关键接口时序
- 8. 专题技术设计
  - 8.1 ADS/Modbus/IEC104 工业协议通信与点表在线更新
    - 8.1.1 设计范围与公共通信契约
      - 8.1.1.1 输入输出及时间质量
      - 8.1.1.2 Session 生命周期与并发边界
      - 8.1.1.3 Driver、Session、Connection 资源模型
      - 8.1.1.4 单次操作、并发、整体 Deadline 与推送生命周期
      - 8.1.1.5 缓存对象、失效条件及重建接口
      - 8.1.1.6 `update_point_table()`：增量在线验证与整份生效
      - 8.1.1.7 工业协议配置与 PointTable 数据契约
      - 8.1.1.8 参数开放性与边界分类
    - 8.1.2 ADS 协议通信
      - 8.1.2.1 连接、AMS 身份与路由
      - 8.1.2.2 ADS 数据类型、单点和 Sum 读写
      - 8.1.2.3 ADS 原生 Notification 订阅
      - 8.1.2.4 ADS 并发、故障与资源所有权
      - 8.1.2.5 ADS Session 与 Sum/Notification 并发时序
      - 8.1.2.6 ADS 操作完整性矩阵
    - 8.1.3 Modbus TCP 协议通信
      - 8.1.3.1 TCP 连接与测点地址
      - 8.1.3.2 单点与连续分组批量读取
      - 8.1.3.3 写入协议确认与未知结果
      - 8.1.3.4 健康、并发和关闭
      - 8.1.3.5 Modbus Session 并发、批读计划与写入时序
      - 8.1.3.6 Modbus `read_many()` 分组算法与示例
      - 8.1.3.7 Modbus 操作完整性矩阵
    - 8.1.4 IEC104 协议通信
      - 8.1.4.1 会话、站地址和传输参数
      - 8.1.4.2 主动单点读取与监视报文
      - 8.1.4.3 监视类型、质量及 CP56Time2a 时间
      - 8.1.4.4 控制命令和确认状态
      - 8.1.4.5 站、组和计数器召唤
      - 8.1.4.6 上送缓存、健康与异常隔离
      - 8.1.4.7 IEC104 地址并发、接收循环与 Session 隔离
      - 8.1.4.8 IEC104 监听、总召分发关系与完整操作矩阵
    - 8.1.5 三协议差异及扩展约束
    - 8.1.6 协议级测试与验收重点
    - 8.1.7 接口与实现边界：数据与工业协议公共能力
  - 8.2 非侵入式观测与横切设施
    - 8.2.1 目标、装配位置及非侵入式判据
      - 8.2.1.1 横切能力组件职责
    - 8.2.2 非侵入式装配流程和公共接口
      - 8.2.2.1 当前可直接使用的 gRPC 关联示例
      - 8.2.2.2 目标统一装配示例
      - 8.2.2.3 HTTP/FastAPI 应用接入示例
    - 8.2.3 日志格式、字段、输出与轮转
      - 8.2.3.1 统一 JSON Lines 日志格式
      - 8.2.3.2 输出与容量
    - 8.2.4 指标采集方案（Prometheus）
    - 8.2.5 分布式 Trace 与上下文传播
    - 8.2.6 异常隔离、性能和资源回收
    - 8.2.7 运行期可观测性参数与装配职责
    - 8.2.8 验收要点与实际接入边界
    - 8.2.9 接口与实现边界：Reload 及线程安全
  - 8.3 公共共享领域对象及基础服务
    - 8.3.1 收录范围与建模原则
    - 8.3.2 设备、型号与测点模型
    - 8.3.3 工程单位与测点类型模型
    - 8.3.4 对象不可变性及引用一致性
    - 8.3.5 业务专属对象的排除与字段归属
    - 8.3.6 公共类型使用与兼容性
    - 8.3.7 当前工程领域数据模型与引用约束
    - 8.3.8 通用基础服务与安全重连
      - 8.3.8.1 与横切能力的区分
      - 8.3.8.2 线程池与资源生命周期
      - 8.3.8.3 Watchdog 与重连
        - 8.3.8.3.1 职责、输入与资源所有权
        - 8.3.8.3.2 周期轮询、两次失败及重连
        - 8.3.8.3.3 重连资源收敛与回调规则
        - 8.3.8.3.4 协议差异与恢复边界
      - 8.3.8.4 公共异常与技术转换
      - 8.3.8.5 RPC 公共标量编解码的归属
      - 8.3.8.6 接口与实现边界：Common Info / Status
  - 8.4 通信链路主动诊断
    - 8.4.1 功能与公共接口
    - 8.4.2 诊断执行与资源所有权
    - 8.4.3 统一结果对象及 JSON 格式
    - 8.4.4 超时、安全与错误处理
    - 8.4.5 主动诊断与横切观测的目录隔离
    - 8.4.6 原始值、工程值与业务值的技术边界
    - 8.4.7 gRPC 通用安全技术能力
  - 8.5 安全、性能及运行边界
    - 8.5.1 安全原则
    - 8.5.2 故障与资源原则
    - 8.5.3 可量化性能基准
    - 8.5.4 接口与实现边界：错误处理与进程资源
    - 8.5.5 接口与实现边界：安全与可观测性
  - 8.6 运行状态与故障恢复
- 9. 配置设计
  - 9.1 Service 配置
  - 9.2 业务配置
    - 9.2.1 配置获取与领域数据转换
    - 9.2.2 共享语义对象及关系约束
    - 9.2.3 配置错误与生效边界
    - 9.2.4 独立验证用例
  - 9.3 配置模型与完整性
    - 9.3.1 配置异常、应用与证明
- 10. 测试与验收
  - 10.1 测试范围与环境
  - 10.2 用例测试与验收
    - 10.2.1 TC-01 共享配置、领域对象与语义身份
    - 10.2.2 TC-02 三工业协议真实通信、诊断与资源关闭
    - 10.2.3 TC-03 横切观测非侵入和宿主运行隔离
    - 10.2.4 TC-04 宿主拥有的并发、重连、更新与退出收敛
  - 10.3 非功能验收与能力探索
  - 10.4 需求—用例—测试用例追溯矩阵
  - 10.5 验收结果与证据要求




# 1. 软件需求

系统以唯一现行契约交付。文件、接口、服务、变量和自定义载荷使用业务名称。禁止按软件代次选择解码、迁移或启动路径。保留外部标准、依赖约束、配置发布身份、不可变任务历史及审计证据。空卷从原生种子原子初始化。非空库先验证结构、约束、完整性、外键和任务绑定，失败保持原件并拒绝启动。恢复使用同一契约下成组核验的副本。

统一质量编码与二进制数组编解码。按任务和设备绑定不可变的物理点序及业务映射，禁止从当前配置猜测历史定义。普通诊断事件关闭时停止接收，提交待配对事件并限时排空，区分未发、回执未知和确认。控制归档维持严格持久化。

时序生产端短时断连可在内存预算内保留待发记录，恢复后按序发送。溢出、过期、未知回执及关闭丢弃分别计数。禁止阻塞主链路或重建本地采集日志。生产端存在丢失时下游一致不能证明全量完整。

Core 是进程内公共基础能力库，宿主负责业务决策、资源所有权、配置加载与独立 CommonService 的实现。文档规定目标行为，不把历史代码基线、测试报告或设计推断当作当前实施证据。

**Configuration 适配约束：**Configuration Service 最新正式设计 以全部正式业务只读 View 的一致快照计算唯一全局 `config_hash`，`meta_db_version.version` 只管理 SQLite Schema；Core 不维护 `config_revision`、独立模块 Hash、业务配置缓存或版本发布。业务服务经正式 RPC 获取同事务的强类型配置与全局 Hash；成功应用后才记录本地生效 Hash，失败或需重启保持旧快照。Core 可提供纯技术辅助，但无权替业务服务决定安全切换及运行许可。

## 1.1 原始需求

**原始需求索引与职责边界**


<p class="table-caption">表 1-1 Core 原始需求索引</p>

| 编号 | 原始需求 | 提供的公共能力 | 不属于 Core 的职责 |
|---|---|---|---|
| UR-01 | 结构化配置验证与共享领域快照 | 类型化 DTO 的只读校验、稳定语义身份、不可变领域视图 | 数据库 CRUD、配置变更发布、宿主安全应用和业务控制 |
| UR-02 | 通用工业协议通信 | ADS、Modbus、IEC104 协议会话及其实际支持的通信能力 | 采集调度、控制授权、业务重试与命令裁决 |
| UR-03 | 通用非侵入式横切能力 | 日志接入、指标采集、追踪、请求关联与异常观测的统一接入机制 | 业务埋点语义、业务审计、告警策略、业务状态机 |
| UR-04 | 通用基础服务能力 | 线程池、生命周期、资源管理、健康检查/重连框架、公共异常与值转换等显式服务 | 业务调度策略、全局故障恢复、业务重试与状态迁移 |
| UR-05 | 通用共享领域对象 | 多模块共用且语义稳定的数据类型、值对象与基础约束 | 采集任务、控制命令、Sink 派发等业务对象 |
| UR-06 | 通用通信链路诊断 | 网络、传输、工业协议与受控通信性能诊断 | 业务端到端链路编排、故障处置与恢复策略 |

**统一边界规则：**调用方明确传入正式类型化数据、诊断目标和协议参数；Core 仅执行通用操作。对象是否属于 Core 取决于其业务独立性，而非引用它的模块数量。**非侵入式横切能力与显式基础服务严格分开**：前者在边界装配，不进入业务主路径；后者允许调用方通过公开接口主动使用。



### 1.1.1 UR-01 结构化配置验证与共享领域快照

#### 1.1.1.1 基本信息与触发方式

<p class="table-caption">表 1-2 UR-01 基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| Requester | Collector、Commander、Sink、Industrial Gateway、EnergyManager 等宿主的组合根与测试调用方 |
| Trigger | 宿主启动、显式 Common.ReloadConfig、设备/点表语义校验、直接调用纯 API |
| Input | Configuration 正式 `GetServiceRuntimeConfig` 返回的类型化 DTO 及同事务全局 `config_hash`，或测试直接构造的相同契约对象 |
| Response | 验证结果、不可变 `SharedDomainSnapshot`、稳定的 Device/PointTable 内容身份或明确错误 |
| Destination | 仅返回宿主调用方，不写文件/数据库，不直接激活配置 |
| Output | 无持久副作用；对输入不可变对象完成语义校验和纯映射 |

#### 1.1.1.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A(["宿主/独立测试输入强类型 DTO + 全局 config_hash"]) --> B["校验对象完整性、Service 身份、Hash 格式"]
 B --> C{"引用、单位、点表和协议字段闭合？"}
 C -->|否| E["返回稳定分类错误，不更改宿主 ActiveConfig"]
 C -->|是| D["构造不可变领域视图与设备/点表内容身份"]
 D --> F["返回验证结果与视图给宿主"]
 F --> G["宿主决定是否在安全边界应用配置与全局 Hash"]
```

<p class="figure-caption">图 1-1 UR-01 结构化配置校验与领域视图构造</p>

#### 1.1.1.3 业务规则

**R01-1 权威来源。**Configuration SQLite 的正式只读 View 是业务数据唯一权威，服务配置由 Configuration RPC 以相同 SQLite 读事务取得类型化 DTO 与全局 `config_hash`。Core 只解释强类型技术及共享领域关系，不读取源表、不计算全局 Hash、不定义新的文件配置格式。

**R01-2 纯 API。**提供 `build_runtime_domain`、`point_table_identity`、`device_config_identity` 等共享语义 API；其参数/返回值遵循正式类型化对象，重复输入结果一致且不修改入参。不将宿主业务配置生命周期藏入纯转换函数。

**R01-3 关系与类型。**校验 Service 身份、设备型号和点表关联、协议与设备匹配、Point 到 BusinessPoint 的一对一业务映射、单位量纲与数值类型，以及非有限值/无效地址等非法输入。历史来源的设备和点表内容身份与本次全局 Hash 明确分离。

**R01-4 安全生效职责。**Core 不实现 CommonService 的 `GetConfig`、`ReloadConfig` 或进程状态机。宿主按 Common v1_9 决定 `RELOAD_UNCHANGED`、`RELOAD_APPLIED`、`RELOAD_FAILED`、`RELOAD_RESTART_REQUIRED`，成功后才更新实际生效的 DTO/Hash；失败保留旧值。其他 Service 的正式 View 变化可改变全局 Hash，但不应强行重建本宿主未变化资源。

**R01-5 独立可测。**上述纯函数必须可在不启动 Collector、Commander、Configuration 服务进程及工业设备的情况下，用内存构造的正式 DTO/领域对象完成完整的功能、异常、幂等及性能验证；真实 Configuration 一致性与宿主 Reload 为独立跨模块验收，不能混为一个 Core 单元测试。

#### 1.1.1.4 关键约束

- 不保留或设计 `parse_yaml`、`read_yaml`、`dump_yaml`、`save_yaml`、`compare_config`；不得维持无调用方的旧配置工具兼容入口。
- Core 不提供自己的持久化业务配置，`meta_db_version.version` 仅是 Schema 标识。
- 输入语义身份与同事务 DTO 一致，不从最新点表重新解释历史记录。
- 类型化响应异常不能触发宿主生效状态变动。

#### 1.1.1.5 可配置参数

无 Core 独立业务配置。宿主选择 Service 身份、Configuration Endpoint 和请求时限；纯函数接收显式 DTO 与验证规则，无隐式默认文件目录。

#### 1.1.1.6 异常及处理

<p class="table-caption">表 1-3 UR-01 异常与恢复</p>

| 异常 ID | 类型 | 触发条件 | 处理与影响 | 恢复条件 | 场景 |
|---|---|---|---|---|---|
| CORE-UR01-E01 | 契约与关系 | DTO 类型、设备/点表引用、量纲或协议不合法 | 拒绝，输入与原生效对象不变 | 提供合法 DTO | CORE-SC-001-E01 |
| CORE-UR01-E02 | 输入契约 | 传入 DTO 身份不一致，或全局 Hash 缺失/非法 | Core 拒绝本次构造；不计算全局 Hash、不改变宿主资源 | 宿主重新传入合法 DTO 和全局 Hash | CORE-SC-001-E02 |


### 1.1.2 UR-02 通用工业协议通信

#### 1.1.2.1 基本信息与触发方式

<p class="table-caption">表 1-4 UR-02 基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| Requester | 需要访问工业设备的业务模块 |
| Trigger | API：创建协议驱动、连接、读写、订阅、监听、召唤、查询状态、关闭；Message：协议主动上送数据到达 |
| Input | 协议名称、连接端点、协议选项、点表或协议地址、操作参数及回调 |
| Response | 协议采样、写入结果、接收/订阅句柄、通信状态或错误 |
| Destination | 指定的工业协议对端 |
| Output | 由明确请求触发的协议报文，以及订阅注册/释放等协议操作 |

#### 1.1.2.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([调用方请求通信操作]) --> B[/驱动及操作参数/]
 B --> C{"协议声明支持该能力?"}
 C -->|否| X[/返回不支持能力错误/] --> Z([结束])
 C -->|是| D["执行相应协议操作"] --> E{"取得确认证据?"}
 E -->|是| F[/返回样本、结果或句柄/] --> Z
 E -->|否| G[/返回明确异常或不确定结果/] --> Z
```
<p class="figure-caption">图 1-2 通用工业协议通信流程</p>

#### 1.1.2.3 业务规则

**R02-1 协议边界。**首版提供 ADS、Modbus、IEC104；统一抽象对外声明真实能力集合，能力名称为 `READ`、`READ_MANY`、`WRITE`、`WRITE_MANY`、`SUBSCRIBE`、`LISTEN`、`INTERROGATE`。未声明能力必须明确拒绝，禁止以缓存或轮询伪装成协议原生能力。

**R02-2 操作契约。**公共操作覆盖连接、关闭、健康查询、单点及批量读写、按支持情况创建订阅、监听主动上送、执行召唤和更新点表。点表采用整份提交、差异增量在线验证、整份原子切换并返回明确生效状态；更新本身不触发重连。`subscribe` 表示远端原生订阅，`listen` 表示本地接收协议上送；二者不得混用。重复点及读回顺序须保持请求序列语义。

**R02-3 采样契约。**采样至少保留点标识、值、质量、来源时间、接收时间及时间来源；时间值必须带时区。质量值集合为 GOOD、BAD、UNCERTAIN。具体采样时间的 UTC 转换不能仅凭类型构造假定自动完成。

**R02-4 写入结果。**写入结果集合为 `CONFIRMED_SUCCESS`、`CONFIRMED_FAILURE`、`UNKNOWN`。`UNKNOWN` 表示证据不足，不等于操作未执行。底层协议响应仅证明对应协议层事实，不代表业务控制策略已满足。

**R02-5 能力适配语义。**协议 Driver 仅返回操作支持能力和底层可验证事实。批量读写属于协议原生批量时声明相应能力；未经声明不得悄悄拆成多个单点操作。订阅/监听句柄由创建方持有并释放；健康状态与连接开启状态不可互换。

**R02-6 业务决策归属。**采集周期、写入授权、命令幂等、业务重试、设备间并发、命令状态机和最终裁决均由 Collector、Commander 等调用模块负责；Core 只提供安全的协议通信操作与事实结果。

**R02-7 协议结构化配置契约。**设备/协议点表参数均由 Configuration 正式类型化 DTO 交付，Core Driver 仅校验协议能力、地址和参数合法域。首选库固定为 pyads、pymodbus 和 hat-drivers（第 8.1 节）；UR-01 校验配置闭包，不解释或发布业务配置。

#### 1.1.2.4 关键约束

- **能力正确性：**七类能力的声明与行为一致；不支持的调用须得到可辨别异常。
- **I/O 安全：**断连、超时、取消和关闭时不得误判仍在执行的底层 I/O 已完成；句柄及连接必须具备明确释放机制。
- **结果正确性：**读回样本与请求点标识对应；写入 `UNKNOWN` 不得降级为确认成功或确认失败。
- **资源边界：**所有单次操作及点表更新均有整体 Deadline；连接、超时及并发由调用方显式配置或由具体 Driver 的公开默认值确定；Core 不代替业务模块定义全局设备调度额度。一次性读写不提供业务取消接口，持续订阅和监听采用独立停止/注销句柄。

#### 1.1.2.5 可配置参数

连接端点、协议选项、正有限超时、点表及操作资源预算由调用方指定；仅声明驱动实际支持的能力。

#### 1.1.2.6 异常及处理

<p class="table-caption">表 1-5 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CORE-UR02-E01 | 输入与契约 | 不支持所请求原生协议操作 | 返回不支持能力，禁止暗中改用轮询或逐点操作 | 选择受支持的驱动/能力 | `CORE-SC-003-E01` |
| CORE-UR02-E02 | 资源与恢复 | 写入超时、底层 I/O 结束状态不明 | 返回 UNKNOWN，不误判成功或失败 | 由业务拥有者核实设备后裁决 | `CORE-SC-003-E02` |


### 1.1.3 UR-03 通用非侵入式横切能力

#### 1.1.3.1 基本信息与触发方式

<p class="table-caption">表 1-6 UR-03 基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| Requester | 各业务模块的进程入口、通信边界与基础设施装配层 |
| Trigger | Lifecycle：进程启动、关闭及横切组件装配；Request/Message：请求、事件或协议调用穿过已装配边界；Exception：边界捕获异常 |
| Input | 显式启用项、日志/指标/追踪配置、采样参数、传播上下文；不要求传入业务配置对象 |
| Response | 运行在边界上的处理器、拦截器或适配器；业务接口原有返回值及异常语义保持不变 |
| Destination | 调用方指定的日志、指标、追踪输出目标（如有） |
| Output | 非侵入式日志、指标、追踪与异常观测数据；不输出未经业务定义的审计事件 |

#### 1.1.3.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([进程入口初始化]) --> B[/横切机制配置/]
 B --> C["装配日志处理器、指标/追踪适配器及拦截器"]
 C --> D([业务请求进入原有调用链])
 D --> E["边界机制采集并传播上下文"]
 E --> F["执行原有业务逻辑"]
 F --> G["边界记录结果或异常并上报"]
 G --> H[/返回原有结果或异常/]
 H --> Z([结束])
```
<p class="figure-caption">图 1-3 非侵入式横切能力流程</p>

#### 1.1.3.3 业务规则

**R03-1 非侵入式接入。**横切功能优先通过 Python Logging 的 Handler/Filter/Formatter、装饰器、gRPC Interceptor、中间件、适配器包装及 OpenTelemetry 标准接入。应由进程入口或基础设施装配层完成配置；不得要求业务函数散布统一采集、上报或传播代码。

**R03-2 职责范围。**Core 提供日志、指标、追踪、请求关联和异常观测的**公共接入及传播机制**，不定义业务指标公式、Span 业务属性、审计事件、告警阈值，也不接管调用方的业务结果裁决。业务模块可定义自有标签及语义，并通过标准机制输出。

**R03-3 可插拔与兼容。**各能力应可单独启用、停用和配置。禁用时业务接口行为不变；启用后不改变原函数签名、消息协议、异常类型、返回值及业务状态机。请求关联标识仅用于观测，不作为身份或授权依据。

**R03-4 观测契约。**通用观测出口区分 `counter`、`gauge`、`histogram` 三类指标；指标名称、标签与单位由调用模块或标准集成适配器声明，Core 不凭空生成业务 KPI。无采样时不得伪造零延迟或零错误率；追踪上下文的失效或缺失不得改变业务授权结果。时间戳使用带时区时间，持续时间使用单调计时。

**R03-5 故障隔离。**一般观测后端不可用时应通过有界队列、超时或丢弃策略隔离，不得阻塞工业通信主路径；由安全、合规或业务契约明确要求的强制性审计不属于本条普通观测的静默降级范围，应由所属模块显式处理。

#### 1.1.3.4 关键约束

- **非侵入性：**未启用横切组件时，业务调用链与返回语义不受影响；不要求业务函数直接调用埋点 API。
- **可插拔：**日志、指标、追踪及请求关联机制可独立装配；缺少可选观测后端不得导致业务模块初始化失败，除非调用方明确设置强制模式。
- **并发与保密：**关联上下文在并发请求间隔离；不记录口令、令牌或敏感配置原文，关联标识不参与鉴权。
- **资源与性能：**后台队列和出口超时须有界；采样和导出容量由调用方配置或明确文档化；不提供未经测量的性能保证。
- **横切能力边界：**现有 Logging、Request-ID、拦截器、观测装配及协议观测 Wrapper 均需保证宿主装配的非侵入、幂等、故障隔离和有界资源；验收以实际业务行为、调用上下文和失败注入核对。

#### 1.1.3.5 可配置参数

可选日志、指标、追踪与采样/队列容量由宿主在进程边界配置；不开启不产生额外业务路径。

#### 1.1.3.6 异常及处理

<p class="table-caption">表 1-7 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CORE-UR03-E01 | 输入与契约 | 观测后端中断或达到有界队列上限 | 普通观测按宿主策略隔离、丢弃或限流，不阻断主业务 | 后端恢复与队列正常 | `CORE-SC-004-E01` |
| CORE-UR03-E02 | 资源与恢复 | 上下文缺失、敏感内容或相关标识异常 | 隔离并脱敏，不改变原业务鉴权和异常结果 | 正确上下文恢复 | `CORE-SC-004-E02` |


### 1.1.4 UR-04 通用基础服务能力

#### 1.1.4.1 基本信息与触发方式

<p class="table-caption">表 1-8 UR-04 基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| Requester | Collector、Commander、Industrial Gateway、Data Generator、Sink Service 等业务模块的装配层 |
| Trigger | API：主动申请或调用公共服务；Lifecycle：初始化、停止和资源释放；Periodic：由调用方启用的健康检测周期 |
| Input | 资源容量、超时参数、连接操作、健康检查回调、关闭/恢复回调、通用数据转换请求 |
| Response | 资源句柄、检测/转换结果、公开异常或明确生命周期状态 |
| Destination | 调用方持有的资源或通信端点；不规定业务运行目标 |
| Output | 线程池/资源生命周期操作、通用健康检测与可选重连执行、基础格式转换结果 |

#### 1.1.4.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([调用方请求基础服务]) --> B[/明确服务类型和参数/]
 B --> C["验证公共约束并取得资源或服务对象"]
 C --> D{"公共操作成功?"}
 D -->|否| X[/返回公开异常/] --> Z([结束])
 D -->|是| E["按显式请求执行转换、检查或管理"]
 E --> F{"生命周期结束?"}
 F -->|是| G["释放受管理资源"] --> H[/返回结果或状态/] --> Z
 F -->|否| H
```
<p class="figure-caption">图 1-4 通用基础服务调用流程</p>

#### 1.1.4.3 业务规则

**模块边界（原约束归并）：** Core 是进程内公共库，不独立运行、部署或管理 Configuration 的 SQLite。提供引导参数读取、配置查询 gRPC Client、类型化 DTO 校验、通用单份有效配置生命周期辅助、Common 信息与状态组装、日志/指标、工业协议共享基础及数据质量处理。不得承担业务 Service 的资源初始化，也不建立长期配置缓存、持久配置版本仓库或任务状态数据库。


**R04-1 服务范围。**Core 提供不依赖具体业务配置的线程池、异步资源生命周期辅助、周期健康检查与有条件重连框架、基础异常分类及传输中立的数值约束等复用服务；Protobuf `ScalarValue` 的编解码属于 Contracts，不属于 Core。公共服务只负责机制和通用结果，不管理 Collector/Commander 等模块的业务状态。

**R04-2 显式使用。**基础服务不同于 UR-03 横切机制，允许业务模块通过公开 API 显式调用。资源由谁创建、谁关闭、失败如何传播必须明确；不能隐式创建每设备线程池或跨业务模块共享未授权状态。

**R04-3 健康检查与重连。**健康检测、关闭、连接及恢复回调由调用方注入。Core 可根据配置执行健康探测与重连动作，但不推断业务恢复完成，也不负责采集任务重建、控制命令重试、派发补偿或业务故障裁决。

**R04-4 公共服务配置。**显式线程池参数 `max_workers` 必须为正整数；重复装配相同事件循环及相同参数可复用，冲突配置必须报错。健康检测 `interval`、`health_timeout`、`connect_timeout` 必须为正有限秒数；禁用检查时不应启动定时任务。调用方注入的恢复回调只证明回调本身返回，不代表业务已恢复。

**R04-5 转换及异常。**Core 的公共类型转换和异常类别仅承载传输中立的技术事实；错误不得被转换成虚假的业务成功、失败或已执行结论。`contracts.scalar_codec` 承担 Protobuf 边界标量转换，不得反向导入 Core。Core 不成为独立 gRPC 业务服务。

**R04-6 Configuration 客户端与生效摘要辅助。**宿主启动或显式 `CommonService.ReloadConfig` 时，通过受控 Configuration 客户端一次调用 `GetServiceRuntimeConfig(service_type, service_id)`，取得同一 SQLite 读取快照装配的强类型 DTO 与**全部正式业务 View 的唯一全局** `config_hash`。Core 技术客户端可以封装请求、类型检查、超时、错误分类及不可变共享领域映射，但**不**计算新全局 Hash、不按本模块字段计算第二份 Hash、不保存 `config_revision`、不自行执行 Reload 或自动轮询。宿主校验并安全应用成功才原子更新自身生效 DTO/Hash；未成功、需要重启时保持原生效对象。只变更其他 Service 的正式 View 时全局 Hash 也可能变化，此时更新宿主全局标记仍须遵守 Common 四态，但不得无故销毁自身未变的业务资源。Commander 等其他模块独立的 `expected_revision` 不属于配置生效摘要。

#### 1.1.4.4 关键约束

- **生命周期：**线程池和其他资源的创建、重复装配、关闭均须有确定规则；同一事件循环相同配置复用、冲突配置显式拒绝；资源最终由所属宿主释放。
- **故障边界：**健康检查、超时、取消和重连异常不得隐藏；通用恢复成功不能代替业务服务恢复完成。
- **资源限制：**线程池 `max_workers` 为正整数；检查周期和超时必须为正有限秒数，非法值拒绝；其他并发容量由调用方显式提供或采用公开稳定默认值，不在 Core 内设置业务级配额。
- **接口稳定性：**对外暴露稳定的数据类型和错误契约；不建立仅为旧调用路径服务的永久兼容层。

#### 1.1.4.5 可配置参数

max_workers 为正整数；interval、health_timeout、connect_timeout 为正有限秒数；禁用健康检查不得创建周期任务。

#### 1.1.4.6 异常及处理

<p class="table-caption">表 1-9 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CORE-UR04-E01 | 输入与契约 | 非法容量/超时或同一事件循环重复装配冲突 | 拒绝创建，不留下泄漏资源 | 使用合法且一致的配置 | `CORE-SC-005-E01` |
| CORE-UR04-E02 | 资源与恢复 | 重连回调失败、取消或底层操作未结束 | 明确通用失败，不宣称业务恢复或执行结束 | 宿主复核后完成业务恢复 | `CORE-SC-005-E02` |


### 1.1.5 UR-05 通用共享领域对象

#### 1.1.5.1 基本信息与触发方式

<p class="table-caption">表 1-10 UR-05 基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| Requester | 需要交换共同数据类型的业务模块 |
| Trigger | API：构造、转换或校验共享对象；Lifecycle：模块初始化时装配共享对象 |
| Input | 标识符、设备/测点/点表/单位等通用数据，或协议无关采样值 |
| Response | 合法领域对象、转换结果或构造校验错误 |
| Destination | 不适用 |
| Output | 无外部 I/O；向调用方提供统一类型和值语义 |

#### 1.1.5.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([调用方构造或校验对象]) --> B[/共享数据参数/]
 B --> C{"满足共同数据契约?"}
 C -->|是| D["构造领域实体或值对象"] --> E[/返回稳定对象/] --> Z([结束])
 C -->|否| X[/返回类型或值错误/] --> Z
```
<p class="figure-caption">图 1-5 通用共享领域对象流程</p>

#### 1.1.5.3 业务规则

**R05-1 共享范围。**保留语义稳定且跨模块共用的标识、设备、设备类型与型号、测点与点表、单位、站点、采样标量和质量枚举等基础数据定义；特定对象是否属于 Core，以**定义是否依赖具体业务流程或配置策略**为依据，不以使用方数量作为唯一依据。

**R05-2 规则范围。**Core 仅校验共享数据对象自身的结构、不变量、基础类型及单位转换等通用约束。设备模型与采集任务如何关联、配置如何生效、控制命令如何审核，不属于共享数据对象的通用规则。

**R05-3 稳定性标准。**仅当字段含义、单位、构造不变量在至少两个业务上下文中相同且不包含业务调度、重试、派发或配置生效决策时，才将对象纳入 Core。单纯被多个模块 import 不构成纳入理由；涉及协议报文字段的实体应优先以协议中立值对象对外表达。

**R05-4 业务对象边界。**采集任务、控制命令、Sink/Delivery 派发配置等业务模型应由对应模块或独立契约层定义；迁移历史模型前须检查全部调用方，不能为保持旧导入路径无故增加长期兼容层。

**R05-5 共享领域对象契约。**Quantity、Unit、BusinessPoint、DeviceModel、PointTable 的持久权威为 Configuration 的正式 View；Core 只提供共享技术类型、不可变视图与独立验证，不维护配置数据权威。

#### 1.1.5.4 关键约束

- **一致性：**同一基础对象在不同模块使用时应具有相同字段类型和数值含义；非法标识及类型必须稳定报错。
- **独立性：**领域对象不应持有协议连接、文件路径默认值、网络客户端或业务服务状态。
- **可维护性：**迁移共享类型时必须同步核查全部调用方、测试及公开导出，禁止留下两个语义相同且并行维护的定义。

#### 1.1.5.5 可配置参数

共享对象无独立运行配置。标识、单位、质量、时间和类型约束取正式领域语义；不引入默认站点或业务调度策略。

#### 1.1.5.6 异常及处理

<p class="table-caption">表 1-11 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CORE-UR05-E01 | 输入与契约 | 字段类型、单位或对象不变量非法 | 构造失败，不产生半有效对象 | 修正数据并复核来源 | `CORE-SC-006-E01` |
| CORE-UR05-E02 | 资源与恢复 | 模块边界出现相同名称不同语义的对象 | 拒绝未经审查的双重定义，归属按稳定业务中立语义裁决 | 完成调用方与契约对齐 | `CORE-SC-006-E02` |


### 1.1.6 UR-06 通用通信链路诊断

#### 1.1.6.1 基本信息与触发方式

<p class="table-caption">表 1-12 UR-06 基本信息与触发方式</p>

| 字段 | 内容 |
|---|---|
| Requester | CLI、运维工具以及各业务服务 |
| Trigger | API：请求网络、传输、协议健康、点读取或性能检查；Periodic：宿主可按自定周期调用健康检查；State：宿主发现链路异常后发起诊断 |
| Input | 显式网络目标、端口、协议驱动或协议连接参数、测点集合、超时及样本次数 |
| Response | 结构化诊断结果，含状态、阶段、诊断证据或明确异常 |
| Destination | 被诊断的主机、端口、工业设备（按请求需要） |
| Output | 必要的只读系统查询、TCP 探测或受控工业协议读操作；不得自动执行业务写入 |

#### 1.1.6.2 业务流程

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([调用方发起链路诊断]) --> B[/显式目标及诊断范围/]
 B --> C["执行所请求的分层检查"]
 C --> D{"是否有足够证据确认结果?"}
 D -->|是| E[/返回通过、失败或警告及证据/] --> Z([结束])
 D -->|否| F[/返回 UNKNOWN 或明确异常/] --> Z
```
<p class="figure-caption">图 1-6 通用通信链路诊断流程</p>

#### 1.1.6.3 业务规则

**R06-1 分层范围。**诊断对象包括网络接口、路由、本机监听端口、目标 TCP 连通性、适用的防火墙规则证据、协议连接/健康状态、协议测点读操作以及受控只读通信性能测试。各项诊断可独立调用，不强制从固定配置目录加载设备定义。

**R06-2 结果模型。**诊断状态的封闭集合为 `PASS`、`FAIL`、`WARNING`、`UNKNOWN`、`SKIPPED`；结果应包括目标、状态、诊断类别、可检索的故障发现和适用证据。`UNKNOWN` 用于证据不足，不能等同 `PASS`。本机防火墙静态规则不能单独证明实际业务流量可达。

**R06-3 检测方式。**协议健康可按具体 Driver 的实现采用主动或被动检测；`is_open()` 只反映本地状态，不能据此宣称远端设备可正常交换数据。通信基准测试必须明确请求次数、样本数、操作耗时与失败口径；没有测量结果时不得输出虚构速率。

**R06-4 可重复诊断。**可复用诊断接口以显式 `(endpoint, protocol, options, point_table)` 或已经装配好的 Driver 为输入；允许宿主先以自身规则读取配置后再调用 Core。不得强制传入配置根目录、设备 ID 或站点 ID。`SKIPPED` 表示调用方明确跳过或运行环境不具备前置条件，不等同检测成功。

**R06-5 处置归属。**Core 只返回诊断事实及通用检测结果；跨 Collector、Commander、Sink Service 等模块的端到端链路串联、告警升级、自动恢复与运维操作由业务模块或 CLI 编排。

#### 1.1.6.4 关键约束

- **安全：**默认诊断不下发控制写指令、不修改防火墙规则、不接管生产协议连接；主动探测必须使用调用方明确指定的目标。
- **资源控制：**探测次数、扫描端口数、并发和超时应可由调用方设置，并对无效输入明确拒绝；现有 CLI 的网络扫描最多 128 个端口、并发最多 16，协议基准测试最多 200 个不同测点及 200 次采样，这些为当前入口的能力上限，不代表所有目标诊断适配器已统一；进程、连接及协议诊断句柄在结束或异常时必须释放。
- **证据准确性：**将超时、网络失败、协议失败和证据不足区分表达；不得将被动检查结果表述为主动握手成功。
- **非耦合：**诊断接口只接收明确目标、协议及权限，不读取业务配置文件，也不得强制调用方提供额外业务设备 ID 才能诊断一个已知协议端点。

#### 1.1.6.5 可配置参数

请求目标、协议、次数、并发、超时和探测点由调用方显式给定；不默认进行端口扫描或设备写入。

#### 1.1.6.6 异常及处理

<p class="table-caption">表 1-13 异常及处理（异常 ID、类型）</p>

| 异常 ID | 类型 | 触发条件 | 处置及业务影响 | 恢复条件 | 用例关联 |
|---|---|---|---|---|---|
| CORE-UR06-E01 | 输入与契约 | 主机/协议不可达、证据不足 | 区分 FAIL 与 UNKNOWN，不虚报 PASS | 再次以可验证证据诊断 | `CORE-SC-007-E01` |
| CORE-UR06-E02 | 资源与恢复 | 探测超限、非法目标或需控制写操作 | 拒绝越界请求；释放已分配的诊断句柄 | 使用合法只读目标与限制 | `CORE-SC-007-E02` |



## 1.2 功能需求

<p class="table-caption">表 1-14 功能需求与原始需求</p>

| 类别 | 编号 | 可核验要求 | 来源 |
|---|---|---|---|
| 功能 FR | FR-01 | 支持 Configuration 正式类型化 DTO 的无副作用验证与不可变共享领域构造，禁止自身持久化 | UR-01 |
| 功能 FR | FR-02 | 设备/点表内容语义身份确定性复算，输入/引用/类型/单位不合法时明确拒绝 | UR-01、UR-05 |
| 功能 FR | FR-03 | 通过显式协议能力声明实现工业通信，不支持操作必须拒绝 | UR-02 |
| 功能 FR | FR-04 | 提供边界装配的日志、指标、追踪、请求关联和异常观测 | UR-03 |
| 功能 FR | FR-05 | 提供线程池、Watchdog、生命周期、转换和公共异常的显式服务 | UR-04 |
| 功能 FR | FR-06 | 提供跨模块语义稳定、与业务流程无关的领域类型 | UR-05 |
| 功能 FR | FR-07 | 按显式目标执行网络、传输及协议只读诊断并返回结构化证据 | UR-06 |


## 1.3 性能需求

<p class="table-caption">表 1-15 性能需求与原始需求</p>

| 类别 | 编号 | 可核验要求 | 来源 |
|---|---|---|---|
| 性能 PR | PR-01 | 对外 I/O 均有可配置的正数超时；线程池容量为显式正整数；多端点扫描并发/次数有限 | UR-02、UR-04、UR-06 |
| 性能 PR | PR-02 | 普通观测出口有界队列或同步限流策略，失败不无限累积；数值验收须单列负载基准 | UR-03 |


## 1.4 可靠性需求

<p class="table-caption">表 1-16 可靠性需求与原始需求</p>

| 类别 | 编号 | 可核验要求 | 来源 |
|---|---|---|---|
| 可靠性 RR | RR-01 | 配置 DTO 或 Hash 校验失败不得改变原生效对象与摘要；纯函数无持久副作用 | UR-01 |
| 可靠性 RR | RR-02 | 超时、取消、写入未知与会话关闭的物理事实不得误判为已完成 | UR-02、UR-04 |
| 可靠性 RR | RR-03 | 无观测后端情况下普通业务行为保持不变，异常不反向改变业务结果 | UR-03 |


## 1.5 安全需求

<p class="table-caption">表 1-17 安全需求与原始需求</p>

| 类别 | 编号 | 可核验要求 | 来源 |
|---|---|---|---|
| 安全 SR | SR-01 | 拒绝无效 DTO、非法引用、非有限数值及越权业务身份；诊断不泄露秘密字段 | UR-01 |
| 安全 SR | SR-02 | 诊断不得暗中写设备点或改防火墙；请求关联 ID 不用于鉴权 | UR-03、UR-06 |


## 1.6 横切能力需求

<p class="table-caption">表 1-18 横切能力需求与原始需求</p>

| 类别 | 编号 | 可核验要求 | 来源 |
|---|---|---|---|
| 横切 CR | CR-01 | 横切能力可独立装配、启停、隔离并发上下文，不入侵业务函数 | UR-03 |
| 横切 CR | CR-02 | Core 基础通用层不持有服务专属配置语义、业务状态机、调度策略及业务 KPI；共享配置语义仅由 `core.configuration` 承担 | UR-01～UR-06 |


## 1.7 总—分一致性检查

<p class="table-caption">表 1-19 总—分一致性检查与原始需求</p>

| 类别 | 编号 | 可核验要求 | 来源 |
|---|---|---|---|
| 一致性 | — | UR-04 所需线程池、Watchdog、资源管理由 FR-05 和 CORE-SC-005 覆盖，不另建 BR 需求类别 | UR-04 |


FR/PR/RR/SR/CR 均以上述六项 UR 为唯一来源，并通过 CORE-SC-001～007、CORE-TC-01～04 验证；分类需求与异常的双向追溯详见第 10.4 节。

# 2. 用例视图

**协议发送。** 协议客户端只接受点、值及可选的最终提交检查，不依赖控制应用或模拟服务。Modbus 在实际请求任务内、ADS 在阻塞工作线程交付前、IEC104 在选择后执行前复核截止。已过期且未交付须明确返回未发送。不可确定是否已交付时保留未知状态。回显按线路编码及原控制对象匹配，禁止以宽松浮点误差接受相邻编码。

**本阶段验收约定**

模块与联合软件资格使用独立进程的 Modbus TCP、ADS/AMS 和 IEC 104 对端，核查线上报文、独立读回、断线与重连。仅实体设备可执行的用例显式选择，未运行单列 HARDWARE_NOT_RUN。任何软件入口均不得默认启用现场写操作。

## 2.1 系统上下文图

**控制与恢复约束。** 三协议共用同一写结果契约。Modbus 校验事务及地址响应，ADS 核对请求结果，IEC104 依控制规约核对执行应答，选择成功不能冒充执行成功。禁止以本地回显替代独立遥测。

控制归档发端按实例分配单调序号。停机记录 produced、confirmed、dropped，部分重试只对最终 stored 或 duplicate 计一次确认。隔离联验可显式设置 WIND_HUB_TRACE_LOG_ACK=1 记录每批序号和确认状态，默认关闭。不得记录凭据或控制载荷。末序缺失或对账不全不能判定完整。

Core 面向的直接参与者是**使用公开 Python API 的宿主进程或独立测试进程**。Configuration Service 的业务配置权威不属于 Core；只有在跨模块验收中，宿主通过 Configuration RPC 获取正式 DTO/全局 Hash。Core 的工业协议 Client 使用设备端点；观测与诊断各自拥有技术出口。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 H["E1 宿主/独立测试进程"] --> CORE["Core：纯共享领域能力、Driver、观测、诊断与资源辅助"]
 CORE <--> DEV["E2 工业协议对端"]
 CORE <--> NET["E3 受控诊断端点"]
 CORE --> OBS["E4 观测出口"]
 H <--> CFG["E5 Configuration（仅宿主跨模块访问）"]
```

<p class="figure-caption">图 2-1 Core 与调用方、协议环境及配置权威边界</p>

Core 测试既可由 pytest Fixture 在一个独立 Python 进程中创建/释放资源，也可由真实业务模块装配；两者共用相同的公开 API 和资源关闭契约。


**Level 0 数据流与宿主边界**：以下 DFD 是本节业务上下文图的展开，独立 Core 不拥有 Configuration 访问或业务进程状态。

Core 是可由宿主进程或独立测试进程直接调用的 Python 公共库。无自己的服务端 gRPC、健康端口、系统进程或配置数据库；Level 0 图仅画真实边界，不把宿主的 Configuration 读取误认为 Core 拥有的业务数据库。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 E1["E1 宿主或独立测试进程"] <-->|"类型化DTO/领域模型、协议调用、资源句柄与结果"| P0(("P0 Core 进程内库"))
 P0 <-->|"协议请求、原生确认、通知与结果"| E2["E2 ADS/Modbus/IEC104 端点"]
 P0 <-->|"受控只读探测与证据"| E3["E3 网络诊断目标"]
 P0 -->|"有界日志/指标/Trace"| E4["E4 观测出口"]
```

<p class="figure-caption">图 2-2 Core Level 0 系统上下文 DFD</p>

## 2.2 业务场景与完整用例


Core 由宿主模块使用，不是独立业务 gRPC 服务。七条已定义操作场景归并为四个完整业务目标；UR—UC 是多对多关系。各场景的活动图与输入、结果、异常在第 2.2 节展开。

<p class="table-caption">表 2-1 业务目标与最小用例集（UC、完整业务目标）</p>

| UC | 完整业务目标 | 关联 UR | 场景 SC |
|---|---|---|---|
| `CORE-UC-01` | 构造、校验与交换共享配置及领域数据 | UR-01、UR-05 | `CORE-SC-001`、`CORE-SC-002`、`CORE-SC-006` |
| `CORE-UC-02` | 完成授权的工业通信及其链路诊断 | UR-02、UR-06 | `CORE-SC-003`、`CORE-SC-007` |
| `CORE-UC-03` | 在宿主进程装配可靠的观测设施 | UR-03、UR-04 | `CORE-SC-004`、`CORE-SC-005` |
| `CORE-UC-04` | 使用并收敛通用并发与重连资源 | UR-04、UR-02 | `CORE-SC-005`、`CORE-SC-003` |





### 2.2.1 UC-01 构造、校验与交换共享配置及领域数据

**完整业务目标：**构造、校验与交换共享配置及领域数据。关联需求和完整用例身份见表 2-1；正常、边界、异常、恢复均以如下 SC 为判据，不允许仅凭主路径通过即判断用例通过。

#### 2.2.1.1 CORE-SC-001 验证结构化 DTO 并构造共享领域对象

**前置条件：**使用正式 Configuration 类型化 DTO，或由独立 Core 测试直接构造的等价内存对象；无需启动任意业务服务进程。**触发：**API。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["提供 DTO/设备/点表/单位关系"] --> B["Core 校验完整性及协议/量纲"]
 B --> C{"全部有效？"}
 C -->|是| D["构造不可变 SharedDomainSnapshot"]
 D --> E["复算内容身份且不修改输入"]
 C -->|否| F["稳定拒绝并返回字段与引用错误"]
```

<p class="figure-caption">图 2-3 CORE-SC-001 强类型对象校验</p>

<p class="table-caption">表 2-2 CORE-SC-001 主/异常路径</p>

| 分支 | 输入与触发 | 可观察输出及后置条件 |
|---|---|---|
| 正常 | 合法设备、点表、业务点、单位 DTO | 共享领域快照引用闭合，不更改入参 |
| 边界 | 空设备集合、不同型号复用同一业务点 | 明确合法/非法规则，身份确定性 |
| CORE-SC-001-E01 | 无效关联/量纲/协议值 | 明确拒绝，无部分领域视图被发布 |
| CORE-SC-001-E02 | 全局 Hash 缺失、格式非法或响应对象与请求 Service 身份冲突 | Core 仅拒绝可直接识别的契约异常，不复算全部正式 View Hash；宿主已有快照保持 |



#### 2.2.1.2 CORE-SC-002 计算局部内容身份并校验全局 Hash 传递边界

**前置条件：**已验证的正式 RuntimePointTable、RuntimeDevice 对象和由 Configuration 提供的外部全局 `config_hash`。**触发：**API。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["同一设备/点表输入重复调用"] --> B["Core 计算独立语义身份"]
 B --> C{"语义内容变化？"}
 C -->|否| D["身份稳定"]
 C -->|是| E["语义身份随实际内容改变"]
 D --> F["原样传递 Configuration 全局 Hash，不自行生成"]
 E --> F
```

<p class="figure-caption">图 2-4 CORE-SC-002 语义身份与全局 Hash 分离</p>

<p class="table-caption">表 2-3 CORE-SC-002 正常、边界与异常验证</p>

| 分支 | 输入与行为 | 预期 |
|---|---|---|
| 正常 | 相同设备、点表内容执行两次 | 两次 `pt_` / `dev_` 身份一致 |
| 边界 | 同一 Service 参数不变，但其他业务 View 变化 | Configuration 全局 Hash 可变；Core 不改变领域语义身份 |
| 异常 | 非法数值/引用不闭合 | 拒绝，不生成看似有效的身份 |
| 独立可测 | 以内存 DTO 调用两次 | 不依赖 Configuration 进程、宿主业务模块或宿主 Common |



#### 2.2.1.3 CORE-SC-006 构造及传递共享领域对象

**前置条件：**双方使用同一稳定通用类型契约。**触发：**API。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([业务模块提供通用字段]) --> B["校验类型和不变量"] --> C{"是否合法?"}
 C -->|是| D[/返回稳定数据对象/] --> Z([结束])
 C -->|否| E[/构造或值错误/] --> Z
```
<p class="figure-caption">图 2-5 CORE-SC-006 共享对象</p>

<p class="table-caption">表 2-4 CORE-SC-006 使用场景及结果</p>

| 场景 | 行为 | 输出/后置条件 |
|---|---|---|
| 主路径 | 构建设备、点表、标识、采样值等 | 可跨模块传递的稳定类型和值语义 |
| 异常 | 标识、单位、质量或类型不合规 | 通用验证失败；不触发业务动作 |



### 2.2.2 UC-02 完成授权的工业通信及其链路诊断

**完整业务目标：**完成授权的工业通信及其链路诊断。关联需求和完整用例身份见表 2-1；正常、边界、异常、恢复均以如下 SC 为判据，不允许仅凭主路径通过即判断用例通过。

#### 2.2.2.1 CORE-SC-003 通过统一协议接口与工业设备通信

**前置条件：**调用方明确协议、端点、选项和点地址；自行确定业务操作时机、权限及调度策略。**触发：**API、协议消息。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([创建 Driver]) --> B["声明支持能力"] --> C{"支持请求操作?"}
 C -->|否| X[/不支持能力错误/]
 C -->|是| D["连接并执行协议 I/O"] --> E{"取得协议证据?"}
 E -->|是| F[/样本、结果或句柄/]
 E -->|否| G[/明确失败或 UNKNOWN/]
 X --> H["按所有权释放资源"]
 F --> H
 G --> H
 H --> Z([结束])
```
<p class="figure-caption">图 2-6 CORE-SC-003 工业协议通信</p>

<p class="table-caption">表 2-5 CORE-SC-003 使用场景及结果</p>

| 场景 | 行为 | 输出/后置条件 |
|---|---|---|
| 主路径 | 已声明能力的读写/监听/订阅 | 对应协议事实、样本或可关闭句柄 |
| 异常 E1 | 调用未声明能力 | 明确拒绝，不静默用另一种操作模拟 |
| 异常 E2 | 网络超时、取消、写入结果不明 | 保留协议事实或 `UNKNOWN`，不伪造业务结论 |
| 退出 | 操作正常、异常或取消 | 资源创建者（宿主或 pytest Fixture）释放句柄/连接；Driver 不擅自下达业务重试 |


#### 2.2.2.2 CORE-SC-007 诊断明确指定的通信端点

**前置条件：**宿主明确诊断目标、范围、超时及允许的只读操作。**触发：**API、运维请求。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([指定网络/协议目标]) --> B["执行有界只读检测"] --> C{"证据充分?"}
 C -->|是| D[/PASS/FAIL/WARNING及证据/]
 C -->|否| E[/UNKNOWN或明确错误/]
 D --> F["关闭诊断自有资源"] --> Z([结束])
 E --> F
```
<p class="figure-caption">图 2-7 CORE-SC-007 通信诊断</p>

<p class="table-caption">表 2-6 CORE-SC-007 使用场景及结果</p>

| 场景 | 行为 | 输出/后置条件 |
|---|---|---|
| 主路径 | 网络、TCP、协议健康和可选测点读取 | 结构化诊断状态、证据和指标 |
| 边界 | 静态防火墙证据不能判定真实流量 | `UNKNOWN` 而非推断 `PASS` |
| 异常 | 超时、权限不足、协议不可达 | `FAIL`、`UNKNOWN` 或公开错误，按证据区分 |







### 2.2.3 UC-03 在宿主进程装配可靠的观测设施

**完整业务目标：**在宿主进程装配可靠的观测设施。关联需求和完整用例身份见表 2-1；正常、边界、异常、恢复均以如下 SC 为判据，不允许仅凭主路径通过即判断用例通过。

#### 2.2.3.1 CORE-SC-004 在进程边界装配非侵入式观测

**前置条件：**宿主或独立测试 Fixture 决定启用哪些观测机制，提供导出和采样配置。**触发：**生命周期、请求边界、异常。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([宿主装配]) --> B["配置 Handler/Interceptor/包装器"]
 B --> C["原业务调用进入边界"] --> D["关联上下文及观测"] --> E["返回原结果或传播原异常"]
 D --> F{"观测出口异常?"}
 F -->|是| G["有界隔离、报告或丢弃"]
 F -->|否| H["异步/受控导出"]
 G --> Z([观测结束])
 H --> Z
```
<p class="figure-caption">图 2-8 CORE-SC-004 观测机制装配</p>

<p class="table-caption">表 2-7 CORE-SC-004 使用场景及结果</p>

| 场景 | 行为 | 输出/后置条件 |
|---|---|---|
| 主路径 | 按需启用日志、指标、追踪、关联 | 业务函数不增加侵入性依赖，返回及异常语义不变 |
| 边界 | 禁用单个组件或全部组件 | 业务行为不受影响 |
| 异常 | 普通观测出口不可用 | 有界降级，不能阻塞工业通信主路径 |



### 2.2.4 UC-04 使用并收敛通用并发与重连资源

**完整业务目标：**使用并收敛通用并发与重连资源。关联需求和完整用例身份见表 2-1；正常、边界、异常、恢复均以如下 SC 为判据，不允许仅凭主路径通过即判断用例通过。

#### 2.2.4.1 CORE-SC-005 显式使用通用基础服务

**前置条件：**宿主或独立测试 Fixture 提供资源容量、超时、回调和所有权。**触发：**API、生命周期或明确配置的周期。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([宿主申请基础服务]) --> B["校验容量与参数"] --> C{"合法且可装配?"}
 C -->|否| X[/配置冲突或参数错误/]
 C -->|是| D["线程池/健康检查/转换操作"] --> E["宿主关闭或取消"] --> F["由创建者释放所属资源"]
 X --> Z([结束])
 F --> Z
```
<p class="figure-caption">图 2-9 CORE-SC-005 基础服务</p>

<p class="table-caption">表 2-8 CORE-SC-005 使用场景及结果</p>

| 场景 | 行为 | 输出/后置条件 |
|---|---|---|
| 主路径 | 显式装配容量、调用公共服务 | 返回技术结果或句柄，业务规则不被修改 |
| 边界 | 同循环同参数重复装配 | 按公开规则复用，不重复创建池 |
| 异常 | 冲突配置、回调失败、取消 | 明确上报；资源最终由宿主或独立 Fixture 释放 |


## 2.3 关键业务交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
 participant H as 宿主业务进程
 participant CFG as Configuration
 participant C as Core 基础能力
 participant P as 工业协议 Driver
 participant O as 观测出口
 H->>CFG: GetServiceRuntimeConfig(service_type, service_id)
 CFG-->>H: 类型化 DTO + 全局 config_hash
 H->>C: 校验/共享领域快照/装配技术资源
 C-->>H: 纯技术结果，不改变业务配置权威
 H->>H: 按本模块 Common.ReloadConfig 安全应用
 opt 业务需要工业通信
  H->>P: 创建 Session，使用声明能力
  P-->>H: 样本/ACK/UNKNOWN
 end
 H->>C: 进程边界观测/主动诊断
 C-->>O: 限额日志、指标、Trace
```

<p class="figure-caption">图 2-10 Core、宿主与 Configuration 协作边界</p>

## 2.4 用例覆盖检查


<p class="table-caption">表 2-9 异常与场景分支追溯（需求异常、归属 SC）</p>

| 需求异常 | 归属 SC | 验收对象 |
|---|---|---|
| `CORE-UR01-E01` | `CORE-SC-001-E01` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR01-E02` | `CORE-SC-001-E02` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR02-E01` | `CORE-SC-003-E01` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR02-E02` | `CORE-SC-003-E02` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR03-E01` | `CORE-SC-004-E01` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR03-E02` | `CORE-SC-004-E02` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR04-E01` | `CORE-SC-005-E01` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR04-E02` | `CORE-SC-005-E02` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR05-E01` | `CORE-SC-006-E01` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR05-E02` | `CORE-SC-006-E02` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR06-E01` | `CORE-SC-007-E01` | 指定输入、故障注入、结果和资源收敛分别观察 |
| `CORE-UR06-E02` | `CORE-SC-007-E02` | 指定输入、故障注入、结果和资源收敛分别观察 |



**场景设计目标：**4 条归并 UC、7 条稳定 SC、12 条 UR 异常，允许 UC、UR、ST 多对多关联；协议能力逐操作的 60 条技术验收保留在第 10 章。
# 3. 逻辑视图

## 3.1 模块设计（含 Level 1 DFD）

### 3.1.1 组件及 Level 1 DFD

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 E1["E1 宿主或独立测试进程"]
 E2["E2 协议对端"]
 E3["E3 诊断端点"]
 E4["E4 观测后端"]
 subgraph C["Core 公共库"]
 direction TD
 P1["P1 TypedConfigValidator"]
 P2["P2 SharedDomainMapper"]
 P3["P3 ProtocolDriver"]
 P4["P4 Crosscutting"]
 P5["P5 ResourceHelpers"]
 P6["P6 Diagnostic"]
 D1[("D1 协议 Session/订阅/本地资源状态")]
 P3 <--> D1
 P5 --> D1
 P1 --> P2
 end
 E1 <-->|"类型化配置与校验结果"| P1
 E1 <-->|"对象与语义身份"| P2
 E1 <-->|"协议调用/结果"| P3
 P3 <-->|"原生设备数据/确认"| E2
 E1 <-->|"观测装配"| P4
 P4 -->|"限额出口数据"| E4
 E1 <-->|"显式资源/关闭"| P5
 E1 <-->|"诊断与证据"| P6
 P6 <-->|"只读探测"| E3
```

<p class="figure-caption">图 3-1 Core Level 1 DFD 与运行时资源边界</p>

<p class="table-caption">表 3-1 Level 0/1 边界流平衡、输入输出及所有权</p>

| 外部实体 | Level 0 输入/输出 | Level 1 处理 | 业务及生命周期权威 |
|---|---|---|---|
| E1 宿主/独立测试 | 类型化数据、纯结果、协议调用、句柄 | P1～P6 | 宿主生产配置与资源；测试进程在验收中临时扮演资源所有者 |
| E2 工业端点 | ADS/Modbus/IEC104 读写、订阅与协议证据 | P3 | 原生协议实现；写入 UNKNOWN 不冒充完成 |
| E3 诊断目标 | 有界只读探测及明确证据 | P6 | 目标不因诊断发生写控制 |
| E4 观测端 | 观测记录与失败回报 | P4 | 观测故障与业务错误隔离 |

<p class="table-caption">表 3-2 Core Level 1 组件的输入、输出、职责、持有状态及边界</p>

| 组件 | 输入 | 输出 | 核心职责 | 持有状态 | 责任边界 |
|---|---|---|---|---|---|
| P1 TypedConfigValidator | 正式类型化 DTO、关联关系 | 校验结果及明确错误 | 类型、引用与配置闭包校验 | 无，纯计算 | 不访问 SQLite、不决定宿主 Reload |
| P2 SharedDomainMapper | 设备、点表、单位与数据类型 | 不可变领域对象、内容身份 | 类型化转换及确定性语义身份 | 无，纯计算 | 不持有业务数据或配置 Hash 的权威 |
| P3 ProtocolDriver | 显式端点、点表、超时及操作 | 真实协议值、质量、确认或 UNKNOWN | 固定 ADS/Modbus/IEC104 Client Adapter | Session、订阅句柄及原生 I/O | 不提供工业 Server，不替宿主判断控制授权 |
| P4 Crosscutting | 宿主装配的日志、指标、Trace 边界 | 有界观测数据、出口故障证据 | 统一无侵入观测与故障隔离 | 观测 Handler 及配额 | 不改变业务返回值、不建立隐式 RPC |
| P5 ResourceHelpers | 线程池、Watchdog、释放请求 | 显式资源操作与错误 | 提供资源管理和安全收敛技术能力 | 宿主持有的线程池与 Watchdog 实例 | 不替宿主启动/停止业务进程 |
| P6 Diagnostic | 授权目标、时间限制及检查方案 | 只读诊断证据与 UNKNOWN | 有界主动诊断、明确证据局限 | 单次诊断临时连接 | 不触发设备控制或隐式业务恢复 |






## 3.2 领域数据模型

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
 class SharedDomainSnapshot {
  +site
  +device_models
  +point_tables
  +business_points
  +units
 }
 class DeviceModel {
  +model_id
  +device_type
 }
 class PointTable {
  +point_table_id
  +protocol
 }
 class BusinessPoint {
  +business_point_id
  +data_type
  +standard_unit
 }
 class ProtocolPoint {
  +point_id
  +address
  +source_unit
 }
 class Unit {
  +unit_id
  +quantity
 }
 SharedDomainSnapshot "1" --> "0..*" DeviceModel : references
 DeviceModel "1" --> "0..*" PointTable : uses
 PointTable "1" --> "1..*" ProtocolPoint : contains
 ProtocolPoint "1" --> "1" BusinessPoint : maps_to
 BusinessPoint "*" --> "1" Unit : unit
```

<p class="figure-caption">图 3-2 共享设备、点表、业务点与单位模型</p>

<p class="table-caption">表 3-3 领域对象权威和约束</p>

| 模型 | 数据权威 | 不变量 |
|---|---|---|
| SharedDomainSnapshot | Configuration 完整 DTO，经 Core 无副作用转换 | 只含不可变共享语义对象；Configuration 全局 Hash 由宿主生效快照持有，Core 不计算 |
| DeviceModel/PointTable | Configuration 的 dev_/inst_/pt_ 结构化关系 | 标识和协议/设备引用闭合 |
| ProtocolPoint → BusinessPoint | 一对一业务映射，允许一点多组 | 协议地址/原始值与标准业务语义分离 |
| Unit/Quantity | Configuration meta_ | 类型、比例、量纲及标准单位相容 |
| 协议 Session | 各宿主创建并拥有 | 资源及本地映射代际与全局 Hash 不混为一谈 |

## 3.3 状态机

Core 不存在统一业务运行状态。纯 DTO 校验、领域类型、语义身份及数值转换均是**无状态函数**，无需强制构造 STARTING/READY；仅具有原生资源的工业协议 Session 及订阅句柄定义实际状态机。宿主的业务生命周期及 Common 状态不在 Core 内实现。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
 [*] --> NEW
 NEW --> CONNECTING: open
 CONNECTING --> READY: 原生连接与初始点表验证完成
 CONNECTING --> FAULTED: 建连或校验失败
 READY --> UPDATING: 点表更新获取互斥权
 UPDATING --> READY: 成功或旧映射仍可用
 UPDATING --> FAULTED: 原生资源不可信
 READY --> RECONNECTING: 资源拥有者批准恢复
 RECONNECTING --> READY: 连接与映射重新确认
 RECONNECTING --> FAULTED: 无法安全恢复
 NEW --> CLOSING: close
 CONNECTING --> CLOSING: 当前建连收敛后关闭
 READY --> CLOSING: close
 UPDATING --> CLOSING: 提交事实确认后关闭
 FAULTED --> CLOSING: close
 RECONNECTING --> CLOSING: 中止恢复并收敛旧操作
 CLOSING --> CLOSED: 全部原生资源确证关闭
 CLOSING --> ISOLATED: 有界等待后仍不确定
 ISOLATED --> CLOSED: 清理及关闭事实已确认
 CLOSED --> [*]
```

<p class="figure-caption">图 3-3 受管工业协议 Session 业务状态机</p>

<p class="table-caption">表 3-4 业务状态守卫与技术完成证据</p>

| 状态/操作 | 判断依据 | 禁止推断 |
|---|---|---|
| READY | 原生连接、点表和协议能力合法 | TCP 可达不等于设备 Ready |
| UPDATING | 新点表校验、句柄提交/释放的真实阶段 | 不能把映射代次与 config_hash 混淆 |
| RECONNECTING | Watchdog 达到健康门槛并由资源拥有者准许 | 不重发 UNKNOWN 控制写 |
| CLOSING/CLOSED | 原生 I/O、回调和连接实际结束 | Python Future 取消不等于设备 I/O 已撤销 |
| ISOLATED | 原生 I/O/句柄仍未收敛或无法证明关闭 | 不得重新打开该 Session，不能冒充 CLOSED |


**状态分层与映射：**5.4 的 Session 状态机描述通信状态；6.1 的资源生命周期描述通用对象所有权，二者不是独立 Core 服务状态机。对应关系为 `NEW→CONSTRUCTED`、`CONNECTING→OPENING`、`READY/UPDATING/RECONNECTING→ACTIVE`（后二者受生命周期互斥保护）、`FAULTED→FAILED`、`CLOSING→QUIESCING`、`CLOSED→CLOSED`、`ISOLATED→ISOLATED`。无状态函数不参与状态机。

**关停与更新并发裁决：**同一 Driver 的 `connect()`、`close()`、`update_point_table()` 与 Watchdog 重连经同一生命周期互斥协调。关闭请求立即禁止新的 I/O、更新与重连；已进入提交阶段的更新先结算实际生效映射和清理证据，再执行关闭。原生 I/O 未终止时不得以 Python Future 取消推断成功关闭。隔离资源不得自动重连；宿主负责追踪清理且不得重发结果为 `UNKNOWN` 的控制写入。

## 3.4 错误类设计

<p class="table-caption">表 3-5 Core 公共错误类别及责任</p>

| 类别 | 场景 | Core 结果 | 资源所有者动作 |
|---|---|---|---|
| TypedConfigError | DTO 关系/单位/类型不合法 | 拒绝，不生成领域视图 | 修复权威 DTO，原生效配置不变 |
| ConfigDependencyError | 类型化响应和全局 Hash 无效/不可用 | 错误，不自行计算 Hash | 宿主决定重试/配置应用状态 |
| ProtocolCapabilityError | 协议库不支持请求的操作 | 明确拒绝且无线协议流量 | 宿主裁决，不做隐式多次调用 |
| ProtocolWriteUnknown | 超时、断连、取消导致写入结果未知 | UNKNOWN 与原生证据 | 宿主按设备策略查询，不盲重发 |
| SessionResourceError | Native 连接/订阅/资源未收敛 | FAULTED/残留/实际 applied | 宿主或独立测试显式隔离 |
| ObservationFailure | Logger、Metrics、Trace 出口失败 | 有界隔离/丢弃计数 | 原业务返回不改变 |
| DiagnosticUncertain | TCP/协议诊断证据不足 | UNKNOWN | 不宣称设备可控 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["Core API/Driver 发现异常"] --> B{"已发生原生外部副作用？"}
 B -->|无| C["稳定分类拒绝，不修改输入/配置"]
 B -->|可能| U["保留 UNKNOWN、Native 资源关联"]
 C --> H["返还给宿主或独立测试进程"]
 U --> H
 H --> Z["资源拥有者按所属业务/验收规则裁决"]
```

<p class="figure-caption">图 3-4 Core 错误分类与副作用边界</p>


## 3.5 组件协作

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
 participant H as 宿主业务服务
 participant CFG as Configuration Service
 participant C as Core 配置/共享领域库
 participant D as Core 协议Driver
 participant E as 外部设备
 H->>CFG: GetServiceRuntimeConfig(service_type, service_id)
 CFG-->>H: 完整类型化DTO + 同事务全局config_hash
 H->>C: 将DTO构造为不可变领域快照
 C-->>H: 不更改config_hash的验证对象
 H->>H: Common.ReloadConfig逻辑自行校验和安全切换
 alt 无改变
  H->>H: RELOAD_UNCHANGED，保留原Hash
 else 安全应用成功
  H->>H: RELOAD_APPLIED，原子更新ActiveConfig与Hash
 else 失败/需重启
  H->>H: RELOAD_FAILED/RELOAD_RESTART_REQUIRED，保留旧Hash
 end
 opt 宿主有授权的工业业务
  H->>D: connect/read/write
  D->>E: 实际协议I/O
  E-->>D: 真实响应/失败/未知
  D-->>H: 原始协议证据
 end
```

<p class="figure-caption">图 3-5 共享领域快照、Common Reload 与协议通信协作</p>

<p class="table-caption">表 3-6 组件协作与用例追溯</p>

| 协作 | Core 参与处理 | 关联场景/验收 |
|---|---|---|
| 宿主读取 Configuration | P2/P5 纯技术辅助 | CORE-SC-006，ST-14/15/28 |
| 文件读取与保存 | P1 | CORE-SC-001/002，ST-01～05 |
| 工业 Driver | P3/P5 | CORE-SC-003/005，ST-06～09/20～27/31～59 |
| 横切观测与诊断 | P4/P6 | CORE-SC-004/007，ST-10/11/16～19/29/30/60 |


Core 以 Python 包形式集成到宿主进程，不要求独立的 Core 进程、容器、监听端口、数据库或控制平面。调用方负责创建及关闭宿主进程，并明确配置文件路径、设备地址、通信参数、观测出口及资源容量。

- **配置资源：**Core 对调用方指定的数据和路径执行通用操作，不发现或解释业务配置树，不决定配置生效方式。
- **通信资源：**调用方装配协议 Driver 并选择所需能力；Core 提供明确的连接、关闭、句柄释放与错误契约。
- **横切能力：**优先使用日志 Handler/Filter、拦截器、装饰器与上下文传播，在宿主边界选择性装配，不改变业务流程。
- **基础服务：**显式调用公共服务并遵循明确的创建、使用及释放边界；不得隐式控制业务状态。
- **诊断资源：**由调用方提供诊断目标或已装配的协议接口；诊断自身创建的临时资源必须及时释放，默认不改变现场设备状态。

公共能力的失败不得被伪装为业务成功。观测类辅助功能需与业务主路径隔离；工业协议 I/O 和配置写入的错误应按公共契约报告给调用方，由调用方决定业务层面的重试、恢复或回滚。




```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
  ENV["Bootstrap"] --> CLIENT["Configuration gRPC Client"]
  CLIENT --> VALID["Typed RuntimeConfig Validation"]
  VALID --> ACTIVE["Active RuntimeConfig"]
  ACTIVE --> BUSINESS["业务 Runtime"]
  COMMON["Common Info / Status"] --> ACTIVE
  CTRL["CommonService"] --> CLIENT
  CTRL --> BUSINESS
```

<p class="figure-caption">图 3-6 Core 与业务 Runtime 的边界</p>

Core 不对不同业务的 Kafka Consumer、工业设备、Modbus/ADS Listener、模型积分器进行统一动态资源管理。资源归属和失败恢复由对应模块实现。



# 4. 进程视图

Core 是库，不允许作为单独部署的业务服务设计；图中的进程与线程**均由宿主管理**，Core 提供装配、协议 Session、线程池和观测辅助。

## 4.1 模块生命周期状态机

**适配原则：**Core 不是独立业务模块进程。无状态组件只有对象创建与垃圾回收，不设额外状态机；有资源组件（Driver、Session、Watchdog、线程池、观测 Handler）按**实例**而非按全局 Core 建立生命周期。宿主 CommonService 的 STARTING/READY/STOPPING 属于宿主，Core 只反馈原生组件健康和清理结果。

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
 [*] --> CONSTRUCTED
 CONSTRUCTED --> OPENING: 资源拥有者显式open
 OPENING --> ACTIVE: 完成原生初始化
 OPENING --> FAILED: 真实初始化错误
 ACTIVE --> QUIESCING: 资源拥有者close或replace
 FAILED --> QUIESCING: 资源拥有者close
 QUIESCING --> CLOSED: I/O和回调/句柄均完成
 QUIESCING --> ISOLATED: 资源残留或终止不确定
 CLOSED --> [*]
 ISOLATED --> CLOSED: 资源拥有者确认清理完成
 ISOLATED --> [*]: 宿主进程退出且记录残留
```

<p class="figure-caption">图 4-1 Core 有状态资源实例生命周期（非宿主进程状态）</p>

<p class="table-caption">表 4-1 组件生命周期适用性与所有者</p>

| 类别 | 生命周期模型 | 开启/释放责任 | 独立测试方式 |
|---|---|---|---|
| TypedConfigValidator、SharedDomainMapper | 无状态纯操作，不建运行状态机 | 无额外资源 | 内存对象直接调用与异常断言 |
| ADS/Modbus/IEC104 Session | CONSTRUCTED→OPENING→ACTIVE→QUIESCING→CLOSED/ISOLATED | 创建者（宿主/测试 Fixture） | 真实对端、重复关闭、故障注入 |
| Watchdog/Executor/Listener | 自有活动任务、取消、等待收敛 | 显式 owner | 监测无孤儿 Task/线程/回调 |
| Crosscutting Handler | 装配/隔离/Flush/Close | 进程组合根或独立 Fixture | 幂等注册、关闭后无重复导出 |

## 4.2 模块启动与关闭流程

### 4.2.1 冷启动流程

对于 Core 无独立进程启动：纯 API 在宿主或测试进程直接调用；需要 native 资源的 Driver、Session、Watchdog、观测 Handler 由创建者按需 open。宿主先取得有效类型化配置并完成业务授权，再调用 Core 的校验和资源装配。资源打开失败仅回收本次创建的句柄、任务与线程，不改变宿主已生效配置及其他资源。

### 4.2.2 退出流程

宿主或测试 Fixture 发起 close 时先停止新工作，然后有界等待原生 I/O、通知回调、Listener、Watchdog 和线程池收敛；确实释放后进入 CLOSED，未完成则进入 ISOLATED 并提供残留证据。Core 不自行停止宿主进程，也不宣称无期限 I/O 已完成。下图是两条流程共同的资源操作细化。


**库对象的创建不等于启动服务。**宿主将资源生命周期嵌入自身 Common 流程，独立测试 Fixture 则复现相同的公开 `open`、`close` 及异常路径；Core 不要求 `SERVICE_ID`、Configuration、Redis、NATS 或其他业务 Service 先启动才能完成单模块测试。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["宿主 Bootstrap 或独立 pytest Fixture"] --> B{"调用无状态还是资源API？"}
 B -->|纯API| C["直接构造类型化输入并校验/计算"]
 C --> D["断言返回与输入不变"]
 B -->|资源API| E["创建Driver/Session/Handler，注入对端或测试端点"]
 E --> F["open/connect：严格校验配置、原生资源"]
 F --> G{"可用？"}
 G -->|否| H["明确失败，回收已分配资源"]
 G -->|是| I["执行读写、订阅、诊断、观测等操作"]
 I --> J["owner发出close，停止新操作"]
 J --> K["有界结束I/O、Task、Native回调与线程"]
 K --> L{"资源确实收敛？"}
 L -->|是| M["CLOSED，测试/宿主确认无泄漏"]
 L -->|否| N["ISOLATED，报告残留/UNKNOWN，不伪称关闭"]
 H --> K
```

<p class="figure-caption">图 4-2 Core 资源创建/运行/关闭——生产与独立测试共用</p>

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
 participant H as 宿主运行时
 participant CFG as Configuration Service
 participant C as Core 公共能力
 participant D as Core 受管Driver
 H->>CFG: GetServiceRuntimeConfig
 CFG-->>H: 业务DTO + config_hash
 H->>C: 校验与构造共享领域对象
 C-->>H: 无副作用纯结果
 H->>D: 创建并打开必要会话
 D-->>H: READY/明确失败
 H->>H: 业务 Common 状态机和配置安全应用
 Note over H,D: STOPPING/Reload由宿主负责
 H->>D: close并排空在途原生操作
 D-->>H: CLOSED/ISOLATED及真实证据
```

<p class="figure-caption">图 4-3 宿主生命周期调用 Core 的责任边界</p>


## 4.3 运行时执行单元与任务映射

Core 没有常驻进程与全局 Event Loop；下图给出**两种互不依赖的装配方式**：生产环境由宿主 Service 驱动，单模块验收由 pytest 启动独立进程。Core 公共 API、第三方库与资源生命周期契约完全相同。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 subgraph PROD["生产宿主进程（Collector/Commander/Gateway/...）"]
  PT["主线程 T01 / asyncio Event Loop（宿主）"]
  PC1["C01 宿主配置 DTO 验证 / Core SharedDomain 纯函数"]
  PC2["C02 宿主协议任务 / Core ProtocolDrivers"]
  PC3["C03 宿主健康与订阅任务 / Core Watchdog"]
  PC4["C04 宿主诊断和观测 / Core Crosscutting"]
  PX["T02+ 受控线程池：pyads 同步 Native I/O"]
  PT --> PC1
  PT --> PC2
  PT --> PC3
  PT --> PC4
  PC2 --> PX
 end
 subgraph TEST["独立测试进程（仅 pytest + Core）"]
  TT["主线程 T01 / pytest asyncio Event Loop"]
  TC1["Fixture A：内存正式 DTO -> Core SharedDomain"]
  TC2["Fixture B：Core Driver/Session -> 独立协议对端"]
  TC3["Fixture C：Core Watchdog/Observable/Diagnostic"]
  TX["受管线程池：pyads 同步 Native I/O"]
  TT --> TC1
  TT --> TC2
  TT --> TC3
  TC2 --> TX
 end
 DEV["工业协议独立对端或 PLC"] <--> PC2
 DEV <--> TC2
```

<p class="figure-caption">图 4-4 Core 生产宿主与独立测试进程中的线程/协程任务映射</p>

<p class="table-caption">表 4-2 两种运行载体及责任划分</p>

| Core 能力 | 宿主运行方式 | 独立测试方式 | 不变量 |
|---|---|---|---|
| 配置 DTO 和共享领域 | 在宿主调用路径直接执行纯函数 | 测试直接用内存 DTO，不调用其他服务 | 无网络/磁盘副作用，语义身份可复算 |
| pyads Driver | 宿主 Loop + 专属 Session 锁 + 有界执行线程 | pytest Loop + Fixture 线程池 + ADS 独立对端 | Native I/O 不阻塞 Loop，取消后仍收敛 |
| pymodbus Driver | 宿主 Loop 中受保护的 AsyncModbusTcpClient | pytest Loop + 独立 Modbus Server | 不跨 Loop 共享 Client，不并发无序提交 |
| hat-drivers IEC104 | 宿主 Loop + 接收任务 + 地址请求关联 | pytest Loop + 独立 IEC104 协议实现对端 | STARTDT、COT/CA/IOA、真实超时与取消 |
| Watchdog/订阅/观测 | 宿主负责创建、装配及关闭 | Fixture 明确起停、故障注入、确认资源归零 | 不存在隐式全局服务任务 |
| Diagnostic | 显式调用受限只读诊断 | pytest 调用受控地址的本地探测端点 | 不需要任何业务模块 |

## 4.4 并发、同步与调度

<p class="table-caption">表 4-3 并发对象、拥有者及不可突破的条件</p>

| 并发对象 | 同步与时效 | 约束 |
|---|---|---|
| 配置 Reload 与业务读 | 宿主串行配置操作、原子 ActiveConfig 引用 | 全局 Hash 与实际成功应用 DTO 一致，不能混合快照 |
| 工业 Session 与在线点表更新 | 单 Session 安全快照切换、旧句柄代际隔离 | 更新已提交与清理失败分别报告；不伪回滚 |
| Watchdog 与人工关闭 | 宿主单一重连责任、健康阈值/退避 | 关闭后不能由旧回调重开连接 |
| 阻塞协议调用与 Event Loop | 有界 Executor、单次 Deadline | 取消 Python Future 不等于撤销设备 I/O |
| 观测队列与主业务 | 有界队列和导出隔离 | 观测背压不得阻塞控制/采集 |
| Diagnostic 与协议业务 Session | 独立受控连接和期限 | 不改变设备控制/业务使用状态 |

## 4.5 资源管理与故障恢复

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
 participant H as 资源创建者：宿主或 pytest Fixture
 participant R as Core 协议/重连助手
 participant O as Core 观测
 participant P as owner的线程池
 H->>H: 标记 QUIESCING，禁止新 Session 操作
 H->>R: cancel and close session
 R-->>H: 句柄完成/UNKNOWN/残留事实
 H->>O: flush-with-deadline and close
 O-->>H: 导出完成或有界放弃
 H->>P: shutdown(wait bounded)
 P-->>H: 已关闭或明确超时/隔离
 H->>H: 保存 CLOSED/ISOLATED 真实结果
```

<p class="figure-caption">图 4-5 Core 受管资源与业务宿主停止协作</p>

关闭与点表更新、Watchdog 重连并发时，宿主先阻止新操作，再在生命周期互斥下完成提交及清理结算；无法确认清理时保留 `ISOLATED` 和原生证据，不能假报资源归零。

任何协议 UNKNOWN、安全隔离和订阅残留，必须由**资源创建者**（生产宿主或独立 pytest Fixture）追踪并收敛；生产宿主另按 Common 反馈自身状态，Core 不独立进行设备控制补偿。

# 5. 开发视图

## 5.1 工程目录结构

公共能力只处理与业务模块无关的类型、传输及资源生命周期。按实际消费者核查公共接口。领域模型不持有生成消息，技术错误在适配边界转换，公共库不拥有工作库、计价规则或设备运行状态。

仅提供跨模块复用的基础类型和编解码。配置审批、部署归属、风场及控制决策由各业务模块负责。

Core 的源码目录按公共 API、依赖方向、状态和资源所有权划分，禁止添加空实现。

```text
src/core/
├── application/
│   ├── port/
│   │   ├── __init__.py
│   │   └── protocol.py
│   ├── __init__.py
│   ├── diagnostic.py
│   ├── errors.py
│   ├── protocol_contract.py
│   ├── protocol_registry.py
│   ├── runtime_config_model.py
│   ├── runtime_reload.py
│   ├── settings.py
│   └── watchdog.py
├── configuration/
│   ├── __init__.py
│   ├── semantic_archive.py
│   ├── semantic_identity.py
│   ├── shared_snapshot.py
│   └── typed_domain.py
├── domain/
│   ├── __init__.py
│   ├── device.py
│   ├── identities.py
│   ├── point.py
│   ├── protocol_types.py
│   ├── sample_value.py
│   ├── site.py
│   ├── unit.py
│   └── value_objects.py
├── infrastructure/
│   ├── crosscutting/
│   │   ├── __init__.py
│   │   ├── async_log.py
│   │   ├── client_correlation.py
│   │   ├── correlation.py
│   │   ├── grpc_correlation.py
│   │   ├── log_setup.py
│   │   ├── observability.py
│   │   ├── observed_protocol.py
│   │   └── tracing.py
│   ├── diagnostic/
│   │   ├── __init__.py
│   │   ├── benchmark.py
│   │   ├── firewall.py
│   │   ├── network.py
│   │   └── protocol.py
│   ├── protocol/
│   │   ├── ads/
│   │   │   ├── __init__.py
│   │   │   ├── codec.py
│   │   │   ├── config.py
│   │   │   ├── driver.py
│   │   │   ├── mapping.py
│   │   │   ├── session.py
│   │   │   └── subscription.py
│   │   ├── iec104/
│   │   │   ├── __init__.py
│   │   │   ├── codec.py
│   │   │   ├── config.py
│   │   │   ├── driver.py
│   │   │   ├── listener.py
│   │   │   ├── mapping.py
│   │   │   └── session.py
│   │   ├── modbus/
│   │   │   ├── __init__.py
│   │   │   ├── codec.py
│   │   │   ├── config.py
│   │   │   ├── driver.py
│   │   │   ├── mapping.py
│   │   │   └── session.py
│   │   ├── __init__.py
│   │   └── mapping_barrier.py
│   ├── __init__.py
│   ├── common_runtime.py
│   ├── executor.py
│   ├── runtime_config.py
│   ├── runtime_control.py
│   └── service_endpoint.py
└── __init__.py
```

Core 不设置独立 gRPC Service、监听端口、服务启动入口或独立业务配置；工业协议固定驱动在 `infrastructure/protocol`，调用者仅使用已公布的稳定接口。

## 5.2 分层职责及对应测试


<p class="table-caption">表 5-1 Core 分层职责与依赖约束</p>

| 逻辑层 | 职责 | 依赖约束 |
|---|---|---|
| Domain | 共享值对象、身份、单位和跨模块不变量 | 不依赖具体协议驱动、配置文件或业务服务 |
| Application | 公共能力契约、数据类型、错误类型及与外部实现无关的协调逻辑 | 依赖 Domain 和抽象接口，不依赖具体基础设施 |
| Infrastructure | 协议 Driver、诊断、日志与观测的通用适配器 | 实现公共契约；可依赖第三方库，不依赖业务模块 |

分层以**减少依赖与维持稳定契约**为目的；简单、无状态的通用函数不必人为增加业务用例或多级包装。跨模块共享不等于属于 Core：具有采集任务、控制命令、数据派发等特定业务语义的模型，应归属对应业务模块或明确约定的独立契约。

**DFD 与代码边界**：Core 仅提供类型化配置验证、共享领域类型、ADS/Modbus TCP/IEC104 工业协议 Client Driver 及技术横切功能，不持有 Collector 的任务、Commander 的命令权威、Gateway 的工业协议 Server、Sink 的 Delivery 或 Data Generator 的模型。通用协议接口由 `core/application/port/` 定义，`core/infrastructure/protocol/` 下各 Driver 实现；业务宿主通过 Bootstrap 装配。禁止业务状态以跨模块复用为由迁回 Core；业务专属类型不得进入 Core，不保留旧兼容路径。



本节定义 Core 基础设施的模块结构及静态依赖边界。日志、Request-ID、Metric、Trace 和协议被动观测统一归属横切组件，主动通信诊断另设独立目录；Protobuf 标量编解码归属 Contracts，不再列入 Core 目录。业务模块拥有自身 RPC Server/Client、审计和指标语义。

```text
src/core/infrastructure/
├── crosscutting/              # UR-03：非侵入式观测与上下文传播
│   ├── __init__.py
│   ├── observability.py       # 装配、配置、指标和 HTTP 边界
│   ├── correlation.py         # 与传输无关的 Request-ID 上下文
│   ├── grpc_correlation.py    # grpc.aio 服务端 Request-ID 拦截器
│   ├── client_correlation.py  # grpc.aio 客户端关联及观测
│   ├── tracing.py
│   ├── observed_protocol.py
│   ├── log_setup.py
│   └── async_log.py
├── diagnostic/                # UR-06：主动、受控、只读通信诊断
│   ├── __init__.py
│   ├── network.py
│   ├── firewall.py
│   ├── protocol.py
│   └── benchmark.py
├── protocol/                  # UR-02
└── executor.py                # UR-04
```

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    H["宿主进程装配层"] --> X["crosscutting：被动边界观测"]
    H --> D["diagnostic：显式主动诊断"]
    H --> P["protocol：协议 Driver"]
    H --> C["Contracts：Protobuf 与消息编解码"]
    X --> P
    D --> P
    X --> G["grpc.aio / logging / OTel"]
```
<p class="figure-caption">图 5-1 Core 横切、主动诊断、协议适配与外部 Contracts 边界（依赖为宿主到公共能力）</p>

<p class="table-caption">表 5-2 基础设施目录职责与依赖约束</p>

| 目录 | 所属需求 | 允许的内容 | 禁止事项 |
|---|---|---|---|
| `crosscutting/` | UR-03 | Logger Handler/Filter、ContextVar、HTTP/gRPC Interceptor、指标、Trace、协议 Wrapper | 主动扫描、业务审计、协议控制裁决、业务 KPI |
| `diagnostic/` | UR-06 | 接口/路由/TCP/防火墙/协议只读诊断及基准测试 | 请求关联与日志配置、全局观测装配、自动业务恢复 |
| `protocol/` | UR-02 | 工业协议 Driver、Session、Codec 与映射 | HTTP/gRPC 业务服务、业务审计与调度 |

**依赖约束：**`crosscutting` 可引用公共协议端口及第三方观测/传输库；`diagnostic` 可经公共接口访问 Driver，不得反向依赖横切装配。稳定依赖方向为 `业务模块 → Core 与 Contracts`、`Core Domain/Application → 无传输层依赖`、`Core 技术适配器（含 core.configuration DTO Adapter）→ Contracts`；**Contracts 不得反向依赖 Core**。`core.configuration` 内的共享领域实体及纯计算与 Protobuf DTO 映射逻辑应隔离，必要的线协议导入只存在最外层 DTO/Configuration Client Adapter，不得把生成类带入通用 Domain。Core 不独立运行服务端 RPC；全仓 import-linter 保证无依赖环。功能只在唯一责任目录导出，不建立重复实现或无意义的转发层。



**唯一目标目录**见第 5.1 节。`src/core/configuration/` 仅处理正式类型化 RuntimeConfig 到共享不可变领域快照、单位与语义身份的纯转换；不得恢复旧 `shared_documents.py` / `template_graph.py` 目录式配置发布机制。已淘汰文件型配置读写工具，不在 Core 设计中继续维护。所有业务模块通过正式公开 API 引用，不增加兼容重导出。

**类型检查依赖**：项目使用正式发行的 gRPC 类型声明；不维护根目录 `typings/` 或自定义 `grpc-stubs/`。类型契约变更必须执行 Mypy、导入检查及相关静态门禁，不通过新增忽略规则规避问题。



**接口归属与调用约束：**Core 基础层提供类型化配置技术校验、工业协议 Client、领域原语和诊断；Core 的 `core.configuration` 子包基于当前结构化 RuntimeConfig 装配共享设备、点表及历史语义身份；Contracts 负责跨进程 RPC 与采样线协议。业务服务拥有专属配置提交和运行生效状态，Gateway 的工业协议 Server 由 Gateway 自己实现。Core 不通过旧目录模板或旧配置源装配运行配置；业务 Service/Task 的实际生效仍由所属模块负责。


```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
    S["业务服务（含 Web Server）及 CLI"]
    CFG["core.configuration：共享配置装配"]
    CORE["Core 基础能力与领域对象"]
    CT["Contracts：Proto 和传输消息"]
    S --> CFG
    S --> CORE
    S --> CT
    CFG --> CORE
```

<p class="figure-caption">图 5-2 Core 内部配置子包与 Contracts 的依赖方向（不表示业务服务间的运行调用）</p>

<p class="table-caption">表 5-3 基础层职责、权威来源及边界</p>

| 范围 | 唯一权威 | 允许依赖与边界 |
|---|---|---|
| 类型化 DTO 技术校验和领域映射 | Core `configuration`（纯函数） | Configuration SQLite 和正式 View 是唯一数据权威，Core 无读写/版本发布职责 |
| 设备、点表、单位和共享语义身份的项目规则 | Configuration SQLite 为持久数据权威，`src/core/configuration/` 为纯转换职责所有者 | 以当前 RuntimeConfig 及领域原语构造不可变共享快照和语义身份，不依赖外部配置文件目录 |
| Device、Point、值、质量及协议能力等通用领域语义 | Core `domain/application` | 不含采集任务、控制状态机、派发策略 |
| Protobuf、RPC 状态字段、NATS 消息 Schema 与跨进程标量编解码 | Contracts | Contracts 不反向导入 Core；Core 技术 DTO Adapter 可单向读取 Contracts 类型，须隔离 Domain 对象与线类型 |
| 业务 SQLite 配置事务与显式 Reload | Configuration Service 和各业务 Service | Core 只提供无副作用校验，不执行数据库事务与业务生效 |
| 端到端设备—NATS—Sink 诊断 | CLI、Web Server 与各业务服务的编排层 | Core 只提供网络、工业协议的局部诊断证据；Web Admin 经 Web Server 展示 |

**冻结边界：**修改 Core（含 `core.configuration`）的公开类型、接口、配置契约时，须同步核查全部调用方及测试；基础层设计优先消除真实缺口与逻辑冲突，不因目录美观或分层形式引入额外代理、复制模型及长期兼容层。Web Admin 仅通过 Web Server 的 HTTP/OpenAPI 契约间接访问服务，不直接依赖 Core（含 `core.configuration`）或 Contracts 的 Python 实现；Web Server 通过正式 RPC 及必要的公共能力装配访问业务服务。总体运行时关系以冻结的 `最新版《wind-hub 总体逻辑架构设计》` 为上位依据。





## 5.3 静态依赖方向与端口实现

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 S["宿主业务 Service / pytest Fixture"] --> CORE["Core Domain/Application 公共 API"]
 S --> DTO["Core 技术 DTO/RPC Adapter"]
 DTO --> CORE
 DTO --> CONTRACTS["src/contracts（仅线协议）"]
 S --> CONTRACTS
 S --> DRV["Core 协议/诊断/观测 Adapter"]
 DRV --> CORE
 DRV --> SDK["固定第三方驱动库"]
```

<p class="figure-caption">图 5-3 Core 静态依赖方向与 Contracts 边界</p>

Core Domain/Application 基础类型不依赖 `contracts`、`core.configuration` 或业务 Service；Core 的 Configuration DTO/Client 等边界适配器允许**单向依赖 Contracts**，但不得将生成类泄露到公共 Domain 或形成导入环。Configuration 的 View Hash 由 Configuration Service 计算，不在 Core 复算。配置边界的实现须遵守本节依赖规则，不以当前源码状态代替目标契约。

### 5.3.1 宿主进程内 Python API 代码与说明

以下代码是公共接口的文档化签名；实际泛型参数与导入路径以 `src/core/application/port/protocol.py`、`configuration/typed_domain.py`、`semantic_identity.py` 和 `infrastructure/executor.py` 为准。不得依据此示例创建 Core gRPC 层。

```python
from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Never, Protocol
from typing_extensions import TypeVar

from contracts import configuration_pb2 as pb
from core.application.protocol_contract import (
    ConnectionHealth, InterrogationRequest, PointTableUpdateResult,
    ProtocolCapability, ProtocolPoint, ProtocolSample,
    ProtocolWrite, ProtocolWriteResult,
)
from core.configuration.shared_snapshot import SharedDomainSnapshot
from core.domain import PointTable

ProtocolSampleCallback = Callable[
    [tuple[ProtocolSample, ...]], Awaitable[None]
]
TPoint = TypeVar(
    "TPoint", bound=ProtocolPoint, contravariant=True, default=Never
)

class SubscriptionHandle(Protocol):
    async def start(self) -> None: ...
    async def stop(self) -> None: ...

class ListenHandle(Protocol):
    async def close(self) -> None: ...

class ProtocolPort(Protocol[TPoint]):
    def capabilities(self) -> frozenset[ProtocolCapability]: ...
    async def connect(self) -> None: ...
    async def close(self) -> None: ...
    def is_open(self) -> bool: ...
    async def health(self) -> ConnectionHealth: ...
    async def read_one(self, point_id: str) -> ProtocolSample: ...
    async def read_many(
        self, point_ids: Sequence[str]
    ) -> tuple[ProtocolSample, ...]: ...
    async def write_one(
        self, write: ProtocolWrite[TPoint]
    ) -> ProtocolWriteResult: ...
    async def write_many(
        self, writes: Sequence[ProtocolWrite[TPoint]]
    ) -> tuple[ProtocolWriteResult, ...]: ...
    async def update_point_table(
        self, point_table: PointTable, *, timeout: float
    ) -> PointTableUpdateResult: ...
    def subscribe(
        self, point_ids: Sequence[str],
        callback: ProtocolSampleCallback,
        *, interval: float | None = None,
    ) -> SubscriptionHandle: ...
    async def listen(
        self, point_ids: Sequence[str],
        callback: ProtocolSampleCallback,
        *, interval: float | None = None,
    ) -> ListenHandle: ...
    async def interrogate(
        self, request: InterrogationRequest
    ) -> tuple[ProtocolSample, ...]: ...

def build_runtime_domain(
    *, farm_id: str, revision: str,
    devices_source: Sequence[pb.RuntimeDevice],
    point_tables_source: Sequence[pb.RuntimePointTable],
    enabled_ids: frozenset[str],
) -> SharedDomainSnapshot: ...

def point_table_identity(table: pb.RuntimePointTable) -> str: ...
def device_config_identity(
    device: pb.RuntimeDevice, table: pb.RuntimePointTable
) -> str: ...
def configure_default_thread_pool(
    max_workers: int
) -> ThreadPoolExecutor: ...
```

以上为**文档化类型签名示意**：`ProtocolPort` 生产实现包含泛型点类型参数，DTO 类型由 `configuration_pb2` 引入，`ProtocolSampleCallback` 为不可变样本批次异步回调；实际导入、泛型约束及命名空间以对应代码模块为准，不能直接将此代码片段作为可运行实现。

<p class="table-caption">表 5-5 Core Python API 入参、返回、约束和异常边界</p>

| 入口 | 输入与类型 | 返回 | 必须满足的业务约束 | 失败、异步和资源边界 |
|---|---|---|---|---|
| `capabilities` | 无 | `frozenset[ProtocolCapability]` | 返回真实支持的 READ/WRITE/SUBSCRIBE/LISTEN 等能力 | 未声明能力必须拒绝调用，不以轮询冒充原生订阅 |
| `connect/close/is_open/health` | 显式持有连接对象 | 无、bool 或 ConnectionHealth | health 实际执行一次协议级健康检查；is_open 仅本地连接状态 | 关闭必须收敛原生资源；health 不暗中重连和重发写入 |
| `read_one/read_many` | 非空配置点标识、点 ID 有序序列 | 一条或逐位对应的 ProtocolSample 元组 | 同数量、同顺序、含重复 ID，不得静默丢样本 | 缺点或超时明确失败，不能返回旧缓存冒充读值 |
| `write_one/write_many` | 类型化 ProtocolWrite、有序写集合 | ProtocolWriteResult 或元组 | CONFIRMED_SUCCESS/CONFIRMED_FAILURE/UNKNOWN 区分协议完成边界 | 取消不代表原生 I/O 已结束；UNKNOWN 不得自动重发 |
| `update_point_table` | PointTable、整体 timeout 秒 | PointTableUpdateResult | 原子校验和切换完整点表，明确 applied/active_version | timeout 覆盖排队、验证、准备及提交；失败保留确定状态 |
| `subscribe` | 点序列、异步批次 callback、可选 interval 秒 | SubscriptionHandle | 空点集表示全部配置点；只有 handle.start 才创建远程订阅 | handle.stop 释放远程句柄，停止后不得重启 |
| `listen` | 点序列、异步批次 callback、可选 interval 秒 | ListenHandle | 仅本地注册设备主动上送，不主动轮询或总召 | handle.close 幂等，关闭后不能再投递 |
| `interrogate` | InterrogationRequest（站/计数器及地址/组） | ProtocolSample 元组 | 显式召唤，仅适用声明支持能力的协议 | 不支持返回能力错误，不隐式重试 |
| `build_runtime_domain` | farm_id、revision 字符串、设备/点表 DTO 与 enabled_ids | SharedDomainSnapshot | 完整引用和单位校验；`revision` 是快照字段名，不应成为另一套配置版本算法 | 纯函数，非法跨 Farm/重复身份直接异常，不写 SQLite |
| `point_table_identity/device_config_identity` | 正式 DTO | 内容哈希身份字符串 | 内容确定性；点表/设备关联必须吻合 | 无效或不完整 DTO 拒绝，不与全局 config_hash 混用 |
| `configure_default_thread_pool` | max_workers 正整数 | ThreadPoolExecutor | 当前 event loop 仅安装一次；相同参数幂等 | 不同参数触发 ConfigError 并要求重启；由事件循环管理关闭 |

<p class="table-caption">表 5-6 工业协议 Port、出站适配与完成语义（操作、调用方责任）</p>

| 操作 | 调用方责任 | Core/Driver 责任 | 不确定性 |
|---|---|---|---|
| `connect/close/health` | 持有端点、启动时机及连接所有权 | 真实 Session 连接、检查和收敛 | 取消不代表原生 I/O 已终结 |
| `read_one/read_many` | 提供点表、采样计划和质量口径 | 根据实际原生能力返回原始样本 | 不以单点轮询冒充原生批量能力 |
| `write_one/write_many` | 由 Commander 验证权限、幂等、安全状态 | 返回协议确认和逐项结果 | 超时或 I/O 未终结必须保持 UNKNOWN |
| `listen/subscribe` | 业务订阅、恢复及去重由宿主负责 | 注册原生回调、释放句柄 | 断线不保证源历史补发 |

## 5.4 运行时组件与源码责任映射

<p class="table-caption">表 5-4 Core 逻辑组件和源代码责任</p>

| 逻辑组件 | 责任目录 | 宿主执行单元 | 测试 |
|---|---|---|---|
| P1 TypedConfigValidator | configuration/ | 测试或宿主直接调用 | CORE-SC-001/002, ST-01～05 |
| P2 SharedDomainMapper | domain、configuration | 纯函数/无需专属协程 | CORE-SC-006, ST-14/15/28 |
| P3 ProtocolDriver | infrastructure/protocol | C02、T02+ | CORE-SC-003, ST-06～09/20～27/31～59 |
| P4 Crosscutting | infrastructure/crosscutting | C03 | CORE-SC-004, ST-10/11/30/60 |
| P5 ResourceHelpers | application、infrastructure/executor | C04、T02+ | CORE-SC-005, ST-12/13/23/27 |
| P6 Diagnostic | infrastructure/diagnostic | C03 | CORE-SC-007, ST-16～19/29 |

## 5.5 裁剪与一致性要求

公共接口调整时同步核查业务调用者、配置、Proto、fixture 和导入规则。`SharedDomainSnapshot` 不承载全局业务配置修订号；共享对象的局部版本身份与全局 `config_hash` 必须严格分离。修改其公开结构时须同步修改调用方、类型约束和测试，不保留旧导入路径。

### 5.5.1 公共 API 演进与变更门禁

#### 5.5.1.1 公共接口边界

仅通过明确导出的公共 API 提供承诺。`core.domain`、`core.application` 公共类型及 `core.infrastructure` 中经明确公布的工具 API 可被业务模块引用；横切公共入口统一位于 `core.infrastructure.crosscutting`，`diagnostic` 不再导出观测 API；下划线前缀、内部装配细节和具体目录解析器不属于长期兼容契约。新的公共接口应避免暴露特定服务名称、固定配置树或对业务模块的依赖。

#### 5.5.1.2 变更分类

<p class="table-caption">表 5-7 公共接口变更分类</p>

| 变更 | 类别 | 实施要求 |
|---|---|---|
| 增加可选函数、能力或独立适配器 | 向后兼容扩展 | 保持旧调用方语义并添加测试 |
| 修改参数名、返回结构、异常类别、枚举语义 | 不兼容变更 | 同步修改全部调用方、测试、配置及文档 |
| 删除公共类型或导出 | 不兼容变更 | 必须有明确的契约依据，并确保公共 API 定义唯一 |
| 新增工业协议能力 | 协议扩展 | 在真实驱动能力集合中声明，提供协议级测试 |
| 调整 Configuration 类型化 DTO/字段含义 | 配置与调用方契约变更 | 同步业务模块、Core DTO Adapter、源表/View 和验收，不在 Core 暗自迁移 |

#### 5.5.1.3 API 版本及兼容性约束

Core 不独立建立业务网络 API 版本，由仓库发布与依赖管理机制统一管理。基础层冻结必须验证 Domain/Application 对 Contracts 的隔离、技术 DTO Adapter 到 Contracts 的单向依赖以及 Contracts 不反向导入 Core；开发分支的原 Core `scalar_codec` 依赖已按设计迁出，需以实际 import-linter 和调用方检查确认不存在隐藏反向引用。公共 API 的名称、参数、异常与返回语义以本设计约定为准；不依赖已经废弃的接口或未定义的隐式回退行为。若存在跨版本兼容要求，应由明确的版本契约规定，而不是在公共库中无期限维护等价接口。

#### 5.5.1.4 API 契约验证

公开 API 必须具备类型检查、导入边界和行为契约测试。Domain/Application 不依赖具体 Protobuf 生成类或横切基础设施实现；跨模块调用仅依赖已公布的 API。任何功能验收结论均应对应实际测试证据。

# 6. 物理视图（部署视图）

## 6.1 部署拓扑及网络依赖

Core 仅作为所依赖宿主进程的 Python 包进入其镜像与进程地址空间；无 Core 独立容器、RPC 端口、配置卷或服务网络。协议连接由宿主 Industrial Gateway、Collector、Commander 等实际能力调用方发起；资源、线程和退出顺序归宿主所有。

## 6.2 配置、资源和故障域

Core 不持有独立业务配置；协议 Session 与 Native I/O 的资源故障域限制在其拥有者和宿主进程，线程、协程、回调及日志出口由宿主统一管理。单独模块测试以独立 pytest 进程替代宿主资源所有者，访问协议真实对端并在测试结束时关闭资源。


Core 是**随宿主 Python 镜像一起部署的进程内依赖库**，不生成独立 Docker Compose Service、配置数据库或常驻守护进程。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TB
 subgraph HOST["业务宿主容器（Collector / Commander / Gateway / Sink 等）"]
  P["宿主 Python 进程"]
  C["Core 公共库"]
  P --> C
 end
 subgraph EXTERNAL["外部独立资源"]
  CFG["Configuration Service：SQLite + gRPC"]
  DEV["工业协议设备/独立对端"]
  OT["日志/指标/Trace 出口"]
 end
 P <-->|"类型化 DTO + 全局 config_hash"| CFG
 C <-->|"工业协议 Client I/O"| DEV
 C -->|"边界观测"| OT
```

<p class="figure-caption">图 6-1 Core 随宿主进程部署的物理视图</p>

<p class="table-caption">表 6-1 部署对象与边界</p>

| 对象 | 部署归属 | 可配置及保护约束 |
|---|---|---|
| Core 源码/依赖 | 宿主镜像的一部分 | 不独立发布业务 Service/端口 |
| 引导环境 | 宿主 `SERVICE_ID`、`CONFIGURATION_ENDPOINT` | Core 不解释独立配置文件，不创建第二权威 |
| Configuration SQLite | 独立 Configuration Service | Core 无 SQLite 文件挂载、源表读写权 |
| 工业 Socket/Driver Session | 运行协议任务的宿主 | 超时、句柄数、协议实际能力按需求约束 |
| Executor/观察队列 | 宿主资源配额 | 必须有界、可停止；不同宿主隔离 |

Core 公共日志与诊断工具不得改变总体设计规定的内部 Bearer 鉴权和不使用模块间 mTLS 的系统边界。

# 7. 对外接口与通信契约

Core 是进程内 Python 公共库，不提供入站 gRPC；公开 API 的边界见 §7.1，实际接口及协议测试由宿主服务和 Core 独立测试共同承担。

## 7.1 接口分类与责任

控制证据归档在控制路径外按最多 64 条发送，逐项核对，原键退避重试。停机最多等待 5 秒排空，超时保留缺口计数和序号。归档异常不得重发控制命令。

<p class="table-caption">表 7-1 Core 公开 API 与责任</p>

| API 类别 | 典型入口 | 必需输入 | 成功/失败与资源边界 |
|---|---|---|---|
| 类型化配置/共享领域 | `build_runtime_domain` | 正式 RuntimeConfig DTO 及关联领域对象 | 返回不可变视图/稳定错误，纯函数，不写数据库、不决定 Reload |
| 语义身份 | `point_table_identity`、`device_config_identity` | RuntimePointTable/RuntimeDevice | 确定性内容身份，与全局 config_hash 不混同 |
| 工业通信 | `ADSDriver`、`ModbusDriver`、`IEC104Driver` | Protocol/Endpoint/PointTable/超时 | 明确声明能力，返回协议证据或 UNKNOWN，可显式 close |
| 线程池 | `configure_default_thread_pool` | 正整数 max_workers/事件循环 | 同配置幂等、冲突明确拒绝、宿主/测试 Fixture 负责关闭 |
| Watchdog | `WatchdogUseCase` | health/connect/close 与超时及退避 | 最少两次连续健康失败才尝试恢复，不重放 UNKNOWN |
| Crosscutting | 边界装配/拦截器及观测适配器 | Registry、日志/Trace 配置 | 不改业务函数签名与返回，出口故障限额隔离 |
| 诊断 | `Diagnostic` 只读接口 | 授权端点/次数/时限 | 返回有证据的状态，无法证明时 UNKNOWN，不写设备 |

Core 不提供单文件 YAML 读写、通用文件差异 API 或旧接口兼容导出；任何公开 API 删除或调整必须同步校验生产调用方、导入、测试与配置，不保留过时兼容入口。


<p class="table-caption">表 7-2 Core 与 Common 统一 RPC 的责任边界</p>

| 接口类型 | 所有者 | 设计约束 |
|---|---|---|
| Core Python API、Protocol Driver | Core 公共库 | 进程内调用，不单独注册 gRPC |
| Common 九项 RPC | 各具体业务 Service | `GetServiceInfo`、`GetServiceStatus`、`GetCapabilities`、`GetMetrics`、`GetEvents`、`Diagnose`、`GetConfig`、`ReloadConfig`、`Watch` |
| GetServiceRuntimeConfig | Configuration Service | 强类型 DTO 与同事务全局 `config_hash` |
| Core 技术支撑 | 按需共享校验/映射/状态辅助 | 不替业务 Service 注册 RPC、不修改数据库、不做业务重载裁决 |




## 7.2 专用接口契约

不涉及。Core 不注册独立专用 gRPC Service；公开 Python API 的真实代码签名、入参、错误与资源边界位于 §5.3，工业协议传输约束位于 §8.1。

## 7.3 公共接口实现和错误映射

不涉及。Core 不实现、代理或注册 CommonService；各宿主服务负责 Common 九项 RPC 的鉴权、字段来源、错误映射与生命周期。Core 只上抛确定性的技术错误，不替宿主作业务裁决。

## 7.4 关键接口时序

无独立入站 RPC 时序。宿主调用 Core ProtocolPort 的连接、读取、控制和资源收敛按 §8.1 的资源时序实施；不得将进程内方法当作可直接调用的 gRPC 接口。

# 8. 专题技术设计

## 8.1 ADS/Modbus/IEC104 工业协议通信与点表在线更新

**三协议第三方库固定选型与二次开发边界：**

<p class="table-caption">表 8-1 工业协议底层库固定选型</p>

| 工业协议 | 唯一生产底层库及 Python 入口 | 本仓已声明依赖约束 | 固定用途 | 明确不采用 |
|---|---|---|---|---|
| ADS | **pyads**，`pyads.Connection` / 原生 AMS/ADS 接口 | `pyads = "^3.4"` | TwinCAT ADS 连接、Symbol/地址读写、Sum Read/Write、Notification | 自研完整 ADS 协议栈、任意自动切换其他库 |
| Modbus TCP | **pymodbus**，`pymodbus.client.AsyncModbusTcpClient` | `pymodbus = "^3.6"` | FC01～04 读、FC05/06/16 写、TCP Client/原生异常 | 自研 Modbus TCP 帧协议栈、生产中多库切换 |
| IEC 60870-5-104 | **hat-drivers**，`hat.drivers.iec104` | `hat-drivers = "^0.10.10"` | 基于 asyncio 的主站 Connection、ASDU 收发和事务协调 | 改用 `c104`、其他独立协议栈或自研完整链路 |

上表约束来自当前仓库 `pyproject.toml`；实际安装版本须读取锁文件和部署镜像，并以相应 API/兼容测试确认，**不因网上最新版发布就自动升级**。本表固定的是第三方协议栈，不冻结项目对其上层适配器的内部接口。更换库属于架构变更，须先批准设计、全量调用方/配置/测试一致性变更。

<p class="table-caption">表 8-2 底层接口封装、读写路径及独立验收</p>

| 库 | 读取/写入二次开发 | 并发与资源契约 | 无业务宿主的验证 |
|---|---|---|---|
| pyads | Core ADSDriver 包装 Connection 的地址/Symbol 读写；原生 Sum 分块逐点结果；Notification 由原生回调入有界队列 | 单 PLC Session 串行原生阻塞 I/O，经宿主或测试进程有界线程池运行；取消不等于底层 I/O 取消 | 纯规划/编解码独立单测；真实 TwinCAT 或经证明兼容的 ADS 对端验证协议读写和通知 |
| pymodbus | Core ModbusDriver 包装 `AsyncModbusTcpClient`；按 Unit/区域/跨度编译请求；读/写结果及异常码标准化 | 单连接异步客户端调用必须串行化；本地读计划可缓存，但不得共享跨会话原生对象 | 用**独立启动的 pymodbus Server**验证 FC01～06/16，另用纯函数测试规划、非法功能码和边界 |
| hat-drivers | Core IEC104Driver 包装 `hat.drivers.iec104` Connection；(CA,IOA,Type,COT) 关联请求/响应；控制确认阶段原样保留 | asyncio 接收循环与地址锁归 Session；STARTDT 完成才 Ready；所有 Future/Listener 可取消和显式关闭 | 用与生产库**独立实现的 IEC104 对端协议栈**验证 C_RD、监听、召唤和控制；同库 mock 仅验算法，不算互操作 |

**库版本与兼容门禁：**三库实际安装版本必须记录在测试报告；API 改动通过显式适配器修改与独立互操作用例验收，不允许运行期反射或导入失败时静默回退另一库。Core 可在 pytest 直接创建 Driver，不需要 Collector/Gateway 先启动；真实协议能力需要对应独立对端运行，未具备则标 `BLOCKED` 或 `NOT_RUN`。




### 8.1.1 设计范围与公共通信契约

Core 为 ADS、Modbus TCP、IEC 60870-5-104（以下简称 IEC104）提供**工业协议客户端**能力。每个 Driver 独占其协议 Session，对外通过 `ProtocolPort` 暴露操作。Core 管理协议寻址、报文编解码、协议确认、连接及通信资源；采集周期、控制授权、命令幂等、业务重试、设备调度和数据发布由调用模块负责。本章不规定任何服务专属配置文件结构。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["业务模块：Collector / Commander / Gateway 等"] --> B["ProtocolRegistry：协议工厂注册"]
 B --> P["ProtocolPort：统一能力契约"]
 P --> D1["ADSDriver"]
 P --> D2["ModbusDriver"]
 P --> D3["IEC104Driver"]
 D1 --> S1["ADS Session / Codec / Notification"]
 D2 --> S2["Modbus TCP Session / Codec / Mapping"]
 D3 --> S3["IEC104 Session / Codec / Listener"]
 S1 --> E1[("ADS PLC")]
 S2 --> E2[("Modbus Server")]
 S3 --> E3[("IEC104 从站")]
```
<p class="figure-caption">图 8-1 工业协议通信组件关系</p>

<p class="table-caption">表 8-3 统一协议接口与能力声明</p>

| 接口或能力 | 统一语义 | ADS | Modbus TCP | IEC104 |
|---|---|---|---|---|
| `connect()` / `close()` | 建立/释放 Driver 所有连接 | 支持 | 支持 | 支持 |
| `is_open()` / `health()` | 本地可用性/协议健康检查 | 支持 | 支持 | 支持 |
| `read_one()` / `READ` | 单点读 | 支持 | 支持 | 支持 |
| `read_many()` / `READ_MANY` | 多逻辑点批量读 | 支持：ADS Sum Read | 支持：寄存器连续分组读取 | 不支持 |
| `write_one()` / `WRITE` | 单逻辑点写入 | 支持 | 支持 | 支持 |
| `write_many()` / `WRITE_MANY` | 多逻辑点批量写入 | 支持：ADS Sum Write | 不支持 | 不支持 |
| `subscribe()` / `SUBSCRIBE` | PLC 端原生远程通知注册 | 支持 | 不支持 | 不支持 |
| `listen()` / `LISTEN` | 本地接收设备主动上送 | 不支持 | 不支持 | 支持 |
| `interrogate()` / `INTERROGATE` | 显式站/组/计数器召唤 | 不支持 | 不支持 | 支持 |
| `update_point_table()` | 在当前就绪 Session 上增量校验完整点表，原子切换寻址缓存并返回结构化结果 | 目标统一契约 | 目标统一契约 | 目标统一契约 |

**契约规则：**`capabilities()` 是真实能力声明；不支持的操作抛 `ProtocolCapabilityError`，不得以轮询、缓存读取或单点循环伪装协议能力。`ProtocolRegistry` 只注册 Driver 工厂，创建不隐式连接。空批量读取、批量写入的特定行为按各 Driver 的声明与实现限定。

**控制写入选择：**一条命令仅涉及一个逻辑测点时，调用 `write_one()`；同一受理批次包含多个测点、目标 Driver 明确声明 `WRITE_MANY` 且批量操作满足协议限制时，调用 `write_many()`；否则由 Commander 在业务层按单设备顺序执行多次 `write_one()`，不把这种循环伪称为 Driver 原生 `WRITE_MANY`。Modbus FC16 的多寄存器数据仍是**一个逻辑测点**，不等于跨点批量写。不得合并不同控制请求来改变授权、失效时间、审计与 `UNKNOWN` 语义。

#### 8.1.1.1 输入输出及时间质量

- 创建输入为 `ConnectionEndpoint`、对应协议的 `PointTable`、`ProtocolOptions`；这些是通信参数及点寻址定义，不表示 Core 有权解释业务服务配置。
- `ProtocolWrite(point, value)` 表示写入单个已配置点的工程标量；协议 Codec 负责严格的类型和字节编码。
- `ProtocolSample` 至少包含 `point_id`、`value`、`quality`、`timestamp`、`timestamp_source`、`receive_time`，有设备时间时还含 `device_time`；IEC104 另携带 CA、IOA、COT 等元数据。回调传入**不可变且非空的采样批次** `tuple[ProtocolSample, ...]`，不假定一次只到达一个点。
- 质量取 `GOOD`、`BAD`、`UNCERTAIN`。时间必须带时区；无可信协议设备时间时使用通信接收端 UTC 时间并标明 `local`。不将 `ProtocolSample` 构造器视为自动 UTC 转换器。
- `write_one()` / `write_many()` 的单点结果取 `CONFIRMED_SUCCESS`、`CONFIRMED_FAILURE`、`UNKNOWN`。成功仅表示规定的**协议确认条件**满足，不表示机械或电气设备已物理到位。底层写入可能已提交但未收到可靠确认时必须保留 `UNKNOWN`，不能盲目重试。
- `validate_read_many_results()` 约束批量结果数量及逐位 `point_id` 对齐，包括重复点；返回样本不得因解码质量差而静默删点。

**原生订阅与批量回调契约：**`read_many()` 是主动批读，`subscribe()` 是向设备注册原生通知，`listen()` 是本地被动接收上送，三者不得因回调都返回 `tuple[ProtocolSample, ...]` 就合并为同一种触发机制。每次原生 Notification/Listener 回调返回该次通知可解出的测点集合；多个通知块可能独立到达，Core 不等待完整点表、不跨事件缓存凑批，也不维护 Collector 下游定时发布器。批次大小可以是 1 或多点，协议原生分块行为必须原样向宿主暴露。宿主负责按 Task 周期或原生事件将样本交给 Contracts 批量信封，Core 不管理 NATS 业务消息。

**ADS Notification 触发模式：**原生通知支持 `cyclic` 与 `on_change`，默认 `cyclic`。这是同一 `SUBSCRIBE` 协议能力下的**原生触发选项**，不是新增 `ProtocolCapability` 或独立 Collector 业务采集模式。`cyclic` 采用 PLC 原生周期通知；`on_change` 必须采用 PLC/ADS 原生变化通知。开发分支已在 `ADSSubscription` 注册及热更新路径分别复用原生 `ADSTRANS_SERVERCYCLE/ADSTRANS_SERVERONCHA`，构造时必须显式传入经 Core 配置验证的触发模式，不提供隐式兼容默认参数；**尚未在实际 PLC 环境证明通知精度、原生回调时序与设备支持程度**。特别注意订阅单位是一个原生通知**数据块**：块内任一字节发生变化可能触发整个块的重新上送，不能宣称为每个测点独立变化事件。无设备原生通知时 Core 不生成填充批次。通知可能丢失、合并或被 PLC 限速，不能把 `cycle_time` 等同于可靠的收件/派发周期。

#### 8.1.1.2 Session 生命周期与并发边界

```mermaid
%%{init: {"state": {"useMaxWidth": true}}}%%
stateDiagram-v2
 [*] --> Disconnected
 Disconnected --> Connecting: connect
 Connecting --> Connected: 建连与协议握手完成
 Connecting --> Disconnected: 可安全清理的连接失败
 Connecting --> Faulted: 资源清理未收敛
 Connected --> Closing: close / 连接失效 / 必须隔离的 I-O 异常
 Closing --> Disconnected: 资源完全释放
 Closing --> Faulted: 资源仍不确定
 Faulted --> Disconnected: 明确清理成功
```
<p class="figure-caption">图 8-2 协议连接与资源收敛的概念状态</p>

该图仅描述 Driver 的连接与资源状态，`Disconnected` 不是对象销毁或 UML 终止状态；Driver 可以重新 `connect()`，但已关闭的 Session 不得重新打开。该图为公共资源语义，不要求各 Driver 内部采用完全相同的状态字段。一个 Driver 只持有一个当前 Session；底层 I/O 的完成与调用方协程取消必须分别判定。关闭前收敛在途操作和推送句柄；若不能证明底层资源已释放，不得将其误标为可复用。`health()` 不执行自动重连或业务重试；恢复策略由调用方决定。

#### 8.1.1.3 Driver、Session、Connection 资源模型

三个层次具有不同的生命周期与资源责任，不能将 `Driver.connect()` 等同于仅打开 Socket：

- **Driver** 是公开 `ProtocolPort` 的实现，持有配置、测点索引、能力声明、当前 Session，以及原生订阅或监听句柄；负责将协议原生结果转换为 `ProtocolSample` / `ProtocolWriteResult`。
- **Session** 是一个物理连接的独占资源所有者，负责协议库连接对象、执行互斥、在途任务或请求 Future、接收循环与关闭收敛。单个 Session 不得重新打开；新连接必须创建新 Session。Driver 在构造时保存待应用的初始 PointTable，但不创建 Session；`connect()` 建立新 Session、确认底层协议连接 Ready 后，调用初始化点表更新，只有 PointTable Ready 才向宿主报告 `connect()` 完成。运行中更新点表不关闭 Session。
- **Connection/Client** 固定为 `pyads.Connection`、`pymodbus.client.AsyncModbusTcpClient` 或 `hat.drivers.iec104.Connection` 等原生对象，不向业务模块暴露其生命周期。
- **Handle** 为订阅、监听资源。ADS `SubscriptionHandle` 远程注册；IEC104 `ListenHandle` 仅本地注册。句柄依附当前 Session，重连后不得沿用旧原生句柄。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    Host["宿主模块：决定生命周期及恢复策略"] --> Port["ProtocolPort"]
    Port --> Driver["Driver：配置、映射、能力、句柄集合"]
    Driver --> Session["Session：唯一当前连接及 I/O 所有权"]
    Session --> Native["Connection：原生协议客户端"]
    Native --> Device["工业设备"]
    Driver --> Map["Mapping / Codec / Read-plan Cache"]
    Driver --> Handle["Subscription / Listener Handle"]
    Handle -.-> Session
```
<p class="figure-caption">图 8-3 Driver、Session、Connection 与缓存资源所有权</p>

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant Host as "宿主模块"
    participant Driver as "Protocol Driver"
    participant Session as "Protocol Session"
    participant Native as "原生 Connection"
    Host->>Driver: connect()
    Driver->>Session: 创建单次使用的 Session
    Session->>Native: open / TCP connect
    Native-->>Session: 连接成功
    Session-->>Driver: 协议会话就绪
    Note over Driver,Native: ADS 还须 PLC RUN；IEC104 还须 STARTDT
    Driver->>Driver: 首次内部点表初始化（后续重连不重复）
    Note over Driver: 编译、在线验证、切换寻址缓存
    Driver-->>Host: Connection + PointTable Ready
    Host->>Driver: close()
    Driver->>Session: 停止新 I/O，回收句柄及在途操作
    Session->>Native: close / async_close
    Native-->>Session: 原生资源已收敛
    Session-->>Driver: 安全释放
    Driver-->>Host: close 完成
```
<p class="figure-caption">图 8-4 协议连接建立与安全关闭时序</p>

通用状态转换见图 8-2。只有原生连接、活动任务和句柄资源的关闭已确认，才能从 `Closing` 转为 `Disconnected`；清理结果不确定必须处于不可复用状态。`close()` 与 `connect()` 不可在同一 Driver 上无序交错；宿主在 Watchdog 外另行触发重连时，须使用同一生命周期锁。Driver 的状态枚举是外部契约；Modbus 目前以 Session 是否打开表达可用性，不强制引入 ADS/IEC104 相同的内部状态字段。

#### 8.1.1.4 单次操作、并发、整体 Deadline 与推送生命周期

一次性读写接口不设计业务级 `cancel()`，正常终止条件为响应完成或整体 Deadline 到期；但任务关闭或 `asyncio.timeout()` 仍可能触发底层协程取消，Session 必须继续负责原生事务的收敛。ADS、Modbus、IEC104 分别采用各自的锁和协议并发能力；统一抽象不承诺原生 I/O 可立即中止。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant Caller as "调用方"
    participant Driver as "Driver / Codec"
    participant Session as "Session / 并发门"
    participant Native as "原生 Connection"
    Caller->>Driver: read_one / write_one（整体 Deadline）
    Driver->>Driver: 查询当前映射快照并校验
    Driver->>Session: 排队并执行协议事务
    Session->>Native: 发送原生请求
    alt 收到可信确认
        Native-->>Session: 协议响应
        Session-->>Driver: 完整响应
        Driver-->>Caller: 样本或写入确认
    else Deadline 到期或宿主任务终止
        Note over Session,Native: 等待结束不等于原生 I/O 已停止
        Session->>Session: 继续收敛事务，必要时隔离当前连接
        Driver-->>Caller: 读取超时异常；写入按证据报告 UNKNOWN 或未发送失败
    end
```
<p class="figure-caption">图 8-5 单次协议操作、整体时限与底层资源收敛</p>

<p class="table-caption">表 8-4 通信操作 Deadline 与终止契约</p>

| 操作 | 整体时限范围 | 到期与资源语义 |
|---|---|---|
| `connect()` | 建连、握手、初始点表验证直至操作就绪 | 失败不得宣称 Ready；旧 Session 必须清理或标记资源不确定 |
| `close()` | 停止受理、收敛在途 I/O、注销句柄并关闭连接 | 超时须暴露未收敛状态；不可直接将旧 Session 置空后重建 |
| `health()` | 一次检查的完整过程 | 返回不健康或超时故障，不在检查内自行重连 |
| `read_one()` / `read_many()` | 排队、全部原生子请求、解码与汇总 | 整体超时则失败；不得以缓存值或不完整批次冒充完整结果 |
| `write_one()` / `write_many()` | 排队、全部已计划子请求及协议确认 | 未发送可确认为失败；已发但确认不足记 `UNKNOWN`；批次应保留逐点已知结果和未发送范围 |
| `update_point_table()` | 差异计算、静态与在线验证、切换和受影响资源协调 | 返回明确更新状态、实际生效版本、逐点失败原因；失败时不能隐瞒部分生效 |
| `subscribe().start()` / `stop()` | 注册/注销全部相关原生句柄 | 超时必须明确残留句柄及清理状态，不静默丢弃资源 |
| `listen()` / `handle.close()` | 本地注册、排队回调停止及注销 | 不产生伪远端订阅；超时显式反馈处理未完成 |
| `interrogate()` | 召唤请求、数据接收及对应终止确认 | 超时给出不完整或失败证据，不伪造完整结果 |

**规则：**上述均采用一次操作的**整体 Deadline**，不能在子步骤、子批次或重试时重新领取完整时限；协议原生超时只是其中一个约束。调用方等待期限与原生 I/O 安全清理期限应分别记录，不能为满足响应时限而放弃底层资源所有权。每个公开 I/O 操作必须配置正数超时或使用文档明确的有界默认值。

<p class="table-caption">表 8-5 协议操作并发与能力差异约束</p>

| 项目 | 统一契约 |
|---|---|
| 并发 | ADS 原生调用串行；Modbus 单 Session 跟踪在途 Task；IEC104 发送锁、地址锁及站召锁各负其责。不得由统一接口假定全协议同一并发度。 |
| 批量读取 | ADS Sum Read、Modbus 分组读取属于真实批读；严格保留输入顺序及重复点；IEC104 不支持 `read_many()`。 |
| 批量写入 | 仅 ADS 声明 `WRITE_MANY`；逐点确认，非原子事务，已确认结果、未知结果、未发送结果不得混淆。 |
| 持续推送 | ADS `subscribe()` 的 `start()/stop()`、IEC104 `listen()` 的句柄 `close()` 是持续资源正常生命周期操作，与单次读写不存在业务取消接口是两回事。 |
| 连接隔离 | 已提交控制结果不明时不得自动重发；原生事务仍未收敛时禁止用新 Session 竞争同一设备。 |

#### 8.1.1.5 缓存对象、失效条件及重建接口

缓存范围限定为**测点寻址元数据、解码器及读取计划**，不保存最新测量值。**Driver 管理静态映射生命周期，Session 管理原生连接及其句柄生命周期**；普通 `close()` 是一次 Session 关闭，不是销毁 Driver。

<p class="table-caption">表 8-6 三种协议的缓存对象、失效与重建</p>

| 协议 | 缓存对象 | 缓存键 | 失效条件 | 重建接口 |
|---|---|---|---|---|
| ADS | Symbol 寻址映射、解码器 | `point_id` | `update_point_table()`；Session 重建时原解析地址待确认 | `update_point_table()`；重连时由 `connect()` 重新确认 Symbol |
| ADS | Notification 区块布局 | 订阅测点集合 | `update_point_table()`；`close()` 释放订阅句柄 | `subscribe().start()` |
| Modbus TCP | 寄存器寻址索引 | `point_id` | `update_point_table()` | `update_point_table()` |
| Modbus TCP | 批量读取计划（可配置 LRU） | `tuple(point_ids)` | `update_point_table()`（受影响计划）；容量驱动的 LRU 淘汰 | `read_many()` |
| IEC104 | 测点寻址索引 | `point_id` | `update_point_table()` | `update_point_table()` |
| IEC104 | 上送反向匹配索引 | `(CA, IOA)` | `update_point_table()` | `update_point_table()` |

**资源释放与缓存规则：**

<p class="table-caption">表 8-7 Session 关闭与缓存保留规则</p>

| 操作 | Session、Connection、推送句柄 | Driver 静态寻址缓存 | Modbus 读取计划 |
|---|---|---|---|
| `update_point_table()` | 保持现有连接；协调受影响的句柄 | 增量编译并原子替换 | 只失效受影响计划（目标设计） |
| `close()` | 收敛在途 I/O，关闭 Session，注销/关闭推送句柄 | 保留；ADS 已解析地址标记为需在新 Session 中确认 | 保留 |
| `connect()` | 新建一次性 Session，建立协议连接 | ADS 重新确认 Symbol 的实际地址；Modbus、IEC104 复用静态索引 | 复用 |
| Driver 最终释放 | 必须已经安全释放所有 Session/句柄 | 全部释放 | 全部释放 |

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["Driver 创建，保留静态测点定义"] --> B["connect() 建立 Session"]
    B --> C{"首次连接？"}
    C -->|是| C1["内部初始化点表并验证"]
    C -->|否| C2["保留已生效缓存；ADS 确认 Symbol"]
    C1 --> D
    C2 --> D
    D["协议读写使用当前缓存"] --> E{"触发什么操作？"}
    E -->|"update_point_table()"| F["增量验证并切换受影响缓存"]
    F --> D
    E -->|"Modbus read_many()"| G["命中或生成 LRU 读取计划"]
    G --> D
    E -->|"close()"| H["释放 Session 与推送句柄；保留静态缓存"]
    H --> I{"Driver 后续是否重连？"}
    I -->|是| B
    I -->|否，最终释放| J["释放 Driver 持有的全部缓存"]
```
<p class="figure-caption">图 8-6 驱动缓存与 Session 生命周期（点表更新内部流程见图 8-7）</p>

**边界约束：**① `close()` 不清空静态寻址索引，也不隐式调用 `update_point_table()`；② ADS 的旧 Symbol 解析地址不可在新 Session 未确认前直接用于 I/O；③ Modbus/IEC104 静态寻址映射允许跨 Session 复用；④ 旧 Session 的原生订阅句柄、Listener、Future 与在途 Task 都不是可跨连接复用的静态缓存；并发地址锁由 Driver 按地址持有，需随映射变更协调管理；⑤ Watchdog 只调用 `health/close/connect`，不调用 `update_point_table()`，不主动清缓存；⑥ Driver 最终释放须释放其所有缓存与派生资源。

#### 8.1.1.6 `update_point_table()`：增量在线验证与整份生效

**对外契约：**宿主提交**完整 PointTable**，不提供单点更新接口。更新操作要求当前底层 Connection/Session 已 Ready；首次 `connect()` 在建链完成后执行**内部初始点表装配与验证**，使首次返回 Ready 必须满足 ConnectionReady 与 PointTableReady；内部可复用 `update_point_table()` 的校验/编译实现，但不得通过对外更新接口引入重复生命周期。**同一 Driver 后续重连**沿用已生效 PointTable 和静态缓存，绝不再次调用公开的 `update_point_table()`；ADS 仅在 `connect()` 中重新确认 Session 相关 Symbol 地址。后续显式点表更新不因点表变化而 `close()` / 新建 Session。`update_point_table()` 必须为异步接口，以支持在线验证和整体 Deadline。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["update_point_table(完整新点表)"] --> B{"Session / Connection Ready？"}
    B -->|否| X["返回 NOT_READY，保留原生效版本"]
    B -->|是| C["比较新旧点表：新增、修改、删除、未变"]
    C --> D{"有实质变化？"}
    D -->|否| U["返回 UNCHANGED"]
    D -->|是| E["增量解析受影响点并编译候选映射"]
    E --> F["执行整份候选映射跨点静态校验"]
    F --> G{"静态校验通过？"}
    G -->|否| V["返回 VALIDATION_FAILED"]
    G -->|是| H["对变化的可验证点执行协议在线校验"]
    H --> I{"在线结果满足明确策略？"}
    I -->|否| W["返回 VERIFICATION_FAILED / TIMEOUT"]
    I -->|是| J["协调受影响的在途请求与推送句柄"]
    J --> J1["预备新增订阅资源并校验，可回滚"]
    J1 --> J2{"准备阶段成功？"}
    J2 -->|否| R["清理预备资源，保持旧映射；报告失败"]
    J2 -->|是| K["原子切换映射代次与读取计划索引"]
    K --> L["激活新代次回调，停用旧代次并注销旧句柄"]
    L --> M{"资源已全部收敛？"}
    M -->|是| S["SUCCESS，applied=true，运行正常"]
    M -->|否| P["APPLY_FAILED，applied=true，运行降级并报告残留"]
```
<p class="figure-caption">图 8-7 完整点表提交、差异验证与原子更新流程</p>

**目标公开接口与类型契约**（Python 3.12；用于实现和跨模块类型检查，不表示当前代码已具备）：

```python
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

class PointTableUpdateStatus(StrEnum):
    SUCCESS = "SUCCESS"
    UNCHANGED = "UNCHANGED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    NOT_READY = "NOT_READY"
    TIMEOUT = "TIMEOUT"
    APPLY_FAILED = "APPLY_FAILED"

@dataclass(frozen=True, slots=True)
class PointTableIssue:
    point_id: str
    code: str
    message: str
    phase: Literal["validation", "verification", "prepare", "commit", "cleanup"]

@dataclass(frozen=True, slots=True)
class PointTableUpdateResult:
    status: PointTableUpdateStatus
    applied: bool
    active_version: int | None
    point_errors: tuple[PointTableIssue, ...]
    message: str
    resource_state: Literal["READY", "DEGRADED", "FAULTED"]
    unverified_points: tuple[str, ...] = ()
    residual_resources: tuple[str, ...] = ()

async def update_point_table(
    point_table: PointTable, *, timeout: float,
) -> PointTableUpdateResult: ...
```

<p class="table-caption">表 8-8 点表更新结果字段及不变量</p>

| 字段 | 契约与判定要求 |
|---|---|
| `status` | 单次提交的最终状态；失败类别与所在阶段一一对应，不得用无差别异常替代业务可判定结果 |
| `applied` | 当前生效映射是否已经切换到本次提交的候选点表；`UNCHANGED` 返回 `false`；成功提交为 `true` |
| `active_version` | Driver 内生效映射的单调递增整数代次；首次成功初始化为 `1`，每次实际映射切换加一；未初始化为 `null`。**不是** Configuration `config_hash` 或 `point_table_id`，重建 Driver 后重新计数 |
| `point_errors` | 逐点错误及阶段；无具体点归属的资源失败在 `message` 与 `residual_resources` 中记录，不伪造点 ID |
| `resource_state` | `READY` 表示正常可用；`DEGRADED` 表示映射已生效但部分推送未恢复；`FAULTED` 表示资源清理不确定、禁止继续分派新 I/O |
| `unverified_points` | 因协议能力或写入专用性质无法在线核验的点，必须显式报告；不等同于验证通过或错误 |
| `residual_resources` | 仍可能活动的旧订阅/监听句柄等资源的稳定标识，不包含凭据、数据值或原生指针 |

<p class="table-caption">表 8-9 更新状态与生效语义</p>

| `status` | `applied` | `active_version` | 处理规则 |
|---|---|---|---|
| `SUCCESS` | `true` | 新代次 | 新映射和相关运行资源均已就绪 |
| `UNCHANGED` | `false` | 原代次 | 语义一致；不重新校验或重建缓存 |
| `VALIDATION_FAILED` / `VERIFICATION_FAILED` / `NOT_READY` | `false` | 原代次 | 不提交候选映射，保留旧可用配置；必要时报告点级错误 |
| `TIMEOUT` | 视提交点而定 | 实际代次 | 提交前超时不生效；提交后超时不得谎称未生效，填 `applied=true` 和残留资源，运行状态按实际标记 |
| `APPLY_FAILED` | `false` 或 `true` | 实际代次 | 预备阶段失败且清理成功为 `false`；提交后失败为 `true`，不得静默回滚或覆盖当前版本 |

**异常与超时约定：**合法调用中已识别的配置、在线验证、未就绪、执行超时及资源协调失败，以 `PointTableUpdateResult` 返回；程序错误、调用方传入非 `PointTable`、非法超时等按明确异常抛出。`timeout` 必须是有限正数，涵盖排队、验证、提交及资源协调，使用单一单调 Deadline。若到期发生在提交后，返回 `TIMEOUT` 且真实报告 `applied=true`；若清理仍未收敛则 `resource_state=FAULTED`，不接受新事务。外层协程被取消时必须保全已经发生的提交及资源所有权，由 Session 继续收敛并记录结果，不能默认当作未应用。

**映射代次与全局 Hash 分离：**`PointTable` 的业务身份由 Configuration 正式对象与语义映射确定；`active_version` 仅为 Driver 当前会话内的映射代次。宿主从 Configuration 取得全局 `config_hash`，不得自建 `file_version` 历史模板机制，也不得将映射代次冒充全局 Hash。

<p class="table-caption">表 8-10 各协议点表增量在线验证策略</p>

| 协议 | 增量在线校验方式 | 不得隐含的语义 |
|---|---|---|
| ADS | 复用当前 Session 查询新增、Symbol/类型等关键字段变化的测点，核对 Group/Offset 及可获得的类型信息 | 点表热更新不触发重连；Session 重建后须重新确认全部连接相关 Symbol 地址 |
| Modbus TCP | 对变化的**可读**测点使用连续分组读取；变更点也须参与整份地址重叠和范围校验 | 写入专用点不能以读取验证，不得写点试探；读取成功不证明写入类型正确 |
| IEC104 | 对变化的监视点采用 `read_one()` 或明确的站/组召唤，按 CA/IOA/Type ID 匹配响应 | IEC104 没有 `read_many()`；召唤不保证每个测点均返回，不能据此虚报全量验证通过 |

**更新反馈：**以表 8-8、表 8-9 为唯一契约。在线不可验证的写入专用点须写入 `unverified_points`，不得为了校验发送控制写入；在线无响应不能直接归类为地址无效。

**原子性边界：**一次请求获取一份映射代次快照；旧请求按旧代次完成或失败，新请求只看到新代次。提交点是内存映射与读取计划索引的**一次原子引用替换**，不能出现混合版本。点表更新同一 Driver 串行执行，并与 `close()`、Watchdog 重连共用生命周期互斥；旧代次在途 I/O 有明确完成/隔离策略。整体 Deadline 涵盖差异计算、在线检验和资源协调；到期不得放弃原生未收敛任务。

**ADS Notification 与 IEC104 Listener 更新事务：**

1. **准备：**根据候选映射计算受影响的订阅/监听集合，编译新布局。未变对象及其句柄不重建。ADS 可先注册暂存的新原生 Notification，但新回调必须带候选代次并保持不可对外投递；IEC104 仅预备本地地址路由索引。更新过程中维护有效旧映射与现有回调。
2. **提交前失败：**撤销已预注册的新句柄；旧映射及旧句柄继续有效。若预注册句柄无法安全撤销，返回 `APPLY_FAILED`、`applied=false`、`resource_state=FAULTED` 及残留资源，不把该失败隐藏为普通验证错误。
3. **提交：**在统一同步点切换映射引用/版本和回调代次门；新代次允许投递，旧代次从此不再向宿主投递，避免两套句柄造成重复上送。监听路由与映射同代次切换。对无法无缝排队的设备，允许切换瞬间存在**已记录的通知间隙**，不得承诺零丢失；Core 不自动以读取补偿历史数据。
4. **提交后：**注销旧 Notification/旧监听资源；已提交映射不自动回滚。注销或恢复失败返回 `APPLY_FAILED`（或 Deadline 到期 `TIMEOUT`），`applied=true`，保留新 `active_version`，报告 `residual_resources` 和 `DEGRADED/FAULTED`，不得宣称全部订阅已恢复。
5. **恢复：**宿主可显式重试受影响句柄的 `start/stop` 或请求安全关闭/重连；必须按句柄及代次幂等去重。Watchdog 只按健康规则重连，不隐式重放点表更新；恢复完成后再报告 `READY`。静态缓存不得因一般 `close()` 被清空。

不支持订阅/监听的协议仅处理映射和在途请求协调，不创建伪句柄；`UNKNOWN` 写入永不自动重发。

#### 8.1.1.7 工业协议配置与 PointTable 数据契约

工业协议的运行参数由 Configuration 当前设备实例 `inst_device`、协议扩展 `inst_dev_ext_ads/modbus/iec104` 与协议测点扩展 `pt_point_ext_*`、点表成员共同提供。下表保留协议 Driver 的完整能力与校验要求，未在当前 SQLite Schema/RuntimeConfig 暴露的可调参数属于设计—配置 GAP，必须先补齐正式配置契约，不能另造隐式参数来源。网络端点来自实例 IP/port，现场授权秘密来自受控环境或独立授权通道。

<p class="table-caption">表 8-11 工业协议模板字段及校验归属</p>

| 协议 | `protocol_options` 核心参数 | `points[*].address` 关键参数 | 校验责任 |
|---|---|---|---|
| ADS | `target_net_id`、`twincat_version`、`timeout`、`max_subs_per_sum`、`max_block_bytes`、`max_delay`、`route_auto_add`、`username`、`password` | `symbol`、`data_type`、`size` | AMS ID、类型与长度合法性；实际 Symbol 地址在线确认 |
| Modbus TCP | `mode`、`slave_id`、`timeout`、`word_order`、`health_point_id` | `register_type`、`address`、`count`、`slave_id` | TCP 模式、地址区间、字序、可读健康点、寄存器跨度 |
| IEC104 | `k`、`w`、`t0`～`t3`、`read_timeout`、`command_timeout`、`interrogation_timeout`、`timezone`、`health_point` | `ca`、`ioa`、`type/type_id`、可选 `command_mode`、`confirmation` | 窗口/超时、类型与读写权限、CA/IOA 唯一性 |

**协议参数实施边界：**ADS Notification、Modbus 读计划和 IEC104 Listener 容量参数须先逐项核查当前 SQLite 扩展表、RuntimeConfig DTO 与 Driver 实际参数；字段若不存在应列为契约缺口，不能凭历史设计推断已经实现。协议特定地址、窗口、订阅句柄和可写权限仍由 Adapter 校验。详细默认值及参数合法域作为技术设计目标保留，不能声称当前数据库已具备所有字段。

<p class="table-caption">表 8-12 现行配置与协议参数映射</p>

| 受控资源 | 字段范围 | Driver 使用条件 |
|---|---|---|
| `inst_device` | 设备 IP、port、protocol、model_id | 设备连接和单设备实例身份 |
| `inst_dev_ext_ads` | AMS Net ID、Twincat 版本、通知周期等 | ADS 路由和通知资源 |
| `inst_dev_ext_modbus` | slave_id、字序、读取合并/计划缓存参数 | 寄存器解码、批量分组及缓存 |
| `inst_dev_ext_iec104` | k/w、t0～t3 及其他会话参数 | IEC104 会话窗口与计时器 |
| `pt_point_ext_*` | 协议测点地址及专有能力 | 点位读写、类型与数据质量验证 |





**配置契约落地与兼容策略：**协议参数表 8-15、10-17、10-20 是技术参数合法域、允许默认值和协议边界的依据；加载时严格按 Configuration Service 明确装配的设备实例/型号/协议参数关系与公开 DTO 合成；只对合同允许省略的技术选项应用表中默认值，并在实例化 Driver **之前**验证类型、范围和协议能力。新字段必须同步纳入 Configuration 正式源表/只读 View、类型化 DTO、Driver 装配校验、文档及验收用例；任一层缺失或配置被静默忽略均不算完成。不得引入第二套业务配置来源。缺失可选字段时按参数总表采用默认值，不得用固定代码常量覆盖用户显式配置。连接参数变更仅在新的 Session 上应用；计划容量与合并策略修改须安全失效相关读取计划；通知队列与周期配置变更需通过新句柄或安全重建才能生效。`read_merge_max_gap` 等目标新增字段在解析器未实现前不得宣称支持。单次操作 `timeout` 与设备 `protocol_options.timeout` 是两类独立时限。

#### 8.1.1.8 参数开放性与边界分类

本章出现的数值分为三类，**不得把某个现场或当前实现中的数值固定成通用算法规则**：

<p class="table-caption">表 8-13 通信参数分类与适用原则</p>

| 类型 | 例子 | 契约 |
|---|---|---|
| 协议/编码边界 | Modbus 单请求合法寄存器数、功能码、IEC104 CA/IOA 地址位数、ADS 类型长度 | 由协议和实际协议栈规定，任何配置均不得突破；必须校验 |
| 运行可调参数 | Modbus `read_merge_max_gap`、`read_plan_cache_size`；ADS `max_subs_per_sum`、`max_block_bytes`、`notification_queue_capacity`；IEC104 `listener_queue_capacity`；超时和通知周期 | 由宿主配置或操作参数传入，校验类型和范围，提供明确出厂默认值；修改须同步失效依赖的计划/句柄 |
| 验收条件 | 正常批读输入规模、故障注入时点、性能基准负载 | 为测试输入或设计目标，不当作所有部署的运行硬限制 |

协议栈不支持的上限、配置值不满足各项的合法条件或超过报文可表达范围时，应在装配或更新阶段拒绝；不得静默修剪为硬编码数值。可配置项必须在正式协议参数模型、Configuration 当前结构化资源及 Driver 装配契约中一致定义，写清默认值、合法范围、变更生效时机和可观测错误。**本文给出的默认值均属推荐初始值，除明示协议限制外均允许按现场调整。**

<p class="table-caption">表 8-14 协议参数定义唯一来源</p>

| 协议 | 参数定义位置 | 适用范围 |
|---|---|---|
| ADS | 表 8-15 | 连接、AMS 路由、Sum 读写、Notification、队列及周期 |
| Modbus TCP | 表 8-17 | 连接、寻址、读请求合并、LRU 读取计划 |
| IEC104 | 表 8-20 | 会话窗口、定时器、读取、控制、召唤及监听队列 |

**引用规则：**上述三张协议表是运行参数及出厂默认值的唯一规范来源。下文只引用对应参数名和表号，算法示例中的数值属于一次示例输入，不得视为第二份默认配置。配置运行参数与 Configuration 协议扩展、PointTable 和 Driver 参数传递关系一一对应；`endpoint.host/port`、进程级 AMS 身份及逐次调用 `timeout` 分别由设备/宿主、AMS 本地配置及接口调用提供，不得混入设备协议选项。变更协议连接参数通常在新 Session 生效；分组与缓存参数在下一次新计划或受控重建时生效，绝不隐式重启正在工作的 Session。

### 8.1.2 ADS 协议通信

**固定二次开发实现：**使用 `pyads`（`pyads.Connection`、AMS/ADS 原生 API），读取以 `read_by_name` 或索引组/偏移的原生请求为基础，批量读写使用 ADS Sum Command 分块；写入使用原生 ADS Write/Sum Write 并保留逐项失败和不确定结果；订阅使用 ADS Notification 原生句柄注册与注销。Core 封装协议地址、分块、类型转换和结果映射，不另写 ADS 网络栈；pyads 为阻塞接口，单 Session 使用受控执行线程和生命周期锁。参考第三方文档：[pyads](https://pyads.readthedocs.io/en/latest/)。

#### 8.1.2.1 连接、AMS 身份与路由

ADS Driver **固定使用 `pyads`** 及 AMS/ADS 路由，不另开发完整 ADS 协议栈。远端以 `host`、`target_net_id`、`target_port` 定位；`target_port` 为 PLC Runtime AMS 端口，默认 TwinCAT 2 使用 **801**、TwinCAT 3 使用 **851**，不是 ADS 路由器的 TCP 端口。`target_net_id` 为六段 AMS Net ID。Core 只解析连接参数，不自行选定设备所属的采集任务。

<p class="table-caption">表 8-15 ADS 可配置参数总表</p>

| 参数 / 配置位置 | 出厂默认值 | 类型与合法条件 | 用途与生效时机 |
|---|---|---|---|
| `endpoint.host`（设备实例） | 无，必填 | 非空主机名或 IP | 目标 PLC，建连时生效 |
| `endpoint.port`（实例/型号） | TwinCAT 2：801；TwinCAT 3：851 | 有效 AMS Runtime Port | 目标运行时端口，可显式覆盖 |
| `twincat_version` | `"2"` | `"2"` / `"3"` | 选择默认 Runtime Port，建连时生效 |
| `target_net_id` | 空，实际连接前必填 | 六段 0～255 十进制整数 | 远端 AMS Net ID，建连时生效 |
| `timeout` | 5 s | 正有限数 | ADS 原生请求超时；不替代外层整体 Deadline |
| `max_subs_per_sum` | 500 点 | 正整数，且请求/响应不得超设备能力 | Sum Read/Write 分块阈值；下一次请求生效 |
| `max_block_bytes` | 1024 B | 正整数，且不得超过 PLC 可接受通知区块跨度 | Notification 区块最大跨度；新建/重建订阅时生效 |
| `max_delay` | 0.06 s | 非负有限数 | Notification 最大合并等待；新建/重建订阅时生效 |
| `notification_interval`（现有配置） | 0.1 s | 正有限数，满足设备可接受的周期 | 未传 `interval` 时使用，新订阅生效 |
| `notification_trigger`（开发分支已实现） | `cyclic` | `cyclic` / `on_change` | PLC 原生通知触发；`on_change` 使用 `ADSTRANS_SERVERONCHA`，以数据块为比较单位；首次注册和点表热更新采用同一模式 |
| `notification_queue_capacity`（现有配置） | 1000 批 | 正整数 | 每个订阅句柄的有界队列，新订阅生效 |
| `route_auto_add` | `false` | 布尔值 | 首次连接失败后是否尝试自动注册远端路由 |
| `username` | `Administrator` | 字符串；自动路由时必须有效 | 自动注册远端路由凭据，不得写入日志 |
| `password` | 空字符串 | 字符串；自动路由时须满足现场认证要求 | 自动路由凭据，禁止在共享模板中写入真实密码 |
| `ADSLocalConfig.local_ams_net_id`（进程级） | 无，按宿主配置 | 有效本机 AMS Net ID | 进程共享本机身份，不属于 `protocol_options` |
| `ADSLocalConfig.local_ip`（进程级） | 无，按宿主配置 | 本机可达 IP | 路由注册的本机地址，不属于 `protocol_options` |
| `ADSLocalConfig.request_timeout_ms`（进程级） | 宿主显式配置 | 正整数，毫秒 | 本机 AMS 请求超时；配置后优先级按本地 AMS 契约处理 |
| `ADSLocalConfig.connect_timeout_ms` / `close_timeout_ms`（进程级） | 宿主显式配置 | 正整数，毫秒 | 进程级 AMS 生命周期操作超时 |

**ADS 配置生效边界：**`notification_trigger` 与 `notification_interval_ms` 在冻结 Configuration 最新正式设计 的 `inst_dev_ext_ads` 中已具有受控源字段，装配时将毫秒周期显式换算为 Driver 所需的秒；取值与 `notification_trigger` 枚举必须通过正式 DTO 的 `protocol_parameters` 进入 Driver。`notification_queue_capacity` 属 Core ADSConfig 的有界技术资源参数，默认 1000 批，可由宿主显式注入合法值；不得假称它已在 `inst_dev_ext_ads` 定义独立列，若业务要求从 Configuration 管理该参数，应先同步调整源表、View、DTO 投影和调用方。不得从历史配置模板读取运行参数。新增 `on_change` 选项只有正式配置包含相应字段、Driver 确实应用且现场 PLC 支持时才算有效；原生性能、热变更、断链恢复和静态检查均需独立验收。端点和 `ADSLocalConfig` 是不同作用域的资源参数，不能混入设备协议选项。表中数值属于允许校验的技术参考初值，不是另一份业务默认配置源。

进程级本地 AMS 初始化使用 `ADSLocalConfig(local_ams_net_id, local_ip, request_timeout_ms, ...)`，由宿主显式调用 `ADSDriver.initialize_local()`。同一进程重复初始化必须使用相同身份；关闭本地 AMS 端口前必须确认全部 ADS Session 及后台路由操作释放。Linux 下开启/关闭本地 AMS Port，并设置本地 AMS Net ID。不能在仍有 Session 或原生路由操作时强制关闭。

**连接流程：**

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([连接 ADS]) --> B["建立 pyads Session"]
 B --> C{"打开成功?"}
 C -->|否| D{"允许首次自动添加路由?"}
 D -->|否| X[/报告连接失败/]
 D -->|是| E["注册远端 AMS 路由"] --> F{"成功?"}
 F -->|否| X
 F -->|是| B2["仅重试一次打开"] --> G{"打开成功?"}
 G -->|否| X
 C -->|是| H["设置原生超时、读取 PLC ADS 状态"]
 G -->|是| H
 H --> I{"PLC 状态为 RUN?"}
 I -->|否| X
 I -->|是| J["内部初始点表编译与 Symbol 在线校验"]
 J --> K{"点表校验成功?"}
 K -->|是| Y[/CONNECTED/]
 K -->|否| X
 X --> R["等待在途原生 I-O 收敛并清理"] --> Z([结束])
 Y --> Z
```
<p class="figure-caption">图 8-8 ADS 连接与符号校验流程</p>

地址通过 PLC Symbol 查询解析为 `IndexGroup`、`IndexOffset`；配置已指定地址时须与 Symbol 解析结果一致。初次建链底层协议 Ready 后完成**内部初始点表装配与验证**（复用相同校验机制，无需从 Watchdog 调用公开的 `update_point_table()`）；任一点必须验证而未验证通过，不能向调用方宣称整体 Ready。运行中点表热更新复用当前 Session，只增量在线解析受影响的 Symbol，不因点表变化而重连；旧 Session 因故重建时重新确认连接相关 Symbol 地址。图 8-8 中的“解析并核对”表示初次点表更新子过程，不表示热更新必须重新建链。

#### 8.1.2.2 ADS 数据类型、单点和 Sum 读写

地址映射使用 `ADSPoint`，包含点标识、Symbol、Index Group/Offset、字节长度与数据类型。Codec 支持 `BOOL`、`SINT/USINT`、`INT/UINT`、`DINT/UDINT`、`LINT/ULINT`、`REAL/LREAL` 和定长 `STRING`；数值按当前实现的小端结构解码，字符串使用 UTF-8 并按 NUL 截断。点表在连接时解析地址并预编译解码器，避免热路径反复解析类型。

- **单点读：**使用 ADS Index Group/Offset 读目标字节。通信失败报告协议异常；读取成功但值解码失败时返回同一 `point_id` 的 `quality=BAD`、`value=None` 样本。
- **Sum Read：**按 `max_subs_per_sum` 划分输入逻辑点，以 `ADSIGRP_SUMUP_READ` 一次提交子请求地址与长度，返回逐点错误码和数据区。单点协议错误或解码错误保留原位置并产生 `BAD` 样本；总响应长度不符为协议错误。返回次序严格与请求序列一致，允许重复点。
- **单点写：**先完成类型转换和字节编码；校验失败、能证明请求尚未发出时为 `CONFIRMED_FAILURE`；已发出但异常/超时造成确认丢失时为 `UNKNOWN`；可靠 ADS 确认后为 `CONFIRMED_SUCCESS`。
- **Sum Write：**按 `max_subs_per_sum` 分块，使用 `ADSIGRP_SUMUP_WRITE` 提交地址头和载荷，并按逐点错误码生成独立结果。某点编码失败只影响该点；某块结果不明则该块可能已执行的点标为 `UNKNOWN`，后续尚未发送块标为 `CONFIRMED_FAILURE`。**Sum Write 不是跨点原子事务**，不提供全成功或全回滚保证。

#### 8.1.2.3 ADS 原生 Notification 订阅

`subscribe(point_ids, callback, interval)` 只建立订阅句柄；`handle.start()` 才向 PLC 注册 Notification，`handle.stop()` 负责注销。通知周期由调用方 `interval` 指定；未指定时采用配置的 `notification_interval`（默认值见表 8-15），按 `IndexGroup`、连续地址跨度和 `max_block_bytes` 编译通知区块；区块内部允许地址空洞但计入跨度，地址重叠须拒绝。空点列表表示点表全部点。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
 participant B as 业务模块
 participant D as ADSDriver
 participant S as ADS Session
 participant P as PLC
 B->>D: subscribe(points, callback)
 D-->>B: SubscriptionHandle
 B->>D: handle.start()
 D->>S: 注册各 Notification 区块
 S->>P: ADS AddDeviceNotification
 P-->>S: Notification Handle
 loop PLC 周期通知
  P-->>S: Notification Block
  S-->>D: 原生线程回调转交事件循环
  D-->>B: callback(tuple[ProtocolSample,...])
 end
 B->>D: handle.stop()
 D->>S: 删除全部通知 Handle
 S->>P: ADS DeleteDeviceNotification
```
<p class="figure-caption">图 8-9 ADS 原生通知注册与释放</p>

接收侧采用容量由 `notification_queue_capacity` 配置的有界队列（默认值见表 8-15）；队列满时丢弃**最旧批次**后接收新批次，递增可读取的 `dropped_notifications` 计数并按指数阈值输出限频告警；业务回调异常递增 `callback_failures`，记录日志但不终止消费循环。此策略是 Driver 的通知缓冲实现语义，不应被误写为业务系统的数据可靠投递保证。原生回调仅在设备时间为**带有效时区的可转换 `datetime`** 时将其转换为 UTC 并标记 `timestamp_source=device`；无时间、无时区或设备时间转换非法时使用本地接收 UTC，标记 `local`，不能把无时区的设备时间强制解释成 UTC。注册取消后仍可能迟到成功，应由独立清理任务收敛；注销失败或结果不明时不能默认为已释放。

#### 8.1.2.4 ADS 并发、故障与资源所有权

每个 `_AdsSession` 统一串行执行阻塞 `pyads.Connection` 操作，阻塞调用进入宿主或测试 Fixture 创建并显式限定容量的专用 Executor。协程取消不意味着 ADS 原生调用立即停止，Session 必须持续持有资源并等待其收敛；关闭依次停止订阅、回收通知句柄和关闭物理 Session，无法安全关闭时进入故障状态。远程路由注册在后台线程执行时需保留任务所有权，不允许关闭本地 AMS 基础资源。`health()` 通过 PLC `read_state` 判断是否处于 `ADSSTATE_RUN`，不是仅判断本地 Socket。

#### 8.1.2.5 ADS Session 与 Sum/Notification 并发时序

`ADSDriver` 对单台 PLC 仅持有一个 `_AdsSession`；Session 内部 `asyncio.Lock` 串行执行所有 `pyads.Connection` 阻塞 API，使用 `loop.run_in_executor(session_executor, ...)`，不得依赖未限制容量的默认 Executor，不为每条请求开独立连接。`read_many`、`write_many` 的多个 Sum 子块按顺序提交，**不同调用方的块之间可发生交错**，不能声明整个多块操作具有事务隔离。原生线程开始运行后，即使调用方取消等待，仍要等待 Session 门内任务收敛后才能释放 Connection。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant Caller as "调用方"
    participant Driver as "ADSDriver"
    participant Session as "_AdsSession"
    participant PLC as "ADS PLC"
    Caller->>Driver: write_many(writes)
    Driver->>Driver: 各点编码，分块 <= max_subs_per_sum
    loop 每个已准备的 Sum Write 子块
        Driver->>Session: execute(read_write, SUMUP_WRITE)
        Session->>Session: 获取 _gate
        Session->>PLC: 原生 Sum Write
        PLC-->>Session: 每个子请求的错误码
        Session-->>Driver: 原始应答
        Driver->>Driver: 逐点生成独立 WriteOutcome
    end
    Driver-->>Caller: 与原请求逐点对应的结果
```
<p class="figure-caption">图 8-10 ADS Sum Write 分块执行与逐点结果</p>

`SubscriptionHandle.start()` 在 Session 内串行注册各 Notification 块，后台原生回调通过 `call_soon_threadsafe` 投递事件循环；队列满时丢弃最旧批次；`stop()` 在注册完成或取消后执行通知注销。注册结果不确定时不得宣称 Handle 已完全释放。关闭顺序为：禁止新的 Session 操作 → 收敛 Notification 注册/注销 → 关闭 Connection → 释放进程级 AMS 资源（必须等所有 Session 和路由任务结束）。

#### 8.1.2.6 ADS 操作完整性矩阵

<p class="table-caption">表 8-16 ADS 全部公共操作的实现与结果</p>

| 操作 | 支持 | 关键机制与返回/异常 |
|---|---|---|
| `connect()` | 是 | AMS 建链、PLC RUN、首次点表验证；重连仅重新核验 Symbol 地址；失败须收敛原生资源 |
| `close()` | 是 | 注销全部通知句柄、等待在途 ADS 操作并关闭 Session；保留 Driver 静态缓存 |
| `is_open()` / `health()` | 是 | 本地状态/`read_state`，结果区分 RUN 与通信失败；不自动重连 |
| `read_one()` | 是 | 按解析后的 Symbol 地址读取，返回单个 `ProtocolSample` |
| `read_many()` | 是 | Sum Read 按配置分块；结果严格对应输入位置，逐点错误为 `BAD` |
| `write_one()` | 是 | 单点编码及协议确认，三态结果 |
| `write_many()` | 是 | Sum Write 分块，逐点结果、非事务、未知与未发送区分 |
| `subscribe()` | 是 | `start()` 注册远端 Notification，`stop()` 注销；有界队列和明确溢出策略 |
| `listen()` | **不支持** | 抛 `ProtocolCapabilityError`；不将 Notification 冒充 Listen |
| `interrogate()` | **不支持** | 抛 `ProtocolCapabilityError`；不以读取或订阅模拟总召 |
| `update_point_table()` | 目标支持 | 当前 Session 内差异解析与在线 Symbol 校验，原子切换映射，返回结构化结果 |

**Sum 请求分块规则：**按原始请求顺序遍历测点，先完成本地寻址/编码校验，再按配置的 `max_subs_per_sum`、原生请求/响应的实际容量上限划分连续输入片段；单个逻辑点不得拆成两个 Sum 子项。`read_many()` 将子块结果按输入位置合并；`write_many()` 在已发块、未知块、未发块之间保留逐点状态。分块大小改变不影响读写逻辑点身份，不保证跨块事务原子性。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["输入有序测点/写点序列"] --> B["逐点校验地址、类型、长度"]
    B --> C["计算下一个子项的请求及响应字节开销"]
    C --> D{"加入当前块后超出配置数目或设备报文容量？"}
    D -->|否| E["追加至当前 Sum 块"]
    D -->|是且当前块非空| F["封存当前块，开新块"]
    F --> E
    D -->|单点本身超限| X["该点明确失败，不提交超长请求"]
    E --> G{"还有未处理点？"}
    G -->|是| C
    G -->|否| H["逐块执行 Sum Read / Sum Write"]
    H --> I["按输入位置汇总样本或逐点写入结果"]
```
<p class="figure-caption">图 8-11 ADS Sum 请求动态分块流程</p>

**Notification 区块编译：**仅对已选中且寻址已验证的点处理；按 `IndexGroup` 分桶，再按 `IndexOffset` 升序排列；候选区块的跨度定义为最后一项结束偏移减首项开始偏移，空洞同样占据通知区块字节；若超过 `max_block_bytes`，先封存再开启新区块。不同 Group 不得合并，地址重叠或点定义冲突必须拒绝。每个区块保存各测点相对起始偏移，通知解码只读取相应子切片。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["订阅点集合"] --> B["使用已确认的 Symbol 地址"]
    B --> C["按 IndexGroup 分桶"]
    C --> D["桶内按 Offset 排序"]
    D --> E{"与前一块同组、无重叠且总跨度不超过 max_block_bytes？"}
    E -->|是| F["追加测点并记录相对偏移"]
    E -->|否| G["封存旧块，开启新块"]
    F --> H{"还有点？"}
    G --> H
    H -->|是| E
    H -->|否| I["按区块注册远端 Notification"]
    I --> J["通知解码为各点样本批次"]
```
<p class="figure-caption">图 8-12 ADS Notification 区块分组与解码</p>

**示例（仅为算法输入，非运行硬限制）：**同一 Group 的点 `A(Offset=0,Size=2)`、`B(Offset=4,Size=2)`、`C(Offset=12,Size=4)`；`max_block_bytes=8` 时，`A+B` 的跨度为 6，可合组；加入 C 后跨度为 16，必须另建区块。若配置为 16，则三点允许同组（前提是设备支持该区块长度）。不同 Group 即使 Offset 相邻也不得合并。

### 8.1.3 Modbus TCP 协议通信

**固定二次开发实现：**使用 `pymodbus` 的 `AsyncModbusTcpClient`。读取将测点按 Unit ID、Coils/Discrete Inputs/Holding/Input Registers 分类，分别执行 FC01～04；寄存器解码由 Core 点表映射与类型约束承担。写入仅通过实际支持的 FC05/06/16，拒绝未实现的 `write_many/subscribe/listen/interrogate`，不通过逐点调用伪装为原生支持。Client 的异步请求由 Core Session 锁限制同一连接并发次序，失败严格保留异常码及 UNKNOWN。参考第三方文档：[PyModbus Async Client](https://www.pymodbus.org/docs/async-client)。

#### 8.1.3.1 TCP 连接与测点地址

Core 首版只支持 **Modbus TCP 客户端**，`mode=tcp`，默认端口 **502**。协议连接由 `AsyncModbusTcpClient` 实现；同一 Driver 管理一个 Session，不自动持续重连。每个测点使用 `register_type`、`address`、`count`、`data_type`、`slave_id`、`word_order` 定义寻址和编解码，点表更新时增量校验，仅失效依赖被修改或删除寻址信息的批量读取计划。

<p class="table-caption">表 8-17 Modbus TCP 可配置参数总表及不可配置协议边界</p>

| 参数 / 配置位置 | 出厂默认值 | 类型与合法条件 | 用途与生效时机 |
|---|---|---|---|
| `mode` | `tcp` | 仅允许 `tcp` | 传输模式；首版不支持 RTU/ASCII |
| `endpoint.host`（设备实例） | 无，必填 | 非空主机名或 IP | 目标设备地址，建连时生效 |
| `endpoint.port`（实例/型号） | 502 | 1～65535 | TCP 服务端端口，可覆盖 |
| `slave_id` | 1 | 0～255；测点地址可覆盖 | Modbus Unit ID，编译测点寻址时生效 |
| `timeout` | 5 s | 正有限数 | 单次请求底层超时，不延长外层 Deadline |
| `word_order` | `little_endian` | `little_endian` / `big_endian`；测点可覆盖 | 多寄存器字序；寻址/解码计划更新时生效 |
| `health_point_id` | `null` | `null` 或点表内可读 `point_id` | 健康检查优先读点；未配置时采用明确候选规则 |
| `read_merge_max_gap`（现有配置） | 8 个地址单位 | 非负整数 | `read_many()` 分组允许的最大地址空洞；变更后相关读计划失效 |
| `read_plan_cache_size`（现有配置） | 32 项 | 非负整数，0 表示禁用缓存 | 读取计划 LRU 容量，变更后调整缓存策略 |
| 单次 FC03/FC04 寄存器读取上限（协议边界） | 不适用 | 不超过协议允许的 125 寄存器及设备/库更小限制 | 不可通过配置突破，超过则拆组 |
| 单次 FC01/FC02 位读取上限（协议边界） | 不适用 | 不超过协议允许的 2000 位及设备/库更小限制 | 不可通过配置突破，超过则拆组 |
| 测点 `address` 与 `count`（点表） | 无，按测点定义 | 合法功能码区域、地址和跨度；不得越界 | 属于 PointTable，不属于协议默认参数 |

`read_merge_max_gap` 与 `read_plan_cache_size` 在当前 `inst_dev_ext_modbus` 中定义；Driver 接收、读计划生效、缓存失效及并发仍须通过实测验证，不能仅凭字段存在裁定功能通过。其他连接参数以当前设备实例和协议扩展资源为权威。参数默认值统一在本表定义；后续分组章节仅引用参数名。

读区域包括 Coil、Discrete Input、Holding Register、Input Register，分别使用 FC01、FC02、FC03、FC04。仅 Coil 与 Holding Register 可写；按单个逻辑点的数据长度选用 FC05（单 Coil）、FC06（单寄存器）或 FC16（多个连续寄存器）。不支持跨多个逻辑点的 `write_many`，也不支持多 Coil 一次写入、远程订阅或主动监听。

#### 8.1.3.2 单点与连续分组批量读取

`read_one()` 对应指定区域的一次合法协议读请求；响应必须匹配功能码、包含足够数量的位或准确数量的寄存器。通讯响应异常、功能码/长度不匹配应有明确错误，不把错误数据交给业务模块。

`read_many()` 先按 `slave_id`、区域/功能码归类，再依地址排序和连续跨度合并：两个测点之间的最大空洞长度由 **`read_merge_max_gap`** 配置（默认值见表 8-17；设为 0 时禁止跨空洞合并）；跨越多个请求上限时必须拆组。每个组按连续地址请求一次，解码后按原输入 `point_ids` 顺序重新组成结果，**包括重复点**。读取计划缓存按完整请求序列建立，容量上限由 **`read_plan_cache_size`** 配置（默认值见表 8-17），点表更新只使依赖受影响测点的计划失效（目标设计，当前实现仍整体清空）。

**分组规划、执行和顺序恢复统一见本节后续“Modbus 读计划编译、分组、执行与重排”流程图。**

解码成功质量为 `GOOD`；响应数据已完整取得但测点解码失败时返回 `BAD`、`None`。Modbus TCP 原生读响应没有设备采样时间，Driver 使用收到响应时的本地 UTC 作为 `timestamp` 和 `receive_time`，`timestamp_source=local`。

#### 8.1.3.3 写入协议确认与未知结果

写前检查测点可写性和数据类型，将工程标量严格编码成 Coil 位或寄存器数组；本地不可写、编码失败、未发出请求可确认失败。响应为 Modbus 异常码 1、2、3 时确认拒绝；其他异常码的执行状态不强作判断。成功响应要求功能码、地址及写入回显与请求一致；不一致则 Session 失效并返回 `UNKNOWN`。超时或传输异常也返回 `UNKNOWN`，不可自动重发。

- **FC05：**回显单 Coil 值必须一致。
- **FC06：**回显单寄存器值必须一致。
- **FC16：**回显写入数量必须与提交寄存器数量一致。
- **不支持范围：**多逻辑点 `write_many()` 明确拒绝；不可把 FC16 对单个逻辑点的多寄存器写入误称为多逻辑点批量写。

#### 8.1.3.4 健康、并发和关闭

`health()` 在 TCP Session 打开时读取配置的健康测点或首个可读点。通信连接错误判不健康；若目标返回业务级 Modbus 异常响应而可证链路可达，当前协议语义仍可返回可达并附消息，**健康并不保证点值质量为 GOOD**。没有可读测点时返回不健康。

`_ModbusSession` 跟踪活动协议 Task。调用方取消后，底层事务可能仍在执行，Session 失效并进入关闭流程，直到在途任务收敛才关闭客户端；不将调用方取消等同设备未收到写入。无自动无限重试，不为每个测点独立创建 TCP 连接或持久缓存数值。

#### 8.1.3.5 Modbus Session 并发、批读计划与写入时序

`_ModbusSession` 创建一个 `AsyncModbusTcpClient`。每个原生事务以被 Session 跟踪的 Task 执行，调用方通过 `asyncio.shield` 等待；取消后旧 Session 立即失效并启动清理，关闭流程等待所有被跟踪任务结束后再关闭客户端。**Session 本身不提供 ADS 那样的统一请求互斥锁**，不能在设计中声称所有 Modbus 请求由 Core 显式串行；协议事务并发及响应关联还取决于所用客户端的内部实现。宿主若要求设备级串行，应在设备所有权边界施加锁。

**分组规划、执行和顺序恢复统一见本节后续“Modbus 读计划编译、分组、执行与重排”流程图。**

写入属于**一个逻辑点的一次协议事务**，单 Coil 用 FC05、单寄存器用 FC06、多寄存器逻辑点用 FC16；不得把单点的 FC16 视为多个逻辑点的 `WRITE_MANY`。收到异常码 1/2/3 属确认拒绝，其余未确认的结果（超时、响应不一致、失联）归 `UNKNOWN`。关闭与重连不得自动补发这一类写入。

#### 8.1.3.6 Modbus `read_many()` 分组算法与示例

分组是**逻辑点到一次或多次 Modbus 请求的编译问题**，不能只写“连续分组”。严格执行以下规则：

1. 按输入顺序保存 `(输入位置, point_id)`；同一测点重复出现可共享协议读取，但输出必须恢复重复位置。
2. 检查可读权限、单点寄存器类型、数量、地址范围和编码长度；一个点自身超过对应协议单帧可表示范围，直接报告配置错误，不跨请求拆分这个点。
3. 将去重后的测点按 `(slave_id, register_type)` 分桶；**不同 Unit ID 或寄存器区绝不合并**。每桶按起始地址排序，区间为 `[address, address+count)`。
4. 从首个区间建立候选组 `[start,end)`，计算下一个点与当前组的空洞长度 `gap = max(0, next.start - end)`；**仅当 `gap <= read_merge_max_gap`，且合并后的完整跨度 `next.end - start` 不超过所用功能码的单次请求上限，才能合并**。
5. 遇到不满足条件时封存当前组，从该点另起一组；同一组的重复地址只请求一次，组内不存在额外写入动作。
6. 按组执行 FC01～FC04。解码时以 `point.address - group.start` 为偏移截取数据，逐点赋质量；最后按第 1 步保存的输入位置恢复完整返回序列。
7. 读取计划缓存键为完整 `tuple(point_ids)`，值包含分桶、地址区间和位置映射；缓存容量及合并间隔由配置控制。配置调整或相关点表寻址变化时，只失效受影响计划；其他计划可复用。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["read_many 输入，记录每个请求位置"] --> B["查 read-plan LRU"]
    B --> C{"计划命中且版本有效？"}
    C -->|是| J["执行已有分组计划"]
    C -->|否| D["按 slave_id + register_type 分桶，重复点去重"]
    D --> E["每桶按 address 升序排序"]
    E --> F["候选组：start=min地址、end=max结束地址"]
    F --> G{"gap ≤ read_merge_max_gap 且新跨度 ≤ 对应功能码上限？"}
    G -->|是| H["并入组，更新 end"]
    G -->|否| I["封存旧组，从当前点开启新组"]
    H --> K{"还有测点？"}
    I --> K
    K -->|是| G
    K -->|否| L["缓存计划，按配置的 LRU 容量淘汰"]
    L --> J
    J --> M["对各组执行 FC01～FC04 并检验响应"]
    M --> N["按组内偏移解码，按输入原位置恢复重复点"]
    N --> O["返回 ProtocolSample 有序元组"]
```
<p class="figure-caption">图 8-13 Modbus 读计划编译、分组、执行与重排</p>

<p class="table-caption">表 8-18 Modbus 分组示例（Holding Register，Slave=1）</p>

| 点 | 地址区间（左闭右开） | 与前组空洞长度 | `read_merge_max_gap=2` | `read_merge_max_gap=0` |
|---|---|---:|---|---|
| A | `[100,102)` | — | G1 | G1 |
| B | `[103,105)` | 1 | G1，合并后请求 `[100,105)` | G2 |
| C | `[109,110)` | 4 | G2 | G3 |
| D（Input Register） | `[105,106)` | 不适用 | 另一区域 G3 | 另一区域 G4 |

输入序列例如 `[C,A,B,A,D]`，输出必须仍为 `[C,A,B,A,D]`；`A` 的两次出现对应同一采样值但占两个输出位置。若合并跨度超过 FC03 的寄存器上限，即使空洞符合配置，也必须拆组。**协议上限（如常用 FC03/04 单请求最多 125 寄存器、FC01/02 最多 2000 bit）不是可用配置覆盖的上限**；在原生库或设备实施了更严格限制时取更小值。

#### 8.1.3.7 Modbus 操作完整性矩阵

<p class="table-caption">表 8-19 Modbus TCP 全部公共操作的实现与结果</p>

| 操作 | 支持 | 关键机制与返回/异常 |
|---|---|---|
| `connect()` / `close()` | 是 | TCP 建连、新一次性 Session；关闭收敛在途任务，保留静态寻址/计划缓存 |
| `is_open()` / `health()` | 是 | 本地会话状态和已配置可读健康点；未配置健康点使用有效候选点；不得自动重连 |
| `read_one()` | 是 | 按 FC01/02/03/04 单点读取和解码 |
| `read_many()` | 是 | 按 Unit ID、寄存器区及可调空洞分组，执行真实连续区间读取；输入位置和重复点保留 |
| `write_one()` | 是 | Coil/holding point，按 FC05/FC06/FC16 执行；单点多寄存器不等于多逻辑点写 |
| `write_many()` | **不支持** | 抛 `ProtocolCapabilityError` |
| `subscribe()` | **不支持** | 抛 `ProtocolCapabilityError`；不得用周期轮询伪装远端订阅 |
| `listen()` | **不支持** | 抛 `ProtocolCapabilityError`；TCP 主站请求/响应不等于主动上送监听 |
| `interrogate()` | **不支持** | 抛 `ProtocolCapabilityError` |
| `update_point_table()` | 目标支持 | 差异更新寻址索引，在线只读验证，失效受影响读取计划，不重连 |

**写入规则：**每个 `write_one()` 必须独立校验访问权限、数值编码、所选功能码、回显与整体 Deadline。`FC16` 只支持同一逻辑点内部连续寄存器的写入；**不允许把多个逻辑点聚合成一次写入来规避 `write_many()` 不支持的契约**。

### 8.1.4 IEC104 协议通信

**固定二次开发实现：**使用 `hat-drivers` 的 `hat.drivers.iec104` asyncio 连接与 ASDU 收发能力。Core 以 (CA,IOA,Type,COT) 关联读请求 `C_RD_NA_1` 与响应，站/组/计数器召唤分别管理确认和结束证据；写入保留直接执行或选择—执行的 ACT_CON/ACT_TERM 等真实确认阶段。Core 处理 Future、地址锁、监听分发和超时，不开发另一套完整 IEC104 TCP 状态机，不以普通发送成功冒充设备控制完成。参考第三方文档：[hat-drivers IEC104](https://hat-drivers.hat-open.com/iec104.html)。

#### 8.1.4.1 会话、站地址和传输参数

IEC104 Driver **固定使用 `hat-drivers` 的 `hat.drivers.iec104`** 实现主站 TCP 客户端；一个 Session 可承载多个 Common Address（CA）。测点由 `(CA, IOA)` 完整定位，CA 范围 **0～65535**，IOA 范围 **0～16777215**；点表定义 Type ID，并校验监视 `M_*` 与控制 `C_*` 方向匹配，同一 `(CA, IOA)` 不允许出现歧义映射。

<p class="table-caption">表 8-20 IEC104 可配置参数总表及协议边界</p>

| 参数 / 配置位置 | 出厂默认值 | 类型与合法条件 | 用途与生效时机 |
|---|---|---|---|
| `endpoint.host`（设备实例） | 无，必填 | 非空主机名或 IP | 从站 TCP 地址，建连时生效 |
| `endpoint.port`（实例/型号） | 2404 | 1～65535 | 从站 TCP 端口，可覆盖 |
| `k` | 12 | 正整数，受协议栈窗口能力约束 | I 帧发送窗口，新 Session 生效 |
| `w` | 8 | 正整数且 `w ≤ k` | 接收确认阈值，新 Session 生效 |
| `t0` | 5 s | 正有限数 | 建连及启动数据传输等待，新 Session 生效 |
| `t1` | 5 s | 正有限数 | I 帧/控制确认传输定时器，新 Session 生效 |
| `t2` | 1 s | 正有限数且 `t2 ≤ t1` | 延迟确认定时器，新 Session 生效 |
| `t3` | 10 s | 正有限数 | TESTFR 保活定时器，新 Session 生效 |
| `read_timeout` | 2 s | 正有限数 | `read_one()` 的业务响应等待上限，不延长整体 Deadline |
| `command_timeout` | 3 s | 正有限数 | 写入每一确认阶段的内部等待上限，不延长整体 Deadline |
| `interrogation_timeout` | 5 s | 正有限数 | 每个 CA 的召唤业务等待上限，不延长整体 Deadline |
| `timezone` | `null` | `null` 或有效 IANA 时区 | CP56Time2a 时间解释，更新后适用于新解码 |
| `health_point` | `null` | `null` 或已配置监视点 `point_id` | 当前 `health()` 为被动检查，不主动读取此点 |
| `listener_queue_capacity`（现有配置） | 256 批 | 正整数 | Listener 有界队列，新建 Listener 生效 |
| 点表 `ca` / `ioa` / `type_id`（协议边界） | 无，按测点定义 | CA 0～65535；IOA 0～16777215；类型与方向匹配 | 属于 PointTable，而非 Session 默认选项 |

`listener_queue_capacity` 属于 IEC104 Listener 资源容量要求，须核验当前 `inst_dev_ext_iec104`、RuntimeConfig 与 Driver 是否存在完整字段传递；缺失时明确列为设计—配置 GAP，不从未受控配置来源加载。站/组召唤的组号范围属于协议语义，不允许通过配置扩展。参数默认值只在本表定义。

`connect()` 必须等待底层 Session 开启且数据传输使能（STARTDT）后才能报告成功；收到 STOPDT 或底层断连时应使待处理读、控制和召唤请求以明确异常结束。会话内发送操作串行化；相同 `(CA, IOA)` 的在途请求通过锁避免相互覆盖，站/组召唤按 CA 串行协调。

#### 8.1.4.2 主动单点读取与监视报文

`read_one()` 仅接受已配置的监视型 `M_*` 点，按对应 `(CA, IOA)` 发送 `C_RD_NA_1` 读取请求，以 COT、地址及 Type ID 关联匹配响应，严格检查类型和超时。超时、连接异常或取消时隔离旧 Session，避免迟到报文污染新请求；**`read_many()` 不受支持**。

本地监听 `listen(points, callback)` **只在已有连接上注册监听器**，不向远端注册、不开新 TCP 连接、不自动总召；空点列表表示监听点表内全部已配置点。`_dispatch()` 依据 COT 将自发上送、请求数据、召唤数据分流；监视类型与配置不匹配、未知 `(CA, IOA)` 或测试帧不得作为有效点值投递。多条有效报文可组成一个回调批次。

#### 8.1.4.3 监视类型、质量及 CP56Time2a 时间

监视报文的数值和质量由 IEC104 Codec 解码。`invalid` 标志映射 `BAD`；`non_topical`、`substituted`、`blocked`、`overflow`、`adjusted` 等标志映射 `UNCERTAIN`；未出现异常质量标志映射 `GOOD`。只读接收侧不因 `BAD` 质量直接丢弃合法的监视点。

有效 `CP56Time2a` 仅在配置了设备时区且日期、夏令时标记及歧义时间校验通过时转换为 UTC，并标记 `timestamp_source=device`；设备时间缺失、无效或无法消除时区歧义时回退到接收端 UTC，标记 `local`。不依赖服务器本地时区。样本携带 `ca`、`ioa`、`cot` 便于追溯协议来源。

#### 8.1.4.4 控制命令和确认状态

点表按 Type ID 定义控制对象；支持单点、双点、归一化、标度和浮点设定值等已编码的 `C_*` 控制类型。控制分为 `direct`（直控）与 `select_execute`（选择—执行）。发送前严格检查类型、数值及点方向，未发出时可确认失败。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A([write_one]) --> B["校验点表、Type ID 与数值"]
 B --> C{"本地校验合法?"}
 C -->|否| F[/CONFIRMED_FAILURE/]
 C -->|是| D{"选择—执行模式?"}
 D -->|是| E["发送 SELECT 并等待 ACT_CON"]
 E --> S{"选择得到可信肯定确认?"}
 S -->|否且明确拒绝| F
 S -->|超时或证据不足| U[/UNKNOWN 并隔离 Session/]
 S -->|是| X["发送 EXECUTE"]
 D -->|否| X
 X --> H["按 point.confirmation 等待 ACT_CON 或 ACT_TERM"]
 H --> I{"确认信息可靠?"}
 I -->|肯定| Y[/CONFIRMED_SUCCESS/]
 I -->|明确拒绝且能确认未执行| F
 I -->|结果不确定| U
```
<p class="figure-caption">图 8-14 IEC104 控制确认与不确定结果</p>

**控制会话。** Modbus TCP 核对事务关联、功能码、地址和回显。ADS 必须保留已进入原生线程的调用所有权。两者均不得对不确定写入隐式重试。IEC104 的 direct 和 select_execute 与执行确认阶段独立。选择成功只授权随后同对象执行，选择过程跨过截止则禁止再发执行。act_con 表示执行肯定确认即完成该协议事务，不登记等待终止的永久占位。act_term 必须先收到匹配的肯定执行确认，再收到匹配的肯定终止。不得以迟到终止结算新选择或新确认。超时后不自动降级。按站端互操作资料配置同址串行行为。

相同地址的控制操作必须串行。`ACT_CON` / `ACT_TERM` 是两种不同确认阶段，按点配置的 `confirmation` 判定是否完成；不能把已经收到执行确认误认为物理到位。若已收到执行 `ACT_CON`、尚在等待 `ACT_TERM`，后续同地址控制请求不得绕过未结清状态。超时、连接中断、取消或否定终止不能被简单裁定为未执行；结果不明时隔离连接并返回 `UNKNOWN`（调用方主动取消可传播取消异常，但必须记录和保留后台写入结果不明证据），调用方负责后续人工或状态核对。`write_many()` 明确拒绝。

#### 8.1.4.5 站、组和计数器召唤

`interrogate(InterrogationRequest)` 按 `kind=station/counter`、可选 CA、可选 group 执行显式召唤；站召分组范围为 **1～16**，计数器分组范围为 **1～4**。未指定 CA 时遍历点表内的已配置 CA；未知 CA 拒绝。站召发送 `C_IC_NA_1`，计数器召唤发送 `C_CI_NA_1`（计数器采用 READ 冻结码），等待对应 CA 的召唤完成证据。仅收集此次召唤范围、地址及类型匹配的监视样本；多 CA 依次处理。失败时不得把部分样本伪装为完整结果；通过 `IEC104InterrogationIncompleteError` 携带已收到的部分样本、CA 与失败原因。

#### 8.1.4.6 上送缓存、健康与异常隔离

每个监听句柄拥有由 `listener_queue_capacity` 配置的有界队列（默认值见表 8-20）；满时置为故障并取消监听任务，**不静默丢最旧批次继续运行**。监听回调异常同样令 Listener 失效；`health()` 检查 Session 可用性及 Listener 故障，不自动发送 `C_RD_NA_1` 或重启监听。`listener.close()` 取消消费任务并在限定时间内等待回收；Driver 关闭时须使全部待读、待写、待召唤请求失败、关闭 Session 并注销 Listener。IEC104 传输层保活与业务主动读、总召必须严格区分。

#### 8.1.4.7 IEC104 地址并发、接收循环与 Session 隔离

`_IEC104Session` 持有唯一 `hat.drivers.iec104.Connection`、接收循环 Task 与 `_send_lock`，连接必须等到 STARTDT 使能才视为打开。`IEC104Driver` 以 `(CA, IOA)` 键管理读请求 Future、控制 Future 和独立地址锁，站/组/计数器召唤以 CA 维度串行。同一 TCP 上不同地址可并发等待响应，但原生 `send` 入口经过 Session 锁；这不等同整个多地址操作原子执行。`read_many/write_many` 均明确拒绝。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant Host as "调用方"
    participant Driver as "IEC104Driver"
    participant Session as "_IEC104Session"
    participant Peer as "IEC104 从站"
    Host->>Driver: read_one(point_id)
    Driver->>Driver: 锁定 (CA, IOA)，登记 Future
    Driver->>Session: send(C_RD_NA_1)
    Session->>Peer: 发送请求
    Peer-->>Session: 监视数据 APDU
    Session->>Driver: 唯一接收循环分发数据
    Driver->>Driver: 校验 CA/IOA/Type/COT，完成 Future
    Driver-->>Host: ProtocolSample
    Note over Host,Driver: 超时/断连/取消时隔离旧 Session，不复用悬挂 Future
```
<p class="figure-caption">图 8-15 IEC104 单点读取、Future 关联与地址锁</p>

上送与召唤由唯一接收循环按 CA、IOA、COT 分派，`listen()` 只注册本地监听句柄，不创建远端订阅。接收队列容量由 `listener_queue_capacity` 配置，溢出导致 Listener 故障并在 `health()` 中报告；与 ADS 的“满时丢旧批次”策略不同。断线/STOPDT 后先完成或失败化全部待读、控制和召唤 Future，再收敛发送与接收任务并关闭旧 Connection；清理未完成时不能接入替代 Session。点表热更新保留相同 `(CA,IOA)` 的锁，避免在途请求与更新后请求并发占用同一地址。

#### 8.1.4.8 IEC104 监听、总召分发关系与完整操作矩阵

IEC104 的 `listen()` 和 `interrogate()` 是两个**独立入口**：监听只在当前 Session 上登记本地过滤器及消费句柄；总召主动向从站发送对应 CA/组请求并等待匹配的结束证据。相同接收循环可以接收自发、单点读取和总召报文，但必须依据 `(CA, IOA, Type ID, COT, 会话代际)` 区分归属，防止把自发报文误算成一次总召的完整结果。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["IEC104 Session 唯一接收循环"] --> B["解码 APDU 并校验 CA/IOA/Type/COT"]
    B --> C{"与哪类在途操作匹配？"}
    C -->|单点 C_RD| D["完成同地址 read_one Future"]
    C -->|召唤匹配| E["按 CA/组归集样本并等待 ACT_TERM"]
    C -->|有效监视上送| F["匹配本地 Listener 的点过滤器"]
    C -->|控制确认| G["完成对应写入确认阶段"]
    C -->|无匹配或报文异常| H["诊断计数及丢弃无效投递"]
    D --> I{"同时符合主动监听发布条件？"}
    E --> I
    F --> I
    I -->|是| J["投递有界 Listener 队列，执行 callback"]
    I -->|否| K["仅交付对应请求"]
    J --> L{"队列溢出或回调异常？"}
    L -->|是| M["Listener 故障隔离并显式报告"]
    L -->|否| N["继续接收"]
```
<p class="figure-caption">图 8-16 IEC104 统一接收循环与读取、监听、总召、控制分流</p>

<p class="table-caption">表 8-21 IEC104 全部公共操作的实现与结果</p>

| 操作 | 支持 | 关键机制与返回/异常 |
|---|---|---|
| `connect()` / `close()` | 是 | TCP + STARTDT；断链失败化待读/待写/待召唤 Future 并清理 Listener |
| `is_open()` / `health()` | 是 | 被动检查连接/STARTDT/接收循环和 Listener 状态；不自动读或总召 |
| `read_one()` | 是 | `C_RD_NA_1`，按 CA/IOA/Type/COT 匹配响应；单地址在途串行 |
| `read_many()` | **不支持** | 抛 `ProtocolCapabilityError`；不能通过多个 `read_one()` 伪装 |
| `write_one()` | 是 | 直控或选择—执行，按实际确认阶段报告三态，未完成请求保持隔离 |
| `write_many()` | **不支持** | 抛 `ProtocolCapabilityError` |
| `subscribe()` | **不支持** | 抛 `ProtocolCapabilityError`；本地 `listen()` 不属于远端注册订阅 |
| `listen()` | 是 | 本地注册监视点过滤器，接收自发报文并消费有界队列；不自动总召 |
| `interrogate()` | 是 | 站、组、计数器召唤，按 CA/组/COT/终止证据归集，部分完成须报告异常 |
| `update_point_table()` | 目标支持 | 差异更新 CA/IOA/Type 映射和反向索引，协调在途锁与 Listener，不重连 |

**站/组/计数器召唤处理：**调用方指定目标 CA（或当前配置 CA 集合）、`kind`、`group`，Driver 对每个 CA 建立受整体 Deadline 约束的召唤上下文，发出 `C_IC_NA_1` 或 `C_CI_NA_1` 并匹配确认、监视数据和终止证据；只有上下文完成才返回完整样本集合。召唤范围内某些点未上送并不自动说明不存在，且未完成时应返回包含部分样本及原因的明确异常。`interrogation_timeout` 为每次业务操作的内部上限，不能重新开始外层整体 Deadline。监听队列容量可配置，不可把监听的上送缓存当作总召结果缓存。

### 8.1.5 三协议差异及扩展约束

<p class="table-caption">表 8-22 三协议实现语义差异</p>

| 项目 | ADS | Modbus TCP | IEC104 |
|---|---|---|---|
| 地址标识 | AMS Net ID、Runtime Port、Symbol → Group/Offset | Unit ID、区域、寄存器地址 | CA、IOA、Type ID |
| 主动读取 | 单点、Sum Read | 单点、连续区域合并读 | C_RD_NA_1 单点 |
| 批量写入 | Sum Write，逐点确认 | 不支持多逻辑点 | 不支持多逻辑点 |
| 数据推送 | 远端 Notification 订阅 | 无原生推送 | 本地接收从站自发上送 |
| 通道健康 | PLC `read_state` 与 RUN 状态 | 读健康点/首个可读点 | 被动检查 Session 与 Listener |
| 推送缓冲上限 | 由 `notification_queue_capacity` 配置；满时淘汰最旧 | 不适用 | 由 `listener_queue_capacity` 配置；满时故障隔离 |
| 来源时间 | 读操作本地；通知可用 ADS 时间 | 本地接收时间 | 有效 CP56Time2a 或本地回退 |
| 连接清理 | 订阅、Session、本地 AMS 资源 | 在途事务收敛后关闭 TCP | 失败待决请求、Listener、Session |

协议 Driver 公开行为是长期稳定的技术契约；具体缓存容量、区块阈值等反映本章采用的实现机制，更改时必须同步评估吞吐、背压、丢数语义及测试。新增协议须显式注册工厂，逐项声明真实能力，提供完整的地址映射、Codec、Session 和资源清理，并覆盖支持、不支持、异常、超时、取消与重复调用场景。

### 8.1.6 协议级测试与验收重点

本节只定义技术验收口径；测试文件、Marker、UC/UR 追溯及执行结果**统一在第 10 章管理**，不在此重复编写测试清单。

<p class="table-caption">表 8-23 协议通信应验证的关键行为</p>

| 协议 | 功能主路径 | 故障与边界 |
|---|---|---|
| ADS | AMS 初始化、路由、RUN 校验、Symbol 映射、单点及 Sum 读写、Notification 批次 | Sum 子项错误、订阅积压、路由注册取消、关闭未收敛、写入结果不明 |
| Modbus TCP | 四种读取区域、连续请求合并、FC05/06/16 写入、健康点 | 响应功能码/长度/回显不符、批量重复点、客户端取消后的在途事务、非法写点 |
| IEC104 | STARTDT、监视读、监听自发上送、直控/选择执行、站组/计数器召唤 | COT/Type ID/CA/IOA 错配、控制确认超时、部分召唤、CP56 时区异常、Listener 溢出 |
| 共性 | 统一样本质量与时标、能力声明、幂等关闭、点表更新 | 未支持能力拒绝、取消不伪造完成、未知写入结果不盲目重发 |


### 8.1.7 接口与实现边界：数据与工业协议公共能力

Core 继续提供 ADS、IEC104、Modbus TCP 的类型化点表和协议编码基础，保留 BusinessPoint 原生/通用 dtype、单位与质量、时间戳、序列等通用数据结构。实际工业 Server/Client 的任务生命周期由 Gateway/Collector 等业务模块控制。协议写入成功不等于 Commander 控制执行已 APPLIED；不能从 Core 直接绕过 Commander/Fencing 发出物理控制。


**写请求发送证据。** ProtocolWriteResult 增加可缺失的 dispatched_at，类型为带 UTC 时区的时间。真实适配器只能在明确观测到目标写请求交给传输层时填入。对 IEC 104 选择与执行分开的操作，使用执行请求，不使用选择或激活确认。批量写按实际传输分组关联原始点；同一请求可共享时标。驱动仅暴露完成回调时保持缺失，禁止推算。发送观测与协议结果、资源结算彼此独立，Core 不产生试验或控制身份。

## 8.2 非侵入式观测与横切设施


### 8.2.1 目标、装配位置及非侵入式判据

**非侵入式**指日志上下文、请求耗时、调用次数与分布式 Trace 由进程装配层和技术边界自动收集，业务函数保留原有签名、返回值、异常和执行顺序；不要求业务方法调用 `log_metric()`、`start_span()`、`set_request_id()` 等 Core 观测函数。允许**进程入口一次性注册** Handler、Filter、Interceptor 或自动埋点中间件；这种装配不属于业务逻辑侵入。对无法通过边界自动感知的业务语义事件（例如控制命令已物理执行）不伪装成通用观测结果，而由业务模块自行定义。

<p class="table-caption">表 8-24 非侵入式接入技术与职责</p>

| 能力 | 非侵入式实现位置 | 选型 | 业务代码需要修改？ |
|---|---|---|---|
| 结构化日志 | 进程入口注册 `logging.Handler`、`Filter`、`Formatter` | Python 标准库 `logging`；Core 提供 `JsonFormatter` 与有界异步 Handler | 否；已有 `logging.getLogger()` 调用不变 |
| Request-ID | HTTP/ASGI Middleware、gRPC 服务端及客户端 Interceptor、`contextvars` | `contextvars` + `grpc.aio.ServerInterceptor`，HTTP 使用 ASGI 中间件 | 否；入口装配一次 |
| 请求级耗时与调用计数 | HTTP/gRPC Interceptor、协议边界 Wrapper | `prometheus-client` Histogram/Counter（首版唯一指标后端） | 否；在边界包装 |
| 分布式 Trace | HTTP/gRPC 自动埋点及上下文传播 | `opentelemetry-api`、`opentelemetry-sdk`，可选 `opentelemetry-instrumentation-grpc`、`opentelemetry-instrumentation-fastapi`、OTLP Exporter | 否；入口装配、出站传播 |
| 异常观测 | 同一 Interceptor/Wrapper 捕获并记录，随后原样抛出 | Python `logging.exception()`、Histogram/Counter 及 Span 状态 | 否；不得吞异常或更改写入三态 |

仓库现有依赖包含 `grpcio`、`prometheus-client`；OpenTelemetry 相关包**是目标方案的新增可选依赖，当前 `pyproject.toml` 尚未声明**。不引入自建 Trace 协议。不同观测后端由宿主决定，Core 不自行启动业务网络服务，也不统一接管全局根 Logger 的所有权。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    IN["HTTP / gRPC / 协议调用"] --> MW["入口 Middleware / Interceptor"]
    MW --> CTX["绑定 Request-ID 与 Trace 上下文"]
    CTX --> BIZ["原业务 Handler 或 Driver"]
    BIZ --> OBS["边界计时、状态统计和异常观测"]
    OBS --> RET["原返回结果或原异常"]
    MW -.-> LOG["logging Filter / Formatter"]
    OBS -.-> MET["Prometheus 指标"]
    OBS -.-> TRC["OpenTelemetry Trace"]
```
<p class="figure-caption">图 8-17 横切能力仅在技术边界装配，不改变业务函数</p>

**约束：**禁用全部观测时，原业务依然可执行；业务模块不 import Core 具体指标 SDK 或 OTLP Exporter；不依赖 Collector/Commander 等业务包；审计日志不属于可丢弃的普通观测数据。

#### 8.2.1.1 横切能力组件职责

<p class="table-caption">表 8-25 横切能力组件职责</p>

| 组件 | 位置 | 职责 |
|---|---|---|
| 观测装配 | `crosscutting/observability.py` | 配置、装配句柄、指标记录与 HTTP 中间件 |
| 请求关联上下文 | `crosscutting/correlation.py` | Request-ID 归一化及并发上下文隔离 |
| gRPC 关联传播 | `crosscutting/grpc_correlation.py`、`crosscutting/client_correlation.py` | gRPC 服务端与客户端拦截器 |
| Trace | `crosscutting/tracing.py` | OpenTelemetry Provider 与 Span 传播 |
| 协议被动观测 | `crosscutting/observed_protocol.py` | 包装公开协议端口，采集通用操作指标 |
| 日志 | `crosscutting/log_setup.py`、`crosscutting/async_log.py` | 日志格式、文件轮转和有界异步输出 |

横切能力对外统一由 `crosscutting/__init__.py` 明确导出；主动网络与工业协议诊断不属于横切组件。Protobuf 标量编解码属于 Contracts，Core 不再维护 `rpc/scalar_codec.py`。

### 8.2.2 非侵入式装配流程和公共接口

推荐将 `ObservabilitySettings`（不可变配置）、`configure_observability(settings, service_name)`（进程入口装配并返回 `ObservabilityHandle`）、`ObservabilityHandle.close()`（出口资源回收）及各技术边界拦截器作为**目标公共 API**。由宿主解析任意配置路径并将数据传入 Core；Core 不自动读取固定路径或在 import 时改变进程全局配置。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant Main as 宿主进程入口
    participant Obs as Core 观测装配器
    participant RPC as HTTP/gRPC 容器
    participant Biz as 原业务 Handler
    participant Exp as 指标/Trace 出口
    Main->>Obs: configure_observability(settings)
    Obs-->>Main: Handler / Provider / Interceptor
    Main->>RPC: 注册 Interceptor / Middleware
    RPC->>Biz: 调用原 Handler
    Biz-->>RPC: 原结果或异常
    RPC-->>Exp: 非阻塞上报观测记录
    RPC-->>Main: 原结果或异常
    Main->>Obs: shutdown_observability()
```
<p class="figure-caption">图 8-18 进程级一次装配及业务边界自动观测</p>

统一装配 API 的服务端/客户端拦截器需分别适配 `grpc.aio`，并保证装配幂等（同一宿主重复注册不重复计数/重复输出）、不在库导入时启动后台线程、不同进程的资源独立、停止时有整体 Deadline，并在观测出口失败时隔离错误。观测装配、指标记录器、Trace 适配器、协议观测 Wrapper 及 gRPC 传播均以本章规定的公开行为和资源契约为准；组件存在不代表跨模块装配、真实出口或运行场景已经通过验收。

**统一装配器目标 API（进程入口一次调用，不改业务 Handler）：**

```python
from dataclasses import dataclass
from collections.abc import Sequence
from typing import Protocol
import grpc

GrpcClientInterceptor = (
    grpc.aio.UnaryUnaryClientInterceptor
    | grpc.aio.UnaryStreamClientInterceptor
    | grpc.aio.StreamUnaryClientInterceptor
    | grpc.aio.StreamStreamClientInterceptor
)

@dataclass(frozen=True, slots=True)
class ObservabilitySettings:
    # 解析后的 logging / correlation / metrics / tracing 子配置，见表 8-30
    logging: LoggingSettings
    correlation: CorrelationSettings
    metrics: MetricsSettings
    tracing: TracingSettings

class ObservabilityHandle(Protocol):
    @property
    def grpc_server_interceptors(self) -> Sequence[grpc.aio.ServerInterceptor]: ...

    @property
    def grpc_client_interceptors(self) -> Sequence[GrpcClientInterceptor]: ...

    def instrument_asgi(self, app: object) -> None: ...
    async def close(self, *, timeout: float) -> None: ...

def configure_observability(
    settings: ObservabilitySettings, *, service_name: str,
) -> ObservabilityHandle: ...
```

> 上述为公共接口契约示意；具体方法签名应与公开 API 定义一致，特别是 `instrument_asgi`、`close` 的输入、返回与资源所有权。

<p class="table-caption">表 8-26 统一装配器调用契约</p>

| 调用 | 输入 | 结果与责任 |
|---|---|---|
| `configure_observability(settings, service_name=...)` | 完整已校验配置；非空服务名 | 返回唯一拥有日志 Handler、指标 Registry、Tracer Provider/Exporter 等资源的句柄；不修改业务方法或自行启动 RPC 服务器 |
| `handle.grpc_server_interceptors` | 无 | 提供 gRPC 入站请求关联、调用/耗时/错误观测；适用于四种 RPC 流形态 |
| `handle.grpc_client_interceptors` | 无 | 注入传播 Metadata/Trace Context，并观测对外 RPC；不改变返回值与异常 |
| `handle.instrument_asgi(app)` | 宿主创建的 ASGI App | 装配一次 HTTP 请求关联、指标和 Trace，重复调用幂等，禁用项不注册 |
| `await handle.close(timeout=...)` | 正有限秒数 | 在整体期限内 Flush/Shutdown，记录出口不完整情况；不负责关闭业务服务和通信 Driver |

**幂等与全局状态：**同一进程、同一 `service_name`、等价规范化配置允许复用句柄，采用引用计数或可验证的唯一所有权，禁止重复注册；配置不同时立即拒绝并报告差异，不在运行中悄悄替换已有 Logger/Provider。宿主退出时只有最后一个所有者释放共享 exporter。Python `logging` 根 Handler 与 OTel Provider 是进程级资源；不得由不同服务反复 `force=True` 清空他人的 Handler。可观测性关闭或 exporter 故障不改变业务响应和错误码。指标 Registry 使用实例级归属；不把设备 ID、point ID、request ID 放入 Prometheus 高基数标签。标准 `x-request-id` 用于调用关联，Trace Context 使用 W3C `traceparent`/`tracestate`；二者互不假定等价。内部协议 Driver 若需要观测，必须由外层 Wrapper/工厂装配，直接裸用 Driver 不声称自动全链路埋点。

#### 8.2.2.1 当前可直接使用的 gRPC 关联示例

下面是**入口装配片段**（不是完整可运行服务器），仅使用当前仓库已有的接口。业务 `Servicer` 的实现无需添加 `request_id` 参数或调用 ContextVar。

```python
import grpc
import logging

from core.infrastructure.crosscutting.correlation import RequestIdFilter
from core.infrastructure.crosscutting.grpc_correlation import RequestIdServerInterceptor

# 在进程入口装配，日志 Filter 实际绑定到 Handler。
handler = logging.StreamHandler()
handler.addFilter(RequestIdFilter())
handler.setFormatter(logging.Formatter("%(levelname)s [%(request_id)s] %(message)s"))
logging.getLogger().addHandler(handler)
server = grpc.aio.server(interceptors=[RequestIdServerInterceptor()])
# add_*_Servicer_to_server(servicer, server) 仍按既有业务代码注册。
# server.add_insecure_port(...) / await server.start() 属于宿主进程职责。
```
**示例 8-1 gRPC 服务端非侵入式 Request-ID 装配**

> 说明：进程入口应避免重复添加同类 Handler；本示例展示 Filter 的实际装配位置。服务端 `RequestIdServerInterceptor` 会从 `x-request-id` Metadata 提取或生成请求 ID，绑定到 `contextvars`，自动覆盖 Unary/Streaming Handler。出站 Metadata 传播由宿主入口装配的客户端拦截器负责，不能假定服务端拦截器自动覆盖全部出站调用。

#### 8.2.2.2 目标统一装配示例

下例为**装配用法示意**；装配位置在宿主进程入口，不触碰 `GetStatus` 等业务 Handler。

```python
# 非规范性 API 示意：该段不是现行可调用 API，不得作为运行能力验收依据。
settings = load_observability_settings(config_dict["observability"])
observability = configure_observability(settings, service_name="collector")
server = grpc.aio.server(interceptors=[*observability.grpc_server_interceptors])
# 业务 Servicer 注册及 Handler 逻辑保持原样。
try:
    await run_server(server)
finally:
    await observability.close()
```
**示例 8-2 目标统一装配方式（业务代码无埋点调用）**

#### 8.2.2.3 HTTP/FastAPI 应用接入示例

对于采用 FastAPI 的宿主，仅在应用启动/装配文件中注册自动埋点；路由函数与业务服务的签名均保持不变。以下为 **OpenTelemetry 可选依赖安装后** 可使用的框架自动埋点方式。`RequestIdASGIMiddleware` 通过 `core.infrastructure.crosscutting` 的公开入口提供；示例仅说明宿主装配边界。

```python
from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

app = FastAPI()
FastAPIInstrumentor.instrument_app(app)
# 目标 Core Request-ID 中间件：在宿主入口注册一次即可。
# app.add_middleware(RequestIdASGIMiddleware)
# 现有 @app.get(...) 路由和业务 Handler 无需增加埋点代码。
```
**示例 8-3 FastAPI 在入口装配可选 OTel 自动埋点**

HTTP 自动埋点不会替代 gRPC 出站 Metadata 注入；应用同时使用两种传输时，两侧各自安装一次边界适配器。自动装配应具备全局/应用级重复注册检测；同一入口不得混用 OTel 自动埋点与产生相同 Span 的手工拦截器。

### 8.2.3 日志格式、字段、输出与轮转

#### 8.2.3.1 统一 JSON Lines 日志格式

**默认日志格式为 JSON Lines：每条 LogRecord 序列化为一行 UTF-8 JSON，输出 UTC ISO 8601 时间戳。** 可配置 `text` 以兼容终端阅读；业务原有 `logger.info()`、`logger.exception()` 用法不变。

<p class="table-caption">表 8-27 日志字段契约</p>

| 字段 | 类型 | 含义与要求 |
|---|---|---|
| `timestamp` | `str` | UTC RFC3339 / ISO 8601 格式，例如 `2026-11-06T01:00:00.000Z` |
| `level` | `str` | `DEBUG`、`INFO`、`WARNING`、`ERROR`、`CRITICAL` |
| `service` | `str` | 由宿主入口提供的服务名，不在业务 Handler 中填充 |
| `logger` | `str` | `LogRecord.name` |
| `message` | `str` | `LogRecord.getMessage()`，一行 JSON 转义换行 |
| `request_id` | `str\|null` | 由 ContextVar 自动注入；无请求时为 null |
| `trace_id`、`span_id` | `str\|null` | 当当前 OTel Span 有效时自动附加；否则为 null |
| `exception` | `str\|null` | 发生异常时的安全格式化堆栈；无异常为 null |
| `attributes` | `object` | 经白名单过滤的低敏扩展字段，默认空对象 |

```json
{"timestamp":"2026-11-06T01:00:00.000Z","level":"INFO","service":"collector","logger":"collector.grpc","message":"GetStatus completed","request_id":"a46e4ca3f7394cb69f17bc530f4d28b2","trace_id":null,"span_id":null,"exception":null,"attributes":{"rpc":"GetStatus","duration_ms":12.6}}
```
**示例 8-4 结构化日志单行格式（示例值）**

日志字段必须进行敏感信息过滤：密码、Token、证书私钥、ADS 路由凭据、协议控制指令的原始载荷、批量采样值默认禁止写入日志。`request_id` 不能用于鉴权或幂等；来自外部的 ID 必须规范化、限长并拒绝控制字符。

#### 8.2.3.2 输出与容量

宿主可启用 `console`、`file` 两种输出；控制台建议 `stderr`。文件按 UTC 日期和容量轮转，每进程独立目录；轮转与保留期通过配置控制。默认按 Logger 级别过滤，普通日志使用有界缓冲与非阻塞投递；溢出时记录聚合丢弃计数，不允许让工业协议 I/O 等待磁盘或远程日志服务。写入强制审计记录是独立业务责任，不得使用可丢弃普通日志通道。

日志组件提供文本与 JSON Lines 输出，统一使用 UTC，支持按日或大小轮转、保留期清理、有界缓冲和 Trace 字段注入。

### 8.2.4 指标采集方案（Prometheus）

首版统一采用项目已依赖的 `prometheus-client`，由边界 Interceptor/Wrapper 自动记录 `Counter`、`Histogram`；实例名称与标签由 Core 定义低基数公共维度，具体业务 KPI 不进入 Core。

<p class="table-caption">表 8-28 公共指标契约</p>

| Metric 名称 | 类型 | 标签（低基数） | 含义 |
|---|---|---|---|
| `windhub_rpc_requests_total` | Counter | `service`,`method`,`status` | 入站 RPC 调用数 |
| `windhub_rpc_duration_seconds` | Histogram | `service`,`method`,`status` | 完整 RPC 耗时 |
| `windhub_protocol_operations_total` | Counter | `protocol`,`operation`,`status` | 协议边界操作次数 |
| `windhub_protocol_duration_seconds` | Histogram | `protocol`,`operation`,`status` | 单次协议操作耗时 |
| `windhub_observability_dropped_total` | Counter | `channel`,`reason` | 普通观测数据丢弃量 |

`device_id`、`point_id`、`request_id`、`trace_id`、IP、设备 Symbol、异常消息**不得作为公共指标标签**；这些高基数字段保留在带采样的 Trace 或日志中。Histogram Bucket 由宿主配置，指标名称采用 `seconds` 等标准单位；Exporter 暴露接口由宿主启动，Core 不自行监听固定端口。

实现方式：gRPC/HTTP 通过 Interceptor 记录请求开始、完成或异常；协议层在 Driver 公开端口外包装计时，不修改具体 ADS/Modbus/IEC104 方法；所有 Wrapper 在 `finally` 中只做观测，不干预原业务返回和异常。批量调用记为一次请求，点数可以作为观测数值而非高基数标签。 **适用范围限定为经宿主装配的入口或包装端口**：绕过包装、直接调用未装配的 Driver 时，不能宣称已自动产生协议级观测；装配器不得反射修改私有方法或猴子补丁全局协议库。

### 8.2.5 分布式 Trace 与上下文传播

目标采用 OpenTelemetry API/SDK，宿主按配置选择 `always_off`、`parent_based_traceidratio` 等采样器；通过 OTLP Exporter 异步、批量导出到可配置地址。生产 Core 不依赖可用 Collector 才能启动，默认关闭远程导出（或按宿主配置开启）；SDK/Exporter 为可选安装依赖。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant Client as HTTP/gRPC 客户端
    participant CInt as 客户端拦截器
    participant SInt as 服务端拦截器
    participant B as 原业务 Handler
    participant EXP as OTel Batch Exporter
    Client->>CInt: 发起请求
    CInt->>SInt: Metadata: traceparent / x-request-id
    SInt->>B: 绑定 ContextVar + 当前 Span
    B-->>SInt: 结果或原异常
    SInt-->>CInt: 原响应
    SInt-->>EXP: 异步批量导出 Span
```
<p class="figure-caption">图 8-19 gRPC 边界自动传播 Trace 和请求关联</p>

HTTP 使用 ASGI Middleware/可选 `opentelemetry-instrumentation-fastapi`，gRPC 使用异步服务端/客户端拦截器或可选 `opentelemetry-instrumentation-grpc`，仅启用**一种**自动埋点路径，防止重复 Span 和重复指标。`traceparent` 采用 W3C Trace Context；`x-request-id` 只承担日志关联，两者不能互相代替。异常 Span 状态必须反映真实结果，但不得把 `UNKNOWN` 写入改写成 `CONFIRMED_FAILURE`。

### 8.2.6 异常隔离、性能和资源回收

<p class="table-caption">表 8-29 观测运行异常与降级规则</p>

| 情况 | 规则 |
|---|---|
| 后端不可达 | 普通观测异步缓冲、有界丢弃或降级，不阻断业务；保留丢弃计数 |
| 日志格式化失败 | 观测层内部记录一次受限错误，不替换业务异常；避免递归 Logger |
| Trace/Metric SDK 未安装 | 配置禁用时无需安装；显式启用却依赖缺失则在进程启动装配阶段报配置错误 |
| 标签/日志爆炸 | 白名单标签、最大字段长度、有界队列和采样 |
| 重复装配 | 拒绝冲突配置或幂等复用，不允许双重计时、双重导出 |
| 进程退出 | 在有界 Deadline 内 Flush/Shutdown；超时报告观测资源未完整收敛，不影响核心协议安全关闭 |
| 执行时间 | 仅本地无阻塞记录，时间基准使用单调时钟；可量化附加开销按第 10.3 节验收 |

### 8.2.7 运行期可观测性参数与装配职责

可观测性字段是 Core 公共库的技术能力；业务服务通过已批准的 RuntimeConfig 或显式组合根参数设置 Logging、Metrics 和 Tracing，Core 不自行加载业务配置文件。日志的具体输出路径可由受控运行环境提供，Trace Endpoint 和访问令牌属于独立运行时资源，不放入业务点表。必要技术字段若当前 Configuration 数据模型尚未暴露，须在相关 Service 配置契约中补齐后使用，不得建立第二份业务配置权威。

<p class="table-caption">表 8-30 观测配置关键字段</p>

| 字段 | 类型/默认值 | 规则 |
|---|---|---|
| `logging.level` | `str` / `INFO` | 标准日志等级 |
| `logging.format` | `jsonl\|text` / `jsonl` | 默认结构化单行 JSON |
| `logging.console` | `bool` / `true` | 是否输出控制台 |
| `logging.file.enabled` | `bool` / `false` | 是否持久化到本地文件 |
| `logging.file.path` | `str\|null` | 启用文件时必填，路径由宿主提供 |
| `logging.file.max_size_mb` | `int` / `100` | 正整数，单文件轮转阈值 |
| `logging.file.retention_days` | `int` / `7` | 正整数，保留期限 |
| `logging.queue_capacity` | `int` / `10000` | 正整数，有界投递缓存 |
| `correlation.enabled` | `bool` / `true` | 开启入口 Request-ID 关联与出站传播 |
| `metrics.enabled` | `bool` / `false` | 启用后依赖 Prometheus 适配层 |
| `metrics.buckets_seconds` | `list[float]` / 由 Core 默认 | 严格递增、有限正数 |
| `tracing.enabled` | `bool` / `false` | 启用后依赖 OTel SDK |
| `tracing.sample_ratio` | `float` / `0.1` | 在 0～1 范围内 |
| `tracing.otlp_endpoint` | `str\|null` | 开启 OTLP 导出时必填，需有受控传输和认证配置 |

**运行配置示例约束：**上述表 10 章观测字段是技术参数契约。宿主将 Configuration 的正式强类型配置或显式受控进程资源参数传入 Core 观测装配器；Core **不读取、保存或合并配置文件**。例如宿主只选择 `logging.level=INFO`、`metrics.enabled=true`、`tracing.enabled=false`，Core 校验后装配对应技术适配器，不派生第二配置权威。

### 8.2.8 验收要点与实际接入边界

1. 在不修改任何业务 Handler 的情况下，仅注册拦截器，即可生成 Request-ID、调用量、耗时与 Trace（启用时）；HTTP 和 gRPC 入站/出站上下文能关联；仅装配了入站适配器时，不得宣称跨服务出站传播已生效。
2. 实际日志按表 8-27 输出合法 JSON Lines；包括异常、无请求上下文、非法 `x-request-id`、中文消息、换行转义及敏感字段过滤。
3. 关停全部横切能力后，业务返回和异常与未装配时一致；Exporter 不可达或队列溢出时，不阻断协议 I/O。
4. 重复注册不造成双份日志、指标、Span；采样率及指标标签预算可配置；观测资源关闭有界。
5. 类型化观测配置的默认值、非法参数、禁用后缺失 OTel 依赖等场景可以独立校验；所有验证结果统一进入第 10 章测试追溯。


### 8.2.9 接口与实现边界：Reload 及线程安全

同一 Service 的目标 `CommonService.ReloadConfig` 由一把操作锁串行化：读取当前完整配置→验证→比较 hash→准备业务资源→原子切换→更新生效摘要→释放旧资源。摘要相同返回 UNCHANGED；切换成功 APPLIED；失败释放新建临时资源并保留旧摘要返回 FAILED；静态监听端口、Consumer 身份等不可安全热换则返回 RESTART_REQUIRED，旧进程不自动退出。Status 必须在同一已生效配置视图中读取 `config_hash`、`config_loaded_at` 与真实 `last_reload_result`，不能看到半应用配置或已废止的全局配置修订号。

`config_hash` 由 Configuration 根据全部正式业务 View 的同一数据库快照计算，各 Service 保存同一个全局哈希；任何 View 数据变化均可能导致尚未 Reload 模块显示 OUTDATED。模块的热重载仍必须遵守实际资源安全切换规则。Configuration 不注册业务 Reload。


## 8.3 公共共享领域对象及基础服务


本章仅展开共享领域模型、资源生命周期和重连机制等技术问题；外部 API 语义已在第 7 章唯一确定。


**专题背景：Storage 宽表协同边界。**

Core 继续提供统一标准标量类型及协议类型约束，复用 ADS REAL/LREAL、Modbus、IEC104 等解码能力；不在 Core 引入 TDengine 或 Storage 依赖。Storage 自己负责类型至 TDengine 的持久映射。Device Instance→DeviceModel→PointTable→BusinessPoint/Units 闭包须可精确解析，供采样/历史 Schema 使用；未知 RAW/字符串最大长度不得猜测。同步设备采样事件时间属于 Collector/Contracts，Core 协议读取保留真实来源值、字节、质量和时间，不执行业务转换；不宣称多次协议读取在物理上同时发生。新增公共能力仅在现有 API 不足且经调用方审查后实施。


### 8.3.1 收录范围与建模原则

Core 仅收录可被多个业务模块复用、字段含义及不变量稳定的领域对象。对象不得直接执行配置文件 I/O、协议通信、RPC 或业务状态迁移。对象之间须区分**直接持有**与**通过 ID 引用**；ID 引用的一致性由装配方或显式的公共校验操作检查，不能依靠 Python 对象引用自动保证。

<p class="table-caption">表 8-31 共享领域对象范围</p>

| 对象组 | 类型及主要源码 | 职责 | 边界 |
|---|---|---|---|
| 设备与站点 | `Site`、`Device`、`DeviceGroup`、`DeviceType`、`DeviceModel`（`domain/site.py`、`device.py`） | 描述现场设备、类别、型号、设备组及其稳定关系 | 不持有 Session、Watchdog、采集任务或运行状态 |
| 测点与点表 | `PointTable`、`Point`、`BusinessPoint`（`domain/point.py`） | 定义设备协议测点与跨设备标准业务量的映射 | 协议专有字段留在 `Point.ext`，由协议 Adapter 校验 |
| 单位及基础类型 | `Quantity`、`Unit`、`UnitCatalog`、`DataType`、`PointAccess`、`Protocol`、`ConnectionEndpoint` | 工程量类别、单位换算、数据类型及端点身份 | 不决定采集或控制策略 |
| 类型与质量边界 | `DataType`、`PointAccess`（Core）；采样质量与时间（Contracts 消息） | Core 提供标量类型与测点访问能力；采样质量、时间由线协议承载 | 不引入 Core `PointValue` 或采集运行状态 |
| 标识 | `DeviceId`、`DeviceModelId`、`DeviceTypeId`、`DeviceGroupId`、`PointTableId`、`BusinessPointId` | 限定标识的语义类型 | `NewType` 属于静态类型标识，不是运行时实体 |

### 8.3.2 设备、型号与测点模型

<p class="figure-caption">图 8-20 设备、型号与测点领域类图</p>

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
    direction TB

    class Site {
        +str site_id
        +str name
        +Mapping devices
    }
    class DeviceGroup {
        +DeviceGroupId device_group_id
        +str name
    }
    class DeviceType {
        +DeviceTypeId device_type_id
        +str name
    }
    class DeviceModel {
        +DeviceModelId device_model_id
        +DeviceTypeId device_type_id
        +PointTableId point_table_id
        +str manufacturer
        +Mapping properties
        +ProtocolOptions protocol_options
    }
    class Device {
        +DeviceId device_id
        +DeviceModelId device_model_id
        +ConnectionEndpoint endpoint
        +tuple device_group_ids
        +bool enabled
        +rename(name) Device
        +change_model(model_id) Device
    }
    class PointTable {
        +PointTableId point_table_id
        +Protocol protocol
        +Mapping points
        +PointTableId parent_id
        +point(point_id) Point
    }
    class Point {
        +str point_id
        +BusinessPointId business_point_id
        +Unit source_unit
        +PointAccess access
        +float scale
        +float offset
        +Mapping ext
    }
    class BusinessPoint {
        +BusinessPointId business_point_id
        +DataType data_type
        +Unit standard_unit
        +coerce(value)
    }
    class ConnectionEndpoint {
        +str host
        +int port
    }

    Site "1" o-- "0..*" Device : devices
    Device "0..*" ..> "1" DeviceModel : device_model_id
    Device "0..*" ..> "1..*" DeviceGroup : device_group_ids
    DeviceModel "0..*" ..> "1" DeviceType : device_type_id
    DeviceModel "0..*" ..> "1" PointTable : point_table_id
    PointTable "1" *-- "0..*" Point : points
    Point "0..*" ..> "1" BusinessPoint : business_point_id
    Device "1" *-- "1" ConnectionEndpoint : endpoint
```

**图例：**实线聚合或组合表示对象直接持有的属性或集合；虚线依赖表示**通过标识符关联**，不是直接对象引用。多重性表示目标领域约束，标识符引用必须在加载或装配时验证。`PointTable.parent_id` 表示可选的点表继承引用，继承合并属于显式的配置装配过程，而非 `PointTable` 自动访问文件。

<p class="table-caption">表 8-32 设备与测点对象的身份及关系</p>

| 对象 | 关键属性 | 关系与用途 | 主要不变量 |
|---|---|---|---|
| `Site` | `site_id`、`name`、`devices` | 按 `DeviceId` 直接持有现场设备集合 | 站点身份非空；字典键必须与设备 ID 一致 |
| `DeviceGroup` | `device_group_id`、`name` | 设备按 ID 引用一个或多个分组 | 标识与名称非空；成员关系由 `Device` 表达 |
| `DeviceType` | `device_type_id`、`name` | 型号引用设备类别 | 标识与名称非空 |
| `DeviceModel` | `device_model_id`、`device_type_id`、`point_table_id`、`properties` | 一种型号引用一种设备类型和一张点表 | ID 非空；扩展属性不可变；引用在装配时可解析 |
| `Device` | `device_id`、`device_model_id`、`endpoint`、`device_group_ids` | 现场实例引用型号、分组并直接持有端点 | 设备 ID 非空；至少一个分组且不重复；端点有效 |
| `PointTable` | `point_table_id`、`protocol`、`points`、`parent_id` | 一个协议下的可复用点定义集合 | 键与 `Point.point_id` 一致；父表不能引用自身 |
| `Point` | `point_id`、`business_point_id`、`source_unit`、`access`、`scale`、`offset`、`ext` | 设备点引用标准业务点，协议扩展字段透明保存 | ID 非空；`scale` 非零且有限；`offset` 有限 |
| `BusinessPoint` | `business_point_id`、`data_type`、`standard_unit` | 跨设备的业务量语义和标准类型 | ID 非空；通过 `DataType.coerce()` 执行标量类型收敛 |
| `ConnectionEndpoint` | `host`、`port` | 逻辑连接目标，不含实际 Socket | `host` 非空；端口为空或在 1～65535 内 |

`DeviceModel.point_table_id` 指向**一张**点表，多个型号可以引用同一张点表。`PointTable` 的一个 `Point` 对应一个 `BusinessPointId`，多个设备点可以引用同一标准业务点。`Point.ext` 不定义 ADS、Modbus TCP、IEC104 的专有字段解释，相关规则由第 8.1 节协议 Adapter 执行。

### 8.3.3 工程单位与测点类型模型

<p class="figure-caption">图 8-21 工程单位、业务点与数据类型类图</p>

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
    direction LR

    class Quantity {
        +str quantity_id
    }
    class Unit {
        +str unit_id
        +str symbol
        +Quantity quantity
        +float scale_to_base
        +float offset_to_base
    }
    class UnitCatalog {
        +Mapping units
        +Mapping base_units
        +unit(unit_id) Unit
        +base_unit(quantity_id) Unit
        +convert(value, source, target) float
    }
    class BusinessPoint {
        +BusinessPointId business_point_id
        +DataType data_type
        +Unit standard_unit
    }
    class Point {
        +str point_id
        +Unit source_unit
        +float scale
        +float offset
    }
    class DataType {
        <<enumeration>>
        BOOL
        INT8
        UINT8
        FLOAT32
        FLOAT64
        STRING
    }

    UnitCatalog "1" o-- "0..*" Unit : units
    Unit "0..*" --> "1" Quantity : quantity
    BusinessPoint --> Unit : standard_unit
    Point --> Unit : source_unit
    BusinessPoint --> DataType : data_type
```

**图例：**`Point`、`BusinessPoint` 和 `DataType` 为 Core 定义；图中仅列举代表性数据类型。采样值、质量及时间由当前 Contracts 采集帧 承载，Core 不再定义 `PointValue`。

<p class="table-caption">表 8-33 单位与类型对象的关键契约</p>

| 对象 | 关键属性或方法 | 约束与语义 |
|---|---|---|
| `Quantity` | `quantity_id` | 工程量类别的稳定身份，允许区分相同物理量纲但业务语义不同的量 |
| `Unit` | `unit_id`、`symbol`、`quantity`、`scale_to_base`、`offset_to_base` | 转换系数有限且为正；偏置有限；单位不可变 |
| `UnitCatalog` | `units`、`base_units`、`convert()` | 每个 Quantity 声明唯一基准单位；基准单位系数为 1、偏置为 0；禁止跨 Quantity 换算 |
| `DataType` | `BOOL`、整数、浮点、字符串等 | `coerce()` 约束类型、整数范围、有限浮点及 FLOAT32 可表示范围 |
| `PointAccess` | `READ`、`WRITE`、`READ_WRITE` | 表示设备点的基础访问能力，不等同控制授权 |
| 采样质量与时间（Contracts） | `quality`、`sample_time`、可选源时间/接收时间 | 由当前 采集帧 消息与相关适配器负责，不作为 Core 领域实体 |

单位转换由 `UnitCatalog.convert()` 与 `convert_value()` 负责。`Point` 的 `scale`、`offset` 仅表示点级线性工程换算；两个换算机制不能在调用链中重复应用。时间信息区分设备采样时间和本地接收时间，不能将本地读取时刻伪装成设备采样时刻。

### 8.3.4 对象不可变性及引用一致性

1. 共享对象以不可变数据快照为原则。对象内部的 `Mapping` 必须复制并冻结，不允许调用方在发布后原地修改；型号、点表或设备关系调整应产生新的有效快照。
2. 对象构造时检查局部不变量；对跨对象的 `device_model_id`、`device_type_id`、`point_table_id`、`business_point_id` 等引用，必须由显式装配或一致性校验确认目标存在及语义匹配。
3. 公共 Domain 不执行 I/O、不创建连接、不根据业务宿主选择默认数据源。协议点扩展配置只存储基础值，解释工作属于协议 Adapter。
4. `PointTable` 实例是完整的点表快照；第 8.1 节 `update_point_table()` 接收整份点表，通过内部差异处理完成增量在线校验和原子切换，不在领域对象中实现缓存或 Session 管理。
5. 同一字段的单位、质量、时间戳和访问权限语义在所有调用模块中保持一致；实际业务授权及调度策略仍由业务模块负责。

### 8.3.5 业务专属对象的排除与字段归属

以下现有代码不作为目标共享领域类图的稳定组成部分：`domain/task.py` 的采集任务、`application/command.py` 的控制命令业务模型、`application/sink_contract.py` 及 `domain/sink.py` 的派发和 Sink 业务模型。跨模块引用不构成其留在 Core 的理由；这些对象的归属应按第 1 章规定分别落在业务模块或独立契约层。

当前 Core `Device` 不包含 `subscribe_enabled`，共享 Sample 值对象不包含 Collector 的 `task_id`、`max_staleness_ms` 策略字段。采集订阅、任务身份、时效策略由 Collector 或数据传输契约承担；后续修改应维持此隔离，并检查构造方及序列化映射。

### 8.3.6 公共类型使用与兼容性

公开类型及字段变更须遵守第 5.5.1 节公共 API 演进与变更门禁规则。新增字段应明确默认值及兼容性；删除或重命名字段必须同步更新构造方、使用方、配置装配、RPC 转换与测试。共享对象只规定可复用事实和不变量，不承诺持久化数据库模式或远程传输格式与 Python 数据类天然一一对应。

### 8.3.7 当前工程领域数据模型与引用约束

Quantity、Unit、BusinessPoint、DeviceModel、PointTable 的当前持久化权威为 Configuration SQLite：`meta_quantity` / `meta_unit` 定义量纲与单位，`pt_business_point` / `pt_point` / `pt_member` / `pt_table` / 协议扩展表定义业务语义和协议地址，`dev_model` / `inst_device` 关联设备型号、Farm 及点表。Core 复用规范化领域类型和协议数据解码能力，不读取业务配置版本目录，不创建独立候选配置仓库。

**校验规则**：引用的 Quantity、Unit、BusinessPoint、DeviceModel、PointTable、协议和 Farm 身份必须存在；量纲与标准单位相容，scale 有限且非零，点表协议必须和设备协议一致。运行配置来自单次 Configuration 当前读取事务，历史语义身份由确定性内容寻址计算；任何后续修订不得以最新当前点表重解释旧记录。协议专有地址由第 8.1 节协议 Adapter 检查，不能因历史模板缺失而允许错误映射。

### 8.3.8 通用基础服务与安全重连

#### 8.3.8.1 与横切能力的区分

基础服务以**显式 API** 提供线程池、Watchdog、技术异常与公共数据转换。它们允许宿主主动调用，不必勉强包装为非侵入式拦截器。Core 不提供“统一业务调度器”，不管理具体采集任务或控制队列。

#### 8.3.8.2 线程池与资源生命周期

`configure_default_thread_pool(max_workers)` 为事件循环安装共享默认 executor。约定：参数必须为正整数；同一事件循环重复使用相同配置为幂等；冲突配置报错；不为每台设备另建线程池；资源跟随事件循环正常关闭。应用入口负责决定容量，不允许运行时无约束热替换线程池。

#### 8.3.8.3 Watchdog 与重连

##### 8.3.8.3.1 职责、输入与资源所有权

`WatchdogUseCase` 是**显式调用的通用基础服务**，依赖宿主注入的异步 `health`、`close`、`connect`，以及可选的 `on_success`、`on_connected`、`on_unhealthy`、`on_healthy`。不持有协议 Connection，不保存测量值，不决策采集或控制任务，也不自动重发写入。`on_success` 用于宿主重建订阅、监听或其它连接关联资源；仅连接成功不代表这些资源已恢复。

构造参数 `interval`、`health_timeout`、`connect_timeout` 均须为正值；`configure()` 可更新后续周期的这三个参数；`start()` 幂等启动周期 Task，`stop()` 取消周期 Task，`check_once()` 用于一次检测，`reconnect()` 用于显式单次受控重连。宿主可传 `lifecycle_lock` 与其他管理者共享连接生命周期互斥，避免 Watchdog 与手动断连/重连交错。

##### 8.3.8.3.2 周期轮询、两次失败及重连

Watchdog 的主流程为**每隔 `interval` 调用 `health()`；连续两次失败才进行一次 `close()` → `connect()`；随后继续轮询**。健康一次立即清零失败计数；失败包括超时、返回不健康或检查异常。退避只限制自动重连的发起，不停止健康轮询。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["start() 启动周期任务"] --> B["等待 interval"]
    B --> C["health()，限制 health_timeout"]
    C --> D{"健康？"}
    D -->|是| E["连续失败数清零，复位退避"]
    E --> B
    D -->|否| F["连续失败数 +1"]
    F --> G{"连续失败次数 ≥2？"}
    G -->|否| B
    G -->|是| H{"退避到期且仍启用？"}
    H -->|否| B
    H -->|是| I["获取重连/生命周期锁"]
    I --> J["close()：收敛旧 Session"]
    J --> K{"关闭完成？"}
    K -->|否| L["记录故障并指数退避"]
    K -->|是| M["connect()：创建新 Session"]
    M --> N{"连接就绪？"}
    N -->|否| L
    N -->|是| O["清零失败数；通知宿主恢复推送"]
    L --> B
    O --> B
```
<p class="figure-caption">图 8-22 Watchdog 周期健康检查与两次失败后重连流程</p>

<p class="table-caption">表 8-34 Watchdog 轮询与重连规则</p>

| 行为 | 规则 |
|---|---|
| 轮询 | `start()` 后周期执行 `health()`，一次检查使用整体 `health_timeout` |
| 触发 | 两次**连续**不健康才自动重连；健康检查成功清零失败数 |
| 重连 | 严格先 `close()` 再 `connect()`；同一端点不允许并发重连 |
| 退避 | 失败后按 `2、4、8、16 × interval` 指数退避，最高 16 倍；期间继续健康检查 |
| 重连后 | 不调用 `update_point_table()`、不主动清除 Driver 的静态缓存；Driver `connect()` 自行确认连接相关资源 |
| 恢复 | `on_success()` 可恢复宿主订阅/监听；回调失败只重试恢复，不因此重建已健康的连接 |
| 停止 | `stop()` 停止后续健康轮询和自动重连，不等于关闭 Driver |

本图表达主机理而非对象内部枚举状态；与 `WatchdogUseCase` 的连续失败计数、重连锁、代际检查、退避和待恢复回调对应。

##### 8.3.8.3.3 重连资源收敛与回调规则

主路径已经由图 8-22 给出，此处仅补充影响实现正确性的机制，不重复绘制第二张复杂时序图。

1. `health()` 仅检查连接状态，不执行隐式重连；自动重连只在连续两次失败、退避到期并且 Watchdog 仍启用时触发。
2. `_reconnect_lock` 保证同一 Watchdog 重连串行；宿主提供的 `lifecycle_lock` 用于与外部连接管理者互斥；`generation` 阻止过期健康检查发起旧代际重连。
3. 先 `close()` 旧 Session、等待原生在途操作收敛，再 `connect()` 创建新 Session；两步分别受 `connect_timeout` 约束。超时不等于底层 I/O 已停止；无法确认资源释放时不得建立竞争性新连接。
4. Watchdog **不调用 `update_point_table()`、不清理 Driver 静态寻址索引或 Modbus 读取计划缓存**。新 Session 建立时由 ADS Driver 自行重新确认 Symbol；Modbus、IEC104 可复用静态索引。
5. `on_connected` 只通知连接就绪；`on_success` 用于宿主恢复 ADS Notification 或 IEC104 Listener 等推送资源。恢复失败保留待恢复回调，下个健康周期尝试恢复，不强迫重建健康连接；`_restore_lock` 防止重复执行。
6. `stop()` 停止后续轮询与自动重连，但不等于关闭 Driver。Watchdog 不自动重发任何控制命令，尤其是 `UNKNOWN` 结果。

自动重连失败时采用 `2、4、8、16 × interval` 的有界指数退避；健康检查继续执行，任一次健康结果可清零连续失败数与退避等级。宿主负责最终关闭 Driver 和释放长期资源。

##### 8.3.8.3.4 协议差异与恢复边界

<p class="table-caption">表 8-35 Watchdog 协议差异与恢复职责</p>

| 协议 | `health()` | `close/connect` 需要收敛的资源 | `on_success` 可由宿主决定的恢复动作 |
|---|---|---|---|
| ADS | 读取 PLC `ADSSTATE_RUN` | 通知句柄、pyads 原生调用、Connection；进程级 AMS 资源另行管理 | 按新 Session 重建 Notification |
| Modbus TCP | 读健康点；无可读点则不健康 | 活跃 Modbus Task、TCP Client | 恢复业务侧采集任务，不重放未知写入 |
| IEC104 | 被动检查 STARTDT 连接及 Listener 状态 | 发送/接收任务、待读写 Future、Listener、Connection | 重新建立本地 Listener；必要时由业务显式召唤 |

#### 8.3.8.4 公共异常与技术转换

公开异常必须能表达配置错误、协议能力不支持、通信失败等技术类别。Contracts RPC 标量编解码器只负责可逆类型转换及数据边界检查，不引入业务控制状态机。业务模块自行定义权限、重试与业务错误映射；不得将协议未知结果改写为业务确认失败。

#### 8.3.8.5 RPC 公共标量编解码的归属

`encode_scalar()/decode_scalar()` 由 `src/contracts/scalar_codec.py` 唯一提供，Core 不包含 RPC 编解码或生成绑定，旧 Core RPC 包不得重新引入。标量编码拒绝非有限浮点，必须区分 `ScalarValue.kind` 的存在性并校验 64 位整数范围。任何改动须以 Contracts 独立语义测试和调用方测试为准。

Core 自身负责 Python 通用领域数值与校验，Contracts 负责将这些值编码为正式线协议。各业务模块的 `infrastructure/grpc/` 负责业务适配、鉴权与 gRPC Status；Contracts 不提供业务 Servicer。相关验证必须覆盖 `false/0/""/bytes`、未设置的 `oneof`、NaN/Infinity、符号与 64 位整数上下界，并更新全部受影响测试，不保留旧路径的转发代理。


#### 8.3.8.6 接口与实现边界：Common Info / Status

`GetServiceInfo`：service_id、process_role、software_version、contract_version、started_at、runtime_instance_id；启动/Reload 前后保持进程身份一致。运行实例 UUID 是进程身份，不能误当成 `inst_device.id`。

`GetServiceStatus`：health、runtime_state STARTING/READY/DEGRADED/DISABLED/FAILED/STOPPING、实际启用 Task 所依赖的 dependencies、observed_at、当前生效的全局 config_hash/config_loaded_at、last_reload_result/message。服务 enabled=false 但 Common 可达时用 DISABLED，Config 不可达时如果已存在有效资源则继续真实业务状态；Docker Running 不等于 READY。Metric/Event/Diagnose 的通用查询字段与 Contracts 对齐。



## 8.4 通信链路主动诊断


### 8.4.1 功能与公共接口

Core 提供单层、只读、受限的可复用诊断原语，不承担 Collector → NATS → Sink 等业务全链路因果判定。诊断目标必须显式传入，不允许通过固定 `configs` 根目录寻找设备。

<p class="table-caption">表 8-36 通信诊断功能及返回信息</p>

| 类别 | 公共操作 | 主要输入 | 关键返回数据与约束 |
|---|---|---|---|
| 网络接口 | `interfaces()` | 无；宿主所在主机 | 本地接口和地址，`evidence` 含结构化接口信息；不修改系统配置 |
| 路由 | `routes()` | 无；可选目标由宿主进一步分析 | 系统路由表证据；不凭路由存在断言目标可达 |
| ICMP | `ping_probe(host,count,timeout)` | 明确主机、次数、单次超时 | 成功/失败及探测统计；`count` 限 1～20 |
| TCP | `tcp_probe(host,port,timeout)` | 主机、1～65535 端口、超时 | `connect_ms` 等连接耗时；区分 `TCP_CONNECT_TIMEOUT`、`TCP_CONNECT_REFUSED` 及其他 `TCP_CONNECT_FAILED`；未知传输原因不得伪称已确认不可达 |
| 受控端口扫描 | `scan_ports(host,ports,timeout)` | 显式端口集合与并发上限 | 各端口的状态、可达数量及耗时证据 |
| 本机端口 | `ports()` | 协议/端口过滤条件 | 监听套接字及进程信息（权限不足时不能伪称完整） |
| 防火墙 | `firewall_status()` / `firewall_check()` | 本机规则、目标端点 | 状态、匹配证据；证据不足返回 `UNKNOWN` |
| 网络带宽 | `bandwidth()` | 明确受控测量目标与时长 | 带宽测量及工具失败信息；不进行未授权压测 |
| 工业协议健康 | `check_protocol(driver,point_id?,timeout)`（目标接口） | 已构造 Driver，可选可读点 | 连接状态、`health()`、可选只读点结果；失败与资源关闭单独记录 |
| 工业协议吞吐 | `benchmark_protocol(driver,point_ids,...)`（目标接口） | 1～200 个唯一点、次数和间隔 | `requests_per_s`、`points_per_s`、延迟分布及失败次数；只读、受限 |

`check_protocol(driver, *, point_id=None, timeout=5.0)` 与 `benchmark_protocol(driver, point_ids, *, samples=10, interval=0.2, timeout=5.0)` 为现行公共 API。宿主在 Core 外完成配置解析与 Driver 构建，并提供**专供诊断、所有权转交给诊断器的 Driver**；诊断器负责 `connect()`、只读 `health()/read_one()/read_many()` 与 `close()`。不得传入生产 Session，不允许写入、订阅、总召或私自建立控制链接；关闭失败必须显式降级结果。

**诊断 API 的调用方约束。** CLI、各服务及诊断脚本均应复用 `core.infrastructure.diagnostic.network` 的 `ping_probe`、`tcp_probe` 等已公开原语；CLI 可转换输出结构、进行网段枚举和并发限额控制，但不应再维护第二套 Ping 子进程或 TCP 连接逻辑。Core 的探测结果只证明探测范围内的连通证据；超时、ICMP 禁止及 TCP 连接失败不得直接等价于设备业务不可用。此项属于既有 UR-06 的消费约束，不扩展 Core 的业务责任。

### 8.4.2 诊断执行与资源所有权

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
    A["调用方明确指定目标与诊断类型"] --> B["校验参数与权限边界"]
    B --> C{"目标与能力有效？"}
    C -->|否| D["结构化返回 FAIL 或 SKIPPED"]
    C -->|是| E["在整体 Deadline 内执行只读探测"]
    E --> F["汇总 findings、measurements、evidence"]
    F --> G["确定 PASS/FAIL/WARNING/UNKNOWN/SKIPPED"]
    G --> H["安全释放诊断自有资源"]
    D --> I["返回 DiagnosticResult"]
    H --> I
```
<p class="figure-caption">图 8-23 通信诊断的公共执行与结果汇总流程</p>

同一诊断可生成多条 `findings`；失败不得吞掉已完成的测量。诊断只读，不执行真实写入、隐式总召、远端订阅、路由添加或防火墙修改。CLI、gRPC 负责将结构化结果展示或传输，不重新定义状态码。

### 8.4.3 统一结果对象及 JSON 格式

```mermaid
%%{init: {"class": {"useMaxWidth": true}}}%%
classDiagram
    direction LR
    class DiagnosticResult {
        +str category
        +str target
        +DiagnosticStatus status
        +tuple findings
        +dict measurements
        +dict evidence
        +to_dict() dict
    }
    class DiagnosticFinding {
        +str code
        +DiagnosticStatus status
        +str message
        +str location
    }
    class DiagnosticStatus {
        <<enumeration>>
        PASS
        FAIL
        WARNING
        UNKNOWN
        SKIPPED
    }
    DiagnosticResult "1" *-- "0..*" DiagnosticFinding : findings
    DiagnosticResult --> DiagnosticStatus : status
    DiagnosticFinding --> DiagnosticStatus : status
```
<p class="figure-caption">图 8-24 诊断结果类图</p>

<p class="table-caption">表 8-37 统一诊断结果字段与约束</p>

| 字段 | 类型 | 必须满足的约束 |
|---|---|---|
| `category` | `str` | 非空诊断类别，如 `network`、`protocol` |
| `target` | `str` | 非空目标；端口目标使用 `host:port` 或其他可辨识标识 |
| `status` | `DiagnosticStatus` | 统一状态，JSON 输出为大写字符串 |
| `findings` | `tuple[DiagnosticFinding,...]` | 可空；每条包含 `code`、`status`、`message`、`location`（可为 null） |
| `measurements` | `dict[str,int\|float\|str]` | 可空；数值键带单位后缀（如 `_ms`、`_s`、`_per_s`） |
| `evidence` | `dict[str,Any]` | JSON 可序列化证据，不包含明文凭据和无界数据 |

<p class="table-caption">表 8-38 诊断状态判定规则</p>

| 状态 | 判定原则 |
|---|---|
| `PASS` | 已完成且证据支持符合要求 |
| `FAIL` | 明确发现通信、配置或协议检查失败 |
| `WARNING` | 检查完成但发现非致命问题或部分指标异常 |
| `UNKNOWN` | 工具缺失、权限不足或证据不足，不得虚报成功 |
| `SKIPPED` | 由于能力或前置条件限制而未执行，明确给出原因 |

**总状态汇总规则：**任一必需检查确认失败则 `FAIL`；无确认失败但存在关键证据不足则 `UNKNOWN`；只存在非致命异常则 `WARNING`；全部被跳过则 `SKIPPED`；全部必需检查完成且通过才为 `PASS`。`findings` 需保留每一步的状态与错误码；不适用的可选步骤不得掩盖必需步骤失败。

```json
{
  "category": "network",
  "target": "192.168.1.10:502",
  "status": "PASS",
  "findings": [
    {"code": "TCP_CONNECTED", "status": "PASS", "message": "TCP connection established", "location": null}
  ],
  "measurements": {"connect_ms": 8.5},
  "evidence": {}
}
```
**示例 11-1 TCP 探测的 JSON 结果（数值及 code 为格式示例）**

### 8.4.4 超时、安全与错误处理

每次诊断有整体 Deadline；端口扫描、ICMP、吞吐测量须设次数、并发与数据量上限。诊断内部异常优先转为 `FAIL` 或 `UNKNOWN` 并保留可诊断 `finding.code`；调用方参数本身非法可抛 `ValueError`。关闭诊断自有连接失败时须追加 `CLOSE_FAILED` 的 `DiagnosticFinding`，最终状态不得为 `PASS`（明确无法释放则为 `FAIL`，收敛状态不明则为 `UNKNOWN`）；不得因最初诊断已为 `PASS` 而隐瞒。所有证据必须有稳定字段与单位，外部依赖（`ping`、`ip`、防火墙命令）不存在时应返回 `UNKNOWN`，不得静默跳过。

### 8.4.5 主动诊断与横切观测的目录隔离

`diagnostic/` 只实现 UR-06 的显式、受控诊断能力：`network.py`、`firewall.py`、`protocol.py`、`benchmark.py`。日志 Handler、Request-ID 上下文、gRPC 拦截器、Metric/Trace 装配及 `ObservedProtocolPort` 均属第 8.2 节 `crosscutting/`，不得通过 `diagnostic/__init__.py` 重导出旧观测 API。通信诊断主动探测由调用方发起并明确目标及资源所有权；协议 Wrapper 仅在调用发生时被动采集，不得暗中执行诊断读或控制写。模块依赖约束通过架构测试验证。

### 8.4.6 原始值、工程值与业务值的技术边界

Core 工业协议驱动负责协议帧、字节序、寄存器组合、原生编码、连接与质量信息的解析，提供**未按点表比例、偏移及业务单位转换**的类型化标量。Core 的 `engineering_value(point, raw)` 作为无状态纯函数保留，供 Sink 业务转换中的工程数值处理和必要诊断独立调用；**Collector 不得在发布之前调用该函数转换采样值**。必须区分协议原生类型解码与按点表进行的工程换算；物理帧字节捕获不在 采集帧 语义内。

Core 的 BusinessPoint 标准目录按物理含义、位置/相别及统计口径定义，不按设备型号或真实/仿真模式复制业务语义。PointTable 中每个 Point 都显式引用存在的 BusinessPoint；同一 PointTable 内 `business_point_id` 唯一，跨型号点表可以共享相同 BusinessPoint。原先 `business_point_id` 缺省使用 `point_id` 的回退和 `points_for_business()` 返回多个 Point 的宽松行为须在代码迁移中移除或改为有界单值查询，并同步全仓调用方与测试。

业务值标准化还包括工程源单位到 BusinessPoint 标准单位的量纲兼容和数值换算；`engineering_value` 本身并不等于完整业务标准化。Core 提供可复用的单位校验和确定性单位转换原语，由 Sink 按数据包携带的不可变 `point_table_id` 装配对应的完整语义映射。

### 8.4.7 gRPC 通用安全技术能力

Core 复用无 TLS 的内部 gRPC 客户端/服务端连接技术、受控令牌身份提取、关闭/重连及公共错误映射；不定义或放宽 Commander/Configuration/其他模块的业务权限策略。每个管理及控制 RPC 的操作权限由业务服务作最终裁决；不得新增平行的私有安全框架或在单个采样点上反复进行认证握手。该能力的引入需要先核实现有安全适配器，复用可用组件而非无理由重写。


## 8.5 安全、性能及运行边界


### 8.5.1 安全原则

Core 不自行决定用户/设备的业务授权，但必须提供安全解析、明确的 I/O 边界、敏感值不泄露及可配置的访问控制辅助。外部路径由调用方选择；可选路径根约束启用时必须阻止遍历及符号链接越界。工业诊断默认只读；请求关联 ID 不是认证凭据；任何协议写操作均由业务调用方明确发起。

### 8.5.2 故障与资源原则

Core 无文件保存职责；协议写入结果不明不等同失败；异步取消不自动停止底层阻塞 I/O；日志/指标/追踪普通出口故障不得影响业务主路径。宿主负责配置资源容量和最终释放，Core 必须提供明确的释放与错误边界。

### 8.5.3 可量化性能基准

<p class="table-caption">表 8-39 Core 基础能力量化验收口径</p>

| 指标 | 固定测试负载与测量口径 | 设计验收目标 |
|---|---|---|
| 类型化 DTO 领域快照构建 | 100 台设备、每台 100 个测点，预热 10 次、测试 100 次并统计 P50/P95/峰值内存 | 必须在无外部 Service 进程时完成，报告实测 P95 和上限；不以未实测数据设假定合格阈值 |
| Device/PointTable 语义身份复算 | 同上规模及不同配置变化比例 0%/10%/100%，分别执行 100 次 | 同内容身份稳定、语义改动身份可追踪；记录耗时分布和输入 Hash |
| 非侵入式观测开销 | 同一宿主、同一测试函数执行 10,000 次；对比关闭与开启日志/指标/追踪基础拦截器但禁用外部出口时的总耗时，独立重复 5 组 | 开启后的中位总耗时增幅 ≤ 5%；业务返回值与异常保持一致 |
| Core 资源生命周期安全 | 创建/打开/关闭各 100 轮，注入 open/close/取消/回调失败 | 无未关闭句柄、悬挂 Task 和线程；失败保留真实 UNKNOWN/ISOLATED，不宣称关闭成功 |
| 协议契约与诊断安全 | ADS、Modbus、IEC104 声明的能力与对应集成场景逐项核查 | 能力拒绝、写入 UNKNOWN、诊断只读和资源关闭的适用场景全部通过 |

**性能基准环境：**Linux x86-64、Python 3.12，Core 独立测试进程、空闲状态下至少 2 个可用 CPU 核心和 4 GiB 可用内存；性能计时使用 `time.perf_counter()`，排除构造输入及磁盘读取时间。须记录 CPU 型号、Python 版本、输入数据摘要和原始测量数据。以上阈值是**设计目标，不是已有代码的实测成绩**；无法达到规定环境时记录 `NOT_RUN`，不得直接判 PASS。真实协议链路时延依赖设备与网络，另按各协议集成环境记录，不虚设统一毫秒指标。


### 8.5.4 接口与实现边界：错误处理与进程资源

无效配置 INVALID_ARGUMENT/FAILED_PRECONDITION，丢失资源 NOT_FOUND，Config 短时不可用 UNAVAILABLE，超时 DEADLINE_EXCEEDED，修订冲突 ABORTED。对 gRPC 大点表查询设置合理 Deadline 和消息上限，禁止截断后仍返回成功。通过 Docker 前台进程正确处理 SIGTERM，停止采集和控制、释放网络连接、按消息模块自己的 ACK 规则完成退出。对于 Common 尚未初始化的冷启动失败由容器日志记录。

### 8.5.5 接口与实现边界：安全与可观测性

不在日志/错误中打印令牌或敏感连接材料；管理 gRPC 只暴露在可信 bridge。Core 不恢复旧证书仓库或泛化认证中间层，业务模块仍需执行其既有协议安全/控制授权语义。通用日志包含 service_id、runtime_instance_id、请求结果、必要 Task 关联；业务消息的真实结果由模块领域日志扩充。


**共享类型边界。** Core 只复用单位、标识、样本质量和配置摘要值对象。适配器负责将服务响应的 policies 和对应 oneof 投影为同代不可变对象，Core 不连接业务库、不解析告警与评价条款、不保存全局运行态。缺测、无效与合法零值须在 DTO 往返测试中保持不同。

## 8.6 运行状态与故障恢复

<p class="table-caption">表 8-40 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 初始化时钟、取消信号、资源预算和诊断出口，由宿主管理生命周期。 |
| 正常运行 | 传播请求身份、截止时间和取消，业务结果由调用模块判定。 |
| 依赖异常与恢复 | 下游故障按剩余时间有界退避，有副作用调用不自动重试。 |
| 过载与限流 | 诊断与业务资源分开，普通日志可限流，控制归档不允许降为普通日志。 |
| 停止与中断 | 停止调度，按剩余时间关闭资源，报告未收束任务。 |
| 重启与重放 | 不推断业务成功，控制归档按原确认规则恢复。 |
| 配置切换 | 新上下文携带新摘要，旧回调不能覆盖新运行状态。 |
| 观测与人工处置 | 报告超时、取消、隔离资源及归档缺口，泄漏需定位持有者。 |
| 故障验证 | 注入取消和迟到响应，验证无二次关闭及控制证据丢弃。 |

**实现取舍。** 收敛重复超时与清理工具，不引入通用持久队列，不改控制归档确认。

# 9. 配置设计

## 9.1 Service 配置

Core 是库，不存在独立的 Service 配置。宿主的 `SERVICE_ID`、配置服务地址及受控资源参数由宿主 Bootstrap 负责，Core 只接收显式构造或注入的参数；不得自行读取业务配置文件。

<p class="table-caption">表 9-1 Service 配置约束</p>

| 约定 | 权威与含义 | Core 边界 |
|---|---|---|
| `config_hash` | Configuration Service 最新正式设计 根据**全部正式业务只读 View** 的同一 SQLite 快照生成 SHA-256 | Core 不自己计算服务专属 Hash，宿主成功生效后记录 |
| `meta_db_version.version` | SQLite 结构兼容性版本 | 不作为业务配置同步、Reload 或周期标记 |
| `GetServiceRuntimeConfig` | Configuration 类型化闭包与全局 Hash | 宿主由配置 RPC 获取；Core 仅可辅助校验/映射 |
| `GetConfig` / `GetServiceStatus` | 宿主自身最后成功应用配置的 Hash | Core 不单独实现 CommonService |
| `ReloadConfig` | Common v1_9 四态；宿主完成安全热切换 | `RELOAD_UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED`，失败保留旧 Hash |
| CLI/Configuration Restore | Configuration 数据库受控管理 | Restore 不自动触发下游 Reload，Core 不持管理员 Token |

**关键约束：**只有完整强类型 DTO 与全局 Hash 同源校验并由宿主安全应用成功，才能更新生效快照；仅其他 Service 的 View 改变可导致 Hash 更新，但不得无故重建本宿主未变化的技术资源。控制安全和在途命令结果不能仅凭相同 Hash 被放行；Commander 等领域自己的 `expected_revision` 不是配置修订号。

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
 participant H as 宿主业务服务
 participant C as Configuration
 participant K as Core 辅助
 H->>C: GetServiceRuntimeConfig
 C-->>H: 强类型 DTO + 全局 config_hash
 H->>K: DTO 校验/共享对象装配
 K-->>H: 无副作用验证结果
 alt 同Hash且当前生效对象有效
  H->>H: RELOAD_UNCHANGED
 else 可安全切换
  H->>H: RELOAD_APPLIED，原子发布DTO+Hash
 else 无法应用/需重启
  H->>H: RELOAD_FAILED / RELOAD_RESTART_REQUIRED，保留旧Hash
 end
```

<p class="figure-caption">图 9-1 Configuration 全局 Hash 与宿主安全生效</p>

## 9.2 业务配置

Core 不设计文件格式读写、目录扫描、通用 YAML 序列化及结构 Diff。配置数据仅由 Configuration Service 最新正式设计 正式 DTO 进入宿主，Core 支持**纯映射及共享验证**，避免建立第二份业务数据权威。

### 9.2.1 配置获取与领域数据转换

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart TD
 A["宿主从 Configuration 取得同事务 DTO + 全局 config_hash"] --> B["Core 验证对象类型、身份、设备/点表/单位关系"]
 B --> C{"全部闭合？"}
 C -->|否| X["返回契约错误，宿主保留原生效配置"]
 C -->|是| D["build_runtime_domain 构造不可变共享视图"]
 D --> E["point_table_identity/device_config_identity 复算内容语义身份"]
 E --> F["将对象与外部 Hash 返回宿主"]
 F --> G["宿主按 Common 安全应用或拒绝"]
```

<p class="figure-caption">图 9-2 类型化 DTO 和共享领域对象转换</p>

### 9.2.2 共享语义对象及关系约束

<p class="table-caption">表 9-2 共享语义对象及关系约束</p>

| 对象 | 结构化权威 | Core 的可独立验证不变量 |
|---|---|---|
| RuntimeDevice / DeviceModel | Configuration `inst_`/`dev_` 和正式 View | 设备型号、Farm、协议合法且引用闭合 |
| RuntimePointTable / ProtocolPoint | Configuration `pt_` 和协议扩展 View | 地址/类型/单位/点表身份一致，修改不改变入参 |
| BusinessPoint | 正式业务点表和测点映射 | 协议点与标准业务点一对一、不同设备同义复用 |
| Unit / Quantity | `meta_` 正式定义 | 量纲、数值数据类型、scale/offset 合法 |
| SharedDomainSnapshot | 依据同一 DTO 构造的派生视图 | 不重算全局 `config_hash`，不更新业务生效标记 |
| 设备/点表内容身份 | Core 规范化对象内容哈希 | 相同输入确定性，不混用全局 Hash 与 Session 映射代次 |

### 9.2.3 配置错误与生效边界

<p class="table-caption">表 9-3 配置错误与生效边界约束</p>

| 失败阶段 | Core 返回 | 宿主责任 |
|---|---|---|
| Configuration 请求失败/超时 | 技术依赖错误 | 冷启动等待配置/运行期保持旧快照 |
| DTO 字段或引用不完整 | 具体字段、对象、类型错误 | 不变更 ActiveConfig/Hash |
| 正式对象含非法类型/协议地址 | 拒绝构造域对象 | 修复 Configuration 数据 |
| Core 纯语义转换成功 | 只返回对象与技术校验结果 | 决定安全切换、授权及 Common 四态 |
| 仅其他 Service View 改变 | 共享域对象可保持语义相同 | 宿主适配全局 Hash，但不无故重建相同业务资源 |

### 9.2.4 独立验证用例

无 Configuration 在线服务和任何宿主模块时，测试直接构造正式 DTO，覆盖合法引用、非法/缺失字段、不同型号共用业务点、无副作用、确定性身份、重复构建及空集合边界。真实 `GetServiceRuntimeConfig` 同事务一致性和宿主安全生效则在 `tests/cross_module/` 验收。


## 9.3 配置模型与完整性

<p class="table-caption">表 9-4 Core 显式参数与持有者</p>

| 参数/对象 | 来源 | 允许用途 | 禁止用途 |
|---|---|---|---|
| 正式类型化 DTO 与全局 config_hash | Configuration RPC 交付 | 校验、不可变语义映射 | 自己生成 Hash、执行业务 Reload、读写 SQLite 源表 |
| `SERVICE_ID`、`CONFIGURATION_ENDPOINT` | 宿主 Bootstrap | 指向唯一 Configuration 服务 | Core 擅自定业务 Service 类型 |
| `config_hash` | Configuration 同事务 RPC 返回 | 宿主已生效快照标记 | 按模块单独计算、自动轮询、版本号替代 |
| Protocol Driver 参数 | Configuration 当前设备/任务/点表模型，宿主透传 | 协议合法范围校验和生命周期装配 | 从未发布的配置或隐式模板取运行参数 |
| 日志/Trace/线程池配额 | 宿主进程的受控技术资源配置 | 有界装配与回收 | 替业务控制器决定状态或权限 |

### 9.3.1 配置异常、应用与证明

<p class="table-caption">表 9-5 配置异常、应用与证明约束</p>

| 场景 | 预期处理 | 场景/验收 |
|---|---|---|
| 未取得配置及 Hash | 宿主不 READY，Core 不生成伪默认值 | CORE-SC-006，ST-14/15/28 |
| 全局 Hash 相同 | 宿主确认生效状态有效后 UNCHANGED | 配置辅助专项检查 |
| 仅其他业务 View 变化 | 全局 Hash 可变；无关技术资源不重建 | 配置辅助专项检查 |
| 不可安全热切换 | 宿主 RESTART_REQUIRED，保留原有效对象及 Hash | CORE-SC-001/002/005，ST-05/13/28 |
| 协议点映射更新失败 | Driver 返回真实已应用状态与本地代次 | CORE-SC-003，ST-20～27/53～58 |


# 10. 测试与验收

**独立验证。** ADS 在线程尚未取得执行权时使期限届满，Modbus 在异步任务交付前撤销授权，IEC104 在选择后撤权；独立对端均不得观察到新执行。以相邻编码及合法量化对照核查 IEC104，不能用数值近似替代确认。

Core 是供宿主调用的**库**，独立验收不要求启动任何业务 Service，但涉及工业通信的工况必须对真实独立协议 Server/受控设备执行；不得以 Mock Client 代替真实协议交互。测试设计采用四项独立 TC 覆盖四个 UC 及全部60项技术子工况；执行状态和证据应独立报告，不预填正文。

## 10.1 测试范围与环境

**模块独立验收（本章 TC 的默认且强制归属）**：Core 为宿主进程内库；纯函数与领域对象使用真实 Core 公共 API，宿主业务模块由最小可测调用器代替；协议 Driver 与资源管理使用真实 Core 实现及独立工业协议 Server/模拟设备。Core 单模块验收无需真实 Collector/Commander/Gateway/Configuration 进程，也不生成 Core 服务。

**系统测试责任边界**：真实宿主模块的生产装配、与 Configuration 全局 Hash 协作和跨模块链路归联合测试；Core Driver 的实际工业协议交互与关闭仍属于 Core 模块验收。

**证据与门禁**：本模块 TC 覆盖第 1/2 章所列正常、边界、异常及恢复工况，按 `tests/core/` 的 unit/module 范围执行；形成 TC→pytest nodeid、Fixture/Mock 契约、真实依赖及观测证据映射。原 TC 中出现真实上下游**业务 Service** 联调步骤或端到端读回的，按本节责任划入 `tests/cross_module/` 或 `tests/e2e/`，不作为模块 PASS 的必要前置；本模块生产逻辑、真实协议 Adapter 必测证据和资源安全判据不可裁剪。Module PASS 可进入下一模块开发，跨模块/E2E 按系统门禁单独裁决；NOT_RUN/SKIPPED/XFAIL 均不得冒充 PASS。

## 10.2 用例测试与验收

每个 TC 独立编号，以完整 UC/SC 为测试范围。TC 与 UC 多对多，不要求异常与 TC 一一对应；下列技术工况表保留全部 ST-01～ST-60 的输入、断言及协议差异，作为 TC 参数化工况而非独立用例。

### 10.2.1 TC-01 共享配置、领域对象与语义身份

<p class="table-caption">表 10-2 CORE-TC-01 测试用例与验收</p>

| 字段 | 设计与验收要求 |
|---|---|
| 测试用例及关联 | CORE-TC-01；CORE-UC-01、CORE-UC-04；UR-01、UR-05 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：Python 3.12，独立测试进程直接导入 Core，使用正式强类型 DTO、可复算语义身份与两组独立调用者数据；不启动 Configuration/Collector/Commander。
| 前置条件 | 相同和变更的正式强类型 DTO、有效/非法 Hash、单位、协议、设备引用；纯 Core API 可在独立测试进程直接导入 |
| 工况与输入 | 正常、边界、异常、恢复：合法及无效设备、点表、协议/单位引用，重复输入和并行读取，畸形或缺失全局 Hash；同内容及语义字段变更；技术子工况见表 10-3 |
| 执行步骤 | 1）构造合法 DTO 并生成不可变领域视图；2）重复构造和跨调用方传递；3）依次注入缺失引用、量纲/协议不匹配、非法 Hash；4）并发读取并比较稳定语义身份；5）解除输入错误复测。 |
| 执行与观测 | 独立调用 Core 接口，记录输入/输出、线协议实际交互（适用时）、错误、句柄、资源状态与关闭时标；对照相同操作的业务可见行为 |
| 验收判据 | 引用和设备/点表/单位闭合，确定性语义身份稳定，输入和旧生效对象不变；畸形、缺失和非法 Hash 明确拒绝，无半初始化或伪造 Hash；独立 Python 进程无需启动 Configuration 与业务服务；全部关联异常及恢复逐工况判定。 |
| 证据要求 | 源码与测试 SHA、依赖版本、实际对端与 Fixture、原生帧及请求响应、测试 nodeid、故障时标、句柄和资源收敛记录 |

<p class="table-caption">表 10-3 CORE-UC-01 技术工况明细（技术工况参数化集合）</p>

| 技术工况 ID | 关联 SC | 受控输入/故障工况 | 可观察断言 |
|---|---|---|---|
| ST-01 | CORE-SC-001 | 构造合法强类型 RuntimeDevice/PointTable/BusinessPoint/Unit DTO | 纯函数构造不可变领域视图，引用闭合，调用方对象未修改 |
| ST-02 | CORE-SC-001 | 注入缺失设备引用、单位量纲冲突、非法协议与非有限值 | CORE-UR01-E01 精确拒绝，不输出半初始化快照 |
| ST-03 | CORE-SC-002 | 相同点表/设备输入重复构造、调整地址/类型/单位字段 | 相同语义确定性内容身份一致，关键字段变化身份随内容变化 |
| ST-04 | CORE-SC-002 | 无宿主进程重复调用与并发读取共享视图 | 输入不被更改、不同调用无共享可变缓存，纯 API 可独立执行 |
| ST-05 | CORE-SC-001 | 缺失/畸形全局 config_hash、错误响应类型和模拟依赖异常 | CORE-UR01-E02 分类返回；Core 不自行补 Hash、不改变宿主已生效对象 |
| ST-14 | CORE-SC-006 | 两套独立调用方 Fixture 交换设备、点值对象 | 类型和语义一致，无反向依赖，不需启动业务模块 |
| ST-15 | CORE-SC-006 | 设备、点表、单位非法引用和边界值 | 稳定拒绝，无半初始化对象 |
| ST-28 | CORE-SC-006 | 协议/单位/型号/业务点/点表正式配置 | 字段、全局 Hash、语义身份和关联校验一致 |

### 10.2.2 TC-02 三工业协议真实通信、诊断与资源关闭

<p class="table-caption">表 10-4 CORE-TC-02 测试用例与验收</p>

| 字段 | 设计与验收要求 |
|---|---|
| 测试用例及关联 | CORE-TC-02；CORE-UC-02、CORE-UC-04；UR-02、UR-04、UR-06 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：独立 Python 测试进程直接调用 Core Client Driver；ADS 使用独立运行的 ADS/AMS 服务进程，不要求 TwinCAT PLC 实机，Modbus 使用独立 TCP Server，IEC104 使用独立对端；明确各协议实际能力，缺少对端记 BLOCKED。 |
| 前置条件 | 独立 ADS/AMS 服务进程与实际客户端通过网络通信，按能力验证读写、通知注册与取消、断线重连，保留双方记录和报文、pymodbus 独立 Modbus Server、IEC104 独立协议栈对端，均有真实协议报文与资源观测 |
| 工况与输入 | 正常、边界、异常、恢复：ADS Sum/Notification、Modbus FC 与缓存分组、IEC104 监听/读取/召唤及控制；能力未实现、非法地址、截止时间、部分成功、取消、并发点表更新和诊断只读；技术子工况见表 10-5 |
| 执行步骤 | 1）分别建立三个 Client Session；2）逐协议测试读取、写入、通知、召唤和在线点表更新；3）按 ST 子表注入错误/超时/断链/并发；4）真实对端记录请求响应及未知操作；5）关闭重建 Session，核验资源回收与恢复。 |
| 执行与观测 | 独立调用 Core 接口，记录输入/输出、线协议实际交互（适用时）、错误、句柄、资源状态与关闭时标；对照相同操作的业务可见行为 |
| 验收判据 | pyads、pymodbus、hat-drivers 分别通过真实独立协议对端验证其已声明能力；未实现 API 立即拒绝而不产生流量；实际帧、批读/写逐项结果、通知、召唤、控制确认和点表更新代次真实；UNKNOWN 不自动重试，诊断不写控制点，原生资源安全收敛；全部异常及恢复逐工况判定。 |
| 证据要求 | 源码与测试 SHA、依赖版本、实际对端与 Fixture、原生帧及请求响应、测试 nodeid、故障时标、句柄和资源收敛记录 |

<p class="table-caption">表 10-5 CORE-UC-02 技术工况明细（技术工况参数化集合）</p>

| 技术工况 ID | 关联 SC | 受控输入/故障工况 | 可观察断言 |
|---|---|---|---|
| ST-06 | CORE-SC-003 | ADS 连接、健康、单点读写与原生通知 | 真实能力、协议结果、句柄收敛可核对 |
| ST-07 | CORE-SC-003 | Modbus 四区域读取与 Coil/Holding 写 | FC01～06/16 类型及回显正确 |
| ST-08 | CORE-SC-003 | IEC104 读取、被动监听、站/组/计数器召唤 | COT/CA/IOA 关联与完成证据正确 |
| ST-09 | CORE-SC-003 | 三协议控制超时/取消/断连 | `UNKNOWN` 与已确认失败区分，不自动重发 |
| ST-16 | CORE-SC-007 | TCP、ICMP、端口诊断成功/失败/超时 | 结果含状态、证据、耗时单位 |
| ST-17 | CORE-SC-007 | 防火墙证据不足 | 返回 `UNKNOWN`，不宣称可连通 |
| ST-18 | CORE-SC-007 | 不依赖固定模板目录的协议只读诊断 | 不写入控制点，诊断 Session 独立关闭 |
| ST-19 | CORE-SC-007 | 诊断样本量、间隔、整体 Deadline 极值 | 不越界、不泄漏资源，统计口径正确 |
| ST-20 | CORE-SC-003 | ADS Symbol 和 Notification 点表热更新 | 原 Session 不重建，映射增量验证，句柄一致 |
| ST-21 | CORE-SC-003 | Modbus 缓存命中、淘汰、相关点更新 | 分组正确，未受影响计划复用，输出顺序不变 |
| ST-22 | CORE-SC-003 | IEC104 点表更新并发、Listener 队列满 | 原子映射，旧请求收敛，故障显式报告 |
| ST-24 | CORE-SC-003 | 全协议整体 Deadline、I/O 与关闭并发 | 截止时间包含排队/子操作，原生任务安全收敛 |
| ST-25 | CORE-SC-003 | 三协议完整点表增量更新 | 新/变/删/不变分类准确、逐点错误可见 |
| ST-26 | CORE-SC-003 | 点表更新 NOT_READY/TIMEOUT/部分应用 | `status/applied/active_version` 真实可观察 |
| ST-29 | CORE-SC-007 | 诊断 JSON、异常、关闭失败 | 完整字段/状态/错误码，失败仍可见 |
| ST-31 | CORE-SC-003 | ADS Sum Read，边界值、重复测点、跨块 | 动态块数正确，逐点 BAD 与输入位置对应 |
| ST-32 | CORE-SC-003 | ADS Sum Write 跨块部分成功/失败/未知 | 三态逐点保留，未发送范围明确，非事务 |
| ST-33 | CORE-SC-003 | ADS Notification 按 Group/Offset/跨度编块 | 同组排序，空洞计跨度，重叠拒绝，偏移解码正确 |
| ST-34 | CORE-SC-003 | ADS Notification 周期、队列容量与溢出 | Configuration 正式 DTO 或显式运行参数生效；队列溢出策略可观测，停止清理完整 |
| ST-35 | CORE-SC-003 | ADS 未实现 `listen/interrogate` | 立即 `ProtocolCapabilityError`，无协议流量 |
| ST-36 | CORE-SC-003 | Modbus `read_many` 同 Unit/区、不同 Unit/区 | 同类区间按规则合并，跨桶不合并 |
| ST-37 | CORE-SC-003 | Modbus `read_merge_max_gap=0/2/8`、稀疏及重叠地址 | 分组跨度与空洞判断正确；不越协议/设备单帧上限 |
| ST-38 | CORE-SC-003 | Modbus 寄存器/位请求触及上限与越限 | 合法边界成功；超限拆组或拒绝单点超限 |
| ST-39 | CORE-SC-003 | Modbus 重复输入及缓存容量为 0/1/64 | 输出重复点保留，LRU 开关/淘汰正确 |
| ST-40 | CORE-SC-003 | Modbus 动态调整分组/缓存参数后再次批读 | 旧受影响计划失效，新规划按参数构建，静态点表不变 |
| ST-41 | CORE-SC-003 | Modbus FC05/06/16 回显、异常码与超时 | `CONFIRMED_SUCCESS/FAILURE/UNKNOWN` 证据正确 |
| ST-42 | CORE-SC-003 | Modbus 未实现 `write_many/subscribe/listen/interrogate` | 全部拒绝且不产生访问流量 |
| ST-43 | CORE-SC-003 | IEC104 `read_one` C_RD、错误 COT/CA/IOA/Type | 正确关联 Future；错误应答不污染其他请求 |
| ST-44 | CORE-SC-003 | IEC104 `listen` 自发上送、过滤与批次质量 | 本地句柄不发送远程注册/总召；时间与质量正确 |
| ST-45 | CORE-SC-003 | IEC104 Listener 容量动态配置、满队列与关闭 | 满队列故障隔离，句柄可确认收敛 |
| ST-46 | CORE-SC-003 | IEC104 站召、组召、计数器召唤及多 CA | CA/组/COT/结束证据准确，分 CA 锁生效 |
| ST-47 | CORE-SC-003 | IEC104 召唤部分完成/超时/夹杂自发上送 | partial samples 和失败原因可观察，不伪称完整 |
| ST-48 | CORE-SC-003 | IEC104 直控、选择执行、ACT_CON/ACT_TERM | 地址并发锁、三态/未结清语义正确 |
| ST-49 | CORE-SC-003 | IEC104 未实现 `read_many/write_many/subscribe` | 全部明确拒绝，无伪能力/多次单点回退 |
| ST-50 | CORE-SC-003/005 | 三协议连接/关闭/健康/点表更新全操作检查 | 每种均正确报告能力，重入、故障、状态一致 |
| ST-51 | CORE-SC-003 | 改变 ADS/Modbus/IEC104 新增配置键、非法参数 | 参数合法值生效；错误配置明确拒绝，不静默取硬编码默认 |
| ST-52 | CORE-SC-003/005 | 三协议批处理/推送在修改点表与 close 并发 | 当前请求持有一致快照，句柄与旧 Session 安全收敛 |
| ST-53 | CORE-SC-003/005 | `update_point_table()` 成功、无变化、未就绪、静态错误、在线错误 | 完整校验第 8.1.1 节在线点表更新结果的字段、类型、状态和代次；原映射保留或增代正确 |
| ST-54 | CORE-SC-003/005 | 更新提交前发生注册失败、超时、取消、清理故障 | 映射不切换；撤销预备句柄；清理不确定时报告 `FAULTED` 与残留资源 |
| ST-55 | CORE-SC-003/005 | 更新提交后旧句柄注销失败、超时、部分资源恢复失败 | `applied=true` 和新 `active_version` 保留；`DEGRADED/FAULTED`、残留资源完整可观察，不假回滚 |
| ST-56 | CORE-SC-003/005 | ADS 点表在线更新与 Notification 并发持续上送 | 新旧代次回调门阻断重复投递；允许可证明的短暂间隙；恢复/重试幂等，未变句柄复用 |
| ST-57 | CORE-SC-003/005 | IEC104 Listener 与点表更新同时到达旧代次帧 | 路由与映射同代次切换；旧请求隔离，重复/迟到帧不污染当前点值 |
| ST-58 | CORE-SC-003/005 | `active_version` 首次初始化、更新、重连、重建 Driver | 首次为 1、提交递增、无变化及重连不增代；重建后重新计数，不混用 Configuration 全局 Hash 或历史模板版本 |
| ST-59 | CORE-SC-003 | 修改 Configuration 结构化协议选项及类型化 DTO 后检查 Driver 装配 | 正式配置字段、合法域、设备/型号配置引用和显式覆盖均生效；未进入权威 DTO 的字段须拒绝，不允许任何非正式配置源回退 |

### 10.2.3 TC-03 横切观测非侵入和宿主运行隔离

<p class="table-caption">表 10-6 CORE-TC-03 测试用例与验收</p>

| 字段 | 设计与验收要求 |
|---|---|
| 测试用例及关联 | CORE-TC-03；CORE-UC-03、CORE-UC-04；UR-03、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：最小宿主装配器在同一 Python 进程调用 Core 观测与资源 API；对照启用/关闭前后相同业务结果；观测后端可独立故障注入。
| 前置条件 | 独立最小宿主与受控观测后端，可注入出口失联、重复装配和并发 Context |
| 工况与输入 | 正常、边界、异常、恢复：Tracing/Metric/Logging 的开关、重复安装、冲突安装、四种 gRPC 流形态及慢消费、出口失败、Trace/Request-ID 跨调用关联；技术子工况见表 10-7 |
| 执行步骤 | 1）不启用观测运行基准业务；2）安装横切设施并重复运行相同业务；3）重复/冲突装配并测试 gRPC/HTTP 关联；4）注入慢输出和后端失联；5）移除观测，检查线程及 Handler 资源。 |
| 执行与观测 | 独立调用 Core 接口，记录输入/输出、线协议实际交互（适用时）、错误、句柄、资源状态与关闭时标；对照相同操作的业务可见行为 |
| 验收判据 | 横切设施不创建 Core 独立服务，不改变宿主业务输入、输出和异常语义；重复装配无双重上报，请求关联和 Trace 无跨调用污染，观测后端故障或慢消费不阻塞业务；资源有界关闭且全部关联异常与恢复可观测。 |
| 证据要求 | 源码与测试 SHA、依赖版本、实际对端与 Fixture、原生帧及请求响应、测试 nodeid、故障时标、句柄和资源收敛记录 |

<p class="table-caption">表 10-7 CORE-UC-03 技术工况明细（技术工况参数化集合）</p>

| 技术工况 ID | 关联 SC | 受控输入/故障工况 | 可观察断言 |
|---|---|---|---|
| ST-10 | CORE-SC-004 | 开关观测后执行相同业务 | API、返回、异常一致 |
| ST-11 | CORE-SC-004 | 并发链路关联、观测后端故障 | 无上下文串扰，出口故障不阻塞业务 |
| ST-30 | CORE-SC-004 | 只改进程装配代码启用观测 | JSON Lines、指标和 Trace 正常，原业务不改、无重复埋点 |
| ST-60 | CORE-SC-004 | 两次相同及冲突观测装配、gRPC 四流形态、HTTP、出口故障 | 无双重上报；冲突拒绝；Request-ID/Trace 双向传播，业务 Handler 无修改，关闭有界 |

### 10.2.4 TC-04 宿主拥有的并发、重连、更新与退出收敛

<p class="table-caption">表 10-8 CORE-TC-04 测试用例与验收</p>

| 字段 | 设计与验收要求 |
|---|---|
| 测试用例及关联 | CORE-TC-04；CORE-UC-02、CORE-UC-03、CORE-UC-04；UR-02、UR-03、UR-04 |
| 测试范围与环境 | **模块独立验收**：按 §10.1 使用真实当前模块及其适用 Adapter；上下游业务模块允许冻结契约替身，覆盖本 TC 全部正常/异常/恢复。**真实联合扩展**（不计入模块验收 PASS）：独立 Python 进程内构造 Session、Watchdog、线程池和异步任务；按需连接独立真实工业对端，确保每个资源都有创建者。
| 前置条件 | 独立进程/Fixture 管理真实会话、线程池、Watchdog、Executor、Listener，注入可控故障和并发取消 |
| 工况与输入 | 正常、边界、异常、恢复：重复 open/close、Watchdog 失败与退避、点表在线更新/回调并发、close 与原生 I/O 超时、更新提交前后清理失败和隔离；技术子工况见表 10-9 |
| 执行步骤 | 1）创建并 open 资源、重复 open 检查幂等；2）并发执行读写、点表更新及通知；3）取消/超时/提交前失败/提交后清理失败；4）发起 close 并检查真实原生调用、句柄与线程；5）恢复和重建，核验映射代次及残留隔离。 |
| 执行与观测 | 独立调用 Core 接口，记录输入/输出、线协议实际交互（适用时）、错误、句柄、资源状态与关闭时标；对照相同操作的业务可见行为 |
| 验收判据 | Core 不持有全局进程生命周期；资源创建者负责 open/close、在途操作和回调收敛；点表更新提交/回滚与本地代次一致，未完成 Native I/O 报 UNKNOWN，清理不确定进入 ISOLATED 而不伪报 CLOSED；无自动未知写入重试，全部异常及恢复逐工况验证。 |
| 证据要求 | 源码与测试 SHA、依赖版本、实际对端与 Fixture、原生帧及请求响应、测试 nodeid、故障时标、句柄和资源收敛记录 |

<p class="table-caption">表 10-9 CORE-UC-04 技术工况明细（技术工况参数化集合）</p>

| 技术工况 ID | 关联 SC | 受控输入/故障工况 | 可观察断言 |
|---|---|---|---|
| ST-12 | CORE-SC-005 | 线程池重复装配/冲突配置 | 幂等或明确拒绝 |
| ST-13 | CORE-SC-005 | Watchdog 重新连接、停止、代际竞争 | 不重复重连，不由旧回调覆盖新 Session |
| ST-23 | CORE-SC-005 | Watchdog 连续失败、指数退避、恢复回调失败 | 两次失败才重连，按配置周期退避，不重复建链 |
| ST-27 | CORE-SC-005 | Watchdog 重连后的缓存状态 | 不调用 `update_point_table()`；静态缓存保留，ADS 重新核符号 |

**写请求发送证据验收。** 按协议核对调用、实际发送、确认三个事件。驱动无发送观测、写入前拒绝、发送后超时的字段存在性须分别与原始证据相同。取消、重连或观测失败不能改变是否可重发的裁决。

## 10.3 非功能验收与能力探索

<p class="table-caption">表 10-10 Core 性能与资源验收</p>

| 关联 UC | 负载、环境及统计 | 目标与裁决 |
|---|---|---|
| CORE-UC-01 | Python 3.12、100 台×100 点、预热 10 次、重复 100 次，分别测 DTO 创建与语义身份计算 P50/P95、峰值内存；记录 CPU 型号 | 不依赖宿主服务；同内容哈希稳定；无可信硬阈值时限时探索稳定能力上限，不编造性能 PASS |
| CORE-UC-03 | 同一最小宿主业务函数执行 10,000 次，观测关闭/启用各 5 组，禁用外部出口并记录原始耗时 | 已有设计目标为启用观测后的中位总耗时增幅 ≤5%；无实测不可宣布达标，返回及异常严格不变 |
| CORE-UC-02/04 | ADS/Modbus/IEC104 各真实可用对端；资源创建/打开/关闭至少 100 轮，注入超时、取消、更新提交/清理失败 | 所有原生句柄、回调、Task 的终局可证明；未结清标记 UNKNOWN/ISOLATED，不得伪报 CLOSED |
| CORE-UC-02 | 授权诊断端点、Deadline 极值、可观测超时及错误比例 | 只读、不扫描未授权网络、资源有界；测量耗时与能力边界，未知证据返回 UNKNOWN |

测试机器、协议库/native 版本、对端、测量窗口及误差必须随证据提交。无可信容量阈值时遵照冻结模板 2.9 节能力探索：每组至少 3 个递增负载档位，每档至少 5 轮，记录首个可复现失败及稳定通过最高档；达到测试预算上限时明确记载停止原因；硬性安全与功能正确性不可因预算结束而豁免。

## 10.4 需求—用例—测试用例追溯矩阵

<p class="table-caption">表 10-11 Core 原始需求—业务用例—测试用例追溯</p>

| 需求及异常 | UC / SC | TC | 验收重点 |
|---|---|---|---|
| UR-01；CORE-UR01-E01/E02 | CORE-UC-01；CORE-SC-001/002 | CORE-TC-01 | DTO、Hash、领域关系与拒绝后恢复 |
| UR-02；CORE-UR02-E01/E02 | CORE-UC-02、CORE-UC-04；CORE-SC-003/005 | CORE-TC-02、CORE-TC-04 | 三协议能力、在线点表、未知写入与资源 |
| UR-03；CORE-UR03-E01/E02 | CORE-UC-03；CORE-SC-004 | CORE-TC-03、CORE-TC-04 | 非侵入观测、上下文与故障隔离 |
| UR-04；CORE-UR04-E01/E02 | CORE-UC-03、CORE-UC-04；CORE-SC-004/005 | CORE-TC-03、CORE-TC-04 | 线程、原生 I/O、重连/清理收敛 |
| UR-05；CORE-UR05-E01/E02 | CORE-UC-01；CORE-SC-006 | CORE-TC-01 | 共享值对象、单位与类型不变量 |
| UR-06；CORE-UR06-E01/E02 | CORE-UC-02；CORE-SC-007 | CORE-TC-02 | 授权只读诊断、错误、超时及证据 |

全部60项技术工况（ST-01～ST-60）作为 TC-01～04 的参数化子工况保留在第 10.2 节；不独立生成60个测试用例。每条 UR/异常、UC 与 SC 可正向关联 TC，每个 TC 可反向关联来源及要求；缺少真实协议端点时该工况 BLOCKED，不得计入 PASS。

<p class="table-caption">表 10-12 宿主配置 Hash 协同（跨模块专项，非 Core UC）</p>

| 场景 | 实际输入与验收谓词 |
|---|---|
| 启动和显式 Reload | 真实 Configuration 在一个 SQLite 事务内返回正式 DTO 与全局 View Hash；宿主校验生效后报告一致 Hash，Core 不读取 SQLite 或实现 Common RPC |
| 同 Hash / 无关业务 View 变化 | 同 Hash 返回 UNCHANGED；无关 View 变化可能更新活动全局 Hash，但不无故重建未变化的技术资源 |
| 非法候选/不可热更/在途 I/O | FAILED/RESTART_REQUIRED 保留旧活动 Hash；旧 Session 在明确安全边界后关闭，不重发 UNKNOWN 写入 |
| 业务并发身份 | `expected_revision` 若是合法设备命令 CAS，与全局业务配置 Hash 独立，不得抹除 |


<p class="table-caption">表 10-13 分类需求到场景和验收工况双向索引</p>

| 分类需求 | 对应 UR | 对应 SC | 对应 TC／工况 | 判据 |
|---|---|---|---|---|
| FR-01 | UR-01 | CORE-SC-001 | CORE-TC-01／ST-01、02 | 类型校验与纯对象构造 |
| FR-02 | UR-01、05 | CORE-SC-002、006 | CORE-TC-01／ST-03、14、28 | 内容身份稳定、引用闭合 |
| FR-03 | UR-02 | CORE-SC-003 | CORE-TC-02／ST-06～09、35、42、49 | 协议真实能力与拒绝 |
| FR-04 | UR-03 | CORE-SC-004 | CORE-TC-03／ST-10、11、60 | 观测非侵入 |
| FR-05 | UR-04 | CORE-SC-005 | CORE-TC-04／ST-12、13、23、27 | 显式资源管理 |
| FR-06 | UR-05 | CORE-SC-006 | CORE-TC-01／ST-14、15 | 共享对象不变量 |
| FR-07 | UR-06 | CORE-SC-007 | CORE-TC-02／ST-16～19、29 | 诊断只读且有证据 |
| PR-01 | UR-02、04、06 | CORE-SC-003、005、007 | CORE-TC-02／ST-19、24；CORE-TC-04／ST-12 | 截止时间与并发上界 |
| PR-02 | UR-03 | CORE-SC-004 | CORE-TC-03／ST-11、60 | 有界观测背压 |
| RR-01 | UR-01 | CORE-SC-001、002 | CORE-TC-01／ST-02～05 | 拒绝不改变有效对象 |
| RR-02 | UR-02、04 | CORE-SC-003、005 | CORE-TC-02／ST-09、53～58；CORE-TC-04／ST-13 | 未知写入及资源清理事实 |
| RR-03 | UR-03 | CORE-SC-004 | CORE-TC-03／ST-10、11 | 后端故障隔离 |
| SR-01 | UR-01 | CORE-SC-001、006 | CORE-TC-01／ST-02、15 | 非法输入拒绝 |
| SR-02 | UR-03、06 | CORE-SC-004、007 | CORE-TC-02／ST-18；CORE-TC-03／ST-60 | 只读诊断与安全边界 |
| CR-01 | UR-03 | CORE-SC-004 | CORE-TC-03／ST-10、60 | 观测可插拔与隔离 |
| CR-02 | UR-01～06 | CORE-SC-001～007 | CORE-TC-01～04／ST-01、06、10、12 | Core 不持有业务生命周期 |

<p class="table-caption">表 10-14 异常到场景、工况及恢复验收索引</p>

| 异常 | SC | TC／工况 | 失败与恢复 |
|---|---|---|---|
| CORE-UR01-E01/E02 | CORE-SC-001 | CORE-TC-01／ST-02、05 | 明确拒绝，合法 DTO 重试后成功 |
| CORE-UR02-E01/E02 | CORE-SC-003 | CORE-TC-02／ST-09、35、42、49、54、55 | 明确拒绝或 UNKNOWN；资源重新建立后恢复 |
| CORE-UR03-E01/E02 | CORE-SC-004 | CORE-TC-03／ST-11、60 | 出口失联或装配冲突隔离，恢复后无重复日志 |
| CORE-UR04-E01/E02 | CORE-SC-005 | CORE-TC-04／ST-12、13、23；CORE-TC-02／ST-54～58 | 失败收敛或隔离；确认清理后恢复 |
| CORE-UR05-E01/E02 | CORE-SC-006 | CORE-TC-01／ST-14、15 | 无效值拒绝；合法领域对象可构造 |
| CORE-UR06-E01/E02 | CORE-SC-007 | CORE-TC-02／ST-16～19、29 | 诊断失败有证据；授权端点复测 |




## 10.5 验收结果与证据要求

Core 的独立测试应完整记录真实接口、独立工业对端或缺失原因、协议/native 依赖版本、原生资源收敛、全部异常的拒绝与恢复、测试源码/生产源码 SHA 和 pytest nodeid。区分设计覆盖、测试代码已收集、实际执行和结果通过；报告 PASS/FAIL/BLOCKED/NOT_RUN，禁止把 Fixture/Mock 协议试验当成真实互操作 PASS。所有业务控制及跨模块最终结果由宿主和对应服务独立验收，不因 Core 的技术工况通过而自动通过。


**独立裁决边界**：`MODULE_DESIGN_COMPLIANCE`、`MODULE_STATIC_CHECK`、`MODULE_TEST` 和适用的本模块真实 Adapter/资源安全证据共同决定 `MODULE_ACCEPTANCE`；本模块缺陷不能用跨模块 PASS 抵消。其他业务模块或全链路环境缺失只影响相应 `CROSS_MODULE_ACCEPTANCE`/`FULL_CHAIN_E2E`，不得作为单模块不通过的唯一理由；系统生产准入另需真实跨模块及完整 E2E 通过。测试实现须提供本模块 TC→pytest nodeid、marker、Fixture 契约、真实对端及执行状态的可核查映射。

## 附录 AR112 控制链路追溯与安全边界

各运行实例使用独立有界非阻塞追溯队列，后台批量归档。基础模式记录关键控制和关联，完整模式按批扩展，异常模式保留有限前窗。禁用状态不启动任务。拥塞统计缺口，诊断不得挤占必要业务审计或阻塞安全动作。

## 附录 AR120 集中复测前的诊断传输约束

诊断发布端独立连接、有界队列、非阻塞入队。后台序列化、签名及限时发布。未连接、队列满、发送失败或超时均计数丢弃，不补发、不落盘、不等待队列空间。断连废弃整个连接及待发数据，包括异常前窗。重建连接后只接收新记录。停止时取消发布，限时关闭，无排空等待。失去发布确认并不证明服务端未接纳。关闭诊断不影响业务归档。
