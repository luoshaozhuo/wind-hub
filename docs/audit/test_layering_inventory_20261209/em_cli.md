# tests/energy_manager + tests/cli 测试符合性审查记录

- 仓库/分支：/home/luosh/wind-hub @ feat/frozen-design-implementation-20261207（只读审查，未改仓库文件）
- 审查日期：2026-12-09
- 判据源：docs/design/EnergyManager_软件设计_v2_23.md §10（EM-TC-01～05）；docs/design/CLI_软件设计_v2_26.md §10（TC-01～07）；ai_shared/rules/testing.md（Scope/marker/真实性）
- 执行证据（本机 wind-hub 环境实测）：`pytest tests/energy_manager tests/cli` → **152 passed / 1 skipped / 1 failed**（失败：`test_deploy_plan_reports_only_business_services`；跳过：`test_remote_enable_and_target_with_valid_measurements`）
- nodeid 合计 **154**（EM 122 + CLI 32），与任务口径一致

Scope 重判规则：unit=纯逻辑；module=完整业务模块（上下游可用契约替身）；cross_module=≥2 真实业务模块；e2e=完整真实链路。

---

## 1. tests/energy_manager/test_allocation_algorithms.py（20 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 全文件 20 例；代表 `test_design_example_equal_increment_matches_frozen_numbers`、`test_design_example_smoothing_residual_and_redispatch`、`test_registry_extension_without_touching_planner_or_algorithms` |
| 文件 | tests/energy_manager/test_allocation_algorithms.py |
| 被测模块 | energy_manager.domain.services.power_allocation / allocation（allocate_power、AllocationRegistry、NonOptimizing/OptimizingAlgorithm、validate_allocation） |
| 当前 marker | module + functional |
| 实际 Scope | **unit**（纯领域算法复算，无服务装配、无外部依赖） |
| Fixture | 无 pytest fixture；直接构造 AllocationUnit/AllocationProblem 数据对象 |
| Mock 对象 | 无 mock 被测代码；`_FixedIncrementAlgorithm` 为测试注入的注册扩展实现（协议替身） |
| 实际断言 | §8.8.3 冻结算例独立复算（35/45、40/40、平滑后 33.5/46.5 总量 90）；策略矩阵（等增量上下调/截断再分配/能力不足 unmet/比例额定与余量方向/零权重降级/优先级与下调优先级/零目标 clamp/固定贡献计入/策略边界交集）；统一校核拒绝越界·缺失·多余·NaN·不平衡；Registry 扩展不改 Planner、未注册不可执行、缺 time budget 拒绝 |
| 设计判据 | EM-TC-01（EM-SC-002/006/007/009/010/030；§8.8.3 可复算实例；分配策略等价；Registry 扩展 12 条） |
| 处置 | **保留**（marker 改 unit）+ 补强：smoothing 例须断言平滑后残差 3 kW 显式报告与 P/Q 联合再校核结果；补同快照四策略横向等价对比 |
| 证据状态 | IMPLEMENTED（smoothing 残差+P/Q 再校核部分 PARTIAL） |

行为细分：
- 例 1-3（design_example×3）：对应 §8.8.3 数值；smoothing 例缺 P/Q 再校核断言 → 证据 PARTIAL，处置 补充
- 例 4-15（策略矩阵 12）：IMPLEMENTED，保留
- 例 16-17（统一校核/失败无候选）：IMPLEMENTED，保留（与 test_p0 判据重复，汇总时去重）
- 例 18-20（Registry 3 条）：IMPLEMENTED，保留

