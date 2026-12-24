FROM windhub-int:051c0c5fa7f9
COPY src /candidate/src
ENV PYTHONPATH=/candidate/src
WORKDIR /candidate
USER root
RUN mkdir -p /app/data/gateway /var/lib/windhub/ee /app/data/web && chown 65532:65532 /app/data/gateway /var/lib/windhub/ee /app/data/web
USER 65532:65532
WORKDIR /opt/wind-hub
