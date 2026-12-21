# Claims Reimbursement Platform

A learning project: an event-driven claims system on Google Cloud. A person submits a claim with one to three
documents, an AI agent reads them, and clear rules approve the claim, reject it or send it to a person.

**Status:** a claimant can do everything on the website: sign in, send a claim with documents, and see all claims. The event
reaches Kafka, the AI agent reports facts from the documents, and the rules decide. The claimant sees the outcome on the
claim page within seconds: approved, rejected or in review. Review by a person follows. See the [roadmap](specs/roadmap.md).

All people, providers and documents here are fictional. The project is not connected to any real organisation, and
must not receive real medical or personal data.

| Part | Built with |
| --- | --- |
| Web app | React, TypeScript |
| Services | Python with `asyncio`: claims-api, adjudicator, ai-agent |
| Events | Apache Kafka |
| Google Cloud | Cloud Run, Managed Kafka, Cloud SQL, Cloud Storage, Gemini, Firebase Authentication |

## Run it

You need Docker. The check also needs [uv](https://docs.astral.sh/uv/) and Node.js.

```bash
docker compose up --build --wait   # web http://localhost:5173, APIs on 8080/docs and 8090/docs, Kafka UI on 8085
python scripts/check.py            # check every service
python scripts/check.py --e2e      # check the running system
docker compose down
```

Test users with random passwords are written to `.local/users.json`, which Git ignores.
More: [local platform](infra/local/README.md).

## Where to start

- **Understand it:** [documentation](docs/README.md), in reading order
- **Build it:** [roadmap](specs/roadmap.md) and [workflow](specs/workflow.md)
- **Work on one service:** [repository structure and teams](docs/06-repository-and-teams.md)
- **APIs and events:** [contracts](shared/contracts/README.md)
- **Test data:** [sample claims](tests/samples/README.md)
