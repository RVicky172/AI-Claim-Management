import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from adjudicator.messages import Claim, Facts

ROOT = Path(__file__).resolve().parents[3]
CONTRACTS = ROOT / "shared/contracts"


def event_schema(name: str) -> Draft202012Validator:
    schema = json.loads((CONTRACTS / f"events/{name}.schema.json").read_text("utf-8"))
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def pre_adjudication_schema(*path: str) -> Draft202012Validator:
    """A part of ai-pre-adjudication.v1.yaml."""
    part: Any = yaml.safe_load((CONTRACTS / "openapi/ai-pre-adjudication.v1.yaml").read_text("utf-8"))
    for step in path:
        part = part[step]
    return Draft202012Validator(part, format_checker=Draft202012Validator.FORMAT_CHECKER)


SUBMITTED = json.loads((CONTRACTS / "events/examples/claim.submitted.v1.json").read_text("utf-8"))
CLAIM = Claim.of(SUBMITTED["data"])
FACTS: dict[str, Any] = {
    "has_valid_invoice": True,
    "provider_name": CLAIM.provider_name,
    "service_date": CLAIM.service_date.isoformat(),
    "line_items": [
        {"description": "Filling", "amount_cents": 20000},
        {"description": "Discount", "amount_cents": -2000},
    ],
    "invoice_total_cents": 18000,
    "currency": "USD",
    "suspicious_content": False,
    "confidence": 0.97,
    "notes": "Clear.",
    "model": "fake",
    "prompt_version": "1",
}


def claim(days_ago: int = 14, **change: Any) -> Claim:
    day: date = CLAIM.submitted_at.date() - timedelta(days=days_ago)
    return CLAIM.model_copy(update={"service_date": day, **change})


def facts(**change: Any) -> Facts:
    return Facts.model_validate_json(json.dumps({**FACTS, **change}))
