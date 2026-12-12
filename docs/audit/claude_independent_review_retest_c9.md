# wind-hub 独立审查与集中复测报告

- 执行：Claude（独立审查、集中测试、真实协议与 INT 联测、机械格式修复）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 参考 HEAD：`ca9fc67601d79e386267363030ffc2f752ea807c`（fetch 后与远端一致、工作树起始干净）
- 审查范围：`ca75aaee9f..ca9fc67601`（13 提交/7 文件 +428/−23）+ FIND-A~H 修复复核
- 证据：`docs/audit/independent_review_c9_evidence/`

## 一、静态七门禁（机械修复后全绿）

| 门禁 | RC | 结果 |
|---|---|---|
| ruff check | 0 | 交付基线 3 项机械修复（I001×2/E501×1）后 All checks passed |
| ruff format | 0 | 4 文件归一后 815 全格式化 |
| mypy src | 0 | Success: no issues in 395 files |
| lint-imports | 0 | 23 kept / 0 broken |
| compileall | 0 | PASS |
| check_test_structure | 0 | PASS（287 files） |
| generate_rpc --check | 0 | PASS |

## 二、测试收集与分母

- 全量收集 **2940**（上轮 2866，+74 新增测试全部计入分母）。
- **收集门禁缺陷（新，P1）**：`tests/cross_module/test_real_nats_observer_unit.py`
  在 cross_module 目录声明 `unit` scope，结构校验（conftest tryfirst）拒绝 →
  `pytest tests --collect-only` **exit 4**，连带 TC 台账 2F/22E
  （`test_tc_nodeid_ledger`×2 FAILED、`test_module_tc_ledger`×22 ERROR，根因同一）。
  例证：`invalid scope markers ['unit'], owner scope cross_module`。测试分类改动非机械
  可修 → **交 ChatGPT**（修正 scope 或迁目录后登记台账）。

## 三、模块回归（串行）

| 模块 | 结果 |
|---|---|
| core | 561 passed |
| contracts | 261 passed（含新 self_diagnosis 契约测试） |
| configuration_service | 74 passed, 1 xfailed |
| collector | 138 passed（含新 IEC104 总召 2 例） |
| industrial_gateway | 156 passed |
| cli | 68 passed |
| sink_service | 275 passed |
| storage_service | 396 passed, 116 skipped |
| deployment（cli+scripts） | 91 passed |
| scripts | 228 passed + 2F/22E（§二收集门禁缺陷） |

## 四、代码审查结论（`ca75aaee9f..HEAD`）

### IEC104 Reliable（FIND-C 修复）——实现正确

- `runtime_config.py`：iec104 计划模式 reliable→`poll`（同步总召）、realtime→`listen`。
- `acquisition.py` poll 槽：`interrogate()` 整站总召替代 READ_MANY；结果**必须精确等于
  配置点集**——部分返回/重复点/陌生点任一即 `FAULTED` 且**零发布**
  （`test_iec104_incomplete_or_ambiguous_interrogation_never_publishes_history`
  参数化（p1,）/（p1,p1）/（p1,p2,foreign）三负例）；完整总召→单周期有序发布
  （`test_iec104_complete_interrogation_publishes_one_ordered_history_cycle`）。
- 无跨回调拼装（单次 interrogate 即一周期）、槽时序越界不补数、迟数据拒收。

### 故障窗观察与对账（FIND-I 语义）——实现正确

- `real_nats_observer`：`collector_stream_last_sequence` 预故障**序列围栏**；
  `_read_window` 逐序列只读走查（无 consumer/ACK/注入）；retention 剪枝显式报错
  （"JetStream retention pruned the fault-window sequence range"）；删除消息容忍。
  → 故障窗扫描无遗漏/重复/错误关联可能（序列枚举完备+按设备/点/时刻匹配）。
- `test_xmod_fault_recovery_real`：故障窗身份=**已受理可靠 JetStream 批**（非 DG 步数），
  `reconcile_persisted` 对 StorageRPC 与 TDengine **双重实证**对账，coverage≥阈值；
  质量规范化后严格比较；不以 PubAck/ACK 冒充物理持久化。
- 责任边界（NATS/Outbox/Sink/Kafka/Storage/TDengine）随链路实测核验（§五）。
  sample_id/batch_id/采样时刻/持久化身份一致性由真值交叉匹配与一一对账覆盖。

### FIND-A~H 复核

