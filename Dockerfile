FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=2 \
    MKL_NUM_THREADS=2 \
    TOKENIZERS_PARALLELISM=false \
    HF_HOME=/home/warehouse/.cache/huggingface

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgomp1 \
        libpq5 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-docker.txt ./

RUN python -m pip install --no-cache-dir \
    -r requirements-docker.txt

RUN groupadd --system warehouse \
    && useradd --system \
        --gid warehouse \
        --create-home warehouse

COPY --chown=warehouse:warehouse backend ./backend
COPY --chown=warehouse:warehouse alembic ./alembic
COPY --chown=warehouse:warehouse alembic.ini ./
COPY --chown=warehouse:warehouse scripts ./scripts
COPY --chown=warehouse:warehouse evaluation ./evaluation
COPY --chown=warehouse:warehouse data ./data

RUN mkdir -p /app/artifacts \
    /home/warehouse/.cache/huggingface \
    && chown -R warehouse:warehouse \
        /app/artifacts /home/warehouse

USER warehouse

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s \
    --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5)"

CMD ["python", "-m", "uvicorn", \
     "backend.app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1"]