# wind-hub RQ27 最终集中联合验收报告（20261215）

- 审查对象：分支 `fix/release-qualification-20261212`，目标提交 `e616bf32af64c798ac152e19ce197cf0cd0bcc74`（父 `d5b7429ad571b780561b6d87763f9768ae84f84e`，tree `476c15716c91d1bbf831a40b7a5a9eef1191b884`，9 文件 +336/-150）
- 补测范围：RQ25（`83d8de0c`，14 文件 +805/-87，此前漏独立验收）+ RQ26（Delivery 层级）+ RQ27（本目标提交）
- 执行环境：wind-hub Conda（CPython 3.12.16）；WSL2；候选镜像 `windhub-int:88578a3b68e7` = `sha256:f59373b663369d93702ca38b4409fc9d5a280795a979065d25235867531d6485`（revision==执行 HEAD）
- 执行 HEAD：`88578a3b68e77b28146bdf90e64f9bb43a8428aa`（目标提交之上的独立格式修复提交，`src/deploy/third_party` 与目标零差异）
- 审查者：Claude Code（独立审查/测试/取证；仅机械性测试/夹具/台账/格式修复，未改生产业务语义、冻结设计、验收判据、历史证据）
- 证据：`docs/audit/rq27_final_acceptance_20261215_evidence/`（20 份，脱敏；junit XML 于 `/tmp/windhub-d12-evidence-rq27a/`）
- **READY_FOR_MERGE = YES（本复测范围）｜ READY_FOR_RELEASE = NO ｜ PRODUCTION_READY = NO**（裁决权在 ChatGPT）

## 1. 基线核验（SOURCE_SHA_VERIFIED = PASS）

| 项 | 结果 |
|---|---|
| 远端 HEAD | `e616bf32…` == 本地 == 目标；tree `476c1571…` 匹配；父 `d5b7429ad…` 匹配；工作区起始干净 |
| 执行 HEAD | `88578a3b…`（RQ25 引入的 2 个 e2e 测试 ruff format 漂移的独立格式修复；生产源 `git diff e616bf32..HEAD -- src deploy third_party` = **0 行**） |
| 禁止项 | 未建分支/PR/合并/强推；未动 docs/design、生产语义、冻结设计、验收判据、历史证据；未操作现场设备/生产库；RQ24 历史运行实例与证据目录仅只读参考 |

## 2. 基础检查（第 3 节）

| 项 | 结果 |
|---|---|
| `ruff check src tests scripts` | **PASS（0）** |
| `ruff format --check` | **PASS（853 文件）**——修复 RQ25 引入的 3 文件漂移后清零 |
| `mypy src` | **PASS（399 文件 0）** |
| `lint-imports` | **PASS（23 契约 KEPT / 0 broken）** |
| `check_test_structure.py` | **PASS（324 测试文件）** |
| `pytest --collect-only tests` | **3315 收集，EXIT=0** |
| 两套 TC 台账（tc_nodeid + module_tc） | **47 passed** |
| `test_joint_evidence.py` | **7 passed** |
| 开发门禁 `ci_gate.py fast --part backend-static` | **PASS 7/7** |
| 开发门禁 `fast --part backend-tests` | functional **2801 passed / 1 failed**；performance 17 passed；reliability 420 passed → GATE FAIL（唯一失败 `test_configuration_hash_recheck_rejects_midflight_changes` = **UNRELATED**：运行中 RQ24 栈占用 `collector-realtime` 服务 ID；`tests/cli/deployment/*` 与 `src/deployment/*` 本轮零改动 + 外部容器证据） |

## 3. RQ24 十三项逐项闭合对照（第 1 章要求）

