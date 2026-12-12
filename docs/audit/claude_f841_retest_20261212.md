# wind-hub F841 整改后独立复测报告

- 执行：Claude Code（独立复测与代码审查，不参与功能编码）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- **目标 HEAD：`1e2f7366e9a5f8d06dc2f27185d8659264745b4b`**（本地=远端复核一致、工作树起始干净）
- 验收基线：`e38ed73eb5f8b59d9ac51823e4709f32de5b40b2`
- 整改区间：3 提交 / **仅 2 文件**（`tests/cross_module/prepare_control_world.py` +3−1、`tests/industrial_gateway/control/test_control_wiring_supply.py` +45）
- 证据：`docs/audit/f841_retest_20261212_evidence/`
- 权限遵守：未修改生产逻辑/测试逻辑/Fixture 语义/冻结设计/发行工件；仅 1 文件机械格式修复（三连空行，formatter 稳定化残余）；未建 PR/未合并/未发布

## 1. F841 整改 Diff 审查

```python
-    wtg_source = next(item for item in base_scenario["devices"] if item["device_id"] == "WTG_SIM01")
+    if not any(item["device_id"] == "WTG_SIM01" for item in base_scenario["devices"]):
+        raise ValueError("WTG_SIM01 is missing from the source Generator scenario")
```

- **无 `noqa`、无规则关闭、无忽略扩大**（`git diff` 全量审查确认）；守卫未删除且语义增强（原 `StopIteration` 无诊断 → 显式 `ValueError` + 可诊断信息）；
- 位置仍在任何测试业务记录创建之前（`task_data_generator`/twin 表写入均在守卫之后）；
- Diff 边界严格限于 F841 直接相关两文件 ✓；docs/design 0 改动 ✓。

## 2. F841 六不变量核验（独立探测 + 提交测试）

| # | 不变量 | 结果 | 证据 |
|---|---|---|---|
| 1 | 无未使用变量 `wtg_source` | **PASS** | 模块源码 `wtg_source` 出现次数=0；ruff check **0 error** |
| 2 | 源场景含 WTG_SIM01 正常供给 | **PASS** | `test_real_release_schema_on_disposable_copy` 新增断言（wind-plant-modbus 场景 devices==[WTG_SIM01]）+ 独立供给链 clean exit（supply_chain.log） |
| 3 | 空设备列表 → 明确 ValueError | **PASS** | 独立探测：`ValueError: WTG_SIM01 is missing from the source Generator scenario` ✓ + 提交负向 `[()]` 绿 |
| 4 | 仅其他设备 → 同样拒绝 | **PASS** | 独立探测同消息 ✓ + 提交负向 `[('WTG_ADS_SIM',)]` 绿 |
| 5 | 缺失设备不创建测试业务记录 | **PASS（披露一项语义细节）** | 提交测试断言 `total_changes` 零变化（其夹具预置 meta 别名行）；独立探测：**业务表零写入**（task_data_generator 计数不变），但最小人工 schema（无预置别名）下函数会在守卫前写入 1 条 meta_protocol_datatype 词表别名（非业务记录；真实调用方事务回滚覆盖，真实发行副本回滚后计数不变）。语义细节如实披露，不构成业务记录泄漏 |
| 6 | 非删除守卫/noqa/关规则 | **PASS** | Diff 审查（§1） |

## 3. 静态与测试（独立运行）

| 项 | 结果 |
|---|---|
| Ruff check | **0 error**（F841 清零，"All checks passed!"） |
| Ruff format | **PASS**（824 files；区间新增 1 文件三连空行漂移经机械修复后全净） |
| mypy strict | **PASS**（0/397） |
| lint-imports | **PASS**（23 kept） |
| compileall | **PASS**（RC=0） |
| pytest collection | **PASS**（**3071** RC=0，含新增 2 负向参数化用例） |
| 重点测试 | **20/20 PASS**（`test_control_wiring_supply.py` 10 含 2 新负向 + `test_deployment_scripts.py` 10） |
| 受影响模块回归 | **1839P / 1 xfail / 0F**（重跑确认）；首轮 1 次 `test_realtime_fault_matrix.py::test_fresh_sample_enters_latest_and_engine_max_age_clamps_staleness` 失败→**UNRELATED 时序 flaky**：单跑 0.16s 绿、整模块 17/17 绿、同范围重跑 1839P 全绿；与本区间 2 文件零交集（sink 实时时序 vs 供给工具/测试）；测试含多处 `asyncio.sleep` 时序假设。按 routing §6 记 UNRELATED 并留证，不扩大整改范围 |
| 真实种子链 | **PASS**：发行 Seed→2.1.0 迁移→DCEMS 对齐→三协议世界供给（clean exit）→控制供给→**二次供给九表逻辑态全等**→56 触发器/FK0/integrity ok→五服务 DTO 闭包（统一 Hash `8e8b7938…`，与整改前世界身份一致=**正常三协议供给结果无变化**） |
| 发行工件 | **PASS**：发行 SQLite `36315622…`/Vendor `45622fbd…`/MANIFEST 133 OK 均不变 |

## 4. 诚实披露

1. **探针瞬态一次**：首个独立探针批次中真实副本探针曾打印一次异常拒绝（空消息），其后**同序列两次复现（含/不含 BEGIN IMMEDIATE）均干净退出**，提交测试全绿——定性为探针脚本瞬态（未复现），以复现结果与提交测试为准，如实记录。
2. **不变量 5 语义细节**：见 §2 第 5 行（meta 词表行先于守卫写入，业务记录零写入，事务回滚覆盖）。
3. **回归 flaky 一次**：见 §3（UNRELATED，证据齐全）。

## 5. 最终裁决

```ini
SOURCE_SHA_VERIFIED = PASS
F841_FIXED = PASS
GUARD_POSITIVE = PASS
GUARD_MISSING_EMPTY = PASS
GUARD_MISSING_OTHER_DEVICE = PASS
NO_UNEXPECTED_WRITES = PASS

RUFF_CHECK = PASS
RUFF_FORMAT = PASS
MYPY = PASS
IMPORT_LINTER = PASS
COMPILEALL = PASS
TEST_COLLECTION = PASS
RELEVANT_TESTS = PASS
REAL_SEED_SCHEMA_REGRESSION = PASS

FROZEN_DESIGN_UNCHANGED = PASS
RELEASE_ARTIFACTS_UNCHANGED = PASS
KNOWN_NEW_P0_P1_P2 = NO
INDEPENDENT_RETEST = PASS
READY_FOR_MERGE = YES
```

FIND-AG 边界维持：

```ini
FIND_AG_FAIL_CLOSED = PASS
FIND_AG_REAL_AUTHORITY = BLOCKED
PRODUCTION_READY = NO
```

**结论摘要**：F841 以显式存在性校验+`ValueError` 完成整改，守卫语义保持并增强（可诊断拒绝），六不变量全成立；静态六门全 PASS（F841 清零）；重点 20/20、受影响回归 1839P/0F（1 次 UNRELATED 时序 flaky 证据齐全）；真实种子供给链与九表幂等无回退、世界 Hash 不变；冻结设计与发行工件零改动；**无新增 P0/P1/P2**。`INDEPENDENT_RETEST=PASS、READY_FOR_MERGE=YES`——按任务分工，最终 Squash Merge 由 ChatGPT 审查本报告与提交差异后执行。
