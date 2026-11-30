# wind-hub D6-R2 独立测试、缺陷定位与小范围修复（2026-11-30）

## 1. 结论

ChatGPT 24 个提交的整改全部通过独立验证。测试发现并修复 1 个真实生产行为缺陷（Commander GetServiceInfo 属性误调用会崩溃 RPC）。13 个模块回归失败与 2 个 Full-chain 失败均为测试断言未随改造同步，属契约更新。完整生产资格项仍 NOT_RUN。

| 裁决项 | 结果 | 依据 |
|---|---|---|
| STATIC_GATES | **PASS** | Ruff、format 1133 文件、mypy 492 文件、22 kept/0 broken、RPC、4391 收集。 |
| GATEWAY_STARTUP_AND_SWITCH | **PASS** | 10 项启动/热更/回滚/交换/部分成功/重复通知均经真实测试。 |
| GATEWAY_COMMANDER_RECOVERY | **PASS** | 同身份重试、不生成第二命令、UNKNOWN 语义、权威拒绝隔离。 |
| COLLECTOR_TASK_CONTROL | **PASS** | 取消不取消写、revision 变更拒绝、停止期未完成控制。 |
| COLLECTOR_CONFIG_SWITCH | **PASS** | 旧模板退出闭包允许、同版本异内容拒绝、失败保留原 active。 |
| DG_STARTUP_AND_SELECTION | **PASS** | Repository 闭包优先、缓存恢复/拒绝、旧 Generation 不绑新 Scenario。 |
| DG_LEASE_AND_GENERATION | **PASS** | 回滚取消无关、shutdown 不伪结算、终态 Generation 有界。 |
| DG_READONLY_AND_DIAGNOSTICS | **PASS** | turbulence 只读、零值拒绝、诊断用活动模型。 |
| COMMANDER_AUDIT_AND_IDENTITY | **PASS** | 连续失败 DEGRADED、恢复 HEALTHY、service_id 取配置值。 |
| AFFECTED_MODULE_REGRESSION | **PASS** | 2350 passed / 16 environment skip / 0 production failure。 |
| FULL_CHAIN_E2E | **PASS** | 58/58（2 个 service_id 契约更新后）。 |
| EIGHT_SERVICE_E2E | **PASS** | 8/8。 |
| D6-R2 | **PASS（测试范围）** | 所有整改项均有真实证据。 |
| PRODUCTION_READINESS | **NOT_RUN** | DCEMS/整链容量/三等级同时/硬件未执行。 |

未创建分支/PR、未合并 main、未 force push、未改 third_party。未删除失败测试、未新增 xfail、未放宽可靠性契约。

## 2. Git 与范围

- 目标 HEAD：`d998da863eda2bc1e7604d177b7bc14715d497e4`。
- fetch 后实际基线：`d998da863eda2bc1e7604d177b7bc14715d497e4`，本地/upstream 一致，初始工作树干净。
- 24 个生产提交，19 个文件，无测试改动。
- 证据：[d6_r2_independent_retest_20261129_evidence](d6_r2_independent_retest_20261129_evidence/)。

## 3. 静态门禁

| 命令 | 结果 |
|---|---|
| `python3 -m ruff check src tests` | PASS |
| `python3 -m ruff format --check src tests` | PASS，1133 文件 |
| `python3 -m mypy src` | PASS，492 文件 |
| `lint-imports` | PASS，22 kept / 0 broken |
| `python3 scripts/generate_rpc.py --check` | PASS |
| `python3 -m pytest --collect-only -q` | PASS，4391 项、0 收集错误 |

初检发现 2 处 Ruff E501、1 处格式漂移、2 处 mypy 错误，均已在修复后复核通过。

## 4. 测试发现的生产缺陷与修复

### 4.1 真实行为缺陷（已修复）

**Commander `GetServiceInfo` 属性误调用**：`active_settings` 是 `@property`，但 `server.py:391` 写成 `active_settings()`。mypy 先暴露 `"ServiceSettings" not callable`，运行时会 `TypeError` 崩溃该 RPC。已修为属性访问。定位：`src/commander/infrastructure/adapters/inbound/grpc/server.py:391`。

### 4.2 非行为修复

- `src/data_generator/application/output_coordinator.py`：lambda 改为具名函数并加 `is` 检查（mypy 类型推断 + 避免重复 pop）。
- 3 处 Ruff 格式（`data_generator/main.py`、`data_server.py`、`runtime.py`）。

## 5. 失败根因与契约更新

### 5.1 模块回归：13 failed → 0 production failure

初次 `13 failed, 2333 passed, 18 skipped`；契约更新后 `1 failed, 2350 passed, 18 skipped`，唯一失败为 PTY shell 时序偶发（单独 1/1、整文件 4/4 通过），非生产缺陷。

| 根因 | 数量 | 更新 |
|---|---|---|
| service_id 现返回配置值而非硬编码 | 4 | 断言改为 `gateway` / `data-generator` |
| Gateway 不确定 RPC 同身份重试 | 6 | 断言 1→2 次，验证 `request_id` 不变 |
| Collector 旧模板退出闭包现允许 | 1 | 改测"同路径内容变仍拒绝 + 退出合法" |
| Gateway 控制禁用普通写现允许 | 1 | 改测"写成功 + 零转发" |
| DG 租约回滚改异步后台任务 | 1 | 加有界等待收敛后再探针 |

