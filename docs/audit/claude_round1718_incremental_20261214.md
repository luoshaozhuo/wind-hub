# wind-hub 第十七、十八轮合并增量独立验收报告（20261214）

- 分支 `fix/release-qualification-20261212`；**第十八轮目标 SHA** `dc9dac47c31402e825e87702de334530274d754d`（父=第十七轮 `9d8b8c7e2…`、Tree `d3c4f217…` 核验一致；第十八轮 19 文件 +1234/-42 ✓、两轮合计 24 文件 +1655/-83 ✓；冻结设计/门禁判据/历史证据零改动；第十七轮成果已在远端历史完整保留，无本地未推送内容被覆盖）
- **重绑定被测 SHA** `0302c7d80b009ce15e040e81e2dcbf6e14713872`（机械修复：E501 拆行+format 16 文件，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；授权隔离 Docker/软件协议对端/独立进程/临时目录范围内执行；未执行全量 release/无供给 INT/D12/performance/soak（验收标准与既有裁决未改）
- 证据：`docs/audit/round1718_incremental_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq1718-dc9dac4/`

## 1. P1 复测（第十六轮）

`test_remote_enable_and_target_with_valid_measurements` 独立 ×5：**5/5 全绿**——**P1 已修复**（十七轮 EM Watch 确认/中间量改动）。服务存活、Watch 订阅就绪、目标受理、执行帧关联、正常退出均在断言中核对。EM 模块回归：**144 passed + 1 failed**（新缺陷，见 §2）。

## 2. 新缺陷（集中交回 ChatGPT，三例均 5/5 一致复现=非偶发）

| # | 用例 | 失败 | 判定 |
|---|---|---|---|
| 1 | test_p0_regressions::test_joint_cycle_preserves_pending_filter_and_integral_across_hash_change | `allocated.plan.unmet == 0` 得 0.00390625（1/256 浮点残差） | **生产缺陷**：联合分配中间量残差未清零（或判据需明示容差口径） |
| 2 | test_jetstream_dlq_real::test_engine_restarts_after_blocked_dlq_without_early_ack | TimeoutError（DLQ 阻断后 Engine 重启路径超时） | **生产缺陷/实现缺口**：阻断 DLQ 重启重投不达预期 |
| 3 | test_missing_wide_table_real::test_sql_rpc_export_repin_and_latency_distribution | gRPC FAILED_PRECONDITION“historical Configuration closure is unavailable” | **测试实现缺口**：夹具缺历史闭包供给（生产守卫为设计内 fail-closed） |

变更全集：**273 passed / 3 failed**（上述三例）；风险项各 ×5 复测全数一致失败，首发保全。

## 3. 基础门禁

环境/锁 ✓；`git diff --check`/生成一致性 ✓；backend-static 7/7（机械修复后）；两套 TC 台账同会话 **47 passed**（结构测试通过）；覆盖脚本 EXIT=1 如实记录：**33 OPEN**。**74 = 41 已核销 + 33 OPEN** ✓（41=34+第十六轮建议 7 项，核销键逐一对齐无误删/替换/拆并）。

## 4. 两轮增量重点执行摘要

A. EM P1 修复 ✓（5/5）；完整周期/中间量/P-Q 关联=域控 20 绿+watch_revoke 12 绿（缺陷 1 阻断联合周期与 EM-TC-04 两键）；Gateway 仿真命令成功路径=GW-TC-04 全绿；Commander/Storage/Sink Diagnose 零副作用=COMMON-TC-01 绿。
B. Configuration 别名/绑定=ownership 13 绿（FQDN/IPv6/IPv4 映射/非法拒/不推测）。
C. Collector/Sink 恢复=unavailable_startup 8 绿（子进程恢复/前置不可用/活动 Hash 一致/SIGTERM/释放）；JetStream=Durable/Engine/DLQ 3 用例（2 绿+1 缺陷 2）。
D. Commander/Gateway=ads_control_authorization 4 绿（FIFO/重启/旧命令解释）；G1+租约+Modbus 读回=leases 2 绿；监听器恢复/旧租约拒=reload_diagnostics 2 绿。
E. **Kafka 三副本 ISR**=test_kafka_all_requires_full_isr_and_recovers **实测绿**（独立 Compose 项目、min ISR=3、降级 2→恢复 3、禁提前确认、消费顺序；专属资源随夹具回收）。
F. **真实 TDengine SQL/gRPC/export**=wide_table 15 用例 14 绿（33 行跨页/质量/类型/行序、四聚合独立对账、语义版本追加）+1 缺陷 3（导出合例夹具缺历史闭包）；P50/P95/P99 采集在合例内（失败）；**未推定 SLA**。
G. DG 30/100/300=generation_target 7 绿；物理模型/积分隔离/租约/STOP/重启=iec104_projection 35 绿（受控输出≠下游吞吐已注）。
H. EM AGC/AVC 联合+安全域=domain_control 20 绿（PFR/INR 首步+时延分布）；滤波积分延续/Hash 切换=缺陷 1 阻断处。
I. Common/CLI=six_module 50 绿（Watch 能力/越界拒/EM 快照过滤）；CLI 单端点取消/撤权/恢复=network_commands 4 绿（CLI-TC-06 网段部分未实现）。

