<h1 class="title">Common 接口设计</h1>

<p class="subtitle">20261231</p>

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
  - 1.2 功能需求
    - 1.2.1 通用契约与模块扩展边界
    - 1.2.2 GetServiceInfo：获取服务身份（FR-RPC-01）
    - 1.2.3 GetServiceStatus：获取实际运行状态（FR-RPC-02）
    - 1.2.4 GetCapabilities：获取已实现能力（FR-RPC-03）
    - 1.2.5 GetMetrics：查询监测指标（FR-RPC-04）
    - 1.2.6 GetEvents：查询已记录事件（FR-RPC-05）
    - 1.2.7 Diagnose：执行有界只读诊断（FR-RPC-06）
    - 1.2.8 GetConfig：查询最后成功生效的配置（FR-RPC-07）
    - 1.2.9 ReloadConfig：显式安全重新加载（FR-RPC-08）
    - 1.2.10 Watch：持续订阅已产生的运行数据（FR-RPC-09）
  - 1.3 性能需求
  - 1.4 可靠性需求
  - 1.5 安全需求
  - 1.6 横切能力需求
- 2. 用例视图
  - 2.1 系统边界
  - 2.2 业务用例
- 3. 逻辑视图
  - 3.1 逻辑组件和职责
- 4. 开发视图
  - 4.1 契约源码与生成物目录
- 5. 对外接口与通信契约
  - 5.1 CommonService 接口全集
  - 5.2 完整服务定义
  - 5.3 基础公共消息结构
    - 5.3.1 公共复用数据类型
  - 5.4 配置查询与重新加载消息结构
    - 5.4.1 全局配置 Hash 统一契约
  - 5.5 Watch 持续订阅契约
    - 5.5.1 消息定义
    - 5.5.2 Topic 与模块扩展
    - 5.5.3 生命周期、流控和安全
  - 5.6 公共接口错误与空数据规则
  - 5.7 配置应用交互
  - 5.8 控制时标字典
  - 5.9 时标传输与身份鉴别
  - 5.10 证据键与关联
  - 5.11 运行记录接口
  - 5.12 控制追溯的观测点
- 6. 专题技术设计
  - 6.1 Protobuf 契约与代码生成
  - 6.2 运行状态与故障恢复
  - 6.3 进程内外计时
  - 6.4 时限与时钟
  - 6.5 独立时标的交付与停机
- 7. 测试与验收
  - 7.1 环境与范围
  - 7.2 测试用例与验收设计
    - 7.2.1 TC-01 服务发现、指标、事件与诊断
    - 7.2.2 TC-02 生效配置查询与安全加载
    - 7.2.3 TC-03 Watch 订阅与状态交叉验证
  - 7.3 非功能验收与限时能力探索
  - 7.4 UR–UC–TC 双向追溯
  - 7.5 证据与验收裁决

# 1. 软件需求

系统契约、配置身份及卷初始化边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 1 章。

逻辑采集帧由任务 ID、设备 ID、UTC 微秒采集时间、有序数值数组和 `quality_bitmap` 组成。主题已唯一确定的身份无需重复。

点序按冻结的物理测点名称 UTF-8 字节升序。每字节从低位起按两位排列，未采集为 0，正常为 1，异常为 2，可疑为 3，尾部填零，全正常可省略。

空值、布尔、带符号及无符号整数、浮点、文本和原始字节必须无损区分。独立源时标、接收时标及 RAW 采用可选扩展。拒绝未知任务、错序、长度冲突、非有限数和非法填充。

禁止逐点传输名称、单位、随机样本 ID 及额外点表版本字段。协议格式标志与传输幂等标识独立于业务采样身份。

Commander 的反馈状态增加 SUPERSEDED，区别于执行状态与 CONFIRMED。无量测的反馈终态沿用 feedback 阶段，quality 为终态，`value_text` 承载判定原因，`source_ns` 为事件判定时间，不作为量测时刻。

EnergyControlModeOptions 新增 `internal_reference_frequency_hz` 与 `internal_droop_kw_per_hz`，仅用于显式启用的内部 PFR。

运行配置携带来源采样周期和正整数 `sampling_multiplier`。采集帧保持任务、设备、时标及有序载荷，不增加批号或逐点 ID。以 UTC 纪元为共同相位，分发按采集槽号整除倍数选帧。重放与实时选帧一致。传输心跳不能改变采样选择。

## 1.1 原始需求

<p class="table-caption">表 1-1 原始需求契约与验收要求</p>

| 编号 | 需求 | 业务结果 |
|---|---|---|
| UR-01 | 服务身份与能力查询 | 可信身份、运行实例与支持能力 |
| UR-02 | 运行状态与诊断 | 真实业务就绪、依赖故障和分阶段诊断 |
| UR-03 | 指标与事件查询 | 有单位和统计窗口的指标，以及可追溯的事件 |
| UR-04 | 生效配置查询及更新应用 | 查询实际生效配置；从配置权威读取候选后安全切换 |
| UR-05 | 实时业务数据订阅 | 按 Topic 和强类型过滤条件持续获得已产生的运行快照与事件，明确缺口和权限 |

所有请求通过 gRPC 发起；反馈仅表示接口相应的查询结果或操作结果，不隐含现场控制已完成。通用接口只定义公共格式，业务计算、指标取值、事件种类和诊断阶段由模块自行实现。

## 1.2 功能需求

<p class="table-caption">表 1-2 功能需求契约与验收要求</p>

| 编号 | 来源 | 功能及可验证要求 |
|---|---|---|
| FR-01 | UR-01 | 支持 `GetServiceInfo` 和 `GetCapabilities`，响应结构统一，内容来自真实进程和模块功能 |
| FR-02 | UR-02 | 支持 `GetServiceStatus` 和 `Diagnose`，不将进程运行状态误判为业务就绪 |
| FR-03 | UR-03 | 支持 `GetMetrics` 和 `GetEvents`，明确时间、统计窗口、空数据与分页语义 |
| FR-04 | UR-04 | 支持 `GetConfig` 和 `ReloadConfig`，应用结果与实际生效配置一致 |
| FR-05 | UR-05 | 统一 `Watch` Server Streaming；所有独立 gRPC Service 支持 `service.status`，业务 Topic 由模块声明强类型过滤与载荷；订阅不得触发采集、控制或持久化修改 |

### 1.2.1 通用契约与模块扩展边界

Common **统一 RPC 方法、调用模式、公共 Protobuf 消息字段号、字段类型、错误码和安全下限**，而不统一各模块不同的业务参数取值、数据对象、指标、事件分类、诊断阶段或订阅载荷。

模块可自由定义其业务值域及可选参数，但必须在本模块设计书中明确输入含义、输出内容、适用范围、限制和测试用例；不能通过模块自行扩展破坏已发布公共 Wire Contract。

<p class="table-caption">表 1-3 通用契约与模块扩展边界契约与验收要求</p>

| RPC | Common 固定内容 | 模块自行定义的内容 |
|---|---|---|
| `GetServiceInfo` | 响应字段结构、身份真实性、运行实例语义 | `service_id` 的实际值、角色、软件及契约版本 |
| `GetServiceStatus` | 状态/依赖/生效 Hash 的字段和真实性规则 | 依赖项目、健康检查方法、模块业务就绪判据及扩展状态解释 |
| `GetCapabilities` | `rpc_names/protocols/features` 公共容器和如实声明原则 | 实际功能名、协议、能力值、可用 Topic 和模块能力说明 |
| `GetMetrics` | `scope/window_ms` 请求结构、`Metric` 公共字段、可信度/单位/时标要求 | 允许的 scope、统计窗口及其解释、指标名称与计算方式、指标数量及缺失策略 |
| `GetEvents` | 时间/过滤/分页请求字段及 `Event` 基础结构 | 过滤表达式、事件类别、严重级别、事件来源、保留范围、实际记录内容 |
| `Diagnose` | `target_id/stages/timeout_ms/correlation_id` 与阶段证据结构、安全时限 | 诊断对象、阶段清单、每阶段检查机制、证据项目、部分完成策略 |
| `GetConfig` | 仅返回实际生效配置、全局 Hash、加载时刻、`Any` 类型白名单验证 | 模块类型化配置 DTO 的字段、含义及公开字段范围 |
| `ReloadConfig` | 授权、四态结果、生效 Hash、失败保留旧配置和串行安全切换 | 配置检查项、资源切换方式、热更新能力以及需重启的参数 |
| `Watch` | 单 Topic、Server Streaming、`Any` 类型校验、公共帧/Gap、鉴权与有界背压 | 业务 Topic、Filter 的全部字段、允许的 Payload 类型、采样来源、触发/节流能力、每帧内容和容量上限 |

