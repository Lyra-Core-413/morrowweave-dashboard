import time
import unittest

from mwd import agents, bridge, memory
from tests.helpers import TODAY, cleanup, fresh_store


class AgentsTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def test_demo_is_always_there_and_missing_ones_say_how_to_get_them(self):
        found = agents.detect(which=lambda name: None, ollama_models=lambda: None)
        by = {a["id"]: a for a in found}
        self.assertTrue(by["demo"]["ready"])
        for name in ("ollama", "claude", "codex", "hermes"):
            self.assertFalse(by[name]["ready"])
            self.assertTrue(by[name]["how"])

    def test_found_ones_are_ready(self):
        found = agents.detect(which=lambda name: "/bin/" + name, ollama_models=lambda: ["llama3.2"])
        self.assertTrue(all(a["ready"] for a in found))

    def test_context_has_approved_memories_only(self):
        ctx = agents.build_context(self.store, today=TODAY)
        lists = memory.lists(self.store)
        for m in lists["remembered"]:
            self.assertIn(m["text"], ctx)
        for m in lists["waiting"] + lists["kept_out"]:
            self.assertNotIn(m["text"], ctx)
        self.assertIn("REMEMBER:", ctx)

    def test_remember_lines_become_suggestions_not_memories(self):
        clean, texts = agents.parse_suggestions("Sure thing.\nREMEMBER: Sam prefers mornings\nBye")
        self.assertEqual(texts, ["Sam prefers mornings"])
        self.assertNotIn("REMEMBER", clean)

    def test_demo_chat_suggests_but_does_not_remember(self):
        before = len(memory.visible(self.store))
        out = agents.chat(self.store, "demo", "remember that I like tea", today=TODAY)
        self.assertEqual(out["agent"], "demo")
        self.assertEqual(len(out["suggested"]), 1)
        self.assertEqual(len(memory.visible(self.store)), before)
        waiting = [m["id"] for m in memory.lists(self.store)["waiting"]]
        self.assertIn(out["suggested"][0]["id"], waiting)

    def test_demo_answers_about_today(self):
        out = agents.chat(self.store, "demo", "what's on today?", today=TODAY)
        mine = [t["title"] for t in self.store.read("tasks")["items"] if t["lane"] == "mine"]
        self.assertIn(mine[0], out["reply"])

    def test_tools_ran_come_from_the_bridge_log(self):
        def fake_runner(prompt, **kw):
            bridge.log_call(self.store, "search_notes", {"query": "x"})
            return "I looked.", "fake-model"
        out = agents.chat(self.store, "ollama", "hi", today=TODAY, runner=fake_runner)
        self.assertEqual([t["tool"] for t in out["tools"]], ["search_notes"])

    def test_tool_named_but_not_run_is_not_reported(self):
        out = agents.chat(self.store, "ollama", "hi", today=TODAY,
                          runner=lambda prompt, **kw: ("I used read_memory.", "fake-model"))
        self.assertEqual(out["tools"], [])

    def test_unknown_agent(self):
        with self.assertRaises(ValueError):
            agents.chat(self.store, "skynet", "hi", today=TODAY)

    def test_bridge_log_window(self):
        t0 = time.time()
        bridge.log_call(self.store, "read_note", {"path": "CURRENT.md"})
        t1 = time.time()
        self.assertEqual(len(bridge.between(self.store, t0, t1)), 1)
        self.assertEqual(bridge.between(self.store, t1 + 1, t1 + 2), [])


if __name__ == "__main__":
    unittest.main()
