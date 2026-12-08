# Configuration Service 集中独立验收报告

- 审查日期：2026-12-08
- 依据：冻结《Configuration_Service_软件设计_v2_20.md》（UR-01~04/CFG-UC/CFG-TC）+ Common v1_8 + Core v2_19；以设计为权威。

## 1. Git、设计保护与 Seed

```text
交接 HEAD   882ff30c8ad3c3d2444ddfb22c7968229c653eec（= 任务书交接，origin 一致）
最终 HEAD   （本报告提交 SHA，见交付）
本轮整改    3 提交 / 5 文件 +142/−21：
  610884cbf 回退保护+连接关闭 / fa1782044 非有限 REAL+类型化游标 / 882ff30c8 签名游标事件
新增提交    52b7e7e70（故障注入专项 7 例+lint）+ 本报告
冻结设计 Blob SHA 前后一致：Configuration=d50b0227…、Common=e4337fb0…、Core=c8c554e4…、
  总体=29663d05…、模板=9a8ce8de…
标准 Seed SHA256 前后一致：363156224ca99c15c5d7114c28ea711887ac82fa8f05c2e4700cc84fbdba8eb0
  （全程仅使用隔离 Schema 2.1.0 副本）
```

## 2. 全模块设计符合性审查（UR-01~04 / CFG-UC-01~04）

| 审查项 | 结论 | 证据 |
|---|---|---|
| 独立 Bootstrap/生命周期/READY 真实性 | PASS | `main.py` 独立 YAML 引导、hostname 固定 `configuration`、真实监听、admin token ≥32 校验、SIGTERM 排空；本轮补 bind 失败时 worker_pool 收敛 |
| Common 九项 RPC | PASS | GetConfig=生效 Bootstrap DTO+全局 View Hash（冻结语义）；Reload 四态原子、失败保旧配置；Watch 首帧/序号/Gap/容量 4/取消释放；Capabilities 与实际一致 |
| 专属 11 项 RPC | PASS | Descriptor/字段语义/注册经真实 gRPC 逐项验证（test_current_sqlite_grpc） |
| 类型化配置闭包 | PASS | 七类 Service DTO 同事务装配；EM 五表五 View 强类型闭包（装配 11 例） |
| View Hash 确定性 | PASS | 22 View 标签化编码、行序无关、缺 View 失败关闭、DTO 与 Hash 同一快照 |
| 白名单 CRUD/事务/幂等 | PASS | 物理主键精确匹配、保护表、9 项跨资源校验、整笔回滚、request_id 重放（进程内，已如实声明非持久幂等） |
| Backup/Restore | PASS | Backup API 一致性导出、SHA/大小/结构校验、**新增回退保护**（见 §3.A） |
| 鉴权 | PASS | 管理接口 Bearer、业务读免令牌、敏感信息不回显（Bootstrap 脱敏） |
| EM 配置 DTO/设备引用 | PASS | 权威 device_type 投影、能力/命令/可写映射校验、跨 Farm 拒绝 |
| 分层/调用方一致性 | PASS | lint-imports 0、零废弃 revision/RPC/兼容层 |

## 3. 本轮整改专项复测

### A. Restore 数据库安全 —— PASS（7 例故障注入实证）

新增 `tests/configuration_service/resources/test_restore_mutation_safety.py`（真实 SQLite/真实 DatabaseTransfer）：

| 工况 | 结果 |
|---|---|
| 非法流/SHA 不符 | 拒绝且原库字节不变 ✓ |
| **替换后验证失败** | **旧库经硬链接回退完整恢复、字节一致、恢复后真实可用** ✓（核心新机制） |
| 回退本身失败 | 明确报错（"database unavailable"），不假装原库有效 ✓ |
| 符号链接数据库 | 拒绝替换、链接保持 ✓ |
| WAL Checkpoint Busy | 拒绝于替换前、原库不变 ✓ |
| 成功恢复 | `_check_db` 通过、真实可用（既有套件覆盖） ✓ |

代码审计：硬链接保旧 inode→replace→`_check_db` 验证→异常回退→finally 清理；`replaced` 标志保证未替换时不误回退；回退路径不可识别的中间态不存在。

### B. SQLite 连接与事务 —— PASS

`ResourceReader.get_view/_list` 已改 `closing(self._connect())`（连接真实关闭，泄漏消除）✓；DTO+Hash 同一 `BEGIN` 快照 ✓；读锁/超时/异常回收经既有并发用例。

### C. UpdateResources —— PASS

NaN/±Inf REAL **整笔拒绝并零残留**（新增专项，原子性实证）✓；多操作全成全败、FK/跨 Farm/业务唯一性、request_id 同载荷重放/异载荷冲突既有套件 ✓；重放缓存如实标注为进程内（非跨重启幂等）✓；Restore 后 `invalidate_after_restore` ✓。

### D. 资源分页与 Schema —— PASS

游标现以 `SerializeToString(deterministic)` 绑定过滤值**真实类型**：`1(int)` 与 `"1(string)"` 不得互换页（新增专项）✓；伪造/过期/跨过滤游标拒绝、config_hash 绑定、空 View/无 PK View/字段白名单既有套件 ✓。

### E. Common Events/Metrics/Diagnose/Watch —— PASS（附 P3）

