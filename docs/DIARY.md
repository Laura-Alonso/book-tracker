# Project diary

Updated with the `diary` skill (`/diary`). New sessions load "Pick up here" and "Pending" automatically.

## Pick up here

_Last updated: 2026-11-08, branch `develop`._

- The first version of the app works: library, add a book through catalog search, and a configurable dashboard. Run it with `python3 server.py`, or `python3 server.py --dev` to experiment on a separate database.
- The project is in a private GitHub repo. `main` is production and `develop` is where work happens.
- Commits are checked automatically for keys and personal information by `.githooks/`, which needs `scripts/setup.sh` once per clone.
- **Next step:** ask the user to add real books, then ask which charts or breakdowns are missing.
- Answer the open question under Pending before building anything that depends on country.
- Wikidata rate-limits quickly. Avoid bursts of author lookups when testing.

## Pending

**Open questions**

- [ ] What should "country" mean? It is currently the author's country of citizenship, the only version that can be filled in automatically. The alternative is where the book is set or first published, entered by hand.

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
- Claude commits and pushes only when asked.
- The project might be shared one day, so avoid assuming a single reader where that's cheap. No logins or hosting yet.

## Log

### 2026-11-08: Project setup and GitHub

- Added this diary, the `diary` skill, session hooks and `CLAUDE.md`.
- Added the privacy check on commits and commit messages, plus the same check in GitHub Actions on push.
- Added `--dev` mode and the `main`/`develop` split, created the private repo, and renamed the local folder to `book-tracker`.
- Verified: unit tests pass, and a commit containing a fake key was refused in a throwaway copy of the repo.

### 2026-11-08: First version of the app

- Built the library, add-book search (Open Library for book data, Wikidata for the author's country) and the configurable dashboard.
- Verified with unit tests and automated browser checks on sample data, including live catalog lookups.
- Known limits: genre and country are best guesses, one genre and first author only, and Wikidata lookups can be rate-limited, in which case the user types the country in.
