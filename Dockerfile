# Imagen multi-stage endurecida para CalCar (FastAPI + LightGBM + pyspellchecker)
FROM python:3.12-slim AS builder

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt


FROM python:3.12-slim

LABEL org.opencontainers.image.title="CalCar · Tasador de Coches entre Particulares (España)"
LABEL org.opencontainers.image.authors="Rubén García Núñez"

# libgomp1 es necesario para OpenMP de LightGBM; tzdata para hora Europe/Madrid
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 tzdata \
    && rm -rf /var/lib/apt/lists/*

# Usuario no-root UID 1000
RUN useradd --create-home --uid 1000 --shell /bin/sh appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser ml ./ml
COPY --chown=appuser:appuser static ./static
COPY --chown=appuser:appuser scripts ./scripts
COPY --chown=appuser:appuser models ./models

RUN mkdir -p data/raw data/processed \
    && chown -R appuser:appuser data

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Europe/Madrid \
    PORT=8002

USER appuser

EXPOSE 8002

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import os, urllib.request; p = os.environ.get('PORT', '8002'); urllib.request.urlopen(f'http://127.0.0.1:{p}/api/v1/health', timeout=3)"

CMD ["python", "scripts/docker_entrypoint.py"]
