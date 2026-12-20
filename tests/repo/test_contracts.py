"""AC-6: contract files are valid and every example matches its schema."""

import copy
import json

import pytest
import yaml
from jsonschema import Draft202012Validator
from openapi_spec_validator import validate


def validator(schema):
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_openapi_files_are_valid(root):
    files = sorted((root / "shared/contracts/openapi").glob("*.yaml"))
    assert files
    for file in files:
        validate(yaml.safe_load(file.read_text(encoding="utf-8")))


def test_every_event_has_a_valid_example(root):
    schemas = sorted((root / "shared/contracts/events").glob("*.schema.json"))
    assert schemas
    for file in schemas:
        name = file.name.removesuffix(".schema.json")
        example = load(file.parent / "examples" / f"{name}.json")
        errors = [e.message for e in validator(load(file)).iter_errors(example)]
        assert errors == [], name


@pytest.mark.parametrize(
    "change",
    [
        lambda e: e["data"].pop("claim_id"),
        lambda e: e["data"].update(amount_cents=0),
        lambda e: e["data"].update(service_date="not a date"),
        lambda e: e["data"].update(documents=e["data"]["documents"] * 4),
    ],
)
def test_a_broken_example_is_rejected(root, change):
    events = root / "shared/contracts/events"
    example = copy.deepcopy(load(events / "examples/claim.submitted.v1.json"))
    change(example)
    assert list(validator(load(events / "claim.submitted.v1.schema.json")).iter_errors(example))
