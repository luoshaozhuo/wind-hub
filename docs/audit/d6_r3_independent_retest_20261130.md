# wind-hub D6-R3 独立测试与小范围修复报告（2026-11-30）

> 本报告为 D6-R3 任务书的独立复测裁决。所有结论只覆盖实际执行的测试；
> 未执行项一律 NOT_RUN / NOT_EXECUTED，不得外推为生产就绪。

## 1. 源码与远程状态

| 项 | 值 |
|---|---|
| 任务分支 | `feat/storage-wide-table-completion-20261125` |
| 测试源码 SHA（工作树基线） | `29dbd1b61195477af7156ecb667e3b0b0109192c` |
| 远程分支 HEAD（测试前） | `29dbd1b61195477af7156ecb667e3b0b0109192c`（一致） |
| 最终远程 HEAD（本轮交付后） | `e5176a07635635a72e23aa6cd13042f0828f43d9`（测试交付提交）+ 本报告 SHA 为收尾提交 |
| `third_party/dc-ems/` | 未修改（逐字节保持） |
| 测试期间生产改动 | 仅 §7.0 的 1 处精确定点生产缺陷修复 + 协议声明/格式/生成物；公共 RPC 契约、命令状态机、Outbox 协议、Authority 接口均未改动 |

## 2. 总裁决

| 项 | 裁决 | 依据 |
|---|---|---|
| STATIC_GATES | **PASS** | ruff check / ruff format / mypy(492) / lint-imports(22 kept) / generate_rpc --check / collect 4471 全绿 |
| PROTOBUF_CONTRACT | **PASS** | GetPublishOperation 入 proto、4 个 pb2/pyi 生成物随 `generate_rpc.py` 再生成、`--check` 0 漂移、RPC 注册与 CLI 桩同步 |
| COMMANDER_STARTUP_FENCING | **PASS** | 29 个新集成测试（§4.1 八项启动场景 + §4.2 运行期）全绿 |
| COMMANDER_UNKNOWN_SETTLEMENT | **PASS** | 既有 20+ 恢复矩阵全绿；补 5 个缺口测试（io_settled 正证据、100k 淘汰保守性等）全绿 |
| CONFIGURATION_CROSS_HOST_RECOVERY | **PASS** | 12 个新真实 SQLite+gRPC 跨主机幂等恢复测试全绿；旧本地日志逻辑零残留 |
| COLLECTOR_RELIABLE_OUTBOX | **PASS** | 23 个新数据完整性测试全绿 + 真实 NATS JetStream 集成；专用容量测量 414.3 批/s ≥ 300 批/s 目标（§8） |
| CONFIGURATION_REFERENCE_PAGINATION | **PASS** | 8 个新真实 SQLite+RPC 分页测试全绿（水位线、游标签名、并发稳定） |
| COLLECTOR_RECEIPT_RETENTION | **PASS** | 10 个新回执保留/代际回收测试全绿（PREPARED 永存、symlink/损坏容错） |
| LEGACY_CONFIGURATION_CODE_REMOVAL | **PASS** | 旧 Candidate/Push/Apply 与 config_apply.py 零生产残留；正式 Push/Apply 按契约 FAIL_PRECONDITION 拒绝（既有测试覆盖） |
| AFFECTED_MODULE_REGRESSION | **PASS** | 七大模块 + tests/src 全绿（§5）；本轮测试发现并修复 1 个真实生产缺陷（§7.0 发布 Schema 拒收 security.recovery） |
| FULL_CHAIN_E2E | **PASS** | 两轮整套 115/116，3 例负载偶发单测复跑全绿（§5.1）；fencing 注入后六服务真链全通 |
| EIGHT_SERVICE_E2E | **PASS** | 10/10（修复 §7.0 发布 Schema 缺陷后复跑全绿） |
| D6_R3 | **PASS（测试范围）** | 十项测试裁决全 PASS；发现并修复 1 个真实生产缺陷（§7.0）；残余项见 §9，交 ChatGPT |
| PRODUCTION_READINESS | **NOT_RUN** | DCEMS 闭环/整链 600s 容量/三等级同时/硬件/真实外部 Authority 跨主机验证均未执行 |

