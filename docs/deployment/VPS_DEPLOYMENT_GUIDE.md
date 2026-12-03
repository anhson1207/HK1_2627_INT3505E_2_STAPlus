# VPS Production Deployment Guide — STAPlus CRM v1.0.0

This guide covers deploying **STAPlus CRM v1.0.0** onto a Linux VPS (Ubuntu 22.04/24.04 or Debian 12, AMD64 or ARM64) using [`docker-compose.prod.yml`](../../docker-compose.prod.yml).

## 1. Minimum VPS Sizing & Prerequisites

- **Compute:** 4 vCPU, 8 GB RAM, 40+ GB SSD (measured steady-state RAM for all 13 containers: ~2.9–3.3 GiB; 8 GB provides safe headroom for OS, PostgreSQL shared buffers, peak traffic, and rolling restarts).
- **OS & Runtime:** Linux with Docker Engine 24+ and Docker Compose v2+.
- **Network / DNS:** A domain pointing to the VPS public IP (e.g., `crm.example.com`) for HTTPS TLS certificates.
- **Firewall (UFW):** Allow **only** `22/tcp` (SSH), `80/tcp` (HTTP -> HTTPS redirect + ACME challenge), and `443/tcp` (HTTPS). Never open `5432`, `5672`, `15672`, `8080–8089`.

## 2. Production Security Posture (`docker-compose.prod.yml`)

