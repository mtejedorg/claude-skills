"""Read-only: what is set up in this project?

    python -I setup_state.py --root . [--init] [--missing mempalace,graphify]

One line per item (MemPalace, graphify, Backlog):
  enabled | declined   recorded in the project's CLAUDE.md, nothing to ask
  record               already in use but not recorded: write it down, do not ask
  offer                missing: ask the user
  incomplete           in use, a part is missing: offer only that part
  n/a                  does not apply (not recorded, not asked)
  unavailable          this session has no tools for it (--missing): skip it, offer and
                       install nothing; the project's recorded choice stays as it is
Then the tool install state.

--init treats declined items as not asked. --missing names the items whose tools this session
lacks (no `mempalace_*` tools; no `graph` tools and no graphify install); the caller knows its
tools, this script cannot see claude.ai connectors. It never writes anything.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "housekeeping", "scripts"))
from graph_state import CODE_EXT  # noqa: E402

CONFIG_FILES = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "CLAUDE.local.md")
STATE_LINE = re.compile(r"^- (MemPalace|graphify|Backlog): (enabled|declined)\b(.*)$", re.M)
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


def installed(module):
    exe = shutil.which(module)
    if exe:
        return f"installed (`{module}`)"
    if importlib.util.find_spec(module):
        return f"installed (`python -m {module}`)"
    # -I hides the user site-packages, so ask a plain interpreter too
    r = subprocess.run([sys.executable, "-c", f"import importlib.util,sys;sys.exit(not importlib.util.find_spec('{module}'))"],
                       capture_output=True, cwd=os.path.expanduser("~"))
    return f"installed (`python -m {module}`)" if r.returncode == 0 else "NOT installed"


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
                return "registered (remote server, no local install needed)" if remote else "registered"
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


def graph_parts(root, is_git):
    """Missing parts of a graph that exists or is recorded as enabled."""
    missing = []
    if not os.path.isfile(os.path.join(root, "graphify-out", "graph.json")):
        missing.append("graph")
    if is_git:
        rc, hook = git(root, "rev-parse", "--git-path", "hooks/post-commit")
        if rc == 0 and "graphify" not in read(os.path.join(root, hook)):
            missing.append("git hook")
        tracked = git(root, "ls-files", "graphify-out")[1]
        if not tracked and git(root, "check-ignore", "-q", "graphify-out/graph.json")[0] != 0:
            missing.append(".gitignore entry")
    return missing


def items(root, is_git, init, missing=()):
    text = config_text(root)
    recorded = {m.group(1): m.group(2) for m in STATE_LINE.finditer(text)}
    if init:
        recorded = {k: v for k, v in recorded.items() if v != "declined"}
    out = []
    # In a cloud session nothing installed survives the container, so the graph can only be
    # the server's (the `graph` connector): never ask for a local graph, hook or ignore entry.
    cloud = bool(os.environ.get("CLAUDE_CODE_REMOTE"))

    rec = recorded.get("MemPalace")
    wing = WING.search(text) if re.search("mempalace", text, re.I) else None
    if rec:
        out.append(("MemPalace", rec, ""))
    elif wing:
        out.append(("MemPalace", "record", f"enabled, wing `{wing.group(1)}`"))
    else:
        out.append(("MemPalace", "offer", "no wing named; look for an existing one first (mempalace_list_wings)"))

    rec = recorded.get("graphify")
    has_graph = os.path.isfile(os.path.join(root, "graphify-out", "graph.json"))
    files = git(root, "ls-files")[1].splitlines() if is_git else []
    has_code = any(f.lower().endswith(CODE_EXT) for f in files)
    detail = next((m.group(3) for m in STATE_LINE.finditer(text) if m.group(1) == "graphify"), "")
    if rec == "declined":
        out.append(("graphify", rec, ""))
    elif (rec and "server" in detail) or graph_server() or (cloud and rec):
        # a graph server builds from GitHub: the clone needs no graph, hook or ignore entry
        out.append(("graphify", "enabled" if rec else "record", "" if rec else "enabled, server"))
    elif rec or has_graph:
        missing = graph_parts(root, is_git)
        if missing:
            out.append(("graphify", "incomplete", "missing: " + ", ".join(missing)))
        else:
            out.append(("graphify", "enabled" if rec else "record", "" if rec else "enabled"))
    elif has_code:
        out.append(("graphify", "offer", "code graphify can extract"))
    else:
        out.append(("graphify", "n/a", "no tracked code graphify can extract"))

    rec = recorded.get("Backlog")
    found = next((p for p in ("BACKLOG.md", "docs/BACKLOG.md") if os.path.isfile(os.path.join(root, p))), None)
    if rec == "declined":
        out.append(("Backlog", rec, ""))
    elif rec and not found:
        out.append(("Backlog", "incomplete", "recorded as enabled, no BACKLOG.md found (check the recorded path)"))
    elif rec:
        out.append(("Backlog", "enabled", ""))
    elif found:
        out.append(("Backlog", "record", f"enabled, `{found}`"))
    else:
        out.append(("Backlog", "offer", "no BACKLOG.md"))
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
    print(f"tools: graphify {installed('graphify')}; mempalace {installed('mempalace')}; "
          f"mempalace MCP {mempalace_mcp(root)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
