# 测试符合性审查记录：tests/industrial_gateway/ 与 tests/data_generator/

- 审查日期：2026-12-09；审查方式：静态源码审查（只读，未执行测试，不产生执行证据）。
- 收集基线：`pytest --collect-only -q` 实测 **tests/industrial_gateway = 139 nodeid**、**tests/data_generator = 206 nodeid**（合计 345；任务预估 125/228 与实测有出入，以实测为准）。
- 设计判据：`docs/design/industrial_gateway_软件设计_v2_27.md` §10（TC-01~04、表 10-9/10-10/10-11）、`docs/design/Data_Generator_软件设计_v2_26.md` §10（TC-01~04、表 10-5）；`ai_shared/rules/testing.md`（Scope/Objective 二维 marker、真实性谱系）。
- Scope 重判规则：unit=纯逻辑；module=完整业务模块（上下游业务模块可用契约替身，单模块+第三方协议 Server/客户端=module）；cross_module=≥2 真实业务模块；e2e=完整真实链路。模块自身工业协议真实收发、租约/围栏、gRPC 真实 wire 必须真实证据。
- **Marker 运行时语义（关键背景）**：`tests/conftest.py::pytest_collection_modifyitems` 会对未声明的 marker 自动补齐——owner 目录（tests/industrial_gateway、tests/data_generator）推断 scope=module，objective 缺失时默认 functional。因此"当前 marker"列区分【声明】与【运行时生效（推断）】；"每测试恰一 Scope 一 Objective"在运行时成立，但靠推断成立的客观目标错位（reliability 测试被归 functional）仍记问题 9。
- **设计冲突（记录不裁定）**：Gateway 设计 §10.6.1 称模块测试归属 `src/industrial_gateway/t/`（§10.6.4 命令 `pytest src/industrial_gateway/t`，该路径不存在），§10.1 与总体设计说 `tests/industrial_gateway/`；当前树在 `tests/industrial_gateway/`。DG 设计 §10.1 与当前树一致（tests/data_generator/）。

---

# 一、tests/industrial_gateway/ 详细表（139 nodeid / 12 测试文件 + 1 共享助手）

## 1.1 variables/test_variable_store.py — 21 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/variables/test_variable_store.py::*`（21：8 函数 + 13 参数组）；代表 `test_update_many_reports_per_item_results_and_keeps_successes`、`test_value_validation_boundaries[13 组]` |
| 被测模块 | `src/industrial_gateway/application/variable_store.py`（VariableStore、validate_value） |
| 当前 Scope/Objective | 【声明】module / 无（运行时推断 functional） |
| 实际 Scope | **unit**（纯逻辑，无外部边界；设计表 10-9 亦要求 unit） |
| Fixture | 无（直接构造 VariableStore） |
| Mock 对象 | 无 |
| 实际断言 | 未初始化读 None@v0；同值更新版本递增；13 类型边界（范围/NaN/Inf/类型）逐项拒绝；update_many 逐项成败（INVALID_VALUE/NOT_FOUND）且批次非事务先成保留；50 并发 per-variable 锁版本=50；seed_from 仅类型兼容迁移 |
| 设计判据 | 表 10-9 test_variable_store（unit/functional/variable：字段状态、完整变量写入与读取）；TC-01 逐点部分失败、值校验 |
| 处置 | **保留 + 修复 marker**：scope 改 unit、补 objective functional（或按 §10.6.2 补场景 marker variable）。内容与判据对齐，无需迁移 |
| 证据状态 | **IMPLEMENTED**（判据全落） |

## 1.2 variables/test_variable_leases.py — 10 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/variables/test_variable_leases.py::*`（10）；代表 `test_claim_fences_unleased_writer_and_allows_owner`、`test_batch_preflight_blocks_all_values_before_mutation` |
| 被测模块 | `src/industrial_gateway/application/variable_leases.py`（ClaimRequest/LeaseError/VariableLeases）+ VariableStore |
| 当前 Scope/Objective | 【声明】module / 无（推断 functional，**应为 reliability**） |
| 实际 Scope | **unit**（纯应用逻辑） |
| Fixture | 无；monkeypatch 仅替换模块内 monotonic 时钟（测试缝，非冒充） |
| Mock 对象 | 无 |
| 实际断言 | 无租约/空 token 一律 LEASE_LOST（含目标无人认领时）；跨目标原子认领（TARGET_CLAIMED）；RENEW/RELEASE/过期后旧 token 围栏；租约有效点缺失→逐项 NOT_FOUND 不整批失败；批预检不覆盖全目标→整批拒零变更；过期租约可被替换且旧 token 写拒；空 principal fail-closed；B 持 A 的 owner/token 续期/释放/写入全拒且 A 租约不破坏；同 owner_id 异 principal 不共享 |
| 设计判据 | 表 10-9 test_variable_leases（unit/reliability/lease，含"不同可信主体同 owner/token 不得续期、释放或写入"——已覆盖）；TC-01 无租约整批拒绝；表 10-11 `test_gateway_requires_lease_for_unclaimed_target`、`test_gateway_requires_matching_lease_for_full_batch`（应用层） |
| 处置 | **保留 + 修复 marker**（unit+reliability+lease）；gRPC 契约层（proto lease_token 端到端拒绝）另行补充（见缺口 G-1） |
| 证据状态 | **PARTIAL**（应用层 IMPLEMENTED；表 10-11 两场景要求"按第 7 章专用 Proto 契约"拒绝——RPC 边界无对应 nodeid） |

## 1.3 lifecycle/test_server_lifecycle.py — 9 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/lifecycle/test_server_lifecycle.py::*`（9）；代表 `test_stop_desired_never_recovers`、`test_failure_then_recovery_with_released_resources` |
| 被测模块 | `src/industrial_gateway/application/server_lifecycle.py`（ServerLifecycle 状态机） |
| 当前 Scope/Objective | 【声明】module / 无（推断 functional，**应为 reliability**） |
| 实际 Scope | **unit**（文件自述"纯状态机单元测试"） |
| Fixture / Mock | 无 / 无 |
| 实际断言 | 启停 happy path 各态；START 幂等不增 restart_count；STOP 欲望下不恢复（STOP 不复活，状态机层）；非法转移 mark_running/mark_stopped 抛错；失败恢复要求 resources_released=True；START from FAILED 须资源释放；mark_failure 拒空消息 |
| 设计判据 | 表 10-9 test_server_lifecycle（unit/reliability/lifecycle：期望/实际状态及恢复策略）；TC-03 STOP 不复活、恢复策略（状态机层） |
| 处置 | **保留 + 修复 marker**（unit+reliability）；真实进程级启停/看门狗证据缺口（G-3）不可由本文件冒充 |
| 证据状态 | **PARTIAL**（状态机完备；无真实 Server 进程 STOP/复活/资源释放证据） |