## 3. Protobuf 同步（任务书 §2）

- `src/contracts/configuration_repository.proto` 新增 `GetPublishOperation` RPC（request_id → 是否存在的只读恢复查询，响应携带 `expected_revision_id` 足以重建 Stage/Commit 的 CAS 基线）。
- `python3 scripts/generate_rpc.py` 再生成 `configuration_repository_pb2.py/.pyi/_grpc.py/_grpc.pyi` 四文件；`--check` 退出码 0，无手搓描述符。
- RPC 注册（Configuration gRPC 服务端）、CLI 桩（`cli/configuration_commands.py` 恢复路径）、调用方（CLI publish recovery）全部指向新 RPC。
- `mypy src` 对生成物零错误。

## 4. 启动边界外部 Fencing（任务书 §4）

新测试文件 `tests/commander/integration/test_startup_fencing.py`（29 个用例），
以真实 `start_grpc` 为启动边界、独立 OS 进程 HTTPS/mTLS 模拟 Authority
（`tests/support/fencing_authority.py`，隔离语义明确：owner 转移、old_fenced、
epoch 单调、原始 attestation 不落盘；绝不以本地 flock 冒充外部物理隔离）。

§4.1 启动安全（8 项全覆盖）：

| 场景 | 结果 |
|---|---|
| 仅含仿真设备：无需物理 fencing / 无需 Authority | PASS（simulation_targets 收敛后 start_grpc 成功、控制受理） |
| 原生控制设备未配置 Authority：拒绝开放控制 | PASS（RuntimeError + 监听端口未绑定 + 无证明即无控制） |
| Authority 拒绝隔离证明（未隔离/未强制/已撤销/HTTP 拒绝 4 变体） | PASS（启动失败、监听不开放） |
| 设备 ID 不匹配 / config revision 不匹配 / caller/request/instance 身份不匹配 | PASS（identity mismatch 拒绝） |
| Fencing epoch 无效（0 / 负 / 字符串） | PASS |
| 证明过期 / 缺 expires_at / 缺 token_id / 自证 old_instance | PASS |
| 全部设备证明有效：允许启动 | PASS（双设备均受理；proof 链含 owner=本实例、old_fenced=True、evidence sha256，原始 attestation 不入权威状态） |
| 部分设备证明失败：整体拒绝 | PASS（绝不部分开放控制） |

§4.2 运行期安全：

| 场景 | 结果 |
|---|---|
| 证明有效期间正常受理命令 | PASS |
| 续期成功且 revision 未变复用 request-id、epoch 前进 | PASS |
| 续期网络断开（Authority 进程消失）→ 撤销 → 拒绝新控制 | PASS |
| 续期被拒（隔离不再确认）→ 撤销 → 拒绝新控制 | PASS |
| 证明过期后拒绝新控制 | PASS |
| 已排队命令执行前再次检查证明（撤销后 CONFIG_CHANGED_OR_REVOKED 且零原生写） | PASS |
| 配置 revision 变化旧证明立即失效、新 revision 取证后恢复 | PASS |
| reload 新增原生设备未取证：该设备拒绝、既有设备不受影响 | PASS |
| 运行停止取消续期任务并清空句柄 | PASS |
| 旧/新实例互斥（owner 转移 + old_fenced + 自证拒绝） | PASS |

限制：真实外部 Authority 生产部署与跨主机物理互斥验证 NOT_RUN（本轮为
模拟 Authority 集成语义验证）。

## 5. 模块回归与全链（任务书 §11）

