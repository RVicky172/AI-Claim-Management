# 000 — Monorepo Foundation · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 Three Python skeletons.** Each service is its own `uv` project with a `src/` package. claims-api and ai-agent are
FastAPI apps with only `GET /health/live`. The adjudicator is an `asyncio` program that logs `ready` and waits for a
stop signal; it has no HTTP port, as in Cloud Run worker pools. `claims_api/worker.py` waits for feature 012.

**§2 Web skeleton.** Vite, React and TypeScript with one page showing the title. The image builds the site, then serves
it with unprivileged nginx on port 8080.

**§3 Images.** Two stages: `uv sync --frozen --no-dev` in the first, then only the virtual environment and source on
`python:3.13-slim`, run as user 10001. The build context is the service folder, which proves that it stands alone.
`eventkit` in feature 001 will need a named extra build context for its path; that is decided there.

**§4 Compose.** Each service has a `compose.yaml`. The root file uses `include` to combine them. Health checks use
Python's standard library, so images need no curl. The adjudicator's check looks for a file it writes when ready.

**§5 The gate.** `scripts/check.py` uses only the standard library, so `python scripts/check.py` works before anything
is installed. It finds services by folder, runs each step with `uv run --project` or `npm`, continues after a failure,
and ends with a table of results. Repository-wide checks run first through `uv run --no-project --with ...`:

- contract files are valid and examples match (AC-6)
- required files exist (AC-1)
- no service imports another, found by reading imports with `ast` (AC-5)
- provider names in samples and examples start with `Sample ` (AC-8)

`--integration` and `--e2e` are accepted now and report "nothing to run" where a service has no such tests.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `services/{claims-api,adjudicator,ai-agent}/…` | new | `pyproject.toml`, `uv.lock`, `Dockerfile`, `.dockerignore`, `compose.yaml`, `CLAUDE.md`, `src/`, `tests/` |
| `services/web/…` | new | Vite app, Vitest test, `Dockerfile`, `nginx.conf`, `compose.yaml` |
| `compose.yaml` | new | Includes the four files above |
| `scripts/check.py` | new | The gate |
| `tests/repo/test_*.py` | new | Contract, structure, import and naming checks |

## Data Structures & Interfaces

```
python scripts/check.py [service] [--unit | --integration | --e2e | --fix]     exit 0 = pass, 1 = fail

GET /health/live  ->  200 {"status": "ok"}

adjudicator log line:  {"severity": "INFO", "service": "adjudicator", "message": "ready"}
```

Local ports: web 5173, claims-api 8080, ai-agent 8090, all bound to 127.0.0.1.

## Techniques

- `uv` downloads Python 3.13 itself, so the machine's 3.14 does not matter.
- Windows has no `SIGTERM` handler in `asyncio`. Containers run Linux; the stop test runs against the container.

## Test Approach

| AC | Test file | Type |
| --- | --- | --- |
| AC-1 | `tests/repo/test_structure.py` | unit |
| AC-2 | Timed `docker compose up --build --wait` | manual measurement |
| AC-3 | `services/*/tests/unit/test_health.py`; `tests/e2e/test_skeleton.py` | unit, integration |
| AC-4 | `tests/repo/test_check.py`, with a failing dummy project | integration |
| AC-5 | `tests/repo/test_boundaries.py`, with a deliberate violation | unit |
| AC-6 | `tests/repo/test_contracts.py`, with a broken copy | unit |
| AC-7 | `docker image inspect`, `docker run … id -u` | manual measurement |
| AC-8 | `tests/repo/test_names.py`, with a bad name | unit |

## Risks & Mitigations

- The gate may exceed 60 seconds across four projects. Measure first; if needed run services in parallel.
- Docker Desktop must be running for AC-2, AC-3 and AC-7.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-20 |
| II. Test-gated delivery | ✅ | Creates the gate |
| III. Small dependencies | ✅ | Only libraries already in `tech-stack.md`; test tools are development-only |
| IV. Memory maintained | ✅ | Tasks include it |
| V. Independent services | ✅ | Checked by AC-1 and AC-5 |
| VI. Events | — | No events yet |
| VII. AI reports, rules decide | — | No AI yet |
| VIII. Local first | ✅ | Docker only |
| IX. Secure and fictional | ✅ | Non-root images; AC-8 |
| X. Asynchronous Python | ✅ | Skeletons are async |
