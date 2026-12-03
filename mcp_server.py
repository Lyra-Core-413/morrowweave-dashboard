"""The MorrowWeave bridge: an MCP server over stdio, standard library only.

Agents such as Hermes and Claude Code start it themselves (see the README, Level 3). It offers four
read-only tools over the vault and your approved memories, and writes one log line per call so the
dashboard can show which tools really ran.

    python mcp_server.py            uses the folder this file is in
    MWD_ROOT=/some/folder python mcp_server.py
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mwd import tools  # noqa: E402
from mwd.store import Store  # noqa: E402

PROTOCOL = "2025-06-18"


def handle(store, msg):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None  # a notification: no reply
    if method == "initialize":
        asked = (msg.get("params") or {}).get("protocolVersion") or PROTOCOL
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": asked,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "morrowweave", "version": "1.0.0"},
            "instructions": "Read-only tools over the user's MorrowWeave vault and the memories they approved."}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": tools.TOOLS}}
    if method == "tools/call":
        params = msg.get("params") or {}
        try:
            out = tools.call(store, params.get("name"), params.get("arguments") or {})
            text, error = json.dumps(out, ensure_ascii=False, indent=1), False
        except (ValueError, KeyError) as e:
            text, error = "Error: %s" % e, True
        return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": text}], "isError": error}}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "unknown method: %s" % method}}


def main():
    root = os.environ.get("MWD_ROOT") or str(Path(__file__).resolve().parent)
    store = Store(root)
    store.ensure_seeded()
    stdin = open(sys.stdin.fileno(), encoding="utf-8", closefd=False)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(store, msg)
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
