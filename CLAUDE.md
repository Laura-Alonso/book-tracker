# Book Tracker

A local web app for tracking books: what's read, reading and pending, with a dashboard the user can configure. Everything in this project is written in English.

## Commands

```
python3 server.py           # production data, http://localhost:8000
python3 server.py --dev     # development data, http://localhost:8001
python3 -B -m unittest discover -s tests -t .
python3 -B scripts/check_private.py --all
scripts/setup.sh            # once per clone, turns on the git hooks
```

## Layout

- `server.py`: HTTP routes, bound to localhost only. It refuses other Host headers and non-JSON writes.
- `store.py`: SQLite schema, validation and dashboard statistics.
- `catalog.py`: Open Library and Wikidata lookups.
- `recommend.py`: book suggestions from Claude, by running the Claude Code program with no tools. `history_line` lists the only fields that may be sent: ask the user before adding one.
- `kobo.py`: reads titles and status from a Kobo over USB. It must never write to the device.
- `places.py` and `static/world.json`: country names, continents and map outlines. Rebuild the map file with `python3 -B scripts/build_world_map.py`, which downloads public-domain Natural Earth data.
- `static/`: the interface in plain JavaScript. Page content is set with `textContent`, because book titles come from outside.
- `static/i18n.js`: the interface in English or Spanish. Write every visible sentence in English through `t()`, and stored values like genres through `tv()`, then add the Spanish line to `ES` or `ES_VALUES`.
- `docs/DIARY.md`: progress, pending work and the handoff between sessions.

To add a dashboard breakdown, add one entry to `DIMENSIONS` in `store.py`. Prefer this over chart-specific code. Schema changes need a migration in `init_db` using `PRAGMA user_version`, so the user's existing library survives.

## Working rules

- **Commits:** commit or push only when the user asks.
- **Pushes:** never push without the user's explicit approval for that specific push. Earlier approval doesn't carry over, and a request to commit is not approval to push. Always run the `audit` skill before every push, and don't push unless it passes.
- **Branches:** `main` is production and `develop` is development. Work on `develop` and merge to `main` only when the user asks to release. Use `--dev` for manual testing so the real library in `data/books.db` isn't touched.
- **Dependencies:** stay on the Python standard library and plain JavaScript. Ask before adding anything, and explain why it's worth it.
- **Direction:** the app may be shared with others one day, so avoid assuming a single reader where that's cheap. Don't build logins or hosting until asked.
- **Tests:** add or update tests with behavior changes. They also run before every commit.
- **External APIs:** Wikidata rate-limits quickly, so avoid bursts of lookups when testing.

## Privacy

The user cares about this a lot. Never commit keys, personal details, full home-folder paths, `data/` or exports of the library.

The pre-commit and pre-push hooks enforce this, and a block means something needs fixing. Don't use `--no-verify`, and don't add a `private-check: allow` marker or loosen `scripts/check_private.py` without asking the user first. Never print or copy the contents of `.private-patterns` into tracked files.

API keys a reader enters, like the Google Books key, are kept only in the `settings` table of their local database. Never put a real key in code, tests, docs, config or `.env` files, commit messages or pull requests, and never print one, even partly. Tests use obvious fakes that don't look like real keys. The privacy check reads the keys saved in `data/*.db` and blocks their exact value anywhere, with no allow marker. It also blocks any database file and backups such as `*.bak`.

## Diary

Use the `diary` skill to update `docs/DIARY.md` after meaningful work and when the user is stopping. A hook loads "Pick up here" at the start of each session, so keep it accurate.
