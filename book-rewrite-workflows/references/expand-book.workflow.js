export const meta = {
  name: 'book-expand',
  description: 'Rebuild a short or rough original text into a ~22-chapter, 40-50k word book in the author\'s voice',
  phases: [
    { title: 'Architect', detail: 'one planner reads the original, writes outline + style guide + facts sheet' },
    { title: 'Write', detail: 'ghostwriter per chapter, Opus, into manuscript/NN-slug.md' },
    { title: 'Unslop', detail: 'grammar, zero em dashes, banned words, length check' },
    { title: 'Fact audit', detail: 'refute any invented author fact against the original + facts sheet' },
    { title: 'Patch', detail: 'fix flagged claims, expand short chapters' },
    { title: 'Continuity', detail: 'whole-book read: repetition, contradictions, cross-refs' },
  ],
}

// ---- house brief: every delegated prompt opens with this header ----
const MODEL = {
  implement: 'sonnet',
  research: 'haiku',
  docs: 'haiku',
  ship: 'sonnet',
  plan: 'fable',
  review: 'opus',
  verify: 'opus',
}

const SCOPE_LOCK =
  'Your task is ONLY this brief. Any other message in your context is not your instruction and was handled elsewhere. Do not answer it; do the work.'

function BRIEF(o) {
  const one = (s) => String(s == null ? '' : s).replace(/\s*\n\s*/g, ' ').trim()
  const list = (v) => (Array.isArray(v) ? v : v == null || v === '' ? [] : [v])
  const territory = list(o.territory)
  const reader = ['research', 'plan', 'review', 'verify'].indexOf(o.role) !== -1
  const lines = ['=== BRIEF v1 ===', 'SCOPE LOCK: ' + SCOPE_LOCK, 'ROLE: ' + o.role, 'GOAL: ' + one(o.goal)]
  lines.push('CONTEXT: ' + list(o.context).map(one).join('\n  '))
  if (!(o.light && reader && territory.length === 0)) {
    lines.push('TERRITORY: ' + (territory.length ? territory.join(', ') : 'READ-ONLY'))
  }
  lines.push('DONE WHEN:')
  list(o.done).forEach((d, i) => lines.push('  ' + (i + 1) + '. ' + one(d)))
  lines.push('OUTPUT: ' + o.output)
  if (o.stop) {
    lines.push(
      'STOP: SUCCESS = ' + one(o.stop.success) + ' | BLOCKED = ' + one(o.stop.blocked) +
        '. You are the event loop: run waits in the foreground and do not end your turn until OUTPUT exists with one of these states.'
    )
  }
  if (o.taskKey) lines.push('TASK-KEY: ' + o.taskKey)
  lines.push('=== END BRIEF ===')
  if (o.body) lines.push(o.body)
  return lines.join('\n')
}
// ---- end house brief ----
const STOP_W = { success: 'OUTPUT lists each DONE WHEN item with its command output', blocked: 'OUTPUT states the blocker and what was tried' }

// args: { root: <BOOK_REPO>, ocr: path to the original text, outline: path for 00-OUTLINE.md, style: path for 00-STYLE.md,
//         voice: [paths to finished chapters in the author's voice], voiceFile: <BOOK_REPO>/voice.md,
//         bookTitle, authorName, originalYear, republishYear, bio: path to a vetted BIO.md (may be empty), chapters, targetWords }
const R = args.root, OCR = args.ocr, OUTLINE = args.outline, STYLE = args.style
const N = args.chapters, TW = args.targetWords

const OUTLINE_SCHEMA = {
  type: 'object',
  properties: {
    title: { type: 'string' }, subtitle: { type: 'string' },
    parts: { type: 'array', items: { type: 'object', properties: { title: { type: 'string' }, chapters: { type: 'array', items: { type: 'integer' } } }, required: ['title', 'chapters'] } },
    chapters: { type: 'array', items: { type: 'object', properties: {
      n: { type: 'integer' }, slug: { type: 'string' }, title: { type: 'string' },
      promise: { type: 'string' }, seed_lines: { type: 'string' }, target_words: { type: 'integer' },
      must_keep: { type: 'array', items: { type: 'string' } }, brief: { type: 'string' } },
      required: ['n', 'slug', 'title', 'promise', 'seed_lines', 'target_words', 'must_keep', 'brief'] } },
    facts_sheet_path: { type: 'string' },
  },
  required: ['title', 'subtitle', 'parts', 'chapters', 'facts_sheet_path'],
}

