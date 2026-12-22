"""Human review (023): what staff see and a person's decision.

See docs/systems/adjudication/README.md 4.12 and docs/shared/03-users-and-access.md.
"""

import logging
from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from eventkit.events import Event
from eventkit.outbox import add_event
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, StringConstraints
from sqlalchemy import Row
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from claims_api import database, rules
from claims_api.auth import Caller, Role
from claims_api.claims import (
    Claim,
    Decision,
    Document,
    claim_fields,
    claimant_history,
    decision_for_staff,
    make_cursor,
    printable,
    read_cursor,
)
from claims_api.errors import CHECK_INPUT, Problem, not_found
from claims_api.firebase import Directory
from claims_api.rules import ClaimStatus, ClaimType, OnReview, Outcome, Verdict

REVIEWED = "claim.reviewed.v1"

log = logging.getLogger(__name__)

_left_out_if_empty: Any = Field(default=None, exclude_if=lambda value: value is None)  # the contract has no null

StaffStatus = Literal["SUBMITTED", "NEEDS_REVIEW", "APPROVED", "REJECTED"]  # never DRAFT


class StaffHistoryEntry(BaseModel):
    status: ClaimStatus
    at: datetime
    by: Literal["CLAIMANT", "SYSTEM", "STAFF"]
    actor: str
    actor_name: str | None = _left_out_if_empty
    note: str | None = _left_out_if_empty


class Review(BaseModel):
    adjudicator_id: str
    adjudicator_name: str | None = _left_out_if_empty
    previous_outcome: Outcome
    previous_reason_codes: list[str]  # SUSPICIOUS_CONTENT included: staff only
    note: str
    ai_feedback: dict[str, Any] | None
    reviewed_at: datetime


class ReviewClaim(BaseModel):
    """A claim as staff see it: every reason code, the AI report and the review. Never sent to a claimant."""

    claim_id: UUID
    status: ClaimStatus
    claim_type: ClaimType
    provider_name: str
    service_date: date
    amount_cents: int
    currency: str
    description: str | None = _left_out_if_empty
    created_at: datetime
    submitted_at: datetime | None
    decision: Decision | None
    documents: list[Document]
    history: list[StaffHistoryEntry]
    assessment: dict[str, Any] | None
    review: Review | None
    may_decide: bool


class ReviewClaimItem(Claim):
    reviewed: bool


class ReviewClaimPage(BaseModel):
    items: list[ReviewClaimItem]
    next_cursor: str | None


async def list_for_staff(
    engine: AsyncEngine, caller: Caller, status: StaffStatus | None, limit: int, cursor: str | None
) -> ReviewClaimPage:
    after = read_cursor(cursor) if cursor is not None else None
    async with engine.connect() as connection:
        rows = await database.list_for_staff(
            connection, caller.user_id, caller.reviews, ClaimStatus(status) if status else None, limit + 1, after
        )
        files, history = await database.find_details(connection, [row.id for row in rows[:limit]])
    items = [
        ReviewClaimItem(
            **claim_fields(row, files[row.id]),
            decision=decision_for_staff(row.decision),
            history=claimant_history(row, history[row.id]),
            reviewed=row.reviewed,
        )
        for row in rows[:limit]
    ]
    last = rows[limit - 1] if len(rows) > limit else None
    return ReviewClaimPage(items=items, next_cursor=make_cursor(last.submitted_at, last.id) if last else None)


async def read_for_staff(engine: AsyncEngine, caller: Caller, claim_id: UUID) -> ReviewClaim:
    async with engine.connect() as connection:
        return await load(connection, caller, claim_id)


async def load(connection: AsyncConnection, caller: Caller, claim_id: UUID) -> ReviewClaim:
    row = await database.find_for_staff(connection, caller.user_id, caller.reviews, claim_id)
    if row is None:
        raise not_found()  # also for a claim that exists but is not for this person
    review = await database.find_review(connection, claim_id) if row.reviewed else None
    files, history = await database.find_details(connection, [claim_id])
    return staff_view(caller, row, review, files[claim_id], history[claim_id])


async def with_names(claim: ReviewClaim, caller: Caller, directory: Directory) -> ReviewClaim:
    """Who of the staff it was: for admins the email, for adjudicators only whether it was themselves (044, Q6)."""
    people = {entry.actor for entry in claim.history if entry.by == "STAFF"}
    if claim.review:
        people.add(claim.review.adjudicator_id)
    if caller.role is Role.ADMIN:
        names = await directory.emails(people)
    else:
        names = {person: "you" if person == caller.user_id else "another adjudicator" for person in people}
    history = [h.model_copy(update={"actor_name": names.get(h.actor)}) for h in claim.history]
    review = claim.review and claim.review.model_copy(
        update={"adjudicator_name": names.get(claim.review.adjudicator_id)}
    )
    return claim.model_copy(update={"history": history, "review": review})


