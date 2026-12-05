#!/usr/bin/env bash
# 现场部署入口：只使用 Bash，不能 source .env 或调用外部解释器。
set -e
set -o pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
readonly ROOT
source "${ROOT}/lib.sh"
INSTALL_ROOT="${DC_EMS_INSTALL_ROOT:-/opt/dc-ems}"
readonly INSTALL_ROOT
SYSTEMD_UNIT="${DC_EMS_SYSTEMD_UNIT:-/etc/systemd/system/dc-ems.service}"
readonly SYSTEMD_UNIT

require() {
    command -v "$1" >/dev/null 2>&1 || fail "缺少 ${1}，请先安装对应运行环境"
}

ensure_env_file() {
    local path="${ROOT}/.env"
    if [[ ! -f "${path}" ]]; then
        cp -- "${ROOT}/config/env.template" "${path}"
        chmod 600 "${path}"
        fail '已生成 .env，请填写现场配置后重新执行 ./deploy.sh --mode ...'
    fi
}

run_app_keytool() {
    "${DOCKER}" run --rm \
        --user "$(id -u):$(id -g)" \
        --entrypoint /opt/java/openjdk/bin/keytool \
        -v "${ROOT}/config/ssl:/ssl" \
        "${SERVER_IMAGE}" \
        "$@"
}

write_db_property() {
    local mode="$1"
    local host port con expected path current
    path="${ROOT}/config/db.property"
    if [[ "${mode}" == "containerized" ]]; then
        host='dc-ems-db'; port='5432'
    else
        host="${DB_HOST}"; port="${DB_PORT}"
    fi
    con="jdbc:postgresql://${host}:${port}/${DB_NAME}?currentSchema=public&timezone=Asia/Shanghai"
    expected="$(printf 'con=%s\nuser=%s\npasswd=%s\ndriver=org.postgresql.Driver\n' \
        "${con}" "${DB_USER}" "${DB_PASSWORD}")"
    if [[ -f "${path}" ]]; then
        # DbService rewrites db.property with Java-Properties comment headers,
        # escaped separators and reordered keys; compare semantic key=value
        # pairs instead of raw bytes.
        local key value actual line_ok=1
        for key in con user passwd driver; do
            case "${key}" in
                con) value="${con}" ;;
                user) value="${DB_USER}" ;;
                passwd) value="${DB_PASSWORD}" ;;
                driver) value='org.postgresql.Driver' ;;
            esac
            actual="$(tr -d '\r' < "${path}" | sed -n "s|^${key}=||p" | tail -1 | sed 's/\\\(.\)/\1/g')"
            [[ "${actual}" == "${value}" ]] || line_ok=0
        done
        [[ "${line_ok}" == "1" ]] || fail '已有 config/db.property 与当前 .env/部署模式不一致，拒绝静默覆盖'
    else
        printf '%s' "${expected}" > "${path}"
        chmod 600 "${path}"
    fi
}

ensure_jks() {
    local mode="$1"
    local ssl_dir="${ROOT}/config/ssl"
    local cert="${ssl_dir}/dc-ems.jks"
    mkdir -p "${ssl_dir}"
    chmod 700 "${ssl_dir}"

    if [[ -f "${cert}" ]]; then
        if [[ "${mode}" == "host-based" ]]; then
            require keytool
            keytool -list -storetype JKS -keystore "${cert}" -storepass "1*@3789HZ-dcems" >/dev/null 2>&1 || fail '已存在 dc-ems.jks 但无法按当前契约读取'
        else
            "${DOCKER}" image inspect "${SERVER_IMAGE}" >/dev/null 2>&1 || fail '容器化部署所需服务端镜像未加载'
            run_app_keytool -list -storetype JKS -keystore /ssl/dc-ems.jks -storepass '1*@3789HZ-dcems' >/dev/null 2>&1 || fail '已存在 dc-ems.jks 但无法按当前契约读取'
        fi
        chmod 600 "${cert}"
        return 0
    fi

    if [[ "${mode}" == "host-based" ]]; then
        require keytool
        keytool -genkeypair -alias dc-ems -keyalg RSA -keysize 2048 -storetype JKS -keystore "${cert}" -storepass '1*@3789HZ-dcems' -keypass '1*@3789HZ-dcems' -dname 'CN=DC-EMS' -ext "SAN=${JKS_SAN}" -validity 365 -noprompt >/dev/null 2>&1
    else
        "${DOCKER}" image inspect "${SERVER_IMAGE}" >/dev/null 2>&1 || fail '容器化部署所需服务端镜像未加载'
        run_app_keytool -genkeypair -alias dc-ems -keyalg RSA -keysize 2048 -storetype JKS -keystore /ssl/dc-ems.jks -storepass '1*@3789HZ-dcems' -keypass '1*@3789HZ-dcems' -dname 'CN=DC-EMS' -ext "SAN=${JKS_SAN}" -validity 365 -noprompt >/dev/null 2>&1
    fi
    chmod 600 "${cert}"
}