共享夹具协议调整未影响既有用例（273 绿面）。控制复测成本：全集 1 次+风险项 ×5；重量测试首轮过后未机械重复。

| # | 原始键 | 设计判据 | 实际 nodeid | 运行结果 | 证据 | 剩余判据 | 最终分类 |
|---|---|---|---|---|---|---|---|
| 1 | CFG-TC-03/ownership-alias-gap | 显式主机绑定/IP 等价/跨端口别名/未绑定不推测 | test_sink_physical_ownership（13 用例） | PASS×13 | junit/20 | 别名判定与拒绝面全断言 | — | A 已完整实测可核销 |
| 2 | COL-TC-04/sigterm-drain | SIGTERM 在途采集+NATS drain+原生 I/O 退出证据 | — | 未执行 | — | — | 独立进程注入+退出证据（root/进程注入环境） | D 仅缺外部环境 |
| 3 | COL-TC-04/UR07-E01-E02 | 配置失败恢复/活动 Hash/恢复日志/SIGTERM | test_unavailable_startup（8 用例） | PASS×8 | junit/20 | 两次配置失败后子进程启动+Hash+日志+SIGTERM 全断言 | — | A 可核销 |
| 4 | CMD-TC-01/late-write | F-08 迟到写真实对账 | — | 未执行 | — | — | 独立 Gateway/DG/Commander 进程联测 | D 仅缺外部环境 |
| 5 | CMD-TC-01/sigterm-native-io | SIGTERM 在途写原生退出证据 | — | 未执行 | — | — | 独立协议对端+进程注入 | D 仅缺外部环境 |
| 6 | CMD-TC-02/real-protocol-write-proof | 三协议写次数/顺序/零新增写 | — | 未执行 | — | — | 独立软件对端联测 | D 仅缺外部环境 |
| 7 | CMD-TC-02/writer-exclusion | 旧写排除/单写者独占 | — | 未执行 | — | — | 实例交替联测 | D 仅缺外部环境 |
| 8 | CMD-TC-04 | 路由变更须重启/在途 FIFO/旧命令解释 | test_ads_control_authorization（4 用例） | PASS×4 | junit/20 | FIFO/点表变更重启/旧命令重放断言绿（受控对端口径已注） | — | A 可核销 |
| 9 | SINK-TC-01/RE-02-gateway-real-g1 | 独立 G1+正式租约+更新+Modbus 读回 | test_sink_gateway_leases（2 用例） | PASS×2 | junit/20 | 全链断言绿 | — | A 可核销 |
| 10 | SINK-TC-02/jetstream-durable | DLQ 不可用时 Engine 重启重投与确认顺序 | test_engine_restarts_after_blocked_dlq_without_early_ack | FAIL×5/5 一致 | junit/21 | 2 用例绿；重启用例 TimeoutError 一致失败 | 重启路径不达预期（生产缺陷待修） | C 仍缺生产实现/缺陷 |
| 11 | SINK-TC-02/kafka-acks-all | 三副本 ISR 降级/恢复/禁提前确认/消费对账 | test_kafka_all_requires_full_isr_and_recovers | PASS（独立 Compose 项目） | junit/20 | ISR 降级至 2→恢复 3、确认时序、消费顺序实测绿 | — | A 可核销 |
| 12 | SINK-TC-03/UR07-E01-E02 | 配置恢复+DLQ 重投+未知交付幂等恢复 | test_realtime_real_link 等 | 部分 PASS | junit/20 | 配置恢复/重投绿 | 未知交付幂等恢复范围独立核对 | B 仍缺测试 |
| 13 | STO-TC-004-01/sql-grpc-reconcile | SQL/gRPC 分页/JSON/逐行对账+导出 | test_missing_wide_table_real | 14 PASS/1 FAIL | junit/20 | 33 行跨页/质量/类型/行序对账绿 | 导出合例因缺历史闭包夹具 FAIL（B） | B 仍缺测试 |
| 14 | STO-TC-005-01/sql-reference | COUNT/MIN/MAX/AVG 独立对账 | test_missing_wide_table_real（聚合用例） | PASS | junit/20 | 四聚合+非整数参考对账断言绿 | — | A 可核销 |
| 15 | STO-TC-006-01/backup-restore | 备份/恢复全链 | test_full_offline_recovery_chain_a_to_e | NOT_RUN | — | 用例在册 | taosdump/隔离卷/目标库/root 挂载 | D 仅缺外部环境 |
| 16 | STO-TC-006-01/recovery-time-baseline | 非计划故障检测+分段计时 | test_offline_recovery_chain_real | NOT_RUN | — | 断言在册 | 隔离实测（root 挂载） | D 仅缺外部环境 |
| 17 | STO-TC-007-01/p3-workload | 30×500×10Hz 持续吞吐/积压/提交边界 | test_formal_600s_capacity_30x500x10hz | NOT_RUN | — | 用例在册 | TDengine 容量实例授权 | D 仅缺外部环境 |
| 18 | STO-TC-009-01/hash-resource-consistency | 翻页语义版本追加+旧版一致+资源切换 | test_missing_wide_table_real（repin 部分） | 部分 PASS | junit/20 | 翻页追加/旧版读回绿 | 真实资源切换范围核对 | B 仍缺测试 |
| 19 | STO-TC-011-01/performance-distribution | 分页/聚合/导出 P50/P95/P99 | test_sql_rpc_export_repin_and_latency_distribution | FAIL×5/5 | junit/21 | 分位数采集断言在册 | 合例 FAIL（历史闭包夹具缺）；无 SLA 推定 | B 仍缺测试 |
| 20 | GW-TC-02/protocol-to-commander-chain | 协议写→写事件→Commander 提交整链 | — | 未执行 | — | — | 真实 Commander 提交对账 | D 仅缺外部环境 |
| 21 | GW-TC-03/process-watchdog | 进程重启/监听器恢复/旧租约拒绝/配置 churn | test_reload_diagnostics（2 用例） | PASS×2 | junit/20 | 重启/恢复/旧租约拒绿 | 配置连续变化独立核验 | B 仍缺测试 |
| 22 | GW-TC-04/rpc-watch-diagnose | 诊断零写+仿真命令成功路径 | test_sink_lease_partial_update…+test_reload_diagnostics | PASS | junit/20 | 四项拒绝+仿真受理/重放/查询/单次提交全绿 | — | A 可核销 |
| 23 | DG-TC-01/scale-workloads | 30/100/300 台运行时负载 | test_generation_target_ownership（7 用例） | PASS×7 | junit/20 | 三规模负载断言绿（受控输出≠下游吞吐已注） | — | A 可核销 |
| 24 | DG-TC-01/ack-not-consumption | ACK 与下游同源序列分别记录 | — | 未执行 | — | — | 下游观测联测 | D 仅缺外部环境 |
| 25 | DG-TC-03/lifecycle-suite | 积分态隔离/租约失效/STOP/显式重启 | test_iec104_physical_projection（35 用例） | PASS×35 | junit/20 | 全断言绿 | — | A 可核销 |
| 26 | EM-TC-01/pq-joint-feasibility | 联合周期+在途+滤波积分延续+完整可行域 | test_joint_cycle_preserves_pending_filter_and_integral_across_hash_change | FAIL×5/5 | junit/21 | 其余 35 用例绿 | plan.unmet 残差 1/256（生产精度缺陷） | C 仍缺生产实现/缺陷 |
| 27 | EM-TC-01/fast-mode-limit | PFR/INR 首步+计算时延分布 | test_domain_control（20 用例） | PASS×20 | junit/20 | 首步与分布采集绿（无 SLA 推定） | — | A 可核销 |
| 28 | EM-TC-03/backpressure-gap-association | 周期/输入/中间量/P-Q/结果关联+Gap | test_watch_revoke（12 用例） | PASS×12 | junit/20 | 参考值/死区/下发查询关联全绿 | — | A 可核销 |
| 29 | EM-TC-04 | 跨 Hash 在途/滤波/积分延续+不安全变更拒 | 同 joint_cycle 用例 | FAIL×5/5 | junit/21 | 不安全变更拒断言绿 | 跨 Hash 延续断言因 unmet 缺陷失败 | C 仍缺生产实现/缺陷 |
| 30 | CLI-TC-02/real-container-lifecycle | 受管容器身份/DNS/Restore 隔离 | — | 未执行 | — | — | 部署环境验证 | D 仅缺外部环境 |
| 31 | CLI-TC-06 | 受限本地网络探测（§10.2.6） | test_network_commands（4 用例） | PASS×4 | junit/20 | 单端点取消/撤权/恢复绿 | 网段及工业端口批量检查未实现（生产） | C 仍缺生产实现 |
| 32 | COMMON-TC-01/diagnose-behavior | 六模块只读诊断零副作用 | test_six_module_common_rpc（50 用例） | PASS×50 | junit/20 | Commander/Storage/Sink 只读调用序列+零副作用绿 | — | A 可核销 |
| 33 | COMMON-TC-03/extended-watch-runtime | Watch 能力/越界拒/EM 快照过滤 | test_six_module_common_rpc | PASS | junit/20 | 六模块能力声明+非法主题拒+场站过滤绿 | — | A 可核销 |

