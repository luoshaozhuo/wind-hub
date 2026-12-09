# tests/core 测试符合性审查（详细逐文件记录）

- 仓库：/home/luosh/wind-hub（只读审查，未修改任何仓库文件）
- 分支：feat/frozen-design-implementation-20261207
- 审查日期：2026-02-09（工具会话日）
- 判据：`docs/design/Core_软件设计_v2_19.md` §10（CORE-TC-01~04，ST-01~ST-60）、`ai_shared/rules/testing.md`、`pyproject.toml` marker 冻结维度

## 0. 范围与基线

| 项 | 值 |
|---|---|
| 审查起始收集 | 506 nodeids / 52 个 test 文件（2 个 conftest、2 个 performance 脚本不收集） |
| 审查期间并发变更 | 6 个 ST 专项文件由 `tests/cross_module/configuration_runtime/` git mv 进 tests/core（git status RM）：`test_st_30_observability_assembly.py`(6)、`protocol/ads/test_st_20_55_56_ads_update.py`(4)、`protocol/iec104/test_st_45_iec104_listener.py`(3)、`protocol/iec104/test_st_47_iec104_interrogation.py`(10)、`protocol/modbus/test_st_26_53_54_point_table_update.py`(8)、`protocol/modbus/test_st_40_modbus_param_change.py`(5) |
| 审查终态 | 542 nodeids / 58 个 test 文件（含迁入 6 文件 36 nodeids，已一并审查） |
| 任务书称"约 355 nodeids" | 勘误：实收 506（起始）→542（终态）；差额来自参数化展开与并发迁入，非漏收 |
| 执行证据 | 全部目录分批实跑全绿（architecture/config/domain 91 passed；diagnostic 92 passed；lifecycle 91 passed；ads 59+4 passed；iec104 71+13 passed；modbus+root 108+13 passed）；无 skip/xfail |

### Marker 生效机制（三层 conftest，实测）

1. `tests/core/protocol/conftest.py:105-156`：按文件名后缀补 scope+objective+real/mock_service（六类套件表，**缺 strict_server_fallback / codec / protocol_registry / protocol_sample_***）。
2. `tests/core/conftest.py:23-35`：无 scope 的非六类文件兜底 `unit`。
3. `tests/conftest.py:45-98`（`trylast=True`）：owner scope 校验 + **objective 推断**（缺省补 `functional`）+ 协议 token 补标。
   **实证缺陷**：该 hook 晚于 pytest 内置 mark 插件的 `-m` 去选——`python3 -m pytest tests/core/diagnostic --collect-only -m functional` = **92 全部 deselected**；`tests/core/lifecycle -m "functional or reliability or performance"` = 仅 15/91 选中。凡依赖推断 objective 的 nodeid 对 CI marker 选择不可见（问题 10）。

### Fixture 现实认定（全审查共用）

| Fixture | 现实 | 判定 |
|---|---|---|
| `tests/fixtures/servers/modbus_server.py::ModbusMockServer` | pymodbus ModbusTcpServer 真实 TCP 从站 | **真实协议对端**（名称带 Mock 但为真协议栈） |
| `tests/fixtures/servers/modbus_server.py` 内 `_WireServer`（strict 文件内） | 手写 Modbus TCP 响应器 | **真实协议对端**（wire 级） |
| `tests/fixtures/servers/modbus_proxy.py::WriteResponseDropProxy` | 真实 TCP 代理 | **真实** |
| `tests/fixtures/servers/iec104_control_server.py::IEC104ControlServer` | c104/lib60870-C 真实 TCP 从站 | **真实协议对端** |
| `tests/fixtures/servers/iec104_server.py::IEC104MockServer` | c104 最小从站（被 protocol/conftest 同名 fixture 遮蔽，仅根 conftest 用） | **真实协议对端**（双同名 fixture 是陷阱） |
| `tests/support/iec104_fake.py::FakeConnection` | hat 消息层内存替身（monkeypatch `session.iec104.connect`） | **MOCK** |
| `tests/fixtures/servers/ads_virtual.py::_ADSVirtualServer` | pyads AdsTestServer/AdvancedHandler，真实 AMS/TCP | **真实协议对端**（非 TwinCAT 硬件，硬件 NOT_RUN） |
| diagnostic 的 `fake_command`/`fake_read`/`FakeProcess` | monkeypatch OS 工具边界（nft/iptables/iperf3/子进程） | **替身**（OS 工具诊断的预期做法，已如实记录） |
| `test_protocol_diag.FakeDriver` | ProtocolPort 冻结契约替身 | **契约替身**（module 验收允许） |
| watchdog `_Endpoint`、runtime_reload 注入替身、`_OkSession/_FailingSession/_RecordingSession` 等 | 纯 Python 状态机替身 | **替身**（不得计真实对端 ST 证据） |

---

## 1. tests/core/architecture/（4 文件，20 nodeids）

被测：src/core 静态分层/边界契约（设计 §5.1~5.3、§8.2）。当前 marker：`module`（显式）+`functional`（推断）；实际 scope=module（结构契约）。Fixture/Mock：无（AST/文本扫描）。

| nodeid（代表+数） | 被测模块 | 当前 marker | 实际 scope | Fixture/Mock | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|---|---|
| test_core_layers::test_new_core_does_not_depend_on_legacy_or_process_packages | src/core 全层 | module/functional | module | 无 | core 内无 wind_hub_* import | §5.2 稳定依赖方向 | 保留 | IMPLEMENTED |
| ::test_application_port_modules_contain_interfaces_only | core/application/port | module/functional | module | 无 | port 内类均继承 Protocol | §5.3 端口=接口 | 补充（仅查 ClassDef，模块级函数/重导出漏检，:46-69） | PARTIAL |
| ::test_domain_does_not_depend_on_application_or_infrastructure | core/domain | module/functional | module | 无 | 无 core.application/infra 的 ImportFrom | §5.2 Domain 无上层依赖 | **修复**（漏裸 `import core.application` 与相对 `from ..application`，:80-85 只匹配 startswith("core.")） | PARTIAL |
| ::test_domain_models_do_not_embed_adapter_specific_fields | domain 3 文件 | module/functional | module | 无 | 无协议字段 token | §5.1 协议字段仅存 ext | 保留 | IMPLEMENTED |
| ::test_point_does_not_define_protocol_specific_fields | domain/point.py | module/functional | module | 无 | 字段名与禁用集不交 | §5.1 | 保留 | IMPLEMENTED |
| ::test_domain_config_is_compact | domain/config | module/functional | module | 无 | 目录不存在 | §5.2 | 保留 | IMPLEMENTED |
| ::test_core_has_no_process_config_adapters_or_use_cases | core/app+infra | module/functional | module | 无 | 4 旧路径不存在 | §5.2 | 保留 | IMPLEMENTED |
| ::test_application_does_not_own_config_domain_model | core/application | module/functional | module | 无 | 无 8 个配置领域名顶层定义 | §5.2 | 保留 | IMPLEMENTED |
| ::test_infrastructure_imports_domain_config_from_domain | core/infrastructure | module/functional | module | 无 | 不经 application 导入领域配置 | §5.2 | 保留 | IMPLEMENTED |
| test_crosscutting_boundary::test_infrastructure_directories_respect_separation | core/infrastructure/{crosscutting,diagnostic,rpc} | module/safety/functional | module | 无 | 目录白名单精确 | §8.2 归属 | 保留 | IMPLEMENTED |
| ::test_no_production_imports_of_obsolete_crosscutting_paths | 全 src/ | module/safety/functional | module | 无 | 旧观测路径零残留 | §8.2 | 保留 | IMPLEMENTED |
| test_new_packages_isolation::test_new_packages_do_not_import_legacy[core/collector/commander]（3） | 三进程包 | module/functional | module | 无 | 无 wind_hub_* 根 import（行级正则，弱于 AST） | §5.2 | 保留 | IMPLEMENTED |
| ::test_collector_commander_no_cross_import | collector↔commander | module/functional | module | 无 | 互不 import | 进程间仅 RPC | 保留 | IMPLEMENTED |
| ::test_core_config_purity | core/domain+application | module/functional | module | 无 | 不 import yaml/grpc | §5.2 | 保留 | IMPLEMENTED |
| test_rpc_boundary::test_pb2_only_in_allowed_zones | 全 src/ | module/functional | module | 无 | _pb2 仅白名单区 | §5.2 wire 不入业务层 | 保留 | IMPLEMENTED |
| ::test_application_and_domain_free_of_pb2 | 各进程 app/domain | module/functional | module | 无 | 注释级也无 _pb2 | 同上（更严） | 保留（与上一测试重叠，勿双计） | IMPLEMENTED |
| ::test_no_application_usecase_imports | 全 src/ | module/functional | module | 无 | 无旧容器路径 | 旧路径清零 | 保留 | IMPLEMENTED |
| ::test_no_legacy_usecase_class_names | 全 src/ | module/functional | module | 无 | 5 旧类名零残留 | 旧类名清零 | 保留 | IMPLEMENTED |

注：test_new_packages_isolation 与 test_rpc_boundary 扫描面跨 core/collector/commander（≥2 业务包），但证明的是静态不协作；设计 §10.1 明文归 tests/core 的 unit/module 范围，不判错分（记录）。

## 2. tests/core/configuration/（1 文件，9 nodeids）

