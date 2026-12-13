# EM-TC-02/EM-TC-05 独立增量审查与复测报告（20261213）

- 受审分支 `fix/release-qualification-20261212`，测试 SHA `d81da87e2da846081cb5035b2675bfd133516106`
- 父提交 `35a1bb543ca5dd7bccf91b9f086347e22940a798`（上轮报告），Tree `7682758283c75410af005067008a0339e85b74f9` —— 核验一致（远端=本地）
- 增量核验一致：**4 文件 +337/-41** = 两处 EnergyManager 生产文件（`application/dto/commander.py` +2、`infrastructure/adapters/outbound/commander_client.py` +131/-…）、`tests/energy_manager/test_runtime_service.py`、TC 台账；**冻结设计、Seed 原件、旧证据零变更**；`git diff --check` 0；无机械修复
- 禁项遵守：未改冻结设计/生产逻辑之外内容/测试语义/夹具/断言/Seed/旧证据；未新分支/PR/合并/强推/Tag/发布/删围栏/现场发令/改时钟/连硬件
- 执行环境：真实 wind-hub Conda Python 3.12.16（miniconda312 根，未伪造身份；PYTHONPATH=src 注明）；锁 96 包 **0 漂移**
- 证据：`docs/audit/em_tc02_tc05_incremental_review_20261213_evidence/`（脱敏）；原始隔离目录 `/home/luosh/wind-hub-evidence/rq8-20261213-d81da87e/`

## 1. 生产变更审查

| 面 | 内容 | 结论 |
|---|---|---|
| `TrackedRequest` | 新增 `point_ids`/`command_ids` 两字段；构造点仅两处（journal 载入、提交预记），均带上新字段；提交预记 `command_ids=()` 由受理回执回填 | 构造点全覆盖 ✓ |
| `_is_settled`（新） | 逐条核对 `io_settled`+状态↔结果映射（SUCCEEDED→CONFIRMED_SUCCESS、FAILED→CONFIRMED_FAILURE、INTERRUPTED/EXPIRED/CANCELLED→NOT_SENT），**UNKNOWN 不在映射内=永不解隔离**；批次聚合：全成功→SUCCEEDED、全 NOT_SENT→NOT_SENT、含成功混合→PARTIAL、余→FAILED；空命令集→不结算 | 拒绝“双通道只回一条+总标志成功”的提前结算 ✓ |
| 结果查询校验 | request_id 一致；批次身份逐项：devices 与提交序列一致（有序元组→**乱序拒收**）、(device,point) 对唯一、ids 非空唯一（**重复拒收**）、points 非空、已知 point_ids/command_ids 必须吻合（**错点位/错命令/截断拒收**）；不匹配抛 `batch identity mismatch` 且保留 unresolved | 身份不匹配不发布虚假成功 ✓ |
| 受理回执 | command_ids 与实际触达命令数一致、非空、唯一，否则拒收 | ✓ |
| pending 日志 | INSERT/UPDATE 带 point_ids/command_ids；建表含新列；**`ALTER TABLE ADD COLUMN` 渐进迁移、绝不清表**；载入校验 devices 非空、字符串非空、point_ids 载入后长度对齐、command_ids 唯一对齐；**legacy 行（新列为 NULL）以空元组保留** | 首次升级+二次打开不丢记录 ✓；发行库未改（本地 journal） ✓ |
| 命令查询调用者/Watch/Commander 契约 | 查询仅 `_poll`/`poll_unresolved` 于 unresolved 集合内；响应字段（request_id/state/io_settled/commands[].command_id/point_id/device_id/state/outcome/io_settled）与真实契约一致 | ✓ |
| 子命令顺序 | 提交按 request.commands 顺序记 point_ids/devices；结果按同序比对（zip strict） | ✓ |
| request_state 聚合 | `_is_settled` 聚合规则单一出口；`progress` 仅在结算/受理更新 | ✓ |

## 2. 静态与契约

`dev.py env` PASS（3.12.16）；`poetry check --lock` PASS；`git diff --check` 0；`fast --part backend-static` 7/7 PASS；收集 **3116** ✓（+4 新节点在册）；依赖 0 漂移。

## 3. 测试执行（每批独立进程、原始 JUnit/stdout/stderr/退出码/时间留存、失败不覆盖）

| 批次 | 结果 | 退出码 |
|---|---|---|
| EM+台账+Commander（Unraisable 升错误） | **388 passed**（0 skip/0 xfail） | 0 |
| Set A（扩大回归） | **712 passed / 0 skipped / 1 deselected** | 0 |
| 选择器 ×20（`remote_enable or unknown_batch or legacy_pending`，4 项/批） | **20/20 全绿** | 0×20 |
| runtime_service 模块 ×3 连批 | **3×10 passed** | 0×3 |

端口动态分配、无未回收任务、gRPC/RESP 随栈关闭、无 UTC 台阶干扰（20+3 批零失败）。

## 4. 父版对照（隔离副本=父版 src/energy_manager × 目标测试）

| 用例（目标测试） | 父版结果 | 判定 |
|---|---|---|
| test_unknown_batch_survives_restart_until_complete_settlement[False/True] | **FAILED**（`DID NOT RAISE CommanderAdapterError("batch identity mismatch")`） | **预期对照失败**：旧代码不拒绝错 ID/双通道缺项结果，会提前结算 |
| test_legacy_pending_request_keeps_fence_until_verified[FAILED-…][EXPIRED-…] | **FAILED**（同型 DID NOT RAISE） | **预期对照失败**：旧代码无新列/围栏语义 |
| 其余 6 用例 | passed | 与旧断言兼容 |

