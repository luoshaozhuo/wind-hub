# 测试符合性审查：tests/contracts/ + tests/configuration_service/

- 审查日期：2026-12-09　分支：feat/frozen-design-implementation-20261207（0ef4629b3）
- 范围：tests/contracts/（13 文件 / 214 nodeid）+ tests/configuration_service/（11 文件 / 67 nodeid），合计 281 nodeid
- 实际执行证据（本次全量运行，tmp 隔离）：**279 passed / 1 failed / 1 xfailed**（10.5s）
  - FAIL：`tests/contracts/test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted`（可复现）
  - XFAIL(strict)：`tests/configuration_service/schema/test_align_standard_seed.py::test_shipped_seed_is_canonical`（已知阻断：发行 Seed 仍 Schema 1.0.0）
- 设计判据：
  - Configuration_Service_软件设计_v2_20 §10（CFG-TC-01～04、CFG-UR01～04-E0x）
  - Common_接口设计_v1_8 §7（TC-01～03）
  - wind-hub_跨模块测试设计_v2_20 §8.5/8.6（E2E-TC-002-10、E2E-TC-003-03 声明）
  - testing.md（Scope/marker/真实性规则）
- Scope 重判规则：unit=纯逻辑；module=完整业务模块或公共契约表面（上下游可替身）；cross_module=≥2 真实业务模块协作；e2e=完整真实链路。

---

## 一、tests/contracts/ 明细（214 nodeid / 13 文件）

### 1. test_current_rpc_surface.py（9 nodeid，代表 `[module0-0]`～`[module3-expected3]` + 5 个函数）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/RPC 方法面（Common、Configuration、EnergyManager、Storage 四表面）+ configuration_service.server servicer 实现面 |
| 当前 marker | `module`（objective 自动 functional） |
| 实际 Scope | module（公共契约表面 + Configuration 实现表面）——一致 |
| Fixture | 无（纯 descriptor + 真实 servicer 类 introspection） |
| Mock | 无 |
| 实际断言 | 四服务方法名集合精确等于冻结清单；servicer 类定义了每个方法名；ReloadConfig 仅存于 CommonService；GetConfigResponse 字段号/Any 类型；ReloadResult 枚举冻结；WatchFrame/WatchGap 字段号冻结 |
| 设计判据 | Common v1_8 §7.2.2（TC-02 消息面）；D10 收敛（ServiceConfigControl 退役） |
| 处置 | **保留 + 补充**：`test_configuration_servicers_implement_every_declared_method` 仅查 `name in vars(cls)`（存在性），不验证非 NotImplementedError 占位；Configuration/EnergyManager/Storage 三个表面缺 IO 类型/流式性矩阵（与 test_service_matrix 分工需补 3 服务或改联合矩阵） |
| 证据状态 | IMPLEMENTED（方法面冻结）；PARTIAL（servicer 实现语义、3 服务 IO 矩阵） |

### 2. test_current_runtime_registration.py（8 nodeid，6 参数化业务模块 + 2）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/运行时注册与 OCI 部署编排表面（6 业务 main.py + configuration main.py + compose.yaml） |
| 当前 marker | `module` |
| 实际 Scope | unit（纯静态 AST/文本断言，无任何模块运行）——与 marker 不符；若按"注册契约表面"论 module 亦可，但断言强度是文本级，建议 unit |
| Fixture | 无（读源码文件与 compose） |
| Mock | 无 |
| 实际断言 | 6 个 main.py 含 `RuntimeBootstrap.from_environment()`、`get_runtime_config(`、注册业务 Servicer+CommonService、禁 `add_ServiceConfigControlServicer_to_server(`；configuration main 注册两 servicer；compose 8 容器 command/CONFIGURATION_ENDPOINT 匹配 |
| 设计判据 | D10 收敛（ServiceConfigControl 退役）；容器化部署 v2_14 |
| 处置 | **保留 + 修复**：全部为子串断言（注释/字符串可假阳性），应改 AST 级调用断言；`test_single_oci_entrypoint_matches_compose_business_roles` 与 test_full_chain_deployment_contract 的 compose 断言部分重叠 |
| 证据状态 | PARTIAL（文本级证明，非行为级） |

### 3. test_d10_matrix_contract.py（4 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/D10 验收矩阵元契约（tests/e2e 文件在场性 + manifest.example.json 语义） |
| 当前 marker | `module` |
| 实际 Scope | **unit**（纯静态文件/JSON 检查）；跨模块设计 §8.6 表 8-4 明确声明 `unit/functional` ——实现与设计声明不一致（问题类别 9） |
| Fixture | 无（读 tests/e2e 与 manifest） |
| Mock | 无 |
| 实际断言 | E2E-01..10/CTRL-01..10 映射文件存在且 manifest 含场景/控制项；e2e 测试文件禁 `pytest.skip(`/`xfail(`/强杀命令/旧 pb2；manifest 部署模式/容量/质量/run_id/无密码；CTRL 相位 kind 与 ≥10 设备测量 |
| 设计判据 | E2E-TC-003-03 声明"仅校验矩阵完整性和禁止假 PASS"——实现还断言 manifest 内容语义（超出声明但不冲突） |
| 处置 | **保留 + 修复 marker→unit**；`test_no_live_qualification_case_can_be_skipped_or_faked` 以字符串扫描替代真执行证据，只能作元守卫，不得单独充当"无假 PASS"证据（E2E-TC-003-03 证据状态维持 PARTIAL 直至 e2e 实跑） |
| 证据状态 | PARTIAL（元契约齐全；真实矩阵执行证据不在本文件） |

