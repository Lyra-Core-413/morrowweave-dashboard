# Tickets

Each ticket is built test-first: a failing test, then the code, then all tests passing.

1. **Store and demo data.** JSON store with atomic writes. Seed from `demo/` on the first run, and reset it on request. Demo data for Sam Rivera.
2. **Memory.** Suggest, approve, decline, keep out and let back in. `visible()` returns approved memories only.
3. **Tasks.** Board lanes and their actions, Add, and the Today view (counts, next up, calendar for today and the next three days).
4. **Vault.** List, read (no path escape), search, recent, the special pages, and daily notes by agent with their "Learned" line.
5. **Auth.** Set the password once, check it, sessions and sign-out, and reset.
6. **Agents.** Find what is installed. The context builder uses approved memories only. The Demo agent's replies. `REMEMBER:` lines become suggestions. Tools that ran are read from the bridge log.
7. **Second brain.** Nodes from notes and approved memories, grouped by tag.
8. **Server.** Routes, the sign-in gate, refusing anything not from this PC, a Host check, and a same-origin check on writes.
9. **MCP bridge.** initialize, tools/list and tools/call over stdio, plus the log.
10. **Web.** The shell (sidebar and sign-in) and the eight sections. The brain is drawn in 3D, with a 2D fallback.
11. **README.** The four levels, the three promises, the one ask, and setup for Hermes and Claude Code.
12. **Personal-data scan** before anything is published.

## Ambient

13. **Readers:** `.md`/`.txt` (frontmatter, `## Summary`, `Speaker: text` lines, date from frontmatter or path), Omi `.json`, simple `.json`, `.srt`.
14. **Import:** scan `inbox/ambient/`, give each file a stable id, keep conversations in `data/ambient.json`, make suggestions once.
15. **Keep out / let back in** for a whole conversation, together with what came from it.
16. **Privacy tests** (promise 4), plus Home counts and the brain colour.
17. **Server routes and the Ambient section**, Summarise with Ollama, Home line.
18. **README:** the ambient level, `bee sync`, other wearables.
