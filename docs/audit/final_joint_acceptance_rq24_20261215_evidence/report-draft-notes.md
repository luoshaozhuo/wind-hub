# RQ24 集中联验过程记录（草稿骨架）

目标提交族：ba2c44095 → 75ad55e93 → 2768ea032 → **bdeed8bd1354**（本轮 fixture 修复入账后 HEAD；
候选镜像 windhub-int:bdeed8bd1354 = sha256:c1c810b66699…，OCI revision 标签==HEAD）。

## 世界与部署（D12 族，十机控制世界）
- 项目族：windhub-d12-{business,config,infra,dcems}-20261214rq24a（四项目互斥，infra 独立）。
- Configuration：schema 2.1.0，config_hash=[REDACTED-HEX]。
- DCEMS：dc-ems-server:1.1.4-583d5da（image sha256:30779cafbfc6…），十机 d10001..d10010，
  管理员授权（gen-license.sh 20 年）已写入并经启动校验；/api/login admin 实测成功；
  1 Hz 采集 ems_com_state=t。授权材料仅存专用证据目录，不入库不入报告。
- 数据链：DG control-10 → G2 → Collector → NATS(WH_HISTORY) → Sink → Kafka(windhub-history)
  /Redis(windhub:simulation:… 前缀) → Storage → TDengine（wh_simulation_f1f604fc141a8b4c，
  tb_wtg_ctrl001_092871632538d5d5 等，p_sim_active_power__wtg_sim_93391d961833e080，质量位图 GOOD）。
- 观测端口按 USAGE.txt §7 部署期对称发布至 127.0.0.1（ports.override.yaml）。

## 缺陷/缺口清单（分类待定稿）
1. [P2][DCEMS 部署脚本] third_party/dc-ems/deploy.sh:146 `printf '%s\\n'`（单引号双反斜杠）
   → 许可安装校验分支恒失败（字面量 `1\n` ≠ `1`），UPDATE 实际已成功；
   仅能走「检测到已有授权码」跳过路径。同文件 340 行 `'%s\n'` 正确，146 行为笔误家族。
2. [P2][DCEMS API] /api/login 缺 `auth` 参数时无限挂起（0 字节、无超时），应 4xx。
   正确契约：auth=b64("<ms-ts>/user/pass")（前端 encodeURI+btoa）。
3. [P1][部署契约] deploy/compose.yaml 采集器仅挂 windhub 网，而 inst_device 端点在
   device_field(192.168.40.x)：采集器容器直连设备面不可达 → 全部样本 value=null/quality=bad。
   本轮以部署期网络策略把 collector-realtime/reliable 补挂 device_field 后 GOOD 贯通。
4. [P2][供给/文档] JetStream 流 WH_HISTORY/WH_DLQ 无自动供给；且 Sink 契约要求
   WH_HISTORY max_age>0 有限限额、WH_DLQ subjects 须含字面 `wh.dlq`（不是 `wh.dlq.>`）。
   缺流时 Sink fail-closed（合法）但无部署文档记载建流契约。
5. [P3][可运维性] Sink 围栏脏态（failed preflight 残留 .owner）需人工清卷/恢复；
   fence_recovery.py 在库但无运维入口；清围栏时序（先停后清）错误会再破 exit receipt。
6. [P1][战役 C 供给缺口] serv_energy_manager(+device/mode/point/policy) 全空；
   供给工具不建 EM 服务行；EM 容器 bootstrap 恒 `NOT_FOUND:missing required configuration resource`。
   测试面：tests/energy_manager 仅模块级；无 DG→G2→Collector→NATS→Sink→Redis→EM→Commander→G2→DG
   闭环的正式 E2E/INT 用例（manifest.example 有 energy_manager 角色但无 TC 引用）。
7. [P2][世界供给] data-generator:control-10 场景无 grid_frequency/ROCOF 注入点，
   CTRL-05(PFR)/CTRL-06(惯量 ROCOF) 的 dg_disturbance 物理激励不可注入；
   本轮清单如实置空 input_updates，不以 wind_speed 冒充频率语义。
