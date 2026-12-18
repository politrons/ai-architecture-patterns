#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

bootstrap="$(kafka_cli_bootstrap kafka-console-producer.sh)"
timestamp="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
payload="{\"level\":\"ERROR\",\"service\":\"watchmen-lab\",\"message\":\"forced processing failure\",\"timestamp\":\"${timestamp}\"}"

printf '%s\n' "${payload}" | run_kafka_tool kafka-console-producer.sh \
  --bootstrap-server "${bootstrap}" \
  --topic "${KAFKA_TOPIC}"

echo "Produced one detectable ERROR record to ${KAFKA_TOPIC}."
