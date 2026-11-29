# wind-hub DCEMS 独立集成最终复测与合并准入（2026-11-29）

> 验证 ChatGPT 的 Sink `conversion: int01_to_bool` 修复，完成静态、Sink 回归与 T03～T05 真实联测。
> **不创建 PR、不合并 main、不 rebase / force push、不改第三方 DCEMS 发布包。**

## 1. Git 基线

| 项目 | 值 |
|---|---|
| 分支 | `integrate/dcems-scoped-20261129` |
| 任务目标 HEAD | `181161d8ae9c49f58d38243d0f143e7b669816be` |
| **测试源码完整 SHA = 最终 HEAD** | **`9d31d915b1e3c88cfb8192c71ec538040539a804`**（= 目标 + 2 个测试侧范围修正提交，见 §2.3） |
| origin/main | `141ac2b78b83d2fbf49da71147358e7393d165cd`（首尾两次 fetch 均未变化） |
| 工作树 | 仅本报告与证据（`run/` 为 gitignore 运行区） |

全部 live（T03/T04/T05）均在 `9d31d915` 下实际执行；无历史日志替代。

## 2. 生产代码审查

### 2.1 三个 Sink conversion 生产文件 — **PASS**

| 检查项 | 结论 |
|---|---|
| 可选 `conversion` 仅支持 `int01_to_bool` | ✅ `application/config.py::_validate_delivery` 放行可选键后立即校验字面值，其他值抛 `unsupported conversion` |
| 输入严格 `type(value) is int` 且 `∈ {0,1}` | ✅ `gateway.py::_target_value`：`type(value) is not int or value not in (0,1)` 即 `ValueError` |
| 拒绝 `2 / -1 / float / bool / 字符串` | ✅ 单测参数化覆盖 `[-1, 2, 0.0, 1.0, True, False, "0", "1", None]`（`bool` 因 `type() is int` 不成立被拒） |
| 非法值不得标记 delivered | ✅ 非法样本仅入 `rejected/settled/permanent`，不入 `delivered`；部分批次测试断言坏点不写入、好点照常交付 |
| 必须产生 `GATEWAY_CONVERSION_INVALID` | ✅ 无有效更新分支与最终返回均按 `rejected` 置该错误码 |
| 同批次合法数据仍可交付 | ✅ `test_partial_batch_never_marks_invalid_sample_delivered`：`delivered==(1,)`，请求仅含合法变量 |
| 规则变化改变输出池配置签名 | ✅ `realtime_runtime.py` 写入 `config_signature["gateway_conversions"]`；单测断言带/不带 conversion 签名不同、适配器 `_conversions` 不同 |
| 解析 / 组装 / 输出接口一致 | ✅ `config_io → _validate_delivery`（放行+校验）→ `SinkOutputPool._build`（收集+签名+注入）→ `GatewayOutput._target_value`（应用），唯一生产调用点 `realtime_runtime.py:79` |
| 无其他 Sink/Storage/Kafka 改动 | ✅ 本轮 diff 仅 6 文件（3 生产 + 1 单测 + 2 审计门禁）；全量相对 main 707 文件 = DCEMS 687 + 允许清单 11 生产 + 9 测试 |
| 无废弃接口 | ✅ `conversions` 为带默认值的新参数，`BatchOutcome.permanent` 为既有字段；无遗留旧签名调用方 |

`permanent` 语义核对：`reliable_policy` 要求 `permanent ⊆ settled − delivered` 且非 Kafka 路径 —— Gateway 为 realtime，转换拒绝索引满足该不变式；实时引擎对 `settled−delivered` 记入 `_skipped`，同值样本在变化前不会重发（无忙重试）。

### 2.2 单测与审计门禁文件 — **PASS**

- `tests/sink_service/unit/test_gateway_value_conversion.py`：18 passed（转换、拒绝、编码、部分批次、配置接受/拒绝、签名）。
- `audit_scoped_integration.py`：允许清单扩为 11 生产 + 9 测试（含 3 Sink conversion 文件与 1 个单测），注释更新；`test_audit_scoped_integration.py` 断言同步（`shared_files==5` 中的转换组、`out_of_scope` 增列 `realtime_delivery.py`）。

