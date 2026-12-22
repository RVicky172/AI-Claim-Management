# 6. Repository structure and team ownership

One repository, independent services. A team can build, test and deploy its service without touching another one.

## 6.1 Structure

```text
claims-data-uploader/
├── services/         Everything that runs. One folder, one image, one team.
│   ├── web/              React website
│   ├── claims-api/       Public API, and the worker that talks to Kafka
│   ├── adjudicator/      Decides claims
│   ├── data-uploader/    Copies documents, starts the AI, stores its results
│   └── ai-pre-adjudication/  Reads documents
├── shared/           The only things services have in common
│   ├── contracts/        API and event definitions
│   └── eventkit/         Small Python library for Kafka
├── infra/            local/ stand-ins, terraform/ for Google Cloud, status.py
├── tests/            e2e/ whole system · repo/ rules of this repository · samples/ fictional claims
├── docs/             How the system is designed
├── specs/            What we build next: roadmap, one folder per feature, memory/ with decisions and progress
├── scripts/          check.py and two generators
└── compose.yaml      The whole system on one machine
```

**Where do I put it?**

| It is | Put it in |
| --- | --- |
| Code of one service | That service |
| Something two services need | `shared/contracts` if it is data. Otherwise write it twice; `shared/eventkit` is only for Kafka. |
| A test of one service | `services/<name>/tests` |
| A test of several services together | `tests/e2e` |
| A new top-level folder | Better not. A test fails until it is added on purpose. |

## 6.2 Inside a service

Plain files, no nested layers. This is claims-api when it is finished; the others have fewer files.

```text
claims-api/
├── claims_api/
│   ├── main.py         Starts the API
│   ├── worker.py       Starts the Kafka worker
│   ├── routes.py       HTTP: check the request, call claims.py, return the answer
│   ├── auth.py         Who is calling, and what they may do
│   ├── claims.py       What the service does: create, submit, apply outcome
│   ├── rules.py        Claim states and limits. No database, no network.
│   ├── database.py     Tables and queries
│   └── storage.py      Cloud Storage
├── migrations/         Changes to this service's database
├── tests/              Fast tests; integration/ for those that need Docker
├── pyproject.toml, uv.lock, Dockerfile
└── README.md           Purpose, owner, rules
```

- **`rules.py` imports none of the others**, so it can be tested without anything running.
- Create a file when it is needed, not before. Split one when it passes about 400 lines.

## 6.3 Who owns what

| Team | Owns | Depends on |
| --- | --- | --- |
| Claims | `services/claims-api`, `claims` database, `claims-api.v1`, `claim.submitted.v1`, `claim.reviewed.v1`, `failed-event.action-requested.v1` | `claim.adjudicated.v1`, `failed-event.changed.v1` |
| Adjudication | `services/adjudicator`, `adjudication` database, `claim.adjudicated.v1` | `claim.submitted.v1`, `claim.pre-adjudicated.v1`, `claim.reviewed.v1` |
| AI | `services/data-uploader`, `services/ai-pre-adjudication`, prompts, evaluations, `infra/bigquery`, `ai-pre-adjudication.v1`, `claim.pre-adjudicated.v1` | `claim.submitted.v1`, document bucket (read) |
| Web | `services/web` | `claims-api.v1` |
| Platform | `infra`, `shared/eventkit` with `failed-event.changed.v1`, `scripts`, `.github`, `compose.yaml` | – |

One person can hold every role. The boundaries still help, because each change stays small.

## 6.4 Rules that keep teams independent

1. **No imports between services.** Not even for a constant.
2. **No reading another service's database.** Use its API or events.
3. **Contract first.** A feature that crosses services starts with a change to `shared/contracts/`. Then all teams work at
   the same time against it. See [the rules](../../shared/contracts/README.md).
4. **Own lockfile per service.** One team can upgrade a library without asking the others.
5. **`eventkit` stays small and has no business logic.** A change runs the tests of every service that uses it. If it
   starts slowing teams down, copy it into the services.
6. **Deploy alone.** If two services must be released together, the contract change was not compatible.

Rules 1 and 2 are enforced, not just written: by a test in `tests/repo`, and by separate database users.

## 6.5 Working on one service

From the root folder:

```bash
python scripts/check.py adjudicator                 # only its checks
docker compose up --build --wait adjudicator        # only this service and what it needs
```

| Team | Uses instead of the other services |
| --- | --- |
| Web | A mock server generated from `claims-api.v1.yaml` |
| Claims | Publishes the example `claim.adjudicated.v1` message to local Kafka |
| Adjudication | Publishes the example `claim.submitted.v1` message; the agent's fake provider |
| AI | Calls its own endpoint with files from `tests/samples/`; no Kafka or database |

## 6.6 Branches and reviews

- `main` is always deployable. Work in short branches named `<service>/<feature-number>-<name>`, for example
  `adjudicator/021-rules`. The redesign is on `main` since 2026-12-22.
- Keep a pull request inside one service folder. Contract changes go in their own.
- GitHub checks every pull request, one result per service ([how](../gcp/04-deployment-guide.md)). A new service needs a file
  in `.github/workflows/`: copy one, and list the folders it depends on. Its second job, `deploy`, also needs the service in `infra/deploy.py` and `release.yml`. `python scripts/check.py` names what is missing.
- Commit style: `feat(adjudicator): 021 add amount rule`.
- A `CODEOWNERS` file maps folders to reviewers. On a private repository GitHub enforces it only on paid plans, so
  until then the ownership table above is the agreement.

## 6.7 When to split into separate repositories

Stay together while contracts change often and teams are small. Move a service out when its team needs different access
rights or a different release process. Because it has its own dependencies, tests and image, only the contracts and
eventkit need to be published as packages.

## 6.8 Code structure inside a service

This is claims-api: plain modules in one folder. The adjudicator has the same shape, with one consumer and no REST routes.

![Modules inside claims-api](../gcp/diagrams/18-claims-components.svg)

`asyncpg` and `httpx` are asynchronous. The Kafka, Cloud Storage and Firebase libraries are not, so their calls run in
threads; for Kafka, eventkit does this. claims-worker runs the relay and the results consumer in one `TaskGroup`:
if either fails, the process exits and is restarted.
