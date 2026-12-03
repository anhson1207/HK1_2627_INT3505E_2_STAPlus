# syntax=docker/dockerfile:1.7
# STAPlus CRM — Versioned, Idempotent, Resumable Demo Data Seeder (v1.0.1 hardened)
# Supports linux/amd64 and linux/arm64, runs as non-root user.

FROM python:3.13.18-alpine

ARG APP_VERSION=1.0.1
ARG GIT_SHA=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="STAPlus CRM Demo Seeder" \
      org.opencontainers.image.description="Versioned, idempotent, resumable demo dataset seeder for STAPlus CRM" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.source="https://github.com/anhson1207/HK1_2627_INT3505E_2_STAPlus" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEMO_SEED_VERSION=demo-v1.0.0

RUN apk upgrade --no-cache && apk add --no-cache postgresql16-client && \
    addgroup -S -g 1001 appuser && \
    adduser -S -u 1001 -G appuser -s /sbin/nologin appuser

WORKDIR /seed
COPY --chown=appuser:appuser scripts/demo-data/import_demo_data.py /seed/demo-data/import_demo_data.py
COPY --chown=appuser:appuser scripts/demo-data/demo_data.json /seed/demo-data/demo_data.json

USER appuser

ENTRYPOINT ["python3", "/seed/demo-data/import_demo_data.py", "--demo-env", "--skip-backup"]
