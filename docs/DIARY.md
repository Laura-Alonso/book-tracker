# Project diary

Updated with the `diary` skill (`/diary`). New sessions load "Pick up here" and "Pending" automatically.

## Pick up here

_Last updated: 2026-12-29, branch `develop`._

- **Next step:** ask the user whether searching for books works again. On 2026-12-29 it didn't, maybe because of their slow connection, and they asked to be asked again. Then ask how the new look, the library filters and the first real suggestions feel, and whether to release to `main`.
- Committed on `develop` on 2026-12-29 and pushed (`44c961b`): the visual review, book suggestions (off by default, turned on in Settings), the synopsis in its own field, library sorting and filters, compact cards, and warnings before losing or overwriting changes. All 307 tests pass.
- `main` is `e79623c`, released on 2026-12-03. It has none of the above.
- The real library is at schema 18. After a change to a Python file, the user must stop the server (Ctrl+C), start it again and reload the page.
- **The GitHub repo is public.** Never push without explicit approval for that specific push, and run the `audit` skill first. No Claude attribution in commits or pull requests. Check stand-in titles in tests and docs against the library first.
- Check the interface in headless Google Chrome against a throwaway server and database, with `--force-prefers-reduced-motion`. For charts, use made-up data shaped like the real library (167 books, 1856 to 2026) and run the dataviz validator with `python3`.

## Pending

**Open questions**

- [ ] Does searching for books work again? It failed for the user on 2026-12-29, perhaps because of a slow connection. Not investigated yet. The user asked to be asked again next time.
- [ ] Does the compact card look feel right, and are the charts clear now? The user said the filter panel is perfect.
- [ ] Are the suggestions good with the real library, and is the mix of 3 safe and 3 to explore right?
- [ ] eBiblio was taken out because it can't be linked to one book. Bring it back once the user has looked into library cards?
- [ ] How does the 2026-12-03 release feel in daily use: dashboard, Spanish interface, book pages, Nobel album?
- [ ] What should the comparison charts look like instead? The user dislikes the current ones, but hasn't said why yet.
- [ ] Does the reading-room look work for the user? It follows Drawer A of the "Reading Room Chart Styles" demo, but the demo's stacked-slab and shelf-of-spines charts were not added as new chart types. Existing charts were restyled instead. Offer them if the user wants more.

**Product ideas**

- [ ] Check whether the Spanish edition Open Library missed (2026-11-16, "a veterinary manual") is now found through Spain's ISBN agency.
- [ ] Reading pace, and a yearly reading goal.
- [ ] Support more than one genre and author per book. Today each book has one of each.
- [ ] Use from a phone. It only runs on the user's Mac for now.
- [ ] Merges made with GitHub's web button take the GitHub profile name as author, which matches `.private-patterns`. Release by merging locally (`git merge --no-ff develop` on `main`), as on 2026-12-01.

## Decisions

