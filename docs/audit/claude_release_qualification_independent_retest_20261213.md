# 发布资格整改独立复测报告（20261213）

- 受审分支 `fix/release-qualification-20261212`，测试 SHA `78f3a664de3cfc143b83f52004d8959f63390716`
- Tree `cb1ec706cc92a979ed541b637a84017958bdd3c7`，父提交 `6264d6b0f8dbc85918ec5bd47b0a5fa475f95bd1` —— 全部核验一致（远端=本地）
- 增量（父→HEAD）17 文件 +146/-50 含一个 SQLite 二进制；合计（上次独立报告 b795c3a31→HEAD 两整改）21 文件 +396/-102，**含父提交 6264d6b0 的 R-3 生产修复**（`src/sink_service/application/realtime.py` UTC 回拨/单调寿命/逐批复核）
- 历史报告中 1234a578a 非本次目标；`git diff --check b795c3a31 HEAD` 退出码 0；冻结区域（docs/design、third_party）零改动
- 审查者：Claude Code（独立审查/静态/测试/脱敏审计；未改冻结设计、发行 Seed、旧报告、生产逻辑、测试语义、Fixture、门禁；无机械修复需要；未合并/开分支/PR/Tag/发布/强推/接触现场设备）
- 证据：`docs/audit/release_qualification_independent_retest_20261213_evidence/`（脱敏）；原始隔离目录 `/home/luosh/wind-hub-evidence/rq4-20261213-78f3a664/`

## 1. 变更审查（b795c3a31→HEAD 合计 21 文件）

| 面 | 内容 | 审查结论 |
|---|---|---|
| R-3 生产修复（6264d6b0，realtime.py +75） | `_latest` 值改 `(sample, admitted_at+remaining)` 单调死线；`_fresh`→`_remaining_seconds`；offer 拒未来值/拒老化；`_evict_expired` 双时钟清退；`_writable` 逐批复核（对象同一性/到期/未来值→置 `_retry_pending`）；空批跳过；per-chunk 重读 now/tick | 语义完整：回拨不延长寿命、暂停发送且保确认基准、恢复后免输入重试、逐批防覆盖/过期出站 |
| R-2 扩展（ci_gate.py +28/-?） | 新增 `exit_mismatch` 分支：JUnit 完整但退出码非零时**保留原用例**并追加 `ci_gate.runner` 错误（包 `<testsuites>` 双根），记录 `pytest_returncode`，重读裁决 | 上轮 R-2a 残余闭合 |
| Seed 迁移（sqlite3 二进制 + rehearse/部署测试） | 分支 Seed 迁至 2.1.0；rehearse 兼容 1.0.0/2.1.0 双输入；`test_shipped_seed_is_canonical` 移除 xfail 并双参实跑+原件零改断言；D12 示例 schema_version 2.1.0；长运行预检断言同步 | 一致 |
| 测试资源回收 | delivery conftest 自动围栏（RealtimeEngine._run 泄漏即 fail）；Modbus `_WireServer` 收录客户端 writer+处理任务并在 `__aexit__` 回收；hung 测试补持续交付断言 | 对应上轮僵尸引擎/夹具泄漏观察 |

## 2. 静态与双版本定向回归

### 静态（PY311 canonical：wind-hub 3.11.16）

| 命令 | 结果 |
|---|---|
| `git diff --check b795c3a31 HEAD` | 0 |
| `ci_gate fast --part backend-static` | **7/7 PASS**（test-structure/**standard-seed**/**dcems-seed**/ruff/ruff-format/mypy/import-linter） |
| `pytest tests --collect-only -q` | **3104** ✓ 与本地预期一致 |
| `poetry build -f wheel`（隔离副本） | PASS，`wind_hub-0.1.0-py3-none-any.whl` sha256 8ae7e52b… |

### PY312（第二 Conda 根 `/home/luosh/miniconda312`，环境真名 wind-hub，3.12.16，未伪造身份）

