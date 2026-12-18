#!/usr/bin/env bash
# Install the whole repository:
#   - one Python environment for every module: .venv at the repository root (Python 3.14),
#     built from requirements.txt and requirements-local.txt;
#   - the Node dependencies of each module that has a package.json;
#   - a .env from .env.example where a module has one and no .env yet.
#
#   scripts/setup_all.sh                  # everything
#   PULL_MODELS=1 scripts/setup_all.sh    # also pull the Ollama models
#
# Requires uv, Node 22.22+ and npm. Not installed here: confidence-router's MLX model
# (use-cases/confidence-router/scripts/setup_openjev.sh) and the Java modules (JDK 17+, Maven).
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PATTERNS="$ROOT/patterns"
USE_CASES="$ROOT/use-cases"
CATALOG="$PATTERNS/mcp-agents-catalog"
PYTHON_VERSION="${PYTHON_VERSION:-3.14}"
FAILED=()

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing '$1'. $2" >&2; exit 1; }; }
need uv "Install it with: brew install uv"
need node "Install Node 22.22+ (24 LTS recommended), for example: brew install node"
need npm "npm comes with Node."

step() { echo; echo "==> $1"; }

step "Python $PYTHON_VERSION environment in .venv (all modules)"
# --clear rebuilds it, so packages installed by hand or by the IDE cannot shadow the right ones.
if (cd "$ROOT" && uv venv -q --clear --python "$PYTHON_VERSION" .venv \
    && uv pip install -p .venv -r requirements.txt -r requirements-local.txt); then :; else FAILED+=("python"); fi

npm_install() { # directory
  if [[ -f "$1/package-lock.json" ]]; then
    # npm 11 is needed for some lock files (adversarial-testing was written with it).
    (cd "$1" && npx -y npm@11 ci --no-audit --no-fund)
  else
    (cd "$1" && npm install --no-audit --no-fund)
  fi
}
for dir in "$USE_CASES/adversarial-testing" "$USE_CASES/coding-agent" "$CATALOG"/mcp_*_agent; do
  [[ -f "$dir/package.json" ]] || continue
  step "npm: ${dir#$ROOT/}"
  npm_install "$dir" || FAILED+=("npm:${dir#$ROOT/}")
done

step "Playwright Firefox (coding-agent, mcp_browser_agent)"
(cd "$USE_CASES/coding-agent" && npx -y playwright install firefox) || FAILED+=("playwright")

step ".env files"
for example in $(find "$PATTERNS" "$USE_CASES" -name .env.example -not -path "*/node_modules/*"); do
  dir="$(dirname "$example")"
  [[ -f "$dir/.env" ]] || { cp "$example" "$dir/.env"; echo "created ${dir#$ROOT/}/.env"; }
done
watchmen="$USE_CASES/autonomous-event-agent/config"
[[ -f "$watchmen/watchmen.yaml" ]] || cp "$watchmen/watchmen.example.yaml" "$watchmen/watchmen.yaml"

if [[ "${PULL_MODELS:-0}" == "1" ]]; then
  need ollama "Install Ollama from https://ollama.com/download"
  for model in llama3.1:8b llama3.2:3b nomic-embed-text qwen3.5:latest qwen3-coder:30b gemma4:31b; do
    step "ollama pull $model"; ollama pull "$model" || FAILED+=("ollama:$model")
  done
fi

echo
echo "Not installed by this script:"
echo "  confidence-router model: bash use-cases/confidence-router/scripts/setup_openjev.sh (about 15 GB, Apple Silicon)"
echo "  java: JDK 17+ and Maven, then: cd java && mvn -q test"
if [[ ${#FAILED[@]} -gt 0 ]]; then echo "Failed: ${FAILED[*]}"; exit 1; fi
echo "Done. Activate the environment with: source .venv/bin/activate"