被测：`src/core/configuration/typed_domain.py::build_runtime_domain`、`shared_snapshot.py`、`src/core/domain/unit.py`。Marker：显式 `module`+`functional`（:17）。实际 scope=module（Core 构造能力整体装配，CORE-TC-01 模块验收主体）。Fixture=直构**真实** `contracts.configuration_pb2` DTO；Mock：无。

| nodeid | 被测模块 | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| test_runtime_domain_builds_reference_closure | typed_domain+shared_snapshot | 闭包完整、点可查 | ST-01 引用闭合 | 补充（未断言快照不可变、入参 DTO 未修改——ST-01 另一半） | PARTIAL |
| test_business_point_reusable_across_tables_and_devices | typed_domain | 跨表共享业务点合法 | §5.1-3/ST-28 | 保留（不覆盖 ST-14 双调用方交换） | IMPLEMENTED |
| test_duplicate_point_table_and_point_rejected | typed_domain | 重表/重点 ValueError | ST-02/15 | 保留 | IMPLEMENTED |
| test_protocol_mismatch_and_unsupported_protocol_rejected | typed_domain | 协议白名单/一致性拒绝 | ST-02 | 补充（设备 vs 表协议不一致分支 typed_domain.py:149-150 未测） | PARTIAL |
| test_conflicting_canonical_unit_metadata_rejected | typed_domain | 元数据冲突拒绝 | ST-02 | 补充（量纲冲突 shared_snapshot.py:66-67、双基准 typed_domain.py:176-178 未测） | PARTIAL |
| test_partial_unit_mapping_without_base_units_is_accepted | typed_domain | 构造成功+一次查询 | §5.3 缺基准不合成 | **修复**（docstring 承诺"不得虚构基准"无断言；与 closure 测试同输入重复计数） | PARTIAL |
| test_enabled_device_must_belong_to_farm_closure | typed_domain | 幽灵设备拒绝 | ST-02 缺失引用 | 补充（:141-142,:147-148,:156-157 分支未测） | PARTIAL |
| test_unit_catalog_requires_valid_base_and_rejects_conflicts | domain/unit.py | 建目录/冲突拒绝 | ST-15/28 | 补充（unit.py:129,152-159,179-183 分支未测） | PARTIAL |
| test_unit_conversion_scale_offset_and_quantity_guard | domain/unit.py | nan/inf/0/负 scale 拒绝 | ST-02 + 禁跨 Quantity 换算 | **修复**：:237 首断言是测试本地恒真算术（`2.0*kilowatt.scale_to_base+...==2001.0`），未调 convert_value；"quantity_guard"名不副实（unit.py:92-93 跨量纲拒绝无测试） | PARTIAL |

## 3. tests/core/domain/（5 文件，62 nodeids）

被测：`src/core/domain/{device,point,protocol_types,site,unit}.py`。Marker：`unit`（auto）+`functional`（推断）；实际 scope=unit（纯冻结 dataclass/函数）✓。Fixture=真实生产对象；Mock：无。

| nodeid（代表+数） | 被测 | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| test_device.py 22 例（identity trim ×2、blank reject ×2、model blank ids ×3、endpoint default、properties deep frozen、non-finite property、unsupported type、protocol options frozen、device identity、blank ×2、min group、dup groups、non-bool flags、rename/change snapshot、assign/remove group、freeze_protocol_options） | device.py 全部 | 不变量/拒绝/快照语义 | ST-01/02/15/28 | 保留（构造时 protocol_options 冻结未直断；ConnectionEndpoint 拒绝分支 value_objects.py:31-40 全范围无测试→补充） | IMPLEMENTED（补充项缺口） |
| test_point.py 21 例（id trim、coerce、scale/offset 拒 ×3、ext frozen、groups、engineering_value ×5、raw_write_value ×3、table id/parent/keys/frozen/unique） | point.py | 双变换/不变量/拒绝 | ST-01/02/15/28 | 保留；**修复**：test_point_rejects_bad_scale_and_offset 裸 ValueError 无 match（:77-79）；补充：DataType.coerce 其余分支、raw_write 恒等数值路径、类型守卫拒绝（point.py:25-26,64-65,137-138,152-153） | IMPLEMENTED（局部 PARTIAL） |
| test_protocol_types.py::test_normalization[11 参数] + test_reject_unrecognized[4 参数]（15） | protocol_types.py | 映射 11 项/未知拒绝 | ST-28/ST-02 | 保留；补充：BOOL/INT/UINT/UDINT/LINT 5 规范型、大小写归一、非 str 入参（PARTIAL） | PARTIAL |
| test_site.py 2 例 | site.py | 不可写/非法拒绝 | ST-01/15 | 保留；补充：修边路径 site.py:32-33 | IMPLEMENTED |
| test_unit_conversion.py 2 例 | unit.py::convert_value | 2 个换算数值 | §5.3 | 保留；**补充**：跨 Quantity 拒绝（unit.py:92-93，设计明文"禁止跨 Quantity 换算"）、bool/非有限入参/非有限结果、UnitCatalog.convert 全无测试 | PARTIAL |

## 4. tests/core/diagnostic/（4 文件，92 nodeids）

当前 marker：四文件**无任何显式 marker**——`unit`（core/conftest 兜底）+`functional`（推断，不可按 -m 选择）。执行：92 passed。OS 工具边界 monkeypatch 为预期做法（fake_command/fake_read/FakeProcess，已记录）。

### 4.1 test_network.py（45 nodeids）— src/core/infrastructure/diagnostic/network.py

| nodeid（代表+数） | 实际 scope | Fixture/Mock | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|
| test_ping_probe_parses_rtt_statistics[linux/mac]（2） | unit | fake_command | PASS/rtt>0/deviation 存在 | ST-16 | 补充（0.234/2.2 等解析值未数值断言，正则抓错列也能过，:58-69） | PARTIAL |
| test_ping_failure_does_not_infer_firewall | unit | fake_command | FAIL+"TCP may still work" | ST-16 + 设计 3616 | 保留 | IMPLEMENTED |
| test_ping_without_rtt_line_has_no_timings | unit | fake_command | 无耗时虚报 | ST-16 | 保留 | IMPLEMENTED |
| test_ping_unavailable_binary_is_unknown | unit | fake_command(127) | UNKNOWN | UR06-E01 | 保留 | IMPLEMENTED |
| test_ping_count_bounds[0/21]（2）、test_ping_timeout_bounds[0/-1/31]（3） | unit | 无/fake | ValueError | ST-19 | 保留 | IMPLEMENTED |
| test_ping_host_returns_bool | unit | fake_command | bool 两向 | 主路径 | 保留 | IMPLEMENTED |
| test_tcp_probe_open_port_is_pass / test_tcp_probe_closed_port_is_fail（2） | **module** | 真实 loopback | PASS/FAIL+connect_ms | ST-16 | 迁移 marker→module | IMPLEMENTED |
| test_tcp_probe_distinguishes_failure_codes[3] | unit | monkeypatch open_connection | 三类失败码 | ST-16 | 保留（记录 mock） | IMPLEMENTED |
| test_tcp_probe_closes_writer | **module** | 真实 loopback | 3 次探测不炸 | 句柄收敛 | 迁移→module+**修复**（名"closes writer"未观测 close/wait_closed，FD 泄漏静默通过，:185-190） | PARTIAL |
| test_tcp_probe_port_bounds[3] | unit | 无 | ValueError | ST-16 | 保留 | IMPLEMENTED |
| test_scan_ports_deduplicates_and_counts | **module** | 真实 loopback | 去重/计数 | ST-16+不扫未授权网 | 迁移→module | IMPLEMENTED |
| **test_scan_concurrency_is_bounded** | **module** | 真实 loopback | `peak<=2` | ST-19 并发有界 | **修复（严重）**：`[open_port]*8` 被 scan_ports 去重成 1 端口仅 1 探测，peak 恒≤2，**断言恒真无法失败**（:212-232，已亲自复核） | **MISSING** |
| test_scan_rejects_invalid_port_sets[4]、test_scan_concurrency_bounds[2] | unit | 无 | ValueError | ST-19 | 保留 | IMPLEMENTED |
| test_interfaces_parses_ip_json | unit | fake_command | 结构化证据 | 主路径 | 保留 | IMPLEMENTED |
| test_ip_command_failure_is_unknown / test_ip_invalid_json_is_unknown（2） | unit | fake_command | 仅断言 finding code | SC-007→UNKNOWN | 补充（**未断言 status is UNKNOWN**，:263-274） | PARTIAL |
| test_ports_parses_ss_rows_and_applies_filters、test_ports_invalid_port_raises、test_ss_failure_is_unknown、test_ss_malformed_short_lines（4） | unit | fake_command | 解析/边界/UNKNOWN | 主路径/ST-29 | 保留 | IMPLEMENTED |
| test_bandwidth_success_parses_throughput | unit | fake_command(iperf3) | 吞吐解析 | 主路径 | 保留 | IMPLEMENTED |
| test_bandwidth_failure_is_unknown | unit | fake_command | UNKNOWN | UR06-E01 | 保留 | IMPLEMENTED |
| test_bandwidth_invalid_json_is_unknown | unit | fake_command | 仅 code 断言 | ST-29 | 补充（缺 status 断言，:340-346） | PARTIAL |
| test_bandwidth_duration_bounds[2] | unit | 无 | ValueError | ST-19 | 保留；补充 port 边界（network.py:265）无测试 | IMPLEMENTED |
| test_command_timeout_kills_and_reaps_child | **module** | **真实子进程** | 124+无残留 | ST-19/29 | 迁移→module；objective 应 reliability | IMPLEMENTED |
| test_command_cancellation_reaps_child | **module** | 真实子进程 | 取消后回收 | ST-18/29 | 迁移→module；objective=reliability | IMPLEMENTED |
| test_command_missing_binary_returns_127 | **module** | 真实 exec | 127+错误可见 | ST-29 | 迁移→module | IMPLEMENTED |
| test_no_shell_injection_through_host_argument | **module** | 真实子进程 | 无 shell 注入 | 安全边界 | 迁移→module | IMPLEMENTED |
| test_tcp_port_open_bool_wrapper | **module** | 真实 loopback | bool 两向 | 封装 | 迁移→module | IMPLEMENTED |

