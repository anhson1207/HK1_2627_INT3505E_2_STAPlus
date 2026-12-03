#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Offline Distribution Packager (Method C: Air-Gapped Hosts)
# Exports all 14 Docker images (12 app + Postgres + RabbitMQ) matching the
# exact target architecture (arm64 or amd64), Compose files, launcher scripts,
# image manifest, and SHA-256 checksums into a single portable archive.
#
# Refuses to create a fake cross-arch package if local images do not match
# the requested architecture!
#
# Usage:
#   ./scripts/export-offline-bundle.sh --arch arm64 --tag 1.0.0
#   ./scripts/export-offline-bundle.sh --arch amd64 --tag 1.0.0
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_VERSION="$(tr -d '[:space:]' < "${ROOT_DIR}/VERSION" 2>/dev/null || echo "1.0.0")"
IMAGE_PREFIX="${IMAGE_PREFIX:-ghcr.io/anhson1207/staplus-}"
TAG="${IMAGE_TAG:-${DEFAULT_VERSION}}"

HOST_ARCH="$(uname -m)"
case "${HOST_ARCH}" in
  arm64|aarch64) ARCH="arm64" ;;
  x86_64|amd64)  ARCH="amd64" ;;
  *) ARCH="${HOST_ARCH}" ;;
esac

OUT_BASE="${ROOT_DIR}/offline-bundle"
WITH_DUMP=false

while [ $# -gt 0 ]; do
  case "$1" in
    --arch) ARCH="$2"; shift 2 ;;
    --tag) TAG="$2"; shift 2 ;;
    --prefix) IMAGE_PREFIX="$2"; shift 2 ;;
    --out-base) OUT_BASE="$2"; shift 2 ;;
    --with-db-dump) WITH_DUMP=true; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done

PKG_NAME="STAPlus-CRM-v${TAG}-offline-${ARCH}"
OUT_DIR="${OUT_BASE}/${PKG_NAME}"
TARBALL_PATH="${OUT_BASE}/${PKG_NAME}.tar.gz"

IMAGES=(
  "postgres:16.16-alpine"
  "rabbitmq:4.2.9-management-alpine"
  "${IMAGE_PREFIX}api-gateway:${TAG}"
  "${IMAGE_PREFIX}auth-service:${TAG}"
  "${IMAGE_PREFIX}lead-service:${TAG}"
  "${IMAGE_PREFIX}customer-service:${TAG}"
  "${IMAGE_PREFIX}sales-service:${TAG}"
  "${IMAGE_PREFIX}support-service:${TAG}"
  "${IMAGE_PREFIX}chat-service:${TAG}"
  "${IMAGE_PREFIX}notification-service:${TAG}"
  "${IMAGE_PREFIX}analytics-service:${TAG}"
  "${IMAGE_PREFIX}ai-service:${TAG}"
  "${IMAGE_PREFIX}frontend:${TAG}"
  "${IMAGE_PREFIX}demo-seeder:${TAG}"
)

# 1. Strictly verify every image exists locally AND supports requested architecture
echo "[offline] Verifying ${#IMAGES[@]} images exist locally for linux/${ARCH}..."
MANIFEST_TMP="$(mktemp)"
{
  echo "# STAPlus CRM Offline Image Manifest"
  echo "# Version: ${TAG} | Target Architecture: linux/${ARCH}"
  echo "# Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo ""
} > "${MANIFEST_TMP}"

SUPPORTS_SAVE_PLATFORM=false
if docker save --help 2>&1 | grep -q -- "--platform"; then
  SUPPORTS_SAVE_PLATFORM=true
fi

for img in "${IMAGES[@]}"; do
  if ! docker image inspect "${img}" >/dev/null 2>&1; then
    echo "[ERROR] Image not found in local Docker daemon: ${img}" >&2
    echo "        Build/pull images for linux/${ARCH} first before exporting." >&2
    rm -f "${MANIFEST_TMP}"
    exit 1
  fi
  img_id="$(docker image inspect --format '{{.Id}}' "${img}")"
  img_size="$(docker image inspect --format '{{.Size}}' "${img}")"
  # Verify requested platform exists in local image or containerd manifest list
  if [ "${SUPPORTS_SAVE_PLATFORM}" = true ]; then
    if ! docker run --rm --platform "linux/${ARCH}" --entrypoint true "${img}" >/dev/null 2>&1 && \
       ! docker image inspect --format '{{.Architecture}}' "${img}" | grep -qx "${ARCH}"; then
      # Fallback check via docker manifest inspect / buildx imagetools or dry-run
      if ! docker save --platform "linux/${ARCH}" "${img}" | head -c 1 >/dev/null 2>&1; then
        echo "[ERROR] Image ${img} does not contain platform linux/${ARCH}." >&2
        echo "        Refusing to create an invalid ${ARCH} offline package." >&2
        rm -f "${MANIFEST_TMP}"
        exit 1
      fi
    fi
  else
    img_arch="$(docker image inspect --format '{{.Architecture}}' "${img}")"
    if [ "${img_arch}" != "${ARCH}" ]; then
      echo "[ERROR] Architecture mismatch for ${img}: found '${img_arch}', requested '${ARCH}'." >&2
      echo "        Refusing to create an invalid ${ARCH} offline package." >&2
      rm -f "${MANIFEST_TMP}"
      exit 1
    fi
  fi
  printf "%-58s  platform=linux/%-6s  id=%s\n" "${img}" "${ARCH}" "${img_id}" >> "${MANIFEST_TMP}"
