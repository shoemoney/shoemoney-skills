---
name: book-rewrite-workflows
description: Two proven Workflow shapes for book-length text — EXPAND a short/rough manuscript into a full book (one architect writes outline + style guide + facts sheet, then per-chapter pipeline write → copy-edit/unslop → fact audit → patch, then a whole-book continuity barrier), and COPY-EDIT a published manuscript for grammar/typos only (per file: pre-edit snapshot → Sonnet edit → Opus diff-verify that reverts any meaning/voice/fact change → patch). Use WHENEVER a user asks to expand, rewrite, "fix the grammar of", or modernize a book, memoir, guide or long document with subagents, whenever chapters must not invent facts about a real person, and whenever an edit must be provably limited to errors. Includes the two runnable scripts, the fact-discipline rules that kept a ghostwritten memoir honest, and the numbers (22 chapters/49k words in 34 min with 109 agents; 24 files/83k words copy-edited in 21 min with 70 agents and 372 verifier corrections).
---

# Book rewrite workflows

Both scripts are in `references/` and ran to completion on real books. Copy, edit the `args` (each script lists them in a comment near the top), run. The author's voice lives in `<BOOK_REPO>/voice.md` (person, register, humor, signature devices, off-limits subjects); the expand script reads it via `args.voiceFile`.

## Expand (references/expand-book.workflow.js)

Input: a recovered/rough text (6k words OCR) + a target chapter count and words per chapter.
1. **Architect** (one agent, high effort, schema): reads the whole original, writes
   `00-OUTLINE.md` (per chapter: title, promise, seed line ranges, target words, must-keep quotes,
   4–8 sentence brief, hand-off), `00-STYLE.md` (voice, chapter template, canonical terms, era
   framing), `00-FACTS.md` (every factual claim in the original with line numbers + the vetted bio
   facts writers may use; the content is yours, the mechanism stays). Returns the chapter list as JSON.
2. **pipeline(chapters)**: write (Opus, high) → copy-edit/unslop (Sonnet, low: zero em dashes,
   banned-word list, grep-verified) → fact audit (Opus: every specific claim not in the original
   or facts sheet, anachronisms, leftover markers) → patch + expand to ≥90% of target (Opus).
3. **Continuity barrier** (one agent over all files): duplicated stories, contradictions, hand-offs,
   canonical terminology; returns per-file instructions → parallel Sonnet patches.
Results: 22 chapters, 49,040 words, 131 pp at 6×9, 109 agents, 34 min, 8.9M subagent tokens. The
continuity pass found 19/22 chapters with leaked credential stories and one sequence-day contradiction.

Rules that mattered: facts only from the original + a vetted bio; never invent numbers, clients,
quotes; "write around the gap, no [RECEIPT NEEDED] markers"; tell old stories as dated, teach
mechanics in present tense; keep the original's own devices (e.g. bold-lead-in tip callouts).
Calibrate pages/words on a known book of yours (e.g. 39k words → 126 pp) before promising a count;
the generator landed 49k words at 131 pp, ~375 words/page, less than the 312 first estimated.

## Copy-edit (references/copyedit-book.workflow.js)

For a published memoir where only errors may change:
1. Each file: `cp` to `source/pre-edit/` first, then Sonnet edits in place with a RULES block that
   lists what MAY change (spelling, punctuation, homophones, agreement, conversion artifacts) and
   what MAY NOT (word choice, profanity, names, numbers, sentence order, paragraphing, quoted speech).
2. Opus runs `diff -u pre-edit edited`, reports `meaning_changes` (restore) and `missed_errors`.
3. Sonnet applies both. Word-count drift is the smoke test: 83,308 → 83,131 (0.2%).
Results: 24 files, 70 agents, 21 min, 372 verifier corrections; a dedication and an intentional
"all grammar errors are intentional" joke survived untouched because the rules named them.

## Gotchas

- Split converted DOCs by their bold-number openers (`**1**` … `**\\\n17**`), not by headings.
- The ghostwriter must not decide author-only facts (which client, which employer); collect those as
  pending questions and apply the user's answers in a small follow-up agent per affected chapter,
  giving each agent an explicit file territory so two editors never touch the same file.
- Back-cover copy is a separate Opus agent reading the outline + facts + 3–4 chapters; require the
  pull quote to be near-verbatim from a chapter and cite the file in an HTML comment.
