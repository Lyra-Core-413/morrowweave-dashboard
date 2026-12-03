"""The second brain: every note in the vault and every approved memory, as points grouped by tag."""
from mwd import memory, vault


def nodes(store):
    out = []
    for n in vault.list_notes(store):
        out.append({"id": "n:" + n["path"], "kind": "note", "title": n["heading"], "path": n["path"],
                    "group": (n["tags"] or ["notes"])[0], "tags": n["tags"], "date": n["date"]})
    for m in memory.visible(store):
        out.append({"id": "m:" + m["id"], "kind": "memory", "title": m["text"], "text": m["text"],
                    "group": (m.get("tags") or ["general"])[0], "tags": m.get("tags", []), "by": m.get("by"),
                    "heard": m.get("by") == "ambient"})
    groups = sorted({n["group"] for n in out})
    return {"nodes": out, "groups": groups}
