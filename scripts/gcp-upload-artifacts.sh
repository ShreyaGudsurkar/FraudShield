#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUCKET="${1:?Usage: $0 BUCKET_NAME}"

echo "Uploading models/ to gs://${BUCKET}/models ..."
gsutil -m rsync -r "${ROOT}/models" "gs://${BUCKET}/models"

if [ -d "${ROOT}/data" ]; then
  echo "Uploading replay CSVs to gs://${BUCKET}/data ..."
  gsutil cp "${ROOT}/data/fraudTest.csv" "gs://${BUCKET}/data/" 2>/dev/null || true
  gsutil cp "${ROOT}/data/paysim_sample.csv" "gs://${BUCKET}/data/" 2>/dev/null || true
  if [ -f "${ROOT}/data/paysim.csv" ]; then
    echo "Uploading full PaySim dataset (~471MB, ~6.36M rows) ..."
    gsutil cp "${ROOT}/data/paysim.csv" "gs://${BUCKET}/data/"
  fi
fi

echo "Artifacts uploaded to gs://${BUCKET}"
