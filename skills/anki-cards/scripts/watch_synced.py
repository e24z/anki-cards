"""Wake the agent when a card in DECK is rated Again or flagged red/orange, on the laptop or the phone.

Laptop: no polling. The flag_events add-on appends a line to user_files/flags.ndjson on every
flag change and every Again answer; this script blocks on that file with kqueue and wakes only
when Anki writes to it.
Phone (AnkiWeb has no flags, so Again means "explain this"): every INTERVAL seconds of quiet it
syncs with AnkiWeb and checks the collection for Again/flags it hasn't seen. It never resolves a
full sync by itself: if AnkiWeb asks for upload/download, it reports that and exits.
Prints the hits and exits (the exit wakes the agent).  Usage: watch_synced.py "CO3105" [interval=120]
"""
import json, os, select, subprocess, sys, time
DECK = sys.argv[1]
INTERVAL = int(sys.argv[2]) if len(sys.argv) > 2 else 120
CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anki_mcp.py")
LOG = os.path.expanduser("~/Library/Application Support/Anki2/addons21/flag_events/user_files/flags.ndjson")
Q = {"Again": "rated:1:1", "red flag": "flag:1", "orange flag": "flag:2"}

def call(tool, args):
    r = json.loads(subprocess.run([sys.executable, CLI, tool, json.dumps(args)], capture_output=True, text=True).stdout)
    return json.loads(r["content"][0]["text"]) if r.get("content") else {}

def sync():
    job = call("sync", {}).get("job_id")
    for _ in range(60):
        time.sleep(2)
        s = call("sync", {"job_id": job})
        if s.get("status") != "running":
            if s.get("required") or s.get("legal_directions"):
                print("SYNC NEEDS A DECISION (not resolving automatically):", json.dumps(s)); sys.exit(0)
            return

def hits():
    found = {}
    for kind, q in Q.items():
        for i in call("find_notes", {"query": f'"deck:{DECK}*" {q}', "limit": 500}).get("noteIds", []):
            found.setdefault(i, kind)
    return found

def report(new):
    info = call("notes_info", {"notes": list(new)}).get("notes", [])
    for n in info:
        f = n["fields"]
        print(f"NEW {new[n['noteId']]}: note {n['noteId']}")
        for name, v in f.items():  # Basic has Front/Back, Cloze has Text/Back Extra
            print(f"  {name}: {v['value']}")
    sys.exit(0)

def wait_for_write(timeout):
    """Block until Anki appends to LOG, or until timeout seconds pass. True if written."""
    fd = os.open(LOG, os.O_RDONLY)
    kq = select.kqueue()
    ev = select.kevent(fd, filter=select.KQ_FILTER_VNODE, flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                       fflags=select.KQ_NOTE_WRITE | select.KQ_NOTE_EXTEND)
    got = kq.control([ev], 1, max(timeout, 0))
    kq.close(); os.close(fd)
    return bool(got)

os.makedirs(os.path.dirname(LOG), exist_ok=True)
open(LOG, "a").close()
pos = os.path.getsize(LOG)
while True:  # wait out Anki being closed
    try:
        sync(); seen = hits(); break
    except Exception:
        time.sleep(30)
print("watching", DECK, "(laptop: instant; phone: sync every", INTERVAL, "s); already seen:", len(seen), flush=True)
next_sync = time.time() + INTERVAL
while True:
    if wait_for_write(next_sync - time.time()):
        time.sleep(1)  # let a burst land
        with open(LOG) as f:
            f.seek(pos); lines = f.readlines(); pos = f.tell()
        new = {}
        for l in lines:
            try: e = json.loads(l)
            except ValueError: continue
            if not (e.get("deck") or "").startswith(DECK) or not e.get("note"):
                continue
            if e.get("ease") == 1: new[e["note"]] = "Again"
            elif e.get("flag") == 1: new[e["note"]] = "red flag"
            elif e.get("flag") == 2: new[e["note"]] = "orange flag"
        if new:
            report(new)
    else:
        next_sync = time.time() + INTERVAL
        try:
            sync(); now = hits()
        except Exception:
            continue
        new = {i: k for i, k in now.items() if i not in seen}
        if new:
            report(new)
