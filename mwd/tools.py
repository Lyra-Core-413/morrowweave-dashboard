"""The four read-only tools the MCP bridge offers to agents (Hermes, Claude Code, anything that speaks MCP).

None of them writes. read_memory gives approved memories only, through memory.visible().
"""
from mwd import bridge, memory, vault

TOOLS = [
    {"name": "read_note", "description": "Read one note from the vault by its path, for example CURRENT.md or notes/2026-12-01-claude.md.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "search_notes", "description": "Search the vault's notes for words. Returns paths, titles and a snippet.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "list_recent_notes", "description": "List the newest dated notes in the vault, newest first.",
     "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 20}}}},
    {"name": "read_memory", "description": "Read what the user has approved for agents to remember. Optionally filter by words.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}}},
]
NAMES = {t["name"] for t in TOOLS}


def call(store, name, args):
    if name not in NAMES:
        raise ValueError("unknown tool: %s" % name)
    args = args or {}
    bridge.log_call(store, name, args)
    if name == "read_note":
        return {"path": args.get("path"), "text": vault.read(store, args.get("path"))}
    if name == "search_notes":
        return {"results": vault.search(store, args.get("query", ""))}
    if name == "list_recent_notes":
        limit = max(1, min(int(args.get("limit") or 5), 20))
        return {"notes": [{"path": n["path"], "title": n["title"], "date": n["date"]} for n in vault.recent(store, limit)]}
    q = str(args.get("query") or "").lower().strip()
    items = [{"text": m["text"], "tags": m.get("tags", [])} for m in memory.visible(store)]
    if q:
        items = [m for m in items if q in m["text"].lower() or q in " ".join(m["tags"])]
    return {"memories": items}