get_machine_code() {
    # 在服务器容器内运行 dmidecode 获取主板 ID，然后通过 Java 生成机器码。
    # 输出：RSA 加密后的机器码字符串，供管理员生成授权码。
    "${DOCKER}" run --rm \
        --entrypoint /opt/java/openjdk/bin/java \
        "${SERVER_IMAGE}" \
        -cp dc-ems.jar cn.hedpy.scada.license.LiscenceUtil machine-code DC-EMS
}

ensure_license() {
    # DCEMS reads the license from ems_config.var_path='license'.
    # Wait for its own first-start initialization rather than creating a
    # shadow schema from the deployment script.
    local license_in_db="" ready=0
    local attempts
    for ((attempts = 0; attempts < 60; attempts++)); do
        if license_in_db="$("${DOCKER}" exec -i dc-ems-dc-ems-db-1 \
            psql -v ON_ERROR_STOP=1 -U "${DB_USER}" -d "${DB_NAME}" -t -A -c \
            "SELECT COALESCE(val, '') FROM ems_config WHERE var_path = 'license';" 2>/dev/null)"; then
            ready=1
            break
        fi
        sleep 2
    done
    [[ "${ready}" -eq 1 ]] || fail 'DCEMS 未完成 ems_config 初始化，不能安装授权'
    license_in_db="$(trim "${license_in_db}")"

    if [[ -n "${license_in_db}" ]]; then
        printf '检测到已有授权码，跳过授权流程。\\n'
        return 0
    fi

    if [[ -n "${LICENSE_CODE:-}" ]]; then
        # Base64-only prevents SQL quoting and command substitution hazards.
        # Keep the actual license out of command-line arguments and logs.
        [[ "${LICENSE_CODE}" =~ ^[A-Za-z0-9+/]+={0,2}$ ]] \
            || fail 'LICENSE_CODE 格式无效'
        local affected
        "${DOCKER}" exec -i dc-ems-dc-ems-db-1 \
            psql -v ON_ERROR_STOP=1 -U "${DB_USER}" -d "${DB_NAME}" -t -A 2>/dev/null <<SQL >/dev/null
UPDATE ems_config SET val = '${LICENSE_CODE}' WHERE var_path = 'license';
SQL
        affected="$("${DOCKER}" exec -i dc-ems-dc-ems-db-1 \
            psql -v ON_ERROR_STOP=1 -U "${DB_USER}" -d "${DB_NAME}" -t -A 2>/dev/null <<SQL
SELECT COUNT(*) FROM ems_config WHERE var_path = 'license' AND val <> '';
SQL
)" || fail '授权写入失败'
        [[ "$(printf '%s\\n' "${affected}" | tr -d '[:space:]')" == "1" ]] \
            || fail '授权记录不存在或存在多条，拒绝报告安装成功'
        "${DOCKER}" restart dc-ems-dc-ems-server-1 >/dev/null || fail "授权写入成功但 DCEMS 重启失败"
        printf '授权码已写入并重启服务；必须继续验证业务 API 与授权状态。\\n'
        return 0
    fi

    local machine_code
    machine_code="$(get_machine_code)" || fail '无法获取机器码，请确认运行时机器身份可用'
    fail "未提供授权码。请将以下机器码发送给管理员，随后在 .env 中设置 LICENSE_CODE：
