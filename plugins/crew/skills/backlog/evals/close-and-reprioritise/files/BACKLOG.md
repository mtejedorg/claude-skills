# Backlog
<!-- backlog-skill -->
One line per item: `- [ ] ID P0-P3 type | text`. Open = `[ ]`, done = `[x]`. Never delete lines (IDs are never reused).
List open work: `grep "^- \[ \]" BACKLOG.md`. Priorities: P0 crash/data loss, P1 significant pain, P2 improvement, P3 nice-to-have.
Types: bug task idea decision debt.

- [ ] BL-001 P1 bug | Scan hangs on network drives (refs: scan.py:120) [+2026-10-20]
- [ ] BL-002 P2 task | Add --dry-run flag to cleanup [+2026-10-21]
- [ ] BL-003 P3 idea | Show estimated time remaining in the progress bar [+2026-10-22]
- [ ] BL-004 P2 debt | Remove the legacy v2 config loader (refs: config.py:55) [+2026-10-23]
