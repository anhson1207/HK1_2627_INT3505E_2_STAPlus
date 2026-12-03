# syntax=docker/dockerfile:1.7
# Multi-stage Dockerfile for STAPlus CRM — React + Vite Frontend served by Nginx (v1.0.1 hardened)
# Supports linux/amd64 and linux/arm64 (builds static assets natively on $BUILDPLATFORM)

FROM --platform=$BUILDPLATFORM node:22.14-alpine AS builder
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,id=staplus-npm,target=/root/.npm \
    npm ci --no-audit --no-fund

COPY . .

ARG VITE_API_BASE_URL=/api/v1
ARG VITE_AUTH_API_BASE_URL=
ARG VITE_CHAT_API_BASE_URL=/api/v1
ARG VITE_WS_URL=/ws/chat

ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
ENV VITE_AUTH_API_BASE_URL=${VITE_AUTH_API_BASE_URL}
ENV VITE_CHAT_API_BASE_URL=${VITE_CHAT_API_BASE_URL}
ENV VITE_WS_URL=${VITE_WS_URL}

RUN npm run build

FROM nginx:1.30.8-alpine AS runtime

ARG APP_VERSION=1.0.1
ARG GIT_SHA=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="STAPlus CRM — Web Frontend" \
      org.opencontainers.image.description="React 19 + Vite SPA served by hardened Nginx with reverse proxy & WebSocket upgrade" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.source="https://github.com/anhson1207/HK1_2627_INT3505E_2_STAPlus" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}"

# Apply latest Alpine security patches & replace default Nginx config
RUN apk upgrade --no-cache && rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

RUN chmod -R a+rX /usr/share/nginx/html

EXPOSE 80
STOPSIGNAL SIGQUIT

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -qO- http://127.0.0.1:80/healthz >/dev/null 2>&1 || exit 1

CMD ["nginx", "-g", "daemon off;"]