### 4. test_dcems_vendor_contract.py（3 nodeid）——**当前 FAIL**

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/DCEMS OEM 控制边界（third_party/dc-ems data.json 冻结寄存器图 + data_generator 可写点类型） |
| 当前 marker | `module` |
| 实际 Scope | unit（静态 vendor JSON + 纯模型 introspection）——与 marker 不符 |
| Fixture | vendor 发行文件（真实第三方数据） |
| Mock | 无 |
| 实际断言 | 9 个 isCtrl 点 varPath/addr/area/offset/dataType/highBit==1；4 个工厂输入非写寄存器；DG 设定点 unit/float32 |
| 设计判据 | E2E-TC-002-10（CTRL-10）声明"test_dcems_vendor_contract.py；实际 Vendor 运行证据另行核验" |
| 处置 | **修复（阻断级）**：`highBit==1` 在 6 个 holding 寄存器上实际为 0，测试 FAIL。git 证据：vendor data.json 在 f806c7d52（R4-R6 清理）被整文件替换，highBit 由 1→0，MANIFEST.sha256 同步变更——与测试断言"official vendor distribution remains immutable"直接冲突。须先裁定 vendor 更新合法性：合法→按新语义（coil=1/holding=0）修断言；非法→恢复 vendor。**在裁定前 CTRL-10/E2E-TC-002-10 不得计入 PASS（问题类别 2+6）** |
| 证据状态 | **MISSING（当前红）**；且按声明本就只是静态部分，闭环证据另计 |

### 5. test_field_numbers_and_legacy.py（9 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/Proto 字段编号、枚举冻结与退役边界（6 个 v1 proto 文件） |
| 当前 marker | `module` |
| 实际 Scope | module（公共契约表面）——一致（纯 descriptor 但断言即契约本体） |
| Fixture | 无 |
| Mock | 无 |
| 实际断言 | 字段号/名唯一；枚举唯一+UNSPECIFIED=0；RuntimeState/ReloadResult 冻结值；Snapshot 契约退役+reserved 4/5；6 包全 v1；公共消息只定义于 common；无 fault/inject/chaos 命名；无退役包/服务；GetServiceInfo 用自定义 Empty |
| 设计判据 | Contracts D10 收敛；Common v1_8 §5.3/§5.4 |
| 处置 | **保留 + 修复（断言不足 3 处）**：①`test_no_streaming_anywhere_and_no_google_empty_substitute` 名不副实——仅断言 GetServiceInfo 入参为 Empty，**没有任何流式性检查**（且 Common.Watch 本身就是 server-streaming，"no streaming anywhere"与冻结设计相悖；真实的"仅 Watch 可流式、禁客户端流"在 test_service_matrix 有断言）；②`test_all_packages_versioned_v1` 只查 6 包，漏 configuration.v1/energy_manager.v1/energy_manager_config/storage.v2（名字 over-claim；storage.v2 与 Storage 设计一致，属有意 v2）；③字段号断言仅 `>=1`，注释宣称的"1..max 连续占用/保留区间"未断言 |
| 证据状态 | PARTIAL |

### 6. test_full_chain_deployment_contract.py（3 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/部署编排表面（deploy/compose.yaml） |
| 当前 marker | **无 pytestmark**（自动 module/functional）——声明风格不一致（类别 9） |
| 实际 Scope | unit（纯静态 YAML 断言）；名称含 full_chain 易被误计为链路覆盖（类别 7 风险），docstring 已声明"不替代 real three-exit E2E" |
| Fixture | 无（读 compose.yaml） |
| Mock | 无 |
| 实际断言 | 8 业务服务单镜像+CONFIGURATION_ENDPOINT+SERVICE_ID；G1/G2 网络角色分离；configuration 独立管理、cli 在 management profile |
| 设计判据 | 容器化部署 v2_14 / industrial_gateway v1_60 收敛契约 |
| 处置 | **保留 + 补 marker + 建议改名**（去 full_chain 字样，如 test_deployment_compose_contract）；与 test_current_runtime_registration::test_single_oci_entrypoint… 断言重叠（compose command/endpoint 查两遍） |
| 证据状态 | IMPLEMENTED（静态层） |

### 7. test_generation.py（14 nodeid：4+9 参数化+1）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/Proto 生成物（10 stems × 4 后缀 + 9 servicer/registration） |
| 当前 marker | `module` |
| 实际 Scope | unit（生成物一致性/工具链检查，纯静态+子进程 --check）——任务允许讨论；按断言强度判 unit 更准，但作为契约生成门禁标 module 可接受 |
| Fixture | 无（子进程 scripts/generate_rpc.py --check） |
| Mock | 无 |
| 实际断言 | 40 产物存在；20 模块可导入；9 个 Servicer 类+注册函数存在；重生成字节一致且不改工作区；退役产物（collector_v2/sink/gateway/configuration_repository/service_config_control）不存在；无多余生成物 |
| 设计判据 | Common v1_8 §6.1 生成契约；memory"生成物清单须与 PROTO_FILES 同步" |
| 处置 | **保留**（可改标 unit）；`test_generation_is_byte_reproducible` 与 contracts/conftest.py 收集期 --check 双跑同一检查（可接受，收集期失败会整目录 error 而非单测失败，见类别 10） |
| 证据状态 | IMPLEMENTED |

