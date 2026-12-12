# wind-hub P2 测试体系重构与设计符合性独立验收报告

- 任务：全面审查并整改 wind-hub 测试代码、Fixture、pytest 分类、CI 门禁及设计追溯体系，实现模块独立验收与跨模块/E2E 验收的彻底解耦。
- 执行者：Claude（独立验收视角）；本报告供 ChatGPT 与后续整改使用。
- 报告日期：2026-12-09。

---

## 1. Git 基线与提交

```ini
START_HEAD = 0ef4629b332d45923d02fdbcb866f9d41afed677   # = origin/feat/frozen-design-implementation-20261207，起始时工作树干净
FINAL_HEAD = e7e3a3b7a   # 本报告入库提交（docs(audit)）为其直接后继；推送后以 origin/feat/... tip 为准
BRANCH     = feat/frozen-design-implementation-20261207
```

远端 HEAD 与本地一致（`git fetch` 后无前进，无他人提交被覆盖）。本轮未创建 PR、未合并 main、未另建分支。

### 1.1 本轮提交（逻辑分组）

| 提交 | 内容 |
|---|---|
| `8e4a3a032` | test(layering): cross_module 证据按实际责任重新归属（13 文件迁移+marker 归位+TC 台账修正） |
| `911e33d93` | fix(ci): conftest 推断 marker 先于 `-m` 去选；ci_scope/ci_gate 选择器修复+A/B 双门禁+选择器测试+workflow |
| `b2c9ecdf5` | fix(test): 修复陈旧/恒真/过度声称测试（CLI/编码基准/TD08/EM/core/sink 共 10 处） |
| `ef21e2e97` | test(classification): 按审查结论批量修正 scope/objective/authenticity marker |
| `5bae16ee1` | fix(test): 恢复 marker 插入误拆的 `async def _started`（自查发现） |
| `89ccc231d` | fix(ci): module 门禁单部分执行只裁决自身 |
| `e87f3ed52` | docs(audit): 归档逐 nodeid 清单与逐文件审查表 |
| `e7e3a3b7a` | test(ci): 台账收尾（闭合缺口条目移除）+门禁测试格式 |
| 本报告提交 | docs(audit): 本报告（FINAL_HEAD 的直接后继） |

## 2. 设计 Blob SHA 核对（设计零修改）

本轮**未修改任何设计文档**。起始与最终 HEAD 的设计 Blob SHA 逐一核对一致：

| 设计文档 | Blob SHA |
|---|---|
| 软件设计模板_v1_19.md | `2dbba3767209a332a2495799bd97484c3a503fe8` |
| wind-hub_总体逻辑架构设计_v2_7.md | `29663d0516b5d87700435a804a09f12ee948c48b` |
| wind-hub_跨模块测试设计_v2_20.md | `a7c79c5eb7c4394cdc3d33a9d39363872505a2a8` |
| Configuration_Service_软件设计_v2_20.md | `fcf1bf57f4fae8c3149c73f28455f1017d887fc4` |
| Core_软件设计_v2_19.md | `8a6b31e7f4db56caa6d15dada23254e40922e5fc` |
| Common_接口设计_v1_8.md | `e4337fb0ca30165eae552ef9d417536a9bb6dfe8` |
| Collector_软件设计_v2_27.md | `d717474e046a45be8b7b2c2820059f3b0c8c8689` |
| Commander_软件设计_v2_26.md | `cf916fc47e84c7533979848ed235f9b58b1bcdd2` |
| Sink_Service_软件设计_v2_29.md | `b6191f073128db4121f81fa25e614976350f6140` |
| Storage_Service_软件设计_v2_18.md | `84201c86fbc8dcb5f067b91a2b0f45854650d2de` |
| industrial_gateway_软件设计_v2_27.md | `b4222423994c07899891f1a292e7ae01c9f05eda` |
| Data_Generator_软件设计_v2_26.md | `f9a80cfd29823ae7edd748497129b6b7be001143` |
| EnergyManager_软件设计_v2_23.md | `499d58f9653dc16b9e652dc6adc9917c0bf03370` |
| CLI_软件设计_v2_26.md | `b80b131dbd2b74479612a109e083c9def953af56` |

## 3. 全量 pytest nodeid 与 Scope 分布

- 起始收集：**2492** nodeid；整改后收集：**2549** nodeid（+12 CI 门禁自身测试、+44 模块 TC 台账测试、+1 拆分出的线契约性能基准；nodeid 无因迁移丢失，`test_tc_nodeid_ledger` 全绿证明 entrypoint 无漂移）。
- 每个可收集实例恰有一个 Scope 与一个 Objective：conftest 收集期强制（冲突抛 `UsageError`），实测 0 违例（含参数化实例）。

| Scope | 起始 | 整改后 | 说明 |
|---|---:|---:|---|
| unit | 294 | 533 | 纯逻辑/类/状态机用例按真实责任重标 |
| module | 2061 | 1961 | 单模块业务（含契约替身） |
| cross_module | 88 | 6 | 仅保留真实跨模块协作（XMOD-TC-002 ×2 + §8.3 构造反例 ×4） |
| e2e | 49 | 49 | 完整实链，不变 |

