---
name: audit
description: Make sure no keys or personal information leave this machine. Run it before every git push, with no exceptions, including when the user asks to push, release or merge to main and push. Also use it when the user runs /audit, or before putting project content anywhere others can read it, such as a pull request, issue, gist or published page.
---

# Audit

The user cares about this a lot. A push is hard to undo: once something reaches GitHub it may be copied or cached, even if it is deleted later. This check comes before the push and doesn't replace the user's approval for it.

`.githooks/pre-push` runs the automatic scan in step 4 on every push. The audit adds the rest, above all the read-through in step 5, so the hook doesn't make it optional.

## Never share

- Keys, tokens, passwords or anything else that grants access.
- Personal details: full name beyond the public git identity, email, address, phone, ID numbers, bank details, full home-folder paths.
- `data/`, the library's contents, or exports of it.
- The contents of `.private-patterns`. Never print it, quote it or copy it anywhere.

This applies to files, commit messages, pull requests, issues and published pages, as well as anything sent to an outside service.

## Steps

Run these from the project root. A push sends history as well as the latest files, so a secret that was added and later removed still counts.

1. Name the branch being pushed and count the commits that aren't on GitHub yet:

   ```
   branch=$(git branch --show-current)
   git rev-list --count "$branch" --not --remotes
   ```

   If the push is for another branch, such as `main` during a release, set `branch` to that name instead.

2. Confirm `.private-patterns` exists. If it's missing, stop and ask the user to run `scripts/setup.sh`, because the scan can't look for their own values without it. Check that it exists without opening it.

3. Scan every tracked file:

   ```
   python3 -B scripts/check_private.py --all
   ```

4. Scan the outgoing commits: every file they touch, their messages and their author details:

   ```
   python3 -B scripts/check_private.py --outgoing "$branch"
   ```

5. Read through the outgoing changes and commit messages yourself. The scan only recognizes known formats, so look for what it can't: people's names, places tied to the user, real book titles or notes from the library in tests, docs or the diary, and screenshots or other binary files.

6. Report the result to the user: which branch, how many commits, and pass or blocked.

## If it passes

Tell the user it passed and ask for approval of this specific push. A pass isn't approval.

## If anything is found

Don't push. Tell the user the file, the line and the kind of problem, but never the value itself. Don't print the line to look at it, because that copies the value into the terminal.

- If it's in a file that hasn't been pushed yet, fix the file. If it's in an outgoing commit, removing it means rewriting that commit, so ask the user first.
- If a key has already reached GitHub, tell the user straight away that it must be revoked and replaced, because removing it from the repo doesn't make it safe again.
- Don't use `--no-verify`, don't add a `private-check: allow` marker and don't loosen `scripts/check_private.py` without asking the user first.
