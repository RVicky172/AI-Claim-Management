# System documentation

These documents apply to both local development and Google Cloud. Read them in order before changing shared behavior.

| # | Document | Covers |
| --- | --- | --- |
| 01 | [Requirements](01-requirements.md) | Scope and functional/non-functional requirements |
| 02 | [Repository structure and team ownership](02-repository-and-teams.md) | Code layout, service boundaries and team ownership |
| 03 | [Users, roles and groups](03-users-and-access.md) | Roles, permissions, groups and access checks |
| 04 | [Failure handling](04-failure-handling.md) | Retries, dead letters, replay and recovery |
| 05 | [Detailed design](05-detailed-design.md) | API, upload, states, tables, events, rules, AI pre-adjudication and human review (sections 4.1–4.8, 4.12) |
| 06 | [Glossary](06-glossary.md) | Project terms such as outbox, consumer group, generation and NEEDS_REVIEW |

Exact API and event shapes are in [shared contracts](../../shared/contracts/README.md).

Numbers in filenames and this index give the reading order within this folder. Section numbers inside documents are
stable references used by code, specs and other documentation.
