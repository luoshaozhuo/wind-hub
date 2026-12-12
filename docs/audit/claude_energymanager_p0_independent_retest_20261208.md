# EnergyManager P0 生产缺陷独立复测报告

- 审查日期：2026-12-08
- 判定依据：冻结设计 v2_23 §8.2/§8.8/§8.8.3 + 独立数学推导；不以生产代码输出为预期值。

## 1. Git

```text
起始 HEAD   32d0b32d3da648871bfaac698fe1c5580a610ead（= P0 交接 HEAD，origin 一致）
修复前      73f9e246d8ec4bc61e09454ae52994339e04ea52
最终 HEAD   （本报告提交 SHA）
新增提交    （P0 专项测试 + lint 收口 + 本报告）
工作分支    feat/frozen-design-implementation-20261207
冻结设计 Blob SHA 前后核对（全部一致，零设计改动）：
  EM v2_23=a2f782c1…、Common=e4337fb0…、Configuration=d50b0227…、
  总体=29663d05…、模板=9a8ce8de…
P0 差异     5 提交 / 3 文件 +42/−15（allocation_planner +15、optimization ±20、power_allocation ±22）
```

## 2. 三个生产文件差异审核（逐 Commit）

| 文件/提交 | 审核结论 | 证据 |
|---|---|---|
| `allocation_planner.py`（6904719a8、2dd5e6d34）权重投影 | **符合设计** | 仅过滤"已知但本轮不参与"设备；未知设备权重 `PlanningError("unknown devices")`；缺失参与设备权重 `PlanningError("missing participating devices")`；投影后逐参与设备重新关联；仅 Objective 策略生效。未静默接受未知/缺失、无回退、无新接口 |
| `optimization.py`（94a2c29d7、32d0b32d3） | **符合设计** | `assert eta is not None` → 显式 `isfinite` 校验；`cast(float, unit.rated)` → 逐设备显式 None/finite/positive 收窄（`verified_rated` 列表）；异常均为 `OptimizationError` 显式拒绝 |
| `power_allocation.py`（75e874d18） | **符合设计** | RATED/AVAILABLE 权重路径删除 `cast`，None 显式拒绝（"不得将 None 转换为零"）；未放宽任何物理约束 |
| 全局 | ✓ | 无算法范围扩大、无重复实现、无默认容量猜测、Registry/Planner/OutputPipeline 结构未破坏 |

附注（P3 观察，非本轮缺陷）：plan 层将算法异常统一包装为 `PlanningError("allocation strategy or verification failed")`，但以 `from exc` 保留 `__cause__` 原因链（非静默吞没）；§8.8.2 的结果级"超时/数值失败"状态区分在 `AllocationSolution.diagnostics` 面已有，建议后续将原因摘要带入 message。

## 3. P0-01 优化权重专项（15 变体，完整 `AllocationPlanner.plan()` 链路）

测试：`tests/energy_manager/test_p0_regressions.py`（33 例，33 PASS）。主算例独立推导：min (P_A−20)²+2(P_B−30)² s.t. P_A+P_B=80 → **P_A=P_B=40 kW**，固定贡献 C=10 kW 计入全场，总量 90、剩余偏差 0，C 权重 3 不导致拒绝。

| 编号 | 场景 | 结果 |
|---|---|---|
| P0-W01 | 全部参与 | PASS（水位法 35/45 独立值） |
| P0-W02 | 部分退出参与 | PASS（权重正确过滤，40/40） |
| P0-W03 | 转只读 | PASS（可信贡献=实测 10，不清零） |
| P0-W04 | 故障设备 | PASS（排除远程分配、贡献保留 12；无可信测量时 `PlanningError` 拒绝而非填零） |
| P0-W05 | 就地设备 | PASS（setpoint=None、`NO_CONTROL_AUTHORIZATION`、贡献 30） |
| P0-W06 | 零参与设备 | PASS（feasible=20、unmet=70，不伪报达标） |
| P0-W07 | 缺参与设备权重 | PASS（拒绝） |
| P0-W08 | 未知设备权重 | PASS（拒绝） |
| P0-W09 | 权重顺序变化 | PASS（结果不变） |
| P0-W10 | 零权重 | PASS（零成本吸收调节 A=50/B=30，守恒） |
| P0-W11 | 负权重 | PASS（拒绝） |
| P0-W12 | NaN/Inf 权重 | PASS（拒绝） |
| P0-W13 | 重复设备 ID | PASS（拒绝） |
| P0-W14 | 优化器超时 | PASS（无有效候选；`__cause__` 保留 time budget 语义） |
| P0-W15 | 输出不守恒 | PASS（统一校核拒绝） |