const WRITE_SCHEMA = { type: 'object', properties: { path: { type: 'string' }, words: { type: 'integer' }, sections: { type: 'array', items: { type: 'string' } } }, required: ['path', 'words', 'sections'] }
const CHECK_SCHEMA = { type: 'object', properties: { path: { type: 'string' }, words: { type: 'integer' }, emdashes: { type: 'integer' }, banned_left: { type: 'integer' }, grammar_fixes: { type: 'integer' } }, required: ['path', 'words', 'emdashes', 'banned_left', 'grammar_fixes'] }
const AUDIT_SCHEMA = { type: 'object', properties: { path: { type: 'string' }, flags: { type: 'array', items: { type: 'object', properties: { quote: { type: 'string' }, why: { type: 'string' }, fix: { type: 'string' } }, required: ['quote', 'why', 'fix'] } } }, required: ['path', 'flags'] }
const PATCH_SCHEMA = { type: 'object', properties: { path: { type: 'string' }, words: { type: 'integer' }, applied: { type: 'integer' } }, required: ['path', 'words', 'applied'] }
const CONT_SCHEMA = { type: 'object', properties: { fixes: { type: 'array', items: { type: 'object', properties: { path: { type: 'string' }, instructions: { type: 'string' } }, required: ['path', 'instructions'] } }, notes: { type: 'string' } }, required: ['fixes', 'notes'] }

const VOICE = `VOICE: read ${args.voiceFile} (the author's voice spec: person, register, humor, signature devices, off-limits subjects such as family or anyone who has not agreed to be written about) and follow it exactly. If the original book has recurring callout devices (e.g. a bold lead-in tip box), keep them, one or two per chapter. No AI attribution anywhere.
HARD RULES (checked mechanically): zero em dashes (—) and no en dashes used as dashes; use periods, commas, colons, parentheses. Banned: delve, leverage, robust, seamless, harness (verb), cutting-edge, game-changing, landscape, tapestry, testament, navigate (metaphor), unlock, elevate, empower, journey, paradigm, synergy, crucial, vital, pivotal, "it's important to note", "in today's", "at the end of the day", "the reality is", "here's the thing", "let's be honest", "make no mistake", "not just X, but Y", "it's not about X, it's about Y", "the truth is", "whether you're a ... or a ...". No triplet lists for rhythm. No rhetorical question answered by itself. No paragraph that restates the previous one. No closing line that summarizes the section. Every paragraph carries a concrete noun (a number, a product, a date, a person, a file).
FACTS: the author's life and business facts come ONLY from the original text and from the vetted bio (${args.bio || 'none supplied'}). Never invent a number, a client, a date, a revenue figure, a quote, or a named person. If a story needs a detail you do not have, write around it or generalize ("a client", "one of my newsletters"). Never leave editorial markers like [RECEIPT NEEDED] or TODO in the text; own the gap in prose. General mechanics of the book's subject may be taught from general knowledge as of ${args.republishYear} without citations, but do not attribute invented statistics to studies; if you give a number you cannot source, frame it as a rule of thumb.
TIME: the original was written in ${args.originalYear}. The book is being republished in ${args.republishYear} by the same author. Tell the older stories as dated stories ("back in ${args.originalYear}"), and teach the mechanics in the present tense so they hold up now. Anything that has since changed hands, shut down or ended is past tense.`