## 2. tests/energy_manager/test_domain_control.py（15 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 15 例（含 distribution×5 参数组）；代表 `test_pfr_compatibility_modes_distinct`、`test_distribution_reaches_feasible_power[equal_power..priority]`、`test_event_baseline_does_not_change_on_repeated_event` |
| 文件 | tests/energy_manager/test_domain_control.py |
| 被测模块 | domain.services.control_target（AGC/AVC/PFR/INR/PVR）+ power_allocation |
| 当前 marker | **无任何 Scope/Objective marker**（违规） |
| 实际 Scope | **unit** |
| Fixture | 无 |
| Mock 对象 | 无 |
| 实际断言 | PFR 模式 0/1/2 目标区分；增量只锁一次 P0 且模式 2 拒增量；事件基线重复事件幂等；Direct/P/INR 惯量/AVC 三模式（无功/电压/功率因数）/PVR；五策略分配各达可行总量且在界内；能力不足报告 unmet 非成功；无效区间/NaN 拒绝；零可控设备保留固定贡献；零偏差不重分配；零权重降级；PFR 不混用禁用 AGC |
| 设计判据 | EM-TC-01（EM-SC-001/003/004/005/006/014；UR-01-E01/E03/E05/E06） |
| 处置 | **保留 + 修复 marker**（unit/functional）；补充 PI/PID 控制律测试缺口（见 §10 缺口表——control_law.py 实现了 PI/PID 但全库无测） |
| 证据状态 | IMPLEMENTED（PI/PID、P-Q 共同可行域 MISSING） |

## 3. tests/energy_manager/test_fixed_slots.py（7 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 7 例（test_reject_invalid_period×4 参数组） |
| 文件 | tests/energy_manager/test_fixed_slots.py |
| 被测模块 | application.services.fixed_slots.FixedSlotClock |
| 当前 marker | **无任何 marker**（违规） |
| 实际 Scope | **unit** |
| Fixture / Mock | 无 |
| 实际断言 | 绝对槽位且不重复认领；忙/过期跳槽计数；迟到首拍只取最新槽并记 missed_before；非法周期（0/负/NaN/Inf）拒绝 |
| 设计判据 | EM-TC-05/非功能「控制周期」调度不变量（不重入、不补跑旧槽） |
| 处置 | **保留 + 修复 marker**（unit/functional） |
| 证据状态 | IMPLEMENTED |

## 4. tests/energy_manager/test_optimization_objectives.py（14 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 14 例；代表 `test_min_squared_adjustment_matches_water_level_solution`、`test_solver_failure_and_timeout_never_pretend_optimum` |
| 文件 | tests/energy_manager/test_optimization_objectives.py |
| 被测模块 | domain.services.optimization（Objective/optimize_power）+ allocation（OptimizingAlgorithm/ContinuousPowerSolver/ConfiguredObjective） |
| 当前 marker | module + functional |
| 实际 Scope | **unit** |
| Fixture | 无；`_UnverifiedSolver`/`_SlowSolver` 为测试注入求解器替身 |
| Mock 对象 | 不 mock 被测求解逻辑；替身仅伪造 Solver 协议返回（optimal=False / 超时） |
| 实际断言 | 三目标解析解独立复算（QP 水位、加权 KKT Δ∝1/w、LP 顶点、平衡负载投影 μ 解）；无解时最近可行+残差不放松边界；目标函数值复算；零成本变量吸收调节；边界单点可行域；权重缺失/不匹配/负值拒绝；eta 有限性；非法输入不伪最优；超时显式失败 |
| 设计判据 | EM-TC-01「三个基础 LP/QP 目标与 Solver 复用」（表 8-6/8-7；UR-02-E06/E08） |
| 处置 | **保留**（marker 改 unit） |
| 证据状态 | IMPLEMENTED |

## 5. tests/energy_manager/test_p0_regressions.py（33 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 33 例（w11_w12×3、nonfinite×3、eta×4 参数组）；代表 `test_p0_w02_w03_partial_participation_filters_weights_and_keeps_contribution`、`test_p0_w14_optimizer_timeout_yields_no_valid_candidate` |
| 文件 | tests/energy_manager/test_p0_regressions.py |
| 被测模块 | domain.services.allocation_planner.AllocationPlanner.plan() 完整领域链路 + allocate_power/optimize_power 数值边界 |
| 当前 marker | module + functional |
| 实际 Scope | **unit**（完整领域链路但纯逻辑，无 RPC/存储） |
| Fixture | 内部 `_definition/_state/_settings` 构造真实 DeviceState（权威 device_type、GOOD 新鲜样本）——数据夹具非服务 |
| Mock 对象 | 无 |
| 实际断言 | 部分参与过滤权重且只读贡献保留（独立解 40/40）；全参与水位解；故障设备贡献不清零；无可信贡献拒绝而非置零；就地设备零远程下发（reason=NO_CONTROL_AUTHORIZATION）；零参与报 unmet 不伪达标；缺/未知/非法/重复权重与身份拒绝；超时无候选且保留 cause 链（time budget）；统一校核拒篡改总量；Optional 容量（None/NaN/Inf/零/负）不逃逸 TypeError、BASIS 校验拒 None 转零；平衡负载拒未核额定；极端权重比守恒；迭代上限守恒或显式拒绝 |
| 设计判据 | EM-TC-01（SC-007/008/009/010/011；UR-02-E02/E07/E08）+ TC-05「求解失败不伪最优」 |
| 处置 | **保留**（marker 改 unit）；`test_p0_optimize_iteration_limit_one_still_conserved_or_rejected` 双向接受（守恒或抛错）建议收紧为单一契约；`test_p0_no_unexpected_type_error_from_optional_inputs` 仅断言有限性，建议补数值正确性 |
| 证据状态 | IMPLEMENTED（上述 2 例断言弱 → PARTIAL） |

