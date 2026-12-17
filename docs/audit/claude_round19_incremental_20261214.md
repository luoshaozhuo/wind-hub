# wind-hub 第十九轮增量独立验收报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `00675a3b0120e966cadf41b1bad1e8e4d7fa40a6`（父 `912558674…`、Tree `b76d17ae…` 核验一致；**8 文件 +243/-103** ✓；冻结设计/门禁判据/历史证据/生产种子零改动）
- **重绑定被测 SHA** `02d3704dbc034370b42cb4a52e47d868e9d89b8b`（机械修复：E501 拆行+format，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；授权隔离 Docker/软件协议对端/独立进程/临时目录；未重复 release/INT/D12/soak/完整 performance/Kafka 三副本（无直接关联回归）；验收标准未改
- 证据：`docs/audit/round19_incremental_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq19-00675a3/`

## 1. 上轮三失败复测（首发证据保全于 rq1718）

| 用例 | 复测 | 裁决 |
|---|---|---|
| test_joint_cycle_preserves_pending_filter_and_integral_across_hash_change | **5/5 PASS** | 缺陷 1 修复确认（单参与者精确解：`_bounded_preference` 单人直接投影，消除二分虚假缺额） |
| test_engine_restarts_after_blocked_dlq_without_early_ack | **5/5 PASS** | 缺陷 2 修复确认（`_return_unstarted` 停机退回未起始消息，Broker 超时重投兜底） |
| test_sql_rpc_export_repin_and_latency_distribution | **PASS（真实 TDengine 完整执行 1 次）** | 缺陷 3 修复确认（夹具历史设备语义磁盘归档齐备；历史闭包守卫未削弱） |

## 2. 生产变更审查

- `power_allocation.py`：单参与者可行目标直接投影（唯一解），不可达目标仍如实报 unmet（`_project` 边界）；多设备权重路径不动 ✓。
- `reliable_engine.py`：`_return_unstarted` 停机退回已拉取未交付消息（retry(delay=0)，失败保留 Broker 重投）；两个 STOP 检查点归还 `messages[index:]` 尾段；**正在执行的实际输出不退回**（仅未起始尾段）✓。
- `storage_service/main.py` `_reload_manager` 提取：prepare 拒绝物理变化（consumer/TDengine/Farm/服务设置→RestartRequired）、activate 仅加法语义 pin（Kafka 分区/TDengine statement 归属本进程、旧绑定不替换）——**提取前后行为等价**（fetch/prepare/activate 语义与内联一致，140 用例回归绿）；**实际物理资源**（连接/目录/分区/语句）与**受控配置来源**（Configuration 语义绑定）区分明确 ✓。

## 3. 重点实测

- **A. EM**：单参与者精确分配（唯一可行目标精确返回/边界保持/unmet 如实）、多设备权重不受影响、P/Q 联合周期+pending+滤波积分+Hash 换代+不安全拒绝——test_p0_regressions（36）+test_domain_control（20）+test_runtime_service（17）全绿；P1 remote_enable 定向回归 1/1 ✓。
- **B. Sink/JetStream**：停机退回/STOP 期间二次投递/新代 Engine 重消费/DLQ 后才源 ACK/无丢失无重复/执行中输出不退回/限速 STOP——既有断言簇绿；**新用例 test_restart_after_lost_dlq_confirmation_is_idempotent ×5 全绿**（Broker 真实持久化后确认丢失→跨代重投同消息身份→Broker 重复确认→DLQ 仅一条→源最终确认）。
- **C. Storage**：真实 TDengine 全链（历史归档夹具/33 行逐字段逐页逐行序/COUNT-MIN-MAX-AVG 高精度对账/翻页端点变化→重启/原 Hash 资源元数据保持/语义换代旧版连续/同版本 Reload=UNCHANGED/JSON 导出内容-完整性-文件-SHA/P50-P95-P99）——15+ 用例全绿；**未推定 SLA**（仅 MEASURED）。
- **D. Gateway**：连续三次配置换代（变更实例替换/未变实例与租约持续/历史端口复用后旧租约全拒/快照保持/历史事件不重放/监听器资源释放）+G1/看门狗/旧租约定向复测 **3/3 绿**。

## 4. 基础门禁

环境/锁 ✓；`git diff --check` ✓；backend-static 7/7（机械修复后）；两套 TC 台账同会话 **47 passed**（结构过）；覆盖脚本 EXIT=1=**20 OPEN**（OPEN 语义如实）；**74 = 54 已核销 + 20 OPEN** ✓；13 项退项与十七/十八轮 A 类**逐键完全一致**（无误删/替换/拆并）；CMD-TC-04 正式代表用例/文件矩阵/新增 nodeid 登记正确（tc_nodeid 绿）。变更测试全集去重执行 **140 passed / 0 failed**。

## 5. 本轮八项逐项终裁

