#!/usr/bin/env python3
"""Stop keys and personal information from entering git.

Runs from .githooks before every commit and push, and in CI on every push.

  check_private.py                 scan staged files and the commit identity
  check_private.py --all           scan every tracked file
  check_private.py --files A B     scan files on disk
  check_private.py --message F     scan a commit message
  check_private.py --outgoing R S  scan commits in R, S that no remote has yet

Findings show the file, line and kind of problem, never the value itself, so
a secret doesn't get copied into terminal logs. Exact personal values (name,
address, phone) live in .private-patterns, which is never committed. Keys a
reader saved in Settings are read from the local databases and blocked by
their exact value, with no way to allow them.
"""
import argparse
import fnmatch
import re
import sqlite3
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_FILE = ROOT / ".private-patterns"
ALLOW_MARKER = "private-check: allow"

# strict rules can't be silenced with the allow marker.
Rule = namedtuple("Rule", "name pattern accept strict", defaults=(False,))
Finding = namedtuple("Finding", "path line rule")

BLOCKED_NAMES = (
    ".env", ".env.*", ".netrc", ".private-patterns", "settings.local.json",
    "*.db", "*.db-journal", "*.db-wal", "*.db-shm", "*.sqlite", "*.sqlite3",
    "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_dsa*", "id_ecdsa*",
    "id_ed25519*", "credentials*.json",
    "*.csv", "*.tsv", "*.xls", "*.xlsx",
    # Library backups, like books.db.v9.bak.
    "*.bak", "*.db.*",
)
ALLOWED_NAMES = (".env.example", ".private-patterns.example")
BLOCKED_FOLDERS = ("data",)
# Every SQLite database starts with this, whatever its file is called.
SQLITE_HEADER = b"SQLite format 3\0"
SAVED_KEY_RULE = "key saved in Settings"

ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org", "users.noreply.github.com")
ALLOWED_EMAILS = ("noreply@anthropic.com", "noreply@github.com", "git@github.com")
FILE_LIKE_ENDINGS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")
PLACEHOLDER_PATH_NAMES = ("you", "yourname", "username", "user", "name", "runner")
PLACEHOLDER_SECRETS = ("your", "changeme", "example", "placeholder", "xxx", "${", "<")
DNI_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"


def _always(match):
    return True


def _email_is_private(match):
    address = match.group(0).lower()
    domain = address.rsplit("@", 1)[1]
    return not (
        address in ALLOWED_EMAILS
        or domain in ALLOWED_EMAIL_DOMAINS
        or address.endswith(FILE_LIKE_ENDINGS)
    )


def _path_is_private(match):
    return match.group(1).lower() not in PLACEHOLDER_PATH_NAMES


def _secret_is_real(match):
    return not match.group(1).lower().startswith(PLACEHOLDER_SECRETS)


def _bare_phone(match):
    return len(re.sub(r"\D", "", match.group(0))) == 9


def _valid_dni(match):
    return DNI_LETTERS[int(match.group(1)) % 23] == match.group(2)


def _valid_nie(match):
    number = int(str("XYZ".index(match.group(1))) + match.group(2))
    return DNI_LETTERS[number % 23] == match.group(3)


