# wind-hub 第二十一轮定向独立复测报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `7583a26b2439e7f9d51bfa4699c3a90536f21fbd`（父 `1214cf894…`、Tree `9b0bcf16…` 核验一致；**5 文件 +61/-32** ✓；冻结设计/覆盖台账内容/门禁判据/历史证据零改动）
- **重绑定被测 SHA** `e9cb4407251399a53035d59df59811e883ce43e3`（机械修复：ruff format 1 文件，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；无现场/硬件/PR/合并/发布/强推；未重复 release/INT/D12/soak/performance/Kafka 三副本/完整 TDengine/F08
- 证据：`docs/audit/round21_targeted_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq21-7583a26/`

## 1. 修复审查

- **缺陷 1 修复**（test_protocol_process）：IEC104 腿在 ACT_CON 后以有界轮询等待 `driver._unsettled_controls` 清空（匹配 ACT_TERM 才复用 CA/IOA），**无人工清除驱动状态、无固定延时顶替确认**；失败断言带 protocol/index/error_code/error_message/对端读回全量证据。
- **缺陷 2 修复**（realtime_adapters._RegisterImage）：同时标身份冲突→逐点 `settled`+`permanent`（不进 delivered、不报 native_unknown、镜像不被污染）；批次内 `confirmed_versions`/`expiration_times` 一致视图防重复目标覆盖；`BatchOutcome.permanent` 输出 → `classify_settlement` 永久拒与 DLQ 责任边界分离。

## 2. IEC104 定向复测（×10）：10/10 PASS

根因核实（IEC104_ROOT_CAUSE）：**上轮 FAILED 源于 ACT_CON 成功后 ACT_TERM 未返回即提交第二条命令**——驱动同 CA/IOA 在途保护（`_unsettled_controls`）保持，复用前须收匹配 ACT_TERM；True/False 两命令均到达软件对端（顺序/次数/IOA=1001/值逐项核对）；相同 request_id 重放零新增写；无人工清除/无固定延时。**缺陷 1 修复确认**。三协议写证明全集、IEC104 Core 控制确认集成、QueuedExecutor 回归（157 批内）全绿。

## 3. Modbus 定向复测（各 ×5）：5/5+5/5 PASS

对照冻结 Sink 设计 v2_29 与生产调用链逐项核实（12 判据全满足）：同时标不同 sample_id 明确拒绝（permanent=(1,)）；冲突点不进 delivered（delivered=(0,2)）；进 settled+permanent；不误报 native_unknown；不改寄存器值/质量/身份（镜像读回 [2.0,4.0]/[0,2]，冲突 9.0 未落）；混合批次正常点交付；同批次重复目标不覆盖冲突值（confirmed_versions 视图）；零基索引保持；`classify_settlement` 永久拒正确（unresolved=0）；Realtime 不重试确定性冲突；Redis/Kafka 错误分类未变（关联回归绿）；永久拒绝与 DLQ 责任边界分离。**缺陷 2 修复确认**。Modbus 输出全集、Realtime、Reliable 结算策略回归绿。

**SINK-TC-03/UR07-E01-E02 整体裁决：可核销**——Kafka/Redis 确认丢失幂等（二十轮独立证据）+ Modbus 镜像重建（本轮修复）+ DLQ 重投（十九轮）三腿齐备，非 DLQ 未知交付恢复满足设计判据（各输出类型边界已分别核对）。

## 4. 基础门禁

环境/锁 ✓；`diff --check` ✓；backend-static 7/7（机械修复后）；两套 TC 台账同会话 **47 passed**；覆盖脚本 EXIT=1=**7 OPEN**（如实）；**74 = 67 已核销 + 7 OPEN** ✓；**6 项退项=第二十轮 A 类逐键一致**（COL-sigterm/CMD-sigterm/late-write/writer-exclusion/GW-chain/DG-downstream）；新增 nodeid 收集归属绿。关联回归 **157 passed/0 failed**。

## 5. 两缺陷裁决

