# wind-hub 第二十二轮集中收官验收报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `b832c20987448e80f3523ede279d5b863cae8cd1`（父 `ccf0885f9…`、Tree `2bf66e6c…` 核验一致；**5 文件 +429/-200** ✓）
- **重绑定被测 SHA** `24503c8f9dcc233e7c708a560ba2199b3db48601`（机械修复：ruff format 1 文件，零语义变更）
- 环境：wind-hub Conda Python 3.12.16 + 授权隔离 Docker 测试专属容器（`--user root --cap-add SYS_ADMIN --security-opt apparmor=unconfined --network host`，嵌套 `unshare -m --propagation private` 得私有挂载命名空间，**宿主 /etc/hosts 零触碰**）；R5 自建隔离服务栈经 docker.sock 驱动
- 证据：`docs/audit/round22_final_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq22-b832c20/`

## 1. 基础门禁

静态 7/7（机械修复后：ruff/format/mypy/import-linter/双 Seed/结构/收集）；两套 TC 台账同会话 **47 passed**；覆盖脚本 EXIT=1=**5 OPEN**（如实）；**74 = 69 已核销 + 5 OPEN** ✓；**2 项退项精确=CMD-TC-02/real-protocol-write-proof + SINK-TC-03/UR07-E01-E02**（与二十一轮两缺陷修复键一致）；新增 nodeid 收集归属与门禁有效性绿。变更相关测试（CLI Compose+INT 签发）**25 passed**。

## 2. 环境预检（五场景）

| scope | 结果 | 依赖独立性 |
|---|---|---|
| compose | **INPUT_CHECK=PRESENT** | Docker Compose 就绪；**不因缺 containerd 判阻断** ✓ |
| recovery | BLOCKED | 私有挂载命名空间（宿主）+ taosdump |
| p3 | BLOCKED（预检口径） | 挂载命名空间；**未被宽表六项变量阻断** ✓（依赖独立性正确） |
| wide | BLOCKED | WIDE_RESTART/WIDE_CAPACITY |
| system | BLOCKED | 双 manifest/INT evidence 目录 |

**预检-实测差异披露**：挂载命名空间可在**测试专属容器内**（容器私有 ns + 嵌套 unshare）合法建立而不触碰宿主；据此实测 recovery/P3（见 §3）。taosdump 为真实工具缺口。

## 3. Storage 集中实测（容器化执行，全链 673s）

| 用例 | 结果 | 说明 |
|---|---|---|
| test_startup_guard_rejects_incomplete_and_mismatched_roots | **PASS** | 启动守卫 |
| test_old_instance_drain_timeout_never_claims_safety | **PASS** | 排空不虚报安全 |
| test_startup_sigterm_during_native_open_converges | **PASS** | 进程退出收敛 |
| **test_formal_600s_capacity_30x500x10hz** | **PASS（642.99s）** | 正式 600 秒工况实测（见容量核查） |
| test_full_offline_recovery_chain_a_to_e | FAIL（NOT_RUN: taosdump） | 备份/恢复链缺工具 |
| test_install_fault_matrix_never_publishes_partial_history | FAIL（NOT_RUN: taosdump） | 恢复失败/中断矩阵同缺工具 |

**P3 容量独立核查**：30 台×500 点×10Hz×600s 正式工况（非短时替代）；180000 行发送于 600s 内完成断言；目标速率=target_rate 计算式；逐 30s 采样吞吐/位点/积压/资源（60~540 稳态窗覆盖）；确认偏移逐段对账（`confirmed offsets == range(...)`）；ACK 时序 `ack_times[-1] <= 600`；UNKNOWN/Schema 冲突分支在恢复链其余用例；SQL 逐值质量与 RPC 分页交叉读回由 wide 系列同文件断言承载。测试自身审查：无误判（发送完成/ACK 边界双限）、无统计偏差（全量 30×500 计数）、资源随栈回收（fixture 收尾）。**不以短时替代正式工况** ✓。

## 4. CLI 容器验收（compose 面 25 passed）

test_no_recreate_preserves_running_container_identity：A running/B exited/C absent 三态——配置变化、差量启动、容器身份、原环境保持、新环境生效、重复部署、资源清理全断言绿。配套：重复 Service ID 拒/缺失服务 ID 拒/输入漂移拒/Hash 中途变化拒/flock 串行/预检直通。对照 CLI v2_26 TC-02 六子项：活动 Hash 隔离 ✓、非受管/原环境保持 ✓（Compose 级）；**实际业务 READY、Configuration DNS 换址、配置备份恢复、Restore 不自动 Reload 四子项未满足**（需受管部署环境+专属断言；**不将 Redis 容器级证据外推业务全链**）。

