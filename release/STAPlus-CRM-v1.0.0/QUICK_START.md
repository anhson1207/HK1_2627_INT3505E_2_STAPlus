# STAPlus CRM v1.0.0 — 3-Step Quick Start

1. **Install Docker** (Docker Desktop on macOS/Windows or Docker Engine + Compose plugin on Linux).
2. **If pulling from private GHCR:** `docker login ghcr.io`. *(Skip if using pre-loaded/offline images with `--offline`.)*
3. **Launch:**
   - macOS/Linux (Demo): `bash scripts/start.sh --demo`
   - Windows PowerShell (Demo): `.\scripts\start.ps1 -Demo`
4. **Open:** http://localhost (default port 80; customizable via `FRONTEND_PORT` in `.env`).

## Demo Accounts (Công ty Thương mại CRM)
- **ADMIN:** `admin@crm.example` / `Admin@123`
- **SALES:** `sales01@crm.example` .. `sales10@crm.example` / `Sales@123`
- **SUPPORT:** `support01@crm.example` .. `support10@crm.example` / `Support@123`
