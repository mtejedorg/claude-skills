#!/usr/bin/env python3
"""bk.py - per-project backlog helper. One markdown file, one line per item, stdlib only.

Item line:  - [ ] BL-012 P1 bug | Title - detail (refs: path:line) [+2026-10-29]
Closed:     - [x] BL-012 P1 bug | Title ... [+2026-10-29] [done 2026-10-30 note]

Held work (any unfinished item): [?] needs decision (`decide 12 "question"`), [!] blocked
(`block 12 "what it waits for"`); `resume 12` takes it back to [ ] open. Priorities P0 (highest) to P4.
Several id series may share a file (e.g. DD-001 and MED-001); a bare number means the largest series.

Testing lifecycle (only for items added with --test; plain items keep [ ] -> [x]):
  [ ] open   [/] in progress   [u] done, awaiting test   [x] closed (tested if its last stamp is [tested ...])
  - [/] BL-013 P2 task | Title [+2026-11-07] [done 2026-11-07 abc1] [failed 2026-11-07 crash on empty dir] [test: run X; expect Y]
History stamps ([wip|done|failed|tested|blocked|needs-decision|resumed DATE note]) accumulate in order; [test: ...] is always the last field.

Components (optional, per project): a "Components: cli (command line); web (browser UI)" line in
the file's header is the project's own list; an item names any of them in a [comp cli,web] field
before its [test: ...]. Without that line nothing changes. `components` lists, adds or removes them,
`add -c`, `set -c` and `list comp:web` use them.

Auto (optional): an [auto] field before [test: ...] marks an item that can be resolved with nobody
watching (no decision, credentials or step on someone's machine or device). `add --auto`,
`set --auto` / `set --no-auto`, `list auto`. Unmarked means "not known", not "needs a person".

Remote store: when the project's CLAUDE.md says "- Backlog: enabled, remote `<project>`", the
backlog lives on a server reached through backlog_* tools (see references/remote.md) and the file
commands refuse to run. `where` says which store applies; `queue` and `pending` keep the changes
that could not reach the server, to be sent later.
"""
import argparse, datetime, os, re, subprocess, sys

MARK = "<!-- backlog-skill -->"
HEADER = f"""# Backlog
{MARK}
One line per item: `- [ ] ID P0-P4 type | text`. Open = `[ ]`, done = `[x]`. Never delete lines (IDs are never reused).
Items with a `[test: ...]` step also use `[/]` in progress and `[u]` done-awaiting-test; `[x]` + `[tested ...]` = verified.
Held items: `[?]` needs a decision, `[!]` blocked.
List unfinished work: `grep "^- \\[[ /u?!]\\]" BACKLOG.md` (awaiting test: `grep "^- \\[u\\]"`). Priorities: P0 crash/data loss, P1 significant pain, P2 improvement, P3 nice-to-have, P4 someday.
Types: bug feature task idea decision debt perf docs.

"""
POINTER = (f"{MARK} Open work lives in `BACKLOG.md` (one line per item; "
           "list with `grep \"^- \\[[ /u?!]\\]\" BACKLOG.md`; add/close via the `/backlog` skill).\n")
ITEM = re.compile(r"^- \[([ x/u?!])\] ([A-Z]{2,5}-\d+) (P[0-4]) (\w+) \| (.*)$")
PRIOS = ("P0", "P1", "P2", "P3", "P4")
TYPES = {"bug", "feature", "task", "idea", "decision", "debt", "perf", "docs"}
TEST = re.compile(r" \[test: (.*)\]$")
STAMPS = re.compile(r" \[(?:\+|(?:done|wip|failed|tested|blocked|needs-decision|resumed) )[^\]]*\]")
STATE_NAMES = {" ": "open", "/": "in progress", "?": "needs decision", "!": "blocked", "u": "untested", "x": "closed"}
UNFINISHED = {"open", "in progress", "needs decision", "blocked", "untested"}
HISTORY = re.compile(r" \[((?:done|wip|failed|tested|blocked|needs-decision|resumed) [^\]]*)\]")
COMP = re.compile(r" \[comp ([^\]]*)\]")
AUTO = re.compile(r" \[auto\]")
COMP_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,29}$")
REGISTRY = "Components: "


REMOTE = re.compile(r"^- Backlog: enabled, remote `([a-z0-9_]{1,100})`(?:.*?default branch `([^`]+)`)?", re.M)
CONFIG_FILES = ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "CLAUDE.local.md")
PENDING = ".backlog-pending.jsonl"


def remote_config(base):
    """(project, default branch or '') when the project keeps its backlog in a remote store."""
    for name in CONFIG_FILES:
        p = os.path.join(base, name)
        if os.path.isfile(p):
            m = REMOTE.search(open(p, encoding="utf-8", errors="replace").read())
            if m:
                return m.group(1), m.group(2) or ""
    return None


