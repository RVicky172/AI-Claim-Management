# 1. Google Cloud account and CLI setup

For a Windows machine. Use a **PowerShell** terminal (the prompt starts with `PS`): most commands here fail in Git Bash. At the end you have an account, a project with a budget alert, a working
`gcloud`, and one container deployed and deleted. Allow about an hour.

> **When to start:** the trial clock runs for 90 days from sign-up and cannot be paused. If you have not signed up
> yet, do it only when you want to run the platform on Google Cloud. Developing and testing need only Docker.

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

**Required:** the project must belong to our Google Cloud **organization**, used only for testing. Do not continue with a
project outside it. The organization sits above its projects, and its policies apply to all of them. Sign in and find its ID:

```powershell
gcloud auth login
gcloud organizations list      # the number in the ID column
```

Project IDs are unique worldwide and cannot be changed, so add your own suffix. Never commit the real organization,
project or billing ID: this repository is public.

```powershell
$ORG_ID     = "YOUR-ORGANIZATION-ID"
$PROJECT_ID = "claims-demo-CHANGE-ME"
$REGION     = "us-central1"

gcloud projects create $PROJECT_ID --name="Claims Demo" --organization=$ORG_ID
gcloud config set project $PROJECT_ID
gcloud config set run/region $REGION

gcloud billing accounts list
gcloud billing projects link $PROJECT_ID --billing-account=YOUR-BILLING-ACCOUNT-ID
```

Check the result. Continue only if all three are right:

```powershell
gcloud config get-value project                                              # your project ID
gcloud projects describe $PROJECT_ID --format="value(parent.type,parent.id)"  # organization and its ID
gcloud billing projects describe $PROJECT_ID --format="value(billingEnabled)" # True
```

If the second command prints nothing, the project is outside the organization and must be moved. Its ID stays the same, but
treat the move as one-way. You need Project Mover and Project Creator on the organization, and Owner on the project.

```powershell
gcloud components install beta
gcloud beta projects move $PROJECT_ID --organization=$ORG_ID
```

### Organization policies: check them, create none

**You do not need to create or change any policy.** A policy is a rule set on the organization that every project in it
follows automatically. Ours already has the ones we want. Only check them, once, before Terraform:

**Step 1. Show the policies that apply to the project.** This only reads.

```powershell
foreach ($policy in "iam.disableServiceAccountKeyCreation", "storage.uniformBucketLevelAccess",
    "iam.allowedPolicyMemberDomains", "sql.restrictPublicIp", "compute.skipDefaultNetworkCreation") {
  "== $policy"
  gcloud resource-manager org-policies describe $policy --project=$PROJECT_ID --effective
}
```

**Step 2. Compare.** `enforced: true` means on. `booleanPolicy: {}` or `allValues: ALLOW` means off.

| Policy | Must be | Why |
| --- | --- | --- |
| `iam.disableServiceAccountKeyCreation` | On | Nobody can create a key file that could leak. We use none. |
| `storage.uniformBucketLevelAccess` | On | Access is set per bucket, not per file. Our buckets are built this way. |
| `iam.allowedPolicyMemberDomains` | Off | On, it would block public access to the website and claims-api. |
| `sql.restrictPublicIp` | Off | On, it would block our databases. They have a public address, but no network is allowed to use it. |
| `compute.skipDefaultNetworkCreation` | Off | On, a new project would have no `default` network, which Kafka needs. |

**Step 3. Decide.** All five as in the table: continue. This was the case on 2026-12-22. If one differs, stop and find out
who changed it and why, before changing anything: a policy on the organization affects all its projects.

The organization has a few more policies, which Google sets by default. They do not affect this project.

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

One line, so that it works in PowerShell and in Git Bash:

```powershell
gcloud services enable run.googleapis.com artifactregistry.googleapis.com sqladmin.googleapis.com storage.googleapis.com secretmanager.googleapis.com managedkafka.googleapis.com aiplatform.googleapis.com bigquery.googleapis.com identitytoolkit.googleapis.com compute.googleapis.com iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com logging.googleapis.com monitoring.googleapis.com cloudtrace.googleapis.com cloudresourcemanager.googleapis.com serviceusage.googleapis.com
```

Enabling an API is free. It takes a minute or two to apply.

| API | Used for |
| --- | --- |
| run, artifactregistry | Run containers, store images |
| sqladmin, storage, secretmanager | PostgreSQL, documents, passwords |
| managedkafka, compute | Kafka, its network and the virtual machine of data-uploader |
| bigquery | Results of the AI |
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
| The project is missing in the console | The project picker shows one organization at a time. Choose yours or the **All** tab, and check that the console uses the same account as `gcloud`. |
| `Key creation is not allowed on this service account` | A policy of the organization, on purpose. Use your own sign-in from 1.4, not a key file. |
| `Billing account not found` or `billing disabled` | Project not linked. Repeat the link command in 1.4. |
| `Reauthentication required` | `gcloud auth login` again. For local programs, `gcloud auth application-default login`. |
| `The project to be billed is not set` | Run the `set-quota-project` command in 1.4. |
| `RESOURCE_EXHAUSTED` | A quota. Trial accounts cannot raise it; use less or upgrade the account. |

## Sources

- [Free Google Cloud features and trial offer](https://docs.cloud.google.com/free/docs/free-cloud-features)
- [Install the Google Cloud CLI](https://docs.cloud.google.com/sdk/docs/install-sdk)
- [Managed Service for Apache Kafka pricing](https://cloud.google.com/managed-service-for-apache-kafka/pricing)