| 项 | 冻结判据 | nodeid/执行 | 残余 | 裁决 |
|---|---|---|---|---|
| EM-TC-01/pq-joint-feasibility | 联合周期+在途+滤波积分+完整可行域 | test_joint_cycle…（5/5）+domain_control 20+p0 36 全绿 | — | **可核销** |
| EM-TC-04 | 跨 Hash 在途/滤波/积分延续+不安全拒 | test_joint_cycle…across_hash_change（5/5）+不安全拒断言绿 | — | **可核销** |
| SINK-TC-02/jetstream-durable | DLQ 不可用禁提前 ACK/STOP/退回/重消费/源 ACK 时机 | test_engine_restarts…（5/5）+退回断言簇绿 | — | **可核销** |
| SINK-TC-03/UR07-E01-E02 | 未知交付幂等恢复 | test_restart_after_lost_dlq_confirmation_is_idempotent（5/5，DLQ 口径） | **非 DLQ 输出类型（Kafka/Redis/Modbus）的未知交付幂等恢复范围未证**（禁以 DLQ 去重外推） | **仍缺测试** |
| STO-TC-004-01/sql-grpc-reconcile | SQL/gRPC/导出逐行对账 | test_sql_rpc_export_repin_and_latency_distribution（TDengine 实测 PASS） | — | **可核销** |
| STO-TC-009-01/hash-resource-consistency | 端点变化重启/语义换代/旧版连续 | _reload_manager 测试簇+repin 用例绿 | — | **可核销** |
| STO-TC-011-01/performance-distribution | 分页/聚合/导出分位数 | 同上合例（P50/P95/P99 采集）绿 | 无 SLA 推定（MEASURED） | **可核销** |
| GW-TC-03/process-watchdog | 连续换代/原端口复用旧租约隔离 | test_reload_diagnostics+leases（3/3）绿 | — | **可核销** |

**八项：7 可核销 / 1 仍缺测试**。

## 6. 11 项外部环境依赖复核与最小供给清单

| 可用现有授权 Docker/软件对端/独立进程/临时目录完成（缺测试编码，不缺许可） | 确需额外授权/实例/工具/许可 |
|---|---|
| COL-TC-04/sigterm-drain（独立进程 SIGTERM+退出证据）；CMD-TC-01/sigterm-native-io（同）；CMD-TC-02/real-protocol-write-proof（三协议软件对端写计数——Modbus/IEC104/ADS 软件对端已具备）；CMD-TC-02/writer-exclusion（实例交替单写者）；CMD-TC-01/late-write（F-08 软件栈：候选镜像+软件 PLC+本地权威链）；GW-TC-02/protocol-to-commander-chain（本地 Commander 提交对账）；DG-TC-01/ack-not-consumption（同源序列双记录）——**共 7 项，可共用一套“软件协议对端+独立进程+候选镜像”最小供给** | STO-TC-006-01/backup-restore：**taosdump 工具**（本机缺）+隔离卷+目标库；STO-TC-006-01/recovery-time-baseline：**root 挂载权限**（/etc/hosts bind）；STO-TC-007-01/p3-workload：**TDengine 容量实例授权**（WIDE_* 六项）；CLI-TC-02/real-container-lifecycle：**受管容器部署环境**（containerd/systemd 上下文）——**共 4 项需外部条件** |

## 7. 总账（被测 SHA 02d3704db = 00675a3 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
TC_NODEID_LEDGER = PASS             # 47 绿；覆盖脚本 EXIT=1=20 OPEN 如实
CLOSED_54_VERIFIED = PASS           # 74=54+20；13 退项=十七/十八轮 A 类精确
EM_ALLOCATION_PRECISION = PASS      # 单参与者精确解/unmet 如实/多设备权重不变
EM_JOINT_CYCLE = PASS               # 5/5 修复确认
EM_HASH_CONTINUITY = PASS           # 跨 Hash 在途/滤波/积分+不安全拒绿
P1_EM_REMOTE_ENABLE = PASS          # 1/1
JETSTREAM_STOP_REDELIVERY = PASS    # 停机退回/禁提前 ACK/重消费
SINK_UNKNOWN_DELIVERY = PARTIAL     # DLQ 口径 5/5；非 DLQ 输出未知交付幂等范围缺
STORAGE_HISTORY_CLOSURE = PASS      # 夹具历史归档；守卫未削弱
STORAGE_SQL_RPC_EXPORT = PASS       # TDengine 实测 1/1
STORAGE_RESOURCE_RELOAD = PASS      # 重启边界/语义换代/旧版连续
STORAGE_PERFORMANCE_DISTRIBUTION = PASS  # P50/P95/P99 采集（MEASURED，无 SLA）
GATEWAY_CONFIGURATION_CHURN = PASS  # 三次换代+旧租约隔离 3/3
NEW_DEFECTS = 0
COVERAGE_CLOSABLE = 7               # 八项中 7 项建议退项
REMAINING_PRODUCTION_IMPLEMENTATION = 1  # CLI-TC-06 网段批量（单列不核销）
REMAINING_TEST_IMPLEMENTATION = 1   # SINK-UR07 非 DLQ 未知交付幂等范围
REMAINING_EXTERNAL = 11             # 7 项可用现有隔离环境（缺测试编码）+4 项需额外条件
READY_FOR_MERGE = NO                # PRODUCTION_READY 未 YES（按既定口径）
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

## 8. 移交

- 测试：SINK-TC-03 非 DLQ 输出未知交付幂等恢复断言；7 项“现有环境可完成”外部项的测试编码（最小供给=软件协议对端+独立进程+候选镜像一套）。
- 生产：CLI-TC-06 网段/工业端口批量检查（单列）。
- 外部条件 4 项：taosdump、root 挂载、TDengine 容量实例、受管容器部署环境。**合并由 ChatGPT 裁决**。

## 9. 证据索引

`docs/audit/round19_incremental_20261214_evidence/`：`00-meta/`、`01-retests/`（三失败转绿+重点复测）、`02-static-ledgers/`、`03-changed-all/`、`04-production-review/`。原始 JUnit/日志归档 `rq19-00675a3/`。
