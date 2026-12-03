import datetime as dt
import unittest

from tests.helpers import TODAY, cleanup, fresh_store


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def test_seeding_turns_relative_days_into_dates(self):
        tasks = self.store.read("tasks")["items"]
        dues = {t.get("due") for t in tasks}
        self.assertIn(TODAY.isoformat(), dues)
        self.assertFalse(any("{{" in (t.get("due") or "") for t in tasks))

    def test_seeding_names_daily_notes_by_real_dates(self):
        yesterday = (TODAY - dt.timedelta(days=1)).isoformat()
        names = [p.name for p in (self.store.vault / "notes").glob("*.md")]
        self.assertTrue(any(n.startswith(yesterday) for n in names), names)
        self.assertFalse(any("DAY" in n for n in names))

    def test_note_text_gets_real_dates(self):
        text = (self.store.vault / "CURRENT.md").read_text(encoding="utf-8")
        self.assertNotIn("{{day", text)

    def test_seeding_does_not_overwrite_existing_data(self):
        self.store.write("tasks", {"items": []})
        self.store.ensure_seeded(today=TODAY)
        self.assertEqual(self.store.read("tasks")["items"], [])

    def test_reset_demo_restores_data_but_keeps_password(self):
        self.store.write("tasks", {"items": []})
        (self.store.data / "auth.json").write_text('{"hash": "x"}', encoding="utf-8")
        self.store.reset_demo(today=TODAY)
        self.assertTrue(self.store.read("tasks")["items"])
        self.assertTrue((self.store.data / "auth.json").exists())

    def test_write_then_read(self):
        self.store.write("thing", {"a": 1})
        self.assertEqual(self.store.read("thing"), {"a": 1})

    def test_unknown_file_reads_as_default(self):
        self.assertEqual(self.store.read("nope", default={"x": 0}), {"x": 0})


if __name__ == "__main__":
    unittest.main()
