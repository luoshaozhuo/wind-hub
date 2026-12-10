# wind-hub 集中独立复测与阻断裁决报告

- 执行：Claude（独立复测、阻断裁决、机械性格式修复、证据归档；生产语义缺陷移交）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 交付 HEAD（复测基线）：`407c7ab60aaaf55b5fb1e487ee9be0ce549fdd40`（fetch 后与远端一致，工作区起始干净）
- 证据归档：`docs/audit/central_retest_20261210_evidence/`（三阶段日志 + B2 独立验证脚本 `verify_seed_chain.py`，可复跑）

```ini
FROZEN_DESIGN_UNCHANGED = YES
STATIC_CHECK = PASS
TEST_COLLECTION = PASS
MODULE_REGRESSION = PASS
DEPLOYMENT_REGRESSION = PASS
B2_SEED_SCHEMA = PASS
B2_RELEASE_PACKAGING = PASS
A1_A2_A3 = PASS
INT_002 = PASS
INT_001_003_004_11 = BLOCKED
CROSS_HOST_OWNER_FENCING = FAIL
SYSTEM_P0_CLOSED = NO
READY_FOR_FULL_E2E = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. **全绿面**：七项静态门禁 RC=0（含 deploy/scripts 新范围；mypy 0/394）、2845 项全量记账闭合
   （2633 PASS / 118 SKIP / 1 XFAIL / 93 BLOCKED / 0 FAIL）、12 模块串行回归全绿、
   A1/A2/A3 专项 31 绿、B2 发行 Seed 链十项独立证据全 PASS、INT-002 真实 PASS。
2. **B2 关闭**（上轮 UNRELATED 债转绿）：1.0.0→2.1.0 私有暂存迁移、49 表/22 View/
   56 Trigger 保真、双 align 归一化/点表验证、integrity/FK 干净、三类拒绝与失败不发布
   全部实证；发行源与 DCEMS Vendor JSON 哈希前后不变。**B1 OEM 漂移同步关闭**
   （contracts 257 全绿）。
3. **P0 围栏独立裁决 = FAIL**（§5）：空组非物理围栏有反例实证；无 Kafka 集群身份校验；
   Sink 本地 owner 记录/Gateway 进程内租约均非跨主机所有权权威；旧 Owner 的
   TDengine/Kafka 物理写入不会被拒绝；激活前无可验证围栏证据。
4. **真实 INT/E2E 仍环境阻断**：INT-001/003/004/11 共 46 项、e2e 47 项 fixture 级
   fail-closed（无 WIND_HUB_INT/D12_MANIFEST、无隔离 Compose 栈、无 Vendor 许可），
   零 Mock 替代，保留正式分母。
5. 本轮机械性修复仅 7 处（I001×2/SIM117×2/E501×3 + 6 文件格式化），业务逻辑与
   测试判据零改动。

---

## 1. Git HEAD 与工作区状态

- `git fetch` 后 `HEAD == origin == 407c7ab60`；起始 `git status` 干净。
- 交付内容（`580df7569..407c7ab60`，4 提交 7 文件）：A2 顺序修复、pb2/protobuf 类型
  与 RPC 别名清理（上轮移交 #2-#5）、N802 修法（test-local stub 名绑定）、
  B2 发行 Seed 2.1 迁移与安全拒绝。
- 本报告随附整改：7 处机械格式修复（6 文件），已验证语义等价（断言/判据零改动）。
- **冻结面**：`git diff -- docs/design/ third_party/ deploy/windhub_configuration.sqlite3`
  = 0 行；`deploy/windhub_configuration.sqlite3` SHA256 与 `third_party/dc-ems/app/server/data.json`
  SHA256 全程前后一致（§3）。

## 2. 第一阶段：静态检查（每条命令与退出码）

| 命令 | RC | 结果 |
|---|---|---|
| `ruff check src tests deploy scripts` | 0 | 交付基线 7 项机械问题（I001×2/SIM117×2/E501×3）修复后 All checks passed |
| `ruff format --check src tests deploy scripts` | 0 | 797 files already formatted |
| `mypy src` | 0 | Success: no issues found in 394 source files |
| `lint-imports` | 0 | 23 kept / 0 broken |
| `python -m compileall -q src tests deploy scripts` | 0 | PASS |
| `python scripts/check_test_structure.py` | 0 | PASS（282 test files） |
| `python scripts/generate_rpc.py --check` | 0 | PASS，contracts/ 零 diff，无副作用 |

机械修复明细（均语义等价；未用 noqa/ignore/unsafe-fixes/规则放宽）：
`deploy/build_release.py` 与 `src/deployment/service.py` 导入排序（--fix 安全修复）、
`scripts/deployment/align_{standard,dcems}_seed.py` 嵌套 with 合并（SIM117）、
`tests/cli/deployment/test_current_cli_contract.py` monkeypatch 调用换行（E501×3）、
6 文件 ruff format 归一。

## 3. 第二阶段：B2 发行 Seed 独立验证（十项逐一实证）

执行：`tests/scripts/deployment`（16 passed）、
`tests/configuration_service/resources/test_b8_ownership_and_restore_safety.py`（8 passed）、
独立脚本 `verify_seed_chain.py`（临时目录内调用正式 `deploy/build_release.py._prepare_release_seed`
与 `scripts.deployment.align_*`，**未对发行源使用 `--apply`**，全程只读源）。

| # | 验证项 | 证据 | 结论 |
|---|---|---|---|
| 1 | 原始 Seed 为合法 1.0.0 基线 | `meta_db_version=[('1.0.0',)]`；库内 CHECK 约束 `version='1.0.0'` 拒绝篡改 | PASS |
| 2 | 发行暂存成功迁移 2.1.0 | `_prepare_release_seed` OK；暂存 `meta_db_version=[('2.1.0',)]` | PASS |
| 3 | 49 表/22 View/Trigger 保真 | 暂存 **49 tables / 22 views / 56 triggers**；新增 5 张 `serv_energy_manager*` 表+5 View，删 1 张 `meta_config_revision`（契约清除）；**trigger_missing=[]** | PASS |
| 4 | 标准 Service ID 归一化 | `align_standard_seed --verify` rc=0 | PASS |
| 5 | DCEMS 固定点表、G1 测量/控制映射 | `align_dcems_seed --verify` rc=0（按 `third_party/dc-ems/app/server/data.json` 单一权威解析） | PASS |
| 6 | integrity/FK | `PRAGMA integrity_check='ok'`、`foreign_key_check` 0 行 | PASS |
| 7 | 发行源 SHA256 不变 | 前后均 `363156224ca99c15c5d7114c28ea711887ac82fa8f05c2e4700cc84fbdba8eb0` | PASS |
| 8 | 三类安全拒绝 | 不支持 Schema（`[('0.0.1',)]`→ValueError）、目标已存在（sentinel 保留、FileExistsError）、非法镜像引用（正则前置拒绝，未触 docker） | PASS |
| 9 | 失败不发布部分目录 | 有效格式但不存在的 digest → docker inspect CalledProcessError；`dest_exists=False`、`.windhub-release-*` 暂存零残留（tempdir+`os.replace` 原子发布） | PASS |
| 10 | 不修改第三方 DCEMS 文件 | DCEMS JSON SHA256 前后均 `45622fbd55da53e11085e7331e8ea70b5bc7f1eb3846be0f50b5fd6935e7c7b4` | PASS |

日志：`central_retest_20261210_evidence/phase2_b2_evidence.log`（逐行 EVIDENCE）。

## 4. 第三阶段：集中模块回归（串行，12 模块全 RC=0）

| 模块 | passed | skip/xfail | 备注 |
|---|---|---|---|
| core | 542 | — | 含 A1 RPC 架构边界 |
| contracts | 257 | — | **B1 OEM 漂移转绿**（8e25f7db6 后 9191dd5ff 修复映射） |
| configuration_service | 74 | 1 xfail | |
| collector | 131 | — | |
| commander | 211 | — | |
| industrial_gateway | 139 | — | 变量租约（进程内）语义绿 |
| data_generator | 206 | — | |
| energy_manager | 121 | 1 skip | **类型修复功能等价性由全量功能测试背书**（另经 5 提交 diff 审查：注解/cast/恒真收窄断言，可达行为不变） |
| cli | 56 | — | **A2 顺序契约转绿**（validate_service_selection 先于 settings 构造，operate_service 保留纵深防御） |
| sink_service | 274 | 1 skip | **真实 NATS/Redis 自供给 Fixture 转绿**（real_link + db_index 落 DB3/DB0 无键实证） |
| storage_service | 386 | 116 skip | 真实恢复/启停链绿（skip 为 hardware/root 环境门控） |
| scripts | 228 | — | **A3 门禁 + Manifest/OCI 负路径绿** |

合计 2625 passed / 118 skipped / 1 xfailed；批内 **0 FAILED / 0 ERROR**。
专项点名（均绿）：Deployment TOCTOU（预检输入漂移/Hash 复查）、flock 串行、
Manifest 签发拒收四类、OCI 候选构建源绑定/脏树拒收、Storage 恢复准入负例矩阵。

**A1/A2/A3 专项定向**（独立执行）：`test_test_structure.py`（17，含 14 缺入口反向参数）+
`test_rpc_boundary.py`（4）+ `test_service_compose_rejects_nonbusiness_and_unsafe_actions`（10）
= **31 passed**。

全量收集：**2845**（上轮 2821，+24 为交付新增测试）。全局记账：
**2633 PASS / 118 SKIP / 1 XFAIL / 93 BLOCKED / 0 FAIL = 2845**（含 §6 的 52 cross_module 与 49 e2e）。

## 5. 第四阶段：系统级 P0 独立裁决（围栏能力逐项）

| 能力 | 现状与证据 | 裁决 |
|---|---|---|
| Kafka 不同 Bootstrap 子集指向同一 Cluster ID | 全仓无任何 `cluster.id`/集群身份校验（代码与测试检索为空）；`require_empty_kafka_group(bootstrap, group)` 仅经单一 bootstrap 字符串判定组空，互不重叠子集指向同一物理集群时无从判别 | **能力缺失**（即登记 P0"互不重叠 Bootstrap 子集同集群静态不可证"） |
| 跨主机同一 Service ID 并发启动 | Sink 所有权=本地 JSON owner 记录（pid/start 自证，单机可信）；Gateway 变量租约为进程内 `TargetLease`（monotonic+token，作用域=单 Gateway）；无共同所有权权威 | **FAIL** |
| 旧 Owner 失联/网络分区及恢复 | 恢复编排与历史比对链存在（stage-b 验收在案），但分区期间无围栏推进；旧 Owner 重入无拒绝机制 | **OPEN** |
| 旧 Owner 的 Kafka/TDengine 物理写入是否被实际拒绝 | **反例实证**：`test_empty_group_is_not_a_tdengine_writer_fence`——空组准入通过后旧进程 INSERT TDengine 真实成功（断言"写入必须真实成功，证明围栏不存在"）；Kafka 侧无 producer epoch/fencing、无 ACL 围栏 | **未被拒绝** |
| 新 Owner 激活前可验证围栏证据 | 激活准入仅提供历史比对+空组+留存 offset；均为间接状态，不构成物理围栏证据 | **无** |

**结论**：`CROSS_HOST_OWNER_FENCING = FAIL`、`SYSTEM_P0_CLOSED = NO`。
判 FAIL/BLOCKED 而非 PASS 的依据：任务明令不得以 Mock、配置文件检查、进程存活、
空 Consumer Group 或单机锁宣称 P0 关闭；上述反例与检索证据直接否证物理围栏存在。

**P0 关闭所需的设计与基础设施能力**（移交设计权威/ChatGPT）：
1. **共同所有权权威**：跨主机租约/选主服务（或等价 fencing token 签发者），Service ID
   激活必须持可验证令牌；
2. **物理写入围栏**：Kafka producer transactional.id/epoch 或 ACL 级拒绝；TDengine 写入
   经受信代理/ACL 拒绝旧 Owner 凭据（或等价 epoch 列约束）；
3. **集群身份绑定**：部署期校验全部 bootstrap 子集的 `cluster.id` 一致并入配置契约，
   消除"子集同集群不可判"面；
4. **激活前围栏证据协议**：新 Owner 激活前须出示（2）的拒绝实测或权威签发的 fence 证明，
   准入据此放行；
5. 既有残余随附：启动期 SIGTERM 悬挂（taosws connect 超时面+线程汇合）此前登记未变。

## 6. 第五阶段：真实 INT/E2E（严格阻断记账，零 Mock）

| 段 | nodeid 数 | 结果 | 阻断原因 |
|---|---|---|---|
| INT-002（Configuration→业务显式 Reload） | 2（+4 反例） | **PASS**（显式重跑 6/6：真实 Seed 私有副本+ConfigurationRpcService+get_runtime_config+collector_plan+RuntimeReloadManager） | — |
| INT-001/003（含 E/R） | 17 | BLOCKED | fixture 级 `BLOCKED: WIND_HUB_INT_MANIFEST is required` |
| INT-004 | 3 | BLOCKED | 同上 + DCEMS Vendor 镜像/许可不可得（绝对阻断） |
| INT-11 | 27 | BLOCKED | 同上 |
| e2e 三出口/EM-DCEMS 控制闭环 | 47 | BLOCKED | fixture 级 `BLOCKED: WIND_HUB_D12_MANIFEST is required`；无真实 Compose 栈/OCI 镜像 |
| e2e 自含 reload 生命周期 | 2 | PASS | 无外部依赖 |

**真实服务资源清理证据**：`docker ps -a` 在全部执行后为**空**（sink 自供给 Fixture
容器 `wind-hub-test-nats-*` 等经 `--rm` 自清；本轮另无长驻容器）。执行前后
`deploy/windhub_configuration.sqlite3` 与 DCEMS JSON 哈希一致（§3 表 #7/#10）。

## 7. 剩余问题台账（优先级/位置/归属）

| # | 优先级 | 问题 | 位置 | 归属 |
|---|---|---|---|---|
| 1 | P0 | 跨主机所有权围栏五能力缺失（§5） | `src/storage_service/infrastructure/instance_recovery_admission.py`、`src/sink_service/infrastructure/worker_process.py`、`src/industrial_gateway/application/variable_leases.py` 及部署配置面 | 设计权威+ChatGPT（需设计与基础设施，非机械可修） |
| 2 | P1 | INT-001/003/004/11 真实执行环境缺失（manifest/堆栈/OCI/Vendor 许可） | 环境与运维面（工具链已在案：build_candidate/attest_manifest/E2E_SUPPLY.txt） | 运维/授权方 |
| 3 | P1 | e2e 47 项 D12 环境阻断 | 环境面 | 运维/授权方 |
| 4 | P2 | 启动期 SIGTERM 悬挂残余（历史登记，本轮未覆盖验证） | taosws connect 超时面/线程汇合 | ChatGPT |
| 5 | P3 | 116 skipped（storage hardware/root 等环境门控）保留分母 | tests/storage_service | 环境具备时执行 |

上轮移交项核销：#2 RPC 别名、#3 protobuf Descriptor、#4 mapping 重名、#5 dict.get
overload、N802 gRPC 方法名——**五项全部关闭**（8e25f7db6/a27f6f4c2，语义等价已审）；
B1 OEM 漂移、B2 Seed Schema——**关闭**。本轮静态零新增债。

## 8. 结论

```ini
FROZEN_DESIGN_UNCHANGED = YES
STATIC_CHECK = PASS
TEST_COLLECTION = PASS
MODULE_REGRESSION = PASS
DEPLOYMENT_REGRESSION = PASS
B2_SEED_SCHEMA = PASS
B2_RELEASE_PACKAGING = PASS
A1_A2_A3 = PASS
INT_002 = PASS
INT_001_003_004_11 = BLOCKED
CROSS_HOST_OWNER_FENCING = FAIL
SYSTEM_P0_CLOSED = NO
READY_FOR_FULL_E2E = NO
PRODUCTION_READY = NO
```

不以收集成功、Kafka ACK 或协议 ACK 冒充端到端成功；BLOCKED 项保留正式分母；
P0 围栏缺口以反例与检索证据裁决 FAIL，不以任何间接检查宣称关闭。
生产语义缺陷（P0 围栏设计缺口、SIGTERM 残余）移交 ChatGPT/设计权威，本报告到此停止。
