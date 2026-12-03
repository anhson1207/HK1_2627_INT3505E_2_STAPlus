# CI/CD & GHCR Distribution Guide — STAPlus CRM v1.0.1

This document describes the GitHub Actions CI/CD pipelines and GitHub Container Registry (GHCR) publishing workflow for **STAPlus CRM v1.0.1**.

## 1. Workflows Overview

| Workflow File | Triggers | Permissions | Security & Quality Gates |
|---|---|---|---|
| [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) | Pull Requests & pushes to `main`/`develop` | `contents: read` | 9-service Maven unit/integration tests with `postgres:16.16-alpine` sidecar, Frontend ESLint + Vite build, AI `pytest`, Compose config validation (`yml`, `demo`, `release`, `prod`, `cloud-demo`), Seeder syntax check, ShellCheck, Hadolint, Trivy repo secret scan |
| [`.github/workflows/docker-build.yml`](../../.github/workflows/docker-build.yml) | PRs touching Docker/app paths or `workflow_dispatch` | `contents: read`, `security-events: write` | Builds all 12 images with BuildKit GHA cache, enforces non-root `appuser` & OCI labels, **fails build (`exit-code: 1`) on any fixable `CRITICAL` CVE**, and prints full `HIGH` visibility report |
| [`.github/workflows/release.yml`](../../.github/workflows/release.yml) | Manual `workflow_dispatch` (`version=1.0.1`) or explicit Git tag `vX.Y.Z` | `contents: read` (root); `packages: write` (build job); `contents: write` (package job) | Verifies `VERSION` matches release tag, builds `linux/amd64,linux/arm64` multi-arch images, publishes immutable tags (`1.0.1` + `sha-<short>`) to private GHCR, records digests, builds `STAPlus-CRM-v1.0.1.zip` + `SHA256SUMS`, creates Draft GitHub Release |

## 2. GHCR Image Namespace (`v1.0.1`)

All 12 images use immutable semantic + commit-SHA tags under `ghcr.io/anhson1207/staplus-<service>:1.0.1` (never `:latest`, private by default):
- `ghcr.io/anhson1207/staplus-{frontend,api-gateway,auth-service,lead-service,customer-service,sales-service,support-service,chat-service,notification-service,analytics-service,ai-service,demo-seeder}:1.0.1`

## 3. Exact Maintainer Commands (Require Explicit User Authorization)

> **Important:** Offline bundles (`offline-bundle/*.tar.gz`), `.env*` secret files, and `backups/` are strictly `.gitignore`d and must NEVER be committed to Git.

```bash
# 1. Review changes before committing
git status

# 2. Commit & push v1.0.1 to GitHub (triggers ci.yml & docker-build.yml)
git add -A
git commit -m "release: STAPlus CRM v1.0.1 security hardening and free cloud deployment"
git push origin <your-branch>

# 3. Publish multi-arch v1.0.1 images to private GHCR (Option A: via GitHub tag)
git tag -a v1.0.1 -m "STAPlus CRM v1.0.1"
git push origin v1.0.1

# 3b. Or publish locally via Buildx after authenticating to GHCR:
echo "<GHCR_WRITE_PACKAGES_PAT>" | docker login ghcr.io -u anhson1207 --password-stdin
./scripts/build-release-images.sh --tag 1.0.1 --platforms "linux/amd64,linux/arm64" --push

# 4. Verify multi-arch manifest & digest after publish
docker buildx imagetools inspect ghcr.io/anhson1207/staplus-api-gateway:1.0.1
```

> **Current Status:** All workflows and GHCR scripts are implemented and validated locally. Remote GitHub Actions execution and GHCR image publishing remain **BLOCKED** pending explicit user authorization.