## 1.4 lifecycle/test_observability.py — 7 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/lifecycle/test_observability.py::*`（7）；代表 `test_snapshot_exposes_nine_named_metrics_with_units`、`test_events_are_bounded_filtered_and_paginated` |
| 被测模块 | `src/industrial_gateway/infrastructure/observability.py`（GatewayObservability） |
| 当前 Scope/Objective | 【声明】**零 marker**（运行时推断 module/functional） |
| 实际 Scope | **unit**（纯逻辑） |
| Fixture / Mock | 无 / 无（asyncio.run 驱动） |
| 实际断言 | 九指标名集+单位+covered<window 如实缩短 window_ms（不伪满窗）；nearest-rank P99=99ms 精确值；scope 过滤聚合计数；滑窗速率 vs 纪元计数+pending 即时读数；窗口不匹配/未知指标拒绝；事件环有界 4096+过滤+分页不重+非法 token 拒+未来窗空 |
| 设计判据 | 表 10-9 test_observability（unit/functional/metrics：指标事件和健康状态）；TC-04 无数据不伪 0（部分：空窗语义） |
| 处置 | **保留 + 修复 marker**（unit+functional+metrics）；TC-04 的 RPC 面、Watch、诊断零写缺口见 G-4 |
| 证据状态 | **PARTIAL**（九项指标纯逻辑 IMPLEMENTED；TC-04 完整判据未落） |

## 1.5 variables/test_forwarder.py — 29 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/variables/test_forwarder.py::*`（29：17 函数 + 14 参数组）；代表 `test_settlement_uncertain_rpc_failure_stays_unknown[6 码]`、`test_authoritative_rpc_refusal_is_rejected_not_unknown[8 码]`、`test_same_target_acceptance_order_matches_capture_order` |
| 被测模块 | `src/industrial_gateway/infrastructure/adapters/outbound/forwarder.py`（CommandForwarder）+ `application/forwarding.py` |
| 当前 Scope/Objective | 【声明】module + real_service / 无（推断 functional，**应为 reliability**） |
| 实际 Scope | **module**（真实 grpc.aio wire loopback + Commander 契约替身，符合"上下游业务模块可用契约替身"；§10.6.3 明示"Commander 对端使用隔离受控服务"） |
| Fixture | autouse token env；`tests/support/gateway.py::FakeCommanderService` |
| Mock 对象 | FakeCommanderService——脚本化 CommanderServiceServicer（受控契约替身，真 wire）；无 mock 库 patch |
| 实际断言 | 同值两次→两事件两不同 command_id 且用 GetDevice revision；REJECTED≠UNKNOWN 且不重试；7 类权威拒绝码→REJECTED 恰一次入站、0 命令铸造、恢复不闭锁；6 类不确定失败→UNKNOWN 且**同 request_id 恰重试一次**（无新 ID）、缓存保留；accepted 无 command_id→UNKNOWN；权威拒绝按 (device,point) 隔离；提交前 GetDevice 失败/超时→REJECTED 非 UNKNOWN；队列溢出 OVERLOADED；同目标串行（max_inflight=1）跨目标并发；排队过期不提交不查 revision；stop 时在途 UNKNOWN/ACCEPTED、排队 REJECTED、停后捕获 OVERLOADED；结果查询透传不重交；同目标受理序=捕获序（FIFO 前驱令牌）；后继取消 shield 前驱、链不死锁、令牌交接干净；stop 清空 _target_tails/_workers/队列无悬挂 |
| 设计判据 | 表 10-9 test_forwarder（module/reliability/command：Commander 终态分类、明确拒绝、UNKNOWN、无重试）；TC-02 一映射点最多一次提交、无新 ID 重发、ACK/ACCEPTED/APPLIED/UNKNOWN 不混淆；表 10-11 `test_gateway_repeat_same_value_write`（forwarder 层两事件） |
| 处置 | **保留 + 修复 marker**（补 reliability）；real_service 与"无 Mock"docstring 建议注明"真实 wire+受控 Commander 替身"以免误读（非违规） |
| 证据状态 | **IMPLEMENTED**（forwarder 终态语义）；协议写→事件→提交的整链集成无 nodeid（G-2），本文件不冒充 |

## 1.6 lifecycle/test_generator_rpc_client.py — 4 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/lifecycle/test_generator_rpc_client.py::*`（4）：`test_submit_resolves_generation_and_preserves_request_identity`、`test_get_execution_whitelists_states_and_validates_echoed_request_id`、`test_missing_token_and_non_loopback_are_rejected`、`test_rejected_update_returns_not_accepted_receipt` |
| 被测模块 | `src/industrial_gateway/infrastructure/adapters/outbound/grpc/generator_client.py`（GeneratorRpcClient，G2→DG 出站） |
| 当前 Scope/Objective | 【声明】module + real_service / 无（推断 functional） |
| 实际 Scope | **module**（真实 grpc.aio wire + ScriptedGeneratorService——DG 契约替身） |
| Fixture | autouse token env（WIND_HUB_TEST_GENERATOR_TOKEN） |
| Mock 对象 | ScriptedGeneratorService（脚本化 DataGeneratorServiceServicer，记录调用/request_id） |
| 实际断言 | submit 解析 generation_id 并透传 request_id/generation_id；get_execution 证据白名单 PENDING/APPLIED 直通、REJECTED→UNKNOWN、回显 request_id 不匹配→UNKNOWN（不采信）；缺 token/非 loopback 拒绝；INPUT_REJECTED→accepted=False 回执 |
| 设计判据 | TC-02/TC-03 证据语义（ACK≠执行确认、UNKNOWN 不伪成功、身份绑定）；表 10-9 无同名文件（属 command_outcomes / grpc_* 责任域） |
| 处置 | **保留 + 修复 marker**（补 functional 或 reliability） |
| 证据状态 | **PARTIAL**（对端为脚本 DG；真实 DG 联调归 cross_module，符合 §10.1 责任边界） |

