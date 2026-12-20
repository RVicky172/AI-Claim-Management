# web

Read `README.md` here first. Repository rules are in the root `CLAUDE.md`.

- React and TypeScript, built by Vite, served by nginx. Work only in this folder.
- Put each feature in `src/features/<name>/`. Keep the form to the fields in `docs/02-requirements.md` FR-2 and FR-3.
- Permissions are enforced by the API. Hiding a button is not security.
- Everything in this app is public. Never put a secret in it.
- Check: `python scripts/check.py web` from the root. Local development: `npm run dev`.
