---
name: diary
description: Update the project diary (docs/DIARY.md) with progress, pending work and the "Pick up here" handoff for the next session. Use whenever the user runs /diary, asks to save progress or update the diary, says they're stopping for now (done for today, see you tomorrow, let's continue later), when a meaningful piece of work has just finished, or when a hook reports the diary is out of date.
---

# Diary

`docs/DIARY.md` is how a new session with no memory of this one picks up the work. Write for that reader: someone capable who knows nothing about what just happened.

## Steps

1. Read `docs/DIARY.md`.
2. See what actually changed, rather than relying on memory:
   `git status --short`, `git log --oneline -10`, `git branch --show-current`.
3. Rewrite these sections, keeping their exact headings because a hook reads them:
   - **`## Pick up here`**: replace it completely. Give the date, the branch, the current state, the single best next step, and anything that would trip up someone starting cold. Five to ten lines at most.
   - **`## Pending`**: a checklist. Tick or remove finished items, add new ones, and put open questions for the user first under an `Open questions` label.
   - **`## Decisions`**: add a line only for a choice that future work must respect, with its reason.
4. Add one entry at the top of `## Log`, under `### YYYY-MM-DD: short title`, unless today's entry already covers this work, in which case extend it. Past entries are history, so leave them unchanged.
5. Run the privacy check on the diary:
   `python3 -B scripts/check_private.py --files docs/DIARY.md`
6. Tell the user in one or two lines what you recorded.

## What to write

Record outcomes and reasons, not a transcript. State what was verified and how, and say so plainly when something is untested or failed, because the next session will trust this file.

The diary is committed to GitHub, so keep out keys, personal details, full home-folder paths and the contents of the user's library. Use paths relative to the project.

Don't commit the diary unless the user asked for a commit.
