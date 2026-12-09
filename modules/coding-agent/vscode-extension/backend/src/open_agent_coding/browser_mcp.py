from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from fastmcp import FastMCP


MAX_FETCH_CHARS = 80_000

mcp = FastMCP(
    "Agent Smith Browser",
    instructions=(
        "Fetch explicit HTTP or HTTPS URLs for documentation lookups. This "
        "server does not provide general web search."
    ),
)


@mcp.tool()
def fetch_url(url: str, max_chars: int = MAX_FETCH_CHARS) -> dict[str, Any]:
    """Fetch an explicit HTTP or HTTPS URL."""
    if not url.startswith(("http://", "https://")):
        raise ValueError("url must start with http:// or https://")
    request = Request(url, headers={"User-Agent": "AgentSmithCoding/1.0"})
    try:
        with urlopen(request, timeout=20) as response:
            content_type = response.headers.get("content-type", "")
            body = response.read(max_chars + 1)
    except URLError as exc:
        return {"url": url, "ok": False, "error": str(exc)}
    text = body[:max_chars].decode("utf-8", errors="replace")
    return {
        "url": url,
        "ok": True,
        "content_type": content_type,
        "content": text,
        "truncated": len(body) > max_chars,
    }


@mcp.tool()
def browser_status() -> dict[str, Any]:
    """Describe browser capabilities available in the packaged extension."""
    return {
        "available": True,
        "supports": ["fetch_url"],
        "search": "unavailable",
        "note": "Provide an explicit URL to fetch documentation.",
    }


def main() -> None:
    mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