### 8. test_message_semantics.py（22 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/消息字段语义（ScalarValue/optional/时间戳/分页/备份/诊断/命令/Gateway UpdateVariables/ClaimTargets） |
| 当前 marker | `module` |
| 实际 Scope | module（公共契约表面）——一致 |
| Fixture | 无（pb2 roundtrip） |
| Mock | 无 |
| 实际断言 | six-kind oneof roundtrip+互斥；optional presence（4 参数）；Sample 无值不零替代；Timestamp 兼容；10 个 List 请求分页字段；4 个变更请求 expected_revision（与 Common v1_8 §5.4.1 冻结一致，非退役接口）；备份/恢复消息；枚举冻结；Diagnose 阶段/证据/时限；命令字段；跨 proto 引用解析；ReadPoints/Interrogate 逐点结果；DG 场景/发电字段；Gateway 批量 wire roundtrip/字段号冻结/variable_id 语义/ClaimTargets roundtrip |
| 设计判据 | CLI 设计 v1_0 9.1-9.7；Common v1_8 §5.3-5.5；industrial_gateway v1_10 字段冻结 |
| 处置 | **保留**；`test_common_status_enums_frozen` 与 test_field_numbers_and_legacy::test_common_status_enum_frozen、test_current_rpc_surface::test_reload_result_enums_match_frozen_semantics 三处重复断言同一枚举（类别 7，验收勿三计）；GetMetrics/GetCapabilities 响应字段语义（单位/窗口/无伪造零的表达面）未断言（类别 3，Common TC-01 契约面 PARTIAL） |
| 证据状态 | IMPLEMENTED（主体）；PARTIAL（Metrics/Capabilities 面） |

### 9. test_sample_batch.py（66 nodeid；8/4/8/8/8 参数化组 + 22 单测）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/SampleBatch v4 线协议（contracts.sample_batch 生产模块） |
| 当前 marker | `module + invalid_input`（objective 自动 functional） |
| 实际 Scope | module（公共契约/线协议表面，上下游可替身）——与 docstring"纯单元测试"措辞矛盾但按规则"公共契约表面=module"判定一致；若细分：编解码回环组可归 unit，验证拒绝组是契约本体 |
| Fixture | 无（纯 pydantic 模型） |
| Mock | 无 |
| 实际断言 | schema_version 严格 int 4；Realtime 必带/Reliable 禁带 max_staleness + 通道/模式交叉拒绝；Subject token 安全（8 参数）+4 身份字段校验+设备域 Subject+envelope 不匹配拒绝；显式 null 保留；NaN/Inf 模型边界+JSON 常量+int64/uint64 边界（含 bool 区分）；naive/坏/跨区时间戳；重复 JSON key/多余/缺失字段拒绝；批次内重复 point_id/sample_id/空批拒绝；max_samples/max_bytes/非法 limits；编解码全字段回环；Reliable 省略可选字段；重发身份稳定（identity 9 元组）；frozen model；大批量回环+实测足迹（不虚构阈值） |
| 设计判据 | SampleBatch v4 冻结线协议（encode_kafka_wide/Sink Wire 历史坑） |
| 处置 | **保留**（本目录断言最强的文件）；66 项中大量参数化为同一拒绝语义的边界展开，按 TC 计数时应归并为"非法输入拒绝"一个判据族，勿逐参数重复计数（类别 7 提示） |
| 证据状态 | IMPLEMENTED |

### 10. test_scalar_codec.py（6 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/ScalarValue 编解码（contracts.scalar_codec） |
| 当前 marker | `module`（**声明在文件末尾第 70 行**，风格异常） |
| 实际 Scope | unit（encode/decode 单函数纯逻辑）——与 marker 不符 |
| Fixture | 无 |
| Mock | 无 |
| 实际断言 | 10 值 roundtrip；64 位精度；越界拒绝；NaN/Inf 编解码双侧拒绝；不支持类型拒绝；unset→None |
| 设计判据 | Contracts v1_6 ScalarValue 表 |
| 处置 | **保留 + 修复 marker**（迁至文件头并讨论 unit）；roundtrip 与 test_message_semantics::test_scalar_value_all_six_kinds_roundtrip 部分同判据（不同层：codec 函数 vs pb2 oneof，可接受但验收勿双计） |
| 证据状态 | IMPLEMENTED |

### 11. test_server_responsibilities.py（5 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/Server 运行时校验责任清单（wire 可表达性确认） |
| 当前 marker | `module` |
| 实际 Scope | module（公共契约表面）——一致 |
| Fixture | 无 |
| Mock | 无 |
| 实际断言 | 空 point_ids wire 可构造（Server 须拒）；UpdateResources 逐对象 MutationResult 表达+expected_revision 已退役；Restore 头/分块 wire 无法互约束；OperationResult 业务状态+错误码；清单长度==6 |
| 设计判据 | Contracts v1_53 校验责任划分 |
| 处置 | **保留 + 修复**：`test_documented_requirement_list_is_explicit` 仅断言常量长度=6，纯装饰（类别 4）；6 项 Server 校验责任中多数（分页上限、ABORTED 冲突、Bearer、头部一致性）在本文件只证明"可表达"，真实校验证据在 tests/configuration_service（部分已实证）——总账应记 PARTIAL 且禁止把"wire 可构造"当"校验已实现"（本文件 docstring 自己也如此声明） |
| 证据状态 | PARTIAL（按设计即为表达层证据） |