| Objective | 起始 | 整改后 |
|---|---:|---:|
| functional | 2081 | 2108 |
| performance | 79 | 71 |
| reliability | 332 | 370 |

组合分布（整改后）：unit/functional 423、unit/reliability 110、module/functional 1655、module/performance 68、module/reliability 238、cross_module/functional 6、e2e/functional 24、e2e/performance 3、e2e/reliability 22。

全量逐 nodeid 机械清单（nodeid/文件/目录/scope/objective/辅助 marker/fixtures）与逐文件 14 字段人工审查表已归档为审计附件 `docs/audit/test_layering_inventory_20261209/`：`inventory_start_2492.tsv`（起始态）、`inventory_final_2549.tsv`（整改态）及七份模块审查表（core/sink/storage/collector_commander/gateway_dg/em_cli/contracts_config，覆盖全部测试文件的被测模块、Fixture、Mock 对象、实际断言、设计判据、处置与证据状态）。

## 4. 模块 TC 覆盖率与追溯（UR → UC → SC → TC → nodeid → 证据）

两层机器可核查台账已建立并全绿：

1. `tests/scripts/ci/test_module_tc_ledger.py`（新增，44 测试）：11 个模块共 **54 个正式 TC** 全集登记（CFG-TC-01~04、CORE-TC-01~04、COL-TC-01~04、CMD-TC-01~04、SINK-TC-01~04、STO-TC-001-01~011-01、GW-TC-01~04、DG-TC-01~04、EM-TC-01~05、CLI-TC-01~07、COMMON-TC-01~03）；**46 个 TC 挂 190 个代表 nodeid**（每 TC 1~6 个，逐一对照真实收集名单核验）；**89 条缺口**登记（全缺 TC 用纯 ID、部分覆盖用 `TC/工况子集` 标识）；每模块另有文件级覆盖矩阵 `MODULE_TC_FILES`。
2. `tests/scripts/ci/test_tc_nodeid_ledger.py`（修正）：系统域 XMOD/E2E/S/R/COUNTER TC 的 entrypoint 存在性门禁；**XMOD-TC-001-01/003-01/004-01 移除冒认并登记 `DESIGN_TC_GAPS`**（缺口 TC 不得被模块证据重新冒名认领，有专门守卫测试）。

### 4.1 逐模块 TC 覆盖结论

| 模块 | 正式 TC | 有代表证据 | 全缺 TC | 主要缺口（详见台账 MODULE_TC_GAPS） |
|---|---:|---:|---|---|
| configuration_service | 4 | 4 | — | GetViewSchema 零调用；hostname/DNS 拒绝；request_id 重放幂等；UR03-E01 写锁并发 |
| core | 4（+60 ST） | 4 | — | ST-03/04/05（语义身份确定性/并发读/config_hash 拒绝）、ST-27、ST-52、ST-57、非功能三项 |
| collector | 4 | 4 | — | 真实协议对账/真配置冷启动/SIGTERM drain/UR 多数 E01/E02；TC-03 gRPC 出口面 |
| commander | 4 | 3 | **CMD-TC-04** | TC-03 查询面（分页/GetCommandResult/Watch/零写证明）基本缺；TC-04 Reload 四态零测试 |
| sink_service | 4 | 3 | **SINK-TC-04** | 真实 JetStream Durable→Kafka ACK 整链、DLQ 持久化、UR07-E01/E02、RE-11 负载 |
| storage_service | 11 | 11 | — | 真实 Kafka→Ingestion→TDengine 组合链、TC-006 备份恢复、TC-007/011 性能、TC-008 多 Farm |
| industrial_gateway | 4 | 4 | — | 入站 gRPC 面（ClaimTargets/UpdateVariables/Watch）零测试；表 10-11 十二关键契约 6 缺 6 部分 |
| data_generator | 4 | 4 | — | TC-03 配置/任务/生命周期整块；TC-02 CSV 非单调/时标语义 |
| energy_manager | 5 | 4 | **EM-TC-04** | PI/PID 控制律、P/Q 联合可行、3kW 残差算例与 §8.8.3 期望不符、UNKNOWN request_id |
| cli | 7 | 2 | **CLI-TC-03~07** | RPC 发现/代理 call/Common 九项/网络探测/Watch 流五个 TC 全缺 |
| contracts | 3 | 3 | — | Watch 运行时行为（Gap/慢消费/撤销）在契约域仅消息面 |

（每个正式 TC 的判定口径：设计第 10 章 UC/SC/异常分母逐项对照；"有代表证据"指存在真实支撑核心判据的 nodeid，不等于该 TC 全部工况闭合——部分覆盖工况在 GAPS 逐条登记。）

### 4.2 系统域 TC 状态

| TC | 状态 | 说明 |
|---|---|---|
| XMOD-TC-002-01 | IMPLEMENTED | 真实 Configuration servicer + 真实 collector_plan/RuntimeReloadManager（2 例通过） |
| XMOD-TC-001-01 | **MISSING** | DG→G2→Collector→NATS→Sink 真实链路用例缺；原候选实为 Collector→NATS 模块证据 |
| XMOD-TC-003-01 | **MISSING** | Sink→Kafka→Storage→TDengine 真实链路用例缺；原候选为 Storage+桩 ingestion |
| XMOD-TC-004-01 | **MISSING** | G1→Commander→G2→DG 真实链路用例缺；原候选为 Commander+脚本网关 |
| E2E-TC-001~005 系列 | entrypoint 齐 | 47/49 实栈项 BLOCKED（见 §11）；E2E-COMMON-02/06 由进程内实链用例承载并通过 |
| COUNTER-*（§8.3） | IMPLEMENTED | 4 例构造反例通过（Core 语义门+Modbus 编解码+Sink 入口+独立对账） |