### 4.2 test_firewall.py（16 nodeids）— firewall.py；fake_read monkeypatch `firewall._read`

| nodeid（代表+数） | 实际 scope | Mock | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|
| test_all_tools_missing_is_unknown、test_one_available_tool_is_pass_and_commands_are_readonly、test_firewall_check_extracts_chains_and_candidates_but_unknown、test_firewall_check_outbound_chain_selection、test_no_nft_available_still_returns_unknown、test_nft_non_dict_elements（6） | unit | fake_read | UNKNOWN 语义恒定/只读 token/候选不宣称连通 | ST-17+只读边界 | 保留 | IMPLEMENTED |
| test_large_stdout_is_truncated_and_flagged | unit | fake_read | 截断+标记 | ST-29 | 保留 | IMPLEMENTED |
| test_truncated_nft_output_yields_no_candidates | unit | fake_read + **直接改写生产函数 firewall_status**（:121-140，记录） | 候选空 | ST-17 | 保留 | IMPLEMENTED |
| test_malformed_nft_json_is_swallowed_not_crashed | unit | fake_read | UNKNOWN 不崩 | ST-29 | 保留 | IMPLEMENTED |
| test_firewall_check_parameter_bounds[4] | unit | fake_read | ValueError | ST-17 边界 | 保留 | IMPLEMENTED |
| test_read_cancellation_reaps_child、test_read_missing_binary_returns_127（2） | **module** | **真实子进程** | 回收/127 | ST-18/29 | 迁移→module | IMPLEMENTED |
| test_read_timeout_returns_124 | unit | FakeProcess（假 kill 置 returncode） | 124 | ST-29 | 保留；**补充**：超时后真实 kill+reap 仅假证据（对比 network._command 有真实证据）；objective=reliability | PARTIAL |

补充缺口：候选匹配 `str(port) in expression` 子串误配（firewall.py:119，port=2 命中 dport 502 规则）无测试；"not proof of end-to-end reachability"消息未断言（ST-17）。

### 4.3 test_benchmark.py（16 nodeids）— benchmark.py；纯函数（lambda operation）→ unit ✓

| nodeid（代表+数） | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_all_success_reports_pass_and_counts | 计数/吞吐/分位单调 | ST-19 统计口径 | 补充（注释称"p50 中位样本"仅断言单调性，错分位公式也能过，:42-43） | PARTIAL |
| test_partial_failure_is_warning…、test_all_failures_is_fail…、test_single_sample、test_zero_points、test_bool_point_count、test_interval_wait、test_cancellation_propagates（7） | 失败语义/边界/等待/取消 | ST-19 | 保留（cancellation objective 应 reliability） | IMPLEMENTED |
| test_samples_out_of_range_rejected[3]、test_interval_must_be_finite[5] | ValueError | ST-19 极值 | 保留；补充 samples=200、interval=5.0 合法边界成功例 | IMPLEMENTED |

### 4.4 test_protocol_diag.py（15 nodeids）— protocol.py；FakeDriver=ProtocolPort 冻结契约替身

实际 scope 全部 =**module**（完整诊断业务流+下游契约替身，按规则非 unit）。ST-18"不写控制点"为契约级证明（FakeDriver 写方法显式爆炸）。

| nodeid（代表+数） | 实际断言 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_check_pass_connects_healthchecks_and_closes | calls==[connect,health,close]、evidence 精确 | ST-18 只读+独立关闭 | 迁移→module | IMPLEMENTED |
| test_check_with_point_records_value_without_write | 无 write 调用、字段完整 | ST-18 不写控制点 | 迁移→module | IMPLEMENTED |
| test_unhealthy_driver_is_fail_and_still_closed、test_connect_failure_is_fail_and_still_closed | FAIL+仍关闭 | ST-18/29 | 迁移→module；补充 findings code 断言（PROTOCOL_DIAGNOSTIC_FAILED/UNHEALTHY 未断，:146-163） | PARTIAL |
| test_missing_read_capability_is_skipped | SKIPPED 不伪执行 | ST-18 | 迁移→module | IMPLEMENTED |
| test_close_failure_degrades_pass_to_unknown | UNKNOWN+CLOSE_FAILED | **ST-29** | 迁移→module；objective=reliability；补充 `_result_with_close` FAIL+关闭失败分支（protocol.py:37-40）无测试 | PARTIAL |
| test_timeout_aborts_and_closes | 超时+关闭 | ST-19/18 | 迁移→module；objective=reliability | IMPLEMENTED |
| test_benchmark_single_point_uses_read_one、test_benchmark_multiple_points_uses_read_many、read_failure_yields_warning_not_retried（3） | 只读/不重试 | ST-18/19 | 迁移→module | IMPLEMENTED |
| test_benchmark_multiple_points_requires_read_many、single_point_requires_read（2） | 能力缺失拒绝 | ST-18 | 迁移→module | IMPLEMENTED |
| test_benchmark_point_list_bounds[3] | ValueError | ST-19 | 迁移→module | IMPLEMENTED |

补充缺口（ST）：ST-18 **check/benchmark_protocol CancelledError 分支（protocol.py:111-116,171-175 shield-close）完全无测试**；ST-19 benchmark_protocol 整体 Deadline 分支（:176-188）无测试；_validate_timeout（:20-24）无测试；ST-29 to_dict JSON 在 lifecycle 侧覆盖（勿双计）。docstring（:10-11）称"替代覆盖见 tests/cli diagnose 套件"——**该套件不存在**，陈旧（问题 8）。

## 5. tests/core/lifecycle/（11 文件，91 nodeids；含审查期间迁入 test_st_30）

| 文件（nodeid） | 被测模块 | 当前 marker | 实际 scope | Fixture/Mock | 覆盖断言摘要 | 设计判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|---|---|
| test_watchdog.py（19） | application/watchdog.py | unit(auto)+functional(推断) | unit（状态机；module 可辩护） | **_Endpoint 替身**（非真实对端） | 两败一重连、退避 [1,2,3,4,4] 级 2/4/8/16/16×interval、窗口跳过、恢复清退避、stop 不复活、取消传播 | ST-13/23 + CORE-TC-04 停止不复活 | 保留为主；**修复**：test_stop_prevents_future_reconnect 反事实弱（interval=30+两败阈值窗口内本不可能重连，无法区分 stop 语义，:180）；test_repeated_start_and_stop_cycles 名实不符（实为 1.5 轮，:244）；补充 `_pending_restore` 重试（watchdog.py:122-123）、代际竞态、on_connected/on_unhealthy/on_healthy 回调、运行中 configure（:89） | IMPLEMENTED（2 项 PARTIAL） |
| test_watchdog_settings.py（32=6 函数/参数组） | watchdog 构造/configure 校验 | unit/functional | unit | 无 | 正值接受/非正非有限拒绝（构造+configure 双入口） | ST-12/23 参数域 | 保留；补充 configure() 运行中生效（_wake.set，:89） | IMPLEMENTED |
| test_executor.py（3） | infrastructure/executor.py | unit/functional | unit | 无（真线程池） | 同参同 executor、冲突拒绝保旧池、每循环独立 | **ST-12** 幂等/明确拒绝 | 保留 | IMPLEMENTED |
| test_runtime_reload.py（4） | application/runtime_reload.py | module/functional（显式，合规样板） | module | 注入 fetch/prepare/activate/discard/close_old 契约替身（forbidden 反证闭包好） | UNCHANGED/RESTART_REQUIRED/APPLIED/FAILED 四态 | CORE-TC-04 更新收敛（ST-54/55 邻接） | 保留；补充 close_old 失败（:106-113）、discard 失败（:88-89）、fetch 异常、并发锁（:74） | IMPLEMENTED |
| test_async_log_shutdown.py（2） | crosscutting/async_log.py | module/reliability（显式） | module | _CountingTarget（真 Handler 子类） | 并发 stop 关一次、超时不伪关闭 | ST-11/60 邻接+TC-04 不伪 CLOSED | 保留；补充 emit-after-close（:45-46） | IMPLEMENTED |
| test_correlation.py（5） | crosscutting/correlation.py+log_setup | module（:93）/functional(推断) | 4 unit+1 module | restore_logging（真 root logger） | normalize/bind 恢复/id 唯一/Filter/configure 行 | ST-60/11 Request-ID 原语 | 保留 | IMPLEMENTED |
| test_grpc_correlation.py（6） | crosscutting/grpc_correlation.py | module（:144）/functional | module | SimpleNamespace details+假 continuation（无真实 grpc.aio server） | **gRPC 四流形态** Request-ID 绑定/生成/调用后复位 | **ST-60 四流** | 保留；补充非法 header 回退（:32-33） | IMPLEMENTED |
| test_log_setup.py（7） | crosscutting/log_setup.py | module（:138）/functional | module | tmp_path 真实 FS | UTC/文件含 request id/轮转/保留 | ST-30/60 邻接 | **修复**：test_configure_logging_uses_utc_converter_and_request_filter 名承诺 filter 校验只断言 converter（:35）；小修 handler_close_flushes 仅证 closed；补充 console=True（:110-114）、emit 异常（:89-90） | PARTIAL×2 |
| test_observability_registry.py（3） | crosscutting/observability.py | module/reliability（显式） | module | BlockingProvider 白盒替换 | 64 并发同句柄/租约收敛、shutdown 恰 1、冲突拒绝 | **ST-60** 重复/冲突装配、关闭有界 | 保留；"无双重上报"缺直证（root logger 单 handler） | IMPLEMENTED |
| test_diagnostic_result.py（4） | application/diagnostic.py | unit/functional | unit | 无 | 枚举/to_dict+json/默认独立/冻结 | ST-29 JSON 契约 | **修复**：test_result_and_finding_are_frozen 仅证 Finding 冻结，DiagnosticResult 未断（:64-67） | PARTIAL |
| **test_st_30_observability_assembly.py（6，迁入件）** | observability+observed_protocol+async_log | **unit/reliability/overload（:41，审查中由 cross_module 改来）** | **module**（业务替身装配） | _FakeDriver 业务替身 | 开关一致（ST-30/10）、出口故障隔离（ST-11/60）、JSONL 单行、有界背压丢弃、close 幂等 | ST-30/10/11/60 | 保留；**修复 scope unit→module**；test_st_30_tracing 仅设置校验（OTLP 真实链路自记 NOT_RUN，:202，勿宣称"Trace 正常"） | PARTIAL（trace） |