### 2.3 本轮测试侧修复（`c25635e8` → `9d31d915`，均在批准范围内）

1. `c25635e8`：曾迁移共享 `_stage1_fixtures`（Service schema 6 等）——**范围审计判 FAIL（该文件不在批准清单），已回退**。
2. `9d31d915`：改为在 `test_gateway_value_conversion.py` **自包含**构造现行契约快照（Service schema 6、`dedup_key=batch_id`、Kafka 模板 schema 2、内联 `gateway_realtime` 模板），共享 fixture 还原至目标 SHA。范围审计恢复 `SCOPE_INTACT`。

未放宽任何断言、未新增 skip；未改生产代码。

## 3. 静态与 Sink 专项

| 命令 | 结果 |
|---|---|
| `ruff check src tests` | **5 errors**：全部位于 `storage_service` 3 文件；origin/main 同命令（`git show \| ruff check --stdin-filename`）逐文件复现 1+1+3 → **`BASELINE_UNRELATED`**（证据 `static/ruff-baseline-unrelated.txt`） |
| `ruff format --check src tests` | **6 个文件**待格式化；origin/main 同命令全部 `REFORMAT(main)` → **`BASELINE_UNRELATED`**；候选新增/修改的 4 个 conversion 文件 ruff 全绿 |
| `mypy src` | **PASS**：no issues in 483 files |
| `lint-imports` | **PASS**：22 kept, 0 broken |
| conversion 专项选择集（任务命令） | **PASS：41 passed**（含 t04/t05 config、审计门禁；`unknown=['conversion']` 相关断言全绿） |
| `pytest tests/sink_service/unit` | 83 failed / 442 passed；失败集合与 main **逐条完全相同（comm 双向差集=0，新增=0）** → 全部 `BASELINE_UNRELATED`（main 同命令 83 failed/424 passed 复现） |
| `pytest tests/sink_service/component` | 46 failed / 24 passed；与 main **逐条相同（46/46，新增=0）** → `BASELINE_UNRELATED` |
| `pytest tests/industrial_gateway` | **PASS：235 passed**（main 226 + DCEMS 共享回归新增 9，全绿） |
| `pytest tests/core/protocol/modbus` | **PASS：62 passed**（main 41 + 新增 21，全绿） |
| `pytest tests/third_party/dc_ems -k "not live"` | **PASS：114 passed, 1 skipped**（既有"根未准备"守卫） |

`BASELINE_UNRELATED` 根因（main 既有，候选按范围约束不修改）：`tests/sink_service/_stage1_fixtures.py` 仍产出 `config_io` 已拒绝的旧契约（Service schema 2≠6、Kafka 模板 1≠2、`dedup_key sample_id`≠`batch_id`）。完整 main 复现清单见 `static/baseline-unrelated-pytest.txt`。

**`STATIC_GATES = BASELINE_UNRELATED`**（候选自身命令全绿；失败命令未伪报 PASS）

## 4. `unknown=['conversion']` 彻底消失验证 — **PASS**

| 层级 | 证据 |
|---|---|
| 配置契约 | 任务选择集 41 passed（含 `test_config_accepts_optional_explicit_conversion` 等） |
| T04 `--check` | **7 passed**（上一候选在此报 `deliveries.dcems_wtg01.mapping[4]: unknown=['conversion']`） |
| 运行时启动 | T04/T05 `service start sink` **SUCCESS**；上一候选 Sink 秒退（`managed service does not own its gRPC listener` 次生症状）不再出现 |
| F1 端到端 | 通过轮次中 `fault_status 0/1 → int01_to_bool → device_fault_active → DCEMS f/t` 全链成立 |

## 5. 真实联测（全部在 `9d31d915`）

### 5.1 T03 — **PASS**