## 1.7 control/test_simulation_controller.py — 9 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/control/test_simulation_controller.py::*`（9）；代表 `test_accepted_then_pending_then_applied_evidence_promotion`、`test_expired_command_and_rejected_receipt_and_transport_failure` |
| 被测模块 | `src/industrial_gateway/application/simulation.py`（SimulationController） |
| 当前 Scope/Objective | 【声明】module / 无（推断 functional） |
| 实际 Scope | **unit**（文件自述"单元测试……全部使用进程内脚本替身"） |
| Fixture | 无 |
| Mock 对象 | FakePort（SimulationInputPort 脚本替身，进程内） |
| 实际断言 | ACCEPTED→PENDING→APPLIED 证据提升且查询携带受理时 generation/request 身份、各通道关闭；UNKNOWN/查询失败永不为 APPLIED（EXECUTION_NOT_CONFIRMED/QUERY_FAILED）；同身份并发重放只一次提交、返回同一结果；同 request_id 异载荷→IDEMPOTENCY_CONFLICT；未知身份/异 caller 不可见证据（不发查询）；同设备 FIFO 串行；过期命令零提交、INPUT_REJECTED、传输歧义 accepted=True+UNKNOWN 不盲重试、确定性 ValueError→REJECTED；缺 effective_step→UNKNOWN 不查询；容量超限拒绝 |
| 设计判据 | TC-02 三层状态不混淆、无新 ID 重发（模拟指令通道 ExecuteSimulationCommand/GetSimulationExecutionResult） |
| 处置 | **保留 + 修复 marker**（unit+reliability） |
| 证据状态 | **PARTIAL**（端口替身；与 1.6 互补覆盖 G2↔DG 契约两侧） |

## 1.8 control/test_token_security_schema.py — 20 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/control/test_token_security_schema.py::*`（20：8 函数 + 12 参数组）；代表 `test_disabled_control_rejects_active_mappings`、`test_read_stale_after_ms_rejects_invalid_values[8 组]` |
| 被测模块 | `src/industrial_gateway/infrastructure/config/schema.py`（pydantic 配置准入模型） |
| 当前 Scope/Objective | 【声明】module / 无（推断 functional） |
| 实际 Scope | **unit**（纯 schema 校验） |
| Fixture / Mock | 无 / 无 |
| 实际断言 | 未知字段/非 loopback listen_host 拒绝；callers 非空；token_env 格式与 permissions 白名单校验；sink_listener_port 冲突拒绝；重复 token_env 拒绝；read_stale_after_ms 零/负/布尔/浮点/字符串拒、None 合法；ControlTarget 需 token 身份、kind=none 不得带 token、SimulationTarget scenario_id 非空白；enabled=False 或 target=none 时 mappings 一律拒绝 |
| 设计判据 | 表 10-9"令牌与网络隔离专项"（module/reliability/authorization）**部分**；表 10-11 `test_gateway_control_mapping_guard`（配置拒侧部分） |
| 处置 | **保留 + 修复 marker** + **补充**运行时鉴权/对外监听限制行为测试（G-5） |
| 证据状态 | **PARTIAL**（schema 凋入层；无真实 gRPC 令牌校验、无网络隔离证据） |

## 1.9 modbus/test_modbus_codec.py — 8 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/modbus/test_modbus_codec.py::*`（8：4 函数 + 4 参数组） |
| 被测模块 | `src/industrial_gateway/infrastructure/adapters/inbound/modbus/codec.py`（RegisterMap/RegisterMapping/encode/decode） |
| 当前 Scope/Objective | 【声明】module / 无（推断 functional） |
| 实际 Scope | **unit** |
| Fixture / Mock | 无 / 无 |
| 实际断言 | 5 类型 roundtrip；大小端字序；部分写/跨值写拒绝（complete）、映射重叠拒绝；NaN 拒、不完整读拒、地址空间越界拒 |
| 设计判据 | 表 10-9 test_modbus_framing（module/functional/framing）**部分**（编解码非分帧） |
| 处置 | **保留 + 修复 marker**（unit+functional）；framing 半包/分帧/溢出缺口见 G-6 |
| 证据状态 | **IMPLEMENTED**（编解码判据）；framing 判据 MISSING |

## 1.10 modbus/test_modbus_server_interop.py — 8 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/modbus/test_modbus_server_interop.py::*`（8）；代表 `test_read_write_areas_and_batch`、`test_malformed_frame_closes_connection_only` |
| 被测模块 | `src/industrial_gateway/infrastructure/adapters/inbound/modbus/server.py`（DeviceModbusServer）+ codec |
| 当前 Scope/Objective | 【声明】module / 无（推断 functional） |
| 实际 Scope | **module**（真实 pymodbus AsyncModbusTcpClient ↔ 真实 DeviceModbusServer loopback TCP——工业协议真实收发，规则满足） |
| Fixture | `env`：真实 server + VariableStore + WriteCapture |
| Mock 对象 | 无。WriteCapture 为 on_write 回调缝（记录真实到达的写事件），非被测物冒充 |
| 实际断言 | 四区（holding/coil/input/discrete）读回寄存器级精确值+批量写+混合批（含未授权 coil）整体拒不做部分写；非法地址/部分逻辑值写/跨逻辑值读拒；allowed_writes 拒绝且 store/capture 零变化；capture 失败→写拒无模型残留；错误 Unit 拒绝、3 次重连、stop 后端口释放可重绑定；4 客户端×10 写并发 40 事件全留痕；畸形帧只断该连接服务不倒；异常响应形状 code∈{1,2} |
| 设计判据 | TC-01 协议服务与设备状态可见（真实读回、部分失败）；TC-02 请求级写事件逐条留痕、allowed_writes 守卫；表 10-10 GW-SC-001-S01~S03、GW-SC-002-S01~S03（部分） |
| 处置 | **保留 + 修复 marker**（functional/reliability）；FC01~16 全矩阵、FC15/16 逐点非原子转发、同值重复写协议层两事件缺（G-2/G-7） |
| 证据状态 | **IMPLEMENTED**（协议真实证据；判据内子集） |

## 1.11 ads/test_ads_server_interop.py — 6 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/ads/test_ads_server_interop.py::*`（6） |
| 被测模块 | `src/industrial_gateway/infrastructure/adapters/inbound/ads/server.py`（DeviceAdsServer） |
| 当前 Scope/Objective | 【声明】module / 无（推断 functional） |
| 实际 Scope | **module**（真实 pyads Connection ↔ 真实 DeviceAdsServer，AMS/TCP 48898 loopback——真实收发） |
| Fixture | `env`（真实 server+VariableStore+WriteCapture） |
| Mock 对象 | 无（StubVariable 为 ResolvedVariable 形状鸭子描述符，配置输入非被测物） |
| 实际断言 | symbol/handle 读写（read_by_name/get_handle/VALBYHND）store 级精确值+capture 留痕；SumRead/SumWrite 批量；非法 symbol/尺寸不符/readonly 写→ADSError 且零变化零事件；capture 失败写拒；device notification 变化上送（两次 4.25/6.5）；read_device_info/state（RUN, 无设备错误）、4 并发会话、3 次重连、stop 释放端口重绑定后值保留 |
| 设计判据 | TC-01/TC-02 ADS 真实收发、授权、回调留痕；GW-SC-001/002 同源判据 |
| 处置 | **保留 + 修复 marker** |
| 证据状态 | **IMPLEMENTED** |