**接口演化约束：** 在现有公共字段能表达需求时，模块可自行新增业务 Topic、指标名称、事件类别、诊断阶段及类型化配置/Watch 消息，无须修改 Common。

若新增的请求参数或响应字段无法放入上述既定扩展点，应提出 Common 契约变更并检查全部调用方；不能将任意参数塞入 `scope`/`filter` 字符串或约定私有字段号来规避类型契约。对不适用的可选功能，模块应明确能力和错误语义，不得编造默认数据。

### 1.2.2 GetServiceInfo：获取服务身份（FR-RPC-01）

<p class="table-caption">表 1-4 获取服务身份契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 客户端在服务发现、连接建立、重连、验收时调用；Unary，只读、无业务副作用；对应 UR-01/FR-01/UC-01 |
| 输入 | `Empty`，无业务参数；调用方身份通过 gRPC 鉴权上下文传递 |
| 处理 | 从当前进程及正式注册契约取得身份，不查询另一进程或伪造启动时间；同一进程运行期 `runtime_instance_id` 恒定，进程重建后重新生成 |
| 输出 | `GetServiceInfoResponse`：`service_id`、`process_role`、`software_version`、`contract_version`、`started_at`、`runtime_instance_id`，不得缺省伪造身份 |
| 异常与处理 | 无合法身份返回 `UNAUTHENTICATED`；实际服务身份不可确定时返回明确错误，不返回看似合法的空身份 |
| 验收 | 同一运行实例重复查询结果一致；重启后实例 ID 改变、启动时间更新；内容与真实进程、服务注册和部署身份匹配 |

### 1.2.3 GetServiceStatus：获取实际运行状态（FR-RPC-02）

<p class="table-caption">表 1-5 获取实际运行状态契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 客户端按需检查服务健康、配置生效和依赖状态；Unary，只读；对应 UR-02/FR-02/UC-01 |
| 输入 | `Empty`；不得通过查询触发依赖重连、配置更新或控制操作 |
| 处理 | 汇总当前进程 `runtime_state`、实际依赖健康及观测时间；进程存活不等于 READY；配置相关字段从**最后成功生效**的内存配置与加载结果读取 |
| 输出 | `GetServiceStatusResponse`：`health`、`dependencies[]`、`observed_at`、`runtime_state`、`config_hash`、`config_loaded_at`、`last_reload_result`、`last_reload_message`；依赖应提供来源及观测时间 |
| 异常与处理 | 依赖故障或状态不确定如实反馈故障/未知，不默认为 READY；尚未生效配置不应返回候选 Hash；无法获得可信状态则明确失败 |
| 验收 | 模拟依赖失联、未加载配置及 Reload 失败；状态、当前 Hash 与 `GetConfig` 一致，故障不会被查询掩盖 |

### 1.2.4 GetCapabilities：获取已实现能力（FR-RPC-03）

<p class="table-caption">表 1-6 获取已实现能力契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 客户端在调用模块特有 RPC 或订阅 Watch 前查询支持范围；Unary，只读；对应 UR-01/FR-01/UC-01、UC-04 |
| 输入 | `Empty` |
| 处理 | 依据实际注册并可调用的接口、协议驱动及已启用能力构造清单；能力种类与特性值由模块自行规定，不得把仅有设计书而未实现的接口视为已支持 |
| 输出 | `GetCapabilitiesResponse`：`rpc_names[]`、`protocols[]`、`features[]`；已实现 Watch Topic 可按 Common 约定的 `watch:<topic>` 在 `features[]` 声明；其他 `features[]` 值及具体参数和载荷类型由模块正式契约规定 |
| 异常与处理 | 不支持的协议或 Topic 不得进入能力清单；获取能力发生内部错误时明确报错，不返回虚假的完整清单 |
| 验收 | 对照服务端 Descriptor、模块功能和实际订阅调用；至少声明 `watch:service.status`（仅在目标 Watch 实现并注册后）；清单中每个能力均可实际调用 |

### 1.2.5 GetMetrics：查询监测指标（FR-RPC-04）

<p class="table-caption">表 1-7 查询监测指标契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 客户端按需查询给定统计范围和窗口的运行指标；Unary，只读；对应 UR-03/FR-03/UC-02 |
| 输入 | `GetMetricsRequest.scope` 为模块自行定义的统计范围；`window_ms` 为请求窗口，其支持区间、0 的含义及是否提供窗口指标均由模块定义并公开，不得强迫所有模块采用同一统计口径 |
| 处理 | 仅返回真实采样或有依据的聚合指标；每个实际返回的 `Metric` 标明名称、值、单位、实际窗口及采样时间；模块自行决定指标集合和计算规则，但不得在查询时重新运行控制算法 |
| 输出 | `GetMetricsResponse.metrics[]`，每项包含 `name/value/unit/window_ms/sampled_at`；无可信数据时允许空集合，不得以数值 0 冒充缺失值 |
| 异常与处理 | 非法 scope、窗口或超出支持范围返回 `INVALID_ARGUMENT`；依赖缺失时返回明确错误或仅返回可证实的指标，不能伪造统计值 |
| 验收 | 固定输入样本验证统计窗口、单位、时标与数值；空样本与真实零值可区分，查询不改变业务状态 |

### 1.2.6 GetEvents：查询已记录事件（FR-RPC-05）

<p class="table-caption">表 1-8 查询已记录事件契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 客户端按时间区间、过滤条件分页查询服务事件；Unary，只读；对应 UR-03/FR-03/UC-02 |
| 输入 | `GetEventsRequest`：`from_time`、`to_time`、`filter`、`page_size`、`page_token`；模块自行规定过滤表达式、可查询事件分类、历史保留范围及页大小上限；Common 不固定其业务筛选语法 |
| 处理 | 从已记录的事件集合查询，不因请求而生成新的业务事件；按模块正式声明的稳定排序规则返回分页游标，禁止通过跨权限游标获取其他对象的事件 |
| 输出 | `GetEventsResponse.events[]`、`next_page_token`；每条 `Event` 包含 `event_id/timestamp/severity/source/error_code/message`，没有符合条件的记录返回空列表 |
| 异常与处理 | 时间范围颠倒、非法过滤条件、游标无效返回 `INVALID_ARGUMENT`；历史范围缺失不等于系统从未发生事件，不得暗示查询覆盖未保留历史 |
| 验收 | 同时间戳、分页边界、过滤、空集和授权隔离测试；分页无重复/漏项（在已约定一致快照或稳定数据集下） |

### 1.2.7 Diagnose：执行有界只读诊断（FR-RPC-06）

<p class="table-caption">表 1-9 执行有界只读诊断契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 客户端为排查服务/依赖故障显式请求诊断；Unary，不执行生产写入；对应 UR-02/FR-02/UC-02 |
| 输入 | `DiagnoseRequest`：`target_id`、`stages[]`、`timeout_ms`、`correlation_id`；诊断阶段、目标范围、阶段证据及支持的诊断手段由模块自行声明 |
| 处理 | 对模块声明并允许的诊断阶段进行限时检查，记录实际证据、耗时、观察时间与来源；每阶段独立反馈，整体状态不得掩盖部分失败 |
| 输出 | `DiagnoseResponse.overall_status`、`stages[]`、`limitations[]`；每个 `DiagnosticStage` 含阶段、状态、耗时、错误和证据 |
| 异常与处理 | 未知目标、非法阶段、超时需明确说明；可完成部分阶段时应保存已获得的证据并报告未完成限制；不得假定超时后现场 I/O 已结束 |
| 验收 | 注入正常、部分失败、阶段超时和缺证据情形，核对聚合状态、阶段结果与限制说明，不触发现场控制或配置变更 |

### 1.2.8 GetConfig：查询最后成功生效的配置（FR-RPC-07）

