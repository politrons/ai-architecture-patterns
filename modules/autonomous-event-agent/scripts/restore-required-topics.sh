#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

python="${PROJECT_ROOT}/../../.venv/bin/python"
if [[ ! -x "${python}" ]]; then
  echo "Missing .venv at the repository root. Run: scripts/setup_all.sh from the repository root" >&2
  exit 1
fi

bootstrap="$(kafka_cli_bootstrap kafka-topics.sh)"
restored=0

while IFS= read -r topic; do
  [[ -n "${topic}" ]] || continue
  run_kafka_tool kafka-topics.sh \
    --bootstrap-server "${bootstrap}" \
    --create \
    --if-not-exists \
    --topic "${topic}" \
    --partitions 1 \
    --replication-factor 1
  restored=$((restored + 1))
done < <("${python}" -c 'from kafka_watchmen.config import load_config; print("\n".join(load_config().kafka.required_topics))')

echo "Required topics restored: ${restored}"