- Suggestions come from Claude through the Claude Code program on the reader's computer, using their own plan, chosen by the user because they expect 5 or 6 uses a month. No API key: `ask_claude` removes `ANTHROPIC_API_KEY` so nothing is billed apart. It runs with no tools, in an empty folder, with no saved session, and only when the button is pressed.
- What is sent, agreed with the user on 2026-12-28: title, author, genre, language, rating, finish date and notes of read books, only title and author of the rest, dismissed suggestions, and the taste text once corrected. Never phrases, places, or who gave a book. A missing rating means the user forgot, so it counts as neither good nor bad.
- Every suggestion is checked against the catalogs, because Claude can make books up. Not found means dropped. If the catalogs can't be reached it is shown as Not checked. Anything already in the library is left out. "I'm interested" adds it as Pending with type and genre empty, because the user always chooses them.
- "Where to get it" shows Amazon and Casa del Libro, as the user asked, opened on a search for that title and author, and a free copy only when Open Library knows one of that very book (Open Library, Project Gutenberg, Standard Ebooks), at the user's request. Answers are kept 30 days in `reference_lists`. Only legal sources.
- Suggestions have four modes: reading history, like one book, trends and surprise. Prize winners was removed at the user's request (2026-12-29). Only the first sends the library and only the second sends one book. The others send none, and only trends can search the web, so the reader's books can never end up in a search. Known books are taken out locally. Genres and lengths allow several. No language choice, because the user picks the edition when buying.
- Look of every page, settled with the user on 2026-12-29 after a flat, straight-cornered version felt too square and too big: like Data Studio, white cards on a tinted page, a touch of rounding (`--radius` 8px, controls 6px), a soft shadow and compact sizes. Drawn books and covers stay square. Every dashboard row fills the full width and its cards end on the same line, so a new chart must not leave a gap (`AREAS` in `static/app.js`). The rules are at the end of `static/style.css`.
- What to read is off by default and turned on in Settings (`suggestions` in the `settings` table), at the user's request (2026-12-29): even people with Claude may not want it. While off, the page is hidden and the server refuses to ask Claude. Each reader uses their own Claude Code and plan. The README explains it.
- The synopsis from the catalogs has its own field (`books.synopsis`, schema 18) and never touches the notes, at the user's request (2026-12-29). Notes are the reader's own. The recommender doesn't send the synopsis.
- Marking a book as read never fills in a finish date, at the user's request (2026-12-29), because the date of adding it was being taken for the date of reading it. Every reading of a Read book counts as finished even without dates, so its format, place and reading count in the charts, but it belongs to no year.
- Library filters and sorting follow clothing shops, as the user asked: one row with search, Sort by and a Filter button. Sort by picks one field (author, date, length, publication year, rating, title) and an arrow beside it switches ascending and descending, like BigQuery's columns, as the user asked. Filter opens a side panel with counts and "See N books". Filters in use show as removable tags. Books without the value sorted by always go last. Genres and lengths in What to read are dropdowns with checkboxes, because the user found loose buttons untidy.
- The user didn't want the card for rating unrated books, so it was removed.
- In the library, "recent" means when a book was last started, or added if it's pending, as the user defined it. Without a start date the finish date is used, and books with no dates go last. The date range uses the same date.
- The interface is in English or Spanish, chosen with the EN/ES button or in Settings and saved in the browser. Code, data and server stay in English: `static/i18n.js` translates sentences (`t()`) and stored values (`tv()`), with the user's genre names (Costumbrismo, Intriga, Divulgación, Historia, Cuentos). Country names stay as Wikidata gives them, in English.
- Dashboard as the user asked on 2026-12-02, fixed (schema 13 sets it, `DASHBOARD_LAYOUT`): charts can't be added, moved, edited or removed; each card only offers its table view. Filters and totals are two rows of equal cells under the title. Layout on twelve columns: the daily tracker in a tall column on the left (hidden with Any year, the rest closes up); genres as a line each with a block per book, so the names read straight; language and format donuts; length piles in 100-page steps; decades as columns of squares, one per book; years as a grid with a row per century and a column per year, darker with more books (future years not drawn); people who gave or recommended books; the world map. The tracker is squared paper with warm tones from the page's palette taking turns per reading, a bold outline around each reading and fine lines between its days. Books are drawn square-cornered and flat: no circles or rounded slabs. Readings only show with Any year. New totals: Nobel authors (distinct) and average days to read a book (start and finish both counted).
- Charts that draw each book color it by format, always with a legend: Paper brick `#a8452f`, Ebook ink blue `#2d679c`, Audiobook green `#1f8a62`, the same in light and dark at the user's request (2026-12-03), and the same three for languages. On the dark surface they're under 3:1, so every chart keeps its legend and table view. The user asked for a red and blue that suit the page. They pass the validator only with secondary encoding (CVD 6–8). An olive green was tried and failed against the brick.
- Challenges page (`#challenges`). First challenge: a book by every Nobel laureate in Literature, as a sticker album, one slot per laureate in year order with year and name; a read book by that author sticks its cover (or a drawn cover with the title), a pending or reading one is marked in the slot. The list comes from the Nobel Prize's own API (api.nobelprize.org, no key), kept 30 days in `reference_lists` (schema 15). Authors match by name ignoring accents and middle names.

- Every `<select>` becomes a searchable dropdown (`enhanceSelect` in `static/app.js`), at the user's request. The real select stays hidden as the source of truth, so forms, `select.value = …` and change events work as before, and selects added later are enhanced automatically. Write new dropdowns as plain `<select>`.
- Nothing native from the browser, at the user's request (2026-12-02): no `confirm()`, `alert()` or `prompt()` (use `askConfirm()`), no validation bubbles (forms are `novalidate`, `validateForm()` writes messages under fields), no `title` tooltips (use `data-tip`), no `<datalist>` (use `data-suggest`), no native date picker (`type="date"` inputs get the page's own calendar), and checkboxes and radios are drawn by CSS.
- Each book has its own page at `#book/<id>`, laid out as one card that fits on a laptop screen without scrolling, as the user asked: status, Edit and Delete at the top right, the book and its details on the left, readings and notes in a side column. Clicking a book in the library or on the Sagas page opens it.
- The dashboard is the home page, and Settings is a sheet opened from the gear in the top bar, not a page. UI text uses the system sans; serif is only for titles and figures.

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

