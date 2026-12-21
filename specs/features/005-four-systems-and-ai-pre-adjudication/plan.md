# 005 — Four Systems and the AI Pre-Adjudication Service · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

The work lands as **two commits**, in this order, each leaving `python scripts/check.py` green (spec NFR). The baseline
is the uncommitted feature 003 state (spec Q6).

### §1 Baseline

1. Run `python scripts/check.py` on the 003 state and record the time. If it fails, stop and report: 005 does not fix
   003.
2. Save the list of every heading in `docs/system/*.md`, `docs/local/*.md` and `docs/gcp/*.md` to
   `specs/features/005-*/headings-before.txt`. AC-5 is checked against this list and the file is deleted at verify.

### §2 Commit A: the rename (AC-9 to AC-14)

A mechanical rename with no change in behaviour. The order keeps each step checkable:

1. **Repository test first** (`tests/repo/test_names.py`): it searches every tracked text file for `ai-agent`,
   `ai_agent`, `AI_AGENT` and `AI agent` (case-insensitive), with an explicit allow-list (§Interfaces). It fails until
   the rename is done.
2. **Service folder and package.** Delete `services/ai-agent/.venv` and the caches first (the venv holds absolute paths,
   and Windows locks open files). Then `git mv services/ai-agent services/ai-pre-adjudication` and
   `git mv .../ai_agent .../ai_pre_adjudication`. Inside the service: `pyproject.toml` `name = "ai-pre-adjudication"` and
   mypy `files`, then `uv lock` to rewrite the project's own entry in `uv.lock`. Third-party versions must not change
   (checked by diffing `uv.lock`). The `Dockerfile` gets `COPY`, `--refresh-package` and `CMD`. Imports,
   `files("ai_pre_adjudication")`, the logger name, and the log field `"service": "ai-pre-adjudication"`.
3. **Contract.** `git mv shared/contracts/openapi/ai-agent.v1.yaml ai-pre-adjudication.v1.yaml`. Change only the
   `info.title` and `description` text there, and only descriptions in `claims-api.v1.yaml` and
   `claim.adjudicated.v1.schema.json`. `shared/contracts/README.md` gets the new row. Run `npm run api-types` in
   `services/web` (one description changes).
4. **Adjudicator.** Settings `AI_PRE_ADJUDICATION_URL` and `AI_PRE_ADJUDICATION_AUTH`, with the same checks and
   messages under the new names. The test in `tests/test_settings.py` is updated first (AC-13). The module `agent.py`
   becomes `pre_adjudication.py` (decision P1). Comments, docstrings, test names and the README.
5. **Compose and scripts.** The compose service `ai-pre-adjudication`, the adjudicator's `AI_PRE_ADJUDICATION_URL:
   http://ai-pre-adjudication:8080` and `depends_on`. The port stays `127.0.0.1:8090`. `scripts/generate_sample_documents.py`
   (the `FAKE_ANSWERS` path and docstring), and the box labels in `scripts/draw_diagrams.py`. Repository tests:
   `test_structure.py` and `test_check.py`.
6. **Web text.** "AI agent" → "AI pre-adjudication" in `SignIn.tsx`, `AiResult.tsx`, `api.ts` and the matching test.
7. **Documents and specs.** Replace the name in every current document: `docs/`, the service READMEs, `infra/local`,
   `specs/architecture.md`, `testing-strategy.md`, `constitution.md` (wording only, PATCH bump),
   `memory-management.md`, `roadmap.md`, `CLAUDE.md` and `README.md`. The Google Cloud names on paper change too:
   `sa-ai-agent` → `sa-ai-pre-adjudication` and the Cloud Run service name in GCP LLD 4.9 and 4.10. Diagram
   `17-ai-agent.mmd` becomes `17-ai-pre-adjudication.mmd`. Add the glossary entry (AC-14).
8. **Wire check (AC-10).** A throwaway script compares every contract file with its `git show HEAD:` version, with
   `description`, `title` and `summary` keys removed recursively. It must print no difference, and the output goes in
   the task's Result note. A database check: `git diff --stat` shows no file under `*/migrations/` and no change to
   the `Table`/`Column` lines in `database.py`.
9. `python scripts/check.py`, `docker compose build`, then once by hand: `docker compose down`, then
   `docker compose up --build --wait` (the old `ai-agent` container is removed by `--remove-orphans`). Submit sample 01
   and see `APPROVED` (AC-12).

### §3 Commit B: documentation as four systems (AC-1 to AC-8)

**Layout** (spec Q3, Q4):

