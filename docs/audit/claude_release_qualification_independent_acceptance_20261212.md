# 发布资格整改独立验收报告（20261212）

- 审查对象：分支 `fix/release-qualification-20261212`，目标提交 `b236080c6ea6044a620adaa612530a03180699a6`
- 父提交 `314163eb48158be0dbe496980b1d8702423c289d`，Tree `55d4a395b3ff3df25c8ec5fafe1bb871fbd27740`
- 变更规模：13 文件，+255/-93（与预期一致）；`docs/design`、`deploy`、`third_party` 零改动
- 执行环境：wind-hub Conda（CPython 3.11.16）；WSL2；执行时 SHA 与目标一致
- 审查者：Claude Code（独立审查/测试/取证；不修改冻结设计、生产逻辑、测试语义）
- 本次无机械修复（ruff/mypy 全净），无修复提交；证据与报告单独提交
- 证据目录：`docs/audit/release_qualification_20261212_evidence/`（脱敏副本）；原始隔离目录 `/home/luosh/wind-hub-evidence/rq-20261212-b236080c/`

## 1. 冻结基线核验（SOURCE_SHA_VERIFIED = PASS）

| 项 | 结果 |
|---|---|
| `git ls-remote` 远端分支 SHA | `b236080c6…` 与目标一致 |
| 本地 HEAD | `b236080c6…` 与远端一致 |
| 父提交 / Tree | `314163eb4…` / `55d4a395…` 与预期一致 |
| `git diff --check` | 退出码 0（无空白错误） |
| `git diff --stat` | 13 files，+255/-93，与预期一致 |
| `git diff --exit-code … -- docs/design deploy third_party` | 退出码 0（冻结区域零改动） |

未新建分支、未发 PR、未合并、未打 Tag、未强推；工作区全程干净，用户修改零覆盖。

## 2. 独立代码审查

### 2.1 Sink OutputQuota 停机（`src/sink_service/application/output_quota.py`）

修复语义：`require_safe_shutdown` 由“循环 gather(shield(任务)) 直到集合被 done-callback 清空”改为“快照 pending → gather → `difference_update(pending)` 显式结算”。逐项核验：

- **已完成任务能否退出**：旧行为依赖 `add_done_callback` 的 `call_soon` 清理回调在下一轮事件循环执行。Python 3.12 对已完成子项的 `gather` 同步完成、不让出事件循环 → 清理回调永不运行 → `while self._release_tasks` 永真。实测（stdlib 复现）：3.12.16 旧式忙转 100 000 轮仍不退出；3.11.16 旧式 1 轮退出（gather 让出一次，回调得跑）——这是该缺陷只在 3.12 暴露的原因。修复式（快照+`difference_update`）在 3.11/3.12 均 1 轮退出。
- **释放过程取消**：`asyncio.shield` 保活在途结算任务，`require_safe_shutdown` 被取消不取消未结算记账（禁止提前释放未结算 I/O 的等价约束）。
- **并发新增任务**：gather 等待期间新增的释放任务不在快照内，while 下一轮继续等待；`difference_update` 只移除已等待快照，不误删新增。
- **共享端点**：`_minimum_endpoints` 取端点最小配额；`unsettled_for_sink`/`_quarantined_endpoints` 按物理端点而非 Sink ID 隔离。
- **写入 UNKNOWN / 异常 / 取消**：`settle` 回调在 cancelled/exception/`native_unknown` 时隔离端点且不释放许可；`guarded_operation` 在进入原生 I/O 前二次检查隔离。
- **超时**：`require_safe_shutdown` 无超时——停机证明在未结算前永不放行，fail-closed 设计（记录为设计取向，非缺陷）。
- **在途数量**：`in_flight` 与 `_global_active` 一致；`test_require_safe_shutdown_refuses_while_in_flight` 覆盖。

判定：**修复正确且必要**。新增用例 `test_shutdown_drains_completed_release_before_discard_callback` 精确复刻病态状态（任务已完成、discard 回调未跑）。OutputQuota 全部 17 用例在 3.11（首发+复跑）与 3.12（诊断）均绿；3.12 实证“停机等待已完成 release task 可退出”。

### 2.2 Realtime 调度时序（`src/sink_service/application/realtime.py`）

