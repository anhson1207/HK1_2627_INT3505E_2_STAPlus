# STAPlus CRM — Release Package v1.0.0

Standalone deployment package for **STAPlus CRM v1.0.0** (zero source code or build tools required).
Only **Docker** and **Docker Compose v2+** are needed on macOS, Linux, or Windows (WSL2).

## Quick Start

### macOS / Linux
```bash
# Demo environment (21 accounts + full demo dataset)
bash scripts/start.sh --demo

# Normal clean environment (no demo data)
bash scripts/start.sh

# Stop (preserves all database & upload volumes)
bash scripts/stop.sh
```

### Windows PowerShell
```powershell
# Demo environment
.\scripts\start.ps1 -Demo

# Normal clean environment
.\scripts\start.ps1

# Stop (preserves data volumes)
.\scripts\stop.ps1
```

## Private GHCR Authentication (when pulling from private registry)
```bash
echo "<YOUR_GHCR_READ_PACKAGES_TOKEN>" | docker login ghcr.io -u <GITHUB_USERNAME> --password-stdin
```

For pre-loaded local or offline images, pass `--offline` (Bash) or `-Offline` (PowerShell).

## Backup & Restore
```bash
bash scripts/backup-db.sh ./backups/my-backup
bash scripts/restore-db.sh ./backups/my-backup
```
