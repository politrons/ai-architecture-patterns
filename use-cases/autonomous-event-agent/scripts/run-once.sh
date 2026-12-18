#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

python="${PROJECT_ROOT}/../../.venv/bin/python"
if [[ ! -x "${python}" ]]; then
  echo "Missing .venv at the repository root. Run: scripts/setup_all.sh from the repository root" >&2
  exit 1
fi

export KAFKA_WATCHMEN_PYTHON="${python}"
cd "${PROJECT_ROOT}"

cleanup() {
  if [[ "${KEEP_OLLAMA_LOADED:-false}" != "true" ]]; then
    stop_ollama_model
  fi
}
trap cleanup EXIT

"${python}" -m kafka_watchmen.app --once "$@"