`_run` 包裹 `_schedule`，异常时**在协程终止前**同步写 `last_error = "Realtime scheduler terminated: …"` 再抛出。核验：

- **回调时序**：任务 done 翻转前 `last_error` 已就位，观察者（如 `_wait_until(lambda: not engine.running)`）不会先读到停止态而 last_error 仍空；`_on_task_finished` 后续写同串，一致不冲突。
- **取消语义**：`except Exception` 不吞 `CancelledError`，符合 coding.md §2.4。
- **STOP 后重启**：`stop()` 置 STOP、shield 等待任务、`_task=None`；`start()` 可重建。既有用例 `test_scheduler_death_is_reported_and_operator_can_restart_the_loop` 覆盖“报障+操作员重启”，新增用例 `test_scheduler_records_failure_before_done_callbacks` 直接 await 协程验证可见性不依赖回调顺序。观测性字段异常（TypeError/ValueError）不杀调度（INVALID_TARGET_LATENCY 路径），传输异常与调度死亡区分明确。
- 附注（非缺陷）：`stop()` 对调度死亡的异常记录后不再抛出，信息保留在 `last_error`，可接受。

判定：**PASS**。

### 2.3 ci_gate（`scripts/ci_gate.py`）与夹具

- **双 Seed 校验**：`release_gate` 经 `fast_gate("backend-static")` 执行 `align_standard_seed --verify` 与 `align_dcems_seed --verify`（标准 Seed 与 DCEMS Seed 均校验）✓；单测 `test_release_runs_all_stages_and_requires_each_to_pass` 断言五阶段标签齐全。
- **任一阶段失败仍执行其余检查**：`_run_many` 顺序累积、`release_gate` 四段语句无条件执行 ✓；实测印证（seed 失败后 7 阶段照跑）。
- **空集合/skip/xfail/非零/缺环境不判 PASS**：`verdict_from_counts`：failures/errors→FAIL；skipped（含 JUnit 口径的 xfail）或 blocked→BLOCKED；tests=0→NOT_RUN；`_run_pytest_verdict` 末行“`completed.returncode` 非零且 JUnit 判 PASS→强制 FAIL”（较旧的 0/1/2 白名单更严）；报告缺失时 returncode 5→NOT_RUN、否则 FAIL。均不产生假 PASS ✓。
- **JUnit 与退出码一致性**：成功路径 `--output` 拷贝与解析同源（performance.xml 69 例、soak.xml 402 例核对一致）✓。**识别到的残余风险（R-2，见 §5）**：pytest 无报告崩溃（如解释器段错误）时走早退路径，`--output` 不产出，证据链出现缺口；裁决本身仍为 FAIL/NOT_RUN，不假 PASS。
- **BLOCKED 误归风险（R-1，见 §5）**：`verdict_from_junit` 以子串 `prefix in message`（`"BLOCKED:" in message`）归类阻断，任何断言失败文本/回溯中恰好含 `BLOCKED:` 的真实失败会被误归 BLOCKED。不产生假 PASS（BLOCKED≠PASS、退出码非零），但会把真实缺陷的根因改道为“环境阻断”，需人工复核 BLOCKED 项。
- **hardware/performance/soak**：`hardware_gate`→`_run_pytest_verdict(..., "hardware", blocked_failure_prefixes)`；`qualification_gate` 按 performance/reliability 目标选择、`--output` 透传。三者 main 返回码：PASS→0，否则 1；BLOCKED/NOT_RUN 均非零 ✓。
- **INT-004 三协议配置**：`tests/cross_module/attest_manifest.py` 要求 `{"modbus","ads","iec104"}` 齐备，缺一报 `INT-004 requires all three real PLC protocol configurations`。
- **D12 独立 Gateway 查询身份与凭据复用拒绝**：`tests/e2e/attest_manifest.py` 要求 `gateway_query_token_env` 前缀 `WIND_HUB_D12_` 且 ≠ `token_env`；INT 侧每协议同等约束（前缀 `WIND_HUB_INT_`）。负例双分支（缺字段/同值复用）均有参数化单测且在 3.11/3.12 全绿。
- **签发器测试真实性口径**：两签发器测试均标 `pytest.mark.unit`，属操作员工具单测，**不记作真实 INT/E2E**；真实 INT/D12 裁决见 §4。

