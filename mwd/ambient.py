"""Ambient: what your AI heard today. Hearing is not remembering.

Conversations come from files dropped into inbox/ambient/ (any depth): .md and .txt (Bee's `bee sync`,
Plaud, Limitless), .json (Omi's transcript_segments shape, or a simple {title, date, time, summary,
transcript}) and .srt. They are kept in data/ambient.json and shown only in the Ambient section.
No agent, the bridge or the second brain ever reads a transcript. What is worth keeping becomes a
*suggestion*: memories wait for your Approve, to-dos go to Board > To sort.
"""
import datetime as dt
import hashlib
import json
import re

from mwd import memory, tasks

DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")
SPEAKER = re.compile(r"^\s*([A-Z][\w .'\-]{0,30}?):\s+(.+)$")
TODO = re.compile(r"\b(?:remind me to|i need to|i have to|don'?t let me forget to)\s+(.+)", re.I)
KEEP = re.compile(r"\b(?:i (?:really )?(?:like|love|prefer)|my favou?rite|i work best|remember that|i always)\b", re.I)
SKIP_NAMES = {"facts.md", "todos.md", "summary.md"}
TYPES = {".md", ".txt", ".json", ".srt"}


# -- readers -------------------------------------------------------------------------------------------

def _title_from(rel):
    stem = rel.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
    words = re.sub(r"[-_]+", " ", stem).strip()
    return (words[:1].upper() + words[1:]) or "Conversation"


def _date_from(rel):
    m = DATE.search(rel)
    return m.group(1) if m else ""


def _line(raw):
    m = SPEAKER.match(raw)
    if m:
        return {"speaker": m.group(1).strip(), "text": m.group(2).strip()}
    return {"speaker": "", "text": raw.strip()}


def _front(text):
    meta = {}
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            for row in text[3:end].strip().splitlines():
                if ":" in row:
                    k, v = row.split(":", 1)
                    meta[k.strip().lower()] = v.strip().strip("'\"")
            text = text[end + 4:].lstrip("\n")
    return meta, text


def parse_text(text, rel):
    meta, body = _front(text)
    summary, lines, section = [], [], None
    for raw in body.splitlines():
        if raw.startswith("#"):
            name = raw.lstrip("#").strip().lower()
            section = "summary" if name == "summary" else "transcript" if name in ("transcript", "conversation") else "other"
            continue
        if not raw.strip():
            continue
        if section == "summary":
            summary.append(raw.strip())
        elif section in (None, "transcript"):
            lines.append(_line(raw))
    return {"title": meta.get("title") or _title_from(rel), "date": meta.get("date") or _date_from(rel),
            "time": meta.get("time", "")[:5], "source": meta.get("source", ""), "summary": " ".join(summary),
            "lines": lines}


def parse_json(text, rel):
    d = json.loads(text)
    if not isinstance(d, dict):
        raise ValueError("expected a JSON object")
    if "transcript_segments" in d:  # Omi
        s = d.get("structured") or {}
        started = str(d.get("started_at") or d.get("created_at") or "")
        return {"title": s.get("title") or _title_from(rel), "date": started[:10] or _date_from(rel),
                "time": started[11:16], "source": d.get("source") or "Omi", "summary": s.get("overview", ""),
                "lines": [{"speaker": str(x.get("speaker_name") or x.get("speaker") or ""), "text": str(x.get("text", "")).strip()}
                          for x in d["transcript_segments"] if str(x.get("text", "")).strip()]}
    raw = d.get("transcript") or []
    if isinstance(raw, str):
        lines = [_line(r) for r in raw.splitlines() if r.strip()]
    else:
        lines = [{"speaker": str(x.get("speaker", "")), "text": str(x.get("text", "")).strip()} for x in raw if str(x.get("text", "")).strip()]
    return {"title": d.get("title") or _title_from(rel), "date": str(d.get("date") or _date_from(rel))[:10],
            "time": str(d.get("time") or "")[:5], "source": d.get("source", ""), "summary": d.get("summary", ""), "lines": lines}


