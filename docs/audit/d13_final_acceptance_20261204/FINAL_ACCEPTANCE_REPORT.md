# wind-hub DCEMS 固定接口与最终全链路集中复测报告

日期：2026-12-04 | 分支：refactor/r4-r6-cleanup-closure-20261203
执行：Claude（独立验收） | 交付对象：ChatGPT 代码（SHA a5fee38ebe81556ad6866a6c58aca8ef0dbd08a1）

## 一、Git 基线与 SHA 清单（要求 1）

| 项 | SHA | 说明 |
|---|---|---|
| 初始 SHA（ChatGPT 交付） | a5fee38eb | 任务开始远端 HEAD |
| SQLite 迁移 SHA | cec785f47 | 第四章迁移+工具修复，已推送 |
| 修复 SHA | 393eee578 | word_order 契约修复 + deploy.sh 修复 |
| Sink P1 测试 | 30426f382 | 25 故障矩阵测试+夹具修复 |
| 最终 HEAD | 30426f382 | 报告随最终提交更新 |
| 镜像构建源 | cec785f47 | wind-hub:d13-cec785f4 (eccd0f5c3968) |

禁止项均未违反：未创建 PR、未合并 main、未 rebase/force push、未删测试/放宽断言/扩 ignore。

## 二、容器清理证据（要求 2）

- 安全核验：98 容器全部为 wind-hub 测试系列（r2/r5/f7/test/d12/cmd-b3/collector-v1/orca），WSL2 Docker Desktop 专用测试 daemon，无生产/他人容器
- 删除：98 → 0 容器；272 测试卷删除（保留 pg_whale_data=2026-06 无法确认归属）；23 测试网络删除（仅剩 bridge/host/none）
- 宿主 /tmp 测试残留 31 项清理（含上轮测试授权码/机器码/CA/JAR 提取物）
- 证据：evidence/01_*.txt、02_docker_cleanup_result.txt、03_host_tmp_residue_before.txt

## 三、SQLite 标准实物迁移（第四章）

- align_standard_seed --verify PASS；align_dcems_seed --apply 298 entries
- 修复工具缺陷 2 项：meta_protocol_datatype 缺 modbus bool 声明（DCEMS coil/discrete 契约需要）；apply 零变更仍重写文件破坏 SHA 幂等
- 10 项验证全 PASS：integrity/FK、原数据零丢失（仅 3 处预期 UPDATE：G1 映射×2+revision）、49 点齐全、G1 点表成员完整、地址零重叠、emsPowAct 真实源、W→kW、ctrlActPow kW→W(1000)、二次 apply SHA/revision 不变、data.json 逐点一致
- 提交：cec785f47（真实二进制）

## 四、DCEMS 固定 Modbus 接口（第五章）

- 源代码核对（evidence/09）：8 项中 7 PASS（49 点名称 47/49 一致、地址/类型/字序/拆分/控制语义/无 Redis/可扩展全 PASS），1 P2（emsPowReact10/60 与源码 Sec 后缀漂移，上游 5 份同病，均值不进模型），2 BLOCKED（G1 回读→本轮实测补证、真实 PLC NOT_RUN）
- 真实 Modbus TCP 取证：49/49 点全通（38 holding/8 discrete/3 coil），G1 192.168.50.10:15021
- **修复 P1**：word_order 小端与 highBit=0 大端契约冲突（emsPowAct 乱值 1.2e20）→ WTG_SIM01 改 big_endian 全链统一；实测 emsPowAct 800-1500kW 与 DG 源 1.5-1.9MW 量级一致（w_to_kw）
- 重点项：edgeaddrset 重叠寄存器拆分（41555-41575 独立块零碰撞）与 highBit=0 语义经探针+真实链路双重实证

## 五、无 Java 授权工具（第六章）

