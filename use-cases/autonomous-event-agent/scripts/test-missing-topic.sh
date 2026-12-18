#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
restored=false

restore_topics() {
  if [[ "${restored}" == "false" ]]; then
    echo "Restoring required topics..."
    "${SCRIPT_DIR}/restore-required-topics.sh"
    restored=true
  fi
}

cleanup() {
  restore_topics || true
}
trap cleanup EXIT

restore_topics
restored=false
"${SCRIPT_DIR}/reset-watchmen-state.sh"
"${SCRIPT_DIR}/delete-topic.sh"
"${SCRIPT_DIR}/run-once.sh"
restore_topics

trap - EXIT
echo "Missing-topic test completed; required topics are healthy again."
