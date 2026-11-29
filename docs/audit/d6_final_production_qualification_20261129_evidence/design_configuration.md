# D6 设计审查：Configuration / Contracts / Core / CLI

审查 SHA：429cf59aaa6b117c7d414d337cdeb6aec9883d41。只读静态审查，CLI P1 另有真实 gRPC 复现。

| ID | 级别 | 状态 | 差异与定位 | 最小建议 |
|---|---|---|---|---|
| CFG-01 | P1 | REPRODUCED | CLI 每次发布先读 current revision 并派生 stage/commit ID；commit 已成功但响应丢失后，同 request-id 的 expected revision 改变，Repository 幂等指纹随之改变。`cli/configuration_commands.py:123-157`、`sqlite/repository.py:375-389` | 持久并原样恢复 base revision/candidate/commit 身份，或提供按 actor/request_id 的正式结果查询。 |
| CFG-02 | P2 | STATIC_CONFIRMED | 新 request-id 的 no-op 目录被 `replayed=unchanged` 错标为幂等重放。`sqlite/repository.py:521-529,731-790` | 分离 unchanged 与 replayed，仅持久重放命中设置 already_applied。 |
| CFG-03 | P2 | STATIC_CONFIRMED | CLI service-bundle 只校验逐文件 SHA，未重算 Manifest/target_revision/total_bytes；成功 Fixture 甚至用非 SHA 的 target-sha。`cli/configuration_commands.py:417-440`、`tests/cli/test_configuration_operator_commands.py:121-144` | 按服务端算法重算闭包摘要和总字节，补篡改反例。 |
| CFG-04 | P2 | STATIC_CONFIRMED | Common Diagnose 未读取请求 timeout_ms，也无阶段 deadline。`inbound/grpc/common_server.py:357-384` | 单调 deadline 限制各阶段，逾期后续 NOT_RUN，补慢 SQLite/取消测试。 |
| CFG-05 | P2 | STATIC_CONFIRMED | GetPointTableBundleRequest.expected_manifest_sha256 是普通 string，设计要求 optional，无法区分缺省和显式空值。`configuration_repository.proto:265-268` | 统一 optional 或空串规范，并同步 Descriptor/HasField 测试。 |
| CFG-06 | P2 | STATIC_CONFIRMED | ListReferences 游标无固定快照，翻页期间新引用可进入后续页。`repository_server.py:613-653`、`sqlite/repository.py:1437-1464` | 游标绑定首页 revision/行水位并签名，后续页限制该水位。 |
| CFG-07 | UNKNOWN | DESIGN_CONFLICT | 通用不可变冲突实现/Configuration 设计为 FAILED_PRECONDITION，Contracts 对同版异内容写 ALREADY_EXISTS。`repository_server.py:84-91` | 先统一规范错误码，再改实现与真实 RPC 测试。 |

静态扫描未发现 config push/apply、NotifyConfigRevision、snapshot_io、PointValue 等禁止旧入口。SQLite legacy=True 属于有测试的 v1 数据库迁移，不能当废弃残留删除。