## 4. P0-02 Optional 数值安全

测试 9 例（None/0/负/NaN/Inf/极值矩阵）：RATED/AVAILABLE 缺容量显式拒绝（不转零）✓；非有限容量在实体边界拒绝 ✓；BALANCED_LOADING 对 rated None/NaN/0 与 eta None/NaN/±Inf 显式 `OptimizationError` ✓；极大/极小容量结果全有限、无 TypeError 逃逸 ✓；无 `cast()` 掩盖 ✓。

**`python -O` 断言专项**（实测命令 `python -O -m pytest -q tests/energy_manager/test_optimization_objectives.py tests/energy_manager/test_p0_regressions.py`）：**47 passed**——断言关闭后参数校验行为不变（修复后的校验路径无 `assert`）✓。

## 5. P0-03 独立数值复算

新增 5 例边界复算：零参与（feasible=固定贡献、residual=差额）、能力饱和+缺额（residual=90=200−110）、极端权重比例 1e-9:1（守恒、零成本吸收）、迭代上限（不足时显式失败或守恒）、端到端功率平衡（Σ设定值=feasible、feasible+unmet=requested）。原有 48 项独立复算**数学预期值零修改**全绿（LP 顶点/QP 水位/两机算例 35/45 等保持）。

## 6. 静态检查对比

| 检查 | 基线（73f9e246d） | 本轮 | 拆分/P0 新增 |
|---|---|---|---|
| `mypy src` | 51/10 文件 | **51/10 文件**（分布一致）；P0 三文件 **0 错** | **0** |
| `float(None)` 风险 | 疑似 4 处 | **已消除**（显式收窄后 power_allocation/optimization 零 mypy） | — |
| `ruff check` | 既有债 | 既有债（新测试 4 处已修净） | **0** |
| `ruff format` | 既有债 | 38 文件（既有债口径） | **0** |
| compileall / import-linter | 0 / 0 | 0 / 0 | **0** |
| `pytest --collect-only` | — | tests/energy_manager 收集正常 | — |

## 7. 测试与回归

| 范围 | 基线 | 本轮 | 结果 |
|---|---|---|---|
| 48 项独立复算 | 48/48 | **48/48**（预期值零修改） | PASS |
| P0 专项新增 | — | **33/33** | PASS |
| python -O 专项 | — | **47/47** | PASS |
| EnergyManager 全模块 | — | 48 项复算 + 33 P0 例 + 既有套件全绿 | PASS |
| 相关模块回归（energy_manager+configuration+contracts+core+cross_module） | 908 passed | **941 passed（=908 基线+33 新增）/ 1 skipped / 3 xfailed / 1 failed**，零新增失败 | PASS |
| DCEMS 既有失败 | UNRELATED | **复证 UNRELATED**：本轮 diff 零相关文件，断言止于 main@70fc81927（2026-12-03） | 不计本轮 |

## 8. 缺陷与修复

| 缺陷 ID | 文件 | 级别 | 根因 | 修复 | 复测 |
|---|---|---|---|---|---|
| TEST-01 | test_p0_regressions.py | TEST_DEFECT | 我方夹具缺 `q_physical`/7 个 controllable 状态信号；W14 未考虑 plan 层包装消息 | 夹具补全、W14 改"拒绝+原因链"双层断言 | 33/33 |

**本轮未发现生产缺陷**：P0 修复三文件与冻结设计逐条相符，权重投影/Optional 安全/数值边界全部达到设计要求。

## 9. 未解决问题

- plan 层统一包装消息不透出超时/数值失败分类（P3，有 `__cause__` 保底）；建议后续将原因摘要纳入 message 或 ChannelPlan.diagnostics。
- 既有静态债（watch_hub 20、runtime_config 10 等 mypy 51、format 38 文件）与完整 E2E 阻断继续按总验收台账管理。

## 10. 最终裁决

```text
P0_WEIGHT_PROJECTION = PASS
P0_OPTIONAL_CAPACITY = PASS
P0_OPTIMIZATION_SAFETY = PASS
P0_PLANNER_INTEGRATION = PASS

INDEPENDENT_NUMERICAL_TEST = PASS
EM_REGRESSION = PASS
RELATED_REGRESSION = PASS

NEW_STATIC_ERRORS = 0
FROZEN_DESIGN_UNCHANGED = YES

EM_P0_ACCEPTANCE = PASS
READY_FOR_CORE_IMPLEMENTATION = YES
```
