# Learnings & Gotchas

Non-obvious facts discovered while building. Keep entries short; group by topic (`## <Topic>`). Add one when
something cost more than ~10 minutes or the fix was non-obvious. Delete entries that become wrong.

## Google Cloud

- Terraform: `google_sql_user`, `google_sql_database` and Kafka topics need `deletion_policy = "ABANDON"`, or `destroy` can fail
  on a user that owns tables, and waits for each topic. They go with their instance or cluster.
- `google_managed_kafka_cluster.bootstrap_address` has no port, although `gcloud` shows one. Our output adds `:9092` (2026-12-22).
- On Windows `terraform test -filter` needs `tests\name.tftest.hcl`; with `/` it finds nothing and still says `Success! 0 passed`.
- Google always reports `sign_in.phone_number` in `google_identity_platform_config`. Without that block in the code, every
  plan shows a change. The mocked tests cannot see this: plan twice against the real project (2026-12-22).
- `gcloud` on Windows may pick a separately installed Python; then `gcloud run worker-pools deploy`, `update` and others fail with
  "gRPC is not installed". Set `CLOUDSDK_PYTHON` to `platform/bundledpython/python.exe` of the SDK (2026-12-22).
- Artifact Registry cannot clean up tagged images while immutable tags are on (2026-12-22).
- `terraform init` can fail with "connection was forcibly closed" when IPv6 to the registry is unstable. Run it again.
- `gcloud sql users create` puts PostgreSQL users in `cloudsqlsuperuser`. Make users with SQL if databases must be separate.
- A deleted Cloud SQL instance keeps a final backup by default, and Cloud Storage keeps deleted files, billed, for 7 days.
  Both have to be switched off.
- Gemini 2.5 models were retired on Google Cloud on 2026-10-20. Older tutorials fail; check the model versions page.
- The trial credit hides spending from budget alerts unless credits are excluded from the budget.

## GitHub

- A workflow's manual Run button appears only when its file is on the default branch.
- Federation rules need the exact owner shown by `gh repo view`. Since 2026-12-22 that is the local Git user (D-039).
- A required check stays pending, and blocks merging, when a folder filter keeps its workflow from starting. A skipped job
  or step counts as passed (002).

## Samples

- Service dates in `tests/samples/` are relative to generation day. After about 160 days "approve" cases turn into
  `SERVICE_DATE_TOO_OLD`. Regenerate them.

## Local development

- Run one copy of the system at a time: a service started alone and the full system use the same ports.
- `uv sync` in a Dockerfile with a cache keeps the build of our own package until `pyproject.toml` changes, so the image
  gets old code. `--refresh-package NAME` prevents it; a repository test checks that it is there.
- `python scripts/check.py --fix` before the gate saves a round trip on formatting.
- `docker compose up --wait` fails when a one-shot container exits, unless another service depends on it with
  `service_completed_successfully`.
- The Cloud Storage stand-in accepts everything: wrong signatures, overwrites, files that are too large. Those rules can
  only be proven on Google Cloud.
- On Windows use `127.0.0.1`, not `localhost`, for ports of containers. IPv6 is tried first and costs 2 s per connection.
- In Git Bash, `docker compose exec ... /opt/...` needs `MSYS_NO_PATHCONV=1`, or the path is rewritten.
- `asyncio.to_thread` shares few threads (5 on one CPU). One hanging service can use them all and then also blocks token
  checks. Give slow services their own `ThreadPoolExecutor`.
- The Firebase emulator renews tokens although `revoke_refresh_tokens` was called; real Firebase refuses. Compare `auth_time` yourself to see
  ended sessions in both places (2026-12-22).
- The Firebase emulator forgets its users when it stops. `--import` and `--export-on-exit` on a volume keep them, passwords and roles included, if
  the container gets time to stop (`stop_grace_period`) (2026-12-22).
- `google-cloud-storage` adds `Host` to the `headers` dictionary given to `generate_signed_url`. Pass a copy.
- With the Firebase emulator, `firebase-admin` accepts expired tokens and changed roles. Test sign-in against the real
  verification with a key made in the test. Never set `FIREBASE_AUTH_EMULATOR_HOST` in the cloud.
- `firebase-admin` fixes the `httpx` version. Keep our own requirement at or below it.
- In tests, call `setup_logging` inside the test, not in a fixture: pytest resets logging after the setup phase.
- `confluent_kafka.aio.AIOProducer` cannot send headers. Use the normal `Producer`; its `produce` does not block.
- In a strict Pydantic model, a `BeforeValidator` on `date` hands the next check a Python text, and strict mode refuses it,
  even in `model_validate_json`. Convert the value in the validator itself.
- Pydantic's `model_dump(exclude_none=True)` drops `None` at every depth, not only at the top. A correction with
  `correct_value: null` lost the field and later broke with a KeyError. Remove the one optional field by hand (2026-12-21).
- On Windows, `Path.write_text` writes CRLF. Edit repository files from Python with `write_bytes`, or Git shows every line
  as changed. Git Bash's `grep` hides the `\r`; count with Python.

## Website

- For a browser, `localhost:5173` and `127.0.0.1:5173` are different origins. A page opened by the other address got a
  CORS error from claims-api (preflight 400) after sign-in. Locally `ALLOWED_ORIGINS` lists both (2026-12-21).
- `npm test` fails with "failed to find the current suite" if the terminal was opened in `d:` instead of `D:`, as VS Code
  does. `python scripts/check.py web` always works.
- `openapi-typescript` does not install next to TypeScript 7. `npm run api-types` runs it separately, with a fixed version.
- In nginx, one `add_header` in a `location` drops all headers of the server. Use `expires` for caching there.
- With Vitest's fake timers, let the first answer render (`advanceTimersByTimeAsync(0)` in `act`) before moving time
  on. In one big step React renders late and timers set by effects start late too (2026-12-21).
