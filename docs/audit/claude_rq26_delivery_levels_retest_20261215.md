# RQ26 Delivery 数据层级统一转换专项复测报告（20261215）

- 审查对象：分支 `fix/release-qualification-20261212`，目标提交 `286604d45fe8c93624856e53b7572801f1578d37`（父 `1c48171ffeab49a21a7ff2b91781770a078c85c2`）
- 变更规模：34 文件 +740/-259（Delivery 层级投影、EM 业务边界、Commander 逆转换单位、部署 SQLite、测试）
- 执行环境：wind-hub Conda（CPython 3.12.16）；poetry.lock 锁定依赖；WSL2
- 审查者：Claude Code（独立审查/测试/取证；仅机械性测试/夹具/台账修复，未改生产业务语义、冻结设计、验收判据、历史证据）
- 证据：`docs/audit/rq26_delivery_levels_retest_20261215_evidence/`（脱敏）
- 裁决：**READY_FOR_MERGE = YES（本复测范围）｜ 全链闭环 E2E = BLOCKED（缺 D12 manifest，环境非代码）｜ 裁决权在 ChatGPT**

## 0. 范围与约束

独立复测 Delivery 是否统一完成 raw/protocol/business 判断与转换、Adapter 不得自选数据层级、EM 仅接受 business、Commander 逆转换及闭环排除千倍误差、部署 SQLite 切换、结合 RQ25 环境的受影响系统回归。不重复 P3、备份恢复、长稳、CLI-TC-06。不操作现场设备、生产数据库、共享实例；不合并、不建 PR。

## 1. 基线核验（SOURCE_SHA_VERIFIED = PASS）

| 项 | 结果 |
|---|---|
| 执行 HEAD | `286604d45…` == 目标 SHA；父 `1c48171f…` 匹配；工作区起始干净 |
| Python | 3.12.16（`scripts/dev.py env` PASS） |
| 禁止项 | 未动 docs/design、生产业务语义、冻结设计、验收判据、历史证据；未合并/建 PR/强推；未操作 D12 共享实例、生产库、现场设备 |

## 2. 静态检查与两套 TC 台账（第 1 项）

| 检查 | 结果 | 证据 |
|---|---|---|
| `ruff check src tests` | **PASS（0 issues）** | `01-static.txt` |
| `ruff format --check` | 5 个既有失败（`test_business_fault/control_safety/dcems_control/full_chain_fault/prepare_control_e2e_supply`，均非本次变更文件）→ **UNRELATED 既有基线** | `01-static.txt` |
| `mypy src` | **PASS（399 文件 0 问题）** | `01-static.txt` |
| `lint-imports` | **PASS（23 契约 KEPT / 0 broken）** | `01-static.txt` |
| `pytest --collect-only tests` | **3312 收集，EXIT=0**（修复标记缺陷后） | `02-collect.txt` |
| 两套 TC 台账（`test_tc_nodeid_ledger` + `test_module_tc_ledger`） | **47 passed** | `07-contracts-kafka-ledgers.txt` |

## 3. Delivery 统一转换独立审查（第 2 项）— **PASS**

核心单一入口 `src/sink_service/application/delivery_point.py::project_value`：`business`（要求业务身份+标准单位）、`protocol`、`raw`（原始字节缺失拒绝）三分支，**所有出口共用**。`project_cycle`（可靠/Kafka）整批投影、失败不交付部分列、RAW/PROTOCOL 禁止携带 business 投影。

**Adapter 不得自选数据层级**（grep 全出口证实）：

| Adapter | 行为 | 判定 |
|---|---|---|
| `gateway.py` | 仅读 `sample.target_values`（预投影），无层级选择 | ✓ |
| `realtime_adapters.py`（Redis） | 仅序列化 `sample.data_level`，无选择 | ✓ |
| `kafka_wire.py` | 仅读 `cycle.data_level`（预投影 DeliveryCycle） | ✓ |
| 层级来源 | config `delivery.data_level` → `RealtimeEngine._project` / `reliable_runtime.project_cycle` | ✓ 运行时接线，非 Adapter |

`realtime_runtime._build`：每 Delivery 独立 engine（独立 level/tables/mappings）；同目标点跨 Delivery 层级冲突即 `raise "conflicting Delivery levels"`。`_project` 用 `replace()` 于冻结 dataclass，多样本共享无互扰。

## 4. 逐项验证结论

### 4.1 第 3 项：多 Delivery 投影 / scale-offset / 单位 / 阈值 / raw 拒绝 / 历史绑定 / 身份 — **PASS**

`tests/sink_service/test_delivery_levels.py`（14 passed）+ `test_realtime_real_link.py`（参数化 3 层级）：

