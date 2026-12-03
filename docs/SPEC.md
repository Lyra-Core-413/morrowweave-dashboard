# MorrowWeave Agentic Dashboard: spec

Agreed section by section on Dec 2, 2026.

## What it is

A free, bare-bones agent dashboard that a beginner can clone and run with one command. It puts your agents, your day and a memory you control on one private page on your own PC. It comes with demo data for a made-up person, Sam Rivera, who has a day job and is building a first app on the side. The only thing it asks of anyone is a YouTube sub.

## Base

- Plain Python 3 with the standard library only, and plain JavaScript. No install step and no build step. Start it with `python serve.py`.
- Data is JSON files in `data/`. They are copied from `demo/` on the first run, and `python serve.py --reset-demo` puts them back. It never connects to mail, a calendar or any other outside service.
- The server listens on 127.0.0.1 only. A request from any other address is refused, and so is a request whose Host header is not local.
- Licence: MIT. Three.js r170 is vendored under its own MIT licence.

## Sections

1. **Sign-in.** On the first run you pick a password. Only its PBKDF2 hash is kept, in `data/auth.json`. Sessions use a cookie (HttpOnly, SameSite=Strict). There is a Sign out button. `python serve.py --reset-password` clears the password.
2. **Home.**
   - The scene: a clock, a greeting and the day's headline, with the Ask box and a chip per agent. The answer shows under the box, and the second brain turns behind it all.
   - Four counts, each one opening its section: Yours today, Waiting on others, Memories to review, Done today.
   - Two panels: What needs you (the top three tasks today, plus memories waiting) and What the agents did (each agent's latest daily note and its "Learned" line).
3. **Today.** The date and the counts, Next up, today's calendar and the next three days. Tasks can be ticked done here.
4. **Board.** Four lanes: To sort, Yours today, Waiting on others, Done today. A card's buttons are Mine, Not mine, Done, Reopen, and Waiting (with who and a chase date). An Add box takes a title, who it's for and a lane.
5. **Agents.**
   - The Demo agent is always on. Ollama, Claude Code, Codex and Hermes show up only when found on the PC; otherwise their card says how to get them.
   - Chat history is kept in the browser, with New chat and Stop.
   - An agent is given the vault's Read first page, today's tasks and approved memories only.
   - Each reply names which agent answered and which bridge tools really ran. The tools are read from the bridge's own log for the time of that reply, never from what the agent says.
   - An agent can only suggest a memory, with a `REMEMBER:` line. That suggestion waits in Memory.
6. **Memory.** Three lists:
   - Waiting for you, with Approve and Decline.
   - Remembered, with Keep out of memory.
   - Kept out, with Let back in.
7. **Notes.** The vault shown inside the dashboard: Read first (CURRENT), Rules (PROTOCOL), Handoff, and the daily notes by agent. It has a search box and an Open in Obsidian button. It is read-only here.
8. **Second brain.** Full screen 3D, falling back to 2D. Notes and approved memories are points, grouped by tag. Click a point to read it. It holds still when reduced motion is on.

## The MCP bridge

`python mcp_server.py` is a standard-library MCP server over stdio with four read-only tools: `read_note`, `search_notes`, `list_recent_notes` and `read_memory`. `read_memory` gives approved memories only. Each call is recorded in `data/bridge-log.jsonl`, with the time, the tool and its arguments.

## The three promises, each a test

1. Something kept out never reaches an agent's context, the bridge or the second brain (`tests/test_privacy.py`).
2. Nothing is remembered without Approve. Agents can only suggest (`tests/test_privacy.py`).
3. The server refuses anything not from this PC (`tests/test_server.py`).

## Out

Flow, operations, meetings, phone notifications, purpose and drift, firewall, grants, runs and sources, worlds, voices, workspace tasks, remote access, and starting work sessions. There are no prices or sales anywhere.

## Ambient (added Dec 2, 2026)

"What your AI heard today." Conversations from a wearable, with one rule: **hearing is not remembering.**

- **In:** files dropped into `inbox/ambient/` (any depth): `.md` and `.txt` (Bee's `bee sync` output, Plaud, Limitless), `.json` (Omi's `transcript_segments` shape, or a simple `{title, date, time, summary, transcript}`) and `.srt`. Import runs at start-up and on Refresh. Demo transcripts for Sam come from `demo/ambient/`.
- **Each conversation** has a title, date, time, source, summary and transcript. It lives in Ambient only. Agents, the bridge and the second brain never see a raw transcript.
- **Suggestions:** on import, the Demo rules pull out things worth keeping ("I really like…", "remember…") as **memory suggestions**. Memories wait in Memory and need your Approve. To-dos ("I need to…", "remind me to…") become **task suggestions**, which go to Board → To sort. Each suggestion is made once per conversation. With Ollama, **Summarise with Ollama** rewrites the summary and adds suggestions, all on this PC.
- **Keep out a conversation:** it is hidden, its waiting suggestions are withdrawn, its approved memories are kept out, and its unsorted tasks leave the board. **Let back in** reverses all of that.
- **Home:** a "Heard today" count, and a line under the headline: "3 conversations today · 2 things worth keeping".
- **Second brain:** approved memories that came from ambient glow mint.
- **Promise 4, a test:** a transcript never reaches an agent, the bridge or the brain, and keeping out a conversation removes everything that came from it.
