# LangGraph

Each example isolates one way to control execution in a graph.

| Pattern | What to look for |
| --- | --- |
| [Conditional routing](conditional-routing/README.md) | Qwen classifies a library question. LangGraph reads the topic from state and runs one answer node. |
| [Parallel execution](parallel-execution/README.md) | Two translation nodes run in the same step. A third node waits for both and combines their results. |
| [Cyclic workflows](cyclic-workflows/README.md) | Revisit the same node until every pending update to a library notice has been applied. |
| [Subgraphs](subgraphs/README.md) | A parent graph uses a compiled translation workflow as one node. |
| [Map-reduce](map-reduce/README.md) | Send one task per notice and merge the summaries into a digest. |
| [Time travel](time-travel/README.md) | Fork a checkpoint and rerun only the last step with a different closing time. |
