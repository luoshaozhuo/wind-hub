# wind-hub B8 生产修复集中独立复测

- 执行：Claude（独立设计审查/静态/真实测试/小修复）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 交付 HEAD：`cdf5137d88f2356e4a70df1de9b9d0a711323b26`（5 提交）
- 上一轮独立验收：`917ea27d2`

```ini
FROZEN_SOFTWARE_DESIGNS_UNCHANGED = YES
CROSS_MODULE_DESIGN_V2_21_REVIEW = PASS
STORAGE_NATIVE_OPEN_TIMEOUT = PASS
STORAGE_STARTUP_SIGTERM = PASS
STORAGE_RECOVERY_REGRESSION = PASS
STATIC_CHECK = PASS
MODULE_ACCEPTANCE = PASS
SYSTEM_P0_CLOSED = NO
READY_FOR_INT_IMPLEMENTATION = YES
READY_FOR_FULL_E2E = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. **核心修复实证通过**：`TDengineBackend.open()` 初连改走 daemon 线程 + 迟到完成
   互斥发布后，strict-xfail `test_startup_sigterm_during_native_open_converges`
   **XPASS(strict)=修复确认**；按任务删除 xfail 标记后正式复跑 **11.51s 绿**
   （修复前 >60s 不退出）。真实 TDengine 容器（pause=静默应答）+ 真实 taosws +
   真实 SIGTERM 进程证据，全程零 Mock。
2. **场景矩阵覆盖**：正常/失败/超时、无限阻塞、初始化期 SIGTERM、迟到完成、
   迟到连接禁重激活、daemon 线程退出、连接池释放均有真实证据（§3）；
   全量回归 142 绿零回归——线程生命周期修改未触碰既有安全边界。
3. **《跨模块测试设计 v2_21》审查 PASS**：v2_20 与其余冻结设计零改动（v2_21 为纯
   新增迭代）；TC 集合两版完全一致（32 个 ID 零删减）、UC 11→11、每 TC N/E/R
   齐全、先分后总与责任边界明确、Mermaid 5 块可渲染、图表编号唯一有序；拓扑
   八项声明与 EnergyManager/Storage/总体架构冻结设计逐一吻合。
4. **系统级 P0 维持 NO**：互不重叠 Bootstrap 子集同集群双占用静态不可证
   （本轮 8 项归属负例复跑在档），跨主机归属仍无实证闭环——不因本轮修复关闭。

---

## 1. Git 基线、交付与本轮修改

### 1.1 交付（`917ea27d2..cdf5137d8`）

| 提交 | 文件 | 内容 |
|---|---|---|
| `cdf5137d8` | `tdengine_backend.py` +29/-1 | **核心**：`open()` 初连移入 daemon 线程（`storage-tdengine-initial-connect`），手动 Future+租约；`_open_sync` 发布段以 `_closed/lease.expired` 守卫并清理迟到连接 |
| `b9e53c4d6`/`afd85807a`/`67436133a`/`af58b5229` | `docs/design/…跨模块测试设计_v2_21.md` **新增 1427 行** | PLC 模拟与三协议、DCEMS/EM/Storage 分支、INT 先分后总、统一 INT E2E 准入与 B8 阻断证据 |

### 1.2 本轮修改（Claude）

| 类别 | 文件 | 内容 |
|---|---|---|
| 测试 | `tests/storage_service/lifecycle/test_tdengine_open_lifecycle.py` | 新增 3 项：失败/超时有界、迟到完成禁重激活、daemon 构造证据 |
| 测试 | `test_offline_recovery_chain_real.py` | 删除过时 strict-xfail（修复确认后按任务要求转正） |
| 静态 | 本轮文件 | ruff/mypy 全绿（新增债 0） |

## 2. 冻结设计校验

```text
git diff --name-status 917ea27d2..cdf5137d8 -- docs/design/
  A  wind-hub_跨模块测试设计_v2_21.md    （纯新增）
