# MorrowWeave Agentic Dashboard

**Your agents, your day, what your AI heard, and a memory you control, on one private page on your own PC.**

A free, bare-bones agent dashboard for beginners. It needs one command, nothing to install beyond Python, and no account anywhere. It comes with demo data for a made-up person, Sam Rivera, so you can see it working before you make it yours.

> If this helped, all I ask is a sub: **[Subscribe on YouTube](https://www.youtube.com/channel/UCpHKLdmsvbM9BC6FI99L-mQ?sub_confirmation=1)**

## What's in it

| Section | What it does |
|---|---|
| **Home** | Clock, greeting, an Ask box for your agents, and your second brain turning behind it. It shows four counts and "what needs you". |
| **Today** | Next up, today's tasks and calendar, and the three days ahead. |
| **Board** | Four lanes: To sort, Yours today, Waiting on others, Done today. |
| **Agents** | Chat with Demo, Ollama, Claude Code, Codex or Hermes. Each reply says who answered and which tools really ran. |
| **Ambient** | What your AI heard today, from a wearable like Bee or Omi. What's worth keeping waits for your OK. |
| **Memory** | What your agents may remember. **Approve**, **Decline**, **Keep out of memory**, **Let back in**. |
| **Notes** | Your agents' shared notebook. It is an Obsidian vault: rules, a "read first" page, a handoff and daily notes. |
| **Second brain** | Every note and approved memory as a point of light in 3D, grouped by tag. Click one to read it. |

Behind all of it is a **sign-in**. You pick a password the first time.

## Level 1: Run it

You need [Python 3.9 or newer](https://www.python.org/downloads/). Nothing else.

```
git clone https://github.com/Lyra-Core-413/morrowweave-dashboard.git
cd morrowweave-dashboard
python serve.py
```

Your browser opens at `http://127.0.0.1:8840/`. Pick a password, and you're in.

**You should now see:** Sam's day on Home. Ask "what's on today?" and the **Demo** agent answers. Ask it to "remember that I like tea", then open **Memory**: it's waiting there for your Approve. Nothing is remembered until you say so.

Useful commands:

```
python serve.py --reset-demo        # put Sam's demo data back (keeps your password)
python serve.py --reset-password    # forgot it? pick a new one in the browser
python serve.py --port 8841         # if 8840 is taken
```

## Level 2: Make it private and real

The Demo agent only has set replies. For real answers that never leave your PC, add a local model:

1. Install [Ollama](https://ollama.com).
2. Run `ollama pull llama3.2`.
3. Open **Agents** and press **Look again for installed agents**.

**You should now see:** the Ollama card turns green. Ask it about your day. It reads only three things: the vault's "Read first" page, today, and the memories you approved.

## Level 3: Ambient AI: what your AI heard

Wear an AI pin or pendant, and its conversations can show up on the **Ambient** page. Sam's demo day already has some.

Drop transcript files into `inbox/ambient/` (any folder depth), then press **Check the inbox**:

| From | How |
|---|---|
| **Bee** | Turn on Developer Mode in the Bee app, install the [Bee CLI](https://docs.bee.computer/docs/sync), and run `bee sync`. Put (or point) its `bee-sync` folder inside `inbox/ambient/`. Its `conversations/` Markdown files are read as they are. |
| **Omi** | Save conversations as JSON (the `transcript_segments` shape). |
| **Plaud, Limitless, anything else** | `.txt`, `.md` or `.srt` files. `Name: words` lines become speakers. A date in the file or folder name sets the day. |

**Hearing is not remembering.** A transcript stays on the Ambient page. No agent, the bridge and the second brain never read it. Things you said that are worth keeping ("I really like…", "remind me to…") become *suggestions*. Memories wait in Memory for your Approve, and to-dos go to Board → To sort. **Keep out this conversation** removes it and everything that came from it. With Ollama installed, **Summarise with Ollama** writes a better summary, all on your PC.

**You should now see:** on Home, "3 conversations heard today · 3 worth keeping". Approve "I really like spicy ramen" in Memory, and it glows mint in the second brain.

## Level 4: Agents that remember (the MCP bridge)

`mcp_server.py` is a small [MCP](https://modelcontextprotocol.io) server. Agents start it themselves and get four **read-only** tools:

| Tool | What it gives |
|---|---|
| `read_note` | One note from the vault |
| `search_notes` | Notes that contain some words |
| `list_recent_notes` | The newest dated notes |
| `read_memory` | Your **approved** memories only. Kept-out ones never appear. |

Every call is written to `data/bridge-log.jsonl`. The dashboard reads that log to show which tools really ran during a reply. It never trusts what the agent says it did.

**Hermes** ([Hermes Agent](https://github.com/NousResearch/hermes-agent)):

```
hermes mcp add morrowweave --command python --args /full/path/to/morrowweave-dashboard/mcp_server.py
hermes mcp test morrowweave
```

**Claude Code:** nothing to set up. When you pick Claude Code on the Agents page, the dashboard hands it the bridge for that chat. To use the bridge in your own Claude Code sessions too:

```
claude mcp add morrowweave -- python /full/path/to/morrowweave-dashboard/mcp_server.py
```

**You should now see:** ask Hermes "what did the agents learn this week?". Its reply ends with `tools run: list_recent_notes, read_note`.

**Obsidian:** open the `vault/` folder as a vault (or press **Open in Obsidian** on the Notes page). Write your own notes there and the agents and the second brain pick them up.

## Level 5: Build it like an engineer

This dashboard was built the way I now build everything:

1. **Grill:** the AI asks you questions until the plan is clear.
2. **Spec:** one short page (see [docs/SPEC.md](docs/SPEC.md)).
3. **Tickets:** small steps (see [docs/TICKETS.md](docs/TICKETS.md)).
4. **Test first:** a failing test, then the code.

The skills for this are free: [Matt Pocock's skills](https://github.com/mattpocock/skills). Pick one thing you want this dashboard to do, and build it that way. A new section is one file in `web/sections/` and one line in `web/app.js`.

## Don't trust me, run the tests

```
python -m unittest
```

Four promises are tests you can read and run yourself:

1. **Kept out stays out.** A memory you keep out never reaches an agent, the MCP bridge or the second brain ([tests/test_privacy.py](tests/test_privacy.py)).
2. **Nothing is remembered without your Approve.** Agents can only suggest ([tests/test_privacy.py](tests/test_privacy.py)).
3. **Hearing is not remembering.** A transcript never reaches an agent, the bridge or the brain, and keeping out a conversation takes everything that came from it ([tests/test_privacy.py](tests/test_privacy.py)).
4. **It answers your PC only.** It listens on 127.0.0.1, refuses other addresses, refuses pages pretending to be it, and refuses writes from other sites ([tests/test_server.py](tests/test_server.py)).

## Where your things go

- `inbox/ambient/` holds your transcripts; git ignores it.
- `data/` holds your tasks, calendar, memories, the hash of your password, and the bridge log. `vault/` holds your notes. Both stay on your PC, and git ignores both.
- **Demo and Ollama** send nothing anywhere.
- **Claude Code, Codex and Hermes** send what they're given to their own provider (Anthropic, OpenAI, or whatever Hermes is set to use). What they're given: the "Read first" page, today's tasks and calendar, approved memories, and whatever they read through the bridge. Each agent card says where it sends.
- The dashboard never connects to your mail or calendar. `data/calendar.json` is a plain file you can edit.

## Make it yours

- Your name and headline: `data/profile.json`.
- Your tasks and calendar: use the Board, or edit `data/tasks.json` and `data/calendar.json`.
- Your notes: anything in `vault/`. Add `tags: [something]` at the top of a note to place it in the second brain.
- Start clean: delete the demo notes in `vault/` and the items in `data/*.json`.

## Licence

MIT, see [LICENSE](LICENSE). Three.js (in `web/vendor/`) is MIT, © three.js authors.

> Built with AI agents, test first. If it helped you, **[subscribe on YouTube](https://www.youtube.com/channel/UCpHKLdmsvbM9BC6FI99L-mQ?sub_confirmation=1)**. That's all I ask.