## 6. tests/energy_manager/test_runtime_service.py（6 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 6 例（含 1 skip）；`test_configuration_unavailable_then_recovery_assembles`、`test_incomplete_physical_model_fails_closed`、`test_real_grpc_control_watch_and_scope_separation`、`test_remote_enable_and_target_with_valid_measurements`(**skip**)、`test_dependency_outage_is_visible_and_shutdown_converges`、`test_authoritative_projected_device_type_is_accepted_by_em` |
| 文件 | tests/energy_manager/test_runtime_service.py |
| 被测模块 | energy_manager.main.serve() 全装配（真实 EM 逻辑+真实 gRPC+拦截器鉴权+生命周期） |
| 当前 marker | module + real_service（**缺 Objective marker**） |
| 实际 Scope | **module**（真实完整业务模块；上下游契约替身，符合 §10.1） |
| Fixture | 真实 ConfigurationReader over Schema 2.1.0 seed 副本（真装配）；`_RespDouble` RESP 协议替身（MGET 返回合成样本，固定时标 2026-12-07/值 0.5）；`_CommanderDouble` gRPC 替身（记录出站 SubmitCommands，恒 accepted+io_settled=True）；`_ConfigurationDouble` 真 reader 包 gRPC；`_BrokenConfigurationDouble` 缺物理能力 DTO |
| Mock 对象 | 不 mock EM 生产逻辑；monkeypatch `RuntimeBootstrap.from_environment` 注入端点（装配入口，可接受） |
| 实际断言 | ①配置不可用不伪服务、恢复后装配成功；②物理模型不完整 fail-closed 拒 READY、端口不监听；③GetConfig 类型化解包+Watch 首帧 sequence/config_hash、匿名 UNAUTHENTICATED、错角色 PERMISSION_DENIED、**未就绪拒绝且零下发（条件断言！）**；④遥控受理/遥调/循环下发=**skip/NOT_RUN**；⑤Commander 断联状态可见、恢复后 READY/DEGRADED、停机后端口关闭+巡检任务无悬挂；⑥权威 device_type 投影可被 EM 消费 |
| 设计判据 | EM-TC-02（SC-013/014/027）、TC-03 部分、TC-04（⑥词表）、TC-05（SC-024/025/028/029） |
| 处置 | **保留 + 修复**：补 Objective=functional marker；③的 fail-closed 断言不得条件跳过（READY 时应另测下发语义或强制走未就绪前置）；完成测量替身后解除④ skip；`_Stack._commander_port` 类属性 hack 改正规 fixture；**不得**将④计入验收 PASS |
| 证据状态 | PARTIAL（④无执行证据；③条件断言；①②⑤⑥实测 PASS） |