def parse_srt(text, rel):
    lines = []
    for raw in text.splitlines():
        r = raw.strip()
        if not r or r.isdigit() or "-->" in r:
            continue
        lines.append(_line(r))
    return {"title": _title_from(rel), "date": _date_from(rel), "time": "", "source": "", "summary": "", "lines": lines}


def parse_file(path, rel):
    text = path.read_text(encoding="utf-8")
    ext = path.suffix.lower()
    if ext == ".json":
        return parse_json(text, rel)
    if ext == ".srt":
        return parse_srt(text, rel)
    return parse_text(text, rel)


# -- what is worth keeping -------------------------------------------------------------------------------

def demo_rules(lines, name):
    """Set rules that work with nothing installed: the owner's own words only."""
    mems, todos = [], []
    for ln in lines:
        if ln["speaker"] and ln["speaker"].lower() != name.lower():
            continue
        text = ln["text"].strip()
        t = TODO.search(text)
        if t:
            task = t.group(1).strip().rstrip(".!")
            todos.append(task[:1].upper() + task[1:])
        elif KEEP.search(text):
            mems.append("%s said: “%s”" % (name, text))
    return mems, todos


def _suggest(store, conv, mems, todos):
    for text in mems:
        memory.suggest(store, text, tags=["ambient"], by="ambient", from_conv=conv["id"])
    for text in todos:
        tasks.add(store, text, lane="sort", owner="", from_conv=conv["id"])


# -- import ----------------------------------------------------------------------------------------------

def _items(store):
    return store.read("ambient", default={"items": []})["items"]


def import_all(store):
    root = store.inbox
    with store.lock:
        known = {c["id"]: c for c in _items(store)}
        seen, skipped, added = set(), [], 0
        name = (store.read("profile", default={}) or {}).get("name", "me")
        if root.exists():
            for f in sorted(root.rglob("*")):
                rel = f.relative_to(root).as_posix()
                if not f.is_file() or f.suffix.lower() not in TYPES or f.name in SKIP_NAMES or any(p.startswith(".") for p in rel.split("/")):
                    continue
                cid = "c-" + hashlib.sha1(rel.encode("utf-8")).hexdigest()[:12]
                seen.add(cid)
                mtime = f.stat().st_mtime
                old = known.get(cid)
                if old and old.get("mtime") == mtime:
                    continue
                try:
                    conv = parse_file(f, rel)
                except (ValueError, UnicodeDecodeError, KeyError, TypeError):
                    skipped.append(rel)
                    continue
                conv.update({"id": cid, "file": rel, "mtime": mtime,
                             "status": old.get("status", "heard") if old else "heard",
                             "suggested": bool(old and old.get("suggested"))})
                if not conv["date"]:
                    conv["date"] = dt.date.fromtimestamp(mtime).isoformat()
                if old and old.get("summarised_by"):
                    conv["summary"], conv["summarised_by"] = old["summary"], old["summarised_by"]
                known[cid] = conv
                if not conv["suggested"]:
                    _suggest(store, conv, *demo_rules(conv["lines"], name))
                    conv["suggested"] = True
                    added += 1
        items = [c for cid, c in known.items() if cid in seen]
        store.write("ambient", {"items": items})
        return {"added": added, "skipped": skipped}


def _from(store, cid):
    mems = [m for m in memory.lists(store)["waiting"] + memory.lists(store)["remembered"] if m.get("from_conv") == cid]
    tks = [t for t in store.read("tasks", default={"items": []})["items"] if t.get("from_conv") == cid and t.get("lane") in ("sort", "mine", "wait")]
    return mems, tks