### 12. test_service_matrix.py（60 nodeid：8 + 51 参数化 + 1）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/Service Descriptor 矩阵（6 proto：common/collector/commander/sink/gateway/dg，51 RPC） |
| 当前 marker | `module` |
| 实际 Scope | module（公共契约表面）——一致 |
| Fixture | 无（descriptor） |
| Mock | 无 |
| 实际断言 | 每 proto 恰一服务+包名；总数 51；DG=9/Commander=8；InputExecution/Commander recovery/request_id 字段号冻结；51 RPC 逐个 IO 全名+禁客户端流+仅 Watch server 流；服务名集合 |
| 设计判据 | Contracts 冻结矩阵（v1_27/v1_28/v1_53 注释） |
| 处置 | **保留 + 补充**：①"51"仅为 6 服务子集，Configuration(11)+EM(2)+Storage(9) 不在矩阵内（全表面 73 RPC），test_rpc_total_is_51 命名易被误读为总量，与 test_current_rpc_surface 存在 Common 方法面重复断言（类别 7）；②config/EM/storage 三服务的 IO 类型/流式性无矩阵断言（类别 4/3）；③`test_commander_message_and_field_counts` 用总字段数==66 这类聚合数断言，语义弱（加一个字段就红，但无法定位契约意图） |
| 证据状态 | IMPLEMENTED（6 服务矩阵）；MISSING（config/EM/storage IO 矩阵） |

### 13. test_wide_rpc_v2_binding_consistency.py（5 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 公共契约/Storage v2 宽表 RPC 与 Configuration 资源/View 绑定（descriptor+grpc stub 路由） |
| 当前 marker | **无 pytestmark**（自动 module/functional）——声明风格不一致（类别 9） |
| 实际 Scope | module（公共契约表面）——一致 |
| Fixture | 无；Mock 对象：`Mock()` 作为 grpc channel 仅捕获 stub 注册路由字符串（合法用法，非冒充真实 RPC） |
| 实际断言 | QuerySamples IO/路由；StorageFilter 字段号/类型/presence；StorageValue oneof 无损数值；20 消息全字段布局冻结；StorageQuality 枚举；Configuration GetSourceResource=ResourceKey/GetResource=ViewKey/GetServiceRuntimeConfig 请求字段、GetConfigBundle 不存在 |
| 设计判据 | Storage_Service_软件设计_v2_18（windhub.storage.v2 与设计一致）；Configuration v2_20 §7.2 |
| 处置 | **保留 + 补 pytestmark**；`test_configuration_uses_current_typed_resource_and_view_contract` 与 test_current_rpc_surface 部分重复（类别 7） |
| 证据状态 | IMPLEMENTED |

---

## 二、tests/configuration_service/ 明细（67 nodeid / 11 文件）

### A. resources/

#### 1. test_current_sqlite_grpc.py（13 nodeid）——本目录核心真实证据

| 字段 | 内容 |
|---|---|
| 被测模块 | Configuration 模块（真实 ConfigurationRpcService/ConfigurationCommonService + 真实 SQLite + 真实 gRPC 回环）+ 真实 CLI（cli.main） |
| 当前 marker | `module`（objective 自动 functional） |
| 实际 Scope | module（真实 Configuration、下游替身）；`test_cli_export_restore_and_recheck_via_real_grpc` 驱动真实 CLI 客户端模块——若 CLI 计业务模块则为 cross_module（归属讨论，建议移 tests/cross_module 或明确 CLI 仅作客户端工具） |
| Fixture | live_configuration：真实 grpc.server + 真实 servicer + 迁移副本 SQLite（migrated_seed）+ 进程内回环；替身点：bootstrap_loader 用 lambda 固定返回（不走 _load_bootstrap YAML 校验路径） |
| Mock | 无（_AttachBearer 为真实拦截器） |
| 实际断言 | GetDatabaseInfo/CheckDatabase READY+2.1.0+integrity/FK/schema；GetCapabilities==声明面；GetServiceRuntimeConfig 未知身份 NOT_FOUND；读 RPC 不改 Hash；Export 分块+SHA+roundtrip+Restore 后 Hash 不变+提示含 reload；非法流 INVALID_ARGUMENT 且原库不动；CLI db-info/export/restore(--yes 门)/check；源资源 CRUD+Hash 演化；View 变更动 Hash 且可复现；UpdateResources 全有或全无（失败 Hash 不变+无残留）；只读 View+坏游标 INVALID_ARGUMENT；管理 RPC 匿名/错 token UNAUTHENTICATED+业务读免令牌；GetConfig 脱敏（无 sqlite_path）+64 位 Hash+ReloadConfig UNCHANGED+Watch 首帧 seq=1/实例 ID/Hash/Unpack READY+取消；Reload 空 request_id INVALID_ARGUMENT+未知 topic INVALID_ARGUMENT |
| 设计判据 | CFG-TC-01/02/03/04 多个判据 + Common TC-02/TC-03（Configuration 自身） |
| 处置 | **保留 + 补充**（缺口见第三节）：GetViewSchema 全目录零调用；Reload 四态只测 UNCHANGED（APPLIED/FAILED/RESTART_REQUIRED 缺）；UpdateResources request_id 重放幂等（设计"同一键的重放不应重复副作用"）未测；GetServiceRuntimeConfig 仅反例，正向 DTO（EM 之外五类服务）无 RPC 级测试；`assert "reload" in restored.message` 仅文本断言"Restore 不直接令业务模块生效"（弱，类别 4） |
| 证据状态 | PARTIAL→主体 IMPLEMENTED，缺口见上 |

