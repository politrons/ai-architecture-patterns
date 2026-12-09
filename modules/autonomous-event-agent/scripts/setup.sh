#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3.14}"

if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  echo "${PYTHON_BIN} is required (Python 3.13.5 through 3.14)." >&2
  exit 1
fi

cd "${PROJECT_ROOT}"
"${PYTHON_BIN}" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"

[[ -f config/watchmen.yaml ]] || cp config/watchmen.example.yaml config/watchmen.yaml
[[ -f .env ]] || cp .env.example .env

echo "Setup complete. Edit .env before enabling Gmail or Loki."