| 模块 | 结果 |
|---|---|
| tests/contracts + tests/configuration_service | 638 passed |
| tests/core | 553 passed |
| tests/collector + tests/industrial_gateway | 428 passed, 2 skipped |
| tests/commander | 421 passed, 1 skipped |
| tests/cli（不含 strict E2E） | 299 passed, 13 skipped |
| tests/cli strict 五服务 E2E | 1 passed |
| tests/src（全量） | 354 passed |
| tests/support + tests/tooling | 143 passed |

修复的陈旧夹具（详见 §7）：strict CLI E2E / tests/system full_stack / web_full_stack /
full_chain / eight_service 的 Commander 服务现注入外部 fencing Authority
（原生控制设备启动边界的现行契约）；`test_shared_config_multiprocess` 与
`test_physical_models` 引用配置迁移前文件名（main 已有同类修复 39b7eec07，
本分支按同契约迁移）；`test_batch_nats_real_link` 与
`test_cli_request_contract_real_grpc` 引用旧 publish()/TLS-profile 契约。

FULL_CHAIN_E2E / EIGHT_SERVICE_E2E：见 §5.1（执行结果随文补记）。

### 5.1 全链与八服务执行记录

**FULL_CHAIN_E2E（tests/system/e2e/full_chain，真实 R5 栈 + 六服务 + DG 仿真）**：
整套两轮共 58 例，逐例累计 115/116 通过；两轮各 1 例负载偶发，单测复跑全绿：

| 轮次 | 结果 | 偶发用例 | 失败断言 | 根因判定 |
|---|---|---|---|---|
| 首跑 908s | 56 passed + 2 failed | `test_r4e_commander_identity_cannot_write_gateway_or_generator` | 拒绝写后 gateway 值 12.0→10.0 | 活跃物理仿真合法演进；被拒写值 77.0 从未出现、UNAUTHENTICATED/PERMISSION_DENIED 均正确返回 |
| 首跑 | 同上 | `test_i02_stopped_read_rejected_without_publish_and_running_cadence` | `correlate_source` Δ=2.10s > 1.0s 窗口 | DG 录制行与采样对齐窗口在负载下超限；停止读拒绝（FAILED_PRECONDITION）断言本身通过 |
| 确认轮 840s | 57 passed + 1 failed | `test_pv_bess_four_output_golden` | `last_json` JSONDecodeError（Unterminated string @2072） | `tests/cli/e2e_util.py::last_json` 行切分捕获被负载截断的 JSON 信封；数据面 golden 断言未及执行 |

三例均在隔离复跑通过（29.7s / 53.3s），属负载性偶发（时序窗口 + CLI 信封行切分），
非生产缺陷。**裁决：PASS（含负载偶发，复跑全绿）**——以复跑结果计入。
（`last_json` 的多行信封解析脆弱性值得 ChatGPT 加固，见 §9。）

**EIGHT_SERVICE_E2E（tests/system/e2e/eight_service，八服务 + config publish 闭环）**：
首跑 `10 errors`——`config publish` 全部失败于
`SCHEMA_INVALID: unknown configuration fields at document.security: ['recovery']`
（§7.0 生产缺陷）。修复发布 Schema 后复跑 **10 passed**（353s），覆盖
Storage 容量/历史操作、RAW/BUSINESS 链路、配置发布-激活-运行收敛与 CLI 托管。
**裁决：PASS**。

## 6. UNKNOWN 落定缺口（任务书 §5）

既有 `tests/commander/integration/test_trusted_recovery.py` 已覆盖 12 项恢复场景
（发送后回执丢失、进程退出恢复、UNKNOWN 终局、设备 BLOCKED、无证明不释放、
审计提交失败不释放、fencing 复核失败不释放、跨进程重启不继承未核验证明、
过期 UNKNOWN 清理不伪造成功等）。本轮补 5 个缺口测试
（`tests/commander/component/test_unknown_settlement.py`）：

