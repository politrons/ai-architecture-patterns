# Observability: FAQ

## Why Langfuse and not LangSmith, Phoenix or plain OpenTelemetry?

Langfuse is open source under the MIT licence, self-hosts for free with Docker Compose and has an official LangChain integration. LangSmith is LangChain's own backend and integrates best, but it is proprietary and self-hosting requires an enterprise licence. Phoenix uses the Elastic License 2.0. Plain OpenTelemetry with Jaeger shows timings, but not LLM concepts such as prompts, tokens, cost, sessions or scores. Langfuse's SDK is built on OpenTelemetry, so its spans can also go to an existing OpenTelemetry pipeline.

## Do prompts and retrieved documents end up in the traces?

Yes. Every observation stores its input and output, so a trace holds the question, the retrieved passages and the answer. Treat Langfuse as a store of production data: self-host it where the data may live, restrict access by project, and set a retention period. To hide personal data, pass a `mask` function to the `Langfuse` client; it runs on every input and output before export, for example replacing email addresses with `<email>`.

## Does tracing slow the agent down?

Barely. The handler only records events in memory, and the SDK sends them in batches from a background thread. The cost is memory and network, not waiting time. With very high traffic, `sample_rate=0.1` keeps 10% of the traces (1 in 10), chosen per trace so that a kept trace is always complete.

## Why do the embedding calls not appear in the trace?

LangChain emits callback events for models, chains, tools and retrievers, but not for embedding calls. The query embedding is part of the retriever observation's latency. To see it separately, wrap the call in an observation with the Langfuse decorator `@observe`.

## How do you follow one request across several services?

Propagate the trace context. Langfuse uses OpenTelemetry trace IDs, so a service can pass the W3C `traceparent` header to the next one, or create its handler with `CallbackHandler(trace_context={"trace_id": ...})`. The observations of both services then appear in one trace.

## How do you get cost for a model?

Langfuse multiplies the token counts by the price in its model table, which already includes the common hosted models. For any other model, add its price under **Project Settings > Models**. Qwen runs locally, so this module shows no cost. At $2 per million input tokens, a question with 1,500 input tokens costs 1,500 × 2 / 1,000,000 = $0.003.

## How do scores turn into evaluation?

A score is a named value on a trace, given by code, by a user or by an LLM judge. Averages per score show trends: 18 helpful answers out of 20 rated is 18 / 20 = 90%. Traces with low scores become test cases: add them to a Langfuse dataset and run every new prompt or model against it before release.

## What does running Langfuse in production involve?

The same six services, sized for the load. ClickHouse holds traces, observations and scores and grows fastest, so it needs disk and a retention policy. PostgreSQL holds users, projects and keys. Redis queues the events between web and worker, and S3-compatible storage keeps the raw events. Run several web and worker instances behind a load balancer, put the UI behind the company login, and back up PostgreSQL and ClickHouse.
