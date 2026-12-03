# R3 修复清单：陈旧失败节点（≈258）与 MISSING TC（20）

约束（全程适用）：**不通过 skip/xfail 掩盖、不删除断言、不恢复已退役生产 API**（SharedConfigPaths/SharedDocumentLoader/build_shared_snapshot、RuntimeSettings、load_storage_config、根 configs/ YAML 发行树均已在 6b04ce24c/c8419d17d 按统一配置设计退役）。断言语义迁移前后逐条对账，nodeid/参数化实例不减。

## A. 陈旧失败节点簇（收集正常、执行红；main 基线既有）

### A1. WideSchema 语义身份漂移（≈130 节点 / 17 文件 / ~30 调用点）
- 根因：`WideSchema.build` 现行签名仅 `point_table_id/data_level/points/max_row_bytes`，且 `point_table_id` 必须 `pt_[0-9a-f]{64}` 内容哈希身份（`_SEMANTIC_ID`）；测试仍传 `point_table_version=` 与旧可读 ID（如 `point_table_wtg`）。
- 修复口径：删 `point_table_version` 实参；测试 ID 改为语义哈希——推荐用 `point_table_identity(pb.RuntimePointTable)` 从真实 proto 计算（与 SemanticBinding 同源），或固定 64hex 测试常量并声明其为合成身份。注意 `_name()` 列名含 ID 摘要，若断言引用列名需同步（当前多数断言只用 `point_id`/`fingerprint`，耦合面小）。
- 文件清单：tests/storage_service/unit/ 下 test_wide_ddl、test_wide_schema、test_wide_aggregate、test_wide_ingestion、test_wide_row、test_wide_query、test_wide_query_service、test_wide_export、test_wide_quality_filter、test_wide_missing_table、test_wide_active_query_metrics、test_wide_stmt2、test_wide_rpc_handler、test_wide_rpc_physical_bounds、test_replay_visibility、test_d5_explicit_quality_aggregate、test_sink_wire_contract（+ integration 两文件已于 R2 迁移）。

### A2. SampleBatch 身份哈希漂移（45 红 / 4 假绿）
- 根因：`tests/src/unit/test_contracts/test_sample_batch.py` 夹具用 `point_table_wtg_sim_v1.0.0`/`device_sim_v1.0.0` 旧格式 ID，生产 `src/contracts/sample_batch.py` 已强制 `pt_/dev_[0-9a-f]{64}`。
- 修复口径：`_batch()` 夹具改合成哈希 ID；`test_batch_identity_fields_use_subject_validation`×4 假绿实例改为对身份校验的真实断言（不能因构造即通过而绿）。

### A3. 物理模型/配置树夹具源删除（85 红 = 83 + 2）
- 根因：`tests/src/unit/test_physical_models/conftest.py` 依赖 `deploy/config_roots/sim-a`、`tests/commander/component/test_persistence_service_health.py` 依赖根 `configs/` 树，均已在 6b04ce24c/c8419d17d 删除（copytree FileNotFoundError）。
- 修复口径：夹具数据改为测试内嵌构造或 `tests/fixtures/` 资产（保持与退役样例逐值等价的输入/期望）；不恢复退役配置树、不删用例。

### A4. Metadata SemanticBinding 契约迁移（2 文件）
- 根因：`MetadataStore.register_semantic_pins(point_table_versions=...)` 退役，现行 `register_semantic_binding(SemanticBinding(device=pb.RuntimeDevice, point_table=pb.RuntimePointTable, …))`，身份由 `device_config_identity/point_table_identity` 计算。
- 文件：tests/storage_service/integration/test_backend_multitable_real.py、test_missing_wide_table_real.py（R2 已修收集；运行期 AttributeError）。
- 修复口径：构造 pb.RuntimeDevice/RuntimePointTable → 计算身份 → WideSchema 用同一 `point_table_id` → 注册 SemanticBinding；指纹冲突类用例改为"注册绑定 vs 到达 schema 指纹不一致"的现行语义。

## B. MISSING TC（20，按 v1_40 9.3 冻结目录落点）

