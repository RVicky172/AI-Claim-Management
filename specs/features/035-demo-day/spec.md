# 035 — Demo Day

**Status:** In Progress <!-- Draft | Approved | In Progress | Implemented | Superseded -->
**Roadmap phase:** 4 · **Created:** 2026-12-23 · **Owner:** Platform

## Summary

A demo that anybody on the project can repeat from one document: bring all services up, check them, show them, take all of them down. The parts exist (030, 031,
032). This feature writes them down as one procedure, the [demo guide](../../../docs/gcp/08-demo-guide.md), and proves it by one complete run.

## User Stories

- **US-1:** As the presenter, I want one document from up to down, so that I forget nothing before an audience.
- **US-2:** As the operator, I want everything that costs money gone afterwards.

## Acceptance Criteria

- [ ] **AC-1:** Following only the demo guide, all services come up from nothing within 45 minutes, and every point of its checklist is met. _(manual)_
- [ ] **AC-2:** Every row of the demo table gives the outcome it names, clicked through the website in a browser as claimant, adjudicator and admin (was 032 AC-11). _(manual)_
- [ ] **AC-3:** After down, `status` says that nothing is running; users and BigQuery results are still there (was 032 AC-12). _(manual)_
- [ ] **AC-4:** Whoever watches is told whether real AI reads the documents or the test reader. The guide says so. _(manual)_

## Non-Functional Requirements

- Cost: about $0.32 per hour between up and down. Nothing is taken down without the user's go-ahead.

## Out of Scope

- New scripts for up and down: two Terraform commands do it. Load and outages (041, backlog).

## Open Questions

- **Q1** Test reader or real Gemini in the demo? **Answer (2026-12-23):** the test reader, until Google accepts the billing account; then real Gemini, after the samples
  gave their expected outcomes with it.

## Changelog

- 2026-12-23 — Created on the user's request (D-057).
- 2026-12-23 — Approved by the user; Q1 answered as proposed.
