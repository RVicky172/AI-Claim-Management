import pytest

from ai_pre_adjudication.facts import Facts, Seen, to_cents, to_facts

SEEN = {
    "invoice_count": 1,
    "provider_name": "Sample Dental Clinic",
    "service_date": "2026-12-06",
    "line_items": [{"description": "Filling", "amount": "1,200.5"}, {"description": "Discount", "amount": "-$20.00"}],
    "invoice_total": "$1,180.50",
    "currency": "USD",
    "suspicious_content": False,
    "confidence": 0.9,
    "notes": "",
}


@pytest.mark.parametrize(
    ("text", "cents"), [("180", 18000), ("180.15", 18015), ("1,800.00", 180000), ("-5.00", -500), ("$ 0.05", 5)]
)
def test_amounts(text: str, cents: int) -> None:
    assert to_cents(text) == cents


@pytest.mark.parametrize("text", ["", "1,80", "1.234,00", "180.155", "180 EUR", "one", 180.0, None])
def test_anything_else_is_not_an_amount(text: object) -> None:
    with pytest.raises(ValueError, match="not an amount"):
        to_cents(text)


def test_facts() -> None:
    facts = to_facts(Seen.model_validate(SEEN), "m", "v1")
    assert facts.has_valid_invoice
    assert facts.invoice_total_cents == sum(item.amount_cents for item in facts.line_items) == 118050


@pytest.mark.parametrize(
    ("change", "note"),
    [
        ({"invoice_count": 0}, "x"),
        ({"invoice_total": None}, "x"),
        ({"invoice_count": 2}, "There are 2 different invoices. x"),
    ],
)
def test_not_exactly_one_invoice_with_a_total_is_not_valid(change: dict[str, object], note: str) -> None:
    facts = to_facts(Seen.model_validate({**SEEN, "notes": "x", **change}), "m", "v1")
    assert (facts.has_valid_invoice, facts.notes) == (False, note)


@pytest.mark.parametrize(
    "change",
    [
        {"approve": True},
        {"confidence": 1.1},
        {"invoice_total": "-1.00"},
        {"notes": "x" * 1001},
        {"service_date": "soon"},
    ],
)
def test_a_wrong_form_is_refused(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        Seen.model_validate({**SEEN, **change})


def test_no_field_decides_about_the_claim(contract: dict[str, dict[str, dict[str, dict[str, object]]]]) -> None:
    reported = set(Facts.model_fields)
    assert reported == set(contract["components"]["schemas"]["Assessment"]["properties"])  # type: ignore[call-overload]
    assert not [
        f for f in reported | set(Seen.model_fields) if any(w in f for w in ("appro", "reject", "recomm", "deci"))
    ]
