---
name: kdp-title-recovery-and-ui
description: Recover a KDP book whose source is lost and drive the KDP web UI (kdp.amazon.com) to resubmit it — the Quality Notifications dashboard where a "Suppressed" title hides (buy button pulled, two "Make corrections" items, e.g. Critical "Conversion" because the original upload was a PDF, and "Formatting - Page Breaks"), the bookshelf "more actions → Download latest manuscript" that fails on old titles, the Kindle previewer page-scrape + OCR that always works, and the fact that Gmail attachments beat every fleet/NAS search for an old manuscript. Use WHENEVER a KDP title shows "Suppressed", "Updates in review" that never clears, a quality notice about typos/conversion/page breaks, whenever the user "can't find the original" of a published book, and WHENEVER you automate kdp.amazon.com with Playwright — covers the CKEditor description that ignores innerHTML edits, print-page AI comboboxes that are custom widgets while Kindle pages use real <select>s, the two "I confirm" boxes, the non-DRM consent box, the Assign-ISBN dialog, the collapsed "Upload a cover you already have" accordion, Kindle titles that ARE editable after publication, and re-processing that restarts when you swap a cover after the manuscript.
---

# KDP title recovery and UI driving

Measured across four real titles.
Everything below was hit, not read about.

## 1. Where the complaint actually lives

The bookshelf shows a title as "Live" even when Amazon has **suppressed** it. The only tell is the
small "View all open eBook quality issues → Quality Issues Dashboard" link above the bookshelf. The
direct URL `/en_US/quality-issues` 4xx's without the signed `qpt` token; click the link.

On the dashboard: a title card with status **Suppressed** and a "Make corrections (N)" tab. Click
the tab to list items; each has "View Details" (an `<a href="#">`, expand via JS click if Playwright
says it is not visible) and an "I will fix it" toggle. Items seen:

- **Critical / Conversion**: "While we accept PDF files for Kindle book conversion, some images and
  embedded formatting do not convert." Translation: the Kindle was built from a PDF upload. Fix is a
  real EPUB/DOCX, not a better PDF.
- **Distracting / Formatting - Page Breaks**: "missing a page break between chapters or sections".
  Fix is one XHTML file per chapter (any H1-per-chapter EPUB builder does this).

Resubmitting a proper EPUB on the SAME title keeps the ASIN, reviews and rank; the items clear on
Amazon's re-review. Leave price alone unless told.

## 2. Getting the manuscript back

Order of attack, cheapest first:

1. **Gmail, not your disks.** The original production thread (co-writer, proof PDFs, cover files) lived
   only in mail. `X-GM-RAW` searches like `filename:<yourbook>`, `"<title>" has:attachment`,
   `<coauthor name> has:attachment`, `subject:<book>` found the final Kindle interior DOC, the print
   DOCX, every chapter DOCX, the CreateSpace proof PDF and the cover PDF. A disk-wide `find` found a
   four-chapter early draft and an audiobook. Search mail first; it is where authors actually send
   manuscripts.
2. **KDP bookshelf → Kindle "more actions" → Download latest manuscript / Download latest cover
   file.** Exists on every Kindle title; on an old title it alerts "Manuscript failed to download.
   Contact Customer Support." Try it, expect it to fail on old titles.
3. **Scrape the online previewer.** Launch Previewer → the page fetches
   `https://kdp.amazon.com/preview/kindle/editor/navigatePage?action=…&device=FIRE_HD&w=1000&h=1600&imgFormat=JPEG&imgCQ=HIGH&token=…`
   and returns `{Page:{Image:<base64 JPEG>, PageActionsList:[{ActionType:'NEXT', ActionArguments}]}}`.
   Start from `GSDWCI/DOPS/<titleId>?device=FIRE_HD&cGUID=<contentGUID>&token=…` (BookActionsList has
   GOTO_COVER / GOTO_SRL), follow NEXT until CurrentLocation stops moving, stash base64 in
   `window._pages`, dump 40–60 pages per `browser_evaluate filename=` call, decode, `tesseract --psm 4`.
   339 screens ≈ 6 minutes to scrape, ≈ 8 minutes to OCR; text is clean enough to copy-edit. Chapter
   openers OCR as "1 Intros and Angles" but "2 I Am God" becomes "21Am God"; fuzzy-match against the
   Contents page. See `references/previewer-scrape.js`.
4. Pick the final text by word count against the printed proof: the Kindle interior DOC (83,419)
   and the "finalw" doc (83,624) both sat within 2% of `pdftotext` of the proof (84,874 incl. running
   heads); the "Full For Print 11.30" DOCX (79,608) was an earlier pass.

