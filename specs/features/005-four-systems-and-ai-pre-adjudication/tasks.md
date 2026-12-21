# 005 — Four Systems and the AI Pre-Adjudication Service · Tasks

**Plan:** `./plan.md`
Legend: `[P]` = can run in parallel with the previous task. Each task lists files and the proving test.
Test-first: each "tests" task must fail before its paired implementation makes it pass.
When a task is done, tick it and add an indented **Result (YYYY-MM-DD):** note: what was done, numbers measured,
anything surprising or deferred.

Two commits (plan §2 and §3): T010 to T029 are **commit A** (the rename), and T030 to T059 are **commit B** (four
systems and diagrams). Commit A is finished, checked and committed before T030 starts. Edit files from Python with
`read_bytes`/`write_bytes` (learnings 2026-12-21). Never touch the allow-listed history files.

## Setup

- [x] **T001** — Baseline (plan §1.1): run `python scripts/check.py` on the uncommitted 003 state and record the time.
      If it fails, stop and report · files: none · test: the check run itself
      **Result (2026-12-21):** First run failed on `repository: format`: ruff also formats the Python block in this feature's `plan.md`. Not 003's fault; fixed with `ruff format` on that file. Then all 6 green, 5.8 s.
- [x] **T002** [P] — Headings list (plan §1.2): write every `#`/`##`/`###` heading of `docs/system/*.md`,
      `docs/local/*.md` and `docs/gcp/*.md`, with its file, to `specs/features/005-*/headings-before.txt` · files:
      `headings-before.txt` · test: the file lists the 05-detailed-design sections 4.1 to 4.8 and 4.12
      **Result (2026-12-21):** 106 headings from 14 files, including 05-detailed-design 4.1 to 4.8 and 4.12 and the three `###` headings under 4.5.
- [x] **T003** [P] — Spike (plan Risks): redraw one unchanged Mermaid diagram (`12-claim-states.mmd`) and check that its SVG
      is byte-identical. If it differs, stop and ask whether to redraw every diagram with the current tool version. Undo
      any change · files: none kept · test: `git status` shows no change after the redraw
      **Result (2026-12-21):** Ran the full drawing (box and Mermaid) on the 21 diagrams. Every box diagram and 9 of the 12 Mermaid ones were byte-identical. `02-context`, `13-claims-database` and `14-adjudication-database` changed on every run, including between two runs: only path coordinates, no text. Cause: mermaid-cli 12.2.0 draws those shapes with a random generator. With `"handDrawnSeed": 1` in the config, two runs gave identical files (02 and 13 tested). Not tool drift, so the plan stands: T044 adds the seed to `scripts/draw_diagrams.py` and the three SVGs are drawn once more. All SVGs restored and checked against a backup. A Mermaid run takes about 17 s.

## Commit A — rename (plan §2)

### Tests first

- [x] **T010** — `tests/repo/test_names.py`: `OLD_NAME`, `ALLOWED`, `tracked_text_files()` (from `git ls-files`, skips
      binary and lock files). `test_checker_finds_a_planted_name` runs on `tmp_path`, and `test_old_name_is_gone` runs
      on the repository and fails now · files: `tests/repo/test_names.py` · test: the planted test passes; the
      repository test fails, listing today's files
      **Result (2026-12-21):** `tests/repo/test_names.py`: paths allow-listed by glob (earlier features, dated memory, the test itself); in a glossary only a line with "former name" may use it; file names are checked too. Files come from `git ls-files --cached --others --exclude-standard`, so new files count. The planted test passes; `test_old_name_is_gone` fails with 231 hits in 84 files (0.12 s).
- [x] **T011** [P] — Adjudicator settings tests for the new names: missing `AI_PRE_ADJUDICATION_URL` or `_AUTH` is
      refused and the error names the new setting; invalid auth value; `http://` with `google` refused. Update
      `tests/test_service.py` and `conftest.py` to the new names · files: `services/adjudicator/tests/test_settings.py`,
      `test_service.py`, `conftest.py` · test: they fail against today's `settings.py` (AC-13)
      **Result (2026-12-21):** `test_settings.py` and `test_service.py` use `AI_PRE_ADJUDICATION_URL`/`_AUTH` and host `ai-pre-adjudication`; new `test_the_old_names_are_not_read` (only the old names set: refused, naming the new one). 16 fail against today's `settings.py`, as intended; T022 makes them pass. The contract path in `conftest.py` waits for T021.