- `dev.py env` **PASS**（合规身份）；依赖已按 poetry.lock 对齐（protobuf 6.33.6/grpcio 1.84.0/grpcio-tools 1.81.1/import-linter 2.6 等）。
- **Set A/Set B = BLOCKED（第三方阻断）**：poetry.lock 钉的 `hat-drivers 0.10.10` 在 CPython 3.12 导入即 `TypeError: Expected a list of types…Got <class hat.drivers.iec60870.link.common.Connection>`（`iec60870/link/unbalanced/slave.py:16` 的 ParamSpec 求值）；仓库链路经 `core.infrastructure.__init__→iec104` 普遍触达 → 3.12 定向集/R-3 批量均不可收集。最小复现已留存；3.11 同导入正常。**解除条件**：hat-drivers 发布 3.12 兼容版或调整 pin（交回 ChatGPT）。
- 3.12 可运行面（realtime 纯模块）已用于回放装置验证（见 §3）。

### 定向回归计数（首发保全、失败不覆盖）

| 批次 | 结果 | 退出码 |
|---|---|---|
| Set A 首发（configuration_service/scripts/control_wiring/delivery/network/ads/energy_manager/configuration_runtime） | **699 passed / 1 skipped / 1 deselected** | 0 |
| Set B 首发（modbus_fallback/delivery/schema/ci_gate/deployment/long_run/d10，`-W error::PytestUnraisableExceptionWarning`） | **151 passed** | 0 |
| 环境事故 ×1（误用 3.12 解释器的 Set B 尝试） | 收集错误 exit 4，如实记录非测试结果 | 4 |
| 标签误置 ×1（“23-setA-py312-partial”实为 3.11 交叉批） | 全绿，报告中更正标注 | 0 |
| 完整上下文带探针 ×4 | 4× 699 passed | 0 |

**跳过逐项**：Set A 唯一 skip = `tests/energy_manager/test_runtime_service.py:564`（遥控受理/遥调生效/循环下发需要更完整测量替身的**既有占位**）→ 记 **NOT_RUN**，不判 PASS。门禁 backend-full 的 65 skips 源级归类：storage lifecycle/ingestion 的 TDengine/Kafka 真实服务门、docker build context 等环境前置（合法 skip）。37 个“errors”全部为 `BLOCKED: WIND_HUB_INT_MANIFEST is required for real INT` 环境阻断。

**Modbus 超时夹具回收**：`test_timeout_does_not_retry_gap` 断言（PY311）：超时后 `server.requests == [(3, 0, 7)]`（单条合并请求、**无拆包重试**）；`__aexit__` 关闭全部客户端 writer 并 gather 全部处理任务；用例外二次断言 `all(writer.is_closing() and task.done())`（**关闭监听后无任务泄漏**）；`-W error::PytestUnraisableExceptionWarning` 下 151/151 绿。PY312 侧同因 BLOCKED。

## 3. R-3 独立复现与反证

### 批量稳定性（独立进程保全每批）

- PY311：5 项（hung_native_write / stays_idle_below_threshold / rollback×2 / second_batch_rechecks）×10 批 = **9 绿 / 1 红**；BATCH_2 现同款失败（hung_native_write 的 2s 增长等待超时，`timed out waiting for engine state`，批耗时 4.46s）。首发失败保全。
- 带探针完整上下文 ×4：全绿（探针开销掩盖 flake）。
- PY312 侧 BLOCKED（hat-drivers）。

### 受控回放（隔离目录，仅控制 realtime 模块 UTC 读数；真实事件循环/调度器/_SerializedTarget/2s 写预算保留；b795c3a 与 HEAD 对照）

主场景：on_change 原生写挂起；另一引擎先确认 10（绝对阈值 5）；预算前 ~100ms 回拨 UTC 3s 跨过首个 UNSETTLED 与清扫，再恢复。

| 检查项 | HEAD 78f3a664 | b795c3a（旧） |
|---|---|---|
| 任务同属真实循环 | PASS | PASS |
| 回拨期不下发未来值（出口调用数冻结） | **PASS**（1→1） | PASS |
| 隔离期原生调用一次 | PASS | PASS |
| 首个 UNSETTLED 观测 | PASS | PASS |
| 样本存留/清扫不误删 | **PASS**（latest=1/dropped=0） | **FAIL**（latest=0/dropped=1，回拨清扫误删） |
| 确认基准保留 | PASS | PASS |
| 恢复后免输入重试 | **PASS** | **FAIL**（无重试） |
| 恢复后原生仍一次 | PASS | PASS |
| 健康出口挂起/隔离期持续交付 | PASS（4 条） | PASS |
| 10→11 不多发 | **PASS**（batches=4） | **FAIL**（batches=5，基准丢失致误发） |
| 解除后总原生两次/只确认一次 | **PASS**（2/1） | **FAIL**（1/0，永不恢复） |
| dropped 不膨胀 | PASS | **FAIL** |
| 确认证据唯一 | PASS | **FAIL** |
| 任务清理 | PASS | PASS |

