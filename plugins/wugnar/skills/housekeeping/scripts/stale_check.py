"""Read-only: lines of a project's instructions that may have gone stale.

    python -I stale_check.py --root . [--file extra.md ...] [--all]

Reads CLAUDE.md, .claude/CLAUDE.md, CLAUDE.local.md and .claude/facts/**/*.md (plus any --file)
and prints candidate lines, each with the reasons it was picked:

  status   a temporal or status word ("not yet", "pending", "TODO", "until", "unverified"...)
  ids      backlog-style IDs (BL-12): check each one's state in the backlog
  path     a backticked repository path that does not exist (also not as the tail of a tracked
           path, and not git-ignored)
  hash     a commit hash that does not resolve in this repository (skipped in a shallow clone;
           a hash of another repository is a false hit)
  older    a status line last changed before a path it names changed (git blame vs git log)

A candidate is something to check, never proof: the session checks each one against the source
that owns the fact (backlog, MemPalace, git, the files, the global rules) before changing it.
Without --all, lines that only carry IDs are summarised in the closing ID list.
"""
import argparse
import glob
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_needed import CONFIG_FILES, git  # noqa: E402

STATUS = re.compile(
    r"\b(not yet|no \w+ yet|yet to|pending|todo|tbd|until|for now|unverified|not verified|"
    r"waiting (?:on|for)|awaiting|blocked|planned|will be|to be done|not installed|"
    r"not available|doesn't exist|does not exist|currently|latest|as of|temporar\w*|"
    r"interim|work in progress|wip|soon|next step|deferred|open item)\b", re.I)
ID = re.compile(r"(?<![A-Za-z0-9-])([A-Z]{2,5}-\d{1,4})(?![\w-])")
TICK = re.compile(r"`([^`\s<>{}*$|]+)`")
HASH = re.compile(r"(?<![\w/.-])([0-9a-f]{7,12})(?![\w/.-])")
PATHISH = re.compile(r"^(?:\.{0,2}/)?[\w.-]+(?:/[\w.@-]+)+/?$|^[\w-]+\.(?:md|py|json|ya?ml|toml|cfg|"
                     r"tscn|gd|cs|asset|ps1|sh|tres|asmdef)$")
SKIP_PREFIX = ("http", "res://", "user://", "~", "/", "C:", "c:", "%", "$", "-", "mcp__")


def config_files(root, extra):
    files = [n for n in CONFIG_FILES if os.path.isfile(os.path.join(root, n))]
    facts = sorted(glob.glob(os.path.join(root, ".claude", "facts", "**", "*.md"), recursive=True))
    files += [os.path.relpath(p, root) for p in facts]
    return files + [e for e in extra if e not in files]


def blame_times(root, rel):
    """Line number -> commit time (epoch) of the commit that last changed it."""
    code, out = git(root, "blame", "--line-porcelain", "--", rel)
    if code != 0:
        return {}
    times, line_no, t = {}, 0, 0
    for row in out.splitlines():
        if row.startswith("committer-time "):
            t = int(row.split()[1])
        elif row.startswith("\t"):
            line_no += 1
            times[line_no] = t
    return times


def path_time(root, rel, cache):
    if rel not in cache:
        code, out = git(root, "log", "-1", "--format=%ct", "--", rel)
        cache[rel] = int(out) if code == 0 and out.isdigit() else 0
    return cache[rel]


def looks_like_repo_path(root, tok):
    """A file name with an extension, a folder ending in '/', or a path whose first part exists."""
    if "/" not in tok:
        return False
    last = tok.rstrip("/").rsplit("/", 1)[-1]
    first = tok.lstrip("./").split("/", 1)[0]
    return tok.endswith("/") or "." in last or os.path.exists(os.path.join(root, first))


def locate(root, tok, in_git, cache):
    """The repository path a mention points to: as written from the root, or as the tail of a
    tracked path (`kitlab/fill.py` written inside a section about `tools/balance/`). Ignored
    paths count as present. Returns the path, or '' when nothing matches."""
    if tok in cache:
        return cache[tok]
    rel = tok.lstrip("./") if tok.startswith("./") else tok
    found = rel if os.path.exists(os.path.join(root, rel)) else ""
    if not found and in_git:
        tail = rel.rstrip("/")
        code, out = git(root, "ls-files", "--", f"*/{tail}", f"*/{tail}/*")
        if code == 0 and out:
            first = out.splitlines()[0]
            found = first[: first.index(tail) + len(tail)]
        elif git(root, "check-ignore", "-q", "--no-index", "--", rel)[0] == 0:
            found = rel
    cache[tok] = found
    return found


def hash_known(root, h, cache):
    if h not in cache:
        cache[h] = git(root, "cat-file", "-e", f"{h}^{{commit}}")[0] == 0
    return cache[h]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--all", action="store_true", help="also list lines whose only reason is an ID")
    a = ap.parse_args()
    root = a.root
    in_git = git(root, "rev-parse", "--is-inside-work-tree")[0] == 0
    files = config_files(root, a.file)
    if not files:
        print("STALE skipped: no CLAUDE.md or facts files")
        return
    shallow = in_git and git(root, "rev-parse", "--is-shallow-repository")[1] == "true"
    ptimes, hashes, located, all_ids, count = {}, {}, {}, {}, 0
    for rel in files:
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        btimes = blame_times(root, rel) if in_git else {}
        fence = False
        for n, text in enumerate(lines, 1):
            if text.lstrip().startswith("```"):
                fence = not fence
                continue
            reasons = []
            status = STATUS.search(text)
            if status:
                reasons.append("status:" + status.group(1).lower())
            ids = sorted(set(ID.findall(text)))
            for i in ids:
                all_ids.setdefault(i, []).append(f"{rel}:{n}")
            for tok in TICK.findall(text):
                tok = tok.rstrip(".,:;")
                if fence or tok.startswith(SKIP_PREFIX) or not PATHISH.match(tok) \
                        or not looks_like_repo_path(root, tok):
                    continue
                found = locate(root, tok, in_git, located)
                if not found:
                    reasons.append(f"path:{tok} missing")
                elif status and in_git and btimes.get(n) \
                        and path_time(root, found, ptimes) > btimes[n]:
                    reasons.append(f"older:{found} changed since")
            if in_git and not shallow:
                for h in HASH.findall(text):
                    if any(c.isdigit() for c in h) and any(c.isalpha() for c in h) \
                            and not hash_known(root, h, hashes):
                        reasons.append(f"hash:{h} not in this repo")
            if not reasons and not (a.all and ids):
                continue
            if ids:
                reasons.append("ids:" + ",".join(ids))
            count += 1
            snippet = text.strip()
            snippet = snippet if len(snippet) <= 160 else snippet[:157] + "..."
            print(f"{rel}:{n} [{'; '.join(reasons)}] {snippet}")
    print(f"STALE {count} candidate lines in {len(files)} files")
    if all_ids:
        print("IDS to check in the backlog: " + " ".join(sorted(all_ids)))


if __name__ == "__main__":
    main()
