# Testing Strategy

> Unit, contract, integration and end-to-end layers exist. `shared/eventkit/tests/integration` is the example to copy for
> tests that stop Kafka or PostgreSQL.

## Test Layers

| Layer | Tool | Location | What it covers | Command |
| --- | --- | --- | --- | --- |
| Unit | pytest, Vitest | `<service>/tests` | Rules, states, actions with fakes | `python scripts/check.py <service>` |
| Contract | pytest, `jsonschema` | `<service>/tests/test_openapi.py` and similar | The service's models match `shared/contracts/` and its examples | The same |
| Integration | pytest, Testcontainers | `<service>/tests/integration` | Real PostgreSQL, Kafka and storage emulator for one service | `python scripts/check.py <service> --integration` |
| End to end | pytest, Playwright | `tests/e2e` | Sample claims through the running system | `python scripts/check.py --e2e` |
| AI evaluation | pytest | `services/ai-pre-adjudication/evals` | Real Gemini on sample claims. Costs money; run by hand before a model or prompt change. | Defined in feature 020 |
| Load | k6 | `tests/load` | NFR-1 to NFR-5 | Defined in feature 041 |

## Small now, slow at the end

While building a feature, write and run only small tests; together they finish **within 10 seconds**
(`python scripts/check.py`). Everything slower is planned for **feature 045** in the roadmap: integration and end-to-end
tests, outages, speed, and faults made on purpose. The slow tests that exist stay, but are not run for each feature.

## Rules

1. **Test-first for pure logic.** Write the failing test, then the code.
2. **Time and randomness are inputs.** Logic takes time/seeds as parameters so tests are deterministic.
3. **No flaky waits.** Wait on real signals (events, DOM attributes, readiness endpoints), not fixed sleeps. A
   flaky test is a bug: find the race, don't add retries.
4. **Prove important tests can fail** by briefly breaking the code they cover. Done in feature 045.
5. **Every consumer has a test that delivers the same event twice** and one that crashes before the offset commit.
6. **Every rule in `docs/systems/adjudication/README.md` 4.6 has a test on each side of its limit** (180 and 181 days; 0.79 and 0.80;
   $1,000.00 and $1,000.01).
7. **Automated tests never call real Gemini or Google Cloud.** They use the fake provider and emulators.
8. **Regenerate the sample documents before end-to-end tests.** Their dates go stale (`tests/samples/README.md`).
9. **Documentation is checked in the fast gate** (`tests/repo/test_docs.py`): every relative Markdown link and heading
   anchor resolves, every port in `compose.yaml` is in the local address list, and each service README's Google
   Cloud identity exists in GCP LLD 4.10.