- **多 Delivery 独立投影**：同 `source` 投 business/raw/protocol 三 engine，互不改（`protocol._latest==source`、`source.value==42.0` 未变）✓
- **非恒等 scale/offset**：`point.scale=2.0 / offset=16.0`；protocol 42.0 → business 0.1 ✓
- **单位转换**：raw watt → business kilowatt（`business_scale_to_base=1000`）✓
- **阈值判断**：`_changed` 用出口（business）语义，value 43 不触发 / 50 触发 ✓
- **原始报文缺失拒绝**：`raw_payload_hex=None` → drop；`RAW` 不得静默转 protocol（gateway/modbus 均 raise）✓
- **历史点表绑定**：`point_table_id="other"` → drop（unbound table）✓
- **样本身份保持**：投影 `replace` 保留 sample_id/point_id；同 sample_id 不重复准入 ✓
- **防千倍二次转换**：`target_value(100,"w_to_kw","watt")==0.1`；`target_value(0.1,"w_to_kw","kilowatt")` raise（拒绝 kW 点再 w_to_kw）✓

### 4.2 第 4 项：Redis/Kafka/Modbus/Gateway 复测 — **PASS**

| 面 | 结果 | 证据 |
|---|---|---|
| `tests/sink_service/`（322，含 Redis/Modbus/Gateway/Kafka 出口） | **322 passed** | `06-module-sink-em.txt` |
| `tests/energy_manager/`（153） | **153 passed** | `06-module-sink-em.txt` |
| 真实 NATS→Redis（`test_sink_energy_business` 3 参数 + `test_realtime_real_link` 3 层级） | **passed**（真实 Redis 容器） | `09-crossmodule-fixed.txt` |
| 真实寄存器读回（`test_independent_g1_watchdog`，pymodbus 读回 G1） | **passed** | `09-crossmodule-fixed.txt` |
| Gateway 多变量映射（`test_delivery_levels` + `test_sink_gateway_leases`） | **passed** | `05/09` |
| Kafka→Storage 契约（`test_sink_storage_wide/wire/codec` + `kafka/`） | **passed** | `07-contracts-kafka-ledgers.txt` |

### 4.3 第 5 项：EM 仅接受 business + W/kW var/kvar 双向 — **PASS**

`RedisPoint.business_value`（`redis_state.py`）：

- 拒绝 `data_level != "business"`（协议值）✓
- 拒绝 `business_point_id` 缺失/错配（错误业务点身份）✓
- 拒绝 `control_unit(unit) != control_unit(self.unit)`（错误单位/跨物理量）✓
- `business_number` 适配业务单位，**不重复应用点表比例偏移**（排除千倍误差）✓

`test_business_units.py`：`business_number(750,"kW","watt")==750000`、`(-5,"kvar","var")==-5000` 双向；`business_number(750,"kW","var")` raise（跨物理量）；`test_reject_nonbusiness_or_mismatched_readings` 7 参数全拒（raw/protocol/None level、wrong id、kilovar 错单位、None unit、bool value）✓。`test_sink_energy_business` 真实 Redis 边界：business 读回 0.1kW、protocol/raw 被 `RedisStateError` 拒 ✓。

### 4.4 第 6 项：Commander 逆转换 + 闭环排除千倍误差 — **单元/运行时 PASS；全链 E2E BLOCKED**

- **逆转换**：`commander_client.submit` 用 `business_number(value, binding.unit, units[binding])`（kW→watt ×1000）；`_verified_units` 校验 `control_unit(point.unit)==binding.unit`。`test_runtime_service.py` 断言 `command.value.double_value/1000 == p_agc_kw`（恰好一次转换，无千倍）✓
- **无重复转换**：EM 读 Redis 业务值 watt→kW 单次 `business_number`；下发 kW→watt 单次；`business_units` 不动点表 scale/offset ✓
- **全链 EM→Commander→Gateway→DG→Collector→Sink→EM**：`test_energy_manager_loop` / `test_three_exit` 断言 `data_level=="business"` + 按单位归一 kW + 三出口携带业务元数据（代码已更新）。**BLOCKED**：`WIND_HUB_D12_MANIFEST` 未供给（运行中 D12 栈 `source_sha`≠本 SHA，且需独占控制窗口、不得操作共享实例）→ 环境阻断，非代码缺陷。

### 4.5 第 7 项：部署 SQLite — **PASS**

| 出口 | 父 | 当前 | 判定 |
|---|---|---|---|
| `ems_power_sim`（Redis） | protocol | **business** | ✓ 仅此切换 |
| `power_history_sim`（Kafka） | protocol | protocol | ✓ 未变 |
| `gateway_meter_sim`（Gateway，含 `w_to_kw` 映射） | protocol | protocol | ✓ 未变 |

`PRAGMA integrity_check=ok`、`foreign_key_check=0` 违规（父/当前均 ok）；文件 486400 B 不变、无 schema 改动。证据 `08-deploy-sqlite.txt`。

### 4.6 第 8 项：RQ25 受影响系统回归 — **隔离可跑面 PASS；全链 BLOCKED**

