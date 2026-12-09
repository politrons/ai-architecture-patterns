import os
from pathlib import Path
from typing import Any

from fastmcp import FastMCP


DEFAULT_MAX_READ_CHARS = 120_000
DEFAULT_MAX_SEARCH_RESULTS = 80

mcp = FastMCP(
    "Agent Smith Filesystem",
    instructions=(
        "Inspect and edit files inside the configured workspace root. All "
        "paths are resolved relative to MCP_FILESYSTEM_ROOT and cannot leave it."
    ),
)


def workspace_root() -> Path:
    return Path(os.environ.get("MCP_FILESYSTEM_ROOT") or os.getcwd()).expanduser().resolve()


def resolve_path(path: str | None = None) -> Path:
    root = workspace_root()
    requested = root if not path else (root / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    try:
        requested.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"path must stay inside workspace root: {root}") from exc
    return requested


def relative_to_root(path: Path) -> str:
    return str(path.relative_to(workspace_root()))


def skip_entry(name: str) -> bool:
    return name in {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "dist",
        "build",
        "out",
        "target",
        ".next",
        ".gradle",
        ".idea",
        ".pytest_cache",
        "__pycache__",
    }


@mcp.tool()
def list_directory(path: str = ".") -> dict[str, Any]:
    """List a directory inside the workspace root."""
    directory = resolve_path(path)
    if not directory.is_dir():
        raise ValueError(f"not a directory: {path}")

    entries: list[dict[str, Any]] = []
    for entry in sorted(directory.iterdir(), key=lambda item: item.name.lower()):
        if skip_entry(entry.name):
            continue
        stat = entry.stat()
        entries.append(
            {
                "name": entry.name,
                "path": relative_to_root(entry),
                "type": "directory" if entry.is_dir() else "file",
                "size": stat.st_size,
            }
        )
    return {"root": str(workspace_root()), "path": relative_to_root(directory), "entries": entries}


@mcp.tool()
def read_file(path: str, max_chars: int = DEFAULT_MAX_READ_CHARS) -> dict[str, Any]:
    """Read a UTF-8 text file inside the workspace root."""
    file_path = resolve_path(path)
    if not file_path.is_file():
        raise ValueError(f"not a file: {path}")
    content = file_path.read_text(encoding="utf-8", errors="replace")
    clipped = content[:max_chars]
    return {
        "path": relative_to_root(file_path),
        "content": clipped,
        "truncated": len(content) > len(clipped),
    }


@mcp.tool()
def write_file(path: str, content: str, create_parent_directories: bool = True) -> dict[str, Any]:
    """Write a UTF-8 text file inside the workspace root."""
    file_path = resolve_path(path)
    if create_parent_directories:
        file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")
    return {"path": relative_to_root(file_path), "bytes": len(content.encode("utf-8"))}


@mcp.tool()
def edit_file(path: str, old_text: str, new_text: str, expected_replacements: int = 1) -> dict[str, Any]:
    """Replace exact text in a UTF-8 file."""
    file_path = resolve_path(path)
    content = file_path.read_text(encoding="utf-8")
    count = content.count(old_text)
    if count != expected_replacements:
        raise ValueError(
            f"expected {expected_replacements} replacement(s), found {count} in {path}"
        )
    updated = content.replace(old_text, new_text, expected_replacements)
    file_path.write_text(updated, encoding="utf-8")
    return {"path": relative_to_root(file_path), "replacements": count}


@mcp.tool()
def search_files(query: str, path: str = ".", max_results: int = DEFAULT_MAX_SEARCH_RESULTS) -> dict[str, Any]:
    """Search text files by substring inside the workspace root."""
    start = resolve_path(path)
    if not start.exists():
        raise ValueError(f"path does not exist: {path}")

    results: list[dict[str, Any]] = []
    directories = [start]
    while directories and len(results) < max_results:
        current = directories.pop()
        if current.is_file():
            candidates = [current]
        else:
            candidates = sorted(current.iterdir(), key=lambda item: item.name.lower())

        for candidate in candidates:
            if len(results) >= max_results:
                break
            if skip_entry(candidate.name):
                continue
            if candidate.is_dir():
                directories.append(candidate)
                continue
            if not candidate.is_file() or candidate.stat().st_size > 512_000:
                continue
            try:
                text = candidate.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line_number, line in enumerate(text.splitlines(), start=1):
                if query in line:
                    results.append(
                        {
                            "path": relative_to_root(candidate),
                            "line": line_number,
                            "text": line.strip(),
                        }
                    )
                    break
    return {"query": query, "results": results, "truncated": len(results) >= max_results}


def main() -> None:
    mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