def refuse_if_remote(base):
    cfg = remote_config(base)
    if cfg:
        die(f"this project's backlog is in the remote store (project `{cfg[0]}`): use the backlog_* tools "
            "(references/remote.md). If they are unavailable, keep the change with `bk.py queue` and say so.")


def root():
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except OSError:
        pass
    return os.getcwd()


def locate(base):
    """Return (path, exists). Prefer a native file; refuse to touch a foreign-format one."""
    cands = [os.path.join(base, "BACKLOG.md"), os.path.join(base, "docs", "BACKLOG.md")]
    foreign = None
    for p in cands:
        if os.path.isfile(p):
            if MARK in open(p, encoding="utf-8", errors="replace").read(2000):
                return p, True
            foreign = foreign or p
    if foreign:
        die(f"{os.path.relpath(foreign, base)} exists in another format - the script will not touch it. "
            "Do the operation by hand in that file's own format (Grep the highest ID, Read only the last "
            "ticket, append a ticket of the same shape; never reformat). "
            "Only if the user asks for a separate one-line backlog: `bk.py init --force-new`.")
    return cands[0], False


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def load(path):
    with open(path, encoding="utf-8") as f:
        return f.read().split("\n")


def save(path, lines):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def series(lines):
    """{prefix: highest number}, the main (largest) series first."""
    size, top = {}, {}
    for ln in lines:
        m = ITEM.match(ln)
        if m:
            p, n = m.group(2).rsplit("-", 1)
            size[p] = size.get(p, 0) + 1
            top[p] = max(top.get(p, 0), int(n))
    return {p: top[p] for p in sorted(top, key=lambda p: -size[p])}


def next_id(lines, prefix=""):
    found = series(lines)
    if prefix and prefix not in found:
        die(f"no {prefix}- series in this backlog (it has {', '.join(found) or 'none'})")
    prefix = prefix or next(iter(found), "BL")
    return f"{prefix}-{found.get(prefix, 0) + 1:03d}"


def norm_id(lines, raw):
    raw = raw.upper().lstrip("#")
    if raw.isdigit():  # "12" -> BL-012 (or the file's main prefix)
        pre = next_id(lines).rsplit("-", 1)[0]
        raw = f"{pre}-{int(raw):03d}"
    elif re.fullmatch(r"[A-Z]{2,5}-\d+", raw):
        p, n = raw.split("-")
        raw = f"{p}-{int(n):03d}"
    return raw


def find(lines, raw):
    iid = norm_id(lines, raw)
    for i, ln in enumerate(lines):
        m = ITEM.match(ln)
        if m and m.group(2) == iid:
            return i, m
    die(f"{iid} not found")


def fmt(state, iid, prio, typ, text):
    return f"- [{state}] {iid} {prio} {typ} | {text}"


def today():
    return datetime.date.today().isoformat()


def one_line(s):
    return " ".join((s or "").split())


def note_text(s):
    """Notes go inside [stamp ...] brackets: one line, no square brackets."""
    return one_line(s).replace("[", "(").replace("]", ")")


def split_test(text):
    """(text without the trailing [test: ...] field, test instructions or '')."""
    m = TEST.search(text)
    return (text[: m.start()], m.group(1)) if m else (text, "")


def join_test(body, test):
    return body + (f" [test: {test}]" if test else "")


def add_stamp(text, kind, note=""):
    body, test = split_test(text)
    note = note_text(note)
    return join_test(f"{body} [{kind} {today()}{' ' + note if note else ''}]", test)


def state_of(m):
    """open | in progress | untested | tested | closed."""
    s = STATE_NAMES[m.group(1)]
    if s == "closed":
        last = re.findall(r" \[(done|tested) ", split_test(m.group(5))[0])
        if last and last[-1] == "tested":
            return "tested"
    return s


def uses_lifecycle(m):
    body, test = split_test(m.group(5))
    return bool(test) or m.group(1) in "/u" or bool(re.search(r" \[(?:wip|failed|tested) ", body))


def comp_names(raw):
    return [c.strip().lower() for c in re.split(r"[,\s]+", raw or "") if c.strip()]


def comps_of(text):
    return [c for f in COMP.findall(text) for c in comp_names(f)]


def registry(lines):
    """(index of the header's Components: line or None, {name: description}), the file's own list."""
    for i, ln in enumerate(lines):
        if ITEM.match(ln):
            break
        if ln.startswith(REGISTRY):
            known = {}
            for part in ln[len(REGISTRY):].split(";"):
                m = re.fullmatch(r"\s*([a-z0-9][a-z0-9_-]*)\s*(?:\((.*)\))?\s*", part)
                if m:
                    known[m.group(1)] = (m.group(2) or "").strip()
            return i, known
    return None, {}


def check_comps(lines, names):
    _, known = registry(lines)
    bad = [n for n in names if n not in known]
    if bad:
        if not known:
            die("this backlog has no components - add them first with `components add <name> \"description\"`")
        die(f"{', '.join(bad)}: not a component of this backlog (its components: {', '.join(known)})")
    return sorted(set(names))


