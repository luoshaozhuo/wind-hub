# wind-hub 第二十轮集中增量独立验收报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `4a81fd794890f79c9793341fb2d874346092fe0e`（父 `4e034a358…`、Tree `a9ae8884…` 核验一致；**10 文件 +975/-37** ✓ 仅测试/夹具/覆盖台账；生产/设计/门禁/种子零改动）
- **重绑定被测 SHA** `d7af214db8b707694c63d14e2989658aa7f62925`（机械修复：E501 拆行+format，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；授权隔离 Docker/回环软件对端/测试专属进程；未越权供给、未操作非测试专属进程容器
- 证据：`docs/audit/round20_incremental_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq20-4a81fd7/`

## 1. 基础门禁

环境/锁 ✓；`git diff --check` ✓；backend-static 7/7（机械修复后）；两套 TC 台账同会话 **47 passed**；覆盖脚本 EXIT=1=**13 OPEN**（OPEN 语义如实）；**74 = 61 已核销 + 13 OPEN** ✓；**7 项退项=第十九轮 7 可核销键逐键一致**（无误删/替换/拆并）；新增 nodeid 真实收集+归属检查绿（EM-TC-04 正式代表用例与文件矩阵登记正确）。变更全集去重执行：**35 passed / 2 failed**（首发）。

## 2. 新缺陷（各 4/4 一致复现，交回 ChatGPT）

| # | 用例 | 失败 | 判定 |
|---|---|---|---|
| 1 | test_protocol_process::test_native_write_order_and_request_replay[iec104] | `CommandResult.state == FAILED`（期望 SUCCEEDED） | **生产缺陷/夹具**：IEC104 软件对端写证明腿失败（Modbus/ADS 腿绿）——正式驱动+QueuedExecutor→IEC104 写入链待修 |
| 2 | test_modbus_output::test_rebuild_unknown_image_after_output_restart | 期望 `settled==(0,)` 逐点拒绝，实得空 settled+整批错误“Modbus conflicting identity for sample time” | **语义待裁**：生产整批拒收形态 vs 判据逐点拒绝（`settled=(0,)`）——需裁决后修一侧 |

## 3. 八项重点实测（变更全集 35 绿面）

1. **COL-TC-04/sigterm-drain**：collector 两个 SIGTERM 用例绿（独立进程 spawn/真实 Modbus 读/在途 I/O/NATS 待发批/排空/独立订阅读回/零额外发布/零工业写/资源释放）→ **可核销**。
2. **CMD-TC-01/sigterm-native-io**：阻塞 Modbus 写期间 SIGTERM、退出顺序、SQLite 持久化、重启不重复写绿 → **可核销**。
3. **CMD-TC-02/real-protocol-write-proof**：test_protocol_process 三协议参数化——**[modbus][ads] 绿、[iec104] 缺陷 1**（写次数/顺序/命令身份/重放零新增写/读回/释放判据在册；**ADS 软件资格与 TwinCAT 实机分列**）→ **仍缺生产实现/缺陷**。
4. **CMD-TC-02/writer-exclusion**：同库并发持有拒绝+退出后接管+原命令身份继承+零新增写绿 → **可核销**（**范围披露**：同库文件锁≠全部部署场景独占，冻结单写者范围内的库级独占已证）。
5. **CMD-TC-01/late-write**：test_late_command_process（迟到写强杀不可重放+kill_before_physical_step）+kill_during_gateway 全绿——独立 Gateway/DG/Commander 进程、正式 SimulationSession、DG 物理步、PENDING→UNKNOWN、未收敛禁新命令、APPLIED→io_settled、原命令保持 UNKNOWN 不改判、零重复提交、零残留 → **可核销**（**F-08 软件资格**口径：受控目录/输出端口/测试替身已披露，**不冒充现场 INT**）。
6. **GW-TC-02/protocol-to-commander-chain**：Modbus 客户端→Gateway→Forwarder→CommanderRpc→QueuedExecutor→独立软件对端全链：受理/终态/配置身份/命令 ID/单次写/读回/查询零重发绿 → **可核销**。
7. **DG-TC-01/ack-not-consumption**：独立 G1 进程+GatewayWriter+租约+连续源序列+ACK 与 Modbus 客户端顺序读回分别记录绿 → **可核销**（**下游范围**：证明至独立 Modbus 读回面，不含更下游消费）。
8. **SINK-TC-03/UR07-E01-E02**：A. Kafka 真实确认丢失（native_unknown/跨生产者重投/位点/物理行幂等，允许 Broker 重复≠下游幂等区分）绿；B. Redis Lua CAS 后丢确认（重建/幂等/键值保持/冲突拒）绿；C. **Modbus 镜像重建=缺陷 2** → **仍缺生产实现/缺陷**（非 DLQ 未知交付恢复 2/3 腿满足）。

## 4. 剩余四项环境预检（仅检查未越权）

| 项 | 当前真实缺失 | 现有 Docker 隔离环境可解决？ | 必须额外授权？ | 最小供给 |
|---|---|---|---|---|
| taosdump+隔离卷 | **taosdump/taos 工具缺失**；/tmp 与 ~/wind-hub-testdata 分离卷在位 | 隔离卷已备；工具需安装包 | 安装授权（工具分发） | taosdump 安装包（可与 TDengine 3.3.6.13 镜像工具链共用） |
| 备份恢复挂载 | **root 挂载权限**（uid 1000，bind mount 拒绝） | 否 | **需 root/特权容器** | 特权测试容器或 sysctl/挂载授权 |
| TDengine 容量实例 | **六项 WIND_HUB_TEST_TDENGINE_* 全缺** | 镜像在库（tdengine 3.3.6.13）可自建专用空实例 | **容量/重启测试指向需授权的独占实例**（禁共享/生产） | 独占 TDengine 测试实例+六项环境 |
| CLI 受管容器生命周期 | **containerd 缺**（systemctl 在） | 部分（Docker 可替测部分生命周期） | **受管部署环境**（containerd/systemd 上下文） | 部署环境授权 |

