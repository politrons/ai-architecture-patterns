# Optional local Langfuse

Skip this directory if you have a Langfuse project. Otherwise, start Docker Desktop and run these commands from `patterns/langfuse/infrastructure`.

```bash
test -f .env || cp .env.example .env
docker compose up -d --wait
test -f ../.env || cp ../.env.example ../.env
```

Open [Langfuse](http://localhost:3000) with the demo login from `infrastructure/.env`. These public example credentials are for local testing only. The first launch creates the *Library agent* project, user and key pair through `LANGFUSE_INIT_*`.

All three examples read `../.env`. Its sample keys match this local demo. If you have an existing application configuration, check the target URL and project keys before running [an example](../README.md#run). The initialization settings apply on first startup.

| Service | Role |
| --- | --- |
| `langfuse-web` | UI and public API for prompts and traces. |
| `langfuse-worker` | Processes the queued events and writes them to ClickHouse. |
| `postgres` | Projects, API keys, prompt versions and labels. |
| `clickhouse` | Traces, observations and scores. The UI and the API read them here. |
| `redis` | Queue between web and worker. |
| `minio` | S3-compatible storage for the raw events. |

Only the UI (`127.0.0.1:3000`) and MinIO (`127.0.0.1:9090`) are published on the host.

The web service saves events in MinIO and queues work in Redis. The worker writes observations to ClickHouse, so the UI can take a few seconds to catch up after the SDK flushes.

Run `docker compose down` from this directory to stop the services and keep the named volumes.