lifecycle ST 裁定：ST-12 COVERED、ST-13 COVERED（缺代际竞态）、ST-23 COVERED（缺 pending_restore 重试）、**ST-27 MISSING**（Watchdog 重连后缓存/update_point_table 语义零覆盖，WatchdogUseCase 无点表 API，需 Collector/ADS 级用例）、ST-10 PARTIAL、ST-11 PARTIAL（并发关联链无串扰、gRPC/Trace 出口故障未测）、ST-30 PARTIAL（真实 Trace、无重复埋点、MetricsServerInterceptor 缺）、ST-60 PARTIAL（**HTTP RequestIdASGIMiddleware（observability.py:230-313）零测试、出站双向传播零测试**）。CORE-TC-04 非功能 ≥100 轮开闭 MISSING。

## 6. tests/core/protocol/ads/（9 文件，63 nodeids 含迁入）

### 6.1 test_codec.py（27）— ads/codec.py+mapping.py；unit ✓（纯函数）；marker unit/functional/ads

27 例纯编解码/notification 块布局/写值强转：ST-32 布局与错误向量、ST-33 分组/span/重叠拒绝、写前强转域校验——**保留**（与 test_functional 三处重复见问题 7）。证据 IMPLEMENTED。

### 6.2 test_functional.py（12）— 同上；marker module/functional/fast；**实际 scope=unit**（纯函数，与 test_codec 同类不同 scope，问题 1）

| nodeid（代表+数） | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_scalar_encode_decode[4] | 编解码往返 | 编解码正确性 | 保留（scope 改 unit） | IMPLEMENTED |
| test_symbol_address_is_unresolved_until_bound | 未解析拒取 | ST-20/53 前置 | 保留 | IMPLEMENTED |
| test_sum_write_payload_contains_address_headers_then_values | 头+载荷布局 | ST-32 | **删除/合并**（与 test_codec::test_encode_sum_write_layout 同断言） | IMPLEMENTED |
| test_notification_blocks_use_relative_offsets_and_split_by_capacity | 相对偏移+拆块 | ST-33 | 保留 | IMPLEMENTED |
| test_notification_overlap_is_rejected | 重叠拒绝 | ST-33 | **删除/合并**（与 test_codec 完全重复） | IMPLEMENTED |
| test_unsigned_write_range_is_checked[2] | 越界拒绝 | ST-32 | 保留 | IMPLEMENTED |
| test_ads_rejects_incomplete_index_pair_and_invalid_symbol_reply | 半对/非法应答拒 | ST-51 | 保留 | IMPLEMENTED |
| test_sum_write_error_vector_is_exact_length | 定长+解码 | ST-32 | **合并**（重复计数） | PARTIAL |

### 6.3 test_subscription.py（8）— ads/subscription.py；marker 显式 module/ads/mock_service/lifecycle（:30-35，**lifecycle 冒充 objective**）；实际 scope=unit（状态机+FakeAdsSession）

| nodeid | Mock | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| test_constructor_rejects_invalid_trigger_interval_and_capacity | FakeAdsSession | 参数域拒绝 | ST-34/51 | 保留 | IMPLEMENTED |
| test_trigger_maps_to_native_trans_mode_and_stays_stable_on_hot_update | 同上 | trans_mode 稳定 | ST-34/20 | 补充（cycle_time/max_delay 未断，:149 名不副实） | PARTIAL |
| test_naive_plc_timestamp_falls_back_to_receiver_utc / test_invalid_device_clock…（2） | 同上 | source=="local" | 时间语义 | 补充（**未钉死 stamp==接收端 UTC**，伪造设备 UTC 可过，:166-169,205-207） | PARTIAL |
| test_aware_device_timestamp_is_converted_to_utc | 同上 | 精确 UTC 等值 | 时间语义 | 保留 | IMPLEMENTED |
| test_queue_overflow_drops_oldest_and_counts…、test_business_callback_failure_is_counted…（2） | 同上 | 溢出/失败计数 | ST-34 | 保留；objective 应 reliability | IMPLEMENTED |
| test_stale_generation_callback_is_ignored_after_hot_update | 同上 | 代次闸门 | **ST-56**（组件级） | 保留 | IMPLEMENTED |

### 6.4 test_concurrency.py（2）— marker module/reliability/mock_service（conftest.py:155-156 一律 mock_service）；实际 scope=unit

| nodeid | Mock | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| test_many_ads_points_have_unique_relative_offsets | **无服务（纯函数）—mock_service 标注不实** | 100 点 10 块偏移 | ST-33 | 迁移至 codec/functional、去 mock_service | IMPLEMENTED |
| test_cancelled_ads_waiter_does_not_release_native_gate | monkeypatch pyads.Connection→FakeConnection | 取消后 close 收敛 | **ST-24**+不伪 CLOSED | 保留 | IMPLEMENTED |

### 6.5 test_fault_injection.py（4）— marker module/reliability/mock_service；实际 scope=unit

| nodeid | Mock | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| test_subscription_start_and_stop_release_registered_handle | FakeAdsSession | [add,del] | ST-34 清理 | 保留 | IMPLEMENTED |
| test_cancelled_start_does_not_lose_late_registration | 同上 | 迟到注册仍注销 | ST-24/54 | 保留 | IMPLEMENTED |
| test_invalid_ads_point_is_rejected_without_network | **无服务—mock_service 不实** | 构造期拒绝零流量 | ST-51 | 保留；修 marker | IMPLEMENTED |
| test_ads_failed_physical_close_remains_uncertain | FaultyConnection.close 抛 OSError | is_uncertain 不伪 CLOSED | 非功能判据 | 保留 | IMPLEMENTED |

### 6.6 test_stability.py（3）— marker module/reliability/slow；test_real_ads_session_soak 另 real_service

| nodeid | Fixture | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| test_ads_compiled_decoder_repeated_reads | 纯函数 1000 轮 | 解码一致 | 非功能 | 保留（scope→unit；slow 过重） | IMPLEMENTED |
| test_ads_notification_planner_soak | 纯函数 5s | 仅计数/size | ST-33 无错位 | **补充**（偏移/数据未比对，"不产生漂移"无法证明，:51-53） | PARTIAL |
| test_real_ads_session_soak | **真实 _ADSVirtualServer（pyads AdsTestServer 真 AMS/TCP）** | 每轮仅断 point_id 与条数 | ST-06/31 | **修复**（单点、point_id 同义反复，value/quality/多点交叉全未断，:96-104） | PARTIAL |

### 6.7 test_integration.py（2）— marker module/functional/real_service ✓；真实 _ADSVirtualServer

| nodeid | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_real_ads_server_single_read_write_and_batch | 单点读/写回读/写 many **单元素** | ST-06 | 保留；**补充**（"batch"仅 1 元素，ST-32 跨块三态未证，:52-55；read_many 重复点断言同义反复） | PARTIAL |
| test_real_ads_notification_registration | 通知回调+stop 后句柄空 | ST-06/34 | 保留 | IMPLEMENTED |

### 6.8 test_contract.py（1）— marker module/functional/fast；module 契约钉扎

test_ads_capabilities：capabilities()=={READ,READ_MANY,WRITE,WRITE_MANY,SUBSCRIBE} 精确集合+is_open False（ST-50）。**补充**：ST-35 要求 listen/interrogate **立即抛错且零协议流量**——ADS listen() 全库无测试（driver.py:794-806 实现无测试命中），"零流量"未证。PARTIAL。