```
docs/
  README.md                     index: the four systems, then shared, local, gcp
  systems/
    README.md                   system context: the four systems, every connection and contract (AC-3)
    claims/README.md            web, claims-api, claims-worker
    integration/README.md       Kafka topics, contracts, eventkit, outbox, retries, dead letters, replay
    ai-pre-adjudication/README.md
    adjudication/README.md
  shared/                       renamed from docs/system/ (git mv): requirements, repository and teams,
                                users and access, failure handling, glossary
  local/  gcp/                  unchanged in place
```

**Fixed headings for each system README (AC-2):** `Purpose` · `Services` · `Data it owns` · `Produces and consumes` ·
`Never` · `Settings` · `Local and Google Cloud` · `Design` · `Diagrams`. "Settings" links to the service READMEs and
does not copy them (D-035: one source per fact).

**Splitting the detailed design** (`05-detailed-design.md`, 240 lines) into the `Design` part of each system. The section
numbers stay in the headings (`### 4.6 Adjudication rules`), so that "4.6" in code comments and the testing strategy
still means the same thing:

| Section | Goes to |
| --- | --- |
| 4.1 REST API, 4.2 Upload and submit, 4.3 Claim states, 4.4 claims tables | Claims |
| 4.4 adjudication tables, 4.6 Adjudication rules, 4.12 Human review and AI feedback | Adjudication |
| 4.5 Event processing | Integration |
| 4.7 AI agent → "4.7 AI pre-adjudication" | AI pre-adjudication |
| 4.8 Code structure inside a service | `docs/shared/02-repository-and-teams.md` |

`05-detailed-design.md` is then deleted. Each of its 44 inbound references is pointed at the new place (by anchor where
there is one). Code comments that name the file (`rules.py`, `reviews.py` and others) are only comments, so the
services behave the same. The link test (`test_docs.py`) catches any reference that is missed.

**Other updates:** every service README gets a `**System:**` line (AC-4). The `docs/README.md` "Source of truth" and
"Keeping the documents current" tables point at the system sections. `CLAUDE.md` Key Docs and `specs/architecture.md`
get the new paths, and `docs/shared/README.md` replaces `docs/system/README.md`.

### §4 Diagrams (inside commit B)

1. Review 01 to 21 against the code, one by one, and record kept, changed or removed in the task's Result note
   (AC-6). Corrections go into `scripts/draw_diagrams.py` or the `.mmd` file, never into the SVG.
2. **New `00-systems`** (a box diagram in `draw_diagrams.py`). There are four dashed group frames, each labelled with
   its system name, with the services inside them. Kafka and the contracts sit in the Integration frame. Arrows are
   labelled with the topic or contract, and the existing colour key is used (AC-7). It is shown on `docs/systems/README.md`.
3. Each system README embeds the diagrams that belong to it. Diagrams stay in `docs/gcp/diagrams/` (decision P2).
4. Draw everything again, run the drawing a second time, and expect `git status` to show no SVG change (AC-8).

### §5 No Mermaid (AC-15, added 2026-12-21)

The user asked for no Mermaid diagrams. All ten are redrawn by `scripts/draw_diagrams.py`, which already draws the box
diagrams with plain SVG and only the standard library:

| Kind | Diagrams | How |
| --- | --- | --- |
| Flow | 02 context, new 22 CI/CD (deployment guide 5.5) | Existing `box` and `arrow` |
| Sequence | 03, 10, 11, 17, 19 | New `Diagram.sequence(...)`: participant boxes, dashed lifelines, numbered messages (solid; dashed for answers), shaded stages, `alt` frames and notes |
| State | 12 | Existing `box` and `arrow`, states in the colours of their outcome |
| Tables | 13, 14 | New `Diagram.table(...)`: one box per table, a row per column (type, name, key, note), relationship lines |