<p class="table-caption">表 1-10 查询最后成功生效的配置契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 管理端核查当前服务实际加载的配置时调用；Unary，只读；对应 UR-04/FR-04/UC-03 |
| 输入 | `Empty`；必须先验证读取生效配置的权限 |
| 处理 | 读取本进程最后成功应用的**模块自定义**类型化配置对象及其全局 `config_hash`、加载时刻；**不得重新查询 Configuration 的最新候选内容冒充生效配置** |
| 输出 | `GetConfigResponse.applied_config` 为允许列表内的强类型 Protobuf `Any`，附 `config_hash` 和 `config_loaded_at`；不得泄露密钥或访问令牌 |
| 异常与处理 | 尚无已生效配置返回 `FAILED_PRECONDITION`；权限不足返回 `PERMISSION_DENIED`；不可安全公开的敏感字段必须在类型化输出中受控隐藏 |
| 验收 | Configuration 改变但未 Reload 时内容及 Hash 不变；Reload 成功后同步更新；失败及需重启时保留原值；与 `GetServiceStatus` 一致 |

### 1.2.9 ReloadConfig：显式安全重新加载（FR-RPC-08）

<p class="table-caption">表 1-11 显式安全重新加载契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 具备授权的运维端在 Configuration 更新/恢复后显式请求重新加载；Unary，允许安全更换服务内存配置但不得修改 Configuration 数据库；对应 UR-04/FR-04/UC-03 |
| 输入 | `ReloadConfigRequest.request_id` 用于本次操作关联；必须验证调用方权限，同一服务并发 Reload 串行化 |
| 处理 | 从 Configuration 获取同一数据库快照的完整类型化配置与全局 Hash → 按模块自定义业务校验规则验证 → 比对当前生效 Hash → 准备模块资源 → 在对应安全边界原子切换；释放旧资源须在安全条件满足后进行 |
| 输出 | `ReloadConfigResponse.result` 四态：`RELOAD_UNCHANGED`、`RELOAD_APPLIED`、`RELOAD_FAILED`、`RELOAD_RESTART_REQUIRED`；`config_hash` 和 `message` 反映**最后成功生效**的配置及结果 |
| 异常与处理 | 配置无效、依赖不可用或资源准备失败时保留旧配置/Hash；无法安全热更时返回需重启但不自动重启；超时/取消不等于已执行的资源操作自动回滚，必须保证状态可验证 |
| 验收 | 验证四态、并发冲突、失败回滚、静态资源需重启及多模块同一全局 Hash；任何结果不得宣称未发生的配置生效 |

### 1.2.10 Watch：持续订阅已产生的运行数据（FR-RPC-09）

<p class="table-caption">表 1-12 持续订阅已产生的运行数据契约与验收要求</p>

| 项目 | 功能要求 |
|---|---|
| 基本信息与触发 | 客户端按需订阅运行状态或业务数据；Server Streaming，调用本身只读；对应 UR-05/FR-05/UC-04 |
| 输入 | `WatchRequest.topic` 必填，`filter` 采用模块为该 Topic 定义的强类型 `Any`，无筛选的 Topic 可不要求 `filter`；`min_emit_interval_ms` 仅表示推送节流请求，不强制业务统一采样周期；每次调用仅订阅一个 Topic |
| 处理 | 验证身份、Topic、消息类型和对象权限 → 注册只读观察者 → 使用有界缓冲持续发送已有观测数据；不得触发 Collector 主动现场读取、EnergyManager 新控制计算或其他业务写入 |
| 输出 | `stream WatchFrame`：`topic/runtime_instance_id/sequence/emitted_at/config_hash`；`content` 为强类型 `data` 或 `gap`，流内 `sequence` 从 1 严格递增 |
| 基础 Topic | 所有独立 gRPC 服务应支持 `service.status`；订阅建立先发送当前状态，变化后发送更新，载荷为 `GetServiceStatusResponse`；业务 Topic/Filter/Payload 由对应模块定义，不在 Common 复制 |
| 异常与处理 | Topic/类型/过滤范围非法明确拒绝；未授权或权限撤销拒绝/终止；慢客户端和数据缺失用 Gap 明示，内存受限可终止流；取消及时释放句柄，默认不补发历史 |
| 验收 | 验证首帧、状态变化、指定设备/测点过滤、强类型解码、对有计算周期的业务 Topic 核验周期关联、慢客户端丢帧、缺口、流取消、重连及无业务副作用；监控不能阻塞原有采集/控制链 |

上述各项均以第 5 章的字段号、消息类型和错误枚举为唯一权威；本节定义业务行为与验收条件，不重复定义 Proto 字段号。模块专用参数及响应业务内容（含 Topic、指标、事件、诊断、配置 DTO、数据质量）由模块设计规定；Common 只约束公共字段结构和安全下限。

## 1.3 性能需求

在固定机器、并发查询数、响应对象大小和真实业务负载下测量各 RPC 的吞吐、P95/P99、内存与 CPU；尚无正式目标时开展限时阶梯加载，分别报告最高通过负载与首次失败边界。

不得因诊断、指标、事件查询或 Watch 发送阻塞业务采集与控制任务。Watch 的并发流数、队列上限、单帧大小及推送速率由模块按真实业务负载测量上限；不得编造统一定量性能值。

## 1.4 可靠性需求

查询不得主动修改业务数据；Reload 验证或资源准备失败必须保留原已生效配置；RPC 超时/取消不证明底层异步 I/O 已结束。不确定的依赖健康明确报告未知或故障。Watch 各订阅使用有界队列、慢客户端须能报告缺口；断线默认不补发、不做持久队列，推送失败不得改变业务执行结果。

## 1.5 安全需求

查询和配置操作按受信身份授权；配置中凭据及敏感数据不得原样泄漏；通用接口不提供工业设备写入。权限失败不得形成配置状态修改。Watch 在建立订阅时检查 Topic 与对象范围授权，服务端还须在权限收紧或对象失权时终止或安全收缩订阅；不得泄露其他设备、租户或 Farm 的数据。

## 1.6 横切能力需求

`service_id`、运行实例、采样/事件时间、配置摘要与结果枚举采用统一语义。模块指标和事件值由模块实现，但不得改变公共字段类型和编号。Watch 的 Topic 命名、Filter/Payload 类型、数据时标及缺失语义由模块设计声明，公共帧字段及其含义只能由 Common 定义。

# 2. 用例视图

**验收约定**

查询、配置、控制、网关回查使用各自授权范围。验收逐服务验证正常、越权、无效主题、首次快照及非变更重载。凭据由隔离实例签发，清单仅列引用。公共接口采用唯一现行结构。外部协议版本、业务修订、配置身份及历史任务键不得作为内部版本字段清除。

## 2.1 系统边界

公共任务启停不授予历史写权限。评价查询、试算、重算、删除及取消经 EE 专用接口分别核验主体、风场与对象；未就绪、超时与订阅中断不得推导控制成功。

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    C["CLI / 管理客户端"] -->|"通用 RPC 请求"| S["CommonService"]
    S -->|"身份、状态、诊断、指标、配置结果及 Watch 流"| C
    S -->|"读取生效快照"| M[("模块运行配置")]
    S -->|"配置加载依赖"| R["Configuration Service"]
```

<p class="figure-caption">图 2-1 CommonService 上下文数据流</p>

## 2.2 业务用例

<p class="table-caption">表 2-1 业务用例契约与验收要求</p>

| UC | 业务场景 | 相关 UR | 覆盖分支 |
|---|---|---|---|
| UC-01 | 查看服务是否可用及其能力 | UR-01、UR-02 | 正常、未就绪、依赖故障、权限失败 |
| UC-02 | 查询运行证据与诊断故障 | UR-02、UR-03 | 合法过滤、空结果、非法分页、诊断超时 |
| UC-03 | 查看生效配置并申请加载变更 | UR-04 | 无变化、成功、失败、需重启、未授权、并发申请 |
| UC-04 | 订阅服务状态或模块运行数据 | UR-05、UR-01～UR-03 | 初始快照、设备过滤、周期关联、权限撤销、数据缺口、流取消和依赖异常 |

# 3. 逻辑视图

## 3.1 逻辑组件和职责

```mermaid
%%{init: {"flowchart": {"useMaxWidth": true}}}%%
flowchart LR
    A["客户端"] --> B["CommonRpcAdapter"]
    B --> C["ServiceIntrospection"]
    B --> D["RuntimeDiagnostics"]
    B --> E["AppliedConfigManager"]
    B --> W["WatchSubscriptionAdapter"]
    C --> F[("进程及能力状态")]
    D --> G[("指标、事件、依赖观察")]
    E --> H[("实际生效配置")]
    E --> I["Configuration API"]
    W --> T["模块运行数据快照/事件"]
