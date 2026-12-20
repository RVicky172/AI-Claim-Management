# Learnings & Gotchas

Non-obvious facts discovered while building. Keep entries short; group by topic (`## <Topic>`). Add one when
something cost more than ~10 minutes or the fix was non-obvious. Delete entries that become wrong.

## Google Cloud

- Gemini 2.5 models were retired on Google Cloud on 2026-10-20. Older tutorials fail; check the model versions page.
- The trial credit hides spending from budget alerts unless credits are excluded from the budget.

## GitHub

- A workflow's manual Run button appears only when its file is on the default branch. Use push triggers on this branch.
- The local Git user is not the repository owner. Federation rules need the owner shown by `gh repo view`.

## Samples

- Service dates in `samples/claims/` are relative to generation day. After about 160 days "approve" cases turn into
  `SERVICE_DATE_TOO_OLD`. Regenerate them.

## Local development

- Run one copy of the system at a time: a service started alone and the full system use the same ports.
- `python scripts/check.py --fix` before the gate saves a round trip on formatting.
