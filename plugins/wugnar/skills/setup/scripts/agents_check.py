"""Check that a project is wired to the shared agents and to the skills that read project facts.
Usage: python agents_check.py [project] [--kind docs]
(--kind docs: a documents repository, a missing architect.md is INFO, not FAIL)"""
import json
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


def skill_facts() -> dict[str, Path]:
    """Facts files the skills ask for: skills/<skill>/assets/facts.template.md -> <skill>.md and
    skills/<skill>/<part>/assets/facts.template.md -> <skill>-<part>.md."""
    skills = Path(__file__).resolve().parents[2]
    found = {}
    for template in sorted(skills.glob("*/assets/facts.template.md")):
        found[template.parents[1].name] = template
    for template in sorted(skills.glob("*/*/assets/facts.template.md")):
        found[f"{template.parents[2].name}-{template.parents[1].name}"] = template
    return found


def section_headings(path: Path) -> list[str]:
    return re.findall(r"^##\s+(.+?)\s*$", path.read_text(encoding="utf-8", errors="replace"), re.M)


def git_ok(root: Path, *args: str) -> bool:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True).returncode == 0


def check(root: Path, roles: set[str] | None = None, skills: dict[str, Path] | None = None, kind: str = "") -> list[tuple[str, str]]:
    results = []
    add = lambda level, text: results.append((level, text))
    claude = root / ".claude"
    roles = shared_roles() if roles is None else roles
    if not roles:
        add("WARN", "no shared agents found, so shadowing and facts files were not checked")
    architect = claude / "facts" / "architect.md"
    if not architect.exists():
        add("INFO" if kind == "docs" else "FAIL", f"{ARCHITECT}: .claude/facts/architect.md is missing")
    else:
        headings = " ".join(re.findall(r"^#+\s*(.+)$", architect.read_text(encoding="utf-8"), re.M)).lower()
        for heading, needed in REQUIRED_HEADINGS.items():
            if heading not in headings:
                add("FAIL" if needed else "WARN", f".claude/facts/architect.md: no '{heading}' section")
    skills = skill_facts() if skills is None else skills
    for name, template in skills.items():
        facts = claude / "facts" / f"{name}.md"
        if not facts.exists():
            add("INFO", f"{name}: no .claude/facts/{name}.md (optional; create it from {template.relative_to(template.parents[3])} when the project wants it)")
            continue
        have = {h.lower() for h in section_headings(facts)}
        for heading in section_headings(template):
            if heading.lower() not in have:
                add("FAIL", f".claude/facts/{name}.md: no '{heading}' section (the skill reads it; write 'none' if it does not apply)")
        if (template.parent / "checks.template.json").exists():
            checks = claude / "facts" / name / "checks.json"
            try:
                json.loads(checks.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                add("FAIL", f".claude/facts/{name}/checks.json: {'missing' if isinstance(e, OSError) else 'not valid JSON'}")
    known = {FACTS_NAME.get(role, role) for role in roles} | set(skills)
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
    args = sys.argv[1:]
    kind = ""
    if "--kind" in args:
        i = args.index("--kind")
        kind = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
    root = Path(args[0] if args else ".").resolve()
    if not (root / ".claude").is_dir():
        sys.exit(f"{root}: no .claude folder")
    results = check(root, kind=kind)
    for level, text in results:
        print(f"{level}  {text}")
    failed = sum(level == "FAIL" for level, _ in results)
    warned = sum(level == "WARN" for level, _ in results)
    print(f"{root.name}: {failed} failures, {warned} warnings")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