## 1.12 iec104/test_iec104_server_interop.py — 8 nodeid

| 字段 | 内容 |
|---|---|
| nodeid | `tests/industrial_gateway/iec104/test_iec104_server_interop.py::*`（8）；代表 `test_direct_command_ack_is_capture_not_physical_completion`、`test_select_before_execute_lifetime_and_stale_rejection` |
| 被测模块 | `src/industrial_gateway/infrastructure/adapters/inbound/iec104/server.py`（DeviceIEC104Server） |
| 当前 Scope/Objective | 【声明】module / 无（推断 functional） |
| 实际 Scope | **module**（真实 hat.drivers iec104 客户端 ↔ 真实 DeviceIEC104Server loopback——真实收发） |
| Fixture | `env`（真实 server+VariableStore+WriteCapture） |
| Mock 对象 | 无（仅 monkeypatch iec104_server.monotonic 测 SBO 过期——测试缝） |
| 实际断言 | GI 全点质量语义（未初始化 INVALID→有值有效、ACT_TERM 终止帧）；单点读值、未知 CA 负确认；store 变化 SPONTANEOUS 上送；直控 ACK=ACT_CONFIRMATION 仅代表受理+模型写+单条 capture，**无 ACT_TERM 不伪物理完成**（ACK≠APPLIED）；未授权/未知 IOA/类型不符→负确认静默且零副作用；SBO：SELECT 不写模型不 capture、执行值不一致拒、正确执行受理、5s 过期拒（monkeypatch 时钟）；双会话并发 GI、3 次重连、stop 释放重绑定；越界值降级 INVALID 且上报任务不死（后续合法值恢复，量化容差 1e-3） |
| 设计判据 | TC-02 ACK/ACCEPTED/APPLIED/UNKNOWN 三层不混淆（协议层 ACK≠APPLIED 实证）、请求级写事件留痕、授权拒绝零副作用；TC-01 质量语义 |
| 处置 | **保留 + 修复 marker** |
| 证据状态 | **IMPLEMENTED** |

## 1.13 protocol_helpers.py（非测试，36 行）

`free_port()`、`WriteCapture`（on_write 回调缝）、`StubVariable`（ResolvedVariable 形状鸭子描述符）。无 nodeid；WriteCapture/StubVariable 为共享测试缝，不构成被测物冒充。**无处置**。

---

# 二、Gateway 设计 §10.6 候选矩阵对照

## 2.1 表 10-9 候选测试文件（20 项）逐一核对

| 设计候选 | 设计 marker（module/functional|reliability + 场景） | 实现对应 | 状态 |
|---|---|---|---|
| test_variable_store.py | unit / functional / variable | `variables/test_variable_store.py`（21） | **有**（marker 不符：标 module、无 objective/场景） |
| test_variable_leases.py | unit / reliability / lease | `variables/test_variable_leases.py`（10） | **有**（marker 不符；缺"进程重启后租约不可复用"另列） |
| test_server_lifecycle.py | unit / reliability / lifecycle | `lifecycle/test_server_lifecycle.py`（9） | **有**（仅状态机层） |
| test_observability.py | unit / functional / metrics | `lifecycle/test_observability.py`（7） | **有**（零 marker） |
| test_forwarder.py | module / reliability / command | `variables/test_forwarder.py`（29） | **有** |
| test_grpc_gateways.py（网关 RPC、状态、分页） | module / functional / grpc | — | **无实现** |
| test_grpc_updates_and_claims.py（真实 grpc.aio 注入、租约、重复目标） | module / reliability / lease | — | **无实现**（DG 侧 `test_gateway_writer_token` 是 DG 客户端对脚本 G2，非网关 RPC 被测） |
| test_claims_reload_and_rpc_lifecycle.py | module / reliability / reload | — | **无实现** |
| test_config_snapshots.py（SQLite 配置、显式 Reload、端口变化重启裁决） | module / functional / config | — | **无实现**（仅 schema 准入 1.8） |
| 令牌与网络隔离专项 | module / reliability / authorization | `control/test_token_security_schema.py`（20） | **部分**（schema 层；无网络隔离/运行时鉴权） |
| test_observability_rpc.py | module / functional / metrics | — | **无实现** |
| test_command_outcomes.py（真实 Commander RPC 终态和业务拒绝） | module / reliability / command | `variables/test_forwarder.py`（受控 Commander 替身）+ `control/test_simulation_controller.py` | **部分**（终态分类齐；非真实 Commander 服务，按 §10.6.3 受控对端可接受） |
| test_modbus_matrix.py（FC01~16、FC15/16 跨点、请求级转发） | module / functional / modbus | `modbus/test_modbus_server_interop.py`+`test_modbus_codec.py`（16） | **部分**（FC03/05/06/15/16 子集实证；全矩阵与请求级→Commander 转发链缺） |
| test_claims_restart.py（进程重启后租约不可复用） | module / reliability / restart | — | **无实现** |
| test_config_churn.py（多轮配置热更与实例隔离） | module / reliability / reload | — | **无实现** |
| test_fifty_devices.py（50 设备 Server 与子进程生命周期） | module / performance / scale | — | **无实现** |
| test_modbus_framing.py（半包、分帧、溢出、错误 Unit） | module / functional / framing | `test_modbus_codec.py`+畸形帧/错误 Unit 用例 | **部分**（畸形帧断连、错误 Unit 有；半包/分帧/溢出缺） |
| test_process_lifecycle.py（进程启动停止及资源释放） | module / reliability / lifecycle | — | **无实现** |
| test_watchdog_recovery.py（故障恢复与显式 STOP 不复活） | module / reliability / watchdog | — | **无实现**（状态机层 STOP 不复活仅 1.3） |
| test_injection_load.py（10 Hz、500 点、5 Server 性能） | module / performance / injection | — | **无实现** |

汇总：20 项候选中 **5 有、6 部分、9 无实现**（无实现集中在 gRPC 面 4 项、生命周期/恢复 3 项、配置/规模/性能 2 项+重启租约）。

## 2.2 表 10-11 关键契约 12 项场景（设计追溯标识）对照

