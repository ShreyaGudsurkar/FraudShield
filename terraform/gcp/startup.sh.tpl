#!/usr/bin/env bash
set -euo pipefail

LOG="/var/log/fraudshield-startup.log"
exec > >(tee -a "$LOG") 2>&1

echo "=== FraudShield VM startup $(date -u) ==="

apt-get update
apt-get install -y ca-certificates curl gnupg git rsync

if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
    $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

mkdir -p /opt/fraudshield/models /opt/fraudshield/data

EXTERNAL_IP="$(curl -sf -H 'Metadata-Flavor: Google' \
  http://metadata.google.internal/computeMetadata/v1/instance/network-interfaces/0/access-configs/0/external-ip)"
echo "EXTERNAL_IP=$${EXTERNAL_IP}" > /opt/fraudshield/.env.gcp

if command -v gsutil >/dev/null 2>&1; then
  gsutil -m rsync -r "gs://${bucket_name}/models" /opt/fraudshield/models/ || true
  gsutil -m rsync -r "gs://${bucket_name}/data" /opt/fraudshield/data/ || true
else
  echo "gsutil not available yet; sync artifacts later with gcp-upload-artifacts.sh"
fi

if [ -n "${repo_url}" ]; then
  if [ ! -d /opt/fraudshield/.git ]; then
    git clone --branch "${repo_branch}" --depth 1 "${repo_url}" /opt/fraudshield/repo-tmp
    rsync -a /opt/fraudshield/repo-tmp/ /opt/fraudshield/
    rm -rf /opt/fraudshield/repo-tmp
  fi
fi

chown -R root:root /opt/fraudshield

if [ "${auto_start_stack}" = "true" ] && [ -f /opt/fraudshield/docker-compose.yml ]; then
  cd /opt/fraudshield
  docker compose -f docker-compose.yml -f docker-compose.gcp.yml up -d --build
fi

echo "=== FraudShield startup complete $(date -u) ==="
