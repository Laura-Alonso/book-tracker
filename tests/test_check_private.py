"""Fake secrets are split into pieces so this file passes its own scanner."""
import importlib.util
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("check_private", str(ROOT / "scripts" / "check_private.py"))
check_private = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_private)


def rules_hit(line, rules=check_private.RULES):
    return [finding.rule for finding in check_private.scan_text("file", line, rules)]


class Secrets(unittest.TestCase):
    def test_known_key_formats_are_blocked(self):
        samples = {
            "AWS key": "AKIA" + "ABCDEFGHIJKLMNOP",
            "GitHub token": "ghp_" + "a1" * 18,
            "Anthropic key": "sk-" + "ant-" + "abc123" * 5,
            "Google API key": "AIza" + "B" * 35,
            "Slack token": "xoxb-" + "1234567890-abcdef",
            "private key": "-----BEGIN RSA " + "PRIVATE KEY-----",
        }
        for rule, sample in samples.items():
            self.assertIn(rule, rules_hit(sample), rule)

    def test_hard_coded_password_is_blocked(self):
        self.assertIn("hard-coded secret", rules_hit('db_pass' + 'word = "hunter2hunter2"'))

    def test_placeholders_and_code_are_not_secrets(self):
        self.assertEqual(rules_hit('api_key = "your-key-here"'), [])
        self.assertEqual(rules_hit("const token = ++lookupToken;"), [])

    def test_password_in_url_is_blocked(self):
        self.assertIn("password in a URL", rules_hit("https://" + "bob:s3cret@" + "host.example/x"))


class PersonalData(unittest.TestCase):
    def test_real_email_blocked_and_safe_addresses_allowed(self):
        self.assertIn("email address", rules_hit("write to " + "maria" + "@gmail.com"))
        self.assertEqual(rules_hit("Co-Authored-By: Bot <noreply@anthropic.com>"), [])
        self.assertEqual(rules_hit("123+me@users.noreply.github.com"), [])
        self.assertEqual(rules_hit("someone@example.com"), [])

    def test_home_paths(self):
        self.assertIn("home folder path", rules_hit("see /Us" + "ers/maria/notes.txt"))
        self.assertEqual(rules_hit("see /Us" + "ers/yourname/notes.txt"), [])

    def test_phone_numbers(self):
        self.assertIn("phone number", rules_hit("call +34 612" + " 345 678"))
        self.assertIn("phone number", rules_hit("call 612" + "345678"))

    def test_ordinary_numbers_are_not_phones(self):
        for line in ("2026-11-08", "pages: 100000", "isbn 9780441172719", "cover 11481354", "font: 600 15px/1.45"):
            self.assertEqual(rules_hit(line), [], line)

    def test_ids_need_a_valid_check_letter(self):
        self.assertIn("Spanish DNI", rules_hit("12345678" + "Z"))
        self.assertEqual(rules_hit("12345678" + "A"), [])
        self.assertIn("Spanish NIE", rules_hit("X1234567" + "L"))

    def test_iban_needs_a_valid_checksum(self):
        self.assertIn("IBAN", rules_hit("ES91 2100" + " 0418 4502 0005 1332"))
        self.assertEqual(rules_hit("ES00 2100" + " 0418 4502 0005 1332"), [])


class PrivateValues(unittest.TestCase):
    def test_exact_values_ignore_case_and_spacing(self):
        rules = check_private.load_private_rules("# comment\n\nJane  Example\n")
        self.assertEqual(len(rules), 1)
        self.assertTrue(rules_hit("by JANE example", rules))
        self.assertFalse(rules_hit("by Jane-Example", rules))

    def test_regex_entries(self):
        rules = check_private.load_private_rules(r"re:calle\s+falsa")
        self.assertTrue(rules_hit("Calle  Falsa 123", rules))

    def test_allow_marker_skips_a_line(self):
        self.assertEqual(rules_hit("maria" + "@gmail.com  # private-" + "check: allow"), [])


class BlockedFiles(unittest.TestCase):
    def test_private_files_are_blocked(self):
        for path in ("data/books.db", "backup.sqlite", ".env", ".env.local", "id_ed25519",
                     "certs/server.pem", ".private-patterns", ".claude/settings.local.json",
                     "goodreads_export.csv", "data/notes.txt"):
            self.assertIsNotNone(check_private.blocked_path(path), path)

    def test_normal_files_are_allowed(self):
        for path in (".env.example", ".private-patterns.example", "store.py", "static/app.js",
                     "docs/DIARY.md", ".claude/settings.json"):
            self.assertIsNone(check_private.blocked_path(path), path)


class BinaryFiles(unittest.TestCase):
    def test_binary_content_is_skipped(self):
        self.assertEqual(check_private.scan_blob("x.png", b"\x89PNG\0AKIA", check_private.RULES), [])