```

<p class="figure-caption">图 3-1 公共 RPC 的模块逻辑职责示例</p>

<p class="table-caption">表 3-1 逻辑组件和职责契约与验收要求</p>

| 组件 | 职责 | 实现位置 |
|---|---|---|
| `CommonRpcAdapter` | 统一 RPC 解析、认证结果、响应编码 | Core 或模块入站 Adapter |
| `ServiceIntrospection` | 读取模块身份、实际能力与运行状态 | 模块 Application |
| `RuntimeDiagnostics` | 获取真实指标、事件、依赖诊断 | 模块 Application |
| `AppliedConfigManager` | 查询生效快照、校验并协调安全配置切换 | 模块 Application |
| `WatchSubscriptionAdapter` | 校验订阅类型/对象权限、绑定模块只读数据源、执行有界推送和缺口反馈 | 模块 Application + 入站 Adapter |

# 4. 开发视图

## 4.1 契约源码与生成物目录

```text
src/contracts/
├── common.proto                     # 公共 Service、请求/响应和复用类型
├── energy_manager.proto             # 专用 Service，import common.proto（示例）
├── <module>.proto                   # 其他模块专用 Service
├── common_pb2.py                    # 统一自动生成（示意）
├── common_pb2_grpc.py               # 统一自动生成（示意）
└── ...                              # 其他协议的统一生成物
```

**专用 Proto 的依赖方向：**业务模块的专用 Proto 仅导入所需公共类型，公共 `common.proto` 不导入业务 Proto。下例仅展示依赖语法，不重复声明任何业务 RPC、消息或字段号。

```protobuf
syntax = "proto3";
package windhub.example;
import "contracts/common.proto";

message ExampleLookupResponse {
  windhub.common.PointMetadata point = 1;
}
```

`ExampleLookupResponse` 是用于说明跨 Proto 类型引用的非交付占位示例，不属于任何实际业务 Service 或生成物；实际专用消息须以对应业务模块正式设计为准。模块 Adapter 依赖统一生成的消息和 Stub，禁止在业务目录复制 `*_pb2.py` 文件。构建和运行期必须使用同一套生成物。

# 5. 对外接口与通信契约

## 5.1 CommonService 接口全集

下表九项为 CommonService 的统一设计接口。公共请求/响应消息结构与字段号统一由本章确定；业务字段值域、指标/事件项目、诊断阶段、类型化配置和 Watch Filter/Payload 由模块自行定义，模块不得重定义 Common 公共字段号。

<p class="table-caption">表 5-1 CommonService 接口全集契约与验收要求</p>

| RPC | 请求类型 | 响应类型 | 功能 |
|---|---|---|---|
| `GetServiceInfo` | `Empty` | `GetServiceInfoResponse` | 服务身份 |
| `GetServiceStatus` | `Empty` | `GetServiceStatusResponse` | 运行与依赖健康 |
| `GetCapabilities` | `Empty` | `GetCapabilitiesResponse` | 功能能力清单 |
| `GetMetrics` | `GetMetricsRequest` | `GetMetricsResponse` | 带窗口和单位的指标 |
| `GetEvents` | `GetEventsRequest` | `GetEventsResponse` | 事件查询与分页 |
| `Diagnose` | `DiagnoseRequest` | `DiagnoseResponse` | 分阶段诊断 |
| `GetConfig` | `Empty` | `GetConfigResponse` | 当前实际生效配置 |
| `ReloadConfig` | `ReloadConfigRequest` | `ReloadConfigResponse` | 配置重新加载与应用 |
| `Watch` | `WatchRequest` | `stream WatchFrame` | 按强类型 Topic 过滤条件持续订阅已产生的运行数据 |

## 5.2 完整服务定义

```protobuf
syntax = "proto3";
package windhub.common;

import "google/protobuf/timestamp.proto";
import "google/protobuf/any.proto";