对照结论：**旧代码不能拒绝错 ID 或双通道缺一项的成功结果**（4/4 新语义用例对照失败均为预期对照失败，无候选失败混入）；目标版本对两项 P/Q 只回一条且总标志成功的不完整结果**保持原请求并拒绝结算**（unknown_batch 用例内含该路径，候选侧 20/20 绿）。未修改任何测试以制造结果。

## 5. 逐项审计

### EM-TC-02

| 判据 | 裁决 |
|---|---|
| 相同 800 kW 请求原样重放、完整响应含 processed_at 一致 | ✓（`replay == ack`、`HasField("processed_at")`） |
| 同 ID 改 900 kW → ALREADY_EXISTS | ✓ |
| 实际仅一批、过期目标零下发 | ✓ |
| 三级使能、鉴权、0.5 kW 容差、未结算跨轮查询断言保留 | ✓（断言全数在册） |

### EM-TC-05

| 判据 | 裁决 |
|---|---|
| 正常受理与回执丢失双路径 | ✓（首提交 UNAVAILABLE→同 ID 重提交 accepted、io_settled=False） |
| 显式 UNKNOWN 即便 io_settled 为真仍隔离 | ✓（`state=UNKNOWN, io_settled=True` → tracked.io_settled 保持 False） |
| 进程内重建客户端并从磁盘恢复 | ✓（[False/True] 双参；journal 重载保留 request_id/cycle_ids/围栏） |
| request_id、cycle_ids、身份、单次提交、阻止新请求 | ✓（unresolved 集合、重复提交拒收、submissions==1） |
| 空集/截断/重复/乱序/错点位/错命令/状态汇总矛盾/任一 I/O 未结算不解锁 | ✓（`_is_settled`+身份校验+用例场景逐项映射，见 §1） |
| SUCCEEDED/PARTIAL/FAILED/NOT_SENT 正确结算不混淆 | ✓（聚合规则+参数化用例） |
| 客户端重建 vs 真实进程崩溃 | **后者未动态执行**——仅进程内重建，真实崩溃恢复另列（审查不可代替实测） |
| 旧五列 pending 首次升级+二次打开不丢记录 | ✓（ALTER 渐进迁移+restart 循环；发行库未动） |
| 旧日志无点位/命令 ID——首次完整响应绑定信任边界 | **单列**：legacy 行 point_ids/command_ids 为空，首个可验证响应绑定（此后不匹配即拒）；该绑定前的点位/命令身份不可回溯验证 |
| 回执丢失时可验证字段 | request_id/cycle_ids/command_devices/accepted/progress 来自 journal；point_ids/command_ids 以首次受理回执/结果为准（丢失回执部分字段不可独立验证，同上信任边界） |
| 身份不匹配不发布虚假成功 | ✓（mismatch 抛错+保留 unresolved，progress 不落成功态） |
| 台账两缺口移除有据 | ✓（unknown_batch×2+legacy_pending 登记于 EM-TC-05，缺口删除与登记对应） |
| EM-TC-05 全覆盖 | **不宣称**：真实进程崩溃、回执丢失信任边界、现场执行/最终结算仍开 |

## 6. 缺陷与风险

- **候选缺陷：0**（388/712/20×4/3×10 全绿；对照失败全部为预期对照失败）。
- 未测项单列：真实进程崩溃恢复（vs 进程内重建）、回执丢失时点位/命令 ID 的独立验证、显式 UNKNOWN 的最终结算与现场执行、真实 INT/D12 物理闭环。
- 风险：legacy 信任边界（首次完整响应绑定前不可回溯）为设计取舍，保留披露。

## 7. 发布门禁（隔离条件）

| 门禁 | 裁决 | 明细 |
|---|---|---|
| release | **FAIL** | 九阶段 PASS 含双 Seed；backend-full **BLOCKED**（2725 例：**2624 passed / 0 真失败** / 37 errors 全 `BLOCKED: WIND_HUB_INT_MANIFEST…` / **64 skip**） |
| performance | **MEASURED/BLOCKED** | 17 executed passed（无 SLA 只报测量）；52 skip |
| soak | **BLOCKED** | 400 passed；9 errors 全 INT manifest；0 真失败 |

真实 INT/D12、ADS hardware、FIND_AG = **BLOCKED**（不以替身/旧 manifest/历史证据/ACK 顶替）。

## 8. 总账

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
EM_TC_02 = PASS                 # 重放 processed_at 一致/ALREADY_EXISTS/单批/过期零下发/既有断言保留
EM_TC_05 = PASS_WITH_LIMITATIONS # 动态面全绿；真实进程崩溃/信任边界/最终结算未测另列
PARENT_COMPARE = PASS           # 4/4 预期对照失败，证实旧代码不拒错 ID/缺项
REPEAT_BATCHES = PASS           # 20/20 + 3×10
RELEASE_GATE = FAIL
PERFORMANCE = MEASURED/BLOCKED
SOAK = BLOCKED
REAL_INT = BLOCKED
REAL_D12 = BLOCKED
ADS_HARDWARE = BLOCKED
FIND_AG_REAL_AUTHORITY = BLOCKED
READY_FOR_MERGE = NO
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

## 9. 证据索引

`docs/audit/em_tc02_tc05_incremental_review_20261213_evidence/`：`00-meta/`、`01-static/`、`02-em-commander/`、`03-setA/`、`04-repeat/`、`05-parent-compare/`（对照明细）、`06-gates/`。JUnit 原件留存隔离目录。
