# 001 — Local Platform and eventkit

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 0 · **Created:** 2026-12-20 · **Owner:** Platform

## Summary

Give every team the same working surroundings on one machine, without a Google account: Kafka, PostgreSQL, and
stand-ins for Cloud Storage and Firebase sign-in, all in Docker. Also provide **eventkit**, the small shared Python
library that sends and receives Kafka events safely. Both services that use Kafka need the same difficult parts: never
lose an event, survive repeated events, and stop cleanly. They are solved and tested once here, before any claim
feature depends on them.

## User Stories

- **US-1:** As a service developer, I want the databases, topics, bucket and test users to exist after one command, so
  that I can start on my feature at once.
- **US-2:** As a service developer, I want to save an event with my data and trust that it reaches Kafka, even if Kafka
  is down at that moment.
- **US-3:** As a service developer, I want to write only the code that handles one event, and leave retries, bad
  messages and shutdown to the library.
- **US-5:** As an operator, I want one failing event to be set aside, so that other claims continue, and to find and
  replay it later.
- **US-4:** As a learner, I want to look inside Kafka and see topics, messages and consumer groups.

## Acceptance Criteria

### Local platform

- [x] **AC-1:** When `docker compose up --build --wait` runs, then Kafka, PostgreSQL, both stand-ins and the four
      existing services are healthy within 2 minutes, not counting downloads. A second run changes nothing and also
      succeeds. _(manual measurement)_
- [x] **AC-2:** Then Kafka has exactly the topics `claim.submitted.v1`, `claim.adjudicated.v1`,
      `claim.reviewed.v1` and `claims.dead-letter.v1` with 3 partitions each, and sending to any other topic fails. _(e2e)_
- [x] **AC-3:** Then PostgreSQL 16 has the databases `claims` and `adjudication`, each with its own user, and neither
      user can connect to the other database. _(e2e)_
- [x] **AC-4:** Then the documents bucket exists, and a file sent with a signed `PUT` URL is stored and can be read
      back. A browser page from `http://localhost:5173` is allowed to send it. _(e2e)_
- [x] **AC-5:** Then the five users of `docs/system/03-users-and-access.md` 7.5 exist. Each can sign in, and the token contains
      exactly their role and groups. Passwords are random, stored only in `.local/users.json`, and Git ignores that
      file. If the file already exists, its users are used. _(e2e)_
- [x] **AC-6:** Data survives `docker compose down` and is erased by `docker compose down -v`. After erasing, the next
      start creates everything again. _(manual)_
- [x] **AC-7:** Every port is reachable only from this machine. _(e2e)_
- [x] **AC-8:** A list states which Cloud Storage and Firebase behaviours the stand-ins do **not** copy, so that they are
      tested on Google Cloud in Phase 3. _(manual review)_

### eventkit: sending

- [x] **AC-9:** Given an event saved in the same transaction as other data, when the transaction commits, then the event
      is in Kafka within 2 seconds. When it rolls back, the event is never sent. _(integration)_
- [x] **AC-10:** Given Kafka is stopped, when 20 events are saved, then nothing is lost, and all 20 arrive within
      30 seconds of Kafka returning. _(integration)_
- [x] **AC-11:** Given the sender stops after Kafka accepted an event but before this was recorded, then the event is
      sent again after restart. Duplicates are allowed, losses are not. _(integration)_
- [x] **AC-12:** With two senders running, 200 events all arrive, and in normal operation each arrives once.
      _(integration)_

### eventkit: receiving

- [x] **AC-13:** An event counts as done only after its handler succeeds or its failure is stored. If the process dies
      while handling, the event is delivered again after restart. _(integration)_
- [x] **AC-14:** A message that is not a valid event is stored as dead with its original bytes, reason, topic, partition
      and offset, and a copy matching `claims.dead-letter.v1` is sent. The next message is then handled. _(integration)_
- [x] **AC-15:** If a handler keeps failing for one event, the event is set aside after three quick attempts, and an event
      behind it is handled less than 10 seconds later than without the failure. The event set aside is tried again after
      1, 5 and 30 minutes and then marked dead. _(integration, with shorter delays)_
- [x] **AC-22:** If a dependency is down, the consumer pauses and tries the same event again with growing delay of at most
      30 seconds. After recovery, all events are handled, none is set aside. _(integration)_
- [x] **AC-23:** Failed events can be listed, replayed and discarded from the command line. Who and why are stored. A
      replayed event is handled by the running consumer. _(integration)_
- [x] **AC-24:** A helper lets a handler skip an event it already processed; handling the same event twice changes data
      once. _(integration)_
- [x] **AC-16:** When asked to stop, the consumer finishes or abandons its current event and exits within 10 seconds.
      _(integration)_

### eventkit: general

- [x] **AC-17:** The trace ID of the request that saved an event is available to the handler that receives it, and
      appears in both log lines. Logs are one JSON object per line, as in LLD 4.11. _(integration)_
- [x] **AC-18:** Moving from local Kafka to Google's Managed Kafka needs only different environment variables. The
      settings for both are checked; the real connection is proven in feature 030. _(unit)_
- [x] **AC-19:** The library contains no business terms: the gate fails if "claim" or "adjudicat" appears in its source.
      _(unit)_
- [x] **AC-20:** The adjudicator skeleton uses eventkit for its logs, and its image still builds, runs as a normal user
      and stays under 300 MB. _(e2e, manual measurement)_
- [x] **AC-21:** The example `claim.submitted.v1` event from `shared/contracts/` travels from a saved database row, through
      Kafka, to a test handler. _(integration)_

## Non-Functional Requirements

- The fast gate needs no Docker and stays under 60 seconds. Integration tests start what they need by themselves and
  finish in under 3 minutes.
- While idle, the whole local system uses less than 3 GB of memory.
- Waiting for Kafka or the database never blocks the event loop for more than 100 ms.
- Passwords of the local databases are fixed, obviously local (`local-only`) and used nowhere else. Passwords of people
  are never in the repository.

## Out of Scope

- Tables for claims or adjudications (010 and 021). The outbox table's shape is defined here; each service creates it
  in its own database.
- Connecting the services to Kafka, storage or sign-in (010 to 021).
- A real connection to Google Cloud (030). Scaling by consumer lag (backlog).

## Open Questions

None. Answered by the user on 2026-12-20:

- **Q1** Kafka UI is included.
- **Q2** Users are created automatically, but passwords stay out of the repository (D-013). Roles: D-012.
- **Q3** Do not stop. Set failing events aside, track and replay them (D-014).

## Changelog

- 2026-12-20 — Created.
- 2026-12-20 — Approved with the user's changes: three roles and five users, local password file, failing events set
  aside and replayable (AC-5, AC-13 to AC-15, AC-22 to AC-24), topic `claim.reviewed.v1`.
- 2026-12-20 — Folders renamed by D-017. Paths in this feature were updated where the file still exists; its Compose
  files per service, `src/` folders, `--unit` and `CLAUDE.md` per service no longer do.
- 2026-12-22 — At the user's request: a database viewer (pgAdmin, `pgadmin`) joins the local platform, and vague Compose
  services were renamed: `storage-emulator`, `auth-emulator`, `seed-local-data`, `kafka-create-topics`,
  `claims-db-migrate`, `adjudication-db-migrate` (D-038).
