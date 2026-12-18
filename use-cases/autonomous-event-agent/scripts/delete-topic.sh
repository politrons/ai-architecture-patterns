#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

bootstrap="$(kafka_cli_bootstrap kafka-topics.sh)"
run_kafka_tool kafka-topics.sh \
  --bootstrap-server "${bootstrap}" \
  --delete \
  --if-exists \
  --topic "${KAFKA_TOPIC}"

echo "Deleted required topic: ${KAFKA_TOPIC}"
