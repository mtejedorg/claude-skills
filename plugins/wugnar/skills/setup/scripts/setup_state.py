"""Read-only: what is set up in this project?

    python -I setup_state.py --root . [--init] [--missing mempalace,graphify]

One line per item (MemPalace, graphify, Backlog, Tests CI; a Backlog recorded as remote needs
no file; Tests CI is the caller of the shared reusable test workflow):
  enabled | declined   recorded in the project's CLAUDE.md, nothing to ask
  record               already in use but not recorded: write it down, do not ask
  offer                missing: ask the user
  incomplete           in use, a part is missing: offer only that part
  n/a                  does not apply (not recorded, not asked; Tests CI: no tests found)
  unavailable          this session has no tools for it (--missing): skip it, offer and
                       set up nothing; the project's recorded choice stays as it is
Then one `leftover:` line per thing a local MemPalace or graphify left behind, and which of the
two servers are registered for this user.

--init treats declined items as not asked. --missing names the items whose tools this session
lacks (no `mempalace_*` tools; no `graph` tools); the caller knows its
tools, this script cannot see claude.ai connectors. It never writes anything.
"""
import argparse
import json
import os
import re
import subprocess
import sys

# source extensions the graph server can extract structure from
CODE_EXT = (".cs", ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt", ".cpp", ".c", ".h")
CONFIG_FILES = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "CLAUDE.local.md")
STATE_LINE = re.compile(r"^- (MemPalace|graphify|Backlog|Tests CI): (enabled|declined)\b(.*)$", re.M)
# the shared reusable test workflow a repository's caller file points at
SHARED_TESTS = "mtejedorg/claude-skills/.github/workflows/tests.yml"
TEST_MARKERS = ("pytest.ini", "tox.ini", "conftest.py", "noxfile.py")
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec)(/|$)|(^|/)test_[^/]+$|_test\.[^/]+$|\.(test|spec)\.[^/]+$", re.I)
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


def mempalace_mcp(root):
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
                return "registered (remote server)" if remote else "registered as a LOCAL server (leftover: remove it)"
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


def leftovers(root, is_git):
    """What a local graphify left in this clone."""
    found = []
    if os.path.isdir(os.path.join(root, "graphify-out")):
        found.append("graphify-out/")
    if is_git:
        for name in ("post-commit", "post-checkout", "post-merge", "post-rewrite"):
            rc, hook = git(root, "rev-parse", "--git-path", f"hooks/{name}")
            if rc == 0 and "graphify" in read(os.path.join(root, hook)):
                found.append(f"graphify git hook {hook}")
    return found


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
    has_code = any(f.lower().endswith(CODE_EXT) for f in files)
    detail = next((m.group(3) for m in STATE_LINE.finditer(text) if m.group(1) == "graphify"), "")
    if rec:
        out.append(("graphify", rec, ""))
    elif graph_server() or os.path.isdir(os.path.join(root, "graphify-out")):
        out.append(("graphify", "record", "enabled (server)"))
    elif has_code:
        out.append(("graphify", "offer", "code the graph server can extract"))
    else:
        out.append(("graphify", "n/a", "no tracked code the graph server can extract"))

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
    for name, status, detail in items(root, is_git, a.init, missing):
        print(f"{name}: {status}" + (f" ({detail})" if detail else ""))
    for item in leftovers(root, is_git):
        print(f"leftover: {item}")
    graph = "registered" if graph_server() else "NOT registered (check the session's tools)"
    print(f"servers: mempalace MCP {mempalace_mcp(root)}; graph MCP {graph}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