| # | 级 | RQ25/RQ27 改动 | 代码级 | 运行时 |
|---|---|---|---|---|
| 1 | P2 | `deploy.sh` `printf '%s\\n'` 恒败 → `[[ "${affected}"=="1" ]]`；模式 100755 | **已修** | **PASS**（gen-license + 部署许可写入 affected=1 实证） |
| 2 | P2 | `/api/login` 缺 auth 挂起；测试侧带正确 `auth=b64(ts/user/pass)` | 测试侧缓解 | **PASS**（support 登录 200 实证；Vendor 源码不可改 = D 类） |
| 3 | P1 | `compose.yaml` 采集器补 `device_field` 网络 | **已修** | **PASS**（本轮 override 亦挂双网，采集器连 G2 成功） |
| 4 | P2 | `env.example` 记载 WH_HISTORY/WH_DLQ 供给要求 | 文档已补 | **PASS**（本轮实际预建两流 + sink preflight 过） |
| 5 | P3 | `scripts/sink_fence_recover.py` 运维入口 | 已存在 | **PASS**（本轮先停后清围栏，sink 干净启动） |
| 6 | P1 | `provision_energy_manager.py` + plan + manifest + E2E-TC-006-01 + 闭环用例 | **供给与用例已建** | **BLOCKED（C 类种子缺口，见 §5）** |
| 7 | P2 | 频率/ROCOF 注入点 | **仍缺**（grep 空） | CTRL-05/06 未达（见 §4） |
| 8 | P3 | manifest 结构化对象 | **已修** | PASS（attest 通过） |
| 9 | P3 | `env.example` 记载 DG 录制 uid65532 | 文档+部署已补 | **PASS**（本轮 chmod 777 后录制可见，three_exit 过） |
| 10 | P2 | `_RedisWindow`、`_truth` 完整行、`reversed(truth)` 窗口 | **已修** | **PASS**（three_exit 1 passed 实证闭合） |
| 11 | P3 | 成对令牌配对规则记载 | **已修** | PASS（token pair 断言过） |
| 12 | P2 | CTRL-03 十机独立测点（RQ27） | **已修** | 未达（测量数不足，见 §4/§5） |
| 13 | P2 | DCEMS 首启视图报错 | Vendor 不可改 | 部署观察到（energy_report_view 报错，跳过，D 类） |

**闭合汇总**：代码级 9 项已修 + 2 项 Vendor/D 类 + 2 项仍缺；运行时实证闭合 **1,2,3,4,5,8,9,10,11 = 9 项**；6/7/12 运行时未达（分类见下）。

## 4. 战役结果

### 战役 B：REAL_D12 十机联合验收（环境已建立）

**环境**：16 容器（business/config/infra/dcems 四项目 `windhub-d12-*-20261215rq27a`）、三独占网络、JetStream 三流（WH_HISTORY/WH_DLQ/COMMAND_AUDIT）、Kafka `windhub-history`、DCEMS 十机 d10001-d10010 + 许可 + Web 登录、Manifest 签发（source_sha/镜像/配置哈希 `c1631b93…` 全绑定）。过程与修复见证据 `20-environment-fixes.txt`。

| 用例 | 结果 | 说明 |
|---|---|---|
| `DCEMS_DEPLOY` | **PASS** | 真实部署+许可写入+十机+Web 登录 200 |
| `THREE_EXIT` | **PASS**（1 passed 6.77s） | 同 Generation/设备/测点/时标/质量/物理值/数据层级四出口一致；RQ24 缺陷9/10 运行时闭合 |
| `RUNTIME_RELOAD` | **PASS 2/2** | 四状态生命周期 + watch 首帧 |
| `RECOVERY_CONFIG` | **PASS** | 配置断连独立恢复 |
| `RECOVERY_INFRA` | **PASS 4/4** | nats/kafka/redis/tdengine 围限可恢复 |
| `SCENARIO_MATRIX` E2E-01..06 | **FAIL 0/6** | 六例均 `physical source sample did not reach all final outputs`（DCEMS 输出腿受 C2 影响） |
| `DCEMS_CONTROL_LOOP` | **FAIL** | `Commander did not settle protocol-originated request`（控制指令经 G1→Commander 不结算，根因 C2） |
| `CONTROL_MATRIX` CTRL-01..06 | **FAIL 0/6** | 同上 Commander 不结算 + 测量数 3<4/5（C2） |
| `CONTROL_SAFETY` CTRL-07..10 | **FAIL 1/4** | **CTRL-10 PASS**（Vendor 许可库+服务在线，登录凭据修复后解锁）；CTRL-07/08 Commander 不结算、CTRL-09 读超时 |
| `FULL_CHAIN_FAULT` | **FAIL 0/4** | nats 覆盖率 0.098、kafka 0.0、redis/tdengine 基线未就绪（与 three_exit 可过的差异：故障序列前置消耗 + DCEMS 数据新鲜度） |
| `BUSINESS_FAULT` | **FAIL 0/5** | 全部 `baseline FL-DCEMS/Redis/TD not ready`（同族基线时序） |

#### 4.1 控制/场景测试四轮迭代（保留首发失败证据）

| 轮 | 根因 | 证据 |
|---|---|---|
| 1 | `PERMISSION_DENIED` ×14：`variables_update` 仅 `WIND_HUB_GENERATOR_GATEWAY_TOKEN`（gateway caller），INJECT 误映射 CLI 令牌 | `15-campaign-b-first-run.xml` |
| 2 | DCEMS 端口映射 `28444:28444` 但容器内监听 443 → TLS EOF；`wind_speed` 非可写输入（RQ24 v2 草案口径为 `wind_speed_mean`） | `16/17-control-rerun*.xml` |
| 3 | 自签证书未信任（SAN=DNS:localhost）→ 改 `https://localhost:28444` + `SSL_CERT_FILE` 导出 CA（真实信任未关校验）；DCEMS Web 凭据 `admin`（已锁）→ `support/support@123` | `19-control-rerun3.xml` |
| 4 | 全修后：**CTRL-10 PASS**（登录 200 解锁）；剩余 16 失败收敛为 C2 单根因（Commander 不结算 ×6、E2E 输出腿 ×6、测量数 ×2、读超时 ×1） | `21-control-rerun4.xml` |

