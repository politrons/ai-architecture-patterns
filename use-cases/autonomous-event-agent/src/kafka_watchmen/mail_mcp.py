from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from typing import Any

from fastmcp import FastMCP

from .config import EmailConfig, load_config


mcp = FastMCP(
    "Kafka Watchmen Mail",
    instructions="Send email alerts for Kafka Watchmen incidents through SMTP.",
)


@mcp.tool()
def send_alert_email(
    alerts: list[dict[str, Any]],
    subject: str | None = None,
    body: str | None = None,
    config_path: str | None = None,
) -> dict[str, Any]:
    """Send one email describing Kafka Watchmen alerts."""
    config = load_config(config_path).email
    if not config.enabled:
        return {
            "ok": True,
            "sent": False,
            "reason": "email.disabled",
            "to_addresses": list(config.to_addresses),
        }

    if not config.to_addresses:
        return {"ok": False, "sent": False, "reason": "email.to_addresses missing"}

    if config.smtp_host.lower() == "smtp.gmail.com":
        if not config.username:
            return {"ok": False, "sent": False, "reason": "SMTP_USERNAME missing"}
        if not config.password:
            return {
                "ok": False,
                "sent": False,
                "reason": "SMTP_PASSWORD app password missing",
            }
        if not config.from_address:
            return {"ok": False, "sent": False, "reason": "email.from_address missing"}

    email_subject = subject or _subject(alerts)
    email_body = body or _format_alerts(alerts)
    try:
        return _send(config, email_subject, email_body)
    except Exception as exc:
        return {"ok": False, "sent": False, "reason": str(exc)}


def main() -> None:
    """Run the Mail MCP server over stdio."""
    mcp.run(transport="stdio", show_banner=False)


def _format_alerts(alerts: list[dict[str, Any]]) -> str:
    if not alerts:
        return "No alerts were provided."

    lines: list[str] = []
    for index, alert in enumerate(alerts, start=1):
        metadata = alert.get("metadata") or {}
        topic = metadata.get("topic")
        path = metadata.get("path")
        location = topic or path or alert.get("source", "unknown")
        lines.extend(
            [
                f"{index}. [{alert.get('severity', 'error')}] {alert.get('title', 'Kafka alert')}",
                f"   source: {alert.get('source', 'unknown')} ({alert.get('category', 'unknown')})",
                f"   location: {location}",
                f"   detail: {alert.get('detail', '')}",
                f"   observed_at: {alert.get('observed_at', '')}",
                "",
            ]
        )
    return "\n".join(lines).strip()


def _subject(alerts: list[dict[str, Any]]) -> str:
    if not alerts:
        return "[Kafka Watchmen] Kafka alert"
    severities = {str(alert.get("severity", "error")) for alert in alerts}
    severity = "critical" if "critical" in severities else "error"
    return f"[Kafka Watchmen] {len(alerts)} {severity} Kafka alert(s)"


def _send(config: EmailConfig, subject: str, body: str) -> dict[str, Any]:
    message = EmailMessage()
    message["From"] = config.from_address
    message["To"] = ", ".join(config.to_addresses)
    message["Subject"] = subject
    message.set_content(body)

    tls_context = ssl.create_default_context()
    if config.use_ssl:
        smtp_connection = smtplib.SMTP_SSL(
            config.smtp_host,
            config.smtp_port,
            timeout=config.timeout_seconds,
            context=tls_context,
        )
    else:
        smtp_connection = smtplib.SMTP(
            config.smtp_host,
            config.smtp_port,
            timeout=config.timeout_seconds,
        )

    with smtp_connection as smtp:
        if config.use_tls:
            smtp.starttls(context=tls_context)
        if config.username or config.password:
            smtp.login(config.username, config.password)
        smtp.send_message(message)

    return {
        "ok": True,
        "sent": True,
        "to_addresses": list(config.to_addresses),
        "subject": subject,
    }


if __name__ == "__main__":
    main()
