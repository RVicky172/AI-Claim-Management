import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from data_uploader.messages import Claim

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


def example(name: str) -> dict[str, Any]:
    event: dict[str, Any] = json.loads((CONTRACTS / f"events/examples/{name}.json").read_text("utf-8"))
    return event


SUBMITTED = example("claim.submitted.v1")
CLAIM = Claim.of(SUBMITTED["data"])
COPIES = [
    d.model_copy(update={"uri": f"gs://ours/claims/{CLAIM.claim_id}/{d.document_id}", "generation": "77"})
    for d in CLAIM.documents
]
FACTS: dict[str, Any] = example("claim.pre-adjudicated.v1")["data"]["assessment"]
ANSWER: dict[str, Any] = {
    **FACTS,
    "comparison": [{"field": "amount_cents", "claimed": "18000", "found": "18000", "agrees": True}],
    "trace": [
        {
            "step": "load",
            "attempt": 1,
            "result": "OK",
            "duration_ms": 12,
            "input_tokens": None,
            "output_tokens": None,
        },
        {
            "step": "extract",
            "attempt": 1,
            "result": "OK",
            "duration_ms": 900,
            "input_tokens": 1200,
            "output_tokens": 150,
        },
    ],
}