def with_comps(text, names):
    """The item text with its [comp ...] field replaced (or removed when names is empty)."""
    body, test = split_test(text)
    body = COMP.sub("", body)
    return join_test(body + (f" [comp {','.join(names)}]" if names else ""), test)


def with_auto(text, on):
    """The item text with its [auto] field set or removed (it sits before [test: ...])."""
    body, test = split_test(text)
    body = AUTO.sub("", body)
    return join_test(body + (" [auto]" if on else ""), test)


def ensure_pointer(base):
    """Tell other agents where the backlog is, via AGENTS.md / CLAUDE.md. Idempotent."""
    for name in ("AGENTS.md", "CLAUDE.md"):
        p = os.path.join(base, name)
        if os.path.isfile(p):
            txt = open(p, encoding="utf-8", errors="replace").read()
            if MARK in txt:
                return f"{name} already points to the backlog"
            sep = "" if txt.endswith("\n") else "\n"
            with open(p, "a", encoding="utf-8", newline="\n") as f:
                f.write(f"{sep}\n{POINTER}")
            return f"added a one-line pointer to {name}"
    return "no AGENTS.md/CLAUDE.md found - no pointer added (file is still plain markdown any agent can read)"


def cmd_init(a):
    base = root()
    refuse_if_remote(base)
    if a.force_new:
        path, exists = os.path.join(base, "BACKLOG.md"), os.path.isfile(os.path.join(base, "BACKLOG.md"))
    else:
        path, exists = locate(base)
    if not exists:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(HEADER)
        print(f"created {os.path.relpath(path, base)}")
    else:
        print(f"{os.path.relpath(path, base)} already exists")
    print(ensure_pointer(base))


def open_backlog(create=False):
    base = root()
    refuse_if_remote(base)
    path, exists = locate(base)
    if not exists:
        if not create:
            die("no backlog yet - add an item first (`bk.py add ...`) or run `bk.py init`")
        cmd_init(argparse.Namespace(force_new=False))
    return path


def cmd_add(a):
    path = open_backlog(create=True)
    lines = load(path)
    if a.type not in TYPES:
        die(f"type must be one of {sorted(TYPES)}")
    text = a.title.strip()
    if a.detail:
        text += f" - {a.detail.strip()}"
    if a.refs:
        text += f" (refs: {a.refs.strip()})"
    text += f" [+{today()}]"
    comps = check_comps(lines, comp_names(a.components))
    if comps:
        text += f" [comp {','.join(comps)}]"
    if a.auto:
        text += " [auto]"
    text = join_test(text, one_line(a.test))
    iid = next_id(lines, (a.series or "").upper())
    line = fmt(" ", iid, a.prio, a.type, text)
    while lines and lines[-1] == "":
        lines.pop()
    if lines and not ITEM.match(lines[-1]):
        lines.append("")  # blank line between the header text and the first item
    lines += [line, ""]
    save(path, lines)
    print(line)


def counts(lines):
    """Unfinished items (open / in progress / untested) per priority."""
    c = {p: 0 for p in PRIOS}
    used_p4 = False
    for ln in lines:
        m = ITEM.match(ln)
        if m:
            used_p4 = used_p4 or m.group(3) == "P4"
            if m.group(1) != "x":
                c[m.group(3)] += 1
    if not used_p4:
        del c["P4"]  # the fifth level shows only where it is used
    return c


def footer(lines):
    c = counts(lines)
    s = f"[open: {sum(c.values())} | " + " ".join(f"{k}:{v}" for k, v in c.items())
    ms = [m for m in map(ITEM.match, lines) if m]
    if any(uses_lifecycle(m) for m in ms):  # files that never use --test keep the original footer
        st = [state_of(m) for m in ms]
        s += (f" | in progress: {st.count('in progress')} | untested: {st.count('untested')}"
              f" | closed: {st.count('closed') + st.count('tested')} (tested: {st.count('tested')})")
    held = [STATE_NAMES[m.group(1)] for m in ms if m.group(1) in "?!"]
    if held:
        s += f" | needs decision: {held.count('needs decision')} | blocked: {held.count('blocked')}"
    return s + "]"


STATE_WORDS = {"done": {"closed", "tested"}, "closed": {"closed", "tested"}, "tested": {"tested"},
               "untested": {"untested"}, "wip": {"in progress"}, "progress": {"in progress"},
               "in-progress": {"in progress"}, "blocked": {"blocked"}, "undecided": {"needs decision"},
               "needs-decision": {"needs decision"}, "open": {"open"}}


