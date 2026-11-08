# Project diary

Updated with the `diary` skill (`/diary`). New sessions load "Pick up here" and "Pending" automatically.

## Pick up here

_Last updated: 2026-11-08, branch `develop`._

- The app works: library, add a book through catalog search, re-reads with place and format, and a configurable dashboard. Run it with `python3 server.py`, or `python3 server.py --dev` to experiment on a separate database.
- The project is in a private GitHub repo. `main` is production and `develop` is where work happens. `develop` has the re-reads work and is pushed. `main` is still at the initial commit.
- **Schema version 3 is not on `main`.** Merge `develop` into `main` only when the user asks. The real library upgrades the next time the app starts from this code, leaving a backup at `data/books.db.v1.bak`. After that, the older `main` code can't open it until `develop` is merged.
- **Never push without the user's explicit approval for that specific push.** A request to commit is not approval to push.
- Commits are checked automatically for keys and personal information by `.githooks/`, which needs `scripts/setup.sh` once per clone.
- The local folder was renamed from `book_tracker` to `book-tracker`. Sessions must start from the new folder.
- The session hooks have only been tested by running them directly, so check they fired when starting the next session.
- **Next step:** ask the user to add real books, then ask which charts or breakdowns are missing. Settle the country question under Pending before building anything that depends on it.
- Wikidata rate-limits quickly. Avoid bursts of author lookups when testing.

## Pending

**Open questions**

- [ ] What should "country" mean? It is currently the author's country of citizenship, the only version that can be filled in automatically. The alternative is where the book is set or first published, entered by hand.
- [ ] Should Claude Code also be set to always ask before `git push`? The rule is written in `CLAUDE.md` and memory, and a permission setting would enforce it. Offered, not yet answered.

**Setup for the user**

- [ ] Add full name, address and phone to `.private-patterns`.

**Product ideas**

- [ ] Language of each book as a new field and dashboard breakdown.
- [ ] Reading pace, and a yearly reading goal.
- [ ] Support more than one genre and author per book. Today each book has one of each.
- [ ] Use from a phone. It only runs on the user's Mac for now.

## Decisions

- Python standard library, SQLite and plain JavaScript, because the Mac had no Node or Flask and this needs nothing installed. New dependencies need the user's approval.
- Each dashboard breakdown is one entry in `DIMENSIONS` in `store.py`, so the dashboard can grow without chart-specific code.
- `main` is production and `develop` is for development. `--dev` uses `data/dev.db` so experiments can't touch the real library.
- Exact personal values live in the uncommitted `.private-patterns`, so the blocklist doesn't itself leak them.
- Claude commits only when asked, and never pushes without the user's explicit approval for that specific push, because the user wants the final say on anything reaching GitHub.
- The project might be shared one day, so avoid assuming a single reader where that's cheap. No logins or hosting yet.
- Rating and most relevant phrase are per book, confirmed by the user. Formats are Paper, Ebook and Audiobook, because the user doesn't distinguish paperback from hardcover.
- Dates, place and format belong to a reading, not the book, so a book can be read many times. In the dashboard, pages count once per finished reading and each reading lands in its own period, while "books" and averages count a book once, so re-reads don't skew them.

## Log

### 2026-11-08: Re-reads and richer book details

- Removed the current page field. Added readings (dates, place, format; any number per book), fiction or non-fiction, gift or recommendation, the most relevant phrase, and ratings with one decimal.
- Added a free-text "who or where it came from" for each book, and merged Paperback and Hardcover into Paper.
- Added dashboard breakdowns for type, origin, source, place and format, a "Times read" measure and summary tile, and a type filter.
- Schema version 3, with chained migrations in `init_db` and an automatic backup before they run.
- Verified: 77 unit tests including both migrations, a trial upgrade from version 1 to 3 on a copy of the real library (book, dates and charts kept), and automated browser checks of the new form and charts on throwaway data. The real library itself has not been upgraded yet.
- Committed and pushed to `develop` at the user's request, together with the push rule in `CLAUDE.md`.

### 2026-11-08: Project setup and GitHub

- Added this diary, the `diary` skill, session hooks and `CLAUDE.md`.
- Added the privacy check on commits and commit messages, plus the same check in GitHub Actions on push.
- Added `--dev` mode and the `main`/`develop` split, created the private repo, and renamed the local folder to `book-tracker`.
- Verified: unit tests pass, and a commit containing a fake key was refused in a throwaway copy of the repo. The GitHub Actions check passed on `main` and `develop`.
- The user added a rule to `CLAUDE.md` that nothing is pushed without their explicit approval. Not committed yet.
- Not verified in a live session: the SessionStart and Stop hooks, which were only run directly with sample input.

### 2026-11-08: First version of the app

- Built the library, add-book search (Open Library for book data, Wikidata for the author's country) and the configurable dashboard.
- Verified with unit tests and automated browser checks on sample data, including live catalog lookups.
- Known limits: genre and country are best guesses, one genre and first author only, and Wikidata lookups can be rate-limited, in which case the user types the country in.
