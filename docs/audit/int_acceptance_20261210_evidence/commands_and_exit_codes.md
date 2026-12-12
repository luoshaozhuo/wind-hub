# 独立验收命令与退出码清单（2026-12-10）

基线 HEAD：`38fadb9ace0240e54431d376d2ecb2f8806a6de9`（与 origin 同步，工作树干净）
环境：`python3 scripts/dev.py env` → PASS（wind-hub / Python 3.11.16）

## 静态检查（实际退出码）

| 命令 | RC | 结果 |
|---|---|---|
| `ruff check src tests` | 1 | 74 errors（67 energy_manager 历史 + 7 交付面新增） |
| `ruff format --check src tests` | 1 | 49 files（37 历史 + 12 交付面新增） |
| `mypy src` | 1 | 58 errors/11 files（与既有基线持平） |
| `lint-imports` | 0 | 23 kept / 0 broken |
| `python3 -m compileall -q src tests` | 0 | PASS |
| `python3 scripts/generate_rpc.py --check` | 0 | PASS，contracts/ 零 diff，工作树干净 |
| `python3 scripts/check_test_structure.py` | 0 | PASS（282 test files） |

## 收集与台账

| 命令 | RC | 结果 |
|---|---|---|
| `pytest --collect-only -q` | 0 | 2821 tests collected |
| `pytest tests/scripts/ci/test_tc_nodeid_ledger.py test_module_tc_ledger.py test_test_structure.py test_test_structure_contracts.py` | 1 | 52 passed / 1 failed（见失败清单 A3） |

## 模块回归（批内串行为准）

| 批次 | 命令 | 结果 |
|---|---|---|
| B1 | `pytest tests/core tests/contracts tests/configuration_service tests/energy_manager` | 992 passed / 2 failed / 1 skipped / 1 xfailed（串行复核） |
| B2 | `pytest tests/collector tests/commander tests/industrial_gateway tests/data_generator tests/cli` | 732 passed / 10 failed |
| B3 | `pytest tests/sink_service tests/storage_service tests/scripts` | 864 passed / 2 failed / 116 skipped（供给真实 NATS/Redis 后；供给前 862/4/116） |
| CM | `pytest tests/cross_module` | 6 passed / 46 errors（全部 fixture 级 BLOCKED: WIND_HUB_INT_MANIFEST is required） |
| E2E | `pytest tests/e2e/test_scenario_matrix.py`（探针） | 6 errors（fixture 级 BLOCKED: WIND_HUB_D12_MANIFEST is required） |

注：首轮三批并行执行时 `tests/energy_manager/test_runtime_service.py::test_real_grpc_control_watch_and_scope_separation`
因跨进程干扰失败；串行复跑单独与批内均全绿（121 passed/1 skipped），判定为执行方式干扰，非产品缺陷。

## INT-002 与反例（显式）

`pytest tests/cross_module/configuration_runtime tests/cross_module/independent_observation` → 6 passed（RC 0）

## 真实服务供给复测（受管容器）

```
docker run -d --name accept-redis-16379 -p 127.0.0.1:16379:6379 redis:7-alpine
docker run -d --name accept-nats-4222 -p 127.0.0.1:4222:4222 nats:2.10-alpine
pytest tests/sink_service/test_realtime_real_link.py tests/sink_service/test_p1_idempotence_and_redis_db.py
→ 16 passed
```

测试后 `docker rm -f accept-redis-16379 accept-nats-4222`，`docker ps -a` 归零。

## 失败 nodeid 全量清单

见验收报告 §6。