| 设计标识 | 必测情形 | 实现对应 nodeid | 状态 |
|---|---|---|---|
| test_gateway_update_when_stopped | Server STOP 下 gRPC 更新只读字段、重启读到新值、Commander 调用 0 | 无 | **MISSING** |
| test_gateway_update_command_no_forward | 更新 command 字段零 Commander 调用 | 无 | **MISSING** |
| test_gateway_single_device_binding | 多设备/重复 device_id Push 拒绝、绑定数=1 | 无 | **MISSING** |
| （非默认设备身份，设计标"待核验"） | 运行身份按 Service/Task/设备/点表校验 | 无 | **MISSING** |
| test_gateway_config_missing_identity | 配置引用缺失/非法→Reload 拒绝保持旧配置 | 无 | **MISSING** |
| test_gateway_server_restart_policy | START 自动恢复、STOP 不恢复、无重复监听 | `test_server_lifecycle.py::test_stop_desired_never_recovers / test_failure_then_recovery_with_released_resources`（状态机） | **PARTIAL**（无真实进程/监听证据） |
| test_gateway_repeat_same_value_write | 同值连续两写→两个写入事件 | `test_forwarder.py::test_accepted_same_value_twice_with_distinct_command_ids`（forwarder 层两事件）；协议层（客户端两次写同值）无 | **PARTIAL** |
| test_gateway_control_mapping_guard | 跨设备映射/无请求级写回调→配置拒绝 | `test_token_security_schema.py::test_disabled_control_rejects_active_mappings` + interop `test_capture_failure_rejects_write_without_model_change`（运行时拒） | **PARTIAL**（跨设备目标校验缺） |
| test_gateway_partial_update_results | 混合合法/非法逐项响应、不回滚 | `test_variable_store.py::test_update_many_reports_per_item_results_and_keeps_successes`、`test_variable_leases.py::test_claimed_point_missing_from_store_returns_item_level_not_found`（应用层） | **PARTIAL**（gRPC 层无） |
| test_gateway_no_torn_variable_read | 多寄存器变量更新与同时读无撕裂 | 无 | **MISSING** |
| test_gateway_requires_lease_for_unclaimed_target | 无 token 且目标未认领→按 Proto 契约拒绝、状态不改 | `test_variable_leases.py::test_claim_fences_unleased_writer_and_allows_owner`（应用层 LEASE_LOST，含未认领情形） | **PARTIAL**（Proto 端到端拒绝无） |
| test_gateway_requires_matching_lease_for_full_batch | 伪造/过期/未覆盖全批→全批拒零改变 | `test_variable_leases.py::test_batch_preflight_blocks_all_values_before_mutation` + 过期围栏用例（应用层） | **PARTIAL**（gRPC 端到端无） |

12 项：**MISSING 6、PARTIAL 6、IMPLEMENTED 0**（以设计要求的 Proto/gRPC 边界为准；应用层语义已扎实）。

## 2.3 TC-01~04 覆盖缺口（Gateway）

- **TC-01（协议服务与设备状态可见）**：协议真实读回/部分失败/类型边界/并发/重连 = 三协议 interop 实证（IMPLEMENTED）；租约拒绝/原子申领 = 1.2 应用层。**缺口**：ClaimTargets/UpdateVariables 真实 gRPC 全链（含 UpdateVariables 零 Commander 调用、变量读不撕裂、Server STOP 下更新、gRPC 旧 token 拒绝、逐点部分失败 RPC 语义）——无任何 nodeid 覆盖网关入站 RPC 行为（`src/industrial_gateway/infrastructure/adapters/inbound/grpc/{service,data_server,diagnostics}.py` 零测试触达）。
- **TC-02（现场工业指令安全转发）**：写事件留痕（interop capture）、至多一次/无新 ID 重发/终态三层（1.5/1.7）、ACK≠APPLIED（1.12）。**缺口**：协议写→写事件→Commander 提交的整链集成 nodeid；FC15/16 逐点非原子转发（modbus 仅证混合批整拒）；"同值重复写两次两事件"协议层。
- **TC-03（实例生命周期与配置）**：状态机层 STOP 不复活/恢复（1.3）、token schema 准入（1.8）。**缺口**：同 Hash UNCHANGED、无关 View 变化不重建 Server、任一设备失败 FAILED/RESTART_REQUIRED 整体不半更新、Reload 对旧 Lease 失效、旧事件不重发（reload 后）、真实进程启停/看门狗/重启后租约不可复用、配置 churn——全部无 nodeid。
- **TC-04（诊断监视指标）**：九指标纯逻辑（1.4）。**缺口**：Common 九项+IndustrialGatewayService 十项 RPC 行为（仅 DG 侧 proto 形状测试）、Watch 首帧/sequence/Gap/取消、无数据不伪 0 的 RPC 面、诊断零现场写——无 nodeid。

---

# 三、tests/data_generator/ 详细表（206 nodeid / 20 测试文件 + 1 conftest）

> 共性：models/ 11 文件 fixture 链来自 `tests/fixtures/physical_models/` YAML（测试专用拷贝），构造真实生产模型类（BESS/Grid/PPC/PV/Turbine/WeatherModel）；全目录零 unittest.mock、零 skip/xfail。除注明外无 Mock。

## 3.1 models/ — 138 nodeid

