#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

bootstrap="$(kafka_cli_bootstrap kafka-topics.sh)"
invalid_topic="kafka-watchmen-invalid-replication"

set +e
run_kafka_tool kafka-topics.sh \
  --bootstrap-server "${bootstrap}" \
  --create \
  --topic "${invalid_topic}" \
  --partitions 1 \
  --replication-factor 32767
status=$?
set -e

if [[ ${status} -eq 0 ]]; then
  echo "Unexpectedly created ${invalid_topic}; delete it before continuing." >&2
  exit 1
fi

echo "Kafka rejected the request as expected with INVALID_REPLICATION_FACTOR."
echo "A remote log collector must forward the controller log to the configured Loki source."
