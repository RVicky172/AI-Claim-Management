# Shared documentation

These documents apply to all [four systems](../systems/README.md), both locally and on Google Cloud. Read them in order before changing shared behavior.

| # | Document | Covers |
| --- | --- | --- |
| 01 | [Requirements](01-requirements.md) | Scope and functional/non-functional requirements |
| 02 | [Repository structure and team ownership](02-repository-and-teams.md) | Code layout, service boundaries and team ownership |
| 03 | [Users, roles and groups](03-users-and-access.md) | Roles, permissions, groups and access checks |
| 04 | [Failure handling](04-failure-handling.md) | Retries, dead letters, replay and recovery |
| 05 | [Glossary](05-glossary.md) | Project terms such as outbox, consumer group, generation and NEEDS_REVIEW |
| 06 | [Networking](06-networking.md) | How the services and the CI/CD pipeline connect, locally and on Google Cloud |

Exact API and event shapes are in [shared contracts](../../shared/contracts/README.md).

Numbers in filenames and this index give the reading order within this folder. Section numbers inside documents are
stable references used by code, specs and other documentation.