## 7. tests/energy_manager/test_signal_pipeline.py（14 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 14 例；代表 `test_lowpass_matches_first_order_formula`、`test_invalid_samples_never_advance_state`、`test_frequency_derivative_uses_source_timestamps_only` |
| 文件 | tests/energy_manager/test_signal_pipeline.py |
| 被测模块 | domain.services.signal_processing（LowPass/Saturation/RateLimit/Deadband/SignalPipeline）+ filters.FrequencyDerivative |
| 当前 marker | module + functional |
| 实际 Scope | **unit** |
| Fixture / Mock | 无（`_UnitChanging` 为契约违约算子替身） |
| 实际断言 | 一阶滤波 α=Δt/(τ+Δt) 独立复算（含不均匀间隔）；重复时标幂等且同刻冲突拒绝；时标回退/单位变化拒绝；零 τ 直通且非法 τ 拒绝；reset 重初始化；NaN/Inf 不推进状态（复算证明状态未污染）；饱和/限速/死区边界与非法参数；管道顺序确定性（先饱和 5 vs 先滤波 10）；算子改单位契约违约拒绝；reset 全链；实例状态隔离；RoCoF 仅源时标推进、重复/倒退拒绝 |
| 设计判据 | EM-TC-01/TC-05（UR-01-E02/E04；EM-SC-003/012；「无效输入不推进滤波/RoCoF」） |
| 处置 | **保留**（marker 改 unit） |
| 证据状态 | IMPLEMENTED |

## 8. tests/energy_manager/test_watch_isolation.py（5 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 5 例；`test_device_subscription_keeps_only_authorized_devices`、`test_nonmatching_device_never_consumes_a_queue_slot`、`test_allocation_without_matching_device_emits_no_frame`、`test_farm_statistics_never_crosses_farms`、`test_illegal_topic_filter_and_scope_are_rejected` |
| 文件 | tests/energy_manager/test_watch_isolation.py |
| 被测模块 | energy_manager.infrastructure.adapters.inbound.watch_hub.WatchHub（真实实现，不 mock 被测类） |
| 当前 marker | module + functional |
| 实际 Scope | **unit**（单适配器类直驱+私有结构注入，无完整模块装配；业务含义属 TC-03） |
| Fixture | `_selector` 白盒注入 `hub._listeners/_losses/_selectors` 私有字段（脆弱）；`_Context` gRPC context 桩 |
| Mock 对象 | 无 mock 被测类 |
| 实际断言 | 未授权设备数据不入队；非匹配设备不占槽不逐出；完全无匹配不发空业务帧；FARM 订阅不跨场；非法 Topic/设备/Farm 显式 abort（INVALID_ARGUMENT/PERMISSION_DENIED） |
| 设计判据 | EM-TC-03（EM-SC-015/016/031） |
| 处置 | **保留**（marker 改 unit 或按模块口径补全装配）+ 补充：慢消费背压不阻塞控制、Gap 保真、逐周期输入/中间量/P-Q/执行结果关联、UNKNOWN 不伪成功 |
| 证据状态 | PARTIAL（TC-03 主干四项判据缺） |

## 9. tests/energy_manager/test_watch_revoke.py（8 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 8 例；代表 `test_revoked_device_subscription_terminates_with_permission_denied`、`test_subscription_registered_after_a_revoke_sweep_is_still_revoked` |
| 文件 | tests/energy_manager/test_watch_revoke.py |
| 被测模块 | WatchHub 撤销/授权代际（authorization_epoch） |
| 当前 marker | module + functional |
| 实际 Scope | **unit** |
| Fixture | 同上白盒 `_selector`；`_open_stream` 起真实订阅生成器 |
| Mock 对象 | 无 |
| 实际断言 | 撤销后旧 DEVICE 订阅以 PERMISSION_DENIED 终止；Pending 帧不泄露且队列清空；FARM/control_execution 同语义撤销；新订阅按新范围工作；无代际切换不误撤；流终止后监听器/选择器/损失计数/撤销登记全释放；注册-撤销锁排队交错下旧授权订阅仍被代际围栏拒绝 |
| 设计判据 | EM-TC-03/TC-04（EM-F1；Common §5.5.3 表 5-4；EM-SC-031） |
| 处置 | **保留**（marker 改 unit）；白盒注入建议改公开入口降脆弱性 |
| 证据状态 | IMPLEMENTED |