| nodeid（代表+数量） | 文件 | 被测模块 | 当前 marker（声明） | 实际 Scope | Fixture | Mock | 实际断言（一句） | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|---|---|---|---|
| `models/test_bess.py::*`（14） | test_bess.py | application/model/bess.py | module / 无 | unit（模型纯逻辑） | make_params、make_weather（真 Weather） | 无 | SOC 边界逐步∈[0.1,0.9]、OCV 单调/压降/损耗恒等式、逐步能量守恒、充放效率不对称、死区零功率、并网断开零出力、无功需能力门控、轨迹确定性、SOH 单调退化 | TC-01 储能 SOC/能量边界 | 保留+修 marker（functional） | IMPLEMENTED（能量守恒用生产 `_ocv` 算期望为自洽检验，建议独立期望值——问题 4 轻度） |
| `models/test_grid.py::*`（10） | test_grid.py | application/model/grid.py | module / 无 | unit | make_params | 无 | 外部/动态模式频率跟随与惯量阻尼、断连零出力+故障位、重连恢复、阻抗压降公式、S/Q/PF 恒等、非法参数拒 | TC-01 电网边界 | 保留+修 marker | IMPLEMENTED |
| `models/test_metrics.py::*`（7） | test_metrics.py | infrastructure/metrics.py（snapshot 真实） | module + performance + no_samples / performance | unit（纯函数） | 无（SimpleNamespace 假 Runtime） | FakeWriter + 假 Runtime（鸭子类型，OutputPort 替身） | 空窗不发分位序列不伪 0、nearest-rank 分位精确值、窗口剔旧、非法窗拒、scope 过滤+非法 scope 拒、截断标记有/无 | TC-04 无样本不填 0 | 保留；**补**假 Runtime 与真 Runtime 形状契约校验（问题 5 轻度：鸭子替身漂移无守卫） | PARTIAL（snapshot 真测；Runtime 契约未钉） |
| `models/test_ppc.py::*`（13） | test_ppc.py | application/model/ppc.py | module / 无 | unit | make_params | 无 | AGC 均分+爬坡、限幅+unserved、FFR 死区/符号/使能门、AVC 按容量比例+视在裕量限幅、电压增益跟踪、入参不被变异、参数校验拒绝 | TC-01 功率边界/PCS 控制 | 保留+修 marker | IMPLEMENTED |
| `models/test_pv.py::*`（12） | test_pv.py | application/model/pv.py | module / 无 | unit | make_params、make_weather | 无 | 零辐照零出力、STC 可用功率≈峰值+额定限幅、温升降额、降额零命令可用功率仍>0、DC 功率恒等、MPPT 收敛/定压模式、断连零出力、无功视在限幅、参数拒 | TC-01 光伏/NaN 越界 | 保留+修 marker | IMPLEMENTED |
| `models/test_random_distributions.py::*`（23） | test_random_distributions.py | application/model/random.py | module / 无 | unit | 无 | 无 | 常数/正态（可复现+拒采样）/伯努利极端/加权 choice/uniform_int/hold_steps 确定性与边界、规则契约拒绝（8 组异常路径） | TC-01 random/越界 | 保留+修 marker | IMPLEMENTED（8/13 函数纯异常路径） |
| `models/test_random_model.py::*`（11） | test_random_model.py | application/models.py（random_value/generate_values） | module + reliability + deterministic / reliability | unit | 无 | 无 | 同种子 4 元组确定、设备顺序无关、类型精确（int/bool）、边界内、非法参数拒 | TC-01 random、设备隔离 | 保留 | IMPLEMENTED（注意：与 test_random_distributions 为两套并行生产随机实现，非测试重复——问题 7 记录双轨风险） |
| `models/test_static_model.py::*`（11） | test_static_model.py | application/models.py（插值表/static_value） | module + safety + invalid_input / **无 objective**（safety 不属三目标） | unit | 无 | 无 | 表契约（函数/两行/严格递增/有限）、节点与线性插值精确、越界拒/clamp、依赖排序、环检测、整型结果约束 | TC-01 数值边界 | 保留+修 marker（补 functional） | IMPLEMENTED |
| `models/test_timestep_sensitivity.py::*`（10） | test_timestep_sensitivity.py | bess/pv/turbine dt 语义 | module / 无 | unit | make_params、make_weather | 无 | dt 减半 SOC 收敛<0.05pp、ΔE 线性、PV 热响应解析解 1e-6、风机转速细化稳定、非法 dt 拒绝**且状态字节不变** | TC-01 物理数值 | 保留+修 marker | IMPLEMENTED（证据强） |
| `models/test_turbine.py::*`（15） | test_turbine.py | application/model/turbine.py | module / 无 | unit | make_params、make_weather、make_weather_config（真 WeatherModel） | 无 | 三功率区（零风/额定点/切出锁存+顺桨速率）、能量平衡、超速保护、降额到零、断连、无功视在限幅、实例隔离、确定性、参数拒 | TC-01 风机三功率区 | 保留+修 marker | IMPLEMENTED |
| `models/test_weather_and_inputs.py::*`（12） | test_weather_and_inputs.py | application/model/weather.py + inputs.py | module / 无 | unit | make_weather_config | 无 | 湍流 0 钉均值、对数正态有限非负、种子确定/ID 分化、辐照昼夜、输入类型边界/越界拒、可写集 | TC-01 独立气象/越界 | 保留+修 marker | IMPLEMENTED |

conftest.py（models/）：8 fixture；**`device_tables`、`load_point_table`、`units_document` 三 fixture 全目录零引用（废弃）**→问题 8，处置：删除。

## 3.2 control/ — 14 nodeid

| nodeid | 文件 | 被测模块 | 当前 marker | 实际 Scope | Fixture | Mock | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|---|---|---|---|
| `control/test_gateway_writer_token.py::*`（3） | test_gateway_writer_token.py | infrastructure/adapters/outbound/gateway.py（GatewayWriter） | module + real_service / 无 | module（真 grpc.aio wire + 脚本 G2 servicer 契约替身） | monkeypatch token env | 脚本化 IndustrialGatewayServiceServicer（假 G2） | test1：认证后 validate→claim→send→release 全 SUCCESS 且恰一次 UpdateVariables（variable_id=D01.power）；test2：缺 token/非 loopback 拒 GeneratorError（白盒 `writer._rpc._stub`）；test3：裸 stub 带错 token→UNAUTHENTICATED | TC-01 Lease 后才写 Gateway | 保留 1/2（2 建议去白盒）；**修复 3**：无生产被测物（仅验替身鉴权+metadata 传输），改经 GatewayWriter 或删除（问题 4） | PARTIAL |
| `control/test_grpc_authorization.py::*`（11 参数） | test_grpc_authorization.py | infrastructure/adapters/inbound/grpc_auth.py（GeneratorAuthorization 拦截器，真实） | module + real_service / 无 | module（真 wire + 回显 handler；被测拦截器真实） | 无 | _echo 回显 handler（非被测物） | 11 组 RPC-scope 矩阵：缺 token→UNAUTHENTICATED、scope 不符/退役方法→PERMISSION_DENIED、合法放行至 handler | TC-03/TC-04 鉴权 fail-closed；Common 九项/专用九项的授权面 | 保留+修 marker（补 reliability/functional） | IMPLEMENTED |

## 3.3 replay/ — 19 nodeid