def day(store, date):
    import_all(store)
    items = _items(store)
    out, kept = [], []
    for c in items:
        view = {k: v for k, v in c.items() if k not in ("mtime",)}
        if c.get("status") == "kept_out":
            kept.append({k: view[k] for k in ("id", "title", "date", "time", "source")})
            continue
        if c.get("date") != date:
            continue
        mems, tks = _from(store, c["id"])
        view["memories"] = [{"id": m["id"], "text": m["text"], "status": m["status"]} for m in mems]
        view["tasks"] = [{"id": t["id"], "title": t["title"], "lane": t["lane"]} for t in tks]
        out.append(view)
    out.sort(key=lambda c: (c.get("time") or "99", c["title"]))
    worth = sum(len(c["memories"]) + len(c["tasks"]) for c in out)
    dates = sorted({c["date"] for c in items if c.get("status") != "kept_out" and c.get("date")}, reverse=True)
    return {"date": date, "conversations": out, "kept_out": kept, "dates": dates,
            "counts": {"heard": len(out), "worth_keeping": worth}}


def counts(store, date):
    d = day(store, date)
    return d["counts"]


# -- keep out a whole conversation -------------------------------------------------------------------------

def _set_status(store, cid, status):
    items = _items(store)
    for c in items:
        if c["id"] == cid:
            c["status"] = status
            store.write("ambient", {"items": items})
            return c
    raise KeyError(cid)


def keep_out(store, cid):
    with store.lock:
        conv = _set_status(store, cid, "kept_out")
        mems = store.read("memories", default={"items": []})["items"]
        for m in mems:
            if m.get("from_conv") == cid and m.get("status") in ("pending", "approved"):
                m["held_from"] = m["status"]
                m["status"] = "kept_out" if m["status"] == "approved" else "declined"
        store.write("memories", {"items": mems})
        tks = store.read("tasks", default={"items": []})["items"]
        for t in tks:
            if t.get("from_conv") == cid and t.get("lane") == "sort":
                t["held_from"], t["lane"] = "sort", "held"
        store.write("tasks", {"items": tks})
        return conv


def let_back_in(store, cid):
    with store.lock:
        conv = _set_status(store, cid, "heard")
        mems = store.read("memories", default={"items": []})["items"]
        for m in mems:
            if m.get("from_conv") == cid and m.get("held_from"):
                m["status"] = m.pop("held_from")
        store.write("memories", {"items": mems})
        tks = store.read("tasks", default={"items": []})["items"]
        for t in tks:
            if t.get("from_conv") == cid and t.get("held_from"):
                t["lane"] = t.pop("held_from")
        store.write("tasks", {"items": tks})
        return conv


# -- summarise with a local model ---------------------------------------------------------------------------

def summarise(store, cid, runner):
    """Ask a local model (Ollama) for a summary and suggestions. The transcript stays on this PC."""
    conv = next((c for c in _items(store) if c["id"] == cid), None)
    if not conv or conv.get("status") == "kept_out":
        raise KeyError(cid)
    name = (store.read("profile", default={}) or {}).get("name", "me")
    transcript = "\n".join(("%s: %s" % (l["speaker"], l["text"])) if l["speaker"] else l["text"] for l in conv["lines"])
    prompt = ("Here is a conversation %s had. Reply with exactly these lines and nothing else:\n"
              "SUMMARY: one or two plain sentences\n"
              "REMEMBER: a fact about %s worth remembering (zero to three lines)\n"
              "TODO: a task %s said they need to do (zero to three lines)\n\n%s") % (name, name, name, transcript[:12000])
    reply, label = runner(prompt, context="You summarise conversations briefly and invent nothing.", history=[], message=prompt)
    summary, mems, todos = "", [], []
    for row in reply.splitlines():
        k, _, v = row.partition(":")
        v = v.strip()
        if not v:
            continue
        if k.strip().upper() == "SUMMARY":
            summary = v
        elif k.strip().upper() == "REMEMBER":
            mems.append(v)
        elif k.strip().upper() == "TODO":
            todos.append(v)
    if not (summary or mems or todos):
        raise RuntimeError("%s answered without SUMMARY, REMEMBER or TODO lines. Try again." % label)
    with store.lock:
        items = _items(store)
        for c in items:
            if c["id"] == cid and summary:
                c["summary"], c["summarised_by"] = summary, label
        store.write("ambient", {"items": items})
        _suggest(store, conv, mems[:3], todos[:3])
    return {"summary": summary, "memories": mems[:3], "tasks": todos[:3], "by": label}
