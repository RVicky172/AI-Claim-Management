# Google Cloud as code

**Owner:** Platform team · **Status:** `base` applied on 2026-12-22; `demo` up and down tried the same day. The parts of feature 024 are written and *not applied yet*: apply `base` first, then `demo` (034)

| Folder | When | Cost |
| --- | --- | --- |
| [`base/`](base/) | Applied once and kept: APIs, identities, image store, sign-in, access for GitHub, BigQuery dataset | About nothing |
| [`demo/`](demo/) | **Up** before a demo, **down** after it: Kafka, databases, secrets, document buckets, services, migration jobs, workers, the virtual machine of data-uploader | About $0.32 per hour |

New to Terraform? Start with the [Terraform guide](../../docs/gcp/06-terraform-guide.md). Every resource and its settings: [LLD 4.18](../../docs/gcp/03-low-level-design.md#418-resources-and-their-life). Why it is
built this way: [HLD 3.11](../../docs/gcp/02-high-level-design.md#311-up-and-down-what-exists-when).

## Once: connect Terraform to your project

Do the [account setup](../../docs/gcp/01-account-and-cli-setup.md) first. Then, from the repository root in PowerShell:

```powershell
$PROJECT_ID = gcloud config get-value project
$PROJECT_ID    # stop if this is not the project for the demo: the organization can have others
gcloud projects describe $PROJECT_ID --format="value(parent.type)"    # must say: organization. If not, stop: setup guide 1.4

# The bucket for Terraform's state: its list of what it created. Old versions are kept.
gcloud storage buckets create gs://$PROJECT_ID-terraform-state --location=us-central1 `
  --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets update gs://$PROJECT_ID-terraform-state --versioning

# Local files with the project ID. Git ignores them.
Set-Content -Encoding ascii infra/terraform/local.tfbackend "bucket = `"$PROJECT_ID-terraform-state`""
foreach ($folder in "base", "demo") {
  Set-Content -Encoding ascii infra/terraform/$folder/local.auto.tfvars "project_id = `"$PROJECT_ID`""
  terraform "-chdir=infra/terraform/$folder" init "-backend-config=../local.tfbackend"
}

# The numbers of the GitHub repository that may deploy, and of its owner. Names are not accepted.
# With several remotes, choose first which one is meant: only that repository will be able to deploy.
gh repo set-default
$REPOSITORY_ID = gh api "repos/{owner}/{repo}" --jq .id
$OWNER_ID = gh api "repos/{owner}/{repo}" --jq .owner.id
Add-Content -Encoding ascii infra/terraform/base/local.auto.tfvars "github_repository_id = `"$REPOSITORY_ID`""
Add-Content -Encoding ascii infra/terraform/base/local.auto.tfvars "github_owner_id      = `"$OWNER_ID`""

terraform "-chdir=infra/terraform/base" apply

# What GitHub needs to sign in. Not passwords; as secrets, GitHub hides them in its public logs.
gh secret set GCP_PROJECT_ID --body $PROJECT_ID
gh secret set GCP_PROJECT_NUMBER --body (gcloud projects describe $PROJECT_ID --format="value(projectNumber)")
```

In PowerShell, keep the quotes around arguments that start with `-` and contain a dot, a slash or `=`.

## Every demo

```powershell
terraform "-chdir=infra/terraform/demo" apply      # up: 45 minutes ahead
terraform "-chdir=infra/terraform/demo" destroy    # down: the same day
python infra/status.py                             # must say: Nothing is running.
```

Both show every change first and wait for `yes`. **Down deletes all claims, documents and outcomes. They cannot be brought
back.** To try everything except Kafka and the workers for a few cents, add `"-var=kafka=false"` to `apply`.

Up uses the newest stored image of each service, the one with the tag `main`. Afterwards look at the logs of claims-worker and
adjudicator: Cloud Run reports a worker as created even if it never connects. The log must contain `connected`. The virtual machine is reported
as created before its script has run: `gcloud compute instances get-serial-port-output data-uploader-vm --zone=us-central1-a` must end with `data-uploader started`.

## When something goes wrong

| What you see | What to do |
| --- | --- |
| `apply` or `destroy` stopped with an error | Run the same command again. It continues where it stopped. |
| `Error acquiring the state lock` | Another run is still going: wait. If it was killed: `terraform "-chdir=infra/terraform/demo" force-unlock LOCK_ID`, with the ID from the message. |
| Right after up, the website sometimes cannot load claims; the browser reports CORS | Wait a few minutes and reload. If it stays, read the log of claims-api: a 401 that took 0 s came from Google, not from our service. |
| `status` shows something after `destroy` | Run `destroy` again. If Terraform says that nothing is left, delete the part in the console. |
| `An existing connection was forcibly closed` during `init` | The connection to Terraform's registry failed. Run it again. |
| `No stored image with the tag main for: …` | Nothing was created. A push to `main` that affects the service stores one. |
| `could not find default credentials` | `gcloud auth application-default login` |
| The state bucket was deleted while a demo was up | Terraform has forgotten everything. Delete the parts that `status` shows in the console, at once: Kafka first. |

## Check a change

```powershell
python scripts/check.py terraform    # format, validation and tests; no Google account needed
```

Protection from deletion and backups are **off** here on purpose. Do not copy that into a system with real data.