def cmd_list(a):
    path = open_backlog()
    lines = load(path)
    words = [w for w in a.filters]
    want_states = set()
    for w in words:
        want_states |= STATE_WORDS.get(w.lower(), set())
    if not want_states:  # default view = everything not closed
        want_states = set(UNFINISHED)
    words = [w for w in words if w.lower() != "all" and w.lower() not in STATE_WORDS]
    prios = {w.upper() for w in words if re.fullmatch(r"[Pp][0-4]", w)}
    types = {w.lower() for w in words if w.lower() in TYPES}
    only_auto = any(w.lower() == "auto" for w in words)
    words = [w for w in words if w.lower() != "auto"]
    comps = {w.lower()[5:] for w in words if w.lower().startswith("comp:")}
    rest = [w.lower() for w in words
            if w.upper() not in prios and w.lower() not in types and not w.lower().startswith("comp:")]
    out, total = [], 0  # P0 first, capped by --limit
    for ln in lines:
        m = ITEM.match(ln)
        if not m:
            continue
        if state_of(m) not in want_states:
            continue
        if only_auto and not AUTO.search(m.group(5)):
            continue
        if prios and m.group(3) not in prios:
            continue
        if types and m.group(4) not in types:
            continue
        mine = set(comps_of(m.group(5)))
        if comps and not (comps & mine or ("none" in comps and not mine)):
            continue
        low = ln.lower()
        if rest and not all(w in low for w in rest):
            continue
        total += 1
        out.append(ln)
    order = {p: i for i, p in enumerate(PRIOS)}
    out.sort(key=lambda s: order[ITEM.match(s).group(3)])  # stable: file order within a priority
    for ln in out[: a.limit]:
        print(ln)
    if total > a.limit:
        print(f"... {total - a.limit} more - narrow with a priority/type/text filter")
    print(footer(lines))


