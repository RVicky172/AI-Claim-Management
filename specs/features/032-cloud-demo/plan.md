# 032 — Google Cloud Demo · Implementation Plan

**Spec:** `./spec.md` · **Status:** In use since 2026-12-23, on the user's request; not reviewed separately

## Approach

**§1 One `up`, checked in parts.** Kafka takes about half an hour, everything else about ten minutes. Terraform creates both side by side, but locks its state
meanwhile. So Kafka is not started alone: the base is applied first, which takes about a minute, then one complete `up`. The web services are checked while Kafka is
still being created, the Kafka readers after it. Topics are Terraform code (`kafka.tf`) and can be added later without a new cluster.

**§2 Order of the checks.** web → claims-api → ai-pre-adjudication → sign-in → admin creates a user → Kafka → claims-worker → data-uploader →
adjudicator → samples → BigQuery. Each needs only those before it.

**§3 One button.** `release.yml` gets the choice `all`. A matrix calls the existing `check.yml` and `deploy.yml` once per service. `deploy` waits for all
checks. `fail-fast` is off, so that a failure does not interrupt another deployment halfway. `deploy.py` does not change.

**§4 Down** in the evening, when the user says so.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `.github/workflows/release.yml` | modify | The choice `all` |
| `tests/repo/test_workflows.py` | modify | AC-9 |
| `docs/gcp/`, service READMEs, `specs/roadmap.md` | modify | What now really runs, and the two steps |

## Test Approach

| AC | How | Type |
| --- | --- | --- |
| AC-9 | `tests/repo/test_workflows.py` | unit |
| all others | Real runs on Google Cloud, results noted in `tasks.md` | manual |

## Risks & Mitigations

- The virtual machine cannot reach images, Kafka or Cloud Run without a public address → checked first after `up`; log of its start script.
- The three rights of `claimsUserAdmin` are not enough → AC-6 is tried while Kafka is still being created.
- Gemini reads a sample differently than the fake reader → a doubtful claim goes to a person; recorded, not hidden.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ⚠️ | Spec, plan and start on one day, on the user's request; review follows |
| II. Test-gated delivery | ✅ | The button is tested first |
| III. Small dependencies | ✅ | None added |
| IV. Memory maintained | ✅ | D-055 |
| VII. AI reports, rules decide | ✅ | Unchanged |
| VIII. Local first, cost aware | ✅ | Tried locally in 024 and 044; down the same day |
| IX. Secure and fictional | ✅ | No keys; the samples are fictional |