INT/D12/双 manifest/DCEMS 许可/性能长稳前置缺项复查：双 manifest 未设、INT evidence 目录无、DCEMS Vendor 许可缺（历史结论维持）——**未重复执行已知无供给测试**。

## 5. 13 项终裁（五类合计=13）

| # | 键 | nodeid/执行 | 残余 | 分类 |
|---|---|---|---|---|
| 1 | COL-TC-04/sigterm-drain | collector SIGTERM×2 绿（×3 复测） | — | **A 可核销** |
| 2 | CMD-TC-01/late-write | test_late_command_process 绿 | F-08 现场 INT 不在软件资格内（已披露） | **A 可核销** |
| 3 | CMD-TC-01/sigterm-native-io | protocol_process SIGTERM 绿 | — | **A 可核销** |
| 4 | CMD-TC-02/real-protocol-write-proof | [modbus][ads] 绿 / **[iec104] FAIL×4** | IEC104 写证明腿（缺陷 1） | **C 仍缺生产实现/缺陷** |
| 5 | CMD-TC-02/writer-exclusion | 并发持有拒/接管/身份继承绿 | 独占范围=库级（已披露） | **A 可核销** |
| 6 | SINK-TC-03/UR07-E01-E02 | Kafka/Redis 绿 / **Modbus FAIL×4** | Modbus 拒收语义待裁（缺陷 2） | **C 仍缺生产实现/缺陷** |
| 7 | STO-TC-006-01/backup-restore | 用例在册 | taosdump/隔离卷/root | **D 仅缺外部环境** |
| 8 | STO-TC-006-01/recovery-time-baseline | 断言在册 | root 挂载实测 | **D 仅缺外部环境** |
| 9 | STO-TC-007-01/p3-workload | 用例在册 | TDengine 容量实例授权 | **D 仅缺外部环境** |
| 10 | GW-TC-02/protocol-to-commander-chain | 全链绿 | — | **A 可核销** |
| 11 | DG-TC-01/ack-not-consumption | G1+读回绿 | 下游范围=Modbus 读回面（已披露） | **A 可核销** |
| 12 | CLI-TC-02/real-container-lifecycle | — | 部署环境 | **D 仅缺外部环境** |
| 13 | CLI-TC-06 | 单端点绿 | 网段批量未实现（生产） | **C 仍缺生产实现**（单列） |

**A 6 / B 0 / C 3 / D 4 / E 0 = 13**。

## 6. 总账（被测 SHA d7af214db = 4a81fd7 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
TC_NODEID_LEDGER = PASS             # 47 绿；覆盖脚本 EXIT=1=13 OPEN
CLOSED_61_VERIFIED = PASS           # 74=61+13；7 退项=十九轮 7 键精确
COLLECTOR_SIGTERM_DRAIN = PASS      # 可核销
COMMANDER_SIGTERM_NATIVE_IO = PASS  # 可核销
MODBUS_WRITE_PROOF = PASS           # 可核销
ADS_WRITE_PROOF = PASS              # 可核销（软件资格；TwinCAT 实机分列）
IEC104_WRITE_PROOF = FAIL           # 缺陷 1：写证明腿 FAILED×4
WRITER_EXCLUSION = PASS             # 可核销（库级独占范围披露）
F08_LATE_WRITE = PASS               # 可核销（软件资格口径，不冒充现场 INT）
GATEWAY_COMMANDER_CHAIN = PASS      # 可核销
DG_DOWNSTREAM_OBSERVATION = PASS    # 可核销（下游=Modbus 读回面）
KAFKA_UNKNOWN_RECOVERY = PASS
REDIS_UNKNOWN_RECOVERY = PASS
MODBUS_IMAGE_RECOVERY = FAIL        # 缺陷 2：拒收语义待裁
SINK_UNKNOWN_DELIVERY = PARTIAL     # 非 DLQ 三腿 2/3 满足
NEW_DEFECTS = 2
COVERAGE_CLOSABLE = 6               # 建议退项
REMAINING_PRODUCTION_IMPLEMENTATION = 3  # 缺陷 1/2 + CLI-TC-06
REMAINING_TEST_IMPLEMENTATION = 0
REMAINING_EXTERNAL = 4              # taosdump/root 挂载/TDengine 容量实例/部署环境
FINAL_E2E_PREREQUISITES = BLOCKED   # 双 manifest/DCEMS 许可/INT evidence 缺
READY_FOR_MERGE = NO                # 2 缺陷未修
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

## 7. 移交

- 缺陷 1：IEC104 写证明腿（正式驱动→软件对端链）；缺陷 2：Modbus 冲突身份拒收形态语义裁决（生产整批 vs 判据逐点）。
- CLI-TC-06 网段批量生产实现（单列）。
- 建议退项 6 项；外部 4 项按 §4 最小清单供给后重测。**合并由 ChatGPT 裁决（缺陷未修前不建议）**。

## 8. 证据索引

`docs/audit/round20_incremental_20261214_evidence/`：`00-meta/`、`01-gates/`、`02-changed-all/`、`03-risk-three/`（×3 一致记录）、`04-env-precheck/`。原始 JUnit/日志归档 `rq20-4a81fd7/`。
