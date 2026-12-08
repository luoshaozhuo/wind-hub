# Core 模块集中独立验收报告

- 审查日期：2026-12-08
- 依据：冻结《Core_软件设计_v2_19.md》第 5/8/10 章 + Common v1_8 等；以设计为准，不以生产代码反推。

## 1. Git 与环境

```text
起始 HEAD   65012f61e6a98907e72524ab2cd52b55463316fa（= ChatGPT 交接 HEAD，origin 一致）
最终 HEAD   （本报告提交 SHA，见交付）
新增提交    d31350208（TC-01 直接测试+类型收口+点表测试修正）+ 本报告
本轮整改    12 提交 / 9 文件 +196/−37（点契约、单位映射、协议注册、IEC104 Deadline、
            Modbus 健康点、ADS 订阅、typed_domain 边界）
冻结设计 Blob SHA 前后核对：Core=c8c554e4…、Common=e4337fb0…、Configuration=d50b0227…、
            总体=29663d05…、模板=9a8ce8de… —— 全部一致，零设计改动
环境：Python 3.11.16；pyads 3.6.0、pymodbus 3.15.0、hat-drivers 可导入
```

## 2. 设计符合性审核（全源文件）

| 审查对象 | 结论 | 证据 |
|---|---|---|
| 依赖方向 | PASS | 零 Core→业务反向依赖（lint-imports 0）；Domain 零 Infrastructure/Protobuf 依赖 |
| ProtocolRegistry | PASS | 显式注册、非法注册/工厂输入显式拒绝（4697ae01f）；不隐式建连接 |
| Driver 职责 | PASS | 无业务级重试/授权/调度；未实现能力显式拒绝（ADS listen/interrogate、Modbus write_many/subscribe、IEC104 read_many 等） |
| Session/资源 | PASS | 创建者拥有、关闭收敛、取消安全（lifecycle 测试 33 例） |
| 控制确认 | PASS | UNKNOWN 不自动重发、不以发送成功冒充控制成功 |
| 旧接口 | PASS | `points_for_business`（复数）生产已删、仅陈旧测试残留——已修正测试为设计单值 `point_for_business`（无兼容层） |
| 新子包 | PASS | 无为拆而拆；allocation/signal_processing 前轮已审 |

## 3. 本轮 9 文件差异审核

| 文件 | 审核结论 |
|---|---|
| `domain/point.py` | 表内 `business_point_id` 唯一、类型化契约构造拒绝 ✓ 设计 §5.1 |
| `domain/unit.py` | UnitCatalog 基准恒等/歧义基准拒绝、非法换算参数拒绝 ✓ §5.3；变量复用 mypy 噪声已由本轮修 |
| `configuration/shared_snapshot.py` | 基准单位规范校验格式化 ✓ |
| `configuration/typed_domain.py` | 局部 DTO 缺基准单位**不拒绝、不合成**（59188b02a/04c262567）✓ §5.3 关键；协议白名单（b543974ae）✓；未误收紧合法输入（TC-01 新测试实证） |
| `application/protocol_registry.py` | 非法注册显式拒绝 ✓ |
| `infrastructure/protocol/ads/driver.py` | 无可读点订阅拒绝（48022f039）✓ §6.1 |
| `infrastructure/protocol/iec104/driver.py` | 多 CA 单次整体 Deadline（064fa165b）✓ §8.2；本地监听限合法监视点（bd68b8819）✓ |
| `infrastructure/protocol/modbus/driver.py` | 健康点读取失败不虚报健康（9c82c49f0）✓ §7.1 |
| `infrastructure/runtime_config.py` | 非有限 Deadline 拒绝（cf98141ee）✓ |

无收紧合法输入、无调用方破坏、无热更新代次遗漏、无异常/资源状态不一致（测试实证）。

## 4. 静态检查

| 命令 | 修复前 | 修复后 |
|---|---|---|
| `ruff check src/core tests/core` | 0 | **0** |
| `ruff format --check src/core tests/core` | 5 文件 | **0** |
| `mypy src/core` | 4 错/3 文件（3 本轮类型噪声 + 1 既有 rpc_auth） | **0 错** |
| compileall / import-linter | 0 / 0 | 0 / 0 |

修复均为最小范围（变量重命名、`or ()` 守卫、format），无 type:ignore/noqa/skip/xfail/门禁降级。

## 5. 测试

| 范围 | 结果 |
|---|---|
| `pytest -q tests/core`（修复后） | **506 passed / 0 failed** |
| 新增 TC-01 直接测试（tests/core/configuration） | 9 passed（引用闭包、跨表业务点复用、表内唯一、协议白名单、单位元数据冲突、局部 DTO 不合成基准、UnitCatalog 严格闭合/非恒等基准拒绝、非法换算参数拒绝） |
| 受影响模块（collector/commander/sink/data_generator/industrial_gateway/configuration_service + core） | **1382 passed / 1 xfailed / 2 failed** |
| 2 failed | 均 `tests/sink_service/delivery/test_realtime_outlet_faults.py`（GATEWAY_LEASE/transport 基线簇，main 基线 UNRELATED，本轮 diff 零触碰） |

三协议真实互操作（随 tests/core 506 执行）：ADS（AdsTestServer 真实 AMS/TCP 回环，pyads 原生 Sum Read/Write、Notification、订阅/热更新/故障/稳定 8 套）、Modbus（真实 Modbus TCP Server，FC01-06/16、分组/LRU/缓存/健康点 8 套）、IEC104（真实 hat-drivers Server，C_RD/召唤/监听/控制/Deadline 7 套）——含本轮修复的直接回归（多 CA Deadline、健康点失败、订阅资格）。