### 5.2 Full-chain：2 failed → 58/58

两处均为 service_id 契约：`industrial_gateway`→`gateway-full-chain`、`data_generator`→`data-generator-full-chain`、`commander`→`commander-full-chain`（均取自 full-chain 配置）。

## 6. 测试数量

| 范围 | 结果 |
|---|---|
| 模块回归（初始） | 13 failed / 2333 passed / 18 skipped |
| 模块回归（契约更新后） | 1 PTY flake / **2350 passed** / 16 environment skip |
| 新增测试 | **5 passed**（DG 零值 2、Commander 审计健康 1、Collector 取消 1、参数化） |
| 快速定向复测 | **61 passed** |
| 慢速真实复测 | **47 passed** |
| 真实 NATS 补测 | **2 passed**（消除 2 个可补环境 skip） |
| Full-chain | **58/58** |
| 八服务 | **8/8** |

16 个剩余 skip：ADS/TwinCAT 2、containerd/iSulad 13、现场窗口 1——均为环境 NOT_EXECUTED，不计为通过。

## 7. Full-chain 与八服务

- Full-chain（真实 Gateway↔Commander↔DG 控制、恢复、语义矩阵）：**58/58**，931.68s + 定向复测。
- 八服务（真实 Collector→Sink→Storage 三等级与配置链）：**8/8**，241.19s。
- Storage/Sink 未修改，D5 容量证据按相同源码路径复用；本轮未执行整链容量。

## 8. 结构性风险定级

| 风险 | 定级 | 依据 |
|---|---|---|
| Gateway 多 Listener 原子切换与回滚 | **CLOSED** | 替换失败回滚旧 listener+forwarder；端口交换原子 APPLIED；bind 失败 revision 不变。缺口：旧 listener 恢复可读写未单独断言。 |
| Commander 启动外部 Authority Fencing | **OPEN** | 首次开放控制未取外部 fencing lease；SQLite flock 不证明跨主机单写者。 |
| Commander 恢复后 UNKNOWN 的 io_settled | **OPEN** | 外部 fencing 成功不记录历史 UNKNOWN 隔离收敛。 |
| 跨主机 Configuration 发布幂等恢复 | **OPEN** | CLI journal 为本地 XDG 文件，不跨主机；文件丢失后重试可能不匹配原操作。 |
| Collector Reliable 停止时未确认数据 | **OPEN** | `publisher.py:390-406` stop 超时以 `dropped++` 丢弃队列剩余，未确认批次可能丢失。 |
| Configuration ListReferences 快照分页 | **OPEN** | 游标仅 version/inbound/after，无固定水位；翻页中新增引用可进入后续页。 |
| DG 故障租约与 Generation 资源所有权 | **CLOSED** | 独立后台 RELEASE 重试（取消不取消回滚）；终态 Generation 有界保留（排除 active/UNKNOWN/未结算）。 |
| 旧 Candidate/Push/Apply 内部路径残留 | **OPEN** | 正式 RPC 已拒绝，但内部写实现未删除；需确认外部调用方后清理。 |
| Collector receipts/generations 无界 | **OPEN** | 无淘汰路径；本轮未改。 |

完整清单见 `structural_risks.md`。

## 9. 未执行项目

- DCEMS 双网关闭环：NOT_RUN（无受 Git 跟踪入口，历史日志有失败且非当前 SHA）。
- 整链 600 秒容量：NOT_RUN（复用 D5 分段证据）。
- 三等级同时、全协议 RAW、OEM 业务：NOT_RUN。
- 真实 PLC、netem：NOT_EXECUTED（无硬件/权限）。
- containerd/iSulad、ADS/TwinCAT、现场窗口：NOT_EXECUTED（环境缺失）。
- Storage D2 显式原生矩阵：NOT_RUN（80 项需 opt-in）。
- 完整 soak 脚本：NOT_RUN（本轮未跑完整 smoke/soak）。

## 10. 下一轮生产整改建议

1. **Commander 外部 Authority fencing**：首次开放控制前取得 fencing lease；无法验证旧实例隔离时保持控制关闭。
2. **Commander UNKNOWN io_settled**：外部证明和持久恢复后标记历史 UNKNOWN 已隔离收敛，业务状态仍 UNKNOWN。
3. **跨主机配置幂等恢复**：服务端提供按 (actor, request_id) 的只读结果查询，消除本地 journal 边界。
4. **Collector Reliable 停止**：stop 超时不能以 dropped 替代未确认批次，需保留到可证明安全或明确上报数据完整性损失。
5. **ListReferences 固定快照**：首页绑定 revision/行水位并纳入签名游标。
6. **清理旧 Candidate/Push/Apply 内部写路径**：确认无外部调用方后删除，保留只读快照和正式拒绝。

## 11. 最终结论

**D6-R2=PASS（测试范围）**：全部整改项通过独立实测，1 个真实生产缺陷已修复，15 个测试断言已按改造同步。**PRODUCTION_READINESS=NOT_RUN**：完整生产资格项未执行，不得据此宣称 READY。结构性 OPEN 项交 ChatGPT 下一轮处理。
