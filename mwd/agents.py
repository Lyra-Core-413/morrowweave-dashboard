"""Agents: who is installed, what they are given, and how a chat runs.

An agent is given three things and nothing else: the vault's Read first page, today's tasks and calendar,
and the memories you approved. It cannot save a memory. It can only suggest one with a REMEMBER: line,
which waits in Memory for your Approve.
"""
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

from mwd import bridge, memory, tasks, vault

OLLAMA = "http://127.0.0.1:11434"

AGENTS = [
    {"id": "demo", "name": "Demo", "sends_to": "Nowhere. Set replies, on this PC.",
     "how": ""},
    {"id": "ollama", "name": "Ollama", "sends_to": "Nowhere. A local model, on this PC.",
     "how": "Install Ollama from ollama.com, then run: ollama pull llama3.2"},
    {"id": "claude", "name": "Claude Code", "sends_to": "Anthropic",
     "how": "Install Claude Code (claude.com/claude-code) and run claude once to sign in."},
    {"id": "codex", "name": "Codex", "sends_to": "OpenAI",
     "how": "Install the Codex CLI (npm install -g @openai/codex) and run codex once to sign in."},
    {"id": "hermes", "name": "Hermes", "sends_to": "The model Hermes is set to use",
     "how": "Install Hermes Agent (github.com/NousResearch/hermes-agent), then connect the bridge: README, Level 3."},
]
IDS = [a["id"] for a in AGENTS]
REMEMBER = re.compile(r"^\s*REMEMBER:\s*(.+?)\s*$", re.M)
RUNNING = {}
RUNNING_LOCK = threading.Lock()


def ollama_models():
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=0.6) as r:
            return [m["name"] for m in json.loads(r.read().decode("utf-8")).get("models", [])]
    except Exception:
        return None


def detect(which=shutil.which, ollama_models=ollama_models):
    out = []
    models = ollama_models()
    for a in AGENTS:
        a = dict(a)
        if a["id"] == "demo":
            a["ready"] = True
        elif a["id"] == "ollama":
            a["ready"] = bool(models)
            a["models"] = models or []
            if models is not None and not models:
                a["how"] = "Ollama is running but has no model yet. Run: ollama pull llama3.2"
        else:
            a["ready"] = bool(which(a["id"]))
        out.append(a)
    return out


def build_context(store, today=None):
    today = today or dt.date.today()
    v = tasks.today(store, today=today)
    name = v["profile"].get("name", "the user")
    try:
        current = vault.read(store, "CURRENT.md")
    except ValueError:
        current = "(no Read first page yet)"
    lines = [
        "You are an agent on %s's MorrowWeave dashboard. Answer briefly and plainly." % name,
        "You cannot save memories. If you learn something worth remembering about %s, end your reply with one line" % name,
        "that starts with REMEMBER: and the fact. %s decides whether it is kept." % name,
        "",
        "## Read first (from the vault)",
        current.strip(),
        "",
        "## Today, %s" % v["date"],
    ]
    lines += ["- task: %s" % t["title"] for t in v["mine"]] or ["- no tasks"]
    lines += ["- %s %s (%s)" % (e.get("time", ""), e["title"], e.get("where", "")) for e in v["calendar"]]
    lines += ["", "## What %s approved for you to remember" % name]
    lines += ["- %s" % m["text"] for m in memory.visible(store)] or ["- nothing yet"]
    return "\n".join(lines)


def parse_suggestions(reply):
    texts = [m.group(1) for m in REMEMBER.finditer(reply or "")]
    clean = REMEMBER.sub("", reply or "").strip()
    return clean, texts


# -- the demo agent: set replies, so the dashboard works with nothing installed ---------------------------

def demo_reply(store, message, today=None):
    msg = (message or "").strip()
    low = msg.lower()
    v = tasks.today(store, today=today)
    m = re.search(r"\bremember(?: that)?\s+(.+)", msg, re.I)
    if m:
        fact = m.group(1).strip().rstrip(".")
        fact = fact[0].upper() + fact[1:]
        return ("I can't save that myself. I've put it in Memory for you to approve or decline.\nREMEMBER: %s." % fact)
    if re.search(r"\b(today|day|plan|next|schedule|calendar)\b", low):
        parts = ["Here's today."]
        if v["next_up"]:
            parts.append("Next up: %s." % v["next_up"]["title"])
        if v["top"]:
            parts.append("Yours today: " + "; ".join(t["title"] for t in v["top"]) + ".")
        if v["calendar"]:
            parts.append("Calendar: " + "; ".join("%s %s" % (e["time"], e["title"]) for e in v["calendar"]) + ".")
        return " ".join(parts)
    if re.search(r"\b(know|memory|memories|about me)\b", low):
        items = memory.visible(store)
        if not items:
            return "You haven't approved any memories yet."
        return "Here's what you've approved for me to remember:\n" + "\n".join("- " + i["text"] for i in items)
    if re.search(r"\b(learn|learned|agents|notes|yesterday)\b", low):
        latest = vault.latest_by_agent(store)
        if not latest:
            return "No agent has written a daily note yet."
        return "From the agents' latest notes:\n" + "\n".join(
            "- %s: %s" % (a, (n["learned"] or ["nothing"])[0]) for a, n in sorted(latest.items()))
    return ("I'm the demo agent: I answer from set replies, so this works with nothing installed. Try \"what's on today?\", "
            "\"what do you know about me?\", \"what did the agents learn?\" or \"remember that ...\". "
            "For real answers that stay on this PC, add Ollama (README, Level 2).")