### 2026-12-29: License

- Added the MIT license at the user's request, under their public GitHub name, and a line in the README.

### 2026-12-29: Suggestions are opt-in

- Added the switch in Settings, a note when Claude Code isn't installed, and a README section. The rest of the README was brought up to date, and `scripts/setup.sh`, which couldn't be run as documented, is now executable. The user's own library starts with it off too, and earlier suggestions are kept. Not committed.

### 2026-12-29: Synopsis apart from the notes, and pages that keep up

- New Synopsis box in the edit form and on the book's page. Replacing one asks first. No existing notes were moved: they are all the user's own.
- Returning to the tab brings in changes made elsewhere, unless a dialog or panel is open. Saving a form opened before a change elsewhere asks before overwriting, because saving writes every field and would undo it. Leaving the form with unsaved changes (X, Escape) asks too. Closing or reloading the tab shows the browser's own warning, the only one browsers allow there, so it is the one exception to nothing native.
- Verified: 306 tests, the schema 18 upgrade on a temporary copy of the library, and real-time clicks in headless Chrome. With `--virtual-time-budget`, dialogs don't deliver their close event, so test those in real time. Not committed.

### 2026-12-29: Finish dates that were never real

- At the user's request, cleared the finish date of the readings in the real library that had no start date and finished in 2026. All shared the day of one bulk change. Nothing else changed, and a copy from before is kept in `data/` (`books.db.before-clearing-dates.bak`).
- Marking as read, in the list or the form, now leaves the finish date empty. Rereading a book read without dates starts a new reading and keeps the past one.
- Undated readings of read books now count in the format charts and in Readings. Verified with tests (304 pass), a browser run on made-up data and read-only totals from the real library. Not committed.

### 2026-12-29: Compact cards, smaller charts and a sort arrow

- The user found the charts too big and unclear, and the flat look too square. Charts are about half as tall, genres are lines instead of piles with slanted names, and the map shares its row with the people.
- Sorting is one field plus an arrow. "Popularity" was mentioned as an example, but the app has no such data, so rating is the nearest.
- Verified with a made-up library in headless Chrome: six sort fields in both directions, filters, card edges at 1280 px, no sideways scrolling at 800, 1060 and 1280 px, phone and dark. 302 tests pass. Not committed.

### 2026-12-29: Ruled look, shop-style filters and an empty dashboard fixed

- Removed Prize winners from What to read. Its genres and lengths are now dropdowns with checkboxes.
- Library: sorting by date, rating, title or author in both directions, and a filter panel with date, rating, genre, language and format.
- All pages redrawn with shared lines. The dashboard's charts now line up: people and decades take the full width.
- Found while checking: the dashboard sometimes loaded with no charts. The server let only 5 connections wait, and the page opens more at once, so some were refused (65 of 240 in a burst test). `Server` in `server.py` now lets 64 wait (none refused).
- Verified with a made-up library in headless Chrome: every order, every filter, removing filters, the genre picker, card edges and no sideways scrolling from 800 to 1440 px wide, plus phone and dark screenshots. The user's real library was not opened. Not committed.

### 2026-12-29: Kinds of suggestions, and sorting and ranges in the library

- After trying the first version the user asked for several genres and lengths, no language, no rating card, an animated wait, links only to the book itself, Amazon and Casa del Libro, and suggestions unrelated to their reading. Added the five modes above and a clock with turning hands. Schema 17 adds `suggestions.mode`.
- Library: sort by most recent (now the default) or by rating, and ranges of dates and ratings with a button to clear them.
- Real requests with made-up libraries, every mode: six real books each, 17 to 35 seconds, and 65 to 80 when searching the web. They showed three problems, now fixed: Claude sometimes padded a short list with made-up entries (more effort, filler dropped, one more try), surprises repeated the same books (random angles), and a book with a second name in its title got past the check for known books.
- Verified: the whole test suite, and headless Chrome clicks and screenshots. Amazon refuses automated requests, so its search link was not opened. Not committed.