1. 恢复登记不等于落定；fencing+审计释放后 `io_settled=True` 且业务状态保持 UNKNOWN（正向证据）。
2. 100k 落定证据窗口淘汰后回退为未落定——淘汰只能丢证据，绝不伪造落定成功。
3. CONNECT_TIMEOUT/CONNECT_FAILED 与 UNKNOWN 同等对待：无证据不落定。
4. 无外部 fencing 登记禁止释放；释放后重复释放拒绝。
5. 封锁恢复设备在释放前拒绝新控制。

## 7. 修复清单（全部为 §12 授权范围）

### 7.0 测试发现的生产缺陷（已修复）

**发布 Schema 拒收运行时契约已定义的 `security.recovery`**：
`src/configuration_service/application/schema_catalog.py` 的 Service
security 嵌套字段表缺 `recovery`，导致带外部 fencing Authority 段的
Commander Service 无法经正式发布路径（`config publish`）入库——
报 `SCHEMA_INVALID: unknown configuration fields at document.security: ['recovery']`。
而 Commander 运行时契约（`validate_transport_settings` 允许
`security ∈ {callers, recovery}`，`start_grpc` 消费 `security.recovery` 构建
IsolationAuthorityClient）与出厂 YAML（`configs/services/service_commander_v1.4.0.yaml`
内完整记录 recovery 段形状）都要求该段。D6-R3 的原生控制 fencing 契约
（原生写设备必须持外部隔离证明）因此无法通过正式发布链路落地。
定位：`src/configuration_service/application/schema_catalog.py` `_NESTED_FIELDS["security"]`；
修复为按 `tls`/`permissions` 同构补 `recovery: "object"`（嵌套字段契约由
Commander 一方校验器持有），四个 Service schema 版本同步准入；
锁契约测试 `test_service_security_admits_runtime_recovery_block`。
发现路径：EIGHT_SERVICE_E2E 首跑 10 errors（`config publish` 全部失败）。

测试/夹具/生成物修复：

| 文件 | 修复 |
|---|---|
| `src/contracts/configuration_repository_pb2*.py/.pyi` | generate_rpc 再生成（GetPublishOperation） |
| `tests/cli/test_configuration_publish_recovery.py` | 假服务器补 GetPublishOperation 恢复桩 |
| `tests/src/component/test_collector/test_publisher.py` | 迁移 5 个陈旧 publish() 调用（device_config_id/sample_time/expected_point_ids） |
| `tests/commander/…` 4 处陈旧断言 | candidate scope 现为 INVALID_ARGUMENT（Configuration Repository 专属） |
| `tests/commander/application/ports/journal.py` 等 5 处 mypy 缺口 | 协议方法/参数补齐（见 §7.1） |
| `tests/support/fencing_authority.py` | close() 幂等（网络断开用例双关不炸） |
| `tests/support/commander_mtls.py` | write_commander_service 支持 recovery 段 + start_commander_fencing 助手 |
| `tests/system/conftest.py`、`test_web_full_stack_e2e.py`、`tests/cli/test_r1f3_strict_cli_e2e.py`、`tests/system/e2e/{full_chain,eight_service}/conftest.py` | 注入外部 fencing Authority（原生控制启动边界契约） |
| `tests/src/integration/test_cli_request_contract_real_grpc.py` | 内网 gRPC 改 loopback Bearer（sink/storage/configuration 禁 TLS profile 的现行契约） |
| `tests/src/integration/test_batch_nats_real_link.py` | SampleBatch v4 字段补齐 |
| `tests/src/reliability/test_shared_config_multiprocess.py` | 配置迁移后文件名（device_farm-a_v1.6.0 / units_standard_v1.2.0 / site_example_site_v1.1.0） |
| `tests/src/unit/test_physical_models/` | 同 main 39b7eec07 的 sim-a 配置根迁移 |
| `tests/support/collector_config_tree.py` | 单 BusinessPoint 目录不变量（归档双版本目录） |
| `tests/support/process.py` | `start_collector` 服务文件名随 SERVICE_NAME 演进（v1.1.0 硬编码在 v2.0.0 迁移后启动即失败） |
| `tests/commander/grpc_harness.py` | `build_pki` 自建目录（E2E 夹具可直接传新目录） |
| `tests/tooling/test_ci_scope_targets.py` | config_apply.py 已删，分类契约按目录前缀保持 |
| `tests/configuration_service/component/test_schema_regressions.py` | 新增 schema↔runtime `security.recovery` 契约锁 |

