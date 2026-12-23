# Google Cloud

This track describes the target Google Cloud architecture, account setup, deployment and operation. It is separate from
the [local development and testing track](../local/README.md).

> **Status (2026-12-22):** The application is implemented and tested locally. On Google Cloud
> only the free base exists; nothing is deployed. Cloud architecture and commands below are the target for roadmap features 030–032, not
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
5. [05 — Kafka guide](05-kafka-guide.md) — Kafka for beginners, and creating, checking and deleting it step by step.
6. [06 — Terraform guide](06-terraform-guide.md) — why we use Terraform, what our code does and every command.
7. [07 — Services and workflows](07-services-and-workflows.md) — every Google Cloud service we use, with one figure each.
8. [08 — Demo guide](08-demo-guide.md) — one demo from up to down: checklist, what to show, what to type.

Shared behavior and service boundaries are in the [system documentation](../shared/README.md).
Current implementation details are in each [service README](../../services/).

The leading numbers indicate reading order within this track. Existing section numbers inside the documents remain
stable references.