service CommonService {
  rpc GetServiceInfo(Empty) returns (GetServiceInfoResponse);
  rpc GetServiceStatus(Empty) returns (GetServiceStatusResponse);
  rpc GetCapabilities(Empty) returns (GetCapabilitiesResponse);
  rpc GetMetrics(GetMetricsRequest) returns (GetMetricsResponse);
  rpc GetEvents(GetEventsRequest) returns (GetEventsResponse);
  rpc Diagnose(DiagnoseRequest) returns (DiagnoseResponse);
  rpc GetConfig(Empty) returns (GetConfigResponse);
  rpc ReloadConfig(ReloadConfigRequest) returns (ReloadConfigResponse);
  rpc Watch(WatchRequest) returns (stream WatchFrame);
}
```

其中前六项及公共消息遵循 `src/contracts/common.proto` 已有字段号；`GetConfig`、`ReloadConfig` 使用第 5.4 节消息，`Watch` 使用第 5.5 节消息。目标九项均为设计契约，

## 5.3 基础公共消息结构

```protobuf
message Empty {}
message GetServiceInfoResponse {
  string service_id = 1;
  string process_role = 2;
  string software_version = 3;
  string contract_version = 4;
  google.protobuf.Timestamp started_at = 5;
  string runtime_instance_id = 6;
}
enum RuntimeState {
  RUNTIME_STATE_UNSPECIFIED = 0;
  RUNTIME_STARTING = 1;
  RUNTIME_READY = 2;
  RUNTIME_DEGRADED = 3;
  RUNTIME_DISABLED = 4;
  RUNTIME_FAILED = 5;
  RUNTIME_STOPPING = 6;
}
enum ReloadResult {
  RELOAD_RESULT_UNSPECIFIED = 0;
  RELOAD_APPLIED = 1;
  RELOAD_UNCHANGED = 2;
  RELOAD_FAILED = 3;
  RELOAD_RESTART_REQUIRED = 4;
}
message DependencyHealth {
  string name = 1;
  string health = 2;
  string detail = 3;
  google.protobuf.Timestamp observed_at = 4;
  string dependency_type = 5;
}
message GetServiceStatusResponse {
  string health = 1;
  repeated DependencyHealth dependencies = 2;
  google.protobuf.Timestamp observed_at = 3;
  reserved 4, 5;
  RuntimeState runtime_state = 6;
  reserved 7;
  string config_hash = 8;
  google.protobuf.Timestamp config_loaded_at = 9;
  ReloadResult last_reload_result = 10;
  string last_reload_message = 11;
}
message GetCapabilitiesResponse {
  repeated string rpc_names = 1;
  repeated string protocols = 2;
  repeated string features = 3;
}
message GetMetricsRequest { string scope = 1; uint64 window_ms = 2; }
message Metric {
  string name = 1;
  double value = 2;
  string unit = 3;
  uint64 window_ms = 4;
  google.protobuf.Timestamp sampled_at = 5;
}
message GetMetricsResponse { repeated Metric metrics = 1; }
message GetEventsRequest {
  google.protobuf.Timestamp from_time = 1;
  google.protobuf.Timestamp to_time = 2;
  string filter = 3;
  uint32 page_size = 4;
  string page_token = 5;
}
message Event {
  string event_id = 1;
  google.protobuf.Timestamp timestamp = 2;
  string severity = 3;
  string source = 4;
  string error_code = 5;
  string message = 6;
}
message GetEventsResponse {
  repeated Event events = 1;
  string next_page_token = 2;
}
message Evidence { string name = 1; string value = 2; }
message DiagnosticStage {
  string stage = 1;
  string status = 2;
  uint64 duration_ms = 3;
  string error_code = 4;
  string message = 5;
  repeated Evidence evidence = 6;
  google.protobuf.Timestamp observed_at = 7;
  string source = 8;
}
message DiagnoseRequest {
  string target_id = 1;
  repeated string stages = 2;
  uint32 timeout_ms = 3;
  string correlation_id = 4;
}
message DiagnoseResponse {
  string overall_status = 1;
  repeated DiagnosticStage stages = 2;
  repeated string limitations = 3;
}
```

### 5.3.1 公共复用数据类型

```protobuf
message ScalarValue {
  oneof kind {
    bool bool_value = 1;
    sint64 sint64_value = 2;
    uint64 uint64_value = 3;
    double double_value = 4;
    string string_value = 5;
    bytes bytes_value = 6;
  }
}
message AddressField { string key = 1; ScalarValue value = 2; }
message ObjectId { string id = 1; }
message Pagination { uint32 page_size = 1; string page_token = 2; }
message OperationRequest { string id = 1; string expected_revision = 2; }
message OperationResult {
  string operation_id = 1;
  bool accepted = 2;
  string desired_state = 3;
  string actual_state = 4;
  string revision = 5;
  string error_code = 6;
  string message = 7;
}
message PointMetadata {
  string point_id = 1;
  string data_type = 2;
  string unit = 3;
  bool readable = 4;
  bool writable = 5;
  repeated AddressField address = 6;
  optional double minimum = 7;
  optional double maximum = 8;
  string revision = 9;
}
message Sample {
  string point_id = 1;
  optional ScalarValue value = 2;
  string quality = 3;
  google.protobuf.Timestamp sample_timestamp = 4;
  google.protobuf.Timestamp queried_at = 5;
  string freshness = 6;
  string error_code = 7;
  string error_message = 8;
}
```

各业务模块的 `.proto` 均通过 `import "contracts/common.proto";` 使用这些类型及其固定字段号。公共 `ScalarValue` 具有互斥 `oneof`，不得将没有值的状态强制替换为数值零。

## 5.4 配置查询与重新加载消息结构

```protobuf
message GetConfigResponse {
  google.protobuf.Any applied_config = 1;
  reserved 2;
  string config_hash = 3;
  google.protobuf.Timestamp config_loaded_at = 4;
}
message ReloadConfigRequest {
  string request_id = 1;
}
message ReloadConfigResponse {
  ReloadResult result = 1;
  reserved 2;
  string config_hash = 3;
  string message = 4;
}
```

`applied_config` 使用 `google.protobuf.Any` 封装编译生成的**类型化**运行配置消息；`type_url` 标识实际消息类型，调用方必须按受控允许列表验证后解包，不能传任意 JSON 或自由字段。`common.proto` 不反向依赖具体业务配置 Proto。`GetConfigResponse` 的生效摘要与 `GetServiceStatusResponse` 一致；不存在有效配置时返回 `FAILED_PRECONDITION`，不返回空的伪配置。

`ReloadConfig` 由具备权限的调用方触发，模块从唯一 Configuration 权威取得完整配置并执行校验、资源准备和安全切换。相同配置内容为 `RELOAD_UNCHANGED`；生效成功为 `RELOAD_APPLIED`；失败保留旧快照为 `RELOAD_FAILED`；无法安全热切换返回 `RELOAD_RESTART_REQUIRED`。`config_hash` 指最后成功生效的全局业务 View 快照，不得用新候选的摘要冒充生效。需要重启的参数不由 Reload 自动重启容器。

### 5.4.1 全局配置 Hash 统一契约

全系统唯一配置内容标识为 `config_hash`，由 Configuration Service 在同一 SQLite 读取快照内，根据**全部正式业务只读 View 的实际数据**计算；

所有业务模块取得并存储该同一个全局 Hash。Hash 的规范化输入由 Configuration 设计唯一规定，包含 View 名称、列名、数据类型、NULL 及规范化数据值，按 View 和全部记录确定性排序；

排除数据库物理文件、时间戳、进程运行状态、元数据版本表及 Hash 本身。SHA-256 十六进制小写摘要用于一致性对比。

业务模块启动/Reload 取得相同快照的类型化 Service 配置与全局 Hash，**只有业务配置安全加载成功**才能替换本地已生效 Hash；

失败及 `RELOAD_RESTART_REQUIRED` 保留原 Hash。GetConfig、GetServiceStatus、ReloadConfig 仅返回本地**最后成功生效的全局 Hash**。

CLI 读取 Configuration 当前 Hash 与各模块生效 Hash，等值为 SYNCED，不等值为 OUTDATED，不可获取为 UNKNOWN；

全局任意业务 View 改变可能使所有尚未 Reload 模块 OUTDATED。

`meta_db_version.version` 只代表 SQLite Schema 兼容性版本，不属于模块配置生效标识；不定义全局 `config_revision` 或模块独立配置版本。已移除的字段号按 Proto reserved 处理，不复用；业务请求自身的 `expected_revision` 若用于其他领域并发控制，不得盲目删除。Configuration 自身的 GetConfig 仍仅报告独立引导状态，不将数据库 View 当作本服务引导配置。

## 5.5 Watch 持续订阅契约

**职责边界：** Watch 是统一的只读实时观测入口，`CommonService.Watch` 使用 Server Streaming。

订阅仅观察已经由模块采集、计算或记录的数据，**不得由订阅请求隐式触发现场协议读写、算法计算、任务启停或持久化更改**。一次请求订阅一个 Topic；

同一 Topic 的 Filter/Payload Protobuf 类型由模块设计书冻结，公共 Proto 不导入业务 Proto。

### 5.5.1 消息定义

```protobuf
message WatchRequest {
  string topic = 1;
  google.protobuf.Any filter = 2;
  uint32 min_emit_interval_ms = 3;
}
message WatchGap {
  uint64 lost_count = 1;
  bool count_known = 2;
  string reason = 3;
}
message WatchFrame {
  string topic = 1;
  string runtime_instance_id = 2;
  uint64 sequence = 3;
  google.protobuf.Timestamp emitted_at = 4;
  string config_hash = 5;
  oneof content {
    google.protobuf.Any data = 10;
    WatchGap gap = 11;
  }
}
```

<p class="table-caption">表 5-2 消息定义契约与验收要求</p>

| 字段 | 约束 |
|---|---|
| `topic` | 必填，区分大小写；公共主题使用 `service.` 前缀，模块业务主题使用模块命名空间（如 `collector.points`）；不允许模糊匹配或隐式订阅全部业务数据 |
| `filter` | 可选，但是否允许省略及实际 `type_url` 由 Topic 定义；必须按已声明 Protobuf 消息解包并逐字段校验，拒绝自由 JSON、任意 `Any` 类型和未授权对象 |
| `min_emit_interval_ms` | 0 表示不请求额外的推送节流，非零表示客户端希望的最小发送间隔；服务器可按公开能力及安全限额限制速率，不得据此改变业务采样/计算周期；节流不可宣称为无损原始数据 |
| `runtime_instance_id` | 与 `GetServiceInfo` 当前进程实例标识一致；重启后发生变化，不跨进程延续订阅 |
| `sequence` | 当前 gRPC 流内从 1 开始严格递增，含 Gap 帧；不作为业务样本序号、历史游标或跨订阅重放依据 |
| `emitted_at` | 封装帧的服务端 UTC 时间；采集时间、计算周期和控制执行时间保留在业务 Payload 内，不能用发送时刻代替 |
| `config_hash` | 该帧业务数据实际采用的已生效配置全局 Hash；不因订阅请求重新计算数据库 Hash；异步执行事件允许引用其原业务周期的 Hash |
| `data` | 强类型 `Any`；每个 Topic 由模块声明唯一载荷消息类型或显式封闭的多个允许类型，不得随意改变已发布 `type_url` |
| `gap` | 丢帧/缺口记录；`count_known=false` 时不得把 `lost_count=0` 理解为无丢失；`reason` 表示容量丢弃、源数据不可用等稳定分类 |

### 5.5.2 Topic 与模块扩展

<p class="table-caption">表 5-3 Topic 与模块扩展契约与验收要求</p>

| Topic | Filter | Payload | 必须遵守的语义 |
|---|---|---|---|
| `service.status`（所有独立 gRPC Service 必须支持） | 无 `filter`，或明确空 `Any` | `GetServiceStatusResponse` | 建立订阅后首先返回当前实际运行状态快照，随后在状态变化时推送；状态不变时不要求周期发送；无有效状态时返回明确错误，不伪报 READY |
| `collector.points`（模块示例） | `CollectorPointWatchFilter` | `CollectorPoint采集帧` | 设备和测点集合、数据质量和真实采集时标由 Collector 定义；不触发 `ReadPoints` |
| `energy_manager.farm_statistics`（模块示例） | `FarmStatisticsWatchFilter` | `FarmStatistics` | 同一统计快照、场站范围和实际统计时标由 EnergyManager 定义 |
| `energy_manager.device_control` | `DeviceControlWatchFilter` | `EnergyControlObservation` | 逐轮输入、设备状态、分配及输出，按授权范围裁剪 |
| `energy_manager.control_execution` | `ControlExecutionWatchFilter` | `CommandExecutionUpdate` | 关联原周期和请求，迟到反馈不产生新控制周期 |

业务示例 Topic **不是**由 Common 统一强制实现的功能，模块可根据需求独立增加、调整 Topic；必须在其专属设计中冻结所提供 Topic、Filter/Payload 的完整字段、允许的对象范围、推送触发、缺失语义、容量限制与测试。

业务 Topic 的消息定义存放于模块专用 Proto；Common 只定义本节公共帧。所有模块无论有无业务 Topic，均须实现 `service.status`。

业务专属命令、主动读取、历史查询和数据库导入导出流保留其专属 RPC，不迁入 Watch。

`GetCapabilities.features` 应声明实际支持的 Topic，条目格式固定为 `watch:<topic>`（例如 `watch:service.status`）；模块专属文档必须同时公布每项 Topic 的 Filter/Payload 类型与约束，不得只用能力字符串代替类型契约。未实现的 Topic 不得宣称支持。

### 5.5.3 生命周期、流控和安全

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant C as 订阅客户端
    participant W as CommonService.Watch
    participant A as 模块只读观测源
    C->>W: Watch(topic, typed filter, min interval)
    W->>W: 验证身份、Topic、类型及对象授权
    W->>A: 注册观察者
    A-->>W: 当前状态快照（service.status）
    W-->>C: WatchFrame(data, seq=1)
    loop 模块产生新观测
        A-->>W: 已有的周期快照或事件
        alt 流缓冲可用
            W-->>C: WatchFrame(data)
        else 超过有界队列
            W-->>C: WatchFrame(gap)
        end
    end
    C--xW: 客户端取消或断开
    W->>A: 注销观察者、释放句柄
```

