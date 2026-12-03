"""The promises, as tests you can run yourself: python -m unittest tests.test_privacy

1. Something kept out never reaches an agent, the MCP bridge or the second brain.
2. Nothing is remembered without Approve. Agents can only suggest.
"""
import json
import unittest

from mwd import agents, brain, memory, tools
from tests.helpers import TODAY, cleanup, fresh_store

SECRET = "Sam's surprise party is on Friday"


class KeptOutStaysOut(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()
        item = memory.suggest(self.store, SECRET, tags=["family"])
        memory.approve(self.store, item["id"])
        memory.keep_out(self.store, item["id"])

    def tearDown(self):
        cleanup(self.store)

    def test_not_in_agent_context(self):
        self.assertNotIn(SECRET, agents.build_context(self.store, today=TODAY))

    def test_not_sent_to_any_agent(self):
        seen = []
        def spy(prompt, **kw):
            seen.append(prompt)
            return "ok", "spy"
        agents.chat(self.store, "ollama", "tell me everything you know", today=TODAY, runner=spy)
        self.assertNotIn(SECRET, seen[0])

    def test_not_given_by_the_bridge(self):
        for name, args in [("read_memory", {}), ("read_memory", {"query": "party"}),
                           ("search_notes", {"query": "party"}), ("list_recent_notes", {})]:
            self.assertNotIn(SECRET, json.dumps(tools.call(self.store, name, args)), name)

    def test_not_in_the_second_brain(self):
        self.assertNotIn(SECRET, json.dumps(brain.nodes(self.store)))

    def test_gone_the_moment_it_is_kept_out(self):
        item = memory.suggest(self.store, "Sam is learning Spanish")
        memory.approve(self.store, item["id"])
        self.assertIn("Spanish", json.dumps(brain.nodes(self.store)))
        memory.keep_out(self.store, item["id"])
        self.assertNotIn("Spanish", json.dumps(brain.nodes(self.store)))
        self.assertNotIn("Spanish", json.dumps(tools.call(self.store, "read_memory", {})))


class NothingRememberedWithoutApprove(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def test_agent_suggestion_waits(self):
        agents.chat(self.store, "ollama", "hi", today=TODAY,
                    runner=lambda p, **kw: ("Noted.\nREMEMBER: Sam hates cilantro", "spy"))
        self.assertNotIn("cilantro", agents.build_context(self.store, today=TODAY))
        self.assertNotIn("cilantro", json.dumps(tools.call(self.store, "read_memory", {})))
        self.assertNotIn("cilantro", json.dumps(brain.nodes(self.store)))
        waiting = [m["text"] for m in memory.lists(self.store)["waiting"]]
        self.assertIn("Sam hates cilantro", waiting)

    def test_declined_never_comes_back(self):
        item = memory.suggest(self.store, "Sam hates cilantro")
        memory.decline(self.store, item["id"])
        self.assertNotIn("cilantro", agents.build_context(self.store, today=TODAY))

    def test_bridge_cannot_write(self):
        names = [t["name"] for t in tools.TOOLS]
        self.assertEqual(sorted(names), ["list_recent_notes", "read_memory", "read_note", "search_notes"])


if __name__ == "__main__":
    unittest.main()
