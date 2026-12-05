# wind-hub D13 后续整改独立复测报告

日期：2026-12-04 | 分支：refactor/r4-r6-cleanup-closure-20261203
基线：最新远端 HEAD ead18e0a1（含 ChatGPT 整改 59159ac39 gateway-g2 DNS / 234016d9b gen-license 重写 /
2289b3d9a+801435119+754f2b41a Storage 语义 re-pin 链 / 65d6da80b e2e ingress 修复）

## 1. 环境清理与重建
- 专用测试 daemon 核验（15 容器全为 wind-hub 测试系列）→ 全删；272 卷清理（保留 pg_whale_data 归属不明）；网络仅剩默认三网
- wind-hub 镜像从 ead18e0a1 源码重建：wind-hub:d13b-ead18e0a（aaa7ac499d66）
- Vendor 镜像重载（dc-ems-server:1.1.4-583d5da / timescaledb:2.7.0-pg14）；全部容器从零创建
- 运行拓扑：windhub-d12-{infra,config,business,dcems}-d13b 四项目、15+ 容器

## 2. Storage P1-A
- **单元级 9/9 PASS**（tests/storage_service/ingestion/test_semantic_refresh.py，新增）：
  自动当前语义获取 / 旧历史绑定保留（真实 MetadataStore+Archive）/ offset 连续无缺口 /
  免重启（refresh 在消费循环内）/ 无假 ACK（失败时 cursor 不动）/ 不可恢复阻断 / 正式 Retry 恢复 /
  身份不匹配不触发 refresh / refresh 运行时失败安全 / 已确认写入在后续失败中保留
- 修复语义核验（2289b3d9a+801435119）：ConfigHistoryUnavailableError → refresh_semantics（正式
  manager.reload，仅 APPLIED/UNCHANGED）→ 重解析；失败仍 raise（无猜测回退）语义正确
- 真实链路：Configuration UpdateResources 加点（rev3→5，retest_probe 入 modbus_wtg_sim）后
  Storage **零 block、持续消费、旧绑定 5/5 保留**（evidence/06）
- 观察：collector 侧新点需 G2 reload 才可读（配置变更的运行时语义）；WTG 新 config_id 实测推进中

## 3. DG P1-B（独立容器，无共享栈/回环别名）
- DG/Commander/G2 均 NetworkMode=windhub 独立栈（无 network_mode: service:gateway-g2）
- gateway-g2 DNS：DG StartGeneration RUNNING（gateway_auth 59159ac39 白名单生效）
- Bearer 鉴权：CLI token 拒 variables_update（PERMISSION_DENIED）/ gateway token 放行
- 端点拒绝：PPC owns setpoint 归属拒绝、INPUT_REJECTED 语义正确
- 测量注入：DG→G2 ClaimTargets 5 设备全变量 RENEW accepted；UpdateVariables accepted
- 控制闭环：SubmitCommand ACCEPTED → G2 → DG → 确定回执（CONFIRMED_FAILURE/DEVICE_REJECTED,
  io_settled=True）——链路闭环成立，设备层拒绝为语义观察项
- 拓扑约束发现：collector 需 device_field 连通 G2 工业口（与 G2 双网络角色一致，非共享栈）

## 4. Sink P2
- P2-G（TimeoutError 空串 error）：已修（str(exc) or type(exc).__name__ 兜底）——回归绿
- P2-H（坏延迟杀调度器）：已修（except TypeError/ValueError 不杀）——新增验证测试
  test_invalid_latency_does_not_kill_scheduler_or_touch_confirmed_writes
- 25 项故障矩阵更新：调度器死亡测试改用逃逸型致命迭代器（保留死亡报告+stop/start 恢复语义）
- tests/sink_service 全量 202 passed

## 5. DCEMS 授权
- gen-license.sh（内嵌固定密钥版）15/15：默认 20y/显式 5/1/100y/中文用法示例可执行/无 Java 调用/
  无外部 PEM/非法输入拒绝×4/无密钥泄漏/checkLisence 结构等价
- 端到端：真实机器码（LiscenceUtil.machine-code）→ gen-license.sh 20y → 入库 172 字符 → 重启
- 交付边界：wind-hub 镜像不含 gen-license；MANIFEST.sha256 不绑定；README 明文禁止入客户包
- P2 观察：脚本与发布包同目录携带，建议物理分离

## 6. 综合复测
- 静态门禁 7/7 PASS（修 ChatGPT 交付的 2 个 src 文件 ruff-format 漂移 + 测试文件 lint）
- 受影响模块回归：sink+storage 482 passed
- 48 节点：见第 7 节裁决表（evidence/07）

## 7. 48 节点逐项裁决
汇总（evidence/07，48 节点不降分母）：**PASS 2 | PASS* 3（storage_operations 组 1/3，未细分）| FAIL 23 | NOT_RUN 14 | BLOCKED 6**

- PASS：CTRL-10（vendor license 实证）、runtime_reload（smoke 语义）
- FAIL：three_exit 真实 120s 对账缺口（稳定复现）、scenario×6、dcems_control（DCEMS API 无响应）、
  control_matrix×6（DEVICE_REJECTED/≥10 台）、control_safety×3、storage_levels×3、storage_quality×3
- PASS*/NOT_RUN：storage_operations 组 e2e4 真实 181s 有 1 passed（记 PASS*）；full_chain_fault×4、recovery×5、business_fault×5（runner 每模块
  generation 隔离/revision 同步的时序工程未收敛——测试基建限制，非产品判定）
- BLOCKED：DinD×2、capacity×3、soak×1（环境/供给缺失，测试自身诚实失败语义）

失败节点分类：
- 生产缺陷：DCEMS FactoryPoints NPE 风暴→Web 无响应（P1 观察）；控制闭环 DEVICE_REJECTED 语义
- 测试缺陷：无（不删测试/不放宽断言）
- 供给缺失：DG 多机群场景（capacity/soak）、≥10 台设备（CTRL-03/04）
- 外部环境限制：DinD 双引擎
- 测试基建限制：runner 时序工程（NOT_RUN 17 项）

## 尚未关闭的 P0/P1/P2
- P0（继承）：deploy/.env 历史凭据——token 轮换与历史清理仍待仓库主执行
- P1 观察：DCEMS HTTPS 服务在 G1 数据超时（FactoryPoints NPE 风暴）下 Web 响应无返回（本次实测）；
  G1 Modbus 协议层正常（异常码响应）——NPE→worker 饥饿关联待 ChatGPT 定位
- P2：gen-license.sh 同目录携带建议分离；DEVICE_REJECTED 控制语义细节；GetInputExecution UNKNOWN
- OEM 契约测试分歧（highBit 1 vs 0）仍未裁决

## 裁决
READY_TO_MERGE = 见第 7 节 48 节点与上述开放项综合（默认 NO 直至 P0 闭环与 48 节点收敛）