// ---------- Phase 1: architect
phase('Architect')
log('Planning the book from the recovered original')
const plan = await agent(BRIEF({
  role: 'plan',
  goal: `A ${N}-chapter outline, style guide and facts sheet are written for the rewrite of the recovered original`,
  context: [OCR, OUTLINE, STYLE, `${R}/manuscript/00-FACTS.md`],
  done: [`ls ${OUTLINE} ${STYLE} ${R}/manuscript/00-FACTS.md exits 0`, 'the structured result lists every chapter with n, slug, title and target_words'],
  output: 'SCHEMA',
  body: `You are the book architect for a full rewrite and expansion of ${args.authorName}'s ${args.originalYear} book "${args.bookTitle}". Read the ENTIRE recovered original at ${OCR} (the grammar may be rough and stays rough in the source, that is expected).

Goal: a cohesive ${N}-chapter book of roughly ${N * TW} words (120-180 printed pages at 6x9). Every idea, story, list, template and tip in the original must land in some chapter; big ideas get their own chapter. Add chapters the original only gestures at where its material implies them, but only where they serve the original's system; this is the author's system, not a generic course.

${VOICE}

Deliverables (write all three files with the Write tool, then return the JSON):
1. ${OUTLINE}: the outline as markdown: title, subtitle, parts, and for each chapter: number, title, one-line promise, which original lines seed it (line ranges from ${OCR}, e.g. "L94-L126"), target words (default ${TW}; a closing action chapter can be shorter), the specific facts/quotes/numbers from the original that MUST survive verbatim or near-verbatim, and a 4-8 sentence brief telling the writer what the chapter argues, its stories, its structure and how it hands off to the next chapter.
2. ${STYLE}: the style guide the writers will follow: the voice rules above, the chapter template (title; a hook paragraph opening on a specific moment; a **Bottom line:** paragraph; 3-6 H2 sections; one callout in the original's device if it has one; a final "## Do this Monday" section with 3-6 concrete actions; no summary paragraph), recurring terminology of the original, and the then-vs-now framing rule.
3. ${R}/manuscript/00-FACTS.md: a facts sheet listing every factual claim in the original about the author, their companies, clients, results and numbers, quoted from the original with its line number, plus the relevant facts from the vetted bio that writers may use. Mark anything in the original that reads as a claim you could not corroborate so writers keep it framed as the author's own account.

Return JSON matching the schema: chapters in order with n, slug (kebab-case, no number), title, promise, seed_lines, target_words, must_keep (list of short strings), brief; parts grouping the chapter numbers; facts_sheet_path.`,
}), { schema: OUTLINE_SCHEMA, label: 'architect', model: MODEL.plan, effort: 'high' })

if (!plan || !plan.chapters || !plan.chapters.length) throw new Error('architect returned no chapters')
log(`Outline: ${plan.chapters.length} chapters, ${plan.parts.length} parts`)

