"""Sets what the claimant said beside what the documents say. No model, no input or output, and no decision."""

import unicodedata
from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

from ai_pre_adjudication.facts import Compared, Facts


class Claimed(BaseModel):
    """The model that reads the documents never gets this: it could repeat the values instead of reading."""

    provider_name: Annotated[str, StringConstraints(max_length=120)]
    service_date: date
    amount_cents: int = Field(ge=1)
    currency: str = Field(max_length=10)
    submitted_at: AwareDatetime


def compare(claimed: Claimed, facts: Facts) -> list[Compared]:
    name, total = _bare(claimed.provider_name), facts.invoice_total_cents

    def row(
        field: Literal["provider_name", "service_date", "amount_cents", "currency"],
        said: object,
        found: object,
        agrees: bool,
    ) -> Compared:
        return Compared(field=field, claimed=str(said), found=None if found is None else str(found), agrees=agrees)

    return [
        row(
            "provider_name",
            claimed.provider_name,
            facts.provider_name,
            name != "" and name == _bare(facts.provider_name or ""),
        ),
        row("service_date", claimed.service_date, facts.service_date, claimed.service_date == facts.service_date),
        row("amount_cents", claimed.amount_cents, total, total is not None and claimed.amount_cents <= total),
        row("currency", claimed.currency, facts.currency, claimed.currency == facts.currency),
    ]


def _bare(name: str) -> str:
    """Without upper case, punctuation and spaces, as the adjudicator compares names."""
    kept = (c for c in unicodedata.normalize("NFC", name) if unicodedata.category(c)[0] not in "PZ" and not c.isspace())
    return "".join(kept).casefold()
