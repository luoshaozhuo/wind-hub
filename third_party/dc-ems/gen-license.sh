#!/usr/bin/env bash
# DCEMS 管理员授权码生成工具。与原 LiscenceUtil.genLisence 保持同一授权协议。
#
# 依赖：Linux Bash、OpenSSL、GNU date、mktemp；无需 Java/JAR/外部 PEM。
# 默认授权有效期：20 年；可指定 1～100 年（按每年 365 天计算）。
# 有效期从本次签发时间起算，不是从 DCEMS 首次启动时间起算。
#
# 例：先通过正式 DCEMS 的 LiscenceUtil.machine-code 获取机器码，
# 将其单行保存到 machine-code.txt，再执行：
#   ./gen-license.sh - < machine-code.txt       # 默认 20 年
#   ./gen-license.sh - 10 < machine-code.txt    # 指定 10 年
#
# 密钥说明：复用原 LiscenceUtil.java 的固定 RSA 1024 位密钥。
# 该密钥已嵌入脚本，持有脚本者可签发有效授权，因此仅适用于
# 已授权的管理员环境，不得将本脚本提供给终端客户。
# 建议将管理员工具与交付给客户的 DCEMS 运行包分离。
set -euo pipefail
umask 077

usage() {
    printf '用法：%s - [有效期年数] < machine-code.txt（默认 20 年）\n' "$0" >&2
    exit 2
}

[[ "$#" -ge 1 && "$#" -le 2 && "$1" == "-" ]] || usage
years="${2:-20}"
[[ "${years}" =~ ^[1-9][0-9]{0,2}$ ]] || usage
(( 10#${years} <= 100 )) || usage
command -v openssl >/dev/null 2>&1 || {
    printf '缺少依赖：openssl\n' >&2
    exit 1
}

# 将 Java PKCS#8 DER 密钥临时转换为 OpenSSL 可读取的 PEM。
# 原密钥始终是固定值；不允许现场生成一把新密钥替代，否则无法
# 解密原 DCEMS 机器码，生成的授权码也不能被现有服务端校验。
private_key_b64='MIICdwIBADANBgkqhkiG9w0BAQEFAASCAmEwggJdAgEAAoGBAK/3DxUEpIlxVKdlQ4eInmqZoD1oG+UTvPbYpuqJ8XXduzoqmSOIy8bP6sBLzYhlo9Qyb4LoDrr0ewJ4qXZTUd6agElMimnV6COGIdSUNNPXFlNY0W6CJjty8ikWHdl7JMWlUL1XAMvFVosgXlTUZIM/YeW60IU6JPz8FdmymXIlAgMBAAECgYA+OWhc71pbu/bKhxWdLOOQIKk4bcNHe3Zb9/r2fzcijfkyNXQXy7z7nfSOcX/J1t9bH0atjPAAjomdMxwB2q7dKTf9xCWjdJAFACMLcr/jmYin2YQrBxbLcUqDWVm1nG5rX/jk5lW0bElKfALhouz+ixJ7wvnr+6i8AnvHtV22oQJBAOaRZqZFheYAOB1qyXidVaHnaxS67zExoJSZRboBqpR0uBkhkK2wSXHfAvd5TbXy2xKGLj2WPmgqLsM70rojOykCQQDDX9LigCXITKU1IL1jPvahequTQdOH8kSvBmXO3s9WWCA2L2hopGuMagklIoQRFPj6kyemK0auZwUFUpXanBqdAkB8oFs7xJh7meK7A92itGh0+wGGUwS3Mnv51l86C2yIkg5whxQMzhzk0AZqfcbjckG34Y9c+rkA1Mwx+0QMGL8BAkEAvCzFHycyPNOlo6AfCUIRpcJTEwgpxxyPDszorfFoXc+PZuEOfQswExPmLwApl5JNpHqri57O+xd6fH/omaAU+QJBAOHQd5bCWavrCJ6/d2MaGE18OAgVTGQlW34THUsLvwN2c7aDCf3DsN185XmNw9SVZs/boEh1BfXjAvb1cpQg2tw='
tmp_dir="$(mktemp -d)"
trap 'rm -rf -- "${tmp_dir}"' EXIT
printf '%s' "${private_key_b64}" | openssl base64 -d -A > "${tmp_dir}/key.der"
unset private_key_b64
openssl pkey -inform DER -in "${tmp_dir}/key.der" -out "${tmp_dir}/key.pem" 2>/dev/null
rm -f -- "${tmp_dir}/key.der"

IFS= read -r machine_code || [[ -n "${machine_code:-}" ]] || usage
[[ "${machine_code}" =~ ^[A-Za-z0-9+/]+={0,2}$ ]] || usage

# Java Cipher.getInstance("RSA") 默认使用 RSA/ECB/PKCS1Padding。
# 原始机器码明文：GENTM|DC-EMS|BOARD。
# 授权码明文：GENTM|DC-EMS|BOARD|ENDTM。
src="$(printf '%s' "${machine_code}" |
    openssl base64 -d -A |
    openssl pkeyutl -decrypt -inkey "${tmp_dir}/key.pem" \
        -pkeyopt rsa_padding_mode:pkcs1)" || {
    printf '机器码无效或与当前 DCEMS 授权密钥不匹配\n' >&2
    exit 1
}
IFS='|' read -r issued product board extra <<< "${src}"
[[ "${issued}" =~ ^[0-9]+$ && "${product}" == "DC-EMS" &&
    -n "${board}" && -z "${extra:-}" ]] || {
    printf '机器码结构或产品标识无效\n' >&2
    exit 1
}

now="$(date +%s%3N)"
expires="$(( now + 31536000000 * 10#${years} ))"
openssl pkey -in "${tmp_dir}/key.pem" -pubout -out "${tmp_dir}/public.pem" 2>/dev/null
printf '%s|%s' "${src}" "${expires}" |
    openssl pkeyutl -encrypt -pubin -inkey "${tmp_dir}/public.pem" \
        -pkeyopt rsa_padding_mode:pkcs1 |
    openssl base64 -A
printf '\n'
