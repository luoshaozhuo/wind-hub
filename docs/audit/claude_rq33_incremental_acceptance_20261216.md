# wind-hub RQ33 最终增量独立验收（2026-12-16）

**建议暂缓合并及发布。** CTRL-01 首阶段未满足原反馈范围，历史严格物理覆盖不足，CTRL-03 缺独立场级入口。两个代表故障的排空结果与历史覆盖分开裁决。最终裁决归 ChatGPT。

## 身份与范围

SOURCE_SHA_VERIFIED PASS。luoshaozhuo/wind-hub 原分支 fix/release-qualification-20261212 的远端 HEAD 和本机被测提交一致。链为 56840c99b1d01ff5f8ba9f68a1e1be20fd52e772 → 703bf9c67e937fc113f7573c14601a4d051ca3ec → b34e6be3cb0cbacb74d9984075c443f9ee158770，Tree 为 d2f2edd31fcfe21691f744e2e0c29e3eeaa46392。共一份设计、八个测试相关文件，src、deploy、third_party 零差异。候选镜像按目标 revision 构建。各次 D12 使用隔离项目、独立录制目录和新签发 manifest，串行使用测试网络。未改生产、测试、设计、Vendor 及历史证据。

[脱敏证据目录](rq33_incremental_acceptance_20261216_evidence/) 中 source.txt、image.txt 和各目录 manifest-summary.json 记录身份。SHA256SUMS 覆盖交付证据。下文时刻均为 2026-12-16 UTC。日志为首发结果，外部观察脚本见 methods，未提交签名原件或凭据。

| 项目 | 裁决 | 证据 |
|---|---|---|
| STATIC_CHECK | PASS | Python 3.12.16，七个 Python 文件 Ruff check、format --check，示例 JSON 解析，git diff --check |
| TEST_COLLECTION | PASS | 3369，collect.txt.gz |
| TC_LEDGER | PASS | 模块 44、nodeid 3，ledger.xml |
| DIRECT_REGRESSION | PASS | 47，test_joint_evidence、independent_observation、Storage 查询对账，reg.xml |
| CTRL-02、04 | DEFERRED | 未执行 |
| 历史已通过范围 | PREVIOUSLY_VERIFIED | INT-001～004、EM、Delivery、Redis 压测、Kafka 吞吐及可靠投递专项、场景矩阵、THREE_EXIT、Reload、CTRL-09/10、备份恢复、P3、长稳及 CLI-TC-06 沿用各自原结论。未重跑九项故障矩阵 |

## 历史三段对账

RQ31 的 181 个校验项全部一致，见 check31.txt。逐目录执行 `python -m tests.e2e.reconcile <目录> --seconds 0.02 --relative 0.005`，输出见 history。表中批次均为 JetStream 与 Kafka 身份一致的批次，无缺失、冲突或重复。末列为 TDengine SQL 和 Storage RPC 各自精确匹配的有效目标点数，按设备、点、时刻、质量和 float32 值核对，额外点均为零。

| RQ31 目录 | DG → Collector 严格匹配 | 可靠批次 | SQL、RPC 各自 |
|---|---:|---:|---:|
| nats | 0/72 | 24830 | 72/72 |
| kafka | 41/73 | 24288 | 73/73 |
| redis | 0/72 | 24873 | 72/72 |
| tdengine | 71/72 | 8219 | 73/73 |
| collector-realtime | 51/73 | 22799 | 72/72 |
| gatewayg2 | 0/42 | 20747 | NO_VALID_SAMPLE |
| storage | 72/72 | 4607 | 72/72 |
| dcemsserver | 0/72 | 22666 | 72/72 |
| 合计 | **235/548 FAIL** | **153029/153029 PASS** | **506/506 PASS** |

G2 故障期间没有有效采集目标点，SQL 与 RPC 均为零，不认定该组持久化通过。其余缺口包括采样时刻偏离，不能从流转完整推导物理采集达标。需对齐 DG、采集调度与时标，暂不能判定应改生产代码。无证据要求修改可靠投递或 Storage。

