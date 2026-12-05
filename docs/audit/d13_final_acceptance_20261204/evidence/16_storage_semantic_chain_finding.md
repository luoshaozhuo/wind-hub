# P1 级发现：运行时配置变更后 Storage 语义链断裂（2026-12-04 实测）

## 现象（复现路径）
1. 07:2x 修正 WTG_SIM01 word_order（little_endian→big_endian，DCEMS highBit=0 契约修复）
2. device_config_identity hash 随配置改变 → Collector 发布的新消息带新 device_config_id
   （dev_dbf44ac…（旧）→ dev_6d59b265…（新））
3. 07:27 起 Storage 的语义归档（cache/semantic-bindings/*.binding，仅 06:32 pin 的 5 个旧绑定）
   无法 load_device(新 config_id) → wide_ingestion._block("WIDE_RECORD_INVALID: exact historical
   Device semantic archive not available") → Kafka partition paused（历史出口停）
4. 同期 Redis/G1 实时出口继续工作（sink lease 机制自愈），Kafka producer 侧（Sink→Kafka）正常，
   单一断点在 Storage 消费侧——与原始 P1（单出口静默、其他出口存活）同族现象

## 恢复路径（实测）
1. `docker restart storage`（pin_current 追加新绑定，不替换旧绑定）→ bindings 5→6
2. `RetryBlockedPartition` RPC（expected_blocked_offset=9139）→ RETRY_ACCEPTED
3. TDengine 时间戳从 07:27 恢复追赶（07:44+ 继续）

## 结论
- 代码语义（schema_resolver._binding / semantic_archive.pin）是"不可变历史归档"设计——正确
- **缺口**：运行时配置变更无自动 re-pin / 无变更通知；RetryBlockedPartition 对语义归档缺失无效
  （需先重启 Storage），且无运维文档指明此两步恢复——"只能重启恢复"的 P1 族未完全关闭
- 建议（移交 ChatGPT）：Configuration 配置 revision 变更推送 / Storage 启动外的显式 pin RPC /
  RetryBlockedPartition 在语义缺失时自动尝试 pin 当前配置

## 证据
- blocked 记录：topic=windhub-history partition=0 offset=9139 reason=WIDE_RECORD_INVALID
- 消息原文：device_config_id=dev_6d59b265…（payload 与 key=simulation:WTG_SIM01 已脱敏记录）
- binding 目录：/app/data/storage/cache/semantic-bindings/（5→6 文件，mtime 06:32→07:56）

## 附加：测试污染自省（2026-12-04 08:00）
- 07:44 我用于连通性验证的探针消息（payload="probe-test"）写入 windhub-history topic，
  在 offset 13780 触发第二次 WIDE_RECORD_INVALID: invalid Kafka JSON v3（blocked_partitions
  中 payload 字段实证）
- 清理：storage-main group committed offset 重置 13781（跳过 poison）+ 清空 blocked_partitions
  + 重启 Storage；TDengine 于 08:15 追平当前时间，blocked=0
- 教训：验证消息不得进入业务 topic；此污染为验收操作引入，非产品缺陷

## 最终状态
- 历史链路（Sink→Kafka→Storage→TDengine）：恢复正常、追平当前
- 实时链路（Sink→Redis/G1→DCEMS）：持续工作
- 遗留 P1 建议（移交）：语义归档自动 re-pin / RetryBlockedPartition 语义缺失时的恢复语义