### Core

- [x] **T020** — Folder and package (plan §2.2). Stop the containers (`docker compose down --remove-orphans`), delete
      `services/ai-agent/.venv` and the caches, then `git mv services/ai-agent services/ai-pre-adjudication` and
      `git mv ai_agent ai_pre_adjudication`. In `pyproject.toml`: `name` and mypy `files`. Run `uv lock` and diff `uv.lock`
      (only the project's own entry may change). `Dockerfile` `COPY`, `--refresh-package` and `CMD`. Imports,
      `files("ai_pre_adjudication")`, the logger name, and the log field `service` (P3). Tests, comments and README
      wording · files: `services/ai-pre-adjudication/**` · test: `python scripts/check.py ai-pre-adjudication` green
      **Result (2026-12-21):** The containers were running; stopped with `docker compose down --remove-orphans` (data kept). Deleted `.venv` and the caches, then two `git mv`s with no lock problem. Inside the service: package, imports, `files()`, logger `ai_pre_adjudication`, log field `service: ai-pre-adjudication` (P3), FastAPI title "AI Pre-Adjudication API", Dockerfile, README. `uv lock` changed exactly one line (the project's own name); no third-party version moved. `check.py ai-pre-adjudication`: 13.9 s on the first run (new venv), 3.1 s after.
- [x] **T021** — Contract (plan §2.3): `git mv` to `openapi/ai-pre-adjudication.v1.yaml`; change only `info.title` and
      descriptions there, in `claims-api.v1.yaml` and in `claim.adjudicated.v1.schema.json`; update
      `shared/contracts/README.md`; update the contract path in the service and adjudicator tests and the sample script;
      `npm run api-types` · files: `shared/contracts/**`, `services/web/src/api-types.ts`,
      `services/*/tests/conftest.py`, `scripts/generate_sample_documents.py` · test: the contract tests of
      ai-pre-adjudication, adjudicator and web (`contract.test.ts`) green
      **Result (2026-12-21):** Done together with T020, because the service tests read the contract by path. `git mv` to `ai-pre-adjudication.v1.yaml`; title and description text only, also in `claims-api.v1.yaml`, `claim.adjudicated.v1.schema.json` and the contracts README. `npm run api-types` changed one description line. Sample script paths updated in T023.
- [x] **T022** — Adjudicator (plan §2.4): new setting names in `settings.py`; `git mv agent.py pre_adjudication.py` (P1)
      and its imports; wording in `messages.py`, `adjudication.py`, `rules.py`, `database.py` (comments only) and the
      README; rename `test_a_claim_too_old_never_reaches_the_ai_agent` and `tests/test_agent.py` · files:
      `services/adjudicator/**` · test: T011 now passes; `python scripts/check.py adjudicator` green
      **Result (2026-12-21):** `git mv agent.py pre_adjudication.py` and `test_agent.py` → `test_pre_adjudication.py` (P1). Also renamed, so that the adjudicator never calls the service an agent: class `PreAdjudication`, `FakePreAdjudication`, `pre_adjudication_url`/`_auth`, `pre_adjudication_schema`, log events `ai_pre_adjudication_unavailable` and `ai_pre_adjudication_answer_unusable`. The old-names test spells `AI_` + `AGENT_` in parts, so it really sets the old names. 7 lines became too long; shortened by hand. T011's 16 tests now pass; `check.py adjudicator` 1.9 s.
- [x] **T023** [P] — Compose, scripts and repository tests (plan §2.5): the compose service `ai-pre-adjudication`, the
      adjudicator's `AI_PRE_ADJUDICATION_URL`/`_AUTH` and `depends_on`; the port stays `127.0.0.1:8090`. The
      `FAKE_ANSWERS` path and docstring in `generate_sample_documents.py`; box labels in `draw_diagrams.py`.
      `tests/repo/test_structure.py` and `test_check.py` · files: `compose.yaml`, `scripts/*.py`, `tests/repo/*.py` ·
      test: `python scripts/check.py repository` green; `docker compose config` valid
      **Result (2026-12-21):** Compose service `ai-pre-adjudication`, adjudicator settings and `depends_on`; port still 8090; `docker compose config` valid. Sample script: path, docstring and two `why` texts (and the same text in `tests/samples/04` and `07` `claim.json`, which the script writes). Diagram labels. `test_structure.py`, `test_check.py`.
- [x] **T024** [P] — Web text (plan §2.6): `SignIn.tsx`, `AiResult.tsx`, `api.ts`, `review-page.test.tsx` · files:
      `services/web/src/**` · test: `python scripts/check.py web` green
      **Result (2026-12-21):** SignIn: "AI pre-adjudication reads the invoice; clear rules or a person decide." AiResult and its test: "No AI result. AI pre-adjudication did not answer for this claim." `api.ts` comment. `check.py web` green.
- [x] **T025** — Documents and specs (plan §2.7): replace the name in `docs/**`, the service READMEs, `infra/local/README.md`,
      `README.md`, `CLAUDE.md`, `specs/architecture.md`, `testing-strategy.md`, `memory-management.md`, `roadmap.md`
      and `constitution.md` (wording, PATCH bump with reason, P4). Change the Google Cloud names on paper
      (`sa-ai-pre-adjudication`, the Cloud Run service name in GCP LLD 4.9 and 4.10). `git mv` the diagram
      `17-ai-agent.mmd` → `17-ai-pre-adjudication.mmd` and its SVG, then redraw it. Rename LLD heading
      "4.7 AI agent" → "4.7 AI pre-adjudication" and fix its anchors. Add the glossary entry with the former name
      (AC-14) · files: as listed · test: `test_names.py` (T010) and `test_docs.py` green
      **Result (2026-12-21):** Docs, READMEs, `CLAUDE.md`, specs, `MEMORY.md`, roadmap (the 020 row now says "AI pre-adjudication service"). Constitution 1.3.0 → 1.3.1 (P4). `sa-ai-pre-adjudication` in GCP LLD 4.10 and the service README. Headings "4.7 AI pre-adjudication" and "9.6 AI pre-adjudication locally" with their anchors. `17-ai-agent.{mmd,svg}` → `17-ai-pre-adjudication` by `git mv`. Glossary entry with "Former name: AI agent (`ai-agent`)". Redrew diagrams 01, 03, 05, 15, 16 and 17 from their sources. 02, 13 and 14 were put back because they only change randomly (T003). The four box diagrams were rendered and checked by eye: the longer name fits. **Spec change (Changelog):** AC-9 got two more exceptions, links to the kept folder `020-ai-agent` and "AI agent" meaning a coding assistant (CLAUDE.md line 3, memory-management.md line 3); the test has planted cases for both. `python scripts/check.py`: all 6 green, 5.8 s.

### Integration

- [x] **T026** — Wire check (plan §2.8, AC-10): a throwaway script compares each contract file with
      `git show HEAD:<old path>`, with `description`, `title` and `summary` removed recursively, and must print no
      difference. Also check that `git diff --stat` touches no `*/migrations/*` file and that no `Table`/`Column` line
      changed. Paste the output into the Result · files: none kept (script in the scratchpad) · test: the output
      **Result (2026-12-21):** Throwaway script (scratchpad) compared every contract file with `git show HEAD:` (old path for the renamed one), with `description`, `title` and `summary` removed: "10 contract files compared, 0 problems". No file under `*/migrations/` changed. The two `Column("assessment", ...)` lines differ only in their comment (one comment shortened so the formatter keeps it on one line).
- [x] **T027** — Full gate and one hand run (plan §2.9, AC-11, AC-12): `python scripts/check.py` (record the time;
      must stay under 10 s); `docker compose build`; `docker compose up --build --wait --remove-orphans`, every service
      healthy, `ai-pre-adjudication` on `127.0.0.1:8090/docs`; submit sample `01-dental-approve` as
      `claimant@example.com` and see `APPROVED`. Then `docker compose down` · files: none · test: the runs
      **Result (2026-12-21):** `python scripts/check.py`: all 6 green, 5.8 s (same as the baseline). `docker compose build` ok. `docker compose up --build --wait --remove-orphans`: all 10 services up and healthy (storage has no health check), `ai-pre-adjudication` on `127.0.0.1:8090/docs` (200, title "AI Pre-Adjudication API"). Sample `01-dental-approve` as `claimant@example.com` via the e2e client (scratchpad script): submit 202, `APPROVED` after 2.1 s. The adjudicator's `claim_decided` and the service's request log share one trace ID, and the log field reads `service: ai-pre-adjudication`. Left the system running, because it was running before T020.
- [x] **T028** — Memory for commit A: `progress.md` entry, a `learnings.md` note if something cost >10 min · files:
      `specs/memory/*` · test: none
      **Result (2026-12-21):** `progress.md` entry; `MEMORY.md` current state. Learnings were added in T003 (Mermaid randomness, ruff formats Markdown code blocks); nothing new cost more than 10 minutes.
- [x] **T029** — **Commit A** after the user's go-ahead: `refactor: 005 rename ai-agent to AI pre-adjudication` (it
      also carries the uncommitted 003 changes in the same files; say so in the body) · test: `python scripts/check.py`
      green before committing
      **Result (2026-12-21):** Committed as `970bbb2` (105 files, with the uncommitted 003 work, said in the body) and pushed to `feature/claims-reimbursement-gcp-redesign`. `python scripts/check.py` green before (6.1 s).

## Commit B — four systems (plan §3) and diagrams (plan §4)

### Tests first

- [x] **T030** — `tests/repo/test_systems.py`: `test_index_links_every_system` (AC-1),
      `test_each_system_has_the_fixed_headings` (AC-2, order checked), `test_context_page_names_every_topic_and_contract`
      (AC-3, topics from `infra/local/create-topics.sh`, files from `shared/contracts/{openapi,events}`) and
      `test_each_service_readme_names_its_system` (AC-4). All fail now · files: `tests/repo/test_systems.py` · test:
      the four fail, naming the missing pieces
      **Result (2026-12-21):** `tests/repo/test_systems.py` has the four planned tests plus `test_every_service_has_a_system`, a guard that every folder in `services/` is placed in a system. The 4 planned tests failed with the missing pages, headings and lines (0.05 s); the guard passed.

### Core

- [x] **T031** — `git mv docs/system docs/shared` and fix every inbound link (44 files: docs, READMEs, specs,
      `CLAUDE.md`, code comments). Update `tests/repo/test_docs.py` if it names the path · files: as found by
      `grep docs/system` · test: `test_docs.py` green; `grep -r "docs/system/"` finds only history files
      **Result (2026-12-21):** `git mv docs/system docs/shared`. Replaced `docs/system/`, `../system/` and `](system/` in 25 files (docs, READMEs, specs, CLAUDE.md, code comments in `rules.py`, `reviews.py`, `database.py`, `auth.py`, `test_auth.py`). History files untouched. `test_docs.py` green.
- [x] **T032** — Skeletons: `docs/systems/README.md` and the four `docs/systems/<system>/README.md` files with the nine
      fixed headings and a one-line purpose each; link them from `docs/README.md` (the four systems first, then
      shared, local, gcp) · files: `docs/systems/**`, `docs/README.md` · test: AC-1 and AC-2 tests pass
      **Result (2026-12-21):** Context page and four system pages with a one-line purpose and the nine headings. `docs/README.md` now starts with "The four systems" and calls the shared group "Shared". `docs/shared/README.md` is titled "Shared documentation" (the first edit missed it because of CRLF). AC-1 and AC-2 tests pass.
- [x] **T033** — Move sections 4.1, 4.2, 4.3 and the claims tables of 4.4 into `docs/systems/claims/README.md` under
      `## Design`, whole and unchanged (`###` headings keep their numbers). Repoint their inbound links · files:
      `docs/shared/05-detailed-design.md`, `docs/systems/claims/README.md`, referrers · test: `test_docs.py` green
      **Result (2026-12-21):** Done with T034 and T035 in one scripted pass (scratchpad `split_design.py`). Sections were moved whole, with headings one level lower (`### 4.1 REST API`, which keeps the GitHub anchor `#41-rest-api`), and every relative link was recalculated for the new folder. Claims got 4.1, 4.2, 4.3 and "4.4 Claims database" (with the shared intro of 4.4 and the connections paragraph).
- [x] **T034** — Move the adjudication tables of 4.4, plus 4.6 and 4.12, to `docs/systems/adjudication/README.md`, and
      repoint the links (code comments in `rules.py`, `reviews.py`, `testing-strategy.md` rule 6) · files: as before ·
      test: `test_docs.py` green
      **Result (2026-12-21):** Adjudication got "4.4 Adjudication database" (with a two-line pointer to the shared intro), plus 4.6 and 4.12. Wording fixed while moving: "Agent failed" became "AI pre-adjudication failed", and the same for three rows of the 4.5 problem table ("Agent returns ...").
- [x] **T035** — Move 4.5 to `docs/systems/integration/README.md`, 4.7 to `docs/systems/ai-pre-adjudication/README.md`, and
      4.8 to `docs/shared/02-repository-and-teams.md`. Delete `05-detailed-design.md` and repoint the remaining links;
      renumber `docs/shared/06-glossary.md` → `05-glossary.md` only if the shared index needs it (otherwise leave it) ·
      files: as before, `docs/shared/README.md` · test: `test_docs.py` green; the file is gone
      **Result (2026-12-21):** Integration got 4.5 and AI pre-adjudication got 4.7. 4.8 became "6.8 Code structure inside a service" at the end of `docs/shared/02-repository-and-teams.md`. The intro and step table went to the context page ("Where each step is described"). `05-detailed-design.md` deleted. Inbound references were repointed by anchor, or by section number in code comments; general links now go to the context page. The glossary labels became e.g. "Adjudication 4.6". The glossary was renamed `06` → `05` to close the gap (2 links).
- [x] **T036** — Fill the other headings of each system README (Purpose, Services, Data it owns, Produces and consumes,
      Never, Settings as links to the service READMEs, Local and Google Cloud as links, Diagrams) from the existing
      documents, without copying settings tables (D-035) · files: `docs/systems/*/README.md` · test: manual read;
      `test_docs.py` green
      **Result (2026-12-21):** Filled Services, Data it owns, Produces and consumes, Never, Settings, and Local and Google Cloud for all four. Settings and cloud values are links, not copies (D-035). Checked against the code: the adjudicator does use the outbox (`add_tables`, `add_event`). Corrected my own draft: claims-api also reads the bucket (GCP LLD 4.13), not only AI pre-adjudication. `test_docs.py`: all links and anchors resolve.
- [x] **T037** — Context page `docs/systems/README.md`: a table of the four systems and every connection (each topic,
      each HTTP call, with the contract that defines it), and the producer and consumer for each · files:
      `docs/systems/README.md` · test: AC-3 test passes
      **Result (2026-12-21):** "Connections" on the context page: 7 numbered connections (REST, 4 topics, the private assessment call, the storage read), each with from, to and contract. The AC-3 test passes.
- [x] **T038** [P] — A `**System:**` line in each service README and in `shared/eventkit/README.md` (Integration).
      `docs/README.md` "Source of truth" and "Keeping the documents current" point at the system sections. `CLAUDE.md`
      Key Docs, `specs/architecture.md` "Documentation Tracks", and `docs/shared/README.md` · files: as listed · test: AC-4
      test passes; `test_docs.py` green
      **Result (2026-12-21):** `**System:**` line in the web, claims-api, adjudicator, ai-pre-adjudication and eventkit READMEs (it replaces their "Design: detailed design 4.x" line). `docs/README.md`: a System column in "Per service", three new source-of-truth rows, and a "Keeping current" row for a new service or connection. `CLAUDE.md` Key Docs got `docs/systems/README.md`. Updated `specs/architecture.md` "Documentation Tracks". `python scripts/check.py`: all 6 green, 5.8 s.
- [x] **T039** — AC-5: compare `headings-before.txt` with the new headings. Every heading is found, or its move or
      removal is noted in the spec Changelog. Then delete `headings-before.txt` · files: `spec.md`,
      `headings-before.txt` · test: manual; Result lists the count matched
      **Result (2026-12-21):** 105 of 106 headings found in the new layout (5 under recorded new names). The only one removed is the title "# 4. Detailed design" of the deleted file. Every move is listed in the spec Changelog. `headings-before.txt` deleted.

### Diagrams (plan §4)

- [x] **T040** — Review diagrams 01 to 11 against the code (services, topics, tables, states, names). Correct their
      sources, never the SVG. Record kept, changed or removed for each in the Result · files: `scripts/draw_diagrams.py`,
      `docs/gcp/diagrams/*.mmd` · test: manual (AC-6)
      **Result (2026-12-21):** Checked against the code. Kept: 02, 04 (producers shown as claims-worker, which relays the outbox), 05, 10 (error codes, one transaction with generations, history and outbox), 11 (batch 50, key = claim ID). Changed: 01, whose group labels now name the four systems; 03, whose page poll is every 5 s (`ASK_EVERY_MS = 5000`), not 3 s, also corrected in GCP HLD 3.3 text. None removed.
- [x] **T041** [P] — The same for diagrams 12 to 21 · files: as before · test: manual (AC-6)
      **Result (2026-12-21):** Kept: 12 (review once, from any decided state), 15, 16, 17, 19, 20 (pauses 1, 2, 4 ... 30 s from eventkit settings). Changed: 13 got `claim_reviews.previous_decision`; 14 got `assessment_feedback.previous_outcome`, `outcome` and `received_at`, the keys corrected (`review_id` PK, `claim_id` FK and unique), and the missing `processed_events` table (a scratchpad script compared every ER table with the SQLAlchemy definitions). `failed_events` stays summarised as `source` on purpose. 18 was outdated: it now shows `claims.py`, `reviews.py`, `results.py` and `stuck.py`. 21's step 3 now says "owner; staff: group, not own". None removed. Noticed, not in scope: the `stuck.py` docstring cites "LLD 4.8", which no longer points anywhere meaningful.
- [x] **T042** — New box diagram `00-systems` in `draw_diagrams.py`: four dashed group frames with their services,
      Kafka and the contracts in Integration, arrows labelled with topic or contract, the existing colours. Add it to
      `docs/gcp/diagrams/README.md` and show it on `docs/systems/README.md` · files: `scripts/draw_diagrams.py`,
      `docs/gcp/diagrams/00-systems.svg`, `README.md` files · test: manual look (AC-7)
      **Result (2026-12-21):** New box diagram `00-systems` in `draw_diagrams.py` (not Mermaid): four dashed frames, topics and "contracts · eventkit" in Integration, arrows numbered 1 to 6 like the Connections table; the dead-letter topic is labelled "from any consumer". Rendered with headless Chrome and checked by eye; three labels moved so nothing overlaps. Added to the diagrams README.
- [x] **T043** — Embed each system's diagrams under its `## Diagrams` heading · files: `docs/systems/*/README.md` ·
      test: `test_docs.py` green
      **Result (2026-12-21):** Each system's Diagrams section embeds its diagrams that live elsewhere (Claims: 18, 21; Integration: 04, 20; AI pre-adjudication: 05; Adjudication: 19) and links the ones already in its Design. The context page shows 00 and points to 01 to 03. The diagrams README says the SVGs serve every track.
- [x] **T044** — Redraw all (`python scripts/draw_diagrams.py --mermaid`), then redraw again: `git status` shows no SVG
      change after the second run (AC-8) · files: `docs/gcp/diagrams/*.svg` · test: `git status`
      **Result (2026-12-21):** `"handDrawnSeed": 1` in the Mermaid settings. Drew all diagrams twice: 0 of 22 SVGs changed between the runs. `02-context` changed once, from the seed. The other changed SVGs match the source changes in T040 to T042. `python scripts/check.py`: all 6 green, 5.9 s. **Pending (2026-12-21):** the user then said "don't create mermaid diagrams". No new Mermaid diagram was made; asked whether the existing ones should be converted.

### No Mermaid (plan §5, AC-15, added 2026-12-21)

- [x] **T045** — Test first: `tests/repo/test_diagrams.py` fails on any `.mmd` file or ```` ```mermaid ```` block in a Markdown
      file, and checks that every `docs/gcp/diagrams/*.svg` is drawn by a function in `draw_diagrams.py` · files:
      `tests/repo/test_diagrams.py` · test: fails now, listing the 9 `.mmd` files and the deployment guide
      **Result (2026-12-21):** `tests/repo/test_diagrams.py` written first; it failed with the 9 `.mmd` files and the deployment guide listed. Its checker test proves it finds both a `.mmd` file and a ```` ```mermaid ```` block. Now green; a stray `99-x.mmd` made it fail again (then removed). The script check accepts names given to `save("…")` or `sequence("…")`.
- [x] **T046** — `Diagram.sequence(...)` and `Diagram.table(...)` in `draw_diagrams.py` · files: `scripts/draw_diagrams.py` ·
      test: draw 11 (the simplest) and look at it
      **Result (2026-12-21):** `Diagram.table` (header, typed rows with PK/FK/UK and notes), `Diagram.link` (a line without an arrowhead) and the `sequence(...)` function (actors, messages, replies, self-calls, numbered steps, loop/alt/else frames). `arrow()` now accepts a label without a line. Drew 11 first and checked it.
- [x] **T047** — Sequences 03, 10, 11, 17, 19 · files: as before · test: each rendered and compared with the Mermaid version
      **Result (2026-12-21):** 03, 10, 11, 17 and 19 drawn with `sequence`. Each rendered with headless Chrome and checked against the Mermaid version: same steps in the same order, same frames. Two fixes: frame depth counts only open frames, leftward labels start after the arrowhead.
- [x] **T048** [P] — 02 context and 12 states with boxes; 13 and 14 with `table` · files: as before · test: as before
      **Result (2026-12-21):** 02 context and 12 states drawn with boxes; 12 sends the three `rules` arrows from different sides of SUBMITTED and shows `adjudicator corrects` once for both directions. 13 and 14 drawn with `table` and `link`, with the same columns as the `.mmd` files including the T041 corrections; the shared eventkit tables come from one list and a note says `failed_events` is shortened.
- [x] **T049** — New 22 CI/CD flow replaces the block in deployment guide 5.5 · files: `scripts/draw_diagrams.py`,
      `docs/gcp/04-deployment-guide.md` · test: link test; look at it
      **Result (2026-12-21):** New `22-ci-cd` (two rows of five steps, the second row runs right to left) replaces the Mermaid block in deployment guide 5.5. Link test green.
- [x] **T050** — Delete the `.mmd` files, `mermaid()`, `--mermaid` and the seed setting; update the diagrams README (one
      command, Python only); delete the Mermaid learning. Draw twice: no SVG changes · files: as listed · test: T045
      passes; `python scripts/check.py` green
      **Result (2026-12-21):** Deleted 9 `.mmd` files, `mermaid()`, `--mermaid`, the seed setting and the imports only it used (json, re, shutil, subprocess, sys, tempfile). Diagrams README: one Python-only command. The Mermaid learning is replaced by the ruff-formats-Markdown note. Drew twice: 0 of 23 SVGs changed between runs. `python scripts/check.py`: all 6 green, 5.8 s.

## Verify

- [x] **T090** — Update `specs/architecture.md` with what this feature established: the four systems and the new names.
      **Result (2026-12-21):** `specs/architecture.md`: last-updated line, the services of each system, the two repository tests and D-037.
- [x] **T091** — Every Definition-of-Done gate green: `python scripts/check.py` (time), `docker compose build`. Record
      the numbers. Search for `docs/system/` and the old name once more.
      **Result (2026-12-21):** `python scripts/check.py`: all 6 green, 5.8 s. `docker compose build`: all images built, 8 s. `docs/system/` is found only in 005's own spec, plan and tasks (history); the old name only in the allowed history files and Git-ignored caches. Compose health and sample 01 were checked after the rename (T027); since then only docs, diagrams and code comments changed.
- [x] **T092** — Tick ACs in `spec.md` (Status `Implemented`), update `roadmap.md`, `specs/memory/progress.md`,
      `specs/memory/MEMORY.md`, `learnings.md` if needed. **Commit B** after the user's go-ahead:
      `docs: 005 describe the platform as four systems and redraw the diagrams`.
      **Result (2026-12-21):** All 15 ACs ticked, spec `Implemented`, roadmap ✔️, progress and MEMORY updated; the Mermaid learning was replaced in T050. Commit B waits for the user's go-ahead.

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1 | T030, T032 |
| AC-2 | T030, T032, T036 |
| AC-3 | T030, T037 |
| AC-4 | T030, T038 |
| AC-5 | T002, T039 |
| AC-6 | T040, T041 |
| AC-7 | T042 |
| AC-8 | T003, T044 |
| AC-9 | T010, T020 to T025 |
| AC-10 | T026 |
| AC-11 | T027, T091 |
| AC-12 | T027 |
| AC-13 | T011, T022 |
| AC-14 | T025 |
| AC-15 | T045 to T050 |