# -- real agents ---------------------------------------------------------------------------------------

def _transcript(context, history, message):
    turns = [context, "", "## Conversation"]
    for h in (history or [])[-10:]:
        who = "You" if h.get("role") == "agent" else "User"
        turns.append("%s: %s" % (who, str(h.get("text", ""))[:2000]))
    turns.append("User: %s" % message)
    return "\n".join(turns)


def run_ollama(prompt, context="", history=None, message="", model=None, **kw):
    models = ollama_models() or []
    model = model if model in models else (models[0] if models else None)
    if not model:
        raise RuntimeError("Ollama has no model. Run: ollama pull llama3.2")
    msgs = [{"role": "system", "content": context}]
    for h in (history or [])[-10:]:
        msgs.append({"role": "assistant" if h.get("role") == "agent" else "user", "content": str(h.get("text", ""))})
    msgs.append({"role": "user", "content": message})
    body = json.dumps({"model": model, "messages": msgs, "stream": False}).encode("utf-8")
    req = urllib.request.Request(OLLAMA + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))["message"]["content"], "Ollama " + model


def _mcp_config(store):
    path = store.data / "mcp.json"
    cfg = {"mcpServers": {"morrowweave": {"command": sys.executable, "args": [str(store.root / "mcp_server.py")]}}}
    path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return str(path)


def _command(agent, store):
    exe = shutil.which(agent)
    if not exe:
        raise RuntimeError("%s is not installed" % agent)
    if agent == "claude":
        return [exe, "-p", "--output-format", "text", "--mcp-config", _mcp_config(store), "--strict-mcp-config",
                "--allowedTools", "mcp__morrowweave",
                "--disallowedTools", "Bash,Edit,Write,NotebookEdit,WebFetch,WebSearch"], "Claude Code"
    if agent == "codex":
        return [exe, "exec", "--sandbox", "read-only", "--skip-git-repo-check", "-"], "Codex"
    return [exe, "chat", "--query-file", "-", "--oneshot", "-Q"], "Hermes"


def run_cli(agent):
    def runner(prompt, store=None, chat_id=None, **kw):
        cmd, label = _command(agent, store)
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                cwd=str(store.vault), text=True, encoding="utf-8", errors="replace")
        if chat_id:
            with RUNNING_LOCK:
                RUNNING[chat_id] = proc
        try:
            out, err = proc.communicate(prompt, timeout=600)
        except subprocess.TimeoutExpired:
            proc.kill()
            raise RuntimeError("%s took longer than 10 minutes" % label)
        finally:
            with RUNNING_LOCK:
                RUNNING.pop(chat_id, None)
        if proc.returncode != 0:
            raise RuntimeError("%s stopped: %s" % (label, (err or out or "no output").strip()[-400:]))
        return out.strip(), label
    return runner


RUNNERS = {"ollama": run_ollama, "claude": run_cli("claude"), "codex": run_cli("codex"), "hermes": run_cli("hermes")}


def stop(chat_id):
    with RUNNING_LOCK:
        proc = RUNNING.pop(chat_id, None)
    if proc:
        proc.kill()
        return True
    return False


def chat(store, agent, message, history=None, today=None, runner=None, chat_id=None, model=None):
    if agent not in IDS:
        raise ValueError("unknown agent")
    message = str(message or "").strip()
    if not message:
        raise ValueError("say something first")
    t0 = time.time()
    if agent == "demo" and runner is None:
        reply, label = demo_reply(store, message, today=today), "Demo (set replies)"
    else:
        context = build_context(store, today=today)
        prompt = _transcript(context, history, message)
        reply, label = (runner or RUNNERS[agent])(prompt, store=store, context=context, history=history,
                                                  message=message, chat_id=chat_id, model=model)
    t1 = time.time()
    clean, texts = parse_suggestions(reply)
    suggested = [memory.suggest(store, t, tags=["from " + agent], by=agent) for t in texts]
    ran = [{"tool": r["tool"], "args": r.get("args", {})} for r in bridge.between(store, t0, t1)]
    return {"agent": agent, "answered_by": label, "reply": clean, "suggested": suggested, "tools": ran}
