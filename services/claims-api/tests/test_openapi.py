"""Everything the service offers must be in its contract. Endpoints still to be built may be missing here."""

from pathlib import Path

import yaml

from claims_api.main import create_app
from claims_api.settings import Settings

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
    offered = operations(create_app(Settings("postgresql+asyncpg://x/x", "demo", ("http://localhost:5173",))).openapi())
    assert offered
    assert offered <= operations(contract)
