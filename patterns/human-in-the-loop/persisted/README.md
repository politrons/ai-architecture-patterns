# Persisted approval for a filesystem agent

Ask a LangChain agent to write a file, stop FastAPI, then approve the same tool call after a restart. Qwen proposes the arguments. Filesystem MCP writes the file only after your approval.

![LangChain agent paused before Filesystem MCP](docs/architecture-flow.svg)

## Run

From `patterns/human-in-the-loop/persisted`, start Docker Desktop and Ollama. Use Node.js 22+ and the repository's shared Python environment.

```bash
test -x ../../../.venv/bin/python || uv venv --python 3.14 ../../../.venv
uv pip install --python ../../../.venv/bin/python -r ../../../requirements.txt
ollama pull qwen3.5:latest
```

Generate the local database password once and keep the ignored `.env` file with your volume. At startup, FastAPI prepares the LangGraph tables in PostgreSQL.

```bash
umask 077
test -f .env || printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env
docker compose up -d --wait
../../../.venv/bin/python src/main.py
```

With the shared environment active, `python src/main.py` also works. Open [Swagger UI](http://127.0.0.1:8017/docs). Optional `.env` settings are `API_HOST=127.0.0.1` and `API_PORT=8017`. Keep the unauthenticated demo on localhost and review one request at a time.

## Try a restart

**1. Submit a request** from another terminal in the same folder. Use a new filename. HTTP 202 means the agent's proposed write is waiting for review.

```bash
API=http://127.0.0.1:8017
ID=$(curl -fsS "$API/requests" -H 'Content-Type: application/json' \
  -d '{"filename":"hello.txt","text":"Hello from LangGraph!"}' \
  | ../../../.venv/bin/python -c 'import json, sys; print(json.load(sys.stdin)["id"])')
echo "$ID"
test ! -e sandbox/hello.txt && echo "Waiting for approval"
```

**2. Restart FastAPI** with Ctrl+C and `../../../.venv/bin/python src/main.py`. In the second terminal, inspect the saved tool arguments. If you also restarted that terminal, restore `API` and copy the request ID into `ID`.

```bash
curl -fsS "$API/requests" | ../../../.venv/bin/python -m json.tool
```

**3. Check the proposed filename and text before approving.** If the agent proposed `helo.txt` instead of `hello.txt`, replace `approve` with `reject` and skip the `cat` command. The review endpoint accepts only the decision.

```bash
curl -fsS "$API/requests/$ID/review" -H 'Content-Type: application/json' \
  -d '{"decision":"approve"}'
cat sandbox/hello.txt
curl -fsS "$API/requests" | ../../../.venv/bin/python -m json.tool
```

Approval writes the reviewed text to the proposed path. Rejection skips the write. Either decision removes the pending request. A repeated review returns HTTP 404. The submission endpoint accepts only flat `.txt` names. If the proposed path already exists, approval returns HTTP 409 and the request stays pending.

## Filesystem MCP

[mcp_definition/filesystem.json](mcp_definition/filesystem.json) sets `"cwd": "sandbox"`. The agent passes the JSON definition directly to `MultiServerMCPClient`. At startup, `main()` sets the working directory to `persisted/` so the final `.` in `args` restricts Filesystem MCP to `persisted/sandbox/` even when launched from the repository root.

`get_tools(server_name="filesystem")` discovers the server's tools. Only `write_file` is exposed to Qwen.

## Where the agent pauses

1. [FastAPI](src/main.py) injects an `AsyncPostgresSaver` per request through `Depends(get_postgres_saver)`. The request ID becomes LangGraph's `thread_id`.
2. Each request builds the [filesystem agent](src/filesystem_agent.py) with `tools=[await _load_write_tool()]`. Qwen proposes the filename and content.
3. LangChain's [HumanInTheLoopMiddleware](https://docs.langchain.com/oss/python/langchain/human-in-the-loop) pauses the proposed call. Psycopg commits the LangGraph checkpoints before review. The reviewer checks the actual tool arguments against the original request.
4. `agent.aget_state()` retrieves the pending call. `Command(resume={interrupt_id: {"type": "approve"}})` resumes it. Rejection skips the write. With `return_direct=True`, the agent finishes without another model turn.
5. FastAPI checks the MCP result on approval and clears the thread with `adelete_thread()` after either decision. The review transaction can roll back database changes only. A file already written by MCP stays on disk.

## Verify and stop

Leave PostgreSQL and Ollama running. Tests use temporary schemas and sandbox directories. They also check that approval skips model inference and that a reviewer can reject a misspelled filename without writing a file.

```bash
../../../.venv/bin/python -m pytest tests -q
```

Stop the API with Ctrl+C, then run `docker compose down`. The named volume preserves pending requests.
