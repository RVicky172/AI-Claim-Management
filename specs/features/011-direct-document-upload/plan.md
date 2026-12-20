# 011 — Direct Document Upload · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 Contract first.** `claims-api.v1.yaml` declares 503 for `createClaim`, `getClaim` and `renewUploadUrls`, and says that a
repeated creation returns addresses only for missing files. Additions only. Own commit.

**§2 One new module, `storage.py`.** It does two things: sign an upload address, and list which documents of a claim have
arrived. Nothing else in the service knows about Cloud Storage.

**§3 Signing.** The official library builds a V4 address that fixes object, method, type, exact size
(`x-goog-content-length-range: n,n`) and `x-goog-if-generation-match: 0`. Only the key differs:

| Where | Who signs |
| --- | --- |
| Google Cloud | Google's IAM API, as the identity of the service. No key exists. One network call per address, up to 3 at once. |
| Local and tests | A key made at start, in memory |

`expires_at` is read back from the signed address, so the two cannot differ.

**§4 What has arrived.** One list request for `claims/{claim_id}/` answers it for all documents. Cloud Storage is asked each
time; the database keeps no "uploaded" flag that could be wrong. A new claim has no files, so creating it skips this.

**§5 Order of work.** Database first, connection given back, then storage:

1. Create: save and commit the draft → if it existed already, list the files → sign what is missing.
2. Renew: read the own claim (404), check that it is a draft (409) → list → sign what is missing.

If storage or signing fails, the draft is already safe, and repeating the request with the same key finishes the job. If the
claim is submitted in between, a late address does no harm: 012 pins the exact version of each file, and existing files
cannot be replaced.

**§6 Own threads for storage.** The library blocks, so it runs in threads. Tried on 2026-12-20 with storage hanging, 10
requests waiting and the 5 shared threads Python has on one CPU: checking a sign-in token, which uses the same threads,
waited **5.8 seconds**. With 4 threads of its own for storage: 1 ms. Each call may take 3 seconds and each request 4 seconds
in total, waiting for a thread included, then it answers 503.

**§7 Local addresses.** Inside Docker the API reaches the stand-in as `storage:4443`, but the browser needs
`localhost:4443`. So there are two local settings, and the service refuses to start with either of them on Cloud Run, as it
already does for the sign-in emulator.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `shared/contracts/openapi/claims-api.v1.yaml` | modify | §1 |
| `services/claims-api/claims_api/storage.py` | new | Sign, list, time limits, own threads |
| `…/claims.py` | modify | `create_claim` also says whether the claim is new; find the missing uploads |
| `…/routes.py` | modify | Fill `uploads`; add `renewUploadUrls` |
| `…/settings.py`, `…/main.py` | modify | Bucket and local storage settings; start and stop of the threads |
| `…/errors.py` | modify | `storage_unavailable()` |
| `services/claims-api/pyproject.toml`, `uv.lock` | modify | Name `google-cloud-storage` and `google-auth` as direct requirements |
| `services/claims-api/tests/` | new, modify | Tests below |
| `compose.yaml` | modify | Three settings; claims-api already waits for `setup`, which makes the bucket |
| `tests/e2e/test_claims.py` | modify | Upload the samples |
| `services/claims-api/README.md`, `docs/04-lld.md` | modify | Settings, error codes |

No table changes, so no migration.

## Data Structures & Interfaces

```python
@dataclass(frozen=True)
class Upload:  # as in the contract
    document_id: UUID
    method: Literal["PUT"]
    url: str
    headers: dict[str, str]
    expires_at: datetime


class DocumentStorage:
    async def arrived(self, claim_id: UUID) -> set[UUID]: ...
    async def sign_uploads(self, claim_id: UUID, documents: list[Document]) -> list[Upload]: ...


# both raise Problem(503, "STORAGE_UNAVAILABLE"), without the address in error or log
```

| New error code | Status |
| --- | --- |
| `CLAIM_NOT_DRAFT` | 409 |
| `STORAGE_UNAVAILABLE` | 503 |

| Setting | Where |
| --- | --- |
| `DOCUMENTS_BUCKET` | Everywhere |
| `STORAGE_EMULATOR_HOST` = `http://storage:4443` | Local only: how the API reaches the stand-in |
| `STORAGE_PUBLIC_URL` = `http://localhost:4443` | Local only: how the browser reaches it |

## Techniques

- **Libraries:** nothing new to download. `google-cloud-storage` is approved in `tech-stack.md` and already in the image through
  `firebase-admin`.
- **Speed in the trial:** signing 0.4 ms per address, listing 1.4 ms. In the cloud each takes a network call; measured in 032.
- **Time limits:** the library's own retries are off for listing. Its IAM signing has no time limit we can set, so we use
  `google.auth.iam.Signer` with one.
- **The signature check in tests** rebuilds the signed text from Google's V4 rules and checks it with the public key, so it does
  not trust the library that made it.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1, AC-7, AC-8, AC-9, AC-10 | `tests/integration/test_uploads.py`, with the storage stand-in in a container | integration |
| AC-2, AC-3, AC-4 | `tests/test_storage.py`: valid, then each of the five parts changed | unit |
| AC-5, AC-6 | `tests/e2e/test_claims.py`: every sample file; preflight from the website | e2e |
| AC-11 | `test_uploads.py`: signer fails once; same key again; one claim | integration |
| AC-12, AC-13 | `test_uploads.py`: stand-in paused and resumed, 5 shared threads as on one CPU | integration |
| AC-14 | `test_uploads.py`: whole log and all error answers searched, also after failures | integration |
| AC-15 | `tests/test_storage.py`: cloud settings choose IAM signing; local ones refuse `K_SERVICE` | unit |
| AC-16 | Each integration answer is compared with the contract | integration |
| Speed, image size | Measured and noted in `tasks.md` | manual |

## Risks & Mitigations

- **IAM signing is not tried for real** before Google Cloud exists. The unit test uses a made-up IAM answer; 032 proves it.
- **The local stand-in accepts everything**, so a wrong signature would go unnoticed. The unit test of AC-3 covers this.
- **Error texts of the library contain addresses.** Only the kind of error is logged; AC-14 tests it.
- **A timed-out thread keeps running** for up to 3 seconds. There are only 4, so the damage is limited to storage requests.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-20 |
| II. Test-gated delivery | ✅ | Every criterion has a test |
| III. Small dependencies | ✅ | Nothing new in the image |
| IV. Memory maintained | ✅ | D-019, thread finding in learnings |
| V. Independent services | ✅ | Contract first, own commit; only claims-api changes |
| VI. Events never lost | — | First event in 012 |
| VII. AI reports, rules decide | — | Not touched |
| VIII. Local first | ✅ | No Google account needed |
| IX. Secure and fictional | ✅ | No key file; addresses never logged |
| X. Asynchronous Python | ✅ | Own threads, §6 |
