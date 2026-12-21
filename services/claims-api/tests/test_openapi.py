"""Everything the service offers must be in its contract. Endpoints still to be built may be missing here."""

from pathlib import Path
from typing import Any

import yaml

from claims_api.main import create_app

from . import LOCAL

CONTRACT = Path(__file__).resolve().parents[3] / "shared/contracts/openapi/claims-api.v1.yaml"


def operations(document: dict[str, dict[str, dict[str, object]]]) -> set[tuple[str, str, object]]:
    methods = {"get", "post", "put", "patch", "delete"}
    return {
        (method, path, operation["operationId"])  # type: ignore[index]
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if method in methods
    }


def test_every_endpoint_is_in_the_contract() -> None:
    contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    offered = operations(create_app(LOCAL).openapi())
    assert offered
    assert offered <= operations(contract)


def test_the_contract_says_the_claimant_may_get_no_reason_codes() -> None:
    contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    fields = contract["components"]["schemas"]["Claim"]["allOf"][1]["properties"]
    codes = fields["decision"]["properties"]["reason_codes"]
    assert "SUSPICIOUS_CONTENT" in codes["description"]
    assert "minItems" not in codes


def schemas() -> Any:
    return yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))["components"]["schemas"]


def fields(schema: Any) -> Any:
    """Properties of an object schema, or of the second part of an allOf."""
    return (schema["allOf"][1] if "allOf" in schema else schema)["properties"]


def test_the_staff_list_says_which_claims_were_reviewed() -> None:
    contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    answer = contract["paths"]["/v1/reviews/claims"]["get"]["responses"]["200"]["content"]["application/json"]
    assert answer["schema"] == {"$ref": "#/components/schemas/ReviewClaimPage"}
    item = schemas()["ReviewClaimPage"]["properties"]["items"]["items"]
    assert item["allOf"][0] == {"$ref": "#/components/schemas/Claim"}
    assert item["allOf"][1]["required"] == ["reviewed"]
    assert item["allOf"][1]["properties"]["reviewed"] == {"type": "boolean"}


def test_the_staff_claim_says_whether_the_caller_may_decide() -> None:
    assert fields(schemas()["ReviewClaim"])["may_decide"]["type"] == "boolean"
    assert "may_decide" in schemas()["ReviewClaim"]["allOf"][1]["required"]


def test_the_review_keeps_the_codes_from_before() -> None:
    review = fields(schemas()["ReviewClaim"])["review"]
    codes = review["properties"]["previous_reason_codes"]
    assert (codes["type"], codes["items"]) == ("array", {"type": "string"})
    assert "SUSPICIOUS_CONTENT" in codes["description"]
    assert "previous_reason_codes" in review["required"]


def test_history_says_who_changed_the_claim() -> None:
    entry = fields(schemas()["Claim"])["history"]["items"]
    assert entry["required"] == ["status", "at"]  # the additions are optional: older answers stay valid
    assert entry["properties"]["by"] == {"type": "string", "enum": ["CLAIMANT", "SYSTEM", "STAFF"]}
    for staff_only in ("actor", "note"):
        assert "Staff views only" in entry["properties"][staff_only]["description"]
