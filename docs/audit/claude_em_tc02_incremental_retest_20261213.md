# EnergyManager EM-TC-02 独立增量复测报告（20261213）

- 受审分支 `fix/release-qualification-20261212`，测试 SHA `c6a14a1c37d61274791cdd2d8c3b97389c26f853`
- 父提交 `506cc3cb5d49996fe23ecc7d34a37ed1cd3fe18e`（上轮报告），Tree `a2f69740ff96c74bea470d2f0dae3bf602a99da3` —— 核验一致（远端=本地）
- 预期增量核验一致：**仅** `tests/energy_manager/test_runtime_service.py`（+204/-114 主体）与 `tests/scripts/ci/test_module_tc_ledger.py`（+9/-6）；**src、冻结设计、Seed 原件、历史证据零变更**；`git diff --check` 0；无机械修复需要
- 禁项遵守：未新建分支/PR/合并/强推/Tag/发布/真实发令/硬件连接/改主机时钟/删围栏
- 执行环境：真实 wind-hub Conda Python 3.12.16（miniconda312 根 `/home/luosh/miniconda312/envs/wind-hub/bin/python3`，未伪造身份；PYTHONPATH=/home/luosh/wind-hub/src 为该环境源码解析方式）；锁 96 包 **0 漂移**
- 证据：`docs/audit/em_tc02_incremental_retest_20261213_evidence/`（脱敏）；原始隔离目录 `/home/luosh/wind-hub-evidence/rq7-20261213-c6a14a1c/`

## 1. 增量审查

`test_runtime_service.py`（6 用例）以 `_RespDouble`（Redis RESP 替身）+`_CommanderDouble`（Commander 替身）+`_ConfigurationDouble`（真实 SQLite 副本配置服务）+`_run_serve`（**真实 EnergyManager 启动与 gRPC 鉴权拦截器**）构成测试栈；`_seeded_database` 经 `rehearse_configuration_schema` 从**发行 Seed 生成副本**装配（原件只读）。新用例 `test_remote_enable_and_target_with_valid_measurements` 即 EM-TC-02 遥控遥调主体；台账登记该节点并移除 `EM-TC-02/remote-enable-skip`、`EM-TC-02/acceptance-not-execution` 两缺口（EM-TC-05/unclear-settled-commands 等缺口保留）。

## 2. 静态与契约（PY312）

| 项 | 结果 |
|---|---|
| `dev.py env` | PASS（3.12.16） |
| `git diff --check HEAD^ HEAD` / `poetry check --lock` | 0 / PASS（仅弃用告警） |
| `fast --part backend-static` | 7/7 PASS |
| `pytest tests --collect-only` | **3112** ✓；**上轮跳过节点已实际执行**（`test_remote_enable_and_target_with_valid_measurements` 在册） |

## 3. 测试执行（每批独立进程、JUnit/退出码/时间留存、失败不覆盖、skip/xfail/deselected 分列）

| 批次 | 结果 | 退出码 |
|---|---|---|
| EM+台账（Unraisable 升错误） | **166 passed**（0 skip/0 xfail；含新用例） | 0 |
| Set A（not hardware） | **708 passed / 0 skipped / 1 deselected**（上轮 skip=NOT_RUN 占位**已从 skip 消失**） | 0 |
| 重复批 ×20（`test_remote_enable_and_target_with_valid_measurements` 独立进程） | **20/20 全绿** | 0×20 |
| runtime_service 模块 ×3 连批 | **3×6 passed** | 0×3 |

端口（`_free_port` 动态分配）、未回收任务（`_stop_serve`/finally 全栈收尾 + 3 连批无残留）、gRPC/RESP 连接（替身随栈关闭）、UTC 台阶（20+3 批零失败）均无异常；未重试覆盖、未放宽断言、未改时钟、未改等待预算。

## 4. EM-TC-02 逐项裁决（按源码与现场测试记录）

