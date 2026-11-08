# Book Tracker

A personal book tracker that runs on your own computer. It needs only Python 3.9+, with nothing to install.

## Run it

```
python3 server.py
```

Then open http://localhost:8000. Use `--port 9000` if that port is taken.

Your books are stored in `data/books.db`, which is never committed. Back up that one file to back up your library.

To try changes without touching your library, run `python3 server.py --dev`. It uses `data/dev.db` at http://localhost:8001.

## After cloning

```
scripts/setup.sh
```

This turns on the git hooks and creates `.private-patterns`, where you list personal values to block.

## Branches

`main` is production and `develop` is where work happens. Merge `develop` into `main` to release.

## Privacy check

Before every commit, `scripts/check_private.py` scans staged files, the commit message and the author identity. It refuses keys, tokens, email addresses, home-folder paths, phone numbers, Spanish DNI/NIE, IBANs, your values from `.private-patterns`, and files such as databases, `.env` and spreadsheets. The same scan runs in GitHub Actions on every push, without your personal list.

## Tests

```
python3 -B -m unittest discover -s tests -t .
```

## Project diary

`docs/DIARY.md` holds progress, pending work and a "Pick up here" handoff. In Claude Code, `/diary` updates it and new sessions load it automatically.

## Add a new dashboard breakdown

Add one entry to `DIMENSIONS` in `store.py`. It appears in every chart's "Group by" menu automatically. If it needs data the app doesn't store yet, also add a column to the `books` table, `BOOK_COLUMNS` and the form in `static/index.html`.

## Where the book data comes from

- Open Library: title, author, pages, publication year, cover, and subjects (used to guess a genre).
- Wikidata: the author's country of citizenship.

Both are best guesses, so check them when you add a book. Wikidata limits how many requests it accepts, so if a country lookup fails you can type it in or try again later.
