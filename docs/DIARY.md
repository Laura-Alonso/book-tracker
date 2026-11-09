# Project diary

Updated with the `diary` skill (`/diary`). New sessions load "Pick up here" and "Pending" automatically.

## Pick up here

_Last updated: 2026-11-09, branch `develop`._

- The app works: library, catalog search, re-reads, a configurable dashboard, and now Kobo sync. `python3 server.py` opens the real library, and `python3 server.py --dev` a practice one. `--dev` only picks the database: the code that runs is whatever branch is checked out.
- `main`, local and on GitHub, is at `f87ec9d` with the same code as `develop` at `b7f68cb`. Merge to `main` only when the user asks.
- **On `develop`, not yet on `main`:** Kobo sync (`kobo.py`, the Sync Kobo dialog), the To review mark, catalog search for books to review, and schema version 6.
- The user tested a fresh Kobo import in `--dev` and confirmed it works, including the search on To review books.
- **Next step:** merge to `main` when the user asks, then ask what comes next.
- The dev library was emptied before that test, with a copy in `data/dev.db.before-reimport.bak`. The real library is still at schema 5 with `data/books.db.v3.bak` as its backup, and upgrades to 6 the next time it starts on this code. A server started before a Python change must be restarted.
- **Never push without explicit approval for that specific push**, and run the `audit` skill before every push. No Claude attribution in commits or pull requests.
- The commit and push hooks in `.githooks/` need `scripts/setup.sh` once per clone.
- Page behavior can be tested with Google Chrome: `--headless=new --virtual-time-budget=60000 --dump-dom`, against a throwaway server with a test script added to a temporary copy of `static/`. Safari automation is off.
- Wikidata rate-limits quickly. Avoid bursts of author lookups when testing.

## Pending

**Setup for the user**

- [ ] Add full name, address and phone to `.private-patterns`.

**Product ideas**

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
- "Country" means the author's country of citizenship, confirmed by the user. It is also the only version that can be filled in automatically.
- `git push` always prompts through `permissions.ask` in `.claude/settings.json`, so the push rule is enforced by Claude Code and not only written down.
- Every push is preceded by the `audit` skill and scanned by `.githooks/pre-push`, because a push sends all outgoing history and messages, while the commit hook only sees what is being committed. The hook also covers pushes made outside Claude.
- Genres are a fixed list in `store.GENRES`, set by the user and grouped under Fiction or Non-fiction, so a genre always implies its type. The user's translations are final: Costumbrismo is Heritage, Intriga is Mystery, Divulgación is Scientific dissemination, Historia is History and Cuentos is Tale.
- Type and genre are never guessed from the catalog, at the user's request. The user always chooses them.
- `none` in `origin` or `origin_detail` means the user answered "none", while NULL means not answered and is highlighted in the form. Choosing none for `origin` forces it on `origin_detail`. Charts and suggestions leave it out.
- Kobo sync reads only title and status, over USB, and never writes to the device. The user chose information only, with no ebook files. Changes are previewed and confirmed. Status moving backward, Abandoned books, repeated titles and books not downloaded are shown but left unticked.
- `needs_review` marks books imported from the Kobo. It is cleared only by saving the edit form, so a quick status change in the list keeps it.
- `author_nobel` is unknown (NULL) until the author is looked up, which is different from 0 (no prize). Any Nobel counts, not only Literature, and the user can correct the checkbox.

## Log

### 2026-11-09: Kobo sync and To review mark

