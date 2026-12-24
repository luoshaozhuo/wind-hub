# Shared OCI image for wind-hub business services and CLI.
# No service configuration, credentials or mutable runtime state is baked in.
FROM docker:cli AS docker-client

FROM python:3.12.16-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS python-base

FROM python-base AS locked-requirements

ENV PIP_NO_CACHE_DIR=0 \
    PIP_DEFAULT_TIMEOUT=300 \
    PIP_RETRIES=10

WORKDIR /opt/wind-hub
COPY pyproject.toml poetry.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install poetry==2.5.1 poetry-plugin-export==1.10.1
RUN poetry export --only main --extras all --format requirements.txt \
    --output /tmp/requirements.txt

FROM python-base AS contract-bindings

WORKDIR /opt/wind-hub
COPY scripts/generate_rpc.py ./scripts/generate_rpc.py
COPY src/contracts ./src/contracts
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install grpcio-tools==1.81.1 mypy-protobuf==5.1.0 \
    && python scripts/generate_rpc.py

FROM python-base

# INT provenance is verified against the live OCI image, never inferred from a tag.
ARG WIND_HUB_SOURCE_SHA=""
LABEL org.opencontainers.image.revision="${WIND_HUB_SOURCE_SHA}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=0 \
    PIP_DEFAULT_TIMEOUT=300 \
    PIP_RETRIES=10 \
    PYTHONPATH=/opt/wind-hub/src

WORKDIR /opt/wind-hub
COPY src ./src
COPY --from=contract-bindings /opt/wind-hub/src/contracts ./src/contracts
# Go-based Docker CLI and Compose plugin for the isolated CLI role.
COPY --from=docker-client /usr/local/bin/docker /usr/local/bin/docker
# docker:cli 将 compose 插件置于 libexec（旧 lib/cli-plugins 路径已被上游移除）。
COPY --from=docker-client /usr/local/libexec/docker/cli-plugins/docker-compose /usr/local/lib/docker/cli-plugins/docker-compose
COPY --from=locked-requirements /tmp/requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --require-hashes -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt \
    && mkdir -p /app/bootstrap /app/data/configuration /app/data/collector \
        /app/data/sink /app/data/storage /app/data/commander \
        /app/data/gateway /app/data/web /app/data/data-generator /app/data/energy-manager /var/lib/windhub/ee /opt/wind-hub/deploy \
    && chown -R 65532:65532 /app/data /var/lib/windhub/ee

USER 65532:65532
ENTRYPOINT ["python", "-m", "windhub_entrypoint"]
