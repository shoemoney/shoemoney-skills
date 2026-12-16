# Changelog

## 2026-12-16

### Added
- 📚 `book-jury-loop`, `book-rewrite-workflows`, `kdp-title-recovery-and-ui`, `proofreader`, `free-book-outreach`: the rest of the book-publishing kit.

### Changed
- `build-ebook-kdp`, `kdp-book-launch`, `kdp-print-cover-rejections`, `ghostwriter`, `md-to-pdf-render`: synced to the latest versions. Book-specific titles, paths and author details are now placeholders, so the skills work for any author.
- `kdp-book-launch` now ships the full build pipeline (cover, spine and KDP calculator scripts, specs, gotchas).
- Scripts read `OPENROUTER_API_KEY` from the environment; `extract.py` takes its input path as an argument.
