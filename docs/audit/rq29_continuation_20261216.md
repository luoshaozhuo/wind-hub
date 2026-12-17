# wind-hub RQ29 最终增量复测续报 · 2026-12-16

承接审计 302fed867f7ba98a2460cff72baa27d90cb43d1b。被测 detached HEAD 为 3966f315d4fcd709276b9180cd26ad5424d82b19。Python 3.12.16。沿用 SOURCE_SHA_VERIFIED、CHANGED_FILES_STATIC、TARGETED_REGRESSION 的 PASS 和原 OCI 候选 sha256:1b60a0b7b8fe58ab2a115657c99d29e0619aa9f19ca9b034390ab485a1de8d63。历史排除项沿用上份 PREVIOUSLY_VERIFIED 台账，本次未运行。

## 部署与证据

证据目录 rq29_continuation_20261216_evidence。每栈 identity.json 记录签发身份，first.json 为首发 JUnit 提取，测试超时、重试和中止另见下文。只停止带 RQ28 验收项目标识的旧栈。复用原生成库，独立管理网及 172.30.40/50 设备、控制网，外部映射只绑定回环，独立卷及项目。使用 Vendor 自带许可工具，每库 UPDATE 1。INT 初启缺 SERVER_IMAGE，指定本地 dc-ems-server:1.1.4-583d5da 后启动。新签名由仓库 attest_manifest 生成。EM 首签因模板方向占位符被拒，补齐草案后签发。DCEMS SQL 取 ems_pow_act × 1000，feedback_sql_unit=W。EM 生成器只提供 SQLite，附属 Vendor 使用本轮 D12 数据文件，最终断开其控制网。所有故障栈使用 control-10、100 ms 可靠采集、WH_HISTORY 20 GiB。没有清队列、跳消息或改 offset。

## 闭环

| 项目 | 结果 | 实测 |
|---|---|---|
| INT_004_MODBUS | PASS | d10001 → 15021 → WTG_SIM01 |
| INT_004_IEC104 | PASS | d10002 → 15022 → WTG_I104_SIM |
| INT_004_ADS | PASS | d10003 → 15023 → WTG_ADS_SIM |
| EM_CLOSED_LOOP | PASS，首次 FAIL | 独立后 1500 kW → 1476.322125 kW，容差 50 kW |
| DCEMS_CONTROL_LOOP | PASS | 450 kW，G1 8e2cc5be… → Commander fb1010ed… → DG 第 7 步，回采见 d12/dcems-real-control.json |

三路 INT 的 DCEMS 入口均为 Modbus，各自下游协议验证、命令确认、DG APPLIED 第 6 步及反馈断言通过，独立 Generation 见 int/xmod-004-*.json。测试只保存回采计数，未独立证明每一路响应曲线。

EM 的 G2 与启动任务均为 data-generator-sim:wind-plant-physical。两次 WTG_SIM01 / sim_active_power_setpoint__wtg_sim 均 SUCCEEDED、CONFIRMED_SUCCESS、error_code 空、io_settled=true。首发 80de9a6128a4430c9a455e6dab6d4298 → bd29b968-ff71-4a64-a172-7a876ba7faca，APPLIED 97，设定 200000 → 1500000 W，第 150 步已回到 200000 W。test_energy_manager_loop.py:302、58 等待 Sink 超时。仅隔离附属 Vendor 对 G1 的访问后复测 dba49b09aa4e45578cf75d2451d135aa → f919ea8a-3bd2-4401-9a6d-b857799fd763，第 93 步应用，详见 em、emisolated。建议 EM 固定独占写入，首轮覆盖写来源未逐包确认。

## 控制矩阵与安全

以下代码位置相对 tests/e2e。未返回业务错误码的断言按原文记录。原始失败见 d12/first.json，Commander 持久化见 d12/events.jsonl。

| 项目 | 结果 | 定位与最小建议 |
|---|---|---|
| CTRL_01 | FAIL | test_control_matrix.py:371、219，反馈向量不满足。首阶段无功 5 个 0 符合，有功未连续 5 点在 405000–495000 W 内。见 d12/watts，核对物理扰动与控制稳定性 |
| CTRL_02 | BLOCKED | :289 → test_dcems_control.py:239，ctrlStart 映射数 0。补齐真实启停、模式、斜率、惯量链 |
| CTRL_03 | FAIL | :219，十机反馈向量为空，首阶段 d10001 的 450 kW 写入无法证明十机分配。补齐场级 AGC 发令和逐机反馈 |
| CTRL_04 | BLOCKED | :289 预检所有阶段，emsActCtrlMode 无唯一映射。补电压模式及 AVC 映射，未进入无功阶段 |
| CTRL_05 | FAIL | :350 → test_dcems_control.py:297，35 秒内无对应 ctrlActPow 写入。GRID_SIM01 50 Hz、0 Hz/s |
| CTRL_06 | FAIL | 同位置无写入。GRID_SIM01 50.2 Hz、+2 Hz/s。需接通实际频率和 ROCOF 到 Vendor 控制入口 |
| CTRL_07 | FAIL | test_control_safety.py:182，2 <= 1 不成立。100/250 kW 均结算并在步 5、6 执行。检查同设备并发仲裁与有效期，保留原上限 |
| CTRL_08 | FAIL | :334，恢复后四次执行，见下文。补充源端时效、幂等和恢复准入校验 |
| CTRL_09 | PASS | :340，暂停 DG 未误报执行成功 |

