"""Read-only: does the graphify graph need an update? Prints one VERDICT line.

    python -I graph_state.py --root .

Verdicts:
  no-graph        no graphify-out/graph.json: nothing to flag
  not-covered     the graph has no nodes for this project's source files (no extractor for the
                  language, e.g. GDScript): code changes never warrant an update
  leftover        most code files the graph names no longer exist: report it, do not flag an
                  update (rebuild or delete is the user's decision)
  fresh           no structural change since the graph was built
  stale           source files were added, deleted or renamed (or build files changed) since
                  the build: flag `/graphify . --update`
  unknown-build   graph.json carries no build commit: flag an update only if this session
                  added, deleted or moved source files

It never runs graphify and never writes anything.
"""
import argparse
import collections
import datetime
import json
import os
import subprocess
import sys

# source extensions graphify can extract structure from, and build files that change the shape
CODE_EXT = (".cs", ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt", ".cpp", ".c", ".h")
NO_EXTRACTOR = (".gd", ".tscn", ".tres", ".gdshader", ".unity", ".prefab", ".asset")
BUILD_FILES = (".asmdef", ".asmref", ".csproj", ".sln")


def git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    gp = os.path.join(a.root, "graphify-out", "graph.json")
    if not os.path.exists(gp):
        print("VERDICT no-graph: graphify-out/graph.json does not exist")
        return
    g = json.load(open(gp, encoding="utf-8"))
    nodes = g["nodes"]
    built = g.get("built_at_commit")
    dated = datetime.date.fromtimestamp(os.path.getmtime(gp))
    exts = collections.Counter(os.path.splitext(n.get("source_file") or "")[1].lower() for n in nodes)
    covered = [e for e in CODE_EXT if exts.get(e)]
    print(f"graph: {len(nodes)} nodes, built_at_commit {built}, file dated {dated}, "
          f"code extensions with nodes: {covered or 'none'}")

    tracked = collections.Counter(os.path.splitext(f)[1].lower() for f in git(a.root, "ls-files").splitlines())
    main_src = max(CODE_EXT + NO_EXTRACTOR[:1], key=lambda e: tracked.get(e, 0))
    if not covered:
        print(f"VERDICT not-covered: the project's main source type is {main_src} and the graph has no code "
              "nodes; do not flag an update for code changes")
        return
    code_files = {(n.get("source_file") or "").replace("\\", "/") for n in nodes
                  if (n.get("source_file") or "").lower().endswith(tuple(covered))}
    gone = [f for f in code_files if not os.path.exists(os.path.join(a.root, f))]
    if code_files and len(gone) > len(code_files) * 0.5:
        print(f"VERDICT leftover: {len(gone)} of the graph's {len(code_files)} code files no longer exist; "
              "the graph describes an older project. Do not flag an update; tell the user it needs a "
              "rebuild or deletion (their decision)")
        return
    if main_src in NO_EXTRACTOR:
        print(f"NOTE the project's main source type is {main_src}, which graphify cannot extract; "
              f"the verdict below is only about {covered}")

    if not built:
        print("VERDICT unknown-build: no built_at_commit in graph.json")
        return
    if not git(a.root, "cat-file", "-t", built).strip():
        print(f"VERDICT unknown-build: build commit {built} is not in this repository's history")
        return
    behind = git(a.root, "rev-list", "--count", f"{built}..HEAD").strip()
    pats = ["*" + e for e in covered] + ["*" + e for e in BUILD_FILES]
    ch = git(a.root, "diff", "--name-status", "-M", built, "HEAD", "--", *pats).splitlines()
    struct = [l for l in ch if l[:1] in "ADR" or l.endswith(BUILD_FILES)]
    untracked = [l[3:] for l in git(a.root, "status", "--short").splitlines()
                 if l.startswith("??") and l.endswith(tuple(covered))]
    print(f"since build: {behind} commits, {len(ch)} covered files changed, {len(struct)} structural "
          "(added/deleted/renamed or build files)")
    for l in struct[:12]:
        print("   ", l)
    if len(struct) > 12:
        print(f"    ... and {len(struct) - 12} more")
    if untracked:
        print(f"NOTE {len(untracked)} untracked source files (not committed, so not in any update yet)")
    if struct:
        print(f"VERDICT stale: {len(struct)} structural changes since {built[:8]} -> flag `/graphify . --update`")
    else:
        print("VERDICT fresh: edits inside existing files only; no update needed")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