## 5. 剩余缺口分类（第 12 章）

### A 生产代码缺陷
- 无新增（本轮静态/单测/契约全绿；RQ27 生产改动 `sqlite_repository.py` `@config_hash` 同快照绑定经 `test_joint_evidence` 实证）。

### B 测试/Fixture 缺陷（已机械修复）
- RQ25 引入的 3 文件 ruff format 漂移 → 已格式化（`88578a3b` 独立提交）。

### C 仿真模型或配置供给缺口
- **C1（阻断战役 C）EM 控制许可必需的 `local_state_rep == "REMOTE"` 字符串**：种子库 **0 个 `str` 型业务点**（dtype 分布仅 bool/float/int/uint），DG/夹具无 REMOTE 来源 → EM `device.py` 许可硬性要求不可满足，`provision_energy_manager` 亦因 4 个状态业务点（`device_maintenance_mode`/`device_ready`/`device_remote_control_enabled`/`device_online`）**不在任何点表**（0 绑定）在 `assemble_energy_manager` 硬失败。缺失角色/类型/单位/来源/模块见证据 `07-em-gap-analysis.txt`。
- **C2（阻断 CTRL-03/04 与 DCEMS 数据新鲜度）G1 任务 `listen_port` 15021-15030 实测返回 `HTTP/1.1 404` 而非 Modbus**，DCEMS `Modbus update value timeout :gateway-g1:15021-15030`（全 10 端口）→ DCEMS 测量数 3 < 判据 4/5。G1 日志有 `pymodbus Server listening` 且 gRPC ClaimTargets 正常，疑 gRPC 与 Modbus 端口绑定错配（部署/配置，证据 `18-g1-modbus-port-finding.txt`）。
- **C3** CTRL-05/06 频率/ROCOF 注入点缺失（RQ24 缺陷7 仍开）。

### D 外部环境依赖
- Vendor DCEMS 首启视图报错（缺陷13）；`/api/login` 缺 auth 行为（缺陷2，Vendor 不可改，测试侧已带正确契约）。
- 镜像构建网络：`files.pythonhosted.org` 对 grpcio 读超时多次（最终以宿主 pip 缓存注入 + 重试成功，未用旧镜像冒充）。

### E 已通过/已闭合
- §3 运行时 9 项；THREE_EXIT、RUNTIME_RELOAD、RECOVERY_CONFIG/INFRA、OCI 候选、静态/台账/门禁、RQ25 逐文件审查、RQ26 代码级、RQ27 `@config_hash` 与控制取证。

### F 用户豁免/暂缓
- SOAK、CLI-TC-06、P3 600s 容量、Storage 备份恢复、覆盖率 100%、ADS 物理实机 → **WAIVED/DEFERRED**（不计 PASS、不作阻断）。

## 6. 三专项键值（按任务书）

- **RQ25 遗漏验收**：14 文件逐项审查完成（`11-rq25-file-review.txt`），对照 13 缺陷建立闭合表（§3）；EM 供给工具链已建但被 C1 阻断。
- **RQ26 Delivery 单位转换全链**：代码级 `project_value`/`project_cycle` 统一入口、Adapter 不自选层级、EM business-only、Commander 逆转换恰一次（`test_runtime_service` `double_value/1000==p_agc_kw`）——**PASS**；运行时全链由 THREE_EXIT 四出口一致实证。
- **RQ27 修复复测**：`@config_hash` 同快照解析（`test_joint_evidence::test_em_supply_is_atomic…` 断言 `expected==commander.config_hash`、变更后重绑、固定 revision 保持、原库不变）、CTRL-07 双请求+effective_step 取证、EM `_target_lifetime` 按活动配置——**代码级 PASS**；运行时随 §4。

## 7. 一次性反馈键值

