#!/usr/bin/env bash
set -euo pipefail

BOOTSTRAP_SERVER="${KAFKA_BOOTSTRAP_SERVERS:-localhost:9092}"
TOPICS=(
  "transactions.raw"
  "transactions.scored"
  "fraud.alerts"
  "fraud.dead-letter"
)

for topic in "${TOPICS[@]}"; do
  docker exec fraudshield-kafka /opt/kafka/bin/kafka-topics.sh \
    --bootstrap-server "${BOOTSTRAP_SERVER}" \
    --create \
    --if-not-exists \
    --topic "${topic}" \
    --partitions 3 \
    --replication-factor 1
  echo "Ensured topic: ${topic}"
done
