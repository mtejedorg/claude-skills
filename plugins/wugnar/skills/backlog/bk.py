#!/usr/bin/env python3
"""bk.py - per-project backlog helper. One markdown file, one line per item, stdlib only.

Item line:  - [ ] BL-012 P1 bug | Title - detail (refs: path:line) [+2026-10-29]
Closed:     - [x] BL-012 P1 bug | Title ... [+2026-10-29] [done 2026-10-30 note]

Testing lifecycle (only for items added with --test; plain items keep [ ] -> [x]):
  [ ] open   [/] in progress   [u] done, awaiting test   [x] closed (tested if its last stamp is [tested ...])
  - [/] BL-013 P2 task | Title [+2026-11-07] [done 2026-11-07 abc1] [failed 2026-11-07 crash on empty dir] [test: run X; expect Y]
History stamps ([wip|done|failed|tested DATE note]) accumulate in order; [test: ...] is always the last field.

Remote store: when the project's CLAUDE.md says "- Backlog: enabled, remote `<project>`", the
backlog lives on a server reached through backlog_* tools (see references/remote.md) and the file
commands refuse to run. `where` says which store applies; `queue` and `pending` keep the changes
that could not reach the server, to be sent later.
"""
import argparse, datetime, os, re, subprocess, sys

MARK = "<!-- backlog-skill -->"
HEADER = f"""# Backlog
{MARK}
One line per item: `- [ ] ID P0-P3 type | text`. Open = `[ ]`, done = `[x]`. Never delete lines (IDs are never reused).
Items with a `[test: ...]` step also use `[/]` in progress and `[u]` done-awaiting-test; `[x]` + `[tested ...]` = verified.
List unfinished work: `grep "^- \\[[ /u]\\]" BACKLOG.md` (awaiting test: `grep "^- \\[u\\]"`). Priorities: P0 crash/data loss, P1 significant pain, P2 improvement, P3 nice-to-have.
Types: bug task idea decision debt.

"""
POINTER = (f"{MARK} Open work lives in `BACKLOG.md` (one line per item; "
           "list with `grep \"^- \\[[ /u]\\]\" BACKLOG.md`; add/close via the `/backlog` skill).\n")
ITEM = re.compile(r"^- \[([ x/u])\] ([A-Z]{2,5}-\d+) (P[0-3]) (\w+) \| (.*)$")
TYPES = {"bug", "task", "idea", "decision", "debt"}
TEST = re.compile(r" \[test: (.*)\]$")
STAMPS = re.compile(r" \[(?:\+|(?:done|wip|failed|tested) )[^\]]*\]")
STATE_NAMES = {" ": "open", "/": "in progress", "u": "untested", "x": "closed"}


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


def next_id(lines):
    prefix, top = "BL", 0
    for ln in lines:
        m = ITEM.match(ln)
        if m:
            p, n = m.group(2).rsplit("-", 1)
            prefix, top = p, max(top, int(n))
    return f"{prefix}-{top + 1:03d}"


def norm_id(lines, raw):
    raw = raw.upper().lstrip("#")
    if raw.isdigit():  # "12" -> BL-012 (or the file's prefix)
        pre = next_id(lines).rsplit("-", 1)[0]
        raw = f"{pre}-{int(raw):03d}"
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
    text = join_test(text, one_line(a.test))
    iid = next_id(lines)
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
    c = {"P0": 0, "P1": 0, "P2": 0, "P3": 0}
    for ln in lines:
        m = ITEM.match(ln)
        if m and m.group(1) != "x":
            c[m.group(3)] += 1
    return c


def footer(lines):
    c = counts(lines)
    s = f"[open: {sum(c.values())} | " + " ".join(f"{k}:{v}" for k, v in c.items())
    ms = [m for m in map(ITEM.match, lines) if m]
    if any(uses_lifecycle(m) for m in ms):  # files that never use --test keep the original footer
        st = [state_of(m) for m in ms]
        s += (f" | in progress: {st.count('in progress')} | untested: {st.count('untested')}"
              f" | closed: {st.count('closed') + st.count('tested')} (tested: {st.count('tested')})")
    return s + "]"


STATE_WORDS = {"done": {"closed", "tested"}, "closed": {"closed", "tested"}, "tested": {"tested"},
               "untested": {"untested"}, "wip": {"in progress"}, "progress": {"in progress"},
               "in-progress": {"in progress"}}


