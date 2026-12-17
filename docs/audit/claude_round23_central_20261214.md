# wind-hub 第 23 轮集中独立验收报告（20261214）

- 分支 `fix/release-qualification-20261212`；**目标 SHA** `ef8b4c109ca0e5b69e7aca75693f9e607ec03d0d`（父 `4ba8f2390…`、Tree `9c21eb9d…` 核验一致；**2 文件 +176/-5** ✓；冻结设计/生产语义/验收判据/历史证据零改动）
- **重绑定被测 SHA** `12b19bd5bb2538475fc06b24029f1e35de7daf19`（机械修复：I001 导入序，零语义变更）
- 环境：wind-hub Conda Python 3.12.16 + 授权隔离 Docker 测试专属容器（挂载 ns/R5 栈/host 网络）；taosdump 经官方 TDengine 3.3.6.13 镜像**测试侧合规供给**（未装宿主、未提权）
- 证据：`docs/audit/round23_central_20261214_evidence/`；原始目录 `/home/luosh/wind-hub-evidence/rq23-ef8b4c1/`

## 1. 静态与台账

静态 7/7（I001 修复后）；两套 TC 台账同会话 **47 passed**；覆盖脚本 EXIT=1=**4 OPEN**（如实）；**74 = 70 CLOSED + 4 OPEN** ✓；**第 22 轮 P3 仅退项一次**（STO-TC-007-01/p3-workload 单键）；**正式 600 秒 nodeid 已登记且真实可收集**（collect 7 项含 `test_formal_600s_capacity_30x500x10hz`）；**新增 CLI 跨模块用例已登记**（tc_nodeid 绿）；无其他台账漂移（剩余 4 键⊆上轮 4 键、无新增）。

## 2. CLI-TC-02 重点验收（冻结 v2_26 §10.1/§10.2.2）

`tests/cross_module/test_cli_configuration_lifecycle.py::test_restore_preserves_active_hash_until_reload` + CLI/部署/SQLite 传输回归 **115 passed**。12 判据逐项：

| # | 判据 | 断言/结果 |
|---|---|---|
| 1 | 真实 ConfigurationRpcService + 合法 SQLite 副本 | ✓（RUNTIME_READY 状态+真实 RPC；副本经 rehearse/备份产出） |
| 2 | 两实例真实不同 Hash | ✓ `old != current`（changed.rowcount=1 生效） |
| 3 | 名称失效拒绝不回退硬编码 | ✓ exit≠0+"configuration name unavailable"+`attempts == [_NAME]`（单次解析零回退） |
| 4 | 名称恢复换址读新配置 | ✓ 换址后读取新 Hash |
| 5 | 导出 SHA256+完整性 | ✓ `sha256(backup)==exported`、`integrity_check=ok` |
| 6 | 坏库恢复失败原配置保持 | ✓ 拒绝退出+Hash 未变 |
| 7 | 合法恢复后 Hash 恢复 | ✓ `restore --yes`→Hash==old |
| 8 | 业务端 GetConfig 保持原活动 Hash | ✓（契约替身观察窗） |
| 9 | Restore 未触发 Reload | ✓ `target.reloads == calls` 不变 |
| 10 | 显式 Reload 后一致 | ✓ `RELOAD_APPLIED`+Hash==old |
| 11 | 身份/授权/资源释放/隔离 | ✓（token-env 隔离、会话收尾） |
| 12 | 替身自证/假阳性审查 | 业务端=**冻结契约替身**（§10.1 模块独立验收允许）；无假阳性路径；异常分支（坏库/名称失效/拒绝）全覆盖 |

**三级边界裁决**（§10.2.2）：
- **模块独立验收 = 可核销**（真实当前模块+适配器，契约替身业务端合规，正常/异常/恢复全覆盖）。
- **真实联合扩展 = 未完成**（需真实目标业务 Service READY；Compose 环境在位、候选镜像可起业务服务——**containerd/systemd 非必要**，此前判定更正；缺的是联合用例执行/编码）。
- **真实部署环境验收** = 同上待联测。**业务替身 READY 未计真实业务 READY** ✓。

## 3. Storage 恢复链（taosdump 合规供给后全绿）

**STORAGE_TOOLCHAIN = PASS**：`tdengine/tdengine:3.3.6.13` 镜像内官方 **taosdump 3.3.6.13**（版本精确兼容），解引用抽取二进制+libtaos/libtaosws 至测试工具目录（仅测试侧，宿主未装、未提权）；`taosdump --version` 实证可用。