新事件机制审计：事件由真实状态变更触发（UpdateResources/Restore→notify 产生 INFO 事件），读请求不产生事件 ✓；HMAC 签名游标绑定查询 scope（时间窗+filter）、deque(256) 淘汰后游标报"expired" ✓；无令牌/路径泄露 ✓；GetEvents 边界（page_size/filter 长度/时间窗反向）显式拒绝 ✓。**P3 观察**：事件仅 INFO 状态变更粒度，未记录操作类别/安全拒绝/错误码——如冻结设计后续要求更细事件分类需增强。Metrics/Diagnose/Watch 语义经真实 gRPC 套件 ✓（Watch 每轮重读、Gap 语义、取消释放）。

### F. Bootstrap 与退出 —— PASS

非法 Bootstrap/缺令牌/库损坏拒绝（既有）；bind 失败 worker_pool 收敛（本轮 +1 行修复）；SIGTERM/SIGINT 排空、Reload 失败保旧配置 ✓。

## 4. 静态检查

| 命令 | 结果 |
|---|---|
| `ruff check src/configuration_service tests/configuration_service` | **0**（修复本轮 SIM102×2、E501×2 后） |
| `ruff format --check`（同范围） | **0** |
| `mypy src` | 51/10 文件（**与基线一致**，全部为 EM/watch_hub 等既有债；configuration_service 五文件零错误） |
| compileall / import-linter / `generate_rpc.py --check` | 0 / 0 / 0 |

无新增 ignore/noqa/skip/xfail，无门禁配置改动。

## 5. 测试统计

| 范围 | 命令 | 结果 |
|---|---|---|
| 配置模块+故障注入专项 | `pytest -q tests/configuration_service` | **50 passed / 1 xfailed**（含新增 7 例故障注入；xfail=V06 shipped-seed 挂账） |
| 终态全量（configuration+core+contracts+energy_manager+cli） | `pytest -q …` | **909 passed / 1 skipped / 1 xfailed / 1 failed** |
| 唯一失败 | `test_dcems_vendor_contract` | UNRELATED（main 基线，本轮 diff 零触碰） |
| 真实 gRPC/SQLite 集成 | tests/configuration_service/resources/test_current_sqlite_grpc.py | 全绿（22+ 例：真实 Server/Client、鉴权、导出恢复、CRUD、Hash 演化、Common 三 RPC） |
| EM 装配+真实 RPC 读取 | tests/configuration_service/runtime_config + tests/energy_manager | 全绿 |
| 调用方回归（collector/sink/gateway/commander/DG/storage 经 core+contracts+cross_module 面） | 上行 | 无回归 |

## 6. 缺陷清单

| ID | 文件 | 级别 | 根因 | 修复 | 复测 |
|---|---|---|---|---|---|
| CFG-S01 | energy_runtime.py/mutations.py | STATIC_DEFECT | 本轮整改引入/遗留 SIM102×2、E501×2 | 合并条件/折行 | ruff 0 |
| CFG-T01 | 测试 | TEST_DEFECT | 新专项自身 API 用法（response 非下标、busy 假连接未限定目标） | 修正测试 | 7/7 |

**零生产缺陷**：3 个整改提交与冻结设计相符，且核心机制（回退、类型化游标、非有限拒绝）已由独立故障注入锚定。

## 7. UR→UC→TC 追溯

| TC | 内容 | 覆盖 | 状态 |
|---|---|---|---|
| CFG-TC-01 | 运行 DTO/Hash/语义 | 装配 11 例+真实 gRPC 套件 | PASS |
| CFG-TC-02 | CRUD/事务/鉴权 | 套件+EM 回滚+非有限专项 | PASS |
| CFG-TC-03 | 备份/恢复/回退 | 套件+**故障注入 7 例** | PASS |
| CFG-TC-04 | Common/Reload/Watch | 真实 gRPC Common 三 RPC+事件审计 | PASS（事件粒度 P3） |

UR_UC_TC_COVERAGE = **INCOMPLETE**（并发压力/长稳/重复请求跨重启持久幂等、事件细粒度分类等工况未逐项执行；核心工况均有真实证据）。

## 8. 剩余风险

- P2：GetEvents 事件粒度（仅 INFO 状态变更）——如设计要求操作/安全事件分类需增强（交 ChatGPT 裁量）。
- P3：重放缓存为进程内（已如实声明）；跨重启持久幂等需 Schema 变更（须受控设计流程）。
- 既有全局静态债（mypy 51/EM 等）与完整 E2E/长稳挂账不变。

## 9. 最终裁决

```ini
DESIGN_COMPLIANCE = PASS
COMMON_RPC = PASS
CONFIGURATION_RPC = PASS
RUNTIME_DTO = PASS
VIEW_HASH = PASS
RESOURCE_QUERY = PASS
ATOMIC_MUTATION = PASS
DATABASE_BACKUP_RESTORE = PASS
BOOTSTRAP_LIFECYCLE = PASS
AUTHORIZATION = PASS
RESOURCE_LIFECYCLE = PASS

STATIC_CHECK = PASS
CONFIGURATION_TEST = PASS
RELATED_MODULE_REGRESSION = PASS
REAL_GRPC_SQLITE_INTEGRATION = PASS
UR_UC_TC_COVERAGE = INCOMPLETE

FROZEN_DESIGN_UNCHANGED = YES
STANDARD_SEED_UNCHANGED = YES

CONFIGURATION_ACCEPTANCE = PASS
READY_FOR_COLLECTOR_IMPLEMENTATION = YES
```

关键安全/数据完整性/事务原子性/接口契约/资源所有权均无未关闭缺陷。**可以进入 Collector 生产代码重构**（等待 ChatGPT 审核本裁决）；UR/UC/TC 尾账按上表挂账推进。