------机器码------
${machine_code}
------------------"
}

validate_release() {
    [[ -f "${ROOT}/MANIFEST.sha256" ]] || fail '缺少 MANIFEST.sha256，无法执行安全部署'
    (cd "${ROOT}" && sha256sum -c MANIFEST.sha256 >/dev/null) || fail 'MANIFEST.sha256 校验失败，发布包不完整'
}

load_images() {
    detect_container_runtime
    "${DOCKER}" load -i "${ROOT}/images/dc-ems-server.tar" >/dev/null
    "${DOCKER}" load -i "${ROOT}/images/timescaledb.tar" >/dev/null
    # 按 image ID 导出的镜像加载后无标签；找到悬空镜像并打标签
    if ! "${DOCKER}" image inspect "dc-ems-timescaledb:2.7.0-pg14" >/dev/null 2>&1; then
        local dangling_id
        dangling_id="$("${DOCKER}" images --format '{{.ID}}' --filter 'dangling=true' 2>/dev/null | head -1)"
        if [[ -n "${dangling_id}" ]]; then
            "${DOCKER}" tag "${dangling_id}" "dc-ems-timescaledb:2.7.0-pg14"
        fi
    fi
    "${DOCKER}" image inspect "${SERVER_IMAGE}" >/dev/null 2>&1 || fail 'dc-ems-server 镜像未成功导入'
    "${DOCKER}" image inspect "dc-ems-timescaledb:2.7.0-pg14" >/dev/null 2>&1 || fail 'TimescaleDB 镜像未成功导入'
}

write_sys_config() {
    # 将正式运行参数写入 sys_config，server 重启后生效。
    local db_container="${1:-dc-ems-dc-ems-db-1}"
    local max_wait=60 start_time elapsed

    # 等待 sys_config 表就绪（server 启动时异步创建）
    start_time="$(date +%s)"
    while true; do
        if "${DOCKER}" exec -i "${db_container}" psql -U "${DB_USER}" -d "${DB_NAME}" -c 'SELECT 1 FROM sys_config LIMIT 1' >/dev/null 2>&1; then
            break
        fi
        elapsed="$(($(date +%s) - start_time))"
        if [[ "${elapsed}" -ge "${max_wait}" ]]; then
            printf '  ⚠ sys_config 表在 %d 秒内未就绪，跳过运行参数写入\n' "${max_wait}" >&2
            return 0
        fi
        sleep 2
    done

    # HTTPS 监听端口（覆盖 data.json 默认 443）
    printf '写入服务端口配置：web.listenPort=%s\n' "${SERVER_PORT}"
    "${DOCKER}" exec -i "${db_container}" psql -U "${DB_USER}" -d "${DB_NAME}" 2>&1 <<SQL
UPDATE sys_config SET item_value = '${SERVER_PORT}' WHERE group_name = 'web' AND item_name = 'listenPort';
SQL

    # RMI 端口
    printf '写入 RMI 端口配置：rmi.port=%s\n' "${RMI_PORT}"
    "${DOCKER}" exec -i "${db_container}" psql -U "${DB_USER}" -d "${DB_NAME}" 2>&1 <<SQL
INSERT INTO sys_config (group_name, item_name, item_value, descr)
SELECT 'rmi', 'port', '${RMI_PORT}', 'RMI 主备通信端口'
WHERE NOT EXISTS (
    SELECT 1 FROM sys_config WHERE group_name = 'rmi' AND item_name = 'port'
);
SQL

    # 节点角色
    printf '写入节点角色：nodeRole=%s\n' "${NODE_ROLE}"
    "${DOCKER}" exec -i "${db_container}" psql -U "${DB_USER}" -d "${DB_NAME}" 2>&1 <<SQL
INSERT INTO sys_config (group_name, item_name, item_value, descr)
SELECT 'app', 'nodeRole', '${NODE_ROLE}', '节点角色 primary/standby'
WHERE NOT EXISTS (
    SELECT 1 FROM sys_config WHERE group_name = 'app' AND item_name = 'nodeRole'
);
SQL

    if [[ -n "${PEER_HOST:-}" ]]; then
        printf '写入主备配置：rmi_listenHost=%s\n' "${PEER_HOST}"
        "${DOCKER}" exec -i "${db_container}" psql -U "${DB_USER}" -d "${DB_NAME}" 2>&1 <<SQL
INSERT INTO sys_config (group_name, item_name, item_value, descr)
SELECT 'rmi', 'listenHost', '${PEER_HOST}', '主备 RMI 主机 IP'
WHERE NOT EXISTS (
    SELECT 1 FROM sys_config WHERE group_name = 'rmi' AND item_name = 'listenHost'
);
SQL
    fi

    # 重启 server 使其读取新的 sys_config（端口/主备/Redis 变更需重启生效）
    "${DOCKER}" restart dc-ems-dc-ems-server-1 >/dev/null 2>&1 || true
}

