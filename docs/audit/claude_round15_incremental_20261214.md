# wind-hub 第十五轮增量独立验收报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `4b1319e0b8f003bfd8219db45634145e95fb0b78`（父 `27b8e452f…`、Tree `a2ba6dc5…` 核验一致；**6 文件 +399/-26** ✓ 仅测试与覆盖台账；生产/设计/门禁/历史证据零改动）
- **重绑定被测 SHA** `00da77c0b77ae37f85f918da0a54005764828b84`（机械修复：E501 断言拆行+format，零语义变更）
- 环境：wind-hub Conda Python 3.12.16；增量口径（未执行 20 轮/3 轮/全量 release/INT/D12/performance/soak）
- 证据：`docs/audit/round15_incremental_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq15-4b1319e/`

## 1. 基础检查

SHA/Tree/父/6 文件 +399/-26 一致；`fast --part backend-static` 首发 ruff-format 红（E501+2 文件）→机械修复后 **7/7 PASS**；两套 TC 台账同会话执行：**3 failed / 44 passed**（见缺陷）；覆盖脚本报 **44 OPEN**。**仅核销第十四轮验证的 COL-TC-03/diagnose-egress** ✓（退项 diff 与建议键一致）；**74 = 30 已核销 + 44 OPEN** ✓（29+1）；新增 nodeid 正式归属完整（tc_nodeid 检查绿）。

## 2. 新缺陷（交回 ChatGPT）

| # | 级别 | 内容 | 复现 |
|---|---|---|---|
| 1 | P2 | **台账代表数超限**：`test_module_tc_ledger` 结构判据“每 TC 1-6 个代表 nodeid”被突破——COL-TC-02=7、CFG-TC-02=7、GW-TC-02=7（本轮新测试登记后达 7 项） | `python -m pytest tests/scripts/ci/test_module_tc_ledger.py -q` → 3 failed（断言 1116 行）；解法：调整登记代表性或裁决上限（**禁自行改台账/门禁**） |

## 3. 六项重点独立实测（新增 80 passed / 6 SKIP=NOT_RUN）

| 项 | 裁决 | 具体依据 / 缺失判据 |
|---|---|---|
| **EM_OPTIMIZER_PFR**（CFG-TC-02/EM-model-matrix） | **可核销** | `test_published_optimizer_and_pfr_match_runtime`（89 行/10 断言，实跑绿）：三优化目标逐一对齐、LP/QP 非法拒（2×ValueError）、混合权重 {RATED:0.6,HEADROOM:0.4}、迭代限制 100、时间预算 0.1s、PFR 偏置 apply(100)=98、变化量 PfrRateLimits(100,90,300,280,1)；发布→运行时接受一致（strategy 对齐）+运行时→发布拒绝一致（2×ValueError）=**双向接受/拒绝一致性**成立 |
| **COLLECTOR_IEC104_RPC**（COL-TC-02/common-rpc-surface） | **可核销** | `test_authorized_interrogation_returns_exact_station_samples`（74 行/9 断言，真实 IEC104 软件从站+正式驱动+DeviceWorker+gRPC，实跑绿）：鉴权拒（PERMISSION_DENIED）、总召 SUCCESS 无缺项、逐点值（frequency/power 50.0/1500.5）、质量 good/LIVE、sample_timestamp+queried_at、`worker.last_samples` 零污染；结合既有 Modbus RPC 面（ListTasks/GetTask/ListPoints/GetPoint/ListDevices/GetDevice/GetPublishingStatus/Diagnose/Watch+对账）=专属 RPC 面完整性成立 |
| **GATEWAY_BATCH_FORWARD**（GW-TC-02/fc15-16-per-point） | **可核销** | `test_fc15_fc16_forward_each_point_independently`（66 行/9 断言，真实回环 Modbus FC15+FC16+正式转发器，实跑绿）：逐点独立事件 [(c0,T),(c1,F),(r0,12),(r1,34)]、逐点状态接受/拒绝分列、**每点仅提交一次**（submit_attempts==1/点）、值映射一致；**受控 Commander 对端不计真实全链**（真实 Commander 链归外部联测） |
| **DG_DIAGNOSE**（DG-TC-04/watch-and-zero-side-effect） | **可核销** | `test_diagnose_preserves_physical_generation`（74 行/8 断言，真实 PhysicalEngine，实跑绿）：正常/故障 overall+stages、未知目标 NOT_FOUND、observed_at、**零副作用**（snapshot()==before ×2：模型输入/积分步/事件/输出计数不变）、引擎身份保持；结合既有 Watch 证据（首帧/变化/Gap/取消）=DG-TC-04 判据成立 |
| **STORAGE_READBACK**（STO-TC-002-01/cold-repin-readback） | **仍缺测试 + 执行仅缺环境** | 源码审查：3001 行三列（p0/p1/p2）`dict(rows)==expected` 对账、重启前后行序、幂等重放（3000 行 burst）已补单版本；**缺失判据：多版本重 pin 实证**（单版本不得顶替）；且该文件 6 用例全部 SKIP（NOT_RUN：/etc/hosts mount --bind 需 root）→执行待合规隔离供给 |
| **STORAGE_RECOVERY_TIMING**（STO-TC-006-01/recovery-time-baseline） | **仅缺环境** | 源码审查：分段计时齐备（shutdown→drain→staged→installed→restart→first_unavailable→verified 时序断言+5 分段时长输出）、复制中断异常类型（install_fault_matrix 断言簇）、注释明示“计划停机至完整读回含测试造数，不能代替非计划故障检测时间”=判据语义保留；**缺失判据：隔离实测**（NOT_RUN root 挂载）；单版本/计划停机口径限制已如实声明不顶替 |

## 4. 总账（被测 SHA 00da77c0b = 4b1319e + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS                # 修复后 7/7
TC_NODEID_LEDGER = FAIL            # nodeid 归属 PASS；代表数超限 3 项=新缺陷 1
CLOSED_30_VERIFIED = PASS          # 仅核销 diagnose-egress；74=30+44
EM_OPTIMIZER_PFR = PASS            # 可核销
COLLECTOR_IEC104_RPC = PASS        # 可核销（真实软件从站；非现场硬件）
GATEWAY_BATCH_FORWARD = PASS       # 可核销（受控 Commander 不计全链）
DG_DIAGNOSE = PASS                 # 可核销（零副作用实证）
STORAGE_READBACK = PARTIAL         # 仍缺测试（多版本重 pin）+执行仅缺环境
STORAGE_RECOVERY_TIMING = BLOCKED  # 仅缺环境（NOT_RUN root；测试已备）
NEW_DEFECTS = 1                    # 台账代表数超限（P2）
COVERAGE_REMAINING = 44_OPEN       # 含本轮 4 项可核销→有效 40
```

## 5. 移交

- P2 台账代表数超限（COL/CFG/GW-TC-02=7>6）：交回调整登记或上限裁决。
- 建议台账退项 4 项（EM/Collector/Gateway/DG）；STORAGE_READBACK 补多版本重 pin 测试；STORAGE_RECOVERY_TIMING 待隔离实测。**合并由 ChatGPT 裁决**。

## 6. 证据索引

`docs/audit/round15_incremental_20261214_evidence/`：`00-meta/`、`01-static/`、`02-ledgers/`（含 3 失败原文）、`03-key-tests/`（80/6 执行明细与断言摘录）。原始 JUnit 归档 `rq15-4b1319e/`。