#### 2. test_restore_concurrency.py（4 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | Configuration/backup.DatabaseTransfer（Restore 时序并发） |
| 当前 marker | `module + reliability` |
| 实际 Scope | module（完整子系统，真实类+真实 SQLite 文件）——一致 |
| Fixture | migrated_seed 副本 + 真实 DatabaseTransfer；_SlowStream 为测试内慢流（合法工装） |
| Mock | 无 |
| 实际断言 | 上传窗口读旧库完整（行+Hash）；上传不持全局锁（1s 内可 acquire）；切换撕裂检查（观测值只允许旧/新完整快照）；并发双 Restore 后单一完整库（_check_db 过） |
| 设计判据 | Configuration v2_20 §Restore"隔离校验→暂停读写→安全替换→重开连接"；CFG-UR04-E03 |
| 处置 | **保留** |
| 证据状态 | IMPLEMENTED |

#### 3. test_restore_mutation_safety.py（7 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | Configuration/backup + mutations + resources（Restore 回退安全、非有限 REAL、类型化游标） |
| 当前 marker | `module + functional` |
| 实际 Scope | module——一致 |
| Fixture | migrated_seed 副本 + 真实 DatabaseTransfer/ConfigurationWriter/ResourceReader |
| Mock | monkeypatch 注入 _check_db 失败 / sqlite3.connect busy 替身（故障注入，非冒充真实） |
| 实际断言 | 非法流/SHA 不符拒换保原库字节不变；替换后验证失败真实回退且恢复库可校验；回退失败明确报 unavailable；symlink 库拒绝不换靶；WAL checkpoint busy 拒绝保原库；NaN/Inf REAL 整笔拒绝零残留；游标绑定过滤值类型（1 vs '1'） |
| 设计判据 | §五.A/C/D 整改专项；CFG-UR03-E02、UR04-E02/E03 |
| 处置 | **保留** |
| 证据状态 | IMPLEMENTED |

#### 4. test_sink_gateway_task_identity.py（4 nodeid）——S-3

| 字段 | 内容 |
|---|---|
| 被测模块 | Configuration/mutations._validate_cross_resource_contracts（Gateway 投递目标须 Task 身份） |
| 当前 marker | **无 pytestmark**（自动 module/functional） |
| 实际 Scope | unit（单函数+手工内存 schema）——与 marker 不符；手工 schema 是**替身**（最小表集，与正式 Schema 可漂移） |
| Fixture | :memory: 合成 schema（替身）；被测函数真实 |
| Mock | 无 |
| 实际断言 | 合法 Task 身份通过；service 身份/跨 Farm/未知 task 三类拒绝（match "Gateway Sink target"） |
| 设计判据 | S-3（Sink Gateway 目标身份）；CFG-UR02-E02 跨 Farm 拒绝 |
| 处置 | **保留 + 修复**：补 pytestmark；合成 schema 有漂移风险，建议改用 migrated_seed 正式表结构（与 test_restore_mutation_safety 同法）或加 schema 对账断言 |
| 证据状态 | PARTIAL（功能实证，schema 替身） |

#### 5. test_sink_physical_ownership.py（12 nodeid）——Sink UR-03 物理归属

| 字段 | 内容 |
|---|---|
| 被测模块 | Configuration/sink_ownership.validate_sink_ownership（P0 跨实例物理目标唯一归属静态校验） |
| 当前 marker | `module + functional` |
| 实际 Scope | unit 倾向（单函数+合成 schema）/module 可接受（公共契约校验逻辑）；与 4 同类 |
| Fixture | :memory: 合成 schema（替身）；被测函数真实 |
| Mock | 无 |
| 实际断言 | 同 Service 共享端点允许；双 Service 同 Redis/Modbus/Kafka broker 集合（乱序）拒绝；停用不占归属；非法 brokers/无物理地址拒绝；hostname+IP 双占；**两个 known_gap 测试钉住已知缺陷**（跨目标 hostname/IP 别名不检出；Kafka Topic 不入归属键→不同 Topic 也误判冲突）；异协议同 host:port 分键 |
| 设计判据 | Sink UR-03（冻结"同一物理目标仅一个活动写所有者"）；与 memory"别名残余双写路径 P0"一致 |
| 处置 | **保留 + 修复**：两个 known_gap 测试当前以"不抛异常"钉住缺陷现状——修复缺陷时会反红，建议改 `xfail(strict=False, reason=…解除条件)` 或 known-issue marker（testing.md §5 要求 xfail 带解除条件）；synthetic schema 同上漂移风险 |
| 证据状态 | PARTIAL（缺口如实钉住，本身是好实践） |

### B. runtime_config/

#### 6. test_energy_manager_assembly.py（10 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | Configuration/energy_runtime.assemble_energy_manager + mutations.ConfigurationWriter（EM 强类型 DTO 装配与写路径校验） |
| 当前 marker | `module + functional` |
| 实际 Scope | module——一致（真实迁移副本 SQLite + 真实装配/写入代码） |
| Fixture | seeded_db：migrated_seed 副本 + 真实 EM 表数据（options BLOB 由 energy_manager_config_pb2 真实序列化） |
| Mock | 无 |
| 实际断言 | 正向全量装配（modes/policies×2/device/points×2/零字节启动策略合法）；7 类拒绝：mode 键不符、enabled 缺 target_source/control_law、UP/DOWN cycle 不一致、安全触发器不可禁、重复触发器、跨 Farm 设备、点 type/unit 不符；非法 EM 图经 writer.update 整笔回滚零残留 |
| 设计判据 | CFG-TC-02（EM 强类型+非法整体拒绝）、CFG-TC-03（BLOB 校验+原子回滚）、EnergyManager v2_22 |
| 处置 | **保留 + 补充**：TC-02 工况大面积缺——能力圆域、风机曲线、光伏模型、P/Q 指令语义全集、PFR 偏置/变化限速、LP/QP 目标与权重均未测（仅 GUARANTEED_RECTANGLE+P 通道）；TC-03"非规范或旧式 BLOB 拒绝"未测（无旧式 BLOB 构造拒绝用例） |
| 证据状态 | PARTIAL |

