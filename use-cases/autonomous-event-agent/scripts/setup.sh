#!/usr/bin/env bash
# The repository uses one Python environment for every module (.venv at the repository
# root), so this module's setup is the repository setup.

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec "${PROJECT_ROOT}/../../scripts/setup_all.sh" "$@"
