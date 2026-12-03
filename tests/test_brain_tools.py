import unittest

from mwd import brain, bridge, tools
from tests.helpers import cleanup, fresh_store


class BrainTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def test_nodes_from_notes_and_memories_grouped(self):
        out = brain.nodes(self.store)
        kinds = {n["kind"] for n in out["nodes"]}
        self.assertEqual(kinds, {"note", "memory"})
        self.assertTrue(out["groups"])
        for n in out["nodes"]:
            self.assertIn(n["group"], out["groups"])


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def test_read_note(self):
        out = tools.call(self.store, "read_note", {"path": "CURRENT.md"})
        self.assertIn("Read this first", out["text"])

    def test_read_note_refuses_escape(self):
        with self.assertRaises(ValueError):
            tools.call(self.store, "read_note", {"path": "../data/tasks.json"})

    def test_search_and_recent(self):
        self.assertTrue(tools.call(self.store, "search_notes", {"query": "habit"})["results"])
        self.assertEqual(len(tools.call(self.store, "list_recent_notes", {"limit": 2})["notes"]), 2)

    def test_every_call_is_logged(self):
        tools.call(self.store, "read_memory", {})
        self.assertEqual(bridge.between(self.store, 0, 10**12)[-1]["tool"], "read_memory")

    def test_unknown_tool(self):
        with self.assertRaises(ValueError):
            tools.call(self.store, "write_memory", {"text": "x"})


if __name__ == "__main__":
    unittest.main()