### 6.9 test_st_20_55_56_ads_update.py（4，迁入件）— marker module/real_service/ads/concurrency（无显式 objective，推断 functional）；真实 _ADSVirtualServer + ADSDriver 全栈

| nodeid | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_st_20_hot_update_keeps_session_and_converges_handles | SUCCESS/applied/version==2、session 不重建、旧句柄清零 | **ST-20+ST-58** | 保留 | IMPLEMENTED（真实） |
| test_st_55_post_commit_cleanup_failure_keeps_new_map_and_reports_residual | applied=True+version 保留、APPLY_FAILED/FAULTED、residual_resources 可观察、不假回滚 | **ST-55** | 保留 | IMPLEMENTED（真实） |
| test_st_54_prepare_failure_and_timeout_never_switching_mapping | APPLY_FAILED/TIMEOUT 均 applied=False、映射不切换、不增代 | **ST-54** | 保留 | IMPLEMENTED（真实） |
| test_st_56_concurrent_notification_delivery_survives_hot_update | 并发上送跨热更持续、句柄收敛 | **ST-56** | 保留 | IMPLEMENTED（真实） |

ADS ST 裁定（含迁入件后）：ST-06 PARTIAL（health 缺）、**ST-09 GAP**（ADS 写 UNKNOWN vs CONFIRMED_FAILURE 全缺）、ST-20/54/55/56 COVERED（迁入件真实证据）、ST-24 PARTIAL、ST-25 PARTIAL、ST-26 PARTIAL（NOT_READY 无 ADS 例）、ST-31 PARTIAL（跨块/逐点 BAD 对位缺）、ST-32 PARTIAL（三态/未发送区间缺）、ST-33 COVERED、ST-34 PARTIAL、**ST-35 GAP**（ADS listen 零流量无证据）、ST-50 PARTIAL、ST-52 GAP（轻）、ST-53/58 PARTIAL、ST-59 GAP。非功能"开关 ≥100 轮"GAP。

## 7. tests/core/protocol/iec104/（9 文件，84 nodeids 含迁入）

### 7.1 test_codec.py（19）— iec104/codec.py；unit ✓；marker unit/functional（**无 fast、无协议矩阵可见性**，conftest 无 "codec" 项）

19 例品质映射/9 类解码/BAD 透传/时标 CP56 换算/命令构造边界：ST-08/43/44/48/51。**保留**；与 test_functional 的 build_command 重复 8 例+decode_quality 1 例（问题 7，计数时只计一处）。证据 IMPLEMENTED。

### 7.2 test_functional.py（29）— mapping/codec/driver.update_point_table；marker module/functional/fast；**前 27 纯函数实际 unit（问题 1），末 2 module**

| nodeid（代表+数） | Fixture/Mock | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| 点表/地址/配置校验 13 例（index keys、重复地址、ca/ioa 边界 ×6、CA 必填、命令配置、不可写类型 ×3、监视点带命令选项、只读点用 C_*、未知选项拒绝） | 无 | 拒绝/规范化 | ST-51/48/49 | 保留（改标 unit） | IMPLEMENTED |
| build_command 组 8 例 | 无 | 类型/范围/无回退 | ST-48/49/51 | **删除/合并**（与 test_codec:233-283 同层重复；select=OFF 增量断言并入后删） | IMPLEMENTED |
| test_monitoring_quality_precedence | 无 | 优先级 | ST-44 | **删除**（test_quality_mapping 超集） | IMPLEMENTED |
| test_connected_point_table_update_reuses_locks_and_changes_mapping | **_FakeConnectedSession 桩**（直改 _state/_session 绕过 connect） | SUCCESS/version==1、锁复用、映射切换 | ST-53/22/58 | 保留+**补充**真实会话变体；active_version==1 是人造路径值（真实流 connect=1→commit=2），断言钉人造值需按设计裁定 | PARTIAL |
| test_invalid_connected_table_update_keeps_original_snapshot | 同上 | VALIDATION_FAILED、原快照保留 | ST-53 预提交 | 保留+补充 ST-54 预置句柄撤销 | IMPLEMENTED（本地语义） |

### 7.3 test_integration.py（13）— 全部**真实 c104 TCP 对端**；marker module/functional/real_service ✓

| nodeid（代表+数） | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_iec104_active_read_and_interrogation | read=1500.5 GOOD；站召 any | ST-08 | 补充（COT/CA/IOA/完成证据断言缺失，名实不符，:19-30） | PARTIAL |
| test_iec104_direct_control_reaches_server | CONFIRMED_SUCCESS+从站见命令 | ST-48 | 保留 | IMPLEMENTED |
| test_iec104_spontaneous_listen | 自发上送抵达 | ST-44 | 补充（"无远端注册/召唤"发送计数断言、时标/品质断言，:46-69） | PARTIAL |
| test_iec104_select_before_execute | SBE CONFIRMED_SUCCESS | ST-48 | 补充（select/execute 分阶段证据，:73-105） | PARTIAL |
| test_iec104_negative_control_confirmation_is_definite_failure | 否定确认→CONFIRMED_FAILURE | ST-09/48 | 保留 | IMPLEMENTED |
| test_iec104_general_interrogation_samples_are_isolated_from_listener | GI 归召唤方、监听零镜像 | ST-47/44（§7.4.4/7.4.5） | 保留 | IMPLEMENTED |
| test_iec104_all_five_command_types_with_act_term ×7 | 五型 ACT_CON→ACT_TERM 全链路 | ST-48 线上证据（最强） | 保留；补充 unsettled 拒写（driver.py:519-524） | IMPLEMENTED |

### 7.4 test_fault_injection.py（3）— real/mock 分流与夹具**部分背离**

| nodeid | 当前 marker | Fixture | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|
| test_iec104_disconnect_and_session_recovery | real_service ✓ | **真实 c104** 停/起 | 断连失败可辨+恢复 | ST-09/50 | 保留 | IMPLEMENTED |
| test_close_idempotent_and_old_receive_noop | **mock_service ✗（实为真实 c104）** | 真实 c104+内部直调 _dispatch | close 幂等、旧 Session no-op | ST-50/57 弱版 | 保留+**修复 marker**（mock→real 或拆分；断言仅"不崩溃"偏弱，:29-38） | IMPLEMENTED |
| test_wrong_cot_and_wrong_ca_cannot_complete_active_read | mock_service | **裸对象+_dispatch 内存注入（docstring 自称"真实数据报文"——名实不符）** | 错 COT/CA 不完成 pending read | ST-43 | **迁移**（明确 unit/mock 层）+**补充**真实线上错帧变体；**不得计 ST-43 线上证据**；IOA/Type 错配、多请求防污染未测 | PARTIAL |

### 7.5 test_contract.py（3）— module/functional/fast；前 2 实际 unit

| nodeid | Fixture | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| test_iec104_capability_declarations | 无 | 能力集 4 项 | ST-50/49 | 保留（改标 unit） | IMPLEMENTED |
| test_iec104_batch_methods_reject_without_network | 无 | read_many/write_many 拒绝 | ST-49 | 补充（**subscribe 拒绝全库无测试**，driver.py:668-676） | PARTIAL |
| test_iec104_health_with_active_listener_does_not_send_read | FakeConnection（合法否定 mock） | 出站计数不变 | ST-50 | 保留 | IMPLEMENTED |

### 7.6 test_stability.py（2）— 真实 c104；module/reliability/slow/real_service ✓

| nodeid | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_iec104_repeated_reads_keep_correlated_values | 50 轮同值 | ST-08 | 保留 | IMPLEMENTED |
| test_iec104_long_soak_with_session_replacement | 默认 5s、cycles>0 | ≥100 轮开闭 | **修复**（默认 5s 远不满足"≥100 轮"，:28-47；须调参或补轮数下界） | PARTIAL |

### 7.7 test_concurrency.py（2）— 真实 c104；module/reliability/real_service（reliability 由套件强制，内容偏功能——软错配）

| nodeid | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_same_ioa_parallel_reads_are_correlated | 8 并发同点全对 | ST-24/08 | 补充（同址被 per-address 锁实际串行，"parallel"名过强，:13-21） | PARTIAL |
| test_listen_routes_only_spontaneous_messages | 读响应不进监听 | ST-44/57 | 保留 | IMPLEMENTED |

### 7.8 test_st_45_iec104_listener.py（3，迁入件）— marker [module,real_service,iec104,overload]（无 objective→推断 functional，实为可靠性/过载）

真实 c104+生产 offer() 注入：容量动态配置（256/1）、满队列显式失效+故障隔离、close 收敛——**ST-45 本体**。处置：保留（正是 ST-45 的家）；补 objective=reliability。IMPLEMENTED。

### 7.9 test_st_47_iec104_interrogation.py（10，迁入件）— marker 含 real_service（**高估**：关键流量为 monkeypatch session.send+_dispatch 注入）+`pytest.mark.timeout(None)`（:39，借 pytest-timeout 参数 marker 承载专题名——语义混用）

