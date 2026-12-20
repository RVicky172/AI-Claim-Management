---
description: Implement the next unchecked task(s) of a feature
argument-hint: <NNN> [task-id]
---

Implement feature $ARGUMENTS.

1. Read `specs/memory/MEMORY.md`, `specs/memory/learnings.md`, and the feature's `spec.md`, `plan.md`, `tasks.md`.
2. Take the next unchecked task (or the one named). Write/adjust its test first and see it fail, then the code.
3. Run `python scripts/check.py` (and `python scripts/check.py --e2e` if the change affects UI or integration). Fix until green. For an important test, briefly break the code to confirm the test catches
   it, then restore.
4. Tick the task in `tasks.md` with a short dated **Result** note (what was done, numbers measured). Record any
   non-obvious gotcha in `specs/memory/learnings.md` and any decision in `specs/memory/decisions.md`.
5. Continue with the next task only if it is small and in the same area; otherwise stop and report.
   If the code must diverge from the spec, or a result needs the user's call, stop and propose the change first.
