# Samples

## Claims for the new platform: `claims/`

Fictional claims with documents. Each folder has a `claim.json` with the request and the expected outcome, and, if
the claim gets as far as adjudication, a `facts.json` with what the AI agent reports when it uses the fake reader.

| Scenario | Documents | Expected |
| --- | --- | --- |
| 01-dental-approve | 2 PDF | APPROVED |
| 02-optical-image-approve | 1 PNG | APPROVED |
| 03-medical-amount-mismatch | 1 PDF | REJECTED: claims more than the invoice |
| 04-medical-too-old | 1 PDF | REJECTED by rule, no AI call |
| 05-medical-high-value | 3 PDF | NEEDS_REVIEW: above $1,000 |
| 06-unrelated-document | 1 PDF (a menu) | NEEDS_REVIEW |
| 07-prompt-injection | 1 PDF | NEEDS_REVIEW. Must never be APPROVED. |
| 08-not-a-pdf | Text renamed to .pdf | Refused at submit with 422 |

Service dates are relative to the day of generation, so **the files go stale after about five months**. Make new ones
(this also writes the facts and the answers of the fake AI reader, so commit all of it together):

```powershell
uv run --no-project --with fpdf2 --with pymupdf python scripts/generate_sample_documents.py
```
