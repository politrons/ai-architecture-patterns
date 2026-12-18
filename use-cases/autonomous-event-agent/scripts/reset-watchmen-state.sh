#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
state_file="${PROJECT_ROOT}/data/watchmen-state.json"

rm -f "${state_file}"
echo "Removed Watchmen cache and alert cooldown state: ${state_file}"