#### 7. test_standard_service_inventory.py（2 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 发行 Seed ↔ deploy/env.example 服务身份一致性 |
| 当前 marker | `module + functional` |
| 实际 Scope | unit（静态文件比对） |
| Fixture | 发行 Seed（只读 immutable 打开） |
| Mock | 无 |
| 实际断言 | 8 个 compose 业务服务 ID 在 Seed 对应表存在；ID 全非空且互异 |
| 设计判据 | 单一 Seed 发行输入原则 |
| 处置 | **保留**（unit 倾向，marker 讨论） |
| 证据状态 | IMPLEMENTED |

### C. schema/

#### 8. test_align_standard_seed.py（5 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | deploy/align_standard_seed.py（Seed 身份规范化工具）+ 发行 Seed |
| 当前 marker | `module + functional` |
| 实际 Scope | unit（子进程工具验证）；**归属讨论**（deploy 工具测试放 configuration_service/schema，可接受因 Seed 是 Configuration 核心资源） |
| Fixture | migrated_seed 副本 + _release_form 逆向迁移夹具；发行 Seed 只读 |
| Mock | 无 |
| 实际断言 | 发行 Seed 规范性（**strict xfail**：Seed 仍 1.0.0，阻断项）；迁移副本规范；apply 幂等且源字节不变+integrity/FK 过；alignment 保源+FK+身份/任务数断言；拒绝覆盖已存在输出 |
| 设计判据 | EM 开发前置（V06 Seed 1.0.0 待授权迁移——memory 在案） |
| 处置 | **保留**；strict xfail 带明确原因与解除条件（受控迁移发布），符合 testing.md §5；**验收不得计 PASS**（类别 6 提示，pytest xfail 不计正式 PASS） |
| 证据状态 | xfail=已知 FAIL（阻断中）；其余 IMPLEMENTED |

#### 9. test_current_seed_initialization.py（7 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | Configuration/main._initialize_database（原子 fail-closed 引导） |
| 当前 marker | `module` |
| 实际 Scope | module（启动初始化子系统）——一致 |
| Fixture | migrated_seed 副本（真实迁移产物）；发行 Seed 仅 symlink 用例 |
| Mock | 无 |
| 实际断言 | 合法 Seed 原子发布（字节等同+quick_check+无临时残骸）；坏 Seed 不留部分库；缺 Seed 不建库；已有库不被坏 Seed 覆盖；symlink 拒绝不换靶；4 并发初始化一致无残骸；Seed 的 serv_storage batch 限额==2000/5000（与 Pydantic 运行时限额对账） |
| 设计判据 | CFG-TC-01（合法 Seed/坏库不覆盖）、CFG-UR01-E01 |
| 处置 | **保留 + 补充**：缺"已存在坏库/版本不兼容（1.0.0 vs 2.1.0）→ 拒绝 READY 且不自行迁移"用例（CFG-UR04-E01 明确要求，当前零覆盖）；`_initialize_database` 用迁移副本执行，**发行 Seed 1.0.0 直接引导的启动路径无任何测试实证**（与 xfail 阻断同源） |
| 证据状态 | PARTIAL |

#### 10. test_shipped_gateway_target_seed.py（1 nodeid）——S-3

| 字段 | 内容 |
|---|---|
| 被测模块 | 发行 Seed 数据不变量（Sink→Gateway Task 引用与跨 Farm） |
| 当前 marker | **无 pytestmark**（自动 module/functional） |
| 实际 Scope | unit（纯 SQL 数据检查） |
| Fixture | 发行 Seed（只读） |
| Mock | 无 |
| 实际断言 | inst_sink_ext_gateway 引用皆指向存在 Task/Farm；无跨 Farm Sink/Gateway 目标 |
| 设计判据 | S-3 |
| 处置 | **保留 + 补 pytestmark**；与 test_sink_gateway_task_identity 同判据族（数据层 vs 校验层），验收计 S-3 一次 |
| 证据状态 | IMPLEMENTED |

#### 11. test_standard_configuration_seed.py（3 nodeid）

| 字段 | 内容 |
|---|---|
| 被测模块 | 发行 Seed Schema 不变量（发布/测试共享单 Schema） |
| 当前 marker | `module + functional` |
| 实际 Scope | unit（静态数据检查） |
| Fixture | 发行 Seed（只读 immutable） |
| Mock | 无 |
| 实际断言 | integrity/FK 过；19 张源表在场；meta_db_version==单行 1.0.0；pt_table 无 version 列；点表名无版本后缀；build_release 引用单一种子且 tests/ 无种子副本 |
| 设计判据 | 单一 Seed 原则；meta_db_version 语义（memory：CHECK 迁移坑） |
| 处置 | **保留**；与 test_align_standard_seed::test_shipped_seed_is_canonical 联合看：Seed=1.0.0 与迁移副本=2.1.0 双轨状态被两组测试如实固定 |
| 证据状态 | IMPLEMENTED |

---

## 三、问题类别清单（可定位）

### 类别 1 归属错误
1. `test_cli_export_restore_and_recheck_via_real_grpc`（tests/configuration_service/resources/test_current_sqlite_grpc.py:243）驱动真实 cli.main——真实 CLI+Configuration 两模块协作，按规则属 cross_module；现状混入 module 目录。
2. `test_current_runtime_registration.py` 静态检查 6 个业务模块 main.py——跨模块实现细节检查放在 contracts（公共契约）目录，与各模块自身测试重复面大。
3. `test_align_standard_seed.py` 实测对象是 deploy/align_standard_seed.py 工具（deploy 工件测试）。

