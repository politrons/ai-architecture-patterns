#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

query="${1:-}"
if [[ -z "${query}" ]]; then
  query='{job="kafka"}'
fi
base_url="${LOKI_BASE_URL:-http://127.0.0.1:3100}"

curl -fsSG "${base_url%/}/loki/api/v1/query_range" \
  --data-urlencode "query=${query}" \
  --data-urlencode "since=5m" \
  --data-urlencode "limit=20" \
  --data-urlencode "direction=backward"
printf '\n'
