---
name: free-book-outreach
description: Get a free (or minimum-price) book listed by the people who curate reading lists — GitHub awesome-lists via PR, librarians and coaches who publish resource pages via email, and directory submission forms. Use WHENEVER a book is live with downloadable PDF/EPUB and the user says "get it listed", "submit to awesome lists", "contact the curators", "find free resource lists for this", "submit PRs for the book", or "spread the free book". Encodes which channels actually yield (measured: ~35 GitHub lists evaluated → 2 worth a PR; 21 web curators → 8 contacts), the cheap gates that kill dead lists before you write anything, the paid-tier traps, and which form questions must go back to the author first.
---

# Free-book outreach

Measured on one nonfiction launch: four parallel Sonnet scouts, about 35 GitHub repos and 50 web pages read. **Result: 2 PRs, 7 emails, 2 forms.** Most candidates are dead, closed, paid or off-topic. The skill is mostly about rejecting fast and not spamming the few that are alive.

## 0. Build the landing page first

Make a public repo (README with cover, the PDF/EPUB links, store links, chapter list) **before** any
outreach. Submission forms auto-pull a title and description from the URL you paste. A raw PDF link
pulled the useless title `cdn.example.com`, while the GitHub repo URL pulled the full title and description.
For a sensitive topic (health, addiction, mental health), include crisis lines and a "talk to a professional" line. List
curators look for that.

## 1. Fan out the scouts (research only, no contact)

Run four parallel Haiku agents, each read-only and each told to open every source page rather than trust a search summary:
1. GitHub lists specific to the topic
2. Adjacent GitHub lists (neighbouring topics, free-books, books-for-<your audience>)
3. Web curators: LibGuides librarians, nonprofits, coaches' "resources" and "best books" pages
4. Topic reading lists and free-ebook directories

Require **verbatim quotes** of existing entries and of the contribution rules. The PR has to match them.

## 2. Gate GitHub lists before writing anything

Run these cheap checks in order:

```bash
gh api repos/O/R -q '{archived, pulls: .has_pull_requests, issues: .has_issues, pushed_at}'
gh pr list -R O/R --state merged --limit 20 --json author,mergedAt -q '.[]|"\(.mergedAt[:10]) \(.author.login)"'
gh pr list -R O/R --state open --limit 100 --json number | jq length      # the backlog
gh search prs --author=<you> --state open --limit 100                    # never file a 2nd PR into one repo
```

- **`has_pull_requests: false`** is a real per-repo setting now. A list that merged outside PRs in
  March 2026 had it off by October. The tell is that the scout says "PRs are disabled" while recent
  merge commits exist. Skip it, don't argue with it.
- **Read `AGENTS.md` as well as `CONTRIBUTING.md`.** Lists are adding bot triage. XargsUK/awesome-adhd
  auto-closes any resource **under 6 months public** and accepts additions **by issue form only**.
  Filing early burns the slot, and they forbid a second issue to chase it. **Park it with a date**
  in memory instead of filing.
- No outside merges in 12+ months plus a large open backlog (48 PRs) means the PR will sit. File only if the
  fit is exact, and tell the user the odds.

**Match the format exactly.** These rules all came from real lists:
- Ordering varies: alphabetical, newest-first, or insertion order. Check before inserting.
- AP title case: "Rebuilt **From** Scratch".
- "The body of your commit message should contain a link to the resource".
- "If the book is free, link to the free book and add 📖". Here the direct CDN PDF is the *correct*
  link, not the landing page.
- "Don't start the description with A or An".
- **Run the list's own linter before pushing.** EbookFoundation/free-programming-books CI runs `fpb-lint`
  (`npx -y free-programming-books-lint books casts courses more`, which exits 0 when clean). Two of its
  rules are not guessable from the file:
  - **Ordering:** it sorts with `Intl.Collator` after lowercasing and stripping the first `,` or `:`, so
    a space sorts before letters: "AI Safety…" comes before "AiExample…", which comes before "Artificial…".
  - **PDF links:** a link ending in `.pdf` needs a literal `(PDF)` after the author. `(PDF, [EPUB](url))`
    fails with "Missing PDF indication".
  That repo merged self-authored free AI books within 0-3 days (Aug-Sep 2026), so it is worth getting right.
- **Read the guide's tone too.** steven2358/awesome-generative-ai says "surprise me, make my day" for
  jumping its FIFO queue, so a little personality in the PR body is invited there. Elsewhere, keep the PR flat.

Each PR: one line, one file. Verify with `gh pr view N -R O/R --json additions,deletions,changedFiles`
(expect +1 −0, 1 file). **Disclose authorship** in the PR body.

## 3. Web curators: invited suggestions only

