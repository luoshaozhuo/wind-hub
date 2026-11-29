# wind-hub DCEMS 独立合并候选最终验收（2026-11-29）

> 在以 main 为基线的 DCEMS 独立集成候选上完成静态检查、共享依赖回归与 T03～T05 真实集成复测。
> **不创建 PR、不合并 main、不 rebase / force push、不修改第三方 DCEMS 发布包。**

## 1. Git 基线

| 项目 | 值 |
|---|---|
| 分支 | `integrate/dcems-scoped-20261129` |
| 任务目标 SHA | `233e4922e5e9291a6bee60d3ba56635985157153` |
| **测试 / 最终 HEAD** | **`22a2bb95ba3897de5118c5c8c8999acdbf4f3afc`**（= 目标 SHA + 1 个候选范围内 ruff format 修复） |
| origin/main | `141ac2b78b83d2fbf49da71147358e7393d165cd`（本轮 fetch 后未变化） |
| 工作树 | 测试结束时仅含本报告与证据（`run/` 为 gitignore 运行区） |

`22a2bb95` 仅格式化 `tests/third_party/dc_ems/audit_scoped_integration.py` 与
`test_audit_scoped_integration.py`（纯空白/换行，无逻辑变更），使候选范围达到
`ruff format --check` 全绿；原目标 SHA 上这两个文件是候选范围内唯一的格式偏差。

## 2. 代码与范围审查 — **PASS**

```text
python -m tests.third_party.dc_ems.audit_scoped_integration \
  --main origin/main --candidate HEAD \
  --output run/dcems-scoped-admission.json
→ SCOPE_INTACT 661（scoped 645 + 共享 8 + 关联测试 8，rejected=[]）
```

### 2.1 范围构成

| 类别 | 数量 | 结论 |
|---|---|---|
| DCEMS 专属（`tests/third_party/dc_ems/**`、`tests/third_party/dc-ems/config/**`、`docs/audit/dcems_*`、`docs/design/DCEMS_*`） | 645 | 完整带入 |
| 共享生产文件 | 8 | 每项有必要性说明（§2.2） |
| 共享回归文件 | 8 | 与接口一致（§2.3） |
| 拒绝 / 未批准文件 | 0 | 无 Sink、Storage、Kafka 配置等其他专题改动 |

- 全量 661 个变更文件中，`src/`、`tests/` 非 dcems 路径**只有**允许清单内的 16 个文件。
- `docs/` 下仅 `docs/audit/dcems_*` 与 `docs/design/DCEMS_*`（证据文件名含 "sink/kafka" 的是
  DCEMS 轮次的 pytest 输出快照，非 Sink 专题改动）。
- `third_party/` 相对 main **零改动**。

### 2.2 共享生产文件必要性（8/8）

| 文件 | 变更 | DCEMS 必要性 |
|---|---|---|
| `src/cli/runtime.py` | `service start/restart` 退出码不再把瞬时业务健康与进程生命周期混同 | T0x 拉栈时业务健康短暂 DEGRADED 不应判启动失败；`service status` 仍如实报告 |
| `src/core/protocol/modbus/session.py` | 新增 `_ModbusIllegalDataAddressError`（exception code 2） | DCEMS 原厂严格 Modbus Server 拒绝含未配置地址的合并读跨度 |
| `src/core/protocol/modbus/driver.py` | 仅对 IllegalDataAddress 做连续分段回退 + 读计划缓存持久化 | 稀疏点表严格服务端的回退读；传输失败不放大为额外 PLC 请求 |
| `src/data_generator/application/model/turbine.py` | Cp 曲线端点外插、降功率段桨距/转矩动力学 | AGC/AVC/PFR 十机物理出力跟踪的执行机构动态 |
| `src/industrial_gateway/config/schema.py` | `TargetMapping.value_scale`、`ServerConfig.read_stale_after_ms` | T04/T05 `value_scale=1000.0`（W→kW）与 `read_stale_after_ms=5000`（F3/T05-D 过期判定） |
| `src/industrial_gateway/config/resolution.py` | 缩放控制映射要求浮点点位 | `value_scale` 非 1.0 时的配置安全约束 |
| `src/industrial_gateway/application/runtime.py` | 转发前应用 `value_scale`，校验有限性与 float32 量程 | 控制目标按工程单位换算进入 Commander |
| `src/industrial_gateway/grpc/data_server.py` | 按 `read_stale_after_ms` 返回 `BAD/STALE/STALE_VALUE` | T05-D 测量过期隔离与 F3 单机冻结注入 |

