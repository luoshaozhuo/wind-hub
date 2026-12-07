# EnergyManager 集中独立测试与验收报告

- 审查日期：2026-12-08
- 角色：wind-hub 独立测试与验收负责人（Claude Code）
- 设计依据：EnergyManager v2_23（+冻结审核报告）、Common v1_8、Configuration v2_20、Core v2_19、总体架构 v2_7、软件设计模板 v1_19；设计优先于生产代码与旧测试。

## 17.1 Git 与环境

```text
仓库            luoshaozhuo/wind-hub
分支            feat/frozen-design-implementation-20261207
起始 HEAD       80f74054dc27b27e6c912250250d8eb2368ac197（= 交接 SHA，origin 一致）
最终 HEAD       （本报告提交 SHA）
新增 Commit     be9a3e7c8（3 个算法独立复算测试套件）+ 本报告提交
Python          3.11.16（conda wind-hub）
依赖环境        grpcio 1.84.0 / protobuf 6.33.6 / libprotoc 33.5
容器版本        Docker 29.2.1（既有 d12 栈运行中；本轮 E2E 未重建全链）
冻结设计 Blob   EM v2_23=a2f782c1…、模板=9a8ce8de…、总体=29663d05…、
                Common=e4337fb0…、Configuration=d50b0227…、Core=c8c554e4…
                —— 执行前后复核一致，零冻结文件被修改 ✓
```

## 17.2 生产代码设计审核（重点：新架构实际调用闭环）

