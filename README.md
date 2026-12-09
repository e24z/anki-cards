# anki-cards

An agent skill for learning with Anki. The agent teaches a topic in chat, writes the cards, checks them against SuperMemo's [Twenty rules of formulating knowledge](https://www.supermemo.com/en/blog/twenty-rules-of-formulating-knowledge) (Wozniak), and adds them to Anki over MCP. You review in Anki, and when a card doesn't make sense you flag it. A watcher then wakes the agent to explain the card and fix it.

```mermaid
flowchart LR
  T[Teach in chat<br/><i>explainer .md</i>] --> W[Write cards<br/><i>batch as JSON</i>]
  W --> C{Check batch<br/><i>lint_cards.py + read-through</i>}
  C -->|fails| W
  C -->|passes| A[Add to Anki<br/><i>add_notes via MCP</i>]
  A --> R([You review<br/><i>rate + flag</i>])
  R -->|red / orange flag, Again| X[Watcher wakes agent<br/><i>flags.ndjson</i>]
  X --> F[Explain + fix<br/><i>card or missing basics card</i>]
  F --> W
  R --> M([Mock / fresh questions<br/><i>answered cold</i>])
  M -->|misses| F
  M -->|next week / topic| T
```

The rating buttons measure **recall** and the flags measure **understanding**:

- red (⌘1): this doesn't make sense to me
- orange (⌘2): I recalled it but couldn't explain why

### Talking about the card on screen

This is the part that makes it feel live. While you review, you can just type "I don't like this one" or "why is it 3, not 4?" and the agent already knows which card you mean. You never paste or describe it. Two pieces make that work, and both are core features:

- **`review_context.py`, a prompt-submit hook.** If you've reviewed in the last 20 minutes, it attaches the card on screen (with the answer, and which side is showing) and your last few ratings to every message. Otherwise it prints nothing, so it costs nothing outside reviews.
- **`gui_current_card`, on demand.** This Anki MCP tool reads the card on screen whenever the agent needs a fresh look.

Both read the desktop app. They can't see AnkiWeb reviews on your phone, where the synced watcher covers Again instead.

## Why let the agent write the cards

The usual advice is to write your own flashcards. That advice comes from the generation effect: you remember what you produce yourself better than what you only read. This repo bets the other way. The effect is real, but it costs time on every card, and an agent cuts card-writing time so far that the trade no longer pays. You get many more good cards, made the moment you understand something, in time you'd otherwise have spent phrasing them. That gain outweighs whatever you lose by not having written them yourself.

The bet holds only if the cards stay good. A cheap card that breaks SuperMemo's rules turns into a leech and costs review time for years, so quality is what the setup protects. Every batch goes through `lint_cards.py` plus a read-through before it reaches Anki, and a flagged card gets rewritten rather than repeated.

Generation also isn't gone, just moved. You still produce answers: explaining things back during the teaching step, answering fresh variants of a card in chat, and doing mock questions cold. Those are the steps where producing the answer yourself tests understanding instead of only phrasing.

## What's in here

| Path | What it is | Portable? |
|---|---|---|
| `skills/anki-cards/SKILL.md` | The method: the loops, triage, SuperMemo's 20 rules applied, card patterns, the check every batch passes | Yes: [Agent Skills](https://agentskills.io) format, read by Claude Code, Codex and Pi |
| `skills/anki-cards/scripts/lint_cards.py` | Checks an `add_notes` JSON batch before it goes in (one question per card, short answer, has a *why* and a source, no sets, cue doesn't leak the answer) | Yes: plain Python |
| `skills/anki-cards/scripts/anki_mcp.py` | Calls the Anki MCP server from the command line (`LIST`, or `<tool> '<json>'`) | Yes: plain Python, no MCP client needed |
| `skills/anki-cards/scripts/watch_reviews.py` | Waits for a red/orange flag in a deck, prints it, exits | macOS (kqueue) |
| `skills/anki-cards/scripts/watch_synced.py` | Same, plus Again answers, plus phone reviews by syncing AnkiWeb every N seconds | macOS (kqueue) |
| `skills/anki-cards/scripts/review_context.py` | Prompt hook: attaches the card on screen and recent ratings to each message while you're reviewing | Any agent with a prompt-submit hook |
| `anki-addon/flag_events/` | Anki add-on that logs flag changes, Again answers and review events to `user_files/*.ndjson` | Anki desktop |
| `.claude-plugin/`, `.mcp.json` | Claude Code plugin wrapper: the skill plus the Anki MCP server | Claude Code only |

The portable core is the skill and the scripts. Only the wrappers are agent-specific.

## Setup

### Quick install (macOS)

With Anki desktop installed, add the plugin. The same marketplace works for both agents.

**Codex**, in a terminal:
```bash
codex plugin marketplace add e24z/anki-cards
```
```bash
codex plugin add anki-cards@e24z
```

**Claude Code**, in a session:
```
/plugin marketplace add e24z/anki-cards
/plugin install anki-cards@e24z
```

Either way you get the skill and the `anki` MCP server. Then start a new session and say **"set up Anki for me"**. The skill's first-time setup:
- asks first, then installs the Anki MCP Server add-on (AnkiWeb code `124672614`) through computer use
- copies in the `flag_events` add-on
- restarts Anki and checks the connection
- on Codex, also adds the review-context hook to `~/.codex/hooks.json`, since Codex plugins can't ship hooks

One difference on Codex: a background command that exits doesn't wake the agent, so the flag watcher has to run in the foreground (see below).

### Manual setup

1. **Anki side.** Install the Anki MCP Server add-on (Tools → Add-ons → Get Add-ons…, code `124672614`) (it serves `http://127.0.0.1:3141/` while Anki is open). Then link the flag add-on and restart Anki:
   ```bash
   ln -s "$PWD/anki-addon/flag_events" ~/Library/Application\ Support/Anki2/addons21/flag_events
   ```
2. **Agent side**, one of:
   - **Claude Code (plugin):** add this repo as a plugin. It brings the skill and the `anki` MCP server.
   - **Claude Code (skill only):** `ln -s "$PWD/skills/anki-cards" ~/.claude/skills/anki-cards`, then `claude mcp add --transport http anki http://127.0.0.1:3141/`.
   - **Codex:** link `skills/anki-cards` into your Codex skills folder and add the `anki` server to Codex's MCP config. Codex has [hooks](https://developers.openai.com/codex/hooks) including `UserPromptSubmit`, so `review_context.py` can be wired up there as well (untested).
   - **Pi:** link `skills/anki-cards` into `~/.pi/agent/skills/`. Pi has [no built-in MCP](https://pi.dev/), so the skill falls back to `scripts/anki_mcp.py` as a CLI.
3. **The review-context hook.** The plugin turns it on for every deck (`hooks/hooks.json`). If you install the skill only, or want it limited to one deck prefix in one project, add it to that project's `.claude/settings.local.json`. Don't do both, or every message gets the context twice:
   ```json
   {"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command",
     "command": "python3 /path/to/skills/anki-cards/scripts/review_context.py \"<Deck prefix>\" 20"}]}]}}
   ```

## How the wake-up works, and what doesn't port

The watcher is a script that blocks until Anki writes a flag, then exits. In Claude Code, a background command that exits wakes the agent, so you can review while the agent sits idle. Other agents can run the same script in the foreground: the agent's turn blocks until you flag something, and that works but ties up the chat.

Running the watcher as an MCP tool wouldn't help with that. An MCP call blocks the turn in the same way, and MCP clients don't wake an idle agent when the server sends a notification. The wake-on-exit behaviour is the one Claude Code-specific piece.
