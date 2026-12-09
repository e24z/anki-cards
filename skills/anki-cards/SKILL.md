---
name: anki-cards
description: Turn course material, mock/quiz mistakes, or a conversation into high-quality Anki flashcards using SuperMemo's 20 rules of formulating knowledge, and add them through the local Anki MCP server. Use when the user wants flashcards, Anki cards, spaced repetition, "card this", or to drill/review a deck, especially for exam prep in a course repo.
---

# Anki cards, SuperMemo-style

Goal: the fewest cards that buy the most marks, each one cheap to review for years.
Source: SuperMemo, *Twenty rules of formulating knowledge* (Wozniak). Rules are paraphrased below.

## 0. Setup check

### First-time setup (do it for the user)

Run this when `http://127.0.0.1:3141/` doesn't answer while Anki is open, or when the `flag_events` add-on is missing. Do the steps yourself instead of sending the user to the README. Ask once before step 2, because it installs third-party code into their Anki.

1. **Find Anki.** Check it's installed (`ls /Applications/Anki.app`). If it isn't, stop and tell the user to install it from apps.ankiweb.net. Don't download it yourself. Add-ons live in `~/Library/Application Support/Anki2/addons21/`.
2. **Install the Anki MCP Server add-on (AnkiWeb code `124672614`).** If `addons21/124672614/` already exists, skip this step. Otherwise use computer use on Anki: Tools → Add-ons → Get Add-ons…, paste `124672614`, then OK. The user approves Anki access the first time. Without computer use, give the user those exact clicks. The default config (port 3141, no API key) is what this skill expects, so leave it alone.
3. **Install `flag_events`.** It's in `anki-addon/flag_events/`, two levels above this skill's folder. Resolve the folder with `realpath` first, because the skill folder may be a symlink. **Copy** it to `addons21/flag_events` (`cp -R`) rather than linking it, because a plugin's install folder changes when the plugin updates. Re-copy it after a plugin update.
4. **Restart Anki** so both add-ons load: `osascript -e 'quit app "Anki"'`, wait for the process to exit, then `open -a Anki`.
5. **Verify.** Run `python3 scripts/anki_mcp.py list_decks '{}'`, which should list decks. Then ask the user to flag any card in the reviewer and check that `addons21/flag_events/user_files/flags.ndjson` appears. Report what worked.
6. **Codex only: add the review-context hook.** Codex plugins can't ship hooks, so add one to `~/.codex/hooks.json`. Merge it into what's there and never overwrite other hooks. Put it under `hooks.UserPromptSubmit` as `{"hooks": [{"type": "command", "command": "python3 <this skill's folder>/scripts/review_context.py \"\" 20", "timeout": 10}]}`, using the real absolute path. Show the user the change first. Claude Code doesn't need this step, because its plugin ships the hook.

### Every session

- The Anki desktop app must be running (`open -a Anki`); the **Anki MCP Server** add-on then serves MCP at `http://127.0.0.1:3141/`.
- Register per project if missing: `claude mcp add --transport http --scope local anki http://127.0.0.1:3141/`. Tools only load in a **new** session after adding.
- If `mcp__anki__*` tools are absent (e.g. the server was added mid-session), call the server directly with `python3 scripts/anki_mcp.py <tool> '<json args>'` (`LIST` prints the tools). No restart needed.
- Script paths below are relative to this skill's folder.
- Other agents: Codex registers the same server in its MCP config. Pi has no built-in MCP, so use `scripts/anki_mcp.py` as a plain CLI for every Anki call.
- The watchers end by exiting. In Claude Code, run them in the background and the exit wakes you. In an agent without that, run them in the foreground: the turn blocks until a flag arrives.
- Call `model_names` / `model_field_names` before the first add; don't assume field names.

## 0.5 The loop: one week at a time (user's choice, 3 Dec)

The user's misses come from not understanding the content, so a question-first loop isn't enough. Work **one week of the module at a time**:

