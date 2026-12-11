#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
temporary_directory=""

cleanup() {
  if [[ -n "${temporary_directory}" && -d "${temporary_directory}" ]]; then
    rm -rf -- "${temporary_directory}"
  fi
}
trap cleanup EXIT

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Required macOS command not found: $1" >&2
    exit 1
  fi
}

render_svg() {
  local name="$1"
  local width="$2"
  local height="$3"
  local svg="${PROJECT_ROOT}/docs/${name}.svg"
  local png="${PROJECT_ROOT}/docs/${name}.png"
  local offset_y=$(((width - height) / 2))

  temporary_directory="$(mktemp -d)"
  local wrapper="${temporary_directory}/preview.svg"
  local rendered="${temporary_directory}/preview.svg.png"
  local svg_uri="file://${svg// /%20}"

  printf '%s\n' \
    "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"${width}\" height=\"${width}\" viewBox=\"0 0 ${width} ${width}\">" \
    "  <rect width=\"${width}\" height=\"${width}\" fill=\"#f5f7f9\"/>" \
    "  <image href=\"${svg_uri}\" x=\"0\" y=\"${offset_y}\" width=\"${width}\" height=\"${height}\"/>" \
    "</svg>" >"${wrapper}"

  qlmanage -t -s "${width}" -o "${temporary_directory}" "${wrapper}" >/dev/null
  sips -c "${height}" "${width}" \
    --cropOffset "${offset_y}" 0 \
    "${rendered}" \
    --out "${png}" >/dev/null

  rm -rf -- "${temporary_directory}"
  temporary_directory=""
  echo "Rendered docs/${name}.png (${width}x${height})"
}

require_command qlmanage
require_command sips

render_svg "kafka-watchmen-flows" 1600 1260
render_svg "kafka-watchmen-agent-internals" 1600 1570
render_svg "kafka-watchmen-mcp-io-flow" 2000 1660
render_svg "architecture-flow" 1280 1146