## 5. 测试迁移、删除、新增、修复清单

### 5.1 迁移（13 文件，`git mv` 保留历史）

| 原路径 | 新路径 | 理由 |
|---|---|---|
| tests/cross_module/acquisition_delivery/test_batch_nats_real_link.py | tests/collector/publishing/ | 仅 Collector+真实 NATS（模块 Adapter 证据） |
| tests/cross_module/acquisition_delivery/test_metrics_nats_real_link.py | tests/collector/publishing/ | 同上（指标发布） |
| tests/cross_module/acquisition_delivery/test_batch_pipeline_load.py | tests/collector/publishing/ | Collector 管线负载+Fake NATS（mock_service 显式化） |
| tests/cross_module/common_rpc/test_six_module_common_rpc.py | tests/contracts/ | 公共契约矩阵：逐模块真实 gRPC 九项契约符合性，非模块间协作 |
| tests/cross_module/configuration_runtime/test_collector_hot_reload_real_protocol.py | tests/collector/configuration/ | Collector+真实 Modbus 对端（COL-TC-02 证据） |
| tests/cross_module/configuration_runtime/test_st_20_55_56_ads_update.py | tests/core/protocol/ads/ | Core ST 参数化工况 |
| tests/cross_module/configuration_runtime/test_st_26_53_54_point_table_update.py | tests/core/protocol/modbus/ | Core ST（S-2 entrypoint 同步更新） |
| tests/cross_module/configuration_runtime/test_st_40_modbus_param_change.py | tests/core/protocol/modbus/ | Core ST |
| tests/cross_module/configuration_runtime/test_st_45_iec104_listener.py | tests/core/protocol/iec104/ | Core ST |
| tests/cross_module/configuration_runtime/test_st_47_iec104_interrogation.py | tests/core/protocol/iec104/ | Core ST |
| tests/cross_module/configuration_runtime/test_st_30_observability_assembly.py | tests/core/lifecycle/ | Core ST-30（横切观测装配） |
| tests/storage_service/ingestion/test_sink_wire_contract.py | tests/contracts/ | Sink↔Storage 冻结线契约编解码=公共契约表面 |
| tests/storage_service/ingestion/test_sink_storage_wide_contract.py | tests/contracts/ | 同上 |

另：tests/cross_module/acquisition_delivery/、tests/cross_module/common_rpc/ 两个清空目录整体删除；tests/storage_service/queries/test_reconcile_unit.py 按跨模块设计表 8-4 原路径保留，重标 `unit/functional`。

**两处重点裁定（按实际责任，非按名称）**：
1. `test_six_module_common_rpc.py`：逐个把模块的真实 CommonService 注册到真实 gRPC server 上驱动九项契约——每个用例只涉及**单个模块**的 RPC 表面，六模块之间**零协作**。三方判断（各模块 Common RPC 契约验证 / 公共契约测试 / 真正跨模块互操作）裁定为**公共契约测试**（Common 接口设计 v1_8 TC-01/02/03 的契约面证据），归 `tests/contracts/`；设计中要求真实部署互操作的 INT-08/E2E-COMMON-01 仍为系统域（E2E-COMMON-02/06 已有进程内实链证据，其余见 §11）。
2. `acquisition_delivery` 三文件：仅 Collector 及其真实 NATS Adapter（pipeline_load 为 Fake NATS 隔离 socket）——按任务 §5.2"单业务模块+第三方服务=模块 Adapter 集成验证"归 `tests/collector/`；其中真实 JetStream PubAck/消息身份去重用例升格为 COL-TC-01/S-8 的正式证据（见模块台账）。

### 5.2 新增（3 文件）

| 文件 | 内容 |
|---|---|
| tests/scripts/ci/test_module_tc_ledger.py | 模块 TC→nodeid 追溯存在性门禁（47 TC/190 nodeid/90 缺口/文件级矩阵，44 测试） |
| tests/scripts/ci/test_ci_gate_module_system.py | A/B 门禁裁决语义+选择器防漏/防过测试（12 测试） |
| tests/contracts/test_kafka_wire_codec_performance.py | 自 collector 性能文件拆出的 Sink↔Storage 编解码基准（修复 `point_types` 契约漂移） |

另新增 `.github/workflows/ci-acceptance-gates.yml`（A/B 门禁 workflow_dispatch 承载）。

### 5.3 修复（测试缺陷，10 处）

