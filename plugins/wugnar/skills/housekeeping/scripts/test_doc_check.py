"""Tests for doc_check.py: python -I skills/housekeeping/scripts/test_doc_check.py."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import doc_check  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "doc_check.py")


def run(*args, cwd=None):
    r = subprocess.run([sys.executable, "-I", SCRIPT, *args], capture_output=True, text=True, cwd=cwd)
    return r.returncode, r.stdout


MAIL = "someone" + "@" + "example.com"  # built at runtime: the publish privacy check rejects literal addresses


class Repo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.git("init", "-q")
        self.git("config", "user.email", "t" + "@" + "example.invalid")
        self.git("config", "user.name", "t")
        self.write("docs/a.md", "# A\n")
        self.write("README.md", "hello\n")
        self.write("private/secret-plan.md", "plan\n")
        self.write(".gitignore", "private/\n")
        self.write("CLAUDE.md", "- Docs: enabled, `docs/`, `README.md`; unversioned `private/`\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "first")
        self.base = self.git("rev-parse", "--short", "HEAD").strip()
        self.write("CLAUDE.md", f"- Docs: enabled, `docs/`, `README.md`; unversioned `private/`\n"
                                f"- Last housekeeping: {self.base} (2026-01-01)\n")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True).stdout

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def test_not_set_up(self):
        os.remove(os.path.join(self.root, "CLAUDE.md"))
        rc, out = run("--root", self.root)
        self.assertEqual((rc, out.strip()), (0, "docs: not set up"))

    def test_state(self):
        self.write("docs/b.md", "# B\n")
        self.git("add", "docs/b.md")
        self.git("commit", "-qm", "b")
        self.write("docs/new.md", "x\n")
        rc, out = run("--root", self.root)
        self.assertEqual(rc, 0)
        self.assertIn("root docs/: 2 versioned documents", out)
        self.assertIn("A docs/b.md", out)
        self.assertIn("pending docs/new.md", out)
        self.assertRegex(out, r"U private/secret-plan.md 5 [0-9a-f]{16} text")

    def test_have(self):
        sha = doc_check.sha16(os.path.join(self.root, "private/secret-plan.md"))
        listing = os.path.join(self.root, "listing.txt")
        with open(listing, "w", encoding="utf-8") as f:
            f.write(f"card\tdocs/a.md\ncard\tdocs/old.md\ncard\tprivate/secret-plan.md\ncard\tprivate/lost.md\n"
                    f"src\tprivate/secret-plan.md\t{sha}\t1/2\n")
        rc, out = run("--root", self.root, "--have", listing)
        lines = set(out.splitlines())
        self.assertIn("missing-card README.md", lines)
        self.assertIn("orphan-card docs/old.md", lines)
        self.assertIn("gone private/lost.md", lines)
        self.assertIn("incomplete-text private/secret-plan.md", lines)
        self.assertNotIn("changed-text private/secret-plan.md", lines)
        with open(listing, "w", encoding="utf-8") as f:
            f.write("src\tprivate/secret-plan.md\t0000000000000000\t1/1\n")
        self.assertIn("changed-text private/secret-plan.md", run("--root", self.root, "--have", listing)[1])

    def test_scan_never_prints_match(self):
        key = "sk-" + "a1B2c3D4e5F6g7H8i9J0k1L2"
        self.write("n.md", f"fine\nkey {key}\nmail me at {MAIL}\n")
        rc, out = run("--scan", os.path.join(self.root, "n.md"))
        self.assertEqual(rc, 2)
        self.assertIn("secret-like: line 2", out)
        self.assertIn("personal-hint: line 3 (email)", out)
        self.assertNotIn(key, out)
        self.assertNotIn(MAIL, out)
        self.write("iso.md", '{"date": "2026-12-10", "at": "2026-12-10T09:30:00Z"}\n')
        self.assertEqual(run("--scan", os.path.join(self.root, "iso.md"))[0], 0)
        self.write("ok.md", "nothing here\n")
        self.assertEqual(run("--scan", os.path.join(self.root, "ok.md"))[0], 0)

    def test_parts(self):
        text = "".join(f"# H{i}\n" + ("word " * 100 + "\n") * 5 + "\n" for i in range(12))
        plan = doc_check.split_parts(text)
        self.assertGreater(len(plan), 1)
        self.assertTrue(all(c <= doc_check.PART_CHARS for _, _, c in plan))
        self.assertEqual(sum(c for _, _, c in plan), len(text))
        for (_, _, _), (a, _, _) in zip(plan, plan[1:]):
            self.assertTrue(text.splitlines()[a - 1].startswith("#") or not text.splitlines()[a - 2].strip())
        big = os.path.join(self.root, "big.txt")
        with open(big, "w", encoding="utf-8") as f:
            f.write("x\n" * 31000)
        out = run("--parts", big)[1]
        self.assertTrue(out.startswith("ASK: 62000 characters"))

    def test_grammar(self):
        self.assertEqual(doc_check.parse_docs_line("- Docs: enabled, `a/`, `B.md`; unversioned `p/`, `q/` mined"),
                         (["a/", "B.md"], ["p/", "q/"], True))
        self.assertIsNone(doc_check.parse_docs_line("- Docs: declined (2026-01-01)"))


if __name__ == "__main__":
    unittest.main()
