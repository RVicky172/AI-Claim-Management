# web

**Owner:** Web team · **Status:** skeleton only; built in features 014, 022, 023, 044

React app for submitting and following claims, and for adjudicators and admins.

|            |                                                                                                  |
| ---------- | ------------------------------------------------------------------------------------------------ |
| Consumes   | [claims-api.v1.yaml](../../shared/contracts/openapi/claims-api.v1.yaml), Firebase Authentication |
| Claim form | Type, provider, service date, amount, optional description, 1 to 3 files                         |
| Does not   | Send files through the API, or decide what a user may see (the API does)                         |

The TypeScript client is generated from the contract, so a contract change shows up as a type error.

## Rules

- React and TypeScript, built by Vite, served by nginx. Work only in this folder.
- Put each feature in `src/features/<name>/`. Keep the form to the fields in `docs/02-requirements.md` FR-2 and FR-3.
- Permissions are enforced by the API. Hiding a button is not security.
- Everything in this app is public. Never put a secret in it.
- Check: `python scripts/check.py web` from the root. Local development: `npm run dev`.
