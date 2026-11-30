# D6-R2 结构性风险定级（baseline d998da863）

| 风险 | 定级 | 证据 |
|---|---|---|
| Gateway 多 Listener 原子切换与回滚 | **CLOSED** | `industrial_gateway/application/runtime.py` 替换失败回滚旧 listener+forwarder；`test_config_snapshots.py` 交换端口原子 APPLIED、bind 失败 revision 不变、失败重试。缺口：旧 listener 恢复"仍可读写"未单独断言（仅 revision 不变）。 |
| Commander 启动外部 Authority Fencing | **OPEN** | `service_lifecycle.py:193-252,280-290` 首次开放控制未向外部 Authority 取 fencing lease；SQLite flock 不证明跨主机单写者。本轮未改。 |
| Commander 恢复后 UNKNOWN 的 io_settled | **OPEN** | `queued_executor.py:974-987` 仅解除阻断；外部 fencing 成功不记录历史 UNKNOWN 隔离收敛。本轮未改。 |
| 跨主机 Configuration 发布幂等恢复 | **OPEN** | CLI journal 为本地 `XDG_STATE_HOME` 文件，不跨主机；跨主机/文件丢失重试读 current revision 可能不匹配原操作。D6-R1 机制，本轮未改。 |
| Collector Reliable 停止时未确认数据 | **OPEN** | `publisher.py:390-406` stop 先 join(2s)，超时以 `dropped++` 丢弃队列剩余批次；Reliable 未确认批次可能丢失。本轮未改。 |
| Configuration ListReferences 快照分页 | **OPEN** | `repository_server.py:601-623` 游标仅 version/inbound/after，无固定水位；翻页期间新增引用可进入后续页。本轮未改。 |
| DG 故障租约与 Generation 资源所有权 | **CLOSED** | `output_coordinator.py` 独立后台 RELEASE 重试（取消不取消回滚），shutdown 未释放不报告 settled；`runtime.py` 终态 Generation 有界保留（1024，排除 active/UNKNOWN/未结算）。 |
| 旧 Candidate/Push/Apply 内部路径残留 | **OPEN** | `industrial_gateway/infrastructure/config/snapshots.py`、`commander/application/config_apply.py` 内部写实现仍在；正式 RPC 已拒绝，但第二实现未删除。 |
| 其他无界缓存与历史记录 | **OPEN（部分）** | DG Generation 已修；Collector receipts/generations（`snapshot_repository.py`）仍无淘汰路径。本轮未改。 |

## D6-R2 发现的生产行为缺陷（已小范围修复）

- **Commander `GetServiceInfo` 属性误调用**：`active_settings` 是 `@property`，但 `server.py:391` 写成 `active_settings()`，运行时会 `TypeError: ServiceSettings object is not callable`（mypy 先暴露）。已修为属性访问。

其余 13 个既有测试失败均为 ChatGPT 修复符合规范但测试断言旧行为（契约更新，非生产缺陷）。
