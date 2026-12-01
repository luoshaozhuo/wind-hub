| 文件 | exit | pytest 原始摘要 |
|---|---|---|
| `tests/system/acquisition/test_modbus_data_flow.py` | 0 | 2 passed in 19.76s |
| `tests/system/command/test_write_idempotency.py` | 1 | 1 failed, 5 errors in 4.38s |
| `tests/system/network/test_modbus_network_degradation.py` | 0 | 3 passed, 7 skipped in 3.36s / 7 deselected in 4.16s |
| `tests/system/network/test_netem_selfcheck.py` | 0 | 3 passed, 7 skipped in 3.45s / 3 deselected in 4.21s |
| `tests/system/recovery/test_endpoint_change.py` | 1 | 5 failed in 45.00s |
| `tests/system/recovery/test_graceful_shutdown.py` | 0 | 2 passed in 14.82s |
| `tests/system/recovery/test_process_kill.py` | 0 | 1 passed in 14.69s |
| `tests/system/recovery/test_protocol_disconnect.py` | 1 | 1 failed in 12.89s |
| `tests/system/recovery/test_reconnect_reload_race.py` | 1 | timeout；未完成用例 NOT_RUN |
| `tests/system/recovery/test_reload_failure.py` | 1 | 1 failed in 13.04s |
| `tests/system/recovery/test_resource_stability.py` | 1 | timeout；未完成用例 NOT_RUN |
| `tests/system/recovery/test_restart_recovery.py` | 1 | 1 failed, 1 passed in 18.36s |
| `tests/system/recovery/test_watchdog_recovery.py` | 1 | timeout；未完成用例 NOT_RUN |
| `tests/system/reload/test_server_config_apply.py` | 1 | timeout；未完成用例 NOT_RUN |
| `tests/system/runtime/test_desired_state_restore.py` | 0 | 2 passed in 23.02s |
| `tests/system/startup/test_server_startup.py` | 1 | timeout；未完成用例 NOT_RUN |

整改前 command 失败已由最终 SHA 的 6 passed 替代；文件独立通过不抵消合跑失败。
