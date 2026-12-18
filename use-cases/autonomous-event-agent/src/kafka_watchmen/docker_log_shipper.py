from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
import time
from typing import Any
from urllib.request import Request, urlopen


def _push_line(
    loki_url: str,
    line: str,
    labels: dict[str, str],
    timestamp_ns: int | None = None,
) -> None:
    payload = {
        "streams": [
            {
                "stream": labels,
                "values": [[str(timestamp_ns or time.time_ns()), line]],
            }
        ]
    }
    request = Request(
        f"{loki_url.rstrip('/')}/loki/api/v1/push",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=10):
        pass


def _send_with_retry(loki_url: str, line: str, labels: dict[str, str]) -> bool:
    for attempt in range(1, 4):
        try:
            _push_line(loki_url, line, labels)
            return True
        except Exception as exc:
            print(f"Loki push attempt {attempt} failed: {exc}", file=sys.stderr)
            time.sleep(attempt)
    return False


def ship(container: str, loki_url: str, cluster: str) -> int:
    process = subprocess.Popen(
        ["docker", "logs", "--follow", "--since", "1s", container],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    def stop(_signum: int, _frame: Any) -> None:
        process.terminate()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    labels = {"job": "kafka", "container": container, "cluster": cluster}

    assert process.stdout is not None
    for raw_line in process.stdout:
        line = raw_line.rstrip("\r\n")
        if line:
            _send_with_retry(loki_url, line, labels)

    return process.wait()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ship one Docker container log to Loki.")
    parser.add_argument("--container", required=True)
    parser.add_argument("--loki-url", required=True)
    parser.add_argument("--cluster", default="local-poc")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    raise SystemExit(ship(args.container, args.loki_url, args.cluster))


if __name__ == "__main__":
    main()
