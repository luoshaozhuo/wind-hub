# wind-hub 第十六轮集中增量独立验收报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `cf27c41997b54c8126287446fa9c82b518b2c9eb`（父 `b5b65b9d6…`、Tree `bfe6f037…` 核验一致；**12 文件 +699/-79** ✓；设计书/门禁判据/覆盖台账内容（除核销登记）/历史证据零改动）
- **重绑定被测 SHA** `890af4e2af0b5c99d70046d37a763e1b8b8e1b23`（机械修复：E501 拆行+format，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；增量口径（未执行 20 轮/全量 release/INT/D12/performance/soak）
- 证据：`docs/audit/round16_incremental_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq16-cf27c41/`

## 1. 基础检查

SHA/Tree/父/12 文件 +699/-79 一致；`fast --part backend-static` 首发红（E501+format）→机械修复后 **7/7 PASS**；两套 TC 台账同会话 **47 passed/0 failed**——**P2 修复确认**（COL/CFG/GW-TC-02 代表数回到 1-6）；新增 nodeid 可追溯（tc_nodeid 绿）；**74 = 34 已核销 + 40 OPEN** ✓（仅核销十五轮 4 项：EM/Collector/Gateway/DG；recovery-time-baseline 已转 E 外部环境类 ✓）。

## 2. EnergyManager 生产审查（3 文件）与回归

| 判据 | 结论 |
|---|---|
| P/Q 双周期与单周期身份对应 | ✓ `TrackedRequest.cycle_for`：双周期 P→[0]/Q→[1]、单周期唯一、缺失返回空不推测 |
| 回执/查询/周期/request_id/command_id/设备通道一致 | ✓ `_command_channel` 唯一映射（歧义即 RunnerError）、回执三元组 zip strict、状态/结果一致断言 |
| dispatch_config_hash | ✓ 提交时自 joint.config_hash 录入、journal 增列、帧携带原下发配置身份 |
| SQLite 迁移/重启/回执丢失/损坏拒绝 | ✓ ALTER 渐进迁移、既有断言簇保持（138 用例） |
| 旧日志缺 Hash 不冒充 | ✓ 缺失置空不回填当前 Hash（cycle_for 同口径） |
| UNKNOWN/io_settled/隔离/禁重发 | ✓ `_is_settled` 语义未动 |
| Watch 过滤/双通道分帧/Gap/撤权/背压 | ✓ `_execution_frames` 逐周期分帧、拒绝帧按原候选周期不捏造身份、双通道共享原请求号 |
| 新执行帧对既有订阅消费者影响 | ✓ 同 topic 每周期一帧+cycle_id——既有消费断言（watch_revoke 等）在 138 内同步更新并通过 |

EM 模块回归 ×3：**3×138 passed / 1 failed**（见缺陷）。异步执行关联与重启恢复用例（execution_frames/重启载入）3 轮均绿。

## 3. 新缺陷（交回 ChatGPT）

| # | 级别 | 内容 | 最小复现 |
|---|---|---|---|
| 1 | **P1 回归** | `test_remote_enable_and_target_with_valid_measurements` **9/9 一致失败**（首发+隔离 5+EM 模块 3）：gRPC `wait_for_connection` TimeoutError——EM serve 在目标下发受理路径中辍（疑新 `_command_channel` 唯一映射或 `_publish_execution` 分帧抛错杀死 serve 任务）。十五轮该用例 80/80 绿，**本轮 EM 生产变更为直接嫌疑** | `python -m pytest tests/energy_manager/test_runtime_service.py::test_remote_enable_and_target_with_valid_measurements` |

## 4. 十项增量裁决（变更集 71 passed/6 SKIP 首发保全）

