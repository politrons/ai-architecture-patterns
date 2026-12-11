# Application code to audit

| File / interface | Responsibility |
| --- | --- |
| `src/gmail_assistant/__main__.py` | Runs the single application entry point. |
| `agent.create_agent()` | Declares the FastAgent agent, configured account, six-tool filter, and bounded serial tool loop. |
| `agent.main()` | Defers automatic `--message` execution, installs the permission hook, then calls the framework's interactive prompt or `send()` API. |
| `GmailPermissions.check_permission()` | Denies tools/accounts outside scope; permits reads; requires exact terminal approval for writes. |
| `fast-agent.yaml` | Selects Ollama and starts `google-workspace-mcp@2.4.0 serve` over stdio. |

The permission hook uses the framework's `ToolPermissionResult` and public `aggregator.set_permission_handler()` API verified with FastAgent 0.7.22. It does not open sockets, manage processes, encode JSON-RPC, invoke Gmail APIs, or wrap the MCP client.

The former `ask_email.py`, `mcp_gmail.py`, local retriever, optimizer, and stage launcher are retired. Review the neighboring FastAgent MCP examples for the same configuration-driven model, and the dedicated RAG/DSPy modules for those different concerns.

For an architecture audit, focus on tool exposure, account boundaries, write consent, OAuth scopes, untrusted email content, and evidence that tools actually ran. Those are application concerns worth understanding; maintaining another JSON-RPC client is not required to study them.