### 2.3 共享回归文件（8/8）

`tests/cli/test_service_start_result_state.py`（新增）、`tests/core/protocol/modbus/test_functional.py`、
`test_strict_server_fallback.py`（新增）、`tests/industrial_gateway/component/test_grpc_gateways.py`、
`tests/industrial_gateway/unit/test_token_security_schema.py`、
`tests/src/unit/test_physical_models/{conftest,test_point_table_contract,test_turbine}.py`
—— 分别覆盖 §2.2 各接口的新行为（退出码、严格服务端回退、stale 校验、value_scale、桨距动力学），
与生产接口一致，无放宽断言。

### 2.4 与原开发分支比对（提取遗漏检查）

- `origin/feat/dcems-gateway-smoke-20261126` 相对 main 的 DCEMS 文件 **568/568 与候选逐字节一致**（0 差异）。
- 仅两处差异，均判定为**有意排除**：
  1. `third_party/dc-ems/gen-license.sh`（厂商目录内管理员工具，未入 MANIFEST；候选审计门禁把它显式列为 out-of-scope，符合厂商不可变要求）。
  2. `docs/audit/sink_fu01_fu02_capacity_retest_20261128_evidence/…`（Sink 专题证据，不属于 DCEMS 范围）。
- 候选 16 个共享文件与原分支**完全相同**；原分支基点之后 main 仅 1 个提交（ADS symbol export），
  未触及这 16 个文件，无回退 main 改动的风险。

**`SCOPE_ISOLATION = PASS`**

## 3. 静态门禁 — **PASS**（附 UNRELATED 既有失败）

| 检查 | 结果 |
|---|---|
| `ruff check src tests` | 5 errors，**全部在 main 上逐文件复现**（`storage_service` 3 文件），候选未触及 → `UNRELATED` |
| `ruff format --check src tests` | 候选范围 0；剩余 6 个文件均为 main 既有 → `UNRELATED`（候选内 2 个审计文件已由 `22a2bb95` 修复） |
| `mypy src` | **PASS**：no issues in 483 files |
| `lint-imports` | **PASS**：22 kept, 0 broken |
| 指定 pytest 选择集 | **PASS：266 passed** |
| `tests/industrial_gateway/component`（含 Gateway gRPC） | **PASS：98 passed** |
| `tests/third_party/dc_ems -k "not live"` | 107 passed，8 skipped（均为"根未准备/需单独启用 live"的既有守卫，非本轮新增） |
| `tests/data_generator` | 197 passed |
| `tests/cli` | 276 passed，**1 failed**：`test_r1f3_strict_cli_e2e.py::test_strict_cli_five_service_data_command_restart_e2e`，在 `origin/main` 基线以**完全相同报错**（`managed service does not own its gRPC listener`）复现 → `UNRELATED` 既有失败 |

**`STATIC_GATES = PASS`**（未通过放宽断言或新增 skip 获得；UNRELATED 项不扩任务范围）

## 4. 共享模块回归 — **PASS**

`SHARED_MODULE_REGRESSION = PASS`：§3 指定选择集 266 passed + Gateway 组件/gRPC 98 passed +
DCEMS 非 live 107 passed，均在测试 SHA `22a2bb95` 下执行。

## 5. 真实集成验收

所有 live 均在 `22a2bb95` 下执行，编排脚本内置 skip 拒绝（`grep "N skipped"` 即 fail）。

### 5.1 T03 — **PASS**