1. **Talk through the week.** Read its slides, transcript and lab solution yourself. Write a short explainer, `study/week-NN.md` (one central folder: the user only looks in `study/`, and module materials are for the agent to read). Teach it in chat in small steps, checking understanding with a tiny trace before moving on. Rules 1–3: nothing gets carded until it makes sense.
2. **Card the week.** Make cards only from what was just understood, concrete code plus one specific question. Add them straight to Anki in the deck `<Course>::Week NN`, then the user reviews them while the watcher runs.
3. **Mock questions on that week.** Use the official mock questions for that week, plus fresh generated ones in the same style, answered cold. Each miss gets a fix in the explainer and a card.
4. **Move to the next week.**

- Every addition to `study/` gets its card(s) in the same step, and the reply lists them.
- **No A4-sheet additions during the loop.** The user's crib sheet gets built near the exam, from what they *consistently* fail (Anki lapses and leeches, repeated mock misses), not from every rule taught.
- **No rabbit holes:** one example per reply. If something still doesn't click, mark it `(?)` and come back to it in the mock step.
- Watcher: see section 6.5.

## 0.6 Any other topic: explainer → micro deck → review (the usual loop)

Most of the time the user is learning a topic, not a module. The loop (user's choice, 4 Dec):

1. **Explainer.** Write or reuse a short explainer where the user works (e.g. `notes/research/<topic>.md`). Organise it by the decisions they'll face, not by definitions: what it costs, when you'd choose it, what it trades. Start with the ground floor: every term the later sections use gets explained first.
2. **Teach in chat, before carding.** All explaining happens in chat, in small steps. The user doesn't read the explainer file: it's the source cards are written from and a record, not their reading. Never say "see the explainer" or "it's in the .md". Nothing gets carded that hasn't been explained in chat (rules 1–2).
3. **Micro deck.** A small deck per topic, `<Area>::<Topic>` (e.g. `Henad::Cloud orientation`), ~15–30 cards, tags `<area> <topic> <year>`, source = the explainer's path. Basics first in the queue (`card_reposition`). Same check as section 3.5: a topic deck isn't held to a lower standard because there's no exam.
4. **Review with the flag watcher running** (section 6.5). Each flag gets a short explanation, a fixed or new card, and a fix in the explainer if the explainer was the gap.

**Use the field's standard terms.** Words coined in our own artifacts or chats (e.g. "rungs" of an "isolation ladder") don't go on cards or in explainers as if they were standard; say "isolation level" or name the technology. And don't overstate: if something is risky rather than impossible ("plain containers can host strangers; it's riskier"), the card says so.

## 1. Triage first (rule 20: prioritise)

Don't card the syllabus. Rank what to card by **marks lost × likelihood of recurring**:

1. Graded attempts (mocks, quizzes, checkpoints): every wrong *or guessed* answer is a candidate.
2. Weight by the points the question carried and how many similar questions the topic gets.
3. For open-book exams, split each gap into:
   - **Lookup** (syntax, exact signatures, rule tables) → goes on the cheat sheet, not a card.
   - **Judgement/tracing** (what this code does, which function runs, is this a leak) → cards. You can't look these up fast under time pressure.
4. Cap a session at ~15–25 new cards. Overwhelm kills the habit; more can follow.

## 2. Understand before memorising (rules 1–3)

For each gap, open the course source (slides, lab, solution, transcript) and make sure the user can explain it before carding it. If they can't, teach it briefly with one tiny example first. Cards built on a shaky model become leeches. Start with the basics a topic rests on (e.g. `p = q` vs `*p = *q` before linked-list deletion).

## 3. Add straight to Anki (after the check)

The user wants cards created in Anki through the MCP, not drafted to Markdown files first. But every batch passes section 3.5 before it is added. Card as you teach: once the user gets a variant right, add 2–5 cards for that rule and list them briefly in chat (they can fix or delete any in Anki). Use `add_notes` (one call per deck+model), deck `<Course>::Week NN` (e.g. `CO3105::Week 03`). Organise everything by **week, not topic**: that's how the module is built and how the user thinks about it, tags `<course> <week-NN> <topic> <source>` (e.g. `co3105 week-03 pointers mock1-q7`).

## 3.5 Check every batch before adding (not optional)

Knowing the rules is not enough: cards written with the rules in mind still broke them (Dec 2026: 13 of 26 cloud cards failed, including "Every rung… answers one question. What is it?", which is abstract, asks for two things and has a restating why). So:

1. Write the batch as the `add_notes` JSON in the scratchpad, one file per note type. Basic: Back = `answer<br><i>Why:</i> one line<br><small>source</small>`. Cloze: `Text` holds the `[topic]` cue and the clozes, `Back Extra` = `<i>Why:</i> one line<br><small>source</small>`. Pick cloze or Basic per fact (rule 5).
2. Run `python3 scripts/lint_cards.py cards.json`. It flags: two questions in a front; an answer joining two facts with and/or; answers over 12 words; abstract fronts ("what is", "every", "define"); sets and orderings; a missing or restating why; a missing source.
3. Fix each flagged card: split it, add a scenario, cut words. Only treat a flag as a false positive if you can say which rule it misread, and then fix the checker, not the card.
4. Read every *Why:* line: it must give the **cause** (the mechanism that makes the answer true). History ("C++ took this from C"), a contrast with another language, or the rule said again are not whys (Dec 2026: the user caught one, and an audit found 7 more).
5. Then read each card as the user will, front alone: **could someone who read the explainer once answer it, and is the answer one thing?** The checker can't judge this.
6. **Every term the card uses must already have its own card, earlier in the queue.** List the technical words in each front, answer and why (e.g. "cgroup", "system call", "kernel"). Any without a card gets a basics card first (Dec 2026: the container cards said "namespaces + cgroups" and no card ever explained either). Rule 3: basics first.
7. Add the batch and list the cards in chat in one line each.

Use the same check when fixing cards already in Anki: export them with `find_notes` + `notes_info`, check, `update_notes` in place (keeps review history), `add_notes` for split-off halves.

## 4. Formulating each card (the 20 rules, applied)

| Rule | Do this |
|---|---|
| 1–2 Understand, then learn | Only card what the user already understands (step 2). |
| 3 Basics first | Card the foundation before the edge cases. |
| **4 Minimum information** | One fact or one trace step per card. Short question, shorter answer. Split any card whose answer needs "and". |
| 5 Cloze | Choose the format per fact. **Cloze** for definitions, numbers, pairs/contrasts and short ordered sets: `A {{c1::unique_ptr}} cannot be copied, only {{c2::moved}}`, `A microVM boots in about {{c1::125 ms}}`. **Question/answer** for scenarios that need reasoning ("idle 23 h a day: what are you paying for?"). Most topics need both; a batch with no clozes is usually a mistake (Dec 2026: a 45-card deck had none). Cloze note type: fields `Text` and `Back Extra` (why + source go in Back Extra). |
| 6, 8 Imagery / occlusion | For slides and diagrams, use Anki's built-in **Image Occlusion** note type: one image, several boxes hidden one at a time, each a card. Best for labelled diagrams (memory layouts, architecture stacks, a slide's figure). Diagrams the agent draws itself are ideal: the box coordinates are known exactly. The note type exists (created 4 Dec 2026 via Tools → Manage Note Types → Add: Image Occlusion). Fields: `Occlusion`, `Image`, `Header`, `Back Extra`, `Comments`. `Image` = `<img src="file.png">` after `store_media_file`; `Occlusion` holds one cloze per box, coordinates as fractions of the image, e.g. `{{c1::image-occlusion:rect:left=.10:top=.20:width=.30:height=.08:oi=1}}` (format not yet tested here: add one note and look at it in Anki before a batch). Otherwise attach the image (`store_media_file`) and describe boxes/arrows in the answer. Reuse one diagram for several cards. |
| 7 Mnemonics | Only for the 1–5% that keep failing. |
| **9 Avoid sets** | Never "list all X". Turn a set into separate cards, or an ordered sequence. |
| **10 Avoid enumerations** | For ordered lists (e.g. the special member functions), use overlapping clozes, each hiding one or two items. |
| 11 Interference | When two things are confusable (`&` in a declaration vs `&` as address-of, `protected` vs `friend`), make a contrast card that shows both side by side. |
| 12 Optimise wording | Cut every word that isn't needed to answer. |
| 13 Refer to other memories | Link to things already known (e.g. Java references ≈ C++ pointers without arithmetic). |
| 14 Personalise | Use the user's own code (e.g. their Assignment submission) as card material when the exam can ask about it. |
| 15 Emotional/vivid | Let a slip-up decide *what* to card (aim the snippet at the exact trap), but **never write the slip-up on the card** ("You said…", "you first guessed…", "you got this"). The card is seen hundreds of times; it states the rule, not the history. (User, 4 Dec.) |
| 16 Context cues | Prefix the front with the topic in plain words: `[pointer]`, `[constructors]`, `[virtual]`. Never use abbreviations the user has to decode. **The cue is the topic, never the answer**: a card answering "V8" gets `[javascript]`, not `[V8]` (Dec 2026: every basics card leaked its answer this way). The checker flags it. |
| 17 Redundancy is fine | Card important facts both ways and in several forms (predict-output and spot-the-bug). |
| 18 Sources | Back of every card ends with a source: `week-03/lect3a p.12` or `Mock 1 Q7`. |
| 19 Date stamp | Tag course + year (`co3105-2026`) since module content changes. |