- **Hard-disabled Demo Mode:** `APP_DEMO_SEED_ENABLED=false` and `DEMO_USERS_ENABLED=false` are locked in Compose. Never seed demo accounts/passwords in production.
- **Zero Internal Exposure:** PostgreSQL, RabbitMQ (`rabbitmq:3.13.7-alpine` without Management UI), all 8 backend microservices, AI Service, and API Gateway have **zero published host ports** and communicate exclusively on `staplus-internal`.
- **Single Public Entry Point:** Only `edge-tls` (Caddy 2 with automatic Let's Encrypt HTTPS on ports `80`/`443`) is internet-facing, forwarding to `frontend:80` (which handles SPA routing, `/api/*` reverse proxy, `/ws/chat` WebSocket upgrade, and 30 MB attachment uploads).
- **Operational Hardening:** `restart: always`, container CPU & memory limits, graceful shutdown (`stop_grace_period: 25–35s`), JSON log rotation (`20m` x 5 files per container), and immutable version tags (`IMAGE_TAG=1.0.0`).

## 3. Step-by-Step Deployment

### Step 1: Prepare VPS directory & release files
```bash
sudo mkdir -p /opt/staplus-crm && sudo chown "$USER:$USER" /opt/staplus-crm
cd /opt/staplus-crm
# Copy docker-compose.prod.yml, docker/postgres/init-databases.sh, docker/tls/Caddyfile,
# and scripts/{backup-db.sh,restore-db.sh,bootstrap.sh} from STAPlus-CRM-v1.0.0.zip
```

### Step 2: Create production `.env.prod` (mode `600`, NEVER commit)
```bash
cat > .env.prod <<EOF
COMPOSE_PROJECT_NAME=staplus-prod
STACK_PREFIX=staplus-prod
TZ=Asia/Ho_Chi_Minh

IMAGE_PREFIX=ghcr.io/anhson1207/staplus-
IMAGE_TAG=1.0.0
PULL_POLICY=missing

CRM_DOMAIN=crm.example.com
ACME_EMAIL=ops@example.com
CORS_ALLOWED_ORIGINS=https://crm.example.com
RESET_PASSWORD_URL=https://crm.example.com/reset-password

POSTGRES_USER=staplus_admin
POSTGRES_PASSWORD=$(openssl rand -hex 24)
RABBITMQ_USERNAME=staplus_mq
RABBITMQ_PASSWORD=$(openssl rand -hex 24)

JWT_SECRET=$(openssl rand -hex 48)
INTERNAL_SERVICE_KEY=$(openssl rand -hex 32)
BOOTSTRAP_TOKEN=$(openssl rand -hex 24)

ADMIN_EMAIL=admin@example.com
ADMIN_USERNAME=admin
ADMIN_PASSWORD=CHANGE_THIS_STRONG_INITIAL_ADMIN_PASSWORD

MAIL_HOST=smtp.gmail.com
MAIL_PORT=587
MAIL_USERNAME=
MAIL_PASSWORD=

JAVA_OPTS="-Xms192m -Xmx384m -XX:+UseContainerSupport -XX:+ExitOnOutOfMemoryError"
EOF
chmod 600 .env.prod
```

### Step 3: Authenticate to GHCR & Start Production Stack
```bash
# Authenticate to private GHCR with a read-only token (read:packages)
echo "<GHCR_READ_TOKEN>" | docker login ghcr.io -u <GITHUB_USER> --password-stdin

# Pull pinned v1.0.0 images
docker compose --env-file .env.prod -f docker-compose.prod.yml --profile tls pull

# Start with automatic HTTPS (Caddy + Let's Encrypt)
docker compose --env-file .env.prod -f docker-compose.prod.yml --profile tls up -d

# Verify 14/14 containers healthy (13 core + edge-tls)
docker compose --env-file .env.prod -f docker-compose.prod.yml --profile tls ps
```

> **Alternative (External Host Nginx / Cloudflare Tunnel):** Omit `--profile tls`. `frontend` binds strictly to `127.0.0.1:8088`; configure your host Nginx or tunnel to proxy to `http://127.0.0.1:8088` with WebSocket upgrade headers (`Upgrade` & `Connection: upgrade`) and `client_max_body_size 30m`.

## 4. Automated Backup Strategy (Cron)

Add a daily cron job (02:00 ICT) performing logical PostgreSQL custom-format dumps + `chat_uploads` archive + SHA-256 checksums:

```cron
0 2 * * * ENV_FILE=/opt/staplus-crm/.env.prod COMPOSE_PROJECT_NAME=staplus-prod COMPOSE_FILE=/opt/staplus-crm/docker-compose.prod.yml /opt/staplus-crm/scripts/backup-db.sh /opt/staplus-backups/staplus_$(date +\%Y\%m\%d) >> /var/log/staplus-backup.log 2>&1
# Retain 14 days locally (sync off-host via rclone / S3 / rsync):
30 2 * * * find /opt/staplus-backups -maxdepth 1 -type d -name "staplus_*" -mtime +14 -exec rm -rf {} +
```

## 5. Version Upgrade & Rollback Procedure

### Safe Upgrade (e.g., `1.0.0` -> `1.1.0`)
1. Take a pre-upgrade backup:
   ```bash
   ENV_FILE=.env.prod COMPOSE_PROJECT_NAME=staplus-prod COMPOSE_FILE=docker-compose.prod.yml \
     ./scripts/backup-db.sh /opt/staplus-backups/pre_1.1.0
   ```
2. Update `IMAGE_TAG=1.1.0` in `.env.prod`.
3. Pull and recreate containers (volumes remain untouched):
   ```bash
   docker compose --env-file .env.prod -f docker-compose.prod.yml --profile tls pull
   docker compose --env-file .env.prod -f docker-compose.prod.yml --profile tls up -d
   ```
4. Smoke-test login, Leads, AI Lead Scoring, Deals, Tickets, Chat WebSocket, and Analytics.

### Fast Rollback (e.g., `1.1.0` -> `1.0.0`)
1. Revert `IMAGE_TAG=1.0.0` in `.env.prod`.
2. Recreate containers with previous immutable images:
   ```bash
   docker compose --env-file .env.prod -f docker-compose.prod.yml --profile tls up -d
   ```
3. If the newer release altered database schema incompatibly, restore the pre-upgrade logical backup:
   ```bash
   ENV_FILE=.env.prod COMPOSE_PROJECT_NAME=staplus-prod COMPOSE_FILE=docker-compose.prod.yml \
     ./scripts/restore-db.sh /opt/staplus-backups/pre_1.1.0
   docker compose --env-file .env.prod -f docker-compose.prod.yml --profile tls restart
   ```

> **Verification Note:** `docker-compose.prod.yml` syntax and security constraints were validated locally. Live internet VPS deployment & Let's Encrypt ACME issuance are **NOT VERIFIED** because no VPS or public domain was provisioned.