<p class="figure-caption">图 5-1 Watch 鉴权、观察、缺口与取消</p>

<p class="table-caption">表 5-4 生命周期、流控和安全契约与验收要求</p>

| 情况 | 服务端义务 | 统一结果 |
|---|---|---|
| Topic 不存在或模块未声明 | 不注册观察者 | `INVALID_ARGUMENT`（未知 Topic） |
| Filter 类型不符、非法设备/测点、超出公开数量上限 | 不扩大订阅范围，不静默去除非法对象 | `INVALID_ARGUMENT`；对象不存在可用 `NOT_FOUND` |
| 认证失败或对象权限不足 | 不发送受限对象数据 | `UNAUTHENTICATED` / `PERMISSION_DENIED` |
| 订阅额度、帧大小或内存预算不足 | 不挤占控制/采集关键资源 | 建连拒绝 `RESOURCE_EXHAUSTED`；已建流按已声明的丢弃策略产生 Gap，无法安全维持时终止 |
| 数据源暂时不可用 | 不将缺失冒充零值或有效样本 | 业务 Payload 显式缺失/质量；必要时 Gap、`UNAVAILABLE` |
| 慢客户端、节流或观测缺口 | 有界队列、明确数据丢弃范围或未知计数；不能阻塞实时任务 | 先发 Gap 后继续最新有效快照，必要时终止流 |
| 权限撤销、订阅对象失权 | 不再发送失权对象数据 | `PERMISSION_DENIED` 结束流；不得静默扩大范围 |
| 取消、断线、模块重启 | 及时解除观察者注册并释放资源；不推断业务任务已停止 | gRPC 流结束；客户端重新订阅，默认不补发 |

本接口 **不提供历史重放、Resume Token、跨订阅有序性或交付确认**。同一订阅内发送顺序有保证，跨 Topic、跨进程及跨设备不保证全局顺序；

异步业务结果须由业务载荷中的 `cycle_id`、`request_id` 或等效标识关联。Watch 不承诺端到端无损，不承担 Collector→Sink→Storage 的高吞吐持久数据通道。历史数据继续由模块原有查询或 Storage 专用 RPC 负责。

**扩展责任划分：** Common 决定帧结构、连接生命期和安全底线；模块决定是否提供各业务 Topic、过滤字段、具体数据结构、触发频率、缓存容量及故障时可提供的数据范围。

模块不得借由 `Any` 返回未经登记的任意类型，不得将可选的模块业务 Topic 当成全系统强制 Topic；唯一公共必备 Topic 为 `service.status`。

**评价与管理调用边界。** EnergyEvaluator 作为业务服务实现公共九项 RPC，服务身份来自部署登记。必须提供 `service.status`，GetMetrics 按状态报告历史操作数，结果分页、删除和历史重算经专用服务处理。

GetConfig 只暴露授权范围内的类型化生效配置，规则依据版本和重算批次不改变公共 Hash 语义。服务 READY 不证明每个评价任务都有完整数据。

EE 作为 EM 只读订阅方分别订阅控制观测和异步执行结果。按来源实例、周期和请求关联，缺口或更换实例须终止跨缺口推断。无权访问单机时不得从全场订阅旁路读取。EE 不授予遥控、遥调、现场写入或配置发布权限。EE 的测量样本来自 Sink 的业务值交付通路，不能以状态订阅代替。

Web Server 是受信管理客户端，独立鉴别最终用户并限制自身下游凭据。查询、诊断、Reload 和试验执行权限分离。浏览器不直接持有服务凭据。升级服务端权限不能扩大已有用户会话范围。Common 不新增 Web 专用方法。对账必须匹配目标服务、运行实例及实际生效摘要，旧实例回执不可计为新实例确认。

**权限和状态语义。** EE 专用的 ListEvents 返回评价结果，Common.GetEvents 只返回服务运行事件。

不得混用两类分页、过滤或授权。EE 启动等待配置时对外 `RUNTIME_STARTING`，已启动后必需数据源中断为 `RUNTIME_DEGRADED`。

仅缺可选历史库时保留在线能力并报告依赖状态。Web Server 不实现业务 CommonService，管理入口可用性单独检测。查询权限不推导出试验启动、重算、删除或启停授权。

## 5.6 公共接口错误与空数据规则

公共状态、控制结果和评价证据分别查询。Watch 的运行状态及指标只反映采样时刻的观测，不能替代逐条 Kafka 确认、控制反馈、存储提交或评价结果。

消费位点与主题末端相等时仍应核验上游新鲜度。按 `runtime_instance_id` 划分重启边界，不把不同实例计数器直接相减。

普通自动控制的独立反馈沿用 Commander 查询契约，公共接口不派生操作标识或试验身份。

<p class="table-caption">表 5-5 公共接口错误与空数据规则契约与验收要求</p>

| 场景 | 统一处理 | 侧效应 |
|---|---|---|
| 请求身份缺失/无效 | `UNAUTHENTICATED` | 不返回敏感数据 |
| 请求身份有效但权限不足 | `PERMISSION_DENIED` | 不修改生效配置 |
| 非法参数、窗口、过滤器、分页游标 | `INVALID_ARGUMENT` | 查询无副作用 |
| 目标对象不存在 | `NOT_FOUND` | 不自动创建对象 |
| 不适用的可选诊断或业务能力 | `UNIMPLEMENTED`（能力清单须一致） | 不执行虚假逻辑 |
| 已支持但没有指标/事件 | 空 `metrics` 或 `events` | 不用零值代替缺失样本 |
| 依赖暂时不可用 | `UNAVAILABLE` 或返回明确降级诊断 | 不冒充 READY |
| 超时 | `DEADLINE_EXCEEDED` 或诊断阶段超时证据 | 不据此推断底层 I/O 已安全结束 |
| 资源容量超限 | `RESOURCE_EXHAUSTED` | 不隐式丢失已受理业务 |
| 配置 Reload 无法生效 | 返回四态结果及当前生效摘要 | 不做部分状态冒充完整成功 |

**调用身份与能力协商。** 服务端将已认证通道主体映射到服务、方法、风场和对象许可。代理以最小权限服务身份调用，最终用户与授权决策留在代理审计中。

元数据 `x-request-id` 关联一次业务请求，存在消息内 `request_id` 时二者须相同，冲突返回 `INVALID_ARGUMENT`。

`x-trace-id` 贯穿扇出调用，均限 1～64 个 ASCII 字母数字、点、下划线或短横线，缺失由入口生成。二者均无授权效力，幂等范围由业务方法规定。

客户端先读 GetServiceInfo 核验 `service_id`、`process_role`、`contract_version` 与 `runtime_instance_id`，再取 GetCapabilities 的 `rpc_names`、protocols、features，与实际权限、依赖和 GetServiceStatus 取交集。

以服务和运行实例为缓存键，重连、权限变化、Reload 或实例更换即失效。缺少功能禁用对应操作，未知标志忽略，禁止降级到绕过授权的通路。

能力存在不证明源数据完整。历史证据查询、任务控制和业务回读均用专用契约。

**时标与缺口。** Timestamp 表示 UTC 瞬时值。采样、接收、计算、发送与反馈各保留原时标、来源、同步质量和分辨率。

超时取本机单调时钟，跨机偏差未知时不得计算单向延时。以风场、设备、实例、配置摘要、周期、业务请求、命令、试验轮次及阶段序号关联，缺字段保持缺失，禁止按近邻时间猜配。Watch 丢帧或实例变化须标缺口并重取快照。

