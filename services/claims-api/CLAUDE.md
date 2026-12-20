# claims-api

Read `README.md` here first, then `docs/04-lld.md` 4.1 to 4.5. Repository rules are in the root `CLAUDE.md`.

- Package `claims_api`, Python 3.13. Work only in this folder; a contract change is a separate, earlier change.
- Layers: `api` and `worker` → `application` → `domain`. `domain` does no I/O.
- Every endpoint must exist in `contracts/openapi/claims-api.v1.yaml` with the same `operationId`; a test checks it.
- Never accept file bytes. Never put a file name in an object path. Never log tokens or signed URLs.
- Check: `python scripts/check.py claims-api` from the root. Add a library: `uv add NAME` here, and record it in
  `specs/tech-stack.md`.