def _valid_iban(match):
    text = re.sub(r"\s", "", match.group(0))
    moved = text[4:] + text[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


RULES = (
    Rule("private key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"), _always),
    Rule("AWS key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), _always),
    Rule("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}|\bgithub_pat_[A-Za-z0-9_]{22,}"), _always),
    Rule("Anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"), _always),
    Rule("OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}"), _always),
    Rule("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}"), _always),
    Rule("Slack token", re.compile(r"\bxox[abeprs]-[A-Za-z0-9-]{10,}"), _always),
    Rule("Stripe key", re.compile(r"\b[sr]k_live_[0-9a-zA-Z]{16,}"), _always),
    Rule("JSON web token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"), _always),
    Rule("password in a URL", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@'\"]+:[^/\s:@'\"]+@[^/\s'\"]+"), _always),
    Rule(
        "hard-coded secret",
        re.compile(
            r"(?i)[\w-]*(?:api[_-]?key|secret|passw(?:or)?d|auth[_-]?token|access[_-]?token)[\w-]*"
            r"[\"']?\s*[:=]\s*[\"']([^\"'\s]{8,})[\"']"
        ),
        _secret_is_real,
    ),
    Rule("email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), _email_is_private),
    Rule("home folder path", re.compile(r"(?<![\w.])/(?:Users|home)/([A-Za-z0-9._-]+)"), _path_is_private),
    Rule("home folder path", re.compile(r"(?i)\b[a-z]:\\Users\\([A-Za-z0-9._-]+)"), _path_is_private),
    Rule("phone number", re.compile(r"(?<![\w.+])\+\d{1,3}[ .-]?\(?\d{1,4}\)?(?:[ .-]?\d{2,4}){2,4}(?![\w])"), _always),
    Rule("phone number", re.compile(r"(?<![\w.+-])[679]\d{2}[ .-]?\d{2,3}[ .-]?\d{2,3}(?![\w.-])"), _bare_phone),
    Rule("Spanish DNI", re.compile(r"\b(\d{8})-?([A-HJ-NP-TV-Z])\b"), _valid_dni),
    Rule("Spanish NIE", re.compile(r"\b([XYZ])-?(\d{7})-?([A-HJ-NP-TV-Z])\b"), _valid_nie),
    Rule("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b"), _valid_iban),
)


def load_private_rules(text):
    """Turn .private-patterns text into rules: exact text, or `re:` for a regex."""
    rules = []
    for line in text.splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.startswith("re:"):
            pattern = re.compile(entry[3:], re.IGNORECASE)
        else:
            parts = [re.escape(part) for part in entry.split()]
            pattern = re.compile(r"\s+".join(parts), re.IGNORECASE)
        rules.append(Rule("private value from .private-patterns", pattern, _always))
    return rules


def saved_key_rules(folder):
    """Exact-value rules for every key saved in Settings in the local databases.

    The app keeps a reader's own API keys in the settings table, under names
    ending in _key. Those values must never reach git, so each one is blocked
    wherever it appears, allow marker or not.
    """
    rules = []
    for path in sorted(Path(folder).glob("*.db")):
        try:
            conn = sqlite3.connect("file:{}?mode=ro".format(path.as_uri()[len("file://"):]), uri=True)
            try:
                values = [row[0] for row in conn.execute(
                    "SELECT value FROM settings WHERE key LIKE '%\\_key' ESCAPE '\\' AND length(value) >= 8")]
            finally:
                conn.close()
        except sqlite3.Error:
            # An older library with no settings table has no keys to protect.
            continue
        rules += [Rule(SAVED_KEY_RULE, re.compile(re.escape(value)), _always, True) for value in values]
    return rules


def blocked_path(path):
    """Return why this file may never be committed, or None."""
    parts = Path(path).parts
    name = parts[-1].lower()
    if any(fnmatch.fnmatchcase(name, allowed) for allowed in ALLOWED_NAMES):
        return None
    if any(fnmatch.fnmatchcase(name, blocked) for blocked in BLOCKED_NAMES):
        return "file type that may hold secrets or personal data"
    if parts[0] in BLOCKED_FOLDERS:
        return "the local data folder"
    return None


def scan_text(path, text, rules):
    findings = []
    for number, line in enumerate(text.splitlines(), 1):
        allowed = ALLOW_MARKER in line
        for rule in rules:
            if allowed and not rule.strict:
                continue
            if any(rule.accept(match) for match in rule.pattern.finditer(line)):
                findings.append(Finding(path, number, rule.name))
    return findings


def scan_blob(path, content, rules):
    if content.startswith(SQLITE_HEADER):
        return [Finding(path, 0, "a database, which may hold the library or saved keys")]
    if b"\0" in content[:8000]:
        # Other binary files, like images, are only checked for saved keys.
        strict = [rule for rule in rules if rule.strict]
        text = content.decode("latin-1")
        return [Finding(path, 0, rule.name) for rule in strict if rule.pattern.search(text)]
    return scan_text(path, content.decode("utf-8", "replace"), rules)


