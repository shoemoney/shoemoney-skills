export const meta = {
  name: 'book-ghostwriter-round',
  description: 'Book jury loop: a ghost writer per chapter fills the blanks from the author\'s own records (session logs, repos, other books, wiki), then one checker traces every added fact to its source',
  phases: [{ title: 'Ghostwrite', detail: 'Sonnet per chapter: dig the records, put the author\'s words and the ending in' }, { title: 'Check', detail: 'One Opus pass: every added fact traced to its source, privacy scan' }],
}
// args (a JSON object, passed as the Workflow tool's `args`):
//   repo, run, round, chapters, absorb, long, min, max, maxLong, brief   as in edit-round.js
//   author    the author's name, as the book's "I"
//   records   list of strings, each "path or glob: what is there and how to search it".
//             Session logs are the best source: say where they are and how the author's own
//             typed messages can be told apart.
//   voice     path of a voice guide, or a sentence describing how the author sounds
//   privacy   one paragraph: what must never appear (overrides nothing in `brief`, adds to it)
// Run this on a clean tree: the checker reads `git diff` to see exactly what the writers added.
const REPO = args.repo, D = args.run, R = args.round, P = R - 1
const BRIEFDOC = args.brief || (REPO + '/build/AUTHOR-BRIEF.md')
const MIN = args.min || 900, MAX = args.max || 1500, MAXL = args.maxLong || 1800
const LONG = args.long || [], ABSORB = args.absorb || {}
const WHO = args.author || 'the author'
const PRIV = args.privacy || 'no secrets, tokens, passwords, IP addresses, hostnames or machine names; no names of private people; nothing about family, health, money, legal matters or job hunting'
const pad = n => (n < 10 ? '0' + n : '' + n)
const DONE = { type: 'object', properties: { path: { type: 'string' }, words_after: { type: 'number' }, added: { type: 'array', items: { type: 'object', properties: { what: { type: 'string' }, source_file: { type: 'string' }, find_with: { type: 'string' } }, required: ['what', 'source_file', 'find_with'] } }, looked_for_not_found: { type: 'array', items: { type: 'string' } }, findings_applied: { type: 'number' }, better_contents_line: { type: 'string' } }, required: ['path', 'words_after', 'added', 'looked_for_not_found', 'findings_applied'] }
const CHECK = { type: 'object', properties: { checked: { type: 'number' }, confirmed: { type: 'number' }, removed_or_softened: { type: 'array', items: { type: 'string' } }, privacy_fixes: { type: 'array', items: { type: 'string' } } }, required: ['checked', 'confirmed', 'removed_or_softened', 'privacy_fixes'] }
const results = await parallel(args.chapters.map(n => () => {
  const a = ABSORB[n] || ABSORB['' + n]
  const max = (a || LONG.indexOf(n) !== -1) ? MAXL : MAX
  return agent(
    '=== BRIEF v1 ===\nSCOPE LOCK: Your task is ONLY this brief. Decide, do it, report it; do not stop to ask. Do not spawn subagents. Do not commit or push. Edit only your own chapter file.\n' +
    'ROLE: ghost writer for ' + WHO + '\nGOAL: Chapter ' + n + ' reads like ' + WHO + ' telling the story: the real words from the day, what it cost, and how it ended, all taken from the author\'s own records. Every blank a reader would notice is filled from a record or left honestly open.\n' +
    'CONTEXT:\n  ' + REPO + '/build/chapters.json (entry n=' + n + ': `target` is your file) and the contents page in ' + REPO + '/manuscript/\n  ' + BRIEFDOC + ' (truth and PRIVACY rules bind absolutely)\n  VOICE: ' + (args.voice || 'plain, first person, funny where the incident is funny, the author at fault in their own stories before anyone else') + '\n  ' + D + '/round-' + R + '-plan.md (binding; earlier plans still bind unless replaced) and ' + D + '/round-' + P + '-findings/' + pad(n) + '.md (what outside readers said about your chapter; apply what holds)\n' +
    '  WHERE THE RECORDS ARE (read-only):\n' + (args.records || []).map(r => '  - ' + r).join('\n') + '\n' +
    (a ? '  ABSORB: Chapter ' + a + ' is being removed and yours takes it in, as the plan says. Read ' + REPO + '/manuscript/' + pad(a) + '-*.md and ' + D + '/round-' + P + '-findings/' + pad(a) + '.md, build ONE chapter from both with one through-line, each incident told once, and change line 1 to the new title the plan gives. Do not edit or delete that other file.\n' : '') +
    'TERRITORY: your chapter\'s `target` file only\n' +
    'DONE WHEN:\n  1. `wc -w <target>` prints between ' + MIN + ' and ' + max + '\n  2. `grep -c "—" <target>` and `grep -c "–" <target>` both print 0\n  3. line 1 is still `# ' + n + '. <title>`\n  4. every item in `added` names a real file and a string that finds the passage in it\nOUTPUT: SCHEMA\n=== END BRIEF ===\n' +
    'How to work:\n' +
    '1. Read your chapter. Write down what a reader is left wanting: what did the author actually say when it happened, what did it cost in time or money, what happened next, did the fix hold, how did it end. Add the gaps the readers named.\n' +
    '2. Go and find the answers in the records. Spend real effort here: this is the job. The author\'s own typed messages are the best material there is. Large log files: search with rg, then pull a window with a short script; never cat one.\n' +
    '3. Rewrite the storytelling parts with what you found. Quote the author exactly, typos included, trimmed only with [...], each with its date. Tell the ending. Let the author\'s reaction carry the transition instead of an explanation. Cut an explanation for every line you add.\n' +
    '4. NEVER invent. No made-up quote, feeling, joke, number, date or outcome. If the records do not have it, leave the chapter as it is on that point and list it in looked_for_not_found. Do not write what the author "must have" felt.\n' +
    '5. PRIVACY, checked before you finish: ' + PRIV + '. If a great quote contains any of these, trim it with [...] or drop it.\n' +
    '6. Keep every rule text, code block and existing blockquote unchanged unless you drop it whole. Keep the settled facts. Use current chapter numbers in pointers. No em or en dashes.\n' +
    'After editing, read the chapter from the top as a stranger and fix anything you would skim.',
    { label: 'ghost:ch' + pad(n), phase: 'Ghostwrite', model: 'sonnet', schema: DONE })
}))
const good = results.filter(Boolean)
const list = good.map(r => r.path.split('/').pop() + '\n' + r.added.map(x => '  - ' + x.what + ' || source: ' + x.source_file + ' || find: ' + x.find_with).join('\n')).join('\n')
const check = await agent(
  '=== BRIEF v1 ===\nSCOPE LOCK: Your task is ONLY this brief. Decide, do it, report it; do not stop to ask. Do not spawn subagents. Do not commit or push.\n' +
  'ROLE: verify (fact and privacy checker)\nGOAL: Nothing a ghost writer just added to this book is false, unsourced or private.\n' +
  'CONTEXT:\n  ' + REPO + '/manuscript/ (just edited by one ghost writer per chapter; `git -C ' + REPO + ' diff` shows exactly what changed. Chapters that absorbed a neighbour have large diffs: check added facts, not moved text)\n  ' + BRIEFDOC + ' (truth and privacy rules)\n  The list below: what each writer says it added and where it says it came from.\n' +
  'TERRITORY: files in ' + REPO + '/manuscript/ (you may only delete or soften text; never add a fact)\n' +
  'METHOD: For every item in the list, open the source and confirm the passage exists and says what the chapter says (a quote matches word for word apart from [...]; a number or date matches). Then read the full diff once for anything added that is NOT on the list: quotes, numbers, dates, outcomes, feelings attributed to the author. Anything you cannot confirm: delete the sentence or cut it back to what the record supports, keeping the chapter readable. Then scan the diff for privacy: ' + PRIV + '. Remove any you find.\n' +
  'DONE WHEN: every list item is confirmed or fixed; a grep for em dashes across manuscript/ prints 0; every chapter still starts with `# N. `.\nOUTPUT: SCHEMA\n=== END BRIEF ===\n\nADDED, BY CHAPTER:\n' + list,
  { label: 'fact-check', phase: 'Check', model: 'opus', schema: CHECK })
return { check, chapters: good.map(r => ({ path: r.path, words: r.words_after, added: r.added.length, not_found: r.looked_for_not_found, contents: r.better_contents_line })) }