Each keeps its number and file name (`NN-name.svg`), so no link changes. Then the `.mmd` files, `mermaid()`, `--mermaid`,
the seed setting and the README's Node and Chrome steps are deleted. A repository test fails on any `.mmd` file or
```` ```mermaid ```` block. The Mermaid learning of 2026-12-21 is deleted, because it is no longer true.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `services/ai-agent/` → `services/ai-pre-adjudication/` | rename | Folder, package `ai_pre_adjudication`, `pyproject.toml`, `uv.lock`, `Dockerfile`, tests, README |
| `services/adjudicator/adjudicator/settings.py`, `agent.py` → `pre_adjudication.py`, `messages.py`, tests, README | modify | New setting names, module name, wording |
| `shared/contracts/openapi/ai-agent.v1.yaml` → `ai-pre-adjudication.v1.yaml` | rename | Text only |
| `shared/contracts/openapi/claims-api.v1.yaml`, `events/claim.adjudicated.v1.schema.json`, `README.md` | modify | Descriptions only |
| `services/web/src/api-types.ts`, `SignIn.tsx`, `AiResult.tsx`, `api.ts`, `review-page.test.tsx` | modify | Generated description, page text |
| `compose.yaml`, `infra/local/README.md` | modify | Service name, settings |
| `scripts/generate_sample_documents.py`, `scripts/draw_diagrams.py` | modify | Paths, labels, new diagram 00 |
| `tests/repo/test_names.py` | new | AC-9 |
| `tests/repo/test_systems.py` | new | AC-1 to AC-4 |
| `tests/repo/test_structure.py`, `test_check.py`, `test_docs.py` | modify | New service name; `docs/shared` path in the identity test |
| `docs/systems/**` | new | Four system sections and the context page |
| `docs/system/` → `docs/shared/` | rename | Shared documents; `05-detailed-design.md` split and deleted |
| `docs/README.md`, `docs/local/*`, `docs/gcp/*`, `docs/gcp/diagrams/*` | modify | Links, name, diagrams |
| Service READMEs, `README.md`, `CLAUDE.md`, `specs/architecture.md`, `testing-strategy.md`, `constitution.md`, `roadmap.md`, `memory-management.md` | modify | Name and paths |
| `specs/memory/decisions.md`, `progress.md`, `MEMORY.md`, `learnings.md` | modify | Memory (appended, history untouched) |

## Data Structures & Interfaces

```python
# tests/repo/test_names.py
OLD_NAME = re.compile(r"ai[-_ ]agent", re.IGNORECASE)  # matches ai-agent, ai_agent, AI_AGENT, AI agent
ALLOWED = {  # history and the one glossary line
    "specs/features/005-four-systems-and-ai-pre-adjudication/",
    "specs/features/0[0-2][0-9]-*/",  # earlier features: history (glob, all but 005)
    "specs/memory/decisions.md",
    "specs/memory/progress.md",
    "specs/memory/learnings.md",
    "docs/shared/06-glossary.md",  # "Formerly: AI agent"
}


def tracked_text_files(root) -> list[Path]: ...  # `git ls-files`, skipping binary and lock files


# tests/repo/test_systems.py
SYSTEMS = ["claims", "integration", "ai-pre-adjudication", "adjudication"]
HEADINGS = [
    "Purpose",
    "Services",
    "Data it owns",
    "Produces and consumes",
    "Never",
    "Settings",
    "Local and Google Cloud",
    "Design",
    "Diagrams",
]
SERVICE_SYSTEM = {
    "web": "claims",
    "claims-api": "claims",
    "ai-pre-adjudication": "ai-pre-adjudication",
    "adjudicator": "adjudication",
}
# AC-1: docs/README.md links each docs/systems/<s>/README.md
# AC-2: each system README has HEADINGS as "## " headings, in this order
# AC-3: every topic in infra/local/create-topics.sh and every file in shared/contracts/{openapi,events}
#       is named in docs/systems/README.md
# AC-4: services/<name>/README.md links docs/systems/<SERVICE_SYSTEM[name]>/README.md
```

Settings (adjudicator), same rules as before:

| Old | New | Rule |
| --- | --- | --- |
| `AI_AGENT_URL` | `AI_PRE_ADJUDICATION_URL` | Required; `http://` or `https://`; `https://` when auth is `google` |
| `AI_AGENT_AUTH` | `AI_PRE_ADJUDICATION_AUTH` | Required; `none` or `google` |

The old names are not accepted as a fallback: nothing is deployed, and a silent alias would hide a stale setting.

## Techniques

- **Moves with `git mv`**, so history follows the files (`git log --follow`).
- **Edits from Python with `read_bytes`/`write_bytes`** and UTF-8, keeping each file's line endings. On Windows,
  `write_text` adds CRLF and `read_text` defaults to cp1252 (learnings, 2026-12-21).
- **Text replacement is not done blindly.** The replacements, in order: `ai_agent` → `ai_pre_adjudication`,
  `AI_AGENT_` → `AI_PRE_ADJUDICATION_`, `ai-agent` → `ai-pre-adjudication`, `AI agent` → `AI pre-adjudication`, and
  `the agent` / `agent` reviewed by hand. After each, the diff is read. The allow-listed history files are never touched.
- **`uv lock`** only rewrites the project's own entry. A `git diff uv.lock` showing any third-party version change is
  undone with `uv lock --locked`, and the cause is checked.