| nodeid | 文件 | 被测模块 | 当前 marker | 实际 Scope | Fixture | Mock | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|---|---|---|---|
| `replay/test_history_reader.py::*`（11） | test_history_reader.py | infrastructure/adapters/outbound/csv_history.py（iter_records，真 CSV+SQLite 索引） | module + reliability + invalid_records | module（真实文件 I/O） | tmp_path | 无 | demo 3 条顺序、路径越界拒、表头/多列/非 UTC/坏值/空字段/重复 id 拒、字节上限、临时索引不残留、取消等待索引线程后可完整重读 | TC-02 坏记录/异常阻断明确报告 | 保留；**修复** test10 残留断言（glob 空真+全局 /tmp 状态，问题 4） | PARTIAL |
| `replay/test_replay_schedule.py::*`（8） | test_replay_schedule.py | application/replay.py + csv_history | module + reliability + time_order | module | tmp_path | 无 | 倍率换算墙钟、非正 speed 拒、**同时间戳按源行稳定序**、半开窗口、分页总序、重复 id 拒、非法窗拒、容量边界 | TC-02 相同时间戳稳定顺序、倍率 | 保留；**补充**"相同值不合并事件""来源/回放时标不互充""CSV 非单调时间""空源"（见 TC-02 缺口）；`test_repeated_samples_allowed_but_record_id_unique` 名实半符（问题 4） | PARTIAL |

## 3.4 scenarios/ — 35 nodeid

| nodeid | 文件 | 被测模块 | 当前 marker | 实际 Scope | Fixture | Mock | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|---|---|---|---|
| `scenarios/test_batch_contract.py::*`（16） | test_batch_contract.py | domain/model.py（DataBatch/validate_scalar） | module + reliability + invalid_data | unit | 无 | 无 | 空批拒、单源 id、目标值身份、标量 6 类型接受（**隐式断言**）+bool 不冒充 int+NaN/Inf 拒+整型/浮点溢出拒+min/max 边界+未知类型拒 | TC-01 NaN/Inf/越界 | 保留；**修复** test_accepted_scalars 补显式断言（问题 4） | IMPLEMENTED |
| `scenarios/test_input_bounds.py::*`（4） | test_input_bounds.py | application/model/inputs.py | module（单对象写法）/ 无 | unit | 无 | 无 | 电网输入 0.0 拒、1.0/50.0 受 | TC-01 越界拒绝 | 保留+修 marker | IMPLEMENTED |
| `scenarios/test_output_backpressure.py::*`（4） | test_output_backpressure.py | infrastructure/adapters/outbound/gateway.py（GatewayWriter 真实） | module + performance + overload + mock_service / performance | module（真 wire + 故障注入 G2 替身，替身内复用**生产 VariableLeases** 做租约权威） | autouse token env | FaultGatewayService（脚本 G2，诚实标 mock_service） | 超时→全批 UNKNOWN+RPC_TIMEOUT+隔离后 TARGET_QUARANTINED 不盲发、清晰拒绝 FAILED 不隔离、per-item 成败分类+缺 ACK INVALID_ACK、全局 inflight 饱和 BACKPRESSURE_TIMEOUT 有界 | TC-01 UNKNOWN 不盲重发、Gateway ACK 语义 | 保留（objective=performance 与内容偏功能语义，轻度记录不裁定） | PARTIAL（成功路径文件自述归 integration/system） |
| `scenarios/test_proto_descriptor.py::*`（10） | test_proto_descriptor.py | src/contracts 生成物（proto 形状冻结） | module + reliability + **module（重复）** / reliability | unit | 无 | 无 | DG 9 方法/字段编号全集、Common 9 方法+Watch 流标志、IG 10 方法、lease_token 字段、ClaimTargets 形状、枚举冻结、oneof（超集断言） | TC-04"九项+十项"RPC 形状；表 10-6.2 十九项 RPC 一致性 | 保留+**修复**：重复 module marker、docstring 陈旧（CommonService 6→9）、ScalarValue 超集断言改全等或注明半冻结（问题 2/9 轻度） | PARTIAL（形状非行为） |
| `scenarios/test_pure_generator_settings.py::*`（1） | test_pure_generator_settings.py | application/runtime_config.py + settings.py | module + functional / functional | unit | 无 | domain=object() 哨兵（身份透传） | settings 从 plan 派生、shared 同一性、revision=hash、无配置传输 | TC-03 配置派生 | 保留 | IMPLEMENTED |

---

# 四、DG 设计 TC-01~04 覆盖缺口

- **TC-01（持续生成发布）**：模型数值/物理边界（SOC/能量/功率/动能）、设备隔离、确定性、random+physical、NaN/Inf/越界、Lease 后写（契约边界）、UNKNOWN 不盲重发 = 覆盖良好。**缺口**：30/100/300 台规模工况（无）；"Gateway ACK 不代替下游真实消费"显式判定（无）；风机三功率区为行为覆盖但非显式三区参数化矩阵（轻）。
- **TC-02（历史回放）**：同时间戳稳定序、倍率、坏记录/重复 id/越界拒绝 = 有。**缺口**：CSV 非单调时间（无）、空源（无）、来源时标与回放时标不互充（无）、"不因相同值合并事件"（test_repeated_samples 名实半符，实际未断言）。
- **TC-03（配置/任务/生命周期）**：**几乎整体缺失**——同 Hash 不重建、非法候选不动模型、RESTART_REQUIRED、积分态中变更、租约失效（Reload 后）、STOP 不复活均无 nodeid；Start/StopGeneration 仅测到 RPC 鉴权层，无生命周期行为测试。最大单块缺口。
- **TC-04（诊断监视）**：无样本不填 0（test_metrics）+ proto 形状 = 有。**缺口**：Watch service.status 首帧/变化/Gap/取消、慢客户端、错误 Filter、权限撤销、诊断/指标不触发模型更新或 Gateway 写（零副作用）均无。

---

# 五、必查问题类别台账