全新隔离根 `run/dcems-t03-final` + 专用 JetStream NATS `127.0.0.1:14223`（`COMMAND_AUDIT` 已建）+ 15 互异 token。

| 项 | 结果 |
|---|---|
| 就绪 | `READY web=True tables='26'`；GenLicense 172 位 |
| `test_wtg_dcems_server_live.py` | **6 passed** |
| chain + physics live | **4 passed** |
| skip | 无（编排拒绝 skip，exit 0） |
| `tested-sha.txt` | `9d31d915…` |

**`T03_REGRESSION = PASS`**

### 5.2 T04 — **FAIL（F1/F2/F3 间歇失败，根因已定位）**

```text
bash run/dcems-final-t04-run.sh --run → exit 1（F1F2F3 段）
```

| 阶段 | 结果 |
|---|---|
| `--check` | **7 passed**（conversion 契约通过） |
| 就绪门 | `READY tables='10' rows='10' frames=690 http=True` |
| `test_t04_unified_live.py`（十机九测点、FC03/FC04、单机有功/无功、鉴权越限、断连恢复） | **13 passed，0 skip** |
| `test_t04_f1f2f3_live.py` | **2 failed**：F3 line50 `delivery dcems_wtg01 did not reach STOPPED: FAILED`；F1 line153 `BAD != GOOD`（F3 未恢复 → 级联） |

**复测矩阵（同 SHA、全新隔离栈）**：`2 failed → 2 failed → 2 passed`（3 次中 2 失败），**间歇性**；通过轮次证明 conversion/F1 链本身完好。

**根因（代码级，详见 `evidence/diagnosis/f3-stop-flake-root-cause.md`）**：

1. `output_pool.py::_physical_key` 对 gateway 只取 `(kind, endpoint)` —— T04/T05 十个 Sink 共享 `127.0.0.1:52075` → **十 Delivery 共享同一 `_PhysicalQuota`**（`tasks` 与 `unsafe` 均在共享对象上）。
2. 候选 `release()` 检查 `current.physical.tasks`（含**兄弟 Delivery 在途写**）→ 任一兄弟在途即 `unsafe=True` → `ConfigurationError("cancelled native Sink I/O requires external fencing")` → `actual_state=FAILED`。
3. 原开发分支已修（`output_pool.py` 改为仅检查本 Sink 自有 `tasks` 集合），候选未携带该文件 → **新的真实运行依赖**。
4. 辅证：手动 `cli sink stop` 两次恰落空闲窗口得 `STOPPED/last_error=""`（`evidence/diagnosis/`），与竞态量级一致。

**`T04_REGRESSION = FAIL`**

### 5.3 T05

原编排 `run/dcems-final-t05-run.sh` 在 AGC 相 D 阶段失败后 emergency-down 中止；AVC、PFR 两阶段用**与原编排逐段相同的逻辑**（`run/t05-avc-pfr-phases.sh`，仅拆出 phase2/phase3）独立补跑，全部基于当前 SHA 实测：

| 门禁 | 结果 | 实测数据 |
|---|---|---|
| **T05_AGC** | **PASS** | target **900 kW**，plant **938.61 kW**（±150 内），10×FC16@41557、10 Commander，`automatic_control_verified=true`，无人工 setParam（`evidence/t05/agc-key/factory-agc.json`） |
| **T05_AVC** | **PASS** | target **200 kvar**，plant **200.0 kvar**，10×FC16@41555，`automatic_control_verified=true`；`avc_feedback_p5=NOT_VERIFIED_VENDOR_OPEN`（P-5 保留） |
| **T05_PFR** | **PASS** | Proface 证明校验通过、`15491` 监听就绪；industrial target **950 kW** → plant **984.83 kW**（±150 内），10×FC16+10 命令，`pfr_control_verified=true`，`mode_restored_to_false=true` |
| **T05_D_RECOVERY** | **FAIL** | `test_t05_d_single_delivery_stale_station_and_recovery`：`dcems_wtg02 never became STOPPED`（与 T04 F3 同根因；共享 `physical.unsafe` 被置位后十机受累）；`test_t05_d_gateway_disconnect_isolated_and_restored`：`_check_other_nine` 首机 `BAD/STALE`（级联）→ 编排中止，AVC/PFR 随后独立补跑 |

