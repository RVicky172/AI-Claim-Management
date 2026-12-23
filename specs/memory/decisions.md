# Decision Log

Append-only. Newest at the bottom. To reverse a decision, add a new entry that says `Supersedes D-00X`.

Format:

```
## D-00X — Title (YYYY-MM-DD)
**Context:** … **Decision:** … **Alternatives:** … **Consequences:** …
```

---

## D-001 — Adopt spec-driven development (2026-12-20)

**Context:** Work is done across many sessions, by people and AI agents that don't remember earlier sessions.
**Decision:** Every feature goes Specify → Plan → Tasks → Implement → Verify (`specs/workflow.md`), gated by the
Definition of Done in `specs/constitution.md`; durable project memory lives in the committed `memory/` folder.
**Alternatives:** ad-hoc issues/PR descriptions only; an external tracker.
**Consequences:** Specs and memory are part of every feature's diff; `/spec-*` commands drive the stages.

## D-002 — Redesign as a claims reimbursement platform (2026-12-20)

**Context:** The user asked to turn the earlier document uploader into a specific, event-driven claims system on Google
Cloud. The request was dictated; "educator/education" is read as "adjudicator/adjudication".
**Decision:** Services web, claims-api (with claims-worker), adjudicator and ai-agent, connected by Kafka.
**Alternatives:** Extend the uploader. **Consequences:** The earlier app is removed (D-009).

## D-003 — Monorepo with independent services (2026-12-20)

**Context:** The user wants independent teams to work on different services.
**Decision:** One repository; each service has its own lockfile, database, image, tests and pipeline. Services share
only `contracts/` and the small `libs/eventkit`.
**Alternatives:** One repository per service (contract changes are slower to coordinate); one `uv` workspace (shared
lockfile). **Consequences:** Some repetition between services is accepted.

## D-004 — Managed Kafka, created only for demos (2026-12-20)

**Context:** The user requires Kafka. The smallest cluster costs about $0.23 per hour; the trial credit is $300.
**Decision:** Kafka in Docker for development; Managed Kafka created and deleted around demos. The outbox holds events
while it is off. **Alternatives:** Pub/Sub; a permanent cluster; Kafka on a VM (kept as fallback).
**Consequences:** A demo needs about 45 minutes of preparation.

## D-005 — Kafka consumers run on Cloud Run worker pools (2026-12-20)

**Context:** Consumers pull and receive no HTTP requests. **Decision:** Worker pools, scaled manually.
**Alternatives:** Cloud Run service with a minimum instance; GKE. **Consequences:** No built-in autoscaling.

## D-006 — AI reports facts, rules decide, plus NEEDS_REVIEW (2026-12-20)

**Context:** The user asked for approve or reject. An AI outage or unreadable photo is neither.
**Decision:** The agent extracts facts; ordered rules decide; failures and doubt go to `NEEDS_REVIEW`.
**Alternatives:** The model decides. **Consequences:** A reviewer feature is needed (040).

## D-007 — Two databases on one Cloud SQL instance (2026-12-20)

**Context:** The user is open to a separate database for adjudication. **Decision:** Separate databases and users on one
small instance. **Alternatives:** One shared database; two instances. **Consequences:** They share capacity and fail together.

## D-008 — Gemini through Google Cloud (2026-12-20)

**Context:** Trial credit excludes partner models and the Gemini Developer API. **Decision:** `gemini-3.5-flash-lite`,
set by configuration. **Alternatives:** A larger Flash model, if evaluation shows a need.
**Consequences:** Model quality is unproven until feature 020 runs the sample scenarios.

## D-009 — Earlier uploader removed; no real names in the repository (2026-12-20)

**Context:** The user wants a pure learning project with no link to any organisation.
**Decision:** The uploader was deleted on this branch after a verified backup was made outside the repository. Real
organisation and personal names are banned everywhere (Constitution IX, version 1.1.0). Sample providers were renamed.
**Alternatives:** Keep it in a `legacy/` folder. **Consequences:** Older commits and `main` still hold the previous
application until this branch is merged; commits keep it even then unless history is rewritten.

