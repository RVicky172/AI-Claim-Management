# Google Cloud

This track describes the target Google Cloud architecture, account setup, deployment and operation. It is separate from
the [local development and testing track](../local/README.md).

> **Status (2026-12-21):** The application is implemented and tested locally. No Google Cloud resources or deployment
> scripts have been created. Cloud architecture and commands below are the target for roadmap features 030–032, not
> evidence of a deployed system. Do not create, change or delete resources without the user's approval.

## Read in this order

1. [01 — Account and CLI setup](01-account-and-cli-setup.md) — prepare an account, project, budget and CLI when Phase 3
   begins.
2. [02 — High-level design](02-high-level-design.md) — cloud services and why we use them, data flow,
   security, scale, cost, and what exists between demos.
3. [03 — Low-level design](03-low-level-design.md) — Cloud Run settings, identities, observability, Cloud Storage,
   Cloud SQL, Managed Kafka, configuration and secrets, Gemini, and the life of every resource. Behaviour shared with local is in the
   [detailed design](../systems/README.md).
4. [04 — Deployment guide](04-deployment-guide.md) — planned cloud setup, deploy, demo, rollback and teardown steps.

Shared behavior and service boundaries are in the [system documentation](../shared/README.md).
Current implementation details are in each [service README](../../services/).

The leading numbers indicate reading order within this track. Existing section numbers inside the documents remain
stable references.
