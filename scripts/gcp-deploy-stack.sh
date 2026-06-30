#!/usr/bin/env bash
set -euo pipefail

VM_NAME="${1:?Usage: $0 VM_NAME [ZONE] [GCS_BUCKET]}"
ZONE="${2:-us-central1-a}"
BUCKET="${3:-}"

REMOTE_SCRIPT="set -euo pipefail
cd /opt/fraudshield

if [ -n '${BUCKET}' ]; then
  sudo mkdir -p /opt/fraudshield/models /opt/fraudshield/data
  sudo chown -R \$(whoami):\$(whoami) /opt/fraudshield/models /opt/fraudshield/data
  gsutil -m rsync -r gs://${BUCKET}/models /opt/fraudshield/models || true
  gsutil -m rsync -r gs://${BUCKET}/data /opt/fraudshield/data || true
fi

EXTERNAL_IP=\$(curl -sf -H 'Metadata-Flavor: Google' \
  http://metadata.google.internal/computeMetadata/v1/instance/network-interfaces/0/access-configs/0/external-ip)
echo \"EXTERNAL_IP=\${EXTERNAL_IP}\" | sudo tee /opt/fraudshield/.env.gcp >/dev/null

sudo docker compose --env-file .env.gcp \
  -f docker-compose.yml \
  -f docker-compose.gcp.yml \
  up -d --build

echo 'Waiting for core services ...'
sleep 45

sudo docker compose --env-file .env.gcp \
  -f docker-compose.yml \
  -f docker-compose.gcp.yml \
  run --rm flink-job-submitter || true

sudo docker compose ps"

gcloud compute ssh "${VM_NAME}" --zone "${ZONE}" --command "${REMOTE_SCRIPT}"

IP="$(gcloud compute instances describe "${VM_NAME}" --zone "${ZONE}" --format='get(networkInterfaces[0].accessConfigs[0].natIP)')"
echo "Deploy complete."
echo "  Dashboard: http://${IP}:8501"
echo "  API:       http://${IP}:8001"
echo "  Flink UI:  http://${IP}:8081"
