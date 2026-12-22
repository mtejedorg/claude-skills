"""Tests for the pure parts of setup_state.py: python -I skills/setup/scripts/test_setup_state.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import setup_state as ss  # noqa: E402


class Pieces(unittest.TestCase):
    def test_flag_wins(self):
        self.assertEqual(ss.detect_backend(".", "none"), ("none", "none", None, "--backend"))

    def test_kind(self):
        docs = [f"docs/d{i}.md" for i in range(30)]
        self.assertEqual(ss.repo_kind(docs + ["a.py"])[0], "docs")
        self.assertEqual(ss.repo_kind(docs[:3] + ["a.py", "b.py"])[0], "code")
        self.assertEqual(ss.repo_kind(docs[:10] + ["a.gd"] * 10)[0], "mixed")
        self.assertEqual(ss.repo_kind(["a.py"])[0], "code")

    def test_documents_excluded(self):
        for f in ("CLAUDE.md", ".claude/x.md", "skills/a/SKILL.md", "agents/b.md", "BACKLOG.md",
                  "x/MANIFEST.md", "CHANGELOG.md", "LICENSE.txt", "a.py"):
            self.assertFalse(ss.is_document(f), f)
        for f in ("README.md", "docs/a.pdf", "n.docx", "t.rst", "z.adoc", "q.txt"):
            self.assertTrue(ss.is_document(f), f)

    def test_state_line_accepts_docs_and_suffix(self):
        found = {m.group(1): m.group(2) for m in ss.STATE_LINE.finditer(
            "- Docs: enabled, `docs/`\n- graphify: enabled (server)\n")}
        self.assertEqual(found, {"Docs": "enabled", "graphify": "enabled"})


if __name__ == "__main__":
    unittest.main()
