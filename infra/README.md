# infra

**Owner:** Platform team · **Status:** `local/` works; `terraform/` applied for the first time on 2026-12-22

- [`local/`](local/README.md): Kafka, PostgreSQL, storage, sign-in and test users for Docker Compose
- [`terraform/`](terraform/README.md): Google Cloud as code: `base`, made once, and `demo`, up and down for every demo
- `status.py`: what runs in the Google Cloud project and what it costs; reads only
- `deploy.py`: stores the image of one service, deploys it if the platform is up, or rolls it back; `.github/workflows/deploy.yml` runs it too (031)
- `cloud_users.py`: creates, renews or removes the five test users on Google Cloud; asks first (033, not run for real yet)

Local development: [local documentation](../docs/local/README.md). Google Cloud target: [GCP documentation](../docs/gcp/README.md)
and its [deployment guide](../docs/gcp/04-deployment-guide.md).
