# claude-skills

By Wugnar.

The agents and skills I use with [Claude Code](https://claude.com/claude-code) across my
projects, packaged as a plugin marketplace.

## One role, many projects

An agent here describes **how a role works**: what it does, which model it runs on and how
it reports. What is specific to a codebase stays in that codebase, in a short facts file
the agent reads first. Changing the way a role works is one edit here, not one per project.

| Agent | Role | Project facts file |
|---|---|---|
| `wugnar:code-architect` | Plans, delegates and reviews against the architecture | `.claude/architect.md` |

## Skills

| Skill | What it does |
|---|---|
| [`backlog`](plugins/wugnar/skills/backlog) | A per-project backlog in one markdown file that any agent can read. One script does the file work, so each operation costs one tool call. Ships with its [evals](plugins/wugnar/skills/backlog/evals). |

## Install

```
/plugin marketplace add mtejedorg/claude-skills
/plugin install wugnar@claude-skills
```

Or copy a single skill, with no plugin:

```bash
git clone --depth 1 https://github.com/mtejedorg/claude-skills /tmp/claude-skills
mkdir -p ~/.claude/skills && cp -r /tmp/claude-skills/plugins/wugnar/skills/backlog ~/.claude/skills/
```
