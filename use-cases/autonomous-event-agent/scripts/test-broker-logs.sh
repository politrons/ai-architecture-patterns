#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

python="${PROJECT_ROOT}/../../.venv/bin/python"
base_url="${LOKI_BASE_URL:-http://127.0.0.1:3100}"
query='{job="kafka"} |= "InvalidReceiveException"'
pid_file="${PROJECT_ROOT}/data/docker-log-shipper.pid"
observability_started_here=true

loki_running="$(docker inspect -f '{{.State.Running}}' kafka-watchmen-loki 2>/dev/null || true)"
if [[ "${loki_running}" == "true" && -f "${pid_file}" ]]; then
  shipper_pid="$(<"${pid_file}")"
  if [[ "${shipper_pid}" =~ ^[0-9]+$ ]] && kill -0 "${shipper_pid}" 2>/dev/null; then
    observability_started_here=false
  fi
fi

cleanup() {
  if [[ "${observability_started_here}" == "true" \
    && "${KEEP_OBSERVABILITY_RUNNING:-false}" != "true" ]]; then
    "${PROJECT_ROOT}/scripts/stop-observability.sh"
  fi
}
trap cleanup EXIT

"${PROJECT_ROOT}/scripts/start-observability.sh"
export LOKI_ENABLED=true

"${PROJECT_ROOT}/scripts/reset-watchmen-state.sh"
"${python}" -c 'from kafka_watchmen.kafka_mcp import scan_once, close_consumer; scan_once(); close_consumer()'
"${PROJECT_ROOT}/scripts/force-broker-network-error.sh"

found=false
for _ in {1..30}; do
  response="$(curl -fsSG "${base_url%/}/loki/api/v1/query_range" \
    --data-urlencode "query=${query}" \
    --data-urlencode "since=2m" \
    --data-urlencode "limit=10")"
  if [[ "${response}" == *"InvalidReceiveException"* ]]; then
    found=true
    break
  fi
  sleep 1
done

if [[ "${found}" != "true" ]]; then
  echo "The broker error did not reach Loki within 30 seconds." >&2
  exit 1
fi

echo "Broker error found in Loki; running the autonomous alert tick."
"${PROJECT_ROOT}/scripts/run-once.sh"
