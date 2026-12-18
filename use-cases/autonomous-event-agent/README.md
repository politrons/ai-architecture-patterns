# Kafka Watchmen

Autonomous FastAgent service that monitors Kafka over the network and sends
incident email through a Mail MCP server. It is a background agent, not a chat.

## Architecture flow

[![Architecture flow](docs/architecture-flow.png)](docs/architecture-flow.svg)

[Editable SVG](docs/architecture-flow.svg). Technology and transport labels reflect this module's implementation.

## Architecture and flows

[![Kafka Watchmen application flows](docs/kafka-watchmen-flows.png)](docs/kafka-watchmen-flows.svg)

The source diagram is available at
[`docs/kafka-watchmen-flows.svg`](docs/kafka-watchmen-flows.svg).

### Agent internals

[![Kafka Watchmen agent internals](docs/kafka-watchmen-agent-internals.png)](docs/kafka-watchmen-agent-internals.svg)

This zoomed diagram shows how `.env`, `fast-agent.yaml`, and
`config/watchmen.yaml` are loaded; how Fast-Agent exposes the two allowed MCP
tools; and how one autonomous tick selects, invokes, and evaluates those tools.
Fast-Agent passes `KAFKA_WATCHMEN_CONFIG` to both independent MCP subprocesses;
each tool invocation calls `load_config()` and receives a fresh typed
`WatchmenConfig` built from the same YAML and environment values.
The source is available at
[`docs/kafka-watchmen-agent-internals.svg`](docs/kafka-watchmen-agent-internals.svg).

### MCP inputs and outputs

[![Kafka Watchmen MCP input and output flow](docs/kafka-watchmen-mcp-io-flow.png)](docs/kafka-watchmen-mcp-io-flow.svg)

The tools configured on the agent are independent capabilities, not an ordered
pipeline. Fast-Agent returns the complete Kafka `scan_result` to the model; when
alerts exist, the model creates a separate Mail MCP call whose `alerts` argument
is `scan_result["alerts"]`. The detailed data contracts are shown in
[`docs/kafka-watchmen-mcp-io-flow.svg`](docs/kafka-watchmen-mcp-io-flow.svg).

## Monitoring model

- Brokers, metadata, required topics, and records are inspected remotely through
  `bootstrap_servers` with `confluent-kafka`.
- Broker log files are not exposed by the Kafka protocol. In a distributed
  environment, Kafka hosts must send those logs to a central service. Watchmen
  supports Grafana Loki through its HTTP API.
- Local file paths remain optional for a same-host installation, but they are
  empty in the default configuration.

The initial lab configuration uses one topic, `kafka-watchmen-test`, both as the
consumed topic and the only required topic. Consumer-side topic autocreation is
disabled so deleting it remains observable as an incident.

## Gmail

Do not use the normal password for your Google account. Enable Google 2-Step
Verification and create a 16-digit App Password for Kafka Watchmen:

<https://support.google.com/accounts/answer/185833>

Gmail uses authenticated SMTP at `smtp.gmail.com:587` with STARTTLS. Put the
credentials only in `.env`:

```dotenv
SMTP_ENABLED=true
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=tu-cuenta@gmail.com
SMTP_PASSWORD=tu-password-de-aplicacion-de-16-caracteres
```

`SMTP_USERNAME` is also used as the sender. `email.to_addresses` in
`config/watchmen.yaml` controls the recipients. Both files are ignored by git.

## Setup

The module uses the repository-wide Python environment (`.venv` at the repository root, Python 3.14).

```bash
cd "/Users/politrons/development/ai-architecture-patterns/use-cases/autonomous-event-agent"
scripts/setup.sh
```

Then edit `.env` and `config/watchmen.yaml`. The configured Ollama model is the
already-installed `orcarouter/Qwen3.8-27B-Uncensored:latest`.

## Scripts

All repeatable lab commands are under `scripts/`:

```bash
scripts/create-topic.sh
scripts/list-topics.sh
scripts/delete-topic.sh
scripts/restore-required-topics.sh
scripts/test-missing-topic.sh
scripts/produce-error-message.sh
scripts/force-broker-log-error.sh
scripts/force-broker-network-error.sh
scripts/test-gmail.sh
scripts/start-observability.sh
scripts/status-observability.sh
scripts/query-loki.sh
scripts/test-broker-logs.sh
scripts/stop-observability.sh
scripts/reset-watchmen-state.sh
scripts/run-once.sh
scripts/run-watchmen.sh
scripts/render-diagrams.sh
```

