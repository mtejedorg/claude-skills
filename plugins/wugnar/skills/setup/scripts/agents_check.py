"""Check that a project is wired to the shared agents. Usage: python agents_check.py [project]"""
import re
import subprocess
import sys
from pathlib import Path

# Every shared role reads .claude/facts/<role>.md; only the architect's file is required.
ARCHITECT = "code-architect"
FACTS_NAME = {ARCHITECT: "architect"}
REQUIRED_HEADINGS = {"specialists": True, "review": True, "wrap-up": False}


def shared_roles() -> set[str]:
    """The user's agents, or in the cloud the ones shipped next to this skill."""
    for folder in (Path.home() / ".claude" / "agents", Path(__file__).resolve().parents[3] / "agents"):
        found = {p.stem for p in folder.glob("*.md")}
        if found:
            return found
    return set()


def git_ok(root: Path, *args: str) -> bool:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True).returncode == 0


def check(root: Path, roles: set[str] | None = None) -> list[tuple[str, str]]:
    results = []
    add = lambda level, text: results.append((level, text))
    claude = root / ".claude"
    roles = shared_roles() if roles is None else roles
    if not roles:
        add("WARN", "no shared agents found, so shadowing and facts files were not checked")
    architect = claude / "facts" / "architect.md"
    if not architect.exists():
        add("FAIL", f"{ARCHITECT}: .claude/facts/architect.md is missing")
    else:
        headings = " ".join(re.findall(r"^#+\s*(.+)$", architect.read_text(encoding="utf-8"), re.M)).lower()
        for heading, needed in REQUIRED_HEADINGS.items():
            if heading not in headings:
                add("FAIL" if needed else "WARN", f".claude/facts/architect.md: no '{heading}' section")
    known = {FACTS_NAME.get(role, role) for role in roles}
    for facts in sorted((claude / "facts").glob("*.md")):
        relative = f".claude/facts/{facts.name}"
        if roles and facts.stem not in known:
            add("WARN", f"{relative}: no shared agent reads it")
        if not git_ok(root, "ls-files", "--error-unmatch", relative):
            why = "ignored by git" if git_ok(root, "check-ignore", "-q", relative) else "not committed"
            add("WARN", f"{relative}: {why}, so cloud sessions will not see it")
    for agent in sorted((claude / "agents").glob("*.md")):
        if agent.stem in roles:
            add("FAIL", f"{agent.stem}: .claude/agents/{agent.name} shadows the shared agent")
        parts = agent.read_text(encoding="utf-8", errors="replace").split("---")
        if len(parts) < 3 or not re.search(r"^model:\s*\S", parts[1], re.M):
            add("WARN", f".claude/agents/{agent.name}: no model, it would inherit the session's")
    return results


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not (root / ".claude").is_dir():
        sys.exit(f"{root}: no .claude folder")
    results = check(root)
    for level, text in results:
        print(f"{level}  {text}")
    failed = sum(level == "FAIL" for level, _ in results)
    print(f"{root.name}: {failed} failures, {len(results) - failed} warnings")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
