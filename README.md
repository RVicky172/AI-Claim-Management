# Claims Reimbursement Platform

A learning project: an event-driven claims system on Google Cloud. A person submits a claim with one to three
documents, an AI pre-adjudication service reads them, and clear rules approve the claim, reject it or send it to a person.

**Status:** the local system supports claim submission and outcomes; staff can review claims and provide feedback on the
AI result. It runs locally with Docker. On Google Cloud, Terraform creates it for
a demo and deletes it afterwards; the complete platform ran there on 2026-12-23. See the [roadmap](specs/roadmap.md).

All people, providers and documents here are fictional. The project is not connected to any real organisation, and
must not receive real medical or personal data.

| Part | Built with |
| --- | --- |
| Web app | React, TypeScript |
| Services | Python with `asyncio`: claims-api (including claims-worker), adjudicator, data-uploader, ai-pre-adjudication |
| Events | Apache Kafka |
| Infrastructure | Terraform |
| Google Cloud | Cloud Run, Compute Engine, Managed Kafka, Cloud SQL, Cloud Storage, BigQuery, Gemini, Firebase Authentication |

## Run it

You need Docker. The check also needs [uv](https://docs.astral.sh/uv/) and Node.js.

```bash
docker compose up --build --wait   # web http://localhost:5173; all addresses: infra/local/README.md
python scripts/check.py            # check every service
python scripts/check.py --e2e      # check the running system
docker compose down
```

Test users with random passwords are written to `.local/users.json`, which Git ignores.
More: [local platform](infra/local/README.md).

For Google Cloud, start with the [GCP documentation](docs/gcp/README.md). Creating them costs
money: read the [Terraform guide](docs/gcp/06-terraform-guide.md) first.

## Where to start

- **Understand it:** [documentation](docs/README.md), in reading order
- **Build it:** [roadmap](specs/roadmap.md) and [workflow](specs/workflow.md)
- **Work on one service:** [repository structure and teams](docs/shared/02-repository-and-teams.md)
- **APIs and events:** [contracts](shared/contracts/README.md)
- **Test data:** [sample claims](tests/samples/README.md)
