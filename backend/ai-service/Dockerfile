# syntax=docker/dockerfile:1.7
# STAPlus CRM — AI Lead Scoring Service (Multi-stage Python 3.13 CPU-only, v1.0.1 hardened)
# Supports linux/amd64 and linux/arm64. Uses python:3.13.18-slim-trixie (Debian 13) + security upgrades.

FROM python:3.13.18-slim-trixie AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    build-essential \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements-runtime.txt ./
RUN --mount=type=cache,id=staplus-pip,target=/root/.cache/pip \
    pip install --upgrade pip && \
    pip install --no-compile -r requirements-runtime.txt && \
    find /opt/venv -type d -name "__pycache__" -prune -exec rm -rf {} +

FROM python:3.13.18-slim-trixie AS runtime

ARG APP_VERSION=1.0.1
ARG GIT_SHA=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="STAPlus CRM — AI Lead Scoring Service" \
      org.opencontainers.image.description="CPU-only AI Lead Scoring & SHAP Explainability inference service" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.source="https://github.com/anhson1207/HK1_2627_INT3505E_2_STAPlus" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Only runtime OpenMP library + curl for healthcheck, with latest Debian security updates
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r -g 1001 appuser && useradd -r -u 1001 -g appuser --create-home --shell /sbin/nologin appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY app ./app
COPY models ./models

RUN mkdir -p /app/data && chown -R appuser:appuser /app

USER appuser

EXPOSE 8089
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=20s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8089/ready >/dev/null || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8089"]