覆盖：部分完成超时→Incomplete（completed=False/partial 可见/状态清理）、自发/召唤交错隔离、无召唤 COT 静默丢弃、**错误 CA/IOA/Type/COT 不误路由不污染后续**（ST-43 消息级版本，非线上确认）、COT 1/2/3 路由、并发监听扇出。处置：保留（ST-47 消息级主体）；real_service 降级或拆分标注；timeout(None) 语义修正。PARTIAL（真实性标注）。

IEC104 ST 裁定：ST-08 PARTIAL（群/组/计数召唤缺）、ST-09 PARTIAL（**控制超时/取消→UNKNOWN 全缺**）、ST-22 PARTIAL、ST-24 PARTIAL、ST-25 PARTIAL、ST-26 PARTIAL、ST-43 PARTIAL（线上错帧缺）、ST-44 PARTIAL（零远端注册断言缺）、**ST-45 COVERED**（迁入件）、ST-46 PARTIAL（计数/分组召唤、多 CA 缺）、ST-47 PARTIAL（真实对端部分完成变体缺）、ST-48 PARTIAL（unsettled/UNKNOWN/SELECT 拒/写锁缺）、ST-49 PARTIAL（subscribe 缺）、ST-50 PARTIAL、ST-53/54/55 PARTIAL/MISSING（迁入件未覆盖 IEC104 侧）、**ST-52 GAP、ST-57 GAP**（旧代际帧×更新同时到达）、ST-58 PARTIAL。非功能 ≥100 轮 PARTIAL。

## 8. tests/core/protocol/modbus/ + protocol 根（13 文件，120 nodeids 含迁入）

### 8.1 test_functional.py（26）— modbus/codec/mapping/driver；marker module/functional/fast；**17 纯函数实际 unit、9 driver+替身为 module**

| nodeid（代表+数） | Fixture/Mock | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| codec/planner 纯函数 17 例（int/float 往返、coil 严格、非有限拒、越界拒、read_planner 跨桶不合并/span+gap、地址越限拒、input 只读、定长解码） | 无 | 编解码/分组/拒绝 | ST-07/36/37/38/41/51 | 保留（marker 降 unit）；**修复**：test_read_planner_never_merges 未钉死组分构成（:99-106）；test_read_planner_respects_span_and_gap 仅 max_gap=200 | PARTIAL×2 |
| test_modbus_read_plan_cache_reuse_eviction_and_reload | **假 ReadSession**（driver._session 替换） | 缓存复用/容量/update SUCCESS/version==2 | ST-21/25/53/58 | 保留+补充（LRU 淘汰身份、`==`→`is`：175、删除点/UNCHANGED） | PARTIAL |
| test_gap_rejection_falls_back_and_caches_safe_read_plan、test_sparse_point_table_online_verification…、test_unrelated_modbus_protocol_error…（3） | 假 Strict/Unsupported Session | 拆分/缓存/异常分流 | ST-37/53 | 保留（**不得计真实协议证据**，真实证据在 strict 文件） | PARTIAL |
| test_gap_read_does_not_retry_connection_failure | 假 BrokenSession | 不重试 | ST-09 | 保留（同上） | PARTIAL |

### 8.2 test_strict_server_fallback.py（17）— driver+session 全栈；**真实 TCP Modbus 对端（_WireServer 手写 wire 响应器 + 稀疏 pymodbus 从站）**；marker **全部仅 unit（无 objective、无 real_service）——marker 崩坏（问题 9-1）**

17 例全部为**真实协议证据**：空洞拒绝拆一次缓存安全计划、允许空洞单请求、非地址异常不拆、断连/超时/长度错配/功能码错配不重试、重复拒绝不返回部分成功、持久拒绝淘汰坏计划、cache=0 不缓存、20 周期仅 1 次合并请求、重复点保序、**在线更新失败保旧表（ST-53/54）**、稀疏表在线验证、并发独立安全计划。处置：全部保留+**修复 marker**（module/functional|reliability/real_service）。证据 IMPLEMENTED（真实）。小修：test_online_update_failure 补 point_errors 断言。**测试基建缺陷**：`_WireServer.__aexit__` 不回收 per-connection handler（:80-90），`mode="timeout"` 遗留 pending 协程，实测 `-W error::PytestUnraisableExceptionWarning` 下 "Task was destroyed but it is pending"（问题 8-2）。

### 8.3 test_integration.py（7）— 真实 ModbusMockServer（pymodbus 真从站）；module/functional/real_service ✓

read_one/read_many（含重复点保序）、FC04 input registers（raw_payload 实线证据）、FC01/02/05、FC16 单逻辑点、NaN 写零发送 CONFIRMED_FAILURE、双 Unit 隔离、小端字序。**保留**；补充：FC06/FC16 线上区分证据（test_modbus_one_logical_point_fc16）。IMPLEMENTED。

### 8.4 test_fault_injection.py（6）— real/mock 分流与夹具一致 ✓

| nodeid | marker | Fixture | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|
| test_server_disconnect_invalidates_inflight_session、test_restart_requires_explicit_reconnect | real_service ✓ | 真实从站 | ST-09/50 | 保留（restart 补 ST-58 重连不增代） | IMPLEMENTED |
| test_write_ack_lost_returns_unknown_without_replay | real_service ✓ | **WriteResponseDropProxy 真实 TCP 代理** | ST-09/41 UNKNOWN 关键真实证据 | 保留 | IMPLEMENTED |
| test_malformed_modbus_read_response_invalidates_session | mock_service ✓ | FakeClient 顶替 pymodbus | ST-09 | 保留（标记诚实） | IMPLEMENTED |
| test_modbus_failed_local_encoding_never_sends_to_plc | real_service ✓ | 真实从站 | ST-41 | 保留 | IMPLEMENTED |
| test_modbus_queued_write_not_submitted_is_confirmed_failure | mock_service ✓ | 真实 _ModbusSession 未建链 | ST-09 | 保留 | IMPLEMENTED |

### 8.5 test_stability.py（2）、test_contract.py（2）、test_concurrency.py（2）— marker 与夹具一致 ✓

- stability：100 轮稳定+重连 soak（默认 5s 不得充当长稳证据）；保留+注明。
- contract：能力集+四 API 拒绝（**补充**："不产生访问流量"须以真实从站请求计数实证）、未建链写=CONFIRMED_FAILURE。
- concurrency：36 并发点-值不交叉（真实）；cancelled_modbus_caller（FakeClient）close 收敛（ST-24，mock 层真实等价证据缺）。

### 8.6 test_st_26_53_54_point_table_update.py（8，迁入件）— marker [unit,reliability,timeout(None),modbus,mock_service]；**wire 层假会话注入（_OkSession/_FailingSession/_BlockingSession）**

| nodeid | 断言 | 判据 | 处置 | 证据 |
|---|---|---|---|---|
| test_st_53_success_result_exposes_full_contract_fields_and_generation | SUCCESS 全字段（point_errors/resource_state/message）、UNCHANGED 不增代、版本递增 | **ST-53** | 保留 | IMPLEMENTED（事务机级） |
| test_st_53_validation_failure_reports_issue_and_keeps_mapping | VALIDATION_FAILED、逐点 issue 归因、保旧映射 | ST-53 | 保留 | IMPLEMENTED |
| test_st_53_whole_table_failure_does_not_invent_point_issues | 表级错不伪造逐点 issue | ST-53 | 保留 | IMPLEMENTED |
| test_st_26_not_ready_when_session_absent | NOT_READY/FAULTED/不切换 | **ST-26** | 保留 | IMPLEMENTED |
| test_st_26_timeout_does_not_switch_mapping | TIMEOUT/不切换/不增代 | ST-26 | 保留 | IMPLEMENTED |
| test_st_26_partial_application_lists_unverified_nonreadable_points | unverified_points 如实标注 | ST-26 | 保留 | IMPLEMENTED |
| test_st_54_verification_failure_never_switches_mapping_or_plans | VERIFICATION_FAILED、计划保留、恢复后差异化淘汰 | **ST-54** | 保留 | IMPLEMENTED |
| test_st_54_invalid_timeout_arguments_rejected_before_any_io | 参数拒绝先于 I/O | ST-54 | 保留 | IMPLEMENTED |

处置备注：scope 标 unit 而实测 driver 事务机整体（替身 wire）——按"类/状态机"可接受，与 modbus functional 假 Session 行同口径；**不得计真实协议证据**（真实 ST-53/54 证据在 strict 文件）。timeout(None) 同 st_47 语义混用记录。

### 8.7 test_st_40_modbus_param_change.py（5，迁入件）— marker [unit,functional,reload,modbus]；_RecordingSession（区间形状即规划证据）

max_gap=0/8 规划差异、cache=0 不缓存、参数未变计划复用（`is`）、非法参数装配期拒绝——**ST-40 本体**（此前全缺）。处置：保留；补 objective 已有（functional）✓。IMPLEMENTED（事务机级）。

### 8.8 protocol 根 5 文件（46 nodeids）