8. [P3][测试契约漂移] tests/e2e/manifest.example.json 的 scenarios/control_safety 仍为
   字符串占位，而现行测试要求结构化对象（scenario_id/input_updates/endpoints/source；
   CTRL-07 commands/max_applied/feedback）——模板陈旧。

9. [P3][部署契约/文档] DG 录制目录若由宿主 bind 提供（recording_dir 契约要求宿主可见），
   非 root(65532) 服务对宿主目录默认属主(1000) 无写权限 → 录制件静默丢失
   （日志 ERROR: Permission denied: …/recordings/….jsonl）。compose 无对应文档/初始化。
   本轮以测试目录 chmod 777 观测到 WRITE_OK 后复测。

10. [P2][测试健壮性·FIND-R2 同族] test_three_exit 冻结 truth=StartGeneration 后首个
    非空录制读回（约起机第 1 秒的爬坡样本），随后要求 Redis（仅持最新键、TTL=sample_time+0.5s）
    /TDengine/StorageRPC/DCEMS 四出口在 ±3s 同时命中同一源样本。实测：DG 物理模型爬坡约 35s，
    G1 反馈寄存器滞后中位 1.17s（长尾 8.8s）；DCEMS 侧对爬坡样本的值命中 12/82，
    Redis 单键 GET 命中率 4/10；common_truth 窗口极窄（爬坡起点 ±3s），120s 重试难达。
    同构诊断（8 轮）：td/srpc 命中 65~265、dcems 12~246、redis 0~32，common 恒 NO。
    定性：时序敏感（既有 FIND-R2 已声明同文件时序敏感），非出口数据缺失——
    值/时延物理实证：稳态时 DG↔DCEMS 读数一致（1980360.8W 相对误差<0.004%）。

## 战役中期战果（D12 族，清单 v2=d12-signed-v2）
- **test_dcems_control PASS**（18.36s）：DCEMS /api/config/setParam→G1 协议写事件→Commander
  SUCCEEDED/CONFIRMED_SUCCESS→G2→DG APPLIED→DCEMS 物理反馈。修复过程：成对令牌同值
  （GATEWAY_COMMANDER==COMMANDER_GATEWAY、GATEWAY_GENERATOR==GENERATOR_GATEWAY）、
  TLS 经 JKS/自签 CA 导出 PEM 建立真实信任（未关校验）。
- **test_scenario_matrix 6/6 PASS**（E2E-01..06，三出口真实归档+wind_speed_mean 物理激励）。
  首轮 E2E-01..04 因清单误用 wind_speed（OUTPUT 不可写）FAIL——ListVariables 实证可写输入=
  {sim_control_mode, sim_power_limit_setpoint, sim_active_power_setpoint__wtg_sim,
  sim_reactive_power_setpoint__wtg_sim, wind_direction, wind_speed_mean, turbulence_intensity?}；
  v2 清单改 wind_speed_mean 后全过（首发失败证据保留）。
- **test_control_matrix 0/6 FAIL**（分类）：CTRL-01/04=DCEMS API urlopen 15s 读超时（空载实测
  0.01s，负载下偶发）；CTRL-02=running_generation NOT_FOUND（逐用例夹具生命周期）；
  CTRL-03=十机测量向量不满足（相位仅单机 setParam，AGC 全场分配需场级控制点）；
  CTRL-05/06=无频率/ROCOF 注入点（input_updates 空，PFR/惯量物理不可激励，缺口 7）。
- **test_three_exit 0/10 FAIL**（20-29 批次）：时序敏感（缺口 10）。

## 过程性环境事实（非缺陷）
- Kafka 主题 windhub-history、JetStream 双流为操作员供给项（本轮已建）。
- DCEMS 首启视图创建（energy_report_view/pldata_*）在 data.* 表未就绪时报错，属首启时序噪声。
- 测试代际与预热代际互斥（StartGeneration RESOURCE_BUSY）：跑测前须 StopGeneration。