| 审查对象 | 设计依据 | 实现位置 | 结论 | 证据 |
|---|---|---|---|---|
| Domain 纯度 | §5.1/表 5-1 | domain/** | PASS | 零 contracts/Protobuf/网络依赖（grep 实证） |
| Application 职责 | §5.1 | application/{use_cases,services,dto,ports} | PASS | ports/ 四契约已建（上轮缺口关闭）；零 Adapter/infra 导入 |
| Infrastructure 适配 | §5.1 | infrastructure/** | PASS | 仅外部系统/端口适配 |
| **调用闭环** | §8.8.2 | cycle_runner→use_cases→control_engine→CycleCoordinator | PASS | `control_engine.py:100` 装配 Coordinator，`:250` 发送边界调用 `OutputPipeline.process`；`control_cycle.py:343/452` 构造并调用 AllocationPlanner |
| AllocationPlanner 固定流程 | §8.8.2 | allocation_planner.py | PASS | 筛选→贡献→约束→策略→校核顺序实证；`validate_allocation` 不可绕过 |
| Registry | §8.8.3/UR-02-E07 | allocation/algorithms.py:196-213 | PASS | 显式 MappingProxyType 注册、未知/未注册 ValueError、无回退（测试 12 条） |
| Objective/Solver 分离 | §8.2.1(5) | ConfiguredObjective/ContinuousPowerSolver | PASS | 目标仅建模、求解器仅解模、失败显式拒绝 |
| SignalPipeline | §8.9 | signal_processing/pipeline.py | PASS | 顺序确定、契约守护、状态隔离、重复时标幂等（本轮修复） |
| OutputPipeline | §8.8.2/§8.4 | control_engine 发送边界 | PASS（部分覆盖） | 真实调用闭环存在；§8.8.3 平滑残差在分配级独立复算，引擎级端到端残差用例未单独执行 |

无循环依赖、无旧接口残留、无双轨运行（lint-imports 0、退役引用扫描干净）。

## 17.3 静态检查

| 命令 | 退出码 | 状态 | 错误数 | 分类 |
|---|---|---|---|---|
| `ruff check src/energy_manager tests` | 1 | FAIL | 77（修复后 71+既有） | 既有 EM lint 债（unused-import/命名/SIM）；本轮新测试已清零 |
| `ruff format --check src/energy_manager tests` | 1 | FAIL | 41 文件 | 既有 EM 格式债 |
| `mypy src` | 1 | FAIL | 51/10 文件 | watch_hub 20、config/runtime_config 10（本轮重构新增 ~9）、commander_client 5、energy_runtime 5、cycle_runner 4、grpc_service 4、device_state_updater 3、internal_targets 2、device_config 1、rpc_auth 1；含 `float(None)` 风险 |
| `pytest --collect-only -q tests` | 0 | PASS | 232 文件 | |
| import-linter | 0 | PASS | 0 | |
| compileall | 0 | PASS | 0 | |
| `generate_rpc.py --check` | 0 | PASS | 字节一致 | |
| test_structure | 0 | PASS | | |

静态缺陷按权限不整包重构；**未新增 ignore/skip/xfail/降级门禁**。

## 17.4 测试统计（实测）

| 类别 | Collected | Passed | Failed | Skipped | Xfailed | Blocked/NOT_RUN |
|---|---|---|---|---|---|---|
| Unit/Domain Algorithm（新增 20） | 20 | 20 | 0 | 0 | 0 | 0 |
| Signal Pipeline（新增 14） | 14 | 14 | 0 | 0 | 0 | 0 |
| Objective/Solver（新增 15） | 15 | 15 | 0 | 0 | 0 | 0 |
| Application/引擎既有 | 28 | 27 | 0 | 1 | 0 | 遥控受理链（测量替身深度） |
| Integration（真实 serve() 套件含故障注入） | 含上行 | — | — | — | — | 见 §12 |
| 全量回归（energy_manager+configuration+contracts+core+cross_module） | — | **908** | 1（dcems UNRELATED 基线） | 1 | 3（V06/Collector/Sink 鉴权挂账） | — |
| Cross-module E2E | — | — | — | — | — | **BLOCKED（见 §17.6）** |
| Fault Injection（故障注入） | 12 | 12 | 0 | 0 | 0 | 15 行矩阵中 7 行未逐行注入 |
| Performance | 3 项热路径 | 探索完成 | — | — | — | 无设计固定阈值项 |

性能受限探索（30 设备、2000/500/2000 次、WSL2 共享环境）：`allocate_power` p50=44µs/p99=90µs；QP `optimize_power` p50=42µs/p99=90µs；`LowPassOperator` p50=0.9µs/p99=1.7µs。为稳定可复现上限记录，非阈值判定。

## 17.5 缺陷台账

| ID | 严重度 | 触发/预期/实际 | 根因 | 处置 | 复测 |
|---|---|---|---|---|---|
| DEF-01 | TEST_DEFECT（本轮） | 独立复算初版 5 处手算错误（余量比例 5:40、ΔP 基数、优先级目标、零目标 λ-偏好、校核消息） | 我方算术 | 修正测试期望（实现 5/5 全部符合设计公式） | 20/20 绿 |
| DEF-02 | STATIC_DEFECT | `config/runtime_config.py` mypy 错由 1→10 | 本轮重构引入 | 记录移交（非局部） | — |
| DEF-03 | STATIC_DEFECT（历史） | watch_hub 20、commander_client 5 等 mypy/ruff/format 债 | 既有 | 记录移交 | — |

**本轮未发现生产逻辑缺陷**：分配/优化/信号三大域的独立复算全部与冻结设计公式一致（含 §8.8.3 两机算例 35/45、平滑复衡、残差语义）；重复采样幂等修复（80f74054d）经专项测试验证成立。

## 17.6 未完成与阻断项

- **ENV_BLOCKER/范围**：跨模块真实 E2E（DG→G2→Collector→Sink→EM→Commander→G2→DG 全链 + DCEMS）本轮未执行——需重建全容器链路与 V06 Seed 迁移（继承阻断）+ Collector/Sink 鉴权（继承）。不能宣称 E2E 通过。
- 测试覆盖缺口：31 SC/50 异常逐条追溯执行（§10 自身标注 NOT_RUN）；§8.8.3 引擎级输出平滑残差端到端（分配级已锚定）；遥控受理→控制循环下发链（NOT_RUN，测量替身 p_avail 语义）；§12 故障矩阵 7 行未逐行注入（AGC 失联、PFR 阶跃、INR 异常、就地、设备失联、Watch 慢消费者、重启未结清重发）。
- 性能：控制周期端到端延迟、CPU/RSS、Watch 背压影响未测（无设计阈值项按探索基线）。
- DESIGN_BLOCKER：**无**（冻结审核报告 D-01~04 已闭环；本轮零设计矛盾）。

## 17.7 最终裁决

```text
DESIGN_COMPLIANCE = PASS
STATIC_CHECK = FAIL（历史+重构引入的 mypy/ruff/format 债未清，测试门禁未降）
UNIT_TEST = PASS
INTEGRATION_TEST = PASS（真实 serve() 集成与故障恢复已验证；1 项 NOT_RUN 显式挂账）
E2E_TEST = BLOCKED（真实全链未执行）
SAFETY_TEST = PASS（关键故障恢复已验证；矩阵部分行未逐行注入）
PERFORMANCE_TEST = PASS（受限探索基线已记录，无设计固定阈值项）

ENERGY_MANAGER_ACCEPTANCE = NO
READY_FOR_NEXT_MODULE = YES
```

裁决说明：
- `ENERGY_MANAGER_ACCEPTANCE = NO`：按裁决规则"真实 E2E 未执行不得判定整体 PASS"，且 STATIC_CHECK 未清；已验证范围见 §17.4，未验证项逐条列于 §17.6。
- `READY_FOR_NEXT_MODULE = YES`：本轮独立复算证明新架构（Planner/Registry/Objective/Solver/Pipeline/OutputPipeline）的数学与安全语义与冻结设计一致、真实调用闭环成立、无生产安全缺陷与设计矛盾；可进入下一模块生产代码修订，但须**并行**整改：①EM 静态债（mypy 51 含 `float(None)` 风险、ruff/format）；②§17.6 覆盖缺口与 E2E 链路；③继承阻断（V06 Seed、Collector/Sink 鉴权）。
