# wind-hub R4–R8 验收后整改集中复测报告

日期：2026-12-04。执行：Claude Code 独立复测（静态、测试建设、小范围修复）。
生产整改由 ChatGPT 完成后统一验证。状态使用 PASS / FAIL / BLOCKED / NOT_RUN。

## 0. 总裁决

**READY_TO_MERGE = NO**（唯一未关闭项为完整 E2E 环境阻塞，见 §7；若最终合并裁决
接受 E2E 由独立合格实栈补验，则其余全部适用项已通过）

## 1. 基线与最终 SHA

| 项 | 值 |
|---|---|
| 目标源码 SHA（基线） | `f608892755cd1c0a7212b4d7bdcca5635944d3ab`（核验一致，工作树干净） |
| ChatGPT 整改面 | 9 提交（`7d5602532` Modbus 出口接线 → `f60889275` 质量/非有限值拒绝）：Modbus 目标接线、三簇死码删除、request_ip 移除、contract marker 清理、2 份设计文档对齐 |
| 本轮提交 | 见 §8（测试建设 + 静态修复 + 本报告） |
| 分支 | `refactor/r4-r6-cleanup-closure-20261203`（不建 PR/不合并/不 rebase/不 force push/不改 Vendor） |

## 2. 生产整改验证（§1 Modbus 实时目标）

测试证据：`tests/sink_service/modbus/`（27 测试，**全部经真实 AsyncModbusTcpClient
读写真实 pymodbus TCP Server**，零 Mock）。

| 验证点 | 结果 | 证据 |
|---|---|---|
| 基于真实 Configuration Runtime DTO 构造 Modbus Delivery | PASS | `modbus_dto.py` 组装完整 `ServiceRuntimeConfigResponse`（sink oneof：service/farm/broker/targets/deliveries/point_tables/devices+service_parameters），`CurrentSinkRealtime` 成功消费 |
| ModbusOutput 正确初始化并实际启动 TCP Server | PASS | `test_modbus_delivery_from_runtime_dto_starts_a_real_server`：真实客户端连接并 FC3 读回 |
| float32_be、Unit ID、寄存器映射、质量码、字序 | PASS | `test_float32be_word_order_quality_codes_and_register_mapping`：-12.5 → [0xC148,0x0000]（大端字序）、p1@0-1/p2@2-3、质量寄存器 good=0/bad=1/uncertain=2；错误 Unit ID → ExceptionResponse(2) |
| 真实 Modbus 客户端读取 | PASS | 全部断言经 `AsyncModbusTcpClient`；写请求（FC6）→ ExceptionResponse(1=非法功能)；未映射区读 → (2=非法地址) |
| 实时更新、重复、过期、非法质量、非有限值 | PASS | 更新覆盖旧值；重复仅镜像可读期确认、到期后仅结算不计输出；乱序不回滚；同刻冲突身份拒绝；镜像过期后客户端读拒；NaN/inf/bool/`not_collected` 拒绝且镜像不被污染 |
| 同目标共享 Writer、无重复端口绑定 | PASS | `test_shared_target_writer_is_constructed_once_across_deliveries`（双 Delivery 单 writer）+ `test_repeated_open_binds_the_socket_exactly_once` |
| 寄存器重叠、越界、非法配置拒绝 | PASS | 值/质量区间重叠、65536 越界、错误 value_encoding/quality_encoding/quality_codes、缺 quality_register_start、无启用源点、未知 target_type 全部 ValueError |
| 启动失败回滚、正常停止、资源释放 | PASS | `test_modbus_lifecycle.py`（reliability）：端口占用 → RuntimeError、close 安全、释放后重启成功、close 后端口可再绑定 |
| 原 Redis、Gateway、Kafka 输出不回归 | PASS | `test_redis/gateway_realtime_dispatch_is_unchanged`（writer 类型与参数不变）+ `test_reliable_kafka_delivery_parses_unchanged_and_realtime_kafka_is_refused` + 全量回归（§4） |

质量/非有限值加固（`f60889275`）被 `test_invalid_quality_and_nonfinite_values_never_corrupt_the_image`
实证：拒绝发生在镜像写入之前，先前值与质量码保持不变。

## 3. 清理验证（§2）

- **死码删除零残迹**：`CommanderDiagnostics/TcpProbe/DiagnosticReport/DiagnosticStep/
  TcpProbePort/request_ip/_request_ip/DG Diagnostics` 在 src/tests/scripts/deploy 全仓
  **零引用**（含动态加载与配置名检索）。
