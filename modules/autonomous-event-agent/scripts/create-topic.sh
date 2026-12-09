#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

bootstrap="$(kafka_cli_bootstrap kafka-topics.sh)"
run_kafka_tool kafka-topics.sh \
  --bootstrap-server "${bootstrap}" \
  --create \
  --if-not-exists \
  --topic "${KAFKA_TOPIC}" \
  --partitions 1 \
  --replication-factor 1

run_kafka_tool kafka-topics.sh \
  --bootstrap-server "${bootstrap}" \
  --describe \
  --topic "${KAFKA_TOPIC}"
