# F3 `sink stop` → FAILED 间歇失败根因（candidate `9d31d915`）

## 现象（同一 SHA、全新隔离栈，3 次 F1F2F3）

| 轮次 | 结果 | 失败点 |
|---|---|---|
| T04 final `--run` 内 F1F2F3 | **2 failed** | F3 line50 `delivery dcems_wtg01 did not reach STOPPED: FAILED`；F1 line153 `assert 'BAD' == 'GOOD'`（F3 未恢复 → 级联） |
| 全新栈复现 #1 | **2 failed** | 同上，症状逐字一致 |
| 全新栈复现 #2（带轮询） | **2 passed** | F1 端到端 conversion 全链通过 |

结论：**间歇性**（2 失败 / 1 通过），非确定性；F1 的失败为 F3 级联，conversion 链本身在通过轮次完整验证
（`fault_status 0/1 → int01_to_bool → device_fault_active → DCEMS f/t`）。

## 根因链（代码级）

1. `src/sink_service/application/output_pool.py::_physical_key`：
   `gateway` 的 physical key = `(kind, connection["endpoint"])` —— **不含 `gateway_id`**。
   T04 十个 Sink（`dcems_gateway_01..10`）endpoint 全为 `127.0.0.1:52075` → **十个 Delivery 共享同一个
   `_PhysicalQuota`**（含 `tasks` 集合与 `unsafe` 标志；`_SinkOutput.unsafe` 是对 `physical.unsafe` 的代理，
   见 `output_pool.py:86-87`）。
2. `SharedSinkOutputPool.release()`（candidate `output_pool.py:312-317`）：
   `adapter.close()` 后检查 `current.physical.tasks` —— 该集合包含**所有兄弟 Delivery 的在途原生写**
   （`_QuotaWriter._start` 把 task 加入 `self._output.physical.tasks`）。
   十机每 100ms 各写一批，stop wtg01 的瞬间任一兄弟在途 → `unsafe=True` →
   `raise ConfigurationError("cancelled native Sink I/O requires external fencing")`。
3. 该异常从 `RealtimeDeliveryPort.stop()` → `_reconcile()` 冒出 → `delivery_registry` 置
   `actual_state=FAILED, last_error=str(exc)` → 测试 `_wait_delivery_state(..., "STOPPED")` 30s 内持续观测
   `FAILED`（重试 reconcile 每次都可能再次撞上兄弟在途写 → 长时间停在 FAILED）。
4. 对照探针：手动 `cli sink stop` 两次恰好落在兄弟空闲窗口 → `STOPPED`、`last_error=""`
   （`diagnosis/summary.txt`、`diagnosis/timeline.txt`），与 50% 量级的竞态一致。

## 原分支对照（该问题在原开发分支已修）

`origin/feat/dcems-gateway-smoke-20261126` 的 `src/sink_service/application/output_pool.py`：

```python
# 本 Sink 自有的在途原生写。release 的结算检查只看自己的写；
# 共享同一物理目标的兄弟 Delivery 在途写不得触发错误栅栏。
self.tasks: set[asyncio.Task[BatchOutcome]] = set()
...
self._output.tasks.discard(task)   # _finish 只 discard 自己的集合
...
self._output.tasks.add(task)
...
# release 只检查 current.tasks（本 Sink 自有），不再检查 physical.tasks
if any(not task.done() or task.cancelled() for task in current.tasks):
```

## 最小文件级整改建议（不恢复整批 Sink 代码）

| 优先级 | 文件 | 必要性 |
|---|---|---|
| **必须** | `src/sink_service/application/output_pool.py` | 上述误栅栏修复（约 +11/-4 行，仅 fence 判定范围）。没有它 F2/F3 的 Delivery STOP/START 在共享 endpoint 场景下间歇 FAILED。 |
| **建议一并** | `src/sink_service/application/realtime_delivery.py` | 原分支同批：`stop()` 给 `writer.settle()` 加 `io_wait_timeout_ms` 超时（防 stop 悬挂）；`start()` 在上一次 stop 未安全收尾（`_stopping=True`）时先补完清理再启动（否则 FAILED 后 F2 start 抛 `previous Delivery stop has not safely settled`）；附 start/stop 日志。 |
| 不需要 | `src/sink_service/infrastructure/config_io.py` | 纯 ruff format 括号换行，无行为差异。 |
| 不需要 | `src/sink_service/infrastructure/reliable_runtime.py` | 仅日志与错误记录增强；T04/T05 走 realtime Gateway 交付，非本失败路径。 |

判定依据：`tests/third_party/dc_ems/test_t04_f1f2f3_live.py`、`run_t04_final_regression.sh` 与原分支**逐字节一致**；
候选与其唯一功能差异即上述 Sink 文件集。按任务规则，生产代码依赖交 ChatGPT 裁定，本轮未擅自合入。
