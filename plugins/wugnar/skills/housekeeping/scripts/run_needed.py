"""Read-only: is there anything for /housekeeping to do?

    python -I run_needed.py --root .

Prints one line: RUN needed | not-needed, and why.
"""
import argparse
import os
import re
import subprocess
import sys

CONFIG_FILES = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "CLAUDE.local.md")
MARK_LINE = re.compile(r"^- Last housekeeping: ([0-9a-f]{7,40})\b", re.M)
HK_SUBJECT = "chore(housekeeping):"


def git(root, *args):
    r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, r.stdout.strip()


def config_text(root):
    found = []
    for name in CONFIG_FILES:
        try:
            with open(os.path.join(root, name), encoding="utf-8", errors="replace") as f:
                found.append(f.read())
        except OSError:
            pass
    return "\n".join(found)


def run_needed(root):
    if git(root, "rev-parse", "--verify", "-q", "HEAD")[0] != 0:
        return True, "no commits yet"
    dirty = git(root, "status", "--porcelain")[1].splitlines()
    mark = MARK_LINE.search(config_text(root))
    if not mark:
        return True, "no 'Last housekeeping' mark"
    h = mark.group(1)
    if git(root, "merge-base", "--is-ancestor", h, "HEAD")[0] != 0:
        return True, f"mark {h} is not an ancestor of HEAD"
    subjects = git(root, "log", "--format=%s", f"{h}..HEAD")[1].splitlines()
    new = [s for s in subjects if not s.startswith(HK_SUBJECT)]
    if new or dirty:
        return True, f"{len(new)} new commits since {h}, {len(dirty)} uncommitted paths"
    return False, f"nothing new since {h}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = ap.parse_args().root
    rc, top = git(root, "rev-parse", "--show-toplevel")
    if rc != 0:
        print("RUN needed: not a git repository (no commit step and no mark)")
        return
    needed, why = run_needed(top)
    print(f"RUN {'needed' if needed else 'not-needed'}: {why}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