全新隔离根 `run/dcems-t03-final` + 专用 JetStream NATS `127.0.0.1:14223`（已建 `COMMAND_AUDIT`）
+ `run/t03-tokens.env` 15 个互异 token；未复用旧根/旧日志。

| 项 | 结果 |
|---|---|
| 就绪门 | `READY web=True tables='26'` |
| 授权 | GenLicense 172 字符，license 写入 `dcems.env` |
| `test_wtg_dcems_server_live.py` | **6 passed**（有功/无功到 DG、断连可观测可恢复、错密码拒绝、缺 token、越限拒绝） |
| `test_wtg_control_chain_live.py` + `test_wtg_physical_response_live.py` | **4 passed**（FC16 SI 单位、物理反馈非 ACK、物理出力跟踪） |
| skip | 无 |
| 清理 | 容器/网络/卷（5 个精确 `com.docker.compose.project=dcems-wtg-control` 标签）/端口全部释放 |

**`T03_REGRESSION = PASS`**（证据 `…_evidence/t03/`，`scope-status=T03_REGRESSION_CURRENT_SHA_PASS`）

### 5.2 T04 — **FAIL（依赖缺口阻断）**

```text
bash run/dcems-final-t04-run.sh → exit 1（--check 阶段）
run/dcems-final-t04-f1f2f3.sh   → exit 1（同一断言）
```

| 项 | 结果 |
|---|---|
| `--prepare` | 通过（JKS、license、seed 就绪） |
| `--check` | **1 failed, 6 passed**：`test_deliveries_map_nine_points_with_renames` |
| 失败 | `sink_service.domain.config.ConfigurationError: deliveries.dcems_wtg01.mapping[4]: missing=[], unknown=['conversion']` |
| live / F1F2F3 | **NOT_RUN**（编排在 check 门停止；F1F2F3 独立跑同一断言同样失败） |

**`T04_REGRESSION = FAIL`**（证据 `…_evidence/t04/`、`…_evidence/t04-f1f2f3/`）

### 5.3 T05 — **FAIL（同一依赖缺口，AGC 阶段拉栈失败）**

```text
DCEMS_ALLOW_LOCAL_SMOKE=1 bash run/dcems-final-t05-run.sh → exit 1（phase 1 --up）
```

| 阶段 | 结果 |
|---|---|
| `--prepare` / `--check` | 通过（7 passed；`COMMAND_AUDIT` 就绪；factory mode admission=agc） |
| `--up`：gateway | SUCCESS（10 source HEALTHY） |
| `--up`：gateway-target | SUCCESS（10 target HEALTHY） |
| `--up`：**sink** | **FAILURE ×3 → `RuntimeError: managed service does not own its gRPC listener`** |
| AGC 数值门禁 / AVC / PFR / T05-D | **NOT_RUN**（phase 1 拉栈即失败，编排 emergency-down 后退出；AVC、PFR 阶段从未启动） |

Sink 崩溃的运行时栈（`state/sink.log`，已归档为 `…_evidence/t05/sink-startup-failure.log`）：

```text
sink_service/main.py:52  run_sink_service → read_snapshot
sink_service/infrastructure/config_io.py:141 → validate_snapshot:88
sink_service/application/config.py:537 → _validate_delivery:311 → require_keys
sink_service/domain/config.py:88 → ConfigurationError: unknown=['conversion']
```

**`T05_AGC = FAIL`、`T05_AVC = FAIL (NOT_RUN)`、`T05_PFR = FAIL (NOT_RUN)`、`T05_D_RECOVERY = FAIL (NOT_RUN)`**
（证据 `…_evidence/t05/`）

### 5.4 依赖缺口结论（按任务 §三 五步）

1. **定位**：`prepare_t04_unified.py:554` / `prepare_t05_unified.py:109` 为 `fault_status` 生成
   `conversion: int01_to_bool` → 校验链 `config_io.read_snapshot → application/config.py::_validate_delivery`
   （`require_keys` 只允许 `source_device_id/source_point_id/variable_id`）→ 未知键 `conversion`。
   运行时同一链位于 `sink_service/main.py:52`，**测试与生产共用**，故 live 栈 Sink 必然启动失败。
   上游 CLI 报错 `managed service does not own its gRPC listener` 是 Sink 进程秒退的**次生症状**
   （`src/cli/main.py` 候选未改动）。