### 2026-12-28: Book suggestions

- New page What to read: an optional "what do you feel like now", genre, length and language; three safe bets and three to explore, each with its reason; an editable taste summary; a card to rate unrated books one by one; and a list of dismissed books to bring any back. Schema 16 adds `suggestions` and `taste`.
- Verified: the whole test suite (new tests in `tests/test_recommend.py`), one real request with a made-up library of classics (23 seconds, six real books), and headless Chrome: every button clicked through with Claude replaced, and screenshots in light, dark and phone width. That request showed catalogs giving a modern edition's year, so Claude's year of first publication now comes first.
- Before this, the earlier uncommitted work was committed as `13fd384`. The recommender itself is not committed.

### 2026-12-07: Code review of the synopsis lookup

- The user ran /code-review on the uncommitted work. It found 9 issues, mostly in the synopsis lookup, and the review agent fixed them in the working tree: stricter title matching (`catalog.same_title`, subtitles allowed, "It" no longer matches "It Ends with Us", titles with no letters match nothing) plus an author check; a refused Google key now comes back as a `note`; tags are stripped before entities are decoded; a stale answer is dropped when the edit dialog has moved to another book (`synopsisToken`); the book page saves into the current copy of the book and never over notes added meanwhile; the Open Library key is only used while the title still matches; tests moved above `__main__` and a `SynopsisOverHttp` test added.
- Verified after the agent: 262 tests pass, the privacy check passes, and both buttons clicked through in headless Chrome with a public classic (the page saves the synopsis; the form adds it under an existing note). Not committed.
- Note: the scratchpad was cleared between sessions, so test helpers (the proxy, made-up databases) may need recreating.

### 2026-12-03: Year list, one set of colors, synopses

