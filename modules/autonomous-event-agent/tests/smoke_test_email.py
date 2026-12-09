from __future__ import annotations

import json

from kafka_watchmen.detection import make_alert
from kafka_watchmen.mail_mcp import send_alert_email


def main() -> None:
    alert = make_alert(
        source="gmail-smoke-test",
        category="configuration-test",
        severity="error",
        title="Kafka Watchmen Gmail test",
        detail="SMTP configuration is able to deliver Kafka Watchmen alerts.",
    )
    result = send_alert_email(
        [alert],
        subject="[Kafka Watchmen] Gmail configuration test",
    )
    print(json.dumps(result, indent=2))
    if not result.get("sent"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
