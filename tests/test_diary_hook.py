import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("diary_hook", str(ROOT / ".claude" / "hooks" / "diary_hook.py"))
diary_hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diary_hook)


class ProjectLocation(unittest.TestCase):
    def test_root_comes_from_the_hook_file(self):
        self.assertEqual(diary_hook.PROJECT_ROOT, ROOT)

    def test_settings_do_not_depend_on_the_session_project_path(self):
        settings = (ROOT / ".claude" / "settings.json").read_text(encoding="utf-8")
        self.assertNotIn("CLAUDE_PROJECT_DIR", settings)


class Sections(unittest.TestCase):
    TEXT = "# Title\n\n## Pick up here\n\nDo this.\n\n### Detail\nMore.\n\n## Pending\n\n- [ ] Item\n"

    def test_reads_until_the_next_section(self):
        self.assertEqual(diary_hook.section(self.TEXT, "Pick up here"), "Do this.\n\n### Detail\nMore.")

    def test_reads_the_last_section(self):
        self.assertEqual(diary_hook.section(self.TEXT, "Pending"), "- [ ] Item")

    def test_missing_section_is_empty(self):
        self.assertEqual(diary_hook.section(self.TEXT, "Nope"), "")

    def test_the_real_diary_has_the_sections_the_hook_needs(self):
        text = (ROOT / "docs" / "DIARY.md").read_text(encoding="utf-8")
        for heading in ("Pick up here", "Pending", "Decisions", "Log"):
            self.assertTrue(diary_hook.section(text, heading), heading)


if __name__ == "__main__":
    unittest.main()
