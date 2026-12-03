"""The MCP bridge, spoken to the way Hermes or Claude Code would: JSON-RPC lines over stdin and stdout."""
import json
import os
import subprocess
import sys
import unittest

from mwd import memory
from tests.helpers import ROOT, cleanup, fresh_store


class McpTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()
        item = memory.suggest(self.store, "Sam's bank PIN hint")
        memory.approve(self.store, item["id"])
        memory.keep_out(self.store, item["id"])

    def tearDown(self):
        cleanup(self.store)

    def talk(self, *messages):
        env = dict(os.environ, MWD_ROOT=str(self.store.root))
        lines = "".join(json.dumps(m) + "\n" for m in messages)
        out = subprocess.run([sys.executable, str(ROOT / "mcp_server.py")], input=lines, capture_output=True,
                             text=True, env=env, timeout=30, encoding="utf-8")
        return [json.loads(l) for l in out.stdout.splitlines() if l.strip()]

    def test_handshake_list_and_call(self):
        replies = self.talk(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "read_memory", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "read_note", "arguments": {"path": "../data/auth.json"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "nope"},
        )
        by = {r["id"]: r for r in replies}
        self.assertEqual(len(replies), 5, "a notification gets no reply")
        self.assertEqual(by[1]["result"]["serverInfo"]["name"], "morrowweave")
        self.assertIn("tools", by[1]["result"]["capabilities"])
        names = sorted(t["name"] for t in by[2]["result"]["tools"])
        self.assertEqual(names, ["list_recent_notes", "read_memory", "read_note", "search_notes"])
        text = by[3]["result"]["content"][0]["text"]
        self.assertIn("Streaks", text)
        self.assertNotIn("PIN", text)
        self.assertTrue(by[4]["result"]["isError"])
        self.assertEqual(by[5]["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
