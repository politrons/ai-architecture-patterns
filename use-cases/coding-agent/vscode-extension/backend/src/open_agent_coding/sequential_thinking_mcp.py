from typing import Any

from fastmcp import FastMCP


mcp = FastMCP(
    "Agent Smith Sequential Thinking",
    instructions="Record structured planning thoughts for one request.",
)

thoughts: list[dict[str, Any]] = []


@mcp.tool()
def sequentialthinking(
    thought: str,
    thoughtNumber: int,
    totalThoughts: int,
    nextThoughtNeeded: bool = False,
) -> dict[str, Any]:
    """Record a sequential planning thought."""
    entry = {
        "thought": thought,
        "thoughtNumber": thoughtNumber,
        "totalThoughts": totalThoughts,
        "nextThoughtNeeded": nextThoughtNeeded,
    }
    thoughts.append(entry)
    return {"recorded": entry, "thoughts": thoughts}


@mcp.tool()
def sequential_thinking(
    thought: str,
    thought_number: int,
    total_thoughts: int,
    next_thought_needed: bool = False,
) -> dict[str, Any]:
    """Snake-case alias for sequential planning."""
    return sequentialthinking(
        thought=thought,
        thoughtNumber=thought_number,
        totalThoughts=total_thoughts,
        nextThoughtNeeded=next_thought_needed,
    )


def main() -> None:
    mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
