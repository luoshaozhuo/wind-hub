# wind-hub D6-R1 生产代码独立复测（2026-11-29）

## 1. 结论

ChatGPT 本轮十项生产整改全部通过独立验证，D6 审查列出的 P1/P2 缺陷均已关闭。完整生产资格（DCEMS 双网关闭环、整链容量、三等级同时、真实 PLC）本轮未涉及，仍 NOT_RUN。

| 裁决项 | 结果 | 依据 |
|---|---|---|
| STATIC_GATES | **PASS** | Ruff、format、mypy、import-linter、RPC、4385 项收集全绿。 |
| CLI_PUBLISH_RECOVERY | **PASS** | 真实 SQLite+gRPC 7/7、Fake gRPC 2/2。 |
| CONFIGURATION_IDEMPOTENCY | **PASS** | no-op 与 replay 分离，8/8。 |
| CONFIGURATION_BUNDLE_INTEGRITY | **PASS** | manifest/target/total_bytes/YAML 摘要与反例，8/8。 |
| CONFIGURATION_NUMERIC_VALIDATION | **PASS** | float 边界、NaN/Inf 拒绝、合法边界，49/49。 |
| COLLECTOR_RELIABLE_EMPTY_CYCLE | **PASS** | reliable 空周期打包 NOT_COLLECTED，realtime 不入队，2/2。 |
| COMMANDER_REQUEST_ID_FENCING | **PASS** | Execute/查询响应 mismatch→UNKNOWN，已受理查询错误→UNKNOWN，21/21。 |
| COMMANDER_CALLER_ISOLATION | **PASS** | 同 request_id 不同 caller 独立、pending 按 (caller,request) 计数，19/19。 |
| DG_READONLY_MODEL_INPUT | **PASS** | turbulence_intensity 运行时写被拒，合法天气输入不受影响，6/6。 |
| AFFECTED_MODULE_REGRESSION | **PASS** | 1563 passed / 16 skip / 0 fail。 |
| CROSS_MODULE_REGRESSION | **PASS** | Full-chain 58/58、八服务 8/8。 |
| D6_R1 | **PASS** | 本轮整改范围全部有真实证据。 |
| PRODUCTION_READINESS | **NOT_RUN** | 本轮未执行 DCEMS/整链容量/三等级同时/硬件，不判 READY。 |

未创建分支/PR、未合并 main、未 force push；未删除测试、未放宽可靠性断言、未新增 skip/xfail。D5 的 Storage/Sink 长测生产路径未受本轮改动影响，可直接复用。

## 2. Git 与范围

- 目标 SHA：`736269848ea052717fad6f0107c00e4f2f361c7d`。
- fetch 后实际基线：`736269848ea052717fad6f0107c00e4f2f361c7d`，本地与 upstream 一致，初始工作树干净。
- 最终远端 HEAD 以交付答复和 `git rev-parse HEAD` 为准。
- 本轮生产 diff（255068d3b..736269848）：8 个生产文件，覆盖 CLI 发布恢复、Configuration 数值/幂等/bundle、Collector 空周期、Commander request_id/caller、DG turbulence 只读。
- 证据目录：[d6_r1_production_retest_20261129_evidence](d6_r1_production_retest_20261129_evidence/)，命令见其各日志。

## 3. 静态门禁

| 命令 | 结果 |
|---|---|
| `python3 -m ruff check src tests` | PASS |
| `python3 -m ruff format --check src tests` | PASS，1130 文件 |
| `python3 -m mypy src` | PASS，492 文件 |
| `lint-imports` | PASS，22 kept / 0 broken |
| `python3 scripts/generate_rpc.py --check` | PASS |
| `python3 -m pytest --collect-only -q` | PASS，4385 项、0 收集错误 |

证据：`static_final.log`、`collection_final.log`。

## 4. 逐项验证

### 4.1 CLI_PUBLISH_RECOVERY（CFG-01）

新增 `tests/configuration_service/integration/test_publish_recovery_real.py`，使用真实 SQLite Repository + gRPC + 独立 `XDG_STATE_HOME`，覆盖：

1. 首次 Stage/Commit 成功；2. Commit 响应丢失（新鲜 CLI 子进程重启重试）；3. 同 request-id 重试恢复原 revision；4. current revision 已推进时仍恢复原操作身份；5. 同 request-id 不同文档拒绝；6. 不同 request-id 不绕过 CAS；7. 无 request-id 普通发布仍正常；8. journal 目录 0700/文件 0600、世界可写/symlink 拒绝；9. Stage 响应丢失后重试。

`test_configuration_publish_recovery.py` 另补 Fake gRPC 的 Stage 响应丢失用例，并隔离 XDG。真实 7/7、Fake 2/2。

**跨主机/状态文件丢失恢复限制**（如实报告）：journal 是本地 `XDG_STATE_HOME` 文件，不跨主机复制；跨主机重试会以新主机的 current revision 作为 base，可能不再匹配原操作（Repository `_load_replay` 的 payload_hash 依赖 `expected_revision`+manifest）。journal 文件被删除后同理。这属于本地渐进恢复机制，不是跨主机分布式幂等保证。

