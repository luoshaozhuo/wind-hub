# D6 设计审查：Collector / Gateway / Commander / Data Generator

审查 SHA：429cf59aaa6b117c7d414d337cdeb6aec9883d41。以下为代码可验证差异，未用静态审查冒充运行 PASS。

## 跨模块与身份

| ID | 级别 | 状态 | 差异与定位 |
|---|---|---|---|
| X-1 | P1候选 | STATIC_CONFIRMED | Gateway/DG 重启仍先加载旧 bootstrap，静态 Service 变化无法经重启收敛；旧监听可能先开放。`industrial_gateway/main.py:25-29,54-69,85-88`、`data_generator/main.py:29-42,66-84,95-99` |
| X-2 | P2 | STATIC_CONFIRMED | Gateway/Commander/DG GetServiceInfo 硬编码模块名而非配置 service_id。`data_server.py:605-618`、`commander/grpc/server.py:388-395`、`DG inbound/server.py:432-443` |
| X-3 | P1候选 | STATIC_CONFIRMED | Gateway SubmitCommand 响应丢失后 UNKNOWN 无 GetRequestResult 恢复路径。`forwarding.py:323-352,378-386`、`commander_client.py:91-97` |

## Collector

| ID | 级别 | 差异与定位 |
|---|---|---|
| C-1 | P1候选 | Reliable 迟到的完整空周期在 Publisher 入口直接返回，未形成全点 not_collected 行。`outbound/publisher.py:155-180`、`application/acquisition.py:370-380` |
| C-2 | P1候选 | 正常 PointTable/DeviceModel/Protocol 切换被“旧闭包必须原样存在”阻断。`config/snapshot_repository.py:360-368` |
| C-3 | P1候选 | 任务意图 to_thread 未 shield/跟踪；RPC 取消释放锁后旧写线程可越过新操作落盘。`application/task_control.py:38-40,60-68` |
| C-4 | P2 | collector 级应用错误被控制响应省略。`inbound/grpc/collector_service.py:317-343`、`application/lifecycle.py:78-80` |
| C-5 | P2 | receipts 及其引用 generations 无界增长。`snapshot_repository.py:269-290,519-543` |
| C-6 | 低/UNKNOWN | last_sample_ids 无仓内调用方，外部私有消费者未知。`publisher.py:104-107`；不得直接删除。 |

## Industrial Gateway G1/G2

| ID | 级别 | 差异与定位 |
|---|---|---|
| G-1 | P1候选 | 正式 Observer 比较整个 Service（含 servers），Server 热更不可达。`industrial_gateway/main.py:66-69`、`config/schema.py:187-203` |
| G-2 | P1候选 | 监听替换先停旧实例，新实例失败不恢复旧 listener/forwarder。`application/runtime.py:217-227,244-287` |
| G-3 | P2 | 无控制映射/禁用控制时普通合法写被 ILLEGAL_ADDRESS 拒绝。`infrastructure/runtime.py:33-37`、`modbus/server.py:165-168` |
| G-4 | P2 | 仿真 revision/RUNNING 校验与实际提交不共享受控区间。`data_server.py:484-511`、`application/simulation.py:101-107,172-190` |
| G-5 | 低 | 正式 RPC 已拒绝，但内部旧 Candidate/Push/Apply 写实现残留。`infrastructure/config/snapshots.py:148-243,261-361`；先确认外部调用再删除。 |

## Commander

| ID | 级别 | 差异与定位 |
|---|---|---|
| M-1 | P1候选 | 正常启动/重启无外部 Authority fencing；SQLite flock 不证明跨主机/跨库单写者。`service_lifecycle.py:193-252,280-290`、`event_repository.py:139-144` |
| M-2 | P1候选 | 已受理 PENDING 后的查询错误被归为 CONFIRMED_FAILURE，并可能错报 io_settled。`outbound/gateway.py:39-45,156-166`、`queued_executor.py:389-399` |
| M-3 | P1候选 | 仿真 Execute/查询不校验 response.request_id，错误关联 APPLIED 可晋级成功。`outbound/gateway.py:136-175` |
| M-4 | P2 | 外部可信 fencing 恢复后历史 UNKNOWN 仍永久 io_settled=false。`queued_executor.py:974-987,1015-1020` |
| M-5 | P2 | ADS WRITE_MANY 合批键缺 caller_id。`queued_executor.py:869-890` |
| M-6 | P2 | 队列 pending 去重只用 request_id，跨 caller 可绕过容量计数。`queued_executor.py:220-227` |
| M-7 | P2 | Audit 持续失败/积压但 Task 存活仍 HEALTHY。`service_lifecycle.py:461-478,548-560`、`grpc/server.py:413-420` |
| M-8 | 设计差异/UNKNOWN | bytes 是第六种 Scalar 分支但 Commander 拒绝；现网合法 bytes 控制点未知。`grpc/server.py:59-73`、`domain/command.py:123-126` |
| M-9 | 低 | 旧 Candidate/Push/Apply 内部写实现残留。`application/config_apply.py:84-190`、`inbound/grpc/snapshots.py:394-400,519-537` |

## Data Generator

| ID | 级别 | 差异与定位 |
|---|---|---|
| D-1 | P1候选 | 设计禁止修改的 turbulence_intensity 实际可写。`model/inputs.py:52-56`、`runtime.py:269-270`、`inbound/server.py:308-323` |
| D-2 | P1候选 | 启动回滚 RELEASE 失败留下无 Generation 管理的租约，且无独立重试。`output_coordinator.py:139-190,230-251`、`runtime.py:325-340` |
| D-3 | P1候选 | 热更后 RUNTIME 快照和 Diagnostics 仍持启动配置。`main.py:66-84`、`persistence/snapshots.py:127-134,176-185`、`inbound/server.py:421-430` |
| D-4 | P2 | 跳期后补算所有错过物理步，与“不补偿”设计冲突。`runtime.py:473-510`、`simulation.py:51-57` |
| D-5 | P2 | 新物理/随机规则的诊断仍调用旧 generate_values，合法配置可误诊 FAIL。`inbound/diagnostics.py:144-190` |
| D-6 | P2 | 零频率/电压先接受，再在物理步失败。`model/inputs.py:37-40`、`model/grid.py:41-65` |
| D-7 | P2 | 跨 Scenario 重定义同 Device 未拒绝，查询折叠冲突。`service_settings.py:395-498`、`inbound/server.py:131-151` |
| D-8 | P2 | 终态 Generation、模型与请求历史无界保留。`runtime.py:42-56,84,331-340` |
| D-9 | 低 | buffer.max_batches 被接受但同步输出路径不读取。`service_settings.py:265-275`、`main.py:32-38` |
| D-10 | 低/UNKNOWN | 出厂仍使用旧 random，不能直接删除；无调用方 Push/Apply 写路径可单独审查。`service_settings.py:200-235`、`application/configuration.py:85-120`、`persistence/snapshots.py:209-316` |
| D-11 | 文档 | 设计引用不存在的系统测试且 RPC 数仍写 17（当前 18）。`Data_Generator_软件设计_v1_65.md:3223-3227,3259` |

共同最小原则：在正式入口补竞态/取消/错误关联测试；先修复身份、终局与资源所有权，再讨论旧代码删除。不得为关闭这些差异修改 ACK/Offset/Generation 契约来迁就实现。
