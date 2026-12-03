import unittest

from mwd import tasks
from tests.helpers import TODAY, cleanup, fresh_store


class TasksTest(unittest.TestCase):
    def setUp(self):
        self.store = fresh_store()

    def tearDown(self):
        cleanup(self.store)

    def lane_ids(self, lane):
        return [t["id"] for t in tasks.board(self.store, today=TODAY)[lane]]

    def test_board_has_four_lanes_with_demo_cards(self):
        b = tasks.board(self.store, today=TODAY)
        self.assertEqual(set(b), {"sort", "mine", "wait", "done"})
        for lane in ("sort", "mine", "wait"):
            self.assertTrue(b[lane], lane)

    def test_mine_moves_from_sort(self):
        tid = self.lane_ids("sort")[0]
        tasks.act(self.store, "mine", tid, today=TODAY)
        self.assertIn(tid, self.lane_ids("mine"))

    def test_not_mine_takes_it_off_the_board(self):
        tid = self.lane_ids("sort")[0]
        tasks.act(self.store, "not_mine", tid, today=TODAY)
        for lane in ("sort", "mine", "wait", "done"):
            self.assertNotIn(tid, self.lane_ids(lane))

    def test_done_then_reopen_goes_back(self):
        tid = self.lane_ids("wait")[0]
        tasks.act(self.store, "done", tid, today=TODAY)
        self.assertIn(tid, self.lane_ids("done"))
        tasks.act(self.store, "reopen", tid, today=TODAY)
        self.assertIn(tid, self.lane_ids("wait"))

    def test_waiting_needs_a_person(self):
        tid = self.lane_ids("mine")[0]
        with self.assertRaises(ValueError):
            tasks.act(self.store, "wait", tid, today=TODAY, who="")
        tasks.act(self.store, "wait", tid, today=TODAY, who="Priya", chase="2026-12-05")
        card = [t for t in tasks.board(self.store, today=TODAY)["wait"] if t["id"] == tid][0]
        self.assertEqual(card["waiting_on"], "Priya")
        self.assertEqual(card["chase"], "2026-12-05")

    def test_done_yesterday_is_not_in_done_today(self):
        items = self.store.read("tasks")["items"]
        items[0]["lane"] = "done"
        items[0]["done_on"] = "2026-12-01"
        self.store.write("tasks", {"items": items})
        self.assertNotIn(items[0]["id"], self.lane_ids("done"))

    def test_add(self):
        t = tasks.add(self.store, "Buy milk", lane="mine", owner="me")
        self.assertIn(t["id"], self.lane_ids("mine"))
        with self.assertRaises(ValueError):
            tasks.add(self.store, "  ")
        with self.assertRaises(ValueError):
            tasks.add(self.store, "x", lane="nowhere")

    def test_unknown_action(self):
        with self.assertRaises(ValueError):
            tasks.act(self.store, "explode", self.lane_ids("mine")[0], today=TODAY)

    def test_today_view(self):
        v = tasks.today(self.store, today=TODAY)
        self.assertEqual(v["date"], TODAY.isoformat())
        self.assertEqual(v["counts"]["mine"], len(self.lane_ids("mine")))
        self.assertIn("memories_waiting", v["counts"])
        self.assertTrue(v["next_up"])
        self.assertLessEqual(len(v["top"]), 3)
        self.assertTrue(v["calendar"])
        self.assertEqual(len(v["ahead"]), 3)
        self.assertEqual(v["ahead"][0]["date"], "2026-12-03")


if __name__ == "__main__":
    unittest.main()