### 类别 2 违反/危及冻结设计
1. **【阻断】** `test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted` 当前 FAIL：f806c7d52 将 third_party/dc-ems data.json 整文件替换（highBit 1→0×6，MANIFEST 同步改），与"vendor 发行不可变、以 OEM 图为准"的冻结前提冲突。裁定前 CTRL-10/E2E-TC-002-10 不得 PASS。
2. `test_no_streaming_anywhere_and_no_google_empty_substitute`（test_field_numbers_and_legacy.py:175）名字宣称"无任何流式"，与冻结设计（Common.Watch 为 server-streaming）相悖，且实际无流式断言。
3. 未发现测试锁定已退役接口：ServiceConfigControl/Snapshot/expected_revision(UpdateResources)/GetConfigBundle 的退役均有反向守卫（正确做法）。

### 类别 3 未覆盖 TC/异常分支（缺口）
**CFG-TC-01**：非 `configuration` hostname 拒绝 READY（_load_bootstrap 校验零测试）；DNS 故障不回退硬编码 IP；IP 变化重连（设计列为模块 TC 工况，本目录缺，或需明确移交部署/客户端测试）；坏库/版本不兼容启动拒绝不自行迁移（CFG-UR01-E01/UR04-E01 启动路径）；Reload 四态仅 UNCHANGED（APPLIED/FAILED/RESTART_REQUIRED 缺，CFG-UR01-E03）；权限失败"零副作用/不触发业务 Reload"未验证副作用面。
**CFG-TC-02**：GetViewSchema 全目录零调用（CFG-UR02-E04 的 View Schema 判据）；22 业务 View 同事务一致未测；Hash 独立复算（独立实现）未测；并发修改下查询一致性（CFG-UR02-E03）未测；GetServiceRuntimeConfig 正向 DTO（EM 外五类服务）无 RPC 级测试；EM 工况缺圆域/风机曲线/光伏模型/LP-QP 目标与权重/PFR 偏置与限速。
**CFG-TC-03**：写锁冲突/并发写（CFG-UR03-E01）零覆盖；UpdateResources request_id 重放幂等（设计 §7.2"同一键的重放不应重复副作用"）零覆盖；旧式/非规范 EM options BLOB 拒绝未测；FK/值域冲突仅间接覆盖。
**CFG-TC-04**：版本缺失/多行/不兼容拒启（CFG-UR04-E01）零覆盖；"Restore 不直接令业务模块生效"仅消息文本断言。
**Common TC-01～03（contracts 契约面）**：GetMetrics/GetCapabilities/GetEvents 响应语义（单位/窗口/游标/无伪造零的表达）断言缺；TC-03 Watch 首帧外的 Gap/慢消费/订阅超限/权限撤销/零副作用运行时行为本目录零覆盖（设计归 cross_module——总账须记 PARTIAL 而非以 contracts 消息面顶替）。

### 类别 4 断言不足
1. test_documented_requirement_list_is_explicit——纯常量长度断言（装饰性）。
2. test_no_streaming_anywhere…——名不副实（见类别 2）。
3. test_configuration_servicers_implement_every_declared_method——只查属性存在，不查实现（非 NotImplementedError）。
4. test_current_runtime_registration 全部——子串匹配（注释可假阳性），未用已 parse 的 AST。
5. test_current_sqlite_grpc:220 `assert "reload" in restored.message.lower()`——以提示文本近似"Restore 不自动生效"。
6. test_field_numbers_and_legacy:47-48 注释声称保留区间/连续性断言，实际仅 `>=1`。
7. test_service_matrix 聚合计数断言（66 字段/51 RPC/9 方法）语义弱、命名易误读（51≠全表面 73）。
8. Descriptor/矩阵类总体评价：test_service_matrix/test_wide_rpc 的逐字段布局断言是充分的（非"只查存在"）；不足集中在 config/EM/storage 三服务 IO 矩阵与 Metrics/Events 语义。

### 类别 5 Mock 冒充真实确认
未发现。test_wide_rpc 的 Mock(channel) 仅捕获路由；monkeypatch 仅故障注入；live_configuration 为真实 servicer+真实 SQLite+真实 gRPC 回环。注意点：live_configuration 的 bootstrap_loader 为 lambda 替身、servicer 直接装配不经 main.py——属 module 级合理替身，但 main.py 接线仅由静态文本测试覆盖（叠加类别 3）。

### 类别 6 无执行证据计入验收
1. test_shipped_seed_is_canonical（strict xfail）——正式分母保留、状态=已知 FAIL/BLOCKED，不得计 PASS。
2. test_dcems_vendor_contract（FAIL）——CTRL-10 静态部分红；且按 E2E-TC-002-10 声明"实际 Vendor 运行证据另行核验"，本文件 PASS 亦不足以裁 CTRL-10。
3. E2E-TC-003-03 声明"仅校验矩阵完整性"——test_d10_matrix_contract PASS ≠ E2E 矩阵执行证据。
4. test_server_responsibilities 的 6 项"Server 必须校验"清单——wire 可表达性 ≠ 校验实现；其中 Restore 头一致性/分页上限/ABORTED/Bearer 在 tests/configuration_service 有实证，ReadPoints.point_ids 非空拒绝的 Server 侧实证不在本两目录。