- The publication-year chart's hover label lists that year's books one per line, with their authors (up to 8, then "and N more").
- Format and language colors are the light ones in dark mode too, as the user asked. Validator: passes, with a contrast warning on the dark surface covered by legends and tables.
- "Get a synopsis" (my reading of the user's "bring the notes from somewhere", for pending books): in the edit form beside Notes, added under any notes; on a book's page when it has no notes, saved straight in. Google Books first when there's a key, then Open Library, only for a result whose title matches, cleaned of HTML and Markdown and cut at 2000 characters. `catalog.book_synopsis`, `/api/lookup/synopsis`.
- Verified: tests (8 new), a real synopsis for a public classic, nothing for a made-up title, and headless Chrome screenshots. Not committed.

### 2026-12-03: Visual review of every page

- At the user's request, a review of every page with a made-up library shaped like the real one, in desktop and phone width (phone views shot through a 390px iframe, because headless Chrome won't make a window that narrow, and with a longer time budget so the dashboard finishes loading).
- Library rows: title, one line of author, year and pages (with a Nobel medal), then tags for genre, saga and language and the latest reading; rating with a star and the status on the right, below the text on phones. Books without a cover get a drawn one: the initial on a warm tone picked from the title.
- Charts: "N books aren't shown" moved from a note under each chart to a small "N without data" badge beside the title, explained on hover. Room for slanted genre names is computed from the names, so they no longer run into the legend on phones. Even spacing between cards.
- Sagas: authors always on their own line. Stale "Add chart" wording removed.
- Bugs found and fixed: library rows twice as tall because two new classes clashed with existing ones (`book-main` from the book page, `empty` from the empty state, which also styled the album's open slots). Renamed to `row-main`, `no-rating` and `sticker open`. Check for class clashes before naming new ones.
- Verified: tests, every sentence translated, screenshots in light and dark. Not committed.

### 2026-12-02: Warmer red and blue, and the Nobel challenge

- New format colors, validated in both modes; the ebook blue is also the language and Reading color.
- At the user's request, the album was made more compact: 12 stickers to a row at 1300px instead of 8, with a smaller head. Checked in headless Chrome.
- Challenges page with the Nobel sticker album: `catalog.nobel_literature`, `/api/challenges/nobel`, `store.reference_list` and `save_reference_list`, schema 15. Tabs for All, Already read and Missing, a progress bar, and a Refresh link.
- Verified: tests (Nobel parsing with made-up laureates, the saved list going stale), a real fetch (123 laureates, 1901 to 2026, shared prizes as separate slots), every sentence translated, and headless Chrome in light and dark with made-up books by real laureates: read with and without a cover, pending and reading. Not committed.

### 2026-12-02: Dashboard, third round

- At the user's request: decades and years are separate charts again (schema 14 adds `heat` for years); decade labels no longer overlap; tracker tones taken from the page's palette; book units square-cornered and flat.
- Found with a made-up library shaped like the real one (167 books, 1856 to 2026, only counts read from the real library): genre names broke mid-word with 18 genres, so names slant under narrow piles; slanted names had widened their columns and piles overlapped, fixed by taking them out of the column's width; the tracker left an empty column with Any year, now hidden; the Spanish total label is "Días por libro" so it fits.
- Verified: tests, every `t()` sentence has its Spanish line, and headless Chrome screenshots in English and Spanish, light and dark, with a year and with Any year. Not committed.

### 2026-12-02: Dashboard, second round

- At the user's request: tracker redrawn as squared paper (SVG, 21px squares, six soft tones validated by eye in both themes, bold outline per reading, dashed while still reading), smaller totals, filters in the head, no chart editing (editor, Add chart, move and remove gone; Country/Continent on the map is now a view only), language donut without numbers in its legend, format as a donut, decades and years merged into one drill-down chart, and charts sharing rows.
- Schema 13 replaces the charts again with the final layout (also for libraries that reached 12).
- Verified: tests, and headless Chrome in English and Spanish, light and dark: screenshots, the decade drill-down and back, and no edit controls. Not committed.

### 2026-12-02: New dashboard, Spanish and the Nobel mark

- New chart types (`stack`, `shelf`, `dots`, `donut`, `split`, `people`; `calendar` is now the daily tracker of the image the user shared). `/api/groups` and `/api/people`, `store.book_groups` and `store.people`; `summary` adds `nobel_authors` and `avg_days`. "Times read" is now "Readings". Schema 12 replaces the charts with the new layout.
- Language button (EN/ES) in the top bar and in Settings; the whole page and its messages translated. A Nobel winner's book page shows a "Nobel Prize" mark next to the author.
- Verified: 244 tests (11 new in `tests/test_dashboard_layout.py`), palette validator for format and language colors in both modes, a check that every `t()` sentence has its Spanish line, and headless Chrome with made-up books in English and Spanish, light and dark, any year and 2026, with no script errors. Not committed.

### 2026-12-02: Book pages, and nothing native from the browser

- Reworked the page at the user's request, because it felt too spread out: one compact card, actions top right (status, Edit, a delete icon), details in a grid under the title, readings as a small timeline beside them, stars that fill partly (4.5 shows four and a half). Checked at 1280×800 in light and dark: it fits without scrolling.

- Each book has a page (`#book/<id>`): cover, saga, title, author, status, stars, Edit, a status dropdown and Delete (with the in-page confirmation), the quote, details, every reading with its days, and notes. The library and Sagas link to it.
- Replaced the browser's remaining own UI: validation bubbles, tooltips, datalist suggestions and the date picker, plus custom checkboxes and radios. Calendar: month and year arrows, typing a date, Today and Clear, min and max respected, arrow keys between days, Escape closes only the calendar.
- Verified in headless Chrome with made-up books: a scripted run (page contents, Edit, field messages for an empty title and a rating of 7, the calendar refusing an invalid typed date and picking a valid one, suggestions filtering, saving with a toast, delete asking in-page, a data-tip tooltip, the batch dialog asking for a status) with `confirm`, `alert` and `prompt` stubbed and never called. Screenshots of the page and calendar checked by eye. 233 tests pass. Not committed.

### 2026-12-02: Professional redesign

- At the user's request: the dashboard is the home page and "Book Tracker" links to it; dropdowns have a search box (keyboard: arrows, Enter, Escape closes only the list); deleting books, removing a chart or a key asks inside the page; sagas start collapsed, with Expand all; a sun/moon button in the top bar switches the theme; a gear opens Settings as a side sheet.
- Overall polish so it looks like a product: drawn icons (no icon library), page headers, a sticky top bar, filter bar, segmented tabs, a single list for the library, icon actions on chart cards, consistent controls, shadows and dialogs, centered toasts. Chart colors unchanged.
- Verified in headless Chrome against a throwaway database of made-up books: screenshots of every view in light and dark, and a scripted run checking the dropdown filter and keyboard, value sync, Escape inside a dialog, the theme button, the settings sheet, the delete confirmation (cancel keeps the books), saga collapse and the chart editor's dropdowns. 233 tests pass. Not committed.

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
