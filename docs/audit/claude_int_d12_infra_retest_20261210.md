# wind-hub INT/D12 测试基础设施独立复测报告

- 执行：Claude（独立静态检查、测试、审查、机械格式修复）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`541794e115bb0577b6e3a3e1d6694a979013fb5c`（fetch 后与远端一致，工作区起始干净）
- 本轮差异（`154c136c1..HEAD`，4 提交 3 文件 +479）：`tests/e2e/attest_manifest.py`（D12 签发器 +230）、
  `tests/scripts/ci/test_d12_manifest_attestation.py`（+238）、`tests/e2e/conftest.py`（+11 消费契约）

```ini
STATIC_CHECK = PASS
D12_ATTESTATION_TESTS = PASS
INT_ATTESTATION_REGRESSION = PASS
INT_CANDIDATE_BUILDER = PASS
DEPLOYMENT_REGRESSION = PASS
INT_TEST_COLLECTION = PASS
D12_TEST_COLLECTION = PASS
OCI_PROVENANCE = PASS
MANIFEST_CONTRACT_COMPATIBILITY = PASS
REAL_STACK_PROVISIONING = CONDITIONAL
INT_001_003_004_11 = BLOCKED
REAL_E2E = BLOCKED
TEST_RESOURCE_CLEANUP = PASS
```

**裁决要点**：
1. **D12 签发器十二项核验全部成立**（§4），17 例测试（含 10 组负例参数）全绿；
   INT 签发器 11 例、OCI 候选构建 4 例回归无回归；签发器与 INT/D12 Fixture 消费
   契约双向一致（Storage 身份/OCI revision/DB 运行态三点运行时复核）。
2. **静态 7 门禁 RC=0**（仅 1×SIM300+格式漂移，已机械修复；mypy 0/395）。
3. **真实堆栈供给能力 CONDITIONAL**：工具链/配置面完整可建立 INT-001/003 与 D12 堆栈
   （§6 逐项），但当前环境未部署、无签发 Manifest，且 **DCEMS Vendor 镜像/许可不可得**
   （第三方许可缺失，XMOD-TC-004 与 E2E-DCEMS 段绝对阻断）。
4. **本轮零生产/测试逻辑缺陷**；无需 ChatGPT 继续编码即可推进（剩余为环境供给与
   第三方许可，均非代码问题）。

---

## 1. 基线与差异

`HEAD == origin == 541794e11`，工作区干净；4 提交均为 D12 签发器及其测试与
conftest 消费契约（无生产代码、无冻结设计/第三方/发行源改动——双源 SHA256 全程
`36315622…`/`45622fbd…` 不变）。

## 2. 静态检查（逐项 RC）

| 命令 | RC | 证据 |
|---|---|---|
| `ruff check src tests deploy scripts` | 0* | 交付基线 1×SIM300（`attest_manifest.py:126` Yoda 条件）机械修复后 All checks passed |
| `ruff format --check src tests deploy scripts` | 0* | 2 文件格式归一后 801 全格式化 |
| `mypy src` | 0 | Success: no issues found in 395 source files |
| `lint-imports` | 0 | 23 kept / 0 broken |
| `python -m compileall -q src tests deploy scripts` | 0 | PASS |
| `python scripts/check_test_structure.py` | 0 | PASS（284 test files） |
| `python scripts/generate_rpc.py --check` | 0 | PASS，contracts/ 零 diff |

*标注项为交付自带机械格式问题，修复仅限 `--fix` 安全项与 format 归一，断言/判据零改动。

## 3. 签发器专项测试（32/32）

| 文件 | 例数 | 结果 |
|---|---|---|
| `tests/scripts/ci/test_d12_manifest_attestation.py` | 17 | PASS（1 全绑定 + 10 负例参数 + revision/混合镜像/覆盖拒绝/0600/停容器/符号链接草稿） |
| `tests/scripts/ci/test_int_manifest_attestation.py` | 11 | PASS（回归无退化） |
| `tests/scripts/ci/test_int_candidate_builder.py` | 4 | PASS（源绑定/脏树拒收） |