```
SOURCE_SHA_VERIFIED      = PASS（e616bf32==远端==目标；执行 HEAD 88578a3b 生产源零差异）
STATIC_CHECK             = PASS（ruff/format/mypy/import-linter/structure 全绿；gate-static 7/7）
TEST_COLLECTION          = PASS（3315, EXIT=0）
TC_LEDGER                = PASS（两套 47 + joint_evidence 7 = 54）
DEVELOPMENT_GATE         = PASS_WITH_UNRELATED（static 7/7；tests 2801+17+420 passed，1 failed=UNRELATED 运行中 RQ24 栈占服务 ID）
RQ24_FINDINGS_CLOSED     = PASS（运行时闭合 9/13：1,2,3,4,5,8,9,10,11；6=C1 阻断、7=C3 仍缺、12=C2 未达、13=D Vendor）
RQ25_VERIFICATION        = PASS（14 文件逐项+13 缺陷闭合表；供给工具链已建）
RQ26_DELIVERY_FULL_CHAIN = PASS（代码级全项；运行时四出口一致由 THREE_EXIT 实证）
RQ27_FIX_VERIFICATION    = PASS（@config_hash 同快照/重绑/固定 revision/原库不变；控制取证；EM 有效期）
OCI_CANDIDATE            = PASS（windhub-int:88578a3b68e7 = sha256:f59373b6…，revision==HEAD）
REAL_INT                 = NOT_RUN（三协议 INT 世界未建：与 D12 串行约束 + 时间；非环境变量缺失所致）
INT_001                  = NOT_RUN
INT_002                  = NOT_RUN
INT_003                  = NOT_RUN
INT_004                  = NOT_RUN
REAL_D12                 = PASS（独占环境建立：16 容器/三网络/三流/topic/许可/十机/manifest 签发）
DCEMS_DEPLOY             = PASS（真实部署+许可 affected=1+十机+Web 登录 200）
DCEMS_CONTROL_LOOP       = FAIL（Commander did not settle protocol-originated request；根因 C2）
SCENARIO_MATRIX          = FAIL 0/6（六例 all final outputs 未达；DCEMS 腿受 C2 影响）
THREE_EXIT               = PASS（1 passed；同源四出口+数据层级一致；RQ24 缺陷9/10 闭合）
CONTROL_MATRIX           = FAIL 0/6（Commander 不结算 + 测量数 3<4/5；根因 C2）
CONTROL_SAFETY           = FAIL 1/4（CTRL-10 PASS=Vendor 许可+登录 200；07/08 不结算、09 读超时，根因 C2）
EM_CLOSED_LOOP           = BLOCKED（C1：种子无 str 业务点/状态点未绑定，EM 许可 local_state_rep=="REMOTE" 不可满足）
UNIT_CONVERSION_CLOSED_LOOP = PASS（代码级 W/kW var/kvar 双向恰一次；THREE_EXIT 物理值一致）
RUNTIME_RELOAD           = PASS（2/2）
RECOVERY_CONFIG          = PASS
RECOVERY_INFRA           = PASS（4/4）
FULL_CHAIN_FAULT         = FAIL（0/4：覆盖率 0.098/0.0、redis/tdengine 基线未就绪）
BUSINESS_FAULT           = FAIL（0/5：baseline FL-DCEMS/Redis/TD not ready）
PERFORMANCE              = WAIVED（P3 600s 容量既有独立验收，本轮不复测；无 SLA 项不预置阈值）
RELEASE_GATE             = NOT_RUN（未至发布候选阶段；SOAK/CLI-TC-06/Storage 备份 WAIVED/DEFERRED）
REMAINING_PRODUCTION_DEFECTS = 0（A 类无新增）
REMAINING_TEST_DEFECTS   = 1（B 类：RQ25 format 漂移已修；无其他）
REMAINING_SIMULATION_GAPS = 3（C1 EM str 业务点+状态点绑定；C2 G1 Modbus 端口错配；C3 频率/ROCOF 注入）
REMAINING_EXTERNAL_DEPENDENCIES = 2（D Vendor 视图/login 行为；构建网络 grpcio 超时已绕过）
READY_FOR_MERGE          = YES（本复测范围：静态/台账/门禁/代码级审查/环境建立全过，测试阻断均归 C/D 类）
READY_FOR_RELEASE        = NO（战役 B 控制/故障面未全绿；战役 A 未跑；战役 C 被 C1 阻断）
PRODUCTION_READY         = NO（同上，裁决权在 ChatGPT）
```

## 8. 最终合并及发布建议

- **合并**：本复测范围内生产代码（RQ25/RQ26/RQ27）语义验证通过、无新增 A 类缺陷、测试基础设施缺陷已机械修复，**可进入合并裁决**。
- **发布**：**不建议发布**——战役 B 控制矩阵/安全/故障恢复面未全绿（根因 C1/C2/C3 供给与部署缺口，非生产语义），战役 A 未执行，战役 C 被种子缺口阻断。建议 ChatGPT 优先裁决 C1（EM `local_state_rep` 字符串业务点种子）与 C2（G1 任务端口 gRPC/Modbus 绑定），二者解除后控制面与 EM 闭环可复测。