| # | 类别 | 发现（可定位） |
|---|---|---|
| 1 | 归属错误 | ① `tests/data_generator/control/test_gateway_writer_token.py::test_gateway_rejects_wrong_token_even_on_loopback` 无生产被测物（裸 stub 验替身鉴权）——应属被测物测试或删除；② 设计候选 test_grpc_updates_and_claims/test_command_outcomes 职责散落（DG control 内测 G2 客户端、gateway 侧无 RPC 测试）；③ 主体归属正确（模块测试均在各自 tests/<module>/，无跨模块目录错放）。整体轻。 |
| 2 | 违反冻结设计 | 无硬违反。记录：§10.6.1（src/industrial_gateway/t/）与 §10.1（tests/industrial_gateway/）设计自相冲突，当前树从 §10.1（记录不裁定）；§10.6.4 命令指向不存在的 `src/industrial_gateway/t`。`test_proto_descriptor.py` docstring 陈旧（"CommonService 6" vs 实测 9）+ScalarValue 超集断言半冻结。 |
| 3 | 未覆盖 TC/SC | **Gateway**：TC-01 入站 gRPC（ClaimTargets/UpdateVariables 全链、零 Commander 调用、不撕裂读、STOP 下更新）全缺；TC-02 协议→事件→Commander 整链、FC15/16 逐点非原子缺；TC-03 Hash/View/RESTART_REQUIRED/Reload 租约失效/配置 churn/真实进程生命周期/看门狗全缺；TC-04 RPC 行为/Watch/诊断零写全缺。表 10-9 候选 20 项=5 有/6 部分/9 无；表 10-11 12 场景=6 MISSING/6 PARTIAL。**DG**：TC-03 整块缺（同 Hash 不重建、非法候选不动模型、RESTART_REQUIRED、积分态变更、STOP 不复活）；TC-02 缺非单调 CSV/空源/时标不互充/同值不合并；TC-04 缺 Watch 行为与诊断零副作用；TC-01 缺 30/100/300 台规模。 |
| 4 | 断言不足 | ① `test_batch_contract.py::test_accepted_scalars` 无显式断言（不抛即过）；② `test_history_reader.py::test_temporary_index_does_not_survive_completion` 残留检查 glob 空真+全局 /tmp 状态；③ `test_bess.py::test_energy_bookkeeping_per_step_conservation` 期望值经生产 `_ocv` 计算（自洽检验，错 OCV 曲线测不出）；④ `test_replay_schedule.py::test_repeated_samples_allowed_but_record_id_unique` 名实半符（"相同值不合并事件"未断言）；⑤ `test_gateway_writer_token.py` test3 无被测物断言；⑥ `test_proto_descriptor.py::test_scalar_value_is_oneof_named_kind` 超集断言（增字段不红）。 |
| 5 | Mock 冒充真实确认 | **无硬违规**。三协议 interop 真实收发、租约/围栏真实逻辑、gRPC 均真 wire；FakeCommanderService/ScriptedGeneratorService/脚本 G2/FaultGatewayService 均为设计允许的上下游契约替身（§10.1、§10.6.3 受控 Commander 对端），且 test_output_backpressure 诚实标 mock_service。**注意点（轻）**：test_forwarder/test_generator_rpc_client/test_gateway_writer_token 标 `real_service` 而对端为脚本替身（wire 真实、业务对端假）——建议 marker 注明"真实 wire+契约替身"以免验收误读；test_metrics 的 SimpleNamespace 假 Runtime 无契约守卫。 |
| 6 | 无执行证据计入验收 | 本次为静态审查，**未执行测试**；仓库内亦无 §10.6.2 要求的"TC→nodeid→执行状态"映射台账。本清单只是实现符合性记录，**不得计入 PASS**；正式验收须独立执行并填报 PASS/FAIL/BLOCKED/NOT_RUN。 |
| 7 | 同 TC 重复计数 | ① modbus/ads/iec104 三份 interop 场景同构（连接/读写/授权/并发/重连）——设计允许按协议参数化，验收勿按三文件重复扩大 TC 分母；② test_random_distributions 与 test_random_model 测两套并行生产随机实现（application/models.py vs application/model/random.py）——非测试重复，但记双轨生产实现风险，验收勿二重复计 TC-01"random"工况；③ test_timestep_sensitivity 5/6 互补不重复。 |
| 8 | 废弃测试/fixture | `tests/data_generator/models/conftest.py`：`device_tables`、`load_point_table`、`units_document` 三 fixture 零引用（删除）；无废弃测试、无 skip/xfail 掩盖。 |
| 9 | marker 不一致 | **大面积**。Gateway 12 测试文件：11 个无 objective（conftest 推断 functional，致 lease/lifecycle/forwarder 等 reliability 语义被归 functional）、`test_observability.py` 零声明 marker；8 个纯 unit 文件声明/生效为 module（设计表 10-9 要求 unit：variable_store/variable_leases/server_lifecycle/observability/codec/token_schema/simulation_controller）；设计要求的场景 marker（variable/lease/lifecycle/metrics/command/grpc/…）全部缺失。DG 20 文件：3 个缺 objective（test_gateway_writer_token、test_grpc_authorization、test_input_bounds——靠推断 functional）、`test_static_model.py` 用 safety 无三目标之一、`test_proto_descriptor.py` 重复声明 module 两次、`test_input_bounds.py` 单对象写法与他文件不一致、`test_output_backpressure.py` objective=performance 与内容（背压语义）偏功能（记录不裁定）。运行时 conftest 保证恰一 Scope 一 Objective，但推断结果与设计意图系统性错位。 |
| 10 | CI 选择（仅记录） | `scripts/ci_gate.py` 的 integration-gateway/integration-generator 范围含 `tests/cross_module/acquisition_delivery`（**当前为空目录**）；performance/soak 门禁按 `-m performance/reliability` 全 tests 扫描（散在行为目录的 test_output_backpressure 等可被选中）；设计 §10.6.4 的 `pytest src/industrial_gateway/t` 命令在 CI 未使用（路径不存在）；ci-static 仅 collect。 |

---

# 六、处置与证据总览

| 处置 | Gateway | DG | 合计（按记录单元） |
|---|---|---|---|
| 保留（内容不动，仅修 marker 即可） | 1.1、1.4、1.9~1.12 等 7 | models 11 + scenarios 3 + replay 1 + control 1 | 23 |
| 修复（断言/marker/局部整改） | 1.2、1.3、1.5~1.8 | test_gateway_writer_token（test3）、test_batch_contract、test_history_reader、test_replay_schedule、test_proto_descriptor | 10 |
| 迁移 | 0（模块测试归属 tests/industrial_gateway 与 §10.1 一致；与 §10.6.1 的冲突记录不裁定） | 0 | 0 |
| 补充（新测试） | gRPC 面 4 文件（grpc_gateways/grpc_updates_and_claims/observability_rpc/claims_reload）、config_snapshots/config_churn、claims_restart、process_lifecycle、watchdog_recovery、fifty_devices、injection_load、modbus_framing 半包/溢出、modbus_matrix 全矩阵、Watch/诊断零写、12 契约场景 6 个 MISSING | TC-03 生命周期套件、TC-02 四缺口、TC-04 Watch/零副作用、30/100/300 台规模 | 15+ 文件级缺口 |
| 删除 | 0（test_gateway_rejects_wrong_token 优先修复） | models/conftest.py 3 个死 fixture | 3 |

证据状态分布（32 个测试文件记录单元）：IMPLEMENTED 13、PARTIAL 15、MISSING 4（均指设计判据落位程度；本审查本身不构成执行证据——问题 6）。
