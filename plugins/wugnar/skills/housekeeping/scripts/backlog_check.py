"""Read-only: unfinished backlog items whose ID appears in a recent commit message.

    python -I backlog_check.py --root . [--file docs/BACKLOG.md]

Commits looked at: since the 'Last housekeeping' mark; with no usable mark, since the last
commit that touched the backlog file. Hits are to be looked at, never closed automatically.
Only checkbox lines carrying an ID are read; other formats are reported as unsupported.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_needed import HK_SUBJECT, MARK_LINE, config_text, git  # noqa: E402

def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


ID = r"[A-Z]{2,5}-\d+"
ITEM = re.compile(rf"^\s*- \[([ x/u])\] \**({ID})\b(.*)$", re.M)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--file")
    a = ap.parse_args()
    path = a.file or next((p for p in ("BACKLOG.md", "docs/BACKLOG.md")
                           if os.path.isfile(os.path.join(a.root, p))), None)
    if not path or not os.path.isfile(os.path.join(a.root, path)):
        print("CHECK skipped: no backlog file")
        return
    found = ITEM.findall(read(os.path.join(a.root, path)))
    if not found:
        print(f"CHECK unsupported: {path} has no checkbox item lines; cross-check by hand")
        return
    unfinished = {iid: (state, rest) for state, iid, rest in found if state != "x"}

    mark = MARK_LINE.search(config_text(a.root))
    if mark and git(a.root, "merge-base", "--is-ancestor", mark.group(1), "HEAD")[0] == 0:
        base = mark.group(1)
    else:
        base = git(a.root, "log", "-1", "--format=%h", "--", path)[1]
    if not base:
        print("CHECK skipped: no mark and the backlog was never committed")
        return

    log = git(a.root, "log", "--format=%h%x1f%s%x1f%b%x1e", f"{base}..HEAD")[1]
    hits = {}
    for entry in filter(str.strip, log.split("\x1e")):
        short, subject, body = (entry.strip("\n").split("\x1f") + ["", ""])[:3]
        if subject.startswith(HK_SUBJECT):
            continue
        for iid in set(re.findall(rf"\b{ID}\b", subject + "\n" + body)) & unfinished.keys():
            hits.setdefault(iid, []).append(f"{short} {subject}")
    print(f"CHECK since {base}: {len(unfinished)} unfinished items, {len(hits)} cited in commits")
    for iid in sorted(hits):
        state, rest = unfinished[iid]
        print(f"  {iid} [{state}]{rest[:80]}")
        for line in hits[iid][:5]:
            print(f"      {line[:100]}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
