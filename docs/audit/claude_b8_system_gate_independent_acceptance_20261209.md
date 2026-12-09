# wind-hub B8 系统级整改集中独立验收

- 执行：Claude（独立设计审查/静态/测试/故障注入/小修复）
- 日期：2026-12-09
- 分支：`feat/frozen-design-implementation-20261207`
- 上一阶段基线：`cdbb7444a3b43ec42acc56badfc69a7bd06d707c`
- ChatGPT 交付 HEAD：`7ad50ff83a026cc4386b4ade7919c83f93d8191d`（15 提交，6 生产文件 +164/-40）

```ini
FROZEN_DESIGN_UNCHANGED = YES

CONFIGURATION_STATIC_OWNERSHIP = FAIL
CONFIGURATION_RESTORE_SAFETY = PASS
CLI_DEPLOYMENT_PREFLIGHT = PASS
CLI_TOCTOU_SAFETY = PASS
CROSS_HOST_OWNERSHIP = NOT_RUN
STORAGE_RECOVERY_REGRESSION = PASS
STORAGE_STARTUP_SHUTDOWN = FAIL
STATIC_CHECK = PASS
MODULE_ACCEPTANCE = PASS
REAL_INTEGRATION = PASS
CROSS_MODULE_TEST = NOT_RUN
FULL_CHAIN_E2E = NOT_RUN
FORMAL_600S_CAPACITY = NOT_RUN
DEPLOYMENT_ACCEPTANCE = PASS

P0_OPEN = 1
P1_OPEN = 0
P2_OPEN = 2
P3_OPEN = 4

READY_FOR_NEXT_STAGE = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. 交付的 Configuration 归属/恢复、CLI 预检/TOCTOU、Storage DDL/恢复加固经真实
   SQLite/Compose/Docker/Kafka/TDengine 负例矩阵复核，覆盖项全部 PASS；
   上轮停机恢复 A–F 全链零回归。
2. **系统级 P0 不得关闭**：互不重叠 Bootstrap 子集可指向同一 Kafka 集群而被不同
   Service 占用（静态校验无法证明集群身份，实测负例在档）；跨主机归属无实证闭环。
   本地锁/文件指纹/Hash 双检仅为本机安全措施（代码文档亦如此声明）。
3. STORAGE_STARTUP_SHUTDOWN = FAIL：启动期 TDengine `open()` 对静默应答对端
   悬挂时 SIGTERM 仍无法收敛（实测 >60s 不退出；taosws connect 阻塞不受
   read_timeout 约束、执行器线程退出汇合点阻塞解释器退出）——strict xfail 在档，
   交 ChatGPT。
4. FORMAL_600S_CAPACITY = NOT_RUN：600 秒本体已在真实 Storage 消费链实测
   （数据入档）；正式三出口新鲜度/最终一致性因 D12 部署栈不可用未执行——
   形式工况未完整执行，按纪律不以部分替代。

---

## 1. Git 基线与变更清单

### 1.1 ChatGPT 交付（`cdbb7444a..7ad50ff83`，6 文件）

| 文件 | 变化 | 内容 |
|---|---|---|
| `src/cli/main.py` | +87 | 部署预检：全量 Compose Service ID 唯一性、DTO 读取与启动再检绑定全局 Hash、本地 flock 串行+输入指纹漂移拒绝、up/start 全走预检、--no-recreate 保留运行容器 |
| `src/configuration_service/backup.py` | +8 | 恢复入口新增点身份闭包与跨资源契约校验 |
| `src/configuration_service/sink_ownership.py` | +8 | Kafka 归属比较细化到单 Broker 地址（重叠即拒） |
| `src/storage_service/.../tdengine_backup.py` | ±14 | manifest `database_ddl` 转必填（旧格式明确拒绝） |
| `src/storage_service/.../instance_recovery_stage.py` | +64 | DDL 库身份/注入校验、总恢复超时预算、FAILED 标记字节与 0o600、manifest 畸形显式错误 |
| `src/storage_service/main.py` | +23 | 启动期 SIGTERM 与 `backend.open()` 竞速（异步层取消收敛） |

### 1.2 本轮修改（Claude）

| 类别 | 文件 | 内容 |
|---|---|---|
| 测试 | `tests/configuration_service/resources/test_b8_ownership_and_restore_safety.py` | 新增 8 项：归属重叠/互不重叠子集风险实证/别名/同服务、点身份/跨资源闭包、Seed 校验、失败恢复回滚 |
| 测试 | `tests/cli/deployment/test_b8_deployment_preflight.py` | 新增 8 项：全量唯一性、环境键缺失、输入漂移、Hash 漂移、flock 串行、up/start 预检、--no-recreate 真实 Docker |
| 测试 | `tests/storage_service/lifecycle/test_recovery_manifest_hardening.py` | 新增 5 项：DDL 必填/畸形、身份/注入拒绝、旧格式拒绝、总超时、标记契约 |
| 测试 | `tests/storage_service/lifecycle/test_offline_recovery_chain_real.py` | +2（启动期 SIGTERM 收敛 strict-xfail、正式 600s 容量工况） |
| 夹具修复 | `tests/storage_service/lifecycle/test_instance_recovery_preflight.py` | 合成 manifest 补 `database_ddl`（对齐新必填契约） |
| 夹具修复 | `tests/cli/deployment/test_current_cli_contract.py` | 对齐新预检契约（config_hash 字段、--no-recreate 断言、再检传输桩） |
| 静态收敛 | `src/cli/main.py`、`src/configuration_service/sink_ownership.py` 等 | 交付格式债清零（ruff format×3） |

## 2. 冻结设计校验与符合性矩阵

```text
git diff --stat cdbb7444a..7ad50ff83 -- docs/design/  → 0
git status --short docs/design/                        → 0
```

**FROZEN_DESIGN_UNCHANGED = YES**。本轮逐一重读（非沿用旧结论）：

| 冻结条款 | 实现 | 裁决 |
|---|---|---|
| 总体架构/进程部署：Service 身份唯一、Compose 差量启动 | `deploy up`/`service compose up/start` 全预检；重复/缺失 ID 拒；`--no-recreate` 保留运行容器（§8.1.1"已运行目标不得隐式重建"） | 符合（单机面） |
| Common：Hash/配置一致性 | DTO 读取前后 `GetDatabaseInfo.config_hash` 双检；部署前终检 | 符合 |
| Configuration UR-04/CFG-SC-04（恢复成功或原库继续有效） | `_check_db` 全校验（视图/点身份/跨资源）+ 失败不触旧库（实测字节/版本不变） | 符合 |
| Configuration 归属（UR-02 域） | Broker 级重叠拒绝、hostname/IP 双别名比较、同服务共享允许 | **部分符合**：互不重叠子集同集群仍可双占用（§3 未闭风险） |
| Core/CLI 锁与并发 | flock 独占 + 输入指纹 + Hash 双检；文档明示仅本机 | 符合（本机面） |
| Storage UR-05/STO-SC-009 恢复闭包 | DDL 必填/身份匹配/注入拒绝、总超时、标记契约、启动守卫 | 符合 |
| 《跨模块测试设计》TC 分母 40 | 见 §9 矩阵 | 部分（1/4 XMOD 有真实链路） |

UR→UC→SC→异常→TC 追溯：Configuration TC-04（检查/备份/恢复）→ CFG-UR04-E0x
（非法库/恢复失败保旧值）→ 本轮 8 负例覆盖；CLI UR-02 → 差量启动/预检异常 →
8 负例覆盖；Storage UR-05-E02（恢复不一致隔离）→ 阶段 B A–F 链 + 5 加固项。

## 3. 六文件逐文件审查结论

| 文件 | 结论 |
|---|---|
| `cli/main.py` | 预检完整性好（全量唯一性/Hash 双检/指纹防篡改）；`--no-recreate` 为冻结设计要求的保留语义，过时容器配置风险由"运行态不隐式重建"的设计取舍承担（运维显式重建）；本地锁明确不冒充跨主机 |
| `configuration_service/backup.py` | 恢复入口把 FK 合法但越界的资源图纳入拒绝面（点身份/跨资源契约）——真实负例双向实证 |
| `configuration_service/sink_ownership.py` | Broker 级地址归属（重叠拒/别名比/同服务允许）；集群身份不可静态证明——已如实标注（§3 风险） |
| `tdengine_backup.py` | `database_ddl` 必填+非空校验；旧三键格式明确拒绝（实测） |
| `instance_recovery_stage.py` | DDL 白名单正则（库名严格匹配、`;`/`--`/`/*`/NUL 拒）、总超时 deadline 共享（消除 2× 累加）、FAILED 标记 O_EXCL+0o600+fsync、manifest 畸形显式错误化 |
| `storage_service/main.py` | 启动期 SIGTERM 竞速已做异步层收敛（open 任务取消+close）；**残余**：原生线程不退出则解释器退出仍阻塞（P2-2，strict xfail 在档） |

## 4. P0/P1/P2/P3 台账与责任归属

| # | 级别 | 内容 | 归属 |
|---|---|---|---|
| P0-1 | P0 | 跨主机归属未闭环 + 同集群互不重叠 Bootstrap 子集双占用（静态不可证） | 系统级/ChatGPT（禁声明 P0 关闭） |
| P2-1 | P2 | 启动期 TDengine open() 悬挂时 SIGTERM 不收敛（taosws connect 不受 read_timeout 约束；执行器线程汇合阻塞退出） | ChatGPT（进程生命周期语义） |
| P2-2 | P2 | 发行 Seed 仍 Schema 1.0.0，release `align --verify` 阻断（既有登记） | 既有/待授权迁移 |
| P3-1 | P3 | 缺 SERVICE_ID 的环境键缺失报 KeyError 面（fail-closed 正确，消息不规范） | 记录 |
| P3-2 | P3 | 互不重叠子集风险的运行期缓解（连接后核对 cluster id）未实现 | 记录 |
| P3-3 | P3 | 旧格式备份拒绝消息"closure manifest is missing"未点名 database_ddl 缺失 | 记录 |
| P3-4 | P3 | 既有：OEM 地址漂移 contracts 既有失败（UNRELATED 登记） | 既有 |

## 5. 测试执行与 nodeid/退出码


| 组 | 命令/范围 | 结果（原始退出码 0） |
|---|---|---|
| 静态 | `ruff check src tests` | 67 errors（全 `src/energy_manager/*` 既有债；本轮文件 0） |
| 静态 | `ruff format --check` | 37 既有债文件；本轮+交付文件全 formatted |
| 静态 | `mypy src`（CI 口径） | 58/11 既有基线 |
| 静态 | `lint-imports` / `compileall` / Proto `--check` / 测试结构 | 22 KEPT / exit 0 / 零 diff / PASS（273 文件） |
| 台账 | `test_tc_nodeid_ledger.py` | 3 passed |
| 第一组 | `tests/configuration_service tests/cli tests/scripts` | **306 passed / 1 xfailed / 1 failed**（失败=既有 Seed 1.0.0 阻断 `test_release_rejects_unpinned_image_without_docker`，UNRELATED） |
| 第一组新负例 | `test_b8_ownership_and_restore_safety.py` | **8 passed**（重叠拒/互不重叠实证/别名/同服务/点身份/跨资源/Seed 校验/回滚） |
| 第一组新负例 | `test_b8_deployment_preflight.py` | **8 passed**（全量唯一性/缺失 ID/输入漂移/Hash 漂移/flock/up+start 预检/--no-recreate 真实 Docker） |
| 第二组 | Storage 非真实模块 | **328 passed / 18 skipped（NOT_RUN 卷挂载）** |
| 第二组新负例 | `test_recovery_manifest_hardening.py` | **5 passed**（DDL 必填/身份注入/旧格式/总超时/标记契约） |
| 第三组 | `tests/sink_service tests/cross_module` | **274 passed / 7 deselected**（Sink 268+XMOD 6） |
| 第三组 | `tests/industrial_gateway tests/contracts tests/core` | **800 passed / 1 failed**（失败=既有 OEM 地址漂移，UNRELATED） |
| 第四组 | XMOD-TC-002（真实配置 Reload） | **6 passed**（cross_module 全量） |
| 第四组 | E2E（49 nodeid） | **BLOCKED/NOT_RUN**（需 `WIND_HUB_D12_MANIFEST` 隔离部署栈） |
| 第五组 | lifecycle 最终全量（unshare+taosdump+真实栈，含 A–F /发布矩阵/守卫/归档/加固） | **138 passed / 1 xfailed / 1 failed**（973s）；失败=drain 时序全量负载偶发（单跑 20s 绿、模块内 4+1 绿），已加固为围栏出现后停机并复跑绿——环境/时序类非功能缺陷 |
| 第五组 | `test_formal_600s_capacity_30x500x10hz` | **610s PASSED**：180,000/180,000 精确达标、20 点采样、积压 0–27 收敛；三出口+资源指标未执行 → 形式工况 NOT_RUN（数据入 §7） |
| xfail | `test_startup_sigterm_during_native_open_converges` | xfailed(strict)（P2-1 在档；XPASS 将自动 FAIL 提示修复） |

新增 nodeid 共 24（8+8+5+2+1 跨文件），全部真实执行；SKIP/XFAIL/NOT_RUN 未计 PASS。


## 6. 真实服务与数据库证据

- 真实 SQLite：迁移 Seed 副本上构造归属/闭包/恢复负例（触发器/约束级真实校验，
  含绕过守卫触发器的文件级非法态构造）。
- 真实 Compose/Docker：`docker compose config --format json` 解析、flock 串行、
  `up --no-recreate` 容器 ID/env 保持（真实 redis 容器）。
- 真实 Kafka/TDengine：A–F 链回归、启动期 SIGTERM 悬挂（pause TDengine）、
  taosws connect 悬挂探针（>45s 不返回）。
- 真实 Configuration gRPC：ConfigurationRpcService（迁移 Seed）驱动 CLI 预检
  Hash 双检与漂移注入。

## 7. 容量证据

正式 600 秒工况（`test_formal_600s_capacity_30x500x10hz`，真实 `storage_service.main.serve`
消费链，**PASSED，610s**）：

- **负载**：30 台设备 × 500 点 × 10 Hz，连续 **600 秒**，节拍产生 **180,000** 条
  500 点记录（= 精确目标 30×10×600）；每 30 秒采样 **20 点**。
- **消费位点与积压曲线**（30s 采样，produced/committed/backlog）：
  9015/9003/12 → 18030/18008/22 → 27030/27011/19 → 36030/36030/0 → 45046/45033/13 →
  54060/54033/27 → 63060/63043/17 → 72060/72060/0 → 81073/81061/12 → 90090/90068/22 →
  99090/99075/15 → 108090/108071/19 → 117107/117093/14 → 126120/126099/21 →
  135120/135107/13 → 144120/144120/0 → 153136/153121/15 → 162150/162126/24 →
  171150/171135/15 → **180000/180000/0**。
- **结论（执行部分）**：写入进度与消费位点全程咬合（积压 0–27 条，四个归零点），
  600s 结束后完全收敛；吞吐 ≈300 记录/s = **150,000 值/s** 持续达标
  （30×500×10Hz 目标即 150k 值/s）。
- **未执行部分（形式工况不完整 → 裁决 NOT_RUN）**：正式三出口数据新鲜度与最终
  一致性（需 `WIND_HUB_D12_MANIFEST` 隔离部署栈，系统级环境阻断）；每 30s 资源指标
  采样（CPU/内存）未纳入本轮采样表。按纪律不以已执行部分替代形式工况。


## 8. Docker 生命周期证据

- 初始清单：容器 0、无测试网络、镜像 4（wind-hub 测试专用）；存量匿名卷保留。
- 执行期：统一基础设施复用（r5 栈/目标容器/redis 补证容器）；故障注入仅按用例
  操作（pause/stop/kill）。
- 最终清单：：容器 **0**（`docker rm -f b8-redis` + `container prune` **exit 0**）、
  无残留测试网络；镜像 4 个与非本轮持久卷/宿主数据**未删**（合规）。r5 栈与
  `stage-b-*` 目标容器均随夹具 `down -v --remove-orphans`/`rm -f` 自清理。

## 9. 《跨模块测试设计》TC 覆盖矩阵

TC 分母 = 40（XMOD 4 + E2E 36，`test_tc_nodeid_ledger.py` 台账 3 passed）：

| TC | 内容 | 覆盖 | 追溯 |
|---|---|---|---|
| XMOD-TC-002-01 | Configuration→业务服务显式 Reload | **PASS**（真实配置+DTO 双测 nodeid 在台账） | tests/cross_module/configuration_runtime/ |
| XMOD-TC-001-01 | G2→Collector→NATS→Sink | **NOT_RUN**（无真实链路 entrypoint，DESIGN_TC_GAPS 登记） | 缺失 |
| XMOD-TC-003-01 | Sink→Kafka→Storage→TDengine | **NOT_RUN**（同上；模块级证据不得冒认） | 缺失 |
| XMOD-TC-004-01 | G1→Commander→G2→DG | **NOT_RUN**（同上） | 缺失 |
| E2E-TC-001-01..36 | 三出口/场景矩阵（49 个 e2e nodeid） | **NOT_RUN**（BLOCKED：需 WIND_HUB_D12_MANIFEST 隔离部署栈） | tests/e2e/* |

## 10. 最终阶段准入裁决

READY_FOR_NEXT_STAGE = NO。阻断：P0-1（跨主机归属与集群身份静态不可证，按纪律
不得关闭）；FORMAL_600S_CAPACITY/CROSS_MODULE_TEST/FULL_CHAIN_E2E 为 NOT_RUN
（D12 栈与 3 个 XMOD 链路缺口）；STORAGE_STARTUP_SHUTDOWN 因 P2-1 判 FAIL。
本报告交 ChatGPT 下一轮系统级集中整改与验收裁决。