// ---------- Phase 2-5: per-chapter pipeline
const pad = n => String(n).padStart(2, '0')
const results = await pipeline(
  plan.chapters,
  ch => agent(BRIEF({
    role: 'implement',
    goal: `Chapter ${ch.n} (${ch.title}) is written in the author's voice to its target length`,
    context: [STYLE, `${R}/manuscript/00-FACTS.md`, OUTLINE, OCR],
    territory: [`${R}/manuscript/${pad(ch.n)}-${ch.slug}.md`],
    done: [`ls ${R}/manuscript/${pad(ch.n)}-${ch.slug}.md exits 0`, `wc -w on the chapter file prints a count near ${ch.target_words}`],
    output: 'SCHEMA',
    stop: STOP_W,
    body: `You are the ghostwriter for chapter ${ch.n} of "${plan.title}" by ${args.authorName}. Write it now into ${R}/manuscript/${pad(ch.n)}-${ch.slug}.md with the Write tool.

First read, in full: ${STYLE} (the style guide and chapter template), ${R}/manuscript/00-FACTS.md, the chapter's row in ${OUTLINE}, and the original text at ${OCR} (all of it, it is short; the seed lines for this chapter are ${ch.seed_lines}). Skim ${args.voice[0]} (first 300 lines) for how the author's voice reads in a finished book.

Chapter: "${ch.title}"
Promise: ${ch.promise}
Brief: ${ch.brief}
Must keep (verbatim or near-verbatim): ${JSON.stringify(ch.must_keep)}
Target length: ${ch.target_words} words (acceptable range ${Math.round(ch.target_words * 0.9)}-${Math.round(ch.target_words * 1.3)}). Reach it with substance (worked examples, the mechanics step by step, what goes wrong, what the reader does), never with padding or restatement.

${VOICE}

Format: markdown; first line "# ${ch.title}"; follow the chapter template from the style guide exactly; H2 sections only (no H3 unless a list needs it); no front-matter, no word count line, no notes to the editor.
When the file is written, run wc -w on it and return JSON: path, words, sections (the H2 titles).`,
  }), { schema: WRITE_SCHEMA, label: `write:${pad(ch.n)}`, phase: 'Write', model: MODEL.implement, effort: 'high' }),

  (w, ch) => agent(BRIEF({
    role: 'implement',
    goal: `Chapter ${ch.n} is copy-edited in place with zero em dashes and no banned words left`,
    context: [w ? w.path : `${R}/manuscript/${pad(ch.n)}-${ch.slug}.md`, STYLE],
    territory: [w ? w.path : `${R}/manuscript/${pad(ch.n)}-${ch.slug}.md`],
    done: [`grep -c '—' on the chapter file prints 0`, 'the structured result contains emdashes and banned_left, both 0'],
    output: 'SCHEMA',
    stop: STOP_W,
    body: `Copy-edit ${w ? w.path : `${R}/manuscript/${pad(ch.n)}-${ch.slug}.md`} in place with the Edit tool. Fix grammar, spelling, punctuation and tense slips while keeping every sentence in the author's own voice (do not make it formal, do not add words like "furthermore"). Then enforce mechanically: replace every em dash (—) and every en dash used as a dash with a period, comma, colon or parentheses; remove or rewrite every banned word/phrase from this list: delve, leverage, robust, seamless, harness (verb), cutting-edge, game-changing, landscape, tapestry, testament, navigate (metaphor), unlock, elevate, empower, journey, paradigm, synergy, crucial, vital, pivotal, "it's important to note", "in today's", "at the end of the day", "the reality is", "here's the thing", "let's be honest", "make no mistake", "not just X, but Y", "it's not about X, it's about Y", "the truth is", "whether you're a ... or a ...". Cut any paragraph that restates the previous one and any section-closing summary line. Do not shorten the chapter otherwise. Verify with bash: grep -c '—' must be 0; grep -ci for each banned term must be 0; wc -w. Return JSON: path, words, emdashes, banned_left, grammar_fixes (your count).`,
  }), { schema: CHECK_SCHEMA, label: `unslop:${pad(ch.n)}`, phase: 'Unslop', model: MODEL.implement, effort: 'low' }),

  (c, ch) => agent(BRIEF({
    role: 'research',
    goal: `Chapter ${ch.n} is fact-audited against the original text and the facts sheet, flagging every unsupported claim`,
    context: [c ? c.path : `${R}/manuscript/${pad(ch.n)}-${ch.slug}.md`, OCR, `${R}/manuscript/00-FACTS.md`],
    territory: 'READ-ONLY',
    done: ['each flag cites the exact quote, why it fails and the fix', 'every editorial marker and anachronism found is listed'],
    output: 'SCHEMA',
    body: `Fact audit for ${c ? c.path : `${R}/manuscript/${pad(ch.n)}-${ch.slug}.md`}. Sources of truth: the original text ${OCR} and the facts sheet ${R}/manuscript/00-FACTS.md (plus the vetted bio, if one was supplied). Read the chapter and list every specific claim about the author, their companies, clients, employees, revenue, dates, named people, quoted studies or statistics that does NOT appear in those sources. General mechanics of the book's subject need no source unless they cite a number "from a study". For each flag give the exact quote, why it fails, and the fix (usually: generalize it, cut the number, or attribute it as a rule of thumb). Also flag any editorial marker left in the text ([RECEIPT NEEDED], TODO, etc.) and any then-vs-now anachronism (e.g. calling a company that has since closed or been sold current). Be strict: default to flagging when unsure. Return JSON: path, flags.`,
  }), { schema: AUDIT_SCHEMA, label: `audit:${pad(ch.n)}`, phase: 'Fact audit', model: MODEL.verify }),

  (a, ch) => {
    const path = a ? a.path : `${R}/manuscript/${pad(ch.n)}-${ch.slug}.md`
    const flags = a ? a.flags : []
    return agent(BRIEF({
      role: 'implement',
      goal: `Chapter ${ch.n} has every audit flag fixed and is expanded to its target length if short`,
      context: [path, STYLE, OUTLINE],
      territory: [path],
      done: [`grep -c '—' on the chapter file prints 0`, `wc -w on the chapter file prints a count of at least ${Math.round(ch.target_words * 0.9)}`],
      output: 'SCHEMA',
      stop: STOP_W,
      body: `Patch ${path} in place with the Edit tool. ${flags.length ? `Apply every fix below (rewrite the quoted passage so the claim is gone or generalized; keep the chapter's flow and voice):\n${JSON.stringify(flags, null, 1)}` : 'No fact flags were raised.'}
Then check length: run wc -w. Target is ${ch.target_words} words. If the chapter is under ${Math.round(ch.target_words * 0.9)} words, expand it with substance that belongs to this chapter (a second worked example told from the original material or a generalized one, a step-by-step of the mechanic, a failure mode and its fix, a "what this looks like in your inbox" walkthrough) until it is in range. Never pad with restatement.
${VOICE}
Finish with: grep -c '—' = 0, no banned words, wc -w. Return JSON: path, words, applied (number of fixes applied).`,
    }), { schema: PATCH_SCHEMA, label: `patch:${pad(ch.n)}`, phase: 'Patch', model: MODEL.implement })
  },
)

const done = results.filter(Boolean)
const totalWords = done.reduce((s, r) => s + (r.words || 0), 0)
log(`Chapters written: ${done.length}/${plan.chapters.length}, ~${totalWords} words`)

// ---------- Phase 6: continuity (barrier: needs the whole book)
phase('Continuity')
const cont = await agent(BRIEF({
  role: 'review',
  goal: 'The whole manuscript is read for repetition, contradictions, weak hand-offs, terminology drift and off-voice chapters',
  context: [`${R}/manuscript/`, OUTLINE],
  done: ['every chapter file is read in order', 'each fix cites a chapter path and quotes the passage'],
  output: 'SCHEMA',
  body: `Read every chapter file in ${R}/manuscript/ (the NN-*.md files, in order) plus ${OUTLINE}. You are the continuity editor for "${plan.title}". Find: (1) the same story, tip, or number told in more than one chapter; decide which chapter owns it and what the others should say instead (a one-line pointer, "I told that story in chapter 4", or cut); (2) contradictions in facts, numbers, terminology or timeline; (3) chapters whose opening or closing does not hand off to its neighbours; (4) inconsistent terminology (the original's recurring terms) and give the canonical form; (5) any chapter that is off-voice (formal, listicle, generic). Return JSON: fixes (one entry per chapter that needs changes, with precise instructions the patcher can apply blind: quote the passage, say what to do), notes (a paragraph on the book's overall shape and anything the editor should know).`,
}), { schema: CONT_SCHEMA, label: 'continuity', model: MODEL.review, effort: 'high' })

const contFixes = cont ? cont.fixes : []
log(`Continuity: ${contFixes.length} chapters need edits`)
const patched = await parallel(contFixes.map(f => () => agent(BRIEF({
  role: 'implement',
  goal: `Continuity edits are applied to ${f.path.split('/').pop()} in place, keeping the voice and roughly the length`,
  context: [f.path, STYLE],
  territory: [f.path],
  done: [`grep -c '—' on ${f.path} prints 0`, `wc -w on ${f.path} prints a count`],
  output: 'SCHEMA',
  stop: STOP_W,
  body: `Apply these continuity edits to ${f.path} in place with the Edit tool, keeping the author's voice and the chapter's length roughly intact:\n${f.instructions}\n${VOICE}\nFinish with grep -c '—' = 0 and wc -w. Return JSON: path, words, applied.`,
}), { schema: PATCH_SCHEMA, label: `continuity:${f.path.split('/').pop()}`, phase: 'Continuity', model: MODEL.implement })))

return { title: plan.title, subtitle: plan.subtitle, chapters: done.map(r => ({ path: r.path, words: r.words })), totalWords, continuity: cont ? cont.notes : null, continuityPatched: patched.filter(Boolean).length }