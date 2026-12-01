#!/bin/sh
# Run once after cloning. Git doesn't turn on repository hooks by itself.
set -e
cd "$(dirname "$0")/.."

git config core.hooksPath .githooks
chmod +x .githooks/pre-commit .githooks/commit-msg .githooks/pre-push scripts/check_private.py

if [ ! -f .private-patterns ]; then
    cat > .private-patterns <<'TEMPLATE'
# Your private values. This file is never committed.
#
# One entry per line: exact text, ignoring upper/lower case and extra spaces.
# Start a line with re: to use a regular expression.
#
# Your full name
# Your street address
# Your phone number
# re:another\s+pattern
TEMPLATE
    echo "Created .private-patterns. Add your own private values to it."
fi

echo "Done. The privacy check now runs before every commit and push."
