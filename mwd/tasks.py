"""Tasks on the Board, and the Today view.

Lanes: sort (to sort), mine (yours today), wait (waiting on others), done.
"Not mine" takes a card off the board; it is kept in the file, not deleted.
"""
import datetime as dt
import uuid

from mwd import memory

LANES = ("sort", "mine", "wait", "done")
ACTIONS = ("mine", "not_mine", "done", "reopen", "wait")


def _items(store):
    return store.read("tasks", default={"items": []})["items"]


def _today(today):
    return (today or dt.date.today()).isoformat()


def _order(t):
    return (t.get("due") or "9999", t.get("title", "").lower())


def board(store, today=None):
    day = _today(today)
    out = {lane: [] for lane in LANES}
    for t in _items(store):
        lane = t.get("lane")
        if lane == "done" and t.get("done_on") != day:
            continue
        if lane in out:
            out[lane].append(t)
    for lane in ("sort", "mine", "wait"):
        out[lane].sort(key=_order)
    return out


def add(store, title, lane="sort", owner="", due=None, from_conv=None):
    title = " ".join(str(title or "").split())
    if not title:
        raise ValueError("a task needs a title")
    if lane not in ("sort", "mine", "wait"):
        raise ValueError("unknown lane")
    with store.lock:
        items = _items(store)
        item = {"id": "t-" + uuid.uuid4().hex[:10], "title": title[:200], "lane": lane, "owner": owner[:60]}
        if due:
            dt.date.fromisoformat(due)
            item["due"] = due
        if lane == "wait":
            item["waiting_on"] = owner[:60] or "someone"
        if from_conv:
            item["from_conv"], item["where"] = from_conv, "heard"
        items.append(item)
        store.write("tasks", {"items": items})
        return item


def act(store, action, tid, today=None, who=None, chase=None):
    if action not in ACTIONS:
        raise ValueError("unknown action")
    day = _today(today)
    with store.lock:
        items = _items(store)
        for t in items:
            if t["id"] != tid:
                continue
            if action == "mine":
                t["lane"], t["owner"] = "mine", "me"
            elif action == "not_mine":
                t["prev_lane"], t["lane"] = t.get("lane"), "not_mine"
            elif action == "done":
                if t.get("lane") != "done":
                    t["prev_lane"] = t.get("lane")
                t["lane"], t["done_on"] = "done", day
            elif action == "reopen":
                t["lane"] = t.get("prev_lane") if t.get("prev_lane") in ("sort", "mine", "wait") else "mine"
                t.pop("done_on", None)
            elif action == "wait":
                who = " ".join(str(who or "").split())
                if not who:
                    raise ValueError("say who you are waiting on")
                if chase:
                    dt.date.fromisoformat(chase)
                t["lane"], t["waiting_on"], t["chase"] = "wait", who[:60], chase or ""
            store.write("tasks", {"items": items})
            return t
        raise KeyError(tid)


def today(store, today=None):
    today = today or dt.date.today()
    day = today.isoformat()
    b = board(store, today=today)
    cal = store.read("calendar", default={"items": []})["items"]
    by_time = lambda e: e.get("time", "")
    ahead = []
    for n in (1, 2, 3):
        d = (today + dt.timedelta(days=n)).isoformat()
        ahead.append({"date": d, "events": sorted([e for e in cal if e.get("date") == d], key=by_time),
                      "due": [t for t in b["mine"] + b["wait"] if t.get("due") == d]})
    mine = b["mine"]
    from mwd import ambient  # late import: ambient uses this module
    heard = ambient.counts(store, day)
    return {
        "date": day,
        "profile": store.read("profile", default={"name": "there"}),
        "counts": {
            "mine": len(mine),
            "wait": len(b["wait"]),
            "sort": len(b["sort"]),
            "done_today": len(b["done"]),
            "memories_waiting": len(memory.lists(store)["waiting"]),
            "heard": heard["heard"],
            "worth_keeping": heard["worth_keeping"],
        },
        "next_up": mine[0] if mine else None,
        "top": mine[:3],
        "mine": mine,
        "done": b["done"],
        "calendar": sorted([e for e in cal if e.get("date") == day], key=by_time),
        "ahead": ahead,
    }