- **Mermaid drawing** needs Node.js and Chrome (`docs/gcp/diagrams/README.md`). The box diagrams need only Python.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1 | `tests/repo/test_systems.py::test_index_links_every_system`, plus `test_docs.py` (links resolve) | repository |
| AC-2 | `test_systems.py::test_each_system_has_the_fixed_headings`; content by manual review | repository + manual |
| AC-3 | `test_systems.py::test_context_page_names_every_topic_and_contract`; manual review of the diagram | repository + manual |
| AC-4 | `test_systems.py::test_each_service_readme_names_its_system` | repository |
| AC-5 | Compare `headings-before.txt` with the new headings, by hand; result in the task note | manual |
| AC-6 | Diagram-by-diagram review, recorded in the task note | manual |
| AC-7 | Look at `00-systems.svg` | manual |
| AC-8 | Draw twice, `git status` shows no SVG change | manual |
| AC-9 | `tests/repo/test_names.py::test_old_name_is_gone` (plus a test that the checker finds a planted name) | repository |
| AC-10 | Throwaway structure diff of contracts against `HEAD`; no migration or column diff | manual, recorded |
| AC-11 | `python scripts/check.py`, time recorded | check run |
| AC-12 | `docker compose up --build --wait`, sample 01 by hand → `APPROVED` | manual, once |
| AC-13 | `services/adjudicator/tests/test_settings.py` (missing or invalid new names, error names them) | unit |
| AC-14 | Glossary line, decision D-036 | manual |

## Risks & Mitigations

- **A missed reference breaks a service at runtime but not in the fast tests** (for example a compose setting name).
  Mitigation: `test_names.py` covers every tracked file, the adjudicator refuses to start without the new setting,
  and AC-12 is run by hand.
- **Windows file locks on the folder rename** (VS Code, a running Python, `.venv`). Mitigation: delete `.venv` and the
  caches, close terminals in that folder, `docker compose down` first. If `git mv` still fails, stop and ask.
- **`uv lock` upgrades third-party packages.** Mitigation: diff `uv.lock` (§Techniques).
- **Splitting the detailed design loses or duplicates text.** Mitigation: move sections whole, without rewording them
  in the same step. Use the headings list (AC-5) and run the link test after each move.
- **Mermaid needs Chrome and a Node download.** Mitigation: a **spike task first** that redraws one `.mmd` diagram unchanged
  and expects an identical SVG. If the tool output differs from the committed SVGs (another version), stop and ask
  whether to redraw all with the current version.
- **Large diff on uncommitted 003 work** (spec Q6). Mitigation: §1 baseline; commits A and B contain only 005 changes
  plus what 003 left in the same files. That mix is unavoidable and is noted in the commit message.
- **`docker compose up` keeps an orphan `ai-agent` container.** Mitigation: `docker compose down --remove-orphans`
  before AC-12.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec 005 approved 2026-12-21 |
| II. Test-gated delivery | ✅ | Two new repository tests, AC-13 unit test first; all within the 10 s gate; no slow test added |
| III. Small dependencies | ✅ | No new dependency |
| IV. Memory maintained | ✅ | D-036 logged; progress, MEMORY and learnings at verify |
| V. Services are independent | ⚠️ | One change touches ai-pre-adjudication, adjudicator, web and a contract. Justified: a rename with no wire change (AC-10), so no service depends on another's code or timing. Done as its own commit, contract text first |
| VI. Events never lost, safe to repeat | ✅ | No event, topic or consumer behaviour changes |
| VII. AI reports, rules decide | ✅ | The new name states it; the service's behaviour is unchanged |
| VIII. Local first, cost aware | ✅ | Local only; no cloud resource |
| IX. Secure and fictional | ✅ | No names, secrets or data added; Cloud identity names change on paper only |
| X. Asynchronous Python | ✅ | No new I/O |

## Decisions (approved 2026-12-21: P1 to P4 as proposed; §5 added at the user's request)

- **P1:** Should the adjudicator's module `agent.py` become `pre_adjudication.py`? _Proposed:_ yes, so that "agent" is no
  longer used for this service anywhere.
- **P2:** Should the diagrams stay in `docs/gcp/diagrams/`, even though most now serve every track? _Proposed:_ yes for
  this feature, to keep the change smaller. Moving them to `docs/diagrams/` can be a later change.
- **P3:** The log field `service` changes from `ai-agent` to `ai-pre-adjudication`. Nothing reads it yet (no cloud
  logs or dashboards exist). _Proposed:_ change it.
- **P4:** The constitution text changes for the new name. _Proposed:_ a PATCH version bump with the reason in D-036.