## 5. 总账（被测 SHA 0302c7d80 = dc9dac4 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
P1_EM_REMOTE_ENABLE = PASS          # 5/5 修复确认
TC_NODEID_LEDGER = PASS             # 47 绿（结构）；覆盖脚本 EXIT=1=33 OPEN 如实
CLOSED_41_VERIFIED = PASS           # 74=41+33；7 退项=十六轮建议精确
CONFIGURATION_ALIAS = PASS          # 可核销
CONFIGURATION_RECOVERY = PASS       # 可核销
COMMANDER_RELOAD_FIFO = PASS        # 可核销
GATEWAY_PROCESS_WATCHDOG = PARTIAL  # 仍缺测试：配置连续变化核验
JETSTREAM_ENGINE = FAIL             # 生产缺陷：重启路径超时（5/5）
KAFKA_THREE_REPLICA_ISR = PASS      # 独立 Compose 实测绿
STORAGE_SQL_RPC_EXPORT = PARTIAL    # 14 绿+导出合例夹具缺历史闭包
STORAGE_REPIN = PASS                # 多版本语义 pin/版本选择绿
DG_SCALE_LIFECYCLE = PASS           # 30/100/300+生命周期绿
EM_JOINT_CYCLE = FAIL               # 生产缺陷：unmet 残差 1/256（5/5）
EM_FAST_MODE = PASS                 # PFR/INR 首步+时延分布绿
COMMON_WATCH = PASS                 # 能力/越界/快照过滤绿
CLI_RECOVERY = PASS_WITH_LIMITATIONS # 单端点取消/撤权/恢复绿；网段未实现
NEW_DEFECTS = 3                     # 1/2 生产缺陷 + 3 测试夹具缺口
COVERAGE_CLOSABLE = 13              # A 类建议退项
REMAINING_TEST_IMPLEMENTATION = 5   # B 类实际剩余测试编码
REMAINING_PRODUCTION_IMPLEMENTATION = 4  # C 类（含 2 生产缺陷+CLI-TC-06+…）
REMAINING_EXTERNAL = 11             # D 类外部环境
REMAINING_DESIGN = 0                # E 类
READY_FOR_MERGE = NO                # 3 一致失败（2 生产缺陷）未修
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

