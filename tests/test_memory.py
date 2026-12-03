import unittest

from mwd import memory
from tests.helpers import cleanup, fresh_store


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def test_demo_has_all_three_lists(self):
        lists = memory.lists(self.store)
        self.assertTrue(lists["waiting"])
        self.assertTrue(lists["remembered"])
        self.assertTrue(lists["kept_out"])

    def test_suggestion_waits_and_is_not_visible(self):
        item = memory.suggest(self.store, "Sam likes tea", tags=["life"], by="demo")
        self.assertEqual(item["status"], "pending")
        self.assertNotIn(item["id"], [m["id"] for m in memory.visible(self.store)])

    def test_approve_makes_visible(self):
        item = memory.suggest(self.store, "Sam likes tea")
        memory.approve(self.store, item["id"])
        self.assertIn(item["id"], [m["id"] for m in memory.visible(self.store)])

    def test_decline_never_visible(self):
        item = memory.suggest(self.store, "Sam likes tea")
        memory.decline(self.store, item["id"])
        self.assertNotIn(item["id"], [m["id"] for m in memory.visible(self.store)])

    def test_keep_out_and_let_back_in(self):
        item = memory.suggest(self.store, "Sam likes tea")
        memory.approve(self.store, item["id"])
        memory.keep_out(self.store, item["id"])
        self.assertNotIn(item["id"], [m["id"] for m in memory.visible(self.store)])
        self.assertIn(item["id"], [m["id"] for m in memory.lists(self.store)["kept_out"]])
        memory.let_back_in(self.store, item["id"])
        self.assertIn(item["id"], [m["id"] for m in memory.visible(self.store)])

    def test_cannot_keep_out_a_pending_one_or_approve_twice(self):
        item = memory.suggest(self.store, "Sam likes tea")
        with self.assertRaises(ValueError):
            memory.keep_out(self.store, item["id"])
        memory.approve(self.store, item["id"])
        with self.assertRaises(ValueError):
            memory.approve(self.store, item["id"])

    def test_unknown_id(self):
        with self.assertRaises(KeyError):
            memory.approve(self.store, "nope")

    def test_same_pending_suggestion_is_not_doubled(self):
        a = memory.suggest(self.store, "Sam likes tea")
        b = memory.suggest(self.store, "  sam likes TEA ")
        self.assertEqual(a["id"], b["id"])

    def test_empty_suggestion_refused(self):
        with self.assertRaises(ValueError):
            memory.suggest(self.store, "   ")


if __name__ == "__main__":
    unittest.main()