`FREQUENCY_TO_TARGET = NOT_VERIFIED`（`frequency_to_target_algorithm_verified=false`，未冒充已验证）；Hz→kW 属上游频率控制器，非 DCEMS 缺陷。

### 5.4 新增真实运行依赖 — 最小文件级整改建议（不恢复整批生产代码）

| 优先级 | 文件 | 必要性 |
|---|---|---|
| **必须** | `src/sink_service/application/output_pool.py` | 共享 endpoint 场景下兄弟在途写触发误栅栏（约 +11/-4 行：本 Sink 自有 `tasks` 集合，`_finish/release` 只看自己的写）。**没有它 F2/F3 与 T05-D 的 Delivery STOP/START 间歇 FAILED，且污染共享 `physical.unsafe` 影响其余九机**。 |
| **建议一并** | `src/sink_service/application/realtime_delivery.py` | `stop()` 给 `settle()` 加 `io_wait_timeout_ms` 超时；`start()` 在上次 stop 未收尾（`_stopping=True`）时先补清理（否则 FAILED 后 F2 start 抛 `previous Delivery stop has not safely settled`）；附 start/stop 日志。 |
| 不需要 | `infrastructure/config_io.py`（纯 format）、`infrastructure/reliable_runtime.py`（仅日志） | 非本失败路径 |

判定依据：`test_t04_f1f2f3_live.py`、`test_t05_reliability_live.py`、编排脚本与原分支**逐字节一致**；候选与其唯一功能差异即 Sink 文件集。按规则**未擅自合入生产代码，交 ChatGPT 裁定**。

## 6. 合并范围与兼容性

```text
git fetch origin main            → 141ac2b7（未变化）
audit_scoped_integration         → SCOPE_INTACT 707（scoped 687 + 共享 11 + 关联测试 9，rejected=[]）
git merge-tree origin/main HEAD  → exit 0，无冲突标记
```

- 无其他 Sink 重构：候选 Sink 改动仅 3 个 conversion 文件（其余 Sink/Storage 与 main 逐字节一致）。
- 无 Storage/Kafka 生产变更：`git diff origin/main...HEAD -- src/storage_service configs/templates/sinks` 为空。
- 第三方不可变：`third_party/` 相对 main 零改动；`sha256sum -c MANIFEST.sha256` **133 项全 OK**。
- P-5/P-6 继续保留为厂商缺陷（AVC `avc_feedback_p5=NOT_VERIFIED_VENDOR_OPEN`）。

**`MAIN_MERGE_COMPATIBILITY = PASS`、`VENDOR_IMMUTABILITY = PASS`**

## 7. 资源清理 — **PASS**

| 资源 | 状态 |
|---|---|
| compose 容器/网络 | 0 残留（仅保留本轮开始前既有的共享 `dcems-t05-nats@14222`） |
| 项目卷 | 按精确 `com.docker.compose.project` 标签删除 25 个（dcems-t04/t05/t05-avc/t05-pfr-final/wtg-control），`docker volume ls \| grep dcems` 为空 |
| 业务端口 | 18453/520xx/151xx/152xx/153xx/154xx/521xx/14223 全部释放 |
| 本轮专用 NATS `14223` 容器 | 已删除 |
| wind-hub 业务进程 | 无残留 |

**`RESOURCE_CLEANUP = PASS`**

## 8. 最终裁决

