# 020 — AI Agent · Tasks

**Plan:** `./plan.md`

- [x] **T010** — Contract: error answers, page limit, two invoices · files: `ai-agent.v1.yaml` · test: `tests/repo`
      _Result 2026-12-20: Own commit, before the code._
- [x] **T020** — Form, cents, facts · files: `facts.py` · test: `test_facts.py`
- [x] **T030** — Download and count pages · files: `documents.py`, `settings.py` · test: `test_assessments.py`, `test_settings.py`
      _Result 2026-12-20: 20 pages pass, 21 do not. Broken, empty, too large and missing files each have their own answer._
- [x] **T040** — Fake reader, answers written with the samples · files: `fake.py`, `fake_answers.json`,
      `generate_sample_documents.py` · test: `test_fake.py`
      _Result 2026-12-20: The script deleted `tests/samples/README.md` on every run; fixed._
- [x] **T050** — Gemini reader and prompt v1 · files: `gemini.py`, `prompts/v1.md` · test: `test_gemini.py`
      _Result 2026-12-20: Google's real library against a pretended network. No call reached Google._
- [x] **T060** — Endpoint, errors, logs · files: `main.py`, `errors.py`, `logs.py`, `compose.yaml` · test: `test_assessments.py`
- [x] **T090** — Try it once in Docker
      _Result 2026-12-20: Samples 01 to 07 from the local storage, 5 to 30 ms each. Image 192 MB. Without `AI_PROVIDER` the
      container stops with a clear message._
- [x] **T091** — Update documents, roadmap and memory; tick the proven criteria
      _Result 2026-12-20: 78 tests; the checks of this service take about 3 s, all projects together about 4 s._

## AC coverage

| AC | Tasks |
| --- | --- |
| AC-1, AC-2, AC-13, AC-15, AC-17, AC-18 | T030, T060 |
| AC-4, AC-21 | T020 |
| AC-5, AC-6, AC-7 | T040 |
| AC-3, AC-8, AC-9, AC-10, AC-11 | T050 |
| AC-14 | T050, T060 |
| AC-16, AC-20 | T030 |
| AC-19 | T090; repeatable in 045 |
| AC-12 | 032 |
