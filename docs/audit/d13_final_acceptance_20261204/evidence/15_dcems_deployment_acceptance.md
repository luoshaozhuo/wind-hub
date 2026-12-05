# Task 7 DCEMS 部署与数据库初始化验收 (2026-12-04)

## 部署方式
- `bash third_party/dc-ems/deploy.sh --mode containerized`（原样 vendor 部署入口）
- 项目 dc-ems，容器 dc-ems-dc-ems-db-1（TimescaleDB）+ dc-ems-dc-ems-server-1（Java 8 业务）
- HTTPS 8443（SERVER_PORT）、RMI 9444、NODE_ROLE=primary

## 逐项证据
1. 容器加载当前 data.json：bind mount `app/server/data.json:/opt/dc-ems/data.json:ro`（compose.yaml 契约）；启动日志 `init datagetter ok : gateway-g1,15021`
2. Docker DNS gateway-g1：同上日志证明解析成功
3. plant_control 通信：dc-ems-server 加入外部 plant_control 网络；ems_pow_act 秒级更新（见 14_sink_sustained_delivery.txt）
4. 数据库仅内部网络：dc-ems-db 无 host 端口映射（compose 契约 + docker ps 验证）
5. 首次空库自动初始化：35 表（public+data schema）由 DbStructService 首启创建
6. 不依赖 trim-db.py：发布包 0 文件 0 引用
7. 初始化后安装授权：gen-license.sh（OpenSSL+外部 PEM）生成 172 字符授权码 → deploy.sh ensure_license 写入 ems_config → 重启
8. 授权安装后重启验证业务 API：login=200 登陆成功；POST /api/data/getDeviceData 返回 total=2017 行（tm/emsPowAct/emsWinSpd 真实列）
9. 重启不重建/覆盖：data.d_d10001 行数 1952→1977（保留且继续增长）
10. 设备/端口与 data.json 相符：d10001、serverIp1=gateway-g1、port1=15021（真实 Modbus TCP 取证 49/49 点）
11. MANIFEST.sha256：133 文件全 OK（含修复后 deploy.sh 的重新摘要）
12. 凭据清理：git ls-files 无 .env/db.property/JKS/PEM；提交 diff 无密码明文；测试 .env/私钥均在仓库外（/tmp）

## 期间修复的 vendor 工具缺陷（deploy.sh）
- D-1：DbService 回写 config/db.property（Java Properties 注释头+键序变化）后重跑 deploy.sh 被 raw-byte 比较拒绝 → 改语义 key=value 比较（反转义）
- D-2：ensure_license 的 UPDATE+SELECT 多语句 psql 输出含表头，tail -1 判定失败（授权已写入却报错）→ 拆分为两个 psql 调用
- 备注：deploy.sh 首轮"授权码为空"退出属设计行为（打印机器码流程）；printf 字面 \n（既有 nit）
