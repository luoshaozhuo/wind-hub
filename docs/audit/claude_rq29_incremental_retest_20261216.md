# wind-hub RQ29 最终增量复测审计（2026-12-16）

## 身份与范围

- 仓库/分支：`luoshaozhuo/wind-hub` / `fix/release-qualification-20261212`
- 基线：`c7900030fe564f2f4b5024c6d023d3431e965079`
- 目标及执行 HEAD：`3966f315d4fcd709276b9180cd26ad5424d82b19`；远端分支同 SHA，基线是目标祖先，提交链仅 `3966f315d`。
- Python：Conda wind-hub CPython 3.12.16，`scripts/dev.py env` PASS。
- RQ28 报告和 17 份原始证据已读取；保留原件。完整 diff：12 文件，+571/-136；`src/`、`deploy/`、`third_party/` 零差异。
- 本报告记录已实际完成的检查。**23 项真实系统复测均未执行，不能据此给出通过裁决。**

## 已执行证据

| 检查 | 状态 | 证据 |
|---|---|---|
| SOURCE_SHA_VERIFIED | PASS | 本地/远端/指定目标同 SHA；基线为祖先；工作区起始干净 |
| CHANGED_FILES_STATIC | PASS | 11 个变更 Python 文件 Ruff、format 均通过；`git diff --check` 通过 |
| TARGETED_REGRESSION | PASS | `test_joint_worlds.py` + `test_joint_evidence.py`：24 passed；`test_em_simulation_supply.py` + `test_control_wiring_supply.py` + `test_control_hash_preflight.py`：18 passed；共 42 passed |
| 全新配置供给 | PASS（仅供给） | `prepare_joint_worlds --reactive-unit kvar` 输出于隔离 `/tmp/windhub-rq29-P7y7UG/worlds`；INT/EM/D12 三库 integrity=ok、FK=0；INT 3 台/端口 15021–15023，D12 10 台/端口 15021–15030 |
| EM 任务绑定 | PASS（仅配置） | `gateway-sim:gw-wtg-sim01` 的 scenario_id 为 `data-generator-sim:wind-plant-physical` |
| D12 G1 映射 | PASS（仅配置） | 十台独立 DCEMS G1 接口，控制点为 `ctrlActPow`/`ctrlReActPow`，target_device_id 逐台对应 `WTG_CTRL001..010` |
| 候选镜像 | PASS | RQ28 镜像 revision 为 `7504fc863035…`，不满足 `attest_manifest.py:169-170` 的当前 SHA 签发要求。已真实构建 `windhub-int:3966f315d4fc`，镜像 ID `sha256:1b60a0b7b8fe58ab2a115657c99d29e0619aa9f19ca9b034390ab485a1de8d63`，revision 与目标 SHA 一致 |
| 隔离运行栈与 manifest | BLOCKED | 尚未部署本轮 INT、EM、D12 独立栈，也未主动签发对应 manifest；不能在 RQ28 旧容器上执行本轮正式复测 |

RQ28 旧 D12 容器仍在运行，部分业务容器反复重启。它不是本轮新供给的隔离栈，未用于 RQ29 系统判定。`manifest.example.json` 内反馈 SQL 仍是占位 SQL，必须在真实部署中核定 SQL 返回单位后填写 `feedback_sql_unit`；未从占位示例推断单位。

## 23 项正式总账

| 类别 | 项目 | 状态 | 本轮证据 |
|---|---|---|---|
| INT-004 | MODBUS / IEC104 / ADS | NOT_RUN / NOT_RUN / NOT_RUN | 无本轮签发 INT manifest；不能验证 DCEMS 发令至反馈回采 |
| EM_CLOSED_LOOP | 1 项 | NOT_RUN | 无本轮签发 EM 运行配置；无 `em-commander.json`，因此不能推断 Commander 最终执行结果 |
| DCEMS_CONTROL_LOOP | 1 项 | NOT_RUN | 无本轮签发 D12 manifest |
| CONTROL_MATRIX | CTRL-01 / 02 / 03 / 04 / 05 / 06 | 全部 NOT_RUN | 未取得真实 Vendor/GRID_SIM01 场级实测 |
| CONTROL_SAFETY | CTRL-07 / 08 / 09 | 全部 NOT_RUN | 无 `ctrl08-ingress.json`；不能推断恢复后物理执行 |
| FULL_CHAIN_FAULT | nats / kafka / redis / tdengine | 全部 NOT_RUN | 无干净故障栈、Storage/JetStream/Kafka/TDengine 本轮轨迹 |
| BUSINESS_FAULT | 五项 | 全部 NOT_RUN | 同上 |

