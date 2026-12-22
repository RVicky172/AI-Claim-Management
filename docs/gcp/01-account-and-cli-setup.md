# 1. Google Cloud account and CLI setup

For a Windows machine with PowerShell. At the end you have an account, a project with a budget alert, a working
`gcloud`, and one container deployed and deleted. Allow about an hour.

> **When to start:** the trial clock runs for 90 days from sign-up and cannot be paused. If you have not signed up
> yet, do it when roadmap Phase 3 begins. Phases 0 to 2 run entirely in Docker.

## 1.1 What the free account gives you

Checked against Google's documentation on 2026-12-20.

| Item | Detail |
| --- | --- |
| Credit | $300, valid for 90 days. It ends when either runs out. |
| Charges | You are not billed during the trial. Resources stop when it ends unless you upgrade. |
| After the trial | 30-day grace period to upgrade and recover resources. |
| Cannot do | Request quota increases, use Marketplace, add GPUs to VMs. |
| Credit does not cover | Partner AI models sold as a service, and the Gemini Developer API (AI Studio). We call Gemini through Google Cloud instead. |

**Kafka is the main cost.** The smallest Managed Kafka cluster costs about **$0.23 per hour, roughly $5.50 per
day**, whether or not it is used. Left on, it would use most of the credit in under two months. We create it for a
demo and delete it afterwards; see the [deployment guide](04-deployment-guide.md#56-demo-day).

## 1.2 Create the account

1. Open [cloud.google.com/free](https://cloud.google.com/free) and choose **Get started for free**.
2. Sign in with the Google account that will own the project. Turn on 2-Step Verification for it.
3. Enter your country and payment method. Google uses it to verify identity.
4. In the [console](https://console.cloud.google.com), open **Billing** and confirm that the credit is shown.

Do not click **Upgrade** or **Activate full account** unless you intend to allow real charges.

## 1.3 Install the CLI

```powershell
(New-Object Net.WebClient).DownloadFile("https://dl.google.com/dl/cloudsdk/channels/rapid/GoogleCloudSDKInstaller.exe", "$env:Temp\GoogleCloudSDKInstaller.exe")
& "$env:Temp\GoogleCloudSDKInstaller.exe"
```

Keep the default options. Then open a **new** terminal and check:

```powershell
gcloud version
```

If PowerShell refuses to run `gcloud.ps1`, use `gcloud.cmd` or run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 1.4 Sign in and create the project

Project IDs are unique worldwide and cannot be changed, so add your own suffix.

```powershell
$PROJECT_ID = "claims-demo-CHANGE-ME"
$REGION     = "us-central1"

gcloud auth login
gcloud projects create $PROJECT_ID --name="Claims Demo"
gcloud config set project $PROJECT_ID
gcloud config set run/region $REGION

gcloud billing accounts list
gcloud billing projects link $PROJECT_ID --billing-account=YOUR-BILLING-ACCOUNT-ID
```

We use `us-central1` because the Cloud Storage free allowance applies only to US regions and it is Google's
lowest price tier. Samples are fictional, so data location is not a constraint here.

There are two separate sign-ins. `gcloud auth login` is for commands you type. The next one gives programs on your
machine, such as AI pre-adjudication running locally, your identity:

```powershell
gcloud auth application-default login
gcloud auth application-default set-quota-project $PROJECT_ID
```

Do not create or download service account key files. Nothing in this project needs one.

## 1.5 Set a budget alert

In the console open **Billing → Budgets & alerts → Create budget**:

- Amount: **$100**, with alerts at 25%, 50%, 75% and 100%.
- Under credits, **clear** the options that subtract credits. Otherwise the trial credit hides your usage and the
  alert never fires.

A budget sends email. It does not stop anything.

## 1.6 Enable the APIs

```powershell
gcloud services enable `
  run.googleapis.com artifactregistry.googleapis.com sqladmin.googleapis.com `
  storage.googleapis.com secretmanager.googleapis.com managedkafka.googleapis.com `
  aiplatform.googleapis.com identitytoolkit.googleapis.com compute.googleapis.com `
  iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com `
  logging.googleapis.com monitoring.googleapis.com cloudtrace.googleapis.com `
  cloudresourcemanager.googleapis.com serviceusage.googleapis.com
```

Enabling an API is free. It takes a minute or two to apply.

| API | Used for |
| --- | --- |
| run, artifactregistry | Run containers, store images |
| sqladmin, storage, secretmanager | PostgreSQL, documents, passwords |
| managedkafka, compute | Kafka and its network |
| aiplatform | Gemini models |
| identitytoolkit | User sign-in |
| iam, iamcredentials, sts | Service identities, signed URLs, keyless GitHub deployment |
| logging, monitoring, cloudtrace | Seeing what happens |
| cloudresourcemanager, serviceusage | Terraform reads the project and gives rights |

## 1.7 Prove it works

Deploy Google's sample container, open the URL it prints, then delete it.

```powershell
gcloud run deploy hello --image=us-docker.pkg.dev/cloudrun/container/hello --region=$REGION --allow-unauthenticated
gcloud run services list
gcloud run services logs read hello --region=$REGION --limit=10
gcloud run services delete hello --region=$REGION
```

Then check that Gemini answers. This costs a fraction of a cent.

```powershell
$token = gcloud auth print-access-token
$body  = '{"contents":[{"role":"user","parts":[{"text":"Reply with the word ready"}]}]}'
Invoke-RestMethod -Method Post -ContentType "application/json" -Body $body `
  -Headers @{ Authorization = "Bearer $token" } `
  -Uri "https://aiplatform.googleapis.com/v1/projects/$PROJECT_ID/locations/global/publishers/google/models/gemini-3.5-flash-lite:generateContent" |
  ConvertTo-Json -Depth 8
```

## 1.8 Check that Kafka is allowed on your trial

Do this early. It is the one product the design depends on that a trial project might restrict. In the console open
**IAM & Admin → Quotas & System Limits**, filter by *Managed Service for Apache Kafka*, and confirm that the CPU limit
for `us-central1` is at least **3 vCPU**. If it is lower, use the fallback in
[deployment guide 5.7](04-deployment-guide.md#57-if-managed-kafka-is-not-available).

Read the [price page of sign-in](https://cloud.google.com/identity-platform/pricing) too, before Terraform switches it on.

**Next:** connect Terraform to the project, as described in [infra/terraform](../../infra/terraform/README.md).

## 1.9 Useful commands

| Goal | Command |
| --- | --- |
| Which account and project am I using? | `gcloud config list` |
| Switch project | `gcloud config set project PROJECT_ID` |
| What is running in Cloud Run? | `gcloud run services list` and `gcloud run worker-pools list` |
| Is Kafka still on? | `gcloud managed-kafka clusters list --location=us-central1` |
| Is the database on? | `gcloud sql instances list` |
| Recent errors | `gcloud logging read "severity>=ERROR" --limit=20 --freshness=1h` |
| Delete everything, permanently | `gcloud projects delete PROJECT_ID` |

## 1.10 Common problems

| Message | Cause and fix |
| --- | --- |
| `PERMISSION_DENIED ... API has not been used` | API not enabled or still applying. Repeat 1.6 and wait two minutes. |
| `Billing account not found` or `billing disabled` | Project not linked. Repeat the link command in 1.4. |
| `Reauthentication required` | `gcloud auth login` again. For local programs, `gcloud auth application-default login`. |
| `The project to be billed is not set` | Run the `set-quota-project` command in 1.4. |
| `RESOURCE_EXHAUSTED` | A quota. Trial accounts cannot raise it; use less or upgrade the account. |

## Sources

- [Free Google Cloud features and trial offer](https://docs.cloud.google.com/free/docs/free-cloud-features)
- [Install the Google Cloud CLI](https://docs.cloud.google.com/sdk/docs/install-sdk)
- [Managed Service for Apache Kafka pricing](https://cloud.google.com/managed-service-for-apache-kafka/pricing)
