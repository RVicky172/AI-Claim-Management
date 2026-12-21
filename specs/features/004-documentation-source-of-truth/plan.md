# 004 — Documentation Source of Truth · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

### §1 Audit current documentation authority

Review the root documentation index, the system/local/GCP indexes, service READMEs, infrastructure guidance and shared
contracts. Identify the existing canonical location for each topic and any descriptions that could be mistaken for an
authoritative duplicate. Preserve useful summaries and link them to the authority; do not copy schema or service-setting
details into a second source.

### §2 Publish the source map

Update the root `docs/README.md` with a compact source-of-truth table. Cover shared system rules, exact API/event
contracts, service behavior/settings, local runtime, and Google Cloud architecture/deployment. Use stable links to the
existing files and directories. Keep the existing documentation indexes and change-to-doc maintenance guidance aligned
with the map.

### §3 Verify ownership and consistency

Check that each service README is identified as canonical for its service, that claims-worker remains under claims-api,
and that exact schemas resolve to `shared/contracts/`. Check the system, local and GCP track entries against their
indexes and correct only directly conflicting references. Validate all local Markdown destinations and anchors.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `docs/README.md` | modify | Add the canonical source map and align the existing documentation-maintenance table |
| `docs/system/README.md` | review; modify only if needed | Confirm shared-system authority is clearly represented |
| `docs/local/README.md` | review; modify only if needed | Confirm local guidance points to the local runtime source |
| `docs/gcp/README.md` | review; modify only if needed | Confirm GCP target architecture/deployment sources are explicit |
| `services/{web,claims-api,adjudicator,ai-agent}/README.md` | review; modify only if needed | Confirm service-specific details and claims-worker ownership |
| `shared/eventkit/README.md` | review; modify only if needed | Confirm shared Kafka runtime authority |
| `shared/contracts/README.md` | review; modify only if needed | Confirm schemas are the canonical API/event definitions |
| `infra/local/README.md`, `compose.yaml` | review | Confirm distinction between runtime configuration and its explanation |
| `specs/architecture.md` | review; modify only if needed | Keep the architecture entry point consistent with the source map |
| `specs/features/004-documentation-source-of-truth/{spec,plan,tasks}.md` | modify | Record approved scope, implementation tasks and evidence |
| `specs/roadmap.md`, `specs/memory/{MEMORY,progress}.md` | modify | Track feature status and verified outcome |

## Data Structures & Interfaces

No application interfaces, contracts or runtime settings change. The documentation source map will identify existing
canonical locations:

- Shared requirements and policies: `docs/system/`
- Exact API and event schemas: `shared/contracts/`
- Service-specific responsibility, settings and commands: each service/library README
- Actual local runtime configuration: `compose.yaml`; local runtime explanation and stand-in limits:
  `infra/local/README.md`
- Local developer workflow: `docs/local/`
- Google Cloud target architecture and deployment: `docs/gcp/`

## Techniques

- Keep repository Markdown as the canonical documentation source; add no documentation platform or dependency.
- Prefer links to canonical content over copying detailed schemas, settings or configuration.
- Keep operational configuration files authoritative for what actually runs; explanatory docs describe their purpose
  and limitations.
- Use a repository-wide Markdown destination and heading-anchor check; add no permanent checker tooling for this
  documentation-only change.

## Test Approach

| AC | Test/evidence | Type |
| --- | --- | --- |
| AC-1 | Confirm the root index maps each required topic to one canonical location | Manual review |
| AC-2 | Check the map against all four service READMEs and shared eventkit; confirm claims-worker is under claims-api | Manual review |
| AC-3 | Confirm API/event schemas are linked from `shared/contracts/` and documentation links there rather than redefining schemas | Link and manual review |
| AC-4 | Check all three track sources and at least four change-to-document rows | Manual review |
| AC-5 | Resolve repository-wide Markdown destinations and heading anchors; run `python scripts/check.py` and `docker compose build` | Link check and project gates |

## Risks & Mitigations

- **Risk:** A source map could imply that a summary is a second authority. **Mitigation:** Label each canonical
  location explicitly and link summaries to it; keep exact schemas in `shared/contracts/`.
- **Risk:** Local configuration and explanatory documentation can drift. **Mitigation:** Name `compose.yaml` as
  authoritative for running services and ports; use `infra/local/README.md` for stand-in behavior and limitations.
- **Risk:** Planned GCP guidance may be mistaken for deployed behavior. **Mitigation:** Preserve its planned status
  labels and verify the source map against the GCP index.
- **Risk:** Review finds conflicts outside the planned index change. **Mitigation:** Correct only directly conflicting
  references within the approved scope; ask before broad rewrites.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Scope approved; this is documentation-only work |
| II. Test-gated delivery | ✅ | Link/manual checks plus required fast gate and Compose build |
| III. Simplicity and small dependencies | ✅ | No new tooling or dependencies |
| IV. Memory is maintained | ✅ | Update roadmap and project memory at verification |
| V. Services are independent | ✅ | No service code or contracts change |
| VI. Events are never lost and safe to repeat | ✅ | Event behavior is unchanged; schemas remain canonical in shared contracts |
| VII. AI reports, rules decide | ✅ | No behavior changes; preserve existing documentation |
| VIII. Local first, cost aware | ✅ | Keep local workflow independent of GCP |
| IX. Secure and fictional by default | ✅ | No credentials or real personal/company data added |
| X. Asynchronous Python | ✅ | No runtime changes |
