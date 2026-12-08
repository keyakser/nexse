# Nexşe backend (Django + GeoDjango). Also used for the worker.
# Build context is the repository root:  docker build -f backend/Dockerfile .
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# GDAL/GEOS/PROJ for GeoDjango; ffmpeg for the audio pipeline.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gdal-bin libgdal32 libgeos-c1v5 libproj25 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 nexse \
    && mkdir -p /data && chown nexse:nexse /data
WORKDIR /app

COPY backend/requirements.txt backend/requirements-dev.txt ./
ARG DEV=0
RUN pip install -r requirements.txt && if [ "$DEV" = "1" ]; then pip install -r requirements-dev.txt; fi

COPY backend /app/backend
COPY config /app/config
COPY prompts /app/prompts
COPY locales /app/locales
WORKDIR /app/backend
USER nexse

EXPOSE 8000
# No access log (--access-logfile not set): gunicorn would log client IPs.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--error-logfile", "-"]