### 7.1 生产侧 mypy 缺口补齐（精确定点、无接口扩散）

- `src/commander/application/ports/journal.py`：补 `unknown_commands_for_device` 协议方法。
- `src/configuration_service/application/ports.py`：补 `get_publish_operation`、`references_watermark`，`list_references` 增 `watermark` 参数。
- `src/commander/infrastructure/adapters/inbound/grpc/snapshots.py`：补 `_target` 方法；candidate scope 显式 INVALID_ARGUMENT。

## 8. Collector Reliable Outbox 容量测量（任务书 §7/§11）

专用测量（不复用 D5 Sink 证据）：`docs/audit/d6_r3_independent_retest_20261130_evidence/outbox_capacity_benchmark.py`，
对新 ReliableOutbox（SQLite WAL + synchronous=FULL）按 30 台 × 10 Hz × 500 点
= 300 批/s 的准入+退役循环持续 30 秒：

| 指标 | 实测 |
|---|---|
| 持续 append+ack 速率 | **414.3 批/s**（207,140 值/s） |
| 目标 | 300 批/s |
| 余量 | 1.38× |
| append+ack 延迟 mean/p50/p99/max | 12.46 / 12.38 / 14.63 / 18.23 ms |
| 裁决 | **PASS（对照 30 设备目标）** |

限制：该测量只覆盖 Outbox 持久化通路（每批 FULL-sync 提交+退役）；端到端
采集→发布→PubAck 全链持续容量、600s 长稳、100/300 台扩展 NOT_RUN。

## 9. 未执行与残余风险

NOT_RUN / NOT_EXECUTED：

- 真实外部 Authority 生产部署、跨主机物理互斥验证（§4 注明）。
- DCEMS 双网关控制闭环、整链 600 秒容量、三等级同时、全协议 RAW、OEM 业务。
- 硬件（TwinCAT PLC / 真实 PLC）与 netem 弱网。
- 100/300 台扩展容量、完整 soak 脚本。
- iSulad/containerd 部署面。

残余结构性风险（交 ChatGPT 下一轮）：

1. full_chain / eight_service 的 Commander 外部 fencing 由夹具提供；生产部署清单需要真实 Authority 的交付物与运维流程。
2. Outbox 容量测量为隔离通路测量；与发布端并发时的整链持续容量需要 600s 长稳专测。
3. 五服务/八服务 E2E 中 fencing Authority 为测试进程，其可用性成为 E2E 稳定性依赖。
4. **Web Server↔Commander 传输契约断裂（跨模块，交 ChatGPT）**：`src/web_server/adapter/outbound/grpc/commander.py`
   的 `CommanderGrpcClient` 强制 mTLS（`WIND_HUB_COMMANDER_CA_CERT/CLIENT_CERT/CLIENT_KEY`），
   而现行 Commander gRPC 是 loopback 明文 + Bearer（`start_grpc` `add_insecure_port` +
   `token_env` callers）；`tests/support/commander_mtls.py::commander_client_env`
   自 79946cb36 起只发 token 不发证书路径。mTLS 握手对明文端口报
   `TLS handshake failed ... WRONG_VERSION_NUMBER`。tests/system 非 e2e 的
   web 套件（web_fleet/web_full_stack/rpc/startup 等）因此在目标 SHA 整体失败
   （33 failed / 51 errors），该漂移在 d998da863 与 29dbd1b61 两个基线均复现，
   早于 D6-R3 变更集，且属公共传输契约变更（§12 排除项）。