2. **是否 DCEMS 必要依赖**：**是**。F1 端到端要求 `fault_status 0/1 → bool` 抵达目标 Gateway 与 DCEMS
   （`test_t04_f1f2f3_live.py::test_f1_fault_status_zero_one_converts_end_to_end`，基线 `False`、跳闸后 `True`）；
   `test_t04_unified_config.py:178` 与 `test_t05_unified_config.py:88` 断言该键必须存在。
3. **未恢复整批 Sink/Storage 代码**：候选 `src/sink_service/`、`src/storage_service/` 与 main 完全一致。
4. **无合法测试/Fixture 修复**：从 prepare 脚本删除 `conversion` 会直接违反 F1 断言（放宽断言取得 PASS 被禁止），
   且 DCEMS 测试文件与原分支的逐字节一致性是范围完整性判据。
5. **生产代码依赖 → 返回 ChatGPT**。原分支支撑该功能的**最小必要生产改动 = 3 个 Sink 文件**：

   | 文件 | 改动 |
   |---|---|
   | `src/sink_service/application/config.py` | `_validate_delivery` 放行可选 `conversion`，且仅允许 `int01_to_bool` |
   | `src/sink_service/infrastructure/realtime_runtime.py` | 收集 `conversions`，注入 `GatewayOutput` 与配置签名 |
   | `src/sink_service/infrastructure/adapters/outbound/gateway.py` | `write_batch` 中 `_target_value()` 应用 `int01_to_bool`（非法值拒绝并 `GATEWAY_CONVERSION_INVALID`） |

   这 3 个文件属于 **Sink 专题生产代码**，在批准的 8 文件允许清单之外；是否纳入候选、
   是否连带批准原分支其余 Sink 改动（`output_pool` / `realtime_delivery` / `reliable_runtime` 等，
   可能存在尚未暴露的第二层依赖），**由 ChatGPT 裁定**，本轮不擅自合入。

**`DEPENDENCY_GAP = FOUND（阻断 T04/T05）`**

## 6. 合并前检查 — **PASS**

```text
git fetch origin main        → main 仍为 141ac2b7（与验收开始时一致）
git merge-tree origin/main HEAD → exit 0，无 CONFLICT / 无冲突标记
git diff --name-only origin/main...HEAD → 661 文件，与 §2 范围一致，未扩大
```

- **P-5/P-6 保留**：`EmsDispatcher.java:286`（`emsGridDispatchAct`→`emsAvcFeedback`）等厂商缺陷仍为 OPEN，
  候选未改 `third_party/`，未改厂商源码。
- **Hz→kW 边界**：`FREQUENCY_TO_TARGET = NOT_VERIFIED`；`FREQUENCY_CONTROL_OWNERSHIP = VERIFIED`
  （原厂契约接收外部 kW 目标 `emsFreDst`/`emsDeltapValue`，Hz→kW 属上游调频控制器）。
  本轮**未**以人工写入 kW 目标声称频率闭环已验证。
- **VENDOR_IMMUTABILITY = PASS**：`sha256sum -c MANIFEST.sha256` 133 项全 OK；`git diff origin/main...HEAD -- third_party/` 为空。

**`MAIN_MERGE_COMPATIBILITY = PASS`**

## 7. 资源清理 — **PASS**

| 资源 | 状态 |
|---|---|
| dcems compose 容器/网络 | 0 残留（T03 `dcems-wtg-control`、T04/T05 `dcems-t04/t05*` 均已 down） |
| dcems 卷 | 0 残留（T03 5 卷按精确项目标签删除；T04/T05 卷随 `--down` 删除） |
| 业务端口 | `15431/15433/15531/18453/52051/52061/52073/52074/52152/52161/52173/52174/15121/15221/15321/15491/14223` 全部释放 |
| 共享 NATS `14222` | 保留（验收开始前既有的线下测试基础设施，按惯例不删） |
| 本轮专用 NATS `14223` 容器 | 已删除 |
| wind-hub 业务进程 | 无残留 |