G1 每台 49+8 点，ctrlActPow、ctrlReActPow 只路由同号 WTG_CTRL001..010。Vendor 目录有 ctrlStart、emsActCtrlMode、emsActPowerChangeRate、emsActPowerSetInertia，均缺 G1/G2 对应绑定。src/data_generator/application/model/inputs.py:22–30 有 control_mode，但无明确启停、斜率、惯量或电压控制输入。未证实 Vendor 场级分配与外部频率输入契约。CTRL-05/06 按模板列五、四阶段，首阶段即停止，见两个 grid.json。模板无已批准 minimum_delta，旧草案只有上限，方向含未确认假设，未据此通过后续阶段。需明确边界方向与最小变化量。test_control_matrix.py:394 在 LIMITED/RECOVER 前也读取 minimum_delta，部分旧阶段缺字段，属潜在夹具缺口。

COMMANDER_NOT_FOUND_ROOT_CAUSE 未复现，不能回溯推断 RQ28。无映射发生于提交前，GRID 无匹配写事件，二者均无原 request_id 可查。STALE_COMMAND_EXECUTION 已确认。CTRL-08 单次 API 超时，未重发，历史锚点保留。恢复前后同一 450000 W 的四个新请求 e12d9e3、b2bb776、109cd78、f243dba 均 forward ACCEPTED，caller=gateway，独立 command_id，SUCCEEDED、CONFIRMED_SUCCESS、APPLIED，步 226、231、237、242。第一条落库早于恢复函数返回约 30 ms，其余三条在返回之后，间隔约 0.55 秒。详见 d12/ctrl08-ingress.json。排除同 command_id 重放，未见测试端新发令。缺 Vendor 发包时标，不能区分周期重写、重试及暂停期间积压。不能由此认定 Commander 自行重放。

## 故障恢复

故障注入使用原 7 秒暂停，实际调用含 Docker 开销。完整链保留原 90% 下限、20 ms、0.5% 误差和 120 秒排空。业务脚本 test_business_fault.py:85–98 只断言恢复四路同源新样本、有新增持久化、分区无阻塞。隔离工作树追加 30 秒在线观察、起止记录、最多 120 秒尾部观察，见 business-observation.diff。业务用例 PASS 只指原断言。补充对账按同一算法独立列出，不为业务项另设阈值。分母取实际窗口内全部目标点记录。退出前已完成的批次结果保留，控制栈和故障栈不共用持久卷。

| 试项 | 原用例 | 匹配/分母 | 证据及建议 |
|---|---|---|---|
| FULL_CHAIN_FAULT NATS | FAIL | 0/72 | fault/full-chain-fault-nats.json，尾部 buffer 4、lag 5。检查源时间传递 |
| FULL_CHAIN_FAULT Kafka | FAIL | 61/72 | fault/full-chain-fault-kafka.json，84.72%，buffer 1、lag 1。恢复后 JetStream pending 达 16397，检查 Sink 投递延时 |
| FULL_CHAIN_FAULT Redis | FAIL | 未生成 | infra/redis-recovery.json，源 1494，四路 DCEMS/Redis/TD/Storage 新样本 145/0/1335/1336。test_full_chain_fault.py:161 No common fresh source sample。恢复断言提前终止，缺精确暂停起点及最终覆盖率，未推算 |
| FULL_CHAIN_FAULT TDengine | FAIL | 68/72 | infra/tdengine-baseline.json 首发 Redis 无样本。独立 td/full-chain-fault-tdengine.json 达 94.44%，buffer 3、lag 2，未排空 |
| BUSINESS_FAULT collector-realtime | PASS | 0/72 | biz，尾部 buffer 5、lag 2。核对采样时标 |
| BUSINESS_FAULT sink | FAIL | 72/72 | biz/sink-recovery.json，源 1788，四路 177/0/483/483。test_business_fault.py 调用 _wait_common 超时，修复 Redis 出口恢复 |
| BUSINESS_FAULT storage | PASS | 61/72 | storage，尾部 buffer 33、lag 18。检查持续输入下的批次水位 |
| BUSINESS_FAULT gateway_g2 | PASS | 0/42 | gatewayg2，恢复后四路 13/39/83/84。窗口内没有匹配行，最近行在暂停前。检查 G2 断采期间的源端补传能力 |
| BUSINESS_FAULT dcems_server | PASS | 48/72 | dcemsserver，尾部 buffer 10、lag 14。核对采集时标及恢复后的持续流量 |

