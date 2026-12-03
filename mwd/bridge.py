"""The bridge's own log: one line per tool call, written by the tool itself.

The dashboard reads this log to say which tools really ran during a reply. What an agent
claims it did is never used for that.
"""
import json
import time


def _path(store):
    return store.data / "bridge-log.jsonl"


def log_call(store, tool, args):
    rec = {"at": time.time(), "tool": tool, "args": {k: str(v)[:200] for k, v in (args or {}).items()}}
    with store.lock:
        store.data.mkdir(parents=True, exist_ok=True)
        with open(_path(store), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")


def between(store, t0, t1):
    p = _path(store)
    if not p.exists():
        return []
    out = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if t0 <= rec.get("at", 0) <= t1:
                out.append(rec)
    return out