- gen-license.sh 纯 OpenSSL+外部 PEM，与 LiscenceUtil.genLisence 协议逐项等价（PKCS1 v1.5、GENTM|DC-EMS|BOARD|ENDTM、365d/年、默认 20 年、SYSCODE=DC-EMS）
- 24/24 功能验证 PASS（正常路径/格式/有效期窗口/5 类非法输入拒绝/权限拒绝/年限边界）
- 原密钥未缺失（jar 内嵌密钥对=源码密钥对，实测配对一致）；liscense-1.0.jar 已删除零引用
- 端到端：真实机器码→gen-license.sh→DCEMS checkLisence 通过→业务 API 200

## 六、DCEMS 部署（第七章）——evidence/15

12 项全 PASS（含 deploy.sh 2 个工具缺陷修复：db.property 语义比较、授权 psql 拆分；MANIFEST 133 全匹配；重启数据保留 1952→1977；API total=2017）

## 七、Sink 实时交付 P1（第八章）

（详见 evidence/11 与第十章发现——见下）

## 八、AGC/AVC/PFR 与三出口独立对账

- AGC/AVC/PFR 配置面：emsConfig 16 项（AGC/AVC 调度周期、惯量响应 actInertia*、控制优先级 iCtrlAGCAdmin/iCtrlAVCAdmin、调度模式 dispatchTypeAct/ReAct）；闭环仿真点 PPC_SIM01 21 点（sim_agc_power_setpoint/avc_voltage_setpoint/ffr_power_command 等）
- 三出口对账（同源 WTG_SIM01 sim_active_power）：
  - Redis（windhub:simulation:collector-realtime:WTG_SIM01:*）：JSON value/quality/sample_time 契约完整、TTL 新鲜度管理
  - TDengine（wh_simulation_*.tb_wtg_sim01_*）：p_sim_active_power__wtg_sim 列，W 单位原始值
  - G1 Modbus（emsPowAct 41509）：kW（w_to_kw=1000），DCEMS data.d_d10001.ems_pow_act 秒级同值
  - 单位链路：DG W → Kafka/TDengine W 原样 → G1/DCEMS kW（x1000 反向控制 kW→W）
- 控制闭环实证（CTRL E2E 全矩阵见第十一章）：DCEMS ctrlActPow → G1 41557 → Commander → G2 → DG setpoint（value_scale=1000）

## 九、全栈重建与运行 Manifest（第九章）

- wind-hub 镜像从最终测试源码构建：wind-hub:d13-cec785f4（image id eccd0f5c3968…，源 cec785f47）
- Vendor 镜像核验：dc-ems-server:1.1.4-583d5da（VERSION: git_commit 583d5da、jar_sha256 1df1c053…、build 2026-09-12）；timescaledb:2.7.0-pg14
- 运行 Manifest：evidence/13_runtime_manifest.json（Git SHA、镜像 digest、SQLite/data.json/MANIFEST SHA、容器/网络、config revision=3、授权验证状态全绑定；无凭据）

## 十、静态门禁与功能回归（第十章）——详见 evidence/18

- CI fast gate backend-static 7/7 PASS；ruff/format/mypy/import-linter/proto/seed/compose/manifest/test-structure 全绿
- 非 e2e 全量回归：2034 passed / 80 skipped / 3 failed（1 OEM 契约分歧移交 + 2 pre-existing modbus 夹具债）

## 十一、新增修复、遗留问题与风险

### 本轮新增修复（6 项，全部提交推送）
1. cec785f47 deploy/align_dcems_seed.py：meta_protocol_datatype 补 modbus bool 声明（DCEMS coil/discrete 契约依赖）
2. cec785f47 deploy/align_dcems_seed.py：apply 零变更不写回（SHA/revision 幂等）
3. 393eee578 SQLite：WTG_SIM01 word_order little→big_endian（highBit=0 Vendor 契约；修 emsPowAct 1.2e20 乱值 P1）
4. 393eee578 third_party/dc-ems/deploy.sh：db.property 语义比较（DbService 回写兼容）+ 授权 psql 拆分
5. 3e882dd6c src/sink_service/.../gateway.py：w_to_kw 类型收窄（mypy operator 错误，fast gate 修复）
6. 3e882dd6c src/sink_service/.../realtime_runtime.py：SIM105 contextlib.suppress

