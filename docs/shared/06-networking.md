# 9. Networking: how the services connect

Who opens a connection to whom, over which address and port, and what protects it: on one computer, on Google Cloud, and for the CI/CD pipeline. Which events and APIs
travel over these connections: [Connections](../systems/README.md#connections).

## 9.1 The idea in short

The services and their connections are the same in both places. Only addresses and protection differ, and both come from environment variables. No address is
written in the code of a service, except Google's own public ones, such as `storage.googleapis.com`.

| | Local | Google Cloud |
| --- | --- | --- |
| Network | One Docker network on one computer | Google's public endpoints, and one private network (VPC) for Kafka and data-uploader |
| How a service finds another | By container name, such as `kafka` | By web address, or by a private DNS name for Kafka |
| Encryption | None | TLS on every connection between services; only the machine's own database is reached without it, inside the machine |
| Who may connect | Everybody on this computer | Each service shows its Google identity, each person a sign-in token |
| Reachable from outside | Nothing | web, claims-api and sign-in. Documents only with a signed address |

Three rules hold in both places:

- **Two services never call each other to pass on a claim; they use Kafka.** The one direct call is data-uploader → ai-pre-adjudication.
- **Workers call, nobody calls them.** claims-worker, adjudicator and data-uploader have no address. They open every connection themselves.
- **Files do not pass through the API.** The browser sends them straight to storage.

## 9.2 On your computer

![The browser reaches four containers through ports of this computer; containers reach each other by name](../gcp/diagrams/42-local-network.svg)

Docker Compose puts all containers into one network, `claims-platform_default`. The same container therefore has two addresses:

| You are | Use | Example |
| --- | --- | --- |
| A container | Container name and its own port | `kafka:19092`, `postgres:5432` |
| The browser, or a program on the computer | `127.0.0.1` and the published port | `127.0.0.1:9092`, `127.0.0.1:5432` |

Every published port is bound to `127.0.0.1`, so other computers in your network cannot reach it. All published ports and who signs in where:
[the address list](../../infra/local/README.md#addresses).

### Connections between containers

| From | To | Address | Setting |
| --- | --- | --- | --- |
| claims-api, claims-worker | `claims` database | `postgres:5432` | `DATABASE_URL` |
| adjudicator | `adjudication` database | `postgres:5432` | `DATABASE_URL` |
| data-uploader | Its own database | `data-uploader-postgres:5432` | `DATABASE_URL` |
| claims-worker, adjudicator, data-uploader | Kafka | `kafka:19092` | `KAFKA_BOOTSTRAP` |
| data-uploader | ai-pre-adjudication | `http://ai-pre-adjudication:8080` | `AI_PRE_ADJUDICATION_URL` |
| claims-api, data-uploader, ai-pre-adjudication | Storage stand-in | `http://storage-emulator:4443` | `STORAGE_EMULATOR_HOST` |
| claims-api | Sign-in stand-in | `auth-emulator:9099` | `FIREBASE_AUTH_EMULATOR_HOST` |
| data-uploader | BigQuery stand-in | `http://bigquery-emulator:9050` | `BIGQUERY_EMULATOR_URL` |

### Three things that surprise

- **Kafka has two listeners.** Kafka tells each client where to connect next. Containers are told `kafka:19092`, programs on the computer `127.0.0.1:9092`. With the
  wrong one the first contact works and everything after it fails.
- **claims-api knows two addresses of storage.** It asks storage itself at `storage-emulator:4443`, but gives the browser `127.0.0.1:4443`
  (`STORAGE_PUBLIC_URL`), because the browser does not know container names.
- **Use `127.0.0.1` and not `localhost` for Kafka and storage on Windows.** Windows tries IPv6 first and loses about 2 seconds for each connection.

## 9.3 On Google Cloud

![The browser reaches public addresses; Kafka and the machine of data-uploader are in the private network](../gcp/diagrams/43-cloud-network.svg)

### Where each part is

| Part | Address | Who gets in |
| --- | --- | --- |
| web | Public, `https://web-PROJECT_NUMBER.us-central1.run.app` | Everybody. It holds no data. |
| claims-api | Public, same form | Everybody can reach it, but it gives out claims and users only with a valid user token. Open to all: the health checks and the API description (`/docs`) |
| ai-pre-adjudication | Public, same form | Only the identity of data-uploader. Google answers everybody else with `403` before our code runs. |
| claims-worker, adjudicator | None | Nobody |
| data-uploader and its PostgreSQL | `10.20.0.10`, private | No container opens a port to the network. Operators through Google's tunnel (IAP). |
| Managed Kafka | Private addresses in the subnet `default`, port 9092 | Programs inside the VPC with a Google identity that has the Kafka role |
| Cloud SQL | Public, but no network is on its list | Only the Cloud SQL connector, after checking the identity; then user and password |
| Cloud Storage | `https://storage.googleapis.com` | Identities with a role on the bucket, or a signed address for one file |
| BigQuery, Gemini, Secret Manager | Google's public addresses | Identities with a role |

### Connections between services

| From | To | How | Proof of identity |
| --- | --- | --- | --- |
| Browser | web | HTTPS | None |
| Browser | Firebase Authentication | HTTPS | Email address and password; gives a token for an hour |
| Browser | claims-api | HTTPS | The user's token, checked by the API |
| Browser | Cloud Storage | HTTPS | Signed address for one file: 10 minutes for sending, 5 for opening |
| claims-api, claims-worker | Cloud SQL `claims-pg` | Cloud SQL connector, a socket under `/cloudsql` | Service identity, then the password from Secret Manager |
| adjudicator | Cloud SQL `adjudication-pg` | The same | The same |
| claims-api | Cloud Storage, Firebase Authentication | HTTPS | Service identity |
| claims-worker, adjudicator | Kafka | From Cloud Run into the VPC (Direct VPC egress), TLS | Google token (`KAFKA_AUTH=google`) |
| data-uploader | Kafka | Inside the VPC, TLS | Google token |
| data-uploader | ai-pre-adjudication | HTTPS | ID token made for this one address |
| data-uploader | Cloud Storage, BigQuery | HTTPS | Service identity |
| data-uploader | Its PostgreSQL | Docker network `claims` inside the machine, `postgres:5432` | Password made on the machine |
| ai-pre-adjudication | Cloud Storage (copies only), Gemini | HTTPS | Service identity. Gemini only with `AI_PROVIDER=gemini`. |

No connection uses a key file. Which role each identity has: [LLD 4.10](../gcp/03-low-level-design.md#410-identities).

### The private network

Everything private is in the project's VPC network `default`:

| Subnet | Range | Used by | Private Google Access |
| --- | --- | --- | --- |
| `default` (us-central1) | `10.128.0.0/20` | Kafka's addresses; claims-worker and adjudicator enter here | Off, not needed |
| `data-uploader` | `10.20.0.0/28` | Only the virtual machine | **On** |

- **Workers use the VPC only for private addresses** (`private-ranges-only`). Kafka goes through the VPC, everything else directly to Google.
- **The machine has no way to the internet:** no public address and no NAT. Private Google Access lets it reach Google's own services, and also Cloud Run
  addresses. That is why it fetches the PostgreSQL image from Google's copy, `mirror.gcr.io`.
- **Kafka's name works only inside the VPC.** Google keeps it in a private DNS zone, so your own computer cannot use it.
- **web, claims-api and ai-pre-adjudication are not in the VPC.** They never talk to Kafka.

### Firewall

We have no firewall rules of our own. The network has the four that Google creates with it: ping, SSH (22) and remote desktop (3389) from everywhere, and all traffic
between addresses in `10.128.0.0/9`. Today the two open ports lead nowhere, because our only machine has no public address. **Never give a machine in this network a public
address before these rules are narrowed.** SSH needs only Google's tunnel, `35.235.240.0/20`; remote desktop is not used at all.

## 9.4 The way of one claim

| Step | Connection | Local | Google Cloud |
| --- | --- | --- | --- |
| 1 | Browser → claims-api: create the claim | `127.0.0.1:8080` | HTTPS, user token |
| 2 | Browser → storage: send the files | `127.0.0.1:4443` | HTTPS, signed address |
| 3 | Browser → claims-api: submit; claim and event are saved together | `127.0.0.1:8080`, `postgres:5432` | HTTPS, Cloud SQL connector |
| 4 | claims-worker → Kafka: `claim.submitted.v1` | `kafka:19092` | Through the VPC, TLS |
| 5 | data-uploader ← Kafka, then copies the files | `kafka:19092`, `storage-emulator:4443` | VPC, then HTTPS to storage |
| 6 | data-uploader → ai-pre-adjudication: read the copies | `ai-pre-adjudication:8080` | HTTPS, ID token |
| 7 | data-uploader → Kafka: `claim.pre-adjudicated.v1`; rows → BigQuery | `kafka:19092`, `bigquery-emulator:9050` | VPC; HTTPS |
| 8 | adjudicator ← Kafka, decides, → Kafka: `claim.adjudicated.v1` | `kafka:19092`, `postgres:5432` | VPC, Cloud SQL connector |
| 9 | claims-worker ← Kafka: saves the outcome | `kafka:19092`, `postgres:5432` | VPC, Cloud SQL connector |
| 10 | Browser → claims-api: shows the outcome | `127.0.0.1:8080` | HTTPS, user token |

## 9.5 The CI/CD pipeline

![GitHub signs in without a key, stores the image and changes the version in Cloud Run](../gcp/diagrams/44-pipeline-network.svg)

GitHub Actions checks every change and deploys it. Its machines are on the internet, outside our VPC, so they can only talk to Google's public addresses. The steps and
their rules: [deployment guide 5.5](../gcp/04-deployment-guide.md#55-cicd-with-github-actions-checks-feature-002-deployment--feature-031).

| From | To | How | Proof of identity |
| --- | --- | --- | --- |
| Your computer | GitHub | HTTPS, `git push` | Your GitHub account |
| `check.yml` | Public package stores | HTTPS | None. The checks never sign in to Google Cloud. |
| `deploy.yml` | Public package stores, to build the image | HTTPS | None. The build is finished before the sign-in, so outside code never sees it. |
| `deploy.yml` | Workload Identity Federation | HTTPS | A token signed by GitHub. Google accepts only our repository, on `main`, after a push or the *release* button. |
| `deploy.yml` | Artifact Registry | HTTPS, `docker push` | Short-lived access as `sa-deployer` |
| `deploy.yml` | Cloud Run | HTTPS, `gcloud run` | The same |
| Cloud Run | Artifact Registry | Inside Google | Google itself fetches the image |
| data-uploader-vm | Artifact Registry | HTTPS through Private Google Access | Identity of the machine; only when it starts |
| Your computer, `terraform` | Google Cloud | HTTPS | Your own Google sign-in |

- **The pipeline never opens a connection to our services.** Whether a new version works, Cloud Run finds out: it checks each start, and a worker counts as started when it is
  connected to Kafka and its database. The pipeline only asks Cloud Run for the result.
- **GitHub does not reach the databases.** Tables are updated by a Cloud Run job, which has the identity and the database connection of its service.
- **data-uploader is different.** GitHub only stores its image. The machine gets it when you run `terraform apply` the next time.
- **Terraform is not in the pipeline.** GitHub only checks its code. It has no right to create or delete a service, so up and down happen on your computer.
- **Locally there is no pipeline.** `python scripts/check.py` runs the same checks, and `docker compose build` builds the same images.

## 9.6 What the browser may do

Two settings must match the addresses, or the browser itself refuses the connection:

| Setting | Where | Says |
| --- | --- | --- |
| Content Security Policy | web, `nginx.conf.template` | The website may talk only to the API, storage and sign-in: `API_URL`, `STORAGE_URL`, `FIREBASE_EMULATOR_URL` |
| CORS | claims-api: `ALLOWED_ORIGINS`; documents bucket: its CORS rule | Only our website may call them from a browser. The local storage stand-in allows every website. |

## 9.7 If a connection fails

| What you see | Look at |
| --- | --- |
| Local: `connection refused` between containers | Did you write `localhost`? Inside a container that is the container itself. Use the container name. |
| Local: a program on the computer reaches Kafka, then hangs | It uses `kafka:19092`. Use `127.0.0.1:9092`. |
| The browser reports CORS or Content Security Policy | [9.6](#96-what-the-browser-may-do): the address must be written exactly the same, `localhost` and `127.0.0.1` are different |
| Google Cloud: a worker does not reach Kafka | In this order: VPC setting, `KAFKA_BOOTSTRAP`, `KAFKA_AUTH=google`, the role of its identity |
| Google Cloud: data-uploader gets `401` or `403` from ai-pre-adjudication | The right to call it, and `AI_PRE_ADJUDICATION_AUTH=google` |
| Google Cloud: the machine cannot fetch an image | Private Google Access of its subnet, or the right on the image store |
| GitHub: the sign-in to Google fails | It did not run on `main`, or a pull request started it: both are refused on purpose. Otherwise the secrets `GCP_PROJECT_ID` and `GCP_PROJECT_NUMBER`. |
| GitHub: an image is stored but nothing changes | The platform is down, or it is data-uploader: the next up uses the image |
| Google Cloud: no connection to the database | Name of the instance under `/cloudsql`, and the role `cloudsql.client` |

These commands only read:

```powershell
docker compose ps                                                  # local: what runs, and on which port
docker network inspect claims-platform_default                     # local: who is in the network
gcloud compute networks subnets list --filter="region:us-central1"
gcloud compute firewall-rules list
gcloud compute instances list                                      # EXTERNAL_IP must be empty
gcloud run services list --region=us-central1
```

Where the settings are made: [compose.yaml](../../compose.yaml) for local; `machine.tf`, `kafka.tf`, `workers.tf`, `services.tf` and `database.tf` in
[infra/terraform/demo](../../infra/terraform/README.md) for Google Cloud.
