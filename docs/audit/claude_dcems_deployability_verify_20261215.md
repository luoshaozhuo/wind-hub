# third_party/dc-ems 可部署性独立验证报告（20261215）

- 对象：`third_party/dc-ems`（VERSION/MANIFEST.sha256 133 件校验全绿）
- 方法：洁净间复装（独立副本、全新 .env/口令/卷、HTTPS_PORT=28443 避让在用栈），
  严格按 README 流程首跑/签发/装钥/重启/验收；负例（篡改/过期授权）做 fail-closed 证明
- 执行环境：WSL2 + Docker Compose 5.0.2；执行位核对含 git 记录模式
- 原始证据：`/home/luosh/wind-hub-evidence/dcems-deploy-verify-20261215/`（授权材料仅此目录）
- 脱敏证据：`docs/audit/dcems_deployability_verify_20261215_evidence/`
- **结论：可部署（容器化模式，绕过两处缺陷后全链可用）；gen-license.sh 无缺陷确认；
  2 项 P 级 + 3 项 P3 交 ChatGPT**

## 1. gen-license.sh（任务书判断"没问题"）— 独立验证 CONFIRMED

| 项 | 结果 |
|---|---|
| 标准签发 `./gen-license.sh - < machine-code.txt` | **PASS**：exit 0，172 字符 Base64+换行 |
| 年份边界 | **PASS**：0/101/abc 均 usage exit 2（有效域 1..100，README 声明一致） |
| 无参 | **PASS**：usage exit 2 |
| 坏机器码 fail-closed | **PASS**：exit 2、零输出、不产生假授权 |
| 与 JAR `LiscenceUtil gen-license` 孪生等价 | **PASS**：同机器码同为 172 字符；字节不同（RSA 随机填充）；两者均被服务端受理 |
| 无参自检（内置样例解密） | **PASS**：输出 `源码内容：<ts_ms>\|DC-EMS\|<boardId>`——证明文格式与私钥在位 |
| MANIFEST 覆盖 | gen-license.sh **不在** MANIFEST——与 README「管理员工具与交付包分离」一致（刻意，非缺漏） |

## 2. 部署主链（deploy.sh，容器化）

| 步骤 | 结果 |
|---|---|
| MANIFEST.sha256 校验 | **PASS**（133/133；清单外=运行态+MANIFEST 自身+gen-license.sh，归属正确） |
| 镜像加载（server+timescaledb） | **PASS** |
| `.env` 引导（env.template）/独立口令 | **PASS** |
| db.property 语义一致拒绝静默覆盖 | **PASS**（守卫行为正确） |
| JKS 生成、sys_config 写入（listenPort/RMI/nodeRole） | **PASS** |
| 建容器/健康检查（db healthy+server running） | **PASS** |
| 首跑无授权码→打印机器码、exit 1 | **PASS**（文档语义） |
| 许可受理（装钥后重启） | **PASS**：`https listened on 28443` + `/api/login` 200（EmsApp.checkLiscense 通过） |
| 篡改授权负例 | **PASS（fail-closed）**：`应用发生异常：Padding error in decryption，请将机器码提供至管理员`；API TLS 挂断不可用 |
| 过期授权负例（years=0 → endTm=now） | **PASS（fail-closed）**：`应用发生异常：授权已过期…`；API 不可用 |
| 有效授权恢复 | **PASS**：重启后监听恢复+登录 200 |
| start.sh/stop.sh/status.sh 生命周期 | **PASS**（exit 0；状态正确翻转） |
| 「从任意当前目录可执行」 | **PASS**（/tmp 下执行正常） |
| 稳态重复部署幂等 | **PASS**：「检测到已有授权码，跳过授权流程」exit 0 |
| host-based 模式 | **NOT_RUN**（需 Java 8+/PostgreSQL/systemd/sudo；本环境无） |

## 3. 缺陷清单（交 ChatGPT）

| # | 级 | 描述 |
|---|---|---|
| D-1 | **P2** | **README 直调入口不可执行**：`./deploy.sh`/`./start.sh`/`./stop.sh`/`./status.sh` 在交付态为 git 100644，直调 `EXIT=126 Permission denied`（实测）；仅 `gen-license.sh` 为 755。README §54/§61/§67 的 `./…` 调用全部失效，须 `bash …` 绕过。属包体装配（模式位），非脚本逻辑 |
| D-2 | **P2** | **deploy.sh:146 许可安装校验恒败**：单引号 `printf '%s\\n'`（两反斜杠）输出字面量 `1\n`（3 字符）≠ `"1"` → 「授权记录不存在或存在多条，拒绝报告安装成功」假失败；而 UPDATE 实际成功（DB license 行 172 字符已证）。同文件 340 行 `'%s\n'`（单反斜杠）正确，系笔误家族。**文档流程「写入 Key→重新执行 deploy.sh」永不能完成**；`.deploy-mode` 因此不落盘。包内绕过：再跑一次走「已有授权码」跳过路径 exit 0；但跳过路径不执行重启（`docker restart` 在坏分支之后），文档「重启应用容器」须人工补 |
| D-3 | P3 | 跳过路径 printf 同族字面量（「跳过授权流程。\n」输出 `。\n` 文本），cosmetic |
| D-4 | P3 | **授权失败时进程不退出**：篡改/过期授权下 JVM 捕获异常打日志后滞留，端口仍 LISTEN（TLS 半挂、API 不可用）。业务面 fail-closed 成立，但端口开放易被误判健康——建议非零退出 |
| D-5 | P3 | 仓库 `third_party/dc-ems` 携带 gitignore 运行态残留（`.env` 含数据库口令、`.deploy-mode`、`config/db.property`、`dc-ems.jks`）——不入 git 但污染源树；建议交付/验证前清理机制 |

## 4. 一次性反馈

- PACKAGE_INTEGRITY=**PASS**（MANIFEST 133/133，清单外归属正确）
- GEN_LICENSE=**PASS**（签发/边界/坏码拒发/孪生等价/自检解密；用户判断确认）
- DEPLOY_CONTAINERIZED=**PASS_WITH_LIMITATIONS**（D-1 执行位、D-2 装钥校验假失败；绕过后全链可用）
- LICENSE_ENFORCEMENT=**PASS**（正例受理+篡改/过期 fail-closed+恢复自愈）
- LIFECYCLE_START_STOP_STATUS=**PASS**（含任意目录语义）
- IDEMPOTENT_REDEPLOY=**PASS**
- HOST_BASED_MODE=**NOT_RUN**（环境前置缺失）
- FINDS_TO_CHATGPT=**5**（D-1..D-5）
- READY_TO_MERGE=**N/A**（验证任务，无代码改动）