| 判据 | 裁决 | 证据 |
|---|---|---|
| 仅 SQLite 副本装配、原件不动 | ✓ | `_seeded_database` 经 rehearse 输出至 tmp；发行 Seed 只读 |
| 电场与设备标识 | ✓ | FARM_ID/DEVICE_ID 写入 serv_energy_manager_point（scope FARM/DEVICE） |
| P/Q 单位 | ✓ | `EnergyPointBinding.unit` 按 role 取 kW/kvar（`_READINGS`） |
| 有效测量 | ✓ | `valid_for_s=30.0`；REDIs 键 `em:{owner}:{role}` 供给有效读数 |
| 权限 | ✓ | 匿名→UNAUTHENTICATED、错误角色→PERMISSION_DENIED（真实拦截器，549-561 行） |
| 功能力/模式 | ✓ | mode options absolute、kp=1.0 经 options 序列化写入 |
| 设备 revision | ✓ | `command.expected_revision == "revision-1"` |
| 可写点映射 | ✓ | `command.point_id == "commander-point-p"` |
| 无映射/未就绪 → DEGRADED、拒使能、零下发 | ✓ | scope 用例以 DEGRADED 起步并拒匿名/越权；`test_incomplete_physical_model_fails_closed` fail-closed |
| 三级生效（服务/AGC/设备 P） | ✓ | 三次 `SetControlEnabled` 各 accepted+effective_enabled、request_id 回显 |
| 过期目标拒绝且零提交 | ✓ | INVALID_ARGUMENT 且 `not commander.submissions` |
| **合法 800 kW 目标重复原请求返回相同受理结果** | **未覆盖** | 测试仅单次 `SetControlTarget`；无同 request_id 重放断言（缺口，见 §6） |
| 单批单命令、设备、点、版本 | ✓ | `(batch,) = submissions`、`(command,) = batch.commands` |
| 0.5 kW 真实策略容差 | ✓ | 容差 `{0.5}` 自副本 DB `allocation_policies` 读回（ConfigurationReader 独立读），`|cmd−800|≤0.5` |
| 假阳性检查 | ✓ | 多源交叉：DB 独立读回 + 替身实收命令 + 健康状态轮询，非自证回显 |
| Commander 受理且 io_settled=False | ✓ | 替身 `SubmitCommandsResponse(accepted=True)`（io_settled proto3 默认 False）；受理后无再下发 |
| ≥2 次查询同一提交 ID、期间仅一批 | ✓ | 2×`queries.get()==batch.request_id`、`len(submissions)==1` |
| 受理≠执行区分、台账移除范围 | ✓ | 上述查询行为断言；台账仅移除 remote-enable/acceptance 两缺口，EM-TC-05 缺口保留 |
| 显式 UNKNOWN/最终结算/现场执行 | **另列未覆盖** | 台账 EM-TC-05/unknown-request-id、unclear-settled-commands 仍开——**不宣称 EM-TC-05 全覆盖** |
| 停 Commander 前 READY→断连 DEGRADED→恢复 READY→停机无遗留 | ✓ | `test_dependency_outage_is_visible_and_shutdown_converges` |

**真实性边界**：EnergyManager 启动与 gRPC 鉴权为真实被测面；Redis 与 Commander 为**本地替身**——本轮证据**不归入真实 INT/D12，亦不作物理执行证明**。

## 5. 分项裁决

- **EM_TC_02 = PASS_WITH_LIMITATION**：除“重复原请求同受理结果”未断言外全部判据成立（该项交回 ChatGPT 补断言，不自行补写）。
- **EM_UNSETTLED = PASS（受理级）**：受理后 io_settled=False、同提交 ID 多查、仅一批、无重发；显式 UNKNOWN/最终结算/现场执行未覆盖（不宣称 EM-TC-05 全覆盖）。
- **EM_RECOVERY = PASS**：READY→DEGRADED→READY 恢复链 + 停机收敛 + 20/20 与 3 连批零残留。
- **重复批次 = PASS**：20/20 单测批 + 3×6 模块批。

## 6. 缺陷与移交

| 项 | 级别 | 内容 | 处置 |
|---|---|---|---|
| EM-TC-02/idempotent-repeat | P3 覆盖缺口 | 判据“合法 800 kW 目标重复原请求返回相同受理结果”无断言（单次 SetControlTarget） | 交回 ChatGPT 补测试断言；禁自行补写 |
| EM-TC-05/unknown-request-id、unclear-settled-commands | 既有开缺口 | 显式 UNKNOWN/最终结算/现场执行仍未覆盖 | 台账在册，不宣称全绿 |

## 7. 发布门禁（授权隔离环境，本地规则）

| 门禁 | 裁决 | 明细 |
|---|---|---|
| release --part backend | **FAIL** | 九阶段 PASS 含双 Seed；backend-full **BLOCKED**（2721 例：**2620 passed / 0 真失败** / 37 errors 全为 `BLOCKED: WIND_HUB_INT_MANIFEST…` 环境阻断 / **64 skip**=TDengine/Kafka 真实服务门，EM 占位 skip 已消失） |
| performance | **MEASURED/BLOCKED** | 17 executed passed（无 SLA 只报测量）；52 skip |
| soak | **BLOCKED** | 400 passed；9 errors 全为 INT manifest 阻断；0 真失败 |

真实项：**REAL_INT / REAL_D12 / ADS_HARDWARE / FIND_AG_REAL_AUTHORITY = BLOCKED**（无本 SHA 合规 manifest、Vendor 授权或现场条件；未借旧证据或替身转绿）。主机时钟健康单列：此前已测 WSL2 ±2.8~3.8s 台阶（运维项，本轮 20+3 批未受影响）。

## 8. 总账

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
EM_TC_02 = PASS_WITH_LIMITATION   # 重复原请求受理幂等未断言
EM_UNSETTLED = PASS               # 受理级；UNKNOWN/结算/现场执行另列
EM_RECOVERY = PASS
REPEAT_BATCHES = PASS             # 20/20 + 3×6
RELEASE_GATE = FAIL               # 0 真失败；37 INT manifest；EM 占位 skip 消失
PERFORMANCE = MEASURED/BLOCKED
SOAK = BLOCKED
REAL_INT = BLOCKED
REAL_D12 = BLOCKED
ADS_HARDWARE = BLOCKED
FIND_AG_REAL_AUTHORITY = BLOCKED
READY_FOR_MERGE = NO
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

## 9. 证据索引

`docs/audit/em_tc02_incremental_retest_20261213_evidence/`：`00-meta/`、`01-static/`、`02-em-ledger/`、`03-setA/`、`04-repeat/`（20 批+3 模块批）、`05-gates/`。JUnit 原件留存隔离目录 `junit/`。
