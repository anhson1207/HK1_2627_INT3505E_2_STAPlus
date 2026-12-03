#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Multi-Architecture Docker Buildx Release Builder
# Builds all 12 application images for linux/amd64 and linux/arm64 with:
#   - Immutable semantic version tags (default from VERSION: 1.0.0)
#   - Git commit SHA tags (sha-<short>)
#   - Standard OCI Image metadata labels
#   - Never pushes to GHCR unless --push is explicitly passed!
#
# Usage:
#   # Local multi-arch build verification (no push):
#   ./scripts/build-release-images.sh --tag 1.0.0
#
#   # Single-arch local load into Docker daemon (e.g. for offline export / emulation test):
#   ./scripts/build-release-images.sh --tag 1.0.0 --platforms linux/amd64 --load
#
#   # Publish multi-arch manifests to GHCR (requires explicit user permission & docker login ghcr.io):
#   ./scripts/build-release-images.sh --tag 1.0.0 --push
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_VERSION="$(tr -d '[:space:]' < "${ROOT_DIR}/VERSION" 2>/dev/null || echo "1.0.0")"
IMAGE_PREFIX="${IMAGE_PREFIX:-ghcr.io/anhson1207/staplus-}"
TAG="${IMAGE_TAG:-${DEFAULT_VERSION}}"
PLATFORMS="linux/amd64,linux/arm64"
PUSH=false
LOAD=false
GIT_SHA="$(git -C "${ROOT_DIR}" rev-parse --short HEAD 2>/dev/null || echo "unknown")"
BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
MANIFEST_OUT=""

while [ $# -gt 0 ]; do
  case "$1" in
    --prefix|--registry) IMAGE_PREFIX="$2"; shift 2 ;;
    --tag) TAG="$2"; shift 2 ;;
    --platforms) PLATFORMS="$2"; shift 2 ;;
    --push) PUSH=true; shift ;;
    --load) LOAD=true; shift ;;
    --manifest-out) MANIFEST_OUT="$2"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done

if [ "${PUSH}" = true ] && [ "${LOAD}" = true ]; then
  echo "[ERROR] --push and --load are mutually exclusive." >&2
  exit 1
fi

SERVICES=(
  "api-gateway:./backend/api-gateway:./backend/api-gateway/Dockerfile"
  "auth-service:./backend/auth-service:./backend/auth-service/Dockerfile"
  "lead-service:./backend/lead-service:./backend/lead-service/Dockerfile"
  "customer-service:./backend/customer-service:./backend/customer-service/Dockerfile"
  "sales-service:./backend/sales-service:./backend/sales-service/Dockerfile"
  "support-service:./backend/support-service:./backend/support-service/Dockerfile"
  "chat-service:./backend/chat-service:./backend/chat-service/Dockerfile"
  "notification-service:./backend/notification-service:./backend/notification-service/Dockerfile"
  "analytics-service:./backend/analytics-service:./backend/analytics-service/Dockerfile"
  "ai-service:./backend/ai-service:./backend/ai-service/Dockerfile"
  "frontend:./frontend:./frontend/Dockerfile"
  "demo-seeder:.:./docker/seeder/Dockerfile"
)

if [ "${LOAD}" = true ]; then
  # Single-platform local load works directly with default/desktop-linux docker driver
  BUILDER_ARGS=()
elif docker info --format '{{.DriverStatus}}' 2>/dev/null | grep -qi "containerd"; then
  # Native containerd image store (Docker Desktop / modern Engine) supports multi-arch directly
  BUILDER_ARGS=()
else
  # Classic overlay2 Docker Engine requires docker-container driver for multi-arch builds
  if ! docker buildx inspect staplus-multiarch >/dev/null 2>&1; then
    docker buildx create --name staplus-multiarch --driver docker-container --bootstrap
  fi
  BUILDER_ARGS=(--builder staplus-multiarch)
fi

cd "${ROOT_DIR}"
[ -n "${MANIFEST_OUT}" ] && : > "${MANIFEST_OUT}"

for entry in "${SERVICES[@]}"; do
  IFS=':' read -r name ctx df <<< "${entry}"
  img_ver="${IMAGE_PREFIX}${name}:${TAG}"
  img_sha="${IMAGE_PREFIX}${name}:sha-${GIT_SHA}"

  echo "============================================================"
  echo "[buildx] Building ${img_ver} (${PLATFORMS}) [push=${PUSH}, load=${LOAD}]"
  echo "============================================================"

  BUILD_ARGS=(
    --platform "${PLATFORMS}"
    -f "${df}"
    --build-arg "APP_VERSION=${TAG}"
    --build-arg "GIT_SHA=${GIT_SHA}"
    --build-arg "BUILD_DATE=${BUILD_DATE}"
    -t "${img_ver}"
    -t "${img_sha}"
  )

  if [ "${PUSH}" = true ]; then
    docker buildx build ${BUILDER_ARGS[@]+"${BUILDER_ARGS[@]}"} "${BUILD_ARGS[@]}" --push "${ctx}"
  elif [ "${LOAD}" = true ]; then
    docker buildx build "${BUILD_ARGS[@]}" --load "${ctx}"
  else
    # Multi-arch build validation into local containerd / BuildKit cache without pushing to GHCR
    docker buildx build ${BUILDER_ARGS[@]+"${BUILDER_ARGS[@]}"} "${BUILD_ARGS[@]}" "${ctx}"
  fi

  if [ -n "${MANIFEST_OUT}" ]; then
    echo "${img_ver} (sha-${GIT_SHA}) [${PLATFORMS}]" >> "${MANIFEST_OUT}"
  fi
done

echo ""
echo "[buildx] Completed all ${#SERVICES[@]} STAPlus CRM images (tag=${TAG}, sha=${GIT_SHA}, platforms=${PLATFORMS})."