def cmd_get(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    print(lines[i])
    if uses_lifecycle(m) or m.group(1) in "?!":
        body, test = split_test(m.group(5))
        hist = HISTORY.findall(body)
        print(f"Status: {state_of(m)}" + (f" (last: {hist[-1]})" if hist else ""))
        print(f"Testing: {test}" if test else "Testing: (no test step)")


def cmd_start(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    if m.group(1) not in " ?!":
        die(f"{m.group(2)} is {state_of(m)} - start moves an open, blocked or undecided item to in progress")
    lines[i] = fmt("/", m.group(2), m.group(3), m.group(4), add_stamp(m.group(5), "wip", a.note))
    save(path, lines)
    print(lines[i])


def cmd_done(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    if m.group(1) == "x":
        die(f"{m.group(2)} is already done")
    if m.group(1) == "u":
        die(f"{m.group(2)} is already implemented and awaiting test - `tested {a.id} \"evidence\"` or `fail {a.id} \"bug\"`")
    body, test = split_test(m.group(5))
    if not test:  # plain item: unchanged behaviour, closes straight away
        note = f" {a.note.strip()}" if a.note else ""
        lines[i] = fmt("x", m.group(2), m.group(3), m.group(4), f"{m.group(5)} [done {today()}{note}]")
    else:  # has a test step: implemented, not yet verified
        lines[i] = fmt("u", m.group(2), m.group(3), m.group(4), add_stamp(m.group(5), "done", a.note))
    save(path, lines)
    print(lines[i])
    if test:
        print(f"awaiting test: {test}")


def cmd_block(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    if m.group(1) in "ux":
        die(f"{m.group(2)} is {state_of(m)} - only unfinished work can be blocked")
    if not one_line(a.why):
        die("say what blocks it, e.g. `block 12 \"waits for the store API key\"`")
    lines[i] = fmt("!", m.group(2), m.group(3), m.group(4), add_stamp(m.group(5), "blocked", a.why))
    save(path, lines)
    print(lines[i])


def cmd_decide(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    if m.group(1) in "ux":
        die(f"{m.group(2)} is {state_of(m)} - only unfinished work can wait for a decision")
    lines[i] = fmt("?", m.group(2), m.group(3), m.group(4), add_stamp(m.group(5), "needs-decision", a.question))
    save(path, lines)
    print(lines[i])


def cmd_resume(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    if m.group(1) not in "?!":
        die(f"{m.group(2)} is {state_of(m)} - resume takes a blocked or undecided item back to open")
    lines[i] = fmt(" ", m.group(2), m.group(3), m.group(4), add_stamp(m.group(5), "resumed", a.note))
    save(path, lines)
    print(lines[i])


def cmd_tested(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    if m.group(1) != "u":
        die(f"{m.group(2)} is {state_of(m)} - only an item awaiting test ([u], after `done`) can be marked tested")
    if not one_line(a.evidence):
        die("give the result/evidence, e.g. `tested 12 \"pytest -q: 40 passed\"`")
    lines[i] = fmt("x", m.group(2), m.group(3), m.group(4), add_stamp(m.group(5), "tested", a.evidence))
    save(path, lines)
    print(lines[i])


def cmd_fail(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    if m.group(1) not in "ux":
        die(f"{m.group(2)} is {state_of(m)} - fail sends a done/untested or closed item back to in progress")
    if not one_line(a.bug):
        die("say what testing found, e.g. `fail 12 \"crashes on an empty folder\"`")
    lines[i] = fmt("/", m.group(2), m.group(3), m.group(4), add_stamp(m.group(5), "failed", a.bug))
    save(path, lines)
    print(lines[i])


def cmd_reopen(a):
    if a.note:  # reopen with a note = testing found a bug
        cmd_fail(argparse.Namespace(id=a.id, bug=a.note))
        return
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    body, test = split_test(m.group(5))
    if uses_lifecycle(m):  # keep its test history: going back always records why
        die(f"{m.group(2)} has a test step - say what was found: `fail {a.id} \"bug found\"` (or `reopen {a.id} \"bug found\"`)")
    body = re.sub(r" \[done [^\]]*\]$", "", body)
    lines[i] = fmt(" ", m.group(2), m.group(3), m.group(4), join_test(body, test))
    save(path, lines)
    print(lines[i])


def cmd_set(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    prio, typ, text = m.group(3), m.group(4), m.group(5)
    body, test = split_test(text)
    if a.prio:
        prio = a.prio
    if a.type:
        if a.type not in TYPES:
            die(f"type must be one of {sorted(TYPES)}")
        typ = a.type
    if a.text:
        tail = "".join(STAMPS.findall(body))  # keep date/history stamps
        kept = comps_of(body)
        body = (a.text.strip() + tail + (f" [comp {','.join(kept)}]" if kept else "")
                + (" [auto]" if AUTO.search(body) else ""))
    if a.test is not None:
        test = one_line(a.test)
    text = join_test(body, test)
    if a.components is not None:
        names, have = comp_names(a.components), set(comps_of(body))
        if names and all(n[0] in "+-" for n in names):
            for n in names:
                (have.add if n[0] == "+" else have.discard)(n[1:])
            names = list(have)
        elif any(n[0] in "+-" for n in names):
            die("give either a full list (cli,web) or only changes (+web -cli), not both")
        text = with_comps(text, check_comps(lines, names))
    if a.auto is not None:
        text = with_auto(text, a.auto)
    lines[i] = fmt(m.group(1), m.group(2), prio, typ, text)
    save(path, lines)
    print(lines[i])


def cmd_components(a):
    """This backlog's own component list: list (with counts), add (or re-describe), remove (unused only)."""
    path = open_backlog(create=a.action == "add")
    lines = load(path)
    at, known = registry(lines)
    if a.action == "list":
        if not known:
            print("no components (items are not tied to any) - `components add <name> \"description\"` registers one")
            return
        ms = [m for m in map(ITEM.match, lines) if m]
        for n, d in known.items():
            mine = [m for m in ms if n in comps_of(m.group(5))]
            print(f"{n}: {d or '(no description)'} - {sum(m.group(1) != 'x' for m in mine)} unfinished of {len(mine)}")
        free = [m for m in ms if not comps_of(m.group(5))]
        print(f"(unassigned): {sum(m.group(1) != 'x' for m in free)} unfinished of {len(free)}")
        return
    name = a.name.strip().lower()
    if not COMP_NAME.match(name) or name == "none":
        die("a component name is 1 to 30 lower case letters, digits, '-' or '_' (e.g. cli, web-ui), and not 'none'")
    if a.action == "add":
        known[name] = note_text(a.description).replace(";", ",")
        msg = f"component {name}" + (f" ({known[name]})" if known[name] else "")
    elif a.action == "rename":  # `components rename old new`: the new name comes as the description argument
        new = a.description.strip().lower()
        if name not in known:
            die(f"{name} is not a component of this backlog")
        if not COMP_NAME.match(new) or new == "none" or new in known:
            die("give a new, valid name that is not already a component")
        known = {(new if n == name else n): d for n, d in known.items()}
        moved = 0
        for i, ln in enumerate(lines):
            m = ITEM.match(ln)
            if m and name in comps_of(m.group(5)):
                names = sorted((set(comps_of(m.group(5))) - {name}) | {new})
                lines[i] = fmt(m.group(1), m.group(2), m.group(3), m.group(4), with_comps(m.group(5), names))
                moved += 1
        msg = f"renamed component {name} to {new} ({moved} item(s))"
    else:
        if name not in known:
            die(f"{name} is not a component of this backlog")
        used = [m.group(2) for m in map(ITEM.match, lines) if m and name in comps_of(m.group(5))]
        if used:
            die(f"{len(used)} item(s) use {name} (e.g. {', '.join(used[:5])}) - take it off with `set <id> -c=-{name}` first")
        del known[name]
        msg = f"removed component {name}"
    line = REGISTRY + "; ".join(f"{n} ({d})" if d else n for n, d in known.items())
    if at is not None:
        if known:
            lines[at] = line
        else:
            del lines[at]
    elif known:
        mark = next((i for i, ln in enumerate(lines) if ln.strip() == MARK), 0)
        lines.insert(mark + 1, line)
    save(path, lines)
    print(msg)


SITE_BUILDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "review-site", "scripts", "build_site.py")
PRIO_STATUS = {p: p.lower() for p in PRIOS}


def parse_text(text):
    """Split an item's free text into (title, detail, refs, added, history, test)."""
    text, test = split_test(text)
    history = HISTORY.findall(text)
    added = re.search(r" \[\+([^\]]*)\]", text)
    refs = re.search(r" \(refs: ([^)]*)\)", text)
    text = AUTO.sub("", COMP.sub("", STAMPS.sub("", text)))
    if refs:
        text = text.replace(refs.group(0), "")
    title, _, detail = text.partition(" - ")
    return (title.strip(), detail.strip(), refs.group(1) if refs else "", added.group(1) if added else "",
            history, test)


def cmd_view(a):
    """Build a review-site page from the backlog; print what to publish."""
    import json, subprocess, tempfile
    if not os.path.isfile(SITE_BUILDER):
        die("`view` needs the review-site skill installed next to this one; every other command works without it")
    base = root()
    if a.file:  # an exported copy, e.g. from the remote store's backlog_export
        path = os.path.abspath(a.file)
        if not os.path.isfile(path):
            die(f"{a.file} not found")
    else:
        path = open_backlog()
    name = os.path.basename(base.rstrip("/\\")) or "Project"
    lines = load(path)
    groups = {"untested": [], "in progress": [], "needs decision": [], "blocked": [], "open": [], "closed": []}
    for ln in lines:
        m = ITEM.match(ln)
        if m:
            st = state_of(m)
            groups["closed" if st == "tested" else st].append(m)
    order = {p: i for i, p in enumerate(PRIOS)}
    for k in ("untested", "in progress", "needs decision", "blocked", "open"):
        groups[k].sort(key=lambda m: order[m.group(3)])
    opn, wip, unt, closed = groups["open"], groups["in progress"], groups["untested"], groups["closed"]
    undecided, blocked = groups["needs decision"], groups["blocked"]

    def finding(m):
        st = state_of(m)
        title, detail, refs, added, history, test = parse_text(m.group(5))
        status = {"untested": "untested", "in progress": "wip", "tested": "tested", "closed": "done",
                  "needs decision": "decision", "blocked": "blocked"}.get(st)
        status = status or PRIO_STATUS[m.group(3)]
        evidence = detail
        if test:
            evidence += (" " if evidence else "") + f"**How to test:** {test}"
        if status in ("untested", "wip", "decision", "blocked"):
            evidence = f"{m.group(3)}. {evidence}".strip()  # priority is not shown by the status chip here
        fix = ("History: " + " → ".join(history)) if history else ""
        if status == "done" and len(history) == 1 and history[0].startswith("done "):
            fix = "Closed " + history[0][5:]  # plain item: same text as before the lifecycle existed
        comps = comps_of(m.group(5))
        sources = ", ".join(filter(None, [f"added {added}" if added else "",
                                          f"components {', '.join(comps)}" if comps else "",
                                          "auto" if AUTO.search(m.group(5)) else ""]))
        return {"id": m.group(2), "category": m.group(4), "status": status,
                "title": title, "evidence": evidence, "fix": fix,
                "verification": refs, "sources": sources}

    c = counts(lines)
    urgent = c["P0"] + c["P1"]
    unfinished = len(opn) + len(wip) + len(unt) + len(undecided) + len(blocked)
    sections = []
    if undecided:
        sections.append({"type": "findings", "eyebrow": "Needs decision", "title": f"{len(undecided)} waiting for a decision",
                         "note": "The question is in the last stamp. `resume` once it is answered.",
                         "items": [finding(m) for m in undecided]})
    if blocked:
        sections.append({"type": "findings", "eyebrow": "Blocked", "title": f"{len(blocked)} blocked",
                         "note": "What each waits for is in the last stamp. `resume` once it is free.",
                         "items": [finding(m) for m in blocked]})
    if unt:
        sections.append({"type": "findings", "eyebrow": "Awaiting test", "title": f"{len(unt)} done, not yet verified",
                         "note": "Implemented; run the test step, then close with `tested` or send back with `fail`.",
                         "items": [finding(m) for m in unt]})
    if wip:
        sections.append({"type": "findings", "eyebrow": "In progress", "title": f"{len(wip)} in progress",
                         "note": "Being worked on, or sent back because testing found a bug (see the last stamp).",
                         "items": [finding(m) for m in wip]})
    if opn:
        sections.append({"type": "findings", "eyebrow": "Open", "title": f"{len(opn)} open items",
                         "note": "Sorted by priority. Use the filters to narrow by priority.",
                         "items": [finding(m) for m in opn]})
    if closed:
        sections.append({"type": "findings", "eyebrow": "Done", "title": f"{len(closed)} closed",
                         "note": "Most recent 30.", "items": [finding(m) for m in closed[-30:][::-1]]})
    tally = [{"value": str(unfinished), "label": "open"}, {"value": str(urgent), "label": "P0 + P1"}]
    if unt or wip:
        tally += [{"value": str(len(wip)), "label": "in progress"}, {"value": str(len(unt)), "label": "awaiting test"}]
    if undecided or blocked:
        tally += [{"value": str(len(undecided)), "label": "needs decision"}, {"value": str(len(blocked)), "label": "blocked"}]
    tally.append({"value": str(len(closed)), "label": "done"})
    data = {
        "title": f"{name} Backlog"[:40],
        "description": f"{name} backlog: {unfinished} open, {urgent} urgent, "
                       + (f"{len(unt)} awaiting test, " if (unt or wip) else "") + f"{len(closed)} done.",
        "eyebrow": f"Backlog · {today()} · {unfinished} open",
        "headline": (f"{unfinished} open, {urgent} need attention now." if urgent else f"{unfinished} open, nothing urgent."),
        "lede": "Read-only view of the backlog. Add, close and re-prioritise items with the /backlog skill, then refresh this page with /backlog view.",
        "theme": {"preset": "slate"},
        "tally": tally,
        "statuses": {"p0": {"label": "P0", "color": "red", "help": "crash or data loss."},
                     "p1": {"label": "P1", "color": "coral", "help": "significant pain."},
                     "p2": {"label": "P2", "color": "amber", "help": "improvement."},
                     "p3": {"label": "P3", "color": "blue", "help": "nice to have."},
                     "p4": {"label": "P4", "color": "purple", "help": "someday."},
                     "decision": {"label": "Needs decision", "color": "amber", "help": "waits for an answer."},
                     "blocked": {"label": "Blocked", "color": "red", "help": "waits for something outside."},
                     "wip": {"label": "In progress", "color": "purple", "help": "being worked on, or failed testing."},
                     "untested": {"label": "Awaiting test", "color": "amber", "help": "implemented, not yet verified."},
                     "tested": {"label": "Tested", "color": "green", "help": "closed and verified."},
                     "done": {"label": "Done", "color": "green", "help": "closed."}},
        "categories": {"bug": {"label": "Bug", "color": "red"}, "feature": {"label": "Feature", "color": "green"},
                       "perf": {"label": "Perf", "color": "coral"}, "docs": {"label": "Docs", "color": "blue"},
                       "task": {"label": "Task", "color": "accent"}, "idea": {"label": "Idea", "color": "purple"},
                       "decision": {"label": "Decision", "color": "amber"}, "debt": {"label": "Debt", "color": "blue"}},
        "sections": sections or [{"type": "callout", "heading": "Empty", "paragraphs": ["No items yet."]}],
        "footer": f"Generated from {os.path.basename(path) if a.file else os.path.relpath(path, base)}.",
    }
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "project"
    work = os.path.join(tempfile.gettempdir(), "backlog-view", slug)
    out = os.path.join(work, "site")
    os.makedirs(work, exist_ok=True)
    jpath = os.path.join(work, "data.json")
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    r = subprocess.run([sys.executable, SITE_BUILDER, jpath, out], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or "PROBLEMS" in r.stdout:
        die((r.stdout + r.stderr).strip()[-1500:])
    print(f"built {os.path.join(out, 'index.html')}")
    print("PUBLISH with the Artifact tool:")
    print(f"  file_path={os.path.join(out, 'index.html')}")
    print(f"  root={out}")
    print(f"  description={data['description']}")
    print("  icon=backlog (first publish only; republish with the same file_path to keep one URL)")
    extra = f" | in progress: {len(wip)} | awaiting test: {len(unt)}" if (unt or wip) else ""
    print(f"[open: {unfinished} | P0+P1: {urgent}{extra} | done: {len(closed)}]")


def cmd_where(a):
    """Which store this project uses, and the current git branch."""
    base = root()
    out = subprocess.run(["git", "-C", base, "branch", "--show-current"], capture_output=True, text=True)
    branch = out.stdout.strip() if out.returncode == 0 else ""
    cfg = remote_config(base)
    if cfg:
        print(f"remote project={cfg[0]} default_branch={cfg[1] or '(ask the store)'} current_branch={branch or '(none)'}")
    else:
        cands = [p for p in ("BACKLOG.md", os.path.join("docs", "BACKLOG.md")) if os.path.isfile(os.path.join(base, p))]
        print(f"file {cands[0] if cands else '(none yet: BACKLOG.md on the first add)'} current_branch={branch or '(none)'}")
    p = os.path.join(base, PENDING)
    if os.path.isfile(p):
        n = sum(1 for ln in open(p, encoding="utf-8") if ln.strip())
        print(f"pending: {n} change(s) waiting for the remote store - `bk.py pending` lists them; send them, then `bk.py pending --clear`")


def cmd_queue(a):
    """Keep one change for the remote store while it cannot be reached (one JSON line)."""
    import json
    try:
        args = json.loads(a.args)
    except ValueError as exc:
        die(f"args must be a JSON object: {exc}")
    if not isinstance(args, dict) or not re.fullmatch(r"backlog_[a-z_]+", a.tool):
        die("usage: queue backlog_<tool> '{\"project\": ..., ...}'")
    base = root()
    entry = {"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tool": a.tool, "args": args}
    with open(os.path.join(base, PENDING), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"queued {a.tool} in {PENDING} (not in git). Say in your report that it waits for the remote store.")


def cmd_pending(a):
    p = os.path.join(root(), PENDING)
    if not os.path.isfile(p):
        print("nothing pending")
        return
    if a.clear:
        os.remove(p)
        print(f"removed {PENDING}")
        return
    with open(p, encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                print(ln.rstrip())


def main():
    ap = argparse.ArgumentParser(prog="bk.py")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init"); p.add_argument("--force-new", action="store_true"); p.set_defaults(fn=cmd_init)

    p = sub.add_parser("add")
    p.add_argument("title"); p.add_argument("detail", nargs="?", default="")
    p.add_argument("-p", "--prio", default="P2", choices=list(PRIOS))
    p.add_argument("-t", "--type", default="task")
    p.add_argument("-r", "--refs", default="")
    p.add_argument("--test", default="", help="how to verify it; makes `done` go to awaiting-test instead of closed")
    p.add_argument("-s", "--series", default="", help="number it in this existing id series (e.g. MED) instead of the main one")
    p.add_argument("-c", "--components", default="", help="components of this backlog's own list, e.g. cli,web")
    p.add_argument("--auto", action="store_true", help="it can be resolved with nobody watching")
    p.set_defaults(fn=cmd_add)

    p = sub.add_parser("list"); p.add_argument("filters", nargs="*")
    p.add_argument("-n", "--limit", type=int, default=30); p.set_defaults(fn=cmd_list)

    p = sub.add_parser("view"); p.add_argument("--file", help="build the page from this backlog file (e.g. a remote export)")
    p.set_defaults(fn=cmd_view)
    p = sub.add_parser("where"); p.set_defaults(fn=cmd_where)
    p = sub.add_parser("queue"); p.add_argument("tool"); p.add_argument("args"); p.set_defaults(fn=cmd_queue)
    p = sub.add_parser("pending"); p.add_argument("--clear", action="store_true"); p.set_defaults(fn=cmd_pending)
    p = sub.add_parser("get"); p.add_argument("id"); p.set_defaults(fn=cmd_get)
    p = sub.add_parser("start"); p.add_argument("id"); p.add_argument("note", nargs="?", default=""); p.set_defaults(fn=cmd_start)
    p = sub.add_parser("done"); p.add_argument("id"); p.add_argument("note", nargs="?", default=""); p.set_defaults(fn=cmd_done)
    p = sub.add_parser("tested"); p.add_argument("id"); p.add_argument("evidence", nargs="?", default=""); p.set_defaults(fn=cmd_tested)
    p = sub.add_parser("fail"); p.add_argument("id"); p.add_argument("bug", nargs="?", default=""); p.set_defaults(fn=cmd_fail)
    p = sub.add_parser("block"); p.add_argument("id"); p.add_argument("why", nargs="?", default=""); p.set_defaults(fn=cmd_block)
    p = sub.add_parser("decide"); p.add_argument("id"); p.add_argument("question", nargs="?", default=""); p.set_defaults(fn=cmd_decide)
    p = sub.add_parser("resume"); p.add_argument("id"); p.add_argument("note", nargs="?", default=""); p.set_defaults(fn=cmd_resume)
    p = sub.add_parser("reopen"); p.add_argument("id"); p.add_argument("note", nargs="?", default=""); p.set_defaults(fn=cmd_reopen)

    p = sub.add_parser("set"); p.add_argument("id")
    p.add_argument("-p", "--prio", choices=list(PRIOS))
    p.add_argument("-t", "--type"); p.add_argument("--text")
    p.add_argument("--test", help="set or change the test step ('' removes it)")
    p.add_argument("-c", "--components", help="cli,web replaces; +web -cli adds/removes; '' unassigns")
    p.add_argument("--auto", action=argparse.BooleanOptionalAction, default=None,
                   help="--auto marks it as resolvable with nobody watching; --no-auto clears the mark")
    p.set_defaults(fn=cmd_set)

    p = sub.add_parser("components"); p.add_argument("action", nargs="?", default="list", choices=["list", "add", "rename", "remove"])
    p.add_argument("name", nargs="?", default=""); p.add_argument("description", nargs="?", default="")
    p.set_defaults(fn=cmd_components)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
