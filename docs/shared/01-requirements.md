# 2. Requirements

## 2.1 Purpose

A person pays for treatment, then submits a claim with their receipts. The system stores the claim, has an AI pre-adjudication service
read the documents, applies clear rules, and returns **approved**, **rejected** or **needs review**.

This is a learning project built the way a real one would be. **All data is fictional.** It must not receive real
medical documents; that would need the work listed in 2.6 first.

**Adjudication** means deciding whether a claim is paid. The service that does it is the **adjudicator**.

## 2.2 Users

| User | Can |
| --- | --- |
| Claimant | Create claims, upload documents, see only their own claims |
| Adjudicator | See submitted claims of their groups, check what the AI found, confirm or change the outcome, give feedback on the AI |
| Admin | See all claims and users, give out roles, replay failed events. Cannot decide claims. |
| Operator | Deploy, observe and turn off the system |

Roles, groups and permissions: [users and access](03-users-and-access.md).

## 2.3 Functional requirements

Feature numbers are in the [roadmap](../../specs/roadmap.md). "Built locally" means it works and is tested in
Docker; nothing runs on Google Cloud yet.

| ID | Requirement | Phase | Feature | Status |
| --- | --- | --- | --- | --- |
| FR-1 | Sign in with email and password. Every API call except health checks needs a valid token. | 1 | 010, 014 | Built locally |
| FR-2 | Submit a claim with four required fields (type, provider, service date, amount) and an optional description. | 1 | 010, 014 | Built locally |
| FR-3 | Attach **1 to 3** documents: PDF, JPEG or PNG, at most 5 MiB each and 10 MiB in total. | 1 | 011, 014 | Built locally |
| FR-4 | Files go from the browser straight to Cloud Storage. File bytes never pass through the claims API. | 1 | 011 | Built locally; Cloud Storage checks proven in 032 |
| FR-5 | On submit, the system checks that every file arrived and matches its declared type and size. | 1 | 012 | Built locally |
| FR-6 | Submitting publishes exactly one logical `claim.submitted.v1` event, even if the user clicks twice. | 1 | 012 | Built locally |
| FR-7 | The adjudicator joins the submitted claim with the facts AI pre-adjudication reports, applies rules and records the outcome. | 2 | 021, 024 | Built locally |
| FR-8 | AI pre-adjudication returns structured facts from the documents. It never decides. | 2 | 020 | Built with the fake reader; real Gemini in 032 |
| FR-9 | The outcome returns as `claim.adjudicated.v1` and updates the claim the user sees. | 2 | 022 | Built locally |
| FR-10 | If the AI is unavailable, unsure, or finds something suspicious, the outcome is **needs review**. | 2 | 020, 021 | Built locally |
| FR-11 | The user sees status, history, and a plain reason for the outcome. | 2 | 013, 014, 022 | Built locally |
| FR-12 | An adjudicator sees the AI result next to the claim and its documents, and confirms or changes the outcome with a reason. Never for their own claim. | 2 | 023 | Built locally |
| FR-13 | The adjudicator's feedback on the AI (correct, partly, wrong, and the right values) is stored beside the original AI result, which is never changed. | 2 | 023 | Built locally |
| FR-14 | Every change to a claim records who made it, when, and what it was before. | 1 | 010 to 023 | Built locally |
| FR-15 | An admin can list and create users, and change their role and groups. | 2.5 | 044 | Built locally |
| FR-16 | Events that fail are kept, can be searched, and can be replayed. | 0 | 001; page in 044 | Built locally: admin page and command line |
| FR-17 | Another consumer group can be added without changing any existing service. | 4 | 042 | Designed; proven in 042 |
| FR-18 | AI pre-adjudication runs apart from the main platform, started by the submitted claim, with its own copy of the documents. | 2.5 | 024 | Built locally; on Google Cloud in 034 |
| FR-19 | Every AI result and every step of the agent is stored in BigQuery for later use. | 2.5 | 024 | Built with a local stand-in; BigQuery in 034 |

## 2.4 Quality requirements

Targets are for the demo environment and are verified in feature 041.

| ID | Requirement | Proven in |
| --- | --- | --- |
| NFR-1 Speed | API p95 under 500 ms at 20 requests per second, excluding cold starts | 041 |
| NFR-2 Outcome time | 95% of claims decided within 60 seconds when the consumers are running | 041 |
| NFR-3 No lost claims | A submitted claim survives a crash of any service or of Kafka, and is decided after recovery | 041 (failure tests) |
| NFR-4 No double effects | Redelivered events never create a second outcome or change a final one | Fast tests; 041 |
| NFR-5 Load | 200 claims submitted in one minute are all decided, with no API errors. Waiting in Kafka is acceptable. | 041 |
| NFR-6 Isolation | Any backend service can be deployed, stopped or rolled back without redeploying another | 031 |
| NFR-7 Security | No public bucket, no service keys, one identity per service with only the roles it needs | 030, 032 |
| NFR-8 Traceability | One claim ID finds every related log line across all services | Locally by claim ID in logs; Cloud Logging in 032 |
| NFR-9 Cost | Under $10 a month when idle, and under $100 of credit for the whole project | 032; budget alerts |
| NFR-10 Local first | The whole flow runs in Docker with no Google account | Met: the whole flow runs in Docker |
| NFR-11 Async | Backend services are Python with `asyncio`; blocking library calls run in threads | Met: fast gate checks it |
| NFR-12 Failure isolation | One failing event or service does not stop the others. See [failure handling](04-failure-handling.md). | Fast tests; 041 |

## 2.5 Constraints and assumptions

- Google Cloud free trial: $300, 90 days, no quota increases.
- Kafka is required, so that consumer groups can be learned and extended.
- Currency is fixed to USD, stored as whole cents.
- Limits that are policy, not law: claims within 180 days of service, automatic approval up to $1,000.00. Both are
  configuration.

## 2.6 Out of scope

Paying the money, policy and member records, duplicate-claim detection, email notifications, mobile apps,
multiple regions, and compliance for real health data. Real data would need at least a legal basis, a data processing
review, customer-managed encryption, retention rules, malware scanning and audit logging.