**实际剩余编码数量=9**（测试实现 5 + 生产实现/缺陷 4）；**外部环境数量=11**（缺项：独立进程 SIGTERM 注入×2、F-08 联测、三协议写证明、单写者交替、taosdump/隔离卷、600s TDengine 容量实例、下游观测联测、部署容器环境——各最小解除条件见 33 行表）。

## 6. 移交（集中交回 ChatGPT）

- 生产：① joint-cycle unmet 残差（EM-TC-01/04 双键）；② JetStream 阻断 DLQ 后 Engine 重启；③ CLI-TC-06 网段/工业端口批量检查。
- 测试：④ 导出合例补历史闭包夹具（STO-004/011）；⑤ SINK-TC-03 未知交付幂等范围；⑥ STO-009 真实资源切换范围；⑦ GW-TC-03 配置连续变化核验；⑧ （合例内）分位数采集随 ④ 解除。
- 建议台账退项 13 项（A 类）。**合并由 ChatGPT 裁决（缺陷 1/2 未修前不建议）**。

## 7. 证据索引

`docs/audit/round1718_incremental_20261214_evidence/`：`00-meta/`（33 行五类表）、`01-p1/`（5/5）、`02-static-ledgers/`、`03-changed-all/`（273/3）、`04-retests/`（三失败×5 一致）、`05-key-areas/`。原始 JUnit/日志归档 `rq1718-dc9dac4/`。