container_deploy() {
    require_compose
    require sha256sum
    ensure_env_file
    parse_env
    [[ -n "${DB_PASSWORD:-}" ]] || fail "必须通过 .env 设置独立数据库密码"
    prepare_compose_env

    # 已部署：跳过镜像加载、证书生成、容器启动，仅处理授权码更新
    if [[ -f "${ROOT}/.deploy-mode" ]]; then
        local current
        current="$(awk -F= '/^mode=/{print $2; exit}' "${ROOT}/.deploy-mode")"
        [[ "${current}" == "containerized" ]] || fail '已按宿主机模式部署，不可切换为容器化模式'
        "${DOCKER}" image inspect "${SERVER_IMAGE}" >/dev/null 2>&1 || fail '已部署但镜像缺失，请检查'
        run_compose --project-name dc-ems --project-directory "${ROOT}" --env-file /dev/null -f "${ROOT}/runtime/containerized/compose.yaml" ps --status running | grep -q 'dc-ems-db' || fail '已有 .deploy-mode 但容器未运行，请先执行 ./start.sh'
        ensure_license
        printf '授权码检查完成。\n'
        return 0
    fi

    validate_release
    load_images
    write_db_property containerized
    ensure_jks containerized
    run_compose --project-name dc-ems --project-directory "${ROOT}" --env-file /dev/null -f "${ROOT}/runtime/containerized/compose.yaml" config >/dev/null
    run_compose --project-name dc-ems --project-directory "${ROOT}" --env-file /dev/null -f "${ROOT}/runtime/containerized/compose.yaml" up -d --no-build --pull never >/dev/null
    _health_check 'dc-ems-db' 60 || fail '容器化部署后未发现 dc-ems-db'
    _health_check 'dc-ems-server' 120 || fail '容器化部署后未发现 dc-ems-server'
    write_sys_config
    ensure_license
    printf 'mode=containerized\n' > "${ROOT}/.deploy-mode"
}

_health_check() {
    local name="$1" max_wait="${2:-60}" elapsed
    local compose_args=(
        --project-name dc-ems
        --project-directory "${ROOT}"
        --env-file /dev/null
        -f "${ROOT}/runtime/containerized/compose.yaml"
    )
    local start_time
    start_time="$(date +%s)"
    while true; do
        if run_compose "${compose_args[@]}" ps --status running 2>/dev/null | grep -q "${name}"; then
            printf '  ✓ %s 已运行\n' "${name}"
            return 0
        fi
        elapsed="$(($(date +%s) - start_time))"
        if [[ "${elapsed}" -ge "${max_wait}" ]]; then
            printf '  ✗ %s 在 %d 秒内未进入 running 状态，容器日志：\n' "${name}" "${max_wait}" >&2
            local cid
            cid="$("${DOCKER}" ps -a --filter "name=${name}" --format '{{.ID}}' 2>/dev/null | head -1)"
            if [[ -n "${cid}" ]]; then
                "${DOCKER}" logs --tail 80 "${cid}" 2>&1 || true
            fi
            return 1
        fi
        sleep 2
    done
}