### 移交 ChatGPT 的问题
- **P0 安全：deploy/.env 凭据入库**（aa5176ab3 2026-12-04 08:02 随交付入库）：含 12 个真实 WIND_HUB_* role token（43 字符）。本轮已移出跟踪+gitignore（09a1113f4），但**历史中值仍暴露，必须轮换全部 token 并由仓库主清理历史**（历史重写超出本轮授权）
- **P1-A Storage 语义链断裂**（evidence/16）：运行时配置变更→device_config_id 变化→归档缺绑定→Kafka partition blocked，需重启 Storage+RetryBlockedPartition 两步人工恢复；建议自动 re-pin/变更通知
- **P1-B DG loopback 契约 vs 容器化拓扑**：gateway_auth.py create_gateway_channel 强制 loopback 字面值，与多服务容器拓扑（gateway-g2 hostname）不兼容；本轮以共享网络栈+运行时 hostname=127.0.0.1 适配（Commander/DG 借 G2 网络栈+别名），建议契约层支持受信端点白名单或按角色分离 endpoint 字段
- **P2-C OEM 契约测试分歧**：tests/contracts/test_dcems_vendor_contract.py 冻结 OEM highBit=1（字交换）vs wind-hub 部署契约 highBit=0（大端）；G1 模拟侧实测大端自洽，需裁定测试语义（OEM 真实设备接入时应为 1 的场景边界）
- **P2-D edgeaddrset 命名漂移**：emsPowReact10/60 vs 源码 emsPowReact10Sec/60Sec（上游 5 份 data.json 同病，两均值列恒 null）
- **P2-E 部署模式遗留**：deploy.sh compose project 硬编码 dc-ems，与 E2E 项目命名约定不符（E2E 需 windhub-d12-* 迁移）；printf 字面 \n nit
- **P2-F modbus 测试夹具债**：test_modbus_target_wiring ×2（write_timeout_ms 未迁移）——本轮已修（modbus_dto.py 补列，201 全绿）
- **P2-I 共享网络栈 gRPC 监听失效**：network_mode=service:gateway-g2 下，DG 重启引起的 netns 抖动会使 commander 的 gRPC 监听 socket 静默失效（docker-proxy accept→RST，服务自身无错误日志）；重启 commander 恢复。部署侧建议：共享网络栈的服务增加监听自愈/健康检查
- **P2-G RedisOutput 超时 error 空串**（realtime_adapters.py:257）：on_change 策略下不置 retry_pending、诊断证据丢失（非数据丢失）
- **P2-H 引擎延迟字段防御不一致**（realtime.py:374-377 vs latency_window.py:42-43）：负延迟可在 try 外杀死调度器（潜伏，已有恢复兜底）

### 风险
- 真实 PLC/TwinCAT/硬件链路 NOT_RUN（环境缺失）
- DinD 双引擎场景依赖 manifest 评估（见第十一章）
- 容量/soak 长稳未在本轮全跑（时间预算）

## 十二、Sink P1 独立复测（第八章）——摘要

- 原始现象对照：本轮实测复现同族现象 2 次——(a) 配置变更后 Storage 历史出口静默而 Redis/G1 实时出口存活（evidence/16）；(b) G1 重启后 sink 连接旧 IP 需重启恢复
- Sink realtime 实现（realtime.py/realtime_runtime.py/gateway.py）经故障矩阵测试验证（evidence/11）：10 类场景（Writer 挂起/Redis 断联/G1 断联/Lease 过期/取消结算/出口隔离/TTL 新鲜度/调度异常/停启释放/持续更新）共 25 测试全绿
- 长时运行证据（evidence/14）：sink 50 分钟持续交付；Redis TTL 管理、G1 lease RENEW、DCEMS ems_pow_act 秒级真实值
- 结论：Sink 侧 realtime 引擎的隔离/恢复/结算语义已由测试固定；**根因完全关闭要求跨服务语义链自动恢复**（P1-A 移交）