## 10. tests/cli/deployment/test_cli_interactive.py（8 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 8 例（exit/quit×2）；`test_single_command_help_is_available`、`test_interactive_help_shows_registered_commands`、`test_interactive_nested_help_uses_real_parameter_schema`、`test_interactive_invalid_command_does_not_exit`、`test_interactive_exit[exit/quit]`、`test_interactive_malformed_quote_does_not_execute`、`test_interactive_completion_comes_from_registered_commands` |
| 文件 | tests/cli/deployment/test_cli_interactive.py |
| 被测模块 | cli.main（Typer 注册表、_run_shell_command、_command_tree） |
| 当前 marker | module + functional |
| 实际 Scope | **unit** |
| Fixture | typer CliRunner + capsys |
| Mock 对象 | 无 |
| 实际断言 | 单次 help 可用且含 --request；Shell help 列出 config/deploy/service；嵌套 help 用真实参数 schema；未知命令报错不退出；exit/quit 返回 False；坏引号报 Invalid input 不执行；补全树来自注册命令 |
| 设计判据 | CLI-TC-01（UC-01-S01/S02；UR-01 命令交互） |
| 处置 | **保留**（marker 改 unit）+ 补充：未授权拒绝非零退出且**零远端写**、Ctrl+C Channel/子任务收敛、单次命令与 Shell 同命令语义一致对比、重复执行 |
| 证据状态 | PARTIAL（TC-01 安全/取消/一致性三判据缺） |

## 11. tests/cli/deployment/test_current_cli_contract.py（24 nodeid）

| 字段 | 记录 |
|---|---|
| nodeid | 24 例（compose 拒绝×10 参数组、restore 预检×2）；代表 `test_service_compose_rejects_nonbusiness_and_unsafe_actions[up-configuration]`、`test_deploy_all_selects_only_services_present_in_compose`、`test_deploy_rejects_gateway_role_crossed_industrial_networks` |
| 文件 | tests/cli/deployment/test_current_cli_contract.py（**文件名 `current_*` 违反 testing.md「禁止 current_*」**） |
| 被测模块 | cli.main（service compose 准入、_bootstrap、restore 预检、deploy 计划/选择/确认、_configuration_ready 预检、gateway 角色校验） |
| 当前 marker | 仅 module（**缺 Objective marker**） |
| 实际 Scope | **unit**（CLI 构造/校验逻辑；compose/subprocess/gRPC 全替身） |
| Fixture | tmp_path 临时 compose/bootstrap/.env；`_gateway_compose_scaffold` |
| Mock 对象 | monkeypatch `_execute_compose`、`subprocess.run`（假 compose config JSON）、`grpc.insecure_channel`、`ConfigurationServiceStub`（假 GetDatabaseInfo/GetServiceRuntimeConfig）、部分用例 `_configuration_ready` 直接替换 |
| 实际断言 | 非业务/不安全 compose 动作非零退出+拒绝文案（configuration/kafka/redis/tdengine/cli/gateway-g1/g2×restart）；service 面只暴露 compose/status；bootstrap 仅接受显式业务 compose、拒 symlink/意外字段；restore 对空文件/非 SQLite/符号链接在 RPC 前拒绝；deploy up --all 只选 compose 内业务服务、gateway 未登记拒、down 需 --yes；deploy plan 只报业务服务（**本机实测 FAIL**）；运行时 endpoint 漂移拒绝；loopback-only gRPC 监听拒绝；gateway 重复 Service ID/角色交叉工业网/缺角色工业网地址拒绝，正确角色绑定通过（仅无异常） |
| 设计判据 | CLI-TC-02 部分（UR-02-E01/E04、UR-03-E01/E03 预检拒绝；业务/第三方 Compose 不变性） |
| 处置 | **修复**（①`test_deploy_plan_reports_only_business_services` 失败：夹具 compose 的空 service 定义被真实 `docker compose config` 拒绝——「neither an image nor a build context」，须补最小 image 或按其余用例一致 mock preflight；②重命名去 `current_`；③补 Objective marker）；**不得**作为 TC-02「差量启停不重建已运行容器/DNS 换 IP 重解析/Restore 不自动 Reload/逐模块 Hash+READY」判据证据 |
| 证据状态 | PARTIAL（1 例 FAIL；TC-02 核心判据大面积缺） |

---

## 12. 问题类别汇总