## 4. D12 签发器十二项独立核验

审查对象：`tests/e2e/attest_manifest.py`（本轮新增）+ `tests/e2e/conftest.py` 消费侧。

| # | 要求 | 实现与证据 | 结论 |
|---|---|---|---|
| 1 | Docker 身份来自实际 inspect | `_image_identity`→`tests.e2e.conftest.docker_inspect`（真实 docker CLI），Running+sha256 镜像 ID 双验；停容器/非固定镜像负例 | ✓ |
| 2 | 第一方镜像匹配当前 Git SHA | 全部第一方角色（configuration/generator/commander/gateway_g1/gateway_g2+业务服务）`org.opencontainers.image.revision`==`_git_sha()`；异源 revision 负例；conftest 消费时逐角色复核 | ✓ |
| 3 | 第一方模块一致 OCI 镜像 | `first_party_image` 单镜像收敛，混合镜像负例 | ✓ |
| 4 | Configuration Hash 真实 RPC | `_configuration_identity`：GetDatabaseInfo+Bearer（WIND_HUB_D12_* 隔离令牌）、ready+64hex+schema_version | ✓ |
| 5 | Storage 服务身份与数据点身份一致 | 顶层 `storage.container`==`services["storage"].container`；generator/storage `device_id`+`point_id` 非空且逐字段相等；conftest 运行时复核同契约 | ✓ |
| 6 | DCEMS Server 与数据库实际运行 | `dcems.server_container`+`db_container` 均 inspect（Running+镜像 ID）；conftest 消费时再验 DB Running | ✓ |
| 7 | Compose 项目明确隔离 | business/configuration/infrastructure 三项目互异（负例）、DCEMS 第四项目独立且同 run 后缀、`windhub-d12-*` 正则 | ✓ |
| 8 | 占位符不得冒充真实资源 | `_placeholder` 递归（REPLACE/REAL_/D12_GENERATOR_/…/:PORT），签发前后双检；排除项仅为签发器派生字段 | ✓ |
| 9 | 拒绝覆盖已签发文件 | `FileExistsError` + `os.O_CREAT|O_EXCL`；覆盖负例 | ✓ |
| 10 | 输出 0600 | `os.open(..., 0o600)`；`test_..._writes_private_file_without_secrets` 验权限且无秘密泄漏 | ✓ |
| 11 | 不创建容器/伪造协议/改生产数据 | 全程只读：docker_inspect+GetDatabaseInfo；无 docker run/写库/协议模拟路径（代码审查+模块文档约束） | ✓ |
| 12 | 符合 D12 Fixture 运行时契约 | conftest +11 行：Storage 身份一致性断言、逐角色 OCI revision==钉定候选、Vendor DB Running——与签发器输出字段一一对应 | ✓ |

## 5. 原有测试回归

| 项 | 结果 |
|---|---|
| `pytest tests/cli/deployment -q` | **68 passed**（D1 修复后持续全绿） |
| `pytest tests/scripts/ci -q` | **229 passed**（含签发器 32） |
| `pytest tests/cross_module -q` | 6 passed + **46 fixture 级 BLOCKED**（`WIND_HUB_INT_MANIFEST` 缺失，fail-closed 语义正常，**非生产缺陷**） |
| `pytest tests/e2e --collect-only -q` | **49 collected**（正常；执行侧同为 D12 manifest fail-closed） |

收集核对：INT-001（7：3 协议+mixed+3 E/R）、INT-002（2+4 反例，其中 2 例真实 PASS 维持）、
INT-003（9）、INT-004（3）、INT-11（27）= 52 例全部正常收集；D12 相关（e2e 49 + 签发器 17）
正常收集。未标记任何依赖真实 Manifest 的测试为 PASS。

