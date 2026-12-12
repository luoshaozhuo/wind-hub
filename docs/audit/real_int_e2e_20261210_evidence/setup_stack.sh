#!/bin/bash
# INT isolated stack bring-up (run-scoped networks/projects; nothing production).
set -euo pipefail

RUN_SUFFIX="20261210-3c9f27a1b6e4"
RUN_DIR="/tmp/int_e2e_20261210"
REC_DIR="/tmp/windhub-int-recordings-${RUN_SUFFIX}"
REPO="/home/luosh/wind-hub"
IMG="windhub-int:0ca60ed44ed4"
IMG_ID=$(docker image inspect "$IMG" --format '{{.Id}}')

mkdir -p "$REC_DIR"
chmod 0777 "$REC_DIR"
cp "$REPO/deploy/compose.yaml" "$RUN_DIR/compose.yaml"
cp "$REPO/deploy/configuration.yaml" "$RUN_DIR/configuration.yaml"
cp "$RUN_DIR/config.sqlite3" "$RUN_DIR/windhub_configuration.sqlite3"

tok() { head -c24 /dev/urandom | xxd -p -c24; }
ADMIN_T=$(tok) CQ_T=$(tok) CC_T=$(tok) CCFIG_T=$(tok) SQ_T=$(tok) SC_T=$(tok) SCFIG_T=$(tok)
CMD_T=$(tok) GWCLI_T=$(tok) GENCLI_T=$(tok) ST_T=$(tok) EMQ_T=$(tok) EMC_T=$(tok) EMFIG_T=$(tok)
GWSINK_T=$(tok) GWCMD_T=$(tok) GWGEN_T=$(tok) CMDGW_T=$(tok) GENGW_T=$(tok) CMDEM_T=$(tok)
CLUSTER_ID=$(python3 -c "import base64,uuid;print(base64.urlsafe_b64encode(uuid.uuid4().bytes).decode().rstrip('='))")

cat > "$RUN_DIR/.env" <<EOF
WINDHUB_IMAGE=${IMG_ID}
WIND_HUB_CONFIGURATION_ADMIN_TOKEN=${ADMIN_T}
WIND_HUB_COLLECTOR_QUERY_TOKEN=${CQ_T}
WIND_HUB_COLLECTOR_CONTROL_TOKEN=${CC_T}
WIND_HUB_COLLECTOR_CONFIG_TOKEN=${CCFIG_T}
WIND_HUB_SINK_QUERY_TOKEN=${SQ_T}
WIND_HUB_SINK_CONTROL_TOKEN=${SC_T}
WIND_HUB_SINK_CONFIG_TOKEN=${SCFIG_T}
WIND_HUB_COMMANDER_CLI_TOKEN=${CMD_T}
WIND_HUB_GATEWAY_CLI_TOKEN=${GWCLI_T}
WIND_HUB_GENERATOR_CLI_TOKEN=${GENCLI_T}
WIND_HUB_STORAGE_CLI_TOKEN=${ST_T}
WIND_HUB_ENERGY_MANAGER_QUERY_TOKEN=${EMQ_T}
WIND_HUB_ENERGY_MANAGER_CONTROL_TOKEN=${EMC_T}
WIND_HUB_ENERGY_MANAGER_CONFIG_TOKEN=${EMFIG_T}
WIND_HUB_GATEWAY_SINK_TOKEN=${GWSINK_T}
WIND_HUB_GATEWAY_COMMANDER_TOKEN=${GWCMD_T}
WIND_HUB_GATEWAY_GENERATOR_TOKEN=${GWGEN_T}
WIND_HUB_COMMANDER_GATEWAY_TOKEN=${CMDGW_T}
WIND_HUB_GENERATOR_GATEWAY_TOKEN=${GWGEN_T}
WIND_HUB_COMMANDER_ENERGY_MANAGER_TOKEN=${CMDEM_T}
G2_DEVICE_IP=192.168.40.10
G1_PLANT_IP=192.168.50.10
KAFKA_CLUSTER_ID=${CLUSTER_ID}
NATS_IMAGE=nats:2.10
KAFKA_IMAGE=apache/kafka:3.9.1
REDIS_IMAGE=redis:7-alpine
TDENGINE_IMAGE=tdengine/tdengine:3.3.6.13
TDENGINE_PASSWORD=taosdata
WIND_HUB_STORAGE_CURSOR_SECRET=$(tok)
WIND_HUB_TDENGINE_USER=root
EOF

