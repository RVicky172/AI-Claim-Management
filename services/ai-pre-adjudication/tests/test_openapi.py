"""Service and contract offer the same."""

from typing import Any

from ai_pre_adjudication.main import create_app
from tests.conftest import SETTINGS, Bucket


def operations(document: dict[str, Any]) -> set[tuple[str, str, str]]:
    methods = {"get", "post", "put", "patch", "delete"}
    return {
        (method, path, operation["operationId"])
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if method in methods
    }


def test_the_endpoints_are_those_of_the_contract(contract: dict[str, Any]) -> None:
    app = create_app(SETTINGS, store=Bucket())  # type: ignore[arg-type]
    assert operations(app.openapi()) == operations(contract)