调用方收到 UNAVAILABLE、`DEADLINE_EXCEEDED` 或取消时只能确认本次通信中断。读操作可在剩余预算内退避，写操作先按原业务键查询，无法查证则返回未决。

前置依赖不满足用 `FAILED_PRECONDITION`，配额耗尽用 `RESOURCE_EXHAUSTED`。合法空集与来源不可达分别表达，局部缺口在专用响应携带范围、原因和水位。

验收须注入同名服务换实例、伪造身份、越权订阅、时钟回拨和写后断链，核对拒绝、失效、缺口及无重复副作用。

## 5.7 配置应用交互

```mermaid
%%{init: {"sequence": {"useMaxWidth": true}}}%%
sequenceDiagram
    participant C as CLI/管理端
    participant F as Configuration
    participant M as 业务模块 CommonService
    C->>F: UpdateResources (受控更新)
    F-->>C: 配置提交及全局 Hash
    C->>M: ReloadConfig(request_id)
    M->>F: GetServiceRuntimeConfig
    F-->>M: 完整类型化运行配置
    M->>M: 校验并原子切换
    M-->>C: 结果 + 当前生效摘要
    C->>M: GetConfig
    M-->>C: 实际生效配置及摘要
```

<p class="figure-caption">图 5-2 配置修改、加载与生效查询</p>

## 5.8 控制时标字典

<p class="table-caption">表 5-6 控制时标字典</p>

| 时标 | 定义 | 审查边界 |
| --- | --- | --- |
| T01 | 设备源时刻 | 可选，不用接收时间代填 |
| T02、T03 | 读取开始、结束 | 一次真实读取 |
| T04、T05 | 转换结束、发布调用 | 不推定消费成功 |
| T06、T07 | 消费接收、校验完成 | 按同一消息关联 |
| T08、T09 | Redis 写调用、确认 | T09 可晚于同一数据的读取 |
| T10、T11 | 读取调用、响应 | 按实际读批次取证 |
| T12、T13 | 更新状态、捕获快照 | 源采样时间独立保留 |
| T14、T15 | 控制计算开始、结束 | 按控制周期关联 |
| T16、T17 | 分配开始、结束 | 区分目标和分配身份 |
| T18、T19 | 提交、接收 | 区分两侧时钟 |
| T20、T21 | 接纳、出队 | 保留拒绝与未发 |
| T22、T23 | 下游交付、应答 | 无响应不填终态时间 |
| T24、T25 | 命令终态、独立反馈 | 终态不证明实际采样 |

控制时序以 UTC 整数纳秒交换，保留实际分辨率和同步质量。进程内耗时以本实例单调钟差为准，跨主机未校时、反序或缺端点时只展示原值。`received_ns` 为归档接纳时间，禁止代填业务时间。无来源留缺口，失败调用不伪装已送达。

沿用 ControlRecord 和标量值。独立阶段使用模块专属时序名称，`signal_id` 标识节点，`cycle_id`、`request_id`、`command_id` 按实际对象关联。

批次、样本、状态版本、计算周期、分配周期及执行身份形成多对多关系。作用域包括风场、实例、配置版本和时间范围。禁止用时间邻近推断因果。

源样本与派生量分开，试验轮次沿用原身份。诊断记录不得充当控制授权、ACK 或 EE 正式归因证明。

## 5.9 时标传输与身份鉴别

沿用 ControlRecord，单条消息为 32 字节 HMAC-SHA256 加原始 Protobuf，校验范围是完整载荷。

以角色专属独立密钥校验生产身份，记录必须匹配风场、设备、实例和角色专属 stage，unit 为 json。证据身份按实例、序号、信号生成，诊断实例及序号独立。

Subject 为 wh.trace.<风场>.<小写角色>.<设备>。Kafka 专用主题 `control_trace`，分区键按风场、实例、设备。诊断与运行记录分别传输。

## 5.10 证据键与关联

同一诊断实例、连接代次、设备和批次内，允许把读取与发布、实时接收与 Redis 写入分别合为一条签名记录。按实际时标字段判定阶段，保留原身份、各阶段耗时和结果。禁止跨批次合并。有限等待仅限诊断旁路，超时独立发出，按各模块追溯等待窗和关机规则处理。区分离线、队满、未确认、拒收及持久化积压。

目标周期与分配周期属于不同身份域。输入必须与分配指向的目标计算周期、目标身份、通道、实例、配置及实际计算时刻一致。风场输入以 origin 回到实际并网点。多源时刻逐样本保留，禁止使用最后一条记录覆盖集合。

## 5.11 运行记录接口