| 门禁 | 结果 |
|---|---|
| SCOPE_ISOLATION | **PASS**（SCOPE_INTACT 707） |
| SINK_CONVERSION_CODE_REVIEW | **PASS**（§2.1 十项全过） |
| SINK_CONVERSION_UNIT | **PASS**（18 conversion 单测 + 41 选择集） |
| SINK_COMPONENT_REGRESSION | **PASS**（零新增失败；46 failed 与 main 逐条相同 → `BASELINE_UNRELATED`） |
| STATIC_GATES | **BASELINE_UNRELATED**（ruff 5+6 项 main 同命令复现；mypy/lint/选择集绿；未伪报 PASS） |
| SHARED_MODULE_REGRESSION | **PASS**（IG 235、modbus 62、DCEMS 非 live 114、选择集 41） |
| T03_REGRESSION | **PASS**（6+4，0 skip） |
| T04_REGRESSION | **FAIL**（live 13 PASS；F1F2F3 三轮 2f/2f/1p 间歇失败，根因=output_pool 误栅栏依赖缺口） |
| T05_AGC | **PASS**（900 → 938.61 kW） |
| T05_AVC | **PASS**（200 → 200.0 kvar） |
| T05_PFR | **PASS**（950 → 984.83 kW，模式退出，Proface 输入验证） |
| T05_D_RECOVERY | **FAIL**（stop 未达 STOPPED + 其余九机级联 STALE，同根因） |
| RESOURCE_CLEANUP | **PASS** |
| VENDOR_IMMUTABILITY | **PASS** |
| MAIN_MERGE_COMPATIBILITY | **PASS** |
| **READY_TO_MERGE** | **NO** |

### 结论摘要

1. **ChatGPT 的 conversion 修复验证通过**：`unknown=['conversion']` 在配置、启动、F1 端到端三层彻底消失；T04 live 13、AGC/AVC/PFR 全部实测通过。
2. **发现第二个真实运行依赖**：`src/sink_service/application/output_pool.py`（+ 建议 `realtime_delivery.py`），阻断 T04 F1F2F3 稳定性与 T05-D，**最小文件级建议已给出，未擅自合入**。
3. 静态与共享回归对 main **零新增失败**；`BASELINE_UNRELATED` 项均附 main 同命令复现证据。

## 9. 交付

| 项 | 位置 |
|---|---|
| 本报告 | `docs/audit/dcems_scoped_sink_final_acceptance_20261129.md` |
| 脱敏证据 | `docs/audit/dcems_scoped_sink_final_acceptance_20261129_evidence/{static,t03,t04,t04-f1f2f3,t05,t05-avc-pfr,diagnosis,merge}/`（948K，95 文件，无令牌/授权码） |
| 测试 SHA = 最终 HEAD | `9d31d915b1e3c88cfb8192c71ec538040539a804` |
| 任务目标 SHA | `181161d8ae9c49f58d38243d0f143e7b669816be` |

## 10. 给 ChatGPT 的最终返回

1. **测试 SHA / 最终 HEAD**：`9d31d915b1e3c88cfb8192c71ec538040539a804`
2. **conversion 修复**：**验证通过**（配置/启动/F1 全链，`unknown=['conversion']` 消失）
3. **PASS**：SCOPE_ISOLATION、SINK_CONVERSION_CODE_REVIEW、SINK_CONVERSION_UNIT、SINK_COMPONENT_REGRESSION（BASELINE_UNRELATED 附证据）、SHARED_MODULE_REGRESSION、T03、T05_AGC、T05_AVC、T05_PFR、RESOURCE_CLEANUP、VENDOR_IMMUTABILITY、MAIN_MERGE_COMPATIBILITY
4. **FAIL**：T04_REGRESSION（F1F2F3 间歇）、T05_D_RECOVERY —— 同一根因
5. **新依赖缺口（需裁定）**：`output_pool.py` 必须；`realtime_delivery.py` 建议一并（§5.4，最小改动，未擅自合入）
6. **BASELINE_UNRELATED**：ruff 5+6 项、sink unit 83/component 46（与 main 逐条一致，main 同命令复现）
7. **P-5/P-6**：厂商缺陷继续保留；`FREQUENCY_TO_TARGET=NOT_VERIFIED`（上游范围）
8. **未执行**：main 合并、PR、rebase、force push
