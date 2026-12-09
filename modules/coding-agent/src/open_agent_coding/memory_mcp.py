import json
import os
from pathlib import Path
from typing import Any

from fastmcp import FastMCP


mcp = FastMCP(
    "Agent Smith Memory",
    instructions="Store durable project facts in a simple local JSON graph.",
)


def memory_path() -> Path:
    configured = os.environ.get("MEMORY_FILE_PATH") or "data/default-memory.jsonl"
    return Path(configured).expanduser().resolve()


def empty_graph() -> dict[str, list[dict[str, Any]]]:
    return {"entities": [], "relations": []}


def load_graph() -> dict[str, list[dict[str, Any]]]:
    path = memory_path()
    if not path.exists():
        return empty_graph()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_graph()
    return {
        "entities": list(data.get("entities", [])),
        "relations": list(data.get("relations", [])),
    }


def save_graph(graph: dict[str, list[dict[str, Any]]]) -> None:
    path = memory_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph, ensure_ascii=True, indent=2), encoding="utf-8")


def entity_by_name(graph: dict[str, list[dict[str, Any]]], name: str) -> dict[str, Any] | None:
    for entity in graph["entities"]:
        if entity.get("name") == name:
            return entity
    return None


@mcp.tool()
def read_graph() -> dict[str, Any]:
    """Return the full project memory graph."""
    graph = load_graph()
    return {"path": str(memory_path()), **graph}


@mcp.tool()
def create_entities(entities: list[dict[str, Any]]) -> dict[str, Any]:
    """Create memory entities with name, entityType, and observations."""
    graph = load_graph()
    created: list[dict[str, Any]] = []
    for item in entities:
        name = str(item.get("name", "")).strip()
        if not name or entity_by_name(graph, name):
            continue
        entity = {
            "name": name,
            "entityType": str(item.get("entityType", "project")),
            "observations": list(item.get("observations", [])),
        }
        graph["entities"].append(entity)
        created.append(entity)
    save_graph(graph)
    return {"created": created}


@mcp.tool()
def add_observations(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Append observations to existing or new entities."""
    graph = load_graph()
    added: list[dict[str, Any]] = []
    for item in observations:
        name = str(item.get("entityName") or item.get("name") or "").strip()
        if not name:
            continue
        entity = entity_by_name(graph, name)
        if entity is None:
            entity = {"name": name, "entityType": "project", "observations": []}
            graph["entities"].append(entity)
        for observation in item.get("contents", item.get("observations", [])):
            text = str(observation).strip()
            if text and text not in entity["observations"]:
                entity["observations"].append(text)
                added.append({"entityName": name, "observation": text})
    save_graph(graph)
    return {"added": added}


@mcp.tool()
def create_relations(relations: list[dict[str, Any]]) -> dict[str, Any]:
    """Create relations with from, to, and relationType."""
    graph = load_graph()
    created: list[dict[str, Any]] = []
    existing = {
        (relation.get("from"), relation.get("to"), relation.get("relationType"))
        for relation in graph["relations"]
    }
    for item in relations:
        relation = {
            "from": str(item.get("from", "")).strip(),
            "to": str(item.get("to", "")).strip(),
            "relationType": str(item.get("relationType", "related_to")).strip(),
        }
        key = (relation["from"], relation["to"], relation["relationType"])
        if relation["from"] and relation["to"] and key not in existing:
            graph["relations"].append(relation)
            created.append(relation)
            existing.add(key)
    save_graph(graph)
    return {"created": created}


@mcp.tool()
def search_nodes(query: str) -> dict[str, Any]:
    """Search entities and observations by case-insensitive substring."""
    graph = load_graph()
    needle = query.lower()
    entities = [
        entity
        for entity in graph["entities"]
        if needle in str(entity.get("name", "")).lower()
        or needle in str(entity.get("entityType", "")).lower()
        or any(needle in str(obs).lower() for obs in entity.get("observations", []))
    ]
    names = {entity.get("name") for entity in entities}
    relations = [
        relation
        for relation in graph["relations"]
        if relation.get("from") in names or relation.get("to") in names
    ]
    return {"entities": entities, "relations": relations}


@mcp.tool()
def open_nodes(names: list[str]) -> dict[str, Any]:
    """Return selected entities and their relations."""
    graph = load_graph()
    wanted = set(names)
    entities = [entity for entity in graph["entities"] if entity.get("name") in wanted]
    relations = [
        relation
        for relation in graph["relations"]
        if relation.get("from") in wanted or relation.get("to") in wanted
    ]
    return {"entities": entities, "relations": relations}


def main() -> None:
    mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
