"""Read-only, no-LLM check: do the file paths and commit hashes named in a MemPalace wing still exist in the repo?

Usage: python pointer_check.py --wing <wing> --repo <repo root> [--out report.txt]

Reads the memory server when one is configured (see remote_server), otherwise the local palace.

Lists drawers (never edits them) with a pointer that no longer resolves, so a human or a curation agent can
update or invalidate them. A path counts as found if it exists relative to the repo root or if any tracked file
ends with it; a hash counts as found if `git cat-file -e` knows it. Drawers older than the path are not judged:
a missing pointer is a prompt to look, not proof the drawer is wrong.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

PATH_RE = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.(?:cs|md|asset|py|ps1|sh|json|uxml|uss|unity|prefab|asmdef|asmref|html|txt))\b")
HASH_RE = re.compile(r"(?:commit[s]?|commit hash|@|\()\s*`?([0-9a-f]{7,10})\b", re.I)


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.returncode, r.stdout


def remote_server():
    """(url, headers) of the memory server, or None when MemPalace is local.

    Environment (cloud): MEMPALACE_URL and MEMPALACE_TOKEN. Otherwise the HTTP `mempalace`
    server registered in ~/.claude.json (PC). Neither value is ever printed.
    """
    url, token = os.environ.get("MEMPALACE_URL"), os.environ.get("MEMPALACE_TOKEN")
    if url and token:
        return url, {"Authorization": f"Bearer {token}"}
    try:
        config = json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entry = (config.get("mcpServers") or {}).get("mempalace") or {}
    return (entry["url"], dict(entry.get("headers") or {})) if entry.get("url") else None


def remote_tools(url, headers):
    """A function that calls one MCP tool over streamable HTTP and returns its JSON result."""
    headers = {**headers, "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    calls = [0]

    def post(method, params, notification=False):
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            calls[0] += 1
            message["id"] = calls[0]
        request = urllib.request.Request(url, json.dumps(message).encode(), headers)
        with urllib.request.urlopen(request, timeout=60) as response:
            session = response.headers.get("Mcp-Session-Id")
            if session:
                headers["Mcp-Session-Id"] = session
            body = response.read().decode("utf-8")
        if notification:
            return None
        if body.lstrip().startswith(("event:", "data:")):
            body = [line[5:] for line in body.splitlines() if line.startswith("data:")][-1]
        reply = json.loads(body)
        if "error" in reply:
            raise RuntimeError(reply["error"].get("message"))
        return reply["result"]

    post("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                        "clientInfo": {"name": "pointer_check", "version": "1"}})
    post("notifications/initialized", {}, notification=True)

    def call(name, **arguments):
        result = post("tools/call", {"name": name, "arguments": arguments})
        return json.loads(result["content"][0]["text"])

    return call


def drawer_tools():
    server = remote_server()
    if not server:
        from mempalace.mcp_server import tool_get_drawer, tool_list_drawers  # read-only
        return tool_list_drawers, tool_get_drawer
    call = remote_tools(*server)
    return (lambda **a: call("mempalace_list_drawers", **a),
            lambda drawer_id: call("mempalace_get_drawer", drawer_id=drawer_id))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wing", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    repo = Path(a.repo)
    _, tracked = git(repo, "ls-files")
    tracked = tracked.splitlines()
    try:
        tool_list_drawers, tool_get_drawer = drawer_tools()
    except (OSError, ImportError, RuntimeError, ValueError) as error:
        sys.exit(f"ERROR: memory not reachable ({type(error).__name__}: {error}); nothing checked")

    drawers, offset = [], 0
    while True:
        page = tool_list_drawers(wing=a.wing, limit=100, offset=offset)
        if "error" in page:
            print("ERROR:", page["error"])
            sys.exit(2)
        items = page.get("drawers") or []
        drawers += items
        if len(items) < 100:
            break
        offset += 100

    lines, bad = [], 0
    for d in drawers:
        did = d.get("drawer_id") or d.get("id")
        full = tool_get_drawer(did)  # the listing only has a truncated preview
        text = full.get("content") or ""
        if not text:
            lines.append(f"{did}: EMPTY/UNREADABLE content, not checked")
            continue
        misses = []
        for p in set(PATH_RE.findall(text)):
            if p.startswith(("com.", "docs.", "persistentDataPath")) or "/" not in p and p.endswith((".unity", ".md")) and p.count(".") > 1:
                continue  # package names and runtime paths, not repo files
            if (repo / p).exists() or any(t == p or t.endswith("/" + p) for t in tracked):
                continue
            if "/" not in p and any(t.rsplit("/", 1)[-1] == p for t in tracked):
                continue
            misses.append(("path", p))
        for h in set(HASH_RE.findall(text)):
            if h.isdigit():
                continue  # a number such as a build number, not a commit
            if git(repo, "cat-file", "-e", h + "^{commit}")[0] != 0:
                misses.append(("hash", h))
        if misses:
            bad += 1
            lines.append(f"{did}: " + ", ".join(f"{k} {v}" for k, v in sorted(misses)))
    report = [f"pointer check wing={a.wing} drawers={len(drawers)} with-unresolved-pointers={bad}"] + lines
    out = "\n".join(report)
    print(out)
    if a.out:
        Path(a.out).write_text(out + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
