import json
import unittest

from mwd import ambient, memory, tasks
from tests.helpers import TODAY, cleanup, fresh_store


class ReadersTest(unittest.TestCase):
    def test_markdown_with_frontmatter_summary_and_lines(self):
        c = ambient.parse_text("---\ntitle: Lunch\ndate: \"2026-12-02\"\ntime: \"12:30\"\n---\n## Summary\nWe ate.\n\n## Transcript\nAlex: Hi\nSam: Hello there\n",
                               "x/lunch.md")
        self.assertEqual((c["title"], c["date"], c["time"], c["summary"]), ("Lunch", "2026-12-02", "12:30", "We ate."))
        self.assertEqual(c["lines"], [{"speaker": "Alex", "text": "Hi"}, {"speaker": "Sam", "text": "Hello there"}])

    def test_bee_sync_style_date_from_folder(self):
        c = ambient.parse_text("Sam: hello\n", "bee-sync/conversations/2026-11-30/12345.md")
        self.assertEqual(c["date"], "2026-11-30")
        self.assertEqual(c["lines"][0]["text"], "hello")

    def test_plain_text_without_speakers(self):
        c = ambient.parse_text("just some words\nand more", "2026-12-02/note.txt")
        self.assertEqual(c["lines"][0], {"speaker": "", "text": "just some words"})
        self.assertEqual(c["title"], "Note")

    def test_omi_json(self):
        raw = {"structured": {"title": "Walk", "overview": "A walk."}, "started_at": "2026-12-01T19:05:00Z",
               "transcript_segments": [{"speaker_name": "Sam", "text": "nice day"}]}
        c = ambient.parse_json(json.dumps(raw), "walk.json")
        self.assertEqual((c["title"], c["date"], c["time"], c["summary"]), ("Walk", "2026-12-01", "19:05", "A walk."))
        self.assertEqual(c["lines"], [{"speaker": "Sam", "text": "nice day"}])

    def test_simple_json(self):
        raw = {"title": "Call", "date": "2026-12-02", "transcript": [{"speaker": "Sam", "text": "hey"}]}
        c = ambient.parse_json(json.dumps(raw), "call.json")
        self.assertEqual((c["title"], c["lines"][0]["text"]), ("Call", "hey"))

    def test_srt(self):
        srt = "1\n00:00:01,000 --> 00:00:02,000\nSam: first\n\n2\n00:00:03,000 --> 00:00:04,000\nsecond line\n"
        c = ambient.parse_srt(srt, "2026-12-02/talk.srt")
        self.assertEqual([l["text"] for l in c["lines"]], ["first", "second line"])

    def test_demo_rules(self):
        lines = [{"speaker": "Sam", "text": "I really like spicy ramen, so yes."},
                 {"speaker": "Sam", "text": "Remind me to book a table for Saturday."},
                 {"speaker": "Alex", "text": "I really like trains."},
                 {"speaker": "Sam", "text": "The weather is fine."}]
        mems, todos = ambient.demo_rules(lines, "Sam")
        self.assertEqual(mems, ["Sam said: “I really like spicy ramen, so yes.”"])
        self.assertEqual(todos, ["Book a table for Saturday"])


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def test_demo_is_imported_for_today(self):
        day = ambient.day(self.store, TODAY.isoformat())
        titles = [c["title"] for c in day["conversations"]]
        self.assertIn("Lunch with Alex", titles)
        self.assertIn("Dentist", titles)
        self.assertEqual(day["counts"]["heard"], 3)

    def test_suggestions_made_once(self):
        ambient.import_all(self.store)
        waiting = [m for m in memory.lists(self.store)["waiting"] if m["by"] == "ambient"]
        sort = [t for t in tasks.board(self.store, today=TODAY)["sort"] if t.get("from_conv")]
        self.assertTrue(waiting)
        self.assertTrue(sort)
        ambient.import_all(self.store)
        self.assertEqual(len([m for m in memory.lists(self.store)["waiting"] if m["by"] == "ambient"]), len(waiting))
        self.assertEqual(len([t for t in tasks.board(self.store, today=TODAY)["sort"] if t.get("from_conv")]), len(sort))

    def test_new_file_is_picked_up(self):
        (self.store.inbox / "new.md").write_text("---\ntitle: New one\ndate: \"%s\"\n---\nSam: hi\n" % TODAY.isoformat(), encoding="utf-8")
        ambient.import_all(self.store)
        self.assertIn("New one", [c["title"] for c in ambient.day(self.store, TODAY.isoformat())["conversations"]])

    def test_bad_file_does_not_stop_import(self):
        (self.store.inbox / "broken.json").write_text("{not json", encoding="utf-8")
        out = ambient.import_all(self.store)
        self.assertEqual(out["skipped"], ["broken.json"])
        self.assertTrue(ambient.day(self.store, TODAY.isoformat())["conversations"])

    def test_keep_out_conversation_takes_its_suggestions_with_it(self):
        ambient.import_all(self.store)
        conv = [c for c in ambient.day(self.store, TODAY.isoformat())["conversations"] if c["title"] == "Lunch with Alex"][0]
        mine = [m for m in memory.lists(self.store)["waiting"] if m.get("from_conv") == conv["id"]]
        memory.approve(self.store, mine[0]["id"])
        ambient.keep_out(self.store, conv["id"])
        self.assertNotIn(mine[0]["id"], [m["id"] for m in memory.visible(self.store)])
        self.assertFalse([t for t in tasks.board(self.store, today=TODAY)["sort"] if t.get("from_conv") == conv["id"]])
        self.assertNotIn(conv["id"], [c["id"] for c in ambient.day(self.store, TODAY.isoformat())["conversations"]])
        ambient.import_all(self.store)
        self.assertNotIn(conv["id"], [c["id"] for c in ambient.day(self.store, TODAY.isoformat())["conversations"]])
        ambient.let_back_in(self.store, conv["id"])
        self.assertIn(mine[0]["id"], [m["id"] for m in memory.visible(self.store)])
        self.assertTrue([t for t in tasks.board(self.store, today=TODAY)["sort"] if t.get("from_conv") == conv["id"]])

    def test_summarise_with_a_local_model(self):
        conv = [c for c in ambient.day(self.store, TODAY.isoformat())["conversations"] if c["title"] == "Dentist"][0]
        seen = []
        def fake(prompt, **kw):
            seen.append(prompt)
            return ("SUMMARY: A routine check-up.\nREMEMBER: Sam goes back to the dentist in six months\nTODO: Floss more on the left side\n"
                    "chatter that is ignored", "Ollama test")
        out = ambient.summarise(self.store, conv["id"], fake)
        self.assertIn("Floss a little more", seen[0])
        self.assertEqual(out["summary"], "A routine check-up.")
        after = [c for c in ambient.day(self.store, TODAY.isoformat())["conversations"] if c["id"] == conv["id"]][0]
        self.assertEqual(after["summary"], "A routine check-up.")
        self.assertIn("Sam goes back to the dentist in six months", [m["text"] for m in after["memories"]])
        self.assertIn("Floss more on the left side", [t["title"] for t in after["tasks"]])
        ambient.import_all(self.store)
        again = [c for c in ambient.day(self.store, TODAY.isoformat())["conversations"] if c["id"] == conv["id"]][0]
        self.assertEqual(again["summary"], "A routine check-up.")

    def test_summarise_says_so_when_the_model_ignores_the_format(self):
        conv = ambient.day(self.store, TODAY.isoformat())["conversations"][0]
        with self.assertRaises(RuntimeError):
            ambient.summarise(self.store, conv["id"], lambda p, **kw: ("Sure! Here's a summary of it.", "Ollama test"))

    def test_keep_out_unknown(self):
        with self.assertRaises(KeyError):
            ambient.keep_out(self.store, "nope")


if __name__ == "__main__":
    unittest.main()
