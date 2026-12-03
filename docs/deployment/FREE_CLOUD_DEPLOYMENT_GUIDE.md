# Free Cloud Deployment Guide — STAPlus CRM v1.0.1

This guide documents two **\$0/month** deployment options for running the entire 13-container **STAPlus CRM v1.0.1** microservices architecture over HTTPS/WSS without paying for a VPS and without splitting microservices across incompatible serverless hosts (such as Vercel).

- **Option 1 (Primary — Recommended):** Oracle Cloud Infrastructure (OCI) Always Free ARM64 VM (`VM.Standard.A1.Flex`).
- **Option 2 (Fallback — Temporary Lecturer Demo):** Cloudflare Tunnel (`cloudflared`) exposing **only** Frontend Nginx (`127.0.0.1:8088`) from the existing local MacBook Docker stack.

---

## Option 1 — Oracle Cloud Always Free (Primary, 24/7 Cloud Hosting)

### 1. Verified Free Tier Quotas & Eligibility Rules
Per official Oracle Cloud Always Free documentation (verified 2026-12-03):
- **Compute (`VM.Standard.A1.Flex`, ARM64 Ampere A1):** up to **2 OCPUs and 12 GB RAM** pooled across tenancy home region (`1,500 OCPU hours` + `9,000 GB hours` per month). *(Note: Oracle reduced legacy 4 OCPU / 24 GB allocations to 2 OCPU / 12 GB — always confirm your tenancy's Always Free badge before clicking Create!)*
- **Storage:** up to **200 GB** Always Free Block/Boot Volume storage total.
- **Network:** 10 TB/month outbound data transfer included in Always Free.
- **Fit Check for STAPlus CRM v1.0.1:** Measured steady-state RAM for all 13 containers is **~2.9 GiB** -> fits comfortably inside **2 OCPUs + 12 GB RAM + 60 GB Boot Volume** with >8 GB headroom for PostgreSQL cache, peak traffic, and rolling upgrades.
- **Billing Safety:** Account registration requires identity/card verification by Oracle, and you must keep the account on the **Always Free** tier (never select shapes without the **"Always Free-eligible"** badge, and set a **\$1 Budget Alert** in Billing -> Budgets).

### 2. Step-by-Step Deployment (11 Steps)

#### Step 1 — Register Oracle Cloud Free Tier Account
1. Visit https://www.oracle.com/cloud/free/ and sign up.
2. Choose a **Home Region** close to Vietnam (e.g., `Singapore` or `Japan East`). Always Free ARM VMs can only be created in your Home Region.

#### Step 2 — Verify Always Free Quota & Budget Guardrail
1. In OCI Console -> **Governance & Administration -> Limits, Quotas and Usage**, verify `VM.Standard.A1.Flex` shows Always Free eligibility.
2. In **Billing & Cost Management -> Budgets**, create a monthly budget alert at `\$1` as a safety guardrail.

#### Step 3 — Provision the ARM64 Ubuntu VM
1. Go to **Compute -> Instances -> Create Instance**.
2. Configure strictly within Always Free limits:
   - **Image:** Ubuntu `24.04` Minimal (`aarch64` / ARM64)
   - **Shape:** `VM.Standard.A1.Flex` (**Always Free-eligible** badge) -> **2 OCPUs, 12 GB RAM**
   - **Boot Volume:** `60 GB` (well within 200 GB Always Free limit)
   - **Networking:** Assign a Public IPv4 address.
   - **SSH Keys:** Upload your public SSH key (`~/.ssh/id_ed25519.pub`) or download the generated private key.
3. In **Virtual Cloud Network (VCN) -> Security Lists -> Default Security List**, add Ingress Rules ONLY for:
   - `TCP 22` (SSH — restrict source CIDR to your IP if possible)
   - `TCP 80` (HTTP -> Caddy ACME challenge & HTTPS redirect)
   - `TCP 443` (HTTPS / WSS)
   - **NEVER open** `5432`, `5672`, `15672`, `8080–8089`.

#### Step 4 — SSH & OS Firewall Hardening (UFW)
```bash
ssh -i ~/.ssh/oci_staplus ubuntu@<OCI_PUBLIC_IP>

# Update OS packages & allow ONLY SSH + HTTP/HTTPS in host firewall
sudo apt-get update && sudo apt-get upgrade -y
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

# Remove default OCI iptables REJECT rule if it blocks port 80/443 after UFW
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save || true
```

#### Step 5 — Install Docker Engine & Docker Compose v2
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
newgrp docker
docker --version && docker compose version
```

#### Step 6 — Upload Release Package & Pull (or Import Offline) Images
```bash
sudo mkdir -p /opt/staplus-crm && sudo chown "$USER:$USER" /opt/staplus-crm
cd /opt/staplus-crm

# Option A (GHCR Registry — recommended after publishing v1.0.1):
# Upload release/STAPlus-CRM-v1.0.1.zip via scp, unzip, and login to private GHCR:
unzip STAPlus-CRM-v1.0.1.zip && cd STAPlus-CRM-v1.0.1
echo "<GHCR_READ_PACKAGES_TOKEN>" | docker login ghcr.io -u <GITHUB_USER> --password-stdin

# Option B (Offline ARM64 Bundle — zero GHCR required):
# Upload offline-bundle/STAPlus-CRM-v1.0.1-offline-arm64.tar.gz via scp:
# tar -xzf STAPlus-CRM-v1.0.1-offline-arm64.tar.gz
# cd STAPlus-CRM-v1.0.1-offline-arm64
# sha256sum -c checksums/SHA256SUMS
# bash scripts/import-offline-bundle.sh
```

#### Step 7 — Configure Environment (Cloud Demo vs Production)
- **For Lecturer / Stakeholder Cloud Demo** (uses dedicated strong passwords, never local defaults):
  ```bash
  bash scripts/deploy-cloud.sh --mode cloud-demo --env-file .env.cloud-demo --init-only
  nano .env.cloud-demo
  # Set:
  #   CRM_DOMAIN=demo-crm.yourdomain.com
  #   ACME_EMAIL=your-email@example.com
  #   CORS_ALLOWED_ORIGINS=https://demo-crm.yourdomain.com
  #   RESET_PASSWORD_URL=https://demo-crm.yourdomain.com/reset-password
  ```
- **For Clean Production** (zero demo data):
  ```bash
  bash scripts/deploy-cloud.sh --mode prod --env-file .env.prod --init-only
  nano .env.prod
  ```
- **Delivering Demo Credentials Safely:** Share the generated `DEMO_ADMIN_PASSWORD`, `DEMO_SALES_PASSWORD`, and `DEMO_SUPPORT_PASSWORD` from `.env.cloud-demo` to the lecturer **strictly via private channel (LMS/email)** — NEVER paste them into Git or `README.md`.

#### Step 8 — Point DNS & Start STAPlus CRM with Automatic HTTPS
Point an `A` record (`demo-crm.yourdomain.com` -> `<OCI_PUBLIC_IP>`). (Free subdomains such as DuckDNS or Cloudflare DNS work cleanly.)
```bash
# Cloud Demo with Automatic Let's Encrypt HTTPS/WSS (add --offline if loaded from offline tarball):
bash scripts/deploy-cloud.sh --mode cloud-demo --env-file .env.cloud-demo --tls

# Or Clean Production with Automatic HTTPS/WSS:
bash scripts/deploy-cloud.sh --mode prod --env-file .env.prod --tls
```

#### Step 9 — Verify HTTPS, WSS & Security Posture
`deploy-cloud.sh` automatically runs `scripts/verify-cloud.sh`. You can also re-run it anytime:
```bash
bash scripts/verify-cloud.sh --url https://demo-crm.yourdomain.com --env-file .env.cloud-demo --mode cloud-demo
```
Confirm:
- `https://demo-crm.yourdomain.com/healthz` -> `200 ok` with valid TLS certificate.
- Login as `ADMIN`, `SALES`, `SUPPORT`; open `/leads`, `/deals`, `/tickets`, `/chat`, `/analytics` and hard-refresh (F5).
- Open Chat in two browser tabs and verify real-time `wss://demo-crm.yourdomain.com/ws/chat` delivery & file attachment upload/download.
- Run `sudo ss -tlnp` to verify **only ports `22`, `80`, `443` (and loopback `127.0.0.1:8088`)** are listening publicly.

#### Step 10 — Automated Daily Backup (Cron)
```bash
crontab -e
# Daily 02:00 ICT logical PostgreSQL + Chat uploads backup with 14-day retention:
0 2 * * * /opt/staplus-crm/STAPlus-CRM-v1.0.1/scripts/backup-cloud.sh --env-file /opt/staplus-crm/STAPlus-CRM-v1.0.1/.env.cloud-demo --keep-days 14 >> /var/log/staplus-backup.log 2>&1
```

#### Step 11 — Zero-Data-Loss Upgrade & Rollback
```bash
# Safe upgrade (auto-backups before upgrading, auto-rolls back if verification fails):
bash scripts/update-cloud.sh --to-tag 1.0.2 --mode cloud-demo --env-file .env.cloud-demo --tls

# Manual rollback to v1.0.0 (preserves persistent volumes):
bash scripts/rollback-cloud.sh --to-tag 1.0.0 --mode cloud-demo --env-file .env.cloud-demo --tls
```

---

## Option 2 — Fallback: Cloudflare Tunnel (Temporary Demo from MacBook)

Use this option **only** if Oracle Cloud Free Tier registration or ARM64 capacity is temporarily unavailable.

### Important Operational Limits
- **Your MacBook and Docker Desktop must stay powered on and awake** throughout the entire demo window (disable sleep via `caffeinate -d`).
- **Never expose the stack publicly** until you have confirmed `v1.0.1` hardened images (`0 CRITICAL` across all 12 custom images) and rotated Cloud Demo passwords.
- **Never publish `ADMIN` credentials** in Git, slides, or public chat.

### Security Architecture
- Run the isolated hardened Cloud Demo stack bound strictly to loopback **`127.0.0.1:8088`** (`docker-compose.prod.yml` + `docker-compose.cloud-demo.yml` — zero exposed PostgreSQL, RabbitMQ, API Gateway, or microservice ports!).
- Point `cloudflared` **exclusively** to `http://127.0.0.1:8088` (Frontend Nginx).
- All browser REST calls (`/api/v1/*`, `/deals`, `/tickets`) and WebSocket upgrades (`/ws/chat`) use **relative same-origin URLs**, so Cloudflare's automatic HTTPS/WSS (`https://<tunnel-host>` & `wss://<tunnel-host>/ws/chat`) works out of the box with zero Frontend rebuild!

### Commands (Run ONLY After User Approval)
```bash
# 1. Start isolated hardened Cloud Demo stack on loopback 127.0.0.1:8088 (separate from local staplus-crm)
bash scripts/deploy-cloud.sh --mode cloud-demo --env-file .env.cloud-demo --init-only
# Update CORS_ALLOWED_ORIGINS in .env.cloud-demo to include your Cloudflare Tunnel HTTPS URL
bash scripts/deploy-cloud.sh --mode cloud-demo --env-file .env.cloud-demo --offline

# 2. Install Cloudflare Tunnel CLI (macOS Homebrew)
brew install cloudflared

# 3A. Named Tunnel with Cloudflare Zero Trust Access (RECOMMENDED — protects demo with email OTP gate):
cloudflared tunnel login
cloudflared tunnel create staplus-demo
cloudflared tunnel route dns staplus-demo demo-crm.yourdomain.com
cloudflared tunnel run --url http://127.0.0.1:8088 staplus-demo

# 3B. Quick ephemeral HTTPS demo URL (for short lecturer presentation ONLY; stop immediately after demo):
cloudflared tunnel --url http://127.0.0.1:8088
```

> **Verification Status:** `deploy-cloud.sh`, `verify-cloud.sh`, `backup-cloud.sh`, `docker-compose.prod.yml`, and `docker-compose.cloud-demo.yml` were **verified locally on an isolated Docker stack (`127.0.0.1:19088`)**. Live Oracle Cloud VM provisioning, Let's Encrypt ACME issuance, and public Cloudflare Tunnel exposure are **NOT VERIFIED / BLOCKED** until the user provisions cloud credentials or authorizes opening a temporary tunnel.