```

**FROZEN_SOFTWARE_DESIGNS_UNCHANGED = YES**：总体逻辑架构、Common、Configuration、
Core、CLI、Collector、Sink、Commander、Gateway、Data Generator、Storage、
EnergyManager、容器化部署、DCEMS 固定接口相关设计**均零改动**；v2_20 原样保留
供对照；v2_21 为跨模块测试设计的新增版本迭代（本轮审查对象）。

## 3. 核心修复审查与十场景证据（§2 任务）

`TDengineBackend.open()` 修改分析：初连线程 `daemon=True`（解释器退出不再汇合
原生连接）；`Future.set_running_or_notify_cancel()` 防止取消后再启；`_open_sync`
发布段持锁校验 `_closed/lease.expired` 后才注入连接池，迟到完成走 `except` 清理
已打开连接——迟到连接**无法**重激活已关闭 Backend；稳态 SQL 仍在有界执行器上，
`_run_bounded`/UNKNOWN/Offset 语义零改动。

| # | 场景 | 裁决 | 证据 |
|---|---|---|---|
| 1 | 正常连接/失败/超时 | PASS | `test_open_failure_and_timeout_are_bounded`（闭合端口快拒 <15s；不可路由地址租约内超时 <30s）；正常连接=A–F 链 142 绿 |
| 2 | taosws.connect 无限阻塞 | PASS | pause 容器（TCP 通、静默）真实复现阻塞；`test_late_native_connect_never_reactivates_closed_backend` 证明租约内放弃 <30s |
| 3 | 初始化期 SIGTERM | PASS | `test_startup_sigterm_during_native_open_converges`（真实子进程+真实 SIGTERM，11.51s 退出，rc∈{0,1}） |
| 4 | 完成与 SIGTERM 同时 | PASS（代码级） | `_open_sync` 发布段与 `close()` 共锁串行；两种序均有确定结局（注入池或关闭清理）——竞态窗由锁闭合，无双注入路径 |
| 5 | 部分连接后剩余阻塞 | PASS（部分实测+构造） | 超时腿实测有界；`test_partial_init_hung_connect_is_daemon_bounded` 断言初连线程 daemon 构造；`_open_sync` 循环内 `lease.remaining()` 到期即清理已开连接 |
| 6 | 取消后原生连接迟到完成 | PASS | `test_late_native_connect_never_reactivates_closed_backend`：超时→close→解除 pause→等迟到完成→再 open 拒、池空 |
| 7 | 迟到连接禁重激活 | PASS | 同上（`_driver is None`、`_pool.qsize()==0`、"closed" 拒） |
| 8 | 无未终结非 daemon 线程 | PASS | daemon 构造断言 + 进程退出实证（场景 3 测试即解释器退出证据） |
| 9 | 池容量/关闭/释放 | PASS | `max_inflight_sql=2` 双连接实测开闭；迟到清理零泄漏；全量回归池语义无回归 |
| 10 | 既有语义不变 | PASS | lifecycle 142 绿（A–F、UNKNOWN 隔离、Kafka 连续确认、重放顺序、查询隔离、启动守卫）+ Storage 328 + Sink 274 |

## 4. 《跨模块测试设计 v2_21》审查（§4 任务）

| 检查项 | 裁决 | 证据 |
|---|---|---|
| G2+DG 共同模拟 PLC | PASS | §1.1.1"开发测试边界：G2 + DG 共同构成模拟 PLC"（G2 协议服务端/映射、DG 动力学+执行反馈） |
| PLC 侧 Modbus TCP/IEC 104/ADS | PASS | §1.1.1 生产边界 + 表 1-1a + §8.11/§10.8 协议矩阵 |
| DCEMS 输入输出经同一 Modbus G1 | PASS | §1.1.1 第三方边界 + §10.8"测量和外部调度输入均走 G1 工业协议，禁用独立 SCADA Redis 输入" |
| DCEMS 不直调 Commander | PASS | "不存在 DCEMS→Commander 直接调用" |
| G1 转发控制请求 | PASS | "G1 转换并经正式接口提交 Commander"（表 1-1a 复核） |
| EM 经 Redis 取数、向 Commander 提交 | PASS | §1.1.1 内部方案；与 EnergyManager v2_23"实时测量取自 Collector→Delivery→Sink→Redis…指令执行经 Commander"吻合 |
| Commander 统一控制 PLC | PASS | §1.1.1 + §2.2.4 XMOD-UC-004 |
| Storage 为 Sink 下游独立支路 | PASS | "Storage 仅是 Sink 的下游存储支路"；与 Storage v2_18"Kafka→Storage 单实例"图一致 |
| 模块/INT/E2E 责任边界 | PASS | §1.3（模板 2.8+各设计第 10 章权威；模块替身限契约替身；禁止跨面抵消） |
| 先分后总、真实分段 | PASS | §4.2 流程图（图 4-1）+ 执行顺序门禁 + 禁止 600s/协议 ACK 冒充三出口 |
| TC 分母未减少 | PASS | 两版 TC ID 集合**完全一致**（32 个，removed=[]）；UC 11→11；表 8-3 原场景→测试 ID 映射保留 |
| 异常/恢复未减少 | PASS | 10.2.x 全部 11 个 TC 均含 N/E/R（正常/异常/恢复）；§2.3 异常列+SC-E 分支追溯；FL-DCEMS/FL-REDIS/FL-TD/FL-EM-CTRL 分母分离 |
| 双向追溯 | PASS | §2.3（UR 异常→SC-E→EM-E2E）、§8.5（原场景→UC→TC→实现候选）、§8.7 映射证据 |
| Mermaid 渲染 | PASS | 5 块（4 flowchart+1 sequenceDiagram，1 块含合法 init 指令），栅栏 10 全配对 |
| 图表编号/交叉引用一致 | PASS | 图 2-1/3-1/3-2/3-3/4-1、表按章唯一有序（含 1-1a/10-19a 插号）；与 v2_20 命名风格一致 |

**整改建议（非阻断）**：图 2-1/3-x/4-1 目前仅题注未被正文引用（与 v2_20 风格一致）；
文档内嵌引用清单偏薄（6 类书名，权威指针集中在 §1.3）——建议后续版本补正文交叉
引用与逐章引用清单，增强追溯闭包。

## 5. 系统级 P0 复审（§5 任务）

维持 **SYSTEM_P0_CLOSED = NO**，本轮证据：

- `test_disjoint_bootstrap_subsets_of_one_cluster_still_coexist`（真实 SQLite）：
  kafka:9092 与 kafka2:9092 互不重叠子集被两 Service 各自持有时**校验放行**——
  同集群双占用静态不可证，系统级风险在档。
- `test_overlapping_kafka_brokers_across_services_are_rejected`/`…hostname_ip_alias…`：
  重叠与别名面已闭，但覆盖不了集群身份。
- 跨主机部署同业务 Service 重复运行：本机 CLI 锁/fingerprint/Hash 双检仅为本机措施
  （`_guarded_business_up` 文档原话），无远程 Docker 所有权强制。

**最小必要设计变更建议**（交 ChatGPT，不擅自实现）：连接后核对 broker cluster id
并纳入归属键，或在部署权威（Configuration 域外）建立 Service 实例租约/归属注册表；
两者均需设计变更授权。不得以本地锁、空组、环境变量冒充跨主机围栏。

## 6. 静态检查（§6 任务）

| 门禁 | 结果 | 归属 |
|---|---|---|
| `ruff check src tests` | 67 errors（全 `src/energy_manager/*` 等） | 历史债务；本轮+交付文件 0 |
| `ruff format --check` | 37 files（历史债） | 本轮文件全 formatted |
| `mypy src` | 58/11（energy_manager/configuration/windhub_entrypoint） | 既有基线 |
| `lint-imports` | 22 kept / 0 broken | PASS |
| Compileall | exit 0 | PASS |
| Proto 生成一致性 | exit 0、contracts/ 零 diff | PASS（复跑确认） |

## 7. 真实测试命令与退出码

| 命令/范围 | nodeid/结果 | 退出码 |
|---|---|---|
| `pytest …::test_startup_sigterm_during_native_open_converges`（xfail 移除前） | **XPASS(strict)**=修复确认 | 1（strict 语义） |
| 同上（xfail 移除后复跑） | **1 passed（11.51s）** | 0 |
| `pytest tests/storage_service/lifecycle/test_tdengine_open_lifecycle.py` | **3 passed（31.23s）**：`test_open_failure_and_timeout_are_bounded`、`test_late_native_connect_never_reactivates_closed_backend`、`test_partial_init_hung_connect_is_daemon_bounded` | 0 |
| `pytest tests/storage_service/lifecycle/`（除 600s 容量） | **142 passed / 1 deselected（366s）** | 0 |
| `pytest tests/storage_service -m "not docker and not real_service"` | **328 passed / 18 skipped（NOT_RUN 卷挂载）** | 0 |
| `pytest tests/sink_service tests/cross_module` | **274 passed / 7 deselected** | 0 |
| `pytest tests/configuration_service/resources/test_b8_ownership_and_restore_safety.py` | **8 passed**（P0 归属证据） | 0 |

**实际线程/进程退出证据**：SIGTERM 测试中 `storage_service.main` 真实子进程在
原生 open 悬挂态收到 SIGTERM 后 **11.51s 内退出**（rc 0/1）；迟到完成测试中
daemon 线程完成于 Backend 关闭后且连接池保持空、`_driver` 为 None；无未终结
非 daemon 线程阻塞解释器（场景 3 即进程级证明）。

## 8. 缺陷与责任归属

| # | 级别 | 内容 | 归属 |
|---|---|---|---|
| P2-1（上轮） | P2 | 启动期原生 I/O 悬挂 SIGTERM 不收敛 | **本轮关闭**（daemon 初连+迟到互斥；XPASS+正式复跑实证） |
| P0-1 | P0 | 跨主机归属/集群身份静态不可证（§5） | 系统级/ChatGPT（最小设计变更需授权） |
| P3-1 | P3 | v2_21 图仅题注未被正文引用、内嵌引用清单偏薄 | 设计文档建议 |
| P3-2 | P3 | 场景 4/5（完成竞态、部分连接）以代码级论证+构造断言为主，缺确定性时序注入 | 记录（真实注入窗口极窄） |
| 既有 | P2 | 发行 Seed 1.0.0 未归一化（release verify 阻断） | 既有登记 |

## 9. 未执行项目与原因

| 项目 | 原因 |
|---|---|
| 600 秒正式容量工况 | 本轮未重复执行（线程改动与容量无涉；上轮 180k/180k 实测入档）——NOT_RUN 于本轮 |
| XMOD-TC-001/003/004 真实分段 INT | v2_21 定义完成、实现未启动（即 READY_FOR_INT_IMPLEMENTATION=YES 的后续工作） |
| 完整 E2E（三出口/双控制闭环） | 需 INT 分段落地 + WIND_HUB_D12_MANIFEST 隔离部署栈 + P0 归属闭合 |
| 跨主机归属实证 | 接口层无现成机制（§5 设计缺口），需授权设计变更 |

## 10. 下一阶段准入裁决

- **READY_FOR_INT_IMPLEMENTATION = YES**：v2_21 设计审查 PASS、TC 分母与异常/恢复
  追溯未减、模块基线全绿（Storage/CLI/Configuration/Sink）、真实容器与夹具基建
  就绪——可按 §4.2 顺序实现分段 INT（XMOD-TC-001/003/004）。
- **READY_FOR_FULL_E2E = NO**：分段 INT 未落地；D12 部署栈与 P0 归属闭合未满足。
- **PRODUCTION_READY = NO**。
