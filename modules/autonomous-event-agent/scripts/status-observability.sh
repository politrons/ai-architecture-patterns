#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

docker compose -f "${PROJECT_ROOT}/observability/compose.yaml" ps

pid_file="${PROJECT_ROOT}/data/docker-log-shipper.pid"
if [[ -f "${pid_file}" ]] && kill -0 "$(<"${pid_file}")" 2>/dev/null; then
  echo "Docker log shipper is running with PID $(<"${pid_file}")."
else
  echo "Docker log shipper is not running."
fi

curl -fsS "${LOKI_BASE_URL:-http://127.0.0.1:3100}/ready"