唯一边界差异见 proof.txt。Collector 最后一个 DG 点为 08:08:10.189311，1957390.78509 W，故障结束于 .189990。样本 9a6d04f451b8409e95a83b1abc10accf 为 .208396、1957390.75 W，距 DG 19.085 ms，但越界 18.406 ms。RQ31 扩窗可配到 52/73，严格限定采集窗口后为 51/73，合计由 236 变为 235。匹配容差不延伸故障窗口。

## 固定水位与真实故障

FIXED_WATERMARK_DRAIN PASS。windhub-history 分区按 0、1、2 排列。冻结目标为 committed_next_offset 加 lag。首次和尾部均覆盖相同分区、无阻塞和重放，最后确认位置为提交位置减一。下表时延为测试单调时钟记录。

| 场景 | 固定水位 | 首次达标 UTC / 秒 | 最终提交 | 尾部 lag / buffer 行 | 物理覆盖 |
|---|---|---|---|---|---|
| NATS | 3934 / 1711 / 2805 | 11:46:41.148616 / 0.034318 | 3934 / 1711 / 2805 | 12,7,18 / 8 | 72/72 PASS |
| DCEMS | 2243 / 977 / 1558 | 11:47:53.417649 / 0.210982 | 2250 / 979 / 1563 | 0,2,0 / 0 | 72/72 PASS |

两场 global_idle 均为 false。真实运行在首次达标时已满足覆盖，未实际经历额外长等待。tests/scripts/ci/test_joint_evidence.py:715 的回归验证 120 秒边界首次达标及 121 秒后状态保留。见 nats/full-chain-fault-nats.json、dcemsserver/dcems_server-persistence.json。附加监视脚本的路径替换出错，保留 observer.log，表中使用正式测试直接保存的 Storage 进度和时序。无需扩测。

## 控制矩阵

CTRL-03 BLOCKED。catalog.json 仅列出 d10001～d10010 十个单机，preflight.json 记录 G1 的两项转发分别指向 WTG_CTRL001～010 的有功、无功设定点，G2 对应同机。现有 d10001 属于十机反馈集合，tests/e2e/test_control_matrix.py:175 在发令前拒绝，pytest 原始失败见 ctrl/first.log。需要 Vendor 确认独立场级入口、分配接口与批准配置，当前证据不能断定所有 Vendor 版本均缺此能力。未向单机发送场级替代命令，暂无生产改动依据。

### CTRL-05 与 CTRL-06

均为 MEASURED，qualified=false。签发时明确指定测量模式，未添加 minimum_delta。ctrl/CTRL-05-measured.json 和 CTRL-06-measured.json 保存所有注入身份、实测和反馈。grid.txt 逐阶段以 GRID_SIM01 的同一时标和物理步复核 grid_frequency_2、frequency_rocof，每阶段另有五个按时序递增且不重复的实际 emsPowAct 样本。SQL 反馈有独立采样时刻，不将其视作 DG 同步量。两项 pytest 绿色仅表明测量完整。

| 场景 | 阶段 | DG 步 | Hz | Hz/s | 最后反馈 kW |
|---|---|---:|---:|---:|---:|
| CTRL-05 | deadband | 4 | 50.0 | 0.0 | 1998.805 |
| CTRL-05 | low_frequency | 66 | 49.8 | -2.0 | 1700.048 |
| CTRL-05 | high_frequency | 174 | 50.2 | 4.0 | 774.471 |
| CTRL-05 | boundary | 283 | 50.05 | -1.5 | 922.253 |
| CTRL-05 | recovery | 405 | 50.0 | 0.0 | 930.017 |
| CTRL-06 | rising_rocof | 4 | 50.2 | 2.0 | 1938.553 |
| CTRL-06 | falling_rocof | 101 | 49.8 | -4.0 | 892.527 |
| CTRL-06 | threshold | 221 | 49.85 | 0.5 | 765.685 |
| CTRL-06 | recovery | 330 | 50.0 | 0.0 | 462.478 |

### CTRL-01 FAIL