| 位置 | 缺陷 | 修复 |
|---|---|---|
| tests/cli/deployment/test_current_cli_contract.py:201 | `deploy validate` 触发真实 `docker compose config`+真实 Configuration gRPC，夹具 compose 空定义被拒 → **实测 FAIL** | 与兄弟用例一致 mock `_configuration_ready` 外部校验；实测通过 |
| tests/collector/performance/test_batch_throughput.py:163 | `encode_kafka_wide()` 缺新增必填 `point_types` → **实测 FAIL**（契约漂移陈旧测试） | 拆出至 tests/contracts 并补齐参数；实测通过 |
| tests/storage_service/ingestion/test_tdengine_wide_probe.py TD08 | 写 3 行含 NULL 覆盖后**无回读断言** | 补 `_assert_row` 终态独立回读；真实 TDengine 3.3.6.13 实测通过 |
| tests/energy_manager/test_runtime_service.py:533 | fail-closed 关键断言悬挂在不可达条件后（双向空过） | 显式钉死状态分支；UR-06-E01 未就绪拒控专项登记缺口 |
| tests/core/diagnostic/test_network.py | 并发上界断言恒真（重复端口被去重成 1 次探测） | 8 个互异端口+`peak == 2` |
| tests/core/configuration/test_shared_domain_and_typed_domain.py:237 | 首断言为测试内算术恒真式，未调用 `convert_value`；跨 Quantity 拒绝零覆盖 | 改走真实 `convert_value` 双向换算+跨量纲拒绝 |
| tests/core/protocol/test_contract.py | `[ads]` 参数两条件皆 False，测试空过 | 显式钉死能力分支 |
| tests/core/protocol/iec104/test_fault_injection.py | docstring 自称"真实数据报文"实为内存注入 | 文档诚实化（注明生产 `_dispatch` 注入、线上证据由回环栈用例承载） |
| tests/sink_service/kafka/test_kafka_wire_b3_bytes.py | nonfinite 测试只测 `json.dumps` 内建行为 | 改为驱动真实 `SampleItem` 契约边界 |
| tests/industrial_gateway/lifecycle/test_observability.py | 本轮 marker 插入误拆 `async def`（自查发现并修复） | 恢复 `async def _started`，7 例实测全绿 |

### 5.4 删除

- 空目录 tests/cross_module/acquisition_delivery/、tests/cross_module/common_rpc/（测试已迁出）。
- 台账中三条跨模块冒认声明（XMOD-TC-001/003/004 的假 entrypoint 映射）——不是删测试，测试保留为模块证据并进入模块台账。

## 6. Fixture 与 Mock 使用合规审查

- **红线（Mock 冒充真实确认）：整改后 0 保留**。审查发现的三类问题已处置：
  1. fake producer/假会话测试补齐 `mock_service` 显式标注（sink kafka 三文件、collector publisher 证据、commander audit 两文件、realtime_cache、batch_pipeline_load、core ST-26），使其不会被 `real_service` 选择计入 Adapter 验收；
  2. 无被测物的测试（`test_nonfinite_values`、`test_gateway_writer_token` 命名/实体错位等）改为驱动真实生产边界或如实降级为契约/命名观察；
  3. `test_gateway_simulation_session` 标 `real_service` 仅传输/鉴权真实、业务终局为脚本替身——保留标记（wire 真实）但在模块台账中其证据状态限定为 PARTIAL，不单独支撑 CMD-TC-02 物理反馈判据。
- 模块替身符合冻结契约：Commander 替身（ScriptedGatewayService）、DG/G2 脚本对端、EM `_RespDouble` 等均为设计 §10.1 允许的上下游契约替身；风险点（`_RespDouble` 固定过期样本、watch `_selector` 白盒注入私有结构）已记录为维护债。
- 真实协议对端与 Mock 服务边界清晰：真实回环栈（ModbusMockServer/IEC104MockServer/ADS 虚拟）标注 `real_service`+协议 marker；纯替身标注 `mock_service`；e2e 禁 mock 守卫保持（唯一 `unittest.mock.patch.dict` 用于环境变量注入，非业务替身，已核实）。
- 无重复 Fixture 重建；`tests/current_*` 旧目录未恢复；正式 Seed 未修改；无测试连接生产资源（TDengine probe 用一次性 `whd2_<uuid>` 库并自动 DROP，实测验证）。

## 7. pytest Marker 与目录规范审查

1. **P0 级机制缺陷（本轮发现并修复）**：`tests/conftest.py` 的推断钩子原为 `trylast`，晚于 pytest `-m` 去选——所有依赖推断 objective 的测试在 `-m functional/reliability` 选择下被静默丢弃（实测 core/diagnostic 92/92 被弃；lifecycle 仅 4/91 可见）。改为 `tryfirst` 后 functional 选中 2221、reliability 348、performance 68（非 e2e 非 hardware），fast/merge 门禁漏选闭合。
2. 每测试恰一 Scope 一 Objective 由 conftest 收集期强制（多声明/owner 冲突/e2e+mock 均抛 UsageError），实测 0 违例。
3. 本轮按逐文件内容审查修正 **50 个文件**的 marker：纯逻辑重标 unit（跨 sink/collector/commander/gateway/EM/CLI/storage 共 30+ 文件）、objective 错标/缺失修正（realtime_cache、capacity_audit_shutdown、variable_leases 等）、`mock_service` 补标（9 文件）、core `test_strict_server_fallback` 17 例从"仅 unit"恢复为 module/reliability/real_service（真实 wire 级证据原先对验收选择不可见）。
4. 目录规范：一级归属仍为 testing.md 白名单（含 scripts/）；`test_*` 命名、退役 marker（component/contract/integration/system/soak/capacity）零使用；`check_test_structure.py` PASS（257 测试文件）。
5. 遗留观察（不阻断）：`test_current_*.py` 4 个文件名撞 testing.md"禁 current_*"用词（该禁令文义针对目录组织；重命名会牵动多处 CI 路径引用，移交 ChatGPT 裁定）；pyproject.toml 中 `reliability` 注释归类与目标三元组的表述矛盾；commander conftest 死 marker 表条目。