**`RESOURCE_CLEANUP = PASS`**

## 8. 最终裁决

| 门禁 | 裁决 |
|---|---|
| SCOPE_ISOLATION | **PASS** |
| SHARED_DEPENDENCY_REVIEW | **PASS**（8+8 逐项核对；另有清单外依赖缺口见 §5.4） |
| DEPENDENCY_GAP（附加项） | **FOUND — Sink `conversion` 生产依赖，阻断 T04/T05** |
| STATIC_GATES | **PASS**（5+6 项 ruff 与 1 个 CLI e2e 为 main 既有 `UNRELATED`） |
| SHARED_MODULE_REGRESSION | **PASS**（266 + 98 + 107 passed） |
| T03_REGRESSION | **PASS**（6 + 4 passed，无 skip） |
| T04_REGRESSION | **FAIL**（check 阶段依赖缺口；F1F2F3 同因 NOT_RUN） |
| T05_AGC | **FAIL**（`--up` sink 启动失败，数值门禁 NOT_RUN） |
| T05_AVC | **FAIL（NOT_RUN，同因阻断）** |
| T05_PFR | **FAIL（NOT_RUN，同因阻断）** |
| T05_D_RECOVERY | **FAIL（NOT_RUN，同因阻断）** |
| VENDOR_IMMUTABILITY | **PASS** |
| RESOURCE_CLEANUP | **PASS** |
| MAIN_MERGE_COMPATIBILITY | **PASS** |
| **READY_TO_MERGE** | **NO** |

### 未关闭缺陷

| ID | 状态 |
|---|---|
| P-5 | OPEN（厂商）：AVC 反馈写错变量 |
| P-6 | OPEN（厂商）：沿用既有第三方风险 |
| 本轮新增 | DCEMS 必要的 Sink `conversion` 生产依赖未纳入候选（§5.4），需 ChatGPT 裁定 |

## 9. 交付

| 项 | 位置 |
|---|---|
| 本报告 | `docs/audit/dcems_scoped_final_acceptance_20261129.md` |
| 脱敏证据 | `docs/audit/dcems_scoped_final_acceptance_20261129_evidence/{static,t03,t04,t04-f1f2f3,t05,merge}/` |
| 测试 SHA | `22a2bb95ba3897de5118c5c8c8999acdbf4f3afc` |
| 目标 SHA | `233e4922e5e9291a6bee60d3ba56635985157153` |

## 10. 给 ChatGPT 的最终返回

1. **测试 SHA / 最终 HEAD**：`22a2bb95ba3897de5118c5c8c8999acdbf4f3afc`（目标 `233e4922` + 范围内 format 修复）
2. **PASS**：SCOPE_ISOLATION、SHARED_DEPENDENCY_REVIEW、STATIC_GATES、SHARED_MODULE_REGRESSION、
   T03_REGRESSION、VENDOR_IMMUTABILITY、RESOURCE_CLEANUP、MAIN_MERGE_COMPATIBILITY
3. **FAIL**：T04_REGRESSION、T05_AGC、T05_AVC、T05_PFR、T05_D_RECOVERY —— 全部同一根因
4. **依赖缺口**：Sink `conversion: int01_to_bool`（3 个 Sink 生产文件的最小必要改动，详见 §5.4 表）
5. **需裁定**：是否将该最小 Sink 改动（或原分支其余 Sink 改动）纳入候选后重跑 T04/T05；
   在裁定前 `READY_TO_MERGE = NO`
6. **频率→目标**：`FREQUENCY_TO_TARGET = NOT_VERIFIED`（归上游调频控制器，非 DCEMS 阻断项）
7. **未关闭厂商缺陷**：P-5、P-6
8. **未执行**：main 合并、PR、rebase、force push —— 按要求全部未做