容器化执行（私有挂载 ns/独立身份归档卷/独立空白恢复实例/Docker/R5 栈）：
- `test_full_offline_recovery_chain_a_to_e` + `test_instance_ledger_backup` **13 passed**（备份/恢复/安装/启动/重放、SQLite 元数据与身份完整性、故障隔离、资源清理、分段时间/不可用时间/完整读回）。
- `test_install_fault_matrix_never_publishes_partial_history` **1 passed**（33.3s，非计划故障/中断矩阵、不发布部分历史）。
- **计划停机分段计时（a_to_e 内）与非计划故障检测（fault matrix）分开裁定：双绿**。

→ **STORAGE_BACKUP_RESTORE = PASS（可核销）**；**STORAGE_RECOVERY_TIMING = PASS（可核销）**。

## 4. P3 历史证据

`formal_600s_capacity.json` **未留存**：第 22 轮容器化执行写入 pytest `tmp_path`（容器内 /tmp，随容器销毁）；JUnit/执行日志留存（`.rq22-storage.xml` 已归档 round22 证据）。**如实记录，不重构历史数据**。下轮如需原始采样，执行时挂载持久 tmp 即可。

## 5. 系统验收准备（只读核对）

| 分类 | 条件 |
|---|---|
| 已具备 | Docker/Compose、R5 栈、私有挂载 ns（测试容器）、隔离卷、taosdump（本轮供给）、TDengine/Kafka/NATS/Redis 镜像 |
| 可在当前授权环境自动供给 | 当前 SHA 候选镜像（构建中，OCI revision 绑定本轮 SHA）、fresh 证据目录 |
| 确需用户/外部提供 | **WIND_HUB_INT_MANIFEST / WIND_HUB_D12_MANIFEST**（本轮 SHA 签发）、**DCEMS Vendor 许可**、TDengine 容量实例授权（WIDE_*，仅容量复测用） |
| 尚缺实现/测试代码 | 真实联合扩展用例（CLI-TC-02 联测）、CLI-TC-06 网段批量（生产） |

## 6. 总账（被测 SHA 12b19bd5b = ef8b4c1 + 机械修复）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
TC_NODEID_LEDGER = PASS
CLOSED_70_VERIFIED = PASS           # 74=70+4；P3 仅退一次
CLI_CONFIGURATION_LIFECYCLE = PASS  # 115 绿；12 判据全断言
CLI_TC02_MODULE = PASS              # 模块独立验收可核销（契约替身合规）
CLI_TC02_REAL_DEPLOYMENT = PARTIAL  # 联合扩展=Compose+真实业务 Service（containerd 非必要）；
                                    # 联测用例/执行缺
STORAGE_TOOLCHAIN = PASS            # taosdump 3.3.6.13 合规供给实证
STORAGE_BACKUP_RESTORE = PASS       # 可核销（13+1 绿）
STORAGE_RECOVERY_TIMING = PASS      # 可核销（计划/非计划分开裁定双绿）
P3_RAW_EVIDENCE = NOT_PERSISTED     # 容器 tmp_path 未持久化；不重构
REAL_INT = BLOCKED
REAL_D12 = BLOCKED
RELEASE_GATE = NOT_RUN_THIS_ROUND   # 维持既有结论
NEW_PRODUCTION_DEFECTS = 0
NEW_TEST_DEFECTS = 0
COVERAGE_CLOSABLE = 2               # STO-006×2
REMAINING_OPEN = 2                  # CLI-TC-02（联合部分）+ CLI-TC-06
READY_FOR_MERGE = NO
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

## 7. 移交

- CLI-TC-02 真实联合扩展用例（真实业务 Service READY 联测）；CLI-TC-06 网段批量生产实现；P3 原始采样持久化改进（挂载 tmp）。**合并由 ChatGPT 裁决**。

## 8. 证据索引

`docs/audit/round23_central_20261214_evidence/`：`00-meta/`、`01-gates/`、`02-cli-lifecycle/`（115 绿+12 判据）、`03-storage/`（taosdump 供给+13+1 绿）、`04-p3/`（未留存声明）、`05-system/`。原始 JUnit/日志归档 `rq23-ef8b4c1/`。
