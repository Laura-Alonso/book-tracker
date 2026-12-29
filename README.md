# Book Tracker

A personal book tracker that runs on your own computer, in English or Spanish. It needs only Python 3.9 or later, with nothing else to install.

- **Library:** what you've read, are reading and want to read, with your ratings, notes, dates, places and formats. Sort it, filter it, or change several books at once.
- **Dashboard:** your reading day by day, and charts by genre, language, length, decade and country.
- **Sagas and challenges:** what you're missing from each saga, and an album to fill with a book by every Nobel laureate in Literature.
- **Kobo:** bring in titles and reading status over USB, on a Mac. It never writes to the device.
- **What to read (optional):** book suggestions from Claude. See below.

## Run it

```
git clone https://github.com/Laura-Alonso/book-tracker.git
cd book-tracker
python3 server.py
```

Then open http://localhost:8000. Use `--port 9000` if that port is taken. Press Ctrl+C in the terminal to stop it. After an update, stop it, start it again and reload the page.

Only your own computer can open the app. It has no accounts and isn't meant to be put on the internet.

## Your data

Everything you enter is in one file, `data/books.db`. To back up your library, stop the app and copy that file. When an update changes how the data is stored, the app first saves a copy beside it, like `books.db.v17.bak`.

To try things without touching your library, run `python3 server.py --dev`. It uses a separate file, `data/dev.db`, at http://localhost:8001. It starts empty.

Nothing in `data/` is ever committed.

## Book suggestions (optional)

The What to read page asks Claude for books you may like. It's off by default, and everything else works without it. To use it:

1. Install [Claude Code](https://claude.com/claude-code) and sign in with your own account. Having an account isn't enough by itself: the app talks to Claude through that program. Suggestions count toward your own plan.
2. In the app, open Settings and turn on "Book suggestions from Claude".

Nothing is sent to Claude until you press the button on that page, which says what it gets. For suggestions based on your reading, that includes the titles, ratings and notes of the books you've read.

## Where the book data comes from

- **Open Library:** book details, covers, synopses and links to free copies.
- **Spain's ISBN agency:** editions published in Spain. You can turn it off in Settings.
- **Google Books:** more editions, covers and synopses. Only with your own free key, which you paste in Settings.
- **Wikidata:** the author's country, Nobel Prizes and the books in a saga.
- **The Nobel Prize's website:** the list of laureates.
- **Natural Earth:** the outlines of the world map, already included.

Searching sends the title, author or ISBN to these services. Check what they return before saving, because it can be wrong. You always choose the type and genre yourself. Wikidata limits how many requests it accepts, so if a lookup fails, try again later or fill it in by hand.

## For developers

Run this once after cloning:

```
scripts/setup.sh
```

It turns on the git hooks and creates `.private-patterns`, where you list personal values to block.

**Tests:**

```
python3 -B -m unittest discover -s tests -t .
```

**Branches:** `main` is production and `develop` is where work happens. Merge `develop` into `main` to release.

**Privacy check:** before every commit and push, `scripts/check_private.py` looks for keys, tokens, email addresses, home-folder paths, phone numbers, Spanish DNI/NIE, IBANs, your values from `.private-patterns`, and files such as databases, `.env` and spreadsheets. It stops the commit or push if it finds any. The same check and the tests run in GitHub Actions, without your personal list.

**Add a breakdown to the dashboard:** add one entry to `DIMENSIONS` in `store.py`. To show it as a chart, add it to `DASHBOARD_LAYOUT` too, with a migration in `init_db` so existing libraries get it. If it needs data the app doesn't store yet, also add a column with a migration, its name in `BOOK_COLUMNS`, and a field in `static/index.html`.

**Project diary:** `docs/DIARY.md` holds progress, decisions and pending work. In Claude Code, `/diary` updates it and new sessions load it automatically.

## License

[MIT](LICENSE): anyone can use, change and share this code, as long as they keep the copyright notice.