首发见 ctrl/first.log、CTRL-01-0-execution.json、CTRL-01-0-feedback.json、CTRL-01-0-dg.json。test_control_matrix.py:160、220、259、520 按 response_point_id 选择主反馈并保留全部通道约束。首发 11:48:38.465760，ctrlActPow 450 kW，API 200，Commander SUCCEEDED、CONFIRMED_SUCCESS，错误码为空，DG 第 5 步执行后 920 步设定均为 450000 W。五个最新 emsPowAct 为 468518、535948、484165、514471、634160 W，第 2、4、5 项超出 405000～495000 W。无功五项为零。

ctrl/analysis-pairs.jsonl 中 run 0 的五个有功读数分别可在 DG 第 822、830、842、852、862 步找到一致的模型输出，差异小于 0.5 W。此处只作数值定位，不参与时窗验收。DG 模式为 1，固定设定下输出仍波动，问题在反馈进入 Vendor 前已经可见。src/data_generator/application/model/turbine.py:177–195、213–250、286–295 对需求按可用功率限制并通过变桨、转矩与转速计算实际输出。应核实批准的风况、跟踪动态及稳定窗口是否相容，证据不足以要求修改生产控制链。

正式测试首阶段止步。另起 Generation f9987b7a-c111-4fbe-8290-8ac52547a413，用原签发参数及原反馈函数顺序取证。以下仅为诊断，未覆盖首发裁决。ctrl/diag.jsonl、diagnostic-*.json、vendor.log、snapshot.jsonl、physical.jsonl.gz、watts.log、analysis.txt 保存回执、设定、模型输出和 SQL 序列。physical 每行为 Generation、步、UTC、点值。

| 阶段 | API 输入 | DG 设定与输出 | 真实反馈 |
|---|---|---|---|
| 正有功 | 450 kW | 第 3 步，450000 W，阶段末 390880 W | 五点 449308、412907、425610、445637、409546 W，说明取样时刻影响首阶段结果 |
| 零有功 | 0 kW | 第 746 步，0 W，末值趋零 | 五点 7919、4799、1386、570、209 W，比基线下降超过 150000 W |
| 负无功 | ctrlReActPow −200 kvar | 第 978 步，−200000 var，末值 −200000 var | emsPowReact 由 0 下降至 −199999.76 var，五点均在 −260000～−140000 var，伴随有功近零 |
| 限幅 | 4500 kW | 未产生新命令，仍为 0 W / −200000 var，输出保持近零有功 | 11:54:00.873870 Vendor 业务码 400，有功范围 0～2000 kW。无新反馈可归因于本命令 |

最后一次请求未到 G1，诊断脚本等待至 test_dcems_control.py:297 报 no G1 write，见 diag.err。正式路径 test_control_matrix.py:470 要求 API 200。需确认批准的越限入口和预期拒绝行为，不能由本次拒绝推断 DG 限幅失效，也不能自行改值或阈值。

### CTRL-07 同设备串行

**FIFO 顺序 PASS，包含反馈的完整用例 FAIL。** 按跨模块测试设计 v2_22 第 1229 行与 test_control_safety.py:63–96 核验。启动本轮 Commander 只读观察器后在 pytest 指定目录实时写入 events.jsonl。两次并发调用均返回 200，两个 command_id 的 ACCEPTED、EXECUTING、SUCCEEDED 各一次，结算均 CONFIRMED_SUCCESS、io_settled=true。下表为 11:55:35 内的秒小数。完整身份和物理步见 ctrl07/ctrl07-execution.json、events.jsonl、physical.jsonl。

| kW | request / command 前缀 | G1 | ACCEPTED | EXECUTING | SUCCEEDED | DG 步 |
|---|---|---|---|---|---|---:|
| 100 | 7e8fc708 / 11aa9406 | .516697 | .520430 | .575328 | .724879 | 5 |
| 250 | 59c39dec / 1c27b7a3 | .519775 | .575046 | .726744 | .850740 | 7 |

第二条在第一条结算 1.865 ms 后开始执行。DG 设定先 100000 再 250000 W，未见倒序、重复或交叠。首发 tests/e2e/test_control_safety.py:309–310 仅查询一次，返回空数组，断言 no independent OEM physical feedback after arbitration。ctrl07/watts.log 末条 11:55:32.535 早于发令。不能将此错误解释为 FIFO 违例，也不能宣称两条独立反馈均通过。

