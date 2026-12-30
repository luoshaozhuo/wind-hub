# 对照证据

原件仅作历史对照，归档内容按二进制原样保留。脚本中的密码取自环境，工业报文地址仅来自内部仿真网络。未带出实例凭据、授权、数据库和镜像。分卷按三位数字升序拼接。进入本目录后执行下列命令。

```sh
t=$(mktemp -d)
cat AR450.tar.gz.part??? >"$t/AR450.tar.gz"
(cd "$t" && sha256sum -c -) <whole.sha256
tar xzf "$t/AR450.tar.gz" -C "$t"
(cd "$t/evidence" && bash verify.sh)
```

本轮独立统计见上层 matrix/AR450。旧补丁只作历史校验，未用于新场。