## D-010 — Demo policy values confirmed (2026-12-20)

**Context:** Open questions Q2 and Q3 of feature 000. **Decision:** `NEEDS_REVIEW` is a third outcome. Currency USD,
180-day claim window, automatic approval up to $1,000.00. **Alternatives:** none requested.
**Consequences:** All three are configuration in the adjudicator except currency, which the contracts fix.

## D-011 — Biome for web lint and format (2026-12-20)

**Context:** The plan requires lint and format checks for the web app but named no tool.
**Decision:** Biome, development only. **Alternatives:** ESLint with Prettier: two tools and several plugins.
**Consequences:** It also formats Markdown in `apps/web`.

## D-012 — Three roles, with claim types as groups (2026-12-20)

**Context:** The user wants only the roles needed for a full end-to-end test: admin, adjudicator, and people who submit.
**Decision:** Claimant, adjudicator, admin. Groups are claim types and narrow what an adjudicator sees. Admins see all
but decide nothing. Role and groups travel in Firebase custom claims (`docs/07-users-and-access.md`).
**Alternatives:** Supervisor and auditor roles, a role table in our database. **Consequences:** The word "reviewer" is
no longer used. Both a service and a human role are called adjudicator; documents say which.

## D-013 — Test users live in an ignored local file (2026-12-20)

**Context:** The user does not want passwords in the repository, but wants to be able to share them.
**Decision:** The first start writes `.local/users.json` with random passwords; Git ignores it.
**Alternatives:** Passwords in the repository. **Consequences:** Tests read the file.

## D-014 — Failing events are set aside and replayable (2026-12-20)

**Context:** The user rejected stopping a consumer on an unexpected error, because one failure must not spread.
**Decision:** Saga by choreography with outbox and idempotent consumers. A failing event is retried, then set aside in the
service's `failed_events` table, retried with delay, and finally dead with a copy on the dead-letter topic. If a
dependency is down, the consumer pauses (`docs/08-failure-handling.md`).
**Alternatives:** Stop on error; Kafka retry topics (harder to search, edit and mark as solved); an orchestrator (a new
single point of failure for a two-step process). **Consequences:** Events can overtake each other; state checks allow it.

## D-015 — AI result is immutable; human review and feedback are separate records (2026-12-20)

**Context:** The user asked how a person can verify the AI and have corrections tracked.
**Decision:** The outcome event carries a copy of the AI result. Adjudicators may review every decided claim once, with
feedback per field. `claim.reviewed.v1` brings the feedback back beside the original.
**Alternatives:** claims-api reads the adjudication database (breaks isolation); editing the AI result (loses evidence).
**Consequences:** Human review moves from Phase 4 to Phase 2 as feature 023.

## D-016 — Details of eventkit settled while building (2026-12-20)

**Context:** Feature 001. **Decision:** (1) A failed event is identified by group, topic, partition, offset **and message
time**, because the demo cluster is deleted and recreated and its offsets start at 0 again; without the time a new failure
would be taken for an old one and lost. (2) After an unexpected error the consumer asks the database whether it answers,
instead of sorting exceptions. (3) The consumer runs the delayed retries itself, so no service can forget them.
(4) Finished offsets are committed by the client every second. **Alternatives:** A commit per event: slower, and it can
hang at shutdown. **Consequences:** After a crash up to a second of finished events is repeated; handlers must be idempotent.

## D-017 — Simpler folder structure (2026-12-20)

**Context:** The user found the structure too complicated: twelve top-level folders, and deep nesting inside services.
**Decision:** Seven top-level folders. `apps/web` → `services/web`; `contracts` and `libs/eventkit` → `shared/`;
`samples` → `tests/samples`; `memory` → `specs/memory`. One `compose.yaml` instead of six. In a service: no `src/`, no
layers, plain modules, flat `tests/`, and one `README.md` instead of README and CLAUDE.md. Older entries here use old paths.
**Alternatives:** One Python project for all services: simpler, but ties teams together. **Consequences:** `compose.yaml` is
shared by all teams; one service still starts alone with `docker compose up <service>`.

## D-018 — No public registration (2026-12-20)

