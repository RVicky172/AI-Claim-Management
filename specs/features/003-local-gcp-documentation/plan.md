# 003 — Local and Google Cloud Documentation · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved

## Approach

### §1 Give shared system guidance its own folder

Move requirements, repository/team ownership, users/access and failure handling into `docs/system/`, because they apply
to both runtime tracks. Add a system README as their ordered index. Keep `docs/README.md` as the overall entry point,
linking to the system and environment track indexes.

### §2 Separate the two runtime tracks

Number filenames consecutively within each directory: system `01`–`04`, local `01`, and GCP `01`–`04`. Each track
README lists the same filenames in order. Retain existing numbered subsection anchors because code, specs and docs use
them as stable references; make clear they are section identifiers rather than track file numbers. Keep the GCP design
diagrams and their sources in `docs/gcp/diagrams/`.

### §3 Make the local guide match the running system

Update the local guide's relative links and commands. Expand `infra/local/README.md` with a service-to-container and
stand-in map based on `compose.yaml`, including claims-worker as the worker mode of claims-api. State what the
emulators do not prove, retaining the existing explicit warnings.

### §4 Make the Google Cloud set explicit and service-aligned

Keep the current HLD and LLD content in the GCP track, label cloud deployment details as the target until feature 030
and later cloud work is implemented, and link to service READMEs and contracts. Keep local-only startup instructions
out of the GCP deployment guide. Align the service README links and responsibility summaries with the current
services: web, claims-api (including claims-worker), adjudicator, ai-agent, and shared eventkit.

### §5 Update references and verify the whole documentation set

Update repository, project, constitution, testing-strategy, infrastructure, service documentation and code comments
that point to moved or renumbered files. Preserve historical feature evidence while fixing links to current docs.
Check Markdown links and runnable local commands against the repository; do not run any `gcloud` command or create
cloud resources. Update feature evidence and project memory only after verification.

### §6 Keep numbering local to each track

Use descriptive sequential filenames: system requirements, repository/team ownership, users/access, failure handling;
local development/testing; GCP account setup, HLD, LLD, deployment. Update the root index, all three track READMEs and
every repository link together. Document that existing section-number anchors remain stable.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `docs/README.md` | modify | Preserve the existing track-based index; point to the new local/GCP indexes and diagrams |
| `docs/local/README.md` | new | Local track reading order |
| `docs/local/01-development-and-testing.md` | rename, modify links | Local setup, development, testing and troubleshooting |
| `docs/gcp/README.md` | new | Google Cloud track reading order and planned/implemented status |
| `docs/gcp/01-account-and-cli-setup.md` | rename, modify links | Cloud account and CLI setup |
| `docs/gcp/02-high-level-design.md`, `docs/gcp/03-low-level-design.md` | rename, modify status and links | GCP high- and low-level design |
| `docs/gcp/04-deployment-guide.md` | rename, modify | Cloud-only deployment and operations instructions |
| `docs/gcp/diagrams/` | move | GCP design diagrams, sources and index |
| `docs/system/README.md`, `docs/system/01-requirements.md` to `04-failure-handling.md` | new, move, rename | Ordered shared system guidance |
| `infra/local/README.md` | modify | Map running Compose services to local stand-ins and GCP counterparts |
| `infra/README.md` | modify links | Link to local and cloud track indexes |
| `services/{web,claims-api,adjudicator,ai-agent}/README.md` | modify links and service references | Link service guidance to the correct environment docs |
| `shared/eventkit/README.md` | modify links | Link shared Kafka behavior to current docs |
| `README.md`, `CLAUDE.md` | modify links | Keep contributor entry points current |
| `specs/constitution.md`, `specs/testing-strategy.md`, `specs/architecture.md` | modify links | Keep normative/project guidance aligned with moved docs |
| Existing `specs/features/**` and `specs/memory/**` references | modify links as needed | Avoid broken references to moved design docs |
| `specs/features/003-local-gcp-documentation/{spec,plan,tasks}.md` | modify | Record tasks, evidence and final acceptance |
| `specs/roadmap.md`, `specs/memory/{MEMORY,progress}.md` | modify | Record completion and current project state |