### 12.1 归属错误（cat 1）
- `test_runtime_service.py` 从 `tests.configuration_service.runtime_config.test_energy_manager_assembly` **导入测试助手**（跨 test 模块依赖，收集/重构易碎）；`_Stack._commander_port` 类属性当实例变量用。建议助手下沉 tests/support。
- 其余文件归属 tests/energy_manager、tests/cli/deployment 与 testing.md 一致（deployment 为场景子目录，允许）。

### 12.2 违反冻结设计 / v2_23 新增架构工况无覆盖（cat 2）
| 工况（EM §10.2.1/10.2.5 新增） | 状态 | 定位 |
|---|---|---|
| 3 kW 残差 §8.8 可复算实例 | PARTIAL | `test_design_example_smoothing_residual_and_redispatch` 用等增量再分配得 33.5/46.5，与原文「A=32、B→48 复衡」路径不同且**不报告 3 kW 残差过程** |
| 输出平滑后 **P/Q 同时可行校核** | MISSING | 全 tests/energy_manager **无任何 Q 通道测试**（q_bounds 恒 None；joint_candidate.py 无测） |
| 相同设备快照比较四策略分配等价性 | PARTIAL | 五策略各自独立可复算（domain_control 参数组+allocation 矩阵），**无同快照横向对比等价断言** |
| 三个基础 LP/QP 目标与 Solver 复用 | OK | test_optimization_objectives 14 例 |
| 注册上调余量策略 | PARTIAL | registry 扩展有测；「上调余量策略」专用注册缺 |
| 模式/设备状态隔离、频率事件 | PARTIAL | 算子实例隔离+事件基线有测；跨模式积分记忆（PI/PID）无测 |
| UNKNOWN 保留原 request_id | MISSING | Commander 替身恒 accepted/settled，UNKNOWN 路径零覆盖 |
| 不自动重发 UNKNOWN 写 | MISSING | 同上 |
| PI/PID 控制律（control_law.py 含条件积分/抗饱和/输出反算） | MISSING | 全库无测 |
| 快速模式响应限值 | MISSING | 无相关测试 |
| TC-04 同事务 Hash 原子生效/失败保留旧 Hash/不混算两版/未知不兼容整份拒绝/无关 Service 不清滤波积分/RESTART_REQUIRED | MISSING | tests/energy_manager 内仅启动期装配+device_type 词表；无 Reload 生命周期测试 |
| 受理≠现场执行 | MISSING | 无「accepted 后现场未执行」区分断言 |

CLI v2_26：TC-03～07（RPC 发现代理、专属 RPC、Common 九项、网络探测、Watch 流）在 tests/cli **零覆盖**（见缺口表）。

### 12.3 未覆盖 TC/SC/异常分支（cat 3）——缺口清单
**EM**
- TC-01：PI/PID 控制律；P-Q 共同可行域与分配后联合再校核；风光储/PCS/SVG 设备类型矩阵；UR-01-E07（模式切换积分状态）、UR-02-E09（限发贡献推算）等异常单测缺；快速模式限值
- TC-02：使能/遥调在有效测量下的完整生效（test_remote_enable… **skip**）；重复事件有；非法单位/取值仅功率因数一例；受理≠执行；恢复重试完整业务流程
- TC-03：慢消费背压不阻塞控制；Gap 语义；取消；逐周期输入/中间量/设备状态/P-Q/执行结果关联；UNKNOWN 不伪成功（仅订阅隔离/撤销已覆盖）
- TC-04：**全缺**（原子 Hash 切换、旧 Hash 保留、版本混算防护、无关 Service 不清历史、RESTART_REQUIRED、配置服务不可用中的在途周期）
- TC-05：UNKNOWN request_id 保留；恢复需有效输入/权限/资源收敛（部分由 dependency_outage 覆盖）；未结清命令语义
- 非功能 §10.3：控制周期、P/Q P95/P99、规模、订阅帧率、CPU/RSS **全部无测试**

