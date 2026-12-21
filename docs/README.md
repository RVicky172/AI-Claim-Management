# Documentation

Read in this order.

| # | Document | Answers |
| --- | --- | --- |
| 1 | [Google Cloud account and CLI setup](01-gcp-account-and-cli-setup.md) | How do I get an account, control cost and run `gcloud`? |
| 2 | [Requirements](02-requirements.md) | What must the system do, and what is out of scope? |
| 3 | [High-level design](03-hld.md) | Which services and GCP products, and how does data flow? |
| 4 | [Low-level design](04-lld.md) | Tables, states, rules, failure handling, Cloud Run settings |
| 5 | [Deployment guide](05-deployment-guide.md) | How do we run it locally, deploy it, demo it and turn it off? |
| 6 | [Repository structure and team ownership](06-repository-and-teams.md) | Where does code live, and how do teams work independently? |
| 7 | [Users, roles and groups](07-users-and-access.md) | Who may do what, and how is it checked? |
| 8 | [Failure handling](08-failure-handling.md) | What happens when something breaks, and how do we replay it? |
| 9 | [Local development guide](09-local-development.md) | How do I run, change and check it on my own machine? |

Diagrams and their sources are in [diagrams/](diagrams/README.md). API and event definitions live in [shared/contracts/](../shared/contracts/README.md). Work is tracked in
[specs/roadmap.md](../specs/roadmap.md).
