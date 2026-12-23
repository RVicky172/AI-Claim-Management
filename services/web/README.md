# web

**Owner:** Web team · **Status:** pages for claimants (014); outcomes (022), human review for adjudicators (023), users and failed events for admins (044)

React app for submitting and following claims, and for adjudicators and admins.

**System:** [Claims](../../docs/systems/claims/README.md)

|            |                                                                                                  |
| ---------- | ------------------------------------------------------------------------------------------------ |
| Consumes   | [claims-api.v1.yaml](../../shared/contracts/openapi/claims-api.v1.yaml), Firebase Authentication |
| Claim form | Type, provider, service date, amount, optional description, 1 to 3 files                         |
| Does not   | Send files through the API, or decide what a user may see (the API does)                         |

`src/api-types.ts` is generated from the contract. After a contract change run `npm run api-types`; the check fails until then.

Local run and test steps: [local development guide](../../docs/local/01-development-and-testing.md#94-working-on-the-web-app).
The target cloud service is described in the [GCP HLD](../../docs/gcp/02-high-level-design.md#32-services).

## Where things are

|                                           |                                                                                                        |
| ----------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| `src/components/ui/`                      | shadcn/ui components (button, input, select, card, badge, alert, table); `src/lib/utils.ts` has `cn()` |
| `src/App.tsx`, `router.tsx`, `parts.tsx`  | Frame, addresses, small shared parts                                                                   |
| `src/session.ts`, `api.ts`, `problems.ts` | Firebase, claims API, error codes in plain words                                                       |
| `src/features/claims/`                    | List, one claim, new claim; `check-claim.ts` holds the limits, `send-claim.ts` the steps               |
| `src/features/reviews/`                   | Staff list, review page, decision form; `compare.ts` sets the AI result beside the claim               |
| `src/features/admin/`                     | Users and failed events, for admins; `access.ts` describes access and changes of it in words           |
| `nginx.conf.template`                     | Web server, security headers and `/config.json`                                                        |

## Settings

Environment variables of the container, all public: `API_URL`, `STORAGE_URL`, `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID` and
`FIREBASE_EMULATOR_URL` (empty on Google Cloud, but it must be set).

## On Google Cloud

Runs there only between up and down ([demo guide](../../docs/gcp/08-demo-guide.md)). The canonical source is the [GCP LLD](../../docs/gcp/03-low-level-design.md) 4.9 (runtime), 4.10 (identity) and 4.16 (settings); change it there first.

|          |                                                                                                            |
| -------- | ---------------------------------------------------------------------------------------------------------- |
| Runs as  | Cloud Run service, public, nginx                                                                           |
| Size     | 1 CPU, 256 MiB; 0 to 2 instances; concurrency 200; timeout 10 s                                            |
| Identity | `sa-web`, no roles                                                                                         |
| Settings | `API_URL`, `STORAGE_URL`, `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID`; `FIREBASE_EMULATOR_URL` set but empty |
| Secrets  | None: everything in this app is public                                                                     |

## Rules

- React and TypeScript, built by Vite, served by nginx. Work only in this folder.
- Build pages from `src/components/ui/` and Tailwind classes; the theme colours are in `src/styles.css`. Add a shadcn
  component by copying its code there, using native controls where they exist. No inline `<style>` and no web fonts:
  the Content-Security-Policy forbids them (`src/csp.test.ts`).
- Put each feature in `src/features/<name>/`. Keep the form to the fields in `docs/shared/01-requirements.md` FR-2 and FR-3.
- Permissions are enforced by the API. Hiding a button is not security.
- Everything in this app is public. Never put a secret in it.
- Check: `python scripts/check.py web` from the root. Local development: start the system, run
  `docker compose stop web`, then `npm run dev`. Open http://localhost:5173 or http://127.0.0.1:5173; the local API allows both.
