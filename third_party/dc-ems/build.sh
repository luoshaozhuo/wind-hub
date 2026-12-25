#!/usr/bin/env bash
# 本地仿真构建。保留厂商 MANIFEST.sha256，产物单独校验。
set -euo pipefail
cd -- "$(dirname -- "$0")"
version=$(awk -F= '$1=="release_version"{print $2}' VERSION)
[[ $version =~ ^[[:alnum:]][[:alnum:]._-]*$ ]]
server="dc-ems-server:$version"
database=dc-ems-timescaledb:2.7.0-pg14
java_base=eclipse-temurin@sha256:39e88709ef8f55a5d0f5440644a8b202df71495da7a8276945cde80a19969e74
db_base=timescale/timescaledb@sha256:16adc61266db08d659ff38d7a052f0c9f756a4669a71cd6840b04b1038098976

if [[ -e images || -L images ]]; then
    [[ -d images && ! -L images && -f images/LOCAL.sha256 ]] || {
        echo '已有非本地构建的 images 目录，停止以免覆盖。' >&2
        exit 1
    }
    (cd images && sha256sum -c LOCAL.sha256)
fi
for base in "$java_base" "$db_base"; do
    docker image inspect "$base" >/dev/null 2>&1 || docker pull "$base"
done
work=$(mktemp -d .build.XXXXXXXX)
trap 'rm -r -- "$work"' EXIT
mkdir -p "$work/context/app/server" "$work/output"
# 只复制清单中的应用文件，禁止将授权工具、配置或临时文件送入构建上下文。
awk '$2 ~ /^\.\/app\/web\// || $2=="./app/server/dc-ems.jar"' MANIFEST.sha256 > "$work/files"
while read -r hash path; do
    [[ -f $path && ! -L $path ]]
    cp --parents -- "$path" "$work/context/"
done < "$work/files"
(cd "$work/context" && sha256sum --quiet -c ../files)
docker tag "$java_base" dc-ems-local-java:8-39e88709ef8f
docker build --build-arg "VERSION=$version" \
    -t "$server-local" -f - "$work/context" <<'DOCKERFILE'
FROM dc-ems-local-java:8-39e88709ef8f
ARG VERSION
LABEL org.opencontainers.image.version=$VERSION windhub.dc-ems.build="local"
RUN sed -i 's|http://|https://|g' /etc/apt/sources.list && \
    apt-get update -o APT::Update::Error-Mode=any && \
    apt-get install -y --no-install-recommends dmidecode && \
    rm -r /var/lib/apt/lists/*
WORKDIR /opt/dc-ems
RUN mkdir -p /config ssl files logs cache models && ln -s /config/db.property db.property
COPY app/server/dc-ems.jar ./
COPY app/web/ ./html/
ENTRYPOINT ["/opt/java/openjdk/bin/java","-jar","dc-ems.jar"]
DOCKERFILE
docker run --rm --network none --entrypoint sh "$server-local" -ec '
    java -version
    keytool -help >/dev/null 2>&1
    dmidecode --version
    test -s dc-ems.jar && test -s html/index.html && test -L db.property || exit 1
'
for pair in "$server-local=$server" "$db_base=$database"; do
    src=${pair%=*}
    dest=${pair#*=}
    if old=$(docker image inspect -f '{{.Id}}' "$dest" 2>/dev/null); then
        if [[ $old != "$(docker image inspect -f '{{.Id}}' "$src")" ]]; then
            [[ $dest == "$server" && $(docker image inspect -f '{{index .Config.Labels "windhub.dc-ems.build"}}' "$dest") == local ]] || {
                echo "已有不同镜像 $dest，停止以免覆盖。" >&2
                exit 1
            }
        fi
    fi
    docker tag "$src" "$dest"
done
docker save -o "$work/output/dc-ems-server.tar" "$server"
docker save -o "$work/output/timescaledb.tar" "$database"
(cd "$work/output" && sha256sum dc-ems-server.tar timescaledb.tar > LOCAL.sha256)
mkdir -p images
mv "$work/output/"* images/
(cd images && sha256sum -c LOCAL.sha256)
