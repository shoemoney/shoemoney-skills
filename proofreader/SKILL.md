---
name: proofreader
description: Multi-pass manuscript proofreading for plain-markdown book chapters (KDP pipeline). Use before any KDP interior resubmission, whenever a manuscript was recovered via OCR/scrape, or whenever the user says "proofread this book" / "run the proofreader skill". Adapted from lfurze/claude-skills book-editor for markdown instead of docx track-changes.
---

# Proofreader (markdown, KDP manuscripts)

Adapted from the public `book-editor` Claude skill (docx track-changes) for our actual format:
plain `.md` chapter files under `manuscript/`. No docx XML — edits land directly in the files,
with every change logged so the author can review without opening a diff of raw prose.

## When to use

- Before resubmitting any book's interior to KDP, especially a manuscript recovered by OCR/scrape
  (OCR introduces real errors: dropped words, misread ligatures, broken hyphenation, smashed
  paragraphs) — never resubmit OCR-recovered text unproofed.
- On explicit request ("proofread the book", "run the proofreader skill").

## Passes (do them in order, don't skip)

1. **Structural** — read every chapter file in order. Flag (don't fix) chapter-boundary issues:
   duplicated/missing sections, broken heading hierarchy, a paragraph that clearly belongs to the
   wrong chapter (common OCR-split artifact). Output: a short list of flags, not edits.
2. **Copy edit (SPAG)** — the main pass. Fix directly in the file:
   - Spelling, grammar, punctuation.
   - OCR artifacts specifically: smart-quote/apostrophe corruption, "rn"→"m" misreads, dropped
     italics/em-dashes, broken word-wrap hyphens mid-sentence, doubled words from page-break joins.
   - Consistency (a name, product, or term spelled two ways — pick the one used more and normalize).
   - Do NOT rewrite sentences for style, do NOT touch voice, slang, profanity, or intentional
     fragments — this is copy edit, not line edit.
3. **Verification pass** — a second read (fresh eyes / different agent) diffing before vs after
   each file, checking every change was a genuine correction and voice/facts/meaning survived
   untouched. This is the same "editor Sonnet → verifier Opus" split already used successfully on
   a 70-agent copy-edit pass (372 corrections verified).

## Output contract

- Edit chapter files in place.
- Write `proof/proofread-log.md` (create the `proof/` dir if missing) — one line per correction:
  `chNN — before → after` grouped by chapter, plus a one-line total count at the top
  (e.g. `# 214 corrections across 22 chapters`).
- Never silently invent a fix for something ambiguous — if a passage looks wrong but the correct
  reading is unclear (a name, a number, a fact), leave it and add a line to
  `proof/proofread-questions.md` instead of guessing.
- Report back: total correction count, flag count from the structural pass, and the path to the log.

## Chunking

For a manuscript over ~15k words, split by chapter across parallel subagents (one chapter or a
small group per agent), same as the existing chapter-split workflows in this pipeline — but every
agent must follow the SAME pass order and write to the SAME shared `proof/proofread-log.md`
(append, don't overwrite) so the author gets one consolidated log, not N fragments.
