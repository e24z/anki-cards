"""Flag events: append a line to user_files/flags.ndjson whenever a card's flag changes.

So a watcher outside Anki can wait for flags without polling (see the anki-cards skill's
watch_reviews.py). One JSON object per line: {"at", "card", "note", "deck", "flag"};
flag 0 means the flag was removed. Again answers are logged too, as {"at", "card", "note", "deck", "event": "answer", "ease": 1}.
Every review event (question shown, answer shown, rated) also goes to user_files/reviews.ndjson,
read by the anki-cards skill's review_context.py hook. Dec 2026.
"""
import json, os, time
from aqt import gui_hooks, mw

LOG = os.path.join(os.path.dirname(__file__), "user_files", "flags.ndjson")
known: dict[int, int] = {}

def flagged() -> dict[int, int]:
    return dict(mw.col.db.all("select id, flags & 7 from cards where flags & 7 != 0"))

def on_open() -> None:
    global known
    known = flagged()

def on_op(changes, handler) -> None:
    global known
    if not mw.col or not getattr(changes, "card", False):
        return
    now = flagged()
    changed = {cid: f for cid, f in now.items() if known.get(cid) != f}
    changed.update({cid: 0 for cid in known.keys() - now.keys()})
    known = now
    if not changed:
        return
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as out:
        for cid, f in changed.items():
            try:
                card = mw.col.get_card(cid)
                note, deck = card.nid, mw.col.decks.name(card.did)
            except Exception:
                note, deck = None, None
            out.write(json.dumps({"at": time.time(), "card": cid, "note": note, "deck": deck, "flag": f}) + "\n")

REVIEWS = os.path.join(os.path.dirname(__file__), "user_files", "reviews.ndjson")

def _write(path, card, **extra) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as out:
        out.write(json.dumps({"at": time.time(), "card": card.id, "note": card.nid,
                              "deck": mw.col.decks.name(card.did), **extra}) + "\n")

def on_answer(reviewer, card, ease) -> None:
    """Every rating goes to reviews.ndjson. Again (ease 1) is also logged to flags.ndjson as before
    ({"event": "answer", "ease": 1}, no "flag" key, so flag watchers ignore it)."""
    _write(REVIEWS, card, event="rated", ease=ease)
    if ease == 1:
        _write(LOG, card, event="answer", ease=ease)

def on_question(card) -> None:
    _write(REVIEWS, card, event="question")

def on_answer_shown(card) -> None:
    _write(REVIEWS, card, event="answer_shown")

# Review events go to a separate file so watchers blocking on flags.ndjson aren't woken by every flip.
gui_hooks.reviewer_did_show_question.append(on_question)
gui_hooks.reviewer_did_show_answer.append(on_answer_shown)
gui_hooks.reviewer_did_answer_card.append(on_answer)
gui_hooks.profile_did_open.append(on_open)
gui_hooks.operation_did_execute.append(on_op)
