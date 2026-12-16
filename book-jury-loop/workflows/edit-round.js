export const meta = {
  name: 'book-edit-round',
  description: 'Book jury loop: one continuity editor settles cross-chapter facts across the whole book, then each chapter is polished against the last round of reader findings',
  phases: [{ title: 'Continuity', detail: 'One Sonnet editor, whole book' }, { title: 'Polish', detail: 'Sonnet per chapter' }],
}
// args (a JSON object, passed as the Workflow tool's `args`):
//   repo      absolute path of the book repository (chapters in repo/manuscript/NN-*.md, list in repo/build/chapters.json)
//   run       absolute path of the run folder (plans, findings, verdicts)
//   round     the round being applied: reads round-<round>-plan.md, round-<round-1>-findings/NN.md, round-<round-1>-cross.md
//   chapters  chapter numbers to edit (leave out the ones being absorbed)
//   absorb    {"<absorber>": <removed>, ...} or {}; the absorber's editor merges the removed chapter in
//   long      chapter numbers allowed up to maxLong words (absorbers are long automatically)
//   min, max, maxLong   word limits (defaults 900, 1500, 1800)
//   brief     path of the author brief (voice, truth and privacy rules)
//   skipContinuity  true to run the polish phase only
const REPO = args.repo, D = args.run, R = args.round, P = R - 1
const BRIEFDOC = args.brief || (REPO + '/build/AUTHOR-BRIEF.md')
const MIN = args.min || 900, MAX = args.max || 1500, MAXL = args.maxLong || 1800
const LONG = args.long || [], ABSORB = args.absorb || {}
const pad = n => (n < 10 ? '0' + n : '' + n)
const LOCK = '=== BRIEF v1 ===\nSCOPE LOCK: Your task is ONLY this brief. Decide, do it, report it; do not stop to ask. Do not spawn subagents. Do not commit or push.\n'
const C = { type: 'object', properties: { files_changed: { type: 'array', items: { type: 'string' } }, facts_applied: { type: 'array', items: { type: 'string' } }, left_open: { type: 'array', items: { type: 'string' } } }, required: ['files_changed', 'facts_applied', 'left_open'] }
const DONE = { type: 'object', properties: { path: { type: 'string' }, words_after: { type: 'number' }, findings_applied: { type: 'number' }, findings_rejected: { type: 'array', items: { type: 'string' } }, better_contents_line: { type: 'string' } }, required: ['path', 'words_after', 'findings_applied', 'findings_rejected'] }

let cont = null
if (!args.skipContinuity) {
  cont = await agent(
    LOCK + 'ROLE: continuity editor for a whole book\nGOAL: After your pass, no two chapters give two answers to one question, nothing in the settled facts is contradicted anywhere, and anything told in full in two chapters is told in one.\n' +
    'CONTEXT:\n  ' + D + '/round-' + R + '-plan.md (binding: its new settled facts. Earlier round plans in the same folder still bind unless this one replaces them. Merges of whole chapters and fixes the plan assigns to one chapter are done by chapter editors after you: leave those)\n  ' + D + '/round-' + P + '-cross.md (what outside readers found between chapters; check each against the text)\n  ' + BRIEFDOC + ' (voice, truth and privacy rules)\n  ' + REPO + '/manuscript/ (front matter 00-* and every chapter; read all of it before editing)\n' +
    'TERRITORY: any file in ' + REPO + '/manuscript/ except the contents page\n' +
    'METHOD: Read the whole book first. For each settled fact, grep every chapter for text that touches it, read around each hit, and make every mention agree with the smallest edit. For each cross-chapter finding, open the chapters named, decide which statement the settled facts and the files on this machine support, and fix the others. Where a thing is told in full in more than one chapter, keep it in the home the plan names and cut the others to one clause and a chapter pointer.\n' +
    'RULES: Add no new fact, date, number or quote except one you read in a file on this machine while checking. Never change words inside a blockquote, code block or quotation marks unless the plan says so. Keep line 1 of each chapter. No em or en dashes. Use current chapter numbers in pointers. Keep each chapter between ' + MIN + ' and ' + MAXL + ' words. Do not polish prose that is not part of a contradiction or a duplicate: another editor does that next.\n' +
    'DONE WHEN: you can state for each settled fact which files you changed; a grep for em and en dashes across manuscript/ prints 0; every chapter still starts with `# N. `.\nOUTPUT: SCHEMA (left_open = what you found and could not settle, with the two conflicting passages named)\n=== END BRIEF ===',
    { label: 'continuity', phase: 'Continuity', model: 'sonnet', schema: C })
}
const results = await parallel(args.chapters.map(n => () => {
  const a = ABSORB[n] || ABSORB['' + n]
  const max = (a || LONG.indexOf(n) !== -1) ? MAXL : MAX
  return agent(
    LOCK.replace('Do not commit or push.', 'Do not commit or push. Edit only your own chapter file.') +
    'ROLE: implement (line editor)\nGOAL: Chapter ' + n + ' is a pleasure to read straight through: every reader finding that holds is fixed, hedging is gone, and the settled facts are untouched.\n' +
    'CONTEXT:\n  ' + D + '/round-' + R + '-plan.md (binding, including its style section and every fact that names your chapter; earlier round plans still bind unless replaced. Cross-chapter facts were applied a moment ago by a continuity editor: do not undo them, and if your chapter still disagrees with one, fix your chapter)\n  ' + D + '/round-' + P + '-findings/' + pad(n) + '.md (what outside readers said about your chapter; some are already fixed, so check the current text first)\n  ' + BRIEFDOC + ' (voice, truth, privacy; where it conflicts with the plan on shape or length, the plan wins)\n  ' + REPO + '/build/chapters.json (entry n=' + n + ': `target` is your file) and the front matter in ' + REPO + '/manuscript/00-*.md\n' +
    (a ? '  ABSORB: Chapter ' + a + ' is being removed and yours takes it in, as the plan says. Read ' + REPO + '/manuscript/' + pad(a) + '-*.md and ' + D + '/round-' + P + '-findings/' + pad(a) + '.md, and build ONE chapter from both with one through-line, each incident told once. Change line 1 to the new title if the plan gives one. Do not edit or delete that other file.\n' : '') +
    'TERRITORY: your chapter\'s `target` file only\n' +
    'DONE WHEN:\n  1. `wc -w <target>` prints between ' + MIN + ' and ' + max + '\n  2. `grep -c "—" <target>` and `grep -c "–" <target>` both print 0\n  3. line 1 is still `# ' + n + '. <title>`\nOUTPUT: SCHEMA (better_contents_line: a one-line description for the contents page if the current one no longer fits)\n=== END BRIEF ===\n' +
    'How to work:\n- Check each finding against the text as it is now. Apply it if it holds; list it in findings_rejected with the reason if the reader is wrong, if it asks for an invented fact, or if it would contradict a settled fact.\n' +
    '- State a limit once, in one plain sentence. Cut disclaimers that repeat it.\n' +
    '- Add NO new fact, date, number, quote, file name or command, except a fact you read in a file on this machine while checking a finding. Never alter words inside a blockquote, code block or quotation marks; drop a quote whole or shorten it with [...].\n' +
    '- Keep the incidents, the numbers, the costs and the humor. Use current chapter numbers in pointers and confirm each pointer by opening the chapter it names.\n' +
    'After editing, read the chapter from the top as a reader who has read every earlier chapter, fix anything you would skim, and run the checks.',
    { label: 'r' + R + ':ch' + pad(n), phase: 'Polish', model: 'sonnet', schema: DONE })
}))
return { continuity: cont, chapters: results.filter(Boolean) }