def staff_view(
    caller: Caller, row: Row[Any], review: Row[Any] | None, files: list[Row[Any]], history: list[Row[Any]]
) -> ReviewClaim:
    return ReviewClaim(
        **claim_fields(row, files),
        decision=decision_for_staff(row.decision),
        history=[
            StaffHistoryEntry(
                status=h.status, at=h.at, by=rules.history_by(h.actor, row.claimant_id), actor=h.actor, note=h.note
            )
            for h in history
        ],
        assessment=row.assessment,
        review=None
        if review is None
        else Review(
            adjudicator_id=review.adjudicator_id,
            previous_outcome=review.previous_outcome,
            previous_reason_codes=review.previous_decision["reason_codes"],
            note=review.note,
            ai_feedback=review.ai_feedback,
            reviewed_at=review.reviewed_at,
        ),
        may_decide=rules.may_decide(caller.may("review:decide"), ClaimStatus(row.status), row.reviewed),
    )


# Deciding


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Correction(_Request):
    field: Literal[
        "has_valid_invoice", "provider_name", "service_date", "invoice_total_cents", "currency", "suspicious_content"
    ]
    correct_value: StrictBool | StrictInt | StrictStr | None  # its kind per field: rules.check_feedback


class AiFeedback(_Request):
    verdict: Verdict
    corrections: list[Correction]  # how many: rules.check_feedback
    comment: Annotated[str, Field(max_length=rules.COMMENT_MAX), AfterValidator(printable)] | None = None


class ReviewDecision(_Request):
    """What the adjudicator sends. Limits that depend on the claim are in rules.check_decision."""

    outcome: Literal["APPROVED", "REJECTED"]
    approved_amount_cents: StrictInt | None = None
    note: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=rules.NOTE[0], max_length=rules.NOTE[1]),
        AfterValidator(printable),
    ]
    ai_feedback: AiFeedback | None = None

    def feedback(self) -> dict[str, Any] | None:
        """As stored and sent: no comment field when there is no comment."""
        if self.ai_feedback is None:
            return None
        feedback = self.ai_feedback.model_dump(mode="json")
        if feedback["comment"] is None:  # left out; a correction to null keeps its null
            del feedback["comment"]
        return feedback


def already_reviewed() -> Problem:
    return Problem(409, "ALREADY_REVIEWED", "Someone has already reviewed this claim")


async def decide(
    engine: AsyncEngine, caller: Caller, claim_id: UUID, decision: ReviewDecision, now: datetime
) -> ReviewClaim:
    """A person's outcome: claim, review, history and event, saved together. Once per claim."""
    feedback = decision.feedback()
    problems = (
        rules.check_feedback(decision.ai_feedback.verdict, feedback["corrections"])
        if decision.ai_feedback and feedback
        else []
    )
    async with engine.begin() as connection:
        row = await database.find_for_staff(connection, caller.user_id, caller.reviews, claim_id, lock=True)
        if row is None:
            raise not_found()
        status = ClaimStatus(row.status)
        match rules.on_review(status, row.reviewed):
            case OnReview.NOT_DECIDED:
                raise Problem(409, "CLAIM_NOT_DECIDED", "This claim has no outcome yet")
            case OnReview.ALREADY_REVIEWED:
                raise already_reviewed()
        outcome = Outcome(decision.outcome)
        problems += rules.check_decision(
            row.amount_cents,
            row.assessment is not None,
            outcome=outcome,
            approved_amount_cents=decision.approved_amount_cents,
            has_feedback=feedback is not None,
        )
        if problems:
            raise Problem(422, "VALIDATION_FAILED", CHECK_INPUT, errors=problems)
        review_id, amount = uuid4(), decision.approved_amount_cents or 0
        review = {
            "id": review_id,
            "claim_id": claim_id,
            "adjudicator_id": caller.user_id,
            "previous_outcome": status.value,
            "previous_decision": row.decision,
            "outcome": outcome.value,
            "approved_amount_cents": amount,
            "note": decision.note,
            "ai_feedback": feedback,
            "reviewed_at": now,
        }
        stored = {
            "approved_amount_cents": amount,
            "reason_codes": [],
            "summary": rules.REVIEWED_SUMMARY[outcome],
            "decided_by": "ADJUDICATOR",
            "decided_at": now.isoformat(),
            "review_id": str(review_id),
        }
        try:
            await database.save_review(connection, status, stored, review)
        except IntegrityError:
            raise already_reviewed() from None  # another person was faster; everything here is rolled back
        await database.add_history(connection, claim_id, ClaimStatus(outcome), caller.user_id, now, decision.note)
        await add_event(connection, REVIEWED, str(claim_id), _reviewed_event(review, now))
        log.info(
            "review_saved", extra={"claim_id": str(claim_id), "review_id": str(review_id), "outcome": outcome.value}
        )
        return await load(connection, caller, claim_id)


def _reviewed_event(review: dict[str, Any], now: datetime) -> Event:
    """claim.reviewed.v1. No note: it stays in the claims database."""
    data = {
        "claim_id": str(review["claim_id"]),
        "review_id": str(review["id"]),
        "adjudicator_id": review["adjudicator_id"],
        "previous_outcome": review["previous_outcome"],
        "outcome": review["outcome"],
        "approved_amount_cents": review["approved_amount_cents"],
        "ai_feedback": review["ai_feedback"],
        "reviewed_at": now.isoformat(),
    }
    return Event(event_id=uuid4(), event_type=REVIEWED, occurred_at=now, data=data)
