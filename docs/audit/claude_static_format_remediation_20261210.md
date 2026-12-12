# wind-hub 静态格式与机械性问题集中修复报告

- 执行：Claude（机械性静态修复、A3 测试修复、静态验证与记录；无功能开发）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- ChatGPT 交付 HEAD（整改基线）：`221010f39c1d91a34cc133c83190d3497703f32b`（fetch 后与远端一致，工作区干净）
- 整改提交 HEAD：`fd8dee99658dc878565e2f8e5f743792b46552ee`（58 文件 +1271/−966）
- 最终 HEAD：本报告提交（`git rev-parse HEAD`，push 后以远端为准；父提交即上行整改提交）

```ini
FORMAT_REMEDIATION = PASS
RUFF_CHECK = PASS_WITH_RECORDED_REMAINDER
RUFF_FORMAT = PASS
MYPY = REMAINDER_4_RECORDED
IMPORT_LINTER = PASS
COMPILEALL = PASS
A3_TEST_STRUCTURE = PASS
A1_RPC_BOUNDARY_TEST = PASS
BUSINESS_LOGIC_UNCHANGED = YES
FROZEN_DESIGN_UNCHANGED = YES
READY_FOR_CENTRAL_RETEST = YES
```

图例：`PASS_WITH_RECORDED_REMAINDER` = 退出码 1 但残余项均超出机械修复授权且已登记移交；
`REMAINDER_4_RECORDED` = 门禁红、4 项为交付方生产代码遗留并已登记（本阶段授权不含 mypy 业务修复）。

---

## 1. Ruff 整改前后结果

| 门禁 | 整改前 | 整改后 | RC |
|---|---|---|---|
| `ruff check src tests` | 80 errors（38 安全可修） | **1 error**（N802，见 §5 登记） | 1 |
| `ruff format --check src tests` | 54 files would be reformatted | **771 files already formatted** | 0 |

整改构成（全部机械等价，未用 `--unsafe-fixes`、未加 noqa/ignore、未动规则）：

| 手段 | 数量 | 说明 |
|---|---|---|
| `ruff check --fix`（安全自动修复） | 49 | I001 导入排序、F401 未用导入删除（无 `__init__` 再导出面）、UP035 typing→collections.abc、UP037 引号注解、B009 常量 getattr |
| `ruff format` | 54+4 文件 | 全仓自动格式化 |
| UP038 手工等价转换 | 18 处/7 文件 | `isinstance(x, (A, B))`→`A \| B`；pyproject `requires-python ^3.11`、ruff target py311 下语义等价（ruff 标 unsafe 仅因性能考量，未走 `--unsafe-fixes`，逐处人工替换） |
| SIM102 手工折叠 | 3 处/2 文件 | 嵌套 if 合并（`and` 短路等价：allocation_planner.py×2、device_config.py×1） |
| SIM105 | 1 处 | `try/except CancelledError: pass`→`contextlib.suppress`（service.py，补 `import contextlib`） |
| SIM117 | 2 处 | 嵌套 with 合并（prepare_control_e2e_supply.py、prepare_e2e_supply.py） |
| E501 | 1 处 | commander_client.py:304 docstring 机械换行（签名行经 ruff format 权威归位） |

**语义安全核查（未改变测试真实性与安全判据）**：
- 测试 diff 中断言/BLOCKED 文案/pytest.mark 全部为等价换行重排，字符串逐字保留；
  parametrize 塌缩前后参数一致（5 模块不变）。
- `redis_state.py` 的 `type(raw) not in (float, int, bool, str)` 精确类型元组未被 UP038 替换误伤（逐模式核对）。
- F401 删除仅限真实未用导入；无 `__init__.py`/公共导出面改动；无测试删除、断言放宽。

## 2. A3 P2 修复（tests/scripts/ci/test_test_structure.py）

- 保留 `scripts/check_test_structure.py` 全部严格规则（零改动，`check_test_structure.py` 对真实树 PASS 282 文件）。
- `test_accepts_functional_owner_and_scope_markers`：保留 collector 带
  `[pytest.mark.module, pytest.mark.functional]` 的入口以验证合法 marker；对
  `checker.MODULE_TEST_OWNERS` 其余 13 个模块在临时目录创建最小合法 `test_*.py` 入口。
- 新增反向参数化测试 `test_reports_module_without_dedicated_entrypoints[owner×14]`：
  逐一移除某 owner 的全部入口，断言当且仅当报告
  `module has no dedicated test entrypoints: <owner>`。
- 未在真实仓库创建任何测试入口，未放宽检查器。

**实际执行**：`pytest tests/scripts/ci/test_test_structure.py -q` → **17 passed**（含 14 反向参数项）。

## 3. A1 RPC 架构边界测试

