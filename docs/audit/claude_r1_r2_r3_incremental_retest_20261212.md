# R-1/R-2/R-3 增量独立复测报告（20261212）

- 受审分支：`fix/release-qualification-20261212`，目标提交 `1234a578a722d0c11c54391b87602cdd577e312f`
- 父提交 `0de39b4c34f479c944658fcf74eacf5debbf61b0`，Tree `19a47d35a0393d27812879a53bc6ef0141798412` —— 全部核验一致
- 变更面：仅 `scripts/ci_gate.py`、`tests/scripts/ci/test_ci_gate_module_system.py`、`tests/sink_service/delivery/test_realtime_fault_matrix.py`，+126/-15，与预期一致；`git diff --check` 退出码 0；冻结区域零改动；上轮报告与首发证据（`docs/audit/claude_release_qualification_independent_acceptance_20261212.md` 及其 evidence 目录）未改动
- 审查者：Claude Code（独立复测；未改生产逻辑/门禁行为/测试语义/设计书/发行原件/历史报告/围栏；无机械修复需要）
- 证据目录：`docs/audit/r1_r2_r3_incremental_retest_20261212_evidence/`（脱敏）；原始隔离目录 `/home/luosh/wind-hub-evidence/rq3-20261212-1234a578/`

## 1. 变更审查摘要

| 修复 | 实现 | 审查结论 |
|---|---|---|
| R-1 | `verdict_from_junit` 弃用“`BLOCKED:` 子串存在于 message+回溯全文”判定，改为：仅取 `message` 属性；error 类剥离 `failed on setup with "` 包装、failure 类剥离 `Failed: `/`AssertionError: ` 前缀后，**消息前缀锚定**（`startswith`）才计 blocked | 回溯/比较差异/异常类型包裹不再污染归类；空前缀防御（`prefix and ...`） |
| R-2 | `_write_runner_report`：pytest 无报告（missing）或报告截断/损坏（`ET.ParseError`→malformed）时在 `--output` 落 `ci_gate.runner` 测试套件 XML：properties 记录 gate/`pytest_returncode`/junit 原因，非空态 1 个 `PytestRunnerError` error 用例；退出码策略 `returncode==1 且 blocked>0` 保留 BLOCKED、`==5 且 NOT_RUN` 保留、其余非零强制 FAIL | 旧残留输出被覆盖；退出码保真；执行器错误不计业务成功 |
| R-3 | hung_native_write：`hung.entered.wait()` 加 2s 有界等待；固定 `sleep(0.1)` 观察窗改为 `_wait_until(counting.calls > 快照)`（2s 有界）并补 `running and last_error == "TARGET_IO_UNSETTLED"` 状态断言 | 等待有界、断言未放宽、生产代码零改动（+126/-15 全在三文件） |

## 2. 静态与收集（PY311 canonical + PY312 第二根）

| 项 | PY311（wind-hub，3.11.16） | PY312（第二 Conda 根 wind-hub，3.12.16） |
|---|---|---|
| `dev.py env` | PASS | **PASS（合法身份）**：`/home/luosh/miniconda312/envs/wind-hub`，CONDA_DEFAULT_ENV=wind-hub 由 conda 正常激活赋值，未伪造任何身份变量 |
| `git diff --check HEAD^ HEAD` | 退出码 0 | 同 |
| check_test_structure / ruff check / ruff format | 全 PASS | 复用 3.11 结果（工具版本同源） |
| mypy src / lint-imports | PASS / 23 契约 0 broken | 同 |
| `pytest tests --collect-only -q` | **3098** ✓ | **3098** ✓（需先对齐工具链，见 §5 环境注记） |

## 3. 定向集计数（首发保留、失败不覆盖）

PY311 全定向集（tests/scripts/ci + control_wiring + sink/delivery + diagnostic/network + protocol/ads，`-m "not hardware"`）：

| 批次 | 结果 | 退出码 |
|---|---|---|
| **首发** | **468 passed / 1 failed / 1 deselected**，失败=`test_hung_native_write_is_quarantined…`（`_wait_until` 2s 有界等待超时，`timed out waiting for engine state`） | 1（保全） |
| 隔离 hung ×5 | 5/5 PASS | 0 |
| 模块上下文 ×3（整文件） | 18/18 ×3 PASS | 0 |
| 全量无并发 ×3 | 469 passed ×3 | 0 |
| 带探针全量 ×14 | 3 个失败批（其中一批同挂 `test_on_change_policy_stays_idle_below_threshold`，`assert 2 == 1`），11 批全绿 | 0/1 |

全量上下文失败率 ≈ 4/19（~21%）；失败全部保留在案（首发与各批 JUnit/log 于证据目录）。

PY312（第二根，PYTHONPATH=src 解析包）：

