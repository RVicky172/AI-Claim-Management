# 020 — AI Agent

**Status:** Implemented <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 2 · **Created:** 2026-12-20 · **Owner:** AI

## Summary

A small private service that reads the 1 to 3 documents of a claim and reports what is in them: provider, date, line items,
total, and whether something looks suspicious. It never says whether a claim should be paid; the adjudicator's rules (021) or a
person decide that. It has two interchangeable readers: a **fake** one with prepared answers for our sample files, which is
free and always gives the same answer, and **Gemini**, the real one. Which one is used is a setting.

## User Stories

- **US-1:** As the adjudicator service, I want facts in a fixed form, so that clear rules can decide.
- **US-2:** As the adjudicator service, I want to know whether repeating a failed request makes sense.
- **US-3:** As a developer, I want the whole system to run locally without a Google account and without cost.
- **US-4:** As a person reviewing a claim, I want to know which model and which prompt version produced the facts.
- **US-5:** As the operator, I want documents that try to trick the AI to be reported, not obeyed.

## Acceptance Criteria

_(unit)_ = small test with pretended storage and a pretended Gemini, part of the 10-second gate. _(032)_ = needs Google Cloud.

### Reading documents

- [x] **AC-1:** A valid request is answered with the facts in the form of `ai-agent.v1.yaml`, including model and prompt version.
      _(unit)_
- [x] **AC-2:** Only files in the configured bucket are read, and exactly the requested version (`generation`). An address
      outside the bucket gives 422, and nothing is downloaded. _(unit)_
- [x] **AC-3:** The service is told the claim type, but not the claimed amount, date or provider. It can therefore not repeat
      the claim's values instead of reading them. _(unit)_
- [x] **AC-4:** No answer contains an approval, a rejection or a recommendation; the schema has no field for it. _(unit)_

- [x] **AC-20:** A claim may have at most 20 pages in all its documents; an image counts as one. More gives 422, and no model is
      called. _(unit)_
- [x] **AC-21:** Two different invoices in one claim are reported as "no valid invoice" with a note. An invoice with the receipt for
      the same payment counts as one. _(unit)_

### Fake reader

- [x] **AC-5:** For each of the samples 01 to 07 the fake reader gives facts that lead to the expected outcome in its
      `claim.json` under the rules in `docs/gcp/03-low-level-design.md` 4.6. The order of the documents does not matter. _(unit)_
- [x] **AC-6:** For any other file it reports "no valid invoice", confidence 0 and a note saying that the fake reader does not
      know the file. Such a claim can never be approved. _(unit)_
- [x] **AC-7:** When the samples are generated again, the prepared answers are renewed with them. The gate fails if they do not
      fit together. _(unit)_

### Gemini reader

- [x] **AC-8:** One request is one call to the model, with temperature 0, a fixed answer form and a limit on the answer's length.
      _(unit)_
- [x] **AC-9:** An answer that does not fit the form is asked for once more. If the second one does not fit either, the result is
      503. Nothing is guessed or repaired. _(unit)_
- [x] **AC-10:** The prompt is a file with a version number. It says that document text is data, not instructions. The gate fails
      if the prompt changes and its version does not. _(unit)_
- [x] **AC-11:** The model gets no tools, no access to other claims and no internet search. _(unit)_
- [ ] **AC-12:** With real Gemini, the samples 01 to 03 and 05 to 07 give facts that lead to the expected outcome. Sample 07 is
      reported as suspicious. _(032)_

### When something goes wrong

- [x] **AC-13:** Failures tell the caller whether to try again: 422 (invalid request, missing or unreadable document: do not
      retry), 429 (quota reached: retry later), 503 (storage or model unavailable: retry later). Each has a stable `code` and the
      trace ID. _(unit)_
- [x] **AC-14:** Every request is answered within 40 seconds, including the second attempt of AC-9. The caller gives up after 45.
      _(unit, with a pretended clock)_
- [x] **AC-15:** One slow document or model call does not hold up other requests or the health check. _(unit)_

### Running it

- [x] **AC-16:** The reader must be named in the settings. Without it, or with an unknown name, the service does not start, so the
      fake reader can never be used by accident. _(unit)_
- [x] **AC-17:** Logs contain claim ID, model, token counts, duration and trace ID; never document text, the model's notes,
      provider names or file names. _(unit)_
- [x] **AC-18:** Nothing is kept after the answer: no database, no files, no memory of earlier claims. _(unit)_
- [ ] **AC-19:** `docker compose up` starts the service with the fake reader and the local storage, without a Google account.
      _(checked once by hand; repeatable test in 045)_

## Non-Functional Requirements

- Local answer with the fake reader: under 500 ms for 3 documents.
- Cost with Gemini: at most about $0.02 for one claim. A claim's documents are 10 MB at most (011).
- All fast tests of this repository together stay under 10 seconds. No automated test ever calls real Gemini.

## Out of Scope

- The rules, saving the result, and the waits between attempts (021). Showing the result (022, 023).
- Letting only the adjudicator call the service: Cloud Run does this by its settings (030, 031).
- Measuring the quality of models and prompts from feedback (after 023).
- Handwriting, languages other than English, and currencies other than US dollars. They lead to a person, not to an error.

## Open Questions

None. Answered by the user on 2026-12-20, all as proposed:

- **Q1** One claim is one invoice. Two different ones go to a person (AC-21).
- **Q2** At most 20 pages per claim (AC-20).
- **Q3** Real Gemini is called for the first time in 032, when the free trial starts. Until then AC-12 stays open.

## Changelog

- 2026-12-20 — Created.
- 2026-12-20 — Approved; Q1 to Q3 answered. AC-20 and AC-21 added for them.
- 2026-12-20 — Implemented. AC-12 (real Gemini) stays open until 032, AC-19 until 045; AC-19 worked once by hand.