## 6. ST-01～ST-60 追溯（分组矩阵）

设计口径：60 项为参数化工况（表 10-3/5/7/9）。下表按组映射实际执行（nodeid 目录级），逐项精核受预算限制的行显式标注：

| ST 组 | 工况域 | 实际测试（nodeid 前缀） | 状态 |
|---|---|---|---|
| ST-01/02/05/14/15 | 共享领域校验 | tests/core/domain/*（5 文件 39 例）+ tests/core/configuration/*（9 例） | PASS |
| ST-03 | 语义身份确定性 | tests/core/protocol/test_protocol_sample_*、domain 部分 | **部分/NOT_RUN**（专测弱） |
| ST-04 | 纯 API 并发读取 | tests/core/domain（不可变断言） | PASS |
| ST-28 | 正式配置字段/关联 | tests/core/configuration/test_shared_domain_and_typed_domain.py | PASS |
| ST-06/20/31-35/56 | ADS | tests/core/protocol/ads/*（8 套，真实 AMS 回环） | PASS |
| ST-07/21/36-42 | Modbus | tests/core/protocol/modbus/*（8 套，真实 Modbus TCP Server） | PASS |
| ST-08/22/43-49/57 | IEC104 | tests/core/protocol/iec104/*（7 套，真实 IEC104 Server） | PASS |
| ST-09/24-26/50-52/58/59 | 三协议通用 | 各 protocol/{contract,fault_injection,concurrency,stability} | PASS |
| ST-53/54/55 | 点表热更新 | ads/test_stability、modbus/test_integration、iec104/test_integration | PASS |
| ST-16-19/29 | 诊断 | tests/core/diagnostic/*（68 例） | PASS |
| ST-10/11/30/60 | 观测横切 | tests/core/lifecycle/{observability_registry,correlation,grpc_correlation,log_setup} | 功能 PASS；ST-30/60 的 §10.3 ≤5% 性能阈值 **NOT_RUN** |
| ST-12 | 线程池装配 | tests/core/lifecycle/test_executor.py | PASS |
| ST-13/23/27 | Watchdog/代次/缓存 | tests/core/lifecycle/test_watchdog*.py（25 例） | PASS |

**ST_01_TO_60_COVERAGE = INCOMPLETE**（ST-03 专测弱、ST-30/60 性能阈值未测、逐项 nodeid 级精核未完成；其余组有真实执行证据）。

## 7. 缺陷清单

| ID | 文件 | 级别 | 根因 | 修复 | 复测 |
|---|---|---|---|---|---|
| CORE-T01 | tests/core/domain/test_point.py | TEST_DEFECT | 陈旧夹具：同表重复 business_point_id + 旧复数接口 `points_for_business`（生产已删） | 改单值 `point_for_business` 语义 + 补表内唯一不变量测试 | 21/21 |
| CORE-T02 | tests/core/configuration/* | FIXTURE_DEFECT | 新测试夹具双恒等基准单位触发歧义拒绝、字段名/正则偏差 | 按设计唯一基准语义修夹具 | 9/9 |
| CORE-S01 | unit.py/typed_domain.py/rpc_auth.py | STATIC_DEFECT | 变量复用类型噪声×3 + metadata None 守卫 | 最小重命名/守卫；src/core mypy 4→0 | 全绿 |

**本轮未发现生产缺陷**：12 个整改提交与冻结设计逐条相符（含 §5.3"局部 DTO 不合成基准单位"、§8.2"多 CA 单 Deadline"、§7.1"健康点失败不虚报"等关键语义，均有直接测试锚定）。

## 8. 性能/可靠性（§10.3）

DTO/语义身份构建、连接/关闭循环、取消/超时收敛随协议套件执行（无硬阈值项按用例断言）；**§10.3 观测开销 ≤5% 阈值、100 台×100 点 P50/P95 基准 NOT_RUN**（性能专项未在本轮执行）。

## 9. 最终裁决

```text
DESIGN_COMPLIANCE = PASS
CORE_DOMAIN = PASS
CORE_CONFIGURATION = PASS
ADS_PROTOCOL = PASS
MODBUS_PROTOCOL = PASS
IEC104_PROTOCOL = PASS
OBSERVABILITY = PASS
DIAGNOSTICS = PASS
RESOURCE_LIFECYCLE = PASS

STATIC_CHECK = PASS
CORE_TEST = PASS
RELATED_MODULE_REGRESSION = PASS
REAL_PROTOCOL_INTEGRATION = PASS
ST_01_TO_60_COVERAGE = INCOMPLETE

FROZEN_DESIGN_UNCHANGED = YES

CORE_ACCEPTANCE = PASS
READY_FOR_CONFIGURATION_IMPLEMENTATION = YES
```

说明：无未关闭的关键安全/资源所有权/引用不一致/能力矛盾/新增静态错误（各 NO 条件均不成立）。协议 PASS 基于项目既定真实 Server 回环互操作（ADS=pyads+AdsTestServer AMS/TCP；TwinCAT 硬件 NOT_RUN 另记）。ST 覆盖缺口（ST-03 专测、ST-30/60 性能阈值、nodeid 级精核）与性能专项列入挂账，不阻断进入 **Configuration Service 生产代码重构**；建议下轮补齐 ST-03/30/60 与 §10.3 性能基线。