## 6. 真实环境供给审查（逐项能力与阻断分类）

| 能力 | 现状 | 判断 |
|---|---|---|
| OCI 候选镜像构建 | `tests/cross_module/build_candidate.py`（干净树+`WIND_HUB_SOURCE_SHA` 构建+revision 复核）+ `deploy/Dockerfile` 多阶段 poetry 锁定构建 | **可运行**（代码/配置齐） |
| Configuration 独立启动 | `deploy/compose.yaml` `configuration` 服务 + USAGE 四步独立启动法 | **可启动** |
| Kafka/NATS/Redis/TDengine | compose 基础设施四服务 + `*-data` 卷；本地镜像（3.9.1/2.10/7/3.3.6.13）齐 | **可启动** |
| Collector/Sink/Storage 数据通路 | compose 业务五服务（collector×2/sink/storage/commander 等）+ windhub 网络互通 | **可建立**（第一方全链） |
| G1/G2/DG 真实协议端 | gateway-g1/gateway-g2/data-generator 在 compose；G2+DG 按冻结设计模拟三协议 PLC | **具备运行条件** |
| DCEMS 许可与不可变 Vendor | USAGE 明示第三方 Vendor 镜像/许可现场提供，不随包分发；`third_party/dc-ems` 仅数据权威 JSON | **未具备：第三方许可缺失** |
| Manifest 签发 | INT/D12 双签发器+双模板+E2E_SUPPLY 工作流文档 | **可签发**（依赖堆栈就绪，操作员步骤） |
| Fixture 接受签发结果 | `tests/cross_module/conftest.py`（int_manifest）与 `tests/e2e/conftest.py`（D12）校验契约与签发器输出匹配 | **可接受** |

**阻断点分类**：
- **代码缺失**：无（工具链完整，本轮零缺陷）。
- **配置缺失**：无（compose/Dockerfile/双模板/USAGE/E2E_SUPPLY 齐备）。
- **环境缺失**：当前无运行中的隔离 Compose 栈、无已签发 INT/D12 Manifest——属操作员
  供给步骤（按 `tests/support/E2E_SUPPLY.txt`：构建候选→起隔离栈→填草稿→一次性签发→执行），
  工具能力无缺口。最小复现：`WIND_HUB_INT_MANIFEST` 未设时 fixture 即 fail-closed BLOCKED。
- **第三方许可缺失**：DCEMS Vendor 镜像与运行许可不可得——XMOD-TC-004、E2E-DCEMS 段
  （三出口 DCEMS 侧）绝对阻断，须授权方提供后方可实测。

## 7. 剩余问题与优先级

| # | 优先级 | 问题 | 归属 | 需 ChatGPT 编码？ |
|---|---|---|---|---|
| 1 | P1（环境） | 隔离 INT/D12 堆栈未部署、Manifest 未签发 | 运维/操作员 | 否（工具已备） |
| 2 | P1（第三方） | DCEMS Vendor 镜像/许可不可得 | 授权方 | 否 |
| 3 | P3（历史） | 离散多端点集群身份真 Broker 证明（D2） | ChatGPT 可选 | 可选 |
| 4 | P3（历史） | 启动期 SIGTERM 悬挂残余（D3） | ChatGPT 可选 | 可选 |

**结论：无需 ChatGPT 继续编码即可推进真实 INT-001/003 与 D12 供给**；仅 DCEMS 段
等待第三方许可。D12 签发器/INT 供给工具链经本轮独立核验可交付使用。

## 8. 资源清理

本轮测试全部为 stub 级（签发器单测不触真实容器），`docker ps -a` 测试后为**空**；
未创建长驻容器；未删除任何非本轮数据/卷/第三方资源；发行源 SQLite 与 DCEMS JSON
SHA256 不变。机械修复 2 文件（SIM300+格式）随报告提交。
