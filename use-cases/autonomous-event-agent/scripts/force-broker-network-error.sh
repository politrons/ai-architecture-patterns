#!/usr/bin/env bash

set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_kafka.sh"

python="${PROJECT_ROOT}/../../.venv/bin/python"
if [[ ! -x "${python}" ]]; then
  echo "Missing .venv at the repository root. Run: scripts/setup_all.sh from the repository root" >&2
  exit 1
fi

"${python}" -c 'import socket, sys; host, port = sys.argv[1].split(",", 1)[0].rsplit(":", 1); connection = socket.create_connection((host, int(port)), 3); connection.sendall((-1).to_bytes(4, "big", signed=True)); connection.close()' "${KAFKA_BOOTSTRAP_SERVERS}"

echo "Sent an invalid Kafka frame; the broker should log InvalidReceiveException."
