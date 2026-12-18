"""Run from persisted/ with python src/main.py."""

import json
import os
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID, uuid4

import uvicorn
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from langchain.messages import ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.types import Command
from psycopg.conninfo import make_conninfo
from pydantic import BaseModel, ConfigDict, Field

import filesystem_agent

load_dotenv(filesystem_agent.ROOT / ".env")


class FileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}\.txt$")
    text: str = Field(min_length=1, max_length=10_000)


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]


def database_url() -> str:
    return make_conninfo(
        host="127.0.0.1",
        port=55432,
        dbname="hitl",
        user="hitl",
        password=os.environ["POSTGRES_PASSWORD"],
    )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Prepare LangGraph's PostgreSQL tables once at startup."""
    async with AsyncPostgresSaver.from_conn_string(database_url()) as initializer:
        await initializer.setup()
    yield


app = FastAPI(title="Persisted filesystem agent approval", lifespan=lifespan)


async def get_postgres_saver():
    """FastAPI keeps this connection open for the duration of one request."""
    async with AsyncPostgresSaver.from_conn_string(database_url()) as saver:
        yield saver


@app.post("/requests", status_code=202)
async def submit(
    proposal: FileRequest,
    saver: AsyncPostgresSaver = Depends(get_postgres_saver),
):
    request_id = uuid4()
    agent = await filesystem_agent.build_agent(saver)
    thread_config = _build_langgraph_thread_config(request_id)
    requested_write = {"path": proposal.filename, "content": proposal.text}
    prompt = f"Write this file: {json.dumps(requested_write, ensure_ascii=False)}"
    # Commit the agent's proposal before returning it for human review.
    async with saver.conn.transaction():
        result = await agent.ainvoke(
            {"messages": [("user", prompt)]}, thread_config, version="v2"
        )

    return _preview(request_id, result.interrupts[0])


@app.get("/requests")
async def pending(saver: AsyncPostgresSaver = Depends(get_postgres_saver)):
    """Read the latest interrupt for each thread without running the model."""
    agent = await filesystem_agent.build_agent(saver)
    thread_ids:set[str] = {item.config["configurable"]["thread_id"] async for item in saver.alist(None)}
    requests = []
    for thread_id in thread_ids:
        state = await agent.aget_state(_build_langgraph_thread_config(thread_id))
        if state.interrupts:
            requests.append(_preview(thread_id, state.interrupts[0]))
    return requests


@app.post("/requests/{request_id}/review")
async def review(
    request_id: UUID,
    review: Review,
    saver: AsyncPostgresSaver = Depends(get_postgres_saver),
):
    """Resume the saved MCP call with a decision, without regenerating the arguments."""
    agent = await filesystem_agent.build_agent(saver)
    thread_config = _build_langgraph_thread_config(request_id)
    state = await agent.aget_state(thread_config)
    if not state.interrupts:
        raise HTTPException(404, "No pending request with this ID.")

    action = state.interrupts[0]
    # The thread ID identifies the agent run. The interrupt ID selects its paused tool call.
    decision = Command(resume={action.id: {"type": review.decision}})
    # This new transaction covers PostgreSQL changes only. MCP writes to disk separately.
    async with saver.conn.transaction():
        result = await agent.ainvoke(decision, thread_config, version="v2")
        reply = result.value["messages"][-1]
        if review.decision == "approve" and (
            not isinstance(reply, ToolMessage)
            or reply.tool_call_id != action.value["tool_call_id"]
            or reply.status != "success"
        ):
            raise HTTPException(
                502, "MCP did not confirm the write. Check the sandbox."
            )
        await saver.adelete_thread(str(request_id))
    return {
        "id": request_id,
        "status": "written" if review.decision == "approve" else "rejected",
    }


def main() -> None:
    # MCP resolves its relative cwd from the process working directory.
    os.chdir(filesystem_agent.ROOT)
    host = os.getenv("API_HOST", "127.0.0.1")
    port = int(os.getenv("API_PORT", "8017"))
    uvicorn.run(app, host=host, port=port)


def _build_langgraph_thread_config(request_id: UUID | str) -> RunnableConfig:
    """The same request ID restores the paused agent even after a restart."""
    return {"configurable": {"thread_id": str(request_id)}}


def _preview(request_id, action):
    """Show the actual tool arguments waiting for approval."""
    args = action.value["args"]
    return {
        "id": request_id,
        "status": "pending",
        "filename": args["path"],
        "text": args["content"],
    }


if __name__ == "__main__":
    main()
