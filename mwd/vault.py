"""The vault: the agents' shared notebook, plain Markdown that Obsidian opens as a vault.

Only files inside vault/ that end in .md can be read. Nothing here writes.
"""
import re
from pathlib import Path, PurePosixPath

DAILY = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9_-]+)\.md$")
DATED = re.compile(r"(\d{4}-\d{2}-\d{2})")
SPECIAL = {"CURRENT.md": "Read first", "PROTOCOL.md": "Rules", "HANDOFF.md": "Handoff"}


def _front(text):
    meta, body = {}, text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            for line in text[3:end].strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            body = text[end + 4:].lstrip("\n")
    tags = []
    raw = meta.get("tags", "")
    if raw:
        tags = [t.strip().strip("'\"").lower() for t in raw.strip("[]").split(",") if t.strip()]
    return meta, tags, body


def _title(body, fallback):
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def _safe(store, rel):
    rel = str(rel or "").replace("\\", "/")
    p = PurePosixPath(rel)
    if not rel or p.is_absolute() or ".." in p.parts or re.match(r"^[A-Za-z]:", rel) or p.suffix.lower() != ".md":
        raise ValueError("notes are read from inside the vault, and only .md files")
    full = (store.vault / Path(*p.parts)).resolve()
    if store.vault.resolve() not in full.parents or not full.is_file():
        raise ValueError("no such note")
    return full


def _info(store, full):
    rel = full.relative_to(store.vault.resolve()).as_posix()
    text = full.read_text(encoding="utf-8")
    meta, tags, body = _front(text)
    m = DAILY.match(full.name) if rel.startswith("notes/") else None
    date = m.group(1) if m else (DATED.search(full.name).group(1) if DATED.search(full.name) else None)
    kind = "special" if rel in SPECIAL else ("daily" if m else "note")
    return {"path": rel, "title": SPECIAL.get(rel) or _title(body, full.stem), "heading": _title(body, full.stem),
            "tags": tags, "agent": meta.get("agent") or (m.group(2) if m else None), "date": date, "kind": kind,
            "body": body}


def _all(store):
    root = store.vault.resolve()
    if not root.exists():
        return []
    return [_info(store, f) for f in sorted(root.rglob("*.md")) if not any(part.startswith(".") for part in f.relative_to(root).parts)]


def _strip(n):
    return {k: v for k, v in n.items() if k != "body"}


def list_notes(store):
    order = {"special": 0, "daily": 1, "note": 2}
    notes = _all(store)
    notes.sort(key=lambda n: (order[n["kind"]], "" if n["kind"] != "daily" else "~", n["path"]))
    daily = sorted([n for n in notes if n["kind"] == "daily"], key=lambda n: (n["date"], n["agent"] or ""), reverse=True)
    return [_strip(n) for n in notes if n["kind"] == "special"] + [_strip(n) for n in daily] + \
           [_strip(n) for n in notes if n["kind"] == "note"]


def read(store, rel):
    return _safe(store, rel).read_text(encoding="utf-8")


def search(store, query, limit=20):
    q = " ".join(str(query or "").split()).lower()
    if not q:
        return []
    hits = []
    for n in _all(store):
        text = n["body"]
        i = text.lower().find(q)
        if i == -1 and q not in n["title"].lower():
            continue
        start = max(0, i - 60) if i >= 0 else 0
        snippet = " ".join(text[start:start + 180].split())
        hits.append({"path": n["path"], "title": n["title"], "snippet": snippet})
    return hits[:limit]


def recent(store, limit=5):
    notes = [n for n in _all(store) if n["date"]]
    notes.sort(key=lambda n: (n["date"], n["path"]), reverse=True)
    return [_strip(n) for n in notes[:limit]]


def _section(body, name):
    out, on = [], False
    for line in body.splitlines():
        if line.startswith("## "):
            on = line[3:].strip().lower() == name
            continue
        if on and line.strip().startswith("- "):
            out.append(line.strip()[2:])
    return out


def latest_by_agent(store):
    latest = {}
    for n in _all(store):
        if n["kind"] != "daily":
            continue
        a = n["agent"]
        if a not in latest or n["date"] > latest[a]["date"]:
            latest[a] = {"agent": a, "date": n["date"], "path": n["path"], "learned": _section(n["body"], "learned"),
                         "worked_on": _section(n["body"], "worked on")}
    return latest
