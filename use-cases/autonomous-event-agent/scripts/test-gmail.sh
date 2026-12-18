#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

python="${PROJECT_ROOT}/../../.venv/bin/python"
if [[ ! -x "${python}" ]]; then
  echo "Missing .venv at the repository root. Run: scripts/setup_all.sh from the repository root" >&2
  exit 1
fi

cd "${PROJECT_ROOT}"
exec "${python}" tests/smoke_test_email.py