| 批次 | 结果 | 退出码 |
|---|---|---|
| **首发**（工具链未对齐） | 445 passed / 2 failed / 22 errors——台账用例的嵌套全量收集撞“stale contract bindings”版本围栏（protobuf 7.x 越界） | 1（保全） |
| 补可选依赖复跑 | 445 / 2 / 22（同根因） | 1（保全） |
| **工具链对齐终跑**（protobuf 6.33.6/grpcio 1.84.0/grpcio-tools 1.81.1） | **469 passed / 1 deselected** | 0 |
| 隔离 hung ×3 | 2 PASS / **1 FAILED**（同款 2s 增长等待超时，4.18s）——**隔离层首次复现** | 0/0/1 |

## 4. R-1/R-2/R-3 独立裁决

### R-1 = PASS（真实 pytest JUnit 独立验证）

自建三组真实失败样态（非复用被审单测），经真实 pytest 产 JUnit 后过 `verdict_from_junit`：

| 样态 | 期望 | 实测 |
|---|---|---|
| fixture setup `pytest.fail("BLOCKED: …")`（setup 包装） | blocked | blocked ✓ |
| `assert False, "BLOCKED: …"`（显式断言消息前缀） | blocked | blocked ✓ |
| `pytest.fail("BLOCKED: WIND_HUB_INT_MANIFEST is required…")`（缺 manifest 真实环境语义） | blocked | blocked ✓ |
| 普通断言 `assert False, "wrong answer"` | failure | failure ✓ |
| 比较差异 `assert "BLOCKED:" == "expected"` | failure（不误归） | failure ✓ |
| 回溯含 `BLOCKED:`（断言值含该串） | failure（不误归） | failure ✓ |
| `pytest.fail("unexpected BLOCKED: …")` | failure（不误归） | failure ✓ |
| `raise ValueError("BLOCKED: …")`（异常类型包裹） | failure/error（不误归） | failure ✓ |
| 混合（1 blocked + 1 真失败） | **FAIL 优先** | FAIL，blocked=1/failures=1 ✓ |

被审单测 `test_pytest_blocked_requires_explicit_message_prefix` 及 6 参数化 runner 用例在首发 JUnit 中全绿。残余风险 R-1a（低）：前缀锚定仍以 `pytest` 消息包装剥离为前提；异常类型若恰好以 `BLOCKED:` 起头的自定义包装文本理论上仍可归 blocked（实践中要求 `Failed: `/`AssertionError: ` 之外的包装未剥离）——属边缘，不再误归主流场景。

### R-2 = PASS（隔离子进程真实退出验证）

| 场景 | 期望 | 实测 |
|---|---|---|
| 子进程 `os._exit(139)`（受控崩溃，**非 SIGSEGV 复现**）+ 输出路径预置旧残留 | FAIL；`--output` 落可解析 `ci_gate.runner` XML，保退出码 139，标执行器错误 | suite=`ci_gate.runner`，tests=1/errors=1，props `pytest_returncode=139`/`junit=missing`，旧残留被覆盖，复解析一致 ✓ |
| 退出 5（空目录无用例） | NOT_RUN | NOT_RUN ✓（区分成立） |
| 仅 BLOCKED 用例（缺 manifest 语义，退出 1） | BLOCKED 保留 | BLOCKED ✓ |
| 真实断言失败 | FAIL | FAIL ✓ |
| 真实 pytest 写出截断 JUnit（unconfigure 钩子截断） | FAIL；runner XML `junit=malformed` | suite=`ci_gate.runner`，`pytest_returncode=0`/`junit=malformed`，FAIL ✓ |

主进程全程无危险操作（崩溃均发生在门禁自派生的 pytest 子进程内）。残余风险 R-2a（低）：JUnit 完整但退出码非零被强制 FAIL 时，裁决只存在于 stdout 的 `[FAIL]` 行，`--output` 的 JUnit 本身不携带该裁决痕迹（runner XML 仅覆盖 missing/malformed 路径）。

### R-3 = NOT_CLOSED（部分改善，根因未除）

| 审核项 | 结论 |
|---|---|
| 等待条件有界 | ✓（entered 2s；增长等待 2s，默认超时统一） |
| 实际调度次数增长 | ✓（断言保留且加强：增长后补 `running`+`last_error` 复核） |
| 隔离中原生调用仅一次 | ✓（`hung.calls == 1` 前后双查） |
| 另一出口持续交付 | **部分**：仅断言隔离期一次交付（`healthy.delivered_total == 1`），未覆盖停顿窗口内的持续交付 |
| 解隔离后只确认一次 | ✓（`delivered_total == 1`、`hung.calls == 2`、`write_success_total == 1`） |
| 缩短观察窗口漏检 | **无缩短**（0.1s→2s 有界加长）；但加长等待仍间歇超时 → 故障不是窗口问题 |
| 生产超时与断言放宽 | ✓ 零放宽（生产代码零改动；断言全数保留） |

