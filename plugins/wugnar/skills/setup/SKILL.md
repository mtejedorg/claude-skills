---
name: setup
description: Set up a project for the way I work with Claude Code, or check that it is set up correctly - MemPalace, graphify, the backlog and the shared agents. Use it for "/setup", "set up this project", "is this project configured?", "are the agents well configured?", "why is the old code-architect still being used?", turning on something declined before, or after creating a new project.
argument-hint: "[check | init] [project path]"
---

# setup

Run both checks first. They are read-only. `<skill>` is the folder of this file.

```bash
python -I "<skill>/scripts/setup_state.py" --root <project>   # add --init with `init`
python "<skill>/scripts/agents_check.py" <project>            # only if it has .claude/
```

| Mode | Does |
|---|---|
| no argument | Report, ask about what is missing, set up what gets a yes |
| `check` | Report only, change nothing |
| `init` | As no argument, and declined items are asked again |

`setup_state.py` lines: `offer` and `incomplete` are asked, `record` is written down without
asking, `declined` is left alone. `agents_check.py` lines: `FAIL` means a shared agent will
not work as intended, `WARN` is worth a look.

## Ask

1. Ask once for all missing items together (`AskUserQuestion`, multi-select, one option per
   item), saying what each does. An item left unselected in an answered question is declined.
2. If a tool is missing, name its install commands in the option, so the yes covers them.
3. No one to answer (unattended run, question dismissed): record nothing, install nothing.

| Item | What it gives |
|---|---|
| MemPalace | Decisions and lessons kept and searchable in later sessions |
| graphify | A code graph for structure questions, rebuilt by a git hook, no LLM |
| Backlog | One file of open work that any agent can read |
| Shared agents | A role defined once; the project only adds a facts file |

## Record

In the project's `CLAUDE.md` (create the file or the section if missing; add lines, keep every
other rule). One line per answered item, exactly in this form, because the scripts read it:

```markdown
## Housekeeping
- MemPalace: enabled, wing `name`
- graphify: declined (YYYY-MM-DD)
- Backlog: enabled, `docs/BACKLOG.md`
- Test command: <command, if the project has one>
- Push: <policy, only if the user states one>
```

An `n/a` item gets no line. When a declined item is turned on, replace its line.

## Set up

Never reinstall or re-register a tool the script reports as present. Run install commands only
after a yes. If a command fails, report it, leave the item unrecorded and carry on.

**MemPalace**

There is one memory, shared by every machine and cloud session. Find it before installing
anything:

1. The `mempalace_*` tools are already available (MCP server or claude.ai connector): nothing
   to install or register. Go to the wing.
2. The user has a memory server (their global `CLAUDE.md` says so, or `MEMPALACE_URL` is set):
   connect to it, and install no local MemPalace, which would split the memory in two.
   - PC: give the user this command to run themselves, so the token never enters the chat:
     `claude mcp add --scope user --transport http mempalace <url> --header "Authorization: Bearer <token>"`
   - Cloud: the user adds a custom connector on claude.ai with that URL and header. Without a
     connector, set `MEMPALACE_URL` and `MEMPALACE_TOKEN` in the cloud environment, allow the
     host in its network access, and commit a `.mcp.json` whose `url` and `headers` read
     `${MEMPALACE_URL}` and `Bearer ${MEMPALACE_TOKEN}`.
3. Neither: a local one. Not installed: `uv tool install mempalace` (no `uv`:
   `pip install mempalace`). Then `claude mcp add --scope user mempalace -- mempalace-mcp`.

Never write a server's address or token into a skill, a project file or a reply.
New tools appear in the next session: record the wing now, file the first drawers then.

- Wing: reuse the one that already holds this project's drawers (`mempalace_list_wings`);
  otherwise the project name in lower case with underscores, which is how the server stores it.
- Never `mempalace mine`, never install its hooks: the only hooks of a project are
  graphify's git hooks.

**graphify**
- Not installed: `uv tool install graphifyy` (no `uv`: `pip install graphifyy`), then
  `graphify install --platform claude`.
- Use `graphify` or `python -m graphify`, whichever the script reported.
- Add `graphify-out/` to `.gitignore` (leave it alone if the graph is already tracked).
- `graphify update .` (code only, no LLM; about two minutes on a large project).
- `graphify hook install` (per clone, in `.git/hooks`).
- Graph server (the user's memory server also serves graphs): then this section is the whole
  setup, the same on a PC and in the cloud. Install nothing and add no hook: the server finds
  public repositories on GitHub by itself (a private one needs the server owner to give it read
  access first) and rebuilds each graph as commits are pushed, the default
  branch as the base and one graph per other branch. Query through the `graph` connector:
  `project_path` = `/data/graphs/<project>` or `/data/graphs/<project>@<branch>` (`/` in a
  branch name becomes `__`; fall back to the first if the branch has none yet). Always pass
  `project_path`. The graph lags behind the work: `graph_stats` names the commit it was built
  from, and what changed after it (unpushed commits above all) is read from the code. The tools
  that need the sources or `gh` (`get_section`, `list_prs`, `triage_prs`, `get_pr_impact`) do
  not work on the server. The steps above are for a user without such a server. Record it as
  `- graphify: enabled (server)`, so that a clone without a local graph does not count as
  incomplete.

**Backlog**
- `python "<skill>/../backlog/bk.py" init`, then record the path it printed.

**Shared agents**
1. **Facts files.** Each shared role reads `.claude/facts/<role>.md`; the architect's is
   `architect.md` and is the only required one. Write what is missing from the project's
   CLAUDE.md, its agents and its docs (`assets/architect.template.md` for the architect).
   Facts only: paths, rules, commands, numbers. How a role works belongs to the shared agent.
2. **Shadowing agent.** A project agent with a shared agent's name wins over it. First move
   anything project-specific it still holds into the facts file, show what would be dropped,
   and delete it only after the user agrees.
3. **Routing.** Update the project's routing table so it names the shared agent.
4. **Cloud.** The cloud only sees committed files. If `.claude/` is ignored, say so and ask
   before un-ignoring: in a public repository that publishes the facts file.

## Finish

Run the checks again and report the result. Never commit or push unless asked.
