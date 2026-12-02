# Project diary

Updated with the `diary` skill (`/diary`). New sessions load "Pick up here" and "Pending" automatically.

## Pick up here

_Last updated: 2026-12-02, branch `develop`._

- **Next step:** ask the user how the new look and the searches feel. They already use it on the real library (production server, port 8000). Release to `main` only when asked.
- Committed on `develop`, not pushed: the reading-room style, Settings and catalogs (schema 11), and stricter key protection in the privacy check. All 233 tests pass. `main` matches GitHub at `6f45362`.
- The real library is now at schema 11 (backups up to `data/books.db.v10.bak`). `data/dev.db` is still at schema 6 and upgrades on its next `--dev` start. Nothing backs the library up before a bulk delete. Restart any server after a Python change.
- The user saved their Google Books key in the real library on 2026-12-02 (search language Spanish, Spain's agency on). One test search with it returned 10 results with pages, so the key works. It is stored as plain text in `data/books.db` (ignored by git). Never print it.
- Spain's ISBN agency is read from its public web pages (no API), with a session cookie. If searches from it stop finding anything, its page layout probably changed: see `parse_spain_results` in `catalog.py`.
- **The GitHub repo is public.** Never push without explicit approval for that specific push, and run the `audit` skill first. No Claude attribution in commits or pull requests.
- Charts must be checked in a browser: headless Google Chrome (`--screenshot`, with `--blink-settings=preferredColorScheme=0` for dark) against a throwaway server and database. To script clicks, serve a test page from the same origin through a small proxy in the scratchpad. Run the dataviz validator with `python3`.

## Pending

**Open questions**

- [ ] What should the comparison charts look like instead? The user dislikes the current ones, but hasn't said why yet.
- [ ] Does the reading-room look work for the user? It follows Drawer A of the "Reading Room Chart Styles" demo, but the demo's stacked-slab and shelf-of-spines charts were not added as new chart types. Existing charts were restyled instead. Offer them if the user wants more.

**Product ideas**

- [ ] Check whether the Spanish edition Open Library missed (2026-11-16, "a veterinary manual") is now found through Spain's ISBN agency.
- [ ] Reading pace, and a yearly reading goal.
- [ ] Support more than one genre and author per book. Today each book has one of each.
- [ ] Use from a phone. It only runs on the user's Mac for now.
- [ ] Merges made with GitHub's web button take the GitHub profile name as author, which matches `.private-patterns`. Release by merging locally (`git merge --no-ff develop` on `main`), as on 2026-12-01.

## Decisions

- Saved API keys can never be committed: `scripts/check_private.py` reads the keys in `data/*.db` `settings` and blocks their exact value in any file, binary ones included, and the allow marker doesn't apply to them. It also blocks any SQLite file by its content and `*.bak` backups by name. Asked by the user on 2026-12-02. The rule is written in `CLAUDE.md` under Privacy.

- Catalogs: Open Library always, Spain's ISBN agency (switchable, asked only for Spanish or any search language), and Google Books only with the reader's own key, pasted in Settings. The user chose this so each reader brings their own key and none lives in the code. The key is stored in the database's `settings` table and only its last 4 characters are ever sent to the page.
- The search language narrows what is asked: Open Library prefers editions in it, Google Books is restricted to it, and Spanish puts the Spanish agency first. Editions from one catalog are never merged, so each edition shows with its year and publisher.
- The dashboard look is the hand-made reading room (Drawer A), chosen by the user, with no chart library: index cards for totals, spines on a wooden shelf, warm colors, serif type. It uses fonts already on the Mac (Baskerville, Courier), not web fonts, so nothing loads from outside. Light and dark both exist, and Settings offers Same as this computer, Dark or Light, saved in the browser.
- The map stays "more books, richer color", as the user chose, now in amber instead of blue. Compared series stay blue and orange. All palettes passed the dataviz validator in both modes.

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
- The author's country chart is always a world map, at the user's request, with a Country/Continent switch that saves the chart's level. Map outlines come from one static file built from public-domain Natural Earth data, which the user approved. There is no map library.
- Continents are computed in SQL through a `continent()` function registered in `store.connect`, so averages like rating are per book, not per country. Spellings of one country, like Spain and España, share a shape on the map.
- Charts have a type, saved in `widgets.kind` with `widgets.options` as JSON: a breakdown, two years compared on any breakdown, or two values of one breakdown compared on every measure. These are the user's choices. In a two-value comparison each measure has its own scale, as small multiples, because the measures differ in unit.
- Compared series are blue and orange, drawn as outlined bars with a faint tint and values written in the series color, as the user asked. Text uses darker shades: at least 5.2:1 in light mode and 6.3:1 in dark. The dashboard opens filtered to the current year.
- Tests, docs and the diary use neutral stand-ins such as "Saga A", "Author B" or "Example title", never the user's real books. Even public titles reveal what's on their shelf. The audit compares commits against the library's titles, authors, sagas and ISBNs, which is how this was caught on 2026-11-17.
- `needs_review` marks books imported from the Kobo. It is cleared only by saving the edit form, so a quick status change in the list keeps it. Bulk status changes keep it too.
- Bulk actions are one request and all or nothing. If any selected book would break a date rule, nothing is saved and the books are listed with the reason. Marking as Pending keeps every date, like the single-book status menu, because dates record past readings. Marking as Read takes one optional finish date. Without one only the status changes, as with the Kobo sync. Select all and the selection only ever cover the books in the current view, so an action can't reach a hidden book.
- The repo is public, at the user's request (2026-12-01). The GitHub profile name in merge commits `696fcff` and `14cbe9d` (PR #1 and #2) was kept, because it is already on the public profile. Don't rewrite that history without asking.
- `author_nobel` is unknown (NULL) until the author is looked up, which is different from 0 (no prize). Any Nobel counts, not only Literature, and the user can correct the checkbox.

## Log

### 2026-12-02: Google Books key in use, and key protection

- The user pasted their own key in Settings on the production server. Checked without showing it: stored in `data/books.db` `settings`, and one Google Books search with it returned 10 results with page counts.
- Told the user the key is plain text in that file, so restricting it to the Books API in Google Cloud is worth doing, and how to see each result's source in the book dialog.
- A code comment in `catalog.py` now uses a stand-in title instead of a real one.
- At the user's request, the privacy check now protects saved keys (see Decisions). Verified: 7 new tests with a made-up key, and the user's real key, checked in memory without printing it, is blocked even on a line with the allow marker.
- Committed to `develop` at the user's request: the catalogs, Settings and new look as one commit, the key protection as another. Not pushed.

### 2026-12-01: Reading-room look, Settings and more catalogs

- The user tried bulk selection (Change status and Delete) and it works.
- New look, from the user's pick of Drawer A: warm paper and wood colors, serif headings, Courier labels, totals as ruled index cards, columns as book spines on a shelf, ranked bars against a bookend, amber map. Light and dark both validated (series, map steps and comparison colors pass the validator; text contrast checked).
- Settings page: theme, search language, Spain's ISBN agency on or off, and a Google Books key with a "How do I get a key?" popover with the steps. `GET`/`PUT /api/settings`, `store.get_settings`, `update_settings`, `catalog_settings`. Schema 11.
- Search asks every catalog in use at once and shows each result's source and publisher. A catalog that fails adds a note, and the search only fails when all do. Picking an agency edition fetches its page count and language from its own page (`/api/lookup/spain`).
- The agency lists matches A to Z, so results are re-ranked by how many searched words they contain. Titles it files as "Ventana, la" get the article back in front ("La ventana").
- Verified: 226 tests (22 new in `tests/test_catalogs.py`, with made-up pages and books), real searches against the agency and Open Library, and headless Chrome: dashboard and Settings screenshots in light and dark, plus a scripted search in the book dialog that filled title, author, year, pages and language. Not committed.

### 2026-12-01: Privacy check and public repo

- The user added their personal values to `.private-patterns` themselves.
- Scanned every tracked file, the uncommitted changes, all 13 commits (contents, messages, authors), the 2 pull requests and the issues with `scripts/check_private.py` rules. Library titles were compared against every file in history: no matches. No keys, tokens or binaries anywhere.
- One finding: GitHub's web merges `696fcff` and `14cbe9d` use the profile name as author, matching `.private-patterns`. The user chose to keep them, and the repo was made public with `gh repo edit --visibility public`.
- The user deleted `.private-patterns.example`, so `scripts/setup.sh` now writes the template itself. Tested in an empty copy.
- Released: `develop` (`4699a30`) and `main` (`6f45362`) pushed after the audit passed, with the user's approval for each.

### 2026-11-28: Select several books at once

- Each book in the library has a checkbox. Select all takes only the books in the current tab and filter. Once something is checked, a bar shows "N selected" with Change status, Delete and Clear selection.
- Change status offers Pending, Read and Reading. Abandoned was left out because the request named only those three. Read asks once for an optional finish date: it finishes each book's unfinished reading, or adds a reading to books with none. Reading starts a reading today on books without an unfinished one. Books already in that status are skipped and counted. When date rules fail, the dialog lists the titles and reasons and offers "Leave these out and apply to the rest".
- Delete asks first, with the count and up to three titles, and deletes all or none in one transaction.
- `POST /api/books/batch/status` and `/api/books/batch/delete`, through `store.set_status_of_books`, `store.delete_books` and `store.BatchError`. Ids are queried in chunks of 500, with at most 5000 per request.
- Verified: 17 tests in `tests/test_batch.py`, some through a real server, and a scripted run in headless Chrome against a throwaway database of invented books, plus screenshots. The user hasn't tried it yet, on `--dev` or the real library. Not committed yet.

### 2026-11-22: Reading calendar

- New chart type, Reading calendar, from the user's sketch. Months run along the bottom and days of the month (1 to 31) up the side. Each reading is a bar from its start day to its finish day, continuing at the top of the next month, and overlapping readings sit side by side. It's chosen in a chart's Edit panel.
- It has its own Year dropdown, which starts on the current year each time and isn't saved. The dashboard's year and status filters don't apply to it, but type, genre and country do. A book still being read runs to today in a lighter blue. Readings without a start date can't be drawn and are counted in a note. `/api/calendar`, `store.reading_calendar`.
- Hovering any piece highlights the whole reading and shows the title, dates and number of days. Table view lists the readings.
- Verified: unit tests, and in headless Chrome with made-up readings: bars, hover, the year switch, the table and the note, plus light and dark screenshots checked by eye. Not committed yet.

### 2026-11-22: Whole saga numbers

- At the user's request, a book's number in its saga is a whole number from 0 to 1000, with 0 for a prequel. The form, the server and the Wikidata lists all follow this. Schema 10 rounds existing decimals down (0.5 becomes 0, so a prequel still comes first) and clears the saved saga lists, so they are fetched again under the same rule.
- Verified: unit tests including the upgrade, and a rehearsal on an in-memory copy of the real library: every book kept, no decimals left, every book still valid. Not committed yet.

### 2026-11-17: Fewer languages

- At the user's request, the language list is Spanish, Portuguese and English. The real library only used Spanish and English, so no book was affected.
- The library's filter box now ignores accents as well as capitals, and also matches saga names. The online catalog already did both: a title typed without accents finds the accented one. Its timeout went from 10 to 20 seconds, because Open Library is sometimes slow. Checked in headless Chrome.
- At the user's request, every dropdown lists its choices alphabetically, ignoring accents and capitals: status, language, genre within each group, origin, format, the library's sort, dashboard filters, and the chart editor. Kept as before: "Not set", "All…" and "Any year" at the top, years newest first, new books starting as Pending, and the library sorted by Recently added. Checked in headless Chrome. The tabs above the library are buttons, not a dropdown, so they keep the reading order.

### 2026-11-16: Review form fixes, and Spanish catalog coverage

- Ticking None for "Who or where it came from" now also sets "How it came to me" to None when that was Not set, so both stop being highlighted. A Gift or Recommendation already chosen is kept. "Most relevant phrase" and "Notes" are optional and no longer highlighted when empty. Checked in headless Chrome.
- Coverage of Spanish books: a Spanish ISBN (the user's "a veterinary manual") is in neither Open Library's search nor its ISBN lookup, nor in a web search. Google Books without a key returned "too many requests", and the National Library's open data endpoint returned 403. Offered: Google Books with a free key, or reading Spain's ISBN agency database (official, but no API). Waiting for the user to choose.

### 2026-11-13: Form warnings, sagas, and France on the map

- The book form warns, without blocking, when the title is already in the library (ignoring accents and capitals) and when a book is marked Read with no finish date.
- Sagas: books have `saga` and `saga_number` (schema 8), a Saga breakdown on the dashboard, and a new Sagas page. Each saga shows its books in order, how many are read, and the next to read, from the user's own books only. The form has Saga and Number fields and a Detect saga button. Detection also runs by itself after picking a catalog result, but never replaces a saga already typed.
- Detection uses Wikidata (`catalog.saga_of`): the book's "part of the series" and its number. A series found by its own name, like Saga A, gives the saga without a number. Films and games with the same title are skipped. Checked by hand: Saga A found as a saga. For the first book of a well-known saga, the right saga and number 1 were picked from the real data, but the final name request was rate-limited after many test requests that day.
- Fixed: Wikidata sometimes answers a throttled request with an error inside a normal reply. That used to read as "nothing found", for sagas and for author country and Nobel. It now counts as the catalog being unreachable.
- France's outline included French Guiana, so France also lit up in South America. The map build now leaves overseas parts off France, and `static/world.json` was rebuilt.
- Verified: unit tests, and in headless Chrome the two warnings, Detect saga with a stand-in for Wikidata, and the Sagas page in light and dark mode. Not committed yet.
- At the user's request, the Sagas page shows each saga's full book list from Wikidata, so missing books appear in order as "Not yet yours" with an Add button that adds them as Pending. The list comes from a SPARQL query on query.wikidata.org, covering books that say they are part of the series and parts the series lists. Spanish titles are used when Wikidata has them. Your books are matched by number or title.
- Lists are saved in a `saga_catalog` table (schema 9) for 30 days, with a Refresh link. They are fetched one saga at a time with a pause, because Wikidata rate-limits. When it can't be reached, a saved list is used.
- Verified: unit tests, a Chrome check with a stand-in for Wikidata (rows, Add, and no new lookups when reopening), and one real fetch for a well-known saga, which returned 10 books in order with Spanish titles. Saga A: Wikidata has the saga but doesn't list its books, so its card says so and shows only the user's books.
- At the user's request, the catalog search in the book form is always shown, also for saved books, pre-filled with the title. It only searches by itself for books still to review. Picking a result on a saved book still keeps its title. Checked in headless Chrome.

### 2026-11-11: Rules for book dates

- At the user's request: reading dates can't be in the future or before 1900, the publication year can't be in the future (it used to allow next year), and a reading can't start or finish before the publication year. A finish before its start was already refused.
- The server enforces these in `store.py`. The form's date pickers and publication year carry the same limits, so the browser stops them first.
- Both libraries were checked first and had nothing breaking these rules.
- Verified: 157 unit tests, and in headless Chrome a future finish date is blocked by the form and a reading before publication shows the server's message. Nothing was saved in either case. Not committed yet.

### 2026-11-10: Map zoom, current-year default and comparison charts

- Map: zoom in and out buttons, Reset, and dragging to move around once zoomed, up to 8×. Each chart remembers its view while the page is open.
- The dashboard's year filter starts on the current year, which is always offered even with no books finished in it yet.
- New chart types, chosen in the chart's Edit panel: Compare two years, for any breakdown, plus a new "Month of the year" breakdown so years line up by month. Compare two values, for breakdowns like genre, type or country, across every measure. New `/api/compare/years` and `/api/compare/values`. Schema version 7.
- Verified: 147 unit tests, and in headless Chrome: zoom, drag, Reset and the button limits, the year default and Any year, both comparison charts, changing a chart's type from the editor, and light and dark screenshots checked by eye.
- The user saw the comparison charts and doesn't like them yet, and will rework them next session. They asked for everything to be committed, merged to `main` and pushed anyway.

### 2026-11-10: World map of books by country

- Added `static/world.json` (175 countries, Equal Earth projection, about 133 KB), its build script, and `places.py`. Small countries without an outline at this scale still get a continent, and are listed under the map.
- The country chart draws as a map with five blue steps. Light and dark steps passed the palette validator in ordinal mode, after the light end moved to a darker step. Countries without books are gray, and names the map can't place are listed below it.
- Fixed a class clash: empty date fields and the map's No data swatch both used `empty`, which the library's empty state also styles. They are now `unset` and `no-data`.
- Verified: 133 unit tests, and headless Chrome screenshots in light and dark mode with made-up data, checked by eye, with no script errors.
- At the user's request, more books always means a more saturated blue, in dark mode too. The dark steps were changed and passed the validator. Hover tips, screen-reader labels and the table show each area's share of the total for counts and sums, but not for averages. The total is all books with a country, including ones off the map. Checked in headless Chrome.

### 2026-11-09: Kobo sync and To review mark

- Added a Sync Kobo button with a preview of new books and status changes, matching titles without regard to accents, capitals or spacing.
- Imported books get a To review badge and tab. Schema version 6.
- The user tested a fresh import in `--dev`, then it was committed, merged to `main` (`41f7771`) and pushed, after the `audit` skill passed.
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
