#!/usr/bin/env bash
set -euo pipefail

# Loads all 14 STAPlus CRM Docker images from an offline bundle archive.
BUNDLE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARCHIVE="$(ls "${BUNDLE_DIR}"/staplus-images*.tar.gz 2>/dev/null | head -n 1 || true)"

if [ -z "${ARCHIVE}" ] || [ ! -f "${ARCHIVE}" ]; then
  echo "[ERROR] Image archive (staplus-images*.tar.gz) not found in ${BUNDLE_DIR}" >&2
  exit 1
fi

echo "[offline] Loading STAPlus CRM Docker images from ${ARCHIVE}..."
gunzip -c "${ARCHIVE}" | docker load
echo "[offline] All images loaded successfully!"
echo "[offline] Start offline with: bash scripts/start.sh --demo --offline"