| 键 | nodeid | 执行 | 裁决 |
|---|---|---|---|
| CMD-TC-02/real-protocol-write-proof | test_protocol_process[modbus/ads/iec104] | ×10 + 全集绿 | **可核销**（缺陷 1 修复；ADS 软件资格与 TwinCAT 分列保持） |
| SINK-TC-03/UR07-E01-E02 | rebuild_unknown_image + mixed_batch + Kafka/Redis 证据 | ×5×2 绿 | **可核销**（缺陷 2 修复；DLQ 责任边界已分） |

## 6. 下一轮集中供给准确条件（复用二十轮预检，本轮未安装/提权/建实例）

| 项 | 精确条件 |
|---|---|
| taosdump | 版本须匹配 TDengine 服务端 **3.3.6.13**（官方 tools 包，与 tdengine/tdengine:3.3.6.13 镜像工具链同源） |
| 备份恢复 | 隔离卷 `/tmp` 与 `~/wind-hub-testdata` 分离文件系统（已在位）+ **root 挂载权限**（bind mount /etc/hosts；uid 1000 拒绝）→ 特权测试容器或授权 |
| TDengine 容量实例 | 六项环境变量：`WIND_HUB_TEST_TDENGINE_ENDPOINT`、`WIND_HUB_TEST_TDENGINE_PASSWORD`、`WIND_HUB_TEST_TDENGINE_CONTAINER`、`WIND_HUB_TEST_TDENGINE_WIDE_PROBE`、`WIND_HUB_TEST_TDENGINE_WIDE_RESTART`、`WIND_HUB_TEST_TDENGINE_WIDE_CAPACITY`；指向**独占空测试实例**（禁共享/生产） |
| CLI 受管容器 | containerd + systemd 上下文（本机 containerd 缺、systemctl 在） |
| INT/D12 | `WIND_HUB_INT_MANIFEST`+`WIND_HUB_D12_MANIFEST`（本轮 SHA 签发、fresh `/tmp/windhub-int-evidence-*`/`/tmp/windhub-d12-evidence-*`）+ **DCEMS Vendor 许可** |

FINAL_E2E_PREREQUISITES = BLOCKED（上述缺项）。

## 7. 总账（被测 SHA e9cb44072 = 7583a26 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
TC_NODEID_LEDGER = PASS
CLOSED_67_VERIFIED = PASS           # 74=67+7；6 退项=二十轮 A 类精确
IEC104_ROOT_CAUSE = CONFIRMED       # ACT_CON 后未候 ACT_TERM 即复用 CA/IOA
IEC104_WRITE_PROOF = PASS           # ×10 绿
THREE_PROTOCOL_WRITE_PROOF = PASS   # 全集绿
MODBUS_CONFLICT_SETTLEMENT = PASS   # 12 判据全满足
MODBUS_MIXED_BATCH = PASS           # ×5 绿
MODBUS_IMAGE_RECOVERY = PASS        # ×5 绿
SINK_UNKNOWN_DELIVERY = PASS        # 三腿齐+DLQ 边界→UR07 整体可核销
NEW_DEFECTS = 0
COVERAGE_CLOSABLE = 2               # 写证明 + UR07 建议退项
REMAINING_PRODUCTION_IMPLEMENTATION = 1   # CLI-TC-06 网段批量（单列）
REMAINING_TEST_IMPLEMENTATION = 0
REMAINING_EXTERNAL = 4              # STO×3 + CLI-TC-02
FINAL_E2E_PREREQUISITES = BLOCKED
READY_FOR_MERGE = NO                # PRODUCTION_READY 未 YES（既定口径）
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

剩余 7 OPEN 中 2 项建议退项后=5（CLI-TC-06 生产单列 + 4 外部）。**合并由 ChatGPT 裁决**。

## 8. 证据索引

`docs/audit/round21_targeted_20261214_evidence/`：`00-meta/`、`01-iec104/`（×10）、`02-modbus/`（×5×2）、`03-related/`（157）、`04-gates/`。原始 JUnit/日志归档 `rq21-7583a26/`。
