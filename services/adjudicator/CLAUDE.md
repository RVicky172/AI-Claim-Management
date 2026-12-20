# adjudicator

Read `README.md` here first, then `docs/04-lld.md` 4.5 and 4.6. Repository rules are in the root `CLAUDE.md`.

- Package `adjudicator`, Python 3.13. Work only in this folder; a contract change is a separate, earlier change.
- Rules are pure functions in the documented order. Test both sides of every limit.
- Commit the Kafka offset only after the result is stored. Every event may arrive twice.
- The process has no HTTP port. It is healthy while the file in `READY_FILE` exists, and must stop within 10 seconds.
- Check: `python scripts/check.py adjudicator` from the root. Add a library: `uv add NAME` here, and record it in
  `specs/tech-stack.md`.