def cmd_list(a):
    path = open_backlog()
    lines = load(path)
    words = [w for w in a.filters]
    want_states = set()
    for w in words:
        want_states |= STATE_WORDS.get(w.lower(), set())
    if not want_states:  # default view = everything not closed
        want_states = {"open", "in progress", "untested"}
    words = [w for w in words if w.lower() != "all" and w.lower() not in STATE_WORDS]
    prios = {w.upper() for w in words if re.fullmatch(r"[Pp][0-3]", w)}
    types = {w.lower() for w in words if w.lower() in TYPES}
    rest = [w.lower() for w in words if w.upper() not in prios and w.lower() not in types]
    out, total = [], 0  # P0 first, capped by --limit
    for ln in lines:
        m = ITEM.match(ln)
        if not m:
            continue
        if state_of(m) not in want_states:
            continue
        if prios and m.group(3) not in prios:
            continue
        if types and m.group(4) not in types:
            continue
        low = ln.lower()
        if rest and not all(w in low for w in rest):
            continue
        total += 1
        out.append(ln)
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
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
    if uses_lifecycle(m):
        body, test = split_test(m.group(5))
        hist = re.findall(r" \[((?:done|wip|failed|tested) [^\]]*)\]", body)
        print(f"Status: {state_of(m)}" + (f" (last: {hist[-1]})" if hist else ""))
        print(f"Testing: {test}" if test else "Testing: (no test step)")


def cmd_start(a):
    path = open_backlog()
    lines = load(path)
    i, m = find(lines, a.id)
    if m.group(1) != " ":
        die(f"{m.group(2)} is {state_of(m)} - start only moves an open item to in progress")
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
        body = a.text.strip() + tail
    if a.test is not None:
        test = one_line(a.test)
    lines[i] = fmt(m.group(1), m.group(2), prio, typ, join_test(body, test))
    save(path, lines)
    print(lines[i])


SITE_BUILDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "review-site", "scripts", "build_site.py")
PRIO_STATUS = {"P0": "p0", "P1": "p1", "P2": "p2", "P3": "p3"}


def parse_text(text):
    """Split an item's free text into (title, detail, refs, added, history, test)."""
    text, test = split_test(text)
    history = re.findall(r" \[((?:done|wip|failed|tested) [^\]]*)\]", text)
    added = re.search(r" \[\+([^\]]*)\]", text)
    refs = re.search(r" \(refs: ([^)]*)\)", text)
    text = STAMPS.sub("", text)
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
    groups = {"untested": [], "in progress": [], "open": [], "closed": []}
    for ln in lines:
        m = ITEM.match(ln)
        if m:
            st = state_of(m)
            groups["closed" if st == "tested" else st].append(m)
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    for k in ("untested", "in progress", "open"):
        groups[k].sort(key=lambda m: order[m.group(3)])
    opn, wip, unt, closed = groups["open"], groups["in progress"], groups["untested"], groups["closed"]

    def finding(m):
        st = state_of(m)
        title, detail, refs, added, history, test = parse_text(m.group(5))
        status = {"untested": "untested", "in progress": "wip", "tested": "tested", "closed": "done"}.get(st)
        status = status or PRIO_STATUS[m.group(3)]
        evidence = detail
        if test:
            evidence += (" " if evidence else "") + f"**How to test:** {test}"
        if status in ("untested", "wip"):
            evidence = f"{m.group(3)}. {evidence}".strip()  # priority is not shown by the status chip here
        fix = ("History: " + " → ".join(history)) if history else ""
        if status == "done" and len(history) == 1 and history[0].startswith("done "):
            fix = "Closed " + history[0][5:]  # plain item: same text as before the lifecycle existed
        return {"id": m.group(2), "category": m.group(4), "status": status,
                "title": title, "evidence": evidence, "fix": fix,
                "verification": refs, "sources": f"added {added}" if added else ""}

    c = counts(lines)
    urgent = c["P0"] + c["P1"]
    unfinished = len(opn) + len(wip) + len(unt)
    sections = []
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
                     "wip": {"label": "In progress", "color": "purple", "help": "being worked on, or failed testing."},
                     "untested": {"label": "Awaiting test", "color": "amber", "help": "implemented, not yet verified."},
                     "tested": {"label": "Tested", "color": "green", "help": "closed and verified."},
                     "done": {"label": "Done", "color": "green", "help": "closed."}},
        "categories": {"task": {"label": "Task", "color": "accent"}, "idea": {"label": "Idea", "color": "purple"},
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
    p.add_argument("-p", "--prio", default="P2", choices=["P0", "P1", "P2", "P3"])
    p.add_argument("-t", "--type", default="task")
    p.add_argument("-r", "--refs", default="")
    p.add_argument("--test", default="", help="how to verify it; makes `done` go to awaiting-test instead of closed")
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
    p = sub.add_parser("reopen"); p.add_argument("id"); p.add_argument("note", nargs="?", default=""); p.set_defaults(fn=cmd_reopen)

    p = sub.add_parser("set"); p.add_argument("id")
    p.add_argument("-p", "--prio", choices=["P0", "P1", "P2", "P3"])
    p.add_argument("-t", "--type"); p.add_argument("--text")
    p.add_argument("--test", help="set or change the test step ('' removes it)")
    p.set_defaults(fn=cmd_set)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