`pytest tests/core/architecture/test_rpc_boundary.py -q` → **4 passed**。
ChatGPT 交付已将 protobuf 隔离至 `deployment/infrastructure/` 出站适配层
（ac57c6ff6），架构测试仅授权该适配层（092b4b2de）；protobuf 引用现仅存在于允许的
传输适配层（contracts/、各 infrastructure/、装配根），业务层无 wire 面。

## 4. 其余静态验证（实际退出码）

| 门禁 | RC | 结果 |
|---|---|---|
| `mypy src` | 1 | **4 errors / 3 files**（交付前基线 58/11 → 58 项已由 ChatGPT 类型修复关闭；余 4 见 §5） |
| `lint-imports` | 0 | 23 kept / 0 broken（含 "deployment 不能依赖 CLI 或其他业务服务实现"） |
| `python -m compileall -q src tests` | 0 | PASS |
| `python scripts/check_test_structure.py` | 0 | PASS（282 test files） |

## 5. 未解决问题与准确归属

| # | 位置 | 错误/问题 | 归属 | 建议 |
|---|---|---|---|---|
| 1 | `tests/scripts/ci/test_int_manifest_attestation.py:140` | N802 `GetDatabaseInfo` 应小写 | 机械不可修：该方法名镜像 gRPC Stub 接口（monkeypatch 按名注入），改名破坏接口镜像；noqa/规则豁免被本阶段禁止 | ChatGPT 裁定：显式 Protocol/别名层或规则级 per-file 配置 |
| 2 | `src/deployment/service.py:24` | mypy attr-defined：`configuration_rpc = configuration_client.configuration_rpc` 系**仅为测试 monkeypatch 保留的再导出别名**（service.py 自身走 configuration_client.verify_runtime_configuration/check_hash），属"无必要兼容实现"；且暴露 wire stub 模块于业务层（文本扫描未含 `_pb2` 故架构测试未拦） | ChatGPT 交付（ac57c6ff6 融合面） | 删除别名，测试改打 `configuration_client.configuration_rpc`；同步补 adapter 显式导出（`__all__` 或 `as` 别名） |
| 3 | `src/energy_manager/infrastructure/adapters/inbound/watch_hub.py:65` | mypy arg-type：protobuf upb/python 两种 Descriptor 类型不一致 | ChatGPT 类型修复遗留 | `cast` 或显式标注（仅类型面） |
| 4 | `src/energy_manager/infrastructure/config/runtime_config.py:439` | mypy no-redef：`mapping` 与 233 行重名 | ChatGPT 类型修复遗留 | 重命名局部变量 |
| 5 | `src/energy_manager/infrastructure/config/runtime_config.py:446` | mypy call-overload：`dict.get` 重载不匹配 `ValueType` | ChatGPT 类型修复遗留 | 修正键/默认值类型 |

既有基线（本阶段未触碰、按任务提醒继续挂账）：B2 Seed Schema 版本阻断（UNRELATED）；
Storage/Kafka 系统级 P0 未关闭；INT-001/003/004/11 真实环境阻断不变——本阶段未启动
INT/E2E、未搭建 Vendor/业务容器栈、未触碰生产数据库，仅运行 A3 与架构边界定向测试。

## 6. ChatGPT 交付面重点核查（任务 §4 清单）

| 核查项 | 结论 |
|---|---|
| protobuf 仅位于允许的传输适配层 | ✓ `configuration_client.py` 为唯一新增 pb2 面（deployment/infrastructure/ 出站适配器），架构测试 4 项过 |
| Deployment 不依赖 CLI YAML | ✓ bootstrap 解析归 CLI（`cli/main.py._bootstrap`）；deployment 层仅消费 typed `DeploymentSettings`，configuration_client 只依赖 grpc+contracts |
| 不保留无必要的兼容实现 | **1 项遗留**：service.py:24 测试缝别名（§5 #2），建议随下轮清理 |
| Mypy 类型修复没有改变运行语义 | ✓ 抽查 `82ff20de3`（REAL 校验新增 isinstance 分支为恒不触发的收窄冗余；entrypoint 分支行为逐射不变）、`f83b7d621`（±7/3 无控制流变化） |
| 各模块 import 无循环依赖 | ✓ lint-imports 23 kept/0 broken，compileall 过 |
| Ruff 修改没有改变测试真实性和安全判据 | ✓ 见 §1 语义安全核查 |

## 7. 结论

机械性整改范围内全部完成：Ruff check 80→1（余 N802 非机械可修已登记）、
Ruff format 54→0、A3 修复并补 14 项反向覆盖、A1 架构边界 4 项全绿、
mypy 58→4（4 项生产代码遗留已登记）、import-linter/compileall/结构检查全 PASS。
业务逻辑未改、冻结设计零改动。遗留 5 项（§5）全部移交 ChatGPT 集中整改。
本阶段到此停止，不开展第二轮开发或真实 INT/E2E。