## 8. CI 门禁分层检查

### 8.1 A/B 双门禁实现（`scripts/ci_gate.py`）

```ini
# A 模块独立门禁（ci_gate.py module --module <m> [--part design|static|tests|adapter|all]）
MODULE_DESIGN_COMPLIANCE     # check_test_structure + TC 双台账（-k <module>）
MODULE_STATIC_CHECK          # ruff check/format + mypy + lint-imports
MODULE_TEST                  # tests/<module> 全目标（除 hardware），JUnit 严格裁决
MODULE_ADAPTER_VERIFICATION  # real_service 子集；零收集=NOT_APPLICABLE
MODULE_ACCEPTANCE            # 四键全 PASS（Adapter 允许 NOT_APPLICABLE）才 = YES

# B 系统生产准入（ci_gate.py system [--part cross-module|e2e|safety|readiness|all]）
ALL_MODULES_ACCEPTED   # 依据 module --record 的裁决清单（11 模块齐全且全 YES）
CROSS_MODULE_TEST      # tests/cross_module（除 hardware）
FULL_CHAIN_E2E         # tests/e2e；failure 消息含 "BLOCKED:" 归环境阻断
SYSTEM_SAFETY          # -m "safety and not hardware"
PRODUCTION_READINESS   # 上四键同时 PASS/YES 才 = YES（模块 PASS 不自动触发系统 PASS）
```

- 裁决语义严格化：`verdict_from_counts`——failures/errors→FAIL；skipped/xfail→BLOCKED；零收集→NOT_RUN；**NOT_RUN/BLOCKED/SKIPPED/XFAIL 一律不得出 PASS**。JUnit 解析把 `BLOCKED:` 前缀的环境失败（如缺 WIND_HUB_D12_MANIFEST）单列为 BLOCKED。
- 既有 fast/pr/release/performance/soak/hardware 门禁保留未放宽；`release` 的 `backend-full` 等原判据不变。
- 新 workflow `.github/workflows/ci-acceptance-gates.yml`（workflow_dispatch）承载 A/B 裁决键输出；真实服务缺失如实报 BLOCKED。

### 8.2 选择器修复（`scripts/ci_scope.py` / `merge_gate`）

- **energy_manager 缺口闭合**：`src/energy_manager/` 此前不映射任何 PR target、不在 broad_tests、merge 候选无映射（EM 变更零测试选择）——新增 `integration-energy-manager` target（→tests/energy_manager）+ backend 前缀 + merge 映射 + broad 回退，两表一致性由 `test_pr_targets_stay_aligned` 守卫。
- **目标选择不再窄于声明**：变更测试文件按显式 marker ∪ 目录推断选目标（恒含 functional）；fixtures/support/conftest 变更选全部三目标。
- **merge 受影响范围**去除 `functional and` 单目标过滤（reliability/performance 用例不再漏跑）。
- 移除已不存在的 `tests/cross_module/acquisition_delivery` 目标路径（原 integration-generator/gateway 会指向空路径）。

### 8.3 CI 选择器自身测试（新增 `test_ci_gate_module_system.py`，12 例）

覆盖：skip/xfail 永不 PASS、BLOCKED 前缀分离、A 门禁四键聚合（含 NOT_APPLICABLE 规则）、11 模块套件映射、模块变更选模块套件且永不选 tests/e2e、EM 变更回归守卫、目标两表对齐、显式目标不漏选、共享夹具全目标、merge 选择 EM 且跳过全 E2E。既有 test_ci_scope/test_ci_gate_merge 系列继续全绿。

## 9. 静态检查（命令、退出码、定性）

| 命令 | 退出码 | 结果 | 定性 |
|---|---:|---|---|
| `ruff check .` | 1 | 77 errors | **基线 UNRELATED**：全部在 src/energy_manager（本轮 diff 零 src/ 触碰，可 `git diff HEAD~4 --name-only` 复核）；`ruff check tests scripts` = PASS |
| `ruff format --check .` | 1 | 43 files 漂移 | **基线 UNRELATED**：src/energy_manager、deploy/、src/commander、src/data_generator；`ruff format --check tests scripts` = PASS（385 文件） |
| `mypy src` | 1 | 58 errors/11 文件 | **基线 UNRELATED**：44/58 在 src/energy_manager（watch_hub 21、runtime_config 10 等）、windhub_entrypoint 6、configuration_service 6——全部为既有生产代码债（EM 集成遗留），与测试体系无因果 |
| `lint-imports` | 0 | Contracts 22 kept, 0 broken | PASS |
| `python -m compileall -q src tests` | 0 | — | PASS |
| `python scripts/generate_rpc.py --check` | 0 | — | PASS（生成物一致） |
| `python scripts/check_test_structure.py` | 0 | 257 测试文件 | PASS |
| `pytest --collect-only -q` | 0 | 2549 collected | PASS |