- Vite 8 refuses `?raw` imports outside `services/web` ("Denied ID"). `node_modules/.vitest-cache` hid it: the old
  contract's transform was reused until the contract changed. `vite.config.ts` allows `shared/contracts` (2026-12-21).

## Gemini

- Test `google-genai` with `HttpOptions(httpx_async_client=...)` and an `httpx2.MockTransport`; it needs credentials with a
  made-up token. The library's own `timeout` does nothing there, so limit the time with `asyncio.timeout`.

## 2026-12-21 — Python `read_text()` on Windows garbles UTF-8 source files

`pathlib.Path.read_text()` without `encoding=` uses the Windows code page (cp1252), so "·" and "…" in a `.tsx` file came
back as "Â·" and "â€¦" after a scripted edit written as UTF-8. Tests did not notice. Always pass `encoding="utf-8"` to
`read_text`/`open` in edit scripts; repair with `text.encode("cp1252").decode("utf-8")`.

## 2026-12-21 — ruff formats Python code blocks inside Markdown

ruff formats Python code blocks inside Markdown files too, so a code sketch in a plan or README can fail
`python scripts/check.py`. Run `python scripts/check.py --fix`, or write the sketch already formatted.

## 2026-12-22 — Cloud Run reports a faulty worker pool as deployed

A worker pool version whose start check always fails is restarted for 5 minutes, then marked `Ready` and given all instances; `gcloud`
ends with 0. Do not trust the exit code or `Ready`. Watch `MinInstancesProvisioned` of the version and set an own limit well below 5
minutes. Services were not tried with a faulty version. New IAM rights can need minutes; retry a 403 before blaming the role.

## 2026-12-22 — `ref == refs/heads/main` does not keep pull requests out

GitHub's event `pull_request_target` runs for a pull request, also from a fork, but its token says `refs/heads/main`. A sign-in condition
for a cloud must check `event_name` too.

## 2026-12-22 — GitHub drops waiting runs of a concurrency group

By default only one run waits; the next one to arrive cancels it, even if it belongs to an older commit whose check was slow. For
deployments use `queue: max` (up to 100 wait; not together with `cancel-in-progress: true`). Order is by arrival, so the script must still
refuse an older commit. actionlint 1.7.12 reports `queue` as unknown.

## 2026-12-22 — GitHub's machines have an older Docker Compose

`docker compose build --provenance=false` works locally (v5.8) but fails on `ubuntu-24.04` with `unknown flag`. Use the environment variable
`BUILDX_NO_DEFAULT_ATTESTATIONS=1`. A change of `deploy.yml` starts no deployment, so after repairing it use the button.

## 2026-12-22 — `gcloud artifacts docker tags add` needs the right to delete

Moving an existing tag with it deletes the tag first, which *Artifact Registry Writer* may not do (`artifactregistry.tags.delete`). The first
image works, the second fails. Pull the stored image by its digest and push it under the tag: that only needs `tags.update`.

## 2026-12-22 — Cloud Run checks a service version only when it gets traffic

`gcloud run services update --no-traffic` ends with 0 for an image that cannot start. The start check runs at `update-traffic`, which then fails, and
users stay on the old version. The next `update-traffic`, back to the old version, works but ends with an error too, repeating the
old failure: read `spec.traffic` and `status.traffic`. After it is retired, the faulty version says `Ready: True`; look at `ContainerHealthy`.

## 2026-12-22 — Parallel image builds of one service can mix their contents

Two builds of claims-api from different commits at the same time shared uv's cache (`--mount=type=cache`): one image got the code of the other.
Build versions of the same package one after another, with `--no-cache`, and look inside. GitHub is not affected: one machine per build.

## 2026-12-22 — Right after up, Google itself refuses some signed-in requests

For the first minutes, some requests to claims-api got 401 `The access token could not be verified` from Google, before our service (latency 0 s
in the request log). That answer has no CORS headers, so the browser reports a CORS error. 2 of 10 were refused up to 90 s after public access was
set; 3 minutes after it, 150 of 150 worked. Probably the new access rule was still spreading. Do not change CORS; wait and try again.

## 2026-12-22 — The BigQuery stand-in differs from BigQuery in two ways

Creating a dataset or table that exists gives HTTP 500 with "already created", not 409; `infra/local/setup.py` looks at the text. Rows sent twice with
one `insertId` are both kept; read the view `results`, not the table `runs`. In both, refused rows are reported inside an answer that says 200.

## 2026-12-23 — When `up` is killed halfway, import; do not delete

`up` ran inside a Claude Code session and died with it after 9 minutes. Google finished Kafka, databases and jobs anyway, but Terraform's state did not know the parts
created in its last seconds, nor Kafka. Repair: check that no `terraform.exe` runs and the lock is one's own; `force-unlock` with the *generation number* of
`demo/default.tflock` (the ID in the file is refused); import the missing parts with `import` blocks; plan; apply only if it says `0 to destroy`. Start `up` in a
terminal of its own, not inside a session.

## 2026-12-23 — `gcloud` hangs when IPv6 leads nowhere

Every `gcloud ... list` waited for minutes in `create_connection`, and `python infra/status.py` with them, while browser and `curl` worked: they fall back to IPv4 fast,
`gcloud` tries IPv6 first. Test: `curl -6 https://run.googleapis.com/` fails, `curl -4` answers. Google Cloud is fine; use another network, or IPv4 only.
Ending `gcloud.cmd` after a time limit is not enough: its Python goes on and is waited for. `status.py` ends the whole tree since 2026-12-23.
After down, Cloud Run's own internal address `serverless-ipv4-cloudrun-*` can remain for a while; it is internal and not ours to delete.