## 5. 五项终裁（A1/B0/C1/D3/E0=5）

| 键 | 已满足判据/证据 | 未满足/残余 | 分类 |
|---|---|---|---|
| STO-TC-006-01/backup-restore | 夹具/启动守卫/排空/SIGTERM 绿；私有挂载 ns+隔离卷+Docker+R5 栈已验证可建立 | **taosdump 3.3.6.13 工具**（备份/恢复链在 `_prepare_chain` 即拒） | **D 仅缺外部环境** |
| STO-TC-006-01/recovery-time-baseline | 排空/SIGTERM 分段前置绿 | 分段计时断言在 a_to_e 链内，同缺 taosdump | **D 仅缺外部环境** |
| STO-TC-007-01/p3-workload | **600s 正式工况实测 PASS**（§3 容量核查） | —（无 SLA 推定） | **A 可核销** |
| CLI-TC-02/real-container-lifecycle | Compose 级身份/漂移/Hash/清理绿（25 passed） | 业务 READY/DNS 换址/Restore 隔离/备份恢复四子项=受管部署环境（containerd/systemd）+专属断言 | **D 仅缺外部环境** |
| CLI-TC-06 | 单端点取消/撤权/恢复绿（历史证据） | 网段及工业端口批量检查**未实现**（生产） | **C 仍缺生产实现**（单列，不整体核销） |

## 6. 最终系统资格

INT/D12 双 manifest：**未设**；DCEMS Vendor 许可：**缺**；候选镜像：windhub-rq22-runner:b832c20 已构建（OCI revision 绑定）；独立证据目录可即时新建。→ **REAL_INT=BLOCKED / REAL_D12=BLOCKED**（未重复无效执行）。RELEASE_GATE 本轮未重复（无变更稳定面；上轮 FAIL_BLOCKED_SEMANTICS 结论不变，**不判 PASS**）。

## 7. 总账（被测 SHA 24503c8f9 = b832c20 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
TC_NODEID_LEDGER = PASS
CLOSED_69_VERIFIED = PASS           # 74=69+5；2 退项=二十一轮两缺陷键精确
QUALIFICATION_PREFLIGHT = PARTIAL   # compose PRESENT；recovery/p3/wide/system BLOCKED（预检口径）；
                                    # p3 依赖独立性正确；挂载 ns 经测试专属容器合法建立→recovery/p3 已实测
STORAGE_BACKUP_RESTORE = BLOCKED    # taosdump 工具缺（其余前置已备）
STORAGE_RECOVERY_TIMING = BLOCKED   # 同（分段计时在 a_to_e 链内）
STORAGE_P3_600S = PASS              # 642.99s 正式工况实测
CLI_CONTAINER_LIFECYCLE = PASS_WITH_LIMITATIONS  # Compose 面绿；4 子项待部署环境
CLI_TC06 = C_SINGLE_ENDPOINT_ONLY   # 单列；网段批量生产未实现
REAL_INT = BLOCKED
REAL_D12 = BLOCKED
RELEASE_GATE = NOT_RUN_THIS_ROUND   # 维持上轮结论，不判 PASS
NEW_DEFECTS = 0
COVERAGE_CLOSABLE = 1               # p3-workload
REMAINING_PRODUCTION = 1            # CLI-TC-06
REMAINING_TEST = 0
REMAINING_EXTERNAL = 3              # STO-006×2（taosdump）、CLI-TC-02（部署环境）
READY_FOR_MERGE = NO                # PRODUCTION_READY 未 YES
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

## 8. 移交

- 供给：taosdump 3.3.6.13（与 TDengine 服务端同源 tools 包）为 STO-006 双键唯一缺口；CLI-TC-02 四子项需受管部署环境（containerd/systemd）；CLI-TC-06 网段批量生产实现。
- 建议台账退项 1 项（p3-workload）。**合并由 ChatGPT 裁决**。

## 9. 证据索引

`docs/audit/round22_final_20261214_evidence/`：`00-meta/`、`01-gates/`、`02-preflight/`（五场景）、`03-storage/`（容器化全链 6 用例清单+600s）、`04-cli-compose/`。原始日志归档 `rq22-b832c20/`；P3 JUnit 留存 `.rq22-storage.xml`（仓库根，报告后移除）。
