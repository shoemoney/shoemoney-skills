---
name: book-jury-loop
description: "Raise a book manuscript toward 10/10: outside models score the whole book, editors and a ghost writer fix what they name, repeat until every criterion is 10 or two rounds show no movement. Use for 'run rounds on the book', 'jury the manuscript', 'get the book to 10', or 'have the ghost writer fill in the blanks'."
---

# book-jury-loop

A loop for a whole manuscript (works best on technical nonfiction). A panel of outside models (five low-cost readers by default) reads the
entire book and score it on seven criteria. You turn what they say into a short plan of rulings,
editors apply it, and the book goes back out. A ghost writer round fills blanks from the author's
own records. It stops at 10 on every criterion from every reader, or after two rounds with no
movement.

You are the orchestrator. Decide, do it, report it. The only things to ask the author: spending
past a budget they set, and facts that exist nowhere in their records.

## What the book repository needs

- `manuscript/NN-slug.md`, one file per chapter, line 1 `# N. Title`. `00-*.md` are front matter.
- `build/chapters.json`: a list of `{"n", "title", "target", "part", "partTitle", "line"}` (`line`
  is the contents-page description). If it is missing, build it from the files first.
- An author brief (voice, truth rules, privacy rules). If there is none, write one from what the
  author tells you and their existing books before round 1. The privacy list is not optional.
- A run folder for the loop, for example `docs/notes/jury/`. Everything below lands there.

## The criteria (general, weighted toward technical books)

readability, structure, substance, accuracy, practicality, voice, economy. Definitions are in
`scripts/panel.py`; override them with `criteria.json` in the run folder only if the author asks.
The panel also returns per-chapter scores, findings a line editor can act on, chapters to merge or
drop, things told twice, flat spots, and what would make it a 10.

## One round

1. **Score.** `OPENROUTER_API_KEY="$OPENROUTER_API_KEY" python3 scripts/panel.py REPO RUN_DIR N` (the key comes from your environment)
   in the background (a reader can take 25 minutes). The default readers are the low-cost five in
   `cheap.example.env` (DeepSeek, MiniMax, Tencent, Qwen, GLM). Before round 1, check OpenRouter for
   a newer model from each maker and pass the IDs as arguments, or put them in `RUN_DIR/panel.env`,
   if the defaults are stale. `premium.example.env` holds the three flagship readers. Changing the panel changes the ruler: a new panel gets its own run folder and its own history.
   A 402 from every reader means the OpenRouter account is out of credit, which only the author can fix.
   Write `RUN_DIR/panel-brief.txt` once: two sentences on what the book is, and the
   constraints readers must not fight (word limit, no invented facts, quotes not reworded, parts
   of the concept the author will not change). A reader that fails leaves a `.err` file; carry on
   with the ones that answered and say so.
2. **Show the author** the score table and two or three lines per reader, in plain words. Do not
   wait for a reply.
3. **Split.** `python3 scripts/split_findings.py N CHAPTER_COUNT` in the run folder gives
   `round-N-findings/NN.md` and `round-N-cross.md`.
