"""Read-only: what is set up in this project?

    python -I setup_state.py --root . [--init] [--missing mempalace,graphify]

One line per item (MemPalace, graphify, Docs, Backlog, Tests CI; a Backlog recorded as remote needs
no file; Tests CI is the caller of the shared reusable test workflow):
  enabled | declined   recorded in the project's CLAUDE.md, nothing to ask
  record               already in use but not recorded: write it down, do not ask
  offer                missing: ask the user
  incomplete           in use, a part is missing: offer only that part
  n/a                  does not apply (not recorded, not asked; Tests CI: no tests found)
  unavailable          this session has no tools for it (--missing): skip it, offer and
                       set up nothing; the project's recorded choice stays as it is
First lines: `backend: memory=.. graph=.. (source)` (--backend server|local|none, else the
`- Memory backend:` / `- Graph backend:` lines of the global rules, else the registered MCP
entries, else local by default) and `kind: code|mixed|docs (N documents, M code files)`.
The Docs item is the MemPalace card index of the project's documents (n/a without documents).
Then one `leftover:` line per thing a local MemPalace or graphify left behind (under the `server`
or `none` backend; under `local` those are the expected install, only a graphify-out/ that git
does not ignore is noted), and which of the two servers are registered for this user.

--init treats declined items as not asked. --missing names the items whose tools this session
lacks (no `mempalace_*` tools; no `graph` tools); the caller knows its
tools, this script cannot see claude.ai connectors. It never writes anything.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

# source extensions the graph server can extract structure from
CODE_EXT = (".cs", ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt", ".cpp", ".c", ".h")
# kind detection only: more languages count as code than the graph server can extract
KIND_CODE_EXT = CODE_EXT + (".gd", ".sh", ".ps1", ".swift", ".rb", ".php")
DOC_EXT = (".md", ".txt", ".rst", ".adoc", ".pdf", ".docx")
NOT_DOC_NAMES = ("claude.md", "skill.md", "backlog.md", "manifest.md")
NOT_DOC_PREFIXES = ("changelog", "license")
SKIP_DIRS = {"node_modules", ".git", ".venv", "venv", "__pycache__", "Library", "Temp", "obj", "bin"}
CONFIG_FILES = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "CLAUDE.local.md")
STATE_LINE = re.compile(r"^- (MemPalace|graphify|Docs|Backlog|Tests CI): (enabled|declined)\b(.*)$", re.M)
# the shared reusable test workflow a repository's caller file points at
SHARED_TESTS = "mtejedorg/claude-skills/.github/workflows/tests.yml"
TEST_MARKERS = ("pytest.ini", "tox.ini", "conftest.py", "noxfile.py")
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec)(/|$)|(^|/)test_[^/]+$|_test\.[^/]+$|\.(test|spec)\.[^/]+$", re.I)
BACKEND_LINES = {"memory": re.compile(r"^- Memory backend:\s*(\w+)", re.M | re.I),
                 "graph": re.compile(r"^- Graph backend:\s*(\w+)", re.M | re.I),
                 "wiki": re.compile(r"^- Wiki:\s*(.+?)\s*$", re.M | re.I)}
BACKENDS = ("server", "local", "none")
WING = re.compile(r"\bwing\b[^`\n]{0,20}`([A-Za-z0-9_.-]+)`", re.I)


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


def memory_entry(root):
    """The registered memory (mempalace) MCP entry for this user or project, or None."""
    for path in (os.path.expanduser("~/.claude.json"), os.path.join(root, ".mcp.json")):
        try:
            data = json.loads(read(path) or "{}")
        except ValueError:
            continue
        servers = dict(data.get("mcpServers") or {})
        for key, project in (data.get("projects") or {}).items():
            if os.path.normcase(os.path.abspath(key)) == os.path.normcase(os.path.abspath(root)):
                servers.update(project.get("mcpServers") or {})
        for name, entry in servers.items():
            if "mempalace" in name.lower() or name.lower() == "memory":
                return entry if isinstance(entry, dict) else {}
    return None


def detect_backend(root, flag=None):
    """(memory, graph, wiki, source). First answer wins: the flag, the declaration lines of the
    global rules, the registered MCP entries, then `local` because nothing is declared."""
    if flag:
        return flag, flag, None, "--backend"
    here = os.path.dirname(os.path.abspath(__file__))
    home = os.path.expanduser("~/.claude")
    files = sorted(glob.glob(os.path.join(home, "rules", "*.md"))) + [
        os.path.join(home, "CLAUDE.md"), os.path.join(here, "..", "..", "..", "rules", "knowledge.md")]
    for path in files:
        text = read(path)
        found = {k: rx.search(text) for k, rx in BACKEND_LINES.items()}
        if found["memory"] or found["graph"]:
            def pick(key, other):
                m = found[key] or found[other]
                v = m.group(1).lower() if m else None
                return v if v in BACKENDS else "local"
            wiki = found["wiki"].group(1) if found["wiki"] else None
            return pick("memory", "graph"), pick("graph", "memory"), wiki, path_label(path)
    entry = memory_entry(root)
    if entry is not None:
        memory = "server" if entry.get("url") else "local"
        graph = "server" if graph_server() else memory
        return memory, graph, None, "registered MCP entry"
    return "local", "local", None, "local (default, nothing declared)"


def path_label(path):
    path = os.path.normpath(path)
    home = os.path.normpath(os.path.expanduser("~"))
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def mempalace_mcp(root, backend="server"):
    for path in (os.path.expanduser("~/.claude.json"), os.path.join(root, ".mcp.json")):
        try:
            data = json.loads(read(path) or "{}")
        except ValueError:
            print(f"NOTE could not parse {path}")
            continue
        servers = dict(data.get("mcpServers") or {})
        for key, project in (data.get("projects") or {}).items():
            if os.path.normcase(os.path.abspath(key)) == os.path.normcase(os.path.abspath(root)):
                servers.update(project.get("mcpServers") or {})
        for name, entry in servers.items():
            if "mempalace" in name.lower():
                remote = isinstance(entry, dict) and entry.get("url")
                if remote:
                    return "registered (remote server)"
                return ("registered as a local server" if backend == "local"
                        else "registered as a LOCAL server (leftover: remove it)")
    if os.environ.get("MEMPALACE_URL"):
        return "NOT registered, but MEMPALACE_URL is set: connect to that server"
    return "NOT registered (a claude.ai connector is not listed here: check the session's tools)"


def graph_server():
    """True when a `graph` MCP server with a URL is registered for this user."""
    try:
        servers = json.loads(read(os.path.expanduser("~/.claude.json")) or "{}").get("mcpServers") or {}
    except ValueError:
        return False
    return bool((servers.get("graph") or {}).get("url"))


def leftovers(root, is_git, backend="server"):
    """What a local graphify left in this clone. Under the `local` backend that is the expected
    install, so nothing is a leftover (only a graphify-out/ git does not ignore is noted)."""
    found = []
    if backend == "local":
        if is_git and os.path.isdir(os.path.join(root, "graphify-out")) \
                and git(root, "check-ignore", "-q", "graphify-out/")[0] != 0:
            found.append("NOTE graphify-out/ is not git-ignored (add it to .gitignore)")
        return found
    if os.path.isdir(os.path.join(root, "graphify-out")):
        found.append("graphify-out/")
    if is_git:
        for name in ("post-commit", "post-checkout", "post-merge", "post-rewrite"):
            rc, hook = git(root, "rev-parse", "--git-path", f"hooks/{name}")
            if rc == 0 and "graphify" in read(os.path.join(root, hook)):
                found.append(f"graphify git hook {hook}")
    return found


def is_document(path):
    low = path.lower()
    name = os.path.basename(low)
    parts = low.split("/")
    if not low.endswith(DOC_EXT) or name in NOT_DOC_NAMES or name.startswith(NOT_DOC_PREFIXES):
        return False
    return ".claude" not in parts and "agents" not in parts[:-1]


def repo_kind(files):
    """(kind, documents, code files): docs when code is under 10% of code plus documents."""
    docs = [f for f in files if is_document(f)]
    code = sum(f.lower().endswith(KIND_CODE_EXT) for f in files)
    if docs and code * 10 < code + len(docs):
        kind = "docs"
    elif len(docs) < 5:
        kind = "code"
    else:
        kind = "mixed"
    return kind, docs, code


def ignored_document_folders(root):
    """Git-ignored folders holding documents: candidates for the `unversioned` roots."""
    rc, out = git(root, "ls-files", "-o", "-i", "--exclude-standard")
    folders = set()
    for f in out.splitlines() if rc == 0 else []:
        parts = f.split("/")
        if len(parts) > 1 and is_document(f) and not SKIP_DIRS.intersection(parts):
            folders.add(parts[0] + "/")
    return sorted(folders)


def doc_roots(docs):
    roots = {d.split("/")[0] + "/" if "/" in d else d for d in docs}
    return sorted(roots)


def items(root, is_git, init, missing=()):
    text = config_text(root)
    recorded = {m.group(1): m.group(2) for m in STATE_LINE.finditer(text)}
    if init:
        recorded = {k: v for k, v in recorded.items() if v != "declined"}
    out = []

    rec = recorded.get("MemPalace")
    wing = WING.search(text) if re.search("mempalace", text, re.I) else None
    if rec:
        out.append(("MemPalace", rec, ""))
    elif wing:
        out.append(("MemPalace", "record", f"enabled, wing `{wing.group(1)}`"))
    else:
        out.append(("MemPalace", "offer", "no wing named; look for an existing one first (mempalace_list_wings)"))

    rec = recorded.get("graphify")
    files = git(root, "ls-files")[1].splitlines() if is_git else []
    kind, docs, _ = repo_kind(files)
    has_code = any(f.lower().endswith(CODE_EXT) for f in files)
    detail = next((m.group(3) for m in STATE_LINE.finditer(text) if m.group(1) == "graphify"), "")
    if rec:
        out.append(("graphify", rec, ""))
    elif kind == "docs":
        out.append(("graphify", "n/a", "a documents repository: no code for the graph"))
    elif graph_server() or os.path.isdir(os.path.join(root, "graphify-out")):
        out.append(("graphify", "record", "enabled"))
    elif has_code:
        out.append(("graphify", "offer", "code the graph server can extract"))
    else:
        out.append(("graphify", "n/a", "no tracked code the graph server can extract"))

    rec = recorded.get("Docs")
    palace = next(status for name, status, _ in out if name == "MemPalace")
    if not docs or palace == "declined":
        out.append(("Docs", "n/a", "no documents" if not docs else "MemPalace declined"))
    elif rec:
        out.append(("Docs", rec, ""))
    else:
        ignored = ignored_document_folders(root) if is_git else []
        detail = f"{len(docs)} documents; roots {', '.join(f'`{r}`' for r in doc_roots(docs)[:8])}"
        if ignored:
            detail += f"; git-ignored folders holding documents (candidates for unversioned): {', '.join(f'`{r}`' for r in ignored[:10])}"
        out.append(("Docs", "offer", detail))

    rec = recorded.get("Backlog")
    found = next((p for p in ("BACKLOG.md", "docs/BACKLOG.md") if os.path.isfile(os.path.join(root, p))), None)
    backlog_detail = next((m.group(3) for m in STATE_LINE.finditer(text) if m.group(1) == "Backlog"), "")
    if rec == "declined":
        out.append(("Backlog", rec, ""))
    elif rec and "remote `" in backlog_detail:  # kept in the remote store, no file expected
        out.append(("Backlog", "enabled", "remote store"))
    elif rec and not found:
        out.append(("Backlog", "incomplete", "recorded as enabled, no BACKLOG.md found (check the recorded path)"))
    elif rec:
        out.append(("Backlog", "enabled", ""))
    elif found:
        out.append(("Backlog", "record", f"enabled, `{found}`"))
    else:
        out.append(("Backlog", "offer", "no BACKLOG.md"))
    rec = recorded.get("Tests CI")
    workflows = [f for f in files if f.startswith(".github/workflows/") and f.endswith((".yml", ".yaml"))]
    caller = next((f for f in workflows if SHARED_TESTS in read(os.path.join(root, f))), None)
    has_tests = any(TEST_PATH.search(f) or os.path.basename(f) in TEST_MARKERS for f in files)
    if rec:
        out.append(("Tests CI", rec, ""))
    elif caller:
        out.append(("Tests CI", "record", f"enabled (`{caller}`)"))
    elif has_tests:
        out.append(("Tests CI", "offer", "tests found, no caller of the shared test workflow"))
    else:
        out.append(("Tests CI", "n/a", "no tests found; never invent a test command"))
    # A tool this session lacks makes its item unavailable, whatever the project recorded,
    # except a declined item, which stays declined.
    gone = {"mempalace": "MemPalace", "graphify": "graphify"}
    unavailable = {gone[m] for m in missing if m in gone}
    return [(name, "unavailable", "no tools in this session; the recorded choice stays")
            if name in unavailable and status not in ("declined", "n/a") else (name, status, detail)
            for name, status, detail in out]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--backend", choices=BACKENDS, help="knowledge backend; default: read the declaration")
    ap.add_argument("--missing", default="", help="comma list: mempalace, graphify")
    a = ap.parse_args()
    missing = [m.strip().lower() for m in a.missing.split(",") if m.strip()]
    bad = [m for m in missing if m not in ("mempalace", "graphify")]
    if bad:
        sys.exit(f"--missing: unknown item(s) {', '.join(bad)}; use mempalace, graphify")
    rc, top = git(a.root, "rev-parse", "--show-toplevel")
    is_git = rc == 0
    root = top if is_git else os.path.abspath(a.root)
    if not is_git:
        print("NOTE not a git repository")
    memory, graph_backend, wiki, source = detect_backend(root, a.backend)
    print(f"backend: memory={memory} graph={graph_backend} ({source})")
    if wiki:
        print(f"wiki: {wiki}")
    files = git(root, "ls-files")[1].splitlines() if is_git else []
    kind, docs, code = repo_kind(files)
    print(f"kind: {kind} ({len(docs)} documents, {code} code files)")
    for name, status, detail in items(root, is_git, a.init, missing):
        print(f"{name}: {status}" + (f" ({detail})" if detail else ""))
    for item in leftovers(root, is_git, graph_backend):
        print(item if item.startswith("NOTE") else f"leftover: {item}")
    graph = "registered" if graph_server() else "NOT registered (check the session's tools)"
    print(f"servers: mempalace MCP {mempalace_mcp(root, memory)}; graph MCP {graph}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
