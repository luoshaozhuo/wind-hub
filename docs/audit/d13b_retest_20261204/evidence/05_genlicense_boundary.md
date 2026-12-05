# 第5章 DCEMS 授权复测 (gen-license.sh 内嵌固定密钥版)
- 15/15 功能项 PASS（default 20y/显式 5/1/100y/中文用法示例/无 Java 调用/无外部 PEM/非法拒绝×4/无密钥泄漏 stdout+stderr/checkLisence 结构等价）
- 交付边界：wind-hub 镜像 find 无 gen-license；MANIFEST.sha256 不绑定它（发布包清单排除）；README 明文"不得提供给终端客户、不得放入运行镜像或客户发布包"
- P2 观察：脚本与发布包同目录（third_party/dc-ems/）携带，建议物理分离到管理员专属目录
- 内嵌私钥未输出（验证脚本仅存 /tmp 且测试报告只记 SHA 前缀）