遵循[总体设计](wind-hub_总体逻辑架构设计.md#34-统一运行记录)的时间、身份、编码及丢弃规则。

<p class="table-caption">表 5-7 运行记录接口</p>

| Input | Output |
|---|---|
| 模块、任务、布局与配置身份，开始及结束时间和不可变值 | 提交状态、记录 ID、确认数、丢弃数和最后错误 |

提交立即返回。后台异步交付，确认仅表示代理接收。禁止把记录交付状态映射为业务执行结果。

Configuration.RecordTasks 按风场查询，变更要求角色与 `expected_revision` 匹配，仅更新明确传入的字段。

Storage.QueryRunRecords 只读，按风场、角色、起止微秒和可选记录 ID 筛选，左闭右开，每次 1 至 500 条。

记录身份按十进制字符串输出，避免浏览器精度损失。计数区分提交、确认、过期、溢出、拒绝、重试、编码错误、消费写入和关闭丢弃。

RecordTask 返回当前测点表与按实例分列的状态。后台每五秒原子替换独立内存卷中的状态文件，仅上报当前进程累计值，超过十五秒未更新标为失联。配置服务只读状态目录。监控失败不得停用生产者。采集和落库可单独控制，联动操作先开落库、后开采集，先关采集、后关落库。

## 5.12 控制追溯的观测点

<p class="table-caption">表 5-8 控制追溯的观测点</p>

| 阶段 | 时标 | 核对内容 |
| --- | --- | --- |
| 采集 | T01～T05 | 设备源时刻可缺，独立保留读、转换与发布边界 |
| 分发 | T06～T09 | 接收、校验、写调用和写确认 |
| 控制 | T10～T18 | 读取、更新、快照、计算、分配及提交 |
| 命令 | T19～T24 | 接收、接纳、出队、交付、应答和终态 |
| 反馈 | T25 | 独立采样，排除协议应答和写寄存器回显 |

时标生产角色包括 Collector、Sink、EM、Commander、Gateway 和 DG。停机文件交接适用于 Collector、Commander、Gateway 和 DG。独立时标与可选运行记录分别核对凭据、任务身份与确认。

# 6. 专题技术设计

## 6.1 Protobuf 契约与代码生成

<p class="table-caption">表 6-1 Protobuf 契约与代码生成契约与验收要求</p>

| 约束 | 规则 |
|---|---|
| 单一权威 | `src/contracts/common.proto` 定义全项目公共 Service 和消息 |
| 导入方向 | 每个 `src/contracts/<module>.proto` 单向导入 `contracts/common.proto` |
| 自动生成 | 所有 `*_pb2.py`、`*_pb2_grpc.py` 统一生成到 `src/contracts/` 管理的生成物位置 |
| 命名空间 | 公共包使用 `windhub.common`，专用包按模块独立命名 |
| 字段号 | 既存字段保持编号和类型，删除字段保留 reserved；不在业务 Proto 重定义公共名称 |
| 调用方 | Core、CLI、各模块全部使用同一次生成的正式消息和 Stub，不使用旧副本 |

## 6.2 运行状态与故障恢复

<p class="table-caption">表 6-2 运行状态、处置与验证</p>

| 状态或事件 | 处理规则与恢复依据 |
|---|---|
| 启动与就绪 | 宿主加载唯一契约，校验身份、时间和字段类型。 |
| 正常运行 | 分别表达受理、源确认、目标结果和最终业务结果。 |
| 依赖异常与恢复 | 响应缺失保留未知，断流后按已定义查询接口重新同步。 |
| 过载与限流 | 限制消息、分页和订阅，超出范围显式返回错误。 |
| 停止与中断 | 关闭订阅，取消不代表远端撤销，契约本身不落盘。 |
| 重启与重放 | 按原请求身份查询，禁止自动再次发起写操作。 |
| 配置切换 | 仅接受现行契约，冻结任务身份独立于接口定义。 |
| 观测与人工处置 | 报告请求标识、阶段和缺证原因，身份冲突由宿主处置。 |
| 故障验证 | 交叉验证源确认成功且目标未知、目标成功且源响应丢失。 |

**实现取舍。** 只保留一套 DTO 与生成物，禁止字段别名及重复编解码，不改变第三方标准。

## 6.3 进程内外计时

跨进程时标与本进程耗时分开存证。墙钟跳变时保留原始观测和不确定性，禁止补造时标或据此放宽过期判定。命令终态、模型执行、设定反馈与实测功率响应分别取证。

## 6.4 时限与时钟

UTC 用于业务时标和跨进程期限，单调钟用于本地调度及经过时间。原始单调钟仅作独立速率对照。按同一实际业务窗报告各钟跨度、跳变和回退，记录覆盖边界。发生校时异常仍按原期限拒绝失效命令，不改写原始时标。

## 6.5 独立时标的交付与停机

控制通路的角色边界见[总体设计](wind-hub_总体逻辑架构设计.md)第 3 章。

Commander、Industrial Gateway、Data Generator 和 Collector 经 JetStream 交付时标，不建立业务审计账本。

各自使用独立角色凭据和有界内存，业务线程不等待消息确认。每个实例的追溯等待窗由 `WIND_HUB_TRACE_QUEUE_SECONDS` 设置，默认 900 s（15 分钟）。

另由 `WIND_HUB_TRACE_QUEUE_LIMIT` 设置待发条数上限，默认 100000，先触及任一边界即淘汰最旧待发项并计数。

另允许一个在途项，配对和事件触发采样各最多 256 条。有效缓存时长取决于实际速率。条数上限不表示必能容纳15 分钟峰值流量。

对承担停机文件交接的四个角色，优雅关闭时仅将尚未确认的时标写入服务数据卷，按风场、角色和服务标识隔离，使用临时文件及原子替换。

恢复时先校验原签名、作用域和载荷，再按原身份续发。停机时间不计入新运行的等待窗。确认丢失可能产生重复，按原证据标识去重。损坏、凭据不匹配或不可写时报告异常，禁止当作发送成功。

非正常退出可能丢失内存记录。仅时标允许续发，控制命令、模型状态、模拟遥测和业务审计均不得经此通路恢复。

# 7. 测试与验收

测试设计遵守《软件设计模板.md》UR–UC–TC 多对多规则；执行结果由独立验收报告记录。

## 7.1 环境与范围

使用真实注册的 Common gRPC Server、授权客户端和至少两个不同业务模块；配置测试连接真实 Configuration，Watch 验证真实 Server Streaming，依赖/慢消费/超时可控。区分单模块、跨模块和 E2E，不能用 Mock 冒充真实协议或服务交互。

## 7.2 测试用例与验收设计

以独立 TC 覆盖多个 UC/SC，不强制 TC 与 UC 一一对应；各测试工况具备可观察正常、异常、边界与恢复判据。

### 7.2.1 TC-01 服务发现、指标、事件与诊断

<p class="table-caption">表 7-1 TC-01 查询与诊断验收</p>

| 字段 | 内容 |
|---|---|
| 关联 | UR-01～UR-03；UC-01、UC-02 |
| 范围及环境 | 两类真实业务模块的 Common gRPC Server、授权客户端，可注入依赖失联、进程重启、诊断超时 |
| 前置条件 | 正式 Descriptor 已注册，身份、能力、指标、事件与实际运行态可独立核验 |
| 工况与输入 | GetServiceInfo/GetCapabilities/GetServiceStatus 正常查询、重启、未就绪、权限失败；GetMetrics/GetEvents/Diagnose 正常窗口、空结果、非法分页/过滤、超时、部分失败、故障恢复 |
| 执行与观测 | 实际 RPC 请求响应，逐项记录身份、运行实例、依赖状态、时间戳、单位、窗口、事件游标、诊断阶段及业务副作用 |
| 验收判据 | 身份与能力真实、重启实例变化、不把存活误报 READY；无数据不伪造零；非法参数明确拒绝；诊断有界、只读且部分失败可判；恢复后状态可信 |
| 证据 | Descriptor、请求/响应、依赖与进程观测、指标/事件原始证据、故障时标、源码 SHA |

### 7.2.2 TC-02 生效配置查询与安全加载

<p class="table-caption">表 7-2 TC-02 配置与状态一致性验收</p>

| 字段 | 内容 |
|---|---|
| 关联 | UR-02、UR-04；UC-01、UC-03 |
| 范围及环境 | 真实 Configuration、业务模块、授权 gRPC 客户端及独立业务输出观测 |
| 前置条件 | 已有合法活动配置与全局 Hash，具备合法/非法候选配置 |
| 工况与输入 | GetConfig/GetServiceStatus 对账；ReloadConfig 的 UNCHANGED、APPLIED、FAILED、`RESTART_REQUIRED`；非法配置、失联、无权限、并发申请、恢复 |
| 执行与观测 | 实际 RPC、候选提交、Reload 和再查询；记录活动配置、Hash、资源和周期数据 |
| 验收判据 | 查询不触发更新；四态与实际生效配置一致；失败保留原快照/资源；需重启不自动重启；并发串行，无权限零副作用；恢复后不混用配置 |
| 证据 | 权威 View Hash、RPC 记录、前后配置和资源状态、实际业务输出、源码 SHA |

### 7.2.3 TC-03 Watch 订阅与状态交叉验证

<p class="table-caption">表 7-3 TC-03 Watch 流与安全验收</p>

| 字段 | 内容 |
|---|---|
| 关联 | UR-01～UR-03、UR-05；UC-01、UC-04 |
| 范围及环境 | 两类真实模块和 Server Streaming 客户端，支持慢消费、权限撤销、断流及恢复注入 |
| 前置条件 | service.status 与模块声明的业务 Topic/Filter/Payload 已正式注册 |
| 工况与输入 | 首帧、状态变化、业务采样、非法 Topic/类型、强类型过滤、Gap、慢消费、订阅超限、权限撤销、取消、重订阅 |
| 执行与观测 | 核对 EE 受限设备、跨流乱序、断线重订阅、Web 用户失权与旧实例回执场景。验证帧序号、Any 类型、时标、状态与实际数据，观察队列水位、取消和句柄释放 |
| 验收判据 | 状态与 GetServiceStatus 一致；缺口显式 Gap；慢订阅不阻塞业务；非法或无权限拒绝；取消释放资源；不诱发额外采集/控制/持久化修改 |
| 证据 | 实际订阅帧、强类型参数、故障时标、状态对账、资源与源码 SHA |

## 7.3 非功能验收与限时能力探索

已规定的功能正确性、信息安全和控制安全门禁不得降低。性能包括九项公共 RPC 的吞吐/延迟、Watch 订阅数、帧率、P95/P99、队列与内存峰值。预设阈值优先按固定负载测量；无可信数值时最多两轮优化或累计两小时优化编码（先达为限），冻结最终方案在同一环境重复测得的稳定能力上限；记录瓶颈和实测证据，未测为 `NOT_RUN`。

## 7.4 UR–UC–TC 双向追溯

<p class="table-caption">表 7-4 Common 需求、用例与测试追溯</p>

| UR | UC | TC | 重点工况 |
|---|---|---|---|
| UR-01 | UC-01、UC-04 | TC-01、TC-03 | 身份、能力、状态订阅 |
| UR-02 | UC-01、UC-02、UC-04 | TC-01、TC-02、TC-03 | 运行态、诊断、配置状态一致性 |
| UR-03 | UC-02、UC-04 | TC-01、TC-03 | 指标、事件、过滤、流式数据 |
| UR-04 | UC-03 | TC-02 | 配置四态、全局 Hash、原子生效与异常恢复 |
| UR-05 | UC-04 | TC-03 | Topic、Any、Gap、背压、权限及取消 |

双向核对所有 UR、UC 的正常、边界、异常及恢复场景；TC-01～03 允许跨 UC 覆盖，但每个适用工况均有明确判据。

## 7.5 证据与验收裁决

按 TC 内关联 UC/SC 工况分别记录 PASS/FAIL/BLOCKED/NOT_RUN；记录生产与测试源码 SHA、Proto/生成物、权限、实际环境、正常与异常请求、流数据及恢复情况。

公共字段号、oneof/optional、Any 类型以及 reserved 字段和线协议稳定性检查作为对应 TC 的契约断言，不强制为每个 Protobuf 字段单独拆分 TC。安全/数据契约失败不得 PASS，未执行不算通过。