- Added a Sync Kobo button with a preview of new books and status changes, matching titles without regard to accents, capitals or spacing.
- Imported books get a To review badge and tab. Schema version 6.
- Opening a book still to review now searches the catalog for its title, and typing a title in the form searches too. Picking a result on an existing book keeps its title, so the Kobo sync still recognizes it, and saves its cover.
- Verified in headless Chrome on a temporary copy of the dev library with the real catalog, for 4 books: the search runs on opening and clicking a result fills the fields. Sync Kobo itself was used by the user, not driven by a test. The user still reported empty fields, so a prompt to click the matching book was added. Whether that resolves it is not known yet.
- Kobo status maps 0 to pending, 1 to reading and 2 to read. Imported books have no reading dates, so they stay out of the charts by month until dates are added.
- Verified: 124 unit tests, and a rehearsal against the real device with in-memory copies of both libraries. The device database was byte-for-byte unchanged, a second sync offered nothing new. `app.js` parses, but the dialog was not driven in a browser.

### 2026-11-09: Released to main

- Merged `develop` into `main` at the user's request (`f87ec9d`) and pushed it, after the `audit` skill passed. All 101 unit tests passed on `main` after the merge.
- The real library was upgraded to schema 5 when the user started the app. Its books and readings are intact, and the previous version is in `data/books.db.v3.bak`.
- Local and GitHub `main` match.

### 2026-11-09: Final genre names, no guessing, empty-field highlight

- Renamed genres to the user's wording through schema version 5, because the dev database had already saved the earlier names.
- Removed all genre and type guessing from catalog search.
- Empty fields in the book form now show a tinted background and outline. Added a None answer for how a book came to the user and for who or where it came from, which clears the highlight.
- Verified: unit tests including the migration from version 4, and the upgrade run on in-memory copies of both databases. `app.js` parses, but the highlight was not seen in a browser.

### 2026-11-09: Language, Nobel marking and fixed genres

- Added a language dropdown and a dashboard breakdown for it. Added the user's 18 genres as the only options, filtered by Fiction or Non-fiction. Catalog search now guesses only from that list.
- Nobel winners are detected in the same Wikidata request as the country, so it adds no lookups. It runs when picking a catalog result, changing the author, or opening an older book not yet checked. Older books only save the result if the user saves the form.
- Schema version 4. Verified: 102 unit tests including the migration from version 3, API checks on the dev database, and live lookups that flagged two laureates and not a non-laureate. `app.js` parses, but the form was not driven in a browser because Safari's remote automation is off.

### 2026-11-09: Country meaning and push permission

- The user confirmed "country" stays the author's country of citizenship.
- Added `permissions.ask` rules for `git push`, including the `git -C` and `rtk` forms. Verified: the settings file parses with the hooks intact and all 79 unit tests pass. A real prompt has not been triggered, because nothing was pushed.
- Added the `audit` skill and a `CLAUDE.md` rule to run it before every push. It scans tracked files and outgoing commits, then reviews the changes for what a scan can't recognize.
- Added `.githooks/pre-push`, which runs the new `check_private.py --outgoing` scan on every commit being pushed. Verified: 88 unit tests pass, and in a throwaway clone the hook script, fed the input git gives it, allowed a clean commit and a branch delete and blocked an email that was added and then removed. No real `git push` has triggered it yet.
- Committed and pushed to `develop` at the user's request, along with the session hook fix from 2026-11-08. The `audit` skill passed before the push.

### 2026-11-08: Re-reads and richer book details

- Removed the current page field. Added readings (dates, place, format; any number per book), fiction or non-fiction, gift or recommendation, the most relevant phrase, and ratings with one decimal.
- Added a free-text "who or where it came from" for each book, and merged Paperback and Hardcover into Paper.
- Added dashboard breakdowns for type, origin, source, place and format, a "Times read" measure and summary tile, and a type filter.
- Schema version 3, with chained migrations in `init_db` and an automatic backup before they run.
- Verified: 77 unit tests including both migrations, a trial upgrade from version 1 to 3 on a copy of the real library (book, dates and charts kept), and automated browser checks of the new form and charts on throwaway data. The real library itself has not been upgraded yet.
- Committed and pushed to `develop` at the user's request, together with the push rule in `CLAUDE.md`.
- Fixed the session hooks failing after the folder rename: they used the session's project path, which still pointed at the old name. They now find the project themselves. Not committed yet.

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