**CLI**
- TC-01：未授权拒绝+零远端写；Ctrl+C Channel/子任务收敛；单次 vs Shell 语义一致对比；重复执行
- TC-02：差量启停不重建已运行容器（需真实受管容器）；configuration 固定 DNS 无硬编码 IP 回退、换 IP 重解析；坏库不替换（现有仅 RPC 前预检）；Restore 不自动 Reload；逐模块实际 Hash/READY 报告；部分失败/权限不足/Docker 错误注入；四态 Reload
- TC-03：**全缺**（Descriptor/Reflection、NOT_DOCUMENTED、LOCAL_CONTRACT vs DISCOVERY_UNAVAILABLE、AMBIGUOUS_METHOD）
- TC-04：**全缺**（统一 call 透传、accepted vs 终局、不自动重发 UNKNOWN、非法 Any/oneof）
- TC-05：**全缺**（Common 九项含 Watch、GetConfig 实际 Hash、Reload 四态）
- TC-06：**全缺**（授权 CIDR/端口只读、越权零流量、Ctrl+C 收敛）
- TC-07：**全缺**（帧序号/Gap 保真、消费零副作用、退出无悬挂）
- 非功能 §10.3：RPC 延迟 P95/P99、Watch 帧率、探测规模、CPU/RSS **全部无测试**

### 12.4 断言不足（cat 4）
| 定位 | 问题 |
|---|---|
| `test_runtime_service.py::test_real_grpc_control_watch_and_scope_separation` | `if health not in {"READY","DISABLED"}` 使「未就绪拒控+零下发」断言在 READY 分支静默跳过，测试双向通过 |
| `test_p0_regressions.py::test_p0_optimize_iteration_limit_one_still_conserved_or_rejected` | try/except 双向接受（成功或拒绝均可） |
| `test_p0_regressions.py::test_p0_no_unexpected_type_error_from_optional_inputs` | 仅断言 isfinite，不断言数值正确 |
| `test_allocation_algorithms.py::test_design_example_smoothing_residual_and_redispatch` | 不断言平滑后残差 3 kW、不做 P/Q 再校核 |
| `test_current_cli_contract.py::test_deploy_accepts_distinct_gateway_roles…` | 仅断言无异常，无正向输出断言 |
| `test_current_cli_contract.py::test_deploy_plan_reports_only_business_services` | 当前 FAIL（真实 docker compose 拒空 service 定义） |

### 12.5 Mock 冒充真实确认（cat 5）
- `test_current_cli_contract.py` 全 mock compose/subprocess/gRPC：作为 **unit 构造/拒绝逻辑** 测试诚实；但设计 §10.1 要求「受管 Docker/Compose 本地操作语义用受控隔离环境验证」「实际进程、容器生命周期以真实受管容器验证」——**禁止**将其计为 TC-02 模块验收中容器生命周期/DNS/Reload 判据的证据。
- `test_runtime_service.py` 替身诚实（docstring 明确 stand-in），设计 §10.1 允许契约替身，不违规；但 `_RespDouble` 合成样本（固定过期时标 2026-12-07/恒 0.5）不可当真实测量证据。
- `test_deploy_all_…` mock `_configuration_ready`+`_execute_compose`：只可证明命令构造正确，不可证明差量启停语义。

### 12.6 无执行证据计入验收（cat 6）
- `test_remote_enable_and_target_with_valid_measurements`：**skip=NOT_RUN**，已诚实标注，不得计 PASS/验收分子。
- 本机实测 152P/1S/1F：`test_deploy_plan_reports_only_business_services` 失败为真；若历史验收以「全绿」计入则不成立。
- EM/CLI §10.3 非功能项设计状态均为 NOT_RUN，无任何性能测试实现。

### 12.7 同 TC 重复计数（cat 7）
同一判据被多文件重复覆盖，按 TC 汇总须去重：
- 能力不足/unmet：allocation::capacity_shortfall + domain_control::capacity_shortfall + optimization::infeasible_target + p0::optimize_saturation（4 处）
- 零权重降级/吸收：allocation::zero_weights + domain_control::zero_weight + optimization::zero_cost + p0::w10（4 处）
- 无效输入拒绝：allocation::invalid_inputs + domain_control::empty_interval + optimization::invalid_solver + p0 多例
- 统一校核拒绝：allocation::validate_allocation + algorithm_failure + registry 内循环 + p0::w15（4 处）
- 等增量/等功率收敛：allocation 策略矩阵 vs domain_control::distribution×5（部分重叠）

