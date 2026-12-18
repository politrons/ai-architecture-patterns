#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -f "${PROJECT_ROOT}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_ROOT}/.env"
  set +a
fi

KAFKA_BOOTSTRAP_SERVERS="${KAFKA_BOOTSTRAP_SERVERS:-localhost:9092}"
KAFKA_CONTAINER_BOOTSTRAP_SERVERS="${KAFKA_CONTAINER_BOOTSTRAP_SERVERS:-localhost:9092}"
KAFKA_TOPIC="${KAFKA_TOPIC:-kafka-watchmen-test}"
KAFKA_WATCHMEN_MODEL="${KAFKA_WATCHMEN_MODEL:-generic.orcarouter/Qwen3.8-27B-Uncensored:latest}"
OLLAMA_MODEL="${KAFKA_WATCHMEN_MODEL#generic.}"

stop_ollama_model() {
  if command -v ollama >/dev/null 2>&1; then
    ollama stop "${OLLAMA_MODEL}" >/dev/null 2>&1 || true
  fi
}

host_kafka_tool() {
  local tool="$1"
  if command -v "${tool}" >/dev/null 2>&1; then
    command -v "${tool}"
    return
  fi
  command -v "${tool%.sh}" 2>/dev/null || true
}

kafka_container() {
  if [[ -n "${KAFKA_CONTAINER:-}" ]]; then
    printf '%s\n' "${KAFKA_CONTAINER}"
    return
  fi

  docker ps --filter "publish=9092" --format '{{.Names}}' | head -n 1
}

kafka_cli_bootstrap() {
  local tool="$1"
  if [[ -n "$(host_kafka_tool "${tool}")" ]]; then
    printf '%s\n' "${KAFKA_BOOTSTRAP_SERVERS}"
  else
    printf '%s\n' "${KAFKA_CONTAINER_BOOTSTRAP_SERVERS}"
  fi
}

run_kafka_tool() {
  local tool="$1"
  shift

  local host_tool
  host_tool="$(host_kafka_tool "${tool}")"
  if [[ -n "${host_tool}" ]]; then
    "${host_tool}" "$@"
    return
  fi

  local container
  container="$(kafka_container)"
  if [[ -z "${container}" ]]; then
    echo "Kafka CLI not found and no Docker container publishes port 9092." >&2
    exit 1
  fi
  docker exec -i "${container}" "/opt/kafka/bin/${tool}" "$@"
}
