# wind-hub DCEMS PFR 最终独立复测与合并准入审查（2026-11-29）

> 范围：Proface 工业输入 + PFR 十机 E2E + AGC/AVC/T05-D 回归 + 合并范围审计。
> 不合并 main；生产/厂商缺陷回 ChatGPT；最终 FULL_SCOPE 裁决由 ChatGPT 作出。

## 1. Git 基线

| 项目 | 值 |
|---|---|
| 分支 | `feat/dcems-gateway-smoke-20261126` |
| 参考目标 HEAD | `09df55ce5bd9a5e50a30805271a591a8d2148cc7` |
| **测试执行起点** | **`09df55ce`**（本地=远端，fetch 后） |
| 本报告提交 | 与证据、租约修复同一次 commit；SHA 以 `git rev-parse HEAD` 为准（报告内不自嵌 SHA，避免 amend 失真） |
| origin/feat 远端 SHA | `09df55ce5bd9a5e50a30805271a591a8d2148cc7`（push 未完成，见 §11） |
| origin/main HEAD | `141ac2b78b83d2fbf49da71147358e7393d165cd` |

## 2. 静态与配置门禁 — **PASS**

| 门禁 | 结果 |
|---|---|
| ruff check / format | PASS |
| mypy src | PASS（483 files） |
| lint-imports | PASS（22 kept） |
| bash -n ×3 脚本 | PASS |
| PFR/config 单元测试 | **32 passed, 1 skipped** |

本轮测试侧修复：未用 `Path` 导入、ruff format、SIM105→contextlib.suppress、e2e 租约重试与 token 解包、OEM 冷启动空 `ems_is_fre_mod` 视为 False。

证据：`dcems_pfr_final_retest_20261129_evidence/static/`、`config/`

## 3. PFR 工业输入专项 — **PASS**

环境：`run/t05-pfr-probe/dcems-t05`，Compose `dcems-t05-pfr-probe`，**AGC 模式且 PFR 禁用**。

| 检查 | 结果 |
|---|---|
| `proface_server`/`proface_addr_set` 加载 | PASS（id=905，fp.emsFreDst，1.4.46001） |
| Modbus TCP 15491 监听 | PASS（jstack `MODBUSTCP-0.0.0.0:15491-tcp` ACCEPT） |
| FC16→FactoryPoints 两次真实跃迁 | **PASS**：531.25 与 623.5 均 `oem_factory_changed=true` |
| PFR 功能使能 | 始终 **false**（seed+运行） |
| 证据 | `pfr_probe/industrial-target-proof.json`、`pytest-proface-verify.txt` |

OEM 侧：`G.controlEvent` → `MemorySet.allObjs["fp"].setData` 路径由发布 JAR 实现；仅元数据 INSERT，未 SQL 直写 `fp_emsFreDst`。

**`PFR_PROFACE_CONFIG=PASS`；`PFR_INDUSTRIAL_INPUT=PASS`。**

## 4. PFR 十机控制专项 — **PASS（外部目标→十机物理响应）**

环境：`run/t05-pfr-live/dcems-t05`，`DCEMS_T05_MODE=pfr`，输入证明路径注入。

| 检查 | 结果 |
|---|---|
| 模式互斥 | bFre=true, AGC=false, AVC=false |
| 预检 `--proface-proof` | `INPUT_CONTRACT_PRESENT` exit 0 |
| Proface 元数据安装 | PASS |
| 目标 950 kW 工业写入 | PASS（emsFreDst=950） |
| 十机 Commander+DG+FC16@41557 | **PASS** |
| 厂站总有功 | **936.31 kW** ∈950±150 |
| 单机 DC↔Gateway 差 | ≤50 kW |
| 模式退出 | **PASS**（finally 置 false，d_fp=`f`） |
| 租约释放 | PASS（52074 主 gRPC，避免与 sink 52075 争用） |

证据：`pfr_live/pytest-pfr-e2e.txt`、`factory-pfr.json`、`pfr-admission.json`

**`PFR_MODE_PROPAGATION=PASS`；`PFR_TEN_TURBINE_E2E=PASS`；`PFR_MODE_EXIT=PASS`。**

## 5. 频率→目标 — **NOT_VERIFIED**

`frequency_to_target_algorithm_verified=false`（证据字段显式记录）。
本轮只证明 **外部 PFR 目标功率 → 十机物理响应**；Hz→kW 生成算法未验证，须单独裁决。

## 6. 完整回归（当前 SHA）

| 门禁 | 结果 | 数据 |
|---|---|---|
| T05_B_AGC_REGRESSION | **PASS** | 总有功 **945.84 kW**，10 cmd |
| T05_B_AVC_REGRESSION | **PASS** | 总无功 **200.0 kvar**，10 cmd，P5=OPEN |
| T05_D_STALE + GATEWAY | **PASS** | reliability 2 passed |
| T05_D_PHYSICAL_FAULT | **PASS** | 1 passed，Generation 恢复 |
| T03/T04_REGRESSION | **NOT_RUN** | 无隔离根；历史报告仅参考 |
| T05_A | **PASS** | capability/config 单测本轮执行 |