| 项 | 裁决 | nodeid/证据 | 剩余判据 |
|---|---|---|---|
| CMD-TC-01/cold-start-not-ready | **可核销** | test_persistence_service_health.py::test_cold_native_route_stays_unready_without_authority（7 断言：未授权 not ready/PermissionError/零持久化/零原生写/干净停机）实跑绿 | — |
| CMD-TC-03/query-rpc-surface | **可核销** | test_cli_receipt.py::test_cli_receipt_loss_and_result_queries_never_resubmit（15 断言：真实 SQLite+QueuedExecutor+RPC+CLI、三态、跨调用者隔离、零重发、脱敏）实跑绿 | 受控协议会话不计真实工业联测（外部项另列） |
| CLI-TC-04/remaining | **可核销** | 同上（受理/结果查询/断连零重发/回执返回前关连） | — |
| GW-TC-03/reload-states | **可核销** | test_reload_diagnostics.py::test_reload_replaces_only_changed_view_and_fences_its_lease（20 断言：变更视图替换+旧租约失效+未变复用+旧事件不重发+旧 revision 拒）实跑绿 | — |
| GW-TC-04/rpc-watch-diagnose | **仍缺测试** | 同用例覆盖诊断前后零新增写/UNKNOWN/stage 证据 ✓ | **仿真命令成功路径**（SimulateCommand 正向）未覆盖 |
| SINK-TC-03/reload-states | **可核销** | test_realtime_real_link.py::test_supervised_stop_reload_and_diagnose_preserve_delivery_ownership（16 断言：配置换代保所有权、新配置生效、仅新目标收数）实跑绿 | — |
| SINK-TC-03/watchdog-stop | **可核销** | 同用例（STOP 跨两次监督轮询保持、旧进程/连接释放 all closed）实跑绿 | — |
| COMMON-TC-01/diagnose-behavior | **仍缺测试** | 已证零副作用：collector（零发布零写）、gateway（零新增写）、DG（snapshot 零副作用）；本轮 sink 报告仅 NOT_RUN 记录 | **commander/storage/sink 模块**只读诊断零副作用独立断言缺 |
| STO-TC-002-01/cold-repin-readback | **可核销** | test_semantic_repin.py 三用例（双版本交替 pin/历史绑定/版本选择/不可变归档/关闭重开/非法候选零部分 pin/跨农场拒绝）实跑绿——多版本重 pin 实证补齐 | 离线链路实测=外部环境项（root 挂载）另列 |
| EM-TC-03/backpressure-gap-association | **仍缺测试** | §2 执行帧关联（cycle/request/command 逐周期）已证 | **计算中间量证据**与完整周期（输入→中间量→P/Q→结果）链仍缺 |

## 5. 总账（被测 SHA 890af4e2a = cf27c41 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
P2_LEDGER_LIMIT = PASS             # 3 TC 代表数回 1-6
TC_NODEID_LEDGER = PASS
CLOSED_34_VERIFIED = PASS          # 74=34+40；recovery-time-baseline 转 E
EM_EXECUTION_CORRELATION = PASS    # 分帧/身份/Hash 语义绿（回归缺陷另列）
EM_JOURNAL_MIGRATION = PASS
COMMANDER_STARTUP_FENCE = PASS     # 可核销
COMMANDER_RESULT_QUERY = PASS      # 可核销
CLI_RECEIPT_LOSS = PASS            # 可核销
GATEWAY_RELOAD = PASS              # 可核销
GATEWAY_DIAGNOSE = PARTIAL         # 仍缺测试：仿真命令成功路径
SINK_RELOAD = PASS                 # 可核销
SINK_STOP_PERSISTENCE = PASS       # 可核销
COMMON_DIAGNOSE = PARTIAL          # 仍缺测试：commander/storage/sink 零副作用
STORAGE_MULTI_VERSION = PASS       # 可核销（semantic_repin 双版本）
NEW_DEFECTS = 1                    # P1：remote_enable 9/9 一致失败
COVERAGE_REMAINING = 40_OPEN       # 含 7 项建议退项→有效 33
```

## 6. 移交

- **P1**：remote_enable 回归（9/9）——疑 EM 新增执行帧/通道映射路径杀 serve，交回修复。
- 建议退项 7 项；GW-TC-04 补仿真命令成功路径；COMMON-TC-01 补三模块零副作用断言；EM-TC-03 补计算中间量+完整周期证据。**合并由 ChatGPT 裁决**（P1 未修前不建议）。

## 7. 证据索引

`docs/audit/round16_incremental_20261214_evidence/`：`00-meta/`、`01-static/`、`02-ledgers/`、`03-em/`（9/9 失败记录+3 轮模块）、`04-ten-items/`（断言摘录）。原始 JUnit 归档 `rq16-cf27c41/`。
