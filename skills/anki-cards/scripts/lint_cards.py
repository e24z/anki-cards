"""Check cards against the SuperMemo rules before they go into Anki.

Usage: lint_cards.py cards.json
cards.json is the add_notes argument: {"deck_name", "model_name", "notes": [{"fields": {"Front", "Back"}, ...}]}.
The answer is the part of Back before "<br>" (the one-line why and source come after it).
Exits 1 and prints every problem if any card fails; fix the card, don't silence the check.
"""
import json, re, sys

def text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()

ABSTRACT = re.compile(r"^(\[[^\]]*\]\s*)?(what is\b|what are\b|define\b|describe\b|explain\b|every |list |name (all|the)\b|order |compare )", re.I)
SET = re.compile(r"\b((list|name|give) (all|every)|all (the|of the) \w+s\b|order (by|them|these)|which of these)\b", re.I)

def problems(front, back):
    out = []
    f, answer = text(front), text(back.split("<br>")[0])
    why = text(back.split("<i>Why:</i>")[1]) if "<i>Why:</i>" in back else ""
    if f.count("?") > 1: out.append("rule 4: front asks more than one question")
    if re.search(r"\b(and|or)\b", answer, re.I) and len(answer.split()) > 4:
        out.append("rule 4: answer joins two facts with and/or; split the card")
    if len(answer.split()) > 12: out.append(f"rule 4/12: answer is {len(answer.split())} words; keep it under 12")
    if ABSTRACT.search(f): out.append("concrete: front is abstract; give a scenario, snippet or number to reason about")
    if SET.search(f): out.append("rule 9/10: front asks for a set or ordering; one card per item, or overlapping clozes")
    if not why: out.append("why: back has no one-line '<i>Why:</i>'")
    elif set(why.lower().split()) <= set((f + " " + answer).lower().split()) | {"the", "a", "is", "it", "of"}:
        out.append("why: the why only restates the question or answer")
    for term in re.findall(r"<b>(.*?)</b>", back.split("<br>")[0]):
        t = text(term).lower().strip(" .")
        choice = re.search(r"\b(or|vs)\b", f, re.I)  # an either/or card names both options on purpose
        if len(t) >= 2 and not choice and t not in ("no", "yes") and re.search(r"\b" + re.escape(t) + r"\b", f.lower()):
            out.append(f"rule 16: the front gives the answer away ('{t}' appears in it); make the [cue] a topic, not the answer")
    if "<small>" not in back: out.append("rule 18: no source at the end of the back")
    return out

CLOZE = re.compile(r"\{\{c(\d+)::(.*?)(?:::.*?)?\}\}")

def cloze_problems(textf, extra):
    out = []
    holes = CLOZE.findall(textf)
    if not holes: return ["cloze: no {{c1::...}} in Text"]
    if len({n for n, _ in holes}) > 5: out.append("rule 10: more than 5 clozes on one note; split it")
    for n, h in holes:
        if len(text(h).split()) > 4: out.append(f"rule 4: cloze c{n} hides {len(text(h).split())} words; hide one short thing")
    if not re.match(r"\s*\[[^\]]+\]", text(textf)): out.append("rule 16: no [topic] cue at the start of Text")
    if "<i>Why:</i>" not in extra: out.append("why: Back Extra has no one-line '<i>Why:</i>'")
    if "<small>" not in extra: out.append("rule 18: no source in Back Extra")
    return out

notes = json.load(open(sys.argv[1]))["notes"]
bad = 0
for i, n in enumerate(notes, 1):
    fl = n["fields"]
    p = cloze_problems(fl["Text"], fl.get("Back Extra", "")) if "Text" in fl else problems(fl["Front"], fl["Back"])
    if p:
        bad += 1
        print(f"#{i} {text(fl.get('Front') or fl.get('Text', ''))[:80]}")
        for x in p: print("   -", x)
print(f"{len(notes) - bad}/{len(notes)} cards pass")
sys.exit(1 if bad else 0)