**受控复现裁决**：HEAD 17/17 全绿（`_writable` 决策日志：回拨期连续 False+retry_pending=True，恢复后 True）；b795c3a 复现历史故障机制（回拨清扫丢样本+丢确认基准→丢重试、10→11 误发、解除后不恢复）。**历史故障归因（分开裁决）**：历史全量上下文 flake 的特征签名（丢重试 + stays_idle 同批误发）与该机制一致，结合 WSL2 环境 UTC 台阶可能性，判“与真实时钟台阶一致（consistent-with），未直接捕获主机时钟跳变证据”；且批量复测仍现 ~10% 同款挂起写失败（BATCH_2），其机制（非回拨路径，2s 内调度零增长）**根因未定**。

**旁证**：无回拨对照 5/5 绿；已老化/未来值拒入绿；前跳过期、长回拨、500+ 点跨批过期与替换由仓库自带 `test_clock_rollback_pauses_only_admitted_samples_until_original_deadline`、`test_second_batch_rechecks_expiry_and_replacement` 覆盖并全绿（我的独立装置两项因瞬时确认设计误置而不适用，已注明）；delivery conftest 任务清理围栏在案。

**R-3 = NOT_CLOSED**：UTC 回拨语义修复成立且经双 SHA 对照实证；但历史 flake 本体（hung_native_write 间歇调度零增长）未修复、根因未定，交回 ChatGPT。

## 4. Seed 与门禁

- 旧库（`git show 6264d6b0:deploy/…`）：sha256 **363156224…** ✓ 预期；`--verify` 红（unsupported Schema version，只读、不迁移）✓；原件全程只读。
- 当前库：sha256 **fe9b05c5…** ✓ 预期目标。
- `_prepare_release_seed` 双版本构造：旧 1.0.0→迁移（2.1.0/ebf9064a…，确定性）；当前→字节一致往返（=原件哈希）；源库不变；重复构造 `FileExistsError` 拒覆盖；产物 2.1.0、**49 表、22 视图、56 触发器、49 DCEMS 点、三条端点**（ems_power_sim/gateway_meter_sim/power_history_sim）、完整性 ok、外键 ok、既有业务数据 449 点保留；幂等（重复 apply 0 变更、哈希稳定）。
- 运行时拒启：`test_startup_rejects_legacy_database_without_migration` 绿（1.0.0 库 ValueError 拒启、不落 live 库、字节零改、无暂存残留）。
- xfail 移除：`test_shipped_seed_is_canonical` 双参（align_standard_seed/align_dcems_seed）真实执行 PASS×2 且断言原件零改 ✓。
- D12 示例 `schema_version: 2.1.0` 与长运行预检断言同步 ✓。

### R-1/R-2 独立复测（真实 pytest JUnit）

| 场景 | 期望 | 实测 |
|---|---|---|
| pytest.fail / 显式断言消息前缀 / setup 包装（BLOCKED:） | blocked | BLOCKED×3 ✓ |
| 普通断言/比较差异/回溯含 BLOCKED:/意外前缀/ValueError 包裹 | 不误归 | failures×5，blocked=0 ✓ |
| 混合（blocked+真失败） | FAIL 优先 | FAIL ✓ |
| 缺失报告（os._exit(139) 受控崩溃）+旧输出残留 | FAIL+runner XML | suite=ci_gate.runner、rc=139、旧文件覆盖 ✓ |
| 截断 JUnit | FAIL（malformed） | ✓ |
| 空集（exit 5） | NOT_RUN | ✓ |
| 仅 skip | BLOCKED | ✓ |
| 仅 xfail | BLOCKED | ✓ |
| 仅阻断（缺 manifest 语义） | BLOCKED | ✓ |
| 真失败 | FAIL | ✓ |
| **绿 XML+退出码 1/2/139** | **保留原用例+追加 ci_gate.runner 错误** | 三档均原用例保留、runner 错误在册、rc 记录 1/2/139、重读裁决 FAIL 与 stdout 一致 ✓ |
| testsuite / testsuites 双根 | 均保留并追加 | ✓（多套件 `[s1,s2,ci_gate.runner]`；单套件包装后保留） |