### 12.8 废弃测试/fixture（cat 8）
- `test_current_cli_contract.py`：`current_*` 命名被 testing.md 明文禁止（「现存旧目录仅作为尚未迁移的实际状态」）——迁移重命名，如 `test_deployment_contract.py`。
- `test_runtime_service.py`：测试助手从另一 `test_*.py` 导入、`_Stack._commander_port` 类属性 hack、`__import__("sqlite3")`/`__import__("google.protobuf…")` 动态导入——陈旧夹具形态。
- watch 两文件 `_selector` 白盒注入私有结构（`hub._listeners` 等）——生产重构即碎，建议公开测试入口。
- 未发现已废弃业务语义的死测试；skip 一例为遗留夹具工作（测量替身未完成）。

### 12.9 marker 不一致（cat 9）
| 文件 | 问题 | nodeid 数 |
|---|---|---|
| test_domain_control.py | **完全无 Scope/Objective marker** | 15 |
| test_fixed_slots.py | **完全无 Scope/Objective marker** | 7 |
| test_runtime_service.py | 缺 Objective（functional/reliability） | 6 |
| test_current_cli_contract.py | 缺 Objective | 24 |
| test_allocation_algorithms / optimization_objectives / p0_regressions / signal_pipeline / watch_isolation / watch_revoke / cli_interactive | 标 module 实为 **unit**（scope 高标） | 20+14+33+14+5+8+8=102 |
| test_runtime_service.py | real_service 可接受（EM 真实、依赖替身），建议补 mock_service 注记替身边界 | 6 |

合计 marker 问题覆盖 **154 nodeid 中 148**（仅 runtime_service 的 scope 恰当）。

### 12.10 CI 选择问题（cat 10，仅记录）
- `scripts/ci_gate.py` 的 `broad_tests` 含 `tests/cli`，且 `src/cli/` → tests/cli 映射正确。
- **`tests/energy_manager` 不在 broad_tests，也无 `src/energy_manager/` 路径映射**——EM 变更与未知路径回退均不会在 CI 跑 EM 测试，属 CI 选择遗漏（记录待治理）。
- `scripts/check_test_structure.py` 通过（未强制 `current_*` 禁令与 marker 完整性）。

---

## 13. 处置分布与证据状态

| 处置 | 例数（约） | 说明 |
|---|---|---|
| 保留 | 112 | 含 marker 修正类「保留+修 marker」 |
| 保留+修复/补强 marker | 46（并入保留时） | domain_control 15、fixed_slots 7、6 个 unit 高标文件 102 例中的代表性批次 |
| 修复 | 1+文件级 | test_deploy_plan 失败；real_grpc 条件断言；current_* 重命名；缺 Objective 补齐 |
| 补充（缺口，新测试） | ≥20 项缺口 | 见 12.3：EM TC-04 全套、PI/PID、P-Q 联合、UNKNOWN request_id、TC-03 背压/关联；CLI TC-03～07 全套 |
| 删除 | 0 | 无纯废弃测试（skip 例保留为 NOT_RUN 占位） |

证据状态：IMPLEMENTED 约 120 例；PARTIAL 约 33 例（runtime_service 6、watch_isolation 5、cli_interactive 8、current_cli_contract 24 中的核心判据缺失+1 FAIL——按判据计）；MISSING 指 TC 级缺口（未建测试），非现有 nodeid。

按 TC 计的覆盖结论（现有 tests 目录内）：
| TC | EM | CLI |
|---|---|---|
| TC-01 | PARTIAL（缺 PI/PID、P-Q 联合、残差 P/Q 再校核、快速模式） | PARTIAL（缺未授权/Ctrl+C/语义一致） |
| TC-02 | PARTIAL（遥调生效 skip、受理≠执行缺） | PARTIAL（缺差量容器/DNS/Reload/Hash 报告） |
| TC-03 | PARTIAL（隔离/撤销 OK；背压/关联/Gap/UNKNOWN 缺） | **MISSING** |
| TC-04 | **MISSING** | **MISSING** |
| TC-05 | PARTIAL（UNKNOWN request_id 缺） | **MISSING** |
| TC-06 | — | **MISSING** |
| TC-07 | — | **MISSING** |