## Data Structures & Interfaces

No application interfaces, contracts, schemas or runtime configuration change. Documentation paths become:

- Shared/system: `docs/system/README.md` and `docs/system/01-requirements.md` through
  `docs/system/04-failure-handling.md`
- Local: `docs/local/README.md`, `docs/local/01-development-and-testing.md`
- Google Cloud: `docs/gcp/README.md`, numbered account/HLD/LLD/deployment docs and `docs/gcp/diagrams/`

## Techniques

- Move existing documents without rewriting their contents wholesale; use the approved sequential filenames while
  retaining numbered section anchors to reduce churn in external references.
- Use relative Markdown links appropriate to each file's new location.
- Number filenames sequentially within each track; retain established subsection anchors for reference stability.
- Derive the local service/stand-in mapping from `compose.yaml` and `infra/local/README.md`; do not infer cloud
  deployment status from the target HLD.
- Validate Markdown destinations with a temporary read-only link check and inspect changed links. No dependency or
  automated test tooling is added.

## Test Approach

| AC | Test/evidence | Type |
| --- | --- | --- |
| AC-1 | Review root index and both track indexes for clear categories and reading order | Manual review |
| AC-2 | Follow local index through local setup, development, checks and troubleshooting; ensure its commands do not require cloud access | Manual review |
| AC-3 | Compare local service/stand-in table and limitations with `compose.yaml` and `infra/local/README.md` | Manual review |
| AC-4 | Review GCP HLD/LLD coverage and verify service/runtime details against current code and cloud roadmap status | Manual review |
| AC-5 | Check README coverage, responsibilities, contracts, settings, and check commands for each service and eventkit | Manual review |
| AC-6 | Resolve relative Markdown links repository-wide; run documented fast local checks where practical; verify GCP work remains labeled planned | Link check and manual review |
| AC-7 | Review the root index's documentation-maintenance matrix against the changed service, contract, local and GCP areas | Manual review |
| AC-8 | Check the system folder has four sequential docs and its README lists them in order | Manual review and link check |
| AC-9 | Check local/GCP filenames and README lists run consecutively from 01 and verify existing anchors | Manual review and link check |

## Risks & Mitigations

- **Risk:** Moving diagrams breaks links from shared documents or source-generation scripts. **Mitigation:** inspect all
  diagram references, update shared links and generator references if any, then run diagram-source validation if
  available.
- **Risk:** Existing uncommitted changes in `docs/README.md` are overwritten. **Mitigation:** integrate edits into the
  current version and do not restore or replace the file wholesale.
- **Risk:** Cloud target details may be mistaken for deployed behavior. **Mitigation:** label the GCP design and
  deployment docs clearly and verify roadmap/memory state without running cloud commands.
- **Risk:** Old feature records contain historical paths. **Mitigation:** update links that refer to current moved docs
  while retaining the historical acceptance text and results.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Feature 003 is approved; this is documentation-only work |
| II. Test-gated delivery | ✅ | Verify links and documented local commands; no slow integration/e2e tests are needed for doc-only changes |
| III. Simplicity and small dependencies | ✅ | No new libraries or tooling |
| IV. Memory is maintained | ✅ | Update progress, current state, roadmap and architecture reference |
| V. Services are independent | ✅ | Clarify service boundaries; change no code or contracts |
| VI. Events are never lost and safe to repeat | ✅ | Preserve and cross-reference existing event behavior |
| VII. AI reports, rules decide | ✅ | Keep the distinction explicit in GCP design docs |
| VIII. Local first, cost aware | ✅ | Local path requires no cloud resources; no cloud actions |
| IX. Secure and fictional by default | ✅ | Retain fictional-data and credential warnings; document least-privilege target |
| X. Asynchronous Python | ✅ | No runtime changes |
