# Human in the loop

Both examples put a human decision before an external action. Choose the example based on how long the approval needs to survive.

| Example | What you approve | Where the request waits | Stack |
| --- | --- | --- | --- |
| [Normal · Send an email](normal/README.md) | Recipient, subject and body | The running terminal session | FastAgent, Ollama, Gmail MCP |
| [Persisted · Write a file](persisted/README.md) | File name and exact text | PostgreSQL, even after an API restart | FastAPI, LangChain, Ollama, Filesystem MCP, LangGraph, PostgreSQL |

The [email flow](normal/docs/architecture-flow.svg) pauses in a FastAgent tool hook. The [file flow](persisted/docs/architecture-flow.svg) pauses a LangChain agent before its `write_file` call and uses LangGraph to resume it after review.
