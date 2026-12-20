# 构建参数必须指向同一源码版本的业务镜像。
ARG WINDHUB_IMAGE
FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY src/web_admin/package.json src/web_admin/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --prefer-offline
COPY src/web_admin/ ./
RUN npm run build && rm -f dist/mockServiceWorker.js

FROM ${WINDHUB_IMAGE}
USER root
# 允许构建器以 BuildKit secret 提供受信软件源，配置不写入镜像层。
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=secret,id=pip_conf,target=/etc/pip.conf \
    python -m pip install --timeout 90 --retries 5 numpy==2.3.5 scipy==1.17.0 scikit-learn==1.8.0 \
    statsmodels==0.14.6 rainflow==3.2.0 polars==1.35.2 pyarrow==22.0.0 XlsxWriter==3.2.9 \
    && python -m pip check \
    && mkdir -p /app/data/web/work /app/data/web/audit /app/data/web/business \
        /app/data/web/artifact /app/data/web/backup /app/data/web/staging \
    && chown -R 65532:65532 /app/data/web
COPY --from=ui /ui/dist/ /opt/wind-hub/static/
USER 65532:65532
CMD ["serve","web-server","--config","/run/windhub/web.json"]