Contact only pages that **invite** suggestions ("email me if you'd like to suggest a resource",
"is your favourite book missing? let me know") or that have a named librarian on the guide. Then run
a contact check (MX record exists, address appears literally on the curator's own site), plus a sent-check.

The email is a fixed template with **one** slot that matters, the hook. It must be one specific, TRUE sentence
from their page, such as a section they have or a comparable book they list. Library guides
with a tab for your genre plus a comparable title are the best fit.

Opus-review every draft before sending. Things that needed fixing in practice:
- a long, clunky list name repeated in the ask: say "your list"
- **a closed list** ("7 essential books…"): don't ask to add an 8th. Ask for "the next update or a follow-up".
- an awkward hook that buried the invitation: lead with their invitation

Suggested rules for your outbound mail (adjust to taste): no jokes, no em or en dashes, no phone number. Send from your own mail client, and do a dry run or read-through first. Sweep for bounces afterwards (see below).

## 4. Forms: free tier, and the author answers the personal ones

- **Paid traps:** a $349 "Featured" tier beside the free "Standard" one, ManyBooks permafree at $39,
  a Free-eBooks.net $49/yr "promotional" fee, Freebooksy paid features. Always choose the free path, and say
  in the report which ones were paid-only.
- **Questions that commit the author** need answers before filling: personal-status disclosures, podcast or
  Q&A availability, shipping physical copies, plus an "I confirm all information is accurate" attestation.
  Batch them into **one** AskUserQuestion with recommended defaults. Don't stop the whole
  campaign for it. Do the GitHub and email work while waiting.
- **Directory terms that need the author's call:** an exclusivity preference (it clashes with Amazon
  and the CDN), or "no books written purely by AI" when the book was AI-assisted. Ask, and default to skipping.
- **"Write for us" can be a hiring form.** Latent Space's "guest post" Google Form turned out to be
  a writer recruitment form. It needs a Google sign-in, wants two story pitches "that would not be predicted
  by an LLM", and asks whether you want a part- or full-time role. Scouts label a form by its title, so
  open it before planning to fill it. The actual pitch route was `tips@` on the about page ("News tips and
  pitches"). The scout had reported `business@`, which is for sponsorships. Cloudflare hides those addresses
  as `data-cfemail` (XOR every byte with the first one), and FreeComputerBooks shows its address only as an image.
- **Dead communities:** check that the domain still resolves to the community. One support
  community's domain was a registrar for-sale page.

For browser-automation mechanics, expect downshift dropdowns, hidden checkboxes, a form API rejecting URLs in a note field, and a hung run wedging the browser session: reuse one session and read state back after every click.

## 4b. KDP Select: link to the book, don't host it

If the ebook is in KDP Select, the official enrollment help page says: "During the 90-day enrollment
period, the Kindle eBook can only be distributed through KDP and public libraries. However, you can continue
to distribute print… or other formats." So classify every venue:
- **Link-only listings are fine.** That covers awesome lists, FreeComputerBooks, OnlineProgrammingBooks,
  Goodreads, Open Library (print ISBNs only) and Author Central.
- **Venues that host the file conflict with Select.** That covers Leanpub, NetGalley, BookSirens, Google
  Books, Internet Archive, Free-eBooks.net, ManyBooks and Obooko. Park them with the Select end date.

## 4c. Communities: what the rules actually say

- **Hacker News:** books are not Show HN. Its rules say "Off topic: blog posts, sign-up pages, newsletters,
  lists, and other reading material… Make a regular submission instead." Add a `[pdf]` suffix when linking
  a PDF. The guidelines also say "Please don't put generated text in HN posts", so the author writes the
  title and first comment. You only supply facts.
- **Reddit:** a lesson-first post that stands on its own, with the book disclosed in the last line ("I
  wrote it"). Check each sub's sidebar first.
- **Promo copy drafted by an agent invents vivid detail** even under a "never invent" rule (a known failure mode). Grep every claim against the manuscript before anyone posts it.

## 5. Ledger and bounce sweep

Keep a ledger in the project with three tables: Sent/filed (date, target, channel, status, URL), Parked
(why, and a revisit date), and Skipped (why). It is what turns "I think we contacted them" into receipts.

Bounce and auto-reply sweep over your mailbox (repeat it the next day, because slow bounces arrive late). In Gmail, search:

```
newer_than:1d (from:mailer-daemon OR from:postmaster OR subject:"Undeliverable" OR subject:"Delivery Status Notification" OR subject:"automatic reply" OR subject:"out of office")
```

List sender, date and subject of every hit (a mail-client export or a script over your mail API both work), then mark each outreach row bounced, auto-replied, or fine in the ledger.
## Report shape

End with three groups: what was filed and sent (links, odds), what is parked (with dates), and what
was skipped (with reasons). Bigger opportunities found along the way go in **Parked**, not into the
session. For example, a magazine that takes 500–800 word guest posts rather than list additions.
