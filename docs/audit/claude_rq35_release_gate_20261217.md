# wind-hub RQ35 后端 Release Gate 复测（2026-12-17）

**RELEASE_GATE PASS，退出码 0。** 第二轮完整独立通过。被测对象为 fix/release-qualification-20261212 上的 051c0c5fa7f91a4070f02e2c6e63f781700717f1。后续审计提交仅含本报告及脱敏证据。最终合并由 ChatGPT 执行。

## 基线及执行

SOURCE_SHA_VERIFIED PASS。验收前及提交审计前远端 HEAD 均与目标一致，父提交 361644955ac830e0ee4517972ebcc7dad772af6d。变更仅涉及 tests/cross_module/common_rpc/test_common_real.py、tests/cross_module/manifest.example.json 和 tests/scripts/ci/test_int_manifest_attestation.py。生产源、部署、Vendor 与门禁脚本零差异。按目标 SHA 构建候选镜像，镜像 ID 和 OCI revision 见 [image](rq35_release_gate_20261217_evidence/final/image)。

激活 wind-hub Python 3.12.16，设置当前工作树模块路径，在独立挂载命名空间中执行原命令。沿用测试专用网络、归档卷及 taosdump，部署预检后启动实时 Collector。两轮分别创建隔离项目并签发 INT 清单。未改选择集合、断言、门禁判据或历史证据，未另行运行 D12、长稳、硬件或其他专项。已停止本次专属容器。

```bash
python3 scripts/dev.py env
python3 scripts/ci_gate.py release --part backend
```

## 最终完整运行

本次调用从 00:43:32 UTC 至 01:15:21 UTC。所有最终结果均来自 [final/gate.log](rq35_release_gate_20261217_evidence/final/gate.log) 对应的同一次执行。

| 项目 | 裁决 | 依据 |
|---|---|---|
| STATIC_CHECK | PASS | 测试结构、标准 Seed、DCEMS Seed、Ruff、格式、mypy、import-linter 全部通过 |
| TEST_COLLECTION | PASS | 3378 项，两轮 nodeid 排序后完全一致，部分参数化用例收集顺序不同 |
| COMMON_RPC_AUTHORIZATION | PASS | 查询、越权拒绝、配置重载、重载后查询均验证 |
| TDENGINE_RESTART | PASS | 重启后原端口可回读已确认数据 |
| BACKEND_FULL | PASS | 2948 passed，363 deselected，零失败、错误、跳过、阻断。7 条 pytest 警告涉及 record_property 与 xunit2 的兼容性 |
| E2E_MATRIX_CONTRACT | PASS | 17/17，零跳过、零阻断 |
| RELEASE_GATE | PASS | GATE RESULT 为 PASS，release.exit 为 0 |

### RPC 身份

final/roles.log 和 live-roles.log 核对了清单及实际容器。三项 reload_authorized 均为布尔 true。token_env 绑定各自 QUERY_TOKEN，配置身份绑定实际 CONFIG_TOKEN，两者不同。未交付凭据值或清单原件。

| 角色 | config_token_env | 查询身份重载 | 配置身份重载 |
|---|---|---|---|
| [Collector](rq35_release_gate_20261217_evidence/final/common-collector.json) | WIND_HUB_INT_COLLECTOR_CONFIG_TOKEN | PERMISSION_DENIED | RELOAD_UNCHANGED |
| [Sink](rq35_release_gate_20261217_evidence/final/common-sink.json) | WIND_HUB_INT_SINK_CONFIG_TOKEN | PERMISSION_DENIED | RELOAD_UNCHANGED |
| [EnergyManager](rq35_release_gate_20261217_evidence/final/common-energy_manager.json) | WIND_HUB_INT_EM_CONFIG_TOKEN | PERMISSION_DENIED | RELOAD_UNCHANGED |

test_common_real.py 第 146～163 行使用查询身份复核 GetServiceStatus，三项哈希均保持与签发清单一致。配置未变化，配置身份重载正常完成。

### TDengine 与首发错误

两轮均使用带 windhub.d2.disposable=true 标记的独立 TDengine 3.3.6.13 容器，显式启用重启测试，固定 127.0.0.1:24641 → 6041。最终运行启动时间由 00:42:53 UTC 更新至 00:56:03 UTC，容器 ID 和固定映射不变。见 final/d2-before.log、d2-after.log。

[首发记录](rq35_release_gate_20261217_evidence/first/gate.log) 为 FAIL，退出码 1，2946 通过、0 断言失败、2 项设置错误，矩阵契约 17/17。独立的 R5 服务夹具在 tests/fixtures/services/r5_stack.py 第 157～170 行启动时，Docker 对 127.0.0.1:51421 的端口转发返回 HTTP 500。两个 test_tdengine_open_lifecycle.py 用例未进入测试体。见 [startup-errors.log](rq35_release_gate_20261217_evidence/first/startup-errors.log)。故障属于环境供给，Docker 拒绝该端口的底层原因未知。24641 映射未漂移。重建隔离测试栈、重新签发清单并完整重跑后，两项均通过。

## 结论

REMAINING_PRODUCTION_DEFECTS 本次门禁未确认遗留生产缺陷。结论限于指定 SHA 的后端发布门禁。两份证据目录各有 SHA256SUMS，gate.log 为脱敏节选，raw.sha256.txt 记录原始输出摘要。未创建 PR，未合并。