受控退出 139 明确不计真实段错误复现；主进程全程零危险操作。

## 5. 正式资格分项

- Docker 核验：daemon 29.2.1 可用、无遗留测试容器、项目归属可核。**Docker 就绪**时 CLI/Storage/Kafka 用例真实执行：33/33 绿（123s，含 2 CLI 部署预检与 Storage/Kafka 容量业务断言，未被改判环境阻断）。**Docker 不可用核查**（隐藏 docker 可执行）：退出非零（1）且断言消息明确 `BLOCKED: …Docker daemon`（失败/夹具错误均归 blocked）✓。
- RELEASE_GATE = **FAIL**（exit 1）：test-structure/standard-seed/dcems-seed/ruff/ruff-format/mypy/import-linter/test-collection/e2e-matrix-contract（17/17）九项 PASS；backend-full **BLOCKED**（2615 passed / **0 真失败** / 37 全为 INT manifest 阻断 / 65 skip）。门禁 fail-closed 语义正确。
- PERFORMANCE = **MEASURED/BLOCKED**（17 executed passed，52 skip，无冻结 SLA 只报 MEASURED）。
- SOAK = **BLOCKED**（396 passed，9 全为 INT manifest 阻断，0 失败）。
- ADS_HARDWARE = **BLOCKED**（关闭态：`env -u WIND_HUB_ENABLE_ADS_HARDWARE` 退出 1 + 明确 BLOCKED，零连接零加路由）。
- REAL_INT / REAL_D12 = **BLOCKED**：无本 SHA 隔离供给、无有效签发 manifest、无 Vendor 授权；`/tmp/int-signed.json` 为历史签发物**不复用**。
- FIND_AG_FAIL_CLOSED = **PASS**（55/55：默认拒绝+四类拒绝面）。
- FIND_AG_REAL_AUTHORITY = **BLOCKED**（无真实独立隔离证明方；不以模拟/历史 SHA/Sink 恢复替代）。

## 6. 总账

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS                  # 3104 收集一致、双 Seed PASS、隔离构建 PASS
PY311_REGRESSION = PASS_WITH_LIMITATIONS   # 699+151 首发全绿（1 NOT_RUN 占位如实记）；R-3 批量 1/10 flake 在案
PY312_REGRESSION = BLOCKED           # hat-drivers 0.10.10（lock 钉）3.12 导入 TypeError；env 身份合规但依赖不兼容
R3_CONTROLLED_REPLAY = PASS          # HEAD 17/17；旧 SHA 受控复现历史机制（回拨清扫丢样本/丢基准/丢重试/10→11 误发）
R3_HISTORICAL_FLAKE = NOT_CLOSED     # 批量仍 ~10%（BATCH_2 同款），非回拨路径根因未定
SEED = PASS                          # 双哈希预期、双版本构造、拒覆盖、幂等、49/22/56/49 点/三端点、运行时拒启、xfail 移除实跑
JUNIT_R1 = PASS
JUNIT_R2 = PASS                      # 含绿 XML+非零退出追加 runner、双根、skip/xfail/空集/缺失/截断/旧输出
MODBUS_CLEANUP = PASS_WITH_LIMITATIONS   # PY311 回收/无泄漏/无拆包重试实证；PY312 BLOCKED
RELEASE_GATE = FAIL                  # backend-full BLOCKED（0 真失败；37 INT manifest）
PERFORMANCE = MEASURED/BLOCKED
SOAK = BLOCKED
REAL_INT = BLOCKED
REAL_D12 = BLOCKED
ADS_HARDWARE = BLOCKED
FIND_AG_FAIL_CLOSED = PASS
FIND_AG_REAL_AUTHORITY = BLOCKED
READY_FOR_MERGE = NO                 # 未达生产准入（FIND-AG 真实权威 BLOCKED + R-3 未闭合），按规程不合并
READY_FOR_RELEASE = NO               # 门禁未清
PRODUCTION_READY = NO
```

## 7. 证据索引

`docs/audit/release_qualification_independent_retest_20261213_evidence/`：`00-meta/`、`01-static/`、`02-targeted/`（首发与事故记录）、`03-r3/`（十批+探针+对照回放决策日志）、`04-seed/`（双版本构造链）、`05-junit-matrix/`（R-1/R-2 十三场景）、`06-gates/`、`07-docker/`。JUnit 原件留存隔离目录 `junit/`。
