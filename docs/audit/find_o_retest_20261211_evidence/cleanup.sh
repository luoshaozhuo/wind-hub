#!/bin/bash
# FIND-O round cleanup: tear down run 20261211-fo01 isolated stack (containers, networks, volumes).
set -x
cd /tmp/int_e2e_20261210 || exit 1
RUN_SUFFIX="20261211-fo01"
COMPOSE="docker compose -f compose.yaml -f override.yaml --env-file .env"
$COMPOSE -p "windhub-int-config-${RUN_SUFFIX}" --profile configuration down -v --remove-orphans
$COMPOSE -p "windhub-int-infra-${RUN_SUFFIX}" --profile infrastructure down -v --remove-orphans
$COMPOSE -p "windhub-int-business-${RUN_SUFFIX}" down -v --remove-orphans
docker network ls --format '{{.Name}}' | grep -F "${RUN_SUFFIX}" | xargs -r docker network rm 2>&1 | tail -5
echo "=== remaining run-scoped containers ==="
docker ps -a --format '{{.Names}}' | grep -F "${RUN_SUFFIX}" || echo NONE
echo "=== remaining run-scoped networks ==="
docker network ls --format '{{.Name}}' | grep -F "${RUN_SUFFIX}" || echo NONE
echo "=== remaining run-scoped volumes ==="
docker volume ls --format '{{.Name}}' | grep -F "${RUN_SUFFIX}" || echo NONE
echo CLEANUP_DONE
