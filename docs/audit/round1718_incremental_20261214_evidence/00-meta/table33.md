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