- 隔离系统回归（`cross_module` 真实服务，自带容器不碰共享实例）：`test_sink_energy_business` + `test_sink_gateway_leases` + `test_kafka_storage_commit` = **8 passed**；`contracts + kafka + 台账` = **463 passed**。
- 全链 D12 e2e（`test_three_exit`/`test_energy_manager_loop`）= **BLOCKED**（缺 manifest，见 4.4）。
- 未重复 P3、备份恢复、长稳、CLI-TC-06（按任务豁免）。
- 47 个 `test_common_real`/`test_xmod_*` = **BLOCKED: WIND_HUB_INT_MANIFEST**（环境，UNRELATED）。

## 5. 缺陷台账（3 项，全部测试基础设施，均已机械修复）

| # | 缺陷 | 首次失败证据 | 根因 | 修复（机械性，未改生产语义） |
|---|---|---|---|---|
| **FIND-01** | `tests/cross_module/test_sink_energy_business.py` 用 `pytest.mark.module`，与目录 owner scope `cross_module` 冲突 → 任何含该文件的 pytest 会话 `pytest.UsageError` 中止（全量收集 EXIT=4，"no tests ran"） | `03-firstfail-marker-defect.txt` | conftest `scope=="cross_module" and declared_scope!={"cross_module"}`；conftest 未改，本次提交新文件标错 | `pytest.mark.module` → `pytest.mark.cross_module`（1 行） |
| **FIND-02** | `tests/cross_module/test_sink_gateway_leases.py` 仍向 `GatewayOutput(mappings=...)` 传参 → `TypeError: unexpected keyword argument 'mappings'`（2 测试失败，含真实 Modbus 读回） | `04-firstfail-gateway-stale.txt` | 本次提交从 Adapter 移除 `mappings`/`conversions`（正确：Adapter 不再自选层级），测试未同步 | 构造改 `variable_ids=(...)`；DeliveryPoint 加 `target_values=(...)` 预投影值（4 处） |
| **FIND-03** | 两套 TC 台账 `MODULE_TC_LEDGER["sink_service"]["SINK-TC-01"]` 引用裸 nodeid，但该测试已参数化 3 层级 → 台账漂移 | 本次复测发现（`test_module_tc_ledger` 断言） | 本次提交将 `test_realtime_batch_lands...` 参数化（protocol/business/raw），台账未同步 | 裸名 → 代表性参数化 nodeid `[business-0.1]`（保持 6 上限，1 行） |

> 三项均为测试/夹具/台账修复（任务允许范围），不触碰生产业务语义、冻结设计、验收判据、历史证据。修复后 `ruff`/`mypy`/`import-linter`/两套台账全绿。

**UNRELATED / BLOCKED（非本次变更，如实记录）**：

- 5 个 `ruff format` 失败 = 既有基线（非变更文件）。
- `test_configuration_recovery_serves_pinned_hash_until_sigterm[sink_service]` 批次内 child exit 1，**单独运行 PASS** → 并行批次互扰假红，UNRELATED。
- 47 个 INT 真实测试 = `BLOCKED: WIND_HUB_INT_MANIFEST`（环境）。
- 全链 D12 e2e = `BLOCKED: WIND_HUB_D12_MANIFEST`（环境，需本 SHA 部署候选 + 独占窗口）。

## 6. 两套 TC 台账（第 1 项）

`tests/scripts/ci/test_tc_nodeid_ledger.py` + `tests/scripts/ci/test_module_tc_ledger.py` 同会话 **47 passed**（修复 FIND-03 后）。覆盖 `SINK-TC-01..04`、`EM`、`CMD`、`STO` 等正式 TC→nodeid 映射，nodeid 与文件级矩阵均真实可收集，无漂移。

## 7. 最终结论

- **Delivery 数据层级统一转换（raw/protocol/business）**：统一入口 `project_value`/`project_cycle` 成立，所有 Adapter 不自选层级，层级由 config 经运行时接线 — **PASS**。
- **多 Delivery 独立投影 / 非恒等 scale-offset / 单位 / 阈值 / raw 拒绝 / 历史绑定 / 身份** — **PASS**。
- **EM 仅接受 business + 拒绝协议值/错误单位/错误身份 + W/kW var/kvar 双向** — **PASS**。
- **Commander 逆转换 + 排除重复转换/千倍误差**（单元/运行时）— **PASS**；**全链闭环 E2E = BLOCKED（环境）**。
- **部署 SQLite 仅 `ems_power_sim`→business，完整性 ok，其余出口未变** — **PASS**。
- **受影响系统回归（隔离可跑面）** — **PASS**；全链 D12 e2e = **BLOCKED（环境）**。
- **3 项测试基础设施缺陷**（FIND-01/02/03）已机械修复，未改生产语义。

**READY_FOR_MERGE = YES（本复测范围：生产语义验证通过、测试阻断已修复）；全链闭环 E2E 与 D12 系统回归因缺 manifest 环境 BLOCKED（非代码缺陷），最终裁决权在 ChatGPT。**