### STORAGE_BACKLOG_ROOT_CAUSE

- Kafka 与 Sink 故障后的积压集中在 JetStream → Sink → Kafka。Kafka 注入后有 RequestTimedOutError（7）、NodeNotReadyError。Sink 故障后 biz/rate.jsonl 显示约 5 秒内流序号 +738、确认位置 +239，pending 净增 499，ack_pending=1，未重投。biz/monitor.jsonl 中 pending 峰值 31620。src/sink_service/infrastructure/reliable_runtime.py:278、347 限制单条在途和单条拉取，application/reliable_engine.py:451–456 投递完成后 ACK。建议分解拉取、投递、ACK 耗时，保持可靠确认边界。单步延时成因仍需取证。
- Storage 持久化总量继续增长，Kafka 多个采样点消费已跟上生产。TDengine 暂停时分区 lag 660/284/472，恢复后回落。DG 停止后可靠采集持续送入，test_full_chain_fault.py:71、296 要求同时零缓冲和零 lag，120 秒截止未达标。建议增加末批水位追踪和有界停止输入流程，再按原断言验收。
- src/core/infrastructure/protocol/modbus/driver.py:340–342、475、499 用读取时刻打戳，src/collector/application/batch_builder.py:61 传递该时间。NATS 的 72 行最近值全部在数值容差内，绝对时差 39.28–59.31 ms，故匹配为 0。建议贯通源时标，未放宽 20 ms。G2 暂停期间窗口内未见对应持久化行，需在采集入口确认是否发布。不能由匹配率单独断言已入队消息丢失。
- Redis 故障和 Sink 暂停均出现实时出口断流，infra/redis.txt、biz/redis.txt 显示 PONG 但键空间空、SET/EVAL 停滞。检查 src/sink_service/infrastructure/realtime_runtime.py:90–115 超时后未结算写及 adapters/outbound/realtime_adapters.py:64 RedisOutput 重连、任务存活和重新订阅。没有直接证据锁定某个异常分支。
- Kafka 和 Sink 结束后分别在下一项基线阶段中断被污染批次，已保留 JUnit 有名用例，未注入的下一项重新部署。infra 首轮 TDengine 基线失败保留。monitor.jsonl 每行 js 为 pending/ack_pending，kafka 各行依次是分区、消费 next、生产末端、lag，td 为目标点最新持久化时间。storage 和 *-storage.jsonl 的 committed、confirmed、block、replay、unknown、schema_conflicts 对应 committed_next_offset、last_confirmed_offset、block_reason、replay_in_progress、write_unknown_total、schema_conflicts_total。多端依次采样，故障期间查询异常保留类型。check-*.json 为停代后 Storage RPC 独立对账，nearest 依次记录源时刻、源值、最近持久化时刻、值、质量、秒差。

### Redis 补证与结论

redisagain 独立签发，仅补测 Redis，失败路径记录见 redis-observation.diff。原恢复断言再次失败，1490 个源样本对应四路新样本 145/0/1427/1430。故障窗独立核对 72/72，尾部 buffer 3、lag 2。两次 PONG 相隔约 61 秒，GET 增 252，SET/EVAL 不变。九项尾部均有缓冲或 lag，末次 unknown、schema_conflicts 均为零。业务故障的四项原 PASS 不能证明满足增量要求中的排空和持久化完整性。

## 最终总账

23 项均已执行，按原用例、独立 EM 复测和明确的映射阻断分类，PASS 10，FAIL 11，BLOCKED 2，NOT_RUN 0。pytest 把两项 BLOCKED 输出为断言失败。若要求原 PASS 同时具备已排空证明，只有 INT 三项、EM、DCEMS_CONTROL_LOOP、CTRL_09 六项具备完整通过证据。

- REMAINING_PRODUCTION_DEFECTS 待定位的真实现象包括并发双执行、恢复后同值多次执行、Redis 输出不恢复、Sink 积压。尚不能将全部责任归属 Commander 或 Storage。
- REMAINING_TEST_DEFECTS 模板未给出已批准的最小变化，部分阶段字段不全，故障失败路径取证不足，持续输入与全局零 lag 判据冲突。两份 diff 仅在 detached 测试副本使用。
- REMAINING_SIMULATION_GAPS 启停、模式、斜率、惯量、电压控制映射缺失，场级分配闭环未证实。
- REMAINING_VENDOR_LIMITATIONS 未核实场级频率/ROCOF 写入路径和指令新鲜度标识。API 超时后存在多次实际执行，需 Vendor 发包记录区分来源。
- READY_FOR_MERGE = NO，READY_FOR_RELEASE = NO，PRODUCTION_READY = NO。建议优先处理 CTRL-07/08 和 Redis 恢复。最终裁决归 ChatGPT。

本轮所有测试容器已停止，保留本地卷和首发取证。未改生产、Vendor、冻结设计、历史报告或原分支测试代码。
