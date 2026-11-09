#!/bin/sh
# Run once after cloning. Git doesn't turn on repository hooks by itself.
set -e
cd "$(dirname "$0")/.."

git config core.hooksPath .githooks
chmod +x .githooks/pre-commit .githooks/commit-msg .githooks/pre-push scripts/check_private.py

if [ ! -f .private-patterns ]; then
    cp .private-patterns.example .private-patterns
    echo "Created .private-patterns. Add your own private values to it."
fi

echo "Done. The privacy check now runs before every commit and push."