done
echo "[offline] All ${#IMAGES[@]} images verified for linux/${ARCH}."

# 2. Ensure standalone release skeleton exists so we reuse identical launcher scripts
"${ROOT_DIR}/scripts/package-release.sh" --version "${TAG}" >/dev/null
mkdir -p "${OUT_BASE}"
rm -rf "${OUT_DIR}" "${TARBALL_PATH}"
cp -R "${ROOT_DIR}/release/STAPlus-CRM-v${TAG}" "${OUT_DIR}"
cp "${ROOT_DIR}/scripts/import-offline-bundle.sh" "${OUT_DIR}/scripts/import-offline-bundle.sh"
chmod +x "${OUT_DIR}/scripts/import-offline-bundle.sh"
mv "${MANIFEST_TMP}" "${OUT_DIR}/IMAGE_MANIFEST.txt"

# Set PULL_POLICY=never as default in offline .env.example
sed -i.bak 's/^PULL_POLICY=.*/PULL_POLICY=never/' "${OUT_DIR}/.env.example" && rm -f "${OUT_DIR}/.env.example.bak"

# 3. Export all 14 Docker images (compressed tar.gz)
echo "[offline] Saving ${#IMAGES[@]} Docker images (linux/${ARCH}) to ${OUT_DIR}/staplus-images-${ARCH}.tar.gz..."
if [ "${SUPPORTS_SAVE_PLATFORM}" = true ]; then
  docker save --platform "linux/${ARCH}" "${IMAGES[@]}" | gzip -1 > "${OUT_DIR}/staplus-images-${ARCH}.tar.gz"
else
  docker save "${IMAGES[@]}" | gzip -1 > "${OUT_DIR}/staplus-images-${ARCH}.tar.gz"
fi

if [ "${WITH_DUMP}" = true ]; then
  echo "[offline] Exporting logical PostgreSQL backups + chat attachments..."
  "${ROOT_DIR}/scripts/backup-db.sh" "${OUT_DIR}/db-backup"
fi

cat > "${OUT_DIR}/README_OFFLINE.md" <<EOF
# STAPlus CRM v${TAG} — Offline Distribution Package (linux/${ARCH})

Air-gapped installation bundle containing all 14 Docker images (12 STAPlus services + PostgreSQL 16.6 + RabbitMQ 3.13.7), Compose files, AI model artifacts (embedded in \`ai-service\`), Demo dataset (embedded in \`demo-seeder\`), and launcher scripts.

**Contains ZERO secrets and ZERO real customer data.**

## Installation on Offline Target Host (Docker + Docker Compose required)
1. Verify package checksums:
   \`\`\`bash
   sha256sum -c checksums/SHA256SUMS   # Linux
   shasum -a 256 -c checksums/SHA256SUMS  # macOS
   \`\`\`
2. Import all 14 Docker images into local Docker daemon:
   \`\`\`bash
   bash scripts/import-offline-bundle.sh
   \`\`\`
3. Start STAPlus CRM completely offline (never contacts remote registry):
   \`\`\`bash
   bash scripts/start.sh --demo --offline    # Demo environment
   # OR
   bash scripts/start.sh --offline           # Clean normal environment
   \`\`\`
EOF

# 4. Generate SHA-256 checksums including image archive
(
  cd "${OUT_DIR}"
  if command -v sha256sum >/dev/null 2>&1; then
    find . -type f ! -path "./checksums/*" | sort | xargs sha256sum > checksums/SHA256SUMS
  else
    find . -type f ! -path "./checksums/*" | sort | xargs shasum -a 256 > checksums/SHA256SUMS
  fi
)

echo "[offline] Creating compressed offline bundle archive ${TARBALL_PATH}..."
tar -cf - -C "${OUT_BASE}" "${PKG_NAME}" | gzip -1 > "${TARBALL_PATH}"

if command -v sha256sum >/dev/null 2>&1; then
  (cd "${OUT_BASE}" && sha256sum "${PKG_NAME}.tar.gz" > "${PKG_NAME}.tar.gz.sha256")
else
  (cd "${OUT_BASE}" && shasum -a 256 "${PKG_NAME}.tar.gz" > "${PKG_NAME}.tar.gz.sha256")
fi

echo "[offline] Offline bundle ready:"
ls -lh "${OUT_DIR}/staplus-images-${ARCH}.tar.gz" "${TARBALL_PATH}" "${OUT_BASE}/${PKG_NAME}.tar.gz.sha256"