Convert `.doc` with `textutil -convert docx` then `pandoc -t gfm --wrap=none`; chapter numbers come
out as `**1**` lines (sometimes `**\` + newline + `17**`), titles as the next bold line.

## 3. Driving kdp.amazon.com with Playwright MCP

Details pages
- **Description is CKEditor.** Editing the iframe's innerHTML "works" on screen and does NOT save.
  Use `CKEDITOR.instances.editor1.setData(html); ed.updateElement(); ed.fire('change')`, then Save.
- **Kindle title/subtitle/edition were editable** on a years-old title (KDP accepted a new title and subtitle and persisted them after reload).
  Do not assume "locked"; try, save as draft, reload, read the field back.
- Categories dialog: `[role=dialog] select` cascade (top level → sub → sub), then placement
  checkboxes whose labels are in `parentElement.innerText`; "N out of 3 category placements selected".
  Print and Kindle trees differ (Kindle: "Nonfiction › Business & Economics…", print: "Books › Business
  & Money › Marketing & Sales › Marketing › Direct/General/Web Marketing").
- Creating a paperback/hardcover from the Kindle row ("+ Create paperback") pre-fills title,
  subtitle, author, description, keywords and (for the hardcover) the paperback's categories.
- Two "Save and Continue" buttons exist on details pages (`#save-and-continue-announce` is the real
  one; the other is in the unsaved-changes modal).

Content pages
- **AI-Generated Content**: Kindle pages use real `<select id="generative-ai-questionnaire-{text,images,translations}">`
  (`selectOption` works). PRINT pages use custom `[role=combobox]` widgets with ids like `select--rf-`:
  click the combobox, then click `[role=option]:has-text("None")`. The tool-name textbox
  (`input[placeholder*="DALL"]`) appears only after an Images answer other than None; set it via the
  native value setter + input/change events.
- After a new upload, an alert appears: "It looks like you've uploaded a new manuscript or book
  cover" with a `[role=checkbox]` "By clicking this, I confirm that my answers are accurate". Kindle
  pages can have TWO of them; click both (`>> nth=0`, `>> nth=1`). Save stays disabled until checked.
- DRM off ⇒ `#data-non-drm-download-consent` must be checked or Save says "Consent is required when
  not applying Digital Rights Management."
- Free ISBN: the radio is pre-checked but files sit at "Please provide an ISBN so that we may start
  processing your file" until you click **Assign ISBN** and confirm the dialog's second Assign ISBN.
- Cover upload on Kindle: "Upload a cover you already have (JPG/TIFF only)" is a collapsed accordion
  `<a>`; click it first, then `#data-assets-cover-file-upload-browse-button-announce`.
- Uploading a cover AFTER the manuscript restarts processing for both; a beforeunload dialog fires if
  you navigate mid-edit — dismiss it (accept=false), save as draft, then navigate.
- Processing text on the page can go stale; reload the content page before concluding it hung.
  Paperback ≈ 5–7 min, hardcover longer, Kindle EPUB ≈ 2 min then "Running quality check" ≈ 1 min.
- The print previewer's "Review: We've removed non-printable markup … check pages 12, 13, …" means
  the PDF carries link annotations (markdown autolinks). Regenerate with linkify off; the notice
  disappears and the underlines with it.
- "Yes, my cover has a barcode" stays unchecked when your wrap leaves the white 2×1.2 in zone empty.
- Approve in the previewer, then Save and Continue, then Publish. Publishing lands on
  `/bookshelf?publishedId=<id>`; the row reads "In review" (new) or "Live, updates in review".
- Unpublish a Kindle: row → `button[aria-label="more actions"]` → popover "Unpublish eBook" → a
  confirm dialog ("Are you sure…") with its own Unpublish button. Select-enrolled titles keep their
  90-day exclusivity after unpublishing.

Hardcover geometry without the calculator: spine = pages × ppi + 0.189 in (white 0.002252, cream
0.0025); wrap = 2 × (6.197 + 0.5905) + spine wide, 10.417 tall for a 6×9. Matched the KDP calculator
for 126 pp white (0.473) and 378 pp cream (1.134).

## 3b. Additions measured on a three-format launch (eBook + paperback + hardcover in one night)

- **One "I confirm my answers are accurate" box PER file uploaded after the AI questionnaire is
  answered.** Re-upload manuscript then cover → two boxes; Save is blocked with "Confirm your answers
  are accurate and check the box." until *every* one is checked. `[role="checkbox"][aria-checked="false"]`
  targets whichever is still open; strict-mode errors mean two match — use `>> nth=0`.
  Re-uploads also RESET a previously checked box. Verify `aria-checked` after every upload.