**Context:** Open registration on a public demo would let strangers use its credit. **Decision:** Switched off; the operator
creates accounts. **Alternatives:** Open registration, or a list of allowed addresses.
**Consequences:** Feature 014 has no "create account"; feature 030 switches registration off in Firebase.

## D-019 — Upload addresses fix the exact size; files are never replaced (2026-12-20)

**Context:** Feature 011. Any size up to 5 MiB per file would let three files exceed the 10 MiB limit until submit.
**Decision:** The address is signed for exactly the declared size. A stored file cannot be replaced; after a wrong upload the
claimant starts a new claim. **Alternatives:** A range up to 5 MiB; a "replace" endpoint, possible later.
**Consequences:** The website must declare the real file size.

## D-020 — Submitting is final for now (2026-12-20)

**Context:** Feature 012. Nothing said whether a submitted claim can be withdrawn or changed. **Decision:** Not for now; the
question is in the backlog. **Alternatives:** Build it in 012: needs a new status, a new event and a rule for claims being
decided at that moment. **Consequences:** Feature 014 asks for confirmation before submitting.

## D-021 — Documents open in the browser, and only after submit (2026-12-20)

**Context:** Feature 013. **Decision:** A link shows the file in the browser under its original name, for 5 minutes, in the version
checked at submit. Documents of a draft cannot be opened. **Alternatives:** Always save as a file; allow drafts, whose files nobody
has checked. **Consequences:** Feature 023 can show documents beside the claim.

## D-022 — Only small tests while building; slow ones at the end (2026-12-20)

**Context:** The user found that testing took too much time per feature. **Decision:** Tests run during a feature finish within 10
seconds. Integration, end-to-end, outage and speed tests and faults on purpose are planned as feature 045. Constitution
1.3.0. **Alternatives:** The full round for every feature, as for 000 to 013.
**Consequences:** Problems between services may show up late. Criteria without a fast test stay unticked until 045.

## D-023 — Website: saved after confirming, signed in per tab (2026-12-20)

**Context:** Feature 014. **Decision:** A claim is saved only when the claimant confirms the summary. A draft left behind can be
finished from its page. The session ends when the browser tab is closed. **Alternatives:** Save while typing, which leaves many
drafts; stay signed in for weeks, risky on shared computers. **Consequences:** Closing the page early loses what was entered.

## D-024 — AI agent: limits and first real use (2026-12-20)

**Context:** Pages cost money, the contract has room for one invoice, and the free trial runs 90 days from its start.
**Decision:** At most 20 pages per claim. Two different invoices count as no valid invoice. Real Gemini is first called in 032;
until then the Gemini reader is tested against a pretended network. The model reports amounts as printed, our code turns them
into cents. **Consequences:** How well Gemini reads the samples, and the real cost per claim, are unknown until 032.

## D-025 — Adjudicator: wrong setup, provider names, suspicious documents (2026-12-20)

**Context:** Feature 021; the design left these open. **Decision:** (1) If the AI agent answers 401, 403 or 404, the consumer
pauses and repeats, because every claim would fail. (2) Provider names must match apart from case, punctuation and spaces; any
other difference goes to a person. (3) For a suspicious document the claimant reads only a neutral sentence.
**Alternatives:** Send all claims to a person when the setup is wrong; a looser name match, which could approve a claim for the
wrong provider; name the suspicion. **Consequences:** A wrong setup delays all claims until it is fixed, so the warning must be
noticed. Feature 022 must hide the code `SUSPICIOUS_CONTENT` from claimants.

## D-026 — Outcome for claimants: hidden code, polling, stuck claims (2026-12-21)

**Context:** Feature 022, questions Q1 to Q5. **Decision:** (1) For `SUSPICIOUS_CONTENT` the claimant's view has an empty list of
reason codes; the claims API contract says so in one backward-compatible sentence, changed first. (2) An outcome for an unknown or
`DRAFT` claim is set aside as dead. (3) The page of a `SUBMITTED` claim asks again every 5 seconds for at most 2 minutes. (4) A stuck
claim is logged at every check (every 5 minutes, after 15 minutes). (5) All samples are checked once by hand in 022; the repeatable
end-to-end test moves to 045. **Alternatives:** A stand-in code; ignoring the event; pushing updates to the browser; one warning
per claim; a slow test inside 022. **Consequences:** A stuck claim writes 12 lines an hour; problems across all services show up
fully only in 045.

