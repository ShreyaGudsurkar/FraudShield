#!/usr/bin/env bash
set -euo pipefail

CONNECTOR_JAR="${FLINK_KAFKA_CONNECTOR_JAR:-/opt/flink/lib/flink-connector-kafka-3.2.0-1.18.jar}"
JOB_FILE="/opt/fraudshield/src/flink/fraud_stream_job.py"

if [ -n "${FLINK_JOBMANAGER_HOST:-}" ]; then
  JOB_MANAGER="${FLINK_JOBMANAGER_HOST}"
elif getent hosts flink-jobmanager >/dev/null 2>&1; then
  JOB_MANAGER="flink-jobmanager:8081"
else
  echo "ERROR: This script must run inside the Docker network." >&2
  echo "From your project root on the host, run instead:" >&2
  echo "  docker compose run --rm flink-job-submitter" >&2
  exit 1
fi

echo "Waiting for Flink JobManager at ${JOB_MANAGER}..."
ready=0
for attempt in $(seq 1 60); do
  if curl -sf "http://${JOB_MANAGER}/overview" >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done

if [ "${ready}" -ne 1 ]; then
  echo "ERROR: Flink JobManager did not become ready at ${JOB_MANAGER}." >&2
  echo "Start the stack with: docker compose up -d flink-jobmanager flink-taskmanager" >&2
  exit 1
fi

echo "Submitting Flink fraud streaming job..."
/opt/flink/bin/flink run \
  -d \
  -m "${JOB_MANAGER}" \
  -py "${JOB_FILE}" \
  --jarfile "${CONNECTOR_JAR}" \
  --jarfile /opt/flink/lib/flink-connector-base-1.18.1.jar \
  --jarfile /opt/flink/lib/kafka-clients-3.4.0.jar

echo "Flink job submitted in detached mode."
