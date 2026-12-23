# ArguMind API. One process by design: debate jobs run in-process threads.
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    EMBEDDING_CACHE_DIR=/opt/models/fastembed \
    EMBEDDING_THREADS=1 \
    HF_HUB_DISABLE_TELEMETRY=1 \
    PORT=8000

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Bake the embedding model into the image: free hosts have no persistent
# disk, so otherwise every cold start would download ~70 MB.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir='/opt/models/fastembed')"

RUN useradd --create-home --uid 10001 argumind \
    && chown -R argumind /opt/models

COPY --chown=argumind . .

USER argumind

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health/live' % os.environ.get('PORT', '8000'), timeout=4)"

# Migrations run at start: Render's pre-deploy command is paid-only.
# --proxy-headers: the platform's proxy terminates TLS.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