# test-side token aliases (same values as their real service roles)
cat > "$RUN_DIR/test_env.sh" <<EOF
export WIND_HUB_INT_CONFIGURATION_TOKEN=${ADMIN_T}
export WIND_HUB_INT_GENERATOR_TOKEN=${GENCLI_T}
export WIND_HUB_INT_GENERATOR_INJECT_TOKEN=${GWGEN_T}
export WIND_HUB_INT_STORAGE_TOKEN=${ST_T}
export WIND_HUB_INT_NATS_URL=nats://127.0.0.1:14222
export WIND_HUB_INT_REDIS_URL=redis://127.0.0.1:16379/0
export WIND_HUB_INT_TDENGINE_URL=http://127.0.0.1:16041
export WIND_HUB_INT_TDENGINE_BASIC=\$(printf 'root:taosdata' | base64)
export WIND_HUB_INT_EVIDENCE_DIR=/tmp/windhub-int-evidence-${RUN_SUFFIX}
EOF

cat > "$RUN_DIR/override.yaml" <<EOF
services:
  configuration:
    ports: ["127.0.0.1:50051:50051"]
  collector-realtime:
    networks: [windhub, device_field]
    ports: ["127.0.0.1:53051:53051"]
    entrypoint: ["python", "-m", "collector.main"]
    command: ["--service-id", "collector-realtime", "--configuration-endpoint", "configuration:50051"]
  collector-reliable:
    networks: [windhub, device_field]
    ports: ["127.0.0.1:50054:50054"]
    entrypoint: ["python", "-m", "collector.main"]
    command: ["--service-id", "collector-reliable", "--configuration-endpoint", "configuration:50051"]
  sink:
    ports: ["127.0.0.1:50053:50053"]
  storage:
    ports: ["127.0.0.1:51110:51110"]
  data-generator:
    ports: ["127.0.0.1:53061:53061"]
    volumes:
      - generator-data:/app/data/data-generator
      - ${REC_DIR}:/app/data/data-generator/recordings
  gateway-g2:
    ports: ["127.0.0.1:53073:53073"]
  gateway-g1:
    ports: ["127.0.0.1:50073:50073"]
  commander:
    ports: ["127.0.0.1:53052:53052"]
  nats:
    ports: ["127.0.0.1:14222:4222"]
  kafka:
    ports: ["127.0.0.1:19092:9092"]
  redis:
    ports: ["127.0.0.1:16379:6379"]
  tdengine:
    ports: ["127.0.0.1:16030:6030", "127.0.0.1:16041:6041"]
networks:
  windhub:
    name: windhub-${RUN_SUFFIX}
  device_field:
    name: device_field-${RUN_SUFFIX}
  plant_control:
    name: plant_control-${RUN_SUFFIX}
volumes:
  generator-data:
    name: generator-data-${RUN_SUFFIX}
EOF

# run-scoped networks
for spec in "windhub-${RUN_SUFFIX}:172.31.240.0/24" "device_field-${RUN_SUFFIX}:192.168.40.0/24" "plant_control-${RUN_SUFFIX}:192.168.50.0/24"; do
  name="${spec%%:*}"; subnet="${spec##*:}"
  docker network create --driver bridge --subnet "$subnet" "$name" >/dev/null 2>&1 || true
done

cd "$RUN_DIR"
COMPOSE="docker compose -f compose.yaml -f override.yaml --env-file .env"

$COMPOSE -p "windhub-int-config-${RUN_SUFFIX}" --profile configuration up -d configuration
$COMPOSE -p "windhub-int-infra-${RUN_SUFFIX}" --profile infrastructure up -d nats kafka redis tdengine
sleep 5
$COMPOSE -p "windhub-int-business-${RUN_SUFFIX}" up -d data-generator gateway-g2 gateway-g1 collector-realtime collector-reliable sink storage commander energy-manager

echo "STACK_UP"
docker ps --format '{{.Names}}\t{{.Status}}' | grep "${RUN_SUFFIX}" | sort

# pre-create Kafka topic and NATS JetStream streams (auto-create disabled)
sleep 8
docker exec "windhub-int-infra-${RUN_SUFFIX}-kafka-1" /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic windhub-history --partitions 3 --replication-factor 1 >/dev/null 2>&1 || true
python3 - <<'PY'
import asyncio, nats
async def main():
    nc = await nats.connect(servers=["nats://127.0.0.1:14222"])
    js = nc.jetstream()
    specs = (("WH_HISTORY", ["wh.hist.batch.>"], 86400), ("WH_DLQ", ["wh.dlq"], 2592000))
    for name, subjects, max_age in specs:
        try:
            await js.add_stream(name=name, subjects=subjects, storage="file",
                                retention="limits", discard="new", max_bytes=1073741824, max_age=max_age)
            print("STREAM", name, "created")
        except Exception as exc:
            print("STREAM", name, type(exc).__name__)
    await nc.close()
asyncio.run(main())
PY
