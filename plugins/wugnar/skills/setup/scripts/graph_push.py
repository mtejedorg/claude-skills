"""Copy this project's graphify graph, as it is, to the server that serves graphs.

    python graph_push.py --root . [--name <project>] [--install-hook]

--install-hook writes a git pre-push hook that runs this after every push, by when the
graph hooks have long rebuilt the graph. It never blocks a push.

The graph is never rebuilt, so what the server answers is what the clone holds, semantic
nodes included. The server is GRAPH_SERVER (an ssh target), or else root@<first label of
the host of the configured memory server>. Nothing about the server is printed or stored.
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "housekeeping" / "scripts"))
from pointer_check import remote_server  # noqa: E402

GRAPHS = "/data/graphs"
OPTIONAL = (".graphify_labels.json", "GRAPH_REPORT.md")
MARKER = "# graph-push"


def ssh_target():
    if os.environ.get("GRAPH_SERVER"):
        return os.environ["GRAPH_SERVER"]
    server = remote_server()
    host = urlsplit(server[0]).hostname if server else None
    return f"root@{host.split('.')[0]}" if host else None


def project_name(root):
    return re.sub(r"[^a-z0-9_]+", "_", Path(root).resolve().name.lower()).strip("_")


def install_hook(root, name):
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)

    hooks = git("rev-parse", "--git-path", "hooks")
    if hooks.returncode:
        sys.exit("graph_push: not a git repository, no hook installed")
    hook = Path(root) / hooks.stdout.strip() / "pre-push"
    if git("ls-files", "--error-unmatch", str(hook.resolve())).returncode == 0:
        sys.exit(f"graph_push: {hook} is committed; add the call by hand if you want it there")
    text = hook.read_text(encoding="utf-8") if hook.exists() else "#!/bin/sh\n"
    if MARKER in text:
        print("HOOK already installed")
        return
    script = Path(__file__).resolve().as_posix()
    block = (f'{MARKER}: upload the code graph; never blocks the push\n'
             f'python "{script}" --root . --name {name} </dev/null || echo "graph not uploaded" >&2\n')
    first, _, rest = text.partition("\n")
    hook.parent.mkdir(parents=True, exist_ok=True)
    # first after the shebang, so that an `exit` further down cannot skip it
    hook.write_text(f"{first}\n{block}{rest}", encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    top = Path(git("rev-parse", "--show-toplevel").stdout.strip()).resolve()
    where = hook.resolve().relative_to(top).as_posix() if hook.resolve().is_relative_to(top) else ""
    if where and not where.startswith(".git/"):
        # a versioned hooks folder: the hook names a local path, so keep it out of commits
        exclude = top / git("rev-parse", "--git-path", "info/exclude").stdout.strip()
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a", encoding="utf-8") as f:
            f.write(f"\n/{where}\n")
    print(f"HOOK installed: {hook}")


def bundle(folder):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tar:
        for name in ("graph.json", *OPTIONAL):
            if (folder / name).is_file():
                tar.add(folder / name, arcname=name)
    return data.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--name")
    ap.add_argument("--install-hook", action="store_true")
    a = ap.parse_args()
    name = a.name or project_name(a.root)
    if not re.fullmatch(r"[a-z0-9_-]+", name):
        sys.exit(f"graph_push: '{name}' is not a usable project name")
    if a.install_hook:
        install_hook(a.root, name)
        return
    graph = Path(a.root) / "graphify-out" / "graph.json"
    if not graph.is_file():
        print("PUSH skipped: no graphify-out/graph.json")
        return
    target = ssh_target()
    if not target:
        print("PUSH skipped: no graph server configured")
        return
    nodes = len(json.loads(graph.read_text(encoding="utf-8"))["nodes"])  # never send a half-written graph
    folder = f"{GRAPHS}/{name}/graphify-out"
    remote = (f"set -e; install -d -m 700 {folder} {folder}.new; "
              f"tar -xzf - -C {folder}.new; chown -R --reference={GRAPHS} {folder}.new; "
              f"mv {folder}.new/* {folder}.new/.[!.]* {folder}/ 2>/dev/null || true; rmdir {folder}.new; "
              f"chown -R --reference={GRAPHS} {GRAPHS}/{name}")
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", target, remote],
                       input=bundle(graph.parent), capture_output=True, timeout=600)
    if r.returncode:
        sys.exit(f"PUSH failed (ssh exit {r.returncode}); the server keeps the previous graph")
    print(f"PUSH done: '{name}', {nodes} nodes; query it with project_path {GRAPHS}/{name}")


if __name__ == "__main__":
    main()
