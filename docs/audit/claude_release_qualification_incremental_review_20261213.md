# 发布资格增量独立审查与复测报告（20261213-二）

- 受审分支 `fix/release-qualification-20261212`，测试 SHA `525980f6782ba9cfe664517474287a7eb015205e`
- 父提交 `179354cd65766ce719d419126f7e00b2c0019f3d`（上轮报告），Tree `2ef18d7c2a5fa4de325297769c1eec2eb14b78df` —— 核验一致（远端=本地）
- 增量 5 文件 +374/-272：`pyproject.toml`、`poetry.lock`、Sink delivery 三测试文件；**无 src 变更**；`git diff --check` 0；冻结区域零改动；旧报告/证据/发行原件只读未动
- 审查者：Claude Code（独立审查/复测/审计；未改生产逻辑、依赖、夹具、测试语义、超时、断言；无机械修复需要；未合并/开分支/PR/Tag/发布/强推/现场操作）
- 证据：`docs/audit/release_qualification_incremental_review_20261213_evidence/`（脱敏）；原始隔离目录 `/home/luosh/wind-hub-evidence/rq5-20261213-525980f6/`

## 1. 增量审查

| 文件 | 变更 | 结论 |
|---|---|---|
| pyproject/poetry.lock | `hat-drivers ^0.10.10→^0.10.16`；锁差异 10 包（hat-aio 0.7.13→0.7.16、hat-asn1/json/peg/sbs/util 随动、aiohttp 3.14.5、pyyaml 6.0.4、**pyserial 移除**） | 传递依赖全量精确钉定；pyserial 移出锁后仓库源/测/脚本**零调用方**（grep 核查） |
| delivery/conftest | 新增 `sample_utc` 双参夹具（`system`=真实 `datetime.now(UTC)`；`steady`=monotonic 锚定连续 UTC 并 patch `realtime.datetime`） | system/steady 并行维度区分时钟异常与重试故障；原系统时钟路径保留 |
| test_output_policy / fault_matrix | 相关用例改用 `sample_utc` 供时；hung 用例失败时抛出**全状态增强断言**（calls/native/pending/cached/dropped/running/error/loop_elapsed/**utc_elapsed**）；新增 `test_expired_hung_write_never_retries_stale_data_or_loses_replacement`（真实时钟下隔离期过期丢一次、不重试过期值、新值重试、结算仅确认新值） | 2s 原生预算、2s 重试等待、5s TTL、阈值断言均未放宽；增强断言正是历史诊断所需 |

上轮 BATCH_2 失败与本轮差异：上轮失败面（hang 后增长等待超时）由增强断言直接产出归因数据（见 §3）。

## 2. 版本矩阵（Python 3.12.16 独立临时 venv，全新进程导入）

| 组合 | hat-drivers / hat-aio | iec104 导入 | unbalanced.slave 导入 |
|---|---|---|---|
| 父锁 | 0.10.10 / 0.7.13（+pyserial 3.5） | **OK** | **OK** |
| 混合 | 0.10.10 / 0.7.16 | **FAIL**（ParamSpec TypeError） | **FAIL**（同） |
| 目标锁 | 0.10.16 / 0.7.16 | **OK** | **OK** |
| 混合（3.11 对照） | 0.10.10 / 0.7.16 | **FAIL**（同型） | **FAIL** |

**版本矩阵裁决**：损坏源=**hat-drivers 0.10.10×hat-aio 0.7.16 组合**（与解释器版本无关，3.11 同炸）；父锁组合在 3.12.16 可导入。上轮 3.12 阻断的直接留存（同步前实测）：3.12 环境为 0.10.10/**0.7.16**（pip 未钉 hat-aio 的传递漂移），3.11 环境为 0.10.10/0.7.13（父锁一致）——上轮结论“hat-drivers 0.10.10 与 3.12 不兼容”系**传递依赖漂移+混装误归**，非库本体问题，现更正。目标锁双导入 OK，两真实环境已按新锁精准同步（同步前后版本与路径留存于证据 06/07/08）。

## 3. 双版本回归（每批记录解释器/版本/包路径/dev.py env）

| 批次 | PY311（wind-hub 3.11.16） | PY312（wind-hub 3.12.16，第二根） |
|---|---|---|
| iec104 套件（iec104×2 + protocol_sample_contract） | **106 passed** | **106 passed**（上轮阻断面首次全绿） |
| Set A 首发 | **702 passed / 1 skipped（EnergyManager 占位=NOT_RUN）/ 1 deselected**，exit 0 | **702 passed / 1 skipped（同）/ 1 deselected**，exit 0（串行配对） |
| Set B 首发（Unraisable 升错误） | **154 passed**，exit 0 | **154 passed**，exit 0 |
| 重复集 8 项 ×20 批（独立进程） | **18 绿 / 2 红** | **19 绿 / 1 红** |
| 带探针上下文复测 ×2 | 2× 702 passed | — |

重复集 8 项 = hung[system]+hung[steady]+stays_idle[system]+stays_idle[steady]+expired_hung_write+rollback×2+second_batch_rechecks；system 与 steady 同批并跑 ✓。**所有失败均为 `hung_native_write[…][system]`（3/40），steady 变体 40/40 全绿**。

**失败批全状态增强断言（历史诊断直接证据）**：
```
retry stalled: calls=1, native=1, pending=False, cached=0, dropped=1,
running=True, error=TARGET_IO_UNSETTLED, loop_elapsed≈4.01, utc_elapsed≈7.34~7.36
```
`utc_elapsed − loop_elapsed ≈ +3.3s`：主机墙钟在测试窗内实际前进 ~3.3s → 样本越过 5s TTL → 过期清退（dropped=1、cached=0、无重试=**产品行为正确**）→ 增长断言失配。

## 4. 受控机制与真实时钟稳定性（分别裁决）

**受控机制（仓库外逐周期探针，144 条周期记录；独立进程仅控 realtime 模块 UTC；系统时钟未动）**：

| 场景 | 零增长症状 | 裁决 |
|---|---|---|
| control（稳定时钟） | **不复现**（calls 2→3 正常增长；隔离期原生 1 次；放行后 2 次原生/仅确认 1 次） | 稳定时钟+样本有效时无零增长，FAIL 判据未触发 |
| forward_jump（原生写 ~1.9s 时前跳 4s） | 复现，对应**过期清退**（latest=0/dropped=1）：过期丢一次、不重试过期值、新值隔离中重试、结算仅确认新值 | 机制正确 |
| rewind6（回拨 6s） | 复现，对应**未来值暂停**（latest=1/dropped=0）：暂停不下发、恢复后免新输入重试、放行 2 调 1 确 | 机制正确 |
| recovery / overrun / cross_batch 旁证 | 全绿（回拨恢复、长期超期、跨批过期由仓库 `clock_rollback`/`second_batch_rechecks` 用例同步覆盖，重复集 40 批全过） | 机制正确 |

**真实时钟稳定性（独立采样 30s）**：`utc−monotonic` 漂移 0 → −0.38s（5~10s）→ **+2.44s 台阶（10~15s）** → 稳定。**主机墙钟实测不稳定**（秒级窗口内 ±2.8~3.8s 台阶），与 3 个失败批签名吻合。

**历史归因**：上轮 BATCH_2 及历史 hung_native_write 零增长 = **主机墙钟台阶把样本推进出 5s TTL → 过期清退 → 重试自然终止**（今由增强断言 utc/loop 差值直接捕获 + 探针 forward_jump 确定性复现同症状）；b795c3a 时代另有回拨丢确认基准致 10→11 误发的缺陷已由 6264d6b0 修复（上轮对照回放实证）。产品调度在稳定时钟下无故障（steady 40/40 + control 场景）。`[system]` 变体保留真实时钟暴露，主机钟漂期间 3/40 失败属**环境时钟不稳定**，产品无缺陷；测试期望（增长）在过期后本就不可满足，是否为 system 变体补时钟台阶容错属测试设计问题，交回 ChatGPT 裁量。

## 5. 门禁与资格分项

- **RELEASE_GATE = FAIL**（exit 1）：test-structure/standard-seed/dcems-seed/ruff/ruff-format/mypy/import-linter/test-collection/e2e-matrix-contract（17/17）九项 PASS；backend-full **BLOCKED**（2615 passed / **0 真失败** / 37 全为 `BLOCKED: WIND_HUB_INT_MANIFEST…` / 65 skip=TDengine/Kafka 真实服务环境门与 EnergyManager 占位 NOT_RUN）。
- **PERFORMANCE = MEASURED/BLOCKED**（17 executed passed，52 skip，无冻结 SLA）。
- **SOAK = BLOCKED**（399 passed，9 全为 INT manifest 阻断，0 失败）。
- **REAL_INT / REAL_D12 / ADS_HARDWARE / FIND_AG_REAL_AUTHORITY = BLOCKED**（无本 SHA 有效供给与授权；旧 manifest/历史 E2E/模拟权威均未采用）。
- EnergyManager 遥控遥调占位 = **NOT_RUN**（各 Set A 首发 skip 逐项如上）。

## 6. 总账

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS                # poetry check --lock、fast 7/7、3107 收集一致、隔离构建 PASS
DEPENDENCY_MATRIX = PASS           # 混装组合为上轮误归根因；目标锁 3.12 双导入 OK；pyserial 无调用方
PY311_REGRESSION = PASS_WITH_LIMITATIONS   # 702+154+106 首发全绿；重复集 18/20（2×[system] 时钟台阶）
PY312_REGRESSION = PASS_WITH_LIMITATIONS   # 702+154+106 全绿（首次）；重复集 19/20（1×[system] 时钟台阶）
R3_CONTROLLED_MECHANISM = PASS     # control 零增长不复现；前跳=过期清退/回拨=未来暂停分流正确
R3_REAL_CLOCK_STABILITY = FAIL_HOST_CLOCK   # 主机 UTC 实测台阶 ±2.8~3.8s；[steady]40/40、[system]3/40 受影响
R3_HISTORICAL_ATTRIBUTION = RESOLVED   # 根因=墙钟台阶致 TTL 过期清退（增强断言+探针双向实证）
RELEASE_GATE = FAIL                # 0 真失败；37 INT manifest 阻断
PERFORMANCE = MEASURED/BLOCKED
SOAK = BLOCKED
REAL_INT = BLOCKED
REAL_D12 = BLOCKED
ADS_HARDWARE = BLOCKED
FIND_AG_REAL_AUTHORITY = BLOCKED
READY_FOR_MERGE = NO               # PRODUCTION_READY 未达 YES
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

残余移交：① `[system]` 变体在墙钟台阶主机上的期望失配是否容错（测试设计裁量）；② 上轮 3.12 误归结论更正入账（混装传递漂移，非库缺陷）。

## 7. 证据索引

`docs/audit/release_qualification_incremental_review_20261213_evidence/`：`00-meta/`、`01-static/`、`02-version-matrix/`（四组合导入栈）、`03-env-sync/`（同步前后 hat 栈留存）、`04-targeted/`（双版本四套件）、`05-repeat/`（40 批+3 失败批增强断言）、`06-probe/`（逐周期 144 条+场景裁决+时钟稳定性采样）、`07-gates/`。JUnit 原件留存隔离目录 `junit/`。
