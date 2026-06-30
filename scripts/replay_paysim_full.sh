#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

if [ ! -f data/paysim.csv ]; then
  echo "Missing data/paysim.csv (~6.36M rows). Download PaySim from Kaggle first." >&2
  exit 1
fi

echo "Starting full PaySim replay (~6.36M rows) to Kafka..."
echo "Ensure the stack is running: docker compose up -d"
echo

python -m src.producer.paysim_producer \
  --full \
  --speed batch \
  --bootstrap-servers "${KAFKA_BOOTSTRAP_SERVERS:-localhost:9092}"