按 §12 纪律：生产代码静态债属既有基线，**未扩大整改**（曾有一次 `ruff format` 空参误格式化全仓，已按补丁完整回退 src/deploy，diff 可复核）。测试域（tests/scripts）静态全绿为本轮引入面的准出条件。

## 10. 各模块测试精确计数（`pytest tests/<m> -m "not hardware"`，本机 2026-12-09）

| 套件 | passed | failed | skipped | xfail/其他 | 失败定性 |
|---|---:|---:|---:|---:|---|
| contracts | 255 | 1 | 0 | 1 xfail(strict) | 1 FAIL=test_dcems_vendor_contract highBit（**既有**：f806c7d52 改写 third_party vendor data.json，见 §13） |
| configuration_service | 66 | 0 | 0 | 1 xfail(strict) | xfail=发行 Seed 1.0.0 待授权迁移（既有 V06 项） |
| core | 542 | 0 | 0 | — | 全绿（含迁入 ST 用例） |
| collector | 131 | 0 | 0 | — | 全绿 |
| commander | 211 | 0 | 0 | — | 全绿 |
| sink_service | 220 | 12 | 0 | — | 12 个全部为**既有失败**（详见 §10.1） |
| storage_service | 282 | 0 | 80 | — | 80 skip=TDengine probe/capacity/restart 环境开关（缺省不执行，skip 不计 PASS） |
| industrial_gateway | 139 | 0 | 0 | — | 全绿（含 observability async 修复后复测） |
| data_generator | 206 | 0 | 0 | — | 全绿 |
| energy_manager | 121 | 0 | 1 | — | 1 skip=显式 NOT_RUN 占位（遥调生效，需更完整测量替身） |
| cli | 32 | 0 | 0 | — | 全绿 |
| tests/scripts（工具链自身） | 192 | 1 | 0 | — | 1 FAIL=test_release_rejects_unpinned_image_without_docker（**既有**：`align_standard_seed.py --verify` 因发行 Seed 1.0.0 拒绝，独立复现 exit=1，V06 已知项） |
| cross_module | 6 | 0 | 0 | — | 全绿（XMOD-TC-002 ×2 + COUNTER ×4） |
| e2e | 2 | 0 | 47 BLOCKED | — | 47 项实栈夹具 BLOCKED（缺 WIND_HUB_D12_MANIFEST），2 项进程内实链（E2E-COMMON-02/06）通过 |

### 10.1 sink_service / storage_service 失败定性

**结论：sink_service 的 12 个失败全部为既有失败（本轮零引入），随 Sink 生产整改包移交 ChatGPT；storage_service 0 失败。**

证据链：
1. 失败测试文件与 `src/sink_service/` 生产代码在本轮 diff 中零改动（`git diff 0ef4629b3..HEAD --name-only -- tests/sink_service/modbus/test_modbus_target_wiring.py src/sink_service/` 为空；tests/sink_service 本轮 12 个改动文件全部是 marker 行级替换，+22/−12 行）。
2. 已定位代表：`test_modbus_target_wiring.py::test_reliable_kafka_delivery_parses_unchanged_and_realtime_kafka_is_refused` 失败于 `quota_config.worker_output_quota` 要求 `max_inflight_global`/`max_inflight_per_sink` 整数设置而夹具未提供——陈旧夹具 vs 当前冻结契约（与 Sink P1"OutputQuota"整改域同族），属 Sink 整改包的测试同步项。
3. Sink/Storage 第三轮报告（20261209）的"基线保持"仅复核 `tests/sink_service/kafka` 子集（113 绿）+storage 287 绿，未覆盖全量 sink 套件；本轮首次全量执行即暴露 12 项遗留。

失败清单（`-rf` 复跑枚举，12/12 同族：陈旧夹具未跟上当前冻结的 Sink 计划/配额契约，代表错误 `quota_config.worker_output_quota: invalid Sink global/per-target in-flight capacity`——夹具未提供现为必填的 `max_inflight_global`/`max_inflight_per_sink`；与 Sink P1 OutputQuota 整改域同族，无断言回归）：

| # | 失败 nodeid |
|---|---|
| 1 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_modbus_delivery_from_runtime_dto_starts_a_real_server |
| 2 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_shared_target_writer_is_constructed_once_across_deliveries |
| 3 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_modbus_target_requires_an_explicit_quality_register_start |
| 4 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_modbus_target_rejects_overlapping_or_out_of_range_registers[0-1] |
| 5 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_modbus_target_rejects_overlapping_or_out_of_range_registers[65535-0] |
| 6 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_modbus_target_rejects_overlapping_or_out_of_range_registers[0-65535] |
| 7 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_unsupported_realtime_target_type_is_still_rejected |
| 8 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_redis_realtime_dispatch_is_unchanged |
| 9 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_gateway_realtime_dispatch_is_unchanged |
| 10 | tests/sink_service/modbus/test_modbus_target_wiring.py::test_reliable_kafka_delivery_parses_unchanged_and_realtime_kafka_is_refused |
| 11 | tests/sink_service/delivery/test_capacity_audit_shutdown.py::test_caller_cancel_does_not_ack_or_close_unsettled_work |
| 12 | tests/sink_service/delivery/test_realtime_fault_matrix.py::test_dead_delivery_reports_failed_and_never_appears_active |