| 文件（nodeid） | 被测 | 当前 marker | 实际 scope | 断言摘要 | 判据 | 处置 | 证据 |
|---|---|---|---|---|---|---|---|
| test_config_contract.py（16） | 三协议 config.py | module/functional/fast | unit（纯解析） | 端口/net-id/window/slave_id 合法+非法、rtu 拒、**route_auto_add 非官方键拒** | ST-51/**59** | 保留；**补充**：timeout/health_point_id/read_merge_max_gap/read_plan_cache_size 合法+非法、未知键拒绝、非法 word_order（config.py:46-50）无测试 | PARTIAL |
| test_contract.py（11） | driver 公开契约 | module/functional/fast | module（首 2 unit） | 未连接 is_open/health 被动/close 幂等 ×3、能力枚举子集 ×3、批量拒绝 ×3、read_many 位置契约、ProtocolWrite 归一 | ST-50/42/49 | 保留；**修复**：`[ads]` 参数两条件皆 False 空断言通过（vacuous，:56-62）；收紧"枚举子集"弱断言 | PARTIAL×2 |
| test_protocol_registry.py（9） | application/protocol_registry.py+三 Driver | **仅 unit（无 objective）** | 4 unit+5 module | 注册归一/内置类/快速失败/能力集精确/三协议未实现 API 拒绝 | ST-35/42/49/51 | 保留；补 objective=functional；补充拒绝"零流量"证据；_Protocol 桩 update_point_table 同步（契约 §8.1.1.6 要求异步——替身漂移，:114-115） | PARTIAL |
| test_protocol_sample_contract.py（7） | ProtocolSample+iec104 decode_sample | **仅 unit（无 objective）** | unit | timestamp 必填/naive 拒/aware 默认 local、CP56 世纪/时区/回退 | ST-28 双时间 | 保留；补 objective | IMPLEMENTED |
| test_protocol_sample_dual_time.py（3） | ProtocolSample | **仅 unit（无 objective）** | unit | device_time/receive_time 分离、naive 拒 | ST-28 | 保留；补 objective | IMPLEMENTED |

Modbus ST 裁定（含迁入件）：ST-07 IMPLEMENTED（FC06/16 线上区分小缺口）、ST-09 PARTIAL（写中途断连/写取消缺）、ST-21 PARTIAL（LRU 淘汰身份/容量 1、64 缺）、ST-24 PARTIAL、ST-25 PARTIAL、**ST-26 COVERED**（迁入件）、ST-36 IMPLEMENTED、ST-37 PARTIAL（read_merge_max_gap=0/2/8 扫描——**st_40 迁入件已覆盖 0/8**、重叠读地址缺）、ST-38 PARTIAL（125 边界成功/2000 位上限缺）、ST-39 PARTIAL（容量 1/64、LRU 换位缺）、**ST-40 COVERED**（迁入件）、ST-41 PARTIAL（写异常码/回显错配/响应错配→UNKNOWN 三分支缺）、ST-42 PARTIAL（零流量未实证）、ST-50 PARTIAL、ST-51 PARTIAL（新增键覆盖缺）、**ST-52 MISSING**、ST-53 PARTIAL→迁入件后大部分状态已闭、ST-54 COVERED（迁入件）、ST-55 N/A 或 MISSING（Modbus 无提交后句柄失败路径，DEGRADED 不可达——待裁定）、ST-58 PARTIAL（重连不增代缺）、ST-59 PARTIAL。

## 9. tests/core/performance/（2 脚本，不被 pytest 收集）

- `read_pipeline_benchmark.py`、`read_plan_benchmark.py`：Modbus 读管线/读计划微基准（Mock 开销），**文件名不匹配 test_*.py 不被收集**；docstring 仍写旧路径 `tests/benchmarks/...`（陈旧）。**CORE-UC-01 非功能（100 设备×100 点 DTO 创建/语义身份 P50/P95/峰值内存）与观测开销 ≤5% 实测、开闭 ≥100 轮均无任何可收集 nodeid**（问题 3/6/10）。

---

## 10. 问题分类台账（10 类，可定位）

### 1 归属错误（Scope 不符实际）
- tests/core/diagnostic/test_network.py:144-428 10 例真实 loopback/子进程标 unit（应 module）；test_firewall.py:195,210 同；test_protocol_diag.py 全 15 例契约替身完整流标 unit（应 module）。共 27 nodeids。
- tests/core/protocol/modbus/test_strict_server_fallback.py:171-441 全 17 例真实 TCP 对端标 **unit**（应 module+real_service）。
- tests/core/protocol/{ads,iec104}/test_functional.py 纯函数标 module（应 unit，与同类 test_codec=unit 矛盾）；iec104/test_contract.py 前 2 例同。
- tests/core/lifecycle/test_st_30_observability_assembly.py:41 标 unit 实为 module（审查中由 cross_module 改来，曾以非法 scope 触发 UsageError 中止全目录运行）。
- tests/core/protocol/modbus/test_functional.py 17 纯函数、test_config_contract.py 16 纯解析标 module（低严重度，策略性）。

### 2 违反冻结设计的测试：未发现硬违反。疑点 1：iec104/test_functional.py:217 `active_version==1` 钉绕过 connect() 的人造路径值（真实流 connect=1→commit=2），与 ST-58 读法待裁定。

### 3 未覆盖 TC/ST/异常分支（缺口清单，按 ST；* = 迁入件后已闭）
- **CORE-TC-01：ST-03（语义身份确定性/变更随内容）全缺——`src/core/configuration/semantic_identity.py` 在 tests/core 零测试；ST-04（并发读/无共享可变缓存）全缺；ST-05（config_hash 缺失/畸形→CORE-UR01-E02 分类返回，runtime_config.py:99-107）全缺；ST-01 半缺（入参未修改/快照冻结）；ST-02 半缺（量纲冲突、设备→点表缺失、协议不一致、冲突 BusinessPoint/DeviceModel、E01 分类）；ST-14 半缺（双调用方交换）；ST-28 半缺（全局 Hash/语义身份一致性）；ST-15 缺 value_objects 拒绝分支（ConnectionEndpoint :31-40、Protocol :17-21、DataType.coerce）**。
- CORE-TC-02：ST-09 控制超时/取消→UNKNOWN（IEC104 全缺、ADS 全缺、Modbus 写侧 2 分支缺）；ST-16 ICMP 超时独立工况/tcp_probe timeout 边界；ST-17 候选子串误配（firewall.py:119）；ST-18 取消路径 shield-close（protocol.py:111-116,171-175）全缺；ST-19 benchmark Deadline 分支（:176-188）/分位正确性数值断言缺；ST-22 在途旧请求收敛环缺；ST-25 删除点/UNCHANGED 缺；ST-26*；ST-29 FAIL+close 保持 FAIL 分支/benchmark 关闭失败/错误码断言缺；ST-31 跨块/逐点 BAD 对位缺；ST-32 三态/未发送区间缺；ST-34 周期参数生效/DTO 接线缺；ST-35 ADS listen 零流量证据缺；ST-37 重叠读地址缺；ST-38 125 边界/2000 位上限缺；ST-39 容量 1/64/LRU 换位缺；ST-40*；ST-41 写异常码 1/2/3/回显错配/响应错配三分支缺；ST-42/49 "零流量"未实证、IEC104 subscribe 拒绝缺；ST-43 线上错帧证据缺；ST-44 零远端注册断言缺；ST-46 计数/分组召唤/多 CA 缺；ST-48 unsettled/UNKNOWN/SELECT 拒/写锁缺；ST-50 health 成功/重入缺；ST-51 新增键/未知键缺；**ST-52 三协议全缺**；ST-53 余状态/字段缺（迁入件后大幅收敛）；ST-55 Modbus DEGRADED 路径 N/A 待裁定；ST-57 全缺（旧代际帧×更新）；ST-58 重连不增代/重建重计数缺；ST-59 Modbus/ADS 未知字段拒绝缺。
- CORE-TC-03：ST-10 整装配开/关等价缺；ST-11 并发关联链无串扰/gRPC-Trace 出口故障缺；ST-30 真实 Trace/无重复埋点/MetricsServerInterceptor 缺；ST-60 HTTP 中间件/出站双向传播/无双重上报直证缺。
- CORE-TC-04：ST-13 代际竞态缺；ST-23 pending_restore 重试缺；**ST-27 全缺**（重连后缓存/update_point_table）。
- 非功能：DTO 100×100 P50/P95（UC-01）MISSING；观测开销 ≤5% 实测 MISSING；**资源开闭 ≥100 轮 MISSING**（iec104/modbus long_soak 默认 5s、watchdog 1.5 轮均不满足）。

### 4 断言不足（名称承诺>断言证明）
- tests/core/diagnostic/test_network.py:212-232 **test_scan_concurrency_is_bounded 断言恒真无法失败**（去重后仅 1 探测）——最严重。
- tests/core/configuration/test_shared_domain_and_typed_domain.py:237 恒真算术式冒充 convert_value 断言；:182-192 "不得虚构基准"无断言。
- tests/core/diagnostic/test_network.py:58-69（rtt 解析值）、:263-274、:340-346（*_is_unknown 未断 status）、:185-190（closes_writer 未观测 close）。
- tests/core/diagnostic/test_benchmark.py:42-43（p50 分位正确性）。
- tests/core/diagnostic/test_protocol_diag.py:146-163（findings code）。
- tests/core/lifecycle/test_log_setup.py:35（request_filter 未查）、test_diagnostic_result.py:64（result 冻结未断）、test_watchdog.py:180（stop 反事实弱）、:244（repeated cycles 实为 1.5 轮）。
- tests/core/protocol/ads/test_stability.py:51-53,96-104（soak 未比对数据/串点未断）、test_subscription.py:149,166-169,205-207（周期/时间值）。
- tests/core/protocol/iec104/test_integration.py:19-30,46-69,73-105（召唤/监听/SBE 证据）、test_concurrency.py:13-21（parallel 名过强）、test_stability.py:28-47（long_soak）、test_fault_injection.py:29-38（仅不崩溃）。
- tests/core/protocol/modbus/test_functional.py:99-106（组分构成）、:175（`==` 应 `is`）、test_contract.py:27-34（零流量无支撑）。
- tests/core/protocol/test_contract.py:56-62（**[ads] 空断言 vacuous**）、:50-52（能力子集过弱）。

### 5 Mock/Fake 冒充真实确认
- tests/core/protocol/iec104/test_fault_injection.py:38-73 docstring 自称"真实数据报文"实为裸对象内存注入——**不得计 ST-43 线上证据**。
- tests/core/protocol/iec104/test_st_47_iec104_interrogation.py:34 标 real_service 但核心证据为 monkeypatch 注入——真实度高估。
- tests/core/protocol/ads/test_stability.py:59-109 真实对端但断言同义反复（价值上未达真实确认强度）；test_functional.py:172-248 桩路径 ST-53/58 为人造值。
- 记录（预期做法非违规）：diagnostic OS 工具 monkeypatch、firewall FakeProcess 超时 kill 假证据、modbus 假 Session 四例（真实证据另有 strict 文件承载）。
- 反向错标：iec104 test_close_idempotent（真实 c104 却标 mock_service）；ads 两个纯测试带 mock_service 却无服务（方向保守不虚增真实证据）。

### 6 无执行证据却计入验收
- 全部 542 nodeid 本环境实跑通过，无 skip/xfail——无"从未执行计 PASS"。
- 但：① tests/core/performance/ 两脚本不被收集，UC-01 非功能无任何可执行 nodeid；② iec104/modbus long_soak 默认 5s 若按默认计入"长稳"不成立；③ st_30 tracing 测试自记 OTLP NOT_RUN 不得据其宣称"Trace 正常"；④ CI `-m` 选择使 92 diagnostic + 76 lifecycle 等推断 objective 用例**实际不被门禁执行**（若以 CI 绿为凭据即属无执行证据）。

### 7 同一 TC 重复计数
- ads：test_codec:81-87 ≡ test_functional:73-81；test_codec:123-126 ≡ test_functional:93-95；test_codec:144-146 ≈ test_functional:111-114。
- iec104：build_command 8 例 test_codec:233-283 ↔ test_functional:120-162；decode_quality :53-61 ↔ :165-169。
- modbus：假 Session ↔ strict 真实对端四对同判据（真实证据只计 strict）；未实现 API 拒绝三处（modbus/test_contract:21、registry:241、root test_contract:56）；能力集声明两处；ProtocolWrite 归一两处；registry:143 ↔ :289 近重复。
- configuration：test_shared_domain :93-105 与 :182-192 同输入重复正向计数；test_rpc_boundary:90-98 与 :101-109 双重判负。
- lifecycle：test_watchdog:277 ↔ :340 同场景重复断言。
- 勿双计：ST-29 to_dict（lifecycle 覆盖）与 diagnostic 侧；test_stability ads:13-26 与 codec 循环包装。

### 8 废弃测试/fixture/兼容逻辑
- tests/core/diagnostic/test_protocol_diag.py:10-11 docstring 引用不存在的"tests/cli diagnose 套件"（陈旧）。
- tests/core/performance/*.py docstring 旧路径 tests/benchmarks/。
- tests/core/protocol/modbus/test_strict_server_fallback.py:80-90 _WireServer.__aexit__ 不回收 handler 任务（实测泄漏告警）。
- tests/fixtures/servers/ads_virtual.py:43-58 EndpointPlan.port/options 死字段（start() 恒用 _ADS_TCP_PORT，传其它端口被静默忽略）。
- tests/core/protocol/test_protocol_registry.py:114-115 _Protocol 桩 update_point_table 同步（冻结契约要求异步）——替身契约漂移。
- 双同名 fixture `iec104_server`（protocol/conftest 遮蔽根 conftest 的 IEC104MockServer）——陷阱记录。

### 9 Marker 与实际不一致
- **tests/core/protocol/modbus/test_strict_server_fallback.py 全 17 例仅 unit、无 objective、无 real_service**（实测 marker dump 确认）。
- **tests/core/protocol/{test_protocol_registry,test_protocol_sample_contract,test_protocol_sample_dual_time}.py 19 例无 objective**（违反"恰一 scope+一 objective"）。
- tests/core/protocol/conftest.py:105-112 `_TEST_MARKERS` 无 codec/strict_server_fallback 项——iec104/test_codec 19 例对协议矩阵不可见且无 fast（`-m fast` 漏选）。
- iec104 test_close_idempotent_and_old_receive_noop 真实 c104 标 mock_service（conftest.py:136-148 前缀表误伤）。
- ads conftest.py:155-156 对 ads fault/concurrency 一律 mock_service——test_concurrency:13、test_fault_injection:104 无服务却带 mock_service。
- test_subscription.py:30-35 `lifecycle`（DG 场景 marker）冒充 objective；queue_overflow/callback_failure 应 reliability。
- diagnostic 4 文件 0 显式 marker，92 例 objective 全靠推断；8 例应 reliability（test_network:185,376,392、test_firewall:195,235、test_benchmark:154、test_protocol_diag:176,187）。
- lifecycle 7 文件 76 nodeid 无显式 objective；test_watchdog ST-23 故障类应 reliability。
- iec104 test_concurrency 整文件强制 reliability（内容偏功能）；ads test_stability:23 毫秒级用例带 slow。
- test_st_47_iec104_interrogation.py:39 `pytest.mark.timeout(None)` 借 pytest-timeout 参数 marker 承载专题名（语义混用）；test_st_26_53_54 同。
- pyproject.toml:210-211 将 reliability 归"Auxiliary"注释与 objective 三元组矛盾（治理口径）。
- 迁入件 test_st_45/st_47/test_st_20_55_56 无显式 objective。

### 10 调用方/CI 选择问题（仅记录）
- tests/conftest.py:45-98（trylast）推断 objective 晚于 `-m` 去选：实测 `pytest tests/core/diagnostic --collect-only -m functional` = 92 全落选；`lifecycle -m "functional or reliability or performance"` = 15/91。scripts/ci_gate.py 按 objective 选择时全部推断型用例静默漏测。
- strict_server_fallback 因只有 unit 会落入 unit 集合，按 module/real_service 的验收运行漏掉 Modbus 唯一真实空洞回退证据。
- test_codec（ads 27+iec104 19）无 fast——`-m fast` 漏 46 个最快纯测。
- 6 文件跨目录迁移（cross_module→tests/core）在审查中进行，git status RM 未提交；其中 test_st_30 曾以非法 scope 中止全目录运行（tests/conftest.py:72-75 单个坏 marker 阻断全部）。
- tests/core/performance/* 不被收集，性能门禁 `-m performance` 选不到 Core 非功能项。

---

## 11. 处置统计（nodeid 主处置，复合处置取首要动作）

| 处置 | 数量（约） | 代表 |
|---|---|---|
| 保留 | ≈395 | 大部分 domain/架构/真实协议集成 |
| 迁移（Scope/归属重标） | ≈57 | diagnostic 25、strict_server_fallback 17、iec104/ads functional 纯函数改 unit 等 |
| 修复（断言/marker/无效测试） | ≈22 | scan_concurrency 恒真、恒真算术式、ads soak 断言、marker 崩坏、_WireServer 泄漏 |
| 补充（补断言/补缺口） | ≈56 | ST-03/04/05、ST-27、ST-52、非功能 3 项、各处断言加强 |
| 删除/合并（重复计数） | ≈12 | ads 3、iec104 9 |

## 12. Fixture/Mock 违规清单（汇总）

| 位置 | 问题 | 类别 |
|---|---|---|
| iec104/test_fault_injection.py:38-73 | docstring 自称真实报文，实为内存注入，不得计 ST-43 线上证据 | 5 |
| iec104/test_st_47_iec104_interrogation.py:34 | real_service 高估（monkeypatch 注入为核心证据） | 5 |
| iec104/test_functional.py:172-248 | 桩路径 active_version/在线校验为人造语义 | 5（记录） |
| ads/test_stability.py:96-104 | 真实对端+同义反复断言（真实确认强度不足） | 4/5 |
| iec104/test_fault_injection.py:25-38 | 真实 c104 标 mock_service（反向错标） | 9 |
| ads/test_concurrency.py:13-29、test_fault_injection.py:104-113 | 无服务标 mock_service | 9 |
| diagnostic/test_firewall.py:235-261 | FakeProcess 假 kill 证据（firewall 超时回收无真实证据） | 5（记录） |
| modbus/test_functional.py:139-356 假 Session ×5 | 不得计真实协议证据（真实证据在 strict 文件） | 记录 |

## 13. Marker 问题清单（汇总，见问题 9 完整版）

strict_server_fallback 17 例 marker 崩坏；根 3 文件 19 例缺 objective；diagnostic 92 例/lifecycle 76 例缺显式 objective 且推断不可选择；iec104 close_idempotent real/mock 颠倒；ads 一律 mock_service 误伤 2 例；subscription lifecycle 冒充 objective；codec 无 fast/协议矩阵；timeout(None) 语义混用 2 处；pyproject reliability 归属注释矛盾；st_30 scope 争议。
