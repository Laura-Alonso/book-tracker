"""Fake secrets are split into pieces so this file passes its own scanner."""
import importlib.util
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