三个涉及文件在本轮 diff 中仅 marker 行级改动（合计 4 行），生产与夹具逻辑零触碰——失败在起始 HEAD 上必然同态。

storage_service：282 passed / 0 failed / 80 skipped（skip=TDengine probe/capacity/restart 显式环境开关，按 testing.md 不计 PASS；本轮已单独实测 TD08 probe 通过）。

## 11. 真实跨模块 / E2E 执行情况

**已执行（真实依赖实证）**：
- cross_module 6 例真实执行：XMOD-TC-002-01 用真实 Configuration servicer+真实迁移 Seed 副本+真实 gRPC 回环；COUNTER 4 例驱动真实生产代码（语义门/Modbus 编解码/Sink 入口/独立对账）。
- 模块内真实中间件证据（本轮实测）：core 542 全绿含真实 ADS/Modbus/IEC104 回环栈；collector 真实 NATS/JetStream PubAck（迁入后仍绿）；storage 真实 TDengine 3.3.6.13（TD08 probe 补断言后实测通过；评审时另实测 test_backend_multitable_real 等 24 例 docker 全绿）；commander 真实 SQLite 账本套件。
- e2e 2 例进程内实链通过（四态 Reload 生命周期、Watch 首帧携带生效状态）。

**未执行/BLOCKED**：
- FULL_CHAIN_E2E=BLOCKED：47/49 项需 `WIND_HUB_D12_MANIFEST` 隔离实栈（镜像 digest 钉定+DCEMS Vendor+三出口）；本机无该清单，按 fail-closed 报 BLOCKED，**不以任何替身补齐**。
- XMOD-TC-001/003/004 真实链路用例不存在（MISSING，SYSTEM_SCOPE 登记）。
- 硬件（TwinCAT ADS）、netem/长稳、30/100/300 台容量梯度：NOT_RUN（独立可选流程，本轮不执行）。
- sink/storage 部分 docker 真实套件依赖本机 docker daemon（可用，已执行）；无外部 DCEMS 许可环境。

## 12. Sink/Storage 第三轮报告缺陷责任重新归属（重新归属 ≠ 关闭）

来源：`docs/audit/claude_sink_third_remediation_retest_20261209.md`（P0_OPEN=1、P1_OPEN=12、P2_OPEN=8，SINK_ACCEPTANCE=NO）。本轮仅做**验收责任归属**，不改生产代码、不改状态：

| 原始编号/子项 | 严重性 | 当前状态 | 原报告归属 | **新的验收责任** |
|---|---|---|---|---|
| P0 CONFIG_STATIC_OWNER_UNIQUENESS（含 hostname/IP 别名 P1、Kafka 部分重叠 P2、集群身份 P2、Restore 校验 P2） | P0（子 P1/P2） | OPEN | Sink 所有权 | **Configuration 模块**（物理目标静态校验） |
| P0 CLI_DEPLOYMENT_OWNER_GATE（check-then-act TOCTOU、裸 docker run 不可见、restart 策略不过门） | P0 | OPEN | Sink 所有权 | **CLI 模块**（部署预检与 TOCTOU） |
| P0 跨独立 Configuration 域 / 跨主机 OWNER 治理 | P0 | OPEN | Sink 所有权 | **部署与系统集成责任**（跨主机机制本身） |
| P0 RUNTIME_SINGLE_WRITER / CROSS_CONTAINER / PHYSICAL_IO_FENCING 分项 | P0 | OPEN | Sink 所有权 | **Sink 模块**（.owner 物理 fencing 剩余实现）+ 系统集成（跨主机分项） |
| P1 N1~N6（`.owner` 安全恢复：永不重建/旧格式零释放/预约标记同 UNKNOWN/`_unsafe_roles` 粘性/失败 Reload 毒化/exitcode 0 忽略） | P1×6 | OPEN | Sink | **Sink 模块**（.owner 安全恢复） |
| P1 A-1（磁盘水位拒绝→Storage 整进程崩溃，ExceptionGroup 不可接） | P1 | OPEN | Storage | **Storage 模块**（进程崩溃及退避） |
| P1 升级：SQLite 异常安全退避（sqlite3.Error 穿透致死） | P1（P2→P1） | OPEN | Storage | **Storage 模块**（进程崩溃及退避） |
| P1 升级：TDengine 暂态失败→永久阻断（消费者有界重试不可达） | P1（P2→P1） | OPEN | Storage | **Storage 模块**（进程崩溃及退避） |
| P1 升级：OutputQuota 异常释放所有权（超时/OSError=远端未决却放行 permit） | P1（P2→P1） | OPEN | Sink | **Sink 模块**（OutputQuota 未决 I/O） |
| P1 升级：Storage 备份遗漏身份围栏（kafka_record_identities/blocked_partitions 不入 taosdump manifest） | P1（P2→P1） | OPEN | Storage | **Storage 模块**（身份备份闭包） |
| P1 身份围栏容量（水位≠容量有界、512B/条零实证、WAL 放大未计） | P1 | OPEN | Storage | **Storage 模块**（身份容量） |
| P2 N7~N9（旧端点证据不可见/三方簿记不一致/标记无 PID 不可审计） | P2×3 | OPEN | Sink | **Sink 模块** |
| P2 A-2~A-5（并发突破预算/TOCTOU/阈值零实证/无告警指标 runbook） | P2×4 | OPEN | Storage | **Storage 模块**（身份容量） |
| P2 replay_starvation_alarm_seconds 死配置 | P2 | OPEN | Sink | **Sink 模块** |
| Collector→Sink→Storage 完整链路证据缺失（F14-F15 真实链） | （链路缺口） | MISSING | — | **跨模块/E2E**（=本报告 XMOD-TC-001/003 SYSTEM_SCOPE 缺口） |

