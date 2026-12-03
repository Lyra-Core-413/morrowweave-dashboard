import unittest

from mwd import vault
from tests.helpers import cleanup, fresh_store


class VaultTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def test_lists_special_pages_and_daily_notes(self):
        paths = [n["path"] for n in vault.list_notes(self.store)]
        for p in ("CURRENT.md", "PROTOCOL.md", "HANDOFF.md"):
            self.assertIn(p, paths)
        self.assertTrue(any(p.startswith("notes/") for p in paths))

    def test_read(self):
        self.assertIn("Read this first", vault.read(self.store, "CURRENT.md"))

    def test_read_refuses_escape_and_non_markdown(self):
        (self.store.data / "secret.md").write_text("no", encoding="utf-8")
        for bad in ("../data/secret.md", "..\\data\\secret.md", "C:/Windows/win.ini", "/etc/passwd", "notes", "x.txt"):
            with self.assertRaises(ValueError, msg=bad):
                vault.read(self.store, bad)

    def test_search(self):
        hits = vault.search(self.store, "habit")
        self.assertTrue(hits)
        self.assertIn("snippet", hits[0])
        self.assertEqual(vault.search(self.store, " "), [])

    def test_daily_notes_carry_learned_lines(self):
        latest = vault.latest_by_agent(self.store)
        self.assertIn("claude", latest)
        self.assertTrue(latest["claude"]["learned"])

    def test_recent_newest_first(self):
        recent = vault.recent(self.store, 3)
        self.assertEqual(len(recent), 3)
        dates = [n["date"] or "" for n in recent]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_tags(self):
        notes = {n["path"]: n for n in vault.list_notes(self.store)}
        self.assertTrue(any(n["tags"] for n in notes.values()))


if __name__ == "__main__":
    unittest.main()