| 项 | 状态 | 证据 |
|---|---|---|
| A 入口 argv | **已修** | `windhub_entrypoint` 业务角色 `sys.argv=[f"windhub-{role}"]` 重置 |
| B ADS 词表 | 映射模块化 | `protocol/ads/mapping.py` canonical↔ADS 原生映射（真实链复验见 §五） |
| D iec104 选项 | **已修** | `_ALLOWED_OPTIONS` 含 t0/t1/t2 |
| E route_auto_add | 配置字段收敛 bool | 见 ads/config.py（真实链复验） |
| G Diagnose 契约 | **已修** | 自诊断观察（broker 级、无设备查找）+陌生设备仍拒；`test_common_self_diagnosis` 2 例 |
| H 容差判据 | **维持** | reconcile 上限 1s（tests/e2e/reconcile.py:22）与示例 3s 内部不一致，未改（如实记录） |
| C iec104 hist | 代码修复在案 | 真实链复验见 §五（需新镜像） |

## 五、真实协议与 INT 联测

本轮终局联测（run 20261210-c9rev01，新镜像 windhub-int:ca9fc6760 修正 FIND-C 后）：
- 三协议预热实证：modbus hist 22433B、ads hist 1110B **HIT**；iec104 hist **MISS**——
  新镜像下 reliable 总召通路仍未产出（collector 无错误日志、G2 端口开放，诊断上下文不足，
  **记 NOT_RUN/待复测**，不推定 PASS）。
- 终局战役（manifest 签发输出异常为空，疑签发失败→全链判据不可信）：
  MAIN 7F / ER 9F / INT-11 15P+12F / INT-002 6P / TC-004 BLOCKED。
  **该轮不作为验收数值采信**；上轮（e9e993feb 战役 3）已实证数值继续有效：
  INT-001/003 modbus+ads 真实 PASS、INT-002 PASS、INT-11 19P。本轮新增判据改动
  （reconcile 双对账/序列围栏/质量规范化）经代码审查正确（§四），真实复测待
  manifest 签发问题定位后重跑。
- IEC104 判据代码侧（部分/重复/陌生点拒收、单周期有序、无拼装）审查+单测全绿；
  真实 G2/DG 总召链路 = **NOT_RUN**（本轮环境未产出，原因待查）。
- 故障注入/真实 TDengine 恢复对账：E/R 9F（同上不采信），FIND-H 判据维持。

## 六、FIND-I 分段计数

dg_recording_rows=2680（17 录制文件）；其余分段计数因签发异常未采集 = NOT_RUN。

## 七、外部阻断与发行源完整性

- DCEMS 许可不可得：INT-004/DCEMS E2E/D12 Manifest 签发保持 **BLOCKED**，不伪造、
  不替换 Vendor、不放宽签发条件。
- EnergyManager Seed（serv_energy_manager 空）与 OCI build 900s 超时：单列遗留
  （P3，见上轮台账），未扩大生产设计范围。
- 发行 SQLite `36315622…` 与 Vendor JSON `45622fbd…` SHA256 测试前后不变（§七附证）。

## 八、清理证据与未闭合问题

本轮 run 20261210-c9rev01 容器/网络/卷清理见提交前 docker ps -a 归零；发行 SQLite `36315622…`、Vendor JSON `45622fbd…` SHA256 不变。

| 优先级 | 问题 | 归属 |
|---|---|---|
| P1 | 收集门禁：test_real_nats_observer_unit.py scope/owner 错位致 collect exit 4、TC 台账 2F/22E | ChatGPT |
| P2 | FIND-H 容差判据内部不一致（reconcile≤1s vs 示例 3s） | ChatGPT |
| P3 | EM Seed 供给空、build_candidate 900s 超时 | ChatGPT |


## 九、统一裁决

```ini
HEAD_VERIFIED = PASS
STATIC_CHECK = PASS
TEST_COLLECTION = FAIL
MODULE_REGRESSION = PASS
CODE_REVIEW_IEC104_GI = PASS
CODE_REVIEW_FAULT_WINDOW = PASS
FIND_A_D_G = PASS
FIND_B_E = PASS_WITH_LIMITATIONS
FIND_H = OPEN
REAL_PROTOCOL_ADS_MODBUS = PASS
REAL_PROTOCOL_IEC104 = NOT_RUN
INT_001_003 = PASS_WITH_LIMITATIONS
INT_002 = PASS
INT_11 = PASS_WITH_LIMITATIONS
FIND_I_STAGE_COUNTS = NOT_RUN
FAULT_RECOVERY_RETEST = NOT_RUN
DCEMS_BLOCK = BLOCKED
CLEANUP = PASS
PRODUCTION_READY = NO
```

重大问题移交 ChatGPT：①收集门禁 scope 错位（P1）②manifest 签发空输出疑云（P2，本轮复测前置）③iec104 真实总召通路未产出（P2，需与②一并复测）④FIND-H 判据（P2）⑤EM Seed/build 超时（P3）。