## 13. 未解决的设计冲突与生产缺陷

**移交 ChatGPT 裁定的设计冲突（本轮不改设计）**：
1. industrial_gateway 设计内部矛盾：§10.6.1/§10.6.4 称模块测试归属 `src/industrial_gateway/t/`（命令指向不存在路径），§10.1 与总体设计 §6.3 称 `tests/industrial_gateway/`——现行树在后者。
2. 总体设计表 6-4 的 `tests/tools/` 与 testing.md/现行树的 `tests/scripts/` 命名不一致（功能等价：工具链自身测试）。
3. docs/design/ 并存 EnergyManager_v2_22 与 v2_23（v2_23 为准，v2_22 是否下架未定义）。
4. `test_current_*.py` 文件名与 testing.md"禁 current_*"用词的文义边界（目录 vs 文件）。

**生产/基线缺陷（不属本轮可修范围）**：
1. **test_dcems_vendor_contract FAIL**：`third_party/dc-ems/app/server/data.json` 的 highBit 1→0 由历史提交 `f806c7d52`（R4-R6 清理）改写，与"Vendor 发行不可变"（跨模块设计 §1.2-6）冲突。**裁定前 CTRL-10/E2E-TC-002-10 不得计 PASS**；本报告不改 vendor 两侧。
2. 发行 Seed 仍 Schema 1.0.0（`align_standard_seed.py --verify` 独立复现 exit=1；V06 已知待授权迁移）。
3. src/energy_manager 生产静态债：mypy 44 处（watch_hub 21、runtime_config 10 等）+ ruff 77 处 + format 漂移，属 EM 集成遗留，需生产整改。
4. Sink/Storage P0×1、P1×12、P2×8 未关闭（§12 责任重归属后移交）。
5. XMOD-TC-001/003/004 真实链路用例缺失（SYSTEM_SCOPE）。

## 14. 最终验收裁决

```ini
DESIGN_TEMPLATE_UNCHANGED   = YES
MODULE_DESIGNS_UNCHANGED    = YES
CROSS_MODULE_DESIGN_UNCHANGED = YES

TEST_SCOPE_CLASSIFICATION   = PASS
MODULE_TC_TRACEABILITY      = PASS
FIXTURE_CONTRACT_COMPLIANCE = PASS
MOCK_BOUNDARY_COMPLIANCE    = PASS
CROSS_MODULE_TEST_SCOPE     = PASS
E2E_NO_MOCK_GATE            = PASS
CI_MODULE_GATE_ISOLATION    = PASS
CI_SYSTEM_GATE_PRESERVED    = PASS

STATIC_CHECK                = FAIL   # 基线 UNRELATED×3（ruff/format/mypy 的 src/energy_manager 债）；本轮引入=0；tests+scripts 全绿
TEST_COLLECTION             = PASS   # 2549 collected，0 冲突
MODULE_TEST                 = FAIL   # 3 个既有失败分型见 §10（vendor data×1、seed×1、sink 待决×12）；其余 11 套件全绿
CROSS_MODULE_TEST           = PASS   # 6/6 真实执行通过
FULL_CHAIN_E2E              = NOT_RUN   # 47 项缺实栈清单按 fail-closed 报 BLOCKED；2 项进程内实链通过

TEST_LAYERING_ACCEPTANCE    = YES
READY_FOR_SINK_STORAGE_REMEDIATION = YES
```

**裁决说明**：
- 测试分层治理（scope 归属、marker 机制、双台账追溯、fixture/mock 边界、CI A/B 门禁与选择器）已完成且可执行检查全部复核；`TEST_LAYERING_ACCEPTANCE = YES`。
- `MODULE_TEST = FAIL` 反映的是 §10 的既有失败（基线债/待决 sink 项），不是分层缺陷；模块门禁将如实输出这些 FAIL/BLOCKED 直至对应整改关闭——这正是双门禁要求的诚实语义。
- **可以进入 Sink/Storage 下一阶段生产整改**：§12 的责任重归属表可直接作为整改分工输入；P0/P1/P2 状态保持 OPEN 不变。

---
附：完整逐文件 14 字段审查表与逐 nodeid 机械清单在审计附件 `docs/audit/test_layering_inventory_20261209/`；TC 台账的机器可核查实现在 `tests/scripts/ci/test_module_tc_ledger.py` 与 `tests/scripts/ci/test_tc_nodeid_ledger.py`。
