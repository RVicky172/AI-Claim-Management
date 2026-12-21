# 9. Local development guide

How to run, change and check the platform on your own machine. Nothing here touches Google Cloud or costs money.
For cloud deployment, use the [Google Cloud deployment guide](../gcp/04-deployment-guide.md).

## 9.1 What you need

| Tool | Used for |
| --- | --- |
| Docker Desktop (with Compose) | Running the whole system and the Google Cloud stand-ins |
| [uv](https://docs.astral.sh/uv/) | Python 3.13 and each service's packages; `uv` installs Python itself |
| Node.js and npm | The web app (`services/web`) |
| Python 3 | `scripts/check.py`, which needs only the standard library |
| Git | Version control |

On Windows every command below works in PowerShell. In Git Bash, `docker compose exec ... /opt/...` needs
`MSYS_NO_PATHCONV=1`, or the path is rewritten.

## 9.2 First start

```powershell
git clone <repository URL>
cd claims-data-uploader
docker compose up --build --wait   # builds every image and waits until all are healthy
python scripts/check.py            # lint, format, types and fast tests for every service
```

The first start creates five test users with random passwords in `.local/users.json` (see
[7.5 Test users](../system/03-users-and-access.md#75-test-users)). Git ignores that file. Sign in with them at
http://localhost:5173.

| Address | What |
| --- | --- |
| http://localhost:5173 | Web app |
| http://localhost:8080/docs | Claims API (OpenAPI page) |
| http://localhost:8090/docs | AI agent (OpenAPI page) |
| http://localhost:8085 | Kafka UI: topics, messages, consumer groups |
| `127.0.0.1:5432` | PostgreSQL: databases `claims` and `adjudication`, user = database name, password `local-only` |
| `127.0.0.1:9092` | Kafka for programs on this machine (containers use `kafka:19092`) |
| `127.0.0.1:4443` | Cloud Storage stand-in, bucket `claims-documents` |
| `127.0.0.1:9099` | Firebase Auth emulator, project `demo-claims` |

Every port is open on this machine only. The passwords protect nothing and are for local use only.

Three containers run once and stop, which is normal: `kafka-topics` creates the topics, `setup` the bucket and the
users, and `claims-migrate` / `adjudication-migrate` the tables.

What the stand-ins do not copy from Google Cloud: [local platform](../../infra/local/README.md#what-the-stand-ins-do-not-copy).

## 9.3 Everyday commands

```powershell
docker compose up --build --wait               # start, or rebuild after a change
docker compose up --build --wait adjudicator   # one service and what it needs
docker compose logs -f claims-api              # follow one service's log
docker compose ps                              # what runs, and its health
docker compose down                            # stop; data is kept
docker compose down -v                         # stop and erase databases, events and files
```

Users come from `.local/users.json`, so they survive `down -v`. To get new passwords, delete the file and start again.

## 9.4 Working on the web app

Run the web app with Vite for instant reloads, against the rest of the system in Docker:

```powershell
docker compose up --build --wait
docker compose stop web
cd services/web
npm install
npm run dev        # http://localhost:5173 or http://127.0.0.1:5173
```

`npm run dev` serves `/config.json` itself, pointing at the local API, storage and sign-in emulator. Other scripts:

| Command | Does |
| --- | --- |
| `npm run test` | Vitest tests |
| `npm run types` | TypeScript check |
| `npm run lint` / `npm run fix` | Biome check / format and fix |
| `npm run api-types` | Regenerates `src/api-types.ts` after a contract change |

Rules for the app (components, Content-Security-Policy, no secrets): [services/web/README.md](../../services/web/README.md).

## 9.5 Working on a Python service

Each service in `services/` is its own `uv` project with its own lockfile. Work inside one folder at a time.

```powershell
cd services/claims-api
uv sync                                  # create .venv from uv.lock
uv run pytest -q                         # tests
uv run ruff check . ; uv run ruff format .
```

The quickest loop is usually: change the code, run its tests, then rebuild only that container:

```powershell
docker compose up --build --wait claims-api
```

**Running a service outside Docker** (for a debugger): stop its container and start it with `uv`, using the host
addresses. Use `127.0.0.1`, not `localhost`: on Windows, IPv6 is tried first and each connection loses 2 seconds.
Example for the claims API:

```powershell
docker compose stop claims-api
cd services/claims-api
$env:DATABASE_URL = "postgresql+asyncpg://claims:local-only@127.0.0.1:5432/claims"
$env:GCP_PROJECT = "demo-claims"
$env:ALLOWED_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
$env:DOCUMENTS_BUCKET = "claims-documents"
$env:STORAGE_EMULATOR_HOST = "http://127.0.0.1:4443"
$env:STORAGE_PUBLIC_URL = "http://127.0.0.1:4443"
$env:FIREBASE_AUTH_EMULATOR_HOST = "127.0.0.1:9099"
uv run python -m claims_api.main          # listens on port 8080, or $env:PORT
```

The settings each service needs are in its README and in `compose.yaml`; change `postgres`, `kafka:19092`, `storage`
and `auth` to the `127.0.0.1` addresses in 9.2. A wrong or missing setting stops a service at start and names it.

| Service | Start command | Notes |
| --- | --- | --- |
| claims-api | `uv run python -m claims_api.main` | HTTP on 8080 |
| claims-worker | `uv run python -m claims_api.worker` | Same folder as claims-api; sends saved events to Kafka |
| adjudicator | `uv run python -m adjudicator` | Kafka consumer; `AI_AGENT_AUTH=none` locally |
| ai-agent | `uv run python -m ai_agent.main` | HTTP; set `$env:PORT = "8090"` if 8080 is taken; `AI_PROVIDER=fake` |

**Database changes:** edit the service's `database.py`, then with `DATABASE_URL` set run
`uv run alembic revision --autogenerate -m "what changed"`. Migrations run at start in the `*-migrate` containers.

## 9.6 The AI agent locally

Locally `AI_PROVIDER` is `fake`. The fake reader does not read: it knows the sample documents in `tests/samples/` by
their SHA-256 and reports "no valid invoice" for any other file, so such a claim goes to a person. `gemini` needs a
Google account and costs money; use it only on purpose.

## 9.7 Checks and tests

```powershell
python scripts/check.py                  # everything: lint, format, types, fast tests
python scripts/check.py claims-api       # one service
python scripts/check.py --fix            # format and auto-fix
python scripts/check.py --e2e            # end-to-end against the running system (start it first)
python scripts/check.py eventkit --integration   # real Kafka and PostgreSQL
```

`python scripts/check.py` must pass before a task is done or a commit is made. Fast tests finish within 10 seconds;
run `--integration` and `--e2e` only when needed. More: [testing strategy](../../specs/testing-strategy.md).

**Sample claims:** [tests/samples/README.md](../../tests/samples/README.md) lists eight fictional claims with expected
outcomes. Their service dates go stale after about five months; regenerate them with:

```powershell
uv run --no-project --with fpdf2 --with pymupdf python scripts/generate_sample_documents.py
```

## 9.8 Changing an API or event

APIs and events are defined in [shared/contracts/](../../shared/contracts/README.md). Change the contract first, as its
own change, and keep v1 backward compatible. Services never import each other or read each other's database. After an
API contract change, run `npm run api-types` in `services/web`.

## 9.9 Troubleshooting

| Problem | Fix |
| --- | --- |
| `docker compose up --wait` fails on a one-shot container | Read its log: `docker compose logs setup` (or `kafka-topics`, `claims-migrate`) |
| A port is already in use | Stop the other program, or the container of the service you run with `uv` |
| Connections take 2 seconds each | Use `127.0.0.1` instead of `localhost` |
| Signed in at one address but not the other | `localhost:5173` and `127.0.0.1:5173` are different origins with separate sessions; stay on one |
| Old data gets in the way | `docker compose down -v`, then start again |
| Forgot a password | Look in `.local/users.json` |
| The web check fails after a contract change | Run `npm run api-types` in `services/web` |

## 9.10 Rules that also apply locally

- Fictional data only. Never use real people, companies or medical data.
- Never commit `.local/`, `.env` files or keys.
- Follow the spec workflow in [specs/workflow.md](../../specs/workflow.md): no feature code without an approved spec.