**故障仍在**：首发（PY311）与 PY312 隔离第 3 次均在 `await _wait_until(counting.calls > 快照)` 2s 超时——首个 UNSETTLED 结果后调度器 ≥2s 不再发出 write_batch（`counting.calls` 冻结）。动态取证（证据 15/16/17/19 批）：
- 失败瞬间测试协程停在增长等待，hung 写任务存活（`realtime_runtime.py:100`），引擎调度任务存活且**在循环**（采样见成对短命 `Event.wait`/锁等待任务 ≈8/s 产生——门等待 churn），但 write_batch 零调用；
- 同批可双挂 `test_on_change_policy_stays_idle_below_threshold`（`assert 2 == 1`，80ms 观察窗多出一次写）→ 系统性时序/调度行为不规则，非单测逻辑错；
- 失败时可见早前用例遗留的僵尸引擎任务（从未 stop，持续 churn）——测试资源清理缺口，可能放大事件循环不规则性。

根因未定（候选：`_schedule` 的 on_change 门在 `_retry_pending`/空 items 交互下失去重试臂；或事件循环调度不规则叠加 5s 新鲜度清扫）。**交回 ChatGPT**：R-3 不得关闭；建议对 `_schedule` 重试路径做状态级单测（不依赖墙钟窗口），并补引擎任务清理围栏。

## 5. 环境注记

- PY312 合规供给：第二 Conda 根 `/home/luosh/miniconda312`（其自身 conda），环境名 `wind-hub`（3.12.16），`dev.py env` 身份合法成立，**未伪造 CONDA 变量**（对比上轮：伪造路径一律不做）。
- PY312 首发两批的 22 errors/2 failed 属环境工具链越界（pip 默认装入 protobuf 7.37/grpcio 1.86，撞 `tests/contracts` 生成物新鲜度围栏；仓库锁定 protobuf ^6.32）。对齐 protobuf 6.33.6/grpcio 1.84.0/grpcio-tools 1.81.1 后 3098 收集一致、全量 469 绿。属环境供给问题，非产品缺陷。
- 3.12 包解析用 `PYTHONPATH=src`（该环境无 editable 安装）；已在证据注明。

## 6. 验收总账（增量）

```ini
SOURCE_SHA_VERIFIED = PASS          # 1234a578a 远端=本地，父/Tree 匹配，3 文件 +126/-15，冻结区零改动
STATIC_CHECK = PASS                 # 双解释器：ruff/mypy/import-linter/结构 全绿，3098 收集一致
PY311_REGRESSION = PASS_WITH_LIMITATIONS   # 首发 1 flaky（R-3 未闭合项）保全；其余 468 绿
PY312_REGRESSION = PASS_WITH_LIMITATIONS   # 合规 3.12 环境终跑 469 绿；隔离 3 次现 1 次同款 flaky（首发/失败保全）
R1_BLOCKED_CLASSIFICATION = PASS
R2_RUNNER_XML_AND_EXIT_CODE = PASS
R3_HUNG_WRITE_STABILITY = NOT_CLOSED
SINK_SHUTDOWN = PASS（上轮结论维持，本次 diff 未触及）
SEED_ORIGINAL = BLOCKED（维持）      # 1.0.0 未迁移，无新证据不转绿
SEED_REHEARSAL = PASS（维持）
RELEASE_GATE = FAIL（维持）          # 本次增量未运行全门禁；上轮 FAIL 结论（seed×2 红+backend-full BLOCKED）无新证据不变
PERFORMANCE = MEASURED/BLOCKED（维持）
SOAK = BLOCKED（维持）
ADS_HARDWARE = BLOCKED（维持）
REAL_INT / REAL_D12 = BLOCKED（维持）
FIND_AG_FAIL_CLOSED = PASS（维持）
FIND_AG_REAL_AUTHORITY = BLOCKED（维持）
READY_FOR_MERGE = YES               # 建议值：R-1/R-2 增量达标且较父提交严格更优；R-3 保持开启移交；合并决定与执行由 ChatGPT 负责
READY_FOR_RELEASE = NO              # Seed 1.0.0/门禁/性能/可靠性/真实 INT/D12 无新证据，不得转绿
PRODUCTION_READY = NO               # FIND-AG 真实权威 BLOCKED + R-3 根因未定
```

## 7. 证据索引

`docs/audit/r1_r2_r3_incremental_retest_20261212_evidence/`：`00-meta/`（各命令时间/解释器/SHA/退出码）、`01-static/`、`02-py311-first-run/`（首发失败原文）、`03-hung-isolated-and-context/`、`04-full-repro-rate/`、`05-r1-classification/`（真实 JUnit 归类）、`06-r2-runner-xml/`（五场景）、`07-py312/`（env 与三批计数）、`08-stall-diagnostics/`（v2/v3 探针采样）。JUnit 原件留存隔离目录 `junit/`。