| TC | 落点目录 | 要点 |
|---|---|---|
| CLI-TC-001-01 | tests/cli/configuration | 配置 CRUD/CAS 命令面（范围外 tests/current_configuration 有服务端近似，不可顶替） |
| CLI-TC-003-01 | tests/cli/deployment 或 lifecycle | Reload 四类返回语义命令面 |
| CLI-TC-004-01 | tests/cli/diagnostics | 断依赖 status/info 行为；**先裁定 diagnose 子命令存废**（R3 设计复测项） |
| CLI-TC-008-01 | tests/cli/lifecycle | Configuration 不可达→失败退出且无副作用（注意 R2 发现 deploy 测试绕过 _configuration_ready 的口子） |
| COL-TC-011-01 | tests/collector/performance | 真实传输 30×500×10Hz 吞吐/资源能力测量（MEASURED） |
| CORE-TC-007-01 | tests/core/lifecycle | SERVICE_ID/CONFIGURATION_ENDPOINT 缺失/格式错误拒启 |
| CFG-TC-003-01 | tests/configuration_service/runtime_config | GetServiceRuntimeConfig 正向组装/同 revision 同 hash |
| CTR-TC-003-01 | tests/contracts 或 cross_module | Common 状态查询行为（READY≠Running） |
| CTR-TC-004-01 | tests/contracts/compatibility_constraints | config_hash 稳定重算（与 CFG-TC-003 可一测多 TC） |
| CTR-TC-009-01 | tests/contracts 或 configuration_service/security | 管理员 Bearer 权限行为（R3 设计已要求管理读/导出鉴权，测试须覆盖读+写+导出） |
| DG-TC-008-01 | tests/data_generator/models 或 scenarios | 场景切换积分态不重置 |
| DG-TC-009-01 | tests/data_generator/lifecycle | 冷启动/Reload 四态 |
| SNK-TC-002-01 | tests/e2e/three_exit 或 cross_module | G1 写入+独立客户端读回（独立观测原则） |
| SNK-TC-003-01 | tests/sink_service/redis 或 e2e | Redis 键/值/TTL/质量 |
| STO-TC-009-01 | tests/storage_service/lifecycle | RESTART_REQUIRED/ReloadConfig |
| DEP-TC-007-01 | tests/e2e/deployment | DCEMS/Vendor 许可边界（无许可时 BLOCKED 语义本身可测） |
| XMOD-TC-001-01 | tests/cross_module/acquisition_delivery | G2→Collector→NATS→Sink 整链（现有 test_batch_nats_real_link 仅发布段） |
| XMOD-TC-002-01 | tests/cross_module/configuration_runtime | Configuration 提交→业务显式 Reload 整链 |
| XMOD-TC-003-01 | tests/cross_module/storage_pipeline | Sink→Kafka→Storage→TDengine 整链 |
| XMOD-TC-004-01 | tests/cross_module/control_execution | G1→Commander→G2→DG 整链 |

### A5. （R3 新发现，已修复）裸 timeout 专题 marker 与 pytest-timeout 冲突
- 根因：DG 专题 marker `timeout`（超时语义）被 pytest-timeout 同名 marker 独占；裸 `pytest.mark.timeout`（无参）导致 pytest-timeout INTERNALERROR，凡带此标者无法执行（commander 自动打标 8 测 + st_26/st_47 显式 2 文件）。
- **R3 已修**（测试侧小修）：`tests/commander/conftest.py` 自动打标与两个 st 文件改为 `pytest.mark.timeout(None)`（保留 -m timeout 选择、不施加时限）。commander 195+st 36 全绿。
- 长期建议（设计侧）：专题 marker 词表避开插件保留名（如改 `timeout_semantics`），与 DG 表 13-1 同步。

## C. 生产侧遗留（非测试）

1. `src/core/application/watchdog.py` `configure()` 新行长行格式漂移（faffd8d3c 引入，ruff format 不达标；建议折行，机械 1 行）。
2. `src/cli/main.py` I001 导入块排序（既有基线 UNRELATED）+ 2 处 mypy ValueType（既有基线族，旧行号 185/191 实证非本次新增）。

## D. 实施顺序建议

A3（夹具源，独立）→ A2（SampleBatch）→ A1（WideSchema，最大簇）→ A4（SemanticBinding，与 A1 共享身份构造工具，建议抽出 tests/support/semantic_identity 工具）→ B 中 XMOD 四目录与 CFG/CTR-003/004/009（与 R3 设计裁定联动）→ 其余 MISSING。每步迁移前后对账 nodeid/参数化/断言并重跑 collect 对比（基线 2075 @ b298c2f25+R3 测试侧）。
