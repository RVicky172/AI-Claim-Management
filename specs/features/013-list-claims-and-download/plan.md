# 013 — List Claims and Download Documents · Implementation Plan

**Spec:** `./spec.md` · **Status:** Approved <!-- Draft | Approved -->

## Approach

**§1 Contract first.** `listClaims` gets 422 and 503; `getDownloadUrl` gets 409 and 503, and says that a link opens in the
browser. Additions only. Own commit.

**§2 The list.** Pages are cut by place, not by number: "the next 20 after this claim", using creation time and then ID. New
claims at the top therefore move nothing on later pages, and the last page is as fast as the first. The existing index
`ix_claims_list` fits. Tried on 2026-12-20 with 1,000 claims of one user among 10,000: all 50 pages gave each claim once, also
with 3 claims created in the same moment, at about 2 ms per page.

One claim more than asked for is read; if it is there, another page follows.

**§3 Three queries per page**, however long it is: the claims, all their documents, all their history. Reading one claim uses
the same code with a page of one, so both always give the same answer.

**§4 The cursor** is the creation time and ID of the last claim, encoded as text. It is not secret and gives no access: the query
always asks for the caller's own claims as well. Anything that cannot be decoded is a 422.

**§5 Empty values.** Today a route leaves out every empty field, which would also drop `next_cursor: null`, and the contract
requires it. So leaving out empty fields moves from the routes into the claim itself. The existing answers stay the same, which
the contract check in the tests confirms.

**§6 Who may open a document.** One database query decides it:

> the document belongs to this claim, **and** the caller owns the claim, **or** the claim is submitted and its type is one the
> caller reviews.

`Caller.reviews` says which types those are: the groups of an adjudicator, all types for an admin, none for a claimant. No row
means 404 for every reason. If the owner's claim is still a draft: 409 `CLAIM_NOT_SUBMITTED`. 023 uses the same property for its list.

**§7 The link.** Signed like an upload address (feature 011, same threads and time limit), but for `GET`, 5 minutes, and the version
saved at submit. It asks Cloud Storage to show the file in the browser under its original name. Tried: changing version, method
or name makes the signature invalid. The database connection is given back before signing.

## Files

| File | Change | Purpose |
| --- | --- | --- |
| `shared/contracts/openapi/claims-api.v1.yaml` | modify | §1 |
| `services/claims-api/claims_api/database.py` | modify | Page of own claims; document the caller may open |
| `…/claims.py` | modify | `list_claims`, `open_document`, cursor |
| `…/auth.py` | modify | `Caller.reviews` |
| `…/storage.py` | modify | `sign_download` |
| `…/routes.py`, `…/errors.py` | modify | Two endpoints; one new problem |
| `services/claims-api/tests/` | new, modify | Tests below |
| `tests/e2e/test_submit.py` | modify | Open every document of a submitted claim |
| `services/claims-api/README.md`, `docs/gcp/03-low-level-design.md` | modify | Cursor and link |

No table changes and no new library.

## Data Structures & Interfaces

```python
class ClaimPage(BaseModel):
    items: list[Claim]
    next_cursor: str | None


class DownloadUrl(BaseModel):
    url: str
    expires_at: datetime


# claims.py
async def list_claims(engine, caller, limit: int, cursor: str | None) -> ClaimPage: ...
async def open_document(engine, storage, caller, claim_id: UUID, document_id: UUID) -> DownloadUrl: ...
```

| New error code | Status |
| --- | --- |
| `CLAIM_NOT_SUBMITTED` | 409 |

## Techniques

- **File names in links** are encoded twice, as a header value and as part of an address, so quotes, line breaks and letters
  such as `ü` can do no harm. The name is in the link, but never in a log or an object path.
- **Safety of showing files in the browser:** only files that passed the check at submit have a saved version, and they open under
  the address of Cloud Storage, where our website's sign-in does not exist.

## Test Approach

| AC | Test | Type |
| --- | --- | --- |
| AC-1 to AC-6 | `tests/integration/test_list.py`: pages of 45, same creation time, new claim in between, limits, damaged cursors, cursor of another user | integration |
| AC-7 | `test_list.py`: counts queries for 1 and for 50 claims | integration |
| AC-8 | `tests/e2e/test_submit.py`: every sample that can be submitted | e2e |
| AC-9 | `tests/test_storage.py`: valid, then each part changed | unit |
| AC-10, AC-11, AC-12, AC-16 | `tests/integration/test_download.py`: each role and group against draft and submitted claims | integration |
| AC-13 | `test_download.py`: signer fails, signer hangs with 10 waiting | integration |
| AC-14 | `test_download.py`: whole log searched | integration |
| AC-15 | Each integration answer is compared with the contract | integration |
| Speed | 10,000 claims in the test database, first and last page; link over HTTP. Noted in `tasks.md` | manual |

## Risks & Mitigations

- **Leaving out empty fields (§5)** touches answers that already work. The existing tests compare all of them with the contract.
- **A link can be passed on** to somebody else for 5 minutes. That is how such links work; the short time limits it.
- **Storage ignores expiry locally.** Proven by the signature here, by the real storage in 032.

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Spec before code | ✅ | Spec approved 2026-12-20 |
| II. Test-gated delivery | ✅ | Every criterion has a test |
| III. Small dependencies | ✅ | Nothing new |
| IV. Memory maintained | ✅ | D-021 |
| V. Independent services | ✅ | Contract first, own commit; only claims-api changes |
| VI. Events never lost | — | No events |
| VII. AI reports, rules decide | — | Not touched |
| VIII. Local first | ✅ | No Google account needed |
| IX. Secure and fictional | ✅ | Access decided in the query; links short and never logged |
| X. Asynchronous Python | ✅ | Signing in the storage threads |