## 5. Card patterns for code

- **Predict**: 3–6 lines of code → "What prints?" / "What's the value of `x`?" Answer: the value + one-line why.
- **Which function runs**: a line → "Which special member/override is invoked?" Answer: one name.
- **Leak/UB check**: snippet → "Leak, double delete, UB, or fine?" Answer: one word + the culprit line.
- **One-line diff**: same snippet with one change (`virtual` removed, `&` added) → what changes. This is the highest-yield pattern for trace-style exams.
- **Contrast**: two near-identical lines side by side → difference in one sentence.
- Keep code tiny. Use `<pre style="display:table; margin:0.6em auto; text-align:left"><code>` in fields (the Basic note type centres text, which wrecks indentation, especially on AnkiWeb mobile); escape `<` `>` inside templates (`std::unique_ptr&lt;T&gt;`).
- For "choose all and only" exam questions, card each option as its own true/false card. Never card the whole question as a set (rule 9).

## 6. Recall is not understanding

**Two axes, two controls.** The rating buttons are **recall** (did the answer come back?). Flags are **understanding**, which educators also call comprehension, as against rote recall:
- red flag (⌘1): this doesn't make sense to me;
- orange flag (⌘2): I recalled it but couldn't explain why.
The watcher wakes on both. Tell the user this convention when a new deck starts.

