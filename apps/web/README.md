# web

**Owner:** Web team · **Status:** skeleton only; built in features 014, 022, 023, 044

React app for submitting and following claims, and for adjudicators and admins.

|            |                                                                                           |
| ---------- | ----------------------------------------------------------------------------------------- |
| Consumes   | [claims-api.v1.yaml](../../contracts/openapi/claims-api.v1.yaml), Firebase Authentication |
| Claim form | Type, provider, service date, amount, optional description, 1 to 3 files                  |
| Does not   | Send files through the API, or decide what a user may see (the API does)                  |

The TypeScript client is generated from the contract, so a contract change shows up as a type error.