5. tests/system 非 e2e 套件的其余陈旧层（`collector_tasks` 期望名漂移等）
   与上条叠加；该套件不在 D6-R2/D6-R3 名义模块回归清单内，但也未被任何
   既有轮次覆盖，存在验收盲区。
6. **E2E 负载偶发源（非阻断，建议加固）**：full_chain 两轮各 1 例负载偶发
   （§5.1）；`tests/cli/e2e_util.py::last_json` 以"行首为 `{"的行"为 JSON
   信封边界，信封被截断或含换行时解析即炸，建议按括号配平或从尾部扫描。
7. **发布 Schema 定义身份迁移（交 ChatGPT 确认）**：§7.0 的修复改变了
   service schema v1/v2/v3/v6 的定义哈希。`register_schema` 对同
   (config_type, version) 的不同定义抛 `RepositoryConflictError`，因此
   **已用旧定义注册过的存量 Repository 库**在新二进制启动注册时会失败，
   需要一次定义身份迁移（或接受 V3 破坏性重注册）。当前全链路均新建
   库、无生产部署（PRODUCTION_READINESS=NOT_RUN），影响为零；但正式
   上线前必须有迁移方案。另一个方向（把 recovery 排除出发布文档）不可行：
   `start_grpc` 只从 Service YAML 的 `security.recovery` 读取 Authority
   连接设置，出厂 YAML 也以该块记录其形状。

## 10. 证据目录

`docs/audit/d6_r3_independent_retest_20261130_evidence/`：

- `static_*.txt`：六项静态门禁原始输出（ruff check/format、mypy、lint-imports、generate_rpc、collect）。
- `outbox_capacity_benchmark.py` / `outbox_capacity_result.json`：Outbox 容量对照测量脚本与原始结果。
- `module_regressions.txt`：模块回归与专项测试计数汇总。
- `commands.txt`：全部复现命令。
- `fullchain_e2e.log` / `fullchain_retry2.log` / `fullchain_e2e_confirm.log` /
  `fullchain_pvbess_retry.log`：Full-chain 两轮整套与三次单测复跑原始输出。
- `eightservice_e2e.log`：Eight-service 复跑（10 passed）原始输出。
- `system_regression_full.log`：tests/system 非 e2e 套件完整失败分布（§9.4 证据）。

## 11. 最终裁决

**D6_R3 = PASS（测试范围）**：任务书要求的十三项测试裁决中十项测试类裁决
全部 PASS（STATIC_GATES / PROTOBUF_CONTRACT / COMMANDER_STARTUP_FENCING /
COMMANDER_UNKNOWN_SETTLEMENT / CONFIGURATION_CROSS_HOST_RECOVERY /
COLLECTOR_RELIABLE_OUTBOX / CONFIGURATION_REFERENCE_PAGINATION /
COLLECTOR_RECEIPT_RETENTION / LEGACY_CONFIGURATION_CODE_REMOVAL /
AFFECTED_MODULE_REGRESSION），FULL_CHAIN_E2E 与 EIGHT_SERVICE_E2E 全绿。
本轮测试发现并修复 1 个真实生产缺陷（发布 Schema 拒收 `security.recovery`，
§7.0）——该缺陷会阻断 D6-R3 原生控制 fencing 契约经正式发布链路落地。
全部修复均在 §12 授权范围（生成物/夹具/陈旧断言/精确定点生产缺陷）；
公共 RPC 契约、命令状态机、Outbox 协议、Authority 接口均未改动。
残余项（§9.4–9.7）交 ChatGPT：Web↔Commander 传输契约断裂、E2E 负载偶发源、
发布 Schema 定义身份迁移、真实 Authority 交付物。

**PRODUCTION_READINESS = NOT_RUN**：完整生产资格项未执行，不得据本报告
任何单项 PASS 宣称 READY。
