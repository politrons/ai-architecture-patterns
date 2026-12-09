#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

pid_file="${PROJECT_ROOT}/data/docker-log-shipper.pid"
if [[ -f "${pid_file}" ]]; then
  shipper_pid="$(<"${pid_file}")"
  if [[ "${shipper_pid}" =~ ^[0-9]+$ ]]; then
    command_line="$(ps -p "${shipper_pid}" -o command= 2>/dev/null || true)"
    if [[ "${command_line}" == *"kafka_watchmen.docker_log_shipper"* ]]; then
      kill "${shipper_pid}"
      for _ in {1..10}; do
        kill -0 "${shipper_pid}" 2>/dev/null || break
        sleep 1
      done
    fi
  fi
  rm -f "${pid_file}"
fi

docker compose -f "${PROJECT_ROOT}/observability/compose.yaml" down
echo "Loki and the Kafka log shipper are stopped; Loki data is preserved."