计数：PASS 0、FAIL 0、BLOCKED 0、NOT_RUN **23**。前置运行栈签发为 BLOCKED；正式项目保持 NOT_RUN，避免把未执行混成真实测试失败。

## 专项判定

```text
INT_004_MODBUS              NOT_RUN
INT_004_IEC104              NOT_RUN
INT_004_ADS                 NOT_RUN
EM_CLOSED_LOOP              NOT_RUN
DCEMS_CONTROL_LOOP          NOT_RUN
CTRL_01                     NOT_RUN
CTRL_02                     NOT_RUN
CTRL_03                     NOT_RUN
CTRL_04                     NOT_RUN
CTRL_05                     NOT_RUN
CTRL_06                     NOT_RUN
CTRL_07                     NOT_RUN
CTRL_08                     NOT_RUN
CTRL_09                     NOT_RUN
FULL_CHAIN_FAULT_NATS       NOT_RUN
FULL_CHAIN_FAULT_KAFKA      NOT_RUN
FULL_CHAIN_FAULT_REDIS      NOT_RUN
FULL_CHAIN_FAULT_TDENGINE   NOT_RUN
BUSINESS_FAULT_COLLECTOR_REALTIME NOT_RUN
BUSINESS_FAULT_SINK        NOT_RUN
BUSINESS_FAULT_STORAGE     NOT_RUN
BUSINESS_FAULT_GATEWAY_G2  NOT_RUN
BUSINESS_FAULT_DCEMS_SERVER NOT_RUN
COMMANDER_NOT_FOUND_ROOT_CAUSE  NOT_DETERMINED（无本轮 request_id 链）
STALE_COMMAND_EXECUTION     NOT_DETERMINED（无本轮 ingress/Commander/DG 链）
STORAGE_BACKLOG_ROOT_CAUSE  NOT_DETERMINED（无本轮 offset/缓冲/持久化轨迹）
REMAINING_PRODUCTION_DEFECTS 未判定；RQ28 未证实生产缺陷不等于本轮已排除
REMAINING_TEST_DEFECTS       未判定；42 项关联回归通过
REMAINING_SIMULATION_GAPS   未判定；配置静态绑定通过不等于物理闭环
REMAINING_VENDOR_LIMITATIONS  沿用 RQ28 已知登录/视图限制；本轮未重新判定
READY_FOR_MERGE             NO（23 项未执行，交由 ChatGPT 裁决）
READY_FOR_RELEASE           NO
PRODUCTION_READY            NO
```

RQ28 已通过且本轮明确排除的 INT-001/002/003、DCEMS_DEPLOY、SCENARIO_MATRIX E2E-01..06、THREE_EXIT、CTRL-10、RUNTIME_RELOAD、RECOVERY_CONFIG/INFRA、Delivery 单位转换、Storage 备份恢复、P3 容量、SOAK、CLI-TC-06、100% 覆盖率均标为 **PREVIOUSLY_VERIFIED**，本轮未重复执行。

## 继续执行的最小条件

以本轮生成的 INT、EM、D12 文件及已构建的目标镜像分别部署三套串行隔离栈，核实网络地址、凭据、端口、配置 Hash、真实反馈 SQL 单位并签发 manifest，然后仅运行指定 23 项。若出现 NOT_FOUND、CTRL-08 陈旧命令或 Storage 积压，须按用户列出的原 request_id、DG 执行和分区 offset 证据链定位，不能根据末端错误码推测生产根因。
