"""Wait, without polling, until a card in DECK gets a red or orange flag; print it and exit.
Flags are the understanding axis (the rating buttons are recall, and aren't watched):
  red flag (Cmd+1)    = this doesn't make sense to me
  orange flag (Cmd+2) = I recalled it but couldn't explain why

Needs the Anki add-on addons21/flag_events, which appends one line to its
user_files/flags.ndjson whenever a flag changes. This script blocks on that file with
kqueue (macOS) and wakes only when Anki writes to it. A cursor file remembers how far it
has read, so flags set while no watcher is running are reported by the next one.
Run in the background; its exit wakes the agent.  Usage: watch_reviews.py "Henad::Cloud orientation"
"""
import json, os, select, subprocess, sys, time
DECK = sys.argv[1]
ANKI = os.path.expanduser("~/Library/Application Support/Anki2/addons21/flag_events/user_files")
LOG = os.path.join(ANKI, "flags.ndjson")
CURSOR = os.path.join(ANKI, "cursor-" + "".join(c if c.isalnum() else "_" for c in DECK))
CLI = os.path.join(os.path.dirname(__file__), "anki_mcp.py")
WATCH = {1: "red flag (doesn't make sense)", 2: "orange flag (recalled, can't explain)"}

os.makedirs(ANKI, exist_ok=True)
open(LOG, "a").close()
pos = int(open(CURSOR).read()) if os.path.exists(CURSOR) else os.path.getsize(LOG)

def new_events():
    global pos
    with open(LOG) as f:
        f.seek(pos)
        lines = f.readlines()
        pos = f.tell()
    events = [json.loads(l) for l in lines if l.strip()]
    return [e for e in events if e.get("flag") in WATCH and (e.get("deck") or "").startswith(DECK)]

def wait_for_write():
    fd = os.open(LOG, os.O_RDONLY)
    kq = select.kqueue()
    ev = select.kevent(fd, filter=select.KQ_FILTER_VNODE, flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                       fflags=select.KQ_NOTE_WRITE | select.KQ_NOTE_EXTEND)
    kq.control([ev], 1, None)  # blocks until Anki appends
    kq.close(); os.close(fd)

print("waiting for flags in", DECK, flush=True)
while True:
    found = new_events()
    open(CURSOR, "w").write(str(pos))
    if found:
        time.sleep(3)  # let a burst of flags land, then report them together
        found += new_events()
        open(CURSOR, "w").write(str(pos))
        notes = sorted({e["note"] for e in found if e.get("note")})
        try:  # card text is a convenience; report the flags even if the lookup fails
            info = json.loads(json.loads(subprocess.run([sys.executable, CLI, "notes_info", json.dumps({"notes": notes})],
                              capture_output=True, text=True).stdout)["content"][0]["text"]).get("notes", []) if notes else []
        except Exception:
            info = []
        by_id = {n["noteId"]: n for n in info}
        for e in found:
            n = by_id.get(e["note"], {}); f = n.get("fields", {})
            print(f"{WATCH[e['flag']]}: note {e['note']} card {e['card']}\n  front: {f.get('Front', {}).get('value')}\n  back: {f.get('Back', {}).get('value')}")
        sys.exit(0)
    wait_for_write()
