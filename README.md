# Claims Reimbursement Platform

A learning project: an event-driven claims system on Google Cloud. A person submits a claim with one to three
documents, an AI agent reads them, and clear rules approve the claim, reject it or send it to a reviewer.

**Status:** design complete, service code not started. See the [roadmap](specs/roadmap.md).

All people, providers and documents here are fictional. The project is not connected to any real organisation, and
must not receive real medical or personal data.

| Part | Built with |
| --- | --- |
| Web app | React, TypeScript |
| Services | Python with `asyncio`: claims-api, adjudicator, ai-agent |
| Events | Apache Kafka |
| Google Cloud | Cloud Run, Managed Kafka, Cloud SQL, Cloud Storage, Gemini, Firebase Authentication |

## Where to start

- **Understand it:** [documentation](docs/README.md), in reading order
- **Build it:** [roadmap](specs/roadmap.md) and [workflow](specs/workflow.md)
- **Work on one service:** [repository structure and teams](docs/06-repository-and-teams.md)
- **APIs and events:** [contracts](contracts/README.md)
- **Test data:** [sample claims](samples/README.md)
