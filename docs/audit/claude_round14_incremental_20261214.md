# wind-hub 第十四轮增量独立复测报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `b078616258c50992f879e79439166919ddee2230`（父 `ccce2d492…`、Tree `652ec4fd…` 核验一致；**8 文件 +119/-100** ✓；生产逻辑/冻结设计/门禁判据/历史证据零改动）
- **重绑定被测 SHA** `8eb09800874563d8c47f9c6e33db5a7a02837032`（机械修复：ruff format 1 文件，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；增量验收口径（本轮未执行 20 轮/3 轮/完整 release/INT/D12/soak/performance，未重判发布资格）
- 证据：`docs/audit/round14_incremental_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq14-b078616/`

## 1. 基础检查

SHA/Tree/父/8 文件 +119/-100 一致；`fast --part backend-static` 首发 ruff-format 红（1 文件）→机械修复后 **7/7 PASS**（ruff/format/mypy 398/import-linter 23/双 Seed）；门禁测试批 `tests/scripts/ci` **285 passed**（含选择器、测试结构、两套 TC 台账、门禁场景矩阵）。

## 2. 门禁独立复核

| 项 | 裁决 | 依据 |
|---|---|---|
| 台账共享收集 | **PASS** | `tests/scripts/ci/conftest.py` session 级 `collected` 夹具：同一 pytest 会话内两套台账共享**一次**全量收集（子进程 collect-only 单次、nodeid 集合断言非空）；孤儿检测（tc_nodeid）与正式 TC 判据（module_tc）在 285 批全绿、有效性保持 |
| fast/merge 范围 | **PASS** | 仅额外排除 `requires_int_manifest`（`DEVELOPMENT_MARKER = not e2e and not hardware and not requires_int_manifest`）；merge 经 `_resolve_test_paths` 对缺失路径**明确 FAIL**；重复 target 去重（dict.fromkeys）；目录/子路径重叠与矩阵失败/环境阻断场景在 test_ci_gate_module_system（含新增 47 行）覆盖，全绿 |
| 选择集合对照 | **PASS** | collect-only 实测：原开发选择 2837 = 新开发选择 2799 + **manifest∩旧 38**；非 manifest **零丢失**（旧−新=38⊆manifest；新−旧=0）。manifest 标记共 47，其中 9 项本不在功能开发选择（系统验收域 cross_module）——口径成立 |
| 跨模块保留 | **PASS** | 可独立运行的跨模块用例保留（tests/cross_module 非 manifest 部分 14 passed 既有证据） |
| release/system/perf/soak 强度 | **PASS** | 判据未削弱：`_run_pytest_verdict` 严格裁决/BLOCKED fail-closed/退出码策略原样；仅收集范围技术性去重（见下） |
| 发布矩阵等价 | **PASS** | 新 release：backend-full `--ignore` 三个矩阵文件 + e2e-matrix-contract 独立跑（**不重复执行**）；对照：独立矩阵 17 项 ⊆ 功能口径，合并集合与旧 release 收集**无遗漏**；三矩阵文件单次实跑 **17 passed** |
| manifest 隔离 | **PASS** | `requires_int_manifest` 夹具派生自动标记（手用即 UsageError），隔离于开发门禁、随系统验收执行 |

## 3. 覆盖台账

以十三轮 adjudication53.md 为依据：**仅核销 A 类 8 项**（退项 diff 与 A 类键逐一对齐：legacy-em-blob/protocol-readback/watch-egress/redis-quality/window-export-job/grpc-inbound/CLI-TC-05/CLI-TC-07，无遗漏/替换/拆分/合并）；**74 = 29 已核销 + 45 OPEN** ✓（21+8=29）；独立覆盖脚本如实报 **45 OPEN**；剩余键⊆十三轮 53 且无新增。

## 4. Collector Diagnose（实跑 `test_real_modbus_registers_match_nats_sample_batch`，1 passed）

| 判据 | 实测 |
|---|---|
| 指定阶段与默认阶段 | ✓（Diagnose(stages=[...]) 与全量各一轮） |
| DEVICE_HEALTH / POINT_READ / ENCODING | ✓ 三段全 **PASS** |
| NATS_CONNECTION | ✓ **PASS** |
| NATS_PUBLISH（无授权诊断 Subject） | ✓ **NOT_RUN**（**未计 PASS**） |
| overall_status | ✓ **UNKNOWN**（混合 NOT_RUN 语义正确） |
| 来源、时间戳、限制说明 | ✓ stage.source="collector"+observed_at；limitations=["NATS_PUBLISH: no authorized isolated diagnostic Subject is configured"] |
| 无额外发布、无工业写 | ✓（既有发布计数/写计数断言） |
| 真实 Modbus+NATS 链路 | ✓（寄存器九断言对账保持） |

**COL-TC-03/diagnose-egress 裁决：可核销**——Diagnose 分段证据（网络/协议/读取/发布）行为断言补齐、只读零写证明成立；NATS_PUBLISH=NOT_RUN 如实记账不计 PASS，真实发布执行归外部环境（D 类）。**建议下轮台账退项**。

## 5. 总账（被测 SHA 8eb098008 = b078616 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
LEDGER_COLLECTION_REUSE = PASS
DEVELOPMENT_GATE_SCOPE = PASS      # 仅排 manifest 依赖；集合等价证明；场景矩阵绿
RELEASE_MATRIX_EQUIVALENCE = PASS  # 合并无遗漏、三矩阵单跑 17 绿、防重复
MANIFEST_ISOLATION = PASS
CLOSED_29_VERIFIED = PASS          # 21+8=29，8 键=A 类精确
COLLECTOR_DIAGNOSE = PASS          # 五段断言；PUBLISH=NOT_RUN 不计 PASS；建议核销
COVERAGE_REMAINING = 45_OPEN
NEW_DEFECTS = 0                    # 仅机械格式 1 文件
READY_FOR_NEXT_DEVELOPMENT = YES   # 发布/生产资格未在本轮重判，维持既有裁决
```

注：本轮按指令未执行重复回归/完整 release/INT/D12/soak/performance，**未对未执行项重判 PASS**（发布资格维持既有 RELEASE_GATE=FAIL_BLOCKED_SEMANTICS 等结论不变）。

## 6. 移交

- 建议台账退项 1 项：COL-TC-03/diagnose-egress（本轮实证可核销）。
- 其余 45 OPEN 维持十三轮归属（B 缺测试 30/C 缺生产 1/D 外部 13/diagnose 1→建议核销）。**合并由 ChatGPT 裁决**。

## 7. 证据索引

`docs/audit/round14_incremental_20261214_evidence/`：`00-meta/`（选择集合对照 selection-compare.log）、`01-static/`、`02-gates/`（285 批+三矩阵 17）、`03-coverage/`、`04-collector/`。原始 JUnit 归档 `rq14-b078616/`。
