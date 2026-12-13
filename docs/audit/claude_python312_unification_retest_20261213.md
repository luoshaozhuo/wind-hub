# Python 3.12 统一及 R-3 测试整改独立复测报告（20261213）

- 受审分支 `fix/release-qualification-20261212`，测试 SHA `b5147927017a5ec7ee40d2e906a9c00f8a89620d`
- 父提交 `306f8517eed9c27da5e116b85c36496e11d7fd01`（上轮报告），Tree `20c7ccfad02d99e1cfd24f42ef28f10e012a0805` —— 核验一致（远端=本地）
- 增量 27 文件 +181/-62；`git diff --check` 0；冻结设计、Seed、原报告及证据只读未动；无机械修复需要；未合并/PR/新分支/Tag/发布/强推/现场操作
- 用户已确定仅支持 Python 3.12.x、取消 3.11 矩阵；本轮全部测试在真实 wind-hub Conda Python 3.12.16（miniconda312 根，未伪造环境变量；PYTHONPATH=src 为该环境源码解析方式，已在证据注明）
- 证据：`docs/audit/python312_unification_retest_20261213_evidence/`（脱敏）；原始隔离目录 `/home/luosh/wind-hub-evidence/rq6-20261213-b5147927/`

## 1. 基线与增量审查

父/Tree/27 文件 +181/-62 全部与预期一致。增量要点：8 工作流→3.12；pyproject/lock/Ruff/mypy→3.12 基线（`>=3.12,<3.13`）；dev.py 与 ci_gate 强制 3.12.x（非 3.12 拒止 exit 2）；8 个 src 文件移除 `TypeAlias` 注解（纯赋值）；Dockerfile 三阶段改继承同一 `python-base`（python:3.12.16-slim@sha256:5b5fe8…）；ADS 独立项目（ads_symbol_export）requires-python 同步；新增 `test_python_baseline.py`；R-3 测试整改（`CountingTarget` 改记尝试 ID、`_exercise_hung_write` 共享主体、新增强制 UTC 前跳变体、过期分支断言 `loop_elapsed<5<=utc_elapsed`/恰清退一次/旧值单发/新值双试）。2s 写预算（`timeout_ms=100`→2.0s floor）与 2s 增长等待（`_wait_until` 默认）均未扩大 ✓。

## 2. 版本与包契约

| 项 | 结果 |
|---|---|
| `dev.py env` | **PASS**（Python 3.12.16） |
| `git diff --check HEAD^ HEAD` / `poetry check --lock` / `generate_rpc.py --check` | 全 0 |
| `fast --part backend-static` | **7/7 PASS**（结构/双 Seed/ruff/ruff-format/mypy/import-linter；需 PYTHONPATH=src——无裸跑时 import-linter 报找不到包属环境解析，非代码红，已留存） |
| `pytest tests --collect-only` | **3112** ✓ 与预期一致 |
| `test_python_baseline.py` | **4 passed** |
| `poetry build -f wheel`（隔离副本） | PASS（3.11 poetry 对 3.12 约束正确拒止；3.12 工具 venv 构建成功），Wheel `Requires-Python: >=3.12,<3.13` |
| Wheel/根项目/新锁/ADS 独立项目 | 四处基线一致（根与 ADS pyproject `>=3.12,<3.13`；锁 96 包版本零漂移=仅 marker 简化） |
| hat 栈 | hat-drivers **0.10.16** + hat-aio **0.7.16** 同步 ✓；上轮混装误归已由版本矩阵定案更正（组合损坏，非 Python 版本）；环境按锁精确同步 34 包后 **96/96 对齐、0 漂移、0 缺失** |
| Ruff（py312 靶）/mypy（3.12）/8 工作流（python-version 3.12）/命令入口 | 全部在册 ✓ |
| TypeAlias 移除运行时语义（8 文件） | **10/10 PASS**：标量 union isinstance（含 None 边界）、Mapping GenericAlias、Literal args、SqlValue、直方图 LatencyWindow 快照/吸收运算全部语义不变 |
| Dockerfile | `locked-requirements`/`contract-bindings`/最终阶段同继承 `python-base`（3.12.16-slim 同摘要） ✓ |
| 候选镜像（隔离 Docker、本地标签、未推未发） | 构建成功；镜像内 Python 3.12.16、hat 0.10.16/0.7.16、protobuf 6.33.6、grpcio 1.84.0、`import core…`+`hat.drivers.iec104` 全通、契约 pb2 绑定在册、OCI revision=测试 SHA |

## 3. 回归（3.12 串行，避 ADS 固定端口；首发保全）

| 套件 | 结果 |
|---|---|
| Set A | **707 passed / 1 skipped（EnergyManager 遥控遥调占位=NOT_RUN）/ 1 deselected**，exit 0 |
| Set B（Unraisable 升错误） | **155 passed**，exit 0 |
| iec104（iec104×2+protocol_sample_contract） | **106 passed**，exit 0 |

## 4. ADS 独立导出工具（ads-symbol-export 环境，TestServer 仅限本机，非硬件实证）

- 环境按 TESTING.txt：`conda create -n ads-symbol-export python=3.12` + `pip install -e ".[dev]"`；Python 3.12.16、pyads 3.6.0、PyYAML 6.0.4、`pip check` 净、`AdsTestServer` 可导入、入口 `ads-symbol-export` 存在 ✓
- 端口 48898 测试前无占用、测试后无残留监听 ✓
- 静态：compileall / ruff check / ruff format / mypy（14 文件 strict）**全 PASS**
- 集成（真实 ADS/TCP）：**31 passed，0 failed/0 errors/0 skipped**；单元（4 文件）：**96 passed**；XML 核验（5 文件）全部 0 failure/error/skipped
- 三轮稳定性：**3×31 passed**（启动/停止/端口释放/线程清理稳定）
- 独立部署（复制临时目录+全新 venv）：**127 passed**，无 wind-hub/src 依赖 ✓

