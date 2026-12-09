# Project Conventions

## Python Source Order

- Keep module imports and constants first.
- Place public functions, classes, and framework entrypoints before private helpers.
- Place underscore-prefixed private functions after the complete public API.
- Keep the `if __name__ == "__main__"` invocation at the end of the module.

## MCP Surface

- Expose an `@mcp.tool()` only when an agent or another documented MCP client uses it.
- Prefer one task-oriented MCP tool over multiple diagnostic wrappers.
- Add a surface test whenever an MCP tool is added or removed.

## Diagrams

- Keep each `docs/*.svg` as the editable source and commit its matching PNG.
- Run `scripts/render-diagrams.sh` after every SVG modification.
- Embed PNG files in Azure DevOps Markdown and link them to their SVG source.