4. **Plan.** Read the cross file and the "what would make it a 10" lists yourself, then write
   `round-(N+1)-plan.md`: numbered **settled facts**. A settled fact is a ruling that ends a
   disagreement: which chapter is the home of a story or mechanism, which two chapters merge, what
   a term means, what order a chapter takes, which claim gets narrowed. This is the step that
   moves scores. Rules for a good plan:
   - Rule on what two or more readers agree on first. One reader's taste is optional.
   - Prefer cutting and merging to adding. Every score jump in the first run came from a merge,
     a single home per mechanism, or a real fix outside the manuscript.
   - Say what you are deliberately NOT changing and why (the author's concept is not up for vote).
   - If readers complain about something the book admits (a script with a known bug, an
     experiment that was too easy, a rule nobody tested): fix the real thing on the machine, test
     it, save the record in the repo, and let the book report the result. Prose cannot fix that.
   - Watch for damage you caused: a ruling pasted into ten chapters becomes next round's top
     complaint. Rule "say it once, in chapter X" instead of "say it wherever it applies".
5. **Apply.** Commit first. Then one of:
   - `workflows/edit-round.js`: one continuity editor across the whole book, then one line
     editor per chapter. The default.
   - `workflows/ghostwriter-round.js`: one ghost writer per chapter, then one fact and privacy
     checker. Use it when readers say chapters stop before the ending, stories feel reported
     instead of told, or the author asks for blanks to be filled. It needs `records`: where the
     author's session logs, repos, wiki and other books are. It never invents; what is not in the
     records is returned in `looked_for_not_found`, and that list is the only thing worth asking
     the author about.
   Pass `args` as a JSON object (see the comment at the top of each file). Chapters being
   absorbed are left out of `chapters` and named in `absorb`.
6. **Renumber and check.** If chapters were absorbed: commit, then from the repo root
   `python3 scripts/renumber.py removed:absorber,...`. It rewrites "Chapter N" pointers in chapter
   files only, so fix chapter numbers in the front matter by hand and regenerate the contents page
   from `chapters.json` (take new titles from line 1 of each file, and use the editors'
   `better_contents_line` where given). Then check: word count, chapter lengths, zero em and en
   dashes, every file starts `# N. `, no "Chapters 9 and 9" style pointer left behind.
7. **Log and commit.** Append the round to `RUN_DIR/ledger.md`: commit, word and chapter counts,
   each reader's scores, panel mean, what moved, top gaps, what changed. Commit and push.
8. Go to 1 with N+1.

## When to stop

- **Done:** every reader gives 10 on every criterion. Rare. Say so plainly if it happens.
- **Stuck:** two rounds in a row with no movement. Movement means the panel mean beat the best
  mean so far by 0.25 or more, or two readers each raised a criterion by a full point with none
  dropping one. Readers wobble by a point between rounds on the same text; one seat moving one
  point is noise.
- Before declaring stuck, check whether the remaining complaints are outside the manuscript
  (real scripts, real experiments, facts only the author has). If they are, do those, and that
  starts a fresh count.
- When stopping, report: the score history table, what is holding it where it is in the readers'
  own words, and what it would take. Never report a cap as convergence.

## Things that went wrong the first time

- Parallel chapter editors with no continuity pass created contradictions between chapters, and
  the next round's readers found every one. Continuity first, then polish.
- An editor deleted a chapter's title line and the renumber script crashed half way. Commit
  before renumbering; if it crashes, `git reset --hard` and fix the file.
- The renumber script once mapped a list of chapter numbers twice. It does one pass now. Bare
  numbers in tables are not remapped: write "Chapter N" in tables before renumbering.
- A reader's JSON was cut off. The panel script saves the raw reply and asks for a JSON object.
- Layout files built from the manuscript (HTML, PDF) go stale every round. Do not rebuild them
  each round; rebuild once when the loop ends, and say they are stale until then.
- A test command that contains the text a guard hook looks for gets blocked by the hook. Put
  such tests in a script file.
- Score comparisons only mean something between rounds with the same criteria and the same
  readers. If either changes, start a new history table.

## Cost and time

Measured on a 36,000 word book on 2026-12-01: about 21 cents per panel round with the five default
low-cost readers (Qwen is 14 cents of that; the four flash readers together are about 7 cents), and
about 1.45 dollars per round with the three flagship readers in `premium.example.env`. Low-cost
readers are noisier: one of them scored the same text 5.7 and then 7.6. Read the panel mean, not a
single seat. An edit round is 25 to 35 Sonnet agents and takes 7 to 11 minutes; a ghost writer round
is slower and adds one Opus check. Tell the author the running total when you report scores.

Write money in this file as words ("1.45 dollars"), never as a dollar sign followed by a digit: the
skill loader replaces that with a word from the command's arguments.
