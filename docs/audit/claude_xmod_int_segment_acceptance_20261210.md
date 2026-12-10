# wind-hub XMOD 分段集成集中独立验收

- 执行：Claude（独立设计审查/静态/测试执行/证据核验/小修复）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 交付 HEAD：`39d061d08bde75eeb82995ddcb6affdf73f5bdaf`（25 提交，13 文件 +1079/-27）
- 基线：`e19247953f98ebf7ef92913d226f14da5de74f04`

```ini
FROZEN_DESIGN_UNCHANGED = YES
STATIC_CHECK = PASS
TC_NODEID_LEDGER = PASS
INT_001 = NOT_RUN
INT_002 = PASS
INT_003 = NOT_RUN
INT_004 = NOT_RUN
MULTI_PROTOCOL_PLC = NOT_RUN
REAL_INTEGRATION = NOT_RUN
REMAINING_INT_IMPLEMENTATION = YES
SYSTEM_P0_CLOSED = NO
READY_FOR_FULL_E2E = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. **13 文件审查通过**：INT 测试入口真实可收集/导入/执行（2758 全量收集、
   INT 10 nodeid 与台账逐一对应）；三协议均经**真实 Configuration DTO** 核验
   （`verify_plc_protocol` 走 GetServiceRuntimeConfig+Bearer，设备协议/启用任务/
   config_hash 三重绑定，不信 Manifest 标签）；NATS 观察为 `get_last_msg` 只读
   直读（零消费者/零 ACK）；DCEMS↔G1 单一 Modbus 通道、Commander→G2+DG 闭环
   （command_id→DG applied→DCEMS 再采集）；`config_revision` 旧契约**全清**
   （`DatabaseInfo` Proto 仅存 `config_hash`，测试全量迁移）。
2. **真实 INT 执行 BLOCKED**（环境级，无 Mock 退路）：无 `WIND_HUB_INT_MANIFEST`
   部署（fixture 级 fail-closed 实证"BLOCKED: WIND_HUB_INT_MANIFEST is required"）；
   wind-hub OCI 镜像未构建、INT 堆栈未部署；XMOD-TC-004 另受 **DCEMS Vendor
   镜像/许可不可得**（部署文档明示第三方镜像现场提供）绝对阻断。
3. **零回归**：本轮零生产代码改动；模块与系统回归 1877 项全绿（2 个既有登记
   失败 UNRELATED）；XMOD-TC-002 配置 Reload 真实回归 PASS。
4. **剩余开发缺口清单（§7）**：v2_21 表 4-1 十一组段仅覆盖 N 面子集；各 TC 的
   异常/恢复分支、INT-04/07/10/11 未实现——**不宣称全部 INT 完成**。

---

## 1. Git 基线与变更审核

### 1.1 交付变更（13 文件，全测试/工具面；`src/` 零改动）

| 文件 | 变化 | 审查结论 |
|---|---|---|
| `tests/cross_module/conftest.py` | +120 新增 | `int_manifest`/`int_segment`/`int_evidence_dir` 三夹具：manifest 为执行输入非推断部署；镜像 ID（sha256 格式）+`docker_inspect` 运行态核验；`source_sha`==HEAD；`config_hash` 64hex；run_id/project 正则；缺参与方即 BLOCKED |
| `tests/cross_module/manifest.example.json` | +472 新增 | 隔离 INT 模板（REPLACE_* 占位）；含三协议 variant、G2 任务、NATS 流/主题、Redis 键、TDengine/Storage/DCEMS 段与容差 |
| `tests/cross_module/real_nats_observer.py` | +52 新增 | `get_last_msg` 只读直读：不建消费者、不 ACK、不注入；仅解码真实 SampleBatch；数值过滤；drain 干净 |
| `tests/cross_module/real_plc_contract.py` | +58 新增 | **真实 Configuration DTO 校验**：GetServiceRuntimeConfig(Bearer)→config_hash 对 manifest、G2 设备 enabled 且 protocol==声称协议、存在 effective_enabled 任务；不信任标签字符串 |
| `tests/cross_module/test_xmod_tc_001_003_real.py` | +175 新增 | 001×[modbus/iec104/ads]+混合并发、003×[三协议]；DG StartGeneration 真源、真值×（NATS+Redis 或 TDengine+Storage RPC）全出口交叉匹配；混合组三设备/主题/键唯一、批号 3/3 唯一、30s 同窗 |
| `tests/cross_module/test_xmod_tc_004_real.py` | +147 新增 | Vendor DCEMS API→G1 事件→Commander settled→DG applied→DCEMS 反馈再采集；`protocol_ack_as_execution_proof: False` |
| `tests/scripts/ci/test_tc_nodeid_ledger.py` | +48/-x | 三协议入口登记 10 nodeid；DESIGN_TC_GAPS 清空（入口已存在；执行状态另行取证不推断） |
| `tests/contracts/test_d10_matrix_contract.py` | ±2 | `expected_revision`→`expected_config_hash` |
| `tests/e2e/conftest.py` | +22/-x | schema_version 从 manifest、config_hash 校验、INT token/项目命名空间、DCEMS DB 凭据显式化 |
| `tests/e2e/manifest.example.json` | ±3 | 同上契约同步 |
| `tests/e2e/test_control_safety.py`、`test_three_exit.py` | ±6 | config_hash 迁移 |
| `pyproject.toml` | +1 | 注册 `int_tc(id)` marker |

**误判 PASS 面排查**：真值来源为 DG `_truth(generation_id, since)`（本代际限定）；
匹配行必须同时满足**全部**观测出口（时/值/质量容差）；设备/主题/键三重唯一防
跨设备冒认；证据显式记录 `kafka_ack_is_persistence: False` 与
`protocol_ack_as_execution_proof: False`；无旁路写入路径（观察者只读）。
**旧接口/冗余**：`config_revision` 契约全清（含 Proto 面核验）；空目录
`acquisition_delivery/`/`common_rpc/` 为历史占位（P3 记录）。

## 2. 静态检查（实际退出码）

| 门禁 | 命令 | 结果 | 归属 |
|---|---|---|---|
| Ruff check | `ruff check src tests` | 67 errors | 全 `src/energy_manager/*` 历史债；本轮 0 |
| Ruff format | `ruff format --check src tests` | 42→**37**（本轮 5 交付测试文件已收敛） | 历史债 37 |
| Mypy | `mypy src` | 58 errors/11 files | 既有基线 |
| Import-linter | `lint-imports` | 22 kept/0 broken | PASS（exit 0） |
| Compileall | `compileall -q src tests` | exit 0 | PASS |
| Proto | `generate_rpc.py --check` | exit 0、contracts/ 零 diff | PASS |
| 测试结构 | `check_test_structure.py` | PASS（276 文件） | PASS |
| 全量收集 | `pytest tests/ --collect-only -q` | **2758 tests collected** | PASS |
| TC 台账 | `pytest tests/scripts/ci/test_tc_nodeid_ledger.py` | **3 passed** | PASS |

## 3. INT 执行证据（真实环境判定）

### 3.1 环境供给核查

| 供给 | 状态 |
|---|---|
| `WIND_HUB_INT_MANIFEST` | **缺失**（env 无；/tmp 无部署产物） |
| wind-hub OCI 镜像 | **未构建**（`deploy/Dockerfile` 可构建但需 poetry 依赖链与发布流程；`build_release.py --image` 需已构建镜像） |
| INT 堆栈（Configuration/G2+DG/Collector/NATS/Sink/Redis/Kafka/Storage/TDengine/G1/Commander） | **未部署**（deploy/ 无 INT 专用编排；compose.yaml 为 Ubuntu 运维发布流程） |
| DCEMS Vendor 镜像与许可 | **不可得**（部署文档明示"第三方镜像不打包，需现场另行准备"） |
| `tests/cross_module/manifest.example.json` | 模板就绪（REPLACE_* 占位，须真实部署填充） |

### 3.2 阻断语义实证（fail-closed，零 Mock 路径）

```text
$ pytest tests/cross_module/test_xmod_tc_001_003_real.py::test_xmod_tc_001_real_plc_collector_nats_sink
ERROR at setup of ...[modbus]    BLOCKED: WIND_HUB_INT_MANIFEST is required for real INT
ERROR at setup of ...[iec104]  BLOCKED: WIND_HUB_INT_MANIFEST is required for real INT
ERROR at setup of ...[ads]     BLOCKED: WIND_HUB_INT_MANIFEST is required for real INT
（10 个 INT nodeid 全部同语义 BLOCKED；fixture 级拒绝，无替代执行路径）
```

### 3.3 分段独立裁决

| INT/TC | 入口/台账 | 执行 | 裁决 | 阻断 |
|---|---|---|---|---|
| INT_001（XMOD-TC-001：DG→G2→Collector→NATS→Sink，三协议+并发隔离） | 4 nodeid 登记 ✓ | 未执行 | **NOT_RUN** | 无 INT 部署栈 |
| INT_002（XMOD-TC-002：Configuration→显式 Reload） | 2 nodeid ✓ | **已执行** | **PASS** | —（`test_configuration_mutation_activates_only_after_explicit_reload`、`test_restart_required_error_maps_to_restart_outcome` 真实配置服务绿） |
| INT_003（XMOD-TC-003：Sink→Kafka→Storage→TDengine，三协议） | 3 nodeid ✓ | 未执行 | **NOT_RUN** | 无 INT 部署栈 |
| INT_004（XMOD-TC-004：DCEMS→G1→Commander→G2+DG，三协议） | 3 nodeid ✓ | 未执行 | **NOT_RUN** | 无 INT 部署栈 + **DCEMS Vendor 镜像/许可不可得（硬阻断）** |

**MULTI_PROTOCOL_PLC = NOT_RUN**：三协议并发隔离入口（mixed）与参数化入口就绪、
台账绑定完整，但真实并发运行需活栈。

## 4. 模块与系统回归（§6 任务）

| 命令 | 结果 |
|---|---|
| `pytest tests/cross_module/configuration_runtime tests/contracts tests/scripts` | 449 passed / 1 xfailed / **2 failed（均既有登记 UNRELATED：OEM 地址漂移、Seed 1.0.0 release 阻断）** |
| `pytest tests/configuration_service tests/cli tests/storage_service -m "not docker and not real_service"` | **434 passed / 18 skipped（NOT_RUN 卷）** |
| `pytest tests/sink_service tests/industrial_gateway tests/collector tests/commander tests/data_generator tests/energy_manager` | **994 passed / 0 failed** |

**专项确认**：
- Storage 历史恢复与 Offset 语义：本轮 `src/` **零改动**（`git diff --name-status … -- src/`=0）+ 328 模块回归绿。
- G1 Modbus 读写同一 Gateway：004 测试唯一 `ingress=segment["gateway_g1"]` 贯穿写事件与反馈；gateway 模块绿。
- G2+DG 执行/反馈可关联：004 链 `request_id→command_id→DG APPLIED(effective_step>0)→DCEMS 反馈再采集` 断言闭合。
- EM/DCEMS 并行替代：零改动 + EM/Commander 测试绿。
- E2E Manifest config_hash：`DatabaseInfo{schema_version,database_size_bytes,ready,config_hash}`（Proto 无 config_revision）与 e2e/INT 夹具断言一致。

## 5. 三协议覆盖与混合运行

设计面（入口+台账+夹具）覆盖：
- 001/003/004 各 `@pytest.mark.parametrize("protocol", ["modbus","iec104","ads"])`，与
  `int_segment["protocols"]` 的 modbus/iec104/ads 强制集合、`real_plc_contract` 的
  DTO 协议核验三方一致；
- mixed 并发组：三设备/三 NATS 主题/三 Redis 键唯一性断言（防别名冒认）、
  30s 同窗采样、三批号唯一。
**实际混合运行：NOT_RUN**（活栈阻断）。

## 6. 剩余开发缺口（不得宣称全部 INT 完成）

对照 v2_21 表 4-1（11 执行组）与 10.2.x（N/E/R 三维）：

| 缺口 | 内容 |
|---|---|
| G-1 | XMOD-TC-001/003/004 的**异常（E）与恢复（R）分支**全部未实现（本轮仅 N 面）；按 v2_21"全部分段与正常/异常/恢复独立断言完成后才可以给该 TC 判 PASS"，三 TC 连 PASS 资格都未齐 |
| G-2 | INT-04（Sink→Redis→EM）无 INT 入口（归 E2E-TC-006 组） |
| G-3 | INT-07（EM→Commander 逐机 P/Q/授权/UNKNOWN）无 INT 入口（E2E-TC-006 组） |
| G-4 | INT-10（受控切换/失权/同设备双主冲突/Fencing）无 INT 入口（E2E-TC-007 组） |
| G-5 | INT-11（RPC 互操作九项 Common/权限/错误）仅 contracts 面部分覆盖，无专门分段入口 |
| G-6 | INT-02/03/06/08 的 E/R 分支（NATS 异常与恢复、存储 UNKNOWN/重放、Commander 拒绝面、G2 执行失败反馈）未实现 |
| G-7 | 部署侧：INT 堆栈编排/一键供给与 manifest 签发流程（D12 类运维供给）未提供 |

## 7. 新发现缺陷与责任归属

| # | 级别 | 内容 | 归属 |
|---|---|---|---|
| 1 | P3 | `tests/cross_module/acquisition_delivery/`、`common_rpc/` 空目录残留（历史占位） | ChatGPT（可随实现落文件或删除） |
| 2 | P3 | manifest.example.json 的 `project` 示例值 `windhub-int-business-prod` 与 `_PROJECT` 正则兼容但与"唯一隔离 run"实践建议用 run 专属名 | 记录 |
| 3 | P2 | INT 执行环境（镜像构建/堆栈编排/manifest 签发）无自动化供给——每次执行依赖人工运维（放大 BLOCKED 频率） | ChatGPT/系统级（建议 release 流程扩展 INT compose+supply 脚本） |
| 4 | P0 | 跨主机归属/集群身份静态不可证（前轮在档，本轮未触碰） | 系统级（保持 NO） |

## 8. 未执行项目及具体阻断

| 项目 | 阻断 |
|---|---|
| XMOD-TC-001/003/004 真实执行（含三协议混合） | WIND_HUB_INT_MANIFEST 缺失：无 wind-hub OCI 镜像、无 INT 部署堆栈、无签发 manifest；fixture 级 BLOCKED 实证 |
| XMOD-TC-004（额外） | DCEMS Vendor 镜像与许可不可得（第三方，部署文档明示现场提供）——即使 INT 堆栈齐备亦阻断 |
| 全部 E/R 分支 | 未实现（G-1/G-6） |
| 600s 容量/完整 E2E | 属 E2E-TC 组，依赖上述供给 + P0 归属 |

## 9. 下一轮生产代码整改清单（交 ChatGPT）

1. **实现 v2_21 的 E/R 分支**（G-1/G-6）：001（协议断链/身份冲突/恢复）、003
   （Kafka/Storage UNKNOWN 与重放/Offset 边界）、004（Commander 拒绝/失权/执行失败）、
   002（Reload 失败保留）；每分支独立 N/E/R 断言与证据。
2. **补齐 INT-04/07/10/11 入口**（G-2..G-5）并绑定台账。
3. **INT 供给自动化**（G-7/P2-3）：release 流程扩展 INT compose、三协议 G2 任务/
   DG 场景自动注入、manifest 签发（image id/config_hash/run_id 自动核对）。
4. **P0 归属最小设计变更**（前轮已提）：连接后 cluster id 入归属键或部署权威租约
   注册表——需设计变更授权。
5. 空目录清理（P3-1）。

## 10. 准入裁决

- **REAL_INTEGRATION = NOT_RUN**：入口/台账/夹具/防误判设计全部就绪且审查通过，
  但真实执行被环境供给阻断（无活栈；DCEMS 硬阻断）。
- **REMAINING_INT_IMPLEMENTATION = YES**：§6 七项缺口在册。
- **READY_FOR_FULL_E2E = NO**（先分后总之"分"未实际执行过）。
- **PRODUCTION_READY = NO**；**SYSTEM_P0_CLOSED = NO**。