The Kafka scripts first use host Kafka CLI tools when available. Otherwise they
use the container named by `KAFKA_CONTAINER`; this is only a local test adapter
and is not part of the Watchmen monitoring path.

After setting the Gmail App Password and `SMTP_ENABLED=true`, run the manual
integration test in `tests/smoke_test_email.py` through:

```bash
scripts/test-gmail.sh
```

## Topic tests

Run the complete missing-topic test with one command. It clears the alert
cooldown, deletes the required topic, runs one agent tick, sends the email, and
always restores every configured required topic before exiting:

```bash
scripts/test-missing-topic.sh
```

This test does not require `run-watchmen.sh` to be active. For normal continuous
operation, start Watchmen in the foreground:

```bash
scripts/start-observability.sh
scripts/run-watchmen.sh
```

Stop it with `Ctrl+C`. The runner closes Fast-Agent and unloads the Ollama model
from memory. Then use `scripts/stop-observability.sh` to stop Loki and the log
shipper. `run-once.sh` also unloads the model after each one-shot scan; set
`KEEP_OLLAMA_LOADED=true` only when faster repeated tests are more important than
memory usage.

To restore all required topics manually at any time:

```bash
scripts/restore-required-topics.sh
```

To test error payload detection while the continuous agent is active:

```bash
scripts/produce-error-message.sh
```

## Remote broker logs with Loki

Kafka does not expose its process logs through the Kafka protocol. The local POC
therefore uses this independent pipeline:

```text
kafence-kafka stdout/stderr
    -> host Docker log shipper
    -> Loki HTTP push API on localhost:3100
    -> Watchmen Loki query_range API
    -> deterministic detection
    -> Fast-Agent + Mail MCP
```

Kafka is not restarted or modified. Loki runs in its own container from
`observability/compose.yaml`; a small Python process reads only
`docker logs --follow` for `KAFKA_CONTAINER` and pushes each line to Loki with
the labels `job="kafka"`, `container="kafence-kafka"`, and
`cluster="local-poc"`.

Start the local observability pipeline and inspect it with:

```bash
scripts/start-observability.sh
scripts/status-observability.sh
scripts/query-loki.sh
```

`LOKI_BASE_URL=http://localhost:3100` works because both Watchmen and the
shipper run on the host. Port 3100 is bound only to `127.0.0.1`; another
container would use a shared Docker network and the Loki service name instead
of `localhost`.

The complete broker-log test initializes Watchmen's cursor, sends a harmless
invalid frame to Kafka, waits for `InvalidReceiveException` in Loki, and runs one
autonomous alert tick:

```bash
scripts/test-broker-logs.sh
```

This sends a real email with the current SMTP configuration. The malformed
connection is closed immediately and does not change topics or records. When the
test starts Loki itself, it also stops Loki and the shipper on exit; set
`KEEP_OBSERVABILITY_RUNNING=true` to keep them available for subsequent demo
steps. To run the individual steps:

```bash
scripts/force-broker-network-error.sh
scripts/query-loki.sh '{job="kafka"} |= "InvalidReceiveException"'
scripts/run-once.sh
```

Stop Loki and the shipper when the demo is finished. The Loki Docker volume is
preserved:

```bash
scripts/stop-observability.sh
```

For a remote or production deployment, run a collector such as Grafana Alloy,
Fluent Bit, or Filebeat on every broker host (or as a Kubernetes DaemonSet).
Configure it to read Kafka's stdout and its log files, then push to a central
Loki endpoint labelled with broker and cluster identity. Watchmen only needs
network access to that endpoint:

```dotenv
LOKI_ENABLED=true
LOKI_BASE_URL=https://loki.example.internal
LOKI_USERNAME=
LOKI_PASSWORD=
LOKI_BEARER_TOKEN=
LOKI_TENANT_ID=
```

Change `logs.loki.query` if your labels differ. Credentials and tenant headers
are optional; HTTPS certificate verification is enabled by default.

The current POC collector sees Docker `stdout/stderr`, but not files internal to
the Kafka container. For example, this command writes
`INVALID_REPLICATION_FACTOR` to Kafka's `controller.log`:

```bash
scripts/force-broker-log-error.sh
```

It is intentionally not used by `test-broker-logs.sh`. Detecting it requires the
production-style collector to mount/read Kafka's log directory and deliver that
file to Loki. In both cases Watchmen remains remote: it queries Loki and never
opens broker files or Docker directly.

## Validation

```bash
../../.venv/bin/python -m compileall src tests
PYTHONPATH=src ../../.venv/bin/python -m unittest discover -s tests
```