### 类别 7 同 TC 重复计数（验收勿双计）
1. Common 枚举冻结 ×3：test_current_rpc_surface::test_reload_result_enums_match_frozen_semantics、test_field_numbers_and_legacy::test_common_status_enum_frozen、test_message_semantics::test_common_status_enums_frozen。
2. CommonService 方法面冻结 ×3：test_current_rpc_surface[module0]、test_service_matrix EXPECTED、test_field_numbers_and_legacy::test_snapshot_contract_retired_from_common。
3. Configuration 方法面 ×2：test_current_rpc_surface[module1]、test_wide_rpc_v2…::test_configuration_uses_current_typed_resource_and_view_contract。
4. ScalarValue roundtrip ×2（message_semantics vs scalar_codec，不同层）。
5. 生成 --check ×2（conftest 收集期 + test_generation）。
6. S-3 ×2/3：test_sink_gateway_task_identity（校验层）、test_shipped_gateway_target_seed（数据层）、test_align_standard_seed::test_seed_alignment…（含 task 引用断言）。
7. compose 断言 ×2：test_current_runtime_registration::test_single_oci_entrypoint…、test_full_chain_deployment_contract。
8. test_sample_batch 66 项中大量参数化为同一拒绝族，按判据族计数。

### 类别 8 废弃测试/fixture/兼容逻辑
1. testing.md §1"禁止 current_*"命名——现存 4 个 test_current_*（test_current_rpc_surface / test_current_runtime_registration / test_current_sqlite_grpc / test_current_seed_initialization），属"尚未迁移的实际状态"，建议按业务用例改名（非阻断）。
2. 无废弃兼容逻辑：退役接口均有反向守卫（正确）。
3. test_sink_physical_ownership 两个 known_gap 测试钉缺陷现状——保留可以，但应带 xfail/known-issue 语义与解除条件，防止"钉缺陷"被误读为"期望行为"。

### 类别 9 marker 不一致
1. test_d10_matrix_contract.py 标 `module`，跨模块设计表 8-4 声明 `unit/functional`。
2. 无 pytestmark、靠 conftest 自动补（风格不一）：test_full_chain_deployment_contract、test_wide_rpc_v2_binding_consistency、test_sink_gateway_task_identity、test_shipped_gateway_target_seed。
3. test_scalar_codec.py 的 pytestmark 在文件末尾（第 70 行）。
4. 实际 unit 性质与 module marker 不符（建议改 unit 或补理由）：test_current_runtime_registration、test_d10_matrix_contract、test_dcems_vendor_contract、test_scalar_codec、test_sink_gateway_task_identity、test_standard_service_inventory、test_shipped_gateway_target_seed、test_standard_configuration_seed、test_align_standard_seed、test_full_chain_deployment_contract。
5. 真实性标注缺失：test_current_sqlite_grpc 用真实 servicer+真实 SQLite（非外部服务进程），未标 real_service；按 testing.md §3 若视 SQLite/进程内服务为真实依赖应显式标注（可讨论）。

### 类别 10 CI 选择问题（仅记录）
1. tests/contracts/ 不在 ci_scope._backend_pr_targets 任何映射中——单独修改 tests/contracts/ 不触发任何 integration/system PR target（仅 backend_fast functional）；src/contracts/ 变更才会拉起 integration-rpc/system-e2e。
2. ci_scope 目标启发式按路径"/reliability/、/performance/"识别，marker-based 的 test_restore_concurrency.py（reliability 目标）不在 /reliability/ 目录，改动 tests/configuration_service/ 只请求 functional 目标——reliability 门（ci_gate `-m "reliability…"`）在 PR 调度中可能不被触发（需核对 workflow 调用链）。
3. contracts/conftest.py 收集期跑 generate_rpc.py --check：失败时整个 tests/contracts/ collection error（非单测红），且与 test_generation 双跑；会拖慢每次收集（约 1-2s+）。
4. tests/conftest.py pytest_sessionstart 校验 collector 源检出（PYTHONPATH 错则整会话 exit 2）——worktree 已知坑，CI 配置须保持。

---

## 四、处置分布与计数汇总

| 处置 | 数量（按文件/组） |
|---|---|
| 保留（无整改） | 4：test_restore_concurrency、test_restore_mutation_safety、test_message_semantics（仅重复计数提示）、test_sample_batch |
| 保留+补充（补断言/补工况） | 9：test_current_rpc_surface、test_service_matrix、test_current_sqlite_grpc、test_energy_manager_assembly、test_current_seed_initialization、test_standard_configuration_seed(可选)、test_wide_rpc(仅 marker)、test_generation(可选 unit)、test_server_responsibilities |
| 保留+修复（断言/marker/命名） | 9：test_field_numbers_and_legacy、test_current_runtime_registration、test_d10_matrix_contract(marker)、test_scalar_codec(marker)、test_full_chain_deployment_contract(命名+marker)、test_sink_gateway_task_identity(marker+schema)、test_sink_physical_ownership(xfail 化)、test_shipped_gateway_target_seed(marker)、test_standard_service_inventory(可选) |
| 修复（阻断级） | 1：test_dcems_vendor_contract（当前 FAIL，vendor highBit 漂移裁定） |
| 删除 | 0 |

- 每测试恰一 Scope 一 Objective：客观上全部满足（conftest 自动补 objective）；Scope 重判不符 10 个文件见类别 9.4；objective 仅 1 文件 reliability（其余 functional），与设计声明一致。
- Fixture/Mock 违规：0（无 mock 冒充）；替身 schema 2 文件（sink_gateway_task_identity/sink_physical_ownership）记漂移风险。
- 证据状态分布：IMPLEMENTED 11 组 / PARTIAL 11 组 / MISSING 1（dcems_vendor 当前红）+ 各 TC 缺口明细见类别 3。
