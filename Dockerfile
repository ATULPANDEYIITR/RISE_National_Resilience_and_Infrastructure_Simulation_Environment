FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RISE_OUTPUT_DIR=/data

WORKDIR /app

COPY --chown=10001:10001 rise_simulator.py main.py scenario.schema.json ./
COPY --chown=10001:10001 examples/ ./examples/

RUN groupadd --system --gid 10001 rise \
    && useradd --system --uid 10001 --gid rise --home-dir /nonexistent \
       --shell /usr/sbin/nologin rise \
    && mkdir -p /data \
    && chown 10001:10001 /data

USER 10001:10001

ENTRYPOINT ["python", "/app/main.py"]