Anki's 1–4 buttons measure one thing: how hard the answer was to retrieve. A card can be "Easy" because the user has memorised its answer string while still being unable to handle a new case. Asking the user to flag "I don't get this" (e.g. ⌘1 red flag) helps, but it isn't reliable: the gap that matters is the one they **don't notice**, because a familiar answer feels like understanding.

So understanding is checked by **transfer**, never by self-report:

- **Every card is concrete: a small complete snippet plus one specific question** ("what is y?", "which line leaks?"). No abstract fronts like "leak vs double free?" or a code fragment without context. The user is learning as they go, so the card must contain everything needed to work it out.
- **Cards ask about the rule, not one fixed snippet.** Prefer "`p = q` on two `int*`: what happens to the old target of `p`?" over a card whose answer is a memorised option letter from the mock.
- **Variant probe in the review loop.** When reviewing through MCP, after the user answers a card correctly, sometimes (about 1 in 3, and always for cards rated Easy within their first few reviews) give a **fresh variant you write on the spot**: same rule, new names, one line changed. Grade it yourself against the rule. If they recall the card but miss the variant, that's an understanding gap: explain it, red-flag the card, and add a contrast or one-line-change card.
- **Explain-why on the back.** Every answer has a one-line *why*. In review, ask for the why on some cards, not just the what.
- **Out-of-Anki checks catch what cards can't.** Unseen practice questions (a second mock attempt, lab or tutorial questions, or a short set you generate from the mock's rules with new code) are the real measure. If a topic's cards are all mature but its fresh questions fail, the cards are testing the wrong thing. Rewrite them.
- **Treat the scores separately.** Anki's retention number is a measure of memory. Report understanding from variant and fresh-question results only, and never mix the two.