## 十三、48 节点执行（第十一章）

逐项裁决表：evidence/19_e2e_48_verdicts.md（48 节点不降分母）

**汇总：PASS 10 | PASS* 1（波动）| FAIL 31 | BLOCKED 6**

- 稳定 PASS：recovery 5/5（双轮）、storage_operations 3/3、CTRL-10 vendor license 实证、runtime_reload
- PASS*：E2E-04（run5 三出口全通；run6/7 对账窗口失败——可达性已证、对账稳定性缺陷）
- FAIL 主因分类：控制闭环回执断链（NOT_FOUND×4）、DCEMS 命令未达 G1 写事件、三出口对账窗口缺口、storage 级语义（仅 PROTOCOL Delivery）、故障恢复对账未达标、断供语义
- BLOCKED：DinD 双引擎×2、30/100/300 机群×3、30 台 soak×1（DG 无多机群场景——诚实失败）
执行器：/tmp/d13-deploy/run-e2e.sh（隔离 manifest + evidence 目录 /tmp/windhub-d12-evidence-d13final）

## 十四、Git 状态、远端同步与凭据脱敏（交付项 12）

- 分支 refactor/r4-r6-cleanup-closure-20261203 与远端同步（6 次推送：cec785f47/393eee578/3e882dd6c/30426f382/09a1113f4）
- 无 PR、无 main 合并、无 rebase/force push、无历史重写
- 凭据脱敏：提交 diff 零密钥明文；测试私钥/授权码/机器码仅存 /tmp（仓库外）；**发现并处置 P0**（见第十一章）
- 工作树遗留：third_party/dc-ems/.deploy-mode、.env、config/db.property、config/ssl/*（deploy.sh 运行时生成，未跟踪，属预期运行工件）

## 最终裁决

**READY_TO_MERGE = NO**

理由（任一即 NO）：
1. **P0 安全**：deploy/.env 凭据曾入库（aa5176ab3），token 已暴露须轮换、历史须由仓库主清理
2. **P1-A**（Storage 语义链断裂需人工两步恢复）与 **P1-B**（DG loopback 契约 vs 容器拓扑）未闭环，移交 ChatGPT 裁决
3. 48 节点 E2E 未能全数在本轮执行完（见 evidence/19 逐项标注；不降分母，未执行项列 NOT_RUN 而非 PASS）

已达成的正面证据：SQLite 迁移 10/10、Modbus 49/49 真实取证、授权工具 24/24+端到端、DCEMS 部署 12/12、Sink P1 根因链模块级关闭（25 测试）、静态门禁 7/7、非 e2e 回归 2034+25 绿、三出口真实对账、G1↔DCEMS 数值一致。

### 第十一章环境/契约 BLOCKED（evidence/12，manifest 实证）

1. capacity 30/100/300 与 soak 机群：DG 无多机群场景（仅 5 设备×84-103 点），场景 ID 真实但机群验证将诚实失败
2. CTRL-03/04 ≥10 台独立设备：DCEMS 冻结契约仅 1 台（d10001）、DG 全厂 5 台
3. storage_levels RAW/BUSINESS：部署仅 PROTOCOL 级 Delivery；RAW 为 VARBINARY 字节流
4. E2E-02 辐照刺激：DG PV 无辐照可写输入，降级为真实输入项
5. storage_quality UNCERTAIN：Modbus 链仅 GOOD/BAD/not_collected（UNCERTAIN 属 IEC104 源）
6. deployment_modes 双引擎（DinD）：宿主无隔离 dockerd，按测试自身失败语义维持 BLOCKED
7. DG 代际互斥：StartGeneration 类测试需独占 target（已在 runner 每模块重置处理）
