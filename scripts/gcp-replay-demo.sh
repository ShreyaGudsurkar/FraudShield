#!/usr/bin/env bash
set -euo pipefail

VM_NAME="${1:?Usage: $0 VM_NAME [ZONE]}"
ZONE="${2:-us-central1-a}"

gcloud compute ssh "${VM_NAME}" --zone "${ZONE}" --command bash <<'REMOTE'
set -euo pipefail
cd /opt/fraudshield

run_producer() {
  sudo docker compose --env-file .env.gcp \
    -f docker-compose.yml \
    -f docker-compose.gcp.yml \
    run --rm --no-deps \
    -v /opt/fraudshield/data:/opt/fraudshield/data:ro \
    -e KAFKA_BOOTSTRAP_SERVERS=kafka:29092 \
    --entrypoint python \
    alert-consumer \
    "$@"
}

run_producer -m src.producer.transaction_producer --limit 50 --bootstrap-servers kafka:29092 --speed batch

if [ -f /opt/fraudshield/data/paysim_sample.csv ]; then
  run_producer -m src.producer.paysim_producer \
    --limit 50 \
    --bootstrap-servers kafka:29092 \
    --csv-path /opt/fraudshield/data/paysim_sample.csv \
    --speed batch
fi
REMOTE

echo "Replay complete on ${VM_NAME}"