- 无导入错误（compileall+全量测试通过）、无功能退化（§4 回归）、无无效兼容实现。
- **contract marker 清理**：`PytestUnknownMarkWarning` 清零；收集期单范围×单目标校验
  保持（2165 项 exit 0）；`tests/core/protocol/conftest.py` 的 "contract" 仅为协议套件
  文件名映射键，非退役 marker。

## 4. 集中静态检查与全量回归（§4）

静态门禁（最终树）：

| 门禁 | 结果 |
|---|---|
| Ruff check | **PASS**（本轮新文件 48 项格式问题已修：E501×45 隐式拆行、I001、F401） |
| Ruff format --check | **PASS**（634 files already formatted） |
| mypy strict | **PASS**（302 files 零错误；顺修 ChatGPT 接线处 `writer` 注解漂移 1 处） |
| import-linter | **PASS**（19 kept） |
| Protobuf 生成一致性 | **PASS**（`generate_rpc.py --check`） |
| 测试目录检查 | **PASS**（224 test files） |
| pytest collect-only | **PASS**（**2165** collected，exit 0） |
| Marker 唯一性 | **PASS**（收集期强制校验零违例） |
| SQLite Seed 校验 | **PASS**（`Standard Seed verified`） |
| Compose 配置校验 | **PASS** |
| CI 路径/命令映射 | **PASS**（无变化） |

全量非 E2E 回归（unit/module/cross_module，真实 Kafka/TDengine/NATS/Redis）：

```text
对照基线（上轮）：1996 passed / 80 skipped
本轮结果：2037 passed / 80 skipped / 0 failed in 259.88s   ← 1996 + 41 新测试，零失败
```

收集分母 2124 → 2165（+41 = Modbus 27 + R-5 6 + XMOD 2 + 反例 4 + 台账 2），**零删减**；
原有断言与参数化实例未触碰（本轮仅新增测试与静态修正）。

## 5. MISSING TC 关闭证据（§3）

| TC | 状态 | 关闭证据 |
|---|---|---|
| **XMOD-TC-002-01** Configuration→业务真实 Reload | **CLOSED** | `tests/cross_module/configuration_runtime/test_xmod_tc_002_configuration_reload.py`（2 测试）：真实 Configuration gRPC（真实 Seed 副本）→ 真实 `get_runtime_config` fetch → 真实 `collector_plan` 转换 → 真实 `RuntimeReloadManager`；实证：SET_ENABLED 变更持久化后业务资源**不自动生效**（显式 Reload 前 desired_state 保持）→ reload=APPLIED 且 revision 契合、计划翻转 STOP、旧资源移交 close_old → 二次 reload=UNCHANGED → 恢复变更=APPLIED；`RestartRequiredError`→RESTART_REQUIRED 结果码映射 |
| **R-5** Redis TTL/过期语义 | **CLOSED** | `tests/sink_service/redis/test_redis_ttl.py`（6 测试，**真实 Redis**）：staleness 窗口→绝对 PXAT 过期（PTTL≤窗口、到期键消失）；无 staleness→永久键（PTTL=-1）；到达即过期→不建键；到期键接受新样本；旧样本不回滚；重复确认/同刻身份冲突结算语义 |

**TC↔nodeid 自动互检**（TA-9.4 缺口关闭）：`tests/scripts/ci/test_tc_nodeid_ledger.py`
（2 测试）维护正式 TC 台账（XMOD×4、E2E-TC×40、S×10、R×9、§8.3 反例×4），双向校验：
每 TC 的全部 nodeid 必须被收集、正式证据文件（tests/e2e 等）内每个测试必须被 TC 认领，
漂移即 FAIL。

**§8.3 四类构造反例**（全关闭）：`tests/cross_module/independent_observation/
test_constructed_counterexamples.py`——①交换两设备/两地址：设备 A 数据挂 B 身份 →
真实语义身份门禁拒绝（`dev_*/pt_*` 规范哈希比对，过期身份同拒）；②错误 CDAB 字序：
同一报文错误字序解出 6.93e-41 ≠ 真值 -12.5 → 独立对账识别（正确字序 coverage=1.0、
错误字序 <1.0），截断/换址报文解码前 ValueError；③Sink 旁路直写终点：无源真值支撑的
出口写入 coverage=0.0；④输出回环为源：出口自洽复制流被独立真值判 0 匹配。

**16 项 AMBIGUOUS 复核**：随上表 5 项转正（XMOD-002、R-5、§8.3×4、TA-9.4 中含于台账）；
其余 13 项维持分类——XMOD-001/003/004（真实分段已测、整链在 E2E BLOCKED 面下无法取证）、
S-2/S-4/S-5/S-8/R-6/R-9（模块级+e2e 隐式覆盖）、TA-9.6/9.8/9.9/9.10/9.11（互检工具化
部分覆盖后的残余工具缺口）。分母与断言零变化。

