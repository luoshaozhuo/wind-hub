# 复算与采集

Ubuntu、Python 3.12 标准库、Bash、GNU coreutils、tar、gzip、xz。进入 AR460 执行 bash verify.sh。自动校验外层、旧整包、旧清单和旧复算，再在临时目录重算各窗计划、协议对账、执行映射、独占反馈、连续跟踪、缺值、位点及分位数。非零退出表示证据校验或复算失败。业务准出单列。原始输入只读，临时展开需约 4 GiB。需保留中间表时按 verify.sh 的相同顺序展开，运行 bash reproduce/analyze 新证据目录 空输出目录 旧包的evidence目录。大包按数字升序 cat 对应 .part??? 后交 tar xJf - 解开。每个独立 .tar.gz 用 tar xzf 解开。links.gz 是空格分隔的逐命令关联表。

## 采集顺序

在全新 detached 候选启用仓库环境，检查 poetry.lock 和 npm ci。用 tests.cross_module.build_candidate 构建，标准 Dockerfile 的锁定下载与带散列本地 wheel 来源均保留构建输出。runtime.tar.gz 的 out 下保留命令、返回码及身份。commands 下为审查后在本轮使用的采证源码，不属于产品。仅适用于隔离仿真。独立临时目录 D、证据目录 E、唯一 Compose 项目 p，密码从专用仿真环境注入，不能分发实际 env。observe.yaml 中 $D 表示实际探针目录。大部分采集脚本按仓库根目录运行。先生成十机仿真种子，再执行 world.py 校验映射、创建 em 链接、配置六角色独立权限，配置下发后用 live.py 比对。preflight.py 取候选 tests/support/functional_preflight.py。

```sh
python3 scripts/dev.py env
python3 -m tests.cross_module.build_candidate
python3 -m scripts.deployment.station_bundle "$D/seed" --count 10 --simulate-remote
python3 "$D/world.py"
bash "$D/launch" "$p" em
bash "$D/identity"
bash "$D/main"
```

控制前启动 pager.py，首窗同步启动 dgloop 外存，monitor 和 samplelag 采状态。首窗 b3、第二窗 b4，其后依次 C1 D1 D2 C2 B2 A2。每窗启用后 6 秒开始，主窗 60 秒，关闭后保留保护段。reader 为 B1 前起的独立 Redis 连接，按 200 ms 定时，读 DB0 实际十机键集合。time、MGET、逐键 PTTL、time 流水发送，TTL 采样时刻晚于取值。不能据此断言厂商读到 NIL。measure 是进程外查询，含 docker exec 时间。endrun 执行停写观测及两次停机。故障注入只改变本场记录流路由，D 有无满队以实际计数为准。独立 Redis 尾批用 redis_trial.py，参数为专用 Redis 端口，父版文件用 git archive HEAD^ src/sink_service/application/realtime.py 解入 D。会话正反序用 pytest -q -s --asyncio-mode=auto -p tests.commander.conftest test_order460.py。首次未启用项目 asyncio 模式的夹具错误保留。系统与发布命令见 gates。禁止在现场设备运行这些脚本。

## 统计边界

时间戳源自同一主机。wire 为内核 TCP 发送到响应。映射使用端口、事务号、地址、时序、设备、轴及 Float32 值，DG 预订必须在唯一匹配的网关收发区间。页事件 ID 和执行 ID 独立保存。无独立证据不得补装。旧场对明显覆盖按去重执行身份和应答区间确认。误差边界未校准时不签发控制通过。目标段按受理合并同值，滞后从最近匹配段结束开始计时，保护段用于建立窗初参考。只统计窗内实际 GOOD，无法替代完整计划槽。分位数为最近秩，反向减正向的分位数差单列，不累加分位数。nil.tsv 保留相邻成功批、样本时标、发布与读完成、PTTL 及按样本毫秒截断加 500 ms 的估计到期。实际脚本可见区间和 EM 实读未全部贯通。

slotprobe 只在补充采集短场挂载，采集槽按调度单调钟起点归窗，读完成严格早于下槽计准时。用采集时成对采样的 UTC 与单调钟差中位数对齐窗边界，最小和最大差见 slots.txt。collector.slots、energy-manager.slots 为每次观测详情。频率目录下的 A1 只指该补充场唯一窗口。EE 通过 eeget 调用 ee.py，只读提取已停止实例的正式结果，不导出数据库。离线 reproduce/ee.py 比对事件和内嵌摘要，不重放算法。rate-gaps.tsv 中相邻非空时间为读完成纳秒，不能推断中间每个时刻。matrix/verdict.txt 从退出、积压、缺值、门禁返回码得出否决项。若否决项消失只返回待审，其他强制条件仍需完整验证。

频率场按 10 Hz 再 5 Hz 串行。10 Hz 用 slots，5 Hz 最终使用 world5.py 在新仿真种子创建采集任务时传入 200 ms，再执行 fourth5 和 slots5d。slotreader、slotreader5d 与对应窗口同时启动，含保护段 335 次独立读。准备过程的 slots5、slots5c 和 prepare5 只解释早期失败，不用于复算。10 Hz 末次补取 EE 时从探针根目录执行 eeget。离线不需要 Docker、厂商文件、互联网或环境凭据。

复核命令对报告原版八窗主表、第三与第四步树及关键否决项做机器比较，其他叙述按对应明细人工核验。RECOMPUTE_DIFF=0 指明细复算与归档一致。它不表示供数完整、正式业务通过或已完成历史 EE 算法复算。