证据：`regression/pytest-*.txt`、`factory-*.json`、`resource-cleanup.txt`

## 7. 合并范围审计

```text
python -m tests.third_party.dc_ems.audit_merge_scope → exit 2
BLOCKED_SCOPE_APPROVAL: 87 out-of-scope files need explicit disposition
git merge-tree origin/main HEAD → exit 0（无冲突，tree 5616b09ae5a42f9f7ae5f543dc53ee00e2a10ff5）
```

- main 独有：`141ac2b7` ADS Symbol Export（1 commit）
- 分支相对 main：约 **348+ commits / 556+ files**，audit 统计 total=590、non_dcems=87
- **非 DCEMS 待批准（不删除、不覆盖）**：Storage/Sink/Kafka 模板、Core/CLI、DG、Industrial Gateway 等历史改动
- high_risk 12 项含 `src/sink_service/*`、`src/storage_service/*`、Kafka 模板
- 清单：`merge/merge-scope.json`、`merge/merge-compat.txt`、`merge/audit-merge-scope.txt`

**`MAIN_MERGE_CONFLICT=PASS`（无文本冲突）**
**`MAIN_CHANGE_SCOPE=BLOCKED`（87 个非 DCEMS 文件待 ChatGPT 批准）**

## 8. 第三方不可变 — **PASS**

未修改 `third_party/dc-ems` 源码/JAR/镜像；Proface 仅使用发布 JAR 元数据表；无 patched JAR。

## 9. 最终裁决

| 门禁 | 结果 |
|---|---|
| STATIC_GATES | **PASS** |
| PFR_PROFACE_CONFIG | **PASS** |
| PFR_INDUSTRIAL_INPUT | **PASS** |
| PFR_MODE_PROPAGATION | **PASS** |
| PFR_TEN_TURBINE_E2E | **PASS** |
| PFR_MODE_EXIT | **PASS** |
| FREQUENCY_TO_TARGET | **NOT_VERIFIED** |
| T03_REGRESSION | **NOT_RUN** |
| T04_REGRESSION | **NOT_RUN** |
| T05_B_AGC_REGRESSION | **PASS** |
| T05_B_AVC_REGRESSION | **PASS** |
| T05_D_RECOVERY | **PASS** |
| RESOURCE_CLEANUP | **PASS** |
| VENDOR_IMMUTABILITY | **PASS** |
| MAIN_MERGE_CONFLICT | **PASS** |
| MAIN_CHANGE_SCOPE | **BLOCKED** |
| **FULL_SCOPE_READY_TO_MERGE** | **NO** |

**NO 的原因（任一即否）：**

1. `MAIN_CHANGE_SCOPE=BLOCKED`（87 非 DCEMS 文件待批准）
2. `FREQUENCY_TO_TARGET=NOT_VERIFIED`（Hz→kW 算法未测）
3. T03/T04 本轮 NOT_RUN（历史 PASS 不冒充当前 SHA）

**已通过且可报告的子集：** PFR 外部目标→十机闭环、AGC/AVC 十机、T05-D 恢复、静态门禁。

## 10. 缺陷台账

| ID | 状态 |
|---|---|
| P-5 | OPEN（厂商，AVC 反馈点 `EmsDispatcher.java:286`） |
| P-6 | OPEN（厂商，沿用） |
| 频率→目标算法 | NOT_VERIFIED |
| 非 DCEMS 合并范围 | 待 ChatGPT 批准 |

## 11. 交付与 push

- 报告：`docs/audit/dcems_pfr_final_retest_20261129.md`
- 证据：`docs/audit/dcems_pfr_final_retest_20261129_evidence/`
- push 尝试：`git push origin feat/dcems-gateway-smoke-20261126` → **失败**（`could not read Username for 'https://github.com'`）
- **本地 HEAD**：以 `git rev-parse feat/dcems-gateway-smoke-20261126` 为准（分支 ahead 2：style `638c5eda` + 本报告 commit）
- **远端 origin/feat**：`09df55ce5bd9a5e50a30805271a591a8d2148cc7`
- 请在有凭据终端手动 push；**不执行 main 合并**。

## 12. 给 ChatGPT

1. 核对测试 SHA 与本报告数字（PFR plant 936.31、AGC 945.84、AVC 200.0）。
2. 批准或隔离 `merge-scope.json` 中 87 个非 DCEMS 文件。
3. 频率→目标是否立项单独验收。
4. P-5/P-6 继续第三方跟踪。
5. push 后由你决定是否 merge main。