## 6. 设计符合性复核

| 差异项 | 复核结论 |
|---|---|
| D-2 Sink Modbus 出口（上轮 P1） | **CLOSED**：`7d5602532` 接线（float32_be/separate_register/质量码契约/区间校验全在），设计:456 三出口齐；§2 27 测试实证 |
| D-3 SuperTable 命名条款自相矛盾 | **CLOSED**：设计文档对齐实现实名（`wh_{farm}/st_{point_table_id}_{data_level}_{fingerprint}/tb_{device_id}_{fingerprint}`），与 `wide_schema.py` 一致 |
| D-4「4 禁用 Delivery」陈旧 | **CLOSED**：文档对齐 Seed 实况（3 条已启用 Delivery），数据无损条款同步 |
| D-6 诊断死码 | **CLOSED**：三簇删除且零残迹（§3） |
| D-1 DCEMS 控制入口 G1/G2 错位疑点 | **维持待裁定**：本轮 §5 明确「G2 执行事件不得冒充 G1 控制入口证据」——裁定需真实实栈上的入口侧取证，环境阻塞（§7），不在本轮伪造 |
| D-5 TC 追溯闭环 | **大部分关闭**：台账工具提供双向自动互检；残余为 TA-9.6/9.9 类工具缺口 |

## 7. 完整 E2E 状态（§5）

**BLOCKED（维持）**，48 节点，零 Mock/旧镜像替代：

- `WIND_HUB_D12_MANIFEST` 未设置且本机无当前 SHA 的核验实栈清单；
- 现存 d12 实栈（business+config+DCEMS Vendor，31 小时）为 2026-12-02 部署，
  `manifest-summary.json` 实证 `source_sha=5177cc0f…` ≠ 当前 `f60889275`——按证据链
  纪律不得冒充当前源码证据（夹具设计恰在拒绝此类混用）；
- DCEMS Vendor 许可/工业网络条件仍不可得（与前两轮独立复测同一阻塞面）。
- 因此「DCEMS 从 G1 进入 / Commander 执行 / G2 设备侧执行 / DG 反馈 / 三出口同源」
  五项实链证明本轮为 BLOCKED；**G2 执行事件不冒充 G1 入口证据**的纪律已写入验收
  语义，待合格实栈补验时执行。

## 8. 交付与最终状态

| 项 | 值 |
|---|---|
| 基线 SHA | `f608892755cd1c0a7212b4d7bdcca5635944d3ab`（ChatGPT 整改交付，核验一致） |
| 实际测试源码 SHA | `f57d8f548`（全部测试建设与静态修复的树状态） |
| 提交链 | ChatGPT 9 提交（`7d5602532`…`f60889275`）→ `f57d8f548`（本轮测试建设+静态修复+本报告）→ 报告补记提交 |
| 最终 HEAD | 报告补记提交（git log 首行可查） |
| 全量 pytest（非 E2E） | **2037 passed / 80 skipped / 0 failed**（259.88s） |
| 收集分母 | 2124 → **2165**（+41，零删减） |
| E2E | 48 节点 **BLOCKED**（§7，环境/许可阻塞，零替代） |
| 工作树/远端 | 干净并推送 `origin/refactor/r4-r6-cleanup-closure-20261203` |

**剩余缺陷**：
1. E2E 48 节点 BLOCKED（环境：无当前 SHA 核验实栈清单、DCEMS Vendor 许可/工业网络不可得）——含 D-1 G1/G2 入口侧实链裁定，纪律「G2 执行事件不得冒充 G1 入口证据」已固化待验。
2. 工具化残余（P2）：TA-9.6 必测缺失检测、TA-9.8 命名同步、TA-9.9 参数化减少检测、TA-9.10/9.11 常驻化（本轮 TA-9.4 追溯互检已建）。
3. XMOD-001/003/004 整链与 S-2/S-4/S-5/S-8/R-6/R-9 的全链取证依赖 E2E 实栈（分段证据已绿）。

**最终合并裁决输入**：`READY_TO_MERGE = NO`——按「全部适用必测项通过且关键阻塞关闭」
规则，E2E BLOCKED 使然；生产整改（Modbus 出口/清理/文档）验证通过、两个 MISSING TC
已关闭、§8.3 反例齐、静态与 2037 项回归全绿。若合并裁决接受 E2E 以独立合格实栈
补验为唯一未尽项，则其余全部适用项具备合并条件。