class SavedKeys(unittest.TestCase):
    # Made up, and split so this file passes its own scanner.
    KEY = "saved-" + "key-0123456789abcdef"

    def setUp(self):
        import sqlite3
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        conn = sqlite3.connect(str(self.folder / "books.db"))
        conn.executescript("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);")
        conn.executemany("INSERT INTO settings VALUES (?, ?)",
                         [("google_books_key", self.KEY), ("search_language", "Spanish"), ("spain_isbn", "1")])
        conn.commit()
        conn.close()
        self.rules = check_private.saved_key_rules(self.folder)

    def test_only_keys_become_rules(self):
        self.assertEqual(len(self.rules), 1)
        self.assertEqual(rules_hit("Spanish", self.rules), [])

    def test_saved_key_is_blocked_even_with_the_allow_marker(self):
        line = 'KEY = "{}"  # private-'.format(self.KEY) + "check: allow"
        self.assertEqual(rules_hit(line, self.rules), [check_private.SAVED_KEY_RULE])

    def test_saved_key_is_found_in_binary_files(self):
        blob = b"\x89PNG\0" + self.KEY.encode()
        found = check_private.scan_blob("x.png", blob, self.rules)
        self.assertEqual([finding.rule for finding in found], [check_private.SAVED_KEY_RULE])

    def test_finding_never_shows_the_key(self):
        found = check_private.scan_text("file", self.KEY, self.rules)
        self.assertNotIn(self.KEY, repr(found))

    def test_library_without_settings_has_no_keys(self):
        import sqlite3
        conn = sqlite3.connect(str(self.folder / "dev.db"))
        conn.execute("CREATE TABLE books (id INTEGER)")
        conn.close()
        self.assertEqual(len(check_private.saved_key_rules(self.folder)), 1)


class Databases(unittest.TestCase):
    def test_any_database_is_blocked_by_its_content(self):
        found = check_private.scan_blob("notes.txt", b"SQLite format 3\0rest", check_private.RULES)
        self.assertEqual(len(found), 1)

    def test_backups_are_blocked_by_name(self):
        for path in ("books.db.v9.bak", "old/library.bak"):
            self.assertIsNotNone(check_private.blocked_path(path), path)


class OutgoingCommits(unittest.TestCase):
    PRIVATE_EMAIL = "person" + "@somewhere.test"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        # Inside the pre-commit hook these point at the real repo.
        patched = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        for patcher in (mock.patch.dict(os.environ, patched, clear=True),
                        mock.patch.object(check_private, "ROOT", self.repo)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.git("init", "-q")
        self.commit("readme.txt", "hello\n")
        self.mark_pushed()

    def git(self, *args):
        identity = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
        subprocess.run(("git",) + identity + args, cwd=str(self.repo), check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def commit(self, path, text, message="change", *extra):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        self.git("add", "-f", path)
        self.git("commit", "-q", "-m", message, *extra)

    def mark_pushed(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def scan(self):
        return check_private.scan_outgoing(["HEAD"], check_private.RULES)

    def test_clean_commit_passes(self):
        self.commit("notes.txt", "nothing private\n")
        self.assertEqual(self.scan(), [])

    def test_nothing_to_send_passes(self):
        self.assertEqual(self.scan(), [])

    def test_value_in_a_file_is_found_with_its_location(self):
        self.commit("notes.txt", "first\n" + self.PRIVATE_EMAIL + "\n")
        finding = self.scan()[0]
        self.assertTrue(finding.path.endswith(":notes.txt"))
        self.assertEqual((finding.line, finding.rule), (2, "email address"))

    def test_value_removed_by_a_later_commit_is_still_found(self):
        self.commit("notes.txt", self.PRIVATE_EMAIL + "\n")
        self.commit("notes.txt", "clean now\n")
        self.assertEqual([finding.rule for finding in self.scan()], ["email address"])

    def test_value_in_a_commit_message_is_found(self):
        self.commit("notes.txt", "fine\n", "ask " + self.PRIVATE_EMAIL)
        self.assertEqual([finding.rule for finding in self.scan()], ["email address"])

    def test_private_commit_author_is_found(self):
        self.commit("notes.txt", "fine\n", "change", "--author=Someone <" + self.PRIVATE_EMAIL + ">")
        self.assertEqual([finding.rule for finding in self.scan()], ["email address"])

    def test_blocked_file_added_then_deleted_is_found(self):
        self.commit("data/books.db", "library\n")
        self.git("rm", "-q", "data/books.db")
        self.git("commit", "-q", "-m", "remove")
        self.assertEqual([finding.line for finding in self.scan()], [0])

    def test_commits_already_on_a_remote_are_skipped(self):
        self.commit("notes.txt", self.PRIVATE_EMAIL + "\n")
        self.mark_pushed()
        self.assertEqual(self.scan(), [])


class PrePushHook(unittest.TestCase):
    def test_hook_is_executable_and_uses_the_scan(self):
        hook = ROOT / ".githooks" / "pre-push"
        self.assertTrue(hook.stat().st_mode & stat.S_IXUSR)
        self.assertIn("--outgoing", hook.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
