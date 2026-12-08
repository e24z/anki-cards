"""UserPromptSubmit hook: tell the agent which Anki card is on screen and what the user just did.

Prints nothing (so it adds nothing to the conversation) unless the user reviewed a card in a deck
starting with DECK within the last WINDOW minutes. Reads the flag_events add-on's reviews.ndjson
(question shown / answer shown / rated) and asks the Anki MCP server for the card on screen.
Usage (in a project's .claude/settings.local.json): review_context.py CO3105 [window_minutes=20]
"""
import html, json, os, re, subprocess, sys, time

DECK = sys.argv[1] if len(sys.argv) > 1 else ""
WINDOW = float(sys.argv[2]) * 60 if len(sys.argv) > 2 else 20 * 60
LOG = os.path.expanduser("~/Library/Application Support/Anki2/addons21/flag_events/user_files/reviews.ndjson")
CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anki_mcp.py")
EASE = {1: "Again", 2: "Hard", 3: "Good", 4: "Easy"}

def call(tool, args):
    out = subprocess.run([sys.executable, CLI, tool, json.dumps(args)], capture_output=True, text=True, timeout=4).stdout
    r = json.loads(out)
    return json.loads(r["content"][0]["text"]) if r.get("content") else {}

def plain(h, limit=None):
    h = re.sub(r"<style>.*?</style>", "", h, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", " ", h.replace("<br>", "\n")))
    t = "\n".join(re.sub(r"(?<=\S)[ \t]+", " ", l).rstrip() for l in t.splitlines()).strip()
    return t if limit is None or len(t) <= limit else t[:limit] + "…"

def main():
    try:
        if time.time() - os.path.getmtime(LOG) > WINDOW:
            return
        with open(LOG) as f:
            lines = f.readlines()[-200:]
    except OSError:
        return
    events = []
    for l in lines:
        try:
            e = json.loads(l)
        except ValueError:
            continue
        if (e.get("deck") or "").startswith(DECK) and time.time() - e["at"] <= WINDOW:
            events.append(e)
    if not events:
        return
    out = ["[Anki review context, added automatically by a hook; the user is reviewing right now]"]
    try:
        cur = call("gui_current_card", {"include_answer": True}).get("cardInfo")
    except Exception:
        cur = None
    if cur and (cur.get("deckName") or "").startswith(DECK):
        f = {k: v["value"] for k, v in cur.get("fields", {}).items()}
        shown = events[-1]["event"] if events[-1]["card"] == cur.get("cardId") else "question"
        out.append(f"On screen ({cur.get('deckName')}, note {cur.get('noteId')}, "
                   f"{'answer revealed' if shown in ('answer_shown',) else 'question side'}):")
        for k, v in f.items():
            out.append(f"  {k}: {plain(v)}")
    rated = [e for e in events if e["event"] == "rated"][-6:]
    if rated:
        try:
            notes = {n["noteId"]: n for n in call("notes_info", {"notes": list({e["note"] for e in rated})}).get("notes", [])}
        except Exception:
            notes = {}
        out.append("Recent ratings (oldest first):")
        for e in rated:
            n = notes.get(e["note"], {}).get("fields", {})
            front = plain((n.get("Front") or n.get("Text") or {}).get("value", ""), 90).replace("\n", " ")
            ago = int((time.time() - e["at"]) // 60)
            out.append(f"  {EASE.get(e.get('ease'), e.get('ease'))}, {ago} min ago: {front} (note {e['note']})")
    print("\n".join(out))

try:
    main()
except Exception:
    pass  # never block or clutter the user's message
