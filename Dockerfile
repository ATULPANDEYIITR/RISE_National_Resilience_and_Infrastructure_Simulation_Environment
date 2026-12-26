FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    RISE_OUTPUT_DIR=/data

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && groupadd --system --gid 10001 rise \
    && useradd --system --uid 10001 --gid rise --home-dir /nonexistent \
       --shell /usr/sbin/nologin rise \
    && mkdir -p /data \
    && chown 10001:10001 /data

COPY --chown=10001:10001 app.py main.py rise_simulator.py scenario.schema.json alembic.ini ./
COPY --chown=10001:10001 rise_api/ ./rise_api/
COPY --chown=10001:10001 migrations/ ./migrations/
COPY --chown=10001:10001 examples/ ./examples/
COPY --chown=10001:10001 web/ ./web/

USER 10001:10001

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=12s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=2)"]

ENTRYPOINT ["python"]
CMD ["-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--limit-concurrency", "32", "--timeout-keep-alive", "5"]