host_deploy() {
    [[ "${EUID}" -eq 0 ]] || fail '宿主机部署需要 root，请使用 sudo'
    require java
    require keytool
    require psql
    require systemctl
    require sha256sum
    require useradd
    require id
    require chown
    validate_release
    ensure_env_file
    parse_env
    [[ -n "${DB_PASSWORD:-}" ]] || fail "必须通过 .env 设置独立数据库密码"
    write_db_property host-based
    ensure_jks host-based
    local java_bin unit_content
    java_bin="$(command -v java)"
    if ! id -u dc-ems >/dev/null 2>&1; then
        useradd --system --user-group --home-dir "${INSTALL_ROOT}" --no-create-home --shell /usr/sbin/nologin dc-ems
    fi
    install -d -m 0755 "${INSTALL_ROOT}"
    install -d -m 0755 "${INSTALL_ROOT}/html"
    install -d -m 0755 "${INSTALL_ROOT}/files" "${INSTALL_ROOT}/logs" "${INSTALL_ROOT}/cache" "${INSTALL_ROOT}/models"
    cp -- "${ROOT}/app/server/dc-ems.jar" "${INSTALL_ROOT}/dc-ems.jar"
    cp -R -- "${ROOT}/app/web/." "${INSTALL_ROOT}/html/"
    cp -- "${ROOT}/app/server/data.json" "${INSTALL_ROOT}/data.json"
    cp -- "${ROOT}/config/log4j.properties" "${INSTALL_ROOT}/log4j.properties"
    cp -- "${ROOT}/config/db.property" "${INSTALL_ROOT}/db.property"
    install -d -m 0700 "${INSTALL_ROOT}/ssl"
    cp -- "${ROOT}/config/ssl/dc-ems.jks" "${INSTALL_ROOT}/ssl/dc-ems.jks"
    chown -R dc-ems:dc-ems "${INSTALL_ROOT}"
    chmod 600 "${INSTALL_ROOT}/db.property" "${INSTALL_ROOT}/ssl/dc-ems.jks"
    unit_content="$(sed -e "s|^WorkingDirectory=.*$|WorkingDirectory=${INSTALL_ROOT}|" \
        -e "s|^ExecStart=/usr/bin/java -jar dc-ems.jar$|ExecStart=${java_bin} -jar dc-ems.jar|" \
        "${ROOT}/runtime/host-based/dc-ems.service")"
    printf '%s\n' "${unit_content}" > "${SYSTEMD_UNIT}"
    systemctl daemon-reload
    systemctl enable dc-ems >/dev/null
    systemctl restart dc-ems >/dev/null
    systemctl is-active --quiet dc-ems || fail 'dc-ems 服务启动失败'
    printf 'mode=host-based\n' > "${ROOT}/.deploy-mode"
}

usage() {
    printf '用法：./deploy.sh -c|-h\n' >&2
    printf '      ./deploy.sh containerized|host-based\n' >&2
    printf '      ./deploy.sh --mode containerized|host-based  (兼容旧写法)\n' >&2
    exit 1
}

main() {
    local mode=""
    while [[ "$#" -gt 0 ]]; do
        case "$1" in
            -c)
                [[ -z "${mode}" ]] || usage
                mode="containerized"
                shift
                ;;
            -h)
                [[ -z "${mode}" ]] || usage
                mode="host-based"
                shift
                ;;
            --mode|-m)
                [[ "$#" -ge 2 ]] || usage
                [[ -z "${mode}" ]] || usage
                mode="$2"
                shift 2
                ;;
            containerized|host-based)
                [[ -z "${mode}" ]] || usage
                mode="$1"
                shift
                ;;
            *)
                usage
                ;;
        esac
    done
    [[ -n "${mode}" ]] || usage
    case "${mode}" in
        containerized|host-based)
            ;;
        *)
            usage
            ;;
    esac

    if [[ "${mode}" == "containerized" ]]; then
        container_deploy
    else
        host_deploy
    fi
}

main "$@"