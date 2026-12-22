# Claims Reimbursement Platform — Tech Stack

> Approved technologies. Adding or replacing anything here requires updating this file and logging the
> decision in `specs/memory/decisions.md` (Constitution III).

**Last updated:** 2026-12-22. Exact versions are pinned in each service's lockfile when the service is created.

---

## Runtime

| Concern | Choice | Why |
| --- | --- | --- |
| Backend language | Python 3.13, `asyncio` | Requested; 3.13 has wide library support |
| API | FastAPI, Uvicorn, Pydantic | Async; creates OpenAPI |
| Kafka client | `confluent-kafka`, through `shared/eventkit` | Used in Google's own Managed Kafka examples. Its async producer cannot send headers, so eventkit runs the normal client in threads. |
| Google sign-in for Kafka | `google-auth` with `requests` | Official |
| Database access | SQLAlchemy (async) with `asyncpg`; Alembic | Async, explicit transactions, migrations |
| HTTP client | `httpx` | Async |
| Cloud Storage, tokens | `google-cloud-storage`, `firebase-admin` | Official. Blocking, so called in threads. |
| AI | `google-genai`, model `gemini-3.5-flash-lite` | Official SDK; low price; model listed until at least 2027-07-21 |
| Agent of AI pre-adjudication (024, planned) | `langgraph` (MIT), in ai-pre-adjudication only | Requested; steps and their trace are visible. Brings LangSmith, whose outside tracing is blocked. |
| PDF pages | `pypdf` (BSD) | Counts pages before the model is paid for; no further libraries |
| Web server | nginx, unprivileged image | Serves static files; runs as a normal user |
| Frontend | React 19, TypeScript, Vite, Firebase JS SDK | Requested; small and common |
| UI components | shadcn/ui (code copied into `services/web/src/components/ui/`), Tailwind CSS 4 with `@tailwindcss/vite`, `class-variance-authority`, `clsx`, `tailwind-merge`, `@radix-ui/react-slot`, `lucide-react`; typeface Geist and Geist Mono from `@fontsource-variable` (OFL), bundled | Requested (015); one static CSS file and fonts from the site itself (`style-src 'self'`, `font-src 'self'`) |
| Events | Kafka with JSON, validated by JSON Schema | Readable while learning; no registry to run |
| Data | PostgreSQL 16 | Mature; available in Cloud SQL |

## Google Cloud

| Concern | Choice |
| --- | --- |
| Compute | Cloud Run services and worker pools; jobs for migrations; one Compute Engine machine for data-uploader (024, planned) |
| Kafka | Managed Service for Apache Kafka, created per demo |
| Data | Cloud SQL `db-f1-micro`, two instances; Cloud Storage; both created per demo |
| Analysis | BigQuery: results of AI pre-adjudication, kept between demos (024, planned) |
| Identity | Firebase Authentication, IAM, Workload Identity Federation, Secret Manager |
| Images | Artifact Registry |
| Observability | Cloud Logging, Monitoring, Trace |
| Region | `us-central1`; Gemini location `global` |

## Tooling (dev only)

| Concern | Choice |
| --- | --- |
| Python packages | `uv`, one project and lockfile per service |
| API types | openapi-typescript, run by `npm run api-types`, not installed |
| Lint and format | Ruff (Python), Biome (web) |
| Types | mypy (strict), TypeScript |
| Tests | pytest, pytest-asyncio, Testcontainers; Vitest, Testing Library, jsdom; Playwright; k6 |
| Local runtime | Docker Compose; `fake-gcs-server`, Firebase Auth emulator, BigQuery emulator (`goccy/bigquery-emulator`; 024, planned), Kafka UI (`kafbat/kafka-ui`), pgAdmin (`dpage/pgadmin4`) |
| CI/CD | GitHub Actions; `google-github-actions/auth` (by Google, Apache 2.0, fixed to a commit) to sign in without a key (031) |
| Infrastructure | Terraform with the providers `hashicorp/google` and `hashicorp/random` (passwords that never reach the state) (D-042) |

## Explicitly Not Used (and why)

| Rejected | Reason |
| --- | --- |
| Pub/Sub | Cheaper and simpler, but Kafka is a learning goal |
| GKE | Cluster to run and pay for; Cloud Run is enough |
| Partner AI models on Google Cloud | Trial credit does not cover partner models |
| Google's Agent Development Kit; LangChain's model classes | LangGraph is the one agent framework (D-048); Gemini is called with `google-genai` |
| `gcloud` scripts for infrastructure | They would have to find, order, retry and delete everything themselves; Terraform does it (D-042) |
| Avro and Schema Registry | Another system to run; JSON Schema in the repository is enough for two events |
| One shared `uv` workspace | One lockfile would tie all teams' upgrades together |