- **Print-page (MDN) checkbox ignores synthetic `.click()`** on the `div[role=checkbox]`; a real
  Playwright click on the `div` ALSO did nothing twice. What worked: real click on its label
  (`#mdn-checkbox-label-<id>` from `aria-labelledby`). Ids rotate (`--r13-`, `:r3:`) after every
  re-render, so re-read `aria-labelledby` before each click. Read the state back; do not trust the click.
- **Kindle radios sit under `<i class="a-icon a-icon-radio">`** which intercepts pointer events;
  `fill_form` type=radio times out. JS-click the input: `input[type=radio][value="35_PERCENT"]`.
- **Playwright `select_option` on the category subcategory fails ("did not find some options")** when
  the label you assume is not in the tree ("Memoirs" may not be; it is "Professionals & Academics",
  "Business" on Kindle vs "Business & Industry" in print, the same topic is named differently in the Kindle and print trees).
  Read the options via evaluate first, then set via the native value setter + `change`.
- **Snapshot taken in the same call as a navigating click is a pre-render shell** (29 lines). Re-snapshot.
  Refs (`f6e213`) die after uploads; drive by CSS ids instead.
- `browser_wait_for(text=…)` hard-caps at 5 s. Conversions take minutes: `time: 60`, then read.
- "Assign ISBN" opens a modal whose Assign button blocks every other click on the page (manuscript
  upload timed out on "css-19cvwj2 intercepts pointer events") until confirmed.
- **Two drivers, one browser.** The user authenticates in the Playwright window and it stays on their
  screen; they keep clicking. Tonight a paperback went "In review" at KDP's default $6.00 and a stray
  print-setup page opened with zero clicks from the agent — the user had clicked Publish himself.
  The tell: a tab's URL changes between two read-only evaluates. Stop, ask, do not act.
- Publishing lands on `/bookshelf?publishedId=<id>`; a title "In review" cannot be re-priced until
  review clears — set the floor price BEFORE handing the Publish button to a human.

## 4. Cover compositing lessons (see references/cover-composite.md)

- **Print previewer Approve:** `text=Approve` matches two spans (enabled + disabled variants) and clicking the
  span is intercepted by the real control. Click `input[type="submit"][aria-labelledby="printpreview_approve_submit-announce"]`.
  Then `button:has-text("Save and Continue")` on the content page it redirects to (print-setup pages have no
  `#save-and-continue-announce`).
- **Find the true floor price without a formula:** fill the USD field with `0.01`, wait ~2 s, read
  "Amazon.com: Price must be at least 12.04 USD" / "Min. $12.04, Max. $250.00", then fill exactly that.
  KDP auto-clamps other marketplaces to their own floors (Amazon.ca showed 13.99). The native value setter
  on these price inputs throws "Illegal invocation"; use a real Playwright `fill`.

## 3c. Additions measured on a whole-catalog re-price to KDP floors

- **"In review" locks print pricing, but it can silently drop to "Draft" hours later and unlock.**
  A paperback and hardcover sat "In review" ($14.95/$49.95) for ~4 h after an eBook
  edit, then showed **Draft** on the bookshelf with all three setup steps still "Completed". That is
  NOT a rejection: probe 0.01 → floor → Publish worked first try and put them straight back "In review"
  at the new price. Poll the bookshelf for *either* Live or Draft, not just Live.
- **KDP title-setup pages re-challenge auth after a few hours; the bookshelf does not.** Every
  `/print-setup/...` and `/title-setup/...` URL (and the bookshelf's own "Edit ... pricing" links)
  redirected to `amazon.com/ap/signin` with the email prefilled and a password/passkey prompt, while
  `/bookshelf` still rendered fully from the same cookies. Tell: the tab title flips to "Amazon Sign-In"
  and the URL carries `openid.mode=checkid_setup&fct=...`. Only the user can clear it (password or
  Touch ID passkey on the Playwright window); the next poll works once `openid.pape.auth_time` in the
  return URL is fresh. Do not hunt for credentials.
- **Print floors seen on one re-price run (B&W, KDP displayed minimum):** paperback $5.14–$13.84, hardcover
  $11.94–$16.98 across five titles; every one accepted "fill exactly the displayed minimum" with no
  other-marketplace validation errors. The Publish dialog reads "Your changes have been saved,
  submitting title for publishing" for a re-price on a Live title and "Your paperback has been
  submitted" (landing on `/bookshelf?publishedId=`) for a Draft one; both are success.
