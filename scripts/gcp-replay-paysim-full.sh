#!/usr/bin/env bash
set -euo pipefail

VM_NAME="${1:?Usage: $0 VM_NAME [ZONE]}"
ZONE="${2:-us-central1-a}"

gcloud compute ssh "${VM_NAME}" --zone "${ZONE}" --command bash <<'REMOTE'
set -euo pipefail
cd /opt/fraudshield

if [ ! -f /opt/fraudshield/data/paysim.csv ]; then
  echo "Missing /opt/fraudshield/data/paysim.csv on VM." >&2
  echo "Upload it first: ./scripts/gcp-upload-artifacts.sh YOUR_BUCKET" >&2
  exit 1
fi

LOG="/opt/fraudshield/logs/paysim-full-replay.log"
mkdir -p /opt/fraudshield/logs

if pgrep -f "src.producer.paysim_producer --full" >/dev/null 2>&1; then
  echo "Full PaySim replay already running. Tail log with:"
  echo "  tail -f ${LOG}"
  exit 0
fi

nohup sudo docker compose --env-file .env.gcp \
  -f docker-compose.yml \
  -f docker-compose.gcp.yml \
  run --rm --no-deps \
  -v /opt/fraudshield/data:/opt/fraudshield/data:ro \
  -e KAFKA_BOOTSTRAP_SERVERS=kafka:29092 \
  --entrypoint python \
  alert-consumer \
  -m src.producer.paysim_producer \
  --full \
  --bootstrap-servers kafka:29092 \
  --speed batch \
  > "${LOG}" 2>&1 &

echo "Full PaySim replay started in background (~6.36M rows)."
echo "Tail log on VM with: tail -f ${LOG}"
REMOTE

echo "Replay job launched on ${VM_NAME}"
echo "Monitor progress:"
echo "  gcloud compute ssh ${VM_NAME} --zone ${ZONE} -- tail -f /opt/fraudshield/logs/paysim-full-replay.log"
