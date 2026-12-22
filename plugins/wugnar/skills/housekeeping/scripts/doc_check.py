"""Read-only: the documents of a project and what its MemPalace holds of them.

    python -I doc_check.py --root .                      # state
    python -I doc_check.py --root . --have <file>        # compare with what the palace holds
    python -I doc_check.py --scan <path> [...]           # secret and personal-data hints
    python -I doc_check.py --parts <text file>           # split plan for one document

The project's CLAUDE.md carries the line (written by /setup):

    - Docs: enabled, `docs/`, `README.md`; unversioned `private/`, `notes/`

Roots before the semicolon hold versioned documents; the `unversioned` roots are the only
places scanned for git-ignored documents. `unversioned mined` (optional) records the opt-in to
let a local MemPalace mine them. Without the line the state mode prints `docs: not set up`.

State prints, per root, the count of versioned documents; `A/M/R/D <path>` for versioned
documents changed since the `Last housekeeping` mark; `U <path> <bytes> <sha256 16 hex>
text|binary` per unversioned document; `pending <path>` for untracked files git does not ignore.

--have reads a file with one line per drawer the session listed:
    card<TAB><path>
    src<TAB><path><TAB><sha16><TAB><n>/<N>
and prints missing-card, orphan-card, missing-text, changed-text, gone, incomplete-text lines.
`gone` is information (the original left the disk), never an instruction to delete.

--scan never prints the matched text; exit 2 when a secret-like line exists.
--parts prints the 12,000-character split (and ASK above 60,000 characters).

It never writes anything and uses no network.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys

CONFIG_FILES = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "CLAUDE.local.md")
MARK_LINE = re.compile(r"^- Last housekeeping: ([0-9a-f]{7,40})\b", re.M)
DOCS_LINE = re.compile(r"^- Docs: enabled\b(.*)$", re.M)
DOC_EXT = (".md", ".txt", ".rst", ".adoc", ".pdf", ".docx")
TEXT_EXT = (".md", ".txt", ".rst", ".adoc")
NOT_DOC_NAMES = ("claude.md", "skill.md", "backlog.md", "manifest.md")
NOT_DOC_PREFIXES = ("changelog", "license")
SKIP_DIRS = {"node_modules", ".git", ".venv", "venv", "__pycache__"}
PART_CHARS = 12000
ASK_CHARS = 60000

# secret patterns of publish/publish.py and audit/workflow/scripts/palace_census.py, with names
SECRETS = [
    ("api key (sk-)", r"sk-[A-Za-z0-9_-]{20,}"),
    ("api key (msy/tsk)", r"(msy|tsk)_[A-Za-z0-9_-]{16,}"),
    ("api key (AIza)", r"AIza[0-9A-Za-z_-]{30}"),
    ("github token", r"gh[pousr]_[A-Za-z0-9]{30,}"),
    ("huggingface token", r"hf_[A-Za-z0-9]{30,}"),
    ("aws access key", r"AKIA[0-9A-Z]{16}"),
    ("private key", r"BEGIN [A-Z ]*PRIVATE KEY"),
    ("quoted credential", r"(api[_-]?key|secret|password|token)[\"']?\s*[:=]\s*[\"'][A-Za-z0-9_/+=.-]{16,}[\"']"),
    ("bearer token", r"Bearer\s+[A-Za-z0-9_\-\.]{20,}"),
    ("credential assignment", r"(api[_-]?key|secret|token|password)\"?\s*[:=]\s*\"?[A-Za-z0-9_\-\.]{20,}"),
]
SECRET_RX = [(name, re.compile(rx, re.I)) for name, rx in SECRETS]
PERSONAL = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
    ("bank account", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,4})?\b")),
    ("id number", re.compile(r"\b\d{8}[A-Z]\b|\b[XYZ]\d{7}[A-Z]\b|\b\d{3}-\d{2}-\d{4}\b")),
    ("phone", re.compile(r"(?<![\w.])(?:\+\d{1,3}[ .-]?)?(?:\(?\d{2,4}\)?[ .-]?){2,4}\d{2,4}(?![\w])")),
]


ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?Z?)?")


def git(root, *args):
    r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, r.stdout.strip()


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def config_text(root):
    return "\n".join(read(os.path.join(root, n)) for n in CONFIG_FILES)


def is_document(path):
    low = path.replace("\\", "/").lower()
    name = os.path.basename(low)
    parts = low.split("/")
    if not low.endswith(DOC_EXT) or name in NOT_DOC_NAMES or name.startswith(NOT_DOC_PREFIXES):
        return False
    return ".claude" not in parts and "agents" not in parts[:-1]


def parse_docs_line(text):
    """(roots, unversioned roots, mined) from the `- Docs:` line, or None when there is none."""
    m = DOCS_LINE.search(text)
    if not m:
        return None
    versioned, _, unversioned = m.group(1).partition(";")
    ticks = lambda s: re.findall(r"`([^`]+)`", s)
    mined = bool(re.search(r"\bmined\b", unversioned))
    return ticks(versioned), ticks(unversioned), mined


def under(path, roots):
    return any(path == r or (r.endswith("/") and path.startswith(r)) or path.startswith(r.rstrip("/") + "/")
               for r in roots)


def sha16(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def is_text(path):
    if path.lower().endswith((".pdf", ".docx")):
        return False
    try:
        with open(path, "rb") as f:
            return b"\0" not in f.read(8192)
    except OSError:
        return False


def walk(root, roots):
    """Every document file under the roots (a root is a folder `x/` or a file)."""
    found = set()
    for r in roots:
        full = os.path.join(root, r)
        if os.path.isfile(full):
            found.add(r)
        for base, dirs, names in os.walk(full):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for n in names:
                rel = os.path.relpath(os.path.join(base, n), root).replace(os.sep, "/")
                if is_document(rel):
                    found.add(rel)
    return sorted(found)


def inventory(root, is_git, roots, unversioned):
    """(versioned documents, unversioned documents, pending untracked ones)."""
    if not is_git:
        return [], walk(root, roots + unversioned), []
    tracked = [f for f in git(root, "ls-files", "--", *roots)[1].splitlines() if is_document(f)] if roots else []
    ignored, pending = [], []
    if roots or unversioned:
        scope = roots + unversioned
        ignored = [f for f in git(root, "ls-files", "-o", "-i", "--exclude-standard", "--", *unversioned)[1].splitlines()
                   if is_document(f) and not SKIP_DIRS.intersection(f.split("/"))] if unversioned else []
        pending = [f for f in git(root, "ls-files", "-o", "--exclude-standard", "--", *scope)[1].splitlines()
                   if is_document(f)]
    return sorted(tracked), sorted(ignored), sorted(pending)


def state(root):
    parsed = parse_docs_line(config_text(root))
    if not parsed:
        print("docs: not set up")
        return 0
    roots, unversioned, mined = parsed
    is_git = git(root, "rev-parse", "--show-toplevel")[0] == 0
    if not is_git:
        print("NOTE not a git repository: every document under the roots is unversioned")
    tracked, ignored, pending = inventory(root, is_git, roots, unversioned)
    print(f"docs: enabled, roots {', '.join(roots) or 'none'}; unversioned {', '.join(unversioned) or 'none'}"
          + ("; unversioned mined" if mined else ""))
    for r in roots:
        print(f"root {r}: {sum(under(f, [r]) for f in tracked)} versioned documents")
    if is_git and roots:
        mark = MARK_LINE.search(config_text(root))
        if not mark:
            print("NOTE no 'Last housekeeping' mark: every versioned document counts as new")
        else:
            rc, out = git(root, "diff", "--name-status", "-M", f"{mark.group(1)}..HEAD", "--", *roots)
            if rc != 0:
                print(f"NOTE mark {mark.group(1)} is not usable here; no change list")
            for line in out.splitlines():
                cols = line.split("\t")
                if cols and cols[0][:1] in "AMRD" and any(is_document(c) for c in cols[1:]):
                    print(f"{cols[0][:1]} {' -> '.join(cols[1:])}")
    for f in ignored:
        full = os.path.join(root, f)
        print(f"U {f} {os.path.getsize(full)} {sha16(full)} {'text' if is_text(full) else 'binary'}")
    for f in pending:
        print(f"pending {f}")
    return 0


def have(root, listing):
    parsed = parse_docs_line(config_text(root))
    if not parsed:
        print("docs: not set up")
        return 0
    roots, unversioned, _ = parsed
    is_git = git(root, "rev-parse", "--show-toplevel")[0] == 0
    tracked, ignored, _ = inventory(root, is_git, roots, unversioned)
    cards, src = set(), {}
    for line in read(listing).splitlines():
        cols = line.rstrip("\n").split("\t")
        if cols[0] == "card" and len(cols) >= 2:
            cards.add(cols[1])
        elif cols[0] == "src" and len(cols) >= 4:
            n = re.match(r"(\d+)/(\d+)$", cols[3])
            if n:
                src.setdefault(cols[1], []).append((cols[2], int(n.group(1)), int(n.group(2))))
    covered = lambda p: p in cards or any(c.endswith("/") and p.startswith(c) for c in cards)
    out = []
    for f in tracked:
        if not covered(f):
            out.append(f"missing-card {f}")
    for f in ignored:
        if not covered(f):
            out.append(f"missing-card {f}")
        parts = src.get(f)
        if not parts:
            out.append(f"missing-text {f}")
            continue
        current = sha16(os.path.join(root, f))
        if any(h != current for h, _, _ in parts):
            out.append(f"changed-text {f}")
        if len({n for _, n, _ in parts}) < max(total for _, _, total in parts):
            out.append(f"incomplete-text {f}")
    known = set(tracked) | set(ignored)
    for p in sorted(cards | set(src)):
        if p.endswith("/") or p.startswith(("wiki/", "handed/")) or p in known:
            continue
        if os.path.exists(os.path.join(root, p)):
            continue
        out.append(f"gone {p}" if under(p, unversioned) else f"orphan-card {p}")
    for line in sorted(set(out)):
        print(line)
    if not out:
        print(f"ok: {len(tracked)} in git, {len(ignored)} not in git, {len(cards)} cards, "
              f"{len(src)} full texts, no discrepancy")
    return 0


def scan_file(path):
    """(secret hits, personal hits) as (line number, name) lists; never the matched text."""
    secret, personal = [], []
    for n, line in enumerate(read(path).splitlines(), 1):
        for name, rx in SECRET_RX:
            if rx.search(line):
                secret.append((n, name))
        # an ISO date or timestamp is not a phone number
        plain = ISO_DATE.sub(" ", line)
        for name, rx in PERSONAL:
            if rx.search(plain if name == "phone" else line):
                personal.append((n, name))
                break
    return secret, personal


def scan(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += [os.path.join(b, n) for b, d, ns in os.walk(p) for n in ns
                      if is_document(n) and not SKIP_DIRS.intersection(b.split(os.sep))]
        else:
            files.append(p)
    found = False
    for f in sorted(files):
        if not os.path.isfile(f):
            print(f"{f}: not a file")
            continue
        if not is_text(f):
            print(f"{f}: binary, scan the extracted text instead")
            continue
        secret, personal = scan_file(f)
        for n, name in secret:
            print(f"{f}: secret-like: line {n} ({name})")
        for n, name in personal:
            print(f"{f}: personal-hint: line {n} ({name})")
        if not secret and not personal:
            print(f"{f}: clean")
        found = found or bool(secret)
    return 2 if found else 0


def split_parts(text, limit=PART_CHARS):
    """[(first line, last line, chars)] 1-based: cut at the heading or blank line nearest under the limit."""
    lines = text.splitlines(keepends=True)
    parts, s = [], 0
    while s < len(lines):
        size, e = 0, s
        while e < len(lines) and size + len(lines[e]) <= limit:
            size += len(lines[e])
            e += 1
        if e < len(lines):  # more follows: prefer a natural break
            cut = next((i for i in range(e, s, -1)
                        if lines[i].lstrip().startswith("#") or not lines[i - 1].strip()), None)
            e = cut if cut else max(e, s + 1)
        parts.append((s + 1, e, sum(len(x) for x in lines[s:e])))
        s = e
    return parts


def parts(path):
    text = read(path)
    if len(text) > ASK_CHARS:
        print(f"ASK: {len(text)} characters")
    plan = split_parts(text)
    for i, (a, b, c) in enumerate(plan, 1):
        print(f"part {i}/{len(plan)} lines {a}-{b} chars {c}" + (" (one line over the limit)" if c > PART_CHARS else ""))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--have", metavar="FILE")
    ap.add_argument("--scan", nargs="+", metavar="PATH")
    ap.add_argument("--parts", metavar="FILE")
    a = ap.parse_args()
    if a.scan:
        sys.exit(scan(a.scan))
    if a.parts:
        sys.exit(parts(a.parts))
    rc, top = git(a.root, "rev-parse", "--show-toplevel")
    root = top if rc == 0 else os.path.abspath(a.root)
    sys.exit(have(root, a.have) if a.have else state(root))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