在独立 ctrl07b 栈补充诊断，原测试先完成断言，外部观察器随后保持同代读取 SQL。再次第 5、7 步执行，首次仍为空。trace.jsonl 显示前四次补查为空，之后可见越界的起动过程，11:58:35.158 首次出现范围内样本 273124.57 W，距发令约 15 秒。单次查询早于回采，且第一条设定只维持两步，后续单个反馈不能独立归属两条命令。建议测试侧按批准的回采期限轮询并保留逐命令物理证据，需明确独立反馈归属规则，未修改原断言。无证据要求修改 Commander FIFO。

### CTRL-08 陈旧隔离 PASS，可用性 TIMEOUT，恢复后新控 PASS

仅运行一次。CTRL-07/08 的观察器均在 pytest 前启动，原始文件分别实时写入各自 $WIND_HUB_D12_EVIDENCE_DIR/<run_id>/tests_e2e_test_control_safety/ 下的 events.jsonl 或 stamp.jsonl。交付目录按运行名分开。签发清单及实际 ctrlActPow 地址 1.4.41557 核对为整数 41557。DCEMS 网络空间观察器只记录至本轮 G1 目标 15021 的写入元数据，未手动断开连接或重发命令。

1. Generation 85d54653-c5b8-40ca-999b-cdf84a086523 中，100 kW API 200，指令 a31b3c40 在第 5 步 APPLIED。
2. 11:56:30.056 暂停 G1，.127535 仅发起一次 450 kW API。11:56:30、34、38、42 秒各见一次事务 89、FC16、寄存器 41557、浮点字 43e10000，两个连接，TCP 序列不同。见 ctrl08/pause.log、vendor.log、stamp.jsonl、trace.jsonl。
3. 客户端 11:56:45.148716 超时（test_dcems_control.py:81，15 秒）。Vendor 11:56:46.140989 记录业务码 200，不能据此推断执行。test_control_safety.py:415–426 按原方式再保持 7 秒，11:56:54.765841 请求恢复，.861828 完成。listener.log 显示旧会话退役。
4. 完整观察 30 秒。ctrl08-ingress.json 记录历史锚点保留，路由复核通过。121 条全局新写事件中目标请求为零。Commander 旁证 snapshot.jsonl 仅两条正常受理，陈旧受理 0、DG 陈旧执行 0。ctrl08-steps.json、steps.json 及 verify.txt 交叉验证同代 533 步无缺号，第 5～531 步均为 100000 W，无瞬变。
5. 11:57:27.664 新连接发出 250 kW，API 200，9b22c978 正确结算，第 532 步 APPLIED。无需修改 Gateway 或 Commander。Vendor 超时后成功日志的业务含义需由供应方确认。

## 剩余问题与裁决建议

| 项目 | 结论 |
|---|---|
| REMAINING_PRODUCTION_DEFECTS | 本轮未确认必须修改生产代码的缺陷。历史物理覆盖缺口仍须定位，未排除采集侧问题 |
| REMAINING_TEST_DEFECTS | CTRL-07 首查过早且单点不足以独立归属。CTRL-01 越限预期与供应方入口冲突，需确认测试契约。均不据此改生产 |
| REMAINING_SIMULATION_GAPS | CTRL-01 稳定跟踪未闭合，先复核模型、工况和采样相位。05/06 只有实测值，待批准响应判据，暂不改模型 |
| REMAINING_VENDOR_LIMITATIONS | 4500 kW 超出当前范围，场级独立入口未证，故障期 API 超时后 Vendor 写成功日志。需供应方确认，不能以修改生产路由绕过 |
| READY_FOR_MERGE | NO |
| READY_FOR_RELEASE | NO |
| PRODUCTION_READY | NO |

manifests.txt 各行依次为运行目录、run_id、签发文件 SHA256、目标寄存器、05 和 06 的模式。ctrl07b 仅用于失败诊断，CTRL-08 未重复执行。已停止本轮专属栈。