## 6.5 The flag watcher (event-driven)

The user reviews in Anki on their own; the agent is woken only by **flags** (the understanding axis). Again/Hard are recall and aren't watched.

- How it works: the Anki add-on `addons21/flag_events` (written for the user) hooks `operation_did_execute` and appends one JSON line to its `user_files/flags.ndjson` whenever a card's flag changes. `scripts/watch_reviews.py "<Deck>"` blocks on that file with kqueue: no polling, it wakes only when Anki writes. A cursor file per deck means flags set while no watcher runs are reported by the next one.
- Start it in the background when a deck is ready. It exits with every red/orange flag in that burst.
- For each flagged card: explain it **in chat**, in 3 short lines or fewer, built from the explainer (never point the user at the file). If a term on the card has no card of its own, that's the gap: add a basics card and move it to the front. Fix the card if the card was the problem. Clear the flag (`card_set_flag` 0), then restart the watcher.
- If the add-on isn't loaded (no `flags.ndjson` after a flag), Anki needs a restart.
- **"This card" in chat:** when the user talks about a card they're looking at in Anki on the laptop ("I thought the answer was…"), call `gui_current_card` with `include_answer: true`. It returns the card on screen with its fields, so they never need to paste or describe it. (It can't see AnkiWeb on the phone.)
- **Live context on every message (laptop):** the add-on also writes every review event (question shown, answer shown, rated) to `user_files/reviews.ndjson`, a separate file so flag watchers aren't woken by each flip. `scripts/review_context.py "<Deck>" 20` runs as a `UserPromptSubmit` hook in the course project's `.claude/settings.local.json` and attaches the card on screen plus the last few ratings to each message. It prints nothing unless that deck was reviewed in the last 20 minutes, so it only adds context during reviews, and only in that project.
- **Again as well as flags, laptop and phone:** `scripts/watch_synced.py "<Deck>" 120`. On the laptop it's event-driven: the flag_events add-on also logs Again answers (`reviewer_did_answer_card`), and the script blocks on that log with kqueue. For phone/AnkiWeb reviews (AnkiWeb has no flags) it syncs every 120 s of quiet. It never resolves a full sync by itself. After changing the add-on, Anki needs a restart.

## 7. Reviewing with the user

Loop: `get_due_cards` → `present_card` (question only) → wait for the user's answer → `present_card` with `show_answer=true` → the user chooses the rating → `rate_card` → maybe a variant probe (section 6). Never rate on their behalf.
When you ask a probe or practice question in chat, never make it the last line of your reply. The desktop app turns a closing question into suggested-reply buttons, which can give away the answer. End with a plain instruction instead ("Type what it prints."), with no question mark on the last line.
Rating rule for new cards: if the answer makes sense on flipping, press Good even if they didn't know it. Press Again when they forgot it. Red-flag it when it doesn't make sense or a variant failed; orange-flag it when the answer came back but the why didn't.
After a session, look for leeches (repeated lapses) and red-flagged cards. Fix them using rules 4, 11, 12: split, sharpen, or add a contrast card. Don't just repeat them.
Offer `sync` only if the user syncs to AnkiWeb, and only when they say so.
