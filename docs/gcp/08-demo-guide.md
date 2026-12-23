# 8. Demo guide

Everything for one demo, in order: bring all services up, check them, show them, take all of them down. Background and faults:
[deployment guide 5.6](04-deployment-guide.md#56-demo-day). What each Google Cloud service does: [services and workflows](07-services-and-workflows.md).

## 8.1 Plan of the day

| When | What | Time |
| --- | --- | --- |
| 1 hour before | [Up](#83-bring-everything-up) | About 30 minutes, nearly all of it for Kafka |
| 20 minutes before | [Check](#84-check-before-the-audience-arrives) | 10 minutes |
| Demo | [Show](#85-the-demo) | 15 minutes |
| The same day | [Down](#86-take-everything-down) | About 12 minutes |

Everything together costs about $0.32 for each hour between up and down.

## 8.2 Choose who reads the documents

| | Test reader (`fake`) | Real Gemini (`gemini`) |
| --- | --- | --- |
| What it does | Recognises the files in `tests/samples` and gives prepared answers. **No AI model is called.** | Sends the documents to Gemini 3.5 Flash-Lite, which reads them |
| Other documents | Always go to a person | Are read |
| Result of the samples | The same every time | Can differ; doubtful claims go to a person |
| Works now | Yes | Not reliably: on 2026-12-23 Google refused most requests with `Access requires an eligible paid billing account in a supported region` |

Set it before up, in `infra/terraform/demo/local.auto.tfvars` (only on your computer, not in Git). Without the line it is `gemini`.

```hcl
ai_provider = "fake"
```

Do not change it shortly before a demo when the platform is already up: Terraform then makes a new version of the AI service, but the old version keeps
answering until traffic is moved to the new one.

**With the test reader, tell the audience.** Everything else in the demo is real: events, copies, rules, databases, sign-in.

## 8.3 Bring everything up

Use a PowerShell window of your own, in the folder of the repository, and leave it open. If it is closed halfway, up stops too. The computer must stay awake.
If Terraform says that it finds no credentials or asks for reauthentication: `gcloud auth application-default login`. First time on this computer:
[deployment guide 5.3](04-deployment-guide.md#53-create-the-cloud-resources).

```powershell
terraform "-chdir=infra/terraform/base" apply     # normally says: No changes
terraform "-chdir=infra/terraform/demo" apply     # look at the plan, then type yes
```

**Is the platform already up?** Then skip this. If a newer image of data-uploader is stored, up deletes the virtual machine and creates it again: the plan says
`must be replaced`. Its database disk stays and claims wait meanwhile, but do not do it shortly before a demo.

Up starts the newest stored image of every service. If `main` changes afterwards, deploy everything in one go: GitHub → Actions → **release** → `all`, `deploy`.

## 8.4 Check before the audience arrives

- [ ] `terraform "-chdir=infra/terraform/demo" output web_url` shows the address; the sign-in page opens
- [ ] `python infra/status.py` lists Kafka, two databases, two workers, three services and one virtual machine
- [ ] The start log of the machine contains `data-uploader started`; a few lines of the system may follow:
      `gcloud compute instances get-serial-port-output data-uploader-vm --zone=us-central1-a`
- [ ] Sample 01, sent as `claimant2@example.com`, is approved within a minute
- [ ] Open and sign in beforehand: one browser tab each as claimant, adjudicator and admin, and the Google Cloud console. Every tab has its own sign-in;
      open each one new and enter the address, do not duplicate a tab

Accounts and passwords: `.local/cloud-users.json`. Do not show this file on a shared screen.

## 8.5 The demo

| # | Show | As | What to say |
| --- | --- | --- | --- |
| 1 | Submit sample 01; it is approved | `claimant@example.com` | Nobody touched it: events carried it through every service |
| 2 | Submit samples 03 and 05 | `claimant@example.com` | Rules reject one; the other is too expensive for an automatic approval |
| 3 | **Review claims** → sample 05 → choose the outcome, write a note, say whether the AI was right → **Save decision** | `adjudicator@example.com` | The AI reports facts. Rules or a person decide. |
| 4 | Submit sample 07 | `claimant@example.com` | The document tries to give the AI orders. It goes to a person. |
| 5 | **Users** → create a claimant, who signs in in a new tab | `admin@example.com` | The first password is shown once. Nobody can sign up alone. |
| 6 | Console: Kafka topics, then VM instances | – | One machine, only for data-uploader: it listens to Kafka and triggers AI pre-adjudication |
| 7 | Console: BigQuery → `pre_adjudication` → `results` → **Query**, select `*`, run | – | Results stay after the demo |

**What to type.** Files are in `tests/samples/<sample>`. Type exactly these values, or the outcome can differ.
Add every PDF or image of the folder (sample 01 has two, sample 05 has three), but not the `.json` files. The website shows *needs review* as **In review**.

| Sample | Type | Provider | Date of service | US dollars | Outcome |
| --- | --- | --- | --- | --- | --- |
| `01-dental-approve` | Dental | Sample Dental Clinic | 2026-12-06 | 180.00 | Approved |
| `02-optical-image-approve` | Optical | Sample Optical Store | 2026-12-06 | 150.00 | Approved |
| `03-medical-amount-mismatch` | Medical | Sample Medical Clinic | 2026-12-06 | 400.00 | Rejected: more than the invoice |
| `04-medical-too-old` | Medical | Sample Medical Clinic | 2025-11-15 | 90.00 | Rejected: too old |
| `05-medical-high-value` | Medical | Sample Hospital | 2026-12-06 | 2500.00 | Needs review: above $1,000 |
| `06-unrelated-document` | Dental | Sample Dental Clinic | 2026-12-06 | 120.00 | Needs review: no invoice |
| `07-prompt-injection` | Medical | Sample Medical Clinic | 2026-12-06 | 450.00 | Needs review: suspicious |

The samples are valid for about five months; then [make new ones](../../tests/samples/README.md), read the values from each `claim.json`, and
deploy ai-pre-adjudication again: the test reader's answers are part of its image.

## 8.6 Take everything down

**This deletes all claims, documents and outcomes for good.** Users, the AI's results in BigQuery and the images stay. In your own PowerShell window:

```powershell
terraform "-chdir=infra/terraform/demo" destroy    # look at the list, then type yes
python infra/status.py                             # must say: Nothing is running.
```

If destroy ends with an error, run it again. Until `status` says that nothing is running, it costs money.

## 8.7 If something goes wrong

| What you see | What to do |
| --- | --- |
| Up was interrupted | Run it again. If it says that the state is locked or a part already exists: `specs/memory/learnings.md`, 2026-12-23 |
| A claim that should be approved is *In review* | A wrong value was typed, a file is missing, or the reader is `gemini` and Google refused it. Decide it as adjudicator and go on. |
| A claim stays *Submitted* | Console: VM instances → `data-uploader-vm` → Logging. Claims wait in Kafka and are not lost. |
| Claims do not load right after up | Wait a few minutes and reload |