### 2.4 TCP 夹具与 ADS 硬件门禁

- TCP 夹具（`tests/core/diagnostic/test_network.py::_echo_server`）由 `lambda r, w: None` 改为 `lambda _reader, writer: writer.close()`，显式关闭已接入连接；`server.close()/wait_closed()` 收尾 ✓。`test_tcp_probe_closes_writer` 等 13 用例全绿。
- ADS 硬件门禁（新文件 `tests/core/protocol/ads/test_hardware.py`）：
  - **默认未启用**：`WIND_HUB_ENABLE_ADS_HARDWARE != "1"` 即 `pytest.fail("BLOCKED: …", pytrace=False)`，不发起任何连接；本地 `tests/test.env` 已入 `.gitignore`。
  - **只读**：仅 `read_one("measured")`，断言 REAL 4 字节有限值，无写接口调用。
  - **禁止自动加路由**：显式 `route_auto_add: False`；驱动层 `connect()` 仅在 `route_auto_add` 为真且首次 open 失败时才走 `pyads.add_route_to_plc`（[driver.py:401-429](src/core/infrastructure/protocol/ads/driver.py#L401-L429)），关闭态下零路由动作。
  - 无操作员授权，本次仅核验关闭状态（见 §4）。

## 3. Python 3.12 段错误复查（专节）

此前“Python 3.12 超时栈诊断”中的段错误**已复现并定位**：

| 项 | 记录 |
|---|---|
| 复现条件 | CPython 3.12.16 + `faulthandler.dump_traceback_later(2, repeat=True)` + OutputQuota 旧式 while+gather 忙转 |
| 复现率 | **8/8 SIGSEGV**（退出码 139）；修复式（快照+`difference_update`）同压 **4/4 干净退出**（clean_exit 1，退出码 0） |
| 解释器 | CPython 3.12.16（conda `wind-hub-py312`，仅诊断用） |
| 原生库 | 最小复现仅 stdlib `_asyncio` C 扩展；栈转储落点 `asyncio/tasks.py:_done_callback`/`gather`/`futures.py:_get_loop`，并出现损坏帧（`<shim>`、`futures.py line ???`、`<interpreter trampoline>`） |
| 根因归属 | 解释器层：faulthandler 信号式超时栈转储与忙转主线程的竞态（3.12 栈遍历撞上不一致帧状态）；**非 wind-hub 产品代码**。触发面由 OutputQuota 停机忙转缺陷提供 |

结论口径：本次修复移除了产品侧的忙转触发面，**但不据此断言段错误根因消除**——CPython 3.12 faulthandler 机制的脆弱性仍在；若未来在 3.12 下以 faulthandler 超时栈诊断压载 CPU 热循环，仍可能复现。建议升级/回归 CPython 侧跟踪，3.12 正式资格待 canonical 环境提供后重测。

## 4. 执行与取证汇总

各命令的 stdout/stderr/退出码/时间/解释器/SHA 完整留存于证据目录（`meta/`+`logs/`+`junit/`）。要点：

| 批次 | 结果 |
|---|---|
| 静态八项（env/结构/ruff check/ruff format/mypy/import-linter/collection/build） | 全部退出码 0；mypy 397 文件零问题；import-linter 23 契约 0 broken；3091 用例可收集；wheel 构建成功 |
| PY311 定向集（463 选中，hardware 除外） | **首发 461 passed / 1 failed**（`test_hung_native_write_is_quarantined…`，`assert 1 > 1`）；复跑：隔离 6/6 绿、全量复跑 462/462 绿；父提交基线同集 433 passed / 10 failed（10 失败全在签发器夹具，**父提交既有**，本提交修复） |
| hung-write 失败裁决 | 首发失败**保留在案不覆盖**；断言窗口仅 0.1s（2s 预算路径后），全量上下文下时序敏感：3.11 全量 1 失败/1 过、3.12 全量 1 失败、两版本隔离均过、父提交全量过 → **既有测试健壮性问题（flaky），非本提交引入**（`_schedule` 主体与该用例均未改动），根因未定，交回跟踪 |
| PY311 复跑三组（OutputQuota/调度退出/TCP 关闭） | 全部退出码 0 |
| PY312 | **正式 BLOCKED**（canonical wind-hub=3.11.16；`dev.py env` 身份契约仅认 `wind-hub` 环境名，任何 3.12 环境通过该检查只能靠伪造 CONDA 变量，不为）。**诊断运行**（隔离 `wind-hub-py312`，非验收口径）：定向集 437 passed / 3 failed / 22 errors——3 失败=上述 flake + 2 个依赖嵌套全量收集的台账用例（诊断环境缺 c104 外的次级依赖致 `--collect-only` 退出 2），22 errors 同源；**修复面全绿**（OutputQuota 17/17 含新停机用例、调度 2/2、TCP、INT/D12 负例） |
| Seed 原件 | SHA256=`363156224ca99c15c5d7114c28ea711887ac82fa8f05c2e4700cc84fbdba8eb0`；meta_db_version=`1.0.0`；integrity/FK OK；两个 `--verify` 均 FAIL（`unsupported SQLite Schema version`，需 2.1.0）——与 `test_shipped_seed_is_canonical` 的 xfail 理由（“正式 Seed 仍为 Schema 1.0.0；受控迁移发布前该断言不可绿”）一致，属**既有声明阻断**；`--runxfail` 如实暴露该红（4 passed / 1 failed）。结束时原件哈希复核不变 |
| Seed 迁移预演 | 全新一次性目录：rehearse→副本 Schema 2.1.0（源零修改）；`align_dcems_seed --apply` 改 3 entries；双 `--verify` PASS（49 DCEMS 点位）；重复 apply **0 entries、哈希不变**（幂等）；副本 integrity/FK OK、56 触发器；原件全程只读 |
| Release Gate（`release --part backend`，py3.11） | 退出码 1，**GATE RESULT: FAIL**：standard-seed FAIL、dcems-seed FAIL（上记 Seed 阻断）；backend-full **BLOCKED**（2707 例：2604 passed / 0 failed / 0 real errors / 65 skipped / 1 xfailed / 37 例 `BLOCKED: WIND_HUB_INT_MANIFEST is required for real INT`）；test-structure/ruff/ruff-format/mypy/import-linter/test-collection/e2e-matrix-contract（17/17）七阶段 PASS；seed 失败后各阶段照常执行 ✓ |
| performance（串行） | 退出码 1，GATE RESULT: **BLOCKED**（69 例：17 executed passed→**MEASURED**，52 skip，0 失败）；无冻结 SLA，只报 MEASURED |
| soak（串行） | 退出码 1，GATE RESULT: **BLOCKED**（402 例：393 passed，9 例同 INT manifest 阻断，0 失败） |
| ADS 硬件门禁（`env -u WIND_HUB_ENABLE_ADS_HARDWARE`） | 退出码 1，GATE RESULT: **BLOCKED**（1 例 `BLOCKED: isolated ADS hardware run not enabled`），符合“期望非零且明确 BLOCKED”；零连接、零路由动作 |
| 真实 INT / D12 | **BLOCKED**：无 `WIND_HUB_INT_MANIFEST`/`WIND_HUB_D12_MANIFEST`、无当前 SHA 的隔离供给世界（E2E_SUPPLY 要求的 Configuration/DG/G2/Collector/NATS/Sink/Redis/Kafka/Storage/TDengine/G1/Commander 与三协议 Task）、无独立授权的 DCEMS Vendor 镜像与许可。缺项清单=上述三类；未以 Mock、旧签发清单或历史 SHA 闭环替代 |
| FIND-AG fail-closed | **PASS**：`test_recovery_authority_wiring.py`+`test_fence_operator_recovery.py` 12/12 绿；权限拒绝面（grpc_authorization/gateway_writer_token/forwarder）43/43 绿（默认未配置权威→继续 fail-closed、配置不完整/缺证书/令牌冲突/角色分离四类拒绝在册） |
| FIND-AG 真实独立隔离权威 | **BLOCKED**：环境无真实外部证明方（mTLS/Bearer/持续 Fencing/epoch/审计链），不以 Mock、Sink 恢复或历史 SHA 闭环顶替 |

## 5. 发现与移交（交回 ChatGPT）

| 编号 | 级别 | 内容 | 处置 |
|---|---|---|---|
| R-1 | P3 | `verdict_from_junit` 以**子串** `prefix in message` 判定阻断，含 `BLOCKED:` 字样的真实断言失败会误归 BLOCKED（不假 PASS，但根因改道） | 建议改为消息首锚定或专用退出语义；本次不改（超出机械修复授权） |
| R-2 | P3 | `_run_pytest_verdict` 在 pytest 无 JUnit 报告的崩溃路径不落 `--output`，证据缺口 | 建议崩溃路径也落占位/原始退出码文件 |
| R-3 | P3 | `test_hung_native_write_is_quarantined…` 全量上下文时序 flake（0.1s 窗口/2s 预算路径），两解释器均现；非本提交引入 | 测试健壮性移交；首发失败保全 |
| R-4 | 声明既有 | 发行 Seed 停留 Schema 1.0.0 → release gate 两个 seed 阶段在受控迁移落地前恒 FAIL（xfail 已声明，fail-closed 正确） | 受控迁移 Seed 发布后解除；RELEASE 阻断项 |
| R-5 | 记录 | 3.12 段错误=CPython faulthandler×忙转竞态（8/8 复现）；产品触发面已随本修复消失，解释器脆弱性不宣称消除 | 3.12 正式资格待 canonical 环境重测 |

无实质新缺陷需要返工本提交的生产逻辑；R-1/R-2 为门禁工具改进建议，R-3 为既有测试健壮性，均不动本次冻结语义。

## 6. 验收总账

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
PY311_REGRESSION = PASS_WITH_LIMITATIONS   # 首发 1 flaky 既有用例失败保全；复跑与父基线证明非本提交引入
PY312_REGRESSION = BLOCKED                 # canonical wind-hub=3.11.16，3.12 无法过 env 身份契约；附 3.12 诊断证据
SINK_SHUTDOWN = PASS                       # 3.12 退出成立；取消/并发/共享端点/UNKNOWN/异常/在途/隔离逐项核验
SCHEDULER_ERROR = PASS                     # 错误先于完成回调可见；STOP 重启与资源释放成立
INT_D12_FIXTURES = PASS                    # TCP 显式关闭；INT-004 三协议+查询身份负例；D12 查询身份+拒复用负例（unit 口径）
SEED_ORIGINAL = FAIL                       # Schema 1.0.0 未迁移，双 --verify 红（xfail 声明一致，既有）；完整性 OK、哈希全程不变
SEED_REHEARSAL = PASS                      # 2.1.0 双 verify 绿、apply 幂等、56 触发器、49 DCEMS 点位、原件未动
RELEASE_GATE = FAIL                        # 退出码 1；seed×2 FAIL + backend-full BLOCKED(0 真失败)；七阶段 PASS
PERFORMANCE = MEASURED/BLOCKED             # 17 executed 达测（无冻结 SLA）；52 skip → 门禁 BLOCKED
SOAK = BLOCKED                             # 393 passed；9 例 INT manifest 阻断
ADS_HARDWARE = BLOCKED                     # 关闭态核验：非零退出+明确 BLOCKED，零连接零路由
REAL_INT = BLOCKED                         # 缺 manifest+隔离供给世界+Vendor 授权
REAL_D12 = BLOCKED                         # 同上
FIND_AG_FAIL_CLOSED = PASS                 # 55 用例（12+43）绿
FIND_AG_REAL_AUTHORITY = BLOCKED           # 无真实独立证明方
READY_FOR_MERGE = YES                      # 建议值；合并决定与执行由 ChatGPT 负责
READY_FOR_RELEASE = NO                     # Seed 迁移/RELELASE_GATE/PERFORMANCE/SOAK/REAL_INT/REAL_D12 未清
PRODUCTION_READY = NO                      # FIND-AG 真实权威 BLOCKED（按指令口径）
```

## 7. 证据索引

`docs/audit/release_qualification_20261212_evidence/`：`00-meta/`（各命令元数据：时间/解释器/SHA/退出码）、`01-static/`、`02-py311-targeted/`（含首发失败原文）、`03-parent-baseline/`、`04-reruns/`、`05-seed-chain/`、`06-py312-diagnostics/`（gather 矩阵+段错误复现率）、`07-py312-diag-targeted/`、`08-gates/`（release/performance/soak/hardware）、`09-find-ag/`。JUnit 原件（含完整 nodeid）留存于隔离目录 `junit/`，大盘 XML 未入库以控体量；需要时按 SHA 从隔离目录取用。
