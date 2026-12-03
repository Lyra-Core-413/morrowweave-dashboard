"""Memory you control.

A memory is in one of four states:
  pending   suggested by you or an agent, waiting for your Approve
  approved  remembered: agents, the bridge and the second brain can see it
  declined  you said no; it is never shown to anything
  kept_out  you took it back out of memory; nothing can see it until you let it back in

visible() is the only door out. Everything that gives memories to an agent goes through it.
"""
import datetime as dt
import uuid

MOVES = {
    "approve": ("pending", "approved"),
    "decline": ("pending", "declined"),
    "keep_out": ("approved", "kept_out"),
    "let_back_in": ("kept_out", "approved"),
}


def _items(store):
    return store.read("memories", default={"items": []})["items"]


def _norm(text):
    return " ".join(text.split()).lower()


def visible(store):
    """The approved memories. Nothing else ever leaves this module for an agent."""
    return [m for m in _items(store) if m.get("status") == "approved"]


def lists(store):
    items = _items(store)
    newest = lambda xs: sorted(xs, key=lambda m: m.get("created", ""), reverse=True)
    return {
        "waiting": newest([m for m in items if m.get("status") == "pending"]),
        "remembered": newest([m for m in items if m.get("status") == "approved"]),
        "kept_out": newest([m for m in items if m.get("status") == "kept_out"]),
    }


def suggest(store, text, tags=(), by="you", from_conv=None):
    text = " ".join(str(text or "").split())
    if not text:
        raise ValueError("a memory needs some words")
    if len(text) > 500:
        raise ValueError("keep a memory under 500 characters")
    with store.lock:
        items = _items(store)
        for m in items:
            if m.get("status") == "pending" and _norm(m["text"]) == _norm(text):
                return m
        item = {
            "id": "m-" + uuid.uuid4().hex[:10],
            "text": text,
            "tags": [str(t).strip().lower() for t in tags if str(t).strip()] or ["general"],
            "by": by,
            "status": "pending",
            "created": dt.date.today().isoformat(),
        }
        if from_conv:
            item["from_conv"] = from_conv
        items.append(item)
        store.write("memories", {"items": items})
        return item


def _move(store, move, mid):
    src, dest = MOVES[move]
    with store.lock:
        items = _items(store)
        for m in items:
            if m["id"] == mid:
                if m.get("status") != src:
                    raise ValueError("this memory is %s, so it cannot be moved that way" % m.get("status"))
                m["status"] = dest
                m["updated"] = dt.date.today().isoformat()
                store.write("memories", {"items": items})
                return m
        raise KeyError(mid)


def approve(store, mid):
    return _move(store, "approve", mid)


def decline(store, mid):
    return _move(store, "decline", mid)


def keep_out(store, mid):
    return _move(store, "keep_out", mid)


def let_back_in(store, mid):
    return _move(store, "let_back_in", mid)