### 4.2 CONFIGURATION_IDEMPOTENCY

ChatGPT 将 no-op（内容未变的 fresh 发布）与 replay（同 request_id 重放）分离。Contracts §971 明确 `already_applied` 仅对相同幂等请求重试为真。修正 3 个沿用旧行为的集成测试（`test_cli_integration.py`、`test_full_root_publish.py`、`test_backup_process_restart.py`）断言 no-op 返回 `already_applied=False` 且 revision 不变。

### 4.3 CONFIGURATION_BUNDLE_INTEGRITY

CLI `service-bundle` 现在重算 Manifest、`closure_sha256` target_revision 和 total_bytes。修正 `test_configuration_operator_commands.py` 用 `closure_sha256` 而非 `"target-sha"`，并补 manifest/target/total_bytes/YAML 摘要四类篡改反例。

### 4.4 CONFIGURATION_NUMERIC_VALIDATION

schema 验证对 float 施加 minimum/maximum 并拒绝非有限值。补 `test_schema_regressions.py`：合法闭区间边界接受，NaN/±Inf 拒绝，越界拒绝。

### 4.5 COLLECTOR_RELIABLE_EMPTY_CYCLE

Publisher 入口仅对 realtime 空周期提前返回。新增 `test_publisher_empty_cycle.py`：reliable 空 samples 打包为全点 NOT_COLLECTED 并入队；realtime 空 samples 不产生批次。

### 4.6 COMMANDER_REQUEST_ID_FENCING

Gateway 仿真会话校验 Execute/查询响应 request_id，不匹配→UNKNOWN；已受理后查询 RPC 失败一律 UNKNOWN。修正 `test_gateway_simulation_session.py` 查询错误分类（原 ABORTED/ALREADY_EXISTS 误判 CONFIRMED_FAILURE），补 Execute/查询响应 mismatch 用例。

### 4.7 COMMANDER_CALLER_ISOLATION

pending 去重键与合批分组加入 caller_id。补 `test_queued_executor.py`：同 request_id 不同 caller 独立成功不合并；全局 pending 按 (caller,request) 计数，第三组 OverflowError。

### 4.8 DG_READONLY_MODEL_INPUT

`turbulence_intensity` 不可经运行时写。补 `test_input_execution_evidence.py`：运行时写 turbulence 拒绝，wind_speed_mean/wind_direction 仍可写。`ListVariables` 的 writable 标记逻辑（`name != "turbulence_intensity"`）已审查，与 Runtime 语义一致，未单独 gRPC 测。

## 5. 回归与跨模块

- 受影响模块（Configuration/CLI/Collector/Commander/DG）最终回归：**1563 passed / 16 skip / 0 fail**。16 个 skip 是 containerd/iSulad（CLI）、独立 NATS/GW（Configuration）、D2 显式探针等既有环境项，不计为通过。
- Full-chain（真实 Gateway↔Commander↔DG 控制与恢复）：**58/58**。
- 八服务（真实 Collector→Sink→Storage 的三等级与配置链）：**8/8**。

## 6. 失败根因与小范围修复

### 6.1 失败根因

初次受影响模块回归 6 failed / 1546 passed。全部是 ChatGPT 生产修复符合规范但未同步更新既有测试断言：

- 3 项 no-op `already_applied=True`（Contracts §971 现为 replay-only）；
- 1 项 bundle `target_revision="target-sha"` 非闭合摘要；
- 2 项已受理后查询错误仍期望 CONFIRMED_FAILURE（现为 UNKNOWN）。

不是生产回归。更新断言后全绿。

### 6.2 小范围修复（生产）

仅 3 处无行为清理：

- `src/configuration_service/infrastructure/adapters/outbound/sqlite/repository.py`：删除修复后未使用的局部变量 `unchanged`（Ruff F841）。
- `src/commander/infrastructure/adapters/outbound/gateway.py`、`src/data_generator/infrastructure/adapters/inbound/server.py`：ruff format 修正 ChatGPT 改动的换行。

## 7. 未关闭项与下一轮建议

1. **跨主机发布恢复**：journal 是本地文件，跨主机不共享；如需跨主机幂等恢复，需服务端按 (actor, request_id) 提供正式只读查询。交 ChatGPT。
2. **完整生产资格**：DCEMS 双网关业务闭环、整链 600s 容量、三等级同时、真实 PLC、netem、TDengine 整链故障窗口仍 NOT_RUN。本轮修复是代码级收口，不替代这些资格项。
3. `ListVariables` writable 标记可补一条 gRPC system 用例，避免仅靠逻辑审查。

## 8. 最终结论

**D6_R1=PASS**：D6 审查的全部代码级缺陷已由 ChatGPT 修复并通过独立实测。**PRODUCTION_READINESS=NOT_RUN**：完整生产资格项未执行，不得据此宣称 READY。