def _git(*args):
    return subprocess.run(
        ("git",) + args, cwd=str(ROOT), stdout=subprocess.PIPE, check=True
    ).stdout


def _names(output):
    return [name for name in output.decode("utf-8", "replace").split("\0") if name]


def _scan_index(paths, rules, commit=""):
    """Scan these paths as stored in a commit, or in the index when none is given."""
    findings = []
    for path in paths:
        label = "{}:{}".format(commit[:7], path) if commit else path
        reason = blocked_path(path)
        if reason:
            findings.append(Finding(label, 0, reason))
            continue
        findings += scan_blob(label, _git("show", commit + ":" + path), rules)
    return findings


def scan_staged(rules):
    paths = _names(_git("diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z"))
    findings = _scan_index(paths, rules)
    for variable, label in (("GIT_AUTHOR_IDENT", "commit author"), ("GIT_COMMITTER_IDENT", "committer")):
        ident = _git("var", variable).decode("utf-8", "replace").strip().rsplit(" ", 2)[0]
        findings += scan_text("(" + label + ")", ident, rules)
    return findings


def scan_outgoing(revisions, rules):
    """Scan each commit a push would send, so history is covered as well as the tip."""
    listing = _git("rev-list", *revisions, "--not", "--remotes")
    findings = []
    for commit in listing.decode("ascii").split():
        details = _git("show", "-s", "--format=%an <%ae>%n%cn <%ce>%n%B", commit)
        findings += scan_blob("(commit {})".format(commit[:7]), details, rules)
        changed = _git(
            "diff-tree", "--root", "--no-commit-id", "-m", "-r", "--name-only",
            "--diff-filter=ACMRT", "-z", commit,
        )
        findings += _scan_index(sorted(set(_names(changed))), rules, commit)
    return findings


def scan_files(paths, rules):
    findings = []
    for path in paths:
        reason = blocked_path(path)
        if reason:
            findings.append(Finding(path, 0, reason))
        else:
            findings += scan_blob(path, Path(path).read_bytes(), rules)
    return findings


def scan_message(path, rules):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    kept = "\n".join(line for line in text.splitlines() if not line.startswith("#"))
    return scan_text("(commit message)", kept, rules)


def report(findings, action="committed"):
    print("\nBLOCKED: possible private information found. Nothing was {}.\n".format(action), file=sys.stderr)
    for finding in findings:
        where = finding.path if finding.line == 0 else "{}:{}".format(finding.path, finding.line)
        print("  {}  {}".format(where, finding.rule), file=sys.stderr)
    print(
        "\nRemove it and try again. If a line is a false alarm, add a comment"
        "\ncontaining '{}' to that line.\n".format(ALLOW_MARKER),
        file=sys.stderr,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Block keys and personal information.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--all", action="store_true", help="scan every tracked file")
    mode.add_argument("--files", nargs="+", help="scan these files on disk")
    mode.add_argument("--message", help="scan a commit message file")
    mode.add_argument("--outgoing", nargs="+", help="scan commits in these revisions that no remote has")
    args = parser.parse_args(argv)

    rules = list(RULES)
    if PRIVATE_FILE.exists():
        try:
            rules += load_private_rules(PRIVATE_FILE.read_text(encoding="utf-8"))
        except re.error:
            # Stopping is safer than scanning without the user's own values.
            print("BLOCKED: .private-patterns has an invalid regular expression.", file=sys.stderr)
            return 2
    elif not args.all:
        print("Warning: .private-patterns is missing. Run scripts/setup.sh to create it.", file=sys.stderr)
    rules += saved_key_rules(ROOT / "data")

    if args.all:
        findings = _scan_index(_names(_git("ls-files", "-z")), rules)
    elif args.files:
        findings = scan_files(args.files, rules)
    elif args.message:
        findings = scan_message(args.message, rules)
    elif args.outgoing:
        findings = scan_outgoing(args.outgoing, rules)
    else:
        findings = scan_staged(rules)

    if findings:
        report(findings, "pushed" if args.outgoing else "committed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
