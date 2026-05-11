"""MCP (Model Context Protocol) server stub.

For the 1-day MVP this is documented design only — the file shows the *shape*
of the future MCP server that wraps Echo's retrieval and graph tools so external
agents (Claude Desktop, Cursor, custom orchestrators) can use them.

To actually run this:
    pip install mcp
    python -m echo.mcp.server

Production additions (in `docs/final_report.md` § Future Work):
- Auth: per-user OAuth with scopes (read-memories, write-diary)
- Rate limits per tool per tenant
- Tool result caching (memory queries are deterministic over a stable index)
- stdio + http transports for both Claude Desktop and remote agents
"""
from __future__ import annotations

# Pseudocode shape — will be wired to the real `mcp` package in the industrial version.

TOOL_SPECS = [
    {
        "name": "echo.search_memories",
        "description": "Search the user's pet diary for memories matching a natural-language query.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "top_k": {"type": "integer", "default": 3},
            },
            "required": ["query"],
        },
    },
    {
        "name": "echo.generate_today_memory",
        "description": "Generate today's daily memory narrative for the user's pet.",
        "input_schema": {
            "type": "object",
            "properties": {"date": {"type": "string", "description": "ISO yyyy-mm-dd, optional"}},
        },
    },
    {
        "name": "echo.diaries_for_label",
        "description": "Return all diary entries that mention a given place / activity / person.",
        "input_schema": {
            "type": "object",
            "properties": {"label": {"type": "string"}},
            "required": ["label"],
        },
    },
    {
        "name": "echo.get_profile",
        "description": "Return the structured pet profile (semantic memory).",
        "input_schema": {"type": "object", "properties": {}},
    },
]


def echo_search_memories(query: str, top_k: int = 3) -> dict:
    from ..config import settings
    from ..orchestrator import run_query

    return run_query(settings.default_user_id, settings.default_pet_id, query)


def echo_generate_today_memory(date: str | None = None) -> dict:
    from ..config import settings
    from ..orchestrator import run_generate

    return run_generate(settings.default_user_id, settings.default_pet_id, today_iso=date).model_dump(mode="json")


def echo_diaries_for_label(label: str) -> list[dict]:
    from ..agents import diaries_for_label as _impl
    from ..config import settings

    return _impl(settings.default_user_id, settings.default_pet_id, label)


def echo_get_profile() -> dict | None:
    from ..config import settings
    from ..memory import get_profile_store

    p = get_profile_store().get(settings.default_user_id, settings.default_pet_id)
    return p.model_dump(mode="json") if p else None


if __name__ == "__main__":
    # The full stdio MCP server wiring will be added in the industrial version
    # using the official `mcp` Python SDK. The functions above are already
    # structured to be one-line wrapped as MCP tool handlers.
    import json

    print(json.dumps({"tools": TOOL_SPECS}, indent=2, ensure_ascii=False))
