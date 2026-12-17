# wind-hub 后端 Release Gate 独立验收（2026-12-16）

**RELEASE_GATE FAIL，退出码 1。不得据此签发候选。** 被测提交为 1ca47e7c164bec27e2ebe59d097afae979929f81，原分支 fix/release-qualification-20261212 验收前远端 HEAD 与本地一致。审计提交仅含报告及[脱敏证据](release_gate_backend_20261216_evidence/)，未修改代码、设计、测试、判据或历史记录。

## 环境与正式结果

激活仓库 wind-hub 环境，执行 `python3 scripts/dev.py env`，Python 3.12.16 通过。以 `python3 scripts/ci_gate.py release --part backend` 原选择运行。保留 scripts/ci_gate.py:223–247 的两个 pytest 阶段及原裁决。未额外执行 D12、硬件、长稳或独立容量专项。门禁自行选中的 Storage 恢复和容量用例未排除。

| 最后一次完整运行 | 裁决 | 证据 |
|---|---|---|
| 静态检查 | PASS | 结构、两个 Seed、Ruff、格式、mypy、import-linter 均通过 |
| 全量收集 | PASS | 3374 项 |
| backend-full | FAIL | 2919 passed，4 failed，22 errors，363 deselected，0 skipped，0 blocked。JUnit 计数 2945，含同一测试在调用和清理阶段分别报错 |
| e2e-matrix-contract | PASS | 17/17 |
| 后端发布门禁 | FAIL | release.log、errors.txt |

## 首发及环境处置

- first.log 保留首次失败。裸环境无法定位 core 与当前 Collector，tests/conftest.py:37 拒绝收集。补上当前仓库 src 和根目录的 PYTHONPATH。
- retry.log 记录 INT 未签发、Docker 地址池耗尽和独立归档挂载缺失。释放三个已确认空闲的旧验收网络，使用测试专属网络和独立容器，复用已验证的 taosdump。采用私有用户、PID 和挂载命名空间以隔离归档卷及 hosts。未操作共享或生产实例。
- isolated.log 记录旧测试配置与当前 Sink 参数不匹配、EnergyManager 缺配置、授权字段为字符串、部署预检与实时 Collector 的 Service ID 冲突等。改用目标版本生成的临时 INT 配置，补齐真实 EM 资源、布尔授权、WH_HISTORY DiscardOld 和实际 TDengine 列及质量索引。按目标 SHA 构建镜像并重新签发。部署预检后启动本次实时 Collector。最终 INT 三协议和混合链路未再报错。预备过程见 preflight.log、image、sign6.log 和 health5.log。
- 运行日志为脱敏节选，保留原日志 SHA256、退出码和关键错误。未提交凭据、完整清单或数据库。本次专属栈已停止。

## 失败归因与建议

**测试缺陷，3 项。** tests/cross_module/common_rpc/test_common_real.py:65–66、82–127 对 Collector、Sink、EnergyManager 的查询与 ReloadConfig 复用同一份 metadata。三项均于第 127 行返回 gRPC PERMISSION_DENIED（7），详情为 insufficient RPC scope。src/core/infrastructure/rpc_auth.py:28–29、35–50、98–112 将读取和重载划分为 query、config，独立角色凭据不得复用。三服务在 src/collector/main.py:280、src/sink_service/main.py:127、src/energy_manager/bootstrap.py:43 启用此约束。仅替换清单中的单个凭据不能同时满足两个角色。建议由测试清单提供独立配置身份，重载使用配置凭据，读取和复核继续使用查询凭据。保留未授权拒绝断言及生产鉴权。

**环境问题，1 项失败及 22 个错误。** tests/storage_service/ingestion/test_tdengine_wide_probe.py:45–85、531–562 在专属容器重启后继续使用原端口。随机宿主端口由 10572 变为 11864，出现 0xE001、Connection refused、errno 111。另起带专属标记的 TDengine 3.3.6.13，固定回环端口 24641，同一文件按原 functional and not hardware 选择复核，28 项均通过，52 项未选。见 d2.log、d2-cases.txt。固定端口复核未替代完整门禁，未将多次运行拼接为 PASS。

**生产缺陷。** 本次失败未确认生产代码缺陷。三项鉴权测试仍须修正后重新执行完整门禁。当前 SHA 不具备发布门禁通过证据。
