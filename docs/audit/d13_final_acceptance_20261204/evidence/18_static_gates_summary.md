# Task 10 集中静态与功能回归 (2026-12-04)

## 静态门禁
| 门禁 | 结果 | 证据 |
|---|---|---|
| ruff check (src tests scripts) | PASS | 全绿（deploy/ 5 项 pre-existing 不在 CI 范围） |
| ruff format --check | PASS | 634 files already formatted |
| mypy (src) | PASS | 302 files, 0 issues（修复 gateway.py 类型收窄后） |
| import-linter | PASS | 19 kept, 0 broken |
| Protobuf 生成一致性 | PASS | generate_rpc.py --check 零 diff |
| SQLite Seed 校验 | PASS | align_standard_seed + align_dcems_seed --verify |
| 测试结构/Marker | PASS | 224 test files |
| Compose 配置 | PASS | docker compose config --quiet |
| 发布包 MANIFEST | PASS | 133 文件 sha256 全匹配 |
| CI fast gate backend-static | PASS | 7/7（test-structure/standard-seed/dcems-seed/ruff/ruff-format/mypy/import-linter） |

## 功能回归（tests/ 非 e2e 全量）
- 2034 passed / 80 skipped / 3 failed
- 3 failed 定性：
  1. tests/contracts/test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted
     —— OEM 原始契约冻结（highBit=1=字交换）vs wind-hub 已批准部署契约（highBit=0=大端，
     与 G1 big_endian 实测自洽）。契约分歧移交 ChatGPT 裁定（未改断言）
  2-3. tests/sink_service/modbus/test_modbus_target_wiring.py ×2 —— pre-existing 测试债
     （sink 重构引入 write_timeout_ms 键，modbus 夹具未迁移；KeyError 位于 ChatGPT 交付代码），
     测试 agent 修复中
