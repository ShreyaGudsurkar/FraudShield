#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VM_NAME="${1:?Usage: $0 VM_NAME [ZONE]}"
ZONE="${2:-us-central1-a}"

echo "Syncing project to ${VM_NAME} (excluding .venv, git, large paysim files) ..."
gcloud compute scp --recurse \
  --zone "${ZONE}" \
  --compress \
  "${ROOT}/docker-compose.yml" \
  "${ROOT}/docker-compose.gcp.yml" \
  "${ROOT}/docker" \
  "${ROOT}/src" \
  "${ROOT}/dashboard" \
  "${ROOT}/database" \
  "${ROOT}/scripts" \
  "${ROOT}/requirements.txt" \
  "${ROOT}/requirements-flink.txt" \
  "${VM_NAME}:/tmp/fraudshield-sync"

gcloud compute ssh "${VM_NAME}" --zone "${ZONE}" --command \
  "sudo mkdir -p /opt/fraudshield && sudo rsync -a /tmp/fraudshield-sync/ /opt/fraudshield/ && sudo chown -R \$(whoami):\$(whoami) /opt/fraudshield && sudo rm -rf /tmp/fraudshield-sync"

echo "Code synced to /opt/fraudshield on ${VM_NAME}"