## 5. R-3 二十批（独立进程，9 项/批）

`-k 'hung_native_write or stays_idle_below_threshold or expired_hung_write or rollback or second_batch_rechecks'`，9 项 = hung[system]+hung[steady]+**forward_step（强制 UTC 前跳）**+stays_idle[system]+stays_idle[steady]+expired_hung_write+rollback×2+second_batch_rechecks。

- **20/20 批全绿（每批 9 passed），零失败**；system/steady/强制前跳三类并存 ✓；主机时钟未修改 ✓。
- **外部探针复现前轮 +3.3s 台阶**（仅控 realtime 模块 UTC，offset=3.3s）：
  - 正常路径：免输入重试（calls 2→3）、隔离期原生调用 1 次、放行后 **2 调 1 确**、零丢弃、零泄漏 ✓
  - **前跳 3.3s**：`loop_elapsed<5<=utc_elapsed` 语义成立——**恰清退一次**（dropped=1、latest=0、`_retry_pending` 清、0 确认）、旧样本仅下发一次（测试 `sample_ids.count('s1')==1`）、新样本隔离期首次尝试后**周期重试**（calls≥cycles+2 / 探针 calls=3）、放行后**仅确认新样本**（evidence=[replacement/fresh]、尾两次尝试均为新值） ✓
  - 回拨恢复（rewind6）、长期超期（overrun）、跨批替换（cross_batch）探针场景全绿 ✓
- 判定红线核验：无提前丢弃、无真实停顿、无未到期零增长、无重发过期值、无跳过断言（20 批+探针双向）。

**三项分列**：产品行为=**PASS**（清退/暂停/重试/确认语义全部正确）；测试稳定性=**PASS**（20/20，强制前跳变体与主机钟解耦，原 3/40 [system] 时钟台阶失配已被前跳容错分支吸收）；主机时钟健康=**不健康**（前轮实测 ±2.8~3.8s 台阶，WSL2 运维问题，非产品缺陷）。

## 6. 发布门禁与裁决

- **RELEASE_GATE = FAIL**（exit 1）：test-structure/standard-seed/dcems-seed/ruff/ruff-format/mypy/import-linter/test-collection/e2e-matrix-contract（17/17）九项 PASS；backend-full **BLOCKED**（2721 例：**2619 passed / 0 真失败 / 37 errors 全为 `BLOCKED: WIND_HUB_INT_MANIFEST…` 环境阻断 / 65 skip**（TDengine/Kafka 真实服务环境门与 EnergyManager 占位））
- **PERFORMANCE = MEASURED/BLOCKED**（17 executed passed，52 skip，无冻结 SLA 只报 MEASURED）
- **SOAK = BLOCKED**（400 passed，9 errors 全为 INT manifest 阻断，0 真失败）
- **REAL_INT / REAL_D12 / ADS_HARDWARE / FIND_AG_REAL_AUTHORITY = BLOCKED**（无本 SHA 有效供给与授权；旧 manifest/历史 E2E/Mock/ACK 均未采用）
- EnergyManager 遥控遥调占位 = **NOT_RUN**

## 7. 总账

```ini
SOURCE_SHA_VERIFIED = PASS
PYTHON312_UNIFICATION = PASS        # 四处基线 >=3.12,<3.13；96 包零漂移；TypeAlias 语义 10/10；Dockerfile 同摘要；候选镜像核验通过
STATIC_CHECK = PASS                 # 3112 收集、fast 7/7、baseline 4/4、隔离构建
REGRESSION = PASS                   # Set A 707 / Set B 155 / iec104 106，首发全绿
ADS_SYMBOL_EXPORT = PASS            # 静态 4 项+集成 31+单元 96+三轮 3×31+独立部署 127；TestServer 非硬件实证
R3_STABILITY = PASS                 # 20/20 批×9 项
R3_PRODUCT_BEHAVIOR = PASS          # 前跳恰清退一次/旧值单发/新值双试/仅确认新值/免输入重试/2 调 1 确/零丢弃
R3_TEST_STABILITY = PASS
R3_HOST_CLOCK_HEALTH = FAIL_HOST_CLOCK   # 运维问题，非产品
RELEASE_GATE = FAIL                 # 0 真失败；37 INT manifest 环境阻断
PERFORMANCE = MEASURED/BLOCKED
SOAK = BLOCKED
REAL_INT = BLOCKED
REAL_D12 = BLOCKED
ADS_HARDWARE = BLOCKED
FIND_AG_REAL_AUTHORITY = BLOCKED
READY_FOR_MERGE = NO                # PRODUCTION_READY 未达 YES
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

残余：发布门禁清零依赖真实 INT/D12 供给与 Vendor 授权；主机时钟台阶为运维项。

## 8. 证据索引

`docs/audit/python312_unification_retest_20261213_evidence/`：`00-meta/`、`01-contract/`（env/lock/genrpc/fast/collect/baseline）、`02-wheel-image/`（Wheel 契约+镜像核验）、`03-typealias/`（运行时语义 10 项）、`04-regression/`、`05-ads-export/`（静态/集成/单测/三轮/独立部署）、`06-r3/`（二十批+探针 3.3s 台阶+旁证场景）、`07-gates/`。JUnit/镜像/ADS XML 原件留存隔离目录。