## D-027 — claims-api checks the whole adjudicated event, AI report included (2026-12-21)

**Context:** Feature 022, T021. The plan typed the AI report as any object, but AC-8 sets aside every event that does not fit
`claim.adjudicated.v1.schema.json`, whose AI report has required fields and types. **Decision:** `results.read(event)` checks the
AI report's form as the schema does and returns it unchanged next to the outcome; texts PostgreSQL cannot store (NUL, half
characters) make the event dead too. The checks are copied from the adjudicator, not imported. **Alternatives:** Store any object
(a broken report would reach staff in 023); a JSON schema library at run time (a new dependency). **Consequences:** The test
compares every valid and wrong event with the JSON schema, so the two cannot drift apart. A new field in the AI report is
ignored by the check and still stored.

## D-028 — Human review: what claimants see, required feedback, contract additions (2026-12-21)

**Context:** Spec 023, Q1 to Q7. **Decision:** After a review the claimant sees only the person's outcome, an empty list of
reason codes and a fixed sentence; never the note, feedback, reviewer ID or earlier outcome. The rules' codes stay in the
review record for staff. Feedback is required whenever an AI result exists, and absent otherwise. `claims-api.v1.yaml`
gets two backward-compatible additions first (reviewed flag in staff list items, `may_decide` on the staff claim). An
adjudicator's own claim is listed, marked, with no form. The path through all roles is walked once by hand; the repeatable
test goes to 045. Feedback is stored by a second consumer group `ai-feedback` inside the adjudicator service.
**Alternatives:** Show the note to the claimant (may reveal suspicion); optional feedback (incomplete accuracy numbers);
let the web guess who may decide (would drift from the API's rules); a new feedback service (more to run for one table).
**Consequences:** 023 spans three services: contract first, then one task group per service.

## D-029 — Human review plan: own claims out of staff views, more contract fields (2026-12-21)

**Context:** Plan 023, P1 to P4. **Decision:** (1) Staff views and staff document access never include the caller's own
claims, for adjudicators and admins; they see them only as claimants (replaces Q5 of D-028). (2) `claims-api.v1.yaml` also
gets `review.previous_reason_codes`, history `by` for everyone and `actor`/`note` for staff. (3) AC-23: the unit test checks
the accuracy query is built from the real tables; counts are proven in 045. (4) Staff pages live in the same web app under
`/reviews`, the link shown by the role in the token. **Alternatives:** Own claim listed without a form (leaks the suspicion
to its owner); a separate staff app (second build and sign-in). **Consequences:** AR-4 holds through 404, not 403; docs 07
7.2 gets one sentence.

## D-030 — Web design system: shadcn/ui with Tailwind (2026-12-21)

**Context:** Spec 015; the user asked for a component library to bring the web app to common UI/UX standards. The site's
Content-Security-Policy is `style-src 'self'` with no `font-src`. **Decision:** shadcn/ui components copied into
`services/web/src/components/ui/`, styled with Tailwind CSS 4 (static CSS at build time), icons from `lucide-react`.
Native form controls stay (select, radio, file); no web fonts. **Alternatives:** Mantine (theme variables injected in a
`<style>` tag), MUI (styles injected at run time; needs nonces or a looser policy), React Aria (all visual CSS by hand).
**Consequences:** Six small packages; components are our code to maintain. A test guards against inline styles and markup
written as text. **Update (same day, user feedback "boring"):** palette "soot and lime" (near-black chrome, lime accent,
warm off-white work area) and the Geist typeface, both dealt by the design skill for a software product; the fonts are
bundled, so the policy gains only `font-src 'self'`.

## D-031 — Separate local and Google Cloud documentation tracks (2026-12-21)

**Context:** The project needs a local development/testing set and a separate Google Cloud set, with cloud HLD and LLD
clearly located in the GCP section. **Decision:** Keep shared system docs at `docs/`, local guides at `docs/local/`,
and GCP architecture/deployment docs and diagrams at `docs/gcp/`. **Alternatives:** Keep all documents flat and separate
only in the index. **Consequences:** Update repository links and contributor guidance together; label cloud design as
target until the cloud roadmap features are implemented.

## D-032 — Number documents within each track (2026-12-21)

**Context:** The user asked for shared system requirements to have a separate folder and for clean numbering in each
README. **Decision:** Put shared system docs in `docs/system/`; use sequential descriptive filenames and ordered
READMEs in `docs/system/`, `docs/local/` and `docs/gcp/`. Retain existing subsection anchors as stable references.
**Alternatives:** Keep shared docs flat; preserve the old cross-track number gaps. **Consequences:** Rename documents and
update links throughout the repository in one change.

## D-033 — Keep repository Markdown as the documentation source of truth (2026-12-21)

**Context:** The user chose to clarify authoritative locations for technical information as the project approaches
production. **Decision:** Keep Markdown in the repository canonical; document ownership and canonical locations in
the docs landing page and link to service READMEs, shared contracts and environment guidance rather than duplicating
their detailed content. **Alternatives:** Publish a separate documentation site or copy the same details into a central
guide. **Consequences:** Documentation changes remain reviewable with code; no new platform or dependency is needed.

## D-034 — Documentation updates are part of the Definition of Done (2026-12-21)

**Context:** The user asked for docs to stay current as the application grows, across the system, local and GCP
tracks. **Decision:** The constitution's Definition of Done now requires updating every document that the
"Keeping the documents current" table in `docs/README.md` names for a change; CLAUDE.md repeats it before a task is
ticked. **Alternatives:** Leave it to `/spec-verify` only, or add a link-check test. **Consequences:** Each feature
carries its doc changes; the table in `docs/README.md` is the single map of which change touches which doc.

## D-035 — Documentation is checked by tests, with one source per fact (2026-12-21)

**Context:** The documentation review found facts repeated in several places (local addresses, cloud settings) and links
that only a manual check would catch. **Decision:** `infra/local/README.md#addresses` is the only list of local
addresses and GCP LLD 4.9, 4.10 and 4.16 the only source of cloud runtime values; copies in service READMEs say so.
`tests/repo/test_docs.py` runs in the fast gate and checks links, anchors, compose ports and README identities.
**Alternatives:** A separate link-check tool in CI (002), or no copies in service READMEs. **Consequences:** A broken
link or a missing port fails `python scripts/check.py`; the remaining copied values (sizes, settings) are still checked
by hand.

## D-036 — Four systems, and the AI agent becomes AI pre-adjudication (2026-12-21)

**Context:** The user asked for the documentation to show the platform as separate systems and for the AI service's
name to say that it works before adjudication and never decides. **Decision:** Feature 005 documents four systems
(Claims, Integration, AI pre-adjudication, Adjudication) and renames `ai-agent` everywhere, code included: folder
`services/ai-pre-adjudication`, package `ai_pre_adjudication`, settings `AI_PRE_ADJUDICATION_URL` and
`AI_PRE_ADJUDICATION_AUTH`. Wire formats, topics and database columns stay the same. claims-worker belongs to Claims;
Integration owns Kafka, contracts and `eventkit`, no running service. The team keeps the name "AI team".
**Alternatives:** Rename only in the docs, or group AI pre-adjudication and Adjudication as one system.
**Consequences:** One cross-service change, done as its own commit before the documentation redesign. Earlier feature
specs and dated memory keep the old name as history.

## D-037 — Diagrams are drawn by our own script only, no Mermaid (2026-12-21)

**Context:** The user asked for no Mermaid diagrams. Mermaid also needed Node.js, Chrome and a fixed seed to draw the
same SVG twice. **Decision:** All diagrams, sequences, states and tables included, are drawn by
`scripts/draw_diagrams.py` with plain SVG and only the Python standard library. The ten Mermaid diagrams (02, 03, 10 to
14, 17, 19 and the CI/CD flow) are converted in feature 005, and a repository test refuses `.mmd` files and
```` ```mermaid ```` blocks. **Alternatives:** Keep the existing Mermaid diagrams and only stop adding new ones. **Consequences:**
More drawing code to maintain; one style, one command, and no Node.js or browser needed for diagrams.

## D-038 — pgAdmin as the local database viewer; clearer Compose service names (2026-12-22)

**Context:** The user asked for a database viewer in Docker and meaningful service names. **Decision:** pgAdmin
(`pgadmin`, port 8086) without sign-in, with one pre-set server per database, each as that database's own user. Services
`storage`, `auth`, `setup`, `kafka-topics` and the two migrations are renamed by what they do; volumes keep their names,
so data stays. **Alternatives:** DbGate (tried first; the user did not like it), Adminer (no pre-set connections), one
superuser connection (hides the separation between the databases). **Consequences:** After pulling, run
`docker compose up --build --wait --remove-orphans` once to remove the containers with the old names.

## D-039 — Continue in a new public repository (2026-12-22)

**Context:** The user wants to continue in their own public repository, with only their own work. **Decision:** The commits
of the redesign branch were copied to `main` there. The commits of the earlier uploader, and the one that removed it, are
left out. Commits use the GitHub no-reply address. **Alternatives:** The full history, or one single commit.
**Consequences:** Commit hashes changed; the ones cited in `specs/` were updated. The old branches exist only locally and
in the old repository, and must never be pushed to the new one.

## D-040 — Every GitHub workflow starts and decides itself whether to check (2026-12-22)

**Context:** Only affected services should be checked, and a failed check must block merging. GitHub leaves a required check
pending for ever when a folder filter (`paths:`) keeps its workflow from starting. **Decision:** One workflow per project
always starts; `scripts/changed.py` compares the changed files with the folders it lists, and the rest is skipped if
none match. An unknown base commit means check. **Alternatives:** `paths:` filters without blocking; one large workflow
for all services. **Consequences:** Unaffected services cost a few seconds each. The folder lists are guarded by
`tests/repo/test_workflows.py`.

## D-041 — The whole cloud infrastructure is created and deleted per demo (2026-12-22)

**Context:** D-004 deleted only Kafka after a demo; the database was to be stopped, and events were to wait in its outbox. The
user wants everything up and everything down, with nothing running in between. **Decision:** `up` creates all billed parts,
`down` deletes them at once with all data, Kafka first, without waiting for unread events. Only free parts stay
(identities, image store, sign-in). **Alternatives:** Stop the database and drain
Kafka first; delete on a timer (could end a demo). **Consequences:** Every demo starts empty and needs about 45 minutes.
Keeping the platform running is planned later with its own budget. Replaces the part of D-004 about the outbox.

## D-042 — Terraform for the cloud infrastructure, one instance per database (2026-12-22)

**Context:** The first plan of 030 used `gcloud` scripts, to learn `gcloud`. The user asked for infrastructure as code, and
D-041 (everything up, everything down) is what `terraform apply` and `destroy` do. **Decision:** Two Terraform folders:
`base`, kept, and `demo`, destroyed after each demo. State in a private bucket; passwords only through write-only
arguments. Each database has its own instance: Terraform's database users share a powerful role on an instance, and
separating them there needs extra SQL. Replaces D-007. **Alternatives:** Scripts; OpenTofu (the same language, freer
license; can replace Terraform later); one instance with SQL run in a container. **Consequences:** One new tool; the state must be
protected; the second instance costs about a cent per hour.

## D-043 — The cloud project belongs to a test organization (2026-12-22)

**Context:** The user has a Google Cloud organization for testing and moved the demo project into it. **Decision:** The
project must always belong to this organization; the guides check it before Terraform runs. Real IDs stay out of the
repository. Terraform manages the project only, not the organization or its policies. **Alternatives:** A project without an organization, refused by the user.
**Consequences:** The organization's policies apply: no service account keys, uniform bucket access, no automatic
Editor role. The code already meets them. A policy that limits members to a domain would block the public services.

## D-044 — Terraform creates the services, GitHub only changes the image (2026-12-22)

**Context:** The platform exists only during a demo, but a push should reach it while it is up (031). **Decision:** Terraform creates services,
workers and migration jobs and then ignores image and traffic. GitHub stores an image for every commit, and deploys it with
`infra/deploy.py` if the platform is up. GitHub never runs up or down. **Alternatives:** Terraform run by GitHub (needs rights over
everything, could start costs); services created by the pipeline (down would not know them). **Consequences:** Size and settings
change only through `up`; a rollback lasts until the next push or `up`.

## D-045 — GitHub gets a small role of our own (2026-12-22)

**Context:** The role Cloud Run Developer can also create and delete services and open a shell in a running worker. **Decision:** A
role of our own that can only read and update what exists and run jobs. The sign-in action of Google is added, fixed to a commit.
**Alternatives:** The ready-made role; own code for the sign-in. **Consequences:** The list of rights is ours to maintain; a missing
one shows as a refused deployment.

## D-046 — A script with fixed IDs creates the cloud test users (2026-12-22)

**Context:** Nobody can sign in on Google Cloud: public sign-up is off and the admin page comes with 044. **Decision:** `infra/cloud_users.py`
creates, renews and removes the five users of the local list with the operator's own sign-in. Fixed IDs show which accounts are ours; all others
are left alone. Passwords are in an ignored local file, written before Google is told. **Alternatives:** Terraform (passwords in its state, users
gone after down); `firebase-admin` (a new dependency); only the first admin (nobody could create the others). **Consequences:** The
users stay after `down`; role changes by the script are not recorded.

## D-047 — AI pre-adjudication starts from the event and answers with an event (2026-12-22)

**Context:** The user wants the AI part separate from the main platform: on a virtual machine, listening to submitted claims, with its own copy of the
documents and its results in BigQuery. **Decision:** A new service, `data-uploader` (name given by the user), reads `claim.submitted.v1` in its own consumer group and
answers with `claim.pre-adjudicated.v1`. The adjudicator no longer calls the AI and decides with its unchanged rules when the answer
arrives. **Alternatives:** Every claim decided by a person; the worker calls the claims API. **Consequences:** One more service and topic; claims
wait while the worker is down. Kafka knows a consumer by its group and identity, not by an IP address. The agent gets the whole claim, as the user
asked, but the model reads the documents without seeing the claimed values; plain code compares them afterwards.

## D-048 — LangGraph for the agent (2026-12-22)

**Context:** Until now one model call without a framework was enough, and the tech stack refused one. The user wants an agent built with LangGraph.
**Decision:** ai-pre-adjudication becomes a small LangGraph graph behind the same API. Gemini is still called with `google-genai`.
**Alternatives:** Keep the single call and add LangGraph later. **Consequences:** A larger image. LangGraph brings LangSmith, which can send data to an
outside service; this is blocked in code and tested.

## D-049 — Where the data uploader keeps its data (2026-12-22)

**Context:** Safe events need a transaction, which BigQuery does not offer, and results must stay available after a demo. **Decision:** `data-uploader` has
its own PostgreSQL in a container beside it on the virtual machine; BigQuery is filled from it. The dataset survives `down`, the copied documents do
not. The adjudicator joins the submitted claim and the AI's report itself, so the amount to pay never passes through the AI. GitHub only stores
the image; the machine gets it with the next `up`. **Alternatives:** A third Cloud SQL instance; sending the claim through the AI system;
deployment to the running machine. **Consequences:** An exception to D-041 for the dataset; a new version needs an `up`.

## D-050 — Only claimants create claims (2026-12-22)

**Context:** Until now everybody could submit claims, also adjudicators and admins, for themselves. The user decided that only claimants may.
**Decision:** Creating, uploading and submitting need the role claimant; staff get 403 and the website does not offer it. Staff can still read claims
from the time before they became staff, and never see their own in staff views (D-029 stays). **Alternatives:** Hide it only on the website (no
protection). **Consequences:** A staff member with a real claim needs a second account as claimant. A draft left from before can no longer be submitted.

## D-051 — How the virtual machine starts and what it may do (2026-12-22)

**Context:** `up` must bring the newest image to data-uploader (D-049), and the machine has no internet access. **Decision:** A start script (`metadata_startup_script`) starts both
containers: a changed script, so also a new image, replaces the machine, while the disk of the database and the address stay. The database password is made on
the machine. PostgreSQL comes from `mirror.gcr.io`. An own role lets the machine add rows to BigQuery, not read or delete them. **Alternatives:** cloud-init (a change waits
for a restart nobody makes); the password in Secret Manager (one more secret and right, for a database that only this machine can reach); Google's role
BigQuery Data Editor (can delete tables). **Consequences:** `up` with a new image stops data-uploader for a short time; claims wait in Kafka.

## D-052 — What the admin page can do (2026-12-22)

**Context:** Open questions Q1 to Q7 of 044. **Decision:** (user) The page covers failed events of all three services that keep them; replays or discards one at a time, with a
note and without showing the content; an admin can create users of every role and change the access of everybody else, also to admin. Every change is recorded.
A local start keeps changed roles. **Alternatives:** Only claims-worker's failures; only changing roles, with users created by a script.
**Consequences:** New events between the services. An admin could create a second person to decide claims: the record shows it, nothing prevents it.

## D-053 — How the admin page changes users (2026-12-22)

**Context:** Points P1 to P3 of the plan of 044. **Decision:** (user) The page shows a random first password once and the admin passes it on. claims-api changes the
users, with an own role of three rights and none to delete. Removed access is looked up in our own database on every staff request, by comparing the time
of sign-in. **Alternatives:** Invitations by email (not possible with `example.com`); a separate admin service, which keeps the right away from the public
API but is one more service; asking Firebase on every request (too slow, NFR AN-3). **Consequences:** The admin knows the first password. Whoever takes over claims-api
completely could change users. Changes made outside the page count within an hour, not at once.

## D-054 — Only claimants have *My claims* (2026-12-22)

**Context:** Since D-050 staff cannot create claims, but still saw an empty *My claims*, or their claims from before. The user decided that it is for claimants only.
**Decision:** The list and the claimant's view of a claim need the role claimant; staff get 403 from the API, and the website starts on *Review claims*. Replaces the part of
D-050 that let staff read their old claims. **Alternatives:** Hide only the link (the API would still answer). **Consequences:** Somebody who becomes staff
no longer sees claims from before, and cannot follow one still being decided. Nothing is deleted.

## D-055 — Phase 3 is one feature with two steps (2026-12-23)

**Context:** Phase 3 had four rows, three of them almost done, and the user needed the platform live the same day. **Decision:** (user) One feature,
032. Step 1 creates everything with Terraform and checks one service after the other; step 2 deploys all services in one go with the GitHub pipeline. The open tasks
of 030, 031 and 033, and all of 034, moved there. The button `release` gets the choice `all`. **Alternatives:** Finish the four rows one by one; let
GitHub run Terraform too (its identity would need the right to create and delete everything). **Consequences:** Terraform still runs on the
operator's computer. Kafka is created together with the rest, because Terraform locks its state while it waits for it.

## D-056 — No Phase 4 for now (2026-12-23)

**Context:** The user does not want Phase 4 at the moment. **Decision:** (user) The phase is removed from the roadmap. 041, 042, 043 and 045 are one line in the backlog,
and the list of slow tests stays below it. **Alternatives:** Delete the list too (nobody would know what was never tested). **Consequences:** Phase 3 is
the last planned phase. Load, outages and the slow tests stay unproven; rules that say "feature 045" now mean that list.

## D-057 — Phase 4 is the demo, with its own guide (2026-12-23)

**Context:** The demo moved to a later day, and the user wants a phase only for it. **Decision:** (user) Phase 4 has one feature, 035: one document for up, check, show and down, proved by
one complete run. The platform stays up until the user says otherwise. **Alternatives:** Keep it inside 032; new scripts around Terraform. **Consequences:** The platform costs
about $7.70 for every day it stays up, an exception to D-041. The numbers 041 to 045 stay in the backlog.
