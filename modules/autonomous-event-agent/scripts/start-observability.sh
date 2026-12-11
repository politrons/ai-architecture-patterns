#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

compose_file="${PROJECT_ROOT}/observability/compose.yaml"
loki_url="${LOKI_BASE_URL:-http://127.0.0.1:3100}"
pid_file="${PROJECT_ROOT}/data/docker-log-shipper.pid"
shipper_log="${PROJECT_ROOT}/data/docker-log-shipper.log"
python="${PROJECT_ROOT}/../../.venv/bin/python"

docker compose -f "${compose_file}" up -d

for _ in {1..30}; do
  if curl -fsS "${loki_url%/}/ready" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

if ! curl -fsS "${loki_url%/}/ready" >/dev/null; then
  echo "Loki did not become ready within 30 seconds." >&2
  exit 1
fi

mkdir -p "${PROJECT_ROOT}/data"
if [[ -f "${pid_file}" ]]; then
  existing_pid="$(<"${pid_file}")"
  if [[ "${existing_pid}" =~ ^[0-9]+$ ]] && kill -0 "${existing_pid}" 2>/dev/null; then
    echo "Docker log shipper is already running with PID ${existing_pid}."
    exit 0
  fi
  rm -f "${pid_file}"
fi

nohup "${python}" -m kafka_watchmen.docker_log_shipper \
  --container "${KAFKA_CONTAINER:-kafence-kafka}" \
  --loki-url "${loki_url}" \
  --cluster "local-poc" \
  >"${shipper_log}" 2>&1 &
shipper_pid=$!
printf '%s\n' "${shipper_pid}" >"${pid_file}"
sleep 1

if ! kill -0 "${shipper_pid}" 2>/dev/null; then
  echo "Docker log shipper failed to start. See ${shipper_log}." >&2
  exit 1
fi

echo "Loki ready at ${loki_url}; Kafka log shipper PID ${shipper_pid}."
